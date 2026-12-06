# Tài nguyên (resource): danh tính nguồn phát dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích resource trong mô hình dữ liệu OpenTelemetry và vai trò của nó đối với traces, metrics và logs.
- Phân biệt danh tính dịch vụ, danh tính instance và thông tin của từng thao tác.
- Chọn các thuộc tính resource phù hợp cho ứng dụng Java/Spring Boot.
- Cấu hình resource bằng biến môi trường hoặc OpenTelemetry SDK.
- Nhận biết lỗi đặt tên, cardinality, dữ liệu nhạy cảm và không nhất quán giữa các môi trường triển khai.
- Kiểm tra resource được xuất qua Collector để bảo đảm telemetry có thể nhóm và truy vấn đúng.

## 1. Resource là gì?

Resource là tập hợp các thuộc tính mô tả thực thể tạo ra telemetry. Thực thể đó thường là một dịch vụ đang chạy, một tiến trình, một container, một máy chủ hoặc một workload trên nền tảng đám mây. Resource trả lời câu hỏi: **dữ liệu này được phát ra từ đâu?**

Ví dụ, một hệ thống đặt hàng có thể chạy nhiều bản sao của dịch vụ order-service. Mỗi bản sao tạo spans, metrics và logs. Resource gắn danh tính dịch vụ, phiên bản, môi trường và instance vào telemetry để người vận hành biết dữ liệu đến từ dịch vụ nào, bản triển khai nào và tiến trình cụ thể nào.

Một resource minh họa:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: order-pod-7f9c
deployment.environment.name: production
host.name: node-03
~~~

Khi telemetry được gửi đi, resource giúp backend nhóm dữ liệu theo các chiều ổn định. Chẳng hạn, người vận hành có thể xem toàn bộ lỗi của order-service, so sánh hai phiên bản hoặc khoanh vùng một instance đang có độ trễ cao.

Resource không phải bản ghi về một yêu cầu riêng lẻ. Một yêu cầu HTTP có thể có thuộc tính method, route và status code; các thông tin này mô tả thao tác và thường thuộc về span hoặc metric. Resource mô tả nguồn phát telemetry trong suốt vòng đời của provider hoặc tiến trình tương ứng.

## 2. Resource trong mô hình dữ liệu OpenTelemetry

OpenTelemetry định nghĩa các cấu trúc dữ liệu riêng cho traces, metrics và logs. Trong mô hình truyền dữ liệu, các nhóm dữ liệu này gắn với resource để chỉ ra thực thể tạo ra chúng. Có thể hình dung:

~~~text
Resource: service.name=order-service
|
+-- Traces
|   +-- Trace A
|   |   +-- Span: POST /orders
|   |   +-- Span: inventory.reserve
|   +-- Trace B
|
+-- Metrics
|   +-- http.server.request.duration
|   +-- jvm.memory.used
|
+-- Logs
    +-- INFO: order accepted
    +-- ERROR: inventory timeout
~~~

Một resource có thể gắn với nhiều span, metric data point và log record được tạo bởi cùng nguồn phát. Khi nhiều instance của một dịch vụ xuất dữ liệu, mỗi instance thường có resource riêng do thuộc tính instance khác nhau, nhưng các resource vẫn chia sẻ danh tính dịch vụ như service.name và service.version.

Resource là một phần của ngữ cảnh telemetry, không phải một loại signal thứ tư. Ba tín hiệu chính vẫn là traces, metrics và logs; resource cung cấp thông tin về nguồn phát cho từng tín hiệu.

### 2.1. Resource và instrumentation scope

Resource và instrumentation scope đều giúp xác định nguồn gốc dữ liệu, nhưng mô tả hai đối tượng khác nhau:

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Resource | Thực thể nào phát ra telemetry? | order-service, phiên bản 2.3.1, instance order-pod-7f9c |
| Instrumentation scope | Thành phần đo đạc nào tạo ra telemetry? | Thư viện instrumentation HTTP, phiên bản thư viện cụ thể |
| Span attributes | Thao tác này có ngữ cảnh gì? | HTTP method, route, status code |
| Log attributes | Sự kiện này có thông tin gì? | error.type, mã lỗi nội bộ |
| Metric attributes | Phép đo này được phân nhóm theo chiều nào? | route chuẩn hóa, method, status |

Ví dụ, một span do instrumentation của HTTP server tạo ra vẫn thuộc resource của order-service. Scope cho biết thư viện HTTP instrumentation đã tạo span; resource cho biết dịch vụ nào đang chạy và phát ra span đó.

### 2.2. Resource có tính ổn định

Resource thường được tạo khi cấu hình SDK hoặc provider. Trong quá trình hoạt động, các thuộc tính resource nên ổn định để backend có thể nhóm dữ liệu nhất quán. Những giá trị thay đổi theo từng request như order ID, user ID hoặc request ID không phù hợp để đặt thành resource attribute.

OpenTelemetry SDK biểu diễn Resource như một đối tượng bất biến. Khi cần kết hợp thông tin từ nhiều nguồn, SDK hoặc thành phần cấu hình tạo resource mới bằng cách merge các resource đầu vào. Ứng dụng không nên thay đổi resource theo từng request; dữ liệu gắn với từng thao tác cần được đặt ở span, log hoặc metric phù hợp.

## 3. Các thuộc tính resource thường dùng

Semantic conventions của OpenTelemetry chuẩn hóa tên và ý nghĩa thuộc tính để nhiều thư viện và dịch vụ có thể trao đổi telemetry thống nhất. Một số thuộc tính resource thường gặp:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| service.name | Tên logic của dịch vụ | order-service |
| service.namespace | Nhóm hoặc namespace chứa dịch vụ | commerce |
| service.version | Phiên bản dịch vụ đang chạy | 2.3.1 |
| service.instance.id | Định danh duy nhất của một instance | order-pod-7f9c |
| deployment.environment.name | Môi trường triển khai | production |
| host.name | Tên máy chủ | node-03 |
| host.id | Định danh máy chủ | host-83a1 |
| process.pid | ID tiến trình | 1842 |
| process.runtime.name | Tên runtime | Java |
| process.runtime.version | Phiên bản runtime | 21.0.2 |
| container.id | Định danh container | container-abc123 |
| k8s.namespace.name | Namespace Kubernetes | commerce-prod |
| k8s.pod.name | Tên pod Kubernetes | order-service-7f9c |
| cloud.provider | Nhà cung cấp cloud | aws |
| cloud.region | Vùng cloud | ap-southeast-1 |

Không phải ứng dụng nào cũng cần tất cả thuộc tính này. Chỉ thu thập các trường có ích cho truy vấn, phân tích hoặc vận hành. Một ứng dụng chạy trực tiếp trên máy ảo có thể cần service, process và host attributes; ứng dụng chạy trong Kubernetes có thể cần thêm container và Kubernetes attributes.

### 3.1. service.name — tên dịch vụ logic

service.name là thuộc tính quan trọng để xác định dịch vụ. Giá trị cần ổn định giữa các instance thuộc cùng một dịch vụ. Ví dụ, tất cả bản sao xử lý đơn hàng đều dùng order-service, dù mỗi bản sao có pod name hoặc instance ID khác nhau.

Không nên đặt service.name thành:

- Tên pod hoặc container riêng lẻ, vì mỗi lần scale hoặc triển khai có thể tạo tên mới.
- Tên host của máy chạy, vì nhiều dịch vụ có thể cùng chạy trên một máy.
- URL hoặc route của request, vì mỗi request có thể truy cập endpoint khác nhau.
- ID người dùng hoặc tenant, vì đây không phải danh tính dịch vụ.

Tên dịch vụ nên được thống nhất giữa môi trường phát triển, kiểm thử và production. Nếu cần phân biệt môi trường, dùng deployment.environment.name thay vì tạo một service.name khác nhau cho từng môi trường.

### 3.2. service.namespace — nhóm dịch vụ

service.namespace giúp nhóm các dịch vụ có liên quan hoặc cùng thuộc một miền hệ thống. Ví dụ, commerce có thể chứa order-service, inventory-service và payment-service. Namespace giúp tránh nhầm lẫn khi nhiều nhóm dùng tên dịch vụ giống nhau trong các hệ thống độc lập.

Namespace ở đây là thuộc tính tổ chức của dịch vụ, không đồng nghĩa với Java package, Kubernetes namespace hoặc namespace của hệ điều hành. Nếu cần mô tả Kubernetes namespace, dùng thuộc tính Kubernetes tương ứng.

### 3.3. service.version — phiên bản đang chạy

service.version cho biết phiên bản của dịch vụ phát ra telemetry. Giá trị này hữu ích khi so sánh hành vi trước và sau triển khai, phát hiện lỗi chỉ xuất hiện ở một bản phát hành hoặc kiểm tra tác động của thay đổi mã nguồn.

Nên dùng một quy ước phiên bản thống nhất, chẳng hạn phiên bản release hoặc build version được tổ chức quản lý. Tránh đưa commit hash đầy đủ hoặc giá trị thay đổi theo từng request vào nhãn metric nếu điều đó tạo cardinality lớn. Có thể dùng version ngắn gọn, ổn định theo lần phát hành.

### 3.4. service.instance.id — danh tính của instance

service.instance.id phân biệt một instance cụ thể trong các bản sao của cùng dịch vụ. Giá trị cần duy nhất trong phạm vi phù hợp và không thay đổi trong vòng đời của instance. Ví dụ, mỗi pod của order-service có một instance ID riêng, nhưng tất cả vẫn dùng chung service.name.

Định danh instance giúp khoanh vùng một pod có tỷ lệ lỗi cao hoặc so sánh phân bố tải giữa các bản sao. Khi instance bị thay thế, ID mới giúp phân biệt tiến trình mới với tiến trình cũ.

Không dùng service.instance.id như một nhãn metric không giới hạn nếu hệ thống có số lượng instance biến động rất lớn. Cân nhắc mục đích truy vấn và chi phí cardinality trước khi dùng thuộc tính này trên mọi metric.

### 3.5. deployment.environment.name — môi trường triển khai

Thuộc tính này mô tả môi trường mà dịch vụ đang chạy, ví dụ development, staging hoặc production. Giá trị cần dùng nhất quán giữa các dịch vụ để dashboard và truy vấn có thể lọc theo môi trường.

Không nên đưa tên máy, tên cluster hoặc tên pod vào trường môi trường. Những thông tin đó mô tả hạ tầng triển khai và có thuộc tính riêng.

## 4. Chọn resource theo môi trường chạy

Một dịch vụ Java/Spring Boot có thể chạy trên máy phát triển, máy ảo, container hoặc Kubernetes. Resource nên phản ánh danh tính logic của dịch vụ và thêm thông tin hạ tầng khi thông tin đó giúp chẩn đoán.

### 4.1. Chạy trực tiếp trên máy hoặc máy ảo

Ví dụ resource cho dịch vụ chạy như một tiến trình Java:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: order-vm-03
deployment.environment.name: production
host.name: app-node-03
process.runtime.name: Java
process.runtime.version: 21.0.2
~~~

Các trường service nhận diện dịch vụ; host và process bổ sung thông tin về nơi tiến trình đang chạy. Nếu máy chủ chạy nhiều ứng dụng, service.name vẫn phải phân biệt từng dịch vụ logic.

### 4.2. Chạy trong container

Trong môi trường container, mỗi bản sao thường có container ID riêng. Resource có thể chứa service.name, service.version, service.instance.id cùng container.id. Tên container hoặc ID container hỗ trợ khoanh vùng sự cố, nhưng không nên thay thế service.name.

Nếu container được tạo lại, container ID có thể thay đổi. Đây là hành vi bình thường; hệ thống vẫn nhóm các bản sao theo cùng service.name và có thể so sánh theo service.version.

### 4.3. Chạy trên Kubernetes

Kubernetes cung cấp ngữ cảnh như cluster, namespace, pod, node và container. Các resource detector có thể thu thập một số thuộc tính này từ môi trường chạy hoặc metadata API.

Ví dụ:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: 8a17f0d2-7f9c-4a4d-8f9c-3b6e7a9c12ab
deployment.environment.name: production
k8s.namespace.name: commerce-prod
k8s.pod.name: order-service-7f9c
k8s.node.name: worker-03
container.id: 5f4d...
~~~

Thông tin pod và node giúp điều tra sự cố ở tầng hạ tầng. Tuy nhiên, tên pod có thể thay đổi sau khi rollout hoặc reschedule; service.name và service.version vẫn là các chiều nhóm chính cho dịch vụ.

Resource detector Kubernetes hoặc cloud có thể cần quyền đọc metadata. Chỉ cấp quyền tối thiểu cần thiết; kiểm tra dữ liệu detector trả về và không cho phép telemetry chứa token service account hoặc secret của workload.

### 4.4. Chạy trên cloud

Cloud resource attributes có thể mô tả provider, region, availability zone, account hoặc resource đang chạy. Những thông tin này hữu ích khi so sánh độ trễ giữa các vùng hoặc điều tra một node thuộc một khu vực cụ thể.

Chỉ thu thập metadata cloud cần thiết. Một số trường có thể tiết lộ cấu trúc tài khoản, tên dự án hoặc topology nội bộ. Cần xem xét quyền truy cập backend và chính sách dữ liệu trước khi xuất chúng.

## 5. Cấu hình resource trong Java/Spring Boot

Có thể cấu hình resource bằng biến môi trường khi dùng OpenTelemetry Java agent hoặc bằng SDK khi ứng dụng tự quản lý provider. Với Spring Boot, Java agent thường là điểm khởi đầu thuận tiện vì có thể instrument các framework và thư viện được hỗ trợ.

### 5.1. Cấu hình bằng biến môi trường

Ví dụ cấu hình khi chạy ứng dụng:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.3.1,deployment.environment.name=staging,service.instance.id=order-local-01"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export JAVA_TOOL_OPTIONS="-javaagent:/otel/opentelemetry-javaagent.jar"
~~~

OTEL_SERVICE_NAME đặt tên dịch vụ. OTEL_RESOURCE_ATTRIBUTES truyền các cặp key=value phân tách bằng dấu phẩy. Các biến endpoint và protocol cấu hình đích xuất telemetry. Ví dụ trên dùng OTLP/HTTP; endpoint và giao thức phải khớp với receiver đang mở trên Collector.

Trong môi trường production, không nên dùng endpoint HTTP không mã hóa qua mạng không tin cậy. Hãy cấu hình TLS, xác thực và secret theo nền tảng triển khai. Nếu giá trị thuộc tính chứa ký tự đặc biệt, cần tuân theo quy tắc mã hóa của cấu hình OpenTelemetry thay vì tự ý thêm dấu phẩy hoặc dấu bằng vào chuỗi.

OTEL_SERVICE_NAME là cách cấu hình trực tiếp cho service.name và có độ ưu tiên cao hơn việc đặt service.name trong OTEL_RESOURCE_ATTRIBUTES. Vì vậy, hãy đặt tên dịch vụ ở một nơi rõ ràng và tránh cấu hình mâu thuẫn giữa hai biến.

### 5.2. Cấu hình resource bằng OpenTelemetry SDK

Khi ứng dụng quản lý OpenTelemetry SDK trực tiếp, có thể tạo Resource và gắn nó vào provider. Ví dụ rút gọn:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

public final class TelemetryConfiguration {
    public SdkTracerProvider createTracerProvider() {
        Resource applicationResource = Resource.create(
            Attributes.of(
                AttributeKey.stringKey("service.name"), "order-service",
                AttributeKey.stringKey("service.namespace"), "commerce",
                AttributeKey.stringKey("service.version"), "2.3.1",
                AttributeKey.stringKey("deployment.environment.name"), "staging"
            )
        );

        Resource resource = Resource.getDefault().merge(applicationResource);

        return SdkTracerProvider.builder()
            .setResource(resource)
            .build();
    }
}
~~~

Đoạn mã minh họa việc tạo resource từ các thuộc tính của ứng dụng, kết hợp với resource mặc định rồi gắn vào SdkTracerProvider. Trong ứng dụng thực tế, provider cần được đăng ký và quản lý vòng đời đúng cách; đồng thời cần cấu hình exporter, sampler và shutdown để flush dữ liệu khi ứng dụng dừng.

Nếu dùng Spring Boot starter hoặc Java agent, hãy kiểm tra cơ chế cấu hình mà thành phần đó cung cấp trước khi tự tạo thêm provider. Tạo nhiều provider ngoài dự kiến có thể khiến telemetry bị chia thành các luồng cấu hình khác nhau hoặc làm mất khả năng dùng chung context.

## 6. Resource detector và cách kết hợp thuộc tính

Resource detector là thành phần phát hiện thông tin về môi trường chạy để bổ sung vào resource. Detector có thể đọc biến môi trường, thuộc tính hệ thống, metadata của container, Kubernetes hoặc cloud.

Ví dụ, ứng dụng có thể tự khai báo service.name và service.version; detector bổ sung host.name, process.runtime.version hoặc thông tin pod. Khi kết hợp, cần xác định nguồn nào chịu trách nhiệm cho từng thuộc tính để tránh giá trị không nhất quán.

Một quy trình cấu hình hợp lý:

1. Khai báo danh tính logic của dịch vụ bằng service.name và service.namespace nếu cần.
2. Khai báo service.version và deployment.environment.name từ quy trình build/deploy.
3. Sinh service.instance.id cho mỗi instance theo vòng đời của workload.
4. Bật các detector cần thiết cho process, host, container, Kubernetes hoặc cloud.
5. Kiểm tra kết quả resource sau khi merge để phát hiện thuộc tính trùng hoặc giá trị sai.
6. Chỉ xuất các trường được phép và có ích cho vận hành.

Thứ tự merge có thể ảnh hưởng đến giá trị cuối cùng khi hai resource chứa cùng một key. Cần kiểm tra quy tắc của SDK, Java agent hoặc distro đang dùng; không giả định rằng mọi detector đều có cùng độ ưu tiên. Một chính sách rõ ràng nên chỉ định một nguồn có thẩm quyền cho từng thuộc tính quan trọng.

## 7. Resource, semantic conventions và schema URL

Semantic conventions quy định tên, kiểu dữ liệu và ý nghĩa của các thuộc tính phổ biến. Khi dịch vụ dùng chung quy ước, backend có thể nhóm và truy vấn dữ liệu nhất quán. Ví dụ, service.name cần cùng một ý nghĩa ở trace, metric và log; deployment.environment.name cần biểu diễn môi trường triển khai chứ không phải vùng cloud.

Các semantic conventions được phát triển và cập nhật theo phiên bản. Trong quá trình chuyển đổi, một số thuộc tính có thể được đổi tên hoặc đánh dấu deprecated. Không nên đổi tên tùy tiện theo sở thích của từng nhóm. Hãy xác định phiên bản conventions mà thư viện và backend hỗ trợ, sau đó lập kế hoạch chuyển đổi có kiểm soát.

Schema URL có thể gắn với Resource để chỉ ra schema mô tả cấu trúc và ý nghĩa của các thuộc tính. Thông tin này giúp thành phần xử lý hiểu cách diễn giải dữ liệu và hỗ trợ chuyển đổi khi schema thay đổi. Schema URL không thay thế giá trị thuộc tính; nó cung cấp thông tin về quy ước schema áp dụng cho resource.

Khi nâng cấp Java agent, SDK hoặc semantic conventions, cần kiểm tra:

- Thuộc tính nào được thêm, đổi tên hoặc đánh dấu deprecated?
- Backend và dashboard có hiểu tên thuộc tính mới không?
- Có cần chuyển đổi dữ liệu ở Collector trong giai đoạn tương thích không?
- Các truy vấn và cảnh báo hiện có có bị ảnh hưởng không?

## 8. Resource và cardinality

Resource attributes thường được gắn với mọi telemetry của một instance. Nếu một thuộc tính thay đổi quá thường xuyên, backend có thể phải tạo nhiều nhóm dữ liệu hoặc chuỗi thời gian mới.

Ví dụ:

- service.name có số giá trị nhỏ, ổn định theo số dịch vụ.
- service.version có số giá trị tăng theo các lần phát hành, thường có thể kiểm soát.
- service.instance.id thay đổi theo instance; số lượng có thể lớn ở hệ thống autoscaling.
- request.id, user.id và order.id thay đổi theo từng thao tác, không phù hợp làm resource attribute.

Đặc biệt với metrics, resource attributes có thể được chuyển thành nhãn hoặc dimensions trong backend. Nếu instance ID hoặc pod name tạo ra quá nhiều chuỗi thời gian, chi phí ingest và truy vấn sẽ tăng. Hãy đánh giá tác động trên backend thực tế và chọn các thuộc tính cần thiết cho từng loại metric.

Không phải thuộc tính cardinality cao nào cũng cần loại bỏ khỏi mọi tín hiệu. Trace và log có thể cần định danh để điều tra một yêu cầu cụ thể, nhưng cần cân nhắc cách lập chỉ mục và thời hạn lưu. Nguyên tắc là đặt thông tin ở đúng cấp dữ liệu và chỉ dùng khi có mục tiêu truy vấn rõ ràng.

## 9. Bảo mật và quyền riêng tư của resource

Resource có thể tiết lộ thông tin về hạ tầng, môi trường, phiên bản và cấu trúc triển khai. Vì vậy, resource cũng cần tuân theo chính sách bảo mật telemetry.

Không đưa các thông tin sau vào resource:

- Mật khẩu, token, API key hoặc credential.
- Secret của Kubernetes hoặc nội dung biến môi trường nhạy cảm.
- Thông tin cá nhân của người dùng.
- ID đơn hàng, session hoặc request thay đổi theo từng thao tác.
- Nội dung cấu hình nội bộ không cần cho quan sát.

Chỉ bật detector có quyền truy cập metadata cần thiết. Nếu detector cần gọi metadata service, giới hạn quyền mạng và quyền truy cập. Khi dùng Collector để chuẩn hóa hoặc lọc resource, cần kiểm tra chính sách áp dụng cho cả traces, metrics và logs để tránh chỉ lọc một tín hiệu.

## 10. Kiểm tra resource đã xuất

Sau khi cấu hình resource, không nên chỉ kiểm tra biến môi trường hoặc file cấu hình. Cần kiểm tra dữ liệu thực tế mà Collector nhận được và backend lưu lại.

Một quy trình kiểm tra:

1. Khởi động một instance Java/Spring Boot trong môi trường thử nghiệm.
2. Gửi một vài request để tạo spans, metrics và logs.
3. Dùng Collector debug exporter hoặc công cụ kiểm tra phù hợp để xem resource đi kèm dữ liệu.
4. Xác nhận service.name và service.version đúng với ứng dụng đang chạy.
5. Khởi động hai instance cùng dịch vụ và xác nhận service.name giống nhau nhưng service.instance.id khác nhau.
6. Kiểm tra deployment.environment.name đúng với môi trường hiện tại.
7. Xác nhận resource attributes xuất hiện nhất quán trong traces, metrics và logs.
8. Kiểm tra không có token, secret hoặc dữ liệu cá nhân trong resource.

Ví dụ kết quả mong đợi:

| Instance | service.name | service.version | service.instance.id | environment |
|---|---|---|---|---|
| Bản sao A | order-service | 2.3.1 | order-pod-a | production |
| Bản sao B | order-service | 2.3.1 | order-pod-b | production |

Kết quả cho thấy hai instance cùng thuộc một dịch vụ và phiên bản, nhưng có danh tính instance riêng. Nếu service.name khác nhau giữa hai bản sao, dashboard có thể coi chúng là hai dịch vụ độc lập. Nếu instance ID giống nhau, người vận hành có thể không phân biệt được nguồn phát của telemetry.

## 11. Những lỗi thường gặp khi thiết kế resource

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng pod name làm service.name | Mỗi pod bị coi là một dịch vụ khác nhau | Dùng tên dịch vụ logic ổn định; đặt pod ở thuộc tính Kubernetes |
| Không khai báo service.version | Khó so sánh hành vi giữa các lần phát hành | Lấy phiên bản từ build hoặc deployment metadata |
| Dùng cùng service.instance.id cho mọi bản sao | Không xác định được instance phát sinh lỗi | Sinh ID riêng cho mỗi instance |
| Đặt request ID hoặc user ID vào resource | Resource thay đổi liên tục và làm tăng cardinality | Đặt ngữ cảnh request ở span hoặc log khi phù hợp |
| Dùng giá trị môi trường không nhất quán | Truy vấn production/staging bị phân mảnh | Chuẩn hóa deployment.environment.name |
| Bật detector quá rộng | Thu thập metadata không cần thiết hoặc nhạy cảm | Chỉ bật detector có mục đích và quyền tối thiểu |
| Cấu hình service.name ở nhiều nơi mâu thuẫn | Khó dự đoán giá trị cuối cùng | Chọn một nguồn cấu hình có thẩm quyền và kiểm tra kết quả |
| Không kiểm tra resource tại Collector/backend | Sai cấu hình tồn tại mà không được phát hiện | Xác minh telemetry thực tế sau khi triển khai |

## 12. Nguyên tắc xây dựng danh tính resource

Khi triển khai OpenTelemetry cho Java/Spring Boot, hãy xác định danh tính dịch vụ trước khi instrument chi tiết. service.name cần ổn định giữa các bản sao; service.namespace giúp tổ chức các nhóm dịch vụ; service.version cho biết bản phát hành; service.instance.id phân biệt từng tiến trình hoặc workload; deployment.environment.name cho biết môi trường.

Sau đó, bổ sung thông tin process, host, container, Kubernetes hoặc cloud khi chúng giúp giải thích vị trí và điều kiện chạy. Dùng semantic conventions để thống nhất tên thuộc tính, kiểm tra schema và detector theo phiên bản thư viện, đồng thời kiểm soát cardinality và dữ liệu nhạy cảm.

Cuối cùng, xác minh resource trong telemetry đã được Collector nhận và backend truy vấn được. Khi resource nhất quán trên traces, metrics và logs, đội vận hành có thể nhóm dữ liệu theo dịch vụ, so sánh phiên bản, khoanh vùng instance và điều tra sự cố xuyên dịch vụ với ngữ cảnh đáng tin cậy.

## Kết luận

Resource là danh tính của thực thể phát ra telemetry. Nó giúp xác định dịch vụ, phiên bản, instance, môi trường và hạ tầng liên quan đến traces, metrics và logs. Một resource được thiết kế tốt cần ổn định, dùng semantic conventions nhất quán, có nguồn cấu hình rõ ràng và chỉ chứa thuộc tính có ích, an toàn. Trong Java/Spring Boot, resource có thể được cấu hình bằng biến môi trường, SDK hoặc detector của môi trường chạy; kết quả cần được kiểm tra tại Collector và backend để bảo đảm mọi tín hiệu đều mang đúng ngữ cảnh.
