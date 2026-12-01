# Nhận diện tín hiệu có mùa vụ và thay đổi theo giờ

Một dịch vụ thường không có cùng mức traffic trong cả ngày. API bán hàng có thể tăng mạnh vào giờ nghỉ trưa và buổi tối; hệ thống báo cáo có thể chạy batch vào ban đêm; nền tảng nội bộ có thể yên tĩnh cuối tuần nhưng bận vào đầu tuần. Nếu dùng một ngưỡng cố định cho mọi thời điểm, hệ thống có thể cảnh báo quá nhiều khi tải tăng theo lịch bình thường hoặc bỏ sót sự cố khi tín hiệu vốn phải cao vào một khung giờ.

Bài học này thuộc chương **Ngưỡng thích nghi** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là nhận diện mùa vụ và mẫu biến động theo giờ, xây baseline so sánh đúng thời điểm, phân biệt thay đổi dự kiến với bất thường và triển khai ngưỡng thích nghi có guardrail.

Sau bài học, bạn có thể:

- Phân biệt mùa vụ, xu hướng dài hạn, biến động ngẫu nhiên và thay đổi do sự kiện.
- Nhận diện chu kỳ theo giờ trong ngày, ngày trong tuần, tháng và mùa kinh doanh.
- Chuẩn hóa timestamp theo timezone, lịch làm việc và daylight saving time.
- Xây baseline theo time-slot bằng dữ liệu lịch sử đủ đại diện.
- Dùng median, percentile, MAD và các ngưỡng tương đối để phát hiện lệch chuẩn.
- Kết hợp baseline với SLO, mẫu số tối thiểu và ngưỡng tuyệt đối để tránh false positive.
- Kiểm thử, giám sát và cập nhật mô hình mà không để adaptive threshold che khuất sự cố.

## 1. Nhận diện các thành phần của chuỗi thời gian

Một metric theo thời gian thường chứa nhiều thành phần chồng lên nhau. Trước khi đặt ngưỡng, hãy xác định tín hiệu đang thay đổi vì lý do nào.

| Thành phần | Ý nghĩa | Ví dụ vận hành |
|---|---|---|
| Mức nền (level) | Giá trị điển hình quanh đó tín hiệu dao động | CPU trung bình của worker pool |
| Xu hướng (trend) | Tăng hoặc giảm dần qua thời gian | Lưu lượng tăng theo số khách hàng mới |
| Mùa vụ (seasonality) | Mẫu lặp lại theo chu kỳ thời gian | Traffic cao vào 20:00 mỗi ngày |
| Chu kỳ không cố định (cycle) | Biến động dài hơn nhưng không có chu kỳ lịch ổn định | Tải tăng theo chiến dịch hoặc chu kỳ kinh doanh |
| Nhiễu (noise) | Dao động ngắn hạn không mang ý nghĩa ổn định | Một vài request chậm bất thường |
| Điểm thay đổi (change point) | Tín hiệu đổi mức hoặc phân bố sau một sự kiện | Sau deploy, latency tăng vĩnh viễn |
| Bất thường (anomaly) | Quan sát lệch đáng kể so với hành vi dự kiến | Error ratio tăng đột ngột trong giờ thấp điểm |

Mùa vụ có thể xuất hiện ở nhiều cấp:

- **Theo giờ trong ngày:** traffic tăng khi người dùng bắt đầu làm việc hoặc vào buổi tối.
- **Theo ngày trong tuần:** thứ Hai khác cuối tuần; ngày làm việc khác ngày nghỉ.
- **Theo tuần:** có chu kỳ release, đối soát hoặc báo cáo định kỳ.
- **Theo tháng/quý:** ngày chốt sổ, đầu tháng, cuối quý hoặc kỳ thanh toán.
- **Theo mùa kinh doanh:** lễ hội, mùa mua sắm, tuyển sinh hoặc chiến dịch lớn.

Không phải mọi tín hiệu đều có mùa vụ. Một service chạy batch có lịch rõ ràng có thể có chu kỳ mạnh; một API nội bộ ít traffic có thể không có đủ dữ liệu để kết luận. Đừng ép mô hình mùa vụ vào metric chỉ vì biểu đồ có vài đỉnh lặp lại.

## 2. Phân biệt mùa vụ bình thường với bất thường

Một đỉnh traffic không tự động là sự cố. Điều quan trọng là tín hiệu có phù hợp với mẫu lịch sử cùng điều kiện hay không, và các chỉ số sức khỏe có xấu đi hay không.

Ví dụ:

- Traffic tăng gấp đôi vào 20:00 mỗi ngày, trong khi error ratio và latency vẫn trong SLO: có thể là mùa vụ bình thường.
- Traffic tăng đúng khung giờ nhưng error ratio, p99 latency và queue lag cùng tăng: có thể dịch vụ không đủ capacity cho tải dự kiến.
- Traffic thấp hơn nhiều so với baseline vào giờ cao điểm: có thể có lỗi routing, đăng nhập hoặc upstream ngừng gửi request.
- CPU tăng vào giờ batch định kỳ nhưng queue hoàn tất đúng hạn: có thể chấp nhận được; CPU tăng kèm backlog và deadline bị trễ thì cần điều tra.

Đánh giá theo nhiều tín hiệu giúp tránh hai lỗi đối nghịch: cảnh báo mọi biến động theo lịch và bỏ qua sự cố vì “giờ này thường bận”. Mùa vụ mô tả hành vi dự kiến; SLO và tác động người dùng quyết định mức độ chấp nhận.

Một cách kiểm tra hữu ích là đặt câu hỏi:

1. Tín hiệu hiện tại có giống các tuần trước ở cùng thứ và cùng giờ không?
2. Mức traffic hoặc số mẫu có đủ lớn để kết luận không?
3. Error ratio, latency, saturation, queue lag và data freshness có cùng xấu đi không?
4. Có deploy, chiến dịch, ngày nghỉ hoặc batch job giải thích thay đổi không?
5. Mức hiện tại có vi phạm SLO hoặc deadline nghiệp vụ dù nó “bình thường theo mùa” không?

## 3. Thu thập và chuẩn hóa dữ liệu thời gian

Baseline chỉ đáng tin khi timestamp và lịch được xử lý nhất quán. Lưu thời điểm gốc ở UTC, sau đó chuyển sang timezone IANA của dịch vụ hoặc lịch kinh doanh khi tạo time-slot. Ví dụ `Asia/Ho_Chi_Minh` hoặc `America/New_York`.

Không dùng offset cố định như `UTC+7` hoặc `UTC-5` thay cho timezone nếu hệ thống có người dùng ở khu vực áp dụng daylight saving time. Khi đồng hồ chuyển tiến hoặc lùi, một ngày có thể có 23 hoặc 25 giờ; cùng một local hour có thể bị bỏ qua hoặc xuất hiện hai lần. Nếu không xử lý đúng, baseline theo giờ có thể so sánh nhầm các khoảng thời gian.

Một quy trình chuẩn hóa nên:

- Lưu timestamp UTC cùng timezone hoặc lịch dùng để phân tích.
- Tạo các thuộc tính `local_date`, `local_hour`, `day_of_week`, `is_business_day`, `is_holiday` theo timezone của workload.
- Định nghĩa ranh giới bucket rõ ràng, ví dụ 5 phút, 1 giờ hoặc 1 ngày.
- Gắn cờ khoảng thiếu dữ liệu, scrape failure, deploy, maintenance và backfill.
- Phân biệt giờ địa phương lặp lại khi DST kết thúc bằng offset hoặc fold indicator.
- Không trộn lịch làm việc của đội trực với timezone của người dùng nếu hai khái niệm khác nhau.

Nếu dịch vụ hoạt động toàn cầu, một baseline duy nhất theo `local_hour` có thể không phù hợp. Có thể phân tích theo region hoặc timezone phục vụ người dùng, sau đó tổng hợp theo service. Giữ số chiều vừa đủ để tránh tạo quá nhiều nhóm với ít dữ liệu.

## 4. Chuẩn bị dữ liệu lịch sử đại diện

Độ dài lịch sử cần đủ để bao phủ chu kỳ muốn nhận diện. Nếu muốn học mẫu theo ngày trong tuần, nên có nhiều tuần hoàn chỉnh; nếu muốn nhận diện cuối tháng, cần dữ liệu qua nhiều kỳ chốt sổ. Một vài ngày không đủ để khẳng định mùa vụ ổn định.

Trước khi tính baseline:

1. Chọn metric có ý nghĩa vận hành và định nghĩa đơn vị đo.
2. Loại hoặc đánh dấu khoảng mất dữ liệu, scrape lỗi và giá trị stale.
3. Đánh dấu deploy, incident lớn, maintenance, chiến dịch bất thường và thay đổi topology.
4. Phân biệt ngày làm việc, cuối tuần, ngày lễ và lịch batch.
5. Kiểm tra số mẫu mỗi time-slot; đánh dấu slot có dữ liệu thưa.
6. Giữ lại một giai đoạn kiểm thử (holdout) chưa dùng để xây baseline.

Không tự động loại toàn bộ dữ liệu xảy ra trong incident. Dữ liệu đó có thể cần thiết để đánh giá mô hình có phát hiện được sự cố hay không. Hãy tách dữ liệu dùng học baseline khỏi tập dữ liệu kiểm thử, lưu lý do loại và không xóa bằng chứng gốc.

### Chọn độ phân giải phù hợp

| Độ phân giải | Phù hợp với | Rủi ro |
|---|---|---|
| 1 phút | Spike nhanh, queue và latency ngắn hạn | Nhiễu cao, số mẫu lớn |
| 5–15 phút | Traffic và error ratio của API | Có thể làm mượt spike ngắn |
| 1 giờ | Mẫu theo giờ trong ngày | Bỏ lỡ sự cố ngắn và biến động trong giờ |
| 1 ngày | Chu kỳ ngày/tuần và batch hằng ngày | Không đủ chi tiết cho phản ứng real-time |

Độ phân giải baseline không nhất thiết giống cửa sổ alert. Có thể học mẫu theo slot 1 giờ nhưng đánh giá alert mỗi 5 phút với cửa sổ trượt, miễn là cách so sánh được định nghĩa rõ.

## 5. Xây baseline theo khung giờ và ngày trong tuần

Một baseline đơn giản là so sánh giá trị hiện tại với giá trị tại cùng thời điểm tuần trước. Với metric đã được ghi thành recording rule `service_request_rate:5m`, PromQL có thể minh họa:

```promql
service_request_rate:5m
>
1.5 * (service_request_rate:5m offset 1w)
```

Biểu thức so sánh tốc độ hiện tại với cùng thời điểm cách đây một tuần. Nó hữu ích để minh họa chu kỳ tuần nhưng còn nhạy với một tuần bất thường, ngày lễ hoặc sự kiện đặc biệt. Không dùng một tuần duy nhất làm baseline production nếu traffic biến động lớn.

Với metric tỷ lệ lỗi, hãy so sánh tỷ lệ với baseline cùng slot và đồng thời yêu cầu đủ request. Ví dụ:

```promql
(
  api_error_ratio:5m
  > clamp_min(1.5 * (api_error_ratio:5m offset 1w), 0.01)
)
and on (service)
(
  service_requests:5m >= 100
)
```

Trong ví dụ, ngưỡng là mức lớn hơn 1,5 lần baseline nhưng không thấp hơn 1%; số request tối thiểu là 100 trong cửa sổ được recording rule định nghĩa. Đây chỉ là số minh họa. Nếu baseline bằng 0, sàn 1% ngăn phép so sánh trở nên quá nhạy với một lỗi nhỏ; với service có SLO nghiêm ngặt hơn, cần chọn floor theo error budget và lưu lượng.

### Baseline robust từ nhiều tuần

Để giảm ảnh hưởng của một tuần bất thường, có thể lấy median của cùng time-slot trong nhiều tuần trước. Ví dụ với slot `thứ Ba, 10:00–10:59`, lấy các giá trị tương ứng của 8 tuần hoàn chỉnh, bỏ slot có dữ liệu không hợp lệ và tính median. Có thể tính thêm percentile 10–90 hoặc median absolute deviation (MAD) để mô tả độ phân tán.

Một mô hình tổng quát:

\[
B_{d,h} = \operatorname{median}(x_{d,h,1}, x_{d,h,2}, \ldots, x_{d,h,n})
\]

Trong đó `d` là thứ trong tuần, `h` là slot giờ địa phương và `n` là số tuần lịch sử hợp lệ. Độ lệch robust có thể dùng:

\[
MAD_{d,h} = \operatorname{median}(|x_{d,h,i} - B_{d,h}|)
\]

Ngưỡng trên có thể đặt là `B + k × MAD`, nhưng cần floor/ceiling và ngưỡng tuyệt đối theo SLO. Khi MAD bằng 0 hoặc rất nhỏ, phải có minimum band để tránh cảnh báo vì sai số làm tròn hoặc dao động nhỏ.

PromQL cơ bản không tự cung cấp một phép lấy median của cùng slot giờ địa phương qua nhiều tuần chỉ bằng một `offset`. Có thể tính baseline bằng pipeline analytics, recording rule được sinh từ dữ liệu lịch sử, hoặc công cụ forecasting/time-series chuyên dụng; sau đó xuất baseline và band về hệ thống alert. Không dùng `quantile_over_time` trên một cửa sổ liên tục rồi mặc định rằng nó chỉ lấy đúng cùng thứ/cùng giờ — nó có thể trộn các slot khác nhau.

## 6. Chọn thuật toán và mức độ phức tạp

Không cần bắt đầu bằng mô hình machine learning. Một baseline đơn giản, dễ giải thích thường đủ tốt nếu chu kỳ rõ và dữ liệu có chất lượng.

| Phương pháp | Cách hoạt động | Khi phù hợp |
|---|---|---|
| So sánh cùng kỳ tuần trước | So current với `offset 1w` | Mẫu tuần ổn định, muốn triển khai nhanh |
| Median theo time-slot | Median của cùng thứ/giờ qua nhiều tuần | Có outlier và cần baseline dễ giải thích |
| Percentile band | Khoảng P10–P90 hoặc P5–P95 theo slot | Cần mô tả biến động tự nhiên |
| MAD / robust z-score | Đo độ lệch so với median theo MAD | Dữ liệu có outlier, muốn phát hiện spike |
| Seasonal decomposition | Tách trend, seasonal và residual | Chu kỳ phức tạp, có đủ lịch sử |
| Forecasting model | Dự báo giá trị và khoảng bất định | Nhiều mùa vụ, trend và tương tác |

Với robust z-score, có thể dùng:

\[
z_{robust} = \frac{x - median(x)}{1.4826 \times MAD(x)}
\]

Hệ số 1,4826 giúp MAD gần tương đương độ lệch chuẩn khi dữ liệu gần phân phối chuẩn. Nếu MAD bằng 0, công thức không dùng trực tiếp được; cần minimum scale hoặc fallback sang band tuyệt đối. Không áp dụng một ngưỡng z-score chung cho mọi metric và mọi dịch vụ mà không kiểm tra phân bố thực tế.

Mô hình phức tạp hơn không mặc nhiên tốt hơn. Chỉ tăng độ phức tạp khi baseline đơn giản không xử lý được nhiều chu kỳ, trend hoặc thay đổi theo lịch. Mô hình cần có owner, phiên bản, dữ liệu học, chu kỳ cập nhật và cách rollback.

## 7. Kết hợp ngưỡng thích nghi với SLO và mức ảnh hưởng

Ngưỡng thích nghi trả lời “giá trị này có bất thường so với thời điểm tương ứng không?”. SLO trả lời “dịch vụ có đang đáp ứng cam kết không?”. Hai câu hỏi này cần được kết hợp.

Ví dụ:

- Traffic cao hơn baseline nhưng error ratio và latency vẫn đạt SLO: có thể chỉ cần theo dõi capacity.
- Traffic nằm trong baseline nhưng error ratio vi phạm SLO: vẫn phải page dù không có anomaly về traffic.
- Traffic thấp bất thường vào giờ cao điểm, kèm số giao dịch thành công giảm: có thể là outage hoặc lỗi routing.
- CPU cao hơn baseline nhưng queue và deadline ổn định: có thể là tải dự kiến; không nên page chỉ dựa trên CPU.

Một thiết kế thường có hai lớp:

1. **SLO alert cố định hoặc theo burn rate:** bảo vệ cam kết dịch vụ và luôn hoạt động, kể cả khi baseline chưa có dữ liệu.
2. **Anomaly alert theo mùa vụ:** phát hiện lệch hành vi, giúp điều tra sớm hoặc mở rộng ngữ cảnh cho alert SLO.

Không để mô hình adaptive tự nâng ngưỡng tới mức bỏ qua lỗi. Đặt giới hạn tối đa/tối thiểu, ngưỡng SLO không thể vượt qua và fallback tĩnh khi baseline không hợp lệ. Nếu anomaly alert được dùng để page, cần chứng minh nó có tương quan với tác động người dùng và có runbook hành động.

## 8. Xử lý traffic thấp, ngày lễ và sự kiện đặc biệt

Những time-slot ít traffic dễ tạo tỷ lệ bất thường giả. Một lỗi trên một request có thể tạo error ratio 100%; một giờ không có request có thể làm metric biến mất. Cần kết hợp:

- Minimum request count hoặc minimum event count.
- Synthetic probe cho luồng quan trọng khi traffic tự nhiên thấp.
- Cửa sổ dài hơn hoặc gom slot lân cận khi dữ liệu thưa.
- Ngưỡng tuyệt đối cho số lỗi hoặc latency khi phù hợp.
- Trạng thái “insufficient data” thay vì coi thiếu dữ liệu là bình thường.

Ngày lễ và chiến dịch lớn không nên được xử lý bằng cách sửa baseline thủ công ngay khi bắt đầu. Hãy dùng calendar annotation hoặc event label để phân biệt ngày đặc biệt, đánh giá dữ liệu các kỳ tương tự và xác định baseline riêng nếu có đủ lịch sử. Với một sự kiện mới chưa có lịch sử, dùng forecast capacity và SLO guardrail, rồi theo dõi chặt trong thời gian diễn ra.

Nếu lịch kinh doanh thay đổi theo năm, ví dụ Tết hoặc ngày lễ di động, weekday/hour baseline có thể không đủ. Cần calendar feature, lịch nghỉ chính thức hoặc so sánh với cùng loại ngày của năm trước khi dữ liệu đủ tin cậy. Không giả định “cùng ngày trong tuần” luôn có cùng hành vi.

## 9. Ví dụ phân tích time-slot bằng SQL

Giả sử bảng `service_metric_hourly` lưu mỗi dòng là giá trị metric theo một giờ UTC, cùng service và region. Truy vấn dưới đây tính median và percentile theo thứ/ngày giờ tại timezone dịch vụ trong 8 tuần hoàn chỉnh trước đó:

```sql
WITH local_slots AS (
  SELECT
    service,
    region,
    (bucket_start_utc AT TIME ZONE 'Asia/Ho_Chi_Minh') AS local_time,
    value,
    is_valid,
    is_incident_window
  FROM service_metric_hourly
  WHERE bucket_start_utc >= :history_start_utc
    AND bucket_start_utc < :current_period_start_utc
),
baseline AS (
  SELECT
    service,
    region,
    EXTRACT(ISODOW FROM local_time) AS weekday,
    EXTRACT(HOUR FROM local_time) AS local_hour,
    COUNT(*) AS sample_count,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY value) AS median_value,
    percentile_cont(0.10) WITHIN GROUP (ORDER BY value) AS p10_value,
    percentile_cont(0.90) WITHIN GROUP (ORDER BY value) AS p90_value
  FROM local_slots
  WHERE is_valid = TRUE
    AND is_incident_window = FALSE
  GROUP BY service, region,
           EXTRACT(ISODOW FROM local_time),
           EXTRACT(HOUR FROM local_time)
)
SELECT *
FROM baseline
WHERE sample_count >= 6;
```

Truy vấn minh họa dùng timezone `Asia/Ho_Chi_Minh`; thay bằng timezone đúng của workload. `sample_count >= 6` là điều kiện mẫu tối thiểu ví dụ, không phải chuẩn chung. Cần kiểm tra mỗi slot thực sự đại diện cho nhiều tuần và xử lý giờ bị lặp/bỏ qua khi DST áp dụng. `is_incident_window` nên được tạo từ dữ liệu incident đã được review, không gắn cờ dựa trên một suy đoán tự động duy nhất.

Khi so sánh quan sát hiện tại với baseline, join theo `service`, `region`, `weekday` và `local_hour`, sau đó tính độ lệch và kiểm tra sample count. Không chỉ lưu median; hãy lưu cả số mẫu, percentile band, thời điểm cập nhật và phiên bản baseline để người vận hành biết độ tin cậy.

## 10. Thiết kế alert và dashboard cho tín hiệu mùa vụ

Một alert anomaly nên ghi rõ:

- Metric nào lệch so với baseline.
- Giá trị hiện tại và giá trị dự kiến/band.
- Time-slot, timezone và khoảng lịch sử dùng làm baseline.
- Số mẫu hiện tại và số tuần lịch sử hợp lệ.
- Có vượt SLO hoặc ngưỡng tuyệt đối hay không.
- Có deploy, maintenance, ngày lễ hoặc sự kiện đặc biệt liên quan không.
- Dashboard, runbook và owner cần xử lý.

Ví dụ annotation:

```yaml
annotations:
  summary: "Traffic checkout thấp bất thường so với khung giờ"
  description: >-
    Request rate hiện tại thấp hơn baseline cùng thứ/giờ.
    Kiểm tra số request, synthetic probe, routing và error ratio.
  dashboard_url: "https://monitoring.example.com/d/checkout-traffic"
  runbook_url: "https://docs.example.com/runbooks/traffic-anomaly"
```

Dashboard nên có overlay giá trị hiện tại và baseline cùng slot, band P10–P90, annotation deploy/incident và bộ lọc service/region/timezone. Cho phép xem dữ liệu thô bên cạnh dữ liệu đã làm mượt để người trực không bỏ lỡ spike ngắn.

Nếu baseline được xuất thành metric, có thể công bố các series như `seasonal_baseline`, `seasonal_lower_bound`, `seasonal_upper_bound`, `seasonal_sample_count` và `seasonal_model_version`. Giữ label ở mức thấp như service, region và metric name; không thêm user ID hoặc giá trị thời gian liên tục vào label.

## 11. Kiểm thử mô hình và ngưỡng thích nghi

Trước khi dùng anomaly alert để page, hãy kiểm thử trên dữ liệu lịch sử chưa dùng để học baseline và trên các tình huống có kiểm soát.

Các bước:

1. Chọn một giai đoạn lịch sử đại diện có ngày làm việc, cuối tuần, ngày lễ và các mùa vụ chính.
2. Chia dữ liệu thành tập xây baseline và tập holdout theo thời gian; không trộn dữ liệu tương lai vào quá khứ.
3. Đo false positive theo ngày/tuần và số page ngoài giờ dự kiến.
4. Đo khả năng phát hiện incident đã biết, thời gian phát hiện và mức độ bỏ sót.
5. Kiểm tra traffic thấp, zero baseline, metric missing, DST, deploy và ngày đặc biệt.
6. Chạy shadow mode: tính anomaly nhưng chưa page; so sánh với alert hiện tại và review cùng service owner.
7. Chỉ bật page sau khi có owner, runbook, guardrail SLO và kế hoạch rollback.

Một ma trận test có thể gồm:

| Trường hợp | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Chu kỳ bình thường | Traffic cao vào giờ cao điểm lặp lại | Không page nếu SLO vẫn đạt và nằm trong band |
| Lệch bất thường | Traffic thấp hơn nhiều so với cùng slot | Anomaly được phát hiện; mức page tùy tác động và probe |
| Lỗi theo mùa | Traffic tăng theo lịch và error ratio tăng vượt SLO | SLO alert vẫn page dù traffic tăng là bình thường |
| Traffic thấp | Ít request hoặc không có request | Không kết luận dựa trên tỷ lệ đơn lẻ; dùng minimum sample/synthetic |
| Ngày lễ | Lịch khác ngày làm việc | Dùng calendar class hoặc fallback đã định nghĩa |
| DST | Local hour bị bỏ qua hoặc lặp lại | Không ghép nhầm slot; timezone được xử lý đúng |
| Change point | Deploy làm mức nền tăng vĩnh viễn | Phát hiện thay đổi; không tự học ngay để coi lỗi là bình thường |
| Mất dữ liệu | Metric hoặc baseline biến mất | Phát cảnh báo telemetry/model health riêng |
| Baseline cũ | Model không được cập nhật theo lịch | Fallback tĩnh và cảnh báo freshness của baseline |

Theo dõi các chỉ số chất lượng mô hình: precision, recall trên incident đã review, false positive mỗi service-week, missed incident, detection delay, tỷ lệ slot không đủ dữ liệu và độ tuổi baseline. Không chỉ tối ưu số alert giảm; cần giữ khả năng phát hiện sự cố quan trọng.

## 12. Quản lý drift và cập nhật baseline

Hành vi dịch vụ có thể đổi do tăng trưởng, thay đổi sản phẩm, lịch làm việc hoặc kiến trúc. Baseline cũ dần không còn đại diện. Nhưng nếu cập nhật quá nhanh, mô hình có thể học chính sự cố đang diễn ra thành hành vi bình thường.

Một quy trình cập nhật an toàn nên:

- Cập nhật theo lịch, ví dụ hàng tuần, với cửa sổ dữ liệu đã hoàn tất.
- Chỉ đưa dữ liệu đủ chất lượng vào tập học; giữ nhãn incident và maintenance.
- Không học từ khoảng đang có alert/incident chưa được xác nhận phục hồi.
- So sánh baseline mới với baseline hiện tại trước khi promote.
- Ghi version, training window, timezone, feature và người/phần mềm phê duyệt.
- Có thể rollback về baseline trước hoặc ngưỡng tĩnh.
- Cảnh báo khi baseline quá cũ, số mẫu giảm hoặc phân phối đầu vào thay đổi.

Với change point đã được xác nhận là thay đổi hợp lệ (ví dụ traffic tăng do sản phẩm mới), owner có thể phê duyệt học lại từ một thời điểm xác định. Không tự động hấp thụ mọi đỉnh lớn vào baseline. Cần xem incident, SLO và dữ liệu người dùng trước khi coi thay đổi là bình thường.

## 13. Các lỗi thiết kế thường gặp

- **Dùng một ngưỡng cho mọi giờ:** không phản ánh chu kỳ tự nhiên. Tạo baseline theo time-slot có đủ dữ liệu.
- **So sánh với cùng thời điểm hôm qua:** thứ Hai và Chủ nhật có thể rất khác. Dùng cùng thứ trong tuần hoặc calendar class phù hợp.
- **Dùng một tuần lịch sử duy nhất:** một incident hoặc ngày lễ làm lệch baseline. Dùng nhiều tuần và thống kê robust.
- **Trộn timezone hoặc bỏ qua DST:** baseline sai slot. Lưu UTC và chuyển bằng timezone IANA.
- **Học từ chính incident:** mô hình hấp thụ lỗi thành bình thường. Loại khoảng sự cố đã xác nhận khỏi tập học và giữ audit.
- **Chỉ nhìn anomaly, bỏ SLO:** lỗi nghiêm trọng nhưng phù hợp baseline vẫn không được page. Giữ SLO/burn-rate alert độc lập.
- **Không có minimum sample:** tỷ lệ trên ít request tạo false positive. Dùng traffic floor và synthetic probe.
- **Coi missing data là bình thường:** mất telemetry bị hiểu thành phục hồi. Có alert riêng cho datasource, exporter và baseline freshness.
- **Dùng mô hình quá phức tạp:** khó giải thích và khó rollback. Bắt đầu bằng baseline đơn giản, tăng độ phức tạp khi có bằng chứng.
- **Tự động cập nhật không có kiểm soát:** threshold trôi theo lỗi. Version hóa, shadow test và phê duyệt promote.
- **Chỉ tối ưu giảm page:** giảm nhiễu nhưng tăng missed incident. Theo dõi recall, detection delay và SLO.

## 14. Checklist trước khi đưa seasonal alert vào vận hành

- [ ] Xác định metric, đơn vị, chu kỳ và mục đích phát hiện.
- [ ] Phân biệt mùa vụ, trend, cycle, noise và change point.
- [ ] Timestamp lưu UTC; time-slot tạo theo timezone IANA và lịch phù hợp.
- [ ] Có xử lý ngày nghỉ, DST, lịch batch và sự kiện đặc biệt.
- [ ] Dữ liệu lịch sử đủ số chu kỳ và có cờ chất lượng/incident.
- [ ] Baseline theo cùng thứ/giờ hoặc calendar class, không trộn slot không tương đương.
- [ ] Có sample count, percentile/MAD và fallback khi dữ liệu thưa.
- [ ] Ngưỡng thích nghi có floor/ceiling và guardrail SLO.
- [ ] Traffic thấp có minimum sample hoặc synthetic probe.
- [ ] Missing data và baseline stale có cảnh báo riêng.
- [ ] Đã test holdout, incident lịch sử, DST, holiday và change point.
- [ ] Đã chạy shadow mode và review false positive/missed incident.
- [ ] Baseline được version hóa, có lịch cập nhật và rollback.
- [ ] Alert có owner, runbook, dashboard và thông tin baseline trong annotation.
- [ ] Có theo dõi chất lượng mô hình sau triển khai và review định kỳ.

Nhận diện mùa vụ giúp hệ thống hiểu rằng “bình thường” phụ thuộc vào thời điểm, lịch và bối cảnh của dịch vụ. Khi baseline dùng đúng time-slot, timezone được chuẩn hóa, dữ liệu đủ đại diện và SLO vẫn là guardrail độc lập, ngưỡng thích nghi có thể giảm cảnh báo nhiễu mà không biến những giờ cao điểm hoặc sự cố kéo dài thành điều được coi là bình thường.
