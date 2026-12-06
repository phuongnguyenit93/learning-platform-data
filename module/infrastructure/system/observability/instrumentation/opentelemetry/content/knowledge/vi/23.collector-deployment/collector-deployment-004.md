# Chọn endpoint lắng nghe và giới hạn tiếp xúc mạng

OpenTelemetry Collector nhận telemetry qua các receiver, trong đó OTLP thường dùng hai giao thức: gRPC và HTTP. Mỗi giao thức lắng nghe trên một địa chỉ IP và port. Địa chỉ này quyết định những máy hoặc process nào có thể mở kết nối đến Collector, vì vậy cấu hình endpoint là một phần của thiết kế mạng và bảo mật.

Cần phân biệt **địa chỉ lắng nghe của receiver** với **địa chỉ đích của exporter**. Receiver endpoint là nơi ứng dụng kết nối đến Collector; exporter endpoint là nơi Collector kết nối đến backend. Bài này tập trung vào receiver endpoint, cách chọn bind address theo topology triển khai và cách giới hạn nguồn truy cập ở host, container, Kubernetes và mạng bên ngoài.

## 1. Endpoint lắng nghe gồm những gì?

Một endpoint TCP thường có dạng:

~~~text
<bind-address>:<port>
~~~

- Bind address xác định interface hoặc nhóm interface mà process sẽ nhận kết nối.
- Port xác định socket TCP mà receiver sử dụng.
- Protocol xác định cách dữ liệu được trao đổi sau khi kết nối được thiết lập.

Với OTLP, các port mặc định thường gặp là:

| Giao thức | Port thường dùng | Mục đích |
|---|---:|---|
| OTLP gRPC | 4317 | Nhận traces, metrics và logs qua gRPC |
| OTLP/HTTP | 4318 | Nhận traces, metrics và logs qua HTTP/protobuf |

Đây là quy ước phổ biến, không phải yêu cầu bắt buộc. Collector có thể cấu hình port khác; ứng dụng, Service, firewall và NetworkPolicy phải thống nhất với port thực tế.

Ví dụ cấu hình receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
~~~

Collector chỉ nhận kết nối đến các địa chỉ đã bind. Nếu ứng dụng gửi đến hostname hoặc IP không thuộc interface đang lắng nghe, kết nối có thể bị từ chối hoặc timeout dù port đã được khai báo trong YAML.

### 1.1. Receiver endpoint không phải exporter endpoint

Hai hướng kết nối có vai trò khác nhau:

~~~text
Java / Spring Boot
       |
       | OTLP export
       v
Collector receiver endpoint
       |
       | Collector pipeline
       v
Collector exporter endpoint
       |
       v
Trace / Metrics / Logs backend
~~~

Ví dụ:

- Ứng dụng gửi đến `otel-collector.observability.svc:4317`.
- Collector nhận tại port `4317` trên Pod.
- Collector xuất traces đến `tempo.observability.svc:4317`.

Hai endpoint có thể cùng dùng port `4317`, nhưng thuộc hai process và hai kết nối khác nhau. Không lấy địa chỉ backend exporter để cấu hình biến môi trường endpoint của Java Agent.

## 2. Chọn bind address

Bind address quan trọng hơn việc port có xuất hiện trong file cấu hình. Ba lựa chọn thường gặp là loopback, wildcard và địa chỉ interface cụ thể.

| Bind address | Phạm vi lắng nghe | Khi phù hợp |
|---|---|---|
| `127.0.0.1` | Loopback IPv4 của network namespace hiện tại | Ứng dụng cùng host hoặc cùng network namespace |
| `0.0.0.0` | Tất cả interface IPv4 của network namespace | Collector cần nhận từ các máy/container/Pod khác qua mạng |
| IP interface cụ thể | Chỉ interface có địa chỉ đó | Host có nhiều NIC hoặc cần giới hạn interface |
| `::1` | Loopback IPv6 | Ứng dụng dùng IPv6 trên cùng namespace |
| `::` | Wildcard IPv6; hành vi nhận IPv4 phụ thuộc OS/socket | Môi trường IPv6 được quản lý rõ ràng |

### 2.1. Loopback: chỉ nhận từ cùng network namespace

`127.0.0.1` và `::1` là địa chỉ loopback. Kết nối đến loopback không đi qua card mạng vật lý và không được route sang máy khác.

Dùng loopback khi:

- Collector và ứng dụng chạy trực tiếp trên cùng host.
- Collector chạy sidecar trong cùng Pod Kubernetes với ứng dụng.
- Một process local cần gửi telemetry đến Collector local agent.

Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

Ứng dụng Java có thể gửi đến `http://127.0.0.1:4317` nếu dùng OTLP gRPC endpoint theo cấu hình exporter phù hợp. Với Java Agent, endpoint và protocol phải khớp với receiver đang bật.

Loopback giảm phạm vi truy cập qua mạng, nhưng chỉ an toàn theo ranh giới network namespace. Các process khác trong cùng namespace vẫn có thể kết nối đến loopback port.

### 2.2. Wildcard: nhận trên tất cả interface

`0.0.0.0` yêu cầu process lắng nghe trên tất cả interface IPv4 của network namespace hiện tại.

Dùng wildcard khi Collector cần nhận kết nối từ:

- Container khác trong cùng Docker network.
- Pod khác thông qua Kubernetes Service.
- Host hoặc node khác trong mạng được phép.
- Một load balancer hoặc gateway nội bộ chuyển tiếp kết nối đến Pod.

Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Wildcard chỉ quyết định socket lắng nghe ở đâu. Nó **không tự mở firewall**, không tạo route và không cấp quyền truy cập. Tuy vậy, nếu network path đang mở thì mọi interface được bind đều có thể trở thành đường vào Collector. Vì thế cần kết hợp wildcard với chính sách mạng ở lớp host, container hoặc cluster.

### 2.3. Bind vào một interface cụ thể

Host có thể có nhiều interface: mạng quản trị, mạng ứng dụng, mạng lưu trữ và mạng public. Nếu Collector chỉ cần nhận từ mạng ứng dụng, có thể bind vào địa chỉ IP riêng của interface đó.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 10.20.4.15:4317
~~~

Địa chỉ ví dụ cần được thay bằng IP thực tế gắn trên máy chạy Collector. Nếu IP thay đổi khi khởi động hoặc cấp lại DHCP, Collector có thể không bind được. Với môi trường động như Kubernetes, thường nên dùng Pod interface và Service cùng NetworkPolicy thay vì hard-code IP Pod.

### 2.4. IPv4 và IPv6

Nếu hạ tầng hỗ trợ IPv6, cần xác định receiver lắng nghe IPv4, IPv6 hay cả hai. `::` là wildcard IPv6, nhưng việc socket này đồng thời nhận IPv4-mapped connections phụ thuộc hệ điều hành và cấu hình socket.

Không giả định `::` luôn tương đương `0.0.0.0`. Kiểm tra socket thực tế và đường mạng IPv4/IPv6 riêng biệt. Với endpoint IPv6 literal, dạng địa chỉ thường đặt trong dấu ngoặc vuông khi kèm port, ví dụ `[2001:db8::15]:4317`.

## 3. Chọn endpoint theo topology triển khai

Không có một bind address phù hợp cho mọi môi trường. Hãy bắt đầu từ vị trí ứng dụng và Collector, sau đó xác định network namespace và đường kết nối giữa chúng.

| Topology | Bind address thường dùng | Phạm vi kết nối |
|---|---|---|
| Ứng dụng và Collector cùng host | `127.0.0.1` | Local process trên host |
| Collector sidecar cùng Pod | `127.0.0.1` | Containers trong cùng Pod network namespace |
| Collector agent nhận từ nhiều Pod trên node | `0.0.0.0` hoặc node interface cụ thể | Các nguồn được mạng node cho phép |
| Collector gateway trong Kubernetes | `0.0.0.0` trong Pod | Pod/service được phép qua cluster network |
| Collector nhận qua mạng riêng giữa các VM | IP interface riêng hoặc wildcard có firewall | Các host thuộc mạng được phép |
| Collector public ingress | Chỉ khi có nhu cầu rõ ràng, đi qua gateway bảo vệ | Client được xác thực và giới hạn |

### 3.1. Cùng host

Khi ứng dụng Spring Boot và Collector chạy như hai process trên cùng máy ảo, cấu hình loopback thường đủ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

Ứng dụng gửi đến `127.0.0.1:4317`. Không cần publish port ra mạng nếu không có agent hoặc ứng dụng ở host khác phải kết nối.

Nếu Collector chạy trong container còn ứng dụng chạy trực tiếp trên host, loopback bên trong container không phải loopback của host. Khi đó cần thiết kế port publishing hoặc một network path khác có giới hạn truy cập phù hợp.

### 3.2. Sidecar trong Kubernetes

Các containers trong cùng một Pod chia sẻ network namespace. Ứng dụng và Collector sidecar có thể giao tiếp qua loopback:

~~~text
Pod checkout
+------------------------------------+
| Shared Pod network namespace      |
|                                    |
| Spring Boot                        |
|     | 127.0.0.1:4317               |
|     v                              |
| Collector sidecar                  |
|     OTLP receiver                  |
+------------------------------------+
~~~

Cấu hình receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

Ứng dụng dùng endpoint `http://127.0.0.1:4317` với protocol gRPC. Nếu chỉ dùng gRPC, không cần bật OTLP/HTTP. Giảm số listener không dùng giúp thu hẹp bề mặt tiếp xúc.

Loopback trong Pod vẫn có thể được truy cập bởi mọi container trong cùng Pod. Không coi container sidecar là ranh giới bảo mật tuyệt đối với container ứng dụng hoặc container phụ trợ.

### 3.3. Collector agent nhận telemetry từ nhiều Pod

Một Collector agent triển khai theo DaemonSet có thể nhận telemetry từ các Pod khác trên cùng node hoặc trong cluster. Khi đó, loopback của agent không đủ để Pod khác kết nối.

Collector thường cần bind vào interface Pod:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Sau đó cấu hình đường truy cập qua địa chỉ Service hoặc node phù hợp. Không giả định `hostPort` hoặc `hostNetwork` là bắt buộc; chúng làm thay đổi phạm vi và cách định tuyến, nên chỉ dùng khi topology thực sự yêu cầu.

### 3.4. Collector gateway trong Kubernetes

Gateway thường nhận dữ liệu từ nhiều namespace hoặc nhiều ứng dụng. Pod cần bind trên interface mạng của Pod; Kubernetes Service cung cấp địa chỉ ổn định cho client.

Ví dụ Service nội bộ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

Service `ClusterIP` cung cấp địa chỉ truy cập bên trong cluster. Ứng dụng có thể dùng DNS như `otel-collector.observability.svc:4317` để kết nối đến gRPC receiver.

`containerPort` trong Deployment chỉ mô tả port container mà workload dự kiến sử dụng; khai báo đó không tự mở listener hoặc giới hạn truy cập. Receiver phải thực sự bind đúng địa chỉ, Service phải trỏ đúng `targetPort`, và NetworkPolicy phải cho phép luồng cần thiết.

## 4. Giới hạn cổng được publish trên Docker

Docker có nhiều lớp địa chỉ: bind address bên trong container, địa chỉ host được publish và network giữa các container. Cần cấu hình cả hai đầu.

### 4.1. Ứng dụng và Collector trong cùng Docker network

Các container trong cùng user-defined bridge network có thể kết nối bằng service/container DNS. Collector cần lắng nghe trên interface container:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

Trong Compose, ứng dụng có thể gửi đến hostname `otel-collector:4317`. Không cần publish port lên host nếu không có client bên ngoài Docker network cần kết nối.

Ví dụ cấu trúc rút gọn:

~~~yaml
services:
  app:
    image: example/checkout:latest
    environment:
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    networks: [telemetry]

  otel-collector:
    image: otel/opentelemetry-collector:latest
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
    networks: [telemetry]

networks:
  telemetry:
    driver: bridge
~~~

Tên image và cấu hình command phụ thuộc distribution Collector đang dùng. Điểm chính là hai service cùng network và ứng dụng gọi đến tên service.

### 4.2. Chỉ publish lên loopback của host

Nếu cần công cụ local trên host truy cập Collector container, chỉ publish lên host loopback:

~~~yaml
services:
  otel-collector:
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
~~~

Port mapping này giới hạn listener được publish trên host vào loopback IPv4. Các container cùng Docker network vẫn có thể gọi trực tiếp đến port container theo service name.

### 4.3. Publish trên mọi interface của host

Cấu hình dạng sau thường publish port trên mọi interface host:

~~~yaml
ports:
  - "4317:4317"
~~~

Điều này có thể làm Collector truy cập được từ mạng bên ngoài nếu firewall và route cho phép. Không dùng cấu hình này theo thói quen khi chỉ cần giao tiếp nội bộ giữa các container.

`expose` trong Compose không phải firewall rule và không thay thế việc giới hạn port publishing. Hãy kiểm tra port mapping thực tế của Docker host, firewall host và security group của cloud.

## 5. Giới hạn truy cập trong Kubernetes

Kubernetes Service tạo đường định tuyến đến Pod, nhưng không thay thế chính sách kiểm soát nguồn kết nối. Với Collector chỉ phục vụ ứng dụng nội bộ, ưu tiên `ClusterIP` và giới hạn ingress bằng NetworkPolicy.

Ví dụ policy chỉ cho Pod checkout từ namespace `checkout` kết nối đến Collector trong namespace `observability`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-checkout-to-otel
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: checkout
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 4317
~~~

Trong ví dụ, chỉ cho phép OTLP gRPC port `4317`. Nếu ứng dụng dùng OTLP/HTTP, thêm port `4318` khi thực sự cần. Selector namespace và Pod trong cùng một peer áp dụng đồng thời, giúp giới hạn nguồn theo cả namespace lẫn label ứng dụng.

NetworkPolicy chỉ có hiệu lực nếu CNI plugin của cluster hỗ trợ enforcement. Hãy xác minh policy thực sự chặn nguồn không được phép. Đồng thời kiểm tra egress policy ở phía ứng dụng và ingress policy ở phía Collector nếu cluster sử dụng default-deny.

### 5.1. Tránh mở Service ra ngoài nếu không cần

Với telemetry nội bộ, `ClusterIP` thường là lựa chọn phù hợp. `NodePort` và `LoadBalancer` có thể làm endpoint xuất hiện ở phạm vi node hoặc ngoài cluster tùy hạ tầng.

Chỉ dùng các loại Service bên ngoài khi có use case rõ ràng, ví dụ agent ở mạng riêng khác cluster cần gửi telemetry vào gateway. Khi đó phải xác định:

- Đường mạng riêng hoặc VPN giữa nguồn và cluster.
- Firewall/security group chỉ cho phép các nguồn đã biết.
- TLS và xác thực client.
- Rate limit, quota và giới hạn kích thước request.
- Cách xoay vòng certificate và credential.

Không xem địa chỉ Service khó đoán hoặc DNS nội bộ là biện pháp xác thực.

## 6. Bảo vệ receiver khi cần nhận qua mạng

Bind vào `0.0.0.0` là điều bình thường với Collector gateway trong container hoặc Pod, nhưng phải giới hạn network path. Những lớp bảo vệ nên kết hợp gồm:

1. **Network segmentation:** đặt Collector trong subnet hoặc namespace quan sát riêng.
2. **Firewall/NetworkPolicy:** chỉ cho phép nguồn ứng dụng hoặc gateway được phê duyệt.
3. **TLS:** mã hóa dữ liệu trên đường truyền và xác minh danh tính server.
4. **Client authentication:** dùng mTLS hoặc authenticator phù hợp nếu cần xác minh client.
5. **Rate limit và giới hạn tài nguyên:** kiểm soát lưu lượng, request size, batch và bộ nhớ.
6. **Telemetry hygiene:** tránh ghi secret hoặc payload nhạy cảm vào attributes/body.

Không bật listener OTLP không xác thực trên interface public. Trace, metric và log có thể chứa tên service, route, exception, thông tin môi trường và metadata vận hành; việc gửi telemetry không được phép có thể gây rò rỉ thông tin hoặc làm cạn tài nguyên Collector.

### 6.1. TLS trên OTLP receiver

Ví dụ cấu hình server certificate cho OTLP gRPC:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

Nếu dùng OTLP/HTTP, cấu hình TLS tương ứng ở phần `http`:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

Chứng chỉ phải có SAN khớp hostname mà ứng dụng dùng để kết nối. File certificate và private key phải tồn tại trong filesystem của Collector, có quyền đọc phù hợp và được cấp qua secret mechanism của nền tảng.

Nếu TLS được terminate ở ingress hoặc load balancer, đoạn kết nối từ gateway đến Collector vẫn cần được giới hạn trong mạng tin cậy. Cân nhắc TLS nội bộ hoặc mTLS theo yêu cầu bảo mật.

### 6.2. Xác thực client

TLS server certificate giúp client xác minh Collector. Nếu cần Collector xác minh client, dùng mTLS hoặc authenticator extension phù hợp với receiver và distribution đang chạy.

Với mTLS, server cần trust CA cấp client certificate; client phải gửi certificate hợp lệ. Với token-based authentication, cấu hình authenticator và extension theo component hỗ trợ. Không giả định mọi Collector distribution đều chứa cùng authenticator.

TLS mã hóa đường truyền nhưng không tự giới hạn client được phép gửi dữ liệu nếu chỉ cấu hình server certificate. Kết hợp client authentication với network restrictions khi endpoint phục vụ nhiều nguồn.

### 6.3. Giới hạn lưu lượng và kích thước

Một endpoint có thể bị quá tải do ứng dụng lỗi, cấu hình retry sai hoặc nguồn không mong muốn. Hãy quản lý:

- Số kết nối đồng thời và tốc độ gửi.
- Kích thước request/batch mà receiver chấp nhận.
- Memory limiter và batch processor.
- CPU/memory requests và limits của container.
- Queue và backpressure trong pipeline.
- Quota ở gateway hoặc load balancer nếu có.

Giới hạn ở ingress không thay thế memory limiter bên trong Collector. Ngược lại, memory limiter cũng không xác thực nguồn gửi. Mỗi lớp xử lý một loại rủi ro riêng.

## 7. Không nhầm OTLP listener với health check và debug endpoints

Collector có thể mở thêm endpoint phục vụ health check, pprof hoặc zPages. Những endpoint này không phải OTLP receiver và có mục đích khác nhau.

| Endpoint | Mục đích | Phạm vi nên cân nhắc |
|---|---|---|
| OTLP gRPC `4317` | Nhận telemetry qua gRPC | Chỉ nguồn ứng dụng được phép |
| OTLP/HTTP `4318` | Nhận telemetry qua HTTP | Chỉ nguồn ứng dụng được phép |
| Health check `13133` thường gặp | Kiểm tra Collector có sống/healthy | Probe nội bộ hoặc mạng quản trị |
| pprof | Profiling process | Local hoặc mạng quản trị hạn chế |
| zPages | Chẩn đoán nội bộ Collector | Local hoặc mạng quản trị hạn chế |

Port health check và diagnostic có thể thay đổi theo cấu hình/version. Không mở các endpoint chẩn đoán ra Internet. Một health check thành công cũng không chứng minh exporter đang gửi được dữ liệu đến backend.

Ví dụ giữ health check trên loopback:

~~~yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
~~~

Nếu Kubernetes liveness/readiness probe cần truy cập endpoint này từ kubelet, phải thiết kế bind address phù hợp với cách probe kết nối trong môi trường triển khai. Chỉ mở ra interface rộng hơn khi cần, và vẫn giới hạn nguồn truy cập.

## 8. Cấu hình theo từng mô hình

### 8.1. Local development

Ứng dụng và Collector chạy trên cùng máy:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
~~~

Ứng dụng chỉ cần kết nối loopback. Không publish hoặc mở port ra mạng LAN nếu không cần test từ máy khác.

### 8.2. Container nội bộ

Ứng dụng và Collector chạy trong hai container trên cùng Docker network:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

Ứng dụng gửi đến hostname service `otel-collector:4317`. Chỉ publish host port nếu cần client từ host hoặc mạng khác; nếu publish, giới hạn host bind address.

### 8.3. Kubernetes gateway nội bộ

Collector gateway nhận từ nhiều Pod qua ClusterIP:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Kết hợp Service `ClusterIP`, NetworkPolicy, TLS/authentication phù hợp và resource limits. Chỉ bật giao thức mà ứng dụng thực sự dùng.

### 8.4. Collector nhận qua mạng riêng

Nếu ứng dụng nằm ở VM hoặc cluster khác, Collector có thể bind vào IP interface private hoặc wildcard trong subnet riêng. Firewall/security group chỉ cho phép dải nguồn đã xác định. Dùng TLS và client authentication nếu endpoint đi qua ranh giới tin cậy.

Không dựa vào việc port chỉ có DNS nội bộ để coi endpoint là riêng tư. DNS chỉ giúp tìm địa chỉ; route và firewall mới quyết định kết nối, còn TLS/authentication xác minh bên giao tiếp.

## 9. Cấu hình Java/Spring Boot phải khớp receiver

Java Agent hoặc SDK exporter phải gửi đúng hostname, port và protocol mà Collector đang lắng nghe.

Ví dụ ứng dụng cùng host với Collector:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Ví dụ ứng dụng trong Docker Compose cùng network với Collector:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Ví dụ ứng dụng trong Kubernetes gửi đến gateway Service:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Đây là endpoint của receiver. Nếu dùng OTLP/HTTP, dùng port `4318` và protocol `http/protobuf`. Nếu Collector yêu cầu TLS, endpoint phải dùng scheme và trust configuration tương ứng, đồng thời ứng dụng phải có CA/client certificate hoặc credential cần thiết.

### 9.1. Kiểm tra từng phần khi không kết nối được

Kiểm tra theo thứ tự:

1. Receiver đã bật protocol ứng dụng đang dùng chưa?
2. Collector bind vào đúng interface và port chưa?
3. Ứng dụng đang gọi đúng DNS/IP và port chưa?
4. Route, firewall, security group hoặc NetworkPolicy có cho phép không?
5. TLS hostname, CA và client authentication có khớp không?
6. Service selector và targetPort có trỏ đến Pod đúng không?
7. Collector có nhận request và pipeline có xử lý signal đó không?

Lỗi `connection refused` thường gợi ý không có listener tại địa chỉ/port đích hoặc kết nối bị từ chối chủ động. Timeout thường cần kiểm tra route, firewall, NetworkPolicy và trạng thái endpoint. TLS handshake failure là một lớp vấn đề khác, cần kiểm tra certificate và trust chain.

## 10. Kiểm tra listener và đường truy cập

Cấu hình YAML cho biết ý định; cần kiểm tra socket và đường kết nối thực tế sau khi Collector khởi động.

Trên Linux, xem các TCP listeners:

~~~bash
ss -lntp
~~~

Có thể lọc các port OTLP:

~~~bash
ss -lntp | grep -E ':4317|:4318'
~~~

Kết quả thường giúp phân biệt listener trên `127.0.0.1`, `0.0.0.0`, `::1`, `::` hoặc IP interface cụ thể.

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -in 4317, 4318 }
~~~

Từ máy client, kiểm tra TCP connectivity:

~~~powershell
Test-NetConnection otel-collector.example.internal -Port 4317
~~~

Kiểm tra TCP thành công chỉ chứng minh có thể mở kết nối đến port. Nó chưa chứng minh gRPC/OTLP request hợp lệ, authentication thành công hoặc Collector đã export dữ liệu đến backend.

Trong Kubernetes, kiểm tra Service và endpoints bằng công cụ quản trị cluster, đồng thời thử từ một Pod thuộc namespace/label được phép và một Pod không được phép. Kết quả thứ hai giúp xác nhận NetworkPolicy đang giới hạn đúng nguồn.

## 11. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| App trong container không kết nối được `127.0.0.1` của Collector container khác | Loopback thuộc network namespace riêng | Dùng service DNS trên Docker network hoặc topology chia sẻ namespace có chủ đích |
| Pod khác không kết nối được Collector | Receiver chỉ bind loopback | Bind vào interface Pod và expose qua Service nội bộ |
| Collector nhận được từ mạng không mong muốn | Wildcard bind kết hợp port publishing hoặc firewall quá rộng | Giới hạn bằng interface, firewall, NetworkPolicy và authentication |
| Docker port xuất hiện trên LAN | Port mapping không chỉ định host loopback | Publish vào `127.0.0.1` hoặc bỏ publish nếu không cần |
| Kubernetes Service có port nhưng kết nối thất bại | Receiver chưa listen, selector/targetPort sai hoặc policy chặn | Kiểm tra socket, endpoints và NetworkPolicy |
| `connection refused` | Sai port hoặc không có listener tại địa chỉ đích | Đối chiếu receiver endpoint và protocol |
| Kết nối timeout | Route, firewall hoặc policy chặn | Kiểm tra đường mạng từ nguồn đến Pod/host |
| TLS handshake lỗi | CA, SAN, thời hạn hoặc client certificate không khớp | Kiểm tra trust chain và certificate |
| gRPC client gọi vào HTTP listener | Protocol không khớp | Dùng đúng port/protocol gRPC hoặc HTTP |
| Health check hoạt động nhưng telemetry không đến | Health endpoint khác OTLP receiver | Kiểm tra receiver và pipeline signal |
| Public endpoint bị quá tải | Thiếu network restriction hoặc rate control | Thu hẹp nguồn, dùng gateway và giới hạn tài nguyên |
| `containerPort` khai báo nhưng không kết nối được | Khai báo metadata không tự mở socket | Cấu hình receiver bind và kiểm tra process listener |

## 12. Checklist chọn endpoint và giới hạn tiếp xúc

- [ ] Xác định ứng dụng và Collector ở cùng host, cùng Pod, cùng Docker network hay khác mạng.
- [ ] Xác định network namespace của ứng dụng và Collector.
- [ ] Chỉ bật OTLP gRPC hoặc OTLP/HTTP nếu cần.
- [ ] Chọn loopback khi client ở cùng network namespace.
- [ ] Chọn interface cụ thể hoặc wildcard khi cần nhận từ mạng khác.
- [ ] Không nhầm `127.0.0.1` trong container với loopback của host/container khác.
- [ ] Phân biệt receiver endpoint với exporter endpoint.
- [ ] Đồng bộ port, protocol, Service targetPort và endpoint phía Java.
- [ ] Tránh publish Docker port trên mọi interface nếu chỉ cần truy cập local.
- [ ] Ưu tiên Kubernetes ClusterIP cho gateway nội bộ.
- [ ] Dùng NetworkPolicy, firewall hoặc security group để giới hạn nguồn.
- [ ] Bật TLS và client authentication khi đi qua ranh giới tin cậy.
- [ ] Giữ health check, pprof và zPages trong mạng quản trị hạn chế.
- [ ] Giới hạn tài nguyên và lưu lượng để bảo vệ Collector.
- [ ] Kiểm tra socket listener và connectivity từ nguồn được phép/không được phép.
- [ ] Xác nhận telemetry thực sự đi qua receiver và đến backend.

## Kết luận

Endpoint lắng nghe xác định Collector nhận kết nối ở interface và port nào. Loopback phù hợp khi ứng dụng và Collector cùng network namespace; wildcard hoặc IP interface cụ thể cần thiết khi nhận từ container, Pod hoặc host khác. Khi mở rộng phạm vi lắng nghe, phải giới hạn nguồn bằng Service nội bộ, firewall, NetworkPolicy, TLS và xác thực phù hợp. Phân biệt receiver với exporter endpoint, kiểm tra socket thực tế và thử từ cả nguồn được phép lẫn nguồn bị chặn sẽ giúp Collector nhận telemetry đúng topology mà không vô tình mở rộng bề mặt mạng.
