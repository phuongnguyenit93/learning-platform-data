# Cổng, DNS, proxy và mạng container

OTLP exporter chỉ gửi được telemetry khi ứng dụng phân giải đúng tên máy, kết nối được đến đúng cổng và dùng giao thức khớp với receiver của OpenTelemetry Collector. Trong môi trường container, lỗi thường đến từ việc dùng `localhost` sai ngữ cảnh, nhầm cổng host với cổng container, Collector chỉ bind trên loopback, DNS service không cùng network hoặc proxy chặn gRPC/HTTP2.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thường gửi traces, metrics và logs qua OTLP đến Collector. Bài này hướng dẫn kiểm tra hai giao thức OTLP, địa chỉ bind/listen, DNS và port mapping trong Docker/Kubernetes, proxy và `NO_PROXY`, TLS, firewall/network policy cùng quy trình tìm lỗi theo từng lớp mạng.

## 1. Hai cổng OTLP phổ biến

OTLP hỗ trợ truyền dữ liệu qua gRPC hoặc HTTP với protobuf. Cấu hình mặc định phổ biến của Collector là:

| Giao thức | Cổng mặc định | Endpoint ví dụ | Đặc điểm |
|---|---:|---|---|
| OTLP/gRPC | `4317` | `http://otel-collector:4317` | Dùng gRPC trên HTTP/2 |
| OTLP/HTTP protobuf | `4318` | `http://otel-collector:4318` | Gửi HTTP POST với protobuf payload |

Exporter và receiver phải thống nhất giao thức. Ví dụ, exporter cấu hình `grpc` không thể gửi đến một listener chỉ bật OTLP/HTTP ở cổng 4318. Tương tự, HTTP/protobuf không thể gửi đến listener gRPC ở cổng 4317.

Với OTLP/HTTP, các đường dẫn signal thường là:

- `/v1/traces`
- `/v1/metrics`
- `/v1/logs`

Nếu dùng biến `OTEL_EXPORTER_OTLP_ENDPOINT` làm endpoint gốc, exporter HTTP thường ghép đường dẫn signal tương ứng. Nếu đặt endpoint riêng cho từng signal như `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, giá trị đó là endpoint đầy đủ của signal và cần chứa đường dẫn phù hợp. Hãy kiểm tra quy tắc của exporter/version đang dùng khi cấu hình reverse proxy hoặc endpoint riêng.

Ví dụ cấu hình OTLP/gRPC:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4317
otel.exporter.otlp.protocol=grpc
```

Ví dụ cấu hình OTLP/HTTP protobuf:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
```

Với biến môi trường:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Các cổng trên dùng TCP. Nếu dùng cổng tùy chỉnh, phải cập nhật đồng thời listener của Collector, exporter endpoint, Service/port mapping, firewall và network policy.

## 2. Địa chỉ bind của Collector khác với địa chỉ exporter kết nối

Một receiver chỉ có thể nhận kết nối trên các interface mà nó bind. Nếu Collector chỉ lắng nghe trên `127.0.0.1` hoặc `localhost`, tiến trình khác trong container/network namespace thường không thể kết nối đến listener đó qua địa chỉ container hoặc Service IP.

Khi ứng dụng ở container khác cần gửi OTLP đến Collector, cấu hình receiver lắng nghe trên interface có thể nhận traffic từ network đó. Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

`0.0.0.0` là địa chỉ bind cho các IPv4 interfaces của container; nó không phải hostname để exporter kết nối. Exporter phải dùng DNS name hoặc địa chỉ có thể định tuyến đến Collector, chẳng hạn `otel-collector:4317` trong Docker Compose hoặc tên Kubernetes Service.

Không bind `0.0.0.0` một cách vô điều kiện trên host công khai. Chỉ mở receiver trên network cần thiết, giới hạn bằng firewall/network policy và bật TLS/authentication khi traffic đi qua ranh giới không tin cậy. Nếu cần IPv6, xác nhận listener, DNS và network stack hỗ trợ địa chỉ IPv6 tương ứng.

## 3. Hiểu đúng localhost trong container

`localhost` luôn trỏ đến loopback của network namespace nơi tiến trình đang chạy. Nó không tự trỏ đến máy host, container khác hoặc Kubernetes node.

| Vị trí ứng dụng | Endpoint thường dùng | Ý nghĩa |
|---|---|---|
| App và Collector cùng một process/network namespace | `http://localhost:4317` | Kết nối loopback cùng namespace |
| App và Collector là hai container cùng Docker network | `http://otel-collector:4317` | DNS service/container name trên network chung |
| App chạy trực tiếp trên host, Collector publish cổng ra host | `http://localhost:4317` | Kết nối cổng host đã được map vào container |
| App trong Docker Desktop cần gọi Collector chạy trên host | `http://host.docker.internal:4317` | Tên đặc biệt để container truy cập host trên Docker Desktop |
| App trong Kubernetes gọi Collector Service cùng namespace | `http://otel-collector:4317` | DNS Service ngắn trong namespace hiện tại |
| App trong Kubernetes gọi Service ở namespace khác | `http://otel-collector.observability.svc.cluster.local:4317` | DNS đầy đủ gồm service và namespace |

Ví dụ lỗi phổ biến: ứng dụng trong container cấu hình `localhost:4317`, trong khi Collector chạy ở container khác. Ứng dụng đang tìm listener trong chính container ứng dụng, nên kết nối thất bại dù Collector vẫn khỏe.

Trên Docker Engine chạy Linux, `host.docker.internal` có thể cần cấu hình host-gateway tùy phiên bản và môi trường. Không giả định tên này luôn có sẵn trên mọi runtime. Khi có thể, dùng service-to-service networking thay vì vòng qua host.

## 4. Docker Compose: dùng service name và container port

Các service trong cùng Docker Compose network có thể phân giải nhau bằng tên service. Ví dụ ứng dụng gửi OTLP đến `otel-collector:4317`:

```yaml
services:
  app:
    image: example/checkout-api:latest
    environment:
      OTEL_SERVICE_NAME: checkout-api
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector-contrib:latest
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol/config.yaml:ro
    ports:
      - "4317:4317"
      - "4318:4318"
```

Trong ví dụ, `otel-collector` là service name được DNS nội bộ Compose phân giải. App dùng cổng container `4317`. Phần `ports` ánh xạ cổng host sang cổng container để các tiến trình bên ngoài Docker network, chẳng hạn công cụ chạy trên host, có thể truy cập.

Nếu chỉ có các container trong cùng network giao tiếp với nhau, publish `ports` ra host thường không cần thiết. Có thể bỏ phần `ports` để giảm bề mặt truy cập; app vẫn kết nối qua `otel-collector:4317` miễn là receiver đang lắng nghe trên interface phù hợp.

`depends_on` điều khiển thứ tự khởi tạo container ở mức cơ bản, không bảo đảm Collector đã sẵn sàng nhận OTLP. Exporter cần có retry/backoff phù hợp và ứng dụng cần xử lý giai đoạn Collector khởi động chậm.

### 4.1. Phân biệt container port và host port

Giả sử cấu hình:

```yaml
ports:
  - "14317:4317"
```

Ý nghĩa là host port `14317` được chuyển tiếp đến container port `4317`.

- Container app trong cùng network gọi `otel-collector:4317`.
- Tiến trình chạy trên host gọi `localhost:14317`.
- Container app không nên gọi `otel-collector:14317` trừ khi Collector thực sự lắng nghe cổng đó bên trong container.

`EXPOSE` trong Dockerfile hoặc `expose` trong Compose chỉ mô tả/công bố cổng cho network nội bộ tùy runtime; nó không thay thế receiver listener và không tự tạo port mapping từ host. `ports` mới khai báo ánh xạ host-to-container.

### 4.2. Nhiều Docker networks

Nếu app và Collector không cùng một Docker network, tên service có thể không phân giải được hoặc route không tồn tại. Hãy gắn cả hai vào một network dùng chung, hoặc dùng một gateway có thể định tuyến giữa các network. Không dùng IP container cố định làm giải pháp lâu dài vì IP có thể đổi sau khi recreate container.

## 5. Kubernetes: dùng Service DNS thay vì Pod IP

Trong Kubernetes, ứng dụng thường gửi OTLP đến một Service ổn định. Service chọn các Collector pods bằng label selector và chuyển traffic đến `targetPort` tương ứng.

Ví dụ Service cho hai giao thức:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      protocol: TCP
      port: 4317
      targetPort: 4317
    - name: otlp-http
      protocol: TCP
      port: 4318
      targetPort: 4318
```

Ứng dụng trong namespace `commerce` có thể dùng endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Nếu app và Collector ở cùng namespace, tên ngắn `otel-collector` thường đủ. Nếu ở namespace khác, dùng `otel-collector.observability` hoặc DNS đầy đủ. Cluster domain có thể thay đổi theo cấu hình cluster; `cluster.local` là giá trị phổ biến, không phải bắt buộc ở mọi cluster.

Collector receiver bên trong Pod phải bind trên interface có thể nhận traffic từ Service, thường là `0.0.0.0:4317` và `0.0.0.0:4318`. Service port không thể khắc phục listener chỉ bind loopback trong Pod.

### 5.1. NetworkPolicy và service mesh

Ngay cả khi DNS phân giải đúng và Service tồn tại, NetworkPolicy có thể chặn kết nối. Kiểm tra:

- Egress policy của namespace/pod ứng dụng có cho phép TCP đến Collector Service không.
- Ingress policy của Collector có cho phép traffic từ namespace/pod ứng dụng không.
- Service selector có khớp labels của Collector pods không.
- `targetPort` có khớp cổng receiver thực sự lắng nghe không.
- Service mesh có sidecar, mTLS hoặc egress policy làm thay đổi đường đi không.

Khi dùng service mesh, xác nhận cổng OTLP được khai báo đúng trong mesh policy và mTLS identity được phép. Nếu mesh terminate TLS hoặc proxy gRPC, kiểm tra hỗ trợ HTTP/2 và metadata của OTLP.

### 5.2. Service load balancing và Collector gateway

Một Kubernetes Service có thể phân phối các kết nối đến nhiều Collector replicas. Với OTLP/gRPC, một channel thường duy trì kết nối lâu dài đến một backend trong thời gian channel còn hiệu lực; điều đó không có nghĩa mọi span/request đều được phân phối cân bằng chính xác giữa các Collector.

Nếu Collector thực hiện tail sampling, cần kiến trúc routing bảo đảm các spans cùng trace ID đến cùng tail-sampling instance. Load balancing thông thường theo kết nối hoặc round-robin có thể làm tách một trace qua nhiều instance. Dùng gateway/agent và load-balancing exporter hoặc cơ chế trace-aware routing phù hợp trước tầng tail sampler.

## 6. DNS và service discovery

Kết nối OTLP phụ thuộc DNS name mà exporter sử dụng. Khi tên không phân giải được, kiểm tra từ đúng môi trường chạy ứng dụng, không chỉ từ laptop hoặc host.

Các bước kiểm tra:

1. Xác nhận app và Collector có cùng network hoặc route hợp lệ.
2. Phân giải tên service từ container/pod của app.
3. Xác nhận DNS trả về địa chỉ thuộc network có thể định tuyến.
4. Kiểm tra Service/endpoint hoặc Compose service có target đang hoạt động.
5. Kiểm tra địa chỉ IP có thay đổi sau khi recreate pod/container hay không.

Ví dụ lệnh trong Linux container:

```bash
getent hosts otel-collector
nslookup otel-collector
```

Không phải image nào cũng có `getent` hoặc `nslookup`; có thể dùng công cụ debug container/pod riêng trong cùng network. Nếu DNS phân giải được nhưng TCP vẫn thất bại, tiếp tục kiểm tra listener, port mapping và policy.

Tránh hard-code Pod IP hoặc container IP vào `OTEL_EXPORTER_OTLP_ENDPOINT`. Dùng service discovery/DNS để endpoint ổn định qua quá trình scale và restart.

## 7. Proxy và biến NO_PROXY

Ứng dụng chạy trong mạng doanh nghiệp có thể phải đi qua HTTP proxy để truy cập endpoint bên ngoài. Proxy có thể ảnh hưởng kết nối OTLP, nhưng cách exporter sử dụng proxy phụ thuộc protocol, HTTP client và phiên bản SDK/agent.

Các biến môi trường thường gặp:

```bash
HTTP_PROXY=http://proxy.example.net:8080
HTTPS_PROXY=http://proxy.example.net:8080
NO_PROXY=localhost,127.0.0.1,otel-collector,.svc,.cluster.local
```

`NO_PROXY` chỉ là danh sách host/domain cần bỏ qua proxy. Cú pháp hỗ trợ wildcard, domain suffix và port có thể khác nhau giữa HTTP clients/runtime; xác nhận hành vi của Java agent/exporter và proxy library đang dùng. Nếu Collector nằm trong network nội bộ, thường cần loại endpoint nội bộ khỏi proxy để kết nối trực tiếp.

Ví dụ, nếu app gửi đến `otel-collector.observability.svc.cluster.local`, nhưng host đó không nằm trong `NO_PROXY`, client có thể gửi request đến proxy. Proxy không phân giải được DNS nội bộ hoặc không cho phép route đến Service, dẫn đến lỗi dù DNS trong cluster hoạt động.

### 7.1. gRPC qua proxy

OTLP/gRPC dùng HTTP/2. Proxy trung gian phải hỗ trợ cách chuyển tiếp gRPC/HTTP2 mà exporter sử dụng, thường cần CONNECT tunnel hoặc hỗ trợ HTTP/2 end-to-end. Một proxy chỉ xử lý HTTP/1.1 thông thường có thể làm gRPC handshake thất bại hoặc chuyển thành lỗi protocol.

Nếu proxy không hỗ trợ gRPC phù hợp, cân nhắc OTLP/HTTP protobuf qua cổng 4318 nếu chính sách và exporter hỗ trợ. Không tự đổi protocol ở exporter mà quên bật OTLP/HTTP receiver trên Collector.

### 7.2. Proxy và TLS interception

Một số proxy doanh nghiệp giải mã và mã hóa lại TLS. Khi đó JVM cần tin cậy CA của proxy nếu kết nối đi qua nó. Nếu dùng mTLS, proxy interception có thể làm thay đổi hoặc chấm dứt client certificate authentication. Phải xác nhận chính sách bảo mật và thiết kế TLS trước khi đưa OTLP qua proxy.

Không khắc phục lỗi chứng thư bằng cách tắt xác minh TLS trong production. Cài CA đúng, kiểm tra hostname/SAN và cấu hình client certificate nếu Collector yêu cầu mTLS.

## 8. TLS, hostname và cổng kết nối

Khi dùng TLS, hostname trong endpoint cần khớp với chứng thư server theo quy tắc xác minh hostname. Ví dụ, chứng thư của Collector được cấp cho `otel-collector.observability.svc` thì dùng DNS name đó trong endpoint; kết nối bằng IP có thể thất bại kiểm tra SAN nếu IP không có trong chứng thư.

Kiểm tra các điểm sau:

- Exporter dùng `https` hoặc secure gRPC channel khi receiver yêu cầu TLS.
- JVM truststore chứa CA cần thiết.
- Hostname endpoint khớp DNS SAN của chứng thư.
- Nếu mTLS, client certificate/key và trust chain được cấu hình đúng.
- Proxy/service mesh không làm thay đổi TLS theo cách không tương thích.
- Port là cổng TLS receiver thực sự lắng nghe, không phải cổng plaintext.

Ví dụ OTLP/HTTP với endpoint TLS:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Với OTLP/gRPC, endpoint có scheme và secure channel behavior phụ thuộc exporter/SDK. Đọc tài liệu của Java exporter version đang dùng để cấu hình TLS, CA và client credentials; không suy luận chỉ từ việc URL bắt đầu bằng `https` trong mọi API.

## 9. Firewall, routing và port mapping

Kết nối OTLP thông thường là TCP từ ứng dụng đến Collector. Cần kiểm tra cả chiều đi và đường phản hồi của kết nối:

| Điểm kiểm tra | Câu hỏi |
|---|---|
| Ứng dụng | Có thể mở kết nối TCP outbound đến Collector host:port không? |
| Container network | Hai container có cùng network hoặc route hợp lệ không? |
| Collector | Receiver có bind đúng interface và cổng không? |
| Docker/Kubernetes | Port mapping hoặc Service targetPort có đúng không? |
| Firewall | Có rule cho TCP 4317/4318 theo đúng nguồn/đích không? |
| NetworkPolicy | Egress và ingress có cho phép kết nối không? |
| Collector egress | Collector có thể kết nối tiếp đến backend/exporter đích không? |

Mở cổng nhận OTLP không đồng nghĩa Collector đã gửi được dữ liệu đến backend. Hai chặng là hai kết nối độc lập: app → Collector và Collector → backend. Kiểm tra lỗi exporter ở Collector nếu app gửi thành công nhưng backend không nhận dữ liệu.

Không mở 4317/4318 ra Internet nếu không có yêu cầu và lớp bảo vệ thích hợp. Giới hạn nguồn truy cập theo subnet, namespace hoặc workload identity.

## 10. Quy trình kiểm tra theo từng lớp

Khi exporter báo timeout, connection refused hoặc name resolution error, kiểm tra theo thứ tự sau để thu hẹp nguyên nhân.

### 10.1. Kiểm tra cấu hình hiệu lực

Xác nhận:

- `OTEL_EXPORTER_OTLP_ENDPOINT` hoặc endpoint signal-specific đúng.
- `OTEL_EXPORTER_OTLP_PROTOCOL` khớp receiver.
- Cổng 4317/4318 đúng với protocol.
- TLS/authentication headers phù hợp.
- Profile Spring Boot hoặc environment không ghi đè endpoint ngoài ý muốn.

### 10.2. Kiểm tra DNS

Từ container/pod ứng dụng, phân giải hostname Collector:

```bash
getent hosts otel-collector
```

Nếu không phân giải được, kiểm tra service name, namespace, Docker network, Kubernetes DNS và search domains.

### 10.3. Kiểm tra TCP reachability

```bash
nc -vz otel-collector 4317
nc -vz otel-collector 4318
```

`succeeded` cho biết TCP handshake đến cổng thành công; nó chưa chứng minh OTLP protocol, TLS hoặc Collector pipeline hoạt động đúng. `Connection refused` thường gợi ý không có listener hoặc kết nối đến sai cổng/địa chỉ. Timeout thường gợi ý routing, firewall, policy hoặc listener không reachable.

### 10.4. Kiểm tra HTTP endpoint

Với OTLP/HTTP, có thể thử kết nối đến endpoint bằng `curl`:

```bash
curl -v http://otel-collector:4318/v1/traces
```

Lệnh GET này không phải một OTLP export hợp lệ; phản hồi như `405 Method Not Allowed` vẫn có thể cho thấy TCP và HTTP server đã phản hồi. Muốn xác nhận export thực sự, gửi OTLP protobuf POST từ exporter hoặc một công cụ hỗ trợ OTLP.

### 10.5. Kiểm tra TLS và HTTP/2

Với TLS, kiểm tra chứng thư và hostname bằng công cụ phù hợp, ví dụ:

```bash
openssl s_client -connect otel-collector.example.net:4317 -servername otel-collector.example.net
```

Đối với gRPC, xác nhận HTTP/2/ALPN và proxy path hỗ trợ gRPC. Một TCP connection thành công không đảm bảo HTTP/2 negotiation thành công.

### 10.6. Kiểm tra Collector và backend

- Xem Collector logs để tìm lỗi receiver, processor hoặc exporter.
- Kiểm tra receiver OTLP đang bật đúng protocol/port.
- Kiểm tra pipeline có gắn receiver đó vào traces, metrics và logs tương ứng không.
- Kiểm tra Collector có export đến backend thành công không.
- Kiểm tra queue, retry, memory limiter và dropped telemetry.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `UnknownHostException` hoặc DNS lookup failed | Sai service name, namespace hoặc network | Kiểm tra DNS từ đúng container/pod |
| `Connection refused` | Không có listener, sai port hoặc bind loopback | Kiểm tra receiver endpoint và bind address |
| Timeout | Firewall, NetworkPolicy, route hoặc proxy chặn | Kiểm tra TCP path và policy hai phía |
| gRPC `UNAVAILABLE` | Collector không reachable, protocol/HTTP2 hoặc proxy lỗi | Kiểm tra cổng 4317, HTTP/2 và gRPC path |
| HTTP 404 | Sai path hoặc reverse proxy route không đúng | Kiểm tra `/v1/{signal}` và endpoint base/signal-specific |
| HTTP 405 khi GET | Đã tới HTTP endpoint nhưng dùng sai method | Kiểm tra bằng OTLP POST thực tế |
| TLS handshake/hostname error | CA, SAN, TLS mode hoặc proxy interception sai | Kiểm tra truststore, hostname và certificate chain |
| App gửi được nhưng backend không có dữ liệu | Collector receiver/pipeline/exporter hoặc backend lỗi | Kiểm tra Collector logs và pipeline từng chặng |
| Container gọi `localhost` không được | `localhost` trỏ vào chính container app | Dùng service DNS hoặc host gateway phù hợp |
| Chỉ lỗi trong cluster | Service DNS, NetworkPolicy, mesh hoặc namespace sai | Kiểm tra Service, endpoints và policy |

## 12. Quy trình triển khai cho Java/Spring Boot

1. Chọn OTLP/gRPC 4317 hoặc OTLP/HTTP protobuf 4318 và xác nhận Collector receiver tương ứng được bật.
2. Xác định ứng dụng chạy trên host, Docker Compose hay Kubernetes.
3. Chọn hostname có thể phân giải từ chính môi trường chạy ứng dụng; tránh dùng `localhost` giữa các container.
4. Cấu hình Collector bind trên interface nhận traffic từ app, không chỉ loopback.
5. Trong Docker Compose, dùng service name và container port; chỉ publish host port khi cần truy cập từ host.
6. Trong Kubernetes, dùng Service DNS, `targetPort` đúng và NetworkPolicy cho phép traffic.
7. Cấu hình `NO_PROXY` cho endpoint nội bộ nếu exporter/client sử dụng proxy environment.
8. Xác nhận proxy hỗ trợ HTTP/2/gRPC nếu dùng OTLP/gRPC.
9. Cấu hình TLS, CA, hostname và authentication theo network trust boundary.
10. Kiểm tra DNS, TCP, protocol, TLS, Collector pipeline và backend theo thứ tự.
11. Theo dõi export errors, retries, dropped data và tình trạng Collector.

## 13. Những điểm cần ghi nhớ

- OTLP/gRPC thường dùng TCP 4317; OTLP/HTTP protobuf thường dùng TCP 4318.
- Endpoint và protocol của exporter phải khớp receiver đang bật trên Collector.
- `0.0.0.0` là địa chỉ bind listener, không phải hostname để exporter kết nối.
- `localhost` trong container trỏ đến chính container/network namespace đó.
- Container-to-container dùng service DNS và container port; host port mapping chỉ cần khi truy cập từ bên ngoài network.
- Kubernetes nên dùng Service DNS thay vì Pod IP; kiểm tra selector, targetPort và NetworkPolicy.
- `NO_PROXY` cần bao gồm endpoint nội bộ nếu client đang chuyển traffic qua proxy; xác nhận cú pháp theo HTTP client.
- gRPC cần HTTP/2 và proxy tương thích; OTLP/HTTP protobuf là lựa chọn khác khi phù hợp.
- TLS cần CA và hostname/SAN đúng; không tắt xác minh chứng thư trong production.
- Kiểm tra riêng app-to-Collector và Collector-to-backend vì đây là hai chặng mạng độc lập.
