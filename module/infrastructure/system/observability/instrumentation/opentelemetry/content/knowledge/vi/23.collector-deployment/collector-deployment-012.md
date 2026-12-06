# Tách môi trường và quản lý cấu hình triển khai

Một hệ thống Java/Spring Boot thường chạy ở nhiều môi trường như development, staging và production. Mỗi môi trường có endpoint Collector, backend, credential, giới hạn tài nguyên và chính sách lưu trữ khác nhau. Nếu dùng chung một cấu hình không kiểm soát, telemetry staging có thể đi vào backend production, token có thể bị dùng nhầm hoặc một thay đổi thử nghiệm có thể ảnh hưởng dịch vụ đang chạy.

OpenTelemetry Collector cần được triển khai với cấu hình có thể tái lập, kiểm tra và rollback. Cách thực hành phổ biến là giữ phần pipeline chung trong cấu hình nền, cung cấp giá trị theo môi trường bằng Helm values, environment variables hoặc secret manager, rồi triển khai Collector riêng theo trust boundary. Cấu hình cuối cùng phải xác định rõ receiver, processor, exporter, Resource attributes và credential đang hoạt động.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, Collector tiếp nhận telemetry từ các ứng dụng Java/Spring Boot và chuyển tới hệ thống lưu trữ. Tách môi trường giúp traces, metrics và logs được định tuyến đúng nơi, có identity rõ ràng và tuân theo chính sách bảo mật, dung lượng, retention riêng của từng môi trường.

## 1. Vì sao phải tách môi trường?

Mỗi môi trường phục vụ một mục đích khác nhau:

| Môi trường | Mục đích | Đặc điểm cấu hình |
|---|---|---|
| Development | Phát triển và debug | Có thể dùng debug exporter, dữ liệu thử nghiệm và sampling linh hoạt |
| Staging | Kiểm tra trước phát hành | Cấu hình gần production, endpoint và credential riêng |
| Production | Phục vụ người dùng thật | TLS/mTLS, authentication, giới hạn tài nguyên, retry/queue và kiểm soát truy cập chặt |

Không chỉ thay endpoint giữa các môi trường. Cần tách cả:

- Credential và certificate.
- Namespace, tenant hoặc project ở backend.
- Chính sách sampling và lọc dữ liệu.
- Retention, quota và giới hạn ingest.
- Resource attributes như environment và service version.
- Network policy, firewall và quyền truy cập endpoint quản trị.
- Quy mô Collector và số replica.

Một lỗi cấu hình thường gặp là đổi endpoint production nhưng giữ token staging, hoặc đặt Resource environment thành production trong file dùng chung cho staging. Hãy xem endpoint, credential và Resource identity là một bộ cấu hình nhất quán.

## 2. Chọn topology triển khai Collector

Có ba mô hình thường gặp. Chúng có thể được kết hợp trong cùng một hệ thống.

~~~mermaid
flowchart TB
    subgraph A["Ứng dụng và Collector agent"]
      APP1[Spring Boot pod A] --> AGENT1[Collector sidecar hoặc node agent]
      APP2[Spring Boot pod B] --> AGENT2[Collector sidecar hoặc node agent]
    end
    AGENT1 --> GW[Collector gateway theo môi trường]
    AGENT2 --> GW
    GW --> TRACE[Trace backend]
    GW --> METRIC[Metrics backend]
    GW --> LOG[Logs backend]
~~~

| Mô hình | Vị trí | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| Agent/DaemonSet | Gần workload hoặc trên mỗi node | Thu thập telemetry cục bộ, Kubernetes metadata, giảm cấu hình endpoint trong từng app | Quản lý tài nguyên theo node và bảo vệ endpoint local |
| Sidecar | Cùng pod/container group với ứng dụng | Cần cô lập cấu hình hoặc identity theo workload | Tăng số container và chi phí vận hành |
| Gateway | Một nhóm Collector tập trung | Xử lý, routing, sampling và export tập trung | Cần HA, capacity planning và phân vùng tenant/environment |

Một kiến trúc phổ biến dùng Collector agent gần ứng dụng để nhận OTLP local, sau đó chuyển dữ liệu tới gateway của đúng môi trường. Gateway chịu trách nhiệm xử lý chung, định tuyến backend và áp dụng chính sách tập trung.

Không có một topology bắt buộc cho mọi hệ thống. Chọn dựa trên lưu lượng, số workload, yêu cầu isolation, khả năng vận hành Kubernetes và độ phức tạp mạng.

## 3. Tách Collector theo môi trường

Với hệ thống có yêu cầu isolation rõ ràng, triển khai Collector riêng cho development, staging và production. Mỗi môi trường có:

- Deployment hoặc DaemonSet riêng.
- Service DNS và OTLP endpoint riêng.
- ConfigMap hoặc cấu hình triển khai riêng.
- Secret, client certificate và backend credential riêng.
- Resource environment cố định theo môi trường.
- Quota, retention và network policy riêng.

~~~mermaid
flowchart LR
    DEV[Dev workloads] --> DC[Dev Collector]
    STG[Staging workloads] --> SC[Staging Collector]
    PRD[Production workloads] --> PC[Production Collector]
    DC --> DB[Dev backends]
    SC --> SB[Staging backends]
    PC --> PB[Production backends]
~~~

Cách tách này làm giảm nguy cơ telemetry thử nghiệm đi vào hệ thống production. Nó cũng cho phép staging thử Collector version hoặc processor policy mới mà không ảnh hưởng production.

Nếu dùng gateway chung cho nhiều môi trường, phải có cơ chế xác thực và routing đáng tin cậy. Không chỉ dựa vào deployment.environment.name do client tự gửi, vì client có thể khai báo sai hoặc giả mạo giá trị đó. Dùng identity từ certificate, workload identity, Kubernetes metadata hoặc gateway policy để xác minh nguồn trước khi gắn tenant/environment.

## 4. Giữ cấu hình nền và giá trị theo môi trường

Một cấu hình nền nên chứa cấu trúc pipeline ổn định: receiver, processor, exporter và service pipelines. Các giá trị thay đổi theo môi trường nên được đưa ra ngoài:

| Giá trị | Cách quản lý thường dùng |
|---|---|
| Collector receiver ports | ConfigMap hoặc Helm values |
| Backend endpoint | Helm values hoặc environment variable |
| Environment name | Helm values hoặc environment variable |
| TLS CA path | ConfigMap/Secret volume theo trust model |
| Client certificate/private key | Secret manager hoặc Kubernetes Secret |
| Bearer token/API key | Secret manager hoặc Kubernetes Secret |
| Queue directory và resource limits | Helm values hoặc deployment config |
| Replica count và autoscaling limits | Helm values hoặc platform configuration |

Không đặt secret trong ConfigMap, file values công khai hoặc Docker image. ConfigMap phù hợp với cấu hình không bí mật; credential và private key phải được cấp qua secret mechanism.

Khi dùng Helm, một chart có thể giữ cấu trúc template chung và mỗi môi trường có values file riêng. Ví dụ:

~~~text
deploy/
  otel-collector/
    templates/
      configmap.yaml
      deployment.yaml
      service.yaml
    values-dev.yaml
    values-staging.yaml
    values-production.yaml
~~~

Các values file cần được quản lý trong version control. Secret nên được tham chiếu từ secret manager hoặc được inject trong pipeline triển khai; không commit token hoặc private key vào repository.

## 5. Environment variable substitution trong Collector

Collector hỗ trợ thay biến môi trường trong cấu hình bằng cú pháp ${env:VARIABLE_NAME}. Cách này giúp dùng chung cấu trúc YAML nhưng thay endpoint hoặc giá trị theo deployment:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: ${env:DEPLOYMENT_ENV}
        action: upsert

exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_TOKEN}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/environment, batch]
      exporters: [otlp]
~~~

Ví dụ minh họa cơ chế substitution; cấu hình exporter và header phải khớp component/version đang dùng. Environment variable phải tồn tại trong process Collector. Nếu biến bắt buộc bị thiếu hoặc rỗng, Collector có thể không khởi động hoặc exporter không xác thực được.

Không in giá trị secret ra log để debug substitution. Có thể xác nhận biến đã được inject bằng cách kiểm tra cấu hình deployment hoặc secret reference mà không hiển thị nội dung credential.

## 6. Phân biệt cấu hình Collector với Resource của ứng dụng

Collector có thể thêm environment attribute bằng resource processor, nhưng cần xác định nguồn nào là authoritative.

Với một Collector riêng cho từng môi trường, có thể đặt deployment.environment.name theo cấu hình deployment của Collector. Với gateway chung nhận telemetry từ nhiều môi trường, một giá trị environment cố định trên gateway sẽ gán sai cho một số ứng dụng.

Ở phía ứng dụng Java Agent, có thể đặt:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging
~~~

Nếu Collector cần xác minh hoặc bổ sung environment, nên dựa trên identity tin cậy như Kubernetes namespace, workload identity hoặc certificate subject. Không ghi đè Resource do ứng dụng gửi chỉ vì Collector có một giá trị mặc định; trước tiên phải xác định nguồn nào được tin cậy và chính sách precedence.

service.name mô tả dịch vụ logic; service.instance.id phân biệt instance; deployment.environment.name mô tả môi trường triển khai. Không dùng tên pod làm service.name, vì mỗi replica sẽ bị xem như một service khác nhau.

## 7. Ví dụ Docker Compose cho hai môi trường

Trong môi trường local hoặc integration test, có thể dùng cùng image Collector nhưng truyền cấu hình và endpoint khác nhau:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:0.120.0
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector-config.yaml:/etc/otelcol/config.yaml:ro
    env_file:
      - .env.staging
    ports:
      - "4317:4317"
      - "4318:4318"
~~~

File .env.staging có thể cung cấp endpoint và tên môi trường cho local integration test, nhưng không commit file chứa token thật. Với production, dùng secret manager hoặc cơ chế secret của nền tảng thay vì file .env trên máy triển khai.

Khi chạy staging và production, dùng project/network/namespace riêng, endpoint riêng và credential riêng. Không chạy hai Collector cùng bind một port trên cùng host network.

## 8. Triển khai trên Kubernetes bằng ConfigMap và Secret

ConfigMap chứa Collector configuration không nhạy cảm. Secret chứa token hoặc certificate. Deployment mount ConfigMap và inject secret vào container:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-collector-config
  namespace: observability-staging
data:
  config.yaml: |
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
    processors:
      memory_limiter:
        check_interval: 1s
        limit_mib: 1024
      resource/environment:
        attributes:
          - key: deployment.environment.name
            value: staging
            action: upsert
      batch:
        timeout: 5s
    exporters:
      otlp:
        endpoint: ${env:OTEL_BACKEND_ENDPOINT}
        headers:
          Authorization: ${env:OTEL_BACKEND_TOKEN}
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, resource/environment, batch]
          exporters: [otlp]
~~~

Deployment có thể tham chiếu cấu hình và Secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.120.0
          args: ["--config=/conf/config.yaml"]
          env:
            - name: OTEL_BACKEND_ENDPOINT
              value: https://staging-telemetry.example.internal:4317
            - name: OTEL_BACKEND_TOKEN
              valueFrom:
                secretKeyRef:
                  name: otel-backend-credentials
                  key: token
          ports:
            - name: otlp-grpc
              containerPort: 4317
          volumeMounts:
            - name: collector-config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: collector-config
          configMap:
            name: otel-collector-config
~~~

Trong ví dụ, các placeholder endpoint và token được thay bằng biến môi trường trong Collector config; token thực được inject từ Kubernetes Secret. Cần bổ sung Service, TLS, probes, resources, securityContext, network policy và các pipeline metrics/logs theo môi trường thực tế.

Kubernetes Secret cần được bảo vệ bằng RBAC, encryption at rest và giới hạn quyền mount. Không phải cứ dùng loại resource Secret là credential tự động được bảo vệ khỏi mọi người có quyền đọc API.

## 9. Helm values theo môi trường

Helm giúp dùng chung chart nhưng cung cấp values riêng:

~~~yaml
# values-staging.yaml
replicaCount: 2

collector:
  environment: staging
  image:
    repository: otel/opentelemetry-collector-contrib
    tag: "0.120.0"
  backend:
    endpoint: https://staging-telemetry.example.internal:4317
    existingSecret: otel-backend-credentials
  resources:
    requests:
      cpu: 250m
      memory: 512Mi
    limits:
      cpu: "1"
      memory: 1Gi
~~~

Production có thể dùng values-production.yaml với endpoint, số replica, resource limits và secret reference riêng. Chart template cần render đúng các giá trị đó vào ConfigMap, Deployment, Service và Secret reference.

Không dùng một values file duy nhất với nhiều điều kiện khó kiểm soát theo tên namespace. Các file theo môi trường giúp reviewer thấy rõ staging và production khác nhau ở đâu. Nếu có nhiều region hoặc tenant, có thể thêm lớp values riêng nhưng cần tránh tạo quá nhiều biến thể không được kiểm thử.

## 10. Version hóa image và cấu hình

Collector components và config schema có thể thay đổi giữa các phiên bản. Không dùng tag latest trong production. Pin image tag hoặc digest, và cập nhật có kế hoạch.

Mỗi lần triển khai nên xác định được:

- Collector distribution và version.
- Config revision hoặc Git commit.
- Helm chart version và values revision.
- Java Agent/SDK version tương thích với OTLP endpoint.
- Backend endpoint, protocol và authentication mode.
- Resource limits, replica count và queue settings.

Có thể gắn config checksum vào Pod template để Kubernetes tạo rollout khi ConfigMap thay đổi. Nếu dùng GitOps, để controller đồng bộ manifest đã review; tránh sửa ConfigMap trực tiếp bằng tay vì thay đổi đó sẽ tạo drift so với repository.

Giữ cấu hình đã biết hoạt động tốt để rollback. Không cập nhật đồng thời Collector image, semantic conventions, exporter protocol và routing policy nếu chưa có kiểm thử tương thích; chia thay đổi lớn thành các đợt có thể quan sát.

## 11. Tách endpoint và credential theo môi trường

Ví dụ mapping:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| OTLP endpoint | Dev Collector | Staging Collector | Production Collector |
| Token/certificate | Dev credential | Staging credential | Production credential |
| Backend tenant/project | dev | staging | prod |
| Resource environment | development | staging | production |
| Sampling | Linh hoạt để debug | Gần production | Theo SLO/cost policy |
| Retention | Ngắn | Theo kiểm thử | Theo yêu cầu vận hành |
| Network access | Developer/test network | CI và staging workloads | Workload được phê duyệt |

Không tái sử dụng production token trong staging hoặc development. Không cho Collector development export trực tiếp tới production backend chỉ vì hai môi trường dùng cùng vendor.

Nếu dùng cùng backend cluster, cần tenant/project/index riêng và quyền ingest riêng. Kiểm tra query, retention và access policy để người dùng staging không đọc được telemetry production.

## 12. Tách pipeline và routing trong gateway dùng chung

Khi gateway nhận telemetry từ nhiều workload, có thể dùng pipeline riêng hoặc routing policy để chuyển tín hiệu tới backend phù hợp. Nhưng quyết định route cần dựa trên identity đã xác thực.

Các lựa chọn:

- Triển khai gateway riêng theo môi trường hoặc tenant để isolation đơn giản.
- Dùng receiver endpoint hoặc credential riêng cho từng tenant.
- Dùng routing processor/connector sau bước xác thực và chuẩn hóa identity.
- Dùng Kubernetes metadata hoặc workload identity để bổ sung environment.
- Tách exporter và backend tenant theo policy.

Không route chỉ dựa trên attribute deployment.environment.name do ứng dụng gửi nếu chưa xác minh. Một client có thể tự khai báo production và đẩy dữ liệu vào pipeline production nếu gateway tin attribute đó vô điều kiện.

Nếu routing theo header, header phải được authenticator/gateway xác minh hoặc được gắn lại từ identity đáng tin cậy. Không coi một header tùy ý là bằng chứng tenant.

## 13. Quản lý secret và certificate

Credential của Collector có thể gồm bearer token, API key, CA bundle, client certificate và private key. Quy tắc quản lý:

1. Cấp credential riêng theo môi trường và workload.
2. Lưu trong secret manager hoặc Kubernetes Secret được bảo vệ.
3. Giới hạn RBAC và quyền file trong container.
4. Không commit secret vào Git, ConfigMap hoặc image.
5. Không in secret vào log, debug output hoặc shell transcript.
6. Theo dõi thời hạn certificate và token.
7. Xoay vòng credential có overlap để tránh gián đoạn.
8. Thu hồi credential cũ sau khi xác minh credential mới hoạt động.

Nếu Collector chỉ đọc credential khi startup, thay Secret file có thể chưa cập nhật exporter đang chạy. Xác nhận cơ chế reload của version và component; nếu không hỗ trợ reload, dùng rollout có kiểm soát để process nạp credential mới.

## 14. Resource sizing và scaling

Collector tiêu thụ CPU và memory tùy lưu lượng telemetry, số pipeline, processor, batch size, queue, cardinality và kích thước attributes/events.

Các yếu tố cần đo:

- Spans, metric data points và log records mỗi giây.
- Kích thước OTLP payload và số request export.
- CPU/memory usage và garbage collection.
- Queue occupancy, retry và exporter failures.
- Số series và số Resource groups.
- Disk I/O nếu dùng persistent queue.
- Network throughput giữa agent, gateway và backend.

Bắt đầu với tải đại diện trong staging, đặt requests/limits và theo dõi trước khi tăng replica. Với gateway stateless, có thể scale ngang theo CPU, throughput hoặc queue pressure. Nếu dùng tail sampling, cần bảo đảm spans của cùng trace được gửi về cùng collector instance hoặc dùng routing/load-balancing strategy phù hợp; scale ngẫu nhiên có thể làm tail sampler thiếu một phần trace.

Persistent queue và file storage cần volume riêng cho từng replica nếu implementation không hỗ trợ chia sẻ. Không mount cùng một queue directory vào nhiều pod rồi giả định có thể scale ngang an toàn.

## 15. High availability và rollout

Collector gateway thường chạy nhiều replica phía sau Kubernetes Service hoặc load balancer. Để giảm gián đoạn:

- Dùng readiness/liveness probes phù hợp.
- Có PodDisruptionBudget khi cần bảo đảm số replica tối thiểu.
- Cấu hình graceful termination và thời gian shutdown đủ cho flush.
- Dùng rolling update với maxUnavailable phù hợp.
- Giữ capacity dư để một replica dừng mà các replica còn lại vẫn nhận tải.
- Kiểm tra queue và retry khi backend gián đoạn.
- Với tail sampling hoặc stateful routing, bảo đảm cùng trace được gom về đúng collector.

HA không tự đảm bảo không mất telemetry. Nếu ứng dụng gửi tới gateway qua một endpoint nhưng tất cả replica đều không sẵn sàng, SDK/agent queue có giới hạn và có thể drop dữ liệu. Cần xác định mục tiêu mất dữ liệu chấp nhận được và kiểm thử outage.

## 16. Quản lý cấu hình thay đổi và rollout an toàn

Một thay đổi cấu hình có thể làm Collector không khởi động, không nhận OTLP, drop telemetry hoặc export sai backend. Quy trình triển khai nên gồm:

1. Review diff của cấu hình và values theo môi trường.
2. Kiểm tra component có trong đúng Collector distribution.
3. Validate config bằng đúng binary/version sẽ chạy.
4. Chạy integration test với OTLP mẫu cho traces, metrics và logs.
5. Deploy canary hoặc một replica trước nếu topology cho phép.
6. Kiểm tra health, accepted/refused telemetry, exporter failures và backend ingest.
7. Mở rộng rollout khi số liệu ổn định.
8. Rollback image/config revision nếu lỗi vượt ngưỡng.

Một số distribution cung cấp lệnh validate cấu hình, ví dụ:

~~~bash
otelcol validate --config=file:/etc/otelcol/config.yaml
~~~

Tên binary và cú pháp có thể khác giữa Collector Core, Contrib hoặc custom distribution. Hãy chạy lệnh validation của đúng binary được pin trong deployment; không lấy kết quả validate từ một phiên bản khác làm bằng chứng cho image production.

## 17. Phát hiện config drift

Config drift xảy ra khi cấu hình đang chạy khác với cấu hình đã review trong repository. Nguyên nhân thường gặp:

- Sửa ConfigMap trực tiếp bằng tay.
- Deploy một image tag khác với manifest.
- Secret reference đổi nhưng không được ghi nhận trong release.
- Helm values khác nhau giữa pipeline CI và thao tác thủ công.
- Collector được khởi động với file config khác đường dẫn dự kiến.

Để giảm drift:

- Quản lý manifest và values trong Git.
- Pin image và chart version.
- Gắn config revision/checksum vào deployment.
- Dùng GitOps hoặc CI/CD có audit trail.
- Kiểm tra command/args thực tế của process.
- Lưu lại config revision đã triển khai cùng release metadata.

Không lưu plaintext secret trong repository chỉ để có thể so sánh cấu hình. So sánh secret reference, version ID hoặc checksum an toàn thay vì giá trị bí mật.

## 18. Kiểm thử sự cô lập giữa môi trường

Một bài kiểm thử cần chứng minh dữ liệu không đi nhầm nơi:

1. Gửi span có Resource environment development từ workload dev.
2. Gửi span có Resource environment staging từ workload staging.
3. Gửi span từ workload production bằng credential production.
4. Xác nhận mỗi workload kết nối đúng Collector endpoint.
5. Xác nhận Collector export tới đúng backend tenant/project.
6. Thử dùng staging credential tới production endpoint và xác nhận bị từ chối.
7. Thử client tự khai báo environment khác với identity đã xác thực và xác nhận gateway xử lý theo policy.
8. Kiểm tra dashboard và retention không trộn dữ liệu giữa môi trường.
9. Xác nhận token/certificate không xuất hiện trong logs hoặc telemetry.
10. Thử rollout/rollback Collector config và kiểm tra telemetry tiếp tục được nhận.

Không chỉ dựa vào Resource attribute trong backend để xác nhận isolation. Cần kiểm tra endpoint, identity, authentication policy và backend tenant thực tế.

## 19. Lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Staging telemetry xuất hiện trong production | Dùng nhầm endpoint hoặc credential | Tách endpoint, secret và backend tenant |
| Tất cả telemetry có environment production | Hard-code Resource attribute trong config dùng chung | Đưa environment thành value theo deployment hoặc xác minh metadata |
| Collector không khởi động | Thiếu env variable, sai component hoặc config schema | Validate bằng đúng binary/version |
| ConfigMap đổi nhưng pod không nhận config | File mount không reload hoặc process không hỗ trợ hot reload | Dùng rollout/checksum hoặc reload mechanism được hỗ trợ |
| Token mới không có hiệu lực | Exporter giữ credential cũ | Xác minh reload; rollout có kiểm soát |
| Gateway quá tải sau scale down | Capacity dự phòng không đủ | Tăng headroom và kiểm thử disruption |
| Tail sampling thiếu spans | Cùng trace bị phân tán qua nhiều collector | Dùng load-balancing/routing theo trace ID |
| Queue mất sau pod replacement | Queue nằm trên ephemeral filesystem | Dùng persistent volume phù hợp |
| Dashboard trộn môi trường | Backend tenant/index hoặc Resource filter không rõ | Tách tenant/project và kiểm tra identity |
| Config production khác Git | Sửa thủ công hoặc deploy sai values | Khôi phục từ revision đã review và bật drift detection |

## 20. Quy trình triển khai Collector theo môi trường

1. Chọn topology agent, sidecar hoặc gateway theo lưu lượng và yêu cầu isolation.
2. Quyết định tách Collector deployment theo môi trường hay dùng gateway chung có identity/routing được xác thực.
3. Giữ cấu trúc pipeline chung; đưa endpoint, environment, replica và resource limits thành values theo môi trường.
4. Lưu config không nhạy cảm trong Git/ConfigMap; lưu token và private key trong secret manager.
5. Đặt Resource identity nhất quán cho service, instance và deployment environment.
6. Tách OTLP endpoint, credential, backend tenant và network policy.
7. Pin Collector distribution/image version và config revision.
8. Validate config bằng đúng binary sẽ triển khai.
9. Kiểm thử traces, metrics, logs, authentication và isolation trước khi rollout.
10. Deploy canary/rolling update, theo dõi health, queue, exporter failures và backend ingest.
11. Có rollback cho cả image, config và values.
12. Rà soát config drift, secret rotation và capacity định kỳ.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, triển khai Collector theo môi trường cần quản lý đồng thời topology, endpoint, identity, credential, backend tenant và tài nguyên. Cấu hình nền giúp pipeline nhất quán; values và secret theo môi trường quyết định nơi nhận dữ liệu và quyền gửi. Khi deployment được version hóa, kiểm thử isolation, rollout có canary và có rollback, telemetry từ Java/Spring Boot sẽ đến đúng hệ thống mà vẫn dễ mở rộng và vận hành.
