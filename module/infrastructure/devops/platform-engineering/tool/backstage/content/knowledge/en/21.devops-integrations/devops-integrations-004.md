# Sử dụng Kubernetes plugin để quan sát workload liên quan entity

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Catalog cho biết service nào tồn tại, ai sở hữu và phụ thuộc vào hệ thống nào; Kubernetes plugin nối thông tin đó với workload đang chạy trong cluster để service owner quan sát trạng thái triển khai ngay tại trang entity.

Kubernetes plugin được thiết kế theo nhu cầu của service owner. Từ trang Component, developer có thể xem Deployment, ReplicaSet, Pod, Service, Ingress, Job, CronJob và thông tin sức khỏe mà backend thu thập được. Plugin hỗ trợ phát hiện lỗi và drill down tới workload; nó không thay thế Kubernetes Dashboard, kubectl hay hệ thống giám sát chuyên sâu.

Bài học giúp người học:

- Cài đặt Kubernetes frontend và backend plugin.
- Kết nối Backstage tới một hoặc nhiều Kubernetes cluster.
- Chọn cluster locator và service locator phù hợp.
- Liên kết Catalog entity với workload bằng Kubernetes label và annotation.
- Dùng annotation kubernetes-id, namespace, label selector và cluster selector.
- Cấu hình authentication, TLS và RBAC theo nguyên tắc least privilege.
- Phân biệt server-side và client-side authentication.
- Mở rộng khả năng quan sát với custom resources và dashboard links.
- Chẩn đoán khi Kubernetes tab không xuất hiện hoặc không có workload.

## 2. Kubernetes plugin trong kiến trúc Backstage

Tính năng Kubernetes gồm hai plugin phối hợp:

| Thành phần | Package | Trách nhiệm |
| --- | --- | --- |
| Frontend | `@backstage/plugin-kubernetes` | Hiển thị Kubernetes tab và thông tin workload trên trang entity |
| Backend | `@backstage/plugin-kubernetes-backend` | Kết nối Kubernetes API, xác thực, tìm cluster và thu thập object |

Frontend gửi yêu cầu tới backend Kubernetes. Backend dùng **cluster locator** để tìm cluster, **service locator** để xác định cluster phù hợp với entity, rồi truy vấn Kubernetes API theo selector/namespace đã khai báo.

~~~mermaid
flowchart TD
  Catalog["Software Catalog<br/>Component + annotations + relations"]
  Frontend["Kubernetes frontend<br/>Entity Kubernetes tab"]
  Backend["Kubernetes backend"]
  ServiceLocator["Service locator<br/>entity -> cluster(s)"]
  ClusterLocator["Cluster locator<br/>cluster config + auth"]
  K8sAPI["Kubernetes API server"]
  Workloads["Deployments / Pods / Services<br/>Ingress / Jobs / other objects"]
  Catalog --> Frontend --> Backend --> ServiceLocator
  ServiceLocator --> ClusterLocator --> K8sAPI --> Workloads
  Workloads --> Backend --> Frontend
~~~

Hai câu hỏi cần giải quyết độc lập:

1. **Backstage kết nối được cluster nào?** Đây là trách nhiệm của cluster locator.
2. **Entity này chạy trên cluster nào và object nào thuộc về nó?** Đây là trách nhiệm của service locator kết hợp annotation/label selector và quan hệ Catalog.

Kết nối được cluster chưa có nghĩa là mọi entity sẽ tự động tìm thấy workload. Khai báo annotation đúng cũng không đủ nếu backend chưa có network route, credential hoặc quyền RBAC để gọi Kubernetes API.

## 3. Cài đặt frontend và backend

### 3.1. Frontend plugin

Từ thư mục gốc Backstage:

~~~sh
yarn --cwd packages/app add @backstage/plugin-kubernetes
~~~

Với frontend system mới, plugin được tự động phát hiện qua feature discovery và thêm Kubernetes tab vào entity page khi entity có Kubernetes data. Ứng dụng dùng frontend system cũ cần đăng ký route/component theo hướng dẫn của phiên bản đó.

Có thể giới hạn entity hiển thị Kubernetes tab:

~~~yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          filter:
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
~~~

Filter này chỉ kiểm soát entity nào hiển thị extension. Nó không cấp quyền truy cập Kubernetes và không thay thế RBAC ở cluster.

### 3.2. Backend plugin

~~~sh
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Đăng ký trong `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
// Các backend plugin khác
backend.add(import('@backstage/plugin-kubernetes-backend'));
backend.start();
~~~

Frontend và backend đều cần được cài. Nếu chỉ có frontend, tab có thể xuất hiện nhưng không thể lấy dữ liệu từ Kubernetes API.

## 4. Liên kết workload với Catalog entity

Kubernetes plugin không tự suy luận một Deployment thuộc Component nào chỉ từ tên ứng dụng. Cần tạo quy ước liên kết ổn định giữa metadata của Catalog entity và label trên Kubernetes object.

Hai cách chính:

- Dùng annotation `backstage.io/kubernetes-id` trên entity và label cùng tên trên Kubernetes object.
- Dùng annotation `backstage.io/kubernetes-label-selector` để chỉ định Kubernetes label selector query.

Label selector có độ ưu tiên cao hơn annotation/service ID. Nếu khai báo selector, plugin dùng selector đó để tìm object.

### 4.1. Dùng kubernetes-id

Ví dụ entity `payments-api`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý giao dịch thanh toán
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Kubernetes object cần mang label có cùng giá trị:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: payments-api
          image: ghcr.io/acme/payments-api:1.8.0
          ports:
            - containerPort: 8080
~~~

Các object liên quan khác như Service, Ingress, ReplicaSet, Pod, HPA và Job cũng cần label phù hợp. Label phải được áp dụng nhất quán vào object metadata; Pod thường được sinh từ template trong Deployment/StatefulSet/DaemonSet.

### 4.2. Namespace annotation

`backstage.io/kubernetes-namespace` giới hạn namespace mà plugin dùng để tìm workload:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
~~~

Namespace trong annotation là Kubernetes namespace, không phải Catalog namespace. Ví dụ entity có Catalog namespace `commerce` nhưng workload chạy trong namespace `commerce-prod`. Trong môi trường nhiều team, nên khai báo namespace rõ ràng để tránh trùng label và giảm phạm vi tìm kiếm.

### 4.3. Custom label selector

Khi một service có nhiều workload hoặc cần ghép theo nhiều label, khai báo selector:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-label-selector: 'app=payments-api,environment=production'
    backstage.io/kubernetes-namespace: commerce-prod
~~~

Kubernetes resource:

~~~yaml
metadata:
  labels:
    app: payments-api
    environment: production
    component: payment-processing
~~~

Selector dùng cú pháp Kubernetes label selector, tương tự:

~~~sh
kubectl get pods -n commerce-prod --selector='app=payments-api,environment=production'
~~~

Có thể dùng biểu thức `app in (payments-api,payments-worker)`, `environment=production` hoặc `tier!=batch`. Hãy kiểm tra selector bằng kubectl trước khi đưa vào `catalog-info.yaml`.

Khi entity có cả `backstage.io/kubernetes-id` và `backstage.io/kubernetes-label-selector`, selector được ưu tiên. Không giả định plugin kết hợp cả hai điều kiện theo kiểu AND.

### 4.4. Cluster selection annotation

`backstage.io/kubernetes-cluster` chỉ áp dụng khi `serviceLocatorMethod` là `singleTenant`:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-cluster: prod-asia
~~~

Giá trị `prod-asia` phải khớp với `name` của cluster trong cấu hình hoặc cluster supplier. Nếu không khai báo annotation, hành vi mặc định của singleTenant là tìm trên các cluster đã được cấu hình.

## 5. Chọn service locator

`kubernetes.serviceLocatorMethod` quyết định cách xác định cluster mà entity đang chạy:

| Locator | Giả định | Trường hợp phù hợp |
| --- | --- | --- |
| `multiTenant` | Mỗi Component có thể chạy trên tất cả cluster đã khai báo | Service được triển khai trên nhiều vùng/môi trường |
| `singleTenant` | Mỗi Component chạy trên một cluster trong danh sách | Mỗi service gắn với một cluster cụ thể |
| `catalogRelation` | Component chạy trên cluster Resource mà nó có quan hệ phụ thuộc | Cluster được quản lý như entity trong Catalog |

### 5.1. Multi-tenant

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'multiTenant'
~~~

Backend xem tất cả cluster được cung cấp là nơi entity có thể chạy, sau đó tìm object theo selector/namespace trên từng cluster.

### 5.2. Single-tenant

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'singleTenant'
~~~

Mỗi entity được gắn với một cluster thông qua annotation `backstage.io/kubernetes-cluster`. Cách này giới hạn việc tìm kiếm trên cluster cụ thể.

### 5.3. Catalog relation

Với `catalogRelation`, cluster được mô hình hóa thành Resource trong Catalog. Component khai báo `dependsOn` tới Resource tương ứng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: prod-asia
  namespace: commerce
  description: Kubernetes production cluster for Commerce
  annotations:
    kubernetes.io/api-server: 'https://k8s-prod-asia.example.com'
    kubernetes.io/api-server-certificate-authority: '<base64-encoded-PEM-CA-bundle>'
    kubernetes.io/auth-provider: 'oidc'
    kubernetes.io/oidc-token-provider: 'microsoft'
spec:
  type: kubernetes-cluster
  owner: group:platform-engineering
~~~

Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  dependsOn:
    - resource:commerce/prod-asia
~~~

Cluster Resource phải có `spec.type: kubernetes-cluster` và annotation cần thiết để backend kết nối. `dependsOn` dùng entity reference đầy đủ khi Resource không thuộc namespace `default`.

Cluster locator kiểu `catalog` có thể kết hợp quy trình tự động ingest cluster như GKE Entity Provider hoặc AWS EKS cluster processor.

## 6. Cấu hình cluster locator

`kubernetes.clusterLocatorMethods` xác định nơi lấy cluster configuration:

- `config`: đọc danh sách cluster từ `app-config.yaml`.
- `catalog`: đọc Resource loại `kubernetes-cluster` trong Catalog.
- `gke`: khám phá cluster GKE trong Google Cloud project.
- `localKubectlProxy`: dùng tiến trình `kubectl proxy` cục bộ, chỉ dành cho development.
- Custom `KubernetesClustersSupplier`: tích hợp nguồn cluster riêng.

### 6.1. Config locator

Ví dụ development với cluster local:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'multiTenant'
  clusterLocatorMethods:
    - type: 'config'
      clusters:
        - name: minikube
          title: Local Minikube
          url: https://127.0.0.1:8443
          authProvider: 'serviceAccount'
          serviceAccountToken: ${K8S_MINIKUBE_TOKEN}
          caData: ${K8S_MINIKUBE_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
~~~

Đây là cấu hình minh họa. API server URL, CA và token phải lấy từ cluster thật. Trong production, tránh dùng token dài hạn nếu không có quy trình rotation phù hợp; ưu tiên provider/workload identity và RBAC giới hạn.

| Trường | Ý nghĩa |
| --- | --- |
| `name` | Tên duy nhất trong danh sách cluster |
| `title` | Tên thân thiện hiển thị cho người dùng |
| `url` | Base URL của Kubernetes control plane |
| `authProvider` | Chiến lược xác thực tới cluster |
| `caData` | CA certificate bundle dạng base64 PEM |
| `caFile` | Đường dẫn file CA trên máy chạy Backstage |
| `skipTLSVerify` | Bỏ qua xác minh TLS; mặc định `false` |
| `skipMetricsLookup` | Bỏ truy vấn CPU/memory metrics của Pod; mặc định `false` |
| `dashboardUrl` | URL dashboard ngoài, nếu cần |
| `customResources` | CRD bổ sung cần truy vấn cho cluster |

Nếu cấu hình cluster trong `app-config.yaml` thay đổi, backend cần restart để nạp lại danh sách config locator.

### 6.2. Catalog locator

Catalog locator tìm Resource có `spec.type: kubernetes-cluster`. Resource cần có:

- `kubernetes.io/api-server`: URL API server.
- `kubernetes.io/api-server-certificate-authority`: CA bundle PEM được base64.
- `kubernetes.io/auth-provider`: provider dùng để xác thực.

Catalog locator chỉ chuyển annotation `kubernetes.io/*` vào auth metadata; không cho phép lưu `serviceAccountToken` hoặc credential nhạy cảm trên entity.

Catalog-sourced API server URL phải dùng HTTPS và không được trỏ tới địa chỉ private, link-local, loopback hoặc cloud metadata. Đây là biện pháp bảo vệ backend khỏi URL nguy hiểm/SSRF. Cấu hình `dangerouslyAllowClusterUrls` chỉ nên dùng cho host local được tin cậy trong môi trường phát triển; không bật rộng trong production.

### 6.3. GKE locator

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: 'gke'
      projectId: 'commerce-platform'
      region: 'asia-southeast1'
      authProvider: 'googleServiceAccount'
      skipTLSVerify: false
      skipMetricsLookup: false
      exposeDashboard: true
~~~

`region` có thể bỏ để khám phá tất cả region trong project. `authProvider` mặc định dùng Google OAuth token của user đã đăng nhập; `googleServiceAccount` dùng Application Default Credentials của backend. Dùng workload identity/service account runtime khi có thể, tránh commit service account JSON key.

### 6.4. Local kubectl proxy

`localKubectlProxy` giả định có tiến trình `kubectl proxy` chạy trên port mặc định 8001. Phương thức này chỉ dành cho local development, không dùng trong production.

### 6.5. Tiếp tục khi một cluster locator lỗi

~~~yaml
kubernetes:
  clusterLocatorContinueOnError: true
~~~

Mặc định là `false`: một cluster locator lỗi có thể khiến toàn bộ request lấy cluster thất bại. Khi bật `true`, backend log lỗi của locator gặp sự cố và tiếp tục trả cluster từ các locator còn lại. Dùng khi chấp nhận kết quả một phần và có giám sát.

## 7. Authentication: quyền backend hay quyền từng người dùng?

Kubernetes authentication provider của plugin là cơ chế riêng, không đồng nhất với Backstage application auth provider. Có hai nhóm chiến lược.

### 7.1. Server-side providers

Các provider server-side gồm `aws`, `azure`, `googleServiceAccount`, `localKubectlProxy` và `serviceAccount`.

Backend dùng credential của ứng dụng để gọi Kubernetes API. Do đó, mọi người dùng đăng nhập vào Backstage sẽ nhìn thấy cùng phạm vi dữ liệu mà credential backend được phép đọc, kể cả guest user nếu portal cho phép guest.

Mô hình này phù hợp khi dùng identity dịch vụ read-only giới hạn và muốn hiển thị cùng góc nhìn vận hành cho developer. Rủi ro chính: nếu backend service account có quyền rộng, mọi người dùng portal có thể gián tiếp nhìn thấy dữ liệu đó. RBAC của backend identity phải được giới hạn theo chính sách dữ liệu người dùng được phép xem.

### 7.2. Client-side providers

Các provider client-side gồm `aks`, `google` và `oidc`. Mỗi người dùng xác thực với cluster bằng credential của chính họ và chỉ xem được object mà Kubernetes RBAC của họ cho phép. Nếu user chưa được cluster authorize, cluster có thể xuất hiện nhưng không trả resource và có thể báo 401/403.

Mô hình này phù hợp khi developer có danh tính riêng ở AKS/GKE/OIDC hoặc quyền xem workload khác nhau theo user/team/cluster.

| Tiêu chí | Server-side | Client-side |
| --- | --- | --- |
| Credential | Backend service identity | User identity |
| Quyền Kubernetes | Chung cho người dùng portal | Theo user đăng nhập |
| Quản lý secret | Tập trung ở backend | Theo auth flow của từng user |
| Trải nghiệm | Ít bước xác thực cho developer | Có thể cần đăng nhập/ủy quyền với cluster |
| Rủi ro | Backend quyền rộng làm lộ dữ liệu cho nhiều user | Phức tạp hơn về SSO, token và quyền user |

Đừng chọn server-side chỉ vì cấu hình nhanh. Hãy xác định rõ người dùng nào được xem log, ConfigMap, namespace và workload trước khi cấp credential cho backend.

## 8. RBAC tối thiểu cho quan sát workload

Kubernetes backend cần quyền đọc các resource mà plugin truy vấn. Có thể triển khai ClusterRole theo nhóm API để dễ review:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-kubernetes-read-only
rules:
  - apiGroups: ['']
    resources:
      - pods
      - pods/log
      - services
      - configmaps
      - limitranges
      - resourcequotas
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['apps']
    resources:
      - deployments
      - replicasets
      - statefulsets
      - daemonsets
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['batch']
    resources:
      - jobs
      - cronjobs
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['networking.k8s.io']
    resources:
      - ingresses
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['autoscaling']
    resources:
      - horizontalpodautoscalers
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['metrics.k8s.io']
    resources:
      - pods
    verbs: ['get', 'list']
~~~

Bind ClusterRole cho service account:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: backstage-kubernetes-read-only
subjects:
  - kind: ServiceAccount
    name: backstage-kubernetes
    namespace: backstage
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: backstage-kubernetes-read-only
~~~

Nếu không dùng CPU/memory metrics, bỏ rule `metrics.k8s.io` và đặt `skipMetricsLookup: true`. API group và resource thực tế phải khớp với loại object mà plugin và phiên bản cluster đang truy vấn.

Không cấp `create`, `update`, `patch` hoặc `delete` nếu chỉ cần quan sát. Không cấp quyền đọc `secrets` mặc định; Kubernetes plugin chỉ thêm loại này khi được cấu hình rõ, và Secret thường chứa credential nhạy cảm.

Tùy chọn `frontend.podDelete.enabled` có thể hiện thao tác xóa Pod, nhưng mặc định tắt. Chỉ bật nếu tổ chức có quy trình cho phép, người dùng được authorize rõ ràng và RBAC có quyền xóa phù hợp. Với mục tiêu quan sát workload, giữ thao tác xóa tắt.

## 9. Metrics, custom resources và dashboard links

### 9.1. CPU và memory metrics

Plugin có thể truy vấn metrics của Pod nếu cluster cung cấp Metrics API. Backend identity cần quyền đọc `pods` trong API group `metrics.k8s.io`. Nếu Metrics Server/API chưa sẵn sàng hoặc không muốn truy vấn metrics, đặt `skipMetricsLookup: true`.

### 9.2. Custom resources

Plugin có thể được cấu hình để lấy Custom Resource Definition. Ví dụ theo dõi Argo Rollouts:

~~~yaml
kubernetes:
  customResources:
    - group: 'argoproj.io'
      apiVersion: 'v1alpha1'
      plural: 'rollouts'
~~~

Cấu hình theo cluster cũng được hỗ trợ. Cấu hình theo cluster có thể ghi đè `kubernetes.customResources` ở cấp cao hơn. API group, version và plural phải khớp CRD đã cài; identity cũng cần quyền get/list/watch tương ứng.

### 9.3. Dashboard links

Có thể cấu hình dashboard app để tạo link mở object trong giao diện quản trị Kubernetes. Các giá trị được hỗ trợ gồm `aks`, `eks`, `gke`, `headlamp`, `openshift`, `rancher` và `standard`. Không phải mọi formatter đều được triển khai đầy đủ ở mọi phiên bản.

Ví dụ GKE cần `projectId`, `region` và `clusterName` trong `dashboardParameters`; GKE locator có thể tự cung cấp các giá trị khi bật `exposeDashboard`.

Dashboard link là lối đi tới công cụ vận hành khác, không phải bằng chứng rằng người dùng có quyền ở dashboard đó. Quyền của dashboard vẫn do hệ thống đích kiểm soát.

## 10. Proxy và nhiều cluster

Kubernetes backend cung cấp proxy API tại `/api/kubernetes/proxy`. Proxy middleware được cache theo cluster để tránh tạo lại instance ở mỗi request:

~~~yaml
kubernetes:
  proxy:
    middlewareCache:
      maxSize: 100
      ttl:
        milliseconds: 60000
~~~

Mặc định cache có tối đa 100 middleware instance và TTL 60.000 milliseconds. Cluster lấy từ `app-config.yaml` được nạp lúc backend khởi động; thay đổi cấu hình này cần restart backend. Nguồn cluster động như Catalog có thể cập nhật khi supplier trả về detail mới.

Với nhiều cluster, đặt tên duy nhất và dễ nhận biết, ví dụ `dev-asia`, `staging-eu`, `prod-asia`. Chọn locator dựa trên topology triển khai; tránh query mọi cluster nếu mỗi Component chỉ thuộc một cluster.

## 11. Ví dụ end-to-end: Payments API trên production cluster

Giả sử Component `payments-api` chạy trong namespace `commerce-prod` trên cluster `prod-asia`.

### 11.1. Kubernetes Deployment và Service

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    environment: production
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        environment: production
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: payments-api
          image: ghcr.io/acme/payments-api:1.8.0
          ports:
            - name: http
              containerPort: 8080
~~~

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    environment: production
    backstage.io/kubernetes-id: payments-api
spec:
  selector:
    app: payments-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### 11.2. Catalog entity

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý giao dịch thanh toán
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
    backstage.io/kubernetes-cluster: prod-asia
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

### 11.3. Cluster config

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'singleTenant'
  clusterLocatorMethods:
    - type: 'config'
      clusters:
        - name: prod-asia
          title: Commerce Production - Asia
          url: https://k8s-prod-asia.example.com
          authProvider: 'oidc'
          oidcTokenProvider: microsoft
          caData: ${K8S_PROD_ASIA_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: false
~~~

Sau khi cài plugin, cấu hình cluster, cấp quyền và ingest entity:

1. Mở Catalog entity `component:commerce/payments-api`.
2. Kubernetes tab xuất hiện khi plugin tìm thấy Kubernetes data cho entity.
3. Plugin dùng cluster `prod-asia` do `singleTenant` locator xác định.
4. Backend dùng `backstage.io/kubernetes-id` và namespace để tìm resource.
5. Deployment, Service, ReplicaSet và Pod mang label phù hợp được liên kết với Component.
6. Người dùng xem trạng thái workload, lỗi và thông tin drill-down theo dữ liệu mà identity của họ được phép đọc.

## 12. Troubleshooting

### 12.1. Kubernetes tab không xuất hiện

Kiểm tra frontend package, backend package, annotation của entity, entity filter của extension và cluster locator.

### 12.2. Tab xuất hiện nhưng không có resource

- `backstage.io/kubernetes-id` có khớp label trên Kubernetes object không?
- `backstage.io/kubernetes-label-selector` có ghi đè ID selector không?
- Namespace annotation có đúng Kubernetes namespace không?
- Cluster locator/service locator có chọn đúng cluster không?
- Resource có thực sự tồn tại trong cluster không?
- Backend identity có quyền `get`, `list`, `watch` object không?
- API server URL, CA và authentication có hợp lệ không?

### 12.3. Kiểm tra selector bằng kubectl

~~~sh
kubectl get deployments,pods,services -n commerce-prod --selector='app=payments-api,environment=production'
~~~

Nếu lệnh không trả object, sửa label/selector trước khi debug Backstage. Nếu kubectl trả object nhưng plugin không thấy, kiểm tra namespace, cluster locator, RBAC và backend log.

### 12.4. Kiểm tra Kubernetes backend API

Có thể kiểm tra endpoint backend theo route của Kubernetes plugin:

~~~sh
curl --request POST 'http://localhost:7007/api/kubernetes/services/payments-api' \
  --header 'Content-Type: application/json' \
  --data '{
    "entity": {
      "metadata": {
        "name": "payments-api",
        "namespace": "commerce"
      }
    }
  }'
~~~

Đường dẫn/port cần khớp backend URL của ứng dụng. Response thành công có `items`, cluster name, danh sách resource và `errors`. Nếu `items` rỗng, xem lại selector, namespace và cluster locator. Nếu có `errors`, dùng nội dung lỗi để kiểm tra quyền, TLS hoặc authentication.

### 12.5. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| 401 từ Kubernetes API | Token hết hạn hoặc provider chưa được cấu hình | Kiểm tra OIDC/provider và token flow |
| 403 Forbidden | Kubernetes RBAC thiếu quyền | Cấp đúng get/list/watch cho resource cần đọc |
| x509 certificate error | CA bundle sai hoặc API server cert không khớp | Cập nhật caData/caFile; giữ TLS verification bật |
| Cluster không xuất hiện | Cluster locator không tìm thấy hoặc Catalog Resource thiếu annotation | Kiểm tra locator, Resource type và metadata |
| Một locator lỗi làm hỏng toàn bộ cluster list | clusterLocatorContinueOnError mặc định false | Xem xét bật true nếu chấp nhận partial result |
| Tab không có workload | Label không khớp hoặc sai namespace | So sánh Catalog annotation với object labels |
| Workload ở cluster khác không hiện | Sai serviceLocatorMethod hoặc cluster annotation | Kiểm tra multi/single/catalogRelation |
| Metrics CPU/memory không có | Metrics API không bật hoặc thiếu RBAC | Kiểm tra Metrics Server và metrics.k8s.io; hoặc skip metrics |
| GKE cluster không được tìm thấy | Project/region/credential không đúng | Kiểm tra GKE locator và Google credentials |
| Local proxy không kết nối | kubectl proxy không chạy ở port 8001 | Khởi chạy proxy cho local development |
| Cluster Catalog bị bỏ qua | URL không HTTPS hoặc bị chặn vì private/loopback | Dùng locator phù hợp; chỉ allowlist host local trong dev |

## 13. Bài tập thực hành

**Tình huống:** Platform Engineering quản lý hai cluster `staging-asia` và `prod-asia`. Component `payments-api` chạy ở cả hai cluster, còn `batch-reconciler` chỉ chạy ở production. Developer cần xem Deployment, Pod, Service và HPA từ Catalog entity.

**Yêu cầu:**

1. Cài Kubernetes frontend và backend plugin.
2. Cấu hình hai cluster bằng config locator với TLS verification.
3. Chọn multiTenant cho payments-api và giải thích vì sao batch-reconciler có thể cần singleTenant hoặc catalogRelation.
4. Gắn kubernetes-id và namespace vào Catalog entity.
5. Thêm label tương ứng vào Deployment, Pod template, Service và HPA.
6. Tạo một entity dùng custom label selector với environment=production.
7. Cấu hình auth provider phù hợp; phân biệt server-side và client-side access.
8. Tạo ClusterRole/Binding chỉ có quyền đọc resource cần thiết.
9. Bật metrics khi cluster có Metrics API và RBAC phù hợp.
10. Thêm Argo Rollouts custom resource nếu cluster cài CRD.
11. Kiểm tra dữ liệu qua Kubernetes tab và backend API.
12. Tạo tình huống selector sai, thiếu RBAC và CA không hợp lệ để thực hành troubleshooting.

**Tiêu chí hoàn thành:** Mỗi entity chỉ hiển thị workload thuộc service/namespace/cluster đã khai báo; quyền backend hoặc user được giới hạn đúng; TLS verification bật; không lưu credential trong Catalog annotation; người học giải thích được cách tìm nguyên nhân khi không thấy resource.

## 14. Checklist trước production

- [ ] Frontend và backend Kubernetes plugin đã được cài.
- [ ] Cluster locator chỉ kết nối các cluster được phê duyệt.
- [ ] Service locator phản ánh đúng topology triển khai.
- [ ] Entity có kubernetes-id hoặc label selector hợp lệ.
- [ ] Namespace và cluster selector được khai báo đúng khi cần.
- [ ] Kubernetes object có label nhất quán với Catalog entity.
- [ ] dependsOn đúng nếu dùng catalogRelation.
- [ ] API server URL và CA được xác minh.
- [ ] skipTLSVerify giữ false trong production.
- [ ] Credential nằm trong secret manager/workload identity, không nằm trong Catalog annotation.
- [ ] Authentication model phù hợp: quyền chung server-side hay quyền từng user client-side.
- [ ] RBAC chỉ có quyền cần thiết; không cấp write/delete cho mục tiêu quan sát.
- [ ] Không bật Secret object hoặc Pod delete nếu chưa có nhu cầu và policy rõ ràng.
- [ ] Metrics API và quyền metrics được cấu hình khi cần.
- [ ] Custom resource được khai báo đúng group/version/plural và RBAC.
- [ ] Cluster locator lỗi, proxy cache và log được giám sát.
- [ ] Có runbook troubleshooting selector, RBAC, auth và TLS.

## 15. Ghi nhớ

Kubernetes plugin nối **Catalog entity** với workload đang chạy thông qua cluster locator, service locator và Kubernetes label/annotation. `backstage.io/kubernetes-id` là cách liên kết phổ biến; `backstage.io/kubernetes-label-selector` cho phép truy vấn linh hoạt hơn và được ưu tiên khi cả hai cùng tồn tại. Cluster locator xác định backend có thể kết nối cluster nào; service locator quyết định entity cần tìm ở cluster nào. Authentication và RBAC xác định dữ liệu thực sự được đọc: server-side dùng chung quyền của backend, client-side dùng quyền từng user. Với DEVOPS_BACKSTAGE, cấu hình label nhất quán, TLS bật, credential an toàn và RBAC read-only giúp service owner quan sát workload ngay từ Catalog mà vẫn giữ ranh giới bảo mật của Kubernetes.

## Tài liệu tham khảo

- [Backstage — Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)
- [Backstage — Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Backstage — Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage — Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage — Kubernetes Troubleshooting](https://backstage.io/docs/features/kubernetes/troubleshooting/)
- [Backstage — Kubernetes Backend API Reference](https://backstage.io/api/stable/modules/_backstage_plugin-kubernetes-backend.html)
