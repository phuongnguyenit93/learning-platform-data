# Quy tắc tên, Unicode và tương thích định dạng theo phiên bản

## 1. Tên metric và label ảnh hưởng trực tiếp đến khả năng tương thích

Trong Prometheus, **một chuỗi thời gian được định danh bởi tên metric và toàn bộ tập nhãn**. Khi tên metric hoặc tên/giá trị của một nhãn thay đổi, Prometheus có thể coi dữ liệu đó là một series khác, kể cả khi nó vẫn đo cùng đại lượng. Vì vậy, quy tắc đặt tên không chỉ ảnh hưởng cách viết dashboard: nó còn quyết định tính ổn định của recording rules, alerting rules, truy vấn PromQL, lưu trữ TSDB và tích hợp Grafana.

Từ **Prometheus 3.0**, tên metric và tên label được phép sử dụng các ký tự UTF-8 hợp lệ. Trước đó, chúng phải tuân theo tập ký tự giới hạn, còn **giá trị label đã có thể chứa UTF-8**. Mặc dù phiên bản mới hỗ trợ tên linh hoạt hơn, hệ sinh thái exporter, client library, dịch vụ lưu trữ từ xa và công cụ truy vấn có thể triển khai hỗ trợ ở các thời điểm khác nhau. Trong môi trường hỗn hợp phiên bản, nên chọn tên tương thích truyền thống trừ khi có lý do rõ ràng để dùng Unicode hoặc dấu chấm. [Nguồn: Prometheus Data Model](https://prometheus.io/docs/concepts/data_model/) và [UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/).

Bài này tập trung vào ba lớp phải phân biệt:

1. **Quy tắc tên trong mô hình dữ liệu:** tên metric, tên label và giá trị label nào hợp lệ?
2. **Định dạng truyền dữ liệu qua HTTP scrape:** tên Unicode được biểu diễn hoặc chuyển đổi ra sao khi producer và Prometheus thương lượng định dạng?
3. **Cú pháp truy vấn và tính tương thích phiên bản:** PromQL, recording rules, exporter và dashboard phải tham chiếu tên nào?

```mermaid
flowchart LR
    A["Instrumented app / exporter<br/>Tên metric + tên/value label"] --> B["HTTP /metrics<br/>Content negotiation"]
    C["Prometheus 2.x / 3.x<br/>Validation & escaping"] --> B
    B --> D["Tên và nhãn thực tế sau scrape"]
    D --> E["TSDB<br/>Series identity"]
    E --> F["PromQL, rules, Grafana"]
    G["OTLP receiver<br/>Translation strategy"] --> E
```

Tên dữ liệu **xuất tại nguồn**, tên **truyền qua endpoint** và tên **cuối cùng được lưu** có thể khác nhau khi sử dụng escaping, translation hoặc relabeling. Điều cần kiểm tra trong vận hành là **tên thực sự tồn tại ở TSDB**.

## 2. Quy tắc truyền thống (legacy): dễ đọc, dễ tương thích

Trước Prometheus 3.0, tên metric và tên label bị giới hạn bởi các biểu thức chính quy dưới đây. Trong Prometheus 3.x, đây vẫn là bộ ký tự **được khuyến nghị** để có mức tương thích cao với các hệ thống khác.

| Đối tượng | Regex tương thích truyền thống | Ví dụ hợp lệ |
| --- | --- | --- |
| **Tên metric** | `[a-zA-Z_:][a-zA-Z0-9_:]*` | `http_requests_total`, `process_cpu_seconds_total`, `job:http_requests:rate5m` |
| **Tên label** | `[a-zA-Z_][a-zA-Z0-9_]*` | `job`, `instance`, `route`, `response_code` |
| **Giá trị label** | Có thể chứa UTF-8, không bị ràng buộc bởi hai regex trên | `region="Hà Nội"`, `route="/orders/:id"`, `environment="staging-us"` |

Theo bảng, `metric.total`, `api-request-total` và `đơn_hàng_total` **không phù hợp quy tắc tên legacy**, nhưng có thể hợp lệ với hệ thống hỗ trợ UTF-8 của Prometheus 3.x. Giá trị label `region="Đà Nẵng"` không đòi hỏi v3; nó đã hợp lệ ở các phiên bản trước.

### Các tiền tố và tên đặc biệt

- Dấu `:` hợp lệ trong **tên metric legacy**, nhưng Prometheus dành theo quy ước cho **recording rules**. Không nên đưa dấu hai chấm vào tên metric do ứng dụng/exporter tự xuất. Ví dụ `job:http_requests:rate5m` là tên recording rule hợp lệ.
- Các tên label bắt đầu bằng `__` được **dành riêng cho Prometheus**. Chẳng hạn `__name__` biểu diễn tên metric; các label nội bộ như `__address__` và `__meta_*` được sử dụng trong discovery/relabeling. Không tạo label nghiệp vụ tùy ý bắt đầu bằng hai dấu gạch dưới.
- `job` và `instance` thường được Prometheus gắn trong quá trình scrape, trở thành thành phần danh tính series; hãy tránh tự tạo giá trị gây xung đột không mong muốn.
- Các tên label `le` (classic histogram bucket) và `quantile` (summary quantile) có ý nghĩa chuyên biệt. Không dùng chúng cho ngữ cảnh khác trong cùng loại metric.

### Ví dụ đúng khi công bố metric

```text
# HELP api_http_requests_total Total API requests processed.
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",route="/orders/:id",status="200",region="Hà Nội"} 921
api_http_requests_total{method="POST",route="/orders",status="500",region="Hồ Chí Minh"} 12
```

Tên metric và tên label dùng ASCII tương thích legacy; **giá trị label** vẫn có Unicode. Việc hiển thị đúng các dấu tiếng Việt phụ thuộc vào endpoint và client dùng mã hóa UTF-8 nhất quán.

## 3. Quy ước tên có ý nghĩa nghiệp vụ, loại metric và đơn vị

Một tên hợp lệ về ký tự chưa chắc là tên nên dùng. Tài liệu Prometheus đề xuất tên có **tiền tố miền nghiệp vụ**, mô tả **một đại lượng**, dùng **đơn vị cơ sở**, và có hậu tố thích hợp.

| Bài toán | Tên nên dùng | Giải thích |
| --- | --- | --- |
| Số HTTP request tích lũy | `api_http_requests_total` | `_total` cho counter đếm sự kiện |
| Thời gian xử lý HTTP | `api_http_request_duration_seconds` | Dùng giây thay vì milliseconds |
| Dung lượng dữ liệu gửi | `api_response_size_bytes` | Dùng bytes, mô tả một đơn vị |
| Bộ nhớ đang sử dụng | `process_resident_memory_bytes` | Giá trị tức thời, không thêm `_total` |
| Tỷ lệ dùng tài nguyên | `worker_utilization_ratio` | Quy ước ratio từ 0 đến 1 |
| Thời điểm sự kiện gần nhất | `pipeline_last_success_timestamp_seconds` | Timestamp Unix được biểu diễn theo giây |

Ví dụ các tên `response_time` hoặc `api_size` tuy hợp lệ về ký tự nhưng **không rõ đơn vị**. Nếu người viết dashboard dùng milliseconds trong khi nhà sản xuất trả seconds, biểu đồ và cảnh báo có thể lệch 1.000 lần.

**Các nguyên tắc thực hành:**

1. Một metric chỉ nên đo **một loại đại lượng với một đơn vị nhất quán**, bất kể giá trị label nào.
2. Tên nên đại diện cho đại lượng; dùng label để phân loại. Ví dụ dùng `api_http_requests_total{method="GET"}` thay cho hai metric riêng `api_get_requests_total` và `api_post_requests_total`, nếu chúng có cùng ngữ nghĩa.
3. Tránh đặt ID động hoặc timestamp vào **tên metric**; tên metric thay đổi liên tục sẽ tạo series mới tương tự label có cardinality lớn.
4. Có thể dùng `_bucket`, `_sum`, `_count` cho các series do classic histogram xuất ra; không tự đặt tên nhầm với các thành phần histogram nếu không thực sự có loại metric tương ứng.
5. Giữ tên public ổn định: sửa tên metric là một thay đổi ảnh hưởng cả producer và consumer, tương tự thay đổi schema API.

Nguồn quy ước: [Metric and label naming](https://prometheus.io/docs/practices/naming/).

## 4. Điều gì thay đổi từ Prometheus 2.x sang 3.x?

Thay đổi quan trọng nhất là **Prometheus 3.0 cho phép tên metric và label chứa UTF-8 hợp lệ**. Bản thân Prometheus 3.x có thể lưu và truy vấn các tên đó; tuy nhiên, endpoint scrape và hệ thống nhận dữ liệu phải hỗ trợ đúng cách biểu diễn tên.

| Khía cạnh | Prometheus trước 3.0 | Prometheus từ 3.0 |
| --- | --- | --- |
| Tên metric/label | Bị giới hạn bởi regex legacy | Chấp nhận tên UTF-8 hợp lệ theo mô hình dữ liệu mới |
| Giá trị label | Đã hỗ trợ UTF-8 | Tiếp tục hỗ trợ UTF-8 |
| Tên có dấu chấm, dấu cách hoặc tiếng Việt | Không đáp ứng kiểm tra tên legacy nếu giữ nguyên | Có thể sử dụng sau khi encoding/scrape đúng |
| Truy vấn tên legacy | `api_http_requests_total{job="api"}` | Cú pháp cũ vẫn hoạt động |
| Truy vấn tên ngoài legacy | Cần chuyển tên sang dạng tương thích trước khi lưu/truy vấn | Dùng cú pháp tên có trích dẫn để tương thích |
| Khi producer/consumer không thống nhất | Thường cần chuyển đổi sang legacy | Có thể thương lượng escaping khi scrape |

Tính năng UTF-8 của server **không đồng nghĩa mọi client library, exporter, proxy, remote storage hoặc PromQL-compatible engine đều hỗ trợ**. Cần xác minh thành phần cụ thể của hệ thống. [Nguồn: UTF-8 migration guide](https://prometheus.io/docs/guides/utf8/).

### Ví dụ một metric có dấu chấm

Giả sử ứng dụng định nghĩa tên metric:

```text
http.server.request.duration
```

Trong hệ thống chỉ chấp nhận tên legacy, ký tự dấu chấm không hợp lệ. Producer có thể đổi thành tên tương thích như `http_server_request_duration` theo cơ chế escaping/normalization. Trên Prometheus 3.x, nếu producer và Prometheus cùng hỗ trợ UTF-8 và thương lượng `allow-utf-8`, tên có dấu chấm có thể được giữ nguyên.

**Hệ quả:** dashboard truy vấn `http_server_request_duration` có thể không còn tìm thấy dữ liệu mới nếu sau nâng cấp dữ liệu được lưu với tên `http.server.request.duration`. Đây là **đổi danh tính metric**, không chỉ đổi cách hiển thị.

## 5. Cú pháp PromQL khi tên metric và label dùng Unicode

Với tên thuộc bộ ký tự truyền thống, cú pháp rất quen thuộc:

```promql
api_http_requests_total{job="api",region="Hà Nội"}
```

Với tên metric có dấu chấm hoặc Unicode ngoài bộ legacy, để tương thích với nhiều phiên bản PromQL 3.x, **đặt tên metric trong dấu ngoặc kép bên trong selector `{...}`**. Nếu tên label cũng nằm ngoài bộ legacy, tên label ấy cũng cần được trích dẫn:

```promql
{"http.server.request.duration", "service.name"="checkout"}

{"nhiệt_độ_celsius", "địa_điểm"="Hà Nội"}
```

Tên metric cũng có thể được chọn bằng nhãn đặc biệt `__name__`:

```promql
{__name__="http.server.request.duration", "service.name"="checkout"}
```

Đối với metric legacy, hai cách viết dưới đây tương đương về tập series được chọn:

```promql
api_http_requests_total{job="api"}
{__name__="api_http_requests_total",job="api"}
```

**Phân biệt:** dấu ngoặc kép ở `"service.name"` bao quanh **tên nhãn**, còn `"checkout"` là **giá trị nhãn**. Giá trị nhãn vốn là chuỗi, luôn viết trong dấu ngoặc kép ở dạng selector chuẩn kể cả khi chỉ chứa ASCII.

Một số phiên bản Prometheus mới bổ sung khả năng dùng tên Unicode hoặc dấu chấm **không cần trích dẫn** trong đầu vào PromQL, có hỗ trợ tùy theo phiên bản và cờ tính năng như `--enable-feature=promql-unquoted-utf8-names`. Khi viết rules và dashboard chia sẻ qua nhiều môi trường, **ưu tiên cú pháp trích dẫn** để giảm phụ thuộc khả năng của parser. [Nguồn: PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) và [Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/).

### Ví dụ về aggregation

```promql
# Tính trung bình tốc độ từ metric có tên legacy
sum by (job) (rate(api_http_requests_total[5m]))

# Đọc metric Gauge có tên chứa dấu chấm
{"app.queue.depth", "service.name"="payments"}
```

Đổi tên metric để tương thích mà không sửa PromQL, recording rule và dashboard sẽ khiến truy vấn cũ **không trả về series mới**. Việc hỗ trợ Unicode nên được xem là một thay đổi hợp đồng metric giữa các hệ thống.

## 6. HTTP exposition: tên UTF-8 được truyền đi như thế nào?

Prometheus không tự đọc biến trong ứng dụng: nó **scrape HTTP endpoint `/metrics`**. Trong quy trình này, Prometheus và producer có thể thương lượng:

- **Định dạng truyền dữ liệu** (*exposition format*), thông qua HTTP `Accept` và `Content-Type`; ví dụ Prometheus text format hoặc định dạng OpenMetrics được hỗ trợ.
- **Cơ chế escape tên** (*escaping scheme*), thông qua tham số `escaping=...` trong header liên quan, nhằm quyết định cách biểu diễn tên chứa ký tự ngoài bộ legacy.

Ví dụ một response ở **Prometheus text format**:

```text
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP api_http_requests_total Total API requests.
# TYPE api_http_requests_total counter
api_http_requests_total{region="Hà Nội",method="GET"} 250
```

Trong ví dụ trên, **body** gồm các dòng `# HELP`, `# TYPE` và các mẫu đo. Header `Content-Type` ở trên chỉ dùng để minh họa metadata của **HTTP response**, không phải một dòng trong body `/metrics`. Text format dùng ký tự xuống dòng `\n` và yêu cầu kết thúc bằng xuống dòng. Khi có tên metric hoặc label ngoài bộ legacy, định dạng text hỗ trợ **cú pháp có trích dẫn** bên trong phần selector, tùy hỗ trợ của producer/consumer và cách thương lượng.

Ví dụ biểu diễn một sample có tên metric và nhãn chứa dấu chấm:

```text
{"http.server.request.duration","service.name"="checkout",route="/pay"} 0.245
```

Đây là cú pháp **mẫu text khi dùng tên đã được trích dẫn**, chỉ thích hợp khi cả hai phía hỗ trợ kiểu tên đó. Đừng tự gửi mẫu trên cho một bộ parser chỉ hỗ trợ legacy. Khi tự viết exporter, nên dùng client library có hỗ trợ định dạng và content negotiation tương ứng; nếu tự serialize, phải xử lý chính xác escape dấu ngoặc kép, dấu gạch chéo ngược và xuống dòng.

### Thay đổi về `Content-Type` khi chuyển lên Prometheus 3.x

**Prometheus 3.0 kiểm tra `Content-Type` của HTTP response chặt hơn Prometheus 2.x.** Trước đó, khi header thiếu hoặc không nhận diện được, Prometheus 2.x thường thử giải mã theo Prometheus text format. Từ v3, scrape **mặc định thất bại** khi thiếu `Content-Type`, header không phân tích được hoặc media type không được hỗ trợ.

Các ví dụ header thông dụng:

```http
Content-Type: text/plain;version=0.0.4
Content-Type: application/openmetrics-text;version=1.0.0
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
```

Ba dòng trên là **ba ví dụ độc lập**, không phải ba header `Content-Type` trả về cùng một response. Server phải dùng một kiểu phù hợp với body thực tế. Nếu đang xử lý một exporter cũ không gửi đúng header, nên sửa exporter. Trong giai đoạn chuyển tiếp, cấu hình `fallback_scrape_protocol` có thể cho phép chọn rõ định dạng dự phòng, ví dụ:

```yaml
scrape_configs:
  - job_name: legacy-api
    static_configs:
      - targets: ["legacy-api:8080"]
    fallback_scrape_protocol: PrometheusText0.0.4
```

Cấu hình fallback chỉ hữu ích khi **body thật sự có định dạng đã chọn**; nó không sửa tên Unicode không tương thích hoặc nội dung metrics lỗi. Khi nâng cấp từ v2 lên v3, kiểm tra cả `Content-Type` trước khi tìm nguyên nhân ở validation/escaping. [Nguồn: Prometheus 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/).

Nguồn: [Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

## 7. Bốn cơ chế escaping tên khi scrape

Khi tên có ký tự không phù hợp regex legacy, producer có thể trả về dạng đã chuyển đổi theo tham số `escaping`. Định nghĩa chính thức có bốn lựa chọn:

| Cơ chế | Hành vi chính | Ví dụ với `metric.name` |
| --- | --- | --- |
| `allow-utf-8` | Giữ nguyên tên UTF-8 hợp lệ; dùng cú pháp trích dẫn khi cần | `metric.name` |
| `underscores` | Thay ký tự ngoài tập legacy bằng `_` | `metric_name` |
| `dots` | Thay `.` thành `_dot_`, `_` có sẵn thành `__`; các ký tự không hợp lệ khác thành `_` | `metric_dot_name` |
| `values` | Thêm `U__` và mã hóa ký tự ngoài legacy bằng mã Unicode hex; escape dấu `_` | `U__metric_2E_name` |

Đây là **quy tắc chuyển đổi tên trong quá trình biểu diễn metrics**, không phải phép đổi tên hàng loạt những series cũ đã nằm trong TSDB. Cần hiểu khả năng mất thông tin của từng cơ chế.

### Vì sao `underscores` có thể va chạm tên?

```text
Tên nguồn A: http.server.requests
Tên nguồn B: http-server-requests

Sau escaping=underscores:
A -> http_server_requests
B -> http_server_requests
```

Hai tên gốc khác nhau bị chuyển thành **cùng tên**. Nếu chúng có chung tập nhãn và được xuất đồng thời, sẽ gây va chạm series hoặc mẫu trùng trong một scrape, thay vì tạo hai series độc lập. Sự khác biệt có thể còn nghiêm trọng hơn nếu một metric đo request và metric kia đo giá trị khác nhưng cuối cùng bị gộp nhầm dưới một tên.

**Cơ chế `dots`** phân biệt dấu chấm và dấu gạch dưới tốt hơn cho những tên đơn giản, nhưng không bảo đảm phục hồi mọi ký tự Unicode tùy ý. Nó cũng biến dấu gạch dưới gốc thành hai dấu, ví dụ `metric_name` có thể thành `metric__name` khi chọn chế độ này.

**Cơ chế `values`** hướng tới biểu diễn có thể khôi phục tên gốc qua mã ký tự. Đổi lại, tên tạo ra dài và khó đọc hơn, nên không phải lựa chọn dễ dùng nhất cho truy vấn thủ công.

Nếu producer không nhận được yêu cầu escape từ client, chuẩn khuyến nghị mặc định dùng `underscores`. Để yêu cầu giữ UTF-8 khi scrape, Prometheus gửi tham số `escaping=allow-utf-8` trong `Accept`; producer có thể tiếp tục dùng tên đã chuyển đổi nếu cách triển khai của nó không hỗ trợ UTF-8 đầy đủ. Khi troubleshooting phải **xem response thực tế**, không chỉ nhìn cấu hình phía Prometheus. [Nguồn: UTF-8 escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/).

## 8. Cấu hình validation và escaping trong Prometheus 3.x

Ở Prometheus 3.x, cấu hình có thể điều khiển việc **chấp nhận tên nào** và **yêu cầu producer escape ra sao**. Hai khái niệm không giống nhau:

- `metric_name_validation_scheme`: dùng `utf8` (mặc định theo cấu hình Prometheus 3.x hiện hành) hoặc `legacy` để xác định tên được chấp nhận khi scrape.
- `metric_name_escaping_scheme`: chọn `allow-utf-8`, `underscores`, `dots` hoặc `values` để thương lượng cách biểu diễn tên do producer cung cấp.

Ví dụ: một job mới hỗ trợ UTF-8, một job cần giữ tương thích legacy:

```yaml
global:
  scrape_interval: 15s
  metric_name_validation_scheme: utf8

scrape_configs:
  - job_name: modern-api
    static_configs:
      - targets: ["modern-api:8080"]
    metric_name_validation_scheme: utf8
    metric_name_escaping_scheme: allow-utf-8

  - job_name: legacy-exporter
    static_configs:
      - targets: ["legacy-exporter:9100"]
    metric_name_validation_scheme: legacy
    metric_name_escaping_scheme: underscores
```

Cấu hình trên mô tả cách **server Prometheus 3.x** vận hành; nó không nâng cấp thư viện đang chạy trong ứng dụng, cũng không bảo đảm exporter sẽ thực hiện đúng cơ chế được thương lượng. Khi không khai báo riêng escaping, Prometheus suy ra mặc định tương ứng với validation scheme: `utf8` thường đi với `allow-utf-8`, còn `legacy` đi với `underscores`.

**Kiểm tra vận hành sau khi cấu hình:**

1. Xác nhận phiên bản Prometheus server, phiên bản client library và exporter.
2. Kiểm tra `/metrics` thực tế với header `Accept` mà client gửi, cả tên metric và tên label sau chuyển đổi.
3. Mở **Status → Targets** để xem có lỗi parse/scrape, rồi dùng PromQL để xác định tên đã được lưu.
4. So sánh kết quả trước và sau đổi validation/escaping; đặc biệt kiểm tra các tên có dấu chấm, dấu gạch ngang và tên Unicode.
5. Kiểm tra dashboard Grafana, recording rules và alerting rules đang dùng tên trước chuyển đổi.

Chỉ bật `legacy` khi có nhu cầu tương thích cụ thể; nếu producer gửi tên không hợp lệ theo validation đang chọn mà không escape, scrape có thể thất bại. Ngược lại, yêu cầu `underscores` không tự đảm bảo các tên nguồn khác nhau sẽ không bị chuyển thành một tên trùng nhau.

Nguồn cấu hình: [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

## 9. Unicode trong label values, chuỗi escape và nhãn rỗng

**Giá trị label** độc lập với quy tắc tên metric/label. Ví dụ:

```text
orders_created_total{region="Đà Nẵng",channel="ứng dụng di động"} 42
```

Ở đây tên metric và tên label thuộc tập legacy; chỉ **giá trị label** chứa Unicode. Đây là trường hợp tương thích tốt cả trước và sau v3, với điều kiện dữ liệu là UTF-8 hợp lệ.

Các ký tự đặc biệt bên trong chuỗi có trích dẫn phải được escape đúng. Ví dụ nội dung `\`, `"`, xuống dòng không thể tự ý đặt trực tiếp vào token nếu làm hỏng định dạng text. Khi công bố metric, nên để client library serialize label values thay vì ghép chuỗi bằng tay.

### Giá trị label rỗng và label vắng mặt

Theo mô hình dữ liệu Prometheus, **label có giá trị rỗng được coi tương đương label không có mặt**:

```promql
# Các bộ lọc này có thể khớp series với region="" hoặc region không hiện diện
api_http_requests_total{region=""}
```

Trong thiết kế metric, không nên dùng label rỗng để cố phân biệt trạng thái “chưa rõ” với “không có label”. Nếu cần phân biệt về nghiệp vụ, hãy dùng các giá trị có ý nghĩa rõ ràng, chẳng hạn `region="unknown"`, đồng thời cân nhắc tính nhất quán của dữ liệu.

**Chú ý Unicode khi đặt tên:** hai chuỗi nhìn gần giống nhau có thể được tạo bằng những chuỗi mã Unicode khác nhau tùy hệ thống nguồn. Trước khi phân phối metric từ nhiều ngôn ngữ hoặc nguồn dữ liệu, thống nhất cách đặt tên và chuẩn hóa ở producer để tránh khó tìm kiếm và lỗi không khớp nhãn. Đặc biệt không lấy nguyên chuỗi nhập của người dùng làm tên metric/label động; đó còn là nguồn tăng cardinality.

## 10. Tương thích OpenMetrics, OTLP và hệ sinh thái ngoài Prometheus

Tính tương thích tên có ít nhất **ba ranh giới**:

| Ranh giới | Cần kiểm tra | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Producer → Prometheus qua `/metrics` | Exposition format, `Accept`/`Content-Type`, escaping | Producer và scraper không thống nhất tên, scrape thất bại hoặc bị đổi tên |
| OpenTelemetry/OTLP → Prometheus | Translation strategy, unit/type suffixes, hỗ trợ UTF-8 | Tên chuyển đổi khác tên ban đầu; các metric có thể bị trùng tên |
| Prometheus → PromQL/Grafana/remote storage | Cú pháp tên được hỗ trợ, cấu hình backend, khả năng ingest Unicode | Dashboard/rules sai tên, dữ liệu bị thiếu hoặc không được chấp nhận |

**Prometheus text format** và **OpenMetrics** đều phục vụ công bố metrics nhưng có quy tắc giao thức và metadata khác nhau; không nên chỉ thay `Content-Type` rồi giả định body của hai định dạng hoàn toàn tương đương. Chẳng hạn, OpenMetrics text 1.0.0 yêu cầu dòng kết thúc `# EOF`, trong khi Prometheus text 0.0.4 không có yêu cầu đó. Đặc biệt, định dạng scrape **không đồng nghĩa với định dạng block TSDB trên đĩa**.

Nếu đồng thời lên kế hoạch *downgrade* server, cần xét **định dạng TSDB** riêng: theo hướng dẫn nâng cấp v3, dữ liệu TSDB do Prometheus 3.x sử dụng chỉ đọc lại bằng Prometheus **2.55 hoặc mới hơn**, nên không thể mặc nhiên quay về bản 2.x cũ bất kỳ và giữ nguyên thư mục dữ liệu.

Với **OpenTelemetry**, tên metric/attribute thường dùng dấu chấm, chẳng hạn `http.server.request.duration` hay `service.name`. Prometheus 3.x có hỗ trợ UTF-8 ở phía storage, nhưng bộ nhận OTLP có thể **vẫn mặc định chuẩn hóa tên** theo chiến lược dịch để tương thích Prometheus legacy. Muốn giữ nguyên ký tự từ OTLP cần chọn chiến lược phù hợp cho phiên bản đang sử dụng, ví dụ:

```yaml
# Chỉ là phần cấu hình OTLP trong prometheus.yml trên bản hỗ trợ
otlp:
  translation_strategy: NoTranslation
```

Khi bỏ chuyển đổi tên và không thêm hậu tố đơn vị/loại metric, cần kiểm tra **va chạm tên** giữa các metric cùng tên nhưng khác đơn vị hoặc kiểu. Không áp dụng cấu hình này một cách máy móc cho mọi hệ thống OTLP; cân nhắc các dashboard, rules và backend đang nhận metric.

Chi tiết: [Using Prometheus as an OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/), [Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

## 11. Tình huống nâng cấp: cùng số liệu nhưng Grafana không còn hiển thị

**Bối cảnh:** API xuất metric nguồn có tên `checkout.payment.duration`. Trước nâng cấp, một exporter hoặc collector chuyển tên này thành `checkout_payment_duration`, và dashboard Grafana dùng:

```promql
avg_over_time(checkout_payment_duration{job="checkout"}[5m])
```

Sau khi nâng Prometheus và exporter, job bắt đầu thương lượng `allow-utf-8`. Nếu exporter nay giữ nguyên tên nguồn, series mới được lưu là `checkout.payment.duration`. Truy vấn dashboard cũ không còn khớp dữ liệu mới, dù target vẫn scrape thành công (`up=1`).

**Cách chẩn đoán và xử lý:**

1. Kiểm tra `up{job="checkout"}`: nếu bằng 1, pipeline scrape cơ bản đang hoạt động.
2. Dùng metric name selector để tìm cả tên cũ và tên mới:

   ```promql
   {__name__="checkout_payment_duration",job="checkout"}
   {__name__="checkout.payment.duration",job="checkout"}
   ```

3. Xác minh cấu hình `metric_name_validation_scheme`, `metric_name_escaping_scheme` và tên ở HTTP response. Đừng suy tên cuối cùng chỉ từ mã nguồn ứng dụng.
4. Nếu cần hỗ trợ cả hai luồng, xác định **một tên chuẩn duy nhất** và chuyển đổi có kiểm soát tại nguồn/collector, hoặc cập nhật dashboard và recording rules theo lộ trình nâng cấp. Chú ý thời gian lịch sử vẫn chứa tên cũ và dữ liệu sau đổi tên mang danh tính mới; truy vấn range qua thời điểm chuyển đổi có thể phải xử lý cả hai tên.
5. Thử alerting rules, recording rules và Grafana với tên thực tế sau ingest, đặc biệt các truy vấn đang dùng label matchers trên nhãn có dấu chấm.

**Tránh cách sửa sai:** xóa tất cả dấu chấm và dấu gạch ngang bằng regex tùy ý mà không kiểm tra va chạm. Hai metric khác nhau có thể bị đổi thành cùng một tên. Nếu cần tên giữ được thông tin gốc khi phải dùng legacy, chọn cơ chế escaping phù hợp với khả năng producer và consumer.

## 12. Checklist quyết định đặt tên trước khi đưa vào production

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Metric đo đại lượng nào, đơn vị nào? | Tên rõ nghĩa, dùng đơn vị cơ sở, hậu tố đúng kiểu |
| Tên metric/label có cần Unicode hay dấu chấm? | Có lý do cụ thể và tất cả thành phần liên quan đều hỗ trợ |
| Giá trị nhãn có biến thiên vô hạn? | Không đưa user ID/request ID/URL động vào label; kiểm soát cardinality |
| Server Prometheus và producer dùng cùng escaping không? | Đã xem giao thức HTTP và tên thực tế sau ingest |
| Truy vấn PromQL có cần quoted-name syntax? | Rules/dashboard đã dùng cú pháp tương thích |
| Có va chạm sau normalization không? | Đã đối chiếu tên nguồn và tên sau chuyển đổi |
| Có phụ thuộc vào job/instance/relabeling không? | Đã kiểm tra danh tính cuối cùng trong TSDB |
| Nâng cấp xong thì lịch sử dữ liệu thế nào? | Có kế hoạch theo dõi tên cũ/mới trong giai đoạn chuyển đổi |

### Bài tập tự kiểm tra

**Câu 1.** Trong Prometheus 2.x, biểu thức `api_orders_total{city="Cần Thơ"}` có hợp lệ không? Còn `đơn_hàng_total{city="Cần Thơ"}`?

**Đáp án:** Ví dụ thứ nhất hợp lệ theo các quy tắc tên legacy, vì `city` là tên label ASCII và `"Cần Thơ"` là giá trị label UTF-8. Ví dụ thứ hai có tên metric Unicode ngoài bộ legacy nên không phù hợp quy tắc tên của Prometheus 2.x.

**Câu 2.** Với Prometheus 3.x, viết selector cho tên metric `http.server.request.duration` và tên label `service.name` có giá trị `cart`.

**Đáp án:**

```promql
{"http.server.request.duration", "service.name"="cart"}
```

**Câu 3.** Hai tên nguồn `http.requests` và `http-requests` có an toàn khi dùng `escaping=underscores` không?

**Đáp án:** Không bảo đảm. Cả hai có thể thành `http_requests`. Phải tránh va chạm hoặc chọn cơ chế mã hóa có khả năng phân biệt tên gốc.

**Câu 4.** Sau nâng cấp, `up=1` nhưng metric cũ không xuất hiện. Có phải Prometheus đã xóa lịch sử?

**Đáp án:** Chưa đủ bằng chứng. Cần kiểm tra tên metric mới, escaping, translation, relabeling và truy vấn tại các mốc thời gian. Tên mới tạo series khác; điều đó tự nó không chứng minh các block lịch sử bị xóa.

## 13. Điểm cần ghi nhớ

1. **Legacy regex** cho tên metric là `[a-zA-Z_:][a-zA-Z0-9_:]*`, cho tên label là `[a-zA-Z_][a-zA-Z0-9_]*`. Đây vẫn là lựa chọn tương thích nhất.
2. **Prometheus 3.0 thêm hỗ trợ UTF-8 cho tên metric/label**; giá trị label đã hỗ trợ UTF-8 ở các bản cũ.
3. **Tên metric và nhãn sau scrape quyết định danh tính trong TSDB.** Escaping hoặc translation có thể đổi danh tính và làm dashboard/rules cũ không còn khớp.
4. **PromQL dùng quoted-name syntax** cho tên ngoài legacy để tăng khả năng chạy trên nhiều bản Prometheus 3.x: `{"metric.name", "label.name"="value"}`.
5. **`allow-utf-8`, `underscores`, `dots`, `values`** khác nhau về cách chuyển đổi và khả năng giữ thông tin tên gốc; `underscores` có thể gây va chạm.
6. **Validation, exposition format, OTLP translation và TSDB storage là những lớp khác nhau.** Khi nâng cấp, kiểm tra producer, server, backend truy vấn và các rules như một chuỗi thống nhất.

### Tài liệu chính thức để đối chiếu

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/)
- [Prometheus – UTF-8 escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
- [Prometheus – Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – OpenTelemetry integration](https://prometheus.io/docs/guides/opentelemetry/)
