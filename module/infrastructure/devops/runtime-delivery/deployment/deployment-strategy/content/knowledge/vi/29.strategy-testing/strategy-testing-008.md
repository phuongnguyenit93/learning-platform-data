# Diễn tập dừng giữa giai đoạn, tiếp tục quy trình và quay lui

**Chương: Kiểm thử chiến lược**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Trong quy trình phát hành trên Kubernetes hoặc cloud, nhóm vận hành cần kiểm chứng cách dừng một rollout khi phát hiện dấu hiệu bất thường, tiếp tục từ checkpoint sau khi xử lý nguyên nhân, hoặc quay lui về phiên bản ổn định. Các thao tác này phải được thực hành với Recreate, Rolling Update, Blue-Green và Canary vì mỗi chiến lược có trạng thái workload, traffic và khả năng phục hồi khác nhau.

Một lệnh pause thành công không có nghĩa traffic đã dừng. Một pipeline bị hủy không có nghĩa Pod, migration hoặc worker đã ngừng. Một lệnh rollback hoàn tất cũng không chứng minh dữ liệu và nghiệp vụ đã phục hồi. Bài diễn tập cần kiểm tra đồng thời release controller, routing, workload, dependency, dữ liệu, background job và bằng chứng phục hồi.

Mục tiêu là tạo ra một bài kiểm thử có thể lặp lại: xác định checkpoint, tạo lỗi có kiểm soát, dừng rollout đúng lớp, giữ an toàn cho traffic và side effect, quyết định resume hoặc rollback, rồi xác minh kết quả bằng các gate đã định nghĩa.

## 1. Phân biệt pause, stop, abort, resume và rollback

Các từ này thường bị dùng thay thế nhau nhưng biểu thị hành động khác nhau:

| Hành động | Ý nghĩa | Điều gì vẫn có thể tiếp tục |
|---|---|---|
| Pause rollout | Tạm ngừng controller tiến tới các bước rollout tiếp theo | Pod hiện có vẫn chạy; traffic và job vẫn có thể tiếp tục |
| Stop pipeline | Dừng các bước CI/CD chưa chạy | Resource đã tạo, hook và tiến trình ngoài pipeline có thể còn hoạt động |
| Stop traffic / freeze exposure | Ngăn request mới đi vào Candidate hoặc workload cần cô lập | Request đang xử lý, connection cũ và worker có thể vẫn chạy |
| Abort release | Tuyên bố release hiện tại không tiếp tục theo kế hoạch | Cần xử lý workload, routing và side effect còn tồn tại |
| Resume | Tiếp tục rollout từ trạng thái hiện tại theo controller/orchestrator | Không tự xác nhận các gate trước đó còn hợp lệ |
| Rollback | Chuyển code/config/traffic về target đã chọn | Không tự hoàn tác dữ liệu hoặc side effect đã xảy ra |
| Roll-forward | Tiếp tục bằng bản sửa hoặc migration tương thích | Cần kiểm tra lại toàn bộ release gates |

Pause chỉ điều khiển một phần quy trình. Ví dụ Kubernetes Deployment pause làm Deployment controller ngừng tiến triển rollout của Deployment đó; nó không chặn traffic đến các Pod đang chạy, không pause database migration, không dừng CronJob, không pause message consumer và không dừng một pipeline khác.

Vì vậy, khi diễn tập, phải nêu rõ đang pause lớp nào: pipeline, Deployment, traffic routing, worker, migration hay toàn bộ release orchestration.

## 2. Định nghĩa checkpoint và trạng thái release

Trước khi bắt đầu, chia release thành các checkpoint có thể quan sát và có thể tiếp tục hoặc quay lui.

Một chuỗi checkpoint tham khảo:

1. **C0 – Prepared:** artifact, manifest, config và kế hoạch rollback đã sẵn sàng.
2. **C1 – Candidate created:** workload mới đã được tạo nhưng chưa nhận production traffic.
3. **C2 – Health verified:** startup/readiness, dependency và smoke test đạt.
4. **C3 – Exposure started:** Candidate bắt đầu nhận traffic hoặc job.
5. **C4 – Progressive observation:** traffic tăng theo từng wave, metrics được đánh giá.
6. **C5 – Cutover complete:** Candidate nhận traffic chính hoặc Stable đã được thay thế.
7. **C6 – Stabilization:** theo dõi SLO, data integrity và background processing.
8. **C7 – Old version retired:** phiên bản cũ được scale-down hoặc thu hồi sau rollback window.

Ở mỗi checkpoint, ghi release ID, image digest, config revision, schema version, routing weight, replica state, job ownership, timestamp và evidence. Nếu chỉ ghi “step 4 done” mà không lưu giá trị thực tế, khó xác định có thể resume an toàn hay không.

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> CANDIDATE_CREATED
    CANDIDATE_CREATED --> HEALTH_VERIFIED
    HEALTH_VERIFIED --> EXPOSURE
    EXPOSURE --> OBSERVING
    OBSERVING --> CUTOVER
    CUTOVER --> STABILIZING
    STABILIZING --> RETIRED
    CANDIDATE_CREATED --> PAUSED
    HEALTH_VERIFIED --> PAUSED
    EXPOSURE --> PAUSED
    OBSERVING --> PAUSED
    PAUSED --> RESUME_CHECK
    RESUME_CHECK --> OBSERVING: gates still valid
    RESUME_CHECK --> ROLLBACK: target unsafe
    PAUSED --> ROLLBACK: abort decision
    EXPOSURE --> ROLLBACK
    OBSERVING --> ROLLBACK
    CUTOVER --> ROLLBACK
    ROLLBACK --> RECOVERY_VERIFY
    RECOVERY_VERIFY --> STABILIZING: recovery gates pass
    RECOVERY_VERIFY --> INCIDENT_OPEN: evidence incomplete or failed
~~~

Đây là state model tham khảo. Công cụ triển khai thực tế có thể dùng tên trạng thái khác; điều quan trọng là release owner biết trạng thái hiện tại và hành động hợp lệ kế tiếp.

## 3. Xác định điều kiện dừng trước khi chạy drill

Một diễn tập tốt có tiêu chí dừng định lượng và người có quyền quyết định. Không chờ đến khi toàn bộ service outage mới thử pause.

Ví dụ điều kiện kích hoạt pause/freeze:

- Error rate vượt hard threshold trong hai cửa sổ liên tiếp.
- p95/p99 latency vượt SLO hoặc tăng mạnh so với Stable.
- Readiness thất bại hoặc restart/OOM tăng bất thường.
- Database connection, lock wait hoặc replication lag vượt ngưỡng.
- Queue oldest message age hoặc consumer lag tăng liên tục.
- Synthetic transaction thất bại.
- Data invariant hoặc duplicate side effect được xác nhận.
- Telemetry bắt buộc bị stale/mất coverage.
- Candidate vượt resource budget hoặc gây ảnh hưởng Stable.
- Migration có nguy cơ phá tương thích với phiên bản cũ.

Cần phân biệt hard safety event và metric thống kê. Ví dụ một giao dịch thanh toán bị ghi nhận hai lần và được xác minh có thể yêu cầu freeze ngay; không cần đợi đủ sample của error-rate window. Ngược lại, một tỷ lệ lỗi 0% với denominator bằng 0 không phải bằng chứng PASS.

## 4. Chuẩn bị môi trường diễn tập an toàn

Thực hiện trong lab hoặc staging có traffic tổng hợp, dữ liệu giả và dependency sandbox. Không gây lỗi có chủ đích trên production nếu chưa có change approval và blast-radius control riêng.

Checklist chuẩn bị:

- Có Stable và Candidate với image digest khác nhau.
- Có release ID và config revision dễ nhận diện.
- Có routing control để đặt traffic weight hoặc chuyển target.
- Có health/readiness/liveness probe phù hợp.
- Có dashboard theo version và synthetic transaction.
- Có database test với migration tương thích.
- Có queue/topic test và worker có thể pause/drain.
- Có snapshot/backup nếu bài lab cần thử data recovery.
- Có pipeline run ID và quyền dừng/resume.
- Có rollback target đã lưu, không phụ thuộc mutable image tag.
- Có người quan sát và người ghi nhận evidence.
- Có giới hạn tài nguyên và kế hoạch cleanup sau drill.

Dùng test token và sandbox payment/email provider. Không để drill tạo giao dịch thật, gửi email thật hoặc xóa dữ liệu dùng chung.

## 5. Lập release manifest và rollback manifest

Trước khi chạy, lưu manifest của Stable và Candidate cùng metadata:

| Thuộc tính | Stable | Candidate |
|---|---|---|
| Release ID | stable-4.8.1 | candidate-4.8.2 |
| Image | Digest bất biến | Digest bất biến |
| Config | config-184 | config-185 |
| Schema | migration-47 | migration-48-expand |
| Replicas | 6 | 2 |
| Traffic | 100% ban đầu | 0% ban đầu |
| Worker ownership | active | disabled ban đầu |
| Health baseline | Đã ghi | Chưa exposure |
| Rollback target | Có | N/A |

Manifest phải cho phép xác định chính xác artifact và config cần phục hồi. Nếu dùng GitOps, lưu commit desired-state; nếu dùng Helm, lưu release revision; nếu dùng Kubernetes Deployment, lưu ReplicaSet revision. Những revision này thuộc các hệ thống khác nhau và phải ghi riêng.

Không đưa Secret plaintext vào manifest diễn tập, log hoặc change record. Chỉ ghi secret reference/version.

## 6. Diễn tập pause một Kubernetes Deployment

Với Deployment dùng RollingUpdate, có thể tạm ngừng controller tiến triển rollout:

~~~bash
kubectl rollout pause deployment/catalog-api -n staging
kubectl get deployment catalog-api -n staging -o wide
kubectl get deployment catalog-api -n staging -o yaml
kubectl get rs -n staging -l app=catalog-api
kubectl get pods -n staging -l app=catalog-api -o wide
~~~

Quan sát:

- Deployment có trạng thái paused.
- Số replica của từng ReplicaSet.
- Pod nào Ready, Available, Pending hoặc Terminating.
- Traffic hiện đang đi tới version nào.
- Candidate có tiếp tục nhận request không.
- Worker hoặc migration có tiếp tục không.

**Điểm cần nhớ:** pause Deployment không tắt Pod, không drain traffic và không pause các controller/resource khác. Nếu Candidate đã nhận traffic, cần điều khiển routing riêng để ngừng exposure. Nếu Candidate có worker, phải xử lý consumer ownership riêng.

Kết quả mong đợi của drill là controller không tiến thêm rollout step trong khi các Pod hiện tại vẫn chạy theo trạng thái hiện có. Kiểm tra bằng version label trong access log/trace thay vì chỉ nhìn trạng thái Deployment.

## 7. Diễn tập resume và điều kiện trước khi tiếp tục

Không resume chỉ vì lỗi tạm thời đã biến mất. Trước khi tiếp tục, xác nhận:

- Nguyên nhân pause đã được hiểu và xử lý.
- Image digest/config revision vẫn đúng.
- Candidate Pod không bị drift hoặc thay đổi ngoài kế hoạch.
- Health và dependency gates còn fresh.
- Traffic weight và worker ownership đúng checkpoint.
- Database migration không bị dừng ở trạng thái nửa chừng.
- Job đang chạy có checkpoint/idempotency.
- Capacity đủ cho phần rollout tiếp theo.
- Không có release/pipeline khác đang ghi đè.

Với Kubernetes:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
kubectl rollout status deployment/catalog-api -n staging --timeout=5m
~~~

Sau resume, Deployment có thể tiếp tục rollout theo desired state hiện tại. Theo dõi từng bước, không chỉ chờ lệnh trả về thành công.

Nếu thời gian pause dài hơn freshness window của metrics hoặc config, phải chạy lại các gate cần thiết. Một readiness PASS từ trước khi pause không chứng minh Candidate vẫn khỏe sau 40 phút bị cô lập hoặc dependency đã thay đổi.

## 8. Diễn tập rollback sau khi Deployment đã pause

Kubernetes không xem pause Deployment là thao tác traffic freeze. Khi cần rollback, trước hết đưa traffic Candidate về mức an toàn và xử lý worker/job. Sau đó mới thao tác với Deployment.

Với kubectl rollout, rollback một Deployment đang paused có thể bị từ chối tùy trạng thái/phiên bản; quy trình thông dụng cần resume trước rồi undo. Vì resume có thể khiến rollout tiếp tục, hãy giữ routing ở trạng thái an toàn, đặt pipeline vào hold, phối hợp desired state với GitOps/controller để Candidate không bị áp dụng lại, rồi thực hiện thao tác theo quy trình đã kiểm thử:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
kubectl rollout undo deployment/catalog-api -n staging --to-revision=7
kubectl rollout status deployment/catalog-api -n staging --timeout=5m
kubectl rollout history deployment/catalog-api -n staging
~~~

Revision 7 chỉ là ví dụ. Trước khi dùng phải xác nhận đúng revision, image digest và config reference. Với GitOps, cập nhật nguồn desired state theo quy trình thay vì để controller tự áp dụng lại Candidate sau thao tác thủ công.

Sau rollback, kiểm tra ReplicaSet/Pod, traffic thực tế, business transaction, schema compatibility và worker ownership. Undo Deployment chỉ khôi phục Pod template được lưu trong revision; nó không khôi phục database hoặc external side effect.

## 9. Diễn tập dừng pipeline giữa các bước

Pipeline thường có nhiều stage: build, scan, publish, deploy, health check, traffic shift, observation và cleanup. Hủy pipeline chỉ dừng các bước pipeline chưa chạy; resource đã tạo có thể còn tồn tại.

Tạo drill ở từng điểm:

| Điểm dừng | Tình huống | Bằng chứng cần kiểm tra |
|---|---|---|
| Sau build | Image đã tạo nhưng chưa deploy | Artifact tồn tại, production chưa thay đổi |
| Sau publish | Image đã push | Registry digest và retention |
| Sau deploy Candidate | Pod mới tồn tại, traffic 0% | Candidate healthy, Stable vẫn phục vụ |
| Sau smoke test | Pipeline bị hủy trước traffic shift | Không tự tăng traffic sau khi job kết thúc |
| Sau 10% Canary | Pipeline runner mất kết nối | Route vẫn ở weight đã xác nhận; không tự tăng |
| Sau cutover | Pipeline bị cancel trước cleanup | Old pool còn giữ đúng rollback window |
| Trong cleanup | Cleanup job bị ngắt | Không xóa target/volume cần rollback |

Thiết kế pipeline có bước cleanup/compensation rõ ràng và có thể chạy lại an toàn. Không dựa vào shell trap duy nhất để cleanup vì runner có thể bị kill, mất node hoặc hết thời gian chạy.

## 10. Diễn tập theo Recreate

Recreate thường dừng pool cũ trước khi tạo pool mới. Điểm rủi ro là có thể đã mất capacity phục vụ khi rollout bị dừng giữa chừng.

Drill:

1. Ghi số replica, image digest, route và health baseline của Stable.
2. Đưa service vào maintenance hoặc chuyển traffic sang failover nếu kiến trúc có hỗ trợ.
3. Bắt đầu Recreate trong staging.
4. Dừng quy trình sau khi pool cũ đã dừng nhưng Candidate chưa Ready.
5. Xác minh traffic behavior, synthetic failure và trạng thái volume/session.
6. Tiếp tục tạo Candidate hoặc khôi phục Stable theo quyết định.
7. Chạy synthetic transaction và xác minh data invariant.

Câu hỏi kiểm thử:

- Có failover path khi cả hai version không cùng chạy không?
- Pipeline bị dừng có để service ở trạng thái không có Pod không?
- Ai có quyền tạo lại Stable?
- PVC và session có được giữ?
- Background job đã dừng/checkpoint hay bị mất?
- Thời gian phục hồi thực tế có nằm trong RTO?

Không giả định Recreate có rollback tức thời. Nếu old pool đã bị xóa, cần image/config cũ và capacity để dựng lại.

## 11. Diễn tập theo Rolling Update

Rolling Update tạo và loại Pod theo maxSurge/maxUnavailable. Pause giữa rollout có thể để lại hai ReplicaSet cùng tồn tại.

Drill:

1. Ghi desired replicas, maxSurge và maxUnavailable.
2. Bắt đầu rollout Candidate.
3. Đợi ít nhất một nhóm Pod mới Ready.
4. Pause Deployment.
5. Ghi số Pod Stable/Candidate và Pod Terminating.
6. Tạo tình huống Candidate health fail hoặc dependency chậm.
7. Thử resume sau khi khắc phục trong một lần diễn tập.
8. Trong lần riêng, route/freeze và rollback về revision Stable.
9. Kiểm tra PDB, capacity, connection drain và SLO.

Câu hỏi kiểm thử:

- Có đủ node capacity cho surge không?
- maxUnavailable có làm giảm capacity dưới mức SLO?
- Pod cũ có còn nhận traffic sau khi readiness fail?
- Readiness có thực sự đại diện khả năng phục vụ?
- Rollback có khôi phục đúng image/config không?
- Có Pod Terminating hoặc connection cũ giữ tài nguyên quá lâu?

PDB không thay thế maxUnavailable của Deployment. Theo dõi cả ReplicaSet, Deployment condition và node scheduler.

## 12. Diễn tập theo Blue-Green

Blue-Green có hai pool và một cơ chế chuyển traffic. Pause ở một pool không tự động giữ traffic an toàn; routing là lớp điều khiển riêng.

Các checkpoint:

- Green được tạo nhưng traffic 0%.
- Green đã health check và smoke test.
- Traffic chuyển một phần sang Green.
- Green nhận 100%, Blue vẫn còn đủ rollback capacity.
- Hết rollback window và Blue được scale-down.

Drill:

1. Deploy Green với traffic 0%.
2. Tạo lỗi trong health gate trước cutover và xác minh Blue vẫn nhận 100%.
3. Reset Green, chạy lại health gate.
4. Chuyển một phần traffic và pause pipeline.
5. Xác minh route weight, request label và session affinity.
6. Chuyển traffic về Blue, quan sát SLI và synthetic transaction.
7. Thử rollback sau khi Green đã ghi dữ liệu test.
8. Kiểm tra Blue có đọc được dữ liệu do Green tạo không.

Câu hỏi kiểm thử:

- Blue còn đủ capacity nhận lại 100% traffic không?
- Route update có atomic/consistent theo yêu cầu không?
- Có connection hoặc session tiếp tục đi đến Green không?
- Database/schema/event có tương thích hai chiều?
- Green có background worker chạy song song không?
- Cleanup có đợi hết rollback window và approval?

## 13. Diễn tập theo Canary

Canary có nhiều wave và cần kiểm soát cả traffic weight lẫn capacity. Pause pipeline không bảo đảm traffic tự quay về Stable.

Ví dụ wave:

~~~text
0% -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Mỗi wave cần:

- Thời gian quan sát tối thiểu.
- Số request/sample tối thiểu.
- Availability, latency, error và business success.
- Candidate resource consumption.
- Dependency/queue health.
- Điều kiện tăng, giữ, giảm hoặc rollback weight.

Drill:

1. Deploy Candidate ở 0%.
2. Chạy smoke test.
3. Đưa traffic lên 5%.
4. Pause pipeline trong khi Candidate đang nhận traffic.
5. Xác minh traffic vẫn tiếp tục ở 5% và metrics vẫn được thu thập.
6. Đặt route weight về 0 trong một drill khác.
7. Xác minh request mới không vào Candidate, nhưng connection cũ/job có thể còn tồn tại.
8. Drain worker/connection và xác minh Stable đủ nhận 100%.
9. Resume từ checkpoint nếu gates còn fresh; nếu không, chạy lại wave từ checkpoint đã được phê duyệt.

Câu hỏi kiểm thử:

- Pipeline có tự tăng wave khi runner reconnect không?
- Route state có được lưu bền vững không?
- Candidate có đủ sample để đánh giá?
- Stable có đủ rollback reserve?
- Có request/transaction đang xử lý khi weight về 0?
- Có một nguồn telemetry độc lập xác minh traffic share không?

## 14. Migration và dữ liệu khi dừng giữa chừng

Database migration có thể chạy độc lập với Deployment. Dừng pipeline không nhất thiết dừng migration đang chạy; hủy job không bảo đảm transaction đã rollback.

Phân loại migration:

| Loại | Khi bị ngắt | Cách tiếp tục |
|---|---|---|
| Transactional DDL/DML | Có thể commit toàn bộ hoặc rollback tùy database | Kiểm tra migration table và transaction state |
| Non-transactional DDL | Có thể để lại một phần object/index | Kiểm tra schema thực tế trước khi retry |
| Backfill theo batch | Có thể hoàn thành một số batch | Resume từ checkpoint/watermark, bảo đảm idempotent |
| Data transform | Có thể đã sửa một phần record | Có progress marker, reconciliation và compensation |
| Destructive contract migration | Có thể đã xóa dữ liệu/schema cũ | Không giả định có thể rollback; cần restore/roll-forward |

Nguyên tắc:

- Dùng expand-contract để giữ code cũ và mới tương thích trong rollout window.
- Migration có lock hoặc thời gian chạy dài phải có timeout/monitoring.
- Backfill theo batch có checkpoint và idempotency key.
- Không chạy hai migration runner đồng thời nếu tool không hỗ trợ locking.
- Không chạy migration down tự động chỉ vì pipeline bị hủy.
- Ghi schema version và migration state trước khi resume.
- Kiểm tra dữ liệu bằng invariant, không chỉ nhìn migration command exit code.

Nếu migration đã contract schema hoặc làm mất thông tin, rollback code có thể không an toàn. Chọn roll-forward, compensation hoặc restore có kiểm soát.

## 15. Background jobs, queue và side effect trong drill

Worker thường không đi theo traffic routing của HTTP. Dù Candidate weight về 0, Candidate worker vẫn có thể consume queue.

Khi dừng hoặc rollback:

1. Ngừng nhận job mới ở worker cần cô lập.
2. Chờ job in-flight hoàn tất hoặc checkpoint theo policy.
3. Xác minh lease/lock/consumer ownership.
4. Kiểm tra ack/commit và retry behavior.
5. Kiểm tra DLQ và duplicate side effect.
6. Chỉ bật worker Stable sau khi ownership đã rõ.
7. Dùng idempotency key cho thao tác có side effect.

Các ví dụ side effect cần chú ý: charge/refund, email, webhook, inventory reservation, order status và event publish. Một release có thể rollback code nhưng không thể “rút lại” email đã gửi hoặc payment đã capture. Drill phải dùng sandbox và xác minh compensation nếu cần.

## 16. Kiểm thử idempotency và resume từ checkpoint

Resume an toàn khi chạy lại một bước không tạo tác động lặp không mong muốn.

Với mỗi bước pipeline/job, xác định:

- Input identity và release ID.
- Checkpoint được ghi ở đâu.
- Bước đã hoàn tất hay chỉ bắt đầu.
- Retry có tạo resource trùng không.
- API có idempotency key không.
- Migration/backfill có thể resume không.
- Cleanup có thể chạy nhiều lần không.
- Nếu state không rõ, cách reconcile là gì.

Ví dụ logic:

~~~text
if checkpoint == "candidate-created":
    verify candidate resource exists and matches digest
    if valid:
        continue with health gate
    else:
        reconcile or recreate candidate

if checkpoint == "traffic-shifted":
    read actual route state
    compare with recorded intended weight
    if state is unknown:
        freeze further progression and reconcile
    else:
        continue only after health gates pass
~~~

Không chỉ tin trạng thái pipeline. Hãy đọc trạng thái thực tế từ Kubernetes, routing controller và dependency. Pipeline có thể mất kết nối sau khi API server đã nhận request nhưng trước khi runner ghi checkpoint.

## 17. Kiểm thử GitOps và nhiều controller cùng điều khiển

Trong GitOps, thay đổi trực tiếp bằng kubectl có thể bị controller reconcile ngược lại theo Git. Một drill phải kiểm tra hành vi này.

- Xác định Git là desired state hay cluster state là nguồn điều khiển tạm thời.
- Kiểm tra auto-sync/self-heal và reconciliation interval.
- Nếu cần pause sync, dùng cơ chế của controller theo runbook đã kiểm thử.
- Cập nhật Git desired state khi rollback theo quy trình review.
- Không để pipeline, GitOps và người vận hành đồng thời ghi cùng một resource.
- Ghi commit SHA và reconciliation status.
- Xác minh controller không đưa Candidate trở lại sau khi route đã rollback.

Với Argo Rollouts, Flagger hoặc service mesh, traffic progression có controller riêng. Pause Deployment Kubernetes không nhất thiết pause custom rollout controller. Phải diễn tập đúng controller đang sở hữu release.

## 18. Recovery gates sau resume hoặc rollback

Sau resume, mỗi wave phải chạy lại các gate có thể đã stale. Sau rollback, phải xác minh service thực tế.

| Gate | Evidence | Điều kiện |
|---|---|---|
| Artifact | Image digest và release ID | Đúng target |
| Control plane | Deployment/ReplicaSet/rollout state | Đạt desired state |
| Routing | Route weight và request theo version | Đúng traffic owner |
| Health | Readiness, restart, dependency probe | Đạt ngưỡng |
| User-facing | Synthetic transaction, availability, latency | Đạt SLO |
| Data | Schema version, business invariant, reconciliation | Không có sai lệch chưa xử lý |
| Async | Queue lag, oldest age, retry, DLQ | Trong giới hạn |
| Capacity | Ready replicas, node headroom, dependency limit | Đủ tải và rollback reserve |
| Telemetry | Freshness, coverage, denominator/sample | Đủ bằng chứng |
| Stability | Metrics trong recovery/observation window | Ổn định liên tục |

Trạng thái gate nên là PASS, FAIL, UNKNOWN, STALE hoặc INCONCLUSIVE. Không biến telemetry mất thành PASS. Nếu gate bắt buộc UNKNOWN hoặc INCONCLUSIVE, giữ release ở trạng thái hold và tiếp tục thu thập bằng chứng.

## 19. Ma trận diễn tập tổng hợp

| Kịch bản | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Dừng trước Candidate Ready | Xác minh downtime/failover | Pause khi surge đang tạo | Blue giữ 100% | Candidate traffic 0% |
| Dừng sau health check | Tạo tiếp hoặc dựng lại Stable | Resume sau recheck | Green chờ cutover | Giữ ở 0% hoặc bắt đầu wave |
| Dừng khi đã exposure | Có thể cần failover | Pause và đánh giá Pod mix | Route về Blue | Weight về 0/giảm exposure |
| Runner bị mất kết nối | Đọc actual workload state | Đọc Deployment/ReplicaSet | Đọc actual route state | Đọc actual wave/weight |
| Migration bị ngắt | Kiểm tra schema/data | Kiểm tra tương thích hai version | Kiểm tra Green write | Kiểm tra Candidate write |
| Worker đang xử lý job | Drain/checkpoint | Dừng nhận job và xử lý in-flight | Chuyển consumer owner | Không để Candidate worker chạy ngoài ý muốn |
| Rollback | Dựng lại Stable | Undo/apply Stable manifest | Route về Blue | Route về Stable |
| Cleanup | Chỉ sau recovery | Chỉ sau rollout window | Sau rollback window | Sau observation và sign-off |

Mỗi ô cần được chuyển thành một bài drill có điều kiện đầu vào, fault injection, hành động, expected result và evidence. Không dùng ma trận này như bằng chứng rằng một hệ thống cụ thể đã vượt qua bài kiểm thử.

## 20. Runbook diễn tập pause, resume và rollback

**Bước 1 – Ghi baseline**

- Ghi release ID, digest, config, schema version.
- Ghi replica, route weight, health và SLI.
- Ghi worker ownership, queue lag và in-flight job.
- Lưu dashboard/query và synthetic result.

**Bước 2 – Bắt đầu rollout**

- Chọn strategy và checkpoint.
- Xác minh capacity/rollback reserve.
- Chạy Candidate theo wave trong staging.
- Ghi timestamp mỗi bước.

**Bước 3 – Inject fault có kiểm soát**

- Tạo readiness failure, latency tăng hoặc dependency error trong sandbox.
- Hoặc ngắt pipeline runner tại checkpoint đã chọn.
- Không tạo side effect thật.
- Ghi thời điểm fault và scope.

**Bước 4 – Pause/freeze đúng lớp**

- Dừng pipeline progression.
- Pause workload controller nếu phù hợp.
- Đưa traffic Candidate về mức an toàn nếu cần.
- Dừng nhận job mới và drain worker.
- Xác minh các lệnh pause không bị nhầm với traffic freeze.

**Bước 5 – Quyết định resume hay rollback**

- Nếu nguyên nhân đã xử lý và state còn nhất quán: chạy lại gate, kiểm tra checkpoint và resume.
- Nếu Candidate không an toàn: giữ traffic/worker ở trạng thái cô lập, rollback theo target đã xác minh.
- Nếu dữ liệu không tương thích: chọn roll-forward/compensation/restore plan, không tự động undo schema.

**Bước 6 – Verify**

- Kiểm tra control plane và data plane.
- Chạy synthetic transaction.
- Kiểm tra data invariant, queue và dependency.
- Đánh giá SLI/SLO trong observation window.
- Lưu evidence cho từng gate.

**Bước 7 – Kết thúc drill**

- Xác nhận mọi resource về trạng thái mong muốn.
- Cleanup test data và sandbox resource.
- Ghi RTO thực tế, thời gian pause/resume/rollback.
- Ghi lỗi runbook, automation gap và action item.
- Chỉ đóng drill khi evidence và owner sign-off đầy đủ.

## 21. Bài thực hành: dừng, tiếp tục và rollback một Canary rollout

Thực hiện trong staging với service mẫu, Stable/Candidate, routing controller và dữ liệu test.

**Bước 1 – Chuẩn bị**

- Deploy Stable và kiểm tra baseline.
- Deploy Candidate ở traffic 0%.
- Ghi image digest, config revision và schema version.
- Bật dashboard theo release.

**Bước 2 – Bắt đầu Canary**

- Chuyển 5% traffic sang Candidate.
- Chờ đủ sample và observation window.
- Xác nhận readiness, latency, error và synthetic transaction.

**Bước 3 – Dừng giữa giai đoạn**

- Pause pipeline hoặc rollout progression.
- Không thay đổi route weight ngay trong bài pause đầu tiên.
- Quan sát traffic thực tế vẫn ở 5%.
- Kiểm tra Pod, worker, connection và migration có tiếp tục không.
- Ghi checkpoint và timestamp.

**Bước 4 – Tiếp tục**

- Khắc phục fault mô phỏng.
- Xác minh artifact/config và checkpoint.
- Chạy lại gate bị stale.
- Resume pipeline và tăng lên wave kế tiếp.
- Xác minh controller không bỏ qua gate.

**Bước 5 – Diễn tập rollback**

- Tạo một lỗi Candidate có kiểm soát.
- Freeze progression.
- Đưa traffic về 0% Candidate.
- Drain connection/worker và kiểm tra job in-flight.
- Khôi phục Stable route/workload.
- Chạy synthetic transaction và data reconciliation.

**Bước 6 – Đối chiếu kết quả**

- So sánh thời gian phát hiện, pause, freeze, resume và rollback.
- Xác minh không có duplicate/lost job.
- Xác minh không có dữ liệu thật hoặc secret trong log.
- Kiểm tra capacity Stable nhận 100% traffic.
- Ghi bài học và action item.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | ID, image digest, config và schema version |
| Strategy | Recreate / Rolling / Blue-Green / Canary |
| Checkpoint | C0–C7 và timestamp |
| Fault | Loại lỗi, thời điểm, phạm vi |
| Pause | Controller/pipeline nào được pause |
| Traffic | Weight trước/sau freeze và observed request share |
| Workload | Ready/terminating Pod, worker và in-flight job |
| Resume | Gate chạy lại, checkpoint và thời gian |
| Rollback | Target revision, route và workload state |
| Data | Migration, invariant, duplicate/missing và compensation |
| Recovery | SLI/SLO, synthetic result, observation window |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 22. Tiêu chí hoàn thành

Một quy trình diễn tập dừng, tiếp tục và quay lui đạt yêu cầu khi nhóm vận hành chứng minh được:

- Pause, stop, freeze exposure, abort, resume và rollback được phân biệt đúng.
- Checkpoint ghi đủ release, artifact, config, schema, routing và workload state.
- Pause Deployment không bị hiểu nhầm là traffic freeze hoặc job pause.
- Pipeline bị hủy không để release tự tiếp tục tăng traffic ngoài ý muốn.
- Mỗi strategy có drill riêng tại các giai đoạn quan trọng.
- Rolling Update được kiểm tra với ReplicaSet mix, maxSurge/maxUnavailable và Pod terminating.
- Blue-Green được kiểm tra với route switch và Blue rollback reserve.
- Canary được kiểm tra với wave, sample, pause, resume và weight rollback.
- Recreate được kiểm tra với downtime, failover và khả năng dựng lại Stable.
- Migration/backfill có checkpoint, idempotency và quy trình phục hồi khi bị ngắt.
- Queue, worker, session và side effect được xử lý khi stop/rollback.
- GitOps/controller ownership không ghi đè quyết định vận hành.
- Recovery gates được chạy lại khi evidence stale hoặc state thay đổi.
- RTO thực tế, evidence và sign-off được lưu.
- Drill có thể lặp lại và cleanup không ảnh hưởng môi trường dùng chung.

Diễn tập chỉ có giá trị khi chứng minh được hệ thống dừng ở trạng thái có kiểm soát, biết chính xác điều gì vẫn đang chạy, và có thể tiếp tục hoặc quay lui từ checkpoint đã xác minh. Với Recreate, Rolling Update, Blue-Green và Canary, pause rollout, điều khiển traffic, xử lý worker và phục hồi dữ liệu là các thao tác riêng cần phối hợp. Khi kiểm tra được các lớp này bằng fault injection và recovery gates, nhóm vận hành mới biết quy trình phát hành có thể chịu được gián đoạn giữa chừng mà không tạo thêm sự cố.
