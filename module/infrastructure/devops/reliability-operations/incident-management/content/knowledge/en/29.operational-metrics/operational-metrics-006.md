# Sử dụng phân bố và phân vị thay vì chỉ nhìn giá trị trung bình

Giá trị trung bình giúp tóm tắt một tập dữ liệu, nhưng thường che khuất những trải nghiệm tệ nhất mà người dùng hoặc hệ thống phải chịu. Một service có latency trung bình thấp vẫn có thể có một nhóm request chậm nhiều giây; queue có thời gian chờ trung bình chấp nhận được nhưng một số job bị mắc kẹt rất lâu; thời gian xử lý incident trung bình giảm nhưng các incident nghiêm trọng vẫn kéo dài. Khi vận hành dịch vụ, cần nhìn cả phân bố, các phân vị và số lượng quan sát để hiểu độ biến thiên, tail và nhóm bị ảnh hưởng.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn sử dụng phân bố và phân vị thay vì chỉ nhìn giá trị trung bình khi đo lường vận hành và ứng phó incident. Nội dung gồm mean, median, p50/p90/p95/p99; histogram và bucket; tail latency; sample size và độ tin cậy; phân nhóm theo service/route/region/tenant; lỗi khi tổng hợp quantile; SLI/SLO và alerting; phân bố của queue/job/incident-response durations; instrumentation, PromQL/SQL, dashboard, kiểm thử và diễn giải số liệu trong incident.

> **Nguyên tắc:** Một con số trung bình không mô tả được mọi trải nghiệm. Hãy xem phân bố, phân vị, sample count, time window và từng nhóm có ý nghĩa. Tính quantile trên tập quan sát phù hợp hoặc histogram đã tổng hợp đúng; không lấy trung bình các quantile riêng lẻ. Luôn ghi rõ đơn vị, mẫu số, nguồn dữ liệu và giới hạn đo lường.

Các số liệu, ngưỡng và truy vấn trong bài là ví dụ đào tạo. Chúng không thay thế SLI/SLO, metric definition, alert policy, telemetry architecture hay incident process của tổ chức. Chọn percentile và window theo hành vi workload, volume và mục tiêu dịch vụ thực tế.

## 1. Vì sao chỉ nhìn trung bình là chưa đủ?

Mean là tổng các giá trị chia cho số quan sát. Nó hữu ích để biết mức tiêu thụ hoặc xu hướng tổng thể, nhưng nhạy với giá trị cực lớn và không cho biết các quan sát phân bố ra sao.

Ví dụ, một API có 100 request trong một cửa sổ:

- 92 request hoàn thành trong 100 ms;
- 5 request hoàn thành trong 200 ms;
- 3 request hoàn thành trong 5.000 ms.

Latency trung bình là 252 ms. Nếu dashboard chỉ hiển thị mean, người xem có thể kết luận API đang ở khoảng 252 ms. Nhưng 92% request chỉ mất 100 ms, trong khi 3% request mất tới 5 giây. Một nhóm người dùng đang có trải nghiệm rất tệ mà mean không chỉ ra rõ.

Mean vẫn có giá trị cho capacity planning, tổng workload hoặc chi phí trung bình. Nó không nên là chỉ số duy nhất để đánh giá latency, queue wait, job duration hay incident response.

## 2. Phân bố là gì?

Phân bố mô tả các giá trị xuất hiện với tần suất hoặc xác suất như thế nào. Thay vì chỉ hỏi “latency trung bình là bao nhiêu?”, ta hỏi:

- Có bao nhiêu request trong mỗi khoảng latency?
- Phần lớn request nằm trong vùng nào?
- Đuôi phân bố kéo dài tới đâu?
- Có nhiều nhóm hoặc mode khác nhau không?
- Phân bố thay đổi thế nào theo thời gian hoặc theo region?

Các hình dạng thường gặp:

| Hình dạng | Đặc điểm | Ví dụ vận hành |
|---|---|---|
| **Gần đối xứng** | Giá trị tập trung quanh trung tâm, hai phía tương đối cân | Thời gian xử lý một tác vụ đồng nhất |
| **Lệch phải** | Nhiều giá trị nhỏ, một số giá trị rất lớn | API latency, queue wait |
| **Hai đỉnh/nhiều đỉnh** | Có nhiều nhóm hành vi khác nhau | Cache hit và cache miss |
| **Có đuôi dài** | Một số ít quan sát cực chậm/kéo dài | Slow query, retry, stuck job |
| **Bimodal theo cohort** | Hai nhóm có hiệu năng khác nhau | Một region khỏe, một region suy giảm |

Phân bố giúp phát hiện cấu trúc dữ liệu mà một giá trị trung tâm không thể hiện.

## 3. Mean, median và percentile

| Chỉ số | Ý nghĩa | Khi hữu ích |
|---|---|---|
| **Mean** | Trung bình cộng | Tổng hợp mức tiêu thụ hoặc xu hướng tổng thể |
| **Median / p50** | 50% quan sát ở dưới hoặc bằng giá trị này theo định nghĩa quantile | Mô tả trải nghiệm điển hình, ít nhạy với outlier |
| **p90** | Ngưỡng mà khoảng 90% quan sát nằm ở dưới hoặc bằng | Theo dõi nhóm chậm hơn phần lớn |
| **p95** | Ngưỡng mà khoảng 95% quan sát nằm ở dưới hoặc bằng | Theo dõi tail phổ biến trong SLI latency |
| **p99** | Ngưỡng mà khoảng 99% quan sát nằm ở dưới hoặc bằng | Theo dõi tail nặng hơn, cần volume đủ lớn |
| **Min / Max** | Giá trị nhỏ nhất/lớn nhất trong mẫu | Kiểm tra biên, nhưng nhạy với một quan sát bất thường |

Median không phải mean. p95 không có nghĩa 95% request có cùng latency; nó là một ngưỡng phân vị của tập quan sát trong một cửa sổ và một nhóm xác định.

Không có percentile “tốt nhất” cho mọi metric. Chọn phân vị dựa trên user journey, SLO, volume, cost và khả năng hành động.

## 4. Ví dụ tính phân vị từ một tập quan sát

Giả sử có 100 request được sắp xếp tăng dần theo latency:

| Vị trí trong mẫu đã sắp xếp | Số request | Latency |
|---|---:|---:|
| 1–92 | 92 | 100 ms |
| 93–97 | 5 | 200 ms |
| 98–100 | 3 | 5.000 ms |

Với quy ước nearest-rank dùng trong ví dụ:

- p50 là quan sát thứ 50: 100 ms;
- p90 là quan sát thứ 90: 100 ms;
- p95 là quan sát thứ 95: 200 ms;
- p99 là quan sát thứ 99: 5.000 ms;
- Mean là 252 ms.

Mean cho thấy 252 ms, nhưng p50 là 100 ms và p99 là 5.000 ms. Nhìn p50 cùng p99 giúp nhận ra phần lớn request nhanh trong khi tail vẫn rất chậm.

Các hệ thống có thể dùng phương pháp nội suy quantile khác nhau, vì vậy p95 tính từ cùng dữ liệu có thể chênh nhẹ giữa công cụ. Khi so sánh, phải biết định nghĩa quantile và cách công cụ ước lượng.

## 5. Histogram giúp nhìn tần suất theo khoảng

Histogram chia miền giá trị thành các bucket và đếm số quan sát trong mỗi bucket. Ví dụ latency bucket:

| Bucket | Số request |
|---|---:|
| 0–100 ms | 92 |
| 100–250 ms | 5 |
| 250–1.000 ms | 0 |
| 1.000–5.000 ms | 0 |
| 5.000 ms trở lên | 3 |

Histogram cho thấy phần lớn request tập trung ở bucket đầu tiên, nhưng có một nhóm ở đuôi rất chậm.

### 5.1. Chọn bucket boundaries

Bucket nên:

- Bao phủ vùng latency quan trọng và tail quan sát được;
- Có độ phân giải đủ gần SLO thresholds;
- Không quá thưa ở vùng cần phân tích;
- Không tạo quá nhiều series gây cardinality cao;
- Giữ cùng schema khi cần merge histogram giữa instance/region.

Nếu bucket quá rộng quanh ngưỡng SLO, quantile ước lượng sẽ thiếu chính xác. Nếu upper bound lớn nhất quá thấp, tail có thể bị dồn vào bucket vô hạn và khó định lượng.

### 5.2. Histogram cumulative và non-cumulative

Một số hệ thống lưu số quan sát riêng trong từng bucket; một số lưu cumulative count, nghĩa là bucket có upper bound X chứa mọi quan sát nhỏ hơn hoặc bằng X. Cần hiểu semantics của metric trước khi tính quantile hoặc cộng dữ liệu.

## 6. Cách hiểu percentile chính xác

Percentile là giá trị mà một tỷ lệ nhất định của tập quan sát nằm ở dưới hoặc bằng nó, theo quy ước tính quantile của công cụ.

Nếu p95 latency là 800 ms trong cửa sổ 5 phút cho route checkout ở region A, có thể diễn đạt: khoảng 95% request trong tập đo đó có latency không vượt quá khoảng 800 ms. Câu này phải đi kèm:

- Route và service;
- Region/tenant scope nếu có;
- Time window;
- Eligible request population;
- Số lượng quan sát;
- Quantile method hoặc công cụ ước lượng;
- Tình trạng sampling/telemetry.

Không diễn giải p95 của route A thành p95 của toàn bộ service nếu chưa tổng hợp đúng population.

## 7. Tail latency và tác động tới người dùng

Tail latency là phần đuôi chậm của phân bố, thường được quan tâm qua p95, p99 hoặc ngưỡng cao hơn tùy volume. Tail có thể đến từ:

- Cache miss hoặc cold start;
- Database lock, slow query hoặc connection pool exhaustion;
- Dependency timeout/retry;
- Queue contention;
- Garbage collection hoặc noisy neighbor;
- Network retransmission;
- Một nhóm tenant có workload khác biệt;
- Một số instance/zone bị suy giảm;
- Fan-out request: một request phải chờ nhiều dependency.

Với request fan-out, một dependency chậm có thể kéo dài toàn bộ request. Mean của từng dependency không nhất thiết dự đoán được tail end-to-end. Cần đo cả critical journey và các span/dependency liên quan.

## 8. Phân nhóm trước khi kết luận

Một percentile tổng hợp có thể che khuất nhóm bị ảnh hưởng. Phân tích theo các chiều phù hợp:

| Chiều | Câu hỏi |
|---|---|
| Service/component | Component nào có tail tăng? |
| Route/API | Endpoint nào chậm? |
| Region/zone | Có một vùng bị suy giảm riêng không? |
| Tenant/cohort | Có nhóm workload hoặc khách hàng chịu tác động khác biệt? |
| Outcome | Request thành công, lỗi, timeout hay bị hủy? |
| Cache state | Hit/miss có phân bố khác nhau? |
| Dependency | Database/provider nào tạo tail? |
| Deployment version | Phiên bản mới có phân bố khác baseline? |
| Workload class | Interactive và background có đang bị trộn? |

Không tạo label theo user ID, email, request ID hoặc giá trị không giới hạn. Dùng nhóm có cardinality được kiểm soát và bảo đảm privacy.

## 9. Lỗi thường gặp khi tổng hợp percentile

### 9.1. Không lấy trung bình p95 của các instance

Giả sử instance A có p95 100 ms với 10.000 request, instance B có p95 2.000 ms với 100 request. Trung bình hai p95 là 1.050 ms, nhưng con số đó không phải p95 của toàn hệ thống.

Để tính quantile toàn hệ thống, cần tổng hợp các quan sát hoặc histogram bucket counts của cùng population trước rồi mới tính quantile.

### 9.2. Không lấy trung bình p99 theo từng phút để ra p99 cả giờ

Percentile không có tính chất cộng/trung bình đơn giản. Trung bình p99 của 12 cửa sổ 5 phút không bằng p99 của toàn bộ giờ. Nếu cần quantile cả giờ, phải có histogram/count phù hợp cho toàn bộ giờ hoặc dữ liệu quan sát gốc.

### 9.3. Không trộn population khác nhau

Không cộng histogram của request latency với job duration, hoặc trộn route interactive và background nếu ý nghĩa SLI khác nhau. Kiểm tra đơn vị, bucket boundaries, labels và eligibility trước khi merge.

### 9.4. Summary quantile không nhất thiết merge được

Một số instrumentation xuất sẵn p50/p95/p99 cho từng instance. Các quantile summary này thường không đủ thông tin để tính quantile chính xác trên toàn cụm. Histogram bucket counts hoặc raw observations phù hợp hơn cho aggregation.

## 10. Sample size và độ ổn định của percentile

Percentile cao cần đủ quan sát. Với 100 request, p99 chỉ được xác định bởi vùng rất nhỏ của mẫu; một hoặc hai request có thể làm nó thay đổi mạnh. Với 10 request, p99 không mô tả tail một cách đáng tin cậy.

Khi báo percentile, kèm sample count và cảnh báo khi volume thấp. Có thể dùng cửa sổ dài hơn, gộp nhiều mẫu tương thích hoặc hiển thị “insufficient samples” theo policy. Không tự động coi p99 thấp khi chỉ có rất ít request là bằng chứng service khỏe.

### 10.1. Confidence và uncertainty

Percentile từ sample là ước lượng. Độ không chắc chắn phụ thuộc sample size, sampling method, workload variation và quantile estimator. Khi cần so sánh chặt, dùng confidence interval hoặc bootstrap phù hợp; không trình bày một con số lẻ như chân lý tuyệt đối.

### 10.2. Zero traffic không phải latency bằng zero

Nếu không có request trong cửa sổ, percentile có thể không tồn tại. Dashboard nên hiển thị no data/insufficient samples, đồng thời dùng synthetic checks hoặc traffic signals để xác minh service.

## 11. Time window và độ phân giải

Cửa sổ ngắn phản ứng nhanh nhưng có ít sample và biến động cao. Cửa sổ dài ổn định hơn nhưng có thể làm chậm phát hiện incident hoặc che một spike ngắn.

| Cửa sổ | Điểm mạnh | Giới hạn |
|---|---|---|
| 1 phút | Nhạy với thay đổi nhanh | Volume thấp, nhiễu |
| 5 phút | Hữu ích cho triage realtime | Có thể làm mờ spike ngắn |
| 15–30 phút | Xu hướng gần hạn | Phát hiện chậm hơn |
| 1 giờ | So sánh theo giờ và tải | Che biến động ngắn |
| 1 ngày/tuần | Baseline và seasonality | Không phù hợp alert khẩn cấp |

Dùng nhiều cửa sổ khi cần: một cửa sổ ngắn để phát hiện, một cửa sổ dài hơn để xác nhận xu hướng. Ghi rõ timezone và cách align window.

## 12. Percentile trong SLI và SLO

Latency SLI có thể được biểu diễn bằng percentile, ví dụ p95 dưới ngưỡng trong một cửa sổ. Một cách khác là tỷ lệ good events: số request đạt latency threshold chia cho tổng request đủ điều kiện.

Ví dụ:

- Tổng request đủ điều kiện: 100.000;
- Request hoàn thành trong 500 ms: 99.200;
- Good-event ratio: 99,2%.

Cách good-event ratio thường dễ tổng hợp theo bucket threshold và gắn với error budget. Percentile vẫn hữu ích để mô tả tail và chẩn đoán. SLO cần xác định rõ population, threshold, exclusions, window và cách xử lý timeout/error.

### 12.1. Đừng chỉ đặt SLO cho p50

p50 thường phản ánh trải nghiệm trung vị, nhưng không bảo vệ nhóm tail. Có thể theo dõi nhiều phân vị hoặc một latency threshold ratio cho các journey quan trọng.

### 12.2. SLO theo từng journey

Login, search, checkout và report generation có đặc tính khác nhau. Không nên dùng một latency threshold chung nếu user expectation và workload khác nhau. Xác định SLI theo journey và service contract.

## 13. Alerting dựa trên phân vị

Alert có thể kết hợp:

- p95/p99 vượt ngưỡng;
- Tỷ lệ request vượt latency threshold;
- Error/timeout ratio;
- Traffic và sample count;
- Saturation/queue age;
- Business journey synthetic;
- SLO burn rate hoặc error budget consumption.

Một p99 tăng trong cửa sổ volume thấp có thể là nhiễu; p95 tăng cùng error rate, queue age và synthetic failure là tín hiệu mạnh hơn.

### 13.1. Alert cần có hành động

Alert nên nêu metric, percentile, value, threshold, scope, time window, sample count, baseline và runbook. Tránh alert chỉ ghi “latency high” mà không cho biết route/region nào và người trực cần làm gì.

### 13.2. Tránh percentile flapping

Dùng duration/for clause, hysteresis hoặc multi-window confirmation theo policy. Đừng trì hoãn alert quá lâu khi critical journey đã lỗi. Tối ưu theo risk và SLO, không theo mong muốn giảm alert count đơn thuần.

## 14. Phân bố của queue, job và batch duration

Percentile không chỉ dành cho HTTP latency.

| Metric | Phân vị giúp trả lời |
|---|---|
| Queue wait time | 95% job bắt đầu xử lý trong bao lâu? |
| Queue age | Phần backlog cũ nhất đang ở mức nào? |
| Job duration | Nhóm job chậm nhất kéo dài bao lâu? |
| Database query duration | Tail query nào đang giữ connection/lock? |
| Deployment duration | Các lần rollout dài bất thường ra sao? |
| Incident acknowledge time | Tail thời gian acknowledge có vượt policy? |
| Mitigation time | Incident nào cần thời gian giảm thiểu dài? |
| Recovery duration | Tail phục hồi theo severity/service ra sao? |

Với queue, percentile của thời gian chờ của job đã hoàn tất có thể bỏ sót job đang mắc kẹt. Theo dõi cả oldest age của item hiện còn trong queue và backlog count.

## 15. Phân bố thời gian xử lý incident

Thời gian acknowledge, mitigation, recovery và resolution thường có phân bố lệch phải. Một số incident kéo dài nhiều ngày có thể làm mean tăng mạnh.

Khi báo cáo theo tháng/quý:

- Dùng median và p75/p90 để mô tả điển hình và tail;
- Kèm số incident;
- Phân nhóm theo severity, service, incident type và giờ trực;
- Xác định start/end timestamp nhất quán;
- Phân biệt active duration và elapsed calendar time;
- Ghi incident còn mở/censored thay vì bỏ khỏi dữ liệu;
- Tránh kết luận hiệu suất team chỉ từ percentile thô.

Incident sample thường nhỏ và khác nhau về mức độ phức tạp. Percentile giúp nhìn phân bố nhưng không thay thế phân tích nguyên nhân, workload mix và qualitative review.

## 16. Instrumentation: thu thập histogram đúng cách

### 16.1. Đo ở nơi phản ánh user experience

Đo latency tại ingress/client journey hoặc span end-to-end phù hợp SLI. Server-side handler duration không bao gồm network/client wait; dependency span không phản ánh toàn bộ request. Ghi rõ metric đo ở lớp nào.

### 16.2. Dùng histogram cho aggregation

Histogram bucket counts có thể được cộng giữa instance khi cùng metric semantics và bucket schema. Tính quantile sau khi cộng count theo bucket và giữ các label cần phân tích.

Nếu dùng summary quantile per-instance, không cộng hoặc lấy trung bình quantile để tạo quantile cluster. Nếu cần global percentile, chọn instrumentation hỗ trợ aggregation phù hợp.

### 16.3. Chọn metric name và unit nhất quán

Ví dụ latency tính bằng seconds, không trộn milliseconds và seconds trong cùng metric. Tên metric, labels và bucket boundaries cần được quản lý như contract. Thay đổi bucket schema cần đánh giá dashboard/alert và compatibility.

### 16.4. Giới hạn cardinality

Không gắn raw user ID, request ID, transaction ID hoặc URL path có dynamic parameter thành label. Dùng route template, service, region, status class và cohort có kiểm soát.

## 17. Ví dụ PromQL với histogram

Với classic histogram có metric bucket:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ví dụ p99 theo service và region:

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Tỷ lệ request vượt ngưỡng 500 ms có thể được tính từ bucket count nếu bucket boundary phù hợp:

```promql
1 -
(
  sum(rate(http_request_duration_seconds_bucket{le="0.5"}[5m]))
  /
  sum(rate(http_request_duration_seconds_count[5m]))
)
```

Các truy vấn giả định metric, labels và bucket boundary tồn tại như mô tả. Cần kiểm tra semantics, units, scrape interval và cardinality trong hệ thống thực. Với Prometheus classic histogram, giữ label `le` khi tổng hợp bucket; bỏ label này sẽ không còn đủ dữ liệu để tính histogram quantile.

## 18. Ví dụ SQL tính percentile

Với hệ quản trị hỗ trợ ordered-set aggregate:

```sql
SELECT
  service,
  route,
  COUNT(*) AS sample_count,
  AVG(latency_ms) AS mean_latency_ms,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
  percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
  percentile_cont(0.99) WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM request_observations
WHERE observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY service, route;
```

Tên hàm và cú pháp có thể khác theo database. Xác định rõ request eligibility, timeout/error handling, sampling và timezone trước khi so sánh kết quả.

## 19. Dashboard trình bày phân bố

Một dashboard hữu ích có thể gồm:

- Mean, median, p90, p95 và p99 cùng đơn vị;
- Histogram/heatmap theo thời gian;
- Sample count và traffic rate;
- Error/timeout ratio;
- SLO threshold và good-event ratio;
- Breakdown theo route/region/tenant cohort;
- Deployment/change annotations;
- Dependency latency;
- Queue age/backlog nếu liên quan;
- Last telemetry timestamp và missing-data indicator.

### 19.1. Heatmap

Heatmap hiển thị mật độ quan sát theo thời gian và latency bucket, giúp thấy tail mở rộng hoặc một nhóm chậm mới xuất hiện. Dùng color scale và axes rõ; không dùng màu làm tín hiệu duy nhất, cần legend và đơn vị.

### 19.2. Không đặt quá nhiều panel

Bắt đầu từ user journey và metric cần ra quyết định. Cho phép drill-down từ service → route → region → dependency. Dashboard phải hỗ trợ câu hỏi triage, không chỉ trưng bày nhiều con số.

## 20. So sánh baseline và phát hiện thay đổi phân bố

So sánh hiện tại với baseline có cùng workload/time-of-day/region khi có thể. Các dấu hiệu đáng chú ý:

- p50 giữ nguyên nhưng p99 tăng: tail degradation;
- p50 và p95 cùng tăng: phần lớn population chậm hơn;
- p95 tăng ở một region: regional issue;
- Histogram xuất hiện mode mới: workload/cohort mới hoặc cache state khác;
- Error ratio tăng trong khi latency của success-only requests giảm: survivorship bias có thể xảy ra;
- Queue age tăng dù job duration không đổi: consumer throughput hoặc arrival rate thay đổi.

Không so sánh hai cửa sổ có volume hoặc workload mix rất khác mà không ghi chú.

## 21. Lỗi đo lường và thiên lệch dữ liệu

### 21.1. Sampling không đại diện

Trace sampling có thể bỏ qua request chậm hoặc lỗi. Nếu chỉ đo percentile từ sampled traces, kết quả có thể không đại diện cho toàn bộ traffic. Dùng metrics/histograms không sampling cho SLI khi phù hợp; ghi rõ sampling strategy.

### 21.2. Survivorship bias

Nếu chỉ tính request thành công, các request timeout hoặc lỗi nặng có thể bị loại khỏi latency distribution. Báo riêng outcome và đảm bảo denominator của SLI phản ánh population cần đo.

### 21.3. Coordinated omission

Một load generator chỉ gửi request mới sau khi request trước hoàn tất có thể gửi ít tải hơn trong lúc service chậm, làm thiếu các quan sát đáng lẽ xảy ra. Dùng workload model phù hợp và công cụ load test có khả năng xử lý/correct coordinated omission.

### 21.4. Clock và timestamp

Client/server clock lệch có thể làm duration hoặc ordering sai. Đo duration bằng monotonic clock trong process khi phù hợp; dùng timestamp đồng bộ và ghi timezone cho event timeline.

### 21.5. Missing data

Collector outage hoặc scrape gap có thể khiến histogram trống hoặc bị thấp giả. Hiển thị telemetry health và no-data state; không coi missing samples là zero latency.

## 22. Dùng phân bố trong incident triage

Một trình tự phân tích có thể là:

1. Xác nhận metric definition, unit, time window và sample count;
2. Xem mean và p50 để hiểu phần trung tâm;
3. Xem p95/p99 và histogram để xác định tail;
4. Breakdown theo route, region, tenant cohort và outcome;
5. So sánh trước/sau deployment hoặc thay đổi dependency;
6. Kiểm tra error/timeout ratio và saturation;
7. Liên kết trace/log mẫu với bucket chậm;
8. Xác định nhóm bị ảnh hưởng và business journey;
9. Ghi facts, unknowns, owner và next checkpoint;
10. Theo dõi phân bố sau mitigation để xác minh hiệu quả.

Không vội kết luận root cause từ một percentile tăng. Percentile là tín hiệu định lượng, cần kết hợp trace, logs, change history và domain evidence.

## 23. Mẫu báo cáo metric trong incident

```markdown
# Operational Metric Update

- Incident:
- Service / route / region:
- Window and timezone:
- Metric / unit:
- Sample count:
- Data source / last sample:

## Distribution
- Mean:
- p50:
- p90:
- p95:
- p99:
- Histogram / tail observation:

## Comparison
- Baseline window:
- Current window:
- Traffic/workload differences:
- Deployment/dependency changes:

## Impact
- Affected cohort/journey:
- Error/timeout ratio:
- Confirmed vs estimated scope:

## Decision support
- What changed:
- What remains unknown:
- Owner:
- Next checkpoint:
```

Mẫu giúp người nhận phân biệt giá trị trung tâm, tail, độ lớn mẫu và phạm vi tác động.

## 24. Kiểm thử metric và dashboard

Trước khi dùng metric cho alert/SLO:

- Kiểm tra đơn vị và metric semantics;
- So sánh histogram count với request count;
- Xác nhận bucket boundaries và quantile calculation;
- Kiểm tra aggregation giữa instance/region;
- Kiểm tra low-volume/no-traffic behavior;
- Thử timeout/error/cancelled requests;
- Kiểm tra telemetry gap và stale data;
- So sánh sampled trace với unsampled request metrics;
- Kiểm tra cardinality và label stability;
- Xác minh dashboard/alert trong một controlled test.

Khi đổi bucket schema hoặc instrumentation, version metric contract và cập nhật consumer/dashboard/alert cùng kế hoạch.

## 25. Metrics đánh giá chất lượng đo lường

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| **Histogram coverage** | Tỷ lệ service/journey có histogram phù hợp | Theo criticality |
| **Sample completeness** | Mức khớp giữa request count và histogram count | Phát hiện mất telemetry |
| **Tail visibility** | Có quan sát đủ ở vùng p95/p99 không | Xét sample size và bucket |
| **Aggregation correctness** | Quantile được tính từ population/histogram đúng | Kiểm tra query review |
| **Low-volume handling** | Dashboard biểu diễn insufficient samples đúng | Tránh false green |
| **Telemetry freshness** | Độ trễ sample mới nhất | Phát hiện collector/scrape outage |
| **SLO good-event ratio** | Tỷ lệ request đạt latency threshold | Theo journey và window |
| **Breakdown coverage** | Có phân tích theo route/region/cohort cần thiết | Kiểm soát cardinality |
| **Alert actionability** | Alert có scope, sample count và runbook | Đo qua incident review |
| **Metric contract drift** | Thay đổi unit/labels/buckets không đồng bộ | Quản lý versioning |

Không tối ưu dashboard bằng cách thêm percentile cho mọi metric. Chọn những phân bố có thể dẫn tới quyết định vận hành cụ thể.

## 26. Tám tình huống luyện tập

### Tình huống A — Mean ổn định, p99 tăng mạnh

**Quan sát:** Mean API latency gần như không đổi, p99 tăng từ 700 ms lên 4 giây.

**Xử lý:** Kiểm tra histogram, sample count, route/region breakdown, timeout và dependency traces. Xác định cohort bị ảnh hưởng trước khi kết luận.

### Tình huống B — p95 giữa hai region bị trung bình hóa

**Quan sát:** Region A p95 100 ms, region B p95 2 giây; dashboard hiển thị 1,05 giây bằng phép average.

**Xử lý:** Loại bỏ cách tổng hợp sai; cộng histogram bucket counts tương thích rồi tính global quantile, đồng thời giữ breakdown theo region.

### Tình huống C — p99 nhảy khi traffic thấp

**Quan sát:** Chỉ có 12 request trong cửa sổ; một request chậm làm p99 tăng mạnh.

**Xử lý:** Hiển thị sample count/insufficient samples, mở rộng window hoặc dùng synthetic check; không tự động page chỉ dựa trên một percentile thiếu ổn định.

### Tình huống D — Histogram không thấy tail

**Quan sát:** p99 luôn nằm ở bucket trên cùng có upper bound quá thấp.

**Xử lý:** Thiết kế lại bucket boundaries để bao phủ tail và ngưỡng SLO; kiểm tra chi phí cardinality và version metric.

### Tình huống E — Success-only latency trông tốt hơn trong outage

**Quan sát:** Request chậm bị timeout và không được đưa vào latency histogram; p95 success giảm trong khi error rate tăng.

**Xử lý:** Báo outcome/timeout riêng, xác định denominator đúng và không dùng success-only percentile để tuyên bố recovery.

### Tình huống F — Mean queue wait thấp nhưng có job mắc kẹt

**Quan sát:** Mean wait 2 phút, một nhóm job đã chờ 4 giờ.

**Xử lý:** Xem p95/p99, oldest queue age, backlog theo job class và consumer partition; giao owner cho nhóm stuck jobs.

### Tình huống G — p95 theo instance bị average

**Quan sát:** Dashboard lấy trung bình p95 của 20 pods.

**Xử lý:** Chuyển sang histogram aggregation với cùng bucket schema trước khi tính quantile; kiểm tra instance/route labels.

### Tình huống H — p99 tốt nhưng user journey vẫn chậm

**Quan sát:** Handler p99 thấp, nhưng checkout end-to-end chậm do frontend/dependency fan-out.

**Xử lý:** Đo end-to-end journey và từng span; xác định latency ở lớp client/network/dependency thay vì chỉ nhìn handler.

## 27. Diễn tập và postmortem

### 27.1. Sáu bài tabletop

**Bài tập A — Mean che tail.** Nhóm phân tích dataset có mean ổn định nhưng p99 tăng, xác định cohort và evidence cần bổ sung.

**Bài tập B — Aggregation sai.** Nhóm nhận p95/p99 theo instance và sửa cách tổng hợp bằng histogram buckets.

**Bài tập C — Low sample count.** Nhóm quyết định cách hiển thị percentile, window và alert khi traffic thấp.

**Bài tập D — Queue tail.** Nhóm phân biệt job duration, queue wait và oldest age để tìm stuck work.

**Bài tập E — SLO và alert.** Nhóm định nghĩa good-event ratio, latency threshold, sample requirements và multi-window alert.

**Bài tập F — Metric outage.** Nhóm phát hiện telemetry stale/missing và dùng nguồn độc lập để xác minh service.

### 27.2. Câu hỏi postmortem

- Metric có đúng lớp và đúng user journey cần đo?
- Mean có đang che tail hoặc cohort degradation?
- Percentile có sample count và time window?
- Quantile method và bucket schema có được ghi?
- Có lấy average của per-instance/per-window percentiles không?
- Error/timeout/cancelled requests có bị loại khỏi denominator?
- Có phân nhóm route, region, tenant/workload class phù hợp?
- Dashboard có no-data và telemetry freshness?
- Alert có đủ scope và actionable runbook?
- Queue metrics có oldest age bên cạnh mean wait?
- Incident duration có phân nhóm severity và sample count?
- Có kiểm thử coordinated omission/sampling bias?
- Metric contract có owner và version?

Hành động cải tiến nên có owner, deadline và acceptance criteria: histogram instrumentation, bucket design, query correction, dashboard breakdown, SLO definition, alert thresholds, telemetry health, load test methodology và metric contract governance. Tập trung cải tiến cách đo và diễn giải, không quy lỗi cho cá nhân.

## 28. Checklist sử dụng phân bố và phân vị

- [ ] Metric có định nghĩa, đơn vị, scope và owner rõ.
- [ ] Mean được xem cùng median và các percentile phù hợp.
- [ ] Histogram/bucket thể hiện vùng SLO và tail.
- [ ] Sample count và time window luôn hiển thị.
- [ ] Low-volume/no-traffic được đánh dấu insufficient/no data.
- [ ] Percentile method và histogram semantics được hiểu rõ.
- [ ] Không average các percentile theo instance hoặc time window.
- [ ] Histogram chỉ merge khi semantics và bucket boundaries tương thích.
- [ ] Phân tích theo route, region, tenant cohort và outcome khi cần.
- [ ] Request, session, transaction và job được phân biệt.
- [ ] Timeout/error/cancelled request được xử lý đúng trong SLI.
- [ ] Telemetry freshness, sampling và missing data được theo dõi.
- [ ] Queue có oldest age/backlog, không chỉ mean wait.
- [ ] Incident duration có median/tail và sample count.
- [ ] SLO dùng population, threshold, exclusions và window rõ.
- [ ] Alert kết hợp percentile với volume, error và saturation phù hợp.
- [ ] Dashboard có histogram/heatmap và drill-down có kiểm soát.
- [ ] Query được kiểm tra bằng dataset mẫu và aggregation tests.
- [ ] Metric contract có version và review khi thay đổi.
- [ ] Findings từ incident/game day có owner và được verify.

**Ghi nhớ:** Mean cho biết mức trung bình, nhưng phân bố và percentile cho thấy trải nghiệm của các nhóm khác nhau và phần tail có thể bị che khuất. Hãy xem p50/p95/p99 cùng histogram, sample count, time window và breakdown phù hợp. Khi tổng hợp, cộng dữ liệu histogram tương thích trước khi tính quantile; không average percentile riêng lẻ. Dùng các chỉ số này cùng error, saturation, business journey và telemetry health để đưa ra quyết định vận hành có bằng chứng.
