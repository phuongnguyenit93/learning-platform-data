# Quay lại phiên bản nền tảng mà không làm mất trạng thái tài nguyên

## 1. Vì sao rollback nền tảng có thể làm mất trạng thái tài nguyên?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng thường gồm portal, self-service API, workflow engine, controllers/operators, runtime profiles, policy, provider adapters và các dịch vụ quản lý state. Trong khi các thành phần này được nâng cấp, tài nguyên mà chúng quản lý vẫn tồn tại: cluster, namespace, database, bucket, queue, volume, identity binding, network route và application workload.

Giả sử Platform Team nâng control plane từ phiên bản 4 lên 5. Phiên bản mới cập nhật schema resource, thay cách lưu operation state và tạo thêm metadata cho database binding. Sau rollout, controller liên tục reconcile sai một nhóm resource; team muốn quay lại version 4. Nếu chỉ deploy lại image cũ, controller cũ có thể không đọc được schema mới, migration đã đổi storage format, provider đã tạo resource mới hoặc state backend đã tăng revision. Nếu controller cũ thấy resource không có trong state của nó, nó có thể tạo trùng hoặc xóa nhầm. Nếu migration đã thay đổi database hoặc volume, rollback binary không thể tự đảo ngược dữ liệu.

**Rollback phần mềm nền tảng không đồng nghĩa rollback trạng thái tài nguyên.** Mục tiêu là phục hồi capability và behavior của platform trong khi giữ nguyên identity, data, provider resources, ownership, operation history và desired state. Muốn làm được điều đó, phải biết state nằm ở đâu, component nào sở hữu nó, phiên bản nào có thể đọc/ghi nó và những side effect nào đã xảy ra.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt rollback control plane, runtime, provider adapter và resource/data state.
2. Xác định state ownership, source of truth và compatibility boundary.
3. Đánh giá rollback safety dựa trên schema, API, controller và provider behavior.
4. Chuẩn bị snapshot, backup, state lock, migration ledger và recovery evidence.
5. Dừng reconcile hoặc rollout có kiểm soát mà không bỏ mặc resource đang được tạo.
6. Chọn rollback, roll-forward, restore hoặc compensation theo loại state.
7. Khôi phục dependency theo thứ tự và xác minh resource không bị tạo trùng/xóa nhầm.
8. Thiết kế rollback rehearsal, observability và post-incident review.

## 2. Phân biệt platform version với resource state

Một platform release có thể thay nhiều thành phần, nhưng mỗi thành phần có quan hệ khác nhau với state.

| Thành phần | Ví dụ | State liên quan | Rủi ro khi rollback |
| --- | --- | --- | --- |
| Portal/UI | Developer portal, catalog frontend | Cache, user preferences | UI hiển thị sai hoặc gọi API không tương thích |
| Self-service API | Workload/provisioning API | API contract, operation records | Client cũ không hiểu response/state mới |
| Control plane | Workflow engine, reconciler | Desired state, workflow database | Controller cũ diễn giải sai state mới |
| CRD/schema | Resource definitions, conversion webhook | Persisted resource objects | Storage version hoặc field không tương thích |
| Runtime | Kubernetes, node image, container runtime | Pods, volumes, node state | Downgrade không được hỗ trợ hoặc workload disruption |
| Provider adapter | Cloud/database/network adapter | External resource IDs và state mapping | Duplicate create, orphan hoặc destructive update |
| Policy engine | Admission/authorization rules | Policy bindings, exceptions | Resource bị deny hoặc guardrail bị nới |
| State backend | IaC state, metadata database | Resource mapping, serial/revision | State lock/conflict hoặc mất mapping |
| Data service | Database, broker, object storage | Durable application data | Data format/schema không thể downgrade |

Một version number chung của IDP không đủ để quyết định rollback. Cần component matrix cho biết phiên bản từng thành phần, schema version, provider compatibility và resource kinds mà nó quản lý.

## 3. Resource state nằm ở nhiều nơi

State có thể tồn tại trong platform database, Kubernetes API, IaC backend, cloud provider, database engine và ứng dụng. Không có một nút rollback duy nhất bao phủ tất cả.

### Các lớp state

- **Declared state:** cấu hình mong muốn trong Git hoặc self-service request.
- **Control-plane state:** operation, reconciliation cursor, ownership mapping và resource lifecycle.
- **IaC state:** mapping giữa logical resource address và provider object ID.
- **Provider state:** resource thật trên cloud/provider, gồm ID, attributes và lifecycle.
- **Runtime state:** pod, volume attachment, endpoint, lease, leader và connection.
- **Application data:** database rows, object data, event log, queue offsets và checkpoints.
- **Security state:** identity bindings, certificates, trust roots, keys và policy exceptions.
- **Audit state:** ai đã yêu cầu, approve, apply, migrate hoặc recover.

Rollback an toàn phải xác định lớp nào sẽ được giữ nguyên, lớp nào cần restore và lớp nào phải reconcile lại từ nguồn chính thức.

## 4. Desired state, observed state và actual provider state

Ba khái niệm này cần được tách rõ:

| State | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Desired | Điều platform được yêu cầu tạo/duy trì | Database class standard, replicas 3 |
| Observed | Điều controller/provider adapter gần nhất đọc được | Resource phase READY, endpoint đã cấp |
| Actual provider state | Resource và data đang tồn tại trong hệ thống bên ngoài | Cloud database ID, volume ID, object contents |

Controller có thể có observed state stale. IaC state có thể thiếu resource dù provider object vẫn tồn tại. Portal có thể cache status cũ. Vì vậy, trước khi rollback, cần readback từ provider cho resource quan trọng và xác định revision của desired state.

Không dùng observed status làm bằng chứng duy nhất rằng resource tồn tại. Không dùng desired manifest để kết luận provider đã hoàn tất operation.

## 5. Rollback, downgrade, restore và compensation khác nhau

Các thao tác thường bị gọi chung là rollback nhưng có semantics khác.

| Thao tác | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Rollback | Trở về platform artifact/config đã chạy trước | Deploy lại controller image trước |
| Downgrade | Chuyển runtime/provider/database về version thấp hơn | Hạ Kubernetes hoặc database engine |
| Restore | Khôi phục state/data từ snapshot/backup | Restore metadata DB hoặc volume |
| Roll-forward | Tiến tới một version sửa lỗi tương thích state hiện tại | Phát hành controller 5.0.1 |
| Compensation | Thực hiện hành động bù cho side effect đã xảy ra | Xóa resource tạm sau khi xác minh |
| Reconciliation | Đọc actual state rồi đưa desired/observed mapping về nhất quán | Import provider resource vào state backend |

Rollback binary thường ít rủi ro hơn downgrade data store hoặc provider. Nhiều hệ thống chỉ hỗ trợ roll-forward sau khi schema đã được migrate. Chọn hành động dựa trên compatibility và data semantics, không dựa vào tên lệnh.

## 6. Xác định rollback boundary và ownership

Mỗi state store và resource cần một accountable owner.

| State/resource | Owner điển hình | Bằng chứng chính |
| --- | --- | --- |
| Platform release artifact | Platform Engineering | Release manifest/digest |
| Control-plane database | Platform Data/Operations | Snapshot, migration ledger, DB health |
| CRD/resource objects | Runtime Platform | API readback, storage version |
| IaC state | Infrastructure Platform | Backend revision, lock, state lineage |
| Cloud resource | Provider/Cloud Platform | Provider API/resource ID |
| Application database | Service/Data Owner | Backup, schema version, consistency checks |
| Object storage/volume | Storage Platform + Data Owner | Snapshot/restore evidence |
| Identity/certificate | Identity/Security | Key/cert version, trust and audit |
| Operation/job state | Workflow Platform | Operation history, lease and checkpoint |

Platform Team có thể sở hữu controller nhưng không mặc nhiên sở hữu dữ liệu nghiệp vụ trong database mà controller đã provision. Service Owner và Data Owner phải tham gia khi recovery chạm vào application data.

## 7. Đánh giá rollback compatibility trước khi release

Mỗi release nên công bố rollback contract.

### Rollback contract cần có

- Component version hiện tại và version có thể quay lại.
- Schema/storage versions mà mỗi binary đọc/ghi được.
- CRD/API versions và conversion behavior.
- Provider adapter compatibility.
- State backend format và locking semantics.
- External side effects đã xảy ra.
- Downgrade có được vendor/provider hỗ trợ không.
- Resource kinds cần freeze hoặc drain.
- Backup/snapshot requirement.
- Recovery order và owner.
- Stop conditions và rollback deadline.

### Compatibility matrix minh họa

| Component | Version N | Version N+1 | Có thể quay lại N? |
| --- | --- | --- | --- |
| Portal | UI API v2 | UI API v2 + fields mới | Có nếu API giữ compatibility |
| Controller | Reads schema v3 | Reads/writes schema v4 | Chỉ khi v4 còn readable bởi N |
| CRD | Storage v1 | Storage v2 | Cần conversion và storage-version review |
| IaC provider | State schema 7 | State schema 8 | Phải xác nhận provider hỗ trợ state downgrade |
| Runtime profile | profile 3.2 | profile 4.0 | Có nếu workload và runtime còn tương thích |
| Database engine | major 14 | major 15 | Có thể cần restore; binary downgrade thường không đủ |
| Cloud resource | Resource class A | Resource class B | Provider-specific; có thể không reversible |

Không ghi “rollback supported” nếu chỉ test deploy lại image. Phải test binary cũ đọc state sau migration và xử lý resource đã được tạo/đổi trong version mới.

## 8. Expand-migrate-contract giúp giữ đường rollback

Khi thay schema, ưu tiên cách triển khai có giai đoạn tương thích.

1. **Expand:** thêm field/table/version mới mà binary cũ vẫn đọc/ghi được.
2. **Migrate:** dual-read/dual-write có kiểm soát hoặc backfill state.
3. **Switch:** chuyển consumer sang schema mới.
4. **Verify:** kiểm tra dữ liệu, invariants và consumer adoption.
5. **Contract:** chỉ xóa schema cũ sau khi rollback window kết thúc.

Trong rollback window, tránh contract sớm. Nếu version N+1 xóa field mà N cần, binary rollback có thể khởi động nhưng không thể phục hồi behavior.

### Ví dụ

Version N đọc `spec.runtimeClass`. Version N+1 thêm `spec.runtimeProfileRef` và vẫn populate/read legacy field. Sau khi mọi controller/consumer đã chuyển, một release sau mới retire field cũ. Nhờ vậy có thể quay lại N trong giai đoạn đầu nếu N vẫn hiểu state được ghi.

## 9. Database migration và giới hạn downgrade

Database là stateful boundary quan trọng. Rollback application/controller không thể tự khôi phục schema hoặc dữ liệu đã thay đổi.

### Phân loại migration

- Additive: thêm nullable column/table/index có thể tương thích.
- Backfill: populate dữ liệu mới từ dữ liệu cũ.
- Dual-write/read: giữ hai representation trong giai đoạn chuyển.
- Destructive: drop/rename/transform không còn giữ dữ liệu cũ.
- Data rewrite: thay format hoặc encoding.
- Engine upgrade: đổi database engine major/minor version.

### Trước khi migrate

- Có backup/snapshot và restore test.
- Xác định schema version và migration ledger.
- Đo lock duration, table size và replication lag.
- Có plan cho long-running transaction.
- Kiểm tra old/new binaries cùng đọc/ghi.
- Xác định khi nào rollback không còn đơn giản.

Nếu migration đã drop cột hoặc biến đổi dữ liệu mất thông tin, rollback thường cần restore hoặc roll-forward. Đừng chạy down migration tự động trên production khi chưa biết dữ liệu mới đã được ghi vào field đó hay chưa.

## 10. CRD và Kubernetes storage version

Kubernetes API có version phục vụ client và storage version được dùng để lưu object. Thay CRD version có thể làm thay đổi representation của resource.

### Các điểm cần kiểm tra

- Served versions và storage version.
- Conversion webhook availability.
- Stored versions trong CRD status.
- Field pruning/defaulting behavior.
- Unknown fields và preserve-unknown-fields.
- Controller version skew.
- API clients/GitOps manifests.
- Resource instances đã được rewrite hay chưa.

### Vì sao rollback có thể nguy hiểm?

Nếu N+1 ghi object theo schema mới và N không hiểu field/semantics đó, controller cũ có thể bỏ qua field, set default khác hoặc reconcile sai. Chỉ deploy CRD cũ không nhất thiết chuyển các object đã persist về representation cũ.

### Cách xử lý

- Dùng conversion webhook đã được test hai chiều khi cần.
- Giữ served/storage compatibility trong rollback window.
- Snapshot/export resource objects trước migration lớn.
- Kiểm tra conversion round-trip và semantic equivalence.
- Chỉ chuyển storage version sau khi có plan migrate objects và rollback.
- Không xóa conversion webhook trước khi không còn object cần chuyển.

## 11. IaC state backend và resource identity

Terraform-like state hoặc platform state backend ánh xạ resource address với provider object ID. Nếu rollback code mà state đã thay đổi, công cụ có thể đề xuất create/destroy không đúng.

### Bảo vệ state backend

- Dùng remote backend có versioning/backup.
- Dùng lock trong mọi operation write.
- Ghi state lineage, serial/revision và workspace.
- Backup trước provider/schema upgrade.
- Không restore state file cũ trong khi writer còn hoạt động.
- Không chỉnh state thủ công nếu chưa có review và audit.
- Dùng import/reconcile khi provider object tồn tại nhưng state mapping bị thiếu.

### Ví dụ

Code version N quản lý `database.orders`. Version N+1 đổi resource address thành `database.primary` và migrate state mapping. Nếu rollback code N mà không khôi phục mapping tương ứng, plan có thể xem database thật như resource mới hoặc không được quản lý. Cần state migration có mapping hai chiều hoặc giữ alias/compatibility path trong rollback window.

Không đồng nhất rollback source code với rollback state file. State file có thể chứa mapping quan trọng hơn phần code đã đổi.

## 12. Provider resource và external side effects

Provider API có thể tạo resource bên ngoài transaction của control plane. Nếu request timeout, platform không biết resource đã được tạo hay chưa.

### Side effects thường gặp

- Tạo database, bucket, queue hoặc load balancer.
- Gán IAM role/policy.
- Cấp IP, DNS record hoặc certificate.
- Tạo volume/snapshot.
- Thay firewall/network route.
- Mở quota hoặc tăng capacity.
- Gửi event hoặc kích hoạt downstream automation.

### Nguyên tắc rollback

- Query provider bằng idempotency key/resource name/tag.
- Xác định resource ID và ownership trước khi retry.
- Không xóa resource chỉ vì record control plane bị thiếu.
- Ghi external operation ID.
- Dùng compensation có scope cụ thể.
- Xác minh data retention trước destructive cleanup.

Rollback controller không nên tự động delete resource mà controller cũ không nhận diện được. Đưa resource vào `ORPHAN_REVIEW` hoặc import/reconcile nếu ownership được xác nhận.

## 13. Snapshot, backup và restore readiness

Backup chỉ hữu ích nếu restore được trong thời gian yêu cầu và tạo ra state nhất quán.

### Snapshot plan

- Control-plane database snapshot.
- IaC/state backend version.
- CRD/resource export hoặc etcd/provider backup theo platform contract.
- Application database backup do Data Owner quản lý.
- Object storage/volume snapshot.
- Policy/config bundle digest.
- Identity/certificate metadata (không export secret tùy tiện).
- Operation history, queue offsets và checkpoints.

### Restore test

- Restore vào isolated environment.
- Kiểm tra schema/version.
- So sánh record counts và hashes.
- Kiểm tra foreign keys/relationships.
- Verify provider resource references.
- Kiểm tra encryption key/permissions.
- Chạy representative controller reconciliation ở chế độ an toàn.
- Đo thời gian restore và data loss window.

Không tạo snapshot database và state backend ở hai thời điểm khác nhau rồi giả định chúng đồng bộ. Cần consistency barrier hoặc reconciliation plan.

## 14. Freeze và pause reconciliation trước rollback

Khi platform đang gặp lỗi, controller có thể tiếp tục sửa resource và làm state khó phục hồi hơn.

### Thứ tự chuẩn bị

1. Mở incident/change record và chỉ định Incident Commander.
2. Dừng promotion và rollout platform mới.
3. Pause các bulk operations liên quan.
4. Chặn tạo operation mới trên affected capability nếu cần.
5. Xác định controller/worker nào đang giữ lease.
6. Drain operation tới safe point hoặc chuyển sang recovery queue.
7. Freeze destructive reconciliation có thể xóa/thay resource.
8. Giữ read-only inventory và provider access để điều tra.
9. Snapshot state store theo recovery plan.

### Không tắt mọi controller một cách mù quáng

Một số controller duy trì security, network hoặc health-critical function. Pause phải có scope và expiry. Giữ các controller cần thiết để bảo vệ hệ thống, và có người chịu trách nhiệm theo dõi resource trong thời gian freeze.

## 15. Xử lý operation đang chạy

Operation có thể ở trạng thái queued, running, retry wait, blocked hoặc unknown. Không được copy trạng thái sang version cũ rồi giả định worker cũ tiếp tục an toàn.

| Operation state | Hành động trước rollback |
| --- | --- |
| Queued | Tạm dừng nhận, giữ payload/idempotency key và lịch retry |
| Running, safe checkpoint | Drain, ghi checkpoint, revoke lease rồi handoff |
| Running, non-checkpointable | Chờ hoàn tất hoặc cô lập và reconcile provider |
| Retry wait | Bảo toàn attempt count, retry budget và next-attempt time |
| Blocked | Giữ dependency/approval reference, không tự unblock |
| Unknown | Query provider và operation logs trước khi retry |
| Terminal | Giữ history/evidence; không chạy lại |

Dùng fencing token hoặc conditional update để worker cũ không thể commit sau khi operation đã được chuyển owner. Nếu provider không hỗ trợ fencing, dựa vào idempotency key và reconciliation, đồng thời chấp nhận rằng có thể cần manual review.

## 16. Dependency order khi rollback nhiều thành phần

Platform components có dependency graph. Rollback sai thứ tự có thể làm component mới ghi state mà component cũ không đọc được.

### Dependency graph ví dụ

~~~mermaid
flowchart TD
    A[Pause new operations] --> B[Freeze affected reconcilers]
    B --> C[Snapshot control-plane and IaC state]
    C --> D[Restore compatible schema/API layer]
    D --> E[Rollback controller and provider adapter]
    E --> F[Verify provider resource mapping]
    F --> G[Resume canary reconciliation]
    G --> H[Verify health and convergence]
    H --> I[Resume remaining cohorts]
~~~

Thứ tự cụ thể tùy kiến trúc. Có hệ thống phải rollback controller trước rồi schema adapter; hệ thống khác cần giữ conversion layer mới cho tới khi mọi object được đọc an toàn.

### Lập dependency matrix

- Component nào đọc/ghi schema nào?
- Component nào gọi API nào?
- Ai sở hữu resource finalizer?
- Provider adapter version nào hiểu resource attributes?
- Worker nào có thể commit operation?
- Có controller nào tự động xóa resource khi owner reference mất?

Không thực hiện rollback theo danh sách image đơn thuần.

## 17. Quy trình rollback platform có kiểm soát

### Phase A — Assess

- Xác định symptom, affected components và change correlation.
- So sánh release/config/schema revisions.
- Xác định resource/data state có bị thay đổi không.
- Đọc rollback contract và provider support.
- Quyết định rollback, roll-forward hay restore.

### Phase B — Contain

- Dừng rollout và bulk operations.
- Pause scoped reconciliation.
- Drain hoặc fence workers.
- Giữ resource/provider inventory.
- Chặn destructive cleanup.

### Phase C — Protect state

- Snapshot control-plane/state backend.
- Kiểm tra backup/restore evidence.
- Ghi watermarks và migration ledger.
- Chụp provider resource IDs/attributes.
- Ghi current desired/observed revisions.

### Phase D — Restore compatible platform

- Đưa schema/API compatibility layer về trạng thái được binary cũ hỗ trợ.
- Rollback component theo dependency order.
- Pin artifact digest, không dùng alias động.
- Giữ migration metadata nếu cần cho đọc state.
- Không downgrade provider/database nếu chưa có support evidence.

### Phase E — Reconcile safely

- Bắt đầu với canary resource cohort.
- Read actual provider state trước mutation.
- Import/rebind resource nếu state mapping thiếu.
- Verify no duplicate create/delete.
- Resume operations theo checkpoint.
- Mở rộng cohort sau health gates.

### Phase F — Close

- Xác nhận SLO và resource invariants.
- Cập nhật catalog/operation status.
- Ghi incident timeline và recovery evidence.
- Quyết định giữ rollback version hay roll-forward patch.
- Gỡ freeze theo owner và audit.

## 18. Canary rollback và staged recovery

Không nên chuyển toàn bộ platform về version cũ nếu chưa biết version cũ xử lý state hiện tại ra sao.

### Chọn canary

- Một cluster hoặc tenant không critical.
- Một resource của từng kind quan trọng.
- Một operation terminal và một operation queued.
- Một workload stateless và một stateful.
- Một resource có provider side effect gần đây.

### Health gates

- Controller reconcile errors.
- API/operation success rate.
- Provider API calls và throttling.
- Resource identity mapping.
- Duplicate/orphan resource count.
- Database/queue/storage health.
- Workload availability và business SLI.
- Drift và finalizer backlog.
- Audit/event ingestion.

Nếu canary có state unknown, dừng wave. Không coi “controller process healthy” là bằng chứng resource state đúng.

## 19. Rollback runtime profile và shared capability

Runtime profile có thể điều khiển probes, resource limits, shutdown, network và autoscaling. Rollback profile không nhất thiết phải rollback app image.

### Trước khi revert

- So sánh profile digest cũ/mới.
- Xác định workload nào đã adopt version mới.
- Kiểm tra code có phụ thuộc behavior mới không.
- Kiểm tra pod restart, volume mount và connection state.
- Kiểm tra quota/capacity khi revert.
- Xác định field nào cần restart và field nào reload.

### Rollback strategy

- Pin workload về profile digest cũ nếu còn supported.
- Canary trên representative services.
- Dùng rollout rate thấp để tránh restart storm.
- Verify active/observed profile.
- Giữ application data và provider resources nguyên vẹn.
- Nếu profile cũ không tương thích với app mới, roll-forward app/profile pair hoặc dùng compatibility profile.

Không thay alias stable rồi kỳ vọng mọi workload tự trở về đúng version. Lưu version/digest rõ cho từng consumer.

## 20. Rollback policy, identity và certificate

Policy/identity rollback có thể làm giảm bảo mật hoặc làm workload mất khả năng xác thực.

### Policy

- Xác định rule gây lỗi và resource bị ảnh hưởng.
- Ưu tiên revert rule cụ thể thay vì toàn bộ bundle.
- Giữ security baseline không liên quan.
- Dùng temporary exception có scope/expiry nếu cần.
- Theo dõi admission deny và policy bypass.

### Identity/certificate

- Kiểm tra key/certificate cũ còn hợp lệ và chưa compromise.
- Xác minh trust bundle ở client/server.
- Không khôi phục credential đã bị revoke vì compromise.
- Nếu certificate mới đã phát hành, xác định overlap/rotation semantics.
- Cấp credential thay thế nếu cần.
- Verify auth success và audit.

Một security emergency có thể khiến rollback version cũ không được phép. Khi đó cần roll-forward bản sửa hoặc cấu hình tương thích an toàn.

## 21. Rollback network và storage components

Network và storage thường có side effects khó đảo ngược.

### Network

- CNI, gateway, DNS, mesh và firewall versions.
- Route/table changes và connection state.
- IP allocation, NAT, load balancer bindings.
- Network policy enforcement.
- Management-plane reachability.

Rollback cần giữ access path để vận hành, xác minh route và connectivity theo cohort. Không apply allow-all như cách phục hồi mặc định.

### Storage

- CSI driver/controller version.
- Volume attachment/mount state.
- Storage class/provisioner parameters.
- Snapshot/restore capability.
- Filesystem and volume metadata.
- Replication/quorum status.

Không downgrade storage engine/driver nếu vendor/provider không hỗ trợ. Với volume đã thay metadata hoặc format, restore/roll-forward có thể là đường duy nhất. Luôn xác minh data integrity và mount/read/write behavior trước khi resume workload.

## 22. Rollback control-plane database và workflow store

Control-plane database chứa resource records, operation states, locks, event cursors và migration ledger. Restore snapshot có thể làm mất các operation mới hoặc state changes đã xảy ra sau snapshot.

### Cần biết

- Snapshot timestamp và transaction/log watermark.
- Schema version/migration history.
- Active writer và transaction.
- Event/outbox cursor.
- Operation/worker leases.
- Provider resources được tạo sau snapshot.
- State backend serial/revision.
- CDC/replay capability.

### Restore có chọn lọc hay toàn bộ?

Nếu chỉ một table/schema bị hỏng, có thể cân nhắc repair/roll-forward có kiểm soát thay vì restore toàn database. Restore toàn bộ có thể đưa operation về trạng thái trước khi provider resource được tạo, dẫn tới platform tạo trùng khi reconcile. Sau restore, phải reconcile provider resources và operation history.

## 23. Resource finalizers, deletion và orphan protection

Controller có thể dùng finalizer để cleanup external resource trước khi xóa object. Rollback controller cần xem finalizer semantics.

### Rủi ro

- Controller cũ không nhận diện finalizer mới và bỏ qua cleanup.
- Controller mới đã xóa external resource nhưng object chưa cập nhật terminal state.
- Finalizer bị remove thủ công làm resource mồ côi.
- Owner reference thay đổi khiến garbage collection xóa nhầm.
- Retry cleanup tạo side effect lặp.

### Guardrails

- Inventory finalizers trước rollback.
- Giữ controller có khả năng xử lý finalizer hiện hữu.
- Không xóa finalizer để “làm sạch” rollout.
- Verify external resource trước khi cleanup.
- Có orphan detection/reconciliation.
- Ghi manual intervention và approver.

Nếu cần rollback controller, có thể phải giữ compatibility controller/finalizer handler phiên bản mới trong khi phần còn lại quay về version cũ.

## 24. Terraform/provider plugin và state migration

Provider plugin có thể thay schema state, resource address hoặc import behavior. Rollback provider binary có thể không đọc được state do version mới ghi.

### Quy trình an toàn

1. Backup remote state và ghi lineage/serial.
2. Kiểm tra provider version constraints.
3. Đọc migration notes về state upgrade/downgrade.
4. Chạy plan trên state copy hoặc isolated workspace.
5. Kiểm tra resource replacement/destroy proposals.
6. Nếu state đã upgraded, xác định provider cũ có hỗ trợ đọc không.
7. Dùng state migration/import theo hướng dẫn được hỗ trợ.
8. Không apply plan có destructive changes chưa được review.
9. Verify provider object IDs sau operation.

Một plan có nhiều create hoặc destroy sau rollback thường là dấu hiệu state mapping/compatibility sai. Dừng và điều tra thay vì apply để “đưa về đồng bộ”.

## 25. Rollback application database hoặc broker không phải platform rollback

Platform có thể cung cấp database/broker, nhưng state nghiệp vụ thuộc service/data owner. Phải tách trách nhiệm.

### Database

- Kiểm tra schema và engine version.
- Kiểm tra transaction/replication/backup.
- Xác định data đã được ghi theo format mới chưa.
- Chọn roll-forward hoặc restore theo data owner.
- Xác minh business invariants sau recovery.

### Broker/queue

- Giữ message retention và DLQ.
- Không reset consumer offsets tùy tiện.
- Bảo toàn message IDs, ordering và idempotency.
- Reconcile producer/consumer versions.
- Xác minh oldest message age và backlog.

Platform rollback không được xóa database/queue/volume để khớp với state cũ. Khi data format không thể downgrade, giữ data và roll-forward platform/app tới version tương thích.

## 26. Resource identity và import/reconciliation sau rollback

Nếu platform state bị mất hoặc rollback về snapshot cũ, provider resources vẫn có thể tồn tại. Cần tái lập mapping trước khi cho controller create/update.

### Quy trình reconcile

1. Đọc desired resource identity từ catalog/Git.
2. Query provider bằng immutable tags/resource IDs.
3. Match owner, tenant, environment và creation operation.
4. Kiểm tra resource attributes và lifecycle.
5. Import/rebind vào state backend theo mapping đã review.
6. Ghi provenance và reconciliation operation ID.
7. Chạy plan/read-only diff.
8. Chỉ resume reconcile khi no duplicate/destroy risk.

### Không match bằng tên đơn lẻ

Tên có thể trùng giữa region/tenant hoặc đã được tái sử dụng. Dùng provider ID, account/project, region, owner tags và creation metadata. Ambiguous match phải vào manual review.

## 27. Resource state khi rollback bị partial

Một rollback có thể hoàn tất cho một phần cluster/service nhưng fail ở phần khác.

### Biểu diễn status

- `ROLLED_BACK`: component/resource đã về target version và verify.
- `ROLLBACK_PENDING`: đã yêu cầu nhưng chưa áp dụng.
- `ROLLBACK_FAILED`: thao tác thất bại.
- `STATE_RECONCILIATION_REQUIRED`: resource mapping/actual state chưa rõ.
- `ROLL_FORWARD_REQUIRED`: không thể downgrade an toàn.
- `MANUAL_REVIEW`: cần owner quyết định.
- `VERIFIED`: postconditions và health gates đạt.

Không có một trạng thái `SUCCESS` duy nhất cho toàn change nếu từng cohort có kết quả khác nhau. Portal phải hiển thị resource nào đã rollback, resource nào giữ nguyên và resource nào đang cần xử lý.

## 28. Rollback rehearsal và game day

Rollback plan chưa được diễn tập là một giả định.

### Rehearsal cần thử

- Rollback binary khi schema chưa đổi.
- Rollback sau additive schema migration.
- Controller crash giữa provider create và state commit.
- Worker lease hết hạn trong lúc handoff.
- IaC state serial mismatch.
- CRD storage conversion lỗi.
- Provider API timeout với resource đã được tạo.
- Partial cluster rollback.
- Restore control-plane DB và reconcile provider.
- Roll-forward khi downgrade không được hỗ trợ.

### Đo lường

- Time to detect.
- Time to freeze/pause.
- Time to identify writer authority.
- Time to restore compatible control plane.
- Resource reconciliation duration.
- Data loss/duplicate resource count.
- Error budget consumed.
- Manual intervention count.
- RTO/RPO achieved.

Diễn tập trên isolated/sandbox environment hoặc canary có kiểm soát. Không thử destructive restore trên production để kiểm chứng tài liệu.

## 29. Observability trong rollback

Cần correlation giữa platform version, resource state và provider operations.

### Metadata nên gắn vào telemetry

- Platform release ID/component digest.
- Schema/CRD/storage version.
- Controller/provider adapter version.
- Resource ID/tenant/cluster/region.
- Desired/observed generation.
- IaC state lineage/serial reference.
- Operation ID/attempt/fencing token.
- Provider request/resource ID.
- Rollback cohort and phase.

### Metrics

- Reconcile success/error rate.
- Resource create/update/delete rate.
- Duplicate/orphan resource count.
- Unknown operation count.
- Stale worker/fencing rejection.
- State backend lock/conflict errors.
- Provider API throttling/timeouts.
- CRD conversion failures.
- Finalizer backlog.
- Drift count/age.
- Database/queue/storage health.
- Application SLO and business transaction success.

Không đưa secret hoặc raw sensitive payload vào labels. Dùng access-controlled logs/evidence để điều tra từng resource.

## 30. Go/no-go checklist trước khi rollback

### Scope và ownership

- [ ] Incident/change owner và decision authority rõ.
- [ ] Affected platform components và cohorts được xác định.
- [ ] Resource/data owners đã được tham vấn.
- [ ] Desired, observed và actual provider state được phân biệt.
- [ ] Active operations, workers và leases được inventory.

### Compatibility và state protection

- [ ] Binary cũ đọc được schema/storage state hiện tại.
- [ ] CRD/API conversion và storage versions được xác minh.
- [ ] IaC state backup/lineage/serial được lưu.
- [ ] Provider/database downgrade support đã được xác nhận.
- [ ] Backup/snapshot và restore evidence sẵn sàng.
- [ ] Migration ledger và external resource IDs được giữ.
- [ ] Destructive reconciliation/finalizer cleanup được kiểm soát.

### Execution và verification

- [ ] Rollout/operations đã pause đúng scope.
- [ ] Workers đã drain/fence hoặc có recovery plan.
- [ ] Dependency order và artifact digests đã được pin.
- [ ] Canary rollback pass trước khi mở rộng.
- [ ] Resource identity không bị duplicate/orphan.
- [ ] Data integrity và application SLO đạt.
- [ ] Partial rollback/roll-forward state được ghi rõ.
- [ ] Incident evidence và audit được lưu.

## 31. Case study: rollback control plane sau khi resource schema thay đổi

**Bối cảnh:** IDP nâng control plane 4.8 lên 5.0. Release 5.0 cập nhật CRD, controller và provider adapter cho managed database. Sau rollout một cluster, controller báo một số database binding READY nhưng application không kết nối được. Một số operation provision timeout dù provider đã tạo database.

### Bước 1 — Xác định phạm vi

Platform Team dừng rollout ở cluster đầu tiên. Catalog xác định 32 database bindings và 14 operation liên quan. Provider inventory cho thấy 5 database đã tạo nhưng control-plane operation chưa commit resource ID.

### Bước 2 — Phân loại state

- Desired state trong Git vẫn hợp lệ.
- CRD objects đã được ghi storage version mới.
- Control-plane database có operation state mới.
- Provider database thật vẫn tồn tại.
- IaC state của một số resource đã được nâng serial/schema.
- Application data chưa bị thay đổi.

### Bước 3 — Chọn recovery path

Không deploy controller 4.8 ngay vì chưa xác nhận nó đọc được CRD/state mới. Team giữ conversion layer 5.0, export resource objects, backup control-plane DB và state backend. Provider/database engine không bị downgrade.

### Bước 4 — Reconcile operation unknown

Với 14 operation timeout:
- Query provider theo idempotency key/tags.
- Match 5 database đã tạo với service/tenant/operation.
- Import/rebind resource IDs vào control-plane/IaC state.
- Xác nhận các operation còn lại chưa tạo resource trước khi retry.

### Bước 5 — Khôi phục platform

Platform phát hành compatibility patch cho controller để xử lý endpoint/status mapping. Nếu buộc phải rollback controller, giữ conversion adapter đọc schema v2 và ghi theo contract mà controller cũ hiểu. Rollback theo một canary cohort, kiểm tra no duplicate create/delete và database connectivity.

### Bước 6 — Xác minh

- Mỗi database binding có đúng provider resource ID.
- Không có duplicate database.
- Operation history phản ánh chính xác success/unknown/recovered.
- App connectivity, credentials và query health pass.
- IaC state mapping/serial nhất quán.
- Resource desired/observed generation hội tụ.

### Bước 7 — Kết thúc

Platform giữ data/provider versions hiện tại, roll-forward control plane sau khi fix được kiểm chứng và cập nhật rollback contract. Post-incident review bổ sung test cho timeout-after-create, CRD conversion và provider readback.

## 32. Anti-pattern khi rollback platform

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ deploy lại image cũ | Binary không đọc schema/state mới | Kiểm tra compatibility matrix |
| Restore database snapshot mà không reconcile provider | Resource đã tạo bị tạo trùng | Provider inventory và import |
| Downgrade database/provider tùy tiện | Data corruption hoặc unsupported state | Vendor support và restore plan |
| Xóa CRD/resource để rollback | Mất desired state và metadata | Snapshot, conversion và staged migration |
| Resume mọi controller cùng lúc | Reconcile storm/destructive updates | Scoped canary resume |
| Reset operation status | Mất retry history, chạy lại side effect | Preserve operation/attempt state |
| Bỏ finalizer để giải phóng object | Orphan external resources | Finalizer-aware recovery |
| Restore IaC state cũ trong lúc có writer | Split-brain/serial conflict | Lock, quiesce và reconcile |
| Coi timeout là provider chưa tạo resource | Duplicate provisioning | Query theo idempotency key |
| Rollback security credential đã compromise | Mở lại đường tấn công | Issue new credential/roll-forward |
| Apply plan có destroy/create hàng loạt | Xóa nhầm resource | Stop, inspect mapping, read-only plan |
| Đánh dấu rollback thành công khi chỉ process healthy | Resource/data vẫn sai | Postcondition và provider readback |

## 33. Mẫu rollback runbook

~~~text
CHANGE
  change_id: platform-rollback-2026-12
  incident: INC-2048
  current_release: idp-control-plane@5.0.0
  target_release: idp-control-plane@4.8.3
  decision_owner: platform-incident-commander

SCOPE
  clusters: [prod-a]
  capabilities: [database-provisioning]
  resources: [database-bindings]
  excluded: [identity, network, storage]

PROTECT
  - Pause new database provisioning operations.
  - Drain/fence active workers.
  - Snapshot control-plane database and IaC state.
  - Export CRD/resource objects and migration ledger.
  - Inventory provider resource IDs.

COMPATIBILITY
  - Confirm target controller reads current schema.
  - Keep conversion adapter if required.
  - Do not downgrade managed database engine.
  - Pin immutable artifact digests.

EXECUTE
  - Roll back one canary controller cohort.
  - Reconcile provider IDs before enabling create.
  - Verify binding status and application connectivity.
  - Expand only after health gates pass.

VERIFY
  - No duplicate or orphan databases.
  - Operation history and retry counts preserved.
  - IaC state lineage/serial valid.
  - Data integrity and service SLO healthy.

RECOVERY
  - If target version cannot read state, stop and roll forward.
  - Escalate ambiguous provider resources to manual review.
  - Keep source snapshots through recovery window.
~~~

Runbook là mẫu cần được điền bằng resource IDs, snapshot references, owners và thresholds thực tế trước khi dùng.

## 34. Checklist sau rollback

- [ ] Platform component versions và digests đúng target.
- [ ] Schema/CRD conversion layer còn hỗ trợ resource objects hiện hữu.
- [ ] Controller chỉ reconcile sau khi state compatibility được xác nhận.
- [ ] Provider resource IDs và ownership mapping được kiểm chứng.
- [ ] IaC state lineage/serial và lock state hợp lệ.
- [ ] Operation history, attempts, leases và checkpoints được bảo toàn.
- [ ] Database, queue, volume và object data integrity được xác nhận.
- [ ] No duplicate/orphan resource hoặc finalizer backlog bất thường.
- [ ] Desired/observed/actual state hội tụ.
- [ ] Application SLO và business paths hoạt động.
- [ ] Emergency overrides/freeze có owner và expiry.
- [ ] Backup, audit, incident timeline và recovery evidence được lưu.
- [ ] Quyết định roll-forward hoặc giữ rollback version có owner.
- [ ] Rollback contract và test suite được cập nhật.

### Câu hỏi tự luyện

1. Vì sao rollback platform binary không tự khôi phục resource state?
2. Phân biệt desired, observed và actual provider state.
3. Khi nào rollback khác downgrade và restore?
4. Vì sao Expand-Migrate-Contract giúp giữ rollback window?
5. Điều gì có thể xảy ra nếu controller cũ đọc CRD storage version mới?
6. Tại sao không nên restore IaC state cũ khi provider resources vẫn tiếp tục thay đổi?
7. Làm thế nào xử lý timeout sau khi provider đã tạo resource?
8. Vì sao cần pause/fence worker trước khi chuyển operation ownership?
9. Khi nào phải roll-forward thay vì rollback database schema?
10. Resource finalizer có thể làm rollback controller nguy hiểm ra sao?
11. Bằng chứng nào cho phép resume reconciliation sau rollback?
12. Những gì phải được kiểm tra trước khi tuyên bố resource state được bảo toàn?

**Kết luận:** quay lại phiên bản nền tảng an toàn đòi hỏi tách artifact rollback khỏi resource/data recovery. IDP cần biết state nằm ở đâu, ai sở hữu, binary cũ có đọc được schema hiện tại không, provider side effects nào đã xảy ra và operation nào còn chạy. Hãy freeze đúng phạm vi, bảo vệ snapshot/state backend, giữ conversion/compatibility layer khi cần, rollback theo dependency order, reconcile provider resources trước khi resume controller và xác minh invariants sau từng cohort. Nếu schema hoặc data không thể downgrade an toàn, roll-forward hoặc restore theo contract là lựa chọn đúng. Chỉ sign-off khi identity, data, operation history, desired/observed state và application behavior đều được kiểm chứng.
