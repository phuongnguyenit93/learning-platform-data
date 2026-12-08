# Địa chỉ lắng nghe, endpoint và phạm vi truy cập mạng

## Mục tiêu

Jaeger v2 nhận trace qua OpenTelemetry Protocol (OTLP), lưu dữ liệu bằng storage backend và cung cấp khả năng truy vấn qua Jaeger Query/UI. Để các thành phần kết nối được với nhau, cần cấu hình đúng địa chỉ lắng nghe, endpoint phía client và phạm vi mạng được phép truy cập.

Ba khái niệm thường bị nhầm lẫn là:

- **Listen address:** địa chỉ và cổng mà tiến trình Jaeger mở để chấp nhận kết nối.
- **Client endpoint:** địa chỉ mà ứng dụng hoặc OpenTelemetry Collector dùng để gửi trace tới Jaeger.
- **Network exposure:** cách container port, Kubernetes Service, ingress, firewall và NetworkPolicy cho phép hoặc giới hạn kết nối tới listener.

Một receiver có thể mở đúng cổng nhưng ứng dụng vẫn không gửi được dữ liệu nếu client dùng sai hostname hoặc protocol. Ngược lại, port mapping có thể tồn tại nhưng tiến trình chỉ bind vào loopback bên trong container nên không nhận được kết nối từ bên ngoài container. Bài này hướng dẫn phân biệt các lớp đó, cấu hình endpoint OTLP và Query, rồi kiểm tra phạm vi truy cập từ máy cá nhân tới Kubernetes.

Sau khi hoàn thành, bạn có thể:

- Xác định các cổng ghi trace và đọc trace thường dùng của Jaeger v2.
- Cấu hình OTLP gRPC/HTTP listener bằng YAML.
- Phân biệt địa chỉ receiver với endpoint exporter của OpenTelemetry SDK.
- Chọn địa chỉ bind và port publishing phù hợp khi chạy container.
- Thiết kế Service, ingress và NetworkPolicy cho Jaeger trên Kubernetes.
- Chẩn đoán lỗi bind address, DNS, protocol, port mapping và truy cập Query API.

## Các lớp địa chỉ trong một kết nối

Một kết nối từ ứng dụng tới Jaeger cần đi qua nhiều lớp. Ví dụ ứng dụng chạy trên máy host gửi OTLP/HTTP tới container Jaeger:

```mermaid
flowchart LR
    A[Ứng dụng trên host] -->|http://localhost:4318| B[Host port 4318]
    B -->|Docker port mapping| C[Container port 4318]
    C --> D[OTLP HTTP listener 0.0.0.0:4318]
    D --> E[Jaeger traces pipeline]
```

Địa chỉ `localhost:4318` ở phía ứng dụng là địa chỉ host. `0.0.0.0:4318` trong cấu hình Jaeger là địa chỉ bind phía server, nghĩa là listener nhận kết nối trên các interface IPv4 của network namespace. Docker port mapping chuyển lưu lượng từ host port tới container port. Ba giá trị này phục vụ ba vai trò khác nhau và không thể thay thế cho nhau.

| Thuật ngữ | Ví dụ | Nơi cấu hình | Ý nghĩa |
|---|---|---|---|
| Listen address | `0.0.0.0:4318` | Jaeger receiver YAML | Interface và port mà server mở |
| SDK endpoint | `http://localhost:4318` | OpenTelemetry SDK hoặc environment variable | Đích mà ứng dụng gửi dữ liệu tới |
| Container port | `4318` | Container image hoặc cấu hình triển khai | Port của tiến trình bên trong container |
| Published host port | `127.0.0.1:4318:4318` | Docker `-p` | Chuyển kết nối từ host loopback tới container |
| Kubernetes Service port | `4318` | Service manifest | Cổng ổn định trong cluster để client kết nối |

Hãy kiểm tra từng lớp theo đường đi của packet. Không thấy listener trong container là lỗi bind hoặc cấu hình Jaeger. Listener có nhưng host không kết nối được thì kiểm tra port publishing và firewall. Host kết nối được nhưng ứng dụng trong container không kết nối được thì kiểm tra DNS và network của container; trong trường hợp này `localhost` có thể đang trỏ về sai container.

## Các cổng Jaeger v2 thường dùng

Jaeger hỗ trợ các API ghi trace và đọc trace. Các cổng mặc định dưới đây có thể được thay đổi bằng cấu hình.

| Port | Protocol | Mục đích | Endpoint phổ biến |
|---:|---|---|---|
| `4317` | gRPC | Nhận OTLP traces | OTLP `ExportTraceServiceRequest` |
| `4318` | HTTP | Nhận OTLP traces | `POST /v1/traces` |
| `16685` | gRPC | Query API | Jaeger Query gRPC service |
| `16686` | HTTP | Jaeger UI và Query HTTP API | UI tại `/`, API tại các path được hỗ trợ |
| `8888` | HTTP | Metrics của tiến trình/component | `/metrics` |
| `13133` | HTTP | Health check nếu bật extension tương ứng | `/status` |

Trong môi trường mới, ưu tiên OTLP `4317` hoặc `4318` cho ứng dụng gửi trace. Các cổng cũ như Jaeger Thrift UDP hoặc API tương thích có thể tồn tại tùy cấu hình, nhưng không nên chọn làm giao thức mặc định cho instrumentation mới. Jaeger chỉ lưu trace; không gửi metrics hoặc logs qua OTLP tới Jaeger với kỳ vọng chúng được lưu như trace.

Query HTTP `16686` thường phục vụ cả UI và API. Query gRPC `16685` phục vụ client tương thích. Cổng metrics và health check là endpoint vận hành; chỉ cho phép hệ thống giám sát hoặc probe cần thiết truy cập. Không công khai toàn bộ cổng của tiến trình chỉ vì chúng đang lắng nghe.

## Cấu hình listen address trong Jaeger v2

Jaeger v2 dùng YAML theo định dạng OpenTelemetry Collector để cấu hình receiver, processor, exporter và extension. Cấu hình được nạp bằng file, ví dụ:

```bash
jaeger --config config.yaml
```

Ví dụ dưới đây minh họa phần OTLP receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

`endpoint` ở đây là địa chỉ server bind. `0.0.0.0` cho phép nhận kết nối qua các interface IPv4 của môi trường chạy Jaeger. Nếu chỉ dùng `127.0.0.1` hoặc `localhost`, listener chỉ nhận kết nối loopback trong network namespace đó. Khi Jaeger chạy trong container hoặc pod và cần nhận lưu lượng từ container/pod khác, listener thường phải bind vào interface có thể truy cập từ network bên ngoài, thường là `0.0.0.0`.

Bind `0.0.0.0` không tự động làm dịch vụ có thể truy cập từ Internet. Khả năng truy cập còn phụ thuộc port publishing, Service type, ingress, route, firewall và NetworkPolicy. Đây là lý do có thể bind rộng trong container nhưng vẫn giới hạn host port ở loopback hoặc chỉ tạo Kubernetes ClusterIP Service.

### Dùng biến môi trường trong YAML

Jaeger v2 không đọc các biến môi trường cấu hình theo cách Jaeger v1 từng làm. Thay vào đó, YAML hỗ trợ nội suy biến môi trường. Ví dụ đặt hostname mặc định là `localhost`, nhưng cho phép đổi thành `0.0.0.0` khi chạy container:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

Khi chạy trên máy host, có thể giữ mặc định `localhost`. Khi chạy trong container cần nhận kết nối từ network bên ngoài, đặt biến `JAEGER_LISTEN_HOST=0.0.0.0`. Biến môi trường chỉ thay thế giá trị trong YAML; nó không thay thế file cấu hình của Jaeger v2.

Có thể ghi đè một số giá trị cấu hình bằng `--set`, hữu ích khi dùng cấu hình all-in-one tích hợp sẵn:

```bash
jaeger \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Nếu sử dụng file cấu hình riêng, nên lưu listen address cùng các component khác trong file để có thể review, version control và triển khai lặp lại. Kiểm tra cấu hình mẫu của đúng phiên bản Jaeger đang chạy vì tên component và trường cấu hình có thể thay đổi theo bản phát hành.

## Listen address của Jaeger Query

Query extension mở HTTP và gRPC server để phục vụ UI và API. Ví dụ phần cấu hình:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686
```

Trong ví dụ, `storage.traces` tham chiếu backend trace đã khai báo trong `jaeger_storage`. Hai trường `endpoint` xác định địa chỉ bind của Query API. Extension cũng phải được bật trong `service.extensions` cùng với storage extension và các extension cần thiết khác.

Đối với môi trường phát triển cục bộ, có thể bind Query vào `127.0.0.1` để chỉ cho phép client trên cùng host truy cập trực tiếp. Khi Query chạy trong container hoặc pod và cần nhận kết nối qua network, bind vào interface phù hợp rồi giới hạn phạm vi truy cập ở lớp Docker/Kubernetes hoặc reverse proxy.

Query HTTP cung cấp UI và API đọc trace. Người có quyền truy cập Query có thể đọc metadata, attributes, events và thông tin vận hành trong trace. Vì vậy, coi cổng `16686` là dữ liệu nội bộ nhạy cảm. Query gRPC `16685` cũng là đường đọc dữ liệu và cần được bảo vệ tương đương nếu mở cho client ngoài tiến trình.

## Phân biệt endpoint của server và endpoint của SDK

Listen address của receiver nằm trong cấu hình Jaeger. SDK endpoint nằm ở ứng dụng. Hai giá trị phải trỏ tới cùng một đường mạng, nhưng thường khác hostname vì client và server có thể ở các network namespace khác nhau.

Ví dụ, ứng dụng chạy trực tiếp trên máy host gửi OTLP/HTTP tới cổng đã publish:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Với endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, exporter OTLP/HTTP thêm đường dẫn signal `/v1/traces` khi gửi trace. Nếu cấu hình endpoint riêng cho traces, cần dùng đúng định dạng endpoint của SDK và có thể phải chỉ rõ path `/v1/traces`. Với OTLP/gRPC, dùng endpoint gRPC ở cổng `4317` và protocol tương ứng của SDK.

Nếu ứng dụng cũng chạy trong Docker Compose cùng network với Jaeger, endpoint thường dùng DNS service name:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Trong Kubernetes, ứng dụng thường gửi tới DNS của Service, ví dụ `http://jaeger-collector.telemetry.svc.cluster.local:4318` nếu Service và namespace được đặt tên như vậy. Đây là ví dụ hostname; hãy thay bằng tên Service thực tế của cluster. Không dùng `localhost` từ ứng dụng ở pod khác để trỏ tới Jaeger vì `localhost` sẽ chỉ pod ứng dụng.

| Vị trí ứng dụng | Endpoint ví dụ | Vì sao |
|---|---|---|
| Chạy trực tiếp trên host | `http://localhost:4318` | Host port được publish về loopback |
| Container cùng network với Jaeger | `http://jaeger:4318` | DNS service/container name trong network đó |
| Pod khác trong Kubernetes | `http://jaeger-collector.telemetry.svc.cluster.local:4318` | DNS Service nội bộ của cluster |
| Máy ở mạng khác | Endpoint DNS/IP được expose có kiểm soát | Cần route, firewall, TLS và xác thực phù hợp |

Một exporter có thể kết nối được tới host và port nhưng vẫn gửi sai protocol. Ví dụ, HTTP/protobuf không thể gửi tới cổng gRPC và ngược lại. Khi cấu hình SDK, kiểm tra đồng thời endpoint, protocol, TLS mode và path của HTTP exporter.

## Docker: bind trong container và publish ra host

Khi chạy Jaeger trong container, cần hai cấu hình riêng:

1. Listener trong container bind vào interface mà kết nối từ ngoài container có thể tới, thường là `0.0.0.0`.
2. Docker publish đúng container port ra host interface cần thiết.

Ví dụ chạy all-in-one Jaeger v2 với host port chỉ mở trên loopback:

```bash
docker run --rm --name jaeger \
  -p 127.0.0.1:16686:16686 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Ở đây Jaeger nhận OTLP trên interface container, còn Docker chỉ publish các port ra `127.0.0.1` của host. Người dùng trên máy đó có thể truy cập `http://localhost:16686`, và ứng dụng host có thể gửi tới `localhost:4317` hoặc `localhost:4318`. Máy khác trong LAN không thể kết nối các host port loopback này.

Nếu bỏ địa chỉ host `127.0.0.1` trong port mapping, Docker có thể publish trên nhiều interface của host tùy cấu hình daemon và hệ điều hành. Chỉ làm vậy khi thật sự cần truy cập từ máy khác và đã có firewall, TLS, xác thực cùng giới hạn mạng phù hợp. Không publish cổng metrics hoặc management chỉ để tiện kiểm tra.

Trong Docker Compose, khai báo tương đương có thể dùng dạng:

```yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command:
      - "--set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317"
      - "--set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318"
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

Đây là phần minh họa cho service Jaeger; nếu ghép với ứng dụng trong cùng Compose project, ứng dụng có thể gửi tới `http://jaeger:4318` qua network nội bộ mà không cần publish OTLP ra host. Có thể bỏ port mapping OTLP nếu chỉ các container trong cùng network gửi dữ liệu.

### Lỗi thường gặp với Docker

- **Listener bind `localhost` trong container:** port đã publish nhưng kết nối từ container khác hoặc host không tới được. Đổi bind address sang `0.0.0.0`.
- **Ứng dụng trong container dùng `localhost:4318`:** ứng dụng gọi chính container của nó. Dùng DNS service name của Jaeger.
- **Publish nhầm port:** host port có thể khác container port; đối chiếu cả hai phía trong `-p host:container`.
- **Port host bị chiếm:** Docker không thể bind port đã được tiến trình khác sử dụng. Chọn host port khác và cập nhật SDK endpoint.
- **Firewall chặn kết nối:** listener và port mapping có thể đúng nhưng packet không tới được container. Kiểm tra firewall trên host và chính sách mạng.

## Kubernetes: Service và phạm vi truy cập

Trong Kubernetes, Jaeger thường chạy trong namespace telemetry. Ứng dụng trong cluster gửi trace tới một Service ổn định; Service chuyển kết nối tới pod Jaeger phù hợp. Một kiến trúc phổ biến là dùng ClusterIP cho OTLP ingest và Query API nội bộ, sau đó chỉ mở UI qua ingress hoặc gateway đã có xác thực.

```mermaid
flowchart TB
    subgraph Cluster[Kubernetes cluster]
      A[Application pods] -->|OTLP :4317 hoặc :4318| S[ClusterIP Service]
      S --> J[Jaeger collector pods]
      J --> ST[(Trace storage)]
      Q[Jaeger query pods] --> ST
      I[Internal ingress / gateway] --> Q
    end
    U[Người vận hành được cấp quyền] --> I
```

Một Service OTLP có thể khai báo port gRPC và HTTP:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: telemetry
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
```

Selector và label trong ví dụ phải khớp với pod thực tế. `targetPort` phải khớp với listen port trong cấu hình Jaeger. `containerPort` trong Pod spec chủ yếu mô tả cổng container; tự khai báo nó không tạo Service và cũng không mở firewall. Service `ClusterIP` cung cấp địa chỉ nội bộ ổn định, không tự expose endpoint ra Internet.

Ứng dụng có thể dùng DNS Service theo dạng:

```text
jaeger-collector.telemetry.svc.cluster.local:4317
jaeger-collector.telemetry.svc.cluster.local:4318
```

Đối với UI, tạo Service riêng hoặc port trong Service query tương ứng với kiến trúc collector/query đã chọn. Dùng Ingress hoặc gateway nội bộ để cung cấp HTTPS và xác thực cho người vận hành. Tránh đặt OTLP receiver và Query UI chung một public LoadBalancer nếu không có yêu cầu rõ ràng và chính sách bảo vệ tương ứng.

### NetworkPolicy và phân vùng truy cập

NetworkPolicy giúp giới hạn pod nào được kết nối tới Jaeger. Một thiết kế tham khảo:

- Cho phép application namespaces gửi TCP tới cổng OTLP của Jaeger.
- Cho phép ingress controller hoặc nhóm vận hành được cấp quyền truy cập Query HTTP.
- Cho phép client được chỉ định truy cập Query gRPC nếu có nhu cầu.
- Giới hạn metrics và health endpoints cho Prometheus hoặc probe cần thiết.
- Giới hạn kết nối từ Jaeger tới storage backend theo đúng port và namespace.

NetworkPolicy chỉ có hiệu lực nếu CNI của cluster hỗ trợ thực thi chính sách. Cần kiểm tra cả ingress và egress rules, label selector, namespace selector và policy mặc định. Một rule allow egress từ ứng dụng tới Jaeger không tự động cho phép chiều phản hồi nếu CNI hoặc chính sách được cấu hình sai.

### Khi nào dùng NodePort hoặc LoadBalancer?

Chỉ dùng NodePort hoặc LoadBalancer khi client bên ngoài cluster cần gửi OTLP hoặc người vận hành cần truy cập dịch vụ từ mạng ngoài. Khi đó, xác định chính xác nguồn mạng được phép, kết thúc TLS tại Jaeger hoặc gateway, yêu cầu xác thực khi phù hợp và giới hạn các cổng được mở. Đối với môi trường production, Query UI chứa dữ liệu truy vết có thể nhạy cảm; không công khai Query HTTP hoặc gRPC nếu chưa có kiểm soát truy cập.

## TLS, xác thực và bảo vệ endpoint

Listen address quyết định interface nhận kết nối; TLS và xác thực quyết định cách bảo vệ kết nối và nhận diện client. Hai lớp này bổ sung cho nhau.

Jaeger hỗ trợ bảo vệ kết nối SDK tới collector qua OTLP gRPC hoặc HTTP bằng TLS, bao gồm mTLS khi cần xác thực chứng thư client. Các kết nối client tới Query HTTP/gRPC cũng có thể dùng TLS và mTLS. Có thể dùng reverse proxy hoặc gateway để kết thúc TLS và áp dụng xác thực, nhưng phải chặn đường truy cập trực tiếp tới listener nếu muốn bảo đảm client không bỏ qua proxy.

Một số nguyên tắc triển khai:

- Chỉ bind ra interface cần thiết. Dùng loopback cho dịch vụ chỉ phục vụ cùng host; dùng interface pod/container khi cần nhận lưu lượng nội bộ.
- Dùng TLS cho lưu lượng qua mạng không tin cậy; cân nhắc mTLS cho service-to-service cần xác thực hai chiều.
- Bảo vệ Query UI và API bằng xác thực, phân quyền hoặc reverse proxy có kiểm soát.
- Hạn chế Query gRPC cùng mức độ như Query HTTP vì cả hai đều đọc được trace.
- Không công khai metrics, health check, expvar hoặc cổng quản trị nếu không cần.
- Dùng NetworkPolicy và firewall để giới hạn nguồn kết nối; không xem việc bind `0.0.0.0` là biện pháp kiểm soát truy cập.

Query HTTP mặc định có thể lắng nghe trên tất cả interface và không bật TLS hoặc authenticator nếu không cấu hình thêm. Vì vậy, nếu dùng ingress công khai, phải bật xác thực/TLS ở Jaeger hoặc proxy và chặn đường truy cập trực tiếp vào pod/service. Đặc biệt, Query gRPC không được bảo vệ chỉ nhờ cấu hình HTTP reverse proxy; cần bind vào mạng riêng hoặc cấu hình TLS/xác thực riêng cho gRPC.

## Kiểm tra kết nối theo từng lớp

Khi ứng dụng không gửi được trace, kiểm tra theo thứ tự từ cấu hình server tới client:

1. **Cấu hình Jaeger:** xác nhận receiver được khai báo, pipeline traces sử dụng receiver đó và listen endpoint đúng.
2. **Bind address:** trong container/pod, xác nhận listener bind vào interface nhận được lưu lượng từ bên ngoài network namespace.
3. **Port mapping hoặc Service:** đối chiếu host port, container port, Service port và targetPort.
4. **DNS và route:** xác nhận client phân giải đúng hostname và có route tới địa chỉ đích.
5. **Firewall và NetworkPolicy:** xác nhận nguồn client được phép truy cập port đích.
6. **Protocol và path:** phân biệt OTLP gRPC với OTLP HTTP; với HTTP, kiểm tra path `/v1/traces` và content type phù hợp.
7. **TLS và xác thực:** kiểm tra CA trust, hostname trong certificate, client certificate, token hoặc proxy authentication.
8. **Ứng dụng:** kiểm tra SDK exporter, batch queue, retry, timeout và log export error.
9. **Jaeger:** kiểm tra log receiver, metric số span nhận, processors và exporter để xác định dữ liệu có đi tiếp trong pipeline không.

Các lệnh kiểm tra cơ bản từ máy host:

```bash
# Kiểm tra HTTP listener có phản hồi hay không (UI/query)
curl -I http://127.0.0.1:16686/

# Kiểm tra TCP port có thể kết nối
nc -vz 127.0.0.1 4317
nc -vz 127.0.0.1 4318
```

`curl -I` kiểm tra HTTP listener của Query; nó không chứng minh OTLP export đã thành công. `nc -vz` chỉ kiểm tra bắt tay TCP, không xác nhận payload OTLP hợp lệ. Để kiểm tra end-to-end, gửi một trace thử từ SDK hoặc OTLP client rồi tìm trace trong Jaeger UI.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Connection refused | Không có listener trên địa chỉ/port đích hoặc port mapping sai | Kiểm tra listen address, tiến trình, container port và host port |
| Timeout | Route, firewall, NetworkPolicy hoặc endpoint không phản hồi | Kiểm tra DNS, route, policy và log phía server |
| HTTP 404 | Sai path hoặc gửi nhầm tới Query/UI thay vì OTLP receiver | Kiểm tra `/v1/traces` và cổng 4318 |
| Protocol error | Gửi HTTP tới gRPC port hoặc ngược lại | Đối chiếu SDK protocol với receiver port |
| TLS handshake failure | CA, hostname, certificate hoặc TLS mode không khớp | Kiểm tra chứng thư server/client và cấu hình TLS hai phía |
| TCP kết nối được nhưng không có trace | Payload, sampling, exporter hoặc pipeline có vấn đề | Kiểm tra SDK exporter, receiver metrics, processors và storage exporter |
| Truy cập UI từ ngoài mạng bị từ chối | Query chỉ bind loopback hoặc ingress/Service chưa định tuyến | Kiểm tra bind address, Service selector, ingress và policy |

## Bài thực hành: ba vị trí client khác nhau

### Tình huống A — Ứng dụng chạy trên host

1. Chạy Jaeger v2 trong container và bind OTLP receiver vào `0.0.0.0` trong container.
2. Publish OTLP và Query UI chỉ trên `127.0.0.1` của host.
3. Cấu hình ứng dụng host gửi OTLP tới `http://localhost:4318` với protocol HTTP/protobuf.
4. Gửi một request và tìm trace trong `http://localhost:16686`.
5. Xác nhận máy khác trong LAN không truy cập được host port đã bind loopback.

### Tình huống B — Ứng dụng chạy trong Docker Compose

1. Đặt ứng dụng và Jaeger trong cùng một Compose network.
2. Giữ receiver bind vào `0.0.0.0:4318` trong container Jaeger.
3. Cấu hình SDK của ứng dụng dùng `http://jaeger:4318`.
4. Bỏ port publishing `4318` nếu không có client trên host cần gửi OTLP.
5. Gửi request và xác nhận trace xuất hiện trong Jaeger UI.

### Tình huống C — Ứng dụng chạy trong Kubernetes

1. Deploy Jaeger với receiver bind vào interface pod.
2. Tạo ClusterIP Service cho OTLP receiver và kiểm tra selector/targetPort.
3. Cấu hình SDK dùng DNS đầy đủ của Service.
4. Áp dụng NetworkPolicy chỉ cho phép namespace ứng dụng gửi OTLP.
5. Truy cập Query UI qua ingress nội bộ có TLS và xác thực.
6. Xác nhận pod không được phép truy cập không thể kết nối tới các cổng đã giới hạn.

Sau mỗi tình huống, lưu lại listen address, client endpoint, port mapping hoặc Service, protocol và kết quả kiểm tra. Bạn sẽ có thể chỉ ra chính xác lớp nào quyết định phạm vi truy cập.

## Checklist trước khi triển khai

- [ ] OTLP receiver được khai báo cho protocol ứng dụng sử dụng.
- [ ] Listen address phù hợp với network namespace của Jaeger.
- [ ] SDK endpoint dùng hostname có thể phân giải từ vị trí chạy ứng dụng.
- [ ] SDK protocol khớp với receiver port; HTTP path đúng `/v1/traces`.
- [ ] Docker port mapping hoặc Kubernetes Service chuyển tới đúng container/pod port.
- [ ] Chỉ publish hoặc expose những port thực sự cần thiết.
- [ ] Query HTTP và gRPC được bảo vệ bằng mạng riêng, TLS và xác thực phù hợp.
- [ ] Metrics, health và management endpoints chỉ mở cho hệ thống cần truy cập.
- [ ] Firewall và NetworkPolicy cho phép đúng nguồn, đích và protocol.
- [ ] Đã gửi trace kiểm thử end-to-end và xác nhận có thể tìm thấy trong Jaeger.

## Nguyên tắc ghi nhớ

Listen address cho biết Jaeger mở cổng ở đâu; SDK endpoint cho biết ứng dụng gửi tới đâu; Docker/Kubernetes/network policy quyết định ai có thể tới được listener. Cấu hình đúng phải khớp cả ba lớp cùng với protocol và TLS. Với container/pod, listener thường cần bind vào `0.0.0.0`, còn phạm vi truy cập nên được giới hạn bằng port publishing, Service nội bộ, ingress, firewall và NetworkPolicy. Query UI/API phải được bảo vệ vì chúng cho phép đọc dữ liệu truy vết.

## Tài liệu tham khảo

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML config, biến môi trường được nội suy và `--set` override.
- [Jaeger v2 APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/) — cổng OTLP ghi trace, Query HTTP/gRPC và định dạng endpoint.
- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — chạy Jaeger binary/container và các cổng vận hành.
- [Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS, mTLS, xác thực và bảo vệ Query API.
- [Jaeger Troubleshooting](https://www.jaegertracing.io/docs/2.23/operations/troubleshooting/) — lỗi network namespace, bind address và port publishing.
