# Đặt OpenTelemetry Collector trước Jaeger theo mô hình sidecar, máy chủ hoặc gateway

OpenTelemetry Collector là lớp tiếp nhận và xử lý telemetry nằm giữa ứng dụng với backend quan sát. Với trace, ứng dụng dùng OpenTelemetry SDK để tạo span rồi gửi OTLP tới Collector. Collector có thể gom batch, giới hạn bộ nhớ, bổ sung metadata, lọc dữ liệu, áp dụng sampling và chuyển trace tới Jaeger. Jaeger v2 cũng được xây dựng trên nền OpenTelemetry Collector, vì vậy nó có thể đảm nhiệm pipeline tiếp nhận và lưu trữ ở phía backend; trong kiến trúc nhiều tầng, một Collector độc lập vẫn có thể đứng trước Jaeger v2 để xử lý telemetry gần ứng dụng hoặc tại gateway.

Vị trí đặt Collector ảnh hưởng trực tiếp tới độ trễ gửi trace, phạm vi lỗi, khả năng mở rộng, cách bổ sung metadata Kubernetes và chính sách sampling. Ba mô hình thường gặp là sidecar, Collector chạy trên máy chủ hoặc node, và gateway tập trung. Có thể kết hợp chúng thành kiến trúc nhiều tầng khi hệ thống có nhiều dịch vụ hoặc yêu cầu vận hành cao.

## 1. Vai trò của Collector trong đường đi của trace

Một ứng dụng instrument bằng OpenTelemetry SDK tạo trace gồm các span có trace ID, span ID, quan hệ cha-con, thời gian, trạng thái và thuộc tính. SDK gửi các span theo OTLP qua gRPC hoặc HTTP. Collector tiếp nhận dữ liệu, chạy qua pipeline gồm receiver, processor và exporter, sau đó chuyển trace tới Jaeger v2 hoặc một backend tương thích.

| Thành phần | Trách nhiệm |
|---|---|
| Ứng dụng và OpenTelemetry SDK | Tạo span, gắn Resource và thuộc tính, quyết định head sampling nếu được cấu hình, export OTLP |
| Receiver | Nhận OTLP qua endpoint và giao thức được bật |
| Processor | Giới hạn bộ nhớ, bổ sung metadata, chuẩn hóa thuộc tính, lọc, sampling và batch |
| Exporter | Gửi trace tới Collector tầng tiếp theo hoặc backend Jaeger v2 |
| Jaeger v2 | Tiếp nhận trace, chạy pipeline backend, lưu trữ và cung cấp khả năng truy vấn, trực quan hóa |

Một pipeline Collector cơ bản có dạng:

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] -->|"OTLP"| B["Receiver"]
    B --> C["Processors<br/>memory limiter, attributes,<br/>filter, sampling, batch"]
    C --> D["Exporter"]
    D --> E["Jaeger v2<br/>OTLP receiver và storage pipeline"]
    E --> F["Trace storage"]
    F --> G["Jaeger Query / UI"]
```

Collector có thể chạy trong cùng pod với ứng dụng, trên node hoặc máy chủ riêng, hay trong một cụm gateway. Đường đi của dữ liệu có thể gồm nhiều Collector: một lớp gần ứng dụng chịu trách nhiệm nhận và đệm dữ liệu, lớp gateway thực hiện xử lý tập trung, còn Jaeger v2 nhận trace cuối cùng và lưu trữ.

Cần phân biệt Jaeger v2 với một Jaeger Agent độc lập theo kiến trúc cũ. Jaeger v2 là một bản phân phối dựa trên OpenTelemetry Collector, có thể cấu hình receiver, processor, exporter và storage để hoạt động như backend Jaeger. Khi triển khai Collector riêng phía trước, ứng dụng gửi tới Collector đó; Collector export OTLP đến receiver của Jaeger v2. Không bắt buộc mọi hệ thống phải có hai tầng Collector: có thể để ứng dụng gửi thẳng tới Jaeger v2 nếu yêu cầu xử lý tại biên không đáng kể.

## 2. Mô hình sidecar: Collector đi cùng từng ứng dụng

Sidecar là một tiến trình hoặc container Collector được triển khai cùng pod hoặc workload với ứng dụng. Trong Kubernetes, sidecar và container ứng dụng dùng chung network namespace của pod, nên ứng dụng thường gửi OTLP tới địa chỉ loopback của pod. Collector sidecar sau đó chuyển trace tới Jaeger v2 hoặc gateway trung tâm.

```mermaid
flowchart TB
    subgraph P1["Pod checkout"]
      A1["Ứng dụng checkout"] -->|"OTLP localhost"| C1["Collector sidecar"]
    end
    subgraph P2["Pod payment"]
      A2["Ứng dụng payment"] -->|"OTLP localhost"| C2["Collector sidecar"]
    end
    C1 --> G["Gateway Collector"]
    C2 --> G
    G --> J["Jaeger v2"]
```

### Khi nào nên dùng?

Sidecar phù hợp khi mỗi workload cần cấu hình xử lý riêng, cần tách biệt dữ liệu theo dịch vụ hoặc muốn ứng dụng chỉ giao tiếp với một endpoint cục bộ. Nó cũng hữu ích khi cần bổ sung metadata gần pod, áp dụng giới hạn hoặc lọc riêng cho từng ứng dụng, hoặc muốn giảm phụ thuộc trực tiếp của ứng dụng vào gateway.

### Ưu điểm

- **Cô lập theo workload:** sự cố hoặc cấu hình sai ở sidecar thường ảnh hưởng tới pod tương ứng thay vì toàn bộ cluster.
- **Độ trễ mạng thấp:** ứng dụng gửi OTLP qua loopback trong cùng pod.
- **Cấu hình gần nguồn:** sidecar có thể áp dụng processor hoặc chính sách riêng cho từng nhóm ứng dụng.
- **Giảm kết nối trực tiếp tới gateway:** mỗi ứng dụng chỉ cần biết endpoint cục bộ; sidecar quản lý việc chuyển tiếp.
- **Có thể kiểm soát lưu lượng theo workload:** giới hạn bộ nhớ, batch và lọc được đặt gần nơi phát trace.

### Hạn chế và lưu ý

Mỗi pod có thêm một container, tiêu thụ CPU, bộ nhớ và tài nguyên lập lịch. Khi số lượng pod tăng nhanh, số Collector instance cũng tăng theo; việc nâng cấp, cấu hình và theo dõi hàng nghìn sidecar có thể tạo gánh nặng vận hành. Sidecar thường chỉ nhìn thấy một phần trace phân tán, vì các span của cùng request có thể được tạo ở nhiều pod. Do đó, không nên đặt tail sampling cần quan sát toàn bộ trace tại từng sidecar độc lập.

Ứng dụng và sidecar cần có lifecycle, readiness và tài nguyên phù hợp. Nếu sidecar khởi động chậm hoặc bị OOM, ứng dụng có thể không gửi được trace qua endpoint cục bộ. Cần cấu hình giới hạn CPU/memory, memory limiter, batch, retry và hàng đợi gửi phù hợp. Hàng đợi chỉ có thể hấp thụ gián đoạn ngắn; nó không thay thế storage bền vững nếu cần giữ dữ liệu qua lần restart hoặc node failure.

Nếu dùng sidecar để bổ sung Kubernetes metadata, cần hiểu rằng container sidecar chia sẻ network namespace với ứng dụng nhưng không tự động biết mọi thuộc tính pod. Có thể truyền pod name/UID bằng Downward API hoặc để Collector liên kết dữ liệu với Kubernetes API qua processor `k8sattributes`. Phải cấp RBAC tối thiểu cần thiết và xác minh processor có thể nhận diện đúng pod.

## 3. Mô hình Collector trên máy chủ hoặc node

Trong mô hình máy chủ, Collector chạy như một dịch vụ riêng trên VM, máy vật lý hoặc node Kubernetes. Ứng dụng gửi OTLP tới Collector gần nó trong mạng. Trên Kubernetes, cách triển khai phổ biến là DaemonSet để chạy một Collector trên mỗi node; trên VM, Collector có thể chạy dưới dạng system service hoặc container được quản lý bởi nền tảng.

```mermaid
flowchart TB
    subgraph N1["Node A"]
      A1["Pod / service A"] --> H1["Node Collector"]
      A2["Pod / service B"] --> H1
    end
    subgraph N2["Node B"]
      A3["Pod / service C"] --> H2["Node Collector"]
    end
    H1 --> G["Gateway Collector"]
    H2 --> G
    G --> J["Jaeger v2"]
```

Mô hình này gom telemetry của nhiều ứng dụng trên cùng node, giảm số Collector instance so với sidecar và tránh việc mỗi pod phải quản lý một tiến trình Collector riêng. Nó phù hợp với cluster có nhiều workload, nơi muốn xử lý batch và giới hạn tài nguyên tại node trước khi gửi tới gateway.

### Ưu điểm

- **Ít instance hơn sidecar:** số Collector thường tỷ lệ với số node thay vì số pod.
- **Tận dụng tài nguyên node:** nhiều ứng dụng dùng chung Collector, giúp giảm overhead container.
- **Điểm tiếp nhận gần workload:** lưu lượng telemetry không cần đi thẳng tới gateway ở xa.
- **Có thể bổ sung metadata node và pod:** Collector có thể kết hợp metadata runtime hoặc Kubernetes API.
- **Quản lý cấu hình theo nhóm node:** triển khai DaemonSet hoặc service manager giúp cập nhật đồng bộ.

### Hạn chế và lưu ý

Collector trên node là điểm dùng chung của các workload trên node đó. Nếu tiến trình dừng hoặc node mất kết nối, nhiều ứng dụng có thể đồng thời mất khả năng gửi trace. Cần giám sát tài nguyên, readiness, queue, lỗi export và tỷ lệ drop; đồng thời tránh để một workload chiếm toàn bộ năng lực Collector.

Việc định tuyến ứng dụng tới Collector đúng node phải được cấu hình rõ. Trên Kubernetes, có thể dùng địa chỉ node thông qua Downward API hoặc một cơ chế khám phá endpoint phù hợp. Cần cân nhắc network policy, host port và quyền truy cập. Không nên giả định loopback của container ứng dụng sẽ trỏ tới Collector chạy ở container hoặc tiến trình khác trên cùng node: loopback chỉ dùng chung khi các tiến trình ở cùng network namespace. Nếu không dùng chung network namespace, ứng dụng phải gửi tới địa chỉ node hoặc Service thích hợp.

Với processor `k8sattributes`, Collector dạng DaemonSet thường có lợi thế khi biết địa chỉ nguồn từ node gần workload. Tuy nhiên, NAT, service mesh, proxy hoặc CNI có thể làm thay đổi địa chỉ nguồn; hãy cấu hình association dựa trên pod UID hoặc metadata đáng tin cậy khi cần. Không cấp quyền đọc toàn bộ cluster nếu Collector chỉ cần một phạm vi namespace hẹp.

Collector node thường xử lý batch, memory limiter và chuyển tiếp. Nếu cần tail sampling theo toàn bộ trace, hãy chuyển dữ liệu lên một tầng gateway có cơ chế định tuyến tất cả span cùng trace tới cùng sampler. Collector node đơn lẻ thường chỉ nhận được các span được tạo trên node đó, nên không đủ dữ liệu để đưa ra quyết định chính xác cho trace đi qua nhiều node.

## 4. Mô hình gateway tập trung

Gateway là một hoặc nhiều Collector chạy như dịch vụ tập trung. Ứng dụng, sidecar hoặc node Collector gửi OTLP tới gateway qua Kubernetes Service, load balancer hoặc endpoint mạng riêng. Gateway thường đảm nhiệm các chính sách dùng chung như xác thực, TLS, chuẩn hóa thuộc tính, lọc, sampling, batch, giới hạn lưu lượng và định tuyến tới Jaeger v2.

```mermaid
flowchart TB
    A["Ứng dụng và node Collector"] --> S["Service / Load balancer"]
    S --> G1["Gateway Collector 1"]
    S --> G2["Gateway Collector 2"]
    G1 --> J["Jaeger v2"]
    G2 --> J
    J --> DB["Trace storage"]
```

### Khi nào nên dùng?

Gateway phù hợp khi có nhiều dịch vụ cần cùng chính sách telemetry, cần điểm kiểm soát tập trung hoặc muốn tách quyền gửi OTLP của ứng dụng khỏi quyền truy cập backend. Nó cũng là vị trí thích hợp để áp dụng tail sampling khi có thể bảo đảm toàn bộ span của một trace được xử lý cùng nhau.

### Ưu điểm

- **Chính sách tập trung:** chuẩn hóa Resource attributes, filter, sampling và batch được quản lý tại một lớp.
- **Kiểm soát truy cập:** có thể kết thúc TLS, xác thực client, giới hạn tenant và kiểm soát nguồn gửi.
- **Mở rộng độc lập:** tăng số gateway khi lưu lượng trace tăng mà không phải thay đổi từng ứng dụng.
- **Tách backend khỏi ứng dụng:** ứng dụng không cần biết địa chỉ hoặc chi tiết lưu trữ của Jaeger.
- **Dễ quan sát luồng telemetry:** metric và log của gateway cho biết tỷ lệ nhận, export, retry, queue và drop.

### Hạn chế và lưu ý

Gateway tập trung trở thành một tầng quan trọng của đường đi dữ liệu. Nếu quá tải hoặc không khả dụng, trace từ nhiều dịch vụ có thể bị chậm hoặc mất. Cần triển khai nhiều replica, phân bổ tài nguyên, readiness/liveness phù hợp, autoscaling theo lưu lượng và kiểm soát queue. Không để một Service load balance ngẫu nhiên làm vỡ yêu cầu định tuyến của tail sampling.

Gateway thường nhận lưu lượng từ nhiều workload nên phải xử lý xác thực, TLS, multi-tenancy và giới hạn kích thước request. Không tin tưởng mù quáng vào Resource attributes do client tự gửi nếu các thuộc tính đó được dùng cho phân quyền, định tuyến hoặc tính phí. Khi cần xác minh danh tính workload, dùng mTLS, token hoặc cơ chế xác thực của môi trường triển khai rồi ánh xạ danh tính đã xác thực thành metadata đáng tin cậy.

Nếu gateway nhận trace từ nhiều cluster hoặc môi trường, hãy giữ `service.name`, `service.version` và `deployment.environment.name` nhất quán. Bổ sung thuộc tính cluster hoặc region để phân biệt nguồn phát. Tránh ghi đè danh tính dịch vụ ở gateway bằng một giá trị chung cho tất cả client.

## 5. Kết hợp nhiều tầng: sidecar hoặc node Collector cùng gateway

Trong hệ thống lớn, mô hình lai thường cân bằng được khả năng tiếp nhận gần ứng dụng với chính sách tập trung. Sidecar hoặc node Collector nhận OTLP tại biên, giới hạn bộ nhớ và batch; gateway áp dụng các chính sách cần nhìn thấy dữ liệu từ nhiều workload rồi chuyển trace đến Jaeger v2.

```mermaid
flowchart LR
    A["Ứng dụng"] --> B["Sidecar / Node Collector"]
    B --> C["Gateway Collector pool"]
    C --> D["Jaeger v2 OTLP receiver"]
    D --> E["Storage"]
    E --> F["Jaeger Query / UI"]
```

Không phải mọi hệ thống đều cần đủ ba tầng. Một cluster nhỏ có thể để ứng dụng gửi thẳng tới gateway. Cluster lớn có thể chọn DaemonSet ở node để giảm số instance. Sidecar phù hợp khi cần chính sách riêng cho workload hoặc network isolation. Gateway cần thiết khi muốn quản lý tập trung hoặc thực hiện tail sampling. Mỗi tầng bổ sung thêm một chặng mạng, tài nguyên, cấu hình và điểm cần giám sát; chỉ thêm tầng khi nó giải quyết một yêu cầu cụ thể.

### Bảng so sánh

| Tiêu chí | Sidecar | Collector máy chủ/node | Gateway |
|---|---|---|---|
| Phạm vi ảnh hưởng khi lỗi | Thường một pod | Các workload trên node | Nhiều workload hoặc cluster |
| Số instance | Gần bằng số pod | Gần bằng số node/server | Theo số replica gateway |
| Độ gần ứng dụng | Rất gần, thường loopback | Gần trong mạng node | Qua mạng tới endpoint tập trung |
| Cô lập cấu hình | Cao theo workload | Theo node hoặc nhóm workload | Chính sách tập trung |
| Metadata Kubernetes | Có thể lấy theo pod | Có thể lấy theo node và pod | Cần association hoặc metadata được chuyển tiếp |
| Tail sampling toàn trace | Không phù hợp nếu chỉ thấy một phần trace | Không phù hợp nếu trace đi qua nhiều node | Phù hợp nếu định tuyến đúng toàn bộ trace |
| Chi phí vận hành | Nhiều container và cấu hình | Ít instance hơn sidecar | Quản lý HA, bảo mật và mở rộng |
| Trường hợp phù hợp | Workload cần cách ly hoặc xử lý riêng | Cluster nhiều pod, muốn gom theo node | Chính sách tập trung, sampling, bảo mật |

## 6. Cấu hình OTLP từ Collector tới Jaeger v2

Ví dụ sau minh họa một Collector gateway độc lập nhận OTLP từ các ứng dụng hoặc node Collector, sau đó export OTLP tới Jaeger v2. Đây là cấu hình của Collector đứng trước backend; Jaeger v2 phải được cấu hình receiver OTLP và pipeline trace tương ứng.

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
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

Trong ví dụ, gateway lắng nghe OTLP gRPC và HTTP. Exporter dùng OTLP gRPC tới Service nội bộ của Jaeger v2. `tls.insecure: true` chỉ phù hợp với môi trường thử nghiệm hoặc mạng nội bộ đã được kiểm soát; production nên cấu hình TLS và xác thực theo chính sách của tổ chức. Tên Service, namespace, cổng và giao thức phải khớp với cấu hình receiver thực tế của Jaeger v2.

Nếu muốn ứng dụng gửi thẳng tới gateway, cấu hình endpoint OTLP của SDK trỏ tới Service gateway. Nếu dùng sidecar, SDK trỏ tới địa chỉ cục bộ trong pod và sidecar export tới gateway. Nếu dùng DaemonSet, ứng dụng cần endpoint của Collector trên node; cách phân giải địa chỉ phải phù hợp với network namespace và chính sách mạng của cluster.

Không sao chép cấu hình minh họa vào production mà chưa kiểm tra component có trong bản build Collector đang dùng. Jaeger v2 là một distribution Collector với tập component và cấu hình riêng theo bản phát hành; Collector upstream hoặc contrib cũng có thể đóng gói component khác nhau. Hãy xác nhận receiver, processor, exporter, extension và storage backend có mặt trong binary hoặc image triển khai.

## 7. Sampling và định tuyến trace giữa các Collector

Sampling có thể thực hiện ở SDK hoặc Collector. Head sampling ở SDK quyết định giữ hay loại span ngay khi bắt đầu trace. Nó giảm lưu lượng ngay tại nguồn nhưng không thể dựa trên kết quả cuối cùng của request nếu kết quả đó chưa xảy ra. Khi SDK loại trace, Collector và Jaeger không thể khôi phục các span đã không được gửi.

Tail sampling đợi các span của trace đến rồi quyết định giữ hay loại dựa trên thông tin như trạng thái lỗi, độ trễ hoặc thuộc tính. Vì quyết định cần nhìn thấy các span liên quan, mọi span của cùng trace phải tới đúng một Collector thực hiện quyết định. Nếu load balancer phân phối các span cùng trace sang nhiều gateway độc lập, mỗi gateway chỉ thấy một phần trace và có thể đưa ra quyết định sai.

Một kiến trúc tail sampling thường dùng lớp gateway có định tuyến theo trace ID, thường thông qua một lớp load balancing exporter hoặc cơ chế routing tương đương, để đưa toàn bộ span của trace tới cùng sampler. Cần tính toán thời gian chờ, số trace đồng thời, bộ nhớ, queue và lưu lượng đột biến. Tăng số gateway không tự động bảo đảm tính đúng đắn nếu việc phân phối span không giữ affinity theo trace ID.

```mermaid
flowchart LR
    A["Node / sidecar Collectors"] --> R["Routing theo trace ID"]
    R --> G1["Gateway sampler A"]
    R --> G2["Gateway sampler B"]
    G1 --> J["Jaeger v2"]
    G2 --> J
```

Không nên tail sample độc lập ở từng sidecar hoặc node khi trace có thể đi qua nhiều pod hoặc node. Tầng gần ứng dụng có thể thực hiện head sampling, filter an toàn hoặc giới hạn lưu lượng; quyết định tail sampling toàn trace nên đặt ở tầng có đủ dữ liệu và định tuyến nhất quán. Cần kiểm tra chính sách sampling khi rollout để tránh thay đổi tỷ lệ giữ trace ngoài dự kiến.

## 8. Độ tin cậy, bảo mật và giới hạn tài nguyên

Mỗi Collector cần giới hạn tài nguyên và có cơ chế xử lý khi backend tạm thời không sẵn sàng. Processor `memory_limiter` giúp tránh để dữ liệu telemetry làm cạn bộ nhớ; processor `batch` giảm số lần export và cải thiện hiệu suất. Exporter có thể dùng retry và sending queue để hấp thụ gián đoạn ngắn. Nếu cần chịu được restart hoặc gián đoạn dài, cần cân nhắc hàng đợi bền vững dựa trên storage extension được hỗ trợ, dung lượng đĩa và chính sách phục hồi.

Một queue đầy có thể khiến dữ liệu mới bị drop. Tăng queue quá lớn mà không tính bộ nhớ hoặc đĩa chỉ trì hoãn sự cố và có thể khiến Collector hết tài nguyên. Cần theo dõi số span nhận, số span export thành công, lỗi export, queue size, số lần retry, số span bị drop, CPU, memory và filesystem. Đặt cảnh báo theo xu hướng queue tăng kéo dài hoặc tỷ lệ export lỗi, thay vì chỉ theo trạng thái process còn sống.

Về bảo mật:

- Chỉ mở cổng OTLP cho các workload cần gửi dữ liệu; dùng NetworkPolicy hoặc firewall để giới hạn nguồn.
- Dùng TLS hoặc mTLS khi telemetry đi qua mạng không tin cậy hoặc ranh giới cluster.
- Xác thực client khi gateway nhận dữ liệu từ nhiều nhóm hoặc tenant.
- Không coi `service.name` hay `deployment.environment.name` do client gửi là bằng chứng xác thực danh tính.
- Lọc hoặc xóa token, cookie, thông tin cá nhân và dữ liệu nhạy cảm trước khi export tới storage.
- Giới hạn quyền RBAC của Collector khi cần đọc metadata Kubernetes.
- Bảo vệ endpoint health, metrics và debug của Collector; không công khai chúng ra Internet.

Collector cũng cần kiểm soát cardinality. Thuộc tính như user ID, request ID hoặc URL có ID động có thể làm tăng kích thước trace và áp lực storage. Bổ sung metadata chỉ khi nó hỗ trợ điều tra và có miền giá trị hợp lý. Dùng Resource attributes cho thông tin nhận diện ổn định, Span attributes cho ngữ cảnh thao tác, và tránh sao chép cùng một trường vào mọi span khi không cần thiết.

## 9. Triển khai trên Kubernetes và kiểm tra đường đi dữ liệu

Khi triển khai Collector trên Kubernetes, cần xác định rõ mỗi tầng chạy dưới dạng sidecar, DaemonSet hay Deployment gateway. Sidecar đi cùng pod ứng dụng; DaemonSet chạy một instance trên mỗi node; gateway thường chạy nhiều replica sau một Service. Jaeger v2 có thể chạy dưới dạng backend riêng, nhận OTLP từ gateway và quản lý storage/query theo cấu hình của nó.

Một số điểm cần kiểm tra:

1. **Endpoint và port:** SDK trỏ đúng OTLP gRPC hoặc HTTP receiver; Service targetPort khớp containerPort và receiver bind trên interface có thể nhận kết nối.
2. **Network policy:** pod ứng dụng được phép gửi tới sidecar, node Collector hoặc gateway; gateway được phép gửi tới Jaeger v2.
3. **Resource attributes:** `service.name`, `service.version`, `deployment.environment.name` được thiết lập từ nguồn đáng tin cậy và nhất quán.
4. **Kubernetes metadata:** `k8sattributes` liên kết đúng pod; RBAC và association được cấu hình phù hợp.
5. **Readiness và tài nguyên:** Collector chỉ nhận traffic khi sẵn sàng; CPU, memory và queue được cấp theo tải thực tế.
6. **Bảo mật:** TLS, xác thực, secret và quyền truy cập được cấu hình cho từng chặng mạng.
7. **Jaeger v2 backend:** receiver OTLP hoạt động, pipeline trace được bật, exporter storage hoạt động và backend có dung lượng phù hợp.

Có thể kiểm tra lần lượt từ ứng dụng tới backend. Trước hết xác nhận SDK tạo span và export tới endpoint đã cấu hình. Tiếp theo kiểm tra metric/log của Collector nhận dữ liệu; sau đó kiểm tra processor có lọc hoặc sampling span hay không; cuối cùng xác minh exporter chuyển trace tới receiver Jaeger v2 và storage lưu thành công. Nếu trace không xuất hiện trong UI, tìm theo service và khoảng thời gian trước, rồi kiểm tra chi tiết span và log của từng tầng.

Không dùng một phép thử duy nhất để kết luận toàn bộ pipeline khỏe. Collector có thể nhận span nhưng export lỗi; gateway có thể export thành công nhưng Jaeger v2 không ghi được storage; Jaeger có thể lưu trace nhưng UI truy vấn sai khoảng thời gian hoặc backend index chưa sẵn sàng. Mỗi chặng cần có metric và log riêng để khoanh vùng.

## 10. Chọn mô hình theo yêu cầu hệ thống

Có thể bắt đầu với gateway tập trung cho hệ thống nhỏ hoặc khi cần chính sách thống nhất. Khi số lượng pod lớn và lưu lượng OTLP tới gateway gây áp lực mạng, cân nhắc DaemonSet để gom batch tại node. Khi workload cần cách ly hoặc có chính sách riêng, cân nhắc sidecar. Khi cần tail sampling theo toàn trace, bố trí tầng gateway có định tuyến theo trace ID và đủ tài nguyên để chờ các span liên quan.

| Nhu cầu | Mô hình khởi đầu |
|---|---|
| Ít dịch vụ, vận hành đơn giản | Ứng dụng gửi trực tiếp tới Jaeger v2 hoặc một gateway |
| Nhiều pod trên nhiều node, muốn giảm overhead sidecar | Collector DaemonSet theo node, sau đó tới gateway hoặc Jaeger v2 |
| Workload cần cách ly và cấu hình xử lý riêng | Sidecar theo pod |
| Nhiều cluster hoặc nhiều nhóm dịch vụ cần chính sách chung | Gateway tập trung có TLS, xác thực và giới hạn tenant |
| Tail sampling dựa trên lỗi hoặc độ trễ toàn trace | Gateway sampler với routing nhất quán theo trace ID |
| Mạng không ổn định hoặc backend có thể gián đoạn | Collector gần nguồn với queue/retry phù hợp và cân nhắc queue bền vững |

Hãy đo lưu lượng span, kích thước batch, độ trễ export, tỷ lệ lỗi, queue và tài nguyên trước khi mở rộng topology. Thử nghiệm với tải đại diện, bao gồm lúc rollout, node mất kết nối và Jaeger v2 storage chậm. Xác nhận hệ thống có thể phục hồi sau gián đoạn và các trace quan trọng vẫn tới backend theo chính sách sampling.

Đặt OpenTelemetry Collector đúng vị trí giúp tách instrumentation khỏi cách triển khai backend, đồng thời tạo điểm kiểm soát cho xử lý và chuyển tiếp trace. Sidecar ưu tiên cô lập theo workload, Collector máy chủ hoặc node ưu tiên gom dữ liệu gần nguồn, còn gateway ưu tiên chính sách tập trung và tail sampling. Trong Jaeger v2, các tầng này kết nối qua OTLP tới pipeline tiếp nhận và lưu trữ; lựa chọn topology nên dựa trên phạm vi lỗi, lưu lượng, yêu cầu bảo mật, cách định tuyến trace và năng lực vận hành thực tế.
