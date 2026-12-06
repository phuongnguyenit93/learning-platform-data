# Phân biệt tổng hợp theo chuỗi, theo thời gian và kết hợp cả hai

Trên một dashboard Prometheus/Grafana, bạn muốn trả lời ba câu hỏi tưởng như giống nhau: **“Hiện tại tổng số tác vụ đang chạy trên các pod là bao nhiêu?”**, **“Trong 15 phút vừa qua, từng pod có trung bình bao nhiêu tác vụ?”** và **“Trong 15 phút vừa qua, mức tổng tác vụ đang chạy của cả service đạt đỉnh bao nhiêu?”**. Nếu dùng cùng một hàm <code>sum</code> cho cả ba, kết quả sẽ có thể sai dù PromQL không báo lỗi.

PromQL có **hai trục tổng hợp độc lập**:

- **Theo chuỗi (across series / across labels)**: các *aggregation operators* như <code>sum by (...)</code>, <code>avg by (...)</code>, <code>max without (...)</code> gộp **nhiều phần tử của một instant vector tại cùng thời điểm đánh giá**.
- **Theo thời gian (over time / within each series)**: các hàm như <code>avg_over_time(metric[15m])</code>, <code>max_over_time(...)</code>, <code>sum_over_time(...)</code> gộp **nhiều mẫu lịch sử trong một range vector của từng series**.
- **Kết hợp cả hai**: lồng hai phép toán theo thứ tự phục vụ đúng câu hỏi. Với Counter thường dùng **<code>rate(counter[5m])</code> trước, <code>sum by (...)</code> sau**. Với Gauge, **tổng hợp theo không gian trước rồi theo thời gian** có thể đòi hỏi một **subquery**.

Trong chương **Phép tổng hợp** thuộc module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này kết nối kiểu dữ liệu PromQL, scrape, nhãn, TSDB, histogram, recording/alerting rules và Grafana. Mục tiêu là thiết kế phép tính **đúng ngữ nghĩa thống kê**, không chỉ tạo ra một đồ thị đẹp.

## 1. Kết quả học tập

Hoàn thành bài, bạn sẽ có thể:

1. Xác định một biểu thức đang gộp **các series** hay **các thời điểm**, dựa vào loại toán tử và kiểu đầu vào.
2. Tự tính <code>sum by(service)</code>, <code>avg_over_time(metric[3m])</code> và các biểu thức kết hợp từ một bảng dữ liệu mẫu.
3. Phân biệt **trung bình của từng instance**, **trung bình các tổng instance theo thời gian**, và **tổng số request quan sát trong một cửa sổ**.
4. Chọn đúng thứ tự với <code>rate</code>, <code>increase</code>, <code>sum</code>, <code>avg</code>, <code>max</code> và các toán tử histogram.
5. Hiểu vì sao <code>sum_over_time(counter[1h])</code> không phải “số sự kiện trong một giờ”, và <code>sum_over_time(gauge[1h])</code> không phải tích phân chính xác.
6. Viết subquery để tính đỉnh/trung bình của **tổng service đã được tính tại nhiều thời điểm**.
7. Kiểm tra tác động của missing scrapes, staleness, các nhãn bị gộp và hiệu năng khi số series lớn.
8. Áp dụng vào dashboard Grafana, recording rules, alerting rules và bài lab PromQL tự kiểm chứng.

## 2. Hình dung hai trục trên cùng một bảng samples

Giả sử có metric Gauge <code>checkout_fulfillment_active</code> — số việc fulfillment đang chạy — và hai pod của một service. Ba cột là ba thời điểm lấy mẫu, các hàng là các series theo nhãn <code>instance</code>.

| Series | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| <code>{service="checkout",instance="pod-a"}</code> | 2 | 4 | 6 |
| <code>{service="checkout",instance="pod-b"}</code> | 8 | 6 | 4 |
| **Tổng theo pod tại mỗi thời điểm** | **10** | **10** | **10** |

Hai hướng tính toán:

~~~mermaid
flowchart TB
    D["Bảng mẫu: nhiều pod × nhiều thời điểm"] --> X["Theo CHUỖI tại t<br/>sum by(service)(gauge)<br/>gộp pod-a + pod-b"]
    D --> Y["Theo THỜI GIAN tại t<br/>avg_over_time(gauge[3m])<br/>gộp các mẫu của từng pod"]
    X --> XR["Ví dụ: service có tổng 10 tại 12:02"]
    Y --> YR["Ví dụ: pod-a trung bình 4,<br/>pod-b trung bình 6"]
    X --> Z["Subquery: lấy lịch sử<br/>tổng service mỗi 1m"]
    Z --> ZR["avg_over_time / max_over_time<br/>trên lịch sử tổng service"]
    Y --> S["sum by(service)<br/>cộng các trung bình từng pod"]
~~~

**Tổng hợp theo chuỗi** đi theo *cột*: tại 12:02 lấy <code>6 + 4 = 10</code>. **Tổng hợp theo thời gian** đi theo *hàng*: pod-a trung bình <code>(2 + 4 + 6)/3 = 4</code>, pod-b trung bình <code>(8 + 6 + 4)/3 = 6</code>.

Vì các mẫu trong ví dụ đầy đủ, cách đều nhau và các pod cùng tồn tại ở mọi mốc, cộng hai trung bình theo pod cho kết quả <code>4 + 6 = 10</code>, bằng trung bình của các tổng theo thời gian <code>(10 + 10 + 10)/3 = 10</code>. **Sự bằng nhau này có điều kiện**, không phải lời hứa của PromQL cho mọi series.

## 3. Kiểu dữ liệu giải thích tại sao cú pháp khác nhau

PromQL có **instant vector**, **range vector**, scalar và string. Hai kiểu đầu là quan trọng nhất ở đây.

| Biểu thức | Đầu vào chính | Kiểu kết quả tại một evaluation timestamp | Gộp theo trục nào? |
|---|---|---|---|
| <code>checkout_fulfillment_active</code> | Instant selector | Instant vector | Chưa tổng hợp |
| <code>sum by(service)(checkout_fulfillment_active)</code> | Instant vector | Instant vector | Nhiều series tại **cùng t** |
| <code>checkout_fulfillment_active[3m]</code> | Range selector | Range vector | Chưa tổng hợp; chọn raw samples trong cửa sổ |
| <code>avg_over_time(checkout_fulfillment_active[3m])</code> | Range vector | Instant vector | Nhiều samples theo thời gian, **từng series** |
| <code>sum by(service)(avg_over_time(checkout_fulfillment_active[3m]))</code> | Kết quả <code>avg_over_time</code> là instant vector | Instant vector | Thời gian trước, chuỗi sau |
| <code>avg_over_time((sum by(service)(checkout_fulfillment_active))[3m:1m])</code> | Subquery tạo range vector từ các tổng | Instant vector | Chuỗi trước, thời gian sau |

Lỗi thường gặp:

~~~promql
# SAI: sum() của aggregation operator không nhận range vector.
sum(checkout_fulfillment_active[3m])

# ĐÚNG: sum_over_time() nhận range vector, xử lý theo từng series.
sum_over_time(checkout_fulfillment_active[3m])

# ĐÚNG: sum() nhận instant vector, xử lý giữa các series.
sum by (service) (checkout_fulfillment_active)
~~~

**Hai hàm cùng có chữ sum nhưng khác kiểu đầu vào và trục xử lý.** Không thể tự thay <code>sum</code> bằng <code>sum_over_time</code> mà giữ nguyên câu hỏi.

## 4. Tổng hợp theo chuỗi: <code>sum</code>, <code>avg</code>, <code>count</code> và nhãn

Ở một thời điểm <code>t</code>, bộ chọn:

~~~promql
checkout_fulfillment_active{service="checkout"}
~~~

cho instant vector gồm các pod có dữ liệu còn hợp lệ tại <code>t</code>. Ta có thể tổng hợp:

~~~promql
# Tổng công việc in-flight của toàn service tại t.
sum by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Giá trị bình quân theo pod đang được quan sát tại t.
avg by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Số series/pod đang hiện diện trong kết quả chọn tại t.
count by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Pod có in-flight cao nhất trong service tại t, bỏ nhãn instance.
max by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)
~~~

Ở dữ liệu mẫu tại 12:02, cho một service và môi trường:

| Phép tổng hợp | Công thức | Giá trị |
|---|---|---:|
| <code>sum</code> | 6 + 4 | 10 |
| <code>avg</code> | (6 + 4) / 2 | 5 |
| <code>count</code> | Có hai phần tử instant vector | 2 |
| <code>min</code> | min(6, 4) | 4 |
| <code>max</code> | max(6, 4) | 6 |

Chữ <code>by (service, environment)</code> quyết định **nhãn giữ lại và khóa tạo nhóm**. Nếu chỉ dùng <code>by(service)</code>, Prometheus có thể trộn <code>prod</code> với <code>staging</code> khi không lọc môi trường đúng. Nếu dùng <code>without(instance)</code>, mọi nhãn khác như <code>pod</code>, <code>region</code>, <code>method</code> còn lại có thể tiếp tục phân tách nhóm.

### Tập nhãn output quan trọng không kém giá trị

~~~promql
sum by (service) (
  checkout_fulfillment_active{environment="prod"}
)
~~~

Expression trên đã lọc production, nhưng **nhãn <code>environment</code> không còn trong output** vì <code>by</code> chỉ giữ <code>service</code>. Với alerting rules cần định tuyến theo environment/owner team, hãy giữ những nhãn ấy có chủ đích.

**Phân biệt <code>count</code> với <code>sum</code>:** trên <code>up</code>, <code>count by(job)(up)</code> đếm số series <code>up</code> hiện diện (kể cả giá trị 0), còn <code>sum by(job)(up)</code> cộng số lần scrape thành công ở **thời điểm đánh giá**. Không phép nào tự biết số replica **dự kiến phải có** nếu target đã biến mất khỏi discovery.

## 5. Tổng hợp theo thời gian: <code>_over_time</code> xử lý từng series

Các hàm thường dùng:

| Hàm | Ý nghĩa trên cửa sổ | Kết quả |
|---|---|---|
| <code>avg_over_time(v[15m])</code> | Trung bình **các mẫu** trong 15 phút | Một giá trị cho từng series đủ dữ liệu |
| <code>sum_over_time(v[15m])</code> | Tổng **giá trị các mẫu** trong 15 phút | Một giá trị cho từng series |
| <code>min_over_time(v[15m])</code> | Giá trị nhỏ nhất trong cửa sổ | Một giá trị cho từng series |
| <code>max_over_time(v[15m])</code> | Giá trị lớn nhất trong cửa sổ | Một giá trị cho từng series |
| <code>count_over_time(v[15m])</code> | Số **samples có trong cửa sổ**, không phải số sự kiện | Một giá trị cho từng series |
| <code>last_over_time(v[15m])</code> | Sample mới nhất trong cửa sổ | Một giá trị cho từng series |
| <code>present_over_time(v[15m])</code> | 1 nếu có ít nhất một sample | Một giá trị/series có dữ liệu |
| <code>quantile_over_time(0.95, v[15m])</code> | Phân vị 95% **giữa các mẫu của cùng series** | Một giá trị cho từng series (float samples) |

Với dữ liệu bảng ở mục 2, nếu cửa sổ tại 12:02 chứa cả ba mẫu:

~~~promql
avg_over_time(checkout_fulfillment_active{service="checkout"}[3m])
~~~

cho kết quả minh họa:

~~~text
{service="checkout",instance="pod-a"} 4
{service="checkout",instance="pod-b"} 6
~~~

**Hàm chưa cộng hai pod với nhau.** Nó lấy các mẫu riêng của mỗi series và trả lại instant vector có những bộ nhãn phân biệt các series đó (kể cả <code>instance</code>).

Ví dụ khác:

~~~promql
# Đỉnh số việc in-flight của MỖI pod trong 15 phút.
max_over_time(checkout_fulfillment_active{service="checkout"}[15m])

# Trung bình RSS của MỖI process theo samples trong 15 phút.
avg_over_time(process_resident_memory_bytes{job="api"}[15m])

# Số samples Gauge quan sát được từ MỖI process trong 15 phút.
count_over_time(process_resident_memory_bytes{job="api"}[15m])
~~~

<code>max_over_time</code> ở biểu thức đầu **không** cho biết thời điểm nào có **tổng số việc toàn service** cao nhất. Nó chỉ cho biết **đỉnh riêng từng pod**.

## 6. Trục thời gian được tạo bằng range vector selector

Tại evaluation timestamp <code>t</code>, cú pháp:

~~~promql
checkout_fulfillment_active{service="checkout"}[15m]
~~~

chọn các raw samples của từng series trong cửa sổ 15 phút kết thúc tại <code>t</code>. Với Prometheus 3.x hiện hành, biên trái của range selector là **mở**, biên phải **đóng**, nghĩa là <code>(t-15m, t]</code>.

Ba “đồng hồ” cần tách:

| Đồng hồ | Cấu hình | Ý nghĩa |
|---|---|---|
| Thu thập | <code>scrape_interval: 15s</code> | Dự định scrape endpoint mỗi 15 giây |
| Cửa sổ nội bộ | <code>[15m]</code> trong PromQL | Mỗi lần đánh giá dùng samples 15 phút gần nhất |
| Dựng đồ thị | API <code>query_range</code> với <code>step=1m</code> | Đánh giá **cả biểu thức** mỗi phút trong khoảng dashboard |

Một range query 24 giờ của <code>avg_over_time(metric[15m])</code> cho đường **trung bình trượt 15 phút trong 24 giờ**. Nó **không** phải một giá trị trung bình duy nhất của cả 24 giờ; và <code>step=1m</code> không làm cửa sổ <code>[15m]</code> tự thay đổi.

Chọn cửa sổ quá ngắn so với scrape interval/missing samples làm kết quả thiếu dữ liệu hoặc biến động; chọn cửa sổ quá dài có thể che spike. Đây là một quyết định theo mục tiêu SLO, tốc độ phản ứng và chi phí TSDB, không phải cách “điền cho đủ màn hình”.

## 7. <code>sum_over_time</code> không phải Counter increase và không phải tích phân

Đây là lỗi quan trọng nhất khi mới học tổng hợp theo thời gian.

### 7.1. Trên Counter

Giả sử Counter tích lũy được scrape ba lần:

~~~text
12:00  http_requests_total = 100
12:01  http_requests_total = 120
12:02  http_requests_total = 140
~~~

Nếu các mẫu ấy đều nằm trong cửa sổ:

~~~promql
sum_over_time(http_requests_total[3m])
~~~

trả tổng **giá trị Counter ở mỗi snapshot**: <code>100 + 120 + 140 = 360</code> (với đúng ba mẫu trong bảng). **360 không phải số request mới được xử lý trong ba phút.**

Muốn mức tăng Counter trong một cửa sổ:

~~~promql
# Mức tăng ước lượng, xử lý reset và ngoại suy.
increase(http_requests_total[3m])

# Tốc độ tăng trung bình trên giây.
rate(http_requests_total[3m])
~~~

<code>increase()</code> tính mức tăng của Counter, điều chỉnh reset và ngoại suy biên; **không nhất thiết bằng <code>140-100</code>** trong dữ liệu scrape thực tế. <code>rate()</code> tạo tốc độ/giây; <code>increase()</code> tương đương về ý nghĩa với <code>rate()</code> nhân số giây cửa sổ. Trong recording rules nên ưu tiên lưu <code>rate</code> theo giây.

### 7.2. Trên Gauge

Với Gauge <code>queue_depth</code> có các mẫu <code>2, 4, 6</code>:

~~~promql
sum_over_time(queue_depth[3m])
~~~

trả <code>12</code> (nếu đúng ba mẫu). Nó là **tổng ba số lần quan sát độ dài hàng đợi**, không phải “12 jobs đã đi qua hàng đợi” và không phải tích phân đơn vị <code>job·giây</code>.

Khi scrape mỗi 15 giây thay vì mỗi 60 giây, <code>sum_over_time</code> trên cùng mức Gauge ổn định có thể lớn lên chỉ vì có **nhiều mẫu hơn**. Nếu câu hỏi là “độ dài hàng đợi trung bình trong cửa sổ”, dùng:

~~~promql
avg_over_time(queue_depth[3m])
~~~

Nếu câu hỏi là “số job đã xử lý”, dùng Counter về job đã xử lý (và <code>increase</code>), **không** dùng <code>sum_over_time</code> của queue depth.

### 7.3. Trọng số theo mẫu, không theo khoảng thời gian giữa các mẫu

Các hàm <code>_over_time</code> truyền thống cho **mỗi mẫu trọng số như nhau**, dù khoảng cách giữa hai mẫu không đều. Ví dụ tại 12:00, 12:01, 12:09 có Gauge lần lượt 2, 4, 100:

~~~text
avg_over_time dựa trên 3 mẫu = (2 + 4 + 100) / 3 ≈ 35,33
~~~

Đây là **trung bình mẫu**, không chắc là trung bình theo thời lượng thực nếu mẫu 100 chỉ xuất hiện gần cuối cửa sổ. Việc missed scrape/jitter có thể làm lệch diễn giải. Muốn một tích phân hoặc trung bình theo trọng số thời gian thật sự, phải chọn cơ chế và giả định thống kê phù hợp; **không** tự coi <code>sum_over_time</code> là tích phân.

## 8. Cách kết hợp A: tổng hợp **theo thời gian trước**, rồi theo chuỗi

Câu hỏi: **“Trong 15 phút vừa qua, trung bình trên từng pod có bao nhiêu tác vụ đang chạy, rồi tổng các trung bình ấy theo service?”**

~~~promql
sum by (service, environment) (
  avg_over_time(checkout_fulfillment_active{
    environment="prod"
  }[15m])
)
~~~

Trình tự:

1. Range selector lấy các samples của **từng pod** trong 15 phút.
2. <code>avg_over_time</code> tạo **một trung bình cho mỗi pod**.
3. <code>sum by(service,environment)</code> cộng các trung bình của các pod cùng nhóm.
4. Kết quả là **một instant vector** theo service và environment tại thời điểm đánh giá.

Ở bảng mẫu có đủ ba timestamps:

~~~text
Pod-a: avg(2, 4, 6) = 4
Pod-b: avg(8, 6, 4) = 6
sum by(service)        = 10
~~~

Đây là câu hỏi hợp lệ khi ý định thật sự là **tổng trung bình của các pod**. Nhưng nếu các pod ra/vào service không đồng thời, có số samples khác nhau hoặc bị staleness, ý nghĩa của phép cộng trung bình theo từng pod có thể không bằng **giá trị trung bình tổng service ở từng thời điểm**.

### Một ví dụ về đơn vị và dữ liệu có thể cộng

~~~promql
# Tổng trung bình RSS (bytes) của các process tại mỗi pod
# trong 15 phút, theo service.
sum by (service) (
  avg_over_time(process_resident_memory_bytes{
    environment="prod"
  }[15m])
)
~~~

Đây là **tổng các trung bình RSS per-process**, không phải snapshot RSS tại hiện tại, và không nhất thiết biểu diễn RAM vật lý duy nhất nếu các process dùng chung trang nhớ hoặc tồn tại replica churn.

Không áp dụng cùng công thức máy móc cho **tỷ lệ** (ví dụ error ratio hoặc CPU utilization percentage); tổng trung bình tỷ lệ của pods thường không phải tỷ lệ đúng của toàn service.

## 9. Cách kết hợp B: tổng hợp **theo chuỗi trước**, rồi theo thời gian

Câu hỏi khác: **“Trong 15 phút vừa qua, tổng số tác vụ của toàn service, tính ở mỗi phút, trung bình là bao nhiêu?”**

Ở một evaluation timestamp, biểu thức:

~~~promql
sum by (service, environment) (
  checkout_fulfillment_active{environment="prod"}
)
~~~

trả một instant vector: mỗi phần tử là **tổng service ở đúng thời điểm đó**. Nhưng <code>avg_over_time</code> cần **range vector**, nên không thể viết:

~~~promql
# SAI: [15m] là range selector, không thể gắn trực tiếp vào sum(...).
avg_over_time(
  sum by (service) (checkout_fulfillment_active)[15m]
)
~~~

Hãy dùng **subquery**:

~~~promql
avg_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    )
  )[15m:1m]
)
~~~

Ý nghĩa:

1. Bên trong, tại những thời điểm con cách nhau **1 phút**, tính tổng các series thuộc service.
2. Subquery <code>[15m:1m]</code> tập hợp các kết quả **tổng service** thành một range vector.
3. <code>avg_over_time</code> lấy trung bình các kết quả tổng này trong 15 phút.
4. Output là instant vector, một giá trị cho mỗi nhãn <code>{service,environment}</code> (nếu có dữ liệu).

Ở bảng mẫu đầy đủ, tổng mỗi phút là 10, 10, 10 nên trung bình bằng 10. Tuy nhiên cách B trả lời **trung bình tổng service theo các mốc đánh giá của subquery**, không phải “cộng trung bình riêng từng pod”.

### Tính đỉnh của tổng toàn service

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    )
  )[30m:1m]
)
~~~

Đây là cách thích hợp hơn khi bạn muốn **đỉnh của tổng in-flight service** trên các mốc quan sát trong nửa giờ. Nó là đỉnh trong **tập những evaluation timestamps của subquery**, không phải bảo đảm bắt mọi đỉnh chỉ kéo dài vài giây giữa hai lần scrape.

## 10. Cùng một metric nhưng **thứ tự phép toán không luôn hoán đổi được**

So hai biểu thức sau:

~~~promql
# A. Lấy đỉnh MỖI pod trong 30 phút, rồi cộng các đỉnh.
sum by (service) (
  max_over_time(checkout_fulfillment_active[30m])
)
~~~

~~~promql
# B. Tại mỗi phút cộng các pod, rồi lấy đỉnh tổng theo thời gian.
max_over_time(
  (
    sum by (service) (checkout_fulfillment_active)
  )[30m:1m]
)
~~~

Ở bảng 3 mốc ban đầu:

| Thành phần | Dãy giá trị | Kết quả |
|---|---|---:|
| Pod-a | 2, 4, 6 | max = 6 |
| Pod-b | 8, 6, 4 | max = 8 |
| **A: tổng các đỉnh pod** | 6 + 8 | **14** |
| Tổng service tại từng mốc | 10, 10, 10 | max = 10 |
| **B: đỉnh của tổng service** | max(10, 10, 10) | **10** |

**14 và 10 đều hợp lệ về số học**, nhưng câu hỏi hoàn toàn khác nhau:

- **A = 14:** tổng đỉnh riêng của từng pod, dù các đỉnh ấy xảy ra vào **hai thời điểm khác nhau**.
- **B = 10:** đỉnh của **tổng workload đang thực thi đồng thời** ở các mốc được lấy mẫu.

Nếu mục tiêu là tính capacity cần thiết trong **một thời điểm đồng thời**, cách B gần với mục tiêu hơn. A có thể là **giới hạn trên bảo thủ** trong bộ dữ liệu không âm có cùng các mốc và nhóm, nhưng không phải đỉnh thực tế của service.

### Còn với <code>avg</code>?

Tổng và trung bình mẫu có thể hoán đổi trong một số tình huống dữ liệu **đầy đủ, đồng bộ, cùng trọng số và cùng số mẫu**. Khi pod xuất hiện/biến mất, nhãn đổi, scrape có khoảng trống hoặc các cửa sổ nội/ngoại dùng độ phân giải khác nhau, hai biểu thức có thể khác. Hãy mô tả rõ câu hỏi trước, thay vì dựa vào phép biến đổi đại số không xét sự hiện diện của series.

## 11. Thiếu mẫu và staleness làm kết hợp hai trục khó hơn

Giả sử tại ba mốc có:

| Thời điểm | Pod-a | Pod-b | Tổng những pod hiện diện |
|---|---:|---:|---:|
| 12:00 | 2 | 8 | 10 |
| 12:01 | 4 | *(không hiện diện)* | 4 |
| 12:02 | 6 | 4 | 10 |

Đây là bảng **khái niệm về những phần tử có mặt tại mỗi evaluation timestamp**, giả định Pod-b đã được đánh dấu stale/vắng mặt lúc 12:01; **không chỉ là bỏ lỡ một HTTP scrape**. Nếu chỉ thiếu một scrape, instant selector có thể vẫn dùng mẫu gần nhất theo lookback và tạo kết quả khác.

Theo cách diễn giải bảng:

~~~text
Tổng service tại từng mốc: 10, 4, 10
Trung bình các tổng: (10 + 4 + 10) / 3 = 8

Trung bình Pod-a qua ba mẫu: (2+4+6)/3 = 4
Trung bình Pod-b qua hai mẫu: (8+4)/2 = 6
Tổng các trung bình riêng: 4 + 6 = 10
~~~

Điểm rút ra: **khác biệt 8 và 10 đến từ tập quan sát**, không phải Prometheus tính sai. Các hàm <code>_over_time</code> tính theo mẫu còn được chọn của mỗi series; subquery tính theo **tập series hiện diện tại mỗi evaluation timestamp**.

Trong triển khai thực tế phải kiểm tra:

- Pod B **bị drop khỏi discovery**, hay target vẫn có <code>up=0</code>?
- Instant selector có được phép lấy mẫu cũ từ lookback không?
- Một pod restart có giữ cùng <code>instance</code> label hay tạo series mới?
- Subquery dùng resolution 1 phút có cùng mốc với scrape samples không?
- Dùng cùng nhãn <code>service</code>, <code>environment</code>, <code>region</code> trên tất cả pods chưa?

Đừng điền **0** cho mọi series vắng mặt một cách mặc định: 0 workload thực sự và không có dữ liệu là hai trạng thái khác nhau. Nếu không có series, một số phép tổng hợp có thể trả **empty vector**, không trả một sample giá trị 0.

## 12. Câu hỏi về Counter: một trường hợp cần xử lý theo thời gian **trước**

Giả sử các pods xuất Counter:

~~~text
http_requests_total{service="checkout",instance="pod-a"}
http_requests_total{service="checkout",instance="pod-b"}
~~~

Câu hỏi: “Toàn service đang xử lý khoảng bao nhiêu request mỗi giây, trung bình cửa sổ 5 phút?”

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout",environment="prod"
  }[5m])
)
~~~

**Trình tự đúng:**

1. <code>[5m]</code> lấy các raw samples **riêng từng Counter series**.
2. <code>rate(...)</code> tính tốc độ/giây, nhận diện Counter reset cho **từng instance**.
3. <code>sum by</code> cộng các tốc độ của những instances cùng service/environment.

Cách không nên dùng:

~~~promql
# SAI CÚ PHÁP range selector:
rate(sum by(service) (http_requests_total)[5m])

# Cú pháp subquery có thể biểu đạt "rate của tổng Counter",
# nhưng SAI NGỮ NGHĨA khi reset của một pod bị che bởi pod khác:
rate(
  (sum by (service) (http_requests_total))[5m:1m]
)
~~~

Pod-a có thể đang tăng Counter trong khi Pod-b restart và giảm về 0; khi cộng Counter trước, mất thông tin reset **riêng từng pod**. Prometheus không thể khôi phục reset từng series từ tổng đã gộp. **Với Counter, <code>rate/increase</code> luôn phải đi trước aggregation theo series.**

### Số request tăng trong cửa sổ thay vì tốc độ

~~~promql
# Ước lượng mức tăng trong 5 phút, theo toàn service.
sum by (service, environment) (
  increase(http_requests_total{environment="prod"}[5m])
)
~~~

<code>increase(v[5m])</code> tương đương về ngữ nghĩa với <code>rate(v[5m]) × 300</code> cho cùng series/window, có ngoại suy ở biên và reset compensation. Đơn vị là **requests/5 phút**, không phải requests/giây. Với reporting giao dịch cần đối soát tuyệt đối, metrics vẫn chỉ là ước lượng của scrape data; hãy dùng ledger/event store có semantics thích hợp.

## 13. Một bước **thời gian trước**, một bước **chuỗi sau**, rồi thêm thời gian nữa

Kết hợp nhiều tầng khi câu hỏi là “Đỉnh throughput 5 phút trung bình của service trong 1 giờ vừa qua?”

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      rate(http_requests_total{
        service="checkout",
        environment="prod"
      }[5m])
    )
  )[1h:1m]
)
~~~

Ba tầng rõ ràng:

1. **Thời gian / Counter:** <code>rate(counter[5m])</code> tính rate của **từng series**, chống reset.
2. **Theo chuỗi:** <code>sum by(service,environment)</code> gộp rates thành throughput của service **tại từng thời điểm đánh giá của subquery**.
3. **Theo thời gian:** subquery <code>[1h:1m]</code> lấy các service throughput samples mỗi phút; <code>max_over_time</code> tìm giá trị cao nhất.

Kết quả có đơn vị **requests/giây**, là đỉnh của **đường rate đã làm mượt 5 phút** quan sát trong một giờ, không phải số request lớn nhất trong một phút hoặc một giây thô.

### Đừng dùng nhầm <code>sum_over_time</code> của rate để tính tổng request

~~~promql
# Hợp lệ cú pháp nhưng là tổng các MẪU rates ở những mốc subquery,
# không trực tiếp là tổng requests:
sum_over_time(
  (sum by (service) (rate(http_requests_total[5m])))[1h:1m]
)
~~~

Các rates có đơn vị requests/giây; cộng chúng mà không nhân thời lượng các khoảng giữa mốc đánh giá **không** cho requests. Mất mẫu và cửa sổ trượt chồng lấp còn gây khác biệt. Nếu mục tiêu là mức tăng Counter trong một giờ, dùng:

~~~promql
sum by (service) (
  increase(http_requests_total[1h])
)
~~~

Điều này đọc raw Counter của từng series trong cửa sổ một giờ và xử lý resets trước khi cộng. Với Counter bị mất hẳn trong một phần dài của cửa sổ hoặc series bị churn, vẫn cần hiểu các giới hạn của time-series extrapolation.

## 14. Không lấy trung bình của trung bình khi số observations khác nhau

Giả sử có hai pods phục vụ request:

| Pod | Số requests trong cửa sổ | Tổng thời gian xử lý | Mean duration |
|---|---:|---:|---:|
| pod-a | 100 | 10 giây | 0,10 giây |
| pod-b | 10 | 5 giây | 0,50 giây |

Nếu làm:

~~~text
(0,10 + 0,50) / 2 = 0,30 giây
~~~

thì mỗi pod được trọng số như nhau. Nhưng câu hỏi “mean latency của **toàn bộ requests**” cần lấy trọng số theo **số requests**:

~~~text
(10 + 5) / (100 + 10) = 15 / 110 ≈ 0,13636 giây
~~~

PromQL đúng với classic histogram/summary có <code>_sum</code> và <code>_count</code> tích lũy cho duration không âm:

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

Không dùng:

~~~promql
# Tránh: trung bình mean của pods (mỗi pod trọng số bằng nhau).
avg by (service) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Hai cách chỉ trùng khi mỗi pod có cùng số observations (hoặc trường hợp đặc biệt khác). Với tỷ lệ lỗi cũng vậy: **aggregate tử số và mẫu số cùng tập nhãn trước khi chia**, không lấy <code>avg</code> của từng tỷ lệ pod rồi coi là tỷ lệ traffic của toàn service.

## 15. Histogram: đồng thời gộp **thời gian của observations** và **nhiều instance**

Classic histogram về HTTP duration xuất các series tích lũy:

~~~text
http_request_duration_seconds_bucket{le="0.1",instance="pod-a",...}
http_request_duration_seconds_bucket{le="0.5",instance="pod-a",...}
http_request_duration_seconds_bucket{le="+Inf",instance="pod-a",...}
http_request_duration_seconds_count{instance="pod-a",...}
http_request_duration_seconds_sum{instance="pod-a",...}
~~~

Để tính **p95 của các request quan sát trong cửa sổ 5 phút trên toàn service**:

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

Phân tích:

- <code>rate(bucket[5m])</code>: biến Counter buckets thành tốc độ observations/giây của từng bucket và từng instance; xử lý reset.
- <code>sum by(service,environment,le)</code>: cộng tốc độ các buckets có **cùng ranh giới <code>le</code>**, bỏ instance để gộp service.
- <code>histogram_quantile(0.95,...)</code>: ước lượng p95 từ phân phối buckets đã được cộng của service.

**Phải giữ <code>le</code> cho classic histogram.** Nếu dùng <code>sum by(service)</code> trên <code>_bucket</code> sẽ xóa chiều ranh giới buckets, làm không còn dữ liệu để tính quantile đúng.

### p95 một giờ khác “trung bình p95 năm phút”

Nếu cần p95 dựa trên **toàn bộ requests trong 1 giờ**, dùng cửa sổ Counter histogram một giờ (theo nhu cầu và retention):

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    increase(http_request_duration_seconds_bucket{
      environment="prod"
    }[1h])
  )
)
~~~

Khác với:

~~~promql
# Trung bình những điểm p95 5 phút theo thời gian,
# KHÔNG PHẢI p95 của mọi requests trong 1 giờ:
avg_over_time(
  (
    histogram_quantile(
      0.95,
      sum by (service, environment, le) (
        rate(http_request_duration_seconds_bucket{
          environment="prod"
        }[5m])
      )
    )
  )[1h:1m]
)
~~~

Phân vị **không cộng gộp** bằng cách lấy mean các p95, kể cả khi tất cả pod cùng service. Histogram bucket/count/sum là các thành phần có thể cộng trước khi tính phân vị; p95 đã tính rồi thường không thể phục hồi phân phối ban đầu.

### Native histogram

Nếu exporter xuất native histogram Counter <code>http_request_duration_seconds</code>:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Native histogram giữ thông tin buckets bên trong sample, **không cần nhãn <code>le</code>**. Không áp query native lên một metric chỉ có classic histogram samples. Khi trộn float và histogram samples hoặc gặp bucket schemas không tương thích, một số phần tử có thể bị bỏ kèm cảnh báo/annotation; xem kết quả và version thực tế.

## 16. <code>quantile</code> theo chuỗi khác <code>quantile_over_time</code>

Hai hàm có tên gần nhau nhưng hỏi hai phân phối khác nhau:

~~~promql
# Phân vị 95% GIỮA CÁC POD đang được quan sát tại một t.
quantile by (service) (
  0.95,
  checkout_fulfillment_active{environment="prod"}
)

# Phân vị 95% GIỮA CÁC MẪU THEO THỜI GIAN của TỪNG POD.
quantile_over_time(
  0.95,
  checkout_fulfillment_active{environment="prod"}[1h]
)
~~~

Cách thứ nhất trả một quantile của các **giá trị pod cùng thời điểm** trong service; cách thứ hai trả quantile của **các mẫu một pod qua một giờ**. Muốn quantile của **tổng toàn service qua một giờ** thì cần subquery:

~~~promql
quantile_over_time(
  0.95,
  (sum by (service) (checkout_fulfillment_active))[1h:1m]
)
~~~

Tất cả các phép trên tính phân vị **của Gauge samples/aggregates**, **không** phải p95 duration của các HTTP requests. Để tính p95 request latency phải dùng histogram hoặc dữ liệu phân phối latency phù hợp; đừng thay histogram bằng <code>quantile_over_time</code> của một Gauge “thời gian trung bình” rồi gọi đó là p95 request.

## 17. <code>count_over_time</code> đếm samples, không đếm targets hay events

Ví dụ một target self-scrape có <code>up</code> được ghi mỗi 15 giây:

~~~promql
# Số mẫu up đã quan sát trong 10 phút của TỪNG target.
count_over_time(up{job="prometheus"}[10m])

# Số targets có series up tại thời điểm hiện tại, theo job.
count by (job) (up)

# Số targets có up=1 tại thời điểm hiện tại, theo job.
sum by (job) (up)
~~~

Ba phép trả ba câu hỏi:

| Phép | Trục | Ý nghĩa |
|---|---|---|
| <code>count_over_time(up[10m])</code> | Thời gian | Có bao nhiêu **mẫu** của mỗi target trong cửa sổ |
| <code>count by(job)(up)</code> | Theo chuỗi | Có bao nhiêu **target series đang hiện diện** tại t |
| <code>sum by(job)(up)</code> | Theo chuỗi | Tổng các giá trị <code>up</code> tại t, thường là số targets được scrape thành công |

Nếu muốn ước lượng tỷ lệ **scrape thành công trong các samples** của từng target:

~~~promql
avg_over_time(up{job="prometheus"}[10m])
~~~

Đây là tỷ lệ trên **những samples up còn được quan sát**, không phải tỷ lệ uptime khách hàng, cũng không xác định target nào **đã biến mất khỏi discovery**. Nếu target bị loại khỏi discovery, <code>up</code> có thể không còn series để tính; những khoảng trống ấy không tự thành 0.

Đừng dùng <code>sum_over_time(up[10m])</code> như số scrape total được **lên lịch**: nó chỉ cộng các giá trị up **thực sự có samples** trong cửa sổ. Mốc lập lịch không có series không được tự đếm vào mẫu số.

## 18. Grafana: cùng dashboard range, hai cách tổng hợp rất khác

Ví dụ một Grafana dashboard “Last 24 hours” với service <code>checkout</code>.

### Panel A — Tổng việc đang chạy tại từng timestamp

~~~promql
sum by (service, environment) (
  checkout_fulfillment_active{
    service="checkout",
    environment="prod"
  }
)
~~~

Grafana dùng query range để **đánh giá expression này nhiều lần** trên 24 giờ. Mỗi điểm là **tổng các pod ở thời điểm đó**; không có hàm <code>_over_time</code> nào trong expression.

### Panel B — Trung bình trượt 15 phút cho mỗi pod rồi cộng

~~~promql
sum by (service, environment) (
  avg_over_time(checkout_fulfillment_active{
    service="checkout",
    environment="prod"
  }[15m])
)
~~~

Mỗi điểm của panel B là tổng các **trung bình từng pod qua cửa sổ 15 phút** trước timestamp đó. Nếu pods bắt đầu/kết thúc giữa cửa sổ, đây không nhất thiết là trung bình chính xác của tổng service.

### Panel C — Đỉnh tổng service trong 1 giờ gần nhất

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{
        service="checkout",
        environment="prod"
      }
    )
  )[1h:1m]
)
~~~

Mỗi điểm là đỉnh tổng service **trong 1 giờ trước chính timestamp đó**. Cửa sổ <code>[1h:1m]</code> chạy lại khi query_range chuyển sang bước mới.

**Đừng đồng nhất** time picker “Last 24 hours” với <code>[24h]</code> bên trong biểu thức. Khoảng dashboard quyết định *vẽ bao xa*, còn range selector/subquery quyết định *mỗi điểm nhìn lại bao lâu*.

### Biến Grafana

~~~promql
sum by (service, environment) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
~~~

<code>$__rate_interval</code> là **biến Grafana Prometheus datasource**, được thay bằng cửa sổ thực khi chạy trong Grafana; không phải cú pháp PromQL dùng nguyên xi ở expression browser. Tương tự, <code>$__range</code> là khoảng time picker, nên chỉ dùng làm cửa sổ khi muốn tính trên toàn khoảng đó ở một mốc thích hợp (chẳng hạn panel Stat/instant query).

## 19. Recording rules và thứ tự tính toán

Recording rule được Prometheus đánh giá theo lịch <code>evaluation_interval</code> hoặc <code>groups[].interval</code>, tại các **thời điểm riêng lẻ**. Có thể lưu trước kết quả phép kết hợp thời gian → chuỗi:

~~~yaml
groups:
  - name: service-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{
              environment="prod"
            }[5m])
          )
~~~

Rule tạo **series tốc độ đã cộng theo service/environment/region**. Sau đó ta có thể hỏi đỉnh của series record qua một giờ bằng:

~~~promql
max_over_time(
  service:http_requests:rate5m{environment="prod"}[1h]
)
~~~

Đây là aggregation theo thời gian trên **các giá trị tốc độ đã được record mỗi 30 giây**. Không dùng <code>rate(service:http_requests:rate5m[1h])</code>, vì recording series này thể hiện tốc độ dạng Gauge, **không phải Counter tích lũy**.

Lợi ích:

- Dashboard/alerts lặp lại phép rate+sum tốn kém có thể đọc series đã record.
- Tập nhãn được chuẩn hóa và độ phức tạp tính toán được chuyển sang lịch rule evaluation.

Giới hạn:

- Rule được tính **mỗi 30 giây**, nên không có thông tin về mọi biến động giữa hai lần evaluation.
- Những nhãn đã bỏ khi <code>sum by</code> (ví dụ <code>instance</code>) **không thể khôi phục** từ recording series.
- Rule tạo **thêm series trong TSDB**, không xóa raw metrics; chi phí ingest/storage tăng thêm.
- Nếu alert tính theo <code>owner_team</code>, phải giữ nhãn ấy trong rule hoặc có một cách bổ sung metadata được kiểm chứng.

## 20. Alerting rules: phát hiện “đỉnh” và “trung bình kéo dài” là hai ý khác

### Cảnh báo số việc đang chạy ở thời điểm hiện tại

~~~yaml
groups:
  - name: checkout-workload
    rules:
      - alert: CheckoutInFlightHighNow
        expr: |
          sum by (service, environment) (
            checkout_fulfillment_active{environment="prod"}
          ) > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Nhiều tác vụ in-flight ở {{ $labels.service }}"
~~~

Ở đây:

- <code>sum by</code>: tổng Gauge theo pod **tại mỗi lần rule evaluation**.
- <code>> 100</code>: ngưỡng **tác vụ đồng thời** (minh họa, không phải giá trị chuẩn).
- <code>for: 10m</code>: điều kiện phải duy trì đủ lâu theo semantics alerting; **không phải** cửa sổ trung bình 10 phút.

### Cảnh báo trung bình tổng in-flight cao trong 15 phút

~~~yaml
groups:
  - name: checkout-workload
    rules:
      - alert: CheckoutInFlightAverageHigh
        expr: |
          avg_over_time(
            (
              sum by (service, environment) (
                checkout_fulfillment_active{environment="prod"}
              )
            )[15m:1m]
          ) > 80
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Trung bình in-flight cao ở {{ $labels.service }}"
~~~

Rule thứ hai **khác** rule thứ nhất: nó xét **trung bình các tổng service được subquery đánh giá mỗi phút** trong 15 phút gần nhất, rồi yêu cầu điều kiện ấy duy trì thêm thời gian <code>for</code>. Nếu nhãn/service biến mất hoàn toàn, biểu thức có thể trả rỗng thay vì 0; cần kiểm tra missing series và scrape health ở lớp cảnh báo riêng.

### Tránh gắn alert sai nghĩa

Nếu dùng:

~~~promql
sum by (service) (
  max_over_time(checkout_fulfillment_active[15m])
) > 100
~~~

thì alert nói **tổng đỉnh riêng các pod** vượt 100, **không** nói tổng service **đã đạt 100 đồng thời**. Nó có thể firing dù chưa bao giờ có 100 việc cùng lúc. Chỉ sử dụng khi đây thực sự là đại lượng muốn theo dõi.

## 21. Những lỗi thường gặp khi đổi trục tính toán

| Triệu chứng hoặc cách viết | Vấn đề | Sửa theo câu hỏi |
|---|---|---|
| <code>sum(metric[5m])</code> | Aggregation operator nhận instant vector, không nhận range vector | <code>sum(metric)</code> theo chuỗi, hoặc <code>sum_over_time(metric[5m])</code> theo thời gian |
| <code>avg_over_time(sum by(service)(metric)[5m])</code> | Range selector không được gắn trực tiếp vào aggregation output | Dùng subquery <code>avg_over_time((sum by(service)(metric))[5m:1m])</code> |
| <code>sum_over_time(requests_total[5m])</code> để đếm requests | Cộng các giá trị Counter tích lũy | Dùng <code>increase(requests_total[5m])</code> rồi cộng theo series |
| <code>sum_over_time(queue_depth[5m])</code> để đo backlog trung bình | Cộng sample Gauge thay vì tính mean | Dùng <code>avg_over_time(queue_depth[5m])</code> |
| <code>sum by(service)(max_over_time(queue[30m]))</code> để tìm peak toàn service | Cộng đỉnh của từng pod ở thời điểm khác nhau | Dùng <code>max_over_time((sum by(service)(queue))[30m:1m])</code> |
| <code>avg by(service)(pod_latency_mean)</code> | Trung bình pod không theo số requests | Cộng duration sum-rate / request count-rate |
| <code>avg_over_time(p95_per_5m[1h])</code> để tính p95 một giờ | Mean của các quantiles, mất phân phối gốc | Aggregate buckets/count của cả giờ rồi <code>histogram_quantile</code> |
| <code>quantile by(service)</code> thay cho p95 request | Quantile **giữa pods** của Gauge | Dùng histogram latency nếu đo phân phối requests |
| <code>count_over_time(up[15m])</code> để đếm số targets | Đếm **samples** của từng target | Dùng <code>count by(job)(up)</code> tại mốc t |
| <code>rate(sum(Counter)[5m])</code> | Cú pháp và reset semantics sai | <code>sum(rate(Counter[5m]))</code> |
| Mất nhãn <code>owner_team</code> trong alert | <code>by</code> không giữ nhãn | Giữ owner team hoặc bổ sung metadata có căn cứ |
| Thêm <code>pod</code> làm output <code>without(instance)</code> tăng series | <code>without</code> giữ nhãn mới không liệt kê | Chọn <code>by(service,environment)</code> hoặc kiểm soát denylist |
| Panel range query và subquery chậm | Quá nhiều series × cửa sổ × evaluations | Thu hẹp labels, tăng step hợp lý, cân nhắc recording rules |
| <code>avg_over_time</code> khi missing scrapes bị lệch | Mỗi sample có trọng số như nhau, không trọng số thời gian | Xem raw samples/staleness, thay phương pháp nếu yêu cầu time-weighted |

## 22. Runbook chẩn đoán bốn lớp

Khi một kết quả aggregation khác kỳ vọng, xử lý theo thứ tự:

1. **Xác nhận nguồn metric và type:** Gauge, Counter, classic histogram hay native histogram? Một phép toán đúng cú pháp vẫn có thể sai ngữ nghĩa loại metric.
2. **Xác nhận raw series:** tên metric, nhãn <code>service/environment/instance</code>, sample values và tình trạng scrape có đúng không? Kiểm tra <code>up</code> và Targets.
3. **Xác nhận trục đang gộp:** đang dùng aggregation operator (các series tại t), <code>_over_time</code> (samples trong một series) hay cả hai?
4. **Xác nhận tập nhãn:** <code>by</code> giữ những key nào; <code>without</code> bỏ những key nào? Có nhãn mới từ instrumentation/relabeling không?
5. **Xác nhận cửa sổ và thời điểm:** <code>scrape_interval</code>, range selector <code>[15m]</code>, subquery resolution <code>:1m</code> và API <code>query_range step</code> là bốn thông số khác nhau.
6. **Xác nhận missing/staleness:** target không tồn tại, <code>up=0</code>, không có sample trong cửa sổ hoặc instant selector dùng lookback có dẫn đến tổng/trung bình khác không?
7. **Xác nhận trọng số:** là trung bình giữa pods, giữa samples, hay trung bình trên mọi requests? Tử/mẫu có cần aggregate trước?
8. **Xác nhận độ phân giải peak:** đỉnh vài giây có thể bị bỏ giữa scrapes/subquery steps. Đừng gọi giá trị lớn nhất quan sát được là đỉnh tuyệt đối không có sai số.
9. **Xác nhận chi phí:** số series input, độ rộng windows, số evaluation timestamps, mức cardinality, sample limits và query timeout.
10. **Đối chiếu người tiêu thụ:** Grafana legend, recording rules, alert labels, Alertmanager routing và dashboard SLO có dựa vào các nhãn output đúng không?

## 23. Lab A — Tự kiểm tra ba kiểu aggregation với <code>up</code>

Lab này chỉ yêu cầu một Prometheus đang chạy và có job scrape. Nếu Prometheus ở địa chỉ khác <code>localhost:9090</code>, thay host/port cho phù hợp.

### Bước 1: xem các series gốc

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Quan sát <code>data.result[].metric</code> (labels) và <code>data.result[].value</code>. Nếu có nhiều jobs/instances, bài tập rõ hơn; nếu chỉ một target, vẫn có thể kiểm tra cú pháp và kiểu kết quả.

### Bước 2: tổng hợp theo chuỗi

~~~promql
# Số targets hiện diện theo job:
count by (job) (up)

# Số targets hiện có up=1 theo job:
sum by (job) (up)
~~~

Đối chiếu hai kết quả khi có target <code>up=0</code>. Nhớ rằng job hoàn toàn không có series <code>up</code> **không hiện diện** trong kết quả, thay vì tự trả 0.

### Bước 3: tổng hợp theo thời gian của mỗi target

~~~promql
# Số samples của từng series up trong 10 phút.
count_over_time(up[10m])

# Trung bình giá trị up trên các samples 10 phút (0..1).
avg_over_time(up[10m])
~~~

Các kết quả vẫn theo **từng target**. Với scrape đều 15s, có thể quan sát khoảng 40 samples trong 10 phút, nhưng con số thật phụ thuộc timestamp ranh giới, failed scrapes và vòng đời target.

### Bước 4: kết hợp thời gian → chuỗi

~~~promql
# Trung bình up theo 10 phút của mỗi target, rồi cộng theo job.
sum by (job) (
  avg_over_time(up[10m])
)
~~~

Ý nghĩa: tổng **tỷ lệ scrape thành công theo samples của từng target** trong 10 phút. Không tự diễn giải là “số target khỏe trung bình trong thời gian thật” khi các target có coverage và vòng đời không đều.

### Bước 5: kết hợp chuỗi → thời gian

~~~promql
# Tại mỗi mốc cách 1m, đếm targets up=1 trong job;
# sau đó lấy trung bình các kết quả ấy trong 10m.
avg_over_time(
  (sum by (job) (up))[10m:1m]
)
~~~

So với bước 4. Nếu mọi target tồn tại ổn định, scrape đều và cùng coverage, hai kết quả có thể gần nhau. Nếu target biến mất hoặc staleness khác nhau, chúng có thể **không bằng nhau**.

## 24. Lab B — Thực hành subquery và so sánh đỉnh

Giả sử bạn có metric Gauge <code>checkout_fulfillment_active</code> hoặc một Gauge thay thế thực sự tồn tại.

~~~promql
# 1. Tổng hiện tại theo service.
sum by (service) (
  checkout_fulfillment_active
)

# 2. Tổng các đỉnh riêng pod trong 30 phút.
sum by (service) (
  max_over_time(checkout_fulfillment_active[30m])
)

# 3. Đỉnh tổng service theo từng phút trong 30 phút.
max_over_time(
  (sum by (service) (checkout_fulfillment_active))[30m:1m]
)

# 4. Tổng các trung bình riêng pod trong 30 phút.
sum by (service) (
  avg_over_time(checkout_fulfillment_active[30m])
)

# 5. Trung bình tổng service theo từng phút trong 30 phút.
avg_over_time(
  (sum by (service) (checkout_fulfillment_active))[30m:1m]
)
~~~

**Cách làm:** chạy lần lượt trong Prometheus expression browser ở **cùng một thời điểm đánh giá**. Ghi lại nhãn output và giá trị của từng expression. Dùng mẫu 2 pod (2/4/6 và 8/6/4) để tự giải thích giá trị 14 so với 10. Thử thay <code>30m:1m</code> thành <code>30m:5m</code> để thấy số mốc subquery thay đổi; **không** suy ra một kết quả “đúng hơn” chỉ vì nó lớn/nhỏ hơn.

Nếu metric mẫu không tồn tại trong môi trường, thay bằng Gauge khác có ý nghĩa cộng giữa nhiều instances, ví dụ <code>process_resident_memory_bytes</code>, nhưng hãy kiểm tra liệu cộng các process có đúng câu hỏi của bạn. Không thay bằng Counter raw rồi lấy <code>max_over_time</code> để đo lưu lượng; phải chuyển Counter thành rate/increase trước.

## 25. Lab C — Xem cùng biểu thức dưới instant query và range query

Hai endpoint API có vai trò khác nhau:

~~~bash
# Instant query: một snapshot của aggregation.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

# Range query: nhiều snapshots, theo start/end/step.
# Chọn timestamps thực sự có dữ liệu trong TSDB của bạn.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Với dải 30 phút và step 1 phút, kết quả range query có thể chứa **31 evaluation timestamps** nếu khớp lưới, dù expression **không có** <code>[30m]</code> và không có hàm <code>_over_time</code>. Đây là bằng chứng rằng **HTTP range query không đồng nghĩa tổng hợp theo thời gian**; nó chỉ chạy **lặp lại toàn biểu thức tại nhiều mốc**.

Để thực sự tính trung bình theo thời gian ở mỗi mốc:

~~~promql
avg_over_time(up[10m])
~~~

Nếu cần trung bình **tổng up theo job** trong mỗi cửa sổ 10 phút:

~~~promql
avg_over_time((sum by (job) (up))[10m:1m])
~~~

Truy vấn cuối có cả phép theo chuỗi lẫn theo thời gian, kể cả khi nó được đánh giá **chỉ một lần** trong instant query.

## 26. Hiệu năng, cardinality và recording strategy

Chi phí có thể tăng theo bốn chiều:

| Chiều | Ví dụ | Tác động |
|---|---|---|
| **Số series đầu vào** | 50.000 pod/endpoint/labelsets | Aggregation phải đọc nhiều series dù output còn vài service |
| **Độ dài cửa sổ** | <code>[1h]</code> thay <code>[5m]</code> | Nhiều raw samples hơn |
| **Số bước query range** | 30 ngày với <code>step=15s</code> | Lặp lại biểu thức rất nhiều lần |
| **Resolution của subquery** | <code>[1h:10s]</code> so với <code>[1h:1m]</code> | Nhiều lần tính aggregation lồng nhau hơn |

Ví dụ:

~~~promql
max_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[7d:15s]
)
~~~

Biểu thức trên lấy max throughput rate được tính mỗi 15 giây trong **7 ngày**; với nhiều series đầu vào, nó có thể tốn nhiều samples/evaluations, dù output chỉ một series/service. Không tăng timeout vô hạn để bù cho query thiếu phạm vi. Hãy:

1. Giới hạn selectors theo <code>job</code>, <code>service</code>, <code>environment</code> và vùng thực cần quan sát.
2. Chọn subquery resolution tương xứng với scrape interval, tuổi dữ liệu và độ chính xác cần cho kết luận.
3. Dùng recording rule cho phép toán <code>sum by(service)(rate(counter[5m]))</code> thường xuyên được sử dụng.
4. Query <code>max_over_time(recording_series[1h])</code> thay vì tính lại raw rate+sum ở hàng trăm mốc nếu độ phân giải rule đủ tốt.
5. Xử lý cardinality ở instrumentation và relabeling; **query aggregation không xóa series gốc khỏi TSDB**.
6. Đo sample usage/query latency trên môi trường thật; việc các cửa sổ chồng lấp được tối ưu hóa không đảm bảo chi phí bằng 0.

**Recording rule không thay thế dữ liệu chi tiết.** Nếu đã record tốc độ theo service, bạn không thể từ đó lấy lại tốc độ theo instance đã bị bỏ. Giữ raw metrics đủ thời gian theo chính sách retention và xây contract nhãn/rule có chủ đích.

## 27. Câu hỏi tự đánh giá và đáp án

**1. <code>sum by(service)(queue_depth)</code> tổng hợp theo trục nào?** Theo chuỗi: gộp các Gauge series cùng service tại thời điểm đánh giá.

**2. <code>avg_over_time(queue_depth[10m])</code> trả trung bình toàn service hay từng pod?** Từng series/pod, vì hàm lấy mẫu lịch sử của từng series, chưa gộp các pods.

**3. <code>sum_over_time(http_requests_total[5m])</code> có cho số request mới trong 5 phút không?** Không; nó cộng snapshots của Counter. Dùng <code>increase</code> trên Counter và <code>sum by</code> theo service nếu cần.

**4. <code>sum_over_time(queue_depth[5m])</code> có phải tích phân backlog theo thời gian không?** Không; đó là tổng các mẫu Gauge, phụ thuộc số scrape. Không nhân với thời gian để suy đơn vị nếu chưa có phương pháp tích phân có căn cứ.

**5. Dữ liệu pod-a 2,4,6 và pod-b 8,6,4. Tổng từng pod cao nhất là bao nhiêu?** <code>max(a)=6</code>, <code>max(b)=8</code>, tổng các đỉnh = **14**.

**6. Với cùng dữ liệu, đỉnh tổng đồng thời là bao nhiêu?** Tổng tại từng mốc đều 10, nên đỉnh tổng quan sát được = **10**.

**7. Có thể viết <code>avg_over_time(sum by(service)(m)[15m])</code> không?** Không. Cần subquery: <code>avg_over_time((sum by(service)(m))[15m:1m])</code>.

**8. Với Counter của nhiều pods, nên tính rate trước hay sum trước?** <code>rate(counter[5m])</code> trên từng series **trước**, <code>sum by(service)</code> **sau**, để nhận diện reset riêng từng instance.

**9. Khi hai pod có mean latency 100 ms/500 ms nhưng 100/10 requests, mean service có bằng 300 ms không?** Không. Cần lấy tổng durations chia tổng count: <code>(10s+5s)/(100+10)≈136 ms</code>.

**10. <code>avg_over_time(up[1h])</code> có phải uptime người dùng nhìn thấy không?** Không; đó là trung bình các mẫu scrape success của từng target còn quan sát được trong cửa sổ.

**11. <code>sum by(job)(up)</code> dưới HTTP range query có tự trở thành <code>sum_over_time</code> không?** Không. Engine đánh giá phép tổng hợp theo chuỗi nhiều lần; không có bước cộng các giá trị lịch sử trừ khi expression có hàm theo thời gian.

**12. <code>sum by(service)(rate(bucket[5m]))</code> đủ cho classic histogram p95 không?** Không; cần giữ <code>le</code> và dùng <code>histogram_quantile</code>.

**13. <code>avg_over_time(p95_5m[1h])</code> có phải p95 mọi request trong một giờ không?** Không; đó là mean của những điểm p95 đã tính, không tái tạo được phân phối requests.

**14. Vì sao cách tổng hợp A và B cho kết quả khác nếu pod tạm biến mất?** Vì cửa sổ và tập giá trị của mỗi pod có thể khác với tập các pod có mặt tại từng mốc; subquery còn có resolution/lookback riêng.

**15. <code>max_over_time(service:http_requests:rate5m[1h])</code> có ý nghĩa gì?** Đỉnh tốc độ/giây đã được ghi theo service (cửa sổ rate 5 phút) trong các mẫu recording rule của 1 giờ; không phải tổng request.

**16. <code>sum by(service)(v)</code> làm TSDB lưu ít series gốc hơn không?** Không. Nó chỉ giảm số phần tử output tại thời điểm query; cần sửa instrumentation/cardinality và retention nếu muốn giảm raw storage.

## 28. Checklist nghiệm thu và tham khảo chính thức

| Kiểm tra | Câu hỏi cần trả lời trước khi publish dashboard/alert |
|---|---|
| Câu hỏi vận hành | Cần tổng **hiện tại**, trung bình **theo pod**, hay trung bình **của tổng service theo thời gian**? |
| Trục aggregation | Theo chuỗi, theo thời gian, hay lồng nhiều tầng? |
| Type metric | Gauge, Counter, classic/native histogram? |
| Order | Counter có được <code>rate/increase</code> trước <code>sum</code> không? |
| Type PromQL | <code>sum</code> nhận instant vector, <code>_over_time</code> nhận range vector, subquery ở đúng vị trí? |
| Nhãn | <code>service/environment/region/owner_team/le</code> được giữ đúng khi cần? |
| Samples | Cửa sổ đủ raw samples, thiếu mẫu và staleness được nhận diện? |
| Trọng số | Trung bình pods, trung bình samples và trung bình requests đã được phân biệt? |
| Quantile | Có histogram phân phối thật; không lấy average của p95? |
| Thời gian | Scrape interval, range selector, subquery resolution, query-range step, alert for có bị trộn nghĩa? |
| Mất dữ liệu | Empty vector, 0 và target bị drop có được phân biệt? |
| Hiệu năng | Query cost/series/subquery resolution và recording rules phù hợp? |
| Người tiêu thụ | Grafana legend, alert routing và recording rule labels được kiểm chứng? |

Tài liệu chính thức:

- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): <code>sum</code>, <code>avg</code>, <code>count</code>, <code>quantile</code>, cách nhóm bằng <code>by</code>/<code>without</code>.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>avg_over_time</code>, <code>sum_over_time</code>, <code>max_over_time</code>, <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): kiểu instant/range vector, subquery, timestamp, staleness và lookback.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): ví dụ subquery và aggregation sau <code>rate</code>.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code> và kết quả vector/matrix.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): tổng duration/count đúng trọng số và phân vị của observations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cách precompute query và trade-off khi mất labels.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): các mốc đánh giá, <code>for</code>, labels và annotations.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, dashboard time range, step và biến <code>$__rate_interval</code>.

**Kết luận:** hãy xác định **trục dữ liệu** trước khi chọn hàm. <code>sum by(...)(instant_vector)</code> gộp các series **tại một timestamp**. <code>avg_over_time(metric[15m])</code> gộp các samples **trong cửa sổ của từng series**. Khi cần “trung bình của tổng” hoặc “đỉnh tổng” theo thời gian, dùng subquery với phép theo chuỗi ở trong và hàm theo thời gian ở ngoài; kết quả có thể khác “tổng các trung bình/đỉnh của từng pod”. Với Counter, luôn xử lý <code>rate/increase</code> từng series **trước khi tổng hợp**, còn với latency cần aggregate thành phần phân phối/tổng durations và count đúng trọng số trước khi tính mean/p95. Cách đọc này giúp PromQL, Grafana, TSDB và alerting rules phản ánh **sự kiện và trạng thái thật sự cần vận hành**, không chỉ những phép tính nhìn hợp lý trên biểu đồ.
