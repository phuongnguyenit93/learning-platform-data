# Dữ liệu sai thứ tự và cửa sổ nhận mẫu đến muộn khi được cấu hình

## 1. Vấn đề: sample đến sau không nhất thiết mang timestamp mới hơn

Trong chương **TSDB** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập dữ liệu dạng chuỗi thời gian từ scrape, service discovery, exporters, recording rules và một số đường ingest khác. Mỗi sample có **bộ nhãn xác định time series**, **timestamp** và **giá trị**. Thông thường các samples của cùng một series được ghi theo **thứ tự timestamp tăng dần**. Tuy nhiên, mạng chậm, hàng đợi OTLP, batch processing, collector nhiều replicas, nguồn cấp timestamp thủ công hoặc replay có thể đưa dữ liệu đến **muộn và sai thứ tự**.

Giả sử series:

```text
lab_temperature_celsius{cluster="lab",sensor="room-a"}
```

đã ghi:

| Thứ tự **được gửi tới TSDB** | Sample timestamp | Value | Nhận xét |
| ---: | --- | ---: | --- |
| 1 | 12:00:00 | 24.0 | Hợp lệ, mẫu đầu |
| 2 | 12:00:30 | 25.0 | Hợp lệ, timestamp tăng |
| 3 | **12:00:15** | 24.5 | **Đến sau**, nhưng timestamp nằm giữa hai mẫu đã ghi |
| 4 | 12:00:45 | 26.0 | Tiếp tục theo thứ tự |

Sample thứ ba bị gọi là **out-of-order (OOO)** vì timestamp 12:00:15 **nhỏ hơn mốc mới nhất đã ghi cho cùng series**, 12:00:30, mặc dù bản thân điểm dữ liệu có thể hợp lệ về nghiệp vụ. Với cấu hình mặc định không cho phép out-of-order, TSDB có thể từ chối nó. Khi **cửa sổ nhận mẫu đến muộn** được cấu hình, TSDB có thể chấp nhận mẫu thứ ba nếu nó nằm trong phạm vi thời gian và đáp ứng các ràng buộc dữ liệu khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ingestion time**, **sample timestamp**, **per-series latest timestamp** và **TSDB maximum timestamp**.
2. Giải thích đúng `storage.tsdb.out_of_order_time_window`, mặc định `0s`, và điều kiện chấp nhận mẫu muộn.
3. Tách lỗi **out of order**, **out of bounds/too old** và **duplicate timestamp with different value**.
4. Nhận ra vấn đề do **client-side timestamps**, NTP/clock skew, duplicate targets, relabeling, batch/replay, OTLP/remote write hoặc recording rules.
5. Hiểu ảnh hưởng đến head block, OOO storage, WBL, compaction, memory/disk, retention, queries và PromQL `rate`.
6. Cấu hình, validate, reload/rollout và giám sát window bằng một runbook an toàn.
7. Làm lab Docker Compose so sánh hai Prometheus: **cửa sổ 0s** và **cửa sổ 5m**, với các mẫu đến muộn được tạo có chủ đích.
8. Thiết kế cảnh báo/đo lường cho tỷ lệ mẫu bị từ chối, tránh chấp nhận dữ liệu sai chỉ để làm logs biến mất.

## 2. TSDB lưu gì và tại sao thứ tự timestamp quan trọng?

Prometheus xác định một time series bằng **tên metric và tập hợp label name/value**:

```text
http_requests_total{job="checkout",instance="pod-a",method="GET"}
http_requests_total{job="checkout",instance="pod-b",method="GET"}
```

Đây là **hai series khác nhau** vì `instance` khác. Hai samples cùng timestamp ở **hai series khác nhau** hoàn toàn bình thường; quy tắc thứ tự chỉ được xét theo từng series và các giới hạn TSDB.

Một sample có mô hình:

```text
<metric name + labels>    <value>    <timestamp>
```

Trên đường scrape OpenMetrics/Prometheus exposition, timestamp có thể được exporter ghi tường minh hoặc được Prometheus gán nếu exporter không cung cấp. Trong Prometheus text exposition format cổ điển, timestamp tường minh ở cuối sample thường có đơn vị **Unix milliseconds**. Trong PromQL/API, timestamp được trình bày ở **Unix seconds**. Nhầm milliseconds và seconds là một nguồn gây dữ liệu lệch thời gian nghiêm trọng.

### Tại sao append-only giúp TSDB hiệu quả?

Khi dữ liệu chủ yếu đến theo thứ tự:

- Mỗi series có thể ghi tiếp vào chunks một cách tuần tự, hiệu quả.
- WAL và head giữ các samples chưa được compact thành blocks trên đĩa.
- Queries cần đọc chunks theo trật tự thời gian để tính `rate`, `increase`, `avg_over_time`, `histogram_quantile` hoặc recording rules.
- Compaction tạo blocks và index phục vụ retention, các queries dài ngày và remote-read use cases.

Đưa samples cũ xen vào chuỗi đã được ghi mới hơn làm tăng độ phức tạp: TSDB cần giữ dữ liệu OOO riêng, merge đúng khi query, duy trì durability và cuối cùng compact/merge theo timeline.

### Sơ đồ tổng quan

```mermaid
flowchart LR
  S["Exporter / Collector / Receiver"] --> I["Ingestion pipeline"]
  I --> V{"Timestamp và identity hợp lệ?"}
  V -->|"In-order"| H["TSDB head / WAL"]
  V -->|"Late, within OOO window"| O["OOO head chunks / WBL"]
  V -->|"Too old / duplicate conflict"| R["Reject + metrics/logs"]
  H --> C["Compaction / persisted blocks"]
  O --> C
  H --> Q["PromQL range / instant queries"]
  O --> Q
  C --> Q
```

Sơ đồ mô tả **luồng khái niệm**, không bảo đảm mọi phiên bản TSDB có cùng chi tiết implementation, layout files hoặc cách phơi bày metrics. Khi giám sát cụ thể một Prometheus version, luôn xem metrics và tài liệu tương ứng.

## 3. Bốn đồng hồ không nên đánh đồng

| Mốc | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| **Sample timestamp** | `t_sample` | Thời điểm sự kiện/đo lường được gắn với giá trị trong series |
| **Ingestion/arrival time** | `t_arrival` | Lúc Prometheus nhận hoặc xử lý sample |
| **Latest timestamp của một series** | `last(series)` | Mốc mới nhất đã ghi cho chính bộ labels đó |
| **TSDB maximum timestamp** | `TSDB.MaxTime` | Mốc lớn nhất mà TSDB dùng trong kiểm tra giới hạn OOO/window |

Nếu một sample đến server lúc **12:10**, nhưng mang timestamp **12:02**, thì:

```text
t_arrival = 12:10
t_sample  = 12:02
```

**Đến muộn 8 phút so với đồng hồ** không tự khẳng định mẫu sẽ được nhận. Quyết định còn phụ thuộc dữ liệu đã ghi trong series, `TSDB.MaxTime`, cấu hình window và những ràng buộc khác. Trong Prometheus server TSDB thông thường, tài liệu quy định cutoff tương đối với **TSDB.MaxTime**, không đơn thuần là `now() − window`.

### Đồng hồ đồng bộ nhưng sample vẫn sai thứ tự

Hai OpenTelemetry Collector replicas có thể cùng đồng bộ NTP nhưng gửi batch theo các luồng khác nhau:

```text
Collector A: sample 12:00:30 -> receiver 12:00:31
Collector B: sample 12:00:15 -> receiver 12:00:32
```

Không có clock skew nhưng **arrival order khác timestamp order**. Ngược lại, một exporter có đồng hồ đi lùi có thể phát timestamp cũ trên các lần scrape liên tiếp, làm một series đang in-order bỗng trở thành out-of-order.

### Quy tắc đo độ trễ

Một phép tính tham khảo:

\[
\text{arrival lag} = t_\text{arrival} - t_\text{sample}
\]

Đây là **độ trễ đến của sample**, hữu ích khi quan sát batching nhưng không bằng **khoảng cách với `TSDB.MaxTime`** trong điều kiện chấp nhận chính thức. Nếu hệ thống có future-dated samples, TSDB max có thể lệch xa đồng hồ hiện tại; window thực dụng bị ảnh hưởng dù `arrival lag` có vẻ nhỏ.

## 4. Mặc định `0s`: không cho phép ghi ngược timestamp thông thường

Khi chưa bật hỗ trợ OOO, trong cấu hình Prometheus mặc định:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 0s
```

`0s` nghĩa là **không dành cửa sổ cho việc nhận samples sai thứ tự** theo cơ chế OOO này. Trong nhiều trường hợp, khi TSDB đã có:

```text
series = lab_temperature_celsius{sensor="room-a"}
timestamp 12:00:30 -> value 25
```

một sample tiếp theo:

```text
timestamp 12:00:15 -> value 24.5
```

sẽ bị từ chối là **out of order**, với cơ chế chi tiết phân loại out-of-bounds/out-of-order theo trạng thái head và phiên bản TSDB.

### Không có window không có nghĩa dữ liệu historical không thể query

TSDB vẫn lưu và query dữ liệu lịch sử đã ghi hợp lệ trong retention. `out_of_order_time_window` điều khiển **chấp nhận sample mới tới có timestamp cũ**, không phải giới hạn của `/api/v1/query_range`. Một PromQL query đọc 7 ngày trước vẫn có thể thành công dù OOO window bằng `0s`, miễn dữ liệu đó còn nằm trong TSDB.

### Out-of-order khác lỗi “nhiều series”

Hai series `instance=a` và `instance=b` có thể đều có sample ở 12:00:15. Chúng không sai thứ tự vì có timestamps trùng nhau **giữa hai bộ labels khác nhau**. Chỉ khi các nguồn bị relabel thành **cùng labelset** hoặc một series gửi timestamp ngược, ta mới đối diện xung đột ở cùng identity.

## 5. Bật cửa sổ OOO: cấu hình chính xác và ý nghĩa cutoff

Với Prometheus server TSDB có hỗ trợ, thêm vào cấu hình chính `prometheus.yml`:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Đây là **top-level `storage`**, không phải field trong `scrape_configs` hay command line flag của một exporter. Đường dẫn cấu hình có ý nghĩa:

```text
prometheus.yml
└── storage
    └── tsdb
        └── out_of_order_time_window: 30m
```

Theo mô tả cấu hình Prometheus, một sample OOO/out-of-bounds có thể được nhận nếu timestamp của nó **không nhỏ hơn**:

\[
t_\text{sample}\ \ge\ \text{TSDB.MaxTime} - W
\]

trong đó `W = out_of_order_time_window`. Ngoài điều kiện này, sample vẫn phải đáp ứng yêu cầu hợp lệ về identity, timestamp, duplicate/conflict và các quy tắc ingestion tương ứng. **Đây là cửa sổ của TSDB, không phải lịch sửa timestamp.**

### Ví dụ cutoff dễ tính

Giả sử tại một thời điểm TSDB có:

```text
TSDB.MaxTime = 12:00:00
W            = 30 phút
cutoff       = 11:30:00
```

| Sample mới đến | Timestamp | Đánh giá theo riêng điều kiện window |
| --- | --- | --- |
| A | 11:59:00 | **Trong** window |
| B | 11:40:00 | **Trong** window |
| C | 11:30:00 | **Ngay biên**, không nhỏ hơn cutoff |
| D | 11:29:59 | **Ngoài** window, quá cũ |
| E | 12:00:10 | Timestamp mới hơn MaxTime, có thể là in-order nếu hợp lệ |

“Trong window” **không phải bảo đảm tuyệt đối sẽ ingest**: nếu sample B trùng timestamp với một sample cùng series nhưng value khác, xung đột duplicate timestamp vẫn là lỗi; nếu labels/samples không hợp lệ hoặc có ràng buộc khác, sample vẫn có thể bị từ chối.

### Vì sao không viết đơn giản `now() - 30m`?

Giả sử đồng hồ hiện tại là 12:00 nhưng có sample mang timestamp 12:20 được nhận làm TSDB maximum. Khi đó cửa sổ 30 phút tính từ **12:20**, có cutoff 11:50. Một sample có timestamp 11:45 có thể bị xem là quá cũ theo cutoff TSDB dù so với đồng hồ hiện tại chỉ muộn 15 phút. **Future timestamps** là một nguy cơ ảnh hưởng khả năng nhận dữ liệu khác; không nên tăng window để che lỗi đồng hồ tương lai.

### Cửa sổ 30m có phải giá trị mặc định?

**Không.** Giá trị mặc định được tài liệu Prometheus mô tả là `0s`. `30m` là một ví dụ thực tế trong hướng dẫn tích hợp OpenTelemetry của Prometheus, nhưng không phải SLA cho mọi topology. Chọn `W` từ phân phối độ trễ thực tế, mức đứt mạng/batching, chi phí lưu trữ và yêu cầu tính đúng của queries.

## 6. Các loại lỗi: OOO, out of bounds, too old và duplicate timestamp

### 6.1. Out-of-order sample

Một sample mới của **cùng labelset** có timestamp **nhỏ hơn** timestamp mới nhất đã được TSDB ghi cho series. Với OOO support tắt, ingestion thường từ chối và ghi metrics/logs liên quan. Với window bật và timestamp đủ mới, sample có thể được nhận.

### 6.2. Out of bounds

Sample nằm ngoài biên thời gian mà TSDB head/storage chấp nhận ở tình huống hiện tại. Trong hệ thống mặc định, một sample cũ có thể bị phân loại `out of bounds` hoặc `out of order` tùy trạng thái head/block, không chỉ do độ lệch với last(series). Khi window bật, các loại lỗi này được thống nhất dưới logic **too old** nếu sample không đủ điều kiện.

### 6.3. Too old khi window đã bật

Nếu sample không phải in-order hợp lệ và có:

\[
t_\text{sample} < \text{TSDB.MaxTime} - W,
\]

Prometheus có thể từ chối như **too old**. Tài liệu cấu hình mô tả rằng khi `W > 0`, các lý do out-of-order/out-of-bounds bên ngoài window được gom thành lỗi quá cũ. Nó không liên quan trực tiếp tới việc query lịch sử có bị xóa khỏi retention hay không.

### 6.4. Duplicate timestamp

Xét cùng một series:

```text
lab_temperature_celsius{sensor="room-a"} 24.0 @ 12:00:30
lab_temperature_celsius{sensor="room-a"} 25.0 @ 12:00:30
```

**Hai values khác nhau tại cùng timestamp/labelset** là dữ liệu mâu thuẫn. OOO window **không phải quyền ghi đè một sample đã có**. Trong đường ingest liên quan, Prometheus có thể trả lỗi `duplicate sample for timestamp` hoặc bỏ/reject mẫu xung đột. Gửi lại **cùng timestamp và cùng value** thường được xem như trùng không xung đột và có thể bỏ qua/no-op tùy đường ingest, không có nghĩa TSDB ghi hai mẫu y hệt.

### Bảng so sánh

| Hiện tượng | Cùng series? | Timestamp relation | Mở window giải quyết? |
| --- | --- | --- | --- |
| In-order sample | Có | Mới hơn mẫu gần nhất | Không cần |
| Late/OOO hợp lệ | Có | Cũ hơn mẫu gần nhất, còn trong window | **Có thể** |
| Too old | Có hoặc ngoài head bounds | Trước cutoff của window | **Không** với W hiện tại |
| Duplicate timestamp, value khác | Có | Bằng timestamp đã có | **Không** |
| Hai instances khác labels | Không | Có thể bằng nhau | Không phải OOO |
| Label collision từ relabeling | Bị gộp thành cùng series | Có thể xung đột/timestamps xen kẽ | Window không sửa **nguồn dữ liệu sai** |

## 7. Cây quyết định nhận sample mới

```mermaid
flowchart TD
    A["Sample mới: labels, t, value"] --> B{"Labels/sample hợp lệ?"}
    B -->|"Không"| X["Reject: invalid sample"]
    B -->|"Có"| C{"Timestamp trùng sample cùng series?"}
    C -->|"Có, value khác"| Y["Reject: duplicate timestamp"]
    C -->|"Trùng cùng value"| Z["Có thể no-op/idempotent tùy ingestion path"]
    C -->|"Không"| D{"In-order và nằm trong head validity?"}
    D -->|"Có"| E["Append in-order"]
    D -->|"Không"| F{"W > 0 và t >= TSDB.MaxTime - W?"}
    F -->|"Có"| G["Append out-of-order nếu không vi phạm ràng buộc khác"]
    F -->|"Không"| H["Reject: out-of-order / out-of-bounds / too-old"]
```

Sơ đồ chỉ là **mô hình giảng dạy**. TSDB có thể kiểm tra các điều kiện theo thứ tự và mã lỗi nội bộ khác; một sample trùng timestamp từ **một OOO chunk đã compact** không phải lúc nào cũng có xử lý duplicate hoàn toàn tương tự sample còn ở head. Đừng xây ứng dụng phụ thuộc vào thứ tự kiểm tra bên trong mà không kiểm chứng trên version đang chạy.

## 8. Dữ liệu đến muộn hợp lệ khác dữ liệu bị sửa lịch sử

Một sample được chấp nhận trong OOO window sẽ thuộc **thời điểm lịch sử của chính nó**. Prometheus **không**:

- Gán lại timestamp của sample thành thời điểm server nhận nó.
- Tự thay thế value đã có tại một timestamp xung đột.
- Hứa rằng mọi collector replay sẽ được nhận chỉ vì bật OOO window.
- Sửa sai nhãn bị relabel thành cùng labelset.
- Bỏ qua các ràng buộc khác về thời gian, tính hợp lệ hoặc retention.

Ví dụ:

```text
Server nhận lúc 12:10:00
Sample tự mang timestamp 12:05:00
Out-of-order window = 30m
```

Nếu hợp lệ và chấp nhận, PromQL range query từ 12:04 đến 12:06 có thể thấy sample tại **12:05**, không phải một sample mới tại 12:10. Nhưng query/recording rule đã được chạy ở 12:07 **không tự được tính lại**, trừ khi engine được đánh giá lại theo workflow riêng.

### Hệ quả đối với dashboard và alerting

Một dashboard query **lịch sử** có thể thay đổi khi late samples được ingest sau đó. Một alerting rule đã đánh giá vài phút trước không tự “quay về quá khứ” để gửi notification bù. Recording rules cũng không tự backfill kết quả đã ghi ở thời điểm cũ. Cần phân biệt:

1. **Dữ liệu gốc lịch sử được cập nhật bằng sample đến muộn**.
2. **Các derived series có lịch đánh giá độc lập**.
3. **Thông báo sự cố đã gửi trong thời gian thực**.

Đối với reporting/SLO cần độ đúng lịch sử, phải thiết kế quy trình chốt dữ liệu, delayed evaluation hoặc xử lý backfill/queries sau khi dữ liệu ổn định. Không chỉ tăng W rồi giả định mọi dashboard/alert/SLO đều tự nhất quán.

## 9. Nguồn gây mẫu sai thứ tự: từ scrape đến collector

Không phải mọi out-of-order warning đều bắt nguồn từ một batch hợp lệ đến muộn. Phải phân loại nguồn trước khi quyết định bật window.

### 9.1. Exporter tự gán timestamp cũ hoặc đồng hồ đi lùi

Một exporter phát explicit timestamp:

```text
# TYPE demo_queue_depth gauge
demo_queue_depth{service="checkout"} 14 1765000000000
```

Phần cuối là Unix **milliseconds** trong Prometheus text exposition format, không phải seconds. Nếu giá trị này không tăng, hoặc chương trình tính sai đơn vị/timezone, Prometheus có thể nhận samples OOO hoặc trùng timestamp.

Khi exporter **không** có nhu cầu giữ thời điểm sự kiện gốc, thường nên **bỏ explicit timestamp**, để Prometheus gán thời gian scrape. Đây là cách instrumentation phổ biến cho các gauges/counters phản ánh trạng thái hiện tại.

### 9.2. Collector batching hoặc replay

Một pipeline telemetry lưu các samples:

```text
batch A: 12:00:00, 12:00:10, 12:00:20
batch B: 12:00:30, 12:00:40, 12:00:50
```

nhưng do retry/mạng:

```text
receive B trước
receive A sau
```

Nếu cùng labelset, các timestamps trong A có thể nhỏ hơn những samples B đã ingest. Đây là trường hợp **window có thể hữu ích**, nếu business chấp nhận độ trễ và data contract đã được xác nhận.

### 9.3. Nhiều collector replicas gửi cùng một logical series

Nếu các replicas gắn **y hệt labelset** vào các mẫu của cùng một nguồn nhưng gửi không theo thứ tự, receiver có thể thấy timestamps xen kẽ; thậm chí cùng timestamp khác value.

Trong một số topology HA, cần có nhãn định danh replica và cơ chế dedup có kiểm soát ở backend phù hợp; không nên đơn giản xóa `replica` hoặc `instance` tại receiver để ép hợp nhất dữ liệu. **Window không làm việc dedup và không xác định sample nào là đúng khi values xung đột**.

### 9.4. Scrape trùng target hoặc relabel collision

Giả sử hai targets:

```text
checkout-a:9100
checkout-b:9100
```

đều bị cấu hình `relabel_configs` ghi `__address__`, `instance` hoặc các labels nguồn thành **cùng identity**. Hai streams sample có thể được coi là một series. Dù chúng đến theo thứ tự thời gian, output còn có thể **dao động giữa values của hai sources**. Đây là **sai hợp đồng nhãn**, không nên được “sửa” bằng cách mở OOO window.

### 9.5. Ghi từ recording rules trùng tên và labels

Hai rule groups cùng tạo:

```text
service:http_requests:rate5m{service="checkout"}
```

với biểu thức khác nhau có thể ghi vào cùng series. Nếu timestamps xung đột, TSDB có thể báo duplicate/out-of-order; nếu không xung đột, bạn vẫn có thể có **chuỗi dẫn xuất với semantics lẫn lộn**. Phải tách tên `record`/labels hoặc hợp nhất logic, không tăng window.

### 9.6. OTLP ingest hoặc remote-write receiver

Prometheus có hướng dẫn ingest OpenTelemetry qua receiver; collector batching và nhiều replicas là các tình huống thường cần cân nhắc `out_of_order_time_window`. Với **remote write**, người gửi, gateway, receiver và storage backend đều có thể có giới hạn hoặc contract ordering riêng.

**Quan trọng:** không đồng nhất ba khái niệm:

1. Prometheus server **scrape** HTTP text exposition.
2. Prometheus hoặc collector **gửi** samples qua remote write.
3. Prometheus/remote storage **nhận** samples qua remote write hoặc OTLP.

Một cấu hình window tại **Prometheus nhận dữ liệu** không tự thay đổi giới hạn của backend remote storage khác; một lỗi sender-side retry còn phụ thuộc queue/shards và remote receiver. Cần đặt cấu hình tại **thành phần thật sự thực hiện TSDB ingestion bị lỗi**.

## 10. Scrape timestamps: `honor_timestamps` có thể giúp trường hợp nào?

Trong Prometheus `scrape_configs` có trường:

```yaml
scrape_configs:
  - job_name: demo
    scrape_interval: 15s
    honor_timestamps: true
    static_configs:
      - targets: ["exporter:8000"]
```

Khi `honor_timestamps: true` (giá trị mặc định trong các cấu hình Prometheus quen thuộc), scraper sử dụng timestamp mà exporter **chủ động gắn trên sample**, nếu có. Khi exporter **không cung cấp timestamp**, Prometheus gán thời điểm scrape phù hợp.

Nếu nguồn gửi explicit timestamps sai và dữ liệu **phải đại diện cho trạng thái ở thời điểm scrape**, có thể cân nhắc:

```yaml
scrape_configs:
  - job_name: demo
    honor_timestamps: false
    static_configs:
      - targets: ["exporter:8000"]
```

Với `false`, Prometheus **bỏ qua explicit timestamps của exporter** và gắn timestamp của scrape. Điều này có thể loại bỏ một lớp lỗi do client timestamps, nhưng **làm mất ý nghĩa thời điểm sự kiện gốc** của những samples được gửi trễ. Vì vậy:

- Phù hợp hơn cho **live gauges/counters** mà timestamp exporter sai hoặc không cần thiết.
- **Không phù hợp** khi nhiệm vụ là lưu dữ liệu sự kiện lịch sử đúng thời gian xảy ra.
- Không giải quyết duplicate identities, nhãn trùng hoặc streams từ remote-write receiver vì đây là thuộc tính của scrape path.
- Không tự sửa lệch NTP tại các thành phần khác của pipeline.

### Bảng chọn hướng sửa

| Nguồn lỗi | Thử hướng nào trước? | Vì sao |
| --- | --- | --- |
| Exporter realtime tự gửi timestamp thừa | Bỏ timestamp hoặc `honor_timestamps: false` sau khi xác nhận semantics | Gắn thời điểm scrape đúng hơn |
| Exporter phát historical measurements theo event time | Window có kiểm soát hoặc pipeline batch chuyên dụng | Cần giữ timestamp sự kiện |
| Clock lệch/đi ngược | Sửa NTP, clock sync, timestamp conversion | Window chỉ che triệu chứng |
| Hai targets bị relabel thành một series | Sửa relabeling/instance/replica labels | Identity đang sai |
| Collector batch đến ngược nhưng payload hợp lệ | Cân nhắc OOO window theo latency distribution | Use case hợp lệ |
| Cùng timestamp khác value | Tìm nguồn xung đột/dedup | Window không cho phép overwrite tùy ý |
| Dữ liệu > retention hoặc backfill nhiều ngày | Xem phương án backfill/import được hỗ trợ | Window nhỏ không phải công cụ lịch sử dài ngày |

## 11. Bên trong TSDB: WAL, head, OOO chunks và WBL

### 11.1. Đường ghi thông thường

Với dòng metrics realtime, Prometheus ingest samples mới vào **head** và ghi dữ liệu WAL để phục hồi sau crash; sau đó chunks/blocks được compact và quản lý bởi retention. Mọi version có thể có khác biệt chi tiết về memory-mapping, nén chunks hoặc compaction.

```text
live ordered samples
        ↓
in-order append
        ↓
head chunks + WAL
        ↓
block compaction
        ↓
persistent TSDB blocks
```

### 11.2. Đường ghi OOO

Khi OOO support được bật và có mẫu muộn hợp lệ, TSDB cần xử lý lịch sử chèn xen vào timeline đã có. Trong các triển khai Prometheus hỗ trợ OOO, thành phần lưu trữ liên quan bao gồm **out-of-order head chunks** và **WBL (Write-Behind Log)** dành cho độ bền dữ liệu OOO, rồi được xử lý trong các chu kỳ compaction.

```text
late samples accepted inside window
        ↓
OOO append
        ↓
OOO head chunks + WBL
        ↓
query merge / compaction
        ↓
persistent blocks + retention
```

**WBL không giống WAL thông thường.** Không mặc định chỉ có `wal/` và không tự xóa hoặc sửa `wbl/` khi phát sinh ingest error. Đọc log/version cụ thể trước khi chẩn đoán replay; thao tác tùy tiện trên TSDB có thể gây mất dữ liệu và phá tính nhất quán.

### 11.3. Vì sao OOO phát sinh chi phí?

1. **Memory:** cấu trúc và chunks bổ sung để giữ samples không theo thứ tự.
2. **Disk:** WBL/chunks/blocks lưu dữ liệu OOO và các file có thể phải được compact sau.
3. **CPU:** chèn dữ liệu, query merge và compaction có thể tốn thêm tài nguyên.
4. **I/O:** WAL/WBL replay và compaction chịu tải khác với ingest in-order.
5. **Queries:** các reads phải xử lý data fragments khác nhau, đặc biệt khi cùng series được truy vấn qua khoảng có OOO samples.
6. **Operational complexity:** phải đo lỗi reject, tỉ lệ accepted, age distribution và disk utilization thay vì chỉ quan sát `up`.

Chi phí thực tế phụ thuộc cardinality, tần suất OOO, độ rộng W, sample types, storage engine/version và retention. **Không có công thức “cứ tăng W gấp đôi thì disk luôn tăng gấp đôi”**; phải benchmark bằng workload thực.

## 12. OOO không thay thế retention, backfill hay remote storage

### OOO window

`out_of_order_time_window: 30m` là **chính sách chấp nhận mẫu mới đến muộn** quanh thời gian mới nhất của TSDB. Nó không quyết định giữ dữ liệu bao lâu sau khi ghi.

### Retention

Retention theo thời gian/dung lượng quyết định **blocks và samples đã lưu được giữ bao lâu**. Prometheus mặc định thường có cấu hình retention riêng; thay đổi OOO window **không tự kéo dài retention** và không mở quyền ghi lại bất kỳ thời điểm nào trong retention.

Ví dụ dữ liệu 10 ngày trước vẫn còn để query không có nghĩa một mẫu mới ghi vào thời điểm 10 ngày trước sẽ được ingest vào TSDB head với W=30m.

### Backfill

Nếu thực sự cần nhập **hàng tuần dữ liệu lịch sử** từ file/backup hoặc từ một hệ thống khác, hãy đánh giá phương án **TSDB block import/backfill có kiểm soát** phù hợp phiên bản và quy trình storage. Tránh cố mở một OOO window nhiều ngày chỉ để xử lý một lần backfill, vì nó làm tăng chi phí/risks của live ingest trong suốt thời gian bật.

**Không chạy lệnh tạo/xóa blocks trực tiếp trên thư mục TSDB đang hoạt động** khi chưa biết hỗ trợ/concurrency/backup của phiên bản. Không xóa WAL/WBL để xóa thông báo out-of-order.

### Remote write/federation

Remote write có sender queue, ordering và receiver riêng. Federation chủ yếu query/thu dữ liệu đã aggregate, không phải một cơ chế tự backfill. Nếu backend trung tâm lưu lịch sử dài, cần xác minh **receiver có hỗ trợ OOO và data overlap** ra sao; window của Prometheus địa phương không tự áp dụng cho backend kia.

## 13. Chọn `W` bao nhiêu phút mới hợp lý?

Chọn W dựa trên số liệu của **source dữ liệu hợp lệ** chứ không dựa trên mong muốn “tắt logs lỗi”.

### Các đại lượng nên đo

- **p50/p95/p99 của arrival lag** cho mỗi nguồn/tenant/cụm.
- **Max observed lag** trong tình huống retry hoặc mạng chập chờn, loại bỏ dữ liệu có clock sai.
- **Tỉ lệ samples đến muộn** và **tỉ lệ bị reject**.
- Số lượng **series** có OOO và tần suất đụng vào mỗi series.
- Tổng lượng samples/giây, sample types, chunk footprint và head memory.
- Durations của **compaction, WAL/WBL replay**, read/query latency.
- Mức độ cần **độ đúng lịch sử** so với nhu cầu alert theo thời gian thực.

### Ví dụ quyết định có dữ liệu

Một pipeline OTLP có các batches hợp lệ:

| Arrival lag | Tỉ lệ ước tính |
| --- | ---: |
| 0–30 giây | 94% |
| 30 giây–2 phút | 5% |
| 2–4 phút | 0,9% |
| >4 phút | 0,1% |

Một ứng viên ban đầu có thể là **5 phút** nếu các độ trễ đó là hợp lệ và muốn nhận gần như toàn bộ samples, **nhưng** phải cộng biên cho việc TSDB.MaxTime tiến lên, khả năng retry và clock skew. Đây chỉ là ví dụ; không phải quy tắc mọi hệ thống phải bật 5 phút.

### Bảng đánh đổi

| Window | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| `0s` | Đơn giản, ít chi phí OOO | Hợp lệ nhưng đến muộn bị reject |
| `1m` | Chấp nhận jitter/batches ngắn | Không đủ khi retry nhiều phút |
| `5m` | Cho phép độ trễ vài phút | Tăng footprint và độ phức tạp query/compaction |
| `30m` | Phù hợp một số collector pipelines chậm | Giữ nhiều khả năng ghi quá khứ hơn; cần capacity testing |
| `nhiều giờ` | Có thể nhận batches rất muộn | Rủi ro tài nguyên, validity, chi phí và semantics cảnh báo lớn |

### Quy tắc trước khi tăng W

1. Xác minh lỗi **không** đến từ duplicate timestamps/label collisions.
2. Loại bỏ clock bug và future-dated samples bất thường.
3. Chọn phạm vi Prometheus receiver cần cấu hình, không sửa nhầm sender.
4. Chạy load test với cardinality, mẫu/giây và lag distribution gần production.
5. Xác định các dashboard/SLO chịu ảnh hưởng khi dữ liệu lịch sử đến muộn.
6. Đặt alerts cho **accepted OOO** và **rejected too old**, theo dõi memory/disk/compaction.
7. Rollout từng môi trường, xác minh query và rollback plan; không thay đổi TSDB live bằng xóa file thủ công.

## 14. Lab thiết kế: so sánh hai Prometheus không dùng remote-write phức tạp

Lab sử dụng **hai Prometheus servers riêng biệt** và **hai Python exporters riêng biệt**. Cả hai exporters chạy **cùng một đoạn mã** để phát một mẫu tại mỗi lần scrape, có chủ đích tạo bốn tình huống:

1. Sample **in-order** đầu tiên.
2. Một sample **OOO 20 giây** vẫn nằm trong window 5 phút.
3. Một sample **quá cũ** khoảng 11 phút.
4. Một sample **cùng timestamp nhưng value khác**.

Các Prometheus đọc từ exporter riêng, giữ TSDB volumes riêng và được cấu hình:

```text
Prometheus OFF: out_of_order_time_window = 0s
Prometheus ON : out_of_order_time_window = 5m
```

**Không** dùng một exporter chung cho hai Prometheus trong lab này, vì bộ đếm round của exporter sẽ tăng mỗi khi **bất kỳ** scraper nào gọi endpoint; hai Prometheus sẽ nhận chuỗi hành vi khác nhau và rất khó so sánh. Hai exporter processes riêng khắc phục điểm này.

### Kết quả dự kiến

| Trường hợp | Server 0s | Server 5m |
| --- | --- | --- |
| In-order lần đầu | Nhận | Nhận |
| Timestamp đi lùi khoảng 20s | **Từ chối OOO** | **Nhận nếu trong cutoff** |
| Timestamp quá cũ khoảng 11 phút | Từ chối | **Too old**, từ chối |
| Trùng timestamp cùng series, value khác | Từ chối duplicate/conflict | **Vẫn từ chối** |
| Các samples mới về sau | Nhận nếu hợp lệ | Nhận nếu hợp lệ |

Như vậy ta không chỉ so “có lỗi hay không”, mà còn đo **tỉ lệ accepted OOO** và **tỉ lệ rejected** theo từng lý do.

### Bốn nguyên tắc an toàn

- Toàn bộ bài lab chạy trên localhost/Compose, **không kết nối TSDB production**.
- Không bật remote-write receiver, không cần gửi protobuf/Snappy hoặc dùng quyền ingest ngoài mạng.
- Không sử dụng dữ liệu có PII hoặc những nhãn có cardinality lớn.
- **Không xóa** một TSDB volume hiện có chỉ để lặp lại test; chỉ chạy trong project lab cô lập và xem backup/ownership trước khi cleanup.

## 15. Tạo thư mục và exporter mô phỏng timestamps có chủ đích

Trên Linux/macOS hoặc terminal POSIX có Docker Compose:

```bash
mkdir -p prometheus-ooo-window-lab/config
mkdir -p prometheus-ooo-window-lab/exporter
cd prometheus-ooo-window-lab
```

Các file **người học tự tạo**:

```text
prometheus-ooo-window-lab/
├── compose.yaml
├── config/
│   ├── prometheus-off.yml
│   └── prometheus-on.yml
└── exporter/
    └── exporter.py
```

Những file trên chỉ được mô tả **bên trong bài Markdown này**, không được Worker tạo hoặc sửa trong repository hiện tại.

### 15.1. Tạo `exporter/exporter.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from time import time

lock = Lock()
scrape_round = 0
first_sample_ts_ms = None

MINUTE_MS = 60_000


def generate_payload():
    global scrape_round, first_sample_ts_ms

    with lock:
        scrape_round += 1
        n = scrape_round
        now_ms = int(time() * 1000)

        if first_sample_ts_ms is None:
            # 20 s before the first scrape.
            first_sample_ts_ms = now_ms - 20_000

        if n == 1:
            samples = {
                "within_window": (10, first_sample_ts_ms),
                "too_old": (10, first_sample_ts_ms),
                "duplicate": (10, first_sample_ts_ms),
            }
        elif n == 2:
            samples = {
                # Older than this series' first sample, but inside 5m.
                "within_window": (20, first_sample_ts_ms - 20_000),

                # Older than TSDB.MaxTime - 5m for a healthy live TSDB.
                "too_old": (20, now_ms - 11 * MINUTE_MS),

                # Same timestamp as first sample, different value.
                "duplicate": (99, first_sample_ts_ms),
            }
        else:
            # From round 3 onward timestamps increase normally.
            current_ts_ms = now_ms - 2_000
            samples = {
                "within_window": (n * 10, current_ts_ms),
                "too_old": (n * 10, current_ts_ms),
                "duplicate": (n * 10, current_ts_ms),
            }

        lines = [
            "# HELP demo_late_value Synthetic values with explicit timestamps.",
            "# TYPE demo_late_value gauge",
            "# HELP demo_scrape_round Number of /metrics calls.",
            "# TYPE demo_scrape_round gauge",
            f"demo_scrape_round {n}",
        ]

        for case_name, (value, ts_ms) in samples.items():
            lines.append(
                f'demo_late_value{{case="{case_name}"}} {value} {ts_ms}'
            )

        return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        body = generate_payload()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Vì sao cần lock?

`ThreadingHTTPServer` có thể phục vụ nhiều requests đồng thời. `lock` bảo đảm mỗi lần gọi `/metrics` tăng round đúng một lần và tạo mẫu theo thứ tự trong **cùng exporter process**. Trong lab, mỗi exporter chỉ có **một Prometheus scraper riêng**; nếu dùng thêm lệnh curl trực tiếp vào endpoint exporter, **nó cũng làm tăng round**, nên không tùy tiện gọi exporter `/metrics` trước lần scrape đầu khi muốn tái lập bảng kết quả.

### Vì sao dùng `Gauge`?

`demo_late_value` là Gauge vì giá trị thay đổi `10 → 20 → 30` theo lịch giả lập, không phải một Counter tăng đều theo timestamp. Đối với trường hợp OOO, sau khi sample `20` có timestamp **cũ hơn** sample `10`, thứ tự thời gian của giá trị sẽ là `20 → 10 → 30`. Chọn Gauge giúp tập trung vào **khả năng chấp nhận timestamps**, không gây nhầm lẫn với các quy tắc reset Counter/rate.

### Timestamp ở cuối sample là milliseconds

Hàm `time()` trả Unix seconds, nhân `1000` thành milliseconds. Trong text exposition, sample:

```text
demo_late_value{case="within_window"} 20 1765000000000
```

có timestamp tường minh theo **milliseconds**. Con số này là ví dụ dạng dữ liệu, không phải một timestamp cố định mà lab luôn phát. Mọi timestamp thực được tính tự động dựa trên đồng hồ exporter.

### Chú ý NTP/clock

Hai exporter processes có thể có khác biệt timing vài giây, và hai Prometheus scrapers không chạy hoàn toàn đồng bộ. Không so sample timestamps giữa **hai TSDB** như thể chúng được phát chính xác ở cùng mili-giây. Thay vì vậy, so **mẫu nào được nhận/từ chối trong từng TSDB** dựa trên self-monitoring counters và vòng scrape.

## 16. Cấu hình Prometheus không bật cửa sổ OOO

Tạo `config/prometheus-off.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

storage:
  tsdb:
    out_of_order_time_window: 0s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus-off:9090"]

  - job_name: late-lab
    scrape_interval: 10s
    metrics_path: /metrics
    honor_timestamps: true
    static_configs:
      - targets: ["exporter-off:8000"]
```

Giải thích:

1. `out_of_order_time_window: 0s` minh họa **hành vi không cho OOO window**.
2. `honor_timestamps: true` bảo đảm Prometheus **xét timestamps do exporter phát**; nếu false, samples sẽ mang timestamp scrape và bài thử không còn đo đúng chủ đề.
3. Job `prometheus` dùng để scrape self-monitoring metrics của server OFF.
4. Job `late-lab` scrape exporter OFF, được thêm label `job="late-lab"` và `instance="exporter-off:8000"`.

### Vì sao không đặt window trong job?

Đây là cấu hình **toàn TSDB server** ở top-level, không phải per-target/per-job override. Thêm `out_of_order_time_window` dưới `scrape_configs[]` là sai schema; Prometheus có thể từ chối cấu hình hoặc không chạy như mong đợi.

## 17. Cấu hình Prometheus bật cửa sổ 5 phút

Tạo `config/prometheus-on.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

storage:
  tsdb:
    out_of_order_time_window: 5m

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus-on:9090"]

  - job_name: late-lab
    scrape_interval: 10s
    metrics_path: /metrics
    honor_timestamps: true
    static_configs:
      - targets: ["exporter-on:8000"]
```

Điểm khác biệt quan trọng nhất với OFF là:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
```

Vì server ON và OFF có **TSDB riêng**, `TSDB.MaxTime` riêng và exporter riêng, một mẫu case `within_window` ở round thứ hai có thể được ingest ở ON trong khi bị từ chối ở OFF.

### Bật OOO window có thể reload?

Tài liệu cấu hình Prometheus hiện đại mô tả cấu hình `storage.tsdb` là nhóm cài đặt có thể **runtime reload**. Tuy vậy, cơ chế triển khai thực tế còn phụ thuộc **phiên bản server/Operator/chart**, cách mount và phương pháp reload. Trong lab ta dùng **config ngay từ lúc khởi động**, tránh phải xử lý nạp lại TSDB giữa quá trình thử nghiệm. Khi production cần đổi W, vẫn phải kiểm tra `promtool`, rollback và xác minh effective config sau reload/rollout.

## 18. Docker Compose: hai storage độc lập, hai exporter độc lập

Tạo `compose.yaml`:

```yaml
services:
  exporter-off:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  exporter-on:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus-off:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus-off.yml:/etc/prometheus/prometheus.yml:ro
      - tsdb-off:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-off

  prometheus-on:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-on.yml:/etc/prometheus/prometheus.yml:ro
      - tsdb-on:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter-on

volumes:
  tsdb-off:
  tsdb-on:
```

### Cổng trong lab

| Container | Port trên host | Cửa sổ |
| --- | --- | --- |
| `prometheus-off` | `127.0.0.1:9091` | `0s` |
| `prometheus-on` | `127.0.0.1:9090` | `5m` |
| `exporter-off` | Không publish host port | Được scrape từ prometheus-off |
| `exporter-on` | Không publish host port | Được scrape từ prometheus-on |

Chúng ta không publish endpoints của Python exporter ra bên ngoài Docker network, tránh ai đó gọi `/metrics` làm tăng round ngoài ý muốn. Nếu 9090/9091 đã được dùng, thay **phần cổng host** trong Compose và điều chỉnh URL tại các lệnh curl bên dưới; **không cần đổi port lắng nghe 9090 bên trong container**.

### Không suy rằng `depends_on` bảo đảm ready

`depends_on` quy định thứ tự tạo container, không bảo đảm server HTTP exporter đã sẵn sàng trước lần scrape đầu. Nếu startup có vài lần scrape lỗi, round 1 của exporter vẫn là **lần gọi `/metrics` đầu tiên thành công**; đọc logs/metrics thay vì gán timestamps tuyệt đối cứng.

### Giới hạn thực hành

Các image tags được pin để mô tả môi trường học, không phải tuyên bố phiên bản mới nhất. Hãy kiểm tra release notes/security patches trước khi dùng trên mạng thật. Không dùng lab này làm kiến trúc Prometheus HA production: hai servers ở đây cố ý ingest từ **hai exporters khác nhau** để so cấu hình, không có dedup/failover.

## 19. Validate và chạy lab an toàn

Ở thư mục `prometheus-ooo-window-lab`:

```bash
docker compose config

# Kiểm tra cấu hình OFF.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-off \
  check config /etc/prometheus/prometheus.yml

# Kiểm tra cấu hình ON.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-on \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

Mở:

- **OFF**: `http://127.0.0.1:9091`.
- **ON**: `http://127.0.0.1:9090`.

Trên cả hai servers, vào **Status → Targets**, xác nhận `job="late-lab"` đạt UP. Nếu exporter chưa ready, có thể mất một vài scrapes ban đầu, nhưng điều đó không làm thay đổi khái niệm window.

### Kiểm tra cấu hình effective

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Trong JSON `data.yaml` của mỗi response, xem `storage.tsdb.out_of_order_time_window` tương ứng. **Đọc effective config** là cách xác định server đã nạp thiết lập, không chỉ nhìn file YAML ở host.

### Query health

```promql
up{job="late-lab"}
```

```promql
demo_scrape_round{job="late-lab"}
```

`demo_scrape_round` tăng theo mỗi request `/metrics` thành công ở exporter tương ứng. Sau vài scrapes, giá trị nên tăng. Trong hai Prometheus, các round values có thể **không bằng nhau chính xác** do startup timing.

### Nếu promtool không nhận field cấu hình

Đó là dấu hiệu version/cấu hình đã sai hoặc không hỗ trợ trường đang dùng. **Dừng**, kiểm tra tài liệu version của Prometheus và container image/tag thực sự khởi chạy. Không “chữa” bằng cách viết một CLI flag chưa có trong server hoặc bỏ qua lỗi validation.

## 20. Bảng diễn biến timestamp của exporter

Ký hiệu `T1` là timestamp của vòng scrape đầu tiên, được exporter đặt bằng khoảng **20 giây trước lúc nhận request đầu**.

| Round | `case="within_window"` | `case="too_old"` | `case="duplicate"` |
| ---: | --- | --- | --- |
| 1 | value 10 @ `T1` | value 10 @ `T1` | value 10 @ `T1` |
| 2 | value 20 @ `T1−20s` | value 20 @ `now−11m` | value 99 @ `T1` |
| 3 | value 30 @ `now−2s` | value 30 @ `now−2s` | value 30 @ `now−2s` |
| 4+ | value tăng và timestamp tiến | value tăng và timestamp tiến | value tăng và timestamp tiến |

Khi Prometheus đã có in-order sample từ round 1, round 2 chủ động chứa **ba loại dữ liệu khó**:

**Trong window:** `T1−20s` nhỏ hơn `T1`, vì vậy out-of-order cho cùng series. Với `W=5m` và TSDB max gần đồng hồ thực, nó nằm trong window và có thể được nhận; với `W=0s` nó bị từ chối.

**Quá cũ:** `now−11m` nằm trước cutoff `TSDB.MaxTime−5m` trong điều kiện clock/TSDB hoạt động bình thường. Dù W=5m, nó vẫn bị từ chối.

**Trùng timestamp:** sample 99 có **cùng labelset và đúng timestamp `T1`** đã có value 10. Dù W=5m, đây là xung đột dữ liệu và không được coi là một late sample hợp lệ để ghi đè.

### Cẩn trọng với nhịp thời gian

Kịch bản sử dụng timestamp tương đối để tránh phụ thuộc vào ngày cố định. Nếu Prometheus bị đứng rất lâu giữa round 1 và 2, exporter vẫn có thể gửi case "within_window" quá xa so với `TSDB.MaxTime`; lúc đó kết quả đúng là **từ chối theo cutoff**, không phải lỗi implementation. Vì vậy lab giả định các lần scrape diễn ra đều đặn khoảng 10 giây và không có clock jump nghiêm trọng.

### Các giá trị Gauge không đại diện thời gian đến

Ở server ON, mẫu value 20 từ round 2 có timestamp **cũ hơn** value 10 của round 1. Khi truy vấn theo thời gian tăng, thứ tự values của cùng series có thể là `20 → 10 → 30`. Đây không phải "Prometheus tự đảo dữ liệu"; nó là hệ quả của việc giữ đúng **timestamp gốc**.

## 21. Kiểm chứng kết quả bằng self-monitoring metrics

Prometheus phơi bày một số counters để phân biệt **samples accepted OOO** và **samples rejected**. Trên Prometheus ON/OFF, query:

```promql
prometheus_tsdb_head_out_of_order_samples_appended_total
```

Đây là counter cho **samples OOO được append thành công** vào TSDB head, ở những phiên bản có metric này. Khi window bật và case `within_window` được nhận, bạn có thể thấy counter tăng.

### Counters cho các lý do bị từ chối

```promql
prometheus_tsdb_out_of_order_samples_total
```

```promql
prometheus_tsdb_out_of_bound_samples_total
```

```promql
prometheus_tsdb_too_old_samples_total
```

```promql
prometheus_tsdb_duplicate_samples_total
```

Theo tên/semantics của các version có các metrics này:

- `prometheus_tsdb_out_of_order_samples_total`: số attempts bị từ chối khi không bật OOO support.
- `prometheus_tsdb_out_of_bound_samples_total`: các attempts ngoài head bounds trong chế độ không bật OOO.
- `prometheus_tsdb_too_old_samples_total`: các attempts quá cũ khi đã bật OOO support.
- `prometheus_tsdb_duplicate_samples_total`: các samples trùng timestamp bị từ chối hoặc bị bỏ tại append/commit tùy path.

**Lưu ý:** các metrics này có thể có nhãn `type="float"` hoặc nhãn phân loại sample khác, tùy phiên bản. Xem **raw metric/labels thực** trong expression browser trước khi aggregate.

### Tổng số lỗi 5 phút gần đây

```promql
sum(increase(prometheus_tsdb_too_old_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_duplicate_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_out_of_order_samples_total[5m]))
```

```promql
sum(increase(prometheus_tsdb_head_out_of_order_samples_appended_total[5m]))
```

Khi thử lab mới chạy, metrics có thể chưa có đủ **hai scrape samples** để tính `increase`, hoặc self-scrape chưa thu lần tăng đầu tiên. Hãy xem **giá trị Counter raw** trước, sau đó mới query `increase` ở các mốc đủ dữ liệu.

### Kiểm tra lỗi ở tầng scrape

```promql
prometheus_target_scrapes_sample_out_of_order_total
```

```promql
prometheus_target_scrapes_sample_duplicate_timestamp_total
```

```promql
prometheus_target_scrapes_sample_out_of_bounds_total
```

Các metrics tầng scrape đo tình huống samples bị reject trong quá trình scrape. Khi bật window, một sample **được nhận OOO** không nên bị tính là **reject** chỉ vì timestamp cũ; hãy xem accepted-OOO metric TSDB thay vì suy từ việc scrape error counter không tăng.

### Vì sao counters của hai server không nên so bằng một số duy nhất?

Hai server khác nhau còn có self-scrape, startup và số rounds khác nhau. Dùng **biến động trước/sau kịch bản** cho mỗi server, logs định danh series và đối chiếu **phân loại accepted/rejected**. Trong lab đơn giản nếu TSDB mới, thường nhìn thấy ON có accepted-OOO còn OFF có rejected-OOO, nhưng không hứa mọi counter raw luôn bằng đúng 0 hoặc 1 trong suốt thời gian chạy.

### Query lưu lượng ingest/head memory

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Các metrics này bổ sung bối cảnh về series và tốc độ append, nhưng **không đủ** để khẳng định chi phí OOO thực khi lab quá nhỏ. Với production, cần thêm RSS/CPU, disk space, I/O, compaction duration, WBL replay và query latency.

## 22. Kiểm chứng trực tiếp các samples đã được lưu

Self-monitoring metrics cho biết accepted/rejected counters, nhưng muốn hiểu timestamp của dữ liệu, cần xem **các samples theo thời gian**.

### 22.1. Một range-vector expression qua instant query API

Trong Prometheus HTTP API, có thể gửi **range vector selector** như:

```promql
demo_late_value{job="late-lab",case="within_window"}[5m]
```

đến **`/api/v1/query`** tại một evaluation timestamp. Vì expression trả range vector, response thường có `resultType="matrix"` với các `values` của series trong cửa sổ, bao gồm **các timestamps của raw samples**:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{job="late-lab",case="within_window"}[5m]' \
  'http://127.0.0.1:9090/api/v1/query'
```

Truy vấn trên **Prometheus ON**. Để so sánh **OFF** thay host port thành `9091`:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{job="late-lab",case="within_window"}[5m]' \
  'http://127.0.0.1:9091/api/v1/query'
```

Trong một lab mới và khi các vòng đầu còn nằm trong cửa sổ 5 phút:

- ON có thể chứa thêm sample **value 20** ở timestamp **trước** sample value 10.
- OFF không có sample value 20 đó vì OOO bị từ chối.
- Hai bên vẫn có value 10 ban đầu và các values từ round 3 trở đi nếu các scrapes hợp lệ.

**Không đòi hai servers trả cùng timestamps tuyệt đối**: chúng scrape hai exporter processes khác nhau. Hãy so sự hiện diện/thiếu của sample value 20 và thứ tự timestamp **trong từng server**.

### 22.2. `count_over_time` đếm samples thực trong range

```promql
count_over_time(
  demo_late_value{job="late-lab",case="within_window"}[5m]
)
```

Khi cả hai servers đã qua round 3 mà round 1/2 vẫn nằm trong cửa sổ, ON có thể có **nhiều hơn OFF một sample** cho case `within_window`, vì chỉ ON đã nhận sample round 2. Số đếm về lâu dài có thể bằng nhau khi samples đầu ra khỏi `[5m]`; điều này **không phủ nhận** ON đã từng nhận OOO.

### 22.3. `timestamp()` không hiển thị mọi timestamps lịch sử

```promql
timestamp(
  demo_late_value{job="late-lab",case="within_window"}
)
```

chỉ biểu thị timestamp của **sample được instant selector chọn** tại thời điểm query. Khi round 3+ tiếp tục ghi mẫu mới, lệnh này chủ yếu thấy sample mới nhất; nó **không liệt kê toàn bộ OOO samples đã chấp nhận**. Muốn xem từng mẫu, dùng range selector như `metric[5m]` trên instant API, hoặc truy vấn range phù hợp cùng JSON values.

### 22.4. Không nhầm `query_range` với danh sách raw samples

`/api/v1/query_range` đánh giá một **instant-vector expression** trên lưới `start/end/step`. Nếu đặt `step=1s` trong khi exporter scrape 10s/lần, response có thể lặp lại cùng sample value ở nhiều steps. **Số `values` trong response query_range không phải số raw samples đã ingest**.

Ngược lại, range selector `demo_late_value[5m]` qua instant query API trả những samples trong cửa sổ, tiện cho kiểm tra **sample timestamp chronology**. Đây là điểm đặc biệt quan trọng khi định chứng minh một sample OOO đã được lưu.

### 22.5. Ngay khi hai Prometheus vừa khởi động

Thử kiểm tra:

```promql
demo_scrape_round{job="late-lab"}
```

và:

```promql
count_over_time(
  demo_late_value{case="within_window"}[2m]
)
```

Nếu round mới chỉ là 1, chưa thể mong đợi sample OOO ở round 2. Nếu round đã vượt 30 (sau vài phút), các mẫu của hai rounds đầu có thể đã ra khỏi `[2m]`. Kiểm tra **self-monitoring counter tích lũy** hoặc chạy lại trên một **project lab sạch và độc lập** để quan sát một chu kỳ mới; đừng xóa TSDB production để ép counters về 0.

## 23. So sánh API và JSON giữa hai server

Trên server ON:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{case="within_window"}[5m]' \
  'http://127.0.0.1:9090/api/v1/query'
```

Trên server OFF:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_late_value{case="within_window"}[5m]' \
  'http://127.0.0.1:9091/api/v1/query'
```

Một JSON response **minh họa cấu trúc** (timestamps/value chỉ là ví dụ, không phải output live):

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "demo_late_value",
          "case": "within_window",
          "job": "late-lab",
          "instance": "exporter-on:8000"
        },
        "values": [
          [1765000000, "20"],
          [1765000020, "10"],
          [1765000050, "30"]
        ]
      }
    ]
  }
}
```

Lưu ý **timestamps trong JSON API tính bằng Unix seconds**, còn text exposition xuất giá trị timestamp theo **milliseconds**. Dữ liệu mẫu trên có thứ tự theo timestamp tăng: value 20 ở **thời gian cũ hơn**, value 10 ở **thời gian mới hơn**, value 30 tiếp tục sau cùng.

### Không đánh đồng HTTP success với ingest success

Một query API trả `status="success"` chỉ chứng minh **query thành công**, không chứng minh mọi samples đã được ingest. Một scrape endpoint trả HTTP 200 cũng chưa chứng minh TSDB đã chấp nhận mọi samples nếu có ingest rejects. Muốn chắc:

1. Kiểm tra target có được scrape và sample text hợp lệ không.
2. Kiểm tra accepted/rejected TSDB counters.
3. Query raw samples theo timestamps.
4. Đối chiếu logs khi có errors hoặc partial ingest.

### Đừng so hai instances khác nhãn như một series duy nhất

Hai servers của lab có `instance="exporter-on:8000"` và `instance="exporter-off:8000"`. Đây là **hai series ở hai TSDB khác nhau**. Nếu sau này federation/remote write đưa chúng về cùng backend rồi xóa `instance` và `replica`, bạn có thể tạo collisions. Việc so sánh lab nên dựa trên **case** và bảng hành vi, không giả định hai series đã được khử trùng lặp.

## 24. Phân tích tác động với Counter, `rate` và recording rules

### 24.1. Gauge và Counter phản ứng khác nhau

Trong lab, `demo_late_value` là Gauge; việc thêm một sample muộn có thể làm **đường biểu diễn lịch sử** thay đổi, nhưng không có quy tắc Counter reset.

Với Counter, đặc biệt `http_requests_total`:

```text
Time       Value
12:00:00     100
12:00:30     130
12:01:00     160
```

nếu một sample có timestamp 12:00:15, value 115 được nhận sau 12:01, một range query được chạy **sau khi late sample xuất hiện** sẽ có thêm điểm giữa 100 và 130.

`rate`/`increase` dựa trên **samples theo thứ tự timestamp**, xử lý counter resets và extrapolation. Thêm sample muộn có thể thay đổi số lượng quan sát và kết quả của hàm đối với các cửa sổ chồng lên thời điểm đó, nhất là khi samples thưa hoặc có resets.

### 24.2. Ví dụ reset bị đặt nhầm thứ tự

```text
Timestamp  Counter value
12:00:00      90
12:00:20     100
12:00:40       5   <- restart/reset
12:01:00      15
```

Nếu sample 12:00:40 đến sau sample 12:01:00 và bị từ chối, một query có thể không nhận biết đúng thời điểm reset. Nếu nó được ingest trong OOO window, `rate` có thêm dữ liệu để phát hiện reset khi đánh giá **sau đó**. Nhưng không khẳng định mọi hành vi `rate` là “chính xác tuyệt đối”: việc phát hiện resets vẫn phụ thuộc sample density, chất lượng source data, native histograms compatibility và semantics của hàm.

### 24.3. Recording rules không tự chạy lại lịch sử

Giả sử rule:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
```

Đánh giá lúc 12:05 cho kết quả X. Đến 12:07, receiver nhận thêm sample có timestamp 12:03. Một raw query cho 12:05 chạy **sau đó** có thể cho kết quả Y, nhưng **recorded sample tại 12:05 đã ghi không tự thay bằng Y**. Recording rule không chạy một “recompute all impacted timestamps” theo các late samples.

Đây là một vấn đề **nhất quán thời gian** trong các hệ thống dùng late data. Có thể cần:

- Chỉ query raw series sau một thời gian **watermark ổn định** nếu SLA cho phép.
- Dùng `query_offset`/delayed evaluation theo phiên bản Prometheus hỗ trợ, có giới hạn rõ.
- Xây lại derived data bằng một workflow backfill chuyên biệt khi business bắt buộc.
- Tách dashboard realtime với report lịch sử được chốt sau khi late data đã ổn định.

### 24.4. Alerting rules không có chức năng “retroactive firing”

Alert `rate(http_requests_total[5m]) > 100` đã được đánh giá tại 12:05 có thể **không firing** vì thiếu sample lúc đó. Khi mẫu muộn với timestamp 12:03 đến vào 12:07, alert engine không quay về 12:05 rồi tạo một notification lịch sử cho người trực.

**Không** biến câu “bật OOO window” thành lời hứa rằng SLO/alert histories sẽ được chữa tự động. Đội vận hành phải quyết định xem cảnh báo cần phản ứng realtime, hay báo cáo có thể chờ late-data settle.

## 25. Clock skew, future samples và hiệu ứng thu hẹp window

Một trong những chẩn đoán quan trọng nhất là **tại sao TSDB.MaxTime khác thời gian đồng hồ hiện tại?**

### Tình huống A — Timestamps bình thường

```text
Clock now      = 12:00
TSDB.MaxTime   ≈ 12:00
Window         = 30m
Cutoff         ≈ 11:30
```

Nguồn đưa mẫu 11:45 muộn 15 phút: theo riêng cutoff, nó nằm trong cửa sổ.

### Tình huống B — Có một source đẩy timestamp tương lai

```text
Clock now      = 12:00
TSDB.MaxTime   = 12:20
Window         = 30m
Cutoff         = 11:50
```

Cùng mẫu 11:45 lúc này **trước cutoff**. Tăng W thành 40m có thể làm nhận lại mẫu nhưng cũng có thể **che lỗi clock/timestamp tương lai**. Hướng xử lý đúng là tìm nguồn tạo future samples, xác minh NTP, đơn vị milliseconds/seconds, UTC/timezone và cơ chế reject future data ở ingestion path.

### Tình huống C — Scrape sau một đợt outage dài

Exporter gửi batch 6 giờ trước; W=30m. Dù thời gian outage là lý do nghiệp vụ hợp lý, batch vẫn không nằm trong OOO window nếu TSDB max đã tiến lên nhờ các sources khác. Đây là lúc phải xem **backfill/import** hoặc remote backend được thiết kế cho historical ingestion, thay vì tăng W không giới hạn.

### Bảng kiểm clock

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Exporter timestamps được tạo ở đâu? | Phát hiện bug chuyển milliseconds/seconds |
| NTP/clock drift có tăng không? | Thời gian có thể đi lùi hoặc vượt tương lai |
| Collector có sửa/giữ timestamp sự kiện không? | Giải thích arrival order và event time |
| Có nhiều replicas với clock lệch không? | Cùng series có samples xen kẽ bất thường |
| Head TSDB MaxTime có bị đẩy xa không? | Cutoff phụ thuộc MaxTime |
| Thời gian lỗi là UTC hay local? | Tránh kiểm tra nhầm vùng thời gian |
| Source khác có nhảy thời gian quá xa? | Một nguồn có thể ảnh hưởng cutoff toàn TSDB |

## 26. Native histograms và exemplars: không quy đồng mọi sample type

Prometheus có thể xử lý:

- **Float samples** từ Gauge/Counter/classic histogram buckets.
- **Native histogram samples** với cấu trúc phân phối trong một sample.
- **Exemplars** gắn thêm nhãn như trace context theo cơ chế riêng.

OOO window giúp giải quyết một phần tình huống sample timestamp sai thứ tự cho các **kiểu sample được engine/version hỗ trợ**. Tuy nhiên, không nên suy:

1. Một float sample có thể ghi đè native histogram sample tại cùng timestamp bằng window.
2. Mọi native histogram schema changes đều merge tương thích.
3. Exemplars tuân thủ **hoàn toàn cùng quy tắc OOO/window** với float samples.
4. Một OOO histogram Counter không ảnh hưởng reset detection.

Hãy đối chiếu **native histogram specification** và version TSDB/remote-write receiver đang dùng, kiểm tra logs/annotations khi query các histogram samples trộn kiểu hoặc chunk overlaps.

### Histogram Counter và `rate`

Khi native histogram samples được ingest không theo thứ tự, việc xác định **counter resets** giữa các mẫu/OOO chunks có thể phức tạp hơn. Đừng giả định timestamp ordering đã được giải quyết thì quantiles/`rate` trở thành chính xác tuyệt đối. Cần test sample type, schema/resolution, window boundaries và kết quả sau compaction.

### Exemplars không nên gắn làm high-cardinality metric labels

Exemplar chứa thông tin trace được xử lý riêng và không làm `trace_id` trở thành một label của mọi time series. Nếu muốn chẩn đoán slow-tail trong Grafana sau late samples, dùng tracing/exemplars phù hợp, **không** thêm raw trace ID vào nhãn metrics để truy cứu lịch sử.

## 27. Kết nối với service discovery, relabeling và data model

Một sample chỉ là OOO đối với **cùng bộ nhãn cuối mà TSDB nhận**. Các labels ở từng bước có thể khác:

```text
Service discovery meta labels
    ↓ target relabeling
Target labels: job, instance, cluster
    ↓ exporter metrics
Metric labels: route, method, status
    ↓ metric_relabel_configs (nếu có)
TSDB final labelset
```

### Ví dụ va chạm series

Trước relabeling:

```text
request_count{instance="pod-a",cluster="prod-eu"} 100
request_count{instance="pod-b",cluster="prod-eu"} 250
```

Sau một cấu hình sai xóa `instance` cho cả hai:

```text
request_count{cluster="prod-eu"} 100
request_count{cluster="prod-eu"} 250
```

Đây không còn là hai series riêng trong TSDB. Samples có thể đan xen, va chạm timestamp hoặc đếm sai dù W có thể chấp nhận một số mẫu đến muộn. **Giải pháp là sửa labels/relabeling**, bảo toàn identity hoặc aggregate có chủ đích bằng PromQL **sau khi ingest**.

### Một quy tắc labels vận hành

Giữ các labels cần để phân biệt **nguồn đo độc lập** tại ingest time (ví dụ cluster/namespace/instance/replica theo topology). Chỉ bỏ bớt dimensions ở **recording rules/queries** khi thật sự muốn tổng hợp, và phải `rate` từng Counter series trước `sum` để xử lý resets độc lập.

### Không tự làm tăng cardinality chỉ để né OOO

Thêm một label `arrival_timestamp` hay `random_id` để mỗi sample trở thành series mới sẽ tránh va chạm nhưng **phá mô hình time series**, tăng cardinality khổng lồ và làm PromQL không còn ý nghĩa. Cần giải quyết nguồn ordering/identity đúng cách, không biến từng sample thành một series riêng.

## 28. Alerting và recording rules theo dõi lỗi ingest

Để giám sát các Prometheus servers đang nhận dữ liệu, cần tách **mẫu bị từ chối** và **mẫu OOO được chấp nhận**. Một mẫu được nhận OOO vẫn đáng quan sát vì nó có chi phí và báo hiệu upstream batching/replay, nhưng không đồng nghĩa dữ liệu đã mất.

### 28.1. Alert khi có mẫu OOO bị từ chối (window 0s)

Ví dụ rule file cho môi trường có cơ chế load rule files; **không tự nạp trong lab** nếu bạn chưa thêm `rule_files` và mount file:

```yaml
groups:
  - name: prometheus-tsdb-ingestion
    interval: 30s
    rules:
      - alert: PrometheusOOOSamplesRejected
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_tsdb_out_of_order_samples_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus từ chối mẫu sai thứ tự"
          description: "Kiểm tra exporter timestamps, relabeling và nguồn ingest."
```

Đây là alert dựa trên counter phù hợp khi **OOO disabled** và metric đó còn được phiên bản server phát. Khi OOO enabled, lỗi bị từ chối **vì quá cũ** được phản ánh qua metric khác, nên không chỉ dựa vào một alert tên OOO để tuyên bố không mất samples.

### 28.2. Alert khi mẫu quá cũ bị từ chối (window >0)

```yaml
groups:
  - name: prometheus-tsdb-too-old
    interval: 30s
    rules:
      - alert: PrometheusTooOldSamplesRejected
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_tsdb_too_old_samples_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus từ chối samples trước OOO cutoff"
          description: "Đo timestamp lag và TSDB.MaxTime; không tăng window mù quáng."
```

**Ngưỡng >0 và `for:2m` chỉ là gợi ý lab/điểm khởi đầu.** Production có thể tạo nhiều samples và phải chọn ngưỡng dựa trên sample loss budget, workload, giờ chạy batch và độ quan trọng dữ liệu. Tránh spam pager vì vài samples không ảnh hưởng, nhưng cũng không giấu tình trạng reject kéo dài.

### 28.3. Alert duplicate timestamp khác value

```yaml
groups:
  - name: prometheus-tsdb-duplicates
    interval: 30s
    rules:
      - alert: PrometheusConflictingDuplicateTimestamp
        expr: |
          sum by (job, instance) (
            increase(
              prometheus_target_scrapes_sample_duplicate_timestamp_total[10m]
            )
          ) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Exporter/scrape phát sample trùng timestamp khác value"
```

Đoạn này theo dõi **duplicate rejects ở scrape path**; nếu xung đột xuất hiện ở remote-write receiver hoặc recording rules, cần metrics/logs tương ứng và **không chỉ** dùng counter target scrape.

### 28.4. Quan sát accepted OOO là tín hiệu vận hành riêng

```promql
sum by (job, instance) (
  increase(
    prometheus_tsdb_head_out_of_order_samples_appended_total[10m]
  )
)
```

Biểu thức này hữu ích cho một dashboard “OOO accepted trong 10 phút”. Nếu giá trị liên tục tăng, cần đo **tỉ lệ dữ liệu đến muộn** và xem collector/retry/queue, ngay cả khi không có samples bị từ chối. Accepted-OOO metric là tín hiệu **khối lượng công việc**, không phải detector trực tiếp cho data loss.

### 28.5. Alert engine cũng phải khỏe

Nếu dùng chính Prometheus để cảnh báo lỗi ingest của nó, cần giám sát **đường cảnh báo**:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

Khi Prometheus đang quá tải vì TSDB/OOO compaction, các alerting rules có thể evaluation trễ. Không dùng “không có active alerts” như bằng chứng chắc chắn pipeline không có lỗi.

### 28.6. Các metrics khác nhau là các tầng khác nhau

| Metric | Theo dõi | Thường hữu ích ở |
| --- | --- | --- |
| `prometheus_tsdb_head_out_of_order_samples_appended_total` | Samples OOO accepted | TSDB head |
| `prometheus_tsdb_out_of_order_samples_total` | OOO rejects khi disabled | TSDB |
| `prometheus_tsdb_out_of_bound_samples_total` | Out-of-bounds rejects khi disabled | TSDB |
| `prometheus_tsdb_too_old_samples_total` | Too-old rejects khi enabled | TSDB |
| `prometheus_tsdb_duplicate_samples_total` | Duplicate samples rejected/dropped | TSDB |
| `prometheus_target_scrapes_sample_out_of_order_total` | OOO rejects trong scrape path | Scrape |
| `prometheus_target_scrapes_sample_duplicate_timestamp_total` | Duplicate timestamp rejects trong scrape | Scrape |
| `prometheus_rule_evaluation_failures_total` | Lỗi đánh giá recording/alerting rules | Rule engine |
| `prometheus_remote_storage_samples_failed_total` | Remote-write sender failures trong phiên bản có metric | Remote-write sender |

Tên, nhãn và semantics có thể thay đổi theo phiên bản; một metric không xuất hiện **không đồng nghĩa giá trị 0**. Đặc biệt, remote-write **sender failure** không nói chính xác receiver đã từ chối vì OOO hay vì network/auth. Phải kiểm tra logs/HTTP status của receiver.

## 29. Kế hoạch rollout window trong production

Một thay đổi TSDB tiếp nhận mẫu quá khứ có thể ảnh hưởng memory, disk I/O, compaction và giá trị historical queries. Nên triển khai như một **thay đổi cấu hình storage**, không phải chỉnh một tham số tùy hứng.

### Trước thay đổi: thu bằng chứng

1. Ghi lại Prometheus version, storage backend, HA replicas, retention, TSDB disk usage.
2. Xác định đường ingest: scrape với explicit timestamps, OTLP receiver, remote write hoặc recording rules.
3. Thu logs có **metric identity, timestamp và loại lỗi** nhưng che secrets/PII.
4. Đo reject counters và accepted-OOO counters hiện tại; phân biệt mẫu bị trùng timestamp.
5. Kiểm tra đồng bộ thời gian của exporters/collectors và có timestamps tương lai không.
6. Lấy phân phối **độ trễ ingestion** từ những nguồn có thể đo đáng tin.
7. Xác định business requirement: cần query lịch sử chính xác đến đâu, chấp nhận độ trễ bao lâu, có cần alert realtime không.
8. Đánh giá capacity: CPU, RAM, disk free, WAL/WBL, compaction, query latency, remote-write queue.

### Trong thay đổi: validate và rollout

Ví dụ file cấu hình đã được review:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 5m
```

Đây là **fragment top-level**; không tạo một khóa `storage` thứ hai trong cùng YAML nếu đã có cấu hình storage khác. Phải hợp nhất đúng schema.

Trên môi trường được phép:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Lệnh áp dụng tùy cách deploy. Với server hỗ trợ config reload:

- SIGHUP đến tiến trình Prometheus theo chính sách vận hành.
- HTTP POST `/-/reload` **chỉ khi** bật `--web.enable-lifecycle` và endpoint được bảo vệ.
- Restart/rollout có kiểm soát qua systemd/Docker Compose/Prometheus Operator khi cần.

**Không bật `--web.enable-lifecycle` công khai để thử nhanh.** Production cần kiểm soát quyền, logging, audit và HA failover; không phải môi trường lab.

### Sau thay đổi: kiểm chứng thực sự

```text
1. Cấu hình mới đã được nạp?
2. Prometheus server vẫn ready và target scrape bình thường?
3. Samples hợp lệ đến muộn nay được accepted?
4. Too-old rejects có xuất hiện theo đúng cutoff?
5. Duplicate timestamp conflicts vẫn được phát hiện?
6. Query raw samples trả đúng timestamps và values?
7. Memory/disk/compaction/query latency có còn trong budget?
8. Recording/alerting rules có đánh giá đúng lịch?
9. HA/remote-write paths có giữ labels/ordering contract?
10. Có phương án rollback nếu head/WBL/CPU vượt budget?
```

### Khi giảm hoặc tắt window

Giảm W về `0s` có thể khiến **những samples đến muộn trong tương lai** bị reject theo policy mới. Nó **không nên được hiểu** là “xóa tất cả OOO samples đã từng nhận”. Dữ liệu đã ingest tiếp tục chịu retention/compaction theo cơ chế TSDB. Cần kiểm chứng query và trạng thái head sau reload; không tự tay xóa WBL/blocks để “hoàn tất rollback”.

### Change log tối thiểu

| Mục cần lưu | Ví dụ |
| --- | --- |
| Lý do | Collector batches thường đến muộn 1–3 phút |
| Window cũ → mới | `0s → 5m` |
| Ingest paths | OTLP receiver từ namespace monitoring |
| Source lag distribution | p95 45s, p99 2m, max spike 4m |
| Metrics xác nhận | accepted OOO, too-old rejects, duplicate conflicts |
| Capacity guardrails | Head memory, TSDB disk free, compaction duration |
| Xác minh tính đúng | Query raw mẫu trước/sau, dashboard historical/SLO |
| Rollback | Revision config, reload/rollout và cảnh báo hậu kiểm |

Các con số chỉ minh họa template change log. Không sao chép ngưỡng mà không đo workload.

## 30. Runbook: mẫu bị từ chối hoặc dashboard thiếu dữ liệu quá khứ

| Triệu chứng | Nguyên nhân khả dĩ | Việc kiểm tra ngay |
| --- | --- | --- |
| Log `out of order sample` trên server OFF | Exporter explicit timestamps đi lùi, batch/replay | Xác định series labelset và timestamps |
| Server ON vẫn báo `too old` | Sample trước `TSDB.MaxTime−W` | Đo lag, MaxTime, future timestamp, giá trị W |
| Hai samples cùng timestamp value khác | Duplicate conflict | Tìm duplicate sources hoặc timestamp bug |
| Samples gửi muộn nhưng không có trong range | Bị reject, query window quá ngắn, chưa ingest | Đọc TSDB counters, raw range selector |
| Accepted OOO tăng nhưng `up=1` | Late ingestion hợp lệ, scrape vẫn khỏe | Quan sát lag/capacity; đừng xem `up` là ingest quality |
| Counter `rate` lịch sử thay đổi | OOO sample được nhận bổ sung | So raw samples và cửa sổ `rate` |
| Recording metric cũ không thay đổi | Rule không backfill lịch sử | Phân biệt raw query vs derived series |
| Alert không firing khi dữ liệu cũ đến | Alert engine đánh giá realtime, không retroactive | Thiết kế delayed/reporting separate |
| Một collector replica gây nhiều OOO | Batching/retries hoặc cùng series từ nhiều replicas | Check instance/replica labels, send order |
| Exporter phát timestamps tương lai | Clock skew hoặc đổi đơn vị ms/s | NTP, library timestamp conversion |
| `honor_timestamps: false` làm hết lỗi nhưng lịch sử sai | Prometheus gán time of scrape | Khôi phục data contract, chọn đúng policy |
| Tăng W làm CPU/RAM/IO tăng | Head OOO chunks/WBL/compaction | TSDB head, disk, replay, query metrics |
| Metric name/labels bị gộp sau relabel | Collision của time-series identity | Xem `target/metric_relabel_configs` |
| Hai recording rules sinh cùng output | Collision trên TSDB | Kiểm tra tên `record`, group timestamps/labels |
| Remote-write sender trả HTTP 400 | Receiver reject OOO/duplicate hoặc lỗi request khác | Receiver logs, payload timestamps, HTTP error |
| Remote-write sender trả 5xx | Receiver quá tải hoặc network/server lỗi | Kiểm tra retry/backoff/queue và resource usage |
| Query_count khác mong đợi | Query time range, sample staleness, timestamp | `metric[W]` qua instant API, `count_over_time` |
| `promtool check config` fail | Sai schema hoặc version không hỗ trợ field | Kiểm tra indent top-level storage và docs version |
| Sau reload W chưa đổi | Container mount/config reload không thành công | API `/status/config`, logs, effective version |
| Duplicate rejects không giảm dù W tăng | Window không cho ghi đè cùng timestamp khác value | Sửa upstream identity/timestamp |
| Too-old rejects tăng sau future timestamp | TSDB.MaxTime bị đẩy lên | Tìm sample timestamp tương lai, sửa nguồn |
| Chỉ một Prometheus HA replica lỗi | Khác config, scrape/receiver routing, clock | So effective config, labels, head/counters mỗi replica |

### Bước 1 — Chọn đúng TSDB bị lỗi

Lỗi có thể xuất hiện ở Prometheus local, remote receiver, backend lưu trữ khác hoặc rule engine. Ghi rõ **hostname/instance/version** và đường ingest, không sửa nhầm Prometheus sender khi receiver mới là nơi reject.

### Bước 2 — Nhận diện bộ nhãn

Đọc logs/metric identity có kiểm soát, xác định `job`, `instance`, `cluster` và các labels metric. Nếu nhiều sources bị relabel thành cùng identity, giải quyết collision trước khi xét window.

### Bước 3 — So timestamps

Ghi:

```text
Sample timestamp của mẫu bị reject
Timestamp lớn nhất của chính series (nếu quan sát được)
Mốc TSDB.MaxTime/cutoff theo server
Arrival time
Cửa sổ W thực tế đã nạp
```

Nếu vượt cutoff, không kỳ vọng window hiện tại cứu mẫu đó. Nếu timestamp trùng nhưng values khác, đây là duplicate conflict, không phải đơn thuần late data.

### Bước 4 — Kiểm tra trạng thái exporter/receiver

```promql
up{job="late-lab"}
```

`up=1` không tự khẳng định mọi samples được ingest. Đọc thêm `prometheus_tsdb_*` counters, metrics scrape rejects, application logs và receiver status. `up=0` lại là lỗi scrape khác cần xử lý.

### Bước 5 — Xác nhận effective config

Trên Prometheus local lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Tìm `storage.tsdb.out_of_order_time_window` trong `data.yaml`, kiểm tra đã reload đúng revision chưa và có lỗi validation không.

### Bước 6 — Query raw samples

```promql
demo_late_value{case="within_window"}[5m]
```

Qua instant API, đọc timestamps trong `data.result[].values`. Với production đổi metric selector cụ thể. Nếu sample cũ không có, so time window, retention, TSDB counters và ingestion logs.

### Bước 7 — Điều tra clock, labels và batching

Kiểm tra source explicit timestamps, NTP, wall-clock jumps, milliseconds/seconds, collector queue ordering, retries và HA duplicate sources. Không tăng W trước khi loại trừ timestamp/identity bug.

### Bước 8 — Theo dõi capacity và tính đúng queries

So accepted OOO samples, too-old rejects, disk free, head memory, WBL replay, compaction, query latency, recording/alerting rule health. Nếu historical queries thay đổi nhưng derived series không đổi, giải thích cho người dùng dashboard/SLO và lên quy trình delayed recomputation khi cần.

### Bước 9 — Chọn biện pháp

| Kết luận | Biện pháp ưu tiên |
| --- | --- |
| Timestamp exporter sai nhưng metric realtime | Bỏ explicit timestamp hoặc cân nhắc `honor_timestamps:false` |
| NTP/timezone/units sai | Sửa clocks/conversion tại nguồn |
| Batch OOO hợp lệ và trong budget | Bật/tune W có giám sát |
| Data >W thường xuyên | Tăng W chỉ sau benchmark, hoặc chọn ingestion/backfill phù hợp |
| Duplicate timestamp khác value | Sửa collision/dedup, không mở W |
| Relabel đè identity | Sửa relabeling/labels |
| OOO accepted làm tải TSDB tăng mạnh | Tối ưu batching/order upstream và capacity/rollout |
| Recording/alert sai vì late data | Thiết kế delayed evaluation/reporting semantics |

### Bước 10 — Lưu regression test

Mỗi root cause nên có test chứng minh:

- Sample hợp lệ tại timestamp mới nhất được nhận.
- Sample lùi trong W được nhận.
- Sample trước cutoff bị từ chối.
- Duplicate timestamp khác value bị từ chối.
- Tên metric/labels không va chạm sau relabel.
- Historical query có dữ liệu muộn được nhận nhưng recording rule không bị suy là tự backfill.

Đừng kết thúc incident chỉ vì số dòng log OOO giảm; xác minh **tính đúng dữ liệu và các nguồn lỗi còn lại**.

## 31. Các phép tính và thí nghiệm tư duy trước khi vận hành

### 31.1. Tính cutoff không phụ thuộc arrival time

Giả sử:

```text
TSDB.MaxTime = 2026-12-06 10:00:00 UTC
W = 15m
cutoff = 2026-12-06 09:45:00 UTC
```

Một sample đến server lúc **10:10 UTC**, nhưng có timestamp 09:50 UTC. Nếu chỉ xét điều kiện window, timestamp **09:50 ≥ 09:45**, tức **nằm trong window**. Dù arrival lag của sample là 20 phút, nó vẫn có thể phù hợp với cutoff hiện tại vì bài toán dùng **TSDB.MaxTime**, không phải arrival time.

**Giới hạn ví dụ:** nếu từ 10:00 tới 10:10 TSDB tiếp tục ingest nhiều samples mới thì `TSDB.MaxTime` đã tiến lên; cutoff lúc append mẫu có thể khác. Chúng ta chỉ giả định `TSDB.MaxTime` cố định tại 10:00 để giải thích công thức, **không** khẳng định đó là diễn biến thật của server sau 10 phút.

### 31.2. Hai series khác nhau có timestamp đảo thứ tự giữa chúng

```text
service_latency_seconds{instance="a"} 0.1 @ 10:00:30
service_latency_seconds{instance="b"} 0.2 @ 10:00:15
```

Không phải lỗi OOO chỉ vì sample của b có timestamp nhỏ hơn sample của a: chúng có **hai labelsets khác nhau**. Lỗi chỉ nảy sinh nếu sự tương tác với global time/head bounds hoặc **cùng series** vi phạm chính sách timestamp. Nếu server đã có TSDB.MaxTime rất xa, một series mới mang timestamp quá cũ cũng có thể gặp out-of-bounds/too-old, dù bản thân nó chưa có sample trước đó.

### 31.3. Chấp nhận OOO không có nghĩa sample được đặt cuối chuỗi thời gian

```text
Arrival order:
  10:00:00 value=100
  10:00:30 value=130
  10:00:15 value=115  <- arrives last

Timeline when queried:
  10:00:00 value=100
  10:00:15 value=115
  10:00:30 value=130
```

PromQL range queries đọc theo **timestamp**, không theo thứ tự nhận dữ liệu. Với một Gauge, các values có thể tăng/giảm bất kỳ; với Counter, cần `rate` xử lý resets nếu có.

### 31.4. Cửa sổ đủ lớn nhưng duplicate vẫn bị từ chối

```text
{job="api"} @10:00:30 value=100
{job="api"} @10:00:30 value=200
```

Dù W là 5 phút hay 5 giờ, hai values tại cùng series/timestamp là mâu thuẫn. Không dùng việc tăng W làm cơ chế overwrite/dedup.

### 31.5. Giảm window có làm mất điểm đã nhận không?

Sample late được ingest hợp lệ khi W=30m rồi cấu hình W được giảm xuống 5m. Thay đổi này ảnh hưởng **điều kiện nhận samples trong tương lai**, không tự có nghĩa các điểm đã ghi bị xóa ngay. Các điểm đã lưu vẫn phụ thuộc TSDB compaction/retention và các tác vụ quản trị storage.

### 31.6. Giá trị OOO lag có thể âm

Nếu `t_sample > t_arrival`, phép tính `arrival−sample` âm — có thể do clock lệch hoặc source phát dữ liệu tương lai. Không đưa những samples này vào histogram “batch delay” rồi kết luận pipeline siêu nhanh; xử lý clock/future samples riêng.

## 32. Thiết kế dashboard giám sát độ khỏe ingestion

Một dashboard TSDB nên phản ánh **khả năng nhận dữ liệu**, **độ trễ hợp lệ** và **chi phí storage**. Những bảng sau là gợi ý; không phải tất cả metrics đều có ở mọi phiên bản/kiến trúc.

| Panel | Truy vấn/cơ sở | Ý nghĩa |
| --- | --- | --- |
| Incoming scrapes | `up`, `scrape_samples_scraped`, `scrape_duration_seconds` | Scrape health và số mẫu exporter đưa ra |
| Accepted OOO rate | `rate(prometheus_tsdb_head_out_of_order_samples_appended_total[5m])` | Mẫu OOO chấp nhận/giây |
| Rejected OOO rate | `rate(prometheus_tsdb_out_of_order_samples_total[5m])` | Mẫu OOO bị từ chối khi support tắt |
| Too-old rate | `rate(prometheus_tsdb_too_old_samples_total[5m])` | Mẫu bị từ chối ngoài configured cutoff |
| Duplicate rate | `rate(prometheus_tsdb_duplicate_samples_total[5m])` | Duplicate rejects/drops |
| Scrape duplicate/reject | `prometheus_target_scrapes_sample_*` | Lỗi ở scrape path |
| Head series | `prometheus_tsdb_head_series` | Số series trong head; bối cảnh cardinality |
| Ingest samples/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Thông lượng append |
| WAL/WBL replay | Chỉ số replay/version-specific và logs | Tác động độ bền/khởi động |
| Disk capacity | Metrics filesystem của node/container | Chống đầy disk vì blocks/logs |
| Rule health | `prometheus_rule_evaluation_failures_total` | Derived outputs/alerts có bị lỗi |
| Query latency | Engine/query HTTP metrics và user-facing dashboards | OOO có làm query chậm không |

### Chú ý labels khi so các Prometheus HA replicas

Dashboard nên giữ các nhãn `cluster`/`instance` hoặc external labels phù hợp để **không cộng trùng** lỗi từ nhiều replicas vốn scrape cùng dữ liệu. Nếu muốn chỉ xem **tổng workload của cụm**, hãy định nghĩa rõ liệu cộng hai TSDB replicas có đang nhân đôi số samples vì HA, hay là mỗi replica xử lý nửa nguồn.

### Đặt ngưỡng theo baseline

Ví dụ 20 OOO samples trong 10 phút có thể không đáng báo pager nếu hệ thống ingest hàng triệu samples/giây và toàn bộ đều được nhận. Ngược lại 20 too-old rejects có thể nghiêm trọng nếu chúng đại diện cho **mọi quan sát** của một dịch vụ quan trọng. Vì vậy:

1. Đặt threshold trên số rejects theo khoảng thời gian và **tỉ lệ** so với throughput phù hợp.
2. Xác định sources/teams liên quan thay vì chỉ alert toàn bộ TSDB.
3. Duy trì ít nhất một signal riêng cho **accepted OOO** để đo xu hướng chi phí.
4. Kết hợp alerts scrape-target-missing/metric-presence để không che biến mất hoàn toàn của nguồn dữ liệu.

### Biểu thức “không có lỗi” không đủ để xác nhận toàn bộ hệ thống khỏe

`increase(prometheus_tsdb_too_old_samples_total[10m])==0` có thể biểu thị không có rejects **được metric ghi nhận** trong cửa sổ, nhưng nếu self-scrape chết, metric biến mất hoặc Counter chưa có đủ samples, biểu thức có thể trả **vector rỗng**. Alerting/dashboard phải phân biệt **zero** với **No data**.

## 33. Bài tập thực hành và đáp án

### Bài 1 — Định nghĩa OOO

Series `temp{sensor="a"}` đã có sample lúc 12:00:30. Một sample mới đến có timestamp 12:00:15. Vì sao gọi là OOO?

**Đáp án:** vì **timestamp của sample mới nhỏ hơn timestamp mới nhất đã ghi của cùng labelset**. Giờ nhận dữ liệu không thay sự thật rằng sample thuộc thời điểm lịch sử sớm hơn.

### Bài 2 — Mặc định window

Nếu không cấu hình `storage.tsdb.out_of_order_time_window`, mặc định là 30m hay 0s?

**Đáp án:** **0s** theo tài liệu cấu hình Prometheus upstream, tức không mở cửa sổ nhận OOO theo chính sách này.

### Bài 3 — Cú pháp cấu hình

Viết YAML top-level cho phép nhận OOO trong 30 phút.

**Đáp án:**

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Không đặt trường này dưới `scrape_configs`.

### Bài 4 — Công thức cutoff

TSDB.MaxTime là 12:00:00, W=30 phút. Cutoff là thời điểm nào?

**Đáp án:** **11:30:00**; riêng điều kiện window là `t_sample >= 11:30:00`.

### Bài 5 — Mẫu ngay tại biên

Với cutoff 11:30:00, mẫu có timestamp đúng 11:30:00 có nằm trong window không?

**Đáp án:** **có** theo phép so sánh `>=`, nhưng vẫn cần không có duplicate conflict và phải thỏa các điều kiện ingestion khác.

### Bài 6 — Mẫu sớm hơn biên một giây

Với cutoff 11:30:00, mẫu 11:29:59 được nhận vì chỉ chênh một giây không?

**Đáp án:** **không** theo chính sách window: 11:29:59 nhỏ hơn cutoff. Không có “dung sai tự động một giây” được bảo đảm.

### Bài 7 — Arrival time khác cutoff

TSDB.MaxTime vẫn là 12:00, W=30m. Một sample đến server lúc 12:10, mang timestamp 11:40. Theo riêng điều kiện window, có phù hợp không?

**Đáp án:** **có**, vì 11:40 nằm sau cutoff 11:30. Điều kiện kiểm tra là TSDB MaxTime giả định vẫn 12:00; không dùng `arrival_time−30m`.

### Bài 8 — Future timestamp

Đồng hồ là 12:00 nhưng một sample đã làm TSDB.MaxTime đạt 12:20. Với W=30m, mẫu timestamp 11:45 có nằm trong window không?

**Đáp án:** **không**. Cutoff 12:20−30m=11:50, còn 11:45 trước cutoff. Phải tìm nguồn phát timestamp tương lai, không chỉ tăng W.

### Bài 9 — Hai series có timestamp bằng nhau

Hai sample `req{instance="a"}` và `req{instance="b"}` đều mang timestamp 12:00:00, values khác nhau. Có phải duplicate timestamp conflict?

**Đáp án:** **không** vì labelsets khác. Collision chỉ xảy ra khi chúng trở thành **cùng metric name + labels** sau ingestion/relabeling.

### Bài 10 — Cùng labelset, timestamp trùng, value khác

`req{instance="a"} 100 @12:00:00` đã được ghi. Một sample `req{instance="a"} 200 @12:00:00` đến, W=5m. Có thể ghi đè không?

**Đáp án:** **không**. Đây là duplicate timestamp conflict. Window cho phép **mẫu cũ có timestamp khác**, không cung cấp cơ chế overwrite value tại cùng timestamp.

### Bài 11 — Trùng timestamp, value giống

Nếu gửi lại cùng labelset, cùng timestamp, cùng value thì TSDB sẽ tạo hai samples ở cùng timestamp chứ?

**Đáp án:** không nên giả định vậy. Tùy ingest path/version, nó có thể được coi là idempotent/no-op hoặc bị bỏ; không có semantics “hai điểm giống nhau cùng timestamp” để một time series lưu cả hai như hai events riêng.

### Bài 12 — `honor_timestamps: false`

Một exporter realtime phát explicit timestamps lỗi. Thay `honor_timestamps:false` có ý nghĩa gì?

**Đáp án:** trên **scrape path**, Prometheus bỏ qua explicit timestamps và gắn thời điểm scrape. Có thể hợp lý khi metric phản ánh trạng thái hiện tại, nhưng làm mất event-time semantics nếu nguồn đang phát historical measurements.

### Bài 13 — Remote write

Một Prometheus sender nhận HTTP 400 `out of order` từ remote receiver. Thay window ở **sender TSDB** có chắc sửa được không?

**Đáp án:** **không**. Cần xác định **receiver** nào reject samples và contract của backend đó. Sender window không tự áp dụng cho receiver khác.

### Bài 14 — Batch đến ngược

Batch A có timestamps 12:00:00..12:00:20; batch B 12:00:30..12:00:50. B đến trước A; cùng series và không có duplicate. Window có thể hữu ích không?

**Đáp án:** **có**, nếu các samples A nằm trong configured cutoff và receiver hỗ trợ. Đây là use case late-but-valid, khác với clock bug hoặc duplicate conflicts.

### Bài 15 — WAL và WBL

Vì sao không nên xóa `wbl/` để “chữa” warning OOO?

**Đáp án:** WBL là thành phần log/durability cho dữ liệu OOO ở những triển khai hỗ trợ; xóa thủ công có thể phá phục hồi dữ liệu và gây mất samples. Phải sửa nguồn dữ liệu/cấu hình, theo quy trình backup/recovery đúng phiên bản.

### Bài 16 — OOO có làm query_range cũ đổi không?

Một sample cũ vừa được ingest thành công. Query lịch sử chạy lại có thể khác trước không?

**Đáp án:** **có**. Query đọc samples theo timestamp nên dữ liệu muộn có thể thay đổi range results, `rate` và derived calculations **khi được query lại**.

### Bài 17 — Recording rule trước đó

Recording rule tạo sample p95 lúc 12:05. Lúc 12:07 một sample raw với timestamp 12:03 được bổ sung. Sample recorded p95 tại 12:05 có tự động được ghi đè không?

**Đáp án:** **không**. Recording rules chạy theo lịch và không tự tính lại toàn bộ quá khứ khi raw data đến muộn. Cần giải pháp delayed evaluation/reporting/backfill riêng nếu business yêu cầu.

### Bài 18 — Alert realtime

Một threshold alert tại 12:05 không firing vì thiếu dữ liệu. Một sample quá khứ đến lúc 12:07. Prometheus có tự gửi notification retroactive cho 12:05 không?

**Đáp án:** **không**. Alerting rules không chạy lại các timestamps lịch sử để gửi thông báo bù. OOO window là ingestion policy, không phải “retroactive alert engine”.

### Bài 19 — `query_range` có `step=1s`

Exporter scrape 10 giây một lần. `query_range` với step 1 giây trả 100 points cho một series. Có nghĩa TSDB đã ingest 100 raw samples không?

**Đáp án:** **không**. Range query đánh giá expression tại nhiều mốc và có thể lặp lại cùng sample. Dùng **instant query với range-vector selector `metric[W]`** hoặc `count_over_time(metric[W])` để quan sát số raw samples trong cửa sổ.

### Bài 20 — Xem timestamp raw samples

Muốn xem những mẫu Gauge gốc trong 5 phút, dùng biểu thức nào trên `/api/v1/query`?

**Đáp án:**

```promql
demo_late_value{case="within_window"}[5m]
```

API có thể trả `resultType="matrix"` và `data.result[].values` chứa timestamps/values của samples trong range.

### Bài 21 — Sample timestamp unit

Trong exposition cổ điển, timestamp `1765000000000` mang đơn vị gì? Trong JSON API Prometheus, timestamp có thể được biểu diễn như thế nào?

**Đáp án:** timestamp exposition là **Unix milliseconds**; API/PromQL biểu diễn thời gian bằng **Unix seconds** (có thể có phần thập phân).

### Bài 22 — Lab hai Prometheus

Tại sao lab dùng hai exporters thay vì một exporter đếm `scrape_round` chung cho cả hai Prometheus?

**Đáp án:** nếu dùng chung exporter, mỗi scrape từ server nào cũng tăng cùng counter round; hai servers sẽ nhận **những rounds khác nhau**, không còn so sánh cùng kịch bản. Hai processes tách biệt giúp so cấu hình 0s/5m có ý nghĩa hơn.

### Bài 23 — Đọc TSDB counters

Một Prometheus có accepted-OOO counter tăng nhưng rejected-OOO counter không tăng. Có chắc là không có mẫu đến muộn không?

**Đáp án:** **không**. Dữ liệu đến muộn **đã được chấp nhận** có thể làm counter accepted tăng mà không làm reject tăng. Phải giám sát cả hai.

### Bài 24 — Too old khi window bật

W=5m và dữ liệu hợp lệ liên tục đến muộn 11m. Cứ tăng W thành 12m là đủ để giải quyết mọi vấn đề?

**Đáp án:** **không**. Cutoff tính từ TSDB.MaxTime, có thể có future timestamps; ngoài ra cần benchmark head memory, WBL, compaction/query costs, data contract và tính đúng của recording/alerting histories. Có thể cần backfill/remote backend phù hợp.

### Bài 25 — Retention

TSDB còn dữ liệu 7 ngày trước; W=5m. Có thể ghi thêm mẫu mới với timestamp 7 ngày trước chỉ vì retention còn giữ dữ liệu không?

**Đáp án:** **không**. Retention quyết định thời gian giữ data đã lưu, còn OOO window quyết định liệu một sample **mới đến** có được append với timestamp cũ hay không.

### Bài 26 — Nhãn động để né conflict

Một người đề nghị thêm `arrival_timestamp` làm label cho mỗi sample để không bao giờ cùng series. Có nên làm không?

**Đáp án:** **không**. Nó biến gần như mọi sample thành một time series riêng, tạo cardinality khổng lồ và làm hỏng ý nghĩa truy vấn. Phải sửa ordering/labels ở nguồn.

### Bài 27 — Metric `prometheus_tsdb_too_old_samples_total`

Khi nào metric này đặc biệt hữu ích?

**Đáp án:** khi **OOO window đã bật** mà samples vẫn trước cutoff và bị từ chối. Với window tắt, các lỗi có thể đi vào counters out-of-order hoặc out-of-bounds thay vì too-old.

### Bài 28 — `promtool check config` PASS

Sau khi validation PASS và reload, có thể tuyên bố late data đã được nhận đúng chưa?

**Đáp án:** chưa. Còn phải xác minh effective config `/api/v1/status/config`, accepted/rejected counters, raw samples theo timestamps, logs và tác động tài nguyên. `promtool` kiểm tra cấu trúc/cú pháp, không chứng minh business semantics của data.

### Bài 29 — So hai Prometheus HA replicas

Replica A có W=30m, replica B có W=0s; cả hai scrape cùng một source phát OOO. Dữ liệu hai replicas có thể khác nhau không?

**Đáp án:** **có**. A có thể ingest các late samples mà B từ chối, khiến query/alerts và remote write khác nhau. Với HA cần quản lý cấu hình đồng nhất hoặc ghi rõ lý do khác biệt, và kiểm tra dedup của backend.

### Bài 30 — Lựa chọn biện pháp tối ưu

Lỗi OOO bắt nguồn từ một bug Java exporter dùng `System.currentTimeMillis()/1000` nhưng lại ghi giá trị này vào text exposition **nơi Prometheus kỳ vọng milliseconds**. Cách ưu tiên?

**Đáp án:** sửa **đơn vị timestamp tại exporter**, hoặc bỏ explicit timestamp nếu dữ liệu là realtime. Bật window không chữa bug timestamp unit; lỗi này có thể đưa sample về thời điểm 1970 hoặc tạo thời gian sai hoàn toàn.

## 34. Checklist cấu hình, quan sát và bảo vệ TSDB

### A. Thời gian và danh tính chuỗi

- [ ] Xác định chính xác **metric name + bộ labels cuối** của series gặp lỗi; không nhầm hai targets có labels khác nhau thành một chuỗi.
- [ ] Phân biệt **sample timestamp**, arrival time, latest timestamp cùng series và **TSDB.MaxTime**.
- [ ] Xác nhận exposition timestamp **Unix milliseconds** và Prometheus API timestamp **Unix seconds**.
- [ ] Hiểu OOO là mẫu có timestamp nhỏ hơn sample mới nhất đã ghi **cho cùng series**, không chỉ đến server muộn.
- [ ] Không nhầm samples cùng timestamp **ở hai labelsets khác nhau** với duplicate conflict.
- [ ] Không xem sample cùng timestamp **khác value** là một bản sửa lịch sử được phép overwrite.
- [ ] Biết khi W>0, ngưỡng `t_sample >= TSDB.MaxTime−W` vẫn phải đáp ứng các validation khác.
- [ ] Biết W mặc định `0s`, không mặc định `30m`.
- [ ] Kiểm tra future-dated samples, đồng bộ NTP, timezone và bug đổi milliseconds/seconds.
- [ ] Phân biệt out-of-order, out-of-bounds, too-old và duplicate timestamp khi đọc metrics/logs.

### B. Upstream và đường ingest

- [ ] Xác định scrape với explicit timestamps, OTLP receiver hay remote-write receiver là nơi sample được append.
- [ ] Nếu exporter dùng explicit timestamps mà metric là realtime, cân nhắc bỏ timestamps hoặc `honor_timestamps:false` đúng phạm vi.
- [ ] Không dùng `honor_timestamps:false` khi bắt buộc bảo toàn event time của lịch sử.
- [ ] Kiểm tra collector batching, reorder, retry, parallel senders và HA replica labels.
- [ ] Kiểm tra duplicate scrape targets, target/metric relabeling và recording rules sinh cùng labelset.
- [ ] Không thêm arrival timestamp hoặc request ID làm nhãn chỉ để né OOO; tránh bùng nổ cardinality.
- [ ] Không điều chỉnh window của sender rồi giả định remote receiver cũng thay đổi policy.
- [ ] Sửa lỗi clock, timestamp conversion, labels collision và duplicate conflict **trước khi tăng W**.

### C. Storage và rollout

- [ ] Đặt cấu hình `storage.tsdb.out_of_order_time_window` dưới **top-level storage**.
- [ ] Chọn W theo phân phối độ trễ **hợp lệ**, có cân nhắc `TSDB.MaxTime` khác wall clock.
- [ ] Kiểm tra `promtool check config` trên đúng version/image và effective config trong `/api/v1/status/config`.
- [ ] Tài liệu hóa cách reload/rollout, yêu cầu quyền và phương án rollback an toàn.
- [ ] Biết OOO window **không đổi retention** và không tự backfill dữ liệu nhiều ngày.
- [ ] Đã đánh giá head-memory, WBL/WAL, disk, compaction, replay, query latency và quota.
- [ ] Không xóa WAL/WBL/TSDB blocks để “khắc phục” thông báo OOO.
- [ ] Đảm bảo chính sách ở các Prometheus HA replicas phù hợp topology, ownership và query/dedup semantics.

### D. Giám sát và query correctness

- [ ] Theo dõi `prometheus_tsdb_head_out_of_order_samples_appended_total` cho mẫu **được nhận**.
- [ ] Theo dõi `prometheus_tsdb_too_old_samples_total` cho mẫu ngoài cutoff khi enabled.
- [ ] Theo dõi `prometheus_tsdb_out_of_order_samples_total` và `prometheus_tsdb_out_of_bound_samples_total` khi disabled.
- [ ] Theo dõi `prometheus_tsdb_duplicate_samples_total` và counters duplicate tại scrape path.
- [ ] Phân biệt **metric missing** với counter thực bằng 0 hoặc `increase` chưa đủ mẫu.
- [ ] Kiểm tra `up`, target inventory, exporter logs và receiver HTTP errors ngoài TSDB metrics.
- [ ] Dùng instant query với `metric[5m]` khi cần xem **raw sample timestamps**, không coi tất cả points của `query_range` là samples đã ingest.
- [ ] Hiểu raw query lịch sử có thể đổi khi late samples được nhận.
- [ ] Hiểu recording rules **không tự recompute lịch sử** và alerting rules **không retroactively fire**.
- [ ] Có chính sách delayed evaluation/reporting nếu cần chốt SLO/TSDB history sau khi late data ổn định.
- [ ] Với native histograms, test schema/counter-reset/OOO semantics đúng phiên bản và không quy đồng với exemplars.
- [ ] Có regression tests/alert rules cho rejects, accepted OOO, rule evaluation health và disk usage.

### E. Kiểm thử lab 0s so với 5m

- [ ] Dùng hai TSDB volumes và hai exporter processes **riêng biệt**.
- [ ] Để `honor_timestamps:true` và không gọi trực tiếp exporter làm lệch `scrape_round`.
- [ ] Quan sát sample in-order round 1 được nhận ở hai servers.
- [ ] Quan sát sample OOO lùi 20s được nhận **ở server ON** và bị từ chối **ở OFF**, trong điều kiện window còn hiệu lực.
- [ ] Quan sát sample quá cũ và duplicate-timestamp khác value vẫn bị từ chối khi W=5m.
- [ ] So **accepted/rejected counters**, labels và raw samples theo timestamps; không dựa duy nhất vào `up` hoặc log warning.
- [ ] Không so exact sample timestamps của hai exporters như thể hai scrapers đồng bộ tuyệt đối.
- [ ] Nhớ rằng sau hơn 5 phút, samples đầu không còn nằm trong range selector `[5m]`.
- [ ] Không dùng volume/endpoint production để thử dữ liệu có timestamp giả.

## 35. Kết thúc lab, tài liệu tham khảo và kết luận

### Dừng containers nhưng giữ dữ liệu để đối chiếu

Trong thư mục `prometheus-ooo-window-lab`:

```bash
docker compose down
```

Lệnh trên dừng và xóa containers/network của Compose project, **giữ named volumes theo mặc định**. Vì thế, khi khởi động lại exporters, `scrape_round` trong process có thể quay về 1 nhưng các samples và labels cũ vẫn nằm trong TSDB volumes; bạn **không** có một thí nghiệm từ trạng thái sạch. Để chạy lại từ đầu với môi trường độc lập, hãy dùng **Compose project/volumes mới**, xử lý cổng host nếu có xung đột, hoặc theo chính sách cleanup chỉ những named volumes của **lab đã xác minh rõ**. Không bao giờ dùng `docker compose down --volumes` với dữ liệu production hoặc project chưa xác định ownership.

### Thẻ ghi nhớ các trường hợp

| Tình huống | Kết luận |
| --- | --- |
| Cấu hình mặc định không khai báo W | `out_of_order_time_window = 0s` |
| Bật W=5m | Cho phép một số OOO/out-of-bounds samples **trong cutoff** |
| Cutoff | `t_sample >= TSDB.MaxTime − W` |
| Sample cũ hơn cutoff | Bị từ chối quá cũ theo semantics OOO enabled |
| Same timestamp + different value, same series | Xung đột duplicate; window không overwrite |
| Hai samples cùng timestamp khác labels | Hai series; không phải duplicate conflict chỉ vì đồng thời |
| Exporter timestamps sai đơn vị | Sửa timestamps ở nguồn hoặc bỏ nếu không cần event time |
| Collector batch/retry đảo thứ tự | Cân nhắc window sau khi xác minh dữ liệu hợp lệ |
| Future timestamp đẩy TSDB.MaxTime lên | Có thể làm cutoff dịch và rejects tăng |
| Scrape `honor_timestamps:false` | Dùng thời gian scrape, không bảo toàn event time gốc |
| Accepted OOO tăng | Mẫu đến muộn đã được ingest; chưa có nghĩa dữ liệu bị mất |
| Too-old/duplicate rejects tăng | Mẫu bị từ chối; cần root-cause investigation |
| Raw historical query đổi | Late data có thể ảnh hưởng dữ liệu lịch sử |
| Recording rule đã ghi trước đó | Không tự backfill/recompute timestamps cũ |
| Alerting rule đã đánh giá trước đó | Không tạo notification retroactive |
| Retention 15 ngày và W=5m | Không đồng nghĩa được append tùy ý mẫu 15 ngày trước |
| W tăng rất lớn | Phải benchmark memory/disk/WBL/compaction, không coi là miễn phí |

### Tài liệu chính thức để đối chiếu phiên bản

- **Prometheus Configuration — `storage.tsdb.out_of_order_time_window`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus — Using Prometheus as an OpenTelemetry backend:** https://prometheus.io/docs/guides/opentelemetry/
- **Prometheus Storage:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Data Model:** https://prometheus.io/docs/concepts/data_model/
- **PromQL Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL Functions: `rate`, `increase`, `timestamp`, `count_over_time`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus HTTP API — query, query_range, status/config:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Native Histogram specification:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **PromLabs — Understanding duplicate and out-of-order timestamp errors:** https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/

Hệ sinh thái Prometheus, OTLP, remote write, native histograms và TSDB tiếp tục thay đổi giữa các bản phát hành. Không suy rằng mọi metric self-monitoring, group fields, histogram support hay file layout đều giống nhau trên mọi version/backend. Luôn kiểm tra **Prometheus đang vận hành**, effective config, logs/metrics thực và hỗ trợ receiver trước khi áp dụng một hướng dẫn từ tài liệu `latest`.

**Kết luận:** Prometheus TSDB tối ưu cho dữ liệu ghi theo timestamp tăng dần. Khi telemetry hợp lệ đến muộn do batch, retry hoặc nhiều collectors, `storage.tsdb.out_of_order_time_window` cho phép chấp nhận một phần samples sai thứ tự trong ngưỡng tính từ **TSDB.MaxTime**, đồng thời giữ nguyên **timestamp sự kiện**, không chuyển sang thời điểm server nhận. Cấu hình này không phải quyền ghi đè sample cùng timestamp khác value, không sửa nhãn bị gộp sai, không tự tăng retention, không backfill recording rules và không phát alert lịch sử. Để triển khai an toàn cần xác minh **nguồn và bộ nhãn**, công thức cutoff, timestamp/clock, accepted-OOO và rejects, đo chi phí head/WBL/compaction, kiểm chứng PromQL trên samples gốc và có phương án rollback. Chỉ khi phân biệt rõ **dữ liệu hợp lệ đến muộn**, **dữ liệu quá cũ** và **dữ liệu thực sự mâu thuẫn**, Prometheus mới vừa bảo toàn lịch sử đáng tin vừa tránh che dấu các sự cố ingest trong hệ thống observability.
