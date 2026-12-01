# Diễn tập khôi phục và đối chiếu tài nguyên thực tế sau sự cố

Một Internal Developer Platform (IDP) có thể tạo và quản lý nhiều loại tài nguyên: service, environment, cluster, namespace, database, queue, secret, certificate, network rule, deployment pipeline và workflow tự phục vụ. Khi xảy ra sự cố nghiêm trọng, platform team cần khôi phục control plane, dữ liệu quản lý, worker, queue, identity integration và các dịch vụ phụ thuộc. Sau khi hệ thống hoạt động trở lại, trạng thái trong database của IDP có thể khác với tài nguyên thực tế trên cloud hoặc Kubernetes. Một số resource có thể đã được tạo thành công trước khi worker mất kết nối; một số khác có thể đã bị xóa thủ công; một operation có thể chạy hai lần; controller có thể tiếp tục reconcile từ state cũ.

Vì vậy, khôi phục không kết thúc ở thời điểm portal mở được hoặc API trả về thành công. Platform phải chứng minh các thành phần quan trọng đã phục hồi theo mục tiêu, xác định được trạng thái thật của tài nguyên và đưa inventory về trạng thái nhất quán có kiểm soát. Diễn tập khôi phục giúp kiểm tra runbook, backup, dependency và năng lực phối hợp trước khi sự cố thật xảy ra. Đối chiếu tài nguyên sau sự cố giúp tìm ra khác biệt giữa trạng thái mong muốn, trạng thái IDP ghi nhận và trạng thái provider đang thực thi.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, hai năng lực này cần gắn thành một quy trình: lập kế hoạch diễn tập theo failure scenario; khôi phục dữ liệu và các thành phần theo dependency order; xác minh RTO/RPO và chức năng; đóng băng những operation có nguy cơ tạo thêm sai lệch; khám phá resource thực tế; phân loại drift; quyết định remediation theo risk; sau cùng cập nhật inventory, audit và lesson learned. Quy trình phải giữ được ownership của từng resource và tránh xóa hoặc tạo lại tài nguyên một cách vội vàng khi trạng thái chưa rõ.

## 1. Phân biệt recovery, restore, failover và reconciliation

Các khái niệm có liên quan nhưng giải quyết những vấn đề khác nhau.

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Backup | Tạo bản sao có thể dùng để phục hồi dữ liệu | Backup database catalog và object storage |
| Restore | Đưa dữ liệu hoặc component về một recovery point | Restore control-plane database từ backup |
| Failover | Chuyển hoạt động sang thành phần hoặc vùng dự phòng | Chuyển API và worker sang region dự phòng |
| Disaster recovery (DR) | Khôi phục dịch vụ sau sự cố lớn theo kế hoạch | Dựng lại control plane và dependency ở region khác |
| Reconciliation | So sánh các nguồn trạng thái và xử lý sai khác | Đối chiếu resource trong inventory với cloud API |
| Failback | Chuyển hoạt động về site hoặc region chính sau khi ổn định | Chuyển control plane từ DR region về primary |
| Recovery validation | Chứng minh dữ liệu, chức năng và mục tiêu khôi phục đạt yêu cầu | Kiểm tra request, provisioning, audit và resource ownership |

Restore có thể thành công nhưng service chưa hoạt động vì thiếu identity provider, DNS, secret hoặc queue. Failover có thể đưa traffic sang region dự phòng nhưng dữ liệu tại đó bị trễ. Reconciliation có thể phát hiện resource tồn tại ngoài inventory, nhưng không tự xác định resource đó có nên bị xóa hay không.

### 1.1. Hai câu hỏi cần trả lời

- **Khôi phục có hoạt động không?** Control plane và các dependency đã phục hồi chức năng cần thiết trong giới hạn RTO/RPO chưa?
- **Hạ tầng hiện tại có đúng với inventory không?** Những resource thực tế nào tồn tại, ai sở hữu, chúng đang ở trạng thái nào và khác biệt nào cần xử lý?

Hai câu hỏi phải được kiểm tra riêng và kết nối bằng evidence. Một dashboard xanh không chứng minh mọi resource đã được đối chiếu; một inventory khớp không chứng minh developer có thể thực hiện provisioning.

## 2. Phạm vi khôi phục của một IDP

IDP có nhiều lớp. Kế hoạch DR cần xác định thành phần nào là critical, thành phần nào có thể tái tạo và thành phần nào phải khôi phục từ dữ liệu có thẩm quyền.

| Lớp | Thành phần | Câu hỏi recovery |
|---|---|---|
| User interface | Portal, CLI endpoint, documentation | Developer có thể truy cập trạng thái và hướng dẫn không? |
| API/control plane | API gateway, backend, policy service | Request mới có được xác thực và xử lý đúng không? |
| Identity | SSO, identity federation, workload identity | Người dùng và worker có thể xác thực không? |
| Metadata | Service catalog, ownership, dependency graph | Có biết service và resource thuộc ai không? |
| Workflow | Orchestrator, state machine, scheduler | Operation đang chạy dở có thể tiếp tục an toàn không? |
| Messaging | Queue, event bus, dead-letter queue | Event có được bảo toàn và xử lý đúng về mặt hiệu ứng không? |
| Worker | Provisioning, deployment, cleanup worker | Có thể thực thi action với đúng scope và idempotency không? |
| Provider integration | Cloud API, Kubernetes API, database adapter | Có thể truy cập và xác minh resource không? |
| Secrets and keys | Secret manager, KMS, certificates | Có thể giải mã và cấp credential hợp lệ không? |
| Observability | Metrics, logs, traces, audit | Có thể theo dõi và chứng minh hoạt động không? |
| Artifact | Template, module, image, policy bundle | Có thể tái dựng cùng phiên bản đã phê duyệt không? |
| Governance | Policy, approval, quota, budget | Quyết định cấp quyền và resource có còn đúng không? |

### 2.1. Phân loại dữ liệu theo khả năng tái tạo

- **Authoritative state:** dữ liệu xác định owner, request, approval, resource mapping, policy version và lifecycle. Cần backup và restore nhất quán.
- **Derived state:** cache, search index, dashboard aggregate. Có thể tái tạo từ nguồn authoritative nhưng cần biết thời gian và cách rebuild.
- **Ephemeral state:** session tạm, lock có TTL, cache token. Có thể tái tạo hoặc hết hạn, nhưng cần xử lý an toàn sau restore.
- **Execution state:** operation, checkpoint, retry counter, provider request ID. Cần phục hồi đủ để không lặp side effect hoặc bỏ quên operation đang chạy.
- **Evidence state:** audit event, approval history, deployment evidence và incident record. Cần giữ integrity và retention theo policy.
- **External state:** resource do cloud, Kubernetes hoặc hệ thống khác quản lý. Không thể giả định database restore sẽ khôi phục được resource đó.

Không đưa mọi loại dữ liệu vào cùng một backup policy. Catalog và audit cần durability cao; cache có thể rebuild; operation state cần checkpoint và reconciliation; secret cần backup theo quy trình riêng có kiểm soát khóa.

## 3. Mục tiêu RTO, RPO và tiêu chí phục hồi

Recovery Time Objective (RTO) là khoảng thời gian tối đa chấp nhận được để khôi phục một capability. Recovery Point Objective (RPO) là lượng dữ liệu tối đa có thể mất tính theo thời gian. Mỗi capability cần mục tiêu riêng vì mức độ quan trọng và dependency khác nhau.

Ví dụ minh họa:

| Capability | RTO tham khảo | RPO tham khảo | Kiểm chứng |
|---|---:|---:|---|
| Identity và access gateway | 1 giờ | 15 phút | Login, token issuance và authorization |
| Catalog và ownership metadata | 2 giờ | 15 phút | Service/resource lookup và owner mapping |
| Provisioning API | 2 giờ | 15 phút | Submit request và trả trạng thái |
| Workflow execution state | 1 giờ | 5 phút | Resume operation không tạo side effect trùng |
| Audit records | 4 giờ | 0-5 phút tùy yêu cầu | Truy vấn evidence và xác minh integrity |
| Metrics/log dashboards | 8 giờ | 1 giờ | Telemetry mới và lịch sử cần thiết |
| Documentation portal | 24 giờ | 24 giờ | Runbook và migration guide có thể truy cập |

Các con số chỉ để minh họa cách phân loại. Tổ chức phải chọn mục tiêu theo business impact, contractual requirement, chi phí và khả năng kỹ thuật.

### 3.1. Không đo RTO bằng thời điểm server khởi động

Cần xác định thời điểm capability thực sự sẵn sàng. Với provisioning API, thời điểm sẵn sàng có thể là khi user xác thực được, gửi request, policy được đánh giá, worker nhận job và provider adapter thực hiện một operation thử an toàn. Với catalog, cần kiểm tra cả service, owner và dependency metadata.

### 3.2. RPO cần tính theo loại dữ liệu

Một backup database có thể đạt RPO nhưng queue event chưa được bảo toàn. Object storage, database transaction log, queue offset và audit stream có thể có recovery point khác nhau. Recovery plan phải ghi rõ nguồn nào là authoritative và cách xử lý khi các nguồn không cùng thời điểm.

### 3.3. Tiêu chí thành công

Một DR exercise chỉ PASS khi có evidence cho:
- Recovery time và recovery point thực tế.
- Tính toàn vẹn và khả năng đọc dữ liệu.
- Identity, policy và authorization.
- Workflow không mất hoặc nhân đôi operation.
- Provider connectivity và resource discovery.
- Audit continuity.
- Developer journey quan trọng.
- Inventory reconciliation và xử lý sai khác.
- Quyết định owner cho mọi exception còn mở.

## 4. Các kịch bản diễn tập nên bao phủ

Không nên chỉ diễn tập restore database. Một IDP có thể gặp nhiều kiểu sự cố khác nhau.

| Kịch bản | Tác động giả định | Năng lực cần kiểm tra |
|---|---|---|
| Mất region chính | API, worker và database không truy cập được | Regional failover và dependency bootstrap |
| Database corruption | Catalog hoặc operation state sai/hỏng | PITR, consistency validation và recovery point |
| Xóa nhầm resource | Resource thực tế không còn nhưng inventory vẫn ghi tồn tại | Detection, owner confirmation và recreate/restore |
| Worker outage | Job đang chạy dở hoặc queue backlog | Checkpoint, lease expiry, retry và idempotency |
| Queue mất event hoặc replay | Operation bị bỏ sót hoặc xử lý lặp | Event reconciliation và duplicate suppression |
| Credential compromise | Secret hoặc token cần revoke | Key rotation, identity containment và recovery access |
| Cloud API outage | Không thể đọc hoặc tạo resource | Degraded mode, retry và operation state |
| Control plane restore từ backup cũ | Inventory và cloud state lệch nhau | Actual-state discovery và drift classification |
| Controller split-brain | Hai controller cùng reconcile | Leader fencing và single-writer guarantee |
| Audit pipeline outage | Bằng chứng bị trễ hoặc thiếu | Durable buffer và audit gap reconciliation |
| KMS/secret manager outage | Không giải mã được backup hoặc workload secret | Key recovery và controlled access |
| Human error | Thay đổi thủ công ngoài workflow | Drift discovery, attribution và source-of-truth update |

Kịch bản cần có giả định, phạm vi, điều kiện bắt đầu, người điều phối, giới hạn an toàn, tiêu chí dừng và expected evidence. Không gây sự cố trên production thật nếu chưa có phê duyệt, blast-radius limit và kế hoạch rollback rõ ràng.

## 5. Các cấp độ diễn tập khôi phục

Có thể tăng dần độ thực tế và phạm vi.

### 5.1. Tabletop exercise

Nhóm vận hành cùng đi qua một tình huống giả định, phân vai, đọc runbook và đưa ra quyết định. Cấp độ này kiểm tra ownership, escalation, communication và các điểm thiếu trong quy trình.

### 5.2. Component restore test

Khôi phục một thành phần riêng trong môi trường cô lập, ví dụ database catalog hoặc object store. Kiểm tra backup, restore command, schema, permissions và data integrity.

### 5.3. Service recovery test

Khôi phục một capability end-to-end như catalog lookup hoặc provisioning workflow trong DR environment. Kiểm tra dependency, identity, queue và provider adapter.

### 5.4. Regional failover exercise

Chuyển một phần hoặc toàn bộ traffic sang region dự phòng. Kiểm tra DNS, certificates, network, identity, data replication và controller ownership.

### 5.5. Full recovery rehearsal

Mô phỏng mất hoàn toàn site hoặc control plane chính, dựng lại theo runbook, xác minh capability, thực hiện reconciliation và diễn tập failback nếu nằm trong scope.

### 5.6. Cyber recovery exercise

Giả định backup hoặc credential có thể bị ảnh hưởng bởi compromise. Kiểm tra immutable backup, clean-room restore, malware scanning, key rotation, trusted artifact provenance và quyền truy cập khẩn cấp.

Không phải mọi lần diễn tập đều cần full recovery. Tabletop thường xuyên giúp kiểm tra quy trình; restore test định kỳ chứng minh backup có thể dùng; full rehearsal ít thường xuyên hơn nhưng kiểm tra tích hợp và phối hợp thực tế.

## 6. Thiết kế một DR exercise có thể kiểm chứng

Một exercise cần có charter hoặc manifest để xác định phạm vi và bằng chứng.

### 6.1. Exercise charter

Ghi rõ:
- Exercise ID và ngày thực hiện.
- Scenario và giả định.
- Capability/service trong scope.
- Environment và region.
- RTO/RPO mục tiêu.
- Recovery point được chọn.
- Người điều phối và incident commander.
- Technical lead và resource owner.
- Safety boundary và những thao tác bị cấm.
- Entry criteria và exit criteria.
- Kênh liên lạc.
- Evidence location và retention.
- Cleanup và reset plan.

### 6.2. Entry criteria

Trước khi bắt đầu:
- Backup mới nhất đã được xác minh và có checksum/manifest.
- Restore environment có quota và network cần thiết.
- Secret/key recovery đã được thử theo quy trình.
- Người tham gia biết scope và quyền hạn.
- Production protection và alert suppression được thiết kế an toàn.
- Có baseline inventory trước exercise.
- Có snapshot hoặc marker để phân biệt resource thật với resource thử nghiệm.
- Provider test account/project được chuẩn bị nếu có thể.

### 6.3. Exit criteria

Exercise kết thúc khi:
- Capability đạt functional checks.
- RTO/RPO được đo và ghi nhận.
- Resource thực tế đã được discover.
- Drift đã được phân loại.
- Không còn operation thử nghiệm chưa xác định.
- Credential tạm và resource test đã cleanup.
- Owner xác nhận kết quả.
- Findings có severity, owner và deadline.
- Runbook và recovery artifact được cập nhật.

### 6.4. Ví dụ exercise manifest

~~~yaml
apiVersion: platform.example.internal/v1
kind: RecoveryExercise
metadata:
  id: idp-control-plane-restore-2026q4
  owner: platform-reliability
spec:
  scenario: restore-control-plane-after-region-loss
  scope:
    capabilities:
      - identity-integration
      - service-catalog
      - provisioning-api
      - workflow-engine
      - resource-inventory
    environment: dr-test
  objectives:
    rtoMinutes: 120
    rpoMinutes: 15
  safety:
    productionWrites: false
    isolatedProviderProject: true
    requireResourceTag: recovery-exercise
  evidence:
    requireRestoreLog: true
    requireFunctionalChecks: true
    requireInventoryReconciliation: true
  exit:
    requireOwnerSignoff: true
    requireOpenFindingsAssigned: true
~~~

Schema và tên field là minh họa. Một exercise manifest thực tế cần được validate trước khi dùng để điều khiển automation.

## 7. Chuẩn bị backup và recovery artifact

Backup chỉ hữu ích khi có thể restore bằng key, schema, artifact và hướng dẫn còn hợp lệ.

### 7.1. Database backup

Cần xác định:
- Full/incremental backup và transaction log.
- Backup frequency và retention.
- PITR window.
- Cross-region/cross-account copy.
- Encryption key và key recovery.
- Restore consistency và schema version.
- Backup verification và checksum.
- Quyền truy cập tách biệt với production admin.

### 7.2. Object storage và artifact

Lưu ý:
- Versioning và object lock nếu phù hợp.
- Replication status và lag.
- Lifecycle policy và retention.
- Manifest của artifact.
- Digest/checksum.
- Encryption metadata.
- Provenance và chữ ký.
- Quan hệ giữa template version, module version và deployment record.

### 7.3. Configuration và policy

Recovery cần cả configuration cần thiết để dựng service:
- Infrastructure as Code.
- Policy bundle và version.
- Deployment manifests.
- Network rules.
- DNS records.
- Identity mapping.
- Feature flags cần thiết cho recovery.
- Controller configuration.
- Provider adapter configuration.

Không khôi phục một policy bundle cũ rồi để nó tự cấp quyền rộng hơn hiện tại. Cần kiểm tra policy version, hard guardrail, identity state và các thay đổi bảo mật sau recovery point.

### 7.4. Backup key và secret

Backup mã hóa sẽ không sử dụng được nếu key không thể phục hồi. Key recovery cần custody, dual control, access audit và test định kỳ. Không lưu secret rõ trong exercise log hoặc manifest.

## 8. Khôi phục theo thứ tự dependency

Khởi động mọi service cùng lúc có thể tạo race condition: worker chạy trước khi identity sẵn sàng, controller reconcile khi inventory chưa được restore, hoặc notification gửi khi ownership mapping chưa đầy đủ.

Một thứ tự tham khảo:

1. Network, DNS và time synchronization.
2. KMS, key service và secret recovery.
3. Identity provider integration và access gateway.
4. Database và object storage authoritative.
5. Schema migration và integrity checks.
6. Policy service và signed policy bundle.
7. Service catalog, ownership và dependency metadata.
8. Queue, event bus và scheduler ở chế độ kiểm soát.
9. Workflow engine và operation state.
10. Provider adapter và resource discovery.
11. Worker/controller theo từng nhóm, bắt đầu ở read-only hoặc paused mode.
12. API và portal.
13. Notification, dashboard và secondary integrations.
14. Mở dần write path sau khi kiểm tra.

Thứ tự thực tế phụ thuộc kiến trúc. Ví dụ, KMS có thể cần trước database restore; identity có thể dùng bootstrap credential độc lập; queue có thể cần restore metadata nhưng chưa consume event cho tới khi worker sẵn sàng.

### 8.1. Khôi phục worker ở trạng thái paused

Sau restore, không nên lập tức cho tất cả worker xử lý backlog. Trước tiên:
- Tắt hoặc giới hạn consumer.
- Đọc operation state và queue offset.
- Xác định job đã hoàn thành ở provider nhưng chưa cập nhật database.
- Reconcile operation với provider request ID.
- Phân loại retry-safe và non-idempotent operation.
- Chỉ resume theo batch khi có evidence.

### 8.2. Khôi phục controller

Controller dùng desired state để reconcile actual state. Nếu desired state restore cũ hơn resource thực tế, controller có thể vô tình xóa hoặc hạ cấp tài nguyên. Giữ controller ở observe-only mode hoặc tạm dừng mutation cho đến khi inventory được đối chiếu.

## 9. Xác minh dữ liệu sau restore

Restore job báo success chỉ xác nhận thao tác kỹ thuật đã hoàn tất. Cần kiểm tra dữ liệu có thể đọc, quan hệ có hợp lệ và snapshot có đúng recovery point.

### 9.1. Kiểm tra integrity

- Database consistency check.
- Foreign key và referential integrity.
- Row count hoặc record count theo bảng quan trọng.
- Sequence/identity value.
- Index validity.
- Object count và checksum.
- Event offset và queue metadata.
- Schema version và migration history.
- Audit sequence và hash chain nếu có.
- Timestamp và clock skew.

### 9.2. Kiểm tra semantic

Một catalog database có thể không lỗi cấu trúc nhưng owner mapping bị thiếu. Kiểm tra semantic cần xác nhận:
- Mỗi service có owner hợp lệ.
- Mỗi resource mapping trỏ tới provider identity đúng.
- Mỗi request có trạng thái hợp lệ.
- Approval gắn đúng request revision.
- Operation checkpoint không vượt quá provider operation đã hoàn tất.
- Dependency graph không có reference mồ côi.
- Policy version được tham chiếu có thể truy xuất.
- Resource lifecycle state không mâu thuẫn.

### 9.3. Đối chiếu recovery point

Ghi rõ backup ID, transaction timestamp, queue offset và replication lag. Nếu các nguồn được restore từ thời điểm khác nhau, cần đánh dấu vùng dữ liệu có thể thiếu hoặc trùng. Không kết luận RPO đạt chỉ dựa trên timestamp của database backup.

## 10. Ba nguồn trạng thái cần đối chiếu

Để hiểu drift, cần phân biệt ba trạng thái:

- **Desired state:** trạng thái được khai báo trong repository, catalog hoặc request đã được duyệt.
- **Recorded state:** trạng thái IDP lưu trong database và inventory.
- **Observed state:** trạng thái đọc trực tiếp từ provider, Kubernetes hoặc hệ thống bên ngoài.

Có thể thêm **operation history** để biết vì sao resource được tạo, sửa hoặc xóa. Đây là bằng chứng về hành động, không thay thế observed state.

~~~mermaid
flowchart TD
    DES[Desired state<br/>Repository, catalog, approved request] --> COMP[Reconciliation engine]
    REC[Recorded state<br/>IDP database and inventory] --> COMP
    OBS[Observed state<br/>Cloud, Kubernetes, provider APIs] --> COMP
    HIST[Operation history<br/>Request, job, audit, provider IDs] --> COMP
    COMP --> CLASS[Classify drift and confidence]
    CLASS -->|Expected| ACCEPT[Update observed metadata]
    CLASS -->|Unknown or risky| REVIEW[Owner review / hold]
    CLASS -->|Approved safe action| PLAN[Create remediation plan]
    PLAN --> GATE[Policy, approval and preconditions]
    GATE --> EXEC[Execute idempotent action]
    EXEC --> VERIFY[Read back actual state]
    VERIFY --> INV[Update inventory and evidence]
~~~

### 10.1. Không chọn một nguồn làm đúng trong mọi trường hợp

Repository có thể chứa desired config nhưng resource được thay đổi hợp lệ qua incident change. Database IDP có thể stale sau sự cố. Provider API có thể trả dữ liệu chưa nhất quán hoặc thiếu metadata. Cần xét source authority theo loại field.

Ví dụ:
- Owner và service relationship có thể lấy từ service catalog đã được phê duyệt.
- Provider resource ID và runtime status phải lấy từ provider.
- Desired configuration lấy từ version-controlled manifest hoặc approved request.
- Operation outcome cần đối chiếu provider operation ID và audit.
- Billing cost lấy từ billing export, không suy ra từ catalog.

### 10.2. Freshness và confidence

Mỗi observed record nên ghi:
- Source.
- Last observed timestamp.
- Provider/resource version hoặc etag.
- Discovery method.
- API result/permission scope.
- Confidence hoặc completeness.
- Error/stale reason nếu có.

Không xem resource là absent nếu API call bị timeout, quyền list thiếu hoặc provider đang eventual consistency. Trạng thái Unknown cần khác với NotFound.

## 11. Resource discovery sau sự cố

Sau restore, discovery cần lấy actual resource từ provider và ghép với inventory.

### 11.1. Phạm vi discovery

- Cloud account/project/subscription.
- Region và availability zone.
- Kubernetes cluster, namespace và object.
- Database, storage, queue và network.
- IAM role, service account và binding.
- Secret, certificate và key metadata.
- Load balancer, DNS và firewall.
- Resource do provider adapter quản lý.
- Resource do team tạo ngoài IDP nhưng được khai báo trong catalog.

### 11.2. Dùng nhiều khóa định danh

Tên hiển thị có thể thay đổi hoặc trùng. Ưu tiên:
- Provider-native immutable ID.
- Account/project/region scope.
- Kubernetes UID và cluster identity.
- ARN/resource URI.
- Creation timestamp.
- Owner/service tag.
- External reference được ghi trong operation record.

Không ghép resource chỉ bằng tên hoặc tag đơn lẻ. Một resource bị thay thế có thể dùng cùng tên nhưng có ID mới; một ID cũ có thể đã bị tái sử dụng trong hệ thống khác.

### 11.3. Discovery có phân trang và giới hạn

Provider API có thể phân trang, throttling hoặc eventual consistency. Discovery cần:
- Theo dõi pagination token.
- Retry với backoff và jitter.
- Giới hạn concurrency theo provider.
- Ghi coverage theo account/region/resource type.
- Phân biệt permission denied với empty result.
- Chạy incremental discovery sau full scan.
- Lưu cursor và timestamp.
- Reconcile lại resource mới thay đổi trong lúc scan.

Không đánh dấu toàn bộ resource là missing khi một phần account/region chưa scan xong.

## 12. Phân loại sai khác sau recovery

Mọi sai khác cần được phân loại trước khi remediation.

| Loại sai khác | Mô tả | Ví dụ |
|---|---|---|
| Missing resource | Inventory ghi có nhưng provider không tìm thấy | Database đã bị xóa |
| Untracked resource | Provider có resource nhưng IDP không ghi nhận | VM được tạo thủ công trong incident |
| Configuration drift | Resource tồn tại nhưng config khác desired | Public access được bật |
| Ownership drift | Owner/tag/service mapping không còn đúng | Resource chuyển team |
| Duplicate resource | Có nhiều resource cho cùng logical purpose | Worker retry tạo database thứ hai |
| Orphan resource | Resource không còn owner/dependency hợp lệ | Load balancer còn sau khi service bị xóa |
| Stale recorded state | Inventory giữ trạng thái cũ | Operation vẫn ở Provisioning dù provider đã Ready |
| Partial resource | Chỉ một phần của workflow thành công | Network tạo xong nhưng database chưa tạo |
| Unknown | Thiếu dữ liệu hoặc kết quả discovery chưa chắc chắn | Provider timeout hoặc permission denied |
| Expected transitional state | Sai khác tạm thời được cho phép trong recovery | Replica đang catch up |

### 12.1. Missing không đồng nghĩa với cần recreate

Resource có thể không xuất hiện vì:
- Discovery chạy sai account hoặc region.
- Permission bị thu hồi.
- Provider API chưa nhất quán.
- Resource đã được rename hoặc replace.
- Resource được chuyển ownership.
- Resource bị xóa thật.
- IDP inventory trỏ sai provider ID.

Trước khi recreate, xác minh scope, provider status, operation history, backup và owner. Recreate database hoặc network resource có thể gây duplicate, data loss hoặc thay đổi endpoint.

### 12.2. Untracked không đồng nghĩa với resource trái phép

Resource có thể được tạo trong incident theo break-glass, bởi automation ngoài IDP hoặc bởi team đang xử lý outage. Cần xác định actor, purpose, approval, owner và có nên import vào catalog hay không.

### 12.3. Orphan cần đánh giá dependency

Một load balancer không có service mapping vẫn có thể phục vụ traffic legacy. Một disk không gắn VM có thể chứa dữ liệu cần giữ. Không xóa orphan chỉ dựa trên tuổi hoặc tag thiếu.

## 13. Workflow reconciliation an toàn

Reconciliation nên chạy theo state machine, có checkpoint và audit.

~~~mermaid
stateDiagram-v2
    [*] --> DiscoveryPending
    DiscoveryPending --> Discovering
    Discovering --> SnapshotRecorded
    SnapshotRecorded --> Comparing
    Comparing --> Classified
    Classified --> NeedsReview
    Classified --> RemediationPlanned
    NeedsReview --> RemediationPlanned
    NeedsReview --> AcceptedException
    RemediationPlanned --> AwaitingApproval
    AwaitingApproval --> Approved
    AwaitingApproval --> Rejected
    Approved --> Executing
    Executing --> Verifying
    Verifying --> Resolved
    Verifying --> NeedsReview
    AcceptedException --> Monitoring
    Resolved --> Monitoring
    Rejected --> Monitoring
    Monitoring --> [*]
~~~

Các bước:

1. **Freeze risky writes:** giới hạn provisioning, deletion và controller mutation nếu state chưa đáng tin.
2. **Discover:** lấy observed resource theo account/region và resource type.
3. **Snapshot:** lưu immutable discovery snapshot cùng timestamp và scope.
4. **Compare:** so desired, recorded, observed và operation history.
5. **Classify:** gán drift type, severity, confidence và owner candidate.
6. **Review:** yêu cầu owner xác nhận với sai khác có impact cao hoặc chưa rõ.
7. **Plan:** tạo remediation action, precondition, approval và rollback.
8. **Execute:** chạy action có idempotency, concurrency control và audit.
9. **Verify:** đọc lại provider state và kiểm tra hậu điều kiện.
10. **Update inventory:** chỉ cập nhật recorded state sau khi observed result được xác minh.
11. **Close:** lưu evidence, exception hoặc follow-up task.

### 13.1. Read-only trước mutation

Sau restore, nên chạy discovery và comparison ở chế độ read-only trước. Chỉ bật remediation khi:
- Coverage đủ.
- Provider identity được xác minh.
- Resource owner đã biết hoặc có quy trình xử lý unknown owner.
- Operation state không còn ambiguous.
- Policy và approval đáp ứng yêu cầu.
- Có recovery/compensation cho action tương ứng.

### 13.2. Tạo remediation plan trước khi thực thi

Plan cần nêu:
- Resource identity và owner.
- Drift type và evidence.
- Desired/observed value.
- Action đề xuất.
- Blast radius.
- Preconditions.
- Approval.
- Idempotency key.
- Rollback hoặc compensation.
- Verification query.
- Timeout và retry policy.

## 14. An toàn khi reconcile và remediation

### 14.1. Idempotency

Một remediation có thể được retry sau timeout. Dùng operation ID hoặc idempotency key ổn định để provider adapter biết action đã được thực hiện chưa. Trước khi tạo resource, query theo external reference và kiểm tra operation history.

### 14.2. Optimistic concurrency

Nếu resource thay đổi giữa lúc discovery và remediation, action dựa trên snapshot cũ có thể ghi đè thay đổi hợp lệ. Dùng etag, generation, resource version hoặc precondition tương đương. Nếu version khác, dừng và compare lại.

### 14.3. Fencing và single writer

Sau failover, controller cũ có thể vẫn hoạt động trong network partition. Dùng leader lease, fencing token hoặc epoch tăng đơn điệu để chỉ controller có quyền hiện tại được thực hiện mutation. Một lock hết hạn đơn thuần không đủ nếu process cũ vẫn giữ credential hoặc connection.

### 14.4. Không xóa tự động resource chưa rõ owner

Với orphan hoặc untracked resource:
- Gắn trạng thái quarantine/needs-owner.
- Giữ nguyên resource trong thời gian điều tra nếu an toàn.
- Xác định actor và dependency.
- Yêu cầu owner nhận trách nhiệm hoặc chứng minh không còn sử dụng.
- Chỉ cleanup khi policy, retention và approval cho phép.

### 14.5. Không recreate resource theo tên

Tên có thể đã được dùng bởi resource mới hoặc có DNS/endpoint phụ thuộc. Recreate cần provider ID mới, state migration, secret update, network validation và consumer coordination.

### 14.6. Không ghi đè desired state bằng observed state một cách mù quáng

Observed config có thể chứa drift trái phép. Import nó thành desired state sẽ hợp thức hóa sai lệch. Cần quyết định field nào được cập nhật từ provider, field nào phải sửa qua repository và field nào cần exception.

## 15. Xử lý operation đang dở sau khi restore

Đây là nguồn tạo duplicate và orphan phổ biến. Một workflow có thể đã gửi request tới provider nhưng mất kết nối trước khi ghi nhận kết quả.

### 15.1. Operation state cần giữ

- Request ID và revision.
- Operation ID và idempotency key.
- Provider request/job ID.
- Target resource ID nếu đã có.
- Worker identity và lease.
- Checkpoint.
- Start/update timestamp.
- Last known provider status.
- Retry count và deadline.
- Result/evidence.

### 15.2. Reconcile operation trước khi retry

Với mỗi operation:
1. Đọc checkpoint và provider request ID.
2. Query provider operation status.
3. Nếu đã thành công, ghi nhận resource ID và verify.
4. Nếu đang chạy, tiếp tục polling theo backoff.
5. Nếu thất bại chắc chắn và retry-safe, cấp execution mới với cùng idempotency identity theo contract.
6. Nếu kết quả không xác định, chuyển NeedsReconciliation.
7. Không tạo operation mới cho cùng logical request khi operation cũ chưa được phân giải.

### 15.3. Queue replay

Queue có thể phát lại event sau restore. Consumer cần:
- Deduplication key.
- Inbox/processed-event store.
- Ordering hoặc sequence check.
- Visibility timeout và lease.
- Dead-letter queue.
- Replay window.
- Event schema version.
- Audit cho event bị bỏ qua hoặc xử lý lại.

Không giả định queue cung cấp exactly-once side effect. Thiết kế consumer để hiệu ứng có thể idempotent và trạng thái provider được xác minh.

## 16. Reconciliation theo từng loại tài nguyên

### 16.1. Compute và Kubernetes

Đối chiếu:
- Cluster identity và version.
- Namespace, workload UID và owner reference.
- Replica count và rollout status.
- Node pool và machine profile.
- Service, ingress và load balancer.
- Persistent volume và claim.
- Service account, role binding và network policy.

Kubernetes object có thể được tạo lại với tên giống nhưng UID khác. Inventory cần cập nhật UID và generation. Trước khi xóa orphan, kiểm tra owner reference, finalizer, persistent volume và traffic.

### 16.2. Database và storage

Đối chiếu:
- Provider resource ID.
- Engine/version và parameter group.
- Encryption key và network endpoint.
- Backup/PITR state.
- Replication/cluster role.
- Database/schema identity.
- Storage size, attachment và snapshot.
- Data classification và owner.

Không recreate database chỉ vì catalog không tìm thấy instance. Có thể database đã được promote ở region DR hoặc provider ID đã thay đổi.

### 16.3. Network và DNS

Đối chiếu:
- VPC/VNet, subnet và route.
- Security group/firewall.
- Load balancer, listener và target.
- DNS record, TTL và zone.
- Private endpoint và peering.
- NAT, gateway và egress policy.
- Certificate binding.

Một route hoặc DNS record có thể được thay đổi khẩn cấp để failover. Ghi nhận temporary change và deadline review trước khi đưa về baseline.

### 16.4. Identity, secret và certificate

Đối chiếu:
- User/service principal và workload identity.
- Role, binding và trust relationship.
- Secret version/reference, không đọc secret value vào inventory log.
- Certificate serial, issuer, expiry và binding.
- KMS key state và policy.
- Token/session còn hiệu lực.
- Credential đã rotate/revoke.

Sau cyber incident, cần kiểm tra credential tồn dư và rotate theo kế hoạch. Không khôi phục secret cũ chỉ để làm cho resource khớp inventory.

### 16.5. Queue và event resource

Đối chiếu:
- Queue/topic identity.
- Partition/offset hoặc sequence.
- Consumer group và subscription.
- Retention, DLQ và retry policy.
- Replication status.
- Backlog và oldest message age.
- Event schema version.

Queue mới có thể mang cùng tên nhưng không có message history. Cần xác định resource identity và recovery semantics trước khi cập nhật catalog.

## 17. Ownership và attribution sau sự cố

Mỗi resource cần owner hoặc trạng thái xử lý rõ. Trong sự cố, resource có thể được tạo bởi on-call, incident commander, platform automation hoặc cloud operator.

Cần kết hợp:
- Provider audit log.
- IDP request/operation record.
- Change/incident ticket.
- Resource tags/labels.
- Service catalog.
- Cloud account/project ownership.
- Identity và session history.

Nếu không xác định được owner, gán trạng thái UnknownOwner và chuyển tới queue xử lý. Không gán resource cho team chỉ vì tên resource chứa tên service. Ownership cần được xác nhận bởi service owner hoặc authority được quy định.

### 17.1. Resource được tạo qua break-glass

Một resource được tạo khẩn cấp có thể hợp lệ nhưng chưa có catalog entry. Cần:
- Liên kết incident ID và actor.
- Xác nhận resource purpose và owner.
- Import metadata vào catalog.
- Đưa configuration cần giữ về source of truth.
- Xác định resource tạm hay lâu dài.
- Đặt expiry và cleanup plan nếu tạm.
- Review security, cost và dependency.

### 17.2. Handover sau recovery

Khi platform team chuyển quyền vận hành về service team, cần ghi rõ resource nào đã được khôi phục, resource nào đang có exception, action nào còn pending và ai chịu trách nhiệm theo dõi. Không đóng incident khi ownership của critical resource vẫn chưa xác định.

## 18. Tích hợp inventory reconciliation với service catalog

Service catalog là nơi developer và operator xem ownership, dependency và lifecycle. Sau recovery, catalog cần thể hiện cả trạng thái ghi nhận lẫn trạng thái quan sát.

Một resource entry có thể lưu:
- Logical resource ID.
- Provider resource ID.
- Resource type và scope.
- Service/team owner.
- Environment và criticality.
- Desired profile/version.
- Observed state và last observed time.
- Recorded state và last update.
- Reconciliation status.
- Drift finding ID.
- Operation/incident reference.
- Exception và expiry.
- Source of truth cho từng thuộc tính.

Không nên thay toàn bộ catalog từ một discovery snapshot duy nhất. Cập nhật theo resource và field sau khi xác minh, giữ audit về giá trị trước/sau và nguồn dữ liệu.
## 19. Quan sát và bằng chứng trong diễn tập

Một exercise cần telemetry để xác định tiến độ và tìm điểm nghẽn.

### 19.1. Recovery timeline

Ghi mốc:
- Incident/exercise declared.
- Recovery decision made.
- Backup selected.
- Restore started/completed.
- Identity available.
- Database validated.
- Queue paused/resumed.
- Worker resumed.
- First successful functional check.
- Inventory discovery completed.
- Drift classification completed.
- Remediation completed.
- Service owner acceptance.
- Normal operation resumed.

Từ đó tính RTO thực tế và thời gian từng bước. Nếu có thời gian chờ approval hoặc provider throttling, ghi riêng để biết bottleneck.

### 19.2. Metrics

| Metric | Ý nghĩa |
|---|---|
| Restore duration | Thời gian restore từng component |
| Achieved RTO/RPO | Kết quả so với mục tiêu |
| Backup verification success | Tỷ lệ backup có thể restore và validate |
| Functional recovery pass rate | Tỷ lệ capability check đạt |
| Recovery dependency wait | Thời gian chờ dependency |
| Operation reconciliation backlog | Số operation chưa phân giải |
| Discovery coverage | Tỷ lệ account/region/resource type đã scan |
| Unknown resource count | Resource chưa xác định owner hoặc purpose |
| Drift count by severity | Sai khác theo mức độ |
| Duplicate/orphan count | Resource trùng hoặc mồ côi |
| Remediation success rate | Tỷ lệ action được verify |
| Reconciliation duration | Thời gian từ discovery đến inventory ổn định |
| Audit completeness | Tỷ lệ operation có evidence liên kết |
| Controller fencing violations | Số lần controller cũ cố mutation |
| Post-recovery incident rate | Sự cố phát sinh sau khi mở lại hoạt động |

### 19.3. Evidence package

Lưu:
- Exercise charter.
- Backup ID và restore logs.
- Checksum/integrity result.
- Functional test result.
- Recovery timeline.
- Discovery snapshot và coverage.
- Drift report.
- Remediation plan và approval.
- Provider audit references.
- Owner signoff.
- Findings và action items.

Evidence cần được bảo vệ theo retention policy và không chứa secret value hoặc dữ liệu nhạy cảm không cần thiết.

## 20. Quy trình diễn tập end-to-end

Một runbook tổng quát:

### Giai đoạn A — Declare và chuẩn bị

1. Incident commander hoặc exercise lead tuyên bố bắt đầu.
2. Xác nhận scenario, scope và safety boundary.
3. Ghi baseline inventory và operation backlog.
4. Chọn backup/recovery point.
5. Kiểm tra key, credential và access.
6. Tạm dừng những write path có thể tạo side effect không kiểm soát.

### Giai đoạn B — Restore

1. Dựng network và dependency nền.
2. Khôi phục key/secret theo quy trình.
3. Restore database/object store.
4. Kiểm tra integrity và semantic consistency.
5. Khôi phục policy, identity integration và catalog.
6. Khôi phục queue/workflow ở chế độ paused.
7. Khởi động provider adapter và read-only discovery.

### Giai đoạn C — Functional validation

1. Xác minh login và authorization.
2. Truy vấn service catalog và owner.
3. Kiểm tra request history và operation state.
4. Thực hiện dry-run hoặc test provisioning trong sandbox.
5. Kiểm tra audit và telemetry.
6. Xác nhận RTO/RPO.

### Giai đoạn D — Resource reconciliation

1. Scan actual resource theo scope.
2. Ghi discovery snapshot.
3. So sánh desired, recorded, observed và operation history.
4. Phân loại missing, untracked, duplicate, orphan, drift và unknown.
5. Xác định owner và blast radius.
6. Tạo remediation plan.
7. Lấy approval theo policy.
8. Thực thi theo batch, idempotency và concurrency guard.
9. Đọc lại provider state.
10. Cập nhật catalog và evidence.

### Giai đoạn E — Resume và close

1. Resume queue và worker theo batch.
2. Theo dõi operation backlog và duplicate event.
3. Mở write path theo từng capability.
4. Xác minh service owner chấp nhận.
5. Đóng exercise hoặc incident.
6. Giao owner cho findings còn mở.
7. Cleanup resource test và credential tạm.
8. Cập nhật runbook và lịch diễn tập tiếp theo.

## 21. Ví dụ: khôi phục provisioning control plane sau mất region

Giả sử region chính mất kết nối. Portal và provisioning API không hoạt động. Worker có một số job đang chờ; một database được tạo ở provider ngay trước khi mất region nhưng IDP chưa ghi nhận provider ID.

### 21.1. Khôi phục control plane

- Chuyển API và portal sang DR region.
- Khôi phục database từ PITR point đã chọn.
- Khôi phục identity integration và policy.
- Giữ queue consumer paused.
- Khởi động catalog và workflow engine.
- Xác minh request, approval và operation history.

### 21.2. Đối chiếu resource

Discovery tìm thấy database mới trong provider account. Inventory không có mapping nhưng operation record có request ID và idempotency key tương ứng. Provider audit cho thấy worker đã gửi create request trước khi region mất kết nối.

Team kiểm tra:
- Database ID và creation timestamp.
- Owner/service tag.
- Network và encryption.
- Operation status.
- Request revision và approval.
- Data initialization status.

Nếu resource đúng với request, cập nhật mapping và đánh dấu operation completed sau khi verify. Không tạo database thứ hai. Nếu resource không khớp hoặc owner không rõ, giữ ở trạng thái needs-review.

### 21.3. Resume backlog

Sau khi phân giải operation ambiguous:
- Đánh dấu event đã xử lý.
- Resume queue theo batch.
- Giữ idempotency key.
- Theo dõi duplicate create và provider throttling.
- Reconcile lần nữa sau khi backlog giảm về mức bình thường.

~~~mermaid
sequenceDiagram
    participant Lead as Incident commander
    participant DR as DR control plane
    participant Queue as Queue/workers
    participant Provider as Cloud provider
    participant Inventory as Reconciliation service
    participant Owner as Service owner

    Lead->>DR: Declare recovery and select restore point
    DR->>Queue: Keep consumers paused
    DR->>DR: Restore catalog, workflow and policy
    DR->>Inventory: Start read-only resource discovery
    Inventory->>Provider: List and inspect actual resources
    Provider-->>Inventory: Resource IDs and observed state
    Inventory->>DR: Compare with restored inventory and operations
    DR-->>Owner: Review ambiguous or untracked resources
    Owner-->>DR: Confirm ownership and intended state
    DR->>Provider: Apply approved remediation if required
    Provider-->>Inventory: Return verified state
    Inventory-->>DR: Update inventory and close findings
    DR->>Queue: Resume workers in controlled batches
~~~

Ví dụ cho thấy operation history và provider audit có thể giúp nhận diện resource đã tạo thành công nhưng chưa được ghi vào inventory. Việc khôi phục mapping phải dựa trên nhiều bằng chứng và xác minh thực tế.

## 22. Failback sau khi region chính phục hồi

Failback có thể phức tạp hơn failover vì hai vùng đã tiếp tục nhận thay đổi trong thời gian hoạt động tách biệt.

Cần:
- Xác định region nào đang giữ write authority.
- Đồng bộ database và object storage.
- Kiểm tra queue/event offset.
- Đối chiếu resource được tạo hoặc thay đổi trong DR.
- Xử lý provider ID hoặc endpoint khác nhau.
- Chuyển DNS/traffic theo kế hoạch.
- Chuyển controller ownership bằng fencing.
- Verify operation backlog và audit.
- Giữ DR region ở trạng thái standby cho đến khi primary ổn định.

Không chuyển write authority chỉ dựa trên việc region chính đã online. Cần xác nhận data convergence, operation reconciliation và single-writer guarantee. Có thể giữ DR region là active trong một khoảng quan sát trước khi failback.

## 23. Tổ chức trách nhiệm và phê duyệt

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander / exercise lead | Điều phối, scope, quyết định pause/resume và kết thúc |
| Platform reliability owner | RTO/RPO, DR design, exercise schedule và findings |
| Database/storage owner | Backup, restore, consistency và retention |
| Identity/security owner | Credential, key, access và containment |
| Platform operator | Control plane, worker, queue và provider adapter |
| Service owner | Xác nhận ownership, desired state và business impact |
| Resource owner | Review drift và phê duyệt remediation |
| Auditor/compliance | Kiểm tra evidence và retention |
| FinOps/platform cost owner | Xác định resource phát sinh và cost impact |

Các action như delete, recreate, detach, rotate key hoặc đổi network cần approval theo policy và risk. Incident commander có thể điều phối nhưng không mặc nhiên là owner của mọi resource hoặc data domain.

## 24. Lịch diễn tập và continuous improvement

Một lịch tham khảo:
- Hàng tháng: tabletop cho incident scenario và access escalation.
- Hàng quý: restore test database/catalog và kiểm tra backup.
- Mỗi quý hoặc nửa năm: service recovery test cho provisioning workflow.
- Hàng năm: full regional recovery rehearsal.
- Sau thay đổi kiến trúc lớn: diễn tập targeted cho dependency mới.
- Sau incident thực tế: replay scenario đã xảy ra và xác minh action item.

Tần suất cần theo criticality, change rate, RTO/RPO và kết quả lần diễn tập trước. Một backup policy thay đổi hoặc KMS rotation có thể cần restore test sớm hơn lịch định kỳ.

### 24.1. Blameless review

Sau exercise, phân biệt:
- Thiết kế không đáp ứng yêu cầu.
- Runbook thiếu hoặc không rõ.
- Quyền truy cập không đủ.
- Backup không dùng được.
- Dependency bị bỏ sót.
- Tooling không có idempotency.
- Inventory không có provider mapping.
- Ownership không rõ.
- Telemetry thiếu.
- Thời gian phối hợp hoặc approval quá dài.

Ghi action item có owner, due date, severity và cách kiểm chứng. Không kết thúc review bằng một danh sách vấn đề không có người chịu trách nhiệm.

### 24.2. Cập nhật recovery knowledge

Sau mỗi exercise:
- Sửa runbook theo kết quả thật.
- Cập nhật dependency graph.
- Cập nhật backup/restore automation.
- Bổ sung test cho failure mode mới.
- Cập nhật owner và escalation.
- Điều chỉnh RTO/RPO nếu mục tiêu không khả thi hoặc business need thay đổi.
- Thêm discovery/reconciliation rule.
- Đưa findings vào backlog platform reliability.

## 25. Những sai lầm thường gặp

### 25.1. Chỉ kiểm tra backup job thành công

Backup job xanh không chứng minh restore được. Thực hiện restore test và kiểm tra semantic data.

### 25.2. Khởi động worker ngay sau restore

Worker có thể replay job và tạo resource trùng. Giữ consumer paused, reconcile operation state rồi resume theo batch.

### 25.3. Coi database inventory là trạng thái thật

Provider resource có thể thay đổi ngoài IDP hoặc operation chưa được ghi nhận. Discovery phải đọc actual state.

### 25.4. Xem permission denied là resource missing

Thiếu quyền list không có nghĩa resource đã bị xóa. Phân biệt Unknown với NotFound.

### 25.5. Tự động xóa mọi orphan

Orphan có thể chứa dữ liệu hoặc đang phục vụ traffic. Xác định owner và dependency trước cleanup.

### 25.6. Recreate resource theo tên cũ

Có thể tạo duplicate hoặc làm thay đổi endpoint. Dùng provider ID, idempotency và operation history.

### 25.7. Reconcile từ snapshot cũ mà không kiểm tra version

Resource có thể đã được cập nhật sau discovery. Dùng etag/generation và re-read trước mutation.

### 25.8. Bỏ qua credential và key recovery

Database restore không hữu ích nếu không giải mã được backup hoặc worker không thể xác thực. Diễn tập key recovery riêng.

### 25.9. Failback quá sớm

Primary online chưa có nghĩa dữ liệu và operation đã đồng bộ. Kiểm tra write authority, event offset và resource convergence.

### 25.10. Không lưu evidence

Không có timeline, restore point, discovery snapshot và approval thì khó chứng minh exercise đạt mục tiêu hoặc audit hành động.

## 26. Lộ trình triển khai năng lực recovery và reconciliation

1. **Inventory capability:** xác định control plane, dependency, authoritative data và external resource.
2. **Định nghĩa RTO/RPO:** đặt mục tiêu theo capability và business impact.
3. **Chuẩn hóa backup:** database, object, configuration, artifact, policy và key.
4. **Xây restore test:** tự động kiểm tra integrity và semantic consistency.
5. **Tạo exercise manifest:** scenario, scope, owner, safety và exit criteria.
6. **Xây recovery runbook:** dependency order, paused worker, identity và queue.
7. **Chuẩn hóa operation state:** provider request ID, idempotency, checkpoint và lease.
8. **Xây discovery inventory:** scan account, region, cluster và provider resource.
9. **Định nghĩa source authority:** desired, recorded, observed và operation history.
10. **Xây drift classifier:** missing, untracked, duplicate, orphan, stale, partial và unknown.
11. **Tạo remediation workflow:** review, approval, precondition, idempotency và verification.
12. **Tích hợp service catalog:** owner, provider ID, observed time và reconciliation status.
13. **Diễn tập failover/failback:** kiểm tra fencing và write authority.
14. **Đo và cải tiến:** RTO/RPO, coverage, drift age, operation backlog và remediation success.

Bắt đầu với một capability quan trọng như catalog hoặc provisioning API. Chứng minh backup restore được, worker resume an toàn và provider resource được đối chiếu chính xác; sau đó mở rộng sang database, network, identity và shared services.

## 27. Checklist trước, trong và sau diễn tập

### Trước diễn tập

- [ ] Có exercise ID, scenario, owner và scope.
- [ ] RTO/RPO và functional acceptance criteria được định nghĩa.
- [ ] Backup, PITR và object artifact đã được kiểm chứng.
- [ ] KMS/secret recovery có quy trình và người có quyền.
- [ ] Dependency order và bootstrap access được ghi.
- [ ] Baseline inventory và operation backlog được lưu.
- [ ] DR environment, quota và network sẵn sàng.
- [ ] Safety boundary và production protection rõ.
- [ ] Người tham gia biết vai trò và escalation.

### Trong khôi phục

- [ ] Ghi recovery point và timeline.
- [ ] Restore theo dependency order.
- [ ] Kiểm tra integrity và semantic consistency.
- [ ] Identity, policy và audit hoạt động.
- [ ] Queue/worker được giữ paused cho đến khi operation được đối chiếu.
- [ ] Functional check đạt trước khi mở write path.
- [ ] RTO/RPO thực tế được ghi lại.

### Sau khôi phục

- [ ] Discovery đã bao phủ account, region và resource type cần thiết.
- [ ] Desired, recorded, observed và operation history được so sánh.
- [ ] Permission denied/timeout được đánh dấu Unknown, không nhầm với Missing.
- [ ] Duplicate, orphan, untracked và partial resource được phân loại.
- [ ] Resource owner được xác nhận.
- [ ] Remediation có precondition, approval và idempotency.
- [ ] Provider state được đọc lại sau remediation.
- [ ] Catalog và audit được cập nhật.
- [ ] Queue/worker resume theo batch và backlog được theo dõi.
- [ ] Credential/resource test được cleanup.
- [ ] Findings có owner, deadline và verification.
- [ ] Runbook và lịch diễn tập được cập nhật.

## 28. Nguyên tắc thực hành

- Diễn tập cả restore dữ liệu, functional recovery và resource reconciliation.
- Đặt RTO/RPO theo capability thay vì một con số chung cho toàn IDP.
- Khôi phục theo dependency order và giữ worker paused cho đến khi operation state rõ.
- Xác minh backup bằng restore test và semantic checks.
- Phân biệt desired, recorded, observed state và operation history.
- Dùng provider-native immutable ID, scope và version để ghép resource.
- Phân biệt Unknown với NotFound; discovery chưa đủ coverage không thể kết luận resource mất.
- Phân loại drift trước remediation.
- Không tự động xóa orphan hoặc recreate resource khi owner và operation outcome chưa rõ.
- Dùng idempotency, optimistic concurrency và fencing cho remediation.
- Đọc lại provider state sau mỗi action và chỉ cập nhật inventory khi đã verify.
- Giữ audit, recovery timeline, discovery snapshot và approval evidence.
- Diễn tập failback và key recovery, không chỉ failover.
- Giao owner và deadline cho mọi finding sau exercise.

Diễn tập khôi phục và đối chiếu tài nguyên thực tế sau sự cố giúp IDP chứng minh cả khả năng phục hồi lẫn tính nhất quán của nền tảng. Recovery đưa control plane và dữ liệu trở lại hoạt động; discovery xác định resource thực tế; reconciliation giải thích sai khác giữa desired, recorded và observed state; remediation đưa hệ thống về trạng thái được phê duyệt với kiểm soát phù hợp. Khi mỗi bước có owner, evidence, idempotency và verification, platform có thể phục hồi có trật tự, hạn chế resource trùng hoặc mồ côi và cải thiện độ tin cậy qua từng lần diễn tập.




