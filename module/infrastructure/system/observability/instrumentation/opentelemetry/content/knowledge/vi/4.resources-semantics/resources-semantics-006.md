# Resource detector và dữ liệu phát hiện từ môi trường

OpenTelemetry gắn `Resource` vào telemetry để mô tả thực thể phát ra dữ liệu. Resource trả lời những câu hỏi như: dịch vụ nào tạo span này, instance nào đang chạy, ứng dụng ở môi trường nào, workload thuộc container hoặc cụm Kubernetes nào và đang chạy trên nền tảng cloud nào. Các detector thu thập thông tin đó từ cấu hình hoặc môi trường thực thi để traces, metrics và logs có thể được phân nhóm và đối chiếu nhất quán.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Resource là nền tảng để liên kết telemetry của ứng dụng Java/Spring Boot với hạ tầng triển khai. Bài này trình bày cách phân biệt Resource với thuộc tính của span/metric/log, các nhóm dữ liệu thường được detector phát hiện, cách cấu hình và hợp nhất Resource trong Java, cũng như cách kiểm chứng và bảo vệ dữ liệu môi trường.

## 1. Resource mô tả thực thể phát ra telemetry

Một Resource là tập thuộc tính gắn với thực thể tạo ra telemetry. Với một tiến trình Spring Boot, Resource thường mô tả service và instance đang chạy. Khi SDK tạo span, ghi metric hoặc xuất log, dữ liệu mang Resource của provider tương ứng.

Ví dụ, một request đi qua `checkout-api` có thể tạo nhiều span, một số phép đo và nhiều log. Các bản ghi đó có thể có những thuộc tính hoạt động khác nhau, nhưng đều gắn với Resource xác định dịch vụ và instance `checkout-api` đã phát ra chúng.

```mermaid
flowchart TD
    A[Environment and deployment metadata] --> B[Resource detectors]
    C[Explicit service configuration] --> D[Resource merge]
    B --> D
    D --> E[Resource]
    E --> F[TracerProvider]
    E --> G[MeterProvider]
    E --> H[LoggerProvider]
    F --> I[Spans]
    G --> J[Metrics]
    H --> K[Log records]
```

Resource thường được xác định khi khởi tạo SDK và ổn định trong vòng đời của tiến trình. Nó không phải nơi lưu dữ liệu thay đổi theo từng request. Chẳng hạn, `service.name` và `service.version` phù hợp với Resource; `http.request.method`, `http.response.status_code` hoặc kết quả một thao tác phù hợp hơn với thuộc tính của span hay metric.

### 1.1. Phân biệt Resource với span, metric và log attributes

| Vị trí | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Resource attributes | Thực thể nào phát ra telemetry? | `service.name=checkout-api`, `service.version=2.8.0` |
| Span attributes | Hoạt động cụ thể đã làm gì? | `http.request.method=POST`, `db.system.name=postgresql` |
| Metric attributes | Phép đo thuộc nhóm nào? | `http.request.method=GET`, `outcome=success` |
| Log attributes | Sự kiện này có ngữ cảnh nào? | `event.name=payment.declined`, `error.type=TimeoutException` |

Không đưa `request.id`, `user.id`, `order.id` hoặc URL động vào Resource. Các giá trị này thay đổi theo request hoặc thực thể nghiệp vụ, làm Resource thay đổi liên tục và gây ra số lượng nhóm dữ liệu lớn. Nếu cần điều tra một request, hãy dùng span hoặc log với chính sách dữ liệu phù hợp.

## 2. Những thuộc tính Resource thường dùng

OpenTelemetry Semantic Conventions định nghĩa tên thuộc tính và ý nghĩa chung để các thư viện, detector và backend hiểu thống nhất. Những thuộc tính sau thường hữu ích khi quan sát ứng dụng Java/Spring Boot.

### 2.1. Danh tính dịch vụ

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên logic ổn định của dịch vụ | `checkout-api` |
| `service.namespace` | Nhóm hoặc miền chứa dịch vụ | `commerce` |
| `service.version` | Phiên bản ứng dụng | `2.8.0` |
| `service.instance.id` | Định danh duy nhất của một instance | `checkout-api-7f9c8d6b5c-k4m2p` |
| `deployment.environment.name` | Môi trường triển khai | `production` |

`service.name` nên giữ nguyên giữa các replica của cùng một dịch vụ. `service.instance.id` phân biệt từng replica hoặc tiến trình. Khi chạy nhiều pod, mỗi instance cần ID riêng; nếu mọi replica dùng cùng `service.instance.id`, backend có thể gộp các nguồn phát dữ liệu vốn cần phân biệt.

Không dùng tên pod làm `service.name`, vì pod thường thay đổi khi triển khai hoặc autoscale. Có thể dùng pod name hoặc một ID instance phù hợp cho `service.instance.id` nếu giá trị đó duy nhất trong phạm vi cần quan sát.

### 2.2. Thông tin tiến trình và runtime

Detector có thể thu thập một số thuộc tính như:

- `process.pid`: PID của tiến trình.
- `process.executable.name`: tên executable.
- `process.command`: lệnh khởi chạy, nếu môi trường cho phép đọc.
- `process.runtime.name`: tên runtime, ví dụ JVM.
- `process.runtime.version`: phiên bản runtime.
- `process.runtime.description`: mô tả runtime.

Các thuộc tính này giúp phân biệt khác biệt giữa những instance chạy phiên bản JVM hoặc cách khởi chạy khác nhau. Tuy nhiên, command line có thể chứa tham số nhạy cảm nếu hệ thống truyền secret sai cách; cần xem xét nội dung trước khi xuất.

### 2.3. Thông tin host và hệ điều hành

Host và OS detector có thể cung cấp thông tin về máy chủ hoặc node mà tiến trình đang chạy:

- `host.name`, `host.id`, `host.arch` và các thuộc tính CPU liên quan.
- `os.type`, `os.description`, `os.name` hoặc `os.version` tùy detector và convention được hỗ trợ.

Trong môi trường container, host có thể là node của cluster chứ không phải container. Vì vậy, cần hiểu nguồn detector đang đọc: thông tin từ hệ điều hành của node và thông tin của container là hai lớp danh tính khác nhau.

### 2.4. Thông tin container

Khi ứng dụng chạy trong container, detector tương thích có thể nhận diện container runtime, container ID hoặc image đang chạy. Các thuộc tính thường gặp thuộc nhóm `container.*`, chẳng hạn tên image, tag hoặc ID.

Container ID có thể thay đổi mỗi lần rollout hoặc restart. Đây thường là dữ liệu nhận diện instance triển khai, không phải tên logic ổn định của service. Image name/tag có thể giúp xác định bản phát hành, nhưng không thay thế `service.version` nếu ứng dụng có quy ước version riêng.

### 2.5. Thông tin Kubernetes

Trong Kubernetes, Resource có thể chứa metadata của cluster và workload, ví dụ:

- `k8s.cluster.name`: tên cluster.
- `k8s.namespace.name`: namespace.
- `k8s.pod.name` và `k8s.pod.uid`: danh tính pod.
- `k8s.deployment.name`, `k8s.statefulset.name` hoặc các thuộc tính workload tương ứng.
- Thuộc tính node hoặc container nếu detector có thể truy cập metadata đó.

Detector có thể lấy dữ liệu qua Kubernetes API, service account hoặc thông tin được đưa vào container bằng Downward API. Cần cấp đúng quyền đọc metadata cần thiết; không cấp quyền rộng cho ứng dụng chỉ để thu thập telemetry. Nếu dùng Downward API, cần xác định rõ biến môi trường hoặc file mount nào được đưa vào pod spec.

### 2.6. Thông tin cloud

Cloud detector có thể nhận diện provider, account, region, availability zone hoặc nền tảng chạy ứng dụng. Các nhóm thuộc tính thường gặp gồm `cloud.provider`, `cloud.account.id`, `cloud.region`, `cloud.availability_zone` và `cloud.platform`.

Thông tin cloud giúp so sánh độ trễ hoặc lỗi giữa các vùng, tài khoản và nền tảng triển khai. Một số detector đọc metadata service của nhà cung cấp cloud; điều này phụ thuộc mạng, quyền truy cập và môi trường thực tế. Không nên giả định detector cloud hoạt động khi ứng dụng chạy local hoặc metadata endpoint bị chặn.

## 3. Resource detector hoạt động như thế nào?

Resource detector là thành phần tìm thông tin về môi trường thực thi rồi chuyển kết quả thành Resource attributes. Tùy cách triển khai, dữ liệu có thể đến từ cấu hình, biến môi trường, hệ điều hành, container runtime, Kubernetes API hoặc cloud metadata endpoint.

Một quy trình khái quát:

1. SDK hoặc cơ chế autoconfigure khởi tạo các Resource mặc định.
2. Những detector được bật đọc dữ liệu từ nguồn tương ứng.
3. Các Resource thu được được hợp nhất theo quy tắc precedence của cấu hình và thứ tự merge.
4. Resource cuối cùng được gắn vào các provider để spans, metrics và logs dùng chung danh tính nguồn phát.

Không phải mọi detector đều được bật trong mọi cách đóng gói. Java agent, Spring Boot starter, SDK autoconfigure và SDK khởi tạo thủ công có thể cung cấp tập detector hoặc cơ chế kích hoạt khác nhau. Detector còn phụ thuộc quyền đọc metadata và môi trường triển khai. Cần kiểm tra khả năng của đúng phiên bản đang dùng thay vì cho rằng chỉ cần thêm SDK là mọi thông tin host, container, Kubernetes và cloud tự xuất hiện.

### 3.1. Các nguồn dữ liệu phổ biến

| Nguồn | Ví dụ dữ liệu | Cách detector có thể truy cập |
|---|---|---|
| Cấu hình ứng dụng | Tên service, version, environment | Properties hoặc biến môi trường |
| JVM và process | PID, runtime, executable | JVM/system properties và thông tin tiến trình |
| OS và host | OS, kiến trúc, hostname | API hệ điều hành hoặc file hệ thống |
| Container | Container ID, image | Runtime metadata hoặc file/cgroup được mount |
| Kubernetes | Cluster, namespace, pod, workload | Downward API hoặc Kubernetes API |
| Cloud | Provider, region, zone, account | Metadata endpoint của cloud provider |

Mỗi nguồn có giới hạn riêng. Ví dụ, container có thể che một phần thông tin host; Kubernetes API có thể bị giới hạn bởi RBAC; cloud metadata có thể không truy cập được do chính sách mạng. Nếu detector không đọc được dữ liệu, Resource có thể thiếu thuộc tính đó. Ứng dụng cần hoạt động được khi một detector tùy chọn không có dữ liệu, đồng thời ghi nhận cấu hình hoặc chẩn đoán phù hợp.

### 3.2. Detector ở SDK và detector ở Collector

Có thể phát hiện Resource ở hai vị trí:

- **Trong tiến trình ứng dụng:** Java agent hoặc SDK autoconfigure đọc metadata lúc khởi động và gắn Resource vào telemetry trước khi export.
- **Tại OpenTelemetry Collector:** receiver nhận telemetry, sau đó processor như `resourcedetection` có thể bổ sung metadata của host, container, Kubernetes hoặc cloud theo cấu hình Collector.

Detector trong SDK biết rõ process và runtime của ứng dụng. Collector có thể có quyền truy cập metadata hạ tầng rộng hơn và tập trung chính sách tại một nơi. Khi chọn vị trí, hãy xác định thành phần nào thực sự nhìn thấy metadata cần thu thập và có quyền truy cập hợp lệ.

Nếu cả SDK và Collector cùng thêm một thuộc tính, cần kiểm soát thứ tự ghi đè để tránh giá trị không nhất quán. Ví dụ, `host.name` do ứng dụng phát hiện có thể mô tả node chạy container, trong khi một thuộc tính cùng tên do Collector phát hiện lại đến từ môi trường Collector. Hãy xác minh ý nghĩa của từng giá trị trước khi hợp nhất.

## 4. Cấu hình Resource trong Java/Spring Boot

Với Spring Boot starter hoặc Java agent có hỗ trợ autoconfigure, có thể cấu hình các thuộc tính cơ bản bằng properties hoặc biến môi trường. Ví dụ trong `application.properties`:

```properties
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

Hoặc khai báo trong môi trường chạy:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` đặt tên service. `OTEL_RESOURCE_ATTRIBUTES` truyền thêm cặp key-value cho Resource. Cấu hình qua biến môi trường thuận tiện khi cùng một artifact được triển khai ở nhiều môi trường; pipeline triển khai có thể cung cấp namespace, version và environment phù hợp mà không phải sửa mã nguồn.

### 4.1. Tạo Resource tường minh khi khởi tạo SDK thủ công

Khi tự khởi tạo SDK, ứng dụng có thể tạo Resource chứa các thuộc tính đã được xác định từ cấu hình triển khai rồi merge với Resource mặc định:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource applicationResource = Resource.create(Attributes.of(
    AttributeKey.stringKey("service.name"), "checkout-api",
    AttributeKey.stringKey("service.namespace"), "commerce",
    AttributeKey.stringKey("service.version"), "2.8.0",
    AttributeKey.stringKey("deployment.environment.name"), "production",
    AttributeKey.stringKey("service.instance.id"), instanceId
));

Resource resource = Resource.getDefault().merge(applicationResource);
```

`instanceId` cần được lấy từ nguồn cấu hình hoặc môi trường có bảo đảm duy nhất cho từng instance. Ví dụ trên minh họa việc tạo và hợp nhất Resource; trong ứng dụng thực tế, dùng cùng Resource cho `SdkTracerProvider`, `SdkMeterProvider` và `SdkLoggerProvider` để ba tín hiệu có chung danh tính service.

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .build();
```

`Resource.getDefault()` cung cấp Resource mặc định của SDK. Điều đó không đồng nghĩa mọi detector hạ tầng đã được chạy. Với SDK khởi tạo thủ công, cần chủ động cấu hình hoặc gọi cơ chế detector phù hợp nếu muốn bổ sung metadata từ container, Kubernetes hay cloud. Khi dùng starter/agent, hãy để cơ chế autoconfigure đang sở hữu SDK quản lý detector theo cấu hình của nó.

### 4.2. Merge và precedence

Một Resource cuối cùng thường được hợp nhất từ nhiều lớp:

1. Thuộc tính mặc định do SDK cung cấp.
2. Thuộc tính process, host, OS hoặc detector môi trường.
3. Thuộc tính do nền tảng triển khai cung cấp.
4. Thuộc tính service được cấu hình rõ ràng cho ứng dụng.

Khi hai Resource có cùng key, giá trị từ Resource được merge vào sau có thể ghi đè giá trị trước theo quy tắc merge của SDK. Vì vậy thứ tự hợp nhất có ý nghĩa. Trong ví dụ Java, `Resource.getDefault().merge(applicationResource)` cho phép giá trị service tường minh trong `applicationResource` thay thế key trùng từ Resource mặc định.

Không nên để nhiều nguồn cùng định nghĩa một key mà không có quy tắc ưu tiên. Ví dụ, nếu service name lấy từ biến môi trường ở một nơi và cấu hình cứng ở nơi khác, giá trị quan sát được có thể không giống môi trường triển khai. Hãy xác định nguồn chuẩn cho từng nhóm thuộc tính:

- Nhóm `service.*`: cấu hình release/deployment của ứng dụng.
- Nhóm `k8s.*`: metadata Kubernetes được detector hoặc Downward API cung cấp.
- Nhóm `container.*`: metadata container từ runtime hoặc nền tảng.
- Nhóm `cloud.*`: metadata từ cloud detector hoặc cấu hình nền tảng.
- Nhóm `process.*`, `host.*`, `os.*`: detector tương ứng với process, host và OS.

Nếu cùng một key có hai giá trị hợp lệ nhưng mang hai ý nghĩa khác nhau, hãy dùng đúng thuộc tính theo convention hoặc chọn một nguồn có ý nghĩa rõ ràng. Không tạo Resource chứa các giá trị mâu thuẫn rồi trông chờ backend tự suy luận.

## 5. Tùy biến detector và thuộc tính riêng

Một số môi trường cần bổ sung metadata riêng, ví dụ tên workload nội bộ, vùng logic hoặc vai trò của một nhóm worker. Trước khi tạo thuộc tính riêng, kiểm tra xem Semantic Conventions đã có key phù hợp chưa. Dùng key chuẩn khi ý nghĩa tương đương để dashboard và công cụ truy vấn có thể dùng chung giữa nhiều dịch vụ.

Nếu cần detector tùy chỉnh, hãy triển khai qua cơ chế Resource provider/detector mà SDK autoconfigure hoặc distribution đang sử dụng hỗ trợ. Cơ chế mở rộng và interface cụ thể phụ thuộc phiên bản; cần kiểm tra API của phiên bản đó. Detector tùy chỉnh nên:

- Đọc từ nguồn cấu hình hoặc metadata có quyền truy cập giới hạn.
- Chạy lúc khởi tạo, không gọi metadata endpoint trên mỗi request.
- Có timeout và xử lý lỗi phù hợp nếu nguồn metadata không sẵn sàng.
- Chỉ tạo các thuộc tính ổn định trong vòng đời của instance.
- Không thu thập toàn bộ environment variables, command line hoặc secret store.
- Có tài liệu về nguồn dữ liệu, kiểu dữ liệu, quyền truy cập và quy tắc precedence.

Ví dụ một tập thuộc tính riêng có phạm vi hữu hạn:

```text
app.component=checkout-worker
app.region_group=apac
app.workload_role=consumer
```

Tên thuộc tính riêng nên có namespace để tránh va chạm với Semantic Conventions hoặc thuộc tính của thư viện khác. Không tạo tên gần giống một thuộc tính chuẩn nhưng mang ý nghĩa khác.

## 6. Chọn dữ liệu phát hiện theo môi trường triển khai

Không phải môi trường nào cũng cần toàn bộ thuộc tính có thể phát hiện. Hãy bắt đầu từ câu hỏi vận hành cần trả lời.

### 6.1. Chạy local hoặc trên máy phát triển

Ở local, service name, version, môi trường và process/runtime thường đã đủ để phân biệt telemetry. Có thể bổ sung host/OS nếu cần điều tra khác biệt giữa máy phát triển. Không nên dùng một giá trị `production` mặc định cho môi trường local vì dashboard sẽ trộn dữ liệu thử nghiệm với dữ liệu production.

### 6.2. Chạy trong container

Khi chạy Docker hoặc container runtime tương đương, nên phân biệt service, instance và container. `service.name` giữ tên logic; `service.instance.id` hoặc `container.id` nhận diện instance cụ thể; `container.image.name` và tag giúp xác định image. Không nhét container ID vào service name.

Nếu ứng dụng không có quyền đọc metadata runtime, có thể cung cấp các giá trị cần thiết qua biến môi trường hoặc nền tảng orchestration. Không mount socket runtime vào ứng dụng chỉ để phát hiện container nếu không có lý do vận hành và đánh giá quyền truy cập phù hợp.

### 6.3. Chạy trong Kubernetes

Kubernetes cung cấp metadata như namespace, pod name, pod UID và node. Có thể đưa các giá trị được chọn vào container bằng Downward API, hoặc để Collector/agent có quyền truy cập Kubernetes API phát hiện chúng.

Không sao chép tất cả labels và annotations vào Resource. Một số label thay đổi thường xuyên hoặc có cardinality cao; một số khác có thể chứa thông tin nội bộ. Chỉ chọn các key ổn định, cần thiết và có quy tắc đặt tên rõ ràng. Nếu dùng service account, cấp quyền tối thiểu cần thiết và kiểm tra việc xoay vòng token/quyền truy cập.

### 6.4. Chạy trên cloud

Cloud metadata hữu ích khi cần phân tích theo provider, region, zone hoặc account. Chỉ bật detector phù hợp với cloud thực tế và bảo đảm metadata endpoint có thể truy cập theo chính sách nền tảng. Nếu ứng dụng chạy trong môi trường không phải cloud, thiếu cloud attributes là trạng thái bình thường.

Thông tin account, project hoặc subscription có thể nhạy cảm trong một số tổ chức. Hãy xác định người có quyền truy vấn Resource và chính sách chia sẻ dữ liệu trước khi xuất các định danh đó.

## 7. Kiểm soát chất lượng và bảo mật Resource

Resource được gắn vào nhiều spans, metrics và logs, vì vậy một thuộc tính sai hoặc nhạy cảm có thể lan rộng trong toàn bộ telemetry. Nên kiểm tra Resource như một phần của cấu hình ứng dụng.

Các nguyên tắc quan trọng:

1. **Ổn định:** `service.name`, `service.namespace` và `service.version` phải có quy ước rõ ràng.
2. **Duy nhất:** `service.instance.id` phân biệt các instance cần quan sát riêng.
3. **Có nguồn gốc:** biết thuộc tính đến từ biến môi trường, JVM, host, container, Kubernetes hay cloud.
4. **Nhất quán:** traces, metrics và logs của cùng service mang Resource tương thích.
5. **Giới hạn:** chỉ thu các thuộc tính có ích cho chẩn đoán và phân tích.
6. **An toàn:** không xuất token, password, private key, connection string có credential hoặc environment variables không được chọn lọc.
7. **Tuân thủ convention:** ưu tiên semantic convention hiện hành, đúng kiểu dữ liệu và ý nghĩa của key.

Resource cũng có thể ảnh hưởng đến cách backend nhóm dữ liệu. Nếu `service.name` thay đổi theo pod hoặc `service.version` bị gắn nhầm thành build ID mỗi lần khởi động, dashboard sẽ khó tổng hợp. Nếu `service.instance.id` giống nhau trên mọi replica, việc so sánh instance sẽ mất ý nghĩa. Cần kiểm tra các thuộc tính này trong một deployment thực tế trước khi mở rộng.

## 8. Kiểm chứng detector và Resource trong thực tế

Một quy trình kiểm tra có thể thực hiện sau khi ứng dụng đã gửi telemetry đến Collector:

1. Khởi động một instance với `service.name`, version và environment đã biết.
2. Gửi request thử nghiệm để tạo span và metric.
3. Kiểm tra Resource attributes trên span và metric; nếu có log export qua SDK, kiểm tra Resource của log record.
4. Đối chiếu `service.instance.id`, container ID hoặc pod UID với instance đang chạy.
5. Khởi động thêm replica và xác nhận `service.name` giữ nguyên còn định danh instance thay đổi.
6. Thay đổi môi trường triển khai và xác nhận `deployment.environment.name` phản ánh đúng giá trị mới.
7. Kiểm tra không có secret, command line nhạy cảm hoặc label ngoài phạm vi xuất hiện trong Resource.
8. Tạm thời làm metadata endpoint hoặc quyền detector không khả dụng trong môi trường thử nghiệm để xác nhận ứng dụng xử lý lỗi phù hợp.

| Hiện tượng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Không có `service.name` | Chưa cấu hình tên service hoặc autoconfigure không nhận cấu hình | Kiểm tra `OTEL_SERVICE_NAME`, `otel.service.name` và Resource cuối cùng |
| Mọi pod có cùng `service.instance.id` | Dùng một giá trị tĩnh cho tất cả replica | Lấy ID duy nhất từ nền tảng triển khai |
| Thiếu `k8s.*` | Detector không bật, thiếu quyền hoặc metadata chưa được cung cấp | Kiểm tra Downward API, RBAC và cấu hình Collector/agent |
| Thiếu `cloud.*` | Chạy local, metadata endpoint không khả dụng hoặc detector không tương thích | Xác nhận môi trường và detector được hỗ trợ |
| `host.name` không như mong đợi | Container và node cung cấp các góc nhìn host khác nhau | Xác định detector và nơi thực hiện detection |
| Resource giữa traces và metrics khác nhau | Provider dùng Resource hoặc cấu hình khởi tạo khác nhau | Hợp nhất cùng Resource cho các provider |
| Resource có thuộc tính bí mật | Detector thu thập quá rộng hoặc command line chứa secret | Thu hẹp danh sách key và lọc trước khi export |

## 9. Quy trình triển khai đề xuất

Khi triển khai Resource detection cho ứng dụng Java/Spring Boot:

1. Xác định service name, namespace, version, environment và instance ID theo quy ước của tổ chức.
2. Chọn cơ chế quản lý SDK (starter, Java agent hoặc khởi tạo thủ công) và liệt kê detector mà cơ chế đó hỗ trợ.
3. Quyết định detector nào chạy trong ứng dụng và detector nào chạy tại Collector.
4. Cấp quyền tối thiểu cho nguồn metadata cần đọc; ưu tiên cấu hình tường minh hoặc Downward API khi phù hợp.
5. Xác định precedence giữa Resource mặc định, detector và cấu hình service.
6. Dùng cùng Resource cho tracer, meter và logger provider.
7. Kiểm tra Resource thực tế trên cả ba tín hiệu và giữa các replica.
8. Lọc thuộc tính nhạy cảm, hạn chế cardinality và kiểm tra dữ liệu trước khi đưa vào production.

Resource detector làm cho telemetry có thể gắn với đúng service, process và môi trường đã phát ra nó. Khi nguồn dữ liệu, precedence và quyền truy cập được kiểm soát, traces, metrics và logs sẽ có danh tính thống nhất để hỗ trợ điều tra lỗi và phân tích hiệu năng xuyên dịch vụ.

## 10. Những điểm cần ghi nhớ

- Resource mô tả thực thể phát ra telemetry; span, metric và log attributes mô tả hoạt động hoặc sự kiện cụ thể.
- `service.name` ổn định giữa các replica; `service.instance.id` phân biệt từng instance.
- Process, host, OS, container, Kubernetes và cloud là các nguồn metadata khác nhau, phụ thuộc detector và quyền truy cập.
- `Resource.getDefault()` không bảo đảm mọi detector hạ tầng đã chạy; cơ chế autoconfigure quyết định detector nào được kích hoạt.
- Resource merge có thứ tự; xác định nguồn chuẩn và precedence cho từng nhóm thuộc tính.
- Detector có thể chạy trong SDK/agent hoặc tại Collector; chọn nơi có metadata và quyền phù hợp.
- Không đưa secret, dữ liệu request hoặc thuộc tính cardinality cao vào Resource.
- Kiểm tra Resource trên traces, metrics và logs, đồng thời so sánh nhiều replica trước khi phát hành.
