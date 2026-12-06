# increase và quan hệ với tốc độ theo giây trên một cửa sổ

Khi trực ca một dịch vụ API, người vận hành thường hỏi hai câu khác nhau: **“Trong 5 phút vừa qua có khoảng bao nhiêu request?”** và **“Trung bình mỗi giây đang có bao nhiêu request?”**. PromQL có hai hàm rất gần nhau để trả lời: <code>increase()</code> và <code>rate()</code>. Cả hai dựa trên biến động của **Counter** trong một cửa sổ thời gian, nhưng một hàm diễn đạt **mức tăng trên cả cửa sổ**, hàm còn lại diễn đạt **tốc độ trung bình mỗi giây**.

Hai hàm có liên hệ đơn giản về mặt ngữ nghĩa:

~~~text
increase(counter[window]) = rate(counter[window]) × số_giây_của_window

Ví dụ: window = 5m = 300 giây
rate  ≈ 2 request/giây
increase ≈ 600 request trong 5 phút
~~~

Tuy nhiên, **không** được hiểu <code>increase()</code> đơn giản là “lấy giá trị counter mới nhất trừ giá trị cũ nhất”. Prometheus còn xử lý **counter reset**, các mốc scrape không khớp biên cửa sổ và việc **ngoại suy** ra hai đầu khoảng thời gian. Vì thế kết quả có thể là **số thập phân**, ngay cả khi counter gốc chỉ đếm các sự kiện nguyên.

Trong chương **Hàm PromQL** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này kết nối cách thu samples theo scrape interval, ngữ nghĩa cửa sổ của PromQL, thiết kế nhãn, recording/alerting rules, Grafana và chi phí TSDB/cardinality. Mục tiêu là chọn đúng truy vấn cho lưu lượng, số sự kiện, SLO và điều tra sự cố — không nhầm một **ước lượng metrics** với một **bản ghi giao dịch chính xác**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nêu được chữ ký <code>increase(v range-vector)</code>, kiểu input/output, loại metric phù hợp và ý nghĩa đơn vị.
- Chuyển đổi hai cách nhìn trên cùng cửa sổ: **mức tăng** và **tốc độ mỗi giây**.
- Giải thích một ví dụ định lượng có thời điểm scrape, mốc đầu/cuối và giá trị sau ngoại suy.
- Hiểu cách <code>increase()</code> nhận diện reset Counter, cùng những giới hạn khi bị mất mẫu.
- Phân biệt <code>increase()</code>, <code>rate()</code>, <code>irate()</code>, <code>delta()</code> và <code>resets()</code>.
- Tính mức tăng của nhiều instance bằng cách **tính increase/rate từng series trước khi aggregate**.
- Chọn cửa sổ theo scrape interval/độ nhạy, hiểu khác biệt giữa <code>[5m]</code> và HTTP range query.
- Viết PromQL, ví dụ alert, recording rule, kiểm tra HTTP API và dùng Grafana có kiểm chứng.

## 2. Counter là điều kiện tiên quyết

Một **Counter** là metric tích lũy có thể tăng theo thời gian và thường được đưa về giá trị khởi đầu khi tiến trình restart. Ví dụ:

~~~text
http_requests_total{job="api",instance="api-1",status="200"} 10240
checkout_orders_created_total{service="checkout",instance="pod-a"} 580
process_cpu_seconds_total{job="api",instance="api-1"} 125.7
~~~

Hai counter đầu đếm **sự kiện**; counter thứ ba đo **số giây CPU tích lũy**. Cùng là Counter nhưng **đơn vị kết quả của increase khác nhau**.

| Metric | Giá trị nguồn | <code>rate(metric[5m])</code> | <code>increase(metric[5m])</code> |
|---|---|---|---|
| <code>http_requests_total</code> | Số requests tích lũy | requests/giây | requests tăng trong 5 phút |
| <code>checkout_orders_created_total</code> | Số order-commit events tích lũy | orders/giây | orders tăng trong 5 phút |
| <code>process_cpu_seconds_total</code> | Giây CPU tích lũy | giây CPU/giây thực (xấp xỉ số CPU cores) | giây CPU tiêu thụ trong 5 phút |
| <code>node_network_receive_bytes_total</code> | Số bytes nhận tích lũy | bytes/giây | bytes nhận trong 5 phút |

**Counter không phải Gauge.** Ví dụ <code>memory_usage_bytes</code>, <code>queue_depth</code>, <code>temperature_celsius</code> có thể tăng **và giảm** trong hoạt động bình thường; chúng không phù hợp với <code>increase()</code>. Muốn so sánh đầu/cuối Gauge, cân nhắc <code>delta()</code> hoặc <code>idelta()</code> theo câu hỏi cụ thể.

### Counter reset không có nghĩa phát sinh “sự kiện âm”

Giả sử:

~~~text
12:01  http_requests_total = 900
12:02  http_requests_total = 915
12:03  JVM restart, counter mới = 4
12:04  http_requests_total = 17
~~~

Phép trừ <code>17 - 900 = -883</code> rõ ràng không phải số request đã diễn ra. <code>increase()</code> và <code>rate()</code> được thiết kế để xử lý **các lần giảm được coi là reset**, thay vì coi đó là lưu lượng âm.

## 3. Định nghĩa chính xác của <code>increase()</code>

Cú pháp:

~~~promql
increase(v range-vector)
~~~

<code>v</code> cần là một **range vector** — tập các mẫu lịch sử của một hoặc nhiều series, được chọn bằng cú pháp <code>metric[window]</code>. Ví dụ:

~~~promql
increase(http_requests_total{job="api"}[5m])
increase(checkout_orders_created_total{environment="prod"}[1h])
increase(node_network_receive_bytes_total{device="eth0"}[15m])
~~~

Ở **mỗi thời điểm đánh giá** <code>t</code>, biểu thức <code>metric[5m]</code> lấy các raw samples trong cửa sổ 5 phút kết thúc tại <code>t</code>. Prometheus tính mức tăng **cho mỗi series**, tự điều chỉnh các reset nhận diện được và **ngoại suy** đến ranh giới toàn cửa sổ.

Kết quả của <code>increase()</code> trên các counter thông thường là **instant vector**: một giá trị mức tăng cho từng bộ nhãn (nếu đủ dữ liệu). Nếu đầu vào là native histogram có ngữ nghĩa counter, hàm có thể trả histogram tăng theo các thành phần của histogram; không chỉ scalar float.

**Điều kiện quan trọng:** phải có đủ samples để tính biến động. Với float Counter, một series có ít hơn hai mẫu phù hợp trong cửa sổ không tạo được giá trị increase có ý nghĩa và thường không có kết quả cho series đó. Không tự thay thiếu dữ liệu bằng số 0.

### Mối liên hệ với <code>rate()</code>

Theo tài liệu chính thức của Prometheus, <code>increase()</code> là một cách viết tương đương về ý nghĩa với <code>rate()</code> **nhân số giây trong cửa sổ**:

~~~promql
# Mức tăng Counter trong 5 phút.
increase(http_requests_total{job="api"}[5m])

# Cùng đơn vị và ý nghĩa, thường cho kết quả tương ứng.
rate(http_requests_total{job="api"}[5m]) * 300

# Tốc độ trung bình theo giây; đơn vị request/giây.
rate(http_requests_total{job="api"}[5m])
~~~

Không dùng <code>rate(metric[5m]) * 5</code> nếu mục tiêu là **số sự kiện trong 5 phút**: cửa sổ 5 phút có **300 giây**, không phải 5 giây.

## 4. Sơ đồ: từ samples đến hai câu trả lời

~~~mermaid
flowchart TD
    A["Counter samples<br/>mỗi scrape, có thể không đều"] --> B["Range selector [5m]<br/>raw samples trong cửa sổ"]
    B --> C["Nhận diện reset<br/>và ngoại suy ở biên"]
    C --> D["rate(counter[5m])<br/>đơn vị: sự kiện/giây"]
    D --> E["Nhân 300 giây"]
    E --> F["increase(counter[5m])<br/>mức tăng ước lượng/5 phút"]
    D --> G["Biểu đồ tốc độ / alert rate"]
    F --> H["Stat tổng thay đổi / báo cáo cửa sổ"]
~~~

Đây là sơ đồ **ngữ nghĩa** nhằm diễn giải hai hàm liên quan; không nhất thiết mô tả từng bước thực thi nội bộ và tối ưu hóa của PromQL engine. Điểm chính: <code>increase()</code> không chỉ đọc hai mốc cuối; nó sử dụng **nhiều samples trong range vector** và có logic xử lý Counter.

## 5. Ví dụ số học: vì sao last minus first có thể khác increase?

Giả định Prometheus scrape <code>demo_requests_total</code> **mỗi 60 giây** và các giá trị tăng đều. Truy vấn tại thời điểm **12:05:00** với cửa sổ **5 phút**:

~~~promql
increase(demo_requests_total{instance="api-1"}[5m])
rate(demo_requests_total{instance="api-1"}[5m])
~~~

Bảng samples minh họa:

| Sample timestamp | Giá trị |
|---|---:|
| 12:00:30 | 100 |
| 12:01:30 | 112 |
| 12:02:30 | 124 |
| 12:03:30 | 136 |
| 12:04:30 | 148 |

Không có sample đúng tại **12:00:00** hoặc **12:05:00**, mặc dù cửa sổ truy vấn là <code>(12:00, 12:05]</code> theo ngữ nghĩa Prometheus 3.x.

### Nếu lấy chênh lệch thô

~~~text
last - first = 148 - 100 = 48 requests
thời gian giữa hai sample = 4 phút = 240 giây
tốc độ quan sát = 48 / 240 = 0,2 request/giây
~~~

48 là lượng tăng **giữa hai mẫu đã thu**, không phải nhất thiết là lượng tăng trong **toàn bộ 300 giây của cửa sổ**.

### Khi Prometheus ngoại suy tới ranh giới

Trong ví dụ đều đặn này, samples cách nhau 60 giây, điểm đầu cách biên trái 30 giây và điểm cuối cách biên phải 30 giây. Đây là tình huống thuận lợi để ngoại suy tới hai biên:

~~~text
rate(demo_requests_total[5m])     ≈ 0,2 request/giây
increase(demo_requests_total[5m]) ≈ 0,2 × 300
                                  ≈ 60 requests
~~~

**Kết quả 60 không mâu thuẫn với chênh lệch thô 48**: chúng đo hai phạm vi khác nhau. Trong ví dụ giả định tăng đều, ngoại suy đúng với tốc độ ngoài hai mốc scrape. Trong thực tế request có thể đến thành từng burst, scrape lệch lịch hoặc mất mẫu; <code>increase()</code> là **ước lượng từ dữ liệu đã quan sát**, không phải phép kiểm kê giao dịch.

### Nhìn trực quan các mốc thời gian

~~~text
12:00            12:01          12:02          12:03          12:04          12:05
|-----------------|--------------|--------------|--------------|--------------|
    12:00:30        12:01:30       12:02:30       12:03:30       12:04:30
       100             112            124            136            148
       ^------------------- 240 giây, tăng 48 ---------------------^
|-------------------------- cửa sổ truy vấn 300 giây -------------------------|
   ngoại suy ~30s ở đầu                                            ~30s ở cuối
~~~

Không áp dụng công thức ngoại suy <code>48 / 240 × 300</code> cho **mọi** tập dữ liệu như một bản cài đặt đầy đủ của Prometheus. Engine còn có giới hạn về khoảng trống ở đầu/cuối, khoảng cách giữa samples, reset và các trường hợp đặc biệt; ví dụ trên được chọn để mô tả quan hệ ở tình huống đơn giản.

## 6. Ngoại suy ở ranh giới: nguyên nhân số thập phân

Một Counter thường tăng từng đơn vị nguyên:

~~~text
0, 1, 2, 3, 4, ...
~~~

Nhưng biểu thức:

~~~promql
increase(checkout_orders_created_total[5m])
~~~

có thể trả <code>3.2</code> hoặc <code>7.7</code> nếu ước lượng từ samples không trùng biên cửa sổ. Tại sao?

1. Prometheus cần ước lượng **tốc độ Counter trên cửa sổ** chứ không chỉ đếm số lần nhảy giữa hai mốc quan sát.
2. Các scrape timestamps không nhất thiết trùng đúng <code>t-5m</code> và <code>t</code>.
3. Hàm <code>rate()</code>/<code>increase()</code> có quy tắc **ngoại suy** về biên để giảm méo do sample spacing và missed scrapes.
4. Phần thời gian được ngoại suy có thể tương ứng với **một phần** của số lần tăng trung bình, tạo ra số thập phân.

**Không làm tròn sớm** chỉ để một bộ đếm giao dịch trên dashboard “trông đúng hơn”. Làm tròn chỉ thay hình thức hiển thị chứ không làm ước lượng thành số giao dịch chính xác. Nếu cần số đơn hàng hợp lệ có thể đối soát kế toán, hãy lấy từ database/event store có semantics nhất quán; metrics là tín hiệu vận hành.

### Khi nào ngoại suy không được mở rộng hết cả cửa sổ?

Nếu điểm đầu cách biên trái rất xa hoặc điểm cuối cách biên phải rất xa so với khoảng cách scrape trung bình, Prometheus dùng các quy tắc hạn chế ngoại suy thay vì coi mức tăng ổn định cho mọi phút không có quan sát. Ngoài ra, với Counter, việc ngoại suy về đầu không được giả định tạo ra giá trị tích lũy âm khi biết giá trị đầu phù hợp.

Do đó không có công thức “luôn lấy sample cuối - đầu rồi nhân <code>window/(last_time-first_time)</code>” áp dụng đúng trong mọi tình huống. Muốn phân tích chính xác một case bất thường, xem timestamp samples thật, scrape interval thực tế và reset.

## 7. Counter reset: xử lý được gì và còn thiếu gì?

Giả sử container restart giữa hai lần scrape:

| Timestamp | Counter |
|---|---:|
| 12:00:30 | 100 |
| 12:01:30 | 112 |
| 12:02:30 | 4 *(vừa restart)* |
| 12:03:30 | 16 |
| 12:04:30 | 28 |

Nếu coi đây là số request tích lũy của cùng một instance qua vòng đời tiến trình, lần giảm **112 → 4** là dấu hiệu reset. Prometheus xử lý phần giảm này theo quy tắc Counter, rồi vẫn ngoại suy cho cửa sổ nếu đủ dữ liệu.

~~~promql
increase(demo_requests_total{instance="api-1"}[5m])

# Phát hiện có lần giảm kiểu reset trong cửa sổ, khi dữ liệu đủ.
resets(demo_requests_total{instance="api-1"}[5m])
~~~

### Ý nghĩa của reset compensation

Tính trực tiếp <code>28 - 100</code> tạo số âm **vô lý** với số request. <code>increase()</code> nhận diện việc giảm và điều chỉnh để phản ánh lượng tăng quan sát được sau reset.

Tuy nhiên, nếu giữa hai lần scrape cuối cùng trước restart và lần đầu tiên sau restart có thêm request, một số sự kiện có thể **không được nhận diện** từ các mẫu thưa. Prometheus không tái tạo được từng giao dịch từ thông tin bị mất. Tương tự, nhiều lần restart giữa hai lần scrape có thể không quan sát đủ để đếm chính xác số resets.

Một lần Counter giảm cũng có thể là **lỗi instrumentation**, chẳng hạn người lập trình dùng Gauge nhưng đặt tên <code>_total</code>, hoặc reset thủ công khi chưa restart. <code>increase()</code> sẽ diễn giải giảm đó theo semantics Counter. Đây là lý do chọn đúng metric type là điều kiện tiên quyết.

### Đừng cộng trước khi xử lý reset

Hai instance có thể restart vào những thời điểm khác nhau. Nếu cộng raw counters trước rồi tính increase/rate, sự tăng của instance A có thể che khuất việc reset của instance B, tạo kết quả sai. Phần aggregation bên dưới chỉ ra thứ tự đúng.

## 8. <code>increase</code>, <code>rate</code>, <code>irate</code>, <code>delta</code> và <code>resets</code>

| Hàm | Input chính | Kết quả và mục tiêu | Lưu ý vận hành |
|---|---|---|---|
| <code>increase(v[5m])</code> | Counter range vector | Mức tăng trên **5 phút** | Reset-aware, extrapolated; có thể thập phân |
| <code>rate(v[5m])</code> | Counter range vector | Tốc độ trung bình **mỗi giây** | Phù hợp recording/alerting và đồ thị Counter |
| <code>irate(v[5m])</code> | Counter range vector | Tốc độ gần nhất từ **hai sample cuối** | Nhạy với biến động ngắn, thường nhiễu hơn |
| <code>delta(g[5m])</code> | Gauge range vector | Mức chênh lệch Gauge trong 5 phút | Không xem giảm giá trị là Counter reset; cũng có ngoại suy |
| <code>idelta(g[5m])</code> | Gauge range vector | Chênh giữa hai mẫu Gauge cuối | Phù hợp kiểm tra thay đổi rất gần |
| <code>resets(v[5m])</code> | Counter range vector | Số lần reset nhận diện trong cửa sổ | Chỉ thấy các lần giảm có thể suy ra từ samples |
| <code>changes(v[5m])</code> | Range vector | Số lần giá trị thay đổi giữa mẫu liên tiếp | Không phải số request hoặc số Counter increments |

Ví dụ đối chiếu:

~~~promql
# Requests/giây theo trung bình cửa sổ 5 phút.
rate(http_requests_total{job="api"}[5m])

# Ước lượng tổng requests trong 5 phút.
increase(http_requests_total{job="api"}[5m])

# Tốc độ ngắn hạn theo 2 điểm cuối, có thể dao động mạnh.
irate(http_requests_total{job="api"}[5m])

# Chênh lệch gauge của queue depth trong 5 phút.
delta(checkout_queue_depth{job="checkout"}[5m])

# Số lần counter giảm được coi là reset trong 1 giờ.
resets(http_requests_total{job="api"}[1h])
~~~

**Không** dùng <code>increase(checkout_queue_depth[5m])</code> với Gauge biểu diễn độ dài hàng đợi có thể giảm. Prometheus sẽ coi các lần giảm là reset Counter, làm méo diễn giải nghiệp vụ.

### <code>irate()</code> không thay thế <code>increase()</code>

<code>irate()</code> chỉ dùng hai mẫu cuối và vì vậy có thể thấy spike nhanh mà <code>rate()</code> trung bình 5 phút làm mượt. Nhưng với Counter ít sự kiện, irate dễ nhảy giữa 0 và tốc độ cao. Tránh dùng irate làm điều kiện alert dài hạn nếu cần tín hiệu ổn định; dùng rate với cửa sổ và <code>for</code> phù hợp.

## 9. Cửa sổ <code>[5m]</code> quyết định điều gì?

Cú pháp:

~~~promql
increase(http_requests_total{job="api"}[5m])
~~~

không có nghĩa “đánh giá PromQL mỗi 5 phút”. Nó nói rằng **tại thời điểm đánh giá hiện tại**, lấy các samples nằm trong **5 phút trước đó**. Khi dùng trong HTTP <code>query_range</code>, cửa sổ này **trượt** theo từng thời điểm biểu đồ.

Ví dụ:

~~~text
Range query: start=12:00, end=12:10, step=1m
PromQL:      increase(http_requests_total[5m])

Evaluation tại 12:08 → dữ liệu của (12:03, 12:08]
Evaluation tại 12:09 → dữ liệu của (12:04, 12:09]
Evaluation tại 12:10 → dữ liệu của (12:05, 12:10]
~~~

Ở tài liệu Prometheus 3.x hiện hành, range selector có **biên trái mở, biên phải đóng**; với trường hợp sample đúng tại biên trái, sample đó không thuộc cửa sổ. Khi cần đối chiếu hành vi lịch sử của các phiên bản Prometheus cũ, kiểm tra ngữ nghĩa phiên bản đang chạy.

**Phân biệt ba đồng hồ:**

| Thời lượng | Nơi cấu hình | Ý nghĩa |
|---|---|---|
| <code>scrape_interval: 15s</code> | Prometheus scrape job | Dự kiến lấy mẫu mới mỗi 15 giây |
| <code>[5m]</code> | PromQL range selector | Mỗi lần đánh giá nhìn lại 5 phút mẫu |
| <code>step=60s</code> | HTTP range query hoặc Grafana | Tính biểu thức một lần mỗi 60 giây trên đồ thị |

Đổi <code>step</code> từ 1 phút thành 30 giây **không làm [5m] thành [30s]**. Ngược lại, đổi <code>[5m]</code> thành <code>[30m]</code> **không làm số điểm đồ thị tự tăng/giảm**; nó làm từng điểm đại diện cho một cửa sổ dài hơn.

## 10. Chọn window phù hợp với tần suất scrape và độ nhạy

Một cửa sổ rất ngắn thường cho đồ thị nhiều biến động nhưng dễ thiếu samples; cửa sổ dài cho kết quả ổn định hơn nhưng che các đợt tăng/giảm ngắn hạn.

| Scrape interval | Window minh họa | Nhận xét |
|---|---|---|
| <code>15s</code> | <code>[1m]</code> | Có thể đủ khoảng 4 mẫu khi scrape đều, nhạy với tải |
| <code>15s</code> | <code>[5m]</code> | Khoảng 20 mẫu nếu không miss, phù hợp nhiều dashboard |
| <code>30s</code> | <code>[1m]</code> | Chỉ khoảng 2 mẫu; dễ rỗng khi miss một scrape |
| <code>30s</code> | <code>[5m]</code> | Khoảng 10 mẫu; thường bền vững hơn |
| <code>60s</code> | <code>[1m]</code> | Có thể chỉ một mẫu do biên cửa sổ; <code>rate/increase</code> thường rỗng |
| <code>60s</code> | <code>[5m]</code> | Khoảng 5 mẫu; có dư địa trước missed scrapes |

Các con số trên là **ước lượng**: khoảng thời gian thực giữa samples chịu ảnh hưởng của jitter, target timeout, lịch scrape, staleness và timestamp. Trong thực tế nên bắt đầu với cửa sổ khoảng **ít nhất vài lần scrape interval** rồi điều chỉnh theo tính chất dữ liệu và SLO. Không lấy một hệ số 4x như một quy tắc chính xác cho mọi job.

### Low-traffic counters cần đặc biệt cẩn thận

Nếu một dịch vụ chỉ tạo vài order mỗi giờ:

~~~promql
increase(checkout_orders_created_total[1m])
~~~

có thể là 0 hoặc giá trị thập phân trong nhiều thời điểm rồi tăng đột ngột. Điều này không phải lỗi Prometheus. Để hỏi “ước lượng số order trong một giờ”, dùng cửa sổ <code>[1h]</code>; để hỏi “đang có tốc độ bao nhiêu mỗi giây”, dùng <code>rate(...[1h])</code> và hiểu kết quả rất nhỏ.

Không biến <code>increase(...[1m])</code> thành Counter nguyên bằng cách làm tròn rồi cộng các điểm trong biểu đồ: cửa sổ trượt có thể chồng lấp, gây **đếm trùng sự kiện**.

## 11. Aggregation: luôn tính trên từng series trước khi <code>sum</code>

Hãy giả định dịch vụ <code>checkout</code> có 4 pods, mỗi pod xuất:

~~~text
http_requests_total{service="checkout",instance="pod-1",code="200"}
http_requests_total{service="checkout",instance="pod-2",code="200"}
http_requests_total{service="checkout",instance="pod-3",code="200"}
http_requests_total{service="checkout",instance="pod-4",code="200"}
~~~

Muốn biết **ước lượng tổng requests thành công** trong 5 phút của tất cả pods:

~~~promql
sum by (service) (
  increase(http_requests_total{
    service="checkout",code="200"
  }[5m])
)
~~~

Muốn biết **tốc độ trung bình request mỗi giây** của toàn service:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",code="200"
  }[5m])
)
~~~

Nếu cùng selector/window, hai kết quả liên hệ theo công thức nhân 300 giây. Chỉ khác **đơn vị diễn giải**.

### Vì sao không cộng raw Counter rồi mới rate/increase?

Một cách dễ nghĩ nhưng sai ngữ nghĩa:

~~~promql
# KHÔNG HỢP LỆ như một range selector thông thường:
# [5m] không được gắn trực tiếp vào kết quả sum(...).
increase(sum by (service) (http_requests_total)[5m])
~~~

Có thể dùng cú pháp subquery để đánh giá một biểu thức aggregate theo thời gian, nhưng với Counter đây vẫn là ý tưởng nguy hiểm: sau khi cộng nhiều instance, reset của một pod có thể bị che khuất bởi tăng của pod khác. Kết quả sẽ không có cách nhận diện reset **cho từng series nguồn**.

**Thứ tự đúng:** <code>rate()</code> hoặc <code>increase()</code> trên từng Counter series **trước**, rồi <code>sum by(...)</code> theo nhãn phục vụ câu hỏi. Đây là quy tắc rất quan trọng khi dùng PromQL với service discovery, pod churn và các exporter có restart.

### Cẩn trọng với labels

Khi cộng theo <code>service</code> cần bảo đảm các Counter đo **cùng sự kiện** và không vô tình gộp <code>prod</code> với <code>staging</code>. Ví dụ:

~~~promql
sum by (service,environment,region) (
  increase(http_requests_total{
    service="checkout",environment="prod"
  }[15m])
)
~~~

Đây là cách sử dụng nhãn để kiểm soát phạm vi tính toán, không chỉ để trang trí bảng kết quả. Nhãn động có cardinality rất lớn cũng có thể làm query/TSDB tốn kém dù cuối cùng được aggregate thành một series.

## 12. <code>increase()</code> không phải bản ghi giao dịch tuyệt đối

Sự khác nhau giữa **ước lượng time-series** và **số giao dịch có thể đối soát** đặc biệt quan trọng trong hệ thống thương mại:

| Nhu cầu | Nên ưu tiên |
|---|---|
| Xem tốc độ request và tổng thay đổi gần đúng trong 5 phút | <code>rate()</code>, <code>increase()</code> |
| Ước lượng số message được xử lý trong 15 phút để theo dõi vận hành | <code>increase(message_processed_total[15m])</code> |
| Tính tiền dựa trên số transaction thành công duy nhất | Database, ledger hoặc event log với idempotency |
| Đối soát chính xác đơn hàng trong một ngày | Dữ liệu nghiệp vụ có transaction boundaries rõ |
| Alert lỗi tăng đột biến | <code>rate()</code> hoặc <code>increase()</code> với window và ngưỡng phù hợp |

### Cần biết chính xác Counter đang đếm gì

Ví dụ:

~~~text
checkout_payment_attempts_total  = số lần gọi payment provider
checkout_orders_committed_total  = số đơn được commit thành công
checkout_messages_handled_total  = số message được consumer xử lý
~~~

Một order có thể có **nhiều payment attempts** vì retry, và một message có thể được phát lại. <code>increase(...[1h])</code> không sửa được việc metric đo sai sự kiện; phải đặt định nghĩa và ghi Counter tại **đúng ranh giới nghiệp vụ**.

Sau một lần pod restart, các mẫu Counter trước/sau thuộc tiến trình khác nhau. Prometheus xử lý reset trong phép tính, nhưng vẫn không thể đảm bảo biết mọi sự kiện xảy ra **giữa các lần scrape**, đặc biệt khi exporter mất kết nối dài hoặc service chết đột ngột.

## 13. PromQL thực hành theo kịch bản

### Kịch bản A — Bao nhiêu request trong 10 phút?

~~~promql
sum by (service,environment) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

Kết quả có đơn vị **requests trong 10 phút**, sau ngoại suy. Nếu cần phân biệt HTTP status:

~~~promql
sum by (service,code) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

Các label <code>code</code> hay <code>status</code> tùy client library/exporter; không giả định Counter của mọi service có nhãn giống nhau.

### Kịch bản B — Trung bình bao nhiêu request mỗi giây?

~~~promql
sum by (service,environment) (
  rate(http_requests_total{
    job="api",environment="prod"
  }[10m])
)
~~~

Nếu truy vấn A cho 1200, truy vấn B thường cho gần **2 req/s**, vì 10 phút = 600 giây. Đây là hai cách thể hiện **một mức tăng đã được ước lượng**; lựa chọn theo đơn vị mà người dùng dashboard cần.

### Kịch bản C — Bao nhiêu HTTP 5xx trong 15 phút?

~~~promql
sum by (service) (
  increase(http_requests_total{
    job="api",code=~"5..",environment="prod"
  }[15m])
)
~~~

Ở đây regex <code>5..</code> khớp mã ba ký tự bắt đầu bằng 5; phải chắc rằng label code thực sự lưu mã HTTP chứ không lưu nhóm trạng thái theo cách khác.

### Kịch bản D — Tỷ lệ 5xx trong cùng một cửa sổ

~~~promql
sum by (service) (
  increase(http_requests_total{
    job="api",code=~"5..",environment="prod"
  }[15m])
)
/
sum by (service) (
  increase(http_requests_total{
    job="api",environment="prod"
  }[15m])
)
~~~

Nếu cả tử/mẫu dùng **cùng một cửa sổ và cùng semantics Counter**, tỷ lệ này thường tương ứng với tỷ lệ xây bằng <code>rate(...[15m])</code>. Trong vận hành, cần xử lý **zero traffic** và các trường hợp series thiếu; không tự biến <code>NaN</code>/<code>+Inf</code> hoặc “không có series” thành một tỷ lệ hợp lệ.

### Kịch bản E — Số message tăng theo topic có danh mục hữu hạn

~~~promql
sum by (topic,environment) (
  increase(message_processed_total{
    service="event-consumer",environment="prod"
  }[1h])
)
~~~

Chỉ giữ <code>topic</code> làm nhãn khi danh mục topic hữu hạn và có ý nghĩa; không đưa message ID, customer ID hay payload vào labels. Counter xử lý messages đếm **những lần xử lý**, không nhất thiết là số message duy nhất nếu consumer xử lý lại.

### Kịch bản F — Dữ liệu CPU theo đơn vị đúng

~~~promql
# Số giây CPU tích lũy đã sử dụng trong cửa sổ 5 phút.
sum by (instance) (
  increase(process_cpu_seconds_total{job="api"}[5m])
)

# Tốc độ tiêu thụ CPU: giây CPU trên mỗi giây thực.
sum by (instance) (
  rate(process_cpu_seconds_total{job="api"}[5m])
)
~~~

Đừng gọi kết quả <code>increase(process_cpu_seconds_total[5m])</code> là “số requests” chỉ vì nó là mức tăng; đơn vị gốc của Counter quyết định đơn vị của kết quả.

## 14. Counter của histogram: <code>increase()</code> dùng ở đâu?

### Classic histogram

Một classic histogram Prometheus về HTTP request duration thường có các series:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.5",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_count{...}
http_request_duration_seconds_sum{...}
~~~

Với duration **không âm**, count, sum và bucket tích lũy có semantics Counter. Ví dụ:

~~~promql
# Số observations trong 5 phút (xấp xỉ).
sum by (service) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)

# Số observations có duration <= 0,5 giây trong 5 phút (xấp xỉ).
sum by (service) (
  increase(http_request_duration_seconds_bucket{
    environment="prod",le="0.5"
  }[5m])
)

# Tổng số giây duration được ghi nhận trong 5 phút.
sum by (service) (
  increase(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
~~~

Nếu chỉ cần **p95 latency**, cách thông dụng hơn là dùng <code>rate</code> trên các bucket rồi <code>histogram_quantile</code>:

~~~promql
histogram_quantile(
  0.95,
  sum by (service,le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

**Giữ nhãn <code>le</code>** khi tổng hợp classic histogram buckets. Không dùng <code>increase()</code> trên một Gauge histogram hoặc một metric duration không tích lũy, và không giả định histogram có mọi bucket trừ khi đã kiểm tra endpoint.

### Native histogram

Với **native histogram Counter** được hệ thống xuất và Prometheus lưu dưới dạng native histogram samples, <code>increase()</code>/<code>rate()</code> hoạt động trên các thành phần histogram phù hợp với semantics Counter.

Ví dụ khi metric <code>http_request_duration_seconds</code> **thật sự là native histogram**:

~~~promql
# Số observations tăng trong 5 phút từ native histogram.
histogram_count(
  increase(http_request_duration_seconds[5m])
)

# p95 từ native histogram counter rates, nếu dữ liệu và tính năng hỗ trợ.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Không dùng ví dụ native histogram nếu metric trên môi trường bạn chỉ là classic histogram family. Khi một range vector trộn float samples với native histogram samples, Prometheus có thể **bỏ series đó khỏi kết quả <code>rate/increase</code> và trả annotation cảnh báo**. Sau nâng cấp client/exporter hoặc chuyển định dạng lưu trữ, cần kiểm tra warnings và output thực tế.

## 15. Grafana: số thay đổi của cả dashboard hay đường tăng trượt?

Một Grafana dashboard có time picker **Last 6 hours**. Hai kiểu panel có câu hỏi rất khác nhau.

### Panel time series: tốc độ thay đổi qua 6 giờ

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
~~~

<code>$__rate_interval</code> là **biến của Grafana Prometheus datasource**, không phải cú pháp PromQL hợp lệ khi dán nguyên xi vào Prometheus expression browser. Grafana thay nó bằng cửa sổ đủ dài dựa trên scrape interval/độ phân giải hiển thị. Cần cấu hình **scrape interval thực tế** của datasource; đặt sai 15s khi job scrape mỗi 60s có thể khiến Grafana chọn window quá ngắn.

Trong một panel time series, <code>increase(metric[5m])</code> thường tạo một đường **mức tăng trên cửa sổ 5 phút trượt** tại mỗi điểm. Nếu step nhỏ hơn 5 phút, các cửa sổ chồng lấp: **không cộng tất cả điểm của đường đó** rồi gọi là tổng số requests trong 6 giờ.

### Panel Stat: mức tăng trên toàn dashboard time range

~~~promql
# Grafana nội suy $__range thành 6h, 24h, ... theo time picker.
sum(
  increase(http_requests_total{
    environment="prod"
  }[$__range])
)
~~~

Để panel chỉ hiển thị **một con số cho toàn khoảng đã chọn**, dùng truy vấn ở **thời điểm cuối** của dashboard (Instant query hoặc phương thức tính điểm cuối được kiểm chứng), thay vì cộng hàng trăm kết quả từ các cửa sổ trượt.

<code>$__range</code> là thời lượng dashboard được nội suy thành literal PromQL như <code>6h</code>. Nếu nó được sử dụng trên **một time-series panel** chạy nhiều evaluation timestamps, mỗi điểm lại nhìn về <code>6h</code> trước timestamp tương ứng; đó **không phải** việc chia đều dashboard thành các bucket không chồng lấp.

## 16. HTTP query và query_range: khi nào dùng?

### Instant query: tăng bao nhiêu trong cửa sổ kết thúc tại hiện tại?

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))'
~~~

HTTP endpoint <code>/api/v1/query</code> đánh giá biểu thức **một lần**, mặc định tại thời điểm hiện tại nếu không gửi <code>time</code>. Cửa sổ <code>[5m]</code> ở đây chỉ là khoảng lấy raw samples cho lần đánh giá đó.

### Range query: vẽ mức tăng 5 phút trượt theo thời gian

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))' --data-urlencode 'start=2026-12-06T12:00:00Z' --data-urlencode 'end=2026-12-06T13:00:00Z' --data-urlencode 'step=60s'
~~~

Ở mỗi mốc <code>t</code> cách nhau một phút, query range đánh giá lại **toàn biểu thức**, và <code>[5m]</code> dịch theo <code>t</code>. Chúng ta có thể nhận 61 điểm nếu các mốc khớp lưới và có dữ liệu. Timestamps là **minh họa**; khi thực hành phải chọn range thực sự nằm trong retention của Prometheus đang chạy.

**Không** thay <code>increase(metric[5m])</code> bằng <code>increase(metric)</code>: <code>increase</code> đòi hỏi input là range vector, không nhận một instant-vector selector trần.

## 17. Recording rules: lưu tốc độ/giây thay vì gắn chặt vào cửa sổ tăng

Theo khuyến nghị Prometheus, trong **recording rules** nên ưu tiên <code>rate</code>, bởi giá trị được lưu có đơn vị **mỗi giây**, cho phép người tiêu thụ hiểu và quy đổi nhất quán.

Ví dụ:

~~~yaml
groups:
  - name: api-request-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service,environment) (
            rate(http_requests_total{
              environment="prod"
            }[5m])
          )
~~~

Metric recording rule này có đơn vị **requests/giây** được tính trên một cửa sổ 5 phút. Nếu muốn hiển thị mức tăng tương ứng trong 5 phút:

~~~promql
service:http_requests:rate5m{environment="prod"} * 300
~~~

Đây là **quy đổi mức tăng của cùng cửa sổ gốc 5 phút** tại thời điểm rule được đánh giá, **không** phải tăng thực tế của metric recording rule qua 5 phút. Không dùng <code>increase(service:http_requests:rate5m[5m])</code>: series recording rule đã là Gauge đại diện cho **tốc độ**, có thể giảm và không phải Counter.

### Vì sao recording rule không dùng <code>increase(...[5m])</code> theo mặc định?

Vì mức tăng phụ thuộc độ dài cửa sổ: <code>increase(...[1h])</code> và <code>increase(...[5m])</code> có thang giá trị khác nhau. Recording rules theo rate/giây giúp consumer có đơn vị rõ, nhất quán và dễ so giữa các services. Bạn vẫn có thể dùng increase khi câu hỏi nghiệp vụ rõ ràng cần mức tăng trên một cửa sổ xác định, nhưng không biến đó thành “chuẩn tốc độ” cho mọi dashboard.

## 18. Alerting rules: đơn vị ngưỡng và lưu lượng thấp

### Alert A — Tốc độ lỗi quá cao

~~~yaml
groups:
  - name: api-errors
    rules:
      - alert: ApiErrorRateHigh
        expr: |
          sum by (service,environment) (
            rate(http_requests_total{
              environment="prod",code=~"5.."
            }[5m])
          ) > 2
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ HTTP 5xx cao ở {{ $labels.service }}"
          description: "Lỗi > 2 request/giây kéo dài 10 phút; kiểm tra dependency."
~~~

Ngưỡng 2 **request/giây**, chứ không phải 2 lỗi **trong 5 phút**. Nếu muốn viết cùng ngưỡng bằng increase trên 5 phút, phải đổi đơn vị:

~~~promql
# Tương ứng khoảng > 600 lỗi/5 phút (2 req/s × 300s).
sum by (service,environment) (
  increase(http_requests_total{
    environment="prod",code=~"5.."
  }[5m])
) > 600
~~~

Thang đo khác nhưng hướng cảnh báo giống nhau trong ví dụ cùng cửa sổ/selector, với sự khác biệt số học và ngoại suy nhỏ có thể xuất hiện theo engine. Các con số là **minh họa**, không phải SLO mặc định cho production.

### Alert B — Không có order mới khi kỳ vọng vẫn có

~~~yaml
groups:
  - name: checkout-orders
    rules:
      - alert: CheckoutOrdersUnexpectedlyStopped
        expr: |
          sum by (service,environment) (
            increase(checkout_orders_created_total{
              environment="prod"
            }[15m])
          ) < 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Số đơn mới thấp bất thường ở {{ $labels.service }}"
          description: "Kiểm tra traffic, lịch kinh doanh, scrape health và order flow."
~~~

Alert này **chỉ phù hợp khi business xác nhận hệ thống phải có đơn đều đặn**. Tại đêm khuya, ngày lễ hay trên hệ thống có traffic không đều, số order bằng 0 trong 15 phút có thể hoàn toàn bình thường. Với nhiều instance, aggregate trước khi so ngưỡng để tránh alert từng pod không có order.

Đặc biệt, biểu thức <code>sum(increase(...)) < 1</code> **không tự firing khi mọi series vắng mặt**. Kết quả là empty vector, không phải số 0. Cần thêm giám sát target availability/absence hoặc một nguồn thông tin về kỳ vọng traffic, ví dụ:

~~~promql
# Target đang được scrape nhưng scrape thất bại.
up{job="checkout"} == 0

# Không còn series up nào của job checkout trong query hiện tại.
absent(up{job="checkout"})
~~~

<code>absent(up{job="checkout"})</code> chỉ phát hiện **toàn bộ job không có target up**, không phát hiện một replica trong nhiều replica biến mất nếu vẫn còn target khác. Khi cần phát hiện mất một phần, cần inventory/expected replica count.

## 19. Chẩn đoán khi <code>increase()</code> cho kết quả “lạ”

| Hiện tượng | Khả năng thường gặp | Kiểm tra và khắc phục |
|---|---|---|
| <code>increase()</code> trả 3.4 cho số lần sự kiện | Extrapolation tại biên cửa sổ | Giữ nguyên ước lượng; xem raw samples/timestamps; đừng làm tròn để đối soát |
| <code>increase()</code> trả rỗng | Ít hơn 2 samples hợp lệ, series chưa xuất hiện, lỗi nhãn hoặc target stale | Kiểm tra range selector, <code>up</code>, scrape interval, target |
| <code>increase()</code> nhỏ hơn số đếm từ DB | Missed scrapes/restart/metric đếm sự kiện khác/hạn chế ngoại suy | Đối chiếu semantics, samples, log/exporter và transaction boundary |
| Giá trị cao sau pod restart | Counter reset hoặc instrumentation có lỗi | Kiểm tra <code>resets()</code>, raw Counter, per-instance rate |
| Giá trị thấp khi đang không có traffic | Counter không tăng, cửa sổ không có sự kiện | Xác nhận traffic, raw counter, zero vs absent |
| Cửa sổ <code>[1m]</code> cho no data | Scrape mỗi 60s hoặc bị missed scrapes | Dùng window đủ dài, xem Last Error |
| Dùng <code>increase(gauge[5m])</code> cho số việc đang chạy | Gauge giảm bị hiểu nhầm là Counter reset | Đổi sang <code>delta()</code> hoặc đọc Gauge trực tiếp |
| Grafana đường tăng 5 phút có tổng quá lớn khi cộng các điểm | Các cửa sổ trượt chồng lấp | Không sum datapoints; dùng instant query với toàn dashboard range |
| <code>sum(increase())</code> khác bảng BI | Time-series extrapolation vs dữ liệu giao dịch tuyệt đối | BI/ledger làm nguồn dữ liệu đối soát |
| Metric xuất hiện dưới nhiều tên sau thay đổi instrumentation | Đổi label/name/metric type hoặc registry version | Kiểm tra raw endpoint, TSDB labels, recording rule migration |
| Error ratio <code>NaN</code> hoặc rỗng | Mẫu số bằng 0 hoặc không tồn tại | Phân biệt zero traffic và absent; xử lý bằng chính sách rõ |
| Tăng step làm đồ thị nhìn khác | Số evaluation timestamps ít đi, cửa sổ trượt tại các mốc khác | So cùng timestamp, cùng window và selector |

### Quy trình 8 bước

1. **Xác nhận loại metric.** Đây có thật sự là Counter/Counter histogram không? Nếu có thể giảm tự nhiên, dừng và đổi hàm.
2. **Kiểm tra đúng job, instance và labels.** Nhìn raw metric trong expression browser hoặc endpoint exporter; đừng dùng selector gộp cả staging với prod.
3. **Đọc raw samples theo thời gian.** Dùng <code>metric[window]</code> trong instant query để đối chiếu các mốc, hoặc query range raw Counter với step phù hợp (cần phân biệt raw samples và points được evaluation).
4. **Kiểm tra scrape health.** <code>up</code>, <code>scrape_duration_seconds</code>, Last Error, missing scrapes và staleness.
5. **So increase với rate cùng window.** Quy đổi bằng số giây, ví dụ 5m → 300s; khác lớn có thể do đang so hai query không cùng timestamp/selector.
6. **Kiểm tra reset.** Query <code>resets(counter[window])</code>, xem lifecycle pod, exporter restart và nhãn instance.
7. **Kiểm tra aggregation.** Đảm bảo tính rate/increase per-series **trước** sum, và nhãn service/environment/region theo cùng contract.
8. **Xác minh đơn vị và mục tiêu nghiệp vụ.** Nếu cần số giao dịch có thể đối soát, dùng nguồn dữ liệu giao dịch thay vì metrics extrapolated.

## 20. Lab: đối chiếu <code>increase</code> và <code>rate</code> trên Prometheus thật

Lab giả định Prometheus truy cập qua <code>http://localhost:9090</code>. Chọn một Counter có dữ liệu thật của môi trường, ví dụ <code>http_requests_total{job="api"}</code>. Nếu job/metric này không tồn tại, hãy thay bằng Counter khác từ exporter mà bạn quản lý; không cố suy kết luận từ truy vấn rỗng.

### Phần A — Tìm nguồn Counter đáng tin

~~~bash
# Kiểm tra Prometheus sẵn sàng.
curl -fsS 'http://localhost:9090/-/ready'

# Kiểm tra target hiện tại.
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Trên Prometheus UI, tìm tên Counter có hậu tố <code>_total</code> xuất ở <code>/metrics</code>; kiểm tra kiểu <code>TYPE ... counter</code> nếu exporter xuất thông tin TYPE, và đừng chỉ suy luận từ tên. Một số metric được biểu diễn bằng native histogram Counter với tên/kiểu khác.

### Phần B — So ba biểu thức tại cùng thời điểm

~~~promql
# 1. Counter raw hiện tại, dùng để quan sát xu hướng và reset.
http_requests_total{job="api"}

# 2. Tốc độ tăng mỗi giây trong 5 phút.
rate(http_requests_total{job="api"}[5m])

# 3. Mức tăng trong toàn bộ 5 phút.
increase(http_requests_total{job="api"}[5m])

# 4. Tốc độ quy đổi về mức tăng.
rate(http_requests_total{job="api"}[5m]) * 300
~~~

Thực hiện **cùng evaluation timestamp** (ví dụ trong giao diện dùng một mốc thời gian cố định, hoặc qua API <code>time</code>). So mỗi series theo cùng <code>job/instance/labels</code>. Dự kiến giá trị 3 và 4 tương ứng, còn giá trị 2 thấp hơn giá trị 3 theo hệ số thời gian.

### Phần C — Dùng HTTP API để tránh nhầm timestamp

~~~bash
# Thay thời điểm bằng mốc thực sự có dữ liệu trong TSDB của bạn.
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' --data-urlencode 'time=2026-12-06T12:05:00Z'

curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=increase(http_requests_total{job="api"}[5m])' --data-urlencode 'time=2026-12-06T12:05:00Z'
~~~

Không phải dùng timestamps cố định này nếu môi trường chưa chạy vào lúc đó; đây chỉ là cách minh họa **hai request phải đánh giá cùng <code>time</code>**.

### Phần D — Tạo biểu đồ tăng trượt

~~~bash
# Ví dụ biểu đồ 30 phút với mỗi điểm là increase trên cửa sổ 5 phút.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum(increase(http_requests_total{job="api"}[5m]))' --data-urlencode 'start=2026-12-06T12:00:00Z' --data-urlencode 'end=2026-12-06T12:30:00Z' --data-urlencode 'step=60s'
~~~

Với đủ dữ liệu, biểu đồ có **31 evaluation timestamps**. Mỗi điểm là mức tăng 5 phút **được tính lại** tại timestamp đó; không được cộng 31 giá trị để tuyên bố số request toàn 30 phút vì cửa sổ chồng lấp.

### Phần E — Thay đổi duy nhất một yếu tố

1. Giữ cùng thời gian và selector, đổi <code>[5m]</code> sang <code>[15m]</code>; quan sát kết quả mượt hơn và quy đổi <code>rate * 900</code>.
2. Giữ <code>[5m]</code>, đổi HTTP <code>step=60s</code> sang <code>step=120s</code>; số điểm biểu đồ giảm nhưng mỗi cửa sổ vẫn dài 5 phút.
3. Kiểm tra <code>resets(http_requests_total[1h])</code> để nhận diện một instance restart trong 1 giờ.
4. Chọn một Counter ít sự kiện; xem <code>increase(...[1m])</code> có thể rỗng hoặc dao động, rồi dùng <code>[30m]</code> để so.
5. Nếu có nhiều instances, so <code>sum(increase(...[5m]))</code> với <code>sum(rate(...[5m])) * 300</code> tại cùng <code>t</code>.

**Tiêu chí PASS:** người học giải thích được đơn vị của cả hai truy vấn, số giây của cửa sổ, nguyên nhân số lẻ và lý do không cộng các điểm tăng trượt. Lab chỉ là thao tác **đọc truy vấn**; không cần sửa production config để thử.

## 21. Hiệu năng truy vấn và cardinality

<code>increase()</code> đọc các raw samples trong range vector cho những series khớp selector. Chi phí phụ thuộc:

- **Số series** mà nhãn truy vấn match; label cardinality lớn sẽ gây tải cao.
- **Độ dài cửa sổ** và scrape interval; window dài hơn thường bao gồm nhiều samples hơn.
- **Số evaluation points** khi biểu thức được chạy dưới <code>query_range</code>.
- **Số tầng aggregation/subquery**, sự phân bố chunks trong TSDB/remote read và giới hạn truy vấn.

Ví dụ một job có 50.000 series Counter, scrape 15 giây, xem 30 ngày với <code>step=15s</code> và <code>[1h]</code> là truy vấn rất nặng. Không phải cứ tăng timeout của Prometheus là giải pháp đúng. Cần giảm phạm vi labels, tăng độ phân giải một cách phù hợp với màn hình, cân nhắc recording rules hoặc preaggregation, và khắc phục cardinality từ instrumentation.

### <code>increase()</code> có nặng hơn <code>rate()</code> không?

Hai hàm có semantics gần nhau và dùng cùng các raw samples để xử lý Counter. **Không có lý do mặc định để chọn increase chỉ vì nghĩ nó nhẹ hơn rate**, hay chọn rate chỉ vì tưởng nó đọc ít samples. Lựa chọn chính là **đơn vị, câu hỏi và khả năng tái sử dụng**; hiệu năng thực phụ thuộc query shape, TSDB và engine.

### Recording rule và downsampling

Nếu một biểu thức tính rate cho hàng chục nghìn Counter series được truy vấn thường xuyên, recording rule có thể lưu kết quả tổng hợp theo <code>service,environment</code> mỗi 30–60 giây. Dashboard đọc recording series dễ hơn, đổi lại có chi phí ingest/storage và mất chi tiết của những nhãn đã bỏ. Cân nhắc dữ liệu chi tiết cần cho sự cố trước khi loại nhãn khỏi recording rule.

## 22. Bài tập tự đánh giá có đáp án

### Bài 1 — Đổi đơn vị

<code>rate(requests_total[5m]) = 3.5</code>. <code>increase(requests_total[5m])</code> tương ứng khoảng bao nhiêu và đơn vị gì?

**Đáp án:** <code>3.5 × 300 = 1050</code>, tức mức tăng ước lượng **1050 requests trong 5 phút**.

### Bài 2 — Cửa sổ 1 giờ

<code>rate(bytes_total[1h]) = 2048</code>. Increase tương ứng?

**Đáp án:** <code>2048 × 3600 = 7.372.800 bytes</code> trong một giờ, không phải 2048 requests.

### Bài 3 — Kết quả thập phân

<code>increase(orders_total[5m]) = 2.7</code> có chứng minh exporter phát số đơn hàng thập phân?

**Đáp án:** không. Counter có thể chỉ tăng số nguyên, nhưng <code>increase</code> **ngoại suy** ra toàn cửa sổ, nên trả kết quả không nguyên. Đây là ước lượng, không phải ledger.

### Bài 4 — Pod restart

Counter 100, 110, 5, 20. Có nên lấy <code>20-100</code>?

**Đáp án:** không. Dấu giảm 110→5 là dấu hiệu reset; dùng <code>increase/rate</code> trên range vector để điều chỉnh. Vẫn có thể không biết sự kiện xảy ra giữa hai scrape khi restart.

### Bài 5 — Aggregation

Tính số requests của 10 pods trong 15 phút; thứ tự đúng?

~~~promql
sum by (service) (
  increase(http_requests_total[15m])
)
~~~

**Đáp án:** tính increase từng series trước khi sum để bảo toàn nhận diện reset per-instance.

### Bài 6 — Gauge

<code>queue_depth</code> tăng từ 20 lên 50 rồi giảm về 10 trong một cửa sổ. Dùng <code>increase(queue_depth[5m])</code> có đúng không?

**Đáp án:** không. Queue depth là Gauge, các lần giảm là bình thường; dùng <code>delta</code> nếu hỏi độ chênh, hoặc Gauge/over-time functions nếu hỏi trạng thái/trung bình/đỉnh.

### Bài 7 — No data

<code>increase(new_counter_total[1m])</code> trả rỗng, còn <code>up=1</code>. Có chắc không có events?

**Đáp án:** không. Có thể metric mới chỉ có 1 sample, không được đăng ký sẵn hoặc có rất ít dữ liệu trong cửa sổ. Xem raw metric, scrape health và chọn window đủ samples.

### Bài 8 — Grafana

Dashboard Last 6h dùng <code>increase(requests_total[5m])</code> mỗi phút; có được cộng các datapoints để tính tổng 6h?

**Đáp án:** không, do các cửa sổ 5 phút chồng lấp. Dùng một instant query ở cuối với <code>increase(requests_total[6h])</code> để lấy mức tăng ước lượng toàn phạm vi.

### Bài 9 — Recording rule

Giữa <code>record: ...:increase5m</code> và <code>record: ...:rate5m</code>, ưu tiên gì cho recording rule tái sử dụng?

**Đáp án:** ưu tiên rate theo giây, đúng khuyến nghị Prometheus; quy đổi <code>* 300</code> nếu cần mức tăng của cửa sổ 5 phút.

### Bài 10 — Alert với ngưỡng

Ngưỡng <code>rate(errors_total[5m]) > 1</code> nghĩa là gì? Viết lại theo increase cùng cửa sổ.

**Đáp án:** hơn **1 error/giây trung bình trong 5 phút**, tương đương khoảng <code>increase(errors_total[5m]) > 300</code> errors/5 phút.

### Bài 11 — HTTP query range

HTTP query range 1 giờ, step 1 phút, biểu thức <code>increase(requests_total[10m])</code>. Mỗi điểm là tổng requests của cả 1 giờ?

**Đáp án:** không. Mỗi điểm chỉ đại diện **mức tăng trên 10 phút kết thúc tại timestamp của điểm**. Range query quyết định nhiều thời điểm đánh giá; selector <code>[10m]</code> quyết định mỗi cửa sổ.

### Bài 12 — Native histogram

Một series histogram chuyển từ float samples sang native histogram samples giữa cửa sổ; có thể mặc định tin <code>increase</code> sẽ hợp nhất chúng thành một mẫu histogram?

**Đáp án:** không. Khi một phần tử range chứa cả float và histogram samples, hàm có thể loại phần tử khỏi kết quả kèm cảnh báo. Cần kiểm tra migration, warnings và cấu hình xuất histogram.

## 23. Checklist triển khai và tài liệu tham khảo

Trước khi dùng <code>increase()</code> trong dashboard hoặc alert production, hãy rà soát:

| Câu hỏi | Tiêu chí đạt |
|---|---|
| Metric có đúng semantics Counter? | Chỉ tăng, trừ khi reset hoặc restart; không phải Gauge |
| Đã ghi rõ sự kiện/counter unit? | Requests, orders, bytes, CPU seconds... không nhập nhằng |
| Window có đủ samples? | Ít nhất hai raw samples, tốt nhất có dư địa cho missing scrapes |
| Có kiểm tra reset và lifecycle pods? | <code>resets()</code>, per-instance series và deploy lịch sử |
| Đã hiểu extrapolation? | Chấp nhận fractional outputs, không coi metrics là ledger |
| Cần mức tăng hay tốc độ? | <code>increase</code> cho tăng theo window; <code>rate</code> cho /giây |
| Aggregation đúng thứ tự? | <code>sum(increase(...))</code> hoặc <code>sum(rate(...))</code> |
| Phạm vi labels phù hợp? | Không gộp prod/staging/tenant khi không có chủ đích |
| Dashboard có cửa sổ trượt? | Không cộng các points <code>increase[window]</code> chồng lấp |
| Missing data và low traffic được xử lý? | Phân biệt 0 với absent/no samples |
| Recording rule theo đơn vị ổn định? | Ưu tiên <code>rate</code>, ghi tên <code>:rate5m</code> rõ |
| Query cost được kiểm soát? | Lọc labels, step/window hợp lý, cardinality có giới hạn |

### Tài liệu chính thức

- [Prometheus — Query functions: increase, rate, irate, delta, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/): mô tả reset compensation, extrapolation, liên hệ <code>increase</code>/<code>rate</code>, native histograms và khuyến nghị dùng rate trong recording rules.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, evaluation timestamps, lookback và modifiers.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code>, start/end/step.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precompute expressions theo evaluation interval.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, labels và annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): count/sum/bucket và tính phân vị.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): chọn đơn vị cơ sở, tên Counter và cardinality.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): ý nghĩa <code>$__rate_interval</code>, <code>$__range</code> và scrape interval datasource.

**Kết luận:** <code>increase(counter[window])</code> trả về **mức tăng ước lượng của Counter trên toàn cửa sổ**, còn <code>rate(counter[window])</code> trả **tốc độ tăng trung bình mỗi giây**. Chúng liên hệ qua **số giây của cửa sổ**, cùng xử lý reset và ngoại suy tại ranh giới; vì vậy increase có thể là số thập phân. Hãy chọn đúng loại metric, chọn cửa sổ đủ dữ liệu, tính theo từng series **trước khi aggregate**, và tách biệt cửa sổ PromQL với phạm vi đồ thị. Với recording/alerting rules nên ưu tiên tốc độ theo giây khi đó là đơn vị phù hợp; với số giao dịch phải đối soát tuyệt đối, dùng hệ thống ghi nhận nghiệp vụ thay vì biến ước lượng TSDB thành số liệu kế toán.
