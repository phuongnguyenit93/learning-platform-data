# Thuộc tính tiến trình, máy chủ, container và Kubernetes

OpenTelemetry gắn mỗi trace, metric và log record với một **Resource** để mô tả thực thể tạo ra telemetry. Trong ứng dụng Java/Spring Boot, Resource có thể nhận diện service, process Java, máy chủ, container và workload Kubernetes đang chạy ứng dụng. Các thuộc tính này giúp nhóm vận hành trả lời những câu hỏi như: request lỗi thuộc service instance nào, instance đó chạy trên pod nào, pod nằm ở node nào và phiên bản ứng dụng nào đang phát sinh dữ liệu.

Để telemetry có thể được lọc và liên kết nhất quán, cần chọn đúng resource attributes, tuân theo semantic conventions và hiểu nguồn cung cấp từng giá trị. Resource mô tả thực thể tương đối ổn định trong vòng đời của nó; thông tin thay đổi theo từng request thường thuộc span attributes hoặc log attributes.

## 1. Resource trong mô hình dữ liệu OpenTelemetry

Resource là tập thuộc tính mô tả nguồn tạo telemetry. SDK gắn Resource vào các dữ liệu được phát ra từ một thực thể, chẳng hạn một tiến trình của service đang chạy. Nhờ đó, nhiều span, metric data point và log record có thể dùng chung thông tin nhận diện.

Ví dụ, một instance của dịch vụ đặt hàng có thể có Resource như sau:

~~~text
service.name = "orders-service"
service.version = "2.4.1"
deployment.environment.name = "production"
process.pid = 184
process.runtime.name = "OpenJDK Runtime Environment"
host.name = "worker-node-07"
container.id = "8f2c..."
k8s.namespace.name = "commerce"
k8s.pod.name = "orders-service-7c8d9f6b5f-k2m8q"
~~~

Khi backend hiển thị một span lỗi, các thuộc tính này giúp xác định span đến từ service nào, phiên bản nào và workload nào. Resource thường được tạo hoặc phát hiện khi SDK khởi tạo; các giá trị của nó đại diện cho nguồn telemetry trong phạm vi vòng đời của resource đó.

### 1.1. Phân biệt Resource, span attributes và instrumentation scope

Ba khái niệm này bổ sung cho nhau nhưng có vai trò khác nhau:

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Resource attributes | Nhận diện thực thể phát telemetry | service name, process PID, pod UID |
| Span attributes | Mô tả một hoạt động cụ thể | HTTP method, route, order type, database operation |
| Instrumentation scope | Nhận diện thư viện hoặc thành phần instrumentation tạo telemetry | tên instrumentation library và phiên bản |

Ví dụ, tất cả span do tiến trình orders-service tạo ra có thể cùng Resource với `service.name` là `orders-service`. Mỗi span vẫn có route, status code hoặc loại nghiệp vụ riêng. Thư viện HTTP instrumentation tạo span có scope riêng, khác với Resource của service.

Không nên đưa request ID, user ID, order ID hoặc URL đầy đủ vào Resource. Những giá trị đó thay đổi liên tục và thuộc phạm vi từng request. Đặt chúng vào Resource làm sai ý nghĩa của resource identity và có thể khiến cardinality tăng mạnh.

## 2. Semantic conventions cho Resource attributes

Semantic conventions là các quy ước chuẩn của OpenTelemetry về tên, kiểu dữ liệu và ý nghĩa thuộc tính. Khi các service cùng dùng một convention, backend và công cụ phân tích có thể nhóm dữ liệu theo cùng một khái niệm thay vì phải đoán tên trường riêng của từng ứng dụng.

Một số nhóm resource attributes thường gặp:

| Nhóm | Thuộc tính tiêu biểu | Ý nghĩa |
|---|---|---|
| Service | `service.name`, `service.namespace`, `service.version`, `service.instance.id` | Nhận diện dịch vụ, nhóm dịch vụ, phiên bản và instance |
| Deployment | `deployment.environment.name` | Môi trường triển khai như staging hoặc production |
| Process | `process.pid`, `process.executable.name`, `process.runtime.name`, `process.runtime.version` | Nhận diện tiến trình và runtime |
| Host | `host.name`, `host.id`, `host.arch`, `host.type` | Nhận diện máy chủ hoặc môi trường máy chủ |
| Container | `container.id`, `container.name`, `container.image.name`, `container.image.tag` | Nhận diện container và image |
| Kubernetes | `k8s.cluster.name`, `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.node.name`, `k8s.deployment.name` | Nhận diện cluster và workload Kubernetes |

Tên và trạng thái của semantic conventions được quản lý theo phiên bản. Khi nâng cấp Java agent, SDK hoặc Collector, nhóm cần kiểm tra convention đang được phát ra, nhất là khi một thuộc tính chuyển từ trạng thái phát triển sang ổn định hoặc bị thay thế. Tránh tự đặt tên trùng với thuộc tính chuẩn nhưng mang ý nghĩa khác.

## 3. Thuộc tính của tiến trình Java

Process attributes mô tả tiến trình hệ điều hành đang chạy ứng dụng. Với Spring Boot, tiến trình đó thường là JVM chứa ứng dụng và các thư viện của nó.

Các thuộc tính có thể hữu ích gồm:

- `process.pid`: PID của tiến trình tại hệ điều hành.
- `process.executable.name`: tên executable dùng để khởi chạy.
- `process.executable.path`: đường dẫn executable nếu có thể phát hiện.
- `process.command` hoặc `process.command_line`: lệnh khởi chạy hoặc command line theo convention và khả năng phát hiện.
- `process.runtime.name`: tên runtime, ví dụ OpenJDK Runtime Environment.
- `process.runtime.version`: phiên bản runtime.
- `process.runtime.description`: mô tả runtime nếu có.

Process attributes giúp so sánh telemetry giữa các tiến trình, phát hiện instance chạy runtime cũ hoặc xác định một PID đang phát sinh lỗi. PID chỉ có ý nghĩa trong phạm vi host và thời điểm tiến trình tồn tại; PID có thể được tái sử dụng sau khi tiến trình kết thúc. Không dùng PID làm định danh duy nhất lâu dài cho service instance.

Một command line có thể chứa tham số cấu hình, đường dẫn hoặc thông tin nhạy cảm. Không bật thu thập command line một cách thiếu kiểm soát nếu ứng dụng truyền secret qua tham số dòng lệnh. Ưu tiên secret manager và biến môi trường được bảo vệ, đồng thời lọc dữ liệu trước khi export.

## 4. Thuộc tính của máy chủ

Host attributes mô tả máy hoặc môi trường hệ điều hành nơi tiến trình chạy. Các thuộc tính thường gặp:

- `host.name`: tên host.
- `host.id`: định danh host nếu môi trường cung cấp.
- `host.type`: loại máy hoặc môi trường máy chủ.
- `host.arch`: kiến trúc CPU.
- Các thuộc tính CPU bổ sung có thể mô tả family, model hoặc stepping nếu detector hỗ trợ.

Host identity hữu ích khi một service có nhiều replica chạy trên nhiều node. Khi điều tra độ trễ hoặc lỗi tập trung, nhóm có thể so sánh các instance trên cùng host với các instance ở host khác.

Trong môi trường ảo hóa và container, cần hiểu host detector đang nhìn thấy lớp máy nào. Tên host mà tiến trình nhìn thấy bên trong container có thể khác tên node Kubernetes; host attributes cũng không tự động thay thế Kubernetes node attributes. Không suy ra node từ hostname nếu chưa xác minh quy tắc của nền tảng.

Host identity có thể thay đổi theo cách cấp phát máy, image hoặc cấu hình hệ thống. Nên dùng thuộc tính đúng ngữ nghĩa và kiểm tra giá trị thực tế trong môi trường triển khai.

## 5. Thuộc tính của container

Container attributes mô tả môi trường container nơi ứng dụng chạy. Một số thuộc tính thường dùng:

- `container.id`: định danh container.
- `container.name`: tên container.
- `container.image.name`: tên image.
- `container.image.tag`: tag image nếu có.
- `container.runtime`: runtime container nếu được phát hiện.

Các thuộc tính này giúp phân biệt những instance cùng service nhưng chạy từ image hoặc runtime khác nhau. Ví dụ, khi một đợt rollout đưa image mới vào production, có thể so sánh tỷ lệ lỗi và latency giữa các nhóm container theo image.

Container ID thường thay đổi khi container được tạo lại. Container name cũng có thể được nền tảng sinh tự động. Vì vậy, không nên coi container identity là định danh ổn định của service. Hãy kết hợp service attributes, pod identity và thông tin triển khai để xác định đúng phạm vi.

Container detector có thể không truy cập được mọi metadata trong môi trường bị giới hạn quyền. Khi chạy trong container runtime khác nhau, cách phát hiện ID và image cũng có thể khác. Cần xác minh detector và quyền đọc metadata của nó thay vì giả định mọi thuộc tính đều có sẵn.

## 6. Thuộc tính Kubernetes

Kubernetes tổ chức workload theo cluster, namespace, node, pod và container. Resource attributes theo semantic conventions giúp nối telemetry của ứng dụng với metadata mà Kubernetes quản lý.

Các thuộc tính tiêu biểu:

| Đối tượng Kubernetes | Thuộc tính | Cách sử dụng |
|---|---|---|
| Cluster | `k8s.cluster.name` | Phân biệt môi trường hoặc cluster |
| Namespace | `k8s.namespace.name` | Nhóm workload theo namespace |
| Node | `k8s.node.name`, `k8s.node.uid` | Xác định node đang chạy pod |
| Pod | `k8s.pod.name`, `k8s.pod.uid` | Nhận diện pod cụ thể |
| Deployment | `k8s.deployment.name` | Nhóm các replica do deployment quản lý |
| ReplicaSet | `k8s.replicaset.name` | Theo dõi nhóm pod được ReplicaSet tạo |
| StatefulSet | `k8s.statefulset.name` | Nhận diện workload dạng stateful |
| DaemonSet | `k8s.daemonset.name` | Nhận diện workload chạy theo node |
| Container | `k8s.container.name` | Phân biệt container trong pod |

Tên pod có thể thay đổi sau rollout hoặc khi pod được tạo lại. UID của pod là định danh cho một lần tồn tại cụ thể. Deployment name thường ổn định hơn qua các lần rollout và hữu ích khi tổng hợp theo workload. Node name giúp xác định nơi pod được lập lịch, nhưng không phải định danh của service.

### 6.1. Nguồn metadata Kubernetes

Có hai cách phổ biến để gắn metadata Kubernetes vào telemetry:

1. **Từ ứng dụng hoặc agent:** ứng dụng nhận metadata qua Kubernetes Downward API hoặc detector phù hợp, rồi ánh xạ các giá trị thành resource attributes.
2. **Từ OpenTelemetry Collector:** processor Kubernetes attributes tra cứu metadata pod và bổ sung attributes vào telemetry khi nhận dữ liệu.

Cách thứ hai tập trung logic enrichment tại Collector, giúp ứng dụng ít phải biết cấu trúc Kubernetes. Tuy nhiên, Collector cần quyền đọc metadata Kubernetes và phải ghép telemetry với đúng pod.

### 6.2. Làm giàu resource bằng Kubernetes attributes processor

Ví dụ pipeline Collector:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.node.name
        - k8s.deployment.name
        - k8s.container.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection

  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
~~~

Cấu hình trên minh họa cách processor tìm pod theo UID đã có trong Resource; nếu không có UID, nguồn kết nối có thể được dùng làm phương án ghép khác. Processor cần được đóng gói trong bản phân phối Collector đang chạy và ServiceAccount phải có quyền đọc các đối tượng Kubernetes cần thiết. Tập quyền cụ thể phụ thuộc metadata được trích xuất và phiên bản component.

Ghép theo địa chỉ kết nối chỉ đáng tin cậy khi Collector nhìn thấy địa chỉ nguồn tương ứng với pod gửi telemetry. Nếu telemetry đi qua proxy, gateway hoặc load balancer, địa chỉ kết nối có thể là địa chỉ trung gian. Trong kiến trúc gateway, nên đưa pod UID vào Resource trước khi gửi đến gateway hoặc đặt một cơ chế association phù hợp. Tránh gắn metadata của pod sai vào telemetry.

Processor chỉ có thể làm giàu khi tìm được mối liên hệ đáng tin cậy giữa dữ liệu và pod. Nếu không ghép được, dữ liệu vẫn có thể đến backend nhưng thiếu thuộc tính Kubernetes.

## 7. Tạo Resource attributes trong Java/Spring Boot

Có thể đặt service identity và các thuộc tính triển khai bằng biến môi trường khi chạy Java agent:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Trong đó:

- `OTEL_SERVICE_NAME` đặt tên service.
- `service.namespace` nhóm service trong một miền nghiệp vụ hoặc tổ chức.
- `service.version` nhận diện phiên bản ứng dụng đang chạy.
- `deployment.environment.name` phân biệt production, staging hoặc development.
- Endpoint và protocol xác định nơi gửi telemetry và cách truyền dữ liệu.

Resource attributes là dữ liệu mô tả nguồn, nên các giá trị cần ổn định trong vòng đời process. Nếu dùng một giá trị như environment hoặc service version, nên quản lý qua cấu hình triển khai để mọi replica của cùng release nhất quán.

### 7.1. Cấp metadata pod bằng Downward API

Nếu ứng dụng cần biết pod UID để gắn vào Resource trước khi gửi telemetry, Kubernetes có thể đưa metadata vào environment:

~~~yaml
env:
  - name: K8S_POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: K8S_POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: K8S_NAMESPACE_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: K8S_NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
~~~

Downward API chỉ cung cấp giá trị cho container. Nó không tự biến các biến trên thành OpenTelemetry resource attributes. Ứng dụng cần ánh xạ chúng qua cấu hình hoặc code SDK, hoặc Collector cần có cơ chế enrichment phù hợp. Không giả định tên biến tùy chỉnh sẽ tự được thu thập.

## 8. Resource attributes và cardinality

Resource attributes có thể được sao chép hoặc dùng làm dimension khi backend lưu metrics. Một thuộc tính có nhiều giá trị khác nhau có thể làm tăng số chuỗi thời gian, chi phí lưu trữ và độ phức tạp truy vấn.

Ví dụ:

| Thuộc tính | Mức biến thiên thường gặp | Lưu ý |
|---|---|---|
| `service.name` | Thấp | Phù hợp để nhóm metrics theo service |
| `service.version` | Theo release | Hữu ích khi so sánh rollout; cần kiểm soát số phiên bản đồng thời |
| `deployment.environment.name` | Thấp | Phù hợp để phân tách môi trường |
| `k8s.namespace.name` | Theo namespace | Thường hữu ích cho phân vùng vận hành |
| `k8s.pod.uid` | Cao | Có ích cho điều tra instance; có thể làm tăng cardinality metrics |
| `container.id` | Cao | Thay đổi theo vòng đời container |
| `process.pid` | Có thể tái sử dụng và thay đổi | Chỉ có ý nghĩa trong phạm vi host và thời điểm |

Không có một quy tắc duy nhất rằng mọi thuộc tính có cardinality cao đều phải xóa. Với traces và logs, pod UID hoặc container ID có thể rất hữu ích để điều tra. Với metrics, cần cân nhắc liệu backend có tạo time series mới cho từng giá trị hay không. Có thể giữ metadata đầy đủ cho traces/logs nhưng giảm hoặc chuẩn hóa dimensions metrics theo chính sách Collector/backend.

Không dùng request ID, session ID, email hoặc user ID làm metric attributes. Những giá trị này vừa có cardinality rất cao vừa có thể chứa dữ liệu nhạy cảm.

## 9. Chất lượng và vòng đời của Resource

Resource chỉ hữu ích khi thuộc tính đúng nguồn, đúng kiểu và nhất quán giữa các instance. Một số nguyên tắc cần áp dụng:

- **Tên service ổn định:** tất cả replica của cùng một service nên dùng cùng `service.name`.
- **Instance ID riêng biệt:** mỗi instance đang chạy cần có định danh riêng khi cần phân biệt replica; không dùng cùng một ID cho nhiều process đồng thời.
- **Phiên bản rõ ràng:** đặt `service.version` từ release hoặc image tag đã quản lý.
- **Môi trường chuẩn hóa:** dùng một tập giá trị thống nhất cho `deployment.environment.name`.
- **Nguồn metadata có kiểm chứng:** biết thuộc tính đến từ SDK detector, biến môi trường, Downward API hay Collector processor.
- **Không ghi đè tùy tiện:** tránh để nhiều lớp cùng gán một key với các giá trị mâu thuẫn.
- **Tôn trọng kiểu dữ liệu:** dùng kiểu và ý nghĩa đúng theo semantic convention; không chuyển PID hoặc giá trị số thành chuỗi tùy tiện nếu convention yêu cầu kiểu số.

Khi process khởi động, Resource thường được tạo một lần và gắn vào provider. Khi pod bị thay thế, Resource của instance mới phải phản ánh pod mới. Không tái sử dụng Resource cũ cho một process hoặc container mới nếu identity đã thay đổi.

## 10. Bảo mật và quyền riêng tư của resource metadata

Resource attributes có thể được gửi đến nhiều backend và tồn tại lâu theo chính sách lưu trữ. Một số metadata tưởng như vô hại vẫn có thể tiết lộ topology nội bộ, tên máy, namespace, đường dẫn hoặc thông tin runtime.

Cần kiểm soát:

- Không đưa secret, token, password hoặc command-line argument nhạy cảm vào Resource.
- Hạn chế các thuộc tính nhận diện host hoặc cluster nếu dữ liệu được gửi ra ngoài vùng tin cậy.
- Kiểm soát Kubernetes RBAC cho Collector; chỉ cấp quyền đọc metadata cần thiết.
- Xem xét label và annotation trước khi trích xuất hàng loạt vì chúng có thể chứa thông tin do người dùng hoặc pipeline triển khai nhập vào.
- Chuẩn hóa và lọc dữ liệu ở ranh giới phù hợp trước khi export ra backend bên ngoài.
- Tránh dùng metadata có thể nhận diện cá nhân hoặc hệ thống nhạy cảm làm nhãn metric.

Không phải mọi label và annotation Kubernetes đều nên được đưa vào telemetry. Hãy chọn danh sách cho phép (allowlist) theo nhu cầu vận hành.

## 11. Ví dụ điều tra lỗi từ Resource attributes

Giả sử backend cho thấy tỷ lệ lỗi của `orders-service` tăng sau một đợt triển khai. Nhóm có thể dùng Resource attributes theo các bước:

1. Lọc trace theo `service.name` để giới hạn vào service cần điều tra.
2. Nhóm theo `service.version` để xem lỗi chỉ xuất hiện ở phiên bản mới hay trên tất cả phiên bản.
3. Lọc theo `deployment.environment.name` để loại trừ dữ liệu từ staging hoặc môi trường thử nghiệm.
4. Kiểm tra `k8s.namespace.name` và `k8s.deployment.name` để xác nhận workload.
5. Dùng `k8s.pod.name` hoặc `k8s.pod.uid` để xác định replica cụ thể.
6. Đối chiếu `k8s.node.name`, `host.name` và container image để tìm lỗi tập trung theo node hoặc image.
7. Mở span và log liên quan để xem exception, route và trace context của request.

Nếu lỗi chỉ xuất hiện trên một pod, có thể kiểm tra pod đó được tạo từ image nào, chạy trên node nào và có khác biệt cấu hình nào. Nếu lỗi phân bố trên tất cả pod của phiên bản mới, nguyên nhân có thể nằm ở release thay vì node riêng lẻ.

Ví dụ này chỉ có ý nghĩa nếu các Resource attributes được gắn đúng và backend giữ lại chúng. Thuộc tính thiếu, sai hoặc bị ghi đè có thể dẫn đến kết luận sai về phạm vi lỗi.

## 12. Checklist triển khai Resource attributes

- [ ] Mỗi service có `service.name` ổn định và được quản lý tập trung.
- [ ] `service.version` và `deployment.environment.name` phản ánh đúng release và môi trường.
- [ ] Process attributes nhận diện đúng tiến trình Java và runtime.
- [ ] Host attributes phản ánh đúng host mà detector quan sát được.
- [ ] Container attributes phản ánh đúng container và image.
- [ ] Kubernetes attributes được ghép với đúng pod, namespace, node và workload.
- [ ] Đã phân biệt Resource attributes với span/log attributes và instrumentation scope.
- [ ] Đã đánh giá cardinality trước khi đưa metadata vào metrics.
- [ ] Command line, labels, annotations và metadata nhạy cảm được lọc phù hợp.
- [ ] Phiên bản semantic conventions và detector được kiểm soát.
- [ ] Collector có quyền Kubernetes tối thiểu cần thiết và được giám sát.

## 13. Kết luận

Resource attributes tạo ngữ cảnh chung cho traces, metrics và logs bằng cách mô tả service, tiến trình, host, container và workload Kubernetes tạo ra telemetry. Semantic conventions giúp các thành phần dùng cùng tên và ý nghĩa thuộc tính, từ đó hỗ trợ lọc, nhóm và liên kết dữ liệu.

Trong ứng dụng Java/Spring Boot, service identity và deployment metadata có thể được cấu hình ở lúc khởi động; process và host metadata có thể đến từ resource detector; Kubernetes metadata có thể được bổ sung qua Downward API hoặc Collector Kubernetes attributes processor. Chất lượng của telemetry phụ thuộc vào việc ghép đúng nguồn, quản lý vòng đời identity, kiểm soát cardinality và bảo vệ metadata trước khi export.
