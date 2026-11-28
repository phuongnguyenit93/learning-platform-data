# Batch authorization: kiểm soát quyền cho thao tác trên nhiều đối tượng

**Batch authorization** là việc xác định một actor có được phép thực hiện một hành động trên một tập hợp nhiều đối tượng trong cùng request hoặc job hay không. Batch operation xuất hiện trong API hàng loạt, công cụ quản trị, import/export, xử lý giao dịch, cập nhật trạng thái, xóa dữ liệu, đồng bộ và tác vụ nền. Một request có thể chứa hàng chục hoặc hàng nghìn ID; một thao tác tưởng như đơn giản có thể chạm đến nhiều tenant, nhiều chủ sở hữu hoặc nhiều mức độ nhạy cảm.

Rủi ro chính là hệ thống chỉ kiểm tra quyền ở cấp endpoint hoặc batch mà không kiểm tra từng resource. Ví dụ, nhân viên có quyền cập nhật các ticket được phân công gửi danh sách ticket ID, trong đó có ticket của nhóm khác. Nếu backend chỉ xác minh role Support Agent rồi cập nhật toàn bộ danh sách, quyền hợp lệ trên một số ticket đã vô tình mở rộng sang những ticket còn lại. Tương tự, API export có thể kiểm tra người gọi có quyền export nhưng không xác minh từng bản ghi thuộc tenant nào.

Trong quản lý access-control attack surface, batch authorization cần bảo đảm mỗi đối tượng và mỗi hành động đều nằm trong phạm vi được cấp, kết quả không làm lộ sự tồn tại của tài nguyên ngoài quyền, và việc thực thi có semantics rõ ràng khi một phần tử bị từ chối. Cần thiết kế authorization cùng với tenant isolation, transaction, concurrency, idempotency, pagination, background worker, audit và giới hạn tài nguyên. Mục tiêu là để thao tác hàng loạt có hiệu năng tốt nhưng không biến một request thành đường vượt quyền trên diện rộng.

## Batch authorization nằm ở đâu trong kiến trúc?

Batch request thường đi qua API gateway, service authorization, truy vấn dữ liệu, worker và hệ thống lưu trữ. Quyền có thể được kiểm tra ở nhiều lớp, nhưng backend chịu trách nhiệm cuối cùng trước khi đọc hoặc thay đổi từng resource.

~~~mermaid
flowchart TD
    ACTOR[Authenticated actor] --> API[Batch API request]
    API --> LIMIT[Validate count, shape and size]
    LIMIT --> CONTEXT[Resolve actor, tenant and purpose]
    CONTEXT --> POLICY[Batch policy decision]
    POLICY --> ITEMS[Resolve each requested resource]
    ITEMS --> CHECK[Authorize each resource and action]
    CHECK --> MODE{Execution semantics}
    MODE -->|All or nothing| ATOMIC[Validate all, then commit transaction]
    MODE -->|Partial success| PARTIAL[Process only authorized items]
    ATOMIC --> EFFECT[Database / downstream effects]
    PARTIAL --> EFFECT
    EFFECT --> AUDIT[Audit per item and batch]
    EFFECT --> RESULT[Bounded result response]
    CHECK --> DENY[Reject or mark denied safely]
    DENY --> AUDIT
~~~

Sơ đồ là mô hình khái quát. Một số hệ thống dùng policy engine tập trung, một số kiểm tra quyền ngay trong truy vấn database hoặc service domain. Dù triển khai ở đâu, quyết định cuối cùng phải dựa trên actor đã xác thực, action cụ thể và resource thực tế ở thời điểm thực thi.

### Những lớp quyền cần phân biệt

- **Endpoint authorization:** actor có được gọi chức năng batch hay không.
- **Batch-level authorization:** actor có được thực hiện loại thao tác này trên phạm vi tổng thể hay không, ví dụ export dữ liệu của tenant được phân công.
- **Object-level authorization:** actor có quyền trên từng resource trong tập yêu cầu hay không.
- **Field-level authorization:** actor có được đọc hoặc sửa từng trường nhạy cảm hay không.
- **Tenant/ownership authorization:** resource có thuộc tenant, tổ chức, project hoặc chủ sở hữu mà actor được phép truy cập không.
- **Action authorization:** quyền read, update, delete, approve, refund, export hoặc impersonate có được tách riêng không.
- **Workflow/state authorization:** trạng thái hiện tại có cho phép hành động không, ví dụ chỉ approver mới được approve và người tạo không thể tự duyệt.

Một role ở cấp endpoint không thể thay thế object-level authorization. Quyền trên một resource cũng không mặc nhiên cấp quyền trên các resource khác cùng xuất hiện trong request.

## Vì sao batch operation làm tăng attack surface?

Batch operation nhân rộng tác động của một lỗi kiểm tra quyền. Nếu một request xử lý 500 resource và chỉ một phần tử vượt ranh giới tenant, hệ thống có thể làm lộ hoặc sửa dữ liệu ngoài phạm vi trên diện rộng.

Các đường tấn công thường gặp:

- **Broken object-level authorization (BOLA/IDOR):** actor thay ID trong danh sách để truy cập resource của người khác.
- **Cross-tenant batch:** request chứa resource thuộc nhiều tenant nhưng service chỉ kiểm tra tenant ở cấp request.
- **Authorization by count:** hệ thống kiểm tra số lượng hoặc role chung rồi tin toàn bộ phần tử.
- **Mixed permission set:** một số resource được phép, một số không; code xử lý tất cả như cùng mức quyền.
- **Mass assignment:** batch update cho phép client sửa field nội bộ như owner, tenant, role, approval state hoặc billing status.
- **Enumeration:** response khác nhau giúp attacker suy ra resource tồn tại nhưng không được phép xem.
- **Race/TOCTOU:** quyền hoặc ownership thay đổi sau khi kiểm tra nhưng trước khi cập nhật.
- **Partial side effects:** một phần thao tác đã thành công trước khi phát hiện phần tử không được phép.
- **Async authorization gap:** API kiểm tra lúc enqueue nhưng worker thực thi sau khi quyền đã bị thu hồi hoặc resource đã đổi owner.
- **Bulk export leakage:** actor được phép export một số bản ghi nhưng query không áp dụng filter cho từng row.
- **Abuse through retries:** retry batch gây lặp side effect hoặc bỏ qua trạng thái authorization mới.
- **Resource exhaustion:** danh sách rất lớn làm tăng tải policy engine, database hoặc worker.

Batch API thường có nhiều tham số như IDs, filters, tenant, action, fields, sort, cursor và options. Mọi tham số do client cung cấp đều cần được xác thực và không được dùng thay cho ngữ cảnh tin cậy từ session hoặc server.

## Xác thực actor và dựng authorization context

Authorization phải bắt đầu từ danh tính đã được xác thực. Không tin actor ID, role, tenant ID, owner ID hoặc permission list do client gửi trong body.

Context nên được dựng từ:

- Subject/employee/service identity đã xác minh.
- Organization, tenant hoặc project từ session/identity mapping tin cậy.
- Role và permission hiện tại từ nguồn có thẩm quyền.
- Resource assignment hoặc ownership đã được backend xác minh.
- Purpose, ticket/case hoặc approval reference khi hành động cần lý do.
- Environment và policy version áp dụng.
- Thời hạn, delegation và trạng thái thu hồi của grant.

Ví dụ, request có thể chứa tenant ID để chọn tenant trong giao diện, nhưng backend phải kiểm tra actor có quyền trong tenant đó. Nếu actor được phép làm việc ở nhiều tenant, phải xác minh quyền trên từng tenant/resource; không lấy tenant đầu tiên trong request rồi áp dụng cho cả batch.

### Phân biệt role với phạm vi resource

Role mô tả loại hành động actor có thể thực hiện trong một ngữ cảnh. Nó không nhất thiết mô tả đối tượng cụ thể. Một nhân viên có role billing specialist có thể được xem giao dịch trong tenant được phân công nhưng không được truy cập giao dịch của mọi khách hàng.

Một quyết định quyền nên xét tối thiểu:

| Thành phần | Câu hỏi |
|---|---|
| Actor | Ai đang yêu cầu? |
| Action | Muốn đọc, sửa, xóa, export hay approve? |
| Resource | Từng đối tượng cụ thể là gì? |
| Scope | Resource thuộc tenant/project/owner nào? |
| Context | Ticket, purpose, environment và trạng thái ra sao? |
| Policy | Quy tắc nào cho phép hoặc từ chối? |
| Time | Quyền còn hiệu lực ở thời điểm thực thi không? |

## Kiểm tra quyền trên từng resource

Nguyên tắc quan trọng nhất là không suy rộng quyền từ một phần tử sang toàn bộ batch. Mỗi resource phải được phân giải từ nguồn dữ liệu tin cậy và được kiểm tra trong ngữ cảnh actor/action.

### Trình tự xử lý an toàn

1. Xác thực actor và dựng context ở server.
2. Xác thực schema, action, field và giới hạn batch size.
3. Chuẩn hóa ID, loại bỏ định dạng không hợp lệ và phát hiện duplicate.
4. Tải resource theo phạm vi mà actor được phép truy vấn.
5. Kiểm tra quyền trên từng resource và từng action.
6. Áp dụng field-level authorization cho dữ liệu đọc/ghi.
7. Chọn semantics all-or-nothing hoặc partial success theo hợp đồng API.
8. Thực thi trong transaction hoặc workflow có idempotency phù hợp.
9. Ghi audit theo batch và từng resource.
10. Trả kết quả có giới hạn, không tiết lộ dữ liệu ngoài quyền.

Không nên lấy toàn bộ resource bằng truy vấn không giới hạn rồi chỉ lọc ở frontend. Nếu có thể, đưa tenant/ownership scope vào truy vấn database để giảm nguy cơ dữ liệu ngoài phạm vi đi vào bộ nhớ, log hoặc response.

### Ví dụ truy vấn có tenant scope

~~~sql
SELECT id, status, updated_at
FROM support_cases
WHERE tenant_id = :trusted_tenant_id
  AND id = ANY(:requested_ids);
~~~

Trong ví dụ, trusted_tenant_id phải đến từ authorization context đã được backend xác minh. Không lấy giá trị đó trực tiếp từ request body. Nếu batch có thể chứa nhiều tenant, phải phân nhóm theo tenant được xác minh hoặc dùng policy kiểm tra từng resource; không thay bằng một tenant do client tự khai báo.

Truy vấn có scope giúp giới hạn tập resource được tải. Backend vẫn cần xác minh action, assignment, state và field permission theo policy. Một resource thuộc tenant đúng vẫn có thể không được actor truy cập vì ticket assignment hoặc trạng thái nghiệp vụ.

## All-or-nothing và partial success

API batch phải công bố rõ điều gì xảy ra khi một hoặc nhiều phần tử không hợp lệ hoặc không được phép. Hai mô hình phổ biến có trade-off khác nhau.

### All-or-nothing

Toàn bộ batch chỉ được thực hiện khi mọi phần tử đều hợp lệ và được phép. Nếu một phần tử bị từ chối, không có side effect nào được commit.

Phù hợp khi:

- Các thao tác có quan hệ phụ thuộc hoặc cần tính nhất quán toàn bộ.
- Hành động có tác động tài chính, quyền truy cập hoặc workflow phê duyệt.
- Client cần biết toàn bộ tập được xử lý như một đơn vị.
- Có thể dùng transaction hoặc cơ chế prepare/commit phù hợp.

Yêu cầu:

- Validate toàn bộ phần tử trước khi commit.
- Không gửi side effect đến hệ thống ngoài trước khi biết batch được phép.
- Dùng transaction hoặc outbox/saga nếu có nhiều hệ thống.
- Trả lỗi chung hoặc kết quả an toàn, không tiết lộ resource ngoài quyền.
- Đảm bảo lỗi giữa chừng không để lại một phần thay đổi không thể nhận diện.

### Partial success

Mỗi phần tử được xử lý độc lập; phần được phép có thể thành công trong khi phần khác bị từ chối hoặc lỗi.

Phù hợp khi:

- Các phần tử độc lập và client cần tiếp tục xử lý phần hợp lệ.
- Batch là import/update có thể sửa lỗi theo từng dòng.
- Hệ thống có thể trả kết quả theo item mà không tiết lộ tài nguyên ngoài quyền.

Yêu cầu:

- Kiểm tra authorization riêng cho từng item.
- Trả trạng thái theo item hoặc nhóm kết quả với schema rõ.
- Không trả dữ liệu nhạy cảm của item bị từ chối.
- Có idempotency và retry semantics rõ.
- Ghi audit theo từng item.
- Giới hạn số item và tổng side effect.

### So sánh hai mô hình

| Tiêu chí | All-or-nothing | Partial success |
|---|---|---|
| Tính nhất quán | Toàn bộ hoặc không có thay đổi nếu transaction bao phủ đúng | Mỗi item có thể có kết quả riêng |
| Khả năng retry | Đơn giản hơn nếu idempotency theo batch | Cần idempotency theo item |
| Trải nghiệm client | Dễ hiểu khi batch là một đơn vị | Dễ phục hồi từng item |
| Độ phức tạp | Transaction và side effect nhiều hệ thống khó hơn | Result mapping và audit phức tạp hơn |
| Rủi ro rò rỉ | Lỗi tổng thể có thể tiết lộ item không được phép | Response item-by-item có thể hỗ trợ enumeration |
| Trường hợp dùng | Giao dịch liên kết, đổi quyền, phê duyệt | Import độc lập, cập nhật trạng thái không liên kết |

Không có lựa chọn mặc định đúng cho mọi batch. API contract phải nói rõ tính nguyên tử, retry, kết quả từng item và cách xử lý authorization failure. Không được để implementation ngầm chuyển từ all-or-nothing sang partial success khi có lỗi.

## Không để response trở thành kênh enumeration

Nếu attacker gửi ID ngẫu nhiên và nhận được các kết quả như "không tồn tại", "tồn tại nhưng không có quyền", "thuộc tenant khác", họ có thể suy ra tài nguyên nào tồn tại.

Các lựa chọn:

- Với API không cần phân biệt, trả cùng một phản hồi cho resource không tồn tại và resource ngoài phạm vi.
- Không đưa tên, owner, tenant, trạng thái hoặc metadata của resource bị từ chối vào response.
- Không trả số lượng resource ngoài quyền đã được tìm thấy.
- Giới hạn chi tiết lỗi theo caller và use case.
- Ghi lý do cụ thể vào audit nội bộ thay vì public response.
- Dùng rate limit, anomaly detection và giới hạn kích thước batch để giảm enumeration.

Không phải lúc nào cũng cần che mọi lỗi. Với một công cụ quản trị được kiểm soát, có thể cần kết quả chi tiết cho resource mà actor được phép quản lý. Policy cần cân bằng khả năng vận hành với nguy cơ lộ sự tồn tại của tài nguyên ngoài quyền.

## Tenant isolation và cross-tenant batch

Multi-tenant batch có rủi ro cao vì một request có thể chứa resource từ nhiều khách hàng. Tenant ID trong request không phải bằng chứng quyền. Backend phải xác định tenant của resource từ dữ liệu có thẩm quyền và kiểm tra actor có quyền trên tenant đó.

Nguyên tắc:

- Lấy tenant context từ identity/session hoặc mapping server-side đã xác minh.
- Nếu actor có quyền trên nhiều tenant, kiểm tra từng resource theo tenant tương ứng.
- Không trộn dữ liệu giữa tenant trong cùng response nếu policy không cho phép.
- Dùng tenant-scoped query và database constraint/RLS như lớp bảo vệ bổ sung.
- Không để cache key hoặc batch deduplication bỏ qua tenant dimension.
- Ràng buộc idempotency key với actor, tenant, action và payload digest.
- Kiểm tra tenant khi enqueue job và khi worker thực thi.
- Ghi audit theo tenant/resource nhưng tránh log dữ liệu nhạy cảm.

### Ví dụ lỗi cross-tenant

~~~json
{
  "tenant_id": "tenant-a",
  "case_ids": ["case-101", "case-202"]
}
~~~

Nếu case-101 thuộc tenant-a nhưng case-202 thuộc tenant-b, backend không được dựa vào tenant_id trong body để cập nhật cả hai. Nó cần truy vấn resource theo tenant context tin cậy và xác minh ownership của từng ID. Nếu contract chỉ hỗ trợ một tenant mỗi request, case-202 phải bị từ chối mà không lộ tenant thực tế hoặc thông tin của case đó.

## Field-level authorization và mass assignment

Batch update thường cho phép gửi một object dùng chung cho nhiều resource. Nếu server bind trực tiếp object đó vào model/database, client có thể sửa field nội bộ không được phép.

Ví dụ field nhạy cảm:

- tenant_id, owner_id, organization_id.
- role, permission, is_admin, privilege level.
- status nội bộ, approval_state, reviewed_by.
- billing_account, balance, refund_state.
- created_at, audit metadata hoặc security flag.
- data_classification, retention và access policy.

Kiểm soát:

- Dùng DTO riêng cho từng operation, chỉ gồm field được phép.
- Allowlist field thay vì denylist field.
- Kiểm tra quyền trên từng field khi resource có dữ liệu nhạy cảm.
- Tách endpoint/action đặc quyền khỏi batch update thông thường.
- Không để client tự gán tenant/owner/actor.
- Validate state transition và domain invariant ở service layer.
- Audit giá trị thay đổi theo policy, không ghi secret.

### Ví dụ DTO an toàn

~~~typescript
type UpdateCaseInput = {
  caseId: string;
  status?: "open" | "pending" | "resolved";
  internalNote?: string;
};

function toUpdateCommand(input: UpdateCaseInput) {
  return {
    status: input.status,
    internalNote: input.internalNote
  };
}
~~~

DTO minh họa chỉ cho phép hai field nghiệp vụ. Service vẫn phải kiểm tra actor có quyền sửa case, trạng thái hiện tại có cho phép transition không và internalNote có thể được ghi bởi role nào. Không bind trực tiếp payload tùy ý vào entity.

## Race condition và TOCTOU

TOCTOU (time-of-check to time-of-use) xảy ra khi quyền hoặc trạng thái resource thay đổi giữa lúc kiểm tra và lúc thực hiện. Ví dụ, agent được phân công một case khi batch authorization chạy; ngay sau đó case được chuyển sang nhóm khác nhưng worker vẫn cập nhật theo kết quả kiểm tra cũ.

Các tình huống:

- Ownership/tenant đổi sau khi query nhưng trước update.
- Role bị thu hồi sau khi job được enqueue.
- Resource chuyển trạng thái và không còn cho phép action.
- Approval hết hạn giữa kiểm tra và commit.
- Hai batch đồng thời sửa cùng resource.
- Policy hoặc group membership được cập nhật trong lúc xử lý.

Kiểm soát:

- Thực hiện authorization và update trong cùng transaction khi có thể.
- Dùng conditional update gắn tenant, owner, version hoặc state.
- Dùng optimistic concurrency/version check.
- Với quyền có thời hạn, xác minh expiry tại thời điểm thực thi.
- Với job kéo dài, re-authorize trước side effect nhạy cảm.
- Không cache quyết định quyền lâu hơn thời hạn hoặc policy version cho phép.
- Dùng lock/serialization khi nghiệp vụ cần tránh cập nhật cạnh tranh.

Ví dụ conditional update:

~~~sql
UPDATE support_cases
SET status = :new_status,
    version = version + 1
WHERE id = :case_id
  AND tenant_id = :trusted_tenant_id
  AND assigned_team_id = :trusted_team_id
  AND version = :expected_version
  AND status = :expected_status;
~~~

Backend phải kiểm tra số hàng bị cập nhật. Nếu bằng 0, có thể do resource không tồn tại trong scope, assignment đã đổi, version đã cũ hoặc trạng thái không còn phù hợp. Response bên ngoài cần theo policy chống enumeration; audit nội bộ có thể ghi mã nguyên nhân an toàn. Câu lệnh minh họa không thay thế authorization đầy đủ hoặc transaction cho các side effect khác.

## Transaction, side effect và tính nguyên tử

Database transaction có thể bảo đảm các thay đổi trong một database cùng commit hoặc rollback. Nó không tự bao phủ email, webhook, payment gateway, queue hoặc hệ thống bên ngoài.

Với all-or-nothing:

- Xác minh tất cả item trước khi thực hiện side effect.
- Dùng transaction cho thay đổi database liên quan.
- Dùng transactional outbox để phát event sau commit.
- Dùng saga/compensation nếu workflow liên quan nhiều service.
- Không gọi external API trong transaction lâu nếu có thể tránh.
- Ghi nhận trạng thái batch và item để phục hồi sau lỗi.

Với partial success:

- Xử lý từng item trong transaction nhỏ hoặc đơn vị độc lập.
- Ghi trạng thái item và idempotency record cùng transaction.
- Chỉ acknowledge item đã commit.
- Retry item lỗi theo policy và không lặp side effect đã hoàn tất.
- Tổng hợp kết quả mà không lộ thông tin resource ngoài quyền.

Không trả HTTP 200 cho toàn batch rồi bỏ qua các lỗi item nếu contract không định nghĩa điều đó. Cần có trạng thái tổng thể và trạng thái từng item nhất quán.

## Async batch jobs và quyền tại thời điểm thực thi

Batch lớn thường được đưa vào queue để worker xử lý nền. Đây là ranh giới mới: actor gửi request không nhất thiết còn quyền khi worker chạy; job có thể tồn tại lâu, retry hoặc được chuyển qua nhiều worker.

### Khi enqueue

- Xác thực actor, action, scope và batch size.
- Tạo job ID ngẫu nhiên, gắn actor/tenant/purpose và policy context cần thiết.
- Lưu danh sách resource hoặc query filter theo cách có integrity protection.
- Không lưu bearer token dài hạn trong payload queue.
- Ghi approval/consent reference và thời hạn nếu cần.
- Trả job ID chỉ cho actor được phép theo dõi.

### Khi worker thực thi

- Xác minh job record và nguồn phát hành.
- Xác định service identity của worker và actor đã khởi tạo job.
- Kiểm tra job chưa bị hủy/hết hạn.
- Re-authorize resource/action theo policy hiện hành khi nghiệp vụ yêu cầu.
- Xác minh approval, assignment, tenant và resource state.
- Dùng idempotency theo item và giới hạn retry.
- Ghi audit actor, worker, job ID và từng resource.
- Không tin queue payload nếu nó chứa tenant/role/permission do client tự khai báo.

### Thu hồi quyền và hủy job

Nếu nhân viên nghỉ việc, chuyển nhóm hoặc grant bị thu hồi, job đang chờ cần có chính sách rõ. Có thể hủy job, re-authorize khi chạy hoặc yêu cầu phê duyệt lại. Không nên mặc định một authorization decision tại thời điểm enqueue có hiệu lực vô thời hạn.

## Bulk export và dữ liệu nhạy cảm

Export là batch read có nguy cơ rò rỉ lớn. Người gọi có thể được phép xem một số hồ sơ nhưng không được phép tải toàn bộ dữ liệu hoặc các trường nhạy cảm.

Kiểm soát:

- Tách quyền search, view, export và bulk export.
- Giới hạn tenant, row count, date range, field và classification.
- Kiểm tra quyền trên từng row hoặc áp dụng row-level policy trong query.
- Kiểm tra field-level permission trước khi serialize.
- Che hoặc loại bỏ secret, token, payment data và trường không cần thiết.
- Yêu cầu ticket/purpose/approval cho export nhạy cảm hoặc số lượng lớn.
- Tạo file trong storage riêng có encryption và ACL hẹp.
- Link tải có thời hạn, xác thực lại và giới hạn lượt tải.
- Audit số lượng record, field class, tenant, actor và destination.
- Áp dụng retention và xóa file theo policy.

Pagination không tự tạo authorization. Mỗi page và cursor phải gắn với actor, tenant, filter, policy context và quyền hiện hành. Không để cursor có thể bị sửa để truy vấn tenant khác.

## Batch permission changes và separation of duties

Batch grant/revoke quyền có thể ảnh hưởng nhiều người dùng, nhóm hoặc service account. Đây là hành động có tác động lớn và cần kiểm soát chặt hơn batch update thông thường.

Nguyên tắc:

- Phân biệt quyền tạo request với quyền phê duyệt và thực thi.
- Xác minh người nhận, resource, role, scope và thời hạn cho từng grant.
- Không cho phép self-approval hoặc tự cấp quyền cao hơn quyền hiện tại.
- Kiểm tra privilege escalation: actor không thể cấp quyền mà chính họ không được phép delegate.
- Yêu cầu dual control cho admin role, production access hoặc số lượng lớn.
- Có giới hạn số principal/resource trong một batch.
- Dùng JIT grant và expiry thay vì quyền vĩnh viễn khi phù hợp.
- Revoke theo từng grant và ghi actor/approver/reason.
- Kiểm tra tác động nếu một phần revoke thất bại.
- Có quy trình break-glass riêng với audit và review.

Với batch role assignment, không chỉ kiểm tra actor có quyền quản lý user; cần kiểm tra từng role được cấp, từng target user, scope và khả năng người nhận sử dụng role đó để mở rộng quyền tiếp.

## Giới hạn kích thước, pagination và chống lạm dụng

Batch authorization có chi phí CPU, database và policy evaluation tăng theo số phần tử. Attacker có thể gửi danh sách rất lớn, ID trùng, filter rộng hoặc nhiều request đồng thời để làm cạn tài nguyên.

Kiểm soát:

- Giới hạn số ID, kích thước body, độ sâu và số field.
- Giới hạn concurrency, request rate và tổng số job theo actor/tenant.
- Loại bỏ hoặc từ chối duplicate ID theo contract.
- Dùng pagination/cursor có integrity protection.
- Giới hạn thời gian query và policy evaluation.
- Dùng bulkhead/queue quota để một tenant không chiếm hết worker.
- Áp dụng backpressure và retry có jitter.
- Giới hạn export bytes và thời gian lưu file.
- Theo dõi batch size, authorization denial rate và latency.

Không nên âm thầm cắt bớt danh sách nếu client nghĩ toàn bộ batch đã được xử lý. Nếu phải giới hạn, trả lỗi rõ ràng hoặc chia job theo chunk có ID và trạng thái riêng.

## Cache và quyết định authorization

Cache giúp tăng tốc batch nhưng có thể làm quyền cũ tiếp tục được sử dụng sau khi bị thu hồi. Cache key phải phản ánh đủ actor, action, resource, tenant và policy context.

Nguyên tắc:

- Không cache kết quả allow chỉ theo resource ID.
- Bao gồm actor/role/scope và policy version trong cache key khi phù hợp.
- Đặt TTL ngắn theo mức nhạy cảm và khả năng revoke.
- Invalidate khi role, assignment, tenant membership hoặc resource ownership thay đổi.
- Không dùng cache để bỏ qua kiểm tra trạng thái/approval cần thời gian thực.
- Với batch, không dùng quyết định allow của item này cho item khác.
- Đảm bảo cache không chia sẻ dữ liệu giữa tenant.

Đối với quyền đặc quyền hoặc hành động tài chính, nên kiểm tra lại ở thời điểm thực thi thay vì dựa vào cache dài hạn.

## Audit và khả năng điều tra

Batch audit cần cho biết ai đã yêu cầu batch, yêu cầu hành động gì, tập resource nào được xử lý và kết quả từng phần tử. Chỉ ghi một event "batch completed" là không đủ khi một phần tử bị truy cập trái phép hoặc một side effect lặp.

Trường nên ghi:

- Batch ID và request/correlation ID.
- Actor identity, role và tenant context đã xác minh.
- Action, purpose, ticket/approval reference.
- Thời gian bắt đầu/kết thúc và worker identity nếu async.
- Resource ID hoặc reference được phép lưu; tenant scope.
- Authorization decision và policy version.
- Result per item: allowed, denied, failed, skipped hoặc retried.
- Số lượng requested, authorized, processed và failed.
- Idempotency key reference và retry count.
- Export destination/reference và data classification khi có.
- Reason code nội bộ cho denial/failure.

Không ghi access token, secret, password hoặc toàn bộ payload nhạy cảm. Audit log cần có quyền ghi/đọc tách biệt, retention và integrity protection. Response có thể che lý do chi tiết để chống enumeration, trong khi audit nội bộ vẫn lưu policy code cần thiết.

### Tín hiệu lạm dụng

- Batch có nhiều ID ngoài tenant hoặc assignment của actor.
- Tỷ lệ denied item tăng bất thường.
- Actor gửi batch tăng đột biến về số lượng hoặc tần suất.
- Nhiều request dò tuần tự hoặc ngẫu nhiên resource ID.
- Batch export có số lượng/field vượt baseline công việc.
- Một actor thực hiện hàng loạt role grant, MFA reset hoặc refund.
- Worker xử lý job sau khi actor/grant đã bị thu hồi.
- Retry làm lặp side effect hoặc trạng thái item không nhất quán.
- Một tenant sử dụng bất thường quota chung.

Alert nên kết hợp role, ticket, tenant, lịch làm việc, approval và loại hành động để tránh coi hoạt động batch hợp lệ là tấn công.

## Thiết kế Batch authorization inventory

Mỗi endpoint, job hoặc workflow batch cần bản ghi để mô tả actor, action, resource scope và semantics.

| Trường | Nội dung cần ghi |
|---|---|
| Batch operation ID | Định danh endpoint/job/workflow |
| Owner | Team chịu trách nhiệm |
| Entry point | API route, admin console, queue hoặc scheduled job |
| Actor types | User, employee, service identity hoặc delegated actor |
| Actions | Read, update, delete, export, approve, grant/revoke |
| Resource types | Case, order, invoice, account, role, file hoặc record |
| Tenant/ownership scope | Cách xác định tenant, owner, assignment và project |
| Policy | RBAC/ABAC, object-level và field-level rules |
| Execution semantics | All-or-nothing hoặc partial success |
| Transaction model | DB transaction, outbox, saga hoặc per-item commit |
| Async behavior | Queue, worker identity, expiry, cancellation và re-authorization |
| Idempotency | Batch/item key, deduplication scope và retention |
| Limits | Max items, payload, concurrency, rate và export size |
| Response policy | Error granularity, enumeration protection và result schema |
| Audit | Per-batch/per-item fields, retention và monitoring |
| Approval/consent | Threshold, approver, ticket và expiry |
| Evidence/lifecycle | Test cases, owner, status và review date |

Không lưu token hoặc dữ liệu nhạy cảm nguyên văn trong inventory. Dùng reference đến policy, API spec và audit schema. Ghi rõ batch có hỗ trợ cross-tenant không; nếu có, mô tả cách xác minh từng tenant và quyền tương ứng.

## Quy trình khám phá và đánh giá Batch authorization

### 1. Liệt kê batch entry points

Tìm API nhận nhiều ID, bulk update/delete, export, import, admin operation, role assignment, scheduled job và consumer queue. Xác định owner, actor type, resource type và environment.

### 2. Truy vết authorization context

Xác định actor, tenant, role, assignment, purpose và approval đến từ đâu. Kiểm tra context có được dựng server-side hay lấy từ body/header/query do client kiểm soát.

### 3. Xác minh object và field authorization

Theo dõi từng resource ID qua query, policy decision và mutation. Kiểm tra tenant/owner, action, state transition và field allowlist. Tìm code chỉ kiểm tra role ở endpoint hoặc dùng một tenant ID cho toàn batch.

### 4. Xác định execution semantics

Đọc API contract để biết all-or-nothing hay partial success. Kiểm tra transaction, side effect ngoài database, retry, duplicate và trạng thái khi lỗi giữa chừng.

### 5. Kiểm tra async, cache và concurrency

Xác minh worker có re-authorize khi chạy, job có expiry/cancel, cache có invalidate, version check có bảo vệ TOCTOU và idempotency được scope theo actor/tenant/action.

### 6. Đánh giá response, limits và data protection

Kiểm tra enumeration, error granularity, pagination cursor, export fields, row-level filter, batch size, rate limit, concurrency, audit và log redaction.

### 7. Kiểm thử có phạm vi

Dùng actor thử nghiệm, tenant giả lập và resource tổng hợp. Kiểm tra ID hợp lệ/không hợp lệ, resource khác tenant, mixed permission, duplicate, stale grant, concurrent update, partial failure, replay và export. Không dùng tài khoản hoặc dữ liệu khách hàng thật ngoài phạm vi.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi endpoint/job, actor, action, resource scope, policy, semantics, transaction, async behavior, limit, audit, owner và evidence. Theo dõi remediation và cập nhật khi thêm action, field, resource hoặc worker.

## Ví dụ: batch cập nhật trạng thái ticket

Một support API cho phép agent cập nhật tối đa 50 ticket được phân công. Agent gửi danh sách ID và trạng thái mới. Hợp đồng API chọn all-or-nothing: nếu bất kỳ ticket nào không thuộc phạm vi hoặc không cho phép transition, toàn bộ batch bị từ chối và không có ticket nào đổi trạng thái.

~~~typescript
type BatchUpdateRequest = {
  ticketIds: string[];
  newStatus: "pending" | "resolved";
};

async function batchUpdateTickets(ctx, request: BatchUpdateRequest) {
  const actor = requireAuthenticatedEmployee(ctx);
  const ids = validateUniqueIds(request.ticketIds, { maxItems: 50 });
  const action = "ticket.status.update";

  return database.transaction(async (tx) => {
    const tickets = await tx.tickets.findForUpdate({
      ids,
      tenantIds: actor.authorizedTenantIds
    });

    if (tickets.length !== ids.length) {
      throw new GenericNotFoundOrDeniedError();
    }

    for (const ticket of tickets) {
      await authorization.require({
        actor,
        action,
        resource: ticket,
        context: {
          assignedTeamId: ticket.assignedTeamId,
          currentStatus: ticket.status
        }
      });

      requireAllowedTransition(ticket.status, request.newStatus);
    }

    for (const ticket of tickets) {
      await tx.tickets.update({
        id: ticket.id,
        tenantId: ticket.tenantId,
        expectedVersion: ticket.version,
        changes: { status: request.newStatus }
      });
    }

    await tx.auditOutbox.insert({
      actorId: actor.id,
      action,
      resourceIds: tickets.map((ticket) => ticket.id),
      result: "allowed",
      requestId: ctx.requestId
    });
  });
}
~~~

Đây là pseudocode, không phải API của một thư viện cụ thể. Cần bảo đảm findForUpdate khóa hoặc xác minh version phù hợp, tenant scope được dựng từ server-side context và update kiểm tra số hàng/version. Policy engine phải đánh giá actor trên từng ticket. Nếu một update thất bại, transaction rollback toàn bộ database changes; audit outbox được commit cùng transaction để không ghi nhận thành công giả. Các side effect bên ngoài nên được phát sau commit qua outbox. Nếu batch bị từ chối và transaction rollback, ghi security audit denial qua audit sink hoặc transaction riêng sau rollback; không đặt duy nhất sự kiện từ chối bên trong transaction sẽ bị hủy.

### Những điều cần xác minh trong ví dụ

- authorizedTenantIds đến từ membership đã xác minh, không phải request body.
- Query chỉ tải ticket trong tenant scope mà actor có thể truy cập.
- Số lượng ID bị giới hạn và duplicate được xử lý theo contract.
- Từng ticket được kiểm tra assignment, action và state transition.
- Không trả thông tin về ticket không tồn tại hoặc ngoài phạm vi.
- Transaction/row lock/version check giảm TOCTOU.
- Audit outbox chỉ ghi kết quả thành công khi transaction commit.
- Retry cần idempotency key gắn actor, tenant, action và danh sách ID.

## Ví dụ: bulk export với partial success

Một công cụ báo cáo cho phép analyst export tối đa 500 invoice trong tenant được phân công. Mỗi invoice được kiểm tra row-level permission và field-level permission. Invoice ngoài phạm vi bị loại khỏi kết quả theo contract mà không trả tên hoặc trạng thái của nó. File chỉ chứa các trường được phép, được lưu vào private storage và có link tải hết hạn.

| Tình huống | Kết quả mong đợi |
|---|---|
| Invoice thuộc tenant và actor có quyền export | Được đưa vào file theo field allowlist |
| Invoice thuộc tenant khác | Không đưa vào file; response không tiết lộ tenant/owner |
| Actor có quyền view nhưng không có bulk export | Từ chối chức năng export |
| Một field nhạy cảm không được phép | Che hoặc loại bỏ field |
| Batch vượt 500 item | Từ chối hoặc yêu cầu chia job theo contract |
| Job chạy sau khi grant bị thu hồi | Worker re-authorize và dừng/loại item theo policy |
| Link tải hết hạn | Không thể tải lại nếu chưa xác thực và cấp link mới |
| Job retry sau khi file đã tạo | Idempotency ngăn tạo file/side effect trùng ngoài policy |

Partial success phù hợp khi từng invoice độc lập. Nếu export cần bảo đảm snapshot nhất quán, phải xác định thời điểm dữ liệu, version và quyền được đánh giá; không để một phần file được tạo từ snapshot khác mà client không biết.

## Ưu tiên rủi ro Batch authorization

Các yếu tố nên xem xét:

- Batch có thể chạm đến nhiều tenant hoặc nhiều chủ sở hữu không?
- Object-level authorization có chạy cho từng resource không?
- Actor có thể tự gửi tenant/owner/role/action trong payload không?
- Endpoint có mass assignment hoặc field nội bộ không?
- Response có tiết lộ ID tồn tại, tenant hoặc trạng thái ngoài quyền không?
- Partial success có thể tạo side effect không nhất quán không?
- Async worker có re-authorize sau khi quyền thay đổi không?
- Cache/cursor/idempotency có bỏ qua actor hoặc tenant không?
- Batch size, rate và concurrency có giới hạn không?
- Export có row/field authorization và bảo vệ file không?
- Audit có đủ per-item evidence để điều tra không?

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Batch có thể đọc/sửa/xóa dữ liệu cross-tenant hoặc cấp quyền admin trái phép | Chặn chức năng hoặc giới hạn phạm vi theo incident process, điều tra side effect và thu hồi quyền |
| Cao | Chỉ kiểm tra role ở endpoint, worker không re-authorize, export thiếu row filter hoặc response hỗ trợ enumeration | Bổ sung object/field authorization, tenant scope, worker check và response policy |
| Trung bình | Semantics partial success, idempotency, audit hoặc concurrency chưa rõ | Chuẩn hóa contract, thêm per-item result và test lỗi |
| Thấp | Có scope rõ, policy per-item, giới hạn và audit đầy đủ | Duy trì review theo thay đổi |

Mức ưu tiên thực tế phụ thuộc loại dữ liệu, hành động, số lượng resource, quyền actor và khả năng phục hồi. Một lỗi batch role assignment có thể có blast radius lớn hơn lỗi batch read dù số phần tử bằng nhau.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh từng resource chỉ được xử lý trong phạm vi hợp lệ:

- Actor không có quyền endpoint bị từ chối.
- Actor có quyền endpoint nhưng không có quyền trên một resource bị từ chối đúng policy.
- Batch chứa resource từ tenant khác không gây đọc hoặc mutation ngoài phạm vi.
- Mixed permission tuân theo all-or-nothing hoặc partial success đã công bố.
- Thay tenant/owner/role/action trong payload không mở rộng quyền.
- Field không được phép không thể bị mass-assignment.
- Response không tiết lộ resource ngoài quyền qua message, count hoặc timing không cần thiết.
- Duplicate ID và request replay không tạo side effect lặp.
- Ownership/role thay đổi giữa check và use được phát hiện.
- Job worker kiểm tra quyền tại thời điểm thực thi theo policy.
- Grant hết hạn hoặc bị thu hồi không còn hiệu lực cho job chờ.
- Cursor/pagination không thể sửa để đổi tenant hoặc filter.
- Export áp dụng row-level và field-level authorization.
- Batch size, concurrency, rate và export bytes bị giới hạn.
- Audit có batch ID và kết quả per-item, không chứa secret.
- Transaction rollback hoặc partial result phản ánh đúng trạng thái đã commit.

Dùng dữ liệu tổng hợp, tenant test và actor thử nghiệm. Kiểm thử cross-tenant bằng tài khoản giả lập trong môi trường được phê duyệt; không thử IDOR trên dữ liệu khách hàng thật hoặc gửi batch destructive ngoài phạm vi.

## Duy trì Batch authorization inventory theo vòng đời

Batch authorization thay đổi khi thêm endpoint, resource, field, worker hoặc quyền mới. Cần review lại khi:

- Thêm bulk read/update/delete/export/import hoặc admin action.
- Thêm resource type, tenant dimension hoặc ownership rule.
- Thay RBAC/ABAC policy, role mapping hoặc delegation.
- Thay all-or-nothing/partial success semantics.
- Chuyển xử lý từ synchronous sang queue/worker.
- Thay transaction, retry, idempotency hoặc concurrency model.
- Thêm field vào batch DTO hoặc response.
- Thay pagination/cursor, filter hoặc sort.
- Thay cache key, TTL hoặc invalidation.
- Thay approval, ticket, consent hoặc audit requirement.
- Phát hiện BOLA, cross-tenant access, enumeration hoặc side effect lặp.

Đưa object-level authorization test, tenant isolation test và contract test vào CI. Rà soát batch endpoint khi API version thay đổi; bảo đảm tài liệu mô tả giới hạn, result semantics và retry. Khi ngừng endpoint, thu hồi route/service permission, worker subscription, token và scheduled job liên quan.

Các chỉ số hữu ích gồm tỷ lệ batch endpoint có owner, tỷ lệ có per-item authorization, số finding cross-tenant, tỷ lệ denied item, số batch vượt quota, tỷ lệ async job re-authorize, số duplicate side effect, số export không có field policy và tỷ lệ audit per-item đầy đủ.

## Những nhầm lẫn thường gặp

- **Có quyền gọi endpoint nghĩa là có quyền trên mọi ID.** Endpoint permission không thay thế object-level authorization.
- **Kiểm tra tenant một lần là đủ.** Batch có thể chứa resource thuộc tenant khác; cần xác minh scope của từng resource.
- **Client gửi tenant ID nên backend có thể tin.** Tenant context phải được xác định hoặc xác minh server-side.
- **Chỉ cần lọc kết quả ở frontend.** Backend và truy vấn dữ liệu phải áp dụng authorization.
- **Partial success chỉ là cách trả response.** Nó ảnh hưởng transaction, side effect, retry và audit theo từng item.
- **HTTP 200 nghĩa là toàn batch thành công.** Contract cần trạng thái tổng thể và trạng thái item rõ ràng.
- **Job đã được authorize khi enqueue thì worker có thể chạy mãi.** Quyền, assignment, approval và resource state có thể thay đổi trước khi thực thi.
- **Cache allow có thể dùng chung cho mọi item.** Quyết định phải gắn actor, action, resource, tenant và policy context.
- **ID ngẫu nhiên khó đoán nên không cần authorization.** ID không phải cơ chế kiểm soát truy cập.
- **Export chỉ là batch read thông thường.** Export tạo bản sao dữ liệu và cần quyền, masking, storage, expiry và audit riêng.
- **Transaction database bảo đảm toàn bộ side effect.** Email, webhook, payment và queue cần outbox/saga/idempotency.
- **Audit một event tổng là đủ.** Điều tra batch cần biết kết quả theo item và actor/resource scope.

## Tự kiểm tra

1. Batch authorization khác endpoint authorization như thế nào?
2. Vì sao phải kiểm tra quyền trên từng resource và action?
3. Phân biệt all-or-nothing và partial success; mỗi mô hình phù hợp với trường hợp nào?
4. Cross-tenant batch có thể gây rò rỉ dữ liệu theo cách nào?
5. Response item-by-item có thể trở thành kênh enumeration ra sao?
6. TOCTOU xuất hiện ở batch synchronous và async như thế nào?
7. Vì sao worker cần kiểm tra lại quyền khi thực thi job?
8. Field-level authorization ngăn mass assignment như thế nào?
9. Export cần những kiểm soát row, field, file và link nào?
10. Audit per-item cần lưu gì để điều tra mà không làm lộ secret?

## Kết luận

Batch authorization là kiểm soát quyền trên một tập resource, trong đó mỗi item có thể khác nhau về tenant, owner, trạng thái và quyền hành động. Thiết kế an toàn cần xác minh actor ở server, kiểm tra object/field/action cho từng resource, chọn semantics all-or-nothing hoặc partial success rõ ràng, bảo vệ tenant boundary và xử lý TOCTOU, transaction, retry, cache cùng async worker. Giới hạn batch size, bảo vệ response khỏi enumeration, kiểm soát bulk export và ghi audit per-item giúp ngăn một request hàng loạt trở thành đường vượt quyền có blast radius lớn.
