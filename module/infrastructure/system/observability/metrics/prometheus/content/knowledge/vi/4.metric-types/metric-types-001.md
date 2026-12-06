# Counter: đại lượng tích lũy và việc đặt lại khi tiến trình khởi động

## 1. Counter trả lời câu hỏi gì?

Để giám sát hệ thống, ta thường cần biết **tổng số sự kiện đã xảy ra**: API đã nhận bao nhiêu request, xử lý bao nhiêu lỗi, gửi bao nhiêu byte, gọi lại một dependency bao nhiêu lần. **Counter** là loại metric của Prometheus biểu diễn một đại lượng **tích lũy**: giá trị thường chỉ tăng hoặc giữ nguyên trong cùng vòng đời của bộ đếm và có thể **reset** khi tiến trình khởi động lại.

Trong module `OBSERVABILITY_METRICS_PROMETHEUS`, hiểu Counter là cơ sở cho các thao tác scrape, chọn nhãn, truy vấn PromQL, thiết kế recording/alerting rules, lưu trữ TSDB, biểu diễn Grafana và chẩn đoán các biến động bất thường. Bài nằm trong chương **Loại phép đo** và tập trung vào cách Counter hoạt động, đặc biệt **reset khi tiến trình restart**.

Sau bài học, bạn có thể:

- Giải thích vì sao giá trị Counter tích lũy khác với tốc độ hoặc số sự kiện trong một khoảng thời gian.
- Phân biệt sụt giảm do reset, mất sample và thay đổi time series.
- Dùng `rate()`, `increase()`, `irate()` và `resets()` có xét đến reset.
- Thiết kế tên metric, labels, recording rules và alerting rules không tạo sai số khi nhiều instance restart.
- Thực hành instrument Counter, scrape và quan sát lần restart bằng Prometheus/Grafana.

## 2. Đặc tính của Counter

### 2.1. Giá trị tích lũy theo từng series

Một Counter thông thường có các tính chất:

1. **Đại lượng tích lũy:** mỗi sự kiện làm giá trị tăng một đơn vị; cũng có thể tăng một lượng không âm như số bytes vừa gửi.
2. **Đơn điệu trong một vòng đời:** không giảm như Gauge; các thao tác kiểu `inc()` hoặc `inc(n)` có ý nghĩa khi `n` không âm.
3. **Có điểm khởi tạo và reset:** Counter cục bộ của tiến trình thường bắt đầu từ 0; khi tiến trình restart, bộ đếm mới thường lại bắt đầu từ 0.
4. **Mỗi bộ nhãn là một chuỗi khác nhau:** tên metric cùng mọi cặp label xác định một time series. Không cộng nhầm những series có đơn vị/ý nghĩa khác nhau.

Ví dụ metric `checkout_requests_total` có hai series khác nhau:

~~~text
# HELP checkout_requests_total Total checkout requests processed.
# TYPE checkout_requests_total counter
checkout_requests_total{service="checkout",instance="api-1:8080",result="success"} 1240
checkout_requests_total{service="checkout",instance="api-1:8080",result="error"} 28
~~~

`1240` và `28` là tổng số request kể từ mốc khởi tạo/reset gần nhất của **mỗi series**, không phải request/giây. Để tính request/giây, PromQL cần nhiều samples qua thời gian.

### 2.2. Timestamp và giá trị quan sát

Xét một series `checkout_requests_total{instance="api-1:8080",result="success"}`:

| Thời điểm UTC | Giá trị | Diễn giải |
| --- | ---: | --- |
| 02:00:00 | 120 | Bộ đếm đã tích lũy 120 request |
| 02:00:15 | 127 | Tăng 7 trong 15 giây |
| 02:00:30 | 135 | Tăng 8 trong 15 giây |
| 02:00:45 | 135 | Không tăng giữa hai lần scrape |

Trong khoảng đầu đến 02:00:30, mức tăng là `135 - 120 = 15` trong 30 giây, tương đương **0,5 request/giây** nếu không có reset. Đây là phép tính minh họa dựa vào hai samples; thuật toán `rate()` còn xử lý reset và ngoại suy ở biên cửa sổ, vì thế không phải lúc nào trả đúng bằng hiệu hai điểm chia khoảng thời gian.

~~~mermaid
flowchart LR
    A["Ứng dụng / exporter: tăng Counter"] --> B["Endpoint HTTP /metrics"]
    P["Prometheus scraper"] -->|"GET định kỳ"| B
    B -->|"timestamp + value, labels"| P
    P --> D[("TSDB")]
    D --> E["PromQL: rate, increase, resets"]
    E --> F["Grafana / recording và alerting rules"]
    F --> G["Alertmanager nhận alerts từ Prometheus"]
~~~

Ứng dụng hoặc exporter cung cấp giá trị hiện tại; **Prometheus chủ động scrape**, gắn timestamp khi endpoint không cung cấp timestamp và lưu samples vào TSDB. Grafana chỉ truy vấn và hiển thị; Alertmanager nhận cảnh báo do Prometheus gửi chứ không trực tiếp tính toán trên raw Counter.

### 2.3. Counter khác Gauge ở ngữ nghĩa

| Đại lượng cần giám sát | Counter hay Gauge? | Tên metric ví dụ |
| --- | --- | --- |
| Tổng HTTP requests đã xử lý | **Counter** | `http_requests_total` |
| Tổng số lần kết nối lại DB | **Counter** | `db_reconnect_attempts_total` |
| Tổng lượng bytes đã gửi | **Counter** | `network_transmit_bytes_total` |
| Số request đang xử lý | **Gauge** | `http_requests_in_flight` |
| Số kết nối DB đang mở | **Gauge** | `db_connections_active` |
| Độ sâu hàng đợi hiện tại | **Gauge** | `queue_depth` |

Counter còn có thể tích lũy **thời gian CPU** (ví dụ `process_cpu_seconds_total`). Lấy `rate()` trên Counter thời gian CPU tạo ra tỷ lệ CPU-seconds/second; đây là phép đo mức tiêu thụ tài nguyên. Không nên suy luận loại metric chỉ từ việc có hay không có chữ “count” trong tên.

## 3. Counter reset khi tiến trình khởi động lại

### 3.1. Hiện tượng quan sát được

Counter thường nằm trong bộ nhớ của tiến trình. Sau khi dừng ứng dụng và khởi chạy lại, Counter được tạo lại từ 0; những lần scrape kế tiếp có thể ghi nhận một giá trị **nhỏ hơn** giá trị trước restart.

| Thời điểm | Value | Sự kiện |
| --- | ---: | --- |
| 02:00:00 | 100 | Ứng dụng hoạt động bình thường |
| 02:00:15 | 109 | Tăng thêm 9 request |
| 02:00:30 | 119 | Tăng thêm 10 request |
| Giữa 02:00:30 và 02:00:45 | — | Tiến trình restart và Counter khởi tạo lại |
| 02:00:45 | 4 | Tiến trình mới đã xử lý 4 request |
| 02:01:00 | 10 | Tiếp tục tăng thêm 6 request |

~~~text
Value
119 |              ●   trước restart
109 |         ●
100 |    ●
 10 |                                 ●  sau restart
  4 |                         ●
    +---------+-------+-------+-------+------> time
      02:00  02:00:15  02:00:30  02:00:45  02:01
                              reset ↗
~~~

Lấy trực tiếp `10 - 100 = -90` rồi kết luận “-90 requests” là **sai**. Các phần tăng **quan sát được** lần lượt là `9 + 10 + 4 + 6 = 29`. Tuy vậy, số request thật sự có thể **cao hơn 29** nếu sự kiện xảy ra sau sample cuối trước restart nhưng trước khi tiến trình dừng; Prometheus không thể phục hồi dữ liệu chưa từng được quan sát. Các hàm PromQL vì thế chỉ **ước lượng** mức tăng trong cửa sổ từ samples đang có.

> Counter **thường** reset khi tiến trình sở hữu nó restart, nhưng không phải mọi Counter của exporter đều như vậy. Một exporter khởi động lại vẫn có thể đọc Counter từ kernel hoặc hệ thống bên ngoài có trạng thái bền vững; bộ đếm nguồn không nhất thiết reset.

### 3.2. Prometheus phát hiện reset ra sao?

Các hàm Counter của PromQL nhận diện những lần sụt giảm giữa các mẫu liên tiếp **trong cùng một time series**. Với chuỗi float `100 → 109 → 119 → 4 → 10`, bước `119 → 4` là dấu hiệu reset. Công cụ tính tốc độ không coi phần giảm đó là lượng công việc âm.

Giới hạn cần hiểu rõ:

- Prometheus nhìn thấy **samples**, không tự biết chính xác tiến trình restart lúc nào.
- Nếu Counter reset rồi tăng trở lại cao hơn giá trị cũ **trước lần scrape tiếp theo**, reset có thể không lộ ra trong dữ liệu và không được phát hiện.
- Nếu mục tiêu xuất hiện với labels `instance` hoặc `pod` khác, đó có thể là **series mới**. Khi ấy chuỗi cũ kết thúc, chuỗi mới bắt đầu; `resets()` trên từng series không nhất thiết phát hiện sự kiện restart.
- Một Counter giảm có thể do tái khởi tạo instrumentation, thay nguồn dữ liệu phía sau endpoint hoặc sai phạm về đơn điệu, chứ không chỉ do restart.
- Khi bị mất vài samples vì scrape lỗi, độ chính xác của mọi phép ước lượng tốc độ cũng có thể giảm.

Muốn xác định nguyên nhân, đối chiếu `resets()` với log ứng dụng, sự kiện rollout/restart, `process_start_time_seconds` (nếu ứng dụng/exporter xuất) và `up` của Prometheus.

### 3.3. Reset khác “không có dữ liệu”

| Hiện tượng | Ý nghĩa |
| --- | --- |
| `120 → 120` | Không quan sát thấy Counter tăng |
| `120 → 125` | Quan sát thấy tăng 5 |
| `120 → 3` | Dấu hiệu Counter reset hoặc dữ liệu không nhất quán |
| Không có sample mới của metric | Không thể kết luận Counter bằng 0; có thể lỗi scrape, metric biến mất hoặc bị lọc |
| `up == 0` cho target đang được theo dõi | Lần scrape target thất bại; không phải sample giá trị 0 của Counter ứng dụng |
| Target biến mất khỏi service discovery | Series có thể ngừng xuất hiện thay vì còn `up = 0` |

Không nên tự điền giá trị `0` vào chỗ mất mẫu rồi chạy `rate()`, vì sẽ tạo các bước giảm giả làm sai phép tính tốc độ.

## 4. Các hàm PromQL dùng với Counter

Các truy vấn dưới đây giả sử metric `checkout_requests_total` có labels `service`, `instance` và `result`. Hãy kiểm tra nhãn thật của exporter trước khi sử dụng.

### 4.1. `rate()`: tốc độ trung bình theo giây

~~~promql
# Tốc độ request/giây của mỗi time series trong 5 phút
rate(checkout_requests_total[5m])

# Tổng tốc độ request/giây theo service
sum by (service) (rate(checkout_requests_total[5m]))
~~~

`rate(counter[5m])` xem nhiều samples trong cửa sổ 5 phút, xử lý reset được phát hiện và ngoại suy tại ranh giới cửa sổ. Nếu Counter đếm request, kết quả là request/giây; nếu Counter đếm byte, kết quả là bytes/giây.

**Cần ít nhất hai samples** phù hợp trong khoảng truy vấn để tính tốc độ; cửa sổ quá ngắn so với `scrape_interval` dễ khiến kết quả rỗng hoặc dao động do jitter. Đối với alerts, `rate()` với cửa sổ đủ dài thường ổn định hơn `irate()`.

### 4.2. `increase()`: mức tăng ước tính trong cửa sổ

~~~promql
# Ước lượng số request phát sinh trong 10 phút
increase(checkout_requests_total[10m])

# Ước lượng tổng số request trong 10 phút theo service
sum by (service) (increase(checkout_requests_total[10m]))
~~~

`increase()` cũng xử lý reset và ngoại suy. Nó tương ứng về ý nghĩa với `rate()` nhân độ dài cửa sổ tính bằng giây. Kết quả **có thể là số thập phân**, kể cả khi ứng dụng chỉ tăng Counter bằng các số nguyên. Đừng dùng `increase()` làm nguồn đếm sự kiện chính xác tuyệt đối cho kế toán/thu phí; mẫu có thể bỏ lỡ sự kiện giữa các lần scrape, nhất là khi tiến trình restart.

### 4.3. `irate()`: tốc độ tức thời gần đây

~~~promql
# Chỉ dựa vào hai samples cuối trong cửa sổ
irate(checkout_requests_total[5m])
~~~

`irate()` sử dụng hai điểm gần nhất và xử lý reset giữa chúng, có ích khi muốn nhìn biến động nhanh trên dashboard nhưng có thể nhiễu. Với alert cần điều kiện ổn định qua nhiều lần đánh giá, ưu tiên `rate()`.

### 4.4. `resets()`: số reset phát hiện từ dữ liệu

~~~promql
# Số lần giảm được phát hiện cho mỗi series trong 1 giờ
resets(checkout_requests_total[1h])

# Xem theo instance, tránh đếm từng nhãn result như các restart riêng
max by (service, instance) (resets(checkout_requests_total[1h]))
~~~

`resets()` đếm số lần giảm được **quan sát** trong cửa sổ của mỗi series. Khi cùng một restart làm nhiều series `result` giảm, `sum(resets(...))` có thể đếm lặp; `max by (service, instance)` là cách xem tín hiệu theo instance, **không** biến nó thành số restart chính xác tuyệt đối.

### 4.5. Quy tắc quan trọng: tính `rate()` trước, `sum()` sau

~~~promql
# Chuẩn: xử lý reset trên từng instance/series rồi cộng
sum by (service) (
  rate(checkout_requests_total[5m])
)
~~~

Nếu cộng các Counter thô của nhiều instance rồi mới tính tốc độ, việc instance A restart trong khi B đang tăng có thể làm giá trị tổng giảm/tăng bất thường và che khuất reset của từng Counter. Một cách viết như `rate((sum by (service) (checkout_requests_total))[5m:])` có thể được PromQL chấp nhận nhờ subquery nhưng **không nên dùng** để tính tốc độ Counter phân tán.

### 4.6. Tính tỷ lệ lỗi từ tốc độ của hai nhóm Counter

~~~promql
# Tỷ lệ lỗi (0 đến 1) trên tổng request trong cửa sổ 5 phút
sum(rate(checkout_requests_total{result="error"}[5m]))
/
sum(rate(checkout_requests_total[5m]))
~~~

**Không** lấy tỉ số giữa các Counter thô của các instance, vì mỗi instance có thời điểm khởi tạo và reset khác nhau. Khi tổng traffic bằng 0 hoặc không có dữ liệu, phép chia có thể trả về `NaN`/giá trị đặc biệt hoặc không có kết quả hữu ích tùy biểu thức. Alerts nên có điều kiện đủ lưu lượng trước khi kết luận tỷ lệ lỗi tăng.

## 5. Instrument Counter đúng cách

### 5.1. Ví dụ Python có thể chạy trong lab

Ví dụ sử dụng thư viện `prometheus_client`. Chương trình phát một sự kiện checkout giả mỗi giây, cứ mỗi sự kiện thứ năm đánh dấu lỗi.

~~~bash
python -m pip install prometheus-client
~~~

Tạo file minh họa `counter_demo.py` trong thư mục lab riêng:

~~~python
import time
from prometheus_client import Counter, start_http_server

CHECKOUT_REQUESTS = Counter(
    "checkout_requests",
    "Total simulated checkout requests by result.",
    ["result"],
)

# Đảm bảo cả hai series xuất hiện từ 0 trước sự kiện đầu tiên.
CHECKOUT_REQUESTS.labels(result="success")
CHECKOUT_REQUESTS.labels(result="error")

start_http_server(8000)

i = 0
while True:
    i += 1
    result = "error" if i % 5 == 0 else "success"
    CHECKOUT_REQUESTS.labels(result=result).inc()
    time.sleep(1)
~~~

Chạy:

~~~bash
python counter_demo.py
~~~

Mở `http://localhost:8000/metrics` và tìm các dòng có dạng:

~~~text
# TYPE checkout_requests_total counter
checkout_requests_total{result="success"} 8.0
checkout_requests_total{result="error"} 2.0
~~~

Giá trị thực sẽ thay đổi theo thời gian. Thư viện Python nhận tên cơ sở `checkout_requests` và xuất Counter với hậu tố `_total`. Một số client còn xuất `*_created` cho thời điểm tạo Counter; metric đó có ý nghĩa khác và không phải Counter đếm request.

Nhấn Ctrl+C để dừng rồi khởi chạy lại chương trình: bộ đếm cục bộ được tạo mới từ `0`. Việc reset có quan sát được trong Prometheus hay không còn phụ thuộc thời điểm scrape và giá trị trước/sau restart.

### 5.2. Cấu hình scrape

Nếu Prometheus chạy **trên cùng máy** với chương trình Python, ví dụ một job trong `prometheus.yml` là:

~~~yaml
scrape_configs:
  - job_name: "checkout-demo"
    scrape_interval: 5s
    static_configs:
      - targets: ["localhost:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

Đây là ví dụ **đoạn cấu hình độc lập**. Khi ghép vào cấu hình Prometheus hiện có, giữ các jobs khác và chèn mục vào danh sách `scrape_configs` phù hợp. Nếu Prometheus chạy **trong container**, `localhost:8000` trỏ tới chính container đó, nên cần dùng địa chỉ host hoặc service có thể truy cập từ container.

Sau khi reload cấu hình và thấy job `checkout-demo` ở trạng thái `UP` trên trang `/targets`, chạy:

~~~promql
checkout_requests_total
sum(rate(checkout_requests_total[1m]))
sum(increase(checkout_requests_total[5m]))
resets(checkout_requests_total[10m])
~~~

Đợi đủ samples trong cửa sổ để có kết quả. Sau đó restart chương trình Python, theo dõi raw Counter, `rate()`, `increase()` và `resets()`. `scrape_interval: 5s` phù hợp cho lab; với production, chọn interval và cửa sổ PromQL theo độ phân giải cần thiết, tài nguyên và độ trễ phát hiện sự cố.

### 5.3. Cách đặt tên và labels

| Thành phần | Khuyến nghị | Lý do |
| --- | --- | --- |
| Metric | `checkout_requests_total` | Hậu tố `_total` cho tổng tích lũy |
| Đơn vị | `bytes_total`, `seconds_total`, `_total` | Giúp phân biệt loại lượng tích lũy và tốc độ sau `rate()` |
| Labels có ích | `service`, `route` đã chuẩn hóa, `method`, `result` | Phân tích theo các chiều có số giá trị kiểm soát được |
| Labels cần tránh | `request_id`, `user_id`, `session_id`, URL chứa mã động | Mỗi giá trị mới tạo thêm time series |
| Thời điểm tăng | Khi sự kiện thực sự xảy ra và đã rõ kết quả | Tránh đếm trùng hoặc đánh dấu thành công quá sớm |
| Giá trị tăng | `inc()` hoặc `inc(n)` với n không âm và có ý nghĩa | Giữ tính đơn điệu |

Quy ước chính xác “đã xử lý request” cần được xác định: request **được nhận**, **hoàn tất**, hay **trả response thành công**? Các nghĩa này khác nhau. Nên tăng Counter trong một điểm mã rõ ràng, tránh ghi trùng ở nhiều middleware.

## 6. Counter trong hệ sinh thái metric

### 6.1. Counter và classic histogram

Classic histogram thường phát các chuỗi Counter sau:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 200
http_request_duration_seconds_bucket{le="0.5"} 480
http_request_duration_seconds_bucket{le="+Inf"} 500
http_request_duration_seconds_count 500
http_request_duration_seconds_sum 83.7
~~~

Các bucket classic histogram tích lũy theo **thời gian** và theo ngưỡng `le`: bucket `le="0.5"` đã chứa các quan sát thuộc bucket `le="0.1"`. Không cộng trực tiếp các bucket như các nhóm rời nhau. `*_count` là Counter. `*_sum` thường cũng tăng nếu các quan sát không âm; nếu có quan sát âm, `*_sum` có thể giảm mà **không phải reset**.

~~~promql
# p95 độ trễ từ classic histogram (giây)
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histogram** dùng giá trị sample có cấu trúc histogram, với các quy tắc PromQL riêng; không nên mặc định mọi sample đều là Counter float. Ví dụ ở đây áp dụng cho classic histogram.

### 6.2. Recording rule: lưu kết quả tốc độ đã tính

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: "service:checkout_requests:rate5m"
        expr: |
          sum by (service, result) (
            rate(checkout_requests_total[5m])
          )
~~~

Recording rule tạo **series mới** chứa kết quả tốc độ, được tính định kỳ. Nó không thay đổi Counter gốc. Việc dùng recording rules giúp dashboard và alert không phải lặp lại truy vấn tốn tài nguyên; vẫn phải kiểm soát số series sinh ra.

### 6.3. Alerting rule: tỷ lệ lỗi có điều kiện đủ traffic

Ví dụ alert nếu tỷ lệ lỗi checkout vượt 5%, lưu lượng trung bình lớn hơn 1 request/giây và điều kiện kéo dài 10 phút:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(checkout_requests_total{result="error"}[5m]))
            /
            sum(rate(checkout_requests_total[5m]))
          ) > 0.05
          and
          sum(rate(checkout_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5% khi có đủ traffic"
          description: "Kiểm tra ứng dụng, dependencies và log gần thời điểm lỗi."
~~~

Toán tử `and` ở đây yêu cầu đồng thời hai điều kiện đúng. Do `sum` không giữ nhãn, ví dụ tính tỷ lệ trên **tất cả instances**; với môi trường nhiều service, cluster hoặc environment, cần nhóm nhất quán theo các labels liên quan để alerts có phạm vi rõ ràng.

Prometheus **đánh giá alerting rule**; sau khi firing, Alertmanager **nhận, nhóm, định tuyến và gửi thông báo**. Grafana có thể trực quan hóa traffic và lỗi, hoặc có cơ chế alerting riêng; nên xác định rõ nơi sở hữu alert để tránh gửi lặp.

### 6.4. Service discovery, nhãn và cardinality

Trong Kubernetes hoặc môi trường autoscaling, Pod thay thế có thể mang labels `instance`/`pod` mới; bộ đếm của nó là series mới. Service discovery và relabeling giúp Prometheus tìm targets/chuẩn hóa labels, nhưng không làm các Counter thô của mọi instance trở thành một Counter chung có tính bền vững.

Ví dụ có 20 instance × 50 routes × 5 status classes: tối đa **5.000 series** cho một tên Counter nếu mọi tổ hợp đều tồn tại. Scrape mỗi 15 giây, lượng mẫu có thể vào khoảng **20.000 samples/phút** nếu toàn bộ series tồn tại và được phát liên tục. Thêm `request_id` riêng cho mỗi request có thể làm số series tăng đến mức ảnh hưởng nghiêm trọng RAM, TSDB và truy vấn.

## 7. Khắc phục các tình huống thực tế

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Counter giảm đột ngột | Restart, tái khởi tạo metric, đổi backend | `resets()`, logs, `process_start_time_seconds`, lịch deploy |
| `rate()` trống | Chưa đủ 2 samples, cửa sổ quá ngắn, lỗi scrape hoặc series stale | Raw metric, trang `/targets`, đổi cửa sổ cho phù hợp |
| `rate()` có spike bất thường | Reset không được nhận diện, labels đổi, instrumentation sai | So sánh raw samples theo `instance` và thời gian restart |
| Raw tổng giảm khi scale down | Series của instance bị loại khỏi tổng | `sum(rate(...))` thay vì lấy tốc độ của tổng Counter |
| Counter bằng 0 kéo dài | Chưa có sự kiện, nhánh code không tăng hoặc request đi tuyến khác | Gửi lưu lượng thử và kiểm tra instrumentation |
| Counter biến mất khi `up=1` | Labelset chưa tạo, exporter bỏ metric hoặc metric relabel bị drop | Endpoint `/metrics`, `metric_relabel_configs` |
| `resets()` cao dù chỉ một lần restart | Nhiều labelsets cùng reset | Xem theo `instance` và tránh `sum` mọi nhãn |
| `increase()` ra số thập phân | Ngoại suy ở biên cửa sổ | Diễn giải như mức tăng ước lượng |
| Counter tăng nhưng API rất chậm | Counter đo lượng, không đo latency | Instrument Histogram đo độ trễ và các metric saturation |

Các sai lầm nên tránh:

- **Dùng Gauge thay Counter vì muốn giá trị dễ đọc:** loại metric phải phản ánh ngữ nghĩa; traffic/second nên lấy từ Counter bằng `rate()`.
- **Tự bù số âm vào Counter khi restart:** làm hỏng tính tích lũy; hãy để Counter reset và sử dụng PromQL phù hợp.
- **Gán 0 cho mẫu không tồn tại:** sẽ tạo reset giả và làm hỏng biểu đồ/alerts.
- **Coi `resets()` là số restart chắc chắn:** công cụ chỉ thấy sự sụt giảm giữa samples cùng series.
- **Dùng `increase()` làm số sự kiện kiểm toán chính xác:** có ngoại suy và nguy cơ bỏ sót dữ liệu giữa các lần scrape.
- **Tạo label theo từng người dùng hoặc request:** dẫn tới cardinality quá lớn.

## 8. Thực hành kiểm chứng và câu hỏi tự đánh giá

### 8.1. Kịch bản restart có quan sát

1. Chạy demo Python ở phần 5, mở `/metrics` và ghi raw Counter của `result="success"`/`result="error"`.
2. Trong Prometheus, chạy `checkout_requests_total`; quan sát `job`, `instance`, `service` và `result`.
3. Chạy `sum(rate(checkout_requests_total[1m]))` và `sum(increase(checkout_requests_total[5m]))`; diễn giải đơn vị từng biểu thức.
4. Chạy `resets(checkout_requests_total[10m])` trước khi restart; lưu kết quả nếu đủ samples.
5. Dừng và khởi động lại Python; chờ vài vòng scrape, rồi so sánh raw Counter với `rate()` và `resets()`.
6. Trong Grafana, tạo panel raw Counter theo `instance`/`result` và panel `sum(rate(checkout_requests_total[5m]))`. Giải thích vì sao đường raw Counter có thể tụt nhưng tốc độ vẫn có nghĩa nếu việc lấy mẫu đủ tốt.

**Kết quả kỳ vọng:** Counter cục bộ có thể tụt sau restart; `rate()` không xem bước giảm đó là “request âm”; `resets()` tăng khi các samples thể hiện reset. Nếu reset diễn ra giữa các scrapes mà Counter đã tăng vượt mốc cũ, `resets()` có thể không tăng.

### 8.2. Câu hỏi

1. Một Counter có samples `(t=0s, 50)`, `(t=15s, 65)`, `(t=30s, 3)` và `(t=45s, 9)`. Vì sao lấy `(9 - 50) / 45` là sai? Những phần tăng nào có thể quan sát?
2. Hai instances cùng phục vụ API; instance A restart, instance B bình thường. Vì sao phải dùng `sum(rate(requests_total[5m]))`?
3. Một metric `active_sessions` giảm từ 100 xuống 80 dù tiến trình không restart. Metric này nên là Counter hay Gauge?
4. Pod bị xóa khỏi service discovery và `resets()` không tăng. Có thể kết luận Pod không restart không?
5. Muốn cảnh báo tỷ lệ lỗi 5xx tăng, bạn cần những Counter nào và vì sao phải xét đủ traffic?

**Gợi ý đáp án:** (1) Có reset; phần tăng quan sát tối thiểu là `15 + 3 + 6 = 24`, nhưng vẫn có thể bỏ lỡ sự kiện trước restart. (2) `rate()` cần xử lý reset riêng cho từng series trước khi tổng hợp. (3) Gauge vì lượng phiên đang mở tăng/giảm tự nhiên. (4) Không; series biến mất hoặc reset xảy ra giữa các scrapes có thể che mất sự kiện. (5) Counter request tổng và request lỗi, chia hai tổng `rate()` tương ứng; traffic thấp dễ làm tỷ lệ dao động và tạo alert nhiễu.

## 9. Ghi nhớ khi vận hành

**Counter đo tổng đã tích lũy kể từ lần khởi tạo hoặc reset gần nhất.** Không dùng giá trị thô làm request/giây; dùng `rate()` hoặc `increase()` để phân tích theo cửa sổ, dùng `resets()` để hỗ trợ điều tra. Khi nhiều instance cùng hoạt động, **tính tốc độ từng series trước rồi mới tổng hợp**.

Việc restart là hành vi bình thường trong vận hành dịch vụ; thiết kế scrape, labels, PromQL, recording/alerting rules và Grafana phải tính đến khả năng Counter reset hoặc series thay đổi. Đồng thời cần kiểm soát cardinality, chất lượng mẫu và giới hạn retention của TSDB để thông tin quan sát có ý nghĩa và hiệu quả.
