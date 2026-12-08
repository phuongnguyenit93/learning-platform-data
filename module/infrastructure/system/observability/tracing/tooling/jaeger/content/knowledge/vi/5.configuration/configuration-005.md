# Khai báo jaeger_query cho HTTP, gRPC và giao diện người dùng

Trong Jaeger v2, extension **jaeger_query** khởi chạy các máy chủ HTTP và gRPC để đọc trace từ storage. Máy chủ HTTP đồng thời phục vụ Jaeger UI, vì vậy giao diện người dùng và HTTP query API dùng chung một listener. Máy chủ gRPC cung cấp Query API cho các ứng dụng và công cụ cần truy vấn trace theo giao thức Protobuf.

Việc cấu hình đúng extension này cần bảo đảm ba phần khớp nhau: backend lưu trace mà query service đọc, địa chỉ/cổng mà HTTP và gRPC server lắng nghe, và đường dẫn mà trình duyệt hoặc reverse proxy sử dụng để mở UI. Nếu chỉ mở cổng mà chưa trỏ query extension đến storage đúng, giao diện vẫn có thể chạy nhưng không tìm thấy trace.

## Vai trò của jaeger_query trong kiến trúc Jaeger v2

Jaeger v2 sử dụng cấu hình YAML theo định dạng OpenTelemetry Collector. Các thành phần tiếp nhận trace nằm trong pipeline receiver → processor → exporter; **jaeger_query** là extension phục vụ việc đọc dữ liệu sau khi trace đã được ghi vào storage.

~~~mermaid
flowchart LR
    A["Ứng dụng OpenTelemetry"] -->|"OTLP :4317 / :4318"| B["Collector pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D[("Trace storage")]
    D --> E["jaeger_query extension"]
    E --> F["HTTP :16686"]
    E --> G["gRPC :16685"]
    F --> H["Jaeger UI / HTTP Query API"]
    G --> I["QueryService Protobuf"]
~~~

Query extension không phải OTLP receiver. Cổng OTLP mặc định là **4317** cho gRPC và **4318** cho HTTP; hai cổng này nhận trace từ ứng dụng. Cổng query mặc định là **16685** cho gRPC và **16686** cho HTTP/UI. Phân biệt hai nhóm cổng giúp tránh lỗi phổ biến là cấu hình ứng dụng gửi trace vào cổng query hoặc kiểm tra UI trên cổng OTLP.

| Cổng mặc định | Giao thức | Chức năng |
| --- | --- | --- |
| **16686** | HTTP | Jaeger UI và HTTP Query API. |
| **16685** | gRPC | QueryService, khuyến nghị dùng API v3 Protobuf cho truy vấn có lập trình. |
| **4317** | OTLP gRPC | Ứng dụng gửi trace vào collector. |
| **4318** | OTLP HTTP | Ứng dụng gửi trace vào collector. |

Các cổng có thể thay đổi trong cấu hình. Hãy đồng bộ giá trị endpoint với Service Kubernetes, port mapping của container, firewall và cấu hình client.

## Gắn query extension với trace storage

Jaeger dùng extension **jaeger_storage** để khai báo các backend lưu trace. Query extension tham chiếu backend bằng tên trong trường **storage.traces**. Cách dùng tên tham chiếu này cho phép thành phần ghi và thành phần đọc dùng chung cấu hình storage.

Ví dụ khai báo một backend bộ nhớ:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_local
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Trong ví dụ:

- **jaeger_storage.backends.traces_local** tạo backend trace có tên traces_local.
- **jaeger_query.storage.traces** tham chiếu đúng tên backend đó.
- **grpc.endpoint** xác định địa chỉ và cổng gRPC query server.
- **http.endpoint** xác định địa chỉ và cổng HTTP query server, cũng là nơi phục vụ UI.
- Cả hai extension phải được khai báo trong **service.extensions** để được khởi chạy.

Tên backend trong hai phần phải khớp chính xác. Nếu đổi tên **traces_local** trong storage extension nhưng quên đổi tham chiếu ở query extension, query server không thể khởi tạo storage như mong muốn.

Backend memory phù hợp để thử nghiệm trong một tiến trình. Dữ liệu nằm trong bộ nhớ của tiến trình đó và mất khi tiến trình dừng. Khi triển khai collector và query thành hai tiến trình riêng, hai tiến trình không chia sẻ cùng một vùng nhớ. Khi đó, hãy dùng backend bên ngoài mà cả hai tiến trình đều truy cập được, chẳng hạn Elasticsearch, OpenSearch, Cassandra hoặc remote storage được hỗ trợ; cấu hình tên backend và thông tin kết nối tương ứng ở cả nơi ghi và nơi đọc.

### Cấu hình all-in-one để thử query và UI

Ví dụ đầy đủ dưới đây tiếp nhận trace OTLP, ghi vào memory storage và cho phép query extension đọc lại trace. Cấu hình này phù hợp cho máy local hoặc bài thực hành:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_local
    base_path: /
    ui:
      log_access: true
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Khởi chạy binary với file cấu hình:

~~~bash
jaeger --config config.yaml
~~~

Sau khi tiến trình khởi động thành công, mở **http://localhost:16686/** để truy cập Jaeger UI. Ứng dụng gửi trace đến OTLP gRPC trên cổng 4317 hoặc OTLP HTTP trên cổng 4318. Khi exporter ghi span thành công vào traces_local, UI và query API có thể đọc dữ liệu từ cùng backend.

Đây là cấu hình local có memory storage. Nó không phù hợp để giữ dữ liệu lâu dài hoặc chạy nhiều replica query độc lập. Khi tách vai trò collector và query, hãy thay memory bằng backend dùng chung và cấp cấu hình storage phù hợp cho cả hai.

## Cấu hình HTTP query server

HTTP server được khai báo trong **extensions.jaeger_query.http**. Trường endpoint có dạng host:port:

~~~yaml
extensions:
  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
~~~

Một số lựa chọn bind thường gặp:

| Endpoint | Ý nghĩa |
| --- | --- |
| **127.0.0.1:16686** | Chỉ nhận kết nối từ loopback của máy chạy Jaeger. Hữu ích khi UI được truy cập qua SSH tunnel hoặc reverse proxy cục bộ. |
| **0.0.0.0:16686** | Lắng nghe trên mọi interface IPv4 của môi trường chạy Jaeger. Thường cần trong container hoặc Pod để các máy khác truy cập qua network. |
| **jaeger-query.internal:16686** | Bind vào một hostname/interface cụ thể nếu môi trường có cấu hình mạng tương ứng và hostname phân giải được tại tiến trình. |

HTTP listener phục vụ cả HTML, static assets của UI và API. Vì vậy, không cần tạo một HTTP server riêng cho UI. Cổng 16686 cũng là cổng HTTP query API; các client có thể gọi API này mà không cần thao tác qua giao diện trình duyệt.

### HTTP Query API

API HTTP ổn định hiện hành là JSON version của QueryService v3. Ví dụ, lấy một trace theo trace ID:

~~~bash
curl -sS "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Đường dẫn trên trả về trace theo định dạng JSON dựa trên mô hình OTLP. Có thể thêm tham số **prettyPrint=true** để định dạng JSON dễ đọc:

~~~bash
curl -sS "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736?prettyPrint=true"
~~~

Jaeger UI sử dụng các HTTP API v3 để tải trace. Một số route khác dưới **/api/** phục vụ nội bộ cho giao diện, ví dụ chức năng dependencies hoặc performance monitoring. Những route nội bộ này có thể thay đổi giữa các phiên bản và không nên dùng làm hợp đồng tích hợp cho ứng dụng bên ngoài. Với client cần truy vấn ổn định, ưu tiên HTTP API v3 hoặc gRPC QueryService v3.

### Bật access log

Có thể bật access log của query UI/API:

~~~yaml
extensions:
  jaeger_query:
    ui:
      log_access: true
~~~

Đặt **log_access** trong cấu hình **jaeger_query.ui**. Access log giúp đối chiếu yêu cầu HTTP với thời điểm người vận hành truy vấn và điều tra lỗi route hoặc client. Cần áp dụng chính sách lưu log phù hợp, tránh ghi các header hoặc thông tin nhạy cảm không cần thiết ở lớp proxy phía trước.

## Cấu hình gRPC query server

gRPC query server được khai báo trong **extensions.jaeger_query.grpc**:

~~~yaml
extensions:
  jaeger_query:
    grpc:
      endpoint: 0.0.0.0:16685
~~~

Cổng **16685** cung cấp dịch vụ **jaeger.api_v3.QueryService** với dữ liệu Protobuf dựa trên mô hình OTLP. API v3 gRPC là lựa chọn được khuyến nghị cho ứng dụng cần truy vấn có lập trình. Jaeger vẫn hỗ trợ QueryService API v2 cũ để tương thích với client hiện hữu.

gRPC phù hợp khi client muốn dùng IDL và stub sinh từ Protobuf, truyền dữ liệu có cấu trúc và sử dụng cơ chế gRPC thay vì tự xử lý JSON/HTTP. Client cần biết endpoint, service definition và chính sách TLS/authentication mà query server yêu cầu.

Có thể kiểm tra server gRPC bằng công cụ grpcurl nếu reflection được bật trong binary:

~~~bash
grpcurl -plaintext localhost:16685 list
~~~

Kết quả liệt kê các service gRPC mà server công bố. Trong môi trường có TLS, không dùng **-plaintext**; hãy cấu hình CA và chứng thư client/server phù hợp. Nếu reflection bị giới hạn hoặc client không hỗ trợ reflection, hãy dùng file Protobuf IDL của Jaeger để tạo client và gọi QueryService.

HTTP reverse proxy không tự bảo vệ gRPC listener. Nếu HTTP UI được bảo vệ qua proxy nhưng cổng 16685 vẫn mở trực tiếp, client trong mạng có thể truy cập query API gRPC theo chính sách mạng của host. Hãy bind gRPC vào interface nội bộ hoặc cấu hình TLS và authentication độc lập cho gRPC.

## Phục vụ Jaeger UI và tùy chỉnh giao diện

Jaeger UI được phục vụ ngay trên HTTP endpoint của query extension. Khi mở địa chỉ gốc, trình duyệt tải trang HTML và static assets; các thao tác tìm service, operation và trace tiếp tục gọi HTTP query API.

Có thể chỉ định file cấu hình UI bằng **ui.config_file**:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
      log_access: true
~~~

File UI có thể ở định dạng JSON hoặc JavaScript. Với JSON, file chứa trực tiếp đối tượng cấu hình. Với JavaScript, file phải định nghĩa hàm cấp cao nhất tên **UIConfig()** và hàm đó phải trả về đối tượng cấu hình; thiếu hàm này có thể khiến query service không tải được cấu hình UI khi khởi động.

Ví dụ file JSON đơn giản:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": false
  },
  "search": {
    "maxLookback": {
      "label": "2 Days",
      "value": "2d"
    },
    "maxLimit": 1500
  },
  "criticalPathEnabled": true,
  "traceIdDisplayLength": 16
}
~~~

Các trường trong ví dụ:

- **themes.enabled** bật nút cho phép người dùng chuyển giữa giao diện sáng và tối. Mặc định tùy chọn này tắt.
- **dependencies.menuEnabled** điều khiển nút Dependencies; **dagMaxNumServices** giới hạn số service trước khi đồ thị dependency bị tắt để tránh biểu diễn quá lớn.
- **monitor.menuEnabled** điều khiển tab Monitor. Chỉ bật khi hệ thống đã cấu hình dữ liệu SPM và metrics storage tương ứng.
- **search.maxLookback** giới hạn các khoảng thời gian tìm kiếm tối đa được hiển thị; **search.maxLimit** giới hạn số kết quả.
- **criticalPathEnabled** bật trực quan hóa critical path.
- **traceIdDisplayLength** điều khiển số ký tự trace ID hiển thị trong UI, giúp danh sách dễ đọc hơn.

UI config là cấu hình trình bày và hành vi của frontend. Nó không thay thế cấu hình storage, không mở cổng HTTP/gRPC và không cấp quyền truy cập. Nếu file JSON không đọc được, sai cú pháp hoặc không được mount vào đúng đường dẫn trong container, query service có thể báo lỗi khi tải cấu hình UI.

### Tab Monitor và metrics storage

Jaeger query extension có thể đọc metrics backend riêng để phục vụ Service Performance Monitoring. Nếu dùng SPM, khai báo backend metrics trong **jaeger_storage.metric_backends**, sau đó tham chiếu tên backend ở **jaeger_query.storage.metrics**. File UI có thể bật menu Monitor bằng **monitor.menuEnabled**.

Ví dụ phần khai báo rút gọn:

~~~yaml
extensions:
  jaeger_storage:
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: traces_local
      metrics: metrics_prometheus
    ui:
      config_file: /etc/jaeger/ui-config.json
~~~

Phần này giả định trace backend **traces_local** đã được khai báo trong cùng storage extension. Metrics backend cần được cấu hình và có dữ liệu phù hợp; chỉ bật menu Monitor trong UI không tự tạo RED metrics hoặc thay thế hệ thống Prometheus.

## Cấu hình base_path khi chạy sau reverse proxy

Theo mặc định, Jaeger UI và HTTP routes được phục vụ ở đường dẫn gốc của host. Khi chia sẻ hostname với ứng dụng khác, reverse proxy có thể đưa Jaeger vào một prefix, ví dụ:

~~~text
https://observability.example.com/jaeger/
~~~

Jaeger phân biệt prefix bên ngoài mà trình duyệt nhìn thấy và prefix bên trong mà proxy chuyển tiếp đến Jaeger. **base_path** mô tả prefix bên trong mà Jaeger nhận được; reverse proxy chịu trách nhiệm ánh xạ URL công khai sang đường dẫn nội bộ.

| Proxy chuyển tiếp đến Jaeger | Giá trị base_path |
| --- | --- |
| Gửi request đến root, ví dụ proxy loại bỏ prefix /jaeger trước khi forward | **/** |
| Giữ nguyên prefix /jaeger trong đường dẫn gửi đến Jaeger | **/jaeger** |
| Rewrite prefix bên ngoài sang prefix nội bộ khác, ví dụ /observe | **/observe** |

Ví dụ cấu hình:

~~~yaml
extensions:
  jaeger_query:
    base_path: /jaeger
    http:
      endpoint: 0.0.0.0:16686
~~~

Giá trị **base_path** phải bắt đầu bằng dấu gạch chéo, không chứa **..** hoặc dấu gạch chéo kép. Dấu gạch chéo ở cuối được loại bỏ. Từ Jaeger v2.18.0, UI tự phát hiện external prefix từ URL của trình duyệt khi tải trang; query service vẫn cần base_path khớp với đường dẫn nội bộ mà proxy forward.

Khi UI mở được trang chính nhưng CSS, JavaScript hoặc API trả 404, hãy kiểm tra quy tắc forward/strip/rewrite của proxy và base_path trước. Không đặt base_path theo URL công khai một cách máy móc nếu proxy đã loại prefix trước khi chuyển request.

## Bảo mật HTTP, gRPC và giao diện truy vấn

Query API cho phép đọc trace, span attributes, events và thông tin vận hành. Dù không ghi trace, dữ liệu đọc được vẫn có thể chứa thông tin nhạy cảm của ứng dụng. Query endpoint không nên được mở công khai nếu chưa có chính sách kiểm soát truy cập.

Một số nguyên tắc:

- Trong môi trường local, chỉ publish HTTP port trên loopback của host nếu người dùng chỉ cần truy cập từ máy đó. Trong container, endpoint có thể cần bind **0.0.0.0** bên trong container, nhưng host port mapping có thể giới hạn vào **127.0.0.1**.
- Trong môi trường dùng chung, đặt TLS và authentication ở query server hoặc reverse proxy được quản lý; giới hạn truy cập trực tiếp đến listener.
- HTTP và gRPC cần được bảo vệ riêng. Reverse proxy HTTP không tự bảo vệ gRPC port.
- Nếu cấu hình TLS trực tiếp trong Jaeger, dùng chứng thư và private key từ secret store; không đưa khóa riêng vào file cấu hình hoặc source control.
- Kiểm tra firewall, Kubernetes NetworkPolicy, Ingress và Service để chỉ các client cần thiết mới truy cập được cổng query.
- Hạn chế quyền đọc trace vì span có thể chứa URL, thông tin người dùng, lỗi nội bộ hoặc metadata nghiệp vụ.

Jaeger hỗ trợ cấu hình TLS và authentication cho cả HTTP và gRPC query server. Có thể dùng server authenticator của Collector và tham chiếu authenticator đó trong từng listener; authenticator phải được khai báo trong **service.extensions**. Basic authentication cần đi cùng TLS để bảo vệ thông tin đăng nhập trên đường truyền. Nếu dùng reverse proxy, hãy chặn đường truy cập trực tiếp đến Jaeger để client không bỏ qua lớp xác thực ở proxy.

## Kiểm tra query extension sau khi khởi chạy

Sau khi cấu hình và chạy Jaeger, hãy kiểm tra từng lớp theo thứ tự:

1. Xem log khởi động để xác nhận **jaeger_storage** và **jaeger_query** được khởi tạo, backend trace được mở và HTTP/gRPC listener không bị lỗi bind.
2. Mở **http://localhost:16686/**; xác nhận Jaeger UI trả trang và static assets tải thành công.
3. Gửi một trace thử qua OTLP receiver trên cổng 4317 hoặc 4318; chờ exporter ghi vào backend.
4. Tìm trace trong UI bằng service và khoảng thời gian phù hợp.
5. Gọi HTTP API v3 theo trace ID để xác nhận query HTTP trả dữ liệu.
6. Kiểm tra gRPC listener bằng grpcurl hoặc client Protobuf nếu ứng dụng có nhu cầu dùng QueryService.
7. Nếu chạy sau proxy, kiểm tra cả URL công khai, base_path nội bộ và các route API dưới prefix.

Một số lỗi và hướng xử lý:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| UI không mở được | HTTP endpoint bind sai, port chưa publish hoặc firewall chặn | Kiểm tra endpoint, container port mapping, Service và network policy. |
| Trang UI mở nhưng không có trace | Query storage tham chiếu sai backend hoặc collector ghi sang storage khác | Đối chiếu tên backend trong jaeger_storage và jaeger_query.storage.traces. |
| UI trả 404 cho assets hoặc API sau proxy | base_path không khớp đường dẫn proxy forward | Kiểm tra proxy strip/rewrite và prefix nội bộ mà Jaeger nhận. |
| HTTP API truy cập được nhưng gRPC lỗi | gRPC listener chưa bật, sai port, TLS/auth không khớp hoặc network bị chặn | Kiểm tra grpc.endpoint, chứng thư, auth và kết nối TCP. |
| Query trả lỗi storage | Backend không sẵn sàng, sai thông tin kết nối hoặc query và collector dùng cấu hình khác nhau | Đọc log extension/storage và xác minh backend thực tế. |
| Tab Monitor không có dữ liệu | Chưa cấu hình metrics backend, chưa có RED metrics hoặc UI menu chưa bật | Kiểm tra metric_backends, storage.metrics, nguồn metric và monitor.menuEnabled. |
| Jaeger không khởi động sau khi thêm UI config | File JSON sai cú pháp, sai đường dẫn hoặc file JS thiếu UIConfig() | Kiểm tra mount, quyền đọc và định dạng file. |

## Lựa chọn cấu hình theo môi trường

| Môi trường | HTTP/gRPC endpoint | UI và bảo mật |
| --- | --- | --- |
| Máy local | HTTP 127.0.0.1:16686; gRPC 127.0.0.1:16685 nếu không cần client ngoài máy | UI tại root, memory storage có thể dùng cho thử nghiệm. |
| Container local | Bind 0.0.0.0 trong container; publish host port vào loopback nếu chỉ dùng local | UI tại root; giới hạn port mapping trên host. |
| Kubernetes nội bộ | Bind vào interface Pod, expose qua Service ClusterIP | Ingress nội bộ hoặc proxy có xác thực; dùng TLS và NetworkPolicy. |
| Môi trường dùng chung | Listener chỉ mở trong mạng tin cậy hoặc qua proxy | Bật authentication/TLS, giới hạn quyền đọc trace và giám sát access log. |

Không cần mở cả HTTP và gRPC cho mọi hệ thống. Nếu chỉ sử dụng Jaeger UI, HTTP query listener là bắt buộc; chỉ mở gRPC khi có client hoặc công cụ cần QueryService. Nếu dùng cả hai, hãy ghi rõ endpoint trong cấu hình client và chính sách bảo mật cho từng giao thức.

## Tài liệu tham khảo

- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2 – Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
