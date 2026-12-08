# Chuẩn hóa thuộc tính tài nguyên và bổ sung thông tin môi trường

Một trace thường đi qua nhiều service, pod và node. Nếu mỗi ứng dụng tự đặt tên service, namespace, phiên bản và môi trường theo một cách khác nhau, việc lọc trace trong Jaeger trở nên khó khăn: cùng một service có thể xuất hiện dưới nhiều tên, trace production có thể lẫn với staging, và người vận hành khó xác định span được tạo từ workload nào.

OpenTelemetry mô tả nguồn phát telemetry bằng **resource attributes**. Trong Jaeger v2, pipeline dựa trên OpenTelemetry Collector có thể chuẩn hóa và bổ sung các thuộc tính này trước khi ghi trace vào storage. Các processor như `resource`, `resourcedetection` và `k8sattributes` có vai trò khác nhau: một processor đặt giá trị theo quy ước, một processor phát hiện thông tin môi trường từ runtime/cloud, và một processor liên kết telemetry với metadata Kubernetes. Cần chọn nguồn dữ liệu đáng tin cậy và tránh ghi đè định danh mà ứng dụng đã cung cấp đúng.

## 1. Resource attributes là gì?

Resource mô tả thực thể tạo ra telemetry, chẳng hạn một service, tiến trình, container, pod hoặc máy ảo. Resource attributes là các cặp key/value gắn với resource đó. Các span được tạo bởi cùng resource có thể chia sẻ tập thuộc tính này.

Ví dụ một resource của service xử lý đơn hàng:

```text
service.name = order-service
service.namespace = commerce
service.version = 1.8.0
deployment.environment.name = production
k8s.namespace.name = commerce-prod
k8s.pod.name = order-service-7c9d8f6b8d-abcde
k8s.cluster.name = prod-vn-01
```

Những thuộc tính này giúp trả lời các câu hỏi:

- Span được tạo bởi service nào?
- Service thuộc miền nghiệp vụ hoặc namespace logic nào?
- Trace đến từ môi trường development, staging hay production?
- Phiên bản ứng dụng nào đang tạo dữ liệu?
- Workload đang chạy trong pod hoặc cluster Kubernetes nào?

Resource attributes khác với span attributes. Resource mô tả nguồn phát telemetry và thường ổn định trong vòng đời một process hoặc workload. Span attributes mô tả một thao tác cụ thể, ví dụ `http.request.method`, `url.path`, `db.system.name`, `messaging.destination.name` hoặc kết quả nghiệp vụ của một lần gọi.

| Loại | Phạm vi | Ví dụ | Câu hỏi trả lời |
|---|---|---|---|
| Resource attribute | Service/process/workload tạo telemetry | `service.name`, `service.version`, `k8s.pod.name` | Ai hoặc workload nào tạo span? |
| Span attribute | Một thao tác cụ thể | `http.request.method`, `db.operation.name` | Thao tác này làm gì? |
| Span event attribute | Một event bên trong span | `exception.type`, `exception.message` | Sự kiện nào xảy ra trong span? |

Không đưa dữ liệu thay đổi theo từng request như `user.id`, `order.id`, request ID hoặc URL đầy đủ vào resource. Các giá trị đó thuộc phạm vi span hoặc log. Đặt chúng vào resource có thể tạo rất nhiều resource khác nhau, làm tăng cardinality và khiến metadata mô tả service mất ý nghĩa.

## 2. Các semantic conventions nên chuẩn hóa

OpenTelemetry Semantic Conventions định nghĩa tên thuộc tính để các hệ thống instrumentation và backend có thể hiểu nhất quán. Với service và môi trường, các thuộc tính thường hữu ích gồm:

| Attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên service ổn định | `order-service` |
| `service.namespace` | Nhóm logic chứa service | `commerce` |
| `service.version` | Phiên bản phần mềm đang chạy | `1.8.0` |
| `service.instance.id` | Định danh một instance cụ thể | `order-service-pod-abcde` |
| `deployment.environment.name` | Tên môi trường triển khai | `production` |
| `k8s.cluster.name` | Tên cluster Kubernetes | `prod-vn-01` |
| `k8s.namespace.name` | Namespace Kubernetes | `commerce-prod` |
| `k8s.pod.name` | Tên Pod | `order-service-7c9d8f6b8d-abcde` |
| `k8s.deployment.name` | Tên Deployment | `order-service` |
| `k8s.node.name` | Node chạy Pod | `worker-03` |

`service.name` là thuộc tính cốt lõi để phân biệt service trong trace. Nên giữ tên này ổn định qua các lần deploy và môi trường nếu cùng một logical service; dùng `deployment.environment.name` để phân biệt môi trường. Nếu tên service đã bao gồm môi trường như `order-service-prod`, việc lọc và tổng hợp theo service giữa nhiều môi trường sẽ khó hơn.

`service.namespace` là namespace logic của service, không nhất thiết trùng với Kubernetes namespace. Ví dụ `commerce` có thể là miền nghiệp vụ, trong khi `k8s.namespace.name` là `commerce-prod`. Hai thuộc tính có mục đích khác nhau và có thể cùng tồn tại.

`service.instance.id` giúp phân biệt các bản chạy của cùng service. Đây là thuộc tính có cardinality cao hơn tên service, nhưng có ích khi điều tra lỗi chỉ xảy ra trên một instance. Không nên dùng instance ID để thay `service.name`.

Tên thuộc tính có thể được cập nhật theo phiên bản Semantic Conventions. Với hệ thống mới, ưu tiên `deployment.environment.name`; nếu dữ liệu cũ còn dùng `deployment.environment`, cần có kế hoạch chuyển đổi nhất quán giữa SDK, Collector, dashboard và truy vấn.

## 3. Nguồn tạo resource attributes

Có thể có nhiều nguồn cùng cung cấp thông tin resource. Cần quy định nguồn nào có quyền quyết định cho từng key.

### OpenTelemetry SDK và Java agent

Ứng dụng có thể khai báo service name và resource attributes tại nguồn. Ví dụ dùng biến môi trường chuẩn:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.8.0,deployment.environment.name=staging
```

Java agent hoặc SDK đọc các biến này khi khởi tạo resource. Mọi span do resource đó tạo ra sẽ mang các thuộc tính tương ứng. Đây thường là nơi tốt để khai báo thông tin thuộc về chính ứng dụng như service name và version.

### Resource processor

Resource processor sửa hoặc bổ sung resource attributes trong Collector pipeline. Nó phù hợp khi muốn áp dụng một chính sách tập trung, ví dụ gắn environment theo cluster hoặc điền giá trị mặc định khi SDK chưa cung cấp.

### Resource detection processor

`resourcedetection` có thể phát hiện thông tin từ môi trường runtime hoặc cloud provider mà Collector đang chạy trong đó, tùy detector được build và cấu hình. Ví dụ, detector hệ thống có thể bổ sung thông tin host; detector cloud có thể lấy metadata của hạ tầng cloud. Không phải mọi detector đều có mặt trong mọi bản Jaeger v2.

### Kubernetes attributes processor

`k8sattributes` có thể liên kết telemetry với metadata Kubernetes như pod, namespace, node, deployment và các nhãn được chọn. Processor cần cách nhận diện Pod nguồn, quyền truy cập Kubernetes API phù hợp và cấu hình extract metadata. Không bật quyền cluster rộng hơn mức cần thiết.

### Chọn nguồn có thẩm quyền

| Thuộc tính | Nguồn thường phù hợp | Lưu ý |
|---|---|---|
| `service.name` | SDK/Java agent hoặc cấu hình mặc định rõ ràng | Không ghi đè tên service đúng bằng tên chung |
| `service.version` | Build metadata/SDK | Nên phản ánh phiên bản artifact đang chạy |
| `deployment.environment.name` | Deployment config hoặc môi trường runtime đáng tin cậy | Tránh lấy từ request do client kiểm soát |
| `k8s.pod.name`, `k8s.namespace.name` | Kubernetes attributes processor | Cần nhận diện đúng Pod phát telemetry |
| `k8s.cluster.name` | Cấu hình cluster hoặc detector được xác minh | Giá trị nên nhất quán cho toàn cluster |
| `host.name`, cloud attributes | Resource detection | Kiểm tra metadata có chính xác và được phép thu thập |

Nếu SDK và Collector cùng đặt một key, kết quả cuối cùng phụ thuộc processor action và thứ tự pipeline. Hãy quyết định rõ key nào được giữ từ SDK, key nào do Collector chuẩn hóa, và key nào chỉ điền khi thiếu.

## 4. Dùng Resource Processor để chuẩn hóa

Resource processor áp dụng các hành động lên resource attributes. Các action thường dùng gồm:

- `insert`: chỉ thêm key nếu key chưa tồn tại.
- `update`: chỉ cập nhật key nếu key đã tồn tại.
- `upsert`: thêm mới hoặc thay thế giá trị hiện có.
- `delete`: xóa key.
- `hash`: băm giá trị theo hành vi của processor.

Các action và tùy chọn chi tiết phụ thuộc phiên bản component. Hãy kiểm tra schema của processor có trong Jaeger v2 distribution đang chạy.

Ví dụ gắn environment và namespace logic cho một pipeline production:

```yaml
processors:
  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert
      - key: k8s.cluster.name
        value: prod-vn-01
        action: upsert

  resource/default_service:
    attributes:
      - key: service.name
        value: unknown_service
        action: insert
```

`resource/add_environment` áp dụng các giá trị do cấu hình triển khai xác định. `resource/default_service` chỉ điền `service.name` nếu key chưa tồn tại, giúp phát hiện các ứng dụng chưa đặt tên service mà không ghi đè tên hợp lệ. Tên processor có phần suffix sau dấu `/` để phân biệt nhiều instance của cùng component.

Không nên dùng `upsert` cho mọi key một cách máy móc. Ví dụ, nếu mọi span đi qua cùng một pipeline đều bị ghi đè `service.name=jaeger`, thông tin service nguồn sẽ mất. Với `service.name`, thường nên yêu cầu SDK cung cấp giá trị và chỉ dùng `insert` làm giá trị fallback.

## 5. Kết hợp Resource Detection và Kubernetes Attributes

Resource processor thêm các giá trị biết trước; resource detection và Kubernetes attributes processor bổ sung thông tin được phát hiện từ runtime.

Một cấu hình minh họa:

```yaml
processors:
  resourcedetection/system:
    detectors: [env, system]
    timeout: 2s
    override: false

  k8sattributes/workload:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
```

Đây là cấu hình minh họa; tên detector, metadata field, tùy chọn và component có sẵn phụ thuộc bản build Collector/Jaeger. `env` detector thường đọc các resource attributes theo quy ước môi trường; `system` detector có thể bổ sung thông tin host. `k8sattributes` cần xác định Pod nguồn, thường thông qua connection metadata hoặc resource attributes đã có, rồi tra cứu metadata trong Kubernetes.

Để processor Kubernetes hoạt động:

1. Chạy Collector/Jaeger trong cluster hoặc cấu hình cách kết nối Kubernetes API phù hợp.
2. Cấp ServiceAccount và RBAC chỉ đọc các resource cần thiết như Pods, Namespaces, ReplicaSets hoặc Deployments tùy cách extract.
3. Xác nhận Pod IP/connection metadata có sẵn nếu dùng nó để nhận diện workload.
4. Cấu hình metadata cần trích xuất; chỉ lấy label/annotation được phép và có ích.
5. Kiểm tra log processor khi không tìm được Pod hoặc Kubernetes API bị từ chối quyền.

Không trích xuất toàn bộ labels và annotations mặc định nếu chúng chứa thông tin nhạy cảm hoặc thay đổi liên tục. Nên allowlist những key cần thiết như team, application tier hoặc workload role. Tránh đưa token, email, dữ liệu khách hàng hoặc annotation nội bộ nhạy cảm vào trace resource.

## 6. Thứ tự processor trong pipeline

Processor chạy theo thứ tự được khai báo trong traces pipeline. Thứ tự quyết định processor sau nhìn thấy dữ liệu đã được processor trước biến đổi ra sao.

Một chuỗi xử lý thường gặp:

```text
OTLP receiver
    |
    v
memory_limiter
    |
    v
resourcedetection
    |
    v
k8sattributes
    |
    v
resource/add_environment
    |
    v
batch
    |
    v
storage exporter
```

Ví dụ phần traces pipeline:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resourcedetection/system
        - k8sattributes/workload
        - resource/add_environment
        - resource/default_service
        - batch
      exporters: [jaeger_storage_exporter]
```

Đoạn trên là phần trích; receiver, exporter, extension và storage backend phải được khai báo đầy đủ trong cấu hình. Chỉ dùng processor có trong Jaeger v2 binary/image. Một processor có trong OpenTelemetry Collector Contrib không nhất thiết có trong mọi Jaeger distribution.

### Vì sao cần đặt processor đúng thứ tự?

- `memory_limiter` thường đặt sớm để bảo vệ tiến trình trước khi xử lý thêm dữ liệu.
- `resourcedetection` bổ sung metadata từ runtime.
- `k8sattributes` cần dữ liệu nhận diện workload để gắn metadata Pod.
- `resource/add_environment` chuẩn hóa các giá trị môi trường và namespace theo chính sách triển khai.
- `resource/default_service` điền service name còn thiếu.
- `batch` gom dữ liệu trước exporter để giảm overhead.

Thứ tự chính xác còn tùy processor nào cần đọc thuộc tính do processor khác tạo ra. Ví dụ, nếu `k8sattributes` dùng `k8s.pod.ip` có trong resource từ trước, cần bảo đảm thuộc tính đó tồn tại trước bước tra cứu. Nếu resource detection có thể ghi đè key, cân nhắc `override: false` và action phù hợp để bảo toàn giá trị đã có.

## 7. Không nhầm resource processor với attributes processor

Hai processor có tên gần nhau nhưng thao tác trên phạm vi khác nhau:

| Processor | Phạm vi chính | Ví dụ |
|---|---|---|
| `resource` | Resource attributes | `service.namespace`, `deployment.environment.name`, `k8s.cluster.name` |
| `attributes` | Attributes của span hoặc log record theo pipeline tương ứng | `http.request.header.authorization`, `custom.operation` |
| `resourcedetection` | Phát hiện và thêm resource metadata từ môi trường | host/cloud attributes |
| `k8sattributes` | Bổ sung Kubernetes metadata vào resource | pod, namespace, deployment, node |
| `transform` | Biến đổi dữ liệu bằng OTTL theo context | Resource, span, span event hoặc log tùy pipeline và statement |

Ví dụ `attributes` processor dùng để xóa một span attribute không nên được dùng thay cho `resource` processor khi mục tiêu là chuẩn hóa `deployment.environment.name` trên resource. Ngược lại, nếu cần xóa một HTTP header khỏi từng span, hãy chọn processor và context xử lý span attributes thích hợp.

## 8. Dùng Transform Processor khi cần logic điều kiện

Resource processor phù hợp với thao tác thêm, cập nhật hoặc xóa key đơn giản. Khi cần điều kiện hoặc logic chuyển đổi phức tạp, có thể cân nhắc `transform` processor với OpenTelemetry Transformation Language (OTTL), nếu component có trong bản build.

Ví dụ minh họa đặt môi trường mặc định khi resource chưa có key:

```yaml
processors:
  transform/default_environment:
    error_mode: ignore
    trace_statements:
      - context: resource
        statements:
          - set(attributes["deployment.environment.name"], "unknown") where attributes["deployment.environment.name"] == nil
```

Đây là ví dụ OTTL cho trace resource context; cú pháp và tên trường phải khớp phiên bản Transform Processor đang dùng. `error_mode: ignore` có thể giúp pipeline tiếp tục khi một statement lỗi, nhưng cũng có thể làm biến đổi không xảy ra mà không dừng dữ liệu. Trong môi trường cần bảo đảm metadata, hãy cân nhắc chế độ lỗi và giám sát lỗi transform thay vì bỏ qua mọi lỗi.

Không dùng transform để che dữ liệu đầu vào sai mà không để lại dấu hiệu. Nếu `service.name` bị thiếu, nên ghi nhận metric/log hoặc dùng fallback rõ ràng để nhóm phát triển sửa cấu hình SDK ở nguồn.

## 9. Chuẩn hóa môi trường giữa nhiều deployment

Mỗi môi trường nên cung cấp giá trị `deployment.environment.name` ổn định. Ví dụ:

| Môi trường | Giá trị đề xuất |
|---|---|
| Máy phát triển | `development` |
| Kiểm thử tích hợp | `test` |
| Staging | `staging` |
| Production | `production` |

Tránh dùng nhiều cách viết cho cùng một môi trường như `prod`, `production`, `prd` và `live` nếu không có quy ước ánh xạ. Chuẩn hóa giúp dashboard và truy vấn so sánh chính xác.

Trong Kubernetes, mỗi deployment/namespace có thể dùng ConfigMap hoặc biến môi trường riêng để cấu hình environment. Ví dụ cấu hình pipeline production đặt `deployment.environment.name=production`, còn pipeline staging đặt `staging`. Nếu cùng một Collector nhận telemetry từ nhiều môi trường, không nên upsert một giá trị cố định cho tất cả trace. Hãy lấy environment từ resource của ứng dụng hoặc dùng routing/pipeline riêng theo nguồn có thể xác thực.

Không lấy môi trường từ header HTTP do người dùng cuối gửi rồi ghi trực tiếp vào resource. Client có thể giả mạo header và làm sai lệch phân loại dữ liệu. Environment nên được xác định tại deployment, gateway tin cậy hoặc control plane.

## 10. Ví dụ: chuẩn hóa resource trong Jaeger v2

Giả sử ứng dụng Java gửi các resource attributes sau:

```text
service.name = order-service
service.version = 1.8.0
deployment.environment.name = staging
```

Collector chạy trong cluster production, có chính sách gắn `service.namespace=commerce` và `k8s.cluster.name=prod-vn-01`. Có thể dùng resource processor:

```yaml
processors:
  resource/platform_metadata:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: k8s.cluster.name
        value: prod-vn-01
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert
```

Kết quả resource sẽ có environment là `production`, vì processor đã chủ động ghi đè giá trị `staging` từ ứng dụng. Cách làm này chỉ đúng nếu Collector chắc chắn chỉ nhận telemetry production. Nếu Collector dùng chung cho staging và production, cấu hình trên sẽ phân loại sai dữ liệu staging.

Một cách an toàn hơn là chỉ thêm giá trị khi chưa có:

```yaml
processors:
  resource/default_environment:
    attributes:
      - key: deployment.environment.name
        value: unknown
        action: insert
```

Sau đó, SDK hoặc cấu hình deployment tin cậy chịu trách nhiệm cung cấp môi trường chính xác. Fallback `unknown` giúp phát hiện nguồn chưa khai báo thay vì gán sai thành production.

## 11. Bảo toàn định danh service và tránh cardinality không cần thiết

Chuẩn hóa resource cần giữ nguyên những thuộc tính định danh có ý nghĩa. Một số nguyên tắc:

- Không ghi đè `service.name` hợp lệ bằng tên chung như `jaeger`, `collector` hoặc `unknown_service`.
- Chỉ dùng fallback `service.name` khi key thiếu, sau đó theo dõi service chưa được cấu hình.
- Dùng `service.version` để phân biệt phiên bản triển khai; không nối version vào `service.name` nếu muốn tổng hợp cùng service.
- Dùng `service.instance.id` và `k8s.pod.name` khi cần điều tra theo instance; tránh thêm các ID request thay đổi liên tục vào resource.
- Không thu thập toàn bộ Kubernetes labels/annotations nếu không cần; mỗi giá trị thay đổi có thể tạo thêm biến thể resource.
- Tránh lưu dữ liệu bí mật, token hoặc dữ liệu cá nhân vào resource attributes.

Cardinality cao có thể làm tăng số resource/series/chỉ mục tùy storage backend và ảnh hưởng chi phí truy vấn. Một số thuộc tính như pod name vốn thay đổi khi rollout, nhưng vẫn hữu ích cho điều tra. Hãy chọn theo nhu cầu và khả năng backend, không loại bỏ mọi thuộc tính định danh chỉ vì chúng có cardinality.

## 12. Xác minh resource attributes trong Jaeger

Sau khi pipeline được cập nhật, gửi một request thử từ từng môi trường và kiểm tra resource của span trong Jaeger UI hoặc Query API. Xác nhận:

1. `service.name` khớp tên service dự kiến.
2. `service.namespace` nhất quán giữa các instance cùng miền logic.
3. `service.version` phản ánh đúng artifact đang chạy.
4. `deployment.environment.name` phân biệt development, staging và production.
5. Kubernetes attributes chỉ đến đúng cluster, namespace, pod và deployment.
6. Các thuộc tính resource không chứa giá trị request-specific hoặc thông tin nhạy cảm.

Nếu Jaeger UI hiển thị service name không như mong đợi, kiểm tra resource được gửi từ SDK trước, sau đó xem thứ tự và action của resource processor. UI thường dùng service/resource metadata để lập danh sách service và nhóm span; một thay đổi ở `service.name` có thể làm dữ liệu xuất hiện dưới tên service khác.

Với storage đã có dữ liệu cũ, processor chỉ tác động đến telemetry đi qua pipeline sau khi cấu hình được áp dụng. Nó không tự sửa lại resource attributes của trace đã lưu trước đó. Muốn chuẩn hóa dữ liệu lịch sử cần quy trình migration riêng ở backend hoặc chấp nhận dữ liệu cũ và mới có tên khác nhau trong thời gian chuyển tiếp.

## 13. Chẩn đoán khi thuộc tính bị thiếu hoặc sai

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `service.name` rỗng hoặc thành `unknown_service` | SDK chưa đặt service name hoặc autoconfiguration không hoạt động | Đặt `OTEL_SERVICE_NAME` hoặc resource trong code |
| Tất cả service có cùng `service.name` | Processor upsert một giá trị chung | Dùng `insert` cho fallback hoặc loại bỏ ghi đè |
| Mọi trace đều có environment `production` | Collector dùng chung nhiều môi trường nhưng gắn giá trị tĩnh | Lấy environment từ nguồn tin cậy hoặc tách pipeline theo môi trường |
| Thiếu `k8s.pod.name` | Processor không nhận diện được Pod, thiếu connection metadata hoặc RBAC | Kiểm tra Pod association, ServiceAccount và quyền đọc API |
| `k8s.namespace.name` không đúng | Mapping metadata hoặc Pod source sai | Đối chiếu Pod UID/IP và namespace thực tế |
| Có nhiều biến thể service name | Quy ước đặt tên không thống nhất giữa ứng dụng | Chuẩn hóa `service.name`, chuyển môi trường sang attribute riêng |
| Resource có quá nhiều thuộc tính | Extract toàn bộ labels/annotations hoặc đưa request data vào resource | Allowlist key cần thiết, chuyển dữ liệu request sang span attributes |
| Không thấy thay đổi sau cập nhật | Pipeline chưa reload/rollout hoặc dữ liệu đang xem là dữ liệu cũ | Xác nhận cấu hình đang chạy và gửi trace mới |
| Collector báo component không tồn tại | Processor không có trong Jaeger v2 build | Dùng image có component hoặc điều chỉnh bản phân phối/cấu hình |

Metric processor và log Collector có thể giúp phát hiện lỗi xử lý hoặc metadata lookup. Tên metric và mức độ chi tiết phụ thuộc component/version. Đừng giả định một metric tổng hợp xác nhận thuộc tính của một trace cụ thể; hãy kiểm tra resource trên trace thử nghiệm.

## 14. Quy trình triển khai thay đổi an toàn

1. **Xác định schema chuẩn.** Chọn tên key, giá trị được phép và nguồn có thẩm quyền cho từng resource attribute.
2. **Kiểm tra dữ liệu từ SDK.** Xác nhận `service.name`, version và environment đã được đặt đúng ở ứng dụng.
3. **Chọn processor cần thiết.** Dùng `resource` cho quy tắc tĩnh, `resourcedetection` cho metadata runtime/cloud và `k8sattributes` cho Kubernetes metadata.
4. **Kiểm tra component có trong image.** Đối chiếu Jaeger v2 distribution và schema cấu hình của đúng phiên bản.
5. **Đặt processor theo thứ tự.** Bảo đảm processor cần metadata đầu vào được chạy sau nơi tạo metadata đó.
6. **Thử trên một pipeline/môi trường giới hạn.** Gửi trace thử từ mỗi môi trường và kiểm tra resource attributes.
7. **So sánh trước và sau.** Xác nhận không có service name bị ghi đè, environment bị gán sai hoặc metadata nhạy cảm bị thu thập.
8. **Triển khai rộng và theo dõi.** Kiểm tra danh sách service, truy vấn theo environment, lỗi processor và cardinality storage.
9. **Ghi nhận thay đổi schema.** Cập nhật quy ước cho SDK, Collector, dashboard và công cụ tìm kiếm để các nhóm dùng cùng tên thuộc tính.

## 15. Nguyên tắc cần nhớ

- Resource attributes mô tả service/process/workload tạo telemetry; span attributes mô tả thao tác cụ thể.
- Chuẩn hóa `service.name`, `service.namespace`, `service.version` và `deployment.environment.name` để truy vấn nhất quán.
- Dùng `resource` processor cho thao tác resource tĩnh; `resourcedetection` và `k8sattributes` cho metadata được phát hiện từ môi trường.
- `insert` phù hợp với giá trị mặc định khi thiếu; `upsert` ghi đè giá trị hiện có và chỉ nên dùng khi nguồn processor có thẩm quyền.
- Không gắn environment cố định vào Collector dùng chung nhiều môi trường nếu không phân luồng nguồn dữ liệu.
- Không đưa request ID, user ID hoặc dữ liệu biến đổi theo từng request vào resource.
- Chỉ extract Kubernetes labels/annotations cần thiết và cấp RBAC tối thiểu.
- Processor chỉ thay đổi trace mới đi qua pipeline; dữ liệu đã lưu cần migration riêng nếu muốn chuẩn hóa lịch sử.
- Xác minh kết quả trên trace mới trong Jaeger, không chỉ dựa vào việc cấu hình được nạp thành công.

Chuẩn hóa resource attributes và bổ sung thông tin môi trường giúp Jaeger v2 phân loại trace theo service, phiên bản, deployment và workload một cách nhất quán. Hãy để SDK cung cấp định danh ứng dụng, dùng Collector bổ sung metadata môi trường có thẩm quyền, và kiểm soát rõ hành động ghi đè. Khi resource phản ánh đúng nguồn phát telemetry, người vận hành có thể lọc trace chính xác hơn, so sánh các môi trường và xác định workload gây ra lỗi mà không làm sai lệch danh tính service.
