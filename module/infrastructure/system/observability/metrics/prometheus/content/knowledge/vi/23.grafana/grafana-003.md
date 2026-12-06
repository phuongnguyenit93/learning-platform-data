# Cửa sổ rate, bước truy vấn và các biến thời gian của Grafana

## 1. Vì sao cùng một Counter, hai dashboard lại vẽ hai đường khác nhau?

Một nhóm vận hành checkout xem lưu lượng HTTP qua **Prometheus**. Ở màn hình Grafana thứ nhất, biểu đồ request/giây (RPS) chuyển động đều và hiển thị khoảng 100 RPS. Ở màn hình thứ hai, cũng metric đó nhưng phóng to vào năm phút gần nhất thì nhiều điểm bị trống; khi phóng ra một tháng, các đợt traffic spike ngắn dường như biến mất.

Đây không nhất thiết là lỗi exporter. Cùng một Counter, kết quả phụ thuộc ít nhất bốn khái niệm:

1. **Scrape interval**: Prometheus lấy mẫu Counter gốc bao lâu một lần?
2. **Cửa sổ hàm rate**: tại mỗi thời điểm tính, `rate(counter[W])` nhìn lùi bao xa?
3. **Query step / độ phân giải đồ thị**: Grafana yêu cầu Prometheus đánh giá biểu thức cách nhau bao lâu?
4. **Khoảng thời gian dashboard**: panel đang xem 5 phút, 6 giờ, 7 ngày hay 30 ngày?

Chưa kể các biến đặc biệt của Grafana như `$__interval`, `$__rate_interval`, `$__range` và cấu hình **Max data points**, **Min interval**, **Min step**. Các giá trị này tác động đến biểu thức được gửi và số mốc đánh giá, nhưng **không tự tăng tần suất scrape thực tế**.

Bài thuộc chương **Grafana**, module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape/discovery/relabeling, thiết kế nhãn và PromQL tới recording/alerting rules, TSDB, Grafana, cardinality và xử lý hiệu năng. Trọng tâm là **ngữ nghĩa thời gian của một truy vấn Prometheus khi được Grafana thực thi**.

Sau bài, người học có thể:

- Phân biệt ba đồng hồ `scrape_interval`, `rate window`, `query_range step` và không nhầm chúng với evaluation interval của rules.
- Đọc biến Grafana `$__interval`, `$__interval_ms`, `$__rate_interval`, `$__range`, `$__range_s` và `$__range_ms`.
- Giải thích công thức thực hành của `$__rate_interval` và vai trò của **Min step / Min interval**.
- Chọn biểu thức RPS, increase, gauge smoothing, p95 histogram và SLI đúng cho dashboard.
- Dùng **Query Inspector**, Explore và Prometheus API để thấy câu PromQL thực sự được gửi cùng `start`, `end`, `step`.
- Phân biệt **series bị mất**, **rate thiếu samples**, **cửa sổ quá dài gây làm mượt** và **step quá thưa làm mất spike trên hình**.
- Xây và kiểm thử một lab end-to-end Prometheus + Grafana với hai exporters tổng hợp.

## 2. Bốn loại thời gian không được đánh đồng

### 2.1. Scrape interval: khi nào có sample mới?

Ví dụ Prometheus:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
~~~

Với target hoạt động tốt, Prometheus **cố gắng** scrape khoảng mỗi 15 giây. Thời điểm thực có thể lệch vì scheduling, timeout và scrape lỗi; không nên mặc định tuyệt đối cứ đúng giây thứ 0, 15, 30, 45 là có sample.

Mỗi sample là một cặp **timestamp + value** kèm metric name và bộ labels. Counter `http_requests_total` có thể được đo như sau:

~~~text
10:00:00  1000
10:00:15  1050
10:00:30  1100
10:00:45  1200
10:01:00  1250
~~~

Ở đây có năm mẫu tích lũy; **chưa có RPS** cho tới khi Prometheus dùng hàm phù hợp hoặc bạn tự tính từ các cặp thời điểm. Grafana không thể yêu cầu thêm samples lịch sử chỉ bằng cách đặt biểu đồ ở độ phân giải một giây.

### 2.2. Rate range window: dữ liệu được nhìn lại từ một thời điểm

~~~promql
rate(http_requests_total{job="app-http"}[1m])
~~~

Tại mốc đánh giá `t`, `rate(...[1m])` lấy các samples trong khoảng thời gian nhìn lùi **một phút**, sử dụng các thay đổi của Counter, xử lý reset nhận diện được và **ngoại suy** để trả tốc độ trung bình xấp xỉ theo giây.

`[1m]` **không** có nghĩa biểu đồ chỉ vẽ một phút, cũng không có nghĩa `step=1m`. Cùng một query có thể được đánh giá mỗi 10 giây, 30 giây hoặc 5 phút, và ở **mỗi lần đánh giá** nó vẫn nhìn lại một phút.

### 2.3. Query range step: khoảng giữa các lần đánh giá PromQL

Ví dụ Grafana yêu cầu:

~~~text
query_range:
  start: 10:00:00
  end:   10:05:00
  step:  30s
~~~

Prometheus đánh giá **cùng biểu thức** ở những mốc cách nhau 30 giây, ví dụ:

~~~text
10:00:00  rate(counter[1m])
10:00:30  rate(counter[1m])
10:01:00  rate(counter[1m])
...
10:05:00  rate(counter[1m])
~~~

Nếu Counter đã được scrape 15 giây/lần, đổi `step` từ 30 giây xuống 5 giây chỉ tăng số **điểm kết quả đánh giá query**, không tăng số raw samples gốc; các cửa sổ thậm chí còn chồng lấp rất nhiều.

### 2.4. Evaluation interval của recording/alerting rules là một đồng hồ khác

~~~yaml
global:
  evaluation_interval: 30s
~~~

Giá trị này quy định chu kỳ mặc định mà **Prometheus rule evaluator** đánh giá recording/alerting rules. Nó **không** quy định Grafana `query_range step`, cũng không thay thế `scrape_interval`.

Một recording rule:

~~~yaml
groups:
  - name: http-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

sinh **recorded samples** theo nhịp rule group, ví dụ 30s, khi expression trả dữ liệu. Panel Grafana đọc `service:http_requests:rate5m` có thể đặt `step=15s`, nhưng **không tạo recorded samples mới ở khoảng giữa những lần rule ghi**.

### 2.5. Sơ đồ bốn đồng hồ

~~~mermaid
flowchart LR
    APP["App Counter thay đổi liên tục"] --> SCR["Prometheus scrape: S = 15s"]
    SCR --> RAW[("Raw samples trong TSDB")]
    RAW --> RATE["rate(counter[W]): W = 1m/5m"]
    RATE --> Q["query_range step: Δ = 30s"]
    Q --> G["Grafana panel: 1h/24h/30d"]
    RAW --> EVAL["Recording rule interval: E = 30s"]
    EVAL --> REC[("Recorded samples")]
    REC --> G
~~~

| Tham số | Ví dụ | Thay đổi cái gì? | Không thay đổi |
| --- | --- | --- | --- |
| `scrape_interval` | `15s` | Lịch Prometheus lấy raw samples | Không tự chỉnh `rate[W]` đã ghi cố định |
| `rate[W]` | `[5m]` | Cửa sổ samples để tính tốc độ ở từng mốc | Không đổi số mốc query_range theo step |
| `query_range step` | `30s` | Khoảng giữa các mốc đánh giá output | Không tạo raw samples mới |
| Dashboard time range | Last `6h` | Khoảng start/end được yêu cầu | Không tự thay scrape interval |
| `evaluation_interval` | `30s` | Chu kỳ recording/alerting rules | Không điều khiển step của Grafana |

## 3. Prometheus thực sự tính rate thế nào?

### 3.1. Counter reset và thứ tự rate-before-sum

Giả sử ứng dụng có metric:

~~~text
http_requests_total{service="checkout",instance="api-a:8000",status="200"}
http_requests_total{service="checkout",instance="api-b:8000",status="200"}
~~~

Truy vấn RPS toàn dịch vụ:

~~~promql
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

`rate()` cần xử lý Counter reset **theo từng series** trước khi cộng. Đừng tổng raw Counter của các instances rồi gọi `rate` trên kết quả aggregate:

~~~promql
# Không khuyến nghị: tổng thô có thể che Counter reset của một replica.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

Những samples mới từ Grafana không thể sửa lỗi ngữ nghĩa này. Cả trực tiếp trong Prometheus UI lẫn trong Grafana, thứ tự đúng vẫn là **rate → sum**.

### 3.2. Cần tối thiểu hai samples trong cửa sổ

`rate(v[W])` đòi **ít nhất hai samples** phù hợp của Counter series trong range để tính tốc độ. Với scrape interval 15s, query:

~~~promql
rate(http_requests_total[15s])
~~~

thường chỉ thấy một sample hoặc không có sample do biên range và scrape jitter. Kết quả có thể là **vector rỗng**, không phải rate bằng 0.

Thử:

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])
~~~

Thực hành phổ biến là bắt đầu từ cửa sổ khoảng **4 lần scrape interval**, rồi điều chỉnh theo traffic, missing scrapes và độ nhạy mong muốn. Đây là **heuristic**, không phải bảo đảm có dữ liệu khi target DOWN, rule bị drop hay nguồn chưa phát metric.

### 3.3. Range selector và chênh lệch biên

Range selector `v[W]` xét các samples trong khoảng nhìn lùi từ mốc `t`, với quy tắc biên khoảng của PromQL. Trong điều kiện scrape đều:

~~~text
S = 15s, query tại 10:01:00:
  v[15s]  có thể chứa sample 10:01:00 nhưng không sample 10:00:45
  v[1m]   thường chứa nhiều samples trước 10:01:00
~~~

Prometheus tính `rate()` bằng phương pháp ngoại suy trên những samples thực có; giá trị không nhất thiết bằng phép trừ hai số Counter rồi chia đúng 60. Trong những trường hợp scrape không đều, Counter reset hay biến động sát biên, cần hiểu rằng đây là **ước lượng** từ samples.

### 3.4. Cửa sổ dài làm mượt, cửa sổ ngắn nhạy nhiễu

Giả sử tốc độ thật xấp xỉ:

~~~text
10:00–10:04   20 RPS
10:04–10:05  200 RPS  (spike một phút)
10:05–10:10   20 RPS
~~~

`rate(counter[1m])` sẽ nhìn thấy biến động gần phút spike rõ hơn nếu scrape đủ dày. `rate(counter[10m])` trộn spike với các phút bình thường và cho kết quả mượt hơn. Không có “cửa sổ đúng” cho mọi mục đích:

- Debug biến động gần thời gian thực: cửa sổ vừa đủ samples và không quá dài.
- Dashboard dài hạn: cửa sổ dài hơn có thể dễ đọc và giảm nhiễu.
- Alert SLO/burn-rate: thời lượng được lựa chọn theo **ý nghĩa của SLO**, thường cần cả cửa sổ ngắn và dài.
- Traffic cực thấp: một vài requests trong cửa sổ rất ngắn tạo tỷ lệ rời rạc và dao động mạnh.

**Không thay một alerting rule `rate(...[5m])` bằng `rate(...[$__rate_interval])`.** `$__rate_interval` là biến Grafana; rule evaluator của Prometheus không thay thế nó.

### 3.5. Hàm khác: irate và increase

~~~promql
# Tốc độ trung bình trên W; phù hợp làm nguồn RPS.
rate(http_requests_total[5m])

# Tốc độ gần tức thời từ hai samples gần nhất; có thể nhiễu.
irate(http_requests_total[5m])

# Mức tăng Counter trong W, ngoại suy; đơn vị số requests.
increase(http_requests_total[1h])
~~~

`irate()` có thể giúp khám phá burst ngắn trên dashboard, nhưng vì chỉ dùng hai samples cuối nên dễ dao động hoặc bỏ sót mẫu khi hiển thị thưa. Với alerting, `rate()` thường thích hợp hơn. `increase()` trả mức tăng ước lượng trong một khoảng, **không phải requests/giây**; kết quả có thể không nguyên do ngoại suy.

## 4. Grafana tự chọn độ phân giải thế nào?

### 4.1. Dashboard range, width và Max data points

Giả sử panel hiển thị 24 giờ, bề rộng khoảng 900 pixels, đặt **Max data points = 900**. Một phép ước lượng sơ bộ cho bước truy vấn là:

\[
\Delta_{\mathrm{raw}}\approx\frac{24\times3600}{900}=96\ \text{giây}.
\]

Grafana thường chọn một giá trị thời gian “đẹp” và áp dụng các giới hạn cấu hình. Vì vậy `step` thực tế có thể gần 2 phút hoặc giá trị thích hợp khác, **không nhất thiết đúng 96 giây**. Hãy đọc **Query Inspector** để biết giá trị đã dùng.

Đối với panel 1 giờ với cùng giới hạn điểm:

\[
\frac{3600}{900}=4\ \text{giây}.
\]

Grafana có thể đề xuất một bước vài giây, nhưng điều đó không khiến scrape thực tế từ `15s` thành `4s`. Thường nên tránh yêu cầu quá nhiều mốc đánh giá mà dữ liệu nguồn không thể hỗ trợ.

### 4.2. Thay width hoặc Max data points có thể đổi step

Khi cùng một dashboard được mở trên laptop và màn hình lớn, panel width có thể khác, và **auto resolution** thay đổi. Nếu query viết `rate(metric[$__interval])`, **cửa sổ rate cũng có thể thay đổi** khi kích cỡ panel thay đổi, dù khoảng thời gian dashboard giữ nguyên.

Đây là lý do phải hiểu sự khác nhau giữa:

- **Số điểm hiển thị** (phụ thuộc resolution).
- **Bước đánh giá** của query (`step`).
- **Cửa sổ tính rate** ở mỗi điểm (`[W]`).

Chúng có liên hệ trong Grafana, nhưng không phải một đại lượng.

### 4.3. “Min interval” và “Min step” không phải scrape_interval

Trong Grafana có các thiết lập gần tên nhau; vị trí và tên có thể thay đổi theo phiên bản:

- **Min interval** của panel/query options thường là **giới hạn dưới cho auto interval hoặc step**; có thể dùng để hạn chế việc yêu cầu độ phân giải quá mịn.
- **Min step** của Prometheus query editor là một cấu hình đặc thù data source, có thể **ghi đè scrape interval được Grafana giả định** trong công thức `$__rate_interval` cho query đó.
- **Scrape interval** thật nằm ở **Prometheus config/target**. Grafana không thay đổi được nó chỉ bằng một tùy chọn trong panel.

Đừng nhầm “Grafana min step = 30s” với lời khẳng định exporter đang được scrape chính xác mỗi 30 giây. Nếu giả định của Grafana khác scrape interval thực tế, cửa sổ rate tự chọn có thể sai.

### 4.4. Một panel đang vẽ 7 ngày

Nếu panel 7 ngày có khoảng 700 mốc đánh giá:

\[
\Delta\approx\frac{7\times24\times3600}{700}
=864\ \mathrm{giây}\approx14{,}4\ \mathrm{phút}.
\]

Với `step` khoảng 15 phút, spikes kéo dài 1–2 phút có thể **không xuất hiện ở các mốc query**, hoặc bị làm mượt nếu cửa sổ rate cũng dài. Không khẳng định spike chưa từng xảy ra chỉ vì đồ thị 7 ngày không vẽ thấy.

Muốn điều tra sự cố ngắn, hãy **zoom** đúng khoảng, giảm độ phân giải step phù hợp, hoặc dùng hệ thống lưu/recording thích hợp; điều kiện trước tiên là **raw samples còn tồn tại** trong retention.

## 5. Biến `$__interval`: bước auto theo độ phân giải

### 5.1. Ý nghĩa và cách viết

Grafana có built-in variable:

~~~promql
$__interval
~~~

Nó đại diện cho **một khoảng thời gian tự động** dựa trên time range và độ phân giải panel (có thể bị giới hạn bởi Min interval). Ví dụ Grafana có thể thay bằng `10s`, `1m`, `5m` tùy panel.

Ví dụ query:

~~~promql
avg_over_time(process_resident_memory_bytes[$__interval])
~~~

Sau nội suy ở một panel cụ thể, Grafana có thể gửi:

~~~promql
avg_over_time(process_resident_memory_bytes[2m])
~~~

Đây là ví dụ dùng khoảng tự động để **làm mượt một Gauge** trên đồ thị. Nhưng nếu khoảng quá ngắn để có samples, query `avg_over_time` hoặc các hàm khác có thể không có điểm; cần kiểm tra scrape interval và số samples thực.

### 5.2. `$__interval_ms` dùng cho biểu thức cần mili giây

~~~text
$__interval     → ví dụ 30s
$__interval_ms  → ví dụ 30000
~~~

`$__interval_ms` thường là **giá trị số mili giây** phục vụ tính toán/biến đổi cần đơn vị ms. **Không** dùng thẳng `[$__interval_ms]` trong PromQL vì range selector cần duration như `[30s]` hoặc `[30000ms]` đúng cú pháp và phiên bản; với PromQL duration chuẩn, dùng `[$__interval]` cho rõ.

Biến interval **không phải user-defined variable cần tạo thủ công**; nó là một built-in variable của Grafana.

### 5.3. Vì sao `rate(counter[$__interval])` hay bị No data?

~~~promql
# Dễ sai khi zoom rất gần và $__interval nhỏ hơn scrape cadence.
sum by (service) (
  rate(http_requests_total[$__interval])
)
~~~

Nếu Grafana nội suy `$__interval=5s` nhưng target chỉ scrape mỗi 15s, `rate(...[5s])` hầu như không có đủ hai samples. Không có giá trị **không đồng nghĩa 0 RPS**.

**Với Counter nên ưu tiên `$__rate_interval`**:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Vì `$__rate_interval` được thiết kế riêng để lựa chọn cửa sổ cho `rate()/increase()`, dựa trên độ phân giải và scrape interval mà Grafana biết.

## 6. Biến `$__rate_interval`: vì sao nó khác `$__interval`?

### 6.1. Công thức thực hành

Với Grafana Prometheus data source, cách diễn giải phổ biến theo tài liệu:

\[
\boxed{W_{\mathrm{rate}}=\max(\Delta+S,\ 4S)}
\]

Trong đó:

- `$__interval`: bước thời gian tự động đã xác định cho query/panel.
- `S`: **scrape interval mà Grafana giả định** cho query Prometheus (theo data source configuration hoặc thiết lập **Min step** thích hợp).
- `4S`: một cửa sổ tối thiểu đủ rộng để giảm nguy cơ có quá ít samples.
- `$__interval+S`: tạo overlap giữa những cửa sổ rate ở các mốc step liền kề, giúp tránh bỏ qua phần tăng Counter sát ranh giới cửa sổ trong những điều kiện scrape phù hợp.

**Đây là công thức dành cho truy vấn Grafana Prometheus; không phải một hàm PromQL gốc**. Giá trị thực tế sau khi nội suy và việc làm tròn có thể khác tùy phiên bản/thiết lập. Dùng Query Inspector để xác nhận.

### 6.2. Bảng ví dụ tự tính

Giả sử target thực tế scrape mỗi `S=15s` và Grafana cũng được cấu hình phù hợp:

| `$__interval` | `$__interval + S` | `4×S` | `$__rate_interval` |
| --- | --- | --- | --- |
| `5s` | 20s | 60s | **60s** |
| `10s` | 25s | 60s | **60s** |
| `30s` | 45s | 60s | **60s** |
| `1m` | 75s | 60s | **75s** |
| `5m` | 5m15s | 60s | **5m15s** |
| `15m` | 15m15s | 60s | **15m15s** |

Các giá trị trong bảng là **ví dụ tính toán lý thuyết**, không khẳng định Grafana của bạn luôn chọn chính xác các giá trị `$__interval` tương ứng với mỗi zoom.

### 6.3. Vì sao cộng thêm một scrape interval?

Với query_range `step=1m`, nếu dùng `rate(counter[1m])` tại mốc T và T+1m, hai range windows về cơ bản **chạm nhau**. Do chọn mẫu theo biên của range selector và do scrape timestamp không trùng hoàn toàn với mốc query, một lần tăng Counter sát ranh giới có thể không được phản ánh đúng theo các cửa sổ liền nhau.

`$__rate_interval` có khuynh hướng **chồng lấp** các cửa sổ thêm khoảng một scrape interval:

~~~text
Tại T:       [========== W ==========]
Tại T+Δ:                [========== W ==========]
                               ← overlap →
~~~

Điều này giúp giảm hiện tượng mất các khoảng tăng Counter giữa các điểm khi bạn zoom ra. **Nó không thể khôi phục những biến động chưa bao giờ được scrape** hoặc khắc phục scrape gaps dài bất thường.

### 6.4. Min step ảnh hưởng đến S mà Grafana dùng

Nếu Prometheus **thực sự scrape mỗi 30s** nhưng Grafana data source giả định `S=15s`, `$__rate_interval` có thể chỉ 60s ở độ phân giải ngắn, dễ thiếu samples khi có jitter/missed scrapes. Cấu hình **Min step** cho query hoặc thông số scrape interval data source cho đúng mới giúp kết quả ổn định.

Ngược lại, nếu Prometheus scrape thật 5s nhưng Grafana được cấu hình `S=1m`, biến rate interval có thể thành ≥4 phút, làm mượt bất thường dù raw data có độ phân giải cao. **Đúng cấu hình quan trọng hơn mặc định.**

### 6.5. Min interval không nhất thiết sửa được rate interval

Một điểm dễ nhầm: **Min interval** của panel có thể giới hạn auto step/`$__interval`, nhưng **không phải cách chuẩn để thay đổi giá trị scrape interval `S` mà `$__rate_interval` tham chiếu**. Nếu muốn sửa giả định scrape interval, dùng **Min step** ở Prometheus query editor hoặc cấu hình tương ứng của data source (tùy phiên bản Grafana).

Đừng tăng Min interval từ 5s lên 1m rồi kết luận `$__rate_interval` chắc chắn đã hiểu target scrape mỗi 1m. Hãy xem **Query Inspector** để biết thực tế.

### 6.6. Không dùng biến Grafana trong Prometheus alerting rule

~~~yaml
# SAI: Prometheus không nội suy built-in variables của Grafana.
groups:
  - name: bad-example
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total[$__rate_interval]) > 10
~~~

Trong rules của Prometheus, chọn cửa sổ cố định được review theo SLO và scrape interval:

~~~yaml
groups:
  - name: valid-example
    rules:
      - alert: HighErrorRate
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          ) > 10
        for: 5m
~~~

Trong Grafana visualization, `$__rate_interval` mang lại lợi thế khi đổi zoom; trong rules, **ngữ nghĩa cảnh báo phải cố định**, không phụ thuộc bề rộng panel người xem.

## 7. `$__range`, `$__range_s` và `$__range_ms`

### 7.1. Chúng đại diện cho khoảng dashboard đang chọn

~~~text
Dashboard time range: Last 6 hours

$__range     → 6h
$__range_s   → 21600
$__range_ms  → 21600000
~~~

Ba biến này cùng biểu diễn **độ dài time range đã chọn**, nhưng khác **định dạng/đơn vị**:

- `$__range`: chuỗi duration dùng được trong PromQL range selector.
- `$__range_s`: số giây.
- `$__range_ms`: số mili giây.

Chúng **không** đại diện cho giá trị của một Counter, không phải khoảng scrape và cũng không phải query step.

### 7.2. Dùng $__range cho tổng request trong toàn khoảng dashboard

Đối với một Stat panel đặt **Instant query**, biểu thức:

~~~promql
sum by (service) (
  increase(http_requests_total{job="app-http"}[$__range])
)
~~~

trả **ước lượng số requests tăng trên cả khoảng thời gian panel**, không phải RPS.

Khi dashboard đổi từ Last 1h sang Last 24h, Grafana thay `$__range` tương ứng. Đặt chế độ **Instant** khi muốn một con số KPI gắn với thời điểm kết thúc khoảng đã chọn.

Nếu dùng cùng biểu thức trong **time series/range query**, mỗi mốc trên đồ thị lại tính **một cửa sổ trượt dài bằng toàn bộ time range của dashboard**. Kết quả lúc đó **không phải một cột tổng của mỗi bucket thời gian**; cần chọn query mode đúng mục tiêu.

### 7.3. Không dùng rate × số giây như phép đếm chính xác

~~~promql
# Xấp xỉ từ rate ở một mốc, không phải tổng thật trong dashboard range.
sum(rate(http_requests_total[5m])) * $__range_s
~~~

Đây là cách lấy **RPS trung bình của 5 phút gần nhất** nhân số giây toàn dashboard. Nếu traffic đã dao động trong 24 giờ, biểu thức có thể khác rất nhiều so với `increase(counter[24h])`.

Muốn “bao nhiêu requests trong khung được chọn”, dùng `increase(...[$__range])` trên Counter series và tổng hợp sau đó. Vẫn nhớ `increase()` là mức tăng **ước lượng từ samples**, có thể không nguyên do ngoại suy.

### 7.4. Một số trường hợp dùng giây hoặc mili giây

Nếu cần chuyển một mức tăng Counter thành **requests/giây trung bình của toàn dashboard window**:

~~~promql
sum by (service) (
  increase(http_requests_total{job="app-http"}[$__range])
)
/
$__range_s
~~~

Phép chia cho `$__range_s` dùng tổng thời lượng (giây), kết quả RPS bình quân của **toàn khoảng**. Khác với một chuỗi `rate(...[$__rate_interval])` có thể lên xuống theo thời gian.

`$__range_ms` hữu ích trong những biểu thức hoặc API cần mili giây; không dùng nó như thể là duration hợp lệ đã có unit.

## 8. Bảng lựa chọn biến theo mục đích

| Mục đích | Biểu thức gợi ý trong Grafana | Lưu ý |
| --- | --- | --- |
| Biểu đồ RPS của Counter | `sum(rate(counter[$__rate_interval]))` | Rate riêng từng series rồi mới sum |
| RPS phân nhóm service/route | `sum by(service,route)(rate(counter[$__rate_interval]))` | Dùng route template, giới hạn cardinality |
| Tỷ lệ lỗi 5xx | `sum(rate(5xx[$__rate_interval])) / sum(rate(all[$__rate_interval]))` | Cùng mẫu số, scope và labels |
| Mean latency từ histogram | `sum(rate(metric_sum[$__rate_interval])) / sum(rate(metric_count[$__rate_interval]))` | Seconds/request, không phải p95 |
| p95 classic histogram | `histogram_quantile(0.95,sum by(service,le)(rate(metric_bucket[$__rate_interval])))` | Giữ `le` trước `histogram_quantile` |
| Gauge làm mượt theo auto window | `avg_over_time(gauge[$__interval])` | Có thể rỗng nếu window thiếu samples |
| Số events của toàn time range | `sum(increase(counter[$__range]))`, Instant | Số events ước lượng |
| RPS bình quân của toàn time range | `sum(increase(counter[$__range])) / $__range_s`, Instant | Bình quân toàn khung, không phải RPS tức thời |
| Stat hiển thị Gauge hiện tại | `gauge`, Instant | Không cần `rate` |
| Cảnh báo của Prometheus | `rate(counter[5m])` và `for` | Không dùng biến Grafana trong rule file |

Các tên `counter`, `gauge`, `metric_sum`, `metric_count`, `metric_bucket` và `5xx` trong bảng là **ký hiệu**, không phải metric names bạn có thể copy nguyên. Các mục sau đưa truy vấn hoàn chỉnh theo metric ví dụ.

## 9. Các query thực tế: throughput, error ratio, p95 và SLI

Giả sử có Counter `http_requests_total` và classic histogram `http_request_duration_seconds` với labels `service,route,method,status,instance`.

### 9.1. RPS theo service/route/method

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

Nếu người dùng chọn time range 15 phút, query step có thể nhỏ, `$__rate_interval` được nội suy thành một cửa sổ ít nhất theo giả định scrape. Nếu chọn 30 ngày, Grafana có thể tăng `step` và rate interval cho độ phân giải thích hợp.

**Không nhầm:** route label có thể là `uri` trong Spring Boot/Micrometer hoặc `handler` trong exporter khác. Chạy raw selector để kiểm tra tên label thực, không sửa metric name đoán mò.

### 9.2. 5xx RPS và error ratio

~~~promql
# 5xx requests/giây.
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
~~~

~~~promql
# Fraction 0–1 theo service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

Đối với một service có **0 traffic**, mẫu số có thể bằng 0, ratio có thể `NaN`; nếu Counter 5xx không có series thì tử số có thể absent và ratio rỗng. **Không** định dạng No data thành 0% rồi kết luận availability tốt. Xem thêm `up`, target inventory và data freshness.

### 9.3. p95 HTTP latency từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app-http",
      environment="prod"
    }[$__rate_interval])
  )
)
~~~

`histogram_quantile()` nhận các **cumulative bucket rates** và nội suy phân vị; kết quả đơn vị **giây** nếu histogram đo duration giây. Trong classic histogram, cần **giữ label `le`** khi aggregate. Không tính `avg(p95_by_instance)` để suy ra p95 của toàn dịch vụ.

Đồ thị p95 thay đổi theo cửa sổ `rate`; khi zoom ra và `$__rate_interval` tăng, p95 thể hiện **phân phối tích lũy của khoảng dài hơn tại mỗi điểm**, chứ không phải chỉ bị giảm độ phân giải đồ họa. Đây là thay đổi **ý nghĩa thống kê** cần chú ý khi so sánh screenshots ở hai time ranges.

### 9.4. SLI latency: request ≤500ms

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.5"
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

Kết quả là **fraction 0–1**. `le="0.5"` chỉ tồn tại nếu exporter công bố bucket boundary ấy. Nếu SLO yêu cầu ≤300ms nhưng metric chỉ có buckets ≤250ms và ≤500ms, không thể tính chính xác tỷ lệ ≤300ms từ chúng.

**Dashboard SLI động là công cụ khám phá; báo cáo SLO chính thức phải dùng một định nghĩa window cố định hoặc tổng good/valid events của toàn chu kỳ**, không biến SLO theo bề rộng màn hình.

### 9.5. Khi dùng recording rules

~~~promql
# Recorded RPS đã được tính tại rule evaluation cadence, ví dụ 30s.
service:http_requests:rate5m
~~~

Metric này thường là **Gauge-like series chứa giá trị RPS đã tính**, không phải raw request Counter. Không dùng `rate(service:http_requests:rate5m[$__rate_interval])` để tính traffic: đó là **tốc độ thay đổi của rate**, lại áp semantics xử lý Counter reset vào một loại dữ liệu không phải Counter.

Nếu cần một đường mượt từ recording rate, có thể:

~~~promql
avg_over_time(service:http_requests:rate5m[$__interval])
~~~

nhưng phải hiểu đây là **trung bình của recorded RPS values**, không phải tính lại toàn bộ raw request rates chính xác. Các rule samples có thể thiếu do missed evaluations, nên kết quả còn tùy data coverage.

## 10. Zoom, làm mượt và biến động thật: bẫy quan sát

### 10.1. Step thưa và range dài là hai dạng mất chi tiết khác nhau

**Step thưa:** Prometheus chỉ đánh giá query ở một số mốc; biến động giữa các mốc **không có điểm kết quả**. Nếu biểu thức là instant `gauge`, spike 10 giây giữa hai mốc cách nhau 15 phút có thể hoàn toàn không xuất hiện.

**Rate range dài:** mỗi điểm là kết quả tính từ **nhiều samples trong một cửa sổ**, nên một spike ngắn có thể bị **pha loãng vào trung bình**.

Hai hiện tượng có thể xảy ra cùng lúc khi xem khung thời gian dài. Zoom vào có thể thay đổi cả `step` lẫn `$__rate_interval`, vì vậy hai đường nhìn khác nhau **không nhất thiết chứng minh một bên sai**.

### 10.2. Biểu đồ Max của Gauge không phục hồi spikes không được scrape

Đối với Gauge CPU/memory, `max_over_time(gauge[5m])` lấy giá trị lớn nhất **trong các raw samples có mặt** ở cửa sổ. Nó có thể làm spike đã được scrape xuất hiện trong phạm vi cửa sổ dài hơn:

~~~promql
max_over_time(process_resident_memory_bytes[5m])
~~~

Nhưng nếu biến động xảy ra hoàn toàn **giữa hai scrapes**, TSDB không có sample phản ánh peak; `max_over_time` không thể đo lại dữ liệu chưa từng tồn tại.

### 10.3. Một giá trị Max trong Grafana không phải max toàn history

Panel Grafana có thể hiển thị reducer **Max** trên các điểm kết quả query_range. Nếu query step quá thưa, nhiều peak trong raw data không nằm ở những mốc kết quả ấy. Max của **các điểm được query trả về** có thể nhỏ hơn max của **mọi raw samples** trong khung.

Để hỏi chính xác hơn “max của Gauge trong 6 giờ từ các samples đã thu thập”, dùng một **Instant query**:

~~~promql
max_over_time(process_resident_memory_bytes[$__range])
~~~

Và chỉ khi cần gộp across instances thì áp dụng aggregation phù hợp. Kết quả vẫn bị giới hạn bởi sample coverage và retention.

### 10.4. Thời gian lưu trữ, downsampling và remote backend

Trong hệ thống dùng Prometheus TSDB local, raw samples chỉ còn trong retention được cấu hình. Với remote storage/downsampling, query một năm có thể trả dữ liệu ở độ phân giải thấp hơn, tùy backend. **Tăng Grafana Max data points không thể khôi phục raw samples đã bị retention xóa**.

Nếu dashboard gặp “No data” chỉ khi chọn 90 ngày, xác minh retention/raw data và query backend trước khi thay rate window.

## 11. Lab end-to-end: hai exporters, Prometheus và Grafana

Lab mô phỏng hai instances của cùng dịch vụ checkout. Mỗi 5 giây, chúng tăng request Counter và ghi latency histogram. Bạn sẽ:

1. Xem raw Counter cùng các labels `service,instance,route,method,status`.
2. Đọc RPS từ `rate[1m]`, so với giá trị toán học kỳ vọng.
3. Dựng Grafana Time series panels bằng `$__rate_interval`.
4. Thay time range, Max data points và Min interval rồi quan sát query step.
5. Thử `rate[5s]` để thấy vấn đề thiếu samples với scrape 10s.
6. Thử `increase(...[$__range])` trên Stat panel.
7. Đọc p95 và SLI ≤500ms từ histogram, đối chiếu bảng dữ liệu tổng hợp.
8. Phân biệt rỗng vì exporter dừng với “traffic thật bằng 0”.

**Giới hạn:** lab dùng synthetic observations, không tạo HTTP business requests thực tế. Dữ liệu gần tuần hoàn 5s, vì vậy những con số RPS kiểm thử là xấp xỉ; nhịp thực có jitter từ Python scheduler, scrape và rate extrapolation.

### 11.1. Số liệu đầu vào

Mỗi tick 5 giây:

| Exporter | Route | Method | Status | Duration | Số quan sát/tick |
| --- | --- | --- | --- | --- | ---: |
| `api-a` | `/api/orders/{id}` | GET | 200 | 0,08s | 40 |
| `api-a` | `/api/checkout` | POST | 200 | 0,18s | 10 |
| `api-a` | `/api/checkout` | POST | 500 | 0,80s | 2 |
| `api-b` | `/api/orders/{id}` | GET | 200 | 0,12s | 60 |
| `api-b` | `/api/checkout` | POST | 200 | 0,45s | 15 |
| `api-b` | `/api/checkout` | POST | 500 | 1,20s | 5 |

Suy ra:

~~~text
api-a: (40 + 10 + 2) / 5 = 10.4 RPS
api-b: (60 + 15 + 5) / 5 = 16.0 RPS
Tổng: (52 + 80) / 5 = 26.4 RPS

5xx: (2 + 5) / 5 = 1.4 RPS
5xx ratio: 7 / 132 = 5.303%

Duration <=500ms:
  40 + 10 + 60 + 15 = 125 / 132 = 94.697%
~~~

Các con số này là **kỳ vọng của mô hình**; không phải kết quả của một lệnh đã chạy trong máy.

### 11.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, Histogram, start_http_server

PROFILE = os.getenv("PROFILE", "a")

# route, method, status, seconds, observations_per_tick
PROFILES = {
    "a": [
        ("/api/orders/{id}", "GET", "200", 0.08, 40),
        ("/api/checkout", "POST", "200", 0.18, 10),
        ("/api/checkout", "POST", "500", 0.80, 2),
    ],
    "b": [
        ("/api/orders/{id}", "GET", "200", 0.12, 60),
        ("/api/checkout", "POST", "200", 0.45, 15),
        ("/api/checkout", "POST", "500", 1.20, 5),
    ],
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be a or b")

counter = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests emitted every five seconds.",
    ["route", "method", "status"],
)
histogram = Histogram(
    "demo_http_request_duration_seconds",
    "Synthetic HTTP request duration in seconds.",
    ["route", "method", "status"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0),
)

events = []
for route, method, status, seconds, quantity in PROFILES[PROFILE]:
    labels = dict(route=route, method=method, status=status)
    c = counter.labels(**labels)
    h = histogram.labels(**labels)
    events.append((c, h, seconds, quantity))

start_http_server(8000, addr="0.0.0.0")

while True:
    for c, h, seconds, quantity in events:
        c.inc(quantity)
        for _ in range(quantity):
            h.observe(seconds)
    time.sleep(5)
~~~

`Counter("demo_http_requests")` được Python client xuất dưới tên metric `demo_http_requests_total`; histogram `demo_http_request_duration_seconds` xuất classic series `_bucket`, `_sum` và `_count`. Nếu client thay đổi naming qua version, xác minh từ `/metrics` trong lab.

### 11.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Target addresses `api-a:8000`/`api-b:8000` trở thành nhãn `instance`. Nhãn `service="checkout"` được Prometheus gắn từ static targets, không thêm vào Python code. Scrape interval ở job này là **10s** vì kế thừa `global.scrape_interval`.

### 11.4. File `datasource.yml`: Grafana data source provisioning

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true
    jsonData:
      timeInterval: 10s
~~~

Đây là datasource provisioning cho Grafana. `url` dùng hostname **nội bộ Compose** vì Grafana chạy trong container cùng network với Prometheus. Trường `jsonData.timeInterval` trong cấu hình data source này thể hiện **scrape interval được Grafana giả định** là 10s; hãy đối chiếu với phiên bản Grafana đang dùng và kiểm tra data source settings UI sau provision. Không thay đổi `prometheus.yml` chỉ bằng cách sửa datasource của Grafana.

### 11.5. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: a
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: b
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
    volumes:
      - ./datasource.yml:/etc/grafana/provisioning/datasources/datasource.yml:ro
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"
    depends_on:
      - prometheus

volumes:
  prometheus-data:
  grafana-data:
~~~

**Chỉ dùng trong lab local:** Grafana có mật khẩu minh họa được công khai trong bài; port 3000 chỉ bind `127.0.0.1` để giảm phơi bày. Không dùng credential này, image `latest` hoặc việc cài dependencies lúc boot cho production. Production cần secrets, image pinning, TLS/auth, quyền truy cập và network policy phù hợp.

### 11.6. Chạy các containers

Trong thư mục chứa năm file trên:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose logs --tail=40 grafana

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Mở:

~~~text
Prometheus: http://127.0.0.1:9090/
Prometheus Targets: http://127.0.0.1:9090/targets
Grafana: http://127.0.0.1:3000/
~~~

Đăng nhập Grafana bằng credentials chỉ dành cho lab. Mở **Connections → Data sources**, xác minh Prometheus data source `Prometheus` đã có. Thử một query với data source này; nếu container chưa lên cùng lúc, kiểm tra logs và network. Exporters cài Python package lúc start nên có thể cần vài chu kỳ scrape mới UP.

### 11.7. Bước A — Xác nhận raw samples trước khi Grafana

Trong Prometheus **Table**:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

demo_http_request_duration_seconds_bucket{
  job="app-http",le="0.5"
}
~~~

Hai series `up` cho targets phải bằng 1 khi scrape thành công. Mỗi exporter có Counter series theo tổ hợp `route,method,status` và classic histogram buckets. Tập trung vào **timestamp/value** của Counter: chúng tăng tích lũy sau mỗi tick 5 giây.

### 11.8. Bước B — RPS từ Prometheus query cố định

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http"
  }[1m])
)
~~~

Kỳ vọng gần **26,4 RPS** sau khi có đủ samples; query theo instance:

~~~promql
sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng khoảng **10,4 RPS** và **16,0 RPS**. Nếu lúc mới mở query chưa có dữ liệu, đừng đổi ngay thành `rate[5s]`; kiểm tra target UP và đủ samples trong 1 phút.

### 11.9. Bước C — Grafana Time series với rate_interval

Trong Grafana, tạo dashboard mới hoặc vào **Explore**, chọn data source `Prometheus`, nhập:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http"
  }[$__rate_interval])
)
~~~

Chọn time range **Last 15 minutes**, visualization **Time series**, unit requests/second. Với scrape interval 10s và auto step phù hợp, `$__rate_interval` thường không nhỏ hơn **40s** trong cấu hình đúng.

So sánh hai câu ở cùng panel/range:

~~~promql
# A: cửa sổ cố định.
sum(rate(demo_http_requests_total[1m]))

# B: Grafana auto rate window.
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

Giữ cùng filter `job="app-http"` nếu query production còn metrics khác; trong lab, metric này chỉ do hai exporters tạo. Khi zoom gần, B giữ tối thiểu khoảng 4× scrape interval; khi zoom xa, B có thể tăng cửa sổ rate để tránh tạo các đoạn rời/thiếu trên đồ thị.

### 11.10. Bước D — Chủ động tạo tình huống No data

Trong Grafana Explore, nhập:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[5s])
)
~~~

Trong lab scrape interval 10s, cửa sổ 5s quá ngắn để thường xuyên có hai samples cho `rate()`. Query có thể trả rỗng. Thử `[20s]`, `[1m]` rồi `[$__rate_interval]`. Mục tiêu là nhận ra:

- Raw Counter đang có sample.
- `up=1`.
- Query rate rỗng vì **cửa sổ không đủ samples**, không phải RPS thật bằng 0.

**Đừng** sửa mặc định toàn dashboard thành “null = 0” để làm đẹp panel: điều đó che mất lỗi chất lượng dữ liệu.

### 11.11. Bước E — Thay time range, Max data points và Min interval

Thử ba time ranges ở cùng panel: **Last 15 minutes**, **Last 1 hour**, **Last 6 hours**. Lab không thể có dữ liệu trước lúc khởi động, nên các time ranges dài có thể chứa phần lịch sử trống; không suy diễn sai về hệ thống.

Trong panel **Query options**, thay **Max data points** ví dụ 300 → 1.000, rồi thay **Min interval** từ Auto sang 30s. Mở **Query Inspector** sau mỗi lần để ghi:

| Lần thử | Time range | Max data points | Min interval | Step request | Rate interval sau nội suy |
| --- | --- | --- | --- | --- | --- |
| A | 15m | 300 | Auto | Ghi từ Inspector | Ghi từ query đã gửi |
| B | 15m | 1.000 | Auto | Ghi từ Inspector | Ghi từ query đã gửi |
| C | 15m | 1.000 | 30s | Ghi từ Inspector | Ghi từ query đã gửi |
| D | 1h | 300 | Auto | Ghi từ Inspector | Ghi từ query đã gửi |
| E | 6h | 300 | Auto | Ghi từ Inspector | Ghi từ query đã gửi |

Không điền trước các kết quả step/rate window: Grafana có thể làm tròn, alignment và tối ưu khác nhau theo phiên bản. Kết quả mong muốn là người học **tự nhìn thấy tham số thật** thay vì đoán từ bề rộng panel.

### 11.12. Bước F — Min step và scrape interval giả định

Trong Prometheus query editor, kiểm tra tùy chọn **Min step** (vị trí phụ thuộc phiên bản). Nếu phiên bản hỗ trợ, thử đặt Min step thành `30s` dù Prometheus thật scrape `10s`. Truy vấn dùng `$__rate_interval` có thể được thay bằng **cửa sổ dài hơn đáng kể** do Grafana giả định `S` lớn hơn.

Đây là **thí nghiệm cố tình đặt giả định sai** để hiểu cơ chế, không phải cấu hình cuối. Khôi phục Min step để Grafana dùng `S=10s` theo data source. Dù đặt Min step 30s, trong Prometheus `prometheus.yml` vẫn là `scrape_interval: 10s`.

### 11.13. Bước G — Stat total requests với range variable

Tạo **Stat** panel với **Instant query**:

~~~promql
sum by (service) (
  increase(demo_http_requests_total{job="app-http"}[$__range])
)
~~~

Trong Last 15 minutes (sau khi lab đã chạy đủ 15 phút), với RPS xấp xỉ 26,4, giá trị ước lượng gần:

\[
26{,}4 \times 15 \times 60=23.760\ \text{requests}.
\]

Kết quả thực chịu ảnh hưởng nhịp synthetic ticks, scrape samples và `increase()` extrapolation. Nếu lab mới chạy 5 phút mà panel đang chọn Last 15 minutes, metric **không có đầy đủ lịch sử 15 phút**; khi ấy không kỳ vọng giá trị bằng 23.760.

Đổi range sang Last 1 hour rồi quan sát Stat thay đổi. Đừng gọi `sum(rate(...[1m])) × 3600` là “tổng một giờ” nếu traffic có thể không cố định trong cả giờ.

### 11.14. Bước H — Histogram p95 và latency SLI

Trong Grafana Time series, p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="app-http"
    }[$__rate_interval])
  )
)
~~~

Tỷ lệ observations ≤500ms:

~~~promql
sum by (service) (
  rate(demo_http_request_duration_seconds_bucket{
    job="app-http",le="0.5"
  }[$__rate_interval])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count{
    job="app-http"
  }[$__rate_interval])
)
~~~

Với synthetic observations:

~~~text
Tổng observations/tick = 132
≤0.5s = 125
≤1.0s = 127
≤2.0s = 132
SLI fast ratio = 125/132 ≈ 0.94697 (94.697%)
~~~

Vị trí p95 nằm gần observation thứ `0.95×132=125.4`, thuộc classic bucket `(0.5,1.0]`. Nội suy tuyến tính cho ước lượng:

\[
\widehat{p95}
\approx 0{,}5+
\frac{125{,}4-125}{127-125}\,(1{,}0-0{,}5)
\approx 0{,}6\ \mathrm{s}.
\]

Đây là **p95 ước lượng dựa trên bucket boundaries**, không phải p95 chính xác của các duration gốc. Khi zoom thay đổi `$__rate_interval`, kết quả quantile có thể thay đổi vì cửa sổ phân phối được hợp nhất khác đi.

### 11.15. Bước I — Tìm dữ liệu qua Prometheus API

Đọc một instant query trực tiếp từ Prometheus HTTP API:

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_http_requests_total{job="app-http"}[1m]))'
~~~

Kết quả trả `data.resultType="vector"` cho instant query. `query_range` là API khác và yêu cầu các tham số `query,start,end,step`. Grafana sẽ dùng API phù hợp với chế độ query và time range. **Query Inspector** giúp lấy chính xác request/query sau khi Grafana đã nội suy variables mà không cần tự đoán timestamp Unix.

### 11.16. Bước J — Kiểm tra sự khác biệt “No data” và “0 traffic”

Trong **lab cô lập**, dừng một exporter:

~~~bash
docker compose stop api-b
~~~

Xem:

~~~promql
up{job="app-http"}

sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

`up{instance="api-b:8000"}` sẽ trở thành 0 nếu Prometheus tiếp tục quản lý target nhưng scrape thất bại. Các series request Counter có thể stale, và một số range queries còn thấy samples cũ trong cửa sổ. Không kết luận từ việc một RPS series biến mất rằng **mọi requests của dịch vụ đã dừng**: trong hệ thống thật, exporter có thể hỏng mà application vẫn xử lý traffic.

Khởi động lại:

~~~bash
docker compose start api-b
~~~

Counter reset khi process khởi động lại; `rate()` trên từng series xử lý reset nhận diện được. Trong giai đoạn ngay sau restart, query có thể tạm thiếu hai samples và trở về rỗng; cần chẩn đoán bằng `up`, timestamp và sample counts.

### 11.17. Dọn lab

~~~bash
docker compose down
~~~

Theo mặc định, lệnh này **không xóa** named volumes `prometheus-data` và `grafana-data`, nên dữ liệu TSDB/dashboards có thể còn ở lần chạy sau. Không sử dụng thao tác xóa volumes đối với dữ liệu cần giữ.

## 12. Query Inspector: nhìn thấy PromQL và step thực sự

### 12.1. Mở ở đâu?

Trong một Grafana panel hoặc Explore (tùy phiên bản):

1. Chạy query và mở **Query Inspector** / phần inspect query.
2. Xem biểu thức PromQL **sau khi variables được nội suy**.
3. Xem URL/API request tới Prometheus và các tham số `start`, `end`, `step` nếu là range query.
4. Xem response JSON/data frames cùng số series/points và thời gian request.
5. Đối chiếu các query A/B ở cùng mốc thời gian, tránh so snapshots lệch phút/giờ.

Ví dụ query trước nội suy:

~~~promql
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

Trong một cấu hình cụ thể có thể thành:

~~~promql
sum(rate(demo_http_requests_total[1m]))
~~~

Nếu đang có một câu query thực tế khác như `[5m15s]`, hãy **tin request Inspector**, không đoán theo bảng công thức. Phiên bản Grafana, Min step, auto interval và time range có thể ảnh hưởng output cuối.

### 12.2. Những trường quan trọng trong request

| Trường | Ý nghĩa | Lỗi vận hành thường gặp |
| --- | --- | --- |
| `query` | PromQL đã được Grafana nội suy | Nhầm metric name/label, biến chưa nội suy đúng |
| `start` | Thời điểm bắt đầu range | Người dùng đang xem khung không có dữ liệu |
| `end` | Thời điểm kết thúc range | Mốc kết thúc không phải hiện tại hoặc dùng offset |
| `step` | Khoảng các mốc evaluation | Quá thưa làm mất điểm peak giữa các mốc |
| `resultType` | Vector/matrix/scalar/string tùy API | Nhầm Stat instant với Time series range |
| `warnings` / `infos` | Các chú giải bất thường từ Prometheus API | Bỏ qua lỗi về sample types/histogram |
| Response status | Query thành công hay bị lỗi | Nhầm HTTP/network error với No data |

Prometheus thường biểu diễn timestamps theo Unix epoch (giây, có thể số thập phân) trong API. Grafana hiển thị theo múi giờ dashboard/browser được chọn. **Múi giờ hiển thị** không tự làm đổi timestamp samples trong TSDB; nếu xem ngày hôm qua ở hai timezone khác nhau, hãy kiểm tra start/end thực để so sánh cùng thời điểm.

### 12.3. Lập phép thử so sánh có kiểm soát

Để xác định điểm khác nhau do `W` hay `step`:

1. **Giữ nguyên start/end/step**, thay `rate[1m]` bằng `rate[5m]` → đo riêng ảnh hưởng của **cửa sổ rate**.
2. **Giữ nguyên expr `rate[5m]` và start/end**, thay step (qua query options/API) → đo riêng ảnh hưởng của **độ phân giải kết quả**.
3. **Giữ nguyên query options**, thay dashboard time range → cả auto step lẫn `$__rate_interval` có thể thay đổi; không dùng bước này để quy kết một nguyên nhân duy nhất.

Để kiểm chứng kỹ hơn, lưu JSON requests/responses đã quan sát được trong công cụ điều tra của bạn. Bài này không tự tạo hay chạy file kiểm thử trong module.

## 13. Những lỗi chọn thời gian dẫn đến sai lệch SLI và alert

### 13.1. Availability ratio được lấy trung bình theo thời gian

Giả sử phút A có 100 requests với 100 thành công; phút B có 10.000 requests và 9.000 thành công. Availability mỗi phút:

~~~text
A = 100/100 = 100%
B = 9000/10000 = 90%
Avg hai tỷ lệ = 95%
~~~

Nhưng request-based availability toàn kỳ:

\[
\frac{100+9000}{100+10000}
=\frac{9100}{10100}
\approx90{,}099\%.
\]

**Không lấy `avg_over_time(availability_ratio[24h])` rồi tuyên bố đó là tỷ lệ theo requests của cả ngày** khi lưu lượng giữa các khoảng khác nhau. Muốn SLI toàn khoảng chọn, tính **tổng good events / tổng valid events** với `increase()` thích hợp trên Counters gốc.

### 13.2. Rate window linh hoạt không thay thế window SLO cố định

Trong dashboard, `$__rate_interval` thích hợp cho biểu đồ điều tra RPS/p95 khi zoom. Nhưng:

- SLO “99,9% requests trong 30 ngày” cần **tổng good/valid của cửa sổ 30 ngày**.
- Multiwindow burn-rate alert cần **cửa sổ cụ thể** như 5m/1h hoặc 30m/6h được thiết kế theo SLO.
- Recording rules và alerting rules trong Prometheus không chạy với Grafana variables.

Không lấy một screenshot p95 đổi theo zoom để tuyên bố đã đạt/vi phạm SLO trong toàn chu kỳ.

### 13.3. Query step quá lớn có thể bỏ qua ngưỡng alert ngắn

Grafana panel Last 30 days với step 30m có thể không hiển thị spike kéo dài 5m. Điều đó **không** có nghĩa Alertmanager đã không gửi page. Prometheus alerting rule evaluator dùng evaluation cadence riêng và expression window cố định.

Để điều tra incident, dùng timestamp alert start/end và zoom đúng khung hoặc truy vấn raw/recorded metrics với độ phân giải thích hợp, thay vì kiểm tra chỉ đồ thị tháng.

### 13.4. Mẫu thiếu và 0 không được coi tương đương

| Trạng thái | Query trả về | Cách diễn giải |
| --- | --- | --- |
| Counter có samples, không tăng | `rate ≈0` | Có dữ liệu, có thể không có request mới |
| Counter thiếu ≥2 samples trong W | Vector rỗng | Không đủ dữ liệu để tính `rate` |
| Target được quản lý, scrape thất bại | `up=0` | Không xác nhận business traffic thật bằng 0 |
| Target biến mất khỏi discovery | `up` không có series phù hợp | Có thể thiếu coverage |
| Denominator ratio bằng 0 | `0/0 = NaN` | Không có traffic để ước lượng tỷ lệ |
| Numerator absent, denominator có | Phép chia vector có thể rỗng | Cần xác định có zero hay chưa instrument label combination |

Không dùng `or vector(0)` như “cách chữa No data” phổ quát. Một sample vector 0 không nhãn có thể không match service/route, và che tình trạng mất scrape thực sự.

## 14. Hiệu năng query, cardinality và dữ liệu nhiều chiều

### 14.1. Step nhỏ không miễn phí

Giả sử dashboard 24 giờ, step 15s:

\[
\frac{24\times3600}{15}=5.760
\]

mốc đánh giá mỗi series, chưa tính điểm đầu/cuối. Nếu kết quả có 1.000 series thì có thể gần **5,76 triệu điểm kết quả**, tốn Prometheus query CPU, network và bộ nhớ trình duyệt.

Nếu tăng step lên 2 phút:

\[
\frac{24\times3600}{120}=720
\]

mốc mỗi series. Tuy nhiên step lớn hơn có thể bỏ qua các thay đổi ngắn; phải cân bằng **khả năng đọc** với **chi phí truy vấn**.

### 14.2. Rate range quá lớn làm số raw samples cần đọc tăng

`rate(metric[1h])` đánh giá tại hàng nghìn mốc gần nhau sẽ đọc các cửa sổ lớn chồng lấp, tăng chi phí xử lý tùy engine và caching. Với metric có cardinality cao và nhiều panels cùng gọi, nguồn Prometheus có thể bị nặng dù điểm vẽ cuối không nhiều.

Tránh tạo mỗi panel một PromQL quét toàn cluster nếu chỉ cần `service="checkout",environment="prod"`. Filter phạm vi thích hợp **trước** aggregation; cân nhắc recording rules khi biểu thức tốn kém và dùng lại thường xuyên.

### 14.3. Một histogram cũng nhân số series

Classic histogram có `N` finite bucket bounds, một bucket `+Inf` và các series `_sum`, `_count`, xấp xỉ **N+3 series trên mỗi bộ labels**. Nếu có 20 route templates × 5 methods × 5 status classes × 10 instances, đó là 5.000 bộ labels. Với `N=5`:

\[
5.000 \times (5+3)=40.000\ \text{series}
\]

chỉ cho một histogram. Mở dashboard 30 ngày với step 5s không khắc phục cardinality; ngược lại có thể làm query tốn kém.

Không dùng raw URL, user ID, email, request ID, session ID hoặc tokens trong labels. `route` nên là **template** `/orders/{id}`, không phải `/orders/12345`.

### 14.4. Recording rules không khôi phục lịch sử

Nếu dùng recording rule `service:http_requests:rate5m` để tăng tốc dashboard, series đó **chỉ có samples từ khi rule được đánh giá**, không tự hồi điền lịch sử thô. Một panel 30 ngày có thể mất phần đầu khi bạn vừa tạo rule hôm nay.

Nếu cần lịch sử dài hạn ở độ phân giải ổn định, hoạch định retention và rollup sớm. Đừng tạo rule mới rồi coi dữ liệu 30 ngày tự xuất hiện. Với SLI ratio, lưu numerator và denominator có thể gộp đúng thay vì chỉ lưu average các tỷ lệ theo thời gian.

## 15. Troubleshooting: bảng phân biệt “No data”, đường mượt, mất spike

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| Grafana RPS rỗng nhưng Counter thô có | `$__interval` thành range quá ngắn cho `rate` | Dùng `$__rate_interval`, xem Inspector, kiểm tra scrape cadence |
| `rate[5s]` rỗng khi scrape 15s | Thiếu hai samples | Dùng W≥vài lần S, kiểm tra `count_over_time` |
| Vừa startup panel No data | Chưa scrape đủ samples/metric chưa được khởi tạo | `up`, raw series, chờ đúng chu kỳ cần thiết trong bài thực hành |
| Grafana time range 30 ngày chỉ có 1 ngày | Metric mới hoặc retention không đủ | Xem thời điểm series bắt đầu, raw retention |
| Dashboard zoom ra làm mất spike | Step thưa hoặc rate window dài làm mượt | Inspector, zoom khung sự cố, query raw |
| Thay Max data points làm đường p95 khác | Step và `$__rate_interval` thay đổi | Cố định W/step để cô lập nguyên nhân |
| Min interval tăng nhưng rate vẫn quá ngắn | Nhầm Min interval với Min step/scrape giả định | Kiểm tra Min step và datasource scrape interval |
| Min step 60s làm p95 quá mượt khi scrape 10s | Grafana giả định S quá lớn | Khôi phục S đúng, kiểm tra Inspector |
| Grafana p95 rất lớn/NaN | Buckets thưa, thiếu `le`, 0 observations | Query raw `_bucket`, giữ `le`, xem source |
| Availability >100% | Tử/mẫu khác population hoặc mismatch labels | Giữ cùng scope, numerator là tập con denominator |
| Grafana error ratio rỗng dù chưa từng 5xx | Series 5xx chưa khởi tạo | Xem raw Counter, fallback có điều kiện theo denominator |
| Rate spike sau restart | Aggregate trước rate hoặc labels đổi | `rate()` per series, `resets`, metadata |
| RPS service thấp hơn gateway | App không thấy requests lỗi trước handler, mất target | So source-of-truth, `up`, discovery |
| Step cực nhỏ làm dashboard tải lâu | Quá nhiều evaluation points | Tăng step/Max points, recording, lọc labels |
| Query 30d timeout | Raw cardinality cao, W dài, nhiều steps | Scope, recording/remote backend, retention |
| Cùng một query khác nhau giữa panels | Time range, step, panel width, Min step, timezone | Inspector cả hai panels, so queries sau nội suy |
| Recording metric `rate(recording_rate)` cho kết quả kỳ lạ | Rate của một Gauge-like RPS | Đọc recorded RPS trực tiếp hoặc dùng avg_over_time |
| `up=0` nhưng RPS query còn giá trị | Range query còn samples cũ | Xem freshness và staleness, không coi là traffic hiện tại |
| Timestamp panel lệch vài giờ | Dashboard/browser timezone | So epoch `start/end` trong Inspector, timezone |

### 15.1. Runbook mười bước

1. **Xác định câu hỏi thật:** RPS tức thời gần đây, tổng events 24h, p95, SLI hay max Gauge?
2. **Xem metric nguồn:** Counter/Gauge/Histogram, labels thật, unit, raw samples có tăng không.
3. **Xem target:** `up`, scrape interval thực, scrape failures và timestamp samples.
4. **Mở Query Inspector:** PromQL sau nội suy, `start`/`end`, `step`, response status, warnings.
5. **Tách W và step:** dùng query với W cố định rồi đổi step; dùng step cố định rồi đổi W.
6. **Kiểm tra Grafana settings:** datasource scrape interval, query Min step, panel Min interval và Max data points.
7. **Kiểm tra reset/stale:** `rate` phải per-series trước `sum`, sample count ≥2, target inventory.
8. **Kiểm tra aggregation:** group-by đúng service/route/method, classic histogram giữ `le` trước quantile.
9. **Kiểm tra storage:** retention, recording start time, downsampling/remote backend nếu có.
10. **Đối chiếu kết quả:** Prometheus Table/API, Grafana query response và số học từ lab; sửa đúng tầng.

## 16. Câu hỏi và bài tập tự kiểm tra

1. Phân biệt scrape interval, `rate[W]`, query step và rule evaluation interval.
2. Nếu Prometheus scrape mỗi 15s, `rate(counter[10s])` có thường đủ samples không? Vì sao?
3. Query range `step=1s` có làm Prometheus tạo raw samples mỗi 1 giây không?
4. Vì sao cùng query `rate(metric[5m])` được đánh giá ở nhiều mốc khác nhau?
5. Tại sao `rate(sum(counter)[5m:])` có thể sai khi một replica reset?
6. `$__interval` do Grafana tính theo các yếu tố nào?
7. Khi panel rộng gấp đôi, `$__interval` có thể thay đổi không?
8. Vì sao `rate(counter[$__interval])` dễ trả No data khi zoom gần?
9. Viết query RPS theo `service,route,method` có dùng `$__rate_interval`.
10. Định nghĩa `$__rate_interval` theo `$__interval` và scrape interval `S`.
11. Với `S=15s` và `$__interval=10s`, `$__rate_interval` theo công thức lý thuyết là bao lâu?
12. Với `S=15s` và `$__interval=2m`, `$__rate_interval` theo công thức lý thuyết là bao lâu?
13. Vì sao Grafana cộng khoảng một scrape interval vào cửa sổ rate khi auto step lớn?
14. Phân biệt Min interval và Min step trong Grafana Prometheus query.
15. Nếu Grafana giả định scrape 60s nhưng target thật scrape 10s, điều gì có thể xảy ra với smoothing?
16. `$__range`, `$__range_s` và `$__range_ms` khác nhau thế nào?
17. Viết Stat panel hiển thị số HTTP requests tăng trong toàn khung dashboard.
18. Tại sao Stat `increase(counter[$__range])` nên dùng Instant query nếu chỉ muốn một tổng?
19. Tại sao `rate(counter[5m]) * $__range_s` không phải tổng requests cả ngày nếu traffic biến động?
20. Viết query p95 classic histogram bằng `$__rate_interval` và giải thích vì sao giữ label `le`.
21. Vì sao p95 có thể thay đổi khi zoom dù raw Counter metrics giống nhau?
22. So sánh ý nghĩa `max_over_time(gauge[5m])` và Max reducer của Grafana trên các điểm query_range.
23. Với lab, tính RPS của api-a/api-b và RPS toàn service.
24. Với lab, tính tỷ lệ HTTP 5xx và tỷ lệ latency ≤500ms.
25. Với lab, bucket ≤500ms là 125, bucket ≤1s là 127, count=132. Ước lượng p95 classic theo nội suy.
26. Khi Stop api-b, vì sao query `rate(...[1m])` có thể còn thấy samples cũ?
27. Tại sao `up=0` không chứng minh business traffic của dịch vụ bằng 0?
28. Nêu ba tham số quan trọng từ Grafana Query Inspector để kiểm tra đồ thị.
29. Với panel 24h và 900 điểm, tính bước sơ bộ từ độ phân giải.
30. Vì sao một spike 1 phút có thể biến mất trên dashboard 7 ngày?
31. Phân biệt `rate(recorded_rate[W])` và truy vấn đọc recorded RPS trực tiếp.
32. Vì sao `avg_over_time(availability_ratio[30d])` có thể sai cho request-based SLO 30 ngày?
33. Trong recording rule của Prometheus, có thể dùng `$__rate_interval` không? Thay bằng gì?
34. Kể năm tình huống “No data” khác nhau và một phép kiểm tra cho từng tình huống.
35. Nêu ba biện pháp giảm chi phí query range 30 ngày khi metrics có cardinality lớn.
36. Thiết kế quy trình thí nghiệm để tách riêng ảnh hưởng của W và step lên biểu đồ.

**Đáp án định hướng:**

- (1) Scrape lấy raw samples, W là input history, step là nhịp query evaluation, rule E là nhịp rules. (2) Thường không, cần tối thiểu hai samples.
- (3) Không. (4) Tại mỗi mốc query dùng cửa sổ dữ liệu nhìn lùi khác nhau. (5) Tổng Counter có thể che reset per-instance.
- (6) Time range, resolution, Max data points và min constraints. (7) Có. (8) W có thể nhỏ hơn S hoặc không đủ 2 samples.
- (9) `sum by(service,route,method)(rate(counter[$__rate_interval]))`. (10) `max($__interval+S,4S)`.
- (11) `max(25s,60s)=60s`. (12) `max(135s,60s)=135s=2m15s`.
- (13) Tạo overlap để giảm bỏ sót Counter increases tại biên. (14) Một cái giới hạn auto interval, một cái có thể override S giả định.
- (15) Rate window có thể dài và mượt hơn cần thiết. (16) Duration string/giây/mili giây.
- (17) `sum(increase(counter[$__range]))`. (18) Một đánh giá tại cuối range, thay vì sliding whole-range window ở mỗi điểm.
- (19) Lấy tốc độ 5 phút cuối nhân cả ngày không bằng mức tăng cả ngày. (20) `histogram_quantile(0.95,sum by(service,le)(rate(bucket[$__rate_interval])))`.
- (21) Window histogram rates tăng/giảm theo zoom. (22) Max từ raw samples trong W tại mỗi query point vs Max của returned points.
- (23) Api-a 10,4 RPS, api-b 16 RPS, tổng 26,4 RPS. (24) 5xx `7/132≈5,303%`, ≤500ms `125/132≈94,697%`.
- (25) `0.5 + (125.4−125)/(127−125)×0.5=0.6s`. (26) Range selector còn đọc samples trước khi target stale.
- (27) Metrics pipeline lỗi không có nghĩa business pipeline dừng. (28) Nội suy `query`, `start/end`, `step`.
- (29) `86400/900=96s` trước làm tròn/giới hạn. (30) Step thưa và rate smoothing. (31) Recorded rate không phải Counter.
- (32) Các khoảng traffic khác nhau, thiếu request-weighting. (33) Không; dùng cửa sổ cụ thể như `[5m]`.
- (34) Chưa đủ samples, target DOWN, target biến mất, metric mới, selector sai/label thiếu, retention hết. (35) Scope filters, recording/long-term storage, step phù hợp và giảm labels.
- (36) So hai queries W khác nhau với start/end/step cố định, sau đó giữ W cố định và đổi step; quan sát Inspector.

## 17. Checklist đưa dashboard vào vận hành

### 17.1. Phần dữ liệu nguồn

- [ ] Xác minh metric là Counter, Gauge hay Histogram; dùng đúng hàm tương ứng.
- [ ] Biết scrape interval **thực** của từng target và kiểm tra `up`/scrape errors.
- [ ] Raw series có nhãn `service,route,method,status,instance` đúng và có giá trị thực.
- [ ] Đã chuẩn hóa route template, không dùng raw IDs/PII trong labels.
- [ ] Có đủ samples trong W, không coi vector rỗng là rate 0.
- [ ] Counter reset được xử lý bằng `rate` trước `sum`.

### 17.2. Phần Grafana query và thời gian

- [ ] Hiểu dashboard time range, query step và range window là ba tham số khác nhau.
- [ ] Dùng `$__rate_interval` cho Counter `rate()`/`increase()` trong visualization khi auto range có ý nghĩa.
- [ ] Dùng `$__interval` đúng mục đích auto-resolution/smoothing, không coi nó là scrape cadence.
- [ ] Datasource scrape interval/Min step phù hợp nguồn thực; không nhầm Min interval với Min step.
- [ ] Kiểm tra Max data points và Min interval có tác động gì khi zoom.
- [ ] Mở Query Inspector để xác minh PromQL đã nội suy, `start/end/step`.
- [ ] Với tổng events toàn dashboard, dùng `increase(counter[$__range])` và Instant query.
- [ ] Với Stat SLI toàn cửa sổ, tính tổng numerator/denominator thay vì average các tỷ lệ.
- [ ] Trong Prometheus recording/alerting rules, dùng W cố định, **không** dùng biến Grafana.
- [ ] Timezone dashboard được xác nhận khi điều tra timestamps sự cố.

### 17.3. Phần hiệu năng và chất lượng vận hành

- [ ] RPS, p95, error ratio và SLI có cùng nguồn, scope labels, units và cửa sổ được định nghĩa rõ.
- [ ] Đã nhìn đồ thị zoom gần và zoom xa, hiểu khả năng mất spike khi step thưa.
- [ ] Không suy luận “không xảy ra spike” chỉ từ dashboard độ phân giải thấp.
- [ ] Kiểm tra Grafana No data/Null policy không che mất scrape failures.
- [ ] Theo dõi query latency, TSDB series count, retention và downsampling nếu có.
- [ ] Dùng recording rules cho queries nặng nhưng hiểu rule không tự tạo prehistory.
- [ ] Không đặt alerting/SLI theo time range của người xem dashboard.
- [ ] Có runbook xác định nhanh lỗi do metric, PromQL, Grafana interpolation hay storage.

## 18. Nguồn tham khảo chính thức và kết luận

Các cách nội suy và tên tùy chọn có thể thay đổi theo phiên bản Grafana. Đối chiếu với tài liệu chính thức của **phiên bản hiện hành trong hệ thống**:

- [Grafana — Global variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables) — `$__interval`, `$__interval_ms`, `$__range` và các biến thời gian.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — Prometheus query editor, Min step và data source settings.
- [Grafana — Query editor and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — `$__rate_interval` và nội suy PromQL.
- [Grafana — $__rate_interval for Prometheus rate functions](https://grafana.com/blog/2020/09/28/new-in-grafana-7.2--rate_interval-for-prometheus-rate-queries-that-just-work/) — lý do có cửa sổ tối thiểu và overlap.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — đọc truy vấn và phản hồi thực.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — range selectors, instant/range vectors, query evaluation.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `irate`, `avg_over_time`, `histogram_quantile`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query` và `/api/v1/query_range` với `start/end/step`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — chu kỳ rule evaluation và recorded metric semantics.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — retention và giới hạn lịch sử TSDB.

**Kết luận:** Khi Grafana vẽ dữ liệu Prometheus, phải tách **scrape cadence** (raw samples), **rate range W** (tính tốc độ trong một cửa sổ) và **query step Δ** (các mốc kết quả), đồng thời nhớ **dashboard time range** chỉ xác định phạm vi người xem. `$__interval` phục vụ auto-resolution; `$__rate_interval` chọn cửa sổ Counter rate phù hợp với độ phân giải và scrape interval Grafana giả định; `$__range` biểu diễn toàn bộ khoảng dashboard. **Đừng dùng biến Grafana trong Prometheus alerting/recording rules**, đừng biến No data thành 0, và đừng coi một đường phẳng trên dashboard dài hạn là bằng chứng không từng có spike. Khi kết quả bất thường, hãy đọc **Query Inspector**, kiểm tra `up`/raw samples, so sánh W và step độc lập, rồi mới thay đổi cấu hình.
