# Kết nối Prometheus cho metric, Loki cho log và Tempo cho trace

Trong Grafana, **data source (nguồn dữ liệu)** là cấu hình để Grafana biết phải gửi truy vấn tới hệ thống nào, bằng giao thức nào và với quyền truy cập nào. Với hệ thống observability thông dụng, ba nguồn dữ liệu đảm nhiệm ba câu hỏi khác nhau:

- **Prometheus — metrics:** Hệ thống có đang tăng lỗi, chậm hoặc quá tải không? Xu hướng thay đổi từ lúc nào?
- **Loki — logs:** Ứng dụng đã ghi nhận thông báo, mã lỗi hoặc ngữ cảnh gì trong khoảng thời gian đó?
- **Tempo — traces:** Một request đi qua các thành phần nào và mất thời gian ở bước nào?

Bài học thuộc phần **Nguồn dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Mục tiêu là kết nối và kiểm chứng ba nguồn trên Grafana để người học có thể tiếp tục dùng **Explore, panels, variables, transformations, liên kết metrics–logs–traces, phân quyền và provisioning** trong quá trình xây dựng dashboard và phân tích sự cố.

> **Phân biệt ngay từ đầu:** Thêm Prometheus, Loki hoặc Tempo vào Grafana **không tạo ra metrics, logs hay traces**. Tín hiệu phải được ứng dụng, exporter hoặc collector phát sinh và đưa tới backend tương ứng trước đó. Data source chủ yếu thiết lập **đường truy vấn** từ Grafana đến backend.

## 1. Kiến trúc kết nối: backend lưu dữ liệu, Grafana truy vấn dữ liệu

Dòng dữ liệu gồm hai nửa độc lập:

1. **Ghi dữ liệu (ingestion):** ứng dụng tạo metrics, logs, traces; Prometheus scrape/nhận metrics, agent chuyển logs đến Loki, collector chuyển spans đến Tempo.
2. **Đọc dữ liệu (query):** người dùng yêu cầu xem một khoảng thời gian; Grafana dùng cấu hình data source để gửi PromQL, LogQL hoặc truy vấn traces tới backend và hiển thị kết quả.

```mermaid
flowchart LR
    A["Ứng dụng / hạ tầng"] --> B["Exporter / Collector / Agent"]
    B --> P[("Prometheus\nMetrics")]
    B --> L[("Loki\nLogs")]
    B --> T[("Tempo\nTraces")]

    U["Người dùng"] --> G["Grafana UI"]
    G --> S["Grafana server\nData source plugins"]
    S -->|"PromQL / HTTP API"| P
    S -->|"LogQL / HTTP API"| L
    S -->|"Trace ID / TraceQL"| T
    P -->|"Kết quả truy vấn"| S
    L -->|"Dòng log / thống kê"| S
    T -->|"Trace / spans"| S
    S -->|"Data frames / kết quả"| G
```

Trong kiểu truy cập **server-side/proxy** phổ biến, địa chỉ data source phải truy cập được **từ nơi Grafana server chạy**, chẳng hạn container Grafana, Pod Kubernetes hoặc máy chủ Grafana. Địa chỉ truy cập được trong trình duyệt của bạn chưa chắc truy cập được từ Grafana server.

Ví dụ, nếu Grafana chạy trong container Docker, URL `http://localhost:9090` chỉ trỏ về **chính container Grafana**, không phải container Prometheus nằm trên cùng máy. Khi các container ở cùng mạng và có tên dịch vụ, URL thích hợp có thể là `http://prometheus:9090`.

### 1.1. Ghi nhớ ba loại endpoint

| Data source | Backend thường gặp | Địa chỉ minh họa trong cùng Docker network | Grafana dùng để làm gì? |
|---|---|---|---|
| Prometheus | Prometheus server hoặc API tương thích | `http://prometheus:9090` | Truy vấn metric bằng PromQL |
| Loki | Loki HTTP API hoặc gateway của Loki | `http://loki:3100` | Truy vấn logs bằng LogQL |
| Tempo | Tempo query API hoặc gateway tương ứng | `http://tempo:3200` | Tìm và mở traces theo TraceQL/trace ID |

Các cổng trên là **giá trị minh họa cho triển khai thường gặp**, không phải cam kết về endpoint thực tế. Với Kubernetes, hệ thống có thể dùng DNS dạng `http://prometheus.monitoring.svc.cluster.local:9090`; với hệ thống quản lý tập trung có thể dùng URL HTTPS của gateway kèm xác thực.

**Không nhầm query endpoint với ingestion endpoint:**

- Endpoint `/metrics` trên ứng dụng thường được Prometheus scrape; đó không phải URL Prometheus data source trên Grafana.
- Loki có API nhận log cho agent/collector; Grafana kết nối đến endpoint **truy vấn** Loki.
- Tempo có thể nhận OTLP qua cổng `4317` (gRPC) hoặc `4318` (HTTP) theo cấu hình collector/receiver; **không dùng cổng nhận OTLP làm URL query data source Tempo**.

## 2. Điều kiện cần kiểm tra trước khi thêm data source

Không nên bắt đầu bằng việc thử ngẫu nhiên URL. Hãy xác định trước thông tin kết nối cho **từng backend**:

| Điều kiện | Cần xác nhận | Nếu thiếu thì xảy ra gì? |
|---|---|---|
| Backend sẵn sàng | Prometheus/Loki/Tempo đang chạy và có endpoint truy vấn | Grafana báo lỗi kết nối hoặc timeout |
| Mạng và DNS | Grafana server định tuyến và phân giải được hostname, cổng | Trình duyệt xem được URL nhưng Grafana vẫn lỗi |
| Giao thức và TLS | HTTP/HTTPS, CA, chứng chỉ, tên miền phù hợp | TLS handshake, certificate verify hoặc protocol error |
| Xác thực | Basic auth, token, proxy auth, custom HTTP headers nếu cần | 401 Unauthorized, 403 Forbidden |
| Tenant | Tenant header/định danh tổ chức mà backend yêu cầu | Query sai tenant, bị từ chối hoặc không thấy dữ liệu |
| Dữ liệu đã ingest | Có metric, log stream, trace trong time range | Kết nối có thể thành công nhưng Explore trả *No data* |
| Quyền cấu hình | Tài khoản Grafana có thể tạo/sửa data source | Không thấy chức năng cấu hình hoặc bị từ chối thao tác |

Cần có quyền **quản trị nguồn dữ liệu** hoặc quyền cấu hình tương ứng trong tổ chức Grafana. Quyền chính xác phụ thuộc edition, phiên bản và chính sách RBAC. Người chỉ có quyền xem dashboard không nhất thiết được phép thêm data source.

### 2.1. Sơ đồ xác định địa chỉ từ nơi Grafana chạy

| Grafana chạy tại | Prometheus chạy tại | Địa chỉ nên cân nhắc |
|---|---|---|
| Cùng máy, không container | Cùng máy, cổng 9090 | `http://127.0.0.1:9090` nếu service lắng nghe ở địa chỉ phù hợp |
| Container `grafana` | Container `prometheus` cùng Docker network | `http://prometheus:9090` |
| Pod Kubernetes | Service `prometheus` trong namespace `monitoring` | `http://prometheus.monitoring.svc.cluster.local:9090` khi Service/DNS thực sự có tên đó |
| Máy khác | Endpoint qua mạng nội bộ hoặc gateway | URL hostname/IP và port được đội hạ tầng cung cấp |
| Dịch vụ quản lý | Endpoint HTTPS có auth | URL HTTPS chính thức và credential/tenant theo nhà cung cấp |

Cùng nguyên tắc áp dụng cho Loki và Tempo. Nếu backend nằm sau gateway hay load balancer, dùng URL **truy vấn** do đơn vị vận hành công bố, thay vì đoán địa chỉ Pod/container nội bộ.

## 3. Kết nối Prometheus để xem metrics

### 3.1. Tạo data source trong Grafana UI

Tên menu có thể thay đổi theo phiên bản Grafana, nhưng cách làm cốt lõi tương tự:

1. Đăng nhập với tài khoản có quyền quản lý data source.
2. Tìm **Connections → Data sources** (một số phiên bản dùng menu Configuration), chọn **Add new data source**.
3. Chọn loại **Prometheus**.
4. Đặt **Name** dễ nhận diện, ví dụ `Prometheus-Production`, và **URL** tới Prometheus query endpoint, ví dụ `http://prometheus:9090` trong mạng thử nghiệm.
5. Thiết lập authentication, TLS, custom headers hoặc các tùy chọn cần thiết theo backend thực tế. Chỉ chọn **Default** nếu muốn đây là data source mặc định cho panel/query không chỉ định nguồn.
6. Chọn **Save & test** hoặc thao tác lưu/kiểm tra tương đương và xem thông báo kết quả.

**URL ở đây là địa chỉ gốc của Prometheus API**. Không điền URL của endpoint xuất metrics thuộc ứng dụng (ví dụ `http://checkout:8080/metrics`), vì Prometheus data source cần API truy vấn của Prometheus chứ không chỉ một trang metric text.

### 3.2. Kiểm tra từ Explore

Vào **Explore**, chọn `Prometheus-Production` và thử một truy vấn nhỏ:

```promql
vector(1)
```

Nếu backend hỗ trợ PromQL và kết nối hoạt động, biểu thức này trả về một mẫu có giá trị 1 ngay cả khi chưa có target được scrape. Đây là phép thử **khả năng query**, chưa chứng minh có dữ liệu metrics thật.

Tiếp theo kiểm tra:

```promql
up
```

Metric `up` do Prometheus sinh cho các scrape targets; giá trị 1 thường cho biết target scrape thành công, 0 cho biết scrape thất bại. Nếu không có targets hoặc không có series phù hợp, biểu thức có thể không trả kết quả. Cần xem cấu hình scrape và target trước khi kết luận data source hỏng.

Ví dụ tính số request/giây khi ứng dụng thực sự xuất counter và nhãn tương ứng:

```promql
sum(
  rate(http_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

`$__rate_interval` là macro của Grafana được mở rộng trong bối cảnh truy vấn Prometheus tại Grafana. Tên `http_requests_total` và nhãn `service` chỉ là ví dụ: phải dò tên metric/nhãn có thật trước khi dùng. Nếu chạy trong giao diện Prometheus thuần, thay macro bằng cửa sổ PromQL cụ thể, ví dụ `[5m]`.

### 3.3. Dấu hiệu kiểm chứng đạt

- Save & test cho biết Grafana **truy cập và trao đổi với Prometheus** được.
- Explore thực thi `vector(1)` thành công.
- Khi có scrape targets và dữ liệu, Explore trả các series `up` hoặc metrics ứng dụng phù hợp.
- Người học hiểu câu truy vấn, đơn vị và label set; có thể lưu query vào Time series panel.

Không coi Save & test là bằng chứng rằng dashboard đã có các metrics cần dùng. Nó chỉ xác nhận một phần cấu hình kết nối.

## 4. Kết nối Loki để xem logs

### 4.1. Tạo Loki data source

1. Vào **Connections → Data sources → Add new data source**.
2. Chọn **Loki**, đặt tên, ví dụ `Loki-Production`.
3. Điền endpoint query Loki, ví dụ `http://loki:3100`.
4. Cấu hình auth, TLS, tenant header hoặc proxy theo yêu cầu triển khai.
5. Lưu và kiểm tra kết nối.

Loki tổ chức logs thành các **streams được gắn nhãn**. Người xây dashboard cần biết collector đã ghi các nhãn nào, ví dụ `service_name`, `namespace`, `container`. Không thể tự suy ra nhãn Loki chỉ từ nhãn Prometheus.

### 4.2. Kiểm tra bằng LogQL trong Explore

Chọn Loki trong **Explore** và xem các label values/stream có thật bằng giao diện query builder hoặc khả năng khám phá nhãn của phiên bản Grafana đang sử dụng. Sau đó thử query theo stream phù hợp, ví dụ:

```logql
{service_name="checkout"}
```

Thêm điều kiện lọc chuỗi:

```logql
{service_name="checkout"} |= "error"
```

Muốn xem tốc độ phát sinh log lỗi, có thể dùng biểu thức metric query LogQL:

```logql
sum(
  rate(
    {service_name="checkout"} |= "error" [5m]
  )
)
```

Các query trên chỉ trả dữ liệu nếu stream Loki thực sự có nhãn `service_name="checkout"` và log nằm trong **time range**. Nếu hệ thống dùng nhãn `app`, `job` hoặc khác, cần thay cho đúng. Bộ lọc `|= "error"` phân biệt nội dung theo chuỗi được tìm; log ứng dụng chỉ ghi `level=ERROR` có thể cần điều kiện khác.

**Lưu ý về LogQL:** Bắt đầu bằng stream selector có nhãn phù hợp và chọn khoảng thời gian vừa đủ; truy vấn quá rộng hoặc regex phức tạp trên lượng log lớn có thể gây tải đáng kể.

### 4.3. Save & test thành công nhưng không thấy logs?

Đây là tình huống thường gặp. Kiểm tra từng lớp:

- Ứng dụng có đang ghi log không, log có được collector/agent đọc không?
- Collector có chuyển log tới **đúng Loki tenant/endpoint** không?
- Label thực tế có phải `service_name` hay tên khác?
- Khoảng thời gian chọn có nằm trong thời gian Loki còn giữ logs không?
- Tài khoản/tenant của Grafana có đọc được cùng tập log mà collector đang ghi không?

Nếu stream selector sai, panel có thể trả *No data* dù Loki đang hoạt động bình thường.

## 5. Kết nối Tempo để xem traces

### 5.1. Tạo Tempo data source

1. Vào **Connections → Data sources → Add new data source**.
2. Chọn **Tempo** và đặt tên, ví dụ `Tempo-Production`.
3. Điền **Tempo query endpoint**, ví dụ `http://tempo:3200`, hoặc URL gateway được công bố.
4. Cấu hình auth, TLS và header cần thiết, sau đó lưu và thử kết nối.
5. Trong **Explore**, chọn Tempo để thử tìm kiếm hoặc mở một trace ID đã biết.

**Điểm dễ nhầm:** cổng OTLP `4317`/`4318` là nơi instrumentation/collector *gửi spans đến Tempo*, trong khi Grafana muốn **đọc và tìm traces qua API query**. Nhập địa chỉ receiver OTLP vào data source Tempo thường không cho ra truy vấn đúng.

### 5.2. Kiểm tra trace bằng hai cách

**Cách A: Mở một trace ID đã biết**

Nếu ứng dụng đã instrument tracing, lấy trace ID từ log của request hoặc hệ thống tạo trace. Trong Explore với data source Tempo, dùng chế độ tìm trace theo ID (nếu giao diện phiên bản hỗ trợ) và mở trace đó.

Một kết quả hợp lệ thường cho thấy:

- Trace ID của request.
- Các spans thuộc cùng trace và quan hệ cha–con.
- Tên service/operation, thời lượng từng span.
- Trạng thái hoặc attributes được instrumentation ghi lại, nếu có.

**Cách B: Tìm bằng TraceQL**

Ví dụ tìm traces có resource attribute chỉ tên service:

```traceql
{ resource.service.name = "checkout" }
```

Cú pháp và khả năng tìm kiếm phụ thuộc phiên bản Tempo, cấu hình backend và các attributes thực sự được lưu. Không có kết quả **chưa đủ chứng minh mất kết nối**: có thể do không có trace, sampling bỏ qua request, retention đã hết hoặc tên attribute khác.

### 5.3. Vì sao một request có log nhưng không có trace?

Các nguyên nhân phổ biến gồm:

- Ứng dụng ghi log nhưng **chưa instrument tracing**.
- Collector không nhận/chuyển spans hoặc gửi nhầm endpoint.
- Request không được lấy mẫu do chính sách **sampling**.
- Log chứa trace ID nhưng trace không còn trong thời gian **retention**.
- Tempo chứa trace trong tenant khác với tenant Grafana truy vấn.
- Log có trường text giống trace ID nhưng không phải ID hợp lệ của trace đã lưu.

Để nghiệm thu, nên tạo một request thử có trace ID xác định và kiểm chứng từ nơi phát sinh đến collector, Tempo rồi Grafana.

## 6. Kiểm chứng ba data sources bằng một ma trận duy nhất

Sau khi thêm cả ba nguồn, mở **Explore** và thử từng tín hiệu với cùng environment, service và time range đã định. Không chỉ nhìn trạng thái “Connected”.

| Kiểm tra | Prometheus | Loki | Tempo |
|---|---|---|---|
| Data source chọn đúng | `Prometheus-Production` | `Loki-Production` | `Tempo-Production` |
| Truy vấn tối thiểu | `vector(1)`, sau đó `up` | Stream selector theo nhãn có thật | Trace ID đã biết hoặc TraceQL |
| Bằng chứng dữ liệu thật | Series metric, nhãn, timestamp | Dòng log, stream labels, timestamp | Trace ID và các spans |
| Dạng không có dữ liệu | Target chưa scrape, metric/label sai | Agent chưa gửi, label/time range sai | Chưa instrument, sampling, hết retention |
| Bước điều tra tiếp | Scrape target/exporter | Collector, labels, tenant | Collector, receiver, trace sampling |

Một phép kiểm tra tốt cần ghi **truy vấn đã chạy**, **time range**, **data source được chọn**, **kết quả mong đợi** và **kết quả thực tế**. Lặp lại trên chính tài khoản người dùng cuối thay vì chỉ tài khoản admin khi dùng để nghiệm thu truy cập.

## 7. Liên kết metrics, logs và traces sau khi kết nối

Ba data source hoạt động riêng lẻ **chưa tự động** trở thành một luồng điều tra hoàn chỉnh. Cần cấu hình liên kết giữa tín hiệu dựa trên nhãn hoặc trace ID có thật.

### 7.1. Metrics → Logs: đưa người dùng tới cùng bối cảnh

Ví dụ panel Prometheus cho thấy lỗi HTTP 5xx của `checkout` tăng lúc 10:05. Có thể thêm **data link/dashboard link** đưa người dùng sang Explore hoặc dashboard log:

- Chuyển đúng khoảng thời gian quanh sự cố.
- Chuyển biến dịch vụ, ví dụ `service=checkout`.
- Ánh xạ tên nhãn: Prometheus có thể dùng `service="checkout"` trong khi Loki dùng `service_name="checkout"`.

Cần kiểm tra URL/link hoạt động cho từng tài khoản mục tiêu. Một số loại liên kết phụ thuộc phiên bản Grafana và cách cấu hình dashboard hoặc data source.

### 7.2. Logs → Traces: dùng trace ID

Giả sử log ứng dụng được lưu dưới dạng JSON:

```json
{
  "time": "2026-12-08T03:05:00Z",
  "service_name": "checkout",
  "level": "error",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2",
  "message": "payment gateway timeout"
}
```

Nếu Tempo lưu trace có ID tương ứng, có thể cấu hình **Loki derived fields/data link** để trích trường `trace_id` và mở trace trong Tempo. Cấu hình cần biết:

1. Field/regex nào lấy được trace ID từ log thực.
2. UID của Tempo data source đích.
3. Biểu thức link/cách định dạng trace ID đúng theo phiên bản Grafana.
4. Quyền mở Tempo của người sử dụng.

Với log JSON, nên kiểm tra chuỗi log thực tế trong Explore trước khi viết regex. Nếu ID bị cắt, đổi định dạng, thiếu hoặc không tồn tại trong Tempo thì link không thể “khôi phục” trace.

### 7.3. Traces → Logs / Metrics: dựa vào service và thời gian

Tempo data source có các khả năng cấu hình **trace-to-logs** và **trace-to-metrics** tùy phiên bản Grafana và plugin. Ý tưởng là dùng service, span attributes và khoảng thời gian của trace để tạo truy vấn Loki/Prometheus tương ứng.

Ví dụ ánh xạ thường cần thiết:

| Thuộc tính trong trace | Trường ở backend khác | Mục đích |
|---|---|---|
| `resource.service.name` | Loki label `service_name` | Tìm log của cùng dịch vụ |
| `resource.service.name` | Prometheus label `service` | Lọc metric của dịch vụ |
| Trace ID | Field `trace_id` trong nội dung log | Tìm dòng log của chính request |
| Start/end time của trace/span | Khoảng thời gian query logs | Chỉ xem log liên quan về thời điểm |

Không giả định mọi hệ thống xuất nhãn thống nhất. Việc ánh xạ phải dựa trên schema của instrumentation và pipeline thật. Trong dashboard, **variables** cũng có thể điều phối các bộ lọc, nhưng cần kiểm tra cú pháp phù hợp với từng ngôn ngữ query.

### 7.4. Exemplars và service graphs là khả năng bổ sung

Một số metrics histogram/counter có **exemplars** chứa trace ID, giúp chuyển từ điểm dữ liệu Prometheus sang trace tương ứng trong Tempo nếu backend, instrumentation và cấu hình Grafana hỗ trợ. Tương tự, service graph hoặc span metrics đòi hỏi thành phần tạo metrics từ traces, không chỉ kết nối Tempo. Đây là tính năng mở rộng; kết nối ba data source **không tự sinh exemplars hay span metrics**.

## 8. Cấu hình qua provisioning để tái tạo kết nối

Cấu hình thủ công qua UI phù hợp để học hoặc thử nghiệm. Với môi trường có nhiều instance Grafana, nên cân nhắc **provisioning** để các data sources nhất quán và có thể quản lý phiên bản.

Grafana hỗ trợ cấu hình file YAML cho data sources trong thư mục provisioning, thường là `provisioning/datasources/` dưới đường dẫn cấu hình Grafana. Ví dụ **môi trường Docker network thử nghiệm không yêu cầu xác thực**:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus-Production
    uid: prometheus-production
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Loki-Production
    uid: loki-production
    type: loki
    access: proxy
    url: http://loki:3100
    editable: false

  - name: Tempo-Production
    uid: tempo-production
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: false
```

**Lưu ý quan trọng về ví dụ:**

- Đây là **mẫu file provisioning Grafana**, không phải file bài học cần ghi vào máy. Tên `Prometheus-Production` chỉ mang tính minh họa.
- `uid` được đặt ổn định để dashboard, panel, transformations/data links và cấu hình liên kết có thể tham chiếu lâu dài. Tránh tùy tiện đổi UID giữa các môi trường.
- `access: proxy` biểu thị kiểu truy cập qua Grafana server. Endpoint phải giải được DNS và truy cập được từ tiến trình Grafana.
- `isDefault: true` chỉ nên đặt cho **một** nguồn mặc định trong cùng tổ chức/cấu hình tương ứng. Không có khái niệm “mặc định riêng cho metrics/logs/traces”; panel cần chọn đúng data source.
- `editable: false` giúp giảm chỉnh sửa thủ công ngoài quy trình quản lý config.
- File cấu hình được Grafana đọc khi khởi động; cách kích hoạt tải lại thay đổi tùy cơ chế triển khai và hỗ trợ API reload của phiên bản, vì vậy cần kiểm tra bằng thao tác triển khai phù hợp.
- Nếu môi trường dùng gateway, HTTPS hoặc xác thực, phải cập nhật URL và phần cấu hình security tương ứng.

### 8.1. Tách bí mật và thông tin nhạy cảm

**Không commit token/mật khẩu thật vào repository.** Với backend cần basic auth, token, mTLS hoặc custom header, quản lý giá trị nhạy cảm qua secret store/biến môi trường/cơ chế quản lý secret của nền tảng và dùng vùng cấu hình bảo mật tương ứng của data source, chẳng hạn `secureJsonData` khi thích hợp. Hạn chế ghi thông tin nhạy cảm vào dashboard JSON, log debug hoặc các biến dashboard hiển thị cho người xem.

Ví dụ với Loki đa tenant, backend có thể yêu cầu header `X-Scope-OrgID`. Đội vận hành phải thống nhất cách gắn header qua gateway/data source, tenant nào được truy vấn và chính sách phân quyền; không tự gán tenant tùy ý trong môi trường nhiều nhóm. Một số dịch vụ quản lý dùng cơ chế khác hoàn toàn, cần làm theo tài liệu của hệ thống cụ thể.

### 8.2. Quyền hạn cần kiểm tra ở nhiều lớp

- **Grafana folder/dashboard:** ai xem hoặc sửa dashboard.
- **Grafana data source:** ai được cấu hình hoặc truy vấn nguồn dữ liệu theo khả năng RBAC/edition/cấu hình của hệ thống.
- **Backend/gateway:** token, tenant, quyền query và giới hạn network.
- **Provisioning:** ai được thay đổi YAML hoặc secrets, quy trình review và triển khai.

Việc tài khoản xem được dashboard chưa đủ để suy ra dữ liệu ở backend được cách ly đúng; cần kiểm tra quyền từ đầu tới cuối.

## 9. Xử lý lỗi kết nối và lỗi “No data”

Một cách chẩn đoán hiệu quả là xác định lỗi xảy ra ở **kết nối**, **query** hay **ingestion**:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `Connection refused` / timeout | URL hoặc port sai, backend chưa chạy, network policy/firewall chặn | Kiểm tra endpoint và định tuyến **từ Grafana server** |
| DNS lookup failed | Tên host không tồn tại trong mạng của Grafana | Kiểm tra container network hoặc DNS Service của Kubernetes |
| `401 Unauthorized` | Thiếu/sai credential | Đối chiếu auth ở Grafana, gateway và backend |
| `403 Forbidden` | Không đủ quyền, tenant hoặc policy từ chối | Kiểm tra role, tenant và quyền query |
| TLS/certificate error | Sai CA, certificate, hostname hoặc giao thức | Dùng đúng HTTPS và trust chain; tránh tắt kiểm tra chứng chỉ để “chữa” lỗi |
| `404 Not Found` | Nhầm endpoint, path gateway hoặc API | Kiểm tra URL query backend và cấu hình reverse proxy |
| Prometheus `vector(1)` chạy nhưng `up` trống | Chưa có scrape target hoặc không có series | Kiểm tra targets/configuration và tình trạng exporter |
| Loki query trống | Label không tồn tại, tenant sai, log chưa ingest, time range lệch | Tìm label thật trong Explore, kiểm tra agent và pipeline |
| Tempo không thấy trace | ID sai, không instrument, sampling hoặc hết retention | Kiểm tra collector, trace ID, tenant và thời gian lưu |
| Panel lỗi nhưng Explore chạy được | Query panel/variable/time range/transformation khác với truy vấn thử | Mở Query inspector, kiểm tra query sau nội suy biến và data frames |
| Query quá chậm | Khoảng thời gian lớn, series cardinality cao, query logs rộng | Thu hẹp phạm vi, đối chiếu inspector và metrics backend |

**Quy trình chẩn đoán ngắn:**

1. Đối chiếu địa chỉ query endpoint và đường truy cập từ Grafana server.
2. Thử lưu/kiểm tra data source; xem lỗi giao thức, auth hoặc TLS nếu có.
3. Chạy query tối giản trong **Explore**, không bắt đầu từ dashboard có nhiều biến và transformations.
4. Xác nhận backend thực sự có dữ liệu trong time range và tenant đang chọn.
5. Nếu Explore đúng nhưng panel sai, kiểm tra **variable values, macros, query mode, transformation, unit và field options**.
6. Sau khi sửa, thử lại **bằng tài khoản người sử dụng thực tế** và ghi bằng chứng.

Cần phân biệt rõ:

- **Connection error:** Grafana không liên lạc hoặc không được phép query backend.
- **Query error:** liên lạc được nhưng biểu thức/syntax/khả năng API không đúng.
- **No data:** query có thể hợp lệ nhưng không có mẫu, log hay trace phù hợp. Trạng thái này không đồng nghĩa “hệ thống khỏe”.
- **Sai biểu diễn:** query trả dữ liệu nhưng panel chọn nhầm field, reduction, đơn vị hoặc transformation.

## 10. Bài thực hành: kết nối và đi qua đủ ba tín hiệu

**Bối cảnh:** môi trường lab có sẵn Grafana và ba backend đã triển khai. Nếu chưa có instrumentation/collector, thực hành được phần kết nối và query tối thiểu; kết quả có dữ liệu thật sẽ phụ thuộc hạ tầng của lab.

### Mục tiêu

Người học kết thúc bài với **ba data sources có tên và UID rõ ràng**, chứng minh được truy vấn từ Explore và biết giải thích đường dẫn từ metric sang log rồi trace.

### Các bước

1. **Lập bảng cấu hình:** ghi URL query, auth, tenant, TLS, quyền truy cập và thời gian lưu của Prometheus/Loki/Tempo. Đảm bảo các URL truy cập được từ Grafana server.
2. **Thêm Prometheus:** chọn plugin Prometheus, nhập endpoint, Save & test. Trong Explore thử `vector(1)` và `up`; lưu lại kết quả hoặc nguyên nhân chưa có metrics.
3. **Thêm Loki:** nhập endpoint Loki, Save & test. Dùng query builder khám phá labels, sau đó tìm một stream cụ thể bằng LogQL. Ghi đúng tên label và một dòng log minh họa nếu đã có.
4. **Thêm Tempo:** nhập **query endpoint**, Save & test. Mở trace ID đã biết hoặc dùng TraceQL để tìm trace. Nếu chưa có trace, mô tả bước instrumentation/collector còn thiếu.
5. **Đối chiếu ngữ cảnh:** chọn cùng service và khoảng thời gian; quan sát sự khác biệt giữa metric, dòng log và spans.
6. **Tạo một liên kết log → trace:** khi có log chứa trace ID và Tempo lưu trace, cấu hình derived field/data link đến UID Tempo. Click kiểm tra ID đích và quyền truy cập.
7. **Thử panel cơ bản:** tạo Time series dùng Prometheus, Logs panel hoặc Explore với Loki và liên kết tra cứu Tempo. Nếu có variable `service`, kiểm tra tên nhãn ở từng nguồn.
8. **Ghi lại cấu hình:** lưu tên, UID, endpoint cấu hình (không ghi secret), query thử, screenshot/bằng chứng và trạng thái kiểm tra. Nếu dùng provisioning, thử tái triển khai trong lab theo quy trình đội chọn.

### Bảng nghiệm thu thực hành

| Tiêu chí | Đạt khi | Chưa đạt hoặc bị chặn khi |
|---|---|---|
| **AC-01 — Prometheus** | Grafana query thành công `vector(1)`; nguồn metric thật được xác minh khi có targets | Network/auth lỗi hoặc backend chưa sẵn sàng |
| **AC-02 — Loki** | Có thể chạy LogQL hợp lệ; nếu log đã ingest, xem đúng stream/line | Sai tenant/label hoặc chưa có logs |
| **AC-03 — Tempo** | Mở được trace ID có thật và xem các spans; hoặc ghi rõ thiếu instrumentation là phụ thuộc chưa hoàn thành | Query endpoint sai, ID không có hoặc thiếu dữ liệu |
| **AC-04 — Liên kết tín hiệu** | Một log có ID hợp lệ mở đúng trace trong Tempo | Log không có ID, không có trace hoặc thiếu link/permission |
| **AC-05 — Quyền và tái lập** | Data source có UID ổn định, quyền xem đúng và cấu hình tái tạo được theo quy trình đã chọn | Chỉ hoạt động với admin hoặc cấu hình phụ thuộc chỉnh sửa UI không được quản lý |

Với hệ thống **chưa có dữ liệu thật**, phải ghi trạng thái **“kết nối đạt, ingestion chưa kiểm chứng”** thay vì đánh dấu đạt trọn vẹn các bước đòi hỏi metrics/logs/traces.

## 11. Câu hỏi tự kiểm tra

1. Vì sao Grafana chạy trong Docker thường không thể dùng `localhost:9090` để truy vấn container Prometheus khác?
2. URL `http://tempo:4318` khác gì `http://tempo:3200` trong một triển khai Tempo thông thường?
3. Tại sao Save & test thành công với Loki mà Explore vẫn trả *No data*?
4. Khi Prometheus dùng label `service` và Loki dùng `service_name`, dashboard variable có tự hoạt động với cả hai hay phải cấu hình query/link thích hợp?
5. Điều kiện tối thiểu nào cần có để mở Tempo trace từ một dòng log?
6. Trong provisioning, vì sao nên giữ `uid` ổn định và không ghi credential vào file công khai?
7. Thao tác nào giúp phân biệt lỗi data source với lỗi query/transformation của panel?

## Ghi nhớ

**Prometheus phục vụ truy vấn metrics bằng PromQL, Loki phục vụ logs bằng LogQL và Tempo phục vụ traces bằng TraceQL hoặc trace ID.** Grafana cần đúng **query endpoint, network, quyền truy cập và dữ liệu đã ingest** để đưa tín hiệu ra Explore hoặc panel. Kết nối từng data source chỉ là bước đầu; để phân tích sự cố hiệu quả, cần kiểm chứng dữ liệu thật, ánh xạ nhãn, truyền trace ID, bảo đảm quyền và quản lý cấu hình bằng phương thức có thể tái lập.
