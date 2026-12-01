# Quản lý thời hạn sử dụng và tự động dọn môi trường tạm

Môi trường tạm (*ephemeral environment*) giúp lập trình viên tạo nhanh nơi phát triển, kiểm thử tích hợp, xem trước pull request (PR) hoặc trình diễn tính năng. Nhưng một thao tác tạo môi trường chỉ thật sự **tự phục vụ** khi có cả đường **kết thúc vòng đời an toàn**. Nếu IDP dễ dàng cấp namespace, database, storage, tên miền và quyền truy cập nhưng không quản lý việc hết hạn, sau vài tuần tổ chức có thể có hàng trăm tài nguyên không ai sử dụng, tiếp tục tiêu tiền và chứa những quyền hoặc dữ liệu không nên tồn tại.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **sản phẩm nội bộ** giúp developer tự tạo dịch vụ, cấp tài nguyên, triển khai qua golden paths và vận hành trong guardrails chung. Bài học thuộc chương **Môi trường** này tập trung vào hai trách nhiệm gắn liền: **quản lý thời hạn sử dụng** (*time-to-live*, TTL; hoặc hợp đồng thuê/lease) và **tự động thu hồi môi trường cùng các tài nguyên liên quan**.

Một nguyên tắc xuyên suốt:

> **Môi trường tạm không chỉ có quy trình tạo; nó phải có chủ sở hữu, thời điểm hết hạn, điều kiện gia hạn, chính sách giữ dữ liệu, bằng chứng dọn xong và cách xử lý khi tự động hóa thất bại.**

“Dọn môi trường” không có nghĩa chạy một lệnh xóa namespace rồi coi như xong. Môi trường có thể sở hữu database bên ngoài cluster, volumes, load balancer, IP, DNS, snapshots, bucket, queue, service accounts, secrets, logs và quota reservations. IDP cần biết **đối tượng nào được phép xóa, đối tượng nào được dùng chung, đối tượng nào phải lưu giữ** và **ai chịu trách nhiệm khi kết quả không khớp kỳ vọng**.

## 1. Vì sao TTL và cleanup là một capability của nền tảng?

Hãy xét nhóm checkout mở PR #217. Golden path tạo môi trường preview với HTTP service, PostgreSQL thử nghiệm, URL và dashboard. PR được merge sau hai ngày, nhưng webhook đóng PR bị mất. Namespace còn hoạt động, database managed tiếp tục được tính phí, DNS vẫn trỏ tới endpoint không còn được bảo trì và workload identity vẫn tồn tại.

Nếu không có chính sách thời hạn và cơ chế đối soát, team phải định kỳ rà bằng tay, hỏi các nhóm xem tài nguyên có còn dùng không rồi mở ticket xóa. Nút “Create preview” khi ấy chỉ chuyển việc thủ công từ **trước khi tạo** sang **sau khi sử dụng**.

Những rủi ro điển hình:

| Loại tác động | Triệu chứng | Hậu quả |
| --- | --- | --- |
| **Chi phí** | Compute, database, storage, load balancer và log ingestion tiếp tục phát sinh. | Ngân sách bị ăn mòn bởi môi trường không còn giá trị. |
| **Bảo mật** | Token, IAM bindings, cổng mạng hoặc URL preview còn mở. | Tăng bề mặt tấn công, đặc biệt khi chạy code PR chưa tin cậy. |
| **Dữ liệu** | Test data hoặc dữ liệu nhạy cảm vẫn nằm trong volumes/backups. | Vi phạm retention hoặc gây rủi ro truy cập trái phép. |
| **Capacity** | Quota slots và tài nguyên vẫn bị giữ. | PR mới không thể tạo preview dù môi trường cũ bỏ trống. |
| **Vận hành** | Inventory sai, resource không có owner, cleanup nửa chừng. | Khó triage, khó phục hồi và khó tính chi phí. |
| **Trải nghiệm developer** | Không biết có thể gia hạn, tạm dừng hoặc xóa thế nào. | Mất dữ liệu bất ngờ hoặc phải quay lại hỏi đội platform. |

Mục tiêu đúng không đơn thuần là **“xóa càng nhanh càng tốt”**. Mục tiêu là **thu hồi đúng thời điểm, đúng phạm vi, đúng quyền và có thể kiểm chứng**, đồng thời không phá hủy dữ liệu hoặc tác vụ hợp lệ.

## 2. Environment tạm là ngữ cảnh logic, không phải danh sách resource

Một môi trường tạm nên có **environment ID ổn định**, owner, purpose, profile, lifecycle policy và quan hệ với tài nguyên đang tiêu dùng. Nó có thể gồm nhiều execution targets hoặc managed resources; tên namespace chỉ là một chi tiết triển khai.

| Thực thể | Chức năng | Ví dụ giả định |
| --- | --- | --- |
| **Environment instance** | Đối tượng logic có vòng đời. | orders-pr-217 |
| **Environment class/profile** | Mục đích, quota, isolation và TTL mặc định. | pr-preview-small |
| **Source reference** | PR, branch, test run hoặc yêu cầu demo liên quan. | repo-9821 / PR 217 |
| **Owner** | Team có trách nhiệm và quyền gia hạn, dọn hoặc giải trình. | team-checkout |
| **Resource binding** | Quan hệ từ môi trường đến tài nguyên thực và quyền sở hữu. | namespace, DB, DNS, bucket, identity |
| **Lease/expiration** | Thời hạn, điều kiện gia hạn và thế hệ thay đổi. | expiresAt UTC; generation 4 |
| **Deletion plan** | Các bước, phụ thuộc, yêu cầu giữ dữ liệu và quyền xóa. | revoke → stop → delete → verify |
| **Lifecycle record** | Những lần tạo, gia hạn, tạm dừng, xóa, retry và xác minh. | env-run-471 |

Quan trọng: **resource được sử dụng** không tự động đồng nghĩa **resource thuộc sở hữu độc quyền của môi trường**. Một sandbox message broker hoặc shared database có thể phục vụ nhiều môi trường; khi PR #217 kết thúc, chỉ xóa binding hoặc phần dữ liệu được phép xóa, không hủy resource gốc còn người dùng khác.

## 3. Các loại môi trường cần chính sách thời hạn khác nhau

TTL không nên áp dụng một con số duy nhất cho mọi mục đích.

| Loại môi trường | Đặc điểm vòng đời | Chính sách phù hợp |
| --- | --- | --- |
| **PR preview** | Tồn tại khi cần review, thường gắn PR và revision. | TTL ngắn; dọn khi PR đóng; gia hạn có giới hạn. |
| **Developer sandbox** | Thử nghiệm cá nhân, có thể làm việc nhiều ngày. | TTL theo phiên/tuần; cảnh báo trước hạn và tùy chọn gia hạn. |
| **CI integration test** | Tạo theo test run, thường hoàn tất trong phút/giờ. | Dọn sau test; TTL dự phòng khi runner chết. |
| **Performance/load test** | Tài nguyên lớn, hoạt động trong cửa sổ được đặt lịch. | Lease theo lịch, hard quota, cleanup sau cửa sổ, lưu kết quả cần thiết. |
| **Demo/UAT** | Phụ thuộc lịch review, có thể cần giữ state tạm. | TTL theo sự kiện/lịch, owner chịu trách nhiệm và cảnh báo trước xóa. |
| **Training/lab** | Nhiều user thao tác, cần reset dữ liệu. | TTL ngắn, quota chặt, reset/cleanup tự động, không dữ liệu thật. |
| **Preproduction dài hạn** | Có thể phục vụ release validation thường xuyên. | Không mặc nhiên xóa theo TTL ngắn; quản lý ownership và lịch bảo trì riêng. |
| **Production** | Phục vụ workload/dữ liệu thật. | Không dùng quy tắc auto-delete của preview; decommission riêng với kiểm soát thích hợp. |

**Tên môi trường không quyết định rủi ro.** Một môi trường gắn nhãn testing nhưng chứa dữ liệu thật hoặc phục vụ một khách hàng thử nghiệm có yêu cầu giữ dữ liệu có thể không được xóa như preview sandbox thông thường.

### Chọn profile theo rủi ro và giá trị

Một chính sách tham khảo có thể cho preview nhỏ TTL mặc định 24 giờ, giới hạn tối đa 72 giờ mỗi lần gia hạn; demo được cho thời hạn dài hơn với owner rõ. Đây là **giá trị ví dụ**, không phải chuẩn bắt buộc. Tổ chức cần quyết định dựa vào thời gian review, chi phí, độ quan trọng của dữ liệu, khả năng tái tạo và giới hạn hạ tầng.

## 4. Phân biệt TTL, lease, idle timeout, grace period và retention

Những thuật ngữ này thường bị dùng lẫn nhau, dẫn đến việc môi trường bị xóa khi user vẫn cần hoặc tồn tại vô hạn vì có người định kỳ mở URL.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **TTL** | Khoảng thời gian tồn tại được cho phép tính từ một mốc đã xác định. | 24 giờ từ lúc môi trường đạt Ready hoặc từ lúc tạo, tùy contract. |
| **expiresAt** | Thời điểm tuyệt đối môi trường hết hạn. | 2026-12-03T18:00:00Z |
| **Lease** | Quyền sử dụng có thời hạn, có thể được gia hạn theo điều kiện. | Team-checkout được giữ preview đến 18:00 UTC. |
| **Idle timeout** | Thời gian không có hoạt động được định nghĩa; có thể kích hoạt pause hoặc cleanup. | Không có phiên review/test được ghi nhận trong 4 giờ. |
| **Grace period** | Khoảng đệm sau cảnh báo/hết hạn để dừng tác vụ hoặc gia hạn theo policy. | Thông báo trước và thêm khoảng đệm thích hợp. |
| **Maximum lifetime** | Trần thời gian tồn tại từ lúc tạo, kể cả gia hạn. | Không quá 7 ngày nếu không qua ngoại lệ. |
| **Data retention** | Thời gian phải/có thể giữ dữ liệu, log và bằng chứng sau khi workload kết thúc. | Giữ test report đủ để tra lỗi, xóa dữ liệu test theo policy. |
| **Deletion deadline** | Mục tiêu thời gian hoàn tất cleanup sau khi có quyền xóa. | Dọn xong trong cửa sổ đã công bố. |

**TTL của môi trường và retention của dữ liệu là hai hợp đồng khác nhau.** Một environment hết hạn có thể phải ngừng phục vụ và thu hồi quyền ngay, trong khi log audit hoặc backup bắt buộc còn được lưu trong một kho khác theo quy định. Ngược lại, một dữ liệu đã hết thời hạn lưu giữ không nên tiếp tục được giữ chỉ vì preview vẫn còn sống.

### Đồng hồ nào được tin?

Nên lưu **thời điểm UTC có offset rõ**, thống nhất nguồn thời gian đáng tin cho bộ điều khiển. Nếu dùng TTL tính từ createdAt, phải nói rõ createdAt là lúc request được nhận, lúc cấp bắt đầu hay lúc Ready. Không dùng giờ địa phương thiếu timezone trong policy.

Scheduler có thể thức dậy trễ hoặc gặp clock skew: **expiresAt là ranh giới quyết định theo chính sách**, không phải lời hứa rằng tất cả tài nguyên sẽ biến mất chính xác tại microsecond ấy. Cần công bố deadline cleanup, grace và trạng thái đang dọn.

## 5. Chính sách TTL dưới dạng hợp đồng có version

Không nên hard-code các thời hạn trong nhiều pipeline và cron scripts. IDP có thể công bố **lifecycle policy profile** và gắn version vào mỗi môi trường.

### Ví dụ chính sách minh họa

~~~yaml
# Đặc tả ví dụ của một IDP, không phải chuẩn có sẵn.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentLifecyclePolicy
metadata:
  name: pr-preview-small
spec:
  appliesTo:
    environmentClass: testing
    purpose: pull-request-preview
  lease:
    startEvent: environment-ready
    defaultTtlHours: 24
    maxExtensionHours: 48
    maxLifetimeHours: 168
    warnBeforeExpiryMinutes: [120, 30]
    gracePeriodMinutes: 30
  triggers:
    deleteOnPullRequestClosed: true
    reconcileEveryMinutes: 15
  guardrails:
    requireOwnerTeam: true
    prohibitProductionData: true
    requireResourceInventory: true
    requireVerifiedCleanupBeforeQuotaRelease: true
  onExpiry:
    mode: delete
    allowPauseInstead: false
  evidence:
    retainAuditSummaryDays: 30
~~~

Các con số và kiểu trường chỉ là ví dụ. **retainAuditSummaryDays không phải lời khuyên pháp lý về lưu giữ dữ liệu**; retention thực phải được security, compliance và data owner phê duyệt. Policy engine/backend cũng cần cưỡng chế thời hạn và quyền, chứ không tin bản YAML gửi lên là quy tắc có thẩm quyền.

### Mỗi environment cần biết policy nào áp dụng

Lưu policy ID/version hoặc quyết định đã phê duyệt. Khi policy chung thay đổi (ví dụ TTL giảm từ 72 xuống 24 giờ), tổ chức cần quyết định rõ: **có áp dụng hồi tố cho environments đã tạo không**, có cảnh báo trước không, và ai có quyền ngoại lệ. Không âm thầm xóa những môi trường hiện hữu chỉ vì profile được chỉnh sửa.

## 6. Đặt metadata vòng đời đúng chỗ

Một environment record tối thiểu nên có:

| Nhóm | Trường nên lưu | Lý do |
| --- | --- | --- |
| **Identity** | environmentId, serviceId, environmentClass, profileId | Tránh trùng và xác định đối tượng. |
| **Ownership** | ownerTeamId, requesterId, costCenter khi cần | Trách nhiệm và quyền thao tác. |
| **Nguồn phát sinh** | repositoryId, proposalId, CI run ID hoặc demo request | Biết sự kiện nào có thể kích hoạt cleanup. |
| **Thời gian** | requestedAt, readyAt, expiresAt, maxExpiresAt, lastActivityAt nếu dùng idle | Ra quyết định TTL có thể kiểm tra. |
| **Lease** | leaseVersion/generation, extension count, approver/reason | Tránh race và audit. |
| **Execution** | targetRef, resourceRefs và quan hệ shared/dedicated | Xóa đúng tài nguyên. |
| **Policy** | policy ID/version, data classification, quota reservation | Chặn hành vi ngoài phạm vi. |
| **Lifecycle** | status, cleanupRunId, deletionReason, lastReconciledAt | Theo dõi tiến trình và lỗi. |

**Không nên chỉ ghi một nhãn expiresAt lên namespace rồi coi đó là toàn bộ nguồn sự thật.** Namespace có thể bị xóa hoặc bị chỉnh tay trong khi database managed vẫn tồn tại. Environment controller hoặc registry được tổ chức giao thẩm quyền phải giữ được quan hệ giữa môi trường logic và các provider resource IDs.

### Catalog là cổng khám phá, không cần là bộ xóa

Service catalog có thể hiển thị owner, tuổi thọ, hạn dùng, các nút Extend/Delete và liên kết logs. Nhưng quyết định xóa nên do **environment lifecycle controller** thực hiện theo policy/authorization. Giao diện không được tự đổi status thành Deleted khi chưa có bằng chứng nguồn tài nguyên đã được xử lý.

## 7. Mô hình trạng thái: từ Requested đến Deleted

Một state machine tường minh giúp developer phân biệt **hết hạn**, **đang xóa** và **đã dọn xong**.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning: admitted
    Provisioning --> Ready: verified
    Provisioning --> Failed: partial error
    Ready --> Expiring: warning threshold
    Expiring --> Ready: extension authorized
    Ready --> Paused: idle policy
    Paused --> Ready: resume authorized
    Ready --> DeletePending: PR closed / owner delete / expiry
    Expiring --> DeletePending: lease expired
    Paused --> DeletePending: lease expired
    Failed --> DeletePending: cleanup required
    DeletePending --> Deleting: guards pass
    Deleting --> Deleted: cleanup verified
    Deleting --> CleanupFailed: provider / dependency error
    CleanupFailed --> Deleting: safe retry/reconcile
    Deleted --> [*]
~~~

Sơ đồ là mô hình tham khảo. Thực tế có thể tách **warning** thành condition thay vì một state, hoặc phân biệt **Archived** và **Deleted** nếu có tài nguyên giữ theo retention. Điểm quan trọng là **trạng thái cuối phải dựa trên bằng chứng**, không dựa vào việc phát lệnh delete.

### Ngữ nghĩa của các trạng thái

- **Ready:** môi trường đạt điều kiện sử dụng và lease hợp lệ.
- **Expiring:** sắp hết hạn hoặc đã phát cảnh báo; chưa chắc bị chặn.
- **Paused:** workload tạm dừng theo chính sách; một số tài nguyên vẫn tồn tại và có thể tính phí.
- **DeletePending:** đã có quyết định thu hồi; cần kiểm tra quyền, dependency, retention và race gia hạn.
- **Deleting:** đang thu hồi workload, quyền, resource bindings và tài nguyên.
- **CleanupFailed:** một phần resource chưa xác minh được việc xóa; cần retry/escalation.
- **Deleted:** những tài nguyên cần xóa đã được xác nhận thu hồi hoặc chuyển giao giữ hợp lệ, quota đã được đối soát.

Môi trường **không trở lại Ready chỉ vì người dùng bấm Extend** khi controller đã đi vào bước xóa không thể đảo ngược. Contract cần nêu giới hạn “còn gia hạn được” rõ ràng.

## 8. API tự phục vụ: tạo, xem hạn, gia hạn và thu hồi

Các thao tác nên được hỗ trợ bằng một hợp đồng nhất quán cho portal, CLI, Git/CI và automation:

| API/action | Mục đích | Kiểm soát quan trọng |
| --- | --- | --- |
| **Create** | Cấp environment theo profile có lease. | Actor, owner, quota, policy, idempotency. |
| **Get/List** | Xem status, expiresAt, resource summary. | Phân quyền đọc theo team và dữ liệu. |
| **ExtendLease** | Gia hạn trong giới hạn; có thể yêu cầu approval. | Owner/actor, max lifetime, ngân sách, generation. |
| **Pause/Resume** | Giảm compute hoặc bật lại nếu profile hỗ trợ. | Trạng thái, capacity, secrets, data integrity. |
| **RequestDelete** | Yêu cầu thu hồi trước hạn. | Quyền phá hủy, data retention, shared resource. |
| **CancelDeletion** | Hủy yêu cầu xóa chỉ khi chưa bước vào điểm không thể phục hồi. | Concurrency control, policy và cleanup phase. |
| **GetCleanupRun** | Tra cứu từng bước và bằng chứng cleanup. | Audit và giới hạn thông tin nhạy cảm. |

### Một response tổng quan minh họa

~~~json
{
  "environmentId": "orders-pr-217",
  "ownerTeamId": "team-checkout",
  "environmentClass": "testing",
  "status": "ready",
  "source": {
    "repositoryId": "repo-9821",
    "pullRequestId": 217
  },
  "lease": {
    "policyRef": "pr-preview-small/v1",
    "generation": 4,
    "readyAt": "2026-12-01T09:00:00Z",
    "expiresAt": "2026-12-02T09:00:00Z",
    "maxExpiresAt": "2026-12-08T09:00:00Z"
  },
  "resourceCount": 7,
  "canExtend": true,
  "links": {
    "status": "https://platform.example.org/environments/orders-pr-217",
    "catalog": "https://platform.example.org/catalog/orders-api"
  }
}
~~~

Đây là ví dụ giả định; ngày giờ, ID và URL không phải dữ liệu thật. Nên tránh đưa secrets, token truy cập hoặc dữ liệu cá nhân nhạy cảm vào response và nhật ký audit.

## 9. Gia hạn lease: thao tác nhỏ nhưng cần xử lý race

Một người review đang hoàn tất bài kiểm thử lúc 08:59; preview hết hạn lúc 09:00. Cùng lúc người review bấm Extend, worker cleanup bắt đầu quét môi trường hết hạn. Nếu chỉ so sánh thời gian rồi thực thi xóa, có thể xảy ra tình huống **đã được gia hạn nhưng vẫn bị xóa**.

### Nguyên tắc bảo vệ

1. **Mọi yêu cầu gia hạn có actor và authorization.**
2. **Giới hạn thời gian:** expiresAt mới không vượt maxExpiresAt và policy có hiệu lực.
3. **Điều kiện trạng thái:** chỉ nhận khi environment chưa bước qua ranh giới xóa không thể hủy.
4. **Concurrency control:** dùng generation/version hoặc compare-and-swap trong nguồn trạng thái có thẩm quyền.
5. **Revalidate trước xóa:** cleanup worker phải xác minh lease và generation khi giành quyền thực thi.
6. **Audit:** ghi expiresAt cũ/mới, actor, lý do và policy decision.
7. **Báo kết quả chính xác:** nếu gia hạn thất bại vì xóa đã bắt đầu, không hiện thông báo thành công.

### Ví dụ giả mã tính đúng khi concurrent

~~~text
ExtendLease(environmentId, expectedGeneration, requestedExpiry, actor):
  authorize(actor, "extend", environmentId)
  begin transaction:
    env = load_for_update(environmentId)
    require env.generation == expectedGeneration
    require env.status in {Ready, Expiring, Paused}
    require env.deleteClaim == null
    require requestedExpiry > env.expiresAt
    require requestedExpiry <= env.maxExpiresAt
    require policy_allows(actor, env, requestedExpiry)
    env.expiresAt = requestedExpiry
    env.generation += 1
    append_audit_event(...)
  commit
  return updated lease
~~~

Giả mã chỉ mô tả **ý tưởng giao dịch**. Cách triển khai phụ thuộc cơ sở dữ liệu và controller; nếu dùng distributed locks/leases, cần xử lý lock expiry và fencing phù hợp. Không nên dựa vào việc hai quy trình “hiếm khi chạy cùng lúc”.

### Không kéo dài bằng cách sửa nhãn resource

Việc developer sửa annotation expiresAt trực tiếp trên namespace không nên mặc nhiên thay đổi quyết định có thẩm quyền nếu môi trường còn resource ở cloud/provider khác. Hãy dùng API có kiểm quyền và ghi lại generation, sau đó controller mới phản chiếu dữ liệu xuống các resource thích hợp.

## 10. Sự kiện kích hoạt cleanup: không phụ thuộc một trigger

Một môi trường có thể hết nhu cầu vì nhiều lý do:

| Trigger | Ví dụ | Điều phải xác minh |
| --- | --- | --- |
| **TTL hết hạn** | Thời điểm hiện tại vượt expiresAt. | Lease mới nhất, grace, trạng thái, owner và policy. |
| **PR merged/closed** | SCM gửi webhook. | Repository ID, PR ID, trạng thái thật từ nguồn, trigger hợp lệ. |
| **CI/test run kết thúc** | Pipeline completion event. | Run nào sở hữu môi trường, có consumer khác không. |
| **Owner yêu cầu xóa** | Developer chọn Delete. | Actor được phép và dữ liệu có thể xóa không. |
| **Idle policy** | Môi trường không có hoạt động theo định nghĩa. | Tín hiệu idle tin cậy, không nhầm test chạy ngầm. |
| **Budget/capacity policy** | Tài nguyên tạm vượt trần đã công bố. | Chính sách ưu tiên, thông báo, tránh tác động dữ liệu. |
| **Security incident** | Credential bị lộ hoặc môi trường không còn hợp lệ. | Quyền khẩn cấp, thu hồi access trước, audit và phương án điều tra. |

**Webhook không đủ để bảo đảm cleanup.** PR close event có thể không đến, bị gửi lặp hoặc đến sau PR reopen. Nên có một **reconciler định kỳ** xác minh nguồn PR và expiresAt, rồi mới quyết định cleanup theo policy.

### Sự kiện không nhất thiết là sự thật cuối cùng

Một webhook thông báo “closed” nên được xác thực chữ ký/nguồn, đối chiếu repository/PR ID và trạng thái có thẩm quyền nếu cần. Không coi một comment không đáng tin hoặc branch name trùng là quyền xóa môi trường của team khác.

## 11. Thiết kế scheduler và reconciler đáng tin

Một cronjob đơn giản có thể tìm môi trường quá hạn và gửi yêu cầu xóa, nhưng **cơ chế đáng tin phải xem xét trạng thái và tài nguyên thực tế**.

~~~mermaid
flowchart TB
    T["Timer / PR event / owner request"]
    Q["Lifecycle queue / reconcile trigger"]
    REG["Environment registry + lease generation"]
    SCM["SCM / PR state"]
    POLICY["IAM + lifecycle policy"]
    CLAIM{"Atomic delete claim hợp lệ?"}
    PLAN["Build deletion plan + dependency checks"]
    WF["Cleanup workflow"]
    SOURCE["Runtime / Cloud / IaC / Secrets / DNS"]
    VERIFY{"Inventory, state và policy verified?"}
    DONE["Deleted + quota reconciliation + audit"]
    RETRY["CleanupFailed + backoff + alert"]

    T --> Q --> REG
    REG --> SCM
    REG --> POLICY
    SCM --> CLAIM
    POLICY --> CLAIM
    CLAIM -->|"Không / lease đã gia hạn"| REG
    CLAIM -->|"Có"| PLAN --> WF --> SOURCE --> VERIFY
    VERIFY -->|"Có"| DONE
    VERIFY -->|"Không"| RETRY
    RETRY -. "retry có kiểm soát" .-> Q
~~~

### Những yêu cầu vận hành

- **Idempotency:** cùng event đến nhiều lần không xóa nhầm resource khác.
- **At-least-once safe processing:** có thể chạy lại một bước đã thực hiện mà vẫn giữ đúng kết quả.
- **State persistence:** worker chết không làm mất cleanup run, resource IDs và retry state.
- **Atomic claim/fencing:** không có hai worker xóa và gia hạn dựa trên hai trạng thái khác nhau.
- **Backoff và rate limits:** tránh gây bão lệnh xóa lên cloud API hoặc phá hỏng shared control plane.
- **Dead-letter/escalation:** sau số lần lỗi hợp lý, chuyển trạng thái cần con người xử lý.
- **Periodic reconciliation:** so sánh source registry với runtime/provider inventory, tìm drift và orphan.
- **Observability:** log theo environmentId, cleanupRunId, requestId, resource ID và reason code.

**Không nên coi scheduler “đã chạy đúng lịch” là đủ.** Chỉ số quan trọng hơn là môi trường hết hạn có được dọn hoàn toàn, đúng quyền và trong thời hạn mục tiêu hay không.

## 12. Dọn theo đồ thị tài nguyên, không dọn theo tên

Một preview có thể chứa tài nguyên **dedicated**, **shared**, **external** và **retained**. Controller nên có **resource inventory/graph** thay vì đoán tên resource bắt đầu bằng pr-217 rồi xóa tất cả.

~~~mermaid
flowchart TB
    ENV["Environment: orders-pr-217"]
    NS["Dedicated namespace / workloads"]
    DB["Dedicated PostgreSQL test DB"]
    DNS["Preview DNS / ingress"]
    IAM["Workload identity / grants"]
    VOL["PVC / storage"]
    OBS["Logs / test report references"]
    SHARED["Shared sandbox broker"]
    BACKUP["Retained backup / audit evidence"]

    ENV -->|"owns, delete"| NS
    ENV -->|"owns, delete theo policy"| DB
    ENV -->|"owns, remove"| DNS
    ENV -->|"owns, revoke"| IAM
    NS -->|"owns, check deletion"| VOL
    ENV -->|"references, retention policy"| OBS
    ENV -. "consumer binding only" .-> SHARED
    DB -. "retained only when authorized" .-> BACKUP
~~~

Một record tài nguyên nên lưu:

- **resourceRef**: provider, account/project, region, loại và ID duy nhất.
- **owner environment/team** và **shared/dedicated/retained** classification.
- **dependency edges**: tài nguyên nào tham chiếu tới tài nguyên nào.
- **creation request/workflow ID** để chống duplicate và phục hồi.
- **deletion action** được hỗ trợ, preconditions và trạng thái observed.
- **retention/backup constraints** cùng người có quyền quyết định.

### Quy tắc xóa resource dùng chung

Một shared broker có thể đang phục vụ cả PR #217 và #218. Khi #217 hết hạn, **chỉ thu hồi credentials, queue namespace hoặc consumer binding thuộc #217** nếu phù hợp, chứ không xóa broker. Việc xóa đối tượng dùng chung cần một quy trình riêng dựa trên **toàn bộ consumers và ownership**, không dựa trên thời điểm hết hạn của một preview.

## 13. Thứ tự cleanup: an toàn trước, sau đó tối ưu chi phí

Không có một thứ tự xóa bất biến cho mọi hệ thống, vì phụ thuộc có thể đảo chiều. Nhưng một quy trình có kiểm soát thường gồm:

1. **Freeze lifecycle intent:** lấy quyền xóa, ghi deletion reason và generation.
2. **Revalidate ownership:** xác minh môi trường, source PR, policy, shared bindings và dữ liệu.
3. **Ngăn truy cập mới:** đóng ingress/routing hoặc chuyển preview sang trang hết hạn; tránh tạo hành vi mới trong lúc dọn.
4. **Dừng workload/jobs:** kiểm tra đang có test quan trọng hoặc quy trình flush state theo contract.
5. **Thu hồi quyền:** revoke scoped tokens, IAM grants, sandbox credentials và truy cập dữ liệu phù hợp.
6. **Xác định retention:** lưu bằng chứng test/log/audit cần thiết theo chính sách ở nơi tách biệt.
7. **Xóa tài nguyên theo dependency:** compute/namespace, database, queues, PVC/storage, load balancer, IP, DNS, secret bindings... theo thứ tự an toàn từng provider.
8. **Kiểm chứng từ hệ thống nguồn:** query runtime/cloud/IaC inventory để xác nhận tài nguyên cần xóa đã không còn.
9. **Cập nhật quota/chi phí:** release quota reservations và ghi tài nguyên retained hợp lệ.
10. **Đóng lifecycle run:** trạng thái Deleted hoặc CleanupFailed, audit và thông báo owner.

### Vì sao không xóa database trước mọi thứ?

Một workload có thể cần đóng kết nối và flush dữ liệu test trước khi xóa database. Ngược lại, nếu workload không đáng tin, cần chặn network/identity trước để tránh nó tiếp tục thực thi. **Deletion plan phải dựa trên dependency graph, threat model và yêu cầu dữ liệu**, không áp một thứ tự cứng chung.

### “Đã gửi lệnh xóa” khác “đã dọn xong”

Cloud provider có thể trả Accepted nhưng resource đang ở trạng thái Deleting. DNS record có thể được xóa nhưng cache bên ngoài chưa hết hiệu lực. Một managed DB có thể có final snapshot/backup còn giữ. Kết luận Deleted cần dựa vào **hợp đồng xác minh phù hợp từng resource**, không chỉ HTTP 2xx.

## 14. Dữ liệu, backup, logs và bằng chứng sau khi hết hạn

Xóa compute không tự giải quyết retention. Có ít nhất bốn nhóm dữ liệu:

| Dữ liệu | Hướng xử lý thường phù hợp | Điều phải quyết định |
| --- | --- | --- |
| **Synthetic test DB** | Có thể xóa khi preview kết thúc. | Có cần giữ fixture definition hoặc migration log không? |
| **Dữ liệu có nguồn từ production đã được xử lý** | Theo chính sách dữ liệu, có thể cần xóa có kiểm chứng. | Phân loại, mục đích sử dụng, retention, khả năng tái nhận dạng. |
| **Build/test reports** | Có thể giữ kết quả liên kết với PR để review sau khi môi trường xóa. | Thời hạn, dữ liệu nhạy cảm và nơi lưu. |
| **Audit/security evidence** | Lưu theo quy định và trách nhiệm tổ chức. | Dữ liệu nào được phép giữ, ai truy cập, tính toàn vẹn. |
| **Cloud snapshots/backups** | Xóa, hết hạn hoặc giữ có lý do theo policy. | Chủ sở hữu, thời hạn, mã hóa và chi phí lưu giữ. |

**Không nên dùng TTL environment để lách nghĩa vụ lưu giữ hoặc xóa dữ liệu.** Nếu một bản backup cần giữ, nó phải được chuyển sang trạng thái **retained với owner và expiration riêng**; environment có thể kết thúc nhưng record chi phí/bảo mật của backup vẫn được quản lý.

Ngược lại, **không nên giữ toàn bộ database test vô thời hạn** chỉ để có khả năng debug. Có thể giữ schema/migration ID, test result và một bộ synthetic seed có thể tái tạo thay cho dữ liệu đang chạy.

### Không mặc định “xóa” là không thể khôi phục

Provider có thể dùng soft-delete, recovery window, eventual deletion hoặc snapshots. IDP phải mô tả hành vi thực tế và chính sách quyền truy cập trong thời gian chờ; nếu yêu cầu xóa dữ liệu có độ nhạy cao, cần xác minh đúng khả năng của dịch vụ nguồn.

## 15. Kubernetes, namespace và TTL: hiểu giới hạn của primitive

Kubernetes có công cụ hữu ích cho lifecycle, nhưng **không có nghĩa mọi namespace tự biến mất chỉ vì được gắn TTL label**.

### TTLAfterFinished khác TTL môi trường

Kubernetes cung cấp **TTL-after-finished controller** cho **Job đã hoàn tất** (với trường ttlSecondsAfterFinished). Nó **không phải cơ chế tự động xóa bất kỳ namespace hoặc môi trường preview nào**. Muốn TTL cho một namespace/environment, tổ chức cần controller, operator, workflow hoặc scheduler có logic kiểm quyền và cleanup phù hợp.

~~~yaml
# Ví dụ native Kubernetes: dọn Job sau khi đã hoàn tất.
# KHÔNG tự dọn namespace, DB, DNS hoặc môi trường preview.
apiVersion: batch/v1
kind: Job
metadata:
  name: integration-test-pr-217
  namespace: orders-pr-217
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: test
          image: example.org/testing/integration-runner:v1
          command: ["sh", "-c", "run-tests"]
~~~

Manifest minh họa cần được điều chỉnh theo registry, image và lệnh test có thật. Cơ chế TTL của Job không thay thế **environment expiration** hoặc kiểm chứng tài nguyên ngoài cluster.

### OwnerReferences và garbage collection

Kubernetes garbage collector có thể dọn các dependent objects theo **ownerReferences** phù hợp, nhưng có các giới hạn về scope, loại tài nguyên, finalizers và chính sách propagation. Không nên giả định xóa namespace luôn xóa mọi cloud resource, database managed hoặc đối tượng có finalizer đang bị kẹt.

### Namespace deletion và finalizers

Nếu namespace ở trạng thái **Terminating**, có thể có controller/finalizer chưa hoàn tất, APIService lỗi hoặc object bị kẹt. **Không nên tự động xóa finalizers bừa bãi** để lấy màu xanh trên dashboard: điều đó có thể bỏ qua cleanup cần thiết và để lại tài nguyên ngoài cluster. Cần kiểm tra owner controller, resource state và runbook khắc phục trước thao tác có tính phá hủy.

## 16. IaC, cloud và external resources: cleanup có trách nhiệm

Trong nhiều IDP, môi trường được cấp qua Terraform/OpenTofu, Pulumi, cloud API, operator hoặc managed service. Nếu workflow chỉ xóa Kubernetes namespace mà không đối soát **IaC state** và provider inventory, các resource bên ngoài sẽ tiếp tục tồn tại.

### Quy trình IaC an toàn

1. Gắn environment ID và owner vào **logical stack/state identity** ngay từ khi cấp.
2. Ghi resource IDs sau từng bước apply/provision.
3. Trước destroy, kiểm tra scope, owner, account/region và dependency.
4. Tạo **deletion plan** có thể quan sát; với resource chứa dữ liệu cần policy bổ sung.
5. Thực thi destroy/update bằng identity có quyền hẹp.
6. Kiểm tra state và resource provider; xử lý eventual consistency.
7. Ghi retained resources hợp lệ và các lỗi từng bước.
8. Release quota sau khi tài nguyên thuộc quota thực được đối soát.

### Tránh xóa bằng tìm kiếm tiền tố tên

Không được chạy logic kiểu “xóa mọi resource có tên bắt đầu bằng pr-217” nếu có thể trùng account, team hoặc region. Hãy dựa vào **provider resource ID + environment ownership** đã được ghi và kiểm chứng. Tên chỉ nên hỗ trợ chẩn đoán, không là bằng chứng duy nhất cho quyền xóa.

### Terraform state không phải toàn bộ sự thật

IaC state mô tả tài nguyên được quản lý theo state; resource có thể bị sửa tay hoặc tạo bởi controller khác. Vì vậy cần **reconcile desired state, state record và observed provider inventory**. Khi có drift, không xóa tài nguyên chưa xác minh owner chỉ để làm cleanup run “thành công”.

## 17. Idempotency và thất bại một phần khi dọn

Cloud/API có thể timeout hoặc trả lỗi sau khi đã thực hiện xóa. Worker có thể chết giữa bước revoke IAM và xóa database; sự kiện cleanup có thể đến nhiều lần. Đó là lý do **cleanup phải là workflow có trạng thái**, không là một chuỗi lệnh vô trạng thái.

| Tình huống | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Delete API timeout | Không biết resource đã xóa chưa. | Tra cứu observed state bằng resource ID trước khi gọi lại. |
| Namespace đã xóa, DB còn tồn tại | Tưởng cleanup xong, chi phí vẫn phát sinh. | Resource-level conditions, CleanupFailed và retry. |
| Hai cleanup workers cùng xử lý | Đụng trạng thái, release quota hai lần. | Claim/fencing và thao tác idempotent. |
| Resource đã không tồn tại | Delete trả NotFound. | Có thể coi đạt điều kiện xóa sau khi xác minh đúng identity/scope. |
| Provider rate limit | Bão request xóa, mất ổn định. | Exponential backoff, jitter, concurrency caps. |
| API provider lỗi dài | Resource ở trạng thái pending nhiều giờ. | Alert, runbook, retry budget và owner escalation. |
| Cleanup gặp shared resource | Xóa nhầm consumer khác. | Dependency/ownership validation và policies riêng. |
| Backup bắt buộc còn giữ | Báo “orphan” sai hoặc cố xóa sai chính sách. | Ghi retained asset với owner và TTL/retention riêng. |
| Credential đã bị thu hồi nhưng bước xóa cần nó | Cleanup không có quyền hoàn tất. | Dùng controller identity riêng, có quyền giới hạn để dọn. |

### Trạng thái theo từng resource

Một cleanup run có thể ghi:

~~~json
{
  "cleanupRunId": "cleanup-217-01",
  "environmentId": "orders-pr-217",
  "status": "cleanup_failed",
  "deletionReason": "lease_expired",
  "leaseGeneration": 4,
  "resources": [
    {"ref": "k8s:namespace/orders-pr-217", "status": "deleted"},
    {"ref": "cloud:db/db-217", "status": "deleting"},
    {"ref": "dns:record/pr-217", "status": "deleted"},
    {"ref": "iam:identity/preview-217", "status": "revoked"}
  ],
  "quotaReleased": false,
  "retryable": true,
  "supportRef": "team-platform"
}
~~~

Các giá trị chỉ là ví dụ. **Không được đánh dấu Deleted khi DB vẫn Deleting** và chưa đạt tiêu chí xác minh, trừ khi hợp đồng cụ thể công bố cách quản lý trạng thái pending và tiếp tục đối soát sau đó.

## 18. Tránh race giữa gia hạn, xóa và tái tạo môi trường

Không chỉ có race Extend/Delete. Người dùng có thể reopen PR khi cleanup đang chạy, hoặc request tạo mới với cùng environment ID ngay sau khi xóa.

### Những tình huống phải quyết định

1. **PR đóng rồi mở lại trước khi DeletePending:** có cho giữ lease cũ hay yêu cầu mới?
2. **PR mở lại khi một database đang bị xóa:** có tạo lại tài nguyên mới không, có thay ID không?
3. **Cùng một environment ID được cấp lại:** resource ID cũ, URL cũ và credentials có thể đang ở trạng thái thu hồi.
4. **Extension request chạy cùng cleanup worker:** thao tác nào thắng theo generation/policy?
5. **Delete requested bằng một actor, sau đó owner đổi team:** quyền của quyết định trước được xử lý thế nào?

### Một thiết kế an toàn

- Tách **logical environment ID** khỏi **incarnation/generation** của lần cấp cụ thể.
- Một environment đã vào giai đoạn cleanup không thể bị hồi sinh bằng cách sửa expiresAt; muốn sử dụng lại cần **create new incarnation** khi policy cho phép.
- Dùng fencing token/generation để ngăn worker cũ ghi đè trạng thái môi trường mới.
- URL, DNS, credentials và resource identity phải được đối soát với incarnation đúng.
- Nếu Delete đã qua điểm không thể đảo ngược, API Extend phải trả **conflict** rõ, không báo thành công.

Điều này đặc biệt quan trọng nếu người dùng có thể bấm “Recreate preview” ngay sau khi PR cũ được đóng và mở lại.

## 19. Pause, scale-to-zero hay delete?

Không phải lúc nào **delete ngay** cũng là lựa chọn phù hợp. Với preview có người review theo lịch, tạm dừng compute rồi đánh thức có thể tiết kiệm thời gian tạo lại; nhưng còn storage, database, ingress hoặc quyền cần được quản lý.

| Lựa chọn | Khi phù hợp | Điều còn phải chịu trách nhiệm |
| --- | --- | --- |
| **Pause/suspend** | Môi trường còn lease, dự kiến sử dụng lại sớm. | Resource và secrets còn tồn tại; phải quản lý quyền, chi phí, dữ liệu. |
| **Scale-to-zero** | Workload có thể khởi động lại nhanh mà không mất state cần thiết. | Database, storage, load balancer và cold-start có thể còn chi phí. |
| **Delete + recreate** | Environment có thể tái tạo bằng template, artifact và synthetic fixtures. | Thời gian cấp lại và bằng chứng review/test cần lưu. |
| **Archive selected evidence** | Cần giữ kết quả test và audit nhưng không cần runtime. | Retention, access control và owner của bằng chứng. |
| **Retain by exception** | UAT/demo hoặc kiểm chứng có lý do rõ, giới hạn. | Phê duyệt, ngân sách, ngày hết hạn mới, recheck policy. |

**Idle không phải tín hiệu đơn giản.** Không có HTTP request không chứng minh môi trường nhàn rỗi: CI job có thể chạy nền, long polling có thể diễn ra hoặc reviewer đang phân tích log. Nếu dùng idle detection, phải định nghĩa tín hiệu và ngoại lệ có thể kiểm chứng.

### Không cho pause thay thế chính sách expiration

Môi trường ở trạng thái Paused vẫn cần **expiresAt và max lifetime**. Nếu chỉ scale-to-zero mà không bao giờ xóa resource bên ngoài, chi phí và rủi ro vẫn tích lũy.

## 20. Thông báo trước hạn và trải nghiệm người dùng

Một nền tảng có thể dọn rất hiệu quả nhưng vẫn gây khó chịu nếu developer đột nhiên mất môi trường đúng lúc demo. TTL là **hợp đồng sản phẩm với người dùng**, không chỉ cơ chế tiết kiệm.

### Những thông tin nên hiển thị

| Trạng thái | Điều người dùng nên biết |
| --- | --- |
| **Ready** | Còn bao lâu, hết hạn khi nào, owner, chi phí/quota và có thể gia hạn không. |
| **Expiring soon** | Mốc cảnh báo, tác động, nút Extend nếu được phép và policy max lifetime. |
| **Extended** | Thời điểm mới, ai gia hạn, lý do nếu cần và giới hạn còn lại. |
| **DeletePending** | Vì sao bị thu hồi, có thể hủy yêu cầu không, mốc kiểm tra cuối. |
| **Deleting** | Bước đang làm, resource còn chờ, cách xem logs/cleanup run. |
| **CleanupFailed** | Resource nào chưa thu hồi, ai xử lý và dữ liệu còn tồn tại ở đâu. |
| **Deleted** | Đã xong, bằng chứng cần thiết còn ở đâu và quota đã được giải phóng chưa. |

### Các kênh

Thông báo có thể đi qua portal, PR comment/status check, CLI, email hoặc chat theo lựa chọn tổ chức. Tránh spam: gửi theo các mốc có ý nghĩa, gộp thông tin và không công bố dữ liệu nhạy cảm vào kênh công khai.

**Cảnh báo chưa chắc bảo đảm được đọc.** Với resource rủi ro cao hoặc có dữ liệu cần giữ, chính sách có thể yêu cầu xác nhận/approval trước thao tác không thể đảo ngược; với sandbox synthetic tiêu chuẩn, có thể dọn tự động theo TTL đã công bố mà không cần người phản hồi.

## 21. Quyền, kiểm toán và ranh giới bảo mật

Người được quyền deploy preview chưa chắc được xóa resource dùng chung, gia hạn vô hạn hoặc giữ dữ liệu quá thời hạn cho phép.

### Quyết định quyền theo hành động

Một phép kiểm tra điển hình có dạng:

> **actor × action × environment instance × owner × resource/data scope × policy context**

| Hành động | Kiểm soát chính |
| --- | --- |
| **Create** | Owner team, môi trường, quota, data policy, target. |
| **Extend lease** | Actor có quyền, max lifetime, budget, reason và version. |
| **Pause/resume** | Tài nguyên/profile hỗ trợ, quyền, state và rủi ro dữ liệu. |
| **Request delete** | Quyền phá hủy, dependency, data retention và owner. |
| **Force cleanup** | Quyền khẩn cấp được quản trị, approval và audit thích hợp. |
| **View logs/evidence** | Phân quyền xem, bảo vệ dữ liệu nhạy cảm và cross-team isolation. |

### Identity của controller khác identity của developer

Developer gửi yêu cầu bằng danh tính cá nhân hoặc automation hợp lệ; controller thực thi bằng **machine identity** có quyền tối thiểu theo environment/target. Không nên để UI dùng tài khoản cloud admin chung cho tất cả yêu cầu. Mọi hành động cần audit actor, policy decision, request ID, controller execution ID và resource references.

### Khi có sự cố bảo mật

Nếu một preview có code chưa được tin cậy làm lộ token hoặc truy cập tài nguyên không được phép, đội bảo mật có thể cần **ngắt mạng/thu hồi identity khẩn cấp**, đồng thời giữ một số bằng chứng phục vụ điều tra. Trong trường hợp ấy, quy trình bảo mật và legal hold được phê duyệt có thể thay đổi thứ tự cleanup; không nên xóa hết log theo TTL thông thường khi cần bằng chứng hợp pháp.

## 22. Đo thành công: tự động dọn đúng không chỉ là tỷ lệ Delete thành công

KPI phải đánh giá đồng thời **chi phí/capacity**, **an toàn**, **trải nghiệm developer** và **độ tin cậy workflow**.

| Chỉ số | Định nghĩa tham khảo | Lưu ý |
| --- | --- | --- |
| **Expired environment coverage** | Tỷ lệ môi trường tạm có owner, expiresAt và policy hợp lệ. | Phân nhóm theo profile và tuổi đời. |
| **Cleanup timeliness** | Tỷ lệ môi trường đến hạn được xác minh dọn trong deadline. | Không chỉ đếm lệnh delete đã gửi. |
| **Cleanup completeness** | Tỷ lệ cleanup runs không còn resource cần xóa, hoặc retained có owner hợp lệ. | Đối soát cloud resources ngoài runtime. |
| **Cleanup failure rate** | Tỷ lệ run chuyển CleanupFailed và nguyên nhân. | Phân biệt provider lỗi, quyền và dependency. |
| **Time to cleanup verified** | p50/p90 từ trigger hợp lệ đến Verified Deleted. | Tách queue, grace, provider wait, retry. |
| **Orphan resource rate** | Resource không gắn owner/environment/lifecycle hợp lệ. | Không tính retained resource hợp lệ là orphan. |
| **Quota recovery latency** | Thời gian từ cleanup verified tới khi quota availability phản ánh đúng. | Tránh slot không được trả hoặc trả quá sớm. |
| **Extension conflict rate** | Tỷ lệ gia hạn thất bại do race, quyền hoặc policy. | Hỗ trợ cải thiện UX và concurrency. |
| **Accidental deletion incidents** | Các lần xóa nhầm hoặc mất dữ liệu/tác vụ đang cần. | Chỉ số an toàn quan trọng, cần điều tra từng sự cố. |
| **Expired-resource spend** | Chi phí tài nguyên quá hạn ngoài retention hợp lệ. | Billing có thể trễ; cần phương pháp phân bổ. |
| **Developer DX** | Người dùng có tìm được expiry, gia hạn hoặc hiểu lỗi nhanh không? | Kết hợp telemetry và phỏng vấn. |

### Ví dụ công thức

Nếu trong một tuần có **120 môi trường tới hạn xóa**, **111 môi trường** được xác minh cleanup trong thời hạn mục tiêu thì:

\[
\text{Cleanup timeliness}
=\frac{111}{120}\times100\%=92{,}5\%
\]

Chín môi trường còn lại phải được phân loại: provider timeout, resource retained hợp lệ nhưng chưa chuyển trạng thái đúng, lỗi quyền, hoặc mất event. **Không được coi 111 namespace xóa thành công là 111 môi trường sạch** nếu database, storage hoặc IAM còn tồn tại.

### Tách số liệu về giá trị và chi phí

Một policy TTL quá ngắn có thể giảm expired-resource spend nhưng làm reviewer phải tạo lại môi trường nhiều lần, mất dữ liệu kiểm thử và tăng thời gian chờ. Ngược lại, TTL quá dài giảm số lần tạo lại nhưng tăng chi phí và rủi ro. Nên xem cùng lúc:

- Tỷ lệ môi trường được mở/dùng thực sự.
- Thời gian sử dụng sau lần Ready.
- Số lần gia hạn hợp lệ và lý do.
- Chi phí per useful preview-hour hoặc per successful review.
- Thời gian tái tạo khi đã xóa.
- Số incident liên quan xóa nhầm và dữ liệu.

Không tối ưu một chỉ số tài chính đơn lẻ bằng cách làm giảm chất lượng công việc phát triển.

## 23. Ownership và quy trình hỗ trợ khi cleanup lỗi

Khi một môi trường không được dọn xong, ai xử lý? Trả lời “DevOps” không đủ nếu resource nằm ở nhiều hệ thống.

| Thành phần | Chủ thể thường chịu trách nhiệm | Cần có trong runbook |
| --- | --- | --- |
| **Environment registry/lease API** | Platform product/capability owner. | Query state, generation, expired policy, request history. |
| **Provisioning/cleanup workflow** | Platform engineering. | Run ID, retries, resource graph, idempotency. |
| **Kubernetes/runtime resources** | Runtime/platform owner. | Namespace, finalizers, controllers, quota. |
| **Managed database/cloud** | Resource provisioning/infra owner. | Provider IDs, account/region, snapshots, deletion state. |
| **Data retention** | Application/data owner với security/compliance. | Quyền giữ/xóa, backup, bằng chứng và phương án phục hồi. |
| **IAM/secrets/network** | Identity/security/network owners theo hợp đồng. | Revoke access, audit, nguy cơ còn quyền. |
| **Billing và quota** | Platform/cost governance. | Unallocated spend, reservations, recovery. |
| **Application/test state** | Developer/service owner. | Các test cần giữ, fixture, artifact và tác động xóa. |

**Có thể nhiều vai trò cùng thuộc một đội**, nhưng dữ liệu về owner và escalation phải được gắn với capability/resource trong catalog hoặc tài liệu vận hành. Nếu resource không biết owner, không nên để một cleanup script tự đoán từ tên rồi xóa.

### Một runbook xử lý cleanup stuck

1. Xem environment ID, cleanupRunId, deletion reason và lease generation.
2. Xác nhận hành động có quyền; kiểm tra có extension hoặc reopen hợp lệ vừa xảy ra không.
3. Liệt kê resource graph và trạng thái từng tài nguyên ở nguồn.
4. Kiểm tra resource có shared consumers, backups hoặc retention constraints không.
5. Kiểm tra provider errors, permissions, rate limits, finalizers và IaC drift.
6. Chọn retry an toàn, sửa dependency hoặc escalated manual action có audit.
7. Xác minh resource cuối cùng không còn tồn tại hoặc đã được giữ có quản trị.
8. Đối soát quota, inventory và chi phí; ghi postmortem nếu có lỗi hệ thống.

**Không “giải quyết” CleanupFailed bằng cách sửa tay status thành Deleted** nếu resource vẫn còn và không có bằng chứng.

## 24. Tình huống xuyên suốt: PR #217 bị đóng, webhook thất lạc

Giả sử preview **orders-pr-217** được tạo lúc 09:00 ngày 1/12 (UTC) với TTL 24 giờ. Nó có namespace, PostgreSQL thử nghiệm, ingress/DNS, service account, volume, logs và một binding tới shared sandbox broker. PR bị đóng lúc 16:00 nhưng webhook bị mất.

### Cấu hình ban đầu

~~~yaml
# Một record environment minh họa; không phải schema sản phẩm cụ thể.
environmentId: orders-pr-217
serviceId: orders-api
ownerTeamId: team-checkout
environmentClass: testing
profile: pr-preview-small
source:
  repositoryId: repo-9821
  proposalId: 217
lease:
  policyRef: pr-preview-small/v1
  generation: 4
  readyAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-02T09:00:00Z"
  maxExpiresAt: "2026-12-08T09:00:00Z"
resourceRefs:
  - ref: "k8s:namespace/orders-pr-217"
    ownership: dedicated
  - ref: "cloud:postgres/db-217"
    ownership: dedicated
  - ref: "dns:record/pr-217"
    ownership: dedicated
  - ref: "iam:identity/preview-217"
    ownership: dedicated
  - ref: "broker:sandbox-shared"
    ownership: shared-binding
~~~

### Cách hệ thống đúng hoạt động

1. **Khi PR đóng:** nếu webhook được nhận, controller xác minh trạng thái ở SCM và ghi yêu cầu cleanup sớm theo policy.
2. **Khi webhook mất:** reconciler định kỳ phát hiện PR đã đóng và tạo cùng một quyết định idempotent, không tạo hai cleanup runs độc lập.
3. **Trước xóa:** kiểm lease generation, owner, rủi ro dữ liệu và shared broker binding.
4. **Trong cleanup:** chặn ingress, thu hồi identity, dừng workload, xóa tài nguyên dedicated theo dependency; chỉ xóa binding tới broker dùng chung.
5. **Khi database trả Deleting:** môi trường vẫn ở trạng thái Deleting/Reconciling; chưa trả quota nếu resource còn tính trong phân bổ.
6. **Sau xác minh:** namespace, DB, DNS, identity và volumes đã được đối soát; report/log được giữ hoặc xóa theo policy riêng; quota giải phóng đúng.
7. **Nếu API cloud lỗi:** lưu CleanupFailed, retry với backoff và cảnh báo platform owner khi vượt ngưỡng.

### Nếu developer bấm Extend trong lúc xóa?

- Nếu cleanup chưa claim và lease còn gia hạn được, request Extend có thể thắng qua generation update.
- Nếu controller đã claim DeletePending hoặc bắt đầu xóa dữ liệu, API Extend phải báo conflict/không còn gia hạn được.
- Nếu cần preview sau đó, tạo **incarnation mới** theo policy, không hồi sinh resource dở dang.

Các mốc thời gian chỉ phục vụ bài học. Một hệ thống thực phải định nghĩa chính xác khi nào grace áp dụng và hành động nào được ưu tiên khi PR close xảy ra trước TTL.

## 25. Đề xuất quy trình pilot cho IDP

Tổ chức không cần xây bộ điều phối nhiều cloud phức tạp ngay ngày đầu. Một **pilot nhỏ** có thể dùng một class preview với owner, TTL và resource inventory rõ.

### Giai đoạn 1 — Khám phá và baseline

- Chọn nhóm đang tạo nhiều preview/test environments.
- Đo môi trường tồn tại trung bình bao lâu, thời gian thật sự được sử dụng, chi phí bỏ quên, số ticket cleanup và lỗi quyền.
- Xác định các loại resource được tạo ngoài Kubernetes, cơ chế retention và owner.
- Ghi yêu cầu về thông báo, gia hạn và thời gian xem lại test evidence.

### Giai đoạn 2 — Policy và contract

- Chọn một profile có dữ liệu synthetic, quota nhỏ và TTL phù hợp.
- Định nghĩa createdAt/readyAt, expiresAt, max lifetime, grace và điều kiện gia hạn.
- Gắn ownerTeamId, stable environmentId, resourceRefs và policy version.
- Công bố status, error codes, cách dùng API/CLI/portal và support.

### Giai đoạn 3 — Cleanup workflow và bảo vệ

- Tích hợp PR events và timer; có reconciliation dự phòng.
- Tạo deletion plan theo resource ownership; ngăn xóa shared resource.
- Kiểm thử IAM/secret revocation, cloud resources và retained data.
- Thử idempotency, timeout, provider rate limits và lease-extension race.

### Giai đoạn 4 — Thử với người dùng

- Chạy trên một nhóm pilot, cho họ gia hạn/xóa và xem trạng thái thực.
- Ghi lại việc môi trường có bị xóa bất ngờ, hoặc bị giữ lâu quá không.
- Theo dõi cleanup completeness, resource leaks và quota recovery latency.
- Cải thiện policy/UX theo nhu cầu thật, không chỉ tối ưu số lần delete.

### Giai đoạn 5 — Mở rộng có kiểm soát

- Bổ sung profiles cho developer sandbox, loadtest hoặc demo khi có đủ bằng chứng.
- Quản lý nhiều runtime/cloud với adapters có owner và tests.
- Tích hợp catalog, cost reporting, audit và policy-as-code.
- Đánh giá lại fairness, capacity, mức hỗ trợ và chi phí vận hành nền tảng.

~~~mermaid
flowchart LR
    DISC["Quan sát thời gian sử dụng thật"]
    POL["TTL/lease + policy + owner"]
    IMPL["Create, extend, expire, cleanup workflow"]
    TEST["Thử race, lost event, shared resource, provider errors"]
    PILOT["Developer pilot + DX feedback"]
    MEASURE["Cleanup correctness, cost, quota, safety"]
    DECIDE{"Đủ bằng chứng mở rộng?"}
    GROW["Mở thêm profiles và teams"]
    FIX["Sửa contract và giảm rủi ro"]
    DISC --> POL --> IMPL --> TEST --> PILOT --> MEASURE --> DECIDE
    DECIDE -->|"Có"| GROW
    DECIDE -->|"Chưa"| FIX
    FIX -. "lặp lại" .-> POL
~~~

## 26. Những anti-pattern cần tránh

| Anti-pattern | Tại sao nguy hiểm | Thiết kế thay thế |
| --- | --- | --- |
| **Tạo được nhưng không có TTL.** | Môi trường và chi phí tăng vô hạn. | Lease có owner và expiration từ lúc tạo. |
| **Gắn label TTL là tự dọn xong.** | Không có controller hoặc không bao phủ resource ngoài cluster. | Lifecycle controller + inventory/reconciliation. |
| **Chỉ dựa vào PR close webhook.** | Event có thể mất, lặp hoặc sai thứ tự. | Event-driven trigger kết hợp periodic reconciliation. |
| **Xóa namespace rồi báo Deleted.** | DB, IP, volumes, credentials có thể còn. | Resource graph và verification từ provider. |
| **Xóa tất cả resource có tên bắt đầu bằng PR ID.** | Trùng tên hoặc xóa shared resource. | Stable provider IDs, ownership và dependency validation. |
| **Thời hạn sửa trực tiếp trên resource metadata.** | Mất authorization/audit và tạo nhiều nguồn sự thật. | ExtendLease API có generation và policy. |
| **Gia hạn vô hạn bằng nút Renew.** | Preview trở thành môi trường lâu dài không được vận hành. | Max lifetime, budget, owner và approval ngoại lệ. |
| **Chỉ đếm lần mở URL để phát hiện idle.** | Test nền bị ngắt hoặc môi trường được xem nhưng không có HTTP traffic. | Tín hiệu idle có hợp đồng, cảnh báo và grace. |
| **Tự xóa mọi dữ liệu khi TTL hết.** | Vi phạm retention hoặc mất bằng chứng cần thiết. | Tách workload lifetime và data retention. |
| **Luôn giữ snapshot “để phòng khi cần”.** | Chi phí và rủi ro dữ liệu tích lũy. | Retention policy, owner và thời hạn riêng. |
| **Tự retry create/delete vô điều kiện.** | Resource trùng hoặc xóa sai khi provider timeout. | Idempotency, state tracking và read-before-retry. |
| **Release quota ngay khi DeletePending.** | Tài nguyên cũ vẫn sống, tổng phân bổ bị vượt. | Quota reconciliation sau verified cleanup. |
| **Chuyển sang Deleted để xóa cảnh báo lỗi.** | Che resource leak và làm sai báo cáo. | CleanupFailed, escalation và bằng chứng. |
| **Một TTL cho mọi class.** | Xóa sớm demo/UAT hoặc giữ lâu preview không dùng. | Policy profiles theo mục đích và rủi ro. |
| **Không có người vận hành cleanup.** | Workflow kẹt, không ai xử lý provider edge cases. | Capability owner, runbook và SLO phù hợp. |
| **Tối ưu chi phí bất chấp DX.** | Developer liên tục recreate, mất test state và mất thời gian. | Đo cả usable preview time, cost và feedback. |

## 27. Bài tập tình huống: hàng trăm môi trường tạm và quota bị kẹt

Một công ty có sáu nhóm backend, mỗi ngày mở nhiều PR. IDP đã hỗ trợ tạo preview với namespace, PostgreSQL managed, DNS và identity. Mỗi preview được đặt TTL 48 giờ bằng annotation trên namespace, trong khi script dọn chỉ tìm namespace quá hạn rồi chạy delete. Công ty gặp các vấn đề sau:

- Có 150 namespaces vừa bị xóa nhưng cloud billing vẫn ghi nhận nhiều database, IP và snapshots.
- Một PR được merge nhưng webhook không đến; preview tiếp tục chạy thêm nhiều ngày.
- Developer gia hạn từ portal nhưng cleanup job đồng thời đã bắt đầu, dẫn đến thông báo “extended” dù namespace bị xóa.
- Một test suite đang chạy nền bị coi là idle và bị dừng giữa chừng.
- Một shared broker bị xóa vì tên của nó chứa PR ID, ảnh hưởng hai môi trường khác.
- Quota ledger trả slot ngay khi gửi delete, trong lúc managed database vẫn ở trạng thái Deleting.
- Security team yêu cầu giữ một số evidence liên quan incident, nhưng script xóa cả log và backup.

### Nhiệm vụ

1. **Mô hình dữ liệu:** xác định environmentId, ownerTeamId, source PR, resourceRefs, ownership, policy version, expiresAt, generation và cleanupRunId cần có.
2. **Chính sách thời gian:** phân biệt TTL từ Ready, idle timeout, grace, max lifetime, PR-close trigger và retention của evidence.
3. **Race condition:** thiết kế ExtendLease và cleanup claim để không vừa gia hạn thành công vừa xóa cùng incarnation.
4. **Khả năng chống mất sự kiện:** kết hợp SCM webhook và periodic reconciler ra sao?
5. **Đồ thị tài nguyên:** phân loại namespace, DB, DNS, IAM, snapshots và shared broker thành delete/retained/shared-binding.
6. **Thứ tự xóa:** cần đóng ingress, revoke identity, dừng jobs, giữ evidence, xóa resource và xác minh theo bước nào?
7. **Partial failure:** khi database trả Deleting quá lâu, controller báo trạng thái gì, retry/escalate ra sao?
8. **Quota:** khi nào reservation/allocation được giải phóng để không vượt hạn mức thực tế?
9. **Idle detection:** làm sao tránh giết test suite chạy nền dù không có HTTP requests?
10. **Đo lường:** chọn metric cho cleanup timeliness, completeness, accidental deletion, expired spend và developer satisfaction.
11. **Ownership:** phân định platform team, security, data owner, infra/cloud và developer khi cần can thiệp thủ công.
12. **Phát hành pilot:** nêu các failure tests bắt buộc trước khi mở auto-cleanup cho nhiều team.

### Hướng giải quyết tham khảo

Nên tách **environment registry có thẩm quyền** khỏi namespace annotation; mỗi environment có lease generation, owner và resource graph. Lifecycle controller xác minh TTL/PR state, giành quyền delete atomically và thực hiện workflow theo dependency. Shared broker chỉ được gỡ binding; evidence/backup được giữ khi có retention hợp lệ với owner riêng. Cleanup run giữ trạng thái Deleting/CleanupFailed cho đến khi provider xác nhận. Quota được đối soát cùng inventory; webhook được bổ sung bằng periodic reconciliation. Developer có thông báo trước hạn, ExtendLease theo policy và đường hỗ trợ khi gặp conflict.

**Không có thời hạn TTL tối ưu chung cho tất cả.** Thiết kế cần căn cứ vào thời gian sử dụng thực, khả năng tái tạo, dữ liệu, chi phí và rủi ro.

## 28. Checklist triển khai trước khi bật tự động cleanup

### Hợp đồng và dữ liệu

- [ ] Environment ID và owner ổn định, có resource inventory và quan hệ shared/dedicated.
- [ ] Định nghĩa rõ mốc TTL, expiresAt, max lifetime, grace và retention.
- [ ] Có policy profile/version, quota và audit theo resource/environment.
- [ ] Tạo, xem, gia hạn, dừng và xóa được qua API có kiểm quyền.

### Race, automation và độ tin cậy

- [ ] Extend và Delete có generation/claim an toàn khi đồng thời.
- [ ] SCM webhook được xác minh và có reconciliation dự phòng.
- [ ] Cleanup có idempotency, retry/backoff, state persistence và failure escalation.
- [ ] Resource-level verification kiểm tra cả cloud DB, LB, DNS, secrets và storage.
- [ ] Không tự xóa shared resource khi còn consumers; retained data có owner/expiry riêng.
- [ ] Quota chỉ release theo policy khi resource được xác minh dọn hoặc phân loại giữ hợp lệ.

### Bảo mật và trải nghiệm

- [ ] Quyền gia hạn/xóa tách với quyền deploy; machine identity được giới hạn.
- [ ] Có cơ chế giữ evidence khi incident/legal/security policy yêu cầu.
- [ ] Người dùng biết expiresAt, có thông báo, gia hạn và xem trạng thái cleanup.
- [ ] Tính cả compute, managed services, storage, logs và network trong báo cáo chi phí.
- [ ] Có runbook, support owner, metrics và bài kiểm thử xóa nhầm.

Nếu chưa thỏa các điều kiện an toàn, có thể bắt đầu bằng **report-only mode**: phát hiện môi trường quá hạn, gắn owner, đề xuất cleanup và kiểm chứng mapping trước khi tự động xóa tài nguyên thật. Sau đó mở auto-cleanup cho một profile synthetic ít rủi ro, rồi mở rộng theo bằng chứng.

## 29. Ghi nhớ

- **TTL là hợp đồng sử dụng**, không chỉ annotation hoặc cron schedule; cần owner, expiresAt, policy version, max lifetime và điều kiện gia hạn rõ ràng.
- **Không đánh đồng environment lifetime với data retention.** Workload có thể bị xóa trong khi một phần bằng chứng cần giữ hợp lệ, có owner và thời hạn riêng.
- **Tự động cleanup phải đa nguồn và có đối soát:** PR/webhook, timer và owner request đều có thể kích hoạt; reconciler xử lý sự kiện mất hoặc trạng thái drift.
- **Dọn theo đồ thị tài nguyên và quyền sở hữu**, không theo tiền tố tên hay namespace đơn lẻ. Shared resource không được xóa vì một consumer hết hạn.
- **Gia hạn và xóa phải chống race** bằng generation/claim/fencing hoặc cơ chế giao dịch tương đương; không báo gia hạn thành công khi xóa đã bước vào giai đoạn không thể đảo ngược.
- **Đã gửi Delete chưa phải Deleted.** Cần xác minh provider/resource state, xử lý partial failures, retry an toàn và ghi CleanupFailed khi còn phần chưa dọn.
- **Quota, IAM, DNS, backups và billing cần đối soát** theo kết quả cleanup thực. Release quota quá sớm có thể gây vượt hạn mức hoặc che tài nguyên mồ côi.
- **Pause/scale-to-zero không thay thế expiration.** Dữ liệu, storage, network và quyền có thể tiếp tục tồn tại hoặc phát sinh chi phí.
- **IDP là sản phẩm nội bộ:** thông báo trước hạn, gia hạn theo quyền, trạng thái minh bạch, hỗ trợ và đo DX quan trọng ngang với tiết kiệm chi phí.

**Câu hỏi tự ôn tập:** Một PR preview đã hết TTL, developer vừa yêu cầu gia hạn, cloud database đang ở trạng thái Deleting và bản backup phải giữ để điều tra sự cố. Hãy mô tả **thứ tự kiểm tra lease/policy, xử lý race, thu hồi quyền, phân loại dữ liệu, trạng thái cleanup, quota và thông báo owner** để không vừa báo gia hạn thành công vừa phá hủy môi trường, đồng thời không giữ tài nguyên mồ côi vô hạn.
