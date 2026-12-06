# step và các thời điểm đánh giá lặp lại của một range query

## Mục tiêu bài học

Khi chọn một khoảng “24 giờ qua” trong Grafana, Prometheus không nhất thiết trả lại từng mẫu scrape đã được ghi vào TSDB. Đối với một **range query**, Prometheus thực hiện cùng một biểu thức PromQL tại **nhiều thời điểm đánh giá** (*evaluation timestamps*) cách đều nhau. Khoảng cách giữa hai thời điểm ấy chính là tham số **`step`**. Hiểu `step` giúp giải thích vì sao biểu đồ có một số lượng điểm nhất định, vì sao các điểm trên biểu đồ không nằm đúng timestamp scrape, và vì sao đổi độ phân giải có thể khiến đồ thị trông khác.

Bài thuộc chương **Thời gian truy vấn** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức được dùng khi truy vấn các metrics đã thu thập qua scrape, service discovery và relabeling; làm dashboard Grafana, recording/alerting rules, phân tích TSDB và cân bằng giữa độ chi tiết, hiệu năng, cardinality.

Sau bài học, bạn có thể:

1. Mô tả chính xác `start`, `end`, `step` trong HTTP API `/api/v1/query_range`.
2. Liệt kê các mốc đánh giá theo công thức `start + n × step` và tính số lần đánh giá.
3. Phân biệt **range query** với **range vector selector** `metric[5m]` và với **subquery** `[1h:1m]`.
4. Giải thích dữ liệu của một instant-vector selector tại mỗi mốc: mẫu gần nhất, lookback, staleness và dữ liệu scrape lệch lưới.
5. Giải thích `rate(counter[5m])` được tính lại tại mỗi mốc `step` và các cửa sổ có thể chồng nhau.
6. Chọn `step` phù hợp với khung thời gian, số series và khả năng xử lý; chẩn đoán những khoảng trống hoặc thay đổi trên đồ thị.

## 1. Bức tranh lớn: range query là nhiều lần instant evaluation

PromQL là ngôn ngữ đánh giá các biểu thức theo **thời điểm**. Một biểu thức như:

```promql
up{job="node-exporter"}
```

có thể được hỏi tại một thời điểm duy nhất hoặc tại nhiều thời điểm. Với **instant query**, Prometheus đánh giá biểu thức **một lần** ở timestamp `t`. Với **range query**, nó đánh giá **lặp lại cùng biểu thức** ở một dãy timestamp.

```mermaid
flowchart LR
    A["PromQL: up{job=...}"] --> B["Range query: start, end, step"]
    B --> T0["Evaluate at t0"]
    B --> T1["Evaluate at t1"]
    B --> T2["Evaluate at t2"]
    B --> TN["Evaluate at tn"]
    T0 --> R["Ghép các kết quả thành time series cho đồ thị"]
    T1 --> R
    T2 --> R
    TN --> R
```

Mỗi lần đánh giá giống như gọi instant query tại timestamp đó. Kết quả của nhiều lần đánh giá được trả về theo dạng **matrix** trong API range query: mỗi time series có nhiều cặp `[timestamp, value]`.

> **Nguyên tắc trung tâm:** Tham số `step` định nghĩa **lịch đánh giá câu truy vấn**, không định nghĩa lịch **scrape** và cũng không mặc nhiên là độ dài cửa sổ `[5m]` trong PromQL.

### 1.1. Ba loại thời điểm dễ bị nhầm

| Tên | Ai quyết định? | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **Scrape timestamp** | Prometheus khi thu thập; đôi khi có timestamp hợp lệ do nguồn gửi tùy cấu hình | 12:00:17, 12:00:32, 12:00:47 | Mốc gắn với mẫu thực được ingest vào TSDB. |
| **Query evaluation timestamp** | Client range query qua `start/end/step` | 12:00:00, 12:01:00, 12:02:00 | Thời điểm biểu thức PromQL được đánh giá. |
| **Range-selector window** | Biểu thức PromQL như `metric[5m]`, tính tương đối với mỗi evaluation time | Tại 12:02:00, cửa sổ 11:57:00–12:02:00 | Khoảng các mẫu lịch sử được hàm range-vector xem xét. |

Không cần có một mẫu scrape đúng vào `12:01:00` thì PromQL mới trả được điểm biểu đồ tại `12:01:00`. Với instant vector selector, engine có thể chọn **mẫu đã ingest gần nhất trước hoặc đúng mốc**, miễn chưa vượt lookback và chưa bị coi là stale.

### 1.2. Vì sao dùng lặp lại thay vì lấy nguyên raw samples?

Một dashboard cần tính:

```promql
sum by (job) (rate(http_requests_total{job="checkout"}[5m]))
```

Kết quả `rate()` không phải sample gốc trong TSDB, mà là **giá trị tính toán** từ một cửa sổ thời gian. Để vẽ nó trên 24 giờ, Prometheus đánh giá biểu thức tại nhiều thời điểm đều nhau, tính ra từng giá trị và trả về chart. Nhờ vậy, các chuỗi có lịch scrape không hoàn toàn trùng nhau vẫn có thể được tổng hợp tại cùng lưới evaluation timestamp.

## 2. Ba tham số của `/api/v1/query_range`

HTTP API Prometheus hỗ trợ:

```text
GET /api/v1/query_range
POST /api/v1/query_range
```

Các tham số chính:

| Tham số | Ý nghĩa | Giá trị minh họa |
|---|---|---|
| `query` | Biểu thức PromQL cần đánh giá | `up{job="node-exporter"}` |
| `start` | **Mốc bắt đầu, bao gồm** | `2026-01-01T12:00:00Z` |
| `end` | **Mốc kết thúc, bao gồm nếu trùng lưới** | `2026-01-01T12:10:00Z` |
| `step` | Khoảng thời gian giữa hai lần đánh giá liên tiếp | `30s`, `1m` hoặc `60` (giây) |

`start` và `end` nhận timestamp RFC3339 hoặc Unix timestamp; `step` nhận duration hoặc số giây theo định dạng API hỗ trợ. Phải có `step` dương và khoảng thời gian hợp lệ. API còn có tham số tùy chọn như `timeout`, `limit` và `lookback_delta`; chúng không thay thế `step`.

Ví dụ gọi API trên một Prometheus đang chạy cục bộ:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

Đây là **lệnh minh họa**; chỉ trả series nếu Prometheus có dữ liệu cho job đó trong khoảng được hỏi. Các mốc ISO có hậu tố `Z` là UTC. Có thể dùng `+07:00` hoặc Unix timestamp miễn biểu diễn đúng thời điểm.

### 2.1. Công thức các thời điểm đánh giá

Cho:

- `S` = `start`, `E` = `end`, `Δ` = `step` (tất cả sau khi quy đổi sang giây).
- `Δ > 0` và `E ≥ S`.

Tập thời điểm được đánh giá:

```text
t(0) = S
t(1) = S + Δ
t(2) = S + 2Δ
...
t(n) = S + nΔ, với n = 0, 1, 2, ... và t(n) <= E
```

Số thời điểm đánh giá dự kiến khi điều kiện trên hợp lệ:

```text
N = floor((E - S) / Δ) + 1
```

Biểu thức là cách tính toán học trên timestamp chính xác; trong thực tế API có giới hạn tài nguyên, timeout, các cấu hình giới hạn query và việc một series có/không có dữ liệu tại từng thời điểm. **N là số lần đánh giá biểu thức được lên lịch, không bảo đảm mỗi series có đủ N điểm**.

#### Ví dụ 1 — end trùng lưới step

```text
start = 12:00:00
end   = 12:06:00
step  = 2m

Thời điểm đánh giá:
12:00:00 → 12:02:00 → 12:04:00 → 12:06:00

Số lần = floor(6m / 2m) + 1 = 4
```

Ở trường hợp này, `start` và `end` **đều xuất hiện** trên lưới đánh giá.

#### Ví dụ 2 — end không trùng lưới step

```text
start = 12:00:00
end   = 12:05:30
step  = 2m

Thời điểm đánh giá:
12:00:00 → 12:02:00 → 12:04:00

KHÔNG có điểm tại 12:05:30
Số lần = floor(5m30s / 2m) + 1 = 3
```

`end` là **giới hạn cho phép**, không phải lệnh bắt buộc đánh giá bổ sung đúng tại `end`. Nếu nó không thuộc dãy `start + n × step` thì **không có điểm đúng tại end**.

#### Ví dụ 3 — start và end bằng nhau

```text
start = 12:00:00
end   = 12:00:00
step  = 1m

Thời điểm: chỉ 12:00:00
Số lần = 1
```

Đừng diễn giải một range query có cùng start/end là một cửa sổ rộng một phút. `step` chỉ quyết định sự lặp lại; khi không có khoảng thời gian để di chuyển, chỉ có một lần đánh giá.

### 2.2. Trục thời gian bằng sơ đồ

```text
  12:00         12:02         12:04         12:06
    |-------------|-------------|-------------|
    ^             ^             ^             ^
 eval(0)       eval(1)       eval(2)       eval(3)

start=12:00; end=12:06; step=2m
```

Mỗi dấu `^` là **một phép đánh giá cả biểu thức**. Một phép đánh giá có thể trả hàng trăm giá trị nếu có hàng trăm series khớp, hoặc **không trả giá trị** cho series thiếu/stale tại chính mốc đó.

### 2.3. JSON trả về có ý nghĩa gì?

API range query thường trả `data.resultType="matrix"`. Ví dụ **JSON minh họa**, không phải kết quả thực thi live:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "prometheus",
          "instance": "localhost:9090"
        },
        "values": [
          [1767225600, "1"],
          [1767225660, "1"],
          [1767225720, "0"]
        ]
      }
    ]
  }
}
```

Ba timestamp ví dụ cách nhau đúng **60 giây**. Giá trị `"1"`/`"0"` là kết quả `up` tại **mỗi evaluation timestamp**, không nhất thiết là **một scrape diễn ra đúng vào từng timestamp đó**. Giá trị metric được biểu diễn bằng chuỗi trong JSON theo quy ước API.

## 3. Instant query khác range query như thế nào?

### 3.1. Instant query: đánh giá một lần

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'time=2026-01-01T12:03:00Z'
```

Prometheus đánh giá biểu thức tại **12:03:00**. Kết quả là một instant vector (với `up`), gồm tối đa một sample được chọn cho mỗi series có mặt.

### 3.2. Range query: lặp lại cùng phép đánh giá

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:06:00Z' \
  --data-urlencode 'step=1m'
```

Về ngữ nghĩa, giống như chạy instant query tại:

```text
12:00, 12:01, 12:02, 12:03, 12:04, 12:05, 12:06
```

và ghép các kết quả lại. Nếu chạy instant query tại chính `12:03` với **cùng dữ liệu, biểu thức và các tùy chọn liên quan**, giá trị tương ứng ở mốc `12:03` của range query phải nhất quán về mặt đánh giá PromQL.

**Ngoại lệ cần nhớ:** các biểu thức có `@ start()`, `@ end()`, hoặc phép tính phụ thuộc phạm vi query có thể dựa vào tham số của **toàn bộ range query**, nên không phải mọi kết quả đều có thể sao chép bằng một instant query đơn giản mà không điều chỉnh ngữ cảnh. Nội dung nâng cao này được giải thích ở phần sau.

### 3.3. Range query **không** đồng nghĩa biểu thức trả về range vector

Đừng nhầm hai thứ cùng có từ “range”:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Range query** | `/api/v1/query_range?query=up&start=...&end=...&step=60s` | Cách gọi API để **lặp lại đánh giá biểu thức**. |
| **Instant-vector selector** | `up{job="node-exporter"}` | Tại một thời điểm, chọn mẫu gần nhất hợp lệ cho mỗi series. |
| **Range-vector selector** | `http_requests_total[5m]` | Tại một thời điểm, lấy **nhiều mẫu** trong 5 phút gần đây cho mỗi series. |
| **Subquery** | `rate(http_requests_total[5m])[1h:1m]` | Bên trong biểu thức PromQL, đánh giá một biểu thức con nhiều lần với range/resolution riêng. |

Range-vector selector `[5m]` trả kiểu **range vector**, thường được truyền cho hàm như `rate()`, `increase()`, `avg_over_time()`. Nó **không phải lệnh gửi HTTP range query 5 phút**. Đối với `query_range`, biểu thức cấp ngoài thường phải cho kết quả **instant vector hoặc scalar** tại mỗi mốc; một range vector đứng độc lập không thể vẽ trực tiếp như một giá trị duy nhất trên mỗi mốc.

Ví dụ:

```promql
# Một bộ chọn range vector, dùng làm đầu vào cho hàm
http_requests_total{job="checkout"}[5m]

# Biểu thức có thể dùng trong range query để vẽ rate qua nhiều mốc
rate(http_requests_total{job="checkout"}[5m])
```

## 4. `step` KHÔNG phải `scrape_interval` hoặc lịch recording rules

Ba cấu hình/tham số độc lập có thể xuất hiện cùng một hệ thống:

```yaml
# Ví dụ trong prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

```text
# Ví dụ client yêu cầu:
query_range start=12:00 end=13:00 step=2m
```

| Tham số | Vai trò | Ví dụ |
|---|---|---|
| `scrape_interval` | Khoảng cách Prometheus **thu thập** từ target | 15 giây |
| `evaluation_interval` | Khoảng cách đánh giá **recording/alerting rules** nếu không bị override bởi rule group | 1 phút |
| HTTP API `step` | Khoảng cách đánh giá **biểu thức range query do client yêu cầu** | 2 phút |
| Selector `[5m]` | Độ dài cửa sổ các sample đưa vào hàm range-vector tại mỗi mốc | 5 phút |

Chúng có thể bằng nhau nhưng **không bắt buộc** và **không tự đồng bộ** với nhau. Một dashboard có thể đặt `step=2m` dù target scrape mỗi 15 giây. Điều đó **không yêu cầu Prometheus đổi scrape interval** sang 2 phút.

### 4.1. Tình huống step nhỏ hơn scrape_interval

Giả sử scrape 60 giây nhưng dashboard dùng `step=10s`. Có sáu phép đánh giá giữa hai lần scrape, nhưng các phép đánh giá của instant selector có thể **đọc lại cùng sample gần nhất**. Vì thế đồ thị Gauge có các đoạn phẳng lặp giá trị, không phải có sáu phép đo mới.

Nếu là `rate(counter[5m])`, nhiều evaluation timestamp gần nhau có thể dùng tập sample gần giống nhau. `step=10s` **không tạo thêm độ phân giải vật lý của dữ liệu gốc**.

### 4.2. Tình huống step lớn hơn scrape_interval

Nếu scrape mỗi 15 giây mà `step=5m`, trong 5 phút có thể đã lưu khoảng 20 raw samples mỗi series, nhưng range query chỉ **đánh giá** tại mốc cách nhau 5 phút. Các raw samples nằm giữa không biến mất khỏi TSDB; chúng vẫn được hàm như `rate(...[5m])` sử dụng khi đánh giá ở từng mốc.

Tuy nhiên, đối với biểu đồ `up` hoặc Gauge biến động nhanh, các thay đổi ngắn có thể không hiện ở những mốc được chọn: **bỏ lỡ trên biểu đồ** không đồng nghĩa **mất dữ liệu scrape**.

## 5. Instant selector tìm mẫu nào tại mỗi evaluation timestamp?

Một instant-vector selector như:

```promql
temperature_celsius{instance="host-a:9100"}
```

không yêu cầu phải có raw sample đúng bằng timestamp query. Với mỗi mốc `t`, engine tìm **mẫu mới nhất không sau `t`**, với điều kiện sample còn trong khoảng **lookback** và chưa bị đánh dấu stale.

### 5.1. Ví dụ: sample scrape và điểm query không khớp nhau

Giả sử TSDB có dữ liệu Gauge sau:

| Thời điểm mẫu thực | Giá trị |
|---|---:|
| 12:00:10 | 20 |
| 12:00:40 | 21 |
| 12:01:10 | 23 |

Client gọi range query từ `12:00:00` đến `12:03:00`, `step=1m`, và **không có mẫu nào trước 12:00:10**:

| Query evaluation time | Mẫu được instant selector chọn | Giá trị của điểm vẽ |
|---|---|---:|
| 12:00:00 | Chưa có mẫu ở hoặc trước mốc | **Không có điểm** |
| 12:01:00 | Mẫu 12:00:40 | 21 |
| 12:02:00 | Mẫu 12:01:10 | 23 |
| 12:03:00 | Mẫu 12:01:10, nếu còn trong lookback và chưa stale | 23 |

Giá trị `23` ở **điểm query 12:03:00** không có nghĩa sensor đã đo đúng lúc 12:03:00. Đây là kết quả **lấy mẫu gần nhất hợp lệ** cho một instant-vector selector tại thời điểm ấy.

Nếu metric không còn được exporter công bố và Prometheus ghi **staleness marker**, series có thể biến mất ở những evaluation timestamps sau marker, **dù chưa đủ 5 phút**. Vì vậy đây là minh họa cơ chế trong điều kiện **không có marker**.

### 5.2. `lookback_delta` và staleness

Theo mặc định, lookback cho instant-vector selectors là **5 phút** (có thể cấu hình ở Prometheus hoặc override theo request API). Ví dụ nếu sample mới nhất lúc 12:01:10 và đến 12:07:00 vẫn không có mẫu mới, thì nó đã cũ gần 6 phút: instant selector thường **không trả lại** điểm tại 12:07.

Tuy nhiên quy tắc stale có thể khiến series biến mất **sớm hơn** thời hạn lookback. Điều này thường xảy ra khi:

- Target scrape không còn xuất metric đó nữa.
- Một target bị loại khỏi service discovery.
- Có marker đánh dấu chuỗi không còn hiện hành.

Không nên diễn giải mọi điểm vắng là giá trị `0`. **Không có sample** và **sample có giá trị bằng 0** là hai trạng thái khác nhau.

### 5.3. Dùng `timestamp()` để thấy thời gian mẫu được chọn

```promql
timestamp(up{job="node-exporter"})
```

Hàm `timestamp()` trả **timestamp của sample** mà instant selector đã chọn, không phải mặc định là mốc evaluation time. So sánh:

```promql
time() - timestamp(up{job="node-exporter"})
```

`time()` là thời gian **đánh giá** biểu thức, còn `timestamp(up)` là thời gian **sample được chọn**. Hiệu (giây) giúp khảo sát độ trễ giữa raw sample và điểm query; nó không thay thế phép đo sức khỏe scrape, vì marker stale hoặc vắng dữ liệu có thể khiến series biến mất hoàn toàn.

Không dùng `timestamp(metric)` để đo lần backup thành công nếu exporter đưa **Unix timestamp dưới dạng giá trị Gauge**. Khi đó phải dùng `time() - backup_last_success_timestamp_seconds`.

## 6. Cửa sổ `[5m]` được tính lại tại **mỗi** mốc `step`

Khác với instant selector, một **range-vector selector**:

```promql
http_requests_total{job="checkout"}[5m]
```

chọn **nhiều mẫu trong 5 phút nhìn ngược từ mốc đánh giá hiện tại**.

Đối với selector range thông thường, cửa sổ được định nghĩa **mở ở trái, đóng ở phải**:

```text
(t - 5 phút, t]
```

Tức là:

- Mẫu có timestamp **đúng `t - 5m`** bị loại.
- Mẫu có timestamp **đúng `t`** được tính vào.
- Những mẫu nằm giữa hai mốc được đưa vào range vector.

### 6.1. Ví dụ cửa sổ khi `step=2m`

Client yêu cầu range query:

```text
start = 12:00
end   = 12:06
step  = 2m
query = rate(http_requests_total[5m])
```

Tại mỗi thời điểm, Prometheus xử lý một **cửa sổ 5 phút riêng**:

| Evaluation time | Range vector `[5m]` đọc mẫu thuộc khoảng | Quan hệ với cửa sổ khác |
|---|---|---|
| 12:00 | (11:55, 12:00] | Cửa sổ đầu |
| 12:02 | (11:57, 12:02] | Chồng lên cửa sổ 12:00 trong 3 phút |
| 12:04 | (11:59, 12:04] | Chồng lên cửa sổ 12:02 trong 3 phút |
| 12:06 | (12:01, 12:06] | Chồng lên cửa sổ 12:04 trong 3 phút |

```text
                         Các evaluation times
11:55   11:57   11:59   12:01   12:02   12:04   12:06
  |------- cửa sổ (11:55, 12:00] -------|
          |------- cửa sổ (11:57, 12:02] -------|
                  |------- cửa sổ (11:59, 12:04] -------|
                          |------- cửa sổ (12:01, 12:06] -------|
```

Sơ đồ là biểu diễn **tương đối**: bảng trên mới là giới hạn timestamp chính xác. Cần phân biệt rõ:

- **5 phút**: độ dài dữ liệu đưa vào phép tính `rate()` ở mỗi lần đánh giá.
- **2 phút**: khoảng cách giữa các lần Prometheus *chạy lại* phép tính đó.
- **15 giây**, nếu dùng `scrape_interval: 15s`: khoảng cách danh nghĩa giữa các raw samples trong TSDB.

Ba đại lượng độc lập này tạo ra hai hệ lưới thời gian: **lưới raw samples** và **lưới evaluation times**.

### 6.2. Trường hợp mẫu đúng ranh giới

Giả sử có sample vào đúng:

```text
11:55, 11:56, 11:57, 11:58, 11:59, 12:00
```

Khi evaluate `metric[5m]` tại `12:00`, mẫu 11:55 **không nằm trong** cửa sổ `(11:55, 12:00]`; các mẫu từ 11:56 đến 12:00 mới được chọn. Việc timestamp cuối có được tính không phụ thuộc sample có tồn tại thật ở `12:00`. Một mẫu vào `12:00:01` **chưa thể** được dùng cho evaluation tại `12:00`.

Đặc tính mở trái/đóng phải này có thể giải thích vì sao một range nhỏ nằm đúng ranh giới lại có ít sample hơn dự kiến.

### 6.3. `rate()` hoạt động trên những mẫu đã chọn

```promql
rate(http_requests_total{job="checkout"}[5m])
```

`rate()` ước lượng tốc độ tăng **mỗi giây** của Counter, xử lý các lần reset Counter và ngoại suy đến biên cửa sổ theo quy tắc của Prometheus. Nó cần dữ liệu lịch sử đủ để ước lượng; nếu một cửa sổ không có đủ mẫu hợp lệ, series có thể **không có giá trị rate** tại thời điểm đó.

Nếu target scrape 15 giây, một cửa sổ dài 5 phút thường có nhiều raw samples để tính; khi `step=1m`, cửa sổ 5 phút được tính lại **mỗi một phút**, dùng nhiều raw samples **chung nhau** giữa các lần.

Do đó một biểu đồ `rate(...[5m])` có thể thay đổi **mượt hơn** một Gauge thô. Điều này không chứng minh `step=1m` đã tạo ra dữ liệu có độ chính xác cao hơn scrape; nó chỉ tạo ra **nhiều lần tính toán** trên các cửa sổ dữ liệu đã tồn tại.

### 6.4. Giảm `step` không cứu được dữ liệu scrape đã mất

Giả sử trong một khoảng 5 phút có đúng một raw sample do exporter gặp sự cố hoặc scrape bị lỗi. Dù đặt `step=1s` và gọi `rate(metric[5m])` hàng trăm lần, Prometheus vẫn không có đủ các điểm nguồn cần thiết để tính tốc độ có ý nghĩa trong các cửa sổ thiếu dữ liệu.

Nếu đồ thị thiếu điểm, cần kiểm tra:

- `scrape_interval`, `scrape_timeout`, trạng thái target và `up`;
- số raw samples thực tế của metric;
- cửa sổ `[5m]` có đủ samples không;
- staleness, dữ liệu thiếu và retention;
- `step` có quá lớn khiến chart bỏ qua nhiều mốc cần quan sát không.

## 7. Tác động của `step` lên đồ thị

Giả sử đang xem 24 giờ lịch sử của một metric:

| `step` | Số evaluation times lý thuyết cho đúng 24 giờ, gồm hai đầu | Bình luận |
|---|---:|---|
| `15s` | 5.761 | Rất dày, có thể tốn CPU/RAM/query transfer khi nhiều series |
| `1m` | 1.441 | Độ phân giải tương đối cao, thường hợp lý cho nhiều đồ thị |
| `5m` | 289 | Ít điểm hơn, phù hợp xu hướng dài hơn |
| `15m` | 97 | Xem xu hướng thô, có thể bỏ qua biến động ngắn |
| `1h` | 25 | Tổng quan 24 giờ, không phù hợp xem spike ngắn |

Con số theo công thức `floor(24h / step)+1` với **start/end trùng lưới**; số điểm **thực trả cho từng series** có thể ít hơn vì vắng dữ liệu, staleness hoặc những điều kiện truy vấn khác.

### 7.1. Step càng nhỏ có luôn tốt hơn?

**Không**. Một khoảng 24 giờ với 1.000 series và `step=15s` có tối đa khoảng:

```text
1.000 series × 5.761 evaluation times
= 5.761.000 điểm dữ liệu đầu ra
```

Khi tăng lên 20.000 series, số giá trị có thể lên đến hơn 100 triệu. Đây là **phép ước lượng kích thước kết quả tối đa**, không phải số mẫu luôn trả về. Chưa tính dữ liệu Prometheus phải đọc và tính toán bên trong các hàm `rate()`, `histogram_quantile()`, tổng hợp hoặc subquery.

Một query trả **một series sau `sum()`** vẫn có thể xử lý hàng triệu series đầu vào trước khi tổng hợp. Vì thế lựa chọn `step` là **một phần** của tối ưu truy vấn, không thay thế việc giảm cardinality, giới hạn selector và thiết kế recording rules.

### 7.2. Step lớn có thể che giấu một outage ngắn

Giả sử `up` của một target:

```text
12:00  up=1
12:01  up=0
12:02  up=0
12:03  up=1
12:04  up=1
12:05  up=1
```

Nếu đồ thị dùng `step=5m` và đánh giá tại `12:00` và `12:05`, hai điểm được vẽ có thể đều bằng `1`. Điều này **không có nghĩa Prometheus chưa từng quan sát outage**; chỉ có nghĩa truy vấn đã không lấy các evaluation timestamps tương ứng với khoảng thất bại.

Nếu muốn biểu diễn **giá trị thấp nhất của up trong mỗi cửa sổ**, có thể xem:

```promql
min_over_time(up{job="node-exporter"}[5m])
```

Tại mốc đánh giá sau outage, biểu thức này có thể cho giá trị `0` nếu cửa sổ 5 phút còn chứa raw samples `up=0`. Nó không sửa được trường hợp **target biến mất khỏi discovery** hoặc series không còn dữ liệu; phải xem ngữ nghĩa vắng series riêng.

**Lựa chọn thực tế:** biểu đồ live cần thấy sự cố ngắn nên có độ phân giải hợp lý và window phù hợp; một bảng SLA dài hạn có thể cần metric tổng hợp/recording rule để giữ thông tin sự cố mà không phải tải hàng triệu raw points mỗi lần mở dashboard.

### 7.3. Căn chỉnh thời điểm và hiệu ứng “đồ thị đổi khi refresh”

Xét hai range query có cùng `step=60s` nhưng khác `start`:

```text
A: start=12:00:00 → 12:00:00, 12:01:00, 12:02:00, ...
B: start=12:00:30 → 12:00:30, 12:01:30, 12:02:30, ...
```

Dù `step` giống nhau, **lưới evaluation times lệch nhau 30 giây**. Với instant selector, sample gần nhất có thể khác; với `rate(counter[5m])`, các cửa sổ cũng lệch 30 giây. Hai đồ thị có thể không giống hoàn toàn khi dữ liệu biến động nhanh.

Hệ thống dashboard/query frontend đôi khi **căn chỉnh** hoặc điều chỉnh khoảng thời gian/trục thời gian để tối ưu cache và hiển thị. Vì thế khi so sánh kết quả, phải đối chiếu **start, end, step thực sự được gửi**, không chỉ nhìn bộ lọc “Last 1 hour” trên giao diện.

## 8. Chọn `step` cho Grafana và các client

Grafana thường tính toán khoảng cách điểm dựa trên:

- Tổng độ dài khoảng thời gian dashboard đang hiển thị.
- Độ rộng panel hoặc giới hạn **Max data points**.
- Cấu hình **Min interval**, độ phân giải datasource hoặc các giới hạn riêng.
- Loại query (instant hay range) và khả năng server/query frontend.

Một ước tính khởi đầu đơn giản:

```text
step mong muốn ≈ (end - start) / số điểm mục tiêu
```

Ví dụ dashboard hiển thị 24 giờ và panel mong muốn khoảng 400 điểm:

```text
24 giờ = 86.400 giây
86.400 / 400 = 216 giây ≈ 3 phút 36 giây
```

Client có thể làm tròn step theo những khoảng được hỗ trợ hoặc theo cấu hình. Vì vậy công thức chỉ là **ước lượng thiết kế**, không phải cam kết giá trị mà Grafana sẽ gửi.

### 8.1. `$__interval` trong Grafana

Trong Grafana, biến `$__interval` thường phản ánh **một khoảng độ phân giải được dashboard tính toán**. Nó không phải biến cấu hình của server Prometheus. Giá trị cụ thể phụ thuộc khoảng thời gian, panel và datasource.

Ví dụ biểu thức sử dụng biến khoảng thời gian:

```promql
avg_over_time(node_load1{job="node-exporter"}[$__interval])
```

Chỉ dùng khi window mang ý nghĩa hợp lý và dashboard hỗ trợ interpolation. Nếu `$__interval` rất nhỏ so với `scrape_interval`, nhiều cửa sổ có thể chứa ít hoặc không có mẫu. **Không mặc định** một biến độ phân giải là lựa chọn đúng cho mọi loại hàm.

### 8.2. `$__rate_interval` trong Grafana

Đối với Counter, Grafana có biến `$__rate_interval` nhằm chọn khoảng xem lại thuận tiện cho `rate()`, thường có tính đến scrape interval và độ phân giải query:

```promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
```

Sự khác biệt:

- **Step của range query**: mỗi bao lâu client yêu cầu **một lần đánh giá**.
- **`$__rate_interval` hoặc selector `[5m]`**: mỗi lần đánh giá phải **nhìn lại bao xa** để tính tốc độ.
- **Scrape interval**: các raw samples trong cửa sổ thường cách nhau bao xa.

Nếu Grafana tự động tăng step từ `30s` lên `5m` khi mở rộng khoảng xem, điều đó **không có nghĩa** Prometheus tăng `scrape_interval` hay đã mất những raw samples giữa hai điểm graph. Cần xem **Query Inspector** của Grafana hoặc request thật gửi tới Prometheus để xác định.

### 8.3. Một số nguyên tắc chọn step

1. Với đồ thị **live vài phút**, chọn step đủ nhỏ để phản ánh những thay đổi cần phát hiện, nhưng không kỳ vọng chi tiết nhỏ hơn dữ liệu scrape.
2. Với đồ thị **7–30 ngày**, dùng step lớn hơn để tránh hàng triệu output points; khi cần khảo sát sự cố, zoom vào một khoảng nhỏ hơn.
3. Với **Counter**, chọn `rate` window đủ raw samples để ổn định, và không nhầm window đó với step.
4. Với **Gauge** biến động mạnh, cân nhắc `max_over_time`/`min_over_time` khi muốn bảo toàn cực trị trong từng cửa sổ, thay vì chỉ dùng điểm tức thời.
5. Với truy vấn tốn tài nguyên hoặc nhiều series, lọc nhãn, tổng hợp có chủ đích và cân nhắc recording rules trước khi chỉ tăng step.
6. Đảm bảo Grafana và Prometheus đều dùng cùng thời gian tuyệt đối khi so sánh kết quả; timezone hiển thị không được thay đổi **ý nghĩa timestamp UTC** đã gửi.

## 9. Subquery có `resolution` riêng: `[1h:1m]`

Một **subquery** dùng cú pháp:

```text
<instant_vector_expression>[<range>:<resolution>]
```

Ví dụ:

```promql
rate(http_requests_total{job="checkout"}[5m])[1h:1m]
```

Nó yêu cầu đánh giá biểu thức con `rate(http_requests_total[5m])` tại nhiều mốc bên trong **một cửa sổ 1 giờ**, với **resolution nội bộ 1 phút**, rồi trả về một **range vector** cho phần biểu thức bao ngoài. Khi muốn lấy một giá trị duy nhất tại mỗi mốc range query bên ngoài, ta có thể bọc hàm:

```promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
```

### 9.1. Hai vòng lặp thời gian

Giả sử client gọi `query_range` với `step=5m` và biểu thức có subquery `[1h:1m]`:

```text
VÒNG NGOÀI:   evaluate tại 12:00, 12:05, 12:10, ...

Ở mỗi mốc vòng ngoài:
  SUBQUERY:  evaluate rate(...) ở nhiều mốc cách nhau 1 phút
             trên một cửa sổ 1 giờ trước mốc đó
  OUTER FUNC: max_over_time(...) tổng hợp các kết quả subquery
```

Như vậy:

| Đại lượng | Giá trị | Phạm vi |
|---|---|---|
| Query_range `step` | `5m` | Mốc đánh giá **ngoài cùng** |
| Subquery `[1h:1m]` — range | `1h` | Độ dài dữ liệu kết quả con xem lại |
| Subquery `[1h:1m]` — resolution | `1m` | Khoảng cách các phép đánh giá **bên trong** |
| `rate(...[5m])` | `5m` | Cửa sổ raw Counter cho **mỗi lần tính rate con** |

Ba độ dài ở trên có thể khác nhau. **Không** suy ra subquery resolution mặc định luôn bằng step của HTTP query_range. Khi bỏ `:resolution`, Prometheus dùng **global evaluation interval** của engine theo ngữ nghĩa subquery; các mốc bên trong có quy tắc căn chỉnh riêng.

### 9.2. Khi nào cần subquery?

Subquery thích hợp khi muốn tính thống kê của một biểu thức đã được biến đổi theo thời gian, ví dụ **giá trị rate cao nhất trong một giờ qua**. Nhưng nó có thể làm tăng đáng kể chi phí vì mỗi lần evaluate bên ngoài cần nhiều lần evaluate bên trong.

Nếu dashboard có 300 mốc outer step và mỗi subquery cần hàng chục inner steps trên nhiều series, truy vấn có thể nặng. Khi truy vấn lặp lại thường xuyên, cân nhắc một **recording rule** cho tốc độ ban đầu; sau đó query thống kê dài hạn trên series đã ghi lại.

## 10. Modifier `offset` và `@`: thay đổi thời gian được đọc, không đổi lưới step

### 10.1. `offset` trượt vùng dữ liệu theo từng evaluation time

```promql
rate(http_requests_total{job="checkout"}[5m] offset 1h)
```

Ở mốc outer evaluation `t=12:00`, biểu thức đọc cửa sổ dữ liệu xung quanh **11:00**, cụ thể `(10:55, 11:00]` với `[5m]`. Ở mốc `t=12:05`, cửa sổ tương ứng là `(11:00, 11:05]`. Lưới outer vẫn là 12:00, 12:05, ...; chỉ **dữ liệu được truy xuất** đã lùi một giờ.

`offset` được dùng cho so sánh “hiện tại so với 1 giờ trước” hoặc “hôm nay so với hôm qua”, nhưng phải lưu ý tốc độ, labels và khung thời gian tương ứng.

### 10.2. `@ end()` cố định thời điểm đọc

```promql
rate(http_requests_total{job="checkout"}[5m] @ end())
```

Trong một range query, `end()` ở `@` được xác định theo **mốc end của toàn bộ query**, và giữ nguyên cho tất cả các outer evaluation steps. Vì vậy biểu thức trên có thể trả **cùng kết quả** tại nhiều mốc bên ngoài, tạo thành một đường phẳng dù dữ liệu gốc thay đổi.

Tương tự:

```promql
http_requests_total{job="checkout"} @ start()
```

đọc dữ liệu tại mốc bắt đầu của toàn bộ range query. Với **instant query**, `start()` và `end()` dùng trong `@` cùng trỏ tới thời điểm đánh giá instant query.

Đừng nhầm `@ end()` là cách chỉ “đánh giá thêm tại end nếu end không trùng lưới”. Nó **không thêm outer evaluation timestamp**; nó chỉ thay đổi timestamp mà một selector dùng để đọc dữ liệu. Quy tắc `start + n × step ≤ end` vẫn áp dụng cho outer range query.

### 10.3. `time()` là thời gian outer evaluation

```promql
time() - timestamp(up{job="node-exporter"})
```

Ở mỗi outer `t`, `time()` được đánh giá bằng thời điểm `t` ấy; không tự cố định bằng thời gian hiện tại của máy đang chạy trình duyệt. Đây là lý do range query lịch sử không dùng giờ hiện tại để tính mọi điểm “tuổi sample”.

Nếu query có `@` hoặc `offset`, `timestamp(selector)` có thể thuộc thời điểm khác với outer `time()`; kết quả chênh lệch cần được hiểu theo modifier đã áp dụng.

## 11. Vì sao range query có điểm thiếu, trùng hoặc bị chặn?

### 11.1. Điểm thiếu do vắng series

Range query không bảo đảm mọi series trả dữ liệu tại **tất cả** mốc đánh giá. Ví dụ:

- Metric mới bắt đầu xuất lúc 12:03: các mốc trước đó có thể không có dữ liệu.
- Metric bị loại khỏi exporter hoặc target discovery: series có thể stale và biến mất ở các mốc sau.
- Hàm `rate(metric[5m])` không đủ raw samples ở một số cửa sổ: không có giá trị rate.
- Aggregation hoặc phép toán vector matching không có series phù hợp: kết quả rỗng.
- Dữ liệu ở ngoài retention hoặc server chưa ingest: query lịch sử có thể trống.

**Không nên tự động thay mọi giá trị thiếu bằng 0** khi ý nghĩa nghiệp vụ khác nhau. Missing data có thể biểu diễn sự cố thu thập, target biến mất hoặc metric chưa từng tồn tại.

### 11.2. Vì sao một giá trị lặp nhiều điểm?

Với Gauge hoặc `up`, các evaluation timestamps khác nhau có thể **chọn cùng một raw sample** vì không có sample mới nào ở giữa. Vì vậy nhiều điểm trả cùng giá trị không phải dữ liệu bị nhân bản về mặt scrape.

Với `@ end()`, cùng một selector có thể đọc **cố định một mốc lịch sử** cho mọi outer step, nên kết quả lặp vì ngữ nghĩa biểu thức, không phải vì engine làm sai.

### 11.3. Vì sao tăng step lại thay đổi hình dạng?

Một `step` lớn hơn thay đổi **các timestamp mà biểu thức được đánh giá**, không chỉ giảm số điểm bằng cách xóa ngẫu nhiên điểm cũ. Do vậy:

- Đối với instant selector, mốc mới có thể lấy raw sample khác.
- Đối với `rate(...[5m])`, cửa sổ 5 phút dịch chuyển đến các mốc khác.
- Các spike ngắn hoặc giai đoạn `up=0` có thể không trùng bất kỳ evaluation timestamp nào.
- Nếu có subquery hay biểu thức với `@ start()/end()`, cần xem cả những phụ thuộc thời gian bên trong.

Khi so sánh hai truy vấn, **nếu chúng có chung một evaluation timestamp và cùng ngữ nghĩa/tham số**, ta có thể so sánh kết quả tại đúng mốc đó. **Không** so sánh điểm có timestamp khác nhau như thể chúng là cùng một quan sát.

### 11.4. Giới hạn hiệu năng của truy vấn

Những dấu hiệu có thể gặp:

- HTTP query timeout hoặc trả lỗi do giới hạn phía server/query frontend.
- Kết quả có nhiều series, mỗi series có nhiều điểm; payload JSON lớn.
- Truy vấn `rate`/`histogram_quantile`/subquery nặng vì nhiều raw samples.
- Grafana tự tăng step hoặc áp dụng Max data points để giảm độ phân giải.

Giải pháp theo thứ tự hợp lý:

1. **Thu hẹp selector**: `job`, `namespace`, `environment` và tên metric cần thiết.
2. **Giảm số series hiển thị** bằng `sum by(...)` hoặc `topk(...)` đúng mục đích; nhớ rằng phép tổng hợp vẫn có chi phí đọc đầu vào.
3. **Thu hẹp khoảng thời gian** khi điều tra sâu, hoặc **tăng step** khi xem lịch sử dài.
4. **Dùng recording rules** cho những truy vấn đắt lặp lại, cân nhắc cách lưu trữ dài hạn nếu retention local không đủ.
5. **Kiểm tra scrape health và cardinality** thay vì cho rằng mọi sự chậm chạp xuất phát từ `step`.

## 12. Quy trình kiểm tra một range query ngoài thực tế

### 12.1. Đối chiếu API instant và range tại cùng mốc

Giả sử cần kiểm tra điểm `12:03` trên đồ thị:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'time=2026-01-01T12:03:00Z'

curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:06:00Z' \
  --data-urlencode 'step=1m'
```

Trong hai request này, range query có **một mốc đúng 12:03**. So sánh giá trị tại mốc ấy, kiểm tra labels, và giữ nguyên các điều kiện liên quan như `lookback_delta`. Nếu biểu thức là `up` không có `@`/subquery phụ thuộc ngữ cảnh, hai cách phải đánh giá nhất quán với cùng dữ liệu.

Nếu client làm tròn `start` thành `12:00:30`, range query `step=1m` không có mốc 12:03:00; khi đó hãy so sánh với instant query tại `12:03:30`, không phải 12:03:00.

### 12.2. Kiểm tra điều gì trong Grafana?

- **Query Inspector**: request `query_range` thực gửi đi, các tham số `start`, `end`, `step` và payload trả về.
- **Panel / Max data points / Min interval**: có làm step tăng khi mở rộng khung thời gian không?
- **PromQL expression**: dùng `[5m]`, `$__rate_interval`, subquery `[1h:1m]` hay `@ end()` không?
- **Datasource**: đang đọc local Prometheus hay hệ thống tổng hợp nhiều shard/replica? Có HA dedup, downsampling hoặc giới hạn riêng không?
- **Raw samples**: metric tồn tại trong khoảng đó không, target scrape có bị lỗi hoặc thay đổi nhãn khiến series bị chia thành nhiều đoạn không?

Việc một backend khác có thêm **downsampling** hoặc lớp query cache không thay đổi định nghĩa cơ bản của `step` trong Prometheus HTTP API, nhưng có thể ảnh hưởng chi tiết nguồn dữ liệu mà dashboard cuối cùng dùng. Cần kiểm tra đúng thành phần đang thực thi truy vấn.

### 12.3. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / khắc phục |
|---|---|---|
| Không có điểm đúng mốc `end` | `end` không nằm trên lưới `start+n×step` | Tính lại các mốc; đặt start/step tương ứng. |
| Biểu đồ thưa dù scrape dày | Client dùng step lớn | Xem request thực tế, giảm step/zoom in khi cần. |
| Có nhiều điểm lặp giá trị | step nhỏ hơn scrape interval, instant selector dùng cùng raw sample | Dùng `timestamp(metric)` để kiểm tra sample time. |
| `rate` có lỗ hổng | Cửa sổ `[5m]` thiếu sample hoặc Counter không đủ hai điểm | Xem scrape gaps, tăng window hợp lý nếu phù hợp. |
| `up` không thấy outage ngắn | Các evaluation times bước qua giai đoạn `up=0` | Giảm step hoặc dùng `min_over_time(up[window])` khi phù hợp. |
| Query trả ít hơn N điểm/series | Series chưa tồn tại, stale, thiếu samples hoặc phép toán cho kết quả rỗng | Xác minh TSDB/labels/staleness ở từng mốc. |
| Bắt đầu truy vấn trước mốc có dữ liệu | Metric chưa ingest hoặc retention không đủ | Đối chiếu thời điểm đầu tiên có series. |
| `timestamp(up)` khác timestamp trên đồ thị | Raw sample time khác evaluation time | Đây là hành vi thường gặp; không nhầm hai timestamp. |
| Đổi step thì đường biểu đồ hơi khác | Evaluation times và các cửa sổ PromQL dịch chuyển | So sánh tại các mốc chung, kiểm tra window/rate. |
| Một điểm không thay đổi khi dùng `@ end()` | Selector được cố định vào end toàn query | Bỏ `@` nếu muốn cửa sổ trượt theo mỗi mốc. |
| Query timeout với step rất nhỏ | Quá nhiều đánh giá, series hoặc range/subquery nặng | Tăng step hợp lý, giới hạn series, recording rules. |

## 13. Bài thực hành: tự tính mốc và kết quả

### 13.1. Bài 1 — tính số evaluation times

Một client gửi:

```text
start = 09:00:00
end   = 09:07:00
step  = 90s
```

**Yêu cầu:** liệt kê chính xác tất cả evaluation timestamps, tính số lần đánh giá và trả lời liệu mốc end có được đánh giá không.

**Lời giải:**

```text
09:00:00
09:01:30
09:03:00
09:04:30
09:06:00
```

Mốc kế là `09:07:30` lớn hơn `end=09:07:00`, nên không được đánh giá. Có `floor(7 phút / 1,5 phút)+1 = 5` mốc; **không** có điểm đúng 09:07.

### 13.2. Bài 2 — start trùng end

```text
start = 10:00:00
end   = 10:00:00
step  = 30s
```

**Lời giải:** chỉ **một lần** đánh giá tại 10:00:00. `step=30s` không khiến range query tự truy vấn các raw samples trong 30 giây trước đó. Chỉ khi biểu thức có selector `[30s]` hoặc window khác thì mới truy xuất dữ liệu lịch sử theo cửa sổ ấy.

### 13.3. Bài 3 — phân biệt ba độ dài thời gian

Prometheus scrape Counter mỗi 15 giây, client dùng `query_range step=2m` và biểu thức:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
```

**Câu hỏi:**

1. Prometheus thu thập raw samples cách nhau bao lâu (theo cấu hình)?
2. Hàm `rate()` tính trên cửa sổ bao lâu tại mỗi mốc?
3. Client nhận các điểm graph cách nhau bao lâu?
4. Nếu giảm `step` xuống 15 giây, raw scrape interval có tự giảm không?

**Đáp án:** lần lượt **15 giây**, **5 phút**, **2 phút**, **không**. Việc giảm step chỉ yêu cầu **nhiều lần đánh giá** hơn; raw samples không tự thay đổi.

### 13.4. Bài 4 — cửa sổ mở trái, đóng phải

Raw samples `http_requests_total` có timestamp:

```text
11:55:00, 11:57:00, 11:58:00, 12:00:00
```

Hỏi `http_requests_total[5m]` khi đánh giá tại `12:00:00` chứa những mốc nào.

**Đáp án:** `11:57:00, 11:58:00, 12:00:00`. Mẫu đúng `11:55:00` nằm trên **biên trái** của khoảng `(11:55,12:00]` nên không được chọn.

### 13.5. Bài 5 — đọc sample gần nhất

Giả sử một Gauge có raw samples:

```text
12:00:10 → 10
12:00:45 → 12
12:01:15 → 15
```

Không có staleness marker và lookback mặc định đủ lớn. Khi `query_range` đánh giá instant selector `temperature_celsius` tại `12:01:00` và `12:02:00`, kết quả gì?

**Đáp án:**

- Tại `12:01:00` chọn mẫu gần nhất `12:00:45` → **12**.
- Tại `12:02:00` chọn mẫu gần nhất `12:01:15` → **15**.

Timestamp của **điểm query** vẫn là 12:01 và 12:02, không phải timestamp raw 12:00:45 và 12:01:15.

### 13.6. Bài 6 — step lớn có che outage?

Target `up` bằng 0 từ 12:01 đến 12:02, còn 12:00 và 12:05 bằng 1. Range query `up` chỉ đánh giá tại 12:00 và 12:05 sẽ báo gì?

**Đáp án:** có thể chỉ thấy hai điểm bằng 1 và **không hiển thị outage**. Nhưng raw metrics vẫn có thể chứa `up=0` trong khoảng. Có thể giảm step hoặc dùng biểu thức phù hợp như `min_over_time(up[5m])` tại những mốc bao phủ khoảng lỗi, đồng thời lưu ý vắng target khác với `up=0`.

### 13.7. Bài 7 — subquery có mấy loại độ phân giải?

Client gọi `query_range` với `step=10m` và biểu thức:

```promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
```

**Đáp án:**

- 10 phút = outer step: khoảng cách các điểm mà API trả cho đồ thị.
- 1 giờ = thời gian subquery xem lại ở mỗi outer evaluation.
- 1 phút = inner resolution của các lần đánh giá `rate()` bên trong subquery.
- 5 phút = cửa sổ raw Counter để tính **mỗi lần `rate()`**.

Không thay `step=10m` bằng “mỗi phút” chỉ vì trong PromQL xuất hiện `[1h:1m]`.

### 13.8. Bài 8 — `@ end()` và `offset`

Client hỏi dữ liệu từ 12:00 đến 12:10, `step=5m`. Đọc biểu thức:

```promql
rate(http_requests_total[5m] @ end())
```

**Hỏi:** tại outer evaluation 12:00, biểu thức có đọc `rate` tại 12:00 không?

**Đáp án:** không theo mặc định đó: `@ end()` cố định selector vào **12:10**, nên ở outer 12:00 nó vẫn đọc cửa sổ `(12:05,12:10]`. Các outer evaluation timestamps vẫn là 12:00, 12:05, 12:10, nhưng dữ liệu nguồn được giữ cố định tại end.

Nếu thay bằng:

```promql
rate(http_requests_total[5m] offset 1h)
```

thì tại outer 12:00, dữ liệu đọc quanh **11:00**, còn tại outer 12:05 đọc quanh **11:05**. Vùng dữ liệu nguồn **trượt theo outer time**, khác với `@ end()`.

### 13.9. Bài 9 — ước lượng số lượng điểm

Một dashboard hiển thị đúng 24 giờ, outer `step=1m` và có 500 series luôn có dữ liệu. Bỏ qua giới hạn/timeout và thay đổi nhãn:

```text
Số mốc/series = floor(24h / 1m) + 1 = 1.441
Tổng số điểm tối đa = 500 × 1.441 = 720.500
```

Nếu đổi step thành `5m`, số mốc còn `289` mỗi series, tức tối đa `144.500` điểm. Nhưng dữ liệu nội bộ để tính `rate(...[5m])` có thể vẫn phải đọc nhiều raw samples ở mỗi cửa sổ; **không** coi số điểm trả về là ước lượng chính xác thời gian CPU truy vấn.

### 13.10. Bài 10 — sửa một hiểu lầm thường gặp

Nhận định: “Prometheus scrape mỗi 15 giây, nên muốn xem toàn bộ dữ liệu gốc chỉ cần đặt `step=15s`.”

**Đáp án:** chưa chính xác. Range query vẫn **đánh giá biểu thức tại lưới timestamp do client chọn**, có thể không trùng timestamp scrape thực vì jitter, scrape duration, timestamp khác, staleness hoặc hệ thống căn chỉnh lưới. `step=15s` không bắt Prometheus trả nguyên xi mọi raw sample. Muốn khám phá raw timestamps có thể dùng truy vấn instant/range phù hợp, API query kiểu khác dành cho series/mẫu hoặc quan sát `timestamp(metric)` với giới hạn của phương pháp. Điều cốt lõi là **raw samples** và **evaluation points** khác nhau.

## 14. Checklist thực hành và ghi nhớ

- **Range query = nhiều lần instant evaluation** của cùng một biểu thức tại `start + n × step`, với `n≥0` và thời điểm **không vượt end**.
- `start` và `end` là **giới hạn bao gồm**; `end` chỉ tạo điểm cuối nếu **đúng trên lưới step**.
- Khi khoảng và step hợp lệ, `N = floor((end-start)/step)+1` là **số mốc đánh giá**, không phải cam kết mỗi series có đủ N giá trị.
- `step` là **độ phân giải trả kết quả query**, không đồng nhất với `scrape_interval`, `evaluation_interval` hoặc `[5m]`.
- **Instant selector** tại mỗi mốc thường chọn raw sample mới nhất không sau mốc và còn hợp lệ theo **lookback/staleness**; không nhất thiết có sample đúng timestamp trên đồ thị.
- **Range vector `[5m]`** tại mỗi mốc đọc cửa sổ `(t-5m,t]`; `rate(counter[5m])` được tính lại cho từng evaluation time, các cửa sổ có thể chồng nhau.
- `[1h:1m]` của **subquery** có range và resolution **riêng**, không tự bằng HTTP step; `offset` trượt vùng dữ liệu, còn `@ end()` cố định thời gian đọc nguồn.
- **Step quá lớn có thể che biến động ngắn**; **step quá nhỏ tăng số phép đánh giá** nhưng không tạo raw measurements mới.
- Khi sai kết quả, kiểm tra cùng lúc: **mốc start/end/step thực gửi, labels, raw samples, lookback, staleness, cửa sổ PromQL, Grafana interval, retention và query limits**.
- Với hệ thống nhiều series/cardinality cao, cần phối hợp selector hợp lý, recording rules và độ phân giải phù hợp, không trông chờ một tham số step giải quyết mọi vấn đề hiệu năng.

## Tài liệu tham khảo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, vector selectors, cửa sổ range vector, lookback, staleness, `offset`, `@` và subquery.
- [Prometheus — HTTP API / Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/#range-queries): `query`, `start`, `end`, `step`, ví dụ JSON matrix và `lookback_delta`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `min_over_time()`, `timestamp()` và `time()`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): lưu biểu thức thường dùng và tần suất đánh giá rules.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): truy vấn Counter, rates, subqueries và tổng hợp.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): cách panel chọn range query, Min step, Query Inspector và các biến khoảng thời gian như `$__rate_interval`.
- [Grafana — Global variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables): `$__interval`, `$__range` và bối cảnh độ phân giải dashboard.
