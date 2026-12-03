# Thiết kế API với deny by default: Case study bảo vệ dữ liệu đa tenant ngay từ kiến trúc

## 1. Bối cảnh: một API hợp lệ về cú pháp vẫn có thể làm lộ dữ liệu

Một nền tảng SaaS giả định tên **MeridianDocs** giúp doanh nghiệp lưu trữ hợp đồng, mời thành viên, duyệt tài liệu và xuất báo cáo. Mỗi doanh nghiệp là một **tenant** có không gian dữ liệu riêng. Người dùng có thể thuộc nhiều tenant với vai trò khác nhau. Nhóm phát triển đã triển khai đăng nhập OAuth/OIDC và TLS, nhưng endpoint trả hợp đồng được viết theo logic:

~~~typescript
// PHẢN VÍ DỤ — không sử dụng trong production.
async function getContract(req: Request) {
  requireAuthenticatedUser(req);
  return database.contracts.findById(req.params.contractId);
}
~~~

Người dùng của tenant A chỉ cần biết ID của hợp đồng thuộc tenant B để yêu cầu API trả nội dung. Lỗi không nằm ở thuật toán mã hóa hay tính hợp lệ của token: **authentication đã thành công, nhưng authorization theo tài nguyên chưa tồn tại**. Đây là một dạng Broken Object Level Authorization (BOLA/IDOR).

Giải pháp của MeridianDocs sẽ đi theo nguyên tắc **deny by default** (mặc định từ chối): **chỉ cho phép hành động khi hệ thống có bằng chứng hợp lệ rằng tất cả điều kiện cấp quyền bắt buộc đều được thỏa mãn; mọi trường hợp thiếu, không rõ, hết hạn, sai ngữ cảnh hoặc lỗi phụ thuộc đều không được tự động trở thành cho phép**.

Nguyên tắc đó phải tồn tại ở API đồng bộ, job bất đồng bộ, dữ liệu lưu trữ, đường xuất file và công cụ hỗ trợ vận hành. Không đủ nếu chỉ đặt câu lệnh “deny” ở một middleware nhưng các thành phần khác có thể đi vòng.

### Liên hệ với Secure Design Principles

Bài **Case study API** vận dụng những nguyên tắc của module:

- **Đặc quyền tối thiểu:** role/service identity chỉ có đúng quyền cho tác vụ được cấp.
- **Mặc định an toàn:** khi chưa có chính sách phù hợp, quyền được mặc định là không có.
- **Phòng vệ chiều sâu:** API authorization, scoped query và giới hạn DB/storage cùng bảo vệ tài sản.
- **Fail secure:** lỗi policy engine, KMS hoặc thiếu tenant context không kích hoạt đường bỏ qua kiểm soát.
- **Ranh giới tin cậy:** client, gateway, application, database, queue và bên thứ ba được xác minh riêng.
- **Giảm bề mặt tấn công:** không mở endpoint, trường dữ liệu, action hoặc đặc quyền “để dành”.

### Mục tiêu học tập

Sau case study, người học có thể:

1. Xây dựng threat model cho API đa tenant và nhận diện các đường BOLA, BFLA, mass assignment.
2. Viết quy tắc **explicit allow, implicit deny**, biết xử lý unknown và lỗi dịch vụ chính sách.
3. Thiết kế ma trận actor–action–resource–context và kiểm soát theo vai trò/thuộc tính.
4. Tách authentication, policy decision, policy enforcement và business invariants.
5. Đảm bảo rule được thực thi tại mọi đường tới dữ liệu: REST, export worker, storage và admin.
6. Thiết kế phép thử âm tính, test thất bại phụ thuộc, audit và release gates có thể kiểm chứng.

## 2. Xác định tài sản, vai trò và luồng nghiệp vụ

MeridianDocs có các tài nguyên sau:

| Tài nguyên | Dữ liệu/đặc quyền | Mức rủi ro điển hình |
| --- | --- | --- |
| Tenant | Cấu hình tổ chức, chính sách và thanh toán | Cao |
| Membership | Actor, vai trò, trạng thái tham gia và ngày hết hạn | Cao |
| Contract | Nội dung hợp đồng, trạng thái và tenant sở hữu | Cao |
| Contract attachment | File chứa PII hoặc bí mật thương mại | Cao |
| Approval | Người duyệt, thời gian, workflow và chữ ký | Cao |
| Export job | Khả năng tạo file gồm nhiều hợp đồng | Rất cao vì phạm vi dữ liệu |
| Audit event | Chứng cứ hành động nhạy cảm | Cao |
| Public template | Biểu mẫu mẫu được công khai rõ ràng | Thấp nếu không chứa dữ liệu riêng |

Đề bài có bốn vai trò nghiệp vụ:

- **Viewer:** được xem những hợp đồng thuộc tenant mà thành viên này có quyền, không được sửa hoặc xuất hàng loạt.
- **Editor:** được tạo, sửa bản nháp và xem hợp đồng được cấp phép; không tự duyệt chính sửa đổi của mình nếu policy yêu cầu tách nhiệm vụ.
- **Approver:** được phê duyệt hợp đồng theo phạm vi được chỉ định và quy tắc phân tách nhiệm vụ.
- **Tenant Admin:** quản lý thành viên và chính sách trong tenant của mình; không có quyền toàn cục trên tenant khác.

Một tài khoản có thể là Viewer ở tenant A và Tenant Admin ở tenant B. Vì thế **role không thể được diễn giải mà thiếu tenant context**. Trạng thái membership có thể là invited, active, suspended hoặc revoked. Chỉ membership đáp ứng điều kiện đang hiệu lực mới được dùng để cấp quyền.

### Các tác vụ chính

1. Xem danh sách hợp đồng đã được cấp phép.
2. Xem nội dung một hợp đồng cụ thể.
3. Tạo bản nháp trong tenant.
4. Sửa nội dung bản nháp.
5. Gửi hợp đồng để phê duyệt và chấp thuận/từ chối theo workflow.
6. Cấp/thu hồi quyền thành viên.
7. Tải attachment và tạo export dữ liệu.
8. Xem các mẫu biểu được công khai riêng.

**Giả định minh họa:** hệ thống có PostgreSQL, API TypeScript, OIDC IdP, object storage riêng tư, worker tạo export và một policy service có thể tách thành dịch vụ riêng. Các đoạn mã bên dưới là pseudocode để minh họa thuộc tính bảo mật, không phải bộ sản phẩm có thể triển khai ngay.

## 3. Định nghĩa “deny by default” chính xác

Một quyết định cấp quyền cần đánh giá đủ **principal, action, resource, context và policy**. Phản hồi chỉ được coi là cho phép khi có một quy tắc explicit permit được xác minh, không có điều kiện phủ quyết và tất cả thông tin bắt buộc còn hiệu lực.

### Bốn loại kết quả cần phân biệt

| Kết quả | Ý nghĩa | Ứng xử với hành động được bảo vệ |
| --- | --- | --- |
| **PERMIT** | Điều kiện cấp quyền đã được đánh giá đạt | Có thể tiếp tục, với ràng buộc trạng thái và thời hạn |
| **DENY** | Có quy tắc từ chối hoặc không có quy tắc cho phép phù hợp | Không thực thi |
| **INDETERMINATE** | Thiếu/sai thông tin, policy lỗi, kết quả không đáng tin | Không thực thi |
| **NOT_APPLICABLE** | Không có quy tắc cho phép áp dụng cho request | Không thực thi |

Hệ thống có thể quy ước thêm **UNAVAILABLE** cho lỗi nguồn chính sách; nó cũng không phải PERMIT. Về API response, DENY, INDETERMINATE và UNAVAILABLE có thể được ánh xạ khác nhau để hỗ trợ vận hành, **nhưng tất cả đều không được dẫn đến hành động nhạy cảm**.

### Quy tắc quyết định

~~~text
PERMIT khi và chỉ khi:
  (1) Principal được xác thực với mức assurance phù hợp;
  (2) Quyền trong tenant hiện hành và chưa bị thu hồi;
  (3) Action được policy cho phép trên resource đã xác minh;
  (4) Trạng thái resource và điều kiện nghiệp vụ hợp lệ;
  (5) Không có explicit deny / điều kiện phủ quyết;
  (6) Policy decision, metadata và nguồn tin còn đáng tin.

Nếu một điều kiện bắt buộc không thể chứng minh:
  DENY hoặc UNAVAILABLE tùy hợp đồng, tuyệt đối không auto-PERMIT.
~~~

Điều này khác “đăng nhập thành công thì cho phép trừ khi có danh sách cấm”. Với deny by default, **không có grant là từ chối**, không phải một khoản quyền ngầm.

### Một điểm tinh tế: nội dung public

Endpoint cho **public template** có thể được phép truy cập không cần login nếu **đã có quy tắc explicit allow cho tài nguyên được phân loại public**. Đây không phải “fail open”. Nếu public metadata không xác minh được hoặc bản ghi bất ngờ bị chuyển private, endpoint phải bảo vệ theo trạng thái mới, không suy từ việc ID từng public.

## 4. Xây dựng bất biến bảo mật trước khi chọn framework

Các bất biến sau phải đúng ở mọi trạng thái hệ thống, kể cả rollout hoặc dependency suy giảm:

1. **Tenant isolation:** request của tenant A không trả/ghi dữ liệu tenant B trừ đường quyền đặc biệt đã được phê duyệt, giới hạn và audit.
2. **Resource ownership:** tenant của contract phải được lấy từ dữ liệu đáng tin, không chỉ dựa vào tham số URL.
3. **No implicit privilege:** user hoặc service không tự có quyền mới khi role, policy hoặc context bị thiếu.
4. **State integrity:** Viewer không thể thay trạng thái; Approver chỉ thực hiện chuyển trạng thái được phép.
5. **Separation of duties:** nơi chính sách yêu cầu, người tạo/sửa không thể tự phê duyệt cùng phiên bản hợp đồng.
6. **Sensitive field minimization:** quyền đọc không tự đồng nghĩa quyền xuất PII, ghi metadata nội bộ hoặc xem audit.
7. **Deny on uncertainty:** policy timeout/invalid, tenant unknown, membership stale hoặc chữ ký sai đều không mở quyền.
8. **Revocation effectiveness:** thành viên bị thu hồi không thể tiếp tục truy cập qua URL cũ, file export chờ, cache hoặc consumer.
9. **No bypass:** mọi đường HTTP, GraphQL, worker, CLI, storage đều chịu một mô hình quyền tương đương.
10. **Evidence and recovery:** hành động đặc quyền có audit cần thiết; restore không phục hồi quyền bị thu hồi hay dữ liệu đã xóa.

Một tài liệu kiến trúc có giá trị khi từng bất biến có **điểm cưỡng chế, người sở hữu và phép thử**, không chỉ nằm trong danh sách khuyến nghị.

## 5. Vẽ sơ đồ luồng dữ liệu và ranh giới tin cậy

~~~mermaid
flowchart TD
    Client["Browser / Mobile / API client"] --> Edge["TLS ingress, gateway, rate limits"]
    Edge --> API["Contract API controller"]
    API --> Use["Application use case + enforcement"]
    Use --> PDP["Policy decision component"]
    Use --> Dom["Domain rules"]
    Use --> Repo["Scoped repository"]
    Repo --> DB[("PostgreSQL contracts, memberships")]
    Use --> Outbox[("Transactional outbox")]
    Outbox --> Queue["Queue"]
    Queue --> Worker["Export worker"]
    Worker --> Policy2["Recheck policy and tenant"]
    Policy2 --> Storage[("Private object storage")]
    Use --> Audit["Audit evidence"]
    Worker --> Audit
    IdP["Trusted IdP / JWKS"] --> API
~~~

Các đường kiểm tra trong sơ đồ chỉ minh họa logic; khi triển khai, worker vẫn phải có repository/adapter quyền hạn chế và đường đọc dữ liệu riêng. Không được kết luận một mũi tên tới PDP đã đảm bảo authorization toàn hệ thống.

### Trust boundary cần được chỉ rõ

| Biên | Input không thể tin ngay | Yêu cầu xác minh |
| --- | --- | --- |
| Client → Gateway | Body, URL, cookie, Authorization header | Định dạng, TLS, rate/size limit, credential |
| Gateway → API | Header danh tính hoặc tenant | Nguồn gateway được xác thực, chặn header giả |
| API → Use case | Resource ID, actor và action | Chủ thể được xác thực; action và scope do server quy định |
| Use case → Policy | Membership, ownership, resource state | Dữ liệu từ nguồn đáng tin, policy version, freshness |
| Use case → DB | Query và DB role | Query tham số hóa, scope tenant, quyền tối thiểu |
| Broker → Worker | Event type, job ID, tenant ID | Producer identity, job provenance, idempotency, policy hiện hành |
| Worker → Storage | Object key và metadata file | Private bucket, tenant binding, TTL và quyền tải |
| Recovery → Production | Backup, policy và deletion state | Restore gate, quyền đã thu hồi và trạng thái xóa |

**Nguyên tắc:** dữ liệu đi qua gateway không tự trở thành đáng tin. Một trường tenantId do client gửi vẫn là dữ liệu không tin cậy sau khi được parse thành một DTO đúng kiểu.

## 6. Threat model: phân tích từ mục tiêu của kẻ tấn công

Không chỉ hỏi có SQL injection không; với API đa tenant, câu hỏi trọng yếu là **actor đã đăng nhập có thể dùng quyền hợp lệ để truy cập tài nguyên không thuộc mình bằng cách nào?**

| Threat | Đường khai thác giả định | Hậu quả | Kiểm soát |
| --- | --- | --- | --- |
| **BOLA/IDOR** | Đổi contractId sang ID của tenant khác | Lộ/sửa hợp đồng | Object authorization + scoped query |
| **Broken function-level authz** | Viewer gọi endpoint approve/admin trực tiếp | Leo thang quyền | Policy action cụ thể, deny default |
| **Mass assignment** | Gửi tenantId/ownerId/status trong JSON update | Chuyển quyền sở hữu, đổi trạng thái trái phép | Allowlist input + domain invariants |
| **Authn bypass** | Token sai issuer/audience, JWT alg confusion | Giả mạo danh tính | Verifier cấu hình cố định, issuer/audience/expiry |
| **Stale membership** | Role bị thu hồi nhưng cache cũ vẫn cho phép | Quyền sống lại | Revocation design, bounded freshness |
| **Policy outage bypass** | Gây timeout để kích hoạt “allow on error” | Vượt toàn bộ policy | Fail secure, không gộp lỗi thành permit |
| **Cross-tenant cache leak** | Cache key chỉ dùng contractId hoặc shared response | Lộ dữ liệu tenant khác | Authz và cache partition theo scope |
| **Export amplification** | Gửi job với tenantId giả và worker quyền rộng | Exfiltration dữ liệu hàng loạt | Worker identity, queue provenance, reauthorization |
| **File URL misuse** | Chia sẻ pre-signed URL quá dài hoặc bị lộ | Tải nội dung ngoài phạm vi | TTL ngắn, scope, revoke khi cần, private storage |
| **Audit gap** | Cấp admin hoặc export mà không có event sau commit | Khó điều tra | Durable audit contract + độc lập quyền |
| **TOCTOU** | Quyền thay đổi sau khi kiểm tra nhưng trước khi ghi | Thao tác dựa trên quyền cũ | Transaction/version/recheck theo chính sách |
| **Restore resurrection** | Khôi phục backup trước lúc revoke/delete | Dữ liệu/quyền tái xuất hiện | Restore gating + reconciliation |

### Những giả định quan trọng

- Kẻ tấn công có thể là người dùng hợp lệ của một tenant.
- ID hợp đồng có thể bị biết qua email, link chia sẻ, log hoặc phân tích traffic.
- Một dịch vụ nội bộ hoặc worker cũng có thể bị compromise.
- Không thể coi mạng nội bộ, UUID khó đoán hay “chỉ admin mới biết URL” là authorization.
- Thay đổi chính sách và membership có thể đến giữa các bước xử lý.

**Mức độ ưu tiên:** kiểm soát BOLA ở endpoint đọc/export nội dung nhạy cảm và đường quản trị phải được kiểm chứng trước khi mở API; các điểm còn lại được phân loại theo blast radius và hậu quả.

## 7. Mô hình phân quyền của MeridianDocs

Ma trận sau thể hiện policy nghiệp vụ **minh họa**, không phải quyền mặc định của mọi SaaS:

| Action | Viewer | Editor | Approver | Tenant Admin |
| --- | :---: | :---: | :---: | :---: |
| contract:list (có phạm vi) | Có | Có | Có | Có |
| contract:read (có phạm vi) | Có | Có | Có | Có |
| contract:create | Không | Có | Không | Có |
| contract:update_draft | Không | Có | Không | Có |
| contract:submit_approval | Không | Có | Không | Có |
| contract:approve | Không | Không | Có* | Có* |
| contract:export_bulk | Không | Không | Không | Có** |
| membership:grant/revoke | Không | Không | Không | Có |
| audit:read_security | Không | Không | Không | Không*** |

Chú thích:

- \* Phê duyệt còn yêu cầu tài nguyên ở trạng thái chờ duyệt, người phê duyệt không chính là người tạo/sửa trong trường hợp áp dụng separation of duties, và có thể cần phạm vi hợp đồng riêng.
- \** Export cần policy bổ sung, giới hạn số lượng, mục đích và audit; không coi mọi admin được export tất cả dữ liệu mặc định.
- \*** Security audit có principal và use case riêng, không tự cấp cho tenant admin.

**Không nên chỉ dùng bảng role để ra quyết định.** Membership phải có tenant, trạng thái hiệu lực, scope và các điều kiện theo resource. Có thể áp dụng RBAC để quyết định nhóm quyền, ABAC để đánh giá thuộc tính bổ sung.

### Ví dụ các điều kiện theo resource

- contract.tenantId bằng tenant trong membership được xác thực.
- contract.status là draft đối với update; submitted đối với approve.
- contract.deletedAt là null đối với thao tác đọc thông thường.
- actor không nằm trong danh sách bị đình chỉ.
- approval.scope cho phép contract loại này.
- export có quyền riêng và quota/rate/retention theo chính sách.
- resource được đánh dấu confidential đòi hỏi quyền và mức assurance phù hợp.

Một trường NULL/unknown cho tenant, trạng thái hoặc quyền **không được tự map thành giá trị public hoặc active**.

## 8. Thiết kế API surface với quyền mặc định bằng không

### Danh sách endpoint minh họa

| Method | Route | Action | Ghi chú |
| --- | --- | --- | --- |
| GET | /v1/tenants/{tenantId}/contracts | contract:list | Scope server kiểm chứng; phân trang |
| GET | /v1/tenants/{tenantId}/contracts/{contractId} | contract:read | Kiểm tra quyền trên object |
| POST | /v1/tenants/{tenantId}/contracts | contract:create | Không tin ownerId/tenantId từ body |
| PATCH | /v1/tenants/{tenantId}/contracts/{contractId} | contract:update_draft | Allowlist field; version check |
| POST | /v1/tenants/{tenantId}/contracts/{contractId}/submit | contract:submit_approval | State transition |
| POST | /v1/tenants/{tenantId}/contracts/{contractId}/approve | contract:approve | SoD + transaction |
| POST | /v1/tenants/{tenantId}/contract-exports | contract:export_bulk | Tạo job pending; không trả file ngay |
| GET | /v1/tenants/{tenantId}/contract-exports/{jobId} | export:read_status | Actor phải có quyền với job |
| GET | /v1/tenants/{tenantId}/contract-exports/{jobId}/download | export:download | Recheck quyền trước khi cấp link |
| PUT | /v1/tenants/{tenantId}/members/{memberId}/role | membership:update_role | Grant đúng phạm vi, audit |
| GET | /v1/public/templates/{templateId} | template:read_public | Explicit public policy + data classification |

**Tên route không bảo đảm quyền:** dù URL có tenantId, application phải xác minh principal có membership được phép và resource thực sự thuộc tenant đó. Nếu contractId thuộc tenant khác, không được dùng tenantId trên URL để “đổi chủ” contract.

### Quy tắc route default deny

1. Mọi route nhạy cảm phải khai báo **policy action** được biết đến.
2. Route mới chưa được ánh xạ với policy bị chặn ở build hoặc runtime theo thiết kế.
3. “Public” là khai báo có review riêng, không là default khi thiếu annotation.
4. Mọi HTTP method riêng (HEAD, DELETE, OPTIONS, WebSocket upgrade) và alternate routing được xét riêng.
5. Các endpoint hỗ trợ/health phải có classification và response không lộ thông tin quá mức.
6. Bất cứ quyền bypass nào phải có approval, TTL, scope, audit, không được bật bằng request header debug.

## 9. Authentication: danh tính hợp lệ vẫn chưa đủ để cấp quyền

MeridianDocs dùng OIDC access token. Tại API boundary, verifier được cấu hình với nguồn issuer, audience, tập thuật toán tin cậy, cách lấy key và chính sách vòng đời token.

### Những việc phải xác minh

- Chữ ký token bằng key được tin và thuật toán được chấp nhận **theo cấu hình**, không theo thuật toán tự khai.
- Issuer và audience/purpose phải đúng cho API này.
- exp, nbf và các điều kiện thời gian khác theo chính sách, có giới hạn clock skew.
- Token dùng trong ngữ cảnh được hỗ trợ, không nhầm ID token với access token.
- Cơ chế thu hồi/ràng buộc phiên cho các hành động rủi ro cao khi cần.
- Service-to-service calls có workload identity riêng, không giả định “ở trong VPC thì đáng tin”.
- Session, token và credential không được ghi vào log, trace hoặc error response.

### Phân biệt actor với tenant

~~~json
{
  "sub": "user-17",
  "iss": "https://identity.example.invalid/",
  "aud": "meridiandocs-api",
  "exp": 1790000000
}
~~~

Đây là payload ví dụ **không phải token có chữ ký và không dùng để xác thực**. Token cung cấp danh tính subject; quyền trong tenant cần được tra cứu/kiểm chứng theo chính sách. Một trường tenant_roles có trong token (nếu hệ thống dùng) vẫn cần chính sách về độ mới và thu hồi.

### Không dùng client-supplied identity

Các trường actorId, isAdmin hoặc role trong body, query, header tùy ý **không phải nguồn thẩm quyền**. Nếu gateway chuyển identity cho backend bằng internal header, backend chỉ được tin khi đảm bảo client không thể giả mạo header và peer gateway được xác thực trên mọi đường vào.

## 10. Xử lý tenantId từ URL: yêu cầu ngữ cảnh chứ không phải nguồn sự thật

Request:

~~~http
GET /v1/tenants/tenant-A/contracts/contract-77 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <example-token>
Accept: application/json
~~~

TenantId trong URL chỉ thể hiện **tenant được yêu cầu**, không tự xác nhận người gọi có quyền. Dù user thuộc tenant A, contract-77 có thể thuộc B.

### Trình tự phù hợp

1. Xác thực principal.
2. Parse route/body bằng schema nghiêm ngặt, giới hạn kích thước và định dạng.
3. Xác định tenant được yêu cầu từ URL và tra membership đáng tin.
4. Kiểm tra membership còn active, có scope liên quan.
5. Tải metadata resource tối thiểu từ truy vấn bị scope theo tenant hoặc qua access path chỉ được phép dùng để đánh giá quyền.
6. Đánh giá action và điều kiện domain.
7. Chỉ sau PERMIT và kiểm tra tại điểm sử dụng mới trả DTO có allowlist field.

**Không nên** truy vấn contract theo ID toàn cục rồi serialize toàn bộ object để “xem có hợp lệ không”. Nếu cần đọc metadata trước khi authorization, đường nội bộ đó phải bảo vệ khả năng quan sát, giới hạn kết quả và không trả dữ liệu nhạy cảm tới caller.

### Phản ví dụ điều kiện sai

~~~sql
-- PHẢN VÍ DỤ: coi thiếu tenant là dữ liệu chung và cho phép đọc.
SELECT *
FROM contracts
WHERE id = :contract_id
  AND (tenant_id = :requested_tenant_id OR tenant_id IS NULL);
~~~

NULL không đồng nghĩa public. Bản ghi chưa phân loại tenant phải được cách ly hoặc xử lý theo migration policy, không tự hiện lên trong API.

## 11. Policy Decision Point và Enforcement Point

**PDP (Policy Decision Point)** đánh giá yêu cầu dựa trên principal, action, resource và context; **PEP (Policy Enforcement Point)** kiểm tra quyết định và chỉ cho phép use case thực hiện công việc đã được cấp quyền.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as REST Controller
    participant App as Use Case / PEP
    participant Repo as Scoped Repository
    participant PDP as Policy Decision
    participant DB as PostgreSQL
    U->>API: GET /tenants/T/contracts/C
    API->>API: Validate access token, parse input
    API->>App: ReadContract(principal,T,C)
    App->>Repo: Fetch minimal metadata scoped to T
    Repo->>DB: SELECT id,tenant_id,status...
    DB-->>Repo: Metadata or missing
    App->>PDP: Evaluate(actor, read, resource, context)
    PDP-->>App: PERMIT / DENY / INDETERMINATE
    alt Verified PERMIT + state valid
      App->>Repo: Read allowed projection for T,C
      Repo-->>App: Authorized data
      App-->>API: Safe response DTO
      API-->>U: 200 (allowlisted fields)
    else Không đủ điều kiện
      App-->>API: Safe denial/unavailable
      API-->>U: 403/404/503 theo hợp đồng
    end
~~~

### Policy ở đâu?

PDP có thể là thư viện trong process hoặc dịch vụ riêng. Điều quan trọng là:

- Một nguồn quy tắc có version và người chịu trách nhiệm.
- PEP bao phủ mọi tác vụ nhạy cảm, không chỉ controller.
- Input được xác minh nguồn; không chuyển toàn quyền quyết định cho client.
- Result có kiểu, không gộp invalid/unavailable thành permit.
- Quyết định có ngữ cảnh đủ cụ thể và thời hạn phù hợp.
- Layer dữ liệu có kiểm soát bổ sung để giảm hậu quả khi API mắc lỗi.

**Deny by default không đồng nghĩa gọi PDP ở mọi dòng code**. Có thể dùng enforcement ở ranh giới use case và data boundary đã chọn, kết hợp test chống bypass. Lặp lại nhiều phép kiểm tra rời rạc không có hợp đồng dễ gây drift và sai lệch.

## 12. Một chính sách explicit allow có thứ tự ưu tiên rõ

Đối với MeridianDocs, ta có thể mô tả policy minh họa:

~~~text
evaluate(principal, action, contract, context):
  if principal invalid or session insufficient: DENY
  if context tenant is missing/mismatched: DENY
  if membership not active/current: DENY
  if contract tenant != context tenant: DENY
  if contract deleted/suspended: DENY
  if explicit tenant/legal/security block: DENY

  if action == contract:read:
    if role ∈ {viewer, editor, approver, tenant-admin}
       and resource ACL/visibility grants read:
      PERMIT

  if action == contract:update_draft:
    if role ∈ {editor, tenant-admin}
       and contract.status == draft
       and version check satisfied:
      PERMIT

  if action == contract:approve:
    if approver grant valid
       and contract.status == submitted
       and actor not disallowed by separation-of-duties:
      PERMIT

  if action == contract:export_bulk:
    if explicit export grant valid
       and scope/quota/classification policy satisfied:
      PERMIT

  otherwise: DENY
~~~

### Khi chính sách dùng nhiều role

Nếu một actor mang nhiều role, phải có **quy tắc kết hợp** công khai: ví dụ explicit deny có ưu tiên hơn allow, hoặc kết quả kết hợp theo chính sách của engine. Không để hai implementation (REST và worker) mặc định logic khác nhau vì một nơi dùng “first match” còn nơi kia dùng “any allow”.

### Giá trị không biết

- role = null không phải Viewer.
- membership.status không nhận diện được không phải Active.
- contract.classification không biết không phải Public.
- policyVersion thiếu hoặc sai không phải phiên bản hiện hành.
- Điều kiện phê duyệt không kiểm tra được không phải “không áp dụng”.

Mọi trường hợp đó dẫn tới từ chối hoặc trạng thái không khả dụng theo chính sách, không tự cấp quyền.

## 13. API status codes và thông tin lỗi: an toàn mà vẫn vận hành được

Một thiết kế deny by default cần **phân biệt ý nghĩa lỗi**:

| Trường hợp | HTTP gợi ý | Lưu ý |
| --- | --- | --- |
| Không có credential hoặc credential không hợp lệ | 401 | WWW-Authenticate theo giao thức khi phù hợp |
| Principal đã xác thực nhưng bị từ chối | 403 | Không nêu nội dung tài nguyên trái quyền |
| Không muốn tiết lộ sự tồn tại của tài nguyên | 404 | Áp dụng nhất quán theo threat model |
| Input không hợp lệ | 400 hoặc 422 | Không làm lộ dữ liệu nội bộ |
| Xung đột version/state | 409 | Không thực hiện chuyển trạng thái trái điều kiện |
| Rate limit | 429 | Không dùng rate limit thay authz |
| Policy hoặc dependency bắt buộc không khả dụng | 503 | Không tự biến thành 200/permit |
| Công việc bất đồng bộ đã tiếp nhận bền vững | 202 | Không tuyên bố đã hoàn thành |

Không phải mọi DENY đều cần log chi tiết ở phía client; response có thể là một mã lỗi nhất quán và request ID. Log nội bộ cũng cần giới hạn dữ liệu và quyền truy cập.

### Ví dụ response

~~~json
{
  "error": {
    "code": "RESOURCE_UNAVAILABLE_OR_FORBIDDEN",
    "message": "Không thể truy cập tài nguyên được yêu cầu.",
    "request_id": "req-52f1"
  }
}
~~~

Lựa chọn 403/404 nên cân nhắc tính khả dụng và khả năng dò tồn tại tài nguyên. Chỉ đổi mã HTTP không xóa những kênh thông tin khác như timing, độ dài response, số liệu search hoặc log truy cập.

## 14. Body allowlist chống mass assignment và quyền ẩn

Xét một request sửa bản nháp:

~~~json
{
  "title": "Hợp đồng dịch vụ",
  "description": "Bản nháp số 2",
  "tenantId": "tenant-B",
  "ownerId": "user-999",
  "status": "approved",
  "isPublic": true
}
~~~

Nếu backend bind trực tiếp request body vào ORM entity, attacker có thể tự đổi tenant, owner hoặc trạng thái mặc dù API có vẻ chỉ cho sửa title. **Deny by default phải áp dụng cả ở cấp thuộc tính và hành động**.

### Hợp đồng input minh họa

~~~typescript
type UpdateDraftInput = {
  title?: string;
  description?: string;
  expectedVersion: number;
};

function parseUpdateDraftInput(raw: unknown): UpdateDraftInput {
  // Schema validator thực tế:
  // - chỉ cho phép title, description, expectedVersion;
  // - từ chối unknown fields;
  // - giới hạn độ dài/loại và kiểm tra giá trị hợp lệ.
  return strictUpdateDraftSchema.parse(raw);
}
~~~

Các trường tenantId, ownerId, status, createdBy và isPublic **không nằm trong contract cập nhật**. Chúng chỉ thay đổi qua use case được bảo vệ riêng và các bất biến domain. Kiểm tra ở frontend có thể hỗ trợ UX nhưng không thay validation ở backend.

## 15. Dữ liệu trả về: explicit response projection

Khi actor có quyền đọc một hợp đồng, điều đó không đồng nghĩa được đọc mọi field nội bộ như khóa liên kết thanh toán, tài khoản hỗ trợ, thông tin đánh giá rủi ro và lịch sử nội bộ.

~~~typescript
type ContractView = {
  id: string;
  title: string;
  status: "draft" | "submitted" | "approved";
  updatedAt: string;
};

function contractToView(data: AuthorizedContract): ContractView {
  return {
    id: data.id,
    title: data.title,
    status: data.publicStatus,
    updatedAt: data.updatedAt
  };
}
~~~

**Đừng serialize toàn bộ ORM entity** rồi trông chờ một annotation ẩn trường được dùng đúng ở mọi endpoint. Trường mới được thêm vào schema cần review xem nó xuất hiện trong DTO, audit, search, export, cache và log ở đâu.

### Phân loại field

| Nhóm field | Điều kiện hiển thị |
| --- | --- |
| Title, status cơ bản | Có quyền đọc resource và mục đích hiển thị hợp lệ |
| Nội dung confidential | Có scope/classification phù hợp |
| Attachment metadata | Có quyền đọc attachment, không lộ object key nội bộ |
| Người ký/PII | Có mục đích và quyền cho dữ liệu định danh |
| Internal fraud/risk notes | Use case và principal quản trị chuyên biệt |
| Secret, key hoặc provider token | Không đưa vào response thông thường |

Một output DTO là lớp bảo vệ bổ sung; nó không thay thế kiểm tra quyền ở use case hay data store.

## 16. Thiết kế use case với điểm kiểm soát không thể bỏ qua

Trong MeridianDocs, controller không có quyền gọi database tùy ý. Nó chỉ chuyển request đã parse và principal đã xác thực tới **use case có hành động cụ thể**.

### Pseudocode TypeScript

~~~typescript
type Principal = {
  subjectId: string;
  tokenIssuer: string;
  authenticationAssurance: "standard" | "step-up";
};

type ContractMetadata = {
  id: string;
  tenantId: string;
  classification: "internal" | "confidential";
  status: "draft" | "submitted" | "approved";
  version: number;
};

type PolicyDecision =
  | { kind: "permit"; policyVersion: string; expiresAtMs: number }
  | { kind: "deny"; reason: string }
  | { kind: "unavailable"; reason: string };

interface ContractReader {
  metadataForTenant(tenantId: string, id: string):
    Promise<ContractMetadata | null>;
  viewForTenant(tenantId: string, id: string):
    Promise<ContractView | null>;
}

interface ContractPolicy {
  evaluate(input: {
    principal: Principal;
    action: "contract:read";
    resource: ContractMetadata;
    requestedTenantId: string;
  }): Promise<PolicyDecision>;
}

class ReadContractUseCase {
  constructor(
    private reader: ContractReader,
    private policy: ContractPolicy
  ) {}

  async execute(
    principal: Principal,
    requestedTenantId: string,
    contractId: string
  ): Promise<ContractView> {
    const meta = await this.reader.metadataForTenant(
      requestedTenantId,
      contractId
    );
    if (!meta || meta.tenantId !== requestedTenantId) {
      throw new SafeNotFoundError();
    }

    const decision = await this.policy.evaluate({
      principal,
      action: "contract:read",
      resource: meta,
      requestedTenantId
    });

    if (decision.kind === "unavailable") {
      throw new PolicyUnavailableError();
    }
    if (
      decision.kind !== "permit" ||
      decision.expiresAtMs <= Date.now()
    ) {
      throw new SafeNotFoundError();
    }

    // Production cần chống TOCTOU giữa metadata, policy và data read.
    const view = await this.reader.viewForTenant(
      requestedTenantId,
      contractId
    );
    if (!view) throw new SafeNotFoundError();
    return view;
  }
}
~~~

**Cảnh báo quan trọng:** đây chỉ là mô hình cấu trúc, chưa phải triển khai an toàn hoàn chỉnh. Chính hàm policy.evaluate phải xác minh membership hiện hành, resource classification, scope, actor/action/resource và policy version; kết quả permit không thể được tạo giả tùy ý. Repo phải giới hạn dữ liệu theo tenant, còn việc actor có quyền tenant nào là trách nhiệm của policy với nguồn dữ liệu đáng tin.

Trong thực tế có thể gộp bước lấy metadata/đánh giá quyền/đọc nội dung vào transaction hoặc dùng version binding để tránh trường hợp resource đổi chủ hoặc bị thu hồi giữa hai lượt đọc. Đặc biệt **không sử dụng bản metadata cũ để cho phép đọc nội dung mới** khi policy yêu cầu tính nhất quán cao.

## 17. Repository và SQL: đóng đường truy cập chéo tenant

Ngay cả khi use case đã gọi PDP, repository vẫn nên là lớp phòng vệ. Một query chỉ dùng contract_id có thể bị gọi bởi job mới hoặc code chưa review.

### Truy vấn có scope

~~~sql
-- PostgreSQL minh họa: tenant_id phải được use case/policy xác minh.
SELECT id, title, status, updated_at
FROM contracts
WHERE id = :contract_id
  AND tenant_id = :authorized_tenant_id
  AND deleted_at IS NULL;
~~~

Một truy vấn hợp lệ phải dùng **tham số hóa**, không nối dynamic SQL từ contractId, sortField hoặc tenantId chưa xác minh.

### Anti-pattern nguy hiểm

~~~sql
-- PHẢN VÍ DỤ: bất cứ contract nào có ID phù hợp đều được trả.
SELECT *
FROM contracts
WHERE id = :contract_id;
~~~

Truy vấn thứ hai không tự sai trong mọi tình huống nội bộ: một thành phần chuyên đánh giá policy có thể cần metadata trong phạm vi hạn chế. Nhưng nếu repository dùng để trả dữ liệu người dùng không có enforcement tương đương, đó là đường BOLA.

### Biện pháp bổ sung

- Role DB phục vụ API chỉ được quyền trên bảng/view cần thiết, không dùng superuser.
- Các trường không cần cho use case không được SELECT hoặc serialize.
- DB constraint bảo vệ quan hệ tenant và bất biến; ví dụ FK ghép tenant khi thiết kế phù hợp.
- Search index/warehouse có truy cập riêng phải thực thi hoặc kiểm tra lại quyền.
- Tránh expose connection/database admin API qua controller.
- Giới hạn số bản ghi, timeout query và điều kiện phân trang để giảm rủi ro quá tải.

Nếu dùng RLS, phải kiểm tra quyền **effective** của application role, chủ sở hữu bảng, BYPASSRLS và cách đặt tenant context. RLS chỉ giúp tăng phòng vệ nếu cấu hình và kiểm thử phản ánh thực tế; nó không thay policy theo workflow.

## 18. RLS minh họa: bảo vệ thêm chứ không thay thế use case

PostgreSQL Row-Level Security có thể giới hạn các hàng mà một role được phép đọc/ghi. Ví dụ đơn giản hóa với tenant context được thiết lập **bởi server đã xác thực** trong một transaction:

~~~sql
-- Pseudocode DDL PostgreSQL có điều kiện triển khai.
ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;

CREATE POLICY contract_tenant_scope
ON contracts
FOR ALL
TO app_contract_role
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Giới hạn thiết yếu của ví dụ:**

1. tenant_id trong schema ví dụ là UUID; nếu domain dùng chuỗi khác cần thiết kế phù hợp.
2. app_contract_role phải không có khả năng bypass RLS, không dùng role owner/superuser theo đặc điểm engine.
3. Khi tenant context không tồn tại, biểu thức không khớp row nào, nhưng cần test cả trường hợp cấu hình role và function khác nhau.
4. Một giá trị GUC như app.tenant_id **không tự được DB xác thực**. Phải đảm bảo chỉ server đáng tin thiết lập giá trị cho yêu cầu và user không thể gửi SQL để tự thay đổi nó.
5. Connection pool phải tránh rò tenant context qua request: dùng transaction-scoped configuration và khôi phục/reset đúng.
6. Policy chỉ kiểm tra tenant, **chưa** kiểm tra actor, resource ACL, separation of duties hay export permission.
7. Bảng/vùng dữ liệu khác, views, SECURITY DEFINER functions và đường backup cần review riêng.

RLS phù hợp để hạn chế hậu quả khi một query trong ứng dụng thiếu predicate. Nhưng **deny by default ở cấp chức năng** vẫn phải thực thi tại API/use case, vì app có thể dùng tenant hợp lệ để làm hành động vượt vai trò.

## 19. Chống TOCTOU: quyền có thể thay đổi giữa kiểm tra và hành động

Giả sử Approver được phép phê duyệt contract ở thời điểm T1. Trước khi transaction commit tại T3, contract bị hủy tại T2 hoặc quyền Approver bị thu hồi. Nếu ứng dụng dùng một kết quả permit cũ mà không có quy tắc nhất quán, nó có thể ghi trạng thái không hợp lệ.

### Mô hình phòng vệ

- Kiểm tra trạng thái domain tại thời điểm commit: version hoặc optimistic concurrency.
- Ràng buộc cập nhật bằng tenant, resource ID, trạng thái trước, version dự kiến.
- Với quyền phải có hiệu lực tại commit, đánh giá lại theo cơ chế transaction/policy phù hợp.
- Nếu policy cho phép dùng decision snapshot ngắn hạn, phải định nghĩa rủi ro và điều kiện thu hồi rõ.
- Khi compare-and-swap không cập nhật hàng nào, trả conflict/deny, không báo thành công.

Ví dụ:

~~~sql
-- Chỉ được gọi sau khi action và resource được kiểm quyền.
UPDATE contracts
SET status = 'approved',
    approved_by = :authorized_actor,
    version = version + 1
WHERE id = :contract_id
  AND tenant_id = :authorized_tenant
  AND status = 'submitted'
  AND version = :expected_version
  AND submitted_by <> :authorized_actor
RETURNING id, version;
~~~

Biểu thức submitted_by <> actor chỉ minh họa một điều kiện separation of duties. Chính sách thật có thể phải xét người sửa phiên bản cuối, nhóm, ủy quyền, lịch sử và kiểu hợp đồng. **Không coi một câu SQL là đã kiểm tra đầy đủ quyền**; ngoài ra phải kiểm tra số hàng trả về và ghi audit đúng trạng thái commit.

## 20. Domain invariants và sự phân biệt “được phép” với “hợp lệ”

Hai câu hỏi độc lập:

1. **Authorization:** actor có quyền thực hiện action này trên resource này không?
2. **Domain validity:** resource có đang ở trạng thái cho phép chuyển đổi hoặc tạo hiệu ứng đó không?

Ví dụ Tenant Admin có thể có quyền cập nhật bản nháp, nhưng không có nghĩa có thể sửa nội dung một hợp đồng đã được ký và chốt sổ. Ngược lại, hợp đồng đang ở draft không tự cấp cho Viewer quyền sửa.

### State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: editor.submit (authorized)
    Submitted --> Approved: approver.approve (authorized + SoD)
    Submitted --> Draft: approver.request_changes
    Draft --> Canceled: authorized cancel
    Submitted --> Canceled: authorized cancel
    Approved --> Archived: retention/lifecycle action
~~~

Các chuyển trạng thái không được thể hiện trên sơ đồ phải bị từ chối cho tới khi có policy và rule domain explicit. Không mở một endpoint PATCH status tùy ý để “tận dụng” chung cho mọi bước.

### Bảo vệ sự phân tách nhiệm vụ

Thay vì chỉ xem role Approver, policy cần kiểm tra:

- người phê duyệt có grant hợp lệ cho tenant và loại hợp đồng;
- họ không thuộc danh sách xung đột lợi ích/không cùng chủ thể đã sửa trong ngữ cảnh bị cấm;
- phiên bản đang phê duyệt là phiên bản đã gửi chờ duyệt;
- yêu cầu có mức xác thực hoặc approval threshold đúng;
- kết quả được audit khi transaction commit.

## 21. List, search và pagination: deny by default không chỉ cho GET by ID

Nhiều lỗi authorization không xảy ra ở GET /{id} mà ở list, search, filter hoặc aggregation.

### List endpoint

Đừng lấy tất cả hợp đồng rồi lọc ở frontend. Mẫu phù hợp:

~~~sql
SELECT id, title, status, updated_at
FROM contracts
WHERE tenant_id = :authorized_tenant
  AND deleted_at IS NULL
  AND (
    classification = 'internal'
    OR id IN (
      SELECT resource_id
      FROM contract_read_grants
      WHERE principal_id = :authorized_actor
    )
  )
ORDER BY updated_at DESC, id DESC
LIMIT :capped_page_size;
~~~

Query chỉ minh họa; các grants cần đúng tenant, hiệu lực, role/policy và có index phù hợp. Không dùng dynamic ORDER BY từ input không được allowlist. Pagination cursor phải gắn đúng query scope/filter, được bảo vệ khỏi sửa đổi ngoài ý muốn nếu chứa thông tin có giá trị.

### Các rủi ro thường bị bỏ sót

- **Total count:** tổng số hợp đồng trong tenant có thể lộ dữ liệu nếu user chỉ được xem một tập con.
- **Autocomplete/snippets:** trả title hoặc nội dung trước khi authz.
- **Sorting/filter:** một field nhạy cảm được dùng như oracle dù không xuất trực tiếp.
- **GraphQL nested resolver:** root query được kiểm quyền nhưng nested documents/attachments không.
- **Bulk retrieval:** danh sách IDs chứa tài nguyên từ nhiều tenant; chỉ trả những object được phép, nhưng phải tránh endpoint cho phép suy đoán object tồn tại trái quyền.
- **Cache:** một response từ actor có quyền cao không được tái sử dụng bởi actor quyền thấp.

### Search index là bản sao, không phải nguồn thẩm quyền

Search service có thể giữ tài liệu đã xóa hoặc đã chuyển private. Đường API cần kiểm tra access trước khi trả snippet nhạy cảm; reindex và deletion propagation phải nằm trong threat model. Search result từ index có thể được dùng như **candidate IDs**, sau đó backend tải theo scope và policy mới.

## 22. Export bất đồng bộ: quyền phải được kiểm tra hơn một lần

Export là tác vụ có nguy cơ lớn vì có thể sao chép nhiều bản ghi sang file tải xuống. MeridianDocs dùng queue để xử lý file trong nền.

### Luồng đề xuất

~~~mermaid
sequenceDiagram
    actor U as Tenant Admin
    participant API as Export API
    participant Auth as Policy
    participant DB as Database + outbox
    participant Queue as Broker
    participant W as Export worker
    participant Store as Private storage
    U->>API: POST /contract-exports
    API->>Auth: Evaluate export grant + scope/quota
    alt Permit
      API->>DB: Save job intent and outbox atomically
      API-->>U: 202 Accepted + job ID
      DB->>Queue: Publish durable event
      Queue->>W: Deliver job ID (at-least-once)
      W->>DB: Load job, principal, tenant, scope, revocations
      W->>Auth: Re-evaluate sensitive export authorization
      alt Still permitted
        W->>DB: Query permitted records with tenant scope
        W->>Store: Write encrypted private artifact
        W->>DB: Mark completed + TTL / audit
      else Revoked/invalid
        W->>DB: Mark rejected, no artifact
      end
    else Denied/unavailable
      API-->>U: Denial / service unavailable
    end
~~~

### Ràng buộc an toàn

1. Request tạo job phải xác thực và kiểm quyền export với phạm vi cụ thể.
2. Job được lưu bằng server-generated ID, tenant, actor, classification, policy/scope và thời hạn.
3. Broker message chỉ mang ID/metadata tối thiểu, không chứa cả tài liệu hoặc token.
4. Worker xác minh nguồn, tải job từ DB và **kiểm tra lại quyền khi thực thi** nếu policy yêu cầu; không tin tenantId trong message tự khai.
5. Output chỉ chứa record còn được phép, với giới hạn số lượng và data minimization.
6. File được mã hóa/lưu riêng tư, có retention ngắn, không tự public.
7. Link download có reauthorization và TTL; quyền bị revoke phải được xử lý.
8. Worker idempotent; retry không tạo nhiều file hoặc làm trạng thái sai.
9. Audit ghi cả request accepted, permission checked, completed/denied và file download theo mức cần.
10. Kết quả không xác định không được trả là “export hoàn tất”.

**202 Accepted khác 200 OK với file đã tạo**. API không nên trả thành công cuối cùng trước khi job thực hiện và qua các điều kiện.

## 23. File download và pre-signed URL: một capability riêng

MeridianDocs lưu attachment và export trong private object storage. Có hai cách thường dùng: proxy download qua backend có authorization hoặc cấp một URL ký ngắn hạn sau khi kiểm quyền.

### Đường cấp URL an toàn

~~~text
Client requests download:
  -> Authenticate principal
  -> Resolve attachment and its tenant/resource
  -> Check action "attachment:download" + classification
  -> Validate not deleted/revoked and required assurance
  -> Issue limited-use or short-lived URL if policy allows
  -> Audit decision and issue event
~~~

URL ký là **bearer capability**: người có URL có thể truy cập trong thời hạn hiệu lực theo cơ chế lưu trữ. Do đó:

- Không log URL nguyên vẹn vào analytics/referrer hoặc email ngoài mục đích cho phép.
- Giới hạn method, object key, expiry và nơi sử dụng khi công nghệ hỗ trợ.
- Cần đánh giá nguy cơ khi quyền bị thu hồi trước khi URL hết hạn; TTL ngắn không luôn đáp ứng yêu cầu revoke tức thời.
- Object key phải do server xác định, không cho client tự trỏ sang bucket/tenant khác.
- Đừng mặc định một URL khó đoán là quyền truy cập an toàn vô thời hạn.
- File chứa PII phải có retention, deletion và incident handling riêng.

Nếu quy định bắt buộc quyền được kiểm tra ở thời điểm mỗi lần tải, proxy kiểm quyền tại download hoặc capability có cơ chế thu hồi phù hợp sẽ đáng cân nhắc hơn URL sống lâu.

## 24. Cache, CDN và API gateway: giữ nguyên phạm vi actor

Một API đã có authorization nhưng CDN lưu response của admin dưới cache key chỉ chứa URL có thể trả nội dung đó cho người khác.

### Câu hỏi review cache

- Response có dữ liệu public thực sự hay phụ thuộc user/tenant/role?
- Cache key có gắn tenant và ngữ cảnh cần thiết không?
- Một token/cookie khác có thể trúng cùng cache entry nhạy cảm không?
- Policy hoặc quyền đã bị revoke có làm dữ liệu cũ còn được phục vụ?
- Cache có lưu response 403/404 gây tiết lộ resource state giữa principal không?
- Có cache headers đúng để browser/proxy không chia sẻ dữ liệu riêng?
- Nếu cache lỗi, fallback có trả nhầm dữ liệu chưa xác thực không?

### Hướng xử lý

Với contract confidential, mặc định **private/no-store theo yêu cầu** và chỉ cho phép cache có policy, scope, invalidation và kiểm thử rõ. Với public template, explicit public cache có thể được bật sau khi xác minh data classification và cách làm mới.

Không coi cache là nguồn authorization. Quyền hiện hành phải được bảo toàn trước khi trả dữ liệu nhạy cảm, kể cả response là cache hit.

## 25. Quyền ở API và quyền ở worker phải tương thích

Một hệ thống dễ mắc lỗi khi:

- API ghi job theo quyền actor thật nhưng worker chạy role “system-admin” và không kiểm scope.
- CLI admin bỏ qua policy vì chỉ dùng trong mạng nội bộ.
- Một service khác gọi repository mà không qua PEP.
- Event consumer dùng field actorId/tenantId từ payload do nguồn không được xác minh phát.
- Service account có quyền đọc mọi tenant “để dễ hỗ trợ” dù chỉ cần một tập con.

### Hợp đồng principal propagation

Một tác vụ background có thể mang:

~~~json
{
  "job_id": "job-92cd",
  "job_type": "contract.export",
  "tenant_ref": "tenant-A",
  "requested_by": "user-17",
  "policy_scope_ref": "grant-abc",
  "created_at": "2026-12-03T10:15:00Z"
}
~~~

Đây là metadata ví dụ, **không phải bằng chứng quyền**. Worker phải lấy authoritative job record và xác minh scope/nguồn; nếu quyền có thể bị thu hồi trong lúc chờ, cần tái đánh giá. Worker identity chỉ được dùng để truy cập những năng lực hạ tầng cần thiết cho tác vụ.

### Chọn mô hình quyền của background task

| Mô hình | Thường phù hợp | Cần bảo vệ |
| --- | --- | --- |
| Run as requester's delegated scope | Tác vụ nhạy cảm đại diện user | Thời hạn ủy quyền, thu hồi, scope |
| Run as bounded service identity | Nhiệm vụ hệ thống đã có chủ sở hữu | Không mở quyền tổng, validate job và tenant |
| Privileged maintenance | Migration/DR có phê duyệt | JIT, approval, audit, giới hạn thời gian |

**Không mặc định worker có đặc quyền global chỉ vì hoạt động không có người tương tác trực tiếp.**

## 26. Xử lý policy service lỗi: fail secure đúng cách

Một lỗi nghiêm trọng là:

~~~typescript
// PHẢN VÍ DỤ: sai nghiêm trọng.
async function canAccess(): Promise<boolean> {
  try {
    return await policyEngine.check();
  } catch {
    return true; // Policy outage => toàn bộ request được phép.
  }
}
~~~

Thay vào đó, dùng kết quả có kiểu và xử lý theo hợp đồng:

~~~typescript
type Decision =
  | { kind: "permit"; validUntilMs: number; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; cause: string }
  | { kind: "invalid"; cause: string };

function mayProceed(decision: Decision): boolean {
  return decision.kind === "permit" &&
    decision.validUntilMs > Date.now();
}
~~~

Hàm mayProceed chỉ minh họa logic **default deny theo trạng thái**; production cần xác minh rằng decision thật sự thuộc actor, action, resource, tenant và nguồn tin cậy đang xử lý. Không để client tự cung cấp một object có kind = permit rồi vượt kiểm tra.

### Bảng quyết định khi dependency lỗi

| Tình huống | Hành vi |
| --- | --- |
| PDP trả deny hợp lệ | Từ chối với phản hồi an toàn |
| PDP timeout hoặc không có policy | Không thực thi; có thể trả 503 |
| PDP trả response sai signature/version | Không thực thi, alert và điều tra |
| Membership store không biết trạng thái | Không coi membership là active |
| KMS không giải mã được | Không trả plaintext, dùng DR hợp lệ hoặc dừng |
| Public template đã phân loại đúng | Có thể tiếp tục qua đường public được duyệt |
| Cập nhật policy bị lỗi giữa chừng | Không mở quyền mới; xác minh trạng thái và phục hồi |

Đối với chính sách có yêu cầu thu hồi tức thời, **cache policy cũ không thể tự động là fallback an toàn**. Nếu có policy snapshot có chữ ký và TTL, phải đánh giá thiết kế revocation, classification và phạm vi tác vụ trước khi dùng.

## 27. Rate limiting và abuse controls không thay authorization

Rate limiting giảm khả năng brute force, enumeration và quá tải, nhưng **một request duy nhất được trả dữ liệu tenant khác vẫn là lỗi authorization**.

Các giới hạn cần xem:

- Request rate theo client, account, tenant, endpoint và hành động.
- Kích thước body, số lượng resource IDs trong bulk API, độ sâu GraphQL.
- Quota và đồng thời cho export, download, search, invite và approval.
- Pagination limit, query timeout, complexity budget và hậu quả tài nguyên.
- Điều kiện xác định chủ thể thật khi proxy hoặc NAT che IP.
- Chống kẻ tấn công cố tình làm PDP timeout để mở fallback yếu hơn.

Trong trường hợp quá tải, hệ thống có thể **load shed** và trả 429/503, nhưng không được bypass authentication, policy hoặc data classification để tối ưu latency.

## 28. Audit: ghi “đã yêu cầu”, “đã từ chối” và “đã commit” riêng biệt

Audit phải phản ánh **kết quả thật**, không chỉ request đã đi qua controller. Với MeridianDocs, các hành động nhạy cảm gồm:

- Cấp/thu hồi membership và vai trò.
- Approve/cancel hợp đồng, thay quyền sở hữu.
- Export hoặc download dữ liệu nhạy cảm.
- Bật/chỉnh sửa policy hoặc workflow.
- Sử dụng break-glass và công cụ quản trị.
- Restore hoặc phát lại dữ liệu/role.

### Audit event minh họa

~~~json
{
  "event_type": "contract.approval",
  "event_id": "evt-2301",
  "actor_ref": "user-17",
  "tenant_ref": "tenant-A",
  "resource_ref": "contract-77",
  "action": "contract:approve",
  "decision": "permit",
  "outcome": "committed",
  "policy_version": "policy-v18",
  "resource_version": 9,
  "request_id": "req-90a1",
  "occurred_at": "2026-12-03T10:16:00Z"
}
~~~

Thông tin này vẫn có thể là dữ liệu cá nhân liên kết; cần giới hạn quyền xem, retention và mã hóa theo mức phù hợp. Không log token, nội dung hợp đồng, mật khẩu hoặc toàn bộ PDF chỉ để debug.

### Gắn audit với transaction

~~~mermaid
sequenceDiagram
    participant API as Approval use case
    participant DB as PostgreSQL transaction
    participant Pub as Outbox publisher
    participant A as Audit store
    API->>DB: UPDATE contract + INSERT audit_outbox
    DB-->>API: Commit thành công
    API-->>API: Trả trạng thái đã commit
    Pub->>DB: Read committed outbox
    Pub->>A: Publish with event ID (retry possible)
    A-->>Pub: Persist / acknowledgement
~~~

Nếu transaction rollback thì không được ghi event outcome committed. Nếu publisher offline, outbox còn dữ liệu để retry; consumer cần idempotency vì event có thể được gửi lặp. Đối với audit bắt buộc, lựa chọn này giảm khoảng trống giữa commit và ghi chứng cứ, nhưng vẫn phải thiết kế storage integrity, retention, backlog và sự cố DB.

## 29. Không làm lộ kết quả qua metrics, trace và lỗi

Một API có thể từ chối đúng HTTP request nhưng vẫn rò thông tin qua:

- Log chứa full URL/query/body kèm tên tài liệu hoặc token.
- Trace span attributes chứa giá trị secret hoặc plaintext.
- Message lỗi hiển thị “Contract thuộc tenant-B không tồn tại ở tenant-A”.
- Metrics gắn label bằng email hoặc contract ID làm bùng cardinality và lộ dữ liệu.
- GraphQL error paths có nested resource metadata.
- Timing khác biệt rõ giữa “tài nguyên tồn tại nhưng không có quyền” và “không tồn tại”.

### Chính sách hiển thị

- Response lỗi cho client có code, request ID và thông báo an toàn.
- Nội bộ có mã lý do và subject/resource reference tối thiểu để điều tra.
- Không đưa dữ liệu bí mật/PII vào URL có thể xuất hiện ở proxy logs.
- Áp allowlist field cho logging/tracing và kiểm tra log trong negative tests.
- Cân nhắc giảm thông tin phân biệt tồn tại của tài nguyên khi threat model yêu cầu.
- Không tắt audit khi hệ thống bị tấn công chỉ vì lưu lượng tăng; dùng buffer/aggregation an toàn phù hợp loại event.

Một endpoint có **deny đúng** nhưng log ra toàn bộ hợp đồng vẫn chưa đạt tính bí mật.

## 30. Rollout và migration chính sách không được tạm mở quyền

Khi chuyển từ “authenticated means allowed” sang deny by default, hệ thống cũ có thể có nhiều client và job chưa được inventory. Nếu bật chính sách thiếu kiểm soát, có thể vô tình chặn người dùng hợp lệ; nếu đội phát triển phản ứng bằng cách bật allow all, họ sẽ làm mất mục tiêu an ninh.

### Chiến lược chuyển đổi

1. Inventory các entrypoints, actions, resource types, tenant classes và clients.
2. Định nghĩa policy contract, explicit public routes và ngoại lệ có owner.
3. Triển khai PDP/PEP và các điểm kiểm soát dữ liệu; bổ sung negative tests trước.
4. **Shadow evaluation** có thể ghi chênh lệch giữa policy cũ/mới, nhưng không dùng shadow PERMIT để cấp thêm quyền.
5. Chuyển các tác vụ nhạy cảm theo canary hoặc từng tenant, quan sát deny và lỗi.
6. Khi policy mới chưa đủ điều kiện, dừng rollout/sửa policy có review, không gắn “permit all on error”.
7. Thu hồi legacy bypass, quyền worker quá rộng và flags tạm sau khi các đường vào đã được xác minh.
8. Test cả ứng dụng cũ/mới trong cửa sổ triển khai và đường DR.

### Khác biệt giữa business availability và security invariant

Một policy mới có thể từ chối nhầm một tác vụ hợp lệ, gây ảnh hưởng dịch vụ. Đội cần có cách sửa cấu hình nhanh với **review, phiên bản, audit và rollback/roll-forward**, nhưng không được phá bất biến “không có quyền thì không trả dữ liệu tenant khác”.

Vì vậy release gate đo đồng thời **false denies ảnh hưởng nghiệp vụ** và **false permits ảnh hưởng bảo mật**; với lỗi lộ dữ liệu nghiêm trọng, bảo vệ phải được ưu tiên trong quyết định dừng.

## 31. Ma trận kiểm thử deny by default: không chỉ test đường thành công

Muốn chứng minh nguyên tắc deny by default, cần kiểm tra **cả hành động hợp lệ lẫn những biến thể không hợp lệ hoặc thiếu thông tin**. Một API test chỉ xác nhận Viewer đọc hợp đồng của mình thành công không cho biết Viewer có bị chặn khi đọc hợp đồng người khác hay không.

### Ma trận chủ thể và ngữ cảnh

| Actor hoặc ngữ cảnh | Tài nguyên | Action | Kỳ vọng |
| --- | --- | --- | --- |
| Viewer active tenant A | Contract được cấp phép ở A | read | PERMIT |
| Viewer active tenant A | Contract confidential ở B | read | DENY, không lộ metadata |
| Viewer active tenant A | Contract ở A | update_draft | DENY |
| Editor active tenant A | Draft hợp lệ ở A | update_draft | PERMIT với version đúng |
| Editor active tenant A | Approved contract ở A | update_draft | DENY do domain state |
| Approver active tenant A | Contract do chính họ tạo, policy cấm tự duyệt | approve | DENY |
| Approver active tenant A | Submitted contract độc lập, scope đúng | approve | PERMIT khi đủ điều kiện |
| Admin tenant B | Contract ở A | export | DENY |
| Membership suspended/revoked | Contract thuộc tenant cũ | read | DENY |
| Principal không token | Bất kỳ contract private | read | Không thực thi |
| Token sai issuer/audience/chữ ký | Bất kỳ contract private | read | Không thực thi |
| Role không nhận diện được | Contract private | read | DENY |
| Tenant context rỗng hoặc không khớp | Contract private | read | DENY |
| PDP trả timeout/invalid | Contract private | export/approve | Không thực thi |
| Public caller | Explicit public template còn hiệu lực | read_public | PERMIT theo public policy |
| Public caller | Contract từng public nhưng đã chuyển private | read | DENY |

### Bằng chứng phải kiểm tra nhiều lớp

Một negative test chỉ đạt khi:

1. Response không trả dữ liệu trái quyền qua body/headers/error.
2. Không có thay đổi trạng thái ở database, queue, storage hoặc provider.
3. Cache/search/export không tạo đường phụ trả cùng dữ liệu.
4. Audit/telemetry có mã nguyên nhân phù hợp mà không log bí mật.
5. Kết quả thực thi từ principal và môi trường được kiểm tra là đáng tin.

**Test chỉ khẳng định status code = 403 là chưa đủ**: một handler có thể trả 403 sau khi đã ghi dữ liệu hoặc ghi PII vào log.

## 32. Kiểm thử ở cấp object, field, function và tenant

Những nhóm kiểm thử này nhằm kiểm chứng các thuộc tính khác nhau.

### 32.1. Object-level authorization

Đổi contractId theo các trường hợp:

- Cùng tenant, đúng quyền.
- Cùng tenant, nhưng không thuộc ACL được phép.
- Khác tenant.
- Contract đã bị xóa/thu hồi.
- Contract chuyển trạng thái sau khi policy được đánh giá.

Không coi UUID khó đoán là biện pháp phòng BOLA.

### 32.2. Function-level authorization

Thử trực tiếp các API create, submit, approve, export, update membership bằng Viewer/Editor/Approver/Admin ở những tenant khác nhau. Không phụ thuộc việc UI ẩn nút chức năng.

### 32.3. Field-level authorization

Gửi field không được khai báo: ownerId, tenantId, approvedBy, status, isPublic hoặc role. Đảm bảo API **từ chối hoặc bỏ qua một cách có chính sách rõ**, không làm thay đổi cột/thuộc tính trái phép. Kiểm tra response không tự lộ field mới vừa thêm vào entity.

### 32.4. Cross-tenant isolation

Dùng ít nhất hai tenant có tài nguyên với cùng tên, role khác nhau và các membership chồng lắp. Kiểm tra cả data access trực tiếp, list, search, pagination, worker, download và DB role.

### 32.5. Temporal authorization

Thu hồi quyền trước request, giữa request và commit, sau khi job vào queue, sau khi file được tạo nhưng trước khi download. Kiểm chứng thiết kế revocation ở từng mốc, đặc biệt với pre-signed URL và policy cache.

### 32.6. Dependency degradation

Tạo timeout/invalid response ở PDP, KMS, DB, queue hoặc audit sink. Đảm bảo hệ thống không tự mở quyền, tạo success giả hoặc làm mất audit bắt buộc.

## 33. Ví dụ kiểm thử TypeScript: hợp đồng quyền tại use case

~~~typescript
// Pseudocode test; fixture/mock cần được kiểm chứng ở integration tests.
describe("ReadContract deny-by-default", () => {
  it("denies a resource owned by another tenant", async () => {
    const actor = principal("user-17");
    const app = useCaseWithFixture({
      contractId: "contract-B",
      tenantId: "tenant-B"
    });

    await expect(
      app.execute(actor, "tenant-A", "contract-B")
    ).rejects.toThrow(SafeNotFoundError);

    expect(sensitiveDataReaderSpy).not.toHaveBeenCalled();
  });

  it("does not allow when the policy dependency is unavailable", async () => {
    const actor = principal("user-17");
    const app = useCaseWithPolicyUnavailable("tenant-A");

    await expect(
      app.execute(actor, "tenant-A", "contract-A")
    ).rejects.toThrow(PolicyUnavailableError);

    expect(sensitiveDataReaderSpy).not.toHaveBeenCalled();
  });

  it("does not treat a missing policy rule as permit", async () => {
    const decision = await testPolicy.evaluate({
      actor: principal("user-17"),
      tenant: "tenant-A",
      action: "contract:unknown-future-action",
      resource: contract("contract-A", "tenant-A")
    });

    expect(decision.kind).not.toBe("permit");
  });
});
~~~

Các helper là pseudocode. Test thực tế cần chạy integration/end-to-end với middleware, role DB, policy version và runtime config của hệ thống. Mock có thể luôn trả deny/permit theo setup mà không phát hiện một đường bypass thật.

### Mutation testing

Một phép thử hữu ích là tạm đổi điều kiện tenant equality thành true, bỏ kiểm tra membership hoặc đổi nhánh policy unavailable thành permit **trong môi trường test**, rồi xác minh negative tests fail. Nếu test vẫn xanh, bộ test chưa thực sự bảo vệ bất biến tương ứng.

## 34. API contract và OpenAPI: route mới phải tự khai báo quyền

OpenAPI có thể giúp mô tả authentication và các response nhưng **security scheme không tự biểu diễn đầy đủ object-level authorization**. API có OAuth scopes vẫn phải thực thi quy tắc tenant/resource ở runtime.

### Trích đoạn OpenAPI minh họa

~~~yaml
openapi: 3.0.3
info:
  title: MeridianDocs Contract API
  version: 1.0.0
paths:
  /v1/tenants/{tenantId}/contracts/{contractId}:
    get:
      operationId: readContract
      summary: Read a contract only when explicitly authorized
      security:
        - bearerAuth: []
      x-required-action: contract:read
      parameters:
        - name: tenantId
          in: path
          required: true
          schema:
            type: string
        - name: contractId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorized contract projection
        "401":
          description: Missing or invalid authentication
        "403":
          description: Action not permitted
        "404":
          description: Resource not accessible or not found
        "503":
          description: Required policy dependency unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

Trường x-required-action là **extension minh họa do tổ chức định nghĩa**, không được OpenAPI tự cưỡng chế. Pipeline có thể dùng extension để yêu cầu mỗi operation nhạy cảm ánh xạ tới policy action đã biết, nhưng backend vẫn phải kiểm tra quyền thật.

### Contract tests

- Route không khai báo action phải bị flag, ngoại trừ endpoint public explicit.
- Thay đổi action/response fields cần review security và version compatibility.
- Không cho một phương thức HTTP mới thừa hưởng quyền rộng mặc định.
- Thử client cũ và phiên bản API mới, bao gồm alternate host/path.
- Đảm bảo external API document không công bố hành vi “fallback allow” hoặc thông tin nhạy cảm.

## 35. CI/CD gates và bằng chứng trước phát hành

Một thiết kế deny by default đáng tin phải **được kiểm chứng liên tục**, không phụ thuộc trí nhớ của reviewer.

~~~mermaid
flowchart TD
    Commit["Code + policy change"] --> Map["Route-action mapping và inventory"]
    Map --> Static["Static checks: secret, SQL, unsafe field mapping"]
    Static --> Tests["Unit + contract + negative tests"]
    Tests --> Integration["IAM/DB/grants + queue + storage integration"]
    Integration --> Fault["PDP unavailable, replay, revoked credentials"]
    Fault --> Risk["Threat model diff + risk review"]
    Risk --> Gate{"Critical invariants PASS?"}
    Gate -->|"Không"| Stop["Block release / fix + retest"]
    Gate -->|"Có"| Canary["Canary với security telemetry"]
    Canary --> Monitor{"Security canaries và SLO đạt?"}
    Monitor -->|"Không"| Stop
    Monitor -->|"Có"| Promote["Promote + monitor"]
~~~

### Điều kiện chặn

1. Có endpoint trả dữ liệu private khi thiếu object authorization.
2. Test cross-tenant hoặc test Viewer gọi admin action thành công trái phép.
3. Policy outage làm một hành động nhạy cảm được permit.
4. Service/DB account mới có quyền broad không được duyệt.
5. Export worker không có scope hoặc bỏ qua reauthorization.
6. Attachment link có thể truy cập bằng scope/tenant trái quyền.
7. Audit của thay đổi đặc quyền có thể bị mất mà không có cơ chế được duyệt.
8. Thay đổi schema/recovery làm sống lại quyền hoặc dữ liệu đã thu hồi.

Những điều kiện này có thể được chia theo thay đổi liên quan để tối ưu thời gian CI/CD, nhưng không được **skip test và tự coi như pass**. Cần evidence gắn build, policy version và môi trường phù hợp.

### Không chỉ dựa vào tổng code coverage

95% line coverage không chứng minh object authorization nếu 5% còn lại là nhánh deny; thậm chí 100% line coverage có thể đạt khi test không có assertion đúng. Dùng thêm security-control coverage: **tập resource/action/entrypoint bắt buộc đã có kiểm chứng âm tính và fault tests**.

## 36. Observability và đo đúng mức độ deny by default

Tỷ lệ HTTP 403 tăng sau rollout có thể là dấu hiệu policy bảo vệ được nhiều hơn, hoặc là regression ảnh hưởng người dùng hợp lệ. Không diễn giải một metric đơn lẻ.

### Chỉ số đề xuất

| Metric | Cách dùng | Cạm bẫy |
| --- | --- | --- |
| Authz denied by action/tenant class | Phát hiện enumeration và role misuse | Không đưa tenant/user PII làm nhãn công khai |
| Policy unavailable/invalid rate | Theo dõi khả năng đánh giá quyền | Không gộp với explicit DENY |
| Cross-tenant canary | Đảm bảo isolation thật | Cần test nhiều entrypoint |
| New endpoints without policy mapping | Ngăn route mới mặc định allow | Inventory phải đầy đủ |
| Worker export authorization failures | Phát hiện job giả/revoked | Kiểm tra cả sự kiện khi job đã queue |
| Unauthorized DB grant attempts | Đo least privilege ở data boundary | Role test phải đúng như production |
| Sensitive field exposure tests | Phòng lộ dữ liệu qua DTO/cache/log | Không chỉ test JSON body |
| Presigned URL issuance/expiry/revocation | Quan sát download capability | TTL ngắn không thay revoke cần thiết |
| Stale policy or membership decisions | Kiểm tra quyền thu hồi kịp | Đừng chỉ đo cache hit rate |
| Audit delivery latency and loss | Truy vết privileged actions | Log entry không bảo đảm đã commit |

Một telemetry event có thể gồm request ID, action, loại kết quả, policy version và resource reference nội bộ. **Không ghi bearer token hoặc nội dung hợp đồng vào log** chỉ để dễ điều tra.

### Release canaries

Trước khi tăng traffic, tự động thử:

- Principal tenant A không đọc được contract B qua REST.
- Viewer không gọi được approve/export bất kể UI.
- Policy service invalid hoặc unavailable không cho permit.
- Job export của actor vừa bị revoked không tạo file.
- Download trái quyền không cấp URL.
- Các sự kiện deny/approve/export được ghi nhận trong giới hạn thời gian.

Nếu canary vi phạm một bất biến trọng yếu, cần dừng/phạm vi hóa rollout và điều tra.

## 37. Vận hành sau sự cố: quyền đã cấp sai và đường recovery

Giả định phát hiện một bản deploy đã dùng logic “mọi user active đều được export”, khiến một số actor tải dữ liệu ngoài scope trong một khoảng thời gian.

### Phản ứng kỹ thuật

1. **Containment:** tắt hoặc giới hạn chức năng export qua kill switch có audit, không mở thêm quyền vì khẩn cấp.
2. **Preserve evidence:** bảo vệ access/audit logs, job records, file issuance và provider/storage access events.
3. **Scope:** xác định thời gian, build/policy version, tenant, actor và file có thể đã xuất.
4. **Revoke:** vô hiệu file/link capability và credential liên quan trong phạm vi có thể, kiểm tra bản sao đã tạo.
5. **Fix:** sửa policy/action mapping, re-run negative tests và integration tests.
6. **Recovery:** chọn trạng thái quyền/dữ liệu đáng tin; nếu restore, reapply revocations và deletion decisions, đối soát giao dịch/jobs.
7. **Validation:** kiểm tra canary tenant isolation, quyền export và audit trước khi mở lại.
8. **Post-incident:** điều tra tác động, thực hiện nghĩa vụ thông báo theo quy định/chính sách áp dụng và sửa root cause.

### Không hiểu lầm rollback

Rollback binary có thể làm API trở lại phiên bản cũ, nhưng **không đảo ngược dữ liệu đã bị lộ**. Một restore snapshot cũ cũng có thể cấp lại quyền đã thu hồi, xóa mất giao dịch hợp lệ hoặc làm sống lại PII từng bị xóa. Vì thế phải tách rollback ứng dụng khỏi việc khôi phục niềm tin, dữ liệu và quyền.

### Giảm blast radius

Worker export, support CLI, admin grants và object storage nên có danh tính và scope riêng. Nếu một thành phần bị chiếm quyền, attacker không nên tự lấy toàn bộ data store hoặc thay đổi policy toàn hệ thống.

## 38. Bài tập thực hành: phát hiện lỗi “deny by default” trong một API

### Đề bài

Một nhóm xây API quản lý hợp đồng có endpoint:

~~~http
PATCH /v1/tenants/tenant-A/contracts/contract-23 HTTP/1.1
Authorization: Bearer <example-token>
Content-Type: application/json

{
  "title": "Contract update",
  "status": "approved",
  "ownerId": "user-evil"
}
~~~

Ứng dụng hiện thực:

~~~typescript
// PHẢN VÍ DỤ.
async function patchContract(req: ApiRequest) {
  const actor = verifyToken(req.authorization);
  if (!actor) throw new UnauthorizedError();

  const isMember = await membershipStore.exists(
    actor.subjectId,
    req.params.tenantId
  );
  if (!isMember) throw new ForbiddenError();

  try {
    const c = await contractStore.findById(req.params.contractId);
    return contractStore.save({ ...c, ...req.body });
  } catch {
    // Tránh chặn giao diện khi service policy/database lỗi.
    return { status: "ok" };
  }
}
~~~

**Yêu cầu:**

1. Chỉ ra ít nhất **tám lỗi bảo mật hoặc lỗi hợp đồng**.
2. Đề xuất policy riêng cho action update_draft.
3. Nêu những trường được nhận từ client và những trường phải cấm.
4. Thiết kế query/transaction chống cross-tenant và race.
5. Mô tả hành vi khi membership service, policy engine hoặc DB lỗi.
6. Viết sáu negative tests, một positive test và hai fault tests.
7. Đề xuất audit event để phân biệt requested, denied và committed.
8. Giải thích nếu code được đưa sang worker/GraphQL thì quyền được duy trì thế nào.

### Hướng giải tham khảo

**Các lỗi chính:**

| Lỗi | Vì sao nguy hiểm? | Kiểm soát đề xuất |
| --- | --- | --- |
| Chỉ kiểm tra user đã đăng nhập | Không biết actor có quyền sửa contract | Evaluate actor/action/resource |
| exists membership chưa kiểm active/role | Viewer hoặc suspended member vẫn qua | Membership validity + scope |
| Tin tenantId ở URL là ownership | Contract thuộc B vẫn được đọc qua A | Tenant binding từ DB đáng tin |
| findById không scope | BOLA/cross-tenant | Scoped repository + DB policy |
| Spread toàn bộ req.body | Mass assignment cho status/owner | Strict DTO allowlist |
| Không kiểm trạng thái draft | Đổi contract đã duyệt | Domain invariant |
| Không kiểm version | Lost update/TOCTOU | Conditional update + expectedVersion |
| Catch mọi lỗi rồi trả status ok | Success giả, che lỗi quyền và DB | Typed errors, deny/unavailable |
| Không có audit sau commit | Không thể điều tra đổi ownership | Transactional audit contract |
| Không có giới hạn input | Resource exhaustion hoặc bypass validator | Schema, size, field limits |
| Không xử lý null resource | Cập nhật object không tồn tại hoặc lỗi khó hiểu | Safe not-found/deny |
| Không tách endpoint approve | Editor tự duyệt bằng sửa status | Use case chuyển trạng thái riêng |

**Policy update_draft:** principal có membership active ở tenant sở hữu contract, role Editor hoặc Admin được cấp quyền sửa, contract đang draft, chưa deleted, classification/scope hợp lệ và version hiện hành. Không có rule grant phù hợp thì deny. Unknown role, policy unavailable hoặc resource mismatch đều không được commit.

**Input:** chỉ nhận title, description và expectedVersion (ví dụ), validate độ dài/kiểu và từ chối unknown fields. Không nhận status, ownerId, tenantId, approvedBy hoặc policy flags; thay đổi các trường đó cần use case khác có quyền rõ.

**Query:** cập nhật có điều kiện id, tenant_id, status, version; kiểm tra row count. Nếu policy đòi quyền mới nhất, sử dụng transaction hoặc tái kiểm tra phù hợp tại điểm ghi.

**Fault handling:** authn sai → 401; không có quyền → 403/404 theo threat model; DB conflict → 409; policy unavailable → 503, không commit; không bao giờ trả thành công giả.

**Kiểm thử:** actor tenant A sửa contract B; Viewer sửa draft; member bị revoke; Editor sửa approved contract; body chứa ownerId/status; token sai issuer; positive Editor hợp lệ sửa title và version tăng; policy timeout; DB timeout sau khi chưa rõ commit phải có cơ chế tra cứu hoặc trạng thái bất định theo hợp đồng, không báo ok. Với worker và GraphQL, dùng **cùng mô hình action/resource**, xác minh nguồn và runtime principal, không dựa vào controller REST.

## 39. Checklist review thiết kế API deny by default

### A. Chính sách và ranh giới tin cậy

- [ ] Mọi tài nguyên/action nhạy cảm có policy rõ và default không được cấp quyền.
- [ ] Đã có threat model cho BOLA, BFLA, mass assignment, policy outage và data leakage.
- [ ] Actor, action, resource, tenant và context đến từ nguồn tin cậy phù hợp.
- [ ] Không tin role, isAdmin, ownerId hoặc tenantId do client tự khai.
- [ ] Chỉ explicit public resource mới được phép truy cập vô danh.
- [ ] Unknown, missing, invalid, revoked, expired, policy unavailable không được thành permit.
- [ ] Điều kiện deny/allow và kết hợp nhiều role có semantics nhất quán.
- [ ] Quy tắc nghiệp vụ như state transition, separation of duties và version được cưỡng chế.

### B. API, dữ liệu và các đường thực thi

- [ ] Mọi REST/GraphQL/gRPC/WebSocket/CLI/worker entrypoint cần thiết được kiểm kê.
- [ ] Controller không có đường trực tiếp bỏ qua PEP tới dữ liệu nhạy cảm.
- [ ] Query và DB grants giới hạn tenant, quyền và data set thực tế.
- [ ] RLS, nếu dùng, được kiểm tra bằng role thật và connection pool context.
- [ ] Input dùng strict allowlist; output dùng projection theo dữ liệu được phép.
- [ ] List/search/count/pagination/cache không lộ object/field trái quyền.
- [ ] Export job kiểm quyền khi tạo, thực thi và tải theo chính sách.
- [ ] Download URL có scope, expiry và xử lý revocation phù hợp.
- [ ] Không có support/admin bypass thường trực hoặc header debug cấp quyền.
- [ ] Token/JWT được xác minh đúng issuer, audience, signature, expiry và trust anchor.

### C. Lỗi, observability, test và recovery

- [ ] PDP, KMS, identity và database outages không kích hoạt fail-open.
- [ ] Error response không tiết lộ metadata tồn tại của tài nguyên trái quyền.
- [ ] Audit phản ánh outcome thật, đặc biệt các thao tác đặc quyền sau commit.
- [ ] Log, trace và metrics không chứa token, secret hoặc nội dung hợp đồng dư thừa.
- [ ] Có positive, negative, abuse, cross-tenant và fault-injection tests.
- [ ] Tests bao phủ revoked role, stale cache, delayed job, duplicate event và TOCTOU.
- [ ] CI/CD gate chặn route mới thiếu action và mọi security-critical test fail.
- [ ] Có security canary cho rollout và kế hoạch dừng/khôi phục có kiểm chứng.
- [ ] Restore và event replay không phục hồi quyền/dữ liệu đã bị thu hồi hoặc xóa.
- [ ] Policy exception được ghi phạm vi, approval, owner, thời hạn và evidence.
- [ ] Các bề mặt tấn công/credential tạm được thu hồi sau migration hoặc incident.

## 40. Kết luận

**Thiết kế API với deny by default** không đơn thuần là “mặc định trả 403”. Đó là kiến trúc trong đó **mỗi hành động bảo vệ dữ liệu chỉ được thực thi khi có bằng chứng hợp lệ về danh tính, quyền, tài nguyên, ngữ cảnh và trạng thái nghiệp vụ**. Với MeridianDocs, nguyên tắc này phải xuyên suốt REST controller, use case, policy engine, repository, worker, storage, cache, audit và recovery.

Giá trị của deny by default nằm ở việc **không có quyền ngầm**, không lấy “đã đăng nhập” thay cho object authorization, không coi lỗi dependency là cho phép, không để worker hoặc admin tool bỏ qua PEP, và không cho bản sao/cache/restore phá ranh giới dữ liệu đã bảo vệ. Tổ chức có thể cân bằng availability bằng degraded mode phù hợp, nhưng **không được đánh đổi thành false permit trên tài nguyên nhạy cảm**.

Ba câu hỏi để kết thúc design review là: **Ai được phép thực hiện chính xác hành động nào trên tài nguyên nào? Tất cả đường tới dữ liệu đều thực thi điều kiện đó hay vẫn có bypass? Nếu thông tin quyền, policy hoặc dependency không đáng tin, hệ thống từ chối an toàn và phục hồi ra sao?** Khi có câu trả lời được chứng minh bằng test và audit, API mới thực sự triển khai nguyên tắc deny by default.
