# Nhận diện tín hiệu nhiễu do autoscaling, thay đổi tải hoặc phụ thuộc bên ngoài

**Chương: Quan sát và phân tích**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, tập trung vào triển khai an toàn và đánh giá release trên Kubernetes hoặc cloud. Sau khi phát hành, dashboard có thể cho thấy latency tăng, error rate thay đổi, CPU cao hoặc queue lag kéo dài. Những tín hiệu này chưa đủ để kết luận phiên bản mới gây ra sự cố. Cùng thời điểm đó, hệ thống có thể scale-out, traffic tăng đột biến, cơ cấu request thay đổi, cache bị làm lạnh hoặc một dịch vụ bên ngoài gặp vấn đề.

Mục tiêu của bài học là tách **tác động của release** khỏi **các yếu tố gây nhiễu**. Muốn làm được điều đó, cần so sánh các nhóm trong cùng điều kiện, chuẩn hóa metric theo khối lượng và loại traffic, đối chiếu sự kiện autoscaling, theo dõi dependency theo từng hop, và ghi nhận mức độ chắc chắn trước khi tiếp tục, tạm dừng hoặc rollback.

## 1. Tín hiệu quan sát không đồng nghĩa với nguyên nhân

Observability cung cấp bằng chứng về trạng thái hệ thống thông qua metrics, logs và traces. Một tín hiệu thay đổi có thể là:

- **Triệu chứng:** p95 latency tăng sau deploy.
- **Nguyên nhân có thể:** code mới chậm hơn, CPU throttling, cache lạnh, traffic mix khác, database chậm hoặc network bất ổn.
- **Yếu tố gây nhiễu:** autoscaler tăng số Pod cùng lúc, campaign làm request nặng hơn, một region chuyển traffic sang region khác.
- **Bằng chứng phân biệt:** latency theo release và route, thời gian scale event, CPU/request, trace waterfall, dependency latency và traffic share.

Không được suy ra nguyên nhân chỉ từ việc hai sự kiện xảy ra gần nhau. Nếu p95 tăng đúng lúc deploy, đó là tương quan thời gian; cần kiểm tra các thay đổi đồng thời và so sánh nhóm phù hợp.

Một chuỗi phân tích có thể dùng:

~~~mermaid
flowchart TD
    A["Phát hiện metric thay đổi"] --> B["Xác định thời điểm và phạm vi"]
    B --> C["Đối chiếu release và traffic"]
    C --> D["Kiểm tra autoscaling / capacity"]
    D --> E["Kiểm tra dependency và network"]
    E --> F["Phân tầng theo route, region, cohort"]
    F --> G["So sánh Control và Candidate"]
    G --> H{"Bằng chứng đủ quy kết?"}
    H -->|Có| I["Đánh giá tác động release"]
    H -->|Chưa| J["Giữ trạng thái Inconclusive, thu thập thêm"]
    I --> K["Tiếp tục / dừng / rollback theo guardrail"]
~~~

## 2. Phân loại các nguồn nhiễu phổ biến

| Nguồn nhiễu | Tín hiệu dễ thấy | Vì sao có thể gây hiểu nhầm |
|---|---|---|
| Autoscaling | Pod count, CPU, memory và latency thay đổi cùng lúc | Pod mới cần warm-up; capacity và traffic distribution thay đổi |
| Traffic volume | RPS, concurrency, queue depth tăng | Tải cao làm latency tăng dù code không đổi |
| Traffic mix | Route, payload, tenant hoặc region thay đổi | Request nặng hơn làm p95 tăng dù từng loại request không chậm hơn |
| External dependency | DB/API/provider latency hoặc error tăng | Ứng dụng chờ dependency nên latency tăng ở mọi version |
| Cache behavior | Hit ratio giảm, miss tăng | Cache lạnh sau rollout hoặc scale-out làm tăng backend reads |
| Infrastructure | Node pressure, CPU throttling, disk/network saturation | Sự cố hạ tầng có thể trùng với thời điểm phát hành |
| Data pipeline | Metrics trễ, missing samples hoặc label thay đổi | Dashboard có thể hiển thị spike giả hoặc mất dữ liệu |
| Regional routing | Traffic chuyển giữa region | Network distance, capacity và data locality khác nhau |
| Background jobs | Queue lag, retry và worker count tăng | Job backlog có thể tranh chấp CPU/DB với API |
| Scheduled activity | Cron, batch, backup hoặc campaign | Tạo tải theo lịch không liên quan đến code mới |

Một tín hiệu có thể chịu nhiều nguồn nhiễu cùng lúc. Ví dụ scale-out tạo Pod mới, Pod mới làm cache lạnh, cache miss làm database tăng tải, rồi database latency kéo dài request. Cần phân tích cả chuỗi thay vì chỉ xử lý metric cuối cùng.

## 3. Xây dựng baseline trước khi rollout

Baseline là dữ liệu tham chiếu của hệ thống trước khi thay đổi. Baseline tốt phải phản ánh những điều kiện mà release sẽ gặp.

Thu thập tối thiểu:

- Request rate, concurrency và request size.
- p50, p95, p99 latency theo route và traffic class.
- Error rate theo status/error category.
- CPU, memory, throttling, network và connection pool.
- Replica count, desired/ready/available replicas và autoscaler decisions.
- Cache hit ratio, cache warm-up và eviction.
- Database query latency, connection count, lock wait và replication lag.
- External dependency latency, error, timeout và rate limit.
- Queue depth, oldest message age, consumer lag và retry.
- Region, zone, node pool, client platform và tenant cohort.

Baseline cần bao phủ các chu kỳ tải có ý nghĩa như giờ cao điểm, cuối tuần, batch window hoặc lịch campaign. Không so sánh release mới vào giờ cao điểm với baseline chỉ lấy từ giờ thấp điểm.

Nên lưu lại release ID, image digest, config revision, feature flag variant và autoscaler configuration để tái tạo điều kiện so sánh.

## 4. So sánh cùng thời điểm và cùng nhóm traffic

Một cách giảm nhiễu hiệu quả là cho Control và Candidate chạy đồng thời trong cùng cửa sổ quan sát, cùng region và cùng loại traffic nếu thiết kế cho phép.

Ví dụ:

| Nhóm | Release | Region | Route | Traffic share |
|---|---|---|---|---:|
| Control | 4.8.1 | ap-southeast-1 | /checkout | 90% |
| Candidate | 4.8.2 | ap-southeast-1 | /checkout | 10% |

Nếu cả hai nhóm cùng chịu một sự cố của payment provider, latency có thể tăng ở cả hai. Nếu Candidate tăng nhiều hơn Control trong cùng thời điểm và cùng traffic class, đó là bằng chứng mạnh hơn cho thấy có tác động liên quan đến release.

Không nên so sánh hai khoảng thời gian khác nhau nếu có thể tránh. Nếu buộc phải so sánh trước/sau, cần ghi nhận các yếu tố thay đổi giữa hai khoảng và thận trọng khi diễn giải.

### 4.1. Giữ các điều kiện so sánh tương đương

Cố gắng cân bằng hoặc phân tầng theo:

- Region và availability zone.
- Route/endpoint và loại nghiệp vụ.
- Payload size hoặc request complexity.
- Client platform và API version.
- Tenant tier hoặc cohort.
- Cache state nếu có thể quan sát.
- Traffic class: user, synthetic, batch hoặc internal.
- Tỷ lệ read/write và loại truy vấn.

Không cần tạo mọi tổ hợp phân tầng nếu dữ liệu quá thưa. Ưu tiên những chiều có ảnh hưởng lớn đến latency hoặc error rate.

### 4.2. Tránh Simpson's paradox

Một metric tổng hợp có thể cải thiện dù mọi nhóm con đều xấu đi, hoặc xấu đi dù từng nhóm con đều tốt hơn, nếu tỷ trọng traffic giữa các nhóm thay đổi.

Ví dụ, Candidate nhận nhiều request nhẹ hơn nên latency tổng hợp thấp hơn, dù với cùng loại request Candidate thực ra chậm hơn. Khi traffic mix thay đổi, cần xem metric theo route/complexity trước khi kết luận.

Báo cáo nên có cả:

- Metric tổng hợp.
- Metric theo nhóm traffic quan trọng.
- Tỷ trọng traffic của từng nhóm.
- Phương pháp tổng hợp và trọng số đã dùng.

## 5. Chuẩn hóa metric theo tải và capacity

Metric tuyệt đối thường khó so sánh khi số request hoặc số replica thay đổi. Cần xem thêm metric trên mỗi request, mỗi replica hoặc mỗi đơn vị công việc.

Ví dụ:

~~~text
Error rate = Failed requests / Total requests

CPU per request =
Total CPU time consumed / Completed requests

Throughput per ready replica =
Completed requests per second / Ready replicas

Queue processing rate =
Messages successfully processed / Time window

Retry ratio =
Retried messages / Total delivered messages
~~~

Các tỷ lệ này vẫn cần diễn giải theo workload. CPU/request có thể tăng nếu Candidate xử lý nhiều request phức tạp hơn; throughput/replica có thể giảm do partition skew hoặc dependency chậm.

Không chia metric cho replica count một cách máy móc khi một phần replica chưa Ready hoặc chưa nhận traffic. Dùng số replica thực sự phục vụ request trong cùng cửa sổ, và hiển thị cả capacity available lẫn demand.

## 6. Autoscaling tạo ra những tín hiệu gì?

Autoscaler thay đổi số replica hoặc instance để đáp ứng tải. Trong Kubernetes, Horizontal Pod Autoscaler (HPA) thường điều chỉnh replica dựa trên CPU, memory hoặc custom/external metrics. Cluster Autoscaler hoặc node autoscaling có thể bổ sung node khi cluster thiếu capacity.

Các sự kiện autoscaling ảnh hưởng đến quan sát:

- Scale-out làm tăng số Pod nhưng Pod mới chưa chắc nhận traffic ngay.
- Pod mới có thể cần tải config, mở connection pool, warm cache hoặc JIT.
- Trong lúc scheduler tìm node, Pending Pod làm desired replicas khác available replicas.
- HPA có thể phản ứng sau khi tải đã tăng, tạo scale lag.
- Scale-in có thể rút Pod đang giữ connection hoặc cache nóng.
- Metrics CPU trung bình có thể giảm khi thêm replica, dù latency vẫn cao do dependency.
- Thay đổi số Pod có thể làm thay đổi connection count đến database hoặc provider.

Vì vậy, cần đặt annotation/event hoặc telemetry để liên kết thời điểm autoscaler quyết định, Pod được tạo, Pod Ready và Pod bắt đầu nhận traffic.

### 6.1. Đọc HPA cùng workload metrics

Ví dụ kiểm tra:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Đối chiếu:

- Desired replicas và current replicas.
- Ready/available replicas.
- Metric hiện tại và target.
- Thời điểm HPA scale.
- Pod Pending, startup duration và restart.
- Node CPU/memory pressure.
- CPU throttling và request/limit configuration.

Không dùng current replica count riêng lẻ để giải thích latency. Cần biết bao nhiêu replica thực sự Ready và bao nhiêu replica nhận traffic.

### 6.2. Scale lag và warm-up

Một hệ thống có thể nhận traffic tăng từ 100 lên 300 RPS trong vài giây, nhưng autoscaler cần thời gian để thu thập metrics, quyết định, schedule Pod, pull image, startup và cập nhật endpoint.

Trong khoảng này:

- Existing Pod chịu tải cao hơn.
- Queue hoặc connection pool có thể bão hòa.
- p95/p99 tăng tạm thời.
- Pod mới có thể nhận traffic khi cache chưa nóng nếu readiness không bao gồm warm-up.
- Sau khi scale-out, latency có thể giảm dần.

Đây là hiện tượng capacity response, không nhất thiết là regression của release. Tuy nhiên, nếu Candidate làm tăng CPU/request hoặc startup duration, release có thể đang làm autoscaling kém hiệu quả. Phải đo cả thời gian scale và hiệu suất trên mỗi đơn vị tải.

## 7. Thay đổi tải và traffic mix

RPS không mô tả đầy đủ workload. Cùng 1.000 request/giây nhưng chi phí có thể khác nhiều nếu:

- Tỷ lệ endpoint read/write thay đổi.
- Payload lớn hơn.
- Một số tenant chạy truy vấn nặng.
- Tỷ lệ cache hit giảm.
- Request fan-out gọi nhiều dependency hơn.
- Batch hoặc export job chạy cùng lúc.
- Retry tăng làm số lần xử lý thực tế cao hơn request đầu vào.

Nên theo dõi:

| Chiều tải | Metric gợi ý |
|---|---|
| Volume | RPS, messages/s, bytes/s |
| Concurrency | In-flight requests, active workers |
| Complexity | Route, payload size bucket, query class |
| Mix | Tỷ lệ read/write, event type, status code |
| Retry | Attempts/request, retry ratio |
| Queue | Depth, oldest age, consumer lag |
| Distribution | Region, zone, tenant cohort, client platform |

Không gắn raw user ID hoặc tenant ID có cardinality cao vào metric labels. Dùng cohort/tier hoặc dimension đã giới hạn; chi tiết truy vết nên để trong logs/traces với kiểm soát truy cập.

## 8. Cache warm-up và hiệu ứng scale-out

Cache hit ratio có thể giảm sau deployment vì:

- Pod mới có cache local rỗng.
- Rolling Update thay dần Pod cũ bằng Pod mới.
- Scale-out tạo nhiều cache instance chưa có dữ liệu.
- Cache key hoặc serialization format thay đổi.
- TTL đồng loạt hết hạn.
- Eviction tăng do working set lớn hơn.
- Một vùng traffic chuyển sang region chưa có cache nóng.

Cache miss làm tăng request đến database hoặc downstream service. Vì vậy latency của Candidate có thể tăng không phải vì handler chậm mà vì cache chưa được warm.

Cần phân biệt:

- Cache hit ratio theo release/Pod.
- Cache hit ratio tổng thể.
- Miss rate theo key family hoặc route.
- Database QPS và query latency.
- Cache warm-up duration.
- Eviction rate và memory pressure.

Nếu warm-up tạo tải lớn, có thể làm prewarm theo cohort hoặc ramp traffic từ từ. Không prewarm toàn bộ cache cùng lúc nếu nó gây thundering herd lên database.

## 9. Dependency bên ngoài có thể làm nhiễu release analysis

Ứng dụng thường phụ thuộc vào database, payment provider, identity service, DNS, object storage, message broker hoặc API của đối tác.

Khi dependency chậm:

- Application request duration tăng.
- Thread/connection pool bị giữ lâu hơn.
- Timeout và retry tăng.
- Queue lag tăng vì worker xử lý chậm.
- CPU có thể thấp dù latency cao do request đang chờ I/O.
- Nhiều version cùng bị ảnh hưởng nếu dùng chung dependency.

Để xác định nguồn, theo dõi mỗi dependency theo:

- Connect latency và connection errors.
- DNS lookup và TLS handshake.
- Request/response latency.
- Error code, timeout và rate limit.
- Retry count và circuit breaker state.
- Connection pool utilization.
- Region/endpoint/provider.
- Dependency version hoặc config revision nếu có.

Nếu Control và Candidate cùng tăng latency ở đúng dependency và cùng thời điểm, khả năng cao có yếu tố chung. Nếu chỉ Candidate có thêm một hop hoặc retry nhiều hơn, có thể release đã thay đổi cách sử dụng dependency.

## 10. Dùng traces để tách thời gian trong từng hop

Distributed tracing giúp phân rã thời gian request:

~~~text
Request total: 1.800 ms
  API gateway:       40 ms
  Application:      260 ms
    Cache lookup:    20 ms
    Database:       140 ms
    Payment API:  1.300 ms
    Serialization:   30 ms
~~~

Trong ví dụ, payment API chiếm phần lớn thời gian. Nếu cùng trace pattern xuất hiện ở Control và Candidate, cần kiểm tra provider trước khi quy kết code mới.

So sánh traces theo:

- Release ID và version.
- Route và operation.
- Dependency span duration.
- Retry/attempt count.
- Error status.
- Region và network path.
- Cache hit/miss.
- Payload/response size bucket.

Không chỉ xem trace chậm nhất; lấy phân phối span duration và tỷ lệ request có dependency chậm. Sampling có thể làm mất các request hiếm hoặc lỗi; điều chỉnh tail-based sampling hoặc error sampling nếu cần, đồng thời lưu ý chi phí và privacy.

## 11. Phân biệt common-mode failure và release-specific regression

**Common-mode signal** là thay đổi ảnh hưởng đồng thời đến nhiều version hoặc nhiều service dùng chung một dependency/hạ tầng.

**Release-specific signal** là thay đổi tập trung ở Candidate, một route mới hoặc một nhánh code cụ thể.

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Control và Candidate cùng tăng latency | Traffic chung, dependency, region hoặc hạ tầng |
| Chỉ Candidate tăng CPU/request | Code path mới, serialization, algorithm hoặc retry |
| Mọi version ở một region cùng lỗi | Network, node pool, DNS hoặc dependency region |
| Chỉ route mới lỗi ở Candidate | Logic hoặc dependency mới của route |
| Latency tăng khi Pod count tăng rồi giảm | Warm-up/scale lag hoặc cache cold |
| CPU giảm nhưng latency tăng | Dependency wait, lock, queueing hoặc saturation ngoài CPU |
| Queue lag tăng ở mọi consumer | Producer burst, broker hoặc downstream chung |
| Chỉ một partition lag | Hot partition, key skew hoặc consumer assignment |
| Error tăng cùng provider 429 | Rate limit của dependency |
| Error tăng sau config change ở mọi version | Config/shared policy thay đổi |

Đây là hướng điều tra, không phải kết luận tự động. Cần kiểm tra bằng traces, event timeline và nhóm so sánh.

## 12. Tách ảnh hưởng của autoscaling khỏi ảnh hưởng của release

Một quy trình hữu ích:

1. Ghi thời điểm Candidate bắt đầu nhận traffic.
2. Ghi thời điểm HPA/cluster autoscaler thay đổi desired capacity.
3. Ghi Pod start, Ready, Available và first request timestamps.
4. So sánh latency theo release và theo Pod age.
5. So sánh CPU/request, memory/request và downstream calls/request.
6. Tách cửa sổ warm-up khỏi cửa sổ steady state.
7. Kiểm tra traffic share và load per ready replica.
8. Kiểm tra có scale-in/drain trong cùng khoảng hay không.

Ví dụ:

| Thời điểm | Release | Ready replicas | RPS | p95 |
|---|---|---:|---:|---:|
| 10:00 | Stable | 4 | 400 | 180 ms |
| 10:05 | Stable + Candidate | 4 | 600 | 260 ms |
| 10:07 | Stable + Candidate | 8 | 600 | 340 ms |
| 10:10 | Stable + Candidate | 8 | 600 | 210 ms |

p95 tăng mạnh ngay sau scale-out rồi giảm. Cần kiểm tra cache warm-up, Pod age, request distribution và dependency load trước khi kết luận Candidate chậm. Nếu Candidate vẫn có p95 cao hơn Stable sau khi cùng ở steady state và cùng workload, đó là tín hiệu đáng điều tra sâu hơn.

## 13. Chuẩn hóa so sánh theo cohort và steady state

Có thể chia quan sát thành các giai đoạn:

- **Pre-rollout baseline:** trước khi Candidate nhận traffic.
- **Admission:** Candidate vừa được đưa vào traffic.
- **Warm-up:** cache/connection pool/runtime đang ổn định.
- **Steady state:** capacity và traffic mix đã ổn định.
- **Scale event:** có thay đổi replica/node trong cửa sổ.
- **Dependency incident:** dependency có dấu hiệu bất thường.
- **Post-rollout:** sau khi hoàn tất và traffic đã hội tụ.

Không trộn các giai đoạn này thành một con số duy nhất nếu câu hỏi là Candidate có regression hay không.

Ví dụ phân tích theo cohort:

| Cohort | Stable p95 | Candidate p95 | Khác biệt | Ghi chú |
|---|---:|---:|---:|---|
| Region A, route read, steady | 120 ms | 124 ms | +3,3% | Gần tương đương |
| Region A, route write, steady | 210 ms | 285 ms | +35,7% | Cần điều tra |
| Region B, mọi route, scale-out | 300 ms | 315 ms | +5,0% | Cùng cửa sổ warm-up |
| Region A, payment dependency slow | 900 ms | 920 ms | +2,2% | Có common-mode dependency latency |

Bảng này chỉ là ví dụ. Cần kiểm tra cỡ mẫu, độ biến động, confidence interval và business impact trước khi quyết định.

## 14. Phân tích thống kê và mức độ chắc chắn

Metric quan sát luôn có biến động tự nhiên. Trước khi gọi một thay đổi là regression, cần xem:

- Sample size và số request độc lập.
- Phân phối latency, không chỉ mean.
- Confidence interval hoặc khoảng bất định.
- Seasonality và traffic mix.
- Số lần kiểm tra metric/subgroup.
- Thời gian ổn định sau scale event.
- MDE hoặc mức thay đổi có ý nghĩa thực tiễn.
- Tỷ lệ missing/stale telemetry.

Không dùng một p-value đơn lẻ làm quyết định release. Nếu liên tục xem dashboard và dừng ngay khi một metric vượt ngưỡng ngẫu nhiên, false alarm sẽ tăng. Đặt guardrail và cửa sổ đánh giá trước rollout.

Với p95/p99, cần đủ mẫu và phương pháp ước lượng phù hợp. Một vài request chậm không đủ để kết luận p99 tăng bền vững. Nhưng lỗi nghiêm trọng, mất dữ liệu hoặc vi phạm security không cần chờ đủ mẫu mới hành động.

## 15. Thiết kế guardrail để quyết định tiếp tục hoặc rollback

Guardrail nên phân thành:

**Release-specific guardrails**

- Error rate theo Candidate.
- Latency Candidate so với Control trong cùng cohort.
- CPU time/request hoặc downstream calls/request.
- Business invariant theo release.
- Crash/restart và readiness failure theo version.

**System-wide guardrails**

- SLO error budget burn.
- Database saturation và connection pool.
- External provider error/latency.
- Queue oldest age và consumer lag.
- Node pressure, throttling và capacity headroom.
- Region availability và failover readiness.

Khi system-wide guardrail vi phạm do dependency hoặc traffic spike, có thể cần pause rollout dù chưa chứng minh Candidate gây ra sự cố. Mục tiêu là không mở rộng rủi ro khi hệ thống đang không ổn định. Sau đó điều tra nguyên nhân riêng.

Quy tắc quyết định:

| Tình huống | Hành động phù hợp |
|---|---|
| Candidate xấu rõ rệt, Control ổn định, điều kiện tương đương | Dừng rollout và rollback Candidate theo policy |
| Cả hai nhóm cùng xấu do dependency chung | Pause rollout, xử lý dependency và đánh giá lại |
| Spike chỉ trong warm-up ngắn, steady state đạt | Tiếp tục có kiểm soát nếu guardrail cho phép |
| Traffic mix không cân bằng hoặc telemetry stale | Không kết luận; khôi phục dữ liệu/so sánh |
| Error nghiêm trọng hoặc business invariant bị phá | Dừng/rollback ngay theo incident policy |
| Metric cải thiện nhưng sample quá nhỏ | Giữ cohort, thu thập thêm theo kế hoạch |

## 16. Observability cho autoscaling và release correlation

Nên gắn release metadata vào logs/traces và metric labels có cardinality được kiểm soát:

- service, environment, region và cluster.
- release ID hoặc version.
- rollout wave/phase.
- traffic class và route template.
- autoscaler event hoặc scale phase.
- Pod age bucket thay vì mọi Pod UID làm label.
- dependency name và operation.

Các metric quan trọng:

| Metric | Mục đích |
|---|---|
| Desired/ready/available replicas | Biết capacity đang yêu cầu và thực tế |
| HPA current/target metric | Hiểu lý do scale |
| Pod startup duration | Đo tốc độ thêm capacity |
| Time to first request | Đo admission sau khi Ready |
| CPU throttling / CPU per request | Phát hiện giới hạn CPU hoặc code path tốn CPU |
| Memory working set / OOM | Phát hiện memory pressure |
| Requests per ready replica | Chuẩn hóa tải theo capacity |
| Cache hit/miss by release | Nhận diện cold cache |
| Dependency span duration | Xác định thời gian chờ bên ngoài |
| Error/retry by release | Phân biệt lỗi Candidate và common mode |
| Queue lag by consumer/partition | Phát hiện backlog và hot partition |

Tránh gắn raw request ID, user ID, full URL có ID động hoặc mọi Pod UID vào metric labels. Các giá trị đó làm cardinality tăng nhanh. Dùng route template, bounded cohort và logs/traces để điều tra chi tiết.

## 17. Runbook nhận diện tín hiệu nhiễu trong rollout

**Bước 1 – Chụp trạng thái trước rollout**

- Ghi release, config và feature flag hiện tại.
- Lưu baseline theo route, region và traffic class.
- Ghi replica count, autoscaler target và capacity headroom.
- Ghi dependency latency/error và queue lag.

**Bước 2 – Đánh dấu sự kiện**

- Ghi thời điểm Candidate nhận traffic.
- Ghi scale-out/scale-in và Pod Ready timestamps.
- Ghi campaign, batch, scheduled job và routing change.
- Ghi incident hoặc provider status nếu có.

**Bước 3 – Phân tầng metric**

- So sánh Control/Candidate cùng route, region và cohort.
- Xem traffic mix, payload và concurrency.
- Tách warm-up khỏi steady state.
- Chuẩn hóa theo request và ready replica.
- Không gộp nhóm có workload khác biệt rõ rệt.

**Bước 4 – Truy tìm dependency**

- So sánh trace waterfall.
- Kiểm tra connect/read latency, timeout, retry và rate limit.
- So sánh dependency span giữa Stable và Candidate.
- Xác định common-mode hay release-specific.

**Bước 5 – Đánh giá chất lượng dữ liệu**

- Kiểm tra missing/stale samples.
- Kiểm tra label/schema change.
- Xác minh timestamp và clock alignment.
- Xác định sample size và độ bất định.

**Bước 6 – Quyết định**

- Tiếp tục nếu Candidate đạt guardrail trong điều kiện có thể so sánh.
- Pause nếu system-wide condition không ổn định.
- Rollback nếu có bằng chứng regression hoặc vi phạm guardrail nghiêm trọng.
- Giữ Inconclusive nếu chưa tách được các yếu tố gây nhiễu.

**Bước 7 – Lưu kết luận**

- Ghi giả thuyết, dữ liệu, khoảng thời gian và cohort.
- Ghi các nguồn nhiễu đã loại trừ hoặc chưa loại trừ.
- Ghi người quyết định và release ID.
- Lưu dashboard/trace query để tái kiểm tra.

## 18. Bài thực hành: phân biệt regression với scale event và dependency slowdown

Thực hiện trong lab hoặc staging với Stable và Candidate, traffic tổng hợp và một dependency giả lập. Không gây quá tải production hoặc dependency dùng chung.

**Bước 1 – Tạo baseline**

- Chạy Stable ở tải thấp và cao.
- Thu thập p50/p95/p99, error rate, CPU/request, cache hit ratio.
- Ghi desired/ready replicas và dependency latency.
- Chia metric theo route và region.

**Bước 2 – Triển khai Candidate**

- Đưa một cohort nhỏ vào Candidate.
- Ghi release ID, traffic share và thời điểm admission.
- Theo dõi Pod age, startup duration và first request.

**Bước 3 – Mô phỏng autoscaling**

- Tăng traffic theo một kịch bản có kiểm soát.
- Quan sát HPA scale-out và Pod startup.
- Ghi latency trong warm-up và steady state.
- So sánh requests/ready replica và CPU/request.

**Bước 4 – Mô phỏng traffic mix change**

- Tăng tỷ trọng request write hoặc payload lớn.
- So sánh metric tổng hợp với metric theo route.
- Xác định liệu thay đổi mix có giải thích spike hay không.

**Bước 5 – Mô phỏng external dependency slowdown**

- Làm dependency giả lập chậm hoặc trả lỗi có kiểm soát.
- So sánh traces của Stable và Candidate.
- Kiểm tra timeout/retry và connection pool.
- Xác định common-mode signal hay Candidate gọi dependency khác.

**Bước 6 – Ra quyết định**

- Chỉ kết luận release regression khi có so sánh đủ tương đương.
- Pause nếu dependency/system-wide guardrail vi phạm.
- Rollback Candidate nếu regression có bằng chứng.
- Ghi lại trường hợp Inconclusive nếu dữ liệu chưa đủ.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | Stable/Candidate, release ID và traffic share |
| Baseline | Cửa sổ thời gian, route, region và cohort |
| Load | RPS, concurrency, payload mix và queue rate |
| Autoscaling | Desired/ready replicas, scale events, Pod age |
| Warm-up | Startup, first request, cache hit ratio |
| Dependency | Latency, error, timeout, retry và trace spans |
| Normalization | Per request, per ready replica và traffic strata |
| Data quality | Sample size, missing/stale data và timestamp |
| Guardrails | Release-specific và system-wide |
| Kết luận | Release regression / common-mode / load-related / inconclusive |

## 19. Tiêu chí hoàn thành

Nhóm vận hành có thể nhận diện tín hiệu nhiễu khi chứng minh được:

- Baseline bao phủ chu kỳ tải và traffic class có ý nghĩa.
- Release ID, config revision và thời điểm nhận traffic được ghi lại.
- Autoscaling events, Pod startup, Ready và traffic admission được liên kết theo thời gian.
- Metric được phân tầng theo route, region, cohort và workload complexity.
- Tải được chuẩn hóa theo request, concurrency hoặc ready capacity khi phù hợp.
- Cache warm-up, scale lag, scale-in và queue backlog được kiểm tra.
- Dependency latency, error, timeout, retry và trace spans được phân tích riêng.
- Common-mode signal được phân biệt với Candidate-specific regression.
- Sample size, độ bất định, missing telemetry và traffic mix được xem xét.
- Guardrail và điều kiện dừng/rollback được xác định trước.
- Kết luận có bằng chứng và nêu rõ các yếu tố chưa loại trừ.

Một metric xấu đi sau deployment là tín hiệu cần điều tra, chưa phải bằng chứng release gây lỗi. Autoscaling thay đổi capacity, traffic mix thay đổi độ khó của request, còn dependency bên ngoài có thể kéo dài thời gian xử lý ở mọi version. Khi các yếu tố này được gắn vào cùng timeline và so sánh theo cohort tương đương, nhóm vận hành mới có thể phân biệt regression thực sự với biến động bình thường và đưa ra quyết định rollout có căn cứ.
