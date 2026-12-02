# Kiểm chứng dịch vụ đã phục hồi thay vì chỉ kiểm tra lệnh hoàn thành

**Chương: Rollback và Roll-forward**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, trong đó người học so sánh Recreate, Rolling Update, Blue-Green và Canary, thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi một lần triển khai gặp sự cố, pipeline có thể báo lệnh rollback đã chạy thành công, Deployment có thể hiển thị rollout hoàn tất, hoặc load balancer có thể đánh dấu target cũ Healthy. Những tín hiệu đó chỉ xác nhận một phần thao tác điều phối. Chúng chưa chứng minh người dùng đã truy cập được dịch vụ, giao dịch đã hoàn tất đúng, dữ liệu không bị mất, queue đang xử lý bình thường hay các region đã hội tụ.

**Rollback command completed không đồng nghĩa service recovered.** Phục hồi phải được xác minh từ nhiều lớp: trạng thái release và routing, traffic thực tế, SLI/SLO, giao dịch tổng hợp, tính đúng đắn của dữ liệu, dependency, background job và hành vi ở các region. Chỉ kết thúc incident khi có bằng chứng đủ mới, đủ phạm vi và ổn định trong một cửa sổ quan sát đã xác định.

## 1. Phân biệt thao tác rollback với kết quả phục hồi

Rollback là hành động đưa code, configuration, image, routing hoặc workload về trạng thái trước đó. Roll-forward là hành động phát hành một phiên bản sửa lỗi hoặc thay đổi tương thích để đưa hệ thống về trạng thái hoạt động đúng.

Hai hành động này có thể hoàn tất ở tầng điều khiển nhưng dịch vụ vẫn chưa phục hồi:

- Pipeline trả exit code 0 nhưng traffic vẫn đi đến Candidate.
- Deployment đã dùng image cũ nhưng một số Pod chưa Ready hoặc còn xử lý request bằng connection cũ.
- Blue đã nhận traffic lại nhưng database đã được thay đổi bởi Green.
- Canary weight đã về 0 nhưng worker Candidate vẫn tiêu thụ message.
- Pod Ready nhưng payment provider hoặc database vẫn lỗi.
- Error rate giảm vì traffic bị chặn, không phải vì request thành công.
- Queue depth giảm do message bị xóa hoặc dead-letter sai, không phải do xử lý thành công.
- Một region đã rollback nhưng region khác vẫn chạy release lỗi.

Vì vậy, cần theo dõi riêng:

| Lớp | Câu hỏi xác minh |
|---|---|
| Command/pipeline | Thao tác có được thực thi và kết thúc đúng không? |
| Control plane | Desired release, config và rollout state đã về mục tiêu chưa? |
| Data plane | Proxy, Service, LB và worker ownership đã chuyển đúng chưa? |
| User-facing service | Người dùng có hoàn tất luồng nghiệp vụ thành công không? |
| Data integrity | Giao dịch, schema và dữ liệu đã nhất quán chưa? |
| Dependencies | Database, cache, broker và provider có hoạt động trong ngưỡng không? |
| Regional state | Mọi region/cluster bắt buộc đã hội tụ chưa? |
| Stability | Các chỉ số có duy trì ổn định đủ lâu không? |

## 2. Định nghĩa Recovery Contract trước khi thực hiện rollback

Recovery Contract là tập bằng chứng và điều kiện để tuyên bố dịch vụ đã phục hồi. Nó cần được xác định theo dịch vụ, mức độ quan trọng và loại sự cố.

Một contract nên nêu rõ:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Service scope | Service, environment, region, cluster và route bị ảnh hưởng |
| Target release | Release ID, image digest và config revision cần phục hồi |
| Traffic owner | Version hoặc pool nào được phép nhận traffic production |
| User-facing SLI | Availability, latency, transaction success hoặc metric nghiệp vụ |
| Data invariants | Các điều kiện dữ liệu bắt buộc phải đúng |
| Dependency health | Database, broker, cache và external provider cần kiểm tra |
| Async processing | Queue lag, oldest age, retry và DLQ |
| Coverage | Region, route, tenant/cohort hoặc partition bắt buộc |
| Freshness | Tuổi tối đa của evidence |
| Sample/window | Minimum sample và thời gian ổn định |
| Threshold | Ngưỡng tuyệt đối và so sánh với baseline |
| Owner | Người chịu trách nhiệm xác nhận |
| Stop condition | Điều kiện phải dừng, rollback tiếp hoặc mở incident |
| Audit | Thời điểm, kết quả, truy vấn và quyết định |

Không dùng cùng một recovery contract cho API đọc catalog, hệ thống thanh toán và worker xử lý hóa đơn. API có thể phục hồi khi availability/latency ổn định; payment còn cần xác minh transaction correctness, duplicate charge và reconciliation.

## 3. Các trạng thái phục hồi cần phân biệt

Một mô hình trạng thái hữu ích:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| ROLLBACK_REQUESTED | Đã quyết định rollback | Bắt đầu thao tác |
| ROLLBACK_IN_PROGRESS | Workload hoặc routing đang chuyển về target | Theo dõi controller và traffic |
| CONTROL_PLANE_RESTORED | Desired release/config đã về target | Tiếp tục kiểm tra data plane |
| TRAFFIC_RESTORED | Traffic mới đi đến target mong muốn | Kiểm tra user-facing SLI |
| FUNCTIONALLY_RECOVERED | Luồng nghiệp vụ quan trọng hoạt động đúng | Kiểm tra data integrity và async work |
| STABILIZING | Các chỉ số đang được quan sát trong recovery window | Chưa đóng incident |
| RECOVERED | Mọi điều kiện bắt buộc đạt và ổn định | Có thể kết thúc phục hồi |
| INCONCLUSIVE | Evidence thiếu, stale hoặc chưa đủ mẫu | Giữ incident mở và thu thập thêm |
| RECOVERY_FAILED | Target không phục hồi hoặc guardrail tiếp tục vi phạm | Escalate, roll-forward hoặc phương án DR |

Không nên nhảy từ ROLLBACK_IN_PROGRESS thẳng sang RECOVERED chỉ vì command trả về thành công. Một số trạng thái có thể được gộp trong hệ thống thực tế, nhưng evidence của từng lớp vẫn cần được kiểm tra.

~~~mermaid
stateDiagram-v2
    [*] --> ROLLBACK_REQUESTED
    ROLLBACK_REQUESTED --> ROLLBACK_IN_PROGRESS
    ROLLBACK_IN_PROGRESS --> CONTROL_PLANE_RESTORED
    CONTROL_PLANE_RESTORED --> TRAFFIC_RESTORED
    TRAFFIC_RESTORED --> FUNCTIONALLY_RECOVERED
    FUNCTIONALLY_RECOVERED --> STABILIZING
    STABILIZING --> RECOVERED: Gates pass for recovery window
    STABILIZING --> INCONCLUSIVE: Evidence missing or too little
    INCONCLUSIVE --> STABILIZING: Evidence restored
    STABILIZING --> RECOVERY_FAILED: Guardrail violated
    RECOVERY_FAILED --> ROLLBACK_IN_PROGRESS: Retry or change recovery plan
    RECOVERY_FAILED --> [*]
    RECOVERED --> [*]
~~~

## 4. Control plane đã đúng chưa?

Trước tiên xác nhận hệ thống điều phối đã đạt desired state:

- Deployment/StatefulSet/DaemonSet đang tham chiếu image và config revision mục tiêu.
- Số replica desired, updated, ready và available phù hợp.
- Không còn rollout cũ đang tiếp tục hoặc controller khác ghi đè.
- Pod mới đã qua startup và readiness.
- Không có CrashLoopBackOff, ImagePullBackOff hoặc restart bất thường.
- ConfigMap, Secret reference và feature flag ở đúng revision.
- Autoscaler không liên tục scale do thiếu capacity.
- GitOps controller không tự áp dụng lại Candidate.
- Job migration hoặc release hook đã ở trạng thái mong muốn.

Ví dụ Kubernetes:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl get deployment catalog-api -n production -o wide
kubectl get rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
kubectl describe deployment catalog-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Các lệnh này giúp xác nhận trạng thái workload. Chúng không xác minh request thực tế đã đi đúng version hoặc nghiệp vụ đã hoạt động. Ghi lại image digest, revision và thời điểm quan sát; không chỉ dựa vào tag có thể bị thay đổi.

## 5. Data plane và traffic đã chuyển về đúng target chưa?

Sau khi control plane hội tụ, kiểm tra các thành phần thực sự phân phối traffic:

- Service selector và EndpointSlice.
- Ingress route, Gateway API hoặc service mesh destination.
- Cloud load balancer target health và listener/rule.
- Canary weight, header routing, cookie affinity hoặc feature flag.
- DNS/global traffic manager nếu có.
- Connection pool, keep-alive, HTTP/2 và WebSocket connection cũ.
- Consumer group, queue subscription và partition ownership đối với worker.

Một cấu hình route hiển thị Candidate weight bằng 0 chưa chứng minh không còn request đến Candidate. Có thể tồn tại connection đã thiết lập, cache route, sticky session, retry hoặc một worker độc lập.

Kiểm tra bằng cả cấu hình và telemetry thực tế:

~~~bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o yaml
kubectl get pods -n production -l app=catalog-api -o 'custom-columns=NAME:.metadata.name,IMAGE:.spec.containers[*].image,READY:.status.containerStatuses[*].ready'
~~~

Đối chiếu access log/trace có release ID để xác nhận request mới thực sự đi đến target. Với traffic toàn cầu, kiểm tra từng region và resolver/routing layer liên quan.

## 6. Kiểm chứng bằng user-facing SLI

Một service có thể có đủ Pod và target Healthy nhưng vẫn không đáp ứng người dùng. Recovery cần đánh giá các SLI phản ánh kết quả thực tế.

Các nhóm SLI phổ biến:

| SLI | Cách đo | Câu hỏi |
|---|---|---|
| Availability | Request thành công / request hợp lệ | Người dùng có truy cập được không? |
| Latency | p50/p95/p99 theo route | Request có hoàn tất đủ nhanh không? |
| Correctness | Kết quả nghiệp vụ đúng / giao dịch được xác minh | Kết quả có chính xác không? |
| Freshness | Tuổi dữ liệu được phục vụ | Người dùng có nhận dữ liệu đủ mới không? |
| Throughput | Công việc hoàn tất trên một đơn vị thời gian | Hệ thống có xử lý được nhu cầu không? |
| Durability | Giao dịch đã commit và còn tồn tại khi đọc lại | Dữ liệu có được lưu bền vững không? |
| Queue health | Lag và oldest message age | Công việc nền có đang bắt kịp không? |

Đánh giá theo route và loại nghiệp vụ. Một endpoint health 200 không chứng minh checkout, login hoặc export hoạt động. Synthetic transaction nên đi qua đường đi gần giống người dùng và kiểm tra kết quả cuối, nhưng cần dùng dữ liệu test và tài khoản được cô lập.

### 6.1. So sánh với baseline và SLO

Đừng chỉ nhìn metric hiện tại có màu xanh. So sánh:

- Trước sự cố.
- Trong thời gian release lỗi.
- Sau khi rollback/roll-forward.
- Stable cohort và Candidate cohort nếu cả hai còn tồn tại.
- Region hoặc route bị ảnh hưởng với nhóm không bị ảnh hưởng.

Sử dụng cả ngưỡng tuyệt đối và tương đối. Ví dụ p95 phải dưới SLO và không cao hơn baseline quá mức cho phép. Error rate có thể dưới ngưỡng nhưng business success vẫn thấp do lỗi nghiệp vụ không trả HTTP 5xx.

## 7. Dùng synthetic transaction để xác minh luồng quan trọng

Synthetic check nên kiểm tra kết quả nghiệp vụ end-to-end thay vì chỉ gọi một health endpoint.

Ví dụ checkout test:

1. Tạo một cart bằng dữ liệu test.
2. Thêm sản phẩm thử nghiệm.
3. Tính tổng tiền và kiểm tra currency/tax.
4. Gửi yêu cầu checkout tới sandbox hoặc payment test provider.
5. Xác nhận order được tạo đúng một lần.
6. Đọc lại order và trạng thái payment.
7. Xác nhận event cần thiết được phát.
8. Dọn dữ liệu test theo policy.

Với login, kiểm tra token được cấp và có thể dùng để truy cập một resource thử nghiệm. Với catalog, kiểm tra record đã cập nhật và đọc được qua đường đi phục vụ thực tế.

Synthetic test phải có timeout, retry giới hạn và idempotency. Không để test tự tạo giao dịch thật hoặc gây side effect không thể đảo ngược.

## 8. Xác minh dữ liệu và side effect sau rollback

Rollback code không tự đảo ngược mọi thay đổi dữ liệu. Nếu release lỗi đã ghi dữ liệu, phát event, gửi email hoặc gọi payment provider, đưa image cũ trở lại không làm các side effect đó biến mất.

Kiểm tra:

- Database schema và migration version.
- Số transaction tạo mới, cập nhật, hủy hoặc duplicate.
- Unique constraint và referential integrity.
- Dữ liệu được ghi bởi Candidate trong cửa sổ sự cố.
- Event đã phát và consumer đã xử lý.
- Payment/refund hoặc external side effect cần reconciliation.
- Cache invalidation và materialized view.
- CDC/replication lag và consistency giữa region.
- Backup, snapshot hoặc audit record cần thiết.

Ví dụ một invariant:

~~~sql
SELECT order_id, COUNT(*) AS payment_count
FROM payments
WHERE environment = 'recovery-test'
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Query trên chỉ minh họa việc tìm payment record trùng theo order trong dữ liệu thử nghiệm. Trong production cần dùng khóa nghiệp vụ đúng, phân biệt retry hợp lệ với duplicate thực sự và không chạy query nặng trên bảng lớn khi hệ thống đang phục hồi.

Nếu migration đã contract schema hoặc dữ liệu mới không tương thích với code cũ, rollback ứng dụng có thể không an toàn. Cần chọn roll-forward, adapter, backfill/compensation hoặc restore theo kế hoạch đã được đánh giá. Không chạy migration down tự động khi chưa xác minh khả năng mất dữ liệu.

## 9. Kiểm tra queue và background worker

Dịch vụ API có thể trở lại bình thường trong khi backlog vẫn tăng. Worker cần được kiểm tra riêng:

- Consumer đang dùng release/version mục tiêu.
- Worker không tiếp tục nhận job từ Candidate ngoài ý muốn.
- Queue depth và oldest message age đang giảm hoặc nằm trong SLO.
- Consumer lag theo group/partition đã ổn định.
- Retry rate và DLQ không tăng bất thường.
- Message được ack/commit sau khi side effect hoàn tất.
- Job đang chạy trước rollback đã hoàn tất hoặc checkpoint đúng.
- Không có duplicate business operation sau redelivery.
- Producer và consumer tương thích schema message.

Queue depth giảm chưa chắc là phục hồi: message có thể bị drop, expire hoặc dead-letter. Phải kiểm tra completed count, failure count, DLQ và business outcome.

Với Kafka, xác minh offset theo group và partition. Với RabbitMQ, kiểm tra unacked, redelivery và DLQ. Với SQS, xem visible/in-flight count, age of oldest message và redrive/DLQ.

## 10. Dependency và capacity đã phục hồi chưa?

Rollback có thể giảm tải lên dependency nhưng cũng có thể tạo tải mới do reconnect, cache cold hoặc retry storm.

Kiểm tra:

- Database latency, connection count, lock wait và replication.
- Cache hit ratio, miss rate và eviction.
- Message broker throughput, lag và connection.
- External API latency, error, timeout và rate limit.
- DNS/TLS/connectivity.
- CPU throttling, memory pressure, OOM và node capacity.
- Connection pool saturation.
- Retry volume và circuit breaker state.

Nếu Candidate đã làm tăng số connection hoặc tạo retry, sau rollback các kết nối cũ có thể chưa đóng ngay. Đừng chỉ nhìn CPU giảm để kết luận mọi dependency đã bình thường.

## 11. Session và kết nối lâu dài

Các session đã được thiết lập trước rollback có thể tiếp tục gắn với instance cũ hoặc route cũ:

- HTTP keep-alive connection.
- HTTP/2/gRPC streams.
- WebSocket.
- Sticky session/cookie.
- Client cache hoặc DNS cache.
- Connection pool trong service-to-service traffic.

Cần xác minh:

- Request mới được route đến target mong muốn.
- Connection cũ được drain hoặc đóng theo policy.
- Client reconnect không tạo reconnect storm.
- Session/token format tương thích với version phục hồi.
- Không có session state chỉ tồn tại trong memory của Candidate.
- WebSocket/gRPC client có reconnect/resume đúng cách.

Nếu session state không được chia sẻ hoặc không tương thích, rollback có thể khiến người dùng phải đăng nhập lại hoặc mất một phiên làm việc. Đây là một tác động cần đo và thông báo theo incident policy.

## 12. Xác minh theo từng region và cluster

Một release đa vùng chỉ được xem là phục hồi khi tất cả scope bắt buộc đạt target hoặc có ngoại lệ được chấp thuận.

Bảng theo dõi:

| Region | Target release | Traffic owner | Ready capacity | SLI | Data/queue | Result |
|---|---|---|---|---|---|---|
| ap-southeast-1 | stable-4.8.1 | Stable | Đủ | Đạt | Đạt | PASS |
| ap-northeast-1 | stable-4.8.1 | Stable | Đủ | Đạt | Đạt | PASS |
| eu-west-1 | candidate-4.8.2 | Candidate | Đủ | Chưa rõ | Chưa rõ | UNKNOWN |

Ví dụ cho thấy hai region đã rollback nhưng một region vẫn chạy Candidate. Tổng hợp toàn cục không được PASS nếu region thứ ba nằm trong phạm vi bắt buộc.

Kiểm tra DNS/global load balancing, failover routing, replication lag và traffic shift. Nếu một region được cố ý giữ ở trạng thái degraded, phải ghi rõ scope, owner, user impact và điều kiện đóng ngoại lệ.

## 13. Định nghĩa recovery window và tiêu chí ổn định

Một snapshot tốt tại một thời điểm không chứng minh hệ thống đã ổn định. Recovery window là khoảng thời gian mà các điều kiện phục hồi phải tiếp tục đạt.

Chọn recovery window dựa trên:

- Chu kỳ traffic và business workload.
- SLO evaluation window.
- Thời gian retry/visibility timeout của queue.
- Thời gian hoàn tất các batch hoặc scheduled job.
- Độ trễ của business outcome.
- Số mẫu tối thiểu cần quan sát.
- Đặc tính cache warm-up và autoscaling.

Ví dụ policy minh họa:

| Điều kiện | Ngưỡng ví dụ |
|---|---|
| Availability | Đạt SLO trong toàn bộ recovery window |
| p95 latency | Dưới ngưỡng route-specific |
| Error rate | Dưới hard threshold và gần baseline |
| Synthetic transaction | Thành công liên tiếp theo lịch kiểm tra |
| Ready capacity | Đủ capacity, không có restart bất thường |
| Queue oldest age | Không tăng liên tục và dưới SLO |
| Data invariant | Không phát hiện sai lệch chưa xử lý |
| Dependency | Không có saturation hoặc timeout kéo dài |
| Evidence freshness | Dữ liệu còn trong freshness limit |
| Coverage | Tất cả region/route bắt buộc có evidence |

Không dùng nguyên xi một khoảng 5 hoặc 10 phút cho mọi dịch vụ. Ví dụ trên cần điều chỉnh theo SLO và độ trễ của nghiệp vụ. Với payment, cần đủ thời gian để đối soát kết quả; với API đọc, recovery window có thể ngắn hơn nếu tải và SLO cho phép.

## 14. Recovery gate: PASS, FAIL, INCONCLUSIVE và UNKNOWN

Mỗi điều kiện phục hồi cần trả trạng thái có ý nghĩa:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Evidence mới, đủ phạm vi và điều kiện đạt | Tiếp tục xác minh các gate khác |
| FAIL | Có bằng chứng hợp lệ cho thấy dịch vụ chưa an toàn | Giữ incident mở; sửa tiếp hoặc rollback/roll-forward |
| INCONCLUSIVE | Có dữ liệu nhưng chưa đủ mẫu hoặc thời gian | Tiếp tục quan sát trong giới hạn đã định |
| UNKNOWN | Thiếu hoặc không xác minh được evidence | Không tuyên bố recovered; khôi phục nguồn |
| STALE | Evidence đã quá cũ | Thu thập dữ liệu mới |

Không ép UNKNOWN thành PASS. Nếu metrics pipeline bị lỗi, cần sửa telemetry hoặc dùng nguồn dự phòng đã được policy công nhận. Một health endpoint trả 200 không thay thế được business transaction hoặc data integrity gate.

Tổng hợp recovery:

~~~text
if any critical recovery gate == FAIL:
    recovery = FAIL
elif any required gate == FAIL:
    recovery = RECOVERY_FAILED
elif any required gate in [UNKNOWN, STALE, INCONCLUSIVE]:
    recovery = NOT_CONFIRMED
elif all required gates == PASS:
    recovery = RECOVERED
else:
    recovery = NOT_CONFIRMED
~~~

Hard safety evidence như duplicate charge đã xác minh có thể tạo FAIL ngay cả khi chưa đủ số mẫu thống kê cho metric tổng hợp. Ngược lại, tỷ lệ lỗi bằng 0 với denominator bằng 0 không thể tạo PASS.

## 15. Rollback và roll-forward: chọn cách nào để phục hồi?

Rollback phù hợp khi target cũ vẫn tương thích với schema, dữ liệu và dependency hiện tại, đồng thời có thể khôi phục traffic an toàn.

Roll-forward phù hợp khi:

- Schema đã thay đổi theo cách code cũ không thể sử dụng.
- Dữ liệu mới không thể chuyển ngược an toàn.
- Lỗi có thể được sửa bằng một release nhỏ hơn.
- Rollback sẽ làm mất cập nhật hoặc phá vỡ workflow.
- Một config/feature flag fix có thể giảm rủi ro nhanh hơn.

Có thể kết hợp: giảm Candidate traffic, giữ schema mở rộng, triển khai hotfix tương thích và sau đó mở traffic dần. Không xem roll-forward là lý do để bỏ qua recovery verification; phiên bản sửa lỗi cũng phải qua cùng evidence gates.

Trước khi chọn, đánh giá:

- Code/schema compatibility.
- Side effect đã xảy ra.
- Khả năng phục hồi dữ liệu.
- Traffic ownership.
- Thời gian triển khai và blast radius.
- Khả năng rollback lần nữa nếu hotfix không đạt.

## 16. Runbook xác minh phục hồi sau rollback

**Bước 1 – Ghi nhận target và phạm vi**

- Ghi incident ID, release lỗi và target release.
- Ghi image digest, config revision và feature flag state.
- Liệt kê region, cluster, route, worker và dependency bị ảnh hưởng.
- Chỉ định recovery owner và người xác nhận.

**Bước 2 – Xác minh control plane**

- Kiểm tra Deployment/StatefulSet revision và image digest.
- Kiểm tra replica desired/ready/available.
- Kiểm tra Pod restart, events và readiness.
- Kiểm tra GitOps hoặc controller không áp dụng lại release lỗi.

**Bước 3 – Xác minh data plane**

- Kiểm tra Service/EndpointSlice.
- Kiểm tra Ingress/Gateway/service mesh route.
- Kiểm tra cloud LB target health và traffic weight.
- Kiểm tra access logs/trace để xác nhận request mới đến đúng version.
- Kiểm tra worker/consumer ownership và partition assignment.

**Bước 4 – Kiểm tra user-facing behavior**

- Chạy synthetic transaction cho luồng quan trọng.
- Theo dõi availability, latency và error theo route.
- So sánh với baseline và SLO.
- Kiểm tra client/session reconnect nếu có.

**Bước 5 – Kiểm tra data integrity**

- Đối soát transaction trong cửa sổ sự cố.
- Kiểm tra duplicate/missing record và business invariant.
- Xác minh schema và migration compatibility.
- Kiểm tra event/outbox/CDC và replication.
- Xử lý compensation hoặc reconciliation nếu cần.

**Bước 6 – Kiểm tra async workload và dependency**

- Xem queue lag, oldest age, retry, unacked và DLQ.
- Kiểm tra database/cache/provider và connection pool.
- Xác minh job đang chạy đã hoàn tất hoặc checkpoint.
- Kiểm tra capacity và autoscaling.

**Bước 7 – Chạy recovery window**

- Đợi đủ sample và chu kỳ nghiệp vụ.
- Xác minh evidence freshness/completeness.
- Theo dõi mọi gate bắt buộc liên tục.
- Nếu gate FAIL, tiếp tục xử lý; nếu UNKNOWN/INCONCLUSIVE, giữ incident mở.

**Bước 8 – Ghi nhận và đóng incident**

- Lưu query, dashboard, trace và kết quả synthetic test.
- Ghi rõ gate PASS/FAIL/UNKNOWN và ngoại lệ.
- Xác nhận mọi region trong scope.
- Ghi thời điểm phục hồi được xác nhận và người phê duyệt.
- Chỉ đóng incident khi recovery contract đạt.

## 17. Các dấu hiệu phục hồi giả thường gặp

| Dấu hiệu dễ gây nhầm | Vì sao chưa đủ | Bằng chứng cần bổ sung |
|---|---|---|
| Rollback command exit code 0 | Chỉ cho biết command không báo lỗi | Desired state, traffic và user-facing SLI |
| kubectl rollout status thành công | Controller thấy rollout hoàn tất | Synthetic transaction và request theo release |
| Pod Ready | Probe có thể chỉ kiểm tra process | Business path, dependency và data correctness |
| LB target Healthy | Health path có thể không đại diện route thật | End-to-end request và traffic share |
| Error rate bằng 0 | Có thể không có traffic hoặc telemetry bị mất | Denominator, freshness và synthetic test |
| CPU giảm | Traffic có thể bị chặn hoặc queue đang dừng | Throughput, completion và user success |
| Queue depth giảm | Message có thể bị drop/expire/DLQ | Completed jobs, DLQ và business reconciliation |
| Candidate weight bằng 0 | Connection cũ hoặc worker vẫn chạy | Access trace, connection state và consumer ownership |
| Region chính đã ổn định | Region khác vẫn chạy release lỗi | Per-region release, route và SLI |
| Không còn alert | Alert/telemetry có thể bị mất hoặc bị mute | Alert pipeline health và evidence source |

## 18. Ví dụ recovery report

Một báo cáo phục hồi nên trình bày kết quả và evidence:

~~~yaml
recovery:
  incidentId: INC-2026-1042
  service: catalog-api
  failedRelease: 4.8.2
  targetRelease: 4.8.1
  targetImageDigest: sha256:example
  configRevision: catalog-config-184
  scope:
    regions:
      - ap-southeast-1
      - ap-northeast-1
  gates:
    controlPlane:
      status: PASS
      evidence: deployment revision and ready replicas
    traffic:
      status: PASS
      evidence: route weights and observed release labels
    availability:
      status: PASS
      evidence: SLI within target during recovery window
    syntheticCheckout:
      status: PASS
      evidence: test transaction completed in sandbox
    dataIntegrity:
      status: INCONCLUSIVE
      evidence: reconciliation still running
    queueHealth:
      status: PASS
      evidence: oldest age and retry rate within target
  overall: NOT_CONFIRMED
  reason: required dataIntegrity gate is inconclusive
~~~

Đây là cấu trúc báo cáo minh họa, không phải schema Kubernetes chuẩn. Image digest và evidence cần được thay bằng giá trị thực; không dùng placeholder để tuyên bố hoàn thành. Trong ví dụ, phần lớn gate PASS nhưng data integrity chưa kết luận nên overall vẫn NOT_CONFIRMED.

## 19. Bài thực hành: chứng minh dịch vụ đã phục hồi

Thực hiện trong lab hoặc staging với một API, database test, queue và hai release Stable/Candidate. Dùng dữ liệu giả lập và side effect sandbox.

**Bước 1 – Tạo trạng thái trước sự cố**

- Deploy Stable và ghi image digest/config revision.
- Ghi baseline availability, p95, error rate và throughput.
- Chạy synthetic transaction thành công.
- Ghi queue lag và data invariant.

**Bước 2 – Mô phỏng release lỗi**

- Deploy Candidate có lỗi được kiểm soát trong một route.
- Cho một phần traffic tổng hợp đi đến Candidate.
- Ghi release label, error, latency và business result.
- Phát một số message thử nghiệm để kiểm tra worker behavior.

**Bước 3 – Thực hiện rollback**

- Chuyển routing hoặc workload về Stable.
- Ghi command result và controller status.
- Không đánh dấu service recovered tại bước này.

**Bước 4 – Xác minh control plane và data plane**

- Kiểm tra image/config target.
- Kiểm tra Pod Ready/Available và EndpointSlice.
- Kiểm tra LB/Ingress route và traffic share.
- Kiểm tra không còn request mới đến Candidate.

**Bước 5 – Kiểm tra nghiệp vụ và dữ liệu**

- Chạy synthetic transaction qua đường đi thật của lab.
- Đọc lại record đã tạo và xác minh trạng thái.
- Kiểm tra duplicate/missing side effect.
- Đối chiếu event và queue completion.

**Bước 6 – Theo dõi recovery window**

- Thu thập đủ request và sample.
- Theo dõi availability, p95, error, dependency và queue lag.
- Kiểm tra telemetry freshness/completeness.
- Giữ một gate ở trạng thái INCONCLUSIVE để xác minh overall không thể PASS.

**Bước 7 – Hoàn tất**

- Khôi phục evidence còn thiếu.
- Chạy lại recovery window.
- Chỉ đánh dấu RECOVERED khi mọi gate bắt buộc PASS.
- Lưu recovery report, dashboard query và audit record.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Incident/release | Incident ID, failed release, target release |
| Artifact/config | Image digest, config revision, feature flag |
| Control plane | Revision, desired/ready/available replicas |
| Data plane | EndpointSlice, route, LB health và traffic share |
| User-facing | Availability, latency, error và synthetic result |
| Data integrity | Duplicate/missing record, transaction reconciliation |
| Async work | Queue lag, oldest age, retry, DLQ và completion |
| Dependencies | DB, cache, broker và provider |
| Region coverage | Target release và gate result từng region |
| Recovery window | Thời lượng, sample và evidence freshness |
| Decision | RECOVERED / NOT_CONFIRMED / RECOVERY_FAILED |
| Sign-off | Recovery owner, approver và thời điểm |

## 20. Tiêu chí hoàn thành

Dịch vụ chỉ được xác nhận đã phục hồi khi nhóm vận hành chứng minh được:

- Target release, image digest và config revision đúng ở mọi scope bắt buộc.
- Control plane đã hội tụ và không còn controller ghi đè ngoài ý muốn.
- Endpoint, route, load balancer và worker ownership đã chuyển đúng.
- Request mới thực tế đi đến target mong muốn.
- User-facing SLI đạt SLO hoặc recovery threshold đã định nghĩa.
- Synthetic transaction hoàn tất đúng luồng nghiệp vụ.
- Data integrity, schema compatibility và side effect đã được kiểm tra.
- Queue, worker, retry và DLQ không che giấu công việc bị mất.
- Database, cache và external dependency có capacity và latency phù hợp.
- Session/connection cũ được drain hoặc xử lý theo policy.
- Tất cả region/cluster trong phạm vi có evidence mới và đầy đủ.
- Recovery window đạt đủ thời gian và sample.
- Không có gate bắt buộc ở trạng thái UNKNOWN, STALE hoặc INCONCLUSIVE.
- Recovery report, evidence và sign-off được lưu lại.

Rollback và roll-forward là thao tác khôi phục trạng thái triển khai. Phục hồi dịch vụ là kết quả phải được chứng minh bằng hành vi thực tế, tính đúng đắn của dữ liệu và sự ổn định trong thời gian quan sát. Khi kiểm tra đủ control plane, data plane, user-facing SLI, dependency, queue và từng region, nhóm vận hành mới có cơ sở kết luận người dùng đã nhận lại dịch vụ an toàn.
