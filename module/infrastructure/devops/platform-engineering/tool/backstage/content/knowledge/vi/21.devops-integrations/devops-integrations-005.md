# Giới hạn cluster, namespace và dữ liệu Kubernetes được phép truy cập

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách Kubernetes plugin kết nối cluster và tìm tài nguyên của một Catalog entity.
- Phân biệt cluster locator với service locator.
- Chọn singleTenant hoặc catalogRelation để giới hạn cluster mà Component được tra cứu.
- Dùng annotation và label selector để gắn Kubernetes workload với Component.
- Giới hạn namespace bằng Kubernetes RBAC, Role và RoleBinding.
- Chọn server-side hoặc client-side authentication phù hợp với mô hình người dùng.
- Kết hợp Kubernetes Permission Framework với RBAC của cluster.
- Giới hạn object types, custom resources, metrics và quyền truy cập proxy.
- Kiểm tra quyền bằng kubectl auth can-i và thử nghiệm bằng các danh tính khác nhau.

## 1. Vì sao phải giới hạn dữ liệu Kubernetes trong Backstage?

Kubernetes plugin giúp người sở hữu service xem trạng thái Deployment, Pod, Service, Ingress, Job và một số tài nguyên liên quan ngay trên trang Catalog entity. Developer có thể phát hiện Pod lỗi, kiểm tra số replica hoặc xem thông tin vận hành mà không phải chuyển liên tục giữa Backstage và Kubernetes dashboard.

Tuy nhiên, một cluster có thể chứa nhiều workload thuộc các nhóm khác nhau. Nếu Backstage dùng một credential có quyền đọc toàn cluster, mọi người dùng được phép mở trang Kubernetes trong Backstage có thể nhìn thấy dữ liệu mà service account đó đọc được. Dữ liệu này có thể bao gồm tên workload, cấu hình, log hoặc thông tin về môi trường production.

Trong module **DEVOPS_BACKSTAGE**, cần thiết kế phạm vi truy cập theo ba câu hỏi:

1. Backstage được phép kết nối tới những cluster nào?
2. Component nào được tra cứu ở cluster và namespace nào?
3. Danh tính nào được phép đọc loại tài nguyên nào?

Ba câu hỏi này thuộc các lớp cấu hình khác nhau. Cluster locator xác định danh sách cluster; service locator và Catalog metadata liên kết Component với cluster; Kubernetes RBAC cùng Backstage Permission Framework thực thi quyền đọc.

## 2. Kiến trúc truy cập Kubernetes

Kubernetes integration của Backstage có frontend plugin và backend plugin:

- **@backstage/plugin-kubernetes** hiển thị thông tin Kubernetes trên trang entity.
- **@backstage/plugin-kubernetes-backend** kết nối Kubernetes API, lấy tài nguyên và trả dữ liệu cho frontend.

Frontend không cần giữ Kubernetes service account token. Backend tạo Kubernetes client theo cluster locator và auth provider đã cấu hình.

~~~mermaid
flowchart TD
    DEV[Developer] --> UI[Backstage Entity Page]
    UI --> KP[Kubernetes Frontend Plugin]
    KP --> BP[Kubernetes Backend]
    BP --> PERM[Backstage Permission Framework]
    PERM -->|Allowed| LOC[Cluster + Service Locator]
    PERM -->|Denied| NO[403 / Access denied]
    LOC --> AUTH[Kubernetes Auth Provider]
    AUTH --> RBAC[Kubernetes API Server + RBAC]
    RBAC -->|Allowed resources| DATA[Pods, Deployments, Services, Metrics]
    RBAC -->|Forbidden| ERR[Forbidden response]
    DATA --> BP
    ERR --> BP
    BP --> UI
~~~

Backend plugin là nơi giữ credential và thực hiện request tới API server. Kubernetes API server vẫn là nơi quyết định service account hoặc user có được phép get, list, watch tài nguyên hay không. [Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)

## 3. Cài đặt Kubernetes plugin

Trong repository Backstage, cài frontend và backend plugin:

~~~bash
yarn --cwd packages/app add @backstage/plugin-kubernetes
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Đăng ký backend plugin trong packages/backend/src/index.ts:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

// Các plugin backend khác
backend.add(import('@backstage/plugin-kubernetes-backend'));

backend.start();
~~~

Frontend plugin được default feature discovery phát hiện trong ứng dụng Backstage hiện đại. Nó hiển thị tab Kubernetes trên entity page khi entity có Kubernetes data phù hợp. Với frontend system đã tùy biến, cần xác nhận entity content extension của Kubernetes được đăng ký và filter không loại Component cần hiển thị. [Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)

## 4. Phân biệt cluster locator và service locator

Hai cấu hình có tên gần giống nhau nhưng giải quyết hai việc khác nhau:

| Cấu hình | Câu hỏi | Ví dụ |
| --- | --- | --- |
| clusterLocatorMethods | Backstage biết những cluster nào và lấy thông tin kết nối từ đâu? | Cluster staging và production |
| serviceLocatorMethod | Component hiện tại chạy trên cluster nào trong số cluster đã biết? | orders-api chỉ chạy trên cluster production |

### 4.1. Cluster locator

Các cluster locator được hỗ trợ gồm:

- config: đọc danh sách cluster từ app-config.yaml.
- catalog: đọc Catalog Resource có spec.type là kubernetes-cluster.
- gke: tìm cluster trong Google Cloud project.
- localKubectlProxy: dùng kubectl proxy local, chỉ phù hợp phát triển.
- Custom KubernetesClustersSupplier: lấy cluster từ nguồn riêng của tổ chức.

Ví dụ khai báo rõ hai cluster bằng config locator:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          title: Staging Vietnam
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true

        - name: production-vn
          title: Production Vietnam
          url: ${K8S_PRODUCTION_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
          caData: ${K8S_PRODUCTION_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
~~~

name phải duy nhất trong danh sách cluster. url là Kubernetes API server endpoint; caData là CA bundle dạng base64 để xác minh chứng chỉ TLS. skipTLSVerify: false giữ xác minh TLS bật. Không dùng skipTLSVerify: true để xử lý nhanh lỗi chứng chỉ trong production.

Không lưu token thật trong Git hoặc Catalog annotation. Hãy cung cấp credential qua secret manager hoặc biến môi trường được bảo vệ. serviceAccountToken tĩnh cần quy trình rotation; Backstage docs không khuyến nghị cách này cho production nếu không có cơ chế xoay vòng credential hiệu quả. Nếu Backstage chạy trong cluster và dùng in-cluster identity, có thể cấu hình serviceAccount mà không cung cấp token tĩnh.

### 4.2. Catalog cluster locator

Với Catalog locator, cluster được mô tả bằng một Resource:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: production-vn
  description: Kubernetes production cluster in Vietnam
  annotations:
    kubernetes.io/api-server: https://k8s-api.example.com
    kubernetes.io/api-server-certificate-authority: ${BASE64_CA_BUNDLE}
    kubernetes.io/auth-provider: oidc
    kubernetes.io/oidc-token-provider: microsoft
spec:
  type: kubernetes-cluster
  owner: group:default/platform-engineering
~~~

Đăng ký locator:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: catalog
~~~

Catalog locator yêu cầu các annotation API server, CA và auth provider. Không đưa Kubernetes service account token vào Catalog entity: entity có thể được đọc qua Catalog API và token sẽ bị lộ. Catalog locator không hỗ trợ auth strategy serviceAccount từ entity annotations.

Cluster API server URL lấy từ Catalog còn bị kiểm tra an toàn: mặc định phải dùng HTTPS và không trỏ tới private, link-local, loopback hoặc cloud metadata address. Các tùy chọn dangerouslyAllowClusterUrls và dangerouslyAllowSkipTLSVerify chỉ nên được cân nhắc cho môi trường phát triển có kiểm soát, không phải cách mở rộng phạm vi cluster tùy tiện. [Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)

## 5. Chọn service locator để giới hạn cluster cho Component

serviceLocatorMethod quyết định cluster nào được dùng khi backend tìm Kubernetes resources của một entity.

| Service locator | Hành vi | Khi phù hợp |
| --- | --- | --- |
| multiTenant | Giả định mọi Component chạy trên mọi cluster đã cấu hình | Demo hoặc hệ thống mà tất cả service thật sự được triển khai trên mọi cluster |
| singleTenant | Component chạy trên một cluster được chỉ định | Mỗi service có một cluster đích rõ ràng |
| catalogRelation | Component chạy trên các cluster mà entity có quan hệ phụ thuộc | Muốn quản lý cluster qua Catalog Resource và dependsOn |

Không nên chọn multiTenant chỉ vì nó đơn giản. Nếu Backstage kết nối nhiều cluster của nhiều nhóm, cách này khiến plugin thử tra cứu Component trên tất cả cluster và làm tăng phạm vi dữ liệu cần kiểm soát.

### 5.1. Single tenant

Khai báo:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: singleTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
        - name: production-vn
          url: ${K8S_PRODUCTION_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
          caData: ${K8S_PRODUCTION_CA_DATA}
~~~

Component cần chỉ rõ cluster:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-cluster: production-vn
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-id: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

backstage.io/kubernetes-cluster chỉ dùng với singleTenant. Nếu không khai báo annotation này, plugin có thể tra cứu trên tất cả cluster đã cấu hình. Vì vậy, với mô hình cần giới hạn cluster, hãy yêu cầu annotation và kiểm tra Catalog metadata trước khi đưa entity vào portal.

### 5.2. Catalog relation

Với catalogRelation, Component khai báo quan hệ dependsOn tới Resource đại diện cluster:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: production-vn
  annotations:
    kubernetes.io/api-server: https://k8s-api.example.com
    kubernetes.io/api-server-certificate-authority: ${BASE64_CA_BUNDLE}
    kubernetes.io/auth-provider: oidc
    kubernetes.io/oidc-token-provider: microsoft
spec:
  type: kubernetes-cluster
  owner: group:default/platform-engineering
~~~

Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-id: orders-api
    backstage.io/kubernetes-namespace: payments
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
  dependsOn:
    - resource:default/production-vn
~~~

Cấu hình:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: catalogRelation
  clusterLocatorMethods:
    - type: catalog
~~~

Backstage chỉ tra cứu cluster được thể hiện qua quan hệ Catalog. Cách này phù hợp khi Platform team quản lý cluster Resources tập trung, còn nhóm service khai báo dependency trong Catalog. Quan hệ dependsOn cần đúng namespace và entity reference; nếu thiếu relation hoặc Resource không được nhận diện là kubernetes-cluster, Kubernetes tab có thể không trả dữ liệu.

## 6. Giới hạn namespace và ghép workload với entity

Có ba annotation thường dùng:

| Annotation | Tác dụng |
| --- | --- |
| backstage.io/kubernetes-id | Định danh workload liên kết với Catalog entity |
| backstage.io/kubernetes-namespace | Giới hạn truy vấn tài nguyên trong namespace được chỉ định; nếu không khai báo, plugin dùng namespace mặc định |
| backstage.io/kubernetes-label-selector | Dùng Kubernetes label selector để tìm workload liên quan |

Ví dụ:

~~~yaml
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-id: orders-api
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-label-selector: app=orders-api,environment=production
~~~

Các Kubernetes object cần có label tương ứng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: payments
  labels:
    app: orders-api
    environment: production
    backstage.io/kubernetes-id: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        environment: production
        backstage.io/kubernetes-id: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api:1.0.0
~~~

Label selector có độ ưu tiên cao hơn annotation/service ID khi plugin tìm workload. Hãy giữ label nhất quán trên các resource liên quan như Deployment, Pod, Service và Ingress.

**Lưu ý bảo mật:** namespace annotation và label selector là metadata định tuyến truy vấn. Chúng không cấp quyền cho người dùng và cũng không thể vượt qua RBAC của Kubernetes API server. Nếu annotation trỏ tới namespace khác, request vẫn phải bị API server từ chối khi credential không có quyền ở namespace đó.

## 7. Giới hạn quyền đọc bằng Kubernetes RBAC

Backstage docs mô tả RBAC hiện tại của Kubernetes plugin theo hướng read-only cluster-wide, với các quyền get, list, watch trên những object types plugin cần. Đây là cấu hình nền để plugin hoạt động, nhưng nhiều tổ chức cần phạm vi nhỏ hơn.

Kubernetes cho phép tạo một ClusterRole định nghĩa tập quyền dùng chung, sau đó gắn nó bằng RoleBinding riêng trong từng namespace. RoleBinding giới hạn quyền của ClusterRole vào namespace ghi trong metadata của RoleBinding. Không tạo ClusterRoleBinding nếu mục tiêu là giới hạn namespace, vì ClusterRoleBinding cấp quyền trên phạm vi cluster.

### 7.1. Tạo ClusterRole chỉ đọc các loại resource cần thiết

Ví dụ sau cho phép đọc một tập resource namespaced thường dùng. Các API group được liệt kê cụ thể thay vì dùng wildcard:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-kubernetes-reader
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
    verbs: ["get", "list", "watch"]

  - apiGroups: ["apps"]
    resources:
      - deployments
      - replicasets
      - statefulsets
    verbs: ["get", "list", "watch"]

  - apiGroups: ["networking.k8s.io"]
    resources:
      - ingresses
    verbs: ["get", "list", "watch"]

  - apiGroups: ["autoscaling"]
    resources:
      - horizontalpodautoscalers
    verbs: ["get", "list", "watch"]

  - apiGroups: ["batch"]
    resources:
      - jobs
      - cronjobs
    verbs: ["get", "list", "watch"]

~~~

Đây là mẫu minh họa cho phạm vi resource và phù hợp với danh sách objectTypes được thu hẹp ở mục tiếp theo. Hãy điều chỉnh theo object types plugin đang dùng và API group của Kubernetes version thực tế. Nếu giữ danh sách object types mặc định, cần bổ sung quyền đọc các loại resource còn thiếu. Nếu bật metrics lookup, metrics API phải tồn tại và credential cần quyền đọc metrics; nếu đặt skipMetricsLookup: true, không cần rule metrics.k8s.io.

Nếu cần xem Pod logs, cấp quyền riêng cho subresource:

~~~yaml
- apiGroups: [""]
  resources:
    - pods/log
  verbs: ["get"]
~~~

Chỉ thêm quyền đọc configmaps khi thật sự cần. ConfigMap đôi khi chứa cấu hình nhạy cảm hoặc credential bị đặt sai chỗ. Không cấp quyền đọc Kubernetes Secrets chỉ để hiển thị thông tin workload; nếu có use case bắt buộc, cần đánh giá dữ liệu trả về, quyền người dùng và cách redact riêng. Kubernetes plugin chỉ fetch secrets khi được thêm vào objectTypes.

### 7.2. Gắn RoleBinding vào namespace được phép

Giả sử Backstage chạy trong namespace backstage với ServiceAccount backstage-kubernetes-reader. Tạo RoleBinding ở namespace payments:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: backstage-kubernetes-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: backstage-kubernetes-reader
    namespace: backstage
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: backstage-kubernetes-reader
~~~

Nếu Backstage cần đọc thêm namespace orders, tạo một RoleBinding tương tự trong namespace đó. Không tạo RoleBinding ở kube-system, default hoặc namespace khác nếu không có nhu cầu rõ ràng.

ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backstage-kubernetes-reader
  namespace: backstage
automountServiceAccountToken: true
~~~

Với Backstage chạy trong cluster và dùng in-cluster authentication, backend sử dụng identity của Pod/ServiceAccount. Hãy bảo đảm deployment dùng đúng ServiceAccount:

~~~yaml
spec:
  serviceAccountName: backstage-kubernetes-reader
~~~

### 7.3. Kiểm tra RoleBinding có giới hạn đúng không

Kiểm tra ServiceAccount có quyền đọc Pod trong namespace được phép:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments
~~~

Kết quả mong đợi: yes.

Kiểm tra namespace không được cấp quyền:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n finance
~~~

Kết quả mong đợi: no.

Kiểm tra không có quyền cluster-wide:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  --all-namespaces
~~~

Kết quả mong đợi: no, nếu không có ClusterRoleBinding hoặc quyền khác cấp thêm phạm vi rộng hơn. kubectl auth can-i là bước kiểm tra quan trọng trước khi kết nối Backstage.

## 8. Giới hạn loại object và custom resources

RBAC là lớp bảo vệ bắt buộc. Ngoài ra, có thể giảm dữ liệu backend truy vấn bằng objectTypes:

~~~yaml
kubernetes:
  objectTypes:
    - pods
    - services
    - deployments
    - replicasets
    - statefulsets
    - ingresses
~~~

Danh sách trên chỉ lấy những object types cần cho trải nghiệm service owner. objectTypes thay thế danh sách mặc định, vì vậy hãy kiểm tra giao diện sau khi thay đổi để bảo đảm vẫn có dữ liệu cần thiết.

Nếu dùng custom resources, khai báo group, API version và plural:

~~~yaml
kubernetes:
  customResources:
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: rollouts
~~~

Có thể override customResources ở cấp cluster khi mỗi cluster hỗ trợ CRD khác nhau. RBAC cũng phải có quyền đọc đúng custom resource trong namespace cần thiết; khai báo custom resource không tự cấp quyền.

### 8.1. objectTypes không phải security boundary

objectTypes chỉ điều khiển loại resource mà plugin cố gắng lấy. Một client khác hoặc endpoint proxy vẫn có thể gọi Kubernetes API nếu credential được cấp quyền. Vì vậy:

- Dùng objectTypes để giảm dữ liệu và tải truy vấn.
- Dùng Kubernetes RBAC để giới hạn quyền thực tế.
- Dùng Backstage Permission Framework để kiểm soát người được gọi backend endpoints.
- Không đưa Secrets vào danh sách chỉ để thử giao diện.

## 9. Chọn server-side hay client-side authentication

Kubernetes plugin có các auth provider riêng; chúng không đồng nhất với Auth provider dùng để đăng nhập Backstage.

| Nhóm provider | Provider thường gặp | Hành vi |
| --- | --- | --- |
| Server-side | serviceAccount, aws, azure, googleServiceAccount, localKubectlProxy | Backstage backend xác thực với cluster; người dùng Backstage chia sẻ quyền của backend identity |
| Client-side | oidc, google, aks | Người dùng xác thực với cluster bằng credential của chính họ; Kubernetes RBAC áp dụng theo user |

### 9.1. Server-side authentication

Với server-side provider, backend gọi Kubernetes API bằng service credential. Tài liệu Backstage lưu ý mọi người dùng đăng nhập vào Backstage, kể cả guest user nếu được bật, có thể được cấp cùng mức truy cập Kubernetes của provider đó.

Mô hình này phù hợp khi tổ chức muốn cung cấp một góc nhìn read-only thống nhất cho service owners. Khi đó, ServiceAccount của Backstage phải có quyền rất hẹp và Backstage Permission Framework phải giới hạn ai được gọi các endpoint Kubernetes.

Ví dụ:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
          skipTLSVerify: false
~~~

Token tĩnh cần được bảo vệ và rotation. Với production, ưu tiên workload identity, cloud identity hoặc cơ chế cấp credential ngắn hạn mà môi trường hỗ trợ. Không đưa token vào Catalog entity hay frontend configuration.

### 9.2. Client-side authentication

Với OIDC, Google hoặc AKS provider được hỗ trợ, mỗi người dùng xác thực với cluster bằng credential của họ. Kubernetes API server áp dụng RBAC của user đó. Nếu Backstage biết cluster nhưng user không có quyền, cluster có thể vẫn xuất hiện trong danh sách nhưng resource request trả lỗi 401 hoặc 403.

Mô hình này phù hợp khi quyền truy cập Kubernetes vốn đã được quản lý theo cá nhân hoặc nhóm trong IdP/cloud provider. Hãy kiểm tra yêu cầu OIDC của cluster và cấu hình Backstage auth provider tương ứng. Không phải Kubernetes provider nào cũng hỗ trợ client-side authentication.

### 9.3. Chọn mô hình theo yêu cầu

| Nhu cầu | Hướng thiết kế |
| --- | --- |
| Mọi service owner chỉ cần xem dữ liệu read-only của một tập namespace | Server-side identity với RoleBinding hẹp và Backstage endpoint permissions |
| Mỗi developer có quyền Kubernetes khác nhau | Client-side OIDC/Google/AKS và Kubernetes RBAC theo user |
| Cluster staging và production có mức nhạy cảm khác nhau | Credential/ServiceAccount tách biệt theo cluster |
| Một nhóm Platform quản lý nhiều cluster qua Catalog | Catalog cluster locator + catalogRelation |

Không dùng một service account toàn quyền cho nhiều cluster nếu các cluster thuộc các boundary tin cậy khác nhau. Tách credential giúp giới hạn ảnh hưởng khi một token bị lộ.

## 10. Bảo vệ Backstage API bằng Permission Framework

Kubernetes plugin tích hợp với Backstage Permission Framework. Các permission hiện có:

| Permission | Endpoint | Mục đích |
| --- | --- | --- |
| kubernetes.clusters.read | /clusters | Đọc thông tin cluster |
| kubernetes.resources.read | /services/:serviceId và /resources | Đọc tài nguyên Kubernetes |
| kubernetes.proxy | /proxy | Gửi request tùy ý tới Kubernetes REST API thông qua proxy |

Cần bật Permission Framework và viết Permission Policy để kiểm soát những permission này. kubernetes.clusters.read và kubernetes.resources.read giúp giới hạn endpoint ở cấp Backstage. Kubernetes RBAC vẫn là lớp quyết định credential được dùng ở backend có thể đọc resource nào.

### 10.1. Từ chối proxy nếu không có use case rõ ràng

Proxy có thể gửi request REST tùy ý tới Kubernetes API. Nó không chỉ đọc dữ liệu mà còn có thể gọi API mutation nếu credential có quyền tương ứng. Với portal chỉ hiển thị thông tin service, nên từ chối kubernetes.proxy mặc định.

Ví dụ nhánh policy:

~~~ts
import {
  AuthorizeResult,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
} from '@backstage/plugin-permission-node';

export class KubernetesPermissionPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
  ): Promise<PolicyDecision> {
    if (request.permission.name === 'kubernetes.proxy') {
      return { result: AuthorizeResult.DENY };
    }

    // Áp dụng quy tắc theo nhóm cho các permission Kubernetes còn lại.
    // Không mặc định ALLOW mọi permission khác trong policy production.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

Ví dụ này deny proxy và dùng deny làm fallback để minh họa nguyên tắc deny-by-default. Policy thực tế cần thêm logic allow cho nhóm được phép đọc kubernetes.clusters.read và kubernetes.resources.read, đồng thời giữ nguyên quy tắc của các plugin khác.

Nếu thật sự cần proxy cho một plugin nội bộ, hãy chỉ cấp cho nhóm người dùng cụ thể, giới hạn credential Kubernetes ở read-only và kiểm tra audit logs. Không coi việc frontend không có nút proxy là đủ bảo vệ endpoint.

### 10.2. Permission không thay thế Kubernetes RBAC

Backstage Permission Policy quyết định user nào được gọi endpoint của plugin. Kubernetes RBAC quyết định backend identity hoặc user identity được phép đọc object nào. Cần cả hai lớp:

- Nếu Backstage cho phép nhưng Kubernetes RBAC từ chối, API server trả Forbidden.
- Nếu Kubernetes ServiceAccount có quyền rộng nhưng Backstage Permission Policy từ chối, request phải bị chặn trước khi truy cập cluster.
- Nếu cả hai lớp cho phép, plugin mới trả dữ liệu cho frontend.

## 11. Kiểm soát thao tác thay đổi và dữ liệu nhạy cảm

Kubernetes plugin mặc định hướng tới quan sát service. Nếu bật chức năng xóa Pod trong frontend:

~~~yaml
kubernetes:
  frontend:
    podDelete:
      enabled: false
~~~

Giữ enabled: false nếu không có nhu cầu cho phép restart Pod từ Backstage. Nếu bật, phải đánh giá permission của user, Kubernetes RBAC delete trên Pods và quy trình audit. Ẩn nút ở frontend không thể thay thế việc từ chối delete ở API server.

Các dữ liệu cần được xem xét riêng:

- Pod logs có thể chứa request payload, email, token hoặc dữ liệu cá nhân.
- ConfigMaps có thể chứa cấu hình nhạy cảm dù không nên dùng để lưu secret.
- Secrets chứa credential; không thêm vào objectTypes nếu không có yêu cầu và kiểm soát rõ ràng.
- Metrics có thể tiết lộ tải và quy mô hệ thống; chỉ truy vấn nếu cần.
- Custom resources có thể chứa thông tin cấu hình triển khai, policy hoặc trạng thái vận hành.

skipMetricsLookup: true ngăn plugin thực hiện metrics lookup cho Pod và có thể giảm quyền cần thiết. Hãy chọn dữ liệu dựa trên nhu cầu thực của service owner.

## 12. Kiểm tra cấu hình trước khi đưa vào production

Một access matrix giúp xác nhận ranh giới giữa cluster, namespace, identity và resource:

| Danh tính | Cluster | Namespace | Kết quả mong đợi |
| --- | --- | --- | --- |
| Backstage reader service account | staging-vn | payments | Được đọc resource đã cho phép |
| Backstage reader service account | staging-vn | finance | Bị từ chối |
| Backstage reader service account | production-vn | payments | Chỉ được đọc nếu có RoleBinding riêng |
| Developer dùng client-side OIDC | production-vn | payments | Theo Kubernetes RBAC của chính developer |
| Developer không có Backstage permission | Cluster bất kỳ | Namespace bất kỳ | Backend từ chối endpoint |
| User không được phép gọi proxy | Cluster bất kỳ | Namespace bất kỳ | kubernetes.proxy bị DENY |

Các lệnh kiểm tra nên chạy bằng credential quản trị cluster trong giai đoạn cấu hình:

~~~bash
kubectl auth can-i get deployments \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n finance

kubectl auth can-i delete pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  --all-namespaces
~~~

Kết quả mong đợi lần lượt là yes, no, no, no trong ví dụ RoleBinding chỉ cấp quyền read ở namespace payments.

Sau đó kiểm tra bằng Backstage:

1. Đăng nhập bằng user thuộc nhóm được phép đọc Kubernetes.
2. Mở Component có annotation và cluster relation hợp lệ.
3. Xác nhận Kubernetes tab chỉ hiển thị resource của cluster/namespace mong muốn.
4. Đăng nhập bằng user không có permission và kiểm tra API bị từ chối.
5. Thử gọi proxy endpoint nếu có; xác nhận 403 khi policy deny.
6. Thay namespace annotation sang namespace không được phép; xác nhận API server vẫn trả Forbidden.
7. Kiểm tra log backend và Kubernetes audit log để biết request nào bị từ chối.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Kubernetes tab không xuất hiện | Frontend plugin chưa cài hoặc entity không có dữ liệu liên kết | Kiểm tra plugin và annotations |
| Tab có nhưng không có resource | kubernetes-id, namespace hoặc label selector không khớp | So sánh Catalog metadata với labels trên Kubernetes objects |
| Component hiện trên mọi cluster | Đang dùng multiTenant | Chuyển sang singleTenant hoặc catalogRelation |
| Component không tìm thấy cluster | Thiếu backstage.io/kubernetes-cluster hoặc dependsOn | Kiểm tra service locator và Resource relation |
| Namespace khác vẫn đọc được | RoleBinding/ClusterRoleBinding cấp phạm vi rộng | Kiểm tra bindings, xóa ClusterRoleBinding không cần thiết |
| API trả 401 | Credential hết hạn hoặc user chưa xác thực | Kiểm tra auth provider và token rotation |
| API trả 403 | RBAC hoặc Backstage Permission Policy từ chối | Kiểm tra kubectl auth can-i và permission backend |
| Cluster không kết nối được | Sai API server URL, CA hoặc TLS | Kiểm tra endpoint, caData, chứng chỉ và network |
| Resource ConfigMap/Secret xuất hiện ngoài dự kiến | objectTypes hoặc RBAC quá rộng | Bỏ loại object không cần và thu hẹp RBAC |
| Metrics không hiển thị | Metrics API không được cài hoặc thiếu quyền | Kiểm tra metrics-server và quyền metrics.k8s.io |
| Proxy cho phép thao tác không mong muốn | kubernetes.proxy đang được ALLOW hoặc credential có quyền mutation | Deny proxy hoặc giới hạn policy và RBAC |
| Local hoạt động nhưng production lỗi | Dùng localKubectlProxy hoặc kubeconfig local | Dùng cluster locator và auth provider phù hợp production |

## 14. Quy trình triển khai giới hạn truy cập

Thực hiện theo trình tự:

1. **Phân loại cluster:** xác định cluster staging, production và boundary tin cậy của từng cluster.
2. **Chọn locator:** dùng config, catalog hoặc GKE locator theo cách quản lý cluster của tổ chức.
3. **Chọn service locator:** ưu tiên singleTenant hoặc catalogRelation khi Component không chạy trên mọi cluster.
4. **Chuẩn hóa Catalog metadata:** yêu cầu cluster, namespace và workload annotations chính xác.
5. **Tạo ServiceAccount riêng:** không dùng credential của cluster administrator.
6. **Tạo RBAC hẹp:** chỉ cấp verbs read cần thiết và bind vào các namespace được phép.
7. **Chọn auth model:** dùng server-side identity có phạm vi hẹp hoặc client-side identity khi cần quyền theo từng người.
8. **Cấu hình object types:** chỉ lấy loại tài nguyên cần hiển thị; tránh Secrets và metrics nếu không cần.
9. **Bật Permission Framework:** cho phép đúng nhóm gọi clusters.read và resources.read; deny proxy nếu không cần.
10. **Kiểm thử access matrix:** xác nhận cả request hợp lệ lẫn request phải bị từ chối.
11. **Theo dõi audit:** kiểm tra Backstage logs và Kubernetes audit logs sau khi triển khai.
12. **Rà soát định kỳ:** kiểm tra RoleBindings, service account tokens, Catalog annotations và cluster list khi tổ chức thay đổi.

## 15. Bài tập thực hành

### Bài tập A — Giới hạn một Component vào một cluster

Tổ chức có hai cluster staging-vn và production-vn. Component orders-api chỉ chạy trên production.

Yêu cầu:

1. Cấu hình hai cluster bằng clusterLocatorMethods.
2. Chọn singleTenant và khai báo backstage.io/kubernetes-cluster.
3. Giải thích điều gì xảy ra nếu annotation cluster bị thiếu.
4. Đề xuất cách kiểm tra Component không bị truy vấn trên staging.

### Bài tập B — Giới hạn namespace bằng RBAC

Backstage chạy trong namespace backstage; service chỉ được xem tài nguyên trong namespace payments.

Yêu cầu:

1. Tạo ServiceAccount backstage-kubernetes-reader.
2. Tạo ClusterRole chỉ đọc Pods, Services và Deployments.
3. Tạo RoleBinding trong payments.
4. Chứng minh ServiceAccount không thể list Pods ở finance hoặc trên tất cả namespace.

### Bài tập C — Phân biệt annotation và quyền thực tế

Một Component có backstage.io/kubernetes-namespace: finance nhưng service account chỉ có RoleBinding ở payments.

Yêu cầu:

1. Dự đoán kết quả Kubernetes API.
2. Giải thích vì sao annotation không cấp quyền.
3. Nêu cách xác minh bằng kubectl auth can-i.
4. Đề xuất cách xử lý Catalog metadata sai namespace.

### Bài tập D — Chọn server-side hay client-side authentication

Một nhóm Platform muốn mọi service owner xem read-only dữ liệu staging, nhưng production chỉ được xem bởi người có quyền Kubernetes riêng.

Yêu cầu:

1. Chọn auth provider cho staging và production.
2. Phân biệt quyền của server-side provider với client-side OIDC.
3. Đề xuất cách giới hạn Backstage endpoints bằng Permission Framework.
4. Giải thích vì sao Kubernetes RBAC vẫn cần được giữ ở API server.

### Bài tập E — Đánh giá rủi ro Kubernetes proxy

Một plugin nội bộ muốn dùng /api/kubernetes/proxy để đọc custom resource.

Yêu cầu:

1. Giải thích vì sao proxy có thể gửi request REST tùy ý.
2. Viết policy từ chối kubernetes.proxy với người dùng thông thường.
3. Đề xuất cách giới hạn nhóm được phép dùng proxy.
4. Xác định verbs và resource scope tối thiểu của credential Kubernetes.

## 16. Ghi nhớ

Cluster locator xác định Backstage có thể kết nối cluster nào; service locator xác định Component cần tra cứu ở cluster nào. Annotation backstage.io/kubernetes-namespace, backstage.io/kubernetes-id và label selector giúp tìm đúng workload, nhưng Kubernetes RBAC mới quyết định credential được phép đọc namespace và object nào.

Với server-side authentication, mọi người dùng được cấp cùng phạm vi của backend identity, vì vậy cần RoleBinding hẹp và Backstage Permission Framework. Với client-side OIDC/Google/AKS, Kubernetes RBAC có thể áp dụng theo từng người dùng. Hãy giới hạn object types, tránh Secrets, kiểm soát proxy và kiểm tra cả request được phép lẫn request phải bị từ chối trước khi đưa tích hợp vào production.

## Tài liệu chính thức để đối chiếu

- [Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)
- [Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Kubernetes Permissions](https://backstage.io/docs/features/kubernetes/permissions/)
- [Kubernetes Backend Proxy Endpoint](https://backstage.io/docs/features/kubernetes/proxy/)
- [Kubernetes Troubleshooting](https://backstage.io/docs/features/kubernetes/troubleshooting/)
- [Backstage Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
