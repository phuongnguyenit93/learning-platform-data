# Định danh dịch vụ bằng service.name và service.namespace

Khi nhiều ứng dụng Java/Spring Boot cùng gửi telemetry về một OpenTelemetry Collector, backend cần biết mỗi span, metric và log được tạo bởi dịch vụ nào. Nếu mọi ứng dụng đều dùng tên mặc định hoặc tên không nhất quán, người vận hành khó phân biệt dịch vụ đơn hàng với dịch vụ kho, khó so sánh các replica và khó lọc dữ liệu theo nhóm hệ thống.

OpenTelemetry mô tả nguồn phát telemetry bằng **Resource**. Trong Resource, hai thuộc tính quan trọng để định danh dịch vụ là `service.name` và `service.namespace`. `service.name` xác định tên logic của dịch vụ; `service.namespace` nhóm các dịch vụ có liên quan hoặc phân biệt các dịch vụ trùng tên trong những phạm vi khác nhau. Khi được đặt nhất quán, hai thuộc tính này giúp backend gom telemetry theo đúng dịch vụ xuyên suốt traces, metrics và logs.

## Resource mô tả nguồn phát telemetry

Resource là tập thuộc tính mô tả thực thể tạo ra telemetry. Với một ứng dụng Java đang chạy, Resource thường chứa thông tin về dịch vụ, phiên bản, môi trường và instance. Các thuộc tính Resource được gắn với dữ liệu do provider tạo ra, nhờ đó nhiều span hoặc metric có thể dùng chung thông tin nhận diện mà không phải lặp lại trên từng thao tác.

Ví dụ, một request đi qua `order-service` có thể tạo ra nhiều span: nhận HTTP request, kiểm tra đơn hàng, gọi dịch vụ kho và ghi dữ liệu vào cơ sở dữ liệu. Tất cả các span do cùng dịch vụ tạo ra cần mang cùng Resource nhận diện `order-service`. Metric về số đơn hàng và log liên quan cũng cần nhận diện cùng dịch vụ để người vận hành có thể chuyển giữa các tín hiệu.

```mermaid
flowchart TD
    A[Resource của order-service] --> B[Traces]
    A --> C[Metrics]
    A --> D[Logs]
    B --> E[Backend quan sát]
    C --> E
    D --> E
```

Resource khác với thuộc tính của span. Resource trả lời **thực thể nào tạo dữ liệu**; span attributes mô tả **thao tác cụ thể đang diễn ra**. Ví dụ `service.name=order-service` thuộc Resource, còn `http.request.method=POST` hoặc `order.item_count=3` mô tả một request hay một thao tác cụ thể.

## service.name: tên logic ổn định của dịch vụ

`service.name` là tên nhận diện dịch vụ tạo telemetry. Tên này nên mô tả một dịch vụ logic và giữ nguyên giữa các instance chạy cùng dịch vụ. Ví dụ, tất cả replica của ứng dụng xử lý đơn hàng đều dùng `service.name=order-service`, dù chúng chạy trên các máy, container hoặc pod khác nhau.

Một tên tốt có các đặc điểm:

- **Ổn định:** không đổi theo mỗi lần triển khai, mỗi container hoặc mỗi request.
- **Có ý nghĩa:** phản ánh trách nhiệm của dịch vụ, ví dụ `order-service`, `inventory-service` hoặc `payment-service`.
- **Nhất quán:** cùng một dịch vụ dùng cùng cách viết trong mọi môi trường và mọi replica.
- **Có thể phân biệt:** tránh tên chung như `java-app`, `spring-boot` hoặc `backend` nếu hệ thống có nhiều dịch vụ.

Không đưa thông tin thay đổi thường xuyên vào `service.name`. Các giá trị như phiên bản phát hành, tên pod, hostname, vùng triển khai hoặc môi trường nên được biểu diễn bằng thuộc tính Resource riêng. Ví dụ, dùng `service.name=order-service` cùng `service.version=2.4.0` và `deployment.environment.name=production`, thay vì tạo `service.name=order-service-v2-production-pod-17`.

Nếu không cấu hình `service.name`, SDK có thể dùng giá trị mặc định như `unknown_service` (một số SDK bổ sung tên executable). Giá trị mặc định này hữu ích để nhận diện trường hợp thiếu cấu hình, nhưng không đủ tốt cho việc phân tích và vận hành nhiều dịch vụ. Vì vậy, nên đặt tên tường minh trong môi trường triển khai.

## service.namespace: nhóm các dịch vụ có liên quan

`service.namespace` là namespace của tên dịch vụ. Nó cung cấp một phạm vi để nhóm các dịch vụ và cho phép các hệ thống lớn có những dịch vụ cùng tên nhưng thuộc các nhóm khác nhau. Trong một namespace, `service.name` cần được đặt nhất quán và phân biệt giữa các dịch vụ logic.

Ví dụ, một nền tảng thương mại điện tử có thể dùng namespace `commerce` cho các dịch vụ đơn hàng, kho và thanh toán:

| service.namespace | service.name | Ý nghĩa |
| --- | --- | --- |
| `commerce` | `order-service` | Xử lý đơn hàng |
| `commerce` | `inventory-service` | Quản lý tồn kho |
| `commerce` | `payment-service` | Xử lý thanh toán |
| `identity` | `user-service` | Quản lý tài khoản người dùng |
| `analytics` | `order-service` | Một dịch vụ phân tích đơn hàng độc lập |

Trong ví dụ này, `commerce` và `analytics` có thể cùng có một dịch vụ mang tên `order-service`, nhưng chúng thuộc hai phạm vi khác nhau. Namespace giúp backend và quy ước đặt tên phân biệt các dịch vụ đó.

`service.namespace` là thuộc tính tùy chọn. Nếu tổ chức chỉ có một nhóm dịch vụ hoặc tên dịch vụ đã duy nhất trên toàn hệ thống, có thể không cần đặt namespace. Khi đã sử dụng, hãy chọn giá trị có ý nghĩa và ổn định, ví dụ tên miền nghiệp vụ hoặc nhóm sản phẩm. Không nên dùng namespace như một chuỗi tùy tiện thay đổi theo từng nhóm triển khai.

## Phân biệt service namespace với môi trường và namespace của Kubernetes

Một số khái niệm có tên gần giống nhau nhưng mô tả những khía cạnh khác nhau:

| Thuộc tính | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `service.namespace` | Dịch vụ thuộc nhóm hoặc phạm vi logic nào? | `commerce` |
| `service.name` | Tên logic của dịch vụ là gì? | `order-service` |
| `service.version` | Phiên bản dịch vụ nào đang phát telemetry? | `2.4.0` |
| `service.instance.id` | Instance cụ thể nào tạo dữ liệu? | `orders-pod-7f8c9` |
| `deployment.environment.name` | Dịch vụ đang chạy ở môi trường nào? | `production` |
| `k8s.namespace.name` | Workload đang chạy trong Kubernetes namespace nào? | `commerce-prod` |

`service.namespace` không đồng nghĩa với Kubernetes namespace. Một namespace logic có thể chứa dịch vụ được triển khai ở nhiều Kubernetes namespace, và một Kubernetes namespace có thể chứa nhiều dịch vụ thuộc các `service.namespace` khác nhau. Nếu thông tin Kubernetes có ích cho điều tra sự cố, hãy giữ nó trong thuộc tính Kubernetes tương ứng, thay vì dùng nó để thay thế định danh logic của dịch vụ.

Tương tự, môi trường triển khai không nên được nối vào `service.name`. `order-service` ở `staging` và `production` vẫn là cùng một dịch vụ logic, chỉ khác `deployment.environment.name`. Cách tách này giúp truy vấn có thể chọn cùng dịch vụ ở nhiều môi trường hoặc so sánh các môi trường với nhau.

## service.instance.id: phân biệt từng instance

Một dịch vụ thường chạy nhiều replica. `service.name` và `service.namespace` nhận diện dịch vụ logic; `service.instance.id` phân biệt từng instance cụ thể của dịch vụ đó. Mỗi instance đang hoạt động cần có giá trị ID riêng trong phạm vi dịch vụ.

Ví dụ ba replica của `commerce/order-service` có thể có Resource như sau:

| service.namespace | service.name | service.instance.id |
| --- | --- | --- |
| `commerce` | `order-service` | `orders-pod-7f8c9` |
| `commerce` | `order-service` | `orders-pod-a31d2` |
| `commerce` | `order-service` | `orders-pod-b90e4` |

Không đặt tên từng replica thành `order-service-1`, `order-service-2` trong `service.name`; làm như vậy sẽ khiến backend hiểu chúng là các dịch vụ logic khác nhau. Nếu cần điều tra instance, dùng `service.instance.id` và các thuộc tính hạ tầng phù hợp.

Giá trị `service.instance.id` cần duy nhất trong thời gian các instance có thể được quan sát đồng thời. Trong Kubernetes, có thể dùng định danh pod hoặc một ID được tạo khi instance khởi động, tùy cách triển khai. Tránh dùng một giá trị cố định giống nhau cho tất cả replica. Đồng thời, không dùng ID này làm nhãn metric nếu nó tạo cardinality không cần thiết trong backend metrics.

## Đặt tên Resource cho Java/Spring Boot

Khi dùng OpenTelemetry Java agent, có thể cấu hình các thuộc tính Resource bằng biến môi trường. Ví dụ:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production,service.instance.id=orders-pod-7f8c9
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

`OTEL_SERVICE_NAME` đặt `service.name`. `OTEL_RESOURCE_ATTRIBUTES` nhận danh sách thuộc tính Resource theo dạng `key=value`, phân tách bằng dấu phẩy; trong ví dụ, nó đặt namespace, version, môi trường và instance ID. Endpoint và protocol cấu hình đường xuất OTLP tới Collector. Ví dụ dùng gRPC trên cổng `4317`; nếu dùng OTLP/HTTP, hãy cấu hình protocol và endpoint phù hợp với cổng HTTP, thường là `4318`.

Có thể dùng system properties tương ứng khi cách đóng gói ứng dụng thuận tiện hơn với JVM arguments:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production \
  -jar app.jar
```

Nên chọn một nguồn cấu hình chính cho `service.name` để tránh khó hiểu khi nhiều lớp cấu hình cùng đặt thuộc tính. Nếu `OTEL_SERVICE_NAME` được đặt, giá trị này được ưu tiên cho `service.name` so với giá trị cùng tên trong `OTEL_RESOURCE_ATTRIBUTES`. Hãy kiểm tra cấu hình thực tế của agent hoặc SDK đang sử dụng, nhất là khi Resource còn được bổ sung tự động từ môi trường chạy.

Với Spring Boot integration hoặc SDK autoconfiguration, nguyên tắc vẫn giống nhau: cấu hình Resource ở cấp SDK/provider trong lúc khởi tạo ứng dụng. Không tạo một Resource mới cho mỗi request và không gắn `service.name` thủ công vào từng span. Nếu ứng dụng dùng Java agent để quản lý SDK, tránh khởi tạo thêm một SDK độc lập chỉ để đặt lại tên dịch vụ.

## Ví dụ cấu trúc Resource trong một hệ thống nhiều dịch vụ

Giả sử hệ thống thương mại điện tử gồm ba ứng dụng Java/Spring Boot:

```text
commerce
  ├── order-service
  ├── inventory-service
  └── payment-service
```

Mỗi ứng dụng cấu hình Resource riêng:

```text
order-service:
  service.namespace = commerce
  service.name = order-service
  service.version = 2.4.0
  deployment.environment.name = production

inventory-service:
  service.namespace = commerce
  service.name = inventory-service
  service.version = 1.8.2
  deployment.environment.name = production

payment-service:
  service.namespace = commerce
  service.name = payment-service
  service.version = 3.1.0
  deployment.environment.name = production
```

Khi `order-service` gọi `inventory-service`, trace context được truyền qua HTTP. Các span được tạo bởi hai tiến trình có thể thuộc cùng một trace, nhưng Resource của mỗi span vẫn phản ánh dịch vụ thực sự tạo span đó. Đây là lý do không nên dùng một `service.name` chung như `commerce-backend` cho tất cả ứng dụng: backend sẽ mất khả năng phân biệt thành phần gây ra độ trễ hoặc lỗi.

## Quy tắc đặt tên và quản lý vòng đời

Khi thiết kế quy ước Resource cho tổ chức, nên thống nhất các quy tắc sau:

1. **Một tên cho một dịch vụ logic:** tất cả replica của cùng dịch vụ dùng chung `service.name`.
2. **Namespace có chủ đích:** dùng `service.namespace` để nhóm dịch vụ theo miền nghiệp vụ hoặc phạm vi tổ chức khi cần.
3. **Tách thuộc tính thay đổi:** version, môi trường, instance và thông tin hạ tầng nằm ở thuộc tính riêng.
4. **Cấu hình tại nơi khởi tạo telemetry:** thiết lập Resource cho SDK/agent trước khi tạo dữ liệu; tránh sửa định danh theo từng request.
5. **Đồng bộ giữa các tín hiệu:** traces, metrics và logs của cùng tiến trình cần dùng cùng quy ước Resource.
6. **Không đưa dữ liệu động hoặc nhạy cảm vào định danh:** không dùng user ID, order ID, token hoặc dữ liệu request làm tên dịch vụ.
7. **Quản lý thay đổi có phiên bản:** nếu đổi quy ước tên hoặc namespace, cập nhật dashboard, alert, truy vấn và quy trình vận hành có phụ thuộc vào các thuộc tính đó.

Tên dịch vụ ổn định giúp dữ liệu lịch sử có thể được truy vấn xuyên qua nhiều lần triển khai. Khi cần tách một dịch vụ thành hai dịch vụ logic, hãy quyết định thời điểm đổi `service.name` và cập nhật các truy vấn liên quan. Khi chỉ nâng phiên bản phần mềm hoặc tăng số replica, giữ nguyên tên logic và cập nhật thuộc tính phiên bản hoặc instance tương ứng.

## Kiểm tra Resource đã được cấu hình đúng

Sau khi cấu hình Java agent hoặc Spring Boot SDK, hãy gửi một request đại diện và kiểm tra telemetry ở Collector hoặc backend:

- `service.name` có đúng tên dịch vụ logic, không phải tên chung hoặc tên pod không?
- Các replica của cùng dịch vụ có cùng `service.name` và `service.namespace` không?
- Các dịch vụ logic khác nhau có tên phân biệt trong namespace đã chọn không?
- `service.instance.id` có phân biệt được instance khi cần điều tra không?
- `service.version` và `deployment.environment.name` có được tách khỏi tên dịch vụ không?
- Resource có nhất quán giữa traces, metrics và logs không?
- Các thuộc tính hạ tầng như `k8s.namespace.name` có được giữ đúng ý nghĩa riêng không?

Nếu backend hiển thị `unknown_service`, hãy kiểm tra biến môi trường, JVM arguments, cấu hình SDK và thứ tự khởi tạo. Nếu mỗi replica xuất hiện như một service riêng, hãy kiểm tra xem hostname, pod name hoặc instance ID có bị đưa nhầm vào `service.name` hay không. Nếu nhiều dịch vụ bị gộp thành một, hãy kiểm tra xem chúng có đang dùng chung một tên quá chung chung hay không.

## Kết nối định danh dịch vụ với khả năng quan sát

`service.name` và `service.namespace` là nền tảng để tổ chức telemetry trong hệ thống nhiều dịch vụ. Khi mỗi ứng dụng Java/Spring Boot đặt Resource đúng, người vận hành có thể lọc traces theo dịch vụ, tổng hợp metrics theo nhóm hệ thống và tìm logs thuộc đúng tiến trình. `service.instance.id`, `service.version` và `deployment.environment.name` bổ sung chiều quan sát cho từng instance, bản phát hành và môi trường triển khai.

Khi triển khai OpenTelemetry, hãy thống nhất quy ước định danh trước khi nhân rộng instrumentation. Đặt Resource ở cấp SDK hoặc Java agent, giữ `service.name` ổn định giữa các replica, dùng `service.namespace` để nhóm dịch vụ khi có ích và tách riêng thuộc tính môi trường/hạ tầng. Nhờ đó, traces, metrics và logs có thể được liên kết và phân tích theo cùng một mô hình dịch vụ xuyên suốt hệ thống.
