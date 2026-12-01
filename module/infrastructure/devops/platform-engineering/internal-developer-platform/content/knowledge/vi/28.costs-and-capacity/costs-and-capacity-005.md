# Phát hiện môi trường tạm quá hạn và tài nguyên không còn sử dụng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Môi trường development, test, preview, review app và sandbox thường được tạo nhanh để phục vụ một nhánh code, pull request, thử nghiệm hoặc workshop. Những môi trường này hữu ích khi tồn tại đúng thời gian cần thiết; nếu bị bỏ quên, chúng tiếp tục tiêu thụ compute, storage, database, IP, load balancer và quota.

IDP cần phát hiện hai tình huống có liên quan nhưng không giống nhau. **Môi trường tạm quá hạn** đã vượt thời điểm hết hạn hoặc TTL được công bố. **Tài nguyên không còn sử dụng** có dấu hiệu không tạo ra giá trị trong một khoảng thời gian, dù có thể chưa được gắn TTL. Một môi trường vẫn có traffic thấp nhưng còn phục vụ một thử nghiệm dài ngày; một volume có thể không tạo I/O trong nhiều tuần nhưng đang giữ dữ liệu cần thiết. Vì vậy, detection phải kết hợp metadata, activity signals, ownership, dependency và chính sách rủi ro trước khi hành động.

Mục tiêu là giảm chi phí và giải phóng capacity mà không xóa nhầm workload, dữ liệu hoặc dependency còn cần thiết. Quy trình nên có thể giải thích, thông báo cho owner, hỗ trợ exception, thực hiện cleanup theo giai đoạn và xác minh kết quả.

## 1. Phân biệt môi trường quá hạn và tài nguyên idle

Hai khái niệm này nên được theo dõi bằng các quy tắc riêng:

- **Expired environment:** môi trường có thời hạn hoặc TTL và thời điểm hiện tại đã vượt `expiresAt`.
- **Idle environment:** môi trường chưa hết hạn nhưng có các tín hiệu hoạt động thấp hơn ngưỡng trong một khoảng thời gian.
- **Unused resource:** tài nguyên riêng lẻ không có activity hoặc consumer hợp lệ được quan sát trong thời gian đủ dài.
- **Orphaned resource:** tài nguyên không có owner hoặc không còn liên kết tới service/environment hợp lệ.
- **Abandoned resource:** tài nguyên được tạo cho một mục đích tạm thời nhưng không còn owner theo dõi hoặc workflow gốc đã kết thúc.

Một tài nguyên có thể thuộc nhiều nhóm. Ví dụ, namespace preview đã quá hạn, không có traffic và không còn gắn với pull request nào. Ngược lại, một database staging vẫn có thể idle trong cuối tuần nhưng cần giữ để kiểm thử vào đầu tuần sau.

| Trạng thái | Bằng chứng chính | Hành động ban đầu |
|---|---|---|
| Active | Owner hợp lệ, activity hoặc workload đang phục vụ | Giữ nguyên, tiếp tục quan sát |
| Expiring soon | Gần tới `expiresAt` | Thông báo và nhắc gia hạn hoặc xóa |
| Expired | Vượt TTL đã công bố | Bắt đầu grace period và kiểm tra dependency |
| Idle candidate | Activity thấp theo ngưỡng | Đánh giá thêm metadata, lịch sử và owner |
| Orphan candidate | Thiếu owner hoặc liên kết catalog | Tìm owner và xác minh trước khi cleanup |
| Quarantined | Đã cảnh báo và tạm ngừng một phần chức năng theo policy | Chờ xác nhận hoặc cleanup |
| Decommissioned | Cleanup và verification đã hoàn tất | Lưu metadata audit theo retention |

Không nên coi `idle`, `expired` và `orphaned` là cùng một trạng thái. Mỗi trạng thái có mức bằng chứng và mức chắc chắn khác nhau.

## 2. Đăng ký ownership và metadata ngay khi cấp phát

Detection hiệu quả bắt đầu từ lúc resource được tạo. Nếu IDP không ghi nhận resource thuộc service nào, team nào, mục đích gì và hết hạn khi nào, việc tìm owner sau vài tháng sẽ tốn kém và dễ dẫn tới xóa nhầm.

### Metadata tối thiểu

Mỗi môi trường tạm hoặc tài nguyên có thể quản lý nên có:

- `resourceId`: định danh ổn định của resource.
- `serviceId` và `environmentId`: quan hệ trong service catalog.
- `ownerTeam` và `ownerPrincipal`: nhóm và người chịu trách nhiệm.
- `purpose`: pull request, branch, experiment, demo, test run hoặc workshop.
- `createdAt`, `lastActivityAt` và `expiresAt`.
- `ttlPolicy` hoặc `lifecycleProfile` đã áp dụng.
- `costCenter`, `project` hoặc budget owner nếu có.
- `dependencyRefs`: resource liên quan cần đánh giá cùng nhau.
- `cleanupPolicy` và `retentionProfile`.
- `exceptionRef` nếu được miễn trừ.

Không phải provider nào cũng hỗ trợ tag đầy đủ. IDP có thể lưu metadata trong catalog/resource registry và gắn tag tương quan lên resource thật. Cần có `resourceId` hoặc provider identifier để đối chiếu hai nguồn.

### Owner khác người tạo

Người tạo môi trường có thể nghỉ việc, chuyển team hoặc chỉ là automation account. Owner nên là team chịu trách nhiệm lâu dài, kèm principal liên hệ khi cần. Nếu chỉ dựa vào `createdBy`, resource dễ trở thành orphan sau khi tài khoản người tạo bị vô hiệu hóa.

### Tagging và admission checks

Khi tạo resource tạm, policy có thể bắt buộc owner, purpose, TTL và cost center. Nếu thiếu metadata, IDP nên từ chối hoặc yêu cầu bổ sung trước khi provision. Đây là cách giảm orphan resource từ nguồn thay vì chỉ dọn dẹp về sau.

## 3. Thiết kế TTL và thời hạn cho môi trường tạm

TTL (time to live) là khoảng thời gian một môi trường được phép tồn tại theo profile. IDP nên cung cấp profile phù hợp với mục đích thay vì đặt một thời hạn duy nhất cho mọi loại môi trường.

Ví dụ profile tham khảo:

| Loại môi trường | TTL mặc định minh họa | Gia hạn |
|---|---:|---|
| Pull request preview | 3 ngày | Tự gia hạn khi PR còn mở và có activity hợp lệ |
| Branch integration | 7 ngày | Owner có thể gia hạn theo giới hạn |
| Ephemeral test run | 24 giờ | Không gia hạn nếu test run đã kết thúc |
| Developer sandbox | 14 ngày | Owner xác nhận tiếp tục sử dụng |
| Workshop/demo | 2 ngày | Gia hạn qua request có owner |
| Shared staging | Theo lịch release hoặc ownership agreement | Cần service owner xác nhận |

Các thời hạn trên chỉ là ví dụ. Tổ chức cần chọn TTL dựa trên chu kỳ phát triển, chi phí, yêu cầu dữ liệu và cách làm việc của các team.

### TTL và idle timeout không giống nhau

- TTL là thời hạn tối đa hoặc mốc hết hạn đã công bố.
- Idle timeout dựa trên activity và có thể kích hoạt dù TTL chưa tới.
- Maximum lifetime giới hạn tổng thời gian tồn tại, kể cả khi có gia hạn.
- Grace period là khoảng thời gian sau cảnh báo hoặc expiry trước khi cleanup.

Một môi trường có thể được gia hạn nhiều lần nhưng vẫn cần `maximumLifetime` để tránh tồn tại vô thời hạn. Gia hạn nên ghi actor, lý do và thời hạn mới.

### Không gia hạn tự động chỉ vì có heartbeat giả

Một cron job hoặc health check có thể tạo activity đều đặn dù môi trường không còn được dùng. Không nên dùng bất kỳ network packet nào làm tín hiệu gia hạn. Cần phân biệt health probe, telemetry tự động và hành động thực sự của developer hoặc workflow.

## 4. Thu thập tín hiệu để phát hiện tài nguyên không sử dụng

Không có một metric duy nhất chứng minh resource không còn giá trị. Detection nên kết hợp nhiều tín hiệu và ghi lại nguồn, thời gian quan sát cũng như giới hạn của từng tín hiệu.

### Nhóm tín hiệu hoạt động

| Nhóm | Ví dụ tín hiệu | Điều có thể gợi ý |
|---|---|---|
| Compute | CPU, memory, GPU utilization; request/replica count | Workload ít xử lý hoặc không có traffic |
| Network | Ingress request, egress bytes, connection count | Không có client hoặc dependency traffic |
| Storage | IOPS, read/write bytes, volume attachment | Volume có thể không được sử dụng |
| Database | Active connections, query count, transaction rate | Database hoặc schema ít hoạt động |
| Queue/stream | Consumer count, lag, publish/consume rate | Topic hoặc broker subscription có thể không còn consumer |
| Application | Request rate, job execution, trace activity | Ứng dụng ít hoặc không phục vụ tác vụ |
| Developer activity | PR state, branch state, deployment, recent access | Mục đích tạo môi trường có thể đã kết thúc |
| Resource lifecycle | Owner, TTL, lease, last reconcile | Resource có thể đã quá hạn hoặc orphan |

### Tín hiệu phải được diễn giải theo loại resource

CPU thấp không có nghĩa một database không cần thiết. Một standby replica có thể gần như không xử lý traffic nhưng phục vụ failover. Một bucket có thể không có request trong tháng này nhưng chứa artifact hoặc backup cần giữ. Một IP hoặc certificate có thể không có activity nhưng vẫn là thành phần cần thiết của một endpoint.

Do đó, cần định nghĩa tín hiệu phù hợp cho từng resource type và phân biệt `unused`, `low utilization`, `standby`, `reserved` và `retained for compliance`.

### Cửa sổ quan sát

Tín hiệu nên được tổng hợp trong cửa sổ đủ dài để bao phủ chu kỳ sử dụng. Với môi trường preview, vài ngày có thể đủ; với môi trường staging theo lịch release hàng tuần, cửa sổ ngắn có thể tạo false positive. Batch job theo tháng hoặc backup theo quý cần cửa sổ quan sát dài hơn hoặc metadata retention riêng.

Nếu telemetry bị thiếu, collector lỗi hoặc provider không trả dữ liệu, trạng thái phải là `UNKNOWN`. Không được diễn giải không có metric thành utilization bằng 0.

## 5. Kết hợp nhiều tín hiệu và đánh giá độ tin cậy

Detection có thể dùng rule-based policy trước, sau đó bổ sung scoring khi số lượng resource và độ phức tạp tăng. Mỗi candidate nên có lý do được giải thích để owner hiểu tại sao tài nguyên được đánh dấu.

### Rule-based detection

Ví dụ rule cho preview environment:

- PR đã đóng hoặc bị merge.
- `expiresAt` đã qua.
- Không có deployment hoặc developer activity trong 72 giờ.
- Không có exception đang hiệu lực.
- Resource không được đánh dấu shared hoặc retention-protected.

Khi tất cả điều kiện đạt, môi trường có thể chuyển sang `EXPIRED_CANDIDATE`. Rule cần được version hóa và có owner.

### Idle score

Một score có thể kết hợp:

- Thời gian không có application request.
- Thời gian không có developer activity.
- CPU/IO/network utilization thấp.
- Workflow gốc đã hoàn tất.
- Owner không xác nhận tiếp tục.
- Resource không có consumer/dependency đang hoạt động.

Ví dụ minh họa:

\[
IdleScore = w_1 A + w_2 D + w_3 U + w_4 O
\]

Trong đó `A`, `D`, `U`, `O` là các điểm chuẩn hóa cho inactivity, developer inactivity, low utilization và orphan evidence; các trọng số `w` cần được hiệu chỉnh theo resource type. Score cao chỉ tạo candidate để review hoặc quarantine; không tự chứng minh được phép xóa.

### Confidence và reason codes

Mỗi candidate nên lưu reason code, ví dụ:

- `TTL_EXPIRED`.
- `SOURCE_PR_CLOSED`.
- `NO_APP_TRAFFIC_WINDOW`.
- `NO_OWNER_ACTIVITY_WINDOW`.
- `NO_ACTIVE_CONSUMER`.
- `OWNER_MISSING`.
- `TELEMETRY_INCOMPLETE`.
- `SHARED_DEPENDENCY_DETECTED`.
- `RETENTION_PROTECTED`.

Reason code giúp owner và operator hiểu bằng chứng. Nếu có tín hiệu mâu thuẫn, ví dụ TTL hết hạn nhưng database còn query, hệ thống nên chuyển sang review thay vì cleanup tự động.

## 6. Phân loại tài nguyên trước khi quyết định cleanup

Resource lifecycle policy cần phân loại theo khả năng tái tạo, mức quan trọng, dữ liệu và quan hệ phụ thuộc.

| Resource type | Tín hiệu có thể dùng | Rủi ro khi xóa |
|---|---|---|
| Preview namespace | PR đóng, không có deployment/activity | Xóa nhầm test hoặc demo còn cần |
| Ephemeral VM/container | TTL, job hoàn tất, không có lease | Mất tác vụ hoặc dữ liệu local chưa lưu |
| Load balancer/IP | Không có backend hoặc traffic trong cửa sổ | Làm hỏng DNS, endpoint hoặc shared ingress |
| Database instance | Không có connection/query, owner xác nhận | Mất dữ liệu, backup hoặc consumer định kỳ |
| Database volume/snapshot | Attachment và retention metadata | Mất khả năng phục hồi |
| Object storage bucket | Không có access hoặc lifecycle tag | Xóa artifact, evidence hoặc dữ liệu cần lưu |
| Queue/topic | Không có producer/consumer, lag bằng 0 | Mất message chưa xử lý hoặc contract còn dùng |
| Cache | Không có connection hoặc key activity | Tăng tải backend khi cache bị xóa |
| Certificate/API key | Không có usage hoặc owner không rõ | Gián đoạn consumer chưa được phát hiện |
| Cloud reservation/GPU | Utilization và allocation schedule | Mất capacity cần cho workload quan trọng |

Một số resource không nên tự động xóa chỉ dựa trên idle signal: backup, snapshot, audit archive, encryption key, shared database, production resource và tài nguyên chịu legal hold. Chúng cần lifecycle riêng và approval phù hợp.

## 7. Quy trình cảnh báo, grace period và cleanup

Một quy trình an toàn nên chia thành các giai đoạn để owner có cơ hội xác nhận và hệ thống có thể dừng khi phát hiện rủi ro.

```mermaid
flowchart TD
    INVENTORY["Inventory + ownership + telemetry"] --> DETECT["TTL / idle detection"]
    DETECT --> CLASSIFY["Classify risk and dependencies"]
    CLASSIFY -->|Protected / uncertain| REVIEW["Manual review or exception"]
    CLASSIFY -->|Candidate| NOTICE["Notify owner with evidence"]
    NOTICE --> GRACE["Grace period"]
    GRACE -->|Owner renews / exception| KEEP["Extend or retain with expiry"]
    GRACE -->|No valid response| QUAR["Quarantine / disable new use"]
    QUAR --> VERIFY["Recheck owner, consumers and dependencies"]
    VERIFY -->|Risk found| REVIEW
    VERIFY -->|Safe to remove| CLEAN["Cleanup resources"]
    CLEAN --> CHECK["Verify deletion and cost release"]
    CHECK --> DONE["Decommission + audit"]
```

### Giai đoạn 1: phát hiện và tạo candidate

Collector thu thập metadata và telemetry, sau đó áp dụng policy theo resource type. Candidate cần lưu thời điểm phát hiện, rule version, evidence và owner. Detection không nên xóa resource ngay.

### Giai đoạn 2: thông báo owner

Thông báo nên nêu:

- Resource/service/environment nào bị đánh dấu.
- Lý do và bằng chứng activity/TTL.
- Chi phí hoặc capacity đang chiếm nếu có dữ liệu đáng tin cậy.
- Thời điểm dự kiến quarantine và cleanup.
- Cách gia hạn, đánh dấu shared hoặc yêu cầu exception.
- Owner chịu trách nhiệm và kênh hỗ trợ.

Thông báo cần tới team owner, không chỉ người tạo ban đầu. Có thể gửi nhắc lại trước khi grace period kết thúc.

### Giai đoạn 3: grace period

Grace period cho phép owner gia hạn hoặc xác nhận resource còn cần. Thời hạn phụ thuộc rủi ro và resource type. Môi trường preview có thể có grace ngắn; database có dữ liệu hoặc resource không thể tái tạo cần thời gian review dài hơn.

### Giai đoạn 4: quarantine

Quarantine là trạng thái trung gian để giảm rủi ro trước khi xóa. Hành động có thể gồm:

- Ngăn tạo deployment hoặc request mới vào environment.
- Gỡ khỏi service discovery hoặc catalog entry point nếu an toàn.
- Tạm dừng compute nhưng giữ storage trong thời gian ngắn.
- Chặn cấp credential mới cho resource.
- Gắn tag `cleanup-pending` và khóa thay đổi ngoài workflow cleanup.

Không phải resource nào cũng có thể quarantine giống nhau. Dừng database có thể gây mất khả năng truy cập dữ liệu; gỡ load balancer có thể làm endpoint shared bị ảnh hưởng. Cần xác định hành động an toàn theo resource type.

### Giai đoạn 5: cleanup và verification

Sau khi recheck dependency và owner, workflow thực hiện xóa theo dependency order. Sau cleanup, cần xác minh provider đã xóa resource, quota/capacity đã được giải phóng và metadata catalog được cập nhật. Nếu provider timeout hoặc trạng thái không rõ, giữ `CLEANUP_PENDING` thay vì báo thành công.

## 8. Dependency graph và thứ tự xóa

Môi trường thường gồm nhiều resource liên kết: DNS, load balancer, ingress, workload, database, volume, secret, certificate và network policy. Xóa sai thứ tự có thể tạo orphan resource hoặc ảnh hưởng service khác.

Một dependency graph nên phân biệt:

- Resource do environment sở hữu hoàn toàn.
- Resource được environment tham chiếu nhưng do team khác sở hữu.
- Shared resource có nhiều consumer.
- Resource có dữ liệu hoặc retention requirement.
- Resource được tạo bởi provider hoặc controller bên ngoài IDP.

### Nguyên tắc dependency ordering

1. Ngừng nhận workload hoặc request mới.
2. Drain traffic, job và consumer đang xử lý.
3. Thu hồi credential và binding riêng theo quy trình tương ứng.
4. Xóa workload và resource phụ thuộc riêng.
5. Xóa network endpoint, DNS hoặc load balancer riêng sau khi xác nhận không còn consumer.
6. Xử lý storage/data theo retention policy, không mặc định xóa cùng compute.
7. Cập nhật catalog và kiểm tra orphan resource.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, có thể cần giữ DNS cho tới khi traffic đã được chuyển; cần giữ volume tới khi backup hoàn tất; cần revoke credential trước khi xóa secret reference. Workflow phải biểu diễn dependency bằng ID và quan hệ thực, không chỉ dựa vào tên.

### Shared resources

Nếu một môi trường dùng chung database, cluster, ingress hoặc secret store, cleanup chỉ được xóa binding riêng của environment. Trước khi xóa shared resource, phải kiểm tra tất cả consumer và owner. Một resource không có traffic gần đây vẫn có thể phục vụ batch job hoặc disaster recovery.

## 9. Exception, gia hạn và bảo vệ tài nguyên quan trọng

Không phải mọi môi trường tạm hoặc idle candidate đều nên bị xóa. Exception cho phép giữ resource có lý do rõ ràng trong một thời hạn xác định.

### Trường hợp có thể cần exception

- Thử nghiệm dài ngày đã được service owner phê duyệt.
- Demo hoặc workshop có lịch diễn ra trong tương lai.
- Môi trường phục vụ điều tra incident hoặc tái hiện lỗi.
- Database có dữ liệu cần giữ để phân tích.
- Workload chạy batch theo lịch thưa.
- Resource được dùng cho DR, standby hoặc failover.
- Legal hold, audit hoặc retention policy yêu cầu giữ.

### Exception cần có metadata

- Owner và approver.
- Resource scope chính xác.
- Lý do và bằng chứng cần giữ.
- Ngày bắt đầu và ngày hết hạn.
- Chi phí/capacity dự kiến.
- Biện pháp giảm chi phí nếu có.
- Ngày review tiếp theo.

Exception không nên vô thời hạn. Khi hết hạn, resource quay lại detection lifecycle. Gia hạn cần ghi lại lý do và người phê duyệt; không tự gia hạn chỉ vì có activity tự động.

### Protected resource

Một số resource cần được bảo vệ khỏi auto-cleanup bằng policy rõ ràng: production, backup, snapshot, shared database, encryption key, audit log, resource có legal hold và resource không xác định được owner. `protected=true` cần có owner và lý do; không nên là nhãn có thể tự gắn để né cleanup mà không review.

## 10. Tự động hóa cleanup an toàn

Cleanup tự động có thể giảm công việc thủ công, nhưng cần giới hạn blast radius và có khả năng retry an toàn.

### Guardrails

- Chỉ xử lý resource có ID và ownership được xác minh.
- Chỉ dùng rule đã version hóa và được review.
- Kiểm tra `expiresAt`, exception và protected status ngay trước khi xóa.
- Recheck consumer/dependency trước destructive action.
- Dùng allowlist resource type và scope.
- Giới hạn số resource mỗi batch và mỗi team.
- Có dry-run/plan mode để owner xem trước.
- Ghi audit cho detection, notice, quarantine, delete và verify.
- Có kill switch để dừng cleanup toàn cục hoặc theo provider.
- Không tự động xóa resource `UNKNOWN`, shared hoặc retention-protected.

### Idempotency và concurrency

Cleanup có thể được gửi lại do timeout hoặc worker restart. Mỗi action cần idempotent hoặc có precondition rõ. Trước khi xóa, kiểm tra resource generation/version để tránh xóa resource mới được tạo lại cùng tên. Dùng resource ID ổn định, request ID và lock/lease phù hợp để tránh hai workflow cùng cleanup một resource.

Nếu provider trả timeout, không nên gửi lệnh delete liên tục mà không kiểm tra trạng thái. Có thể resource đã bị xóa nhưng response bị mất. Hãy query provider, đối chiếu resource ID và ghi trạng thái `ALREADY_ABSENT` khi phù hợp.

### Dry-run và canary cleanup

Trước khi bật auto-delete, chạy dry-run để đo số candidate, owner coverage, false positive và chi phí ước tính. Sau đó canary trên một nhóm preview environment nhỏ, kiểm tra log/audit và phản hồi owner. Chỉ mở rộng khi tỷ lệ xóa nhầm và lỗi cleanup nằm trong ngưỡng được chấp nhận.

## 11. Ví dụ lifecycle policy cho môi trường preview

Một policy minh họa:

```yaml
apiVersion: platform.example/v1
kind: EnvironmentLifecyclePolicy
metadata:
  name: preview-environment-default
spec:
  selector:
    environmentType: preview
  ttl:
    defaultDays: 3
    maximumDays: 14
    renewWhen:
      - sourcePullRequestOpen
      - ownerApprovedExtension
  detection:
    idleWindowHours: 72
    requireSignals:
      - noApplicationTraffic
      - noDeveloperActivity
    ignoreSignals:
      - healthProbe
      - telemetryHeartbeat
  cleanup:
    notifyBeforeExpiryHours: 24
    gracePeriodHours: 24
    quarantineHours: 6
    requireOwner: true
    requireNoActiveConsumers: true
    dryRunByDefault: true
  protections:
    excludeProduction: true
    excludeSharedResources: true
    excludeRetentionProtected: true
  audit:
    recordEvidence: true
    preserveMetadataDays: 180
```

Đây là ví dụ cấu hình, không phải schema chuẩn của một provider. Policy thật cần xác định timezone, cách tính ngày, nguồn pull request, semantics của activity, owner fallback, approval và hành vi khi telemetry không có dữ liệu. `dryRunByDefault` nên được giữ cho tới khi detection đã được kiểm chứng.

### Candidate record

Một candidate có thể lưu bằng chứng như sau:

```json
{
  "candidateId": "cleanup-71a2",
  "resourceId": "env-orders-pr-184",
  "serviceId": "svc-orders",
  "environmentType": "preview",
  "ownerTeam": "team-commerce",
  "expiresAt": "2026-12-01T08:00:00Z",
  "detectedAt": "2026-12-01T09:00:00Z",
  "reasons": ["TTL_EXPIRED", "SOURCE_PR_CLOSED", "NO_APP_TRAFFIC_WINDOW"],
  "signals": {
    "telemetryWindowHours": 72,
    "lastDeveloperActivityAt": "2026-11-27T10:00:00Z",
    "activeConsumers": 0,
    "telemetryComplete": true
  },
  "phase": "NOTICE_SENT"
}
```

Candidate lưu metadata và evidence, không cần lưu secret value hoặc dữ liệu ứng dụng. Timestamp, timezone và nguồn signal phải được chuẩn hóa để policy có thể đánh giá nhất quán.

## 12. Xử lý trường hợp tín hiệu không đầy đủ hoặc mâu thuẫn

Detection có thể gặp telemetry bị mất, owner không tồn tại, tag sai hoặc resource được dùng theo lịch ít thường xuyên. Cần có trạng thái trung gian thay vì ép mọi trường hợp thành active hoặc delete.

| Tình huống | Hành vi phù hợp |
|---|---|
| Không có telemetry trong thời gian dài | Đánh dấu `UNKNOWN` nếu collector/provider có thể đang lỗi |
| TTL đã hết nhưng có consumer hoạt động | Cảnh báo owner và review dependency trước cleanup |
| Owner không còn active | Tìm owner team từ catalog; không tự xóa ngay |
| Resource không có catalog entry | Đối chiếu provider tags và inventory; chuyển manual review nếu không xác định |
| Batch job chạy hàng tháng | Dùng schedule metadata và cửa sổ quan sát phù hợp |
| Resource thuộc DR/standby | Đánh dấu protected với owner và test DR evidence |
| Tên resource được tái sử dụng | Dùng immutable resource ID/generation, không chỉ dùng tên |
| Provider API unavailable | Giữ trạng thái pending và retry có backoff |
| Exception hết hạn trong lúc cleanup | Re-evaluate exception ngay trước destructive action |

Khi tín hiệu mâu thuẫn, ưu tiên giữ candidate ở trạng thái review. Chi phí của một lần trì hoãn cleanup thường nhỏ hơn chi phí xóa nhầm dữ liệu hoặc gây downtime.

## 13. Tính chi phí và capacity được giải phóng

Phát hiện resource idle có giá trị hơn khi gắn với chi phí và capacity. Tuy nhiên, ước tính savings cần dựa trên billing/usage data thực tế và phân biệt chi phí có thể tránh với chi phí cố định.

### Chi phí có thể và không thể giảm ngay

- Dừng VM hoặc node pool có thể giảm compute charge nếu provider tính theo thời gian chạy.
- Xóa unattached disk có thể giảm storage charge.
- Xóa load balancer hoặc public IP không còn dùng có thể giảm phí theo giờ.
- Giảm database instance có thể giảm compute nhưng cần xem storage, backup và replica.
- Xóa resource có reservation hoặc committed-use discount có thể không giảm hóa đơn ngay.
- Giải phóng quota/capacity có thể tạo giá trị vận hành dù billing không thay đổi tức thì.

### Ước tính savings

Có thể ước tính:

\[
EstimatedSavings = AvoidableHourlyCost \times AvoidedHours
\]

Với resource bị xóa hoàn toàn, `AvoidedHours` là thời gian còn lại trong kỳ mà resource đáng lẽ tiếp tục phát sinh phí. Với resource được scale down, cần tính chênh lệch giữa cấu hình trước và sau. Đây là ước tính; billing export hoặc invoice mới xác nhận savings thực tế.

### Capacity recovery

Ngoài chi phí, cleanup có thể giải phóng:

- CPU, memory và GPU quota.
- IP address, load balancer và network attachment.
- Storage quota, IOPS và database connection slots.
- Kubernetes namespace quota và cluster scheduling capacity.
- Cloud account/project quota.

Nên đo capacity trước/sau cleanup để biết tài nguyên đã thực sự được provider giải phóng hay chỉ biến mất khỏi catalog.

## 14. Tích hợp lifecycle detection vào IDP

IDP có thể cung cấp lifecycle management như một năng lực self-service và governance.

### Service catalog

Catalog lưu owner, service/environment, purpose, TTL profile, dependency và exception. Khi owner hoặc environment thay đổi, metadata lifecycle cần được cập nhật.

### Provisioning workflow

Khi tạo môi trường, workflow áp dụng TTL mặc định, gắn tag, đăng ký resource ID và tạo lịch kiểm tra. Khi gia hạn, workflow xác minh owner, maximum lifetime và approval.

### Cost/capacity dashboard

Dashboard nên hiển thị:

- Môi trường sắp hết hạn và đã quá hạn.
- Candidate idle/orphan theo team và resource type.
- Chi phí ước tính và capacity đang bị giữ.
- Owner chưa xác định hoặc exception sắp hết hạn.
- Cleanup đang chờ, thất bại hoặc đã xác minh.
- Savings/capacity thực tế sau khi đối chiếu provider.

### Notification và access

Thông báo cần tới owner có quyền xem resource. Dashboard không nên làm lộ chi phí hoặc metadata nhạy cảm của team khác nếu policy không cho phép. Action gia hạn, exception và cleanup cần authorization theo scope.

## 15. Kiểm thử và vận hành detection policy

Trước khi bật cleanup tự động, cần kiểm tra detection logic và hành vi khi có dữ liệu thiếu.

### Test cases quan trọng

- TTL chưa hết: không tạo expired candidate.
- TTL vừa hết: tạo candidate và gửi notice đúng owner.
- PR còn mở: áp dụng renewal rule theo policy.
- PR đã đóng nhưng có exception hợp lệ: không cleanup.
- Có active consumer: chuyển review hoặc block cleanup.
- Telemetry thiếu: không diễn giải thành idle.
- Health probe liên tục: không gia hạn TTL nếu policy loại trừ probe.
- Resource shared: chỉ xử lý binding riêng hoặc block delete.
- Owner chuyển team: notification và approval đi tới owner hiện hành.
- Resource generation đổi sau candidate creation: stale cleanup request bị từ chối.
- Provider timeout: workflow retry idempotent và không xóa nhầm resource mới.
- Dry-run và actual run: danh sách candidate và kết quả có thể đối chiếu.

### Policy rollout

1. Chạy detection ở chế độ observe-only.
2. Đối chiếu candidate với owner và resource thực tế.
3. Điều chỉnh threshold và reason code.
4. Bật notification-only.
5. Bật quarantine cho một nhóm resource ít rủi ro.
6. Bật cleanup tự động với batch limit và kill switch.
7. Review false positive, incident và savings định kỳ.

Không nên bật auto-delete trên toàn bộ cloud account chỉ dựa vào một lần chạy dry-run. Cần có thời gian quan sát qua các chu kỳ sử dụng thực tế.

## 16. Metrics đánh giá hiệu quả

Các chỉ số nên phản ánh chất lượng phát hiện, an toàn cleanup và giá trị tiết kiệm:

| Chỉ số | Ý nghĩa |
|---|---|
| Expired environment count | Số môi trường tạm đã vượt TTL |
| Idle candidate count | Số resource có tín hiệu idle theo policy |
| Owner coverage | Tỷ lệ resource có owner hợp lệ |
| Telemetry coverage/freshness | Tỷ lệ resource có dữ liệu hoạt động đủ mới |
| False positive rate | Tỷ lệ candidate được owner xác nhận vẫn cần dùng |
| Notification response rate | Tỷ lệ owner phản hồi trước grace deadline |
| Cleanup success rate | Tỷ lệ cleanup hoàn tất và được provider xác minh |
| Cleanup lead time | Thời gian từ detection tới cleanup verified |
| Orphan resource count | Số resource không có owner hoặc catalog link hợp lệ |
| Exception age | Thời gian exception tồn tại và số lần gia hạn |
| Avoidable cost identified | Chi phí có thể tránh được theo billing data |
| Realized savings | Chi phí thực tế giảm sau khi đối chiếu invoice |
| Capacity recovered | CPU, memory, storage, IP hoặc quota đã giải phóng |
| Cleanup incident count | Số sự cố do xóa nhầm hoặc cleanup sai thứ tự |

Không nên chỉ tối ưu số lượng resource bị xóa. Một policy xóa được nhiều nhưng có false positive cao hoặc gây incident là policy kém. Cần cân bằng realized savings, capacity recovered, owner experience và safety.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng CPU thấp làm bằng chứng duy nhất | Xóa nhầm database, standby hoặc batch resource | Kết hợp nhiều signal theo resource type |
| Không gắn owner/TTL lúc provision | Khó xác định ai cần xác nhận và khi nào cleanup | Bắt buộc metadata và lifecycle profile |
| Chỉ dựa vào người tạo | Resource trở thành orphan khi người tạo rời team | Owner team và principal liên hệ riêng |
| Health probe làm mới TTL liên tục | Môi trường bỏ quên tồn tại vô hạn | Loại trừ synthetic heartbeat khỏi developer activity |
| Xóa ngay khi TTL hết | Không có thời gian xử lý dependency hoặc gia hạn | Notice, grace period và quarantine |
| Xóa shared resource cùng environment | Ảnh hưởng consumer khác | Dependency graph và owner validation |
| Xem telemetry thiếu là utilization bằng 0 | False positive và cleanup nhầm | Trạng thái UNKNOWN khi dữ liệu không đầy đủ |
| Không recheck trước khi xóa | Candidate cũ xóa nhầm resource mới hoặc đã được gia hạn | Kiểm tra generation, expiry và exception ngay trước action |
| Retry delete mù sau timeout | Race hoặc tác động nhầm resource tái tạo | Query provider và idempotency key |
| Không giữ audit metadata | Không điều tra được lý do cleanup | Lưu evidence, policy version và kết quả |
| Đo savings bằng giá niêm yết | Báo cáo savings cao hơn thực tế | Đối chiếu billing và avoidable cost |

## Câu hỏi tự kiểm tra

1. Expired environment, idle environment, unused resource và orphan resource khác nhau như thế nào?
2. Vì sao metadata owner, purpose, TTL và dependency cần được gắn ngay khi provision?
3. TTL, idle timeout, maximum lifetime và grace period có vai trò gì?
4. Những tín hiệu nào có thể dùng để phát hiện resource không còn sử dụng và giới hạn của từng tín hiệu là gì?
5. Vì sao telemetry không có dữ liệu phải được phân biệt với utilization bằng 0?
6. Làm thế nào để kết hợp rule-based detection, idle score và confidence/reason code?
7. Những loại resource nào không nên tự động xóa chỉ dựa trên idle signal?
8. Notice, grace period, quarantine và cleanup verification giúp giảm rủi ro ra sao?
9. Dependency graph ảnh hưởng như thế nào tới thứ tự cleanup?
10. Exception cần owner, lý do, scope và expiry như thế nào?
11. Idempotency, generation check và kill switch bảo vệ cleanup automation ra sao?
12. Estimated savings khác realized savings và capacity recovered như thế nào?
13. Những test case nào cần pass trước khi bật auto-cleanup rộng rãi?

Phát hiện môi trường tạm quá hạn và tài nguyên không còn sử dụng cần dựa trên metadata đáng tin cậy, tín hiệu hoạt động đủ dài và hiểu biết về dependency. Khi IDP áp dụng TTL ngay từ lúc tạo, cảnh báo owner, cho grace period, quarantine có kiểm soát và xác minh trước/sau cleanup, nền tảng có thể giảm chi phí và giải phóng capacity mà vẫn bảo vệ dữ liệu, workload và các team đang phụ thuộc.
