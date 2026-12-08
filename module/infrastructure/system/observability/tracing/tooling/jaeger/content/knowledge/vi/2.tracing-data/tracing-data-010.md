# Quy ước tên dịch vụ, môi trường, phiên bản và thuộc tính có ích cho điều tra

Một trace chỉ giúp ích khi người vận hành xác định được nó đến từ dịch vụ nào, chạy ở môi trường nào và thuộc phiên bản phần mềm nào. Trong hệ thống phân tán, nhiều pod của cùng một dịch vụ gửi span liên tục; đồng thời nhiều phiên bản có thể cùng hoạt động trong giai đoạn rollout hoặc canary. Nếu các thông tin nhận diện không nhất quán, trace vẫn được lưu nhưng việc lọc, so sánh và khoanh vùng sự cố sẽ trở nên khó khăn.

Jaeger v2 tiếp nhận trace qua OpenTelemetry Protocol (OTLP) và xử lý dữ liệu bằng pipeline dựa trên OpenTelemetry Collector. Các thuộc tính Resource của OpenTelemetry cung cấp danh tính cho nguồn phát telemetry; thuộc tính span bổ sung ngữ cảnh cho từng thao tác. Bài viết trình bày cách đặt quy ước cho tên dịch vụ, môi trường, phiên bản và các trường hỗ trợ điều tra, sau đó áp dụng chúng trong ứng dụng, Collector và Jaeger UI.

## 1. Vì sao cần quy ước nhận diện thống nhất?

Một dịch vụ thường có nhiều instance. Ví dụ, dịch vụ thanh toán có thể chạy thành nhiều pod trong namespace `commerce`, được triển khai ở staging và production, đồng thời có hai phiên bản trong lúc cập nhật. Nếu mỗi instance tự đặt tên dịch vụ khác nhau, Jaeger sẽ coi chúng như những dịch vụ khác nhau. Nếu mọi instance đều dùng một tên nhưng không có thông tin phiên bản hay môi trường, người vận hành khó xác định trace nào đến từ bản phát hành đang gặp lỗi.

OpenTelemetry phân biệt hai nhóm thông tin quan trọng:

- **Resource attributes** mô tả thực thể phát ra telemetry. Những thuộc tính này được gắn với các span do cùng một resource tạo ra, chẳng hạn tên dịch vụ, phiên bản, môi trường và định danh instance.
- **Span attributes** mô tả một thao tác cụ thể, chẳng hạn phương thức HTTP, route, mã phản hồi, tên thao tác cơ sở dữ liệu hoặc kết quả nghiệp vụ.

Resource trả lời câu hỏi “ai đã tạo ra telemetry này?”. Span attributes trả lời “thao tác này đã làm gì và trong điều kiện nào?”. Không nên đưa thông tin nhận diện ổn định của dịch vụ vào từng span như các trường tùy chỉnh lặp lại, nếu có thể biểu diễn nó một lần ở Resource.

| Thuộc tính | Nhóm | Câu hỏi được trả lời |
|---|---|---|
| `service.name` | Resource | Dịch vụ logic nào phát span? |
| `service.namespace` | Resource | Dịch vụ thuộc nhóm hoặc miền nào? |
| `service.version` | Resource | Phiên bản phần mềm nào đang chạy? |
| `service.instance.id` | Resource | Instance cụ thể nào phát span? |
| `deployment.environment.name` | Resource | Workload đang chạy ở môi trường nào? |
| `k8s.namespace.name`, `k8s.pod.name` | Resource | Workload thuộc namespace và pod Kubernetes nào? |
| `http.route`, `http.response.status_code` | Span | Request đi qua route nào và trả về kết quả gì? |
| `db.operation.name` | Span | Span thực hiện thao tác cơ sở dữ liệu nào? |

Các thuộc tính này không thay thế nhau. `service.name` phải ổn định giữa các replica của cùng dịch vụ; `service.instance.id` phân biệt từng replica. `service.version` thay đổi khi triển khai bản phát hành mới; `deployment.environment.name` phân biệt staging với production.

## 2. Đặt tên dịch vụ và namespace

`service.name` là tên logic của dịch vụ. Hãy chọn một tên ngắn, ổn định, duy nhất trong phạm vi tổ chức hoặc hệ thống quan sát, chẳng hạn `checkout`, `payment` hay `inventory`. Tất cả replica của cùng một dịch vụ nên dùng cùng `service.name`, kể cả khi chúng chạy trên nhiều pod hoặc node.

Không gắn thông tin thay đổi theo lần triển khai vào `service.name`. Những cách đặt tên như `checkout-v2`, `checkout-prod`, `checkout-pod-7f8c` hoặc `checkout-blue` khiến cùng một dịch vụ bị tách thành nhiều thực thể trong danh mục dịch vụ. Hãy đặt `service.name=checkout`, sau đó biểu diễn phiên bản, môi trường, nhóm triển khai và instance bằng thuộc tính riêng.

`service.namespace` nhóm các dịch vụ có quan hệ logic hoặc thuộc cùng một miền. Ví dụ, `commerce` có thể chứa `checkout`, `payment` và `inventory`; `identity` có thể chứa `authentication` và `authorization`. Namespace giúp tổ chức hệ thống lớn, nhưng không nên dùng nó thay cho tên dịch vụ. Hai dịch vụ khác nhau vẫn cần hai giá trị `service.name` khác nhau.

Một quy ước đơn giản có thể là:

| Thành phần | Quy tắc | Ví dụ |
|---|---|---|
| `service.name` | Tên logic, chữ thường, ổn định | `checkout` |
| `service.namespace` | Tên miền hoặc nhóm sở hữu | `commerce` |
| `service.instance.id` | Định danh duy nhất của instance trong phạm vi dịch vụ | `checkout-7f8c9d6b5f-k2m4p` |
| `service.version` | Phiên bản ứng dụng được phát hành | `2.8.1` |
| `deployment.environment.name` | Một giá trị trong danh mục môi trường đã thống nhất | `production` |

Định danh instance có thể dựa trên pod name, UID hoặc một ID được cấp khi khởi động. Nếu dùng pod name, hãy bảo đảm nó được lấy từ đúng pod đang chạy và không nhầm với tên deployment. `service.instance.id` cần phân biệt các instance đồng thời của một dịch vụ; không nên đặt cùng một giá trị tĩnh cho toàn bộ replica.

## 3. Chuẩn hóa môi trường và phiên bản

`deployment.environment.name` biểu diễn môi trường triển khai, chẳng hạn `development`, `test`, `staging` hoặc `production`. Hãy thống nhất danh mục giá trị trong toàn tổ chức. Nếu một nhóm dùng `prod`, nhóm khác dùng `production`, còn nhóm thứ ba dùng `live`, việc lọc trace theo môi trường sẽ bỏ sót dữ liệu hoặc phải tạo nhiều điều kiện tương đương.

Giá trị môi trường nên phản ánh nơi workload thực sự chạy, không phải mục tiêu của request hay tên người dùng. Không dùng giá trị tùy ý như tên pod, tên nhánh Git hoặc số ticket làm môi trường. Nếu cần phân biệt vùng triển khai, cluster hoặc vùng sẵn sàng, hãy dùng thuộc tính tương ứng của nền tảng thay vì mở rộng danh mục môi trường.

`service.version` nên xác định bản phát hành đang thực thi. Có thể dùng phiên bản semantic, số build hoặc mã commit đã được tổ chức chuẩn hóa. Dù chọn cách nào, giá trị cần truy ngược được tới artifact hoặc source revision. Không nên dùng `latest`, `current` hay một giá trị không thay đổi qua các lần triển khai, vì chúng không giúp phân biệt bản phát hành gây ra lỗi.

Trong giai đoạn rollout, hai phiên bản có thể đồng thời tạo trace cho cùng `service.name`. Đây là điều bình thường: `service.name` giữ danh tính dịch vụ, còn `service.version` giúp so sánh hành vi của từng phiên bản. Nếu cần phân biệt nhóm canary, blue/green hoặc release ring, có thể bổ sung một Resource attribute riêng có miền giá trị nhỏ, chẳng hạn `app.release.channel=canary`. Không mã hóa thông tin này vào `service.name`.

Một số nguyên tắc thực tế:

- Dùng cùng một giá trị `deployment.environment.name` cho tất cả dịch vụ trong cùng môi trường logic.
- Ghi phiên bản thực tế của binary hoặc container đang chạy, không chỉ phiên bản dự kiến trong manifest.
- Khi rollback, để `service.version` phản ánh phiên bản được khôi phục.
- Không thay đổi `service.name` theo mỗi lần release; điều đó làm đứt tính liên tục của dữ liệu lịch sử.
- Ghi lại quy ước và danh mục giá trị trong cấu hình triển khai dùng chung để các nhóm không tự tạo biến thể.

## 4. Bổ sung thông tin Kubernetes vào Resource

Trong Kubernetes, các thuộc tính như cluster, namespace, pod và container giúp xác định vị trí của workload phát span. Những thuộc tính thường hữu ích gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `k8s.cluster.name` | Tên cluster | `prod-asia-1` |
| `k8s.namespace.name` | Namespace chứa workload | `commerce` |
| `k8s.pod.name` | Tên pod phát telemetry | `checkout-7f8c9d6b5f-k2m4p` |
| `k8s.pod.uid` | UID của pod | UID do Kubernetes cấp |
| `k8s.container.name` | Container phát telemetry | `app` |
| `k8s.node.name` | Node chạy pod | `worker-12` |
| `k8s.deployment.name` | Deployment quản lý workload | `checkout` |

Các thuộc tính Kubernetes không tự xuất hiện chỉ vì ứng dụng chạy trong cluster. Chúng phải được cung cấp từ môi trường, SDK resource detector hoặc Collector processor. OpenTelemetry Collector có thể dùng `k8sattributes` processor để liên kết telemetry với pod và bổ sung metadata Kubernetes. Processor cần quyền đọc metadata tương ứng qua Kubernetes API và cấu hình liên kết pod phù hợp với cách ứng dụng gửi dữ liệu.

Với Collector chạy dạng agent gần pod, việc liên kết có thể dựa trên thông tin kết nối của request OTLP. Với Collector gateway tập trung, địa chỉ nguồn có thể đã bị NAT hoặc proxy thay đổi; khi đó cần cấu hình association rõ ràng, chẳng hạn dựa trên resource attribute chứa pod UID hoặc một định danh đáng tin cậy khác. Nếu không xác định được pod, processor không thể tự suy ra chính xác metadata chỉ từ `service.name`.

Cần kiểm tra RBAC của service account cho Collector, phạm vi namespace được phép đọc và các thuộc tính mà processor được cấu hình để trích xuất. Chỉ thêm các trường cần thiết; đưa quá nhiều metadata vào mọi span làm tăng kích thước telemetry và có thể gây lộ thông tin hạ tầng không cần thiết.

Khi điều tra trên Jaeger, kết hợp `service.name` với `service.version`, `deployment.environment.name`, `k8s.namespace.name` và `k8s.pod.name` giúp phân biệt lỗi chỉ xảy ra ở một phiên bản, một namespace hoặc một pod. Nếu lỗi xuất hiện ở nhiều pod cùng phiên bản, khả năng cao nguyên nhân nằm trong bản phát hành hoặc phụ thuộc chung. Nếu chỉ một pod có lỗi, hãy kiểm tra trạng thái container, node, cấu hình cục bộ và các lần restart.

## 5. Chọn thuộc tính span có ích cho điều tra

Resource attributes nhận diện nguồn phát telemetry, nhưng để hiểu nguyên nhân của một request lỗi hoặc chậm, cần các thuộc tính span phù hợp với thao tác. Ưu tiên Semantic Conventions của OpenTelemetry để các dịch vụ dùng chung tên khóa và kiểu dữ liệu.

| Nhóm thao tác | Thuộc tính nên cân nhắc | Giá trị điều tra |
|---|---|---|
| HTTP server/client | `http.request.method`, `http.route`, `http.response.status_code`, `server.address` | Phân biệt route, phương thức, đích gọi và kết quả |
| RPC | `rpc.system`, `rpc.method`, `server.address` | Xác định hệ RPC, phương thức và dịch vụ đích |
| Database | `db.system.name`, `db.namespace`, `db.operation.name` | Xác định hệ quản trị, database và thao tác |
| Messaging | `messaging.system`, `messaging.destination.name`, `messaging.operation.type` | Theo dõi producer, consumer và đích message |
| Ứng dụng | `app.cache.result`, `app.retry.count`, `app.release.channel` | Giải thích nhánh xử lý hoặc hành vi riêng của ứng dụng |

Tên và phiên bản của Semantic Conventions có thể thay đổi theo thư viện instrumentation. Hãy dùng bộ quy ước tương ứng với phiên bản OpenTelemetry SDK và instrumentation đang triển khai; tránh tự đặt tên gần giống trường chuẩn nhưng khác ý nghĩa. Nếu cần thuộc tính tùy chỉnh, đặt namespace riêng như `app.*` hoặc tên miền do tổ chức quản lý, ghi rõ kiểu và định nghĩa trong tài liệu instrumentation.

Một số thuộc tính tùy chỉnh có thể giúp điều tra khi được thiết kế có chủ đích:

- `app.retry.count` cho biết thao tác đã retry bao nhiêu lần.
- `app.cache.result` có danh mục nhỏ như `hit`, `miss`, `bypass`.
- `app.release.channel` phân biệt `stable` và `canary`.
- `app.dependency.name` xác định dependency logic khi tên span không đủ rõ.
- `app.tenant.tier` có thể phân biệt nhóm dịch vụ thuê bao nếu chính sách dữ liệu cho phép và miền giá trị được giới hạn.

Không thêm mọi biến nghiệp vụ vào span. ID người dùng, email, token, số thẻ, nội dung request và mã đơn hàng có thể làm tăng cardinality hoặc chứa dữ liệu nhạy cảm. Nếu cần liên kết trace với một bản ghi nghiệp vụ, hãy cân nhắc một correlation ID được kiểm soát, quyền truy cập và thời gian lưu trữ; không mặc định đưa định danh cá nhân vào telemetry. Với dữ liệu có miền giá trị lớn, cân nhắc log hoặc hệ thống truy vết nghiệp vụ chuyên biệt thay vì biến nó thành thuộc tính lập chỉ mục trên mọi span.

## 6. Cấu hình Resource trong ứng dụng

OpenTelemetry SDK hỗ trợ cấu hình Resource qua API hoặc biến môi trường. Hai biến thường dùng là `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES`. Ví dụ cấu hình cho dịch vụ checkout:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.1,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` đặt `service.name`. Khi cùng khóa `service.name` xuất hiện trong `OTEL_RESOURCE_ATTRIBUTES`, giá trị từ `OTEL_SERVICE_NAME` có độ ưu tiên theo quy ước cấu hình SDK. Để tránh cấu hình khó hiểu, chỉ khai báo tên dịch vụ tại một nơi. Biến `OTEL_RESOURCE_ATTRIBUTES` chứa các cặp key-value phân tách bằng dấu phẩy; cần xử lý việc escape nếu giá trị có ký tự phân cách theo quy định của OpenTelemetry.

Ví dụ dưới đây minh họa cách tạo Resource trong Go. Tracer provider cần sử dụng Resource này để các span được tạo mang cùng thông tin nhận diện:

```go
ctx := context.Background()

res, err := resource.New(
    ctx,
    resource.WithFromEnv(),
    resource.WithAttributes(
        attribute.String("service.name", "checkout"),
        attribute.String("service.namespace", "commerce"),
        attribute.String("service.version", "2.8.1"),
        attribute.String("deployment.environment.name", "production"),
    ),
)
if err != nil {
    return err
}

provider := sdktrace.NewTracerProvider(
    sdktrace.WithResource(res),
    sdktrace.WithBatcher(exporter),
)
```

Ví dụ giả định các package OpenTelemetry Go, `exporter` và các import cần thiết đã được khai báo. Trong môi trường triển khai thực tế, nên quản lý các giá trị môi trường và phiên bản từ cùng nguồn cấu hình phát hành. Tránh để giá trị trong code khác với image tag hoặc metadata của deployment, vì khi đó trace có thể ghi nhận phiên bản không đúng với binary đang chạy.

Nếu dùng auto-instrumentation hoặc framework tích hợp sẵn, hãy kiểm tra Resource do SDK tạo trước khi bổ sung Resource tùy chỉnh. Có thể có detector đã cung cấp `service.name`, process hoặc host metadata. Đặt giá trị trùng lặp hoặc ghi đè không có chủ đích sẽ khiến dữ liệu khó giải thích. Mục tiêu là mỗi Resource có một danh tính rõ ràng, không phải gom mọi biến môi trường vào telemetry.

## 7. Chuẩn hóa và bổ sung thuộc tính trong Jaeger v2 Collector pipeline

Jaeger v2 dùng kiến trúc dựa trên OpenTelemetry Collector. Ứng dụng gửi OTLP tới receiver; processor có thể chuẩn hóa hoặc bổ sung Resource attributes trước khi exporter chuyển trace tới storage. Một pipeline khái quát có thể được tổ chức như sau:

```mermaid
flowchart LR
    A["Ứng dụng và SDK<br/>Resource + Span attributes"] --> B["OTLP receiver"]
    B --> C["Resource detection<br/>metadata môi trường"]
    C --> D["Kubernetes attributes<br/>cluster, namespace, pod"]
    D --> E["Transform / filter<br/>chuẩn hóa và loại dữ liệu"]
    E --> F["Batch processor"]
    F --> G["Storage exporter"]
    G --> H["Jaeger storage và Query UI"]
```

Thứ tự processor có ý nghĩa. Các bước phát hiện hoặc bổ sung metadata cần chạy trước những bước lọc hoặc sampling dựa trên chính metadata đó. Nếu chính sách chỉ giữ trace production, thuộc tính môi trường phải có mặt và đã được chuẩn hóa trước khi processor sampling hoặc filter đánh giá điều kiện. Nếu thêm `deployment.environment.name` sau bước lọc, chính sách trước đó không thể sử dụng trường này.

Có thể dùng Resource processor để insert, update hoặc delete các thuộc tính theo cấu hình. Tuy nhiên, không nên gán một giá trị chung `service.name` hoặc `service.version` cho mọi telemetry ở gateway nếu gateway đang nhận dữ liệu từ nhiều dịch vụ. Cách làm đó sẽ làm mất danh tính gốc. Ưu tiên để SDK cung cấp danh tính dịch vụ; Collector bổ sung metadata hạ tầng hoặc chuẩn hóa các trường theo quy ước đã thống nhất.

Với `k8sattributes`, xác minh Collector thực sự nhận được metadata của pod phát telemetry. Nếu processor không liên kết được pod, trace có thể vẫn được export bình thường nhưng thiếu các trường `k8s.*`. Điều này khác với lỗi mất trace. Kiểm tra log và metric của Collector, quyền RBAC, cấu hình association và network path từ ứng dụng tới Collector.

Khi triển khai nhiều Collector trên Kubernetes, bảo đảm cấu hình pipeline nhất quán giữa agent và gateway. Nếu sampling hoặc filter dựa vào `service.version` hay `deployment.environment.name`, mọi đường đi của trace phải dùng cùng quy ước và giá trị. Tránh trường hợp một nhóm pod gửi `production`, nhóm khác gửi `prod`, khiến chính sách phân loại trace hoạt động không đồng nhất.

## 8. Dùng các thuộc tính để điều tra trên Jaeger UI

Khi một cảnh báo xuất hiện, trước hết xác định dịch vụ và môi trường liên quan. Trong Jaeger UI, chọn đúng service, tìm operation phù hợp và thu hẹp theo khoảng thời gian xảy ra sự cố. Sau khi mở trace, kiểm tra Resource attributes để xác nhận `service.version`, `deployment.environment.name` và metadata Kubernetes. Tiếp đó, xem span gây chậm hoặc lỗi cùng các thuộc tính của nó.

Một quy trình điều tra có thể thực hiện như sau:

1. **Khoanh vùng dịch vụ:** dùng `service.name` để chọn dịch vụ phát span. Nếu nhiều dịch vụ cùng tên do cấu hình sai, kiểm tra Resource attributes và quy ước tên.
2. **Xác nhận môi trường:** kiểm tra `deployment.environment.name`; tránh trộn trace staging và production khi so sánh.
3. **So sánh phiên bản:** nhóm các trace theo `service.version` để xem lỗi bắt đầu từ release nào hoặc có chỉ xảy ra ở canary không.
4. **Tìm instance bất thường:** đối chiếu `service.instance.id`, `k8s.pod.name` và `k8s.node.name` để xác định lỗi có tập trung ở một replica hay node.
5. **Phân tích thao tác:** đọc `http.route`, mã phản hồi, span gọi dependency, thuộc tính retry/cache và trạng thái span để tìm bước gây lỗi hoặc độ trễ.
6. **Đối chiếu trace liên dịch vụ:** kiểm tra service và phiên bản ở các span downstream để phát hiện một dependency đã triển khai bản mới hoặc đang chạy ở môi trường khác.

Ví dụ, sau khi phát hành `checkout` phiên bản `2.8.1`, tỷ lệ lỗi HTTP 5xx tăng. Nếu trace lỗi đều có `service.version=2.8.1`, trong khi trace của `2.8.0` vẫn thành công, phạm vi điều tra có thể tập trung vào thay đổi của release mới. Nếu lỗi chỉ tập trung ở một `k8s.pod.name`, hãy kiểm tra pod đó, trạng thái container, node và cấu hình runtime. Nếu tất cả pod của `checkout` đều lỗi khi gọi `payment`, hãy mở các span client/server liên quan để kiểm tra phiên bản và trạng thái của dịch vụ payment.

Jaeger UI có thể hiển thị Resource attributes và Span attributes trong phần chi tiết trace. Khả năng tìm kiếm theo từng trường phụ thuộc phiên bản Jaeger, storage backend và cấu hình lập chỉ mục. Vì vậy, nếu trường hiển thị trong chi tiết span nhưng không dùng được trong bộ lọc tìm kiếm, hãy kiểm tra khả năng truy vấn của backend. Có thể bắt đầu từ service, operation, thời gian và các tag được hỗ trợ, rồi mở trace để kiểm tra các thuộc tính còn lại.

## 9. Những lỗi quy ước thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một dịch vụ xuất hiện thành nhiều tên gần giống nhau | Gắn môi trường, phiên bản hoặc pod vào `service.name` | Chuẩn hóa `service.name`; chuyển thông tin biến thiên sang Resource attribute riêng |
| Trace production bị trộn với staging | Thiếu hoặc không thống nhất `deployment.environment.name` | Thiết lập danh mục môi trường chung và kiểm tra Resource của từng SDK |
| Không phân biệt được trace trước và sau release | `service.version` thiếu, sai hoặc luôn dùng `latest` | Gắn phiên bản build thực tế vào Resource |
| Không biết pod nào phát span | Thiếu `service.instance.id` hoặc Kubernetes metadata | Cấu hình SDK/Collector để cung cấp instance và `k8s.*` |
| `k8s.*` không xuất hiện nhưng trace vẫn có | Collector không liên kết được pod hoặc thiếu quyền đọc metadata | Kiểm tra `k8sattributes`, association, RBAC và log Collector |
| Bộ lọc không tìm thấy thuộc tính | Tên/kiểu không nhất quán hoặc backend không lập chỉ mục trường | Chuẩn hóa schema và xác minh khả năng tìm kiếm của storage |
| Trace có quá nhiều giá trị tag riêng biệt | Dùng ID, URL động hoặc dữ liệu cá nhân làm thuộc tính thường trực | Loại bỏ hoặc giới hạn trường cardinality cao; đánh giá nhu cầu điều tra và chính sách dữ liệu |

Khi thay đổi quy ước, cần triển khai đồng bộ qua các dịch vụ và cập nhật bộ lọc, dashboard hoặc quy trình điều tra liên quan. Trong thời gian chuyển đổi, có thể tồn tại trace cũ với tên hoặc thuộc tính trước đây. Hãy nhận diện giai đoạn này khi so sánh dữ liệu lịch sử, tránh coi hai tên tương đương là hai dịch vụ độc lập.

## 10. Checklist trước khi đưa vào production

Trước khi bật instrumentation hoặc thay đổi Resource trong môi trường production, hãy xác minh:

- `service.name` là tên logic ổn định và nhất quán giữa các replica.
- `service.namespace` phản ánh nhóm dịch vụ theo quy ước chung.
- `service.version` khớp với artifact thực tế đang chạy và thay đổi theo release.
- `deployment.environment.name` thuộc danh mục môi trường đã thống nhất.
- `service.instance.id` phân biệt được các instance đồng thời.
- Metadata Kubernetes được bổ sung từ nguồn đáng tin cậy và Collector có quyền phù hợp.
- Thuộc tính span dùng Semantic Conventions khi có thể; thuộc tính tùy chỉnh có namespace, kiểu và định nghĩa rõ ràng.
- Không đưa bí mật, dữ liệu cá nhân hoặc trường cardinality cao vào telemetry nếu không có lý do, kiểm soát và chính sách lưu trữ phù hợp.
- Jaeger UI hiển thị đúng service, phiên bản và môi trường; backend hỗ trợ các truy vấn cần thiết cho quy trình điều tra.
- Processor, filter và sampling chạy sau khi các thuộc tính cần thiết đã được chuẩn hóa.

Khi danh tính Resource được giữ ổn định và các thuộc tính điều tra có ý nghĩa nhất quán, Jaeger v2 giúp nối trace với đúng dịch vụ, phiên bản và workload. Người vận hành có thể so sánh trước và sau release, xác định phạm vi lỗi theo môi trường hoặc pod, rồi lần theo span để tìm dependency hay thao tác gây ra vấn đề. Quy ước tốt làm cho dữ liệu truy vết có thể sử dụng được trong toàn bộ vòng đời triển khai, từ phát triển đến xử lý sự cố production.
