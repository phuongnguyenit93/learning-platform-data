# Biểu diễn counter bằng tốc độ hoặc mức tăng phù hợp

## 1. Mục tiêu: đọc đúng metric có tính tích lũy

Trong chương **Hiển thị metric** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để thiết kế dashboard truy vấn và trực quan hóa metrics từ **Prometheus**, logs từ **Loki**, traces từ **Tempo** hoặc nguồn tương thích. Một dashboard vận hành thường có các chỉ số request, lỗi HTTP, bytes truyền, retry, job hoàn tất và message đã xử lý. Nhiều metric trong số này là **counter**: giá trị tích lũy tăng theo thời gian và thường bắt đầu lại từ 0 khi tiến trình hoặc nguồn metric khởi động lại.

Nếu vẽ raw counter trực tiếp, đường thường chỉ tăng mãi, che mất nhịp lưu lượng thực. Nếu dùng sai hàm, một lần restart có thể trông như traffic giảm mạnh hoặc âm. Người thiết kế cần quyết định muốn trả lời câu hỏi nào:

- **Rate:** hệ thống đang xử lý bao nhiêu đơn vị mỗi giây?
- **Increase:** có bao nhiêu đơn vị được cộng thêm trong một cửa sổ?
- **Instant rate (irate):** tốc độ ước tính từ hai mẫu mới nhất thay đổi ra sao?
- **Raw counter:** tổng tích lũy từ khi series được khởi tạo là bao nhiêu?

Bài học hướng dẫn cách biểu diễn counter bằng tốc độ hoặc mức tăng phù hợp trong **Grafana + Prometheus**, cách chọn cửa sổ thời gian, xử lý reset, thứ tự aggregate và cấu hình panel.

Sau bài này, người học có thể:

1. Phân biệt counter với gauge và nhận diện các metric counter qua tên, kiểu và semantics.
2. Giải thích `rate()`, `irate()`, `increase()` và `resets()` bằng ví dụ có reset.
3. Chọn rate cho throughput, increase cho tổng lượng trong cửa sổ, raw counter cho mục đích kiểm tra tích lũy và irate cho quan sát biến động nhanh có chủ đích.
4. Viết PromQL đúng thứ tự: tính rate/increase **trên từng series trước khi aggregate**.
5. Chọn range window phù hợp scrape interval và dùng `$__rate_interval` của Grafana.
6. Hiển thị đúng unit, legend, query type, time range, no data và counter resets trên dashboard.
7. Biểu diễn counter histogram như `_bucket`, `_count`, `_sum` mà không nhầm chúng với gauge hoặc raw observations.
8. Thiết kế alert và recording rules với cùng semantics nhưng độc lập với panel visualization.

> **Nguyên tắc:** Counter lưu **tổng đã tích lũy**; rate và increase diễn giải **phần tăng trong một khoảng thời gian**. Chọn hàm theo câu hỏi, không theo hình dạng đường biểu đồ.

## 2. Counter là gì và khác Gauge như thế nào?

### 2.1. Counter

Một counter là metric chỉ tăng hoặc giữ nguyên trong vòng đời của một time series; nó có thể **reset về giá trị thấp hơn**, thường khi process restart hoặc instrumentation khởi tạo lại. Ví dụ:

- `http_requests_total`: tổng số HTTP requests đã xử lý.
- `process_cpu_seconds_total`: tổng CPU time đã tiêu thụ.
- `node_network_receive_bytes_total`: tổng bytes đã nhận.
- `queue_messages_processed_total`: tổng messages đã xử lý.
- `job_failures_total`: tổng lần job thất bại.

Tên kết thúc `_total` là quy ước thường gặp trong Prometheus exposition format, nhưng không phải chỉ dựa vào tên để kết luận. Cần hiểu semantics của metric và loại được exporter cung cấp.

Ví dụ raw counter:

| Thời điểm | http_requests_total |
| --- | ---: |
| 10:00 | 100 |
| 10:01 | 130 |
| 10:02 | 170 |
| 10:03 | 210 |
| 10:04 | 260 |

Các giá trị trên là **tổng tích lũy**, không phải requests mỗi phút. Tốc độ tăng gần đúng giữa 10:03 và 10:04 là 50 requests/phút, tương đương khoảng 0.833 requests/giây.

### 2.2. Gauge

Gauge biểu diễn một giá trị có thể tăng hoặc giảm theo trạng thái hiện tại:

- `queue_depth`: số item đang chờ.
- `temperature_celsius`: nhiệt độ hiện tại.
- `memory_usage_bytes`: bộ nhớ đang sử dụng.
- `active_connections`: số kết nối đang hoạt động.
- `cpu_utilization_ratio`: mức sử dụng CPU.

Ví dụ:

| Thời điểm | queue_depth |
| --- | ---: |
| 10:00 | 12 |
| 10:01 | 18 |
| 10:02 | 9 |
| 10:03 | 25 |
| 10:04 | 14 |

Gauge có thể giảm từ 18 xuống 9 một cách bình thường. Nếu dùng `rate(queue_depth[5m])`, Prometheus có thể diễn giải sai một metric vốn không có semantics counter. Với gauge, câu hỏi thường phù hợp hơn với raw value, `delta()`, `deriv()` hoặc phép tổng hợp gauge tùy mục tiêu.

### 2.3. So sánh nhanh

| Đặc điểm | Counter | Gauge |
| --- | --- | --- |
| Ý nghĩa | Tổng tích lũy | Giá trị trạng thái |
| Chiều biến đổi bình thường | Không giảm | Có thể tăng/giảm |
| Khi process restart | Có thể reset | Giá trị được lấy lại theo trạng thái mới |
| Hàm thường dùng | rate, irate, increase, resets | raw value, delta, deriv, avg_over_time, max_over_time |
| Ví dụ | Requests đã xử lý | Requests đang chờ |
| Panel thường gặp | Time series tốc độ; Stat tổng trong range | Time series trạng thái; Gauge/Stat |

**Không áp dụng `rate()` cho mọi metric chỉ vì muốn có đường đẹp.** Trước tiên xác minh loại metric, unit, reset behavior và ý nghĩa nghiệp vụ.

## 3. Bốn cách nhìn cùng một counter

### 3.1. Raw counter — tổng tích lũy

~~~promql
http_requests_total{service="checkout"}
~~~

Dùng khi muốn xem giá trị tích lũy hiện tại hoặc kiểm tra metric/exporter. Raw counter có thể hữu ích cho kiểm tra kỹ thuật, nhưng **không phải** lựa chọn tốt nhất để đọc traffic theo thời gian: đường tăng dần không thể hiện trực tiếp thời điểm hệ thống bận hay rảnh.

### 3.2. rate() — tốc độ trung bình mỗi giây trong một cửa sổ

~~~promql
rate(http_requests_total[5m])
~~~

`rate()` ước tính tốc độ tăng trung bình **mỗi giây** trong range vector, có xử lý counter reset và extrapolation đến ranh giới cửa sổ theo thuật toán Prometheus. Nó phù hợp với dashboard throughput, CPU seconds per second, bytes per second và nhiều chỉ số counter khác.

Ví dụ: `rate(http_requests_total[5m]) = 12.5` có nghĩa tốc độ trung bình ước tính khoảng **12.5 requests/second** trong cửa sổ 5 phút tại thời điểm đánh giá.

### 3.3. increase() — lượng tăng ước tính trong một cửa sổ

~~~promql
increase(http_requests_total[1h])
~~~

`increase()` ước tính tổng lượng counter tăng trong range vector. Nó phù hợp cho câu hỏi “trong một giờ qua có khoảng bao nhiêu requests?”. Prometheus tính hàm này theo cùng cơ chế reset correction và extrapolation như `rate()` rồi nhân với độ dài cửa sổ. Vì vậy kết quả **có thể là số thập phân**, kể cả khi counter gốc chỉ tăng theo số nguyên.

Ví dụ: `increase(http_requests_total[1h]) = 45,230` biểu thị ước lượng khoảng 45.230 requests trong cửa sổ một giờ, không phải raw counter hiện tại.

### 3.4. irate() — tốc độ tức thời từ hai mẫu cuối

~~~promql
irate(http_requests_total[5m])
~~~

`irate()` tính tốc độ mỗi giây từ **hai samples mới nhất** trong range vector. Range `[5m]` xác định nơi tìm samples; nó không có nghĩa irate lấy trung bình toàn bộ 5 phút. Hàm này phản ứng nhanh với thay đổi nhưng dễ dao động, nhất là khi scrape interval thưa hoặc traffic burst.

Dùng `irate()` khi muốn quan sát biến động ngắn hạn ở độ phân giải cao và chấp nhận nhiễu. Với dashboard tổng quan hoặc alert ổn định, `rate()` thường phù hợp hơn.

### 3.5. Bảng chọn nhanh

| Câu hỏi | PromQL | Kết quả/Unit | Panel phù hợp |
| --- | --- | --- | --- |
| Tốc độ requests theo cửa sổ 5m? | rate(counter[5m]) | requests/s | Time series, Stat |
| Có bao nhiêu requests trong 1h? | increase(counter[1h]) | requests trong 1h | Stat, Table, Bar chart |
| Tốc độ từ hai samples gần nhất? | irate(counter[5m]) | requests/s | Time series chi tiết |
| Counter đã reset bao nhiêu lần? | resets(counter[1h]) | số lần reset trong 1h | Stat, Time series |
| Tổng counter hiện tại? | counter | requests tích lũy | Stat/Table kiểm tra |

**Tên panel phải nêu rõ phép đo và cửa sổ:** “Checkout requests/s — rate 5m” khác “Checkout requests — increase 1h”. Không đặt tên cả hai là “Requests”.

## 4. Ví dụ tính rate và increase có counter reset

Giả sử process checkout phát metric `http_requests_total`. Scrape mỗi phút và raw counter có các mẫu:

| Thời điểm | Counter | Diễn giải |
| --- | ---: | --- |
| 10:00 | 100 | Bắt đầu quan sát |
| 10:01 | 130 | Tăng 30 |
| 10:02 | 170 | Tăng 40 |
| 10:03 | 10 | Process restart, counter reset |
| 10:04 | 30 | Tăng 20 sau reset |

Trong ví dụ đơn giản này, giả sử samples nằm đúng ranh giới quan sát và không có scrape gap. Ta tính **mức tăng giữa các samples** sau khi hiệu chỉnh reset:

~~~text
100 -> 130 : +30
130 -> 170 : +40
170 ->  10 : reset, phần sau reset hiện có +10
 10 ->  30 : +20
Tổng tăng ước tính trong 4 phút = 30 + 40 + 10 + 20 = 100
~~~

Do đó, với giả định đơn giản, mức tăng sample-to-sample giữa hai đầu quan sát là 100 requests trong 4 phút, tương đương tốc độ trung bình đơn giản 100 / 240 = 0.4167 requests/second. Hai samples cuối cho tốc độ tức thời đơn giản (30 − 10) / 60 = 0.3333 requests/second; có một reset trong dãy mẫu.

Đây là **minh họa số học**, không phải output được bảo đảm của một biểu thức PromQL có range selector đúng 4 phút. Prometheus range selector lấy samples trong khoảng mở ở đầu và đóng ở cuối; `rate()`/`increase()` còn extrapolate theo vị trí samples so với ranh giới range. Vì vậy query thực tế có thể không bao gồm sample ở đúng left boundary và kết quả có thể khác phép chia sample-to-sample. Khi kiểm tra, xem thời điểm evaluation, range selector và raw samples trong Query Inspector.

### 4.1. Vì sao raw counter tạo đường giảm giả?

Nếu vẽ trực tiếp, chart đi từ 170 xuống 10 ở 10:03. Người xem có thể tưởng service giảm 160 requests hoặc traffic âm. Thực tế đó là **reset**, không phải lượng requests đã bị thu hồi. Dùng `rate()`/`increase()` cho counter để Prometheus xử lý reset theo semantics phù hợp.

### 4.2. Reset là đặc tính cần theo dõi

Reset có thể xảy ra khi:

- Container/pod restart.
- Process được deploy lại.
- Exporter khởi động lại hoặc thay thế instance.
- Counter được khởi tạo lại do vòng đời ứng dụng.
- Một series biến mất rồi xuất hiện lại với cùng labels sau một thời gian.

Một lần reset không tự động chứng minh sự cố. Kết hợp với pod restarts, deployment annotations, logs và traces để xác định nguyên nhân. Nếu resets xảy ra liên tục, cần xem lại process stability hoặc instrumentation.

## 5. Vì sao cần xử lý reset trước khi cộng gộp?

### 5.1. Mỗi time series có thể reset độc lập

Metric thường có labels như `service`, `pod`, `instance`, `region`. Mỗi pod có một counter riêng:

| Thời điểm | pod-a counter | pod-b counter |
| --- | ---: | ---: |
| 10:00 | 100 | 50 |
| 10:01 | 130 | 70 |
| 10:02 | 10 (reset) | 95 |
| 10:03 | 30 | 110 |

Nếu cộng raw counters trước:

~~~promql
sum by (service) (http_requests_total{service="checkout"})
~~~

Tổng có thể giảm khi pod-a reset, mặc dù traffic thực tế không giảm tương ứng. Phép aggregate đã **che mất thông tin series nào reset**.

### 5.2. Thứ tự đúng: rate từng series rồi mới sum

~~~promql
sum by (service) (
  rate(
    http_requests_total{service="checkout"}[5m]
  )
)
~~~

Prometheus phát hiện reset trên từng series trước khi cộng kết quả tốc độ. Đây là mẫu chuẩn khi tính tổng throughput của service từ nhiều pods/instances.

Không viết ý tưởng “sum counter trước, rồi rate tổng” nếu mục tiêu là xử lý reset đúng. Biểu thức `rate(sum(...))` không phải range-vector đơn giản hợp lệ nếu thiếu subquery; dù dùng subquery, aggregate trước vẫn có thể che reset của từng series.

### 5.3. Giữ label đúng mức cần thiết

| Query | Kết quả |
| --- | --- |
| `sum(rate(counter[5m]))` | Một tổng toàn bộ series khớp selector |
| `sum by (service)(rate(counter[5m]))` | Một series cho mỗi service |
| `sum by (service, code)(rate(counter[5m]))` | Một series mỗi service và HTTP code |
| `sum by (pod)(rate(counter[5m]))` | Một series mỗi pod, phù hợp drilldown |

Giữ quá nhiều labels có thể tạo cardinality và legend rối; bỏ quá nhiều labels làm mất khả năng phân tích. Đối với error ratio, tính numerator và denominator trên **cùng tập nhãn** trước khi chia:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu metric thật dùng `status_code` thay vì `code`, phải thay bằng label đúng. Denominator phải đại diện đúng **tổng request** cùng population. Không lấy 5xx rate của một nhóm rồi chia cho total requests của nhóm khác.

### 5.4. Counter reset và series churn

Khi một pod mới xuất hiện, series có thể bắt đầu từ 0; pod cũ biến mất. Việc thay đổi labels như `pod`/`instance` tạo **series mới**. Query `rate()` tính riêng các series có đủ samples, rồi `sum by(service)` tổng hợp kết quả. Trong khoảng đầu đời series mới, nếu chưa có đủ hai samples, rate có thể chưa xuất hiện.

Không coi số liệu thiếu trong vài phút sau rollout là zero traffic. Kiểm tra target discovery, scrape health, pod readiness và số samples trước khi kết luận.

## 6. Chọn cửa sổ range: scrape interval, query step và độ mượt

### 6.1. Range vector phải đủ samples

`rate()` và `increase()` cần ít nhất hai samples trong range vector để ước tính phần tăng. Nếu cửa sổ ngắn hơn scrape interval hoặc chỉ chứa một sample, kết quả có thể là **No data**.

Ví dụ Prometheus scrape mỗi 30 giây:

| Range window | Số mẫu lý tưởng trong điều kiện liên tục | Nhận xét |
| --- | ---: | --- |
| 15s | 0–1 | Thường không đủ |
| 30s | khoảng 1 | Có thể chưa đủ hai mẫu |
| 1m | khoảng 2 | Nhạy với scrape gap và ranh giới |
| 2m | khoảng 4 | Thường ổn định hơn |
| 5m | khoảng 10 | Mượt hơn, nhưng phản ứng chậm hơn |

Số mẫu thực tế còn phụ thuộc range boundaries, scrape jitter, target availability và query evaluation time.

### 6.2. Trade-off giữa cửa sổ ngắn và dài

- **Cửa sổ ngắn:** phản ánh thay đổi nhanh, nhưng nhiễu hơn, dễ thiếu samples và nhạy với scrape delay.
- **Cửa sổ dài:** mượt và chịu được một số scrape gap, nhưng làm chậm tín hiệu khi traffic thay đổi đột ngột.
- **Cửa sổ theo nghiệp vụ:** phải phù hợp với SLO/alert và tần suất traffic. Ví dụ 5m phù hợp dashboard tổng quan, còn 1m có thể cần cho điều tra ngắn hạn nếu scrape đủ dày.

Không có một range cố định đúng cho mọi service. Chọn theo **scrape interval, query step, tốc độ thay đổi và câu hỏi vận hành**.

### 6.3. Macro Grafana rate interval

Trong Prometheus data source, Grafana cung cấp macro `$__rate_interval` để chọn range window cho các hàm rate dựa trên interval truy vấn và scrape interval cấu hình. Công thức được tài liệu Grafana mô tả:

\[
\text{\$__rate_interval} = \max(\text{\$__interval} + \text{scrape\_interval}, 4 \times \text{scrape\_interval})
\]

Mục tiêu là có đủ khoảng chồng lấn và samples khi Grafana tự điều chỉnh query step theo chiều rộng panel/time range.

Ví dụ query:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Macro được viết dưới dạng `[$__rate_interval]` trong range selector; đây là biến Grafana nội suy trước khi gửi PromQL, không phải biến Prometheus có sẵn trên server.

`$__rate_interval` chỉ đáng tin khi **scrape interval trong Grafana data source/Min step phản ánh đúng cấu hình scrape thực tế**. Nếu Prometheus scrape 30s nhưng Grafana giả định 15s, cửa sổ tự chọn có thể quá ngắn.

### 6.4. Query interval, Min step và scrape interval

| Tham số | Ý nghĩa | Tác động |
| --- | --- | --- |
| `$__interval` | Khoảng cách giữa các điểm query Grafana tự chọn theo time range và panel width | Quyết định độ phân giải/step của range query |
| `$__rate_interval` | Range vector window phù hợp cho rate theo scrape interval và query interval | Quyết định số samples được dùng để ước tính rate |
| Query Min step | Giới hạn step tối thiểu/độ phân giải query theo cấu hình editor | Ảnh hưởng số điểm được trả |
| Scrape interval | Chu kỳ Prometheus lấy sample từ target | Cơ sở chọn range window và đánh giá missing samples |

Không nhầm `$__interval` với range selector. `rate(counter[$__interval])` có thể thiếu samples khi interval nhỏ; ưu tiên `$__rate_interval` cho các panel Prometheus rate khi được hỗ trợ.

### 6.5. Chọn window cho increase()

`increase(counter[1h])` hỏi lượng tăng trong **một giờ trượt** tại mỗi evaluation time. Nếu query là Range, Grafana tính cửa sổ 1h ở từng điểm, do đó chart biểu diễn **rolling one-hour increase**, không phải một tổng duy nhất cho cả dashboard time range.

Muốn tổng trong toàn bộ dashboard range:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Cấu hình query dạng **Instant** (hoặc cách chạy instant query tương đương) để lấy một giá trị tại thời điểm cuối của range, với range selector `$__range` đại diện khoảng dashboard chọn. Nếu dùng Range query, mỗi điểm là tổng tăng của một cửa sổ `$__range` trượt tại thời điểm đó — ý nghĩa khác hẳn.

## 7. Chọn PromQL theo câu hỏi quan sát

### 7.1. Throughput tổng và theo service

Tổng requests mỗi giây:

~~~promql
sum(
  rate(http_requests_total[$__rate_interval])
)
~~~

Theo service:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Theo service và HTTP code:

~~~promql
sum by (service, code) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Nếu metric thật dùng label `status_code` thay vì `code`, phải thay bằng label đúng. Tên metric và label trong bài là ví dụ; kiểm tra exposition/Explore trước khi áp dụng.

### 7.2. Tốc độ lỗi 5xx và tỷ lệ lỗi

Tốc độ lỗi 5xx:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[$__rate_interval])
)
~~~

Tỷ lệ lỗi raw từ 0 đến 1:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Đặt Unit **Percent (0.0–1.0)** để raw 0.02 hiển thị 2%. Nếu nhân biểu thức với 100, chọn Unit Percent (0–100). Cần xử lý trường hợp denominator bằng 0 hoặc metric vắng theo panel/alert policy; không mặc định chúng có nghĩa 0% lỗi.

### 7.3. Byte throughput

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total[$__rate_interval])
)
~~~

Đặt Unit **bytes/sec** hoặc đơn vị tương đương trong Grafana. Đừng đặt `bytes` vì kết quả rate là **bytes mỗi giây**.

### 7.4. CPU time consumption

~~~promql
sum by (instance) (
  rate(process_cpu_seconds_total[$__rate_interval])
)
~~~

Unit có thể hiển thị **seconds/second** hoặc một tỷ lệ CPU theo quy ước dashboard. Với nhiều CPU cores, giá trị tổng có thể vượt 1; nếu muốn phần trăm CPU theo một core hoặc theo tổng cores, phải định nghĩa mẫu số và scope rõ. Không đổi unit thành Percent rồi mặc định 1.0 là 100% của toàn máy.

### 7.5. increase() cho tổng trong cửa sổ

Tổng request tăng trong 1h theo service:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Dùng query kiểu **Instant** để Stat/Table thể hiện tổng ước tính trong khoảng dashboard. Tiêu đề ví dụ: “Requests trong khoảng đã chọn (increase)”. Đơn vị là **requests**, không phải requests/s.

Nếu muốn xem số lỗi trong mỗi 5 phút:

~~~promql
sum by (service) (
  increase(http_requests_total{code=~"5.."}[5m])
)
~~~

Đây là lượng tăng ước tính **trong mỗi cửa sổ 5 phút**, không phải tốc độ mỗi giây.

### 7.6. Dùng irate() có chủ đích

~~~promql
sum by (service) (
  irate(http_requests_total[$__rate_interval])
)
~~~

`irate()` hữu ích khi quan sát burst ở độ phân giải cao và có samples đủ dày. Nếu scrape interval 60s và dashboard query step 5s, nhiều evaluation times có thể dùng cùng hai samples cuối, đường có thể trông bậc thang. Với alert, spike ngắn có thể làm điều kiện chập chờn; dùng `rate()` và evaluation window theo SLO thường dễ kiểm soát hơn.

### 7.7. Kiểm tra resets

~~~promql
sum by (service, instance) (
  resets(http_requests_total[1h])
)
~~~

`resets()` đếm số lần counter giảm trong range theo cách Prometheus nhận diện reset. Có thể đặt một panel Table/Stat cạnh throughput để kiểm tra instance restart. `resets()` không tự cho biết lý do reset; đối chiếu Kubernetes pod restarts, deployment events và logs.

## 8. Biểu diễn counter histogram đúng ngữ nghĩa

Prometheus classic histogram thường xuất ra các series có hậu tố:

- `_bucket`: counter tích lũy số observations có giá trị nhỏ hơn hoặc bằng mỗi bucket boundary `le`.
- `_count`: counter tổng số observations.
- `_sum`: tổng các giá trị observations; với duration không âm, field này hoạt động như counter. Nếu histogram cho phép observations âm, `_sum` có thể giảm và không còn mang semantics counter đơn điệu.

Ví dụ histogram request duration:

~~~text
http_request_duration_seconds_bucket{le="0.1"}
http_request_duration_seconds_bucket{le="0.5"}
http_request_duration_seconds_bucket{le="1"}
http_request_duration_seconds_bucket{le="+Inf"}
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

Trong ví dụ request duration không âm, `_bucket`, `_count` và `_sum` đều hoạt động như counters, không phải gauge. Nếu muốn p95 trong cửa sổ 5 phút, áp dụng rate lên từng bucket trước rồi aggregate theo `le`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

Kết quả là p95 ước lượng của duration, unit **seconds**. Không cộng các bucket boundaries, không vẽ raw `_bucket` như thể chúng là request latency riêng lẻ và không áp dụng `increase()` rồi gọi kết quả là p95.

### 8.1. Tốc độ observations từ _count

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count[$__rate_interval])
)
~~~

Kết quả là observations/second (thường là requests/second nếu mỗi request tạo một observation). Đây là throughput của **observations được ghi**, không mặc định bằng tổng requests nếu instrumentation chỉ quan sát một phần request.

### 8.2. Mean duration từ _sum / _count

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[$__rate_interval])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[$__rate_interval])
)
~~~

Nếu mỗi observation là một request duration, kết quả là mean duration trong cửa sổ, đơn vị seconds. Mean có thể che tail latency; dùng quantile/histogram khi cần p95/p99. Đảm bảo numerator và denominator có cùng scope, labels và window.

### 8.3. Native histograms

Prometheus native histograms biểu diễn phân bố trong một sample histogram thay vì nhiều classic bucket series. Cách truy vấn/aggregate phụ thuộc Prometheus version, client instrumentation, scrape configuration và histogram functions được hỗ trợ. Không sao chép nguyên query classic `_bucket` sang native histogram. Kiểm tra schema và docs của phiên bản trước khi xây panel; nguyên tắc vẫn là giữ semantics histogram và không nhầm raw count với latency.

## 9. Cấu hình panel Grafana cho rate và increase

### 9.1. Time series cho throughput

1. Tạo panel, chọn Prometheus data source và query `sum by (service)(rate(...[$__rate_interval]))`.
2. Chọn visualization **Time series**.
3. Đặt Unit **requests/sec** hoặc đơn vị phù hợp với metric.
4. Legend nên giữ service/instance theo câu hỏi; tránh hiển thị hàng trăm pod khi chỉ cần tổng service.
5. Đặt title nêu rõ hàm và cửa sổ, ví dụ **Checkout throughput — rate 5m** nếu range thực là 5m, hoặc **rate $__rate_interval** nếu dùng macro động.
6. Kiểm tra tooltip, decimals, null handling và time range.
7. Dùng Query Inspector để xem query sau nội suy, step và range selector.

### 9.2. Stat cho tổng increase trong khoảng dashboard

1. Tạo panel Stat với query `sum by(service)(increase(counter[$__range]))`.
2. Chọn query type **Instant** để tính tại thời điểm kết thúc dashboard range.
3. Đặt Unit **requests** (hoặc bytes/messages tùy counter).
4. Đặt title như **Requests trong khoảng đã chọn — increase**.
5. Khi đổi time range từ 1h sang 24h, giá trị phải phản ánh lượng tăng ước tính trong khoảng mới.
6. Nếu bật Range query, hiểu rằng chart sẽ biểu diễn rolling increase ở mỗi evaluation point, không phải một con số tổng duy nhất.

### 9.3. Bar chart so sánh lượng tăng theo service

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Dùng query Instant với Bar chart hoặc Table để so sánh service trong cùng khoảng dashboard. Kiểm tra các service có cùng thời gian thu thập và không bị selector/permissions loại khỏi tập. Nếu một service không có samples, không tự gán 0.

### 9.4. Unit và tên panel là một phần của correctness

| Raw result | Unit hiển thị phù hợp | Title ví dụ |
| --- | --- | --- |
| 12.5 | requests/sec | Checkout requests/s — rate 5m |
| 45,230 | requests | Checkout requests — increase 1h |
| 1,048,576 | bytes/sec | Network receive — rate 5m |
| 0.025 | Percent (0.0–1.0) | HTTP 5xx ratio — rate 5m |
| 0.42 | seconds | Request duration mean — rate sum / rate count |
| 1 | resets | Counter resets — last 1h |

Unit chỉ đổi cách format, không thay raw numeric. Tên panel cần cho người đọc biết **rate hay increase, cửa sổ bao lâu và phạm vi label nào**.

## 10. Query type Range và Instant trong Grafana

### 10.1. Range query cho đường theo thời gian

Khi chọn **Range**, Grafana yêu cầu Prometheus đánh giá biểu thức tại nhiều evaluation timestamps trong time range của dashboard. Mỗi điểm có một range vector riêng.

Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Kết quả là một đường throughput theo thời gian. Mỗi điểm là rate trung bình trên cửa sổ tương ứng tại thời điểm đánh giá.

### 10.2. Instant query cho giá trị tại thời điểm cuối

Khi chọn **Instant**, Prometheus đánh giá biểu thức một lần tại evaluation time hiện tại của query (thường tương ứng cuối time range trong ngữ cảnh dashboard). Dùng cho Stat/Table khi muốn một giá trị tổng hợp.

Ví dụ:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Đây là tổng lượng counter tăng ước tính trong toàn bộ dashboard range tại điểm đánh giá đó. Nếu chọn Range thay vì Instant, Grafana có thể tạo một chuỗi **rolling increase** với mỗi điểm là cửa sổ dài bằng `$__range`.

### 10.3. Khi cần cả số hiện tại và lịch sử

Một dashboard có thể có hai panels:

- **Throughput hiện tại:** Instant query `sum(rate(counter[5m]))` với Stat.
- **Throughput lịch sử:** Range query `sum(rate(counter[$__rate_interval]))` với Time series.
- **Tổng trong khoảng đã chọn:** Instant query `sum(increase(counter[$__range]))` với Stat hoặc Table.

Không đặt cùng một query và title cho cả ba panel mà không giải thích ý nghĩa khác nhau.

## 11. Missing data, zero và no traffic

### 11.1. Không có sample không có nghĩa counter bằng 0

Một series có thể vắng do:

- Target chưa được scrape hoặc scrape lỗi.
- Metric chỉ được tạo sau khi có request đầu tiên.
- Process vừa restart và chưa có đủ hai samples.
- Label selector sai hoặc variable không khớp.
- Time range không chứa sample.
- Retention hoặc remote read/query path gặp vấn đề.
- Quyền data source/backend không cho xem dữ liệu.

Prometheus có thể trả **No data** khi range vector có ít hơn hai samples cho `rate()`/`increase()`. Không tự thay No data bằng 0 để panel trông ổn định.

### 11.2. Phân biệt ba trạng thái

| Trạng thái | Ý nghĩa | Cách thể hiện |
| --- | --- | --- |
| Counter rate = 0 | Có samples hợp lệ và không tăng trong window | Hiển thị 0 req/s |
| No data | Không có đủ dữ liệu phù hợp để tính | Hiển thị No data hoặc trạng thái thiếu dữ liệu |
| Query error | Backend/plugin/query không thực thi thành công | Hiển thị lỗi, kiểm tra query và quyền |

Một metric counter có thể **không tồn tại cho đến khi có sự kiện đầu tiên**. Nếu muốn thể hiện zero khi không có requests, có thể cần thiết kế metric/instrumentation hoặc PromQL fallback có kiểm soát; không dùng `or vector(0)` một cách máy móc vì nó có thể tạo một series zero không giữ đúng labels/service.

### 11.3. Scrape gap và stale samples

Nếu pod không scrape được trong 2 phút, `rate()` có thể không có đủ samples hoặc chỉ tính được từ các mẫu còn lại trong window. Với Stat dùng Last not null, panel có thể hiện một giá trị cũ như thể đó là hiện tại. Kết hợp:

~~~promql
up{job="checkout"}
~~~

và kiểm tra thời điểm sample cuối, target health, Query Inspector và panel time range. Giá trị rate cần được đọc cùng **freshness** của nguồn.

## 12. Chọn visualization và trình bày unit

### 12.1. Mapping câu hỏi sang panel

| Câu hỏi | Query | Visualization | Unit |
| --- | --- | --- | --- |
| Throughput theo thời gian | rate(counter) | Time series | requests/sec |
| Tổng request trong range | increase(counter[$__range]) Instant | Stat/Table | requests |
| So sánh tổng theo service | increase(counter[$__range]) Instant | Bar chart/Table | requests |
| Reset theo instance | resets(counter[1h]) | Table/Stat | resets |
| Tốc độ bytes | rate(bytes_total) | Time series | bytes/sec |
| Tốc độ observations histogram | rate(_count) | Time series | observations/sec |
| P95 latency | histogram_quantile(rate(_bucket)) | Time series | seconds |

### 12.2. Tránh legend gây hiểu nhầm

Một query:

~~~promql
sum by (service, instance) (
  rate(http_requests_total[$__rate_interval])
)
~~~

có thể tạo nhiều series cho mỗi service. Nếu panel tên “Checkout total throughput” nhưng legend chia theo instance, người xem có thể cộng bằng mắt và đọc nhầm. Nếu cần tổng service, aggregate `sum by(service)`; nếu cần phân rã instance, title/legend phải nói rõ.

Dùng display name để thêm ngữ cảnh, nhưng **không xóa label phân biệt cần cho việc điều tra**. Tooltip nên cho biết service, instance, environment, value và timestamp.

### 12.3. Thresholds và unit

- Rate có unit per-second; tăng 20 requests/s không giống tổng tăng 20 requests.
- Increase có unit đếm; không gắn unit requests/sec.
- Ratio từ 0–1 cần Percent (0.0–1.0), ratio nhân 100 cần Percent (0–100).
- CPU seconds per second có thể vượt 1 khi tổng nhiều cores; định nghĩa rõ nếu đổi thành percent.
- Bytes/sec cần dùng unit tốc độ dữ liệu, không phải bytes tích lũy.

Unit chỉ đổi cách format, không thay raw numeric. Một đường màu xanh không chứng minh query đúng scope hay counter không reset; hãy kiểm tra raw values, query và unit.

## 13. Kết hợp counter metrics với logs và traces

### 13.1. Metrics trả lời “bao nhiêu” và “tốc độ nào”

Prometheus counters giúp định lượng throughput, lỗi, retries, bytes hoặc số sự kiện. Rate và increase là phép diễn giải counter; chúng không chỉ ra request cụ thể gây ra lỗi.

### 13.2. Loki cung cấp bằng chứng từ log records

Một panel Loki có thể lọc lỗi theo service:

~~~logql
{service_name="checkout"}
| json
| level="error"
~~~

Log query trả các **log entries**; `count_over_time()` có thể đếm log entries trong range, còn metric query `rate()` trong LogQL có semantics của log-range metric. Không nhầm log line count với Prometheus request counter: một request có thể sinh nhiều log lines hoặc không có log do sampling/pipeline.

### 13.3. Tempo liên kết trace cụ thể

Nếu log có `trace_id` và Grafana đã cấu hình derived fields/data links, người vận hành có thể mở trace trong Tempo. Trace có thể được sample, chứa nhiều spans và có retention riêng. Một metric `rate(http_requests_total[5m])` tăng không có nghĩa mọi log/trace trong cùng 5 phút thuộc cùng requests.

**Quy trình điều tra:** phát hiện throughput/error rate bất thường → lọc Loki theo service/time range → lấy trace ID cụ thể → mở Tempo và kiểm tra spans/dependencies → đối chiếu deploy, pod restart và counter resets. Giữ cùng environment/service và time range khi chuyển giữa các nguồn.

### 13.4. Correlation không phải causal proof

Nếu error rate và log count cùng tăng, chúng có thể liên quan nhưng không chứng minh một lỗi cụ thể tạo mọi log entries. Đối chiếu request/trace ID, instrumentation, sampling và query scopes. Không join chỉ bằng timestamp rồi kết luận quan hệ một request–một log–một span.

## 14. Recording rules và alerting: tái sử dụng phép tính đúng nơi

### 14.1. Recording rule cho rate dùng chung

Nếu nhiều dashboards cần cùng throughput per service, Prometheus recording rule có thể lưu kết quả tính rate:

~~~yaml
groups:
  - name: checkout.rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Đây là ví dụ minh họa; cần xác minh rule file path, evaluation interval, labels và naming convention trong hệ thống thực. Recording rule giảm lặp query ở dashboard nhưng **không thay thế** kiểm tra scrape/reset semantics. Luôn tính rate trước sum.

### 14.2. Alert dựa trên rate/error ratio

Ví dụ điều kiện tỷ lệ 5xx vượt 5% trong 5 phút:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
~~~

Cần cấu hình alert rule riêng với evaluation interval, `for`, labels, annotations và No Data/Error policy. Query cần xử lý service không có traffic hoặc mẫu số bằng 0 theo chính sách. Không dùng panel transformation hoặc màu Stat như một alert rule.

### 14.3. irate() và alert nhạy với spike

`irate()` chỉ dùng hai samples mới nhất. Một burst ngắn có thể làm alert bật/tắt nhanh; khi evaluation interval và scrape cadence không phù hợp, kết quả khó ổn định. `rate()` trên cửa sổ có ý nghĩa nghiệp vụ thường dễ điều chỉnh cùng `for` hơn. Lựa chọn vẫn phụ thuộc yêu cầu phát hiện spike và tolerance của SLO.

### 14.4. Reset alert và process health

Có thể theo dõi:

~~~promql
sum by (service, instance) (
  resets(http_requests_total[1h])
)
~~~

Một reset không tự động là incident, nhất là sau deploy có kế hoạch. Kết hợp pod restart counts, deployment events, process uptime và logs để phát hiện restart bất thường. Đừng gửi alert chỉ vì `resets()>0` mà không xét lifecycle.

## 15. Tối ưu query và tránh sai semantics

### 15.1. Rate trước aggregate

Mẫu tốt:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Mẫu cần tránh cho counter reset:

~~~promql
rate(
  sum by (service) (http_requests_total) [5m]
)
~~~

Biểu thức thứ hai còn cần subquery để hợp lệ trong PromQL; ngay cả khi viết subquery, tổng raw counters có thể che reset của từng series trước khi rate xử lý. Hãy rate per-series trước, aggregate sau.

### 15.2. Tránh label cardinality không cần thiết

Không thêm `request_id`, `trace_id` hoặc user ID làm Prometheus labels chỉ để drilldown dashboard. Cardinality rất cao có thể làm tăng chi phí lưu trữ/query. Dùng exemplars, logs/traces và data links phù hợp để liên kết request cụ thể.

### 15.3. Query window không phải panel resolution

`$__rate_interval` xác định range vector window cho rate; `$__interval` và Min step ảnh hưởng query step. Panel rộng hơn hoặc dashboard range dài hơn có thể thay đổi step. Khi so hai panels, kiểm tra chúng có dùng cùng window và scrape interval assumptions không.

### 15.4. Giữ query đơn giản và có thể tái hiện

- Lọc service/environment trong selector trước khi tính.
- Dùng `sum by(service)` nếu cần tổng per service.
- Không aggregate trước rate.
- Đặt Unit/legend/title nói rõ hàm và cửa sổ.
- Dùng recording rules khi query được chia sẻ và có lợi ích vận hành.
- Lưu query mẫu và time range tuyệt đối khi báo cáo incident.
- Kiểm tra raw counter, rate, resets và target health khi số liệu bất thường.

## 16. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
| --- | --- | --- |
| Raw counter tăng đều, không thấy lúc traffic burst | Đang vẽ counter tích lũy | Dùng `rate()` để xem tốc độ theo thời gian |
| Đường counter giảm mạnh | Process restart/counter reset hoặc series labels đổi | Kiểm tra `resets()`, pod restart và deployment |
| Rate không có dữ liệu | Range window có ít hơn hai samples, scrape gap hoặc selector sai | Kiểm tra scrape interval, `$__rate_interval`, Query Inspector và `up` |
| Rate âm hoặc giảm bất thường | Dùng rate cho gauge, aggregation trước rate hoặc instrumentation không đúng | Xác minh metric type và thứ tự `rate` trước `sum` |
| Rate rất nhiễu | Window quá ngắn, dùng `irate`, scrape thưa | Tăng window, thử `rate` và kiểm tra query step |
| Rate mượt nhưng phát hiện chậm | Window quá dài | Chọn range ngắn hơn phù hợp scrape/SLO |
| Increase không phải số nguyên | Extrapolation và sample boundaries | Diễn giải là ước lượng trong window, không ép làm tròn vô căn cứ |
| Increase trong Stat thay đổi khi đổi time range | `$__range` đã đổi | Đây là hành vi mong muốn nếu panel thể hiện tổng trong khoảng đã chọn |
| Increase chart có vẻ bị lặp | Query Range với `increase(counter[$__range])` | Dùng Instant nếu cần một tổng duy nhất |
| Tổng service giảm khi một pod restart | Sum raw counter trước khi xử lý reset | Áp dụng `rate()`/`increase()` per-series rồi mới aggregate |
| 5xx ratio >100% hoặc sai ngưỡng | Numerator/denominator khác scope hoặc unit nhân 100 hai lần | Kiểm tra label match, raw ratio và unit |
| CPU rate vượt 1 | Tổng nhiều cores hoặc unit không đúng | Xác định per-core/per-host và mẫu số trước khi đổi percent |
| Không thấy service trong legend | Label selector, metric chưa xuất hiện hoặc variable stale | Kiểm tra series raw và variable options |
| Rate zero nhưng target down | Dữ liệu cũ, fallback zero hoặc thiếu trạng thái scrape | Đối chiếu `up`, freshness và No Data |
| Histogram p95 sai | Bucket query/aggregation sai hoặc nhầm classic/native | Dùng rate per bucket rồi aggregate theo `le`; kiểm tra schema |
| `resets()` tăng sau rollout | Restart có kế hoạch hoặc process crash | Đối chiếu deployment events, restart reason và logs |

### 16.1. Quy trình điều tra một panel counter

~~~mermaid
flowchart TD
  A[Counter panel bất thường] --> B{Metric thực sự là counter?}
  B -- Không --> C[Dùng gauge semantics phù hợp]
  B -- Có --> D{Query có rate/increase trước aggregate?}
  D -- Không --> E[Sửa thứ tự per-series rồi sum]
  D -- Có --> F{Range window và scrape interval phù hợp?}
  F -- Không --> G[Kiểm tra $__rate_interval, Min step, scrape config]
  F -- Có --> H{Có reset hoặc series churn?}
  H -- Có --> I[resets(), up, pod restart, deployment]
  H -- Không --> J[Kiểm tra labels, time range, query step và unit]
  I --> J
  J --> K[Đối chiếu logs/traces và lưu kết quả]
~~~

## 17. Bài thực hành A — tính rate, increase và irate khi counter reset

### 17.1. Dữ liệu mẫu

Một process scrape mỗi 30 giây, counter có các samples:

| Thời điểm | Counter |
| --- | ---: |
| 10:00:00 | 240 |
| 10:00:30 | 300 |
| 10:01:00 | 360 |
| 10:01:30 | 20 |
| 10:02:00 | 80 |

Giả định samples đúng tại ranh giới cửa sổ, không có scrape gap và counter reset đúng một lần.

### 17.2. Câu hỏi

1. Raw counter thay đổi như thế nào tại 10:01:30?
2. Tính lượng tăng được điều chỉnh qua các khoảng.
3. Tính tổng tăng sample-to-sample giữa sample đầu và sample cuối.
4. Tính tốc độ trung bình sample-to-sample theo requests/second.
5. `irate` tại 10:02:00 dùng hai samples nào?
6. Dãy mẫu có bao nhiêu lần reset?
7. Nếu vẽ raw counter trong Time series, người xem có thể hiểu sai điều gì?

### 17.3. Đáp án

~~~text
240 -> 300 : +60
300 -> 360 : +60
360 ->  20 : reset, phần sau reset hiện có +20
 20 ->  80 : +60

Tổng tăng ước tính = 60 + 60 + 20 + 60 = 200
Thời gian = 120 giây
rate trung bình = 200 / 120 = 1.6667 requests/second
irate cuối = (80 - 20) / 30 = 2 requests/second
resets = 1
~~~

Các con số là **ước lượng sample-to-sample** với boundaries khớp chính xác. Chúng giúp hiểu reset correction và cách tính tốc độ, nhưng không khẳng định output của `increase(counter[2m])` hay `rate(counter[2m])` bằng đúng các phép chia trên: range selector của Prometheus mở ở đầu, đóng ở cuối và các hàm có extrapolation. Raw counter giảm từ 360 xuống 20 do reset; không phải traffic âm hoặc 340 requests bị xóa.

**Tiêu chí đạt:** giải thích được reset correction, phân biệt average rate với irate từ hai samples cuối và nêu lý do không nên vẽ raw counter làm throughput.

## 18. Bài thực hành B — chọn rate hay increase cho hai panels

### 18.1. Bối cảnh

Trong 15 phút, counter `checkout_requests_total` tăng từ 1.000 lên 1.900; giả định không có reset, samples đủ và cửa sổ đúng ranh giới.

**Yêu cầu panel:**

- Panel A: đường throughput mỗi giây trong 15 phút.
- Panel B: một con số tổng request được xử lý trong toàn bộ 15 phút.
- Panel C: số requests trong mỗi cửa sổ trượt 5 phút nếu đội SRE muốn theo dõi volume theo thời gian.

### 18.2. Query gợi ý

**Panel A — Range query, Time series:**

~~~promql
rate(checkout_requests_total[$__rate_interval])
~~~

Unit requests/sec. Nếu counter tăng đều 900 requests trong 900 giây, rate trung bình đơn giản xấp xỉ 1 request/second.

**Panel B — Instant query, Stat:**

~~~promql
increase(checkout_requests_total[$__range])
~~~

Unit requests. Với time range 15m, kết quả ước lượng xấp xỉ 900 requests trong điều kiện giả định.

Đây là mức tăng sample-to-sample theo giả định bài tập; output PromQL thực tế có thể khác do range selector mở ở đầu và thuật toán extrapolation của `increase()`.

**Panel C — Range query, Time series:**

~~~promql
increase(checkout_requests_total[5m])
~~~

Mỗi điểm biểu diễn lượng tăng ước tính trong cửa sổ 5 phút trượt. Unit requests/5m (không phải requests/s). Nếu muốn tốc độ, dùng rate thay thế.

### 18.3. Câu hỏi phản biện

1. Vì sao Panel B cần Instant để thể hiện một tổng duy nhất?
2. Nếu Panel C đổi từ `increase` sang `rate`, unit và ý nghĩa thay đổi thế nào?
3. Nếu dashboard time range từ 15m đổi thành 24h, Panel B có thay đổi không?
4. Nếu counter reset trong 15 phút, raw delta 1.900 − 1.000 có còn đúng không?
5. Nếu chỉ có một sample trong range, có thể kết luận zero requests không?

**Gợi ý:** Panel B dùng `$__range` nên thay đổi theo dashboard time range; Panel C là rolling window cố định 5m; `rate` trả per-second, `increase` trả lượng tăng trong cửa sổ; raw delta bỏ qua reset và scrape/extrapolation; một sample không đủ tính rate/increase.

## 19. Checklist trước khi phát hành panel counter

- [ ] Đã xác minh metric là counter hay gauge từ instrumentation/exporter, không chỉ nhìn tên.
- [ ] Raw counter được dùng cho mục đích tích lũy/kiểm tra, không nhầm là throughput.
- [ ] Throughput dùng `rate()` với range window phù hợp.
- [ ] `increase()` được dùng cho lượng tăng trong cửa sổ, có title và unit rõ.
- [ ] `irate()` chỉ dùng khi cần độ nhạy từ hai samples cuối và chấp nhận dao động.
- [ ] Rate/increase được tính trên từng series trước khi aggregate.
- [ ] Labels giữ đúng population và dimension cần cho câu hỏi.
- [ ] Scrape interval trong Grafana data source/Min step phản ánh cấu hình thực tế.
- [ ] Range window có đủ samples; `$__rate_interval` được dùng khi thích hợp.
- [ ] Phân biệt `$__interval`, `$__rate_interval`, query step và `$__range`.
- [ ] Query Instant/Range được chọn đúng với Stat tổng hoặc Time series lịch sử.
- [ ] Counter resets, series churn, pod restarts và target health được xem xét.
- [ ] No data, zero và query error không bị đánh đồng.
- [ ] Unit requests/s, requests, bytes/s, seconds và Percent phù hợp raw value.
- [ ] Error ratio dùng numerator/denominator cùng scope, window và labels.
- [ ] Classic histogram bucket được rate trước aggregate theo `le`; không nhầm buckets với raw durations.
- [ ] Raw histogram `_count`/`_sum` được hiểu là counters.
- [ ] Alert rule và recording rule có query semantics độc lập, không phụ thuộc panel colors.
- [ ] Dashboard có legend/title/time range rõ và Query Inspector đã được kiểm tra.
- [ ] Khi điều tra, logs/traces được liên kết bằng IDs/fields phù hợp, không chỉ join theo timestamp.
- [ ] Query đã được kiểm thử sau khi đổi variables, service, environment và time range.

**Kết luận:** `rate()` diễn tả tốc độ tăng trung bình mỗi giây, `increase()` diễn tả lượng tăng ước tính trong một cửa sổ, `irate()` phản ánh thay đổi từ hai samples mới nhất, còn raw counter là tổng tích lũy. Để biểu diễn đúng, hãy **xử lý reset per-series trước khi aggregate**, chọn range theo scrape interval và query resolution, cấu hình Instant/Range đúng mục đích và gắn unit chính xác. Một panel tốt cho biết người xem đang nhìn **tốc độ, lượng tăng hay tổng tích lũy**.

## 20. Tài liệu tham khảo chính thức

- Prometheus — Query functions (`rate`, `irate`, `increase`, `resets`): https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Querying basics và range vectors: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Metric types: https://prometheus.io/docs/concepts/metric_types/
- Prometheus — Instrumentation practices: https://prometheus.io/docs/practices/instrumentation/
- Prometheus — Recording rules: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — Prometheus template variables: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — Prometheus data source macros: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/#use-interval-and-range-variables
- Grafana — Configure standard field options and units: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/
- Grafana — Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Grafana — Loki metric queries: https://grafana.com/docs/loki/latest/query/metric_queries/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/

Tên metric, labels và dữ liệu trong ví dụ là **minh họa**. Khi áp dụng, kiểm tra Prometheus exposition, scrape interval, data source configuration, Grafana version và kết quả thực tế trong Query Inspector. Không tuyên bố đã kiểm thử backend nếu chỉ mới kiểm tra bằng bảng số liệu giả định.
