# Helm, rollback và xử lý rollout thất bại trên Alibaba Cloud ACK

> **Chương:** Triển khai và vận hành Kubernetes
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Triển khai ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và sự kiện; xây dựng hạ tầng an toàn, mở rộng được, có giám sát và kiểm soát chi phí.

Một nhóm phát triển xây dựng `course-api` bằng Spring Boot, đẩy image lên Alibaba Cloud Container Registry (ACR) và chạy trên **Container Service for Kubernetes (ACK)**. Bản phát hành v1 đang phục vụ người học bình thường. Nhóm phát hành v2 qua Helm, nhưng Pod mới không vào trạng thái Ready vì sai đường dẫn health check. Người vận hành nhìn thấy `helm upgrade` thất bại, một số Pod cũ vẫn chạy và lịch sử release có thêm revision. Câu hỏi ngay lúc này là: **điều gì đang bị lỗi — Helm, Kubernetes Deployment, ứng dụng, ALB hay database — và rollback bằng cách nào mà không làm mất dữ liệu hoặc phá cấu hình?**

**Helm** quản lý phiên bản *tập tài nguyên Kubernetes* của một ứng dụng. **Kubernetes Deployment controller** thực hiện việc thay thế ReplicaSet/Pod. **ACK/ALB Ingress** đưa Pod đủ điều kiện nhận traffic từ người dùng. **Rollback release** không đồng nghĩa rollback giao dịch database, dữ liệu OSS, PersistentVolume hoặc thay đổi bên ngoài chart. Một chiến lược phát hành an toàn cần hiểu rõ từng ranh giới đó.

**Phạm vi:** tập trung Deployment stateless trên ACK managed/Pro với Helm và `kubectl`, có ví dụ Spring Boot + ACR + ALB Ingress. Với StatefulSet, CRD/operator, chart chứa database, Helm hooks và GitOps cần đánh giá thêm theo tài liệu của tài nguyên tương ứng. Tên cluster, URL, image digest, ARN, namespace và giá trị trong ví dụ là giả định; không sử dụng trên production khi chưa có phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `Chart`, `Release`, `Revision`, `values.yaml`, `templates`, `Deployment`, `ReplicaSet` và `Pod`.
2. Dùng `helm lint`, `helm template`, `helm install`, `helm upgrade`, `helm history`, `helm status`, `helm get` và `helm rollback` theo đúng mục đích.
3. Phân biệt **Helm 3 `--atomic`** với **Helm 4 `--rollback-on-failure`**, cũng như `--wait` và `--timeout`.
4. Cấu hình RollingUpdate, `maxSurge`, `maxUnavailable`, readiness/liveness/startup probes và graceful termination.
5. Xác định tình trạng một rollout thất bại bằng `kubectl rollout status`, `describe`, `events`, `logs --previous`, `helm status` và `helm history`.
6. Chọn rollback **Helm release** hay **Kubernetes Deployment**, hiểu tại sao revision của hai hệ thống khác nhau.
7. Nhận diện những gì **không thể tự rollback**: database migrations, CRDs, hooks/Jobs, data changes, PVC và tài nguyên được giữ lại.
8. Thiết kế quy trình CI/CD có quality gates, ảnh container bất biến, giới hạn quyền RAM/RBAC, giám sát SLO và cleanup chi phí.
9. Thực hành gây lỗi readiness có kiểm soát trên namespace lab, tự phục hồi và xác minh sau rollback.

## 2. Đường đi từ source code đến request người dùng

```mermaid
flowchart LR
    Git["Git: chart + code + values"] --> CI["CI: unit/integration tests\nscan + build image"]
    CI --> ACR["ACR: immutable image\nby digest"]
    CI --> Helm["Helm: install / upgrade\nrelease + revision"]
    Helm --> API["ACK Kubernetes API"]
    API --> D["Deployment controller"]
    D --> RS["ReplicaSets"]
    RS --> Pod["Pods Spring Boot"]
    ALB["ALB Ingress + Controller\nlistener / server group"] --> Svc["Kubernetes Service"]
    Svc --> Pod
    User["Người dùng HTTPS"] --> ALB
    Pod --> RDS["RDS private endpoint"]
    Pod --> OSS["OSS qua RAM role / RRSA"]
```

Trong ACK, application chart không tự xây dựng tất cả thành phần mạng:

- **ACR** giữ image, tag và digest. Kubernetes phải có quyền kéo image, có kết nối registry thích hợp.
- **Helm** render chart và gửi tài nguyên đến Kubernetes API. Nó lưu metadata/history của release trong cluster.
- **Deployment** quyết định tạo ReplicaSet mới và thay Pod cũ theo strategy.
- **Service** chọn các Pod thông qua label selector và đóng vai trò ổn định cho discovery.
- **ALB Ingress Controller** đồng bộ Ingress/AlbConfig xuống ALB và server groups; trạng thái backend tại ALB có thể chậm hơn Pod readiness.
- **RDS/OSS** là dữ liệu của hệ thống bên ngoài release; thay Helm revision không đưa dữ liệu về một mốc cũ.

Một bản `helm upgrade` trả thành công có nghĩa chart được xử lý theo tiêu chí mà Helm được cấu hình chờ, **không bảo đảm** toàn bộ hành trình API, thanh toán, file upload hay migration nghiệp vụ của ứng dụng đúng. Vì vậy cần health checks **và** smoke/integration tests/observability ngoài bước deploy.

## 3. Từ vựng quan trọng của Helm

| Khái niệm | Thuộc hệ thống | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **Chart** | Helm | `course-api` | Gói templates, cấu hình mặc định, metadata, dependencies |
| **values.yaml** | Helm | `replicaCount: 3` | Các giá trị nhập vào Go templates |
| **Release** | Helm | `course-api` trong namespace `courses` | Một lần cài chart được Helm quản lý |
| **Release revision** | Helm | `1, 2, 3, 4` | Các bản cấu hình chart đã install/upgrade/rollback |
| **Release status** | Helm | `deployed`, `failed`, `pending-upgrade`, `superseded` | Trạng thái quá trình Helm |
| **Deployment** | Kubernetes | `deployment/course-api` | Controller quản lý replica và rolling update |
| **ReplicaSet** | Kubernetes | `course-api-abc123` | Nhóm Pod cho một phiên bản Pod template |
| **Deployment revision** | Kubernetes | Annotation `deployment.kubernetes.io/revision` | Lịch sử revision của Deployment, không bằng Helm revision |
| **Pod** | Kubernetes | `course-api-abc123-xyz` | Đơn vị chạy container, có readiness/liveness |
| **Service/Ingress** | Kubernetes/ACK | `svc/course-api`, `ingress/course-api` | Đường đưa traffic tới backend |
| **Hook Job** | Helm/Kubernetes | `pre-upgrade` migration | Công việc được gọi ở mốc lifecycle, có thể không tự rollback |
| **History/rollback** | Helm | `helm history`, `helm rollback` | Theo dõi và khôi phục chart release |

### 3.1. Helm release revision khác Deployment revision

Giả sử release Helm `course-api` có:

```text
Helm REVISION 1 → Deploy image v1, Deployment revision 1
Helm REVISION 2 → Đổi annotations của Service, Deployment có thể chưa đổi Pod template
Helm REVISION 3 → Deploy image v2, Deployment revision 2
Helm REVISION 4 → Rollback chart về nội dung REVISION 1, Deployment revision có thể tăng nữa
```

**Không lấy REVISION từ `kubectl rollout history` đưa thẳng vào `helm rollback`.** Helm history xác định revision của **release**; Kubernetes rollout history xác định các revision của **Deployment**. Chúng có nhịp thay đổi khác nhau.

### 3.2. Helm không phải controller liên tục giống GitOps

Một lệnh `helm upgrade` áp cấu hình tại thời điểm chạy. Sau đó Deployment và các Kubernetes controllers tiếp tục duy trì trạng thái. Nếu ai sửa resource trực tiếp bằng `kubectl edit`, chart trong Git và live state có thể lệch. Lần Helm upgrade kế tiếp có thể ghi đè sửa đổi đó theo cơ chế reconcile của Helm.

Nếu dùng **Argo CD/Flux/ACK Application Center** quản lý release liên tục, một lần rollback thủ công có thể bị GitOps **áp lại phiên bản lỗi**. Phải điều chỉnh nguồn chân lý (Git/HelmRelease/ApplicationSet) theo controller đang sở hữu workload.

## 4. Helm 3 và Helm 4: các flag khác nhau đáng nhớ

**Tại thời điểm tháng 11/2026, Helm 4 đã được phát hành.** ACK và tài liệu Alibaba Cloud vẫn có hướng dẫn cài Helm 3, nên không được copy option giữa hai major versions mà không kiểm.

| Nhu cầu | Helm 3 | Helm 4 |
|---|---|---|
| Kiểm client | `helm version` | `helm version` |
| Nâng release | `helm upgrade RELEASE CHART` | `helm upgrade RELEASE CHART` |
| Chờ resource ready | `--wait` | `--wait`, có wait strategy; `--wait` thường chọn `watcher` |
| Tự rollback upgrade lỗi | **`--atomic`** | **`--rollback-on-failure`** |
| Chờ Job trong luồng phù hợp | `--wait-for-jobs` kết hợp `--wait` | `--wait-for-jobs` với wait strategy phù hợp |
| Thời gian chờ | `--timeout 5m` (hoặc phù hợp) | `--timeout 5m` (hoặc phù hợp) |
| Kiểm release history | `helm history` | `helm history` |
| Rollback thủ công | `helm rollback RELEASE REVISION` | `helm rollback RELEASE REVISION` |
| Mô phỏng | `--dry-run=client/server` theo lệnh | `--dry-run=client/server` theo lệnh |

Helm 3 `--atomic` sẽ tự kích hoạt `--wait` cho upgrade và cố khôi phục release khi upgrade fail. Helm 4 thay bằng `--rollback-on-failure`; theo tài liệu Helm 4, flag này dùng wait strategy `watcher` nếu không chỉ định. **Không sử dụng `--atomic` trong ví dụ Helm 4** vì option đó không có trong danh sách flag hiện hành.

**Cả hai phương án đều chỉ rollback về release thành công trước đó trong phạm vi Helm quản lý**, không tự đảo ngược schema database, dữ liệu đã ghi, side effect hook, image tag đã bị ghi đè, resource giữ lại hay nâng cấp control plane ACK.

**Quan trọng khi cài mới:** khi chưa có bản release thành công trước đó, khái niệm “rollback về previous successful revision” không thể áp dụng như một upgrade bình thường. Lập kế hoạch `helm install --wait` riêng, và quy trình cleanup/retry của bản cài mới.

## 5. Bộ công cụ Helm cần biết trước khi deploy

| Lệnh | Mục đích | Cảnh báo |
|---|---|---|
| `helm lint CHART` | Kiểm chart metadata và một số lỗi template | Không thay kiểm nghiệm trên cluster thật |
| `helm template RELEASE CHART -f values.yaml` | Render YAML **cục bộ** | Không bắt hết lỗi RBAC, admission, quota, API server |
| `helm install --dry-run=client` | Mô phỏng install tại client | Output có thể gồm Secrets |
| `helm upgrade --dry-run=server` | Kiểm từ API server khi có quyền/kết nối | Không persisting release, nhưng có thể tra resources qua template lookup |
| `helm list -n NS` | Liệt kê releases | Dùng `--all` khi cần xem trạng thái chưa deployed |
| `helm status RELEASE -n NS` | Trạng thái release và notes | Không phản ánh toàn bộ health nghiệp vụ |
| `helm history RELEASE -n NS` | Lịch sử Helm revisions/status | Lịch sử bị giới hạn bởi retention/max history |
| `helm get values RELEASE -n NS` | Values được cung cấp cho release | Có thể chứa dữ liệu nhạy cảm |
| `helm get manifest RELEASE -n NS` | Manifest Helm đã áp cho release | Có thể có Secret nội dung |
| `helm get hooks RELEASE -n NS` | Templates hooks liên quan | Hook side effects không tự mất khi rollback |
| `helm upgrade` | Thay đổi release | Kiểm major version và rollback flags |
| `helm rollback RELEASE N` | Quay cấu hình release về revision N | Không rollback data plane bên ngoài Helm |
| `helm test RELEASE` | Chạy test hooks chart có khai báo | Chỉ chứng minh các test được viết, không thay smoke tests toàn hệ thống |

**Bảo vệ bí mật:** `helm template` và `--dry-run --debug` có thể in các Kubernetes Secret đã render. Dùng `--hide-secret` nếu lệnh hỗ trợ và tránh upload output chứa credential lên CI logs/ticket. Helm lưu release data trong cluster, vì vậy quyền đọc Helm release storage/Secrets cũng phải được giới hạn qua RBAC và mã hóa at-rest khi phù hợp.

## 6. Thiết kế chart mẫu cho Spring Boot

Một cấu trúc chart nhỏ, dùng để minh họa nội dung files **bên trong bài** (không tạo file vào workspace ngoài file Markdown được giao):

```text
course-api/
├── Chart.yaml
├── values.yaml
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── serviceaccount.yaml
│   └── tests/
│       └── test-readiness.yaml
└── values-staging.yaml     # tùy chọn, không chứa secrets
```

### 6.1. Chart.yaml

```yaml
apiVersion: v2
name: course-api
description: Spring Boot course API, triển khai trên Alibaba Cloud ACK
type: application
version: 0.1.0
appVersion: "1.0.0"
```

- `version` là **phiên bản chart**, thay đổi khi chart/templates/values thay đổi.
- `appVersion` là **metadata phiên bản ứng dụng**, không phải tham số tự chọn image nếu template không dùng nó.
- **Helm release revision** sẽ tăng riêng qua install/upgrade/rollback.
- Chart v2 `apiVersion: v2` là schema chart theo Helm 3+; không nhầm với `apps/v1` của Deployment.

### 6.2. values.yaml (không chứa credential)

```yaml
replicaCount: 3

image:
  repository: registry.ap-southeast-1.aliyuncs.com/demo/course-api
  # Thay bằng digest ACR của image thực, gồm 64 hex chars:
  digest: "sha256:REPLACE_WITH_APPROVED_IMAGE_DIGEST"

serviceAccount:
  name: course-api

service:
  type: ClusterIP
  port: 80
  targetPort: 8080

rollout:
  maxSurge: 1
  maxUnavailable: 0
  progressDeadlineSeconds: 240
  minReadySeconds: 10

probes:
  startupPath: /actuator/health/liveness
  readinessPath: /actuator/health/readiness
  livenessPath: /actuator/health/liveness

resources:
  requests:
    cpu: 250m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi

terminationGracePeriodSeconds: 45
```

**Các giá trị là mức lab:** đo CPU/RAM/GC, startup time, QPS và peak load thật rồi mới dùng production. Digest placeholder phải thay trước khi deploy. Dùng **digest bất biến** thay vì tag `latest` để rollback thật sự kéo đúng bytes image cũ.

### 6.3. templates/deployment.yaml

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  labels:
    app.kubernetes.io/name: course-api
    app.kubernetes.io/instance: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  revisionHistoryLimit: 10
  progressDeadlineSeconds: {{ .Values.rollout.progressDeadlineSeconds }}
  minReadySeconds: {{ .Values.rollout.minReadySeconds }}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: {{ .Values.rollout.maxSurge }}
      maxUnavailable: {{ .Values.rollout.maxUnavailable }}
  selector:
    matchLabels:
      app.kubernetes.io/instance: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: course-api
        app.kubernetes.io/instance: {{ .Release.Name }}
    spec:
      serviceAccountName: {{ .Values.serviceAccount.name }}
      terminationGracePeriodSeconds: {{ .Values.terminationGracePeriodSeconds }}
      containers:
        - name: course-api
          image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: {{ .Values.service.targetPort }}
          startupProbe:
            httpGet:
              path: {{ .Values.probes.startupPath }}
              port: http
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: {{ .Values.probes.readinessPath }}
              port: http
            periodSeconds: 5
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: {{ .Values.probes.livenessPath }}
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

Template là ví dụ có thể render khi Chart/values đủ. Image phải có `/bin/sh` nếu dùng preStop shell, và Spring Boot cần Actuator probes được bật. Với distroless image **không có shell**, thay preStop bằng handler phù hợp hoặc thiết kế SIGTERM/drain khác; không mặc định lệnh `sleep` chạy được.

**Điều kiện cần để tránh gián đoạn:** Node có đủ capacity thêm Pod mới (`maxSurge: 1`), Probe phản ánh trạng thái thật, ALB backend sẵn sàng và tiến trình Spring Boot xử lý SIGTERM gracefully. `maxUnavailable: 0` giúp giữ số Pod available ở mức mong muốn theo logic Deployment, nhưng không phải bảo đảm 0 lỗi cho mọi request khi ALB/network còn trễ cập nhật.

### 6.4. templates/service.yaml và serviceaccount.yaml

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}
  labels:
    app.kubernetes.io/instance: {{ .Release.Name }}
spec:
  type: {{ .Values.service.type }}
  selector:
    app.kubernetes.io/instance: {{ .Release.Name }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
```

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: {{ .Values.serviceAccount.name }}
  labels:
    app.kubernetes.io/instance: {{ .Release.Name }}
automountServiceAccountToken: false
```

Nếu ứng dụng cần gọi Alibaba Cloud APIs bằng **RRSA/OIDC**, ServiceAccount cần annotation và projected token theo cấu hình ACK; đừng tự ý tắt cơ chế RRSA cần thiết. Mặc định không mount Kubernetes API token khi process không dùng Kubernetes API giúp giảm rủi ro lộ bearer token.

Nếu chart quản lý ServiceAccount đã tồn tại do hệ thống khác cấp hoặc có annotation RRSA, phải thiết kế **create flag/ownership** rõ; không dùng `--take-ownership` hoặc ghi đè ServiceAccount production chỉ vì Helm báo conflict.

### 6.5. Phân biệt chart template và YAML thật

Các `{{ ... }}` ở trên là Go template expressions; **không áp trực tiếp file đó bằng `kubectl apply -f`**. Phải render qua Helm. Sau render, Kubernetes API chỉ nhận YAML thông thường.

```bash
# Lệnh minh họa, chạy trong folder chart lab khi đã thay image digest
helm lint ./course-api
helm template course-api ./course-api \
  -n courses -f ./course-api/values.yaml
```

Kiểm output có đủ Deployment/Service/ServiceAccount, đúng labels, Pod selector, resource limits và readiness paths.

## 7. Kiểm soát trước khi triển khai lên ACK

### 7.1. Cluster context, namespace và quyền

Trên máy quản trị đã có kubeconfig ACK hợp lệ:

```bash
kubectl config current-context
kubectl cluster-info
helm version

# Chỉ đọc trước, không tự tạo hay sửa namespace production
kubectl get namespace courses
kubectl -n courses auth can-i create deployments.apps
kubectl -n courses auth can-i get secrets
```

Cần xác nhận **đúng cluster, account, Region, namespace và người dùng**. RBAC cho Helm thường cần quyền đọc/ghi một số resources release metadata (thường Secrets), Deployments, Services, ConfigMaps, Jobs/ServiceAccounts theo chart. **Không cấp cluster-admin chỉ để vượt qua lỗi Forbidden.** Với CRDs/ClusterRole, hãy kiểm các quyền cluster-scoped riêng.

Dùng ACK console nếu muốn triển khai từ App Marketplace: **Clusters → chọn cluster → Applications → Helm** để xem releases/update, hoặc **Marketplace → App Catalog** để chọn charts có sẵn. Menu có thể khác phiên bản. Khi thao tác bằng CLI và console đồng thời trên cùng release, phải duy trì một đầu mối release ownership để tránh cạnh tranh thay đổi.

### 7.2. Kiểm ACR, mạng và image

- Image thực đã được build/scan và đẩy lên **ACR**, ghi SHA256 digest chính xác.
- Kubelet/ACK nodes phải kéo được image qua registry endpoint và quyền phù hợp; với ACR private, kiểm `imagePullSecrets` hoặc add-on `aliyun-acr-credential-helper` theo loại ACR/ACK.
- Kiểm VPC/DNS/private registry/network route và quotas; `ImagePullBackOff` không luôn là lỗi Helm.
- Không dùng `:latest` hoặc tái sử dụng tag mutable như bằng chứng có thể rollback về đúng image cũ.
- Đảm bảo image có Java runtime, đúng entrypoint, cổng 8080 và Actuator readiness/liveness endpoints.
- Kiểm config/secrets qua RAM role/RRSA, không đưa AccessKey vào chart values và release metadata.

### 7.3. Kiểm blast radius và trạng thái dữ liệu

1. Có ít nhất một revision hiện đang **deployed**/healthy để quay lại.
2. Có manifest/values của release cũ và backup cấu hình cần thiết.
3. Migration database đã thiết kế **backward compatible** giữa v1/v2 trong thời gian rolling.
4. Không có thay đổi PV/PVC irreversible mà Helm rollback không thể khôi phục.
5. ResourceQuota/node pool còn chỗ cho `maxSurge` Pod mới.
6. Service/Ingress/ALB có health checks, ALB backend registration và connection draining phù hợp.
7. RTO/cửa sổ bảo trì và quyền rollback đã được người chịu trách nhiệm duyệt.

## 8. Cài bản release đầu tiên: Helm install

Với chart `./course-api` được chuẩn bị trên máy **thực hành**, namespace `courses` đã tồn tại và image thật hợp lệ:

```bash
# Chỉ chạy trên cluster lab hoặc khi đã được ủy quyền
helm install course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --wait \
  --timeout 6m
```

`--wait` khiến Helm chờ trạng thái sẵn sàng theo phạm vi/kỹ thuật mà phiên bản Helm hỗ trợ. Nó **không** kiểm mọi đường API thật, không xác nhận DB migration tương thích và không đảm bảo ALB đã nhận traffic nếu chưa có readiness gate tương ứng.

Kiểm trạng thái:

```bash
helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses get deployments,replicasets,pods,svc \
  -l app.kubernetes.io/instance=course-api
kubectl -n courses rollout status deployment/course-api --timeout=300s
```

`helm history` sau install thành công thường có revision 1. Đừng mặc định `revision 1 = Kubernetes Deployment revision 1` nếu chart hay resource đã bị can thiệp sau đó.

### 8.1. Kiểm ngoài Helm

```bash
kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.readyReplicas}{" ready / "}{.spec.replicas}{" desired\n"}'

kubectl -n courses get endpointslices \
  -l kubernetes.io/service-name=course-api

# Khi đã có endpoint ALB/Ingress hợp lệ, gọi URL lab:
# curl --fail --silent --show-error https://<APPROVED_LAB_HOST>/actuator/health/readiness
```

Đừng đưa endpoint Actuator quản trị nhạy cảm ra public ALB; nếu bắt buộc expose readiness endpoint trên route được kiểm soát, hạn chế nội dung/phạm vi. Trong môi trường tốt, controller/kubelet có thể gọi health endpoint nội bộ qua Service/Pod.

## 9. Deployment RollingUpdate thực sự hoạt động thế nào?

Kubernetes Deployment thay Pod theo **ReplicaSet mới** khi `PodTemplateSpec` có thay đổi (image, env, annotations, resource requests, volumes...). Với RollingUpdate:

- `replicas`: số Pod mong muốn, ví dụ 3.
- `maxSurge`: số Pod **thêm** có thể tạo vượt replicas trong rollout.
- `maxUnavailable`: tối đa bao nhiêu Pod có thể **không available** tại một thời điểm.
- `minReadySeconds`: Pod phải Ready ổn định tối thiểu bao lâu trước khi tính Available.
- `progressDeadlineSeconds`: thời gian tối đa Deployment không có tiến triển trước khi báo failure.
- `revisionHistoryLimit`: số ReplicaSets cũ được giữ để hỗ trợ `kubectl rollout undo`.

### 9.1. Ví dụ ba Pod, maxSurge 1 và maxUnavailable 0

```mermaid
sequenceDiagram
    participant Dev as Helm/CI
    participant API as Kubernetes API
    participant D as Deployment Controller
    participant A as Old Pods v1
    participant B as New Pods v2
    participant ALB as Service/ALB
    Dev->>API: Update Deployment Pod template
    API->>D: Observe new desired spec
    D->>B: Create 1 Pod v2 (surge)
    B->>B: Pull image + start + startupProbe
    B->>B: readinessProbe Ready + minReadySeconds
    B-->>ALB: Register/healthy (theo integration)
    D->>A: Terminate 1 Pod v1 safely
    A->>A: SIGTERM + preStop + grace period
    D->>B: Create next Pod v2
    D-->>Dev: rollout progressing / completed
```

Với `replicas: 3`, `maxSurge: 1`, có thể có **4 Pod trong thời gian ngắn**. Vì vậy, nếu node pool chỉ đủ đúng ba Pod theo CPU/RAM requests, Pod mới có thể kẹt Pending dù cluster đang có ba Pod cũ ổn định. Cần buffer capacity, Cluster Autoscaler/node pool scaling phù hợp và kiểm quotas.

**PDB không thay thế RollingUpdate strategy:** PodDisruptionBudget chủ yếu điều tiết các **voluntary evictions** (ví dụ node drain), **không** phải công cụ đảm bảo hành vi Deployment controller trong rolling update. Kiểm `maxUnavailable`/`maxSurge` của Deployment riêng.

### 9.2. Khi progressDeadlineSeconds hết hạn

Kubernetes đánh dấu condition của Deployment, thường:

```text
type: Progressing
status: "False"
reason: ProgressDeadlineExceeded
```

Kubernetes **không tự rollback Deployment** chỉ vì `ProgressDeadlineExceeded`. Controller vẫn cố xử lý trạng thái theo các giới hạn của nó. Helm/CI/controller cao hơn có thể nhận failure và **thực hiện rollback nếu được cấu hình**. Đây là hai sự kiện khác nhau.

`helm --timeout` có thể hết **trước hoặc sau** deadline của Kubernetes tùy cấu hình và trạng thái wait. Để tìm nguyên nhân, đọc cả **helm status/history** và **Deployment conditions/events**, đừng chỉ thấy timeout rồi sửa duy nhất một con số.

## 10. Startup, readiness và liveness cho Spring Boot

### 10.1. Đúng nhiệm vụ của từng probe

| Probe | Mục tiêu | Nếu thất bại |
|---|---|---|
| **startupProbe** | Ứng dụng đã khởi động đủ để kiểm health thường xuyên chưa? | Kubelet có thể restart container sau ngưỡng lỗi; trong lúc startup probe chưa thành công, readiness/liveness chưa chạy |
| **readinessProbe** | Pod có nên nhận request mới không? | Pod không Ready, Service endpoints/traffic selection điều chỉnh |
| **livenessProbe** | Process có bị deadlock/không thể tự phục hồi không? | Kubelet restart container khi vượt ngưỡng |
| **Deployment progress** | Pod/ReplicaSet mới có tiến triển đến Available? | Deployment condition báo fail nếu quá deadline |
| **ALB backend health** | ALB có thể gửi traffic tới backend này? | ALB controller/server group có thể loại backend khỏi traffic |

Với Spring Boot Actuator, endpoint minh họa:

```text
/actuator/health/liveness
/actuator/health/readiness
```

Cần bật/kiểm health probes phù hợp phiên bản Spring Boot, actuator dependency, actuator path/port/security. Nếu management server chạy **port khác** `8080`, sửa `httpGet.port` theo đúng thực tế. Tránh liveness probe phụ thuộc vào RDS/OSS đang gặp lỗi tạm, vì việc restart toàn bộ Pods có thể làm sự cố lan rộng.

**Readiness nên phản ánh khả năng xử lý request của workload**. Tuy nhiên nếu readiness phụ thuộc hoàn toàn database với outage ngắn, tất cả Pod có thể đồng loạt NotReady; cần thiết kế theo SLO, fallback/circuit breaker và mô hình dependency thực tế.

### 10.2. Trường hợp đường dẫn readiness bị nhập sai

Nếu v1 có:

```text
/actuator/health/readiness  → 200 (Ready)
```

mà v2 chart thiết lập `/actuator/health/ready` không tồn tại:

```text
HTTP GET /actuator/health/ready → 404
```

Kết quả:

1. Image có thể pull và container chạy bình thường.
2. Startup/liveness probe có thể PASS.
3. Readiness probe liên tục 404; Pod **Running nhưng 0/1 Ready**.
4. Deployment giữ Pod cũ theo strategy, rollout không tiến triển.
5. Helm upgrade với `--wait` sẽ chờ rồi timeout; có auto rollback hay không tùy flags và Helm version.
6. Nếu rolling update tạo ra resource khác có side effects, rollback không nhất thiết xóa hết.

Điều tra bằng `kubectl describe pod`, `kubectl get pods`, `kubectl rollout status` và health endpoint ứng dụng — không giải quyết bằng cách tắt toàn bộ probes.

### 10.3. ALB readiness gate và graceful shutdown trên ACK

ACK hướng dẫn dùng **readiness gates** khi Pod nằm sau **ALB Ingress** để tránh khoảng thời gian Pod đã `Ready` theo kubelet nhưng **ALB chưa đăng ký/health-check xong backend**. Với controller/integration hỗ trợ, readiness gate yêu cầu ALB xác nhận backend mới khỏe trước khi Kubernetes coi Pod đủ điều kiện thay Pod cũ. Cấu hình theo tài liệu ACK đúng loại ALB controller/Ingress, không tự thêm điều kiện tùy ý chưa có controller quản lý.

Khi Pod cũ bị terminate:

- Kubernetes đánh dấu termination và điều chỉnh EndpointSlices/Service routing.
- `preStop` có thể cho thời gian trước khi process nhận SIGTERM (giới hạn bởi termination grace).
- Spring Boot nên xử lý **graceful shutdown**, dừng nhận công việc mới và hoàn thành in-flight requests trong giới hạn thời gian.
- ALB cần chính sách connection draining/health check phù hợp.
- Nếu job đang chạy dài hơn grace period, cần checkpoint/queue/idempotency thay vì cố giữ Pod sống vô hạn.

**Một Pod Ready không tự bảo đảm zero downtime.** Tốc độ đồng bộ ALB, termination grace, client keep-alive, node capacity và dữ liệu phụ thuộc đều ảnh hưởng.

## 11. Quy trình nâng cấp an toàn bằng Helm

### 11.1. Kiểm trạng thái release cũ trước khi thay

```bash
helm status course-api -n courses
helm history course-api -n courses
helm get values course-api -n courses --all
kubectl -n courses get deployment course-api
```

`helm get values --all` có thể hiển thị dữ liệu nhạy cảm; chỉ đọc trong terminal/kho log kiểm soát, không đính kèm tự động vào issue public. Đối chiếu revision cũ với tag/image digest, chart version và commit được ghi trong release note/Git.

### 11.2. Kiểm chart và áp dụng trên staging

```bash
# Các lệnh chỉ chạy trong workspace chart do người học chuẩn bị
helm lint ./course-api

# Render an toàn ở client, không gửi API Kubernetes
helm template course-api ./course-api \
  -n courses -f ./course-api/values-staging.yaml

# Với quyền staging, server dry-run kiểm các validation của API server
helm upgrade course-api ./course-api \
  -n courses -f ./course-api/values-staging.yaml \
  --dry-run=server --hide-secret
```

`--dry-run=server` không lưu thay đổi release nhưng vẫn tương tác API server; template có `lookup` có thể tra objects thực. Không dùng dry-run kết quả như bằng chứng đã chạy tests/health. Trên Helm phiên bản không hỗ trợ cờ cụ thể, kiểm `helm upgrade --help`. Không đưa `--debug` trong job có secrets nếu không kiểm soát output.

### 11.3. Upgrade trên Helm 4

Khi đã có một revision thành công trước đó và đã hoàn tất preflight:

```bash
# Helm 4 - chạy trên ACK lab/staging hoặc production được phê duyệt
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values-staging.yaml \
  --rollback-on-failure \
  --wait \
  --timeout 6m
```

`--rollback-on-failure` khiến Helm cố quay về **release thành công trước đó** khi upgrade thất bại. Đây là hành vi **cố gắng rollback** trong phạm vi quản lý Helm, không phải bảo đảm rollback luôn thành công (ví dụ cluster/quota/API lỗi cũng có thể cản rollback). `--wait` và `--timeout` cần chọn dựa trên startup, image pull, ALB readiness và hook jobs, không chỉ tăng vô hạn cho qua timeout.

### 11.4. Upgrade tương đương trên Helm 3

```bash
# Helm 3 - KHÔNG copy --atomic sang Helm 4
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values-staging.yaml \
  --atomic \
  --timeout 6m
```

Helm 3 `--atomic` tự kích hoạt `--wait`. Nếu chart có Jobs cần chờ, cân nhắc `--wait-for-jobs` theo thiết kế chart. Để tránh nhầm, pipeline phải kiểm major version của Helm CLI và dùng command phù hợp, hoặc pin toolchain version đã kiểm thử.

### 11.5. Kết thúc upgrade không đồng nghĩa đã phát hành an toàn

Sau Helm success:

```bash
helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
kubectl -n courses get pods -l app.kubernetes.io/instance=course-api
```

Tiếp tục chạy smoke test API, đo lỗi `5xx`, ALB healthy target count, QPS, latency `p95/p99`, RDS errors và log ứng dụng. Nếu metrics xấu dù Helm `deployed`, đó là **functional regression** và vẫn cần rollback có kiểm soát.

## 12. Sơ đồ ra quyết định khi rollout không hoàn tất

```mermaid
flowchart TD
    A["Helm upgrade báo lỗi / SLO giảm"] --> B["Kiểm đúng cluster, namespace, release"]
    B --> C{"Helm status/history?"}
    C -->|"pending-upgrade / pending-rollback"| D["Xác định operation đang chạy,\nkhông chạy song song hoặc xóa release secret"]
    C -->|"failed / deployed nhưng app lỗi"| E["kubectl rollout status + describe"]
    D --> E
    E --> F{"Pod/Deployment vấn đề ở đâu?"}
    F -->|"Pending / Unschedulable"| G["CPU/RAM quota, node capacity,\nPVC, taints/affinity"]
    F -->|"ImagePullBackOff"| H["ACR image digest, permissions,\nregistry endpoint"]
    F -->|"CrashLoopBackOff"| I["Logs --previous, env, config,\nsecrets, startup"]
    F -->|"Running 0/1 Ready"| J["readiness path, port, backend,\nALB readiness gate"]
    F -->|"Helm hook Job failed"| K["Hook logs, RBAC, timeout,\nDB migration side effects"]
    G --> L{"Có thể sửa nhanh,\nSLO còn trong ngưỡng?"}
    H --> L
    I --> L
    J --> L
    K --> L
    L -->|"Có, thay đổi an toàn"| M["Sửa nguyên nhân + rollout lại\nqua source of truth"]
    L -->|"Không / dữ liệu đang gặp rủi ro"| N["Rollback release Helm\ncó approval và kế hoạch dữ liệu"]
    M --> O["Smoke test + ALB + error budget"]
    N --> O
    O --> P{"Pass SLO + invariants?"}
    P -->|"Có"| Q["Đóng incident, lưu bằng chứng"]
    P -->|"Không"| R["Escalate + recovery/DR plan"]
```

Không chạy `helm rollback` theo phản xạ nếu lỗi là cluster outage/STS/RDS chung mà release cũ cũng không thể hoạt động. Cũng không chờ vô hạn nếu Pod mới đang làm tăng lỗi cho khách hàng. Quyết định dựa trên **tác động và rollback safety**, không chỉ tên trạng thái.

## 13. Bộ lệnh thu thập bằng chứng khi có sự cố

### 13.1. Helm: ai deploy và revision nào?

```bash
helm list -n courses --all
helm status course-api -n courses
helm history course-api -n courses --max 20
helm get values course-api -n courses
helm get manifest course-api -n courses
helm get hooks course-api -n courses
```

**Cẩn trọng log output:** manifest/values có thể chứa thông tin nhạy cảm hoặc định danh hệ thống; không paste toàn bộ vào chat công khai hay công cụ ticket thiếu quyền. Trích xuất trường cần thiết và redaction trước khi chia sẻ.

### 13.2. Kubernetes Deployment/ReplicaSets/Pods

```bash
kubectl -n courses rollout status deployment/course-api --timeout=120s
kubectl -n courses rollout history deployment/course-api
kubectl -n courses describe deployment course-api

# Kiểm selector để không lấy nhầm Pod của release khác
kubectl -n courses get rs,pods \
  -l app.kubernetes.io/instance=course-api -o wide

kubectl -n courses get events --sort-by=.lastTimestamp
```

Các sự kiện có thể cho biết `FailedScheduling`, `ErrImagePull`, `Unhealthy`, `FailedMount` hoặc lỗi admission. Nếu sự kiện đã bị garbage collect, dựa thêm vào logs/SLS, audit và monitoring.

### 13.3. Lấy logs và Pod conditions

```bash
# Thay POD_NAME bằng tên Pod lab thực tế, không dùng literal placeholder
kubectl -n courses describe pod <POD_NAME>
kubectl -n courses logs <POD_NAME> -c course-api --tail=100

# Đặc biệt hữu ích khi container đã crash/restart
kubectl -n courses logs <POD_NAME> -c course-api --previous --tail=100
```

`--previous` chỉ có ý nghĩa nếu có instance container trước đó mà kubelet còn logs. Nếu Pod vẫn Pending chưa tạo container, `logs` có thể không cho thông tin; dùng `describe pod`, `events`, status của PVC, node pool và scheduler.

### 13.4. Đọc trạng thái và revision của Deployment

```bash
kubectl -n courses get deployment course-api \
  -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\n"}'

kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.conditions}{"\n"}'

kubectl -n courses get deployment course-api \
  -o jsonpath='{.status.readyReplicas}{" / "}{.spec.replicas}{" ready/desired\n"}'
```

Không dùng những giá trị này làm `helm rollback RELEASE REV`. Nếu `Deployment revision` khác Helm revision, đó thường là tình trạng bình thường.

## 14. Bảng nhận diện nguyên nhân rollout thất bại

| Dấu hiệu | Tầng lỗi | Nguyên nhân điển hình | Cách kiểm tra/khắc phục |
|---|---|---|---|
| `ImagePullBackOff` | ACR/registry | Digest không tồn tại, private image auth, DNS/network | Kiểm image digest, pull credentials, registry connectivity |
| `ErrImagePull` | ACR | Repo/tag sai, credential hết hạn | Xem events và quyền ACR/RAM |
| `CrashLoopBackOff` | Container/app | Runtime lỗi, env/secret thiếu, app exit | `logs --previous`, exit code, Spring Boot startup logs |
| `CreateContainerConfigError` | Pod spec/config | Secret/ConfigMap/volume ref không tồn tại | Kiểm references và namespace |
| `Pending/FailedScheduling` | Scheduler/capacity | CPU/RAM, node pool, taints, affinity, PVC topology | `describe pod`, quota, node labels, cluster autoscaler |
| `FailedMount` | Storage | PVC/CSI/volume attachment, permission | Events, CSI driver, PV/PVC/zone |
| `0/1 Ready`, app Running | Probe/app | Readiness 404/503, sai port/path, RDS unavailable | `describe pod`, health endpoint, app logs |
| `Liveness probe failed` | Kubelet/app | Timeout quá thấp, JVM startup chậm, deadlock | Kiểm startupProbe, GC, CPU throttling |
| `ProgressDeadlineExceeded` | Deployment | Không có tiến triển đủ lâu | Đọc ReplicaSet conditions, Pods, quota, probe |
| Helm `UPGRADE FAILED: timed out` | Helm wait | Resource không đạt ready theo thời gian | Đọc events, Deployment conditions, hooks |
| `pending-upgrade` kéo dài | Helm release operation | Client bị ngắt, pending operation hoặc storage lock | Kiểm process/pipeline đang chạy, logs/release state, phương án recovery được duyệt |
| Helm `another operation in progress` | Helm ownership | Hai pipelines ghi cùng release hoặc pending revision | Dừng deploy cạnh tranh; xem history, tránh xóa release Secret |
| Hook Job `BackoffLimitExceeded` | Helm hook/Kubernetes Job | Migration fail, image/RBAC/secret/DB lỗi | `kubectl describe job`, `kubectl logs job/...`, đánh giá side effects |
| `Forbidden` khi install | RBAC/RAM | Người deploy thiếu quyền tạo CRD, ServiceAccount, Deployment | Kiểm principal thực và quyền resource cụ thể |
| `already exists; cannot be imported into release` | Helm ownership | Resource chưa thuộc release hoặc release khác tạo | Kiểm annotations/labels và ownership; không dùng force/take-ownership tùy tiện |
| ALB `502/503` dù Pod Ready | Network/ALB | Controller sync trễ, target not healthy, selector/port/SG sai | ALB backend health, endpointslices, readiness gate |
| `OOMKilled` | Memory | JVM heap + native memory vượt limit | `describe pod`, cgroup/JVM memory tuning, request/limit |
| `CreateContainerError` | Container runtime | Entry point/file permission/volume issue | Logs/events, image build and securityContext |
| Ứng dụng lỗi sau deploy nhưng Helm `deployed` | Nghiệp vụ/data | API regression, migration không tương thích | Smoke tests, SLO, RDS logs, rollback plan |
| Image cũ vẫn chạy sau rollback | Image/rollout | Mutable tag, pull policy, image cache, rollout chưa đủ | Kiểm digest ở Pod spec/status, registry, revision |
| Lỗi chỉ xảy ra một AZ | Hạ tầng/zone | Node pool, VPC route, RDS connectivity, PVC topology | Pod node/AZ placement, network/CSI diagnostics |

**Quy tắc:** điều tra từ **release → Deployment → ReplicaSet → Pod → container → dependencies → traffic**. Không sửa timeout hoặc nâng quyền cloud khi nguyên nhân là một readiness path bị sai.

## 15. Rollback Helm: làm đúng theo release history

### 15.1. Chọn revision thực sự có trạng thái khỏe

Ví dụ:

```text
$ helm history course-api -n courses
REVISION  STATUS       CHART              APP VERSION  DESCRIPTION
1         superseded   course-api-0.1.0   1.0.0        Install complete
2         deployed     course-api-0.2.0   1.1.0        Upgrade complete
3         failed       course-api-0.3.0   1.2.0        Timed out
```

Đây là ví dụ định hướng: status/history thực tế còn phụ thuộc mode rollback và Helm version. Có thể release trước đó vẫn là `deployed` khi upgrade revision mới fail, hoặc xuất hiện revision rollback mới. **Không giả định revision “ngay trước số mới nhất” luôn là revision khỏe**; tra `helm history`, chart/image digest và smoke tests.

Để rollback về Helm revision **2**:

```bash
# Chỉ sau khi có approval và kiểm dữ liệu không bị đổi theo cách incompatible
helm rollback course-api 2 \
  -n courses \
  --wait \
  --timeout 6m

helm status course-api -n courses
helm history course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
```

**Rollback tạo hoạt động release mới** với cấu hình tham chiếu revision cũ, thường dẫn tới **revision mới trong history** chứ không đơn giản xóa revision lỗi. Phải kiểm Pod đang chạy digest version phù hợp, ALB health và hệ thống nghiệp vụ.

### 15.2. Đừng rollback nhầm Deployment khi Helm đang quản lý chart

Kubernetes hỗ trợ:

```bash
# Chỉ áp dụng nếu Deployment revision tồn tại, có quyền và kế hoạch
kubectl -n courses rollout history deployment/course-api
kubectl -n courses rollout undo deployment/course-api --to-revision=<K8S_DEPLOYMENT_REV>
```

Nhưng khi workload do **Helm quản lý**, `kubectl rollout undo` chỉ thay Pod template ở **Deployment**, không cập nhật Helm release history/values/Service/ConfigMaps/Ingress cùng chart. Lần Helm upgrade tiếp theo có thể lại đưa Deployment về cấu hình cũ hoặc mâu thuẫn.

**Ưu tiên `helm rollback` cho bản phát hành Helm-owned** khi cần khôi phục **toàn bộ chart state**. Dùng `kubectl rollout undo` như thao tác ứng cứu tạm trong kịch bản được phê duyệt và ngay sau đó đồng bộ source of truth với Helm/GitOps.

### 15.3. Không dùng uninstall để chữa một rollout lỗi

`helm uninstall course-api -n courses` tháo các resource do Helm quản lý và có thể khiến Service/Deployment mất hoàn toàn. Nó **không** phải “rollback về revision trước”. Trong production, uninstall còn có nguy cơ thay đổi danh sách backend ALB, Service IP, ConfigMap, PVC hoặc Job tùy policy. Không xóa release metadata/Secret để thoát trạng thái `pending-upgrade` khi chưa điều tra.

### 15.4. Không dùng --force-replace/--take-ownership để bỏ qua conflict

Một số flag thay thế/reclaim ownership có thể làm resources bị delete/recreate hoặc chiếm quyền quản lý của controller khác. Chỉ dùng khi hiểu rõ resource type, dữ liệu gắn kèm, downtime và đã có backup/phê duyệt. Với lỗi immutable field/ownership, giải pháp đúng thường là **đổi chart design hoặc migration plan**, không áp “force” tự động.

## 16. Auto rollback không phải giao dịch toàn hệ thống

Sự khác biệt quan trọng:

| Thành phần | Helm rollback thường có thể khôi phục? | Cần xử lý riêng |
|---|---|---|
| Deployment image/probes/env trong chart | Có, theo manifest của release cũ | Chờ Pod Ready và kiểm digest |
| ConfigMap do chart quản lý | Có, nếu chart/values cũ còn | App có reload được không? |
| Service/Ingress manifest do chart quản lý | Có thể | Controller/ALB đồng bộ có trễ; traffic check |
| RAM roles/OSS bucket bên ngoài chart | Không | IaC/change process riêng |
| Database schema/data migration | **Không** | Expand-contract, backup/PITR/reconciliation |
| OSS objects đã upload/overwrite | Không | OSS versioning/backup/khôi phục riêng |
| PVC data đã ghi | Không | Backup/snapshot/DB recovery |
| CRD schema đã nâng cấp | Không tự rollback đầy đủ | CRD/operator migration plan |
| Helm pre/post hook Jobs | Không tự hoàn tác side effects | Idempotency, compensating actions |
| Messages đã publish vào queue/EventBridge | Không | Retry/deduplication/compensation |
| HPA scaling / runtime traffic | Không phải khôi phục point-in-time | Reconcile với GitOps/controller và metrics |

**Ví dụ:** v2 áp migration `DROP COLUMN` rồi Helm tự rollback Pod về v1. Ứng dụng v1 cần cột đã bị xóa sẽ vẫn lỗi dù mọi Pod rollback thành công. Nên dùng **expand → deploy compatible code → migrate data → contract khi không còn consumer cũ**, tạo backup/PITR trước thay đổi phá hủy và kiểm compatibility bằng tests.

### 16.1. Quản trị database migration với Helm hook

Không dùng `pre-upgrade` Job tạo schema destructive như một thao tác mặc định mà không có đường phục hồi. Nếu dùng Helm hook cho migration:

- Script phải idempotent khi được retry/chạy lại sau timeout.
- Tách migration additive khỏi migration destructive.
- Có lock/chống concurrent migration từ hai release.
- Ghi application schema version và DB backup point.
- Có thể cân nhắc pipeline chạy migration trước deploy với bước approval riêng thay vì hook ẩn bên trong chart.
- Khi Helm rollback chạy, **hook không tự chạy reverse SQL**; design schema phải còn tương thích hoặc có recovery plan được phê duyệt.

### 16.2. CRDs và operator lifecycle

Helm chart có `crds/` thường cài CRDs theo quy tắc riêng; upgrade/rollback/uninstall **không mặc định nâng/hạ/xóa CRDs** như Deployment resource bình thường. Với Prometheus Operator, cert-manager, ACK add-ons, CSI, Ingress controller và các operator khác, cần đọc upgrade guide của chính chúng. **Không rollback hệ thống cluster core bằng chart application rollback** rồi giả định toàn bộ operator/CRD tương thích.

## 17. Helm hooks, Jobs và việc dọn dẹp

Helm hỗ trợ annotations:

```yaml
metadata:
  annotations:
    "helm.sh/hook": "pre-upgrade,pre-rollback"
    "helm.sh/hook-weight": "-10"
    "helm.sh/hook-delete-policy": "before-hook-creation,hook-succeeded"
```

Một `Job` gắn hook có thể chạy trước khi resources chính được upgrade/rollback, nên hook **có thể thay đổi dữ liệu** trước khi Helm xác định operation thành công. Khi hook thất bại, release fail. Nhưng **hook resources không được Helm theo dõi và dọn giống tài nguyên thường**; phải dùng `helm.sh/hook-delete-policy` hoặc `ttlSecondsAfterFinished` nếu phù hợp.

Ví dụ một hook chạy migration DB rồi timeout:

1. Job đã tạo bảng mới.
2. Helm báo timeout và rollback manifest.
3. Bảng mới vẫn nằm trong DB.
4. Nếu chart v1 không tương thích bảng mới, rollback manifest **không phục hồi dịch vụ**.
5. Nếu Job retry, migration có thể chạy hai lần nếu không idempotent.

Đây là lý do hook cần reviews, timeout, log, retry limits, quyền DB tối thiểu và migration plan riêng. **Không đưa password DB literal vào Helm values** để truyền cho hook.

## 18. Runbook cho một release đang pending-upgrade

`pending-install`, `pending-upgrade`, `pending-rollback` thường cho thấy Helm lưu một operation chưa kết thúc; có thể xảy ra nếu pipeline bị ngắt, mất mạng hoặc command chạy quá lâu.

**Không nên bắt đầu bằng việc xóa `sh.helm.release.v1.*` Secrets**; thao tác này làm hỏng lịch sử và có thể khiến ownership/rollback khó phục hồi. Quy trình an toàn:

1. Xác minh không còn pipeline/operator **đang chạy** thao tác cùng release.
2. Đọc `helm history`, `helm status`, change ticket, log CI và các release revisions.
3. Kiểm tình trạng Kubernetes resources: Pods, Deployment conditions, Jobs và hook side effects.
4. Nếu có revision thành công gần nhất, kiểm khả năng **helm rollback** theo hướng dẫn phiên bản hiện hành và điều kiện lock.
5. Nếu Helm chặn rollback do pending state, chuyển sang quy trình khôi phục Helm release được tổ chức phê duyệt, dựa trên backup metadata và tài liệu Helm; **không “force delete secret” tự động**.
6. Đồng bộ GitOps/CI version trước khi tiếp tục để không lặp upgrade lỗi.
7. Sau recovery, xác minh history và thực tế ứng dụng, ghi lại cause/lesson.

Đối với production, rollback bị chặn là một incident cần quản trị thay đổi, không phải lý do sử dụng RBAC cluster-admin hoặc thao tác không thể hoàn tác một cách vội vàng.

## 19. Pipeline CI/CD đề xuất cho ACK + Helm

```mermaid
flowchart TD
    A["Code + Helm chart PR"] --> B["Test Java + scan dependencies + scan image"]
    B --> C["Build & push immutable image to ACR"]
    C --> D["Record image digest / provenance"]
    D --> E["helm lint + helm template + schema/security check"]
    E --> F["Deploy staging + readiness/ALB smoke"]
    F --> G{"Tests + SLO staging PASS?"}
    G -->|"No"| H["Stop pipeline, collect logs"]
    G -->|"Yes"| I["Approval + backup / DB compatibility checks"]
    I --> J["Helm upgrade prod\nversion-aware rollback flag"]
    J --> K{"Rollout + Helm wait + smoke PASS?"}
    K -->|"No"| L["Rollback to last healthy release\n+ data migration investigation"]
    K -->|"Yes"| M["Canary observation / ALB 5xx / p99"]
    M --> N{"SLO stable?"}
    N -->|"No"| L
    N -->|"Yes"| O["Record release digest, revision, owner\nclose change"]
```

### 19.1. Quy tắc một release, một writer

- Dùng một pipeline/release owner tại một thời điểm; tránh hai `helm upgrade` cùng release.
- Pin Helm CLI major version trong CI; không ngầm sử dụng flag Helm 3 trong job Helm 4.
- Ghi release name, namespace, chart version, image digest, commit SHA, operator, change ID.
- Dùng CI RAM role/short-lived credentials và Kubernetes RBAC namespace-limited; hạn chế quyền `secrets` và cluster-scoped.
- Dùng approvals khi thay Ingress, CRD, PVC, ServiceAccount, RBAC hoặc schema DB.
- Lưu artifact/chart digest, không phụ thuộc tag có thể bị ghi đè.
- Có ngưỡng rollback do SLO, không chỉ exit code của `helm upgrade`.

### 19.2. Canary và Blue/Green không tự có bởi Helm

Helm upgrade với RollingUpdate bình thường không tự cho định tuyến traffic **10%/90% theo canary**. Để canary/blue-green, dùng mô hình hai Deployments/Services, ALB traffic rules, Argo Rollouts/service mesh hoặc giải pháp rollout controller phù hợp ACK.

- **Canary:** đưa một phần traffic tới v2, đo lỗi/latency, tăng dần rồi promote.
- **Blue/Green:** duy trì v1/v2, đổi routing khi v2 đã healthy; có kế hoạch quay lại nhanh.
- **RollingUpdate:** thay Pod dần trong cùng Deployment, đơn giản hơn nhưng phân phối traffic không nhất thiết theo tỷ lệ v1/v2 cố định.

Dù dùng mô hình nào, vẫn phải kiểm DB backward compatibility, event contract, eventual consistent data, readiness gates và graceful shutdown.

### 19.3. GitOps và drift

Nếu môi trường dùng GitOps:

1. Mọi hotfix/rollback Helm cần đồng bộ commit/desired state.
2. Không chạy `helm rollback` thủ công rồi để controller tự deploy lại commit lỗi.
3. Quy định nguồn chính thức (Helm CLI pipeline hay GitOps controller) rõ ràng.
4. Sử dụng chart/values versioned, signed artifacts khi có yêu cầu.
5. Kiểm logs controller nếu live state bị thay trở lại ngoài ý muốn.

## 20. Bảo mật, phân quyền và secrets

### 20.1. RAM + Kubernetes RBAC + workload identity

ACK có hai miền quản trị cần phân biệt:

- **Alibaba Cloud RAM:** ai được gọi ACK OpenAPI, ACR, OSS, ECS, VPC và lấy kubeconfig.
- **Kubernetes RBAC:** ai được tạo/sửa Deployments, Services, Secrets, Jobs hoặc chart-managed resources.
- **RRSA/STS workload identity:** Pod nào cần gọi OSS/Alibaba Cloud API; tránh AccessKey tĩnh trong chart.

Một người có quyền Helm namespace-level nhưng **không** nên có quyền tạo ClusterRoleBinding/CRD global hoặc sửa RAM roles. Cấp `cluster-admin` để “tránh Helm RBAC lỗi” là sai hướng.

### 20.2. Tránh secret leakage trong Helm

- Không commit credential trong `values.yaml`, `--set password=...` hoặc `helm get values` logs.
- Chart-managed Kubernetes Secrets có thể xuất hiện trong rendered manifest và **Helm release metadata**; mã hóa at rest/KMS và giới hạn RBAC read là cần thiết.
- Với credentials ứng dụng, ưu tiên ACK RRSA/STS, Secret Manager/KMS và external secrets integration phù hợp.
- Tránh in `helm template --debug`/`helm get manifest` vào public CI artifacts; bảo vệ output/redact.
- Dùng ACR enterprise/policy đã được duyệt; scan image và pin digest.
- Không dùng `--insecure-skip-tls-verify` hoặc kubeconfig thiếu xác thực TLS.

### 20.3. Supply-chain và ownership

Một chart từ kho công cộng có thể tạo ServiceAccount quyền cao, ClusterRole, hooks chạy command tùy ý hoặc CRD mới. Trước deploy:

1. Pin chart version và kiểm provenance/signature nếu có.
2. Đọc templates và hooks, đặc biệt RBAC/Secrets/Jobs/PVC.
3. Hạn chế các chart không rõ nguồn trong namespace có dữ liệu nhạy cảm.
4. Với ACK Marketplace, xem chart/release version, cấu hình dependencies và lộ trình patch.
5. Đừng dùng `--take-ownership` cho resource do controller khác quản lý nếu không có migration plan.

## 21. Giám sát và kiểm soát chi phí khi rollout

| Metric/trạng thái | Nơi xem | Cảnh báo |
|---|---|---|
| Helm release status/history | Helm CLI, ACK Applications → Helm | Failed/pending operation |
| Deployment available/desired | Kubernetes API/Prometheus | Available ít hơn desired lâu hơn ngưỡng |
| Pod restart/crash/OOM | kube-state-metrics/Events/SLS | Restart tăng nhanh, OOMKilled |
| ImagePullBackOff | Pod events/ACR | Không kéo được image mới |
| Startup/readiness probe failures | Kubelet events, metrics/logs | Rollout stall |
| ALB healthy backends | ALB console/CloudMonitor | Healthy targets ít hoặc chuyển đổi chậm |
| HTTP 5xx và p95/p99 latency | ALB logs/APM/SLS/metrics | Vượt error budget sau deploy |
| RDS connection pool/SQL errors | APM/RDS monitoring | Schema incompatibility/connection saturation |
| Cluster Autoscaler pending nodes | ACK/node pool/CloudMonitor | Thiếu CPU/RAM cho maxSurge |
| Helm hook Jobs | Job logs/events | Hook fail, retry, deadline |
| Release audit | ActionTrail/K8s audit/CI | Thay đổi trái phép, deployment drift |

### 21.1. Chi phí bất ngờ trong rollout

`maxSurge: 1` làm tăng Pod nhất thời; nếu thiếu node, Cluster Autoscaler có thể tạo thêm ECS, phát sinh phí compute/disk/network. Với canary/BlueGreen, hai phiên bản chạy song song lâu hơn sẽ tốn tài nguyên. Các phần khác:

- ACR image storage, scan, cross-region pull và network egress.
- ALB, listener, lưu lượng và logs.
- SLS/Prometheus/APM retention hoặc request volumes.
- RDS testing/migration/snapshot và backup trước deploy.
- HPA tăng replicas do regression gây CPU cao, khiến hóa đơn tăng.
- PVC/OSS assets và Job hooks chưa được xóa theo lifecycle.

Đặt budgets/quotas cho staging, cleanup sau lab, cảnh báo số node/Pod bất thường. Không tối ưu chi phí bằng cách đặt `maxSurge: 0` hoặc `maxUnavailable` quá lớn khi SLA không cho phép; cân nhắc tài nguyên đệm so với downtime.

## 22. Lab A — Triển khai Helm thành công trên ACK staging

**Mục tiêu:** tạo một release khỏe, ghi lịch sử/Pod revision và quan sát đường đi qua Service/ALB.

### 22.1. Điều kiện

- ACK cluster và namespace **lab/staging** đã được phê duyệt.
- Helm 3 hoặc 4; ghi `helm version` vào biên bản.
- Kubeconfig đúng context, RBAC đủ trong namespace, không dùng root AccessKey.
- ACR image Spring Boot **có Actuator readiness/liveness** và pinned digest.
- Chart `course-api` theo mục 6 (do học viên tạo trong workspace riêng của họ), không cần database thật chứa dữ liệu khách hàng.
- Node có đủ chỗ cho ít nhất 3 replicas và thêm 1 Pod surge nếu sẽ upgrade.
- Service/Ingress/ALB đã cấu hình hợp lệ nếu muốn kiểm từ Internet; nếu chưa, kiểm nội bộ Service là đủ.

### 22.2. Trình tự

1. Ghi context, cluster ID, Region, namespace, Helm version.
2. Đọc `Chart.yaml`/`values.yaml`, thay image repository/digest và xác minh pull credential.
3. `helm lint` và `helm template`, xem Deployment selector/Service labels/probes.
4. Cài `helm install course-api ./course-api -n courses --wait --timeout 6m`.
5. Ghi Helm revision/status, Deployment revision, image digest của Pod, Ready/Desired.
6. Dùng `kubectl -n courses rollout status deployment/course-api`.
7. Kiểm endpoint readiness và một API business smoke test.
8. Ghi số ALB healthy targets nếu đã có Ingress; không suy chỉ từ `kubectl get pods`.
9. Chốt thông tin bản **baseline khỏe** để có mốc rollback.

**Tiêu chí PASS:** Helm deployed, Deployment ready, image digest chính xác, API smoke test OK, tài nguyên thuộc đúng namespace.

## 23. Lab B — Cố ý làm rollout lỗi rồi phục hồi

**Mục tiêu:** tạo một lỗi an toàn ở **readiness path** để kiểm hành vi Helm 3/4, Kubernetes và rollback. Chỉ chạy trên **staging/lab** có baseline khỏe; không dùng endpoint production.

### 23.1. Thử lỗi bằng readiness path

Giả sử chart ở mục 6 dùng `.Values.probes.readinessPath` và Pod baseline đang Ready.

Thực hiện upgrade có cấu hình readiness **không tồn tại**:

```bash
# Helm 4: cố ý gây lỗi chỉ trên lab; rollback tự động khi upgrade fail
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --set probes.readinessPath=/lab-broken-readiness \
  --rollback-on-failure --wait --timeout 3m
```

Hoặc nếu đang dùng Helm 3:

```bash
# Helm 3: dùng --atomic thay cho --rollback-on-failure
helm upgrade course-api ./course-api \
  -n courses \
  -f ./course-api/values.yaml \
  --set probes.readinessPath=/lab-broken-readiness \
  --atomic --timeout 3m
```

**Cảnh báo:** thí nghiệm cần image baseline trả `404` tại `/lab-broken-readiness`. Nếu app có fallback trả `200` cho mọi đường, sẽ không tạo được lỗi mong đợi. Không giảm replicas hoặc tắt probes để “ép thành công”.

### 23.2. Quan sát trong lúc rollout

```bash
kubectl -n courses get pods -l app.kubernetes.io/instance=course-api -w

# Trên terminal thứ hai (dừng watch bằng Ctrl+C):
kubectl -n courses describe deployment course-api
kubectl -n courses get events --sort-by=.lastTimestamp
helm history course-api -n courses
```

Trong môi trường `replicas=3, maxSurge=1, maxUnavailable=0`, thường Pod mới 0/1 Ready còn ba Pod cũ vẫn available (trừ khi cluster/ALB/ứng dụng có lỗi khác). Helm chờ/tới timeout, thực hiện rollback nếu flag đã chọn và revision cũ khả dụng.

**Kubernetes Deployment tự nó không rollback vì probe fail**. Bước rollback trong lab đến từ Helm flag hoặc hành động của operator, không phải cơ chế `ProgressDeadlineExceeded` tự động.

### 23.3. Xác minh sau rollback

```bash
helm history course-api -n courses
helm status course-api -n courses
kubectl -n courses rollout status deployment/course-api --timeout=300s
kubectl -n courses get deployment course-api -o yaml
```

Kiểm:

- `probes.readinessPath` của Pod/Deployment đã trở lại đường hợp lệ.
- Image digest và values ứng dụng phù hợp **last known good release**.
- Replicas đủ Ready; ALB healthy backend và API smoke test PASS.
- Release history có ghi upgrade fail/rollback theo phiên bản Helm.
- Không có hook Job, PVC hay resource phụ bị bỏ lại ngoài dự kiến.
- Số phút từ phát hiện đến phục hồi đo được để so với RTO.

### 23.4. Thử rollback thủ công với một upgrade không auto rollback

Chỉ khi có thời gian và quyền lab, thử upgrade không bật flag auto rollback với cấu hình readiness sai. Sau khi Helm timeout, đọc history chọn **revision khỏe cụ thể** và dùng:

```bash
helm history course-api -n courses
# Thay 1 bằng HELM_REVISION thực sự khỏe của môi trường lab
helm rollback course-api 1 -n courses --wait --timeout 6m
```

Không dùng `1` mù quáng ở cluster đang có nhiều revision; mục tiêu của lab là **đọc history rồi chọn đúng**.

### 23.5. Dọn tài nguyên lab

- Gỡ chart/release chỉ khi không còn ai dùng và được phép xóa các tài nguyên đó.
- Kiểm quyền sở hữu PVC, Service/Ingress, ALB và hooks trước cleanup.
- Chỉ xóa namespace lab nếu namespace thật sự dành riêng cho bài thực hành; nếu không, gỡ đúng resource do lab tạo.
- Kiểm ECS node pools autoscale quay lại mức cần thiết, không để cluster lab chạy thừa và phát sinh phí.

## 24. Ma trận kiểm thử và kết quả kỳ vọng

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| T1 | `helm lint` chart hợp lệ | Không phát hiện lỗi lint hiện có |
| T2 | `helm template` values đúng | Manifest có Deployment/Service/SA, labels/selectors trùng |
| T3 | Image digest hợp lệ + probe đúng | Pod Ready, Deployment Available, Helm deployed |
| T4 | Image digest không tồn tại | `ImagePullBackOff`, rollout không hoàn tất |
| T5 | Readiness path trả 404 | Pod Running nhưng NotReady, Deployment stall |
| T6 | Liveness path sai nhưng startup thành công | Container có thể restart nhiều lần, `CrashLoopBackOff` |
| T7 | Requests lớn hơn node capacity, maxSurge cần Pod mới | Pod Pending, Deployment chậm/lỗi |
| T8 | Không có quyền tạo Deployment/Secret | Helm Kubernetes API trả Forbidden |
| T9 | Helm 3 upgrade + `--atomic` fail | Helm cố rollback last successful release |
| T10 | Helm 4 upgrade + `--rollback-on-failure` fail | Helm cố rollback last successful release |
| T11 | Deployment quá `progressDeadlineSeconds` | Condition `ProgressDeadlineExceeded`, không tự rollback từ K8s |
| T12 | `helm history` sau rollback | Có metadata revision mới theo hành vi Helm |
| T13 | Lấy Kubernetes revision đưa vào Helm rollback | Không hợp lệ về ngữ nghĩa, phải chọn Helm revision |
| T14 | `kubectl rollout undo` trên Helm-owned deployment | Chỉ đổi Deployment template, Helm values/history chưa đồng bộ |
| T15 | Migration DB phá vỡ schema v1 rồi Helm rollback | Pods có thể về v1 nhưng business vẫn lỗi |
| T16 | ALB backend chưa healthy dù Pod readiness pass | Có cửa sổ 5xx; dùng readiness gates/draining phù hợp |
| T17 | Hook Job timeout sau khi cập nhật DB | Helm fail nhưng side effect DB có thể còn |
| T18 | Pod image v1 dùng tag bị ghi đè | Rollback có thể pull bytes không như kỳ vọng; pin digest |
| T19 | CI và GitOps cùng quản lý release | Drift/đụng độ; chọn một nguồn chính thức |
| T20 | Không có quota cho surge, Pod Pending | Điều chỉnh capacity/request hoặc rollout strategy có phê duyệt |
| T21 | `helm --wait` pass nhưng API nghiệp vụ lỗi | Smoke/SLO gate fail; cần rollback quyết định riêng |
| T22 | Helm release `pending-upgrade` do job bị ngắt | Điều tra operation, không xóa release Secret bừa |
| T23 | PVC/data migration sau release lỗi | Helm rollback không khôi phục dữ liệu |
| T24 | Lab cleanup chart xong nhưng ALB/PVC còn | Kiểm ownership/lifecycle và chi phí tài nguyên bên ngoài |
| T25 | RBAC giới hạn namespace `courses` | Không thể sửa workload namespace khác |
| T26 | Secrets được in trong Helm dry-run logs | Không đạt tiêu chí bảo mật; phải che/redact và hạn chế log |
| T27 | Auto rollback bị cản bởi lỗi K8s API/quota | Không bảo đảm tự phục hồi; cần incident runbook |
| T28 | Đổi readinessPath hợp lệ rồi upgrade lại | Pods và ALB backends Healthy, smoke PASS |

**Không làm bài test T15/T17/T23 trên production data**. Chỉ dùng database giả hoặc mô phỏng logic failure, không tự ý sửa/xóa bảng thật.

## 25. Bài tập tình huống tổng hợp

**Tình huống:** một hệ thống học trực tuyến chạy Spring Boot `course-api` trên ACK Pro. Ứng dụng sử dụng RDS MySQL ở private endpoint, OSS để lưu tài liệu và ALB Ingress cho HTTPS. Hiện production dùng Helm release revision 6; nhóm vừa chạy nâng cấp chart/image từ v2.3 lên v2.4. Tại phút thứ tư, Helm báo timeout; hai Pod mới không Ready, ba Pod cũ đang nhận traffic. Hệ thống ALB ghi nhận lỗi 503 tăng, đồng thời migration job đã chạy một câu lệnh cập nhật dữ liệu. SLO quy định không quá 5 phút gián đoạn lớn.

### 25.1. Những câu hỏi phải trả lời

1. **Kiểm Helm version:** job chạy Helm 3 hay Helm 4, có flag rollback tự động đúng version không?
2. **Đọc release history:** revision 6 có thực sự khỏe, hay đã có revision 7/8 và release `pending`/`failed`?
3. **Đọc Deployment:** Pod mới fail image pull, CrashLoop, readiness hay Pending? Check events/logs và `ProgressDeadlineExceeded`.
4. **Kiểm ALB:** healthy backend targets và readiness gates; vì sao Pod Ready chưa chắc ALB đã registered?
5. **Kiểm DB:** migration đã ghi/commit gì? v2.3 có tương thích thay đổi đó không? Có backup/PITR và đường reconciliation không?
6. **Ra quyết định:** sửa probe rồi retry hoặc rollback Helm release; tác động lên SLO và dữ liệu?
7. **Thực thi:** ghi change/incident ID, stop pipeline cạnh tranh, chọn đúng release revision khỏe và theo dõi quá trình.
8. **Kiểm hậu rollback:** đúng image digest, API smoke, RDS consistency, ALB error rate, service readiness.
9. **Phòng ngừa:** quality gates, schema expand-contract, deploy staging, readiness gate, ACR digest và RBAC.
10. **Chi phí:** surge Pods, node autoscaler, ACR egress, ALB, SLS logging và dư tài nguyên sau incident.

### 25.2. Mẫu timeline/biên bản

```text
Cluster/Region          : [ACK lab/prod ID đã được phép ghi]
Namespace               : courses
Release name            : course-api
Helm client             : v3.x hoặc v4.x
Chart/app version       : [từ release metadata]
Image digest baseline   : sha256:[approved]
Image digest candidate  : sha256:[approved]
Helm history statuses   : [revision, deployed/failed/superseded/...]
Deployment revision     : [khác Helm revision]
Pod issue               : [ImagePullBackOff / NotReady / ...]
ALB healthy backends    : [trước/trong/sau]
Migration state         : [chưa chạy / applied / compensated]
Rollback/repair decision: [mục tiêu và lý do]
Operation window        : [start/end timestamps UTC]
Observed RTO            : [time-to-healthy]
SLO validation          : [5xx, p95, smoke, RDS]
Cleanup                 : [hooks, pods, node autoscale]
Owner / incident ID     : [chủ sở hữu]
```

**Không ghi kubeconfig, STS tokens, AccessKey, password RDS, Kubernetes Secrets hoặc dữ liệu nhạy cảm của học viên** vào biên bản sự cố.

### 25.3. Câu hỏi tự kiểm tra

1. **Helm chart là gì?** Gói templates/config và metadata triển khai resources Kubernetes.
2. **Helm release revision và Kubernetes Deployment revision có luôn bằng nhau?** Không.
3. **Helm 3 dùng flag nào tự rollback upgrade fail?** `--atomic`.
4. **Helm 4 dùng flag nào thay cho `--atomic`?** `--rollback-on-failure`.
5. **Có `--wait` là chắc chắn API business ổn không?** Không, cần smoke/SLO checks.
6. **Kubernetes có tự rollback khi ProgressDeadlineExceeded không?** Không.
7. **maxSurge=1 với replicas=3 cần điều gì?** Có thể cần capacity cho Pod thứ tư khi rolling.
8. **maxUnavailable=0 có tự bảo đảm zero downtime qua ALB không?** Không; cần backend health/drain/readiness gate.
9. **Khi liveness fail, Pod có bị đưa khỏi Service giống readiness fail không?** Kubelet có thể restart container; hai probe có nhiệm vụ khác nhau.
10. **Helm rollback có phục hồi schema RDS không?** Không.
11. **Lệnh nào xem Helm history?** `helm history RELEASE -n NAMESPACE`.
12. **Lệnh nào xem Kubernetes Deployment revision?** `kubectl rollout history deployment/NAME -n NAMESPACE`.
13. **Có nên chạy `kubectl rollout undo` thường xuyên trên Helm-owned deployment?** Không; dễ tạo drift, không rollback Service/ConfigMap/release.
14. **Image dùng tag mutable có rủi ro gì khi rollback?** Không thể chứng minh cùng tag trả đúng bytes image cũ.
15. **Helm hook Job có luôn tự dọn khi release uninstall/rollback?** Không; cần deletion policy/TTL và đánh giá side effects.
16. **Rollback xảy ra tự động có đồng nghĩa rollback thành công?** Không; Kubernetes API/quota/ownership lỗi vẫn có thể cản.
17. **Tại sao cần Pod startupProbe cho Spring Boot?** Cho ứng dụng thời gian khởi động trước khi áp liveness/readiness thường xuyên.
18. **Pod Running nhưng 0/1 Ready và ALB 503 nên nhìn đâu?** Readiness probe, logs, Service endpoints, controller/backend health.
19. **Khi GitOps còn theo commit lỗi, rollback Helm thủ công sẽ thế nào?** Controller có thể áp lại bản lỗi; cần đổi source of truth.
20. **Đổi Helm rollback version có thay đổi content của OSS object đã ghi không?** Không; phải có backup/versioning/reconciliation riêng.

## 26. Tài liệu chính thức để đối chiếu

Các nguồn dưới đây dùng để xác minh chính sách và cú pháp theo Helm major version, Kubernetes/ACK version và Region:

1. [Helm 4 — helm upgrade](https://helm.sh/docs/helm/helm_upgrade/): `--rollback-on-failure`, `--wait`, `--wait-for-jobs`, `--timeout`, dry-run.
2. [Helm 3 — helm upgrade](https://helm.sh/docs/v3/helm/helm_upgrade/): `--atomic`, `--wait`, `--timeout` và hành vi upgrade.
3. [Helm 4 — helm rollback](https://helm.sh/docs/helm/helm_rollback/): chọn revision, wait strategy, timeout và history.
4. [Helm — helm history](https://helm.sh/docs/helm/helm_history/): release revisions/status và lịch sử.
5. [Helm — Debugging templates](https://helm.sh/docs/chart_template_guide/debugging/): lint, template, dry-run, debug.
6. [Helm — Chart Hooks](https://helm.sh/docs/topics/charts_hooks/): pre/post upgrade/rollback, hook Jobs, deletion policies và giới hạn quản lý.
7. [Kubernetes — Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): `kubectl rollout`, history/undo và stuck rollout.
8. [Kubernetes — Deployment controller](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): `maxSurge`, `maxUnavailable`, `progressDeadlineSeconds`, revision history.
9. [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): startup, liveness, readiness và tác động restart/traffic.
10. [ACK — App Marketplace / Helm](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/app-marketplace): quản lý Helm apps qua ACK console.
11. [ACK — Simplify deployment using Helm](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-helm-to-simplify-application-deployment/): install/update chart trên ACK và CLI.
12. [ACK — Zero-downtime rolling deployments](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): ALB/SLB, readiness, SIGTERM, preStop, drain.
13. [ACK — ALB Ingress readiness gates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-readinessgate-to-check-pod-readiness-before-associating-pods-with-alb-ingresses-during-rolling-updates): giảm rủi ro 5xx giữa kubelet Ready và ALB healthy.
14. [ACK — Pull private images from ACR](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): credential helper, ServiceAccounts và ACR Enterprise Edition.
15. [ACK — Application troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-applications): image pull, workloads và rolling update issues.
16. [ACK — Cluster upgrade risks](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/): **nâng cấp Kubernetes control plane không hỗ trợ rollback** như Helm release; phân biệt phạm vi thao tác.

**Kết luận:** Với ACK, một lần nâng cấp đáng tin cậy cần **chart và image có version → preflight/lint/render → staging → Helm upgrade đúng major version → readiness, ALB và smoke tests → theo dõi SLO → rollback release khi cần, cùng kế hoạch dữ liệu riêng**. Helm rollback là công cụ mạnh cho **Kubernetes release state**, nhưng không tự phục hồi mọi hệ thống mà ứng dụng đã tác động. Điều tra theo đúng tầng và xác minh sau rollback mới là tiêu chuẩn vận hành production an toàn.
