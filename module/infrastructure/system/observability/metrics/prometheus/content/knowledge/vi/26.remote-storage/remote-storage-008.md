# Tương thích giao thức Remote Write, native histogram và metadata

Một Prometheus đang scrape metrics của API thanh toán, ghi vào TSDB local và gửi tới kho dài hạn qua **Remote Write**. Dashboard Grafana đọc dữ liệu dài hạn để tính SLO 30 ngày. Sau khi chuyển từ classic histogram sang native histogram, p95 tại Prometheus local vẫn hiển thị nhưng p95 của remote backend lại trống. Một nhóm khác thấy giá trị Counter đã được chuyển đi nhưng backend không hiển thị TYPE, HELP hoặc UNIT của metric. Đó không nhất thiết là lỗi network: **giao thức Remote Write, định dạng Protobuf, hỗ trợ histogram, chính sách metadata và năng lực receiver có thể khác nhau**.

Bài học thuộc chương **Lưu trữ từ xa** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó nối data model, scrape, relabeling, PromQL, recording/alerting rules, TSDB và Grafana với hợp đồng trao đổi samples. Trọng tâm là **khả năng tương thích giữa sender và receiver**, chứ không chỉ điền một URL <code>remote_write</code> rồi coi dữ liệu đã đồng bộ.

> **Phạm vi phiên bản:** theo tài liệu Prometheus kiểm tra vào tháng 12/2026, đặc tả Remote Write 1.0 được xuất bản tháng 4/2023, còn bản Remote Write 2.0 **2.0-rc.7 (tháng 10/2026)** vẫn được đánh dấu **experimental**. Tùy Prometheus và remote backend đang chạy, khả năng tương thích có thể khác nhau. Luôn chốt phiên bản sender, receiver, Protobuf message, compression và feature flags trong một biên bản thử nghiệm trước khi thay đổi production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Remote Write** với scrape, remote read, federation, OTLP và snapshot TSDB.
2. Giải thích yêu cầu cơ bản của Remote Write 1.0: **HTTP POST + Protobuf + Snappy block**, headers và timestamps.
3. So sánh <code>prometheus.WriteRequest</code> với <code>io.prometheus.write.v2.Request</code> mà không nhầm version HTTP header với Protobuf schema.
4. Nêu rõ tính tương thích và trạng thái experimental của đặc tả Remote Write 2.0 hiện hành.
5. Hiểu native histogram và NHCB, khác classic histogram, cùng các cổng bật/tắt từ scrape đến sender/receiver/query.
6. Phân biệt **metric metadata** (TYPE, HELP, UNIT) với labels/samples, kể cả trường hợp v1 metadata được gửi qua cơ chế riêng.
7. Nắm khả năng v2 gửi metadata, native histogram và start timestamp trong message; hiểu tại sao việc có field không bảo đảm receiver bảo toàn nó.
8. Đọc response headers <code>X-Prometheus-Remote-Write-*-Written</code> để phát hiện receiver giả thành công nhưng thực chất bỏ dữ liệu.
9. Thiết kế tương thích ngược và quy trình chuyển v1 → v2 theo ma trận năng lực thay vì đoán từ HTTP 200.
10. Hiểu retries, partial writes, 4xx/5xx, asynchronous 202, queues/WAL và nguy cơ mất dữ liệu.
11. Cấu hình <code>remote_write</code>, <code>protobuf_message</code>, <code>send_native_histograms</code>, <code>metadata_config</code> có điều kiện theo phiên bản.
12. Lập lab kiểm thử an toàn với Counter, classic histogram, native histogram, exemplars và metadata, gồm cả readback remote.
13. Giám sát queue lag, dropped/failed/retried samples và phát hiện sự khác biệt local–remote.
14. Soạn checklist upgrade/rollback, bảo vệ thông tin xác thực, external labels và chi phí cardinality.

## 2. Remote Write nằm ở đâu trong kiến trúc?

~~~mermaid
flowchart LR
    APP["App / exporter"] -->|"/metrics, scrape"| P["Prometheus<br/>TSDB local + WAL"]
    P -->|remote_write| Q["Queue / shards<br/>Protobuf + compression"]
    Q -->|HTTP POST| R["Remote Write receiver<br/>long-term backend"]
    R --> B["Storage / query API"]
    B --> G["Grafana long-term"]
    P -->|PromQL| L["Grafana local / alerts"]
~~~

Các bước có hợp đồng khác nhau:

| Đường dữ liệu | Bên khởi xướng | Dạng dữ liệu | Mục đích |
|---|---|---|---|
| Scrape <code>/metrics</code> | Prometheus → exporter | Text/OpenMetrics/Protobuf theo negotiation | Lấy metrics về TSDB |
| Remote Write | Prometheus hoặc agent → receiver | HTTP POST, Protobuf nén | **Chuyển samples và thông tin liên quan** tới nơi nhận |
| Remote Read | Prometheus → remote reader | API remote read riêng | Đọc raw series từ backend |
| Query API | Grafana/client → Prometheus/backend | HTTP/JSON PromQL | Trả kết quả truy vấn |
| Federation <code>/federate</code> | Một Prometheus khác → endpoint federation | Metric exposition | Thu một tập series được chọn |
| OTLP | OTel Collector → OTLP receiver | Giao thức OTLP riêng | Nhận telemetry, không phải payload PRW |
| Snapshot | Quản trị viên → TSDB admin API | Bản sao local TSDB | Backup, không phải live streaming |

**Remote Write không biến mỗi sample thành một HTTP request độc lập.** Sender thường batch samples, đọc WAL, chia queue/shard rồi gửi tới endpoint. Cũng không nên xem Remote Write là truy vấn PromQL: **raw samples/histograms được chuyển đi**, còn recorded metrics đã được tạo bởi recording rules là những series riêng.

## 3. Thuật ngữ và hợp đồng cần thống nhất

| Thuật ngữ | Ý nghĩa chính xác trong bài |
|---|---|
| **Sender** | Tiến trình tạo/gửi Remote Write requests |
| **Receiver** | Endpoint nhận, giải mã, kiểm tra, lưu hoặc đưa vào pipeline |
| **Time series** | Danh tính theo metric name + tập labels |
| **Sample** | Giá trị số với timestamp; thường <code>float64</code> trong v1 |
| **Native histogram sample** | Một sample biểu diễn phân phối với count/sum/buckets/schemas |
| **Exemplar** | Ví dụ quan sát đi kèm, có thể có trace ID |
| **Metric metadata** | TYPE, HELP, UNIT; mô tả metric, không phải mẫu số học |
| **Start timestamp** | Mốc bắt đầu của một Counter/cumulative histogram khi nguồn cung cấp |
| **Protobuf message** | Schema nhị phân được serialize, **khác số version header** |
| **Remote write queue** | Bộ đệm/shards đọc WAL và gửi dữ liệu |
| **Long-term backend** | Kho nhận có retention/index/query riêng, không phải extension của TSDB local |

Một receiver **chấp nhận kết nối HTTP** chưa đủ chứng minh nó **hiểu mọi loại dữ liệu**. Phải phân biệt bốn tầng tương thích: transport, Protobuf schema, feature semantics và khả năng đọc/truy vấn dữ liệu sau ingest.

## 4. Remote Write 1.0: wire format cơ bản

Đặc tả Remote Write 1.0 mô tả:

~~~http
POST /path-provided-by-receiver HTTP/1.1
Content-Type: application/x-protobuf
Content-Encoding: snappy
X-Prometheus-Remote-Write-Version: 0.1.0
User-Agent: sender-name/version

<Snappy block-compressed protobuf payload>
~~~

Những điểm cần nhớ:

- Dữ liệu là **Google Protocol Buffers binary**, không phải JSON hay Prometheus text exposition.
- Compression v1 là **Snappy block format**, **không** phải Snappy framed format.
- HTTP method là **POST**, đường dẫn do receiver quyết định; <code>/api/v1/write</code> là đường dẫn của Prometheus receiver, **không phải URL bắt buộc của mọi backend**.
- Timestamp trong message là <code>int64</code> **milliseconds kể từ Unix epoch**, không phải seconds.
- Kiểu giá trị float sample là <code>double</code> (<code>float64</code>).
- Header <code>X-Prometheus-Remote-Write-Version: 0.1.0</code> là giá trị tương thích lịch sử của v1, **không** phải chứng cứ payload chứa Protobuf v2.

### Schema tối giản theo v1

~~~protobuf
message WriteRequest {
  repeated TimeSeries timeseries = 1;
  reserved 2;
  reserved 3;
}

message TimeSeries {
  repeated Label labels = 1;
  repeated Sample samples = 2;
}

message Label {
  string name = 1;
  string value = 2;
}

message Sample {
  double value = 1;
  int64 timestamp = 2; // Unix milliseconds
}
~~~

Đây là **cấu trúc tối giản trong đặc tả v1**. Các triển khai hiện đại có thể có extension native histogram, exemplar, metadata riêng nhưng **đặc tả v1 không bắt buộc mọi receiver hiểu** các mở rộng đó.

## 5. Remote Write 2.0 thay đổi điều gì?

Remote Write 2.0 dùng message mới:

~~~text
io.prometheus.write.v2.Request
~~~

Khác message lịch sử:

~~~text
prometheus.WriteRequest
~~~

Những khả năng nổi bật:

1. **Symbol table/string interning:** các chuỗi lặp lại như label names/values và metadata có thể được tham chiếu theo index để giảm độ dài payload.
2. **Metric metadata gắn với time series:** kiểu, HELP, UNIT đi cùng message thay vì dựa vào chu kỳ metadata riêng của cơ chế cũ.
3. **Native histogram** là cấu trúc dữ liệu có thể gửi trực tiếp, không yêu cầu biến thành nhiều classic <code>_bucket</code> series.
4. **Exemplars** được biểu diễn cùng series với các ràng buộc ngữ nghĩa rõ hơn.
5. **Start timestamp** tùy chọn cho Counter/cumulative histogram, hỗ trợ hiểu vòng đời Counter khi có dữ liệu nguồn phù hợp.
6. **Response written-count headers** giúp sender biết bao nhiêu float samples/histograms/exemplars receiver thực sự ghi thành công.
7. **Content negotiation bằng <code>Content-Type;proto=...</code>**, các chế độ ngữ nghĩa <code>none</code>, <code>stateless</code>, <code>stateless-st</code> theo bản spec hiện hành.

**Không phải mọi phiên bản sender/receiver đã hỗ trợ mọi tính năng trên**. Việc spec nêu <code>SHOULD</code> hoặc có field tùy chọn không tương đương cam kết backend bảo toàn mọi metadata. Đặc tả Remote Write 2.0 tại thời điểm bài này vẫn là **bản RC experimental** nên phải thử trên đúng release được deploy.

## 6. Bảng so sánh v1 và v2 theo mục tiêu tương thích

| Thuộc tính | V1 <code>prometheus.WriteRequest</code> | V2 <code>io.prometheus.write.v2.Request</code> |
|---|---|---|
| Vai trò | Tương thích với receivers đời cũ | Message mới cho receivers đã cập nhật |
| Schema chính | TimeSeries + Labels + float Samples | Symbol table + labels refs + Samples/Histograms/Exemplars/Metadata |
| Content-Type phổ biến | <code>application/x-protobuf</code> | <code>application/x-protobuf;proto=io.prometheus.write.v2.Request</code> |
| Compression cơ bản | Snappy block | Snappy block; bản spec 2.0-rc.7 cũng cho phép gzip/zstd nếu cả hai đầu hỗ trợ |
| Float samples | Có | Có |
| Native histogram | Extension tùy sender/receiver, thường cần <code>send_native_histograms: true</code> | Thành phần schema chuẩn; Prometheus sender v2 không cần bật flag send riêng |
| Metadata | V1 spec bỏ qua field metadata; Prometheus có cơ chế metadata gửi riêng | Metadata nằm trong TimeSeries v2 |
| Exemplars | Extension tùy implementation | Schema chính thức, vẫn cần sender có exemplars và feature/cấu hình phù hợp |
| Start timestamp | Không thuộc v1 core schema | Có field tùy chọn cho Counter/cumulative histogram |
| Written-count headers | Không bắt buộc theo đặc tả v1 | Bắt buộc theo spec 2.0 đối với receiver xử lý đồng bộ; exceptions với 202 async |
| Maturity | Published 1.0 (2023) | 2.0-rc.7 experimental (10/2026) |

**Đừng nghĩ v2 chỉ là đổi header từ <code>0.1.0</code> sang <code>2.0.0</code>**. Nó thay **Protobuf schema**, ngữ nghĩa metadata và cách xác nhận ghi. Receiver decode sai schema có thể trông như nhận một **message rỗng**; đây là lỗi tương thích nguy hiểm khi chỉ nhìn HTTP status.

## 7. Tương thích theo bốn tầng: không dừng ở HTTP 200

Hãy kiểm tra theo thứ tự:

~~~mermaid
flowchart TD
    A["Sender cấu hình remote_write"] --> B{"Endpoint + TLS/auth + HTTP POST?"}
    B -->|Không| C["Sửa URL/network/quyền"]
    B -->|Có| D{"Content-Type/Encoding/Protobuf đúng?"}
    D -->|Không| E["415/400 hoặc nguy cơ decode rỗng"]
    D -->|Có| F{"Receiver chấp nhận từng loại dữ liệu?"}
    F -->|Không| G["Native histogram/metadata/exemplar bị từ chối hoặc mất"]
    F -->|Có| H{"Receiver ghi và query đọc lại được?"}
    H -->|Không| I["Xem response counts, backend logs, query path"]
    H -->|Có| J["Canary tương thích PASS"]
~~~

| Tầng | Chứng cứ nên có | Ví dụ thất bại |
|---|---|---|
| **Transport** | TLS/auth, DNS, HTTP 2xx/4xx/5xx, request path | 401, 403, 404, timeout |
| **Wire protocol** | Compression + <code>Content-Type;proto=</code> + version | 415; decode sai message |
| **Data semantics** | Histogram, metadata, exemplars, start timestamp | Float Counter có nhưng histogram mất |
| **Storage/query** | Written-count và backend readback raw hist/TYPE/HELP/UNIT | Receiver chấp nhận nhưng query backend không trả đúng |

Một hệ thống có thể **PASS tầng transport nhưng FAIL ở tầng dữ liệu**. Vì vậy test chỉ <code>curl -I https://remote.example/...</code> không chứng minh Remote Write hoạt động: HEAD không gửi một batch Protobuf hợp lệ, còn reverse proxy có thể trả 200 dù backend chưa parse được payload.

## 8. Content-Type dùng để phân biệt schema

Theo spec Remote Write 2.0-rc.7, v1 và v2 phân biệt bằng tham số <code>proto</code> trong <code>Content-Type</code>:

~~~http
# Tương thích kiểu legacy:
Content-Type: application/x-protobuf

# Có thể khai báo rõ v1:
Content-Type: application/x-protobuf;proto=prometheus.WriteRequest

# V2:
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
~~~

Receiver hỗ trợ v2 phải dựa vào Content-Type để chọn **đúng decoder**. Một receiver v1 cũ có thể chỉ kiểm tra media type chung rồi thử decode mọi request như <code>prometheus.WriteRequest</code>; với payload v2, do các field IDs được reserved đặc biệt, kết quả có thể giống **message rỗng**, server trả thành công sai dù đã làm mất samples.

**Cơ chế phòng lỗi:** đối với v2, sender nên yêu cầu receiver trả các written-count headers tương ứng khi gửi sync batch; nếu nhận 2xx khác <code>202 Accepted</code> mà **không có bất kỳ written-count headers nào**, coi đây là dấu hiệu không tương thích đáng báo động, thay vì ghi nhận migration PASS.

### Không tự chế reserved headers

<code>Content-Type</code>, <code>Content-Encoding</code>, <code>X-Prometheus-Remote-Write-Version</code> và <code>User-Agent</code> là headers do client Remote Write quản lý. Không đặt chúng tùy ý trong <code>remote_write.headers</code> để đánh lừa receiver; hãy chọn **<code>protobuf_message</code>** và cơ chế compression mà phiên bản Prometheus hỗ trợ.

## 9. Content-Encoding: Snappy, gzip và zstd có ranh giới phiên bản

Remote Write 1.0 yêu cầu:

~~~http
Content-Encoding: snappy
~~~

Và phải dùng **Snappy block format**. Không gửi payload text exposition, JSON hoặc Snappy framed stream tới endpoint mong đợi Protobuf/Snappy block.

Đặc tả **Remote Write 2.0-rc.7** hiện cho phép các encoding:

| Encoding | V1 <code>prometheus.WriteRequest</code> | V2 <code>io.prometheus.write.v2.Request</code> |
|---|---|---|
| <code>snappy</code> | **Bắt buộc**, block format | **Bắt buộc hỗ trợ** ở cả sender/receiver |
| <code>gzip</code> | **Không hợp lệ** cho legacy message | Có thể dùng nếu hai đầu hỗ trợ |
| <code>zstd</code> | **Không hợp lệ** cho legacy message | Có thể dùng nếu hai đầu hỗ trợ |

Spec mới cho phép gzip/zstd **không có nghĩa** bất kỳ binary Prometheus hiện tại nào cũng có cờ cấu hình để chọn chúng, hoặc backend của bạn đã implement. Nếu không có đàm phán/kiểm tra hỗ trợ, giữ Snappy cho tương thích và benchmark compression khi có bằng chứng. V2 receiver phải hỗ trợ Snappy; việc hỗ trợ gzip/zstd là tùy mức triển khai.

Nếu receiver không hỗ trợ Content-Type/Encoding, spec v2 quy định phản hồi **415 Unsupported Media Type** trong những trường hợp tương ứng. Receiver cũ có thể trả 400 do không hiểu schema. Không khuyến khích client production tự đổi encoding liên tục qua thử sai nếu chưa có cơ chế fallback được kiểm thử.

## 10. Header version không phải bộ chọn Protobuf

~~~http
X-Prometheus-Remote-Write-Version: 0.1.0
~~~

Là header lịch sử dùng để trao đổi với receivers 1.x. Trong spec 2.0, sender nói chuyện với receiver v2 có thể dùng:

~~~http
X-Prometheus-Remote-Write-Version: 2.0.0
~~~

Nhưng dữ liệu được giải mã bằng **Content-Type và message schema**, không phải đơn thuần header version. Vì thế:

- Không sửa header này thủ công để “nâng cấp” v1 payload.
- Không giả định receiver đã hỗ trợ native histogram vì trả lại một response version string.
- Không tin rằng tên <code>/api/v1/write</code> nghĩa là Protobuf v1, hay URL có <code>/v2/</code> nghĩa là v2; **URL path do từng receiver chọn**.
- Kiểm tra đúng <code>protobuf_message</code> của sender và API compatibility matrix của backend.

## 11. Response written-count headers của v2

Đặc tả v2 bổ sung ba headers có giá trị số nguyên không âm:

~~~http
X-Prometheus-Remote-Write-Samples-Written: 120
X-Prometheus-Remote-Write-Histograms-Written: 7
X-Prometheus-Remote-Write-Exemplars-Written: 3
~~~

**Đây là ví dụ phản hồi**, không phải kết quả chạy trên server thật. Headers phân biệt:

| Header | Đếm |
|---|---|
| <code>Samples-Written</code> | Số float samples đã ghi thành công |
| <code>Histograms-Written</code> | Số histogram samples đã ghi thành công |
| <code>Exemplars-Written</code> | Số exemplars đã ghi thành công |

Trong một receiver đồng bộ hỗ trợ v2, headers cần phản ánh thành công của từng loại dữ liệu. Một v2 request có **7 histogram samples** nhưng response báo <code>Histograms-Written: 0</code> là dấu hiệu lỗi hoặc dữ liệu đã bị từ chối; không nên đóng change chỉ vì HTTP 2xx.

### Ngoại lệ quan trọng: <code>202 Accepted</code>

Receiver xử lý bất đồng bộ có thể trả **202 Accepted**: request đã được nhận vào hàng đợi để xử lý sau, **chưa đồng nghĩa tất cả samples đã vào storage có thể truy vấn**. Trong tình huống này response có thể **chưa có written-count headers**, vì việc ghi chưa hoàn thành.

Với v1 message hoặc receiver cũ, headers cũng có thể không tồn tại theo đặc tả cũ; **không diễn giải missing headers là zero cho mọi phiên bản**. Đối với sync v2 response, nếu thiếu tất cả các headers, coi đó là dấu hiệu cần điều tra compatibility/decode.

## 12. Partial write không phải thành công toàn batch

Một batch gồm:

~~~text
125 float samples hợp lệ
  5 float samples có timestamp không hợp lệ
  7 native histogram samples
  3 exemplars
~~~

Receiver có thể ghi được một phần rồi từ chối phần còn lại. Theo spec v2:

- Không được báo thành công sync 2xx nếu có dữ liệu đã biết **không được ghi đầy đủ**.
- Receiver có thể trả **4xx** cho dữ liệu bất hợp lệ/không hỗ trợ và thông tin số lượng thành công trong written-count headers.
- Những lỗi retryable đặc biệt có hành vi khác: **429** (quá tải, tùy sender retry), **5xx** (server error, cần retry với backoff).
- Với **4xx khác ngoại lệ 429/415**, không retry vô hạn; phải sửa dữ liệu/schema/limits.
- Với **415**, có thể thương lượng lại Content-Type/Encoding nếu client implement fallback an toàn và không làm mất dữ liệu.

Không mặc định “retry cả batch” là an toàn tuyệt đối khi một phần đã được ghi. Receiver có thể deduplicate hay từ chối duplicate/out-of-order theo phiên bản/chính sách; sender phải tuân theo semantics retry của giao thức và quan sát các counters.

## 13. Cấu hình sender: chọn message rõ ràng

Prometheus có trường <code>remote_write[].protobuf_message</code>. Theo tài liệu cấu hình hiện hành, mặc định vẫn là **<code>prometheus.WriteRequest</code>** để giữ khả năng kết nối với receivers cũ.

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-vn
    replica: prometheus-a

remote_write:
  - name: longterm-legacy
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 30s
    send_native_histograms: false
    send_exemplars: false
    metadata_config:
      send: true
      send_interval: 1m
~~~

**Lệnh YAML minh họa, không dùng production trực tiếp.** Trước khi triển khai phải thêm TLS/auth phù hợp, endpoint thật, quản lý secret và xác nhận backend chấp nhận v1. <code>external_labels</code> hữu ích để định danh cụm/replica trong long-term storage, nhưng có thể tạo series trùng nếu dùng sai hoặc làm rối HA deduplication.

### Chuyển sang v2 sau khi xác minh receiver

~~~yaml
remote_write:
  - name: longterm-v2-canary
    url: https://v2-receiver.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    remote_timeout: 30s
~~~

Trên **Prometheus sender phiên bản hỗ trợ v2**, message mới sẽ gửi metadata và native histogram theo hợp đồng v2. **Không** cần/không có tác dụng bật <code>send_native_histograms: true</code> cho message v2 theo tài liệu cấu hình hiện hành; tùy chọn này là no-op với v2.

Không để hai remote_write destinations cùng lưu vào **cùng một tenant/đường ingest** chỉ để so v1/v2 mà không kiểm soát duplicate samples, costs và HA dedup. Canary tốt nhất có tenant/backend cô lập hoặc nguồn series synthetic có labels riêng.

## 14. Điều kiện bật native histogram từ scrape đến remote

Native histogram không tự xuất hiện chỉ vì đổi schema remote write:

~~~mermaid
flowchart LR
    A["Client library / exporter<br/>xuất native hist"] --> B{"Scrape config<br/>đã nhận native hist?"}
    B -->|Không| C["Local TSDB không có native samples"]
    B -->|Có| D["Local TSDB có native hist"]
    D --> E{"Remote Write message"}
    E -->|V1 + send_native_histograms| F["Native hist extension"]
    E -->|V2| G["V2 Histogram"]
    F --> H{"Receiver decode + lưu hist?"}
    G --> H
    H -->|Không| I["Mất/từ chối histogram hoặc mismatch"]
    H -->|Có| J["Remote query đọc được histogram"]
~~~

Theo tài liệu Native Histograms của Prometheus: native histograms có mặt từ Prometheus **v2.40** dưới feature flag thử nghiệm, trở thành tính năng **stable từ v3.8**. Tuy nhiên việc **scrape native histograms** vẫn cần tùy chọn **<code>scrape_native_histograms</code>** trong các bản 3.x tương ứng; từ **v3.9**, feature flag <code>--enable-feature=native-histograms</code> không còn tác dụng và phải cấu hình scraper một cách rõ ràng. Tài liệu nêu rằng **từ v4** hai tính năng scrape và send native histogram sẽ mặc định true; không áp dụng lời hứa về bản tương lai cho một cụm đang chạy 3.x.

### Ví dụ scrape + v1 Remote Write hỗ trợ histogram

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_native_histograms: true
    static_configs:
      - targets: ["checkout:8080"]

remote_write:
  - name: histogram-v1-lab
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    send_native_histograms: true
~~~

Đây là **cấu hình lab** dành cho phiên bản hỗ trợ cả hai options. Receiver v1 phải được **kiểm chứng** chấp nhận native-histogram extension. Bật sender khi receiver chỉ hỗ trợ float samples có thể làm remote backend mất hoặc từ chối histogram. Nếu receiver không hỗ trợ, phải chọn phương án migration có chủ đích; không mặc định v1 luôn truyền histogram đúng.

## 15. Ba tầng riêng của native histogram compatibility

| Tầng | Cần kiểm tra | Nếu thiếu |
|---|---|---|
| **Instrumentation/exposition** | Library/exporter thực sự có native histogram và scrape negotiation phù hợp | Chỉ có classic buckets hoặc metric không tồn tại |
| **Prometheus local ingest** | Version/flag, <code>scrape_native_histograms</code>, TSDB nhận histogram | Local query không có histogram samples |
| **Remote write + receiver** | V1 extension hoặc v2 message + receiver lưu/đọc được native histogram | Local thấy nhưng remote thiếu hoặc errors |

Không lấy việc <code>up=1</code> làm bằng chứng native histogram đã được ghi: <code>up</code> chỉ nói scrape thành công. Hãy query **metric histogram thực tế** và xem kiểu sample ở local và remote, ngoài việc đo queue/HTTP.

## 16. Classic histogram khác native histogram thế nào trên wire?

Classic histogram thường được lưu thành **nhiều float time series**:

~~~text
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 120
http_request_duration_seconds_bucket{le="0.3",service="checkout"} 900
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 1000
http_request_duration_seconds_sum{service="checkout"} 175.4
http_request_duration_seconds_count{service="checkout"} 1000
~~~

Một native histogram biểu diễn **phân phối của một lần quan sát tại timestamp** trong một sample kiểu histogram, gồm count/sum, các buckets, schema và thông tin reset. Không xem native histogram như float64 đơn giản; nó cần message/decoder và storage tương thích.

| Thuộc tính | Classic histogram | Native histogram |
|---|---|---|
| Dạng data | Nhiều <code>_bucket</code>, <code>_sum</code>, <code>_count</code> float series | Một histogram sample theo bộ nhãn/metric |
| Mốc thời gian | Các bucket series có thể được truyền tách biệt | Một histogram sample có cấu trúc nguyên tử hơn |
| Số lượng series | Tăng theo số bucket × labels | Một series nhưng sample có thể chứa nhiều bucket |
| Chi phí | Nhiều labels/series và nhiều float samples | Phụ thuộc histogram schema/độ phân giải/bucket count, không miễn phí |
| PromQL p95 | <code>histogram_quantile(0.95, sum by(le,service)(rate(..._bucket[5m])))</code> | <code>histogram_quantile(0.95, sum by(service)(rate(...[5m])))</code> |
| Remote compatibility | Float samples được hỗ trợ rộng | Cần end-to-end histogram support |

### Ví dụ PromQL cho hai kiểu

~~~promql
# Classic hist:
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)

# Native hist (tên metric minh họa, không có hậu tố _bucket):
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Không dùng <code>le</code> trong aggregation của native histogram như thể nó là classic bucket series. Ngược lại, cũng không query trực tiếp metric native nếu exporter chỉ xuất classic histogram.

## 17. Native Histogram with Custom Buckets (NHCB)

**NHCB** là native histogram dùng các bucket boundaries tùy chỉnh, có thể tạo ra bằng việc **chuyển đổi classic histogram lúc scrape/ingest**. Nó giúp lưu histogram kiểu native (ít series hơn) trong khi nguồn vẫn instrument classic bucket boundaries. NHCB khác native histogram exponential bucket thông thường; không giả định mọi receiver/query engine đã implement schema NHCB.

Kịch bản:

~~~text
Exporter: classic histogram _bucket/_sum/_count
  ↓ Prometheus scraper chuyển classic → NHCB (nếu config/version hỗ trợ)
Local TSDB: native histogram custom buckets
  ↓ Remote Write v2 hoặc v1 extension
Receiver: cần hỗ trợ NHCB, không chỉ native exponential histogram
~~~

**Compatibility trap:** một backend công bố “supports native histograms” nhưng chỉ thử với exponential schema có thể vẫn thất bại với NHCB. Cần test **cả hai loại** nếu hệ thống có nhu cầu.

### Backward compatibility cho backend chỉ hỗ trợ classic

Một số bản Prometheus hiện hành có tùy chọn **experimental**:

~~~yaml
remote_write:
  - name: old-backend
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    convert_nhcb_to_classic: true
~~~

<code>convert_nhcb_to_classic</code> có thể biến NHCB thành các classic float series **sau <code>write_relabel_configs</code>**, để receiver cũ đọc được. Nhưng:

- Đây là tính năng **experimental** và phải kiểm tra support theo phiên bản.
- **Không** là bộ chuyển đổi tổng quát cho mọi native exponential histogram.
- Có thể làm tăng số series/samples/ngân sách remote ingestion.
- Nếu đồng thời scraper xuất classic histogram và gửi các series đó cùng NHCB đã convert, có thể tạo **dữ liệu trùng**; phải loại một nhánh theo mục tiêu và kiểm tra labels.
- Thay đổi nhãn, bucket layout hoặc restart có thể ảnh hưởng khả năng biểu diễn chuỗi một cách nhất quán.

**Đừng bật chuyển đổi chỉ vì remote query p95 rỗng.** Trước tiên xác nhận local có NHCB, receiver không hỗ trợ schema và downstream query mong chờ classic hay native. Sau đó thử riêng trong staging với cả sample semantics và chi phí.

## 18. Metric metadata chính xác gồm gì?

Một metric exposition có thể có:

~~~text
# HELP http_requests_total Total number of HTTP requests processed.
# TYPE http_requests_total counter
# UNIT http_request_duration_seconds seconds
~~~

Đoạn trên minh họa các **dòng metadata**, không phải một payload exposition hoàn chỉnh với UNIT trộn lẫn metric bất kỳ. Trong thực tế, HELP/TYPE/UNIT phải gắn với **đúng metric family**. Ví dụ hợp lý hơn:

~~~text
# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
# UNIT http_request_duration_seconds seconds
~~~

| Thành phần | Ý nghĩa | Không phải |
|---|---|---|
| **TYPE** | Counter, Gauge, Histogram, Summary, ... | Một label value như <code>type="counter"</code> |
| **HELP** | Chuỗi mô tả metric | Sample hoặc annotation của alert |
| **UNIT** | Đơn vị chuẩn (seconds, bytes...) | Giá trị sample, nhãn label tên <code>unit</code> |
| **Start timestamp** | Lúc bắt đầu vòng đời một Counter/cumulative histogram nếu có | Timestamp hiện tại của sample |
| **Exemplar** | Một observation minh họa, có thể chứa trace ID | Metadata HELP/TYPE |

Metadata giúp receiver phân biệt kiểu dữ liệu và phục vụ UI/catalog, validation hoặc chuyển đổi. Mất metadata **không nhất thiết làm mất float samples**, nhưng có thể khiến receiver không biết nên xử lý một metric là Counter hay Gauge. Đối với native histogram, nhầm type/schema còn có thể gây lỗi ingester hoặc query.

### Cảnh báo về <code>__type__</code>/<code>__unit__</code>

Prometheus có các tính năng thử nghiệm liên quan nhãn nội bộ biểu diễn type/unit. Không coi việc một receiver tự thêm nhãn <code>__type__</code>/<code>__unit__</code> là hợp đồng mặc định của Remote Write 1.0. Metric metadata trong wire format và **labels định danh time series** là hai khái niệm khác nhau; nếu phía backend lựa chọn ánh xạ metadata thành labels, cần công bố rõ vì có thể ảnh hưởng cardinality/identity.

## 19. Metadata trong v1: core spec khác triển khai Prometheus

Trong **Remote Write 1.0 specification**, phần Protobuf <code>WriteRequest</code> cơ bản **reserved field 3**; metadata không thuộc core message bắt buộc của spec v1.

Tuy nhiên bản triển khai Prometheus có **extension field 3 để chứa metadata trong <code>WriteRequest</code> thực tế** và thường gửi metadata theo những **batch riêng với nhịp gửi riêng**, dù field này **không thuộc core spec 1.0**. Điều đó **không bắt buộc một HTTP endpoint khác** với đường Remote Write samples. Trong cấu hình <code>remote_write</code> hiện hành khi dùng <code>prometheus.WriteRequest</code>:

~~~yaml
remote_write:
  - name: v1-with-metadata
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    metadata_config:
      send: true
      send_interval: 1m
      max_samples_per_send: 2000
~~~

Ở đây <code>metadata_config</code> điều khiển **batch/tần suất gửi metadata cho cơ chế v1 legacy của Prometheus**, có thể thay đổi theo release. Khi receiver không hiểu extension metadata field hoặc không triển khai cơ chế lưu/catalog phù hợp, float samples có thể vẫn được nhận nhưng TYPE/HELP/UNIT không có trên backend.

**Không suy từ “v1 core proto không có metadata” thành “Prometheus v1 tuyệt đối không thể gửi metadata”.** Cũng không suy ngược rằng đặt <code>send: true</code> bảo đảm mọi loại metadata đều được backend lưu và query được. Phải kiểm tra khả năng receiver và readback của hệ thống.

## 20. Metadata trong v2: đi cùng series message

Với <code>io.prometheus.write.v2.Request</code>, TimeSeries chứa một trường <code>Metadata</code> có thông tin kiểu, HELP và UNIT thông qua symbol table.

~~~text
Request
 ├─ symbols[]             ← chuỗi được de-duplicate
 └─ timeseries[]
      ├─ labels_refs[]    ← tên/giá trị nhãn qua indices
      ├─ samples[] hoặc histograms[]
      ├─ exemplars[]
      └─ metadata         ← TYPE / HELP / UNIT
~~~

Theo tài liệu cấu hình Prometheus hiện hành, với message v2 **metadata luôn được gửi theo cơ chế v2**, và <code>metadata_config</code> (dùng cho v1) không phải công tắc để tắt/đổi metadata v2.

Nhưng **luôn được đưa vào message** không có nghĩa sender có đủ TYPE/HELP/UNIT từ nguồn. Nếu collector không cung cấp HELP, hoặc recording rule tạo metric không có metadata đầy đủ, trường tương ứng có thể trống/unknown theo mode; receiver phải xử lý hợp lệ theo spec và chính sách của nó.

### Hậu quả của metadata không thống nhất

Giả sử hai exporters cùng xuất metric <code>queue_depth</code>, một nơi TYPE Gauge, nơi khác TYPE Counter. Nếu labelsets/metric names được gộp trong backend, việc sử dụng metadata có thể lộ lỗi hợp đồng hoặc khiến receiver từ chối dữ liệu.

**Giải pháp:** thống nhất metric name, type, unit ở instrumentation và Service ownership. Không ép <code>metadata_config.send: false</code> để che lỗi TYPE, vì PromQL/rate/alert semantics vẫn sẽ sai khi đo nhầm loại.

## 21. <code>start_timestamp</code> và semantics Counter

Remote Write v2 có thể mang <code>start_timestamp</code> của Counter hoặc cumulative histogram, khi nguồn cung cấp hoặc sender tổng hợp được một mốc có nghĩa.

~~~text
Counter bắt đầu vòng đời ở T0
T1: value = 40
T2: value = 55
T3: value = 70

Sample timestamp = T1, T2, T3
Start timestamp  = T0 (nếu có thông tin hợp lệ)
~~~

Mốc này **không bằng** sample timestamp. Nó giúp backend nhận biết start of cumulative measurement, phục vụ các hệ thống có xử lý Counter/reset dựa vào start time.

Theo bản spec v2 hiện hành:

- Đây là trường **tùy chọn trong mode mặc định**, khuyến khích có cho Counter-like types.
- Giá trị zero mang nghĩa **không được cung cấp**.
- Chế độ <code>stateless-st</code> yêu cầu start timestamp trên những Counter/cumulative types được quy định, ngoại trừ stale markers.
- Receiver có thể có chính sách riêng yêu cầu start timestamp; khi thiếu, cần phản hồi đúng protocol, không mặc định dữ liệu luôn chấp nhận.
- Sender **không thể bịa chính xác** start time của một Counter nếu exporter không công bố vòng đời phù hợp.

Đặc biệt, <code>start_timestamp</code> **không làm mất giá trị** của PromQL <code>rate()</code> và xử lý Counter reset theo samples. Hai cơ chế có mục đích liên quan nhưng khác nhau; phải kiểm chứng semantics của remote query engine.

## 22. Exemplars không phải metadata của metric family

Exemplar đi kèm một observation, thường có trace ID:

~~~text
# Minh họa conceptual, không phải Remote Write payload literal.
service="checkout"
histogram sample: latency distribution tại T1
exemplar: trace_id="abcd...", value=0.82, timestamp=T1
~~~

Trong v2, exemplars là trường nằm trong TimeSeries. Với v1, tính năng exemplar là extension và sender/receiver cần hỗ trợ riêng. Sender Prometheus có option <code>send_exemplars</code> (theo tài liệu cấu hình hiện hành mặc định false); nếu exemplar storage/scrape chưa được bật hoặc instrumentation không xuất exemplars thì bật option **không tự tạo trace IDs**.

Kiểm tra hai đường:

1. **Metric distribution:** sample histogram phải đúng.
2. **Exemplar link:** trace ID/labels/timestamp exemplar thực sự tới được remote store và query/GUI hỗ trợ.

Exemplars có thể chứa thông tin nhạy cảm. Chỉ gửi trace IDs/nhãn đã được xét chính sách bảo mật; không biến exemplar thành nơi nhét nguyên user ID/email/request payload.

## 23. Mode <code>none</code>, <code>stateless</code>, <code>stateless-st</code>

Bản đặc tả v2-rc.7 giới thiệu các mode làm chặt hợp đồng dữ liệu:

| Mode | Yêu cầu nổi bật | Phù hợp khi |
|---|---|---|
| <code>none</code> hoặc không có <code>mode</code> | V2 message cơ bản, một số fields chỉ SHOULD/MAY | Receiver cho phép dữ liệu linh hoạt |
| <code>stateless</code> | Metadata.type được cung cấp, exemplars đi cùng sample/hist, classic histogram được biểu diễn dạng NHCB theo quy tắc mode | Backend yêu cầu metric typed/self-contained |
| <code>stateless-st</code> | Gồm các yêu cầu stateless **và start_timestamp** trên cumulative metrics | Backend cần semantics start time chặt |

Content-Type tương ứng:

~~~http
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request;mode=stateless
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request;mode=stateless-st
~~~

**Lưu ý:** đây là **các mode trong đặc tả experimental**. Không mặc định Prometheus binary hiện tại đã có trường cấu hình <code>mode: stateless-st</code> trong <code>remote_write</code>; phải kiểm tra CLI/config schema của sender hoặc công cụ trung gian hỗ trợ mode. Receiver có thể yêu cầu mode nhất định và trả 415 nếu không được đáp ứng.

## 24. Những ràng buộc TimeSeries v2 thường bị bỏ sót

Để triển khai receiver/sender v2 đúng, cần hiểu một số quy tắc:

- <code>labels_refs</code> đại diện label name/value qua symbol indices; symbol table của Request phải được giải mã đúng.
- Một TimeSeries **không nên chỉ có labels + metadata** mà thiếu sample/histogram/exemplar trong mode thường; mode stateless càng chặt hơn.
- Một TimeSeries không được chứa đồng thời **float samples** và **histogram samples**; khi cùng một danh tính series có cả hai loại trong lịch sử, phải dùng những TimeSeries messages riêng theo spec.
- Exemplars có timestamp; trong mode stateless chúng phải gắn với TimeSeries có sample hoặc histogram.
- Timestamps là **Unix milliseconds**; dùng seconds thay vì milliseconds có thể khiến dữ liệu xuất hiện ở năm 1970 và bị backend từ chối/out-of-range.
- Metric type không có hoặc không hợp lệ có thể khiến receiver typed backend từ chối; mode stateless quy định cách suy ra Gauge/Counter cho một số metrics không rõ type.
- Với cùng series, samples phải được gửi **theo thứ tự thời gian** để tương thích với receivers không hỗ trợ out-of-order.

Đây là những yêu cầu wire/semantics, **không được kiểm tra** chỉ bằng một curl GET health endpoint.

## 25. Prometheus cũng có Remote Write receiver, nhưng không phải mọi long-term backend

Prometheus Server có thể nhận Remote Write bằng flag:

~~~text
--web.enable-remote-write-receiver
~~~

Khi bật trên phiên bản hỗ trợ, endpoint nhận thường là:

~~~http
POST /api/v1/write
~~~

Theo tài liệu HTTP API, chức năng receiver của Prometheus thích hợp **các trường hợp có lưu lượng thấp, được kiểm soát**, **không phải lựa chọn khuyến nghị để biến Prometheus thành một hệ thống push-ingestion phân tán thay thế scrape**.

Tài liệu command-line hiện hành còn có flag:

~~~text
--web.remote-write-receiver.accepted-protobuf-messages
~~~

Các giá trị được công bố gồm:

~~~text
prometheus.WriteRequest
io.prometheus.write.v2.Request
~~~

Theo phiên bản tài liệu hiện hành, default accepted list có thể chỉ gồm **<code>prometheus.WriteRequest</code>**. Muốn lab receiver hỗ trợ v2, phải kiểm tra server version và cấu hình accepted messages tương ứng, không suy ra cứ bật receiver là đã nhận v2.

### Ba loại server cần phân biệt

| Vai trò | Ví dụ | Lưu ý |
|---|---|---|
| Prometheus scrape/remote sender | Prometheus Server hoặc Agent | Đọc WAL và đẩy dữ liệu theo queue |
| Prometheus Remote Write receiver | Prometheus Server có bật receiver flag | Chủ yếu cho mục đích cụ thể/lưu lượng hạn chế; TSDB local |
| Backend long-term thực thụ | Mimir/Cortex/VictoriaMetrics hoặc dịch vụ tương thích khác | Có receiver semantics, retention, dedup, tenancy, query API và tài liệu riêng |

**Tên sản phẩm hoặc lời quảng cáo “Prometheus-compatible” không đủ** để khẳng định receiver hỗ trợ remote-write v2, NHCB, exemplars, metadata hoặc written-count response headers. Cần kiểm tra tài liệu/phiên bản và thử trên một tenant cô lập.

## 26. Ma trận tương thích sender–receiver trước nâng cấp

| Sender | Receiver | Kết luận ban đầu | Việc phải thử |
|---|---|---|---|
| V1 message + float samples | Receiver v1 core | Có khả năng tương thích cao | HTTP, timestamp, labels, query readback |
| V1 + native histogram extension | Receiver chỉ hỗ trợ v1 float | **Không bảo đảm** giữ histogram | Histogram sample count/errors, remote readback |
| V1 + metadata_config | Receiver v1 chỉ ingest samples | Float có thể có, metadata có thể mất | TYPE/HELP/UNIT readback |
| V2 message | Receiver chỉ decode v1 | **Không tương thích**, có nguy cơ trả thành công giả | Content-Type, 415, written headers, readback |
| V2 message | Receiver hỗ trợ v2 float nhưng không histogram | Phụ thuộc giới hạn receiver | Native histogram rejected/dropped? |
| V2 message | Receiver v2 hỗ trợ native + metadata | Ứng viên phù hợp | Written counts, TYPE/HELP/UNIT, p95 |
| V2 <code>stateless-st</code> | Receiver chỉ nhận <code>none</code> | Có thể trả 415 | Mode negotiation, start timestamp |
| V2 gzip/zstd | Receiver chỉ Snappy | **Không tương thích encoding** | 415, fallback Snappy có kiểm thử |

**Không chấm PASS chỉ bằng HTTP code.** Trong mỗi hàng, tiêu chí nghiệm thu cuối là **samples thật có thể query đúng, histograms giữ phân phối, metadata đọc được và giám sát queue không có lỗi**.

## 27. Những câu cần hỏi nhà cung cấp remote storage

Trước khi chọn <code>protobuf_message</code>, lấy câu trả lời cụ thể cho:

1. Hỗ trợ **Remote Write 1.0** hay **2.0**? Phiên bản giao thức và bản release sản phẩm?
2. Nhận <code>prometheus.WriteRequest</code>, <code>io.prometheus.write.v2.Request</code>, hay cả hai?
3. Có kiểm tra <code>Content-Type;proto=...</code> đúng không, hay sẽ decode v1 cho mọi payload?
4. Có trả <code>X-Prometheus-Remote-Write-*-Written</code> cho v2 không?
5. Nhận **native exponential histogram**, **NHCB**, hoặc chỉ classic histogram?
6. Có xử lý **float/native histogram mixed-type history** không?
7. Metadata TYPE/HELP/UNIT được lưu ở đâu? API nào cho phép đọc lại?
8. Nhận start timestamp không? Có yêu cầu <code>stateless</code> hoặc <code>stateless-st</code>?
9. Exemplar có được lưu/query? Có retention riêng?
10. Hỗ trợ Snappy block, gzip hay zstd theo spec/release nào?
11. Giới hạn labels, sample age, out-of-order, duplicate samples và max batch là bao nhiêu?
12. Phân biệt lỗi invalid sample <code>400</code>, unsupported media <code>415</code>, backpressure <code>429</code> và server failure <code>5xx</code> thế nào?
13. Response <code>202</code> là chỉ đã nhận vào queue hay có SLA cam kết dữ liệu query được?
14. Backend có query API/PromQL tương thích native histogram không, hay chỉ lưu bytes?
15. HA replicas được dedup theo những external labels nào?

Một câu trả lời “backend hỗ trợ Prometheus metrics” **không thay** danh sách kiểm thử này.

## 28. External labels và write relabeling có thể làm đổi danh tính series

Một remote-write message định danh series theo **metric name + labels sau các bước relabeling**. Prometheus có <code>global.external_labels</code> bổ sung cho dữ liệu được gửi ra bên ngoài, và <code>write_relabel_configs</code> có thể lọc/đổi labels **sau khi external labels được áp dụng**.

~~~yaml
global:
  external_labels:
    cluster: prod-vn
    replica: prom-a

remote_write:
  - name: longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_temporary_.*"
        action: drop
~~~

Ở ví dụ này chỉ các series có tên match <code>debug_temporary_.*</code> bị loại khỏi **dòng remote write** sau scrape/TSDB local. Nó không ngăn việc metrics được ingest vào local TSDB, và không làm exporter bớt việc thu thập.

### Nguy cơ duplicate hoặc collision

Nếu hai Prometheus HA replicas ghi vào cùng tenant:

~~~text
{cluster="prod-vn",replica="prom-a",service="checkout"}
{cluster="prod-vn",replica="prom-b",service="checkout"}
~~~

Backend có thể dùng <code>replica</code> để deduplicate khi query. Nếu write relabeling drop <code>replica</code> **trước ingest** mà receiver không có dedup semantics phù hợp, hai nguồn có thể ghi vào **cùng identity** với timestamps xung đột, tạo duplicate/out-of-order errors hoặc false ingestion totals.

Tập nhãn nên được chuẩn hóa theo **hợp đồng HA của backend**, không tự drop replica labels vì tưởng sẽ giảm cardinality. Cũng không nên đẩy nhãn high-cardinality không giới hạn vào external labels.

## 29. Metadata và write relabel: phạm vi lọc không giống nhau

<code>write_relabel_configs</code> quyết định **series/samples nào được gửi** sau external labels. Metric metadata có thể được quản lý với tần suất/cách gửi riêng trong v1 hoặc gắn vào TimeSeries của v2.

Do đó:

- Một rule drop metric tại remote stream **không đồng nghĩa** metadata catalog của mọi receiver sẽ được xóa tức thì.
- Một receiver có thể vẫn hiển thị tên metric trong metadata cache dù samples đã hết retention hoặc bị write relabel drop.
- Với v2, metadata gắn với series được gửi; nếu không có TimeSeries tương ứng, không nên suy receiver vẫn nhận metadata đầy đủ.
- Tùy backend, TYPE/HELP/UNIT có thể được lưu riêng theo metric family hoặc được cache, có thời hạn và cơ chế cập nhật khác samples.

Kiểm tra riêng **raw samples** và **metric metadata**. Không dùng metadata API làm bằng chứng dữ liệu đã được ingest hết, hoặc query samples rỗng làm kết luận metadata chắc chắn bị mất.

## 30. Lab A — Inventory tương thích chỉ đọc, không đẩy dữ liệu

Lab A dùng các endpoint **chỉ đọc** trên Prometheus mà người học có quyền quan sát. Không bật receiver và không thay đổi config:

~~~bash
# READ-ONLY: version/build.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: Prometheus YAML đã được load, gồm remote_write.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: command-line flags runtime.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'

# READ-ONLY: thông tin metadata local nếu version/endpoint hỗ trợ.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total'
~~~

Ghi lại:

| Trường | Giá trị cần điền từ môi trường lab |
|---|---|
| Sender binary version | ... |
| Remote endpoint URL/path/tenant | ... |
| <code>protobuf_message</code> | V1 / V2 / chưa biết |
| <code>send_native_histograms</code> | Có/không, nếu dùng V1 |
| <code>send_exemplars</code> | Có/không |
| <code>metadata_config</code> | Hiệu lực khi dùng V1? |
| Scrape native hist enabled | Có/không, theo từng job |
| Receiver product/release/compatibility matrix | ... |
| Query API đọc remote | ... |

**PASS khi** có ma trận năng lực được ghi rõ bằng bằng chứng, xác định được những điều **chưa biết**, và không thực hiện mutation nào. Status/config có thể chứa remote URLs hoặc thông tin cấu hình nhạy cảm; không dán raw output chứa secrets lên ticket công khai.

## 31. Lab B — Canary v1 và v2 trên hai tenants cô lập

**Mục tiêu:** kiểm tra một receiver thực sự nhận và query được hai Protobuf message formats. **Chỉ thực hành trên sandbox/staging được cấp quyền**, không gửi một batch synthetic trực tiếp vào tenant production hoặc backend chứa SLO quan trọng.

### Điều kiện chuẩn bị

- Một Prometheus sender có version hỗ trợ <code>protobuf_message</code> và v2.
- Một receiver đã xác nhận bản release tương thích v2; TLS/auth hợp lệ.
- Hai tenants hoặc hai receiver instances **cô lập** để không trùng dữ liệu.
- Một job synthetic xuất Counter, Gauge, classic histogram, native histogram và metadata rõ.
- Cửa sổ retention đủ để so query readback và khả năng xoá lab sau thử nghiệm theo runbook.
- Có số liệu CPU, samples/s và log ingestion của cả sender/receiver.

### Cấu hình hai phương án thay thế

**Cấu hình thử v1:**

~~~yaml
remote_write:
  - name: sandbox-v1
    url: https://v1-sandbox.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    metadata_config:
      send: true
      send_interval: 1m
    send_native_histograms: true   # chỉ khi receiver v1 hỗ trợ extension
~~~

**Cấu hình thử v2:**

~~~yaml
remote_write:
  - name: sandbox-v2
    url: https://v2-sandbox.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
~~~

Đây là **hai biến thể cần thử có kiểm soát**, không phải đề xuất cho cả hai cùng ghi vào một tenant. Không triển khai chúng trên receiver production chưa biết khả năng decode.

### Các bước

1. Xác nhận sender và receiver versions, flags/protobuf accepted list.
2. Lấy baseline 5–10 phút trong local TSDB với các test metrics.
3. Dùng <code>promtool check config</code> trên sandbox trước khi reload.
4. Bật duy nhất phương án phù hợp với tenant test, kiểm tra errors/queue lag.
5. Ghi response codes và, với v2 sync receiver, các <code>*-Written</code> headers (qua logs/proxy/receiver instrumentation được phép).
6. Query **raw float values**, classic buckets, native histograms, metadata TYPE/HELP/UNIT và exemplars (nếu có) trên backend.
7. Đối chiếu timestamps/labels và bộ nhãn external replica/cluster.
8. Thử từng kịch bản lỗi **bằng receiver fixture trong lab**, không gây lỗi nhân tạo trên backend chung.
9. Ghi PASS/FAIL theo từng loại dữ liệu, rồi tắt canary/clean sandbox theo quy trình.

### Bảng nghiệm thu

| Đối tượng | Local | Remote v1 | Remote v2 |
|---|---|---|---|
| Gauge float sample | Có | Phải query được | Phải query được |
| Counter float sample | Có | Phải query được | Phải query được |
| Classic <code>_bucket/_sum/_count</code> | Có | Test query | Test query |
| Native exponential histogram | Có nếu bật | Chỉ khi v1 extension được hỗ trợ | Phải test native path |
| NHCB histogram | Có nếu cấu hình conversion | Phải test hoặc conversion được duyệt | Phải test schema |
| Metadata TYPE/HELP/UNIT | Ghi nhận | Kiểm riêng v1 metadata send | Kiểm gắn với v2 series |
| Exemplar trace ID | Nếu có | Kiểm riêng | Kiểm riêng |
| Written-count headers | Không áp dụng query | Không bắt buộc legacy | Kiểm sync v2 |

**PASS cuối cùng:** không có loại dữ liệu bắt buộc nào bị mất hoặc đổi semantics, không có bất thường queue/retry và receiver readback phù hợp với contract.

## 32. Lab C — Kiểm tra native histogram và metadata bằng PromQL

Giả sử ứng dụng có native histogram tên:

~~~text
checkout_request_duration_seconds{service="checkout",environment="lab"}
~~~

Trong Prometheus local và datasource trỏ về backend, so:

~~~promql
# Tốc độ các quan sát trong native histogram.
histogram_count(
  rate(checkout_request_duration_seconds{environment="lab"}[5m])
)

# Trung bình latency theo native histogram:
histogram_avg(
  rate(checkout_request_duration_seconds{environment="lab"}[5m])
)

# p95 tính từ native histogram, aggregation theo service:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(checkout_request_duration_seconds{environment="lab"}[5m])
  )
)
~~~

**Chỉ chạy khi metric thực sự là native histogram**, không dùng các biểu thức này như phép kiểm tra nguồn classic buckets. Với classic histogram, dùng <code>_bucket</code> + <code>le</code> như ở mục 16.

### Phân biệt các lỗi

| Local query | Remote query | Giải thích có thể |
|---|---|---|
| Không có native metric | Không có | Instrumentation/scrape chưa tạo hoặc chưa ingest native histogram |
| Có native metric | Không có | Sender option, v1 extension, receiver không hỗ trợ, write relabeling |
| Có native metric | Có nhưng p95 khác | Bucket schema, reset, query engine, labels, delayed samples |
| Có classic metric | Có classic nhưng thiếu native | Backend đang nhận classic hoặc conversion không bật |
| Có native data + metadata | Có native data, mất HELP/UNIT | Metadata channel/store/read API khác samples |

### Metadata không được chứng minh chỉ bằng p95

Trong Prometheus, API chỉ đọc:

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/metadata' \
  --data-urlencode 'metric=checkout_request_duration_seconds'
~~~

giúp xem metadata **local** nếu endpoint/version hỗ trợ. Backend remote có thể có API khác hoặc không expose metadata qua Prometheus HTTP API; phải dùng đúng read API của backend để chứng minh TYPE/HELP/UNIT đã đi qua remote write.

Với histogram có lưu lượng thấp, <code>rate(histogram[5m])</code> có thể không đủ mẫu; **điều chỉnh thời gian test/cửa sổ theo scrape interval**, đừng kết luận v2 không hỗ trợ chỉ vì query trả <code>No data</code> trong 30 giây đầu.

## 33. Lab D — Cố ý mô phỏng receiver “thành công giả”

Đây là bài **tư duy/kiểm thử trong harness cô lập**; không gửi malformed Protobuf vào public/production endpoint. Một receiver cũ có thể decode nhầm v2 như v1, trả 2xx dù không ghi samples.

**Giả định:**

~~~text
Sender gửi:
  Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
  Payload: 100 float samples + 5 histogram samples

Receiver trả:
  HTTP/1.1 204 No Content
  Không có Samples-Written/Histograms-Written/Exemplars-Written
~~~

**Phân tích:**

1. Đây không phải kết quả pass v2 sync theo kỳ vọng spec vì thiếu written-count headers.
2. Kiểm tra receiver binary có đọc <code>;proto=</code> hay tự decode v1 mọi lần.
3. Kiểm tra raw samples/histograms ở backend theo timestamp và labels.
4. Nếu không có dữ liệu, xác nhận lỗi tương thích; đừng tự gọi thành công chỉ vì 204.
5. Khôi phục sender về message v1 **nếu receiver thực sự hỗ trợ v1** và đã kiểm chứng; hoặc nâng cấp receiver.
6. Giám sát queue/backlog và đánh giá khoảng dữ liệu đã bỏ lỡ để có kế hoạch backfill/restore được backend hỗ trợ.

**So sánh 202:** một receiver async có thể trả 202 mà không có written counts ngay, vì chưa xử lý xong. Khi đó phải giám sát queue nội bộ/async error channel và readback sau ingestion, không đánh đồng với trường hợp 204 sync thiếu headers.

## 34. Lab E — Kiểm tra 400/415/429/5xx qua fixture

Sử dụng test harness hoặc mock receiver **chỉ trong lab** để trả các lỗi có chủ đích; tuyệt đối không làm nghẽn hay gửi malformed requests tới backend production.

| Test case | Receiver phản hồi | Sender cần làm |
|---|---|---|
| Sai protobuf schema hoặc content encoding không được hỗ trợ | 415 | Không coi là success; negotiate/fallback theo spec và implementation |
| Timestamp không hợp lệ/label invalid | 400 | Không retry vô hạn; sửa nguồn hoặc chính sách limits |
| Tạm vượt capacity | 429 | Có thể retry nếu cấu hình và spec phù hợp, dùng backoff |
| Lỗi nội bộ receiver | 5xx | Retry với backoff, theo dõi backlog và giới hạn WAL |
| Ghi toàn bộ đồng bộ thành công | 204/2xx + written counts v2 | Đối chiếu số lượng với input và readback |
| Receiver async đã nhận vào queue | 202 | Không coi là data durability/query readiness; theo dõi xử lý hậu kỳ |

Nếu response không rõ, **không tăng concurrency/retry vô hạn**. Cần phân biệt compatibility error bất biến với transient overload. Một batch bị từ chối do schema mismatch không thể được sửa bằng việc tăng <code>max_shards</code>.

## 35. Queue/WAL và nguy cơ mất dữ liệu khi receiver không tương thích

Trong Prometheus remote write, mỗi destination có một luồng đọc WAL và các shards/queues gửi batches:

~~~text
Local TSDB/WAL
   ↓ reader
Queue Manager cho remote A
   ├── shard 1 ──HTTP POST──> Remote A
   ├── shard 2 ──HTTP POST──> Remote A
   └── shard N ──HTTP POST──> Remote A

Queue Manager cho remote B (nếu cấu hình)
   ├── shard 1 ──HTTP POST──> Remote B
   └── ...
~~~

Nếu remote backend chậm hoặc tạm ngừng:

1. Samples chưa được gửi xếp hàng tại các shards.
2. Prometheus điều chỉnh số shards tùy throughput/backlog trong giới hạn cấu hình.
3. Khi hàng đợi bão hòa, việc đọc WAL cho remote destination có thể bị chặn; backlog tăng.
4. Retries/backoff giải quyết lỗi tạm thời, nhưng **không đảm bảo giữ dữ liệu vô hạn**.
5. Theo tài liệu tuning Prometheus, khi receiver mất kết nối quá lâu (tài liệu mô tả khoảng **2 giờ** trong điều kiện lưu WAL thông thường), dữ liệu WAL cũ có thể được compact/loại khiến mẫu chưa gửi bị mất khỏi remote stream.

Khoảng giữ và hành vi WAL/queue **phụ thuộc phiên bản và cấu hình**; đừng coi “2 giờ” là SLA chung hoặc cam kết có thể requeue sau bất kỳ outage nào. Local TSDB có thể còn dữ liệu theo retention time nhưng remote queue không tự backfill toàn bộ lịch sử đã vượt khả năng replay WAL. Nếu cần bù dữ liệu, cần công cụ/luồng backfill riêng được backend hỗ trợ, có kiểm soát duplicates.

### Tuning không sửa schema mismatch

~~~yaml
remote_write:
  - name: longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    queue_config:
      capacity: 10000
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

Đây là **minh họa các trường tuning**, không phải mặc định đúng cho mọi backend. Tăng <code>capacity</code> và <code>max_shards</code> có thể **tăng RAM**, tăng concurrency và tạo áp lực thêm cho receiver. Không tăng để chữa 400/415 do Protobuf/metadata/histogram incompatibility.

## 36. Self-metrics theo dõi Remote Write

Những metrics Prometheus thường dùng (tên/labels có thể thay đổi theo version):

~~~promql
# Số samples đang pending trong hàng đợi remote write.
prometheus_remote_storage_samples_pending

# Những samples bị lỗi ghi vĩnh viễn hoặc bị từ chối.
rate(prometheus_remote_storage_samples_failed_total[5m])

# Những samples đang được retry.
rate(prometheus_remote_storage_samples_retried_total[5m])

# Samples bị drop (nếu phiên bản xuất metric này).
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Mốc timestamp mới nhất đã đưa vào queue và đã gửi thành công
# nếu các metric queue timestamp tương ứng tồn tại.
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Biểu thức trừ hai metrics timestamps chỉ đúng khi cùng labelsets tương ứng; trong một hệ thống có nhiều remotes/shards, **phải group/match theo label hợp lệ** hoặc dùng dashboard chính thức theo version. Không hiểu một giá trị trừ có nghĩa “đã mất N giây dữ liệu”: đó chỉ là độ trễ giữa mốc gửi và mốc queue đang thấy, chưa chứng minh sample loss.

### Tín hiệu theo loại dữ liệu

- Float samples/s có thể được gửi đủ, nhưng **histograms** và **exemplars** thất bại riêng; cần exporter/receiver metrics phù hợp, written-count v2 và backend readback.
- Metadata TYPE/HELP/UNIT thường không hiện trong sample counters; phải kiểm tra metadata API/backend logs riêng.
- Hàng đợi có thể không tồn tại nếu remote_write cấu hình bị xóa hoặc tên metric đổi theo bản phát hành; thiếu một metric không tự chứng minh queue khỏe.
- High cardinality, series churn và nhiều remote destinations làm tăng bộ nhớ của sender, cần theo dõi heap/CPU/WAL và số shards.

**Không chỉ dùng <code>up</code> của Prometheus để đánh giá Remote Write.** Prometheus có thể scrape local thành công trong khi remote write bị backlog hoặc backend không hiểu histogram v2.

## 37. Quan sát header counts và xác minh bên nhận

Đối với **v2 sync receiver**, một bộ kiểm thử tốt cần thu:

~~~text
Send batch:
  float samples:     200
  histogram samples:  20
  exemplars:           4

Expected receiver response:
  HTTP 204
  Samples-Written: 200
  Histograms-Written: 20
  Exemplars-Written: 4

Readback:
  200 float samples ở đúng timestamps/labels
  20 histogram samples giải mã được
  exemplars có timestamp/traces nếu backend hỗ trợ query
  metadata TYPE/HELP/UNIT đúng metric family
~~~

Đây là **expected fixture**, không phải lời hứa mọi backend sẽ expose trực tiếp một API đếm y hệt. Nếu response có partial counts nhưng trạng thái non-2xx, cần theo cơ chế error handling/retry của spec và backend; đừng tự cộng bù bằng cách gửi lại từng histogram trên production.

### Tại sao phải đọc lại sau khi receiver báo ghi thành công?

Một receiver có thể ghi dữ liệu thành công ở lớp ingestion nhưng Grafana dùng query API khác, index chưa cập nhật, cache stale, retention quá ngắn, truy vấn labels sai hoặc backend chưa hỗ trợ hàm native histogram. Cần đối chiếu **ingest confirmation** và **query correctness**.

Với <code>202 Accepted</code>, readback sau xử lý và giám sát async errors là bắt buộc để đánh giá durability; thiếu written headers tức thời không tự chứng minh lỗi, nhưng cũng không phải PASS.

## 38. Giám sát native histogram không chỉ bằng sample count

Một native histogram sample có thể mang nhiều buckets, không tương đương một float sample về **bytes CPU/network/index**. Ngân sách Remote Write cần tính:

| Khoản | Classic histogram | Native histogram |
|---|---|---|
| Labelsets | Mỗi bucket thường là một series | Một series với histogram buckets trong sample |
| Payload | Nhiều float samples và labels | Histogram encoding với spans/buckets/schemas |
| Cardinality | Tăng theo bucket × labels | Giảm một số labelsets, vẫn có chi phí bucket data |
| CPU sender/receiver | Nhiều series/chunks | Encode/decode histogram, schema conversion |
| Remote query | <code>_bucket</code> + <code>le</code> | Native histogram operators/functions |
| Bộ nhớ/queue | Phụ thuộc series/shard workload | Phụ thuộc số histograms/buckets và receiver support |

Nói “native histogram luôn rẻ hơn 10 lần” là không có cơ sở. Native histogram có thể tiết kiệm đáng kể trong nhiều trường hợp, nhưng phải đo memory, payload bytes, query latency và số buckets thực; một histogram có độ phân giải cực cao vẫn có thể đắt.

### Classic-to-NHCB có thể thay đổi contract query

Nếu Local TSDB từ classic được chuyển sang NHCB, các recording rules dựa trên <code>_bucket</code> có thể không còn input mong muốn. Một hệ thống vừa muốn local native vừa remote classic phải chọn chiến lược chuyển đổi/dual publish với kiểm soát dữ liệu trùng.

Hãy thử cả hai công thức p95 (classic/native) trên staging và xác định **nguồn nào là authoritative** cho dashboard/SLO; không nên sửa một dashboard để âm thầm đổi tập dữ liệu đang đo.

## 39. Bảo mật đường Remote Write

Remote Write thường mang labels về topology, service, namespace, region; exemplars có thể chứa trace identifiers. Đây là dữ liệu vận hành có thể nhạy cảm.

Một cấu hình ý tưởng:

~~~yaml
remote_write:
  - name: private-longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
~~~

**Không viết token thật trong tài liệu hoặc commit.** Dùng cơ chế quản lý secrets và file permissions phù hợp; <code>credentials_file</code>/<code>ca_file</code> phải tồn tại ở filesystem **bên trong container/process** chạy Prometheus. Tùy receiver, có thể cần mTLS, tenant header hoặc OAuth/AWS SigV4, nhưng không tự gán header reserved của Remote Write.

Kiểm tra:

1. HTTPS/TLS certificate được xác thực, không bật <code>insecure_skip_verify</code> để lách lỗi CA trong production.
2. Credentials có ít quyền nhất cho **write** vào tenant phù hợp.
3. URL/headers và secret references không xuất hiện trong logs/tickets công khai.
4. External labels/trace exemplars không chứa PII hoặc tenant IDs vượt chính sách.
5. Rate limits và multi-tenant isolation được test trước khi canary.
6. Receiver endpoint không mở unauthenticated ra Internet.

**Một 401/403 hoặc 429 không phải lý do tắt TLS/auth**. Cần sửa quyền/quota và phối hợp với chủ backend.

## 40. Case study — Local p95 có dữ liệu, remote p95 trống

Một hệ thống dùng:

~~~text
Prometheus sender: hỗ trợ native histogram
Local metric: checkout_request_duration_seconds (native)
remote_write protobuf_message: prometheus.WriteRequest
send_native_histograms: false
Remote backend: chỉ nhận float samples
Grafana local: p95 có data
Grafana long-term: p95 No data
~~~

### Phân tích

1. Ứng dụng có native histogram, Prometheus đã scrape/ingest thành công, nên **local** truy vấn được.
2. Sender chọn message v1 và **không bật gửi native histograms**, nên các histogram samples không đi theo remote write như mong muốn.
3. Backend vẫn có thể nhận Gauge/Counter bình thường, khiến tổng quan remote_write queue không báo lỗi lớn.
4. Grafana long-term đọc một nguồn dữ liệu thiếu histogram, nên p95 trống.
5. Đổi đơn thuần <code>histogram_quantile</code> sang phiên bản classic <code>_bucket</code> không sửa được nếu remote backend **không có các bucket series**.

### Hướng xử lý

- Xác nhận metric type local và receiver capability matrix.
- Nếu receiver hỗ trợ **v1 histogram extension**, canary với <code>send_native_histograms: true</code>, query readback.
- Nếu receiver hỗ trợ **v2**, kiểm thử message <code>io.prometheus.write.v2.Request</code>, headers/metadata và query native p95.
- Nếu receiver chỉ hỗ trợ classic, cân nhắc dual expose hoặc **NHCB-to-classic conversion** khi đúng điều kiện/phiên bản, kèm kiểm soát duplicates.
- Ghi rõ historical gap: bật gửi histogram hôm nay **không tự backfill** toàn bộ lịch sử đã thiếu.
- Giám sát SLO dashboards/alerts ở cả local và remote sau rollout.

Không tuyên bố migration thành công chỉ vì Counter <code>up</code> hoặc <code>http_requests_total</code> xuất hiện ở remote.

## 41. Case study — Metadata mất dù float samples đồng bộ

Giả sử remote backend có:

~~~text
http_requests_total{service="checkout"} 13240
~~~

nhưng danh mục metric của backend không có:

~~~text
TYPE: counter
HELP: Total number of HTTP requests.
UNIT: <not applicable>
~~~

Khả năng:

1. Sender dùng v1 message, <code>metadata_config.send</code> bị tắt.
2. Sender có gửi metadata riêng, nhưng receiver chỉ parse/ingest float samples.
3. Backend lưu TYPE/HELP/UNIT nhưng API/dashboard không expose hoặc cache chưa refresh.
4. Recording rule đã tạo metric mới không có metadata từ exporter.
5. Metric name/type bị gộp mâu thuẫn giữa nhiều nguồn, backend bỏ metadata hoặc cảnh báo.
6. Sender đã chuyển v2, nhưng receiver decode/ghi metadata không đúng contract.

Thứ tự kiểm tra:

- Xem <code>protobuf_message</code> và <code>metadata_config</code> ở **runtime config**.
- Query <code>/api/v1/metadata</code> phía local để biết nguồn metadata thực sự có không.
- Với v1, kiểm tra metadata send path và endpoint/receiver support.
- Với v2, kiểm tra receiver có parse <code>Metadata</code> field, ghi TYPE/HELP/UNIT và query lại.
- Ghi timestamp/labels của cùng metric để tránh so nhầm hai nguồn khác nhau.
- Không sửa source metric thành Gauge chỉ để làm backend nhận dữ liệu; cần giữ đúng semantics Counter.

**Metadata missing khác sample loss.** Đây là một trục nghiệm thu riêng và phải được báo cáo riêng.

## 42. Runbook chuyển Remote Write v1 sang v2

Một quy trình production có cổng dừng:

| Giai đoạn | Hành động | Cổng PASS |
|---|---|---|
| **1. Inventory** | Sender/receiver version, Protobuf message, endpoint, protocol mode | Có matrix và owner hai phía |
| **2. Baseline** | Float/histogram/exemplar/metadata coverage, sample rate, error/lag metrics | Ghi rõ expected data |
| **3. Capacity** | Shards, queue memory, WAL replay, bandwidth, backend rate limits | Có headroom để thử |
| **4. Security** | TLS/auth/tenant isolation, external labels, secrets | Không mở receiver public |
| **5. Canary source** | Synthetic Counter/Gauge/classic/native/NHCB/exemplar | Có test data riêng |
| **6. Backend canary** | Tenant/receiver v2 cô lập, explicit accepted schemas | Không gửi trùng vào production |
| **7. Config** | <code>protobuf_message: io.prometheus.write.v2.Request</code> khi cả hai đầu support | <code>promtool check config</code> PASS |
| **8. Validate wire** | Content-Type/Encoding, written-count headers nếu sync | Không có false success |
| **9. Validate data** | Query samples/hist, TYPE/HELP/UNIT, exemplars/start timestamp nếu cần | Không mất hay đổi semantics |
| **10. Fault test** | 400/415/429/5xx và 202 async nếu có | Retry/fallback được chứng minh |
| **11. Staged rollout** | Chuyển từng nhóm remote/tenant, theo dõi backlog | Errors và queue lag ổn |
| **12. Rollback** | Trở về v1 message nếu backend vẫn hỗ trợ và chưa mất tính năng bắt buộc | Có phương án dữ liệu bị thiếu |
| **13. Handover** | Tài liệu contract, dashboards, runbook, owner | Có audit và quyết định chấp nhận |

### Dừng rollout nếu

- Backend chỉ quảng cáo v2 nhưng **không trả written-count headers trong sync response**.
- Native histogram count trong sender/receiver khác mà không có lý do đã kiểm chứng.
- Metadata TYPE/HELP/UNIT mất hoặc bị đổi kiểu.
- Có 400/415 persistent, queue pending tăng không hồi phục hoặc remote query sai.
- Backend nhận duplicate series do external labels/HA configuration.
- Không có cách theo dõi async processing khi backend trả 202.

### Rollback không phải magic backfill

Nếu đã gửi v2 tới receiver sai trong một khoảng và data mất, đổi lại v1 có thể **ngăn mất dữ liệu mới**, nhưng không tự tái tạo các batches bị bỏ qua. Cần xác định khoảng timestamps, nguồn local còn hay không, rồi dùng cơ chế backfill được backend chấp nhận (nếu có) với kiểm soát duplicates và order. Không giả định remote queue luôn giữ được toàn bộ lịch sử đã mất từ nhiều ngày trước.

## 43. Troubleshooting compatibility theo biểu hiện

| Dấu hiệu | Giả thuyết | Cách xác minh |
|---|---|---|
| HTTP 204 nhưng remote không có float samples | Receiver decode v2 payload như v1, hoặc sai tenant/path | Written-count v2 và query readback |
| HTTP 415 sau bật v2 | Receiver không hỗ trợ Content-Type/schema/mode/encoding | <code>Accept</code>, backend version/docs |
| HTTP 400 với histogram | Receiver không hỗ trợ schema/bucket limits hoặc invalid timestamps | Logs, written counts, isolated fixture |
| HTTP 401/403 | Auth/tenant permission sai | TLS/auth config, receiver audit |
| HTTP 429, queue pending tăng | Rate limit/backpressure | Quota, backoff, lag, shard load |
| HTTP 5xx tăng | Receiver lỗi hoặc quá tải | Logs, retry/queue, recovery capacity |
| Receiver trả 202, query chưa thấy | Async pipeline chưa hoàn tất | Queue nội bộ, eventual ingestion, async errors |
| Float Counter có, native p95 mất | Hist không gửi hoặc không được hỗ trợ | <code>send_native_histograms</code>, v2, receiver readback |
| Native exponential có nhưng NHCB không | Receiver chỉ hỗ trợ một nhóm schema | NHCB fixture riêng, conversion capability |
| Classic hist bị nhân đôi | Gửi classic và NHCB→classic cùng lúc | Write relabel, label identity, duplication |
| Float có nhưng TYPE/HELP/UNIT thiếu | Metadata v1 path riêng hoặc v2 receiver bỏ field | Local/remote metadata API |
| Metadata TYPE mâu thuẫn | Instrumentation nhiều nguồn sai contract | Metric family inventory, ownership |
| Start timestamp rỗng | Sender không có created timestamp hoặc mode không yêu cầu | Wire semantics, receiver requirement |
| Exemplar không tới | Không bật local exemplar/remote option hoặc receiver không hỗ trợ | Exemplar query và config |
| V2 response thiếu mọi written counts | Receiver không implement đúng spec, sai decoder | So response với expected fixture |
| Samples nhận nhưng timestamp lệch 1970 | Seconds bị hiểu như milliseconds | Kiểm protobuf timestamp units |
| Out-of-order errors | Dữ liệu gửi sai thứ tự/HA labels collision | Logs, series identity, timestamp order |
| Query có data nhưng Grafana No data | Datasource, step/labels, query semantics khác | So local/remote query API |
| Queue lag tăng dù HTTP 2xx | Receiver chậm, batch quá lớn, async processing | Sent timestamp/pending/receiver lag |
| Một ngày local có data, remote thiếu | WAL replay window/outage/relabeling | Incident timeline, drop metrics, backups |
| High memory sau thêm remote destination | Queue/series cache/shards tăng | Heap, cardinality, queue configuration |

Nguyên tắc chẩn đoán: **tách transport → Protobuf → data type → metadata → query backend**. Không chỉnh nhiều biến một lúc vì sẽ không biết bước nào khôi phục khả năng tương thích.

## 44. Bài tập tự đánh giá có đáp án

**1. Remote Write có phải Prometheus query API không?**

**Đáp án:** không. Nó là đường **gửi samples** tới receiver; query API và remote read là các đường đọc riêng.

**2. Remote Write 1.0 core cần HTTP method nào?**

**Đáp án:** **POST**, body là Protobuf binary được nén Snappy block.

**3. Timestamp trong Remote Write v1/v2 dùng seconds hay milliseconds?**

**Đáp án:** **Unix milliseconds** trong kiểu <code>int64</code>.

**4. Nếu receiver công bố endpoint <code>/api/v1/write</code>, có chắc phải dùng v1 protobuf không?**

**Đáp án:** không. Path là do receiver chọn; Protobuf schema được nhận diện qua <code>Content-Type;proto=...</code> và khả năng thực tế.

**5. V1 message chuẩn tên là gì?**

**Đáp án:** <code>prometheus.WriteRequest</code>.

**6. V2 message chuẩn tên là gì?**

**Đáp án:** <code>io.prometheus.write.v2.Request</code>.

**7. Chỉ đổi <code>X-Prometheus-Remote-Write-Version: 2.0.0</code> có biến payload v1 thành v2 không?**

**Đáp án:** không. Cần serialize **schema mới** và dùng Content-Type phù hợp; header version không quyết định decoder.

**8. Vì sao receiver v1 cũ có thể trả HTTP 204 khi nhận v2 mà không ghi data?**

**Đáp án:** nó có thể bỏ qua <code>Content-Type;proto=</code> và decode v2 như v1; các field IDs được reserved có thể làm message trông rỗng mà không lỗi decode.

**9. Cách nhận ra sync v2 response có dấu hiệu thành công giả là gì?**

**Đáp án:** 2xx không phải 202 mà thiếu **toàn bộ written-count headers** là dấu hiệu cần điều tra nghiêm trọng; kiểm raw readback.

**10. Ba loại <code>*-Written</code> headers đếm gì?**

**Đáp án:** float Samples, Histogram samples và Exemplars đã ghi thành công.

**11. Nếu response là <code>202 Accepted</code> nhưng không có written counts, có chắc lỗi không?**

**Đáp án:** không. Async receiver có thể chưa tính counts; phải xem pipeline/async errors và readback sau xử lý.

**12. Remote Write v1 có thể gửi native histogram không?**

**Đáp án:** một số sender/receiver hỗ trợ **extension**, ví dụ với <code>send_native_histograms: true</code>. Nhưng v1 core spec không bảo đảm mọi receiver hiểu.

**13. Với message v2, có cần bật <code>send_native_histograms: true</code> trong cấu hình Prometheus hiện hành không?**

**Đáp án:** không. Theo docs config, đây là **no-op** đối với v2: native histogram được gửi khi có dữ liệu và sender/receiver hỗ trợ message v2.

**14. Vậy chỉ bật message v2 có đảm bảo local TSDB đã có histogram không?**

**Đáp án:** không. Exporter/instrumentation và <code>scrape_native_histograms</code> (theo version) phải tạo/nhận histogram trước.

**15. Classic histogram có bao nhiêu series cho một labelset?**

**Đáp án:** nhiều float series cho các <code>_bucket</code>, <code>_sum</code>, <code>_count</code>; số lượng phụ thuộc bucket boundaries.

**16. Native histogram là một sample số float64 đơn giản?**

**Đáp án:** không. Nó là histogram sample có cấu trúc count/sum/buckets/schema, receiver phải decode và lưu như histogram.

**17. NHCB khác histogram exponential ở đâu?**

**Đáp án:** NHCB dùng **custom bucket boundaries**; receiver có thể hỗ trợ một schema native nhưng chưa hỗ trợ NHCB. Phải test riêng.

**18. <code>convert_nhcb_to_classic</code> có chuyển mọi native histogram thành classic không?**

**Đáp án:** không. Theo docs hiện hành đây là tùy chọn **experimental** dành cho NHCB, không phải bộ chuyển đổi tùy ý mọi histogram.

**19. Nguy cơ khi vừa giữ classic buckets vừa convert NHCB thành classic là gì?**

**Đáp án:** có thể **nhân đôi series/samples** hoặc tạo identity conflict; phải kiểm soát write relabel và pipeline.

**20. Metadata TYPE/HELP/UNIT có phải labels định danh series không?**

**Đáp án:** không. Đây là **thông tin mô tả metric family**, khác các label pairs được dùng để định danh.

**21. Tại sao v1 core spec reserved field metadata nhưng Prometheus vẫn có <code>metadata_config</code>?**

**Đáp án:** core spec v1 không bắt buộc metadata trong message cơ bản; triển khai Prometheus có **cơ chế riêng** để gửi metadata, khả năng nhận do backend quyết định.

**22. <code>metadata_config.send: false</code> có tắt metadata của message v2 không?**

**Đáp án:** không theo docs cấu hình hiện hành; với v2 metadata đi cùng message theo cơ chế v2.

**23. V2 có metadata field thì TYPE/HELP/UNIT luôn đủ và đúng?**

**Đáp án:** không. Nguồn có thể không công bố đủ, recording rule không có metadata hoặc các nguồn có type mâu thuẫn.

**24. <code>start_timestamp</code> có giống timestamp của sample không?**

**Đáp án:** không. Nó biểu diễn thời điểm bắt đầu vòng đời cumulative metric khi có, còn sample timestamp là lúc đo giá trị.

**25. Mode nào của v2 yêu cầu start timestamp trên Counter-like types được quy định?**

**Đáp án:** <code>stateless-st</code>; còn <code>none</code> và <code>stateless</code> có ràng buộc nhẹ hơn.

**26. Có nên đặt <code>mode: stateless-st</code> tùy ý trong YAML Prometheus vì spec có mode ấy không?**

**Đáp án:** không. Phải xác minh **sender config schema** của version; spec mô tả wire contract, không đảm bảo một option YAML như thế tồn tại.

**27. V2 spec-rc.7 có cho phép gzip/zstd không?**

**Đáp án:** có, **tùy hỗ trợ của hai đầu**; Snappy block vẫn là bắt buộc hỗ trợ. V1 <code>prometheus.WriteRequest</code> vẫn chỉ Snappy theo hợp đồng.

**28. Nhận 400 với dữ liệu invalid có nên retry vô hạn không?**

**Đáp án:** không. Đây thường là lỗi không thể sửa bằng retry; cần khắc phục dữ liệu, schema, timestamp, label hoặc giới hạn.

**29. Nhận 429 và 5xx khác nhau thế nào trong retry?**

**Đáp án:** v2 spec cho phép sender retry 429 tùy chính sách; 5xx cần retry có **backoff**. Phải theo dõi backlog và TTL WAL.

**30. Tại sao <code>write_relabel_configs</code> không làm exporter giảm lượng dữ liệu tạo ra?**

**Đáp án:** nó chạy trên đường remote write **sau local ingest/external labels**, không thay việc exporter thu/serialize metrics hay Prometheus scrape.

**31. Local Prometheus giữ 15 ngày còn backend giữ 90 ngày. Giảm local retention có tự xóa remote không?**

**Đáp án:** không. Retention của remote storage là phạm vi độc lập, và Remote Write không phải API xóa.

**32. Đổi từ v1 sang v2 rồi p95 biến mất trong 20 phút; rollback có khôi phục 20 phút ấy ngay không?**

**Đáp án:** không chắc. Rollback ngăn mất dữ liệu tiếp theo nếu v1 tương thích; dữ liệu lịch sử đã thiếu cần nguồn backup/remote replay/backfill được hỗ trợ và kiểm tra duplicates.

**33. Khi <code>prometheus_remote_storage_samples_pending</code> tăng, có chứng minh receiver sai Protobuf không?**

**Đáp án:** không. Backlog có thể do rate limit, network, CPU, queue capacity hoặc receiver quá tải. Cần HTTP codes/logs, version và readback để phân loại.

**34. Vì sao <code>up=1</code> không chứng minh remote write thành công?**

**Đáp án:** <code>up</code> mô tả scrape target; remote write là queue/pipeline riêng có thể thất bại trong khi local scrape hoàn toàn khỏe.

**35. Có thể coi v2 là giao thức đã ổn định hoàn toàn vào tháng 12/2026?**

**Đáp án:** không theo tài liệu đã đối chiếu ở thời điểm bài này: spec **2.0-rc.7 (10/2026) còn experimental**. Cần pin phiên bản và regression tests.

## 45. Checklist nghiệm thu giao thức và nội dung

| Nhóm kiểm tra | Điều kiện nghiệm thu |
|---|---|
| **Phiên bản** | Sender/receiver versions, bản spec và feature flags được ghi rõ |
| **Schema** | Đã xác minh <code>prometheus.WriteRequest</code> hoặc <code>io.prometheus.write.v2.Request</code> mà receiver nhận |
| **Content-Type** | Có <code>;proto=</code> đúng cho v2; không decode nhầm schema |
| **Encoding** | Snappy block; gzip/zstd chỉ dùng trên v2 với backend hỗ trợ |
| **Transport** | Endpoint/path, POST, TLS/auth và tenant chính xác |
| **Float** | Counter/Gauge samples đọc được với timestamps/labels đúng |
| **Native hist** | Có đủ instrumentation, scrape setting, sender/receiver support |
| **NHCB** | Custom bucket schema đã kiểm trên backend |
| **Classic hist** | <code>_bucket/_count/_sum</code> không thiếu/nhân đôi |
| **Metadata** | TYPE/HELP/UNIT của các metric được đo là nhất quán và readback được |
| **V1 metadata** | Có cơ chế metadata riêng và backend thực sự hỗ trợ |
| **V2 metadata** | Receiver parse/truy vấn Metadata field của TimeSeries |
| **Start timestamp** | Chính sách cumulative metrics/mode đã thống nhất, không bịa timestamp |
| **Exemplars** | Gửi và query được khi cần, trace labels không chứa PII |
| **Written headers** | Sync v2 trả counts phù hợp; không nhận false success |
| **Async 202** | Có kênh giám sát lỗi hậu kỳ và readback eventual |
| **Partial writes** | 400/415/429/5xx/retry được thử bằng fixture |
| **WAL/queue** | Pending, failed/retried/dropped, queue lag ở trong budget |
| **Labels/HA** | External labels/replica labels đúng hợp đồng dedup |
| **Performance** | Payload, CPU/RAM, shards/remote write bandwidth được benchmark |
| **Storage/query** | Remote retention và query path phù hợp Grafana/SLO |
| **Security** | Secret/TLS/tenant isolation phù hợp, không public endpoint |
| **Canary** | Thử trên tenant cô lập, có baseline và expected output |
| **Rollback** | V1 compatibility/receiver upgrade và backfill plan có owner |
| **Change record** | Ghi ảnh hưởng dữ liệu cũ, cảnh báo, dashboard và kết quả test |

## 46. Tài liệu tham khảo chính thức

Ưu tiên đọc **tài liệu tương ứng với release sender/receiver đang chạy**, thay vì giả định <code>latest</code> đã triển khai vào toàn bộ hệ thống:

- [Prometheus — Remote-Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): đặc tả xuất bản 4/2023 về HTTP POST, Protobuf <code>prometheus.WriteRequest</code>, Snappy block, timestamp milliseconds, headers và compatibility.
- [Prometheus — Remote-Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): bản 2.0-rc.7 tháng 10/2026, <code>io.prometheus.write.v2.Request</code>, symbol table, metadata, start timestamp, histogram, exemplars, modes, compression, written-count headers và error/partial-write semantics.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>remote_write</code>, <code>protobuf_message</code>, <code>send_native_histograms</code>, <code>metadata_config</code>, <code>send_exemplars</code>, <code>convert_nhcb_to_classic</code>, <code>queue_config</code>, <code>write_relabel_configs</code> và external labels.
- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): hỗ trợ từ các phiên bản Prometheus, native exponential histograms, NHCB, scraping, remote write và PromQL.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): cơ sở classic/native histogram, bucket và truy vấn quantile.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, queues/shards, backlog, memory, capacity, retries và rủi ro mất samples.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/write</code> receiver, <code>/api/v1/metadata</code>, query/readback và API status.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): <code>--web.enable-remote-write-receiver</code>, danh sách accepted Protobuf messages và các flags liên quan.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB WAL, remote write/read, retention, sự khác nhau giữa local và remote backend.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>histogram_quantile</code>, <code>histogram_avg</code>, <code>histogram_count</code>, <code>rate</code> trên native histogram.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): thiết kế labels/metadata, tránh cardinality và type conflicts.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): bảo mật endpoint và dữ liệu vận hành.
- [Prometheus — Integrations](https://prometheus.io/docs/operating/integrations/): hệ sinh thái backends/receivers; phải đối chiếu tài liệu riêng của mỗi sản phẩm về Remote Write v2 và histogram support.

**Các số lượng samples, URLs <code>*.example.internal</code>, tên tenants/metrics, response headers và ví dụ lỗi trong bài là fixture minh họa.** Không có lần POST Remote Write, thay đổi receiver flags, TLS/auth hoặc TSDB production nào được thực hiện trong quá trình viết tài liệu.

## 47. Kết luận

Khả năng tương thích Remote Write **không thể được đánh giá bằng một HTTP 2xx duy nhất**. Remote Write 1.0 dùng <code>prometheus.WriteRequest</code> và Snappy block, có nền tảng receiver rộng nhưng native histogram/metadata phần lớn phụ thuộc các extensions và cơ chế riêng của triển khai. Remote Write 2.0 đề xuất <code>io.prometheus.write.v2.Request</code> với symbol table, metadata, native histograms, exemplars, start timestamp và headers xác nhận số lượng ghi; song bản đặc tả 2.0-rc.7 tháng 10/2026 vẫn ở trạng thái experimental.

Một hệ thống được coi là **tương thích thực sự** khi sender và receiver thống nhất Content-Type/Encoding/Protobuf, cùng chấp nhận các loại dữ liệu đang dùng, trả semantics ghi hợp lệ, và người vận hành **query đọc lại được** float samples, histogram distribution, metadata TYPE/HELP/UNIT cùng exemplars khi cần. Native histogram còn đòi đủ điều kiện **instrumentation → scrape → TSDB local → remote sender → receiver → query engine**; chuyển sang v2 không tự biến classic histogram thành native, không tự tái tạo metadata còn thiếu ở nguồn.

Trong vận hành, hãy dùng **canary tenant cô lập, ma trận phiên bản, written-count headers, queue/WAL metrics, thử 400/415/429/5xx và backend readback** trước khi rollout. Khi receiver chỉ hỗ trợ v1 hoặc classic histogram, chọn nhánh tương thích/convert có kiểm soát; không sửa headers tùy tiện hoặc lặp retries để che schema mismatch. **Rollback ngăn lỗi phát sinh tiếp nhưng không tự phục hồi khoảng dữ liệu remote đã mất**. Giữ hợp đồng dữ liệu và bằng chứng readback rõ ràng là cách bảo vệ Grafana, recording/alerting rules và độ tin cậy của các báo cáo SLO dài hạn.
