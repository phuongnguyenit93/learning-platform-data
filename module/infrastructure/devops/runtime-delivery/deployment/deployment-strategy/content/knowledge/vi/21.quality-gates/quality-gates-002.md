# Thiết kế ngưỡng tuyệt đối và ngưỡng so sánh với đường cơ sở

> **Chương:** Cổng kiểm soát  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Quality gate quyết định một bản phát hành có được tiếp tục, tăng traffic, promotion sang vùng tiếp theo hay phải tạm dừng. Một ngưỡng cố định (absolute threshold) trả lời câu hỏi: “Metric đã vượt giới hạn an toàn được định nghĩa hay chưa?”. Một ngưỡng so sánh với đường cơ sở (baseline-relative threshold) trả lời câu hỏi: “Bản phát hành mới có làm hệ thống xấu đi đáng kể so với trạng thái bình thường hay nhóm stable đang chạy cùng thời điểm hay không?”.

Hai cách đo này bổ sung cho nhau. Một dịch vụ có thể đang ở mức lỗi 0,8% trong khi giới hạn SLO là 1%; ngưỡng tuyệt đối chưa bị vi phạm, nhưng nếu stable chỉ lỗi 0,1% thì candidate có thể đã gây regression lớn. Ngược lại, nếu toàn bộ hệ thống vốn đang có latency cao do tải theo mùa, so sánh candidate với baseline lịch sử không cùng điều kiện có thể tạo false alarm. Gate tốt kết hợp giới hạn an toàn, so sánh công bằng, số mẫu tối thiểu, cửa sổ quan sát và cách xử lý khi dữ liệu không đủ.

Sau bài học, người học có thể:

- Phân biệt absolute threshold, baseline-relative threshold và SLO/error-budget guardrail.
- Chọn metric, đơn vị, cửa sổ và ngưỡng phù hợp với từng loại rủi ro.
- Xây baseline lịch sử và nhóm đối chứng stable trong cùng thời điểm.
- So sánh error rate, latency, throughput, saturation và business outcome đúng cách.
- Xử lý baseline bằng 0, traffic thấp, mẫu nhỏ, seasonality và telemetry thiếu.
- Kết hợp hard limit, mức tăng tương đối, mức tăng tuyệt đối và confidence.
- Thiết kế trạng thái Pass, Hold, Fail và Inconclusive cho quality gate.
- Áp dụng gate theo từng bước Canary/Rolling Update/Blue-Green và quyết định rollback.

## 1. Hai câu hỏi khác nhau của một quality gate

### 1.1. Ngưỡng tuyệt đối

Absolute threshold là giới hạn được xác định từ SLO, năng lực hệ thống, yêu cầu nghiệp vụ, bảo mật hoặc giới hạn tài nguyên. Ví dụ:

- Error rate không được vượt 1% trong cửa sổ 5 phút.
- p99 latency của API thanh toán không được vượt 800 ms.
- CPU utilization không được duy trì trên 90% quá một khoảng thời gian xác định.
- Tỷ lệ giao dịch thanh toán thành công không được thấp hơn mức sàn nghiệp vụ.
- Không chấp nhận bất kỳ lỗi integrity nghiêm trọng hoặc migration corruption nào.

Giới hạn tuyệt đối bảo vệ mức chất lượng tối thiểu. Nó có thể được áp dụng cho candidate, stable hoặc toàn service tùy mục đích. Ngưỡng phải có đơn vị, phạm vi, thời gian duy trì và hành động rõ ràng.

### 1.2. Ngưỡng so sánh với baseline

Baseline-relative threshold đo độ lệch so với một trạng thái tham chiếu. Ví dụ:

- Candidate p95 latency cao hơn stable 20%.
- Candidate error rate tăng ít nhất 0,3 điểm phần trăm so với stable.
- Cache miss rate tăng gấp đôi so với median cùng khung giờ của các ngày tương đương.
- Số lần gọi database trên mỗi request tăng 30% so với baseline.

Relative threshold phát hiện regression ngay cả khi metric vẫn nằm dưới giới hạn tuyệt đối. Nó cũng giúp phát hiện mức thay đổi bất thường trong bối cảnh tải khác nhau.

### 1.3. Bảng so sánh

| Tiêu chí | Absolute threshold | Baseline-relative threshold |
|---|---|---|
| Câu hỏi | Có vượt giới hạn an toàn không? | Có xấu đi so với trạng thái tham chiếu không? |
| Nguồn ngưỡng | SLO, policy, capacity, nghiệp vụ | Stable cohort hoặc lịch sử tương đương |
| Ưu điểm | Dễ giải thích, bảo vệ hard limit | Nhạy với regression và thay đổi tương đối |
| Hạn chế | Có thể bỏ sót regression trước khi chạm trần | Dễ sai nếu baseline không cùng điều kiện hoặc đã degraded |
| Ví dụ | Error rate ≤ 1% | Candidate error rate không cao hơn stable quá 0,2 điểm % |
| Hành động | Fail/stop khi vi phạm giới hạn nghiêm trọng | Hold/pause để điều tra, hoặc fail nếu regression đủ chắc chắn |

Không nên chọn một trong hai rồi bỏ loại còn lại. Một gate đáng tin cậy thường có hard absolute guardrail để bảo vệ người dùng và baseline-relative guardrail để nhận biết tác động của release.

## 2. Các loại ngưỡng cần phân biệt

Ngoài hai nhóm chính, trong release gate thường có một số loại giới hạn liên quan:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Hard limit | Không được vượt trong điều kiện đã định | Không có lỗi integrity; error rate dưới mức critical |
| Warning threshold | Báo hiệu cần chú ý nhưng chưa chặn ngay | CPU cao trong một cửa sổ ngắn |
| Relative regression | Candidate xấu hơn baseline/control | p95 candidate tăng 15% so với stable |
| Minimum sample | Số quan sát tối thiểu trước khi kết luận | Ít nhất 1.000 request hoặc 200 giao dịch |
| Confidence requirement | Mức chắc chắn của so sánh | Khoảng tin cậy của chênh lệch không bao gồm mức regression cho phép |
| Recovery threshold | Điều kiện để bỏ trạng thái degraded/hold | Nhiều cửa sổ liên tiếp nằm dưới ngưỡng phục hồi |
| Capacity ceiling | Giới hạn tài nguyên/throughput | Queue lag hoặc connection pool không vượt năng lực đã thử |

Warning và hard limit cần có hành động khác nhau. Nếu mọi cảnh báo đều tự động rollback, hệ thống sẽ dễ flapping; nếu hard limit chỉ gửi notification, gate không còn bảo vệ release.

## 3. Chọn metric có ý nghĩa

Không bắt đầu bằng cách đặt một con số đẹp. Trước hết, xác định điều gì có thể bị release làm xấu đi và metric nào đo được hậu quả đó.

### 3.1. Metric kỹ thuật

- **Error rate:** tỷ lệ request thất bại, timeout hoặc trả mã lỗi thuộc nhóm cần theo dõi.
- **Latency:** p50/p95/p99 theo endpoint và loại request.
- **Throughput:** request/second, transaction/second hoặc message processed/second.
- **Saturation:** CPU, memory, thread pool, connection pool, disk I/O, network và queue capacity.
- **Dependency:** latency/error của database, cache, broker và API bên ngoài.
- **Stability:** restart, crash loop, OOM, readiness flap và failed probe.
- **Async processing:** queue lag, retry, DLQ, consumer backlog và thời gian hoàn tất job.

### 3.2. Metric nghiệp vụ

Metric kỹ thuật có thể xanh trong khi nghiệp vụ sai. Cần thêm chỉ số như:

- Tỷ lệ checkout hoàn tất.
- Tỷ lệ payment được provider xác nhận.
- Tỷ lệ đơn hàng được tạo đúng một lần.
- Tỷ lệ login thành công.
- Tỷ lệ job hoàn tất trong SLA.
- Số giao dịch duplicate, sai tổng tiền hoặc vi phạm invariant.

Metric nghiệp vụ thường là guardrail nghiêm trọng hơn CPU hoặc HTTP 200. Một response 200 không chứng minh giao dịch được xử lý đúng.

### 3.3. Chuẩn hóa mẫu số

Không so sánh raw count khi lượng traffic khác nhau. Nếu candidate nhận 5% traffic và stable nhận 95%, số lỗi tuyệt đối của candidate tự nhiên có thể ít hơn dù error rate cao hơn.

Ví dụ:

| Nhóm | Request | Error | Error rate |
|---|---:|---:|---:|
| Stable | 100.000 | 100 | 0,10% |
| Candidate | 5.000 | 25 | 0,50% |

Candidate có ít lỗi tuyệt đối hơn nhưng error rate cao gấp 5 lần. Gate nên so sánh tỷ lệ hoặc metric đã chuẩn hóa theo cơ hội phát sinh.

Với metric như DB query count, dùng `queries/request` hoặc `queries/transaction` thay vì tổng query. Với throughput, cân nhắc tải được giao và số instance. Với queue lag, xem cả tốc độ publish/consume và backlog hiện có.

## 4. Thiết kế absolute threshold

### 4.1. Lấy ngưỡng từ SLO và yêu cầu nghiệp vụ

Ví dụ service có SLO availability 99,9% trong cửa sổ 30 ngày. Error budget tương ứng là 0,1% request lỗi trong định nghĩa SLI đã thống nhất. Release gate có thể dùng một guardrail ngắn hạn nghiêm hơn hoặc ít nghiêm hơn tùy mục tiêu phát hiện sớm, nhưng phải giải thích quan hệ với SLO.

Không tự động lấy SLO 30 ngày làm ngưỡng cho từng cửa sổ 1 phút. Cần xác định thời gian, lượng mẫu và tốc độ tiêu thụ error budget mà tổ chức chấp nhận trong rollout.

### 4.2. Ngưỡng theo endpoint và request class

Không nên dùng một ngưỡng latency chung cho tất cả endpoint. API đọc cache có thể có SLO khác API thanh toán hoặc export report. Chia metric theo:

- Endpoint hoặc operation.
- Request class/priority.
- Region/zone.
- Tenant tier hoặc workload class nếu hợp lệ.
- Kết quả nghiệp vụ.

Giữ số nhóm có kiểm soát để tránh cardinality quá cao và giảm số phép so sánh khó diễn giải.

### 4.3. Ngưỡng tuyệt đối có thể là nhiều điều kiện

Một hard guardrail có thể gồm:

- Error rate vượt mức trong hai cửa sổ liên tiếp.
- p99 vượt trần trong ít nhất một cửa sổ có đủ mẫu.
- Tỷ lệ payment failure vượt mức critical.
- Bất kỳ lỗi data corruption nào được xác nhận.
- Pod restart hoặc OOM vượt mức cho phép trong rollout.

Một số lỗi như data corruption, authorization bypass hoặc giao dịch sai không nên đợi hai cửa sổ. Với sự kiện critical đã xác minh, hành động có thể là dừng ngay.

### 4.4. Ví dụ hard guardrail

```yaml
absoluteGuardrails:
  - metric: http_server_error_ratio
    scope: checkout-api
    operator: "<="
    threshold: 0.01
    window: 5m
    minRequests: 1000
    severity: critical
    action: pause-rollout
  - metric: payment_integrity_violation_total
    scope: global
    operator: "=="
    threshold: 0
    window: event
    severity: critical
    action: abort-and-page
  - metric: container_oom_kills
    scope: candidate
    operator: "<="
    threshold: 0
    window: rollout-step
    severity: high
    action: pause-rollout
```

Đây là policy minh họa, không phải schema Kubernetes chuẩn. Ngưỡng 1% và số mẫu phải lấy từ SLO, traffic và risk tolerance thật. Metric đếm sự kiện như integrity violation cần xử lý theo event/incident thay vì áp dụng phép chia tỷ lệ không phù hợp.

## 5. Thiết kế baseline-relative threshold

### 5.1. Các nguồn baseline

Có ba loại tham chiếu thường dùng:

1. **Historical baseline:** dữ liệu của cùng service trong quá khứ, chọn khung giờ/ngày có đặc điểm tương tự.
2. **Concurrent stable control:** phiên bản stable nhận traffic cùng thời điểm với candidate.
3. **Expected baseline/model:** mức kỳ vọng từ workload, capacity hoặc mô hình dự báo đã được kiểm chứng.

Concurrent stable control thường hữu ích cho Canary vì chịu cùng thời tiết tải, campaign marketing, sự cố dependency và yếu tố bên ngoài. Historical baseline giúp nhận biết trạng thái chung và xu hướng, nhưng có thể lệch nếu traffic hoặc cấu hình đã thay đổi.

### 5.2. Chọn baseline công bằng

Baseline và candidate cần tương đồng về:

- Region, zone, tenant/workload mix.
- Endpoint, request class và kích thước payload.
- Thời điểm, giờ cao điểm/thấp điểm và ngày trong tuần.
- Feature flag, dependency version và cấu hình liên quan.
- Tỷ lệ cache hit, retry, traffic source và concurrency.
- Phạm vi metric và cách loại trừ request lỗi do client.

Nếu candidate chỉ nhận tenant enterprise còn stable nhận phần lớn tenant nhỏ, so sánh aggregate có thể gây kết luận sai. Cần phân tầng cohort hoặc điều chỉnh theo workload.

### 5.3. Historical baseline không phải một con số duy nhất

Thay vì lấy một ngày trước làm chuẩn, có thể dùng:

- Median của nhiều khoảng thời gian tương đương.
- p50/p95 của phân phối theo giờ.
- Khoảng dao động bình thường (normal band).
- Median Absolute Deviation (MAD) hoặc một phương pháp robust khác để giảm ảnh hưởng outlier.
- Baseline theo mùa vụ/ngày trong tuần đã được xác minh.

Tránh dùng trung bình đơn giản nếu dữ liệu có spike hoặc phân phối lệch. Với latency, percentile thường phù hợp hơn average; với tỷ lệ lỗi, dùng count và denominator để đánh giá uncertainty.

### 5.4. Baseline phải có phiên bản và thời hạn

Lưu metadata baseline:

- Metric definition và query/version.
- Phạm vi service, region, endpoint và cohort.
- Khoảng thời gian dữ liệu nguồn.
- Số mẫu và dữ liệu bị loại.
- Release/config version trong thời gian tạo baseline.
- Ngày tạo, owner và thời điểm xem xét lại.
- Trạng thái tin cậy: valid, stale, contaminated hoặc insufficient-data.

Không cập nhật baseline tự động từ chính candidate đang được đánh giá. Điều đó có thể làm regression dần trở thành trạng thái “bình thường”. Sau thay đổi kiến trúc hoặc SLO, baseline cần được tái xác nhận có chủ đích.

## 6. Cách tính mức lệch tương đối

### 6.1. Relative change

Với metric mà giá trị lớn hơn là xấu hơn, phần trăm thay đổi so với baseline:

\[
\Delta_{rel}(\%) = \frac{candidate - baseline}{baseline} \times 100
\]

Ví dụ p95 tăng từ 400 ms lên 480 ms:

\[
\Delta_{rel} = \frac{480-400}{400}\times100 = 20\%
\]

### 6.2. Absolute difference

Với tỷ lệ, chênh lệch theo điểm phần trăm thường dễ diễn giải:

\[
\Delta_{pp} = (candidate\_rate - baseline\_rate) \times 100
\]

Trong công thức, rate được lưu dưới dạng fraction (ví dụ 0,001 = 0,10%). Ví dụ error rate tăng từ 0,10% lên 0,35% là tăng 0,25 điểm phần trăm, đồng thời gấp 3,5 lần baseline. Cả hai con số đều có ý nghĩa.

### 6.3. Baseline bằng 0 hoặc gần 0

Không dùng phép chia tương đối khi baseline bằng 0; kết quả không xác định. Với baseline rất nhỏ, ratio có thể phóng đại thay đổi nhỏ.

Giải pháp:

- Dùng absolute difference hoặc giới hạn tuyệt đối.
- Đặt baseline floor để chỉ dùng ratio khi mẫu số đủ lớn.
- Dùng confidence interval cho tỷ lệ nếu số mẫu phù hợp.
- Kết hợp minimum event count và tỷ lệ theo request.
- Với lỗi critical hiếm, xử lý event cụ thể thay vì chờ ratio ổn định.

Ví dụ: stable có 0 lỗi trên 10.000 request, candidate có 2 lỗi trên 500 request. Không kết luận candidate “vô hạn lần tệ hơn”; báo candidate error rate 0,4%, số lỗi là 2 và khoảng bất định còn lớn. Áp dụng absolute guardrail và mở rộng sample/điều tra theo mức độ lỗi.

### 6.4. Không áp dụng một công thức cho mọi metric

- Latency: so sánh percentile tương ứng hoặc phân phối; không suy ra percentile của tổng từ percentile từng nhóm.
- Error rate: so sánh tỷ lệ có denominator, chênh lệch điểm phần trăm và uncertainty.
- Throughput: chuẩn hóa theo offered load hoặc capacity; throughput tăng có thể tốt nếu latency/error không xấu.
- CPU: xem utilization cùng request rate và saturation; CPU cao đôi khi là hiệu quả tốt hơn nếu hoàn thành nhiều công việc hơn.
- Queue lag: phân tích xu hướng tăng/giảm, arrival rate và service rate.
- Business success: tính trên tập giao dịch đủ điều kiện, loại bỏ cancellation hợp lệ theo định nghĩa đã thống nhất.

## 7. Kết hợp absolute và relative guardrail

### 7.1. Quy tắc tổng hợp

Một cách thiết kế thực dụng:

1. **Critical absolute breach:** dừng ngay hoặc pause theo incident policy.
2. **Relative regression có đủ mẫu:** pause candidate để xác minh; nếu regression vượt mức nghiêm trọng đã định, rollback.
3. **Warning band:** tiếp tục quan sát, không promotion cho đến khi đủ dữ liệu hoặc ổn định.
4. **Insufficient sample/telemetry:** trạng thái Inconclusive; không coi là Pass chỉ vì chưa thấy lỗi.
5. **Recovery:** cần nhiều cửa sổ đạt ngưỡng phục hồi trước khi resume.

### 7.2. Logic AND và OR

Không nên dùng một phép AND/OR duy nhất cho toàn bộ metric. Chia guardrail theo severity:

- Hard safety guardrail: bất kỳ điều kiện critical nào vi phạm có thể kích hoạt pause/abort (OR).
- Promotion gate: tất cả metric bắt buộc phải đạt (AND), hoặc phải có disposition đã phê duyệt.
- Relative regression: yêu cầu cả mức lệch đủ lớn **và** minimum sample/confidence để tránh phản ứng với nhiễu.
- Warning: một hoặc nhiều tín hiệu có thể yêu cầu hold/bake lâu hơn.

Ví dụ: pause nếu error rate vượt absolute cap **OR** có integrity violation; relative gate chỉ kích hoạt khi candidate tăng hơn 25% so với stable **AND** có ít nhất 1.000 request và đủ độ tin cậy.

### 7.3. Trạng thái kết quả

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `PASS` | Tất cả guardrail bắt buộc đạt, dữ liệu đủ | Cho phép bước rollout tiếp theo |
| `WARNING` | Có tín hiệu xấu nhưng chưa vi phạm điều kiện pause | Giữ bước hiện tại, tăng quan sát hoặc bake time |
| `HOLD` | Cần dừng promotion để chờ ổn định/điều tra | Không tăng traffic; giữ candidate ở mức hiện tại hoặc giảm theo policy |
| `FAIL` | Vi phạm hard guardrail hoặc regression nghiêm trọng đã xác nhận | Abort/rollback theo runbook |
| `INCONCLUSIVE` | Thiếu mẫu, telemetry hoặc baseline hợp lệ | Không promotion; thu thập thêm dữ liệu hoặc xử lý observability |

Không đồng nhất `HOLD` với `FAIL`. Hold giữ trạng thái an toàn trong lúc thu thập bằng chứng; Fail là kết luận release không đạt tiêu chí.

## 8. Cửa sổ thời gian và số mẫu

### 8.1. Chọn window theo tốc độ xuất hiện lỗi

Window quá ngắn dễ phản ứng với burst nhiễu; window quá dài làm phát hiện chậm và tăng blast radius. Chọn window theo:

- Tốc độ request/transaction.
- Độ trễ của metric pipeline.
- Thời gian cần để lỗi biểu hiện.
- Thời gian rollback hoặc dừng promotion.
- Độ nghiêm trọng và khả năng đảo ngược của thay đổi.

Có thể dùng nhiều cửa sổ: ngắn để phát hiện spike nghiêm trọng, dài để xác nhận xu hướng. Không chờ cửa sổ dài nếu có lỗi dữ liệu/bảo mật critical.

### 8.2. Minimum sample size

Một tỷ lệ tính trên 20 request không có độ tin cậy như tỷ lệ tính trên 20.000 request. Đặt minimum sample cho mỗi metric và cohort. Khi chưa đủ mẫu:

- Giữ traffic candidate ở mức thấp hoặc chờ thêm.
- Dùng synthetic test hoặc test traffic được kiểm soát nếu phù hợp.
- Không tự coi zero error trên vài request là bằng chứng chất lượng.
- Không tăng traffic chỉ để nhanh đủ mẫu nếu rủi ro chưa được kiểm soát.

### 8.3. Confidence interval

Với tỷ lệ thành công/thất bại, có thể dùng khoảng tin cậy nhị thức như Wilson interval thay vì chỉ nhìn point estimate. Với latency, dùng bootstrap hoặc phương pháp phù hợp với phân phối và cách lấy mẫu.

Một gate có thể yêu cầu upper confidence bound của error rate candidate không vượt hard cap, hoặc lower bound của business success không thấp hơn mức sàn. Chọn confidence level và phương pháp dựa trên rủi ro, số phép kiểm tra và năng lực thống kê của đội ngũ.

Không diễn giải “không có khác biệt có ý nghĩa thống kê” thành “hai phiên bản tương đương”. Khi mẫu nhỏ, kết quả có thể đơn giản là chưa đủ dữ liệu.

### 8.4. Nhiều metric và false alarm

Nếu kiểm tra hàng trăm metric mỗi phút, xác suất có ít nhất một metric dao động bất thường sẽ tăng. Giảm false alarm bằng cách:

- Chọn ít guardrail gắn với rủi ro thực.
- Phân tầng critical/warning/diagnostic.
- Kết hợp tín hiệu liên quan thay vì yêu cầu mọi metric đều phải xanh.
- Dùng consecutive windows hoặc hysteresis cho metric nhiễu.
- Đánh giá metric theo quan hệ nhân quả và release exposure.

Không bỏ qua một metric quan trọng chỉ vì nó làm gate khó đạt. Nếu metric không đáng tin hoặc không có owner, sửa instrumentation trước khi dùng nó làm hard gate.

## 9. Xây dựng và duy trì baseline

### 9.1. Quy trình xây baseline lịch sử

1. Xác định metric definition, đơn vị và cohort.
2. Chọn khoảng dữ liệu đại diện, bao phủ ngày thường/cuối tuần và mùa vụ cần thiết.
3. Loại bỏ incident, maintenance và release đã biết làm nhiễm baseline; ghi lại quy tắc loại.
4. Tính median/quantile hoặc normal band phù hợp.
5. Ghi sample count, độ phân tán và độ tin cậy.
6. So sánh baseline với SLO và capacity limit; baseline không được hợp thức hóa trạng thái vốn đã vi phạm SLO.
7. Review với service owner và version hóa baseline.

### 9.2. Baseline bị nhiễm

Không dùng làm baseline nếu:

- Có incident chưa giải quyết.
- Stable version đang degraded.
- Metric definition thay đổi giữa các giai đoạn.
- Traffic mix hoặc routing thay đổi mạnh.
- Có campaign marketing, batch hoặc maintenance không tương đồng.
- Telemetry mất hoặc sampling không nhất quán.

Nếu baseline bị nhiễm, dùng một nguồn tham chiếu khác đã xác minh hoặc chuyển gate sang Inconclusive/Hold. Không tự động lấy candidate làm baseline mới.

### 9.3. Concurrent stable control

Trong Canary, stable cohort chạy cùng thời điểm thường là control tốt. Để so sánh công bằng:

- Route traffic có phân tầng hoặc randomization hợp lý.
- Đảm bảo candidate và stable nhận request mix tương tự.
- So sánh cùng region/tenant class và cùng time window.
- Theo dõi spillover do cache warm-up hoặc shared dependency.
- Không để candidate dùng tài nguyên chung làm stable xấu đi rồi kết luận hai nhóm giống nhau.

Nếu candidate và stable chia sẻ database/cache, một regression có thể ảnh hưởng cả hai. Khi đó cần metric theo operation/version, control độc lập hoặc baseline bổ sung để nhận diện tác động lan tỏa.

### 9.4. Baseline theo thời gian trong ngày

Với traffic có mùa vụ, so sánh 09:00 thứ Hai với 03:00 Chủ nhật không công bằng. Có thể dùng baseline theo hour-of-week hoặc cùng khung giờ các tuần trước, nhưng phải kiểm tra xu hướng dài hạn và thay đổi sản phẩm.

Baseline theo thời gian là công cụ tham chiếu, không phải cam kết rằng tuần trước là trạng thái mong muốn. Luôn đối chiếu với SLO/capacity limit.

## 10. Áp dụng gate trong progressive delivery

### 10.1. Trước khi deploy

Pre-deployment gate có thể kiểm tra:

- Artifact provenance, signature, scan và version.
- Unit/integration/contract test.
- Schema/API compatibility.
- Migration plan, backup và rollback compatibility.
- Config/secret readiness và capacity.
- Baseline availability và telemetry freshness.

Đây là gate tĩnh hoặc preflight; không thay thế runtime health gate.

### 10.2. Trong từng bước Canary

Ở mỗi mức traffic:

1. Đợi candidate nhận đủ request/transaction mẫu.
2. Đợi metric pipeline hoàn tất ingestion và window đủ dữ liệu.
3. Đánh giá absolute guardrail.
4. So sánh candidate với stable cùng thời điểm và historical baseline phù hợp.
5. Kiểm tra business metric, dependency saturation và side effect.
6. Quyết định Pass/Warning/Hold/Fail/Inconclusive.
7. Chỉ tăng traffic khi gate Pass.

Không promotion chỉ vì hết thời gian bake nếu minimum sample chưa đạt.

### 10.3. Rolling Update

Rolling Update có thể làm stable và candidate cùng chạy trong một Deployment. Cần gắn version label vào metric và phân biệt Pod cũ/mới. Nếu không tách version, aggregate có thể che lỗi chỉ xuất hiện ở Pod mới.

Absolute gate có thể theo toàn service để bảo vệ SLO; relative gate so sánh cohort Pod mới với cohort cũ nếu traffic và workload đủ tương đồng. Theo dõi capacity vì giảm Pod cũ quá nhanh có thể làm tải trên Pod mới tăng đột ngột.

### 10.4. Blue-Green

Blue-Green có thể có control group rõ hơn nếu blue tiếp tục nhận traffic trong giai đoạn green kiểm chứng. Tuy nhiên, shared database hoặc dependency có thể tạo spillover. Gate cần phân biệt lỗi do green với lỗi chung ở dependency.

Sau cutover, giữ rollback window và tiếp tục kiểm tra absolute SLO. Không coi việc cutover thành công là kết thúc quan sát.

### 10.5. Recreate

Recreate ít có khoảng thời gian stable/candidate chạy song song nên baseline-relative comparison trực tiếp khó hơn. Dùng historical baseline, synthetic check và absolute threshold. Tăng cường pre-deployment test, backup/restore và smoke test ngay sau khi service trở lại.

### 10.6. Bảng chiến lược và baseline

| Chiến lược | Nguồn baseline phù hợp | Điểm cần chú ý |
|---|---|---|
| Recreate | Historical + SLO absolute | Không có control đồng thời; cần pre/post comparison và downtime guardrail |
| Rolling Update | Cohort Pod cũ so với mới + SLO | Metric phải gắn version; cohort có thể thay đổi theo thời gian |
| Blue-Green | Blue làm control trước cutover + historical | Shared dependency có thể ảnh hưởng cả hai màu |
| Canary | Stable concurrent control + historical | Cần minimum sample, traffic mix và kiểm soát spillover |

## 11. SLO và error-budget burn rate

### 11.1. Tính burn rate

Nếu SLO availability là (S), tỷ lệ lỗi cho phép là:

\[
E = 1 - S
\]

Burn rate là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép:

\[
BurnRate = \frac{ObservedErrorRate}{AllowedErrorRate}
\]

Ví dụ SLO 99,9% cho phép error rate 0,1%. Nếu cửa sổ quan sát có error rate 1%, burn rate là 10 lần tốc độ tiêu thụ budget bình thường.

Burn rate giúp so sánh mức tiêu thụ error budget giữa các cửa sổ, nhưng không tự cho biết nguyên nhân là release hay dependency bên ngoài. Kết hợp với candidate/stable comparison và release marker.

### 11.2. Dùng nhiều cửa sổ

Có thể kết hợp:

- Cửa sổ ngắn để phát hiện regression nghiêm trọng nhanh.
- Cửa sổ dài để tránh phản ứng với spike ngắn và đánh giá tác động kéo dài.
- Số request tối thiểu để tránh kết luận từ mẫu quá nhỏ.

Không sao chép một bộ multi-window alert của service khác mà không điều chỉnh theo traffic, SLO và độ trễ phát hiện. Payment API và batch worker có đặc điểm khác nhau.

### 11.3. Error budget không thay hard safety gate

Một sự cố integrity hoặc security có thể chỉ ảnh hưởng một giao dịch và chưa tiêu thụ nhiều availability budget. Vẫn cần dừng release ngay nếu vi phạm chính sách dữ liệu hoặc bảo mật. Error budget đo một lớp chất lượng, không bao quát mọi rủi ro.

## 12. Ví dụ tính gate cho một Canary

Giả sử `checkout-api` triển khai candidate ở 5% traffic trong 10 phút. Các số liệu dưới đây là minh họa:

| Metric | Stable | Candidate | Absolute limit | Relative policy |
|---|---:|---:|---:|---|
| Request count | 80.000 | 4.500 | Tối thiểu 1.000 candidate request | Cần đủ mẫu trước promotion |
| Error rate | 0,10% | 0,40% | ≤ 1,00% | Không tăng quá 0,20 điểm % và không vượt ratio policy |
| p95 latency | 420 ms | 510 ms | ≤ 800 ms | Không tăng quá 20% |
| Payment success | 99,7% | 99,1% | ≥ 99,0% | Không giảm quá 0,3 điểm % |
| DB queries/request | 2,0 | 2,8 | Capacity ceiling theo DB | Không tăng quá 25% |

Đánh giá:

- Error rate candidate 0,40% chưa vượt absolute limit 1,00%, nhưng tăng 0,30 điểm phần trăm so với stable và gấp 4 lần. Relative policy bị vi phạm.
- p95 tăng khoảng 21,4%, vượt ngưỡng tương đối 20% nhưng vẫn dưới absolute limit 800 ms.
- Payment success giảm 0,6 điểm phần trăm và chỉ còn cách absolute floor 0,1 điểm; cần xem confidence và số giao dịch trước khi kết luận.
- DB queries/request tăng 40%, vượt ngưỡng tương đối 25%; đây có thể là nguyên nhân làm latency tăng.

Kết quả phù hợp là `HOLD` hoặc `FAIL` theo mức độ và confidence đã định nghĩa; không promotion chỉ vì tất cả absolute limit chưa bị vượt. Điều tra query amplification, giữ traffic ở 5% hoặc giảm về stable theo policy. Nếu relative regression được xác nhận và có tác động user, rollback candidate.

## 13. Ví dụ policy kết hợp absolute và baseline

Ví dụ YAML khái niệm cho một release orchestrator:

```yaml
qualityGate:
  evaluation:
    window: 10m
    consecutiveWindows: 2
    minimumCandidateRequests: 1000
    minimumStableRequests: 10000
    insufficientDataAction: hold
  absolute:
    errorRateMax: 0.01
    p99LatencyMaxMs: 800
    paymentSuccessMin: 0.99
    integrityViolationsMax: 0
  relative:
    compareAgainst: concurrent-stable
    errorRateMaxIncreasePercentagePoints: 0.20
    errorRateMaxRatio: 2.0
    ratioBaselineFloor: 0.0005
    errorRateCombine: any
    p95LatencyMaxIncreasePercent: 20
    dbQueriesPerRequestMaxIncreasePercent: 25
    paymentSuccessMaxDecreasePercentagePoints: 0.30
  decisions:
    criticalAbsoluteBreach: fail
    relativeBreach: hold
    allRequiredGatesPass: promote
    recoveryWindows: 3
```

Đây là cấu hình minh họa, không phải schema chuẩn. `errorRateMax` và `paymentSuccessMin` là tỷ lệ dạng fraction (0,01 = 1%); `errorRateMaxIncreasePercentagePoints` và `paymentSuccessMaxDecreasePercentagePoints` là điểm phần trăm (0,20 = 0,20 điểm %, tương đương 0,002 ở dạng fraction). `errorRateCombine: any` nghĩa là vượt ngưỡng chênh lệch điểm phần trăm **hoặc** vượt ngưỡng ratio đều tạo regression; ratio chỉ được xét khi stable rate đạt `ratioBaselineFloor`, dưới floor thì dùng chênh lệch điểm phần trăm, absolute cap và confidence. Cần định nghĩa rõ cách tính confidence, metric query và phạm vi cohort. Với lỗi integrity, policy thực tế có thể dừng ngay theo event thay vì chờ hai cửa sổ.

### 13.1. Ví dụ logic đánh giá

```text
evaluate(candidate, stable, baseline, policy):
    if critical_integrity_or_security_event(candidate):
        return FAIL

    if telemetry_missing_or_stale(candidate, stable):
        return INCONCLUSIVE

    if sample_count(candidate) < policy.minimumCandidateRequests:
        return INCONCLUSIVE

    if sample_count(stable) < policy.minimumStableRequests:
        return INCONCLUSIVE

    if violates_absolute_hard_limit(candidate, policy.absolute):
        return FAIL

    if baseline_is_invalid_or_unmatched(stable, baseline):
        return HOLD

    if relative_regression_exceeds_policy(candidate, stable, policy.relative):
        return HOLD

    if all_required_metrics_pass(candidate, stable, policy):
        return PASS

    return WARNING
```

Pseudocode chỉ thể hiện thứ tự ưu tiên. Production implementation cần xử lý confidence interval, nhiều cửa sổ, metric direction, cohort matching, event deduplication và decision audit.

## 14. Các lỗi thường gặp khi thiết kế threshold

### 14.1. Chỉ dùng absolute limit

Candidate tăng error rate từ 0,05% lên 0,8%, nhưng hard cap là 1%. Gate pass dù release làm chất lượng giảm 16 lần. Bổ sung relative comparison để phát hiện regression sớm.

### 14.2. Chỉ dùng phần trăm tương đối

Baseline error rate bằng 0 hoặc gần 0 khiến ratio không xác định hoặc phóng đại. Kết hợp absolute difference, event count, confidence và hard cap.

### 14.3. Baseline đã degraded

Candidate ngang stable không có nghĩa hệ thống khỏe. Absolute SLO/capacity gate vẫn phải bảo vệ người dùng và không cho release “đạt” chỉ vì stable cũng lỗi.

### 14.4. So sánh cohort không tương đồng

Candidate nhận traffic nhẹ, stable nhận request nặng; hoặc candidate chạy ở region khác. Phân tầng theo request class/region và kiểm tra traffic mix.

### 14.5. Không đặt minimum sample

Một vài request thành công không đủ chứng minh an toàn. Đưa trạng thái Inconclusive và giữ rollout ở mức hiện tại.

### 14.6. Dùng average latency thay percentile

Average có thể che tail latency. Theo dõi p95/p99 và phân phối, đồng thời bảo đảm histogram đủ độ phân giải và sample count.

### 14.7. Không có recovery hysteresis

Gate chuyển Pass/Fail liên tục khi metric dao động quanh ngưỡng. Dùng separate recovery threshold, consecutive windows và cooldown.

### 14.8. Baseline tự học từ candidate

Nếu hệ thống cập nhật baseline trong lúc rollout, candidate có thể làm baseline xấu dần rồi tự đạt. Freeze baseline trong campaign và review thay đổi sau release.

### 14.9. Aggregate che mất cohort lỗi

Một region hoặc tenant nhỏ có thể chịu regression nghiêm trọng nhưng aggregate toàn fleet vẫn tốt. Theo dõi critical cohort/region và hard guardrail ở phạm vi phù hợp.

## 15. Vận hành gate: pause, rollback và resume

### 15.1. Pause

Pause khi:

- Relative regression vượt ngưỡng và đủ mẫu.
- Baseline hoặc telemetry không còn đáng tin.
- Metric warning kéo dài qua nhiều cửa sổ.
- Candidate làm saturation tăng nhanh nhưng chưa vượt hard limit.

Pause ngăn promotion và mở rộng blast radius trong lúc điều tra. Không nhất thiết phải dừng workload đang phục vụ.

### 15.2. Rollback

Rollback khi:

- Hard absolute guardrail bị vi phạm.
- Regression nghiêm trọng đã được xác nhận.
- Có lỗi integrity/security hoặc business invariant.
- Candidate gây tiêu thụ error budget vượt policy và không có cách giảm traffic an toàn.

Trước rollback, kiểm tra schema/data compatibility, side effect và khả năng đọc message đã phát. Gate metric không thay thế rollback plan.

### 15.3. Resume

Resume khi:

- Nguyên nhân đã được xác định hoặc có bằng chứng rủi ro đã hết.
- Baseline và telemetry hợp lệ.
- Metric đạt recovery threshold qua số cửa sổ quy định.
- Dependency/capacity/backlog đã ổn định.
- Owner hoặc release authority phê duyệt nếu policy yêu cầu.

Không resume chỉ vì một điểm metric vừa trở lại bình thường. Tăng traffic từ bước nhỏ, bake lại và tiếp tục đánh giá.

### 15.4. Audit decision

Mỗi quyết định cần lưu:

- Campaign/release ID, artifact digest và rollout step.
- Metric/query version, window, sample count và cohort.
- Absolute threshold, baseline value và relative delta.
- Confidence/uncertainty hoặc lý do không đủ mẫu.
- Decision, reason code, timestamp và người/automation quyết định.
- Action đã thực hiện: promote, hold, pause, rollback hoặc resume.

Audit giúp giải thích vì sao một release được tiếp tục hoặc bị chặn và hỗ trợ cải thiện threshold sau incident.

## 16. Bài thực hành: xây quality gate cho Canary

Thực hiện trong staging với service giả lập có stable và candidate. Không áp dụng threshold thử nghiệm lên production.

1. **Chọn SLI/SLO.** Chọn error rate, p95/p99, business success và một metric saturation; ghi rõ đơn vị, denominator và SLO.
2. **Tạo historical baseline.** Lấy dữ liệu nhiều khung giờ tương đương, loại incident/maintenance đã biết và ghi sample count.
3. **Tạo stable control.** Route phần lớn traffic vào stable và một tỷ lệ nhỏ vào candidate cùng thời điểm; phân tầng theo region/request class.
4. **Đặt absolute guardrail.** Xác định hard cap/floor từ SLO, business risk và capacity.
5. **Đặt relative guardrail.** Chọn mức tăng/giảm tối đa so với stable, kết hợp điểm phần trăm và ratio khi phù hợp.
6. **Đặt minimum sample.** Chọn số request/transaction tối thiểu và cách xử lý khi không đủ dữ liệu.
7. **Mô phỏng baseline bằng 0.** Cho stable không có lỗi và candidate có một số lỗi; xác minh gate không tính ratio vô hạn mà dùng absolute rate/count/confidence.
8. **Mô phỏng regression dưới hard cap.** Làm candidate xấu hơn stable nhưng vẫn dưới absolute limit; xác minh relative gate tạo Hold.
9. **Mô phỏng hard breach.** Vượt absolute cap hoặc tạo integrity event; xác minh gate Fail/Pause theo policy.
10. **Mô phỏng telemetry thiếu.** Làm metric stale hoặc sample dưới minimum; xác minh trạng thái Inconclusive và không promotion.
11. **Mô phỏng recovery.** Khôi phục metric và xác minh cần đủ recovery windows trước khi resume.
12. **Diễn tập rollback.** Kiểm tra app/schema/data compatibility, action audit và metric sau rollback.
13. **Báo cáo.** Ghi baseline version, threshold, sample count, decision, thời gian phát hiện và blast radius.

Bảng kết quả:

| Chỉ số | Baseline/stable | Candidate | Threshold | Decision |
|---|---:|---:|---:|---|
| Error rate | … | … | Absolute + relative | … |
| p95/p99 latency | … | … | Absolute + relative | … |
| Business success | … | … | Floor + delta | … |
| Saturation | … | … | Capacity ceiling | … |
| Request/transaction sample | … | … | Minimum sample | … |
| Baseline age/validity | … | … | Freshness policy | … |
| Confidence/uncertainty | … | … | Confidence policy | … |
| Consecutive windows | … | … | Evaluation policy | … |
| Gate state | … | … | Pass/Hold/Fail/Inconclusive | … |
| Action và audit ID | … | … | Decision record | … |

**Tiêu chí hoàn thành:** người học xây được gate có hard absolute limit và baseline-relative comparison; giải thích được cách xử lý baseline bằng 0, sample nhỏ và baseline degraded; phân biệt Hold với Fail; và chứng minh rollout chỉ promotion khi metric, cohort và telemetry đủ tin cậy.

## 17. Checklist thiết kế absolute và baseline-relative threshold

- [ ] Mỗi metric có định nghĩa, đơn vị, denominator, direction và owner.
- [ ] Hard absolute threshold xuất phát từ SLO, business risk hoặc capacity.
- [ ] Relative threshold có baseline source và cohort tương đồng.
- [ ] Baseline lịch sử bao phủ seasonality cần thiết và loại trừ incident đã biết.
- [ ] Baseline có version, sample count, freshness và trạng thái validity.
- [ ] Không cập nhật baseline từ candidate đang được đánh giá.
- [ ] Error rate được chuẩn hóa theo request/transaction; không so raw count khác traffic.
- [ ] Baseline bằng 0/gần 0 có fallback policy bằng absolute difference/count/confidence.
- [ ] Latency dùng percentile/phân phối phù hợp, không chỉ average.
- [ ] Có minimum sample và trạng thái Inconclusive.
- [ ] Có cửa sổ đánh giá, consecutive windows và recovery hysteresis.
- [ ] Critical hard breach có hành động rõ; warning không tự động đồng nghĩa rollback.
- [ ] Promotion yêu cầu tất cả gate bắt buộc đạt.
- [ ] Relative regression được đánh giá cùng confidence và traffic mix.
- [ ] Gate theo dõi business metric, dependency và saturation ngoài HTTP health.
- [ ] Có decision audit và release marker để điều tra.
- [ ] Đã diễn tập Hold, Fail, Inconclusive, Rollback và Resume.

**Nguyên tắc vận hành:** absolute threshold bảo vệ giới hạn chất lượng tối thiểu; baseline-relative threshold phát hiện mức suy giảm do release. Dùng cả hai với cohort công bằng, sample đủ lớn và trạng thái Inconclusive rõ ràng. Chỉ promotion khi hard guardrail đạt, regression nằm trong giới hạn và dữ liệu quan sát đủ tin cậy.
