# timestamp, time và các hàm thời gian để đánh giá tuổi dữ liệu

## 1. Bài toán: “dữ liệu này cũ bao lâu?” không chỉ có một đáp án

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus định kỳ scrape `/metrics` của ứng dụng, exporter và hạ tầng rồi lưu **sample value + timestamp + nhãn** vào TSDB. Khi truy vấn PromQL, chúng ta thường cần biết không chỉ “giá trị hiện tại là bao nhiêu”, mà còn:

- Sample cuối cùng mà Prometheus **đang dùng** được ghi lúc nào?
- Sự kiện nghiệp vụ cuối cùng, chẳng hạn batch job thành công, xảy ra cách đây bao lâu?
- Collector, exporter hoặc một hệ thống đo đạc có đang gửi **dữ liệu quá cũ** hay không?
- Dashboard trống vì **không có metric** hay vì dữ liệu từng tồn tại nhưng đã stale?
- Đánh giá tại một mốc lịch sử có khác gì truy vấn vào thời điểm hiện tại?
- Muốn kiểm tra giờ, thứ, ngày trong tuần của một timestamp thì dùng hàm PromQL nào?

Ba khái niệm nền tảng cần phân biệt:

1. **Evaluation time**: mốc mà biểu thức PromQL đang được đánh giá, do HTTP API, Grafana hoặc lịch rule quyết định.
2. **Sample timestamp**: timestamp của sample mà PromQL selector tìm được trong TSDB, không nhất thiết bằng evaluation time.
3. **Event timestamp**: thời điểm **nghiệp vụ** được ứng dụng công bố, thường là **giá trị của một Gauge có hậu tố `_timestamp_seconds`**.

Hàm `time()` trả evaluation time; `timestamp(v)` trích sample timestamp của các phần tử trong một instant vector; một metric như `job_last_success_timestamp_seconds` lại chứa event timestamp ở **giá trị sample**. Nhầm ba loại thời gian này dẫn đến sai alert, sai dashboard và che giấu vấn đề scrape. <small>Phạm vi bài là chương **Hàm PromQL** và các cách đánh giá tuổi dữ liệu trong Prometheus/PromQL; các ví dụ alert, Grafana, TSDB là ứng dụng trực tiếp của những hàm đó.</small>

### Sau bài học, người đọc có thể

1. Giải thích đầu vào, đầu ra và đơn vị của `time()`, `timestamp()`, `vector()`.
2. Viết công thức tính **tuổi sample** và **tuổi sự kiện** chính xác về ngữ nghĩa.
3. Dùng các hàm lịch `year`, `month`, `day_of_month`, `day_of_week`, `day_of_year`, `days_in_month`, `hour` và `minute`.
4. Phát hiện và lý giải giới hạn của những alert “sample age cao”, đặc biệt khi metric **biến mất**.
5. Hiểu ảnh hưởng của `lookback`, staleness, `offset`, `@` và `query_range` lên kết quả.
6. Xây ví dụ thực tế cho Node Exporter, batch jobs, service discovery, recording/alerting rules và dashboard.

## 2. Mô hình thời gian: điểm đo, thời điểm nhận, thời điểm hỏi

Giả sử một job hoàn thành lúc **10:00:05 UTC**, ứng dụng công bố metric qua HTTP lúc **10:00:20**, Prometheus scrape/ghi TSDB xong khoảng **10:00:21**, rồi người vận hành query lúc **10:00:30**.

```mermaid
flowchart LR
    A["Event time<br/>10:00:05"] --> B["Exporter công bố gauge<br/>10:00:20"]
    B --> C["Prometheus scrape<br/>sample timestamp ~10:00:20"]
    C --> D[("TSDB ingest<br/>~10:00:21")]
    D --> E["PromQL evaluation<br/>10:00:30"]
    A -. "Giá trị gauge timestamp_seconds" .-> E
    C -. "timestamp(metric)" .-> E
    E -. "time()" .-> E
```

Ví dụ exporter trả:

```text
# HELP batch_last_success_timestamp_seconds Unix seconds of the last successful batch
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds{job_name="nightly"} 1704103205
```

Số `1704103205` ở đây chỉ minh họa ý nghĩa **giá trị Gauge** biểu diễn event time; nó **không phải** trường timestamp thứ ba của exposition line. Để tạo timestamp có ý nghĩa và chính xác trong hệ thống thật, ứng dụng nên lấy Unix seconds của **chính sự kiện đã hoàn thành**, không dùng một hằng số ví dụ.

| Câu hỏi | Biểu thức | Kiểu kết quả |
| --- | --- | --- |
| PromQL đang đánh giá tại lúc nào? | `time()` | Scalar, Unix giây |
| Sample mới nhất được chọn đã có timestamp nào? | `timestamp(batch_last_success_timestamp_seconds)` | Instant vector các Unix giây |
| Sự kiện thành công cuối xảy ra lúc nào? | `batch_last_success_timestamp_seconds` | Instant vector các Unix giây dưới dạng **giá trị** |
| Sự kiện đó đã cũ bao lâu? | `time() - batch_last_success_timestamp_seconds` | Instant vector, đơn vị giây |
| **Sample** đó đã cũ bao lâu? | `time() - timestamp(batch_last_success_timestamp_seconds)` | Instant vector, đơn vị giây |

**Hai phép trừ cuối có thể rất khác nhau.** Nếu công việc không chạy trong tám giờ nhưng exporter vẫn scrape đều, sample age chỉ vài giây, còn event age khoảng tám giờ. Ngược lại, nếu exporter mất kết nối, event age có thể không còn tính được vì sample bị stale; điều này không chứng minh job đang khỏe.

## 3. Hàm `time()`: timestamp của lần đánh giá

Chữ ký:

```text
time() -> scalar
```

`time()` trả **Unix timestamp tính bằng giây**, kể từ **1970-01-01 00:00:00 UTC**. Đó là **thời điểm biểu thức được đánh giá**, không mặc nhiên là “thời điểm của sample mới nhất” và cũng không bắt buộc là đồng hồ thực tại thời điểm người dùng gửi HTTP request.

```promql
time()

# Vẫn là scalar: số giây của thời điểm đánh giá cộng 60
time() + 60

# Chuyển scalar thành instant vector một phần tử không nhãn
vector(time())
```

### Vì sao `time()` không luôn là “giờ hiện tại”?

- Với `/api/v1/query` **không truyền `time`**, Prometheus đánh giá tại thời điểm hiện tại của server.
- Với `/api/v1/query?time=...`, `time()` trả timestamp lịch sử đã chỉ định.
- Với `/api/v1/query_range`, `time()` **thay đổi theo từng mốc** `start + n × step` của range query.
- Với **recording/alerting rules**, biểu thức được đánh giá tại mốc evaluation của rule, có thể có dịch thời gian nếu cấu hình rule query offset.

Ví dụ HTTP instant query cố định:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

Giá trị mong đợi là **`1704067200`**, không phụ thuộc việc TSDB có dữ liệu năm 2024 hay không. Mốc này là UTC. Trên một máy không mở Prometheus ở loopback `:9090`, thay URL theo địa chỉ được cho phép.

### `time()` không đọc từ máy exporter

Nếu một exporter có đồng hồ nhanh mười phút, `time()` vẫn lấy evaluation time phía Prometheus. Điều đó hữu ích để so sánh các timestamp, nhưng chỉ có giá trị chẩn đoán khi **đồng hồ Prometheus** cũng được đồng bộ đúng bằng NTP/chrony hoặc phương án tương đương.

## 4. Hàm `timestamp(v)`: timestamp của từng sample được chọn

Chữ ký:

```text
timestamp(v instant-vector) -> instant-vector
```

Đối với mỗi phần tử đầu vào, `timestamp()` trả một **giá trị float bằng timestamp của sample ấy, theo Unix giây**, giữ các nhãn tương ứng. Nó áp dụng cho **float samples và native histogram samples** theo cùng ngữ nghĩa trích timestamp. Kết quả vẫn là **instant vector**, không phải scalar dù selector chỉ khớp đúng một series.

```promql
# Thời điểm sample up cuối được chọn cho mỗi target
timestamp(up{job="api"})

# Thời điểm mẫu RAM host được chọn
timestamp(node_memory_MemAvailable_bytes{job="node"})

# Thời điểm sample Counter được chọn (KHÔNG phải thời điểm của request cuối)
timestamp(http_requests_total{job="api"})
```

Ví dụ tại evaluation time **10:00:30**, lần scrape thành công cuối của `up{instance="api-1:9090"}` có timestamp **10:00:22**:

```text
time()                         = 10:00:30 (Unix giây)
timestamp(up{instance="..."})  = 10:00:22 (Unix giây)
Độ cũ mẫu = 8 giây
```

`timestamp()` **không tự tìm toàn bộ lịch sử** và không trả timestamp của lần cập nhật nghiệp vụ mới nhất. Nó chỉ xem các phần tử **đang tồn tại trong instant vector mà biểu thức truyền vào trả về**.

### Phân biệt với hàm giá trị/biểu thức tổng hợp

```promql
sum by (job) (up{job="api"})
```

Biểu thức này tạo một **sample mới của kết quả đánh giá**. Nếu bao một phép tổng hợp bằng `timestamp(...)`, timestamp của kết quả không còn diễn tả thời gian scrape nguồn cho từng target. Khi cần giám sát freshness **theo instance**, hãy lấy `timestamp(metric{...})` trực tiếp trên selector nguồn **trước khi aggregate**.

### Nếu metric không tồn tại thì sao?

```promql
timestamp(metric_khong_ton_tai{job="api"})
```

Kết quả là **instant vector rỗng**, không phải zero và cũng không phải một timestamp mặc định. Vì vậy một biểu thức chỉ kiểm tra “age > ngưỡng” có thể **không kích hoạt cảnh báo khi metric biến mất hoàn toàn**.

## 5. Công thức nền tảng: tuổi sample và tuổi sự kiện

### A. Tuổi sample: nguồn còn cung cấp phép đo mới không?

```promql
# Đơn vị giây, theo từng instance có sample đang được chọn
time() - timestamp(up{job="api"})

# Quy đổi sang phút
(time() - timestamp(up{job="api"})) / 60
```

Khi `scrape_interval=15s` và target hoạt động ổn định, tuổi sample `up` thường dao động quanh 0–15 giây, cộng thêm ảnh hưởng scheduling, xử lý và thời gian query. Khi Prometheus bỏ lỡ scrape, tuổi sample có thể tăng **nếu series còn được chọn**, hoặc biến mất vì staleness/lookback.

**Không dùng “`up` mới” để chứng minh ứng dụng có đơn hàng mới**: `up` chỉ là trạng thái lần scrape gần đây. Cần meter nghiệp vụ cho câu hỏi nghiệp vụ.

### B. Tuổi sự kiện: lần hoạt động thành công cuối đã lâu chưa?

Giả sử exporter công bố Gauge `batch_last_success_timestamp_seconds`, có giá trị Unix **giây** của lần thành công cuối:

```promql
# Giây từ lần batch thành công cuối
time() - batch_last_success_timestamp_seconds{job="batch"}

# Số phút
(time() - batch_last_success_timestamp_seconds{job="batch"}) / 60

# Tìm các job quá 15 phút không thành công
(time() - batch_last_success_timestamp_seconds{job="batch"}) > 900
```

Đây là một kiểm tra **độ mới của sự kiện**, không phải **độ mới của sample**. Nếu batch chạy mỗi ngày, ngưỡng 15 phút là sai nghiệp vụ; đặt ngưỡng từ **lịch/SLO thật**, không từ cảm giác đồ thị.

### C. Đối chiếu cả hai để tránh kết luận sai

| Tình huống | Tuổi sample | Tuổi event | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| Exporter khỏe, batch vừa thành công | Nhỏ | Nhỏ | Thu thập và hoạt động nghiệp vụ gần đây |
| Exporter khỏe, batch quá hạn | Nhỏ | Lớn | Nghi ngờ batch không chạy/thất bại |
| Exporter ngừng được scrape | Có thể rỗng do stale | Cũng có thể rỗng | **Không đủ dữ liệu** để khẳng định batch vẫn khỏe |
| Exporter khỏe nhưng đồng hồ sự kiện sai | Nhỏ | Âm hoặc quá lớn vô lý | Kiểm tra timestamp nghiệp vụ và đồng bộ giờ |
| Mỗi lần scrape exporter gắn lại timestamp event thành “bây giờ” | Nhỏ | Luôn nhỏ giả tạo | Instrumentation sai: phải giữ thời điểm thành công thực |

### D. Không thay sample timestamp bằng một Gauge có giá trị epoch

Nếu metric `batch_last_success_timestamp_seconds` có giá trị `1704067200`, nhưng **sample của metric** được scrape tại `1704070800`, thì:

```promql
timestamp(batch_last_success_timestamp_seconds)
```

trả khoảng `1704070800`, trong khi:

```promql
batch_last_success_timestamp_seconds
```

trả `1704067200`. Cả hai đúng, nhưng trả lời **hai câu hỏi khác nhau**.

## 6. Cửa sổ lookback và staleness giới hạn các phép tính tuổi

PromQL instant selector không bắt buộc tìm được sample **đúng bằng thời điểm evaluation**. Nó chọn **sample mới nhất tại hoặc trước thời điểm đó** nếu sample còn trong **lookback window** và không bị đánh dấu stale.

Prometheus thông thường dùng **lookback mặc định khoảng 5 phút** (có thể đổi bằng cấu hình và tham số query). Nếu target bị xóa khỏi discovery hoặc exporter không còn công bố metric, Prometheus có thể ghi **stale marker**, làm series biến mất khỏi instant query **sớm hơn khi hết lookback**.

```mermaid
flowchart TD
    Q["Tại evaluation time T,<br/>query instant metric{...}"] --> S{"Có sample mới nhất hợp lệ<br/>trong lookback?"}
    S -->|Không| E["Vector rỗng: không có giá trị"]
    S -->|Có| ST{"Sample đã stale?"}
    ST -->|Có| E
    ST -->|Không| V["Sample được chọn"]
    V --> X["timestamp(metric) = t_sample"]
    X --> AGE["time() - timestamp(metric) = T - t_sample"]
```

Ví dụ đơn giản, giả sử **chưa có stale marker**:

```text
10:00:00  sensor_temperature_celsius = 23
10:00:15  sensor_temperature_celsius = 24
10:00:30  sample cuối = 24

10:01:00  instant query có thể chọn sample 10:00:30
10:01:00  age = 30 giây

10:07:00  sample 10:00:30 thường nằm ngoài lookback 5 phút
10:07:00  instant selector -> không có phần tử
```

**Bẫy lớn:**

```promql
(time() - timestamp(sensor_temperature_celsius)) > 300
```

không phải cơ chế phát hiện vắng mặt đáng tin cậy khi lookback cũng là 5 phút. Khi sample cũ quá 5 phút, selector có thể đã **rỗng** nên điều kiện `> 300` **không trả series**. Với stale marker, nó còn có thể rỗng sớm hơn. Phải tách **stale/absent** thành kiểm tra riêng.

## 7. Từ “mẫu cũ” đến “mất sample”: dùng hàm nào?

### `absent()` cho instant vector

```promql
absent(up{job="critical-api"})
```

Trả một phần tử giá trị `1` nếu selector **hoàn toàn rỗng tại thời điểm đánh giá**; nếu có bất kỳ phần tử nào, trả vector rỗng. Đây là phép kiểm tra **toàn selector**, không phát hiện một trong mười replica đã mất khi chín replica còn hiện diện.

### `absent_over_time()` cho range vector

```promql
absent_over_time(up{job="critical-api"}[10m])
```

Trả một phần tử `1` nếu **không có sample nào** cho selector trong **cả cửa sổ 10 phút**. Nếu có sample từ 9 phút trước, hàm không coi chuỗi đã hoàn toàn vắng mặt trong 10 phút.

### `present_over_time()` không chứng minh dữ liệu đang “live”

```promql
present_over_time(up{job="critical-api"}[10m])
```

Trả `1` cho từng series có ít nhất một sample trong cửa sổ. Một target bị xóa 8 phút trước vẫn có thể làm `present_over_time(...[10m])` trả 1 vì còn sample lịch sử. Nó chỉ chứng minh **từng có sample**, không chứng minh **hiện còn được scrape**.

### `count_over_time()` và `last_over_time()`

```promql
# Số samples của mỗi series trong 10 phút
count_over_time(up{job="critical-api"}[10m])

# Giá trị sample cuối trong cửa sổ, không phải timestamp của sample đó
last_over_time(up{job="critical-api"}[10m])
```

`count_over_time` đếm cả sample `up=0`, do đó **không phải số lần scrape thành công**. Nếu muốn đếm sample `up=1` đã quan sát, với `up` là 0/1 có thể dùng:

```promql
sum_over_time(up{job="critical-api"}[10m])
```

Những hàm over-time thông thường xử lý **range vector**, có thể dùng samples lịch sử trong cửa sổ ngay cả khi instant selector của metric đã stale. Đây là lý do phải hiểu **ngữ nghĩa thời gian** trước khi kết luận trạng thái hiện tại.

## 8. Tuổi sample cuối trong một cửa sổ: cách tiếp cận an toàn

Nhu cầu: “metric có sample gần đây nhất **trong 30 phút**, dù instant selector đã biến mất; sample đó cách giờ đánh giá bao xa?”

### Cách thông dụng, không cần experimental feature

```promql
# Đọc timestamp mẫu còn thấy được qua instant selector
timestamp(api_requests_total{job="api"})
```

Tuy nhiên, cách trên **không truy được sample đã nằm ngoài lookback**, vì instant selector đã rỗng. Đừng giả định thêm một `last_over_time` sẽ tự làm `timestamp` nhận ra thời điểm sample gốc:

```promql
# KHÔNG dùng như "timestamp của raw sample cuối".
timestamp(last_over_time(api_requests_total{job="api"}[30m]))
```

`last_over_time` trả **giá trị** của sample cuối trong range dưới dạng instant vector **được tạo tại evaluation time**. Vì vậy `timestamp(...)` ở lớp ngoài phản ánh timestamp của **sample kết quả biểu thức**, không bảo đảm là timestamp của **raw sample cuối ở nguồn**.

### Các hàm timestamp theo range — khi được bật

Một số bản Prometheus cung cấp các hàm **experimental**:

```promql
# Chỉ có khi bật promql-experimental-functions trên phiên bản hỗ trợ.
ts_of_last_over_time(api_requests_total{job="api"}[30m])
ts_of_first_over_time(api_requests_total{job="api"}[30m])
ts_of_max_over_time(node_load1{job="node"}[30m])
ts_of_min_over_time(node_load1{job="node"}[30m])
```

Các hàm này trả **giá trị timestamp Unix giây** của sample tương ứng trong cửa sổ: cuối, đầu, lần cuối đạt max/min (với float samples theo tài liệu). Để tính tuổi raw sample cuối:

```promql
# Experimental; kiểm tra feature flag/phiên bản trước khi dùng.
time() - ts_of_last_over_time(api_requests_total{job="api"}[30m])
```

Chỉ dùng nếu Prometheus đã được bật `--enable-feature=promql-experimental-functions` và hỗ trợ các tên hàm đó. Chúng **không bắt buộc có trên mọi bản Prometheus**; tính năng experimental có thể thay đổi. Với hệ thống chưa bật, ưu tiên kiểm tra `up`/`absent`, nguồn timestamp và scrape metrics. Không tự bật cờ experimental trên production chỉ vì dashboard muốn một con số.

## 9. Hàm `vector()`, kiểu dữ liệu và phép toán với thời gian

| Biểu thức | Kiểu |
| --- | --- |
| `time()` | **Scalar** |
| `vector(time())` | **Instant vector** một phần tử không nhãn |
| `timestamp(up{job="api"})` | **Instant vector** theo target |
| `time()-timestamp(up{job="api"})` | **Instant vector** theo target |
| `time()-job_last_success_timestamp_seconds` | **Instant vector** theo nhãn job/instance |
| `hour()` | **Instant vector** một phần tử không nhãn |
| `hour(job_last_success_timestamp_seconds)` | **Instant vector** theo series nguồn |
| `count_over_time(up[5m])` | **Instant vector** theo series nguồn |
| `up[5m]` | **Range vector** các samples nguồn |

`time()` là **scalar**, nhưng khi lấy scalar trừ instant vector thì kết quả được tính **trên từng phần tử** và giữ tập nhãn thích hợp:

```promql
time() - timestamp(up{job="api"})
```

Đó là lý do **không cần** chuyển `time()` thành `vector(time())` trong phép trừ tuổi sample. Thậm chí:

```promql
vector(time()) - timestamp(up{job="api"})
```

là phép toán **giữa hai instant vectors** và có thể trả **rỗng** do vector matching (một vế không nhãn, vế còn lại có `job/instance`). Dùng scalar trực tiếp là đúng và đơn giản hơn.

### Chú ý khi dùng `scalar(v)`

`scalar(v)` chỉ chuyển thành scalar nếu v có **đúng một phần tử float**. Ví dụ:

```promql
scalar(vector(1704067200))
```

trả scalar. Còn `scalar(up{job="api"})` sẽ trả `NaN` nếu có nhiều target hoặc không có đúng một phần tử float. Không coi `scalar()` là hàm gom mọi instance thành một thời điểm duy nhất.

## 10. Các hàm lịch: xem giờ, ngày, tháng, thứ của một timestamp

Các hàm `year`, `month`, `day_of_month`, `day_of_week`, `day_of_year`, `days_in_month`, `hour`, `minute` **đọc giá trị float trong instant vector như Unix timestamp tính bằng giây** rồi trả giá trị ngày/giờ **theo UTC**.

| Hàm | Giá trị trả về | Ý nghĩa |
| --- | --- | --- |
| `year(v)` | Năm, ví dụ 2024 | Năm UTC |
| `month(v)` | 1–12 | Tháng UTC |
| `day_of_month(v)` | 1–31 | Ngày trong tháng UTC |
| `day_of_week(v)` | 0–6 | **0 = Chủ nhật**, 1 = thứ Hai, ... |
| `day_of_year(v)` | 1–365/366 | Ngày thứ mấy trong năm UTC |
| `days_in_month(v)` | 28–31 | Số ngày của tháng chứa timestamp |
| `hour(v)` | 0–23 | Giờ UTC |
| `minute(v)` | 0–59 | Phút UTC |

Nếu bỏ đối số, những hàm này sử dụng mặc định `vector(time())`:

```promql
year()
month()
day_of_week()
hour()
minute()
```

Các biểu thức trả **instant vector một phần tử không nhãn**, bởi đầu vào mặc định là `vector(time())`. Đây không phải hàm trả scalar như `time()`.

### Trích giờ của sự kiện, không phải giờ scrape

```promql
# Giờ UTC của lần batch thành công cuối
hour(batch_last_success_timestamp_seconds{job="batch"})

# Thứ trong tuần UTC của sự kiện thành công
day_of_week(batch_last_success_timestamp_seconds{job="batch"})

# Ngày/tháng/năm sự kiện
day_of_month(batch_last_success_timestamp_seconds{job="batch"})
month(batch_last_success_timestamp_seconds{job="batch"})
year(batch_last_success_timestamp_seconds{job="batch"})
```

Những phép này diễn giải **giá trị Gauge**, vì Gauge chứa Unix timestamp của event.

Muốn xem **giờ UTC của sample được PromQL chọn**:

```promql
hour(timestamp(up{job="api"}))
```

Ở đây `timestamp(up)` tạo instant vector gồm các **giá trị float timestamp**, đúng kiểu đầu vào của `hour()`. **`hour(up)` là sai ngữ nghĩa**: `up` chỉ chứa 0 hoặc 1, hai số đó được diễn giải như các giây gần Unix epoch năm 1970 chứ không phải giờ scrape của target.

### Ví dụ UTC có thể kiểm tra độc lập

```promql
# 2024-02-01 00:00:00 UTC
year(vector(1706745600))
month(vector(1706745600))
day_of_month(vector(1706745600))
days_in_month(vector(1706745600))
day_of_week(vector(1706745600))
hour(vector(1706745600))
```

Kết quả tương ứng: **2024**, **2**, **1**, **29** (năm nhuận), **4** (thứ Năm nếu Chủ nhật = 0), **0**.

### Native histogram có dùng được hàm lịch không?

Những hàm lịch diễn giải **float sample value** là timestamp và **bỏ qua histogram samples**. Nếu metric là native histogram, dùng `timestamp(metric)` để nhận **timestamp float của sample**, rồi mới áp dụng `hour(...)` khi mục tiêu là giờ sample:

```promql
hour(timestamp(native_histogram_metric{job="api"}))
```

Đừng đưa một native histogram sample trực tiếp vào `hour()` và mong nó trả ngày giờ của bucket.

## 11. UTC và múi giờ địa phương: giới hạn của hàm lịch

Tất cả hàm ngày/giờ của PromQL vừa liệt kê tính theo **UTC**, không tự lấy múi giờ cấu hình của trình duyệt hay vị trí địa lý của người vận hành.

Ví dụ: một sự kiện diễn ra **2024-01-01 00:30 tại Việt Nam (UTC+7)** tương đương **2023-12-31 17:30 UTC**. Vì vậy:

```text
Giờ địa phương Việt Nam: 2024-01-01 00:30
Giờ UTC của sự kiện: 2023-12-31 17:30

hour(event_timestamp)         -> 17
day_of_month(event_timestamp) -> 31
month(event_timestamp)        -> 12
year(event_timestamp)         -> 2023
```

**Đừng coi đây là Prometheus bị lệch đồng hồ.** Đây là chuyển đổi múi giờ đúng theo UTC. Grafana có thể hiển thị trục thời gian theo browser timezone trong khi `hour()` vẫn trả **giờ UTC**.

### Chuyển đổi fixed offset có giới hạn

Đối với múi giờ **cố định không có DST** như UTC+7, phép minh họa:

```promql
hour(vector(time() + 7 * 3600))
```

cho giờ theo offset +7 của **thời điểm đánh giá**, vì cộng bảy giờ vào epoch trước khi dùng hàm UTC. Đây là **mẹo cho fixed offset**, không phải một thư viện timezone.

Với múi giờ có **daylight saving time (DST)** hoặc quy tắc lịch sử, cộng một hằng số giờ là **không đủ**. Nên đổi timezone ở lớp dashboard, ứng dụng/ETL hay dùng thư viện timezone thích hợp, thay vì xây logic DST bằng PromQL.

## 12. `time()` trong instant query khác `time()` trên Graph như thế nào?

HTTP API có hai cách đánh giá:

- `/api/v1/query`: đánh giá một lần tại tham số `time`; bỏ `time` thì lấy hiện tại của server.
- `/api/v1/query_range`: đánh giá lặp tại `start`, `start+step`, ... cho tới `end`.

Với biểu thức `time()`, instant query trả một scalar; range query trả một dãy điểm tăng theo từng bước:

```bash
# Mốc 2024-01-01 00:00:00 UTC -> scalar 1704067200
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'

# Ba mốc 00:00:00, 00:00:30, 00:01:00 UTC
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Giá trị `time()` tại ba mốc lần lượt là **1704067200**, **1704067230**, **1704067260**. Nó thay đổi theo evaluation time, **không đòi TSDB phải có một metric nào trong năm 2024**.

### Bài toán freshness trên Graph

```promql
time() - timestamp(up{job="api"})
```

Tại mỗi bước Graph, `time()` tăng theo `step`. Nếu `up` vẫn là sample cũ nhưng còn trong lookback, tuổi tăng dần; sau một scrape mới, tuổi giảm xuống. Vì thế đường **răng cưa** của sample age là bình thường.

Nếu một lần scrape thất bại, Prometheus vẫn thường ghi sample mới `up=0`: sample age của `up` **có thể vẫn nhỏ**, trong khi target đang down. Để giám sát availability phải kiểm tra **`up==0`**, không chỉ tuổi sample `up`.

## 13. `offset`, `@` và timestamp: đừng trộn thời điểm truy vấn với thời điểm dữ liệu

`offset` và `@` cho phép thay đổi **mốc thời gian được dùng để chọn samples**, chứ không thay đổi đơn vị Unix giây của `time()`.

```promql
# Giá trị hiện được chọn cho mỗi target
up{job="api"}

# Giá trị được chọn từ 1 giờ trước thời điểm đánh giá
up{job="api"} offset 1h

# Giá trị tại một mốc Unix thời gian cố định
up{job="api"} @ 1704067200
```

Trong instant query tại 10:00, `up offset 1h` hỏi dữ liệu khoảng 09:00; trong range query 10:00–11:00, từng bước sẽ hỏi giá trị **lùi một giờ so với bước đang đánh giá**.

### Vì sao cần cẩn thận khi tính tuổi với `offset`?

```promql
time() - timestamp(up{job="api"} offset 1h)
```

Biểu thức đang cố tình lấy **sample lịch sử**, nên không thích hợp để đánh giá “target hiện nay có đang gửi dữ liệu mới không?”. Tùy semantics của offset và timestamp trong phiên bản, kết quả phản ánh phép chọn dữ liệu đã dịch thời gian; về mặt vận hành, mục tiêu đã chuyển sang **dữ liệu trong quá khứ**, không còn là health hiện tại.

Muốn đánh giá freshness **bây giờ**, dùng selector không `offset`:

```promql
time() - timestamp(up{job="api"})
```

Muốn đối chiếu ngày hôm qua, tạo biểu đồ riêng hoặc biểu thức lịch sử có ghi chú rõ; **không trộn kết quả lịch sử với cảnh báo production “freshness hiện tại”**.

### `time()` và `timestamp()` có cùng kiểu không?

Không: `time()` trả **scalar**, `timestamp(v)` trả **instant vector** theo từng series. Trong `query_range`, cả hai được tính **tại mỗi bước**, nhưng chỉ `timestamp` phụ thuộc việc selector có phần tử và sample timestamp nào được chọn.

## 14. Chẩn đoán đồng hồ lệch bằng thời gian từ Node Exporter

Node Exporter trên Linux thường công bố `node_time_seconds` (Gauge thể hiện thời gian host theo Unix seconds). So sánh:

```promql
# Đồng hồ phía Prometheus đang đánh giá trừ đồng hồ host được exporter đo
time() - node_time_seconds{job="node"}

# Mốc sample scrape trừ giá trị đồng hồ host được exporter xuất
timestamp(node_time_seconds{job="node"})
-
node_time_seconds{job="node"}
```

Biểu thức đầu chịu ảnh hưởng **sample age**; nếu Prometheus dùng sample cách đây 14 giây, ngay cả khi hai đồng hồ đồng bộ hoàn toàn, kết quả có thể xấp xỉ 14 giây.

Biểu thức thứ hai khử một phần độ trễ **từ sample đến evaluation time**, thường hữu ích hơn để **ước lượng** skew, nhưng vẫn còn độ trễ collector tạo giá trị, network và cơ chế gán timestamp. Đây không phải phép đo NTP chính xác tuyệt đối.

Nếu đồng hồ host chạy nhanh hơn clock timestamp scrape, kết quả hiệu có thể **âm**; chậm hơn có thể **dương**. Hãy đối chiếu với công cụ hệ điều hành:

```bash
date -u
timedatectl status
chronyc tracking
```

`chronyc` chỉ có ở hệ thống sử dụng chrony. Trong container, đồng hồ thường đến từ **node host**; phải xác minh NTP tại node nền tảng, không chỉ kiểm tra timezone hiển thị bên trong container.

### Lẫn giây và mili-giây

| Dữ liệu | Đơn vị |
| --- | --- |
| `time()`, `timestamp(v)` | Unix **giây** |
| Giá trị metric `*_timestamp_seconds` theo quy ước tên | Unix **giây** |
| Timestamp explicit trong Prometheus text exposition cổ điển | Unix **mili-giây** |
| `Date.now()` trong JavaScript | Unix **mili-giây** |
| `System.currentTimeMillis()` trong Java | Unix **mili-giây** |

Nếu ứng dụng Java đặt trực tiếp `System.currentTimeMillis()` vào Gauge tên `job_last_success_timestamp_seconds`, `time()-metric` sẽ ra số âm cực lớn. Cần **chia cho 1.000** khi tạo giá trị metric (hoặc dùng API trả epoch seconds). Đừng sửa bằng các phép chia rải rác trên mọi dashboard, vì điều đó giấu contract metric sai tại nguồn.

## 15. Đọc tuổi của một sự kiện nghiệp vụ với scheduler/batch

Giả sử hệ thống có ba job theo lịch:

| Job | Chu kỳ dự kiến | Metric được cập nhật khi nào? |
| --- | --- | --- |
| `import_orders` | Mỗi 5 phút | Khi import thành công |
| `archive_logs` | Mỗi 24 giờ | Khi archive hoàn tất thành công |
| `refresh_cache` | Mỗi 30 phút | Khi refresh cache thành công |

Ứng dụng xuất:

```text
batch_last_success_timestamp_seconds{task="import_orders"} 1704067200
batch_last_success_timestamp_seconds{task="archive_logs"} 1704000000
batch_last_success_timestamp_seconds{task="refresh_cache"} 1704065400
```

Nếu đánh giá tại `2024-01-01T01:00:00Z`, `time()=1704070800`. Đối chiếu:

```promql
# Tuổi (giây) của lần thành công cuối theo task
time() - batch_last_success_timestamp_seconds{job="batch"}

# Những task quá 15 phút
time() - batch_last_success_timestamp_seconds{job="batch"} > 15 * 60

# Những task quá 25 giờ
time() - batch_last_success_timestamp_seconds{job="batch"} > 25 * 3600
```

**Không áp dụng một ngưỡng cho cả ba task.** Job archive chạy mỗi ngày không nên báo quá hạn khi mới 15 phút chưa có lần chạy. Với từng task cần có: **chu kỳ dự kiến, thời gian chạy tối đa, buffer và SLA**.

### Một metric chưa có lần thành công nào

Nếu metric `batch_last_success_timestamp_seconds{task="new_job"}` **chưa từng tồn tại** thì phép trừ tuổi trả vector rỗng. Đó **không có nghĩa** “chưa quá hạn”. Nên instrument thêm một tín hiệu xác định trạng thái:

```text
batch_runs_total{task="new_job",result="success"} 0
batch_runs_total{task="new_job",result="failed"} 0
batch_started_timestamp_seconds{task="new_job"} 1704067200
```

Các Counter với tập nhãn hữu hạn có thể được khởi tạo từ startup, trong khi `batch_last_success_timestamp_seconds` **được giữ absent** cho tới khi thật sự có lần thành công. Sau đó alert “chưa từng thành công quá lâu” có thể so dựa trên `batch_started_timestamp_seconds` và hợp đồng của job. Không tùy ý đặt last-success timestamp = 0 nếu điều này gây thông điệp “quá hạn từ năm 1970”.

## 16. Phát hiện lỗi scrape, mất target, thiếu metric và quá hạn nghiệp vụ

Với target `job="batch"`, cần phân biệt bốn lỗi vận hành:

| Tình huống | Tín hiệu phù hợp |
| --- | --- |
| Target còn trong discovery nhưng scrape thất bại | `up{job="batch"} == 0` |
| Không còn bất kỳ target nào cho job | `absent(up{job="batch"})` |
| Target đang UP nhưng thiếu metric phải luôn hiện diện | `up unless on(job,instance) metric` |
| Event cuối quá cũ nhưng metric vẫn có mặt | `time() - last_success_timestamp_seconds > threshold` |

Ví dụ:

```promql
# 1. Scrape fail (target vẫn tồn tại)
up{job="batch"} == 0

# 2. Không có target nào được chọn
absent(up{job="batch"})

# 3. Metric bắt buộc vắng mặt theo từng target UP
(up{job="batch"} == 1)
unless on (job, instance)
batch_runs_total{job="batch"}

# 4. Có sample event timestamp, nhưng sự kiện quá 20 phút
time() - batch_last_success_timestamp_seconds{job="batch"} > 1200
```

**Lưu ý:** Rule số 3 chỉ chính xác khi instrumentation cam kết mọi target UP luôn xuất `batch_runs_total`, và `job,instance` là khóa tương ứng giữa `up` và metric. Nếu Counter chỉ được tạo khi batch chạy lần đầu, “metric vắng mặt” có thể là hành vi hợp lệ; cần bổ sung pre-initialization hoặc thiết kế metric thích hợp.

### Có ít target hơn kỳ vọng nhưng `absent` không phát hiện

Nếu job cần tối thiểu **3 replica**, chỉ còn 1 replica vẫn khiến `absent(up{job="batch"})` trả rỗng vì đã có một series. Cân nhắc:

```promql
(count(up{job="batch"}) or vector(0)) < 3
```

Đây là alert cho **số targets hiện được theo dõi**, không phải tỷ lệ những target khỏe. Chỉ sử dụng ngưỡng cố định nếu replica count được cam kết; với autoscaling, lấy số lượng mong muốn từ orchestrator hoặc hệ thống điều phối.

### Đừng dùng `or vector(0)` để lấp mất metrics nghiệp vụ

```promql
time() - batch_last_success_timestamp_seconds or vector(0)
```

Biểu thức này có thể chèn **một số 0 không nhãn** khi mọi series biến mất. Dashboard có thể bị hiểu sai thành “tuổi job = 0, job vừa thành công”. Đúng hơn là giữ **No data** và có alert riêng cho missing metrics.

## 17. Alerting rules: thiết kế để thiếu dữ liệu không bị che

Ví dụ file rules cho cụm API và một batch job:

```yaml
groups:
  - name: metrics-freshness
    interval: 30s
    rules:
      - alert: ApiMetricsScrapeFailed
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Scrape lỗi ở {{ $labels.instance }}"

      - alert: ApiTargetsMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không có target nào của job api"

      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Thiếu metric api_requests_total: {{ $labels.instance }}"

      - alert: BatchLastSuccessTooOld
        expr: |
          time() -
          batch_last_success_timestamp_seconds{job="batch",task="import_orders"}
          > 900
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Batch import_orders chưa thành công quá 15 phút"
```

Các giá trị `for` và ngưỡng chỉ là **ví dụ**, phải chọn theo lịch nghiệp vụ và yêu cầu phản ứng sự cố. Nếu `batch_last_success_timestamp_seconds` **không tồn tại**, alert cuối **không firing**; hãy xây thêm kiểm tra “chưa từng thành công” dựa trên metric khởi tạo phù hợp.

### Lưu ý `for` khi biểu thức rỗng

Một alert có `for: 5m` cần biểu thức trả điều kiện trong các kỳ evaluation. Nếu metrics trở nên rỗng, series alert có thể biến mất và thời gian chờ bị gián đoạn; **`for` không tự biến No data thành tình trạng báo lỗi**. Để giám sát toàn bộ, có giám sát độc lập cho Prometheus/rule evaluation và cơ chế HA phù hợp.

### Tính độ trễ qua recording rule

```yaml
groups:
  - name: metric-age-recording
    interval: 30s
    rules:
      - record: instance:up_sample_age_seconds
        expr: |
          time() - timestamp(up{job="api"})

      - record: task:batch_success_age_seconds
        expr: |
          max by (task) (
            time() -
            batch_last_success_timestamp_seconds{job="batch"}
          )
```

Lưu ý một recording rule sinh **sample mới với timestamp kỳ evaluation**. `timestamp(instance:up_sample_age_seconds)` sẽ là timestamp của **recording rule output**, **không** phải timestamp raw sample `up` mà biểu thức nguồn dùng. Giá trị `instance:up_sample_age_seconds` đã được tính tại rule evaluation mới diễn tả tuổi.

Với `max by(task)`, cần chắc chắn việc lấy tuổi lớn nhất qua các replicas đúng ý nghĩa nghiệp vụ. Nếu một task có nhiều producer và chỉ cần **bất kỳ** producer thành công gần đây, logic ngược lại có thể cần dựa vào giá trị timestamp **lớn nhất** của các producers trước khi trừ; không tự động chọn `max(age)`.

## 18. Grafana: vẽ tuổi dữ liệu mà không làm người dùng hiểu sai

| Panel | Query gợi ý | Hiển thị |
| --- | --- | --- |
| Sample age từng API target | `time()-timestamp(up{job="api"})` | Time series/Stat, đơn vị **seconds** |
| Scrape status từng target | `up{job="api"}` | State timeline: 0/1 |
| Last-success event age của job | `time()-batch_last_success_timestamp_seconds{job="batch"}` | Stat/Graph, đơn vị **seconds** |
| Một target không còn present | `absent(up{job="api"})` | Alert/Stat phụ, không thay target-count |
| Samples có trong cửa sổ | `count_over_time(up{job="api"}[10m])` | Số samples/target |
| UTC hour của lần event cuối | `hour(batch_last_success_timestamp_seconds{job="batch"})` | Bảng theo nhãn task, **UTC** |

### Đồ thị “răng cưa” của tuổi sample là bình thường

Nếu Prometheus scrape mỗi 15 giây, biểu thức `time()-timestamp(up)` thường tăng theo mỗi bước query rồi **giảm xuống** sau khi sample mới xuất hiện. Đây là dữ liệu thời gian đúng. Không làm mượt bằng cách cộng dồn hoặc dùng `sum_over_time(timestamp(...))`.

### No data khác 0 giây

Khi selector đã stale hoặc metric thiếu hoàn toàn, `time()-timestamp(metric)` trả **rỗng**. Đừng bật “null as zero” chỉ để tạo một đồ thị đẹp: zero giây nghĩa là **sample vừa có**, trái ngược với “không biết”.

Nên hiển thị **No data** hoặc một trạng thái rõ ràng, đồng thời có panel/alert riêng cho `up`, missing target và missing required metric.

### Múi giờ trên panel

Grafana có thể hiển thị timestamp theo múi giờ local. Nhưng giá trị `hour()`/`day_of_week()` của PromQL **luôn UTC**. Nếu panel cần lịch địa phương theo DST phức tạp, xử lý timezone trong lớp hiển thị hoặc ứng dụng, không đổi các hàm PromQL thành giờ local bằng một hằng số bất biến.

## 19. Quan sát dữ liệu trễ và đồng hồ sai qua ba lớp

### Lớp 1: nguồn/exporter

Kiểm tra endpoint `/metrics` có xuất metric, nhãn và timestamp đúng contract không. Nếu event timestamp quá cũ, xác nhận chính batch/job có thực sự thành công gần đây hay không, thay vì tự cập nhật timestamp mỗi scrape.

```bash
curl -fsS 'http://exporter.internal:9100/metrics' \
  | grep -E 'batch_last_success_timestamp_seconds|node_time_seconds'
```

Địa chỉ chỉ là ví dụ mạng nội bộ; dùng host/port thực tế được phép. Không lấy việc laptop curl thành công làm bằng chứng Prometheus từ container/pod khác cũng kết nối được.

### Lớp 2: Prometheus scrape/TSDB

```promql
up{job="batch"}
scrape_duration_seconds{job="batch"}
scrape_samples_scraped{job="batch"}

time() - timestamp(up{job="batch"})
time() - timestamp(batch_last_success_timestamp_seconds{job="batch"})
```

Nếu `up=1` nhưng metric nghiệp vụ vắng mặt, kiểm tra instrumentation, target/metric relabeling, labels và explicit timestamp. Nếu `up=0`, kiểm tra Target `lastError`, DNS, TLS, auth và timeout.

**Khi metric biến mất khỏi TSDB query**, nó không nhất thiết có giá trị cuối bằng 0. Dữ liệu lịch sử vẫn có thể tồn tại đến hết retention, nhưng instant selector tại hiện tại rỗng do lookback/staleness.

### Lớp 3: rules/backend dashboard

- Nếu Prometheus local có sample mới mà Grafana remote backend vẫn thiếu đoạn cuối, kiểm tra remote write queue/receiver lag và data source được Grafana trỏ tới.
- Nếu recording rule có khoảng trống, kiểm tra rule evaluation, số lần missed iteration và thời gian ingest.
- Nếu Grafana Stat khác Prometheus Table, đối chiếu instant/range query, thời điểm evaluate, panel reduction và timezone.
- Nếu metric đến muộn từ remote write, **chỉ chỉnh `lookback_delta` không làm receiver nhận thêm samples**.

## 20. Thực hành: tự kiểm chứng mà không cần metric nghiệp vụ

Bài lab yêu cầu Prometheus đang chạy và có thể mở UI hoặc API. Các truy vấn `time()`/`vector()` dưới đây **không phụ thuộc TSDB có metric nào**, rất phù hợp để phân biệt kiểu và giờ.

### Bước 1 — Xem thời gian đánh giá

Trong Prometheus UI, chạy:

```promql
time()
```

Giá trị là Unix giây. Đổi sang truy vấn instant lịch sử:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-02-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Kỳ vọng:** `1706745600`.

### Bước 2 — Thử các hàm lịch độc lập

```promql
year(vector(1706745600))
month(vector(1706745600))
day_of_week(vector(1706745600))
days_in_month(vector(1706745600))
hour(vector(1706745600))
```

**Kỳ vọng:** 2024, 2, 4 (thứ Năm), 29, 0. Nếu dashboard hiển thị ngày/giờ khác vì múi giờ local, điều đó **không đổi** UTC semantics của PromQL.

### Bước 3 — Phân biệt scalar và vector

```promql
time()
vector(time())
hour()
```

**Kỳ vọng:** `time()` là scalar; `vector(time())` và `hour()` là instant vectors không nhãn, mỗi vector một phần tử.

### Bước 4 — Kiểm tra một target thật

```promql
up
timestamp(up)
time() - timestamp(up)
```

Đối chiếu labels `job`/`instance` và giá trị tuổi theo giây. Với target down, `up=0` có thể vẫn có sample rất mới, nên đừng đọc sample age là health.

### Bước 5 — Quan sát trên Graph

Vẽ `time() - timestamp(up)` trong 30 phút. Nếu `scrape_interval=15s` và step hiển thị phù hợp, có thể thấy mẫu răng cưa. Sau đó vẽ `up` để so sánh tình trạng scrape; không cố tình tắt exporter production để kiểm nghiệm.

### Bước 6 — Thử phát hiện vắng mặt

```promql
absent(up{job="mot-job-chac-chan-khong-co"})
absent_over_time(up{job="mot-job-chac-chan-khong-co"}[10m])
```

**Kỳ vọng:** các hàm phát hiện vắng mặt cho phần tử giá trị 1 theo khả năng suy nhãn từ selector, chứ không trả ra một chuỗi `up=0` giả. Đổi tên job thành tên đang tồn tại để quan sát cách kết quả trở thành rỗng.

### Bước 7 — Xác minh event age bằng dữ liệu có thật

Chỉ khi hệ thống có Gauge `*_last_success_timestamp_seconds`:

```promql
time() - batch_last_success_timestamp_seconds
time() - timestamp(batch_last_success_timestamp_seconds)
```

So sánh hai giá trị. Nếu hệ thống không có metric này, kết quả rỗng là bình thường; **không tự nghĩ ra timestamp cho một job không tồn tại**.

## 21. Bài tập tình huống và đáp án

### Bài 1 — Tính tuổi sample

**Đề:** PromQL đánh giá tại Unix time `1704067260`, sample `up` mới nhất được chọn có timestamp `1704067242`. Tuổi mẫu là bao nhiêu?

**Đáp án:** `1704067260 - 1704067242 = 18` giây. Dùng `time()-timestamp(up)` khi có sample hợp lệ.

### Bài 2 — Event xảy ra lâu nhưng exporter scrape mới

**Đề:** Batch thành công lần cuối cách đây 6 giờ. Exporter được scrape thành công trước query 5 giây. Hai “tuổi” có bằng nhau không?

**Đáp án:** Không. `time()-timestamp(last_success_metric)` khoảng **5 giây**; `time()-last_success_metric` khoảng **21.600 giây**, nếu Gauge lưu đúng Unix seconds của event.

### Bài 3 — Vì sao sample age alert không firing?

**Đề:** Alert `time()-timestamp(metric)>600` không kích hoạt khi metric biến mất 20 phút trước.

**Đáp án:** Instant selector có thể đã stale hoặc ngoài lookback, làm **toàn biểu thức rỗng**. Phải có rule missing-data riêng (`absent`/`absent_over_time` hoặc `up unless metric`), không dựa độc nhất vào phép so tuổi.

### Bài 4 — Có thể dùng `hour(up)` để biết giờ scrape?

**Đáp án:** Không. Giá trị `up` chỉ là 0/1, không phải Unix timestamp. Dùng `hour(timestamp(up))` để xem giờ UTC của sample được chọn.

### Bài 5 — `time()` trong query ngày hôm qua

**Đề:** Hôm nay gửi HTTP `/query` với tham số `time=2024-01-01T00:00:00Z`. `time()` trả ngày hôm nay hay thời điểm năm 2024?

**Đáp án:** Trả **1704067200** (mốc evaluation năm 2024), không phải thời gian hiện tại.

### Bài 6 — Trích giờ địa phương Việt Nam

**Đề:** Một sự kiện diễn ra lúc 00:30 ngày 01/01 theo UTC+7. `hour(event_timestamp)` thường trả 0 hay 17?

**Đáp án:** **17** vì tương ứng **17:30 UTC của ngày trước**. Các hàm lịch PromQL dùng UTC.

### Bài 7 — Counter có timestamp nhưng chưa có request mới

**Đề:** `http_requests_total` vẫn xuất giá trị 100 qua mọi scrape. `timestamp(http_requests_total)` được cập nhật đều. Có thể kết luận luôn có request mới?

**Đáp án:** Không. Sample timestamp mới chỉ chứng minh giá trị Counter được đo/scrape lại; Counter không tăng nghĩa là không quan sát thêm request thuộc series trong các thời điểm đó. Dùng `rate(http_requests_total[5m])` để tính tốc độ, và `up` để kiểm tra scrape.

### Bài 8 — Vì sao `timestamp(last_over_time(metric[1h]))` sai mục tiêu?

**Đáp án:** Vì `last_over_time` tạo instant-vector result ở evaluation time; `timestamp` lớp ngoài không bảo đảm trả timestamp gốc của raw sample cuối trong cửa sổ. Nếu cần timestamp raw cuối, xem `ts_of_last_over_time` **khi feature experimental có sẵn**, hoặc điều tra metric nguồn và cửa sổ riêng.

### Bài 9 — Muốn phát hiện đồng hồ Node Exporter chạy nhanh

**Đề:** Vì sao `time()-node_time_seconds` chưa chắc là độ lệch đồng hồ thực?

**Đáp án:** Vì còn cộng **độ cũ của sample** so với evaluation time. `timestamp(node_time_seconds)-node_time_seconds` giúp gần hơn với offset giữa timestamp scrape và đồng hồ host, nhưng vẫn cần đối chiếu NTP/chrony và độ trễ thu thập.

### Bài 10 — Ba replica, chỉ một replica còn hiện diện

**Đề:** `absent(up{job="api"})` có cảnh báo mất hai replica không?

**Đáp án:** Không. Chỉ cần một series `up` hiện diện thì `absent` trả rỗng. Dùng số target kỳ vọng như `(count(up{job="api"}) or vector(0)) < 3` khi có hợp đồng ba replica hoặc so sánh với desired replicas của orchestrator.

### Bài 11 — Vì sao `day_of_week()` là instant vector?

**Đáp án:** Đối số mặc định là `vector(time())`. Hàm trả giá trị 0–6 cho mỗi phần tử của instant vector, do đó kết quả là instant vector một phần tử, không phải scalar.

### Bài 12 — Job chưa từng chạy

**Đề:** `time()-job_last_success_timestamp_seconds` trả rỗng cho job vừa được deploy. Nên đặt last-success Gauge bằng 0 hay làm gì?

**Đáp án:** Không mặc định đặt 0. Nên có một metric khởi tạo cho trạng thái/đếm lần chạy (`job_runs_total`) và mốc bắt đầu/lịch dự kiến để định nghĩa alert “chưa từng thành công”. Giữ last-success absent cho tới khi thật sự có thành công nếu đó là contract instrumentation.

## 22. Các lỗi thường gặp khi thiết kế truy vấn tuổi dữ liệu

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `timestamp(metric)` để tìm lần nghiệp vụ thành công cuối | Chỉ đọc timestamp **sample**, không phải event | Xuất Gauge `*_last_success_timestamp_seconds` và tính `time()-gauge` |
| Dùng `time()-timestamp(metric)>5m` làm alert duy nhất | Vector có thể rỗng khi metric stale | Thêm `absent`, `up unless metric` hoặc kiểm tra target |
| Viết `time()-timestamp(metric[5m])` | `timestamp()` cần instant vector, nhận range vector | Dùng instant selector hoặc hàm range timestamp được hỗ trợ |
| Viết `hour(time())` | `hour()` cần instant vector, `time()` là scalar | `hour()` hoặc `hour(vector(time()))` |
| Viết `hour(up)` | Diễn giải giá trị 0/1 như Unix timestamp | `hour(timestamp(up))` nếu cần giờ sample |
| Dùng `vector(time()) - timestamp(metric)` | Lỗi/mất series do vector matching | `time()-timestamp(metric)` |
| Dùng `last_over_time` rồi `timestamp` để lấy raw timestamp | Lấy timestamp của kết quả, không chắc raw sample | `ts_of_last_over_time` nếu được bật, hoặc thiết kế metric riêng |
| Đồng nhất `up=0` với “sample cũ” | `up=0` có thể là sample mới nhất | Theo dõi cả `up` và freshness riêng |
| Đặt “null as zero” cho event age | Biến metric mất thành “event vừa xảy ra” | Giữ No data và cảnh báo missing metrics |
| Dùng `hour()` làm lịch local trong múi giờ có DST | Hàm trả UTC, giờ địa phương có thể khác | Đổi timezone tại dashboard/app |
| Ghi epoch mili-giây vào metric `*_timestamp_seconds` | Tuổi sai hàng nghìn lần | Chuẩn hóa epoch seconds tại instrumentation |
| Tổng hợp bằng `max(age)` khi chỉ cần producer mới nhất | Báo cũ theo producer chậm nhất | Xác định logic nghiệp vụ, có thể cần `time()-max(timestamp_value)` |
| Dùng `absent(metric)` để kiểm từng replica | Một replica còn metric làm absent rỗng | Join với `up` theo `job,instance` hoặc inventory |
| Bật experimental functions mà chưa xem version/flags | Query chạy trên dev nhưng lỗi production | Giữ fallback ổn định và kiểm thử theo phiên bản |

## 23. Checklist triển khai vào dashboard và alerting rules

1. Đã xác định câu hỏi là **tuổi sample**, **tuổi event**, **tuổi rule output** hay **độ trễ remote ingest**?
2. Đã dùng `time()` cho evaluation time, `timestamp(v)` cho sample time, **giá trị Gauge** cho event time?
3. Mọi timestamp có dùng **Unix seconds** đúng contract, không nhầm mili-giây?
4. `time()` được đánh giá ở “now” hay timestamp lịch sử, có `offset`/`@` không?
5. Có phân biệt scalar `time()` và instant vector `timestamp()`?
6. Khi target/metric stale hoặc không có series, có kiểm tra **No data** riêng không?
7. `absent` đang kiểm toàn selector hay cần phát hiện thiếu từng replica?
8. Có biết `up=0` vẫn có thể là **sample mới** nhưng scrape lỗi không?
9. Có sử dụng `count_over_time`/`present_over_time` đúng như “có samples trong cửa sổ”, không suy “live”?
10. Nếu cần raw timestamp cuối trong range, đã kiểm tra giới hạn `last_over_time` và tính experimental của `ts_of_last_over_time`?
11. Các hàm `hour`, `month`, `day_of_week` đang tính **UTC** hay dashboard cần timezone khác?
12. Với event age, đã biết lịch/SLO riêng của từng batch/task và trạng thái chưa từng chạy?
13. Với exporter/host, đã kiểm tra NTP, timestamp trực tiếp và `node_time_seconds` khi nghi clock skew?
14. Có tránh nhãn cardinality cao như `request_id`/`user_id` khi instrument last-success timestamp không?
15. Đã đặt alert scrape error, missing target, required metric missing **tách biệt** với event overdue?
16. Recording rule dùng tuổi sample có làm mất khả năng truy vết raw timestamp không?
17. Grafana có giữ No data là No data, không gán zero giả cho phép đo bị mất?
18. Nếu dùng remote write/Grafana backend khác, đã kiểm tra **cùng series/timestamp** ở local và remote?
19. Có kiểm tra chính xác phiên bản Prometheus, feature flags, và PromQL warnings/infos?
20. Đã thử tình huống batch không chạy, exporter down, target bị gỡ, sample stale và clock skew có kiểm soát?

**Kết luận:** `time()` trả **thời điểm đánh giá**, `timestamp(metric)` trả **timestamp của sample được chọn**, còn metric `*_last_success_timestamp_seconds` nên chứa **thời điểm sự kiện nghiệp vụ** ở giá trị Gauge. Sự khác biệt này quyết định cách tính tuổi dữ liệu, cách đọc Grafana và cách báo đúng một job quá hạn hay một exporter mất dữ liệu. Vì instant selector có thể **trở thành vector rỗng do lookback/staleness**, không bao giờ chỉ dựa vào `time()-timestamp(metric)>ngưỡng` để bắt mọi trường hợp thiếu dữ liệu. Kết hợp **freshness, availability, inventory và event age** mới tạo ra giám sát có nghĩa.

### Tài liệu chính thức tham khảo

- [Prometheus – Querying functions: time, timestamp, vector và hàm lịch](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: instant/range selector, lookback và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – HTTP API: time, query_range và lookback_delta](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Operators: scalar/vector arithmetic và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alerting rules: for và trường hợp không có dữ liệu](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Recording rules và evaluation interval](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Configuration: scrape interval, timestamps và relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
