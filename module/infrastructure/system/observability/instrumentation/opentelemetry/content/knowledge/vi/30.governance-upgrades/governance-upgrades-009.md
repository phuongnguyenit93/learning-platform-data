# Quyền sở hữu cấu hình, chuẩn tài nguyên và chính sách dữ liệu

OpenTelemetry tạo telemetry từ nhiều thành phần: instrumentation trong ứng dụng Java/Spring Boot, Java Agent hoặc SDK, OpenTelemetry Collector và hệ thống lưu trữ. Khi mỗi thành phần tự đặt tên service, thêm Resource attributes hoặc quyết định dữ liệu nào được gửi đi, cùng một trace có thể mang metadata không nhất quán và telemetry có thể chứa thông tin vượt quá mục đích vận hành.

Governance cần xác định ai sở hữu từng nhóm cấu hình, nơi nào là nguồn có thẩm quyền, Resource attributes nào được chuẩn hóa và dữ liệu nào được phép xuất hiện trong traces, metrics, logs hoặc baggage. Những quy tắc này cần được quản lý như hợp đồng vận hành có version, review, kiểm thử và lịch nâng cấp.

## 1. Ba trụ cột quản trị telemetry

Một mô hình governance tốt kết hợp ba phần:

1. **Quyền sở hữu cấu hình:** xác định ai quản lý instrumentation, SDK, deployment và Collector; quy định nguồn cấu hình có thẩm quyền và cách thay đổi.
2. **Chuẩn Resource:** thống nhất định danh service, phiên bản, môi trường, instance và hạ tầng để truy vấn telemetry xuyên dịch vụ.
3. **Chính sách dữ liệu:** xác định dữ liệu nào được thu thập, xử lý, truyền, lưu, truy cập và xóa; ngăn secret hoặc dữ liệu cá nhân lọt vào telemetry.

~~~mermaid
flowchart TD
    A[Governance policy] --> B[Config ownership]
    A --> C[Resource schema]
    A --> D[Data classification]
    B --> E[Java Agent / SDK / Spring Boot]
    B --> F[OpenTelemetry Collector]
    C --> E
    C --> F
    D --> G[Instrumentation and redaction]
    D --> H[Collector and backend controls]
    E --> I[Traces / Metrics / Logs]
    F --> I
    G --> I
    H --> I
~~~

Ba phần này cần cùng được xem xét khi thêm một service, đổi cách instrument, nâng cấp Java Agent hoặc thay Collector pipeline. Chỉ chuẩn hóa tên service mà không quản lý dữ liệu attributes vẫn có thể làm lộ thông tin nhạy cảm; chỉ lọc dữ liệu ở backend thì dữ liệu đã đi qua network và các tầng trung gian.

## 2. Xác định nguồn cấu hình có thẩm quyền

Một ứng dụng có thể nhận cấu hình OpenTelemetry từ nhiều nơi:

- Java Agent: system properties, environment variables và cấu hình agent được hỗ trợ.
- OpenTelemetry SDK: cấu hình programmatic trong code hoặc autoconfiguration.
- Spring Boot starter/integration: cấu hình qua application properties, environment variables và bean wiring theo starter.
- Deployment platform: Kubernetes manifests, Helm values, secrets và runtime environment.
- Collector: receivers, processors, exporters, extensions, pipelines và internal telemetry.
- Backend: tenant, retention, access control, index, quota và alerting.

Nếu không quy định nguồn có thẩm quyền, một giá trị có thể bị đặt ở nhiều nơi. Ví dụ service name được khai báo trong Java code, Java Agent environment và Collector Resource processor; khi đổi tên, các nơi có thể không cập nhật đồng thời.

Hãy lập danh mục cấu hình và chỉ định một owner có trách nhiệm cho từng nhóm. Có thể có override theo môi trường, nhưng override phải được khai báo rõ trong cùng mô hình quản lý.

## 3. Ma trận quyền sở hữu

| Nhóm cấu hình | Owner chính | Trách nhiệm |
|---|---|---|
| Instrumentation nghiệp vụ | Nhóm phát triển service | Tên span, metric, attributes và ý nghĩa đo |
| Java Agent/SDK version | Nhóm nền tảng ứng dụng | Version pinning, tương thích runtime và lifecycle |
| Resource identity | Nhóm phát triển service cùng nền tảng runtime | service name/version và instance identity |
| Deployment environment | Nhóm vận hành nền tảng | Environment, cluster, namespace và deployment metadata |
| OTLP endpoint và credentials | Nhóm nền tảng observability | Địa chỉ receiver, TLS, authentication và secret rotation |
| Collector receivers/processors/exporters | Nhóm observability platform | Pipeline, routing, batching, filtering và export reliability |
| Data classification và redaction | Nhóm bảo mật/quyền riêng tư cùng chủ dữ liệu | Dữ liệu được phép thu thập, masking và retention |
| Backend access/retention | Nhóm vận hành backend và data governance | RBAC, tenant isolation, lưu trữ và xóa dữ liệu |
| Schema và semantic conventions | Hội đồng/chủ sở hữu telemetry platform | Quy ước tên, kiểu dữ liệu và kế hoạch migration |

Ma trận này là mẫu phân công. Tổ chức có thể gộp nhiều vai trò vào một nhóm, nhưng mỗi quyết định cần có một người hoặc nhóm chịu trách nhiệm cuối cùng. Tránh tình trạng mọi nhóm đều có thể sửa cùng một cấu hình mà không có review owner.

## 4. Ranh giới giữa ứng dụng, deployment và Collector

Ứng dụng nên sở hữu ngữ nghĩa của telemetry vì chỉ code nghiệp vụ hiểu một span hoặc metric đại diện cho hoạt động nào. Deployment sở hữu metadata môi trường và kết nối runtime. Collector sở hữu chính sách xử lý và định tuyến dữ liệu ở tầng hạ tầng.

Ví dụ:

- Ứng dụng đặt span name là `order.authorize` và ghi `payment.method` nếu thuộc schema được duyệt.
- Deployment cung cấp `service.version`, `deployment.environment.name` và thông tin Kubernetes.
- Collector xác thực OTLP client, loại bỏ attribute bị cấm, batch dữ liệu và export tới backend đúng tenant.
- Backend áp dụng retention, quyền truy cập và quota theo chính sách.

Không dùng Collector để đoán ý nghĩa nghiệp vụ của span từ URL hoặc exception message. Không để ứng dụng tự quyết định credentials production hoặc endpoint backend ngoài trust boundary của nền tảng.

## 5. Chọn một chủ sở hữu SDK trong mỗi JVM

Trong Java/Spring Boot, OpenTelemetry có thể được khởi tạo bởi Java Agent, Spring Boot starter, SDK autoconfiguration hoặc code programmatic. Nhiều cơ chế có thể cùng tồn tại trong classpath, nhưng cần xác định cơ chế nào sở hữu runtime SDK và exporter.

Quy tắc quản trị:

- Nếu Java Agent sở hữu instrumentation và SDK runtime, quản lý cấu hình theo phiên bản agent và các thuộc tính agent hỗ trợ.
- Nếu ứng dụng tự khởi tạo SDK, quản lý provider, exporter, Resource, sampler và shutdown trong code/configuration của ứng dụng.
- Nếu Spring Boot starter quản lý SDK, dùng đúng property/bean lifecycle của starter.
- Nếu Micrometer Observation bridge được sử dụng, xác định rõ quan hệ giữa MeterRegistry, ObservationHandler và OpenTelemetry SDK.
- Không khởi tạo một provider toàn cục khác chỉ để override cấu hình do agent/starter quản lý.

Hai SDK độc lập có thể tạo telemetry trùng, Resource khác nhau, exporter khác nhau hoặc shutdown không đồng bộ. Kiểm thử startup logs và telemetry output để xác nhận chỉ có đường instrumentation dự kiến.

## 6. Quản lý cấu hình bằng code và version control

Cấu hình có ảnh hưởng production nên được lưu trong repository hoặc hệ thống configuration management có audit. Một thay đổi cần có:

1. Owner và mục đích thay đổi.
2. Giá trị trước/sau hoặc diff có thể review.
3. Version Java Agent, SDK, starter và Collector liên quan.
4. Môi trường áp dụng và phạm vi rollout.
5. Kiểm thử cấu hình và data policy.
6. Kế hoạch rollback.
7. Thời điểm triển khai và người phê duyệt theo quy trình tổ chức.

Không để cấu hình production chỉ tồn tại trong thao tác thủ công trên Pod. Một chỉnh sửa trực tiếp có thể bị GitOps hoặc Operator ghi đè, hoặc không được tái tạo khi Pod thay thế.

Ví dụ cấu trúc repository:

~~~text
observability/
  java-agent/
    versions.yaml
    defaults.env
  collector/
    base/
      receivers.yaml
      processors.yaml
      exporters.yaml
      service.yaml
    environments/
      staging/
      production/
  resource-schema/
    attributes.yaml
  data-policy/
    classification.yaml
    redaction.yaml
  tests/
    resource-contract/
    telemetry-policy/
~~~

Đây là cách tổ chức minh họa. Điều quan trọng là policy, cấu hình thực thi và test được liên kết với nhau bằng review/version, không phải vị trí thư mục cụ thể.

## 7. Resource là định danh của nguồn telemetry

Resource mô tả entity phát ra telemetry, thường là service/process/container/host. Resource được gắn với traces, metrics và logs để người vận hành biết dữ liệu đến từ đâu.

Các thuộc tính thường dùng:

| Attribute | Ý nghĩa | Quy tắc quản trị |
|---|---|---|
| `service.name` | Tên service logic | Bắt buộc, ổn định giữa replicas |
| `service.namespace` | Nhóm hoặc namespace logic của service | Dùng taxonomy thống nhất |
| `service.version` | Phiên bản đang chạy | Lấy từ release/build metadata |
| `service.instance.id` | Định danh instance cụ thể | Duy nhất trong phạm vi cần phân biệt |
| `deployment.environment.name` | Môi trường triển khai | Dùng tập giá trị được chuẩn hóa |
| `cloud.region` | Region cloud | Dùng mã region chuẩn của nền tảng |
| `k8s.cluster.name` | Tên Kubernetes cluster | Được cấp bởi platform |
| `k8s.namespace.name` | Kubernetes namespace | Không dùng thay `service.namespace` |
| `k8s.pod.name` | Tên Pod | Thu thập khi cần điều tra hạ tầng |

Resource không phải nơi lưu request ID, user ID, order ID, session ID hoặc dữ liệu của một request. Những giá trị đó thay đổi theo request và có thể làm tăng cardinality hoặc lộ dữ liệu.

## 8. Chuẩn hóa service identity

`service.name` cần xác định service logic, không phải tên Pod hoặc hostname. Các replicas của cùng một service thường chia sẻ `service.name`; mỗi replica có thể có `service.instance.id` khác nhau.

Ví dụ:

~~~text
service.namespace = commerce
service.name = order-service
service.version = 2.4.1
service.instance.id = order-service-7d8f9c6d5b-x2p4q
deployment.environment.name = production
k8s.cluster.name = prod-hcm-01
k8s.namespace.name = commerce
~~~

Giá trị minh họa không phải taxonomy bắt buộc. Tổ chức cần chọn quy tắc đặt tên nhất quán, tránh tên trùng giữa các domain và không đổi service name theo từng release.

Không dùng `service.name=order-service-v2.4.1` vì version nên nằm trong `service.version`. Không dùng `service.name=pod-7d8f...` vì Pod là instance runtime, không phải service logic.

## 9. Quy tắc chọn service.instance.id

`service.instance.id` giúp phân biệt các instance cùng service khi điều tra một replica có vấn đề. Giá trị nên duy nhất trong phạm vi service và thời gian các telemetry stream có thể được so sánh.

Các lựa chọn thường gặp:

- Kubernetes Pod UID hoặc một định danh instance được tạo từ Pod identity.
- Container/runtime instance ID khi có chính sách thu thập phù hợp.
- UUID được tạo khi process khởi động.

Chọn giá trị ổn định trong vòng đời process. Không tạo `service.instance.id` mới cho từng request. Không đặt user ID, session ID hoặc hostname có chứa thông tin cá nhân vào Resource.

Resource attributes có thể trở thành dimensions của metrics backend. Nếu mỗi rollout tạo nhiều instance ID, series churn tăng theo số replica và thời gian lưu trữ. Đây có thể là chiều vận hành cần thiết, nhưng phải đánh giá chi phí và giới hạn backend.

## 10. Chuẩn hóa deployment environment

Chọn một tập giá trị environment có kiểm soát, ví dụ:

- `development`
- `test`
- `staging`
- `production`

Không để mỗi team tự đặt `prod`, `prd`, `live`, `production-eu` hoặc `prod01` cho cùng một khái niệm nếu dashboard cần tổng hợp theo environment. Nếu region/cluster cần phân biệt, dùng attributes riêng như `cloud.region` hoặc `k8s.cluster.name`.

Environment là Resource attribute. Không thêm environment vào `service.name` vì sẽ làm cùng service xuất hiện dưới nhiều định danh logic.

## 11. Gán Resource attributes trong Java Agent

Java Agent có thể nhận service identity và Resource attributes từ cấu hình. Ví dụ:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
~~~

`OTEL_SERVICE_NAME` cung cấp service name. `OTEL_RESOURCE_ATTRIBUTES` truyền các Resource attributes khác theo cú pháp key-value được Java Agent hỗ trợ. Cần xác minh danh sách biến và precedence theo đúng phiên bản agent đang pin.

Không khai báo cùng một key với giá trị khác nhau ở agent, system properties, SDK code và Collector mà không có quy tắc precedence rõ ràng. Nếu service version được inject từ build metadata, tránh hardcode một version cũ trong image hoặc manifest.

## 12. Gán Resource attributes trong Java SDK

Với ứng dụng tự sở hữu SDK, có thể tạo Resource rõ ràng và gắn vào provider:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;

Resource serviceResource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.4.1",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);

Resource resource = Resource.getDefault().merge(serviceResource);

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();
~~~

Đây là ví dụ cho ứng dụng sở hữu SDK; provider thực tế cần cấu hình reader/exporter và lifecycle đầy đủ. `Resource.getDefault()` có thể bao gồm các thuộc tính mặc định tùy SDK và detector được cấu hình. Kiểm tra kết quả Resource cuối cùng trong telemetry thay vì giả định mọi detector đều được bật.

## 13. Chuẩn Resource ở Collector

Collector có thể bổ sung metadata do platform sở hữu bằng Resource processor. Ví dụ thêm environment nếu nguồn gửi chưa có giá trị:

~~~yaml
processors:
  resource/platform_defaults:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resource/platform_defaults, batch]
      exporters: [otlp/backend]
~~~

Ví dụ chỉ minh họa processor và pipeline; receiver/exporter phải được khai báo trong cấu hình đầy đủ. `insert` chỉ thêm khi key chưa tồn tại. Nếu dùng `upsert`, giá trị platform có thể ghi đè giá trị đến từ ứng dụng. Chỉ ghi đè những trường mà platform thực sự có thẩm quyền sở hữu.

Không dùng một Resource processor chung để ghi đè `service.name` của mọi service thành tên Collector hoặc gateway. Nếu cần xác thực service identity, dùng cơ chế identity/trust riêng và mapping có chủ đích.

## 14. Resource, span, metric và log attributes khác nhau

Các lớp metadata có phạm vi khác nhau:

| Loại metadata | Phạm vi | Ví dụ |
|---|---|---|
| Resource attributes | Nguồn phát telemetry | `service.name`, `service.version`, `k8s.namespace.name` |
| Instrumentation scope | Thư viện tạo telemetry | Scope name/version/schema URL |
| Span attributes | Một operation/span | `http.route`, `db.system.name`, `error.type` |
| Metric data point attributes | Một nhóm phép đo | `http.request.method`, `http.response.status_code` |
| Log record attributes | Một sự kiện log | `event.name`, `error.type`, mã sự kiện được phép |
| Baggage | Ngữ cảnh được truyền giữa các service | Correlation key đã được duyệt |

Không đẩy mọi attribute lên Resource. Một giá trị chỉ đúng với một request nên nằm ở span/log phù hợp, còn metric attributes phải có cardinality được kiểm soát. Baggage có thể được truyền qua ranh giới dịch vụ, vì vậy cần chính sách riêng.

## 15. Chuẩn hóa schema và semantic conventions

Semantic conventions cung cấp tên và ý nghĩa thống nhất cho các thuộc tính phổ biến như HTTP, database, messaging, RPC, process và deployment. Dùng cùng quy ước giúp truy vấn và dashboard hoạt động xuyên nhiều service.

Quy tắc schema:

- Ưu tiên semantic conventions đã được chấp nhận cho domain tương ứng.
- Không tự tạo key gần giống key chuẩn nếu ý nghĩa giống nhau.
- Ghi rõ kiểu dữ liệu: string, integer, boolean hoặc array theo convention.
- Dùng route template thay raw URL.
- Dùng error type có tập giá trị được chuẩn hóa.
- Ghi lại custom attributes và owner của chúng.
- Theo dõi schema URL/semantic convention version khi hệ sinh thái hỗ trợ.

Khi convention đổi tên hoặc chuyển trạng thái ổn định, không đổi tất cả service cùng lúc nếu backend query chưa sẵn sàng. Lập migration có thời gian tương thích và cập nhật dashboard/alert.

## 16. Phân biệt Resource schema với data schema

Resource schema trả lời “telemetry đến từ đâu?”. Data schema trả lời “operation, measurement hoặc event này có ý nghĩa gì?”.

Ví dụ:

~~~text
Resource:
  service.name = order-service
  service.version = 2.4.1
  deployment.environment.name = production

Span:
  name = order.authorize
  payment.method = card
  error.type = payment_declined

Metric:
  name = app.payment.authorization.duration
  unit = s
  outcome = failure

Log:
  event.name = payment.authorization.failed
  trace_id = ...
  span_id = ...
~~~

`payment.method` hoặc `outcome` chỉ là ví dụ schema ứng dụng; cần kiểm tra chúng có nằm trong allowlist và có tập giá trị phù hợp. Không dùng Resource để lưu `payment.method` của từng request.

## 17. Phân loại dữ liệu telemetry

Trước khi instrument, phân loại dữ liệu theo độ nhạy và mục đích. Một mô hình tham khảo:

| Phân loại | Ví dụ | Chính sách telemetry |
|---|---|---|
| Public/technical | HTTP method, route template, service version | Có thể thu thập theo schema chuẩn |
| Internal operational | Cluster, namespace, queue name, error category | Thu thập theo quyền truy cập vận hành |
| Confidential business | Order reference, tenant identifier, payment metadata | Chỉ thu thập khi có mục đích rõ, giảm thiểu và giới hạn truy cập |
| Restricted/secret | Password, token, cookie, API key, private key, payment credentials | Không ghi vào telemetry |
| Personal data | Email, phone, IP, user identity, request payload có dữ liệu cá nhân | Tránh thu thập hoặc pseudonymize/redact theo chính sách được duyệt |

Tên phân loại và yêu cầu pháp lý cụ thể tùy tổ chức. Chủ dữ liệu và nhóm bảo mật cần xác định trường nào thuộc nhóm nào, ai được truy cập, lưu bao lâu và cách xử lý yêu cầu xóa.

## 18. Nguyên tắc data minimization

Chỉ thu thập dữ liệu cần để vận hành, chẩn đoán hoặc đáp ứng mục tiêu đã được phê duyệt. Trước khi thêm attribute, hãy hỏi:

1. Câu hỏi vận hành nào cần attribute này trả lời?
2. Có thể dùng nhóm/loại thay cho giá trị định danh không?
3. Attribute có thể chứa dữ liệu do client kiểm soát không?
4. Giá trị có thể làm tăng cardinality hoặc lộ thông tin cá nhân không?
5. Có thể dùng trace/log có quyền truy cập chặt hơn thay vì metric không?
6. Cần lưu trường này bao lâu?

Không ghi toàn bộ request/response body, HTTP headers, SQL parameter, exception message hoặc baggage chỉ vì instrumentation có thể truy cập chúng. Chọn trường rõ ràng, có allowlist và mô tả mục đích.

## 19. Những dữ liệu không được ghi vào telemetry

Mặc định không ghi:

- Password, access token, refresh token, API key hoặc session cookie.
- Private key, certificate private material hoặc secret manager value.
- Authorization header và cookie header.
- Thông tin thẻ thanh toán hoặc credential tài chính.
- Request/response body chứa dữ liệu cá nhân hoặc bí mật nghiệp vụ.
- SQL query chứa literal nhạy cảm hoặc parameter values.
- Exception message có thể chứa secret, email hoặc payload.
- Baggage tùy ý do client gửi mà chưa qua allowlist.

Nếu một trường bắt buộc cho điều tra, thiết kế pseudonymous reference hoặc mã lỗi đã chuẩn hóa, có owner và chính sách truy cập. Không coi việc hash một ID là tự động ẩn danh: giá trị hash vẫn có thể có cardinality cao và liên kết được với nguồn khác.

## 20. Redaction nên bắt đầu ở nguồn

Redaction tốt nhất xảy ra trước khi dữ liệu nhạy cảm được tạo thành telemetry hoặc trước khi rời process. Khi ứng dụng ghi một span/log, nó cần biết trường nào được phép. Collector có thể bổ sung lớp lọc thứ hai nhưng không nên là hàng rào duy nhất.

Một mô hình nhiều lớp:

1. **Instrumentation:** chỉ tạo attributes đã được duyệt; không ghi secret vào span/log.
2. **SDK/agent:** áp dụng giới hạn, filtering và cấu hình export phù hợp nếu có hỗ trợ.
3. **Collector:** xóa hoặc biến đổi trường bị cấm trước khi route/export.
4. **Backend:** kiểm soát access, retention, tenant và audit.
5. **CI/policy tests:** gửi marker dữ liệu giả và xác nhận không xuất hiện ở output không được phép.

Nếu dữ liệu nhạy cảm đã được gửi từ ứng dụng tới Collector, việc Collector xóa nó không ngăn dữ liệu đi qua network hoặc xuất hiện trong debug log trước processor redaction.

## 21. Ví dụ xóa attribute ở Collector

Ví dụ dùng attributes processor xóa một key đã biết:

~~~yaml
processors:
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/remove_sensitive, batch]
      exporters: [otlp/backend]
~~~

Đây là ví dụ minh họa tên keys; chỉ dùng khi schema thực tế có các key đó và processor/version hỗ trợ cấu hình tương ứng. Không ghi Authorization header vào telemetry rồi trông chờ Collector xóa. Cần ngăn instrumentation tạo trường đó ngay từ đầu.

Với dữ liệu nằm trong body, nested map, span events hoặc log body, cần chọn processor/transform phù hợp và kiểm thử chính xác đường dẫn dữ liệu. Xóa một attribute top-level không tự động xóa cùng giá trị nếu nó được copy vào một field khác.

## 22. Chính sách baggage và context propagation

Baggage là key-value context có thể được propagate giữa các service. Nó hữu ích cho correlation hoặc metadata được chia sẻ, nhưng có thể đi qua nhiều trust boundary và tăng kích thước header.

Chính sách baggage nên:

- Chỉ cho phép key có mục đích và owner rõ ràng.
- Không đưa password, token, email hoặc dữ liệu cá nhân vào baggage.
- Giới hạn số lượng key, độ dài và tổng kích thước.
- Xác định service nào được phép thêm hoặc đọc từng key.
- Xóa hoặc thay thế baggage khi đi qua ranh giới không tin cậy.
- Không tự động copy toàn bộ baggage thành metric attributes.

Không dùng baggage làm nơi truyền thông tin authorization hoặc bí mật. W3C Trace Context giúp truyền trace/span context; baggage là dữ liệu bổ sung và cần policy riêng.

## 23. Cardinality là một yêu cầu governance

Metric attributes và Resource attributes có thể tạo series hoặc dimensions ở backend. Một trường có giá trị gần như duy nhất như request ID, trace ID, user ID hoặc order ID không phù hợp làm metric dimension.

Governance cần định nghĩa:

- Allowlist metric attribute keys.
- Tập giá trị cho các thuộc tính như environment, outcome, error type.
- Route template thay raw URL.
- Cardinality budget theo service/metric nếu backend hỗ trợ.
- Quy trình review khi thêm attribute mới.
- Alert khi active series hoặc dropped points tăng bất thường.

Resource attributes như `service.instance.id`, `k8s.pod.name` và `host.id` có thể tăng series theo số instance. Đây là thông tin vận hành có thể cần thiết, nhưng cần đánh giá số replica, churn và retention. Không bổ sung request-specific IDs vào Resource để điều tra một request.

## 24. Quyền truy cập và phân tách tenant

Telemetry có thể chứa thông tin nội bộ và dữ liệu nghiệp vụ. Backend cần áp dụng quyền truy cập theo vai trò và phạm vi:

- Developer xem telemetry của service thuộc phạm vi phụ trách.
- SRE/operations xem dữ liệu vận hành cần cho incident response.
- Security team có quyền điều tra theo quy trình audit.
- Data owner phê duyệt truy cập các trường nhạy cảm.
- Platform administrators quản lý tenant, retention và access policy.

Nếu nhiều tenant hoặc business domain dùng chung Collector/backend, cần bảo đảm routing và isolation không dựa trên attribute do client tự khai báo mà không xác minh. Không tin `tenant.id` từ request header để chọn backend tenant nếu chưa xác thực danh tính và quyền.

Collector gateway có thể xác thực workload, gắn metadata đáng tin cậy và route theo identity. Backend vẫn cần kiểm soát access và tenant boundary. Một attribute đơn lẻ không phải cơ chế authorization.

## 25. Retention theo signal và mục đích

Traces, metrics và logs có đặc tính lưu trữ khác nhau:

| Signal | Mục đích thường gặp | Cân nhắc retention |
|---|---|---|
| Metrics | Xu hướng, SLO, capacity và alert | Có thể giữ lâu hơn ở dạng rollup/downsample |
| Traces | Điều tra request cụ thể và latency | Thường ngắn hơn logs/metrics do volume và chi tiết |
| Logs | Sự kiện, lỗi và audit vận hành | Phụ thuộc mức độ nhạy cảm, yêu cầu điều tra và nghĩa vụ lưu trữ |

Không có một retention period đúng cho mọi tổ chức. Data owner, security, legal/compliance và operations cần thống nhất thời gian lưu, vùng lưu trữ, backup, xóa và quy trình legal hold nếu có.

Sampling không thay thế retention policy. Sampling quyết định trace nào được giữ; retention quyết định dữ liệu đã ingest được lưu trong bao lâu. Không dùng sampling để hợp thức hóa việc thu thập trường dữ liệu bị cấm.

## 26. Quản lý cấu hình theo môi trường

Giữ một schema chung và override có kiểm soát theo environment. Ví dụ:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| `service.name` | Cùng tên logic | Cùng tên logic | Cùng tên logic |
| `service.version` | Build version | Release candidate | Release version |
| `deployment.environment.name` | `development` | `staging` | `production` |
| OTLP endpoint | Collector dev | Collector staging | Gateway production |
| Sampling | Phù hợp debug | Gần production | Theo SLO/volume policy |
| Data redaction | Dùng dữ liệu giả và policy giống prod | Bắt buộc | Bắt buộc |
| Debug exporter | Có thể bật trong local | Có thời hạn | Chỉ theo incident có kiểm soát |

Không thay service name theo environment. Không dùng dữ liệu production thật trong development nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

## 27. Kiểm soát thay đổi Collector pipeline

Collector config là một phần của policy thực thi. Mỗi thay đổi receiver, processor, exporter hoặc pipeline cần review tác động:

- Signal nào được nhận hoặc loại?
- Có thay đổi Resource hoặc attribute schema không?
- Có thay đổi redaction order không?
- Có làm mất trace context, exemplar hoặc metadata cần thiết không?
- Có thay đổi routing/tenant không?
- Có ảnh hưởng queue, memory, retry hoặc export throughput không?
- Có thay đổi TLS/auth hoặc mở network surface không?
- Rollback có khôi phục policy trước đó không?

Đặt processor redaction trước exporter và trước nhánh debug có thể ghi payload. Nếu có nhiều pipeline hoặc exporter fan-out, xác định rõ nhánh nào nhận dữ liệu gốc và nhánh nào nhận dữ liệu đã xử lý.

## 28. Quản lý version và compatibility matrix

Java Agent, OpenTelemetry API/SDK, Spring Boot starter, Collector và backend có thể được nâng cấp độc lập. Governance cần ghi nhận phiên bản đã kiểm thử cùng tương thích:

| Thành phần | Thông tin cần pin |
|---|---|
| Java runtime | JDK vendor/version và support window |
| Java Agent | Release version và checksum/image source |
| OpenTelemetry API/SDK | BOM/version thống nhất |
| Spring Boot starter/bridge | Version và cấu hình SDK ownership |
| Collector | Distribution, version và component set |
| Semantic conventions | Version/schema migration đang áp dụng |
| Backend exporter | Version/protocol compatibility |

Tránh dùng tag image thay đổi theo thời gian như `latest` cho production Collector hoặc agent. Pin version giúp tái tạo build và điều tra khác biệt sau rollout.

## 29. Quy trình nâng cấp an toàn

Một lần nâng cấp instrumentation/Collector nên theo các bước:

1. Đọc release notes và breaking changes của từng component.
2. Kiểm tra API, exporter, processor và extension bị deprecated/removed.
3. So sánh cấu hình hiện tại với schema của version đích.
4. Kiểm tra semantic conventions và Resource schema có đổi tên/ý nghĩa không.
5. Chạy unit tests cho instrumentation, View và data policy.
6. Chạy integration tests với Java Agent/Spring Boot và Collector version đích.
7. Gửi telemetry synthetic để so sánh traces, metrics, logs trước/sau.
8. Canary một service hoặc một nhóm workload.
9. Theo dõi dropped data, export errors, cardinality, CPU, memory và latency.
10. Mở rộng rollout khi kết quả đạt tiêu chí.
11. Giữ artifact/config trước đó để rollback.
12. Ghi lại version mới và owner chịu trách nhiệm.

Không nâng cấp toàn bộ service cùng lúc nếu thay đổi có thể ảnh hưởng schema hoặc dashboard. Canary giúp phát hiện sai khác khi phạm vi tác động còn nhỏ.

## 30. Schema migration và backward compatibility

Khi đổi Resource key, metric name, span attribute hoặc log field, downstream query có thể bị ảnh hưởng. Hãy phân loại thay đổi:

- **Additive:** thêm field mới không phá field cũ; thường dễ tương thích hơn nhưng vẫn cần kiểm soát cardinality và privacy.
- **Rename:** đổi key/name; cần giai đoạn chuyển tiếp hoặc cập nhật đồng bộ consumer.
- **Semantic change:** giữ tên nhưng đổi ý nghĩa/unit/value set; có thể nguy hiểm hơn rename vì dashboard vẫn chạy nhưng diễn giải sai.
- **Removal:** xóa field; cần xác nhận không còn consumer phụ thuộc.

Trong migration, có thể phát song song field cũ và mới trong khoảng thời gian giới hạn nếu policy cho phép. Không giữ hai schema vô thời hạn. Đặt ngày deprecation, owner và điều kiện kết thúc.

## 31. Kiểm thử policy trước khi release

Policy cần được kiểm thử tự động với dữ liệu giả có marker dễ nhận biết. Ví dụ:

1. Tạo một span có attribute marker đại diện cho dữ liệu bị cấm.
2. Tạo log record có body chứa marker tương tự.
3. Tạo metric có các dimensions hợp lệ và một dimension không được phép.
4. Gửi baggage chứa key được cho phép và key bị cấm.
5. Chạy Collector pipeline giống cấu hình triển khai.
6. Kiểm tra output sau redaction không còn marker bị cấm.
7. Kiểm tra các trường hợp lệ vẫn còn để không làm mất dữ liệu vận hành cần thiết.

Dùng dữ liệu tổng hợp; không đưa secret thật vào test. Test nên thất bại nếu marker nhạy cảm xuất hiện ở bất kỳ exporter branch hoặc debug output không được phép.

## 32. Kiểm thử Resource contract

Resource contract test có thể xác nhận:

- `service.name` không rỗng và thuộc danh mục service đã được quản lý.
- `service.version` khớp build/release metadata.
- `deployment.environment.name` thuộc tập giá trị được duyệt.
- `service.instance.id` duy nhất theo instance và không đổi theo request.
- Kubernetes/cloud attributes đúng nguồn và kiểu dữ liệu.
- Cùng một service dùng Resource schema nhất quán trên traces, metrics và logs.
- Không có request ID, user ID, email hoặc secret trong Resource.

Nếu Java Agent, SDK và Collector đều có thể thêm Resource attributes, test end-to-end cần kiểm tra Resource cuối cùng sau merge/processor. Không chỉ kiểm tra biến môi trường đã được khai báo.

## 33. Phát hiện configuration drift

Configuration drift xảy ra khi runtime khác với cấu hình đã review. Nguyên nhân có thể là chỉnh sửa thủ công, Secret update không đồng bộ, Pod chưa restart/reload hoặc Operator reconcile từ nguồn khác.

Biện pháp kiểm soát:

- Lưu config version hoặc commit SHA trong deployment metadata.
- Theo dõi image digest và version Collector/agent đang chạy.
- So sánh runtime config với desired config nếu nền tảng hỗ trợ.
- Audit ai thay đổi Secret, ConfigMap, Helm values hoặc custom resource.
- Cảnh báo khi service Resource schema hoặc exporter endpoint lệch chuẩn.
- Định kỳ xác nhận certificate/token rotation đã được nạp.

Không ghi secret hoặc toàn bộ config nhạy cảm vào telemetry chỉ để phát hiện drift. Dùng audit log và metadata version không nhạy cảm.

## 34. Chính sách sampling phải phù hợp data governance

Sampling quyết định lượng traces được giữ và có thể ảnh hưởng chi phí, nhưng không phải công cụ redaction. Nếu span chứa token, email hoặc payload bị cấm, việc chỉ sample một phần không làm việc thu thập đó trở nên hợp lệ.

Governance sampling cần xác định:

- Owner của sampling policy.
- Tỷ lệ/điều kiện theo environment và service.
- Có cần giữ error traces hoặc latency outliers không.
- Cách phối hợp head sampling và tail sampling.
- Giới hạn memory/decision wait của tail sampler.
- Tác động tới trace completeness và exemplars.
- Cách kiểm thử khi nhiều service phải dùng cùng trace decision.

Redact dữ liệu trước khi sampling hoặc export ở vị trí phù hợp. Không dùng user ID, tenant ID hoặc request payload làm sampling key nếu chúng nhạy cảm hoặc gây cardinality/CPU không cần thiết.

## 35. Audit và incident response

Khi phát hiện telemetry chứa dữ liệu bị cấm hoặc credentials:

1. Xác định signal, service, thời gian, Collector và backend liên quan.
2. Ngăn phát sinh dữ liệu mới bằng cách sửa instrumentation/configuration hoặc chặn route phù hợp.
3. Thu hồi/rotate credential nếu secret đã bị ghi.
4. Hạn chế quyền truy cập dataset và log chứa dữ liệu.
5. Xác định retention, replication, backup và downstream copies.
6. Thực hiện quy trình xóa/containment theo chính sách tổ chức.
7. Lưu audit trail và thông tin incident cần thiết, tránh sao chép lại secret.
8. Thêm regression test để ngăn tái diễn.

Xóa attribute ở Collector hiện tại không tự xóa dữ liệu đã được lưu ở backend, index, backup hoặc downstream archive. Cần phối hợp backend/data owner để xử lý dữ liệu đã ingest.

## 36. Bảng lỗi governance thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Cùng service có nhiều service.name | Agent, SDK và Collector đặt khác nhau | Chỉ định nguồn có thẩm quyền và test Resource cuối |
| Dashboard chia service thành nhiều nhóm | Tên service thay theo Pod/version/environment | Chuẩn hóa service name; dùng instance/version/environment riêng |
| Metrics series tăng sau rollout | Resource instance churn hoặc attribute mới cardinality cao | Kiểm tra dimensions và retention |
| Traces có email/token | Instrumentation ghi raw header/payload | Ngăn tại nguồn, redaction ở Collector và xử lý dữ liệu đã lưu |
| Chỉ một signal có Resource khác | Pipeline/SDK ownership không đồng nhất | Kiểm tra cấu hình Resource cho từng signal |
| Baggage lan sang service ngoài trust boundary | Không có allowlist/propagation policy | Lọc baggage và xác định boundary |
| Upgrade làm dashboard trống | Semantic convention hoặc metric name thay đổi | Migration schema và cập nhật query |
| Config runtime lệch Git | Sửa thủ công hoặc reconcile không đồng bộ | Drift detection, audit và rollout từ source of truth |
| Secret bị lộ trong Collector logs | Debug/detailed logging bật trước redaction | Tắt debug, rotate secret và xử lý bản ghi đã lưu |
| Nhiều SDK/exporter tạo dữ liệu trùng | Agent và starter cùng sở hữu telemetry | Chọn một SDK owner và loại instrumentation chồng lấn |

## 37. Checklist governance cho service mới

- [ ] Có owner kỹ thuật và data owner.
- [ ] Đã xác định Java Agent, SDK hoặc starter nào sở hữu runtime telemetry.
- [ ] Java Agent/SDK/starter version được pin.
- [ ] `service.name`, `service.namespace`, `service.version` và environment theo chuẩn.
- [ ] `service.instance.id` có vòng đời và uniqueness rõ ràng.
- [ ] Resource nhất quán giữa traces, metrics và logs.
- [ ] Span/metric/log attributes có schema và owner.
- [ ] Metric dimensions dùng allowlist và cardinality có kiểm soát.
- [ ] Không ghi secret, token, cookie hoặc payload nhạy cảm.
- [ ] Baggage có allowlist và giới hạn propagation.
- [ ] OTLP endpoint, TLS, authentication và secret lifecycle có owner.
- [ ] Collector routing/redaction được review.
- [ ] Backend access, tenant và retention được cấu hình.
- [ ] Unit, integration và policy tests đạt yêu cầu.
- [ ] Có dashboard/alert và quy trình incident response.

## 38. Checklist thay đổi và nâng cấp

- [ ] Change có owner, mục đích, phạm vi và reviewer.
- [ ] Version matrix của Java runtime, agent, SDK, starter và Collector được cập nhật.
- [ ] Breaking changes và deprecations đã được xem xét.
- [ ] Resource/schema migration có kế hoạch backward compatibility.
- [ ] Data classification, redaction và retention không bị suy giảm.
- [ ] Synthetic policy tests không phát hiện marker nhạy cảm ở output.
- [ ] Collector config được validate bằng đúng distribution/version.
- [ ] Canary xác minh telemetry và chi phí.
- [ ] Có rollback artifact/config đã kiểm thử.
- [ ] Runtime version/config được audit sau rollout.

## 39. Nguyên tắc thiết kế

Quản trị OpenTelemetry cần một nguồn cấu hình có thẩm quyền cho mỗi nhóm: ứng dụng sở hữu ngữ nghĩa instrumentation, deployment sở hữu metadata runtime và kết nối, Collector platform sở hữu pipeline, còn data/security owners định nghĩa phân loại, redaction, quyền truy cập và retention. Trong mỗi JVM, xác định rõ Java Agent, starter hay SDK code là chủ sở hữu runtime để tránh cấu hình và telemetry trùng lặp.

Chuẩn Resource bắt đầu từ service identity ổn định: `service.name`, `service.namespace`, `service.version`, `service.instance.id` và `deployment.environment.name`; bổ sung metadata cloud/Kubernetes theo schema chung. Giữ Resource tách khỏi span, metric, log attributes và baggage. Không dùng Resource hoặc metric dimensions để lưu dữ liệu theo từng request.

Chính sách dữ liệu cần được thực thi từ instrumentation, có lớp phòng vệ ở Collector và backend, được kiểm thử bằng dữ liệu tổng hợp và có audit. Quản lý cấu hình dưới dạng code, pin version, review thay đổi, kiểm tra drift và nâng cấp theo canary/rollback. Khi các quy tắc này được thực hiện nhất quán, traces, metrics và logs có thể được liên kết xuyên service mà vẫn giữ được định danh, chất lượng và giới hạn dữ liệu theo yêu cầu quản trị.

## Tài liệu tham khảo

- [OpenTelemetry Resource concepts](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
