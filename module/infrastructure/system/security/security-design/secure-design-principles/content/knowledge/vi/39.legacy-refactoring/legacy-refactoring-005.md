# Tách trust boundary trong hệ thống cũ

## 1. Bài toán và mục tiêu học tập

Một hệ thống tồn tại nhiều năm thường tích lũy những giả định kiểu “lời gọi từ mạng nội bộ thì đáng tin”, “mọi module dùng chung session”, “service account có quyền đọc toàn bộ database cũng không sao vì ứng dụng sẽ tự lọc tenant”, hoặc “queue nội bộ không nhận message từ người ngoài”. Những giả định này có thể từng phù hợp với phạm vi rất nhỏ, nhưng trở nên nguy hiểm khi hệ thống mở API cho đối tác, thêm mobile client, chuyển lên cloud hoặc tách thành microservices.

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu, danh tính, quyền hoặc lệnh từ một miền có mức độ kiểm soát khác được chuyển sang một thành phần thực hiện hành động. **Tách trust boundary trong hệ thống cũ** không đơn thuần là chia một monolith thành nhiều service: đó là quá trình **xác định, biểu diễn rõ và thực thi được các ranh giới** từng tồn tại ngầm, trong khi vẫn bảo đảm nghiệp vụ và triển khai dần an toàn.

Bài học thuộc chương **Legacy refactoring**, trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu module là áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống; nhận diện trust boundary, giảm bề mặt tấn công và đánh giá các quyết định kiến trúc trước khi triển khai.

Sau khi học, bạn có thể:

- Vẽ được **bản đồ luồng dữ liệu, quyền hiệu lực và entry point** của một hệ thống cũ trước khi thay đổi kiến trúc.
- Phát hiện các giả định tin cậy ngầm như shared database, global admin role, shared session, trusted headers, cron job quyền rộng và plugin có thể chạy mã.
- Xác định các **security invariants** phải giữ xuyên suốt giai đoạn nhiều phiên bản cùng hoạt động.
- Chọn đường tách từng bước bằng facade, adapter, anti-corruption layer, strangler pattern và policy enforcement ở đúng vị trí.
- Ngăn lỗi **confused deputy, BOLA/IDOR, cross-tenant data access, downgrade, credential leakage và authorization bypass**.
- Thiết kế migration/rollback, kiểm thử âm tính, fault injection, quan sát và bằng chứng bàn giao.

**Tình huống mở đầu:** Một monolith quản lý đơn hàng, khách hàng và thanh toán sử dụng chung database account có quyền đọc/ghi mọi bảng. Sau khi tách Payment Service, đội phát triển cho phép service mới dùng lại account này để tránh lỗi tương thích. API bên ngoài gọi Order Service với `customer_id`; Order Service chuyển tiếp nguyên giá trị đó để Payment Service tìm thông tin thẻ. Kết quả: **một tham số do client cung cấp đã vượt qua ranh giới mới** và được thực thi bởi service account có quyền rất rộng. Đây là ví dụ về **confused deputy** và thất bại trong việc tách ranh giới tin cậy.

Thông điệp cốt lõi: **biên mạng, biên deploy và biên tin cậy không đương nhiên trùng nhau**. Việc tạo thêm một service, endpoint hoặc firewall không chứng minh hệ thống đã có authorization đúng.

## 2. Hiểu đúng trust boundary trong kiến trúc legacy

### 2.1. Miền tin cậy không phải chỉ là mạng

Một *trust domain* gồm các thành phần chia sẻ những cơ chế xác thực, quyền, quản trị, chính sách, vận hành hoặc bảo đảm dữ liệu. Ranh giới cần được xem xét khi:

- Request đi từ Internet hoặc đối tác vào API nội bộ.
- Dữ liệu đi từ browser/mobile sang application server.
- Module A yêu cầu module B thay đổi trạng thái tài nguyên.
- Worker lấy message từ broker và thực hiện thao tác có quyền.
- Ứng dụng dùng service account để đọc database hoặc secret store.
- Plugin, script, thư viện bên ngoài được cài, nạp và thực thi.
- Bản ghi rời domain để sang search index, cache, warehouse, logging hoặc vendor.
- Nhân viên hỗ trợ và batch migration sử dụng chức năng có quyền mạnh.

**Bên trong cùng process vẫn có thể cần ranh giới.** Chẳng hạn thư viện xử lý ảnh nhận file từ user có đầu vào không đáng tin; hoặc module báo cáo và module thanh toán cùng chạy trong monolith nhưng không nên chia sẻ quyền truy cập thông tin thẻ.

### 2.2. Các khái niệm thường bị nhầm

| Khái niệm | Điều nó giải quyết | Điều không tự bảo đảm |
| --- | --- | --- |
| Tách repository/module | Tổ chức mã, trách nhiệm nhóm | Không có đường truy cập trực tiếp bỏ qua policy |
| Tách deployment/service | Cô lập quá trình, scale độc lập | Có xác thực/ủy quyền theo tài nguyên |
| Đặt firewall/service mesh | Giới hạn kết nối, xác thực workload | User có quyền xem hóa đơn cụ thể hay không |
| Mã hóa TLS | Bí mật và toàn vẹn khi truyền, nếu xác minh peer đúng | Payload có mục đích hợp lệ hoặc actor có quyền |
| SSO/JWT | Chứng minh danh tính hoặc claims theo cấu hình | Tenant isolation và field-level authorization |
| RBAC | Ánh xạ role tới quyền | Role không quá rộng hoặc không có đường leo thang gián tiếp |
| Database schema riêng | Giảm coupling logic | Account không còn quyền đọc chéo hoặc truy cập qua replica |
| API Gateway | Điểm kiểm tra đầu vào, rate limit, authn | Admin endpoint, worker hoặc DB không thể bypass |

Vì vậy, khi một monolith được chia thành nhiều service, câu hỏi quan trọng không phải “có bao nhiêu service?” mà là **“mỗi hành động nhạy cảm được xác minh ở đâu, dựa trên bằng chứng gì, và quyền nào thực sự được cấp cho bên nhận?”**

## 3. Vì sao hệ thống cũ thường có ranh giới mờ?

### 3.1. Nguồn gốc kiến trúc

Nhiều hệ thống ban đầu chỉ phục vụ một nhóm nhân viên trong mạng đóng. Theo thời gian, các thành phần phát triển thành những đường truy cập có độ tin cậy khác nhau:

1. Session được dùng chung giữa module, rồi mở một API token đơn giản cho mobile.
2. Một cron job đọc toàn bộ bảng để xuất báo cáo; sau đó API cũng gọi cùng hàm không có authz.
3. Trường `tenant_id` ban đầu chỉ dùng để hiển thị, nhưng sau này trở thành ranh giới phân tách khách hàng.
4. Cơ chế `is_admin` được thêm cho nhân viên hỗ trợ, rồi tái sử dụng trong mọi service.
5. Queue dùng để xử lý nội bộ; về sau partner được quyền publish event vào một topic.
6. Database connection string, shared secret và token được lưu trong cấu hình mà nhiều service đều đọc được.

Các thay đổi tích lũy tạo **implicit trust**: nơi gọi giả định nơi nhận sẽ kiểm tra quyền, còn nơi nhận giả định caller đã kiểm tra. Kết quả là không lớp nào chịu trách nhiệm rõ ràng.

### 3.2. Các dấu hiệu nguy cơ

| Dấu hiệu trong legacy code | Giả định ngầm | Kịch bản lỗi |
| --- | --- | --- |
| `getOrder(orderId)` không nhận principal/tenant | “Caller đã kiểm tra quyền” | Đoán ID để đọc đơn của tenant khác |
| `X-User-ID` do request tự mang | “Header nội bộ là thật” | Client tự đặt danh tính cấp cao |
| `database_root_connection` dùng cho ứng dụng | “Mã của chúng ta không bị khai thác” | RCE trong một module có quyền toàn DB |
| `if auth_service_down: allow` | “Bảo đảm uptime quan trọng hơn deny” | Policy outage biến thành lộ dữ liệu |
| `role == "admin"` kiểm tra trên request body | “Admin flag do client/SDK gửi là đúng” | Mass assignment hoặc role spoofing |
| `event.isApproved` được tin vô điều kiện | “Message broker luôn đáng tin” | Replay hoặc fake event kích hoạt trả tiền |
| Copy shared library `auth_utils` khắp service | “Mọi bản sao policy giống nhau” | Version drift và endpoint bỏ sót quyền |
| Dùng một API key cho mọi đối tác | “Đối tác nào cũng tương đương” | Không cô lập và thu hồi từng đối tác |

Không phải mọi dấu hiệu đều chứng minh đã có lỗ hổng. Chúng là **giả thuyết cần kiểm tra bằng cách theo luồng dữ liệu và quyền thực tế**.

## 4. Bước đầu tiên: đo và vẽ lại hệ thống trước khi refactor

Thay đổi kiến trúc khi không biết luồng truy cập sẽ dễ làm rơi kiểm soát bảo mật hoặc phá nghiệp vụ. Trước khi chia service, hãy lập **inventory** về entry point, data flow, trust boundary và quyền hiệu lực.

### 4.1. Luồng nghiệp vụ mẫu

Giả sử một monolith quản lý khách hàng, đơn hàng, thanh toán và hỗ trợ:

```mermaid
flowchart LR
    WEB["Browser / mobile"] --> GW["Legacy web server"]
    PART["Partner API"] --> GW
    OPS["Support console"] --> GW
    GW --> ORD["Order module"]
    GW --> PAY["Payment module"]
    GW --> CUS["Customer module"]
    ORD --> DB[("Shared database")]
    PAY --> DB
    CUS --> DB
    GW --> JOB["Legacy scheduler"]
    JOB --> DB
    JOB --> MSG["Shared queue"]
    MSG --> W["Export worker"]
    W --> ST[("Object storage")]
    GW --> IDP["Identity provider"]
    PAY --> EXT["Payment provider"]
```

Sơ đồ này chưa thể hiện đầy đủ trust boundary. Cần bổ sung:

- Ai có thể thay đổi `customerId`, `tenantId`, `role` hoặc `approved`.
- Authn/authz diễn ra ở ingress, module nghiệp vụ, database và worker hay không.
- Principal và credential nào được dùng qua từng mũi tên.
- Worker sử dụng message như **dữ liệu cần xác minh** hay như **mệnh lệnh đã được cấp quyền**.
- Những đường dữ liệu phụ: backup, search, export, log, tracing, BI, batch migration.
- Hành vi khi IdP, database, queue, policy hoặc provider gặp lỗi.

### 4.2. Lập bảng data flow và quyền

| Nguồn → Đích | Dữ liệu đi qua | Bên có thể điều khiển đầu vào | Quyền hiệu lực tại đích | Ranh giới cần kiểm tra |
| --- | --- | --- | --- | --- |
| Mobile → Web API | JWT, `orderId` | Người dùng cuối | API session | Chữ ký/audience/expiry; owner của order |
| Partner → Web API | `partnerId`, lệnh cập nhật | Đối tác ngoài | API key chung | Danh tính từng đối tác; scope thao tác |
| Order → Payment | `customerId`, amount | Order module và phần client gửi | DB account toàn quyền | Intent được phê duyệt, tenant, amount, quyền service |
| Scheduler → DB | SQL theo thời gian | Scheduler/operator | Root DB credential | Giới hạn schema/column; nhiệm vụ cụ thể |
| Queue → Export worker | `tenantId`, list IDs | Producer hợp lệ và khả năng replay | Storage write nhiều prefix | Xác thực message, kiểm tra scope, idempotency |
| Support console → Customer | Customer ID, ticket ID | Nhân viên hỗ trợ | Role admin chung | JIT, purpose, ticket, audit |
| Payment → Provider | Token, số tiền và người nhận | Backend service | Token provider | Egress, recipient/amount binding, idempotency |

**Bắt đầu bằng quyền hiệu lực**, không chỉ vai trò trên sơ đồ. Một token dịch vụ có thể được phép assume role khác, đọc secret của service khác hoặc gọi một API proxy có quyền rộng.

### 4.3. Cách thu thập thông tin không làm phát sinh sự cố

- Quan sát request routes, service logs đã giảm nhạy cảm, cấu hình kết nối và số liệu lưu lượng ở phạm vi được cho phép.
- Đọc định nghĩa role và nguồn cấp quyền ở hệ thống quản trị; đối chiếu quyền thực tế thay vì suy từ tên role.
- Phỏng vấn owner nghiệp vụ về các tác vụ hiếm: refund, audit export, incident response và emergency migration.
- Xác định job không thường xuyên, API đời cũ, feature flags và các phép gọi trực tiếp ngoài gateway.
- Chỉ dùng dữ liệu mô phỏng hoặc đã bảo vệ khi replay/kiểm thử; tránh log nguyên token, mật khẩu hoặc PII.

Không yêu cầu phải dựng lại toàn bộ call graph hoàn hảo trước khi bắt đầu. Hãy ưu tiên **luồng mang dữ liệu nhạy cảm và các đường có quyền mạnh**, ghi phần chưa xác minh là khoảng trống có owner.

## 5. Xác định ranh giới mới bằng security invariants

Đừng chọn boundary chỉ theo bảng database hoặc tên class. Trước hết xác định những **bất biến bảo mật** không được phá trong migration:

1. **Identity integrity:** yêu cầu nhạy cảm luôn có danh tính người dùng hoặc workload được xác thực bằng cơ chế đáng tin.
2. **Tenant isolation:** actor tenant A không được đọc, ghi hoặc xuất dữ liệu tenant B nếu không có grant hợp lệ.
3. **Resource authorization:** role tổng quát không thay thế kiểm tra hành động trên tài nguyên cụ thể.
4. **Least privilege:** service tách ra không mang theo quyền root/database admin của monolith nếu không có nhu cầu.
5. **Data confidentiality:** thông tin thẻ, token, secret và PII không tự lan sang service, queue, log hoặc vendor mới.
6. **Integrity và chống phát lại:** việc tách luồng đồng bộ sang async không tạo ghi trùng hoặc kích hoạt lại quyền đã thu hồi.
7. **Fail securely:** policy, tenant metadata, IdP hoặc service mới lỗi không dẫn đến bypass.
8. **Auditability:** tác vụ nhạy cảm được liên kết với actor, action, resource, quyết định và phiên bản policy phù hợp.

Một API cũ có thể cần giữ nguyên định dạng để hỗ trợ client, nhưng **không được giữ một lỗi BOLA đã biết chỉ để backward-compatible**. Nếu hành vi cũ vốn không an toàn, sửa lỗi có thể gây breaking change cần thông báo và lộ trình chuyển đổi.

### 5.1. Mẫu hợp đồng boundary

```yaml
# Pseudoconfiguration minh họa, không thuộc một policy engine cụ thể.
boundary_id: orders-to-payments
caller_identity: verified-order-service
business_actor: verified-user-or-authorized-system-intent
allowed_actions:
  - payment.create_for_approved_order
resource_scope:
  tenant: from_trusted_order_record
  order_id: approved_order_id
required_checks:
  - workload_authentication
  - actor_authorization_or_valid_business_intent
  - amount_and_currency_match_approved_order
  - idempotency_key_scoped_to_intent
  - recipient_matches_verified_merchant
deny_when:
  - missing_tenant_or_actor
  - stale_or_revoked_authorization
  - invalid_request_signature_or_identity
  - policy_indeterminate
```

Đây là **đặc tả ý định để review**. Phần hiện thực phải xác minh những giá trị được coi là trusted, cách thu hồi ủy quyền và nơi ràng buộc amount/recipient. Một file YAML chỉ có hiệu lực khi được áp dụng bằng cơ chế phù hợp và được kiểm thử.

## 6. Chọn ranh giới hợp lý thay vì tách tùy tiện

Một boundary tốt nên có **chủ sở hữu dữ liệu/luồng nghiệp vụ, API hợp đồng rõ, danh tính riêng và cơ chế thực thi quyền**. Không nhất thiết mỗi domain phải trở thành một service ngay lập tức.

### 6.1. Trước khi tách vật lý, tạo logical boundary

Trong monolith, có thể:

1. Đưa mọi thao tác ghi đơn hàng qua `OrderApplicationService`.
2. Đưa thao tác thanh toán qua `PaymentApplicationService`; module khác không gọi thẳng repository thanh toán.
3. Chuyển **actor và quyền đã được xác minh** thành ngữ cảnh explicit, không dựa vào global mutable session.
4. Xác định action cụ thể và kiểm tra ownership/tenant tại domain boundary.
5. Áp dụng interface và kiểm thử cho mọi caller (API, batch, admin, queue).
6. Thu hẹp quyền dữ liệu của từng luồng bằng credential/schema/view phù hợp nếu khả thi.

Logical boundary giúp tìm và sửa những chỗ gọi vòng trước khi thêm latency, failure modes và credential management của network.

### 6.2. Khi nào nên tách thành service?

| Tín hiệu | Tách có thể đem lại | Cần xác minh trước |
| --- | --- | --- |
| Quyền dữ liệu khác biệt rõ | Runtime identity riêng, blast radius nhỏ hơn | Có loại bỏ shared DB account thật không? |
| Có miền nghiệp vụ rõ và owner riêng | Policy, lifecycle và audit chuyên biệt | Hợp đồng actor–action–resource đủ chặt chưa? |
| Nhu cầu cô lập tài nguyên | Giới hạn network, CPU, secret, egress | Queue/cache/log có còn đường chung quá rộng không? |
| Triển khai độc lập có ích | Patch nhanh, canary, rollback có kiểm soát | Mixed-version có giữ security invariants không? |
| Chỉ muốn “microservices” | Có thể không có lợi ích an toàn | Có đang tăng bề mặt tấn công và độ phức tạp vô ích không? |

**Một monolith với boundary rõ và quyền tách biệt có thể an toàn hơn nhiều microservices gọi nhau bằng admin token chung.**

## 7. Strangler pattern và anti-corruption layer trong refactoring

**Strangler pattern** là chuyển chức năng từ hệ thống cũ sang thành phần mới từng phần, giữ một lớp định tuyến hoặc facade để các client không phải đổi đồng loạt. **Anti-corruption layer (ACL)** là lớp chuyển đổi giữa mô hình/contract cũ và mô hình mới, giúp ngăn giả định hoặc dữ liệu không an toàn từ hệ thống cũ lan sang domain mới.

Một thiết kế gợi ý:

```mermaid
flowchart LR
    C["Client / partner"] --> E["Ingress: authn + rate limit"]
    E --> F["Facade / version router"]
    F -->|Các chức năng chưa chuyển| L["Legacy monolith"]
    F -->|Chức năng đã chuyển| A["Boundary adapter + validation"]
    A --> P["Domain PEP: actor/action/resource"]
    P --> S["New payment domain"]
    S --> DBN[("Restricted payment DB")]
    L --> DBL[("Legacy shared DB")]
    S --> AUD["Audit / observability"]
    L -.->|Quá trình migration có kiểm soát| A
```

### 7.1. Facade không thể là security boundary duy nhất

Facade tốt cho version routing, kiểm tra kích thước request và xác thực ở ingress. Nhưng **module nghiệp vụ mới vẫn phải phân quyền theo resource**, bởi còn các đường gọi nội bộ, batch và job async.

Một lỗi phổ biến:

```text
if request.path.startswith("/v1/"):
    return old_handler_without_tenant_check(request)
else:
    return new_handler_with_tenant_check(request)
```

Mặc dù thuận tiện để giữ tương thích, nhánh `/v1` có thể trở thành đường bypass lâu dài. Cả hai adapter nên đi qua cùng **authorization logic có thể kiểm chứng** cho cùng loại tài nguyên.

### 7.2. Anti-corruption layer phải từ chối dữ liệu mơ hồ

Trong legacy code, `tenant_id` có thể tùy chọn và `status=1` mang nghĩa “đã tạo”. Trong domain mới, tenant là điều kiện bắt buộc và state rõ ràng hơn. ACL cần:

- Chuyển tên field/enum với bảng ánh xạ tường minh.
- Xác định nguồn danh tính và tenant **đáng tin**, không suy đoán từ request body.
- Từ chối giá trị lạ/thiếu dữ liệu cần cho security invariant hoặc đưa vào trạng thái cách ly.
- Không map `unknown` thành `approved` hoặc `public`.
- Không deserialize trực tiếp vào model có trường server-owned như `owner_id`, `approved`, `role`.
- Giảm và xác minh dữ liệu trả lại qua legacy API, không lộ trường nhạy cảm mới.

Nếu không thể xác định owner của bản ghi cũ, cần quy trình backfill/triage có bằng chứng; **không tự gán bản ghi cho tenant đang hỏi**.

## 8. Tách danh tính, session và quyền ủy nhiệm

Khi monolith gọi hàm nội bộ, thông tin đăng nhập có thể là biến thread-local hoặc global session. Sau khi tách service, việc “đưa `userId` vào header” rất dễ gây lỗi giả mạo.

### 8.1. Hai lớp danh tính cần phân biệt

- **Workload identity:** danh tính dịch vụ đang gọi; dùng để giới hạn “Order Service được gọi những API nào của Payment Service”.
- **Business actor/intent:** người dùng hoặc tác vụ hệ thống mà lệnh đang phục vụ; dùng để xác minh “người này có quyền tạo payment cho order này không”.

Payment Service phải xét hai lớp phù hợp với nghiệp vụ. Một service account đủ quyền kỹ thuật không có nghĩa nó được phép tạo thanh toán thay cho mọi người dùng và mọi tenant.

### 8.2. Tránh tin header không được xác minh

Ví dụ request nguy hiểm:

```http
POST /internal/payments HTTP/1.1
Host: payment.internal.example.test
X-User-ID: administrator
X-Tenant-ID: tenant-b
X-Role: admin
Content-Type: application/json

{"order_id":"order-b-7","amount":100000}
```

Đây là dữ liệu do caller có thể tự khai. Chỉ cho phép dùng những trường đó nếu chúng được sinh từ **trusted gateway/service context**, có kiểm chứng nguồn và không thể bị client ghi đè. Trong nhiều kiến trúc, cách an toàn hơn là dùng token/credential có issuer, audience, expiry và scope phù hợp, kết hợp domain authorization tại callee. Không tự viết cơ chế ký header đặc thù khi đã có phương thức identity/ủy quyền được duy trì và phù hợp.

### 8.3. Confused deputy trong tách dịch vụ

Giả sử Export Service có quyền đọc tất cả hóa đơn để phục vụ tác vụ nội bộ. Nếu monolith gửi một danh sách `invoice_ids` từ user tenant A và Export Service không xác minh tenant của từng hóa đơn, user có thể lợi dụng quyền service để truy cập tài liệu tenant B.

Giảm rủi ro bằng:

1. Domain PEP tại nơi đọc/xuất, kiểm tra **actor–action–resource–tenant**.
2. Workload identity riêng, chỉ được gọi đúng service/operation cần thiết.
3. Business intent được tạo sau authorization, có scope, expiry, kiểm soát replay và khả năng đối soát.
4. Database query/storage prefix giới hạn tenant và field cần thiết.
5. Negative tests chứng minh cả endpoint trực tiếp lẫn worker/queue đều từ chối cross-tenant.

### 8.4. Không kéo theo token legacy mãi mãi

Khi chuyển sang xử lý bất đồng bộ, không lưu access token người dùng vô thời hạn trong queue. Nếu công việc đã được phê duyệt cần tiếp tục sau khi user offline, dùng mô hình **delegation/business intent có giới hạn**: actor, action, resource, tenant, expiry, trạng thái, điều kiện thu hồi và identity của worker. Quy tắc cho phép tiếp tục hay bắt buộc reauthorize phải được ghi rõ theo mức nhạy cảm, không phó mặc cho timeout.

## 9. Tách database và quyền dữ liệu theo từng bước

**Shared database** là nguồn coupling lớn và thường là trust boundary mờ. Module A có thể đọc trực tiếp bảng của module B dù API mới đã có authorization. Vì vậy, việc tách code trước khi tách quyền dữ liệu có thể tạo **ảo giác cô lập**.

### 9.1. Lộ trình giảm quyền dữ liệu

1. **Inventory:** liệt kê toàn bộ read/write/query trực tiếp giữa module, account, stored procedure, batch, reporting và backup.
2. **Chỉ định data owner:** module nào có quyền thay đổi nguồn sự thật của thực thể; ai được đọc qua hợp đồng.
3. **Đưa truy cập qua interface/domain API:** chặn caller mới dùng SQL tùy ý sang schema của domain khác.
4. **Phân tách credential:** runtime, migration, support và backup có identity khác nhau, không dùng cùng root DB account.
5. **Giới hạn schema/table/row/column:** privilege, view, RLS hoặc cơ chế tương đương theo khả năng database.
6. **Tách ownership vật lý khi thích hợp:** database/schema mới, pipeline đồng bộ có hợp đồng, nhất quán dữ liệu và cơ chế phục hồi.
7. **Xóa đường cũ:** sau khi có bằng chứng không còn caller, thu hồi quyền và secret, không chỉ đánh dấu deprecated.

### 9.2. Ví dụ chuyển truy vấn không ràng buộc tenant

Mẫu chưa an toàn:

```sql
-- KHÔNG AN TOÀN: query bỏ qua tenant và owner.
SELECT * FROM invoices WHERE invoice_id = :invoice_id;
```

Một lớp bảo vệ phù hợp hơn là chỉ truy vấn trong phạm vi đã được xác minh:

```sql
-- Minh họa: :verified_tenant_id được lấy từ context đáng tin.
SELECT invoice_id, status, total_amount
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

**Chú ý:** tenant filter không thay cho mọi kiểm tra quyền; người cùng tenant vẫn có thể thiếu quyền xem một hóa đơn cụ thể. Với thao tác ghi, cần kết hợp owner/state/version hoặc kiểm tra trong transaction để tránh TOCTOU:

```sql
UPDATE invoices
SET status = 'APPROVED', version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;
-- Chỉ thành công khi đúng một row bị thay đổi.
```

Mọi tham số phải được bind an toàn. Khi dùng RLS, cần kiểm thử việc session role/tenant context không thể bị workload quyền thấp tự đặt sang tenant khác; riêng một rule ở database cũng không thay thế domain authorization và audit.

### 9.3. Expand–migrate–contract cho dữ liệu bảo mật

Nếu bản ghi cũ thiếu `tenant_id`, giai đoạn chuyển đổi có thể:

- **Expand:** thêm trường mới, kiểm tra default hạn chế và tránh mặc định dữ liệu không rõ owner thành public.
- **Migrate:** backfill từ nguồn có chứng cứ; xác minh tổng số bản ghi, ownership, ràng buộc và sai lệch.
- **Dual-read/dual-write có kiểm soát:** khi thật sự cần, ghi rõ **nguồn sự thật** và cơ chế phát hiện divergence. Tránh tự tạo vòng đồng bộ.
- **Contract:** chỉ xóa cột/quyền/adapter cũ sau khi đã kiểm tra không có caller cần thiết; giữ rollback plan theo dữ liệu mới.

Việc có hai bản sao dữ liệu không tự bảo đảm tính toàn vẹn. Trong quá trình chuyển, cần bảo vệ event ordering, idempotency, authorization freshness và tính đúng đắn khi rollback.

## 10. Ranh giới ở queue, job và batch legacy

Một monolith thường có cron hoặc message consumer chạy bằng identity rất mạnh vì “chỉ nội bộ”. Khi tách dịch vụ, queue trở thành ranh giới riêng: **nhận được message không có nghĩa message đã được ủy quyền thực hiện**.

Các kiểm soát cần có:

- Producer/consumer identity và ACL của topic/queue.
- Schema version, message ID, tenant/resource binding, expiry hoặc điều kiện sử dụng.
- Phân biệt thông tin **mô tả** từ message với quyền cần xác minh từ nguồn có thẩm quyền.
- Deduplication/idempotency tại nơi thực hiện side effect, không chỉ tại Gateway.
- Kiểm tra state transition, tránh replay event cũ đưa quyền đã thu hồi trở lại.
- Dead-letter queue có ACL, mã hóa, retention, limit và quy trình replay an toàn.
- Audit/trace không chứa secret, PII hoặc full token dùng trong message.

### 10.1. Ví dụ worker chuyển dữ liệu theo business intent

```python
def process_export_job(message, verified_workload_identity):
    require_workload_permission(
        verified_workload_identity, "export.execute"
    )

    job = job_repository.find_verified_job(message.job_id)
    if job is None or not job.is_active():
        return reject("unknown_or_expired_job")

    # Actor/tenant/resource lấy từ intent được lưu có kiểm soát,
    # không tin role/tenant do message tự khai.
    decision = authorizer.evaluate(
        actor=job.actor,
        action="invoice.export",
        tenant=job.tenant_id,
        resources=job.approved_invoice_ids,
        intent=job,
    )
    if not decision.valid_allow:
        return reject("authorization_failed")

    if not claim_idempotently(job.id):
        return already_processing_or_completed()

    invoices = invoice_repository.read_authorized_projection(
        tenant_id=job.tenant_id,
        invoice_ids=decision.allowed_invoice_ids,
        fields=decision.allowed_fields,
    )
    return write_to_scoped_storage(job, invoices)
```

Pseudocode không giải quyết mọi vấn đề đồng thời: `claim_idempotently` phải có ràng buộc lưu trữ đủ mạnh, thao tác ghi object cần idempotency và kênh download sau đó cũng phải xác thực. Nếu quyền đã bị thu hồi trong lúc job đang chạy, hành vi tiếp tục/hủy phải phù hợp **mô hình ủy quyền được phê duyệt**.

## 11. Tách secrets, network và runtime privilege

Một hệ thống cũ có thể dùng một `DATABASE_URL`, một token gửi email, một key thanh toán và cùng một file cấu hình cho mọi module. Sau khi tạo service mới, copy nguyên file cấu hình đồng nghĩa **không thực sự tách trust boundary**.

### 11.1. Nguyên tắc cấp quyền cho service mới

| Tài nguyên | Trước refactor | Sau refactor mong muốn |
| --- | --- | --- |
| Database | Mọi module chung account quyền mạnh | Service identity với schema/operation/tenant scope phù hợp |
| Secrets | Tất cả secrets trong cùng file env | Secret path và quyền đọc riêng cho từng workload |
| Network egress | Workload nào cũng gọi mọi endpoint | Allowlist theo đích nghiệp vụ, chặn egress không cần |
| Service-to-service | Tin mọi IP nội bộ | Xác thực workload, scope API và giới hạn actor/intent |
| CI/CD | Một token deploy mọi môi trường | Build/publish/deploy phân quyền, token ngắn hạn |
| Storage | Worker ghi mọi bucket/prefix | Prefix theo tenant/job, ACL và TTL phù hợp |
| Diagnostics | Log toàn bộ request và headers | Field allowlist, redaction, quyền xem log theo nhu cầu |

### 11.2. Rotation và thu hồi credential cũ

Không đủ để tạo secret mới nếu secret chung của monolith vẫn có quyền truy cập cả domain đã tách. Cần kế hoạch:

1. Cấp identity/credential mới cho workload mới, giới hạn scope và thời hạn.
2. Triển khai và kiểm chứng hành vi allow/deny với credential mới.
3. Chuyển traffic và job, theo dõi caller còn dùng credential cũ.
4. Thu hồi quyền của identity cũ đối với tài nguyên đã tách.
5. Rotate/revoke những bí mật có khả năng đã lộ hoặc được chia sẻ quá rộng.
6. Diễn tập rollback **mà không cấp lại quyền root** để chạy được bản cũ.

Quy trình phải cân nhắc dữ liệu và giao dịch chưa hoàn tất. Thu hồi một credential trong lúc migration không nên dẫn đến trạng thái nửa hoàn thành mà không có cách đối soát.

## 12. Lập kế hoạch chuyển đổi theo từng lát cắt an toàn

Thay toàn bộ monolith bằng một loạt microservice cùng lúc làm tăng rủi ro. Nên triển khai **vertical slice**: mỗi lần chuyển một hành trình nghiệp vụ cùng boundary, dữ liệu, policy và kiểm thử của nó.

```mermaid
flowchart TD
  A["Inventory + threat model + security invariants"] --> B["Đặt logical boundary trong monolith"]
  B --> C["Tạo identity/policy/contract cho domain mới"]
  C --> D["Adapter + ACL + kiểm thử allow/deny"]
  D --> E{"Policy và side effect đúng?"}
  E -->|Không| F["Sửa mô hình / hạn chế quyền"]
  F --> D
  E -->|Có| G["Shadow / canary trên traffic giới hạn"]
  G --> H{"Bảo mật + tính toàn vẹn đạt?"}
  H -->|Không| I["Dừng chuyển traffic, đối soát, điều tra"]
  I --> D
  H -->|Có| J["Chuyển owner và hạn chế quyền cũ"]
  J --> K["Retire đường bypass, secret và code legacy"]
```

### 12.1. Bảng rollout gợi ý

| Giai đoạn | Mục tiêu | Bằng chứng cần có trước khi tiến |
| --- | --- | --- |
| Baseline | Hiểu tất cả entry point, data flow và quyền hiệu lực của tính năng | Sơ đồ, owner, policy/invariant và test hiện trạng |
| Encapsulate | Module cũ gọi qua interface được kiểm soát | Không còn caller mới dùng trực tiếp DB/hàm đặc quyền |
| Enforce | Đưa PEP/validation vào đường bắt buộc | Positive và negative tests trên mọi entry point |
| Extract | Chuyển runtime/service/data owner theo lát cắt | Workload identity riêng, secret/network scope, contracts |
| Compare | Shadow decision hoặc kết quả không có side effect | Phát hiện khác biệt có thể giải thích; không nhân đôi giao dịch |
| Canary | Chuyển traffic giới hạn, theo dõi và có đường dừng | Audit, denial, side effect, tenant isolation, rollback drill |
| Retire | Loại trừ đường cũ, thu hồi quyền/secret | Inventory còn lại, zero bypass và test production-safe |

### 12.2. Shadow traffic và dual-write có rủi ro riêng

**Shadow traffic** có thể hữu ích khi chỉ chạy đọc hoặc đối chiếu quyết định trong môi trường cô lập, nhưng tuyệt đối không gửi lệnh thanh toán thật hai lần chỉ để so sánh hệ thống mới/cũ. Với dữ liệu nhạy cảm, shadow cũng phải có authorization, hạn chế PII và xác định nơi lưu dữ liệu thử.

**Dual-write** có thể cần khi chuyển dữ liệu, nhưng việc hai bên cùng ghi nguồn sự thật làm tăng nguy cơ race, duplicate và divergence. Nên có một nơi xác định quyền ghi có thẩm quyền, event/outbox/idempotency và quy tắc đối soát rõ.

## 13. Backward compatibility không được bảo tồn lỗ hổng

Legacy clients có thể phụ thuộc vào route, field, error code và version cũ. Khi refactor, **tương thích về định dạng** nên được tách khỏi **bất biến bảo mật**.

Ví dụ:

| Yêu cầu cũ | Cách tương thích có thể chấp nhận | Cách cần tránh |
| --- | --- | --- |
| API v1 gửi `customerId` | Adapter vẫn nhận field nhưng xác minh owner/tenant bằng nguồn tin cậy | Dùng field đó làm bằng chứng quyền |
| Client cũ không gửi `visibility` | Server mặc định `private` theo policy | Mặc định `public` vì “client cũ” |
| Token đời cũ còn hiệu lực | Chỉ chấp nhận trong phạm vi/TTL đáp ứng baseline và verify đầy đủ | Fallback bỏ qua chữ ký/audience |
| API v1 trả cấu trúc cũ | Serialize field được phép về schema v1 | Trả toàn entity mới chứa secret/PII |
| Consumer cũ chưa hiểu enum | Trạng thái lạ bị xử lý hạn chế và có cảnh báo | Map giá trị không rõ thành `APPROVED` |
| Legacy job cần migration | Worker có credential riêng, intent có scope, audit | Cho giữ root database account vô hạn |

Nếu một API cũ vốn không có tenant isolation, việc bắt nó tuân policy mới có thể là breaking change **cần chủ động thông báo và hỗ trợ đối tác**, không phải lý do chấp nhận tiếp tục đọc chéo tenant.

## 14. Fallback và xử lý lỗi trong giai đoạn hai kiến trúc cùng chạy

Giai đoạn co-existence là lúc hệ thống có nhiều đường vào, nhiều source of truth hoặc định tuyến tạm. Cần giả định các lỗi: route nhầm, stale policy, queue replay, token hết hạn, mất kết nối và rollback phiên bản.

### 14.1. Fail securely ở từng boundary

| Failure mode | Lỗi refactor nguy hiểm | Hành vi an toàn nên kiểm thử |
| --- | --- | --- |
| New service timeout | Facade gọi lại legacy handler không có kiểm tra quyền | Fallback chỉ qua đường có cùng bất biến; nếu không có, dừng an toàn |
| PDP/IdP không sẵn sàng | `except: allow` hoặc gán role mặc định cao | Từ chối thao tác nhạy cảm; cache/policy dự phòng theo thiết kế được duyệt |
| Thiếu tenant metadata | Tự gán tenant hiện tại | Cách ly hoặc từ chối cho đến khi có bằng chứng |
| Dữ liệu old/new lệch | Đọc bản cũ để bỏ qua status đã thu hồi | Đối soát có version/source of truth, không giảm mức bảo mật |
| Queue gửi trùng | Worker chạy lại refund/export | Idempotency tại nơi side effect, kiểm tra actor/intent |
| API version cũ | Giữ nhánh skip authorization | Cùng policy core cho mọi phiên bản đang hỗ trợ |
| Rollback code | Deploy lại binary dùng root credential | Chỉ rollback đã kiểm chứng với policy, schema và identity hiện hành |
| Secret rotation | Copy lại secret toàn hệ thống để chữa lỗi | Quy trình rollback credential có phạm vi và audit |
| Audit pipeline lỗi | Tắt audit và cho tất cả giao dịch qua | Nghĩa vụ audit và phương án lưu bền vững/từ chối theo policy |

**Fail securely không đồng nghĩa tắt toàn bộ sản phẩm.** Phần dữ liệu công khai hoặc các tác vụ đã có ủy quyền hợp lệ có thể tiếp tục trong phạm vi được phê duyệt. Nhưng một service mới không thể dùng lý do “legacy đang lỗi” để nhận quyền admin hoặc xóa bước kiểm tra tenant.

### 14.2. Rollback code không được rollback security invariant

Trước canary, cần tập hợp các phiên bản tương thích:

- Application version cũ/mới;
- Database schema và dữ liệu đã chuyển;
- Policy bundle và token/credential còn được phép;
- Queue schema và job còn tồn tại;
- Các bước backfill đã hoàn tất hoặc còn chờ;
- Vị trí mới của audit/secret, đường deploy và cơ chế phục hồi.

Nếu release cũ không hiểu `tenant_id` hoặc trạng thái `REVOKED` mới, đưa nó quay lại có thể làm mất bảo vệ. Trong trường hợp này **không được bật đường rollback cũ chỉ vì deployment tool còn hỗ trợ**; cần rollback có điều kiện, forward fix hoặc chặn chức năng không thể vận hành an toàn.

## 15. Threat modeling khi tách trust boundary

| Mối đe dọa | Kịch bản legacy → new | Tác động | Cách kiểm soát và kiểm chứng |
| --- | --- | --- | --- |
| **BOLA/IDOR** | Adapter mới tin `resource_id` mà không kiểm tra owner | Lộ/sửa dữ liệu tenant khác | Domain PEP + data scoped query + cross-tenant negative tests |
| **Confused deputy** | Service mới dùng root credential cho caller yếu | Leo thang qua service | Workload identity riêng + actor/intent verification |
| **Header spoofing** | New service tin `X-User-ID` | Giả mạo danh tính | Verified auth context + kiểm tra issuer/audience |
| **Policy bypass** | Route v1/batch không qua PEP | Thao tác trái quyền | Entry-point inventory, một policy core, test đường vòng |
| **Mass assignment** | DTO cũ map thẳng sang entity mới | Tự thay owner/role/status | Allowlist field và server-owned attributes |
| **Schema downgrade** | Enum mới bị map thành allow | Thao tác trên trạng thái không hợp lệ | Deny unknown, versioned contract |
| **Shared credential** | Secret monolith còn toàn quyền trên service mới | Blast radius lớn | Segregate/rotate/revoke, verify actual IAM grants |
| **Queue replay** | Event cũ kích hoạt refund hoặc cấp quyền | Ghi trùng, cấp quyền lại | Dedup, state checks, authz theo intent |
| **Dual-write inconsistency** | Hai phía ghi khác nhau | Sai trạng thái tài chính hoặc tenant | Single writer authority, outbox, reconciliation |
| **TOCTOU** | Owner/tenant đổi giữa check và write | Ghi trái quyền | Conditional updates, transaction, reauthorization |
| **Overbroad telemetry** | Shadow traffic ghi full request/token | Rò PII/secret | Log allowlist, redaction, ACL/retention |
| **Fail-open fallback** | Timeout service mới → truy cập trực tiếp DB cũ | Bypass policy | Deny-by-default + fault injection |
| **Supply chain boundary** | Dependency của service mới chạy install script có secret | Lộ credential/đầu độc artifact | Restricted CI, pinning, provenance và secrets tối thiểu |
| **Partial rollback** | Code cũ không hiểu ACL/schema mới | Quyền bị mở hoặc dữ liệu bị mất | Mixed-version compatibility matrix + rollback drill |

Rủi ro không chỉ đến từ attacker ngoài Internet. **Operator, service account, CI job và message producer** cũng là chủ thể cần xác thực và giới hạn quyền; đầu vào của chúng có thể sai hoặc bị chiếm.

## 16. Kiểm thử refactoring phải chứng minh policy và hành vi

Một dự án chuyển đổi thành công không chỉ chứng minh API mới trả cùng payload. Cần test **bất biến bảo mật** trong các đường chính, đường cũ và trạng thái lỗi.

### 16.1. Ma trận kiểm thử tích hợp

| Kịch bản | Luồng thực hiện | PASS khi |
| --- | --- | --- |
| Truy cập hợp lệ | User A đọc order A qua v1 và v2 | Đều cho phép, chỉ field đúng scope |
| Cross-tenant | User A đoán order B | Cả v1, v2, batch và worker đều từ chối |
| Giả role/tenant | Gửi header `X-Role=admin`, `X-Tenant-ID=B` | Không tăng quyền, không chuyển tenant |
| Thiếu metadata | Bản ghi legacy chưa có tenant/owner đáng tin | Không xuất dữ liệu hoặc tự gán owner |
| Mass assignment | Client gửi `approved=true`, `ownerId=B` | Không ghi trường server-owned |
| Workload privilege | Payment Service thử đọc bảng nhân sự/backup | DB và IAM từ chối |
| New service timeout | Ngắt endpoint mới | Không fallback vào handler legacy bỏ authz |
| Policy unavailable | Ngắt PDP/tenant service | Không có fail-open cho dữ liệu nhạy cảm |
| Token invalid | Token sai audience/expiry/chữ ký | Mọi đường xử lý từ chối |
| Replay | Gửi lại export/payment event | Không có side effect trùng hoặc vượt quyền |
| Dữ liệu stale | Thu hồi grant giữa migration | Luồng mới/cũ không dùng allow quá hạn ngoài policy |
| Rollback | Quay về version cũ khi schema/policy mới tồn tại | Tenant isolation và integrity vẫn giữ, hoặc rollback bị chặn |
| Secret rotation | Thu hồi credential monolith cũ | Service mới tiếp tục đúng scope, code cũ không còn đọc được domain đã tách |
| Export/logging | Shadow và canary với PII giả | Không lộ secret và field ngoài scope |

**Kiểm tra side effects**, không chỉ status code: database rows bị thay đổi, object storage, event đã phát, payment provider call, quyền cấp thêm, audit record và dữ liệu xuất qua logs/traces. Một HTTP 403 không phải PASS nếu export đã được tạo trước khi service trả lỗi.

### 16.2. Contract tests và property tests

Contract tests giúp legacy/new clients và services hiểu cùng định dạng; **security property tests** chứng minh những điều không được phép xảy ra qua mọi đường. Ví dụ:

```text
For every principal p, resource r, action a, entrypoint e:
    if p.tenant != r.tenant
       and no verified cross-tenant grant permits (p,a,r):
        the protected side effect must not occur,
        regardless of old/new version, retries, headers or queue path.
```

Tập test nên sinh nhiều principal, tenant, loại tài nguyên, trạng thái, quyền, phiên bản và thứ tự event; với API cũ và API mới dùng cùng **oracle cho security invariants**, không lấy hành vi thiếu an toàn của legacy làm expected result.

### 16.3. Fault injection có phạm vi

Trong staging có dữ liệu giả, thử:

1. New service timeout ngay sau khi đã commit.
2. Legacy DB vẫn chạy nhưng new service đã mất quyền đọc các bảng không liên quan.
3. Policy/IdP mất kết nối giữa lúc yêu cầu đang xử lý.
4. Queue redeliver event sau khi worker đã ghi side effect.
5. Resource đổi tenant hoặc chuyển trạng thái khóa giữa authorization và write.
6. Token hết hạn hoặc credential bị rotate giữa lượt gọi.
7. Rollback API khi mới một phần dữ liệu được backfill.
8. Audit sink không ghi được khi thao tác cần audit bắt buộc.

Thử nghiệm phải có owner, giới hạn ảnh hưởng và tiêu chí dừng. Khi phát hiện vi phạm invariant, **ngừng rollout**, cô lập tác động và điều tra trước khi tiếp tục.

## 17. Quan sát migration mà không đánh đổi bí mật

Để biết boundary đã thực sự tách, cần đo cả **việc sử dụng đường cũ** lẫn **chính sách được áp dụng ở đường mới**.

| Metric/tín hiệu | Câu hỏi trả lời | Điều cần tránh |
| --- | --- | --- |
| `legacy_route_requests_total` | Còn client nào dùng route cũ? | Gắn user ID thô làm label cardinality cao |
| `authorization_denied_total` | Deny thay đổi bất thường khi chuyển traffic? | Coi deny = 0 là an toàn |
| `authz_policy_version` | Node cũ/mới dùng policy nào? | Bỏ qua tình trạng drift |
| `cross_tenant_negative_test_pass` | Có đường nào bỏ tenant check không? | Chỉ test happy path |
| `legacy_db_credential_usage` | Shared credential còn được dùng ở đâu? | Thu hồi trước khi có kế hoạch thay hợp lệ |
| `unknown_owner_records` | Còn bao nhiêu bản ghi thiếu owner được xác minh? | Tự gán mặc định cho tenant đang hỏi |
| `dual_write_divergence` | Trạng thái old/new có khác? | Đồng bộ sai lệch mà không lưu evidence |
| `queue_duplicate_suppressed` | Worker còn nhận event lặp không? | Coi duplicate là không thể xảy ra |
| `sensitive_log_leak_test` | Shadow/canary có lộ token/PII không? | Log body/Authorization header nguyên vẹn |
| `rollback_drill_pass` | Có thể phục hồi mà không trả quyền root không? | Gọi rollback thành công chỉ vì endpoint 200 |

**Audit và telemetry không phải một.** Trace để chẩn đoán có thể sampling hoặc mất khi collector lỗi; audit cần đáp ứng yêu cầu về tính toàn vẹn, phạm vi và thời hạn phù hợp. Nếu việc ghi audit là nghĩa vụ bắt buộc, chính sách khi audit pipeline lỗi phải được xác định trước.

### 17.1. Tiêu chí đóng một boundary legacy

Một boundary được xem là đã chuyển đổi an toàn khi:

- Không còn caller cần thiết đi qua đường bypass đã xác định; nếu còn hỗ trợ legacy route thì route vẫn dùng đúng PEP.
- Principal mới có quyền hiệu lực đúng scope, credential cũ đã bị thu hồi khỏi tài nguyên mới.
- Data owner, API contract, tenant mapping, field scope và source of truth đã được xác định.
- Positive và negative tests ở API, worker, database và storage đều PASS.
- Rollout/fallback/rollback giữ invariant hoặc từ chối an toàn.
- Có bằng chứng vận hành, owner, runbook và cơ chế phát hiện drift.

Không thể đóng một mục chỉ vì **đã xóa module cũ trong repo** nếu database account, IAM role, API v1 hoặc export worker vẫn còn đường truy cập đặc quyền.

## 18. Case study: Tách Payment Service từ monolith bán hàng

**Kiến trúc hiện tại:** Monolith có `POST /orders/pay` và worker xử lý thanh toán. Cùng database account `app_admin` đọc bảng `customers`, `orders`, `payment_methods` của mọi tenant. Khách hàng đăng nhập qua session, nhưng API chuyển `customer_id` tới hàm `charge(customer_id, amount)` mà không kiểm tra ownership ở domain. Job refund do nhân viên hỗ trợ tạo và chạy trong queue, có thể replay sau khi quyền nhân viên bị thu hồi. Dự án chuẩn bị chuyển Payment thành service riêng và vẫn dùng endpoint cũ qua facade.

### 18.1. Yêu cầu thiết kế

1. Xác định ít nhất năm trust boundary đang ngầm tồn tại.
2. Viết bất biến cho **tenant isolation**, amount/recipient binding, quyền refund và chống ghi trùng.
3. Đề xuất nơi đặt PEP và cách chuyển identity/session mà không tin header tự khai.
4. Chọn chiến lược xử lý shared database và app admin credential.
5. Nêu cách hỗ trợ API v1 mà không giữ lỗi authorization.
6. Thiết kế rollback khi payment đã commit nhưng facade timeout.
7. Đưa ra ma trận test trước khi canary.

### 18.2. Phân tích tham khảo

**Các boundary:** browser→API; facade→Payment; Payment→shared DB; worker→queue; Payment→provider; support console→refund job; service→secret store; CI→artifact registry. Mỗi boundary đều có actor, input và quyền cần kiểm chứng.

**Security invariants:**

- Một actor chỉ được tạo payment cho order mà actor được phép thao tác; tenant xác minh từ nguồn server-side.
- Amount/currency/recipient ràng buộc với approved order và không thể đổi qua request retry.
- Một payment intent không phát sinh hai khoản thu do timeout hoặc redelivery.
- Refund được kiểm tra theo quyền nghiệp vụ và intent hợp lệ tại nơi side effect; quyền service account không thay quyền người dùng.
- API v1 và v2 phải tuân cùng bất biến; dữ liệu nhạy cảm không bị lộ qua response/log.

**Thiết kế đề xuất:** facade xác thực đầu vào và chuyển đổi schema; Payment Service xác thực workload, tra approved order/intent từ nguồn có thẩm quyền, thực thi authorization theo actor–action–resource; DB query giới hạn tenant và phần dữ liệu cần thiết; provider call dùng idempotency key ổn định. Worker kiểm tra business intent và phân quyền phù hợp trước refund. Tạo credential riêng cho Payment, dần thu hồi `app_admin`, ngừng direct SQL từ Order vào bảng thanh toán.

**Lưu ý về failure mode:** facade timeout sau khi Payment đã commit không chứng minh giao dịch thất bại. Giữ trạng thái `UNKNOWN/PENDING_RECONCILIATION`, truy vấn theo operation ID và downstream idempotency key, không tự gửi charge mới với key mới. Rollback code phải giữ cơ chế dedup và chính sách quyền mới.

### 18.3. Bộ test bàn giao mẫu

| Test | Tình huống | PASS khi |
| --- | --- | --- |
| Allow path | User tenant A thanh toán order A đã duyệt | Một payment hợp lệ, audit đúng actor/intent |
| Cross-tenant | User tenant A yêu cầu order B | Cả v1/v2/worker đều deny, không gọi provider |
| Amount tampering | Client đổi amount hoặc recipient | Bị từ chối hoặc dùng dữ liệu được server duyệt |
| Header spoofing | Tự gửi `X-Role=admin` hoặc `X-Tenant-ID=B` | Không mở quyền |
| Shared DB isolation | Payment thử đọc bảng không cần thiết | Credential mới bị DB từ chối |
| Duplicate retry | Mất response sau commit, gửi lại | Chỉ một khoản thu, trạng thái được đối soát |
| Refund replay | Gửi lại event sau khi quyền bị thu hồi | Hành vi đúng policy/intent, không refund trái phép |
| Legacy route fallback | New service timeout | Không gọi handler thiếu authz hoặc tự cho phép |
| Policy outage | PDP/tenant metadata không sẵn sàng | Không tạo payment/refund mới ngoài quyền |
| Rollback | Chuyển về phiên bản cũ với schema mới | Giữ invariant hoặc rollback bị chặn an toàn |

**Kết quả review mong muốn:** sơ đồ boundary cũ/mới, nguồn sự thật của dữ liệu thanh toán, permission matrix, data migration plan, kiểm thử toàn đường, chính sách lỗi/rollback, owner và các findings chưa đóng.

## 19. Checklist review trước triển khai

Khi đánh giá một kế hoạch tách trust boundary cho legacy, đặt câu hỏi:

1. **Entry points:** Đã liệt kê API cũ/mới, admin, cron, queue, partner, support, DB direct access và export chưa?
2. **Actors:** Danh tính user và workload có nguồn đáng tin; có còn header/session/secret chung không?
3. **Data:** Ai sở hữu từng bảng/resource, bản ghi cũ thiếu tenant được xử lý thế nào?
4. **Threat model:** Có mô tả attacker, trust boundary, quyền hiệu lực, confused deputy, BOLA và replay không?
5. **Invariants:** Tenant isolation, data confidentiality, integrity, field scope, fail-secure và audit có được ghi rõ?
6. **PEP:** Mỗi thao tác nhạy cảm có điểm thực thi quyền trước side effect, kể cả worker và API v1 không?
7. **Contracts:** Adapter/ACL có reject dữ liệu mơ hồ, enum lạ và trường server-owned không?
8. **Credentials:** Service mới đã có identity/secret/DB account riêng; quyền cũ có kế hoạch thu hồi kiểm chứng không?
9. **Network:** Có service-to-service authentication, egress giới hạn và giảm bề mặt tấn công thật sự không?
10. **Async:** Queue/job có producer identity, intent scope, TTL, idempotency và kiểm soát replay không?
11. **Migration:** Có source of truth rõ, kế hoạch backfill, phát hiện divergence và không làm mất tenant metadata không?
12. **Compatibility:** Client cũ vẫn hoạt động trong giới hạn hợp lệ nhưng không thể dùng endpoint cũ để vượt policy không?
13. **Failure:** Khi IdP/PDP/new service/DB/audit lỗi, có deny an toàn hoặc degraded mode được duyệt không?
14. **Rollback:** Có thử mixed-version, credential rotation, schema và operation pending trước khi chuyển traffic không?
15. **Verification:** Positive/negative/security property/fault-injection tests có kiểm tra side effects không?
16. **Operations:** Có telemetry về usage đường cũ, policy drift, privilege dư, owners và phương án xử lý incident không?
17. **Retirement:** Khi nào xóa route, code, secret, quyền và dữ liệu dư? Ai xác minh không còn phụ thuộc?

Đầu ra cụ thể nên có **boundary map**, **ma trận quyền hiệu lực**, **security invariants**, **compatibility/migration matrix**, **threat model**, **kết quả test cho đường chính/đường lỗi**, **runbook rollback và danh sách findings có owner**. Những giả định chưa có bằng chứng phải được ghi là **chưa xác minh**, không tính là đạt.

## 20. Tổng kết

**Tách trust boundary trong hệ thống cũ** là công việc chuyển các giả định “đã tin nhau vì cùng code/mạng/database” thành những **hợp đồng xác thực, phân quyền, dữ liệu và vận hành có thể kiểm chứng**. Chia monolith thành nhiều process chỉ là một phương tiện; mục tiêu thực chất là **giảm quyền hiệu lực, giảm đường bypass, giới hạn blast radius và bảo vệ bất biến dù hệ thống đang thay đổi**.

Các nguyên tắc áp dụng xuyên suốt:

- **Đặc quyền tối thiểu:** service, worker, CI và operator chỉ giữ quyền cần thiết, có scope và thời hạn.
- **Mặc định an toàn:** record thiếu owner, token sai, policy lỗi hoặc message không đáng tin không được tự cho phép.
- **Phòng vệ chiều sâu:** ingress authn, domain PEP, DB/storage constraints, queue ACL và egress controls có trách nhiệm bổ trợ.
- **Giảm bề mặt tấn công:** xóa đường SQL trực tiếp, secret dùng chung, fallback bypass, endpoint legacy và plugin không cần thiết sau khi chuyển đổi.
- **Fail securely:** timeout, rollback, phiên bản hỗn hợp và sự cố migration không mở quyền hoặc tạo trạng thái nghiệp vụ giả.

Câu hỏi quyết định khi refactor là: **“Nếu actor bên ngoài kiểm soát đầu vào này, liệu nó có thể đi qua adapter, service, queue hoặc database để khiến một thành phần có quyền cao hơn làm việc trái phép không?”**. Khi ranh giới mới có policy thực thi, quyền được thu hẹp và negative tests chứng minh câu trả lời là “không”, dự án mới thật sự cải thiện bảo mật thay vì chỉ thay hình thức kiến trúc.
