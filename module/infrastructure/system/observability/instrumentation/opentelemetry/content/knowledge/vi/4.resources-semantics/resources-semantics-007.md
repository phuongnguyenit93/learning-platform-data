# Hợp nhất tài nguyên và xử lý giá trị bị ghi đè

Một hệ thống Java/Spring Boot thường chạy nhiều bản sao của cùng một dịch vụ trên các máy chủ, container hoặc pod khác nhau. Mỗi bản sao có thể tự thu thập thông tin về dịch vụ, phiên bản, môi trường, tiến trình và hạ tầng. Khi các nguồn này cùng đóng góp dữ liệu OpenTelemetry, chúng cần được hợp nhất thành một tập thuộc tính Resource nhất quán. Nếu cùng một khóa được khai báo ở nhiều nơi, hệ thống phải có quy tắc rõ ràng để xác định giá trị cuối cùng.

Resource (tài nguyên) mô tả thực thể tạo ra telemetry. Resource được gắn với traces, metrics và logs để backend biết dữ liệu đến từ dịch vụ nào, phiên bản nào và instance nào. Việc hợp nhất Resource vì vậy ảnh hưởng trực tiếp đến khả năng nhóm dữ liệu, truy vấn, so sánh phiên bản và điều tra sự cố.

Bài học này giải thích cấu trúc Resource, quy tắc hợp nhất, cách xử lý khóa trùng, thứ tự ưu tiên giữa cấu hình ứng dụng và Collector, cùng cách kiểm tra kết quả trong môi trường Java/Spring Boot.

## 1. Resource là gì và được dùng ở đâu?

Resource là tập các thuộc tính mô tả nguồn tạo telemetry. Một Resource có thể chứa tên dịch vụ, phiên bản, môi trường triển khai, định danh instance, thông tin host, container, Kubernetes và thông tin về SDK tạo dữ liệu.

Ví dụ, một instance của dịch vụ checkout có thể mang Resource như sau:

~~~json
{
  "service.name": "checkout-service",
  "service.namespace": "commerce",
  "service.version": "1.8.0",
  "service.instance.id": "checkout-7f8c9d",
  "deployment.environment.name": "production",
  "host.name": "node-03",
  "telemetry.sdk.name": "opentelemetry",
  "telemetry.sdk.language": "java"
}
~~~

Đây là dữ liệu minh họa. Tập thuộc tính thực tế phụ thuộc vào SDK, Java agent, resource detectors, môi trường triển khai và cấu hình của ứng dụng.

Resource có ba đặc điểm quan trọng:

- **Gắn với nguồn tạo dữ liệu:** các span, metric data point và log record do cùng một nguồn tạo ra có thể dùng chung Resource.
- **Có phạm vi rộng hơn một thao tác:** Resource mô tả service hoặc instance; span attributes mô tả một thao tác; metric attributes phân loại một phép đo.
- **Ổn định trong phạm vi instance:** Resource không nên chứa giá trị thay đổi theo từng request, chẳng hạn request ID, order ID hoặc user ID.

### 1.1. Phân biệt Resource với span và metric attributes

Ba nhóm thuộc tính có mục đích khác nhau:

| Nhóm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Resource attributes | Thành phần nào tạo ra dữ liệu? | service.name, service.version, host.name |
| Span attributes | Thao tác cụ thể đang làm gì? | http.request.method, http.route, db.system.name |
| Metric attributes | Muốn phân nhóm phép đo theo chiều nào? | http.request.method, http.response.status_code |

Ví dụ, service.name=checkout-service mô tả dịch vụ tạo telemetry nên thuộc Resource. http.route=/orders/{orderId} mô tả endpoint của một request nên thuộc span. Khi đo số request, route template có thể là metric attribute nếu cardinality được kiểm soát.

Đưa thuộc tính sai cấp làm dữ liệu khó truy vấn và có thể tăng chi phí. Không đưa request ID vào Resource vì giá trị đó thay đổi theo từng request. Không đưa service.name thành một metric label tùy chỉnh khi nó đã có thể được truy vấn từ Resource.

### 1.2. Các thuộc tính Resource thường gặp

| Thuộc tính | Ý nghĩa | Quy tắc sử dụng |
|---|---|---|
| service.name | Tên logic của dịch vụ | Giữ ổn định giữa các replica của cùng dịch vụ |
| service.namespace | Nhóm hoặc miền chứa dịch vụ | Dùng để phân biệt các dịch vụ cùng tên trong tổ chức lớn |
| service.version | Phiên bản phần mềm | Cập nhật theo bản phát hành |
| service.instance.id | Định danh một instance | Phân biệt từng bản sao đang chạy |
| deployment.environment.name | Môi trường triển khai | Dùng giá trị thống nhất như development, staging, production |
| host.name | Tên máy chủ | Phản ánh máy chủ thực sự chạy tiến trình |
| host.id | Định danh host | Phù hợp khi cần phân biệt host có tên trùng nhau |
| process.pid | ID tiến trình | Hữu ích khi điều tra tiến trình trên cùng host |
| container.id | Định danh container | Chỉ có khi môi trường hoặc detector cung cấp |
| k8s.namespace.name | Kubernetes namespace | Hữu ích khi triển khai trên Kubernetes |
| k8s.pod.name | Tên pod | Phân biệt workload instance trong Kubernetes |
| telemetry.sdk.name | Tên SDK | Cho biết thành phần tạo telemetry |
| telemetry.sdk.version | Phiên bản SDK | Hỗ trợ điều tra khác biệt do nâng cấp |

Tên thuộc tính và ý nghĩa cần tuân theo phiên bản OpenTelemetry Semantic Conventions mà hệ thống sử dụng. Một số thuộc tính có thể thay đổi tên hoặc trạng thái theo phiên bản quy ước; cần thống nhất phiên bản giữa các thành phần và tránh tự đặt tên gần giống thuộc tính chuẩn.

## 2. Nguồn tạo Resource trong một ứng dụng

Resource có thể được tạo từ nhiều nguồn. Mỗi nguồn cung cấp một phần thông tin, vì vậy cần biết nguồn nào chịu trách nhiệm cho từng thuộc tính.

### 2.1. Resource mặc định và detector

SDK hoặc instrumentation có thể tạo Resource mặc định với các thuộc tính mô tả telemetry SDK, tiến trình, host hoặc môi trường. Các detector có thể bổ sung thông tin từ hệ điều hành, container hay nền tảng điều phối.

Ví dụ:

- Detector tiến trình có thể cung cấp tên tiến trình hoặc PID.
- Detector host có thể cung cấp tên hoặc định danh máy chủ.
- Detector container có thể cung cấp container ID nếu môi trường cho phép phát hiện.
- Detector Kubernetes có thể bổ sung namespace, pod hoặc thông tin workload khi được cấu hình và có quyền truy cập cần thiết.

Không phải SDK hay bản phân phối nào cũng bật cùng một tập detector. Không nên giả định Resource mặc định luôn chứa đầy đủ thông tin container hoặc Kubernetes. Hãy kiểm tra dữ liệu đã xuất để biết thuộc tính nào thực sự có mặt.

### 2.2. Cấu hình từ môi trường

OpenTelemetry định nghĩa các biến môi trường để cấu hình Resource. Hai biến quan trọng là:

- `OTEL_SERVICE_NAME`: đặt tên logic của service.
- `OTEL_RESOURCE_ATTRIBUTES`: khai báo các Resource attributes theo dạng danh sách `key=value`, phân tách bằng dấu phẩy.

Ví dụ trên Linux:

~~~bash
export OTEL_SERVICE_NAME=checkout-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.8.0,deployment.environment.name=production"
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

`OTEL_SERVICE_NAME` là cách khai báo riêng cho `service.name`. Nếu biến này và `service.name` trong `OTEL_RESOURCE_ATTRIBUTES` cùng được đặt, giá trị từ `OTEL_SERVICE_NAME` được ưu tiên theo quy ước cấu hình OpenTelemetry.

Các thuộc tính môi trường phù hợp với thông tin thay đổi theo lần triển khai như phiên bản và môi trường. Không nên gắn cứng `service.instance.id` giống nhau cho mọi replica. Mỗi instance cần định danh riêng nếu hệ thống cần phân biệt chúng.

### 2.3. Cấu hình bằng Java system properties

Khi khởi chạy JVM, có thể truyền cấu hình tương ứng qua system properties:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=checkout-service -Dotel.resource.attributes=service.namespace=commerce,service.version=1.8.0,deployment.environment.name=production -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 -Dotel.exporter.otlp.protocol=grpc -jar app.jar
~~~

Java agent và SDK autoconfiguration đọc các giá trị cấu hình theo cơ chế của thành phần đang dùng. Với nhiều cách khởi chạy, system properties có thể được dùng để ghi đè cấu hình môi trường tương ứng. Cần kiểm tra tài liệu và phiên bản agent/SDK được triển khai khi thiết lập thứ tự ưu tiên giữa các nguồn cấu hình.

Không nên nhầm thứ tự ưu tiên của các biến cấu hình với thứ tự merge Resource. Đây là hai bước liên quan nhưng khác nhau: cấu hình xác định giá trị đầu vào cho từng nguồn; merge quyết định cách kết hợp các Resource đã được tạo.

### 2.4. Resource khai báo trực tiếp trong mã Java

Ứng dụng có thể tạo Resource với các thuộc tính nghiệp vụ ổn định và hợp nhất với Resource mặc định:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

public final class ApplicationResource {
    private ApplicationResource() {}

    public static Resource create() {
        Resource applicationResource = Resource.create(
            Attributes.of(
                AttributeKey.stringKey("service.name"),
                "checkout-service",
                AttributeKey.stringKey("service.namespace"),
                "commerce",
                AttributeKey.stringKey("service.version"),
                "1.8.0",
                AttributeKey.stringKey("deployment.environment.name"),
                "production"
            )
        );

        return Resource.getDefault().merge(applicationResource);
    }
}
~~~

Trong ví dụ, Resource mặc định được đặt bên trái và Resource do ứng dụng khai báo đặt bên phải. Nếu cả hai cùng có một khóa, giá trị từ Resource bên phải sẽ thắng. Vì vậy, service.name do ứng dụng chỉ định sẽ thay thế giá trị cùng khóa trong Resource mặc định.

Resource là đối tượng bất biến. Phương thức merge trả về một Resource mới; nó không sửa đổi Resource đầu vào. Nên tạo Resource một lần khi khởi tạo SDK và dùng nhất quán cho các provider của traces, metrics và logs.

Ví dụ gắn Resource vào provider:

~~~java
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;

Resource resource = ApplicationResource.create();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .build();
~~~

Phần cấu hình trên minh họa hai provider. Nếu ứng dụng tự quản lý Logs SDK, hãy đặt cùng Resource cho SdkLoggerProvider. Nếu dùng Java agent hoặc Spring Boot starter để quản lý SDK, nên cấu hình Resource thông qua cơ chế autoconfiguration tương ứng thay vì tạo provider thứ hai song song.

## 3. Quy tắc hợp nhất Resource

Hợp nhất Resource là thao tác kết hợp thuộc tính của hai Resource thành một Resource mới. Quy tắc quan trọng nhất là **Resource được truyền vào phương thức merge có quyền ưu tiên khi hai Resource có cùng khóa**.

Giả sử có hai Resource:

~~~text
Resource A (mặc định)
  service.name = unknown_service
  host.name = node-03
  telemetry.sdk.language = java

Resource B (ứng dụng)
  service.name = checkout-service
  service.version = 1.8.0
  deployment.environment.name = production
~~~

Khi thực hiện A.merge(B), kết quả là:

~~~text
Merged Resource
  service.name = checkout-service
  host.name = node-03
  telemetry.sdk.language = java
  service.version = 1.8.0
  deployment.environment.name = production
~~~

service.name lấy từ Resource B vì khóa này xuất hiện ở cả hai Resource. Các khóa chỉ có ở A hoặc B đều được giữ lại.

### 3.1. Thứ tự merge quyết định giá trị cuối

Với hai Resource A và B:

~~~java
Resource result1 = A.merge(B);
Resource result2 = B.merge(A);
~~~

Nếu cùng có khóa service.name nhưng giá trị khác nhau, result1 giữ giá trị từ B còn result2 giữ giá trị từ A. Đổi thứ tự merge có thể làm thay đổi dữ liệu được gửi đến backend.

| Thao tác | Giá trị service.name cuối cùng |
|---|---|
| defaultResource.merge(applicationResource) | checkout-service |
| applicationResource.merge(defaultResource) | Giá trị từ defaultResource |
| Resource A.merge(Resource B) | Giá trị từ Resource B khi khóa trùng |

Quy tắc dễ nhớ: **nguồn được merge sau có thể ghi đè nguồn đã có trước**. Khi đọc code hoặc cấu hình, hãy xác định chính xác thứ tự các Resource được ghép.

### 3.2. Khóa trùng được thay thế toàn bộ

Giả sử Resource A chứa:

~~~json
{
  "deployment.labels": ["blue", "stable"],
  "service.version": "1.8.0"
}
~~~

Resource B chứa:

~~~json
{
  "deployment.labels": ["green"],
  "service.version": "1.9.0"
}
~~~

Khi merge A với B, giá trị deployment.labels từ B thay thế giá trị từ A. OpenTelemetry không tự nối hai mảng thành ["blue", "stable", "green"]. Tương tự, một giá trị chuỗi không được ghép với một giá trị số hay một cấu trúc khác.

Vì vậy, cần xác định rõ ý nghĩa của từng khóa. Nếu một thuộc tính cần biểu diễn nhiều giá trị, hãy tạo giá trị mảng có chủ đích tại đúng nguồn chịu trách nhiệm, thay vì mong đợi phép merge tự kết hợp các giá trị.

### 3.3. Giá trị ghi đè có thể làm mất thông tin quan trọng

Ghi đè có thể hữu ích khi thay thế một giá trị mặc định bằng thông tin chính xác hơn. Tuy nhiên, ghi đè nhầm có thể khiến dữ liệu sai lệch:

- Một Collector dùng chung đặt service.name=backend cho mọi telemetry sẽ làm mất tên riêng của từng dịch vụ.
- Một biến môi trường dùng chung cho nhiều replica có thể đặt cùng service.instance.id, khiến các instance không thể phân biệt.
- Một cấu hình triển khai ghi service.version cũ có thể khiến dashboard nhóm nhầm telemetry sau khi nâng cấp.
- Một processor xóa deployment.environment.name có thể khiến dữ liệu production và staging bị trộn lẫn.

Không nên xem mọi xung đột là lỗi. Giá trị mặc định như tên service chưa xác định có thể được thay bằng giá trị rõ ràng. Nhưng nếu hai nguồn cùng khai báo service.version hoặc môi trường với giá trị khác nhau, đó có thể là dấu hiệu cấu hình không nhất quán cần điều tra.

## 4. Xử lý Resource có khóa trùng và nguồn xung đột

Trước khi quyết định ghi đè, cần xác định nguồn nào sở hữu thuộc tính và giá trị nào là đúng theo thực tế triển khai.

### 4.1. Lập quy tắc sở hữu thuộc tính

Có thể phân công nguồn dữ liệu như sau:

| Thuộc tính | Nguồn nên chịu trách nhiệm | Lý do |
|---|---|---|
| service.name | Cấu hình service hoặc nền tảng triển khai | Tên logic cần ổn định giữa các replica |
| service.namespace | Quy ước tổ chức hoặc nhóm ứng dụng | Phân loại dịch vụ theo miền |
| service.version | Pipeline phát hành hoặc artifact build | Phải phản ánh đúng phiên bản đang chạy |
| service.instance.id | Runtime hoặc nền tảng điều phối | Mỗi instance cần định danh riêng |
| deployment.environment.name | Cấu hình môi trường triển khai | Phân biệt production, staging và development |
| host.name, host.id | Host detector hoặc nền tảng hạ tầng | Phản ánh nơi tiến trình thực sự chạy |
| k8s.namespace.name, k8s.pod.name | Kubernetes detector hoặc metadata enrichment | Phản ánh vị trí workload |

Bảng này là gợi ý phân công. Trong một hệ thống cụ thể, có thể chọn nguồn khác nếu nguồn đó có dữ liệu đáng tin cậy và được quản lý thống nhất. Điều quan trọng là mỗi thuộc tính có một nguồn chịu trách nhiệm chính.

### 4.2. Không dùng một giá trị chung để ghi đè danh tính service

Collector thường nhận telemetry từ nhiều service. Nếu cấu hình processor ghi đè service.name bằng một hằng số chung, tất cả trace, metric và log sẽ bị gắn cùng tên service.

Ví dụ cấu hình sau có rủi ro khi Collector nhận dữ liệu từ nhiều ứng dụng:

~~~yaml
processors:
  resource/overwrite-service:
    attributes:
      - key: service.name
        value: backend
        action: upsert
~~~

Mọi Resource đi qua processor có thể bị đổi thành service.name=backend. Cách này chỉ phù hợp khi pipeline thực sự chỉ nhận một service có danh tính đó. Với Collector dùng chung, nên giữ service.name từ nguồn tạo telemetry và chỉ bổ sung những thuộc tính mà Collector có thẩm quyền xác định, chẳng hạn một nhãn vùng hoặc môi trường đã được kiểm chứng.

### 4.3. Dùng hành động phù hợp khi xử lý Resource ở Collector

Resource processor của OpenTelemetry Collector có thể thao tác với Resource attributes theo các action. Các action thường dùng:

| Action | Hành vi | Trường hợp sử dụng |
|---|---|---|
| insert | Thêm khóa nếu khóa chưa tồn tại | Bổ sung nhãn mặc định mà không ghi đè giá trị đã có |
| update | Chỉ thay đổi khóa đã tồn tại | Chuẩn hóa một thuộc tính đã được nguồn gửi lên |
| upsert | Thêm khóa mới hoặc ghi đè khóa đã có | Áp dụng giá trị chuẩn do Collector quản lý |
| delete | Xóa khóa | Loại bỏ thuộc tính không cần thiết hoặc không được phép lưu |
| hash | Băm giá trị theo hỗ trợ của processor | Giảm khả năng lộ trực tiếp một giá trị định danh, khi chính sách cho phép |

Ví dụ:

~~~yaml
processors:
  resource/normalize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
      - key: process.command_line
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
~~~

Ví dụ này giả định Collector có các component được tham chiếu và pipeline đã khai báo receiver, exporter phù hợp. upsert buộc môi trường thành production; chỉ dùng khi Collector thực sự có thẩm quyền xác định môi trường của toàn bộ dữ liệu trong pipeline đó. insert giữ lại giá trị namespace nếu nguồn đã gửi. delete loại bỏ trường command line nếu không cần lưu hoặc có thể chứa thông tin nhạy cảm.

Processor chỉ tác động trong pipeline được khai báo. Nếu traces, metrics và logs dùng pipeline khác nhau, cần áp dụng chính sách nhất quán cho từng pipeline. Thứ tự processor cũng quan trọng: processor chạy sau có thể nhìn thấy và tiếp tục thay đổi kết quả của processor trước.

### 4.4. Phân biệt Resource processor với attributes processor

Collector có processor dành riêng cho Resource attributes và processor xử lý attributes ở cấp span, log record hoặc metric data point. Chọn sai processor có thể khiến dữ liệu không thay đổi ở cấp mong muốn.

- Dùng **resource processor** khi muốn chuẩn hóa service.name, service.version, deployment.environment.name hoặc metadata của host.
- Dùng **attributes processor** khi muốn sửa thuộc tính của từng span hoặc log record, chẳng hạn một thuộc tính nghiệp vụ.
- Dùng **metric transform hoặc processor phù hợp** khi muốn đổi tên metric, đơn vị hoặc cấu trúc metric.

Ví dụ, xóa http.request.header.authorization khỏi span attributes là thao tác ở cấp span. Xóa process.command_line khỏi Resource là thao tác ở cấp Resource. Hãy kiểm tra đúng loại dữ liệu và vị trí thuộc tính trước khi chọn processor.

## 5. Schema URL khi hợp nhất Resource

Ngoài attributes, Resource có thể mang **schema URL**. Schema URL cho biết bộ quy ước được dùng để diễn giải các thuộc tính của Resource. Nó không phải là một Resource attribute thông thường.

Schema URL đặc biệt quan trọng khi nâng cấp OpenTelemetry Semantic Conventions hoặc khi các thành phần dùng những phiên bản schema khác nhau. Nếu hai Resource có schema URL không rỗng và khác nhau, phép merge theo quy tắc Resource không thể giữ nguyên cả hai schema; kết quả hợp nhất có schema URL rỗng. Vì vậy, không nên âm thầm ghép Resource được mô tả theo các schema không tương thích.

Khi gặp xung đột schema:

1. Xác định phiên bản Semantic Conventions mà từng nguồn đang sử dụng.
2. Kiểm tra Java agent, SDK, Collector và các thư viện instrumentation có đang dùng phiên bản tương thích hay không.
3. Chọn chiến lược nâng cấp hoặc chuyển đổi schema có kiểm soát.
4. Kiểm tra lại tên và ý nghĩa thuộc tính sau khi chuyển đổi.
5. Tránh tự gán một schema URL mới nếu dữ liệu chưa thực sự được chuyển đổi sang schema đó.

Schema URL rỗng sau khi merge không có nghĩa các thuộc tính đã được chuyển đổi tự động. Nó chỉ cho biết không thể gắn một schema URL chung theo phép merge đó. Các thành phần tiêu thụ dữ liệu vẫn cần hiểu đúng tên và ý nghĩa thuộc tính đang có.

## 6. Áp dụng quy tắc hợp nhất trong Java/Spring Boot

Một ứng dụng nên có một chính sách Resource rõ ràng để traces, metrics và logs sử dụng cùng danh tính service. Có thể kết hợp Resource mặc định với Resource do ứng dụng hoặc nền tảng cung cấp, sau đó gắn kết quả vào các provider.

### 6.1. Chọn thứ tự merge có chủ đích

Giả sử Resource detector cung cấp host và process; ứng dụng cung cấp service name, namespace và version. Khi đó:

~~~java
Resource detected = Resource.getDefault();

Resource application = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.8.0"
    )
);

Resource resource = detected.merge(application);
~~~

Đặt Resource ứng dụng ở cuối để giá trị khai báo có chủ đích của ứng dụng ghi đè giá trị cùng khóa từ Resource mặc định. Cách này cần được xem xét nếu detector đã cung cấp service.name chính xác hơn; thứ tự merge phải phản ánh nguồn được tin cậy cho thuộc tính đó.

### 6.2. Giữ Resource nhất quán giữa các tín hiệu

Nếu ứng dụng tự cấu hình SDK, hãy dùng cùng Resource cho các provider:

~~~java
Resource resource = detected.merge(application);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .build();
~~~

Khi cấu hình Logs SDK, áp dụng cùng Resource cho SdkLoggerProvider. Nếu dùng Java agent hoặc Spring Boot starter, hãy cấu hình Resource ở cấp autoconfiguration và xác minh cả ba tín hiệu nhận cùng các thuộc tính cần thiết.

Không nên vừa để agent khởi tạo provider toàn cục, vừa tự tạo provider riêng mà không có chủ đích. Hai provider có thể dùng Resource, sampler hoặc exporter khác nhau, khiến dữ liệu của cùng một ứng dụng bị phân mảnh hoặc xuất trùng.

### 6.3. Tạo instance ID đúng phạm vi

service.name nhận diện dịch vụ logic; service.instance.id nhận diện một bản sao cụ thể. Với một deployment có nhiều pod, tất cả pod thường dùng cùng service.name nhưng mỗi pod cần service.instance.id riêng.

Ví dụ:

~~~text
Pod checkout-7f8c9d
  service.name = checkout-service
  service.instance.id = checkout-7f8c9d

Pod checkout-2a4b6c
  service.name = checkout-service
  service.instance.id = checkout-2a4b6c
~~~

Không dùng hostname hoặc pod name làm service.name vì điều đó biến mỗi replica thành một service khác nhau trong backend. Cũng không đặt cùng một instance ID cố định cho toàn bộ replica. Hãy dùng metadata từ nền tảng triển khai hoặc cơ chế tạo ID phù hợp với vòng đời instance.

## 7. Kiểm tra và chẩn đoán giá trị Resource bị ghi đè

Khi backend hiển thị sai tên service, version hoặc môi trường, cần lần theo nguồn tạo Resource và từng bước xử lý.

Một quy trình kiểm tra thực tế:

1. **Kiểm tra cấu hình đầu vào.** Đọc OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES, system properties và cấu hình SDK đang có hiệu lực.
2. **Kiểm tra Resource ở ứng dụng.** Xác nhận Resource mặc định, Resource khai báo trực tiếp và thứ tự gọi merge.
3. **Kiểm tra instrumentation.** Xác định Java agent, starter hay SDK tự cấu hình đang sở hữu provider.
4. **Kiểm tra Collector.** Đọc danh sách processor theo đúng pipeline, action được áp dụng và thứ tự xử lý.
5. **Kiểm tra dữ liệu đã xuất.** So sánh Resource attributes ở traces, metrics và logs; xem chúng có giống nhau và có phản ánh đúng instance hay không.
6. **Kiểm tra schema URL.** Nếu thuộc tính có tên hoặc ý nghĩa không thống nhất, kiểm tra schema của các nguồn và phiên bản Semantic Conventions.

Bảng dưới đây liên kết biểu hiện với nguyên nhân thường gặp:

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mọi service cùng hiện một tên | Collector upsert service.name bằng hằng số | Kiểm tra resource processor dùng chung |
| service.name vẫn là tên mặc định | Resource ứng dụng được merge trước Resource mặc định | Kiểm tra thứ tự merge |
| Version cũ xuất hiện sau deploy | Biến môi trường hoặc processor ghi đè version | So sánh cấu hình runtime với pipeline |
| Các replica không phân biệt được | service.instance.id bị đặt giống nhau | Kiểm tra nguồn tạo instance ID |
| Traces và metrics có Resource khác nhau | Hai provider dùng cấu hình Resource riêng | So sánh cấu hình provider và autoconfiguration |
| Thuộc tính môi trường bị mất | Processor xóa hoặc thay đổi khóa | Kiểm tra action và thứ tự processor |
| Schema URL trở thành rỗng | Các Resource được merge có schema URL không tương thích | Kiểm tra schema URL của từng nguồn |

Khi sửa, nên thay đổi nguồn sở hữu thuộc tính hoặc processor gây ghi đè. Sau đó gửi một trace, một metric và một log thử nghiệm để xác nhận kết quả ở cả ba tín hiệu. Không chỉ kiểm tra một loại dữ liệu vì các provider hoặc pipeline có thể được cấu hình khác nhau.

## 8. Nguyên tắc thiết kế để tránh xung đột Resource

- Mỗi thuộc tính quan trọng có một nguồn chịu trách nhiệm chính.
- Dùng service.name cho danh tính logic ổn định, service.instance.id cho từng replica.
- Đặt Resource mặc định trước, sau đó merge Resource có độ ưu tiên cao hơn theo chủ đích.
- Dùng insert khi chỉ muốn bổ sung giá trị còn thiếu; dùng upsert khi có thẩm quyền thay thế giá trị hiện tại.
- Không đặt một giá trị service.name hoặc service.version chung trên Collector nhận nhiều dịch vụ.
- Không đưa dữ liệu thay đổi theo từng request vào Resource.
- Giữ các tín hiệu traces, metrics và logs cùng Resource khi chúng được tạo từ một service instance.
- Kiểm tra schema URL và phiên bản Semantic Conventions khi nâng cấp agent, SDK hoặc Collector.
- Kiểm tra dữ liệu đã xuất sau mỗi lần thay đổi thứ tự merge hoặc processor.

## 9. Checklist triển khai

- [ ] Đã xác định nguồn cung cấp service.name, service.namespace, service.version và service.instance.id.
- [ ] service.name giống nhau giữa các replica của cùng một service.
- [ ] service.instance.id phân biệt được từng instance.
- [ ] deployment.environment.name dùng tập giá trị thống nhất.
- [ ] Đã kiểm tra OTEL_SERVICE_NAME và OTEL_RESOURCE_ATTRIBUTES không mâu thuẫn.
- [ ] Đã xác nhận thứ tự merge và quy tắc ghi đè trong Java SDK.
- [ ] Resource được gắn nhất quán vào traces, metrics và logs.
- [ ] Collector dùng insert, update, upsert hoặc delete theo đúng mục đích.
- [ ] Pipeline Collector không ghi đè danh tính của nhiều service bằng một giá trị chung.
- [ ] Schema URL và Semantic Conventions tương thích giữa các thành phần.
- [ ] Đã kiểm tra Resource thực tế ở backend sau khi triển khai.

## Kết luận

Resource giúp xác định dịch vụ và instance tạo telemetry. Khi nhiều nguồn cùng cung cấp thuộc tính, thứ tự hợp nhất quyết định giá trị nào được giữ: Resource được merge sau có thể ghi đè khóa trùng từ Resource trước. Ứng dụng Java/Spring Boot cần xác định nguồn sở hữu từng thuộc tính, dùng một Resource nhất quán cho ba tín hiệu và cấu hình Collector theo đúng phạm vi dữ liệu. Nhờ vậy, backend có thể nhóm traces, metrics và logs chính xác theo service, version, môi trường và instance, đồng thời tránh việc một processor hoặc cấu hình mặc định vô tình làm sai danh tính telemetry.
