# rate để tính tốc độ tăng trung bình của counter và xử lý đặt lại

Trong Prometheus, Counter thường ghi **tổng số sự kiện từ khi tiến trình bắt đầu**, chẳng hạn tổng HTTP requests, lỗi xử lý, bytes gửi hoặc số tác vụ hoàn thành. Giá trị Counter hữu ích để tích lũy sự kiện nhưng **không trực tiếp trả lời câu hỏi “mỗi giây đang xảy ra bao nhiêu sự kiện?”**. Để tính tốc độ trung bình mỗi giây từ các mẫu Counter theo thời gian và xử lý tình huống tiến trình khởi động lại làm giá trị giảm về mức ban đầu, PromQL cung cấp hàm **rate()**.

Bài thuộc chương **Hàm PromQL** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức kết nối trực tiếp hoạt động scrape, dữ liệu chuỗi thời gian trong TSDB, thiết kế nhãn, PromQL, Grafana, recording/alerting rules và hiệu năng query. Nội dung đi từ cách tính trực giác đến cách Prometheus điều chỉnh **Counter reset**, ngoại suy ở biên cửa sổ, xử lý dữ liệu thiếu và so sánh với **increase()**, **irate()**, **delta()**.

**Sau bài học, bạn có thể:**

- Viết đúng **rate(counter_metric[5m])** và giải thích đơn vị kết quả.
- Nhận diện một Counter bị reset, hiểu giới hạn của cơ chế bù reset và cách quan sát với **resets()**.
- Đọc biểu đồ rate khi scrape thiếu mẫu, khoảng thời gian bị lệch hoặc exporter ngừng cung cấp metrics.
- Viết đúng phép tổng trên nhiều instances: **sum(rate(...))**, không tính rate sau khi cộng Counter.
- Dùng rate với Counter, classic/native Histogram; tránh áp dụng sai cho Gauge hoặc metric hỗn hợp.
- Xây dựng recording rules, alerting rules, dashboard Grafana và bài kiểm chứng thực tế.

## 1. Counter và câu hỏi “tốc độ tăng” khác nhau thế nào?

### 1.1. Counter là tổng tích lũy, không phải tốc độ

Giả sử một service xuất:

~~~text
# HELP checkout_requests_total Total requests handled by checkout
# TYPE checkout_requests_total counter
checkout_requests_total{job="checkout",instance="checkout-1:8080",method="GET"} 1200
~~~

Giá trị **1200** biểu thị số lượt được Counter ghi nhận từ thời điểm Counter bắt đầu (hoặc từ sau lần reset gần nhất). **Nó không có nghĩa 1200 requests/giây**. Nếu ở lần scrape sau giá trị thành 1230, có thể 30 requests đã được ghi thêm giữa hai thời điểm, nhưng cần biết **khoảng thời gian thực** giữa các mẫu mới suy ra tốc độ.

Với hai mẫu:

| Thời điểm | Counter | Tăng quan sát được | Khoảng thời gian |
|---|---:|---:|---:|
| 12:00:00 | 1.200 | – | – |
| 12:01:00 | 1.260 | 60 | 60 giây |

Tốc độ trung bình trực giác:

\[
\text{tốc độ/giây} = \frac{1260-1200}{60} = 1 \text{ request/giây}
\]

Nếu trong một phút kế tiếp Counter tăng 180, tốc độ trung bình trong khoảng đó là **3 requests/giây**, không phải “giá trị mới nhất của Counter chia 60”. Counter là tổng tích lũy, còn **rate** đo mức tăng theo thời gian.

### 1.2. Cú pháp PromQL

~~~promql
rate(checkout_requests_total{job="checkout"}[5m])
~~~

Đọc từ trong ra ngoài:

1. **checkout_requests_total**: tên Counter cần tính.
2. **{job="checkout"}**: chọn những series có nhãn job phù hợp.
3. **[5m]**: chọn các mẫu trong cửa sổ 5 phút ngay trước thời điểm đánh giá.
4. **rate(...)**: tính **tốc độ tăng trung bình mỗi giây** cho từng series Counter trong cửa sổ, có xử lý reset và ngoại suy.

Kết quả là **instant vector** gồm một giá trị tốc độ float cho mỗi series phù hợp (đối với Counter thông thường). Ví dụ giả định:

~~~text
{job="checkout",instance="checkout-1:8080",method="GET"}  1.4
{job="checkout",instance="checkout-2:8080",method="GET"}  0.9
~~~

Nghĩa là hai instances lần lượt có tốc độ trung bình khoảng **1,4 và 0,9 requests/giây** trong cửa sổ 5 phút, **không phải 1,4 hoặc 0,9 requests tổng cộng**.

### 1.3. Đơn vị kết quả

Nếu Counter là:

| Metric Counter | Counter đo tổng gì? | rate trả đơn vị |
|---|---|---|
| **http_requests_total** | Số HTTP requests | requests/giây |
| **errors_total** | Số lỗi | lỗi/giây |
| **network_transmit_bytes_total** | Tổng bytes truyền | bytes/giây |
| **processed_jobs_total** | Số jobs xử lý | jobs/giây |
| **http_request_duration_seconds_count** | Số lượt quan sát duration | quan sát/giây |
| **http_request_duration_seconds_sum** | Tổng số giây duration được quan sát, khi các quan sát không âm | giây duration/giây thời gian |

**rate() không tự thay đổi đơn vị trong tên metric**; tên Counter đầu vào vẫn thường có hậu tố **_total**, còn output chỉ là giá trị biểu thức. Khi tạo recording rule, nên đặt tên phản ánh tốc độ và cửa sổ, ví dụ **job:http_requests:rate5m**, để người đọc không nhầm với tổng tích lũy.

### 1.4. Phân biệt với việc lấy giá trị hiện tại hoặc dùng Gauge

~~~promql
checkout_requests_total{job="checkout"}
~~~

trả tổng tích lũy hiện tại của Counter, hữu ích để quan sát giá trị thô nhưng không diễn giải thành request rate.

~~~promql
rate(checkout_requests_total{job="checkout"}[5m])
~~~

trả tốc độ trung bình mỗi giây.

Một Gauge như:

~~~text
checkout_active_connections{instance="checkout-1:8080"} 17
~~~

đo **số kết nối đang mở ở một thời điểm**. Dùng **rate(checkout_active_connections[5m])** sẽ xử lý mọi lần giảm như reset Counter, thường gây kết quả vô nghĩa. Nếu muốn mức kết nối trung bình theo thời gian dùng:

~~~promql
avg_over_time(checkout_active_connections[5m])
~~~

Nếu thật sự muốn tốc độ biến thiên có dấu của Gauge, xem **deriv()** hoặc **delta()** theo mục đích; không thay thế đơn giản bằng rate().

## 2. rate() xử lý một dãy mẫu như thế nào?

### 2.1. Ba bước tư duy cốt lõi

Với Counter float, có thể hiểu rate qua ba việc:

1. **Lấy các sample trong khoảng [5m]** của mỗi time series đã được selector chọn.
2. **Phát hiện các lần giảm Counter giữa hai sample liên tiếp**, xem đó là reset và điều chỉnh mức tăng.
3. **Ước lượng tốc độ/giây**, gồm cơ chế ngoại suy ở biên cửa sổ để bù việc các lần scrape không khớp chính xác với hai đầu cửa sổ, hoặc một số mẫu bị bỏ lỡ.

~~~mermaid
flowchart LR
  S["Selector: requests_total{job=checkout}[5m]"] --> V["Dữ liệu range vector mỗi series"]
  V --> R["Phát hiện Counter reset"]
  R --> E["Ngoại suy biên cửa sổ"]
  E --> RATE["Tốc độ tăng trung bình / giây"]
  RATE --> A["Grafana, recording rules, alerts"]
~~~

Đây là mô hình khái niệm; **không nên cố triển khai hàm rate bằng phép lấy mẫu cuối trừ mẫu đầu rồi chia thời gian** khi cần tái hiện đúng kết quả Prometheus. Những heuristic ngoại suy, reset và ngoại lệ histogram có thể làm kết quả khác phép tính tay.

### 2.2. Ví dụ Counter tăng đều, không reset

Giả sử các sample cách đều 60 giây:

| Thời điểm | checkout_requests_total |
|---|---:|
| 12:00 | 100 |
| 12:01 | 160 |
| 12:02 | 220 |
| 12:03 | 280 |
| 12:04 | 340 |
| 12:05 | 400 |

Trong khoảng từ 12:00 đến 12:05, Counter tăng:

~~~text
400 - 100 = 300 requests
300 / 300 giây = 1 request/giây
~~~

Nếu các sample bao phủ chính xác khoảng quan sát, tốc độ trực giác là **1 request/giây**. Với PromQL:

~~~promql
rate(checkout_requests_total[5m])
~~~

kết quả thường xấp xỉ **1** khi Counter tăng đều và scrape đúng nhịp.

**Lưu ý quan trọng:** range selector PromQL có khoảng bắt đầu **mở** và kết thúc **đóng**. Nếu đánh giá chính xác lúc **12:05**, cửa sổ **(12:00, 12:05]** có thể **không chứa sample đúng 12:00**. Hàm sử dụng những sample thực sự có trong cửa sổ và ngoại suy theo quy tắc của Prometheus. Vì vậy bảng sáu mốc ở đây là hình dung trực giác, **không phải cam kết mỗi câu query cụ thể sẽ lấy đủ cả sáu điểm**.

### 2.3. Cửa sổ trượt khi vẽ biểu đồ

Khi Grafana thực hiện range query biểu thức:

~~~promql
rate(checkout_requests_total[5m])
~~~

tại mỗi timestamp đánh giá **t**, Prometheus lại xét các samples trong **5 phút trước t**. Ví dụ 12:05 xét cửa sổ gần 12:00–12:05, 12:06 xét gần 12:01–12:06. Kết quả là đường biểu đồ tốc độ trung bình của các **cửa sổ trượt**, không phải một điểm đo request rate tức thời tại một giây duy nhất.

Cửa sổ dài làm đường rate **mượt hơn nhưng phản ứng chậm hơn với đột biến**. Cửa sổ ngắn phản ứng nhanh nhưng dễ nhiễu hoặc thiếu đủ mẫu khi scrape chậm/gián đoạn.

## 3. Counter reset: điều gì xảy ra khi tiến trình khởi động lại?

### 3.1. Dãy giá trị có reset

Counter bình thường chỉ tăng, ngoại trừ khi tiến trình khởi động lại hoặc có một **reset hợp lệ**. Giả sử số liệu:

| Thời điểm | Counter | Diễn giải |
|---|---:|---|
| 12:00 | 120 | Đang chạy |
| 12:01 | 130 | +10 |
| 12:02 | 140 | +10 |
| 12:03 | 3 | Tiến trình đã reset, có 3 sự kiện sau reset |
| 12:04 | 13 | +10 |
| 12:05 | 23 | +10 |

Nếu lấy mẫu cuối trừ mẫu đầu:

~~~text
23 - 120 = -97
~~~

kết quả **âm**, không có nghĩa hệ thống xử lý âm 97 requests. Đây là lỗi thường gặp khi dùng **delta()** hoặc viết phép trừ thủ công cho Counter.

**rate() phát hiện đoạn 140 → 3 là một lần giảm và điều chỉnh**. Với phép tính trực giác trên các đoạn quan sát:

~~~text
120 -> 130: +10
130 -> 140: +10
140 ->   3: reset; giả sử sau reset bắt đầu từ 0, cộng +3
  3 ->  13: +10
 13 ->  23: +10
Tổng mức tăng quan sát có điều chỉnh: 43
~~~

Khoảng giữa mẫu đầu và cuối là **300 giây**, nên tốc độ trực giác khoảng:

~~~text
43 / 300 ≈ 0,1433 request/giây
~~~

**43 và 0,1433 là phép minh họa mức tăng giữa các sample được liệt kê.** Kết quả **rate()** trên một cửa sổ đánh giá cụ thể còn phụ thuộc mẫu nào thực sự nằm trong range selector, thời điểm đánh giá và ngoại suy biên. Không coi bảng minh họa là dự đoán chính xác mọi timestamp của query.

### 3.2. Prometheus biết gì và không biết gì khi reset?

Với Counter float, khi một sample **giảm so với sample trước**, rate xử lý như reset. Thông thường mô hình cho rằng Counter mới khởi đầu ở 0 rồi tăng lên giá trị sau reset.

Tuy nhiên Prometheus **không thể thấy các sự kiện bị bỏ lỡ giữa hai lần scrape**. Nếu tiến trình tăng 10 rồi reset giữa hai lần scrape, không có sample thể hiện mức tăng 10 trước reset thì rate **không thể tái tạo chính xác số sự kiện đó**. Việc điều chỉnh reset là ước lượng hữu ích, **không phải phép khôi phục lịch sử không được đo**.

Trường hợp phức tạp hơn: Counter reset rồi tăng nhanh tới giá trị **cao hơn** sample cũ trước lần scrape tiếp theo. Vì không thấy giá trị giảm, Prometheus có thể **không phát hiện reset** từ dãy float samples. Do đó cần scrape interval phù hợp, kết hợp các metric như **process_start_time_seconds** hoặc telemetry khởi động lại để điều tra.

### 3.3. Công cụ tìm reset: resets()

~~~promql
resets(checkout_requests_total{job="checkout"}[1h])
~~~

**resets()** đếm số lần Counter **giảm giữa các sample được quan sát** trong một giờ. Với chuỗi ví dụ có một lần 140 → 3 nằm trong cửa sổ, về mặt quan sát có một reset. Nếu tiến trình reset nhiều lần giữa hai scrape mà không có mẫu chứng minh, resets() cũng không tự biết đầy đủ số lần.

Để tìm những instances Counter có reset:

~~~promql
resets(checkout_requests_total{job="checkout"}[1h]) > 0
~~~

Nhớ rằng **resets() của Counter float** dựa vào việc giá trị giảm; nó **không trực tiếp chứng minh nguyên nhân là pod crash**. Giá trị có thể giảm do lỗi instrumentation, collector thay đổi nguồn dữ liệu, exporter restart hoặc lỗi nhãn/danh tính series. Cần đối chiếu restart events, logs và các metrics tiến trình.

### 3.4. Khi reset nhiều lần, đừng dựa vào phép trừ hai sample cuối

~~~promql
checkout_requests_total
~~~

là giá trị tích lũy sau lần reset gần nhất, có thể nhỏ ngay sau restart.

~~~promql
rate(checkout_requests_total[5m])
~~~

sử dụng nhiều sample trong cửa sổ và cơ chế điều chỉnh reset.

~~~promql
increase(checkout_requests_total[5m])
~~~

cho lượng tăng **ước tính** trong 5 phút, cũng xử lý reset. Không dùng:

~~~promql
checkout_requests_total - checkout_requests_total offset 5m
~~~

như một cách thay thế rate/increase khi metric có khả năng reset. Phép trừ đơn giản không có xử lý Counter reset và cũng có các khác biệt về lookup/staleness.

### 3.5. Không phải mọi giá trị giảm đều là Counter reset thật

Nếu một metric được khai báo là Counter nhưng giá trị giảm do:

- Query một nguồn dữ liệu bên ngoài thay đổi phạm vi đếm.
- Exporter đổi sang một instance khác mà vẫn dùng **cùng bộ nhãn**.
- Một cache làm mất số đếm hoặc bị ghi lại sai.
- Merge nhiều Counter ở instrumentation và bỏ nhãn phân biệt nguồn.
- Đọc sai kiểu **Gauge** rồi đặt tên hậu tố **_total**.

PromQL có thể xem mức giảm đó như reset và tạo một **rate không phản ánh lưu lượng thực**. Hàm rate không chữa được sai thiết kế metric. Việc bảo đảm **Counter tăng đơn điệu trong suốt vòng đời của một series, ngoại trừ reset hợp lệ**, vẫn là trách nhiệm của instrumentation và thiết kế nhãn.

## 4. rate khác phép chia đơn giản ở biên cửa sổ

### 4.1. Scrape không luôn khớp thời gian query

Giả sử bạn hỏi rate **trong 5 phút** từ 12:00 đến 12:05, nhưng hai mẫu đầu/cuối quan sát được nằm tại:

~~~text
12:00:15    Counter = 1.000
...
12:04:45    Counter = 1.090
~~~

Tổng tăng quan sát giữa hai mẫu là **90**, thời gian giữa chúng **270 giây**. Tốc độ trực giác giữa các mẫu là **90 / 270 ≈ 0,333 requests/giây**.

Prometheus **ngoại suy** tốc độ về hai ranh giới của cửa sổ nếu các mẫu có khoảng cách phù hợp. Vì vậy bạn có thể thấy tốc độ tương đương **~0,333 requests/giây** và **increase(...[5m]) ≈ 100**, chứ không đơn giản là 90 requests. Điều này **không có nghĩa Prometheus đã thực sự nhìn thấy 100 sự kiện**: đó là ước tính dựa trên mẫu trong cửa sổ.

### 4.2. Vì sao increase có thể là số thập phân với Counter nguyên?

Một Counter đếm requests thường chỉ tăng số nguyên. Nhưng:

~~~promql
increase(checkout_requests_total[5m])
~~~

có thể trả **42,7** thay vì 42 hay 43 vì nó dùng **rate được ngoại suy theo chiều dài cửa sổ**. Điều này bình thường theo thiết kế; không coi kết quả thập phân là bằng chứng Counter bị hỏng.

**Về ngữ nghĩa:**

~~~promql
increase(checkout_requests_total[5m])
~~~

tương đương việc tính tốc độ trung bình/giây rồi nhân **300 giây** cho cửa sổ 5 phút. Khi làm recording rules, Prometheus khuyến nghị ưu tiên lưu **rate** theo đơn vị/giây, vì các biểu thức sau đó có thể tái sử dụng nhất quán.

### 4.3. Scrape bị thiếu và giới hạn ngoại suy

Các scrape có thể trễ hoặc bị thiếu do:

- Network timeout, exporter không phản hồi.
- Prometheus quá tải hoặc scrape deadline bị vượt.
- Target rollout/restart, discovery thay đổi.
- Exporter trả dữ liệu sai định dạng hoặc vượt **sample_limit**/**body_size_limit**.
- Pod/instance biến mất làm series cũ stale.

rate() có thể bù một số lệch nhịp hoặc mẫu thiếu thông qua ngoại suy, nhưng **không tự tạo lại dữ liệu hoàn toàn vắng**. Nếu cửa sổ không có đủ mẫu phù hợp, một series sẽ không cho kết quả rate đáng tin cậy hoặc bị loại khỏi output.

Không coi **rate=0** và **không có kết quả rate** là giống nhau. Giá trị 0 có thể nghĩa Counter không tăng trong khoảng có mẫu hợp lệ; vector rỗng có thể nghĩa metric vắng, scrape hỏng, selector sai, sample thiếu hoặc dữ liệu stale.

### 4.4. Tối thiểu hai mẫu và chất lượng cửa sổ

Với Counter float thông thường, rate() cần ít nhất **hai sample phù hợp** trong cửa sổ để ước lượng xu hướng. Một cửa sổ 15 giây trong khi scrape interval cũng là 15 giây có thể không lấy đủ hai mẫu do khoảng **(start, end]**, jitter và missed scrapes.

Khi muốn tính rate ổn định:

- Chọn cửa sổ đủ dài so với **scrape_interval**.
- Giữ buffer cho scrape jitter và các lần scrape trễ.
- Cân bằng phản ứng nhanh và mức nhiễu.
- Kiểm tra số sample thực tế, **up**, **scrape_duration_seconds** khi query rỗng.
- Không tăng cửa sổ đến vài giờ một cách vô thức nếu alert phải phát hiện sự cố trong vài phút.

Một heuristic thực hành hay dùng là cửa sổ ít nhất khoảng **4 lần scrape interval** khi phù hợp tải và nhu cầu; đây là **quy tắc kinh nghiệm**, không phải điều kiện bắt buộc của hàm. Với interval 15 giây, cửa sổ 1–5 phút thường dễ có đủ mẫu hơn [15s]; với interval 60 giây, [1m] thường quá ngắn.

### 4.5. Grafana $__rate_interval

Trong datasource Prometheus của Grafana, **$__rate_interval** là biến hỗ trợ chọn cửa sổ rate theo scrape interval/độ phân giải query. Ví dụ:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

**$__rate_interval không phải cú pháp PromQL thuần** và không nên dán nguyên vào Prometheus expression browser nếu chưa được Grafana nội suy. Mặc dù tiện cho dashboard, vẫn nên kiểm tra scrape interval, query step, khung thời gian hiển thị và các series bị thiếu khi thay đổi độ phân giải.

Với alerting và recording rules được vận hành trực tiếp trong Prometheus, chọn cửa sổ tường minh (ví dụ [5m]) phù hợp với SLO và yêu cầu đánh giá; không phụ thuộc vào template variable của Grafana.

## 5. Luôn tính rate trước khi tổng hợp nhiều Counter series

Một ứng dụng thường có nhiều replicas hoặc nhiều nhãn phân loại. Bạn có thể muốn tổng request rate của toàn dịch vụ. **Thứ tự đúng là tính rate cho từng Counter series trước, sau đó cộng các tốc độ.** Đảo ngược thứ tự có thể che lấp một reset hoặc làm một lần restart xuất hiện như lưu lượng tăng đột biến.

### 5.1. Câu đúng và câu sai

**Đúng:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Mỗi Counter theo instance, method, route, code được rate độc lập rồi cộng lại, giữ nhãn **job**.

**Sai về ý tưởng:**

~~~promql
rate(
  (sum by (job) (http_requests_total{job="checkout"}))[5m:]
)
~~~

Đây là ví dụ dùng subquery để thể hiện ý tưởng **cộng Counter trước rồi mới rate**. Dù cú pháp subquery có thể hợp lệ, tổng Counter theo job không còn bảo toàn reset riêng lẻ của từng instance. **Không dùng công thức này làm tổng request rate**.

Cũng lưu ý viết:

~~~promql
rate(sum(http_requests_total)[5m])
~~~

không phải cách thông thường hợp lệ để biến kết quả một aggregation tức thời thành range vector: range selector **[5m]** được áp lên vector selector, còn subquery có cú pháp **[5m:]** khi cần biểu thức theo thời gian. Tuy nhiên việc dùng subquery không sửa được lỗi ngữ nghĩa **sum trước rate**.

### 5.2. Chứng minh bằng hai replicas

Giả sử A và B cùng chạy, A restart giữa các mẫu:

| Thời điểm | Counter A | Counter B | Tổng Counter thô A+B |
|---|---:|---:|---:|
| t0 | 100 | 200 | 300 |
| t1 | 110 | 220 | 330 |
| t2 | 0 *(A reset)* | 240 | 240 |
| t3 | 10 | 260 | 270 |

**Tính từng Counter đúng:**

- A: tăng 100→110 là +10; sau reset về 0 rồi tăng đến 10 là +10; tổng tăng quan sát đã điều chỉnh khoảng **20**.
- B: tăng 200→260 là **+60**.
- Tổng mức tăng hợp lý giữa các mốc: **80**.

**Nếu cộng raw Counter trước:** dãy tổng là **300, 330, 240, 270**. Lần giảm 330→240 bị nhầm thành **reset của Counter tổng**, nên phép bù reset có thể cộng nhầm mức giảm này như một lần Counter mới bắt đầu từ 0. Theo mô hình điều chỉnh reset đơn giản:

~~~text
Tăng giả = 270 - 300 + 330 = 300
Tăng đúng sau rate riêng từng series ≈ 80
~~~

Số 300 lớn hơn rất nhiều mức tăng thực được quan sát. Các con số này minh họa lỗi **mất danh tính reset khi tổng hợp**; kết quả thực tế của PromQL còn có ngoại suy cửa sổ. Kết luận vẫn giữ nguyên: **rate trước, aggregate sau**.

### 5.3. Những cách tổng hợp phổ biến

**Tổng requests/giây toàn bộ checkout:**

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**Theo service, giữ các nhãn quan trọng:**

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**Theo HTTP route và phương thức:**

~~~promql
sum by (route, method) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**Theo instance để kiểm tra hot spot:**

~~~promql
sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Điểm chung: **rate** được áp dụng riêng cho từng counter series trước **sum by(...)**. Sau khi tổng hợp, những nhãn không nằm trong **by(...)** bị loại khỏi output; đây là chủ đích của phép tổng hợp, không phải tự sửa nhãn nguồn trong TSDB.

### 5.4. Nhóm theo nhãn có ý nghĩa, tránh double-count

Hai Prometheus HA có thể cùng scrape một target. Nếu dashboard truy vấn một backend tập trung không deduplicate dữ liệu HA, phép:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

có thể **đếm gấp đôi** lưu lượng thực. Hàm rate tự xử lý Counter reset của một series, **không tự nhận ra hai series replica đang đo cùng một workload**. Phải dùng cơ chế dedup của backend/query layer hoặc thiết kế chọn nguồn có chủ đích.

Ngược lại, nếu hai series là **hai instances phục vụ traffic khác nhau**, bạn thường phải cộng cả hai. Không xóa nhãn instance/replica một cách mù quáng trước ingest, vì có thể gây collision hoặc mất khả năng phân biệt reset.

### 5.5. Khi metadata thay đổi giữa các lần scrape

Nếu label **pod**, **instance**, **route** hoặc **deployment** thay đổi, Prometheus xem đó là **một series mới**. rate không nối liền lịch sử của hai series có labelsets khác nhau chỉ vì người dùng tin đó là “cùng dịch vụ”.

Trong quá trình rollout, một series cũ có thể stale và một series mới chưa có hai mẫu đủ để rate. Tổng rate toàn service có thể giảm hoặc bị khoảng trống ngắn dù lưu lượng thực chưa giảm. Cần chọn nhãn ổn định phù hợp, cửa sổ đủ dài và đối chiếu số targets/scrape success khi diễn giải dashboard.

## 6. So sánh rate(), increase(), irate(), delta() và deriv()

Đây là những hàm nhìn giống nhau nhưng trả lời các câu hỏi khác nhau. Chọn sai có thể làm Grafana hoặc alerting báo sai.

| Hàm | Đầu vào phù hợp | Kết quả chính | Reset? | Dùng khi |
|---|---|---|---|---|
| **rate(counter[5m])** | Range vector của Counter | Trung bình **mức tăng/giây** | Có điều chỉnh | Request/error/byte throughput, alerting |
| **increase(counter[5m])** | Range vector của Counter | **Tổng mức tăng ước tính** trong 5 phút | Có điều chỉnh | “Bao nhiêu requests trong cửa sổ?” |
| **irate(counter[5m])** | Range vector của Counter | Tốc độ/giây dựa trên **hai sample cuối** | Có điều chỉnh giữa hai mẫu | Biểu đồ biến động nhanh |
| **delta(gauge[5m])** | Range vector của Gauge | Mức thay đổi có dấu trong cửa sổ | Không theo Counter | Gauge tăng/giảm bao nhiêu |
| **deriv(gauge[5m])** | Range vector của Gauge | Độ dốc tuyến tính xấp xỉ theo giây | Không theo Counter | Gauge có xu hướng tăng/giảm ra sao |
| **resets(counter[1h])** | Range vector của Counter | Số lần reset quan sát được | Phát hiện | Chẩn đoán restart/instrumentation |

### 6.1. rate so với increase

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

trả tốc độ **requests/giây**.

~~~promql
increase(http_requests_total{job="checkout"}[5m])
~~~

trả mức tăng **requests trong 5 phút** (ước tính, có thể là số thập phân).

Trong mô hình PromQL:

~~~text
increase(counter[5m]) ≈ rate(counter[5m]) × 300 giây
~~~

Đây là quan hệ ngữ nghĩa chính thức của hàm, không phải sự khẳng định sẽ đếm đúng tuyệt đối từng event trong cửa sổ khi có missed scrapes và ngoại suy.

**Dùng rate cho recording rules** thường linh hoạt hơn: kết quả giữ đơn vị chuẩn trên giây, không buộc mọi consumer dùng một cửa sổ để tính tổng. Dùng increase khi báo cáo con số tăng ước tính trong một khoảng cụ thể.

### 6.2. rate so với irate

~~~promql
rate(http_requests_total[5m])
~~~

dùng các sample phù hợp trong 5 phút, nên thường mượt và phù hợp alerting.

~~~promql
irate(http_requests_total[5m])
~~~

chỉ dùng **hai điểm cuối** trong cửa sổ để tính tốc độ rất gần hiện tại. Nó có thể nhạy với một đợt traffic ngắn, jitter và spike.

**Không nên dùng irate làm hàm mặc định cho alert có điều kiện for dài**. Các thay đổi ngắn hạn trong irate có thể làm điều kiện alert chuyển lên xuống liên tục và reset bộ đếm **for**. Prometheus khuyến nghị **rate** cho alerting và Counters có tốc độ thay đổi chậm.

Khi tổng hợp:

~~~promql
sum by (job) (irate(http_requests_total[5m]))
~~~

vẫn phải **irate trước, sum sau**; việc phát hiện reset cần diễn ra trên từng Counter series.

### 6.3. rate so với delta

~~~promql
delta(checkout_active_connections[5m])
~~~

thể hiện thay đổi có dấu của số kết nối Gauge trong khoảng, có ngoại suy theo cơ chế của delta. Nếu kết nối giảm từ 30 xuống 20 thì kết quả có thể âm; đó không phải reset, mà là trạng thái hiện tại giảm.

~~~promql
rate(checkout_active_connections[5m])
~~~

không phải hàm thích hợp: Gauge vốn được phép giảm, rate có thể xử lý giảm như reset Counter. Hãy xem kiểu metric và mô tả HELP/TYPE của exporter.

### 6.4. Counter ít thay đổi và cửa sổ ngắn

Với Counter hiếm khi tăng, ví dụ **database_failover_total** chỉ tăng khi failover:

~~~promql
rate(database_failover_total[1m])
~~~

thường trả 0 (khi có đủ sample nhưng không có event), có thể chỉ xuất hiện spike nhỏ sau một sự kiện. Dùng **increase(...[1h])** hoặc một phép so sánh với ngưỡng hợp lý có thể dễ hiểu hơn cho mục tiêu “đã từng có sự kiện failover trong một giờ”.

Không khẳng định rate âm nếu Counter không tăng; với Counter hợp lệ và reset xử lý đúng, mức tăng ước lượng theo giây có ý nghĩa không âm. Nếu rate mang giá trị bất thường hoặc lớn không hợp lý, kiểm tra reset, nhãn và nguồn instrumentation.

## 7. Viết rate cho các chỉ số ứng dụng

### 7.1. Request rate từ một Counter

Giả sử ứng dụng instrument một Counter:

~~~text
http_requests_total{
  job="checkout",
  service="checkout-api",
  instance="checkout-1:8080",
  route="/cart",
  method="GET",
  status_class="2xx"
} 18330
~~~

Tính tổng requests/giây:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Lưu lượng theo route:

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Lưu lượng theo method:

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Nếu query không có series, kiểm tra tên metric thực, nhãn **job**, trạng thái targets và khoảng thời gian. Một giá trị trong biểu đồ là **0 req/s** phải được phân biệt với **không có dữ liệu**.

### 7.2. Error rate và tỷ lệ lỗi

Nếu nhãn **status_class** có giá trị 5xx:

~~~promql
sum(
  rate(http_requests_total{job="checkout",status_class="5xx"}[5m])
)
~~~

trả tổng **lỗi 5xx mỗi giây**.

Muốn **tỷ lệ phần trăm lỗi 5xx trong tất cả requests**:

~~~promql
100 *
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Cần phân biệt:

- **Error rate** trong tiếng Anh có thể chỉ **lỗi/giây** hoặc **tỷ lệ lỗi %**, tùy ngữ cảnh. Gọi rõ **error throughput** và **error ratio** để tránh nhầm.
- Tử số và mẫu số phải đo **cùng tập request**; status_class="5xx" phải là một phần của toàn bộ http_requests_total, không lấy dữ liệu từ job/region khác.
- Nếu tổng requests/giây bằng **0**, phép chia có thể tạo **NaN** hoặc giá trị không phù hợp. Không tự kết luận tỷ lệ lỗi bằng 0% khi không có request hoặc metric bị thiếu.
- Nếu nhiều replicas HA đang được query qua backend chung, cần dedup trước khi tổng hợp để tránh đếm hai lần.

Theo route:

~~~promql
100 *
sum by (route) (
  rate(http_requests_total{job="checkout",status_class="5xx"}[5m])
)
/
sum by (route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Kết quả là tỷ lệ lỗi phần trăm **theo route** nếu label route thống nhất ở hai vế. Với routes không có series 5xx, tử số có thể **vắng** chứ không tự trả 0; lúc ấy output phép chia có thể vắng route đó. Cần kiểm tra logic **zero-filling** hoặc cách instrument Counter đầy đủ thay vì giả định tỷ lệ lỗi 0 theo mặc định.

### 7.3. Throughput bytes/giây

~~~promql
sum by (instance) (
  rate(process_network_transmit_bytes_total[5m])
)
~~~

Đây là ví dụ **nếu exporter thực tế có Counter process_network_transmit_bytes_total**. Tên metric có thể khác giữa exporter và môi trường; phải kiểm tra trước. Nếu Counter đo **bytes**, rate trả **bytes/giây**.

Ví dụ phổ biến hơn ở node_exporter là:

~~~promql
sum by (instance) (
  rate(node_network_transmit_bytes_total{device!="lo"}[5m])
)
~~~

Khi dùng node_exporter, phải xác nhận danh sách interfaces được phép tính và tránh đếm trùng các interface ảo/bridge/bond. Không dùng một query tổng quát rồi khẳng định nó biểu diễn lưu lượng mạng vật lý đúng trong mọi hệ thống.

### 7.4. Tỷ lệ reset theo service

~~~promql
sum by (job) (
  resets(http_requests_total{job="checkout"}[1h])
)
~~~

Truy vấn này cộng **số lần reset quan sát trên các Counter series**; một lần restart có thể làm **nhiều Counter series cùng reset**, do đó tổng resets giữa các series **không bằng số lần restart tiến trình**. Dùng để điều tra biến động nhưng không tự coi nó là phép đếm số pod crashes.

Muốn quan sát reset cho từng instance, có thể chọn một Counter đại diện ổn định và dùng:

~~~promql
resets(http_requests_total{job="checkout",route="/cart"}[1h])
~~~

Dù vậy với nhiều nhãn status/method, một instance vẫn có nhiều series; cần xác định bộ nhãn phù hợp trước khi báo cáo.

## 8. rate() với classic Histogram, Summary và native Histogram

Bên cạnh Counter thông thường, Histogram và Summary phát các thành phần đếm/tổng có thể sử dụng với rate. Tuy nhiên phải hiểu **kiểu mẫu và đơn vị** trước khi kết hợp.

### 8.1. Classic Histogram: các bucket là Counter tích lũy

Giả sử service xuất classic histogram latency:

~~~text
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="0.1"} 100
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="0.3"} 230
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="1"} 270
http_request_duration_seconds_bucket{job="checkout",route="/cart",le="+Inf"} 275
http_request_duration_seconds_sum{job="checkout",route="/cart"} 36.4
http_request_duration_seconds_count{job="checkout",route="/cart"} 275
~~~

Đây là **một snapshot** minh họa của từng thành phần classic histogram. Mỗi bộ nhãn **le** khác nhau là một series Counter. Các bucket là **cumulative**: bucket le="0.3" đã tính cả những request ≤0,1 giây. Tổng _count bằng bucket +Inf trong điều kiện dữ liệu hợp lệ.

Tốc độ request/giây theo bucket:

~~~promql
rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
~~~

Với classic histogram, **rate() hoạt động trên từng float Counter bucket**. Khi tổng hợp từ nhiều instances phải giữ **le**:

~~~promql
sum by (route, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
~~~

**Không bỏ le trước khi đưa vào histogram_quantile()** vì le là nhãn giới hạn bucket cần thiết để xác định phân phối.

### 8.2. Tính p95 latency từ classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

Thứ tự:

1. **rate(_bucket[5m])** tính tốc độ tăng của từng Counter bucket riêng.
2. **sum by (route, le)** gộp buckets tương ứng của các instances, giữ cấu trúc histogram.
3. **histogram_quantile(0.95, ...)** ước lượng p95 dựa trên các bucket.

p95 là **ước lượng** phụ thuộc bucket boundaries, không phải giá trị đo chính xác tới từng mili-giây. Nếu các bucket quá thưa quanh SLO, sai số của quantile có thể đáng kể. Một số cấu hình histogram còn có nhiều nhãn method/status, nên cần quyết định nhóm gộp phù hợp.

**Sai:**

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Biểu thức này mất nhãn **le**, nên không còn cấu trúc classic histogram cần để suy ra quantile. Cũng không áp dụng **histogram_quantile(0.95, rate(_sum[5m]))**: _sum không chứa phân phối.

### 8.3. Tính mean latency bằng rate của _sum và _count

Khi duration observations **không âm**, tổng duration và số quan sát là các Counter-like series:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum by (route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

Đơn vị:

~~~text
(rate của _sum):   giây duration / giây thời gian
(rate của _count): requests / giây thời gian

(rate _sum) / (rate _count) = giây duration / request
~~~

Ví dụ tổng request duration tăng khoảng 24 giây trong 5 phút, _count tăng khoảng 120 requests, mean latency xấp xỉ **24/120 = 0,2 giây/request**. Đây là **mean**, không phải p95 hay p99.

**Cảnh báo với quan sát âm:** nếu Histogram/Summary classic có thể quan sát **giá trị âm**, **_sum** có thể giảm dù tiến trình chưa reset. Khi đó dùng **rate(_sum)** có thể xem một lần giảm bình thường như reset và tính sai. Với latency HTTP (không âm) rủi ro này không xuất hiện nếu instrumentation đúng; với nhiệt độ có thể âm hoặc delta có dấu, phải chọn cách instrument khác hoặc xử lý theo hướng dẫn Prometheus.

### 8.4. Summary: rate được _sum/_count, không gộp trực tiếp client quantiles

Một Summary có thể xuất:

~~~text
rpc_duration_seconds_sum{job="api",instance="api-1"} 240.0
rpc_duration_seconds_count{job="api",instance="api-1"} 800
rpc_duration_seconds{job="api",instance="api-1",quantile="0.95"} 0.71
~~~

**rate(_sum)** và **rate(_count)** được dùng để tính mean latency nếu observations không âm. Nhưng các series **quantile="0.95"** là **ước lượng phân vị do client tính**, không phải Counter tăng đơn điệu. Không dùng:

~~~promql
rate(rpc_duration_seconds{quantile="0.95"}[5m])
~~~

để tính “p95 requests/giây”. Cũng không lấy **avg(p95 của từng replica)** làm p95 toàn cụm, vì quantiles **không cộng gộp hợp lệ bằng trung bình**. Muốn p95 toàn cụm, nên thiết kế Histogram có thể aggregate buckets/native hist theo trường hợp hỗ trợ.

### 8.5. Native Histogram: rate trên histogram sample

Native histogram khác classic histogram ở cách lưu buckets trong **một histogram sample logic**, không nhất thiết có các float series **_bucket** riêng.

Ví dụ Counter native histogram có tên:

~~~promql
http_request_duration_seconds{job="checkout"}
~~~

thì:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

tạo **instant vector của histogram samples đã tính tốc độ** (không phải chỉ một float/giây). Kết quả có thể được tiếp tục tổng hợp theo job/route:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Tính p95 cho native Histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

Không cần **le** vì native histogram lưu bucket structure bên trong sample. Những biểu thức này yêu cầu các phiên bản Prometheus, instrumentation và remote backend/query layer hỗ trợ native histograms phù hợp.

### 8.6. Native histogram_count và histogram_sum

Tốc độ số quan sát/giây:

~~~promql
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Tốc độ tổng duration/giây:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Mean duration:

~~~promql
histogram_sum(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
/
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Hoặc dùng:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Nếu cần mean toàn cụm, nên aggregate histogram đã rate hoặc cộng hai thành phần sum/count **trước khi chia** để không lấy trung bình sai của các replicas có lưu lượng khác nhau.

### 8.7. Cảnh báo trộn float và native histogram trong một cửa sổ

Nếu cùng series có **float samples và native histogram samples** trong cửa sổ, ví dụ do chuyển instrumentation/schema giữa các phiên bản, **rate() có thể bỏ series khỏi output và đưa annotation mức warning** theo tài liệu Prometheus. Điều này khác với một Counter reset bình thường.

Khi query bất ngờ mất dữ liệu sau đổi kiểu metric, kiểm tra annotations của query API/UI, phiên bản Prometheus và backend, thay vì tự sửa regex hoặc giả định series đã biến mất khỏi TSDB.

Native histogram reset detection còn xem xét **buckets, count, schema/bucket resolution** chứ không chỉ một float giảm. Không áp quy tắc “mẫu sau nhỏ hơn mẫu trước” của Counter float để mô tả toàn bộ reset behavior của native histograms.

## 9. Dùng rate trong recording rules, alerting rules và Grafana

### 9.1. Recording rule cho throughput

Một recording rule giúp tái sử dụng PromQL đắt tiền hoặc phức tạp:

~~~yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Sau khi nạp thành công, có thể truy vấn:

~~~promql
job:http_requests:rate5m{job="checkout"}
~~~

Bản ghi là một time series **Gauge-like về tốc độ/giây**, không phải Counter có thể lại đưa vào **rate()** như request Counter gốc. Nó mô tả tốc độ đã tính từ cửa sổ 5 phút và theo lịch rule evaluation; lưu những giá trị này tạo thêm series/chi phí TSDB.

**Tên recording rule** ở đây theo quy ước ngắn gọn, có thể điều chỉnh theo naming standards của tổ chức. Đừng đặt tên có hậu tố **_total** cho kết quả đã là rate.

### 9.2. Alert error ratio dựa trên rate

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum(rate(http_requests_total{
              job="checkout",
              status_class="5xx"
            }[5m]))
            /
            sum(rate(http_requests_total{job="checkout"}[5m]))
          ) > 0.05
          and
          sum(rate(http_requests_total{job="checkout"}[5m])) > 1
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout 5xx ratio vượt 5% khi có đủ traffic"
          description: "Kiểm tra scrape, labels và tỷ lệ lỗi thực trước khi rollback."
~~~

Diễn giải:

- **0.05** là tỷ lệ **5%**, không phải số errors/giây.
- Điều kiện traffic **> 1 req/s** tránh báo vì một lỗi đơn lẻ trên lưu lượng quá thấp (ngưỡng minh họa; chọn theo SLO).
- **for: 10m** yêu cầu biểu thức tiếp tục đúng qua các lần đánh giá trong thời gian chỉ định.
- Nếu numerator vắng vì không có series 5xx hoặc source metric bị thiếu, phép chia có thể không trả phần tử; cần thiết kế cơ chế khởi tạo series, zero-filling có kiểm soát và alert **scrape health** để tránh **lặng lẽ không cảnh báo**.

Vì đây là ví dụ alert trên dữ liệu đo, cần xem **số lượng samples, scrape interval, time window** và khả năng tính toán của Prometheus khi áp dụng lên production.

### 9.3. Alert tăng request rate bất thường

~~~yaml
groups:
  - name: checkout-throughput-alerts
    rules:
      - alert: CheckoutUnexpectedTrafficSpike
        expr: |
          sum(rate(http_requests_total{job="checkout"}[5m])) > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout request throughput cao hơn 500 req/s"
~~~

Ngưỡng **500 req/s** chỉ minh họa. Alert trên traffic cao nên dựa vào capacity thực, seasonal patterns và sức chịu tải. Một spike trong rate có thể đến từ **Counter reset bị instrument sai**, **HA double-count**, hoặc **lệch nhãn/target count**, nên không kết luận mọi spike là DDoS hay traffic thật khi chưa xác minh.

### 9.4. Grafana: dashboard khác alerting

Trong Grafana, một panel **Requests per second** có thể dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[$__rate_interval])
)
~~~

Ưu điểm là biến **$__rate_interval** tương ứng tốt hơn với scrape interval và độ phân giải dashboard. Nhưng trong recording/alerting rules ở Prometheus thường dùng cửa sổ rõ ràng **[5m]**, **[10m]** theo độ nhạy mong muốn.

Không cài **Min step**/query resolution nhỏ đến mức mỗi cửa sổ có quá ít sample, làm biểu đồ rate biến mất hoặc nhiễu. Nếu nhiều instance có scrape intervals khác nhau, cần kiểm tra datasource và quy tắc tự suy ra rate interval của Grafana.

### 9.5. Đặt cảnh báo mất dữ liệu độc lập

Một alert throughput hoặc error ratio có thể không firing khi **metric bị thiếu**, kể cả ứng dụng đang có sự cố. Bổ sung cảnh báo scrape độc lập:

~~~promql
up{job="checkout"} == 0
~~~

Và nếu cần giám sát một metric bắt buộc luôn hiện diện:

~~~promql
absent_over_time(http_requests_total{job="checkout"}[10m])
~~~

**absent_over_time** ở ví dụ thứ hai kiểm tra việc hoàn toàn thiếu sample trong cửa sổ trên tập selector, **không tự chỉ ra target nào mất** nếu một số targets vẫn còn. Muốn giám sát từng target, cần inventory và chiến lược alert phù hợp. Không dùng nó thay thế cho kiểm tra target discovery hoặc up.

## 10. Cửa sổ rate, scrape interval và cảnh báo false positive

### 10.1. Quan hệ giữa window và scrape interval

| Scrape interval | Window ví dụ | Số scrape kỳ vọng trong window | Ý nghĩa |
|---|---|---:|---|
| 15 giây | **[15s]** | khoảng 1 | Thường không đủ 2 mẫu cho rate |
| 15 giây | **[1m]** | khoảng 4 | Có thể dùng khi scrape ổn định, nhưng vẫn nhạy jitter |
| 15 giây | **[5m]** | khoảng 20 | Thường ổn định hơn cho alerts |
| 30 giây | **[1m]** | khoảng 2 | Dễ thiếu mẫu do lệch ranh giới/timeout |
| 30 giây | **[5m]** | khoảng 10 | Có headroom hơn |
| 60 giây | **[5m]** | khoảng 5 | Có thể đủ cho rate, cần kiểm tra scrape consistency |

“Số scrape kỳ vọng” là **xấp xỉ** trong một cửa sổ trượt, không bảo đảm mọi scrape sẽ thành công hoặc đều nằm trong range selector. Khi scrape quá chậm hoặc không đều, một cửa sổ 5 phút vẫn có thể thiếu mẫu.

### 10.2. Cửa sổ quá ngắn

Với Counter ít biến động:

~~~promql
rate(queue_failed_jobs_total[30s])
~~~

và scrape_interval=30s, nhiều lần đánh giá chỉ có một mẫu hoặc không có đủ khoảng quan sát. Query có thể trả vector rỗng và dashboard xuất hiện “no data”.

Nếu chuyển sang:

~~~promql
rate(queue_failed_jobs_total[5m])
~~~

sẽ dùng nhiều mẫu hơn, nhưng alert có thể phản ứng chậm hơn. Không có một cửa sổ “tốt nhất” cho mọi hệ thống: chọn theo SLO, tần suất scrape, số lượng mẫu và đặc tính Counter.

### 10.3. Cửa sổ quá dài

~~~promql
rate(http_requests_total[1h])
~~~

mượt hơn rate 1 phút, nhưng một đợt lỗi kéo dài 3 phút có thể bị làm loãng trong average một giờ. Với alert yêu cầu phát hiện lỗi trong 5–10 phút, window 1 giờ có thể quá chậm. Cũng không nên chọn cửa sổ thật dài chỉ để “không thấy spike”; có thể che lấp sự kiện đáng chú ý.

### 10.4. Một Counter im lặng trả 0 hay không có dữ liệu?

- Khi Counter **đã có series và hai sample hợp lệ**, không tăng trong window, rate có thể bằng **0**.
- Nếu Counter **chưa tạo series** (ví dụ thư viện chỉ khởi tạo labelset khi có sự kiện), selector trả rỗng, không phải 0.
- Khi target **up=0** hoặc series stale, rate có thể thiếu dữ liệu hoặc thay đổi giá trị do cửa sổ còn chứa samples cũ.

Với các metric quan trọng, nên khởi tạo các labelsets hữu hạn có giá trị 0 tại ứng dụng khi thích hợp, giám sát **up** và định nghĩa alert logic theo data availability. Không sử dụng **or vector(0)** một cách mù quáng nếu nó làm che mất sự cố scrape.

### 10.5. Cửa sổ có reset gần biên

Khi một process restart ở đầu hoặc cuối window, một số mẫu trước/sau reset có thể vắng hoặc nằm ngoài phạm vi. Tốc độ được ngoại suy dựa trên những gì còn lại, nên có thể dao động, đặc biệt khi scrape_interval lớn.

Nếu spike rate trùng thời điểm restart:

1. Kiểm tra **resets(counter[window])**.
2. Kiểm tra **process_start_time_seconds** nếu có.
3. So nhãn **instance**, **pod**, **job**, **environment** trước/sau.
4. Kiểm tra mỗi Counter có thật sự tăng đơn điệu trong vòng đời của một series.
5. Đối chiếu ứng dụng logs/traces và traffic ingress trước khi kết luận có surge thật.

## 11. Runbook: rate rỗng, âm, quá lớn hoặc khác dữ liệu thô

Khi dashboard hoặc alert hiển thị request rate bất thường, đừng sửa biểu thức ngay bằng cách nhân/chia một hệ số tùy tiện. Phải xác định **metric type → series selector → số mẫu trong cửa sổ → reset → aggregation → datasource**.

### 11.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| **rate(metric[5m])** rỗng | Không có Counter series, selector sai, ít hơn hai mẫu phù hợp | Kiểm tra metric selector, **count_over_time**, Targets UI |
| **rate=0** dù có traffic | Counter chưa instrument sự kiện, traffic tới instance khác, nhãn sai | So giá trị Counter theo instance, logs và ingress traffic |
| Rate đột biến sau restart | Counter/label collision, sum trước rate hoặc exporter đổi nguồn | **resets()**, nhãn source, query trước/sau aggregation |
| Rate lớn bất thường nhưng **up=1** | Counter lỗi hoặc nhiều nguồn cùng được cộng/HA double-count | So từng instance/replica với nguồn thật |
| **increase(...)** trả số thập phân | Ngoại suy ranh giới cửa sổ | Đây có thể là hành vi bình thường, kiểm tra window |
| Rate luôn rỗng với **[15s]** | scrape_interval 15s, thiếu hai mẫu vì khoảng bắt đầu mở | Tăng window hợp lý và kiểm tra scrape jitter |
| Rate trả kết quả khác **(last-first)/300** | Reset, scrape lệch biên, ngoại suy, series stale | Đọc timestamp các samples thực tế |
| **rate(gauge[5m])** trông rất cao | Gauge giảm bị hiểu như Counter reset | Dùng **delta/deriv/avg_over_time** cho Gauge |
| Rất nhiều series rate riêng lẻ | Chưa aggregate theo use case | **sum by(...) (rate(...))** nhưng kiểm tra cardinality/HA |
| Rate bị mất sau đổi metric sang native Histogram | Mix float/hist trong một cửa sổ hoặc backend chưa hỗ trợ | Query annotations, client/backend version |
| Histogram p95 rỗng/NaN | Thiếu bucket **le**, dữ liệu sparse, schema/bucket sai | Kiểm tra _bucket, +Inf, sum by (le), loại histogram |
| Error ratio không có series dù không có lỗi | Tử số 5xx chưa tạo series | Kiểm tra khởi tạo Counter/zero-filling có kiểm soát |
| Rate giảm sau rollout | Nhiều series mới chưa đủ mẫu, old series stale | Kiểm tra jobs/instances và target rollout |
| Chênh lệch local/remote | Relabeling/external labels, HA dedup, remote write lags | So datasource, replica labels và remote queue |

### 11.2. Bước 1 — quan sát Counter gốc

~~~promql
http_requests_total{job="checkout"}
~~~

Đọc đúng bộ nhãn, số instances và giá trị mới nhất. Với Counter hợp lệ, một series **không giảm trong cùng vòng đời**, trừ reset. Nếu biến **status_class**, **route** hay **instance** đổi, đó là một series khác; không trộn lẫn thời gian của chúng.

Tiếp tục chạy:

~~~promql
up{job="checkout"}
~~~

**up=0** chứng tỏ lần scrape gần nhất lỗi, nhưng không nhất thiết ứng dụng ngừng phục vụ request. Xem **Status → Targets** và Last Error để biết lỗi HTTP, timeout, network, parse hoặc scrape limit.

### 11.3. Bước 2 — kiểm tra số mẫu trong range

~~~promql
count_over_time(
  http_requests_total{job="checkout"}[5m]
)
~~~

Đối với Counter float, kết quả cho biết có bao nhiêu samples được quan sát trong cửa sổ 5 phút trên từng series. Nếu một series chỉ có một mẫu, rate không có đủ dữ liệu để tính. Nếu scrape_interval=60s mà window=[1m], thiếu mẫu là tình huống dễ xảy ra.

Không dùng **count_over_time** như tổng requests: nó đếm **samples được scrape**, không đếm số sự kiện mà Counter ghi nhận.

### 11.4. Bước 3 — phát hiện reset

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

Những series có kết quả >0 có các lần giảm Counter được quan sát trong khoảng 30 phút. Nếu spike rate xuất hiện trùng reset, kiểm tra biểu thức có **sum trước rate** hay không.

Để tìm đúng instance:

~~~promql
resets(http_requests_total{job="checkout"}[30m]) > 0
~~~

Đừng lấy **sum(resets(...))** làm số pod restarts thực tế nếu một tiến trình xuất hàng trăm series, vì mỗi series có thể cùng báo một reset khi process restart. Nếu cần số restart thực, dùng metric hoặc sự kiện restart phù hợp.

### 11.5. Bước 4 — so rate theo từng series rồi mới gộp

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

So các tốc độ theo instance, method, route. Nếu chỉ một series bất thường, kiểm tra instrumentation của series đó. Sau khi hiểu các thành phần, mới dùng:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Nếu chỉ truy vấn **sum(rate(...))** ngay từ đầu, một instance lỗi hoặc HA double-count có thể bị che trong tổng.

### 11.6. Bước 5 — xem liệu query có đang trộn nguồn HA

Nếu query đi qua backend tập trung chứa hai Prometheus replicas, kiểm tra:

- Nhãn nhận dạng **cluster/replica** trong dữ liệu backend.
- Cơ chế **HA dedup** đã bật đúng ở query/ingest chưa.
- Hai Prometheus có scrape cùng tập targets hay chia shard.
- Kết quả từ mỗi replica riêng so với kết quả gộp.
- Nếu không dedup, phép tổng có cộng trùng lưu lượng không.

**rate() chỉ xử lý reset trong từng Counter series, không giải quyết tự động trùng nguồn HA.**

### 11.7. Bước 6 — xác minh sau khi sửa

1. Counter gốc có nhãn ổn định và giá trị tăng phù hợp.
2. Query rate từng series có đủ samples và không có spike do lỗi instrumentation.
3. Tổng rate toàn dịch vụ được tính bằng **sum(rate(...))**.
4. Cửa sổ phù hợp scrape interval, dashboard và alert được điều chỉnh đồng bộ.
5. Không vô tình làm mất dữ liệu do metric relabeling hoặc thay nhãn.
6. Kiểm tra các alerts và recording rules tiếp tục có output; không dùng absence như bằng chứng rate=0.
7. Ghi nhận nguyên nhân, cập nhật thiết kế instrumentation và kiểm tra sau rollout.

## 12. Bài thực hành: tính rate, phát hiện reset và tránh tổng hợp sai

### 12.1. Bài tập A — tính tay từ Counter không reset

Một exporter trả hai samples:

| Thời điểm | counter |
|---|---:|
| 10:00 | 1.000 |
| 10:02 | 1.240 |

**Hỏi:** trung bình có bao nhiêu sự kiện/giây giữa hai mốc?

**Đáp án:**

~~~text
Mức tăng = 1.240 - 1.000 = 240
Thời lượng = 2 phút = 120 giây
Tốc độ giữa hai mốc = 240 / 120 = 2 sự kiện/giây
~~~

Đây là phép tính tay trên khoảng **giữa hai mẫu**, chưa bao gồm heuristic ngoại suy ở biên cửa sổ PromQL.

### 12.2. Bài tập B — Counter reset giữa các mẫu

| Thời điểm | counter |
|---|---:|
| t0 | 50 |
| t1 | 70 |
| t2 | 5 *(reset)* |
| t3 | 25 |

**Hỏi:** mức tăng quan sát ước tính qua bốn mẫu là bao nhiêu, nếu dùng quy tắc reset từ 0?

**Đáp án:**

~~~text
t0 -> t1: 70 - 50 = 20
t1 -> t2: reset, cộng giá trị sau reset 5
t2 -> t3: 25 - 5 = 20

Tổng mức tăng quan sát đã điều chỉnh = 20 + 5 + 20 = 45
~~~

Phép **25 - 50 = -25** là sai cho Counter có reset. Số **45** vẫn không khôi phục được những sự kiện phát sinh giữa mẫu t1 và thời điểm reset nếu không có sample ghi nhận.

### 12.3. Bài tập C — chọn window phù hợp

Service scrape mỗi **30 giây**. Có ba đề xuất:

~~~promql
rate(http_requests_total[30s])
~~~

~~~promql
rate(http_requests_total[2m])
~~~

~~~promql
rate(http_requests_total[5m])
~~~

**Đáp án:**

- **[30s]** thường không đủ hai sample vì thời gian cửa sổ bằng scrape interval.
- **[2m]** chứa khoảng bốn scrape kỳ vọng, có thể dùng khi scrape ổn định.
- **[5m]** chứa khoảng mười scrape kỳ vọng, thường mượt hơn nhưng phản ứng chậm hơn trước thay đổi traffic.

Nên chọn sau khi kiểm tra độ trễ và yêu cầu alert; **không có cửa sổ mặc định đúng với tất cả services**.

### 12.4. Bài tập D — hai replicas, một reset

| Thời điểm | Counter A | Counter B |
|---|---:|---:|
| t0 | 100 | 200 |
| t1 | 110 | 220 |
| t2 | 0 | 240 |
| t3 | 10 | 260 |

**Hỏi:** mức tăng quan sát theo từng Counter là bao nhiêu? Vì sao không sum trước?

**Đáp án:**

~~~text
Counter A: +10, reset về 0, +10 = 20
Counter B: +20 +20 +20 = 60
Tổng mức tăng hợp lý = 80
~~~

Nếu tính dãy Counter tổng trước thì thu được 300, 330, 240, 270; đoạn giảm 330→240 **bị hiểu như reset của tổng**, có thể tạo mức tăng giả khoảng 300 thay vì 80 (theo mô hình tính đơn giản). Do vậy:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

là cấu trúc đúng.

### 12.5. Bài tập E — query error ratio

Một service có 1.000 requests trong 5 phút, trong đó 40 HTTP 5xx. Giả sử counter scrape ổn định và không có dữ liệu thiếu. Tỷ lệ lỗi là:

~~~text
40 / 1000 = 0,04 = 4%
~~~

**Câu PromQL minh họa:**

~~~promql
100 *
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

**Hỏi:** nếu numerator vắng vì không instrument series 5xx khi số lỗi là 0, kết quả có mặc nhiên là 0% không?

**Đáp án:** Không. Vector có thể rỗng; cần khởi tạo metric phù hợp, thêm xử lý thiếu dữ liệu có chủ đích và kiểm tra trạng thái scrape. Không tự dùng **or vector(0)** để che tất cả trường hợp thiếu dữ liệu.

### 12.6. Bài tập F — xác định Counter hay Gauge

Cho các metric:

- **http_requests_total**
- **active_connections**
- **queue_processed_jobs_total**
- **memory_working_set_bytes**
- **http_request_duration_seconds_bucket**
- **process_start_time_seconds**

**Câu hỏi:** những metric nào nên cân nhắc dùng rate?

**Đáp án:**

- **http_requests_total:** Counter → **rate** phù hợp.
- **queue_processed_jobs_total:** Counter → **rate** phù hợp.
- **http_request_duration_seconds_bucket:** bucket Counter của classic Histogram → **rate** phù hợp.
- **active_connections:** Gauge → không nên dùng rate để đo mức kết nối; dùng trực tiếp hoặc avg_over_time.
- **memory_working_set_bytes:** Gauge → dùng trực tiếp/avg_over_time, không dùng rate.
- **process_start_time_seconds:** Gauge timestamp → không dùng rate như Counter.

Không quyết định kiểu metric chỉ dựa vào hậu tố tên; hãy kiểm tra HELP/TYPE và ý nghĩa instrumentation. Một metric có hậu tố _total vẫn có thể bị tạo sai về mặt thiết kế.

### 12.7. Lab tùy chọn: instrument một Counter rồi restart

Trên máy lab có cài **prometheus_client** của Python, mã minh họa có thể dùng để quan sát Counter và reset. **Không chạy trên server production** và không chỉnh file nào ngoài phạm vi bài học đang được giao trong workflow này; ví dụ chỉ để học viên tự thực hành trong lab riêng.

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "lab_requests_total",
    "Total simulated requests for rate demo",
    ["route"],
)

port = int(os.environ.get("LAB_METRICS_PORT", "8000"))
metric = REQUESTS.labels(route="/checkout")

start_http_server(port, addr="127.0.0.1")
print(f"Lab metrics at http://127.0.0.1:{port}/metrics")

while True:
    metric.inc()
    time.sleep(1)
~~~

Một Prometheus chạy **cùng máy** có thể scrape:

~~~yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: counter-rate-lab
    static_configs:
      - targets:
          - 127.0.0.1:8000
~~~

Với Docker hoặc máy khác, địa chỉ **127.0.0.1** trỏ tới network namespace riêng; cần thay bằng hostname/port và network policy tương ứng. Mã mẫu dùng bind loopback để giảm rủi ro mở endpoint ra Internet trong lab.

**Các bước:**

1. Mở tiến trình lab; xác minh **/metrics** có Counter **lab_requests_total**.
2. Chạy PromQL:

   ~~~promql
   lab_requests_total{route="/checkout"}
   ~~~

3. Sau vài chu kỳ scrape, chạy:

   ~~~promql
   rate(lab_requests_total{route="/checkout"}[1m])
   ~~~

4. Kỳ vọng tốc độ gần **1 request/giây** khi vòng lặp ổn định; không yêu cầu chính xác 1 tại mọi timestamp.
5. Dừng tiến trình lab và chạy lại để tạo Counter reset. Khi scrape lại đủ mẫu, kiểm tra:

   ~~~promql
   resets(lab_requests_total{route="/checkout"}[5m])
   ~~~

6. Đối chiếu đường Counter thô bị giảm với **rate** không tạo tốc độ âm đơn thuần vì reset, trong giới hạn scrape/dữ liệu quan sát.
7. Thử đổi scrape interval và rate window; quan sát khi cửa sổ quá ngắn không có đủ sample.
8. Dừng lab, bảo đảm không để probe/metrics endpoint mở ngoài ý muốn.

**Giới hạn thực nghiệm:** việc restart có thể làm mất một hoặc nhiều scrape, nhãn tạo mới sau restart và thời điểm reset không nhất thiết lọt trong cửa sổ truy vấn. Không ngạc nhiên nếu resets() nhất thời trả 0 hoặc không có kết quả khi không có cặp mẫu thể hiện sự giảm Counter trong window.

### 12.8. Bài tập mở rộng: mean và p95 của Histogram

Với classic Histogram **http_request_duration_seconds** và nhãn **route**, viết:

**Mean latency theo route:**

~~~promql
sum by (route) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

**p95 latency theo route:**

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Các biểu thức giả định duration observations không âm và classic histogram có bucket boundaries hợp lệ. **Giải thích:** mean dùng tổng thời lượng/tổng số quan sát, còn p95 dùng phân phối buckets; chúng không phải hai cách tính cùng một đại lượng.

## 13. Checklist và tổng kết

### 13.1. Checklist kiểm tra một rate query

Trước khi dùng rate trong Grafana, recording hoặc alerting rule:

- [ ] Metric đầu vào thực sự có ngữ nghĩa **Counter** tăng đơn điệu trừ reset?
- [ ] Đã giới hạn đúng job, environment, route, status và instance chưa?
- [ ] Cửa sổ **[5m]** hoặc cửa sổ đã chọn chứa đủ samples so với scrape interval?
- [ ] Đã kiểm tra missing data, scrape failures, staleness và Counter mới khởi tạo?
- [ ] Đã áp dụng **rate trước sum/aggregation** cho từng Counter series?
- [ ] Reset bị phát hiện đúng hay instrumentation làm Counter giảm giả?
- [ ] Đã tránh double-count dữ liệu từ hai Prometheus HA?
- [ ] Đã kiểm tra mean vs p95, classic vs native Histogram và giữ nhãn **le** khi cần?
- [ ] Error ratio có tử số và mẫu số đo cùng tập traffic?
- [ ] Có cảnh báo **up=0** và data-absence riêng khi metric quan trọng bị thiếu?
- [ ] Recording rule có tên phản ánh **tốc độ/giây**, không đặt như Counter _total?
- [ ] Nếu query spike, đã phân tách tốc độ theo instance và xem **resets()**?
- [ ] Nếu dùng Grafana **$__rate_interval**, đã hiểu đây là biến nội suy của Grafana?
- [ ] Đã kiểm tra chi phí query, số series và các rules chạy lặp lại?

### 13.2. Ghi nhớ cuối bài

- **rate(v range-vector)** tính **tốc độ tăng trung bình trên giây** của Counter qua các samples trong cửa sổ.
- **Counter reset** thường biểu hiện như một lần giảm số đếm; rate tự bù reset theo dữ liệu quan sát, nhưng không phục hồi được sự kiện hoàn toàn mất giữa hai scrapes.
- **rate() ngoại suy ra biên khoảng thời gian**, nên **increase()** có thể trả số thập phân và khác phép trừ hai mẫu thô.
- **Cần đủ hai mẫu** cho rate của Counter float; cửa sổ quá ngắn dễ trả rỗng hoặc nhiễu.
- **Tính rate trước sum**, để reset được xử lý trên từng series riêng lẻ; cộng Counter thô trước có thể tạo spike giả.
- **rate phù hợp Counter**, không phải Gauge. Dùng increase khi cần mức tăng trong cả cửa sổ; irate khi cần biến động nhanh; delta/deriv cho Gauge.
- **Classic Histogram**: rate từng _bucket và tổng theo **le** để tính quantile; mean bằng rate(_sum) / rate(_count) nếu quan sát không âm.
- **Native Histogram**: rate có thể trả histogram samples, kết hợp histogram_count/histogram_sum/histogram_quantile theo dạng dữ liệu tương thích.
- **rate=0 không đồng nghĩa không có dữ liệu**; cần quan sát **up**, targets và các sample có mặt.
- **Alerting và SLO** phải dùng mẫu số và tử số nhất quán, cân nhắc low traffic và missing series.

### 13.3. Tài liệu tham khảo

1. [Prometheus – Query functions: rate, increase, irate, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/): định nghĩa tốc độ, reset, extrapolation, thời điểm dùng irate và cách rate cho histogram.
2. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, selector, lookback/staleness, thời điểm đánh giá.
3. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum, sum by, biểu thức nhị phân và vector matching.
4. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): mean, quantile, bucket, giới hạn của _sum khi có quan sát âm.
5. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): reset detection, bucket schemas và cách histogram functions xử lý dữ liệu.
6. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): định nghĩa và cách vận hành recording rules.
7. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): điều kiện expr, for, labels và annotations.
8. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa up, scrape_duration_seconds và các metric scrape.
9. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): tên Counter, nhãn và cardinality.
10. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention và ảnh hưởng ingest.
11. [Grafana – $__rate_interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): ý nghĩa biến rate interval khi query trong Grafana.

**Phạm vi:** Bài tập trung vào **rate() cho Counter và xử lý reset**, mở rộng đến việc dùng kết quả đúng trong recording/alerting rules, Histogram và dashboard. Không thay thế cho tài liệu riêng về thiết kế metric, HA dedup hoặc toàn bộ phép toán PromQL.
