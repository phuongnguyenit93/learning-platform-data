# Phân biệt bất thường thống kê với vấn đề cần hành động

Trong **DEVOPS_ALERTING_STRATEGY**, ngưỡng thích nghi (adaptive threshold) giúp nhận ra khi một tín hiệu lệch khỏi hành vi bình thường của dịch vụ. Tuy nhiên, một điểm dữ liệu bất thường không tự động là sự cố cần page. Lưu lượng tăng do chiến dịch hợp lệ, batch job theo lịch hoặc một đợt triển khai có thể tạo ra biến động thống kê nhưng không làm người dùng gặp vấn đề. Ngược lại, một dịch vụ có thể vi phạm SLO dù metric vẫn nằm trong khoảng lịch sử thường thấy.

Thiết kế cảnh báo tốt cần tách hai câu hỏi:

1. **Có điều gì khác thường so với baseline không?** Đây là câu hỏi phát hiện bất thường thống kê.
2. **Sự khác thường đó có gây rủi ro hoặc cần một người thực hiện hành động cụ thể không?** Đây là câu hỏi về tính hành động (actionability).

Adaptive threshold là một nguồn tín hiệu. Để quyết định phát notification, cần kết hợp độ lớn và thời gian của sai lệch với chất lượng dữ liệu, tác động người dùng, SLI/SLO, mức độ khẩn cấp và khả năng can thiệp. Không biến mọi anomaly thành page; cũng không bỏ qua vi phạm SLO chỉ vì mô hình chưa coi đó là bất thường.

## 1. Bất thường thống kê và vấn đề vận hành khác nhau thế nào?

**Bất thường thống kê** là quan sát khác đáng kể so với một mô hình hoặc baseline mô tả hành vi kỳ vọng. **Vấn đề vận hành cần hành động** là tình trạng có tác động, rủi ro hoặc nghĩa vụ phản ứng mà một người/đội có thể xử lý.

| Tình huống | Bất thường thống kê? | Cần hành động? | Cách xử lý gợi ý |
|---|---|---|---|
| Traffic tăng gấp ba trong chiến dịch đã lên lịch, error rate và latency vẫn trong SLO | Có thể có | Thường không cần page | Ghi nhận, cập nhật baseline theo sự kiện và theo dõi capacity |
| CPU tăng cao trong vài phút nhưng request success, latency và headroom vẫn ổn | Có thể có | Chưa chắc | Dashboard hoặc warning nếu cần điều tra xu hướng |
| Error rate tăng nhẹ nhưng vượt SLO và burn rate cao | Có thể không quá bất thường so với lịch sử | Có | Page theo SLO policy dù anomaly score thấp |
| Metric giảm về 0 vì scrape target mất | Có thể bị mô hình coi là bất thường hoặc bình thường tùy dữ liệu | Có | Phát hiện telemetry missing; không kết luận dịch vụ khỏe |
| Queue age tăng đều, vượt deadline nghiệp vụ dù queue depth không cao | Có thể không | Có | Cảnh báo theo ngưỡng nghiệp vụ và tuổi message |
| Một vùng có latency tăng theo mùa, vẫn trong mục tiêu và có đủ capacity | Có thể có nếu baseline không xét mùa vụ | Thường không | Cải thiện baseline/seasonality, không page chỉ vì score |

Điểm quan trọng: anomaly detection trả lời “khác thường đến mức nào”, còn alert policy phải trả lời “ai cần làm gì, trong bao lâu và vì sao”.

## 2. Bắt đầu từ tín hiệu có ý nghĩa vận hành

Không nên áp dụng adaptive threshold cho mọi metric chỉ vì có thể tính được baseline. Chọn tín hiệu liên quan tới mục tiêu dịch vụ và quyết định vận hành:

- **User-facing SLI:** request success/error ratio, latency percentile, availability, synthetic transaction success.
- **Business outcome:** thanh toán thành công, đơn hàng hoàn tất, giao dịch được xử lý đúng hạn.
- **Saturation:** connection pool, worker concurrency, queue age, CPU/memory headroom, quota usage.
- **Dependency health:** timeout, retry ratio, upstream errors, circuit breaker state.
- **Data freshness/correctness:** replication lag, thời gian dữ liệu cũ nhất, số bản ghi lỗi hoặc đối soát thất bại.

Metric kỹ thuật có thể giúp dự báo rủi ro, nhưng nên gắn với tác động hoặc hành động cụ thể. Ví dụ, CPU 90% là một quan sát; “CPU 90% kéo dài, request latency đang tăng và headroom không đủ cho đợt traffic tiếp theo” giải thích rõ hơn vì sao người trực cần can thiệp.

Trước khi xây mô hình, xác định:

1. Đơn vị đo và ý nghĩa của metric.
2. Phạm vi labels: service, environment, region, operation hoặc dependency.
3. Chu kỳ thu thập, độ trễ và tỷ lệ missing data.
4. SLI/SLO hoặc giới hạn vận hành liên quan.
5. Người sở hữu tín hiệu và hành động có thể thực hiện khi vượt ngưỡng.

Nếu không có owner hoặc không có hành động cụ thể, tín hiệu thường phù hợp với dashboard, phân tích xu hướng hoặc ticket cải thiện hơn là page trực.

## 3. Xây dựng baseline đúng trước khi tìm anomaly

Baseline là mô tả hành vi kỳ vọng trong điều kiện bình thường. Một baseline kém sẽ tạo anomaly sai, dù thuật toán tính toán chính xác.

Các yếu tố cần xét:

- **Seasonality:** lưu lượng và latency có chu kỳ theo giờ trong ngày, ngày trong tuần, cuối tháng hoặc mùa cao điểm không?
- **Trend:** traffic hoặc dung lượng tăng dần theo thời gian có làm baseline cũ mất hiệu lực không?
- **Deployment/change:** release, migration, thay đổi cấu hình hoặc chiến dịch có làm phân phối metric thay đổi không?
- **Traffic mix:** tỷ lệ request theo endpoint, tenant, region hoặc loại giao dịch có thay đổi không?
- **Operating mode:** hệ thống đang chạy bình thường, batch window, failover hay maintenance?
- **Data quality:** scrape gap, duplicate samples, counter reset hoặc instrumentation change có làm sai baseline không?

Không trộn dữ liệu production và staging, region có đặc tính khác nhau hoặc endpoint có traffic profile khác nhau vào cùng một baseline nếu chúng không cùng phân phối. Có thể cần baseline riêng theo `service`, `region`, `operation` hoặc time-of-week, nhưng cần kiểm soát số nhóm để tránh dữ liệu quá ít.

### Ví dụ mùa vụ

Giả sử API tìm kiếm thường có traffic cao vào 9 giờ sáng ngày làm việc. So sánh traffic 9 giờ sáng với trung bình của cả đêm sẽ luôn tạo anomaly giả. Baseline phù hợp hơn là so sánh với các khoảng thời gian tương ứng trong những ngày làm việc gần đây, đồng thời xem xét chiến dịch và thay đổi sản phẩm đã biết.

Baseline cần cập nhật có kiểm soát. Không tự động học từ mọi dữ liệu mới khi hệ thống có thể đang bị lỗi; nếu anomaly kéo dài được đưa vào baseline, mô hình sẽ dần coi trạng thái lỗi là bình thường.

## 4. Một số cách phát hiện bất thường

Không có một thuật toán tốt nhất cho mọi metric. Chọn phương pháp theo phân phối dữ liệu, seasonality, độ trễ và khả năng giải thích.

| Phương pháp | Ý tưởng | Phù hợp khi | Hạn chế |
|---|---|---|---|
| Static threshold | So sánh với một ngưỡng cố định | Có giới hạn kỹ thuật/nghiệp vụ rõ như SLO, quota hoặc capacity | Có thể không thích nghi với traffic và mùa vụ |
| Rolling mean/stddev | So sánh với trung bình và độ lệch chuẩn của cửa sổ gần đây | Metric tương đối ổn định, phân phối gần đối xứng | Nhạy với outlier và trend; giả định phân phối có thể không đúng |
| Median và MAD | Dùng median cùng median absolute deviation để giảm ảnh hưởng outlier | Dữ liệu lệch hoặc có spike lẻ tẻ | Cần xử lý MAD bằng 0 và mẫu nhỏ |
| Percentile band | So sánh với dải percentile lịch sử tương ứng | Metric có phân phối không chuẩn và đủ dữ liệu | Cần đủ mẫu, seasonality và cách chọn cửa sổ nhất quán |
| EWMA | Làm mượt tín hiệu, nhấn mạnh quan sát gần đây | Muốn phát hiện thay đổi kéo dài nhưng giảm nhiễu ngắn | Phụ thuộc hệ số làm mượt và vẫn có thể trễ |
| Forecast/seasonal model | Dự báo giá trị kỳ vọng theo chu kỳ và trend | Có mùa vụ rõ và lịch sử đủ dài | Khó giải thích, nhạy với thay đổi chế độ và dữ liệu bất thường |

### Robust z-score với median và MAD

Với một cửa sổ baseline, có thể tính:

\[
MAD = median(|x_i - median(x)|)
\]

Robust z-score thường dùng:

\[
z_{robust} = 0.6745 \times \frac{x - median(x)}{MAD}
\]

Giá trị tuyệt đối lớn cho biết quan sát lệch khỏi median nhiều lần độ lệch tuyệt đối trung vị. Hệ số 0.6745 dùng để hiệu chỉnh theo phân phối chuẩn trong điều kiện phù hợp; nó không làm cho mọi metric trở thành phân phối chuẩn.

Nếu `MAD=0`, không chia trực tiếp cho 0. Cần dùng floor phù hợp với độ phân giải metric, phương pháp percentile hoặc quy tắc khác. Không diễn giải robust z-score như xác suất sự cố; nó chỉ là điểm lệch theo cách chuẩn hóa đã chọn.

### Percentile band theo mùa vụ

Với metric có mùa vụ, có thể so sánh giá trị hiện tại với percentile lịch sử ở cùng khung giờ/ngày trong tuần. Ví dụ, so traffic 10:00 thứ Ba với các khoảng 10:00 của những ngày thứ Ba gần đây thay vì so với trung bình toàn tuần.

Phải có đủ số mẫu và loại bỏ các giai đoạn incident đã biết hoặc gắn nhãn chúng. Nếu không, percentile band có thể bị mở rộng bởi các đợt lỗi trước đó.

## 5. Vì sao anomaly score cao chưa chắc cần page?

Một anomaly score cao chỉ nói rằng mô hình thấy điều gì đó khác thường. Để trở thành vấn đề cần hành động, cần xem:

- **Impact:** người dùng, giao dịch hoặc SLO có bị ảnh hưởng không?
- **Magnitude:** độ lệch có đủ lớn để gây hậu quả không?
- **Duration:** kéo dài đủ lâu hay chỉ là một spike đơn lẻ?
- **Confidence:** có đủ mẫu và dữ liệu đáng tin cậy không?
- **Urgency:** nếu chờ thêm, hậu quả có tăng nhanh không?
- **Actionability:** có đội sở hữu và hành động cụ thể nào có thể giảm rủi ro không?

Ví dụ, số lần đăng nhập tăng đột biến có thể là một chiến dịch hợp lệ. Nếu authentication success vẫn bình thường, capacity còn đủ và không có tín hiệu abuse, anomaly có thể chỉ cần dashboard hoặc ticket phân tích. Ngược lại, error rate tăng vừa phải nhưng vượt SLO trong một luồng thanh toán có thể cần page ngay.

## 6. Kết hợp anomaly với SLI/SLO và ngưỡng nghiệp vụ

Adaptive threshold nên bổ trợ các ngưỡng có ý nghĩa cam kết, không thay thế chúng.

| Tín hiệu | Vai trò của static/SLO threshold | Vai trò của adaptive threshold |
|---|---|---|
| Availability/error ratio | Xác định giới hạn chất lượng đã cam kết | Phát hiện suy giảm sớm so với baseline trước khi chạm ngưỡng |
| Latency | Xác định request chậm không chấp nhận được | Nhận ra latency tăng khác thường trong giờ thấp điểm hoặc một endpoint cụ thể |
| Traffic | Giới hạn capacity, rate hoặc quota | Nhận diện spike/drop bất thường theo seasonality |
| Queue age | Bảo đảm deadline xử lý nghiệp vụ | Phát hiện queue aging nhanh bất thường so với nhịp bình thường |
| CPU/memory | Giới hạn tài nguyên hoặc nguy cơ cạn capacity | Phát hiện xu hướng tiêu thụ tăng nhanh so với baseline |

Nếu SLO bị vi phạm, phải phát cảnh báo theo policy kể cả khi anomaly detector không kích hoạt. Nếu anomaly detector kích hoạt nhưng SLI vẫn khỏe, có thể phát event/warning để điều tra mà không page, trừ khi đó là tín hiệu dự báo rủi ro nghiêm trọng đã được định nghĩa.

### Ví dụ: latency khác thường nhưng vẫn trong SLO

Latency p99 tăng từ 120 ms lên 260 ms, trong khi SLO giới hạn 500 ms. Mô hình có thể đánh dấu anomaly vì mức tăng khác baseline. Nếu error rate, user journey và capacity vẫn ổn, phát cảnh báo mức thấp hoặc ghi nhận để theo dõi.

### Ví dụ: vi phạm SLO nhưng không phải anomaly thống kê

Một endpoint luôn có latency cao vào cuối ngày do traffic mix, nên baseline thích nghi đã học được mức đó. Nếu latency vẫn vượt SLO 500 ms, đây vẫn là vấn đề cần hành động. Baseline không được hợp thức hóa một mức chất lượng không đạt cam kết.

## 7. Kiểm tra chất lượng dữ liệu trước khi tin anomaly

Mô hình chỉ đáng tin khi dữ liệu đầu vào đủ chất lượng. Trước khi phát alert, kiểm tra:

- Có đủ sample trong cửa sổ hiện tại và baseline không?
- Metric có bị scrape gap, delayed ingestion hoặc duplicate không?
- Counter có reset sau restart không?
- Labels có thay đổi sau deploy hoặc instrumentation update không?
- Traffic thấp có làm tỷ lệ dao động mạnh do mẫu số nhỏ không?
- Mẫu số bằng 0 hoặc vector rỗng có bị diễn giải sai thành 0 không?
- Có thay đổi hợp lệ như batch, campaign hoặc maintenance không?

Phân biệt ba trạng thái:

1. **Healthy/normal:** dữ liệu đầy đủ và tín hiệu trong phạm vi chấp nhận.
2. **Anomalous:** dữ liệu hợp lệ nhưng khác baseline.
3. **Unknown/no data:** thiếu dữ liệu hoặc chất lượng không đủ để kết luận.

Không gán trạng thái Unknown thành Healthy. Tạo alert riêng cho telemetry missing hoặc model evaluation failure, với owner chịu trách nhiệm cho pipeline quan sát.

## 8. Chống false positive và false negative

### False positive

False positive xảy ra khi detector báo anomaly nhưng không có vấn đề cần xử lý. Nguyên nhân phổ biến:

- Baseline không xét seasonality hoặc ngày nghỉ.
- Traffic thấp làm tỷ lệ biến động lớn.
- Deploy hoặc chiến dịch hợp lệ tạo thay đổi phân phối.
- Nhiều series được kiểm tra độc lập khiến xác suất có ít nhất một cảnh báo sai tăng.
- Cửa sổ quá ngắn hoặc ngưỡng score quá nhạy.
- Dữ liệu thiếu hoặc counter reset bị coi là spike.

Biện pháp giảm:

- Dùng minimum sample/traffic threshold.
- So sánh cùng time-of-week hoặc seasonality phù hợp.
- Yêu cầu sai lệch kéo dài hoặc xuất hiện ở nhiều tín hiệu liên quan.
- Dùng ngưỡng riêng cho warning và page.
- Kết hợp anomaly với user SLI, saturation hoặc business outcome.
- Theo dõi precision và phản hồi của on-call, không chỉ số lượng anomaly.

### False negative

False negative xảy ra khi có vấn đề nhưng detector không báo. Nguyên nhân:

- Baseline bị nhiễm bởi dữ liệu incident trước đó.
- Mô hình học quá nhanh và coi lỗi kéo dài là bình thường.
- Một sự cố bắt đầu từ mức thấp nhưng tăng dần dưới ngưỡng score.
- SLO bị vi phạm nhưng vẫn nằm trong baseline lịch sử.
- Một số tenant/region nhỏ bị ảnh hưởng nhưng bị che bởi metric tổng hợp.

Biện pháp giảm:

- Giữ các static SLO/business guardrail độc lập.
- Đóng băng hoặc đánh dấu dữ liệu baseline trong incident/maintenance đã biết.
- Theo dõi theo region/operation/tenant group phù hợp thay vì chỉ tổng toàn hệ thống.
- Rà soát incident không được detector phát hiện và cập nhật feature/baseline.
- Có kiểm tra synthetic độc lập với mô hình thống kê.

## 9. Từ anomaly event tới alert có thể hành động

Không nên gửi mọi anomaly event thẳng tới pager. Có thể chia thành các lớp:

| Lớp | Điều kiện | Kênh phù hợp | Hành động mong đợi |
|---|---|---|---|
| Observation | Khác baseline nhẹ hoặc score cao nhưng không có impact | Dashboard/event stream | Theo dõi, phân tích xu hướng |
| Warning | Sai lệch đủ tin cậy, kéo dài hoặc có rủi ro capacity nhưng chưa vi phạm SLO | Ticket/chat theo giờ trực | Kiểm tra baseline, workload và thay đổi gần đây |
| Page | Có user impact, SLO burn, deadline nghiệp vụ hoặc rủi ro sắp xảy ra nghiêm trọng | On-call page | Xác minh, giảm thiểu và cập nhật incident |
| Data quality alert | Thiếu sample, model không chạy hoặc baseline không hợp lệ | Đội observability/platform | Khôi phục telemetry/model trước khi kết luận sức khỏe |

Mỗi alert page cần nêu rõ:

- Metric và scope đang bất thường.
- Baseline/dải kỳ vọng và giá trị hiện tại.
- Độ lệch, cửa sổ thời gian và số mẫu.
- User SLI/SLO hoặc capacity signal liên quan.
- Mức severity, owner, dashboard và runbook.
- Hành động đầu tiên hoặc điều cần xác minh.

Không chỉ gửi một con số `anomaly_score=8.7`. Người trực cần biết metric nào lệch, so với baseline nào, trong điều kiện nào và vì sao cần phản ứng.

## 10. Ví dụ Prometheus: kết hợp baseline và guardrail

Prometheus thường dùng cho ngưỡng cố định, recording rules và alert conditions. Adaptive baseline có thể được tính ở pipeline riêng hoặc recording rule được cập nhật từ hệ thống mô hình. Ví dụ dưới đây giả định đã có series baseline được xuất ra Prometheus:

```promql
http_request_duration_seconds:p99:rate5m
>
http_request_duration_seconds:p99:adaptive_upper_bound
```

Điều kiện trên phát hiện p99 vượt dải baseline thích nghi. Trước khi page, nên thêm điều kiện traffic đủ lớn và kết hợp SLI/SLO hoặc duration. Ví dụ khái niệm:

```promql
(
  http_request_duration_seconds:p99:rate5m
  >
  http_request_duration_seconds:p99:adaptive_upper_bound
)
and on (service, region)
(
  rate(http_requests_total[5m]) > 1
)
```

Ngưỡng `> 1 request/second` chỉ là ví dụ về minimum traffic; phải hiệu chỉnh theo service. Cần bảo đảm hai vế có labels tương thích và baseline series không stale. PromQL không tự xây một seasonal model đầy đủ chỉ bằng cách đặt tên recording rule; pipeline tạo baseline cần được quản lý, kiểm thử và giám sát riêng.

Một static guardrail độc lập có thể phát page khi error ratio vượt SLO threshold:

```promql
(
  sum by (service, region) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (service, region) (rate(http_requests_total[5m]))
) > 0.05
```

Ví dụ dùng ngưỡng 5% để minh họa. Thực tế cần cùng bộ lọc cho numerator/denominator, minimum request volume, định nghĩa lỗi theo SLI và cửa sổ phù hợp. Guardrail SLO phải được hiệu chỉnh theo mục tiêu dịch vụ, không lấy ngưỡng ví dụ làm mặc định chung.

## 11. Cửa sổ thời gian, persistence và hysteresis

Một điểm bất thường đơn lẻ thường không đủ để page. Có thể dùng:

- **Persistence:** yêu cầu điều kiện tồn tại liên tục hoặc trong một tỷ lệ thời gian nhất định.
- **Multi-window confirmation:** xác nhận ở cửa sổ ngắn và dài để vừa phát hiện nhanh vừa giảm nhiễu.
- **Hysteresis:** dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau để tránh firing/resolved liên tục.
- **Cooldown:** giới hạn tần suất notification sau khi một sự kiện đã được thông báo.
- **Minimum sample:** yêu cầu đủ số quan sát hoặc request trước khi đánh giá tỷ lệ.

Ví dụ, warning khi p99 vượt adaptive upper band liên tục 10 phút; page khi đồng thời error budget burn cao hoặc user journey thất bại. Khi phục hồi, chỉ resolved sau khi metric trở lại vùng bình thường đủ lâu và dữ liệu telemetry hợp lệ.

Không dùng persistence quá dài cho sự cố cần phản ứng tức thời. Nếu một giao dịch cốt lõi đang lỗi diện rộng, SLO policy có thể yêu cầu page nhanh hơn anomaly confirmation.

## 12. Nhiều phép kiểm định và nguy cơ alert flood

Khi kiểm tra hàng nghìn series mỗi phút, dù mỗi phép kiểm định có false-positive rate thấp, vẫn có thể xuất hiện nhiều anomaly giả. Ví dụ, nếu kiểm tra độc lập 1.000 series với tỷ lệ false positive 1% mỗi series, số cảnh báo sai kỳ vọng có thể xấp xỉ 10 trong một chu kỳ. Các series thực tế thường có tương quan nên đây chỉ là minh họa, nhưng vấn đề multiple comparisons vẫn cần được xem xét.

Biện pháp kiểm soát:

- Phân cấp detector: phát hiện ở cấp service/region trước, drill down vào instance khi cần.
- Grouping theo service, operation hoặc dependency để tránh page từng series.
- Chỉ page khi anomaly gắn với impact hoặc rủi ro có hành động.
- Đánh giá false discovery rate hoặc precision trên tập dữ liệu được gắn nhãn nếu có.
- Giới hạn số alert mới theo service và dùng event aggregation cho tín hiệu không khẩn cấp.
- Không bỏ các series nhỏ một cách mù quáng; kiểm tra các tenant/region có tầm quan trọng riêng.

## 13. Kiểm soát việc mô hình học từ dữ liệu sự cố

Adaptive threshold có thể trở nên nguy hiểm nếu tự động cập nhật baseline trong lúc hệ thống đang suy giảm. Cần có cơ chế quản trị:

- Gắn nhãn incident, maintenance, deployment và campaign vào dữ liệu.
- Loại trừ hoặc giảm trọng số các cửa sổ bị ảnh hưởng khi huấn luyện baseline.
- Có giới hạn tốc độ thay đổi baseline để ngăn mô hình trôi theo lỗi.
- Lưu phiên bản baseline/model và thời điểm thay đổi để audit.
- So sánh model mới với model hiện tại ở chế độ shadow trước khi dùng cho paging.
- Có khả năng rollback baseline nếu false positive/negative tăng.
- Theo dõi model drift và chất lượng dữ liệu đầu vào.

Không để một model tự động nâng ngưỡng vô hạn chỉ vì metric liên tục xấu đi. Với SLO hoặc giới hạn nghiệp vụ, static guardrail vẫn phải tồn tại độc lập.

## 14. Ví dụ quyết định: CPU bất thường nhưng chưa cần page

Một dịch vụ xử lý batch có CPU tăng từ baseline 35% lên 85% trong 12 phút. Detector đánh dấu anomaly mạnh:

1. Kiểm tra lịch batch: đây là khung xử lý đã được lên lịch hay không.
2. Kiểm tra queue age và thời gian hoàn thành: có vượt deadline nghiệp vụ không?
3. Kiểm tra user-facing SLI: request interactive có tăng latency hoặc error không?
4. Kiểm tra capacity: CPU có còn headroom, memory/IO có bị saturation không?
5. Kiểm tra xu hướng: CPU có giảm sau khi batch hoàn thành hay tiếp tục tăng?

Nếu batch đúng lịch, queue vẫn xử lý đúng hạn, interactive SLI bình thường và headroom đủ, anomaly có thể được ghi nhận hoặc tạo warning. Nếu CPU cao làm queue age vượt deadline hoặc API interactive timeout, đó là vấn đề cần hành động; page đội sở hữu service theo severity.

## 15. Ví dụ quyết định: SLO vi phạm dù detector không thấy anomaly

Một API có baseline error rate thường dao động 4–6% do traffic mix lịch sử. Adaptive model coi 5,5% là bình thường. Tuy nhiên, SLO định nghĩa error rate tối đa 1%:

- Static SLO guardrail phát hiện vi phạm.
- Burn rate cho biết error budget đang bị tiêu thụ nhanh.
- Service alert page đội trực theo policy.
- Anomaly detector có thể không phát event, nhưng không được chặn hoặc làm giảm severity của SLO alert.

Sau incident, cần xem lại baseline: có thể lịch sử đã chứa nhiều giai đoạn chất lượng kém. Không nâng baseline để hợp thức hóa mức lỗi vượt cam kết.

## 16. Checklist thiết kế alert từ anomaly

Trước khi đưa detector vào production paging:

- [ ] Metric có ý nghĩa vận hành và có owner rõ ràng.
- [ ] Baseline xét seasonality, trend, traffic mix và operating mode.
- [ ] Incident/maintenance data không làm nhiễm baseline.
- [ ] Có đủ sample và kiểm tra data quality/no-data.
- [ ] Phương pháp thống kê phù hợp phân phối metric và có giới hạn rõ.
- [ ] Anomaly score không bị diễn giải thành xác suất incident nếu chưa hiệu chuẩn.
- [ ] Có static SLO/business guardrail độc lập.
- [ ] Alert policy xét impact, magnitude, duration, confidence, urgency và actionability.
- [ ] Có phân cấp observation, warning, page và data-quality alert.
- [ ] Có persistence/hysteresis phù hợp, không trì hoãn page quan trọng.
- [ ] Có grouping và giới hạn alert flood khi kiểm tra nhiều series.
- [ ] Notification nêu baseline, giá trị hiện tại, scope, SLO impact, owner và runbook.
- [ ] Có shadow mode, review false positive/negative và rollback model.
- [ ] Có synthetic checks hoặc tín hiệu độc lập để phát hiện blind spot.

## 17. Đo chất lượng phát hiện và tính hành động

Đánh giá mô hình và alert policy bằng cả chỉ số thống kê lẫn kết quả vận hành:

- **Precision:** trong các anomaly được phát, tỷ lệ nào thực sự đáng điều tra hoặc có tác động?
- **Recall:** trong các incident đã biết, detector phát hiện được bao nhiêu?
- **False alerts per service/week:** số cảnh báo không cần hành động theo dịch vụ.
- **Detection delay:** thời gian từ khi tín hiệu bắt đầu lệch tới khi event/alert được tạo.
- **Actionable page ratio:** tỷ lệ page dẫn tới hành động cụ thể hoặc phát hiện sự cố thật.
- **SLO miss without anomaly:** số lần SLO vi phạm nhưng anomaly detector không phát hiện.
- **Baseline drift:** mức thay đổi baseline và số lần cần rollback/điều chỉnh.
- **On-call feedback:** phản hồi về độ rõ ràng, mức độ hữu ích và hành động tiếp theo.

Không tối ưu precision bằng cách tăng ngưỡng đến mức bỏ lỡ incident. Cũng không tối ưu recall bằng cách page mọi thay đổi nhỏ. Chọn trade-off theo mức độ nghiêm trọng của false negative và chi phí gián đoạn do false positive.

## 18. Quy trình ra quyết định cuối cùng

Khi adaptive detector báo một metric bất thường:

1. Xác minh dữ liệu hiện tại và baseline có hợp lệ không.
2. Xác định anomaly thuộc service, region, operation hay dependency nào.
3. Đánh giá độ lệch, số mẫu, thời gian kéo dài và seasonality.
4. Kiểm tra user SLI/SLO, business outcome, capacity và dependency health.
5. Xác định có hành động cụ thể, owner và deadline hay không.
6. Chọn observation, warning, page hoặc data-quality alert.
7. Ghi baseline/model version và bằng chứng trong notification.
8. Sau sự kiện, review quyết định và cập nhật baseline có kiểm soát.

Bất thường thống kê là tín hiệu để đặt câu hỏi, không phải kết luận sự cố. Một vấn đề cần hành động được xác định bằng tác động, rủi ro và khả năng can thiệp. Khi adaptive threshold bổ trợ SLO guardrail, dữ liệu được kiểm tra chất lượng và notification nêu rõ người nhận cần làm gì, đội trực có thể giảm nhiễu mà vẫn phát hiện những vấn đề quan trọng đối với người dùng.
