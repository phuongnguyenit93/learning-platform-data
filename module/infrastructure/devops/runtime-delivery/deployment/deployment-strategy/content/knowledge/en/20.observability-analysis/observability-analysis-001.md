# Gắn nhãn phiên bản, môi trường, vùng và nhóm thử nghiệm vào dữ liệu giám sát

> **Phạm vi bài học:** Quan sát và phân tích (Observability Analysis) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn gắn metadata nhất quán vào log, metric và trace để phân tích một bản phát hành theo service version, môi trường, region và experiment variant. Mục tiêu là so sánh được hành vi giữa các phiên bản trong Rolling Update, Blue-Green, Canary và triển khai đa vùng, đồng thời kiểm soát cardinality, quyền riêng tư và độ tin cậy của dữ liệu.

## 1. Vì sao cần gắn nhãn khi triển khai nhiều phiên bản?

Trong một đợt phát hành, cùng một service có thể chạy nhiều phiên bản trên nhiều môi trường và region. Nếu dashboard chỉ hiển thị tổng request, error rate hoặc latency của toàn service, lỗi chỉ xuất hiện ở một phiên bản hoặc một vùng có thể bị che bởi phần còn lại.

Điều này cũng hữu ích với Recreate: dù phiên bản cũ bị dừng trước khi phiên bản mới nhận traffic, cần ghi nhận khoảng gián đoạn, thời điểm v2 Ready và lỗi/timeout quanh lần chuyển đổi. Với Rolling Update, Blue-Green và Canary, nhãn version giúp tách tín hiệu của các phiên bản đang cùng tồn tại hoặc cùng nhận traffic.

Ví dụ checkout v2 được triển khai ở Region A, trong khi Region B vẫn chạy v1. Canary v2 chỉ nhận 5% traffic và treatment được bật cho một nhóm thử nghiệm:

~~~text
                         Global Traffic
                               |
                    +----------+----------+
                    |                     |
                 Region A              Region B
                 production            production
                    |                     |
               checkout v2            checkout v1
               canary 5%               stable 100%
                    |                     |
              variant control       variant control
              variant treatment
                    |
             logs / metrics / traces
                    |
              Observability
                    |
       Filter: version, environment, region,
              experiment variant
~~~

Nếu không có nhãn, dashboard có thể cho thấy latency trung bình vẫn tốt vì phần lớn request đi đến v1. Nhưng p95 của v2 có thể tăng cao, hoặc chỉ Region A bị lỗi do cấu hình khác biệt.

Gắn nhãn đúng giúp trả lời các câu hỏi vận hành:

- Phiên bản nào tạo ra lỗi 5xx hoặc timeout?
- Lỗi chỉ xuất hiện ở production hay cả staging?
- Region nào có latency hoặc replication lag bất thường?
- Canary v2 có error rate cao hơn stable v1 không?
- Treatment có làm thay đổi conversion, checkout failure hoặc latency không?
- Một lỗi bắt đầu sau khi chuyển traffic hay sau khi bật feature flag?
- Sau rollback, còn request nào đi vào artifact hoặc config cũ không?

Metadata phải nhất quán giữa log, metric và trace. Nếu log ghi \`version=2.4.1\`, metric ghi \`release=v2\`, trace lại không có version, người vận hành khó ghép các bằng chứng thành một timeline.

## 2. Phân biệt bốn chiều nhãn chính

Bốn chiều được yêu cầu có ý nghĩa khác nhau:

| Chiều | Trả lời câu hỏi | Ví dụ | Tính ổn định |
| --- | --- | --- | --- |
| **Version** | Code/artifact nào đang xử lý? | \`2.4.1\`, image digest, release ID | Ổn định trong vòng đời artifact |
| **Environment** | Workload đang chạy ở môi trường nào? | \`dev\`, \`staging\`, \`production\` | Thường ổn định theo deployment |
| **Region** | Workload hoặc request thuộc vùng nào? | \`ap-southeast-1\`, \`us-east-1\` | Ổn định theo cluster/region |
| **Experiment variant** | Request được phân vào nhánh thử nghiệm nào? | \`control\`, \`treatment\` | Thay đổi theo request/user assignment |

Không nên gộp bốn chiều vào một chuỗi như \`checkout-prod-ap-southeast-1-v2-treatment\`. Chuỗi kết hợp khó lọc, khó tổng hợp và tạo ra nhiều giá trị nhãn khi một chiều thay đổi.

Nên giữ từng chiều riêng để có thể nhóm theo version, environment, region hoặc variant. Một truy vấn có thể lọc production, sau đó so sánh v1/v2, rồi chia theo region hoặc variant.

### 2.1. Version của service và version của release

Phân biệt:

- **Service version:** phiên bản artifact/build, ví dụ 2.4.1.
- **Image digest:** định danh bất biến của container image.
- **Release ID:** một lần triển khai cụ thể, có thể bao gồm cùng artifact nhưng config khác.
- **Deployment revision:** revision của Deployment/controller trong nền tảng.

Hai Pod có thể chạy cùng service version nhưng thuộc hai release khác nhau do feature flag hoặc cấu hình khác. Khi cần điều tra sâu, lưu cả \`service.version\` và release ID, nhưng chỉ đưa các chiều có giá trị bounded vào metric labels.

### 2.2. Environment không phải region

\`production\` là môi trường; \`ap-southeast-1\` là region. Một môi trường production có thể có nhiều region. Không đặt region vào environment hoặc tạo tên môi trường riêng như \`production-singapore\` nếu cần phân tích độc lập hai chiều.

### 2.3. Experiment variant không phải service version

Một phiên bản v2 có thể phục vụ cả control và treatment. Nếu gắn variant vào metadata của Pod, toàn bộ request đến Pod sẽ bị gán cùng variant dù assignment thực tế có thể theo user hoặc request. Variant thường là thuộc tính của request/trace hoặc exposure event, không phải thuộc tính cố định của process.

## 3. Gắn nhãn đúng nơi: Resource, Span và Metric

Một nguyên tắc quan trọng của OpenTelemetry là phân biệt metadata của **resource** với thuộc tính của từng **span** hoặc **metric datapoint**.

### 3.1. Resource attributes

Resource mô tả thực thể tạo ra telemetry: service, process, container, Pod hoặc host. Các giá trị thường ổn định trong vòng đời instance:

- \`service.name\`: tên service.
- \`service.version\`: phiên bản artifact.
- \`deployment.environment.name\`: môi trường triển khai.
- \`cloud.region\`: region cloud.
- \`k8s.cluster.name\`: cluster Kubernetes.
- \`k8s.namespace.name\`: namespace.
- \`k8s.deployment.name\`: Deployment.
- \`service.instance.id\`: định danh instance.

Ví dụ resource của một Pod checkout:

~~~text
service.name = checkout
service.version = 2.4.1
deployment.environment.name = production
cloud.region = ap-southeast-1
k8s.cluster.name = prod-sg-01
k8s.namespace.name = production
k8s.deployment.name = checkout
service.instance.id = checkout-7c9d8f6b7d-x4p2m
~~~

Các thuộc tính này nên được tạo tại ứng dụng/SDK hoặc bổ sung từ Kubernetes metadata processor trong OpenTelemetry Collector. Giá trị phải phản ánh đúng workload đang phát telemetry.

### 3.2. Span attributes

Span mô tả một operation hoặc request cụ thể. Thuộc tính có thể gồm:

- HTTP route và method.
- Kết quả feature flag của request.
- Experiment name và variant.
- Dependency hoặc database operation.
- Release/config revision nếu cần chẩn đoán một lần request cụ thể.

Ví dụ:

~~~text
span.name = POST /checkout
experiment.name = checkout-new-pricing
experiment.variant = treatment
feature_flag.key = checkout.newPricing
deployment.release_id = rel-2026-11-30-04
http.response.status_code = 200
~~~

Trong ví dụ, \`experiment.name\`, \`experiment.variant\` và \`deployment.release_id\` là thuộc tính ứng dụng tự định nghĩa cho bài học, không được hiểu là mọi hệ thống OpenTelemetry đều tự sinh chúng. Ứng dụng hoặc instrumentation phải gắn giá trị từ assignment/config thực tế.

### 3.3. Metric attributes

Metric attributes dùng để nhóm và lọc số liệu tổng hợp. Có thể dùng:

- service name/version.
- environment.
- region.
- bounded experiment variant nếu cần so sánh kết quả theo nhánh.
- route template hoặc status class có tập giá trị kiểm soát.

Metric không nên mang mọi thuộc tính của span. Các ID riêng lẻ như request ID, trace ID, user ID, session ID, order ID hoặc raw URL thường tạo cardinality rất lớn và làm tăng chi phí lưu trữ/truy vấn.

### 3.4. Bảng chọn vị trí

| Thuộc tính | Resource | Span/request | Metric label |
| --- | --- | --- | --- |
| service.version | Có | Có thể kế thừa từ resource | Có, nếu số phiên bản được kiểm soát |
| deployment.environment.name | Có | Có thể kế thừa | Có |
| cloud.region | Có | Có thể kế thừa | Có |
| experiment.variant | Không nếu Pod phục vụ nhiều variant | Có | Chỉ khi variant bounded và cần phân tích |
| request_id | Không | Có thể có trong log/trace theo policy | Không |
| user_id/session_id | Không | Chỉ khi cần và được bảo vệ; thường dùng pseudonymous reference | Không |
| trace_id | Không | Có trong trace/log correlation | Không |
| image digest | Resource hoặc deployment metadata | Có thể kế thừa | Cân nhắc vì giá trị dài và thay đổi mỗi build |

## 4. Chuẩn hóa tên và giá trị metadata

Nếu mỗi team dùng tên khác nhau, cùng một chiều sẽ bị phân mảnh:

~~~text
version, app_version, build, release_version
env, environment, deployment_env
region, aws_region, zone
variant, ab_group, experiment_bucket
~~~

Hãy thống nhất một taxonomy dùng chung và ghi rõ nguồn dữ liệu chuẩn.

### 4.1. Gợi ý taxonomy dựa trên OpenTelemetry

| Ý nghĩa | Tên thuộc tính gợi ý | Nguồn |
| --- | --- | --- |
| Service | \`service.name\` | Service config/SDK |
| Artifact version | \`service.version\` | Build metadata |
| Environment | \`deployment.environment.name\` | Deployment config |
| Cloud region | \`cloud.region\` | Cloud/cluster config |
| Cluster | \`k8s.cluster.name\` | Kubernetes metadata |
| Namespace | \`k8s.namespace.name\` | Kubernetes metadata |
| Deployment | \`k8s.deployment.name\` | Kubernetes metadata |
| Pod | \`k8s.pod.name\` | Kubernetes metadata |
| Release ID | \`deployment.release_id\` | Pipeline/deployment system |
| Experiment | \`experiment.name\` | Experiment assignment |
| Variant | \`experiment.variant\` | Assignment result |

Tên \`service.name\`, \`service.version\`, \`deployment.environment.name\`, \`cloud.region\` và \`k8s.*\` theo các semantic convention liên quan của OpenTelemetry. \`deployment.release_id\`, \`experiment.name\` và \`experiment.variant\` là custom attributes trong ví dụ; cần ghi rõ owner và schema nội bộ.

Không tự tạo nhiều alias cho cùng ý nghĩa. Nếu hệ thống cũ đang dùng \`deployment.environment\`, lập kế hoạch chuyển đổi theo semantic convention/version của SDK và Collector đang triển khai; tránh đổi tên đồng loạt mà không kiểm tra dashboard, alert và exporter.

### 4.2. Giá trị phải canonical

Chọn một cách viết nhất quán:

- Environment: \`production\`, \`staging\`, \`development\`.
- Variant: \`control\`, \`treatment\`, \`holdout\`.
- Region: mã region chính thức của cloud/platform.
- Version: semantic version hoặc build version theo quy ước đã chọn.
- Service name: tên chuẩn duy nhất, không thêm Pod suffix.

Không trộn \`prod\`, \`production\`, \`prd\` trong cùng một hệ thống nếu chúng cùng chỉ một môi trường. Không dùng tên hiển thị thay cho mã region ổn định.

### 4.3. Không suy đoán metadata từ request

Region của workload nên lấy từ cluster/node/cloud metadata hoặc cấu hình deployment có kiểm soát. Experiment variant phải lấy từ assignment engine hoặc exposure event. Không suy ra variant từ IP, cookie chưa xác thực hoặc tên Pod.

## 5. Gắn metadata vào OpenTelemetry SDK

Ứng dụng nên tạo Resource một lần khi khởi tạo SDK, sau đó các span và metric được tạo sẽ gắn với Resource đó.

Ví dụ cấu hình qua biến môi trường:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES="service.version=2.4.1,deployment.environment.name=production,cloud.region=ap-southeast-1,deployment.release_id=rel-2026-11-30-04"
~~~

Các biến môi trường trên là ví dụ cho một workload production. Trong hệ thống thật, version và release ID nên được inject từ build/deployment pipeline; environment và region nên đến từ cấu hình cluster đã được quản lý.

### 5.1. Gắn experiment vào span theo request

Ví dụ pseudocode:

~~~text
handleCheckout(request):
    assignment = experimentClient.evaluate(
        name = "checkout-new-pricing",
        subject = request.subject
    )

    with tracer.startSpan("POST /checkout") as span:
        span.setAttribute("experiment.name", "checkout-new-pricing")
        span.setAttribute("experiment.variant", assignment.variant)
        span.setAttribute("feature_flag.key", "checkout.newPricing")

        return checkoutService.execute(
            request,
            pricingVariant = assignment.variant
        )
~~~

Đây là pseudocode minh họa. Trong thực tế, chỉ gắn variant khi assignment hợp lệ và có thể truy vết. Nếu assignment chưa được xác định, dùng giá trị như \`unassigned\` hoặc không gắn attribute theo schema đã thống nhất; không mặc định tất cả request là control.

### 5.2. Propagate context qua service boundary

Khi Checkout gọi Inventory hoặc Order service, trace context cần được propagate qua HTTP/gRPC/message header theo chuẩn instrumentation. Nếu experiment variant ảnh hưởng hành vi downstream và cần phân tích xuyên service, truyền một context an toàn, có kiểm soát:

- Dùng trace context chuẩn để nối span.
- Truyền experiment context qua header/message field đã định nghĩa.
- Xác minh giá trị ở downstream trước khi dùng.
- Không tin một header do client public tự gửi để quyết định quyền hoặc phân nhóm.
- Không để downstream tự đánh giá lại variant khác với assignment gốc nếu thiết kế yêu cầu assignment ổn định.

Không đưa toàn bộ user profile hoặc thông tin nhạy cảm vào baggage/trace context. Baggage có thể lan qua nhiều service và hệ thống logging.

### 5.3. Ghi rõ assignment và exposure

Assignment có thể được tạo nhưng người dùng chưa thực sự thấy treatment. Để phân tích thử nghiệm, cần phân biệt:

- Assignment: người dùng được phân vào variant.
- Exposure: hành vi treatment thực sự được hiển thị hoặc thực thi.
- Outcome: kết quả nghiệp vụ sau exposure.

Không coi một span request bất kỳ là exposure nếu tính năng chưa được thực thi. Event exposure nên có experiment name, variant, subject reference được bảo vệ, timestamp và definition version phù hợp với policy dữ liệu.

## 6. Kubernetes: lấy version, environment, region và Pod metadata

Kubernetes có thể cung cấp metadata qua labels, annotations và Downward API. Hãy chọn nguồn chuẩn để tránh mỗi ứng dụng tự gắn giá trị khác nhau.

### 6.1. Gắn labels lên Pod template

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/version: "2.4.1"
    observability.example.com/environment: production
    observability.example.com/region: ap-southeast-1
    observability.example.com/release-id: rel-2026-11-30-04
spec:
  replicas: 4
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
        app.kubernetes.io/version: "2.4.1"
        observability.example.com/environment: production
        observability.example.com/region: ap-southeast-1
        observability.example.com/release-id: rel-2026-11-30-04
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
~~~

Labels trong \`spec.template.metadata.labels\` được gắn vào Pod. Label trên Deployment metadata không tự động xuất hiện trên Pod nếu không đặt trong Pod template.

Các label \`observability.example.com/*\` là quy ước minh họa do tổ chức tự định nghĩa. Dùng cùng key/value giữa Deployment, Collector và dashboard. Không dùng label có giá trị thay đổi liên tục như request ID hoặc user ID.

### 6.2. Lấy metadata runtime bằng Downward API

~~~yaml
env:
  - name: K8S_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: K8S_POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: K8S_POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: DEPLOYMENT_ENVIRONMENT
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['observability.example.com/environment']
  - name: CLOUD_REGION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['observability.example.com/region']
~~~

Downward API đọc metadata của Pod hiện tại. Nếu label không tồn tại, giá trị có thể rỗng hoặc Pod spec không đáp ứng mong muốn; pipeline nên validate cấu hình trước khi rollout.

Region label tự gắn phải được kiểm tra với cluster thực tế. Không để một Pod ở Region B mang label Region A do values file sai.

### 6.3. Không dùng Pod name thay service version

Pod name thay đổi khi replica được tạo lại. Version nên phản ánh artifact; Pod name/UID chỉ dùng để xác định instance cụ thể trong log/trace hoặc resource metadata. Không nhóm dashboard theo Pod name nếu mục tiêu là so sánh release vì sẽ tạo quá nhiều series.

## 7. Bổ sung Kubernetes metadata trong OpenTelemetry Collector

OpenTelemetry Collector có thể enrich telemetry với metadata Kubernetes. Cấu hình mẫu:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection

  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: cloud.region
        value: ap-southeast-1
        action: upsert

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, resource]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, resource]
      exporters: [debug]
~~~

Đây là ví dụ tối giản để minh họa processor; cấu hình thực tế cần exporter, authentication, batching, memory limiter, TLS và endpoint của backend quan sát.

### 7.1. RBAC và Pod association

Collector dùng service account cần quyền đọc metadata Pod/namespace/ReplicaSet/Deployment tương ứng. Chỉ cấp quyền tối thiểu cần thiết. Nếu Collector không liên kết được telemetry với Pod, resource attributes Kubernetes có thể thiếu.

Ưu tiên gắn \`k8s.pod.uid\` hoặc metadata association đáng tin cậy. Association dựa trên connection có thể không phù hợp nếu Collector nhận telemetry qua gateway/proxy và connection peer không còn là Pod gốc.

### 7.2. Metadata enrichment không thay thế application attributes

Collector có thể biết Pod, namespace và Deployment, nhưng không tự biết request thuộc experiment variant nào. Variant phải được gắn tại application/request hoặc exposure pipeline. Không cố suy variant từ Pod label nếu một Pod phục vụ nhiều nhánh.

### 7.3. Cấu hình theo region/environment

Nếu mỗi cluster chạy Collector riêng, giá trị environment/region có thể được cấu hình theo deployment values hoặc resource detection phù hợp. Cần kiểm tra cấu hình không bị copy nhầm giữa cluster. Không hardcode cùng region vào một Collector dùng chung cho nhiều region nếu nó xử lý telemetry của cả hai.

## 8. Gắn nhãn trong logs

Log nên là structured JSON thay vì chỉ là câu text không có field chuẩn.

Ví dụ:

~~~json
{
  "timestamp": "2026-11-30T10:15:22.410Z",
  "severity": "ERROR",
  "message": "inventory reservation timed out",
  "service.name": "checkout",
  "service.version": "2.4.1",
  "deployment.environment.name": "production",
  "cloud.region": "ap-southeast-1",
  "k8s.namespace.name": "production",
  "deployment.release_id": "rel-2026-11-30-04",
  "experiment.name": "checkout-new-pricing",
  "experiment.variant": "treatment",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Ví dụ chỉ minh họa cấu trúc. Log thực tế cần dùng tên field thống nhất theo log schema của tổ chức; không bắt buộc dùng dấu chấm trong JSON key nếu backend không hỗ trợ tốt.

### 8.1. Log correlation

Các field trace_id/span_id giúp mở trace liên quan từ một log. Khi request đi qua nhiều service, mỗi service nên ghi cùng trace ID và version/resource metadata của chính nó. Nhờ vậy có thể thấy một request được xử lý bởi Checkout v2, Inventory v1 và Order v2.

### 8.2. Không log payload nhạy cảm

Không ghi:

- Access token, refresh token, cookie hoặc session secret.
- Số thẻ, CVV, payment credential.
- Raw email, số điện thoại, địa chỉ nếu không có mục đích và quyền rõ.
- Full request body chỉ để thuận tiện debug.
- User ID dạng raw trong mọi log nếu có thể dùng pseudonymous reference.

Nếu cần correlation theo subject, dùng ID đã pseudonymize/tokenize theo policy và giới hạn quyền truy cập. Việc gắn experiment variant không cần tiết lộ danh tính người dùng.

## 9. Gắn nhãn trong metrics và kiểm soát cardinality

Metric giúp so sánh xu hướng và alert. Nhưng mỗi tổ hợp label tạo một time series. Nếu gắn nhãn không kiểm soát, số series có thể tăng nhanh, làm tốn RAM, disk, network và thời gian truy vấn.

### 9.1. Các nhãn bounded phù hợp

Thường có thể dùng các chiều có tập giá trị hữu hạn và được quản lý:

- service name.
- service version trong phạm vi release được giữ.
- environment.
- region.
- HTTP method.
- route template.
- status class.
- experiment variant với số nhánh nhỏ, cố định.

Ví dụ metric:

~~~text
http_server_requests_total{
  service_name="checkout",
  service_version="2.4.1",
  environment="production",
  region="ap-southeast-1",
  experiment_variant="treatment",
  route="/checkout",
  status_class="2xx"
}
~~~

Tên label trong ví dụ là dạng Prometheus minh họa. Khi export OpenTelemetry metrics sang Prometheus, quy tắc chuyển tên attribute thành label có thể phụ thuộc exporter/backend; hãy kiểm tra schema thực tế trong hệ thống của bạn.

### 9.2. Các nhãn không nên đưa vào metric

Tránh label có giá trị gần như mỗi request một lần:

- request_id, trace_id, span_id.
- user_id, session_id, order_id.
- raw URL chứa path parameter.
- email, IP đầy đủ hoặc device identifier.
- exception message tự do.
- SQL query hoặc payload fragment.
- release timestamp chính xác nếu mỗi deploy tạo một giá trị và giữ series lâu dài.

Thay vì raw URL \`/orders/12345\`, dùng route template \`/orders/{orderId}\`. Thay vì exception message, dùng exception type hoặc error category có danh sách giới hạn.

### 9.3. Version label cũng cần retention

Version là chiều hữu ích nhưng mỗi release tạo giá trị mới. Nếu giữ metric series vô thời hạn và triển khai liên tục, cardinality sẽ tăng theo thời gian. Có thể:

- Giữ chi tiết version trong khoảng điều tra cần thiết.
- Dùng release channel/ring bounded cho dashboard tổng quan.
- Lưu image digest/release ID trong logs/traces/deployment events.
- Giữ lịch sử release ở hệ thống metadata thay vì nhét mọi chi tiết vào metric labels.
- Xóa series cũ theo retention của backend.

Không bỏ version khỏi mọi metric chỉ vì cardinality; hãy chọn metric quan trọng và giới hạn retention/label scope hợp lý.

### 9.4. Experiment variant có giới hạn

\`control\` và \`treatment\` là nhãn bounded. Tuy nhiên, \`experiment.name\` hoặc experiment ID có thể tăng theo từng thử nghiệm. Nếu số experiment đồng thời lớn, việc đưa mọi experiment ID vào metric labels có thể tạo cardinality cao. Dùng traces/exposure events hoặc analytics store cho phân tích chi tiết, và chỉ thêm experiment label vào metrics khi có nhu cầu vận hành rõ ràng.

### 9.5. Ước tính cardinality

Số series xấp xỉ tích số số giá trị của từng label:

\[
N \approx |service| \times |version| \times |environment| \times |region| \times |variant| \times |route| \times |status|
\]

Ví dụ 8 service × 4 version còn giữ × 3 environment × 3 region × 2 variant × 30 route × 5 status class tạo tối đa 259.200 tổ hợp trước khi tính các chiều khác. Không phải tổ hợp nào cũng xuất hiện, nhưng phép nhân giúp phát hiện thiết kế nhãn quá rộng.

## 10. Ví dụ PromQL phân tích theo version, environment và region

Giả sử Prometheus nhận các label \`service_version\`, \`deployment_environment_name\` và \`cloud_region\`.

### 10.1. Request rate theo version và region

~~~promql
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

Truy vấn này giúp so sánh lượng request giữa các phiên bản và region. Nếu một version nhận ít request bất thường, cần kiểm tra traffic routing/Canary weight.

### 10.2. Error ratio theo version

~~~promql
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production",
    status_class=~"5xx"
  }[5m])
)
/
sum by (service_version, cloud_region) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

Trong hệ thống thực tế, tên metric/label phải khớp exporter. Cần xử lý trường hợp mẫu số bằng 0 và tránh so sánh ratio khi traffic quá thấp.

### 10.3. p95 latency theo version và region

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version, cloud_region) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="checkout",
      deployment_environment_name="production"
    }[5m])
  )
)
~~~

Histogram cần cùng bucket boundaries nếu muốn so sánh chính xác. Không tính p95 bằng cách lấy trung bình p95 của từng Pod; phải aggregate bucket trước rồi mới tính quantile.

### 10.4. So sánh Canary với Stable

~~~promql
sum by (service_version, experiment_variant) (
  rate(http_server_requests_total{
    service_name="checkout",
    deployment_environment_name="production"
  }[5m])
)
~~~

Nếu variant được gắn đúng vào metric datapoint, truy vấn có thể cho biết request phân bố giữa control/treatment theo version. Nếu variant chỉ nằm trong trace, dùng trace/exposure analytics thay vì giả định Prometheus có label đó.

### 10.5. Không nhầm correlation với causation

Nếu treatment có latency cao hơn, cần kiểm tra cohort, route, region, payload size và traffic mix có tương đương không. Nhãn giúp phân đoạn dữ liệu; nó không tự chứng minh biến thể là nguyên nhân. Dùng experiment design và analysis plan để kết luận tác động.

## 11. Dashboard và alert cho release

Dashboard release nên hỗ trợ drill-down từ tổng quan đến từng chiều.

### 11.1. Hàng tổng quan

- Request rate và traffic weight theo version.
- Error rate và timeout theo version/region.
- p50/p95/p99 latency.
- Saturation CPU, memory, connection pool.
- Pod Ready/Unavailable và restart.
- Queue lag, retry, DLQ nếu service có worker.
- Business metric như checkout success, payment failure hoặc order completion.

### 11.2. Bộ lọc dashboard

Nên có các bộ lọc:

- Service.
- Environment.
- Region/cluster.
- Service version/release.
- Experiment name/variant nếu metric hỗ trợ.
- Route/operation.
- Time range và deployment marker.

Bộ lọc mặc định nên chọn production và một service cụ thể, nhưng vẫn cho phép xem tổng hợp qua các region. Không dùng dashboard variable có thể tạo query cardinality hoặc scan quá lớn mà không có giới hạn.

### 11.3. Deployment marker

Ghi sự kiện deployment vào dashboard hoặc event store:

~~~json
{
  "event": "deployment.started",
  "service.name": "checkout",
  "service.version": "2.4.1",
  "deployment.release_id": "rel-2026-11-30-04",
  "deployment.environment.name": "production",
  "cloud.region": "ap-southeast-1",
  "timestamp": "2026-11-30T10:00:00Z"
}
~~~

Deployment marker giúp đối chiếu thời điểm tăng error/latency với thời điểm rollout. Cần phân biệt started, traffic-shifted, completed và rollback; chỉ ghi “deployed” một lần có thể không đủ để hiểu tiến trình Canary.

### 11.4. Alert có scope rõ

Alert nên chỉ rõ:

- Service và environment.
- Version/release nếu đủ tín hiệu.
- Region.
- Metric/threshold/window.
- Link dashboard/trace.
- Runbook và owner.

Ví dụ: error ratio của checkout v2 tại production Region A vượt ngưỡng trong 5 phút, trong khi v1 vẫn ổn. Alert tổng service có thể chưa kích hoạt vì v1 chiếm phần lớn traffic.

## 12. Trace sampling và liên kết metric-log-trace

Không phải mọi trace đều được lưu. Sampling có thể giảm chi phí nhưng cần tránh bỏ qua lỗi hiếm hoặc Canary.

### 12.1. Giữ trace lỗi và trace của release mới

Có thể cấu hình tail sampling để ưu tiên trace có error, latency cao hoặc thuộc version đang Canary. Cần bảo đảm processor có đủ memory và decision wait time; nếu không, trace có thể bị drop trước khi quyết định sampling.

Sampling là chính sách lưu trace, không phải cách tính request rate hoặc error ratio. Metric nên được ghi nhận độc lập, không suy ra tổng số request từ số trace đã sample.

### 12.2. Exemplar

Nếu backend hỗ trợ exemplars, histogram metric có thể liên kết một sample với trace ID. Khi thấy p95 tăng, người vận hành có thể mở trace đại diện để xem dependency, database và thời gian từng span.

Không đưa trace ID thành metric label. Exemplar là cơ chế liên kết phù hợp hơn mà không tạo một time series cho mỗi trace.

### 12.3. Correlation xuyên service

Một trace có thể đi qua nhiều service/version:

~~~text
Gateway v3
  |
  +--> Checkout v2 (Region A, treatment)
          |
          +--> Inventory v1 (Region A)
          |
          +--> Pricing v2 (Region B)
          |
          +--> Order Consumer v2
~~~

Mỗi span mang resource metadata của service thực hiện nó; request-level experiment context được propagate khi cần. Không ghi đè resource version của downstream bằng version của upstream. Điều này cho phép xác định chính xác service nào tạo lỗi.

## 13. Bảo mật và quyền riêng tư của metadata

Metadata có thể vô tình trở thành dữ liệu nhạy cảm nếu gắn subject ID hoặc cohort quá chi tiết.

### 13.1. Data minimization

Chỉ gắn những chiều cần cho vận hành và phân tích. Thông thường, environment, region, service version và variant bounded là đủ cho dashboard release. Không gắn user identity vào mọi metric.

### 13.2. Pseudonymization

Nếu cần nối exposure với outcome theo người dùng, dùng pseudonymous subject key trong hệ thống analytics được kiểm soát, không đưa raw identifier vào telemetry công khai. Hash không tự động làm dữ liệu vô danh; nếu có thể liên kết lại, vẫn cần kiểm soát truy cập và retention.

### 13.3. Tránh cardinality leak

Một label như \`experiment_group=user-12345\` vừa làm cardinality tăng vừa tiết lộ thông tin. Variant chỉ nên là giá trị nhóm như control/treatment. Nếu cần cohort chi tiết, dùng bảng assignment có quyền truy cập phù hợp.

### 13.4. Retention và access control

- Giới hạn quyền truy cập trace/log chứa metadata request-level.
- Đặt retention theo mục đích vận hành và policy dữ liệu.
- Mask field nhạy cảm tại source hoặc Collector trước khi export.
- Audit truy cập và export.
- Không gửi telemetry có PII đến backend/region không được phép xử lý dữ liệu đó.

## 14. Kiểm tra chất lượng metadata trước rollout

Metadata thiếu hoặc sai có thể làm dashboard đưa ra quyết định sai. Thêm một quality gate:

| Kiểm tra | Cách xác minh | Điều kiện đạt |
| --- | --- | --- |
| Version | Đối chiếu build/image digest | Mọi Pod báo đúng artifact |
| Environment | So với deployment target | Không có Pod production mang staging |
| Region | So với cluster/cloud metadata | Region label đúng vị trí thật |
| Service name | So với service catalog | Không có alias ngoài quy ước |
| Release ID | So với pipeline record | Có thể truy về một release |
| Experiment variant | So với assignment/exposure record | Chỉ control/treatment hợp lệ |
| Resource consistency | So log/metric/trace | Các signal có cùng resource identity |
| Cardinality | Ước lượng series và kiểm tra backend | Trong quota/limit |
| Missing attributes | Query tỷ lệ thiếu theo version | Không vượt ngưỡng |
| Privacy | Kiểm tra payload/labels | Không có secret/PII ngoài policy |

### 14.1. Kiểm tra missing metadata

Theo dõi tỷ lệ telemetry thiếu version/environment/region. Nếu v2 quên gắn \`service.version\`, dashboard có thể gộp v2 vào nhóm unknown và làm sai release comparison.

Không tự động gán giá trị mặc định như \`version=unknown\` rồi coi quality gate đạt. Ghi nhận thiếu metadata, alert owner và chặn traffic expansion nếu dữ liệu này là điều kiện release.

### 14.2. Kiểm tra consistency giữa signals

Gửi một synthetic request qua service và xác minh:

- Log có trace ID tương ứng.
- Trace có resource version/environment/region đúng.
- Metric được tăng trong đúng service/version/region.
- Experiment variant khớp assignment.
- Deployment marker có release ID tương ứng.

## 15. Runbook phân tích sự cố theo version/environment/region/variant

Khi alert xuất hiện:

1. **Scope:** lọc đúng service và environment; xác định region/version bị ảnh hưởng.
2. **Traffic:** so sánh request volume và traffic weight; xác minh nhãn có đủ coverage.
3. **Symptoms:** xem error rate, latency, saturation và business metric.
4. **Trace:** mở trace lỗi/slow để xác định dependency và operation.
5. **Variant:** nếu liên quan experiment, so control/treatment trên cohort hợp lệ.
6. **Change timeline:** đối chiếu deployment marker, config revision và feature flag.
7. **Containment:** pause traffic shift, tắt flag hoặc rollback theo runbook.
8. **Verify:** xác nhận metric phục hồi theo version/region và không còn request vào bản lỗi.
9. **Record:** lưu release ID, query, trace reference, thời điểm và quyết định.

### 15.1. Ví dụ chẩn đoán

Dashboard cho thấy:

- Checkout v1 tại Region A: error ratio 0,2%.
- Checkout v2 tại Region A: error ratio 4,8%.
- Checkout v1 tại Region B: error ratio 0,3%.
- Treatment v2: checkout latency p95 cao hơn control.

Các bước:

- Kiểm tra v2 có nhận đúng 5% traffic không.
- So sánh route và payload mix giữa control/treatment.
- Mở trace lỗi v2 để tìm downstream timeout.
- Kiểm tra release/config marker.
- Nếu lỗi liên quan treatment, tắt flag; nếu lỗi nằm ở artifact v2, dừng Canary/rollback.
- Xác minh tỷ lệ lỗi giảm và request mới không còn đi vào path lỗi.

Không kết luận chỉ từ p95 nếu sample quá nhỏ hoặc variant assignment không chính xác. Kiểm tra số request, confidence interval và data quality theo experiment plan.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ gắn version ở tên dashboard | Log/trace/metric không thể ghép | Gắn resource attributes ở source/Collector |
| Gắn experiment variant vào Pod | Một Pod có thể phục vụ nhiều variant | Gắn vào request/span/exposure event |
| Dùng region thay environment | Không phân biệt staging và production cùng region | Giữ hai chiều độc lập |
| Dùng Pod name làm version | Mỗi replica tạo nhóm riêng | Dùng service.version; Pod name chỉ định danh instance |
| Đưa request ID/user ID vào metric label | Cardinality bùng nổ và có thể lộ dữ liệu | Giữ ID trong trace/log có kiểm soát |
| Không chuẩn hóa tên label | Dashboard chia thành nhiều nhóm alias | Taxonomy và canonical values |
| Gán version mặc định khi thiếu | Che lỗi instrumentation | Alert missing attribute và sửa nguồn |
| Ghi đè resource version bằng upstream | Trace không phản ánh service thực thi | Mỗi service tự gắn resource của mình |
| Dùng sampled trace để tính request rate | Số liệu bị lệch do sampling | Dùng metric counter/histogram |
| Không có deployment marker | Khó liên hệ thay đổi với incident | Ghi release lifecycle events |
| Đưa experiment ID mọi lần vào metric | Tăng series theo từng thử nghiệm | Chỉ dùng bounded variant hoặc analytics store |
| Không kiểm tra region label | Có thể chẩn đoán nhầm vùng | Đối chiếu với cluster/cloud metadata |
| Không bảo vệ metadata request-level | PII/secret lan vào telemetry | Data minimization, masking và RBAC |

## 17. Bài thực hành: so sánh Canary theo version, region và experiment variant

### Mục tiêu

- Gắn service version, environment và region vào resource.
- Gắn experiment variant vào request/span đúng cách.
- Xuất log, metric và trace có thể tương quan.
- Tạo dashboard so sánh stable/canary.
- Kiểm tra cardinality và privacy.
- Dùng nhãn để quyết định tiếp tục, pause hoặc rollback.

### Điều kiện lab

- Kubernetes cluster thử nghiệm có hai namespace hoặc hai cluster mô phỏng hai region.
- Checkout v1 và v2.
- OpenTelemetry SDK/Collector hoặc telemetry agent tương đương.
- Prometheus/Grafana và backend trace/log tùy môi trường.
- Experiment assignment giả lập với control/treatment.
- Synthetic request không chứa dữ liệu cá nhân thật.

### Thực hành A — Gắn resource metadata

1. Deploy checkout v1 ở staging Region A.
2. Gắn service.name, service.version, environment, region và cluster.
3. Kiểm tra resource attributes trong trace và log.
4. Deploy checkout v2 với release ID khác.
5. Xác nhận dashboard phân biệt v1/v2 mà không nhóm theo Pod name.
6. Cố ý bỏ service.version và xác nhận metadata quality alert phát hiện.

### Thực hành B — Gắn experiment variant theo request

1. Cấu hình experiment có control/treatment.
2. Gửi request qua assignment engine.
3. Gắn experiment.name và experiment.variant vào span/exposure event.
4. Gửi nhiều request qua cùng một Pod nhưng thuộc hai variant khác nhau.
5. Xác nhận variant thay đổi theo request, còn resource version của Pod không đổi.
6. Xác minh downstream trace nhận context cần thiết.

### Thực hành C — Dashboard và PromQL

1. Tạo request counter và latency histogram có label bounded.
2. Truy vấn request rate theo service_version và region.
3. Truy vấn error ratio theo version.
4. Truy vấn p95 latency theo version/region.
5. Nếu metric có experiment_variant, so sánh control/treatment.
6. Mở trace exemplar hoặc trace ID từ log khi backend hỗ trợ.

### Thực hành D — Cardinality và privacy

1. Thêm thử request_id làm metric label trong lab.
2. Quan sát số series tăng theo request.
3. Gỡ label request_id khỏi metric.
4. Giữ trace_id trong log/trace correlation theo policy.
5. Thử đưa raw user ID vào variant label và xác nhận privacy/cardinality gate chặn.
6. Thay bằng giá trị control/treatment bounded.

### Thực hành E — Quyết định release

1. Chạy stable v1 và Canary v2.
2. Chuyển một phần traffic sang v2.
3. Theo dõi error, latency, CPU và business metric theo version/region.
4. So sánh treatment với control trên cohort đủ mẫu.
5. Mô phỏng lỗi chỉ ở v2 Region A.
6. Dừng tăng traffic hoặc rollback theo release gate.
7. Xác minh dashboard phản ánh đúng trạng thái sau hành động.

### Nhật ký lab

| Mốc | Version | Environment | Region | Variant | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | staging | region-a | control | Metadata đầy đủ |
| Candidate | v2 | staging | region-a | control/treatment | Span phân biệt variant |
| Multi-region | v2 | staging | region-b | control/treatment | Region đúng |
| Cardinality test | v2 | staging | region-a | bounded | Không có ID cá nhân trong metric |
| Canary | v1/v2 | production mô phỏng | A/B | control/treatment | Dashboard so sánh |
| Incident drill | v2 lỗi | production mô phỏng | region-a | treatment | Pause/rollback được xác minh |

Số liệu trong lab chỉ để thực hành. Ghi image digest, release ID, config revision, metric query và trace reference để có thể tái lập.

## 18. Tự kiểm tra kiến thức

1. Vì sao service version, environment và region thường phù hợp làm resource attributes?
2. Vì sao experiment variant nên gắn theo request/span thay vì Pod trong hệ thống có nhiều variant?
3. Phân biệt service.version và deployment.release_id.
4. Vì sao không nên đưa trace_id hoặc user_id vào Prometheus label?
5. Khi nào experiment variant có thể dùng làm metric label?
6. Vì sao một trace đi qua nhiều service không nên dùng version của upstream làm resource version cho tất cả span?
7. OpenTelemetry Collector Kubernetes attributes processor cần cơ chế gì để liên kết telemetry với Pod?
8. Vì sao metric counter/histogram phù hợp hơn sampled traces để tính request rate và error ratio?
9. Nếu service.version bị thiếu ở v2, dashboard có thể dẫn đến quyết định sai như thế nào?
10. Những kiểm tra nào cần đạt trước khi dùng dashboard làm release gate?

**Gợi ý đối chiếu:** (1) chúng mô tả service instance/deployment và có tập giá trị kiểm soát; (2) cùng Pod có thể xử lý nhiều request thuộc variant khác nhau; (3) service.version định danh artifact, release ID định danh lần triển khai/cấu hình cụ thể; (4) mỗi ID tạo series mới và có thể lộ thông tin; (5) khi số variant bounded, cần cho phân tích vận hành và được kiểm soát cardinality; (6) mỗi service có artifact/version riêng; (7) RBAC và pod association bằng resource attribute/connection phù hợp; (8) sampling bỏ một phần trace nên không đại diện toàn bộ traffic; (9) request v2 có thể bị gộp vào unknown hoặc v1 và che lỗi; (10) metadata completeness/consistency, cardinality, privacy, traffic coverage, query correctness và deployment marker.

---

**Nguyên tắc vận hành:** gắn version, environment và region ở cấp resource; gắn experiment variant tại request/span hoặc exposure event; dùng metric labels có tập giá trị bounded; giữ request/trace/user ID ở log/trace có kiểm soát. Chuẩn hóa taxonomy, xác minh metadata với nguồn deployment/assignment và kiểm tra cardinality trước khi dùng dashboard để quyết định tiếp tục Canary hay rollback.
