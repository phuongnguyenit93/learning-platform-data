# Ngữ nghĩa cumulative hoặc delta và tính tương thích của đường chuyển đổi

## Mục tiêu bài học

OpenTelemetry (OTel) và Prometheus đều đo hệ thống bằng metrics, nhưng **không phải mọi điểm dữ liệu mang cùng một ý nghĩa thời gian**. Trong OTel, một `Sum` hoặc `Histogram` có thể phản ánh tổng từ một mốc bắt đầu cố định (**cumulative temporality**) hoặc chỉ phản ánh các sự kiện trong một khoảng đo mới nhất (**delta temporality**). Prometheus truyền thống sử dụng **counter tích lũy** để tính `rate()` và `increase()`. Nếu đưa một giá trị delta trực tiếp vào luồng cumulative mà không chuyển đổi đúng, biểu đồ vẫn có thể hiện số nhưng ý nghĩa sẽ sai.

Bài thuộc chương **OpenTelemetry** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ thu thập time series, scrape/discovery/relabeling đến PromQL, recording/alerting rules, TSDB, Grafana và kiểm soát hiệu năng/cardinality.

Sau bài này, người học có thể:

1. Đọc `AggregationTemporality=CUMULATIVE/DELTA` cùng `StartTimeUnixNano` và `TimeUnixNano` trong OTLP metric points.
2. Tính tay giá trị delta từ hai cumulative points, và cộng delta points thành cumulative khi **các khoảng thời gian liền mạch và cùng stream**.
3. Biết tại sao `Counter`, `UpDownCounter`, `Gauge`, `Histogram` và `ExponentialHistogram` có khả năng chuyển đổi khác nhau.
4. Phân biệt OTLP push, Prometheus pull exporter, OTel Collector `prometheus` receiver và Prometheus native OTLP receiver.
5. Đặt chuyển đổi ở **đúng tầng** và hiểu processor nào giữ state, cần sticky routing hay có rủi ro mất state.
6. Nhận diện resets, gaps, overlapping intervals, duplicate points, out-of-order delivery và identity collisions.
7. Hiểu những giới hạn của histogram min/max, buckets và exemplars khi đổi temporality.
8. Chọn đúng PromQL cho **cumulative counters đã chuyển đổi** so với **raw delta** nếu backend thực sự hỗ trợ.
9. Vận hành và giám sát chuyển đổi stateful khi scale Collector/Prometheus HA.
10. Kiểm chứng đường chuyển đổi bằng ví dụ tính tay, query, log và các bài tập/ checklist.

**Phạm vi phiên bản:** Các tính năng Prometheus OTLP delta conversion/native delta ingestion có feature flags và đang phát triển; không mặc định tất cả phiên bản đều hỗ trợ chúng. Mẫu lệnh trong bài dành cho lab và cần đối chiếu `--help`, CRD/config thực và tài liệu backend trước khi triển khai.

## 1. Temporality là tính chất của điểm đo, không phải của giao thức

### 1.1. Định nghĩa chính xác

**Cumulative:** Điểm tại `T2` biểu diễn kết quả tổng hợp trên toàn khoảng `(T0, T2]`, với `T0` là thời gian bắt đầu stream/epoch.

**Delta:** Điểm tại `T2` biểu diễn kết quả tổng hợp của riêng khoảng `(T1, T2]`, tiếp nối điểm trước `(T0, T1]` nếu có.

~~~mermaid
flowchart LR
  T0["T0: khởi tạo"] --> T1["T1"] --> T2["T2"] --> T3["T3"]
  T0 -. "Cumulative (T0,T1]" .-> T1
  T0 -. "Cumulative (T0,T2]" .-> T2
  T0 -. "Cumulative (T0,T3]" .-> T3
  T1 -- "Delta (T1,T2]" --> T2
  T2 -- "Delta (T2,T3]" --> T3
~~~

Mỗi khoảng theo OTel data model được hiểu là **mở ở start và đóng ở end**: `(StartTime, Time]`. Không chỉ nhìn giá trị số để đoán nó là delta hay cumulative.

### 1.2. Timestamps OTLP có ý nghĩa

OTLP metric datapoint có các timestamps liên quan:

- `StartTimeUnixNano`: mốc bắt đầu cửa sổ đo/chu kỳ tích lũy.
- `TimeUnixNano`: thời điểm kết thúc, khi điểm dữ liệu có hiệu lực.
- `AggregationTemporality`: đặc tính của **Sum, Histogram, ExponentialHistogram** (ví dụ `AGGREGATION_TEMPORALITY_CUMULATIVE` hoặc `AGGREGATION_TEMPORALITY_DELTA`).

Với cumulative, `StartTimeUnixNano` thường giữ nguyên qua những lần export cùng series/epoch. Với delta, mốc start tiến tới thời điểm kết thúc lần trước. Khi producer reset, start time phải thể hiện một **epoch mới**; tuyệt đối không giả định mọi điểm có cùng label set từ ngày đầu là cùng một counter vĩnh viễn.

OTLP không phải Prometheus text exposition: nó mô tả resource, instrumentation scope, metric type, unit, attributes, timestamps, temporality và datapoints. Chuyển sang Prometheus có thể thay đổi một phần biểu diễn/metadata.

### 1.3. Temporality khác metric kind và transport

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `Sum` monotonic | Đại lượng có chỉ tăng trong một epoch không? | Request counter |
| `Sum` non-monotonic | Đại lượng cộng/trừ trong thời gian? | UpDownCounter của số tác vụ đang chạy |
| `Histogram` | Phân phối observations trong khoảng nào? | Request durations |
| `CUMULATIVE`/`DELTA` | Điểm tổng hợp trên khoảng thời gian nào? | `(T0,Tn]` hay `(Tn-1,Tn]` |
| OTLP/gRPC, OTLP/HTTP | Dữ liệu di chuyển bằng transport gì? | Push từ SDK tới Collector |
| Prometheus text/OpenMetrics | Exposition được scraper đọc ở định dạng gì? | `GET /metrics` |
| Prometheus Counter | TSDB/PromQL giải thích giá trị tích lũy ra sao? | `rate(http_requests_total[5m])` |

“OTLP luôn delta” là sai: OTLP hỗ trợ cả hai temporalities. “Push thì delta, pull thì cumulative” cũng không phải luật giao thức; trong thực tế **Prometheus exposition path thường cumulative**, còn OTLP có thể là cả hai tùy SDK/reader/exporter.

### 1.4. Vì sao sự khác biệt ảnh hưởng vận hành?

Nếu một hệ thống ghi một delta là `7` ở phút 2 rồi `5` ở phút 3 vào metric tên `requests_total` mà Prometheus coi là cumulative counter:

~~~text
t=60s   value=7
t=120s  value=5
~~~

Prometheus có thể hiểu giá trị giảm là **counter reset**. `rate()` sẽ đưa ra kết quả sai về tốc độ thực. Đổi tên metric thành `requests_delta` không tự đổi semantics của functions/backend; phải đồng bộ **kiểu dữ liệu/temporality và PromQL** trên đường chuyển.

## 2. Bảng số: cùng một hiện tượng, hai cách xuất dữ liệu

### 2.1. Counter yêu cầu HTTP

Một service xử lý requests trong các khoảng 1 phút:

| Khoảng | Request mới trong khoảng | Counter tích lũy cuối khoảng |
|---|---:|---:|
| `(00:00,00:01]` | 8 | 8 |
| `(00:01,00:02]` | 5 | 13 |
| `(00:02,00:03]` | 12 | 25 |
| `(00:03,00:04]` | 0 | 25 |
| `(00:04,00:05]` | 9 | 34 |

Cumulative points (cùng `StartTime=00:00`):

~~~text
Time    Start   Value
00:01   00:00       8
00:02   00:00      13
00:03   00:00      25
00:04   00:00      25
00:05   00:00      34
~~~

Delta points:

~~~text
Time    Start   Value
00:01   00:00       8
00:02   00:01       5
00:03   00:02      12
00:04   00:03       0
00:05   00:04       9
~~~

Tổng số requests sau 5 phút = `8+5+12+0+9=34`, bằng cumulative value tại 00:05.

### 2.2. Chuyển cumulative → delta

Trong điều kiện **không reset**, cùng identity và hai points liền kề:

\[
\Delta_i=C_i-C_{i-1}
\]

Ví dụ từ 00:02 tới 00:03: `25−13=12` requests. Không chỉ lấy `C_i` làm delta; phải có **giá trị trước, start time, end time** để xác định hiệu số và khoảng đại diện.

### 2.3. Chuyển delta → cumulative

Trong cùng một stream/epoch, nếu nhận đầy đủ các khoảng liền mạch, dùng:

\[
C_n=C_0+\sum_{i=1}^{n}\Delta_i
\]

với baseline `C0=0` nếu chủ động bắt đầu epoch mới từ 0. Ở 00:03, `8+5+12=25`.

**Điều kiện then chốt:** phải nhận dữ liệu của **một logical stream tại một stateful owner**, không trộn deltas của hai producers/replicas hoặc áp dụng lại cùng delta sau retry theo kiểu cộng hai lần. Nếu thiếu một khoảng, cumulative đã dựng sẽ đánh giá thấp thực tế.

### 2.4. Gaps: khi missing interval không thể tự khôi phục

Giả sử không nhận được delta `12` của `(00:02,00:03]`. Collector chỉ nhìn `8,5,0,9` và cộng thành **22** thay vì 34. Không có cách toán học để suy ra chính xác 12 chỉ từ bốn deltas còn lại.

Ngược lại, nếu nhận cumulative values `13` tại 00:02 và `25` tại 00:03, dù điểm 00:02.5 có bị mất, hiệu số giữa hai cumulative points vẫn có thể cung cấp lượng tăng tổng cho **cửa sổ dài hơn**, dưới giả định không reset/đổi identity.

Vì vậy delta thường cần quan tâm **delivery completeness và stateful conversion** hơn, trong khi cumulative phù hợp với các hệ thống có retry/gaps lẻ tẻ nếu vẫn còn samples về sau. Không biến nhận xét này thành lời hứa exactly-once hoặc tuyệt đối không mất data.

## 3. Loại metric nào có temporality, loại nào không?

### 3.1. `Sum` monotonic và non-monotonic

OTel `Sum` có cờ `is_monotonic`:

- **Monotonic Sum:** tăng trong một epoch; thường phát sinh từ `Counter` và có thể đổi sang Prometheus counter tích lũy.
- **Non-monotonic Sum:** có thể tăng hoặc giảm; thường phát sinh từ `UpDownCounter`, có semantics cộng được nhưng **không phải Prometheus counter**.

Không áp dụng hàm counter `rate()` vào non-monotonic Sum đã được biểu diễn thành gauge theo kiểu “phải không âm”. Một số toán tử có thể dùng `delta()`/`deriv()` tùy ý nghĩa, nhưng không dùng mặc định để thay thế event rate của Counter.

### 3.2. `Gauge`: giá trị tại thời điểm, không có aggregation temporality

OTel `Gauge` là phép quan sát một giá trị tại thời điểm — ví dụ nhiệt độ, mức heap, queue depth. Nó **không có** `AggregationTemporality` theo kiểu Sum/Histogram.

Không “cộng delta gauges thành cumulative counter” chỉ vì trong một pipeline có processor mang tên temporality. Nếu cần tỷ lệ thay đổi của gauge, thiết kế query/derivative riêng; nếu cần số sự kiện, instrument bằng Counter.

### 3.3. `Histogram` và `ExponentialHistogram`

Cả hai có temporality; `count`, `sum`, bucket counts phản ánh **số observations/giá trị tổng** trong khoảng (delta) hoặc từ epoch (cumulative).

Ví dụ histogram requests:

~~~text
Cumulative buckets at T1: <=0.1s: 4, <=0.5s: 10, +Inf: 12
Cumulative buckets at T2: <=0.1s: 7, <=0.5s: 18, +Inf: 22

Delta for (T1,T2]: <=0.1s: 3, <=0.5s: 8, +Inf: 10
~~~

Các bucket values trong Prometheus **classic histogram** là *cumulative qua ngưỡng `le`* và khi là **cumulative temporality** thì còn tích lũy qua thời gian. Có **hai nghĩa của “cumulative”**:

1. Cumulative **temporality** qua thời gian.
2. Cumulative **bucket bounds** của classic Prometheus histogram.

Đừng trừ nhầm các `le` buckets để lấy phân phối trong khoảng bucket rồi coi đó là chuyển temporality. Chuyển thời gian cần hai snapshots/histogram cùng schema, xử lý count/sum/buckets tương ứng.

### 3.4. Cumulative min/max không suy ra delta min/max

Nếu cumulative max là 20 ở T1 và vẫn 20 ở T2, không biết trong `(T1,T2]` maximum là 1, 10 hay 19 — sample tạo max 20 có thể thuộc khoảng cũ.

Theo OTel data model, chuyển từ **delta min/max → cumulative min/max** có thể tổng hợp, nhưng **cumulative min/max → delta min/max** không thể khôi phục chính xác tổng quát. Processor có thể bỏ các fields đó hoặc dùng biểu diễn phụ theo policy, không hứa “lossless” cho mọi histogram.

### 3.5. Summary, exemplars và các metadata khác

OTel có `Summary` chủ yếu vì tương thích các mô hình metrics cũ; không mặc định mọi processor temporality chuyển Summary y như Histogram. Exemplars liên kết observations với trace/span nhưng phải kiểm tra exporter/receiver có giữ được qua OTLP→Prometheus hay không.

Metric identity còn phụ thuộc `Resource`, `Scope`, metric name/unit/type và point attributes; chỉ xét `name+labels` bên ngoài có thể làm gộp nhầm hai streams có nguồn khác nhau khi translator không giữ các attributes phân biệt nguồn.

## 4. Bảng đường chuyển đổi OpenTelemetry ↔ Prometheus

| Đường dữ liệu | Temporality đầu vào | Dạng đầu ra mong đợi | Rủi ro/điều kiện |
|---|---|---|---|
| OTel SDK → Prometheus exposition exporter → Prometheus scrape | SDK/reader phải cung cấp cumulative tương thích | Cumulative counters/histograms ở `/metrics` | Exporter có thể ép reader cumulative; cần kiểm tra loại SDK/exporter |
| OTel SDK → OTLP → Collector → Prometheus `/api/v1/otlp` | Cumulative | TSDB counter/histogram phù hợp | Receiver bật, tên/labels translation, resets, resource attrs |
| OTel SDK → OTLP delta → Collector `delta_to_cumulative` → Prometheus OTLP | Delta | Cumulative sau processor | State theo stream, mất/gặp lại data, HA routing |
| OTel SDK → OTLP delta → Prometheus OTLP với `otlp-deltatocumulative` | Delta | Cumulative trong Prometheus | Feature experimental, in-memory state, counter reset sau restart |
| OTel SDK → OTLP delta → Prometheus OTLP với `otlp-native-delta-ingestion` | Delta | Raw delta samples trong TSDB | Early-stage, `rate()/increase()` không có ngữ nghĩa counter chuẩn |
| Prometheus scrape → OTel Collector `prometheus` receiver | Prometheus cumulative metrics | OTLP metrics tương ứng | Prometheus→OTel mapping, resource/target labels |
| Prometheus/OTLP cumulative → Collector `cumulativetodelta` → OTLP backend | Cumulative | Delta | Cần lưu last value, first sample/reset/gap policy |
| OTLP backend nhận delta trực tiếp | Delta | Backend-dependent | Backend phải thực sự hiểu delta; query syntax khác có thể cần |
| OTLP delta → Collector `prometheus` exporter (không chuyển đổi) | Delta | Không nên giả định hợp lệ | Prometheus pull exporter có contract cumulative; cần converter/SDK phù hợp |

**Không phải mọi mũi tên đều là một bước “đổi tên trường”.** Nhiều đường cần **state**, dịch type/unit/attributes, chọn bucket representation và thay truy vấn PromQL. Đường nào hỗ trợ/không hỗ trợ phụ thuộc version và distribution cụ thể.


## 5. Delta → cumulative: cộng dồn là một phép biến đổi có trạng thái

### 5.1. Thuật toán tối thiểu

Để biến stream delta thành cumulative tương thích với counter Prometheus, converter cần lưu ít nhất:

~~~text
Key:       stream identity (Resource + Scope + metric + datapoint attrs...)
State:     running_sum, output_start_time, last_end_time, schema/type...
Input:     delta value, start_time, end_time
Output:    cumulative value, common_start_time, end_time
~~~

Trong trường hợp các khoảng không chồng lấp và liên tục:

~~~text
delta(00:00,00:01] = 8  -> cumulative(00:00,00:01] = 8
delta(00:01,00:02] = 5  -> cumulative(00:00,00:02] = 13
delta(00:02,00:03] = 12 -> cumulative(00:00,00:03] = 25
~~~

Đây là giải thích **cơ chế**, không phải code của một processor cụ thể. Implementation có thể chọn start time/đánh dấu reset khác, xử lý kiểu metric khác và có các guard riêng.

### 5.2. Vì sao `max_stale`/`max_streams` quan trọng?

Một service có 10.000 combinations labels hoạt động thì converter có thể giữ 10.000 state entries. Nếu mỗi request tạo `request_id` khác, số stream identities tăng không giới hạn, khiến memory tăng theo cardinality.

Processor `delta_to_cumulative` của OTel Collector contrib có những tuỳ chọn được tài liệu hóa:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
    max_streams: 100000
~~~

- `max_stale`: thời gian state của stream không có point mới được giữ lại trước khi evict.
- `max_streams`: giới hạn số stream state được theo dõi; stream mới vượt giới hạn có thể bị **drop**, không phải “tự gộp labels”.
- Giá trị 100.000 trong ví dụ là **ngưỡng minh họa**, không phải giá trị khuyên dùng. Default thực của processor/version cần xem README.

Nếu state bị evict rồi stream cũ xuất hiện lại, converter phải bắt đầu một epoch/cumulative baseline mới. Một query counter phải hiểu đó là **reset** nếu metric identity vẫn giống nhưng giá trị giảm.

### 5.3. Đừng gửi các deltas của một stream tới nhiều converter ngẫu nhiên

~~~mermaid
flowchart LR
  S["SDK tạo Delta A1,A2,A3,A4"] --> L["Load balancer<br/>round-robin"]
  L --> C1["Collector 1<br/>state A1,A3"]
  L --> C2["Collector 2<br/>state A2,A4"]
  C1 --> B["Prometheus/backend"]
  C2 --> B
~~~

Nếu hai Collectors độc lập mỗi bên cộng một nửa deltas, họ tạo **hai cumulative histories không nhất quán** cho cùng identity. Nếu output có cùng Prometheus labels, có thể gây duplicate timestamps, out-of-order, counter resets giả hoặc giá trị lúc tăng lúc giảm. Nếu output có labels `collector_replica`, query lại thấy hai series **không phải hai replicas của một counter hoàn chỉnh**.

Cần **single-writer affinity**: mọi delta datapoint của cùng logical stream tới cùng state owner theo một partition key ổn định, hoặc chuyển đổi sớm tại source/sidecar, hoặc dùng backend hỗ trợ delta natively. Sticky routing/consistent hashing không tự giải quyết mất state khi owner crash: phải có recovery/durability/định nghĩa RPO tương ứng.

### 5.4. Cộng một lần, không phải cộng mỗi lần retry

Giả sử Delta stream gửi point `+8` của `(T0,T1]`, request timeout sau khi destination đã nhận, sender retry cùng point.

Nếu converter **cộng lại** `+8`, cumulative từ 8 thành 16 trong khi chỉ có 8 events. Để an toàn cần các semantics về idempotency/duplicate detection dựa trên identity và interval hoặc bảo đảm delivery/upstream tương ứng. OTel protocol **không tự hứa exactly-once** trong mọi đường collector/gateway/receiver.

Một trace of logs có thể giúp nhận biết:

~~~text
(T0,T1] +8  accepted
(T0,T1] +8  replayed / duplicate
(T1,T2] +5  accepted
~~~

Đầu ra đúng về logic là `8,13` nếu replay được xử lý đúng. Nhưng **không được giả định mọi processor phiên bản đều deduplicate overlap/retries giống nhau**; kiểm thử chính đường dữ liệu thực.

### 5.5. Reset khi Collector/Prometheus khởi động lại

Khi converter giữ state trong memory và process restart, old running sum có thể mất. Đầu ra cumulative mới sẽ bắt đầu ở baseline mới và có thể hiển thị một **counter reset**. Tài liệu Prometheus `otlp-deltatocumulative` nêu rõ state in-memory mất khi restart và gây reset của cumulative series.

Điều này cần được chấp nhận trong recording rules/alerts bằng cách dùng `rate()` thay vì phép `counter_now−counter_1h_ago` thô. Tuy nhiên `rate()` chỉ xử lý counter resets **đã được biểu diễn hợp lệ**, không thể tự phục hồi những deltas bị mất trước khi converter ghi vào storage.

### 5.6. Phân biệt mất state và mất raw delta

Hai lỗi khác:

- **State lost, raw deltas vẫn đầy đủ từ một thời điểm mới:** converter có thể mở epoch mới; từ thời điểm đó cumulative lại đúng với các sự kiện mới.
- **Raw deltas bị mất hẳn:** converter không có thông tin để biết số events đã thiếu. Kết quả lâu dài có thể bị lệch cho tới reset/đồng bộ lại.

Đừng chỉ kiểm tra PromQL chart còn có đường liên tục. Một counter tích lũy không giảm vẫn có thể bị **undercount** khi thiếu delta và converter không đánh dấu gap.

## 6. Cumulative → delta: lấy hiệu cần biết baseline

### 6.1. Phép biến đổi cơ bản

Cho hai cumulative data points của cùng stream:

~~~text
T1: cumulative=100, start=T0
T2: cumulative=125, start=T0
~~~

Converter có thể tạo:

~~~text
(T1,T2]: delta = 125 - 100 = 25
~~~

Nếu đã có T3 cumulative=145, tiếp theo tạo delta=20. Đây là cách lấy hiệu khi timestamps tăng và start time giống epoch.

Không được dùng **cumulative hiện tại như delta** nếu không rõ producer vừa khởi tạo: ví dụ cumulative=100 có thể là tổng từ nhiều giờ trước khi Collector bắt đầu quan sát; gửi delta=100 tại thời điểm hiện tại sẽ đếm lại lịch sử cũ ở backend.

### 6.2. Bài toán điểm đầu tiên

Khi Collector bắt đầu nhìn một stream tại T1 với cumulative=100, nó không biết trong `(T0,T1]` đã có 100 events hay đây là một phần đã được backend khác ingest.

`cumulative_to_delta` của OTel Collector contrib có `initial_value`:

| Mode | Hành vi ý nghĩa | Rủi ro |
|---|---|---|
| `auto` (mặc định theo README hiện hành) | Giữ/đưa điểm đầu trong những điều kiện start time gợi ý counter mới bắt đầu sau process start, còn lại thường bỏ baseline | Heuristic, không đảm bảo khớp mọi restart/clock |
| `keep` | Coi giá trị đầu tiên là delta | Có thể double count lịch sử nếu gateway nhìn stream đã tồn tại |
| `drop` | Lưu baseline, không phát delta ở điểm đầu | Bỏ lượng tăng giữa start thực và observation đầu |

Một ví dụ minh họa cấu hình:

~~~yaml
processors:
  cumulative_to_delta:
    initial_value: auto
    max_staleness: 1h
    include:
      metric_types:
        - sum
        - histogram
        - exponentialhistogram
~~~

Chỉ dùng khi build Collector thực có processor này. Tên component, options, `include/exclude` và version cần được kiểm tra; không coi config ví dụ là đã chạy trên cluster của người học.

### 6.3. Reset của source thay đổi phép trừ

~~~text
T1: cumulative=100, start=T0
T2: cumulative=125, start=T0
T3: cumulative=7,   start=T3_start (producer restarted)
~~~

Tại T2 delta=25. Tại T3 **không** tính `7−125 = −118` rồi gửi như event delta âm của monotonic Counter. Phải nhận diện epoch mới qua `StartTimeUnixNano` hoặc reset semantics, rồi dùng policy cho first point.

Nếu source lỗi và gửi value giảm nhưng start time không đổi, converter phải có policy phù hợp: đó có thể là counter reset bị mô tả sai hoặc dữ liệu invalid, không tự biến thành “negative requests”.

### 6.4. Khoảng thời gian mất dữ liệu

Nếu T1 cumulative=100, bỏ lỡ T2=110, sau đó T3=145, phép trừ `145−100=45` biểu diễn **tổng tăng trong (T1,T3]**, không phải delta chỉ của `(T2,T3]`.

Để semantics chuẩn, delta output có khoảng `(T1,T3]`, không tự bịa một mẫu “mỗi 1 phút = 22.5” khi không có điểm tại T2. Nếu downstream yêu cầu fixed interval, cần chính sách resampling/aggregation rõ và chấp nhận approximation.

### 6.5. State cardinality và HA giống chiều ngược lại

`cumulative_to_delta` phải nhớ last cumulative value, last end, start time và schema của từng stream. README cảnh báo statefulness: **mỗi metric stream nên tiếp tục đi tới cùng Collector instance**.

Một gateway auto-scale round robin có thể đưa T1 vào Collector A, T2 vào B; cả hai xem point là first observation và drop/keep không nhất quán. Việc tăng số Collector replicas để scale **không tự tăng độ đúng** của stateful conversion.

### 6.6. Không chuyển non-monotonic Sum bằng thuật toán counter đơn giản

OTel `UpDownCounter` có thể cho giá trị cộng dồn 20→15: `delta=-5` mang nghĩa 5 công việc kết thúc nhiều hơn số bắt đầu trong khoảng, **không phải reset**. Nhưng README `cumulative_to_delta` hiện hành **loại non-monotonic sums khỏi conversion**. Đừng ép nó chạy như monotonic Counter hoặc mong processor hỗ trợ âm khi chưa xác minh phiên bản/ý nghĩa.

Nếu backend cần thay đổi của UpDownCounter, chọn công cụ/processor có hỗ trợ đúng hoặc instrument trạng thái và query derivation một cách có chủ đích. Không dùng `rate()` của Prometheus counter để “đo job queue giảm 5”.

## 7. Reset, gap, overlap và thay đổi identity

### 7.1. Bảng phát hiện sai lệch

| Input | Tín hiệu | Điều converter phải xem xét |
|---|---|---|
| Timestamps tăng đều, intervals tiếp nối | Bình thường | Cập nhật state |
| `StartTime` thay đổi sang epoch mới | Producer reset/restart | Không lấy hiệu qua hai epochs |
| `StartTime > Time` | Datapoint invalid | Reject/log theo implementation |
| Hai deltas chồng interval | Duplicate/overlap hoặc hai sources | Không cộng mù, cần policy |
| Hai deltas có khoảng trống giữa end trước và start sau | Missing interval / pause | Không bịa dữ liệu đã thiếu |
| New datapoint có end time cũ hơn | Out-of-order | Buffer/reorder/reject theo backend |
| Cumulative value giảm cùng start time | Reset không hợp lệ hoặc producer bug | Không coi là negative request |
| Labels/Resource/Scope thay đổi | Identity mới | State cũ không còn tương ứng |
| Histogram bucket boundaries thay đổi | Schema mới | Không trừ bucket vectors khác schema tùy tiện |
| Collector state evicted | Baseline mất | Reset hoặc initial policy |
| HA replicas trộn điểm | Multi-writer | Partition/sticky routing, tránh double count |

### 7.2. Vì sao `StartTimeUnixNano` cực kỳ quan trọng?

Ví dụ cùng series attributes nhưng producer restart:

~~~text
producer epoch 1:
  start=10:00, T=10:15, cumulative=540

producer epoch 2:
  start=10:16, T=10:17, cumulative=12
~~~

Hai điểm phản ánh **hai cửa sổ tích lũy khác nhau**. Converter phải dùng start time/reset logic, không cố trừ `12−540`. Nếu translator cuối đường bỏ start time hoặc không đưa reset marker phù hợp, backend vẫn có thể nhận biết giá trị giảm trong Prometheus counter, nhưng nhiều ngữ nghĩa về **lý do reset và khoảng thiếu** đã mất.

### 7.3. Cùng labels nhưng chưa chắc cùng logical writer

Hai Pods vô tình có cùng `service.name` và thiếu `service.instance.id` có thể cùng xuất `http.server.request.count{method="GET"}`. Nếu resource-to-target translation khiến chúng thành **một** Prometheus series, các deltas từ hai Pods có thể bị trộn trước khi converter hiểu identity.

Đúng:

~~~text
Resource A: service.name=checkout, service.instance.id=pod-a
Resource B: service.name=checkout, service.instance.id=pod-b
~~~

Cần giữ attributes/names để backend có hai streams phân biệt, rồi tổng hợp bằng `sum by(service_name)` **sau** khi từng stream được chuyển đúng. Không drop `instance`/`service.instance.id` trước stateful conversion nếu chúng cần thiết cho identity.

### 7.4. Đơn vị và schema cũng là một phần của semantics

Một histogram `duration` unit `ms` không thể trừ/cộng trực tiếp với histogram unit `s` chỉ vì labels giống nhau. Một ExponentialHistogram đổi scale hoặc có schema không tương thích có thể cần thuật toán downscale/merge thích hợp.

Nếu exporter đồng thời xuất cùng tên metric cho Sum và Histogram (hoặc hai units), OTel data model xem đây là **semantic conflict** cần báo lỗi hoặc chuyển đổi đã kiểm chứng, không phải tự chọn một giá trị ngẫu nhiên.

### 7.5. Overlap không phải lúc nào là lỗi network

Hai data sources có thể độc lập thống kê **cùng một population**. Nếu Collector receive hai delta histograms có khoảng thời gian chồng lấp từ cùng logical identity, chưa thể suy phép cộng là đúng: sẽ đếm một phần events nhiều lần.

Ngược lại, nếu **hai shards của population khác nhau** có identity khác nhau, có thể aggregate spatially khi có schema tương thích, rồi giữ provenance để tránh mất khả năng phân biệt streams. Dùng phép **natural merge** đúng point kind và mô hình data thay vì xóa labels và giả định mọi điểm sẽ tự sum.


## 8. Các kiểu Histogram: chuyển temporality nhưng không đánh mất cấu trúc phân phối

### 8.1. Một histogram có nhiều đại lượng liên quan

OTel explicit Histogram có:

- `count`: tổng số observations.
- `sum`: tổng các giá trị quan sát (nếu được ghi).
- `explicit_bounds` và `bucket_counts`: buckets theo ranh giới đã chọn.
- `min`/`max` có thể tùy chọn.
- `exemplars` nếu exporter/SDK hỗ trợ.
- `start_time_unix_nano`, `time_unix_nano` và `aggregation_temporality`.

Chuyển delta ↔ cumulative phải giữ **sự nhất quán của count, sum và bucket counts**, không chỉ chuyển `count` rồi bỏ mặc buckets.

### 8.2. Ví dụ explicit histogram cùng boundaries

Giả sử dữ liệu đều tính giây, boundaries OTel là `[0.1, 0.5]` (ba buckets không chồng lấp):

~~~text
T1 cumulative:
  count=10, sum=2.4
  bucket_counts=[4,5,1]   # <=0.1, (0.1,0.5], >0.5

T2 cumulative:
  count=16, sum=4.4
  bucket_counts=[6,8,2]

Delta (T1,T2]:
  count=6, sum=2.0
  bucket_counts=[2,3,1]
~~~

`[2,3,1]` là vector **delta trong mỗi bucket OTel không chồng lấp**. Khi xuất classic Prometheus `_bucket{le=...}`, translator tạo **bucket values cumulative theo ngưỡng**: ở T2 chúng là `6` (≤0.1), `14` (≤0.5), `16` (+Inf), với temporality cumulative.

Không nhầm `bucket_counts=[6,8,2]` của OTel explicit histogram với `_bucket{le="0.5"}=8` của Prometheus. Giá trị Prometheus thực cho ≤0.5 là **6+8=14**.

### 8.3. Nếu boundaries đổi giữa hai snapshots

T1 dùng `[0.1,0.5]` còn T2 dùng `[0.2,1.0]`: lấy hiệu theo vị trí index là sai vì bucket 0 không còn cùng giới hạn.

Có thể cần rebin/downscale theo thuật toán có độ chính xác được đánh giá, hoặc coi là stream mới/không tương thích. Đừng viết processor tùy tiện trừ hai arrays rồi báo “delta đúng”.

### 8.4. ExponentialHistogram và Prometheus native histogram

OTel `ExponentialHistogram` mã hóa các buckets theo exponential scale và phạm vi positive/negative/zero. Một số exporters có thể dịch nó sang Prometheus **native histogram**, nhưng điều đó phụ thuộc content negotiation, client/exporter, receiver, phiên bản và storage backend.

Chuyển temporality cho ExponentialHistogram có thể yêu cầu điều chỉnh scale cho tương thích khi merge/trừ. **Đổi temporality** và **đổi histogram representation** là hai bước khác nhau về toán học và feature support.

Ví dụ đầu vào của collector có thể là `ExponentialHistogram + DELTA`; để dùng `histogram_quantile()` theo kỳ vọng trên Prometheus native histogram cumulative, hệ thống phải vừa nhận/merge data đúng, vừa có backend query hỗ trợ native histogram tương ứng.

### 8.5. `histogram_quantile()` và bucket rates

Nếu histogram đã được chuyển sang **cumulative temporality và classic Prometheus metrics**, một truy vấn thông dụng:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Đây là query **cho classic histogram cumulative counters**. Nếu đang lưu raw delta bucket values, dùng nguyên `rate(..._bucket[5m])` sẽ sai vì series không phải counters cumulative. Backend delta-native cần cách truy vấn riêng và phải xác định cách xử lý non-overlapping bucket counts.

### 8.6. Sum có thể âm, histograms không luôn giống counter đơn giản

Các measurements duration thường không âm nên `_sum` tích lũy monotonic; nhưng Histogram sum của những giá trị có thể âm (ví dụ nhiệt độ) có thể giảm ngay cả khi `count` tăng. Không áp dụng máy móc `rate(_sum)` như counter trong mọi trường hợp. Tài liệu Prometheus lưu ý quantile/histogram metrics phụ thuộc semantics của sum và buckets.

Khi chuyển Histogram temporality, hãy kiểm tra **unit, boundaries, count, sum, min/max** và query cụ thể trước khi phê duyệt SLO.

## 9. Các khả năng OTLP delta của Prometheus hiện hành

### 9.1. OTLP ingestion cần bật rõ ràng

Prometheus Server có OTLP HTTP receiver (khác Prometheus Remote Write receiver). Theo guide hiện hành:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
~~~

Endpoint nhận OTLP metrics thực:

~~~text
POST http://127.0.0.1:9090/api/v1/otlp/v1/metrics
~~~

**Không nhầm** với:

~~~text
POST /api/v1/write          # Prometheus Remote Write receiver, flag riêng
GET  /metrics              # Prometheus text exporter/scrape
POST /v1/metrics           # OTLP/HTTP endpoint của một Collector, theo config riêng
~~~

Server không nên mở OTLP receiver công khai khi thiếu authentication/TLS/reverse proxy; guide nêu tính năng mặc định **disabled** vì lý do security. Port và hostname là ví dụ lab, không được tự áp lên cluster.

### 9.2. Cumulative OTLP là đường ổn định hơn cho counter PromQL

Khi SDK export cumulative Sum monotonic và Histogram, Prometheus OTLP receiver có thể chuyển vào mô hình TSDB theo các quy tắc type/label/name translation. Sau khi ingest, dùng các hàm counter/histogram thông dụng:

~~~promql
rate(http_server_request_count_total[5m])
~~~

Tên metric cuối là **minh họa**: OTel name/unit translation strategy và `_total` suffix có thể khác, phải xem metric thực trong `/api/v1/label/__name__/values` hoặc Expression browser. Không khẳng định một tên ngẫu nhiên luôn xuất hiện.

### 9.3. Delta → cumulative **ngay trong Prometheus**: feature flag

Theo Prometheus Feature Flags hiện hành:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative
~~~

Khi bật, Prometheus sử dụng delta-to-cumulative processor của OTel Collector contrib với defaults được tài liệu hóa. State được giữ trong memory:

- Prometheus restart → state bị mất → cumulative output có thể reset.
- State stale được dọn theo policy.
- Có chi phí bộ nhớ/lock/cạnh tranh state, nên cần benchmark.
- Không phải mọi data schema/conflicting stream đều có thể chuyển vô điều kiện.

Tính năng được tài liệu Prometheus mô tả là **experimental**; cần xác minh flag có trong `prometheus --help` và release notes của bản đang chạy, không coi đây là mặc định production cho mọi phiên bản.

### 9.4. Native delta ingestion: một lựa chọn **khác**, không chuyển cumulative

Một flag riêng:

~~~bash
./prometheus \
  --config.file=prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-native-delta-ingestion
~~~

Theo tài liệu Feature Flags, khi bật, Prometheus có thể **lưu raw OTLP delta values** mà không cộng dồn. Flag này và `otlp-deltatocumulative` **không thể bật đồng thời**.

Trạng thái tính năng ở thời điểm tài liệu hiện hành là **early-stage/experimental**:

- `StartTimeUnixNano` của điểm delta bị bỏ qua trong đường native ingest được tài liệu hóa.
- Metric metadata type của deltas có thể chưa thể hiện đúng semantics.
- Ingestion/query behavior có thể thay đổi theo release.
- PromQL không tự động phân biệt delta với cumulative trên mọi series.

Đừng quảng bá native delta ingestion là drop-in replacement của toàn bộ dashboards/recording rules Prometheus Counter hiện có.

### 9.5. PromQL khi lưu native raw delta

Với raw delta points, hàm counter như:

~~~promql
rate(http_requests_delta[5m])
~~~

hoặc

~~~promql
increase(http_requests_delta[5m])
~~~

**không cho kết quả event rate/increase đúng như cumulative counters**, vì chúng tính trên độ thay đổi giữa sample values, không phải cộng các increments đã đo.

Tài liệu Prometheus gợi ý thử:

~~~promql
sum_over_time(http_requests_delta[5m])
~~~

để tính tổng **delta values đã quan sát** trong cửa sổ, và chia cho thời lượng cửa sổ tính theo giây khi muốn tốc độ trung bình:

~~~promql
sum_over_time(http_requests_delta[5m]) / 300
~~~

Đây là **xấp xỉ theo các points trong range**, có rủi ro khi interval không khớp range, sample gaps/overlaps, query alignment, multi-writer/dropped deltas. Không coi kết quả bằng phép `increase()` trên counter cumulative đã đầy đủ trong mọi trường hợp.

### 9.6. Feature matrix

| Trạng thái backend | OTLP delta nhận vào | Truy vấn quen thuộc | Đánh đổi |
|---|---|---|---|
| Prometheus OTLP receiver, không bật delta feature | Có thể bị drop/không chấp nhận đúng | Không có series delta để dùng counter query | Cần chuyển upstream hoặc đổi producer temporality |
| `otlp-deltatocumulative` | Cộng dồn thành cumulative | `rate()`, `increase()` với counter converted | In-memory state, reset khi restart |
| `otlp-native-delta-ingestion` | Raw delta values | `sum_over_time`-based logic thử nghiệm | Semantics/metadata chưa hoàn thiện |
| Collector `delta_to_cumulative` trước OTLP receiver | Prometheus nhận cumulative | Counter/histogram PromQL truyền thống | State/HA/cardinality ở Collector |
| Backend khác hỗ trợ delta natively | Tùy backend | API/query backend riêng | Cần xác minh product/version |

**Quan trọng:** Không có một flag vừa chuyển delta sang cumulative vừa giữ raw delta cho cùng luồng ở cùng tính năng. Nếu cần so sánh hai đường, dùng **môi trường thử nghiệm tách biệt** với identity và storage riêng.

## 10. Collector pipelines: ba kiến trúc có thể chọn

### 10.1. Lựa chọn A — Giữ cumulative và gửi OTLP tới Prometheus

~~~mermaid
flowchart LR
  SDK["OTel SDK<br/>cumulative"] --> C["Collector OTLP receiver"]
  C --> E["OTLP/HTTP exporter"]
  E --> P["Prometheus OTLP receiver<br/>cumulative"]
  P --> Q["PromQL rate/increase"]
~~~

Ví dụ Collector YAML tối giản:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

exporters:
  otlphttp/prometheus:
    endpoint: http://127.0.0.1:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/prometheus]
~~~

Lưu ý `otlphttp` dùng base endpoint; exporter **thường tự nối** `/v1/metrics` cho signal metrics khi dùng `endpoint`. Nếu dùng `metrics_endpoint` (field khác), nó là full metrics URL theo implementation. Kiểm tra bản Collector cụ thể bằng `otelcol validate`; tránh vô tình tạo `/v1/metrics/v1/metrics`.

Ở đây hai tiến trình được giả định có thể truy cập `127.0.0.1` của nhau (ví dụ lab cùng network namespace). Trong Kubernetes Pods riêng, `localhost` là chính Pod đó; phải dùng Service DNS và TLS/auth phù hợp.

### 10.2. Lựa chọn B — Producer delta, Collector cộng rồi đẩy OTLP cumulative

~~~mermaid
flowchart LR
  SDK["OTel SDK<br/>delta"] --> R["OTLP receiver"]
  R --> P["delta_to_cumulative<br/>stateful"]
  P --> E["OTLP/HTTP exporter"]
  E --> TSDB["Prometheus OTLP receiver"]
~~~

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  delta_to_cumulative:
    max_stale: 5m
    max_streams: 10000

exporters:
  otlphttp/prometheus:
    endpoint: http://127.0.0.1:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/prometheus]
~~~

**Bắt buộc kiểm tra distribution:** `delta_to_cumulative` là processor **Collector contrib/k8s**, đang được README đánh dấu alpha và không chắc có trong binary `otelcol` core bạn đang dùng. Đặt processor vào file mà binary không hỗ trợ sẽ làm validate/start fail, không tự chuyển dữ liệu.

Stateful converter phải nhìn toàn bộ deltas của **mỗi stream**; dùng sidecar per producer hoặc sticky routing ổn định. Nếu Collector có nhiều replicas sau load balancer round-robin, không copy cấu hình này sang production rồi kỳ vọng kết quả đúng.

### 10.3. Lựa chọn C — Cumulative đi vào backend yêu cầu delta

~~~mermaid
flowchart LR
  S["OTLP cumulative"] --> R["Collector receiver"]
  R --> P["cumulative_to_delta<br/>stateful"]
  P --> E["OTLP exporter"]
  E --> B["Delta-capable backend"]
~~~

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  cumulative_to_delta:
    initial_value: auto
    max_staleness: 1h
    include:
      metric_types:
        - sum
        - histogram
        - exponentialhistogram

exporters:
  otlphttp/delta_backend:
    endpoint: https://metrics.example.invalid/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [cumulative_to_delta]
      exporters: [otlphttp/delta_backend]
~~~

`metrics.example.invalid` là placeholder, không phải backend thật. Backend phải hỗ trợ delta temporality và API tương ứng; **không tự gửi tới một Prometheus Remote Write receiver** rồi mong nó hiểu deltas. Processor ở ví dụ có trạng thái; cần review first-point policy, stream affinity và reset behavior trước khi chọn `initial_value`.

### 10.4. Thành phần phải được **bật trong pipeline**

Trong OTel Collector, chỉ khai báo:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
~~~

**chưa kích hoạt processor**. Phải thêm tên vào `service.pipelines.metrics.processors` theo đúng thứ tự. Các pipelines dùng chung một receiver/processor name có thể có instances riêng theo semantics Collector; không dựa vào “một YAML block nghĩa chia sẻ state giữa pipelines” khi cần single-writer.

### 10.5. Một pipeline không nhất thiết cần hai converters

Chuỗi này thường vô ích:

~~~text
SDK delta → delta_to_cumulative → cumulative_to_delta → backend delta
~~~

Nó làm tăng state, first-point drops, reset cases và overhead mà không mang lại thông tin mới. Nếu backend nhận delta trực tiếp thì giữ delta; nếu Prometheus cần cumulative thì chỉ chuyển **một lần** ở đúng chỗ, không gắn converters theo kiểu “càng nhiều càng an toàn”.

## 11. Prometheus exporter, Prometheus receiver và Remote Write không giống nhau

### 11.1. Prometheus pull exporter của OTel Collector

`exporters.prometheus` mở HTTP `/metrics` để Prometheus Server scrape:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus]
~~~

Prometheus job tương ứng:

~~~yaml
scrape_configs:
  - job_name: otel-collector
    static_configs:
      - targets: ["127.0.0.1:8889"]
~~~

OTel compatibility docs nêu exporter Prometheus làm việc với **cumulative temporality** và SDK exporter/reader có thể ép cumulative. Khi OTLP delta tới Collector từ một producer khác, **không tự giả định** pull exporter sẽ cộng delta đúng. Kiểm tra phiên bản exporter và yêu cầu convert trước nếu cần.

Bên cạnh đó, exporter có state/metric expiration, expose timestamps, name translation và cách mapping resource attributes như `job`/`instance`/`target_info`; phải kiểm tra output thực từ `GET /metrics` trước khi kết luận end-to-end.

### 11.2. Prometheus receiver của OTel Collector

`receivers.prometheus` cho phép Collector **scrape Prometheus exposition endpoints** bằng `scrape_configs` quen thuộc:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: demo-app
          scrape_interval: 15s
          static_configs:
            - targets: ["127.0.0.1:8080"]

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      exporters: [debug]
~~~

Đây là **đọc Prometheus exposition → OTLP metrics**, khác với Prometheus Server nhận OTLP push. Scrape source theo Prometheus counter/histogram semantics thường là cumulative. Cấu hình ở ví dụ chỉ để nhìn datapoints trong lab; debug exporter có thể tiết lộ nhãn/metadata và không nên bật detailed logs trên production.

### 11.3. Prometheus Remote Write exporter của OTel Collector

`exporters.prometheusremotewrite` gửi **Prometheus Remote Write protocol**, không phải OTLP HTTP. README hiện hành của component cảnh báo **non-cumulative monotonic, histogram và summary OTLP metrics bị bỏ** bởi exporter.

Ví dụ nhánh cumulative hợp lệ hơn:

~~~text
OTLP cumulative
    → OTel Collector
    → prometheusremotewrite exporter
    → Remote Write compatible receiver
~~~

Nhánh sai nếu không có conversion/support khác:

~~~text
OTLP delta
    → prometheusremotewrite exporter
    → "mong receiver tự tích lũy như counter"
~~~

Cấu hình component RW exporter hiện hành có schema riêng (ví dụ `http.endpoint`, TLS/queue); không trộn nó với `otlphttp.endpoint`. Cần kiểm tra README theo version để tránh copy options cũ.

### 11.4. Ba HTTP URLs khác nhau

| Đường | Giao thức | Ai gửi → ai nhận |
|---|---|---|
| `GET /metrics` | Prometheus text/OpenMetrics | Prometheus scraper → exporter |
| `POST /api/v1/otlp/v1/metrics` | OTLP/HTTP metrics | OTel SDK/Collector → Prometheus OTLP receiver |
| `POST /api/v1/write` | Prometheus Remote Write | Remote write sender → receiver được bật |
| `POST /v1/metrics` | OTLP/HTTP metrics | SDK/Collector → Collector OTLP HTTP receiver (nếu cấu hình route mặc định) |

**Không được nhầm** việc bật `--web.enable-otlp-receiver` với `--web.enable-remote-write-receiver`. Hai routes và protocols khác nhau; HTTP 404/415 có thể chỉ là gửi nhầm protocol/URL chứ không phải lỗi temporality.


## 12. High availability và routing cho chuyển đổi stateful

### 12.1. Stateful không giống batch/filter

Một `batch` processor có thể gom points theo thời gian để giảm request overhead. Nhưng `delta_to_cumulative` phải giữ running total và `cumulative_to_delta` phải giữ previous cumulative value, cùng start/end/identity per stream. Một Collector Gateway scale lên ba replicas **không tự tạo ba bản state nhất quán**.

~~~mermaid
flowchart LR
  S["SDK: các deltas của stream X"] --> LB["Round-robin LB"]
  LB --> C1["Collector 1<br/>nhận X1,X3"]
  LB --> C2["Collector 2<br/>nhận X2,X4"]
  C1 --> B["Backend"]
  C2 --> B
~~~

Hai collectors chỉ nhìn một phần intervals nên có thể dựng **hai cumulative streams sai**, hoặc ghi cùng label set/timestamp gây duplicate/out-of-order/counter resets giả. Dữ liệu có thể trông liên tục nhưng bị undercount.

### 12.2. Phương án gắn converter với producer

~~~mermaid
flowchart LR
  A["App A<br/>delta"] --> CA["Sidecar A<br/>delta_to_cumulative"]
  B["App B<br/>delta"] --> CB["Sidecar B<br/>delta_to_cumulative"]
  CA --> G["Gateway chỉ forward cumulative"]
  CB --> G
  G --> P["Prometheus OTLP"]
~~~

Ưu điểm: xác định một state owner gần producer và gắn lifecycle. Nhược điểm: sidecar restart vẫn mất memory state; mỗi Pod phải dành tài nguyên. Cần đảm bảo producer instance identity không bị trùng với Pod khác.

### 12.3. Gateway với stable partitioning

~~~mermaid
flowchart LR
  A["SDK A"] --> R["Router theo stable stream key"]
  B["SDK B"] --> R
  R --> C1["Collector 1: stream subset 1"]
  R --> C2["Collector 2: stream subset 2"]
  C1 --> P["Backend"]
  C2 --> P
~~~

Routing key cần xét `Resource` (như `service.instance.id`), Scope, name/attributes và writer identity; không chỉ metric name. Nếu reshard/autoscale làm đổi owner, state đang ở worker cũ có thể mất đối với worker mới, gây drop/epoch mới. Sticky routing là điều kiện giảm rủi ro, **không phải durability hoặc exactly-once**.

### 12.4. Bảng failure modes

| Sự cố | Hậu quả có thể xảy ra | Kiểm soát cần thiết |
|---|---|---|
| Converter restart | Running/last state mất | Đánh dấu reset, chọn first-point policy |
| Same delta retry | Double-add | Idempotency/dedup interval theo implementation |
| Mất một delta interval | Cumulative undercount | Buffer/RPO/gap monitoring |
| Gateway đổi routing | New owner không có baseline | Sticky partitioning/resharding plan |
| Hai SDKs cùng identity | Trộn hai streams | Giữ resource/instance labels |
| State bị evict | Điểm mới trở thành initial | Capacity/TTL và alert |
| Points tới out of order | Negative/invalid diff hoặc reject | Ordering và backend ingest policy |
| Receiver chậm | Queue tăng, points quá muộn | Backpressure monitoring |
| Hist boundaries đổi | Không trừ được vector buckets như cũ | Schema validation/rebin policy |

### 12.5. Capacity, cost và giới hạn

Một processor có 50.000 distinct streams có thể giữ 50.000 state entries + metadata/index/locks. Nếu mỗi request mang `request_id` làm stream attribute, memory/churn tăng theo requests; tăng `max_streams` không sửa label contract sai.

Prometheus `otlp-deltatocumulative` dùng in-memory state và có chi phí synchronization theo docs. Cần đo RSS, queue, retry, drop/evict, ingest error, CPU và samples/s sau bật flag. Không có lựa chọn miễn phí: SDK cumulative trả giá state ở nguồn, Collector chuyển đổi trả giá state ở giữa, backend delta-native trả giá query semantics.

## 13. Stream identity, units và naming khi chuyển sang Prometheus

### 13.1. OTLP identity nhiều tầng

~~~text
Resource:
  service.name = checkout
  service.namespace = commerce
  service.instance.id = checkout-7f4
InstrumentationScope:
  name = example.http.instrumentation
Metric:
  name = http.server.request.count
  unit = {request}
  type = Sum; monotonic = true; temporality = cumulative
Datapoint attributes:
  http.request.method = GET
  http.response.status_code = 200
~~~

Các dòng là ví dụ mô tả, không phải protobuf đầy đủ. Khi chuyển sang Prometheus, translator có thể map resource attributes thành `job`/`instance` hoặc `target_info`, normalize metric names và suffix units. Nếu bỏ mất `service.instance.id` của hai Pods rồi hai streams trùng labels, backend có thể tạo collision hay mixed-writer counter.

### 13.2. Không chỉ đổi tên metric

OTel name `http.server.request.duration` có dấu chấm. Translator theo version có thể đổi thành underscores, thêm `_seconds` hoặc `_total` tùy type/unit và `translation_strategy`. Các strategies như `UnderscoreEscapingWithSuffixes`, `NoUTF8EscapingWithSuffixes` hoặc `NoTranslation` có tradeoffs khác nhau; mode không thêm suffix có nguy cơ name collision giữa metrics khác type/unit.

Cần xem metric đã thực sự ingest trước khi chốt tên dùng trong Grafana/rules. Đừng đổi `http.server.request.duration` thành `http_server_request_duration_seconds` bằng cách đoán mà không kiểm tra exporter và version.

### 13.3. Unit conversion phải nhất quán

~~~text
T1 cumulative duration sum = 1200 ms
T2 cumulative duration sum = 1700 ms
Difference                =  500 ms = 0.5 s
~~~

Nếu đầu ra đặt suffix `_seconds`, phải đổi giá trị/Histogram boundaries cùng unit. Đổi tên mà không chia 1000 làm latency SLO sai ba bậc độ lớn. Temporality conversion **không mặc định** thực hiện unit conversion.

### 13.4. Resource attributes và cardinality

Prometheus có thể promote một số OTLP resource attrs; phần còn lại thường liên quan `target_info` theo guide và translation strategy. Nên giữ labels hữu hạn phục vụ grouping (service, namespace, region), đồng thời bảo toàn instance identity cần cho single-writer.

Không promote `request_id`, `session_id`, unbounded task IDs hoặc raw path lên mọi time series để debug: state converter và TSDB cardinality có thể tăng quá giới hạn. Logs/traces phù hợp hơn để tìm từng transaction.

### 13.5. Migration là thay đổi metric contract

Các thay đổi sau đều có thể khiến cùng PromQL cho kết quả khác:

- Name translation hoặc `_total`/unit suffix.
- Temporality cumulative ↔ delta.
- Histogram boundaries/schema hoặc native vs classic.
- Export interval và timestamp alignment.
- Resource attributes/target labels/instance identity.
- Hành vi first-point/reset và data loss policy.

Một dashboard có đường dữ liệu không chứng minh hai pipelines đo tương đương. Cần so sample sums, errors/rates, stream counts và alerts trước/sau migration.


## 14. PromQL phải phản ánh temporality **đã lưu trong TSDB**

### 14.1. Với monotonic counter cumulative hợp lệ

Ví dụ sau OTLP cumulative ingestion hoặc delta→cumulative:

~~~promql
rate(http_requests_total[5m])
~~~

Trả requests/giây ước lượng; `rate()` xử lý counter resets theo samples trong cửa sổ. Nếu muốn tổng theo service, **rate trước khi sum**:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Muốn số events trong 30 phút:

~~~promql
sum by (service) (
  increase(http_requests_total[30m])
)
~~~

Các tên là ví dụ; labels/tên thật có thể thay đổi sau OTel translation. `increase()` có phép ngoại suy tùy samples/step, nên không luôn bằng phép trừ thô hai điểm đầu/cuối.

### 14.2. Với raw delta được Prometheus native ingestion thử nghiệm

Nếu `http_requests_delta` lưu increments theo mỗi 30 giây:

~~~promql
sum_over_time(http_requests_delta[5m])
~~~

tính tổng **delta values đã được chọn vào cửa sổ**. Một phép tính tốc độ trung bình xấp xỉ:

~~~promql
sum_over_time(http_requests_delta[5m]) / 300
~~~

Theo từng service:

~~~promql
sum by (service) (
  sum_over_time(http_requests_delta[5m])
) / 300
~~~

Các phép này chỉ đáng tin nếu point intervals đủ, không overlap/duplicate, data không bị drop và khoảng query/step phù hợp export interval. Trong feature native delta hiện hành, `StartTimeUnixNano` có thể không được TSDB dùng để query nên PromQL không tự sửa sai coverage của delta windows.

### 14.3. Đừng chạy rate trên raw deltas

Giả sử raw deltas mỗi phút:

~~~text
8, 5, 12, 0, 9
~~~

`rate()` giả định counter cumulative sẽ nhìn thấy **giảm 8→5**, tăng `5→12` rồi giảm `12→0`, và áp dụng logic counter reset; đó không phải ý nghĩa request throughput. Tổng thật qua 5 intervals là `8+5+12+0+9=34` events, tốc độ trung bình qua 300 giây xấp xỉ `0.1133/s`.

Với cumulative points tương ứng `8,13,25,25,34`, `rate()`/`increase()` mới có ý nghĩa counter chuẩn. Không đặt hậu tố `_total` lên raw delta rồi dùng lại alerts cũ.

### 14.4. Classic Histogram cumulative

Khi histogram được chuyển thành classic cumulative counter buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Với native histogram cumulative có thể dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Hai queries áp dụng cho **hai representations khác nhau**. Raw delta bucket points không tương thích trực tiếp với `rate(bucket_counter[5m])`. Các histograms có sum âm/NaN hoặc native type mix cũng cần xem hành vi của backend/query version.

### 14.5. SLI và alerts trước/sau chuyển đổi

Một error ratio từ cumulative counters:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu exporter/translator đặt label `http_response_status_code` thay vì `code`, query có thể rỗng dù metrics có data. Nếu denominator no-data hoặc bằng 0, cần policy riêng; không dùng `or vector(0)` để che mất raw data.

**Metric contract phải bao gồm temporality + name + unit + labels + query form**, không chỉ tên metric.

## 15. Quan sát đường chuyển đổi để phát hiện mất dữ liệu

### 15.1. Bốn lớp telemetry cần kiểm tra

| Lớp | Cần đo gì | Khi lỗi |
|---|---|---|
| SDK/producer | Exported datapoints, temporalities, start/end times, resource identity | Không có input hoặc reset sai |
| Receiver/Collector | Received/accepted/rejected points, processors drops, queue/retries | Mất sample trước conversion |
| Conversion state | Number of tracked streams, evictions, first-point drops, resets, memory | Under/overcount, counter reset |
| Exporter/backend | Sent/failed/retried points, TSDB ingestion errors, query freshness | Data không đến hoặc bị out-of-order |

OTel Collector có internal telemetry; tên metrics có thể khác nhau giữa bản build/distribution. Trong lab, xem `/metrics` của Collector (nếu bật) và tra cứu đúng schema, thay vì đoán `otelcol_...` tên nào luôn tồn tại.

### 15.2. Kiểm tra bằng data points trước và sau

Ở lab, có thể bật một **debug exporter** để nhìn metrics ở pipeline trước và sau conversion. Dùng hai **pipeline branches tách biệt** và log đã redact, không đưa trace IDs/user information thật vào output chi tiết.

Ví dụ mục tiêu debug:

~~~text
Input:
  metric=jobs_completed
  type=Sum monotonic
  temporality=DELTA
  start=00:01 end=00:02 value=5

Output:
  metric=jobs_completed
  type=Sum monotonic
  temporality=CUMULATIVE
  start=00:00 end=00:02 value=13
~~~

Phải đối chiếu identity, timestamps và bucket structure chứ không chỉ value. Một output `13` ở sai `start_time` có thể bị backend hiểu thành epoch khác.

### 15.3. Cảnh báo khi target/metrics biến mất

Một exporter bị drop hoàn toàn có thể khiến **không có metric** ở Prometheus; `up==0` chỉ dùng được nếu endpoint được Prometheus scrape trực tiếp. Với OTLP push, cần thêm **producer/collector heartbeat hoặc canary** và external health checks.

Ví dụ:

~~~promql
time() - timestamp(otel_conversion_canary_total)
~~~

cho tuổi sample hiện được instant selector chọn, nhưng khi series absent, biểu thức cũng có thể rỗng. Dùng inventory/synthetic monitoring và `absent_over_time` thích hợp cho known instances, không chỉ một age query.

`otel_conversion_canary_total` là metric giả định của lab; **không có nghĩa** Collector cung cấp metric này mặc định.

### 15.4. Nhìn thấy reset tại backend không đủ chẩn đoán

~~~promql
resets(http_requests_total[1h])
~~~

trả số lần counter reset được ước tính theo samples. Reset có thể do app restart, state converter restart/evict, identity collision hoặc bug. Đối chiếu với `process_start_time_seconds` / Collector restarts / Kubernetes Pod lifecycle / StartTimeUnixNano của raw OTLP points.

Không dùng `resets()` để chứng minh chắc chắn đâu là nguồn reset khi đã mất OTLP metadata trong quá trình translation.

### 15.5. Series tồn tại nhưng tổng events vẫn thiếu

Một converter có thể tạo cumulative stream **monotonic liên tục** sau khi bỏ mất delta interval; không phát hiện được chỉ bằng `rate()` hoặc `resets()`.

Để kiểm thử completeness:

- Tạo workload có **event count biết trước** trong lab.
- Đọc raw delta/cumulative ở producer hoặc test receiver.
- Kiểm tra cumulative total cuối kỳ bằng tổng events mong đợi.
- Làm thử network gap, batch retry, Collector restart, scale-out.
- So dữ liệu nhận được và bộ interval/timestamps ở từng tầng.
- Lưu RPO/duplicate policy; khi không thể chứng minh exactly-once, ghi đúng giới hạn.

### 15.6. High-cardinality còn làm collector state tốn chi phí

Đếm số metrics streams và labels trước/sau bật chuyển đổi; nếu SDK xuất raw request path, session ID hoặc trace ID làm metric attr, state cache có thể tăng theo traffic. Hãy kiểm tra name/attribute mapping trước khi tăng `max_streams`. Raw telemetry chi tiết theo từng request phù hợp với logs/traces hơn metrics.

## 16. Runbook xử lý lỗi cumulative/delta theo biểu hiện

### 16.1. Sơ đồ định tuyến sự cố

~~~mermaid
flowchart TD
  A["Metric query sai/không có"] --> B{"Có OTLP datapoints<br/>tại receiver?"}
  B -- "Không" --> C["SDK/export interval, auth, endpoint, network"]
  B -- "Có" --> D{"Point kind/temporality<br/>đúng backend?"}
  D -- "Không" --> E["Kiểm tra processor, feature flag, exporter drop"]
  D -- "Có" --> F{"State/identity/interval<br/>liên tục?"}
  F -- "Không" --> G["Reset/gap/overlap/round-robin/eviction"]
  F -- "Có" --> H["Backend name/unit translation,<br/>TSDB ingest, PromQL"]
~~~

Chỉ sửa đúng tầng. Không thay `rate()` thành `sum_over_time()` ngay lập tức nếu input đã được chuyển thành cumulative; không bật một converter thứ hai khi exporter đang ép cumulative.

### 16.2. Bước 1 — Chụp metric contract

Ghi:

~~~text
Environment / timestamp UTC:
Producer SDK language/version/exporter:
OTLP metric name/unit:
OTLP point kind (Sum/Histogram/ExponentialHistogram/Gauge):
Monotonic flag (nếu Sum):
AggregationTemporality:
StartTimeUnixNano / TimeUnixNano:
Resource + Scope + datapoint attributes:
Collector version/distribution and pipeline:
Conversion processor + config:
Prometheus version / enabled OTLP flags:
Backend metric name/labels/type:
PromQL query:
Baseline và triệu chứng:
~~~

Để so semantics, phải có **đầu vào đủ chi tiết**, không chỉ ảnh chụp chart Grafana.

### 16.3. Bước 2 — Xác nhận receiver/protocol

Nếu dùng Prometheus OTLP receiver:

~~~bash
./prometheus --version
./prometheus --help | grep -E 'otlp|enable-feature'
~~~

Kiểm tra `--web.enable-otlp-receiver` và URI `/api/v1/otlp/v1/metrics`. Nếu dùng Collector OTLP HTTP receiver, xem listener thường là `:4318` và route `/v1/metrics`; nếu OTLP/gRPC thì cổng/protocol khác, không gửi HTTP JSON vào gRPC port.

Một HTTP 404/415/unsupported media type có thể do URL/protocol sai, **chưa liên quan** tới conversion.

### 16.4. Bước 3 — Xác nhận processor thực sự nằm trong pipeline

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/prometheus]
~~~

Nhìn tên processor đã khai báo dưới `processors:` **chưa đủ**. Đúng build phải có component đó và pipeline phải tham chiếu nó.

Trên lab có Collector binary tương ứng:

~~~bash
otelcol-contrib validate --config=collector.yaml
~~~

Tên binary `otelcol-contrib` là ví dụ phổ biến, tùy môi trường. Lệnh validate chỉ kiểm tra config theo supported components/schema; **không chứng minh toán học output conversion chính xác**.

### 16.5. Bước 4 — Phân biệt first point/epoch reset

Nếu sau mỗi Collector restart một datapoint đầu bị mất, xem `cumulative_to_delta.initial_value=auto/drop/keep` và start times. Nếu sau mỗi Prometheus restart một counter chuyển từ delta→cumulative bị reset, xem flag `otlp-deltatocumulative` và docs về in-memory state.

Đừng khắc phục bằng `keep` một cách mù quáng; nó có thể phát lại toàn bộ cumulative baseline như delta và **double count** history.

### 16.6. Bước 5 — Kiểm tra HA routing

- Có nhiều Collector replicas sau round-robin không?
- Một producer/stream có được gửi xen kẽ A/B không?
- `service.instance.id` có được giữ nhất quán không?
- Có autoscaling/resharding trùng mốc lỗi không?
- Collector states/queues có bị evict/restart không?
- Deltas có tới out-of-order hoặc duplicate do retry không?

Nếu stream ownership không ổn định, tối ưu batching hoặc tăng `max_streams` không sửa sai semantics. Cần ổn định routing hoặc đổi vị trí conversion.

### 16.7. Bước 6 — Xác minh query type và intervals

- Cumulative Counter → `rate()/increase()` phù hợp.
- Native raw delta → `sum_over_time()` và phép chia thời gian theo guidance thử nghiệm.
- Histogram → chọn classic/native và bucket schema đúng.
- Gauge/non-monotonic Sum → không dùng counter rate máy móc.
- Dữ liệu thiếu/đảo thứ tự → không fill zero tùy tiện.
- Resource labels/metric name/unit translation → sửa PromQL theo schema thật.

### 16.8. Bước 7 — Kiểm chứng sau sửa

Một thay đổi được coi là có hiệu quả khi:

1. Input OTLP points đúng kind/temporality/interval/identity.
2. Converter output đúng giá trị tính tay và thời gian epoch.
3. Những deltas đã bị thiếu không còn bị âm thầm bỏ qua trong test có event count biết trước.
4. Backend nhận series đúng metric names/labels/units và không báo ingest errors.
5. PromQL/SLI/alerts hợp ngữ nghĩa ở cả reset/gap/HA scenarios.
6. Receiver/exporter drop/retry/backpressure trong giới hạn.
7. State cardinality/memory đáp ứng capacity.
8. Có rollback và metric contract được cập nhật, không còn query cũ áp vào delta.


## 17. Lab: chứng minh conversion bằng điểm đo có giá trị biết trước

### 17.1. Nguyên tắc an toàn

Lab chỉ dành cho **môi trường thử nghiệm cô lập**, sử dụng metrics giả lập không có thông tin cá nhân. Không mở OTLP receiver production ra mạng public để gửi thử, không xóa WAL/TSDB và không phát metrics unbounded-cardinality để tạo tải thật.

Có thể thực hiện lab theo một trong hai cách:

1. **Tính tay/read-only:** mô phỏng bảng datapoints dưới đây và so đầu ra của pipeline đã có.
2. **Collector test:** dùng Collector contrib hoặc build có processors phù hợp trong môi trường disposable, exporter `debug` hoặc receiver kiểm thử, rồi query Prometheus lab.

Các lệnh minh họa **chưa được chạy** trên một hệ thống của người học trong quá trình biên soạn. Không khẳng định JSON/OTLP được sinh tự động nếu chưa có producer test riêng.

### 17.2. Bộ datapoints số 1 — Monotonic Sum

Giả sử một OTLP metric `checkout.completed` kiểu Sum monotonic, một stream Resource/Scope/attrs không đổi:

| Interval (UTC) | Delta input | Cumulative output đúng |
|---|---:|---:|
| `(00:00,00:01]` | 8 | 8 |
| `(00:01,00:02]` | 5 | 13 |
| `(00:02,00:03]` | 12 | 25 |
| `(00:03,00:04]` | 0 | 25 |
| `(00:04,00:05]` | 9 | 34 |

**Chứng minh:** `8+5+12+0+9=34`. Kiểm tra output `AggregationTemporality=CUMULATIVE`, `StartTime=00:00` cho cùng epoch, `Time=00:01..00:05` tăng dần, không duplicate interval.

Nếu converter output là `8,5,12,0,9` nhưng gắn label/tên counter cumulative, pipeline **chưa hoàn thành chuyển đổi**.

### 17.3. Bộ datapoints số 2 — Cumulative thành delta

Input:

~~~text
Cumulative:
(00:00,00:01] => 8
(00:00,00:02] => 13
(00:00,00:03] => 25
(00:00,00:04] => 25
(00:00,00:05] => 34
~~~

Sau khi baseline đầu đã được xác lập, các deltas tiếp theo là:

~~~text
(00:01,00:02] => 5
(00:02,00:03] => 12
(00:03,00:04] => 0
(00:04,00:05] => 9
~~~

**Điểm đầu** có thể được gửi là delta=8 hoặc bị bỏ tùy `initial_value=keep/drop/auto` và cách xác định epoch mới. Phải ghi rõ policy của bài thử, không coi missing first point luôn là regression.

### 17.4. Bộ datapoints số 3 — Producer reset

~~~text
T1: start=T0, cumulative=40
T2: start=T0, cumulative=55
T3: start=T3_start, cumulative=6   # process restarted
T4: start=T3_start, cumulative=10
~~~

Từ T1→T2 delta=15. T3 không được tạo `delta=-49`. Đây là epoch mới; first-point policy quyết định việc xử lý 6. Sau T3, T4 delta=4.

Một converter có thể tạo cumulative output sau reset với baseline mới nhưng phải bảo toàn semantics counter reset. Điều quan trọng là **không lấy hiệu xuyên hai start times**.

### 17.5. Bộ datapoints số 4 — Missing delta

~~~text
Expected:
  (T0,T1] +8
  (T1,T2] +5
  (T2,T3] +12
  (T3,T4] +0

Actually delivered:
  (T0,T1] +8
  (T1,T2] +5
  (T3,T4] +0
~~~

Nếu converter cộng thẳng các points còn lại, value ở T4 có thể là 13, trong khi đúng phải 25. Nếu backend không có cơ chế đánh dấu gap, biểu đồ cumulative có thể tiếp tục thẳng mà **im lặng bỏ 12 events**.

Mục tiêu lab là **phát hiện thiếu interval bằng timestamp/expected event count**, không “sửa” bằng thêm một point `+12` mà ta không thể biết từ dữ liệu thật đã mất.

### 17.6. Bộ datapoints số 5 — Duplicate delivery

~~~text
(T0,T1] +8
(T0,T1] +8   # retry of same interval
(T1,T2] +5
~~~

Tổng đúng là `13` nếu second `+8` là duplicate retry, **không phải 21**. Cần xem collector/backend có phát hiện duplicate interval/identity đúng không. OTLP transport không đảm bảo mọi topology có exactly-once; bài thử nên ghi rõ policy khi duplicates được chấp nhận/rejected.

### 17.7. Bộ datapoints số 6 — Histogram

Với OTel explicit Histogram boundaries `[0.1,0.5]`:

~~~text
T1 cumulative:
  count=10; sum=2.4
  bucket_counts=[4,5,1]

T2 cumulative:
  count=16; sum=4.4
  bucket_counts=[6,8,2]

Expected delta (T1,T2]:
  count=6; sum=2.0
  bucket_counts=[2,3,1]
~~~

Nếu output `bucket_counts=[2,3,1]` nhưng count=7, data đã inconsistent; nếu translator xuất classic buckets cuối T2 là `[6,14,16]` thì đây là đúng **cumulative qua `le`** chứ không phải OTel bucket vector.

Nếu đổi bounds giữa T1/T2, bài thử phải báo **không tương thích trực tiếp** và yêu cầu policy rebin/schema, không trừ mảng mù.

### 17.8. Kiểm tra runtime/config lab

Với Collector build có các processor:

~~~bash
otelcol-contrib validate --config=collector.yaml
~~~

Với Prometheus OTLP receiver lab:

~~~bash
./prometheus --version
./prometheus --help | grep -E 'otlp-deltatocumulative|otlp-native-delta-ingestion'
~~~

Xác nhận **chỉ một** trong hai delta flags được chọn khi cần (hoặc không bật flag nếu input cumulative), receiver `--web.enable-otlp-receiver` đã bật, collector endpoint/TLS/network phù hợp.

Để query dữ liệu sau ingest:

~~~bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(checkout_completed_total[5m])'
~~~

Tên `checkout_completed_total` và `service` labels là ví dụ; metric translation thực có thể khác. Không dùng curl query thay cho test OTLP ingestion; endpoint trên **đọc PromQL**, không phải gửi datapoints.

### 17.9. Kiểm chứng PromQL, không chỉ output point

| Backend đang lưu | Phép kiểm tra | Kỳ vọng |
|---|---|---|
| Cumulative Counter hợp lệ | `increase(metric_total[5m])` | Gần số events trong cửa sổ, theo extrapolation |
| Native raw delta | `sum_over_time(metric_delta[5m])` | Tổng increments được quan sát, đủ interval |
| Cumulative Histogram | `rate(..._bucket[5m])` | Bucket rate hợp lệ khi classic |
| Native Histogram cumulative | `histogram_count(rate(metric[5m]))` | Count rate nếu backend hỗ trợ |
| Gauge | Đọc giá trị/`delta()` theo mục đích | Không suy count events |
| Nguồn absent | Freshness/absence check | Không biến thành zero mặc định |

Kiểm tra đầu vào/đầu ra cùng UTC, lưu thời điểm restart và thay đổi pipeline. Để so counts thật, có thể cần dùng các test windows khớp collect interval thay vì tùy ý 5m step trên dữ liệu chỉ được export vài lần.

### 17.10. Biên bản lab

~~~text
Producer/SDK/version:
Collector distribution/version:
Input point kind/temporality:
Output point kind/temporality:
Input start/end timestamps:
Output start/end timestamps:
Input point values:
Expected output by hand:
Observed output:
Metric name/unit/labels after translation:
Collector state/processor options:
Prometheus OTLP feature flags:
PromQL used:
Loss/duplicate/reset/gap results:
Evidence of RPO/stream affinity:
Conclusion: PASS/FAIL/UNKNOWN
~~~

Một bài lab đạt khi **các phép tính + metadata + truy vấn đều nhất quán**, không chỉ khi process trả HTTP 200.

## 18. Bài tập có đáp án

### Bài A — Xác định temporality từ khoảng

Ba points có `StartTime=T0` và `Time=T1,T2,T3`, values `8,13,25`. Đây là gì?

**Đáp án:** **Cumulative**, vì các points giữ cùng start timestamp trong một epoch và biểu diễn `(T0,Tn]`.

### Bài B — Delta làm start time thế nào?

Ba points có intervals `(T0,T1]`, `(T1,T2]`, `(T2,T3]`. Temporality?

**Đáp án:** **Delta**. Start timestamp tiến theo end timestamp của interval trước.

### Bài C — Tính delta từ cumulative

Cumulative tại T1 là 120, tại T2 là 149, cùng start time. Delta `(T1,T2]` là bao nhiêu?

**Đáp án:** `149−120=29`, nếu không reset và cùng logical stream.

### Bài D — Cộng các deltas

Các deltas của một stream là 3, 0, 7, 5. Từ baseline 0, cumulative cuối?

**Đáp án:** `3+0+7+5=15`.

### Bài E — Thiếu interval

Mong đợi deltas 4, 9, 6 nhưng bị mất delta 9. Có thể tự đoán nó từ 4 và 6 không?

**Đáp án:** Không. Converter có thể chỉ cộng thành 10 thay vì 19; cần detection hoặc nguồn khác có dữ liệu.

### Bài F — Cumulative có thể che một sample bị mất?

Counter cumulative T1=100, bỏ mất T2=110, có T3=140 cùng start time. Hiệu tổng T1→T3?

**Đáp án:** `40`. Có thể biết tăng tổng từ T1 đến T3 nếu chưa reset, nhưng **không biết chính xác distribution theo thời điểm T2**.

### Bài G — Producer restart

T1 cumulative=200 start=T0; T2 cumulative=8 start=T2_new. Có gửi delta=-192 không?

**Đáp án:** Không. Hai epochs khác nhau; first-point/reset policy quyết định việc xử lý 8.

### Bài H — Gauge có temporality không?

OTel Gauge nhiệt độ 28°C có được gắn `AggregationTemporality=DELTA` như Counter không?

**Đáp án:** Không theo OTel Metrics data model. Gauge là observation tại thời điểm và không có aggregation temporality field như Sum/Histogram.

### Bài I — Monotonic vs UpDownCounter

UpDownCounter số jobs đang chạy giảm 20→13. Có thể dùng `rate()` trên một Prometheus Counter để diễn giải “−7 jobs trong interval” không?

**Đáp án:** Không. UpDownCounter non-monotonic, khác counter event rate. Cần xem mapping/derivative hoặc instrument events started/completed riêng.

### Bài J — Cumulative histogram bucket counts

OTel histogram boundaries [0.1,0.5], bucket_counts=[4,5,1]. Khi dịch thành classic Prometheus `le` buckets, values?

**Đáp án:** ≤0.1=4; ≤0.5=`4+5=9`; +Inf=`4+5+1=10`.

### Bài K — Delta histogram

T1 cumulative bucket_counts=[4,5,1], T2=[7,8,2] (cùng boundaries). Delta bucket_counts?

**Đáp án:** `[3,3,1]`, count tăng 7. Không được lấy hiệu nếu boundaries đổi không tương thích.

### Bài L — Min/max không khôi phục

Cumulative max T1=20 và T2=20. Có biết max chỉ riêng `(T1,T2]` là 20?

**Đáp án:** Không. Event tạo max 20 có thể nằm trong khoảng cũ; cumulative max→delta max không khôi phục chính xác tổng quát.

### Bài M — Delta→cumulative processor lưu gì?

Converter cần giữ gì giữa hai points?

**Đáp án:** Running sum, identity, start/end/last time và thông tin schema liên quan. Chỉ nhìn delta hiện tại không đủ tạo đúng cumulative history.

### Bài N — Cumulative→delta first point

Collector Gateway bắt đầu ở giữa đời counter và nhận cumulative=5.000. Chọn `initial_value=keep` có rủi ro gì?

**Đáp án:** Có thể gửi 5.000 như delta mới, **double count lịch sử** trước khi Collector bắt đầu. `drop/auto` có tradeoffs riêng cần đánh giá.

### Bài O — Stateful processor sau round-robin

Các deltas cùng stream đi lần lượt tới hai Collector replicas khác nhau. Kết quả cộng dồn có được bảo đảm đúng không?

**Đáp án:** Không. Cần stream affinity/single-writer owner, hoặc đặt converter tại producer/sidecar hay backend hỗ trợ raw delta.

### Bài P — Collector restart

Prometheus dùng `otlp-deltatocumulative`, process restart và state memory mất. Chart counter có thể thấy gì?

**Đáp án:** Một **counter reset** trong cumulative series. Phải kiểm tra process restart/feature flags, không kết luận app reset.

### Bài Q — Prometheus OTLP endpoint

`/api/v1/otlp/v1/metrics` thuộc giao thức nào? Có giống `/api/v1/write` không?

**Đáp án:** Nó là **OTLP HTTP metrics receiver** của Prometheus, bật bằng `--web.enable-otlp-receiver`. `/api/v1/write` là **Prometheus Remote Write** protocol và flag khác.

### Bài R — Hai flags OTLP delta

Có thể bật cả `otlp-deltatocumulative` và `otlp-native-delta-ingestion` đồng thời?

**Đáp án:** Không, theo docs Prometheus hiện hành hai feature flags này loại trừ nhau.

### Bài S — rate trên raw delta

Raw delta values 8, 5, 12, 0, 9 được lưu trực tiếp. `rate()` có diễn giải đúng request throughput không?

**Đáp án:** Không, vì `rate()` dành cho cumulative counters. Native delta guide gợi ý `sum_over_time()` và chia duration theo cửa sổ, có các caveats về interval completeness.

### Bài T — Collector remote write exporter

OTLP input delta monotonic Sum được gửi thẳng qua `prometheusremotewrite` exporter. Có chắc output được convert thành counter cumulative không?

**Đáp án:** Không. README hiện hành cảnh báo non-cumulative monotonic/histogram/summary metrics bị drop. Cần đổi temporality upstream hoặc processor phù hợp, xác minh version.

### Bài U — Prometheus exporter pull

OTel Collector `prometheus` exporter có phải gửi OTLP/gRPC POST vào Prometheus không?

**Đáp án:** Không. Nó **mở HTTP exposition endpoint `/metrics`** cho Prometheus Server scrape, với contract cumulative thích hợp.

### Bài V — Trùng identity giữa Pods

Pod A/B dùng cùng name/labels và translator bỏ `service.instance.id`, rồi hai deltas bị gộp trước converter. Vấn đề gì?

**Đáp án:** Mất single-writer identity; converter có thể trộn hai streams, duplicate/overlap intervals, sai state và PromQL. Phải giữ identity ở tầng producer/translation.

### Bài W — Retention và state cache

`delta_to_cumulative.max_streams` chạm limit, stream mới bị drop. Tăng Prometheus TSDB retention có sửa được không?

**Đáp án:** Không. Limit ở Collector conversion state, không phải retention TSDB. Cần sửa cardinality, phân vùng hợp lý và capacity/policy ở đúng tầng.

### Bài X — Một pipeline có đủ không?

Trong Collector YAML đã khai báo `processors.delta_to_cumulative` nhưng `service.pipelines.metrics.processors` rỗng. Conversion có diễn ra không?

**Đáp án:** Không. Component phải được **tham chiếu trong metrics pipeline** và có mặt trong Collector distribution mới chạy.


## 19. Checklist production: không đánh mất ngữ nghĩa khi chuyển đổi

### 19.1. Hợp đồng metric trước khi nối pipeline

- [ ] Mỗi metric có **name, unit, kind, is_monotonic (khi Sum), temporality** được mô tả.
- [ ] `StartTimeUnixNano`/`TimeUnixNano` của input được kiểm tra trong một mẫu thực.
- [ ] Biết rõ khi nào producer/SDK reset stream hoặc thay instance identity.
- [ ] Phân biệt cumulative theo **thời gian** với cumulative **theo ranh giới `le`** của classic histograms.
- [ ] Không mặc định Gauge có temporality hoặc non-monotonic UpDownCounter là Prometheus counter.
- [ ] Cumulative Sum/Histogram đầu vào tương thích với downstream Prometheus counter/histogram expectations.
- [ ] Có định nghĩa tường minh khi nhận raw delta: convert upstream/backend hay query delta-native.
- [ ] Không đổi metric suffix/name để che sự khác biệt temporality.
- [ ] Schema/units/bounds của histograms được giữ hoặc chuyển đổi có kiểm chứng.
- [ ] Có xử lý fields min/max không thể phục hồi lossless từ cumulative sang delta.
- [ ] Resource, instrumentation scope và datapoint attributes không làm mất writer identity.
- [ ] Có budgets cho label cardinality, sampling interval và number of streams.

### 19.2. Chọn đúng đường chuyển đổi

- [ ] Đã phân biệt **OTLP/HTTP**, **OTLP/gRPC**, **Prometheus scrape/OpenMetrics** và **Remote Write**.
- [ ] Prometheus OTLP receiver được bật có chủ đích bằng `--web.enable-otlp-receiver` nếu dùng.
- [ ] Sender dùng đúng URL `/api/v1/otlp/v1/metrics` (khi gửi full signal URL) hoặc base URL thích hợp cho exporter.
- [ ] Không gửi OTLP payload vào `/api/v1/write` hoặc gửi Remote Write protobuf vào OTLP endpoint.
- [ ] Nếu dùng Collector `prometheus` exporter, output thực có cumulative semantics theo contract.
- [ ] Nếu dùng Collector `prometheus` receiver, hiểu nó **scrape** Prometheus text, không nhận OTLP push.
- [ ] Nếu dùng `prometheusremotewrite` exporter, đã xử lý các non-cumulative metrics có thể bị drop.
- [ ] Cách enable feature OTLP delta trong Prometheus phù hợp đúng phiên bản.
- [ ] `otlp-deltatocumulative` và `otlp-native-delta-ingestion` **không bật đồng thời**.
- [ ] Native delta ingestion được coi là experimental và có test/query semantics riêng.
- [ ] Mỗi metrics stream chỉ được convert ở nơi cần thiết, không gắn converters hai chiều vô cớ.

### 19.3. Stateful processor, resets và HA

- [ ] Converter có mặt trong Collector distribution; không chỉ xuất hiện trong một file YAML.
- [ ] Converter được bật trong `service.pipelines.metrics.processors` theo thứ tự đúng.
- [ ] Cumulative→delta có policy `initial_value=auto/keep/drop` được thảo luận và kiểm thử.
- [ ] Delta→cumulative có `max_stale`/`max_streams` phù hợp với observed cardinality.
- [ ] Đã kiểm thử Producer restart và đổi `StartTimeUnixNano`, không trừ xuyên epochs.
- [ ] Đã kiểm thử Collector/Prometheus restart khiến conversion state mất.
- [ ] Đã kiểm thử missing interval, duplicate retry, overlap và out-of-order.
- [ ] Không coi stateful converter là stateless service có thể load balance round robin tùy ý.
- [ ] Có stream affinity hoặc converter colocated với producer/single-writer policy khác.
- [ ] Scale-up/scale-down/resharding có kế hoạch reset/handoff và quan sát dữ liệu.
- [ ] Hai producers/replicas không bị gộp thành cùng identity trước conversion.
- [ ] Không cho exporter retry một delta khiến downstream cộng hai lần mà không kiểm chứng.
- [ ] Có định nghĩa rõ mất state, mất interval và mất raw metric khác nhau ra sao.

### 19.4. Histogram, unit và labels

- [ ] Explicit Histogram có counts/bounds/sum/count khớp trước và sau conversion.
- [ ] Đã kiểm tra sự khác nhau giữa OTel **non-overlapping bucket_counts** và Prometheus classic `le` cumulative counts.
- [ ] Khi boundaries/schema đổi, không trừ arrays theo index mà không có rebin/compatibility policy.
- [ ] Khi dùng native histogram, backend/exporter/query engine có feature hỗ trợ phù hợp.
- [ ] Cumulative min/max không bị hiểu sai thành exact delta min/max.
- [ ] Unit `ms`↔`s` được đổi cả values và histogram bounds khi cần.
- [ ] Metric name translation strategy được khóa/đánh giá vì nguy cơ collision/type/unit suffix.
- [ ] `service.instance.id`/`job`/`instance` được bảo toàn đủ để tách streams.
- [ ] Những resource attributes được promote thành labels đã qua review cardinality.
- [ ] Metrics không gắn request ID/session ID/trace ID thành unbounded labels.

### 19.5. PromQL, SLO và kiểm chứng sau thay đổi

- [ ] Counter cumulative thực sự dùng `rate()/increase()`.
- [ ] Raw delta nếu backend nhận natively dùng query tương ứng, không copy `rate()` như counter.
- [ ] Tính độ bao phủ cửa sổ/intervals trước khi dùng `sum_over_time()/duration` cho delta.
- [ ] Classic vs native histogram queries được dùng đúng representation.
- [ ] Error ratio/latency SLI và alerting rules đã được so trước/sau migration.
- [ ] Query no-data không bị tự fill zero rồi kết luận có 0 errors.
- [ ] Có canary/event count biết trước để phát hiện undercount/overcount.
- [ ] Có kiểm tra reset và cross-collector routing trong môi trường HA.
- [ ] Có telemetry pipeline dashboards cho accepted/rejected/sent/failed/retried points.
- [ ] Có đo memory/state eviction/drop, queue backpressure và data freshness.
- [ ] Có review bảo mật OTLP receiver (TLS/auth/network restriction).
- [ ] Có rollback, version matrix và tài liệu metric contract đi kèm mỗi thay đổi.

### 19.6. Bảng quyết định cuối cùng

| Nếu mục tiêu là… | Lựa chọn nên cân nhắc | Điều phải kiểm tra |
|---|---|---|
| Giữ dashboard PromQL counter hiện có | Producer/Collector xuất cumulative | Counter resets và name/label mapping |
| SDK chỉ xuất delta, Prometheus cần cumulative | `delta_to_cumulative` hoặc Prometheus OTLP conversion feature | State ownership và restart behavior |
| Backend chỉ nhận delta | `cumulative_to_delta` khi phù hợp | First-point/gap/reset policy |
| Tránh state Collector Gateway | Xuất cumulative từ SDK hoặc backend delta-native | Producer memory/labels hoặc query features |
| Gửi Prometheus scrape | `prometheus` exporter cumulative | HTTP endpoint, translation, expiry |
| Chuyển Prometheus scrape vào OTel pipeline | `prometheus` receiver | Scrape configs, source semantics |
| Dùng Prometheus Remote Write backend | `prometheusremotewrite` với cumulative metrics | Delta-drop warning, receiver protocol |
| Thử native delta ingestion Prometheus | `otlp-native-delta-ingestion` ở lab | Early-stage, PromQL khác counter |
| HA nhiều Collectors | Stable partitioning, sidecar converter hoặc state-aware design | Single writer, reshard/eviction |
| Bảo toàn histogram quantiles | Đúng type/schema/temporality/unit | Classic/native buckets, min/max caveats |

**Điểm cần nhớ:** **Cumulative** là tổng từ start time của một epoch; **delta** là phép tổng hợp trong một interval. Hai dạng có thể chuyển đổi ở một số point kinds, nhưng conversion **không phải đổi tên metric**: nó cần state, đúng identity/timestamps, xử lý resets/gaps/duplicates, kiểm tra histogram boundaries/units và backend support. Với Prometheus truyền thống, Counter `rate()` giả định cumulative; với raw delta-native Prometheus đang thử nghiệm, queries và data completeness phải được đánh giá riêng. Luôn xác minh **input → conversion → output → TSDB → PromQL** bằng dữ liệu kiểm thử có tổng biết trước.

## Tài liệu tham khảo

1. [OpenTelemetry Specification — Metrics Data Model: cumulative/delta, time windows và chuyển đổi](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
2. [OpenTelemetry Specification — Metrics SDK: MetricReader temporality và start timestamps](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
3. [OpenTelemetry — Metrics supplementary guidelines: synchronous/asynchronous cumulative và delta examples](https://opentelemetry.io/docs/specs/otel/metrics/supplementary-guidelines/)
4. [OpenTelemetry — Prometheus and OpenMetrics Compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)
5. [OpenTelemetry — Prometheus client libraries vs OTel: cumulative exporter semantics](https://opentelemetry.io/docs/compatibility/prometheus/client-libraries/)
6. [OpenTelemetry Collector — Configuration: receivers, processors, exporters, pipelines, validate](https://opentelemetry.io/docs/collector/configuration/)
7. [OTel Collector Contrib — Delta to Cumulative Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/deltatocumulativeprocessor/README.md)
8. [OTel Collector Contrib — Cumulative to Delta Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md)
9. [OTel Collector Contrib — Prometheus Exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md)
10. [OTel Collector Contrib — Prometheus Remote Write Exporter README và delta drop caveat](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md)
11. [Prometheus — Using Prometheus as an OpenTelemetry Backend: receiver và delta conversion](https://prometheus.io/docs/guides/opentelemetry/)
12. [Prometheus — Feature Flags: OTLP Delta Conversion vs Native Delta Ingestion](https://prometheus.io/docs/prometheus/latest/feature_flags/)
13. [Prometheus — HTTP API: OTLP receiver, Remote Write receiver và Query API](https://prometheus.io/docs/prometheus/latest/querying/api/)
14. [Prometheus — Configuration: otlp resource promotion, storage và labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
15. [Prometheus — Query functions: rate, increase, sum_over_time, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
16. [Prometheus — Querying basics: selectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
17. [Prometheus — Operators: aggregation và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
18. [Prometheus — Histograms and summaries: rate và histogram_quantile](https://prometheus.io/docs/practices/histograms/)
19. [Prometheus — Remote Write tuning: queue, WAL, retries](https://prometheus.io/docs/practices/remote_write/)
20. [Prometheus — Data model: metric identity và series labels](https://prometheus.io/docs/concepts/data_model/)

**Ghi chú phiên bản:** Bài dựa trên tài liệu OpenTelemetry Metrics Data Model/Collector và Prometheus được đối chiếu tại ngày 06/12/2026. `delta_to_cumulative` hiện được Collector contrib README mô tả ở trạng thái alpha; `cumulative_to_delta` ở trạng thái beta, đều có cảnh báo statefulness. Feature flags của Prometheus về delta conversion và native delta ingestion có thể đổi theo release. Trong production phải xác minh **version/distribution, enabled flags, semantics của từng backend và schema metrics thực**, không lấy ngưỡng/chỉ số ví dụ trong bài làm cam kết về độ chính xác hoặc độ bền dữ liệu. Không có Collector/Prometheus service nào được khởi chạy hay thay đổi cấu hình khi biên soạn bài này.
