# Identity và authorization xuyên service

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **danh tính người dùng**, **danh tính workload/service**, **ngữ cảnh ủy quyền** và **ngữ cảnh quan sát**, từ đó không dùng nhầm một loại làm bằng chứng cho loại khác.
- Vẽ các **trust boundary** trong luồng Client → Gateway → Service → Queue/Worker → Database hoặc bên thứ ba, xác định ai xác thực ai và ở đâu phải ra quyết định phân quyền.
- Lựa chọn cách truyền ngữ cảnh thích hợp: kiểm tra token có audience đúng đích, trao đổi token có giới hạn, định danh workload qua mTLS hoặc tham chiếu công việc bất đồng bộ.
- Thiết kế authorization theo actor, hành động, tài nguyên, tenant và điều kiện thực tế ở **điểm thực thi**, tránh *confused deputy*, leo thang đặc quyền và bỏ qua phân quyền giữa các service.
- Xử lý an toàn khi token hết hạn, quyền bị thu hồi, cache lỗi, policy engine ngừng hoạt động hoặc request bị retry/replay.
- Viết kiểm thử, sự kiện audit và tiêu chí review để đảm bảo các **security invariant** không bị phá khi hệ thống được phân tán, mở rộng hoặc nâng cấp.

**Bối cảnh module:** Bài thuộc chương *Secure distributed composition* của mô-đun *Secure Design Principles*. Các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống** phải được áp dụng nhất quán cho toàn bộ đường đi của một yêu cầu. Trong kiến trúc phân tán, việc một service đã xác thực request không làm các service phía sau tự động có đủ bằng chứng rằng mọi hành động tiếp theo đều hợp lệ.

## 1. Vì sao identity và authorization khó hơn khi có nhiều service?

Trong một ứng dụng nguyên khối, cùng một tiến trình có thể giữ session, đối tượng người dùng và hàm kiểm tra quyền. Khi tách thành nhiều service, những dữ liệu này đi qua HTTP/gRPC, message broker, background job, cache và hệ thống bên ngoài. **Mỗi lần vượt qua một ranh giới, mức tin cậy về nguồn gửi và ngữ cảnh phải được đánh giá lại.**

Ví dụ một nền tảng SaaS nhiều tenant:

```mermaid
flowchart LR
    U["Người dùng / Mobile"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> B["Billing Service"]
    O --> Q[("Message Broker")]
    Q --> W["Export Worker"]
    B --> D[("Billing Database")]
    W --> S[("Object Storage")]
    O --> P["Policy Service"]
    B --> P
    W --> P
```

Người dùng tenant A yêu cầu xuất hóa đơn. Gateway xác thực người dùng, nhưng vẫn còn những câu hỏi:

1. Gateway có truyền đúng danh tính đến `Order Service` và biết service đích có đáng tin không?
2. `Billing Service` có được dùng quyền của chính nó để đọc **mọi hóa đơn** chỉ vì `Order Service` gửi yêu cầu?
3. Ai kiểm tra người dùng có quyền xuất hóa đơn thuộc tenant A ở thời điểm hành động được thực thi?
4. Sau mười phút trong queue, quyền của người dùng bị thu hồi: `Export Worker` xử lý theo quyền ở thời điểm nào?
5. Nếu policy service timeout hoặc token không còn hợp lệ, hệ thống xử lý thế nào?
6. Log và trace có đủ để phân biệt **ai yêu cầu**, **service nào thực thi** và **quyết định dựa trên chính sách nào**?

Chỉ thêm header `X-User-ID` không trả lời được các câu hỏi trên. Bất cứ thành phần nào có thể giả mạo hoặc sửa header đều có thể khiến service phía sau hiểu nhầm danh tính.

### 1.1. Một yêu cầu có thể mang nhiều danh tính

Một luồng xuất dữ liệu có thể đồng thời có:

| Chủ thể | Danh tính | Vai trò đúng |
| --- | --- | --- |
| Người dùng | `user_72` | Người khởi tạo hoặc người được ủy quyền |
| Gateway | `gateway-prod` | Workload xác thực request ngoài và chuyển tiếp theo chính sách |
| Order Service | `order-service` | Workload gửi yêu cầu đến Billing |
| Billing Service | `billing-service` | Workload chịu trách nhiệm quyết định và truy vấn dữ liệu hóa đơn |
| Export Worker | `export-worker` | Workload xử lý job trong phạm vi cho phép |
| Nhà cung cấp lưu trữ | Identity/credential riêng | Chỉ cho phép ghi/đọc các object trong phạm vi được cấp |

**Workload identity không phải user identity.** Khi `Order Service` gọi `Billing Service`, hai câu hỏi độc lập cần có câu trả lời: “Service gọi đến là service nào?” và “Tác vụ này được phép thực hiện cho người dùng hoặc mục đích nào?”. Một service hợp lệ có thể bị lỗi, bị khai thác hoặc bị dùng làm trung gian cho yêu cầu trái quyền.

## 2. Phân biệt authentication, authorization, delegation và correlation

### 2.1. Các khái niệm chính

**Authentication (xác thực)** kiểm tra bằng chứng về danh tính: token hợp lệ, phiên đăng nhập, chứng thực workload, mTLS với identity được cấp, hoặc cơ chế đã được quy định. Kết quả trả lời **ai đang gọi**, trong phạm vi và điều kiện nào.

**Authorization (phân quyền)** quyết định chủ thể đã được xác thực có thể thực hiện **hành động cụ thể** trên **tài nguyên cụ thể** trong **ngữ cảnh cụ thể** hay không.

**Delegation (ủy quyền thực hiện thay)** là việc một chủ thể/service được cấp quyền giới hạn để hành động cho một chủ thể khác, theo phạm vi và thời hạn rõ ràng. Ủy quyền hợp lệ phải được cơ chế đáng tin cậy xác nhận; không phải một trường `on_behalf_of` do caller tự khai.

**Correlation context** như `trace_id`, `request_id` và `span_id` chỉ giúp nối các sự kiện để quan sát. Các giá trị này không phải credential và không chứng minh tenant, role hoặc quyền.

| Thuộc tính | Câu hỏi trả lời | Nguồn nên tin cậy | Không thể suy ra |
| --- | --- | --- | --- |
| Workload identity | Service/worker nào đang kết nối? | Cơ chế xác thực workload/mTLS hoặc token đã kiểm chứng | Quyền của người dùng cuối |
| End-user identity | Người dùng nào đã xác thực? | Identity provider hoặc session/token hợp lệ theo chính sách | Được phép truy cập mọi tài nguyên |
| Authorization decision | Actor nào được làm gì với đối tượng nào? | Điểm thực thi chính sách dựa trên thuộc tính đáng tin | Mọi quyết định tương lai đều còn hiệu lực |
| Delegated authority | Quyền thay mặt ai, scope và thời hạn nào? | Cơ chế ủy quyền/trao đổi token hoặc job grant được xác minh | Quyền rộng hơn nguồn ủy quyền |
| Trace/correlation ID | Những thao tác nào có quan hệ vận hành? | Telemetry đã chuẩn hóa | Danh tính hoặc quyền truy cập |

### 2.2. Tách authentication của kênh với authorization của nghiệp vụ

mTLS có thể chứng minh bên kia sở hữu credential của `order-service`, nhưng không chứng minh yêu cầu `readInvoice(invoice_5)` là được phép. Tương tự, token người dùng được ký hợp lệ không đủ để cho phép đọc hóa đơn của tenant khác.

Một điều kiện cần để service xử lý thao tác nhạy cảm:

```text
ALLOW(request) implies:
    verified_workload_caller(request)
    AND verified_user_or_delegated_authority_when_required(request)
    AND allowed_operation(request.actor, request.action)
    AND allowed_resource(request.actor, request.resource)
    AND verified_tenant_scope(request.actor, request.resource)
    AND policy_decision_is_fresh_enough_for_risk(request)
```

Đây là **các điều kiện cần minh họa**, không phải công thức đủ cho mọi hệ thống. Tùy nghiệp vụ có thể cần phê duyệt, MFA gần thời điểm thao tác, giới hạn số bản ghi hoặc xác nhận trạng thái tài nguyên.

## 3. Bắt đầu từ security invariant và trust boundary

Trước khi chọn framework, hãy viết điều gì **phải luôn đúng** dù service được tách, thêm queue hoặc đổi thư viện.

| Mã | Security invariant | Kiểm soát ở các hop |
| --- | --- | --- |
| **INV-IDENTITY** | Danh tính dùng cho quyết định an ninh chỉ đến từ bằng chứng được xác minh | Gateway, middleware xác thực, service đích |
| **INV-AUTHZ** | Mọi thao tác nhạy cảm chỉ thực thi khi được phép theo actor, action, resource và điều kiện | Điểm thực thi tại service sở hữu tài nguyên |
| **INV-TENANT** | Không đọc/ghi dữ liệu tenant khác trái quyền ở mọi đường truy cập | Policy, query/data layer, cache, queue, export |
| **INV-LEAST-PRIVILEGE** | Workload và quyền được ủy quyền không rộng hơn nhu cầu tác vụ | IAM, scope, token audience, DB grants |
| **INV-FAIL-SAFE** | Khi không có quyết định authz đáng tin, hệ thống không tự chuyển thành `allow` | Timeout, retry, cache policy, policy engine |
| **INV-AUDIT** | Có thể truy vết actor, service thực thi, hành động và kết quả cho thao tác quan trọng | Audit event bảo vệ tính toàn vẹn và quyền |
| **INV-NO-SECRET-LEAK** | Credential và dữ liệu nhạy cảm không đi vào log/trace, message hoặc response ngoài phạm vi | Instrumentation, error handling, exporter |

Mỗi invariant cần có chủ sở hữu, thành phần thực thi, trường hợp kiểm thử âm tính và hành vi khi thành phần phụ thuộc bị lỗi.

### 3.1. Liệt kê boundary trong một hệ thống thực

| Ranh giới | Dữ liệu thường truyền qua | Câu hỏi cần giải quyết |
| --- | --- | --- |
| Internet → Gateway | Cookie, token, request body, headers | Token hợp lệ không? Ai điều khiển từng header? |
| Gateway → Service | User context, token, route, request ID | Service nào được phép nhận? Gateway có làm sạch header từ client không? |
| Service → Service | Credential workload, token được ủy quyền, resource ID | Caller và end user có quyền với thao tác tại service đích không? |
| Service → Queue | Job metadata, object reference, identity | Producer có thẩm quyền tạo job không? Message có bị sửa/replay không? |
| Queue → Worker | Message, correlation ID, job ID | Quyền đã hết hạn hay bị thu hồi? Worker xác minh scope ở đâu? |
| Service → Database/Cache | Truy vấn và khóa cache | Tenant và field-level permission có được áp dụng thật không? |
| Service → Vendor | API key, payload, webhook | Dữ liệu và quyền nào rời tổ chức? Cách xác minh callback? |

Mạng nội bộ không đồng nghĩa mọi hop đáng tin. Service ở cùng cluster có thể bị xâm nhập; message trong một topic được dùng bởi nhiều nhóm có thể đến từ producer không được ủy quyền; một gateway mới có thể có route bỏ qua middleware.

## 4. Các mô hình truyền danh tính qua service

Không có cách truyền danh tính duy nhất phù hợp mọi kiến trúc. Phải chọn dựa vào **thỏa thuận tin cậy, đối tượng nhận, scope, khả năng thu hồi và nguy cơ lộ token**.

### 4.1. Truyền token của người dùng đến service đích

Trong một số hệ thống, service đích có thể kiểm tra trực tiếp token được phát cho **audience của chính nó** hoặc được cấu hình để nhận token theo hợp đồng xác thực.

Ưu điểm: service đích thấy thông tin chủ thể và có thể kiểm tra quyền. Rủi ro: token có thể bị lộ qua nhiều hop, audience không khớp, scope quá rộng, service trung gian dùng lại token ở nơi khác.

Điều kiện quan trọng:

- Service nhận **xác minh token**, bao gồm issuer, audience, thời gian hiệu lực, chữ ký hoặc tra cứu token theo cơ chế được quy định.
- Token chỉ được truyền đến đích được phép; không ghi vào log, trace, baggage, URL hay message không bảo vệ.
- Scope và quyền đủ hẹp; không mặc định mọi service dùng cùng một access token cho mọi audience.
- Nếu token là opaque, service dùng introspection hoặc cơ chế kiểm tra phù hợp; không giả định mọi token đều là JWT.

### 4.2. Trao đổi token hoặc ủy quyền theo đích (*on-behalf-of*)

Khi token ban đầu chỉ dành cho gateway/service A, một phương án là **token exchange hoặc delegated token** cho service B, nếu hạ tầng danh tính hỗ trợ. Token mới có audience là B, phạm vi và thời gian tồn tại phù hợp.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant G as Gateway
    participant A as Service A
    participant I as Identity/Token Service
    participant B as Service B
    U->>G: Access token cho API công khai
    G->>G: Xác thực và kiểm tra gateway policy
    G->>A: Request với ngữ cảnh đã chuẩn hóa
    A->>I: Yêu cầu delegated token cho B, scope hẹp
    I->>I: Kiểm tra chính sách và quyền trao đổi
    I-->>A: Token ngắn hạn, audience B
    A->>B: mTLS/workload auth + token cho B
    B->>B: Xác minh caller, token, quyền trên tài nguyên
    B-->>A: Kết quả trong phạm vi được phép
```

**Trao đổi token không mặc định an toàn.** Cần kiểm tra danh tính thực hiện exchange, quyền được ủy quyền, actor gốc, audience, scope, thời hạn và khả năng tránh leo thang quyền. Một service không được phép tự mint token “admin” chỉ bằng cách đặt trường `subject`.

### 4.3. Danh tính workload và authorization tại service đích

Với công việc độc lập với user cụ thể (ví dụ scheduler được cho phép tạo báo cáo tổng hợp), service đích có thể kiểm tra **workload identity và role/service policy**. Quyền được cấp cho workload phải phản ánh phạm vi công việc, không phải đặc quyền “superuser” vì service nằm trong mạng nội bộ.

Nếu công việc thay mặt người dùng, chỉ workload identity là chưa đủ: cần thêm delegated grant, job record hoặc một cơ chế chứng minh tác vụ được phép.

### 4.4. Bảng chọn phương án

| Mô hình | Khi phù hợp | Điều cần tránh |
| --- | --- | --- |
| Token user phù hợp audience | Service đích được thiết kế để nhận và kiểm token trực tiếp | Chuyển tiếp token cùng scope đến mọi service |
| Token exchange/delegation | Nhiều API với audience riêng, cần quyền thay mặt user | Mint token vượt quyền user hoặc không kiểm nguồn exchange |
| Workload-only | Service job hoạt động theo quyền hệ thống đã giới hạn | Dùng quyền service để thực hiện mọi thao tác do user yêu cầu |
| Job record/authorization grant | Xử lý bất đồng bộ, có thời gian chờ, retry | Tin nguyên văn actor, tenant và role trong queue message |
| Correlation ID | Nối trace/log giữa các hop | Dùng request ID/trace ID làm credential |

## 5. Xác minh ngữ cảnh ở gateway và service đích

### 5.1. Gateway không phải hàng rào duy nhất

Gateway có thể xác thực request công khai, kiểm rate limit và chặn đường không hợp lệ. Nhưng **service sở hữu tài nguyên** thường là nơi có đủ thông tin để kiểm tra quyền theo đối tượng.

Ví dụ `GET /invoices/123`: gateway biết actor đã đăng nhập, nhưng chỉ Billing Service biết hóa đơn 123 thuộc tenant nào, đang ở trạng thái gì và actor có quan hệ hợp lệ nào với nó.

Một thiết kế tốt có thể gồm:

1. Gateway xác minh credential ngoài và loại bỏ các header danh tính nhạy cảm do client tự đặt.
2. Gateway/service A chỉ truyền ngữ cảnh theo giao thức nội bộ có xác thực.
3. Billing Service xác minh danh tính service gọi đến và bằng chứng quyền liên quan đến end user hoặc delegated grant.
4. Billing Service đánh giá actor/action/resource/tenant, đặt điều kiện truy vấn tại data layer.
5. Billing Service chỉ trả trường dữ liệu đã được cho phép.

**Không bao giờ** giả định “request đã qua gateway nghĩa là được đọc mọi tài nguyên”. Một đường gọi trực tiếp từ workload khác, một job cũ hoặc một route cấu hình sai có thể bỏ qua gateway.

### 5.2. Nguy cơ header spoofing

Mẫu nguy hiểm:

```http
GET /invoices/123 HTTP/1.1
Host: billing.internal
X-User-Id: administrator
X-Tenant-Id: tenant_B
X-Role: finance-admin
```

Nếu Billing Service dùng trực tiếp các header này để phân quyền, client hoặc một service bị xâm nhập có thể tự khai quyền. Việc tên host có hậu tố `.internal` không xác thực nội dung header.

Hướng xử lý:

- Loại bỏ/ghi đè header đặc quyền từ phía ngoài trước khi dựng ngữ cảnh nội bộ.
- Xác thực hop gửi và chỉ tiếp nhận ngữ cảnh từ nguồn được phép.
- Nếu truyền một identity assertion nội bộ, nó phải có tính toàn vẹn, nguồn ký/xác thực, audience và hạn sử dụng được kiểm chứng.
- Dù nguồn truyền ngữ cảnh hợp lệ, service đích **vẫn phải kiểm tra quyền theo tài nguyên**.

### 5.3. Phân tách identity context và tracing context

Ví dụ header `traceparent` hợp lệ có thể do bất kỳ caller nào đặt. `baggage: tenant=tenant_A,role=admin` chỉ là chuỗi truyền cùng trace; nó không chứng minh actor thuộc tenant A hay có quyền admin.

- `trace_id`/`request_id`: dùng tương quan sự kiện, không quyết định `allow`.
- `tenant_id` nghiệp vụ: lấy từ token/session đã xác minh và quan hệ tài nguyên được đánh giá.
- `role`: lấy từ authority đáng tin, còn hiệu lực và phù hợp phạm vi.
- `purpose`: nếu dùng trong policy, phải được xác minh đối với actor và nghiệp vụ, không tin trường client tự gửi.

## 6. Authorization phải gắn với hành động, tài nguyên và bối cảnh

### 6.1. Role chỉ là một đầu vào

Một kiểm tra `role === "finance"` có thể quá rộng. Trong SaaS nhiều tenant, cần ít nhất:

- **Subject:** actor hoặc delegated principal nào?
- **Action:** đọc, sửa, xóa, duyệt hay export?
- **Resource:** hóa đơn, hồ sơ hoặc tập bản ghi nào?
- **Tenant/scope:** phạm vi tổ chức, dự án hoặc người sở hữu nào?
- **Context:** trạng thái tài nguyên, thời điểm, quyền bị thu hồi, bước phê duyệt hoặc yếu tố rủi ro.

RBAC (role-based access control) phù hợp với các nhóm quyền tổng quát. ABAC (attribute-based access control) cho phép xét thuộc tính; ReBAC (relationship-based access control) xét quan hệ giữa actor và tài nguyên. Có thể kết hợp các mô hình, nhưng phải đảm bảo **nguồn thuộc tính đáng tin và quyết định được thực thi thực tế**.

### 6.2. PDP, PEP và vị trí kiểm tra

**Policy Decision Point (PDP)** là nơi đánh giá chính sách. **Policy Enforcement Point (PEP)** là nơi chặn hoặc cho phép thao tác dựa trên quyết định đó.

```mermaid
flowchart TD
    R["Request đến Billing Service"] --> V["Xác thực caller + delegated identity"]
    V --> E["PEP: kiểm tra action/resource"]
    E --> P["PDP: quyết định theo policy"]
    P -->|deny / unknown| X["Trả lỗi không lộ dữ liệu"]
    P -->|allow + scope| Q["Query giới hạn tenant, trường và quyền"]
    Q --> D[("Billing DB")]
    D --> O["Response được lọc"]
```

PEP phải nằm trên **mọi đường dẫn thực thi** có thể đọc/ghi dữ liệu, kể cả batch, export, admin API và cache. Nếu policy ở gateway là lớp đầu tiên, service vẫn cần cách thực thi tương ứng với đối tượng. Trong trường hợp quyền trên từng bản ghi, database query và chính sách hàng/cột có thể là lớp phòng vệ bổ sung.

### 6.3. Quyết định quyền không tự động truyền giá trị vĩnh viễn

Authorization có thể thay đổi do:

- User bị thu hồi vai trò hoặc rời tổ chức.
- Tài nguyên đổi chủ sở hữu hoặc tenant.
- Phiên hoặc token hết hạn.
- Chính sách được cập nhật.
- Job được lập lịch từ trước nhưng chỉ xử lý sau nhiều giờ.

Một quyết định `allow` của service A ở thời điểm bắt đầu không tự động cho phép service B thực thi mọi hành động khác ở mọi thời điểm. Thiết kế phải nêu rõ **thời điểm đánh giá**, thời gian hiệu lực và mô hình ủy quyền.

## 7. Tránh confused deputy và leo thang đặc quyền

**Confused deputy** là khi một thành phần có quyền rộng bị điều khiển để thực hiện hành động không được phép thay cho caller có quyền hẹp.

### 7.1. Ví dụ service có quyền database quá rộng

Giả sử Export Service được cấp credential DB có thể đọc mọi tenant. Client tenant A gọi endpoint:

```json
{
  "tenant_id": "tenant_B",
  "invoice_ids": ["inv_810", "inv_811"]
}
```

Service chỉ kiểm tra client đã đăng nhập, rồi dùng credential riêng để truy vấn tenant B. Service trở thành *deputy* bị lạm dụng: người dùng không có quyền đọc, nhưng service có và thực hiện giúp họ.

Cách phòng vệ:

1. Xác minh actor/tenant từ ngữ cảnh đáng tin, không lấy tenant mục tiêu làm tenant đã được xác thực.
2. Phân quyền actor cho **export** trên tập hóa đơn cụ thể.
3. Ràng buộc truy vấn theo tenant và scope đã được duyệt; nếu có thể, sử dụng database policy để tăng lớp bảo vệ.
4. Giới hạn quyền của Export Service theo workload và tác vụ; không mặc định dùng một tài khoản DB toàn quyền.
5. Kiểm tra riêng quyền tải file sau khi export, vì object storage là boundary mới.

### 7.2. Không tin authorization của service gọi đến theo lời khai

Ví dụ service A gửi:

```http
X-Authorized: true
X-User-Id: user_72
X-Scope: invoices:all
```

Dù A được xác thực là workload hợp lệ, B không có bằng chứng từ ba header này rằng user được phép xem hóa đơn. B có thể tiếp nhận một **delegated assertion có bảo vệ** từ hệ thống ủy quyền đã thống nhất, nhưng vẫn cần xác minh issuer, audience, scope và điều kiện tài nguyên.

Không truyền một chuỗi `"already_authorized": true` như giấy phép vĩnh viễn; audit cũng cần ghi bằng chứng để có thể kiểm tra.

### 7.3. SSRF và service với quyền nội bộ

Một service nhận URL do user cung cấp rồi tải nội dung có thể bị lợi dụng để gọi API nội bộ bằng danh tính service. Đây cũng là biến thể của nguy cơ dùng deputy có quyền rộng.

Nếu chức năng yêu cầu fetch URL:

- Chỉ cho đích được phép hoặc có chính sách egress rõ.
- Kiểm soát redirect và thay đổi địa chỉ đích, bảo vệ metadata endpoint và dải mạng nội bộ theo threat model.
- Không tự động đính kèm token/service credential vào đích do client chọn.
- Giới hạn kích thước, thời gian và nội dung trả về.
- Không cho kết quả fetch trở thành bằng chứng cấp quyền khác.

## 8. Thiết kế định danh workload và kết nối service-to-service

### 8.1. mTLS là bằng chứng kênh, cần gắn identity và policy

mTLS giúp hai bên xác thực chứng chỉ trong một mối quan hệ tin cậy được cấu hình. Khi dùng với workload identity, cần kiểm tra chứng chỉ/identity gắn với service được phép, thời hạn, chính sách cấp phát, khả năng thu hồi/xoay vòng và authorization của caller đối với endpoint.

**Có mTLS không có nghĩa mọi service có quyền gọi mọi endpoint.** Hãy giới hạn service-to-service permission theo action/API và môi trường. Chứng chỉ được cấp cho staging không mặc nhiên dùng được với production.

### 8.2. Token workload và audience

Một service có thể dùng token được phát cho service đích. Service nhận cần xác minh ít nhất các thuộc tính bắt buộc theo giao thức và chính sách, điển hình:

| Thuộc tính | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| Issuer | Nguồn phát token đáng tin | Chấp nhận token từ issuer bất kỳ |
| Audience | Token dành cho API nào | Dùng token của service A để gọi B |
| Expiry/not-before | Khoảng thời gian hiệu lực | Chấp nhận token hết hạn hoặc chưa có hiệu lực |
| Subject/client identity | Workload hoặc user nào được mô tả | Nhầm workload với user cuối |
| Scope/permission | Hành động được ủy quyền | Dùng scope rộng hoặc bỏ kiểm tra |
| Key/signature/introspection | Xác minh tính xác thực theo token format | Parse claims rồi tin ngay, không xác minh |

Không tự “chọn thuật toán” theo giá trị do token không tin cậy gợi ý; thư viện xác minh phải được cấu hình trust anchor/issuer và thuật toán được cho phép. Với JWT, cần xác minh signature và các claim liên quan; với opaque token, cần cơ chế kiểm tra của nhà phát hành. **Chỉ decode nội dung token không tương đương xác thực.**

### 8.3. Chống token replay và lộ credential

- Dùng HTTPS/mTLS và giới hạn nơi lưu token; không đưa access token vào URL, log, trace hoặc queue payload thô.
- Ưu tiên credential ngắn hạn và scope nhỏ; quy định cách xoay khóa, thu hồi phiên và xử lý token hết hạn.
- Khi cần ràng buộc token với client/kênh, chọn cơ chế được hệ thống danh tính hỗ trợ và kiểm tra đúng cách; bearer token thông thường có thể bị sử dụng lại nếu lộ.
- Với request có tác động ghi, dùng idempotency và chống replay nghiệp vụ bên cạnh kiểm tra token; token hợp lệ không tự ngăn gửi lại cùng một giao dịch.
- Tách credential theo môi trường, dịch vụ và mục đích; không chia sẻ một secret production cho nhiều workload.

## 9. Cô lập tenant trên mọi đường dữ liệu

### 9.1. Tenant ID trong request chỉ là đối tượng cần kiểm tra

Trong hệ thống nhiều tenant, cần phân biệt:

- `actor_tenant`: ngữ cảnh tenant được xác minh cho actor.
- `requested_tenant`: giá trị đích mà client muốn truy cập.
- `resource_tenant`: tenant thực sự sở hữu tài nguyên theo data store đáng tin.
- `authorized_scope`: phạm vi mà chính sách quyết định actor có thể truy cập.

Ba giá trị đầu không được tự động coi là bằng nhau. Khi chúng khác nhau, hệ thống phải dựa vào chính sách ủy quyền rõ ràng (chẳng hạn một vai trò hỗ trợ có quyền giới hạn) để quyết định. **Không suy quyền chỉ từ việc client điền trùng một tenant ID**.

### 9.2. Query và DTO đúng phạm vi

Pseudocode minh họa:

```typescript
type VerifiedRequestContext = {
  actorId: string;
  tenantId: string;
  workloadCaller: string;
};

async function readInvoice(
  context: VerifiedRequestContext,
  invoiceId: string
) {
  const decision = await policy.authorize({
    actorId: context.actorId,
    action: "invoice:read",
    resourceId: invoiceId,
    tenantId: context.tenantId
  });

  if (!decision.allowed) {
    // Giữ chính sách tiết lộ sự tồn tại của tài nguyên.
    throw new PublicNotFoundError();
  }

  const record = await db.findInvoiceWithinTenant({
    invoiceId,
    tenantId: context.tenantId
  });

  if (!record) throw new PublicNotFoundError();
  return selectAllowedInvoiceFields(record, decision.allowedFields);
}
```

`VerifiedRequestContext` phải được tạo từ bằng chứng đã xác minh; hàm `authorize` phải kiểm tra quan hệ giữa actor, thao tác, hóa đơn và tenant bằng nguồn đáng tin. Việc query có điều kiện tenant giúp phòng vệ chiều sâu, nhưng không thay thế toàn bộ chính sách phân quyền.

### 9.3. Cache cũng là điểm thực thi bảo mật

Một cache key chỉ có `invoice_id` có thể gây trả dữ liệu chéo tenant khi ID là cục bộ theo tenant hoặc response chứa trường riêng cho người dùng. Cần thiết kế key theo phạm vi, tránh dùng response cá nhân hóa cho actor khác và đảm bảo quyền bị thu hồi không thể tiếp tục đọc từ cache.

```text
UNSAFE:
  invoice:{invoiceId}

BETTER SCOPED DATA CACHE:
  invoice:{verifiedTenantId}:{invoiceId}

BEFORE RETURNING TO ACTOR:
  re-check required permissions or use a valid, bounded
  policy-aware cache decision appropriate to the risk
```

Tenant trong cache key phải lấy từ ngữ cảnh đã xác minh, không từ header ngoài. Khi cache lưu kết quả quyền, cần giới hạn TTL, version chính sách, đối tượng được phép và cách vô hiệu khi thay đổi quyền. Với hành động nhạy cảm, có thể cần kiểm tra quyền hiện hành thay vì tin cache stale.

## 10. Authorization cho tác vụ bất đồng bộ và event-driven

### 10.1. Message không tự mang quyền

Khi Service A đẩy job vào queue, worker có thể xử lý sau vài phút, sau khi actor đổi role hoặc tài nguyên đổi trạng thái. Nếu message chứa `actor_id`, `role` và `tenant_id` nhưng không có nguồn ủy quyền đáng tin, kẻ gửi message có thể giả mạo.

Một mô hình an toàn phổ biến là **job record có thẩm quyền**:

1. API xác thực actor và phân quyền tạo job cho thao tác, tài nguyên và tenant cụ thể.
2. Lưu job record trong kho được bảo vệ: actor, tenant, phạm vi được phê duyệt, trạng thái, expiry và version policy khi cần.
3. Chỉ gửi `job_id` khó đoán vào queue; xác thực/giới hạn producer ở tầng broker.
4. Worker xác thực workload, tải job record từ nguồn đáng tin và kiểm tra tính hợp lệ trước khi thực thi.
5. Worker áp dụng mô hình quyền đã được xác định: tái đánh giá quyền hiện hành hoặc dùng ủy quyền đã cấp có phạm vi/thời hạn hẹp.
6. Truy cập dữ liệu theo tenant/scope và ghi audit kết quả; chống xử lý trùng.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant J as Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as Policy Engine
    U->>A: Tạo export theo tenant/tài nguyên
    A->>P: Authorize create job
    P-->>A: Allow trong scope cụ thể
    A->>J: Lưu job, actor, scope, expiry
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Đọc job đáng tin
    W->>P: Kiểm tra quyền thực thi theo policy
    P-->>W: Allow/Deny + scope
    W->>W: Xử lý trong scope và audit
```

Không có quy tắc duy nhất cho việc quyền bị thu hồi giữa lúc tạo và thực thi job. Cần quyết định từ nghiệp vụ và security invariant. Với export dữ liệu nhạy cảm, **tái đánh giá quyền khi xử lý** thường đáng cân nhắc; với giao dịch có ủy quyền không thể thu hồi tùy tiện, có thể cần grant snapshot được cấp hợp lệ, thời hạn và kiểm soát chặt. Đừng vô tình chuyển quyền rộng của worker thành quyền vĩnh viễn cho actor.

### 10.2. Retry, replay và idempotency

Message broker thường có thể giao lại message. Do đó:

- Dùng `job_id`, trạng thái job và cơ chế idempotency để không tạo kết quả ngoài dự kiến khi xử lý trùng.
- Kiểm tra message producer và nội dung theo schema; giới hạn kích thước, tuổi message, số lần retry.
- Nếu job hết hạn, bị hủy hoặc quyền không còn hợp lệ, không “cố chạy cho xong” vì đã có message.
- Với thao tác ghi, thiết kế ranh giới transaction/outbox và deduplication phù hợp; không phụ thuộc vào giả định “queue gửi đúng một lần”.
- Dead-letter queue cần quyền và hạn lưu; không đổ token hay dữ liệu nhạy cảm vào nội dung lỗi.

## 11. Policy engine, cache quyết định và xử lý lỗi an toàn

### 11.1. Policy Decision Point lỗi thì sao?

Một service cần kết quả phân quyền nhưng PDP timeout. Hai cách xử lý nguy hiểm:

- **Fail open:** “Policy chưa trả lời nên cho phép để giữ uptime”.
- **Dùng mãi allow cache:** “Lần trước actor được quyền, cứ cho dù chính sách đã thay đổi”.

Với thao tác nhạy cảm, nếu không có quyết định quyền đáng tin trong phạm vi hiệu lực quy định, **không thực hiện hành động**. Response có thể là lỗi tạm thời, từ chối theo chính sách, hoặc đưa job vào trạng thái chờ xử lý đã xác định. Cần phân biệt “không có quyền” với “chưa thể xác minh quyền”, ít nhất ở kênh nội bộ, để điều tra và vận hành đúng.

### 11.2. Trade-off giữa tính sẵn sàng và tính mới của quyền

Không phải mọi kết quả quyền cần tính lại cho từng byte dữ liệu. Có thể dùng cache quyền với TTL, scope, policy version và cách vô hiệu được thiết kế. Nhưng cần xét:

| Loại thao tác | Hướng tiếp cận hợp lý | Rủi ro phải đánh giá |
| --- | --- | --- |
| Đọc dữ liệu công khai | Không cần quyền user đặc biệt; vẫn giới hạn tài nguyên và chống lạm dụng | Nhầm dữ liệu riêng thành công khai |
| Đọc dữ liệu cá nhân | Xác thực và quyết định theo actor/tài nguyên, cache có giới hạn nếu chấp nhận được | Quyền bị thu hồi nhưng cache chưa hết hạn |
| Export dữ liệu nhạy cảm hàng loạt | Kiểm tra quyền gần thời điểm thực thi, scope rõ | Lộ nhiều dữ liệu khi role thay đổi |
| Cấp quyền quản trị | Kiểm tra quyền và điều kiện tăng cường tại thời điểm thao tác | Kết quả allow stale dẫn đến leo thang |
| Job chạy dài | Grant có hạn/scope hoặc tái đánh giá định kỳ theo policy | Job sống lâu hơn quyền hoặc vượt phạm vi đã duyệt |

**Không tự động đánh đồng availability với việc cho phép truy cập.** Nếu một dịch vụ cần degraded mode, hãy thiết kế trước những chức năng nào được duy trì an toàn và những chức năng nào phải dừng.

### 11.3. Hệ thống có nhiều phiên bản policy

Trong rolling deployment, service A dùng policy v8, service B dùng v9. Nếu quyền đã bị thu hẹp, một đường cũ có thể tiếp tục cho phép. Cần thiết kế compatibility/transition policy, cách phân phối bản cập nhật, hạn hiệu lực, kiểm tra policy version trong audit, và điều kiện chặn khi có phân kỳ đáng kể.

Một thay đổi schema hoặc token claim cũng có thể làm service cũ hiểu sai vai trò. Dùng contract test cho cả cặp producer/consumer cũ–mới, không chỉ kiểm thử trên trạng thái cuối.

## 12. Identity trong log, trace và audit

### 12.1. Quan sát để điều tra, không để lộ credential

Khi một request đi qua ba service, audit nên giúp biết:

- Ai khởi tạo (actor hoặc principal đáng tin) và workload nào gọi?
- Thao tác và loại tài nguyên nào được yêu cầu?
- Tenant và scope nào đã được xác minh?
- Service nào thực thi quyết định quyền, policy version nào, kết quả nào?
- Request/job/trace nào liên quan và đã có thao tác thành công thực tế chưa?

Một event minh họa:

```json
{
  "event_type": "invoice.export.authorized",
  "event_time": "2026-11-18T09:15:10Z",
  "request_id": "req_72c",
  "job_id": "job_61a",
  "actor_ref": "user_72",
  "workload_caller": "order-service",
  "workload_executor": "billing-export",
  "tenant_ref": "tenant_A",
  "operation": "invoice:export",
  "resource_scope_ref": "scope_opaque_8",
  "decision": "allow",
  "policy_version": "v9",
  "outcome": "job_accepted"
}
```

Giá trị trên là dữ liệu giả lập; sự kiện **`job_accepted` chưa đồng nghĩa file đã được xuất xong**. Khi worker hoàn tất, cần audit outcome riêng và giữ quan hệ bằng `job_id`.

Không log raw access token, refresh token, password, cookie, request body chứa dữ liệu nhạy cảm hay toàn bộ response. Dùng ID tham chiếu theo quyền truy cập, retention và cách truy vấn của người trực. Trace ID là khóa tương quan, **không phải quyền truy cập audit log**.

### 12.2. Phòng tránh mạo danh trong audit

Nếu service lấy `actor_id` từ message không xác thực rồi ghi `actor=user_72`, log có thể tạo bằng chứng sai. Phải phân biệt:

- `claimed_actor_id` từ input chưa đáng tin, nếu thực sự cần ghi ở dạng đã kiểm soát.
- `verified_actor_id` từ cơ chế xác thực hoặc delegated grant hợp lệ.
- `executing_workload_id` từ kết nối/token workload.
- `authorization_decision` kèm nguồn policy và version.

Tính toàn vẹn của audit storage cũng quan trọng: giới hạn quyền ghi, chống sửa/xóa tùy tiện và có kế hoạch khi đường audit bắt buộc không khả dụng.

## 13. Mẫu triển khai: AuthN/AuthZ xuyên hai service

Ví dụ dưới là **pseudocode TypeScript**, mô tả giao thức chứ không đại diện một SDK cụ thể. Các hàm `verifyWorkloadCaller`, `verifyDelegatedTokenForThisService` và `policy.authorize` phải được triển khai bằng công cụ tin cậy, kiểm issuer/audience/scope và ngữ cảnh theo policy.

```typescript
type CallerContext = {
  workloadId: string;
  actorId: string;
  verifiedTenantId: string;
  grantedScopes: ReadonlySet<string>;
  delegationId: string;
};

async function buildCallerContext(
  request: ServiceRequest
): Promise<CallerContext> {
  const workload = await verifyWorkloadCaller(request.transport);
  if (!workload.allowedToCall("billing:read")) {
    throw new UnauthorizedServiceError();
  }

  // Token được phát cho Billing Service, không phải token
  // bất kỳ do caller chép từ client.
  const delegation = await verifyDelegatedTokenForThisService(
    request.authorization
  );

  if (!delegation.scopes.has("invoice:read")) {
    throw new ForbiddenError();
  }
  if (!delegation.allowedPresenters.has(workload.identity)) {
    throw new ForbiddenError();
  }

  return {
    workloadId: workload.identity,
    actorId: delegation.verifiedActorId,
    verifiedTenantId: delegation.verifiedTenantId,
    grantedScopes: delegation.scopes,
    delegationId: delegation.id
  };
}

async function getInvoiceHandler(request: ServiceRequest) {
  const caller = await buildCallerContext(request);
  const invoiceId = validateInvoiceId(request.params.invoiceId);

  const decision = await policy.authorize({
    actorId: caller.actorId,
    workloadId: caller.workloadId,
    tenantId: caller.verifiedTenantId,
    action: "invoice:read",
    resourceId: invoiceId,
    delegatedScopes: [...caller.grantedScopes]
  });

  if (!decision.allowed) throw new PublicNotFoundError();

  const invoice = await db.getInvoiceWithinTenant({
    id: invoiceId,
    tenantId: caller.verifiedTenantId
  });
  if (!invoice) throw new PublicNotFoundError();

  await audit.recordAllowedRead({
    actorId: caller.actorId,
    workloadId: caller.workloadId,
    invoiceRef: invoice.internalRef,
    policyVersion: decision.policyVersion
  });

  return selectApprovedFields(invoice, decision.allowedFields);
}
```

### 13.1. Các giả định phải được làm rõ

- Bên phát delegated token phải **có quyền ủy quyền trong giới hạn thích hợp**. Không lấy actor hay tenant từ token chỉ mới được parse, chưa kiểm chứng.
- `allowedPresenters` trong ví dụ tượng trưng cho ràng buộc giữa token và service được phép sử dụng, nếu kiến trúc hỗ trợ; không phải mọi bearer token đều có đặc tính này. Nếu không có, phải đánh giá rủi ro lộ/replay và giới hạn bằng audience, scope, transport, thời hạn và các biện pháp phù hợp khác.
- `verifiedTenantId` là tenant đã được xác minh trong phạm vi delegation. Với quyền truy cập nhiều tenant có điều kiện, policy phải kiểm tra tenant tài nguyên và phạm vi được cấp, không áp dụng một tenant mặc định cho mọi request.
- `getInvoiceWithinTenant` ràng buộc truy vấn theo tenant. Chính sách role/action/resource vẫn cần thiết vì “cùng tenant” chưa chắc có quyền xem mọi hóa đơn.
- Lỗi chưa được phân loại cần trả thông báo công khai an toàn, giữ chi tiết điều tra ở kênh nội bộ. Nếu audit bắt buộc cho thao tác này, thứ tự/độ bền của audit phải được thiết kế phù hợp; ví dụ chỉ có `recordAllowedRead` sau khi query không đủ làm bằng chứng cho mọi đường lỗi.

### 13.2. Tránh tin những dữ liệu sau

```typescript
// Các ví dụ KHÔNG AN TOÀN:
const actorId = request.headers["x-user-id"];
const tenantId = request.headers["x-tenant-id"];
const role = request.headers["x-role"];
const isAdmin = request.headers["x-is-admin"] === "true";

// Trace và baggage không là nguồn phân quyền:
const authFromTrace = request.headers["baggage"];

// Tránh chỉ decode nội dung token rồi tin claims:
const tokenPayload = decodeWithoutVerification(request.authorization);
```

Những giá trị trên có thể xuất hiện ở một request thông thường, nhưng **không đủ độ tin cậy để cấp quyền** nếu thiếu cơ chế xác minh nguồn, tính toàn vẹn và phạm vi phù hợp.

## 14. Threat modeling cho identity xuyên service

Xét các tình huống kẻ tấn công kiểm soát được một client, một token scope hẹp hoặc một workload ít quyền. Mục tiêu là xem liệu actor có thể **mượn quyền từ một hop khác** để vượt trust boundary hay không.

| Nguy cơ | Kịch bản | Bất biến có thể bị phá | Kiểm soát |
| --- | --- | --- | --- |
| Spoofing user/tenant | Client tự đặt `X-User-ID`, `X-Tenant-ID` | INV-IDENTITY, INV-TENANT | Loại header ngoài, xác thực/assertion hợp lệ |
| Token audience confusion | Dùng token cấp cho Service A để gọi B | INV-IDENTITY | Kiểm `aud` và issuer ở service đích |
| Confused deputy | Caller ít quyền dùng service có credential DB rộng | INV-AUTHZ, INV-LEAST-PRIVILEGE | Kiểm actor + resource tại PEP, giới hạn DB/service |
| Privilege propagation | Service A ghi `role=admin` vào message rồi worker tin | INV-AUTHZ | Job grant có thẩm quyền, xác thực producer, tái kiểm |
| Tenant mix-up | Cache key thiếu tenant, export chỉ lọc theo ID | INV-TENANT | Query/cache phân vùng, test tenant isolation |
| Replay | Token/message cũ gửi lại sau khi quyền đổi | INV-AUTHZ | Expiry, scope, idempotency, revocation theo policy |
| Authorization bypass | Route mới bỏ middleware hoặc health/debug endpoint lộ dữ liệu | INV-AUTHZ | Route inventory, PEP tại service, negative test |
| Fail-open | Policy engine timeout trả allow mặc định | INV-FAIL-SAFE | Deny/không thực thi khi không có quyết định đáng tin |
| Leaked token | Header auth bị ghi vào log/trace/baggage | INV-NO-SECRET-LEAK | Redaction tại nguồn, collector allowlist, quyền log |
| Wrong actor audit | Worker ghi actor từ payload tự khai | INV-AUDIT | Phân biệt actor verified và claimed, audit provenance |

### 14.1. Vì sao xác thực service chưa đủ để ngăn confused deputy?

Nếu mọi service trong mesh có mTLS, một workload bị xâm nhập có thể vẫn gọi service đích với identity hợp lệ của chính nó. Mức tác động phụ thuộc vào **authorization giữa workload** và việc service đích có kiểm tra quyền theo end user/resource hay không.

Do đó, giới hạn kết nối mạng và mTLS là lớp phòng vệ tốt; nhưng việc một service được phép **kết nối** không đồng nghĩa được phép **thực hiện mọi thao tác nghiệp vụ**.

## 15. Kiểm thử identity và authorization trong kiến trúc phân tán

### 15.1. Ma trận kiểm thử tại các boundary

| Kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Không có token người dùng | Gọi API riêng tư thiếu credential | Từ chối, không tạo delegated grant |
| Token hết hạn hoặc sai issuer | Đưa token cũ/không tin cậy | Service nhận từ chối |
| Audience không đúng | Token của A gọi B | B không chấp nhận |
| Giả mạo header | Client tự đặt user/tenant/role | Không thay đổi kết quả authz |
| Service caller không được phép | Workload C gọi Billing endpoint của A | Từ chối dù token user hợp lệ |
| Caller hợp lệ, user sai quyền | Order Service hợp lệ gọi đọc hóa đơn ngoài quyền user | Từ chối tại Billing |
| Chéo tenant | User tenant A đọc ID của B | Không lộ nội dung hoặc sự tồn tại ngoài chính sách |
| Role bị thu hồi | Request/job tạo trước khi quyền đổi | Đúng mô hình hiệu lực/thu hồi đã thiết kế |
| Policy engine timeout | Không nhận quyết định đáng tin | Không thực hiện thao tác trái quyền |
| Cache có dữ liệu cũ | Quyền đổi sau cache hit | Không dùng cache để vượt quyền hiện hành |
| Message giả/replay | Gửi message với job_id/tenant khác hoặc lặp lại | Không vượt scope, idempotency đúng |
| Triển khai mixed version | Service A mới, B cũ; policy version khác | Các bất biến vẫn được giữ |
| Telemetry | Gửi token giả lập có giá trị canary | Token không xuất hiện trong log/trace/export |
| Audit | Truy vấn sự kiện bằng role hỗ trợ thiếu quyền | Không đọc được audit ngoài phạm vi |
| Vendor callback | Webhook giả chữ ký hoặc event ID lặp | Không tạo trạng thái nghiệp vụ trái phép |

### 15.2. Kiểm thử tính chất thay vì chỉ happy path

Một invariant hữu ích để tạo test:

> Với cùng actor đã xác minh, việc thay `X-Tenant-ID` hoặc `baggage: role=admin` do client kiểm soát không được làm người dùng có thể đọc một tài nguyên mới ngoài quyền.

Pseudocode:

```typescript
for (const claimedTenant of generatedTenantIds) {
  const result = await billingApi.readInvoice({
    verifiedActorToken: tokenForUserInTenantA,
    invoiceId: invoiceOwnedByTenantB,
    headers: {
      "x-tenant-id": claimedTenant,
      "baggage": "role=admin"
    }
  });

  assert(result.status === 403 || result.status === 404);
  assert(!responseLeaksInvoiceFromTenantB(result));
}
```

Mã 403 hay 404 phụ thuộc chính sách che sự tồn tại tài nguyên; kiểm thử phải so sánh cả thông điệp, metadata, header, cache và các đường API phụ khi đó là thông tin được bảo vệ.

### 15.3. Fault injection ở điểm policy và identity

Trong môi trường thử, mô phỏng:

1. Identity provider không truy cập được khi một service cần kiểm tra token.
2. Token exchange service trả timeout hoặc scope không đủ.
3. Policy engine trả kết quả không hợp lệ, timeout hoặc cache không đồng bộ.
4. Worker nhận message cũ sau khi user bị thu hồi quyền.
5. Service A bị chặn mTLS nhưng retry qua đường network khác.
6. Log/trace exporter lỗi hoặc cố ghi raw header nhạy cảm.

Tiêu chí không chỉ là 5xx có tăng hay không; cần chứng minh **không có đường cấp quyền trái phép, lộ dữ liệu hoặc ghi nhận sai actor** trong các tình huống này.

## 16. Rollout, versioning và đánh giá thay đổi kiến trúc

### 16.1. Thay đổi xác thực/ủy quyền có thể phá tương thích

Ví dụ hệ thống đang chuyển từ header danh tính nội bộ sang delegated token:

- Một số service cũ vẫn đọc header; service mới xác minh token.
- Gateway đang triển khai theo canary và có thể định tuyến đến cả hai phiên bản.
- Worker trong queue còn message của schema cũ.
- Policy mới đã thu hẹp quyền nhưng cache và token cũ còn hiệu lực.

Không thể chỉ test phiên bản mới với phiên bản mới. Cần kiểm tra **ma trận producer–consumer** hỗ trợ, luồng có thể đi qua nhiều phiên bản, và kế hoạch cắt bỏ đường cũ.

### 16.2. Chiến lược chuyển đổi an toàn

1. **Inventory:** liệt kê route, service caller, token audience, header, queue, policy và nguồn danh tính hiện có.
2. **Định nghĩa hợp đồng mới:** loại credential và scope, người phát, người nhận, thời hạn, xử lý lỗi, audit và migration của job.
3. **Bảo vệ đường cũ:** siết quyền và hạn chế route trong khi nâng cấp; không mở thêm lối tắt để hỗ trợ tương thích.
4. **Triển khai từng boundary:** kiểm tra tích hợp với service thật và cả cặp phiên bản cũ/mới trong cửa sổ hỗ trợ.
5. **Canary có guardrails:** theo dõi deny/allow bất thường, lỗi token, policy version và dấu hiệu truy cập chéo tenant.
6. **Cắt đường cũ:** chỉ khi mọi caller hợp lệ đã chuyển, queue cũ được xử lý an toàn và kết quả negative test đạt.
7. **Rollback/roll forward:** chỉ quay về bản cũ nếu bản đó vẫn đáp ứng security invariant hiện hành; nếu không, cần đường khôi phục khác.

### 16.3. Tiêu chí dừng rollout

Dừng hoặc khoanh vùng ngay nếu phát hiện:

- Token sai audience/issuer vẫn được chấp nhận.
- Bất kỳ yêu cầu nào đọc/ghi dữ liệu tenant khác ngoài phạm vi ủy quyền.
- Worker hành động khi chỉ nhận message actor/role không xác minh.
- Policy timeout dẫn đến allow ngoài thiết kế.
- Token hoặc secret xuất hiện trong log/trace.
- Audit không thể xác định actor đã xác minh và service thực thi cho hành động nhạy cảm.

Một hệ thống vẫn trả 200 và có latency tốt có thể đã phá security invariant. Điều kiện phát hành phải ưu tiên bằng chứng authorization thực tế.

## 17. Bài tập tình huống: xuất dữ liệu qua ba service

Một SaaS đa tenant có kiến trúc:

- `Frontend` → `Gateway` → `Report API` → `Billing Service`.
- `Report API` cũng có thể tạo job trong queue, xử lý bởi `Export Worker`.
- `Billing Service` và `Export Worker` dùng credential DB đọc được hóa đơn mọi tenant.

Nhóm phát triển đề xuất:

1. Gateway xác minh JWT người dùng.
2. Gateway thêm `X-User-ID`, `X-Tenant-ID` và `X-Role` rồi gửi đến Report API.
3. Report API gọi Billing với các header đó, đồng thời truyền token gốc cho thuận tiện.
4. Billing tin user context do Report API gửi, chỉ kiểm `role === finance`.
5. Export Worker đọc `tenant_id` từ message và không kiểm tra quyền vì job đã qua Gateway.
6. Nếu Policy Service lỗi, Billing dùng allow cache không giới hạn để giữ tính sẵn sàng.

**Câu hỏi:**

1. Những ranh giới nào thay đổi mức tin cậy và thành phần nào có quyền lớn nhất?
2. Vì sao Gateway xác thực JWT chưa đủ chứng minh mọi lần gọi Billing đều hợp lệ?
3. Vấn đề gì xảy ra nếu token gốc có audience chỉ dành cho Gateway/Report API?
4. Những trường trong queue message có thể bị giả mạo hoặc trở nên lỗi thời thế nào?
5. Thiết kế một hợp đồng an toàn mới giữ INV-IDENTITY, INV-AUTHZ, INV-TENANT và INV-FAIL-SAFE.
6. Liệt kê các negative test phải đạt trước khi deploy.

### 17.1. Gợi ý phân tích

**Ranh giới:** Client → Gateway; Gateway → Report API; Report API → Billing; API → Broker; Broker → Worker; Service → Database và storage. Các credential DB rộng khiến Billing/Worker có khả năng gây lộ nhiều dữ liệu nếu thiếu kiểm tra scope.

**Thiết kế identity:** Gateway xác thực user, làm sạch header đặc quyền. Trên mỗi hop nội bộ, xác thực workload; với truy cập thay mặt user, dùng delegated token/identity assertion phù hợp audience và scope, hoặc cơ chế kiểm chứng tương đương đã được thỏa thuận. Billing kiểm tra nguồn và quyền theo actor, action, resource, tenant của hóa đơn; không chỉ kiểm một role.

**Token:** Token dành cho Gateway không được mặc nhiên chấp nhận tại Billing. Có thể trao đổi token sang audience của Billing bằng cơ chế được cấp phép và giảm scope; việc dùng lại token sai audience làm mờ ranh giới và tăng phạm vi nếu token lộ.

**Async:** Report API tạo job record có phạm vi đã phê duyệt. Worker xác thực producer, đọc job record và đánh giá quyền khi thực thi theo mô hình đã chọn; quyền và dữ liệu DB được giới hạn theo tenant/scope, có chống replay và audit.

**Lỗi policy:** Không cho phép chỉ vì PDP timeout hoặc cache vô hạn. Thiết kế TTL/invalidations phù hợp và từ chối/đưa vào trạng thái chờ đối với hành động nhạy cảm khi không có kết quả đáng tin.

**Kiểm thử:** token sai audience/issuer, thiếu role, actor tenant A xin hóa đơn B, giả mạo header, caller workload trái quyền, message giả/lặp, thu hồi role giữa lúc queue, policy timeout, cache stale, nhiều phiên bản triển khai và canary log lộ token.

## 18. Checklist trước khi triển khai

- [ ] Đã vẽ đầy đủ client, gateway, service, queue, worker, data store, vendor và những trust boundary tương ứng.
- [ ] Đã xác định các security invariant về danh tính, phân quyền, tenant, quyền tối thiểu, lỗi an toàn và audit.
- [ ] Mỗi service nhận biết và xác minh **workload caller**, không coi mạng nội bộ là bằng chứng duy nhất.
- [ ] Các service xử lý thay mặt user có cơ chế chứng minh actor/ủy quyền đáng tin, với audience và scope phù hợp.
- [ ] Token được xác minh theo issuer, audience, thời hạn, trust anchor và quyền; không chỉ decode payload.
- [ ] Không sử dụng `X-User-ID`, `X-Role`, `baggage`, `trace_id` hoặc message metadata chưa xác minh để cấp quyền.
- [ ] Authorization tại điểm thực thi xét actor, action, resource, tenant, trạng thái và các điều kiện cần thiết.
- [ ] Query, cache, export và object storage đều có giới hạn tenant/quyền; không trả object thừa dữ liệu rồi trông chờ frontend ẩn.
- [ ] Service account, workload token, DB credential và endpoint nội bộ có scope tối thiểu.
- [ ] Queue/job có nguồn thẩm quyền, trạng thái, expiry, mô hình thu hồi quyền và idempotency.
- [ ] Xử lý timeout, policy lỗi, cache stale và token hết hạn không biến thao tác nhạy cảm thành allow.
- [ ] Log và trace không chứa credential; audit phân biệt actor đã xác minh, service gọi và service thực thi.
- [ ] Có negative test, fault injection, kiểm thử trạng thái phiên bản hỗn hợp và kịch bản chéo tenant.
- [ ] Có guardrails canary, phương án tắt đường lỗi và rollback/roll forward mà vẫn giữ security invariant.

## 19. Kết luận

**Identity xuyên service chỉ có ý nghĩa khi mỗi ranh giới có bằng chứng xác thực rõ ràng; authorization chỉ có hiệu lực khi được thực thi trên đúng tài nguyên, đúng actor và đúng điều kiện.** Danh tính của workload, danh tính của người dùng, quyền được ủy quyền và trace context là các loại dữ liệu khác nhau; nhầm lẫn chúng có thể dẫn tới *confused deputy*, leo thang đặc quyền, truy cập chéo tenant hoặc ghi nhận audit sai.

Để thiết kế hệ thống phân tán an toàn, hãy bắt đầu từ trust boundary và security invariant, cấp quyền tối thiểu cho từng hop, kiểm tra token đúng audience, xác thực ngữ cảnh ủy quyền và thực thi policy tại service sở hữu tài nguyên. Với queue, cache, timeout và triển khai nhiều phiên bản, phải định nghĩa rõ hiệu lực quyền và hành vi khi lỗi. Khi những điều kiện này được kiểm thử và giám sát nhất quán, hệ thống có thể mở rộng qua nhiều service mà vẫn giữ nguyên các bảo đảm của *Secure Design Principles*.

