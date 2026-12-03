# Least privilege service

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

- Giải thích **least privilege service** là mẫu kiến trúc trong đó mỗi service hoặc workload chỉ được cấp những quyền tối thiểu cần thiết, đúng tài nguyên, đúng hành động, đúng môi trường và trong khoảng thời gian phù hợp.
- Phân biệt **đặc quyền của workload** với **quyền của người dùng cuối**; tránh dùng danh tính service có quyền rộng để thực hiện yêu cầu trái phép thay người dùng (*confused deputy*).
- Thiết kế giới hạn quyền theo nhiều lớp: IAM, service-to-service authorization, cơ sở dữ liệu, hệ thống thông điệp, mạng, secret, storage và quyền thao tác hệ điều hành/container.
- Xác định **trust boundary**, mô hình rủi ro, security invariant và các đường gọi có thể bypass kiểm soát.
- Thực hành xây dựng ma trận quyền, policy minh họa, phương án tách workload và kiểm thử cả trường hợp được phép lẫn bị từ chối.
- Đánh giá cách xử lý lỗi, thay đổi quyền, vận hành khẩn cấp và giám sát nhằm giữ nguyên bảo đảm an toàn khi service phát triển.

**Bối cảnh module:** Đây là bài trong chương *Secure architecture patterns* của mô-đun *Secure Design Principles*. Module yêu cầu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai. Mẫu *least privilege service* chuyển các nguyên tắc đó thành cách chia service, cấp danh tính, thiết kế giao tiếp và kiểm chứng quyền thực tế.

## 1. Least privilege service là gì?

**Nguyên tắc đặc quyền tối thiểu (principle of least privilege, PoLP)** yêu cầu một chủ thể chỉ có những quyền cần cho chức năng đã định, không nhiều hơn. Trong hệ thống phân tán, chủ thể có thể là người dùng, service account, tiến trình, job, function, container hoặc ứng dụng tích hợp. **Least privilege service** áp dụng PoLP đặc biệt cho **đơn vị thực thi và ranh giới dịch vụ**.

Ví dụ, một service chỉ gửi email xác nhận đăng ký:

- Cần gọi API gửi email với **quyền gửi** theo tên miền và template được duyệt.
- Có thể cần đọc một số trường liên hệ đã được chọn lọc từ service nghiệp vụ.
- **Không cần** quyền đọc toàn bộ database khách hàng, tạo người dùng quản trị, xóa bucket sao lưu, sửa cấu hình mạng hoặc triển khai production.
- Không cần giữ credential phát hành phần mềm trong cùng tiến trình với code xử lý template email.
- Khi provider gửi email lỗi, service không được dùng lỗi đó làm lý do truy cập dữ liệu ngoài quyền hay gửi sang nhà cung cấp mới chưa phê duyệt.

Điểm cốt lõi là giảm **quyền có thể thực sự sử dụng khi thành phần bị lỗi hoặc bị kiểm soát**, chứ không chỉ giảm số dòng trong file cấu hình quyền.

### 1.1. Các chiều của “tối thiểu”

| Chiều quyền | Câu hỏi cần trả lời | Ví dụ giới hạn |
| --- | --- | --- |
| **Chủ thể** | Service/workload nào có quyền? | Identity riêng cho `email-worker`, không dùng identity chung toàn cluster |
| **Hành động** | Được đọc, ghi, xóa, cấp quyền hay quản trị? | Chỉ `send_email`, không `manage_provider_accounts` |
| **Tài nguyên** | Quyền áp dụng cho bản ghi, bucket, queue, API nào? | Chỉ prefix `notifications/outbound/`, không toàn bộ storage |
| **Dữ liệu** | Service được thấy trường và tenant nào? | Chỉ email nhận và template ID, không toàn bộ hồ sơ |
| **Môi trường** | Có dùng được ở dev, staging, production? | Token staging không có hiệu lực tại production |
| **Thời gian** | Quyền được cấp và hết hạn khi nào? | Credential ngắn hạn cho tác vụ được phê duyệt |
| **Bối cảnh** | Điều kiện nào phải đúng? | Chỉ worker đã xác thực và job đã được ủy quyền |
| **Đường mạng** | Được liên lạc với đích nào? | Egress đến API email đã duyệt, không tự do đến Internet |
| **Khả năng ủy quyền** | Có được trao quyền tiếp không? | Không được tự mint token rộng hơn grant gốc |

Giới hạn theo một chiều không thay thế các chiều khác. Ví dụ chỉ có `read` nhưng trên **mọi tenant** có thể rất nguy hiểm. Một token chỉ tồn tại 10 phút nhưng có quyền xóa toàn bộ production cũng không phải “tối thiểu” chỉ vì nó ngắn hạn.

### 1.2. Vì sao chia service không tự tạo quyền tối thiểu?

Tách ứng dụng nguyên khối thành nhiều microservice giúp tạo chỗ để phân quyền, nhưng **không tự động** giảm quyền. Nếu tất cả service dùng cùng một root database credential, cùng secret cloud và có thể gọi mọi API nội bộ, một service bị xâm nhập vẫn có thể tác động toàn hệ thống.

Ngược lại, một ứng dụng nguyên khối được chia module và thực thi quyền chặt có thể có rủi ro thấp hơn nhiều microservice dùng chung identity và quyền rộng. Mẫu kiến trúc cần được đánh giá bằng **ranh giới quyền thực tế**, không phải số lượng service.

## 2. Đặt least privilege trong mô hình trust boundary

Xét kiến trúc SaaS xử lý đơn hàng:

```mermaid
flowchart LR
    C["Client không tin cậy"] --> G["API Gateway"]
    subgraph I["Miền dịch vụ"]
        G --> O["Order API"]
        O --> P["Payment Adapter"]
        O --> Q[("Job Queue")]
        Q --> E["Email Worker"]
        O --> D[("Order DB")]
        E --> N["Notification Store"]
    end
    P --> X["Payment Provider"]
    E --> Y["Email Provider"]
    O --> T["Audit / Telemetry"]
    P --> T
    E --> T
```

Các thành phần có trách nhiệm khác nhau:

- **Gateway:** xác thực client, chặn request rõ ràng không hợp lệ, thực thi rate limit và routing; không có nhu cầu đọc trực tiếp database thanh toán.
- **Order API:** kiểm tra actor có quyền tạo và xem đơn, truy vấn dữ liệu đơn đúng tenant; không cần credential gửi email hay khóa thanh toán toàn quyền.
- **Payment Adapter:** chỉ dùng quyền giao dịch được duyệt cho provider và dữ liệu thanh toán tối thiểu; không cần quyền quản trị nhân sự hay đọc toàn bộ tài khoản.
- **Email Worker:** xử lý job đã được kiểm soát, chỉ đọc thông tin cần cho thông báo và gửi email theo chính sách; không cần quyền sửa trạng thái thanh toán.
- **Audit/Telemetry:** nhận sự kiện đã lọc, không có quyền thực thi giao dịch hoặc cấp vai trò người dùng.

Mỗi mũi tên là một **đường đi của dữ liệu và thẩm quyền**. Cần xác định ai xác thực ai, quyền nào được chứng minh, service đích được làm gì, và điều gì xảy ra nếu đầu vào trên mũi tên đó bị giả mạo.

### 2.1. Ba tình huống không được đánh đồng

**Service A có quyền kết nối đến B** không đồng nghĩa A được gọi mọi method của B.

**Service B có credential đọc database** không đồng nghĩa mọi người dùng thông qua B được đọc mọi bản ghi.

**Một request đã được Gateway xác thực** không đồng nghĩa tất cả thao tác phía sau đều được ủy quyền. Chính service sở hữu tài nguyên thường cần kiểm tra action/resource/tenant tại điểm thực thi.

Vì thế, một least privilege service cần kết hợp **workload authorization** (service nào được gọi) với **business authorization** (tác vụ nào được phép thay mặt actor nào). Chỉ cấu hình mạng hoặc mTLS là chưa đủ.

## 3. Bắt đầu bằng security invariant, không bắt đầu bằng policy JSON

**Security invariant** là điều phải luôn đúng, bất kể service thay phiên bản, chạy ở node nào hoặc giao tiếp qua queue hay HTTP.

| Mã | Invariant | Cách chứng minh |
| --- | --- | --- |
| **INV-IDENTITY** | Mọi quyền nhạy cảm được gắn với danh tính service/workload đã xác minh | Test credential sai, service lạ và kết nối thiếu xác thực |
| **INV-AUTHZ** | Thao tác nhạy cảm chỉ được thực hiện nếu workload và actor có quyền phù hợp | Negative tests ở endpoint và tầng dữ liệu |
| **INV-TENANT** | Service không truy cập dữ liệu tenant khác ngoài phạm vi được cấp | Test tenant isolation với cùng ID cục bộ và actor khác nhau |
| **INV-SECRETS** | Một service không nhận hoặc đọc secret không cần cho nhiệm vụ | Kiểm tra mount/env/secret store, thử đọc với identity thực |
| **INV-EGRESS** | Dữ liệu bí mật không ra khỏi các đích được duyệt | Test network policy, adapter egress và payload minimization |
| **INV-FAIL-SAFE** | Khi xác thực/phân quyền không đáng tin, hành động nhạy cảm không thành `allow` | Fault injection với policy engine, token hoặc DB |
| **INV-AUDIT** | Hành động đặc quyền cao có sự kiện audit cần thiết, đúng danh tính và được bảo vệ | Kiểm tra event ở thành công, từ chối, lỗi và retry |

Bất biến nên được viết bằng **kết quả quan sát được**. Câu “Mọi service dùng JWT” không phải bất biến; JWT chỉ là một cách chuyên chở bằng chứng danh tính. Bất biến phù hợp hơn là “Service đích không thực thi thao tác nhạy cảm khi không xác minh được danh tính và quyền hợp lệ”.

## 4. Phân rã quyền trước khi tạo service

### 4.1. Lập ma trận trách nhiệm và quyền

Hãy chọn một use case, liệt kê các thao tác bắt buộc rồi chỉ cấp đủ quyền để thực hiện chúng.

| Workload | Tác vụ được phép | Data/API tối thiểu | Quyền không nên có |
| --- | --- | --- | --- |
| `order-api` | Tạo đơn và đọc đơn trong tenant được xác minh | `order:create`, `order:read`, trường đơn hàng được duyệt | Đọc secret provider thanh toán, sửa IAM |
| `payment-adapter` | Yêu cầu thu tiền/hoàn tiền trong giới hạn hợp đồng | Token provider scope hẹp, payment reference | Đọc toàn bộ profile khách hàng, quản trị cloud |
| `email-worker` | Gửi thông báo cho job hợp lệ | `queue:consume`, đọc payload đã lọc, `email:send` | Truy vấn trực tiếp mọi bảng user, xóa đơn |
| `report-worker` | Xuất báo cáo trong phạm vi được ủy quyền | Đọc dữ liệu đúng tenant/scope, ghi object xuất đã bảo vệ | Export mọi tenant theo header tự khai |
| `schema-migrator` | Chạy migration đã phê duyệt | Schema quyền cần cho migration trong cửa sổ bảo trì | Quyền schema admin vĩnh viễn cho application runtime |
| `security-auditor` | Đọc sự kiện audit theo phạm vi | Query log/audit đã giới hạn | Sửa/xóa sự kiện hoặc cấp quyền cho chính mình |

Một bảng “service nào cần gì” nên trở thành **nguồn đầu vào cho IAM, database grants, network policy, token scopes và test**. Nếu mỗi nhóm chỉ bảo vệ một lớp riêng mà không đối chiếu bảng quyền chung, quyền dư thừa dễ xuất hiện.

### 4.2. Phân biệt quyền của ứng dụng và quyền của người dùng

Ví dụ `report-worker` cần quyền kỹ thuật đọc báo cáo. Quyền này chỉ cho phép nó **đọc đúng những dữ liệu đã được ủy quyền cho job cụ thể**. Nếu service nhận payload `{"tenant":"B","all":true}` rồi thực thi bằng credential rộng, nó có thể bị biến thành *confused deputy*.

Mỗi yêu cầu phải kiểm chứng:

1. **Workload:** ai gọi service hoặc gửi message, bằng chứng có đáng tin và đúng môi trường không?
2. **Actor hoặc grant:** ai khởi tạo, scope được ủy quyền từ đâu, còn hiệu lực không?
3. **Action:** thao tác thật sự là đọc, export, sửa hay cấp quyền?
4. **Resource:** ID hoặc tập bản ghi thuộc tenant nào, có bị chọn bởi client không?
5. **Điều kiện:** policy version, hạn hiệu lực, trạng thái, giới hạn dung lượng, bước phê duyệt có phù hợp không?

Chỉ khi các điều kiện cần đều đạt, hệ thống mới được thực thi. Mọi request trong cùng một service không cần mức quyền giống nhau.

## 5. Workload identity và giới hạn quyền giữa các service

### 5.1. Danh tính phải riêng theo trách nhiệm

Một mẫu sai phổ biến là dùng **một service account chung** cho gateway, API, worker và job bảo trì. Cách này khiến hệ thống khó xác định nguồn thao tác, không thể thu hồi riêng một workload và làm tăng phạm vi thiệt hại.

Thay vào đó:

- Mỗi workload hoặc nhóm chức năng đồng quyền có **identity riêng**.
- Tách identity **production**, **staging**, **development**; token môi trường này không hoạt động ở môi trường khác.
- Giới hạn quyền gọi của từng identity trên API và tài nguyên cần thiết; tránh role `admin` hoặc wildcard khi có thể dùng quyền hẹp.
- Dùng credential ngắn hạn và cơ chế cấp phát/xoay vòng có kiểm soát khi nền tảng hỗ trợ.
- Hạn chế khả năng một workload tạo identity mới, giả mạo identity khác hoặc tự cấp quyền cho chính mình.

**Không nhất thiết một instance có một danh tính riêng.** Quyết định cấp danh tính theo service, job type hay instance phụ thuộc mục tiêu cô lập, vận hành và hạ tầng. Điều cần tránh là dùng chung identity giữa những tác vụ có mức rủi ro và quyền khác nhau.

### 5.2. mTLS và identity không thay thế authorization

mTLS có thể xác minh peer dựa trên chứng chỉ trong một hệ thống tin cậy. Tuy nhiên, chỉ việc service A có chứng chỉ hợp lệ **không chứng minh** A được phép gọi endpoint `POST /refund`.

Một service đích nên kiểm tra:

- Identity gọi đến có thuộc nhóm workload được phép và đúng môi trường không?
- Endpoint/action có nằm trong quyền của workload đó không?
- Nếu hành động thay mặt người dùng, delegated authority có hợp lệ, audience đúng service đích, scope đủ hẹp và còn hạn không?
- Tài nguyên cụ thể có thuộc phạm vi được phép, kể cả tenant và quyền theo trường dữ liệu không?

Một token được ký hợp lệ nhưng phát cho **audience khác** hoặc không đủ scope cũng không được chấp nhận. Không dùng `X-Role`, `X-User-ID` hoặc `trace_id` do caller tự đặt làm bằng chứng cấp quyền.

### 5.3. Tránh lan truyền đặc quyền qua chuỗi gọi

Khi Service A gọi Service B rồi C, một nguy cơ là **quyền tăng dần** do mỗi service có quyền runtime rộng hơn caller. Delegation cần bảo đảm:

- Quyền cấp tiếp **không rộng hơn** quyền mà hệ thống ủy quyền cho tác vụ.
- Token được phát cho đích cụ thể, thời hạn hợp lý và chủ thể được phép trình bày.
- Service đích đánh giá quyền theo resource/action, không chỉ tin vào kết luận “đã xác thực” từ hop trước.
- Có thể audit actor gốc, workload thực thi và grant dùng cho quyết định.

Nếu hạ tầng có token exchange hoặc delegated tokens, cần xác minh cả identity thực hiện exchange, phạm vi và chính sách phát token. **Token exchange không tự động đảm bảo đặc quyền tối thiểu.**

## 6. Đặt quyền tại điểm thực thi, không chỉ ở API Gateway

### 6.1. Gateway là một lớp phòng vệ

Gateway nên xác thực caller công khai, loại bỏ header nội bộ do client tự khai, giới hạn tốc độ và định tuyến có kiểm soát. Nhưng service sở hữu dữ liệu phải đảm bảo **không có đường thực thi phụ** đi quanh chính sách.

Ví dụ, endpoint `GET /customers/{id}`:

- Gateway biết user đã đăng nhập.
- Customer Service biết customer thuộc tenant nào.
- Policy Service hoặc logic tương đương biết actor được xem những trường nào.
- Data layer có thể tăng bảo vệ bằng giới hạn truy vấn theo tenant.

Nếu Customer Service chỉ tin rằng “request đi qua gateway” nên đọc theo ID bất kỳ, một batch job hoặc service ít quyền có thể gọi trực tiếp và vượt hàng rào.

### 6.2. PEP, PDP và nơi thực thi quyền

**Policy Enforcement Point (PEP)** là nơi chặn hoặc cho phép hành động. **Policy Decision Point (PDP)** cung cấp quyết định dựa trên ngữ cảnh. Có thể dùng thư viện nội bộ, dịch vụ chính sách riêng hoặc kiểm soát ở data layer; không bắt buộc một topology nhất định.

```mermaid
flowchart TD
    R["Request vào service"] --> I["Xác minh workload và identity/delegation"]
    I --> A["PEP: action, actor, resource, tenant"]
    A --> P["PDP hoặc chính sách đáng tin"]
    P -->|deny / unknown| X["Từ chối; không đọc dữ liệu nhạy cảm"]
    P -->|allow + scope| D["Truy vấn đúng tenant và trường"]
    D --> O["Response được lọc"]
    P --> T["Audit quyết định phù hợp"]
```

Cần đặt PEP trên **mọi đường**: REST/gRPC, queue consumer, admin endpoint, background export và API dùng nội bộ. Hạn chế của chỉ một PEP ở gateway là thiếu thông tin tài nguyên và không bao phủ những đường đi không qua gateway.

### 6.3. Quyền dữ liệu phải được áp dụng trước khi trả kết quả

**Không** query toàn bộ bảng rồi trả object có trường nhạy cảm đến frontend với hy vọng client ẩn các trường không được phép.

```typescript
// Pseudocode minh họa, không phải API của framework cụ thể.
async function readOrder(
  ctx: VerifiedWorkloadAndActor,
  orderId: string
) {
  const decision = await policy.authorize({
    workload: ctx.workloadId,
    actor: ctx.verifiedActorId,
    action: "order:read",
    resource: orderId,
    tenant: ctx.verifiedTenantId
  });
  if (!decision.allowed) throw new PublicNotFoundError();

  const order = await db.findOrderWithinTenant({
    orderId,
    tenantId: ctx.verifiedTenantId
  });
  if (!order) throw new PublicNotFoundError();

  return projectAuthorizedFields(order, decision.allowedFields);
}
```

Trong ví dụ này, `ctx` phải được tạo bởi cơ chế xác thực đáng tin; `findOrderWithinTenant` phải lọc bằng giá trị tenant đã xác minh. Policy không được đánh giá quyền dựa duy nhất trên ID và role do client tự đặt.

## 7. Quyền tối thiểu ở database và storage

### 7.1. Chia tài khoản kết nối theo mục đích

Một tài khoản database dùng chung cho mọi thao tác tạo ra rủi ro nghiêm trọng. Xem xét tách quyền:

- **Read-only service:** chỉ `SELECT` trên tập bảng/view cần thiết.
- **Write service:** chỉ `INSERT/UPDATE` trên bảng/tập trường thuộc trách nhiệm; hạn chế `DELETE` nếu không cần.
- **Reporting service:** dùng view đã giảm dữ liệu hoặc bản tổng hợp, không toàn bộ hồ sơ cá nhân.
- **Migration job:** quyền schema tạm thời trong quy trình được phê duyệt; không dùng credential migration cho runtime.
- **Backup/restore:** quyền và quy trình riêng, không nhập cùng identity với ứng dụng.

Quyền database là lớp giới hạn tác động khi code bị khai thác. Nếu API chỉ đọc đơn hàng nhưng DB credential có thể `DROP TABLE` hoặc đọc mọi bảng, mức độ thiệt hại khi API bị xâm nhập tăng nhiều lần.

### 7.2. Tenant isolation nằm ở cả truy vấn và chính sách

Ví dụ truy vấn:

```sql
-- @tenant_id phải lấy từ ngữ cảnh đã xác thực.
-- @order_id là ID tài nguyên cần kiểm tra thêm quyền.
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = @tenant_id
  AND id = @order_id;
```

Điều kiện tenant bảo vệ một lớp. Nhưng actor cùng tenant **không mặc nhiên được đọc mọi đơn**; policy cần xét vai trò, quan hệ hoặc trạng thái nghiệp vụ. Khi phù hợp, dùng row-level security, view hoặc ràng buộc tenant ở database như lớp phòng vệ bổ sung.

Cần kiểm tra thực tế: service role có vô tình **bypass RLS**, session tenant variable có lấy từ nguồn không đáng tin, migration job có quyền vượt giới hạn hay không. Không chỉ đọc file policy và kết luận an toàn.

### 7.3. Object storage và file export

Service xuất báo cáo nên:

- Ghi object chỉ vào bucket hoặc prefix được duyệt.
- Gắn object với tenant/job theo dữ liệu đã xác minh.
- Tạo URL tải về có hạn ngắn và scope phù hợp, hoặc để backend kiểm tra quyền trước khi cung cấp file.
- Không cấp quyền `list/read` toàn bộ bucket cho một service chỉ cần `put` file của job.
- Thiết lập retention, cleanup và audit phù hợp dữ liệu nhạy cảm.

Lưu ý: **prefix không tự động là boundary bảo mật** nếu IAM/storage policy không thực sự giới hạn quyền tại cấp đó. Phải kiểm thử với credential đúng của workload.

## 8. Quyền mạng: mặc định hạn chế nhưng không coi mạng là auth

### 8.1. Giới hạn ingress/egress

Một service xử lý PDF không nhất thiết cần truy cập mọi API nội bộ hoặc Internet. Network segmentation có thể:

- Chỉ cho traffic **ingress** từ API/worker được phép.
- Chỉ cho **egress** đến database, service và endpoint vendor thực sự cần.
- Giới hạn quyền đến metadata service, control plane và đường quản trị.
- Cô lập workload có mức tin cậy thấp và giảm nguy cơ lateral movement.
- Ghi nhận hoặc cảnh báo kết nối bị từ chối theo mức dữ liệu phù hợp.

```mermaid
flowchart LR
    G["Gateway"] --> A["Order API"]
    A --> D[("Order DB")]
    A --> P["Payment Adapter"]
    P --> V["Payment provider"]
    Z["Unrelated workload"] -. "Không được phép" .-> D
    A -. "Không cần" .-> M["Cloud control plane"]
```

Mặc định từ chối traffic không cần giúp giảm bề mặt tấn công, nhưng chính sách phải có ngoại lệ được thiết kế cho DNS, dịch vụ quản trị hoặc quan sát thiết yếu. Không nên tự khẳng định “deny all egress” là đầy đủ nếu làm hệ thống buộc phải tắt policy khi vận hành.

### 8.2. Network policy là một lớp, không phải nguồn phân quyền cuối

IP có thể thay đổi, pod có thể bị thay, workload ở cùng subnet có thể bị chiếm. Vì thế:

- Xác thực workload và phân quyền theo endpoint vẫn cần thiết.
- Không suy user role từ network origin.
- Với webhook từ vendor, cần kiểm tra bằng chứng xác thực phù hợp và chống replay theo giao thức.
- Với yêu cầu tải URL do user đưa, đánh giá SSRF, redirect, địa chỉ nội bộ/metadata và khả năng gắn credential vào request đến đích không được phép.

Một service có egress hạn chế vẫn có thể bị lạm dụng để gửi dữ liệu qua **đích hợp lệ** nếu payload không được kiểm soát. Data minimization và authorization phải nằm trước egress.

## 9. Secrets, runtime và khả năng thực thi

### 9.1. Secret là một quyền truy cập, không chỉ là dữ liệu cấu hình

API key, token, private key và credential database cho phép thực hiện hành động. Ai đọc được chúng có thể thường **mượn quyền** của chủ sở hữu credential.

Mẫu thiết kế tốt:

- Mỗi service chỉ nhận secret thật sự dùng; không mount toàn bộ vault hoặc dùng chung file môi trường production.
- Credential phải có scope, audience, thời hạn và cơ chế xoay vòng phù hợp.
- Không đặt secret trong image, source code, URL, log, trace, ticket hoặc message queue.
- Secret store/IAM phải kiểm tra identity workload trước khi trả secret; việc “biết tên secret” không phải quyền đọc.
- Tách credential phát triển, staging và production; không sao chép production secret sang test để tiện kiểm thử.
- Có runbook thu hồi và thay thế secret khi một service bị xâm nhập mà không gây lỗi lan truyền không kiểm soát.

### 9.2. Quyền của tiến trình/container

PoLP không kết thúc tại cloud IAM. Với runtime/container, cần đánh giá:

- Chạy với user không phải root khi ứng dụng không cần quyền root.
- Hạn chế Linux capabilities, quyền syscall và khả năng nâng quyền theo threat model và nền tảng.
- Dùng filesystem chỉ đọc hoặc giới hạn vùng ghi nếu phù hợp.
- Tránh mount host filesystem, runtime socket, credential node hoặc volume chứa dữ liệu của service khác nếu không cần.
- Giới hạn CPU/memory/process/time để dependency bị lỗi không làm cạn tài nguyên toàn môi trường.
- Tách tác vụ xử lý input nguy hiểm (ví dụ chuyển đổi tài liệu bên ngoài) vào sandbox/worker riêng khi có lợi ích cô lập rõ.

**“Chạy không root” không đủ nếu process vẫn có token cloud đọc toàn bộ dữ liệu.** Ngược lại, giảm quyền IAM không thay thế sandbox nếu dependency có thể khai thác host.

### 9.3. Dữ liệu đầu vào của dependency cũng bị giới hạn

Một thư viện xử lý CSV hoặc PDF trong cùng process có thể thừa hưởng quyền của service. Nếu nó chỉ cần bytes của một file và trả kết quả đã parse, không truyền cả đối tượng request cùng token, kết nối database và credential cloud cho callback của nó.

Với dependency ít tin cậy hoặc xử lý dữ liệu không tin cậy, có thể tách thực thi sang worker có **identity và network policy riêng**. Mục tiêu là giảm *blast radius* khi parser bị khai thác, không phải làm kiến trúc phức tạp tùy tiện.

## 10. Async jobs, queue và delegated privilege

### 10.1. Message không mặc định có quyền

Ví dụ Order API tạo job gửi thông báo. Một message gồm `tenant_id`, `recipient` và `template` do producer đặt không chứng minh job hợp lệ nếu bất kỳ producer trái phép nào cũng có thể publish. Broker ACL chỉ là lớp đầu; nội dung job vẫn cần được kiểm tra.

Một mẫu an toàn:

1. API xác thực người dùng và kiểm tra thao tác được phép.
2. API tạo **job record** tại kho có thẩm quyền, gắn actor, tenant, phạm vi, template, TTL và trạng thái.
3. Queue chỉ mang `job_id` hoặc payload ký/kiểm tra được theo giao thức đã chọn.
4. Worker xác minh producer/workload, đọc job record, kiểm tra điều kiện thực thi và phạm vi dữ liệu.
5. Worker dùng credential chỉ đủ gửi thông báo đã duyệt, không đọc tất cả hồ sơ theo ID tự khai.
6. Xử lý retry và idempotency; audit kết quả; không gửi lại vô hạn hoặc rò dữ liệu trong dead-letter queue.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant J as Job Store
    participant Q as Queue
    participant W as Email Worker
    participant S as Email Provider
    U->>A: Yêu cầu hành động
    A->>A: AuthN/AuthZ actor + tenant
    A->>J: Lưu job và scope đã phê duyệt
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Tải job trong phạm vi đáng tin
    W->>W: Xác minh trạng thái, TTL, policy
    W->>S: Chỉ dữ liệu email tối thiểu
    S-->>W: Kết quả gửi
    W->>J: Cập nhật outcome + audit
```

### 10.2. Quyền thay mặt user có thời hạn

Một tác vụ được tạo lúc 09:00 nhưng xử lý lúc 11:00 có thể gặp actor đã bị thu hồi quyền. Hệ thống phải quyết định trước:

- **Re-authorize at execution:** phù hợp với thao tác dữ liệu nhạy cảm khi quyền hiện hành là điều kiện bắt buộc.
- **Bounded delegation:** một grant có phạm vi/thời hạn rõ, được phát bởi authority đáng tin; có cơ chế chống lạm dụng và xem xét thu hồi.
- **System task:** không có actor người dùng trực tiếp, nhưng workload phải có quyền riêng, mục đích hợp lệ và phạm vi cố định.

Không có một chiến lược đúng tuyệt đối; **điều sai** là để worker dùng quyền rộng vô hạn vì “job đã qua API”. Quy tắc phải được đưa vào policy, schema job, log và test.

## 11. Cache, phiên bản policy và nguy cơ tích lũy quyền

### 11.1. Quyền lưu trong cache có thể hết hiệu lực

Một service kiểm tra quyền rồi cache `allow`. Sau đó quản trị viên thu hồi role của người dùng. Nếu service tiếp tục dùng kết quả cũ không giới hạn, một phần bất biến phân quyền có thể bị phá.

Giải pháp tùy mức rủi ro:

- Giới hạn TTL và scope cache theo actor, action, resource, tenant và phiên bản policy nếu cần.
- Vô hiệu cache hoặc truyền sự kiện thu hồi quyền ở những luồng nhạy cảm.
- Kiểm tra quyền gần thời điểm thực thi đối với xóa dữ liệu, cấp vai trò, chuyển tiền hoặc export lớn.
- Không mặc định dùng allow cache khi policy engine đang lỗi trừ khi có một mô hình quyền ngoại lệ được chứng minh, có hạn và phù hợp risk decision.
- Đo tỷ lệ stale decisions, policy errors và chênh lệch giữa nhánh code cũ/mới.

Cần phân biệt **cache dữ liệu** với **cache quyết định quyền**. Hai loại này có chính sách phân tách, hết hạn và kiểm chứng khác nhau.

### 11.2. Tài khoản service “tích lũy quyền”

Theo thời gian, người vận hành có thể cấp thêm quyền cho một identity dùng chung để sửa nhanh lỗi sản xuất. Quyền cũ không được gỡ sau khi chức năng đã chuyển, làm **privilege creep**.

Một quy trình tối thiểu:

1. Thay đổi chức năng phải cập nhật bảng quyền mong muốn.
2. Quyền thêm cần owner, phạm vi, lý do và thời hạn rà soát nếu là ngoại lệ.
3. Giám sát quyền được **cấp** và quyền thật sự **sử dụng**, nhưng không coi “chưa từng dùng” là căn cứ duy nhất để xóa mà không kiểm chứng nghiệp vụ.
4. Khi loại bỏ endpoint hoặc chuyển data store, thu hồi quyền cũ cùng migration plan.
5. Kiểm thử negative cases để bảo đảm quyền không được mở rộng trở lại.

## 12. Mặc định an toàn và fail securely khi dependency lỗi

**Fail securely** trong least privilege service không nhất thiết là trả 500 cho mọi sự cố. Ý nghĩa quan trọng là **lỗi không được tăng thẩm quyền hoặc làm lộ dữ liệu**.

| Điều kiện lỗi | Phản ứng cần tránh | Hành vi thiết kế an toàn |
| --- | --- | --- |
| Không xác minh được token | Tin user/tenant trong header để tiếp tục | Từ chối hoặc trả lỗi phù hợp, không thực thi thao tác nhạy cảm |
| PDP timeout | Mặc định `allow` để giữ uptime | Không thực thi nếu thiếu quyết định đáng tin; đánh dấu trạng thái chưa xác minh |
| Secret provider ngừng hoạt động | Dùng credential admin hardcode trong image | Giới hạn retry/cache secret theo policy; không tạo đường bypass |
| DB read-only hoặc mất kết nối | Chuyển sang account quản trị DB dùng chung | Trả trạng thái tạm thời hoặc chuyển job chờ, giữ quyền tối thiểu |
| Queue backlog | Bỏ kiểm tra scope để xử lý nhanh | Giới hạn công suất, retry theo job hợp lệ và backpressure |
| Email provider lỗi | Gửi dữ liệu sang vendor bất kỳ không được duyệt | Retry có giới hạn hoặc trả lỗi, chỉ dùng fallback đã thỏa thuận |
| Audit bắt buộc không ghi được | Tiếp tục thao tác đặc quyền cao như bình thường | Theo yêu cầu nghiệp vụ: dừng/từ chối hoặc dùng cơ chế audit bền vững được phê duyệt |
| Service overload | Mở endpoint debug/admin không xác thực | Sử dụng giới hạn tài nguyên và cơ chế vận hành đã phân quyền |

Điều quan trọng là phân biệt **telemetry chẩn đoán có thể bỏ có kiểm soát** với **audit bắt buộc theo chính sách**. Không phải mọi lỗi log đều khiến nghiệp vụ phải dừng, nhưng không được đánh tráo yêu cầu audit bằng cách gọi trace là “đủ”.

### 12.1. Degraded mode không cần thêm quyền

Một dịch vụ gợi ý sản phẩm không khả dụng có thể cho trang bán hàng chạy với đề xuất tĩnh. Nhưng degraded mode không nên cho phép:

- Xem dữ liệu cá nhân khi service phân quyền không hoạt động.
- Tạo order không kiểm soát tenant.
- Dùng một service account admin để gọi thay hàng loạt service.
- Gửi PII đến endpoint dự phòng chưa được thẩm định.

**Khả năng chịu lỗi phải được thiết kế trước**, không được tạo bằng cách tắt kiểm soát khi sự cố xảy ra.

## 13. Từ thiết kế quyền sang cấu hình và triển khai

### 13.1. Policy minh họa độc lập nhà cung cấp

Đây là **pseudocode cấu hình**, không phải schema IAM của một cloud cụ thể:

```yaml
workload: notification-worker
environment: production

identity:
  kind: workload-identity
  audience: notification-service

allowed_actions:
  - action: queue.consume
    resource: notifications.outbound
  - action: job.read
    resource: notifications.authorized-jobs
  - action: email.send
    resource: approved-template-sender

network:
  ingress:
    - from: job-runner-control
  egress:
    - to: email-provider-api
    - to: job-store-api
    - to: approved-telemetry-collector

secrets:
  readable:
    - production/notification-provider-send-token

explicitly_denied:
  - iam.modify
  - cloud.admin
  - database.all-tenants-read
  - object-storage.delete-backups
```

Trong hệ thống thực, cần ánh xạ từng dòng vào IAM, network policy, secret ACL và cơ chế workload identity của nền tảng. **Không** xem một file YAML đẹp là bằng chứng quyền đã được thực thi: quyền thực tế còn phụ thuộc role binding, trust policy, namespace, node identity và policy chồng lấn.

### 13.2. Pseudocode kiểm tra quyền runtime

```typescript
type VerifiedContext = {
  workloadId: string;
  actorId: string | null;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

async function sendOrderNotification(
  ctx: VerifiedContext,
  jobId: string
) {
  // ctx phải do lớp auth đáng tin tạo, không từ header client.
  if (ctx.workloadId !== "notification-worker") {
    throw new ForbiddenError();
  }

  const job = await jobs.loadVerifiedJob(jobId);
  if (!job || job.status !== "READY" || job.isExpired) {
    throw new PublicNotFoundError();
  }

  const decision = await policy.authorize({
    workload: ctx.workloadId,
    actor: job.authorizedActor,
    action: "notification:send",
    tenant: job.verifiedTenant,
    resource: job.id,
    scope: job.allowedTemplate
  });

  if (!decision.allowed) throw new ForbiddenError();

  const payload = buildMinimumApprovedEmailPayload(job);
  const result = await emailAdapter.sendApprovedTemplate(payload);

  await jobs.recordOutcome(job.id, result.safeStatus);
}
```

Các hàm trong ví dụ cần được triển khai thật và kiểm thử. Đặc biệt:

- `loadVerifiedJob` không được chỉ đọc dữ liệu do một message không đáng tin cung cấp.
- Kiểm tra `ctx.workloadId` không thay thế việc xác minh identity của kết nối và quyền của workload ở hạ tầng.
- Nếu cần quyền người dùng tại thời điểm thực thi, `policy.authorize` phải đánh giá quyền theo mô hình được chọn; `authorizedActor` không tự tạo được quyền.
- Adapter chỉ gửi các trường đã được duyệt và xử lý lỗi provider không lộ secret.
- Chuyển trạng thái job và idempotency phải được thiết kế để chịu retry mà không gửi trái phép hoặc gửi trùng ngoài hợp đồng.

### 13.3. Duyệt quyền như một thay đổi kiến trúc

Một yêu cầu “cho service quyền đọc mọi bucket để tiện tích hợp” phải qua quy trình đánh giá:

- Vì sao chức năng yêu cầu quyền đó?
- Có cách giới hạn theo object/prefix, thao tác, tenant, thời gian hay delegated grant không?
- Có thể tách job đặc quyền cao khỏi service công khai không?
- Ai phê duyệt ngoại lệ, hạn hiệu lực và khả năng thu hồi?
- Nếu service bị chiếm quyền, tối đa kẻ tấn công làm được gì?

Nếu không thể trả lời, chưa đủ cơ sở để cấp quyền rộng.

## 14. Kiểm thử least privilege bằng bằng chứng thực tế

Chỉ nhìn role name `read-only` là không đủ. Cần thử hành động bằng **chính credential** của workload trong môi trường kiểm soát.

### 14.1. Ma trận kiểm thử dương tính và âm tính

| Kiểm thử | Tác vụ | Kết quả kỳ vọng |
| --- | --- | --- |
| Đúng quyền | Email Worker tiêu thụ job hợp lệ, gửi template đã duyệt | Thành công, không vượt phạm vi |
| Sai queue | Email Worker truy cập queue thanh toán | Bị từ chối |
| Sai secret | Email Worker yêu cầu DB root credential | Bị từ chối, không lộ tên/giá trị secret |
| Sai action | Order API thử thay IAM role | Bị từ chối |
| Sai môi trường | Token staging truy cập endpoint production | Bị từ chối |
| Chéo tenant | Worker dùng job giả ghi tenant B | Không đọc/gửi dữ liệu tenant B ngoài quyền |
| Giả mạo metadata | Client gửi `X-Role: admin` hoặc `baggage: tenant=B` | Quyền không thay đổi |
| Sai workload caller | Service không liên quan gọi method quản trị | Bị từ chối dù cùng cluster |
| Chỉ biết ID | Caller biết `job_id` hoặc object ID của người khác | Không dùng ID đơn thuần làm quyền |
| Cache stale | Quyền bị thu hồi nhưng cache chưa hết hạn | Không vượt policy hiệu lực theo mô hình đã duyệt |
| Dependency timeout | Policy engine không trả quyết định | Không mặc định `allow` |
| Outbound không hợp lệ | Parser/worker gọi địa chỉ ngoài allowlist | Bị chặn hoặc không thể thực hiện |
| Log/trace | Truyền token/PII giả lập theo test | Không xuất hiện ở telemetry không được phép |
| Thay đổi quyền | Cấp thêm rồi thu hồi một permission | Quyền hiệu lực và audit phản ánh đúng |
| Rollback | Chuyển về phiên bản trước | Không mở lại quyền rộng đã loại bỏ |

Các test phải được áp dụng cả với **đường không đi qua gateway**: job, callback, admin endpoint, health/debug route và bulk import/export. Một service có thể hoàn hảo trên happy path nhưng vẫn có endpoint cũ vượt quyền.

### 14.2. Fault injection và test trạng thái quá độ

Mô phỏng:

1. Identity provider không cấp được workload token.
2. Policy service timeout hoặc phản hồi malformed.
3. Secret bị thu hồi giữa lúc chạy job.
4. Database chỉ còn quyền read-only hoặc mất kết nối.
5. Queue giao lại message cũ sau khi quyền người dùng bị thu hồi.
6. Trong rolling deploy, service mới có identity mới nhưng một replica cũ còn giữ role rộng.
7. Người vận hành bật feature flag hoặc rollback về phiên bản trước khi policy đã thay đổi.

Kiểm tra **security invariant** trong từng tình huống, không chỉ latency, số lỗi 5xx hay kết quả build. Với chuyển quyền, nên thực hiện kiểm thử ở môi trường có cấu hình quyền gần production, nhưng sử dụng dữ liệu và credential thử an toàn.

### 14.3. Property-based test minh họa

```typescript
for (const claimedTenant of generatedTenantIds) {
  const response = await api.getOrder({
    verifiedToken: tenantAUserToken,
    orderId: tenantBPrivateOrder,
    headers: {
      "x-tenant-id": claimedTenant,
      "x-user-role": "admin"
    }
  });

  assert(response.status === 403 || response.status === 404);
  assert(!responseLeaksTenantBData(response));
}
```

Lựa chọn 403 hay 404 phụ thuộc chính sách về tiết lộ sự tồn tại tài nguyên. Nếu cần che sự tồn tại, phải so sánh cả thông điệp, metadata, header, cache và các kênh thời gian liên quan, không chỉ mã HTTP.

## 15. Quan sát, rà soát và thu hồi quyền

### 15.1. Điều gì cần được đo?

Một hệ thống least privilege cần biết **quyền được cấp, quyền được sử dụng và hành vi bị từ chối**. Tín hiệu phù hợp gồm:

- Thay đổi IAM role, service account, token scope, secret ACL và network policy.
- Lượt gọi bị từ chối theo workload, action và policy version.
- Service cố truy cập tài nguyên/endpoint ngoài danh mục cho phép.
- Các job dùng quyền đặc biệt, dữ liệu xuất, và thao tác cấp/thu hồi quyền.
- Quyền tồn đọng của service đã ngừng sử dụng hoặc của đường migration cũ.
- Lỗi xác thực workload, token audience không đúng, policy timeout và cache stale.
- Credential có dấu hiệu bị dùng từ môi trường hoặc workload không mong đợi.

Đừng ghi raw token, cookie hoặc dữ liệu khách hàng vào metric labels hay dashboard để theo dõi quyền. Sử dụng mã tham chiếu có kiểm soát và hạn lưu phù hợp. Audit cần phân biệt **actor khởi tạo**, **workload thực thi**, **tài nguyên**, **kết quả**, và **policy version**.

### 15.2. Event audit minh họa

```json
{
  "event": "job.notification.send",
  "time": "2026-12-03T09:00:00Z",
  "job_ref": "job_opaque_91",
  "actor_ref": "user_opaque_31",
  "workload": "notification-worker",
  "tenant_ref": "tenant_opaque_8",
  "action": "notification:send",
  "policy_version": "v12",
  "authorization": "allow",
  "outcome": "provider_accepted"
}
```

`provider_accepted` có thể chỉ là xác nhận nhà cung cấp đã nhận yêu cầu, **không nhất thiết chứng minh email đã đến người nhận**. Audit phải dùng tên outcome đúng với sự kiện thực tế.

### 15.3. Thu hồi quyền khi service thay đổi

Khi tách một worker, đổi vendor, xóa endpoint hoặc thay database:

- Tạo identity mới với quyền cần thiết; không mặc định sao chép quyền của service cũ.
- Kiểm thử đường mới trước khi chuyển traffic; xác minh đầy đủ route, job và policy.
- Thu hồi secret, role và network route cũ ngay khi không còn cần, theo migration plan.
- Đảm bảo rollback không phụ thuộc credential đã bị thu hồi hoặc không tự mở rộng quyền để “chạy được”.
- Cập nhật ma trận quyền, threat model, tài liệu vận hành và người phụ trách.

Việc giữ quyền cũ “đề phòng” trong thời gian không giới hạn là nguồn gốc phổ biến của **privilege creep**.

## 16. Break-glass: ngoại lệ khẩn cấp không trở thành mặc định

Trong sự cố nghiêm trọng, có thể cần quyền tạm thời vượt phạm vi vận hành bình thường để khôi phục dịch vụ. Cơ chế **break-glass** chỉ nên tồn tại nếu có nhu cầu thật và được thiết kế cụ thể:

- Tách khỏi identity runtime thông thường; không nhúng quyền khẩn cấp vào mọi service.
- Yêu cầu xác thực mạnh, phê duyệt hoặc quy trình khẩn cấp phù hợp độ rủi ro.
- Giới hạn thời gian, phạm vi và đối tượng được phép; tự thu hồi hoặc rà soát ngay sau sự cố.
- Ghi audit riêng, có cảnh báo và bằng chứng cho hoạt động nhạy cảm.
- Diễn tập để bảo đảm cơ chế hoạt động khi cần nhưng không bị lạm dụng làm cách sửa lỗi triển khai.

Không dùng “admin tạm thời” mà không có thời hạn và chủ sở hữu. Nếu ứng dụng chỉ chạy được khi có break-glass, thiết kế least privilege thực tế chưa hoàn thành.

## 17. Tình huống thực hành: tách hệ thống thông báo

### 17.1. Đề bài

Một SaaS nhiều tenant hiện có monolith xử lý đơn hàng, thanh toán và email. Nhóm kỹ thuật muốn tách `Notification Service` để giảm tải. Đề xuất ban đầu:

1. Service mới dùng **cùng credential database** với monolith vì cần email người dùng.
2. Workload mới dùng **IAM role cũ** có quyền đọc/ghi mọi bucket và queue để đơn giản cấu hình.
3. Order API gửi message gồm `tenant_id`, `user_id`, `email` và `is_admin`.
4. Worker tin các trường đó vì message ở mạng nội bộ.
5. Để bảo đảm uptime, khi policy service timeout worker tự gửi email và ghi log cảnh báo sau.
6. SDK email provider được phép ghi full request payload khi lỗi để dễ debug.
7. Khi không gửi được email, worker tự gửi qua provider mới dùng token được lưu chung trong môi trường.

### 17.2. Câu hỏi phân tích

1. Những quyền nào không cần cho Notification Service?
2. Ranh giới tin cậy mới nằm ở đâu và vì sao queue message không chứng minh quyền?
3. Cần tách workload identity, credential và data access như thế nào?
4. Có thể giảm dữ liệu được truyền từ Order API sang Notification Service ra sao?
5. Khi policy service timeout, điều gì phải xảy ra để giữ INV-FAIL-SAFE?
6. Thiết kế những negative test nào sẽ chứng minh service không thể vượt quyền?
7. Một trường hợp nào cho thấy “service không dùng root” vẫn chưa đủ bảo vệ dữ liệu?

### 17.3. Phân tích gợi ý

**Quyền:** Notification Service chỉ cần tiêu thụ queue thông báo hợp lệ, đọc dữ liệu tối thiểu phục vụ gửi và gọi email provider bằng quyền gửi. Không có lý do để đọc mọi bảng user, truy cập backup, thay role IAM hoặc sửa trạng thái thanh toán.

**Identity và dữ liệu:** cấp workload identity mới cho Notification Service, tách secret/role khỏi monolith. API tạo job record đã được kiểm tra quyền và chỉ gửi `job_id` qua queue. Worker lấy email và template từ nguồn đáng tin, chỉ trong phạm vi tenant/job đã được cấp; nếu dùng payload trực tiếp thì phải có cơ chế kiểm tra nguồn, toàn vẹn, thời hạn và quyền.

**Ranh giới:** Service/API → queue → worker và worker → vendor là hai trust boundary rõ ràng. Message và webhook có thể bị gửi lại, sửa hoặc đến từ producer khác; phải xác thực nguồn, chống replay và kiểm tra thẩm quyền.

**Lỗi:** nếu không xác minh được quyền cho một job nhạy cảm, worker không gửi email như thể đã có quyền. Có thể chuyển job sang `WAITING_AUTHORIZATION` hoặc thất bại có kiểm soát; chỉ retry khi điều kiện được đáp ứng. Trạng thái gửi đến provider phải trung thực với thực tế.

**Telemetry và vendor:** chỉ đưa email/template cần thiết cho adapter, không log payload/credential; provider dự phòng phải được duyệt trước theo chính sách dữ liệu và quyền. Đặc quyền rộng của SDK/runtime phải được hạn chế bằng egress và data minimization.

**Bằng chứng:** test worker không đọc bảng billing, không ghi object ngoài prefix, không lấy secret khác, không gửi email theo job giả, không vượt tenant, không default allow khi policy lỗi và không rò dữ liệu vào log. Kiểm tra bằng credential thực của worker trong môi trường thử. Một container không chạy root nhưng vẫn có IAM role `cloud-admin` có thể gây thiệt hại rất lớn: quyền runtime và quyền cloud là hai lớp khác nhau.

## 18. Checklist review kiến trúc trước khi triển khai

- [ ] Mỗi service có trách nhiệm rõ và danh tính workload riêng phù hợp môi trường.
- [ ] Có ma trận workload → action → resource → data → environment → thời hạn; mọi quyền rộng đều có lý do và owner.
- [ ] Đã vẽ trust boundary tại gateway, service, queue, database, storage, vendor và telemetry.
- [ ] Workload authorization và quyền của end user/delegated grant được kiểm tra độc lập tại điểm thực thi.
- [ ] Không lấy role, tenant, request ID, trace/baggage hay message metadata không xác minh để cấp quyền.
- [ ] IAM, service API, DB grants, object storage và secret ACL đều giới hạn theo quyền cần dùng.
- [ ] Network ingress/egress bị giới hạn ở những đích cần thiết, không dùng mạng nội bộ làm bằng chứng auth.
- [ ] Runtime/container giảm khả năng nâng quyền, mount không cần thiết và tiếp cận host/control plane.
- [ ] Credential ngắn hạn, scope hẹp, tách môi trường và có cơ chế thu hồi/xoay vòng.
- [ ] Cache, policy decision, queue và job có scope, TTL, chống replay và quy tắc hiệu lực quyền rõ.
- [ ] Khi xác thực, PDP, secret provider, DB hoặc vendor lỗi, hệ thống không mặc định tăng quyền.
- [ ] Log, trace, audit và error response không lộ secret hoặc dữ liệu ngoài quyền.
- [ ] Có positive/negative tests bằng workload identity thật; kiểm tra sai action, sai tenant, sai môi trường và sai secret.
- [ ] Đã thử fault injection, mixed-version rollout, đường rollback và cơ chế break-glass.
- [ ] Có theo dõi privilege creep, thay đổi quyền, quyền không còn dùng, cùng quy trình rà soát/thu hồi.
- [ ] Quyết định kiến trúc, rủi ro còn lại và bằng chứng trước deploy được lưu để các lần thay đổi sau có thể kiểm chứng.

## 19. Kết luận

**Least privilege service** là cách biến nguyên tắc đặc quyền tối thiểu thành **một hợp đồng kiến trúc có thể kiểm chứng**: service nào được làm gì, với dữ liệu/tài nguyên nào, thay mặt ai, ở môi trường nào và trong thời hạn nào. Quyền nên được giới hạn ở mọi lớp — workload identity, API, database, mạng, secret, runtime, queue và storage — chứ không chỉ ở một file IAM.

Một thiết kế tốt không giả định service nội bộ luôn đáng tin, không nhầm danh tính workload với quyền của người dùng và không mở rộng đặc quyền khi dependency thất bại. Bắt đầu từ trust boundary và security invariant, cấp quyền đủ hẹp, kiểm thử hành động bị cấm bằng credential thực và thu hồi quyền không còn cần: đây là cách giảm bề mặt tấn công và phạm vi thiệt hại trong khi hệ thống vẫn có thể phát triển an toàn.

