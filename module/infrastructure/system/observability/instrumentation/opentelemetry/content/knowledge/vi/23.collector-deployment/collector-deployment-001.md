# Mô hình gần ứng dụng (agent) và cổng tập trung (gateway)

OpenTelemetry Collector có thể được triển khai gần ứng dụng phát telemetry hoặc tập trung thành một lớp gateway dùng chung. Hai mô hình giải quyết các nhu cầu vận hành khác nhau. **Agent** nhận dữ liệu gần workload, giảm quãng đường từ ứng dụng tới Collector và có thể thu thập thông tin cục bộ. **Gateway** tiếp nhận telemetry từ nhiều agent hoặc ứng dụng, áp dụng chính sách tập trung rồi định tuyến tới backend.

Trong hệ thống Java/Spring Boot, cần phân biệt **OpenTelemetry Java Agent** với **OpenTelemetry Collector agent**. Java Agent là thư viện nạp vào JVM để tự động instrument framework và thư viện. Collector agent là một tiến trình Collector triển khai gần ứng dụng hoặc node để nhận, xử lý và chuyển tiếp telemetry. Một ứng dụng có thể dùng Java Agent để tạo spans/metrics/logs, sau đó gửi OTLP tới Collector agent; Collector agent có thể tiếp tục gửi dữ liệu tới gateway.

## Hai mô hình triển khai

### Agent gần ứng dụng

Collector agent được đặt gần workload, thường là một instance trên mỗi node (DaemonSet trong Kubernetes), một sidecar trong mỗi pod hoặc một tiến trình cục bộ trên máy chủ. Ứng dụng gửi OTLP tới endpoint gần nhất. Agent có thể làm các việc như giới hạn bộ nhớ, batch, bổ sung metadata node/pod, lọc dữ liệu đơn giản và chuyển tiếp tới gateway.

```mermaid
flowchart TB
    subgraph N1[Node A]
      A1[Spring Boot app A] --> C1[Collector agent A]
      A2[Spring Boot app B] --> C1
    end
    subgraph N2[Node B]
      B1[Spring Boot app C] --> C2[Collector agent B]
    end
    C1 --> G[Collector gateway]
    C2 --> G
    G --> T[Tracing backend]
    G --> M[Metrics backend]
    G --> L[Logs backend]
```

Agent giảm số kết nối trực tiếp từ ứng dụng tới gateway và có thể gom telemetry tại node. Nếu dùng sidecar, mỗi pod có Collector riêng và có thể giao tiếp qua `localhost`; nếu dùng DaemonSet, nhiều pod trên cùng node có thể gửi tới agent của node. Cách định tuyến tới DaemonSet cần được thiết kế để ứng dụng thực sự tới đúng node-local Collector, không chỉ tới một Service cân bằng tải ngẫu nhiên.

### Gateway tập trung

Gateway là một hoặc nhiều Collector instance được triển khai như một dịch vụ tập trung. Ứng dụng hoặc agent gửi OTLP tới gateway qua Service, load balancer hoặc endpoint nội bộ. Gateway thường chịu trách nhiệm xử lý chính sách chung, xác thực, lọc dữ liệu, tail sampling, định tuyến và export tới các backend.

```mermaid
flowchart TB
    A[Spring Boot app A] --> G1[Collector gateway]
    B[Spring Boot app B] --> G1
    C[Spring Boot app C] --> G2[Collector gateway]
    G1 --> T[Tracing backend]
    G1 --> M[Metrics backend]
    G1 --> L[Logs backend]
    G2 --> T
    G2 --> M
    G2 --> L
```

Gateway có thể mở rộng theo chiều ngang bằng nhiều replica. Tuy nhiên, các processor có state theo trace hoặc theo cửa sổ thời gian cần được cân nhắc khi cân bằng tải; không phải mọi pipeline đều có thể phân phối spans tùy ý giữa các replica.

## So sánh agent và gateway

| Tiêu chí | Agent gần ứng dụng | Gateway tập trung |
| --- | --- | --- |
| Vị trí | Cùng pod, cùng node hoặc gần workload. | Lớp dịch vụ Collector dùng chung. |
| Mục tiêu chính | Thu thập gần nguồn, giảm kết nối trực tiếp và xử lý cục bộ. | Quản lý chính sách chung, bảo mật, xử lý và định tuyến tập trung. |
| Metadata cục bộ | Dễ bổ sung thông tin node, pod, host và runtime tại nguồn. | Có thể nhận metadata từ agent hoặc phát hiện theo môi trường gateway; không tự biết mọi thông tin của workload nguồn. |
| Tài nguyên | Phân tán theo node/pod; sidecar có thể tăng overhead trên từng pod. | Tập trung; cần sizing và mở rộng theo tổng lưu lượng. |
| Quản trị | Có thể cần quản lý nhiều instance và phiên bản agent. | Ít điểm cấu hình hơn cho chính sách tập trung. |
| Cô lập lỗi | Lỗi một agent thường ảnh hưởng phạm vi node/pod tương ứng. | Gateway lỗi có thể ảnh hưởng nhiều ứng dụng nếu không có replica và cơ chế dự phòng. |
| Chính sách bảo mật | Có thể lọc dữ liệu nhạy cảm sớm trước khi rời node. | Có thể áp dụng chính sách chung và kiểm soát credential tới backend. |
| Processor stateful | Có thể dùng cho xử lý cục bộ, nhưng state có thể phân tán. | Phù hợp với xử lý tập trung nếu định tuyến giữ được affinity cần thiết. |

Không có một mô hình phù hợp cho mọi hệ thống. Agent phù hợp khi cần thu thập metadata cục bộ, giảm số kết nối từ ứng dụng hoặc có yêu cầu xử lý gần nguồn. Gateway phù hợp khi cần một điểm quản trị chính sách, xác thực và định tuyến chung. Nhiều hệ thống production kết hợp cả hai.

## Phân biệt Collector agent với Java Agent

Tên gọi “agent” dễ gây nhầm lẫn vì hai thành phần ở hai lớp khác nhau:

| Thành phần | Chạy ở đâu | Nhiệm vụ |
| --- | --- | --- |
| OpenTelemetry Java Agent | Được nạp trong JVM của ứng dụng qua `-javaagent`. | Instrument bytecode và framework để tạo telemetry. |
| OpenTelemetry Collector agent | Tiến trình riêng gần ứng dụng hoặc node. | Nhận OTLP, xử lý telemetry, bổ sung metadata và chuyển tiếp. |
| OpenTelemetry Collector gateway | Tiến trình riêng ở lớp tập trung. | Nhận telemetry từ nhiều nguồn, áp dụng chính sách chung và export tới backend. |

Ví dụ luồng đầy đủ:

```text
Spring Boot JVM
  └── OpenTelemetry Java Agent tạo spans/metrics/logs
        └── OTLP
             └── Collector agent trên node
                    └── OTLP
                         └── Collector gateway
                                └── Observability backends
```

Java Agent không thay thế Collector. Nó tạo telemetry trong tiến trình ứng dụng; Collector nhận và xử lý telemetry ở bên ngoài tiến trình đó.

## Khi nào chọn agent, gateway hoặc kết hợp?

| Nhu cầu | Mô hình gợi ý | Lý do |
| --- | --- | --- |
| Một dịch vụ nhỏ, ít workload, backend nội bộ | Gateway trực tiếp | Ít thành phần vận hành, đường đi đơn giản. |
| Nhiều pod trên Kubernetes, cần metadata node/pod | DaemonSet agent + gateway | Agent thu thập gần node, gateway xử lý tập trung. |
| Cần cách ly Collector theo từng ứng dụng | Sidecar agent + gateway | Mỗi pod có endpoint cục bộ và phạm vi lỗi nhỏ hơn. |
| Môi trường VM hoặc bare metal | Agent cục bộ + gateway | Agent có thể nhận OTLP từ các tiến trình trên host và bổ sung host metadata. |
| Cần tail sampling hoặc chính sách định tuyến chung | Gateway | Tập trung state và chính sách ở lớp xử lý chuyên dụng. |
| Không muốn vận hành lớp agent riêng | Gateway trực tiếp | Giảm số Collector instance, đổi lại ứng dụng phụ thuộc trực tiếp gateway. |

Nếu ứng dụng gửi trực tiếp tới gateway, cần đảm bảo gateway có đủ capacity và endpoint có tính sẵn sàng cao. Nếu dùng agent, cần quản lý cấu hình, tài nguyên và nâng cấp cho số lượng instance lớn hơn. Nếu kết hợp, xác định rõ agent làm gì và gateway làm gì để tránh lặp processor hoặc gửi dữ liệu trùng.

## Triển khai agent bằng DaemonSet hoặc sidecar

### DaemonSet

Trong Kubernetes, DaemonSet tạo một Collector agent trên mỗi node đủ điều kiện. Các pod ứng dụng có thể gửi OTLP tới endpoint node-local. DaemonSet phù hợp khi muốn thu thập host metrics, metadata node hoặc gom telemetry từ nhiều pod trên cùng node.

Điểm cần chú ý:

- Đảm bảo pod ứng dụng định tuyến tới agent trên đúng node.
- Cấu hình receiver chỉ lắng nghe trên interface cần thiết; không mở cổng rộng hơn phạm vi mạng nội bộ.
- Dùng Kubernetes Downward API hoặc processor phù hợp để bổ sung metadata pod/node.
- Cấp CPU/memory request và limit cho agent; sizing theo tổng tải của node.
- Tránh Service cân bằng tải gửi request tới agent ở node khác nếu mục tiêu là node-local.

### Sidecar

Sidecar chạy trong cùng pod với ứng dụng. Ứng dụng có thể gửi OTLP tới `localhost:4317` hoặc cổng đã cấu hình. Mô hình này đơn giản hóa kết nối cục bộ và cô lập queue theo pod, nhưng mỗi replica ứng dụng có thêm một Collector, làm tăng tổng mức sử dụng tài nguyên và số instance cần nâng cấp.

Sidecar phù hợp khi cần cấu hình khác nhau theo workload hoặc muốn cô lập telemetry theo pod. Không nên dùng sidecar mặc định cho mọi workload nếu số lượng pod rất lớn và cấu hình của chúng gần như giống nhau; DaemonSet có thể tiết kiệm tài nguyên hơn.

## Cấu hình Collector agent gửi tới gateway

Ví dụ cấu hình agent nhận OTLP từ ứng dụng trên cùng node/pod, giới hạn bộ nhớ và chuyển tiếp ba tín hiệu tới gateway:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
    spike_limit_mib: 100
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/gateway:
    endpoint: otel-gateway.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
```

`insecure: true` chỉ minh họa cho mạng thử nghiệm tin cậy. Production nên dùng TLS và xác thực phù hợp giữa agent và gateway. Giá trị bộ nhớ cần điều chỉnh theo giới hạn container hoặc node; không sao chép 400 MiB/100 MiB nếu ngân sách thực tế khác.

Trong mô hình sidecar, receiver có thể bind loopback hoặc interface trong pod theo cách ứng dụng kết nối. Trong mô hình DaemonSet, endpoint node-local phải được thiết kế rõ, chẳng hạn dùng host networking/host port hoặc một cơ chế định tuyến node-local đã được kiểm chứng. Không mặc định `0.0.0.0` là cấu hình an toàn cho mọi môi trường.

## Cấu hình gateway nhận từ agent và export tới backend

Gateway có thể nhận OTLP từ các agent qua một Service nội bộ và gửi từng signal tới backend tương ứng:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  batch:
    send_batch_size: 2048
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
```

Đây là ví dụ mô hình đơn giản để minh họa vai trò gateway. Trong production, bổ sung TLS, authentication, retry, sending queue, telemetry nội bộ và cấu hình exporter phù hợp với backend. Nếu backend dùng cùng endpoint cho nhiều tín hiệu, có thể dùng exporter tương ứng với giao thức và cách định tuyến của backend.

## Định tuyến và cân bằng tải gateway

Gateway có thể chạy nhiều replica sau Kubernetes Service hoặc load balancer. Với pipeline stateless như batch hoặc attributes, việc phân phối request tới nhiều replica thường đơn giản hơn. Nhưng một số processor cần nhìn thấy nhiều spans thuộc cùng một trace để ra quyết định chính xác.

Ví dụ, `tail_sampling` cần gom spans của một trace trong cùng một Collector instance trong khoảng thời gian quyết định. Nếu các spans của cùng trace bị chia ngẫu nhiên qua nhiều gateway replica, mỗi replica chỉ nhìn thấy một phần trace và quyết định sampling có thể sai.

Khi dùng processor stateful:

- Thiết kế trace affinity để spans cùng Trace ID đi tới cùng gateway instance.
- Dùng cơ chế load balancing theo Trace ID hoặc routing phù hợp với Collector deployment.
- Kiểm tra hành vi khi replica restart, scale hoặc thay đổi membership.
- Đánh giá thời gian giữ state và bộ nhớ cần thiết cho tail sampling/service graph.
- Không giả định một Kubernetes Service round-robin thông thường tự bảo đảm trace affinity.

Nếu gateway chỉ dùng processor stateless, có thể scale ngang đơn giản hơn. Hãy phân loại pipeline trước khi chọn chiến lược cân bằng tải.

## Bảo mật đường truyền agent-to-gateway

Agent và gateway thường chạy trong cùng cluster nhưng vẫn là các tiến trình độc lập qua mạng. Cần bảo vệ receiver và exporter:

- Dùng TLS hoặc mTLS để mã hóa và xác thực kết nối khi dữ liệu rời khỏi trust boundary.
- Dùng authentication extension hoặc cơ chế xác thực được hỗ trợ khi cần xác minh client.
- Giới hạn network policy để chỉ workload/agent được phép gửi tới receiver.
- Không expose OTLP receiver ra Internet nếu không có lớp bảo vệ thích hợp.
- Không ghi credential hoặc token vào file cấu hình công khai; dùng Kubernetes Secret hoặc secret manager.
- Lọc hoặc xóa dữ liệu nhạy cảm trước khi chuyển telemetry qua mạng rộng hơn.
- Phân quyền gateway tới backend theo nguyên tắc tối thiểu.

Trong ví dụ cấu hình, `tls.insecure: true` chỉ để minh họa mạng thử nghiệm. Khi bật TLS, cần mount CA/certificate/key đúng cách và kiểm tra hostname/SAN. Nếu dùng mTLS, cấu hình cả phía client exporter và server receiver theo chính sách xác thực.

## Tài nguyên, queue và độ tin cậy

Agent và gateway có đặc tính tải khác nhau. Agent thường nhận telemetry từ một nhóm workload gần nguồn; gateway nhận tổng tải từ nhiều agent. Do đó, sizing không nên dùng chung một bộ giới hạn.

**Agent:**

- Ước lượng số pod/ứng dụng gửi tới mỗi agent.
- Đặt memory limiter thấp hơn giới hạn container/node.
- Dùng batch và queue có giới hạn.
- Theo dõi dropped/refused telemetry, CPU, memory và export latency.
- Tránh processor stateful nặng nếu không cần thiết ở node.

**Gateway:**

- Ước lượng tổng spans, data points và log records trên toàn cluster.
- Tính bộ nhớ cho batch, exporter queue, tail sampling và connector.
- Scale replica theo throughput và queue pressure.
- Dùng persistent queue nếu yêu cầu chịu được restart và backend outage, đồng thời kiểm tra storage/capacity.
- Theo dõi tải theo từng signal và từng backend.

Queue trong bộ nhớ có thể mất dữ liệu khi tiến trình restart hoặc bị OOMKilled. Persistent queue tăng độ bền nhưng cần storage, giới hạn dung lượng và quy trình phục hồi. Không xem agent hoặc gateway tự động bảo đảm delivery exactly-once.

## Bổ sung metadata và Resource

Agent chạy gần workload có thể phát hiện metadata host, container, pod hoặc cluster. Việc bổ sung Resource cần được thiết kế để tránh ghi sai danh tính dịch vụ hoặc tạo nhiều giá trị không cần thiết.

Các thuộc tính thường hữu ích gồm `service.name`, `service.namespace`, `service.version`, `deployment.environment.name`, `k8s.namespace.name`, `k8s.pod.name` và `host.name`, tùy nguồn phát hiện và Semantic Conventions phiên bản đang dùng.

Không để gateway ghi đè `service.name` của mọi ứng dụng bằng tên chính gateway. Gateway nên giữ Resource của workload nguồn và chỉ bổ sung thông tin xử lý trung gian khi cần. Nếu gateway nhận nhiều nguồn, phải giữ khả năng phân biệt nguồn phát telemetry.

## Quan sát chính Collector

Collector cần được giám sát như một dịch vụ production. Theo dõi tối thiểu:

- Bộ nhớ, CPU, restart và OOM events.
- Số telemetry receiver chấp nhận/từ chối.
- Export request, export failure và latency.
- Queue size, capacity và dropped data.
- Số spans/data points/log records theo pipeline.
- Retry và lỗi kết nối tới gateway/backend.
- Số replica, phân phối tải và thời gian phục hồi sau sự cố.

Tên metric nội bộ có thể thay đổi theo Collector version/distribution. Hãy kiểm tra internal telemetry của binary đang chạy và xây dashboard theo metric thực tế, thay vì sao chép tên từ một phiên bản khác.

## Kiểm thử topology trước khi triển khai

Với Java/Spring Boot, có thể kiểm tra theo từng bước:

1. Khởi động ứng dụng với Java Agent hoặc SDK và cấu hình OTLP tới agent/gateway.
2. Xác nhận receiver của Collector nhận được traces, metrics và logs.
3. Nếu dùng agent, xác nhận exporter của agent chuyển dữ liệu tới gateway.
4. Xác nhận gateway nhận dữ liệu và export tới đúng backend.
5. Kiểm tra Resource giữ đúng `service.name`, version, namespace và environment.
6. Tạo tải tăng đột ngột để quan sát queue, memory limiter và dropped telemetry.
7. Tắt tạm gateway/backend để kiểm tra retry và khả năng phục hồi.
8. Scale gateway replica để xác minh phân phối tải và trace affinity với processor stateful.
9. Kiểm tra TLS/authentication và network policy từ workload thật.

Trong môi trường test, dùng debug exporter ở agent hoặc gateway để xác định dữ liệu mất ở chặng nào. Không bật debug output chi tiết lâu dài trong production vì có thể làm lộ payload hoặc attributes nhạy cảm.

## Lỗi triển khai thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Ứng dụng không kết nối được agent | Sai port, receiver bind không đúng interface hoặc sidecar chưa sẵn sàng. | Kiểm tra endpoint, readiness và network trong pod/node. |
| Pod gửi tới agent ở node khác | Dùng Service cân bằng tải chung cho DaemonSet. | Dùng node-local routing đã kiểm chứng. |
| Agent nhận telemetry nhưng gateway không có | Sai endpoint exporter, DNS, TLS hoặc network policy. | Kiểm tra agent exporter và kết nối tới gateway. |
| Gateway nhận nhưng backend trống | Exporter backend lỗi hoặc pipeline đích chưa cấu hình. | Dùng debug exporter và kiểm tra gateway exporter/queue. |
| Tail sampling cho kết quả thiếu spans | Cùng trace bị phân tán qua nhiều gateway replica. | Định tuyến theo Trace ID để giữ affinity. |
| Gateway bị OOMKilled | Sizing thấp, queue/tail sampling state lớn hoặc tổng tải vượt capacity. | Đo memory, giảm state, điều chỉnh queue và scale replica. |
| Telemetry trùng | Cả agent và gateway cùng export tới backend hoặc nhiều nhánh fan-out lặp. | Xác định một điểm export cuối cho mỗi pipeline. |
| Resource bị gán sai service | Gateway ghi đè metadata nguồn hoặc agent detection không đúng. | Giữ Resource workload nguồn và kiểm tra processor Resource. |

## Nguyên tắc chọn mô hình

- Dùng gateway trực tiếp khi topology nhỏ và muốn giảm thành phần vận hành.
- Dùng agent khi cần thu thập gần workload, metadata node/pod hoặc cô lập phạm vi lỗi.
- Kết hợp DaemonSet/sidecar agent với gateway khi cần cân bằng giữa thu thập phân tán và chính sách tập trung.
- Phân biệt Collector agent với Java Agent: một bên xử lý telemetry bên ngoài JVM, một bên instrument trong JVM.
- Đặt memory limiter và batch phù hợp ở từng tầng; sizing agent và gateway riêng.
- Dùng trace affinity khi gateway chạy processor stateful như tail sampling.
- Bảo vệ OTLP receiver và đường agent-to-gateway bằng TLS/authentication/network policy.
- Theo dõi internal telemetry và kiểm thử outage, burst, scale, retry trước khi production.

Mô hình agent và gateway không loại trừ nhau. Agent đặt gần ứng dụng giúp nhận telemetry và metadata cục bộ, còn gateway cung cấp lớp xử lý, bảo mật và định tuyến tập trung. Với Java/Spring Boot, Java Agent hoặc SDK tạo telemetry; Collector agent có thể nhận OTLP tại node/pod rồi chuyển tiếp tới gateway; gateway export tới traces, metrics và logs backend. Hãy chọn topology theo quy mô, yêu cầu metadata, trạng thái processor, tài nguyên và ranh giới bảo mật, sau đó kiểm thử toàn bộ đường đi trước khi đưa vào vận hành.
