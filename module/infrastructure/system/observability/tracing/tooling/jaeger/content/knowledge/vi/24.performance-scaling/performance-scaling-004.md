# Cân bằng tải, kết nối gRPC dài và phân bố yêu cầu thực tế

Jaeger v2 có thể chạy nhiều replica để tiếp nhận OTLP và ghi trace vào storage dùng chung. Khi mở rộng theo chiều ngang, việc tạo thêm Pod chưa bảo đảm yêu cầu được chia đều. OTLP gRPC thường chạy trên HTTP/2 với channel và TCP connection được giữ lâu. Một load balancer ở tầng TCP thường chọn backend khi connection được tạo; các RPC tiếp theo tiếp tục đi qua connection đó. Vì vậy, một ứng dụng gửi lượng trace lớn qua một channel có thể dồn phần lớn tải vào một Collector Pod, dù Service đang có nhiều endpoint khỏe mạnh.

Muốn phân bố tải đúng, cần phân biệt **cân bằng connection**, **cân bằng RPC** và **định tuyến theo trace ID**. Ba cơ chế này giải quyết các vấn đề khác nhau:

- Cân bằng connection phân phối các TCP connection mới giữa backend.
- Cân bằng RPC có thể phân phối từng lời gọi gRPC qua nhiều backend dù client giữ channel lâu dài.
- Định tuyến theo trace ID đưa các span thuộc cùng trace đến cùng một backend khi pipeline cần xử lý trace một cách nhất quán, chẳng hạn tail sampling.

Bài viết tập trung vào cách chọn cơ chế phù hợp, đo phân bố tải thực tế và vận hành nhiều replica Jaeger/Collector trong Kubernetes.

## Đường đi OTLP gRPC và lý do tải có thể bị lệch

Ứng dụng instrument bằng OpenTelemetry SDK thường gửi span đến OTLP receiver qua gRPC cổng 4317 hoặc HTTP/protobuf cổng 4318. Với gRPC, client thường tạo một channel và tái sử dụng kết nối HTTP/2 cho nhiều lần export.

OTLP Trace Export RPC thông thường là unary RPC: một request mang một batch span và nhận một response. Tuy vậy, nhiều RPC unary có thể được multiplex trên cùng một HTTP/2 connection. Kết nối TCP có thể sống hàng phút hoặc hàng giờ, nên backend được chọn lúc mở connection có thể tiếp tục nhận các batch trong thời gian dài.

~~~mermaid
flowchart LR
    A["Ứng dụng A<br/>gRPC channel 1"] --> LB["Kubernetes Service<br/>TCP load balancing"]
    B["Ứng dụng B<br/>gRPC channel 2"] --> LB
    C["Ứng dụng C<br/>gRPC channel 3"] --> LB
    LB --> P1["Collector Pod 1"]
    LB --> P2["Collector Pod 2"]
    LB --> P3["Collector Pod 3"]
~~~

Sơ đồ chỉ biểu diễn lựa chọn backend khi các connection được thiết lập. Nếu ứng dụng A gửi 70% tổng span qua một channel, toàn bộ traffic trên channel đó có thể tập trung vào một Pod. Hai Pod còn lại vẫn có thể nhận ít traffic dù số endpoint bằng nhau.

### Connection không phải request

| Đối tượng | Ý nghĩa | Điều load balancer có thể phân phối |
| --- | --- | --- |
| TCP connection | Kênh truyền lâu dài giữa client và server | L4 load balancer thường chọn backend khi connection mở |
| HTTP/2 stream | Luồng RPC nằm trong một HTTP/2 connection | L4 không đọc stream để chọn lại backend |
| gRPC RPC | Một lần gọi method, ví dụ OTLP Export | L7 proxy hiểu gRPC có thể cân bằng theo RPC |
| Batch span | Payload telemetry trong một lần Export | Số span/byte trong mỗi batch có thể khác nhau |
| Trace | Nhóm span cùng trace ID | Trace-aware routing có thể giữ affinity theo trace ID |

Không dùng số connection làm đại diện cho lượng dữ liệu. Một connection nhàn rỗi và một connection gửi hàng nghìn batch/giây có trọng số tải rất khác nhau.

## Cân bằng tải ở L4 và L7

### L4: TCP load balancing

Load balancer L4 hoạt động ở tầng TCP/IP. Nó có thể chọn backend dựa trên địa chỉ nguồn/đích, hash hoặc thuật toán phân phối connection. Khi TCP connection đã được thiết lập, các byte tiếp theo đi đến cùng backend.

Kubernetes Service kiểu ClusterIP thường phân phối connection đến các endpoint theo cơ chế của kube-proxy hoặc data plane CNI. Với gRPC channel giữ TCP connection lâu, việc chọn Pod chủ yếu xảy ra khi client mở connection mới. Thêm replica không tự chuyển các connection hiện tại sang Pod mới.

L4 phù hợp khi:

- Có nhiều client độc lập và mỗi client tạo connection riêng.
- Mỗi client có tải tương đối đồng đều.
- Đơn giản hóa network path và không cần proxy hiểu gRPC.
- Có cơ chế tạo lại connection định kỳ hoặc connection pool đủ rộng.

L4 dễ bị lệch khi chỉ có ít client gửi tải lớn, mỗi client dùng một channel lâu dài hoặc một số connection có lượng span/giây cao hơn nhiều connection khác.

### L7: gRPC-aware load balancing

Load balancer L7 hiểu HTTP/2 và gRPC. Proxy có thể kết thúc HTTP/2 từ client, đọc metadata của RPC và chọn upstream cho từng RPC, sau đó thiết lập HTTP/2 connection đến backend. Nhờ đó, nhiều lần OTLP Export trên một client channel có thể được phân phối qua các upstream khác nhau.

Một proxy L7 cần được cấu hình đúng cho gRPC:

- Hỗ trợ HTTP/2 ở phía client và upstream.
- Chuyển tiếp đúng path gRPC và headers.
- Dùng health check phù hợp với gRPC service hoặc trạng thái endpoint.
- Cấu hình timeout đủ dài cho batch export và backend response.
- Cấu hình idle timeout, keepalive và connection draining phù hợp.
- Có chính sách retry có kiểm soát, tránh tạo duplicate hoặc retry storm.

L7 không chia nhỏ một RPC đang chạy giữa nhiều backend. Nó chọn upstream cho mỗi RPC mới. Nếu một RPC chứa batch rất lớn, toàn bộ batch vẫn đi đến một backend.

### So sánh nhanh

| Cơ chế | Đơn vị phân phối | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| L4 TCP | Connection | Nhẹ, đơn giản, ít xử lý payload | Connection HTTP/2 lâu dài có thể ghim tải vào một Pod |
| L7 gRPC proxy | RPC | Phân phối nhiều RPC trên một channel | Cần proxy hỗ trợ HTTP/2/gRPC và cấu hình timeout/drain đúng |
| Client-side round robin | RPC hoặc subchannel theo client implementation | Không cần proxy trung tâm để chọn từng RPC | Phụ thuộc resolver, policy và khả năng cấu hình SDK |
| Trace-ID routing | Trace key | Giữ các span cùng trace về một backend | Không nhất thiết cân bằng từng RPC; có thể lệch nếu key phân bố không đều |

## Client-side load balancing với nhiều địa chỉ

Một lựa chọn là để gRPC client biết nhiều địa chỉ Collector và chọn subchannel theo policy như `round_robin`. Khi resolver trả về nhiều endpoint, client có thể phân phối các RPC mới qua các kết nối đến các địa chỉ đó.

Trong Kubernetes, Headless Service (`clusterIP: None`) có thể công bố địa chỉ Pod thay vì một ClusterIP duy nhất. Đây là cách cung cấp danh sách endpoint cho client-side resolver; bản thân Headless Service không tự thực hiện round robin cho mọi thư viện gRPC.

Ví dụ Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp-headless
  namespace: observability
spec:
  clusterIP: None
  publishNotReadyAddresses: false
  selector:
    app: jaeger-ingest
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
~~~

Client cần dùng resolver có thể đọc nhiều địa chỉ DNS và cấu hình policy phù hợp. Ví dụ service config gRPC dạng JSON có thể chỉ định `round_robin`:

~~~json
{
  "loadBalancingConfig": [
    { "round_robin": {} }
  ]
}
~~~

Đây là ví dụ service config ở tầng gRPC, không phải biến môi trường OTLP phổ quát. Cách truyền service config và resolver phụ thuộc ngôn ngữ, phiên bản gRPC và exporter SDK. Một số client dùng `pick_first` hoặc policy khác theo mặc định; cần kiểm tra implementation thực tế.

### Khi dùng client-side balancing

- Xác nhận resolver thực sự nhận được nhiều Pod IP.
- Xác nhận client đang dùng `round_robin` hoặc policy dự kiến.
- Đo số RPC, byte và span trên từng backend.
- Kiểm tra client có tái resolve DNS khi Pod được thêm/bớt không.
- Đảm bảo certificate SAN hợp lệ cho tên mà client xác minh.
- Kiểm tra hành vi khi một endpoint unhealthy hoặc bị xóa.

Headless Service có thể trả nhiều địa chỉ DNS, nhưng không phải client nào cũng làm mới địa chỉ hoặc phân phối request giống nhau. Không suy luận rằng DNS round robin đồng nghĩa RPC round robin.

## Trace-aware routing và tính nhất quán của trace

Trong một số pipeline, chỉ phân phối RPC đều là chưa đủ. Nếu mỗi batch của cùng một trace đến các Collector khác nhau, các processor cần quan sát toàn bộ trace có thể không hoạt động đúng. Ví dụ, tail sampling cần nhận các span liên quan của một trace để quyết định giữ hay loại trace theo lỗi, latency hoặc thuộc tính xuất hiện ở các span khác nhau.

OpenTelemetry Collector Contrib có `loadbalancing` exporter có thể định tuyến theo trace ID bằng consistent hashing. Gateway nhận OTLP rồi gửi các span thuộc cùng trace đến cùng backend Collector.

~~~mermaid
flowchart LR
    A["OTLP clients"] --> G["Collector gateway"]
    G --> H["Trace-ID hash"]
    H --> B1["Backend Collector 1"]
    H --> B2["Backend Collector 2"]
    H --> B3["Backend Collector 3"]
    B1 --> T["Tail sampling / processing"]
    B2 --> T
    B3 --> T
    T --> S[("Jaeger storage")]
~~~

Trong sơ đồ, các span cùng trace ID được đưa về cùng backend Collector. Điều này hữu ích khi processor phía sau cần gom span theo trace. Nó cũng có thể tạo phân bố tải không đều nếu một số trace có kích thước lớn hoặc một tenant tạo nhiều traffic.

Ví dụ cấu hình khung cho Collector Contrib gateway:

~~~yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          ca_file: /etc/otel/certs/backend-ca.crt
    resolver:
      dns:
        hostname: jaeger-ingest-headless.observability.svc.cluster.local
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
~~~

Đây là cấu hình minh họa cho OpenTelemetry Collector Contrib có `loadbalancing` exporter và DNS resolver. Cần ghép vào cấu hình đầy đủ, xác minh schema đúng phiên bản, cấu hình TLS/client identity và bảo đảm backend Collector có OTLP receiver tương ứng. Component này không mặc nhiên có trong mọi Jaeger v2 binary; có thể cần một gateway Collector Contrib riêng.

### Khi nào cần trace affinity?

| Pipeline phía sau | Có cần cùng trace về một backend? | Lý do |
| --- | --- | --- |
| Tail sampling | Có | Processor cần quan sát span của trace trước khi ra quyết định |
| Xử lý stateful theo trace | Có | State được giữ cục bộ theo trace ID |
| Batch rồi ghi shared storage | Thường không bắt buộc | Storage có thể ghép span theo trace ID |
| Query Service đọc shared storage | Không | Query đọc dữ liệu đã được lưu |
| Phân phối thuần để tăng ingest | Tùy kiến trúc | Cần xem processor và storage semantics |

Không bật trace-ID routing chỉ vì muốn cân bằng tải. Nếu một trace cực lớn hoặc hash key bị lệch, một backend có thể nóng hơn các backend khác. Hãy theo dõi tải theo backend và xác định có thực sự cần stateful processing hay không.

## Kết nối gRPC dài, keepalive và connection lifecycle

HTTP/2 được thiết kế để tái sử dụng connection và multiplex nhiều stream. Điều này giảm overhead handshake và tăng hiệu quả, nhưng khiến connection tồn tại lâu hơn vòng đời của một request.

Các thiết lập cần xem xét:

- **Keepalive**: kiểm tra peer còn sống khi connection ít traffic hoặc network path bị đứt.
- **Idle timeout**: thời gian proxy/load balancer cho phép connection không có hoạt động.
- **Maximum connection age**: giới hạn tuổi connection nếu proxy/server hỗ trợ.
- **Connection draining**: cho connection cũ kết thúc có kiểm soát trước khi Pod dừng.
- **Graceful shutdown**: dừng nhận RPC mới, hoàn tất RPC đang chạy và flush dữ liệu trước khi process thoát.

Không đặt keepalive ping quá dày. Ping quá thường xuyên có thể làm tăng traffic điều khiển hoặc bị server/proxy từ chối theo policy. Tham số keepalive của client, server và proxy cần tương thích.

### Pod scale down và connection draining

Khi Kubernetes xóa Pod, EndpointSlice có thể cập nhật trạng thái endpoint để ngăn kết nối mới được gửi đến Pod đó. Tuy nhiên, TCP connection hiện có không tự chuyển sang Pod khác. Nếu Pod dừng ngay, client có thể nhận lỗi gRPC và phải kết nối lại.

Một quy trình shutdown an toàn:

1. Đánh dấu Pod không còn nhận traffic mới bằng readiness hoặc cơ chế drain.
2. Cập nhật endpoint để load balancer ngừng chọn Pod cho connection mới.
3. Cho proxy/client thời gian phát hiện endpoint thay đổi hoặc đóng connection cũ.
4. Server gửi GOAWAY hoặc thực hiện graceful shutdown nếu stack hỗ trợ.
5. Hoàn tất RPC đang chạy, flush batch và xử lý dữ liệu còn trong queue.
6. Chỉ kết thúc process sau thời gian drain đã cấu hình.

Kubernetes `terminationGracePeriodSeconds` cần đủ dài cho thời gian drain và shutdown. Một `preStop` hook có thể phối hợp với proxy hoặc ứng dụng để bắt đầu drain, nhưng không thay thế cơ chế graceful shutdown của gRPC server.

### Retry và duplicate khi connection đứt

Nếu connection đứt trong lúc Export RPC, client có thể không biết server đã xử lý request hay chưa. Retry có thể gửi lại cùng batch. Vì vậy, hệ thống cần chấp nhận khả năng at-least-once ở một số ranh giới và kiểm tra cách storage xử lý span ghi lặp.

Không retry vô hạn hoặc đồng loạt sau một outage. Dùng backoff, jitter, giới hạn thời gian và queue capacity. Theo dõi failed exports, retries, queue utilization và duplicate behavior.

## Triển khai nhiều Jaeger/Collector replica trên Kubernetes

Một Service ClusterIP thường dùng cho ingest endpoint đơn giản:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-ingest
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger-ingest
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

Service này cung cấp endpoint ổn định cho ứng dụng. Nó cân bằng connection đến các Pod phù hợp; với gRPC channel lâu dài, phân bố RPC có thể vẫn lệch. Nếu cần phân phối RPC, cân nhắc L7 gRPC proxy hoặc client-side balancing.

Deployment nhiều replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-ingest
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-ingest
  template:
    metadata:
      labels:
        app: jaeger-ingest
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:<pinned-version>
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          readinessProbe:
            tcpSocket:
              port: otlp-grpc
            periodSeconds: 5
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

Đây là khung minh họa, không phải manifest production hoàn chỉnh. Cần cấu hình Jaeger v2 pipeline, storage backend dùng chung, security, probes phù hợp, graceful shutdown và image version đã pin. TCP readiness chỉ xác nhận cổng mở; nó không chứng minh receiver, exporter và storage đều khỏe.

Nếu dùng Jaeger v2 binary tách role, triển khai ingest và query theo đúng cấu hình component của phiên bản. Không để mỗi replica ghi vào memory storage riêng nếu kỳ vọng Query Service thấy toàn bộ trace. Production thường cần backend storage dùng chung hoặc topology storage được hỗ trợ.

## Đo phân bố yêu cầu thực tế

Không thể đánh giá cân bằng tải chỉ bằng số Pod hoặc số connection. Hãy đo ít nhất bốn nhóm:

1. Số RPC/Export request trên mỗi Pod.
2. Số span và byte được nhận trên mỗi Pod.
3. CPU, memory, queue và exporter latency trên mỗi Pod.
4. Số lỗi, retry, refused/dropped spans và trạng thái health.

Một số Collector metrics thường hữu ích có thể bao gồm receiver accepted/refused spans, exporter sent/failed spans và request duration. Tên metric, label và availability thay đổi theo phiên bản Collector/Jaeger và telemetry configuration; kiểm tra endpoint metrics của binary thực tế trước khi viết dashboard.

### So sánh accepted spans giữa các Pod

Nếu metric receiver accepted spans có label `pod` và `receiver`, có thể dùng PromQL minh họa:

~~~promql
sum by (pod) (
  rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
)
~~~

Để so sánh tỷ lệ span của Pod cao nhất với mức trung bình:

~~~promql
max(
  sum by (pod) (
    rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
  )
)
/
avg(
  sum by (pod) (
    rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
  )
)
~~~

Đây là phép đo skew đơn giản. Nếu giá trị gần 1, phân bố span/giây giữa các Pod tương đối đều; giá trị cao cho thấy một Pod nhận nhiều span hơn trung bình. Không dùng tỷ lệ này một mình khi Pod mới khởi động, traffic rất thấp hoặc metric thiếu label.

### Đo byte và chi phí xử lý

Hai Pod có số span bằng nhau vẫn có thể tiêu thụ tài nguyên khác nhau nếu payload span khác kích thước hoặc độ phức tạp. Hãy so sánh:

- Bytes received/exported mỗi giây.
- Batch size trung bình và percentile.
- CPU usage và CPU throttling.
- Heap/RSS và GC CPU.
- Queue utilization và exporter latency.
- Số RPC đồng thời và thời gian xử lý.

Một Pod nhận ít span nhưng payload lớn có thể tốn CPU/memory hơn Pod nhận nhiều span nhỏ.

### Xác nhận gRPC connection pinning

Trong một thử nghiệm staging:

1. Chạy một client duy nhất với một channel gRPC.
2. Gửi tải ổn định trong vài phút qua Service ClusterIP.
3. Quan sát accepted spans/giây trên từng Collector Pod.
4. Lặp lại với nhiều client process độc lập.
5. Thử L7 gRPC proxy hoặc client-side round robin.
6. So sánh độ lệch, latency, CPU và số connection.

Nếu một client/channel chủ yếu gửi vào một Pod nhưng nhiều client phân phối rộng hơn, đó là dấu hiệu connection-level balancing đang chi phối kết quả.

## Chọn chiến lược theo workload

| Điều kiện | Chiến lược nên thử trước | Lưu ý |
| --- | --- | --- |
| Nhiều ứng dụng độc lập, tải gần đều | Kubernetes ClusterIP/L4 | Đo skew trước khi thêm proxy |
| Ít client nhưng mỗi client gửi tải lớn qua channel lâu dài | L7 gRPC proxy hoặc client-side round robin | Đo phân phối theo RPC/span, không theo connection |
| Client kiểm soát được danh sách endpoint và gRPC policy | Client-side round robin | DNS resolver và service config phải hoạt động đúng |
| Tail sampling cần đủ span của mỗi trace | Trace-ID-aware load balancing | Dùng gateway và consistent hashing |
| Backend có một Pod quá tải do payload lớn | L7/client-side balancing kết hợp giới hạn batch | Cân bằng byte và chi phí xử lý |
| Pod thường xuyên scale up/down | Graceful draining và resolver/health update | Tránh connection cũ ghim vào Pod sắp dừng |

Không có một chiến lược tối ưu cho mọi hệ thống. Chọn theo số client, thời lượng connection, yêu cầu trace affinity, năng lực backend và khả năng vận hành proxy.

## Chẩn đoán phân bố tải không đều

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Một Pod nhận phần lớn span | Ít gRPC connection lâu dài hoặc L4 pinning | So sánh connection count với accepted spans/giây |
| Thêm replica nhưng throughput không tăng | Connection cũ không chuyển, client chỉ dùng một endpoint hoặc storage là bottleneck | Kiểm tra RPC distribution, CPU và exporter latency |
| Nhiều Pod có connection nhưng chỉ một Pod có tải | Một connection mang phần lớn RPC | Đo RPC/byte trên từng Pod |
| L7 proxy phân phối đều nhưng latency tăng | Upstream pool, timeout hoặc proxy CPU là bottleneck | Xem proxy stats và upstream latency |
| Client round robin vẫn dồn tải | Resolver chỉ trả một địa chỉ, policy không áp dụng hoặc DNS cache cũ | Kiểm tra resolver result và gRPC channel state |
| Tail sampling thiếu span | Span cùng trace bị gửi đến nhiều backend | Kiểm tra trace-ID routing trước tail sampling |
| Pod mới không nhận traffic | Readiness fail, endpoint chưa cập nhật hoặc resolver cache cũ | Kiểm tra EndpointSlice, health và DNS |
| Pod cũ vẫn nhận RPC khi scale down | Connection HTTP/2 hiện hữu chưa drain | Kiểm tra GOAWAY, connection age và termination |
| Trace duplicate sau reconnect | Retry sau khi server đã xử lý nhưng response thất lạc | Đối chiếu trace/span ID và storage write semantics |
| Một Pod CPU cao dù span rate tương đương | Payload lớn, batch hoặc GC khác nhau | So sánh byte rate, batch size, heap và CPU profile |

## Quy trình triển khai và kiểm chứng

Một rollout có kiểm soát có thể thực hiện theo các bước:

1. Đo baseline: accepted spans, bytes, RPC count, latency và CPU trên từng Pod.
2. Xác nhận storage dùng chung và Query Service đọc đúng backend.
3. Triển khai nhiều replica với readiness/liveness và resource phù hợp.
4. Đưa ứng dụng qua Service hiện tại, đo skew khi dùng L4.
5. Nếu skew đáng kể, thử L7 gRPC proxy hoặc client-side round robin trong staging.
6. Nếu dùng tail sampling, đặt trace-ID routing trước processor tail sampling.
7. Kiểm tra TLS/HTTP2, health check, timeout, retry và graceful draining.
8. Tạo tải với một client lớn và nhiều client nhỏ để mô phỏng thực tế.
9. Scale up/down Pod trong khi traffic chạy; xác nhận không có khoảng mất dữ liệu ngoài mức chấp nhận.
10. So sánh latency, error rate, accepted/exported spans, queue và backend write trước/sau.

Ghi lại cấu hình resolver, load balancing policy, proxy version, replica count và kết quả đo để có thể lặp lại thử nghiệm.

## Thực hành tốt

- Phân biệt connection balancing với RPC balancing khi dùng gRPC/HTTP2.
- Không kỳ vọng L4 Service chuyển các RPC trên một connection lâu dài sang Pod khác.
- Đo accepted spans, byte rate và RPC latency theo từng Pod.
- Dùng L7 proxy hiểu gRPC hoặc client-side round robin khi số connection ít và tải bị pinning.
- Kiểm tra resolver, DNS cache và policy thực tế của SDK thay vì giả định round robin đã bật.
- Dùng trace-ID-aware routing khi processor cần xử lý đầy đủ một trace, đặc biệt tail sampling.
- Không dùng trace-ID routing như giải pháp cân bằng tải mặc định nếu không cần affinity.
- Bảo đảm HTTP/2/gRPC được hỗ trợ ở cả hai phía của proxy.
- Cấu hình keepalive, idle timeout, max connection age và connection draining có phối hợp.
- Cho Pod thời gian graceful shutdown để hoàn tất RPC và flush dữ liệu.
- Giới hạn retry, dùng backoff/jitter và theo dõi duplicate.
- Dùng storage dùng chung hoặc topology storage được hỗ trợ cho các Jaeger replica.
- Đánh giá CPU, memory, queue và storage latency cùng request distribution.
- Kiểm thử scale up/down, endpoint failure, proxy restart và network interruption trong staging.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector Contrib – Load balancing exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [gRPC – Load Balancing](https://grpc.io/docs/guides/custom-load-balancing/)
- [gRPC – Keepalive](https://grpc.io/docs/guides/keepalive/)
- [Kubernetes – Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes – Headless Services](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services)
- [Kubernetes – Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
