# Bổ sung metadata máy chủ, dịch vụ và Kubernetes

OpenTelemetry Collector có thể bổ sung Resource attributes cho telemetry trước khi gửi đến backend. Các metadata như hostname, hệ điều hành, cloud region, service identity, Kubernetes namespace, pod, node và deployment giúp người vận hành nhóm dữ liệu theo nơi phát sinh và xác định workload gây ra lỗi hoặc độ trễ. Việc enrich cần dựa trên nguồn dữ liệu đáng tin cậy và được thực hiện nhất quán giữa traces, metrics và logs.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thường gửi telemetry qua OTLP đến Collector. Bài này trình bày cách dùng `resourcedetection`, `resource` và `k8sattributes` processors; phân biệt Resource attributes với attributes của từng record; chọn pod association phù hợp với agent/gateway topology; cấu hình RBAC và allowlist metadata; đồng thời kiểm soát thứ tự processor, cardinality và dữ liệu nhạy cảm.

## 1. Resource metadata giúp trả lời câu hỏi nào?

Resource mô tả thực thể phát ra telemetry. Khi backend nhận một trace, metric hoặc log record, Resource cho biết dữ liệu đến từ service, process, host hoặc workload nào.

Ví dụ một request được xử lý bởi pod `checkout-api-7f9c8` trên node `worker-03` ở namespace `commerce`. Resource có thể chứa:

| Attribute | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `service.name` | `checkout-api` | Tên logic của service |
| `service.namespace` | `commerce` | Nhóm hoặc miền chứa service |
| `service.version` | `2.8.0` | Phiên bản ứng dụng |
| `deployment.environment.name` | `production` | Môi trường triển khai |
| `host.name` | `worker-03` | Host hoặc node phát telemetry |
| `host.id` | `node-uid-...` | Định danh host nếu detector cung cấp |
| `k8s.namespace.name` | `commerce` | Kubernetes namespace |
| `k8s.pod.name` | `checkout-api-7f9c8` | Tên pod |
| `k8s.pod.uid` | `...` | UID duy nhất của pod |
| `k8s.deployment.name` | `checkout-api` | Deployment sở hữu workload |
| `k8s.node.name` | `worker-03` | Node chạy pod |

Resource attributes được gắn ở cấp nguồn phát telemetry. Chúng phù hợp cho thông tin ổn định trong vòng đời process hoặc workload. Các giá trị như `http.route`, `http.request.method`, `error.type` hay `order.status` thường mô tả span/log/measurement cụ thể và nên nằm ở record attributes theo semantic conventions tương ứng.

## 2. Phân biệt Resource attributes và record attributes

Collector có nhiều processor cùng có thể thao tác trên metadata, nhưng phạm vi dữ liệu khác nhau:

| Loại metadata | Phạm vi | Ví dụ |
|---|---|---|
| Resource attributes | Service, process, host, pod hoặc instance | `service.name`, `host.name`, `k8s.pod.uid` |
| Span attributes | Một span | `http.route`, `db.system`, `checkout.channel` |
| Log record attributes | Một log event | `log.level`, `error.type`, `order.status` |
| Metric datapoint attributes | Một chuỗi dữ liệu metric | `http.request.method`, `http.route` |

Nếu dùng Resource processor để thêm `service.name`, mọi telemetry thuộc Resource đó sẽ được nhận diện cùng service. Nếu dùng Attributes processor để thêm `service.name` vào từng span hoặc log record, dữ liệu có thể bị phân loại sai tầng và không nhất quán với metrics.

Resource attributes cũng không nên chứa ID thay đổi theo từng request hoặc người dùng. Các giá trị duy nhất làm tăng số Resource groups và có thể làm backend khó tổng hợp, tốn bộ nhớ và chi phí lưu trữ.

## 3. Ba processor thường dùng để enrich

Collector có thể kết hợp ba processor với nhiệm vụ riêng:

| Processor | Vai trò | Ví dụ metadata |
|---|---|---|
| `resourcedetection` | Phát hiện metadata từ môi trường chạy và hạ tầng | host name, OS, cloud region, cloud instance |
| `resource` | Chèn, cập nhật, xóa hoặc hash Resource attributes theo cấu hình | `service.namespace`, environment, service version |
| `k8sattributes` | Tra cứu Kubernetes API để gắn metadata của pod/workload | namespace, pod, deployment, node, label được chọn |

`resourcedetection` và `k8sattributes` thường thuộc Collector Contrib hoặc distribution có đóng gói các component này. `resource` processor có trong các distribution phổ biến, nhưng vẫn cần xác nhận component availability và schema đúng phiên bản.

Không có processor nào tự chạy chỉ vì được khai báo. Các processor phải được tham chiếu trong `processors` của pipeline signal tương ứng trong `service.pipelines`.

## 4. Phát hiện host và cloud metadata bằng resourcedetection

`resourcedetection` processor gọi các detector để suy ra Resource attributes từ môi trường. Detector `system` có thể cung cấp thông tin host và OS; detector `env` đọc Resource attributes được truyền qua môi trường theo cơ chế OpenTelemetry. Các detector cloud có thể bổ sung metadata instance/region khi môi trường và quyền truy cập cho phép.

Ví dụ cấu hình:

```yaml
processors:
  resourcedetection:
    detectors: [env, system]
    timeout: 2s
    override: false
```

Trong đó:

- `detectors` xác định nguồn metadata được phép dò tìm.
- `timeout` giới hạn thời gian chờ quá trình detection.
- `override: false` giữ giá trị đã có nếu Resource đầu vào đã chứa cùng key; detector chỉ bổ sung key còn thiếu theo hành vi của processor.

Khi cần metadata cloud, có thể thêm detector tương ứng nếu Collector distribution và môi trường hỗ trợ, ví dụ detector cho AWS, GCP hoặc Azure. Việc phát hiện có thể cần metadata endpoint hoặc quyền truy cập nền tảng; không giả định mọi detector đều hoạt động trong mọi network.

### 4.1. Chọn detector theo nơi chạy

| Môi trường | Detector/nguồn có thể dùng | Lưu ý |
|---|---|---|
| Máy ảo hoặc máy vật lý | `system` | Có thể bổ sung host và OS metadata |
| Container | `env`, `system` và detector container phù hợp | Host metadata có thể là host chạy container, không phải danh tính pod |
| AWS | Detector cloud tương ứng | Cần quyền và khả năng truy cập metadata service |
| Google Cloud | Detector GCP | Cần môi trường metadata phù hợp |
| Azure | Detector Azure | Cần metadata endpoint và cấu hình tương ứng |
| Kubernetes | `k8sattributes` kết hợp Resource từ app | Phù hợp để lấy pod, namespace, deployment và node metadata |

Host metadata và Kubernetes metadata trả lời hai câu hỏi khác nhau. `host.name` có thể chỉ node vật lý/VM; `k8s.pod.name` xác định workload instance. Trong cluster, nên giữ cả hai nếu có ích cho vận hành và không gây nhầm lẫn.

## 5. Đặt service identity bằng resource processor

Service identity thường được cấu hình rõ ràng thay vì suy ra từ hostname hoặc tên pod. `resource` processor có thể thêm metadata chung cho tất cả telemetry đi qua pipeline:

```yaml
processors:
  resource/service:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: service.version
        value: 2.8.0
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert
```

`upsert` chèn key nếu chưa có hoặc cập nhật giá trị hiện tại. Dùng `insert` nếu chỉ muốn bổ sung khi key chưa tồn tại; dùng `update` nếu chỉ muốn thay đổi key đã tồn tại. Chọn action theo nguồn dữ liệu có thẩm quyền.

`service.name` thường nên được ứng dụng hoặc Java agent cấu hình trực tiếp, ví dụ `OTEL_SERVICE_NAME=checkout-api`. Nếu Collector cần chuẩn hóa service name, có thể dùng Resource processor, nhưng phải có quy tắc rõ ràng để tránh ghi đè nhầm identity của nhiều service cùng gửi qua một gateway.

### 5.1. Không áp một service.name tĩnh cho gateway đa dịch vụ

Một Collector gateway có thể nhận telemetry từ nhiều ứng dụng. Nếu thêm `service.name=checkout-api` tĩnh vào tất cả dữ liệu, logs/traces/metrics của các service khác sẽ bị gắn nhãn sai. Trong gateway dùng chung, chỉ bổ sung các thuộc tính môi trường chung như `deployment.environment.name` khi phù hợp; giữ `service.name` do ứng dụng nguồn cung cấp hoặc áp dụng mapping có điều kiện theo nguồn đã xác minh.

## 6. Bổ sung Kubernetes metadata bằng k8sattributes

`k8sattributes` processor tra cứu Kubernetes API để liên kết telemetry với pod và workload. Processor có thể trích xuất metadata như namespace, pod name/UID, deployment, node, container và các label/annotation được allowlist.

Ví dụ cấu hình cơ bản:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
        - k8s.pod.start_time
        - k8s.container.name
    pod_association:
      - sources:
          - from: connection
```

Trong ví dụ, Collector dùng ServiceAccount để truy cập Kubernetes API và tìm pod dựa trên địa chỉ IP của kết nối đến Collector. Cách association này phù hợp khi Collector nhận kết nối trực tiếp từ pod và địa chỉ peer vẫn là IP pod.

Metadata được trích xuất thành Resource attributes của telemetry. Processor cần quyền đọc metadata Kubernetes tương ứng và phải được tham chiếu trong pipeline.

### 6.1. Các trường metadata thường dùng

| Attribute | Nguồn/ý nghĩa |
|---|---|
| `k8s.namespace.name` | Namespace chứa pod |
| `k8s.pod.name` | Tên pod |
| `k8s.pod.uid` | UID của pod |
| `k8s.pod.start_time` | Thời điểm pod bắt đầu |
| `k8s.deployment.name` | Deployment sở hữu workload qua owner references |
| `k8s.node.name` | Node chạy pod |
| `k8s.container.name` | Container trong pod được liên kết |

Chỉ trích xuất metadata cần cho truy vấn và phân tích. Mỗi attribute bổ sung làm tăng kích thước Resource và có thể làm tăng số nhóm dữ liệu, đặc biệt khi đưa labels có giá trị biến động vào telemetry.

## 7. Pod association: Collector xác định telemetry thuộc pod nào

`k8sattributes` cần liên kết telemetry đầu vào với pod. Có nhiều nguồn association; chọn nguồn dựa trên topology và metadata thực tế có sẵn.

### 7.1. Association theo connection

```yaml
pod_association:
  - sources:
      - from: connection
```

Processor dùng địa chỉ peer của kết nối đến Collector để tìm pod có IP tương ứng. Cách này phù hợp với agent chạy gần ứng dụng, chẳng hạn Collector agent theo node, khi kết nối giữ được source IP của pod.

Nếu telemetry đi qua proxy, load balancer, service mesh hoặc Collector gateway, peer IP có thể là địa chỉ proxy/gateway thay vì pod gốc. Khi đó association có thể không tìm được pod hoặc gắn nhầm metadata. Cần xác minh địa chỉ kết nối mà Collector thực sự nhìn thấy.

### 7.2. Association bằng Resource attribute tường minh

Với gateway nhận telemetry từ xa, ứng dụng có thể gửi pod UID như Resource attribute, sau đó Collector dùng UID để association:

```yaml
pod_association:
  - sources:
      - from: resource_attribute
        name: k8s.pod.uid
```

Trong Kubernetes, Downward API có thể cung cấp pod UID cho container:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "k8s.pod.uid=$(POD_UID)"
```

Ứng dụng/Java agent phải đọc `OTEL_RESOURCE_ATTRIBUTES` và đưa `k8s.pod.uid` vào Resource được gửi qua OTLP. Collector gateway sau đó dùng giá trị này để tra cứu đúng pod. Chỉ dùng Resource attribute do workload tin cậy cung cấp; không cho phép client bên ngoài tùy ý khai báo pod UID để giả mạo danh tính Kubernetes.

### 7.3. Kết hợp nhiều nguồn association

Có thể cấu hình nhiều rule theo thứ tự ưu tiên. Mỗi rule là một nhóm `sources`; processor thử association theo các nguồn đã khai báo. Chỉ thêm fallback khi hiểu rõ nguồn nào đáng tin cậy và dữ liệu có mặt ở đâu. Không đưa một trường không được kiểm soát vào association chỉ vì nó có tên giống Kubernetes metadata.

## 8. Trích xuất labels và annotations có chọn lọc

Kubernetes labels và annotations hữu ích để lọc theo team, app hoặc môi trường, nhưng không nên copy toàn bộ metadata vào Resource. Một số label có thể chứa build hash, branch, tenant, request-specific values hoặc dữ liệu nhạy cảm.

Ví dụ allowlist một label và một annotation:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
      labels:
        - tag_name: k8s.pod.label.app
          key: app
          from: pod
      annotations:
        - tag_name: k8s.pod.annotation.team
          key: team
          from: pod
```

`key` là key gốc trong Kubernetes label/annotation; `tag_name` là tên Resource attribute mà processor tạo ra. Ví dụ chỉ cho phép label `app` và annotation `team`, không trích xuất mọi key trong pod metadata.

Nếu muốn lấy namespace labels hoặc metadata từ node, cần khai báo đúng nguồn theo schema processor của phiên bản đang dùng. Hãy giữ allowlist ngắn và review mỗi key trước khi đưa vào production.

## 9. RBAC và ServiceAccount cho k8sattributes

Khi dùng `auth_type: serviceAccount`, Collector chạy trong Kubernetes với ServiceAccount và quyền RBAC phù hợp. Processor cần đọc các Kubernetes objects liên quan đến association và metadata được yêu cầu.

Ví dụ ClusterRole ở mức minh họa:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: otel-collector-k8s-metadata
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces", "nodes"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
```

Role/ClusterRole thực tế cần được điều chỉnh theo metadata extraction, namespace filtering và phiên bản processor. Deployment name có thể được suy ra qua owner references của ReplicaSet; vì vậy processor có thể cần quyền đọc ReplicaSets. Chỉ cấp quyền tối thiểu cần thiết và tránh quyền `*` trên mọi resources.

ServiceAccount phải được gắn vào pod Collector; ClusterRoleBinding hoặc RoleBinding phải liên kết đúng ServiceAccount và phạm vi namespace cần truy cập. Nếu Collector chỉ xử lý một namespace, cân nhắc giới hạn phạm vi quyền thay vì cấp cluster-wide access.

### 9.1. Kiểm tra quyền

Khi metadata không được bổ sung, kiểm tra:

- Collector pod có chạy với ServiceAccount dự kiến không.
- Token của ServiceAccount có được mount theo cấu hình cluster không.
- RBAC cho phép `get/list/watch` đúng resources cần thiết không.
- Namespace filter có loại pod cần tìm không.
- Collector logs có báo lỗi `forbidden` hoặc lỗi truy cập Kubernetes API không.

Không khắc phục RBAC bằng cách cấp `cluster-admin` cho Collector. Xác định resource và verb thiếu rồi cấp đúng quyền.

## 10. Thứ tự processor trong pipeline

Processor chạy theo thứ tự liệt kê trong pipeline. Khi enrich metadata, cần bảo đảm dữ liệu cần cho association có sẵn trước khi `k8sattributes` chạy.

Ví dụ pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  resourcedetection:
    detectors: [env, system]
    timeout: 2s
    override: false

  resource/service:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert

  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
    pod_association:
      - sources:
          - from: connection

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
```

Trong ví dụ:

1. `resourcedetection` bổ sung host/OS metadata từ môi trường Collector hoặc Resource đầu vào theo detector.
2. `resource/service` thêm namespace logic và environment.
3. `k8sattributes` liên kết telemetry với pod và bổ sung Kubernetes metadata.
4. `batch` gom dữ liệu trước khi export.

Đây là cấu hình minh họa; xác nhận `resourcedetection` và `k8sattributes` có trong distribution đang chạy, endpoint/TLS exporter hợp lệ và pod association khớp topology. Nếu dùng resource attribute association, phải bảo đảm `k8s.pod.uid` đã có trong Resource đầu vào trước processor.

## 11. Agent, sidecar và gateway topology

Vị trí Collector ảnh hưởng trực tiếp đến khả năng xác định pod:

| Topology | Association thường phù hợp | Lưu ý |
|---|---|---|
| Agent DaemonSet theo node | `from: connection` | App gửi đến agent gần node; xác nhận peer IP là pod IP |
| Sidecar cùng pod | `from: connection` hoặc Resource UID | Kết nối loopback/sidecar có thể làm peer IP không đủ để xác định container; UID tường minh thường rõ ràng hơn |
| Gateway tập trung | `resource_attribute` như `k8s.pod.uid` | Kết nối đến gateway thường không còn source IP pod gốc |
| Gateway sau proxy/service mesh | Resource identity tường minh | Không tin peer IP nếu proxy thay thế source address |

Khi Collector gateway nhận telemetry từ nhiều cluster hoặc namespace, cần xác định cluster identity rõ ràng và tránh trùng pod UID giữa các cluster. Có thể bổ sung `k8s.cluster.name` bằng nguồn metadata đáng tin cậy và dùng cluster scope trong thiết kế association nếu processor/version hỗ trợ.

## 12. Bảo vệ metadata và kiểm soát cardinality

Metadata enrichment làm telemetry giàu thông tin hơn nhưng cũng có thể làm tăng kích thước dữ liệu và bề mặt lộ thông tin.

Nên ưu tiên metadata ổn định, có giá trị vận hành:

- Service name, namespace, version và environment.
- Host name/ID và cloud region nếu cần điều tra hạ tầng.
- Kubernetes namespace, pod UID/name, deployment và node.
- Một số label đã được allowlist như app hoặc team.

Thận trọng với:

- Label chứa commit SHA, build ID hoặc giá trị thay đổi theo mỗi lần deploy nếu backend tạo nhiều Resource groups.
- Tenant ID, user ID, request ID hoặc dữ liệu định danh cá nhân.
- Annotation chứa secret, token, cấu hình nội bộ hoặc nội dung không dành cho telemetry.
- Toàn bộ label/annotation map từ namespace, pod hoặc node.

Resource attributes có thể làm tăng số Resource groups; metric datapoint attributes còn có thể làm tăng time-series cardinality. Không đưa `k8s.pod.uid` hoặc pod name vào metric datapoint attributes nếu không có lý do rõ ràng; giữ chúng ở Resource và cân nhắc cách backend tổng hợp theo Resource.

## 13. Xử lý xung đột và ghi đè metadata

Metadata có thể đến từ nhiều nguồn: ứng dụng/Java agent, `resourcedetection`, `resource` processor và `k8sattributes`. Cần xác định nguồn có thẩm quyền cho từng key.

Ví dụ:

| Key | Nguồn nên ưu tiên | Lưu ý |
|---|---|---|
| `service.name` | Ứng dụng/deployment config | Gateway không nên ghi đè tĩnh cho mọi service |
| `service.version` | Release/deployment metadata | Đồng bộ với version thực sự đang chạy |
| `deployment.environment.name` | Deployment environment | Không suy ra từ hostname nếu có cấu hình rõ ràng |
| `host.name` | System/cloud detector | Xác nhận đây là host của workload hay host của Collector |
| `k8s.pod.uid` | Kubernetes API association hoặc Downward API | Dùng giá trị đáng tin cậy từ workload |
| `k8s.namespace.name` | Kubernetes API | Không tự đặt tĩnh ở gateway đa namespace |

`resourcedetection.override` quyết định detector có ghi đè thuộc tính Resource đã tồn tại hay không. Resource processor dùng action `insert`, `update` hoặc `upsert` để kiểm soát việc thay đổi từng key. Không để nhiều processor ghi cùng key theo các giá trị khác nhau mà không có quy tắc rõ ràng.

## 14. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có `host.name` | System detector không chạy hoặc bị giới hạn môi trường | Kiểm tra detector, timeout và Collector logs |
| Host metadata là Collector node thay vì app node | Dùng gateway `resourcedetection` để mô tả host của Collector | Thu metadata ở agent gần workload hoặc truyền Resource từ app |
| Không có Kubernetes attributes | RBAC thiếu, processor chưa kích hoạt hoặc pod association thất bại | Kiểm tra ServiceAccount, pipeline reference và association source |
| Pod metadata gắn nhầm | Dùng connection association qua proxy/NAT | Dùng pod UID tường minh hoặc sửa topology |
| Không có deployment name | Processor không đọc được owner references/ReplicaSet | Kiểm tra RBAC và metadata extraction |
| Label không xuất hiện | Chưa allowlist đúng key hoặc `tag_name` | Kiểm tra `extract.labels`/`annotations` và tên attribute |
| Service name bị đổi sai | Resource processor upsert tĩnh tại gateway | Giữ service identity từ ứng dụng hoặc mapping theo nguồn |
| Resource groups tăng mạnh | Trích xuất label/annotation biến động hoặc ID duy nhất | Thu hẹp allowlist và bỏ metadata không cần thiết |
| Kubernetes API báo forbidden | ServiceAccount thiếu quyền get/list/watch | Cấp RBAC tối thiểu đúng resource/verb |
| Chỉ traces có metadata | Processor mới được thêm vào traces pipeline | Thêm processor vào metrics/logs pipelines nếu cần |

## 15. Quy trình triển khai

1. Xác định metadata cần cho truy vấn vận hành và nguồn có thẩm quyền của từng key.
2. Cấu hình `service.name`, version và environment tại ứng dụng/deployment.
3. Dùng `resourcedetection` để bổ sung host/OS/cloud metadata phù hợp với vị trí Collector.
4. Dùng `resource` processor cho các Resource attributes tĩnh hoặc cần chuẩn hóa.
5. Dùng `k8sattributes` để tra cứu pod/workload metadata.
6. Chọn pod association theo connection IP hoặc Resource identity tường minh.
7. Cấp ServiceAccount/RBAC tối thiểu cho Kubernetes API access.
8. Allowlist labels/annotations cần thiết; không copy toàn bộ metadata.
9. Sắp xếp processors để association có dữ liệu đầu vào và Resource attributes được ghi đúng nguồn.
10. Thêm processor vào mọi signal pipeline cần enrich.
11. Kiểm tra Resource ở Collector/backend và đối chiếu với pod/service thực tế.
12. Theo dõi cardinality, kích thước telemetry và lỗi Kubernetes API sau triển khai.

## 16. Những điểm cần ghi nhớ

- Resource metadata định danh service, process, host và Kubernetes workload phát telemetry.
- `resourcedetection` phát hiện host/OS/cloud attributes; `resource` processor quản lý Resource keys; `k8sattributes` tra cứu Kubernetes metadata.
- Resource attributes khác span, log và metric datapoint attributes.
- `service.name` nên đến từ ứng dụng/deployment; không áp một giá trị tĩnh lên gateway đa dịch vụ.
- `k8sattributes` cần pod association đúng; `from: connection` chỉ phù hợp khi peer IP phản ánh pod nguồn.
- Gateway sau proxy thường cần Resource identity tường minh như `k8s.pod.uid`.
- ServiceAccount/RBAC phải có quyền tối thiểu trên Kubernetes objects cần đọc.
- Chỉ allowlist labels/annotations có giá trị; tránh secret, PII và cardinality cao.
- Processor order và references trong từng signal pipeline quyết định metadata có được bổ sung hay không.
- Kiểm tra metadata thực tế tại Collector/backend và đối chiếu với workload đang chạy.
