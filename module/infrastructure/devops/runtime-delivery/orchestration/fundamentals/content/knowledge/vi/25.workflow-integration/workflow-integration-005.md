# Vai trò của Helm và công cụ đóng gói cấu hình ở mức khái niệm

## Vì sao cần đóng gói cấu hình triển khai?

Một ứng dụng chạy trên Kubernetes thường gồm nhiều tài nguyên: Deployment hoặc StatefulSet, Service, ConfigMap, Secret reference, Ingress/Gateway, ServiceAccount, autoscaling policy, PodDisruptionBudget và NetworkPolicy. Các tài nguyên này cần được tạo đúng tên, đúng namespace, đúng phiên bản image và đúng cấu hình cho từng môi trường.

Nếu mỗi môi trường duy trì một bộ YAML riêng, cấu hình dễ bị lệch theo thời gian. Một bản sửa readiness probe có thể được áp dụng ở staging nhưng bị quên ở production. Một Service mới có thể được tạo ở dev nhưng không có trong manifest production. Khi cần rollback hoặc triển khai nhiều ứng dụng theo cùng chuẩn, việc sao chép YAML thủ công làm tăng rủi ro.

Công cụ đóng gói cấu hình giúp nhóm phát triển mô tả tài nguyên theo cách có thể tái sử dụng, phát hành và kiểm soát phiên bản. **Helm** là một công cụ quản lý package và release cho Kubernetes. Helm đóng gói manifest thành **Chart**, nhận cấu hình đầu vào qua **values**, render template thành tài nguyên Kubernetes và quản lý các lần cài đặt/nâng cấp dưới dạng **release**.

Helm hỗ trợ quy trình triển khai, nhưng không thay thế Kubernetes scheduler hay các controller runtime. Sau khi manifest được gửi đến Kubernetes API, Deployment controller, StatefulSet controller, Job controller, scheduler và các thành phần khác mới duy trì workload theo trạng thái mong muốn.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu vai trò của Helm và các công cụ đóng gói cấu hình, cách tổ chức Chart, quản lý values theo môi trường, phát hành release và tích hợp vào CI/CD hoặc GitOps mà vẫn giữ được tính nhất quán của workload.

## Helm nằm ở đâu trong vòng đời triển khai?

Có thể chia quy trình thành hai giai đoạn:

1. **Giai đoạn đóng gói và triển khai:** Helm lấy Chart cùng values, render template, tạo hoặc cập nhật Kubernetes objects thông qua API.
2. **Giai đoạn điều phối lúc chạy:** Kubernetes controllers và scheduler theo dõi object, tạo Pod, đặt Pod lên node, kiểm tra readiness và phục hồi khi trạng thái thực tế lệch khỏi trạng thái mong muốn.

~~~mermaid
flowchart LR
    Source[Chart source and values] --> Package[Helm package]
    Package --> Render[Render templates]
    Render --> API[Kubernetes API]
    API --> Controllers[Deployment / StatefulSet / Job controllers]
    Controllers --> Scheduler[Scheduler]
    Scheduler --> Pods[Pods on nodes]
    Pods --> Runtime[Application runtime]
    Runtime --> Health[Probes and observed state]
    Health --> Controllers
~~~

Helm tập trung vào việc mô tả và phát hành cấu hình. Kubernetes chịu trách nhiệm duy trì workload sau khi tài nguyên đã được tạo. Nếu Pod bị lỗi sau khi Helm cài release thành công, việc tự tạo Pod thay thế là trách nhiệm của workload controller và kubelet, không phải Helm chạy vòng lặp liên tục để tạo lại từng Pod.

Sự phân biệt này giúp chọn đúng công cụ cho từng vấn đề:
- Dùng Helm để đóng gói manifest, chuẩn hóa cấu hình và quản lý release.
- Dùng Kubernetes controllers để quản lý vòng đời Pod và trạng thái workload.
- Dùng scheduler để quyết định node phù hợp.
- Dùng autoscaler để điều chỉnh số Pod hoặc node theo metric và capacity.
- Dùng GitOps controller hoặc pipeline để tự động hóa quá trình đưa cấu hình vào cluster.

## Chart, values và release là gì?

Helm có ba khái niệm cốt lõi:

- **Chart:** gói mô tả một ứng dụng hoặc một nhóm tài nguyên Kubernetes có liên quan. Chart chứa metadata, template, giá trị mặc định và có thể khai báo dependency.
- **Values:** dữ liệu cấu hình được đưa vào template. Một Chart có thể dùng cùng template nhưng nhận values khác nhau cho dev, staging và production.
- **Release:** một lần cài đặt cụ thể của Chart vào cluster. Mỗi release có tên, namespace, revision và trạng thái riêng.

Ví dụ, Chart tên catalog có thể được cài thành hai release:
- catalog-dev trong namespace commerce-dev;
- catalog-prod trong namespace commerce-prod.

Hai release dùng cùng package nhưng có image tag, replica count, hostname, resource requests và policy khác nhau. Mỗi release được quản lý như một lần triển khai riêng.

### Cấu trúc thư mục Chart

Một Chart đơn giản thường có cấu trúc:

~~~text
catalog/
  Chart.yaml
  values.yaml
  values.schema.json
  charts/
  crds/
  templates/
    _helpers.tpl
    deployment.yaml
    service.yaml
    ingress.yaml
    hpa.yaml
    serviceaccount.yaml
    NOTES.txt
~~~

| Thành phần | Vai trò |
| --- | --- |
| Chart.yaml | Metadata của Chart: tên, phiên bản, loại và thông tin ứng dụng |
| values.yaml | Cấu hình mặc định dùng khi render |
| values.schema.json | Quy tắc kiểm tra cấu trúc và kiểu dữ liệu của values |
| templates/ | Các template sinh Kubernetes manifests |
| templates/_helpers.tpl | Các helper template dùng chung như fullname và labels |
| charts/ | Dependency Chart được đóng gói hoặc tải về |
| crds/ | CustomResourceDefinition cần cài đặt theo cơ chế CRD đặc biệt của Helm |
| templates/NOTES.txt | Hướng dẫn hiển thị sau khi cài hoặc nâng cấp |

Không phải Chart nào cũng cần mọi thư mục. Với ứng dụng nhỏ, có thể chỉ cần Chart.yaml, values.yaml và vài template. Khi Chart phát triển, nên tách template theo resource để dễ review và kiểm thử.

### Metadata và phiên bản Chart

Ví dụ Chart.yaml:

~~~yaml
apiVersion: v2
name: catalog
description: Helm chart for the catalog service
type: application
version: 1.4.0
appVersion: "2.1.0"
~~~

**version** là phiên bản của Chart package. Nó thay đổi khi cấu trúc Chart, template hoặc metadata package thay đổi. **appVersion** mô tả phiên bản ứng dụng mà Chart triển khai; nó chỉ là metadata và không tự động quyết định image tag nếu template không tham chiếu đến giá trị đó.

Hai phiên bản có mục đích khác nhau. Ví dụ Chart 1.4.1 có thể chỉ sửa resource requests hoặc readiness template nhưng vẫn triển khai ứng dụng 2.1.0. Ngược lại, Chart 1.5.0 có thể nâng image ứng dụng lên 2.2.0.

Nên dùng version rõ ràng, tránh tag mơ hồ như latest. Với triển khai cần truy vết chính xác, có thể tham chiếu image digest bên cạnh tag.

## Template giúp tái sử dụng manifest như thế nào?

Template Helm dùng Go template và các hàm hỗ trợ để sinh YAML. Template có thể đọc values, metadata của Chart và release, rồi đưa các giá trị đó vào Kubernetes resource.

Ví dụ values.yaml:

~~~yaml
replicaCount: 2

image:
  repository: registry.example.com/commerce/catalog
  tag: "2.1.0"
  pullPolicy: IfNotPresent

service:
  type: ClusterIP
  port: 8080

resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

Template Deployment có thể dùng các giá trị trên:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "catalog.fullname" . }}
  labels:
    {{- include "catalog.labels" . | nindent 4 }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      {{- include "catalog.selectorLabels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "catalog.selectorLabels" . | nindent 8 }}
    spec:
      containers:
        - name: catalog
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          ports:
            - name: http
              containerPort: 8080
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
~~~

Các helper như catalog.fullname và catalog.labels thường được định nghĩa trong templates/_helpers.tpl để chuẩn hóa tên và nhãn. Hàm nindent căn lề nội dung YAML được render; toYaml chuyển cấu trúc values thành YAML.

Khi thay replicaCount từ 2 lên 4, Helm render Deployment với 4 replicas mà không cần sao chép toàn bộ manifest. Khi thay image tag hoặc resource requests, template vẫn được dùng lại.

### Template cần rõ ràng và có kiểm soát

Template quá phức tạp sẽ khó review và khó biết manifest thực tế. Một số nguyên tắc:

- Dùng helper cho tên, labels và selectors dùng chung.
- Giữ selector ổn định; không gắn label thay đổi theo version vào selector của Deployment.
- Dùng values có tên mô tả rõ nghĩa.
- Đặt default hợp lý nhưng không che giấu cấu hình bắt buộc.
- Dùng required hoặc schema để báo lỗi sớm khi thiếu giá trị quan trọng.
- Tránh nhúng logic nghiệp vụ phức tạp vào template.
- Kiểm tra YAML đầu ra sau khi render, không chỉ đọc template nguồn.

Template là mã cấu hình có thể tạo nhiều loại resource. Lỗi indentation, kiểu dữ liệu hoặc điều kiện if sai có thể tạo manifest không hợp lệ hoặc vô tình bỏ resource khỏi release.

## Values theo môi trường

Một Chart có thể dùng nhiều file values. Ví dụ:

~~~text
values.yaml
values-dev.yaml
values-staging.yaml
values-prod.yaml
~~~

values.yaml chứa mặc định chung. File môi trường ghi đè những giá trị cần khác biệt như replica count, hostname, resource limits, autoscaling hoặc storage class.

Ví dụ values-prod.yaml:

~~~yaml
replicaCount: 4

image:
  tag: "2.1.0"

service:
  type: ClusterIP
  port: 8080

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 2Gi

autoscaling:
  enabled: true
  minReplicas: 4
  maxReplicas: 12
  targetCPUUtilizationPercentage: 65
~~~

Nếu HPA được bật, template Deployment cần tránh render replicas cố định để Helm hoặc GitOps không liên tục ghi đè số lượng replica do HPA điều chỉnh. Đây là một ví dụ về việc values không chỉ thay con số; chúng có thể bật/tắt một nhóm resource hoặc thay đổi cách quản lý workload.

Trong template Deployment, có thể điều kiện hóa trường replicas như sau:

~~~yaml
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
~~~

Template HPA được render khi autoscaling bật:

~~~yaml
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
{{- end }}
~~~

Khi autoscaling tắt, Deployment lấy số replica từ values. Khi autoscaling bật, HPA quản lý scale subresource và template không áp đặt một giá trị replicas cố định.

### Thứ tự ưu tiên của values

Helm kết hợp cấu hình từ nhiều nguồn. Về nguyên tắc:
- values mặc định trong Chart là nền;
- file values được truyền vào sẽ ghi đè giá trị mặc định;
- nếu truyền nhiều file values, file đứng sau ghi đè file đứng trước ở các khóa trùng nhau;
- các tham số ghi đè trên command line như --set có thể thay giá trị trong file.

Ví dụ:

~~~bash
helm upgrade --install catalog ./catalog \
  --namespace commerce-prod \
  --create-namespace \
  -f values.yaml \
  -f values-prod.yaml \
  --set image.tag=2.1.1
~~~

Ở ví dụ này, values-prod.yaml ghi đè các khóa trùng với values.yaml; tham số image.tag trên command line ghi đè giá trị image.tag đã cung cấp trước đó.

Không nên đặt quá nhiều cấu hình production trong lệnh shell vì khó review và lưu lại lịch sử. Với GitOps, nên lưu file values môi trường trong repository có kiểm soát. Dùng --set cho override ngắn hạn hoặc thao tác thử nghiệm; thay đổi lâu dài nên được ghi vào nguồn cấu hình chuẩn.

### Kiểm tra values bằng JSON Schema

File values.schema.json có thể xác định kiểu dữ liệu, trường bắt buộc, enum, pattern và giới hạn. Ví dụ:

~~~json
{
  "$schema": "https://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["image", "service"],
  "properties": {
    "replicaCount": {
      "type": "integer",
      "minimum": 1
    },
    "image": {
      "type": "object",
      "required": ["repository", "tag"],
      "properties": {
        "repository": {
          "type": "string",
          "minLength": 1
        },
        "tag": {
          "type": "string",
          "minLength": 1
        }
      }
    },
    "service": {
      "type": "object",
      "required": ["port"],
      "properties": {
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        }
      }
    }
  }
}
~~~

Schema giúp phát hiện cấu hình sai trước khi triển khai. Ví dụ replicaCount nhập chuỗi thay vì số nguyên, thiếu image repository hoặc port vượt phạm vi hợp lệ sẽ bị báo lỗi.

Với trường tùy chọn, cần cân nhắc default và required sao cho Chart dễ dùng nhưng vẫn ngăn cấu hình nguy hiểm. Ví dụ production có thể cần bắt buộc image tag cụ thể và không cho phép latest.

## Tổ chức Chart dùng chung và Chart theo ứng dụng

Có hai cách tổ chức thường gặp:

- **Một Chart cho mỗi ứng dụng:** mỗi team sở hữu Chart của service mình; dễ phát hành độc lập và thay đổi theo vòng đời ứng dụng.
- **Chart nền tảng dùng chung:** chứa các mẫu triển khai chuẩn, ví dụ Deployment, Service, probes, resources và labels; nhiều ứng dụng dùng chung để giảm sai lệch.

Chart dùng chung có thể đóng vai trò library chart hoặc chart template. Nó giúp chuẩn hóa nhưng cần quản trị tương thích phiên bản. Khi template nền tảng thay đổi, các ứng dụng phụ thuộc có thể render manifest khác đi dù source ứng dụng không đổi.

Không nên tạo một umbrella Chart khổng lồ cho mọi service nếu chúng có vòng đời phát hành độc lập. Umbrella Chart phù hợp khi một nhóm thành phần cần được phát hành cùng nhau và có dependency rõ. Nếu các service cần scale, rollback và release riêng, tách Chart thường dễ vận hành hơn.

### Chart dependencies

Chart có thể khai báo dependency trong Chart.yaml để dùng subchart. Ví dụ một ứng dụng có API và worker có thể đóng gói hai chart con, hoặc tham chiếu một chart database/cache bên ngoài.

Dependency giúp tái sử dụng package, nhưng cũng làm tăng quan hệ phiên bản. Cần:
- khai báo version range có chủ đích;
- cập nhật Chart.lock cùng source;
- tải dependency trong quy trình build;
- kiểm tra manifest cuối cùng của toàn bộ chart;
- tránh tự động nâng dependency ngoài kế hoạch phát hành;
- cân nhắc dữ liệu stateful trước khi đóng gói database cùng release ứng dụng.

Một database production thường có vòng đời dữ liệu khác với API. Việc đặt database chart trong cùng umbrella release không tự làm backup, upgrade và rollback dữ liệu an toàn.

## Helm quản lý vòng đời release

Một release có tên, Chart version, values và revision. Mỗi lần upgrade thành công tạo revision mới; lịch sử release giúp biết cấu hình đã được triển khai và hỗ trợ rollback.

Các lệnh thường dùng:

~~~bash
# Kiểm tra cấu trúc Chart
helm lint ./catalog

# Render manifest mà không gửi lên cluster
helm template catalog ./catalog \
  --namespace commerce-dev \
  -f values-dev.yaml

# Cài release mới
helm install catalog ./catalog \
  --namespace commerce-dev \
  --create-namespace \
  -f values-dev.yaml

# Cài mới hoặc nâng cấp nếu release đã tồn tại
helm upgrade --install catalog ./catalog \
  --namespace commerce-dev \
  -f values-dev.yaml

# Xem trạng thái và lịch sử
helm status catalog -n commerce-dev
helm history catalog -n commerce-dev

# Quay về revision trước
helm rollback catalog 2 -n commerce-dev
~~~

**helm template** chỉ render manifest ở phía client; nó không chứng minh API server sẽ chấp nhận mọi resource hoặc scheduler có thể đặt Pod. Cần kiểm tra thêm với cluster mục tiêu hoặc công cụ validate schema.

**helm upgrade --install** hữu ích cho pipeline vì cùng một lệnh có thể cài mới hoặc nâng cấp release. Pipeline vẫn cần kiểm soát namespace, values, Chart version và quyền Kubernetes.

### Rollback không hoàn tác mọi tác động

Helm rollback đưa release về một revision trước đó bằng cách áp dụng cấu hình của revision đó. Nó không tự đảo ngược:
- thay đổi dữ liệu trong database;
- message đã gửi ra queue;
- request đã xử lý;
- side effect bên ngoài;
- thao tác thủ công không nằm trong release;
- dữ liệu PVC đã bị thay đổi.

Vì vậy, migration database cần thiết kế tương thích ngược và có kế hoạch riêng. Mô hình expand-and-contract giúp phiên bản ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn chuyển đổi. Không nên giả định rollback image đồng nghĩa rollback schema.

### Release metadata và nơi lưu trạng thái

Helm lưu metadata của release để theo dõi revision và lịch sử. Với Helm 3, storage driver mặc định thường dùng Kubernetes Secrets trong namespace release; có thể cấu hình backend khác như ConfigMaps hoặc SQL tùy phiên bản và triển khai.

Điều này có nghĩa người có quyền đọc Secret trong namespace có thể tiếp cận metadata release, và dữ liệu values đã render có thể được lưu trong release record. Không nên đưa password, token hoặc private key trực tiếp vào values hoặc Chart package. Dùng Secret management hoặc external secret integration, giới hạn RBAC và bật encryption at rest cho dữ liệu nhạy cảm trong cluster.

## CRD, hooks và những khác biệt cần biết

### CustomResourceDefinition không giống resource thông thường

Chart có thể chứa CRD trong thư mục crds/. Helm xử lý CRD theo cơ chế riêng:
- CRD được cài trước các template resource trong lần cài đầu;
- nội dung CRD trong crds/ không được render như template;
- Helm không tự nâng cấp hoặc xóa CRD theo cùng cách quản lý các resource thông thường;
- việc thay đổi CRD cần quy trình nâng cấp riêng và kiểm tra tương thích với custom resources đang tồn tại.

Vì CRD ảnh hưởng toàn cluster và có thể được nhiều namespace sử dụng, nên nhóm platform thường quản lý CRD và operator riêng. Không nên để mỗi team nâng cấp CRD toàn cluster chỉ bằng cách upgrade Chart ứng dụng.

### Helm hooks

Hooks cho phép chạy một số resource ở các thời điểm của lifecycle release, ví dụ pre-install, post-install, pre-upgrade hoặc post-upgrade. Một trường hợp thường gặp là Job migration hoặc kiểm tra trước khi upgrade.

Hooks cần được dùng cẩn trọng:
- hook Job phải có timeout và backoff hợp lý;
- định nghĩa deletion policy hoặc TTL để tránh object tích lũy;
- kiểm tra hành vi khi hook thất bại;
- bảo đảm thao tác có thể retry an toàn;
- không dùng hook để che giấu dependency hoặc thứ tự triển khai phức tạp;
- hiểu rằng hook resources có cách quản lý khác với resource thông thường của release.

Nếu migration là bước phát hành quan trọng, một pipeline stage hoặc Job được quản lý rõ ràng đôi khi dễ quan sát và kiểm soát hơn hook ngầm trong Chart.

## Helm, Kustomize và YAML thuần khác nhau thế nào?

Các công cụ này có thể cùng xuất hiện trong một quy trình nhưng giải quyết nhu cầu khác nhau.

| Công cụ | Mô hình chính | Điểm mạnh | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| YAML thuần | Khai báo trực tiếp Kubernetes objects | Đơn giản, minh bạch, không cần template engine | Khó tái sử dụng và duy trì nhiều môi trường nếu phải sao chép |
| Kustomize | Base và overlays, patches để biến đổi manifest | Giữ YAML gần với Kubernetes API, không cần template phức tạp | Package/release lifecycle và dependency management không phải trọng tâm |
| Helm | Chart, templates, values và release revisions | Đóng gói, tái sử dụng, dependency và quản lý release | Template phức tạp có thể khó debug; values cần quản trị |
| GitOps controller | Theo dõi nguồn cấu hình và reconcile vào cluster | Tự động đồng bộ, drift detection và audit qua Git | Cần xác định quyền sở hữu field và tránh nhiều công cụ ghi cùng một resource |

### Khi nào chọn Helm?

Helm phù hợp khi:
- cần đóng gói ứng dụng thành artifact có version;
- cần cung cấp nhiều cấu hình qua values;
- muốn quản lý dependency giữa các Chart;
- cần lịch sử release và rollback cấu hình;
- muốn phân phối chart qua repository hoặc OCI registry;
- cần cung cấp một giao diện cài đặt chuẩn cho nhiều team.

### Khi nào chọn Kustomize?

Kustomize phù hợp khi:
- muốn giữ manifest gần với YAML Kubernetes nguyên bản;
- chỉ cần base và overlay theo môi trường;
- số lượng biến thể ít và không cần package release lifecycle;
- muốn patch resource cụ thể mà không đưa thêm logic template.

Kustomize có thể được dùng cùng Helm trong cùng nền tảng, nhưng cần thiết kế luồng render rõ ràng. Tránh để nhiều công cụ cùng quản lý một resource hoặc áp dụng patch theo thứ tự khó dự đoán.

### Không phải công cụ nào cũng là orchestrator

Helm, Kustomize và GitOps controller không thay thế Kubernetes scheduler hoặc workload controller. Helm tạo và cập nhật object; Kustomize biến đổi manifest; GitOps controller đồng bộ cấu hình. Kubernetes mới là nền tảng thực hiện scheduling, networking, storage integration và duy trì trạng thái workload.

## Đưa Helm vào CI/CD

Một quy trình CI/CD điển hình có thể gồm:

~~~mermaid
flowchart TD
    Commit[Commit application and chart changes] --> Test[Unit and integration tests]
    Test --> Lint[helm lint and schema checks]
    Lint --> Render[Render values for target environments]
    Render --> Validate[Validate Kubernetes manifests and policies]
    Validate --> Scan[Scan image and package]
    Scan --> Package[Package and publish chart]
    Package --> Deploy[Deploy or update release]
    Deploy --> Verify[Verify rollout and service health]
    Verify -->|Healthy| Record[Record release metadata]
    Verify -->|Unhealthy| Recover[Rollback or stop rollout]
~~~

Các bước thường gặp:

1. Kiểm thử ứng dụng và Chart.
2. Chạy helm lint để kiểm tra cấu trúc Chart và một số lỗi template.
3. Render Chart với values của từng môi trường.
4. Validate manifest theo Kubernetes API schema và policy nội bộ.
5. Kiểm tra image, dependencies, license và artifact.
6. Package Chart thành artifact có version.
7. Publish Chart lên repository hoặc OCI registry.
8. Triển khai đúng Chart version và values đã review.
9. Theo dõi rollout, readiness, error rate và SLO.
10. Ghi nhận release ID, Chart version, image digest và kết quả triển khai.

Lệnh package và publish Chart minh họa:

~~~bash
helm dependency build ./catalog
helm lint ./catalog
helm package ./catalog
helm push catalog-1.4.0.tgz oci://registry.example.com/helm
~~~

Tên registry và đường dẫn là ví dụ. Cần cấu hình xác thực registry qua cơ chế an toàn của pipeline, không lưu token trực tiếp trong script hoặc values.

### Kiểm tra manifest trước khi deploy

Có thể render từng môi trường:

~~~bash
helm template catalog ./catalog \
  --namespace commerce-prod \
  -f values.yaml \
  -f values-prod.yaml \
  > rendered-prod.yaml
~~~

Sau đó kiểm tra:
- YAML có hợp lệ không;
- API version còn được cluster hỗ trợ không;
- selector có khớp Pod labels không;
- Service targetPort có khớp container port không;
- requests/limits có được khai báo không;
- probes và securityContext có phù hợp không;
- HPA có xung đột với replicas cố định không;
- namespace, Secret reference và NetworkPolicy có đúng không;
- manifest có vi phạm admission policy không.

Có thể dùng công cụ validate schema và policy như kubeconform, kubeval hoặc policy engine của tổ chức. Chúng cần được cấu hình đúng Kubernetes version và CRD schemas; render thành công không đồng nghĩa tài nguyên chắc chắn chạy được.

## Helm trong GitOps workflow

Với GitOps, Git chứa trạng thái mong muốn. Controller theo dõi repository hoặc artifact, render Chart và đồng bộ tài nguyên vào cluster. Ví dụ, Argo CD hoặc Flux có thể tích hợp Helm để triển khai Chart theo cấu hình khai báo.

Một luồng phổ biến:
- team cập nhật Chart hoặc values trong pull request;
- CI render và validate cho môi trường mục tiêu;
- reviewer kiểm tra thay đổi;
- merge tạo ra phiên bản cấu hình được chấp thuận;
- GitOps controller đồng bộ release vào cluster;
- dashboard và alert xác nhận workload đạt trạng thái mong muốn.

Cần quyết định rõ nguồn sở hữu từng trường. Ví dụ HPA quản lý số replicas thông qua scale subresource; nếu values hoặc GitOps manifest tiếp tục áp dụng replicas cố định, hai vòng reconcile có thể ghi đè nhau. Khi HPA bật, template nên bỏ replicas khỏi manifest hoặc cấu hình ignore field theo cơ chế của GitOps controller và kiểm chứng hành vi sync.

Không nên vừa để pipeline chạy helm upgrade trực tiếp, vừa để GitOps controller reconcile cùng release mà không có thiết kế ownership. Hai hệ thống có thể thay đổi resource theo các thời điểm khác nhau và tạo drift hoặc rollback ngoài dự kiến.

## Bảo mật Chart và cấu hình

Chart và values là mã cấu hình có thể tạo quyền truy cập và tài nguyên nhạy cảm. Cần kiểm soát:
- ai được sửa Chart và values production;
- ai có quyền publish Chart package;
- Chart version và artifact có được truy vết hay không;
- dependency có nguồn đáng tin cậy không;
- image registry có được xác minh và scan không;
- Secret có bị đưa vào Git, package hoặc release metadata không;
- pipeline có quyền cluster quá rộng không;
- manifest có tạo privileged Pod, hostPath hoặc quyền RBAC vượt nhu cầu không.

Không lưu credential trong values.yaml, values-prod.yaml hoặc Chart package. Các values thường được ghi cùng release metadata; kể cả khi trường đó là Kubernetes Secret trong manifest, nội dung vẫn có thể xuất hiện trong dữ liệu release. Dùng external secret manager, sealed/encrypted secret workflow hoặc cơ chế secret injection được tổ chức phê duyệt.

Chart package nên được phát hành như artifact bất biến. Khi cần thay đổi, tăng Chart version và publish artifact mới; không ghi đè nội dung package đã được môi trường production sử dụng.

## Chẩn đoán sự cố khi triển khai bằng Helm

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| helm lint thất bại | Chart metadata, template hoặc values sai | Xem lỗi lint và kiểm tra Chart.yaml/template |
| helm template sinh YAML lỗi | Template indentation, kiểu dữ liệu hoặc helper sai | Render với values cụ thể và đọc manifest đầu ra |
| Upgrade báo resource ownership conflict | Resource đã tồn tại nhưng không thuộc release hiện tại hoặc metadata ownership không khớp | Xác định owner và quy trình chuyển quyền quản lý |
| Release deployed nhưng Pod Pending | Manifest hợp lệ nhưng scheduler không tìm được node | Describe Pod, requests, taints, affinity, quota và PVC |
| Release deployed nhưng Pod CrashLoopBackOff | Ứng dụng hoặc cấu hình runtime lỗi | Container logs, probes, Secret/config và dependency |
| HPA scale nhưng replica bị đặt lại | Manifest/values vẫn render replicas cố định | Kiểm tra rendered manifest và GitOps field ownership |
| Hook Job thất bại | Migration, quyền hoặc dependency lỗi | Xem hook resource, Job logs, timeout và retry |
| Rollback thành công nhưng ứng dụng vẫn lỗi | Dữ liệu hoặc side effect không được rollback | Kiểm tra schema, message, external state và tương thích phiên bản |
| CRD không được nâng cấp như mong đợi | CRD nằm trong crds/ và có lifecycle riêng | Kiểm tra quy trình nâng cấp CRD độc lập |
| Release không xóa hết object | Hook resource hoặc resource có lifecycle đặc biệt | Kiểm tra hook deletion policy và owner reference |

Các lệnh hữu ích:

~~~bash
helm list -A
helm status catalog -n commerce-prod
helm history catalog -n commerce-prod
helm get values catalog -n commerce-prod
helm get manifest catalog -n commerce-prod
kubectl get deployment,pod,service -n commerce-prod
kubectl describe deployment catalog -n commerce-prod
kubectl get events -n commerce-prod --sort-by=.lastTimestamp
~~~

Cần cẩn trọng khi chia sẻ output của helm get values hoặc helm get manifest vì values và rendered manifest có thể chứa dữ liệu nhạy cảm. Che credential và token trước khi đưa vào ticket hoặc log.

## Thực hành: đóng gói một service bằng Helm và triển khai qua hai môi trường

Giả sử nhóm có service catalog chạy trong namespace commerce-dev và commerce-prod. Cùng một Chart cần triển khai hai môi trường với replica, resource và autoscaling khác nhau.

Thực hiện:

1. Tạo Chart catalog với Chart.yaml, values.yaml và template Deployment/Service.
2. Đưa image repository, tag, ports, resources và replica defaults vào values.
3. Tạo values-dev.yaml và values-prod.yaml với cấu hình riêng.
4. Thêm values.schema.json để kiểm tra kiểu dữ liệu và trường bắt buộc.
5. Chạy helm lint và render manifest cho cả hai môi trường.
6. Kiểm tra selector, Service, probes, resources, namespace và HPA behavior.
7. Package Chart theo version và lưu artifact trong registry.
8. Cài release catalog-dev ở namespace commerce-dev.
9. Nâng cấp hoặc cài release catalog-prod với values production sau khi được review.
10. Kiểm tra Helm history, Deployment rollout, Pod readiness và Service endpoints.
11. Thử một thay đổi cấu hình có kiểm soát, sau đó rollback release về revision trước.
12. Xác minh rollback không làm mất dữ liệu ứng dụng và ghi lại Chart version, image digest cùng release ID.

Tiêu chí hoàn tất:

- Chart có cấu trúc và version rõ ràng.
- Cùng một Chart triển khai được ở hai môi trường qua values riêng.
- Manifest render hợp lệ và đáp ứng policy của cluster.
- Release được cài/nâng cấp và có lịch sử revision.
- Workload đạt Ready và Service có endpoint phù hợp.
- HPA không bị values cố định replicas ghi đè.
- Rollback cấu hình hoạt động trong phạm vi release; dữ liệu và side effect được đánh giá riêng.
- Artifact và values có thể truy vết từ source control đến môi trường triển khai.

## Nguyên tắc vận hành

- Dùng Chart để đóng gói và phân phối cấu hình Kubernetes có thể tái sử dụng.
- Phân biệt Chart version với appVersion và image digest.
- Giữ values theo môi trường trong source control có review; không lưu secret trực tiếp.
- Dùng schema và lint để phát hiện cấu hình sai trước khi deploy.
- Render manifest cho từng môi trường và validate với Kubernetes version/CRD tương ứng.
- Giữ template đơn giản, selector ổn định và values có tên rõ ràng.
- Dùng dependency Chart có kiểm soát phiên bản; không gom mọi ứng dụng vào một umbrella release nếu chúng có vòng đời độc lập.
- Quản lý CRD và migration theo lifecycle riêng khi cần.
- Dùng Helm release history để truy vết và rollback cấu hình; không giả định rollback hoàn tác dữ liệu bên ngoài.
- Chọn một nguồn sở hữu cho từng trường; tránh pipeline và GitOps cùng ghi một resource mà không có quy ước.
- Theo dõi rollout và SLO sau khi release được áp dụng; Helm thành công không đồng nghĩa ứng dụng khỏe.
- Phát hành Chart package bất biến và ghi nhận version, image digest, release ID.

Helm giúp chuẩn hóa cách đóng gói, cấu hình và phát hành ứng dụng trên Kubernetes. Chart định nghĩa package; values điều chỉnh cấu hình theo môi trường; template sinh manifest; release lưu lịch sử một lần cài đặt hoặc nâng cấp. Sau khi tài nguyên được áp dụng, Kubernetes mới chịu trách nhiệm scheduling và duy trì workload. Kết hợp Helm với CI/CD hoặc GitOps, validation, quản lý secrets và observability giúp triển khai lặp lại được, có thể truy vết và kiểm soát tốt hơn qua các môi trường.
