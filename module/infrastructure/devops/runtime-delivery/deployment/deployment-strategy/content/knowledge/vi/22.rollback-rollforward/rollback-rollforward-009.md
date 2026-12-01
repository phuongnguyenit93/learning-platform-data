# Giữ bằng chứng, chặn phát hành lại bản lỗi và thông báo trạng thái xử lý

Sau khi rollback hoặc quyết định roll-forward, công việc vận hành vẫn chưa kết thúc. Nhóm cần giữ đủ bằng chứng để hiểu điều gì đã xảy ra, bảo đảm đúng artifact gây lỗi không bị pipeline hoặc GitOps tự động phát hành lại, và cập nhật trạng thái xử lý nhất quán cho những người bị ảnh hưởng. Nếu xóa Pod, ghi đè image tag, dọn log hoặc để pipeline retry tự động, bằng chứng quan trọng có thể biến mất và sự cố có thể tái diễn dù traffic vừa được chuyển về phiên bản cũ.

Bài học này tập trung vào ba việc phải làm xuyên suốt một incident phát hành: **bảo toàn bằng chứng**, **ngăn tái triển khai artifact/configuration đã gây lỗi**, và **truyền đạt trạng thái xử lý rõ ràng**. Nội dung áp dụng cho Recreate, Rolling Update, Blue-Green và Canary trên Kubernetes hoặc cloud; đồng thời phân biệt rollback (quay lại trạng thái đã biết là an toàn) với roll-forward (sửa và phát hành một phiên bản mới).

```mermaid
flowchart TD
    A[Phát hiện regression sau release] --> B[Contain: pause rollout / giảm traffic]
    B --> C[Preserve: snapshot artifact, config, logs, traces, metrics]
    C --> D[Đánh giá schema, dữ liệu và side effects]
    D --> E{Rollback an toàn?}
    E -- Có --> F[Rollback về artifact đã xác minh]
    E -- Không --> G[Contain và chuẩn bị roll-forward]
    F --> H[Block digest lỗi + dừng auto-promotion]
    G --> H
    H --> I[Sửa GitOps desired state / quarantine artifact]
    I --> J[Verify SLO, business data và reconciliation]
    J --> K[Thông báo trạng thái + cập nhật timeline]
    K --> L[Close incident, lưu evidence và action items]
```

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định bằng chứng cần giữ trước và sau khi rollback/roll-forward.
2. Lập timeline sự cố, liên kết release ID, image digest, config, migration, log, trace và metrics.
3. Bảo vệ tính toàn vẹn, quyền truy cập, retention và chain of custody của evidence.
4. Phân biệt artifact lỗi với tag, commit, build, cấu hình và rollout revision.
5. Chặn pipeline, GitOps và cơ chế tự động retry/promote phát hành lại bản lỗi.
6. Chọn rollback hay roll-forward dựa trên khả năng tương thích dữ liệu và trạng thái side effect.
7. Viết cập nhật trạng thái cho kỹ thuật, quản lý và người dùng theo mức độ ảnh hưởng.
8. Đóng incident với quyết định, bằng chứng, owner và hành động ngăn tái diễn.

## 1. Vì sao cần giữ bằng chứng sau khi xử lý sự cố?

### 1.1. Khôi phục dịch vụ và điều tra nguyên nhân là hai mục tiêu khác nhau

Rollback có thể đưa traffic về bản cũ và khôi phục SLO, nhưng chưa trả lời được:

- Artifact hoặc thay đổi nào gây regression?
- Lỗi bắt đầu sau bước rollout, config change hay database migration nào?
- Phiên bản cũ và mới đã cùng xử lý request/message trong bao lâu?
- Có dữ liệu sai, giao dịch trùng hoặc side effect đã xảy ra không?
- Pipeline nào có thể tự động chạy lại release?
- Các điều kiện nào phải đạt trước khi cho phép phát hành lại?

Nếu chỉ ghi “đã rollback, hệ thống ổn”, nhóm có thể mất cơ hội xác định root cause và tái diễn cùng lỗi ở lần phát hành sau.

### 1.2. Rollback có thể làm mất trạng thái dễ quan sát

Khi Pod cũ bị xóa hoặc ReplicaSet bị scale về 0, log cục bộ, process state, temporary file và thông tin runtime có thể không còn truy cập. Một số nền tảng giữ container logs trong thời gian giới hạn. Trace có thể bị sampling; metrics có thể được downsample; event Kubernetes có retention ngắn. Image tag có thể bị đẩy sang digest khác.

Vì vậy, cần xác định evidence cần thu thập trước khi thay đổi trạng thái. Không trì hoãn containment nếu người dùng đang bị ảnh hưởng nghiêm trọng; hãy thu thập nhanh những dữ liệu thiết yếu trong lúc thực hiện biện pháp giảm tác động.

### 1.3. Evidence phục vụ nhiều mục đích

- Điều tra kỹ thuật và tái hiện lỗi.
- Đối soát dữ liệu, giao dịch và side effect.
- Kiểm tra bảo mật hoặc quyền truy cập nếu có dấu hiệu liên quan.
- Giải thích quyết định rollback/roll-forward.
- Đáp ứng yêu cầu audit, khách hàng hoặc quy định lưu trữ.
- Xây dựng test hồi quy và cải thiện release gate.

Không phải incident nào cũng cần forensic collection ở mức điều tra bảo mật. Thu thập theo mức độ, chính sách lưu trữ và quyền truy cập; tránh sao chép dữ liệu nhạy cảm vượt nhu cầu.

## 2. Phân biệt rollback, roll-forward và containment

### 2.1. Rollback

Rollback chuyển traffic hoặc workload về một phiên bản/cấu hình trước đó đã được xác minh là an toàn. Ví dụ:

- Kubernetes Deployment quay về revision trước.
- Blue-Green chuyển traffic từ Green về Blue.
- Canary giảm weight về 0% hoặc Stable.
- Recreate triển khai lại artifact cũ đã được xác minh.
- Tắt feature flag để vô hiệu hóa nhánh hành vi mới.

Rollback ứng dụng không tự động hoàn tác database migration, message đã phát, dữ liệu đã ghi hoặc side effect ở hệ thống bên ngoài. Trước khi rollback, kiểm tra compatibility của code cũ với schema và dữ liệu hiện tại.

### 2.2. Roll-forward

Roll-forward sửa lỗi và phát hành một artifact mới, thường dựa trên code/config đã sửa. Cách này phù hợp khi:

- Schema hoặc dữ liệu đã thay đổi khiến bản cũ không thể chạy an toàn.
- Migration không thể đảo ngược đơn giản.
- Phiên bản cũ có lỗ hổng hoặc lỗi khác cần khắc phục.
- Một hotfix nhỏ có thể khôi phục hành vi nhanh hơn việc restore dữ liệu.

Roll-forward phải tạo build/artifact mới có identity riêng. Không sửa nội dung bên trong image đã phát hành hoặc tái sử dụng digest cũ cho code khác. Chạy test cần thiết, kiểm tra migration compatibility và triển khai với gate phù hợp.

### 2.3. Containment

Containment là biện pháp giới hạn tác động trong khi chưa quyết định hoặc chưa thể rollback hoàn toàn:

- Dừng tăng traffic Canary.
- Đưa traffic candidate về 0%.
- Tắt feature flag gây lỗi.
- Tạm dừng consumer hoặc scheduler tạo side effect mới.
- Chặn một route hoặc job type bị ảnh hưởng.
- Pause pipeline promotion hoặc GitOps sync của service liên quan.
- Áp dụng rate limit/load shedding để bảo vệ dependency.

Containment cần có phạm vi, thời hạn, owner và điều kiện gỡ bỏ. Không để một biện pháp tạm thời tồn tại vô thời hạn mà không có quyết định chính thức.

### 2.4. Chọn hành động theo trạng thái dữ liệu

| Tình trạng | Hành động thường cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Chỉ code lỗi, schema/dữ liệu chưa đổi | Rollback code hoặc traffic | Artifact cũ còn tương thích và đã được kiểm chứng |
| Feature mới gây lỗi, flag có thể tắt an toàn | Disable flag/containment | Nhánh cũ hoạt động với dữ liệu hiện tại |
| Schema expand tương thích cả hai version | Rollback code có thể phù hợp | Code cũ đọc/ghi được schema đã expand |
| Schema đã contract hoặc dữ liệu dùng semantics mới | Roll-forward/adapter/restore có kiểm soát | RPO, dữ liệu phát sinh và khả năng phục hồi |
| Side effect bên ngoài đã xảy ra | Containment + reconciliation | Payment/email/webhook đã thực hiện tới đâu |
| Có dấu hiệu security/data exposure | Containment và quy trình incident chuyên trách | Phạm vi dữ liệu, quyền truy cập, nghĩa vụ thông báo |

Không chọn rollback chỉ vì thao tác kỹ thuật nhanh. Một rollback không tương thích có thể làm lỗi nặng hơn hoặc mất dữ liệu hợp lệ.

## 3. Xác định bộ bằng chứng cần giữ

### 3.1. Release và artifact identity

Ghi lại:

- Service, environment, cluster, namespace và region.
- Release ID, application version và build ID.
- Git commit SHA và repository/ref đã build.
- Container image repository và immutable digest.
- SBOM, build provenance và chữ ký artifact nếu có.
- Deployment/ReplicaSet revision hoặc Blue/Green slot.
- Traffic weight, thời điểm bắt đầu/kết thúc mỗi stage.
- Người hoặc automation khởi tạo, promote, pause và rollback.

Image tag như `2.8.1` hoặc `latest` có thể bị thay đổi tùy registry policy; image digest mới là identity bất biến của nội dung image. Hãy lưu cả tag để dễ đọc và digest để xác định chính xác artifact.

### 3.2. Kubernetes và cloud state

Thu thập snapshot phù hợp:

- Deployment, ReplicaSet, Pod, StatefulSet/Job nếu liên quan.
- Pod UID, node, container image ID/digest và termination reason.
- Events, rollout history, status conditions và probe failures.
- Service, EndpointSlice, Ingress/Gateway và traffic routing configuration.
- HPA, PDB, resource requests/limits và autoscaling events.
- ConfigMap/Secret version hoặc checksum; không sao chép secret value vào evidence thông thường.
- Cloud load balancer target health, deployment event và audit event.

Nếu cần lệnh snapshot Kubernetes, ví dụ:

```bash
kubectl -n production get deployment orders-api -o yaml
kubectl -n production get rs,pods -l app=orders-api -o wide
kubectl -n production rollout history deployment/orders-api
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api -o yaml
```

Các lệnh chỉ đọc trạng thái hiện tại và có thể không khôi phục được trạng thái đã biến mất. Thu thập trước khi xóa Pod/ReplicaSet hoặc thay đổi routing nếu thời gian cho phép. Output có thể chứa annotation/config nhạy cảm; kiểm tra và redaction trước khi lưu hoặc chia sẻ.

### 3.3. Logs, traces và metrics

Giữ dữ liệu trong khoảng thời gian bao phủ trước, trong và sau rollout:

- Application logs có cấu trúc, error type, trace ID/span ID và version.
- Gateway/Ingress/load balancer access logs.
- Distributed traces đại diện cho request lỗi, chậm và thành công.
- Metrics error rate, latency p50/p95/p99, request volume, saturation và dependency health.
- Queue depth, oldest message age, retry, redelivery và dead-letter nếu có worker.
- Health probe failure, restart, OOMKill và scheduling events.
- Deployment annotations, traffic weights, feature flag và config revision.

Lưu query, filter, time range và sampling policy cùng với kết quả. Một ảnh chụp dashboard không thay thế dữ liệu gốc hoặc truy vấn có thể tái lập, nhưng hữu ích để ghi nhận trạng thái tại thời điểm quyết định.

### 3.4. Database, migration và dữ liệu nghiệp vụ

Nếu release có thay đổi dữ liệu, giữ:

- Migration ID/version, checksum và thời điểm bắt đầu/kết thúc.
- Schema version trước/sau và trạng thái migration.
- Lock wait, query duration, database error và replication lag.
- Backfill checkpoint, row count, validation result và số record lỗi.
- Số giao dịch tạo/sửa/hủy trong khoảng sự cố.
- Aggregate/đối soát nghiệp vụ đã masking hoặc tổng hợp.
- Quyết định về backup/PITR và mốc thời gian có thể phục hồi.

Không tạo bản dump toàn bộ database chỉ vì muốn “giữ bằng chứng”. Snapshot dữ liệu phải tuân thủ quyền, mã hóa, retention và quy trình phục hồi; ưu tiên aggregate, bản sao có kiểm soát hoặc truy vấn read-only khi đủ để điều tra.

### 3.5. Pipeline và thay đổi cấu hình

Giữ:

- Pipeline run ID, job logs, runner identity và kết quả từng stage.
- Test report, skipped/flaky test, security scan và artifact attestation.
- GitOps commit/revision, sync status và diff trước/sau.
- Helm chart version, values checksum và rendered manifest.
- Feature flag state, targeting rule và thời điểm bật/tắt.
- Approval record, manual override và actor.
- Admission policy hoặc release gate decision.

Một bản phát hành có thể lỗi do config hoặc migration đi kèm, không chỉ do binary. Vì vậy, evidence phải phản ánh toàn bộ change set.

## 4. Bảo toàn tính toàn vẹn và chain of custody

### 4.1. Ghi nhận nguồn gốc evidence

Với mỗi artifact evidence, ghi:

- Evidence ID duy nhất.
- Loại evidence và mô tả ngắn.
- Nguồn tạo ra (cluster, system, tool hoặc query).
- Người/automation thu thập.
- Timestamp UTC và khoảng thời gian dữ liệu.
- Release ID/incident ID liên quan.
- Hash checksum nếu file hoặc snapshot cần bảo đảm integrity.
- Vị trí lưu và chính sách retention.

Chain of custody là lịch sử ai thu thập, truy cập, sao chép hoặc chuyển evidence và vào thời điểm nào. Với incident có yêu cầu pháp lý/bảo mật, làm theo quy trình của đội chuyên trách; không tự ý thay đổi metadata hoặc chỉnh sửa bản gốc.

### 4.2. Hash file để phát hiện thay đổi

Ví dụ PowerShell tạo SHA-256 cho một file evidence:

```powershell
Get-FileHash -LiteralPath '.\evidence\deployment.yaml' -Algorithm SHA256
```

Ví dụ Linux:

```bash
sha256sum evidence/deployment.yaml
```

Lưu hash cùng manifest evidence. Hash giúp phát hiện file bị thay đổi sau khi thu thập; nó không chứng minh nguồn gốc ban đầu đúng hoặc người thu thập có quyền. Với yêu cầu cao hơn, dùng storage có versioning/immutability, audit access và chữ ký số theo policy.

### 4.3. Giữ bản gốc và bản đã redaction riêng

Nếu log hoặc manifest có token, secret, PII hoặc thông tin khách hàng:

1. Hạn chế quyền truy cập bản gốc.
2. Lưu bản gốc ở nơi được phê duyệt với encryption và audit.
3. Tạo bản redacted riêng cho review/chia sẻ.
4. Ghi lại ai redaction, rule nào được áp dụng và hash của từng bản.
5. Không ghi secret vào ticket, chat status hoặc tài liệu đào tạo.

Không xóa bản gốc chỉ vì đã tạo bản redacted nếu retention/legal hold yêu cầu giữ. Ngược lại, không giữ dữ liệu nhạy cảm lâu hơn policy cho phép.

### 4.4. Đồng bộ thời gian và timeline

Ghi timestamp theo UTC, giữ timezone gốc nếu hệ thống nguồn dùng múi giờ khác. Phân biệt event time với ingestion time; log shipper có thể gửi dữ liệu trễ. Đối chiếu clock skew giữa node, application và cloud control plane. Timeline cần ghi rõ:

- Khi build/artifact được tạo.
- Khi deployment bắt đầu và Pod mới Ready.
- Khi traffic/feature flag thay đổi.
- Khi alert đầu tiên xuất hiện.
- Khi containment/rollback/roll-forward bắt đầu và hoàn tất.
- Khi SLO phục hồi và incident được chuyển sang monitoring/resolved.

Không sắp xếp sự kiện chỉ dựa trên thứ tự log hiển thị nếu nguồn có clock skew hoặc ingestion delay.

## 5. Quy trình thu thập evidence khi incident đang diễn ra

### 5.1. Ưu tiên containment trước khi hệ thống tiếp tục hư hại

Nếu lỗi đang ảnh hưởng người dùng, bảo vệ dịch vụ trước. Có thể giảm traffic candidate, tắt flag, pause rollout hoặc rollback ngay theo runbook. Thu thập evidence thiết yếu song song nếu có người phụ trách; không để việc tạo bộ hồ sơ hoàn hảo trì hoãn hành động giảm tác động.

### 5.2. Bộ evidence tối thiểu trước rollback

Nếu thời gian rất ngắn, ưu tiên ghi lại:

1. Release ID, version, image digest và rollout revision.
2. Traffic weight, thời điểm candidate bắt đầu nhận traffic và thời điểm lỗi xuất hiện.
3. Alert/metric snapshot: error rate, latency, request count và dependency saturation.
4. Một số trace lỗi/chậm và trace thành công đối chứng.
5. Logs theo trace ID, error type và Pod UID.
6. Pod/container status, image ID, restart reason và deployment events.
7. Config/feature flag revision và migration state.

Sau khi dịch vụ ổn định, bổ sung pipeline run, test reports, query, dữ liệu đối soát và thông tin chain of custody.

### 5.3. Tạo timeline sự cố

Ví dụ:

| Thời điểm UTC | Sự kiện | Evidence |
| --- | --- | --- |
| 09:00 | Candidate 2.8.1 bắt đầu nhận 5% traffic | Release ID, image digest, routing snapshot |
| 09:06 | 5xx ở `POST /orders` vượt ngưỡng | Metrics query, alert ID |
| 09:08 | Trace cho thấy inventory call timeout | Trace ID, span và correlated logs |
| 09:10 | Dừng tăng Canary, giữ traffic 5% | Rollout controller event, actor |
| 09:13 | Giảm candidate về 0% | Traffic routing snapshot |
| 09:18 | Error rate trở về baseline | Metrics sau containment |
| 09:25 | Incident chuyển sang monitoring | Status update và owner |

Thời gian và số liệu trong bảng chỉ minh họa. Timeline thực tế phải dùng bằng chứng đã thu thập, không điền thời gian giả định.

### 5.4. Ghi rõ điều gì chưa biết

Incident record cần phân biệt:

- **Confirmed:** có log/metric/trace hoặc đối soát xác nhận.
- **Likely:** giả thuyết được hỗ trợ nhưng chưa loại trừ nguyên nhân khác.
- **Unknown:** chưa có dữ liệu hoặc chưa kiểm tra.

Không biến tương quan thời gian thành kết luận root cause. Ví dụ lỗi xuất hiện sau rollout không đủ chứng minh code mới gây lỗi nếu cùng lúc có migration, config hoặc dependency outage.

## 6. Chặn phát hành lại đúng artifact đã gây lỗi

### 6.1. Chặn theo immutable identity

Một tag như `orders-api:2.8.1` có thể trỏ tới digest khác nếu registry cho phép overwrite. Khi xác định artifact lỗi, ghi và block theo:

- Image digest bất biến.
- Build ID/provenance và commit SHA.
- Release ID và pipeline run ID.
- Config/chart/manifest revision nếu lỗi gắn với cấu hình.

Không chỉ block một tag dễ thay đổi. Cũng không block mọi commit hoặc toàn bộ service vô thời hạn nếu lỗi chỉ thuộc một artifact cụ thể; phạm vi block phải có lý do, owner và thời hạn review.

### 6.2. Freeze promotion, không nhất thiết dừng mọi pipeline

Có thể pause pipeline promotion hoặc release lock cho service/environment bị ảnh hưởng. Phân biệt:

- Build pipeline tạo artifact mới.
- Test/scan pipeline xác minh artifact.
- Promotion pipeline đưa artifact qua môi trường.
- Deployment controller/GitOps đồng bộ desired state.

Trong nhiều trường hợp, cần dừng promotion/deployment tự động của release lỗi, trong khi vẫn cho phép build/test một hotfix mới theo quy trình khẩn cấp. Không vô hiệu hóa toàn bộ CI/CD của tổ chức nếu phạm vi incident chỉ là một service.

### 6.3. Dừng retry và auto-promotion

Kiểm tra các cơ chế có thể tự chạy lại:

- Pipeline retry khi stage deploy timeout.
- Auto-promotion sau khi smoke test pass.
- Progressive delivery controller tự tăng traffic.
- Scheduled deployment hoặc release train.
- GitOps controller liên tục reconcile desired state.
- Rollback automation hoặc remediation job có thể áp dụng lại manifest cũ.
- Bot mở lại rollout khi metric trở về bình thường.

Pause hoặc vô hiệu hóa cơ chế phù hợp theo runbook, ghi lại trạng thái trước/sau và người thực hiện. Đảm bảo controller không tự đưa digest lỗi trở lại sau khi thao tác thủ công.

### 6.4. GitOps: sửa desired state, không chỉ sửa live cluster

Nếu Git là nguồn desired state, thay đổi trực tiếp cluster có thể bị controller reconcile ngược lại. Khi rollback:

1. Xác định repository/path/branch quản lý workload.
2. Revert hoặc sửa commit desired state theo quy trình review.
3. Xác minh image digest/config/traffic policy mới là trạng thái mong muốn.
4. Theo dõi sync status và controller events.
5. Chỉ mở lại auto-sync/promotion khi release lỗi đã bị loại khỏi desired state hoặc có policy ngăn áp dụng.

Không chỉ pause sync mà quên sửa desired state; khi bật lại, controller có thể triển khai lại bản lỗi. Ngược lại, không xóa lịch sử commit vì cần giữ audit trail.

### 6.5. Quarantine artifact và giữ khả năng điều tra

Artifact lỗi có thể được đánh dấu quarantined/blocked trong release catalog hoặc registry policy, nhưng không nên xóa ngay. Giữ artifact trong vùng cách ly theo retention để điều tra, so sánh hoặc tái hiện. Chặn quyền promote/deploy; chỉ cho phép truy cập có kiểm soát.

Nếu artifact chứa lỗ hổng hoặc secret, thực hiện quy trình security incident riêng để thu hồi, hạn chế truy cập hoặc xóa theo policy. Không tự ý xóa bằng chứng cần thiết.

### 6.6. Allowlist cho bản sửa lỗi

Sau khi có hotfix, cho phép promote artifact mới theo immutable digest, gắn release ID mới và kết quả test tương ứng. Không tái sử dụng tag lỗi nếu nó làm mất khả năng phân biệt artifact; nếu quy ước tag yêu cầu tên version, cần bảo đảm registry immutability và ghi digest trong release record.

## 7. Ngăn tái phát hành theo từng deployment strategy

### 7.1. Recreate

Recreate dừng workload cũ trước khi tạo workload mới. Sau rollback, xác minh Deployment/manifest mong muốn trỏ tới digest an toàn; kiểm tra job hoặc automation khác không còn tham chiếu digest lỗi. Nếu chỉ sửa live Deployment nhưng GitOps vẫn giữ image lỗi, lần reconcile tiếp theo có thể phát hành lại.

### 7.2. Rolling Update

Rolling Update có thể tiếp tục tiến trình rollout nếu controller vẫn thấy Pod template candidate trong desired state. Sau khi quyết định dừng:

- Pause rollout nếu controller hỗ trợ và policy yêu cầu.
- Revert Pod template về digest an toàn.
- Xác minh ReplicaSet candidate không còn được scale lên.
- Kiểm tra HPA/automation không tạo Pod từ template lỗi.
- Ghi lại revision bị block và revision rollback.

### 7.3. Blue-Green

Sau khi chuyển traffic về Blue, Green có thể vẫn tồn tại. Đánh dấu Green release là blocked, giữ evidence, ngăn router hoặc deployment automation tự cutover lại. Chỉ xóa Green sau khi evidence và yêu cầu điều tra đã được bảo toàn. Nếu Green đã ghi dữ liệu, giữ lại schema/data compatibility trong lúc điều tra.

### 7.4. Canary

Khi Canary fail, đưa weight về 0 hoặc pause controller theo policy, sau đó xác minh candidate không còn endpoint nhận traffic. Một controller progressive delivery có thể tự resume hoặc retry nếu metric tạm thời trở lại bình thường; cần kiểm tra trạng thái controller, analysis run và promotion policy. Block digest lỗi để lần rollout kế tiếp không vô tình chọn lại.

## 8. Rollback và roll-forward an toàn

### 8.1. Checklist trước rollback

- Phiên bản cũ có chạy với schema hiện tại không?
- Migration có destructive hoặc contract column/table không?
- Dữ liệu mới đã được ghi theo semantics khác chưa?
- Queue có message mới mà worker cũ không hiểu không?
- Side effect như payment, email, webhook hoặc export đã xảy ra chưa?
- Feature flag có thể tắt mà không làm mất dữ liệu không?
- Có backup/PITR và RPO phù hợp nếu cần phục hồi dữ liệu không?
- Rollback có làm mất audit/evidence hoặc trạng thái cần đối soát không?

### 8.2. Rollback ứng dụng trên Kubernetes

Ví dụ tham khảo:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Lệnh `rollout undo` quay Pod template về revision trước trong lịch sử Deployment. Nó không tự hoàn tác database migration, config bên ngoài, feature flag, message đã phát hoặc dữ liệu đã ghi. Nếu GitOps quản lý workload, cập nhật desired state để tránh controller đưa candidate lỗi trở lại.

### 8.3. Blue-Green rollback

Chuyển traffic về Blue chỉ an toàn nếu Blue còn tương thích với dữ liệu, event, config và side effect do Green tạo. Trước khi cutover, kiểm tra:

- Blue còn khỏe và có đủ capacity.
- Routing policy có thể chuyển về Blue.
- Blue đọc được schema/data hiện tại.
- Worker/consumer không còn xử lý payload không tương thích.
- Green đã drain hoặc dừng nhận tác vụ mới.
- Các giao dịch đang chạy được hoàn tất/đối soát.

### 8.4. Khi cần roll-forward

Nếu rollback không an toàn:

1. Contain nhánh gây lỗi bằng flag, route hoặc traffic weight.
2. Giữ nguyên evidence và trạng thái dữ liệu.
3. Tạo hotfix từ source đã xác minh.
4. Chạy test bắt buộc, migration compatibility và business invariant checks.
5. Tạo artifact mới, ghi digest/provenance riêng.
6. Triển khai với Canary hoặc stage nhỏ và quality gate.
7. Đối soát dữ liệu/side effect rồi mới mở rộng.

Không sửa trực tiếp image đang chạy hoặc đẩy nội dung mới lên cùng digest. Mỗi hotfix cần có artifact identity mới để audit và rollback tiếp theo.

### 8.5. Đối soát side effect

Sau rollback hoặc roll-forward, kiểm tra các thao tác có thể đã hoàn tất một phần:

- Payment authorize/capture/refund.
- Email/SMS/webhook đã gửi.
- Event đã publish và consumer đã xử lý.
- Reservation tồn kho hoặc booking.
- File export/object đã tạo.
- Background job/checkpoint đang dang dở.

Dùng idempotency key, provider reference, outbox/inbox, task ID và reconciliation report. Không thực hiện thao tác bù trừ như refund hoặc gửi lại email chỉ dựa trên trạng thái log đơn lẻ; xác minh với nguồn dữ liệu có thẩm quyền.

## 9. Thông báo trạng thái xử lý

### 9.1. Mục tiêu của thông báo

Thông báo incident cần giúp người nhận hiểu:

- Dịch vụ hoặc chức năng nào bị ảnh hưởng?
- Bắt đầu từ khi nào và phạm vi đã xác nhận tới đâu?
- Người dùng có thể gặp triệu chứng gì?
- Nhóm đang làm gì để giảm tác động?
- Có workaround nào đã được xác minh không?
- Khi nào sẽ có cập nhật tiếp theo?
- Sự cố đã được khắc phục, đang monitoring hay còn điều tra?

Thông báo không cần đưa toàn bộ stack trace, tên Pod hoặc suy đoán root cause cho người dùng cuối. Kỹ thuật viên cần thông tin chi tiết hơn, nhưng cũng phải phân biệt fact với hypothesis.

### 9.2. Một nguồn trạng thái chuẩn

Chỉ định incident commander hoặc người cập nhật status. Duy trì một incident record/status page làm nguồn sự thật; các kênh khác trỏ về cùng thông tin để tránh các nhóm phát hành nội dung mâu thuẫn.

Các trường nên có:

- Incident ID và severity.
- Trạng thái: Investigating, Identified, Mitigating, Monitoring hoặc Resolved.
- Dịch vụ/region/feature bị ảnh hưởng.
- Thời điểm bắt đầu và lần cập nhật gần nhất.
- Impact đã xác nhận.
- Hành động giảm tác động.
- Workaround đã xác minh.
- Thời điểm cập nhật tiếp theo.
- Owner và link incident record nội bộ.

### 9.3. Phân biệt trạng thái incident và trạng thái release

Incident có thể chuyển sang Monitoring trong khi release vẫn bị block. Release có thể được rollback thành công nhưng incident chưa Resolved vì cần đối soát dữ liệu. Cũng có trường hợp incident đã Resolved nhưng hotfix chưa được promote.

Theo dõi riêng:

- **Incident status:** mức độ ảnh hưởng và tình trạng khắc phục dịch vụ.
- **Release status:** candidate bị pause/blocked, rollback hoàn tất, hotfix đang test hoặc được phép promote.
- **Data/reconciliation status:** dữ liệu đã đối soát, cần sửa bù hay còn unknown.

Không ghi “release resolved” nếu chỉ có traffic quay về bản cũ nhưng dữ liệu chưa được xác minh.

### 9.4. Cadence cập nhật

Chọn nhịp cập nhật theo severity và tốc độ thay đổi, ví dụ:

- Incident nghiêm trọng: cập nhật mỗi 15–30 phút hoặc khi có thay đổi quan trọng.
- Incident mức trung bình: cập nhật mỗi 30–60 phút.
- Incident đang monitoring: cập nhật khi qua mốc xác minh và khi chuyển trạng thái.

Đây là ví dụ cadence, không phải SLA chung. Nếu chưa có tiến triển mới, vẫn có thể gửi cập nhật ngắn xác nhận đang điều tra và nêu thời điểm cập nhật tiếp theo. Không hứa ETA phục hồi khi chưa có cơ sở.

### 9.5. Nội dung theo đối tượng

| Đối tượng | Thông tin cần thiết | Nên tránh |
| --- | --- | --- |
| Kỹ thuật/on-call | Release ID, digest, trace/log, impact, action, owner, next step | Suy đoán không gắn nhãn hoặc thiếu timestamp |
| Quản lý/điều phối | Phạm vi ảnh hưởng, mức độ, risk, quyết định rollback/roll-forward, ETA nếu có căn cứ | Chi tiết stack trace không giúp ra quyết định |
| Customer support | Triệu chứng, nhóm người dùng, workaround đã xác minh, câu trả lời thống nhất | Hứa thời điểm hoặc nguyên nhân chưa xác nhận |
| Người dùng/khách hàng | Chức năng bị ảnh hưởng, thời gian, trạng thái hiện tại, cách xử lý tạm thời | Nội bộ nhạy cảm, thông tin bảo mật hoặc đổ lỗi |
| Security/legal/compliance | Phạm vi dữ liệu, evidence, timeline, containment và quy trình báo cáo | Tự kết luận nghĩa vụ pháp lý khi chưa có chuyên gia phụ trách |

## 10. Mẫu thông báo trạng thái

### 10.1. Cập nhật đầu tiên — đang điều tra

```text
[INCIDENT-2026-042] [Investigating] — Orders API

Thời điểm: 09:10 UTC, 30/11/2026
Ảnh hưởng đã xác nhận: Một phần request tạo đơn hàng tại region APAC có thể timeout.
Triệu chứng: Người dùng có thể cần kiểm tra trạng thái đơn trước khi thử lại.
Hành động: Nhóm đang giới hạn rollout của release 2.8.1 và kiểm tra request/transaction bị ảnh hưởng.
Nguyên nhân: Chưa xác nhận.
Cập nhật tiếp theo: 09:30 UTC hoặc sớm hơn nếu có thay đổi quan trọng.
```

Chỉ dùng nội dung tương ứng với sự kiện thực tế. Không tự điền region, thời gian, release hoặc impact nếu chưa có bằng chứng.

### 10.2. Đã containment/rollback — đang monitoring

```text
[INCIDENT-2026-042] [Monitoring] — Orders API

Thời điểm: 09:25 UTC, 30/11/2026
Ảnh hưởng: Request tạo đơn mới đã trở về mức lỗi trong ngưỡng theo dõi tại các region được kiểm tra.
Hành động: Traffic đã được chuyển khỏi candidate 2.8.1; release này đang bị block khỏi promotion tự động.
Dữ liệu: Đang đối soát các request có kết quả không rõ trước thời điểm rollback.
Nguyên nhân: Đang điều tra, chưa công bố kết luận cuối.
Cập nhật tiếp theo: 10:00 UTC hoặc khi hoàn tất đối soát.
```

Chỉ chuyển sang Monitoring khi đã có bằng chứng hệ thống ổn định trong khoảng quan sát đã định. Nếu còn một region hoặc route chưa xác minh, ghi rõ phạm vi đó.

### 10.3. Đã khắc phục — resolved

```text
[INCIDENT-2026-042] [Resolved] — Orders API

Thời điểm: 11:00 UTC, 30/11/2026
Ảnh hưởng: Chức năng tạo đơn đã hoạt động trong ngưỡng SLO trên các region được giám sát.
Khắc phục: Hotfix 2.8.2 đã qua quality gate và được triển khai theo từng giai đoạn.
Dữ liệu: Các giao dịch không rõ kết quả đã được đối soát theo báo cáo incident.
Phòng ngừa: Artifact 2.8.1 bị chặn promotion; regression test và release gate đã được bổ sung.
Theo dõi tiếp: Các action item còn lại được quản lý trong post-incident review.
```

Chỉ ghi Resolved khi tiêu chí khôi phục, đối soát và theo dõi đã đạt theo policy. Incident có thể đóng trong khi các action item dài hạn vẫn mở.

### 10.4. Cập nhật nội bộ cho kỹ thuật

```text
Incident: INC-2026-042
Service/environment: orders-api / production
Candidate: 2.8.1, image digest sha256:<digest>
Stable: 2.8.0, image digest sha256:<digest>
Release/pipeline: rel-2026-11-30-04 / run <run-id>
Current action: Canary weight 0%; promotion paused; digest blocked.
Observed: 5xx và p95 tăng trên route POST /orders; trace mẫu cho thấy inventory dependency timeout.
Confirmed: Candidate nhận traffic từ 09:00 UTC; regression bắt đầu 09:06 UTC.
Hypothesis: Query path mới làm tăng call count; đang xác minh.
Data risk: Một số request có kết quả payment/order chưa xác định; reconciliation owner đã nhận.
Evidence: Dashboard <link>, trace <link>, pipeline <link>, deployment snapshot <link>.
Next owner/action: <team/person> kiểm tra query plan và idempotency.
Next update: <time UTC>.
```

Các placeholder phải được thay bằng dữ liệu thật trong incident record; không để link nội bộ hoặc digest giả trong thông báo phát hành chính thức.

## 11. Quản lý thông tin chưa chắc chắn và tránh thông báo sai

### 11.1. Tách fact, hypothesis và action

Ví dụ:

- Fact: “5xx của candidate tăng từ 0,2% lên 2,1% trong cửa sổ 5 phút.”
- Hypothesis: “Một truy vấn mới có thể gây lock contention.”
- Action: “Đã dừng tăng Canary và thu thập trace/DB lock evidence.”

Không viết “bản mới làm database hỏng” khi mới chỉ có tương quan thời gian. Khi hypothesis thay đổi, cập nhật record và nêu rõ bằng chứng mới.

### 11.2. Không đưa ETA không có cơ sở

Nếu chưa biết thời gian phục hồi, nói rõ đang đánh giá và đưa mốc cập nhật tiếp theo. Mốc cập nhật tiếp theo khác với ETA khắc phục. Nếu đưa ETA, ghi nguồn ước lượng, mức tin cậy và điều kiện có thể làm thay đổi nó.

### 11.3. Không tiết lộ dữ liệu nhạy cảm

Không gửi stack trace chứa secret, access token, raw payload, customer identifiers hoặc dữ liệu thanh toán vào status page công khai. Chia sẻ chi tiết theo quyền truy cập và dùng bản redacted. Với nghi ngờ security/data exposure, phối hợp đội chuyên trách về nội dung và thời điểm thông báo.

### 11.4. Cập nhật sửa sai minh bạch

Nếu thông báo trước đó sai hoặc phạm vi ảnh hưởng thay đổi:

1. Ghi rõ thông tin nào được cập nhật.
2. Nêu fact mới và nguồn xác minh.
3. Sửa status ở nguồn chuẩn.
4. Đồng bộ các kênh phụ.
5. Giữ lịch sử thay đổi thay vì xóa âm thầm thông báo cũ.

## 12. Runbook sau rollback hoặc roll-forward

| Bước | Hành động | Bằng chứng/kết quả |
| --- | --- | --- |
| 1. Contain | Pause rollout, giảm traffic hoặc tắt flag theo severity | Traffic weight và action timestamp |
| 2. Preserve | Thu thập artifact, Pod, logs, traces, metrics, config và migration state | Evidence inventory và hash |
| 3. Decide | Đánh giá rollback compatibility, data state và side effect | Quyết định rollback/roll-forward có owner |
| 4. Recover | Thực hiện rollback hoặc phát hành hotfix theo change procedure | Deployment revision/digest mới |
| 5. Block | Chặn digest/release lỗi và dừng retry/auto-promotion | Release catalog/pipeline/GitOps state |
| 6. Verify | Kiểm tra SLO, health, routing, data và queue | Metrics, smoke test, reconciliation |
| 7. Communicate | Cập nhật incident/release/data status theo audience | Status update và next update time |
| 8. Monitor | Quan sát đủ cửa sổ, region và workflow liên quan | Monitoring evidence |
| 9. Close | Lưu timeline, chain of custody và quyết định | Incident record hoàn chỉnh |
| 10. Prevent | Thêm regression test, policy, alert và owner action | Post-incident action items |

### 12.1. Điều kiện để gỡ release block

Không gỡ block chỉ vì traffic đã ổn định. Tối thiểu cần:

- Root cause hoặc phạm vi rủi ro đã được hiểu đủ để quyết định.
- Artifact lỗi được phân biệt rõ với artifact sửa lỗi.
- Test bắt buộc và business invariant checks đạt trên đúng digest mới.
- Migration/schema/data compatibility đã được xác minh.
- Quality gate và telemetry hoạt động.
- Owner/approver có thẩm quyền chấp thuận.
- Pipeline/GitOps không còn tham chiếu nhầm artifact cũ.
- Có kế hoạch rollback/roll-forward tiếp theo.

Nếu cần thử lại chính artifact cũ để tái hiện lỗi, chỉ làm trong môi trường cô lập, không có quyền promotion production và có dữ liệu an toàn.

## 13. Checklist evidence, release block và communications

### Evidence preservation

- [ ] Có incident ID, release ID và timeline UTC.
- [ ] Lưu application version, image digest, commit, build và pipeline run.
- [ ] Lưu rollout revision, Pod UID, container status và traffic routing.
- [ ] Lưu log/trace/metrics query, time range và sampling policy.
- [ ] Lưu config/flag/chart/migration revision mà không lộ secret.
- [ ] Đối soát dữ liệu, queue và side effect có liên quan.
- [ ] Ghi source, collector, timestamp, owner và hash cho evidence cần integrity.
- [ ] Giữ bản gốc có kiểm soát và bản redacted để chia sẻ.

### Prevent redeployment

- [ ] Block theo immutable image digest/build identity.
- [ ] Ghi rõ release/commit/config revision bị ảnh hưởng.
- [ ] Pause pipeline retry/auto-promotion phù hợp.
- [ ] Kiểm tra progressive delivery controller không tự resume.
- [ ] Sửa GitOps desired state để tránh reconcile lại bản lỗi.
- [ ] Quarantine artifact; không xóa evidence theo phản xạ.
- [ ] Chỉ allowlist hotfix artifact mới sau khi test/gate đạt.
- [ ] Ghi owner, thời hạn review và điều kiện gỡ block.

### Communications and closure

- [ ] Có một nguồn status chuẩn và người chịu trách nhiệm cập nhật.
- [ ] Phân biệt incident status, release status và data reconciliation status.
- [ ] Thông báo impact đã xác nhận, mitigation, workaround và next update.
- [ ] Gắn nhãn fact/hypothesis/unknown; không hứa ETA thiếu căn cứ.
- [ ] Redact secret/PII và tuân thủ quy trình security/legal khi cần.
- [ ] Xác minh SLO, business invariant và side effect trước Resolved.
- [ ] Lưu quyết định, evidence links và action item có owner.

## 14. Bài tập thực hành

### Bài tập 1 — Chọn evidence trước rollback

Canary 2.8.1 tăng 5xx ở `POST /orders`. Nhóm có thể rollback ngay nhưng Pod candidate sẽ bị xóa sau đó. Hãy liệt kê bộ evidence tối thiểu cần ghi lại và giải thích thứ tự ưu tiên.

**Gợi ý:** ghi release ID/version/image digest, traffic weight và thời điểm; lưu metric error/latency/request volume, trace lỗi/chậm và log theo trace ID; snapshot Pod/container/ReplicaSet/events, config/flag và migration state. Sau đó containment/rollback không trì hoãn nếu impact nghiêm trọng. Bổ sung pipeline/test report và data reconciliation khi dịch vụ ổn định.

### Bài tập 2 — Chặn tái phát hành qua GitOps

Nhóm rollback live Deployment về image cũ bằng `kubectl rollout undo`, nhưng GitOps repository vẫn khai báo digest candidate lỗi. Điều gì có thể xảy ra khi controller sync lại? Hãy nêu các bước ngăn tái triển khai.

**Gợi ý:** controller có thể reconcile live cluster về digest lỗi. Cần sửa desired state qua commit review, pause promotion/sync phù hợp, xác minh image digest an toàn và chỉ bật lại auto-sync khi release lỗi đã bị loại khỏi desired state hoặc policy block.

### Bài tập 3 — Rollback hay roll-forward?

Candidate đã ghi dữ liệu theo schema mới; migration đã xóa cột mà phiên bản cũ cần. Traffic candidate đang lỗi. Hãy đề xuất containment và quyết định phục hồi.

**Gợi ý:** dừng traffic/feature path lỗi, giữ evidence và trạng thái dữ liệu. Không rollback code mù quáng nếu bản cũ không đọc được schema. Xem xét forward-fix/adapter hoặc restore theo RPO; đối soát side effect trước khi mở traffic.

### Bài tập 4 — Viết thông báo trạng thái

Một phần người dùng không tạo được đơn hàng. Nhóm đã giảm Canary về 0%, error rate đang về baseline nhưng chưa đối soát payment. Hãy viết cập nhật Monitoring với impact, mitigation, data status và next update.

**Gợi ý:** nói rõ chức năng và phạm vi đã xác nhận; nêu candidate đã bị ngừng nhận traffic; ghi service metrics đang phục hồi; payment reconciliation vẫn đang diễn ra; đưa thời điểm cập nhật tiếp theo, không tuyên bố Resolved hoặc hứa ETA.

### Bài tập 5 — Điều kiện gỡ block

Artifact digest `sha256:abc...` bị block sau incident. Nhóm đã tạo hotfix với digest mới và test unit pass, nhưng integration test bị skipped và business reconciliation chưa xong. Có nên gỡ block/promote không? Cần thêm bằng chứng gì?

**Gợi ý:** không promote nếu integration test bắt buộc chưa có kết quả và business reconciliation critical chưa hoàn tất. Chạy lại test trên đúng digest, xác minh migration/contract và invariant nghiệp vụ, kiểm tra telemetry/quality gate, có approver và ghi audit. Giữ digest lỗi bị block.

## Ghi nhớ

- Khôi phục traffic không đồng nghĩa đã hoàn tất incident; cần giữ evidence và xác minh dữ liệu/side effect.
- Ghi image digest, release/build ID, commit, config, migration và rollout revision; tag đơn lẻ không xác định artifact bất biến.
- Thu thập log, trace, metrics, Pod events và routing trước khi trạng thái runtime biến mất, nhưng không trì hoãn containment nghiêm trọng.
- Bảo vệ integrity bằng nguồn gốc, timestamp UTC, hash, access audit, retention và chain of custody phù hợp.
- Chặn theo immutable artifact identity; pause retry/auto-promotion và sửa GitOps desired state để controller không phát hành lại bản lỗi.
- Quarantine artifact lỗi để điều tra; chỉ cho phép hotfix có digest mới sau khi test và gate đạt.
- Rollback code không tự đảo database, message hay side effect; khi dữ liệu không tương thích, cân nhắc roll-forward/adapter/restore có kiểm soát.
- Thông báo cần nêu impact đã xác nhận, mitigation, trạng thái dữ liệu và mốc cập nhật tiếp theo; tách fact khỏi hypothesis và không hứa ETA thiếu căn cứ.
- Chỉ gỡ release block khi có bằng chứng kỹ thuật, nghiệp vụ, compatibility và phê duyệt rõ ràng.
