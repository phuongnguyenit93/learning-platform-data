# Xác nhận thành công sau triển khai và bàn giao sang giám sát bình thường

Một lệnh deploy hoàn tất chỉ chứng minh hệ thống triển khai đã áp dụng phiên bản mới theo cách nó được cấu hình. Nó chưa chứng minh người dùng có thể hoàn tất nghiệp vụ, dữ liệu chính xác, dependency hoạt động, độ trễ nằm trong mục tiêu hoặc tác vụ nền đang xử lý bình thường. Vì vậy, sau mỗi release cần có một cổng xác nhận (post-deployment quality gate) trước khi tuyên bố triển khai thành công và chuyển trách nhiệm từ nhóm phát hành sang hoạt động giám sát thường ngày.

Bài học này thuộc chương **Cổng kiểm soát** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Nội dung hướng dẫn xác minh sau deploy theo nhiều lớp, đặt điều kiện promote/hold/rollback, quan sát trong thời gian ổn định (soak time), ghi nhận bằng chứng và bàn giao đầy đủ cho đội vận hành/on-call trên Kubernetes hoặc cloud.

## 1. Phân biệt deploy hoàn tất và release thành công

Deploy là thao tác đưa artifact/configuration tới môi trường. Release thành công là kết quả đã được xác minh theo tiêu chí kỹ thuật và nghiệp vụ. Hai trạng thái này có thể cách nhau:

- Deployment controller báo rollout complete nhưng route mới trả 500.
- Pod Ready nhưng request đầu tiên lỗi do cache chưa warm.
- Canary có error rate thấp nhưng traffic quá ít để kết luận.
- Service health endpoint trả 200 nhưng thanh toán hoặc tạo đơn thất bại.
- API hoạt động nhưng consumer không xử lý queue, khiến công việc tồn đọng.
- Ứng dụng mới chạy được nhưng database migration làm phiên bản cũ không thể rollback.
- Metrics kỹ thuật ổn định nhưng alert chưa được route tới đúng on-call.

Một quality gate sau deploy cần trả lời:

1. Đúng artifact, cấu hình và release đã được triển khai?
2. Các instance đã sẵn sàng và traffic được định tuyến đúng?
3. Luồng nghiệp vụ quan trọng hoạt động?
4. Dữ liệu, event và side effect có chính xác?
5. Errors, latency, traffic và saturation nằm trong ngưỡng?
6. Dependency, queue và tác vụ nền đang khỏe?
7. Có thể dừng, rollback hoặc roll-forward nếu phát hiện vấn đề?
8. Đội vận hành có dashboard, alert, runbook và thông tin ownership?

Chỉ khi các điều kiện phù hợp với mức rủi ro đã đạt, release mới được đánh dấu thành công và chuyển sang giám sát bình thường.

## 2. Vòng đời của post-deployment quality gate

Một quy trình phổ biến gồm các giai đoạn sau:

~~~text
Deploy artifact/configuration
            |
            v
Check rollout and infrastructure state
            |
            v
Verify readiness and traffic routing
            |
            v
Run smoke tests and critical journeys
            |
            v
Check data, dependencies and async work
            |
            v
Observe metrics during soak window
            |
       +----+----+
       |         |
       v         v
    Gate PASS  Gate FAIL / uncertain
       |         |
       v         v
 Handoff to    Hold / rollback /
 normal ops    roll-forward / investigate
       |
       v
 Close release watch and record evidence
~~~

Không phải mọi release đều cần cùng thời gian soak hoặc cùng bộ kiểm tra. Một thay đổi text tĩnh có thể chỉ cần kiểm tra route và asset; một release checkout, payment hoặc migration dữ liệu cần xác minh nghiệp vụ, đối soát và khả năng phục hồi sâu hơn.

### Các mốc trạng thái nên phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| Deployed | Artifact/configuration đã được áp dụng |
| Rolled out | Controller đã hoàn tất thay thế workload theo strategy |
| Ready | Các instance đạt điều kiện readiness |
| Smoke passed | Các kiểm tra nhanh và hành trình trọng yếu đã đạt |
| Observing | Đang theo dõi metric và nghiệp vụ trong soak window |
| Accepted | Các quality gate bắt buộc đạt, release được chấp nhận |
| Handed off | Đã bàn giao dashboard, alert, runbook và ownership |
| Closed | Kết thúc release watch, lưu bằng chứng và đóng release record |

Có thể gộp một số trạng thái trong hệ thống quản lý release, nhưng cần biết rõ điều kiện chuyển trạng thái. Không dùng chữ “success” cho mọi mốc.

## 3. Xác định quality gate trước khi deploy

Gate hiệu quả khi được định nghĩa trước release, có thể đo và có người chịu trách nhiệm. Nếu chỉ quyết định tiêu chí sau khi thấy lỗi, nhóm dễ thay đổi ngưỡng để hợp thức hóa một release chưa an toàn.

Mỗi gate nên có:

- **Scope:** service, route, region, cluster, tenant hoặc cohort được kiểm tra.
- **Signal:** metric, test, log, trace, trạng thái controller hoặc kết quả nghiệp vụ.
- **Threshold:** ngưỡng đạt/không đạt, bao gồm cửa sổ thời gian và mẫu tối thiểu.
- **Owner:** người/nhóm chịu trách nhiệm đọc kết quả và quyết định.
- **Action:** promote, hold, rollback, roll-forward hoặc mở incident.
- **Evidence:** link dashboard, test result, release ID và thời điểm xác minh.

Ví dụ:

| Gate | Điều kiện đạt minh họa | Nếu không đạt |
| --- | --- | --- |
| Artifact identity | Image digest, commit và config đúng release record | Dừng promote, xác minh pipeline/artifact |
| Workload | Desired replicas đều available; không có Pod lỗi kéo dài | Hold rollout, điều tra scheduling/probe |
| Critical smoke | Health và các journey quan trọng đều thành công | Dừng traffic candidate, xử lý hoặc rollback |
| Error rate | 5xx/timeout không vượt ngưỡng SLO trong cửa sổ đủ mẫu | Pause hoặc rollback theo severity |
| Latency | p95/p99 nằm trong SLO và không regression vượt ngưỡng | Giữ traffic ở mức hiện tại hoặc rollback |
| Data correctness | Không có mismatch, duplicate hoặc invariant violation | Dừng release và kích hoạt xử lý dữ liệu |
| Async processing | Queue age/lag/retry/DLQ trong giới hạn | Hold, xử lý consumer/dependency |
| Operations handoff | Dashboard, alert, runbook, owner và rollback plan đã xác nhận | Chưa đóng release watch |

Các ngưỡng trong bảng chỉ là ví dụ. Đặt giá trị dựa trên SLO, baseline, traffic volume và mức độ quan trọng của nghiệp vụ.

## 4. Kiểm tra đúng artifact và trạng thái rollout

Trước khi chạy test nghiệp vụ, xác nhận môi trường đang chạy đúng release. Nếu kiểm tra nhầm image, namespace hoặc region, kết quả test không có giá trị cho release hiện tại.

Các thông tin cần đối chiếu:

- Release ID, commit SHA, build number và image digest.
- Tag và digest thực tế trên container đang chạy.
- Helm chart, Kustomize overlay hoặc manifest version.
- ConfigMap, Secret reference và feature flag version.
- Database migration version và schema compatibility.
- Cluster, namespace, region và workload được cập nhật.
- Số replica mong muốn, số replica Ready/Available và Pod restart.
- Service endpoint, Ingress/Gateway route và load balancer target health.

Ví dụ kiểm tra Kubernetes:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o wide
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n checkout
kubectl get endpointslice -n checkout
~~~

Các lệnh trên cung cấp trạng thái hiện tại của workload và endpoint. Cần xem thêm image digest trong Pod spec/status, rollout history và release metadata theo công cụ triển khai của môi trường.

### Rollout complete chưa đủ

Rollout complete có nghĩa Deployment controller đã đạt điều kiện rollout của nó. Điều này không chứng minh:

- Gateway/global load balancer đã hội tụ route.
- Mọi region hoặc cluster đã được cập nhật.
- Request thật có thể hoàn tất nghiệp vụ.
- Dependency không bị quá tải.
- Queue consumer không bị lag.
- Dữ liệu không bị sai.
- SLO vẫn đạt sau khi tăng traffic.

Vì vậy, controller status chỉ là một gate kỹ thuật ban đầu.

## 5. Kiểm tra readiness, endpoint và traffic routing

Sau deploy, xác nhận Pod được đưa vào service discovery khi thực sự sẵn sàng và traffic đi tới đúng backend.

Các điểm kiểm tra:

1. Startup probe đã hoàn tất, readiness ổn định và không flapping.
2. Pod Ready xuất hiện trong EndpointSlice hoặc backend target.
3. Pod NotReady/terminating đã bị loại khỏi đường nhận request mới.
4. Service selector, port, targetPort và network policy đúng.
5. Ingress/Gateway route, TLS, host/path/header match đúng.
6. Load balancer health check và connection draining hoạt động.
7. Canary/Blue-Green weight hoặc selector đang ở đúng tỷ lệ mong muốn.
8. DNS/global routing đã hội tụ nếu release có thay đổi endpoint vùng.

Kiểm tra cả từ bên trong cluster và từ đường truy cập mà người dùng thực sự sử dụng. Một request trực tiếp tới Pod có thể thành công trong khi ingress, WAF, TLS hoặc gateway route đang lỗi.

### Kiểm tra route theo từng lớp

| Lớp | Bằng chứng |
| --- | --- |
| Pod | Readiness condition, container port và log startup |
| Service | EndpointSlice có đúng Pod/port healthy |
| Ingress/Gateway | Route accepted/programmed, backendRefs và rule match |
| Regional load balancer | Backend health, weight và connection draining |
| Global traffic manager/DNS | Region target, failover policy, TTL và phân phối traffic |
| Client | Request từ network path thực tế nhận đúng response |

Không dựa vào một lệnh curl nội bộ để kết luận toàn bộ routing production đã đúng.

## 6. Smoke test và kiểm tra hành trình nghiệp vụ

Smoke test là tập kiểm tra ngắn để xác nhận các chức năng quan trọng vẫn hoạt động sau deploy. Nó nên chạy nhanh, ổn định, có kết quả rõ ràng và tránh tạo side effect không kiểm soát.

Một bộ smoke test có thể gồm:

- Health/readiness endpoint.
- Xác thực bằng một test identity phù hợp.
- Đọc dữ liệu mẫu đã chuẩn bị.
- Thực hiện một thao tác ghi trong tenant/sandbox test.
- Kiểm tra response schema, status code và error format.
- Gọi qua gateway/ingress thật.
- Kiểm tra một dependency critical.
- Xác minh kết quả nghiệp vụ ở nơi dữ liệu được lưu.

### Smoke test khác với test toàn diện

Smoke test không thay thế unit, integration, contract, regression, performance hoặc security testing trước deploy. Mục tiêu của nó là phát hiện lỗi triển khai rõ ràng trong production hoặc staging ngay sau khi release.

Không chạy test tạo payment thật, gửi email khách hàng, tạo shipment hoặc kích hoạt webhook đối tác trong production nếu chưa có cơ chế sandbox/cleanup được phê duyệt. Dùng test account và dữ liệu nhận diện rõ, idempotency key, hoặc thao tác read-only.

### Ví dụ journey cho Checkout

| Bước | Kiểm tra | Kết quả cần xác nhận |
| --- | --- | --- |
| 1 | Gọi API lấy giỏ hàng bằng test identity | Auth và route hoạt động |
| 2 | Tính giá và phí vận chuyển | Currency, tax và total đúng |
| 3 | Tạo đơn test với idempotency key | Chỉ tạo một đơn |
| 4 | Kiểm tra trạng thái đơn | Trạng thái ban đầu đúng |
| 5 | Xác minh event/order record | Dữ liệu và event liên quan nhất quán |
| 6 | Kiểm tra worker xử lý tác vụ nền | Job hoàn tất hoặc có trạng thái chờ đúng |
| 7 | Kiểm tra cleanup/refund trong sandbox nếu cần | Không để lại side effect thử nghiệm |

Journey cần có timeout, expected result và cách dọn dữ liệu test. Nếu thao tác ghi không thể cleanup an toàn, thay bằng test mode hoặc read-only flow.

## 7. Xác minh dữ liệu và tương thích phiên bản

Release có thể chạy khỏe nhưng làm sai dữ liệu hoặc không tương thích với các phiên bản còn tồn tại. Trước khi chấp nhận release, kiểm tra:

- Schema migration đã hoàn tất và đúng phiên bản.
- Ứng dụng cũ/mới có thể cùng hoạt động trong rollout window.
- Record count, tổng tiền, trạng thái và invariant nghiệp vụ không bị sai.
- Không có duplicate transaction hoặc side effect do retry.
- Event schema và consumer tương thích.
- Cache key/format mới không làm hỏng reader cũ.
- Rollback artifact còn khả thi với state hiện tại hoặc đã có recovery plan.
- Backup/PITR và RPO/RTO đã được xác nhận nếu migration có rủi ro dữ liệu.

Ví dụ, khi đổi amount từ đơn vị đồng sang đơn vị nhỏ nhất, smoke test chỉ kiểm tra API trả 200 là không đủ. Cần kiểm tra đơn test, tổng tiền, currency, phép làm tròn và cách phiên bản cũ đọc dữ liệu.

### Kiểm tra dữ liệu theo mức rủi ro

| Mức thay đổi | Kiểm tra gợi ý |
| --- | --- |
| Chỉ thay đổi UI/text | Smoke test hiển thị và route |
| Thay đổi API additive | Contract test với client cũ/mới và response schema |
| Thay đổi business logic | So sánh input/output mẫu, invariant và workflow |
| Expand schema/backfill | Số bản ghi, mismatch, null, duplicate và tiến độ backfill |
| Migration phá hủy | Backup/PITR, compatibility, rollback/roll-forward plan và phê duyệt |
| Payment/event side effect | Idempotency, event count, reconciliation và trạng thái provider |

Không đánh dấu release thành công nếu có lỗi data correctness nghiêm trọng chỉ vì metric HTTP vẫn xanh.

## 8. Kiểm tra dependency và tác vụ nền

Service thường phụ thuộc database, cache, message broker, identity provider, search, storage và API bên ngoài. Một dependency có thể hoạt động trong smoke test đơn lẻ nhưng suy giảm dưới tải sau rollout.

Kiểm tra:

- Database connection pool, query latency, lock wait và replication lag.
- Cache availability, hit ratio, eviction và key version.
- Broker connection, publish/consume rate, consumer count và lag.
- Queue backlog, oldest message age, retry/redelivery và DLQ.
- Worker restart, job completion rate và processing duration.
- Downstream API error, timeout, rate limit và circuit breaker.
- Object storage, DNS, TLS, secret và certificate.

Với worker, xác minh cả message đang in-flight và message đã ack/commit. Khi rollback consumer, message đã xử lý hoặc side effect đã phát sinh không tự quay lại trạng thái trước.

### Kiểm tra queue sau deploy

| Tín hiệu | Điều kiện chấp nhận |
| --- | --- |
| Arrival/completion rate | Consumer theo kịp tốc độ đến hoặc backlog giảm theo kế hoạch |
| Oldest message age | Nằm trong deadline/SLO nghiệp vụ |
| Retry/redelivery | Không tăng bất thường theo release |
| DLQ | Không có burst lỗi mới hoặc message quan trọng bị dead-letter |
| Consumer health | Replica hoạt động, không restart liên tục, progress/offset tiến lên |
| Data reconciliation | Không mất hoặc xử lý trùng công việc |

Một queue có backlog cao không nhất thiết là release lỗi nếu đang xử lý batch đã được lên lịch. Cần so sánh baseline, deadline và drain time.

## 9. Đánh giá bốn tín hiệu vàng sau deploy

Sau khi smoke test đạt, quan sát Errors, Latency, Traffic và Saturation trong soak window. Cần tách metric theo service, route, region, workload class và release version.

| Tín hiệu | Metric | Câu hỏi chấp nhận |
| --- | --- | --- |
| Errors | 5xx, timeout, business failure, retry, DLQ | Có lỗi mới hoặc error ratio vượt SLO không? |
| Latency | p50/p95/p99, dependency duration, queue wait | Tail latency có xấu đi so với baseline không? |
| Traffic | RPS, bytes, route mix, message arrival | Candidate có nhận đúng tải và đủ mẫu không? |
| Saturation | CPU/throttling, memory, disk, network, pool, queue | Có resource/dependency nào tiến gần giới hạn không? |

### So sánh với baseline

Baseline nên lấy từ khoảng thời gian đại diện trước release, có cùng điều kiện traffic nếu có thể. Đối chiếu:

- Cùng route hoặc workload class.
- Cùng region/tenant cohort nếu request mix khác nhau.
- Cùng cửa sổ giờ/ngày khi traffic có chu kỳ.
- Cùng metric semantics, histogram bucket và sampling policy.
- Cùng điều kiện loại trừ health check/synthetic traffic.

Nếu traffic candidate quá ít, không đủ mẫu để đánh giá percentile hoặc error ratio. Khi đó giữ tỷ lệ traffic hiện tại hoặc tiếp tục quan sát; không kết luận PASS chỉ vì chưa thấy lỗi.

## 10. Soak time và điều kiện kết thúc quan sát

Soak time là khoảng thời gian release được giữ ở một mức traffic/replica nhất định để quan sát hành vi thực tế trước khi promote hoặc đóng release watch.

Thời gian phù hợp phụ thuộc:

- Mức độ rủi ro và phạm vi thay đổi.
- Traffic volume và chu kỳ tải.
- Tần suất job/cron/queue workflow.
- Thời gian cache warm, token/session lifetime và TTL.
- Thời gian replication hoặc eventual consistency.
- Số lượng mẫu cần để đánh giá SLI.
- Thời gian phát hiện các lỗi chỉ xảy ra ở giờ cao điểm hoặc batch window.

Một API traffic cao có thể có đủ mẫu trong vài phút; một job chạy mỗi đêm cần quan sát ít nhất chu kỳ job liên quan hoặc có test thay thế đã được chứng minh. Không dùng một soak time cố định cho mọi release.

### Điều kiện kết thúc soak

Có thể kết thúc quan sát khi:

1. Đã qua thời gian tối thiểu theo risk tier.
2. Có đủ request/job volume để đánh giá.
3. Error rate và latency đạt ngưỡng.
4. Saturation và dependency load ổn định.
5. Queue/worker không có backlog hoặc DLQ bất thường.
6. Không có data correctness issue hoặc incident mới liên quan release.
7. Các cảnh báo và dashboard hoạt động đúng.
8. Người có thẩm quyền chấp nhận release và ownership đã được bàn giao.

Nếu một điều kiện chưa có dữ liệu, trạng thái nên là Observing/Unknown thay vì PASS.

## 11. Quyết định PASS, HOLD, ROLLBACK hoặc ROLL-FORWARD

Một quality gate nên có các kết quả rõ ràng:

| Quyết định | Khi sử dụng | Hành động |
| --- | --- | --- |
| PASS | Tất cả gate bắt buộc đạt và có đủ bằng chứng | Promote hoặc bàn giao theo kế hoạch |
| HOLD | Chưa đủ mẫu, metric chưa ổn định hoặc cần điều tra | Giữ traffic/replica ở mức hiện tại, không promote |
| ROLLBACK | Candidate gây lỗi nghiêm trọng và state còn tương thích với phiên bản cũ | Dừng traffic mới, rollback theo runbook và xác minh |
| ROLL-FORWARD | State đã thay đổi hoặc artifact cũ không còn tương thích | Sửa và phát hành bản mới tương thích với state hiện tại |
| INCIDENT | Có ảnh hưởng người dùng/dữ liệu cần điều phối sự cố | Kích hoạt incident process, containment và ownership rõ |

Rollback không luôn là lựa chọn an toàn. Nếu migration đã phá hủy dữ liệu hoặc phiên bản mới đã tạo side effect, đổi image về bản cũ có thể khiến lỗi nặng hơn. Cần kiểm tra state, schema, message và hệ thống ngoài trước khi chọn recovery.

### Gate không đạt nhưng chưa rõ nguyên nhân

Khi metric thiếu, telemetry mất hoặc kết quả test không xác định, không tự coi là thành công. Giữ rollout ở trạng thái an toàn, khôi phục khả năng quan sát và thu thập bằng chứng. Nếu không thể duy trì candidate an toàn, dùng phương án dừng/rollback đã được đánh giá trước.

## 12. Quality gate theo từng deployment strategy

Các chiến lược có điểm xác nhận khác nhau:

| Strategy | Gate trước khi mở traffic | Gate trong rollout | Gate trước khi đóng |
| --- | --- | --- | --- |
| Recreate | Artifact, config, migration và dependency sẵn sàng | Instance mới Ready, smoke test và route hoạt động | SLO, data correctness và queue ổn định sau khi nhận tải |
| Rolling Update | Schema/API tương thích với phiên bản cũ và mới | Mỗi batch Pod Ready, lỗi/latency không regression | Toàn bộ replica mới healthy, không còn Pod cũ ngoài dự kiến |
| Blue-Green | Green warm-up, smoke test, dữ liệu/config tương thích | Cutover weight, backend health và synthetic journey | Traffic chuyển đúng, Blue được giữ trong rollback window theo kế hoạch |
| Canary | Candidate identity, telemetry và routing weight chính xác | Tăng traffic theo gate, đủ mẫu và soak time | Promote toàn bộ hoặc rollback candidate; xác minh stable health |

### Recreate

Vì phiên bản cũ có thể đã dừng trước khi bản mới sẵn sàng, gate trước deploy và kiểm tra khởi động cần được chuẩn bị kỹ. Sau khi instance mới lên, smoke test và kiểm tra nghiệp vụ phải hoàn tất trước khi coi dịch vụ đã phục hồi. Nếu có downtime, đo thời gian gián đoạn thực tế từ phía client.

### Rolling Update

Theo dõi từng batch, không chỉ trạng thái cuối. Một batch có thể làm latency hoặc error rate tăng trước khi Deployment controller báo lỗi. Cần bảo đảm phiên bản cũ và mới cùng dùng được schema/API trong thời gian overlap.

### Blue-Green

Green cần được warm và kiểm tra trước cutover. Sau khi chuyển traffic, xác nhận load balancer đã hội tụ và request thật đi tới Green. Giữ khả năng quay về Blue trong thời gian được định nghĩa, nhưng xác minh Blue vẫn tương thích với dữ liệu được Green ghi.

### Canary

Đặt bước tăng traffic có điều kiện, ví dụ 1% → 5% → 20% → 50% → 100%, nhưng tỷ lệ chỉ là ví dụ. Mỗi bước cần đủ volume và soak window; dừng tăng nếu error, latency, saturation hoặc business metric xấu đi. Không promote chỉ dựa vào phần trăm traffic đã chuyển.

## 13. Handoff từ release team sang normal operations

Bàn giao không chỉ là gửi một tin nhắn “deploy xong”. Đội vận hành cần đủ thông tin để nhận biết vấn đề, hiểu thay đổi và biết hành động khi có cảnh báo.

Gói bàn giao nên có:

- Release ID, service, environment, cluster/region và thời điểm deploy.
- Image digest, commit, chart/manifest và config version.
- Tóm tắt thay đổi nghiệp vụ/kỹ thuật và phạm vi ảnh hưởng.
- Kết quả rollout, smoke test, data validation và soak gate.
- Dashboard chính và dashboard theo release.
- Alert mới/thay đổi, threshold, owner và escalation route.
- Runbook xử lý lỗi phổ biến, rollback/roll-forward và dependency.
- Migration/schema/event/API compatibility và giới hạn rollback.
- Known issues, rủi ro còn lại, workaround và thời hạn xử lý.
- Người chịu trách nhiệm service, database, platform và incident commander.
- Thời điểm kết thúc release watch và người nhận ownership.

### Ai nhận việc gì?

| Vai trò | Trách nhiệm khi handoff |
| --- | --- |
| Release owner | Xác nhận release identity, kết quả gate và rủi ro còn lại |
| Service owner | Chịu trách nhiệm hành vi nghiệp vụ và quyết định kỹ thuật của service |
| On-call/SRE | Nhận dashboard, alert, runbook và điều phối phản ứng vận hành |
| Platform/Infrastructure | Theo dõi cluster, network, ingress, storage và capacity |
| Database owner | Xác nhận migration, data integrity, backup/recovery |
| Product/Business owner | Xác nhận luồng nghiệp vụ, tác động người dùng và tiêu chí chấp nhận |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Dù vậy, mỗi trách nhiệm phải có owner được nêu rõ; không để quyết định rollback hoặc data recovery bị bỏ trống.

## 14. Dashboard, alert và runbook trước khi handoff

Trước khi chuyển sang normal monitoring, xác nhận:

1. Dashboard mở được với quyền của on-call.
2. Metric có dữ liệu mới, không bị scrape gap hoặc label sai.
3. Alert rule đã được nạp và notification route tới đúng channel/on-call.
4. Alert test hoặc kiểm tra route notification đã được thực hiện theo quy trình.
5. Runbook có bước điều tra đầu tiên và hành động giảm tác động.
6. Dashboard thể hiện release/version để phân biệt stable và candidate.
7. Dependency dashboard và service map có thể truy cập.
8. Log/trace có correlation ID và không lộ secret/PII.

Alert tồn tại trong cấu hình nhưng không được route tới người trực vẫn là một lỗ hổng vận hành. Hãy kiểm tra end-to-end đường đi của alert, không chỉ trạng thái rule.

### Runbook tối thiểu

Runbook nên ghi:

- Triệu chứng và mức độ ảnh hưởng.
- Dashboard/metric cần xem đầu tiên.
- Cách xác định release, route, region và dependency liên quan.
- Lệnh kiểm tra an toàn, có namespace/context rõ.
- Điều kiện pause rollout hoặc chuyển traffic.
- Điều kiện rollback artifact, roll-forward hoặc mở incident.
- Tác động tới database, queue, message và side effect.
- Cách xác minh hệ thống phục hồi.
- Người cần liên hệ và escalation path.

Không đưa secret, token hoặc câu lệnh phá hủy vào runbook mà không có cảnh báo và quyền hạn phù hợp. Các thao tác data recovery cần chỉ rõ người có thẩm quyền và điều kiện phê duyệt.

## 15. Release watch và tiêu chí chuyển sang giám sát bình thường

Sau khi gate kỹ thuật và nghiệp vụ đạt, có thể vẫn cần một giai đoạn release watch với người triển khai trực tiếp theo dõi. Handoff sang normal operations xảy ra khi đội nhận đã xác nhận có thể tự theo dõi và phản ứng.

Một quy trình:

1. Release owner trình bày thay đổi và kết quả kiểm tra.
2. On-call mở dashboard và xác nhận alert/notification route.
3. Hai bên rà soát known issues, rollback boundary và escalation.
4. On-call xác nhận nhận ownership.
5. Release owner duy trì hỗ trợ trong khoảng watch đã thống nhất.
6. Khi hết watch và không có điều kiện mở incident, ghi nhận đóng release.

Nếu có cảnh báo đang mở, metric chưa ổn định hoặc data reconciliation còn dang dở, không đóng release watch chỉ vì đã hết thời gian dự kiến. Chuyển sang incident/problem follow-up với owner và deadline rõ.

## 16. Các tình huống cần giữ release ở trạng thái chưa chấp nhận

| Tình huống | Vì sao chưa thể PASS | Hành động |
| --- | --- | --- |
| Pod Ready nhưng smoke test thất bại | Workload sẵn sàng ở mức probe nhưng nghiệp vụ lỗi | Hold traffic/promote, điều tra route và dependency |
| Error rate thấp nhưng traffic quá ít | Chưa đủ mẫu để kết luận | Tiếp tục soak hoặc chạy test/synthetic phù hợp |
| p95 đạt nhưng p99 vượt SLO | Tail latency vẫn ảnh hưởng một nhóm người dùng | Điều tra outlier, dependency và request class |
| Canary ổn nhưng stable bị tăng saturation | Candidate có thể gây tải chung lên dependency | Giảm/pause candidate và đánh giá shared dependency |
| Queue depth giảm nhưng DLQ tăng | Công việc có thể bị loại khỏi luồng bình thường | Kiểm tra DLQ, retry và business reconciliation |
| Migration thành công nhưng phiên bản cũ không đọc schema mới | Rollback artifact không an toàn | Giữ release state và xác nhận roll-forward/recovery |
| Alert không tới on-call | Không bảo đảm phát hiện và phản ứng sự cố | Sửa notification route và xác minh lại |
| Dashboard thiếu metric sau deploy | Không có bằng chứng quan sát đầy đủ | Khôi phục telemetry, giữ trạng thái Observing |
| Global routing chưa hội tụ | Người dùng ở một số vùng vẫn đi tới backend cũ/lỗi | Xác minh DNS/load balancer và từng region |
| Known issue chưa có owner | Rủi ro vận hành không được tiếp nhận | Gán owner, deadline và escalation trước handoff |

## 17. Lưu release evidence và audit trail

Mỗi release nên có một record để người khác có thể hiểu điều gì đã được triển khai, kiểm tra ra sao và vì sao được chấp nhận.

Release record có thể lưu:

| Trường | Nội dung |
| --- | --- |
| Release ID | Định danh duy nhất của lần phát hành |
| Service/environment | Tên service, namespace, cluster và region |
| Artifact | Image digest, commit SHA, build ID |
| Configuration | Chart/manifest, config version và feature flag |
| Strategy | Recreate, Rolling Update, Blue-Green hoặc Canary |
| Timeline | Start, rollout complete, smoke pass, soak start/end, handoff |
| Gate results | PASS/HOLD/FAIL và link bằng chứng từng gate |
| Metrics | Error, latency, traffic, saturation và business SLI |
| Data | Migration ID, schema version, reconciliation và compatibility |
| Recovery | Rollback/roll-forward/compensation plan và giới hạn |
| Ownership | Release owner, service owner, on-call và người chấp nhận |
| Follow-up | Known issue, action, owner và due date |

Lưu link tới dashboard, test report, trace, change record và incident nếu có. Không chụp một ảnh dashboard duy nhất rồi coi đó là bằng chứng đầy đủ nếu không có khoảng thời gian, filter hoặc release identity.

## 18. Thực hành: xác nhận release Checkout API và bàn giao on-call

**Bối cảnh:** Checkout API được nâng từ v1 lên v2 bằng Canary. Candidate đã nhận traffic tăng dần tới 100%, Deployment controller báo hoàn tất và smoke test cơ bản trả kết quả thành công. Nhóm cần xác nhận nghiệp vụ, metric, queue và data trước khi bàn giao cho đội vận hành.

### Phần A — Xác minh release và routing

1. Đối chiếu release ID, image digest, config và namespace.
2. Kiểm tra replica Ready/Available, restart, EndpointSlice và Gateway route.
3. Xác minh traffic production đang đi tới v2 ở mọi region dự kiến.
4. Kiểm tra không còn candidate/stable backend ngoài kế hoạch.

### Phần B — Chạy critical journeys

1. Dùng test identity để đọc giỏ hàng.
2. Tính giá, thuế và phí vận chuyển; so sánh kết quả với expected value.
3. Tạo đơn test bằng idempotency key trong môi trường/luồng được cho phép.
4. Xác minh order record, event và trạng thái payment sandbox.
5. Kiểm tra worker hoàn tất tác vụ và không tạo duplicate.
6. Cleanup hoặc đánh dấu dữ liệu thử nghiệm theo policy.

### Phần C — Đọc quality gate trong soak window

1. So sánh 5xx/timeout, p95/p99 và traffic mix với baseline.
2. Kiểm tra CPU, memory, throttling, DB pool, query latency và cache.
3. Xem queue depth, oldest age, consumer lag, retry và DLQ.
4. Kiểm tra SLI/SLO và error budget.
5. Xác nhận đủ thời gian/mẫu theo risk tier; nếu thiếu dữ liệu, giữ trạng thái Observing.

### Phần D — Bàn giao

1. Mở dashboard chính và dashboard release cho on-call.
2. Xác minh alert được route đúng và runbook có thể truy cập.
3. Trình bày migration, compatibility và giới hạn rollback.
4. Ghi known issues, owner, deadline và escalation path.
5. Nhận xác nhận ownership từ on-call.
6. Đóng release watch khi không còn điều kiện chưa giải quyết.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Release identity | Release ID, digest, commit, config và môi trường |
| Rollout/routing | Replica, readiness, endpoint, Gateway/LB và region |
| Smoke/business | Test run, expected/actual result và dữ liệu test |
| Data integrity | Migration, schema, order/payment/event reconciliation |
| Errors/latency | Error ratio, p95/p99, cửa sổ và baseline |
| Traffic/saturation | RPS/mix, CPU, memory, pool, queue và dependency |
| Async processing | Oldest age, lag, retry, DLQ và completion |
| Soak | Thời gian, volume, gate results và người quyết định |
| Operations | Dashboard, alert route, runbook và on-call acknowledgement |
| Release closure | Known issues, owner, follow-up và thời điểm đóng watch |

## 19. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt deploy complete, rollout complete, smoke passed, accepted và handed off.
2. Xác định quality gate có scope, signal, threshold, owner, action và evidence.
3. Kiểm tra artifact, configuration, workload, endpoint và traffic routing.
4. Thiết kế smoke test cho các journey nghiệp vụ quan trọng mà không tạo side effect ngoài ý muốn.
5. Xác minh schema, dữ liệu, event và khả năng rollback/roll-forward.
6. Đọc errors, latency, traffic và saturation cùng dependency/queue health.
7. Chọn soak time theo risk, traffic volume và chu kỳ nghiệp vụ.
8. Ra quyết định PASS, HOLD, ROLLBACK, ROLL-FORWARD hoặc INCIDENT.
9. Áp dụng gate phù hợp với Recreate, Rolling Update, Blue-Green và Canary.
10. Bàn giao dashboard, alert, runbook, known issues và ownership cho on-call.
11. Lưu release evidence và đóng release watch theo điều kiện rõ ràng.

Một release chỉ nên được chấp nhận khi có bằng chứng rằng phiên bản mới hoạt động đúng ở mức người dùng, dữ liệu và vận hành. Khi quality gate được xác định trước, soak window phù hợp và on-call nhận đủ dashboard, alert, runbook cùng ownership, nhóm có thể chuyển từ hoạt động phát hành sang giám sát bình thường mà vẫn giữ được khả năng phản ứng nếu vấn đề xuất hiện sau deploy.
