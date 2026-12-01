# Chọn đường cơ sở theo lịch sử phù hợp

Ngưỡng cố định phù hợp với những giới hạn có ý nghĩa ổn định, chẳng hạn error ratio vượt SLO hoặc filesystem chỉ còn vài GiB. Nhưng nhiều tín hiệu vận hành thay đổi theo giờ, ngày trong tuần, mùa vụ và hành vi người dùng. Request rate của một dịch vụ bán lẻ có thể tăng mạnh vào buổi tối; số job của hệ thống báo cáo có thể tăng vào đầu ngày; latency của một API có thể khác nhau giữa giờ cao điểm và ban đêm. Nếu dùng một ngưỡng duy nhất cho mọi thời điểm, hệ thống có thể báo động liên tục trong giờ cao điểm bình thường hoặc bỏ lỡ một mức suy giảm bất thường trong giờ thấp điểm.

Adaptive threshold so sánh tín hiệu hiện tại với một đường cơ sở (baseline) được xây từ những giai đoạn lịch sử có thể so sánh. Chất lượng của ngưỡng thích nghi phụ thuộc trước hết vào việc chọn đúng lịch sử: cùng loại ngày, cùng khung giờ, cùng region, cùng workload và cùng chế độ vận hành. Nếu lấy dữ liệu không tương đồng, baseline sẽ gây cảnh báo giả hoặc hợp thức hóa một sự suy giảm kéo dài.

Sau bài học này, bạn có thể:

- Phân biệt ngưỡng SLO cố định với ngưỡng anomaly dựa trên baseline.
- Chọn lịch sử theo chu kỳ giờ, ngày trong tuần, mùa vụ và lịch nghiệp vụ.
- Xác định dữ liệu nào nên đưa vào hoặc loại khỏi baseline.
- Chọn metric và phạm vi labels phù hợp để so sánh công bằng.
- Dùng median, percentile, độ phân tán và biên an toàn để tạo ngưỡng.
- Viết PromQL so sánh tín hiệu hiện tại với các khung giờ tương ứng trong quá khứ.
- Xử lý cold start, dữ liệu thiếu, thay đổi tải và baseline drift.
- Backtest ngưỡng trên lịch sử và đánh giá false positive/false negative.

## 1. Baseline dùng để trả lời câu hỏi nào?

Baseline mô tả hành vi thường thấy của một metric trong một bối cảnh cụ thể. Nó không phải một con số “bình thường” đúng cho mọi thời điểm.

Ví dụ request rate của checkout:

| Thời điểm | Request rate thường thấy | Request rate hiện tại |
|---|---:|---:|
| 03:00 ngày thường | 40 req/s | 18 req/s |
| 12:00 ngày thường | 220 req/s | 190 req/s |
| 20:00 ngày thường | 650 req/s | 620 req/s |
| 20:00 ngày khuyến mãi | 1.800 req/s | 1.250 req/s |

Nếu dùng ngưỡng cố định 100 req/s để phát hiện traffic thấp, hệ thống sẽ báo sai lúc 03:00 dù mức 18 req/s có thể bình thường. Nếu dùng ngưỡng 500 req/s, hệ thống có thể bỏ qua một sự suy giảm nghiêm trọng trong giờ thấp điểm. Baseline theo thời điểm giúp so sánh tín hiệu hiện tại với điều kiện tương đồng.

### Baseline không thay thế SLO

SLO mô tả mức dịch vụ tối thiểu hoặc mục tiêu mà người dùng cần nhận được. Baseline mô tả hành vi lịch sử. Hai khái niệm trả lời hai câu hỏi khác nhau:

- **SLO/fixed threshold:** dịch vụ có vi phạm giới hạn chất lượng đã cam kết không?
- **Adaptive baseline:** hành vi hiện tại có khác thường so với lịch sử phù hợp không?

Ví dụ latency p95 có thể tăng gấp đôi so với baseline nhưng vẫn nằm trong SLO; đây là anomaly đáng điều tra nhưng chưa chắc cần page. Ngược lại, latency có thể luôn ở mức 900 ms và không khác baseline, nhưng vẫn vi phạm SLO 500 ms. Không để baseline học theo một trạng thái vốn đã không đạt SLO.

Thiết kế tốt thường dùng baseline để phát hiện thay đổi bất thường, còn SLO, error budget và giới hạn an toàn vẫn là guardrail cố định.

## 2. Chọn lịch sử có thể so sánh

Trước khi tính trung bình hoặc percentile, hãy xác định metric phụ thuộc vào yếu tố thời gian nào.

### Chu kỳ trong ngày

Nhiều workload có nhịp điệu theo giờ:

- Traffic tăng vào giờ làm việc hoặc giờ mua sắm.
- Batch job chạy vào ban đêm.
- Backup và compaction diễn ra theo lịch.
- Tác vụ báo cáo tập trung vào đầu hoặc cuối ngày.

Với chu kỳ này, so sánh cùng khung giờ của những ngày tương đồng thường hữu ích hơn so sánh với trung bình của cả ngày.

### Chu kỳ trong tuần

Thứ Hai có thể khác Chủ Nhật; ngày làm việc có thể khác cuối tuần. Nếu workload có nhịp tuần, baseline nên so sánh cùng thứ trong tuần và cùng khung giờ.

Ví dụ:

| Thời điểm hiện tại | Lịch sử nên xem |
|---|---|
| Thứ Ba, 10:00 | Các ngày thứ Ba gần đây, cùng khung 09:55–10:05. |
| Thứ Bảy, 20:00 | Các ngày thứ Bảy, không trộn với tối thứ Hai. |
| Đầu tháng | Các ngày đầu tháng có cùng chu kỳ billing hoặc payroll. |
| Ngày nghỉ lễ | Các ngày nghỉ tương đồng hoặc lịch riêng đã được phê duyệt. |

### Mùa vụ và sự kiện nghiệp vụ

Một số dịch vụ có chu kỳ dài hơn một tuần:

- Ngày trả lương hoặc ngày thanh toán định kỳ.
- Mùa bán hàng, lễ hội hoặc chiến dịch marketing.
- Ngày chốt sổ, cuối quý hoặc cuối năm.
- Chu kỳ gia hạn subscription.
- Lịch ingest dữ liệu hoặc báo cáo theo tháng.

Không so sánh ngày khuyến mãi với ngày thường nếu mục tiêu là phát hiện anomaly trong traffic. Có thể cần baseline riêng cho loại sự kiện hoặc dùng lịch event làm feature đầu vào.

### Region và múi giờ

Traffic của region có thể theo múi giờ địa phương. 20:00 tại region A không tương đương 20:00 UTC nếu người dùng chủ yếu hoạt động theo giờ địa phương. Xác định timezone của workload và dùng cùng quy tắc khi tạo baseline.

Với hệ thống đa vùng, không gộp tất cả region nếu traffic pattern khác nhau. Một region có thể có ngày làm việc, ngày nghỉ hoặc mùa vụ khác region khác.

## 3. Chọn observation window và số chu kỳ lịch sử

Observation window là khoảng dữ liệu được dùng để tính baseline hoặc xu hướng. Không có một độ dài đúng cho mọi metric.

| Đặc điểm tín hiệu | Lịch sử khởi đầu để thử | Lưu ý |
|---|---|---|
| Traffic thay đổi theo giờ | 2–4 tuần, cùng khung giờ | Giữ riêng ngày làm việc và cuối tuần nếu khác nhau. |
| Batch job theo ngày | 2–4 tuần hoặc vài chu kỳ job | So sánh cùng giai đoạn của job. |
| Workload theo tuần | 4–8 tuần | Kiểm tra drift và thay đổi sản phẩm. |
| Billing hoặc payroll theo tháng | Nhiều chu kỳ tháng tương đồng | Cần dữ liệu đủ dài và lịch nghiệp vụ. |
| Hạ tầng mới hoặc ít traffic | Dùng baseline ngắn có kiểm soát kết hợp threshold cố định | Không ép mô hình khi thiếu dữ liệu. |
| Metric ít mùa vụ | Cửa sổ dài hơn có thể ổn định hơn | Loại giai đoạn incident và thay đổi chế độ. |

Các khoảng này chỉ là điểm khởi đầu. Chọn độ dài dựa trên số chu kỳ cần quan sát, độ ổn định của workload và tốc độ thay đổi của hệ thống.

### Quá ít lịch sử

Nếu chỉ có một hoặc hai mẫu lịch sử, baseline dễ bị chi phối bởi một ngày bất thường. Chưa đủ dữ liệu để ước lượng biến thiên đáng tin cậy.

### Quá nhiều lịch sử

Nếu lấy dữ liệu nhiều tháng cho một dịch vụ vừa thay đổi kiến trúc hoặc tăng trưởng nhanh, baseline có thể không còn đại diện cho hiện tại. Dữ liệu cũ làm chậm khả năng thích nghi và kéo ngưỡng về một chế độ không còn tồn tại.

### Chọn theo chu kỳ, không chỉ theo số ngày

Một baseline tốt cần chứa đủ lần lặp của chu kỳ quan trọng. Nếu workload có chu kỳ tuần, 3 ngày dữ liệu không thể đại diện cho cả tuần. Nếu batch job chạy theo tháng, 4 tuần có thể vẫn chưa chứa hai chu kỳ tương đương.

## 4. Chọn metric phù hợp với mục tiêu cảnh báo

Baseline chỉ hữu ích khi metric phản ánh đúng hành vi cần phát hiện.

| Mục tiêu | Metric có thể dùng | Câu hỏi cần kiểm tra |
|---|---|---|
| Traffic thấp bất thường | Request rate, transaction count | Có traffic đủ lớn để so sánh không? |
| Traffic tăng đột biến | Request rate, queue ingress | Tăng do campaign hợp lệ hay lỗi retry? |
| Latency bất thường | p95/p99 từ histogram | Histogram có bucket phù hợp và đủ mẫu không? |
| Error tăng | Error ratio hoặc SLI success ratio | Denominator có đủ lớn không? |
| Queue backlog | Queue depth, oldest message age | Consumer throughput có thay đổi không? |
| Saturation | CPU, memory, pool utilization | Tín hiệu có tương quan với tác động người dùng không? |
| Job trễ | Job completion time, lag, schedule delay | So sánh cùng loại job và cùng giai đoạn không? |

Không xây baseline trên metric chỉ vì nó dễ lấy. CPU cao không phải lúc nào cũng có tác động người dùng; request rate thấp có thể là bình thường khi không có traffic; queue depth tăng có thể là expected trong một batch window.

### Dùng ratio thay vì chỉ dùng count khi phù hợp

Số lỗi tuyệt đối tăng khi traffic tăng. Nếu request rate tăng gấp 10, error count có thể tăng dù chất lượng dịch vụ không đổi. Error ratio hoặc success ratio thường dễ so sánh hơn:

\[
\text{Error ratio} =
\frac{\text{Failed requests}}{\text{Total requests}}
\]

Tuy nhiên, ratio ở traffic rất thấp có thể dao động mạnh. Cần điều kiện minimum volume hoặc khoảng tin cậy trước khi phát page.

### Chuẩn hóa theo tải

Một số metric nên được chia cho workload phù hợp:

- CPU seconds trên mỗi request.
- Retry count trên mỗi operation.
- Queue processing time trên mỗi message.
- Storage growth trên mỗi transaction hoặc mỗi tenant tier.

Chuẩn hóa giúp phân biệt tăng tải bình thường với hiệu suất suy giảm. Chọn denominator có ý nghĩa và tránh chia cho giá trị gần 0.

## 5. Lọc và làm sạch lịch sử trước khi tính baseline

Baseline không nên học mọi dữ liệu đã xảy ra. Cần xác định giai đoạn nào đại diện cho hành vi bình thường.

### Nên loại hoặc đánh dấu riêng

- Incident đã xác nhận.
- Thời gian telemetry mất hoặc scrape không đầy đủ.
- Maintenance làm thay đổi traffic hoặc tài nguyên.
- Load test, chaos test và synthetic flood.
- Deployment hoặc migration tạo chế độ tạm thời khác thường.
- Sự kiện nghiệp vụ đặc biệt chưa có baseline riêng.
- Thời gian hệ thống chưa ổn định sau thay đổi lớn.

### Không loại chỉ vì giá trị cao

Nếu peak traffic cao vào cùng thời điểm mỗi ngày và là hoạt động hợp lệ, đó là một phần của baseline. Loại mọi peak sẽ làm baseline thấp giả tạo và tạo cảnh báo lặp trong giờ cao điểm.

Hãy phân biệt:

- **Seasonal peak:** mức tăng lặp lại và có lý do nghiệp vụ.
- **Incident spike:** mức tăng bất thường, thường kèm SLI hoặc dependency degradation.
- **Expected event:** chiến dịch hoặc batch đã được lên lịch, có thể cần baseline riêng.
- **Unknown anomaly:** chưa xác định được nguyên nhân; không tự động đưa vào baseline.

### Dùng event metadata

Liên kết lịch sử với deployment, config change, maintenance và business calendar. Khi phát hiện anomaly, giữ event context để người vận hành biết baseline có thể đã bị thay đổi bởi một sự kiện nào.

Không lưu secret hoặc dữ liệu cá nhân trong metadata dùng cho baseline. Dùng ID và loại event có quyền truy cập phù hợp.

## 6. Chọn thống kê đại diện: mean, median và percentile

Sau khi chọn đúng lịch sử, cần chọn cách tóm tắt dữ liệu.

### Mean

Trung bình phù hợp khi phân phối tương đối ổn định và ít outlier. Nó dễ hiểu nhưng nhạy với spike lớn.

### Median

Median ít bị ảnh hưởng bởi một vài giá trị cực đoan. Với metric có spike ngắn hoặc dữ liệu lệch, median thường là baseline trung tâm bền vững hơn.

### Percentile

Percentile mô tả phân vị của lịch sử:

- p50 đại diện trung vị.
- p90/p95 mô tả vùng cao thường gặp.
- p99 có thể hữu ích với tail latency nhưng cần đủ mẫu.

Không dùng p99 từ ít mẫu làm baseline ổn định. Càng lên percentile cao, càng cần nhiều dữ liệu và cần xem xét khoảng tin cậy.

### Độ phân tán

Baseline cần cả trung tâm và độ biến thiên. Một mức lệch 20% có thể bất thường với metric ổn định nhưng bình thường với metric biến động lớn.

Có thể dùng:

- Standard deviation khi phân phối phù hợp và outlier được kiểm soát.
- Median absolute deviation (MAD) khi cần độ bền trước outlier.
- Interquartile range (IQR) để mô tả khoảng giữa p25 và p75.
- Percentile bands dựa trên lịch sử tương đồng.

Một ngưỡng minh họa:

\[
\text{Upper threshold} =
\text{Baseline median} + k \times \text{MAD}
\]

Trong đó k được chọn qua backtest và theo chi phí false positive/false negative. Không mặc định một hệ số dùng được cho mọi metric.

Với metric cần phát hiện cả tăng và giảm bất thường:

\[
\text{Lower threshold} =
\text{Baseline median} - k \times \text{MAD}
\]

Giới hạn dưới không được âm nếu metric không thể âm. Cần áp dụng floor hoặc mô hình phù hợp với miền giá trị.

## 7. Dùng lịch sử cùng thời điểm để xây baseline

Với metric có chu kỳ tuần, một cách đơn giản là so sánh cửa sổ hiện tại với cùng khung giờ ở các tuần trước. Ví dụ PromQL có thể lấy rate hiện tại và rate tại cùng thời điểm một, hai, ba và bốn tuần trước.

~~~promql
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Đây là tín hiệu hiện tại. Baseline có thể được tính từ các cửa sổ tương ứng:

~~~promql
(
  sum by (service, region) (
    rate(http_requests_total[5m] offset 1w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 2w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 3w)
  )
  +
  sum by (service, region) (
    rate(http_requests_total[5m] offset 4w)
  )
) / 4
~~~

Biểu thức trên lấy trung bình của bốn cửa sổ 5 phút tại cùng thời điểm trong bốn tuần trước. Nó chỉ là ví dụ baseline đơn giản:

- Các series cần có cùng labels sau aggregation.
- Nếu một offset thiếu series, phép toán có thể không tạo kết quả cho series đó.
- Cần loại thời gian incident, maintenance hoặc event không tương đồng.
- Mean có thể bị ảnh hưởng bởi outlier.
- Cần kiểm tra timezone và lịch tuần của workload.

Nếu cần median, MAD hoặc loại bỏ một số tuần bất thường, hãy tính baseline trong recording rules hoặc hệ thống phân tích phù hợp; không giả định một phép trung bình đơn giản đã đủ robust.

### So sánh tỷ lệ traffic hiện tại với baseline

Giả sử đã có current rate và baseline rate cùng labels:

~~~promql
(
  sum by (service, region) (
    rate(http_requests_total[5m])
  )
)
<
(
  0.5 *
  (
    (
      sum by (service, region) (
        rate(http_requests_total[5m] offset 1w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 2w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 3w)
      )
      +
      sum by (service, region) (
        rate(http_requests_total[5m] offset 4w)
      )
    ) / 4
  )
)
~~~

Biểu thức minh họa phát hiện traffic thấp hơn một nửa baseline. Trong production, thêm điều kiện baseline đủ lớn, minimum request volume, SLI và thời gian duy trì. Nếu metric counter có reset hoặc scrape gap, rate() cần đủ mẫu và được kiểm tra scrape health.

### Tránh vector matching sai

Hai vế so sánh phải có cùng labels nhận diện. Nếu current đã aggregation theo service/region nhưng baseline còn instance hoặc pod, Prometheus có thể không ghép series như mong muốn. Hãy chuẩn hóa aggregation trước khi so sánh và kiểm tra kết quả trong expression browser.

## 8. Chọn baseline cho latency và error ratio

### Latency

Latency thường có phân phối lệch và tail quan trọng. Có thể dùng histogram_quantile để tính p95 rồi so với lịch sử cùng thời điểm:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Khi xây baseline, giữ cùng bucket layout, cùng traffic scope và cùng định nghĩa request. Nếu deploy thay đổi instrumentation hoặc histogram buckets, chuỗi lịch sử có thể không còn so sánh trực tiếp được.

### Error ratio

Ví dụ tỷ lệ lỗi hiện tại:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

Baseline error ratio cần được tính từ các cửa sổ tương đồng. Không lấy trung bình của error count riêng lẻ rồi chia cho một denominator khác phạm vi. Tốt nhất tổng hợp failed requests và total requests trên cùng thời gian, service và region trước khi chia.

### Minimum sample size

Nếu chỉ có 2 request trong 5 phút và 1 request lỗi, error ratio là 50% nhưng có thể chưa đủ bằng chứng để page. Dùng minimum request volume, confidence interval hoặc kết hợp burn rate/SLO. Với dịch vụ ít traffic, có thể cần synthetic probe hoặc thời gian cửa sổ dài hơn.

## 9. Chọn phạm vi baseline và tránh cardinality cao

Baseline quá rộng che khác biệt; baseline quá chi tiết tạo quá nhiều nhóm và thiếu lịch sử.

### Phạm vi thường có ích

- Service.
- Region hoặc cluster.
- Endpoint/operation có ý nghĩa vận hành.
- Workload class hoặc tenant tier nếu hành vi khác nhau rõ.
- Loại request hoặc protocol.

### Phạm vi thường không nên dùng trực tiếp

- Request ID.
- User ID hoặc customer ID.
- Trace ID.
- URL path chứa giá trị động.
- Pod UID hoặc container ID có vòng đời rất ngắn, trừ khi mục tiêu là kiểm tra instance cụ thể.

Chọn labels có cardinality hữu hạn và có thể hành động. Nếu endpoint có path động, chuẩn hóa thành route template trước khi tính baseline.

### Khi nào cần baseline riêng?

Tạo baseline riêng khi có bằng chứng workload khác nhau về chu kỳ hoặc phân phối:

- Region có timezone và traffic pattern khác nhau.
- Endpoint read khác endpoint write.
- Tenant tier có quota và mức tải khác nhau.
- Batch job khác interactive request.
- Ngày thường khác ngày chiến dịch đã được định nghĩa.

Không tách baseline chỉ vì một nhóm có vài giá trị khác biệt ngẫu nhiên. Cần đủ mẫu cho mỗi nhóm.

## 10. Cold start: khi chưa có đủ lịch sử

Một service mới, region mới hoặc endpoint mới có thể chưa có đủ dữ liệu để tạo baseline đáng tin.

Trong giai đoạn cold start:

- Dùng ngưỡng cố định dựa trên SLO và capacity limit.
- Dùng synthetic test hoặc dependency health.
- Thu thập dữ liệu mà chưa tự động điều chỉnh ngưỡng.
- Gắn trạng thái baseline là insufficient_data.
- Chỉ bật adaptive alert sau khi đủ số chu kỳ tương đồng.
- Review thủ công các giai đoạn đầu để tránh học nhầm incident.

Không tạo baseline từ vài giờ đầu rồi coi đó là normal. Nếu hệ thống bắt đầu trong trạng thái suy giảm, mô hình có thể học sai ngay từ đầu.

### Chuyển từ static sang adaptive

Một quy trình an toàn:

1. Bắt đầu bằng static threshold và SLO guardrail.
2. Thu thập lịch sử đủ chu kỳ.
3. Tính baseline ở chế độ shadow, chưa gửi page.
4. So sánh cảnh báo dự kiến với incident đã biết và hoạt động bình thường.
5. Điều chỉnh window, segmentation và sensitivity.
6. Bật warning trước, theo dõi false positive.
7. Chỉ nâng lên page khi đã chứng minh có tín hiệu hữu ích và hành động rõ.

## 11. Loại trừ incident và tránh baseline bị nhiễm

Nếu một incident kéo dài được đưa vào baseline, ngưỡng thích nghi có thể dần coi trạng thái lỗi là bình thường. Đây là baseline contamination.

### Ví dụ

Một API có p95 bình thường 200 ms. Một lỗi dependency làm p95 tăng lên 1.200 ms trong ba ngày. Nếu mô hình cập nhật liên tục và đưa các ngày này vào baseline, ngưỡng có thể tăng theo. Khi dependency phục hồi, baseline vẫn cao; một lần suy giảm tiếp theo có thể không bị phát hiện.

### Kiểm soát contamination

- Gắn incident window vào lịch sử.
- Loại hoặc giảm trọng số dữ liệu trong incident đã xác nhận.
- Không tự động học từ giai đoạn có alert nghiêm trọng đang firing.
- Dùng baseline version và lưu thời điểm cập nhật.
- Review thay đổi lớn trước khi áp dụng ngưỡng mới.
- Có giới hạn tốc độ drift của baseline.
- Giữ static guardrail để ngăn mô hình học vượt giới hạn an toàn.

Không loại tất cả thời điểm có alert. Một warning không liên quan có thể không làm metric đang xét mất tính đại diện. Quy tắc exclusion cần dựa trên metric, service và incident scope.

## 12. Drift và cập nhật baseline

Workload thay đổi theo tăng trưởng, release, sản phẩm, kiến trúc và hành vi người dùng. Baseline cũ dần mất tính đại diện.

### Dấu hiệu baseline drift

- Tỷ lệ anomaly tăng kéo dài dù SLI vẫn ổn.
- Baseline thấp hơn traffic thực tế trong nhiều tuần.
- Một thay đổi sản phẩm làm chu kỳ người dùng dịch chuyển.
- Region mới hoặc endpoint mới có hành vi khác.
- Forecast residual lệch cùng một hướng liên tục.
- Tỷ lệ false positive tăng sau release.

### Chính sách cập nhật

Chọn cách cập nhật theo tốc độ thay đổi:

- Cửa sổ rolling cho workload ổn định nhưng tăng trưởng dần.
- Cập nhật theo lịch cho workload có chu kỳ rõ.
- Cập nhật sau change đã được xác nhận khi chế độ vận hành thay đổi.
- Dùng baseline version để rollback khi bản mới kém chất lượng.
- Giới hạn tốc độ thay đổi threshold mỗi lần.

Không để baseline thay đổi nhanh đến mức chạy theo incident. Một threshold có thể được cập nhật mỗi ngày nhưng cần kiểm tra rằng dữ liệu ngày đó đủ sạch và đại diện.

## 13. Dùng ngưỡng thích nghi cùng điều kiện bảo vệ

Một adaptive alert nên có nhiều điều kiện:

1. Metric hiện tại lệch khỏi baseline đủ lớn.
2. Độ lệch kéo dài đủ lâu hoặc lặp lại theo quy tắc.
3. Có đủ sample hoặc traffic.
4. Telemetry đầu vào khỏe.
5. Không nằm trong maintenance/experiment window được phê duyệt.
6. SLI hoặc dependency có dấu hiệu tác động phù hợp.
7. SLO/fixed safety threshold vẫn được giữ riêng.

Ví dụ logic:

~~~text
Anomaly candidate:
  current_error_ratio > baseline_error_ratio + allowed_deviation

Guardrails:
  request_count >= minimum_sample_count
  telemetry_freshness is healthy
  not in approved maintenance window

Escalation:
  warning if anomaly persists
  page only if user-impact SLI or SLO burn is also breached
~~~

Đây là logic khái niệm. Cách triển khai cụ thể tùy hệ thống tính baseline, recording rules và alert engine.

### Hysteresis và for duration

Nếu threshold thay đổi quanh giá trị hiện tại, alert có thể bật/tắt liên tục. Dùng hysteresis hoặc khoảng clear khác với ngưỡng fire:

- Fire khi metric vượt upper threshold.
- Resolve khi metric trở lại thấp hơn clear threshold trong thời gian ổn định.

Với Prometheus alert rule, for duration giúp yêu cầu điều kiện duy trì trước khi firing. Hysteresis có thể cần recording rule hoặc logic bổ sung tùy metric.

Không tăng for duration quá dài khi TTF hoặc SLO burn cho thấy cần phản ứng nhanh.

## 14. Backtest baseline trước khi bật cảnh báo

Backtest là chạy logic baseline trên dữ liệu lịch sử để xem cảnh báo sẽ phát vào lúc nào.

Một quy trình:

1. Chọn metric, service, region và mục tiêu phát hiện.
2. Xác định lịch sử tương đồng và các giai đoạn cần loại.
3. Tính baseline theo từng timestamp bằng dữ liệu chỉ có trước thời điểm đó.
4. Áp dụng threshold và guardrail như khi chạy thật.
5. So sánh kết quả với incident đã biết và giai đoạn bình thường.
6. Đo false positive, false negative và detection delay.
7. Thử các window, k-factor và segmentation khác nhau.
8. Chọn cấu hình có trade-off phù hợp với mức độ nghiêm trọng.
9. Chạy shadow mode trước khi gửi notification.

### Tránh data leakage

Khi backtest tại thời điểm T, không được dùng dữ liệu sau T để xây baseline cho T. Nếu dùng cả tương lai, kết quả sẽ tốt giả tạo vì mô hình đã biết điều gì xảy ra sau đó.

Đối với baseline theo tuần, chỉ dùng những tuần trước thời điểm đang đánh giá. Giữ nguyên lịch exclusion và quy trình cập nhật như lúc chạy thật.

### Chỉ số đánh giá

| Chỉ số | Ý nghĩa |
|---|---|
| False positive rate | Tỷ lệ cảnh báo khi không có anomaly cần hành động. |
| False negative rate | Tỷ lệ bỏ lỡ anomaly hoặc incident đã biết. |
| Detection delay | Thời gian từ khi anomaly bắt đầu tới khi cảnh báo. |
| Alert volume | Số cảnh báo phát sinh trong một khoảng thời gian. |
| Precision | Trong các cảnh báo phát ra, tỷ lệ có vấn đề thực sự. |
| Recall | Trong các sự cố cần phát hiện, tỷ lệ được cảnh báo. |
| Baseline stability | Mức thay đổi của baseline khi không có thay đổi chế độ. |

Với page khẩn cấp, false negative có thể đắt hơn false positive; với cảnh báo thông tin, quá nhiều false positive có thể làm người vận hành bỏ qua tín hiệu. Chọn mục tiêu theo severity và hành động.

## 15. Ví dụ PromQL và recording rules

### Ghi nhận current request rate

~~~yaml
groups:
  - name: adaptive-baseline
    interval: 1m
    rules:
      - record: service_region:http_requests:rate5m
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m])
          )
~~~

### Ghi nhận baseline cùng thời điểm các tuần trước

Một cách minh họa là tạo các recording rule cho từng offset:

~~~yaml
      - record: service_region:http_requests:baseline_w1
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 1w)
          )
      - record: service_region:http_requests:baseline_w2
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 2w)
          )
      - record: service_region:http_requests:baseline_w3
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 3w)
          )
      - record: service_region:http_requests:baseline_w4
        expr: |
          sum by (service, region) (
            rate(http_requests_total[5m] offset 4w)
          )
~~~

Sau đó tính baseline mean từ các cửa sổ:

~~~promql
(
  service_region:http_requests:baseline_w1
  +
  service_region:http_requests:baseline_w2
  +
  service_region:http_requests:baseline_w3
  +
  service_region:http_requests:baseline_w4
) / 4
~~~

Phép tính này yêu cầu series có cùng labels và tồn tại ở cả bốn offset. Nếu dữ liệu thiếu, kết quả có thể biến mất; hãy phát hiện baseline unavailable thay vì thay bằng 0. Nếu cần median hoặc loại outlier, dùng pipeline tính baseline chuyên biệt hoặc recording rules đã được kiểm chứng.

### Phát hiện traffic thấp bất thường

~~~promql
service_region:http_requests:rate5m
<
0.5 * (
  service_region:http_requests:baseline_w1
  +
  service_region:http_requests:baseline_w2
  +
  service_region:http_requests:baseline_w3
  +
  service_region:http_requests:baseline_w4
) / 4
~~~

Đây là ví dụ phát hiện traffic hiện tại thấp hơn 50% baseline. Trước khi dùng làm alert, thêm minimum baseline traffic, minimum request volume, for duration, scrape health và điều kiện SLI.

### Phát hiện baseline thiếu

Nếu hệ thống có metric baseline_available được quản lý riêng, hãy cảnh báo khi baseline không sẵn sàng. Không để query trả vector rỗng rồi coi như không có anomaly.

~~~promql
baseline_available{service="checkout", region="region-a"} == 0
~~~

Metric này là ví dụ về trạng thái từ pipeline baseline, không phải metric mặc định của Prometheus. Tên và labels cần được định nghĩa trong hệ thống của tổ chức.

## 16. Lỗi thường gặp khi chọn lịch sử

- So sánh giờ cao điểm với trung bình cả ngày.
- Trộn ngày làm việc, cuối tuần và ngày nghỉ.
- Trộn region có timezone hoặc traffic pattern khác nhau.
- Dùng quá ít chu kỳ để tính percentile hoặc độ phân tán.
- Dùng quá nhiều lịch sử cũ sau khi hệ thống đã đổi chế độ.
- Đưa incident kéo dài vào baseline và học theo trạng thái lỗi.
- Loại mọi peak hợp lệ khiến baseline thấp giả tạo.
- Dùng metric count mà không chuẩn hóa theo traffic.
- Không kiểm tra sample size ở traffic thấp.
- Dùng p99 khi số mẫu không đủ.
- So sánh series có labels hoặc aggregation khác nhau.
- Dùng dữ liệu tương lai trong backtest.
- Để baseline tự cập nhật quá nhanh và chạy theo incident.
- Thay thế SLO guardrail bằng adaptive threshold.
- Không có static fallback khi baseline unavailable.

## 17. Quy trình chọn baseline từ đầu

1. **Xác định mục tiêu:** cần phát hiện traffic thấp, traffic spike, latency, error hay saturation bất thường?
2. **Chọn metric:** ưu tiên tín hiệu có liên hệ với hành động vận hành hoặc tác động người dùng.
3. **Xác định chu kỳ:** giờ, ngày trong tuần, tháng, mùa vụ, batch schedule hoặc timezone.
4. **Chọn segmentation:** service, region, endpoint hoặc workload class với cardinality có kiểm soát.
5. **Chọn lịch sử:** đủ số chu kỳ tương đồng, không quá cũ.
6. **Lọc dữ liệu:** incident, telemetry gap, maintenance và test window được đánh dấu riêng.
7. **Chọn thống kê:** mean, median, percentile và dispersion phù hợp phân phối.
8. **Đặt guardrail:** SLO, minimum volume, fixed threshold và telemetry freshness.
9. **Backtest:** đo false positive, false negative và detection delay.
10. **Shadow mode:** chạy baseline mà chưa page, so sánh với vận hành thực tế.
11. **Triển khai theo severity:** bắt đầu warning hoặc ticket trước khi dùng page.
12. **Review drift:** theo dõi chất lượng và version baseline định kỳ.

## 18. Checklist trước khi bật adaptive alert

- [ ] Mục tiêu anomaly và hành động cần thực hiện đã rõ.
- [ ] Metric phản ánh đúng hành vi hoặc tác động người dùng.
- [ ] Baseline tách đúng chu kỳ giờ, ngày, tuần hoặc mùa vụ.
- [ ] Timezone và lịch nghiệp vụ đã được xác định.
- [ ] Số chu kỳ lịch sử đủ để ước lượng.
- [ ] Incident, maintenance, test và telemetry gap được đánh dấu.
- [ ] Peak hợp lệ không bị loại nhầm.
- [ ] Segmentation có cardinality hợp lý và đủ mẫu.
- [ ] Thống kê trung tâm và độ phân tán phù hợp phân phối.
- [ ] Có minimum sample size và telemetry freshness.
- [ ] SLO/fixed safety threshold vẫn được giữ riêng.
- [ ] Có fallback static khi baseline thiếu hoặc không tin cậy.
- [ ] Backtest không dùng dữ liệu tương lai.
- [ ] Đã chạy shadow mode và review false positive/false negative.
- [ ] Baseline có version, owner và lịch cập nhật.
- [ ] Có giới hạn drift và quy trình rollback baseline.

## Kết luận

Đường cơ sở tốt bắt đầu từ lịch sử có thể so sánh, không bắt đầu từ một công thức thống kê. Hãy xác định chu kỳ thời gian, timezone, region và workload; chọn đủ chu kỳ nhưng tránh dữ liệu quá cũ; loại hoặc đánh dấu incident và telemetry gap; rồi chọn mean, median, percentile cùng thước đo độ phân tán phù hợp. Giữ SLO và ngưỡng an toàn cố định làm guardrail, dùng backtest và shadow mode trước khi page, đồng thời theo dõi baseline drift để tránh mô hình học theo chính sự cố mà nó cần phát hiện.
