# Contract giữa service

> **Chương:** Secure distributed composition  
> **Bài học:** Contract giữa service  
> **Ngữ cảnh:** Security Design — Secure Design Principles. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure và ranh giới tin cậy để kết hợp nhiều service thành một hệ thống an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **service contract** trong hệ phân tán và phân biệt hợp đồng cú pháp, ngữ nghĩa, bảo mật, vận hành với bảo đảm giao dịch.
2. Xác định trách nhiệm producer/consumer và điểm thực thi kiểm soát tại các ranh giới tin cậy.
3. Thiết kế hợp đồng authentication, authorization, delegation và tenant isolation trong chuỗi gọi nhiều service.
4. Định nghĩa hợp đồng request/response, error, retry, timeout, idempotency, correlation và dữ liệu nhạy cảm.
5. Xây dựng contract cho message/event bất đồng bộ: nguồn sự kiện, schema version, trạng thái, replay, ordering và dữ liệu điều khiển.
6. Phân biệt **được xác thực**, **được phép**, **được chấp nhận để xử lý** và **đã hoàn thành** khi nhiều service hợp thành một nghiệp vụ.
7. Đặt ra chính sách versioning, tương thích ngược, triển khai dần, thu hồi và kiểm thử hợp đồng khi thay đổi.
8. Áp dụng checklist review kiến trúc và tình huống thực hành trước khi triển khai hệ thống đa tenant.

## 1. Contract giữa service là gì?

**Service contract** là tập cam kết, giả định và giới hạn mà các thành phần dùng để tương tác với nhau. Một contract nói rõ **ai gọi ai, được làm gì, gửi dữ liệu gì, nhận kết quả gì, khi nào kết quả có hiệu lực, lỗi xử lý thế nào và điều gì không được phép suy diễn**.

Trong một ứng dụng đơn khối, nhiều lời gọi hàm diễn ra trong cùng quy trình, có thể dùng chung transaction và mô hình quyền. Khi tách thành nhiều service, mỗi bước vượt qua một ranh giới về mạng, vòng đời triển khai, dữ liệu, quyền và độ tin cậy. Không thể mặc nhiên xem một request từ service A là đúng, được phép hoặc còn hiệu lực chỉ vì nó đến từ “nội bộ”.

Ví dụ nền tảng học tập có luồng xuất báo cáo:

- Client gọi **Report API**.
- Report API xác minh principal, tenant, tài nguyên và quyền xuất.
- Report API tạo job trong **Queue**.
- **Export Worker** xử lý job, lấy dữ liệu và ghi file vào **Object Storage**.
- **Notification Service** gửi thông báo khi job hoàn tất.

Nếu chỉ thống nhất một JSON gồm report_id và tenant_id, mỗi service có thể hiểu khác nhau:

- Worker coi tenant_id trong message là dữ kiện đã được xác minh, nhưng producer lại cho client tự điền.
- Report API coi “job queued” là “đã xuất thành công”.
- Worker retry sau lỗi và tạo hai file, trong khi API nghĩ mỗi yêu cầu tạo một file.
- Notification gửi signed URL không giới hạn thời gian.
- Quyền của người dùng bị thu hồi sau khi job được enqueue nhưng trước khi worker chạy.

Tất cả đều là **lỗi hợp đồng giữa service**, dù JSON hợp lệ.

### 1.1. Contract không phải chỉ là OpenAPI hoặc Protobuf

| Lớp hợp đồng | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| **Transport** | Giao tiếp qua giao thức gì, giới hạn kết nối và deadline? | HTTPS, gRPC, mTLS, HTTP status, timeout. |
| **Schema** | Tên trường, kiểu dữ liệu, giá trị hợp lệ? | report_id là chuỗi, event_type là enum, schema_version. |
| **Semantic** | Mỗi trường và trạng thái có ý nghĩa gì? | queued nghĩa là chờ xử lý, không phải completed. |
| **Security** | Danh tính nào đáng tin, ai cấp quyền, dữ liệu nào được phép gửi? | Xác minh service identity, principal, tenant, resource authorization. |
| **Consistency** | Trạng thái và sự kiện được commit, quan sát, lặp hoặc sắp thứ tự ra sao? | Transactional outbox, at-least-once delivery, idempotency. |
| **Failure** | Timeout, retry, dependency outage và trạng thái không chắc chắn xử lý thế nào? | Unknown outcome, retry có khóa bất biến, deny khi quyền chưa rõ. |
| **Operational** | Ai sở hữu, đo lường, nâng phiên bản và ứng phó sự cố? | Owner, SLO, audit, compatibility tests, deprecation window. |

OpenAPI, JSON Schema, AsyncAPI hoặc Protobuf hỗ trợ mô tả một phần contract. Nhưng **một request hợp schema không đồng nghĩa được phép truy cập**, và một phản hồi HTTP 200 không tự chứng minh kết quả nghiệp vụ đã commit.

### 1.2. Consumer và provider có thể hiểu sai nhau

**Provider** là thành phần cung cấp API/event hoặc thực hiện hành động. **Consumer** là thành phần gọi hoặc xử lý kết quả. Hai bên phải thống nhất không chỉ kiểu dữ liệu mà cả các **precondition** và **postcondition**.

Ví dụ:

~~~text
Operation: export.request
Precondition:
  - Caller workload đã được xác thực
  - Initiator và tenant scope đã được xác minh
  - Report tồn tại trong tenant đang được phép
  - Authorization hợp lệ ở điểm ra quyết định
  - Request hợp schema và còn trong giới hạn

Postcondition khi trả accepted:
  - Yêu cầu đã được ghi bền theo contract
  - Trả operation_id để theo dõi
  - Chưa khẳng định export đã hoàn thành

Không được suy luận:
  - Người dùng đã tải dữ liệu
  - File đã được tạo
  - Quyền sẽ còn hợp lệ vô thời hạn
~~~

Chính những câu “không được suy luận” giúp giảm **trust expansion** — việc một service vô tình trao cho service khác độ tin cậy rộng hơn mục đích ban đầu.

## 2. Vì sao distributed composition có rủi ro đặc biệt?

**Secure distributed composition** là việc kết hợp nhiều thành phần sao cho các thuộc tính bảo mật vẫn được duy trì **trên toàn bộ chuỗi**, không chỉ trong từng service riêng lẻ.

Một IdP xác thực token đúng; policy service trả quyết định quyền đúng; queue chuyển message đúng; worker ghi file đúng. Tuy nhiên, toàn hệ thống vẫn có thể sai nếu:

- Quyết định quyền được thực hiện cho tài nguyên T9 nhưng job dùng report của T12.
- Worker tin một thông tin actor cũ hoặc giả mạo.
- Service A trả trạng thái “success” trong khi service B thất bại.
- Một sự kiện trễ làm đảo ngược trạng thái mới hơn.
- Hai request retry cùng thao tác và tạo tác dụng phụ lặp.
- Một thành phần tự chọn fallback không an toàn khi dependency khác lỗi.

Hệ thống phân tán làm tăng các khác biệt:

1. **Ranh giới tin cậy:** service khác có danh tính, khóa và quyền riêng.
2. **Không có transaction toàn cục mặc định:** commit tại A không đồng nghĩa commit tại B.
3. **Thông tin cũ:** policy, membership, resource state và cache có thể thay đổi giữa các bước.
4. **Mạng không chắc chắn:** timeout không chứng minh thao tác đã thất bại.
5. **Vòng đời độc lập:** phiên bản triển khai và schema có thể không đồng bộ.
6. **Thực thi lặp hoặc không theo thứ tự:** message có thể được deliver lại hoặc đến trễ.
7. **Trách nhiệm chia cắt:** mỗi nhóm có thể cho rằng nhóm khác đã kiểm soát rủi ro.

Contract biến các giả định ngầm thành điều kiện **được ghi rõ, thực thi và kiểm thử**.

## 3. Từ mô hình đe dọa đến contract

Không nên viết contract bảo mật bằng cách thêm vài field token vào API. Hãy xuất phát từ tài sản, hành vi rủi ro và ranh giới tin cậy.

### 3.1. Ma trận trách nhiệm

| Tài sản/thuộc tính | Service chịu trách nhiệm chính | Consumer phải làm gì? | Không được tin mặc định |
|---|---|---|---|
| Danh tính người dùng | IdP / token verifier | Kiểm tra issuer, audience, expiry và ngữ cảnh. | user_id hoặc role trong body/header do client gửi. |
| Quyền trên báo cáo | Report API / policy enforcement | Gọi điểm kiểm soát với resource thực. | Chỉ cần token hợp lệ là được export. |
| Tenant isolation | Service sở hữu dữ liệu và tầng lưu trữ | Ràng buộc tenant vào truy vấn và resource. | tenant_id do upstream tự khai nhưng không có chứng cứ. |
| Tác vụ export | Report API + Export Worker | Nối bằng operation_id, xác minh scope trước khi thực thi. | Message có mặt trong queue nghĩa là được phép. |
| Object storage | Storage service và IAM | Chỉ ghi/đọc object trong phạm vi đã cấp. | Quyền bucket toàn hệ thống từ một worker. |
| Sự kiện bảo mật | Producer và audit pipeline | Phát event tại điểm quyết định/commit, có độ bền cần thiết. | Debug log là bằng chứng audit đầy đủ. |
| Deployment | CI/CD và runtime policy | Kiểm tra nguồn, artifact và cấu hình đã phê duyệt. | Phiên bản hiện tại vẫn tương thích chỉ vì tên API không đổi. |

### 3.2. Câu hỏi cần trả lời khi review

- **Dữ liệu nào được tin?** Danh tính caller, tenant, chủ sở hữu resource, trạng thái job, decision?
- **Tin dựa trên bằng chứng nào?** mTLS, verified token, signed capability, record trong database?
- **Có quyền làm gì?** read, update, export, delete, grant role, sign, decrypt?
- **Đánh giá quyền ở thời điểm nào?** Khi nhận request, khi enqueue, khi worker thực thi hay khi tải file?
- **Hậu quả nếu message bị phát lại hoặc đến trễ?**
- **Ai sở hữu xử lý lỗi và reconciliation?**
- **Cách phát hiện hợp đồng bị vi phạm?**

Câu trả lời cần được phản ánh trong giao thức, code, cấu hình, kiểm thử và tài liệu triển khai.

## 4. Ranh giới tin cậy trong hệ nhiều service

~~~mermaid
flowchart LR
    C["Client không đáng tin"] --> G["Gateway"]
    G --> API["Report API"]
    API --> ID["Identity verifier"]
    API --> P["Policy service"]
    API --> DB[("Report DB + Outbox")]
    DB --> REL["Outbox relay"]
    REL --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> P
    W --> S[("Object Storage")]
    W --> E["Completion event"]
    E --> N["Notification service"]
    API --> AUD[("Protected audit store")]
    W --> AUD
~~~

Một mũi tên trong sơ đồ là một **giao diện có hợp đồng**; không phải lời chứng nhận rằng hai đầu mũi tên cùng mức tin cậy.

| Ranh giới | Bên gọi phải chứng minh | Bên nhận phải kiểm tra |
|---|---|---|
| Client → Gateway/API | Thông tin xác thực của user theo giao thức. | Token/session, giới hạn input, action và route. |
| API → Policy | Workload identity và input quyết định đáng tin. | Quyền caller dùng policy, schema, tenant/resource và version. |
| API → DB | Identity ứng dụng/DB và operation có quyền. | Query giới hạn tenant, transaction và constraints. |
| Relay → Queue | Producer được phép publish topic. | Quyền publish, giới hạn payload, schema, retention. |
| Queue → Worker | Message được vận chuyển từ đường được phép. | Job còn hợp lệ, producer/context, replay, quyền thực thi. |
| Worker → Storage | Workload identity có quyền trong object scope. | Bucket/path/action/tenant policy; chống ghi nhầm phạm vi. |
| Worker → Notification | Event đã hoàn tất, đủ ngữ cảnh và chính sách. | Nguồn, schema, idempotency, người nhận được xác minh. |

Một consumer không được suy diễn rằng **“đã qua queue thì đã được authorize”**. Producer, queue, handler, dữ liệu và trạng thái đều có thể thay đổi.

## 5. Định nghĩa hợp đồng bảo mật theo từng service

Một security contract nên mô tả cả **điều bắt buộc kiểm tra** lẫn **điều không được phép thực hiện**.

### 5.1. Mẫu service contract

~~~text
Service: export-worker
Operation: execute_export_job
Trust domain: internal production workloads

Caller:
  - Chỉ job topic/relay được cấu hình có quyền
  - Worker có workload identity riêng

Input:
  - operation_id, job_id, tenant_id, report_id
  - initiator_id đã được API xác thực
  - policy_context_version và created_at
  - schema_version, event_id

Preconditions:
  - Job tồn tại trong database nghiệp vụ
  - Payload trùng thông tin job đã commit
  - Tenant/resource thuộc phạm vi được cấp
  - Quyền thực thi được xác minh theo policy đã định
  - Job chưa được hoàn tất hoặc hủy

Postconditions:
  - Completed chỉ sau khi output được ghi và xác minh
  - Failure không trả success giả
  - Side effect có idempotency theo operation_id

Security:
  - Không dùng token user lâu dài trong queue
  - Không có quyền bucket toàn tenant ngoài nhiệm vụ
  - Không log raw report hoặc signed download URL

Failure:
  - Policy unavailable => defer/deny, không auto-allow
  - Duplicate event => không xuất trùng tác động
  - Unknown outcome => reconcile theo operation_id

Owner:
  - Reporting team + Platform/Security
~~~

Mẫu này không thay thế API spec; nó làm rõ các điều kiện mà schema không thể tự nói hết.

### 5.2. Phân biệt contract và implementation

Contract phải nói rõ **bất biến cần giữ**; implementation có thể thay đổi mà không phá hợp đồng.

Ví dụ, bất biến “một operation_id không được tạo nhiều export có tác dụng khác nhau” có thể được triển khai qua unique constraint, state machine, idempotent writer hoặc cơ chế dedup. Consumer không cần biết từng câu SQL, nhưng phải biết **semantics khi retry**.

Nếu một implementation đổi từ đồng bộ sang queue bất đồng bộ, contract trả về phải đổi hoặc được viết từ đầu để không hứa hoàn thành ngay lập tức.

## 6. Authentication giữa service: danh tính workload

Trong hệ phân tán, cần phân biệt **danh tính service gọi** với **danh tính người dùng khởi tạo nghiệp vụ**.

- **Workload identity:** xác minh thành phần đang gọi là report-api hay export-worker.
- **User principal:** con người hoặc tài khoản đã xác thực tạo yêu cầu.
- **Executor:** thành phần thực sự ghi file, đổi quyền hoặc gửi thông báo.
- **Delegation context:** quyền mà một service được phép thay mặt user thực hiện trong phạm vi cụ thể.

### 6.1. mTLS không tự thay authorization

mTLS có thể giúp hai service xác thực danh tính workload trong PKI đã cấu hình và bảo vệ kênh truyền. Nhưng chứng nhận caller là export-worker **không đồng nghĩa** caller được phép đọc mọi report.

Ví dụ:

~~~text
Transport identity: export-worker.production
Action: report.read_for_export
Resource: report R7
Tenant: T9
Delegation: initiated_by U42, operation OP-81
Decision: allow only after resource/scope checks
~~~

Nếu một service có certificate hợp lệ nhưng bị chiếm quyền, least privilege và kiểm soát tenant vẫn cần giới hạn tác động.

### 6.2. Những thuộc tính cần kiểm tra

- Danh tính workload đến từ cơ chế được cấu hình đáng tin.
- Issuer/trust anchor phù hợp, certificate/token còn hiệu lực.
- Audience và service đích đúng; không dùng token dành cho A để gọi B.
- Hành động và tài nguyên được cấp quyền riêng.
- Credential có thời hạn, rotation và revocation.
- Không đưa secret vào log, trace, URL hoặc queue payload không cần thiết.
- Không dựa vào IP nội bộ hoặc hostname do client tự khai làm xác thực duy nhất.

**Zero trust trong hệ phân tán** không nghĩa mỗi message đều cần một popup. Nó nghĩa danh tính, ngữ cảnh và quyền được kiểm tra ở điểm phù hợp, không miễn kiểm tra chỉ vì lưu lượng nằm trong mạng nội bộ.

## 7. User identity propagation và delegation

Một request của người dùng có thể đi qua gateway, API, policy, queue và worker. Contract phải nói rõ **thông tin nào được truyền tiếp** và **bên nào chịu trách nhiệm xác minh lại**.

### 7.1. Không forward access token bừa bãi

Chuyển nguyên token user đến mọi service khiến:

- Token có audience không phù hợp với service đích.
- Nhiều thành phần được quyền sử dụng token rộng hơn cần thiết.
- Token có thể tồn tại trong queue và log lâu hơn vòng đời hợp lệ.
- Khi token hết hạn hoặc bị thu hồi, job có thể hành xử không nhất quán.
- Service trung gian có khả năng lạm dụng token ngoài action đã yêu cầu.

Thay vào đó, cân nhắc **token exchange**, scoped capability hoặc service-to-service identity kèm initiator context đã được xác minh và kiểm tra quyền tại điểm thực thi.

### 7.2. Một hợp đồng ủy quyền rõ nghĩa

~~~text
Initiator: U42
Executor: export-worker.production
Allowed action: report.export
Resource: report R7, tenant T9
Operation: OP-81
Valid until: time bound approved by policy
Proof: server-issued scoped capability or committed job state
Replay control: one operation_id, idempotent execution
Revocation behavior: defined and testable
~~~

Các thuộc tính phải được tạo/kiểm tra bởi thành phần có thẩm quyền. Không tin trường is_admin hoặc verified_user do client hoặc producer không có quyền tự gửi.

### 7.3. Quyền tại thời điểm enqueue hay execution?

Ba cách thường gặp:

| Phương án | Tính chất | Rủi ro cần giải quyết |
|---|---|---|
| **Reauthorize khi thực thi** | Worker kiểm tra lại theo policy hiện thời. | Quyền mới, resource đổi, dependency lỗi; cần quyết định khi deny. |
| **Scoped capability có hạn dùng** | Job mang bằng chứng đã được cấp quyền cho action/resource cụ thể. | Bảo vệ signer, chống replay, expiry, revocation và thay đổi policy. |
| **Snapshot quyết định được phê duyệt** | Quyền được chốt cho một tác vụ tại thời điểm nhất định. | Phải quy định rõ khi nào snapshot được chấp nhận và cách hủy job. |

Không có giải pháp duy nhất cho mọi nghiệp vụ. Quan trọng là xác định và kiểm thử **điều kiện hiệu lực quyền xuyên thời gian**.

## 8. Authorization contract: không nhầm caller với người được thay mặt

Một service được xác thực có thể gửi yêu cầu, nhưng điều đó chưa cho phép thao tác trên bất kỳ dữ liệu nào. Mọi yêu cầu nhạy cảm phải xác định:

~~~text
Decision = Authorize(
    verified_actor_or_delegation,
    action,
    actual_resource,
    tenant_scope,
    policy_context
)
~~~

### 8.1. Bất biến cần giữ

- Resource được tải trong đúng tenant hoặc được kiểm tra tenant độc lập.
- Action cụ thể được kiểm tra, không chỉ một role chung.
- Caller service chỉ được phép thực hiện phạm vi chức năng của nó.
- Quyền của người khởi tạo không bị nâng tự động khi đi qua worker.
- Không có đường API, admin, batch hoặc consumer bỏ qua kiểm soát.
- Khi không thể xác minh quyền, không được mặc định allow.
- Quyền được thu hồi có tác động rõ lên các job chưa thực thi.

### 8.2. Confused deputy trong composition

**Confused deputy** xảy ra khi một service có quyền mạnh bị bên khác khiến nó sử dụng quyền đó trái phạm vi. Ví dụ export-worker có quyền đọc mọi tenant; một producer không đủ quyền gửi job với tenant_id=T12. Nếu worker chỉ tin message, nó có thể đọc dữ liệu tenant T12 thay cho caller.

Phòng vệ:

1. Giới hạn producer có thể publish vào job topic.
2. Worker đối chiếu job trong database có quyền và phạm vi.
3. Kiểm tra authorization/capability theo action/resource.
4. Storage IAM giới hạn tenant/object path nếu có thể.
5. Không cho phép arbitrary bucket/key/path từ payload không tin.
6. Audit và cảnh báo khi có tenant/resource mismatch.

## 9. Hợp đồng request/response đồng bộ

Với HTTP/gRPC, schema cần mô tả kiểu dữ liệu, giá trị bắt buộc và phiên bản. Nhưng contract cần thêm hành vi.

### 9.1. Ví dụ mô tả API

~~~yaml
operation: POST /v1/reports/{report_id}/exports
authentication:
  user: required
  workload: verified at service boundary
authorization:
  action: report.export
  resource: report_id resolved within verified tenant
request:
  content_type: application/json
  body:
    export_format: [csv, pdf]
    idempotency_key: required
success:
  http_status: 202
  meaning: request durably accepted, not completed
  fields:
    operation_id: string
    status: queued
errors:
  - 400: invalid request structure
  - 401: authentication required/invalid
  - 403: policy denies this action
  - 404: resource unavailable to caller
  - 409: conflicting operation or idempotency key
  - 429: rate limit
  - 503: dependency unavailable, no operation committed
security:
  - no raw user ID/tenant override in request body
  - no export URL returned before resource is ready
  - error details must not expose another tenant's data
~~~

Các mã HTTP trên là **thiết kế minh họa**, không phải quy tắc cứng cho mọi hệ thống. Ẩn hay phân biệt 403/404, cách trả 503, khả năng retry và nội dung phản hồi phải nhất quán với chính sách chống lộ thông tin và trạng thái commit.

### 9.2. Precondition, postcondition và trạng thái quan sát được

Một contract cần chỉ ra:

- Request hợp lệ về cấu trúc chưa chắc hợp lệ về quyền.
- 202 Accepted nghĩa là hệ thống đã nhận công việc theo bảo đảm đã định, không phải file đã tạo.
- 200/201/204 chỉ được dùng theo ý nghĩa đã định của operation.
- Nếu timeout, consumer **không được kết luận chắc chắn đã thất bại**: server có thể đã commit trước khi kết nối bị ngắt.
- Nếu trả job_id, phải có API xem trạng thái theo quyền, không lộ trạng thái job tenant khác.

### 9.3. Validation ở đúng ranh giới

| Loại | Ví dụ | Ai thực thi? |
|---|---|---|
| Cú pháp | Chuỗi/enum, cỡ payload, ký tự hợp lệ. | Service nhận request. |
| Ngữ nghĩa | export_format được hỗ trợ với loại report. | Domain service. |
| Danh tính | Principal và workload đã xác thực. | Auth middleware/service tin cậy. |
| Quyền | Actor có quyền export report R7. | Policy enforcement ở điểm truy cập. |
| Tenant | Report thuộc tenant trong phạm vi caller. | Domain/data layer. |
| Trạng thái | Report chưa bị xóa, job không cancelled. | Service sở hữu state. |
| Bảo vệ dữ liệu | Không xuất thông tin ngoài phạm vi được phép. | Service sở hữu dữ liệu và output adapter. |

Validate ở gateway có ích, nhưng không thay thế validation trên resource thực ở domain service.

## 10. Hợp đồng dữ liệu và JSON Schema

Một schema xác định **hình dạng** dữ liệu để giảm ambiguity. Cần chọn tên trường rõ nghĩa và version.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ExportRequestedV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "event_id",
    "operation_id",
    "tenant_id",
    "report_id",
    "initiator_id",
    "occurred_at"
  ],
  "properties": {
    "schema_version": { "const": "1.0" },
    "event_id": { "type": "string", "minLength": 1 },
    "operation_id": { "type": "string", "minLength": 1 },
    "tenant_id": { "type": "string", "minLength": 1 },
    "report_id": { "type": "string", "minLength": 1 },
    "initiator_id": { "type": "string", "minLength": 1 },
    "occurred_at": { "type": "string", "format": "date-time" }
  }
}
~~~

### 10.1. Schema không tự xác minh provenance

Một JSON có trường initiator_id=U42 có thể hợp schema nhưng vẫn bị giả. Consumer phải biết:

- Ai được quyền phát event type này?
- Event được lấy từ commit nào, do source nào xác nhận?
- Trường initiator_id lấy từ authentication context hay client body?
- Có đối chiếu operation_id với job record không?
- Có hạn chế scope tenant và resource không?
- Nếu field thiếu, sai version hoặc không rõ nguồn, phải reject/quarantine thế nào?

Tính đúng cú pháp là **điều kiện cần**, không phải điều kiện đủ của contract bảo mật.

### 10.2. Strict hay extensible?

Cho phép thêm trường giúp tương thích khi mở rộng nhưng có thể tạo rủi ro khi consumer đọc field không được chuẩn hóa. Mỗi hệ thống cần chính sách:

- Producer giữ tập field cho phép, tránh gửi bí mật.
- Consumer bỏ qua trường mới chỉ khi contract nói điều đó an toàn.
- Trường liên quan đến identity, authorization, tenant, amount hoặc hành động nguy hiểm không được có default mơ hồ.
- Không coi unknown enum là allow hoặc trạng thái thành công.
- Có version negotiation/migration khi cần thay đổi ngữ nghĩa.

## 11. Event contract cho message bất đồng bộ

Message thường được deliver **ít nhất một lần** theo cấu hình hệ thống; consumer có thể nhận lại, đến trễ, không theo thứ tự tổng thể hoặc sau khi state thay đổi.

Một event contract phải chỉ rõ:

- **Event type:** loại sự kiện có ngữ nghĩa ổn định.
- **Producer identity:** ai được phép phát.
- **Aggregate/resource identity:** tài nguyên nghiệp vụ mà event liên quan.
- **Event ID và operation ID:** dedup và correlation.
- **Tenant/purpose:** phạm vi được phép.
- **Occurred_at và received_at:** thời gian nguồn và thời gian tiếp nhận, với giới hạn đồng hồ.
- **Version:** schema và semantic version.
- **Delivery guarantees:** at-least-once, ordering phạm vi nào, replay policy.
- **Security classification:** dữ liệu nhạy cảm nào được phép đi qua topic.
- **Failure behavior:** retry, dead-letter, quarantine, escalation và reconciliation.

### 11.1. Event ví dụ

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-4c23",
  "event_type": "report.export.requested",
  "operation_id": "op-817",
  "job_id": "job-308",
  "tenant_id": "T9",
  "report_id": "R7",
  "initiator_id": "U42",
  "requested_format": "csv",
  "occurred_at": "2026-11-07T03:20:18Z",
  "source": "report-api",
  "authorization_policy_version": "v23"
}
~~~

Đây là dữ liệu giả lập. Trường source trong payload **không phải bằng chứng xác thực producer**. Cần quyền topic, workload identity, xác nhận record đã commit hoặc chữ ký/capability theo thiết kế để đánh giá nguồn.

### 11.2. Event là fact hay command?

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Command** | Đề nghị bên nhận thực hiện hành động. | execute-export, cancel-export. |
| **Domain event** | Một trạng thái/hành động đã xảy ra tại source. | report.export.requested, role.changed. |
| **Audit event** | Bằng chứng cho hành động/điều kiện cần truy cứu. | permission.changed.committed. |
| **Integration event** | Thông báo cho consumer về một sự kiện đã được chuẩn hóa. | export.completed.v1. |

Một message tên ExportCompleted mà chỉ ghi khi request được enqueue là sai ngữ nghĩa, dù schema hợp lệ. Một domain event không tự cấp cho consumer quyền thực hiện action khác.

## 12. Ordering, causal relationship và tính nhất quán

Trong hệ phân tán, một request có thể tạo nhiều sự kiện có thời gian gần nhau. Nếu các service dùng clock khác nhau, timestamp không luôn cho thứ tự tuyệt đối.

### 12.1. Tình huống khó

1. Role của U42 bị thu hồi.
2. Một event role.revoked đến worker chậm hơn job đã enqueue.
3. Worker xử lý job bằng policy cache cũ.
4. Một retry tạo file lần hai.
5. Notification hoàn tất đến trước khi analytics nhận job.started.

Contract cần quy định **thứ tự nào thật sự cần giữ**, ví dụ thứ tự cập nhật trên một aggregate hoặc version của role policy.

### 12.2. Những kỹ thuật có thể dùng

- Aggregate version hoặc monotonic sequence cho một resource.
- Optimistic concurrency hoặc conditional update khi thay state.
- Dùng operation_id/job_id nối sự kiện, không dựa vào timestamp đơn độc.
- Kiểm tra trạng thái đã commit trước khi xử lý side effect.
- Reauthorization hoặc capability có giới hạn hiệu lực khi chạy job.
- Consumer bỏ qua event cũ hơn trạng thái đã được áp dụng khi semantics cho phép.
- Không giả định tất cả partition của một queue có thứ tự toàn cục.

Hợp đồng chỉ nên cam kết mức ordering mà hạ tầng và thiết kế có thể chứng minh. Một queue giữ thứ tự trong một partition chưa chắc đảm bảo thứ tự giữa nhiều partition, consumer hoặc hệ thống khác.

## 13. Retry, timeout và idempotency contract

**Timeout không chứng minh thao tác đã không xảy ra.** Service có thể commit và trả response, nhưng đường truyền đứt trước khi client nhận.

### 13.1. Ví dụ hai lần tạo job

~~~text
Client -> API: create export (idempotency_key=K1)
API -> DB: commit job OP-81
API -> Client: response bị timeout
Client -> API: retry K1
~~~

Nếu API tạo job mới cho lần retry, hệ thống có thể xuất dữ liệu hai lần và gửi hai thông báo.

Hợp đồng phù hợp cần nói:

1. Idempotency key được tạo cho một **ý định nghiệp vụ**.
2. Key được scope theo caller/tenant/operation phù hợp, không dùng làm credential.
3. Cùng key với cùng request nghĩa là cùng operation/result theo chính sách.
4. Cùng key nhưng payload xung đột bị từ chối rõ ràng.
5. Dữ liệu idempotency có retention đủ cho cửa sổ retry đã cam kết.
6. Side effects downstream cũng phải idempotent hoặc được kiểm soát.
7. Khi outcome không rõ, consumer truy vấn trạng thái theo operation_id thay vì giả định thất bại.

### 13.2. Pseudocode idempotent create

~~~python
# Pseudocode, bỏ qua cú pháp cụ thể của ORM và error handling.
def request_export(principal, report, format, idempotency_key):
    authorize(principal, "report.export", report)

    normalized = canonical_request(
        tenant_id=principal.tenant_id,
        report_id=report.id,
        format=format,
    )
    fingerprint = secure_request_fingerprint(normalized)

    with database.transaction() as tx:
        existing = tx.find_idempotency_record(
            caller_id=principal.id,
            tenant_id=principal.tenant_id,
            key=idempotency_key,
            lock=True,
        )
        if existing is not None:
            if existing.fingerprint != fingerprint:
                raise IdempotencyConflict()
            return existing.operation_response

        operation_id = new_operation_id()
        job_id = tx.create_export_job(
            operation_id=operation_id,
            initiator_id=principal.id,
            tenant_id=principal.tenant_id,
            report_id=report.id,
            requested_format=format,
            status="queued",
        )
        tx.insert_outbox_event(
            event_id=new_event_id(),
            operation_id=operation_id,
            job_id=job_id,
            type="report.export.requested",
        )
        response = {"operation_id": operation_id, "status": "queued"}
        tx.insert_idempotency_record(
            caller_id=principal.id,
            tenant_id=principal.tenant_id,
            key=idempotency_key,
            fingerprint=fingerprint,
            operation_response=response,
        )
        return response
~~~

Phần production cần unique constraints, transaction isolation phù hợp, giới hạn key, kiểm soát race khi hai request cùng lúc và chính sách retention rõ. **Idempotency của API không tự bảo đảm worker hay storage không tạo side effect lặp.**

### 13.3. Cửa sổ retry

| Yếu tố | Contract phải xác định |
|---|---|
| Deadline | Tổng thời gian caller sẵn sàng chờ, không chỉ timeout một hop. |
| Retryable errors | Những lỗi tạm thời nào có thể retry an toàn. |
| Non-retryable errors | 400/schema, 403/policy, conflict không giải quyết bằng retry mù. |
| Backoff | Exponential backoff với jitter và retry budget. |
| Idempotency scope | Key ràng buộc với caller, tenant, operation, payload. |
| Unknown outcome | API status lookup, reconciliation, không suy diễn. |
| Cancellation | Hủy request có hủy tác vụ đã commit không, và tới bước nào? |

Retry ồ ạt từ nhiều lớp có thể tạo **retry storm** khiến dependency quá tải hơn. Nên có retry budget và định rõ lớp nào chịu trách nhiệm retry.

## 14. Transactional outbox và độ bền hợp đồng sự kiện

Nếu API cập nhật database rồi gửi message trực tiếp, có thể xảy ra:

- DB commit thành công, publish thất bại → không có job/event.
- Publish thành công, DB rollback → worker xử lý job không tồn tại.
- Publish timeout → không biết event đã được nhận hay chưa.

Với nghiệp vụ cần bảo đảm việc phát sự kiện từ một transaction, **transactional outbox** là một cách giảm dual-write problem.

~~~mermaid
sequenceDiagram
    participant A as Report API
    participant D as Business DB
    participant R as Outbox relay
    participant Q as Message broker
    participant W as Export worker
    A->>D: BEGIN
    A->>D: INSERT export_job
    A->>D: INSERT outbox event
    A->>D: COMMIT
    A-->>A: accepted only after commit
    R->>D: Read committed outbox
    R->>Q: Publish event
    Q-->>R: Broker acknowledgement
    R->>D: Mark delivered
    Q->>W: Deliver event (possibly again)
    W->>W: Dedup and check job state
~~~

### 14.1. Hợp đồng thực sự bảo đảm gì?

Nếu job và outbox nằm trong **cùng database transaction**, cả hai cùng commit hoặc cùng rollback trong ranh giới đó. Relay có thể retry publish để đạt at-least-once. Nếu relay publish thành công nhưng lỗi trước khi đánh dấu delivered, event có thể xuất hiện hai lần.

Do đó:

- Event ID duy nhất hỗ trợ dedup.
- Consumer xử lý idempotent theo job/operation.
- Backlog, age và delivery failures phải được giám sát.
- Không tuyên bố **exactly-once end-to-end** chỉ nhờ outbox.
- Kiểm soát privacy/security của payload và dead-letter queue.
- Định nghĩa khi nào API được trả “accepted” và cách kiểm tra trạng thái.

## 15. Saga và bù trừ: giới hạn của contract phân tán

Một nghiệp vụ nhiều service có thể không thực hiện trong cùng một transaction ACID. Ví dụ đăng ký khóa học có bước giữ chỗ, tạo hóa đơn và gửi thông báo. Có thể cần **saga** với các bước xử lý và bù trừ.

Bù trừ không luôn là “undo hoàn toàn”. Nếu email đã gửi, không thể thu hồi email khỏi hộp thư người nhận. Nếu dữ liệu đã được tải xuống, thu hồi URL không thu hồi bản sao.

### 15.1. Contract bù trừ

| Bước | Tác động | Có thể bù trừ? | Giới hạn |
|---|---|---|---|
| Tạo reservation | Giữ một chỗ trong khóa học. | Có thể release reservation. | Cần chống release nhầm reservation khác. |
| Tạo invoice | Lập hóa đơn/chứng từ. | Có quy trình điều chỉnh/hủy theo chính sách. | Không đồng nghĩa xóa mọi dấu vết. |
| Gửi email | Thông báo tới người dùng. | Có thể gửi email đính chính. | Không thu hồi được email đã nhận. |
| Xuất báo cáo | Tạo file. | Có thể xóa file do hệ thống quản lý. | Không xóa được bản sao đã tải về. |
| Cấp quyền truy cập | Cho phép truy cập tài nguyên. | Có thể thu hồi quyền mới. | Truy cập trước đó có thể đã xảy ra. |

Contract nên nêu trạng thái trung gian, chủ sở hữu reconciliation và giới hạn của bù trừ, không che giấu hậu quả bằng một trạng thái rollback chung chung.

## 16. Error contract và fail secure

Khi service B lỗi, service A phải biết **điều gì chưa được xác minh** và **có thể làm gì tiếp**.

### 16.1. Phân loại lỗi có ngữ nghĩa

| Nhóm lỗi | Ví dụ | Consumer nên làm |
|---|---|---|
| Authentication failed | Token không hợp lệ, workload identity sai. | Không cấp quyền; xử lý xác thực lại theo chính sách. |
| Authorization denied | Principal không được phép trên resource. | Không retry chỉ để đổi kết quả; hiển thị hướng xử lý hợp lệ. |
| Validation failed | Field, enum hoặc giới hạn sai. | Sửa request, không gửi lặp nguyên dạng vô hạn. |
| Conflict/stale version | State đã thay đổi, version cũ. | Tải state mới, xác minh lại ý định. |
| Rate limited | Vượt quota. | Backoff theo contract, không nhân lưu lượng. |
| Dependency unavailable | Policy/KMS/DB tạm lỗi. | Hoãn/từ chối theo rủi ro; không fail open trái chính sách. |
| Unknown outcome | Timeout sau khi có thể đã commit. | Tra operation status, retry idempotent hoặc reconcile. |
| Internal failure | Lỗi bất ngờ. | Không tiết lộ secret/stack trace cho caller; ghi log có kiểm soát. |

### 16.2. Contract fail secure

**Fail secure** đòi hỏi trạng thái lỗi không làm người chưa có quyền thành có quyền. Ví dụ policy service lỗi không cho phép export nhạy cảm.

Tuy nhiên, không phải mọi chức năng đều phải ngừng khi một dependency không quan trọng lỗi. Gửi email thông báo thất bại có thể tách khỏi quyền đã được cấp và giao dịch đã commit, với trạng thái “chờ gửi” và retry. Đó là **graceful degradation có phân loại**.

### 16.3. Tránh lộ thông tin qua lỗi

- Không trả stack trace, nội bộ IP, key name, SQL query chứa tham số nhạy cảm.
- Không tiết lộ resource tenant khác có tồn tại hay không trái chính sách.
- Dùng error code ổn định cho consumer và thông điệp công khai an toàn cho user.
- Correlation ID hỗ trợ điều tra, nhưng không phải token xác thực.
- Một số lỗi 403/404 có thể được xử lý thống nhất để giảm resource enumeration nếu threat model yêu cầu.
- Khi lỗi xảy ra sau một phần side effect, trả trạng thái trung thực và cách kiểm tra tiếp, không khẳng định toàn bộ rollback.

## 17. Versioning và tương thích contract

Các service triển khai độc lập khiến schema và ngữ nghĩa có thể khác phiên bản trong một thời gian. Thay đổi API phải được review cả **security semantics**, không chỉ JSON syntax.

### 17.1. Các kiểu thay đổi

| Thay đổi | Tính tương thích | Rủi ro |
|---|---|---|
| Thêm field không bắt buộc, không ảnh hưởng quyền | Có thể tương thích nếu consumer bỏ qua an toàn. | Consumer mới/ cũ hiểu khác default. |
| Đổi tên hoặc kiểu field bắt buộc | Thường breaking. | Request/event bị reject hoặc parse sai. |
| Thêm enum value | Có thể breaking với consumer exhaustive. | Unknown status bị coi thành success/allow. |
| Đổi nghĩa của success | Breaking về ngữ nghĩa dù response schema giữ nguyên. | Consumer tin job đã completed trong khi chỉ queued. |
| Thêm quyền export mặc định | Breaking về bảo mật. | Mở rộng quyền ngoài ý định. |
| Thay issuer/audience yêu cầu | Breaking về trust contract. | Token bị chấp nhận sai hoặc service downtime. |
| Đổi thời hạn capability hoặc retry behavior | Có thể ảnh hưởng tính đúng đắn và replay. | Job stale được thực thi hoặc bị hủy ngoài ý muốn. |
| Đổi partition key của message | Có thể phá ordering. | Event cũ/mới được xử lý sai thứ tự. |

### 17.2. Quy tắc khi gặp giá trị không biết

- Unknown action hoặc scope → **deny**, không auto-allow.
- Unknown status → không coi là completed.
- Unknown enum về kết quả bảo mật → lỗi có kiểm soát hoặc quarantine.
- Missing tenant/actor/resource trong thao tác nhạy cảm → reject.
- Unsupported schema major version → không xử lý mù.
- Field mới có thể bị ignore khi contract ghi rõ nó không thay đổi quyền và không chứa dữ liệu cấm.

Tương thích ngược không đồng nghĩa “cho phép tất cả để không làm vỡ caller”.

### 17.3. Expand–migrate–contract

Một chiến lược triển khai an toàn:

1. **Expand:** provider chấp nhận phiên bản cũ và mới theo quy tắc rõ; consumer được cập nhật để xử lý schema mới.
2. **Migrate:** chuyển producer/consumer theo thứ tự đã kiểm tra; theo dõi tỷ lệ version và lỗi.
3. **Contract:** chỉ loại bỏ phiên bản cũ sau khi không còn consumer phụ thuộc, đã có cửa sổ thông báo và phương án rollback.

Các thay đổi về permission, identity hoặc data classification có thể cần rollout riêng, kiểm soát nghiêm ngặt hơn việc thêm field thông thường.

## 18. Consumer-driven contract testing và negative tests

Contract test không chỉ xác nhận provider trả JSON hợp schema. Nó phải xác nhận **điều kiện và kết quả bảo mật**, bao gồm hành vi với dữ liệu bị giả, thông tin thiếu, trạng thái cũ và lỗi dependency.

### 18.1. Ma trận kiểm thử

| Kịch bản | Input/tình huống | Kỳ vọng |
|---|---|---|
| API request hợp schema nhưng thiếu quyền | Principal không có report.export. | 403 hoặc phản hồi tương đương theo contract; không tạo job. |
| Resource tenant khác | U42/T9 gửi report R12/T12. | Không lộ dữ liệu, không tạo job/export. |
| Gateway header giả | Client tự đặt actor=admin. | Backend không tin identity tự khai. |
| mTLS caller không có action quyền | Workload có certificate hợp lệ nhưng scope sai. | Authorization từ chối. |
| Token sai audience/issuer | Token hợp lệ cho service khác. | Không chấp nhận token. |
| Duplicate request | Cùng idempotency key/payload. | Trả cùng operation theo policy, không nhân đôi side effect. |
| Same key, different payload | Key K1 với report khác. | Conflict, không dùng lại operation sai. |
| Queue duplicate delivery | Event được gửi hai lần. | Worker thực hiện tác động idempotent. |
| Unknown schema version | Event lớn hơn version consumer hỗ trợ. | Reject/quarantine đúng quy trình; không fail open. |
| Unknown security enum | decision=maybe. | Không được hiểu là allow. |
| Policy timeout | Service quyền không phản hồi. | Deny/hoãn thao tác nhạy cảm; alert, không auto-allow. |
| Worker chạy sau revoke | Quyền user bị thu hồi sau enqueue. | Hành vi theo chính sách reauthorize/capability đã định. |
| Event out of order | completed đến trước queued trong hệ downstream. | State không bị hạ cấp sai. |
| Poison message | Payload lớn, field bất hợp lệ, chuỗi điều khiển. | Validation, giới hạn tài nguyên, quarantine không lộ dữ liệu. |
| Storage permission quá rộng | Worker cố ghi sang tenant khác. | IAM/policy chặn. |
| Timeout sau commit | Caller không nhận response. | Truy vấn operation/retry idempotent; không tạo job mới. |
| Audit pipeline outage | Không thể phát sự kiện cần lưu bền. | Backpressure/hoãn/theo chính sách, không mất âm thầm. |
| Phiên bản producer cũ | Legacy consumer đang chạy. | Tương thích trong cửa sổ được cam kết, không đổi quyền. |

### 18.2. Điều kiện cần cho test tin cậy

- Dùng dữ liệu giả, nhiều tenant và principal khác quyền.
- Khởi tạo môi trường test với roles và policy giống các ranh giới thực.
- Kiểm tra trạng thái DB/object storage sau test, không chỉ HTTP code.
- Kiểm tra quyền thực của service accounts.
- Tạo tình huống mạng bất ổn, clock drift, queue duplicate và dependency timeout.
- Đối chiếu security events và failure metrics với tác động nghiệp vụ.

Một test chỉ kiểm tra “consumer deserialize thành công” chưa đủ xác nhận một contract bảo mật.

## 19. Observability và audit của service contract

Nếu một contract bị vi phạm trong production, đội vận hành cần phân biệt lỗi schema, lỗi quyền, lỗi network và sai lệch nghiệp vụ.

| Tín hiệu | Câu hỏi |
|---|---|
| contract_validation_failures_total | Producer nào gửi event/request sai schema? |
| authentication_failures_total | Service identity/token nào không được xác minh? |
| authorization_denied_total | Action/resource nào thường bị từ chối? |
| cross_tenant_mismatch_total | Có dấu hiệu dữ liệu hoặc job sai tenant? |
| unsupported_contract_version_total | Có consumer/producer lệch phiên bản? |
| idempotency_conflicts_total | Có key bị dùng lại với payload khác? |
| duplicate_delivery_total | Queue có deliver lại nhiều không? |
| outbox_delivery_lag | Thời gian từ commit tới publish? |
| job_unknown_outcomes_total | Bao nhiêu job ở trạng thái không chắc chắn? |
| unauthorized_artifact_deploy_total | Có triển khai không đúng phiên bản contract/policy? |

### 19.1. Correlation và trace context

Request ID, trace ID, operation ID và event ID giúp liên kết các bước nhưng **không xác thực người dùng**. Client có thể điều khiển một số tracing headers. Cần giới hạn độ dài, nội dung và nguồn; không lấy user_role hoặc tenant từ baggage chưa được xác minh.

Một chuỗi tối thiểu:

~~~text
request_id: req-81
operation_id: op-817
job_id: job-308
event_id: evt-4c23
trace_id: trace-a9...
initiator: U42 (verified)
executor: export-worker.production (verified workload)
~~~

Không biến actor_id hoặc resource_id thành metric labels có cardinality quá lớn. Thông tin nhạy cảm được lưu ở event/audit có phân quyền phù hợp.

### 19.2. Audit khác debug log

Audit của hành động thay quyền hoặc xuất dữ liệu cần ghi đúng sự kiện đã xảy ra, nguồn đáng tin, actor, resource, outcome và thời điểm. Debug logs có thể bị lấy mẫu, đổi format hoặc xóa sớm. Một audit event được phát tại commit có ý nghĩa khác với log “user clicked Export”.

## 20. Data contract và bảo vệ thông tin nhạy cảm

Service contract cũng là hợp đồng **giới hạn dữ liệu**: chỉ chia sẻ những trường bên nhận cần thực hiện nhiệm vụ.

### 20.1. Phân loại theo mục đích

| Service | Dữ liệu thường cần | Không nên mặc định nhận |
|---|---|---|
| Policy service | Principal claims, action, resource attributes đã xác minh. | Raw report content, mật khẩu, access token không liên quan. |
| Export worker | Job ID, resource reference, tenant, scoped authorization. | Tất cả user credentials hoặc toàn bộ DB không phân quyền. |
| Notification service | Recipient đã được xác minh, template và operation status. | Raw report, full audit history, key material. |
| Analytics | Event và fields phục vụ báo cáo đã phê duyệt. | PII không cần, secret, raw request payload. |
| Audit store | Security event có actor/action/outcome phù hợp. | Debug dump chứa token hay dữ liệu báo cáo nguyên văn. |

### 20.2. Rò dữ liệu qua lỗi và dead-letter queue

Một message bị reject thường được lưu vào dead-letter queue để điều tra. Nếu payload chứa thông tin nhạy cảm, DLQ cũng là một nơi phải phân quyền, mã hóa, giới hạn retention và kiểm soát truy vấn. Không chuyển nguyên request có token vào kênh chat hoặc log rộng chỉ để debug.

### 20.3. Contract khi dùng dịch vụ bên thứ ba

Nếu Notification service gửi qua provider bên ngoài, hãy định nghĩa:

- Dữ liệu nào được gửi, nơi xử lý và retention.
- Cách xác thực API và bảo vệ credentials.
- Giới hạn quyền trên từng template/sender.
- Điều kiện retry và duplicate email.
- Webhook callback xác minh chữ ký/nguồn, chống replay, đối chiếu trạng thái.
- Quy trình thay đổi nhà cung cấp hoặc thu hồi quyền tích hợp.

Một provider có chữ ký webhook hợp lệ chưa tự có quyền ra lệnh thay đổi tenant policy của hệ thống nội bộ.

## 21. Hợp đồng bảo mật của service discovery và network

Service-to-service qua hostname, DNS, load balancer hoặc service mesh có thể tạo ảo tưởng rằng “chỉ nội bộ nên có thể tin”.

Các nguyên tắc:

- Địa chỉ IP hoặc hostname tìm thấy qua DNS không tự xác nhận workload.
- mTLS/service identity và authorization phải phù hợp trust model.
- Network policy giảm attack surface nhưng không thay resource authorization.
- Caller nên được giới hạn tới endpoint/tài nguyên cần thiết; tránh tùy ý gọi Internet từ worker.
- Endpoint/config version cần được quản trị, chống chuyển hướng sang service giả.
- Việc thêm service mới vào mesh không mặc nhiên cho nó quyền đọc mọi topic và database.
- Nếu DNS/service discovery lỗi, không chuyển sang endpoint không được xác thực vì “fallback”.

### 21.1. SSRF và service contract

Một API nhận URL do client gửi rồi worker fetch nội dung có thể dẫn tới SSRF nếu worker có network quyền rộng. Contract cần giới hạn domain/scheme/redirect, phân tách egress, chặn địa chỉ nội bộ/metadata service theo threat model và xác thực content nguồn nếu cần. Không coi việc URL thuộc request đã được phép là bằng chứng endpoint đích an toàn.

## 22. Configuration và deployment cũng là contract

Schema ổn định không có nghĩa hệ thống luôn an toàn sau rollout. Một thay đổi IAM, trust anchor, config hoặc feature flag có thể thay semantics giữa service.

### 22.1. Contract về cấu hình

- Danh sách issuer/audience được chấp nhận.
- Chính sách workload identity và service roles.
- Policy version và cách kiểm tra quyết định cũ.
- Topic producer/consumer allowlist.
- KMS key scope và rotation.
- Resource path/bucket namespace theo tenant.
- Rate limits, deadlines, retry budgets.
- Feature flags ảnh hưởng quyền truy cập.
- Audit retention và đường lưu bền cần thiết.

Mọi thay đổi có tác động bảo mật cần review, triển khai có kiểm soát, khả năng quan sát và kế hoạch rollback.

### 22.2. CI/CD checks

Một pipeline tốt có thể thực hiện:

1. Validate OpenAPI/AsyncAPI/Protobuf/JSON Schema.
2. Contract test với consumer đang được hỗ trợ.
3. Negative security tests cho quyền và tenant.
4. Kiểm tra backward compatibility của schema và ngữ nghĩa đã mã hóa trong test.
5. Kiểm tra dependency, artifact provenance/integrity và cấu hình.
6. Deploy canary hoặc rollout từng phần có giám sát.
7. Chặn rollout nếu vi phạm bất biến bảo mật hoặc tạo quyền mở rộng ngoài phê duyệt.

Artifact được ký hoặc test passing không tự chứng minh code không có lỗ hổng. Chúng là các lớp bằng chứng và kiểm soát cho chuỗi phát hành.

## 23. Hợp đồng giữa team: trách nhiệm và thay đổi

Nếu provider đổi field permission nhưng consumer không cập nhật, lỗi thuộc **khoảng trống phối hợp**, không đơn thuần là lỗi parser.

Mỗi contract nên có:

- **Owner provider:** duy trì API/event, schema, semantics và tính đúng đắn.
- **Consumer owners:** khai báo nhu cầu, phiên bản đang dùng và contract tests.
- **Security owner:** review trust assumptions, quyền, ranh giới và failure behavior.
- **Data owner:** quyết định phân loại dữ liệu, phạm vi tenant và retention.
- **Platform owner:** network, identity, secrets, queue, runtime và deployment policy.
- **Incident owner/runbook:** xử lý vi phạm contract, dữ liệu bị lỗi và khi cần revoke.
- **Change policy:** thông báo breaking change, cửa sổ tương thích, deprecation, rollback.

Một hợp đồng được viết nhưng không có người sở hữu hoặc không được kiểm thử trong pipeline sớm trở thành tài liệu lỗi thời.

### 23.1. Điều gì cần ghi vào ADR?

~~~text
Decision: Secure contract for report export workflow

Business goal:
  Allow authorized users to export reports asynchronously.

Security invariants:
  - No cross-tenant report export
  - No export without required authorization
  - No raw user credential forwarded into queue
  - No duplicate side effect for one operation
  - No success claim before actual completion

Trusted inputs:
  - Verified user/session from identity boundary
  - Resource/tenant state from domain database
  - Workload identities from approved PKI/IAM

Service boundaries:
  API -> Policy -> DB/Outbox -> Queue -> Worker -> Storage

Delegation:
  Scoped operation, action, tenant, report, expiration;
  reauthorization at execution when policy requires.

Delivery semantics:
  At-least-once, dedup by event_id and operation_id.

Error behavior:
  Policy unavailable => deny/defer
  Unknown commit => query operation, retry idempotently
  Invalid event version => quarantine
  Storage failure => job.failed, no completed event

Data protection:
  Minimal event fields, no token/report body in logs or DLQ.

Compatibility:
  Explicit schema version and rollout policy.

Tests:
  Spoofed identity, cross-tenant, duplicate delivery,
  token expiry, revoked role, timeout-after-commit, old consumer.

Owners:
  Reporting, Security, Platform, Data governance.
~~~

ADR là biên bản quyết định kỹ thuật; contract cụ thể vẫn cần bản mô tả API/event, test và cấu hình vận hành.

## 24. Case study: job xuất báo cáo sai tenant

**Bối cảnh:** Hệ thống SaaS đa tenant có Report API, Export Worker, queue và object storage. Một nhà phát triển thêm trường tenant_id vào message để worker biết nơi ghi file, nhưng không quy định nguồn tin cậy của trường.

### 24.1. Thiết kế chưa an toàn

~~~text
Client -> Report API:
  { "report_id": "R7", "tenant_id": "T12" }

Report API -> Queue:
  { "report_id": "R7", "tenant_id": "T12",
    "actor_id": "U42", "authorized": true }

Worker:
  trust authorized == true
  read report R7
  write to storage path tenant/T12/
~~~

Kẻ tấn công hoặc service bị xâm nhập có thể gửi/đổi tenant_id hoặc authorized. Worker có quyền đọc toàn bộ dữ liệu; một field boolean trở thành đường vượt chính sách.

### 24.2. Hợp đồng cải thiện

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Report API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant S as Storage
    C->>A: Request export R7
    A->>A: Verify user and tenant
    A->>D: Load R7 within verified tenant
    D-->>A: Resource state
    A->>P: Authorize user+action+R7
    P-->>A: Allow or Deny
    alt Allowed
        A->>D: Commit job + outbox (same transaction)
        A-->>C: 202 accepted + operation_id
        D->>Q: Relay committed event
        Q->>W: Deliver job (may retry)
        W->>D: Load committed job and check state
        W->>P: Reauthorize / validate scoped capability
        P-->>W: Decision
        W->>S: Write only authorized tenant object
        W->>D: Commit job outcome
    else Denied
        A-->>C: Denied, no job
    end
~~~

### 24.3. Các bất biến cần chứng minh

1. Client không quyết định tenant bằng field chưa được kiểm tra.
2. API chỉ tạo job cho resource thật mà principal có quyền.
3. Worker xác minh scope và nguồn của job, không tin authorized=true tự khai.
4. Storage credentials không cho worker ghi/đọc ngoài phạm vi cần thiết hoặc có kiểm soát bổ sung tương đương.
5. Message trùng không tạo file, tải dữ liệu hay notification ngoài ý định.
6. Quyền thay đổi trong thời gian chờ được xử lý theo policy rõ.
7. File.created khác downloaded; contract thông báo phản ánh tác động thực.
8. Mọi lỗi critical phát sự kiện và không rò dữ liệu vào log hoặc DLQ.

### 24.4. Kịch bản kiểm chứng

- Đổi tenant_id từ T9 sang T12 trong request hoặc message.
- Gửi lại event với operation_id đã hoàn tất.
- Thu hồi quyền user trước khi worker chạy.
- Cắt policy service rồi thử export.
- Timeout ở API sau khi transaction đã commit, sau đó retry.
- Gây lỗi storage khi file đang được tạo.
- Chạy consumer với event schema version không hỗ trợ.
- Gửi payload có signed URL, token và chuỗi gây log injection.

Kết quả cần được đối chiếu trên API, database, storage, event và audit, không chỉ từ response.

## 25. Anti-patterns thường gặp

**“Nội bộ nên không cần auth.”** Network topology không tự chứng minh danh tính hoặc quyền. Một service bị chiếm quyền có thể gọi các endpoint khác.

**“OpenAPI đã đủ contract.”** OpenAPI thường không nói hết nguồn đáng tin của actor/tenant, thời điểm quyền có hiệu lực hoặc semantics khi retry.

**“Token được ký nghĩa là mọi quyền hợp lệ.”** Xác thực token và authorization theo resource là hai quyết định khác nhau.

**“Queue đã validate rồi thì worker khỏi kiểm tra.”** Queue có thể bảo vệ vận chuyển, nhưng không tự khẳng định trạng thái policy/tenant hiện tại.

**“Timeout nghĩa là failed.”** Commit có thể đã xảy ra; retry mù tạo side effect trùng.

**“Outbox cho exactly-once.”** Outbox hỗ trợ atomicity ở database và phát sự kiện bền, nhưng publish/consume có thể lặp.

**“Event schema thêm field là tương thích.”** Trường mới về quyền hoặc trạng thái có thể làm consumer cũ hiểu sai.

**“Unknown enum sẽ default allow.”** Giá trị không biết liên quan quyền phải bị từ chối/xử lý có kiểm soát.

**“Success từ policy là business success.”** Policy allow không chứng minh database commit hay file đã xuất.

**“Log mọi payload giúp điều tra.”** Có thể làm lộ token, dữ liệu khách hàng, signed URLs và tạo bề mặt tấn công mới.

**“Retries ở mọi hop tăng độ tin cậy.”** Retry chồng lặp có thể tạo bão request; cần giới hạn và idempotency.

**“Giữ credential user trong queue tiện hơn.”** Tạo nguy cơ lộ token, sai audience và thời hạn không phù hợp.

**“Client gửi correlation ID tức là actor đã xác minh.”** Correlation phục vụ truy vết, không cấp quyền.

## 26. Checklist review contract bảo mật

- [ ] Xác định tài sản, hành động nhạy cảm và bất biến bảo mật toàn chuỗi.
- [ ] Liệt kê mọi service, producer, consumer và ranh giới tin cậy.
- [ ] Ghi rõ owner của API/event, policy, dữ liệu và sự cố.
- [ ] Phân biệt caller workload, initiator, executor và delegation.
- [ ] Xác thực workload và người dùng bằng nguồn phù hợp; không tin header/body tự khai.
- [ ] Kiểm tra authorization theo action/resource/tenant, kể cả đường batch/queue/worker.
- [ ] Hợp đồng định nghĩa rõ precondition, postcondition và trường không được suy luận.
- [ ] Request/response có schema, version, giới hạn input và mô tả ngữ nghĩa.
- [ ] Unknown security values và missing mandatory fields không chuyển thành allow.
- [ ] Định nghĩa khi nào request được accepted, queued, committed, completed, failed.
- [ ] Timeout/unknown outcome có idempotency và status lookup/reconciliation.
- [ ] Retry budget, deadline và backoff được thiết kế tránh retry storm.
- [ ] Message có nguồn đáng tin, event ID, operation ID, schema version và replay policy.
- [ ] Có xử lý duplicate/out-of-order event và kiểm tra trạng thái trước side effect.
- [ ] Quy định quyền còn hiệu lực khi worker xử lý job trễ.
- [ ] Tenant isolation được kiểm tra ở cả application và data/storage boundary phù hợp.
- [ ] Outbox/transaction bảo vệ dual-write khi nghiệp vụ yêu cầu.
- [ ] Không tuyên bố exactly-once khi chưa có bảo đảm end-to-end thực sự.
- [ ] Failure policy của IdP, KMS, policy engine, queue, DB, storage được ghi rõ.
- [ ] Có data minimization, retention và quyền xem trên logs, traces, audit, DLQ.
- [ ] Contract versioning có compatibility tests, rollout, migration và rollback.
- [ ] CI/CD kiểm tra schema, consumer contract và negative security tests.
- [ ] Đã thử cross-tenant, spoofed identity, revoked rights, policy timeout và duplicate delivery.
- [ ] Có monitoring cho version mismatch, authz failure, retries, event lag và missing-source.
- [ ] Rủi ro còn lại, giới hạn bù trừ và quyết định kiến trúc đã được phê duyệt.

## 27. Bài tập áp dụng

**Bối cảnh:** Một nền tảng đào tạo có ba service: Enrollment API, Payment Service và Course Access Service. Người dùng đăng ký khóa học, thanh toán rồi được cấp quyền truy cập. Event thanh toán có thể gửi lại, thông báo provider có thể đến trễ; quyền truy cập có thể bị thu hồi nếu giao dịch hoàn tiền.

Hãy viết một contract giữa các service đáp ứng:

1. Bên nào sở hữu tính hợp lệ của thanh toán và nguồn nào xác nhận?
2. Enrollment API truyền danh tính người dùng hay chỉ operation_id/capability?
3. Course Access Service kiểm tra tenant, course, principal và payment status thế nào?
4. Event payment.completed phải có event_id, schema_version, operation_id và source verification ra sao?
5. Nếu provider gửi cùng webhook ba lần, hệ thống có cấp quyền ba lần không?
6. Nếu hoàn tiền xảy ra trước khi event payment.completed trễ được xử lý, làm sao không mở quyền trở lại?
7. Nếu Payment Service timeout sau khi đã ghi thanh toán, client retry thế nào?
8. Nếu policy engine lỗi, việc cấp quyền có được phép tiếp tục không?
9. Khi thay version của payment event, consumer cũ xử lý field mới ra sao?
10. Audit cần ghi những sự kiện gì để điều tra một quyền truy cập bị cấp sai?

### 27.1. Gợi ý lời giải

- Chỉ Payment Service được phép xác nhận trạng thái thanh toán qua dữ liệu đã xác minh; webhook provider phải xác thực nguồn và chống replay.
- Enrollment/Course Access không tin trường paid=true do client gửi.
- Dùng operation_id và event_id để dedup; state machine có version/sequence thích hợp để không cho event trễ đảo ngược trạng thái hoàn tiền.
- Cấp quyền chỉ sau khi kiểm tra principal/course/tenant và trạng thái nghiệp vụ hợp lệ theo policy.
- Nếu quyền chưa thể xác minh, hoãn hoặc từ chối thao tác nhạy cảm, không fail open.
- Cần contract riêng về hoàn tiền, thu hồi quyền, tình huống tranh chấp và tác dụng không thể hoàn tác (người dùng đã xem/tải tài liệu).
- Có negative contract tests cho duplicate, out-of-order, cross-tenant, unauthorized producer và timeout-after-commit.

## 28. Kết luận

**Contract giữa service** trong secure distributed composition không chỉ là định nghĩa endpoint hay schema JSON. Nó là tập bất biến, giả định và cam kết bảo mật xác định **ai được tin, dựa trên bằng chứng nào, quyền áp dụng ở phạm vi nào, dữ liệu mang ngữ nghĩa gì, kết quả được công nhận khi nào và các lỗi phân tán phải được xử lý ra sao**.

Khi mỗi service đều thực thi hợp đồng, hệ thống có thể giữ các nguyên tắc **least privilege, secure defaults, complete mediation, defense in depth và fail secure** trên toàn chuỗi. Khi contract mơ hồ, những thành phần riêng lẻ tưởng như an toàn có thể kết hợp thành lỗ hổng lớn: sai tenant, sai quyền, double processing, sự kiện đến trễ hoặc thành công giả.

Trong buổi review kiến trúc, hãy chọn một thao tác nhạy cảm và hỏi: **“Nếu mọi message đều có thể đến trễ hoặc lặp, một service có thể bị chiếm quyền và chính sách có thể đổi giữa hai bước, hệ thống còn giữ được bất biến bảo mật nào, bằng cơ chế nào và kiểm thử ra sao?”** Một contract tốt trả lời được câu hỏi này trước khi triển khai.
