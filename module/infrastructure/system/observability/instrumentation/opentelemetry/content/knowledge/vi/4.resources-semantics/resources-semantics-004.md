# Phiên bản ứng dụng, môi trường và phiên bản chạy

Khi một hệ thống Java/Spring Boot chạy trên nhiều máy hoặc nhiều container, telemetry thường đến từ nhiều bản triển khai cùng lúc. Một trace có thể đi qua hai phiên bản của cùng dịch vụ trong lúc rollout; một metric JVM có thể tăng bất thường chỉ ở một nhóm pod; một log lỗi có thể chỉ xuất hiện trên một môi trường staging. Nếu dữ liệu không mô tả rõ dịch vụ, phiên bản, môi trường và tiến trình phát ra nó, việc so sánh và khoanh vùng sự cố sẽ rất khó.

OpenTelemetry dùng **Resource** để gắn thông tin nhận diện thực thể phát telemetry. Các thuộc tính như `service.name`, `service.version`, `service.instance.id`, `deployment.environment.name` và `process.runtime.version` giúp phân biệt mã ứng dụng, lần triển khai, từng instance và môi trường chạy. Những thuộc tính này thường được thiết lập một lần cho tiến trình hoặc được phát hiện từ môi trường triển khai, rồi dùng chung cho traces, metrics và logs.

Điều cần làm rõ là “phiên bản ứng dụng”, “môi trường triển khai” và “phiên bản runtime” mô tả ba khía cạnh khác nhau. `service.version` cho biết bản phát hành của dịch vụ; `deployment.environment.name` cho biết dịch vụ đang chạy ở môi trường nào; `process.runtime.version` mô tả runtime thực thi, chẳng hạn phiên bản JVM. Không nên gộp chúng vào một trường vì mỗi trường trả lời một câu hỏi vận hành khác nhau.

## 1. Resource mô tả thực thể phát telemetry

Resource là tập hợp thuộc tính gắn với một thực thể tạo ra telemetry. Trong ứng dụng, thực thể đó thường là một service instance đang chạy. Resource được gắn vào dữ liệu khi telemetry được tạo hoặc thu thập, nhờ vậy backend có thể nhóm dữ liệu theo dịch vụ, phiên bản, instance, host hoặc môi trường.

Ví dụ, một trace có thể chứa các span được tạo bởi `order-service` và `payment-service`. Mỗi span thuộc về Resource của dịch vụ phát ra nó. Khi hai dịch vụ cùng tham gia một trace, trace ID liên kết các span; Resource attributes cho biết span nào đến từ dịch vụ và phiên bản nào.

Resource khác với span attributes và metric attributes:

| Loại thuộc tính | Phạm vi | Ví dụ | Câu hỏi được trả lời |
|---|---|---|---|
| Resource attributes | Thực thể phát telemetry | `service.name`, `service.version`, `deployment.environment.name` | Dữ liệu do dịch vụ/instance/môi trường nào phát ra? |
| Span attributes | Một thao tác cụ thể | `http.request.method`, `http.route`, `db.system.name` | Thao tác này đang làm gì? |
| Metric attributes | Một chiều phân tích của phép đo | `http.request.method`, `http.response.status_code` | Có thể nhóm số liệu theo tiêu chí nào? |
| Log attributes | Một bản ghi log | `event.name`, `error.type`, `trace_id` | Sự kiện này chứa thông tin gì và thuộc trace nào? |

Resource thường ổn định trong suốt vòng đời của một tiến trình. Tên dịch vụ hoặc phiên bản build không nên thay đổi theo từng request. Các thuộc tính mô tả thao tác như route hoặc status code thuộc span/metric/log tương ứng, không nên đưa vào Resource.

## 2. Các thuộc tính nhận diện dịch vụ

OpenTelemetry Semantic Conventions định nghĩa một nhóm thuộc tính để nhận diện service. Những thuộc tính quan trọng trong triển khai Java/Spring Boot gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.namespace` | Nhóm logic chứa dịch vụ | `commerce` |
| `service.name` | Tên định danh ổn định của dịch vụ | `order-service` |
| `service.version` | Phiên bản phát hành của phần mềm dịch vụ | `2.7.3` |
| `service.instance.id` | Định danh duy nhất của một instance dịch vụ | UUID hoặc pod UID |
| `deployment.environment.name` | Tên môi trường triển khai | `production`, `staging` |

### service.namespace và service.name

`service.name` là thuộc tính cốt lõi để phân biệt các dịch vụ. Tên cần ổn định giữa các lần triển khai và nhất quán giữa traces, metrics, logs. Ví dụ, mọi replica của cùng dịch vụ nên dùng `order-service`, dù chúng chạy ở các pod hoặc node khác nhau.

`service.namespace` bổ sung nhóm logic, chẳng hạn `commerce`, `identity` hoặc `platform`. Khi có nhiều nhóm cùng sử dụng tên dịch vụ giống nhau, cặp namespace và name giúp phân biệt. Nếu hệ thống không cần nhóm namespace, có thể bỏ thuộc tính này.

Không nên gắn môi trường hoặc phiên bản vào `service.name` theo kiểu `order-service-prod-v2`. Cách đặt tên đó làm cùng một dịch vụ trở thành nhiều tên khác nhau, gây khó so sánh giữa môi trường và phiên bản. Hãy giữ tên dịch vụ ổn định rồi dùng thuộc tính môi trường và phiên bản để lọc.

### service.version

`service.version` biểu thị phiên bản phần mềm của dịch vụ đang phát telemetry. Giá trị có thể là semantic version như `2.7.3`, phiên bản build hoặc release identifier được tổ chức chuẩn hóa. OpenTelemetry không bắt buộc dự án phải dùng một định dạng version cụ thể; điều quan trọng là cùng một bản build dùng cùng giá trị trên mọi instance.

Trong quá trình rolling deployment, một số instance có thể chạy `2.7.2`, trong khi instance mới chạy `2.7.3`. Nếu Resource có `service.version`, backend có thể so sánh latency, error rate và log giữa hai phiên bản để xác định liệu bản phát hành mới có gây hồi quy hay không.

Không dùng `service.version` để ghi phiên bản JVM, phiên bản Spring Boot hoặc phiên bản OpenTelemetry SDK. Những thông tin đó mô tả runtime hoặc công cụ telemetry, không phải phiên bản phần mềm nghiệp vụ của service.

### service.instance.id

`service.instance.id` phân biệt từng instance của một service. Nếu `order-service` chạy trên năm pod, mỗi pod/process instance cần một ID khác nhau khi cần phân tích theo instance. Giá trị này phải ổn định trong vòng đời của instance và không được dùng chung giữa các instance đồng thời của cùng service.

Có thể dùng UUID được tạo khi tiến trình khởi động, hoặc định danh nền tảng như pod UID khi một service instance tương ứng với một pod. Pod name có thể được tái sử dụng sau khi pod bị thay thế; pod UID phân biệt các lần tạo pod. Nếu một pod chạy nhiều tiến trình service độc lập, dùng chung pod UID làm `service.instance.id` có thể không đủ duy nhất; khi đó cần ID riêng cho từng tiến trình.

Không dùng request ID, user ID hoặc order ID làm `service.instance.id`. Những giá trị đó thay đổi theo request và không nhận diện instance phát telemetry.

## 3. Môi trường triển khai và phiên bản runtime

### deployment.environment.name

`deployment.environment.name` cho biết service đang chạy ở môi trường nào. Một bộ giá trị thường dùng là `development`, `test`, `staging` và `production`. Tổ chức nên thống nhất cách viết và ý nghĩa của từng giá trị; tránh lúc dùng `prod`, lúc dùng `production`, hoặc dùng tên môi trường để mã hóa cả region, cluster và version.

Môi trường trả lời câu hỏi “đây là triển khai nào?”, còn region, zone, cluster hoặc namespace của Kubernetes là những chiều hạ tầng khác. Khi cần, ghi chúng bằng thuộc tính tương ứng của semantic conventions hoặc thuộc tính hạ tầng do Collector detector bổ sung. Không ghép `production-us-east-1-blue` vào một trường environment duy nhất nếu cần phân tích riêng từng chiều.

Giữ `service.name` và `service.namespace` nhất quán giữa các môi trường giúp so sánh hành vi cùng dịch vụ ở staging và production. Khi truy vấn, có thể lọc `deployment.environment.name=production` để giới hạn dữ liệu đang điều tra.

### process.runtime.name và process.runtime.version

`process.runtime.name` và `process.runtime.version` mô tả runtime thực thi tiến trình. Với ứng dụng Java, các thuộc tính này giúp xác định tên runtime và phiên bản Java/JVM, chẳng hạn một bản OpenJDK cụ thể. `process.runtime.description` có thể cung cấp chuỗi mô tả runtime đầy đủ hơn khi detector hỗ trợ.

Đây là thông tin khác với `service.version`. Một bản phát hành `order-service` có thể chạy trên Java 17 ở một nhóm instance và Java 21 ở nhóm khác trong giai đoạn nâng cấp runtime. Khi đó, `service.version` có thể giống nhau nhưng `process.runtime.version` khác nhau. Sự phân biệt này hữu ích khi điều tra thay đổi GC pause, memory usage, thread behavior hoặc tương thích thư viện.

### Phiên bản framework và telemetry SDK

Phiên bản Spring Boot, Micrometer, OpenTelemetry Java Agent và OpenTelemetry SDK cũng có thể ảnh hưởng đến hành vi của ứng dụng. `telemetry.sdk.language`, `telemetry.sdk.name` và `telemetry.sdk.version` mô tả ngôn ngữ và SDK đang tạo telemetry. Với Java, `telemetry.sdk.language` thường là `java`.

`telemetry.sdk.version` không phải phiên bản ứng dụng và cũng không phải phiên bản JVM. Phiên bản Spring Boot thường được quản lý trong dependency/build metadata. Nếu cần đưa nó vào Resource để so sánh, hãy dùng một thuộc tính tùy chỉnh có namespace thuộc tổ chức, ví dụ `acme.framework.version`, và định nghĩa quy tắc thống nhất. Không gán phiên bản framework vào `process.runtime.version` vì trường đó dành cho runtime thực thi.

## 4. Ví dụ Resource cho một dịch vụ Spring Boot

Giả sử hệ thống thương mại điện tử có dịch vụ `order-service`, phiên bản phần mềm `2.7.3`, chạy trong môi trường production và dùng Java 21. Một Resource có thể chứa:

```yaml
service.namespace: commerce
service.name: order-service
service.version: 2.7.3
service.instance.id: 9d0b7c3e-8f3b-4c4c-9b1e-1b67c9f4c321
deployment.environment.name: production
process.runtime.name: OpenJDK Runtime Environment
process.runtime.version: 21.0.2+13
telemetry.sdk.language: java
```

Các giá trị runtime và SDK có thể được phát hiện tự động tùy cách khởi tạo OpenTelemetry. Các thuộc tính service và deployment thường nên được cấu hình rõ ràng từ thông tin build và môi trường triển khai để không phụ thuộc vào suy đoán của detector.

Với một dịch vụ có nhiều replica, Resource của từng instance giữ chung `service.namespace`, `service.name`, `service.version` và `deployment.environment.name`, nhưng có `service.instance.id` riêng. Nếu các replica dùng runtime khác nhau trong quá trình nâng cấp, `process.runtime.version` cũng có thể khác nhau.

## 5. Thiết lập Resource bằng biến môi trường

OpenTelemetry Java Agent và cơ chế autoconfigure của SDK có thể đọc các biến môi trường chuẩn. Đây là cách thuận tiện để đặt metadata theo môi trường triển khai mà không phải sửa mã nguồn.

Ví dụ cấu hình một ứng dụng:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.7.3,deployment.environment.name=production,service.instance.id=order-pod-7f9c
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

`OTEL_SERVICE_NAME` thiết lập `service.name`. Nếu `service.name` cũng xuất hiện trong `OTEL_RESOURCE_ATTRIBUTES`, giá trị từ `OTEL_SERVICE_NAME` có độ ưu tiên cao hơn. `OTEL_RESOURCE_ATTRIBUTES` nhận danh sách cặp key-value phân tách bằng dấu phẩy. Hãy dùng giá trị đơn giản, nhất quán và kiểm tra cách escape nếu giá trị có ký tự phân tách.

Các biến trên chỉ có hiệu lực nếu Java Agent hoặc SDK autoconfigure của ứng dụng đọc cấu hình môi trường. Nếu ứng dụng tự xây dựng SDK và không dùng autoconfigure, cần đưa Resource vào provider khi khởi tạo.

### Cấu hình trong Kubernetes

Trong Kubernetes, Downward API có thể cung cấp pod UID cho container. Nếu mỗi pod chỉ chạy một service process, pod UID có thể được dùng làm `service.instance.id`:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_SERVICE_NAME
    value: order-service
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "service.namespace=commerce,service.version=2.7.3,deployment.environment.name=production,service.instance.id=$(POD_UID)"
```

Kubernetes mở rộng `$(POD_UID)` từ biến đã khai báo trước đó trong danh sách `env`. Khi một pod được tạo lại, UID mới giúp phân biệt instance mới với instance cũ dù tên pod có thể được tái sử dụng. Nếu một pod chứa nhiều tiến trình độc lập cùng phát telemetry, cần cấp ID riêng cho từng process thay vì dùng chung pod UID.

## 6. Thiết lập Resource bằng OpenTelemetry Java SDK

Khi ứng dụng tự cấu hình SDK, có thể tạo Resource từ các thuộc tính service rồi ghép với Resource mặc định của SDK. Cách merge này giữ các thuộc tính mặc định như thông tin SDK/runtime nếu detector cung cấp, đồng thời cho phép thuộc tính service được khai báo rõ ràng.

```java
Attributes serviceAttributes = Attributes.builder()
    .put(AttributeKey.stringKey("service.namespace"), "commerce")
    .put(AttributeKey.stringKey("service.name"), "order-service")
    .put(AttributeKey.stringKey("service.version"), "2.7.3")
    .put(AttributeKey.stringKey("deployment.environment.name"), "production")
    .put(AttributeKey.stringKey("service.instance.id"), instanceId)
    .build();

Resource resource = Resource.getDefault()
    .merge(Resource.create(serviceAttributes));

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

Ví dụ cho thấy cùng một Resource được gắn vào tracer provider và meter provider. Nếu ứng dụng cấu hình logs bằng `SdkLoggerProvider`, hãy gắn cùng Resource vào logger provider để metadata service nhất quán trên cả ba tín hiệu. Khi dùng `Resource.getDefault().merge(customResource)`, thuộc tính ở Resource được merge vào sau sẽ ghi đè thuộc tính trùng khóa từ Resource mặc định.

Trong ứng dụng Spring Boot, nên quản lý các provider và `OpenTelemetry` instance theo vòng đời application context. Tránh tạo provider mới trong mỗi request hoặc tạo nhiều Resource khác nhau cho cùng một tiến trình nếu không có lý do rõ ràng. Nếu dùng Java Agent hoặc starter đã quản lý SDK, hãy cấu hình Resource qua cơ chế tương ứng thay vì khởi tạo thêm một SDK độc lập.

## 7. Tự động phát hiện metadata từ môi trường chạy

Một số thuộc tính có thể được phát hiện từ tiến trình hoặc hạ tầng thay vì khai báo thủ công. OpenTelemetry Java SDK/Agent có thể nạp Resource detectors để lấy thông tin process, runtime, host, container hoặc nền tảng triển khai, tùy phiên bản và cấu hình.

Ví dụ các thuộc tính có thể được thu thập từ môi trường:

| Nguồn | Thuộc tính ví dụ | Mục đích |
|---|---|---|
| Process/JVM | `process.pid`, `process.runtime.name`, `process.runtime.version` | Nhận diện tiến trình và runtime |
| Host | `host.name`, `host.id` | Xác định máy chủ hoặc node phát telemetry |
| Container | `container.id`, `container.image.name`, `container.image.tag` | Xác định container và image |
| Kubernetes | `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.deployment.name` | Liên kết telemetry với workload Kubernetes |

Không phải mọi detector đều được bật mặc định hoặc có mặt trong mọi bản phân phối. Cần kiểm tra extension, quyền truy cập metadata và cấu hình detector của đúng phiên bản. Tránh tự đặt giá trị giả cho thuộc tính mà detector không thu thập được.

OpenTelemetry Collector cũng có thể bổ sung metadata hạ tầng bằng processor như `k8sattributes`, dựa trên thông tin kết nối hoặc resource attributes để liên kết telemetry với pod. Processor này cần quyền đọc metadata Kubernetes và cấu hình association phù hợp. Việc bổ sung ở Collector hữu ích khi không muốn mỗi ứng dụng tự truy cập Kubernetes API; tuy nhiên, cần xác nhận processor giữ nguyên các thuộc tính service do ứng dụng cung cấp.

## 8. Resource nhất quán trên traces, metrics và logs

Một trong những lợi ích lớn nhất của Resource là cung cấp cùng danh tính cho cả ba tín hiệu. Nếu traces dùng `service.name=order-service` nhưng metrics lại dùng `service.name=orders`, dashboard và truy vấn liên tín hiệu sẽ khó kết hợp.

Khi cấu hình, cần kiểm tra:

- Traces có Resource `service.name`, `service.version` và `deployment.environment.name` đúng không?
- Metrics có cùng các thuộc tính service và environment không?
- Logs được xuất qua OpenTelemetry có Resource nhất quán với traces và metrics không?
- Collector processor có xóa, đổi tên hoặc ghi đè Resource attributes không?
- Các instance của cùng service có chung tên và version nhưng ID riêng không?

Với logging framework truyền thống như Logback hoặc Log4j2, log có thể đi qua pipeline không phải OpenTelemetry Logs SDK. Khi đó, các trường `service.name` hoặc `service.version` cần được thêm vào log theo cấu hình logging hoặc được bổ sung ở log collector. Đừng giả định rằng Resource của tracer provider tự động xuất hiện trong mọi file log văn bản của ứng dụng.

Nếu một backend nhận traces, metrics và logs qua các exporter khác nhau, hãy thống nhất cách ánh xạ Resource ở cả ba pipeline. Việc giữ cùng tên thuộc tính và cùng giá trị giúp giao diện quan sát có thể nhóm dữ liệu theo service và environment.

## 9. Phiên bản và môi trường trong quá trình rollout

Trong rolling deployment, hai phiên bản service có thể cùng hoạt động trong một khoảng thời gian. Đây là trạng thái bình thường, nhưng cũng là lúc Resource metadata đặc biệt quan trọng.

Giả sử `order-service` được nâng từ `2.7.2` lên `2.7.3`:

| Thuộc tính | Instance cũ | Instance mới |
|---|---|---|
| `service.name` | `order-service` | `order-service` |
| `service.version` | `2.7.2` | `2.7.3` |
| `deployment.environment.name` | `production` | `production` |
| `service.instance.id` | ID của pod cũ | ID của pod mới |
| `process.runtime.version` | `17.0.x` | `21.0.x` nếu đồng thời nâng JVM |

Trong giai đoạn rollout, có thể lọc traces theo `service.version` để xem lỗi chỉ xuất hiện ở bản mới hay không. Với metrics, so sánh latency histogram, throughput và error rate theo version và environment. Với logs, lọc `service.version` cùng `service.instance.id` để xác định một nhóm instance bị lỗi.

Nếu ứng dụng và JVM được nâng cấp cùng lúc, cả `service.version` lẫn `process.runtime.version` đều thay đổi. Khi điều tra hồi quy, cần giữ cả hai chiều để xác định nguyên nhân có thể đến từ thay đổi mã ứng dụng, runtime hoặc cả hai. Nếu nhiều phiên bản cùng chạy, không nên gán một version chung cho toàn bộ deployment bằng cấu hình Collector nếu từng instance có thể đang chạy build khác nhau.

## 10. Các lỗi cấu hình Resource thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Không đặt `service.name` | Nhiều dịch vụ có thể xuất hiện dưới tên mặc định hoặc khó phân biệt | Đặt tên ổn định bằng `OTEL_SERVICE_NAME` hoặc Resource khi khởi tạo SDK |
| Gắn version vào `service.name` | Mỗi release trở thành một service khác nhau | Giữ `service.name` ổn định, đưa release vào `service.version` |
| Dùng JVM version làm `service.version` | Không phân biệt được phiên bản ứng dụng và runtime | Dùng `process.runtime.version` cho runtime |
| Dùng `prod`, `production`, `live` lẫn lộn | Bộ lọc môi trường bị phân mảnh | Chuẩn hóa giá trị `deployment.environment.name` |
| Dùng pod name có thể tái sử dụng làm instance ID | Khó phân biệt các lần tạo instance | Dùng pod UID hoặc ID duy nhất cho process |
| Đưa request ID vào Resource | Resource thay đổi theo từng request và làm tăng cardinality | Đưa request ID vào span/log context phù hợp |
| Chỉ cấu hình Resource cho tracer provider | Metrics hoặc logs thiếu danh tính service | Dùng cùng Resource cho cả traces, metrics và logs |
| Collector ghi đè metadata ứng dụng | Mất version hoặc service identity thực tế | Rà soát processor và thứ tự xử lý Resource |

Một lỗi khác là dùng cùng `service.instance.id` cho tất cả replica vì giá trị được đặt tĩnh trong image hoặc manifest. Khi đó, backend không thể phân biệt instance. ID nên được tạo hoặc lấy từ nền tảng ở thời điểm triển khai, trong khi `service.name` và `service.version` có thể được đóng gói cố định theo bản build.

## 11. Cardinality và bảo vệ dữ liệu

Resource attributes giúp phân tích chi tiết hơn, nhưng mỗi chiều phân biệt bổ sung có thể làm tăng số chuỗi thời gian hoặc lượng dữ liệu được lưu. `service.instance.id` đặc biệt có nhiều giá trị khi hệ thống autoscale. Điều này có ích để điều tra một pod cụ thể, nhưng dashboard tổng quan nên tổng hợp qua instance khi không cần phân tích ở mức từng pod.

Chỉ đưa vào Resource những thuộc tính mô tả thực thể và có giá trị ổn định trong vòng đời phù hợp. Không đưa user ID, email, token, session ID, order ID hoặc dữ liệu cá nhân vào Resource. Các giá trị đó có thể xuất hiện trong nhiều telemetry record và bị lưu giữ lâu dài trong backend. Nếu cần điều tra một giao dịch, dùng trace context hoặc log fields được kiểm soát theo chính sách dữ liệu.

Thông tin version và runtime thường không phải dữ liệu bí mật, nhưng có thể tiết lộ chi tiết về stack và bản vá đang sử dụng. Hãy giới hạn quyền truy cập dashboard và telemetry backend theo nhu cầu vận hành, đặc biệt với dữ liệu từ môi trường nội bộ.

## 12. Quy trình kiểm tra Resource trong một ứng dụng

Có thể xác minh cấu hình từ tiến trình tới backend bằng một lần triển khai thử:

1. Đặt `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` cho một service instance.
2. Khởi động ứng dụng và tạo một request tạo span.
3. Kiểm tra Resource của span có đúng `service.namespace`, `service.name`, `service.version`, `service.instance.id` và `deployment.environment.name` không.
4. Kiểm tra các Resource attributes của metric được xuất từ cùng tiến trình.
5. Kiểm tra log record OpenTelemetry hoặc log pipeline tương ứng có danh tính service nhất quán không.
6. Xác nhận các thuộc tính runtime như `process.runtime.version` và SDK version phản ánh đúng môi trường đang chạy.
7. Triển khai hai instance hoặc hai version thử nghiệm để xác nhận instance ID khác nhau, còn service name ổn định.
8. Kiểm tra Collector processor và backend không làm mất hoặc ghi đè metadata.

Khi điều tra một sự cố production, có thể bắt đầu bằng `service.name` và `deployment.environment.name` để giới hạn phạm vi. Sau đó dùng `service.version` để kiểm tra sự cố có liên quan một release; dùng `service.instance.id`, `k8s.pod.uid` hoặc `container.id` để khoanh vùng instance; cuối cùng xem `process.runtime.version` nếu nghi ngờ khác biệt JVM. Resource giúp thu hẹp phạm vi, còn span/log attributes cung cấp chi tiết của từng thao tác và sự kiện.

## 13. Nguyên tắc thiết kế

Một cấu hình Resource tốt giúp mọi telemetry trả lời được ba câu hỏi: dịch vụ nào phát dữ liệu, instance đó đang chạy ở môi trường nào và nó dùng bản phần mềm/runtime nào. Giữ `service.name` ổn định, đặt `service.version` theo release của ứng dụng, dùng `deployment.environment.name` với bộ giá trị thống nhất và cấp `service.instance.id` duy nhất cho từng instance. Để `process.runtime.version` mô tả JVM và `telemetry.sdk.version` mô tả SDK quan sát.

Khi các thuộc tính này được gắn nhất quán vào traces, metrics và logs, đội vận hành có thể so sánh các bản phát hành, nhận biết khác biệt runtime, theo dõi rollout và khoanh vùng instance lỗi mà không cần suy đoán từ tên host hoặc nội dung log. Đây là nền tảng để semantic conventions và các pipeline OpenTelemetry cung cấp một bức tranh quan sát thống nhất cho ứng dụng Java/Spring Boot.
