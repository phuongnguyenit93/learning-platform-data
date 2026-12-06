# Nhận remote write khi bật khả năng tương ứng và giới hạn sử dụng

## 1. Tình huống: Prometheus có thể nhận samples từ một Prometheus khác không?

Một đội vận hành có hai Prometheus:

- **Sender:** scrape metrics từ dịch vụ checkout tại `/metrics`.
- **Receiver:** một Prometheus khác, được yêu cầu nhận dữ liệu đã thu thập để kiểm tra liên thông và thử truy vấn tập trung trong lab.

Họ định cấu hình:

~~~yaml
remote_write:
  - url: http://receiver:9090/api/v1/write
~~~

trên **sender**, nhưng khi thử chạy lại thấy lỗi HTTP hoặc không tìm thấy series trên **receiver**. Một thành viên đề xuất “thêm `remote_write` vào receiver”; người khác nghĩ chỉ cần mở port 9090 và gửi JSON bằng `curl`. Cả hai đều chưa phân biệt **đầu gửi** với **đầu nhận**, **giao thức remote write** với **Prometheus HTTP query API**, và **khả năng nhận dữ liệu** với **năng lực vận hành như hệ thống lưu trữ phân tán**.

Prometheus có thể nhận HTTP remote write **khi chức năng nhận được bật rõ ràng**. Nhưng chính tài liệu Prometheus cảnh báo receiver tích hợp **không phải đường ingest hiệu quả để thay thế scrape**, và **không phù hợp để biến Prometheus thành một máy chủ metrics push-based tổng quát quy mô lớn**. Hãy dùng nó thận trọng cho các trường hợp khối lượng thấp, thử nghiệm, tích hợp cụ thể; với nhu cầu remote ingestion/retention tập trung quy mô lớn cần chọn backend được thiết kế tương ứng ([Prometheus HTTP API — Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

Bài thuộc chương **Lưu trữ từ xa**, module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ time series, scrape, discovery, relabeling, PromQL, recording/alerting rules, lưu trữ TSDB đến Grafana, cardinality và tối ưu hiệu năng.

**Mục tiêu sau bài:**

1. Giải thích đúng đường dữ liệu **sender → remote write protocol → receiver → local TSDB của receiver**.
2. Bật receiver bằng `--web.enable-remote-write-receiver`; xác định endpoint `POST /api/v1/write`.
3. Viết sender `remote_write` có `write_relabel_configs` giới hạn dữ liệu và nhãn định danh nguồn.
4. Phân biệt Remote Write v1/v2, protobuf message, headers/encoding và kiểm tra tương thích.
5. Kiểm chứng bằng PromQL trên hai Prometheus, thay vì chỉ đọc HTTP status.
6. Theo dõi sender queue, retry, backlog, lỗi gửi; đọc receiver HTTP/TSDB signals.
7. Hiểu các giới hạn: timestamp, sample conflict, HA/dedup, cardinality, retention, bảo mật, network và khả năng khôi phục.
8. Hoàn thành lab Docker Compose cục bộ với một exporter, một sender và một receiver.
9. Đưa ra quyết định khi nào dùng receiver tích hợp và khi nào phải dùng backend remote storage chuyên dụng.

## 2. Trước tiên phải phân biệt năm cơ chế thường bị gọi chung là “push”

| Cơ chế | Bên thực hiện | Dữ liệu đi vào đâu? | Có thay thế được scrape truyền thống không? |
| --- | --- | --- | --- |
| **Prometheus scrape** | Prometheus chủ động GET `/metrics` | TSDB của Prometheus đang scrape | **Cơ chế thu thập chủ đạo** cho phần lớn metrics |
| **Remote write sender** | Prometheus hoặc một sender tương thích POST theo protocol | Một remote write receiver/backend | Không tự thu thập từ app; dữ liệu phải có nguồn |
| **Prometheus remote write receiver** | Prometheus nhận POST khi bật flag | **Local TSDB** của chính receiver | **Không** nên dùng làm generic push-ingestion backend |
| **Pushgateway** | Batch job đẩy một nhóm metrics lên Pushgateway; Prometheus scrape Pushgateway | TSDB qua lần scrape tiếp theo | Dùng cho một số **short-lived service-level batch jobs**, không cho mọi instance |
| **OTLP metrics receiver** | OpenTelemetry sender dùng OTLP protocol | Endpoint OTLP của receiver hỗ trợ | **Giao thức khác** Remote Write; cần cấu hình/flag riêng |

Ngoài ra có **remote read**, không phải remote write:

- `/api/v1/query` và `/api/v1/query_range`: Prometheus HTTP API **đọc kết quả PromQL**.
- `/api/v1/read`: API **remote read** dành cho những client hiểu giao thức remote read.
- `/api/v1/write`: **remote write receiver endpoint**, chỉ nhận samples qua protocol tương ứng khi được bật.
- `/api/v1/otlp/v1/metrics`: OTLP write receiver endpoint khi tính năng đó được bật; **không** gửi remote-write protobuf vào đây.

Prometheus hỗ trợ các tích hợp remote storage dưới nhiều hình thức đọc/ghi riêng biệt, nhưng remote read còn có giới hạn vì dữ liệu raw được tải về nơi thực thi PromQL ([Prometheus Storage](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations)).

### 2.1. Vì sao không đưa ứng dụng gửi JSON vào /api/v1/write?

Remote write là **giao thức nhị phân** dùng Protocol Buffers và nén theo yêu cầu phiên bản giao thức, không phải một REST API chấp nhận:

~~~json
{"name":"requests_total","value":100}
~~~

Không sử dụng payload JSON trên như thử nghiệm hợp lệ. Việc gửi một POST không đúng format rồi nhận HTTP lỗi **không chứng minh receiver hỏng**; nó chứng minh request không tương thích giao thức.

### 2.2. Khi nào mô hình “Prometheus A đẩy sang B” có ý nghĩa?

Các trường hợp hẹp thường hợp lý hơn:

- Lab học giao thức, chứng minh tính tương thích và các giới hạn.
- Một cầu nối tương thích remote write với **khối lượng thấp và kiểm soát rõ ràng**, sau khi đánh giá rủi ro.
- Thử nghiệm/canary receiver và kiểm tra data contract trước khi gửi sang backend remote storage chuyên dụng.

Không nên khởi đầu bằng mục tiêu “mọi ứng dụng của toàn công ty sẽ POST vào một Prometheus” hoặc “dùng Prometheus receiver làm hệ thống ingest multi-tenant không giới hạn”.

## 3. Kiến trúc và đường đi của một sample

~~~mermaid
flowchart LR
    E["Exporter /metrics"] -->|"GET scrape"| S["Sender Prometheus"]
    S --> H1["Sender local Head / WAL"]
    H1 --> Q["Remote-write queue / shards / retry"]
    Q -->|"HTTP POST protobuf"| R["Receiver: /api/v1/write"]
    R --> V["Validate / append remote samples"]
    V --> H2["Receiver local TSDB Head / WAL / blocks"]
    H2 --> P["PromQL trên receiver"]
    P --> G["Grafana / operator"]
    S --> PS["PromQL trên sender (local)"]
~~~

**Điểm mấu chốt:** sender và receiver là **hai Prometheus độc lập với hai TSDB khác nhau**. Bật receiver không làm các TSDB tự đồng bộ hai chiều; sender phải có cấu hình gửi, network và credentials đúng, còn receiver phải nhận và ghi thành công.

### 3.1. Mốc thời gian một mẫu mới

~~~text
10:00:00  Exporter phát demo_requests_total=100
10:00:00+ Sender scrape, tạo sample trong local TSDB
10:00:xx Sender remote write đọc data cần gửi qua WAL/queue
10:00:xx Sender gửi một batch protobuf nén tới receiver
10:00:xx Receiver kiểm tra request, append samples vào TSDB riêng
10:00:xx Query trên receiver thấy samples sau khi ingest thành công
~~~

Các mốc `xx` thay đổi theo batching, network, queue, retries và receiver load. **Remote write thường bất đồng bộ** với scrape: một mẫu có thể query được trên sender trước khi xuất hiện trên receiver. Độ trễ đó không tự chứng minh mất mẫu.

### 3.2. Không phải “bản sao block TSDB”

Remote write truyền **samples/metadata theo giao thức**; không sao chép trực tiếp các thư mục block ULID, WAL segment hay `chunks_head` từ disk sender sang disk receiver. Receiver tự lập **local Head/WAL/chunks/blocks** cho những series nó chấp nhận.

Hệ quả:

- Retention của **sender** và **receiver** có thể khác nhau.
- Recording rules/alerting rules không tự được sao chép dưới dạng rule files.
- Grafana query sender và Grafana query receiver có thể khác vì shipping lag, write relabeling và data retention.
- Remote write **không tự backfill** dữ liệu lịch sử chưa được gửi trước khi cấu hình endpoint.
- Receiver không tự có `up` cho scrape target của sender nếu series ấy bị write relabel filter loại; và ngay cả khi nhận được `up`, nó chỉ phản ánh scrape success tại sender trong timestamps đã nhận.

### 3.3. Tại sao sender có queue và receiver có TSDB?

Sender phải chịu network/receiver downtime mà không khóa toàn bộ scrape pipeline ngay lập tức; queue/batches/retries giúp gửi bất đồng bộ, có bộ đệm và giới hạn. Receiver chịu trách nhiệm **append samples hợp lệ** vào TSDB riêng.

Điểm nghẽn có thể xuất hiện ở cả hai bên:

| Bên | Bottleneck ví dụ | Dấu hiệu |
| --- | --- | --- |
| Sender scrape | Exporter timeout / sample volume lớn | `up=0`, scrape duration, missing raw samples |
| Sender remote queue | Receiver chậm, pending tăng | Queue pending, send retries, lag |
| Mạng | DNS, TLS, proxy, packet loss | Errors/timeouts, egress drop |
| Receiver HTTP/API | Không bật route, unauthorized, overload | HTTP 404/405/401/429/5xx theo hoàn cảnh |
| Receiver TSDB | Out-of-order, duplicate, disk full, series churn | Rejected writes, append errors, Head pressure |
| Receiver query | Queries nặng, retention thấp | Query slow, historical No data |

Không kết luận “receiver hoạt động khỏe” chỉ vì HTTP health endpoint trả 200; phải kiểm tra **có series được gửi và lưu đúng, không tăng backlog, truy vấn đúng nhãn**.

## 4. Bật chức năng nhận remote write đúng chỗ

### 4.1. Cờ bắt buộc ở tiến trình receiver

Prometheus cung cấp receiver tích hợp qua startup flag:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --web.enable-remote-write-receiver
~~~

Khi bật, endpoint nhận là:

~~~text
POST /api/v1/write
~~~

**Đây là flag của tiến trình**, không phải một block `remote_write:` trong YAML của receiver. `remote_write:` chỉ cấu hình Prometheus **gửi** đi. Nếu muốn bật/tắt flag, cần cập nhật startup arguments và restart/process rollout; chỉ reload một YAML scrape config sẽ không tự thêm startup flag.

Theo tài liệu chính thức, receiver tích hợp được giới thiệu từ Prometheus 2.33 và mặc định route nhận không được bật. Các phiên bản mới còn có flag để lựa chọn protobuf messages được chấp nhận, vì vậy **hãy kiểm tra `prometheus --help` trên chính image/version triển khai** ([Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/); [HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

### 4.2. Kiểm tra phiên bản và startup arguments

~~~bash
prometheus --version
prometheus --help
~~~

Trong Docker:

~~~bash
docker compose exec receiver prometheus --version

docker compose exec receiver prometheus --help
~~~

Tìm các flags liên quan:

~~~text
--web.enable-remote-write-receiver
--web.remote-write-receiver.accepted-protobuf-messages
~~~

Flag thứ hai có thể có hoặc không tùy phiên bản. **Không** ép một flag mới vào image cũ nếu `--help` không nhận ra nó; ứng dụng có thể không khởi động. Khi thay format Remote Write v1 ↔ v2, phải test sender/receiver tương thích thay vì giả định cả hai hỗ trợ mọi protobuf message.

### 4.3. Receiver nên có TSDB riêng

Ví dụ `receiver.yml` tối thiểu trong lab:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

Đây chỉ là self-scrape để theo dõi receiver. **Không** khai báo `remote_write:` ngược về sender nếu không có nhu cầu rõ ràng, vì có nguy cơ gửi vòng lặp/duplicate và tăng traffic không kiểm soát.

Receiver phải có **data directory/volume riêng**; tuyệt đối không cho sender và receiver cùng ghi một thư mục TSDB local. Cần retention, disk headroom và giới hạn resource phù hợp dù receiver nhận rất ít samples.

### 4.4. Mở cổng không đồng nghĩa bật receiver

Một Prometheus với port 9090 mở nhưng **không** có `--web.enable-remote-write-receiver` vẫn có thể phục vụ query UI/health nhưng **không nhận remote write**. Kiểm tra:

1. Container/pod thực sự có startup flag.
2. Sender trỏ đúng hostname, port, path `/api/v1/write`.
3. Proxy/ingress không rewrite path hoặc chặn HTTP POST.
4. Protocol message phù hợp và receiver có quyền ghi TSDB.
5. Query trên receiver xác nhận sample đi vào.

**Không thử bằng cách gửi HTTP POST JSON hoặc gói protobuf tự chế vào production.** Dùng một sender tương thích và metric thử nghiệm có label rõ để đánh giá toàn bộ đường đi.

## 5. Remote Write v1/v2: đúng protobuf quan trọng hơn tên URL

### 5.1. Giao thức trên HTTP, không phải PromQL

Remote write truyền **Protobuf messages được nén**, thường bằng HTTP POST, kèm headers về loại message/giao thức. V1 truyền kiểu `prometheus.WriteRequest`; v2 sử dụng `io.prometheus.write.v2.Request` với cách biểu diễn hiệu quả hơn và thêm khả năng metadata/histogram/start timestamp theo hỗ trợ của implementation. Các chi tiết encoding và negotiation phải tuân theo specification tương ứng ([Remote Write v1 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/); [Remote Write v2 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)).

~~~text
Sender                                    Receiver
  | POST /api/v1/write                     |
  | Content-Type: application/x-protobuf   |
  | Content-Encoding: snappy               |
  | X-Prometheus-Remote-Write-Version: ... |
  | [binary compressed Protobuf body]      |
  +--------------------------------------->|
  |                                        | decode / validate / append
  |<----------- HTTP response ------------|
~~~

Sơ đồ minh họa request v1 phổ biến; **headers chính xác khác giữa v1 và v2**. Remote Write 2.0 còn có các response headers/acknowledgement semantics riêng, không nên suy luận từ một HTTP 2xx đơn lẻ là mọi sample mong muốn đã được ghi thành công nếu sender/receiver chưa thống nhất protocol.

### 5.2. Tương thích message format

| Message | Tên Protobuf | Khi nào dùng |
| --- | --- | --- |
| **V1 / truyền thống** | `prometheus.WriteRequest` | Lab tương thích rộng; chỉ dùng khi cả hai đầu hỗ trợ |
| **V2** | `io.prometheus.write.v2.Request` | Khi receiver và sender cùng hỗ trợ/đã test, cần khả năng mới của giao thức |

Trong Prometheus `remote_write`, các phiên bản hiện đại có trường:

~~~yaml
remote_write:
  - url: https://receiver.example.invalid/api/v1/write
    protobuf_message: prometheus.WriteRequest
~~~

Khi cân nhắc v2:

~~~yaml
# VÍ DỤ TÙY CHỌN, CHỈ DÙNG SAU KHI XÁC NHẬN RECEIVER HỖ TRỢ V2.
remote_write:
  - url: https://receiver.example.invalid/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
~~~

Đặt `protobuf_message` thay đổi **định dạng request**, không tự bật endpoint nhận của Prometheus. Theo tài liệu hiện hành, cấu hình sender có thể chọn cả hai tên trên; phải đối chiếu server version và receiver capability ([Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)).

### 5.3. Accepted messages có thể bị giới hạn riêng

Tài liệu command-line Prometheus mới có flag:

~~~text
--web.remote-write-receiver.accepted-protobuf-messages
~~~

và nêu danh sách message formats được nhận. Ở phiên bản tài liệu được kiểm tra, giá trị mặc định chỉ bao gồm `prometheus.WriteRequest`. Vì thế **không** suy rằng một receiver được bật route tự động nhận được `io.prometheus.write.v2.Request` ([Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)).

Trong lab bài này, **sender dùng v1** để tránh phụ thuộc việc bật v2. Nếu production muốn dùng v2, hãy xác nhận cú pháp flag và giá trị hỗ trợ qua `prometheus --help` của phiên bản đang triển khai, cấu hình accepted formats tương ứng, test request/response thực rồi mới canary traffic.

### 5.4. Những hiểu nhầm giao thức cần tránh

- **HTTP 200 ≠ mọi series ở mọi thời điểm đã có trong dashboard**; kiểm tra labels, time window, shipping lag và remote ingestion count.
- **HTTP 404/405** thường liên quan endpoint/path/method/enablement, nhưng status cụ thể tùy version/proxy; không dùng mã này làm chẩn đoán duy nhất.
- **HTTP 4xx** có thể do auth, malformed/unsupported message hoặc timestamp/ingestion rejection; xem response/logs.
- **HTTP 5xx/timeout** có thể do receiver/storage/network; sender thường retry theo cơ chế queue, nhưng độ bền backlog có giới hạn.
- **V1/v2 headers** khác nhau; không tự sửa Content-Type khi dùng Prometheus sender vì nó tự thực hiện serialization.
- **Remote write không phải OpenMetrics exposition text**, cũng không phải push HTTP JSON.

## 6. Cấu hình sender: URL, write relabel và nguồn gốc nhãn

### 6.1. Sender phải tự có nguồn dữ liệu

Một Prometheus **đang scrape exporter** có thể gửi những samples đã ingest tới receiver:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: checkout-lab
    replica: sender-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

remote_write:
  - name: checkout-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_.*'
        action: keep
~~~

Giải thích:

- `scrape_configs` vẫn là **nguồn dữ liệu** của sender.
- `remote_write.url` trỏ tới **endpoint receiver**; trong Docker Compose, `receiver` là DNS nội bộ.
- `protobuf_message` ở đây chọn v1 cho lab; kiểm tra tương thích thật.
- `write_relabel_configs` được áp dụng **trước khi gửi ra remote endpoint**, không xóa các samples đã tồn tại trong TSDB local sender.
- `external_labels` giúp nguồn từ sender này được phân biệt trong hệ thống remote; chúng được áp dụng cho remote write **trước write relabeling** (nếu label tương ứng chưa có), theo cấu hình chính thức.
- `name` giúp đọc metrics/logs riêng từng remote write destination nếu phiên bản hỗ trợ.

Tài liệu Prometheus mô tả `write_relabel_configs` như bộ lọc trước khi gửi và nhấn mạnh external labels được xét trước bước lọc này ([Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)).

### 6.2. Không nhầm ba điểm relabel

~~~mermaid
flowchart TD
    T["Service discovery targets"] --> TR["relabel_configs: target relabel"]
    TR --> SCR["Scrape /metrics"]
    SCR --> MR["metric_relabel_configs: trước local TSDB"]
    MR --> LOC["Local sender TSDB"]
    LOC --> EL["external_labels cho external systems"]
    EL --> WR["write_relabel_configs: trước remote send"]
    WR --> REM["Remote write queue → receiver"]
~~~

| Giai đoạn | Lúc tác động | Có ảnh hưởng local TSDB của sender? | Có thể giảm remote egress? |
| --- | --- | --- | --- |
| `relabel_configs` | Trước scrape, trên targets | Có thể bỏ hẳn target | Có, nếu bỏ target |
| `metric_relabel_configs` | Sau scrape, trước ingest | **Có**, samples bị drop không ingest | Có, vì không còn sample cần gửi |
| `write_relabel_configs` | Sau ingest, trước gửi remote | **Không xóa local samples** | **Có**, chỉ gửi samples match |

Nếu mục tiêu chỉ là gửi `checkout_*` lên receiver để lab, `write_relabel_configs` là lựa chọn thích hợp. Nếu mục tiêu giảm toàn bộ network/parse của exporter, viết thêm write relabel không giải quyết phần đó.

### 6.3. External labels và kiểm soát collisions

Nếu sender A và sender B cùng có:

~~~text
requests_total{job="checkout",instance="api:8000"} @ t=100
~~~

và đều remote write vào receiver, **nếu cuối cùng bộ labels giống nhau**, receiver thấy chúng là **một series**, không biết chúng đến từ hai writers. Khi timestamps trùng hoặc lệch thứ tự, có thể phát sinh conflicts/out-of-order.

Tạo identity rõ:

~~~yaml
global:
  external_labels:
    cluster: cluster-west
    replica: a
~~~

Trên replica khác, dùng `replica: b`. **Nhưng:** label `replica` giúp tránh samples xung đột tại receiver bằng cách tạo **hai series khác nhau**, không phải tự dedup chúng thành một series. Nếu cần global queries không đếm đôi hai HA replicas, một query layer/backend có semantics dedup hoặc một chiến lược chuyển/routing dữ liệu phù hợp là cần thiết.

### 6.4. Không mở vòng lặp remote write

Mô hình nguy hiểm:

~~~text
Sender A --remote_write--> Prometheus B
Prometheus B --remote_write--> Prometheus A
~~~

Nếu cả hai tiếp tục gửi những samples đã nhận (và write relabeling không phân biệt nguồn), lưu lượng/series có thể bị gửi lặp vòng và gây sample conflicts/queue pressure. **Không tự tạo liên kết hai chiều** chỉ để “đồng bộ TSDB”. Thiết kế một chiều có owner rõ hoặc dùng backend chuyên dụng khi cần fan-in/fan-out.

## 7. Receiver nhận cái gì và không nhận cái gì?

### 7.1. Định danh sample cuối cùng tại receiver

Một remote sample có:

1. Metric name `__name__`.
2. Bộ labels **sau** external labels và write relabeling.
3. Timestamp, thường biểu diễn theo epoch milliseconds trong protobuf.
4. Value float hoặc kiểu sample/histogram theo format và khả năng receiver.

Receiver lập series trong TSDB của nó dựa trên **metric name + labels cuối cùng**. Không có khái niệm “sender container ID” tự động nằm ngoài labels để tách samples đến từ hai nguồn.

### 7.2. Trạng thái timestamp và Counter

Ví dụ series:

~~~text
t=100s, value=1000
t=115s, value=1020
t=130s, value=15     (Counter reset của ứng dụng)
t=145s, value=44
~~~

Timestamps vẫn tăng: đây là **Counter reset hợp lệ**. Receiver lưu raw values và query `rate()` có thể xử lý reset nhận diện được. Receiver **không** tự đổi Counter thành tốc độ hoặc nối values sau restart.

### 7.3. Out-of-order và duplicate samples

Ví dụ xung đột:

~~~text
Series identity giống nhau:
sender A gửi t=100, value=10
sender B gửi t=100, value=11      -> duplicate timestamp, value khác
sender A gửi t=115, value=15
sender B gửi t=110, value=12      -> sample đến muộn, out-of-order
~~~

TSDB thường kiểm tra thứ tự timestamp và xung đột tại một identity. Cơ chế chấp nhận out-of-order có thể có **cấu hình giới hạn theo phiên bản**, không có nghĩa mọi samples đến muộn hoặc duplicate conflict đều được chấp nhận. Receiver có thể từ chối request/part of ingestion tùy protocol và lỗi; sender cần phân loại phản hồi.

Hành động đúng:

- Xác minh hai senders có đang vô tình xuất cùng labels?
- Kiểm tra `external_labels`, job/instance labels, relabeling và HA topology.
- So clock/NTP và timestamp của metrics, đặc biệt nếu source tự gắn timestamps.
- Kiểm tra WAL/retry order, restart và backlog.
- Không bật out-of-order window quá rộng hay đổi timestamp tùy tiện để che lỗi identity.

### 7.4. Timestamp quá xa tương lai/quá cũ

Receiver local TSDB có các quy tắc chấp nhận timestamps phù hợp Head và giới hạn ghi. Dữ liệu đẩy từ source với timestamp sai, hoặc dữ liệu rất cũ do backlog, có thể bị từ chối. **Tăng retention 30 ngày không đảm bảo receiver có thể ingest arbitrary historic timestamps** vào Head. Retention quy định lúc nào dữ liệu được giữ/xóa, còn quy tắc append timestamp là vấn đề khác.

Khi một số series không thấy trên receiver:

~~~promql
# Kiểm tra sample cuối của series cần tìm (nếu có).
timestamp(demo_remote_requests_total)

# Kiểm tra giờ hiện tại.
time()

# Nếu series tồn tại, tuổi sample tại query instant.
time() - timestamp(demo_remote_requests_total)
~~~

Chú ý `timestamp(metric)` ở instant query chỉ có kết quả cho series còn đủ gần theo lookback/staleness semantics; nếu series đã stale, có thể cần truy vấn range và điều tra HTTP logs.

### 7.5. Native histograms, exemplars và metadata

Các kiểu dữ liệu không phải float samples thông thường có hỗ trợ **phụ thuộc vào giao thức, flags, phiên bản và TSDB/receiver**:

- Classic histogram là nhiều float Counter series `_bucket`, `_sum`, `_count`.
- Native histogram sử dụng native histogram sample type; sender/receiver phải hỗ trợ format và cấu hình tương ứng.
- Exemplars có khả năng mang trace references và có các yêu cầu cấu hình, lưu trữ và protocol khác nhau.
- Metadata (type, help, unit) có thể được truyền theo phiên bản/protobuf message; nhận sample thành công không tự chứng minh metadata được lưu/truy vấn như mong đợi.
- Remote Write v2 hỗ trợ khả năng truyền metadata và native histograms rộng hơn v1, nhưng **không** có nghĩa mọi receiver mặc định chấp nhận v2.

Hãy làm phép thử có dữ liệu thật ở **sender và receiver**, rồi đối chiếu query tương ứng trước khi bật native histograms/exemplars trong production.

### 7.6. Receiver không chạy recording rules “của sender”

Sender có:

~~~yaml
groups:
  - name: checkout-rules
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

Nếu sender remote write cả recorded series `service:checkout_requests:rate5m`, receiver có thể **nhận recorded samples như một metric**. Nhưng receiver không tự lấy/cài đặt file `checkout-rules.yml`; muốn nó đánh giá rules riêng thì phải cấu hình rule files trên receiver. Nếu cả hai cùng đánh giá một rule và ghi vào cùng series identity, nguy cơ trùng/khác timestamp và double counting tăng.

## 8. Queue, WAL và giới hạn “gửi rồi chắc chắn sẽ tới”

### 8.1. Remote write gửi bất đồng bộ

Prometheus sender thường dùng các queues/shards đọc dữ liệu cần gửi từ WAL, buffer trong bộ nhớ, gửi theo batches, và retry khi gặp lỗi tạm thời. Mô hình:

~~~mermaid
flowchart LR
    WAL["Sender WAL"] --> R["Remote-write WAL reader"]
    R --> Q1["Shard queue 1"]
    R --> Q2["Shard queue 2"]
    R --> Q3["Shard queue N"]
    Q1 --> SEND["HTTP batches / retries"]
    Q2 --> SEND
    Q3 --> SEND
    SEND --> RECV["Receiver /api/v1/write"]
~~~

Một remote endpoint chậm có thể làm queue pending tăng; tăng số shards có thể giúp throughput trong **một số trường hợp**, nhưng cũng tăng memory/concurrency và có thể overload receiver hơn. Không mặc định cứ đặt `max_shards=1000` là hết lag.

### 8.2. Các tham số queue có ý nghĩa gì?

~~~yaml
# VÍ DỤ CẤU HÌNH MINH HỌA, CHỈ TUNING KHI ĐÃ ĐO.
remote_write:
  - name: checkout-receiver
    url: https://remote-receiver.example.invalid/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 8
      capacity: 5000
      max_samples_per_send: 1000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 5s
~~~

| Tham số | Vai trò | Sai lầm thường gặp |
| --- | --- | --- |
| `min_shards` | Mức parallelism thấp nhất của queue | Tăng không cần thiết và tốn memory |
| `max_shards` | Số shards gửi tối đa | Tăng vượt receiver/network capacity |
| `capacity` | Số samples buffer mỗi shard trước khi reader bị chặn | Coi là buffer bền vững không giới hạn |
| `max_samples_per_send` | Batch size mục tiêu | Batch quá lớn khiến receiver/proxy bị giới hạn |
| `batch_send_deadline` | Thời gian chờ tối đa trước khi gửi batch chưa đầy | Giảm quá thấp tạo nhiều requests nhỏ |
| `min_backoff/max_backoff` | Độ trễ retry | Retry dồn dập có thể làm endpoint đang hỏng tệ hơn |

Tài liệu tuning khuyến nghị đọc metrics pending/failed/retried, đo CPU/RAM/network và chỉnh có kiểm soát thay vì dùng một template cho mọi backend ([Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)).

### 8.3. WAL/retry có thời hạn, không phải spool vô hạn

Tài liệu Remote write tuning của Prometheus mô tả sender đọc WAL qua queue; nếu endpoint lỗi kéo dài, queue có thể bị chặn, và dữ liệu chưa gửi có thể bị mất khi WAL đã được truncate/compact qua thời gian giữ phù hợp. Tài liệu mô tả rủi ro **sau khoảng hơn hai giờ outage** trong hành vi triển khai được đề cập. Hãy coi đây là **cảnh báo về giới hạn**, không phải SLA rằng mọi phiên bản/khối lượng đều “giữ chính xác hai giờ không mất mẫu” ([Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)).

Điều đó có nghĩa:

- **Local TSDB sender có thể vẫn truy vấn được dữ liệu** dù receiver thiếu samples.
- Receiver recovery quá muộn không tự kéo lại toàn bộ lịch sử đã vượt khả năng buffer/WAL.
- Tăng `queue_config.capacity` không biến remote write thành durable infinite queue.
- Cần SLO cho shipping lag, remote write failures và receiver availability.
- Với dữ liệu cần độ bền dài hạn, chọn backend/architecture có phương án backfill/repair hoặc ingestion guarantees phù hợp.

### 8.4. Retry status và lỗi không thể gửi lại

Một số lỗi network/5xx thường được retry; hành vi retry với `HTTP 429` có thể tùy `retry_on_http_429` và phiên bản. Lỗi validation/unsupported format hoặc timestamps sai thường cần **sửa nguồn/config**, không phải retry vô hạn.

Không giả định tất cả 4xx đều retry hoặc tất cả 5xx đều không mất dữ liệu. Kiểm tra sender logs, remote write queue metrics, receiver HTTP/TSDB metrics và status code thật.

### 8.5. Ứng dụng receiver có thể phản hồi đã chấp nhận nhưng dashboard còn No data

Quy trình xác minh:

1. Sender có raw series thực sự?
2. `write_relabel_configs` có giữ series đó không?
3. Sender remote queue còn pending hay lỗi không?
4. Receiver đã bật đúng route và format chưa?
5. Receiver có appended samples vào TSDB không?
6. Query selector trên receiver có chứa **external labels** và đúng time range không?
7. Series có mất vì staleness, retention, out-of-order hay overlap với nguồn khác không?

Số HTTP POST thành công **không phải** cùng số samples; remote batches chứa nhiều series/samples, retry có thể tạo nhiều attempts và receiver có thể hỗ trợ acknowledge semantics khác nhau theo version/protocol.

## 9. Bảo mật: receiver là cổng ghi vào TSDB

### 9.1. Vì sao phải coi /api/v1/write là endpoint nhạy cảm?

Một client có quyền POST remote write có thể đưa vào TSDB:

- Rất nhiều time series mới với labels động → cardinality explosion.
- Samples có timestamps bất thường → lỗi ingest hoặc dataset nhiễu.
- Values giả mạo cho metrics giống alerts/dashboard → sai quyết định vận hành.
- Metric labels/metadata chứa PII, secrets hoặc dữ liệu từ tenant khác.
- Batches liên tục đủ lớn để cạn CPU/RAM/network/disk, gây từ chối dịch vụ.

Vì vậy **không công khai /api/v1/write trên Internet mà không có kiểm soát**. Prometheus receiver tích hợp không thay thế một API gateway/multi-tenant backend có auth, authorization, per-tenant quotas và rate limiting đã được thiết kế chuyên dụng.

### 9.2. Mẫu kiểm soát production

Khuyến nghị theo từng lớp:

1. **Mạng:** chỉ cho các sender được phép kết nối tới receiver qua private network, firewall, network policy/allowlist.
2. **TLS:** dùng HTTPS, xác thực server certificate; cân nhắc mTLS cho các senders dựa trên security policy.
3. **Authentication:** xác thực sender ở reverse proxy/ingress hoặc cấu hình web auth/TLS được hỗ trợ, không dựa chỉ vào tên hostname.
4. **Authorization:** tách sender/tenant, giới hạn endpoint/method, quản lý ai có quyền gửi metrics nào.
5. **Rate/size limits:** giới hạn bytes/request, request rate, concurrency và series/cardinality phù hợp với backend.
6. **Input hygiene:** bỏ nhãn PII/secrets trước khi sender gửi; không tin labels người dùng tự khai báo để phân quyền.
7. **Audit:** ghi sender identity, response codes, changes to flags/config, rate spikes và incident owner.
8. **Isolation:** receiver không dùng chung volume TSDB writable với sender hoặc instance khác.

Một Prometheus tích hợp có thể phục vụ nhiều HTTP endpoints trên cùng web listener; bảo vệ riêng route remote write **tại proxy/ingress** nếu chính sách cần, đồng thời bảo vệ các administrative endpoints khác.

### 9.3. Cấu hình sender dùng HTTPS và secret file

~~~yaml
# Production skeleton, cần thay host/path/secret được cấp quyền hợp lệ.
remote_write:
  - name: receiver-secure
    url: https://metrics-receiver.internal.example/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
~~~

Không commit Bearer token vào YAML hoặc course examples; file credential cần mount read-only từ secret manager và cấp quyền tối thiểu. `tls_config.insecure_skip_verify` **không phải phương án production** để chữa certificate errors.

Lưu ý cấu hình ở sender chỉ cho biết **cách gửi credentials**; receiver/proxy phải có chính sách **thực sự kiểm tra token/certificate**. Không vì có `authorization` trong YAML mà kết luận receiver đã bật authentication.

### 9.4. Multi-tenancy và cardinality không được “gán bằng nhãn” đơn thuần

Một client không đáng tin có thể gửi:

~~~text
tenant="other-team"
user_id="123456"
session_token="secret"
~~~

trong metric labels. Prometheus nhận chỉ thấy data labels; **không dùng label `tenant` do sender tự khai báo làm cơ chế phân quyền**, trừ khi proxy/backend có cơ chế xác thực và ràng buộc nhãn đáng tin cậy.

Nếu nhiều tenants cần quotas, retention riêng, authorization/query isolation và billing, hãy chọn backend/hạ tầng được thiết kế cho multi-tenancy. Receiver Prometheus đơn không phải giải pháp bảo mật mặc định cho bài toán đó.

## 10. Giới hạn công suất và trường hợp nên dùng backend chuyên dụng

### 10.1. Receiver vẫn là Prometheus local TSDB

Bật remote write receiver **không** biến local TSDB thành distributed storage. Receiver vẫn có:

- Head active series/metadata/index, chunks và WAL.
- Compaction, retention và giới hạn disk của một node/volume.
- CPU/RAM cho ingestion cùng query/rules nếu được bật.
- Khả năng chậm hoặc mất nhận dữ liệu khi quá tải/disk full.
- Một failure domain của process/volume nếu không có kiến trúc HA phù hợp.

Ngay cả khi sender có 10 shard queues và receiver trên máy 16 cores, backend vẫn có thể bão hòa nếu cardinality/series churn quá lớn hoặc disk không đủ. **Số HTTP connections không phải số lõi CPU cần thêm một cách tuyến tính**.

### 10.2. Sizing mẫu, không phải thông số sản phẩm

Giả sử 20 senders, mỗi sender ingested 5.000 samples/giây và write relabel giữ 60%:

\[
R_\mathrm{remote}\approx20\times5.000\times0{,}6
=60.000\ \text{samples/giây}.
\]

Nếu mỗi sender có 30.000 active series sau filter, tổng danh nghĩa có thể là 600.000 series **nếu không có trùng identity**, chưa tính churn và native histograms. Nếu labels trùng giữa nhiều senders, số series receiver có thể ít hơn nhưng nguy cơ sample conflicts tăng.

Thử:

- Receiver Head series và active series growth.
- CPU/RAM theo samples/s và series churn.
- WAL/disk throughput, compaction headroom.
- Remote-write HTTP latency, error rate và sender backlog.
- Retention/restore RTO.
- Query SLO khi receiver vừa nhận samples vừa chạy nhiều PromQL.

**Không kết luận một Prometheus receiver là lựa chọn tốt chỉ vì lab vài series với lưu lượng nghiệp vụ giả lập 5 RPS hoạt động.** Tài liệu chính thức khuyến cáo receiver tích hợp không hiệu quả cho mục tiêu thay thế scrape bằng push ingest ([Prometheus HTTP API — Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

### 10.3. Bảng lựa chọn kiến trúc

| Nhu cầu | Phương án cần cân nhắc | Lý do |
| --- | --- | --- |
| Ứng dụng lâu sống công bố metrics | **Prometheus scrape** | Discovery, `up`, health và lifecycle rõ |
| Batch job rất ngắn cần báo metric cuối | **Pushgateway** trong use case phù hợp | Prometheus scrape gateway; cần xử lý xóa stale group |
| Thử một sender gửi mẫu sang một Prometheus khác | **Receiver tích hợp**, volume thấp | Học/tích hợp có kiểm soát |
| OTLP metrics từ OTel Collector | **OTLP receiver/gateway/backend** phù hợp | Giao thức khác remote write |
| Hàng triệu series, nhiều teams, retention dài hạn | **Remote storage backend chuyên dụng** | Khả năng chia ingest/query/storage, bảo mật/quotas |
| Chống mất một Prometheus instance | **HA replicas + dedup** | Availability, không phải chỉ tăng storage |
| Query đa cluster và dữ liệu 90 ngày | **Query layer + long-term backend** | Federation/remote storage theo nhu cầu |

### 10.4. Receiver tích hợp không phải giải pháp backfill tùy ý

Nếu bật receiver hôm nay nhưng muốn 30 ngày lịch sử của sender, chỉ thêm `remote_write` không tự tạo lại quá khứ đã nằm trong sender TSDB. Một số công cụ chuyên biệt có thể hỗ trợ backfill với định dạng/semantics riêng, nhưng không giả định nó chạy được với mọi receiver hoặc mọi timestamp.

Nếu bài toán thật là **di chuyển TSDB lịch sử**, cần một **migration/backup/remote storage strategy** được hỗ trợ, kiểm tra tương thích timestamp, retention và dữ liệu trùng. Không tự gửi hàng triệu mẫu cũ qua API production rồi chờ thành công.

## 11. Lab end-to-end: sender gửi remote write vào receiver được bật

### 11.1. Sơ đồ lab và những gì được xác nhận

~~~mermaid
flowchart LR
    EX["Python exporter :8000"] -->|"Scrape 10s"| S["Sender Prometheus :9090"]
    S -->|"POST v1 protobuf"| R["Receiver Prometheus :9090"]
    S --> SD[("Volume sender-data")]
    R --> RD[("Volume receiver-data")]
    R --> Q["Receiver PromQL API"]
    S --> P["Sender PromQL API"]
~~~

Lab có **ba containers chính**:

- `exporter`: Python công bố Counter `demo_remote_requests_total` và Gauge `demo_remote_queue_depth`.
- `sender`: scrape exporter 10 giây một lần, giữ local TSDB, remote write những series có tên `demo_remote_*`.
- `receiver`: bật `--web.enable-remote-write-receiver`, lưu samples được gửi vào **volume độc lập**, self-scrape để quan sát hoạt động.

Vì chỉ một sender, không bật dedup HA; vì chỉ vài series, không phải phép thử capacity production. Lab cũng không dùng credentials/TLS trên Docker network nội bộ; **không sao chép nguyên cấu hình ra hạ tầng kết nối công khai**.

### 11.2. Dữ liệu tổng hợp và kỳ vọng

Mỗi 5 giây, exporter tăng:

| Series | Tăng mỗi tick 5s | Đơn vị |
| --- | ---: | --- |
| `demo_remote_requests_total{outcome="ok"}` | 24 | Requests |
| `demo_remote_requests_total{outcome="error"}` | 1 | Requests |
| `demo_remote_queue_depth{shard="s0"}` | Thay đổi tuần hoàn | Gauge |
| `demo_remote_queue_depth{shard="s1"}` | Thay đổi tuần hoàn | Gauge |
| `demo_remote_queue_depth{shard="s2"}` | Thay đổi tuần hoàn | Gauge |

Tổng request rate lý thuyết:

\[
\frac{24+1}{5}=5\ \text{requests/giây}.
\]

Error ratio lý thuyết:

\[
\frac{1}{24+1}=0{,}04=4\%.
\]

`rate()` từ Prometheus được tính bằng samples scrape cách nhau 10s, nên giá trị quan sát có thể dao động nhẹ do phase/tick, scrape jitter và ngoại suy, đặc biệt ngay sau startup.

### 11.3. File `app.py` — exporter Python

~~~python
import time

from prometheus_client import Counter, Gauge, start_http_server

requests = Counter(
    "demo_remote_requests",
    "Synthetic request events emitted by the remote-write lab.",
    ["outcome"],
)
queue_depth = Gauge(
    "demo_remote_queue_depth",
    "Synthetic queue depth in the remote-write lab.",
    ["shard"],
)
ok = requests.labels(outcome="ok")
error = requests.labels(outcome="error")
shards = [
    queue_depth.labels(shard=f"s{i}")
    for i in range(3)
]

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(24)
    error.inc(1)
    for i, gauge in enumerate(shards):
        gauge.set((tick + i * 3) % 11)
    time.sleep(5)
~~~

Python client thường thêm hậu tố `_total` cho Counter, tạo series `demo_remote_requests_total`. Các labels `outcome` và `shard` có tập giá trị hữu hạn, không chứa user/request ID.

### 11.4. File `sender.yml` — scrape và remote write

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: remote-write-lab
    replica: sender-a

scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-exporter
    static_configs:
      - targets: ["exporter:8000"]
        labels:
          service: checkout-demo
          environment: lab

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_.*'
        action: keep
~~~

**Đọc thật kỹ**:

- `sender-self` có self-metrics để quan sát remote write queue, nhưng các metrics `prometheus_*` của sender **không được gửi** do write relabel filter.
- Chỉ `demo_remote_*` của exporter được chuyển đến receiver.
- Remote series trên receiver có thêm `cluster="remote-write-lab"` và `replica="sender-a"` từ `external_labels`, trong khi **local raw series tại sender không nhất thiết có các labels ấy**.
- Dữ liệu sender đã ingest trước lúc bật remote_write **không tự backfill** vào receiver.
- `protobuf_message: prometheus.WriteRequest` là format v1 để tránh biến số tương thích trong lab.

### 11.5. File `receiver.yml` — một Prometheus có self-scrape

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Không có `remote_write` trên receiver**. Nhận remote write được bật bằng **startup flag** trong Compose ở bước tiếp theo, không nằm trong YAML này. Receiver self-scrape không kéo metric từ `exporter:8000`; nếu metric `demo_remote_requests_total` xuất hiện trên receiver thì nó đến từ remote write của sender.

### 11.6. File `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  receiver:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/receiver.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
      - --web.enable-remote-write-receiver
    volumes:
      - ./receiver.yml:/etc/prometheus/receiver.yml:ro
      - receiver-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"

  sender:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/sender.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./sender.yml:/etc/prometheus/sender.yml:ro
      - sender-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter
      - receiver

volumes:
  sender-data:
  receiver-data:
~~~

Host ports khác nhau:

~~~text
Sender local UI/API:   http://127.0.0.1:9090/
Receiver local UI/API: http://127.0.0.1:19090/
Receiver internal URL: http://receiver:9090/api/v1/write
~~~

**Hai named volumes riêng** là yêu cầu quan trọng; không mount `sender-data` và `receiver-data` lên cùng một path writable. Trong Compose network, sender gửi tới hostname `receiver`, **không** gửi tới `127.0.0.1:19090` vì đó là host-side port mapping.

**Production warning:** image `latest` và `pip install` lúc startup giúp ví dụ ngắn, nhưng version có thể thay đổi; pin image digest và package version trong production, đặt resource limits và network policies, bật TLS/auth. Port receiver trong lab bind loopback host, nhưng các containers cùng Docker network vẫn có thể truy cập nó; đây không phải tenant isolation.

### 11.7. Chạy lab và kiểm tra config

Trong thư mục chứa **bốn file** đã nêu:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=50 exporter
docker compose logs --tail=50 sender
docker compose logs --tail=50 receiver

docker compose exec sender \
  promtool check config /etc/prometheus/sender.yml

docker compose exec receiver \
  promtool check config /etc/prometheus/receiver.yml
~~~

Khi Python image còn cài package, sender có thể scrape exporter thất bại trong một vài lượt; kiểm tra container logs và `/targets`. Không cần sửa remote write queue khi nguồn chưa UP.

Mở:

~~~text
Sender targets:  http://127.0.0.1:9090/targets
Sender query UI: http://127.0.0.1:9090/
Receiver UI:     http://127.0.0.1:19090/
~~~

### 11.8. Bước A — Xác nhận sender có raw data

Chạy trên **sender** (cổng 9090):

~~~promql
up{job="demo-exporter"}

demo_remote_requests_total{job="demo-exporter"}

sum by (outcome) (
  rate(demo_remote_requests_total{job="demo-exporter"}[2m])
)
~~~

Kỳ vọng:

- `up{job="demo-exporter"}=1` khi exporter scrape thành công.
- Counter tăng theo thời gian, hai series `outcome="ok"` và `outcome="error"`.
- Sau đủ samples, rate gần 4,8 RPS ở `ok` và 0,2 RPS ở `error`.

Nếu raw Counter không có trên sender, phải xử lý **scrape** trước. Receiver không có cách tự tạo lại metric chưa bao giờ được sender ingest.

### 11.9. Bước B — Xác nhận receiver có remote series

Chạy trên **receiver** (cổng 19090):

~~~promql
demo_remote_requests_total{
  cluster="remote-write-lab",
  replica="sender-a",
  job="demo-exporter"
}

demo_remote_queue_depth{
  cluster="remote-write-lab",
  job="demo-exporter"
}
~~~

Kỳ vọng receiver có cùng series về nguồn business nhưng có thêm external labels. Nếu receiver query chưa thấy ngay, chờ batching/shipper, kiểm tra sender remote queue và logs; **không suy rằng mất dữ liệu chỉ vì độ trễ vài giây**.

Tổng RPS ở receiver:

~~~promql
sum by (cluster, service) (
  rate(demo_remote_requests_total{
    cluster="remote-write-lab",
    job="demo-exporter"
  }[2m])
)
~~~

Kỳ vọng xấp xỉ **5 requests/s**. Kết quả có thể khác nhỏ do scrape/tick/extrapolation và lúc mới khởi động chưa đủ samples. Receiver vẫn lưu **raw Counter samples**, không nhận trực tiếp RPS đã tính ở sender nếu bạn không remote write một recorded RPS metric riêng.

### 11.10. Bước C — So sánh labels trên hai đầu

Trên sender:

~~~promql
demo_remote_requests_total{job="demo-exporter"}
~~~

Trên receiver:

~~~promql
demo_remote_requests_total{
  job="demo-exporter",
  cluster="remote-write-lab",
  replica="sender-a"
}
~~~

**Không mặc định query hai đầu dùng selector y hệt.** Nhãn `cluster` và `replica` được thêm vào đường remote write; chúng là một phần series identity ở receiver, không nhất thiết là label của raw local metric.

### 11.11. Bước D — Thử dừng receiver, quan sát queue có kiểm soát

Trong **lab cô lập**, dừng receiver:

~~~bash
docker compose stop receiver
~~~

Sender vẫn tiếp tục scrape exporter và ghi local TSDB. Kiểm tra trên **sender**:

~~~promql
up{job="demo-exporter"}

demo_remote_requests_total{job="demo-exporter"}

prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

Trong nhiều phiên bản, queue pending/retries có thể tăng, logs thể hiện connection failures. **Tên metrics phụ thuộc Prometheus version**; nếu query không có series, xem raw `/metrics` của sender và labels thật.

Chỉ gây gián đoạn **ngắn trong lab**, không cố vượt thời gian giữ WAL hoặc cố làm đầy disk. Sau khi kiểm tra:

~~~bash
docker compose start receiver
docker compose logs --tail=60 sender
docker compose logs --tail=60 receiver
~~~

Quan sát backlog có giảm không và remote series được cập nhật tới gần thời gian hiện tại chưa. **Không hứa tất cả samples đều được phục hồi trong mọi độ dài outage**: WAL/queue có giới hạn và receiver có thể từ chối samples cũ hoặc không tương thích.

### 11.12. Bước E — Kiểm tra write relabel filter hoạt động

Trên sender:

~~~promql
# Self-metric của sender do job sender-self scrape.
up{job="sender-self"}

# Metric tự giám sát của sender.
prometheus_tsdb_head_series{job="sender-self"}
~~~

Trên receiver:

~~~promql
# Self-scrape của receiver vẫn có, nhưng job sender-self không được gửi
# nếu write_relabel_configs chỉ giữ demo_remote_*.
up{job="receiver-self"}

up{job="sender-self"}
~~~

Với cấu hình lab, `up{job="sender-self"}` **không có series** trên receiver (trừ khi một nguồn khác gửi metric trùng). Đây là hệ quả **lọc gửi**, không phải dấu hiệu remote write đã hỏng: `demo_remote_*` mới là tập dự kiến gửi.

### 11.13. Bước F — Receiver restart không làm sender TSDB biến mất

~~~bash
docker compose restart receiver
~~~

Khi receiver trở lại, TSDB local của nó được mở từ **receiver-data**. Một receiver restart không phải exporter restart, nên Counter ở exporter không reset vì hành động này. Sender vẫn có local TSDB **sender-data** và có thể giữ queue đang đợi gửi.

Kiểm tra hai đầu ở cùng khoảng thời gian. Sau restart có thể có shipping lag; không coi mọi gap trong receiver là “Counter reset” khi raw Counter vẫn monotonic.

### 11.14. Bước G — Đọc tình trạng HTTP receiver

Trên receiver PromQL (cổng 19090), xem:

~~~promql
prometheus_http_requests_total

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Muốn lọc HTTP route remote write, kiểm tra label `handler`/`code` thật qua query Table hoặc `/metrics`; label schema có thể khác theo phiên bản. **Không suy rằng mọi samples appended trên receiver đều là remote samples**, vì receiver cũng đang self-scrape.

Nếu query receiver có samples nhưng HTTP metrics không có endpoint label mong đợi, dùng logs và query raw metrics để xác nhận; đừng tự tạo bộ đếm giả.

### 11.15. Bước H — Dọn lab an toàn

~~~bash
docker compose down
~~~

Theo mặc định, lệnh trên **không xóa** named volumes `sender-data` và `receiver-data`. Samples từ lab có thể còn theo retention khi khởi động lại. Không xóa volume trừ khi đã xác nhận đó là dữ liệu thử có thể bỏ; tuyệt đối không làm tương tự với TSDB production.

## 12. Những tiêu chí kiểm chứng thành công end-to-end

### 12.1. Bằng chứng theo từng tầng

| Tầng | Phép kiểm tra | Điều được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| Exporter | `/metrics` có Counter/Gauge | Instrumentation có dữ liệu | Sender đã scrape thành công |
| Sender scrape | `up{job="demo-exporter"}=1` | HTTP scrape gần nhất thành công | Receiver đã nhận |
| Sender local TSDB | Raw Counter query có series | Sample đã có local | Remote transfer đã hoàn tất |
| Sender queue | Pending/errors/retry metrics | Tình trạng shipping | Samples đã được query từ receiver |
| Receiver HTTP | Write handler/HTTP metrics/logs | Có requests tới endpoint | Toàn bộ series/payload đã lưu |
| Receiver TSDB | `demo_remote_requests_total` có labels đúng | Series remote tồn tại trong local TSDB receiver | Data coverage không có gaps dài |
| Receiver range query | `rate()`/`count_over_time()` gần dự kiến | Có đủ samples trong cửa sổ | HA/dedup hoặc SLO production đáp ứng |
| Outage/recovery test | Pending giảm, timestamp mới tiếp tục | Đường gửi khôi phục trong lab | Backend đảm bảo zero loss sau outage dài |

### 12.2. Tính độ mới của dữ liệu receiver

Trên receiver:

~~~promql
time() -
timestamp(
  demo_remote_requests_total{
    cluster="remote-write-lab",
    outcome="ok"
  }
)
~~~

Nếu query trả về số giây nhỏ (trong điều kiện series còn đủ gần), receiver đang có sample mới tương đối gần. Nhưng **chỉ số này có thể biến mất khi sample đã cũ hơn lookback/stale threshold** — do đó một cảnh báo freshness cần biết các series kỳ vọng và dùng kiểm tra độc lập khi series hoàn toàn mất.

Để kiểm tra rằng receiver có **số samples thích hợp trong một cửa sổ**:

~~~promql
count_over_time(
  demo_remote_requests_total{
    cluster="remote-write-lab",
    outcome="ok"
  }[5m]
)
~~~

Với scrape 10 giây ổn định, một series có thể có khoảng 30 samples trong 5 phút (biên/jitter có thể thay đổi số này). `count_over_time` đếm **samples**, không đếm số HTTP requests nghiệp vụ.

### 12.3. Không kết luận chất lượng gửi từ một điểm hiện tại

Nếu receiver đang có sample ở 10:05, chưa chắc nó đã đủ toàn bộ samples của 10:00–10:05. Có thể có gaps giữa kỳ vì queue lag/outage. Để kiểm tra coverage:

1. Chốt một khoảng cố định có dữ liệu ở cả hai đầu.
2. So samples/timestamps trên sender và receiver theo cùng series identity, điều chỉnh khác biệt external labels.
3. Kiểm tra write relabeling có loại dữ liệu cố ý không.
4. Xem logs lỗi/queue retries trong khoảng đó.
5. Kiểm tra Counter reset/stale series/ingestion rejection.

Mục tiêu không phải khẳng định “mọi giá trị Counter phải bằng nhau ở cùng một query now” bất chấp shipping delay. Phải so **cùng timestamp và cùng tập series đã chọn gửi**.

## 13. Quan sát sender, receiver, TSDB và network

### 13.1. Bảng tín hiệu cần có trong dashboard vận hành

| Nhóm tín hiệu | Phía nào | Câu hỏi cần trả lời |
| --- | --- | --- |
| `up` của exporter | Sender | Có thu thập raw metrics không? |
| `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` | Sender | Bao nhiêu samples được lấy/giữ mỗi scrape? |
| `prometheus_tsdb_head_samples_appended_total` | Cả hai | TSDB đang append dữ liệu với tốc độ nào? |
| `prometheus_tsdb_head_series` | Cả hai | Head đang quản lý bao nhiêu series? |
| `prometheus_remote_storage_samples_pending` | Sender | Có backlog chờ gửi không? |
| Remote write failures/retries/dropped | Sender | Có lỗi gửi, retry hoặc mất mẫu khi shipping không? |
| HTTP requests theo handler/status | Receiver | Có POST tới `/api/v1/write` và lỗi bao nhiêu? |
| Disk free, WAL/compaction errors | Receiver | Local TSDB có đủ năng lực append và lưu dữ liệu không? |
| Freshness và data coverage của metrics kỳ vọng | Receiver | Dữ liệu mới và đủ theo khoảng thời gian không? |
| Network ingress/egress, TLS/proxy errors | Hai phía và hạ tầng | Có bottleneck/trust boundary lỗi không? |

Không một metric đơn lẻ chứng minh toàn pipeline hoạt động. **Sự đầy đủ metrics** quan trọng hơn việc có một counter `remote_storage_samples_*` đang tăng.

### 13.2. Những PromQL có thể thử trên sender

~~~promql
# Sender scrape exporter.
up{job="demo-exporter"}

# Pending samples theo remote write destination nếu metric có.
prometheus_remote_storage_samples_pending

# Failed send samples theo version/labels.
rate(prometheus_remote_storage_samples_failed_total[5m])

# Samples bị retry.
rate(prometheus_remote_storage_samples_retried_total[5m])

# Samples bị drop, nếu phiên bản cung cấp.
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Số samples append vào local Head.
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Chú thích quan trọng:** Prometheus thay đổi tên/labels/self-metrics theo phiên bản và có thể có metric không xuất. Xác minh raw `/metrics` hoặc Table query `{__name__=~"prometheus_remote_storage_.*"}`; không dùng `rate(metric_đoán_mò)=0` làm bằng chứng sender khỏe.

### 13.3. Một công thức backlog runway sơ bộ

Giả sử gửi đều:

~~~text
Ingestion cần ship:       10.000 samples/s
Receiver xử lý được:       6.000 samples/s
Backlog tăng ròng:         4.000 samples/s
~~~

Với 600.000 samples pending, nếu receiver sau recovery xử lý 14.000 samples/s trong khi sender tiếp tục tạo 10.000:

\[
T_\mathrm{drain}\approx
\frac{600.000}{14.000-10.000}
=150\text{ giây}.
\]

**Đây chỉ là mô hình toán học nếu throughput ổn định và backlog không bị drop**. Queue memory, WAL truncation, retry/backoff, sample age, remote receiver rejections và bandwidth thay đổi có thể làm thời gian thực khác đáng kể. Nếu throughput receiver ≤ nguồn mới, backlog **không tự giảm**.

### 13.4. Đừng nhầm pending tăng với TSDB sender không ingest

Hai đại lượng khác nhau:

~~~promql
# Sender đang thu thập và ghi local (nếu có dữ liệu).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Sender chưa gửi xong samples đến receiver.
prometheus_remote_storage_samples_pending
~~~

Có thể gặp tình huống **local ingestion ổn, pending tăng** do receiver chậm. Query local sender vẫn có thể hoạt động, trong khi query receiver bị lag. Điều này không có nghĩa receiver đang có một bản sao local TSDB hoàn chỉnh.

### 13.5. Receiver không có scrape metrics cho target được gửi

Với `write_relabel_configs` của lab, sender chỉ gửi `demo_remote_*`. Receiver **không** nhận:

~~~text
up{job="demo-exporter"}
scrape_duration_seconds{job="demo-exporter"}
scrape_samples_scraped{job="demo-exporter"}
~~~

trừ khi bạn thay bộ lọc. Nếu muốn query remote **scrape quality** của sender, phải có thiết kế dữ liệu/giám sát riêng; không thể kết luận “mọi target ở sender UP” chỉ từ việc receiver có `demo_remote_requests_total`.

### 13.6. Theo dõi tốc độ HTTP receiver

Trên receiver:

~~~promql
rate(prometheus_http_requests_total[5m])

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Đọc labels thực của `prometheus_http_requests_total` trước khi lọc `handler="/api/v1/write"`: bản phát hành khác nhau có thể dùng tên handler/status khác. Hơn nữa, HTTP request count **khác sample append count**: một remote write batch có thể chứa hàng trăm hoặc hàng nghìn samples.

### 13.7. Cảnh báo do điều kiện hay do nguồn không tồn tại?

Nếu thiết kế:

~~~promql
prometheus_remote_storage_samples_pending > 100000
~~~

cần hiểu đây là **threshold minh họa**. Với sender 50 samples/s, 100.000 pending nghiêm trọng hơn rất nhiều so với sender 100.000 samples/s. Một cách tốt hơn là xét pending so với sample rate và shipping lag thực:

\[
\text{backlog duration (ước lượng)}
\approx\frac{\text{pending samples}}{\text{samples cần ship/giây}}.
\]

Tuy nhiên pending count chưa chắc bao gồm toàn bộ samples kẹt ở WAL reader hoặc bị drop; một phép tính này **không phải** shipping-lag metric chính xác. Nếu metric pending biến mất khi remote queue chưa được khởi tạo, một alert expression rỗng có thể không firing; cần data-presence/health checks độc lập.

## 14. Bảng lỗi phổ biến: xác định đúng tầng trước khi sửa

| Triệu chứng | Tầng nghi ngờ | Kiểm chứng an toàn |
| --- | --- | --- |
| Receiver UI mở nhưng `/api/v1/write` không hoạt động | Chưa bật flag / sai route | Startup args, `prometheus --help`, proxy path |
| Sender báo HTTP 404 | Path/route không tồn tại hoặc proxy rewrite | URL chính xác và receiver flag |
| Sender báo HTTP 405 | Method bị chặn/sai endpoint | Proxy/ingress và request method thực |
| Sender báo HTTP 401/403 | Authentication/authorization | Credentials/secret mount, proxy policy, TLS identity |
| Sender báo HTTP 400 hoặc 415 | Protocol protobuf/encoding, validation | Sender format v1/v2, receiver accepted messages, logs |
| Sender báo HTTP 429 | Rate limiting hoặc backend quá tải | Receiver/proxy quotas, retry_on_http_429 semantics |
| Sender báo 5xx hoặc timeout | Receiver TSDB, network, disk, proxy | Receiver logs, disk, network, queue retries |
| Sender healthy nhưng receiver No data | Write relabel drop / shipping lag / selector sai | Remote filter, pending, external labels, raw query |
| Receiver query raw series có nhưng RPS rỗng | Cửa sổ `rate[W]` thiếu ≥2 samples | `count_over_time`, cadence, new series |
| Duplicate timestamp conflicts | Hai senders trùng identity | External labels, HA topology, relabel chain |
| Out-of-order samples | Timestamps cũ hoặc arrivals lệch | Sender timestamps, retry order, clock, append logs |
| Đột nhiên receiver Head series tăng mạnh | Labels động từ một sender | Inspect metric labels/cardinality, source ID |
| Receiver disk đầy | WAL/head/compaction/retention | Filesystem free, TSDB logs, volume sizing |
| Sender remote queue đầy | Receiver chậm/outage dài | Pending/retry, network, receiver throughput |
| Data mới có, data cũ không có | Bật remote write muộn, retention, lag | Time range, WAL window, migration plan |
| Một metrics bị gửi hai lần | Nhiều senders / loop remote write | Topology, source labels, dual configuration |
| Local sender data đúng, receiver values khác | Lệch timestamps, missing samples, labels, dedup | So từng series cùng timestamp |
| Native histograms không qua được | Format/flags/version compatibility | v2 acceptance, histogram support, integration test |
| Người dùng lạ POST metrics vào receiver | Endpoint bảo mật kém | Firewall, auth, logs, rate limiting, incident |

**HTTP status là gợi ý, không phải kết luận:** proxy, phiên bản Prometheus, middleware và kiểu lỗi có thể trả những mã khác nhau. Luôn đọc logs và thử một sender cấu hình đúng trước khi sửa TSDB hoặc giảm bảo mật.

## 15. Runbook điều tra “sender gửi được nhưng receiver không có data”

### 15.1. Quy trình mười hai bước

1. **Chốt metric/identity:** tên series, labels kỳ vọng, sender/receiver và khoảng thời gian.
2. **Kiểm tra nguồn:** exporter `/metrics`, target `up`, scrape interval, metric relabeling ở sender.
3. **Query local sender:** raw series đã thực sự tồn tại trong local TSDB chưa?
4. **Kiểm tra cấu hình gửi:** `remote_write.url`, đúng path `/api/v1/write`, message format, `write_relabel_configs`.
5. **Kiểm tra external labels:** nhãn đã thêm và có xung đột với labels source không?
6. **Kiểm tra network/auth:** DNS, TLS trust, proxy rewrite, 401/403/404/429/5xx, timeouts.
7. **Kiểm tra receiver flags:** đã bật `--web.enable-remote-write-receiver`, phiên bản/accepted protobuf đúng chưa?
8. **Kiểm tra sender queue:** pending, failed/retried/dropped, WAL reader lag, sample age và sender logs.
9. **Kiểm tra receiver HTTP/TSDB:** request rate/status, Head append, disk, compaction, out-of-order/duplicate errors.
10. **Query receiver đúng scope:** raw series và labels, `count_over_time`, freshness, không nhầm instant lookback với mất lịch sử.
11. **Đánh giá HA/retention:** nhiều sender trùng labels? Có write loop? Dữ liệu đã hết hạn hoặc chưa từng gửi?
12. **Canary/rollback:** sửa đúng tầng, gửi metric test hữu hạn, xác minh data coverage end-to-end trước khi tăng traffic.

Nếu producer data không có tại sender, **đừng sửa receiver**. Nếu sender có data nhưng write relabel loại, **đừng tăng timeout TSDB**. Nếu receiver từ chối out-of-order, **đừng xóa WAL**. Cách xử lý hiệu quả là tìm **tầng đầu tiên có kết quả lệch kỳ vọng**.

### 15.2. Lập dòng thời gian khi receiver mất kết nối

Ví dụ:

~~~text
10:00 Sender scrape thành công; receiver bình thường.
10:05 Receiver ngừng hoặc proxy mất mạng.
10:06 Sender pending/retries tăng, local sender queries vẫn có data.
10:10 Receiver trở lại, queue bắt đầu gửi lại.
10:12 Receiver thấy samples mới; backlog có thể vẫn còn.
10:15 Pending giảm về mức bình thường nếu throughput nhận > throughput sinh.
~~~

Đây là timeline **minh họa**, không phải cam kết. Trong một outage dài hoặc lỗi permanent, một phần samples có thể không tới. Đối chiếu sender/receiver query ranges, logs và cảnh báo shipping lag thay vì chỉ xác minh latest timestamp.

### 15.3. Khi dữ liệu có thể đã bị mất

Nếu receiver bị gián đoạn vượt khả năng giữ WAL/queue của sender, tuyệt đối không tuyên bố “remote write có retry nên sẽ tự phục hồi toàn bộ”. Cần:

- Xác định khoảng thiếu, tập series bị ảnh hưởng và tác động tới SLO/report.
- Bảo toàn local TSDB sender và snapshots/backups nếu còn.
- Xem khả năng backfill/repair được **backend hỗ trợ**, không làm tùy ý trên live receiver.
- Ghi rõ data-quality gap và tránh báo availability/error ratio như thể đủ dữ liệu.
- Thiết kế giám sát ngoài đường remote write cho những pipeline quan trọng.

### 15.4. Khi thử nghiệm protocol v2

Quy trình an toàn:

1. Pin hai phiên bản sender/receiver trong lab.
2. Xem `--web.remote-write-receiver.accepted-protobuf-messages` trong `--help` của receiver.
3. Chọn `protobuf_message: io.prometheus.write.v2.Request` ở sender **chỉ khi receiver hỗ trợ và đã bật đúng**.
4. Gửi một tập series nhỏ với float samples trước.
5. Xác minh response headers và số samples accepted theo semantics của phiên bản.
6. Thử metadata/native histograms/exemplars chỉ khi thực sự cần và hỗ trợ.
7. So dữ liệu query trên hai đầu, lỗi/lag và áp lực tài nguyên.
8. Rollback sang v1 nếu mismatch hoặc receiver từ chối; không bật v2 đại trà trước canary.

## 16. So sánh lựa chọn kỹ thuật bằng tình huống

### 16.1. Một ứng dụng web chạy dài hạn

**Mục tiêu:** đo HTTP RPS, 5xx ratio, p95, DB pool và JVM runtime.

**Lựa chọn mặc định:** ứng dụng/sidecar exporter công bố `/metrics`, Prometheus scrape theo discovery và labels hữu hạn. Đó là đường thu thập cho phép quan sát `up`, timestamp freshness, target lifecycle và xây rules.

Không hướng ứng dụng gửi mỗi request qua `/api/v1/write`. Làm vậy tạo write amplification/overhead và đánh mất lợi thế của Counters/histograms tại exporter.

### 16.2. Một batch job chạy 10 giây rồi kết thúc

Prometheus có thể không scrape kịp khi job chạy quá ngắn. **Pushgateway** là lựa chọn cho một số **service-level batch job metrics**, với trách nhiệm xóa nhóm metrics sau khi job lifecycle kết thúc phù hợp. Nó không giống remote write receiver; Prometheus vẫn scrape Pushgateway.

Không dùng Pushgateway cho từng request ID hoặc các service instances lâu sống, vì metrics stale có thể ở lại khi job kết thúc và báo cáo sức khỏe sai.

### 16.3. Tổng hợp metrics nhiều clusters trong 90 ngày

Nếu nhu cầu là 90 ngày retention, nhiều người dùng, query toàn tổ chức, multi-tenancy và HA, hãy đánh giá backend remote storage hoặc kiến trúc chuyên dụng:

- Các Prometheus local scrape/alert theo cluster.
- Remote write tới backend được thiết kế cho ingestion/retention lớn.
- Query layer/federation theo hợp đồng dữ liệu.
- Recording rules/aggregation và HA dedup đúng nguồn.
- Bảo mật, quotas, rate limiting, backup/restore và chargeback nếu cần.

**Prometheus receiver tích hợp** không tự triển khai các khả năng phân tán đó. Việc chạy nhiều receivers sau load balancer còn tạo bài toán phân phối mỗi series, query aggregation và consistency riêng.

### 16.4. Một môi trường lab cần học giao thức

Với số series hữu hạn và khoảng thử ngắn, một Prometheus sender và một Prometheus receiver là bài lab tốt để thấy:

1. Khác biệt giữa nguồn scrape và remote write receiver.
2. External labels và identity của series qua đường gửi.
3. Queue/retry khi receiver tạm ngừng.
4. Khả năng tự query local trên receiver sau khi nhận.
5. Những giới hạn của việc “dùng Prometheus làm nơi push tất cả metrics”.

**Kết luận tình huống:** bài học về endpoint không có nghĩa endpoint ấy nên được quảng bá như một thiết kế production mặc định.

## 17. Câu hỏi và bài tập tự kiểm tra

1. Khi một Prometheus muốn nhận Remote Write, cần thêm block `remote_write` vào YAML của receiver hay bật startup flag nào?
2. Endpoint của receiver tích hợp là gì, và dùng HTTP method nào?
3. Một HTTP port 9090 đang mở có đồng nghĩa remote write receiver đã được bật không?
4. Remote Write có phải giao thức HTTP JSON giống `/api/v1/query` không?
5. Phân biệt vai trò sender và receiver trong vòng đời một sample.
6. Vì sao receiver có local Head/WAL/chunks riêng thay vì sử dụng tệp WAL của sender?
7. Receiver tích hợp có phải lựa chọn mặc định để thay thế scrape trên toàn tổ chức không?
8. Remote write khác Pushgateway và OTLP receiver như thế nào?
9. `/api/v1/write`, `/api/v1/read` và `/api/v1/query_range` phục vụ ba việc gì?
10. Vì sao thêm cấu hình `remote_write` hôm nay không tự gửi 30 ngày lịch sử tới receiver?
11. Nêu hai Protobuf message types phổ biến của Remote Write v1/v2.
12. Tại sao sender v2 có thể không tương thích với receiver đã bật endpoint nhưng chỉ nhận v1?
13. Làm sao kiểm tra accepted-protobuf-messages của Prometheus phiên bản thật?
14. Vì sao không kiểm tra receiver bằng cách POST một JSON tự chế?
15. `write_relabel_configs` tác động trước hay sau local ingest của sender?
16. `metric_relabel_configs` khác `write_relabel_configs` như thế nào?
17. Theo cấu hình lab, metrics `prometheus_*` của sender có được gửi sang receiver không?
18. External labels được áp dụng vào remote write vào thời điểm nào so với write relabeling?
19. Tại sao raw series trên sender có thể thiếu nhãn `cluster` dù remote series ở receiver có?
20. Hai senders cùng phát samples có metric name/labels/timestamps trùng nhau có thể gây lỗi gì?
21. Thêm label `replica` vào mỗi nguồn giải quyết và không giải quyết vấn đề gì?
22. Vì sao một receiver đơn không tự dedup hai HA replicas trong các query tổng hợp?
23. Counter value giảm sau restart có tự động đồng nghĩa out-of-order sample không?
24. Khi remote write POST bị lỗi tạm thời, sender thường dựa vào những cơ chế nào để thử lại?
25. Có thể giữ backlog remote write vô hạn chỉ bằng tăng `queue_config.capacity` không?
26. Vì sao remote write sender có thể tiếp tục query local khi receiver ngừng hoạt động?
27. Sau outage kéo dài vượt khả năng WAL/queue, có được mặc định mọi samples sẽ tự đến receiver không?
28. `prometheus_remote_storage_samples_pending` mô tả điều gì, và có phải toàn bộ số samples kẹt trong mọi lớp WAL không?
29. Tại sao một HTTP 200 của receiver không đủ để xác nhận SLO data coverage cả ngày?
30. So sánh `prometheus_http_requests_total` với `prometheus_tsdb_head_samples_appended_total` ở receiver.
31. Vì sao receiver Head series có thể lớn hơn số business series được gửi?
32. `up{job="demo-exporter"}` có hiện ở receiver của lab không? Vì sao?
33. Trong lab, sender scrape mỗi bao nhiêu giây và exporter Counter tăng mỗi bao nhiêu giây?
34. Tính RPS tổng và error ratio của lab từ 24 OK + 1 ERROR mỗi tick 5s.
35. Sau khi dừng receiver, cần kiểm tra những ba nơi nào để không nhầm scrape outage với shipping outage?
36. Một query receiver trả vector rỗng có thể do năm nguyên nhân gì?
37. Khi query `rate(metric[10s])` rỗng với scrape interval 15s, điều đó có chứng minh không có traffic không?
38. Vì sao label `tenant` do sender tự khai báo không phải bằng chứng authorization?
39. Nêu bốn biện pháp bảo vệ endpoint nhận remote write trong production.
40. Vì sao receiver local TSDB không phải một hệ thống storage phân tán chỉ nhờ bật flag?
41. Với 20 senders ×5.000 samples/s và filter giữ 60%, dự đoán bao nhiêu samples/s được gửi?
42. Nếu receiver ingest được 14.000 samples/s, sender tạo mới 10.000 samples/s và pending 600.000, cần khoảng bao lâu để drain trong mô hình lý tưởng?
43. Khi sender có dữ liệu mà receiver không có, nên kiểm tra `write_relabel_configs` ở bước nào?
44. Tại sao remote write hai chiều sender A ↔ receiver B có thể nguy hiểm?
45. Vì sao muốn retention 90 ngày và query đa cluster thường cần backend remote storage hoặc query layer chuyên dụng?
46. Nêu ba tình huống phải **ngừng rollout v2** và rollback sender/receiver.
47. Sự khác nhau giữa “receiver sống” và “receiver có dữ liệu mới đầy đủ” là gì?
48. Khi nào bạn sẽ chọn Pushgateway thay vì remote write receiver tích hợp?
49. Sau khi mở remote write receiver cho môi trường thật, phải giám sát những thành phần filesystem/TSDB nào?
50. Thiết kế một runbook ngắn để phát hiện và xử lý lỗi HTTP 401, 400, 429 và 5xx ở đường remote write.

**Đáp án định hướng:**

- (1) Bật `--web.enable-remote-write-receiver` ở receiver. (2) `POST /api/v1/write`. (3) Không; có thể chỉ phục vụ UI/query/health.
- (4) Không, Protobuf nén qua HTTP. (5) Sender scrape/ingest và gửi bất đồng bộ; receiver validate/append vào TSDB riêng.
- (6) Mỗi Prometheus có local TSDB/retention riêng, remote write truyền samples chứ không copy WAL files. (7) Không; dùng thận trọng cho khối lượng thấp.
- (8) Pushgateway được scrape, OTLP là giao thức khác; receiver nhận Remote Write. (9) Nhận samples / remote read raw data / PromQL range results.
- (10) Chỉ cấu hình gửi không kích hoạt backfill lịch sử. (11) `prometheus.WriteRequest` và `io.prometheus.write.v2.Request`.
- (12) Receiver có thể chỉ accept message v1 theo version/default. (13) Kiểm tra `prometheus --help` và test.
- (14) JSON không phải Protobuf/Snappy remote-write payload. (15) Sau local ingest, trước remote send. (16) Metric relabel ảnh hưởng local TSDB; write relabel chỉ lọc gửi remote.
- (17) Không, lab chỉ giữ `demo_remote_*`. (18) External labels trước write relabeling. (19) External labels thêm ở đường remote.
- (20) Duplicate timestamp conflicts hoặc out-of-order. (21) Tách series identities; không tự dedup query HA.
- (22) Series khác replica vẫn có thể được cộng hai lần khi aggregate. (23) Không, Counter reset là giảm value khi timestamps vẫn tăng.
- (24) WAL reader/queue, batches, retry/backoff và shards. (25) Không, WAL/queue có giới hạn thời gian/bộ nhớ.
- (26) Sender local TSDB độc lập với receiver. (27) Không, samples có thể mất nếu vượt giới hạn giữ/bị reject.
- (28) Samples đang pending theo metrics sender, không đại diện hoàn hảo mọi lớp/backlog. (29) HTTP success không chứng minh đầy đủ toàn bộ time series/timestamps.
- (30) Số HTTP requests vs số samples TSDB append. (31) Receiver tự scrape và có metrics riêng.
- (32) Không; write relabel chỉ giữ `demo_remote_*`. (33) Scrape 10s, exporter tick 5s.
- (34) `25/5=5 RPS`; `1/25=4%`. (35) Sender raw `up`/Counter, sender remote queue, receiver HTTP/TSDB.
- (36) Write relabel drop, queue lag, endpoint disabled, protobuf mismatch, invalid timestamp/conflict, sai labels/time range/retention.
- (37) Không, rate cần ít nhất hai samples. (38) Không xác thực danh tính tenant; có thể tự giả nhãn.
- (39) Private network/firewall, TLS/mTLS, authn/authz, proxy rate/size limits, secrets management.
- (40) Vẫn là local TSDB một node, không có partition/query coordination tự động. (41) `20×5.000×0,6=60.000 samples/s`.
- (42) `600.000/(14.000−10.000)=150s`, nếu không drop và tốc độ ổn định. (43) Sau khi xác nhận sender local có raw samples, trước khi quy lỗi receiver.
- (44) Tạo loop/trùng samples/queue pressure. (45) Receiver tích hợp không tự giải quyết storage scale-out, multi-tenancy và long-term query.
- (46) Unsupported message/HTTP 4xx, ack mismatch/data gap, native histograms hoặc metadata sai/ingestion errors.
- (47) Health API 200 chưa bảo đảm dữ liệu được ship/ingest đủ và đúng timestamps. (48) Một số service-level short-lived batch jobs, Prometheus vẫn scrape gateway.
- (49) Head series, append rate, WAL, disk free, compaction, quota/IOPS và backup/replay. (50) 401: auth; 400: protocol/validation; 429: quotas/backoff; 5xx: receiver/network/TSDB; đối chiếu logs và sender queue rồi canary.

## 18. Checklist trước khi bật remote write receiver trong production

### 18.1. Mục đích và ranh giới

- [ ] Có lý do rõ vì sao cần **Prometheus receiver tích hợp** thay vì scrape, Pushgateway, OTLP hoặc backend remote chuyên dụng.
- [ ] Workload được kiểm chứng là **khối lượng thấp và giới hạn**, không có kế hoạch dùng receiver để nuốt tất cả metrics toàn công ty.
- [ ] Có target/sample rate, active series, churn và retention dự kiến; không chọn dựa số HTTP requests đơn thuần.
- [ ] Có owner sender, receiver, TSDB volume, network/proxy và incident response.
- [ ] Không giả định receiver đem lại distributed storage, multi-tenancy, dedup hoặc historical backfill tự động.

### 18.2. Protocol và cấu hình

- [ ] Receiver startup có `--web.enable-remote-write-receiver` và endpoint đúng `/api/v1/write`.
- [ ] Image/version đã pin; `prometheus --help` xác nhận flags.
- [ ] Sender gửi Protobuf format receiver hỗ trợ; v1/v2 được test tương thích.
- [ ] Nếu chọn v2, accepted-protobuf-messages của receiver đã được cấu hình và test.
- [ ] Sender `remote_write.url`, `remote_timeout`, queue config và retry policy phù hợp nhu cầu.
- [ ] `write_relabel_configs` chỉ gửi những series cần thiết; thay đổi đã test ảnh hưởng tới SLO/report.
- [ ] `external_labels` phân biệt nguồn và không vô tình tạo cùng identity hoặc high-cardinality.
- [ ] Không có remote write loop hoặc cấu hình nhiều nguồn gửi dữ liệu trùng ngoài HA plan.

### 18.3. Bảo mật và dữ liệu

- [ ] Remote receiver không public, network allowlist/firewall/NAT/ingress chính xác.
- [ ] TLS certificate được xác minh; secrets trong secret manager, không hardcode.
- [ ] Authentication/authorization/rate/size limits hoạt động tại receiver/proxy/backend theo hợp đồng.
- [ ] Không dùng tenant label tự khai báo để thay xác thực.
- [ ] Labels/metadata không có PII, tokens, raw IDs hoặc dữ liệu không được phép lưu.
- [ ] HTTP admin/other endpoints của Prometheus cũng được bảo vệ thích hợp.
- [ ] WAL/Head/blocks trên receiver có volume riêng, backup/restore và quyền truy cập tối thiểu.

### 18.4. Độ tin cậy và quan sát

- [ ] Có dashboard sender raw samples và remote queue pending/errors/retries/dropped.
- [ ] Có receiver HTTP status/rate, TSDB append/Head series, disk free/compaction và logs.
- [ ] Có data freshness/coverage kiểm tra **các series kỳ vọng**, không chỉ xem health endpoint.
- [ ] Thử receiver restart/outage ngắn, sender tiếp tục scrape, queue phục hồi, RPO/RTO được hiểu rõ.
- [ ] Không giả định retry/WAL là spool vô hạn; có phương án data gap/backfill nếu cần.
- [ ] So các samples ở cùng timestamps trên sender và receiver sau khi trừ khác biệt external labels.
- [ ] Đã kiểm chứng Counter resets, out-of-order/duplicate và các kiểu histogram/exemplar/metadata cần thiết.
- [ ] Có ngưỡng giám sát cho network, CPU/RAM, disk I/O và series churn.
- [ ] Có monitoring độc lập khi sender/receiver Prometheus ngừng hoạt động.

### 18.5. Thay đổi và rollback

- [ ] Test end-to-end với metric có bộ labels hữu hạn trong staging/canary.
- [ ] Mở traffic từ từ; theo dõi samples/s, queue lag, TSDB Head series và failure rates.
- [ ] Có rollback sender remote_write và receiver flag/proxy route nếu protocol mismatch hoặc quá tải.
- [ ] Có kế hoạch bảo toàn dữ liệu trong lúc rollback, không xóa WAL hoặc volume live.
- [ ] Không tuyên bố production ready chỉ vì demo Docker Compose thành công.
- [ ] Kết quả thử và quyền sở hữu runbook được ghi lại trước khi go-live.

## 19. Nguồn tham khảo chính thức và kết luận

Đối chiếu tài liệu với **phiên bản Prometheus đang chạy**, nhất là vì message formats, startup flags, queue options và Remote Write 2.0 có thể phát triển:

- [Prometheus — HTTP API, Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver) — cờ bật và endpoint, cảnh báo về tính không phù hợp với general push-based ingestion.
- [Prometheus — Storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — khái niệm remote write/remote read và sender/receiver.
- [Prometheus — Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write) — URL, write relabel, protobuf_message, queue, auth và TLS.
- [Prometheus — Server command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `--web.enable-remote-write-receiver` và flag accepted protobuf formats.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — WAL reader, queues, shards, retries, memory và giới hạn gián đoạn.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/) — protobuf v1, snappy và HTTP protocol.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/) — `io.prometheus.write.v2.Request`, compatibility và acknowledgement semantics; kiểm tra trạng thái experimental theo version.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — identity metric + labels và timestamps.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time`, `timestamp`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB WAL/chunks/blocks, compaction và retention.
- [Prometheus — Pushgateway best practices](https://prometheus.io/docs/practices/pushing/) — trường hợp thích hợp của Pushgateway.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — trust boundaries, HTTP endpoints, authentication và rủi ro vận hành.

**Kết luận:** Prometheus **có thể nhận remote write** khi tiến trình receiver bật `--web.enable-remote-write-receiver` và sender gửi đúng Protobuf/HTTP format tới **`POST /api/v1/write`**. Receiver vẫn dùng **local TSDB riêng**, không trở thành hệ thống lưu trữ phân tán hoặc một endpoint push thay thế scrape. Đường gửi còn có **WAL/queue/retry, external labels, write relabeling, timestamp validation và giới hạn thời gian backlog**; ở production phải đảm bảo **bảo mật route ghi**, theo dõi cả **sender lẫn receiver**, kiểm chứng data freshness/coverage và biết khi nào cần chuyển sang backend remote storage chuyên dụng. **Bật được endpoint là điều kiện cần; gửi đúng, lưu đúng, truy vấn đủ và vận hành an toàn mới là tiêu chí hoàn thành.**
