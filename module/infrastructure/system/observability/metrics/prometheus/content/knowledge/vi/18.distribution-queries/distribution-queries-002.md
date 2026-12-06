# Tính số quan sát và độ trễ trung bình trên một cửa sổ

Một API Spring Boot được Prometheus scrape đều đặn. Dashboard hiển thị số request nhưng đội vận hành cần trả lời thêm hai câu hỏi:

- **Trong 5 phút vừa qua có khoảng bao nhiêu lần gọi API hoàn tất?**
- **Thời gian xử lý trung bình của tất cả lần gọi đó là bao nhiêu giây, kể cả khi nhiều pod có lưu lượng khác nhau?**

Đây là bài toán cơ bản nhưng rất quan trọng của **truy vấn phân phối**. Histogram, summary và Micrometer Timer thường lưu **số lần quan sát** (*count*) cùng **tổng các giá trị được quan sát** (*sum*). Với độ trễ, mỗi observation là một lần xử lý, còn giá trị quan sát là số giây lần xử lý ấy kéo dài. Từ hai thành phần cộng được này, PromQL tính được lưu lượng và mean latency trên một cửa sổ mà không phải tải từng request riêng lẻ.

Trong chương **Truy vấn phân phối** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học đi từ nguồn metrics → scrape → TSDB → PromQL → Grafana/recording/alerting rules. Trọng tâm là **đúng loại metric, đúng cửa sổ, đúng tập nhãn và đúng trọng số**, đồng thời phân biệt classic histogram, summary với native histogram để tránh một query chạy đúng cú pháp nhưng sai đại lượng.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Giải thích ý nghĩa của <code>_count</code>, <code>_sum</code> và <code>_bucket</code> trên classic histogram; xác định thành phần tương ứng trên native histogram.
2. Phân biệt **số observations tích lũy**, **số observations tăng trong cửa sổ** và **observations/giây**.
3. Tính độ trễ trung bình bằng <code>rate(_sum[5m]) / rate(_count[5m])</code>, rồi tổng hợp nhiều instance theo **đúng trọng số lưu lượng**.
4. Áp dụng <code>histogram_count()</code> và <code>histogram_sum()</code> cho native histogram, không trộn query native với classic histogram.
5. Giải thích các ảnh hưởng của Counter reset, missed scrapes, khoảng nhìn lại, zero traffic và nhãn không khớp.
6. Phân biệt mean latency với p95/p99, và giải thích vì sao không thể tính phân vị từ <code>_sum</code> và <code>_count</code> đơn thuần.
7. Viết các biểu thức PromQL, recording/alerting rules, Grafana panels và kiểm tra endpoint/API qua một bài thực hành.
8. Kiểm soát cardinality, tránh phép tính chi phí cao hoặc alert sai do dữ liệu rỗng và giao dịch ít.

## 2. Ba đại lượng: count, sum và mean

Xét ba request đã hoàn tất:

| Request | Thời gian xử lý |
|---|---:|
| A | 0,10 giây |
| B | 0,15 giây |
| C | 0,35 giây |

Định nghĩa:

~~~text
Số observations (count) = 3 lần
Tổng duration (sum)      = 0,10 + 0,15 + 0,35 = 0,60 giây
Mean latency             = sum / count = 0,60 / 3 = 0,20 giây
                         = 200 milliseconds / lần
~~~

**Mean latency** trả lời thời gian trung bình mỗi request trong tập quan sát. Nó **không** nói rằng tất cả requests đều hoàn tất trong 200 ms: request C mất 350 ms. Muốn biết phần đuôi phân phối, cần bucket histogram hoặc dữ liệu phân vị thích hợp.

Đối với nhiều lần gọi, tổng count và tổng sum có thể cộng được:

~~~text
count của hai tập rời nhau = count_A + count_B
sum của hai tập rời nhau   = sum_A + sum_B

mean của hai tập gộp lại  = (sum_A + sum_B) / (count_A + count_B)
~~~

Chính tính chất cộng được này cho phép Prometheus tính mean latency của **toàn service qua nhiều replicas**, miễn các metrics thật sự đo cùng một loại sự kiện, thời gian và đơn vị.

### Đơn vị phải nhất quán

Với metric có hậu tố <code>_duration_seconds</code>:

- <code>_count</code>: số lần quan sát, **không có đơn vị thời gian**.
- <code>_sum</code>: tổng các thời lượng, đơn vị **giây**.
- <code>_sum / _count</code>: **giây mỗi lần quan sát**.
- Khi hiển thị milliseconds: nhân mean (giây) với **1000**, hoặc để Grafana tự định dạng đơn vị.

Không chia một <code>_sum</code> đo **milliseconds** cho một <code>_count</code> rồi gắn đơn vị seconds. Tốt nhất instrumentation xuất duration với đơn vị cơ sở giây, theo quy ước Prometheus.

## 3. Nguồn dữ liệu nào chứa count và sum?

| Loại metric | Thành phần xuất ra | Dùng để tính số observations/mean? | Phân vị phía Prometheus? |
|---|---|---|---|
| **Classic histogram** | <code>name_bucket{le="..."}</code>, <code>name_count</code>, <code>name_sum</code> | **Có** qua <code>_count</code>/<code>_sum</code> | Có, từ các buckets qua <code>histogram_quantile()</code> |
| **Summary** | <code>name_count</code>, <code>name_sum</code>, có thể có sample quantiles | **Có** qua <code>_count</code>/<code>_sum</code> | Không suy ra phân vị gộp service chỉ từ <code>_count</code>/<code>_sum</code> |
| **Native histogram** | Một series tên <code>name</code> chứa histogram samples | **Có** qua <code>histogram_count()</code>/<code>histogram_sum()</code> | Có, qua <code>histogram_quantile()</code> trên histogram |
| **Gauge duration hiện tại** | Một giá trị đang đo, ví dụ thời gian tác vụ đang chạy | **Không** có số observations/tổng duration tích lũy | Không, nếu chỉ có một Gauge |
| **Counter request riêng** | <code>requests_total</code> | Đếm requests nhưng **không chứa sum duration** | Không |

**Cùng một câu hỏi nhưng PromQL khác nhau tùy định dạng histogram.** Đừng viết <code>http_request_duration_seconds_count</code> khi nguồn chỉ phát native histogram <code>http_request_duration_seconds</code>; cũng đừng gọi <code>histogram_count()</code> trên float Counter của classic histogram.

## 4. Classic histogram: một ví dụ exposition hoàn chỉnh

Giả sử exporter cung cấp classic histogram:

~~~text
# HELP http_request_duration_seconds Request duration in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="0.1"} 320
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="0.3"} 820
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="1.0"} 960
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="+Inf"} 1000
http_request_duration_seconds_sum{service="checkout",instance="pod-a"} 135
http_request_duration_seconds_count{service="checkout",instance="pod-a"} 1000
~~~

Các giá trị trên là **minh họa**, chưa phải dữ liệu từ một exporter thật:

- <code>_bucket{le="0.3"} = 820</code> nghĩa là có **820 observations tích lũy có duration không vượt quá 0,3 giây**, tính từ lúc counter được khởi tạo (và chưa reset).
- Bucket là **tích lũy**: bucket <code>le="1.0"</code> bao gồm cả các observations thuộc bucket <code>le="0.3"</code>. **Không cộng mọi bucket** để lấy tổng requests.
- <code>_bucket{le="+Inf"} = 1000</code> tương ứng tổng observations và thông thường bằng <code>_count = 1000</code>.
- <code>_sum = 135</code> giây là **tổng thời gian tất cả 1000 observations**.
- <code>135 / 1000 = 0,135</code> giây là **mean tích lũy từ khi bộ đếm bắt đầu**, không phải mean riêng của 5 phút vừa qua.

Lý do cần một **cửa sổ**: tổng duration và số request có thể đã tích lũy từ nhiều giờ/ngày trước, qua những trạng thái tải rất khác. Để tính mean **gần đây**, phải xác định **độ tăng** trong cửa sổ, không chia raw values kể từ lần restart.

## 5. Sơ đồ luồng đo lường

~~~mermaid
flowchart LR
    APP["App/exporter<br/>mỗi request hoàn tất"] --> OBS["Quan sát duration (giây)<br/>histogram/summary/timer"]
    OBS --> CNT["count tích lũy<br/>_count"]
    OBS --> SUM["sum thời gian tích lũy<br/>_sum"]
    CNT --> SCR["Prometheus scrape<br/>theo scrape_interval"]
    SUM --> SCR
    SCR --> TSDB["TSDB<br/>samples theo timestamp"]
    TSDB --> RATE["rate(...[5m]) / increase(...[5m])<br/>reset-aware, extrapolated"]
    RATE --> THR["Tần suất / số observations<br/>từ count"]
    RATE --> AVG["Mean duration<br/>rate(sum) / rate(count)"]
    THR --> OUT["Grafana / recording rules / alerts"]
    AVG --> OUT
~~~

**Prometheus không lấy trực tiếp từng request từ exporter** theo một cuộc gọi API. Nó scrape snapshots của các counters và histograms; PromQL diễn giải **chênh lệch của những snapshots trong thời gian**. Mọi số “observations trong 5 phút” được tính từ dữ liệu scrape có thể là **ước lượng** do ngoại suy/thiếu mẫu, không phải bản ghi giao dịch đầy đủ.

## 6. Số quan sát đã hoàn tất: dùng <code>rate(_count)</code> và <code>increase(_count)</code>

Giả sử metric là <code>http_request_duration_seconds_count</code>. Vì đây là Counter (số lần được ghi nhận tích lũy), bạn có hai cách diễn giải:

~~~promql
# Lưu lượng trung bình: observations mỗi giây trên cửa sổ 5 phút.
rate(http_request_duration_seconds_count{job="checkout"}[5m])

# Số observations tăng trong 5 phút (ước lượng, có extrapolation).
increase(http_request_duration_seconds_count{job="checkout"}[5m])
~~~

**Quan hệ:**

~~~text
increase(count[5m]) ≈ rate(count[5m]) × 300 giây

rate = 2 observations/giây
  ⇒ increase ≈ 600 observations / 5 phút
~~~

Với cùng series, window và thời điểm đánh giá, Prometheus định nghĩa <code>increase()</code> như <code>rate()</code> nhân độ dài cửa sổ tính bằng giây. Kết quả **có thể không nguyên**, vì Prometheus nhận diện Counter resets và ngoại suy các biến động đến biên cửa sổ.

### Tính cho toàn service

~~~promql
# Số request đã hoàn tất, gộp các pods theo service/environment.
sum by (service, environment) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)

# Tần suất request hoàn tất trên giây.
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Thực hiện **<code>rate/increase</code> từng series trước rồi <code>sum</code>** để xử lý reset riêng từng instance. Cộng raw <code>_count</code> trước có thể che reset của một pod khi các pods khác đang tăng.

### Đếm observation là đếm gì?

Một histogram đo duration ở **điểm kết thúc của handler** thường chỉ tăng <code>_count</code> **sau khi request hoàn tất/được record**. Nó có thể bao gồm cả HTTP 2xx, 4xx, 5xx, timeout hoặc exception tùy vị trí instrument và outcome. Không tự coi nó là “HTTP requests nhận vào” hay “orders commit thành công” nếu contract chỉ đếm **duration observations**.

Một service có retries có thể tạo nhiều duration observations cho cùng một đơn nghiệp vụ. Khi cần số transaction duy nhất để đối soát, dùng database/event store được thiết kế cho nghiệp vụ, không thay bằng <code>increase(_count)</code>.

## 7. Độ trễ trung bình trên cửa sổ: công thức chuẩn

Với classic histogram hoặc summary duration **không âm**:

~~~promql
# Mean duration (giây/request) cho TỪNG series trong 5 phút.
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
~~~

Tại mỗi thời điểm đánh giá, <code>rate(_sum[5m])</code> có đơn vị **giây duration/giây thực**, còn <code>rate(_count[5m])</code> là **requests/giây thực**. Chia hai đại lượng:

~~~text
(giây duration / giây thực)
-------------------------- = giây duration / request
 (requests / giây thực)
~~~

**Không cần thêm <code>* 300</code> khi chia rate(sum) cho rate(count)**: số giây cửa sổ đã khử nhau. Dùng <code>increase()</code> cũng cho cách nhìn tương đương:

~~~promql
increase(http_request_duration_seconds_sum[5m])
/
increase(http_request_duration_seconds_count[5m])
~~~

Nếu dữ liệu cùng series/window và hợp lệ, tỷ lệ giữa hai mức tăng tương ứng với tỷ lệ giữa hai rates. Tuy nhiên, vì scrape timestamps, staleness và reset của hai thành phần có thể gây vấn đề, luôn so **cùng cửa sổ, cùng nhãn, cùng thời điểm** và kiểm tra dữ liệu gốc khi có khác biệt bất thường.

### Mean của service có nhiều pod

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Thứ tự rất quan trọng:

1. Tính rate của <code>_sum</code> trên **mỗi time series**; phát hiện reset.
2. Cộng các duration-rates theo **service/environment**.
3. Tính rate của <code>_count</code> riêng từng series; cộng theo **cùng nhãn**.
4. Chia **tổng duration-rate / tổng observation-rate**.

Biểu thức trả một instant vector có đơn vị **giây/observation** theo <code>{service,environment}</code>. Không chia riêng theo pod rồi <code>avg by(service)</code> nếu lưu lượng giữa các pod không bằng nhau.

## 8. Bảng tính tay: tại sao phải lấy trung bình có trọng số?

Giả sử trong một cửa sổ 5 phút, sau khi xử lý Counter reset/ngoại suy, ta nhận các mức tăng minh họa:

| Pod | Observations tăng (count) | Tổng duration tăng (sum) | Mean của pod |
|---|---:|---:|---:|
| pod-a | 100 requests | 10 giây | 0,10 giây |
| pod-b | 10 requests | 5 giây | 0,50 giây |
| **Tổng service** | **110 requests** | **15 giây** | **15 / 110 ≈ 0,13636 giây** |

Pod-a xử lý nhiều requests hơn pod-b **10 lần**, vì vậy nó phải đóng góp trọng số **10 lần** trong mean của toàn service.

### Cách sai: trung bình hai giá trị mean

~~~text
(mean_a + mean_b) / 2
= (0,10 + 0,50) / 2
= 0,30 giây = 300 ms
~~~

Sai vì phương pháp này cho **mỗi pod trọng số bằng nhau**, bất kể pod-a phục vụ 100 requests và pod-b chỉ phục vụ 10.

### Cách đúng: tổng duration / tổng observations

~~~text
(sum_a + sum_b) / (count_a + count_b)
= (10 + 5) / (100 + 10)
= 15 / 110
≈ 0,13636 giây = 136,36 ms
~~~

PromQL đúng:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

PromQL dễ bị dùng sai:

~~~promql
# KHÔNG đúng nếu mục tiêu là mean LATENCY CỦA TẤT CẢ REQUESTS.
avg by (service) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Trong query sai, mỗi pod có một giá trị mean rồi những giá trị ấy được lấy trung bình đơn giản. Query chỉ phù hợp nếu câu hỏi **thật sự là trung bình mean của các pod**, không phải mean của tất cả requests.

## 9. Một ví dụ nhiều nhãn: giữ đúng phạm vi khi tổng hợp

Giả sử các series còn có:

~~~text
service="checkout"
environment="prod"
region="ap-southeast-1"
instance="pod-a"
method="POST"
route="/checkout"
status="200"
~~~

Muốn tính **độ trễ trung bình theo service/environment/region/route**, bất kể pod và HTTP status:

~~~promql
sum by (service, environment, region, route) (
  rate(http_request_duration_seconds_sum{
    environment="prod",
    route="/checkout"
  }[5m])
)
/
sum by (service, environment, region, route) (
  rate(http_request_duration_seconds_count{
    environment="prod",
    route="/checkout"
  }[5m])
)
~~~

Nếu muốn **chỉ request thành công**, cả tử và mẫu đều phải dùng **cùng bộ lọc outcome**, chẳng hạn <code>status=~"2.."</code> nếu metric thật có label <code>status</code>. Chỉ lọc status ở tử số nhưng không lọc ở mẫu số sẽ chia tổng thời gian requests thành công cho **số requests của mọi status**, tạo ra mean sai.

### Mất nhãn khi dùng <code>by</code>

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
~~~

Biểu thức đã lọc production, nhưng **nhãn <code>environment</code> bị bỏ** vì <code>by(service)</code> chỉ giữ nhãn service. Với recording/alerting rules cần biết môi trường hoặc owner team, phải chủ động giữ <code>environment</code>, <code>region</code>, <code>owner_team</code> theo contract.

### Tránh phối hợp hai tập label không cùng khóa

~~~promql
# SAI MỤC TIÊU: tử theo service+region, mẫu chỉ theo service.
sum by (service, region) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))
~~~

Phép chia nhị phân giữa hai instant vectors **không tự broadcast** dữ liệu theo region; các label sets có thể không ghép nhau. Cách đơn giản nhất là tổng hợp **cả hai vế về cùng một tập nhãn**. Nếu cần <code>on()/ignoring()/group_left</code> cho vector matching, phải hiểu rõ cardinality và semantics trước khi dùng.

## 10. Cửa sổ <code>[5m]</code> và khoảng hiển thị biểu đồ là hai việc khác nhau

Biểu thức:

~~~promql
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
~~~

được đánh giá **tại một thời điểm <code>t</code>**, dùng samples trong 5 phút gần <code>t</code>. Khi Grafana vẽ 24 giờ, nó thường gửi **range query** đánh giá biểu thức tại nhiều timestamp khác nhau (theo <code>start/end/step</code>).

~~~text
API query_range: start=12:00, end=12:10, step=1m
Expression:      rate(sum[5m]) / rate(count[5m])

Evaluate 12:08 → cửa sổ (12:03,12:08]
Evaluate 12:09 → cửa sổ (12:04,12:09]
Evaluate 12:10 → cửa sổ (12:05,12:10]
~~~

Với Prometheus 3.x, bộ chọn range vector lấy các mẫu trong cửa sổ **biên trái mở, biên phải đóng**. Các cửa sổ ở ba evaluation timestamps **chồng lấp**; một request quan sát được có thể góp phần vào nhiều điểm của đồ thị khi các cửa sổ trượt qua nó.

**Không cộng mọi điểm <code>increase(_count[5m])</code> trên đồ thị 24 giờ** rồi gọi là tổng requests 24 giờ: cùng một request có thể được tính nhiều lần trong các cửa sổ chồng lấp.

### Ba thông số thời gian khác nhau

| Thông số | Ý nghĩa | Ví dụ |
|---|---|---|
| <code>scrape_interval</code> | Tần suất Prometheus thu mẫu gốc | <code>15s</code> |
| <code>[5m]</code> | Khoảng raw samples được rate/increase nhìn lại **mỗi lần đánh giá** | <code>5m</code> |
| <code>step</code> của <code>query_range</code> | Khoảng cách giữa những điểm được tính trên biểu đồ | <code>60s</code> |

Không cần <code>step = scrape_interval</code>. Với scrape 15 giây và window 5 phút, mỗi lần đánh giá rate có khoảng 20 mẫu nếu không bị gián đoạn; một biểu đồ có <code>step=1m</code> chỉ hiển thị một điểm mỗi phút, chứ không làm mất bớt những raw samples dùng để tính mỗi điểm.

## 11. Reset, extrapolation và vấn đề “số quan sát thập phân”

<code>_count</code> là Counter tích lũy: giá trị tăng khi có observations và thường reset khi exporter/JVM restart.

~~~text
12:01 count = 1200
12:02 count = 1220
12:03 process restart, count = 3
12:04 count = 24
~~~

Nếu lấy <code>24 - 1200</code> sẽ được số âm — vô lý khi đo số observations. <code>rate()</code> và <code>increase()</code> nhận diện các lần giảm như Counter reset và ước lượng lượng tăng có thể quan sát.

Do mốc scrape thường không trùng chính xác đầu/cuối cửa sổ, Prometheus còn **ngoại suy** ra biên. Kết quả:

~~~promql
increase(http_request_duration_seconds_count[5m])
~~~

có thể là <code>137.4</code> dù exporter chỉ từng tăng counter bằng số nguyên. Đây là **ước lượng trên chuỗi thời gian**, không khẳng định có “0,4 request” thật.

Tương tự, mức tăng <code>_sum</code> là tổng duration **ước lượng từ các mẫu tích lũy**, không phải log từng latency. Nếu ứng dụng chết/đứt mạng giữa hai scrape, sự kiện chưa từng xuất hiện trong samples có thể không thể phục hồi; không dùng những phép tính này làm sổ kế toán.

### Thứ tự xử lý reset bắt buộc

~~~promql
# ĐÚNG: rate từng Counter series trước khi cộng pods.
sum by (service) (rate(http_request_duration_seconds_count[5m]))

# SAI CÚ PHÁP và sai hướng xử lý reset:
rate(sum by (service) (http_request_duration_seconds_count)[5m])
~~~

Ngay cả khi viết lại phép tính thứ hai bằng subquery, “rate của tổng Counter” có thể làm **reset một pod bị che bởi pod khác đang tăng**. Vì vậy quy tắc là **rate/increase từng series trước**, rồi mới aggregation theo nhãn.

## 12. Không có traffic, không có sample và mẫu số bằng 0

Ba trạng thái sau **khác nhau**:

1. **Target scrape thành công nhưng không có request mới:** <code>rate(_count[5m])</code> có thể là 0; mean duration trong cửa sổ không được xác định vì không có observations.
2. **Counter mới được tạo, chỉ có một mẫu:** <code>rate()</code> có thể trả **không có series** vì chưa đủ samples.
3. **Target không tồn tại hoặc stale:** cả <code>_count</code> và <code>_sum</code> có thể vắng mặt; query không trả về dữ liệu, không có nghĩa mean bằng 0.

Khi mẫu số bằng 0:

~~~promql
rate(_sum[5m]) / rate(_count[5m])
~~~

có thể tạo giá trị không xác định (NaN) trong các tình huống phù hợp. Khi cả hai series không tồn tại, phép chia vector thường **không có phần tử kết quả**. Đừng cấu hình Grafana đổi “No data” thành 0 ms và tuyên bố hệ thống xử lý nhanh.

### Giới hạn theo lưu lượng tối thiểu

Ví dụ chỉ hiển thị mean latency khi có hơn 30 observations ước lượng trong 5 phút:

~~~promql
(
  sum by (service, environment) (
    rate(http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service, environment) (
    rate(http_request_duration_seconds_count[5m])
  )
)
and on (service, environment)
(
  sum by (service, environment) (
    increase(http_request_duration_seconds_count[5m])
  ) > 30
)
~~~

Toán tử <code>and</code> lọc **những nhóm đã đủ lưu lượng**; nó không tự tạo giá trị 0 cho những nhóm không có series. Ngưỡng 30 chỉ là minh họa, không phải ngưỡng thống kê chung cho mọi SLO.

### <code>clamp_min</code> có giải quyết thiếu dữ liệu?

Có thể dùng <code>clamp_min(denominator, 0.000001)</code> để tránh mẫu số quá nhỏ trong một alert được thiết kế rõ. Nhưng kỹ thuật này:

- **Không** làm series bị thiếu xuất hiện.
- Có thể tạo một giá trị mean méo nếu bạn xem nó là số đo thật khi không có traffic.
- Không thay thế điều kiện lưu lượng tối thiểu hoặc giám sát scrape health.

Trong dashboard, thường tốt hơn hiển thị **“No observations”** thay vì một mean giả khi sample size là 0.

## 13. Classic histogram và summary: công thức count/mean giống nhau, quantile khác nhau

Với một summary tên <code>rpc_duration_seconds</code>, output có thể có:

~~~text
rpc_duration_seconds_count{service="billing",instance="a"} 1200
rpc_duration_seconds_sum{service="billing",instance="a"} 250.4
rpc_duration_seconds{service="billing",instance="a",quantile="0.5"} 0.12
rpc_duration_seconds{service="billing",instance="a",quantile="0.95"} 0.73
~~~

Nếu duration không âm, <code>_count</code>/<code>_sum</code> hoạt động như Counters. Do đó tính mean:

~~~promql
sum by (service) (
  rate(rpc_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(rpc_duration_seconds_count[5m])
)
~~~

hoàn toàn tương tự classic histogram.

**Điểm khác biệt:** client-calculated summary quantiles (ví dụ <code>quantile="0.95"</code>) thông thường **không cộng gộp chính xác giữa các pod**. Bạn không thể lấy <code>avg</code> của p95 từng pod để gọi đó là p95 của toàn service. Nhưng <code>_count</code>/<code>_sum</code> vẫn cộng được, nên **mean có trọng số** của service vẫn tính được.

Một summary **không xuất quantiles** vẫn có thể hữu ích cho count và mean. Nếu mục tiêu là p95 toàn service, cân nhắc classic/native histogram thay vì chỉ summary quantiles.

## 14. Native histogram: <code>histogram_count</code>, <code>histogram_sum</code> và <code>histogram_avg</code>

Native histogram không nhất thiết tạo các float series <code>_count</code> và <code>_sum</code> theo cách classic histogram. Nó có thể lưu một **histogram sample** trực tiếp dưới tên metric, ví dụ:

~~~text
http_request_duration_seconds{service="checkout",instance="pod-a"}
~~~

Với native histogram **Counter** có dữ liệu hợp lệ:

~~~promql
# Observations/giây cho MỖI native histogram series.
histogram_count(
  rate(http_request_duration_seconds[5m])
)

# Tổng duration/giây thực cho MỖI series.
histogram_sum(
  rate(http_request_duration_seconds[5m])
)

# Mean duration của MỖI series trong 5 phút.
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Hàm <code>histogram_avg()</code> trên một native histogram tương đương ý nghĩa với <code>histogram_sum(h) / histogram_count(h)</code> cho cùng histogram <code>h</code>.

### Mean của toàn service khi có nhiều native histogram series

~~~promql
sum by (service, environment) (
  histogram_sum(
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
/
sum by (service, environment) (
  histogram_count(
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

Đây là cách làm **tương đương classic histogram về ngữ nghĩa**: count và sum có thể cộng, mean chỉ được tính sau khi aggregate đúng trọng số.

### Đếm observations trong 5 phút với native histogram

~~~promql
sum by (service, environment) (
  histogram_count(
    increase(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

Muốn tần suất quan sát mỗi giây, dùng <code>histogram_count(rate(...))</code> thay vì <code>increase(...)</code>.

### Có thể aggregate native histogram trước khi tách count/sum?

Trong các trường hợp các native histograms tương thích, bạn có thể viết:

~~~promql
# Một histogram rate đã được cộng theo service trước khi tính mean.
histogram_avg(
  sum by (service, environment) (
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

Nhưng nếu histogram schemas không tương thích, một số phép kết hợp có thể bỏ phần tử kèm cảnh báo. Cách tách sum/count rồi aggregate thường dễ giải thích và kiểm tra count/mean cho người học; nếu cần phân phối/p95, aggregate histogram đúng chuẩn và kiểm tra schema.

**Không gọi <code>histogram_count()</code> trực tiếp trên <code>http_request_duration_seconds_count</code> kiểu float**: hàm này chỉ xử lý histogram samples, bỏ qua float samples.

## 15. Vì sao cần <code>rate(histogram)</code> **trước** <code>histogram_count</code>?

Với native histogram Counter:

~~~promql
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

đo số observations **mỗi giây trong cửa sổ** và xử lý reset của histogram gốc. Nếu bạn làm:

~~~promql
# KHÔNG đúng mục tiêu: chỉ lấy count tích lũy hiện tại,
# không phải số observations MỚI trong 5 phút.
histogram_count(http_request_duration_seconds)
~~~

thì kết quả là count tích lũy trong histogram ở **một thời điểm**, phụ thuộc uptime của process.

Không viết:

~~~promql
# Thử gắn [5m] trực tiếp vào kết quả function là sai range selector.
rate(histogram_count(http_request_duration_seconds)[5m])
~~~

Ngoài vấn đề cú pháp, một subquery trên <code>histogram_count()</code> có thể làm mất cơ chế nhận diện reset đặc thù của native histogram. Dùng **<code>rate(native_histogram[5m])</code> trước, rồi <code>histogram_count/histogram_sum</code>**.

### Lưu ý khi migrate từ classic sang native

- Một service có thể song song xuất classic và native histogram trong quá trình chuyển đổi; không cộng **hai cách biểu diễn của cùng observations** vì sẽ đếm trùng.
- Nếu một range vector chứa **trộn float và native histogram samples**, <code>rate/increase</code> có thể bỏ series và trả warning annotation.
- Bộ nhãn, tên metric, histogram flavor, phiên bản exporter/Prometheus và tính tương thích bucket schema phải được kiểm tra thực tế.
- Không mặc định đổi query classic sang native chỉ bằng cách xóa hậu tố <code>_count</code>; cả cấu trúc dữ liệu và hàm đều thay đổi.

## 16. Micrometer Timer trong Spring Boot: một tình huống quen thuộc

Trong Spring Boot, Actuator cùng Micrometer Prometheus registry có thể xuất Timer dưới tên dạng:

~~~text
checkout_payment_authorization_seconds_count{service="checkout",outcome="approved"} 1200
checkout_payment_authorization_seconds_sum{service="checkout",outcome="approved"} 173.5
checkout_payment_authorization_seconds_max{service="checkout",outcome="approved"} 1.2
~~~

Đây là **ví dụ tên metric**, phải xác nhận trên endpoint thật. Micrometer Timer ghi **count** và **total time** cho các thao tác đã record. Histogram <code>_seconds_bucket</code> chỉ có khi cấu hình phân phối/histogram hỗ trợ.

### Số lần xác thực thanh toán đã hoàn tất trong 10 phút

~~~promql
sum by (service, outcome) (
  increase(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[10m])
)
~~~

### Mean thời gian xác thực của toàn service

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_sum{
    environment="prod"
  }[10m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[10m])
)
~~~

Khi bỏ nhãn <code>outcome</code>, cả approved, declined và error có duration đã record đều được tính vào mean chung. Nếu chỉ đo thành công, dùng **cùng bộ lọc <code>outcome="approved"</code> ở hai vế**.

**Timer count đã đếm các lần đo duration.** Không cần thêm một Counter khác để đếm chính xác cùng những Timer attempts, trừ khi metric Counter ấy có **sự kiện nghiệp vụ khác** (ví dụ đơn được commit thành công thay vì lần xác thực payment).

### Độ trễ khi có tác vụ đang chạy

Thông thường Timer ghi observation **khi thao tác hoàn tất**. Một request bị treo nhiều phút có thể chưa được tính vào count/sum của Timer trước khi nó kết thúc. Nếu SLO quan tâm tác vụ đang chạy, phải bổ sung chỉ số về in-flight/long task hoặc timeout; không lấy mean của các requests đã hoàn tất làm bằng chứng rằng không có requests đang treo.

## 17. Mean khác p95/p99: không suy phân vị từ sum/count

Xét hai tập request:

~~~text
Tập A: 100ms, 100ms, 100ms, 100ms, 600ms
Tập B: 200ms, 200ms, 200ms, 200ms, 200ms

Cả hai có count=5, sum=1000ms, mean=200ms.
Nhưng phân phối và đuôi độ trễ khác nhau.
~~~

Vì vậy **<code>_sum</code> và <code>_count</code> không đủ để tính p95/p99** của request duration. Cần phân phối bucket hoặc dữ liệu chi tiết.

### p95 classic histogram theo service

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Ở đây nhãn <code>le</code> đại diện ranh giới **cumulative bucket** nên **phải giữ qua aggregation**. Hàm <code>histogram_quantile()</code> ước lượng quantile từ bucket rates; kết quả có sai số theo cấu hình bucket.

### p95 native histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

Native histogram giữ bucket structure bên trong histogram sample, không cần nhãn <code>le</code>.

### Những phép tính không đúng

- <code>histogram_quantile(0.95, _count)</code>: không thể lấy quantile từ count đơn lẻ.
- <code>avg(p95_pod)</code>: trung bình p95 từng pod không phải p95 của toàn service.
- <code>quantile_over_time(0.95, mean_latency[1h])</code>: là quantile của **những giá trị mean latency theo thời điểm**, không phải p95 **từng request** trong 1 giờ.
- <code>sum(_bucket)</code> không giữ <code>le</code>: mất thông tin ranh giới của classic histogram.

**Mean và p95 bổ sung nhau:** mean phù hợp quan sát xu hướng chung và tác động tài nguyên, còn p95/p99 giúp phát hiện tail latency. Một service có mean tốt nhưng p99 xấu vẫn có thể vi phạm SLO người dùng.

## 18. Count là số observations, không phải số samples hay số targets

Ba biểu thức sau hỏi ba đại lượng khác nhau:

~~~promql
# 1. Số observations HOÀN TẤT tăng trong 5m
# (nếu histogram count đo thời gian của mỗi request hoàn tất).
increase(http_request_duration_seconds_count[5m])

# 2. Số lần Prometheus có sample của series _count trong 5m.
count_over_time(http_request_duration_seconds_count[5m])

# 3. Số target đang xuất series _count tại mốc đánh giá.
count(http_request_duration_seconds_count)
~~~

Ví dụ một exporter có Counter <code>_count</code> tăng từ 1000 lên 1600 trong 5 phút, còn Prometheus scrape mỗi 15 giây:

~~~text
increase(_count[5m])                ≈ 600 observations
count_over_time(_count[5m])         ≈ 20 samples
count(_count)                       = 1 series, nếu chỉ một target
~~~

**Đừng nhầm số samples với số requests.** Dùng <code>scrape_samples_scraped</code> để điều tra lượng metrics trong một lần scrape, không phải đo requests do ứng dụng phục vụ.

## 19. Cách chọn cửa sổ cho mean latency

Một cửa sổ quá ngắn có thể có ít observations, dẫn đến mean rất nhiễu; một cửa sổ quá dài che những đợt tăng latency kéo dài vài phút.

| Cửa sổ | Khi có thể phù hợp | Rủi ro |
|---|---|---|
| <code>[1m]</code> | Service lưu lượng cao, scrape nhanh, muốn phát hiện biến động sớm | Ít samples khi scrape 30–60s, mean dễ dao động |
| <code>[5m]</code> | Điểm khởi đầu thông dụng cho dashboard/alert dịch vụ có lưu lượng ổn định | Có thể bỏ bớt spike ngắn |
| <code>[15m]</code> | Service lưu lượng vừa, cần cảnh báo ổn định hơn | Phản ứng chậm với thay đổi mới |
| <code>[1h]</code> | Tổng quan xu hướng dài hạn, traffic ít | Dễ che sự cố vừa xuất hiện |

Chọn window nên dựa trên:

1. <code>scrape_interval</code>: cần ít nhất **hai samples** của Counter trong cửa sổ để rate có cơ sở; trong thực tế cần dư địa cho missed scrapes.
2. **Số observations tăng**: có nhiều raw scrape samples không đồng nghĩa có nhiều requests; Counter có thể đứng yên khi ít traffic.
3. Mục tiêu SLO và thời gian cảnh báo: một alert 5 phút cần nhạy với suy giảm ngắn hạn hay chỉ với sự cố kéo dài?
4. Chất lượng dữ liệu: missing scrapes, staleness, instance churn và thay đổi label.
5. Chi phí query: nhiều series, cửa sổ dài và nhiều evaluation timestamps tăng tải lên TSDB/PromQL.

### Low-traffic service

Một API chỉ có 3 requests trong 5 phút có thể có mean 100 ms khi cả ba đều nhanh, rồi nhảy lên 2 giây chỉ vì request thứ tư chậm. Sự biến động này là **tính chất của sample size nhỏ**, không nhất thiết là lỗi PromQL.

Với service ít traffic, nên hiển thị song song:

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count[15m])
)
~~~

và mean 15 phút tương ứng. Nếu không có đủ observations, dashboard có thể chỉ ghi **“insufficient traffic”** thay vì so với một ngưỡng tuyệt đối.

## 20. Dùng recording rules để giữ thành phần cộng được

Thay vì chỉ record mean latency, có thể record riêng **duration-rate** và **observation-rate** ở cùng tập nhãn, sau đó chia:

~~~yaml
groups:
  - name: api-distribution-recording
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_request_duration_seconds_sum{
              job="api"
            }[5m])
          )

      - record: service:http_request_observations:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_request_duration_seconds_count{
              job="api"
            }[5m])
          )
~~~

Query mean từ recording rules:

~~~promql
service:http_request_duration_seconds:rate5m
/
service:http_request_observations:rate5m
~~~

Ưu điểm:

- Hai series recording có đơn vị nhất quán theo giây và nhãn chung.
- Dashboard/alerts không phải lặp lại các phép <code>rate</code> trên hàng nghìn raw series.
- Vẫn có thể dùng thành phần count-rate để lọc thấp lưu lượng hoặc đổi mục tiêu panel.

Hạn chế:

- Đây là kết quả từ **cửa sổ gốc 5 phút tại mỗi lần rule evaluation**, không phải histogram raw để tái tạo tùy ý mọi window khác.
- Những nhãn đã bỏ (<code>instance</code>, <code>method</code>, <code>status</code>) không thể phục hồi từ recording series.
- Recording rules **thêm series mới vào TSDB**, không xóa raw series; cần đánh giá cardinality và retention.
- Nếu cần p95, phải giữ/record các buckets có <code>le</code> hoặc native histograms phù hợp, không thể suy p95 từ hai recording rates đơn lẻ.

Khi muốn alert theo <code>owner_team</code>, hãy giữ nhãn sở hữu có kiểm chứng ngay từ biểu thức recording hoặc bổ sung metadata theo quy trình được kiểm soát.

## 21. Alert độ trễ trung bình có điều kiện lưu lượng tối thiểu

Ví dụ chỉ cảnh báo khi mean latency lớn hơn **300 ms** và có **hơn 50 observations trong 10 phút**:

~~~yaml
groups:
  - name: api-latency
    rules:
      - alert: ApiMeanLatencyHigh
        expr: |
          (
            sum by (service, environment) (
              rate(http_request_duration_seconds_sum{
                job="api",environment="prod"
              }[10m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(http_request_duration_seconds_count{
                  job="api",environment="prod"
                }[10m])
              ),
              0.000001
            )
          ) > 0.3
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(http_request_duration_seconds_count{
                job="api",environment="prod"
              }[10m])
            ) > 50
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Độ trễ trung bình cao ở {{ $labels.service }}"
          description: "Kiểm tra traffic, dependency, overload và latency p95."
~~~

Đây là **ngưỡng minh họa**. Cần đối chiếu SLO, tần suất xử lý và thực tế latency của hệ thống trước khi dùng ở production.

Giải thích:

- <code>[10m]</code>: cửa sổ thống kê observations/duration.
- <code>0.3</code>: **0,3 giây/observation**, tức **300 ms**, không phải 0,3 request/giây.
- <code>> 50</code>: chỉ đánh giá khi sample size nghiệp vụ trong cửa sổ đủ lớn theo ngưỡng đã chọn.
- <code>for: 5m</code>: điều kiện alert phải duy trì liên tục theo semantics alerting; **không thay** cửa sổ thống kê 10 phút.
- <code>clamp_min</code>: tránh chia cho denominator sát 0 khi vẫn có sample; **không khôi phục series vắng mặt**.

### Không có data phải được giám sát riêng

~~~promql
# Target có trong Prometheus nhưng lần scrape gần nhất thất bại.
up{job="api"} == 0

# Toàn bộ job api không có series up trong phép đánh giá hiện tại.
absent(up{job="api"})
~~~

<code>absent(up{job="api"})</code> **không phát hiện một replica biến mất khi vẫn còn replica khác**. Cần so với expected target inventory hoặc cơ chế service discovery nếu muốn giám sát mất một phần replicas.

Mean latency cao không phải lúc nào cũng phản ánh tail latency cao, và ngược lại. Có thể cần alert p95/histogram bucket SLO riêng bên cạnh mean.

## 22. Grafana: ba panel nên xuất hiện cùng nhau

Đối với dashboard latency của service, nên đặt **ít nhất ba góc nhìn liên quan** thay vì chỉ một con số mean.

### Panel A — Observations/giây

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

Unit: <code>req/s</code> hoặc <code>ops/s</code> tùy nghĩa của observation.

### Panel B — Mean latency (giây hoặc ms)

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[$__rate_interval])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

Unit: **seconds** (Grafana có thể trình bày thành milliseconds).

### Panel C — Số observations trong khoảng hiển thị

~~~promql
sum by (service, environment) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[$__range])
)
~~~

Khi muốn **một con số cho toàn dashboard time picker**, đặt panel Stat ở chế độ đánh giá **instant tại thời điểm kết thúc**, sau khi Grafana nội suy <code>$__range</code>. Không cộng mọi điểm từ query range của <code>increase(...[5m])</code> vì các cửa sổ trượt chồng lấp.

**<code>$__rate_interval</code> và <code>$__range</code> là biến Grafana**, không phải cú pháp PromQL hợp lệ nếu dán nguyên xi vào Prometheus expression browser. Khi thử ở Prometheus UI, thay chúng bằng literal như <code>5m</code> hoặc <code>1h</code>.

Có thể thêm panel D p95/p99 nếu histogram buckets hỗ trợ, cùng số request theo status để giải thích mean bị thay đổi do tỷ lệ lỗi.

## 23. Lab A — Kiểm tra metric thực và đặt tên đúng

### Tiền điều kiện

- Có Prometheus tại <code>http://localhost:9090</code> (hoặc thay URL theo hệ thống).
- Có một ứng dụng/exporter xuất classic histogram, summary hoặc native histogram cho latency.
- Có quyền **đọc** endpoint và query API; không cần sửa production để thử.
- Biết <code>job</code>, <code>service</code>, <code>environment</code> thực tế. Tên <code>http_request_duration_seconds</code> trong bài chỉ là minh họa.

### Bước 1 — Xác nhận Prometheus và target

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Trên Prometheus UI, xem **Status → Targets** và xác định target có <code>up=1</code>. Target UP chứng tỏ lần scrape gần nhất thành công, **không đảm bảo** histogram mong muốn đã được instrument hoặc có traffic.

### Bước 2 — Xác minh classic histogram/summary

Nếu endpoint exporter phục vụ text exposition, có thể xem trực tiếp từ môi trường kết nối được:

~~~bash
# Đổi địa chỉ/metrics path cho đúng exporter của bạn.
curl -fsS http://app.internal:8080/actuator/prometheus |
  grep 'http_request_duration_seconds'
~~~

Tìm <code>_count</code>, <code>_sum</code>, <code>_bucket</code> nếu dùng classic histogram. Với Spring Boot/Micrometer, tên có thể là <code>http_server_requests_seconds_count</code>/<code>_sum</code>, tùy version/instrumentation. **Không giả định tất cả framework dùng cùng tên.**

Nếu ứng dụng chỉ xuất native histogram, raw text và content negotiation có thể khác; dùng API/query hỗ trợ native histogram và đối chiếu docs phiên bản. Không kết luận “metric bị thiếu” chỉ vì grep một hậu tố classic không thấy.

### Bước 3 — Chạy query count/rate

~~~promql
# Đổi nhãn và tên metric theo environment thực.
rate(http_request_duration_seconds_count{job="api"}[5m])

increase(http_request_duration_seconds_count{job="api"}[5m])

sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Đọc đơn vị:

- Query 1: observations/giây của mỗi series.
- Query 2: observations tăng ước lượng trong 5 phút của mỗi series.
- Query 3: observations/giây đã cộng trên các instance theo service.

### Bước 4 — Tính mean

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Đối chiếu với dữ liệu mẫu hoặc các request thử nghiệm được tạo trong staging. Nếu một result có giá trị 0, NaN hay rỗng, kiểm tra traffic, query time, các series <code>_sum</code>/<code>_count</code>, và target scrape.

### Bước 5 — Xem kết quả bằng HTTP API

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_count{job="api"}[5m]))'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_sum{job="api"}[5m])) / sum by (service) (rate(http_request_duration_seconds_count{job="api"}[5m]))'
~~~

Trong JSON, <code>data.result[].metric</code> cho nhãn output, <code>data.result[].value</code> cho timestamp và số đo. API query ở đây là **instant query**; nó vẫn nhìn lại 5 phút thông qua range selectors bên trong PromQL.

## 24. Lab B — Thử số học và so ba cách tính

**Bộ dữ liệu kiểm soát:** trong 5 phút, pod-a có 100 observations/10 giây duration, pod-b có 10 observations/5 giây duration. Giả sử chúng phản ánh đúng mức tăng sau khi xử lý Counter reset và ngoại suy.

Hãy tự tính:

~~~text
rate_count_pod_a = 100 / 300 = 0,33333 req/s
rate_sum_pod_a   = 10  / 300 = 0,03333 duration-s/s
mean_pod_a       = 0,03333 / 0,33333 = 0,10s

rate_count_pod_b = 10 / 300 = 0,03333 req/s
rate_sum_pod_b   = 5  / 300 = 0,01667 duration-s/s
mean_pod_b       = 0,01667 / 0,03333 = 0,50s

rate_count_total = 110 / 300 ≈ 0,36667 req/s
rate_sum_total   = 15  / 300 = 0,05000 duration-s/s
mean_total       = 0,05000 / 0,36667 ≈ 0,13636s
~~~

**Ba kết quả cần phân biệt:**

| Query/biểu thức | Kết quả | Diễn giải |
|---|---:|---|
| <code>sum(rate(_count[5m]))</code> | ≈0,36667 | Observations/giây của toàn service |
| <code>sum(increase(_count[5m]))</code> | ≈110 | Observations tăng trong 5 phút |
| <code>sum(rate(_sum[5m])) / sum(rate(_count[5m]))</code> | ≈0,13636s | Mean latency của tất cả observations |

Đổi khối lượng pod-b thành 100 requests với mean 500 ms, giữ pod-a là 100 requests với mean 100 ms. Khi đó mean service bằng <code>(10+50)/200 = 0,30s</code>. **Lý do** giá trị đổi là **trọng số observation count**, không phải pod-b đột nhiên “nặng hơn” trong nhãn.

## 25. Lab C — Cửa sổ trượt, sample ít và Counter reset

### Bước 1 — So hai cửa sổ trên cùng một dashboard

~~~promql
# Nhạy hơn với thay đổi ngắn hạn.
sum by (service) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))

# Mượt hơn, bao quát 30 phút quan sát.
sum by (service) (rate(http_request_duration_seconds_sum[30m]))
/
sum by (service) (rate(http_request_duration_seconds_count[30m]))
~~~

Giữ nguyên job/service/environment và chọn cùng evaluation timestamp khi so hai câu trả lời. Không đổi đồng thời nhãn, histogram type và window rồi kết luận khác biệt do mỗi window.

### Bước 2 — Xem những lần reset được nhận diện

~~~promql
resets(http_request_duration_seconds_count{job="api"}[1h])
~~~

Nếu kết quả có reset, kiểm tra pod restart, deployment và output raw. Reset của <code>_sum</code> cũng thường xảy ra khi process restart. Không suy ra chính xác toàn bộ số requests trong khoảng mất mạng dài chỉ từ hai snapshot trước/sau.

### Bước 3 — Điều tra sample size

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count[5m])
)

count_over_time(http_request_duration_seconds_count[5m])
~~~

So số observations tăng với số samples gốc. Một time series được scrape 20 lần trong 5 phút có thể chỉ record 0 hoặc 1 request mới; mean khi đó không ổn định.

### Bước 4 — Vẽ mean 5 phút trượt trên 30 phút

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_sum[5m])) / sum by (service) (rate(http_request_duration_seconds_count[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Chọn một khoảng thực sự có dữ liệu trong TSDB của bạn; timestamps minh họa không đảm bảo server đã hoạt động trong dải ấy. Nếu đủ dữ liệu, expression được đánh giá tại **31 mốc** và mỗi mốc dùng cửa sổ 5 phút trượt. Nhớ rằng một mean trượt không phải dữ liệu từng request.

## 26. Runbook xử lý số count/mean bất thường

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
|---|---|---|
| <code>_count</code> có, <code>_sum</code> không có | Exporter/instrumentation khác contract hoặc tên metric đổi | Kiểm tra raw <code>/metrics</code> và type, không đoán |
| <code>rate(_count[5m])</code> rỗng | Metric mới có ít hơn hai mẫu, sai nhãn, stale | Kiểm tra raw selector, scrape interval, Targets |
| <code>increase(_count[5m])</code> ra số thập phân | Counter extrapolation | Bình thường; không dùng làm số giao dịch đối soát |
| Mean cao bất thường sau deploy | Route mix/outcome mix đổi, latency tăng, reset, pod churn | So theo route/status/instance, kiểm tra count và sum |
| Mean thấp bất thường nhưng p99 cao | Nhiều request nhanh che ít request rất chậm | Xem histogram quantile và slow requests |
| Mean rỗng khi không có traffic | Mẫu số 0 hoặc absent | Hiển thị “No observations”, không chuyển thành 0 ms |
| Mean toàn service bằng avg mean của pods | Aggregation sai trọng số khi lưu lượng các pod khác nhau | Tổng <code>rate(_sum)</code> và <code>rate(_count)</code> riêng rồi chia |
| Mean thay đổi theo HTTP status | Tử/mẫu lọc outcome khác nhau | Dùng cùng selector/labels ở cả hai vế |
| Mean của staging và prod bị trộn | <code>by(service)</code> loại environment hoặc selector không lọc | Giữ <code>environment</code> hoặc lọc rõ |
| Đếm observations bằng <code>count_over_time(_count)</code> | Đang đếm scrape samples, không phải requests | Dùng <code>increase(_count[5m])</code> |
| Metric native không có <code>_count</code> | Data được lưu dưới dạng native histogram | Dùng <code>histogram_count(rate(native[5m]))</code> |
| Query native trả rỗng khi rollout | Trộn float/native samples hoặc schema/feature chưa tương thích | Đọc warnings, kiểm tra exporter/Prometheus version |
| Grafana nhầm mean seconds với milliseconds | Unit presentation sai | Xác nhận metric <code>_seconds_sum</code>, dùng unit seconds |
| Alert mất series khi job chết | Series stale/vắng mặt, không phải latency nhỏ | Giám sát <code>up</code>, discovery/inventory |
| TSDB truy vấn chậm | Nhiều labels/buckets/step dày | Hạn chế selector, giảm cardinality, recording rules |

### Trình tự điều tra 10 bước

1. Xác nhận metric nguồn là classic histogram, summary hay native histogram; không trộn biểu thức của hai kiểu.
2. Kiểm tra target <code>up</code>, scrape URL, Last Error, thời điểm và retention.
3. Xem raw <code>_count</code> và <code>_sum</code> của cùng bộ nhãn.
4. Xác nhận đơn vị duration và sự kiện nào làm count tăng.
5. Dùng <code>rate(_count[5m])</code> trước để biết có đủ observations/traffic không.
6. Dùng <code>rate(_sum[5m])</code> để xem tổng duration-rate và sai lệch khi pod restart.
7. Tính mean per-instance, rồi tính mean toàn service **từ tổng rate-sum / tổng rate-count** để kiểm tra trọng số.
8. Kiểm tra label route, method, status, environment, region có được lọc/aggregate nhất quán.
9. So mean với p95/p99 và traffic mix; phát hiện outliers, timeouts, background tasks chưa hoàn tất.
10. Rà recording/alerting rules, Grafana units, query window, cardinality và kế hoạch rollback nếu vừa đổi metric schema.

## 27. Chi phí TSDB và thiết kế nhãn

Histogram có thể tạo nhiều time series, đặc biệt classic histogram với nhiều bucket boundaries và dimensions:

~~~text
service × instance × method × route × status × bucket
~~~

Giả sử có 20 pods, 8 routes, 4 status groups và 12 bucket boundaries: riêng buckets đã có thể tạo khoảng:

~~~text
20 × 8 × 4 × 12 = 7.680 time series
~~~

Chưa kể <code>_count</code>, <code>_sum</code>, các nhãn method/provider/region, hoặc churn khi replica đổi. Đây là **ước lượng minh họa**; số series thật phụ thuộc label combinations thực sự xuất hiện và exporter config.

Hướng kiểm soát:

- Dùng nhãn route **template ổn định** (<code>/orders/{id}</code>) thay vì path thật chứa ID.
- Không gắn <code>user_id</code>, <code>order_id</code>, <code>request_id</code>, exception message hoặc thông tin nhạy cảm vào metrics.
- Chỉ phân tách theo status/outcome/region khi giúp người trực ra quyết định.
- Chọn histogram buckets theo SLO/tail latency; bucket quá dày có chi phí, quá thưa cho ước lượng phân vị kém.
- Với mean/count, ưu tiên recording rules tổng hợp ở tầng service khi query lặp lại và dữ liệu raw đủ chi tiết được giữ cho drill-down.
- Hiểu rằng <code>sum by(service)</code> **không xóa raw series trong TSDB**; nó chỉ gộp kết quả query. Cần giải quyết cardinality ở instrumentation, scrape pipeline, retention hoặc remote storage.

### Query nào có thể nhẹ hơn?

Khi chỉ cần mean/count, Prometheus chỉ cần <code>_sum</code> và <code>_count</code> của classic histogram/summary; không phải đọc mọi <code>_bucket</code> để tính mean. Khi tính p95 classic, phải đọc bucket series và giữ nhãn <code>le</code>.

**Đừng tăng query timeout vô hạn** để che vấn đề cardinality; hãy đo query latency, series matched và sample usage, rồi thay query shape hoặc recording strategy nếu cần.

## 28. Câu hỏi tự đánh giá có đáp án

**1. <code>http_request_duration_seconds_count</code> bằng 10.000. Có nghĩa trong 5 phút vừa qua có 10.000 requests không?**

**Đáp án:** không. Đây thường là số observations **tích lũy từ khi counter khởi tạo/reset**. Dùng <code>increase(_count[5m])</code> để ước lượng số mới trong cửa sổ.

**2. <code>rate(_count[5m])</code> có đơn vị gì?** Observations/giây, không phải observations/5 phút.

**3. <code>increase(_count[5m])</code> có thể là 54,6 không?** Có. Prometheus xử lý reset và ngoại suy biên; kết quả time-series không bắt buộc nguyên.

**4. <code>_sum=15</code> giây, <code>_count=110</code> cho cùng tập observations. Mean là bao nhiêu?** <code>15/110≈0,13636</code> giây, khoảng 136,36 ms.

**5. Pod-a mean 100 ms/100 requests, pod-b mean 500 ms/10 requests. Lấy mean đơn giản hai pods được không?** Không nếu muốn mean của mọi requests. Mean chung ≈136,36 ms.

**6. Vì sao tính <code>rate(_sum)</code>/<code>rate(_count)</code> thay vì raw <code>_sum/_count</code>?** Để lấy mean **trong cửa sổ** và xử lý Counter reset, không phải mean tích lũy từ startup.

**7. Có thể lấy <code>histogram_quantile(0.95, _count)</code> không?** Không. Count/sum không chứa phân phối; cần histogram buckets/native histogram.

**8. <code>count_over_time(_count[5m])</code> có phải số request không?** Không; đó là số **mẫu metric** trong cửa sổ.

**9. Với native histogram Counter, cần dùng hàm nào để lấy số observations/giây?** <code>histogram_count(rate(native_histogram[5m]))</code>.

**10. Mean duration của native histogram gộp nhiều pod tính thế nào?** Tổng <code>histogram_sum(rate(...))</code> theo service chia tổng <code>histogram_count(rate(...))</code> theo cùng nhãn.

**11. Hai query mean cùng service nhưng tử số giữ region còn mẫu số không giữ region. Có chắc ghép đúng không?** Không. Phải thống nhất tập nhãn trước phép chia, hoặc cấu hình vector matching phù hợp và có kiểm chứng.

**12. Scrape 15 giây, mean trong cửa sổ 5 phút, Grafana step 1 phút: mỗi điểm nhìn lại bao nhiêu phút?** Mỗi điểm dùng 5 phút raw samples. Step chỉ là khoảng cách giữa những lần đánh giá.

**13. <code>_bucket{le="+Inf"}</code> có thể cộng với mọi bucket khác để lấy count không?** Không. Classic buckets tích lũy; <code>+Inf</code> đã chứa mọi observations, thường bằng <code>_count</code>.

**14. Vì sao một request đang treo lâu có thể chưa làm mean Timer tăng?** Timer thường record khi thao tác kết thúc; in-flight requests chưa thành observation trong count/sum.

**15. Nếu không có observations, mean có phải 0 ms không?** Không. Mean không xác định khi mẫu số 0; phân biệt zero traffic, insufficient samples và absent metrics.

**16. Muốn tính mean đúng có cần bật histogram bucket không?** Không với classic histogram hoặc summary: chỉ cần <code>_sum</code> và <code>_count</code>. Bucket cần cho phân phối/percentile.

**17. Khi một pod restart, nên cộng raw <code>_count</code> trước rồi rate không?** Không. Tính rate của từng Counter series trước, rồi cộng theo service để xử lý reset.

**18. Có thể lấy p95 của một giờ bằng cách lấy avg các p95 5 phút không?** Không. Phải tính quantile trên phân phối của cửa sổ một giờ (histogram buckets/native histogram) nếu cần p95 request của toàn cửa sổ.

## 29. Checklist triển khai và tài liệu tham khảo

| Tiêu chí | Câu hỏi nghiệm thu |
|---|---|
| Instrumentation | Đã đo duration của đúng event/route/business boundary? |
| Metric type | Classic histogram, summary hay native histogram được xác định rõ? |
| Count | <code>_count</code> có đúng là số observations hoàn tất? |
| Sum | <code>_sum</code> có đúng đơn vị giây và chỉ gồm durations không âm? |
| Window | <code>[5m]</code> có đủ scrapes/observations; phù hợp SLO? |
| Counter reset | <code>rate/increase</code> trước aggregation? |
| Weighted mean | Tổng duration-rate chia tổng observation-rate, không mean đơn giản theo pod? |
| Nhãn | Tử và mẫu lọc/grouping cùng nhãn service/environment/region/outcome? |
| Denominator | Có xử lý zero traffic, empty vector và observations tối thiểu? |
| Percentile | Không suy p95 chỉ từ sum/count; có histogram distribution khi cần? |
| Grafana | Units đúng; <code>$__rate_interval</code> và <code>$__range</code> được dùng đúng panel? |
| Alerts | Có ngưỡng nghiệp vụ, <code>for</code> và scrape health riêng? |
| Native migration | Schema/version tương thích; không đếm trùng classic và native? |
| TSDB | Series/bucket/label cardinality ở mức vận hành được? |
| QA | Query readback, rule tests và số học ví dụ đã được kiểm chứng ở staging? |

Tài liệu chính thức:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): <code>_count</code>/<code>_sum</code>, cách tính mean đúng trọng số, classic/native histogram và hạn chế của summary quantiles.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_count</code>, <code>histogram_sum</code>, <code>histogram_avg</code>, <code>histogram_quantile</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, cửa sổ, evaluation timestamp, lookback/staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range và định dạng dữ liệu API.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, nhãn cảnh báo, annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tạo series đã tính sẵn theo lịch đánh giá.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): semantics counter histogram, rate/increase và các hàm histogram.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): số lần và total time của Timer, semantics các observations.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): format metric Timer và đặt tên <code>_seconds_count</code>/<code>_seconds_sum</code>.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query modes, step, biến rate interval trên dashboard.

**Kết luận:** số observations của một cửa sổ được suy ra từ **mức tăng của count**, còn mean duration được tính từ **mức tăng của tổng duration chia mức tăng của count**. Với classic histogram/summary, dùng <code>increase(_count[window])</code> hoặc <code>rate(_count[window])</code> để đếm/tính lưu lượng, và <code>rate(_sum[window]) / rate(_count[window])</code> để tính mean. Với native histogram, dùng <code>histogram_count</code>/<code>histogram_sum</code> **sau <code>rate</code>**. Khi có nhiều replicas, hãy cộng hai thành phần **theo cùng tập nhãn trước khi chia**, bảo toàn trọng số theo số observations, đồng thời xem xét Counter resets, traffic thấp, missing samples và đơn vị. Nhờ vậy dashboard Grafana, recording/alerting rules và TSDB phản ánh độ trễ của **mọi request đã được quan sát**, thay vì một trung bình dễ gây nhầm lẫn của các pod.
