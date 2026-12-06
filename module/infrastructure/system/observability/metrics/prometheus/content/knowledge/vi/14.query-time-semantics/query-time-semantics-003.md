# Khoảng thời gian, mốc đánh giá và quy tắc chọn mẫu ở biên cửa sổ

## Mục tiêu bài học

Hai truy vấn dùng cùng một metric và cùng cửa sổ `[5m]` vẫn có thể trả kết quả khác nhau chỉ vì **mốc đánh giá lệch vài giây**. Một sample có timestamp đúng bằng **biên trái** có thể bị loại, trong khi sample đúng bằng **biên phải** được giữ. Một giá trị trông như mới trên Grafana cũng có thể là sample cũ được Prometheus tìm lại trong khoảng lookback. Những chi tiết này quyết định độ đúng của `rate()`, `increase()`, cảnh báo và dashboard.

Bài thuộc chương **Thời gian truy vấn** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, nơi kết nối dữ liệu chuỗi thời gian được scrape, khám phá target và relabeling với PromQL, recording/alerting rules, TSDB và Grafana. Trọng tâm không phải cú pháp PromQL nói chung mà là **chính xác thời điểm nào được đánh giá và sample nào được chọn**.

Sau bài học, bạn có thể:

1. Phân biệt thời điểm scrape, timestamp của sample, mốc đánh giá `T`, cửa sổ `[d]` và bước hiển thị `step`.
2. Giải thích quy tắc cửa sổ `(T−d, T]` trong Prometheus 3.x và dự đoán sample nào nằm trong/ngoài cửa sổ.
3. Phân biệt instant selector có **lookback**, range selector, HTTP instant query, HTTP range query và subquery.
4. Phân tích staleness, missing data và sample ở biên khi target biến mất hoặc scrape bị lỗi.
5. Giải thích tại sao `rate()` và `increase()` không luôn là phép trừ hai điểm chia đúng độ dài cửa sổ.
6. Dùng `offset`, `@`, `start()/end()` và subquery mà không đánh tráo mốc thời gian.
7. Viết truy vấn kiểm chứng bằng `count_over_time`, `timestamp`, `time()` và API; thiết kế cửa sổ hợp lý cho Grafana/rules.

> **Phạm vi phiên bản:** Quy tắc biên trái mở, biên phải đóng trong bài được đối chiếu với **Prometheus 3.x**, cụ thể tài liệu 3.16 và hướng dẫn migration 3.0. Prometheus 2.x từng có hành vi biên khác tại timestamp trùng biên trái; khi so sánh lịch sử, phải xác nhận phiên bản query engine đang dùng.

## 1. Năm khái niệm thời gian rất dễ nhầm

Một hệ thống Prometheus có nhiều trục thời gian cùng tồn tại.

| Khái niệm | Ký hiệu/ví dụ | Ý nghĩa |
|---|---|---|
| **Scrape interval** | `15s` | Khoảng thời gian Prometheus lên lịch lấy metrics từ target |
| **Sample timestamp** | `12:04:45.000Z` | Thời điểm gắn với giá trị được lưu trong TSDB |
| **Evaluation timestamp** | `T = 12:05:00Z` | Mốc thời gian PromQL được yêu cầu tính kết quả |
| **Selector range** | `metric[5m]` | Cửa sổ dữ liệu tương đối với mốc đánh giá của selector |
| **Query range step** | `step=30s` | Khoảng cách giữa các lần đánh giá root expression khi vẽ đồ thị |

Hai thời gian khác nhau đặc biệt quan trọng:

- **Sample timestamp:** đi cùng quan sát. Thông thường Prometheus gắn timestamp lúc scrape; một số nguồn có thể xuất explicit timestamps theo giao thức/cấu hình.
- **Evaluation timestamp T:** do HTTP API, Grafana, biểu thức con hoặc rule scheduler quyết định. Một instant query tại 12:05:07 có thể chọn sample được scrape lúc 12:05:00; hai mốc **không bắt buộc trùng nhau**.

`scrape_interval` không phải `step`. Bạn có thể scrape mỗi 15 giây nhưng Grafana query mỗi 60 giây, hoặc scrape mỗi 30 giây nhưng vẽ step 5 giây. Step nhỏ hơn interval thường tạo nhiều điểm đánh giá dùng lại cùng một sample gần nhất; nó **không khiến Prometheus tự scrape thêm dữ liệu**.

### 1.1. Một timeline để dùng xuyên suốt bài học

Giả sử một counter có một sample đúng từng phút, tất cả theo UTC:

| Sample timestamp | Giá trị `demo_requests_total` |
|---|---:|
| 12:00:00 | 100 |
| 12:01:00 | 110 |
| 12:02:00 | 130 |
| 12:03:00 | 135 |
| 12:04:00 | 150 |
| 12:05:00 | 160 |
| 12:06:00 | 175 |

Các giá trị chỉ là **dữ liệu minh họa**, không phải series được tạo sẵn trên Prometheus của người đọc. Chúng giúp tính tay phần được chọn; giá trị của `rate()`/`increase()` còn phụ thuộc thuật toán nội suy/ngoại suy.

~~~mermaid
flowchart LR
    A["12:00<br/>100"] --> B["12:01<br/>110"]
    B --> C["12:02<br/>130"]
    C --> D["12:03<br/>135"]
    D --> E["12:04<br/>150"]
    E --> F["12:05<br/>160"]
    F --> G["12:06<br/>175"]
~~~

Trong sơ đồ trên, các nhãn thời gian là mốc sample; đường nối chỉ minh họa thứ tự quan sát, **không hàm ý Prometheus tự nội suy một đường liên tục giữa các sample**.

## 2. Range selector: biên trái mở, biên phải đóng

Với biểu thức:

~~~promql
demo_requests_total[5m]
~~~

được đánh giá tại mốc `T`, Prometheus 3.x chọn những sample có timestamp `t` thỏa mãn:

\[
T-5\,\mathrm{phút} \;<\; t \;\leq\; T
\]

Tổng quát:

\[
\boxed{\text{Range}(T,d)=(T-d,\;T]}
\]

- **Tại đúng `T−d`:** sample **không được chọn**.
- **Sau `T−d` một lượng nhỏ:** sample **có thể được chọn**.
- **Tại đúng `T`:** sample **được chọn**.
- **Sau `T`:** sample **không được chọn** cho selector đó.

### 2.1. Bảng biên có thể tính bằng tay

Dùng bảng mẫu ở phần 1:

| Mốc đánh giá | Cửa sổ `[5m]` | Sample được chọn | Số sample |
|---|---|---|---:|
| `T=12:05:00` | `(12:00:00, 12:05:00]` | 12:01, 12:02, 12:03, 12:04, 12:05 | **5** |
| `T=12:05:30` | `(12:00:30, 12:05:30]` | 12:01, 12:02, 12:03, 12:04, 12:05 | **5** |
| `T=12:06:00` | `(12:01:00, 12:06:00]` | 12:02, 12:03, 12:04, 12:05, 12:06 | **5** |
| `T=12:00:00` | `(11:55:00, 12:00:00]` | Chỉ 12:00 trong bộ dữ liệu minh họa | **1** |

Ở `T=12:05:00`, sample đúng **12:00:00** bị loại mặc dù cách T đúng 5 phút. Đây là nguyên nhân nhiều người tưởng rằng `[5m]` “lấy cả sáu mẫu từ 12:00 đến 12:05” nhưng kết quả trong Prometheus 3.x chỉ còn **năm mẫu**.

### 2.2. Phân biệt khoảng nhìn trên biểu đồ với range selector

Nếu Grafana đang xem từ 12:00 đến 12:05, điều đó không có nghĩa selector `metric[5m]` của mọi điểm đều đọc cùng đoạn 12:00–12:05.

Ví dụ một query_range có các mốc:

~~~text
T0 = 12:00, T1 = 12:01, ... , T5 = 12:05
~~~

Tại `T1=12:01`, `metric[5m]` đọc `(11:56,12:01]`. Tại `T5=12:05`, nó đọc `(12:00,12:05]`. Mỗi điểm trên đồ thị là **một lần đánh giá riêng**.

### 2.3. Thay đổi quan trọng từ Prometheus 2.x lên 3.x

Hướng dẫn migration Prometheus 3.0 ghi rõ: **range selectors và lookback** nay dùng cửa sổ **mở trái, đóng phải**; trước đây là **đóng cả hai đầu**.

Trong phiên bản cũ, khi các sample cách nhau 1 phút và trùng chính xác với các biên của `[5m]`, một query có thể nhận **sáu** sample. Trong 3.x, sample tại biên trái bị loại nên nhận **năm** sample trong trường hợp đều đặn tương ứng.

Ảnh hưởng thường dễ thấy ở **subqueries** vì mốc subquery và độ phân giải dễ đồng bộ chính xác. Không nên coi khác biệt số sample này là mất dữ liệu TSDB; nhiều khi đó là **đổi quy tắc chọn mẫu của query engine**.

### 2.4. Cửa sổ khác số sample

Nếu scrape mỗi 15 giây, trong một cửa sổ 5 phút của chuỗi ổn định có thể có khoảng **20 sample**. Nhưng đó không phải cam kết cố định:

- Scrape timeout/thất bại tạo khoảng trống.
- Exporter có explicit timestamp hoặc độ trễ ingest.
- Target được phát hiện muộn hoặc biến mất.
- Một series bắt đầu xuất hiện sau khi ứng dụng phục vụ request đầu tiên.
- Subquery resolution và sample timestamp không đồng bộ nhau.

Vì vậy, **không** định nghĩa `[5m]` là “luôn lấy 20 sample” hay “luôn lấy 21 sample”. Nó là **điều kiện trên timestamp**, không phải một toán tử lấy `N` phần tử.

## 3. Instant selector: lấy một sample nhờ lookback

Khác với range selector, một **instant vector selector** như:

~~~promql
demo_requests_total
~~~

chỉ trả **một sample cho mỗi series** tại mốc đánh giá về mặt ngữ nghĩa. Nhưng sample đó có thể **được scrape trước T**. Prometheus thường tìm **sample mới nhất tại hoặc trước T**, miễn sample còn nằm trong **lookback delta** và series chưa bị đánh dấu stale.

Lookback mặc định là **5 phút**; có thể đổi bằng flag `--query.lookback-delta` hoặc tham số `lookback_delta` cho từng query API.

Ví dụ tại `T=12:05:30`, từ bảng mẫu của phần 1:

~~~text
Sample được chọn: 12:05:00, giá trị 160
Evaluation timestamp: 12:05:30
Tuổi mẫu tại T: 30 giây
~~~

Không có sample tại 12:05:30, nhưng instant selector vẫn có thể trả giá trị 160. Đây là hành vi có chủ đích để các series có scrape lệch thời điểm vẫn tổng hợp được trong cùng một mốc T.

### 3.1. Biên lookback trong Prometheus 3.x

Nếu lookback delta là `5m`, sample tại **đúng `T−5m`** bị loại theo quy tắc mở trái, đóng phải. Ví dụ chỉ có một sample lúc 12:00:00:

| T | Tuổi sample 12:00:00 | Có thể chọn qua lookback 5m? |
|---|---:|---|
| 12:04:59 | 4m59s | Có, nếu không có stale marker/lý do loại khác |
| 12:05:00 | Đúng 5m | **Không** |
| 12:05:01 | 5m01s | Không |

Không nên tăng lookback để “ép dữ liệu hiện mãi” khi nguồn đã lỗi. Lookback quá dài dễ làm dashboard giữ các giá trị cũ trông như hiện tại và có thể khiến alerts dựa trên gauge không phản ánh telemetry mới.

### 3.2. time() và timestamp() trả lời hai câu hỏi khác nhau

~~~promql
time()
~~~

Trả **Unix timestamp của mốc đánh giá T** dưới dạng scalar. Với truy vấn range API, `time()` thay đổi theo từng bước đánh giá.

~~~promql
timestamp(demo_requests_total)
~~~

Trả timestamp của sample được selector chọn (giá trị số Unix seconds, theo từng label set), **không chỉ đơn giản là T**. Nếu sample mới nhất được chọn tại 12:05:00 và T=12:05:30 thì `timestamp(...)` phản ánh 12:05:00.

Để hiển thị độ tuổi sample mà instant selector đang dùng:

~~~promql
time() - timestamp(demo_requests_total)
~~~

Kết quả bằng **giây**. Cần lưu ý đây là **tuổi timestamp của sample trong TSDB**, không nhất thiết là tuổi nội dung tại nguồn nếu exporter trả lại cache cũ mà vẫn gắn timestamp scrape mới.

### 3.3. Ngày giờ, múi giờ và đơn vị

- Prometheus API chấp nhận RFC3339 (ví dụ `2026-12-06T12:05:00Z`) hoặc Unix timestamp bằng **giây**.
- Số timestamp trong PromQL như từ `time()`, `timestamp()` cũng dùng **Unix seconds**.
- Trên Grafana, mốc thời gian có thể được **hiển thị theo timezone người xem**, nhưng phép chọn sample của Prometheus dựa trên timestamp thực, không phụ thuộc cách hiển thị.
- `5m` trong PromQL là **300 giây**, `1h` là **3600 giây**, `1d` là **24 giờ**; đừng nhầm một ngày dài 24h với “một ngày lịch” có thể biến đổi ở một số timezone do DST.

Để debug các mốc nằm đúng biên, ưu tiên ghi timestamp **UTC có hậu tố Z** và cùng một biểu thức tại đúng mốc T, thay vì so sánh bằng ảnh chụp màn hình ở hai múi giờ khác nhau.

## 4. Staleness: vì sao sample còn trong TSDB nhưng instant query không thấy?

Prometheus có cơ chế đánh dấu một series **stale** nếu metric đã xuất hiện rồi không còn được target trả về, hoặc target bị loại khỏi discovery. Sau mốc stale, instant selector **không trả lại sample cũ** như một giá trị hiện tại.

Ví dụ:

~~~text
12:03:00  queue_depth{queue="payments"} = 8
12:04:00  queue_depth{queue="payments"} = 9
12:04:45  series được Prometheus đánh dấu stale
12:05:00  instant query queue_depth{queue="payments"} → không có phần tử
~~~

Mốc stale ở ví dụ là **minh họa logic**, không bảo đảm Prometheus tạo stale marker chính xác 45 giây sau sample cuối trong mọi điều kiện.

### 4.1. Không có series, giá trị 0 và NaN là ba chuyện khác nhau

| Trạng thái | Instant query nhìn thấy gì? | Ý nghĩa |
|---|---|---|
| Một sample bằng `0` | Có phần tử vector, giá trị 0 | Một giá trị được quan sát bằng 0 |
| Không tìm được sample hợp lệ | Vector rỗng với series đó | Metric chưa có, mất hoặc quá hạn lookback |
| Series đã stale | Không lấy sample trước stale marker làm “mới nhất” | Metric/target đã ngừng xuất hiện theo cơ chế staleness |
| Sample số học là `NaN` | Sample có giá trị NaN khi phù hợp | Dữ liệu không xác định; không đồng nghĩa absent |
| `up=0` của target | Series `up` tồn tại và bằng 0 | Scrape target đang được biết đến bị lỗi |

Một dashboard “đổ tất cả no-data thành 0” có thể làm mất cảnh báo. Ví dụ mất metric về queue không chứng minh queue thật đã rỗng.

### 4.2. Range selector và stale marker

Range selectors dùng trong các hàm `*_over_time` thường **bỏ qua stale markers** và vẫn có thể đọc các sample thực trước marker nếu chúng còn nằm trong cửa sổ. Vì thế có thể xuất hiện:

- `queue_depth` (instant selector) không trả phần tử tại T vì series đã stale.
- `last_over_time(queue_depth[5m])` vẫn trả một **giá trị cũ** nằm trong 5 phút trước T.

Đây không phải mâu thuẫn: hai biểu thức có **quy tắc chọn dữ liệu khác nhau**. `last_over_time` lấy sample cuối trong cửa sổ range, không phải lệnh đảm bảo nguồn đã hoạt động ở T. Khi dùng để dựng cảnh báo, cần giới hạn độ tuổi nguồn hoặc kiểm tra tính hiện diện, không coi nó là bằng chứng freshness.

### 4.3. Exporter đặt timestamp của riêng mình

Một số exporter ghi **explicit timestamps** vào sample; cơ chế staleness của các series kiểu này có thể khác. Theo tài liệu Prometheus, các series ngừng xuất hiện đôi khi giữ giá trị cuối trong khoảng lookback rồi mới biến mất, tùy `track_timestamps_staleness` và cách ingest.

Vì vậy, nếu hai exporter cùng ngừng xuất metric nhưng một dashboard mất series sớm hơn cái còn lại, cần kiểm tra **timestamp do nguồn cung cấp**, cài đặt scrape và staleness, không vội cho rằng PromQL “cộng sai”.

## 5. HTTP instant query và query_range: những mốc đánh giá nào được tạo?

### 5.1. Instant query: đánh giá một mốc T

HTTP API:

~~~text
GET /api/v1/query?query=<PromQL>&time=<timestamp>
~~~

Ví dụ từ môi trường truy cập được Prometheus:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=demo_requests_total' \
  --data-urlencode 'time=2026-12-06T12:05:30Z' \
  http://localhost:9090/api/v1/query
~~~

Prometheus tính biểu thức **một lần tại 12:05:30 UTC**. Khi không truyền `time`, API sử dụng thời gian hiện tại của server lúc xử lý query. Đoạn lệnh chỉ để minh họa: metric `demo_requests_total` **không tồn tại sẵn** trừ khi bạn tự instrument/nạp dữ liệu thử.

### 5.2. query_range: nhiều lần instant query, không phải một range vector gốc

HTTP API:

~~~text
GET /api/v1/query_range?query=<PromQL>&start=<T0>&end=<Tend>&step=<d>
~~~

Trong API, `start` và `end` là **inclusive**: nếu một mốc đánh giá nằm đúng bằng start hoặc end thì nó được đưa vào. Các mốc thực sự được tạo theo `start + k×step` với `k` nguyên không âm và mốc không vượt `end`.

Số mốc trong trường hợp step dương:

\[
N=\left\lfloor\frac{T_{\mathrm{end}}-T_{\mathrm{start}}}{\mathrm{step}}\right\rfloor+1.
\]

Ví dụ:

~~~text
start = 12:00:00
end   = 12:05:00
step  = 2m

Mốc thực sự:
12:00:00, 12:02:00, 12:04:00

Không có mốc 12:05:00 vì không trùng chuỗi start + k×2m.
~~~

`end` là giới hạn bao gồm, nhưng **không ép tạo một mốc cuối** nếu `step` không chia hết khoảng start–end. Đây là chỗ rất dễ nhầm khi so sánh “giá trị tại 12:05” với graph có step 2 phút.

Một ví dụ khác:

~~~text
start = 12:00
end   = 12:05
step  = 1m

Mốc: 12:00, 12:01, 12:02, 12:03, 12:04, 12:05
Tổng: 6 lần đánh giá.
~~~

Cả sáu lần đều dùng **cùng biểu thức PromQL**, nhưng mỗi lần lấy mẫu theo `T` riêng.

### 5.3. Query range có nhiều điểm khác với range vector

| Thứ bạn nhìn thấy | Cơ chế | Ví dụ |
|---|---|---|
| **Instant vector selector** | Chọn một sample/series nhờ lookback tại T | `up{job="api"}` |
| **Range vector selector** | Chọn các sample/series trong `(T−d,T]` | `up{job="api"}[5m]` |
| **Range query API** | Tạo nhiều T và tính root expression mỗi lần | `query_range?query=up&step=30s` |
| **Subquery** | Đánh giá một biểu thức con tại nhiều T nội bộ, tạo range vector | `(sum(rate(x[5m])))[1h:1m]` |

`query_range` thường trả `data.resultType="matrix"` dưới dạng JSON vì API đang đóng gói kết quả theo nhiều thời điểm. Điều đó **không** có nghĩa root expression của PromQL phải là range vector: endpoint query_range hỗ trợ root kiểu **scalar hoặc instant vector**.

### 5.4. Khi step nhỏ hơn scrape interval

Giả sử target được scrape lúc:

~~~text
12:00:00: up = 1
12:00:30: up = 1
12:01:00: up = 0
~~~

Nếu `query_range(up, step=10s)` chạy từ 12:00:00 tới 12:01:00 và không có stale marker khác:

| T | Sample mới nhất có thể được chọn | Giá trị |
|---|---|---:|
| 12:00:00 | 12:00:00 | 1 |
| 12:00:10 | 12:00:00 | 1 |
| 12:00:20 | 12:00:00 | 1 |
| 12:00:30 | 12:00:30 | 1 |
| 12:00:40 | 12:00:30 | 1 |
| 12:00:50 | 12:00:30 | 1 |
| 12:01:00 | 12:01:00 | 0 |

Điều đó **không** có nghĩa Prometheus đã thực hiện bảy lần scrape. Nó đánh giá bảy lần và dùng ba sample nguồn được ingest trước đó.

Khi số liệu “bậc thang” trông lặp, hãy kiểm tra step của Grafana, scrape interval và cách selector dùng lookback trước khi nghi ngờ duplicate data.

## 6. Các hàm nhìn vào range vector xử lý biên như thế nào?

Một số hàm chỉ cần các sample trong cửa sổ, còn một số hàm như `rate()` dùng thêm logic **ước lượng đến biên**.

Dùng cùng bộ counter ở phần 1, tại `T=12:05:00`:

~~~text
Cửa sổ (12:00, 12:05]:

12:01  110
12:02  130
12:03  135
12:04  150
12:05  160
~~~

### 6.1. Các hàm thao tác trực tiếp trên tập sample

| Biểu thức tại T=12:05 | Kết quả trên dữ liệu minh họa | Ý nghĩa |
|---|---:|---|
| `count_over_time(demo_requests_total[5m])` | **5** | Có năm sample trong cửa sổ |
| `first_over_time(demo_requests_total[5m])` | **110** | Giá trị sample đầu tiên *bên trong* cửa sổ |
| `last_over_time(demo_requests_total[5m])` | **160** | Giá trị sample cuối cùng trong cửa sổ |
| `min_over_time(demo_requests_total[5m])` | **110** | Giá trị nhỏ nhất được chọn |
| `max_over_time(demo_requests_total[5m])` | **160** | Giá trị lớn nhất được chọn |
| `avg_over_time(demo_requests_total[5m])` | **137** | Trung bình số học của 5 giá trị |
| `sum_over_time(demo_requests_total[5m])` | **685** | Tổng 5 giá trị của counter; hiếm khi là đại lượng nghiệp vụ có ích |
| `changes(demo_requests_total[5m])` | **4** | Bốn lần thay đổi giá trị giữa các sample liên tiếp |
| `present_over_time(demo_requests_total[5m])` | **1** | Có ít nhất một sample trong cửa sổ |

Tính trung bình ở bảng: `(110+130+135+150+160)/5 = 137`.

**Cẩn thận với ý nghĩa:** `avg_over_time` cho các sample **trọng số như nhau**, không mặc nhiên là trung bình trọng số theo thời gian nếu khoảng cách giữa các sample không đều. `sum_over_time` trên một counter tích lũy cũng không phải tổng request đã xảy ra trong 5 phút; với counter, nên xem `increase()` hoặc `rate()`.

`present_over_time` trả 1 cho series có sample trong cửa sổ; không tự sinh một series đại diện nếu metric hoàn toàn vắng mặt. Muốn kiểm tra không có series trong cả cửa sổ, xem `absent_over_time()`.

### 6.2. Không có mẫu tại biên trái không đồng nghĩa không thể tính rate

Với ví dụ:

~~~text
Đầu cửa sổ: 12:00:00, không lấy giá trị 100 vì trùng biên trái.
Sample đầu trong cửa sổ: 12:01:00, giá trị 110.
Sample cuối trong cửa sổ: 12:05:00, giá trị 160.
Chênh lệch quan sát: 160 − 110 = 50 trong 4 phút.
~~~

Vì `rate()` còn **ngoại suy tới biên** theo quy tắc của Prometheus, tốc độ trung bình có thể được ước lượng cho cả cửa sổ 5 phút, dù sample đầu nằm sau biên trái.

Đối với dữ liệu đều 60 giây, counter không reset và các giá trị của ví dụ, kết quả điển hình của thuật toán `rate()` là:

\[
\mathrm{rate}\approx\frac{50}{240}\approx0{,}2083\ \mathrm{request/s}
\]

và `increase()` tính xấp xỉ:

\[
\mathrm{increase}\approx0{,}2083\times300\approx62{,}5.
\]

Con số 62,5 **không phải một sự kiện request có thể tồn tại dưới dạng nửa request**; đó là **ước lượng** tăng trong cửa sổ dựa trên sample quan sát và phép ngoại suy. Vì scrape hiếm khi trùng chính xác mọi biên, `increase()` trên counter có thể cho kết quả không nguyên.

**Không dùng một công thức trừ hai giá trị ở đúng đầu/cuối để thay thế vô điều kiện** cho PromQL `rate()/increase()`; các hàm này còn xét vị trí sample, reset và giới hạn ngoại suy.

### 6.3. Tại sao rate cần nhiều hơn một sample?

Một series chỉ có **một sample** trong `[5m]` không cung cấp đủ thông tin tính độ dốc. Với bộ dữ liệu phần 1 tại `T=12:00`, trong cửa sổ chỉ có sample 12:00, do đó:

~~~promql
rate(demo_requests_total[5m])
~~~

không có đủ điểm để trả rate cho series minh họa, dù `count_over_time(...)` có thể trả **1**. Query có thể không có phần tử kết quả; điều đó **không** có nghĩa tốc độ bằng 0.

Với subquery hoặc scrape thưa, nên bảo đảm cửa sổ chứa đủ điểm đo trong điều kiện bình thường và vẫn có biên cho một vài scrape bị bỏ lỡ. Nếu một job scrape mỗi 60 giây thì cửa sổ `[1m]` ở Prometheus 3.x không phù hợp cho `rate()` khi dữ liệu thẳng hàng theo phút.

### 6.4. irate và rate nhìn các phần khác nhau của cửa sổ

`rate()` dùng nhiều sample trong cửa sổ để tính tốc độ trung bình; `irate()` sử dụng **hai sample cuối cùng** của counter trong range vector, phù hợp quan sát đột biến trên biểu đồ nhưng thường quá nhiễu cho alert.

Ví dụ tại 12:05, hai mẫu cuối là:

~~~text
12:04  150
12:05  160
~~~

Nếu không có reset:

\[
\mathrm{irate}\approx\frac{160-150}{60}=0{,}1667\ \mathrm{request/s}.
\]

Ở bộ dữ liệu này, `irate()` ≈0,1667 và `rate()` ≈0,2083, **không mâu thuẫn**: chúng lấy trọng số dữ liệu khác nhau. Với một counter đổi nhanh, irate phản ứng với cặp mẫu cuối, còn rate mượt hơn theo toàn cửa sổ.

### 6.5. Những hàm khác có cách hiểu riêng

- `increase(counter[5m])`: ước lượng tổng tăng trong 5 phút; thường hiểu là `rate(counter[5m]) × 300`, có điều chỉnh reset và ngoại suy.
- `delta(gauge[5m])`: ước lượng chênh lệch gauge giữa đầu và cuối cửa sổ, có ngoại suy; không dùng với counter chỉ vì kết quả trông giống phép trừ.
- `idelta(gauge[5m])`: xét hai sample cuối cho chênh lệch tức thời của gauge.
- `resets(counter[5m])`: đếm các lần counter có reset theo các sample quan sát; không chứng minh những reset xảy ra giữa các lần scrape mà không quan sát được.
- `avg_over_time(gauge[5m])`: trung bình các **sample** gauge, không phải trung bình liên tục theo thời gian.
- `absent_over_time(metric[5m])`: tạo tín hiệu về **sự vắng mặt trên toàn cửa sổ** khi không có series phù hợp.

Một số hàm với **native histogram samples** có quy tắc riêng và có thể bỏ phần tử nếu cửa sổ trộn float/histogram. Đọc các annotations trong API trước khi kết luận dữ liệu mất do biên thời gian.

## 7. Một mốc đánh giá có thể dịch thời gian: offset và @

### 7.1. offset thay cửa sổ tương đối với T

Bình thường:

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

Tại `T=12:05` chọn sample trong `(12:00,12:05]`.

Thêm:

~~~promql
rate(http_requests_total{job="payment-api"}[5m] offset 1h)
~~~

Tại cùng T, selector đọc dữ liệu trong `(11:00,11:05]`. **Root expression vẫn được đánh giá tại T**; chỉ dữ liệu đọc bởi selector đó bị dịch lùi 1 giờ.

Có thể dùng so sánh cùng giờ hôm trước:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
-
sum by (job) (rate(http_requests_total[5m] offset 1d))
~~~

Điều kiện để kết quả phép trừ có phần tử: hai instant vectors sau aggregation phải match được bộ nhãn. Nếu hôm trước series chưa tồn tại hoặc tên label thay đổi, một phần tử có thể bị loại vì không match, không phải vì tỷ lệ chênh bằng 0.

### 7.2. offset phải đặt sát selector

Đúng:

~~~promql
sum(rate(http_requests_total[5m] offset 1h))
~~~

Sai cú pháp:

~~~promql
sum(rate(http_requests_total[5m])) offset 1h
~~~

Nếu muốn dùng một biểu thức phức tạp như nguồn thời gian được dịch, cân nhắc **subquery có offset** hoặc viết offset bên trong từng selector một cách rõ ràng.

### 7.3. @ cố định mốc của selector

~~~promql
http_requests_total @ 1609746000
~~~

`@` cố định việc chọn sample vào **mốc Unix 1609746000** (2021-01-04 07:40:00 UTC). Với range selector:

~~~promql
rate(http_requests_total[5m] @ 1609746000)
~~~

cửa sổ nằm trong `(07:35,07:40]` của ngày tham chiếu đó (UTC), **không** tự dịch theo thời điểm bạn mở Grafana.

Có thể kết hợp:

~~~promql
http_requests_total @ 1609746000 offset 5m
~~~

Khi đó offset dịch **so với mốc @**, không so với giờ thực tế trên máy. Tính chất này giúp tái hiện kết quả một mốc cụ thể; tuy nhiên nếu một nhánh cố định còn nhánh kia thay đổi theo step, phép so sánh cần được diễn giải chính xác.

### 7.4. @ start() và @ end() trong query_range

Trong `query_range`, hai giá trị đặc biệt `start()` và `end()` sau `@` trỏ tới **mốc start và end của yêu cầu query_range**, cố định qua tất cả các bước đánh giá:

~~~promql
http_requests_total @ start()
~~~

~~~promql
rate(http_requests_total[5m] @ end())
~~~

Ví dụ với `start=12:00`, `end=12:30`, `step=1m`:

- Vế `metric @ start()` dùng dữ liệu được chọn tại 12:00 **ở mọi bước**.
- Vế `rate(metric[5m] @ end())` luôn nhìn cửa sổ `(12:25,12:30]` ở mọi bước.
- Nếu dùng selector không có `@`, cửa sổ của nó thay đổi theo T từng bước.

Trong instant query, `start()` và `end()` trong ngữ cảnh `@` đều là mốc đánh giá instant query. Đừng nhầm `end()` ở đây với “lấy sample mới nhất có trên TSDB bất kể thời điểm”.

## 8. Subquery: cửa sổ của một biểu thức đã được tính

Subquery cho phép đánh giá một **biểu thức instant vector** ở nhiều mốc thời gian nội bộ và gom kết quả thành **range vector**:

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

Ví dụ:

~~~promql
avg_over_time(
  (
    sum by (job) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Diễn giải theo tầng:

1. Ở mỗi mốc subquery, `http_requests_total[5m]` chọn các sample trong cửa sổ 5 phút riêng của mốc đó.
2. `rate()` tính tốc độ request/giây cho từng counter.
3. `sum by (job)` tổng hợp các instance về job.
4. `[1h:1m]` lấy kết quả đã tính ở những mốc nội bộ cách nhau một phút trong một giờ, tạo range vector.
5. `avg_over_time` lấy trung bình các **giá trị tốc độ đã được tính ở các mốc con**; nó không trực tiếp tính lại từ raw counter một lần duy nhất.

### 8.1. Resolution không phải scrape interval

- `scrape_interval=30s`: lịch đọc endpoint.
- `[1h:1m]`: độ phân giải đánh giá nội bộ của subquery.
- `query_range step=2m`: độ phân giải đánh giá root expression của API.

Ba giá trị có thể độc lập. Độ phân giải subquery càng nhỏ thì số mốc nội bộ và chi phí query có thể càng lớn. Nếu không ghi `:<resolution>`, Prometheus dùng **global evaluation interval** làm độ phân giải mặc định của subquery.

Các mốc subquery thường được căn theo lưới thời gian của resolution, **không nhất thiết bắt đầu từ scrape timestamp của series**. Do đó, thời điểm sample đúng biên là vấn đề thực tế chứ không chỉ là ví dụ học thuật.

### 8.2. Tình huống đặc biệt khi nâng cấp v2 → v3

Một ví dụ từ migration guide Prometheus 3.0:

~~~promql
rate(demo_requests_total[1m:1m])
~~~

Ở đây `[1m:1m]` là **subquery range 1 phút, resolution 1 phút**. Nếu các mốc subquery thẳng hàng theo phút, tại T=12:05:

~~~text
Cửa sổ subquery: (12:04,12:05]
Mốc 12:04: bị loại vì đúng biên trái
Mốc 12:05: được chọn
Chỉ có 1 phần tử → rate không đủ hai sample
~~~

Biểu thức có thể trả **no data** cho series. Trên một số phiên bản 2.x với quy tắc đóng biên trái, trường hợp tương tự có thể chứa hai mốc và tính được rate. Đây là lý do không được kết luận “TSDB bị mất sample” chỉ từ việc query cũ nay không còn kết quả.

Một thay đổi đơn giản hơn, **nếu dữ liệu thực sự có mốc cách nhau một phút**:

~~~promql
rate(demo_requests_total[2m:1m])
~~~

Ở T=12:05:

~~~text
Cửa sổ: (12:03,12:05]
Mốc 12:04 và 12:05 được chọn → đủ 2 điểm
~~~

Dù vậy, `[2m:1m]` **không bảo đảm** luôn đủ dữ liệu khi scrape bị bỏ lỡ, không có sample tại các mốc subquery hoặc retention thiếu dữ liệu. Cửa sổ thường cần rộng hơn để chịu lỗi trong vận hành.

### 8.3. Vì sao subquery có thể tốn tài nguyên?

Ví dụ API có `query_range` từ 12:00 đến 13:00 với `step=1m`, còn bên trong có subquery `[1h:15s]`. Engine phải xử lý nhiều mốc đánh giá nội bộ cho mỗi thời điểm của đồ thị; một số trường hợp có khả năng tái sử dụng kết quả, nhưng **không nên giả định chi phí như một phép đọc duy nhất**.

Giảm tải bằng cách:

- Lọc metric/labels trước khi mở range rộng.
- Không dùng resolution 1 giây cho dữ liệu scrape mỗi phút trừ khi có yêu cầu cụ thể.
- Cân nhắc recording rule cho các phép `sum(rate(...))` được lặp lại nhiều nơi.
- So sánh kết quả tại một mốc T cố định trước khi chạy toàn bộ đồ thị lịch sử.
- Xem warnings/infos và query duration, tránh bỏ qua lỗi histogram sample type.

### 8.4. Không dùng anchored/smoothed trực tiếp cho subqueries

Prometheus 3.16 có **extended range selectors**, nhưng tài liệu ghi rõ chúng **không hỗ trợ trên subqueries**. Ví dụ các modifier đó áp dụng cho range selector thông thường `metric[5m]`, không thể tự gắn mọi cú pháp biên mới vào `(sum(rate(...)))[1h:1m]` và kỳ vọng hợp lệ.

Muốn kiểm soát biên subquery, ưu tiên chọn đúng **range/resolution**, hiểu quy tắc `(T−d,T]` và kiểm tra sample count.

## 9. Hai cách xử lý biên nâng cao: anchored và smoothed

Với Prometheus 3.16, tài liệu chính thức mô tả hai modifier `anchored` và `smoothed` cho một số range selectors. Trong phiên bản này chúng **được bật mặc định**, không cần bật feature flag `promql-extended-range-selectors`; các phiên bản cũ có thể khác.

Đây là công cụ nâng cao, **không thay đổi** quy tắc mặc định của `metric[5m]` nếu không thêm modifier. Hãy phân biệt ba cơ chế:

| Cách chọn | Mục đích | Điểm cần chú ý |
|---|---|---|
| `metric[5m]` | Chọn mẫu nằm trong `(T−5m,T]` | Hàm như `rate` thực hiện ngoại suy riêng |
| `metric[5m] anchored` | Sử dụng sample gần/ở trước biên đầu theo quy tắc anchored và sample cuối trong range; không ngoại suy | Cần đủ sample; kết quả khác tăng ngoại suy mặc định |
| `metric[5m] smoothed` | Nội suy giá trị tại biên từ các sample ở hai phía | Cần sample **sau** biên đánh giá khi phù hợp |

### 9.1. anchored: phép tăng dựa trên sample thực ở gần biên

~~~promql
increase(http_requests_total{job="payment-api"}[5m] anchored)
~~~

`anchored` dùng sample gần nhất ở **đầu cửa sổ** trong khoảng lookback (hoặc sample đầu trong range nếu không có sample thích hợp trước biên), rồi dùng sample cuối trong range. Không áp dụng nội suy/ngoại suy của `rate()/increase()` thông thường.

Theo tài liệu 3.16, anchored hỗ trợ với `resets`, `changes`, `rate`, `increase` và `delta`. Với `increase` trên float counter, kết quả được mô tả là **số nguyên** thay vì ước lượng ngoại suy có thể có phần thập phân.

**Không đánh tráo ý nghĩa:** anchored có thể sử dụng sample ở thời điểm trước biên trái để tạo phép chênh lệch theo quan sát; đó là lý do kết quả của nó **không nhất thiết** bằng `increase(metric[5m])` mặc định. Khi đưa vào dashboard hay rules, cần diễn giải và test lại ngưỡng.

### 9.2. smoothed: nội suy tại các biên

~~~promql
rate(http_requests_total{job="payment-api"}[5m] smoothed)
~~~

Với range selector, smoothed dùng các sample **trước và sau biên** để ước lượng giá trị tại đầu/cuối cửa sổ. Cách này có thể giảm thiên lệch do scrape lệch giờ, bị lỡ và thời điểm không đều.

Theo tài liệu 3.16, smoothed range selectors hỗ trợ `rate`, `increase`, `delta`; smoothed cũng có thể dùng với **instant selector** để nội suy giá trị tại mốc đánh giá.

**Ràng buộc quan trọng:** nội suy ở biên phải có thể cần một sample **sau mốc T**. Khi đánh giá rule tại “bây giờ”, sample tương lai chưa được ingest. Nếu dùng smoothed trực tiếp trong recording/alerting rules mà không dịch mốc đánh giá vào quá khứ, kết quả thường bị **đánh giá thấp**.

### 9.3. query_offset cho rules dùng smoothed

Tài liệu Prometheus khuyên dùng `query_offset` ở **rule group** để bảo đảm những sample cần thiết quanh biên đã có trong storage.

Ví dụ rule group được đánh giá chậm một phút:

~~~yaml
groups:
  - name: payment-rates-smoothed
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m_smoothed
        expr: |
          sum by (job) (
            rate(http_requests_total[5m] smoothed)
          )
~~~

`query_offset: 1m` làm **mốc đánh giá của cả rule group** lùi 1 phút so với nhịp chạy rule. Nó không làm Prometheus scrape nhanh hơn hay làm xuất hiện sample chưa được nhận. Chọn offset phải dựa trên scrape interval, độ trễ ingest và sự ổn định của nguồn; với alert quan trọng, tài liệu khuyên ít nhất một scrape interval và có thể nhiều hơn để chịu mất scrape.

**Phân biệt:**

- `query_offset` của rule group: dịch **mốc đánh giá quy tắc** vào quá khứ.
- `metric offset 1m`: dịch mốc đọc của **selector cụ thể** trong một expression.
- `@ <timestamp>`: cố định mốc đọc của selector.

Không trộn chúng mà không viết rõ mục đích; một truy vấn dùng cả nhiều lớp offset có thể vô tình đọc dữ liệu quá cũ.

### 9.4. Khi nào nên dùng cơ chế nào?

- **Bắt đầu** bằng `rate(counter[5m])` chuẩn cho dashboard và đa số alert.
- Khi cần chênh lệch giữa các mẫu gần biên mà không dùng ngoại suy, thử `anchored` và so kết quả.
- Khi có các scrape lệch mốc và dữ liệu hai phía của cửa sổ đều có thể truy cập, `smoothed` có thể hữu ích.
- Với rules gần thời điểm hiện tại, đừng dùng `smoothed` mà quên tính độ trễ cần sample phía sau.
- Ghi lại phiên bản Prometheus và các modifier sử dụng trong tài liệu query contract, bởi tính năng này thay đổi khả dụng giữa các phiên bản.

## 10. Đánh giá rule: T của rule scheduler có thể lệch T của Grafana

Trong Prometheus, `global.evaluation_interval` (hoặc `groups[].interval`) quyết định tần suất recording/alerting rules được đánh giá. Ví dụ:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s
~~~

Nếu rule chạy mỗi 30 giây, có thể xảy ra:

~~~text
12:04:30  scrape xong và ingest
12:05:00  rule evaluation bắt đầu
12:05:02  scrape mới vừa được ingest
~~~

Tại rule evaluation 12:05:00, dữ liệu scrape 12:05:02 **không được dùng** vì sample ở sau mốc T. Khi bạn mở Grafana vài giây sau và query tại 12:05:10, instant selector có thể nhìn thấy mẫu mới. Do đó, hai kết quả có thể khác mà không có query nào sai.

### 10.1. Recording rule có mốc đánh giá riêng

~~~yaml
groups:
  - name: payment-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

Recording rule tạo ra **series mới theo những mốc rule chạy**. Khi Grafana query `job:http_requests:rate5m`, nó đang nhìn một chuỗi các kết quả **đã được tính trước**, không phải buộc engine tính lại raw counter theo mọi `step` Grafana chọn.

Vì vậy, biểu đồ recording rule và biểu đồ query gốc có thể khác nhau một chút về timestamp, cửa sổ và độ mượt. Khi đối chiếu, cần dùng **cùng T**, hiểu `evaluation_interval` và `query_offset`, không chỉ so hai panel ở mức zoom khác nhau.

### 10.2. Alerting rule và cửa sổ for

Ví dụ:

~~~yaml
groups:
  - name: payment-alerts
    interval: 30s
    rules:
      - alert: PaymentHTTPErrorRateHigh
        expr: |
          sum by (job) (
            rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
          ) > 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ lỗi 5xx cao trong 5 phút"
~~~

Có **hai khoảng thời gian khác nhau**:

- `[5m]`: cửa sổ dữ liệu đầu vào **cho mỗi lần đánh giá**.
- `for: 2m`: yêu cầu điều kiện alert tiếp tục có phần tử vi phạm trong **thời gian đủ lâu** trước khi firing.

`for` không yêu cầu Prometheus lấy trực tiếp một range vector dài 2 phút cho điều kiện alert; nó theo dõi trạng thái điều kiện qua các vòng rule evaluation. Nếu biểu thức trở thành vector rỗng hoặc điều kiện không thỏa, alert pending có thể bị reset.

Nếu cần phát hiện Prometheus chính nó down hoặc metric mất vì target biến khỏi discovery, phải bổ sung nguồn giám sát ngoài/HA hoặc alert absence; rule dựa riêng vào `rate(...) > threshold` có thể không bắn khi mất dữ liệu.

### 10.3. Sự trễ ingest và query_offset

Với hệ thống ingest nhận từ remote write, collector hoặc scrape có độ trễ, một rule đánh giá chính xác ngay T có thể đọc thiếu những sample vừa xảy ra nhưng chưa được lưu. `query_offset` cho phép rule **đọc một quá khứ đủ xa để dữ liệu đã hoàn tất ingest**.

Đánh đổi: kết quả rule được tính với dữ liệu cũ hơn và độ trễ cảnh báo tăng. Chọn offset nhỏ nhất đáp ứng SLO và độ trễ ingest đo được; không dùng nó để che exporter chậm kéo dài vô hạn.

## 11. Kiểm tra quy tắc biên bằng PromQL và HTTP API

Trong một môi trường thử nghiệm, có thể dùng PromQL để quan sát **số mẫu**, **timestamp được chọn** và **mốc đánh giá**. Các tên metric trong ví dụ phải được thay bằng metric thực sự có trong Prometheus của bạn.

### 11.1. Ba truy vấn nên chạy cạnh nhau

Giả sử target có metric `up{job="prometheus"}`:

~~~promql
up{job="prometheus"}
~~~

Trả instant vector với giá trị scrape health gần T.

~~~promql
timestamp(up{job="prometheus"})
~~~

Trả timestamp của sample `up` đang được chọn.

~~~promql
time() - timestamp(up{job="prometheus"})
~~~

Trả tuổi sample (giây) tại mốc đánh giá T. Nếu giá trị gần 10 giây và scrape interval là 15 giây, điều đó có thể bình thường. Nếu giá trị tăng kéo dài, cần kiểm tra scrape và staleness.

**Giới hạn:** Đây là timestamp của **sample trong TSDB**; một exporter có thể trả metrics cache cũ nhưng gắn timestamp mới mỗi lần scrape. Để đo tuổi **nguồn**, cần metric source timestamp được thiết kế riêng.

### 11.2. Nhìn số sample trong cửa sổ

~~~promql
count_over_time(up{job="prometheus"}[5m])
~~~

Ví dụ scrape đều 1 phút, ở Prometheus 3.x khi mốc T đúng phút và dữ liệu đủ, số sample trong `[5m]` thường là **5**, không phải 6.

Các truy vấn kết hợp:

~~~promql
first_over_time(up{job="prometheus"}[5m])
~~~

~~~promql
last_over_time(up{job="prometheus"}[5m])
~~~

~~~promql
present_over_time(up{job="prometheus"}[5m])
~~~

Không nên dùng `first_over_time` và `last_over_time` để xác định timestamp trực tiếp: chúng trả **giá trị** của sample đầu/cuối. Muốn điều tra timestamp gốc, dùng `timestamp()` trên instant selector hoặc xem raw samples trong range API/export dữ liệu theo timestamp và mốc T thích hợp.

### 11.3. API: ép thời điểm đánh giá giống nhau

Lệnh minh họa cho Prometheus chạy ở localhost:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Đối chiếu tuổi sample ở **cùng T**:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=time() - timestamp(up{job="prometheus"})' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Số sample ở cửa sổ có T như trên:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://localhost:9090/api/v1/query
~~~

Lưu ý: thời điểm `2026-12-06T12:05:00Z` là ví dụ; máy bạn có thể không có dữ liệu tại mốc đó hoặc tên job khác. Thay bằng mốc có dữ liệu thực để quan sát.

### 11.4. API: xác nhận điểm cuối query_range

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:05:00Z' \
  --data-urlencode 'step=2m' \
  http://localhost:9090/api/v1/query_range
~~~

Theo định nghĩa query_range, các mốc đánh giá là **12:00, 12:02, 12:04 UTC**. Nếu muốn có đúng mốc 12:05, dùng `step=1m` hoặc phát một instant query tại 12:05. Khi xem JSON response:

- `data.resultType="matrix"`: dữ liệu đã được đóng gói theo nhiều mốc.
- `values`: mảng các cặp `[evaluation timestamp, value]`.
- `warnings` và `infos`: chú giải khi có vấn đề như kiểu histogram không phù hợp.
- Một series có thể không có phần tử ở mọi mốc do lookback/staleness; đừng tự chèn 0 khi diễn giải.

### 11.5. Kiểm tra theo phiên bản

Đối với bài toán “đúng biên, khác một sample”:

1. Xác nhận phiên bản **Prometheus server thực thi query** và backend data source nếu dùng proxy/long-term storage.
2. Chạy instant query tại **T cố định**, không dùng “now” trong hai lần kiểm tra.
3. Xem timestamp raw sample và đặt bên cạnh `T−d`, `T`.
4. Dùng `count_over_time(metric[d])` để kiểm tra số phần tử range.
5. Nếu vừa nâng v2→v3, đọc migration guide và kiểm tra xem sample có trùng chính xác biên trái không.
6. Chỉ sau đó mới kết luận lỗi thu thập, mất mẫu hoặc sai retention.

Không đọc các thay đổi trong biểu đồ lớn như bằng chứng duy nhất: Grafana/Thanos/Mimir/remote query có thể có độ phân giải/đường đi dữ liệu riêng và khác bản PromQL tại máy Prometheus local.

## 12. Các tình huống thường gây hiểu nhầm trong vận hành

### 12.1. Query rate 1 phút trả rỗng dù target UP

Giả sử:

~~~yaml
global:
  scrape_interval: 1m
  evaluation_interval: 1m
~~~

Và dashboard dùng:

~~~promql
rate(http_requests_total{job="api"}[1m])
~~~

Với sample cách đúng 1 phút, ở T căn theo phút, cửa sổ `(T−1m,T]` thường chỉ có **một sample**. `rate()` không đủ hai điểm để tính tốc độ, vì vậy không tạo phần tử cho series.

**Cách xử lý:** Tăng range lên `[3m]`, `[5m]` hoặc giá trị phù hợp để thường xuyên có nhiều sample ngay cả khi mất một lần scrape. Không chỉ giảm step của Grafana: step không tạo thêm sample thực.

### 12.2. Dịch thời điểm chỉ 1 giây làm count thay đổi

Giả sử một series có sample tại `12:00:00, 12:01:00, 12:02:00, 12:03:00, 12:04:00, 12:05:00`.

- Tại `12:05:00`: `[5m]` chứa 12:01...12:05, **5 sample**.
- Tại `12:04:59`: `[5m]` chứa 12:00...12:04, **5 sample**.
- Tại `12:05:01`: `[5m]` chứa 12:01...12:05, **5 sample**.

Ở dữ liệu đều đặn này, số lượng **không đổi**, nhưng **bộ sample được chọn** thay đổi khi T đi qua mốc scrape. Trong dữ liệu không đều hoặc có scrape bị mất, cả số sample cũng có thể thay đổi đột ngột. Kết luận: “dịch T một giây làm count đổi” **không phải luôn xảy ra**; điều phải kiểm tra là sample nào vừa qua biên trái/phải.

### 12.3. Grafana hiển thị giá trị giống nhau liên tục

Nếu `step=5s` nhưng scrape interval 30s, nhiều điểm query_range có thể chọn cùng sample qua lookback. Với gauge, biểu đồ trông như những bậc thang; với counter dùng `rate()`, mỗi mốc có cửa sổ riêng nên kết quả lại phụ thuộc nhiều sample đã có trong từng cửa sổ.

**Không nên** đọc số điểm Grafana vẽ được như số lần scrape hoặc số quan sát gốc. Để tìm độ phân giải thật, xem `scrape_interval`, timestamps trong TSDB và cấu hình step của datasource.

### 12.4. Metric biến mất nhưng last_over_time vẫn hiển thị

Target đã thôi xuất `queue_depth` tại 12:04:30, series bị stale. Tại 12:05:

~~~promql
queue_depth{queue="payments"}
~~~

có thể không còn phần tử.

~~~promql
last_over_time(queue_depth{queue="payments"}[5m])
~~~

có thể vẫn trả giá trị cuối từ 12:04 hoặc sớm hơn nếu sample ấy nằm trong cửa sổ. Dùng nó như dữ liệu **gần nhất trong lịch sử**, không là trạng thái khỏe hiện tại; nên đi kèm `up`, tuổi dữ liệu hoặc expected-presence alert.

### 12.5. Counter reset và cửa sổ chứa ít điểm

Nếu counter giảm sau restart:

~~~text
12:01  950
12:02  980
12:03   20    # reset
12:04   50
12:05   80
~~~

`rate(counter[5m])` có logic phát hiện reset giữa các sample liên tiếp trong cửa sổ. Nhưng nếu cửa sổ chỉ chứa sample **sau reset**, query không thể suy ra toàn bộ lịch sử trước reset. Nếu series bị thay nhãn `instance` hoặc thiếu sample, việc phát hiện reset càng khó hơn.

**Nguyên tắc:** Dùng `rate()` theo từng series counter rồi mới `sum()` theo service. Không gộp raw counters của nhiều replica trước khi tính rate; sự reset của một replica có thể bị che bởi replica khác.

### 12.6. Vì sao cảnh báo không firing đúng lúc người dùng nghĩ?

Một alert có:

~~~yaml
expr: rate(http_requests_total[5m]) > 10
for: 2m
~~~

không có nghĩa “10 request/s trong đúng 7 phút” hay “firing đúng hai phút sau khi một request đầu tiên bị lỗi”.

Hãy tách:

- **Cửa sổ `[5m]`** tính rate tại mỗi mốc evaluation.
- **Chu kỳ rule** quyết định khi nào kiểm tra điều kiện.
- **`for: 2m`** yêu cầu alert duy trì điều kiện đủ lâu qua các lần đánh giá.
- **Scrape interval, ingest delay và query_offset** quyết định mẫu nào đã có tại từng mốc.

Một khoảng không dữ liệu hoặc điều kiện tạm thời không thỏa có thể reset trạng thái pending. Cần xem tab Rules/Alerts, truy vấn biểu thức tại **đúng mốc rule** và so với expected availability của metrics.

### 12.7. Chọn cửa sổ một ngày nhưng không phải ngày lịch

~~~promql
increase(http_requests_total[1d])
~~~

là cửa sổ **24 giờ tương đối với T**, không phải tự động “từ 00:00 đến 23:59:59 trong timezone người dùng”.

Khi lập báo cáo theo ngày lịch, phải xác định mốc T tương ứng, timezone, quy tắc DST (nếu có), khung tổng hợp và độ đầy đủ của dữ liệu. Không suy ra “hôm qua” chỉ từ `[1d]` trong query được đánh giá lúc 15:00.

## 13. Bài tập tính tay và giải thích kết quả

Bài tập dùng dữ liệu giả định, không cần có Prometheus thật. Mọi mốc dùng UTC và áp dụng ngữ nghĩa **Prometheus 3.x**.

### Bài A — Chọn sample ở biên

Có sample vào `10:00, 10:01, 10:02, 10:03, 10:04, 10:05`. Tại `T=10:05`, query:

~~~promql
demo_requests_total[5m]
~~~

**Đáp án:** Chọn `10:01, 10:02, 10:03, 10:04, 10:05`. Sample 10:00 trùng biên trái nên bị loại. Tổng **5 sample**.

### Bài B — Vượt biên một giây

Tại `T=10:05:01`, vẫn có các sample ở mốc phút trên. `demo_requests_total[5m]` chọn gì?

**Đáp án:** Cửa sổ `(10:00:01,10:05:01]`; lấy `10:01...10:05`. Sample 10:00 đã ngoài khoảng. Không tự thêm sample tại 10:05:01.

### Bài C — Lookback khác range selector

Chỉ có một sample `queue_depth=7` tại 10:00, không có stale marker. Lookback mặc định 5 phút. Tại 10:04:59 và 10:05:00, instant selector trả gì?

**Đáp án:** 10:04:59 có thể trả 7; 10:05:00 **không** chọn sample đúng biên trái 5 phút. Nếu có stale marker trước đó, có thể mất series sớm hơn.

### Bài D — query_range có bao nhiêu mốc?

~~~text
start = 10:00
end   = 10:07
step  = 3m
~~~

**Đáp án:** `10:00, 10:03, 10:06`; tổng **3** mốc. `end=10:07` inclusive nhưng không tạo mốc riêng vì không nằm trên lưới `start + k×3m`.

### Bài E — Hàm over_time và increase

Sample counter ở `T=12:05`:

~~~text
12:00  100
12:01  110
12:02  130
12:03  135
12:04  150
12:05  160
~~~

Cửa sổ `[5m]` có bao nhiêu sample? Giá trị `first_over_time`, `last_over_time`, `avg_over_time` là bao nhiêu?

**Đáp án:** Có 5 sample (12:01...12:05). `first=110`; `last=160`; `avg=(110+130+135+150+160)/5=137`. Không dùng `160−100=60` như công thức thay thế mặc định cho `increase()`, vì sample 100 nằm ngoài range và `increase` có ngoại suy.

### Bài F — Subquery chỉ có một điểm

Tại T=12:05, data đều 1 phút, tính:

~~~promql
rate(demo_requests_total[1m:1m])
~~~

**Đáp án:** Subquery chỉ chọn mốc 12:05 trong khoảng `(12:04,12:05]`. `rate()` không đủ hai sample, nên không có rate cho series. Mở rộng range như `[2m:1m]` có thể cho hai mốc trong dữ liệu đều, nhưng chọn cửa sổ rộng hơn để chống scrape bị mất.

### Bài G — Phân biệt offset với mốc @

Tại T=12:05, hai biểu thức:

~~~promql
rate(demo_requests_total[5m])
rate(demo_requests_total[5m] offset 1h)
~~~

khác nhau ở đâu?

**Đáp án:** Một biểu thức đọc `(12:00,12:05]`; biểu thức offset đọc `(11:00,11:05]`. Cả hai đều tạo kết quả cho mốc query T, nhưng dữ liệu nguồn của selector khác nhau.

### Bài H — Stale và last_over_time

Series đã stale tại 12:04:45, sample cuối trước đó nằm ở 12:04. Tại 12:05, query instant có thể absent nhưng `last_over_time(metric[5m])` vẫn trả 1 giá trị. Có mâu thuẫn không?

**Đáp án:** Không. Instant selector tôn trọng stale marker và không kéo giá trị cũ qua mốc stale; range function có thể còn đọc sample thực nằm trong cửa sổ và bỏ qua marker. Giá trị cuối trong range **không chứng minh nguồn còn khỏe tại T**.

### Bài I — Chọn cách tính biên

Bạn cần ước lượng rate counter trên 5 phút ở một dashboard đang xem lịch sử; muốn giảm tác động scrape lệch nhịp. Có ba lựa chọn: `rate(metric[5m])`, `rate(metric[5m] smoothed)` và `increase(metric[5m] anchored)`.

**Hướng giải:** Bắt đầu bằng rate chuẩn; thử smoothed nếu có dữ liệu ở hai phía của biên và backend hỗ trợ; anchored phù hợp khi cần phép chênh lệch theo mẫu thực không ngoại suy. Các lựa chọn **không tương đương** và phải kiểm chứng ngưỡng, unit, sự sẵn có của sample. Nếu dùng smoothed trong rules, cân nhắc query_offset.

## 14. Bảng xử lý lỗi theo thời gian truy vấn

| Triệu chứng | Khả năng nguyên nhân | Bước xác minh |
|---|---|---|
| `rate(metric[1m])` rỗng dù metric đang có | Cửa sổ chỉ có 1 sample; biên trái bị loại | `count_over_time(metric[1m])` tại cùng T |
| Kết quả v2 và v3 khác khi sample trùng biên | Quy tắc biên từ đóng-trái sang mở-trái | Đối chiếu migration guide và timestamp raw |
| Range graph không có điểm ở `end` | `step` không chia hết `end−start` | Tính `start+k×step`; gọi instant query tại end |
| Giá trị gauge lặp trên nhiều điểm | Step query nhỏ hơn scrape interval, instant selector dùng lookback | `time()-timestamp(metric)` và timestamps raw |
| Graph hiện giá trị cũ sau khi nguồn đã ngừng refresh | Dữ liệu cache/explicit timestamp hoặc last_over_time | Xem source timestamp và stale behavior |
| Instant query absent nhưng range function vẫn có giá trị | Series đã stale, range còn sample thực | Xem `last_over_time`, `up`, thời điểm stale |
| `increase()` ra số thập phân | Hàm ngoại suy tới biên cửa sổ | Xem sample timestamps, reset và tài liệu hàm |
| Biểu đồ thay đổi khi chỉnh step | T từng điểm khác; cửa sổ tương ứng thay đổi | So biểu thức tại cùng T và cùng range |
| Rule firing muộn hơn kỳ vọng | Evaluation interval, `for`, scrape/ingest delay, `query_offset` | Xem mốc rule evaluation và state transitions |
| Smoothed trong rule cho rate thấp | Thiếu sample ở tương lai của biên phải | Dùng query_offset phù hợp hoặc rate chuẩn |
| Đồ thị 24h không khớp ngày lịch | `[1d]` là 24h tương đối với T | Xác định timezone và mốc đầu/cuối ngày |
| Nhánh offset/@ không khớp series | Khác labels hoặc metric chưa tồn tại ở mốc tham chiếu | Query từng vế với nhãn và timestamps |
| Counter restart gây số liệu sai | Rate sau khi đã sum raw counters hoặc cửa sổ bỏ mất reset | Rate từng series trước khi sum, thử `resets()` |
| Native histogram biến mất trong query | Range trộn float/histogram hoặc layout không tương thích | Xem query warnings/infos, sample type và thời điểm migration |

## 15. Checklist trước khi đưa truy vấn vào dashboard hoặc alert

- [ ] Đã ghi rõ **T**, timezone và ý nghĩa của sample timestamp.
- [ ] Biết scrape interval, evaluation interval, query step và chúng **không phải cùng một giá trị**.
- [ ] Áp dụng quy tắc range `(T−d,T]` của Prometheus 3.x; mẫu đúng biên trái **không** được chọn.
- [ ] Với instant selector, hiểu lookback mặc định 5 phút và kiểm tra khả năng stale.
- [ ] Phân biệt sample bằng **0**, sample **NaN**, series **absent** và stale marker.
- [ ] Không coi `last_over_time` là bằng chứng nguồn dữ liệu vẫn còn mới.
- [ ] `query_range` được kiểm tra các mốc `start+k×step`; `end` inclusive nhưng không phải lúc nào cũng có điểm.
- [ ] Cửa sổ cho `rate()/increase()` thường chứa **ít nhất hai sample**, có biên an toàn khi mất scrape.
- [ ] `rate()` được tính theo từng counter trước khi sum, có hiểu reset và ngoại suy biên.
- [ ] Không coi `avg_over_time` là time-weighted average nếu dữ liệu scrape không đều.
- [ ] `offset` được đặt sát selector, `@` và `start()/end()` dùng đúng mốc mong muốn.
- [ ] Subquery range/resolution không quá ngắn hoặc quá nhỏ; kiểm tra tác động của biên trái ở v3.
- [ ] Nếu dùng anchored/smoothed, đã xác nhận phiên bản hỗ trợ và hiểu sự khác nhau so với rate chuẩn.
- [ ] Nếu dùng smoothed trong rules, đã xem xét sample phía sau biên và `query_offset`.
- [ ] Đã so sánh truy vấn raw và recording rule ở **cùng mốc T**, không chỉ ở hai graph.
- [ ] Biết khi nào cảnh báo thiếu dữ liệu và vì sao `for` khác với `[5m]`.
- [ ] Đã dùng `timestamp()`, `time()`, `count_over_time()` hoặc HTTP API để kiểm tra các nghi vấn về thời gian.

**Điểm cần nhớ:** Trong Prometheus 3.x, một cửa sổ `[d]` tại mốc T chọn sample trong **`(T−d,T]`**. Instant selector dùng **lookback và staleness**, còn range query tạo nhiều **mốc T độc lập**. Khi phân tích query bất thường, hãy bắt đầu từ **T → biên cửa sổ → sample timestamps → kiểu hàm → phép ngoại suy hoặc nội suy → kết quả** trước khi kết luận sai số đến từ TSDB hay exporter.

## Tài liệu tham khảo

1. [Prometheus 3.16 — Querying basics: range boundaries, lookback, staleness, offset, @ và subqueries](https://prometheus.io/docs/prometheus/3.16/querying/basics/)
2. [Prometheus — Migration guide 3.0: thay đổi biên trái cửa sổ](https://prometheus.io/docs/prometheus/latest/migration/)
3. [Prometheus — Query functions: rate, increase, count_over_time, last_over_time, timestamp](https://prometheus.io/docs/prometheus/latest/querying/functions/)
4. [Prometheus — HTTP API: query và query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Recording rules: query_offset và chu kỳ đánh giá](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
6. [Prometheus — Alerting rules: for và keep_firing_for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus 3.16 — Feature flags: extended range selectors](https://prometheus.io/docs/prometheus/3.16/feature_flags/)
8. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
