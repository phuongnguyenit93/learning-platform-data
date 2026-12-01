# Phục hồi lưu lượng từng bước và theo dõi tín hiệu bất thường

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **đưa traffic trở lại 100% ngay sau khi API xanh** có thể tái kích hoạt sự cố; phân biệt khôi phục hạ tầng, khôi phục năng lực xử lý và khôi phục lưu lượng người dùng.
- Thiết kế kế hoạch **ramp traffic theo từng nấc** với phạm vi, tỷ lệ, cohort, thời gian quan sát, điều kiện tăng/giữ/dừng/rollback, người phê duyệt và đường quay lại trạng thái an toàn.
- Chọn và kết hợp **tín hiệu sớm** (saturation, queue age, retry, dependency, pool wait) với **tín hiệu kết quả** (business SLI, latency người dùng, correctness, accessibility), không để một biểu đồ xanh quyết định thay toàn bộ.
- Thiết lập baseline và phát hiện bất thường theo vùng, tenant tier, route, phiên bản, canary/stable và thời điểm; hiểu giới hạn của ngưỡng tĩnh, tỷ lệ gộp, mẫu nhỏ và dữ liệu thiếu.
- Kiểm soát các rủi ro khi tăng tải: autoscaling lag, connection pool, cache cold start, retry storm, queue backlog, session stickiness, shared dependencies, cross-region spillover và idempotency.
- Điều phối thay đổi trong **Incident Command**, ghi nhận T_apply/T_effective, theo dõi sau từng nấc, quyết định rollback dựa trên guardrails và truyền thông đúng trạng thái.
- Chuyển kết quả vào runbook, dashboard, alert, postmortem không đổ lỗi và game day để cải thiện năng lực **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao phải phục hồi lưu lượng theo từng bước?

Một dịch vụ thanh toán gặp sự cố quá tải DB. Đội đã load-shed phần lớn request, chuyển một phần traffic sang region dự phòng, giảm retry và khởi động lại worker. Sau vài phút, API trả 2xx, pods `Ready`, CPU thấp. Nếu lập tức chuyển toàn bộ traffic về, có thể xảy ra:

- DB connection pool chưa tăng kịp; hàng đợi truy vấn tăng và p99 latency vọt lên.
- Cache lạnh khiến read traffic dồn về DB nguồn.
- Worker chưa drain xong backlog cũ; traffic mới cộng thêm khiến oldest message age tăng nhanh.
- Retry từ client và gateway nhân request lên nhiều lần, tạo **retry storm**.
- Region dự phòng tiếp tục giữ session cũ trong khi region chính nhận thêm traffic mới, dẫn đến tải không cân bằng.
- Một dependency bên ngoài chưa phục hồi đủ capacity dù status page đã báo operational.

**API xanh ở tải thấp** chỉ chứng minh một phần năng lực hiện tại. Phục hồi lưu lượng là một thay đổi tải có tác động lên toàn bộ dependency graph; mỗi nấc phải chứng minh hệ thống chịu được thêm tải **mà không làm user outcome, dữ liệu hoặc an toàn suy giảm**.

Trong chương **Phục hồi dịch vụ** của **DEVOPS_INCIDENT_MANAGEMENT**, đội cần tách các mốc:

1. **Mitigation có hiệu lực:** biện pháp giảm tác động như load shedding, circuit breaker, route shift hoặc rollback đang hoạt động.
2. **Năng lực kỹ thuật ổn định ở tải hạn chế:** service nhận và xử lý được traffic trong phạm vi hiện tại.
3. **Phục hồi lưu lượng từng phần:** tăng dần lượng người dùng/operations trên đường xử lý đã kiểm tra.
4. **Phục hồi lưu lượng đầy đủ trong phạm vi:** tải đại diện được phục vụ qua các cửa sổ và gates đã thống nhất.
5. **Đóng incident/bàn giao:** IC ghi quyết định, truyền thông và chuyển phần tồn đọng cho owner.

> **Nguyên tắc:** Mỗi lần tăng traffic là một thay đổi vận hành có rủi ro. Chỉ tăng khi bằng chứng của nấc hiện tại đủ trưởng thành, headroom và guardrails còn đạt, và đường rollback vẫn sẵn sàng.

### 1.1. Phân biệt các cách giảm tải và phục hồi

| Cơ chế | Tác dụng khi incident | Điều cần kiểm tra trước khi phục hồi |
| --- | --- | --- |
| **Load shedding/admission control** | Từ chối hoặc giới hạn request để bảo vệ hệ thống | Offered load, rejected logical intents, khả năng nhận tải trở lại |
| **Rate limit** | Giới hạn tốc độ theo user/tenant/key | Quota, burst, fairness và tác động khách hàng |
| **Circuit breaker** | Ngừng gọi dependency đang lỗi | Dependency đã khỏe theo hành trình thật chưa; half-open probes an toàn |
| **Traffic shifting/failover** | Chuyển request sang region/cluster khác | Capacity, data locality, replication, routing và session behavior |
| **Rollback** | Đưa code/config về trạng thái trước | Schema/message compatibility, flag, client và worker version |
| **Feature disable/degraded mode** | Tắt một chức năng để giữ chức năng cốt lõi | Điều kiện bật lại, data integrity và nhóm người dùng bị hạn chế |
| **Queue pause/backpressure** | Hạn chế producer/consumer để bảo vệ downstream | Backlog, oldest age, drain rate, retry/DLQ và side effects |

Các cơ chế có thể phối hợp. Đừng bật lại tất cả cùng lúc chỉ vì dashboard tổng hợp xanh; cần biết cơ chế nào đã hạn chế traffic và **phần traffic nào đang thực sự được phục vụ**.

### 1.2. Ramp traffic khác với ramp deployment

- **Deployment ramp:** tăng số instance/phiên bản nhận traffic hoặc số vùng được rollout.
- **Traffic ramp:** tăng tỷ lệ logical requests/users được định tuyến tới một đường xử lý, region, pool hay feature.
- **Capacity ramp:** tăng worker/concurrency/connection hoặc tài nguyên phục vụ.
- **Feature ramp:** bật một khả năng cho cohort ngày càng rộng.

Bốn việc này có thể xảy ra cùng nhau nhưng **không tương đương**. Tăng worker concurrency có thể làm DB quá tải dù traffic không đổi; tăng traffic share có thể không làm số request tăng nếu tổng demand đang giảm. Runbook cần ghi rõ **đại lượng đang được thay đổi và nơi đo hiệu lực thực tế**.

## 2. Thiết kế kế hoạch ramp trước khi thay đổi

### 2.1. Xác định mục tiêu và phạm vi

Trước khi tăng traffic, IC và remediation lead cần trả lời:

- **Đang phục hồi đường nào?** Region, cluster, route, API version, worker pool, feature hay dependency?
- **Nhóm nào sẽ được chuyển?** Canary cohort, tenant tier, client, region hoặc tỷ lệ logical operations.
- **Traffic hiện ở đâu?** Region dự phòng, stable pool, queue, retry buffer hay đang bị load-shed?
- **Mục tiêu của nấc này là gì?** Kiểm tra capacity, freshness, user journey, dependency, hay mở rộng phục vụ?
- **Tổng tải dự kiến là bao nhiêu?** New traffic + backlog drain + retries + background jobs + synthetic.
- **Có thể dừng và quay lại trạng thái trước không?** Ai có quyền, thao tác mất bao lâu, session/job in-flight sẽ ra sao?
- **Hard safety gates là gì?** Không mất/nhân đôi payment, không lộ tenant, không ghi sai dữ liệu, không tạo retry storm.

Không dùng “tăng 10%” nếu chưa biết đó là **10% tổng traffic**, 10% traffic hiện tại, 10% tenants hay 10% instances. Tỷ lệ và denominator phải viết rõ trong change log.

### 2.2. Chọn đơn vị ramp phù hợp

| Đơn vị | Khi hữu ích | Cạm bẫy |
| --- | --- | --- |
| **Traffic percentage** | L7 routing, weighted target, canary | DNS/cache/session stickiness khiến tỷ lệ thực khác cấu hình |
| **Cohort/tenant allowlist** | Khách test/nhóm rủi ro thấp hoặc có owner | Một tenant enterprise có workload lớn hơn hàng nghìn tenant nhỏ |
| **Region/zone** | Phục hồi failover hoặc data locality | Chuyển vùng có thể tạo spillover và cross-region latency |
| **Logical operations/sec** | Admission control, worker capacity | Retries không được đếm thành logical demand |
| **Worker concurrency** | Drain queue hoặc xử lý async | Tăng concurrency có thể gây DB/provider saturation |
| **Feature exposure** | Mở lại chức năng đã tắt | Flag ON không chứng minh outcome tốt |

Có thể kết hợp nhiều đơn vị, ví dụ “5% logical checkout intents của cohort web-standard tại region A qua v5.1, giữ traffic enterprise trên stable”. Phải bảo đảm **assignment ổn định và có thể kiểm tra**.

### 2.3. Định nghĩa các nấc tăng

Một lịch ramp minh họa:

| Nấc | Traffic share mục tiêu | Mục tiêu kiểm tra |
| --- | ---: | --- |
| 0 | 0% trên đường vừa phục hồi | Baseline/health probes và test tenant |
| 1 | 1% | Xác minh route, auth, dữ liệu, guardrails |
| 2 | 5% | Kiểm tra lỗi sớm, retry, pool và tail latency |
| 3 | 10% | Xác nhận user SLI và tải nền bắt đầu ổn định |
| 4 | 25% | Đánh giá queue, dependency, cache và capacity |
| 5 | 50% | Kiểm tra hành vi dưới tải có ý nghĩa |
| 6 | 75% | Kiểm tra gần tải bình thường và spillover |
| 7 | 100% | Xác nhận full traffic trong phạm vi, giữ enhanced monitoring |

Đây **không phải tỷ lệ bắt buộc**. Một dịch vụ có thể cần 0,1% rồi 1%, hoặc bước lớn hơn nếu rủi ro thấp và cơ chế routing tin cậy. Các thao tác tiền tệ, dữ liệu quan trọng hoặc dịch vụ có dependency mong manh nên dùng bước nhỏ hơn, kiểm tra an toàn chặt hơn. Bước tăng phải theo **risk, capacity, sample size và khả năng rollback**, không theo thói quen.

### 2.4. Quy tắc tăng, giữ, dừng và rollback

| Quyết định | Khi nào | Hành động |
| --- | --- | --- |
| **ADVANCE** | Mọi gate của nấc hiện tại đạt, cohort đủ hạn, không có anomaly chưa giải thích | Tăng đúng một nấc, ghi T_apply/T_effective |
| **HOLD** | Chỉ số chưa đủ mẫu, telemetry lag, trend không rõ hoặc dependency đang dao động | Giữ tỷ lệ hiện tại, thu thêm bằng chứng, không tăng |
| **STOP/ABORT** | Guardrail vi phạm hoặc có tín hiệu nguy hiểm | Dừng tăng traffic, cô lập cohort/feature hoặc ngừng ramp |
| **ROLLBACK** | Tác động xấu có liên quan nấc mới, đường quay lại an toàn và được policy cho phép | Trả traffic về mức trước, xác minh hiệu lực và hậu quả |
| **RE-PLAN** | Root cause/assumption thay đổi, capacity hoặc dữ liệu không đáp ứng | Cập nhật kế hoạch, owner, gate và điều kiện bắt đầu lại |

**Không coi HOLD là thất bại.** Khi thiếu bằng chứng, giữ nấc hiện tại thường an toàn hơn tăng thêm. Khi có rủi ro data/security hard gate, hành động giảm tác động theo quy trình ngay, không đợi đủ cửa sổ SLI.

## 3. Xây dựng recovery gates trước mỗi nấc

### 3.1. Tín hiệu cần theo dõi

| Nhóm tín hiệu | Ví dụ | Vai trò trong quyết định |
| --- | --- | --- |
| **User/business outcome** | Logical completion, checkout on-time, refund outcome, login journey | Chứng minh người dùng làm được việc cần làm |
| **Error/availability** | 5xx, timeout, rejected requests, circuit opens | Phát hiện lỗi sớm theo route/region |
| **Latency/tail** | p50/p95/p99, end-to-end deadline | Phát hiện trải nghiệm suy giảm trước khi timeout tăng |
| **Saturation/headroom** | CPU, memory, DB pool wait, file descriptors, thread pool | Xác định còn sức chứa cho nấc tiếp theo |
| **Queue/backlog** | Ready/in-flight/DLQ, oldest age, drain rate | Phát hiện công việc cũ bị kẹt hoặc backlog tăng |
| **Retry/amplification** | Retry attempts/logical operation, timeout retries, redelivery | Nhận biết tải tự khuếch đại |
| **Dependency** | Provider errors/latency, DNS, connection, rate limit | Kiểm tra đường phụ thuộc |
| **Data correctness/freshness** | Duplicate, unknown outcomes, ledger reconciliation, CDC lag | Bảo vệ trạng thái nghiệp vụ |
| **Security/access** | Unauthorized access, false deny, tenant isolation | Hard safety gate |
| **Observability quality** | Scrape health, missing series, ingest lag, sampling/drop | Đánh giá liệu có thể tin vào kết luận |

Không phải mọi metric đều là gate cho mọi dịch vụ. Chọn **tín hiệu có mối liên hệ với cơ chế gây incident** và hành trình người dùng, cùng một số guardrails bảo vệ chung.

### 3.2. Tín hiệu dẫn dắt và tín hiệu kết quả

- **Leading/early signals:** CPU/pool wait tăng, queue oldest age bắt đầu đi lên, retries/logical operation tăng, dependency p99 xấu, memory pressure. Chúng cảnh báo trước khi user SLI giảm sâu.
- **Lagging/outcome signals:** checkout thất bại, đơn không xác nhận đúng hạn, người dùng gặp timeout, refund unknown, tỷ lệ hỗ trợ ticket tăng. Chúng cho biết tác động đã đến người dùng.
- **Safety signals:** duplicate side effect, unauthorized access, state mismatch, data loss. Một phát hiện có thể đủ để dừng nấc, dù tỷ lệ thành công trung bình còn tốt.

Một ramp an toàn không đợi user impact lớn mới dừng; cũng không rollback chỉ vì CPU tăng nhẹ nếu còn headroom, SLI ổn định và ngưỡng đã được định nghĩa theo tải. Phải hiểu **mối quan hệ giữa early signal và outcome** qua baseline, load test, incident history và policy.

### 3.3. Recovery gate minh họa

| Gate | Điều kiện ví dụ | Quyết định nếu vi phạm |
| --- | --- | --- |
| Business completion | ≥ 99,0% logical operations hoàn tất đúng hạn trong cohort đã đủ deadline | HOLD/STOP, xem nhóm lỗi |
| Error rate | Không tăng vượt guardrail so với baseline/threshold được duyệt | HOLD/STOP |
| p99 latency | Không vượt SLO/guardrail theo route trọng yếu | HOLD, xem tail và dependency |
| DB pool wait | Dưới ngưỡng an toàn, không tăng liên tục | Không tăng concurrency/traffic |
| Queue oldest age | Không vượt budget; drain rate ≥ arrival rate khi cần drain | Giữ hoặc giảm producer/worker |
| Retry amplification | Không tăng bất thường trên mỗi logical operation | Hạn retry, backoff, kiểm tra timeout |
| Capacity headroom | Đủ dự phòng cho burst, failover và background work | Không mở nấc tiếp |
| Data correctness | Không phát hiện duplicate/mismatch nguy hiểm | STOP và xử lý theo data incident policy |
| Authorization | Không có false allow; positive/negative checks đạt | STOP, kích hoạt quy trình security |
| Telemetry | Đủ coverage, freshness, mẫu và source độc lập | HOLD/UNVERIFIED |

Các ngưỡng cụ thể phải lấy từ SLO, load profile và chính sách đã phê duyệt. **Không lấy một giá trị CPU chung** (ví dụ dưới 70%) làm điều kiện đủ: CPU thấp có thể do traffic không tới service, trong khi DB hoặc provider đang nghẽn.

### 3.4. Gate theo từng nấc có thể khác nhau

Ở 1%, mục tiêu có thể là xác minh route, TLS, AuthZ, data path và không có side effect. Ở 25%, cần thêm capacity, queue và dependency. Ở 75–100%, cần chứng minh tải đại diện, autoscaling, failover headroom và không có spillover.

| Nấc | Kiểm tra bổ sung |
| --- | --- |
| 1–5% | Routing thực tế, đúng cohort, positive/negative auth, basic correctness |
| 10–25% | Tail latency, retry, DB pool, cache, queue age, downstream rate limit |
| 50–75% | Load profile, autoscaling lag, cross-region capacity, backlog drain |
| 100% | Normal offered load, burst, failover headroom, business SLIs, enhanced monitoring |

Không giảm kiểm tra data/security ở nấc nhỏ. **Một giao dịch sai hoặc lộ dữ liệu ở 1% vẫn là sự cố an toàn**, không phải lỗi có thể bỏ qua vì sample nhỏ.

## 4. Thiết lập baseline và nhận diện tín hiệu bất thường

### 4.1. Baseline phải so cùng loại workload

Một baseline có ý nghĩa thường xét:

- Cùng route/hành trình và đơn vị logical operation.
- Cùng region/tenant tier/client/version nếu các chiều này ảnh hưởng.
- Cùng khung giờ hoặc chu kỳ có tải tương tự (weekday, giờ cao điểm, batch).
- Cùng traffic mix, payload size, request complexity và dependency.
- Cùng trạng thái feature flags, cache warmness, autoscaling và data freshness.
- Cùng semantics của metric, sampling, histogram buckets và telemetry pipeline.

Không so p99 của 100 request nhẹ ở canary với p99 của 100.000 request có payload lớn ở stable rồi kết luận canary tốt hơn. Nếu không có baseline tương đương, ghi rõ **mức bất định** và ưu tiên SLO/guardrail cùng các phép kiểm độc lập.

### 4.2. Ngưỡng tĩnh có ích nhưng không đủ

Một alert như `p99 > 800 ms` dễ hiểu, nhưng có thể:

- Cảnh báo giả ở một route vốn có latency cao hợp lệ.
- Không phát hiện bất thường khi baseline bình thường chỉ 80 ms nhưng tăng lên 500 ms.
- Bỏ qua nhóm enterprise chậm nếu metric gộp còn thấp.
- Không phân biệt một burst 10 giây với xu hướng tăng kéo dài.
- Bị vô hiệu hóa khi series biến mất hoặc sample quá nhỏ.

Kết hợp **SLO thresholds**, baseline theo nhóm, xu hướng, volume, và hard safety conditions. Đừng thay ngưỡng trong lúc incident chỉ để dashboard chuyển xanh; nếu cần thay đổi phải có owner, lý do, phạm vi và audit.

### 4.3. So sánh bằng tỷ lệ và độ lệch tuyệt đối

Ví dụ baseline p99 100 ms, sau ramp là 200 ms: tăng 2×. Baseline p99 2 giây, sau ramp là 2,1 giây: tăng 5%. Tỷ lệ phần trăm có thể làm nổi bật nhóm đầu, nhưng nhóm thứ hai có thể đã vi phạm SLO tuyệt đối. Báo cả:

- Giá trị tuyệt đối và SLO.
- Độ lệch so baseline (absolute delta).
- Tỷ lệ so baseline (relative change).
- Count/volume và khoảng thời gian.
- Phân nhóm/cửa sổ có tương đương hay không.

### 4.4. Robust baseline và biến động

Khi metric biến động mạnh, median và median absolute deviation (MAD) có thể ít nhạy với outliers hơn mean/standard deviation. Ví dụ khái niệm:

```text
median = median(x1, x2, ..., xn)
MAD = median(|xi - median|)

Một giá trị bất thường có thể được gắn cờ khi:
  |x_current - median_baseline| > k × MAD

k phải được chọn/kiểm định theo dữ liệu, seasonality và false-positive cost.
Không dùng công thức này thay cho SLO hoặc hard safety gates.
```

Nếu MAD = 0 do metric ít biến động hoặc mẫu nhỏ, cần xử lý riêng; không chia cho 0 hay tự coi mọi biến động là outage. Với tỷ lệ có denominator nhỏ, cần xem count và phương pháp thống kê phù hợp thay vì chỉ dùng z-score.

### 4.5. Phát hiện bất thường cần biết dữ liệu có tồn tại

- **No data:** series không có mẫu; có thể không có traffic, target mất hoặc label thay đổi.
- **Zero:** có mẫu đo hợp lệ và giá trị thực bằng 0.
- **Stale:** giá trị cuối cũ do scrape/ingest dừng.
- **Dropped/sampled:** chỉ một phần events được ghi.
- **Delayed:** outcome chưa đủ deadline hoặc chưa ingest xong.

Không đổi `absent` thành `0 errors` mà không kiểm tra heartbeat, target health, denominator và pipeline. Khi telemetry không đáng tin, **HOLD** hoặc dùng nguồn kiểm chứng thay thế đã phê duyệt.

## 5. Kiểm soát tải khi tăng traffic

### 5.1. Capacity không phải một con số CPU

Một dịch vụ có thể nghẽn ở:

- **DB connection pool:** số connection tối đa, wait time, lock và transaction duration.
- **Thread/worker pool:** active workers, queueing, event loop lag, blocked threads.
- **Memory/GC:** heap pressure, allocation rate, pause time, cache size.
- **Network/file descriptors:** connection churn, socket exhaustion, DNS/TLS handshakes.
- **Downstream quotas:** payment provider rate limit, API quota, database IOPS.
- **Storage:** IOPS, throughput, object-store request rate, KMS limits.
- **Shared infrastructure:** service mesh, NAT gateway, secrets/identity provider, logging pipeline.

Theo dõi **nút thắt thực sự** và headroom. Tăng traffic 2× không nhất thiết tăng CPU 2×; retries, cache miss, payload và lock contention có thể làm tải tăng phi tuyến.

### 5.2. Autoscaling có độ trễ

Autoscaler có thể cần thời gian để:

1. Thu thập metric và đánh giá policy.
2. Yêu cầu scheduler cấp tài nguyên.
3. Pull image, khởi tạo container, warm-up runtime.
4. Kết nối dependency, mở pool và đăng ký readiness.
5. Đạt throughput thực tế.

Nếu tăng traffic nhanh hơn tốc độ mở rộng, service bị quá tải **trước khi** instance mới sẵn sàng. Không coi desired replicas bằng actual ready capacity. Ghi riêng `desired`, `scheduled`, `ready`, `serving` và throughput đo được.

### 5.3. Cache cold start và stampede

Khi route chuyển về region vừa phục hồi, cache có thể lạnh. Nhiều request cùng lúc miss cache, đẩy tải về DB; nếu hết TTL đồng loạt, cache stampede có thể tái diễn.

Biện pháp có thể gồm warm-up có giới hạn, request coalescing, jitter TTL, stale-while-revalidate nếu contract cho phép, rate limit cache misses và kiểm tra freshness. **Không warm toàn bộ keyspace** bằng một truy vấn lớn trên DB đang yếu.

### 5.4. Backlog và lưu lượng mới

Nếu worker drain backlog đồng thời xử lý traffic mới, capacity phải đủ cho **arrivals + backlog + retries**. Ví dụ queue có 12.000 jobs, worker hoàn tất 400/phút và arrivals mới 300/phút:

```text
Net drain = completions - new arrivals
          = 400 - 300 = 100 jobs/phút

Estimated drain time = 12.000 / 100 = 120 phút
```

Đây chỉ là ước lượng nếu throughput ổn định, job mix tương đương, không có retries/requeues và không tăng tải dependency. Queue ready giảm vì chuyển sang DLQ/in-flight không phải drain thành công; phải đối chiếu trạng thái cuối và oldest age.

### 5.5. Retry storm và khuếch đại tải

Một request logical có thể tạo nhiều attempts:

```text
Retry amplification
  = tổng dependency attempts
    / số logical operations bắt đầu

Ví dụ 1.000 logical checkouts tạo 2.800 attempts:
  amplification = 2,8 attempts/logical operation
```

Khi timeout, client/gateway/worker đều retry mà không có budget chung, một phần traffic có thể tạo nhiều request hơn chính demand ban đầu. Guardrails cần:

- Exponential backoff có jitter và giới hạn attempts.
- Retry budget theo dependency/logical operation.
- Idempotency key cho side effects.
- Deadline tổng và timeout theo từng hop.
- Circuit breaker/backpressure, phân biệt lỗi retryable và permanent.
- Không retry đồng thời ở nhiều lớp nếu không có phối hợp.

Khi tăng traffic, theo dõi **attempts/logical operation**, không chỉ request rate. Retry amplification tăng là tín hiệu dừng ramp sớm ngay cả khi error rate chưa tăng mạnh.

### 5.6. Connection draining và session affinity

Traffic shift có thể ảnh hưởng các kết nối dài, websocket, gRPC stream, sticky sessions và job in-flight. Nếu đóng instance ngay khi chuyển route:

- Người dùng đang thao tác bị ngắt.
- Retry tạo duplicate nếu operation chưa idempotent.
- Session còn giữ region cũ dù routing weight đã thay đổi.
- Request mới và cũ đi qua policy/config khác nhau.

Dùng connection draining với deadline phù hợp, theo dõi active sessions/in-flight operations, bảo đảm retry và idempotency, kiểm tra effective routing chứ không chỉ cấu hình control plane.

## 6. Tăng lưu lượng giữa các vùng một cách an toàn

### 6.1. Trước khi chuyển traffic về region chính

Xác minh:

- Writer/replica và data home có nhất quán theo policy.
- Region chính đủ compute, DB, network, cache và dependency headroom.
- DNS/L7/mesh routing propagation đã quan sát được từ các điểm vào cần thiết.
- Session stickiness, connection draining và active requests được xử lý.
- Async workers có thể xử lý message từ region dự phòng và phiên bản khác.
- Không có split-brain hoặc hai vùng cùng ghi trái contract.
- Có cách quay lại vùng dự phòng mà không làm mất committed operations.

### 6.2. Không tăng tải ở vùng nhận traffic nếu vùng gửi chưa an toàn

Một kế hoạch shift nên xác định **source region, target region, current share, desired share, actual share, capacity và data consistency**. Nếu vùng B nhận 70% traffic mới nhưng vẫn phải phục vụ session/queue cũ của chính nó, headroom có thể không đủ dù metric của A đang xấu.

Không chỉ đo “A giảm lỗi” mà phải đo cả **B không bị suy giảm vì spillover**. Đặt guardrails cho vùng nhận và vùng gửi; nếu B vi phạm, dừng shift hoặc quay lại bước trước theo policy.

### 6.3. Traffic routing thực tế có thể khác weighted config

Các yếu tố làm sai lệch tỷ lệ:

- DNS TTL và resolver cache.
- Session affinity/sticky cookie.
- Connection reuse và long-lived streams.
- Client retry và endpoint cache.
- Geo routing và private network path.
- Tenant allowlist/override và flag propagation.

So **actual requests/logical operations by target** với configured weights. Nếu control plane báo 10% nhưng 40% operations tới target, ramp không ở mức đã định. Không tăng tiếp cho đến khi hiểu và kiểm soát được sự khác biệt.

## 7. Theo dõi bất thường theo nhiều lớp và nhiều cửa sổ

### 7.1. Dashboard theo quyết định

Một dashboard phục hồi nên trả lời:

1. **User impact:** logical journeys thành công/trễ/thất bại/unknown theo cohort.
2. **Traffic exposure:** offered, admitted, rejected, actual route share.
3. **Latency:** p50/p95/p99, deadline breaches, tail by route/region.
4. **Capacity:** resource headroom, pool wait, autoscaler desired vs ready.
5. **Queue:** arrival/completion, ready/in-flight/DLQ, oldest age.
6. **Retry/dependency:** attempts per logical operation, provider rate limits, breaker state.
7. **Data/security:** duplicate/mismatch, freshness lag, false allow/deny.
8. **Telemetry confidence:** sample count, missing series, collector drops, ingest delay.
9. **Change markers:** T_apply/T_effective, release, flag, routing weight.

Không nhồi mọi metric vào một panel. Mỗi panel cần có **đơn vị, denominator, scope và hành động nếu vi phạm**; annotate các lần tăng traffic để so sánh đúng.

### 7.2. Dùng nhiều cửa sổ để tránh phản ứng với nhiễu

Một burst ngắn có thể xuất hiện ngay sau nấc tăng, nhưng một cửa sổ dài có thể làm mờ spike nguy hiểm. Có thể kết hợp:

- **Cửa sổ ngắn:** phát hiện nhanh spike/error/saturation.
- **Cửa sổ trung bình:** xác minh xu hướng và SLI sau ramp.
- **Cửa sổ đủ hạn:** chờ business operation hoàn tất deadline.
- **Cửa sổ ổn định:** bảo đảm kết quả duy trì khi traffic và backlog thay đổi.

Cửa sổ phải phù hợp với request volume, latency và chu kỳ nghiệp vụ. Một payment hoàn tất sau nhiều phút không thể đánh giá chỉ bằng cửa sổ 30 giây.

### 7.3. SLO error budget và burn rate

Nếu SLO availability là **99,9%**, error budget ratio cho cùng định nghĩa là:

```text
Allowed bad-event ratio = 1 - 0,999 = 0,001 = 0,1%

Burn rate
  = observed bad-event ratio / allowed bad-event ratio

Ví dụ observed bad-event ratio = 0,5%:
  burn rate = 0,005 / 0,001 = 5
```

Burn rate 5 nghĩa là tốc độ tiêu thụ error budget đang gấp 5 lần tốc độ cho phép theo cách định nghĩa cửa sổ đó. Đây là **tín hiệu về độ nghiêm trọng/ưu tiên**, không phải ngưỡng ramp phổ quát. Cần tính trên đúng SLI, đúng cohort và đúng thời gian; không dùng 5xx thay cho business bad events nếu journey bất đồng bộ.

### 7.4. Phân biệt anomaly với nguyên nhân

Một metric tăng sau ramp không tự chứng minh nấc mới gây ra nó. Có thể do:

- Traffic mix thay đổi.
- Batch job bắt đầu cùng lúc.
- Dependency bên ngoài suy giảm.
- Autoscaling/GC/cold cache.
- Alert noise hoặc sampling thay đổi.
- Một region khác spillover.

Ghi giả thuyết và dự đoán: “Nếu nấc 25% làm DB pool nghẽn, pool wait ở target tăng theo actual traffic share, stable có thể bị ảnh hưởng nếu dùng chung DB; giảm về 10% sẽ làm wait giảm sau thời gian nhất định.” Sau đó quan sát **trước–sau và các nhóm đối chứng**. Nếu nhiều thay đổi xảy ra đồng thời, ghi giới hạn quy kết.

### 7.5. Tín hiệu hard stop không cần chờ thống kê

Một số tín hiệu yêu cầu dừng ngay theo policy:

- Unauthorized access hoặc cross-tenant data exposure.
- Duplicate charge/refund hoặc corruption được xác nhận.
- Writer split-brain hoặc mất committed data.
- Retry loop tạo tải tăng không kiểm soát.
- Queue/DLQ tăng đột biến với side effects chưa rõ.
- Region nhận traffic vượt giới hạn an toàn hoặc mất khả năng điều khiển.
- Telemetry mất đến mức không thể giám sát một thay đổi rủi ro cao.

Không chờ “hai cửa sổ liên tiếp” khi có dấu hiệu vi phạm hard safety gate. Dừng ramp và kích hoạt quy trình chuyên trách; **đừng đợi user SLI trung bình xác nhận nguy hiểm**.

## 8. Runbook ramp: quy trình vận hành từng nấc

### Bước 1. Chốt trạng thái ban đầu và đường quay lại

Ghi routing weight hiện tại, region/cluster/feature đang nhận traffic, stable capacity, backlog, active sessions, dependencies và trạng thái dữ liệu. Xác định **fallback path** còn đủ capacity, ai có quyền đổi, thao tác mất bao lâu và điều gì xảy ra với operations đang xử lý.

### Bước 2. Xác định mục tiêu của nấc đầu

Bắt đầu với cohort/rate nhỏ có ý nghĩa và an toàn. Không chọn 1% nếu lượng mẫu quá nhỏ để phát hiện lỗi hoặc 1% vẫn đại diện một tenant cực lớn. Chọn **scope theo rủi ro và khả năng quan sát**; dùng synthetic ở test tenant cho đường ít traffic.

### Bước 3. Chốt gates và owner trước khi đổi

IC ghi business SLI, latency, saturation, queue, retry, dependency, data/security và telemetry thresholds. Ghi rõ ai quan sát từng nhóm, ai ra quyết định advance/hold/rollback, ai thực hiện thay đổi và ai ghi timeline.

### Bước 4. Áp dụng đúng một nấc, xác minh T_effective

Một lệnh thay đổi config thành công chưa có nghĩa request đã dùng config mới. Quan sát actual routing/flag evaluations, target serving share, session và propagation. Ghi `T_apply` (lệnh/đổi config), `T_effective` (traffic thực sự bị ảnh hưởng).

### Bước 5. Theo dõi early signals và safety liên tục

Trong lúc chờ business outcomes trưởng thành, quan sát pool wait, p99, retry amplification, queue age, dependency rate limits, data/security signals. Nếu hard stop xuất hiện, dừng/rollback ngay theo quyền đã định; không chờ cohort đủ deadline.

### Bước 6. Chờ đủ outcome maturity và đánh giá từng cohort

Dùng logical operations bắt đầu trong cửa sổ sau `T_effective`, đợi deadline + ingest lag. Kiểm tra numerator/denominator/unknown, vùng, tenant tier, version, role và route. Không dùng request attempts làm mẫu số nếu SLI đo logical user journeys.

### Bước 7. Quyết định ADVANCE/HOLD/STOP/ROLLBACK

- **ADVANCE:** gates đạt và có headroom; tăng đúng một nấc.
- **HOLD:** mẫu/telemetry chưa đủ hoặc metric dao động; giữ mức.
- **STOP:** có anomaly chưa giải thích hoặc guardrail vi phạm; dừng tăng.
- **ROLLBACK:** nấc mới tạo tác động xấu có căn cứ; đưa về mức an toàn và xác minh routing thực.
- **RE-PLAN:** sửa capacity, retry, cache, dependency hoặc nguyên nhân; bắt đầu lại từ nấc đã được duyệt.

### Bước 8. Kiểm tra spillover và backlog ở cả hai phía

Nếu chuyển traffic giữa vùng, kiểm tra target lẫn source. Đảm bảo backlog cũ không bị bỏ quên, worker không làm side effect trùng, traffic mới không lấn át công việc cần xử lý và các nhóm chưa đủ điều kiện không bị mở lại.

### Bước 9. Giữ enhanced monitoring sau 100%

100% traffic được route về không tự động là “incident đã đóng”. Theo dõi một khoảng đủ đại diện cho peak/batch/TTL/retry cycle theo policy; xác minh SLO, capacity headroom, queue drain và các residual. IC ghi T_recovered, phạm vi, bằng chứng và handoff.

```mermaid
flowchart TD
    A[Mitigation ổn định ở traffic hạn chế] --> B[IC chốt scope, gates, fallback]
    B --> C[Chọn nấc ramp nhỏ có ý nghĩa]
    C --> D[Apply weight/flag, ghi T_apply]
    D --> E[Xác minh actual exposure, ghi T_effective]
    E --> F[Theo dõi early signals và hard safety]
    F --> G{Hard stop hoặc anomaly nghiêm trọng?}
    G -- Có --> H[STOP/ROLLBACK về mức an toàn]
    H --> I[Xác minh hiệu lực và điều tra]
    I --> B
    G -- Không --> J[Chờ business outcomes đủ hạn]
    J --> K{Tất cả gates và cohort đạt?}
    K -- Chưa đủ bằng chứng --> L[HOLD, không tăng]
    L --> F
    K -- Không đạt --> H
    K -- Đạt --> M{Đã ở 100% phạm vi?}
    M -- Chưa --> C
    M -- Rồi --> N[Enhanced monitoring, IC xác nhận và handoff]
```

## 9. Khi nào phải rollback, và rollback có nghĩa gì?

### 9.1. Trigger cần được định nghĩa trước

| Trigger | Ví dụ dấu hiệu | Hành động ban đầu |
| --- | --- | --- |
| User outcome regression | Business SLI giảm dưới hard threshold theo cohort đủ tin | HOLD/rollback theo policy |
| Tail latency | p99 vượt SLO/guardrail hoặc tăng liên tục sau nấc | Dừng tăng, xem pool/dependency |
| Saturation | Pool wait, queue age, memory/IOPS vượt giới hạn an toàn | Giảm admission/concurrency |
| Retry amplification | Attempts/logical operation tăng vượt budget | Hạn retry, backoff, xem timeout |
| Dependency failure | Provider 429/5xx, breaker mở liên tục | Không tăng, bảo vệ dependency |
| Data correctness | Duplicate/mismatch/unknown nguy hiểm | Hard stop, data reconciliation |
| Security | False allow, cross-tenant access, bypass policy | Hard stop và quy trình security |
| Telemetry blind spot | Mất metric/audit ở nhóm vừa tăng traffic | HOLD hoặc rollback nếu không thể giám sát an toàn |

Giá trị số của từng trigger phải có trong runbook theo service. Không chờ tất cả signals cùng đỏ; một hard safety breach đủ kích hoạt hành động.

### 9.2. Rollback không chỉ là đổi routing weight

Khi trả traffic về mức trước:

- Xác minh **actual traffic** đã rời target, không chỉ control plane hiển thị.
- Kiểm tra in-flight operations, sessions, long-lived connections và queue.
- Đảm bảo stable/fallback còn headroom để nhận lại traffic.
- Theo dõi các retry phát sinh từ request bị gián đoạn.
- Kiểm tra data writes đã commit trên target có đồng bộ về nguồn canonical theo contract.
- Ghi lại feature flags, schema, worker version và config không tự rollback cùng routing.
- Giữ audit và xác minh các side effects không bị nhân đôi.

Nếu rollback về region khác nhưng region đó đã mất headroom, hành động có thể làm outage rộng hơn. Runbook phải có **fallback capacity** và điều kiện chọn đường thay thế.

### 9.3. Sau rollback cần xác định điều gì thay đổi?

Không vội ramp lại. So sánh:

- Metric nào giảm sau khi actual traffic share giảm?
- Queue/DB lag có cần thời gian hồi phục không?
- Dependency có quota/reset window?
- Retry backlog có tiếp tục bắn dù traffic đã rollback?
- Cache cần warm lại hay invalidate?
- Có data mismatch cần reconciliation?
- Nguyên nhân có được sửa, hay chỉ giảm tải để triệu chứng biến mất?

Nếu chỉ hạ traffic, service có thể xanh lại nhưng vẫn không đủ capacity cho demand bình thường. Ghi rõ trạng thái là **mitigated at reduced load**, không tuyên bố full recovery.

## 10. Case study giả định: ramp tới 25% phát hiện saturation và phải quay lại

> **Toàn bộ tên, thời gian, ngưỡng, số liệu và quyết định trong case này là giả định đào tạo.** Không coi đây là cấu hình hoặc SLO mặc định của production.

### 10.1. Bối cảnh

Một nền tảng checkout ở region A gặp quá tải DB pool. Đội bật admission control, chuyển một phần traffic sang region B và giới hạn retry. Sau xử lý, API tại A khỏe ở traffic thấp. Region B vẫn phục vụ traffic nền; đội cần khôi phục A mà không làm B quá tải hoặc tạo duplicate order.

**Hành trình được đo:** logical checkout bắt đầu tại gateway và đạt trạng thái CONFIRMED, hiển thị cho buyer trong **2 phút**, không duplicate payment. Recovery gates ví dụ:

- Business on-time SLI ≥ **99,0%** trên cohort đã đủ hạn.
- p99 checkout end-to-end ≤ **800 ms**.
- DB pool wait p95 ≤ **20 ms**, connection usage có headroom đã duyệt.
- Queue oldest age ≤ **30 giây** và drain rate không thấp hơn arrivals khi đang xử lý backlog.
- Retry amplification ≤ **1,2 attempts/logical operation**.
- Không có duplicate charge/order, sai tenant hoặc unknown payment outcome không được kiểm soát.
- Telemetry đủ coverage; cả A và B được theo dõi để phát hiện spillover.

Các con số chỉ để học. Trong production, SLO và capacity guardrails phải dựa trên service profile, tải đại diện, risk appetite và policy.

### 10.2. Trạng thái trước ramp

| Thành phần | Trạng thái lúc 09:00 giả định |
| --- | --- |
| Region A | Chỉ nhận 0% traffic mới trên đường checkout vừa sửa; health probes pass |
| Region B | Nhận 100% traffic đang hoạt động, còn capacity nhưng headroom giảm |
| DB pool A | Đã tăng pool và sửa giới hạn, cần kiểm tra khi tải tăng |
| Worker queue | Có backlog cũ, consumer vừa được phục hồi |
| Cache | Một phần cache lạnh sau failover |
| Retry | Retry budget đã giới hạn; cần theo dõi attempts/logical operation |
| Data | Payment unknown của giai đoạn trước đang được đối soát |
| Routing | Control plane có thể đổi weighted share; actual share cần đo từ requests |

Không bắt đầu ramp chỉ vì pods Ready. IC xác minh writer/worker, fallback B, data safety và khả năng quay lại 0%/mức trước.

### 10.3. Lần ramp đầu: 25% cho thấy bất thường

Mỗi hàng trong bảng dưới đây đại diện một **cohort 5 phút**. Business deadline là 2 phút và ingest lag giả định tối đa 2 phút, nên cohort chỉ đủ trưởng thành khoảng **4 phút sau khi cửa sổ kết thúc**. Early guardrails như pool wait/queue age vẫn được theo dõi liên tục và có thể buộc dừng ramp trước khi cohort trưởng thành.

| Nấc | Traffic share thực tới A | Logical operations đủ mẫu | On-time success | p99 | Pool wait p95 | Queue oldest age | Retry amplification | Quyết định |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1% | 200 | 199/200 = 99,5% | 310 ms | 4 ms | 8 s | 1,02 | ADVANCE |
| 2 | 5% | 1.000 | 997/1.000 = 99,7% | 340 ms | 5 ms | 9 s | 1,03 | ADVANCE |
| 3 | 10% | 2.000 | 1.992/2.000 = 99,6% | 390 ms | 7 ms | 12 s | 1,04 | ADVANCE |
| 4 | 25% | 5.000 | 4.910/5.000 = 98,2% | 2.800 ms | 68 ms | 70 s | 1,45 | STOP/ROLLBACK |

Ở 25%, business SLI giảm dưới 99%, p99 vượt 800 ms, pool wait vượt 20 ms, queue oldest age vượt 30 giây và retry amplification tăng. Đây là **nhiều tín hiệu cùng chỉ về saturation**, đủ cơ sở dừng nấc. Không cần đợi đến 50% để “chắc chắn hơn”.

### 10.4. Timeline lần rollback đầu

| Giờ giả định | Hành động/quan sát | Ý nghĩa |
| --- | --- | --- |
| 09:00 | IC duyệt ramp với gates và fallback | Có baseline và người quyết định |
| 09:05 | A nhận 1% actual traffic | T_effective của nấc đầu |
| 09:10 | Kết thúc cohort 1% đầu tiên | Bắt đầu chờ deadline và ingest |
| 09:14 | Cohort 1% đủ hạn; gates đạt, không có safety issue | ADVANCE |
| 09:15 | A nhận 5% actual traffic | Nấc tiếp theo |
| 09:20 | Kết thúc cohort 5% | Bắt đầu chờ deadline và ingest |
| 09:24 | Cohort 5% đủ hạn; gates đạt | ADVANCE |
| 09:25 | A nhận 10% actual traffic | Nấc tiếp theo |
| 09:30 | Kết thúc cohort 10% | Bắt đầu chờ deadline và ingest |
| 09:34 | Cohort 10% đủ hạn; gates đạt | ADVANCE |
| 09:35 | A nhận 25% actual traffic | Nấc tiếp theo |
| 09:38 | Pool wait và queue age tăng, p99 xấu | Early anomaly |
| 09:41 | IC dừng ramp, yêu cầu rollback actual share về 10% | STOP/ROLLBACK |
| 09:42 | Routing thực trở về 10%; p99 và pool wait bắt đầu giảm | Rollback có hiệu lực |
| 09:44 | Cohort 25% (09:35–09:40) đủ hạn và ingest; on-time SLI xác nhận 98,2% | Bằng chứng kết quả sau khi đã dừng |
| 09:50 | Backlog vẫn cần drain, chưa ramp lại | Mitigated at 10% |

Trong lúc chờ cohort 25% đủ hạn, đội đã thấy pool wait/queue age vượt hard guardrail nên dừng ngay; **không đợi business SLI** để phản ứng. Tỷ lệ 98,2% được ghi nhận lúc 09:44 để xác nhận tác động của cohort, không phải điều kiện IC phải chờ mới dừng.

### 10.5. Điều tra và điều chỉnh trước lần ramp thứ hai

Giả thuyết được xác nhận ở mức đủ để hành động trong case:

- Worker mới xử lý event nhanh hơn nhưng concurrency tối đa quá cao, cùng tranh DB connections với checkout API.
- Cache lạnh khiến read miss tăng, làm query tới DB nhiều hơn.
- Retry timeout ở gateway và worker chưa phối hợp budget, tạo 1,45 attempts/logical operation.
- Region B vẫn nhận traffic nền và không thể tiếp tục gánh toàn bộ workload lâu dài.

Đội thực hiện theo runbook:

1. Giữ A ở 10%, không tăng thêm.
2. Giới hạn worker concurrency theo capacity DB, dành pool budget cho interactive checkout.
3. Warm cache theo keyspace giới hạn, có rate limit; không quét toàn bộ DB.
4. Đồng bộ retry budget, backoff và idempotency; giảm retry amplification.
5. Drain backlog theo tốc độ an toàn, theo dõi oldest age và final states.
6. Kiểm tra DB pool headroom, dependency và fallback B.
7. Ghi T_apply/T_effective từng thay đổi; xác minh không tạo duplicate side effects.

### 10.6. Lần ramp thứ hai: tăng dần sau khi sửa

Mỗi hàng tiếp tục đại diện cohort 5 phút; với deadline 2 phút và ingest lag giả định 2 phút, quyết định ADVANCE được đưa ra sau khi cohort trưởng thành. Tỷ lệ traffic trong lúc chờ vẫn được giữ ổn định.

| Nấc | Traffic share thực tới A | Logical operations đủ mẫu | On-time success | p99 | Pool wait p95 | Queue oldest age | Retry amplification | Quyết định |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10% giữ | 10% | 2.000 | 1.992/2.000 = 99,6% | 390 ms | 7 ms | 12 s | 1,04 | BASELINE |
| 25% | 25% | 5.000 | 4.970/5.000 = 99,4% | 520 ms | 10 ms | 16 s | 1,05 | ADVANCE |
| 50% | 50% | 10.000 | 9.940/10.000 = 99,4% | 610 ms | 13 ms | 20 s | 1,06 | ADVANCE |
| 75% | 75% | 15.000 | 14.910/15.000 = 99,4% | 690 ms | 16 ms | 24 s | 1,07 | ADVANCE |
| 100% | 100% | 20.000 | 19.880/20.000 = 99,4% | 760 ms | 18 ms | 28 s | 1,08 | HOLD + enhanced monitoring |

Ở 100%, các tỷ lệ/giá trị giả định vẫn trong gate (p99 ≤ 800 ms, pool wait ≤ 20 ms, queue age ≤ 30 s, retry ≤ 1,2). Tuy nhiên đội **giữ mức 100%** để quan sát thêm thay vì lập tức đóng incident; cần kiểm tra tải peak, backlog cũ, region B đã giảm tải ổn định, payment unknown và data integrity.

### 10.7. Timeline lần ramp thành công

| Giờ giả định | Điều đã xảy ra | Quyết định |
| --- | --- | --- |
| 10:00 | Worker concurrency, cache warm-up, retry budget được điều chỉnh; A giữ 10% | Re-plan |
| 10:05 | Bắt đầu cohort baseline ở mức 10% | Theo dõi |
| 10:10 | Kết thúc cohort baseline; backlog age giảm, reconciliation không có mismatch mới | Chờ outcome trưởng thành |
| 10:14 | Cohort 10% đủ hạn, gates đạt | ADVANCE |
| 10:15 | 25% actual traffic | Theo dõi |
| 10:20 | Kết thúc cohort 25% | Chờ deadline và ingest |
| 10:24 | Cohort 25% đủ hạn, gates đạt | ADVANCE |
| 10:25 | 50% actual traffic | Theo dõi |
| 10:30 | Kết thúc cohort 50% | Chờ deadline và ingest |
| 10:34 | Cohort 50% đủ hạn, gates đạt | ADVANCE |
| 10:35 | 75% actual traffic | Theo dõi |
| 10:40 | Kết thúc cohort 75% | Chờ deadline và ingest |
| 10:44 | Cohort 75% đủ hạn, gates đạt | ADVANCE |
| 10:45 | 100% actual traffic | HOLD tại full traffic |
| 10:50 | Kết thúc cohort 100% đầu tiên | Chờ deadline và ingest |
| 10:54 | Cohort 100% đủ hạn; các gates đạt | Tiếp tục HOLD và enhanced monitoring |
| 11:10 | Outcome, capacity, queue, data và dependency ổn định qua cửa sổ tăng cường | Đủ cơ sở xét recovered |
| 11:15 | IC xác nhận phục hồi theo scope giả định | T_recovered |
| Sau 11:15 | Enhanced monitoring và handoff residual | Theo dõi sau phục hồi |

Các mốc “cohort trưởng thành” giả định deadline 2 phút và ingest lag được kiểm soát trong thời gian đã tính; thực tế phải dùng nguồn đo của dịch vụ. Nếu batch/peak cycle dài hơn, enhanced monitoring phải dài hơn.

### 10.8. Tính toán tổng kết và giới hạn diễn giải

Lần ramp đầu, 25% có:

```text
On-time SLI = 4.910 / 5.000 = 98,2%
p99 = 2.800 ms > 800 ms
pool wait p95 = 68 ms > 20 ms
queue oldest age = 70 s > 30 s
retry amplification = 1,45 > 1,2

=> Dừng nấc 25%, quay về mức 10% an toàn.
```

Lần ramp hai, ở 100%:

```text
On-time SLI = 19.880 / 20.000 = 99,4%
p99 = 760 ms <= 800 ms
pool wait p95 = 18 ms <= 20 ms
queue oldest age = 28 s <= 30 s
retry amplification = 1,08 <= 1,2

=> Các guardrails minh họa đạt, nhưng vẫn cần safety, backlog,
   peak/headroom và stability evidence trước khi IC xác nhận.
```

Các tỷ lệ đều tính trên **logical operations đã đủ hạn**, không phải request attempts. Nếu một trong các mẫu có UNKNOWN, phải công bố count/bounds hoặc giữ UNVERIFIED theo policy; không tự coi unknown là success.

### 10.9. Thông báo trong quá trình ramp

**09:31 — Dừng ramp tại 25%:**

> Khi tăng lưu lượng trở lại region A lên mức 25%, độ trễ và thời gian chờ kết nối cơ sở dữ liệu tăng vượt ngưỡng an toàn; đội đã dừng tăng và đưa tỷ lệ về 10%. Các hành trình hiện tại tiếp tục được phục vụ qua đường đã kiểm tra, trong khi nhóm vận hành điều chỉnh năng lực xử lý và retry trước khi thử lại.

**10:42 — Đang tăng lại có kiểm soát:**

> Sau khi giới hạn concurrency và điều chỉnh retry, lưu lượng đã được tăng dần qua các mức 25% và 50% với chỉ số người dùng và tài nguyên trong ngưỡng theo dõi. Đội tiếp tục kiểm tra backlog, phụ thuộc và tác động tại region dự phòng trước khi mở rộng tiếp.

**11:15 — Xác nhận phục hồi theo case:**

> Lưu lượng đã trở lại phạm vi phục vụ đầy đủ và các hành trình checkout đạt tiêu chí đúng hạn qua các cửa sổ quan sát đã xác minh. Các chỉ số capacity, hàng đợi, retry và dữ liệu thanh toán nằm trong giới hạn đã thống nhất; đội tiếp tục giám sát tăng cường sau phục hồi.

Thông điệp công khai không cần lộ pool size, routing weights nội bộ, dependency topology hoặc thông tin bảo mật.

## 11. Những tình huống dễ làm ramp thất bại

### 11.1. Tăng theo phần trăm nhưng traffic tuyệt đối tăng đột biến

10% traffic lúc 02:00 có thể là 100 RPS; 10% lúc peak có thể là 5.000 RPS. Tỷ lệ share không phải tải tuyệt đối. Luôn quan sát **RPS/logical operations, payload mix và offered load**.

### 11.2. Chỉ nhìn target region, bỏ quên source region

Khi chuyển 50% traffic từ A sang B, B có thể khỏe nhưng A còn active sessions hoặc queue. Kiểm tra hai vùng, các shared dependencies và dữ liệu cross-region. Không chỉ tối ưu vùng nhận traffic.

### 11.3. Tăng traffic mới khi backlog chưa được kiểm soát

Queue age có thể giảm lúc traffic thấp, nhưng tăng lại khi new arrivals cộng với old pending. Đặt drain-rate gate và owner cho DLQ/unknown; không dùng queue depth đơn độc.

### 11.4. Retry khiến số request tăng mà logical demand không tăng

Một client retry nhiều lần có thể làm RPS trông như traffic mới. Phân biệt `logical_started`, `attempts` và `finalized`. Nếu amplification tăng, nấc ramp có thể đang tự khuếch đại quá tải.

### 11.5. Canary không đại diện cho production

Canary chỉ gồm tenant nhỏ, payload nhẹ hoặc một vùng; khi tăng tới enterprise/large jobs, bottleneck xuất hiện. Chọn cohort đại diện hoặc tăng từng nhóm rủi ro với guardrails riêng; không suy từ 1% sample nhỏ thành khả năng chịu 100%.

### 11.6. Autoscaler tăng chậm hoặc không có metric đúng

CPU có thể thấp nhưng queue wait cao; autoscaler dựa CPU không mở thêm workers. Kiểm tra metric scaling, ready capacity, warm-up và downstream constraints. Tăng replicas không luôn giúp nếu DB là bottleneck.

### 11.7. Warm-up gây quá tải

Cache prewarm, index rebuild, TLS/session creation hoặc worker replay có thể tạo burst lớn. Rate-limit warm-up, chọn keyspace/tenant đại diện và theo dõi resource budget.

### 11.8. Traffic shift làm mất stickiness hoặc phá phiên

DNS/connection reuse/session cookie có thể giữ người dùng ở vùng cũ; hoặc chuyển giữa các vùng làm token/config khác nhau. Kiểm tra actual routing, in-flight requests và user journey, không chỉ control-plane weight.

### 11.9. Thay đổi nhiều thứ cùng lúc làm mất khả năng chẩn đoán

Nếu đồng thời tăng pool, worker, timeout, retry, cache và routing, kết quả tốt hơn không cho biết điều gì giúp. Khi incident cần giảm tác động nhanh, có thể phải thay nhiều thứ; hãy ghi rõ giới hạn quy kết và **không trì hoãn biện pháp an toàn** chỉ để làm thí nghiệm hoàn hảo.

### 11.10. Dashboard không đủ coverage

Metric biến mất khi traffic bằng 0, label mới không được scrape, trace sampling giảm khi tải cao. Có thể xuất hiện “0 errors” giả. Kiểm tra heartbeat, target discovery, denominator, ingest lag, dropped events và business ledger.

## 12. Runbook và quyết định trong Incident Command

### 12.1. Vai trò cần rõ

| Vai trò | Trách nhiệm trong ramp |
| --- | --- |
| **Incident Commander (IC)** | Chốt scope, risk appetite, recovery gates; duyệt ADVANCE/HOLD/STOP/ROLLBACK theo policy |
| **Remediation lead** | Thực hiện traffic/config/capacity changes, ghi T_apply/T_effective và đường rollback |
| **SRE/Observability** | Theo dõi SLI, latency, saturation, anomaly, coverage và cohort |
| **Service/DB SME** | Xác nhận capacity, pool, lock, replication, cache và headroom |
| **Queue/Integration SME** | Retry, backlog, DLQ, provider quotas, idempotency và drain rate |
| **Regional/network SME** | Routing, DNS, session affinity, cross-region spillover và failover |
| **Business/data/security SME** | Xác minh outcome, data integrity, authorization và tác động khách |
| **Communications lead** | Thông báo nấc ramp, phạm vi, trạng thái và giới hạn cho stakeholder |
| **Scribe** | Ghi timeline, metric snapshot, quyết định, giả thuyết và residual owner |

Một người có thể kiêm vai trong nhóm nhỏ, nhưng phải có **người theo dõi độc lập với người thực hiện thay đổi** khi rủi ro cao, và IC phải biết ai có quyền dừng/rollback.

### 12.2. Nhật ký từng nấc

```text
Incident / service / journey:
Region/source/target / tenant / version / feature:
Current configured share / actual observed share:
Target share / logical RPS / total offered load:
T_apply / T_effective / T_window_start / T_window_end:
Maturity deadline / ingest lag / evaluation time:
Business SLI numerator / denominator / unknown:
p95/p99 / errors / retry amplification:
CPU/memory / pool wait / queue age / dependency:
Data correctness / freshness / authorization gates:
Decision: ADVANCE / HOLD / STOP / ROLLBACK:
Decision owner / executor / evidence / rollback path:
Residual operations / next review:
```

Không chỉ lưu “tăng 25% thành công”. Ghi **actual share**, tải tuyệt đối, cohort và nguồn số liệu; nếu configured 25% nhưng actual 41%, đó là một sự kiện cần điều tra.

### 12.3. Runbook YAML minh họa

```yaml
service: checkout-platform
purpose: "TRAINING_ONLY"
ramp_scope:
  source_region: region-B
  target_region: region-A
  journey: logical_checkout_to_confirmed
  assignment: "stable cohort at operation start"
steps:
  - traffic_share: "1%"
  - traffic_share: "5%"
  - traffic_share: "10%"
  - traffic_share: "25%"
  - traffic_share: "50%"
  - traffic_share: "75%"
  - traffic_share: "100%"
gates:
  business_sli:
    min_on_time: "99.0%"
    deadline: "2 minutes"
    denominator: "mature logical operations"
  latency:
    p99_max: "service-approved SLO"
  capacity:
    pool_wait: "service-approved guardrail"
    headroom: "includes failover and background jobs"
  queue:
    oldest_age: "within approved budget"
    drain_rate: "at least arrivals when draining"
  retry:
    attempts_per_logical_operation: "within approved budget"
  safety:
    duplicate_side_effects: "none observed within audit scope"
    unauthorized_access: "none observed; negative tests pass"
  telemetry:
    coverage: "sufficient to trust every critical gate"
decision:
  advance: "all gates pass and outcomes mature"
  hold: "insufficient sample, freshness or ambiguous anomaly"
  stop: "guardrail breach or unexplained regression"
  rollback: "approved safe fallback and verified actual route"
after_full:
  monitoring: "enhanced window defined by service policy"
  residual: "backlog, unknown and DLQ have owners"
  approver: "Incident Commander under local policy"
```

Các mức ramp và ngưỡng trong YAML là **ví dụ đào tạo**. Không copy vào production nếu chưa điều chỉnh cho capacity, SLO, vùng, dependency và rủi ro nghiệp vụ. Runbook thực cần ghi người phê duyệt, quyền thay đổi, lệnh/đường thao tác, stop condition và cách xác minh actual state.

## 13. Bằng chứng và truy vấn minh họa trong quá trình ramp

Các metric/label dưới đây là **tên giả định**. Trước khi dùng, xác nhận type, units, cardinality, sample policy và semantics. Truy vấn phải giới hạn phạm vi, tránh làm DB/Prometheus/log store quá tải.

### 13.1. Actual traffic share tới target

Nếu hệ thống đếm logical starts theo route target:

```promql
sum by (target_region) (
  rate(checkout_logical_started_total[5m])
)
```

Để tính share cần một denominator cùng scope:

```promql
sum by (target_region) (
  rate(checkout_logical_started_total[5m])
)
/
ignoring(target_region) group_left
sum(
  rate(checkout_logical_started_total[5m])
)
```

Đây là minh họa cú pháp, cần xác minh label matching và series uniqueness trong Prometheus thực tế. Nếu metric đếm retries hoặc thiếu target label, share sai. Có thể dùng bảng aggregate từ routing logs/edge counters có audit để đối chiếu.

### 13.2. Retry amplification

```promql
sum by (region, dependency) (
  rate(dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (region, dependency) (
    rate(logical_operations_started_total[5m])
  ),
  1e-6
)
```

Chỉ chia được nếu numerator/denominator cùng scope và logical operations thực sự liên quan dependency đó. Một operation không gọi dependency không nên làm sai mẫu số. Trên thực tế nên có instrumentation theo journey/dependency hoặc business event.

### 13.3. p99 và queue age

```promql
histogram_quantile(
  0.99,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
max by (region, queue) (
  queue_oldest_ready_age_seconds
)
```

Histogram phải có bucket và đủ samples; p99 ở mẫu nhỏ rất nhiễu. Queue oldest ready age không bao gồm tất cả in-flight/DLQ/scheduled jobs; bổ sung business pending age và trạng thái cuối.

### 13.4. Burn rate và missing telemetry

```promql
# Giả định bad-event ratio được tính theo đúng SLI đã định nghĩa.
(
  sum(rate(checkout_bad_logical_outcomes_total[5m]))
  /
  clamp_min(sum(rate(checkout_eligible_logical_outcomes_total[5m])), 1e-6)
)
/
0.001
```

Mẫu trên dùng allowed bad-event ratio 0,001 tương ứng SLO 99,9% **chỉ để minh họa**; không áp dụng khi SLI có ngưỡng khác hoặc numerator/denominator không cùng cohort.

Kiểm tra target/series vắng mặt:

```promql
absent_over_time(
  checkout_logical_started_total{region="region-A"}[10m]
)
```

Series vắng mặt có thể do không có traffic, target mất, label đổi hoặc telemetry dừng. Phải kiểm tra ingress/target heartbeat và denominator; **no series không phải 0 errors**.

### 13.5. Phân tích trước–sau theo cohort

Truy vấn SQL giả định theo PostgreSQL, dùng parameter binding và một bảng business audit có một row/logical operation:

```sql
-- :from_utc, :to_utc, :as_of_utc, :scope are bound parameters.
SELECT
  target_region,
  tenant_tier_at_start,
  api_version_at_start,
  COUNT(*) AS eligible_logical_operations,
  COUNT(*) FILTER (
    WHERE final_outcome = 'VERIFIED_ON_TIME'
  ) AS verified_on_time,
  COUNT(*) FILTER (
    WHERE final_outcome = 'UNKNOWN'
  ) AS unknown_outcomes
FROM checkout_operation_audit
WHERE approved_scope = :scope
  AND started_at >= :from_utc
  AND started_at < :to_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes'
GROUP BY target_region, tenant_tier_at_start, api_version_at_start
ORDER BY target_region, tenant_tier_at_start, api_version_at_start;
```

Giả định `VERIFIED_ON_TIME` và `UNKNOWN` là hai nhóm không giao nhau; late/failed là known not-on-time; một row = một logical operation; cohort labels được đóng băng khi bắt đầu. Nếu audit mất dữ liệu hoặc sample chưa trưởng thành, kết quả không đủ tin để dùng làm recovery gate. Tránh full scan bảng lớn khi DB đang phục hồi.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Tăng từ 0 lên 100% vì API health xanh | Quá tải quay lại ngay khi demand thật tới | Ramp từng nấc với gates |
| Chọn tỷ lệ nấc mà không định nghĩa denominator | Config 10% nhưng actual traffic 40% | Đo actual logical share và RPS |
| Chỉ nhìn CPU | Bỏ qua pool, queue, dependency, retry | Theo dõi bottleneck graph |
| Chỉ nhìn 5xx | Bỏ qua false deny, business failure, async lag | Business SLI và hard safety gates |
| Tăng tiếp khi sample chưa đủ | Kết luận sớm từ vài request | HOLD tới khi outcomes trưởng thành |
| Đợi đủ hai cửa sổ dù có data breach | Tác động an toàn tiếp diễn | Hard stop ngay theo policy |
| Ramp canary với cohort quá nhẹ | Không đại diện enterprise/large payload | Cohort đại diện và gates riêng |
| Coi autoscaler desired replicas là capacity | Pod chưa ready/warm | Đo actual serving capacity |
| Drain queue bằng concurrency cao | DB/provider saturation | Capacity-aware drain và rate limit |
| Retry ở nhiều lớp | Retry storm | Retry budget chung, backoff và idempotency |
| Không tính backlog vào tổng load | Tải mới cộng tải cũ vượt capacity | Theo dõi arrivals + completions + age |
| Chỉ đo target region | Vùng dự phòng bị spillover | Guardrails ở source và target |
| Không theo dõi actual route | DNS/sticky session làm lệch tỷ lệ | Edge/routing audit và cohort exposure |
| Rollback routing nhưng bỏ data writes | Mất/nhân đôi operations | Reconcile in-flight và committed state |
| Dùng no data như zero error | Phục hồi giả do collector mất | Coverage/heartbeat/denominator checks |
| Đóng incident ngay tại 100% | Peak/batch/TTL chưa được kiểm chứng | Enhanced monitoring theo policy |

## 15. Postmortem và cải tiến khả năng phục hồi lưu lượng

### 15.1. Câu hỏi hồi cứu

- Tại sao lần đầu tăng tới 25% đã làm pool wait, queue age và retry amplification tăng?
- Baseline có phản ánh đúng workload và tenant tier không?
- Có tín hiệu sớm nào xuất hiện trước user SLI regression? Alert có đủ nhạy và đúng scope không?
- Tại sao autoscaling/cache/worker không sẵn sàng cho traffic mới?
- Retry budget có được phối hợp giữa client, gateway và worker không?
- Fallback region có headroom cho traffic được chuyển tới và workload nền không?
- Actual traffic share có khác weighted config vì DNS/stickiness không?
- Có logical operations in-flight hoặc unknown side effects khi rollback không?
- Những cohort ít traffic hoặc telemetry thiếu có được ghi UNVERIFIED không?
- Ai sở hữu backlog, DLQ, payment reconciliation và monitoring sau recovered?

Không quy lỗi cho người “tăng traffic quá nhanh” khi hệ thống thiếu gate, dashboard không có actual share, autoscaler không phản ánh serving capacity hoặc runbook không định nghĩa stop condition. Mục tiêu là làm **hệ thống và quy trình** giúp quyết định an toàn hơn.

### 15.2. Mẫu ghi postmortem

```text
Incident / severity / affected journey:
T0 / T_detect / T_mitigate / T_technical_up / T_recovered:
Current vs target vs actual traffic share by region:
Ramp steps, T_apply, T_effective, sample and decision:
Business SLI by cohort, numerator/denominator/unknown:
Latency, saturation, pool, queue, retry, dependency:
Autoscaling, cache warm-up, session/connection behavior:
Data correctness, freshness, authorization and side effects:
Rollback events, in-flight operations, reconciliation:
Leading anomaly signals and alert effectiveness:
Residual backlog/DLQ, owners, deadline and re-escalation:
Actions, owners, validation, runbook and game day:
```

### 15.3. Hành động cải tiến có thể kiểm định

| Phát hiện | Hành động | Cách xác minh |
| --- | --- | --- |
| Ramp vượt capacity DB | Pool wait/DB saturation gate và worker concurrency budget | Game day ramp staging qua từng mức |
| Actual share khác config | Đo effective routing/flag exposure | DNS/sticky session drill |
| Retry amplification tăng | Retry budget xuyên client/gateway/worker | Fault injection timeout có giới hạn, kiểm tra attempts/logical |
| Backlog chưa drain | Alert oldest age, drain-rate gate và owner | Replay test staging với DLQ/unknown |
| Autoscaler lag | Warm capacity và scaling policy theo queue/latency | Test cold start và burst |
| Cache lạnh gây DB stampede | Warm-up có rate limit, coalescing/jitter | Cache cold-start exercise |
| Vùng dự phòng quá tải | Headroom và spillover guardrails | Failover load test |
| Không có data safety gate | Idempotency/reconciliation/tenant checks | Timeout-after-commit và cross-tenant tests |
| Dashboard no-data giả xanh | Heartbeat/coverage/ingest alerts | Mất collector một phần |
| Đóng incident ngay 100% | Enhanced monitoring và re-escalation rules | Game day peak/batch cycle sau ramp |

### 15.4. Game day phục hồi lưu lượng

Trong sandbox/staging hoặc phạm vi được phê duyệt:

1. Tạo baseline service healthy ở tải thấp, nhưng giới hạn pool/worker để có bottleneck biết trước.
2. Ramp 1%, 5%, 10%; các nấc đầu đạt gate.
3. Tại 25%, tạo saturation giả lập có kiểm soát và tăng retry amplification.
4. Đội phải phát hiện early signals, dừng ramp và rollback trước khi business SLI suy giảm sâu.
5. Giữ backlog và một nhóm in-flight operations để luyện reconciliation.
6. Điều chỉnh worker concurrency, retry budget và cache warm-up.
7. Ramp lại theo nấc; cung cấp một cohort ít traffic và telemetry missing để luyện HOLD/UNVERIFIED.
8. Khi 100%, duy trì enhanced monitoring qua tải đại diện, kiểm tra source/target region.
9. Ghi quyết định IC, thông báo trạng thái và postmortem với action owners.

Không thực hiện fault injection hoặc tạo tải gây ảnh hưởng khách hàng production nếu chưa có ủy quyền, scope, stop condition và rollback được phê duyệt.

## 16. Checklist trực on-call khi ramp traffic

- [ ] Đã xác định journey, affected scope, region source/target, tenant/role/version và data home.
- [ ] Đã xác nhận mitigation có hiệu lực, fallback path còn capacity và rollback an toàn.
- [ ] Đã định nghĩa rõ tỷ lệ ramp và denominator; phân biệt configured với actual traffic share.
- [ ] Đã tính tổng offered load gồm new traffic, backlog, retries và background jobs.
- [ ] Đã có baseline tương đương và business SLI theo logical operations.
- [ ] Recovery gates gồm user outcome, latency/tail, saturation, queue, retry, dependency, data và security.
- [ ] Hard safety signals có stop condition ngay; không đợi cửa sổ SLI khi có data/security breach.
- [ ] Autoscaler desired/ready/serving capacity và warm-up được kiểm tra.
- [ ] DB pool, locks, cache, worker, network, provider quotas có headroom.
- [ ] Queue ready/in-flight/DLQ/oldest age và drain rate được theo dõi.
- [ ] Retry budget, backoff, idempotency và attempts/logical operation được kiểm soát.
- [ ] Session affinity, DNS TTL, connection draining và actual route propagation đã được kiểm tra.
- [ ] Mỗi nấc có owner, IC decision, T_apply/T_effective và evidence.
- [ ] Business cohorts đã đủ deadline và ingest lag trước khi dùng làm recovery proof.
- [ ] Các vùng nguồn/đích và shared dependencies không có spillover regression.
- [ ] Missing/stale telemetry được đánh dấu UNVERIFIED, không coi là zero error.
- [ ] Có đủ mẫu/đại diện cho cohort trọng yếu; nhóm ít traffic có synthetic được duyệt nếu cần.
- [ ] Sau 100% đã giữ enhanced monitoring qua tải/chu kỳ phù hợp.
- [ ] Pending/unknown/late/DLQ có đối soát hoặc owner theo policy.
- [ ] IC đã ghi phạm vi recovered, residual, điều kiện tái mở và thông điệp phù hợp.

## 17. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – API xanh ở tải thấp.** Pods Ready, 5xx gần 0 khi service chỉ nhận 1% traffic. Có thể chuyển thẳng 100% không?

**Gợi ý:** Không. Cần ramp từng nấc với gates về user SLI, latency, capacity, queue, retry, dependency và safety; 1% không chứng minh khả năng chịu peak.

**Bài 2 – Định nghĩa tỷ lệ.** Control plane báo target nhận 10%, nhưng actual edge logs cho thấy 35% logical operations tới target. Nấc hiện tại là bao nhiêu?

**Gợi ý:** Actual exposure là 35% theo đơn vị logical operations, không phải 10%. Dừng tăng, tìm DNS/stickiness/rule override hoặc denominator mismatch trước khi tiếp tục.

**Bài 3 – Chọn hành động.** Ở nấc 25%, p99 vượt gate và DB pool wait tăng gấp 5, nhưng business SLI chưa đủ deadline. ADVANCE, HOLD hay STOP?

**Gợi ý:** STOP/HOLD ngay theo guardrail; nếu policy xác định vượt ngưỡng cần rollback thì rollback. Không đợi business outcome trưởng thành để phản ứng với saturation rõ.

**Bài 4 – Retry storm.** Có 1.000 logical operations tạo 2.800 dependency attempts. Retry amplification bằng bao nhiêu?

**Gợi ý:** 2.800/1.000 = **2,8 attempts/logical operation**. Nếu budget là 1,2, phải dừng ramp, phối hợp retry/backoff và xem timeout.

**Bài 5 – Backlog drain.** Backlog 12.000 jobs, completions 400/phút, arrivals 300/phút. Thời gian drain ước tính?

**Gợi ý:** Net drain 100 jobs/phút; 12.000/100 = **120 phút**, với giả định throughput/job mix ổn định và không requeue/DLQ đáng kể.

**Bài 6 – CPU thấp nhưng queue tăng.** CPU 40%, DB pool wait 80 ms và oldest queue age 90 giây. Có nên tăng traffic không?

**Gợi ý:** Không. DB pool và queue đang cho thấy bottleneck; CPU thấp không chứng minh headroom toàn hệ thống. Giữ hoặc giảm tải, kiểm tra dependency/pool.

**Bài 7 – Burn rate.** SLO 99,9% nên allowed bad-event ratio là 0,1%. Observed bad ratio 0,5%. Burn rate?

**Gợi ý:** 0,5%/0,1% = **5×**. Đây là tốc độ tiêu thụ budget, không phải tự động một ngưỡng ramp phổ quát; phải tính trên đúng SLI/cohort.

**Bài 8 – Không có telemetry.** Sau nấc 50%, series error biến mất và dashboard hiện 0. Có thể advance không?

**Gợi ý:** Không. Kiểm tra target/heartbeat, denominator, scrape/ingest/drop và nguồn audit độc lập; nếu không tin được dữ liệu, HOLD/UNVERIFIED.

**Bài 9 – Một nhóm nhỏ lỗi.** Tỷ lệ tổng 99,5%, nhưng enterprise tại A/v5.1 chỉ 84%. Có thể xác nhận full recovery không?

**Gợi ý:** Không. Nhóm critical vẫn dưới gate; phân nhóm theo region/tier/version và xử lý riêng. Tỷ lệ gộp không che được tác động.

**Bài 10 – Queue ready = 0.** Ready queue bằng 0, DLQ tăng 300, in-flight vẫn 500. Có phải backlog đã drain?

**Gợi ý:** Không. Kiểm tra toàn bộ trạng thái job và business final outcomes; DLQ/in-flight không được bỏ qua.

**Bài 11 – Autoscaling.** Desired replicas tăng từ 10 lên 30, nhưng chỉ 12 ready và 8 serving. Có thể coi capacity đã tăng 3×?

**Gợi ý:** Không. Desired không phải serving capacity. Xác minh scheduler, startup, warm-up, dependency connections và throughput thực.

**Bài 12 – Cache warm-up.** Đội chạy warm-up toàn keyspace và DB load tăng đột biến. Nên làm gì?

**Gợi ý:** Dừng/giảm warm-up theo runbook, giới hạn keyspace/rate, request coalescing/jitter và ưu tiên key quan trọng. Không tạo thêm tải lên nguồn đang yếu.

**Bài 13 – Failover spillover.** B nhận traffic từ A nhưng p99 tại B tăng, trong khi A hết lỗi. Đã phục hồi toàn dịch vụ chưa?

**Gợi ý:** Chưa. Cần đánh giá source và target cùng shared dependencies, capacity và user outcomes của cohort gốc; chuyển lỗi từ A sang B không phải phục hồi.

**Bài 14 – Hard safety gate.** Ở nấc 1% phát hiện một duplicate charge đã xác minh. Số mẫu nhỏ, có nên tiếp tục tới 5% để xem có lặp không?

**Gợi ý:** Không. Đây là hard safety breach; dừng/rollback theo quy trình, bảo toàn bằng chứng và đối soát. Không chờ tỷ lệ thống kê.

**Bài 15 – Cohort chưa đủ hạn.** Checkout deadline 2 phút, cửa sổ kết thúc 10:00, ingest lag tối đa đã đo là 1 phút. Khi nào chốt cohort đầy đủ?

**Gợi ý:** Ít nhất 10:03 theo giả định, vì phải đợi operation cuối đủ 2 phút và ingest thêm 1 phút. Nếu nguồn chưa xác minh lag, chờ đến khi coverage đủ.

**Bài 16 – Rollback routing.** Đã đưa traffic share về 10%, nhưng session stickiness khiến 30% operations vẫn tới target. Có thể ghi rollback hoàn tất không?

**Gợi ý:** Chưa. Phải xác minh actual route và xử lý sessions/in-flight theo policy. Control-plane config không bằng effective traffic.

**Bài 17 – Một nấc có nhiều thay đổi.** Cùng lúc tăng pool, worker, retry timeout và routing; SLI cải thiện. Có thể kết luận thay đổi nào là nguyên nhân?

**Gợi ý:** Không tách được đóng góp riêng. Ghi rõ các thay đổi và giới hạn quy kết; không trì hoãn giảm thiểu an toàn chỉ để thử từng biến, nhưng cải tiến instrumentation cho lần sau.

**Bài 18 – 100% traffic.** Các gates đạt khi lên 100%, nhưng chưa trải qua peak/batch cycle và backlog cũ chưa có owner. Có thể đóng incident không?

**Gợi ý:** Không. Giữ enhanced monitoring, xác minh tải đại diện, residual/backlog và handoff. Full traffic share không tự đồng nghĩa incident đã đóng.

**Bài 19 – Viết thông báo.** Hãy diễn đạt khi đội đã dừng ramp ở 25% do pool wait tăng và đưa về 10%.

**Gợi ý:** “Khi tăng lưu lượng về region A lên 25%, thời gian chờ kết nối cơ sở dữ liệu vượt ngưỡng; đội đã dừng tăng và đưa traffic về 10%. Các hành trình hiện tiếp tục qua đường đã kiểm tra, trong khi đội điều chỉnh concurrency, retry và backlog trước khi thử lại.”

**Bài 20 – Quyết định ADVANCE/HOLD.** Business SLI đạt 99,5% nhưng telemetry queue stale 8 phút, không có source thay thế. Có nên advance?

**Gợi ý:** Không. Một gate quan trọng không thể quan sát đáng tin. HOLD/UNVERIFIED, khôi phục telemetry hoặc dùng nguồn thay thế đã được phê duyệt; không coi dữ liệu cũ là giá trị hiện tại.

---

**Ghi nhớ:** **Phục hồi lưu lượng từng bước và theo dõi tín hiệu bất thường** là quy trình tăng tải có kiểm soát, không phải thao tác bật lại một route. Mỗi nấc cần có **scope và actual traffic share rõ ràng**, business SLI theo logical operations, tín hiệu sớm về capacity/queue/retry/dependency, hard gates về dữ liệu và bảo mật, cửa sổ outcome đã trưởng thành, cùng đường HOLD/STOP/ROLLBACK có người chịu trách nhiệm. Khi đạt 100%, tiếp tục enhanced monitoring và xử lý phần tồn theo policy. Incident Commander chỉ xác nhận phục hồi trong phạm vi đã được chứng minh; các bất thường, quyết định và bài học được ghi lại để cải tiến runbook, alert, diễn tập và postmortem không đổ lỗi.

