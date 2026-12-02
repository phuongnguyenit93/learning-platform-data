# Thiết kế annotation ánh xạ entity với tài nguyên ở công cụ ngoài

## 1. Vì sao cần annotation mapping?

Trong module **DEVOPS_BACKSTAGE**, Software Catalog giữ inventory về Component, API, Resource, System và owner. Tuy nhiên, vòng đời vận hành của một service còn diễn ra ở nhiều công cụ khác: mã nguồn trong GitHub, pipeline trong Jenkins hoặc CircleCI, workload trong Kubernetes, chất lượng mã trong SonarQube, lỗi runtime trong Sentry và quy trình release trong các hệ thống CI/CD.

Người dùng không nên phải tự tìm từng tài nguyên bằng cách đoán tên repository, job hoặc project. Backstage cho phép gắn metadata tham chiếu tài nguyên ngoài vào entity thông qua **annotations**. Plugin tương ứng đọc annotation để biết nên truy vấn hoặc hiển thị dữ liệu nào trên trang entity.

Ví dụ:

- Component `payment-service` ánh xạ tới repository `acme/payment-service`.
- Component đó ánh xạ tới Jenkins job `payments/main`.
- Kubernetes plugin tìm Deployment và Pod có label khớp với entity.
- SonarQube plugin lấy quality metrics từ project key của service.
- Sentry plugin hiển thị issue thuộc project của service.

Annotation là một hợp đồng ánh xạ giữa Catalog entity và tài nguyên ngoài. Nó giúp plugin tìm đúng resource; bản thân annotation không cài plugin, không kết nối API, không cấp credential và không bảo đảm tài nguyên ngoài tồn tại.

Bài học này hướng dẫn cách thiết kế annotation nhất quán, chọn đúng well-known annotation, cấu hình plugin/integration, kiểm tra quan hệ giữa entity và tài nguyên, mở rộng annotation nội bộ, quản lý thay đổi và xử lý lỗi ánh xạ trong DEVOPS_BACKSTAGE.

## 2. Annotation trong Catalog entity

Annotation là metadata dạng key-value gắn vào entity trong `metadata.annotations`. Cả key và value đều là string. Annotation thường được dùng để tham chiếu hệ thống ngoài, cung cấp context cho plugin hoặc cho phép automation nhận diện entity.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  description: Backend service xử lý thanh toán
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: payments/main
    sonarqube.org/project-key: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

Các annotation trong ví dụ có ý nghĩa khác nhau:

| Annotation | Plugin/hệ thống có thể dùng | Giá trị |
| --- | --- | --- |
| `github.com/project-slug` | GitHub integrations, GitHub Actions, source links | `acme/payment-service` |
| `jenkins.io/job-full-name` | Jenkins plugin | `payments/main` |
| `sonarqube.org/project-key` | SonarQube plugin | `payment-service` |

Plugin phải được cài đặt và cấu hình tương ứng thì annotation mới tạo ra tính năng trên UI.

### 2.1. Quy tắc đặt key

Annotation key có dạng:

~~~text
<prefix>/<name>
~~~

Trong đó:

- Prefix nếu có phải là domain hợp lệ viết thường.
- Name là chuỗi gồm chữ cái, chữ số, dấu gạch ngang, gạch dưới hoặc dấu chấm theo quy tắc Catalog.
- Name không dài quá 63 ký tự.
- Prefix có giới hạn độ dài theo descriptor format.
- `backstage.io/` là prefix dành riêng cho Backstage core.

Ví dụ key hợp lệ:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: payments/main
    sonarqube.org/project-key: payment-service
    platform.acme.example/deployment-ring: production
~~~

Khi tạo annotation riêng, dùng domain mà tổ chức kiểm soát, chẳng hạn `platform.acme.example/`. Không tự đặt key dưới `backstage.io/` vì prefix đó dành cho annotation do Backstage quản lý.

### 2.2. Quy tắc về value

Value của annotation luôn là string, dù dữ liệu gốc có thể là ID, slug, danh sách hay đường dẫn.

~~~yaml
metadata:
  annotations:
    platform.acme.example/change-window: "Sat 22:00-23:00 UTC"
    platform.acme.example/external-project-id: "001284"
    platform.acme.example/monitoring-scope: "payments,checkout"
~~~

Không viết value dạng YAML array hoặc object:

~~~yaml
# Không phù hợp với annotation value
metadata:
  annotations:
    platform.acme.example/pipelines:
      - build
      - deploy
~~~

Nếu annotation của plugin yêu cầu danh sách trong một chuỗi phân tách bằng dấu phẩy, hãy theo đúng format của plugin đó. Nếu dữ liệu cần cấu trúc phức tạp hoặc có quan hệ nghiệp vụ, cân nhắc entity riêng, relation hoặc custom spec thay vì nhồi JSON vào annotation.

## 3. Annotation, label, relation và link khác nhau thế nào?

Các phần của Catalog descriptor có mục đích khác nhau:

| Cơ chế | Dùng để | Ví dụ |
| --- | --- | --- |
| `metadata.annotations` | Tham chiếu hoặc cung cấp metadata phi định danh cho plugin | `github.com/project-slug` |
| `metadata.labels` | Phân loại, lọc và gắn nhãn entity | `environment: production` |
| `spec.owner` | Khai báo ownership có ngữ nghĩa trong Catalog | `group:default/team-payments` |
| Relations | Mô tả quan hệ có kiểu giữa entity | `dependsOn`, `providesApi` |
| `metadata.links` | Tạo link điều hướng cho người dùng | Dashboard, runbook, website |

Không dùng annotation thay cho relation. Ví dụ, nếu Component phụ thuộc vào Resource hoặc sử dụng API khác, hãy khai báo quan hệ trong spec để Catalog tạo graph. Annotation chỉ nên giữ mã định danh mà plugin cần để truy cập hệ thống ngoài.

Không dùng annotation thay cho link nếu mục đích chỉ là tạo nút điều hướng tới website. Dùng `metadata.links` giúp UI hiểu rõ title/icon và hiển thị liên kết trực tiếp.

## 4. Kiến trúc ánh xạ entity tới công cụ DevOps

Một luồng tích hợp phổ biến:

~~~mermaid
flowchart TD
    YAML["catalog-info.yaml<br/>metadata.annotations"] --> CATALOG["Software Catalog"]
    CATALOG --> ENTITY["Catalog Entity"]
    ENTITY --> PLUGIN["Frontend plugin đọc annotation"]
    PLUGIN --> API["Plugin backend/API"]
    API --> AUTH["Integration config + credentials"]
    AUTH --> TOOL["Git / CI / Kubernetes / Quality / Monitoring"]
    TOOL --> DATA["Repository, pipeline, workload,<br/>quality metrics, incidents"]
    DATA --> UI["Entity page: tabs, cards, status"]
~~~

Các thành phần có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| Catalog descriptor | Lưu entity và external resource identifiers |
| Catalog backend | Ingest, validate và cung cấp entity cho plugin |
| Frontend plugin | Đọc annotation và hiển thị thông tin phù hợp |
| Backend plugin | Gọi API của hệ thống ngoài khi cần |
| Integration config | Khai báo host, instance và thông tin kết nối |
| Credentials | Cấp quyền truy cập hệ thống ngoài ở backend |
| External tool | Nguồn dữ liệu về repository, build, deployment hoặc vận hành |

Annotation giúp định tuyến từ entity tới tài nguyên. Plugin backend dùng cấu hình và credential của mình để lấy dữ liệu. Người dùng không cần và không được đưa token vào `catalog-info.yaml`.

Catalog thường giữ định danh và quan hệ ở mức inventory; trạng thái build, deployment, alert hoặc metric thay đổi liên tục nên được truy vấn từ công cụ chuyên biệt qua plugin. Không nên đồng bộ mọi log/event/metric vào entity metadata. Nếu cần đồng bộ danh sách resource thành các Catalog entity độc lập, hãy dùng Entity Provider; nếu chỉ cần hiển thị trạng thái mới nhất cho một Component, plugin có thể đọc annotation rồi truy vấn API ngoài.

### 4.1. Ba điều kiện để integration hoạt động

1. Entity có annotation đúng format mà plugin mong đợi.
2. Plugin frontend/backend đã được cài và đăng ký, hoặc được bật theo cơ chế feature discovery của app.
3. Backend có integration config, network access và credential cần thiết để truy cập hệ thống ngoài.

Thiếu một trong ba điều kiện, annotation có thể vẫn xuất hiện trong Catalog nhưng tính năng tương ứng không hiển thị hoặc không tải được dữ liệu.

## 5. Thiết kế annotation mapping theo từng công cụ

Không có một key chung để ánh xạ mọi hệ thống. Mỗi plugin quy định annotation key và format value riêng. Hãy sử dụng đúng key mà plugin đọc; annotation tự đặt tên sẽ không tự động được plugin nhận biết.

### 5.1. GitHub repository

Annotation chuẩn:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

Giá trị là slug `owner/repository`, tương ứng với đường dẫn repository trên GitHub hoặc GitHub Enterprise. Ví dụ `acme/payment-service` chỉ ra repository `payment-service` thuộc organization/owner `acme`.

Annotation này có thể được dùng bởi các tính năng GitHub trong Backstage, bao gồm plugin CI/CD hoặc GitHub Actions tùy plugin được cài. Nó cũng giúp plugin xác định repository liên quan tới Component.

Quy tắc:

- Dùng slug của repository, không dùng tên hiển thị tùy ý.
- Kiểm tra owner và repository chính xác.
- Với GitHub Enterprise, bảo đảm integration cấu hình đúng host.
- Backend cần credential có quyền đọc repository/workflow nếu plugin yêu cầu.
- Không nhúng GitHub token vào annotation.

Annotation `github.com/team-slug` dùng để ánh xạ Group entity tới GitHub team:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-payments
  annotations:
    github.com/team-slug: acme/payments
spec:
  type: team
  children: []
~~~

Annotation `github.com/user-login` hoặc `github.com/user-id` có thể liên kết User entity với tài khoản GitHub. `user-id` là global node ID ổn định hơn username có thể đổi; hãy dùng theo đúng mục đích plugin hoặc sign-in resolver.

### 5.2. Jenkins job

Annotation chuẩn:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: payments/main
~~~

Giá trị là đường dẫn job trên Jenkins. Với job nằm trong folder, dùng đường dẫn đầy đủ, ví dụ `payments/main` hoặc `folder-a/folder-b/build-service`.

Nếu có nhiều Jenkins instance, annotation có thể chứa tên instance và job path:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: production:payments/main
~~~

Tên instance phải khớp cấu hình instance trong backend plugin. Không dùng annotation cũ `jenkins.io/github-folder`; well-known annotations hiện hướng dẫn dùng `jenkins.io/job-full-name`.

### 5.3. Kubernetes workload

Annotation thường dùng:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
~~~

`backstage.io/kubernetes-id` là giá trị định danh mà Kubernetes plugin dùng để tìm resource liên quan tới entity. Kubernetes object cần có label tương ứng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: payments
  labels:
    app.kubernetes.io/name: payment-service
    backstage.io/kubernetes-id: payment-service
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: payment-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payment-service
        backstage.io/kubernetes-id: payment-service
    spec:
      containers:
        - name: payment-service
          image: acme/payment-service:1.4.0
~~~

Nếu label trên Deployment/Pod không khớp annotation của Catalog entity, Kubernetes tab có thể không tìm thấy workload.

Có thể dùng `backstage.io/kubernetes-label-selector` để truy vấn theo Kubernetes label selector:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-label-selector: "app=payment-service,environment=production"
~~~

Label selector có mức ưu tiên cao hơn cách tìm theo ID annotation/service ID. Khi dùng selector, các label trong query phải thực sự có trên Kubernetes resources.

`backstage.io/kubernetes-namespace` giới hạn namespace được tra cứu. Nếu bỏ qua, hành vi phụ thuộc service locator/config của Kubernetes plugin và có thể truy vấn trên nhiều namespace/cluster được cấu hình.

Nếu Catalog cũng mô hình hóa cluster thành Resource entity, Component có thể khai báo `dependsOn` để thể hiện phụ thuộc tới cluster:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  dependsOn:
    - resource:default/payments-cluster
~~~

Việc khai báo relation giúp người dùng hiểu service phụ thuộc cluster nào. Annotation vẫn dùng để plugin tìm workload cụ thể.

### 5.4. SonarQube và SonarCloud

Annotation chuẩn:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payment-service
~~~

Giá trị là project key của SonarQube/SonarCloud, không nhất thiết là tên project hiển thị. Lấy project key từ URL hoặc Project Settings của SonarQube.

Nếu backend cấu hình nhiều instance, một số phiên bản plugin/community plugin hỗ trợ prefix instance:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: production/payment-service
~~~

`production` phải khớp tên instance được khai báo trong plugin config. Khi chỉ dùng một instance mặc định, có thể chỉ ghi project key.

Backend cần base URL và API token phù hợp. Token được lưu trong cấu hình secret của backend, không đặt trong annotation hoặc entity metadata.

### 5.5. CircleCI

Annotation:

~~~yaml
metadata:
  annotations:
    circleci.com/project-slug: gh/acme/payment-service
~~~

Giá trị có thể chứa source control manager, organization và project slug, ví dụ `gh/acme/payment-service`. Một số format cho phép bỏ phần SCM prefix, nhưng nên dùng slug đầy đủ để tránh suy luận sai khi có nhiều loại SCM.

Lưu ý quan trọng: nếu cùng entity khai báo cả `github.com/project-slug` và `circleci.com/project-slug`, các tính năng CI/CD có thể cùng nhận diện entity và xung đột hoặc hiển thị nguồn dữ liệu ngoài dự kiến. Hãy chọn CI/CD integration chính cho entity hoặc cấu hình plugin theo cách loại trừ rõ ràng.

### 5.6. Sentry

Annotation:

~~~yaml
metadata:
  annotations:
    sentry.io/project-slug: acme/payment-service
~~~

Giá trị thường là `[organization]/[project-slug]`. Nếu bỏ organization, plugin có thể dùng `sentry.organization` từ cấu hình backend làm giá trị mặc định.

Annotation cho phép Sentry plugin xác định project để lấy issue/error data. Backend vẫn cần Sentry base URL và token có quyền đọc project phù hợp.

### 5.7. Argo CD

Plugin Argo CD của Backstage Community (package frontend `@backstage-community/plugin-argocd`) dùng annotation để ánh xạ entity tới một hoặc nhiều Argo CD Applications. Đây là plugin cộng đồng, không phải tính năng có sẵn của Catalog core. Có hai cách chọn application; chỉ dùng một trong hai cách trên cùng entity:

Chọn một application theo tên:

~~~yaml
metadata:
  annotations:
    argocd/app-name: payment-service
    argocd/project-name: payments
    argocd/app-namespace: argocd
    argocd/instance-name: production-argo
~~~

Hoặc chọn nhiều application theo label selector:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: "app.kubernetes.io/part-of=payment-platform"
    argocd/project-name: payments
    argocd/app-namespace: argocd
    argocd/instance-name: production-argo
~~~

Không khai báo đồng thời argocd/app-name và argocd/app-selector trên cùng entity; plugin sẽ báo lỗi. Dùng selector khi một Component cần hiển thị nhiều Argo CD Applications. Có thể dùng argocd/instance-name để chọn instance; một số phiên bản hỗ trợ danh sách instance phân tách bằng dấu phẩy. Plugin cần được cài đặt, cấu hình Argo CD endpoint/credential và permission phù hợp.

### 5.8. GoCD

Annotation:

~~~yaml
metadata:
  annotations:
    gocd.org/pipelines: payment-build,payment-deploy
~~~

Giá trị là danh sách pipeline name phân tách bằng dấu phẩy. Tên pipeline thường được khai báo trong file cấu hình pipeline của GoCD. Không dùng display name nếu plugin yêu cầu pipeline identifier chính xác.

### 5.9. Rollbar và các công cụ khác

Rollbar dùng:

~~~yaml
metadata:
  annotations:
    rollbar.com/project-slug: acme/payment-service
~~~

Một số well-known annotations khác:

| Hệ thống | Annotation | Ý nghĩa |
| --- | --- | --- |
| Periskop | `periskop.io/service-name` | Project/service name |
| Vault | `vault.io/secrets-path` | Đường dẫn secret của entity trong Vault |
| Code coverage | `backstage.io/code-coverage` | Điều khiển cách plugin tính coverage |
| TechDocs | `backstage.io/techdocs-ref` | Vị trí nguồn TechDocs |

Chỉ thêm annotation khi plugin tương ứng thực sự dùng nó. Ví dụ `vault.io/secrets-path` là đường dẫn tham chiếu tới secret trong Vault; tuyệt đối không đặt secret value vào Catalog.

## 6. Ví dụ tổng hợp catalog-info.yaml

Một Component có thể ánh xạ tới nhiều hệ thống cùng lúc:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: default
  title: Payment Service
  description: Backend xử lý giao dịch thanh toán
  tags:
    - java
    - spring-boot
    - payments
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: production/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    sentry.io/project-slug: acme/payment-service
    platform.acme.example/service-tier: tier-1
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-cluster
~~~

Đây là descriptor minh họa. Chỉ giữ annotation của những plugin đã được cài đặt và cấu hình. Nếu entity không dùng Jenkins hoặc Sentry, bỏ annotation tương ứng để tránh metadata stale.

## 7. Cấu hình integration và plugin

Annotation không thay thế plugin setup. Mỗi integration cần frontend extension/tab hoặc card, backend plugin/API và cấu hình kết nối theo package đang dùng.

### 7.1. GitHub

GitHub integration thường cần khai báo host trong app config:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Token nên được inject qua environment/secret manager và có quyền tối thiểu. Với GitHub Enterprise, khai báo host đúng và dùng credential tương ứng. Plugin GitHub Actions, Pull Requests hoặc repository views có thể có package và yêu cầu backend riêng.

### 7.2. Jenkins

Jenkins plugin cần biết URL instance và credential để đọc job/build data. Cấu hình instance name phải khớp prefix nếu annotation có dạng `instanceName:job-path`.

~~~yaml
jenkins:
  instances:
    - name: production
      baseUrl: https://jenkins.acme.example
      username: ${JENKINS_USERNAME}
      apiKey: ${JENKINS_API_KEY}
~~~

Đây là cấu hình khái quát; schema config cụ thể phụ thuộc phiên bản Jenkins plugin. Hãy kiểm tra README của package đã cài để xác định tên trường, authentication mode và backend module cần đăng ký.

### 7.3. Kubernetes

Kubernetes plugin thường cần frontend package `@backstage/plugin-kubernetes` và backend package `@backstage/plugin-kubernetes-backend`, ngoài ra cần cấu hình cluster:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusters:
    - name: production
      url: https://kubernetes-api.acme.example
      authProvider: serviceAccount
      serviceAccountToken: ${KUBERNETES_SERVICE_ACCOUNT_TOKEN}
      skipTLSVerify: false
~~~

Đây là ví dụ minh họa cấu trúc cấu hình; auth provider và các trường cluster phải theo môi trường triển khai thực tế. Không bật `skipTLSVerify` trong production nếu không có lý do và kiểm soát cụ thể.

Nếu dùng `backstage.io/kubernetes-cluster` với `singleTenant` service locator, giá trị phải khớp cluster name đã cấu hình. Với `multiTenant`, cách chọn cluster được quyết định bởi service locator và các annotation/selector liên quan.

### 7.4. SonarQube

Ví dụ cấu hình instance:

~~~yaml
sonarqube:
  instances:
    - name: production
      baseUrl: https://sonarqube.acme.example
      apiKey: ${SONARQUBE_TOKEN}
~~~

Annotation project key có thể chứa prefix `production/` nếu plugin hỗ trợ chọn instance theo tên. Cấu hình thực tế phụ thuộc phiên bản plugin; kiểm tra README và ví dụ config của package đang cài.

### 7.5. Cấu hình không phải lúc nào cũng giống nhau

Không sao chép nguyên config của một phiên bản plugin vào phiên bản khác. Trước khi đưa integration vào production:

1. Xác định package/plugin và version đang dùng.
2. Đọc config schema hoặc README đúng version.
3. Cài frontend và backend packages cần thiết.
4. Đăng ký backend plugin/module nếu plugin yêu cầu.
5. Đưa credentials vào secret store.
6. Kiểm tra annotation key/value theo tài liệu plugin.
7. Mở entity page và xác minh dữ liệu tải đúng.

## 8. Tạo annotation riêng cho công cụ nội bộ

Nếu tổ chức có hệ thống build, deployment hoặc change management riêng, có thể tạo annotation theo domain do tổ chức kiểm soát.

Ví dụ:

~~~yaml
metadata:
  annotations:
    platform.acme.example/pipeline-id: payments-release
    platform.acme.example/deployment-dashboard: production-payments
    platform.acme.example/change-service-id: CHG-001284
~~~

Tên key nên thể hiện rõ domain và ý nghĩa. Value nên là ID/slug ổn định mà API của hệ thống ngoài hiểu được.

### 8.1. Đọc annotation trong custom frontend plugin

Frontend plugin có thể dùng `useEntity` để lấy entity hiện tại và đọc annotation:

~~~tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export const DeploymentCard = () => {
  const { entity } = useEntity();
  const deploymentId =
    entity.metadata.annotations?.[
      'platform.acme.example/deployment-dashboard'
    ];

  if (!deploymentId) {
    return <p>Entity chưa được liên kết với deployment dashboard.</p>;
  }

  return <DeploymentStatusCard deploymentId={deploymentId} />;
};
~~~

Component `DeploymentStatusCard` là UI của plugin nội bộ. Nếu cần gọi hệ thống ngoài, hãy gọi backend API của plugin thay vì gọi trực tiếp từ trình duyệt với secret.

### 8.2. Thiết kế backend API

Backend plugin nên:

- Nhận entity ref hoặc external resource ID đã xác thực.
- Kiểm tra annotation và format value.
- Dùng credential server-side.
- Kiểm tra quyền của caller trước khi trả dữ liệu.
- Gọi API ngoài qua client có timeout và giới hạn retry.
- Trả response đã chuẩn hóa cho frontend.
- Ghi log có correlation ID nhưng không log token.

Không xem annotation là bằng chứng người dùng được phép truy cập resource. Annotation chỉ cho biết resource nào được liên kết với entity; authorization vẫn phải kiểm tra bằng Backstage permissions và quyền ở hệ thống đích.

## 9. Chọn annotation hay entity provider?

Annotation phù hợp để gắn một entity hiện có với resource ngoài. Khi cần đồng bộ một inventory lớn từ hệ thống ngoài thành Catalog entities, nên cân nhắc Entity Provider hoặc Processor.

| Nhu cầu | Cơ chế phù hợp |
| --- | --- |
| Một Component trỏ tới GitHub repository | Annotation |
| Component trỏ tới Jenkins job | Annotation |
| Component truy vấn Kubernetes workload bằng label | Annotation + Kubernetes labels |
| Đồng bộ tất cả cloud resources thành Resource entities | Entity Provider |
| Đồng bộ danh sách pipeline hoặc project thành entity độc lập | Entity Provider |
| Làm giàu metadata trong quá trình Catalog processing | Processor |
| Hiển thị dashboard riêng dựa trên external ID | Annotation + custom plugin |

Catalog entity model nên giữ những khái niệm quan trọng để hiểu software architecture. Không biến Catalog thành bản sao đầy đủ của mọi bảng, log, deployment event hoặc metrics trong hệ thống ngoài.

## 10. Quản trị annotation mapping

Khi có nhiều team và công cụ, annotation cần được quản trị như một interface contract.

### 10.1. Xác định owner và nguồn dữ liệu

Mỗi annotation quan trọng nên có:

- Owner chịu trách nhiệm cập nhật.
- Hệ thống ngoài là source of truth.
- Format và ví dụ hợp lệ.
- Quy tắc xác minh resource tồn tại.
- Quy trình đổi ID khi resource rename/migrate.
- Chính sách xử lý khi resource bị xóa.

Ví dụ:

| Annotation | Owner | Source of truth | Khi thay đổi |
| --- | --- | --- | --- |
| `github.com/project-slug` | Repository owner | GitHub | Cập nhật sau khi chuyển repository/organization |
| `jenkins.io/job-full-name` | CI owner | Jenkins | Cập nhật sau khi đổi folder/job |
| `sonarqube.org/project-key` | Code quality owner | SonarQube | Cập nhật sau khi đổi project key |
| `backstage.io/kubernetes-id` | Service/platform owner | Kubernetes manifests | Đồng bộ annotation và labels |

### 10.2. Dùng identifier ổn định

Ưu tiên project key, repository slug, resource ID hoặc pipeline ID mà hệ thống ngoài dùng chính thức. Tránh dùng tên hiển thị có thể đổi hoặc tên viết tắt chỉ có ý nghĩa với một cá nhân.

Nếu hệ thống có nhiều instance, cần phân biệt instance trong annotation khi plugin hỗ trợ. Không để cùng một ID có thể trỏ tới hai instance khác nhau.

### 10.3. Tránh annotation stale

Annotation cũ có thể khiến plugin truy vấn tài nguyên không còn tồn tại hoặc hiển thị nhầm dữ liệu:

1. Khi repository/job/project được rename, cập nhật Catalog descriptor cùng pull request.
2. Khi resource bị xóa, xóa annotation tương ứng.
3. Khi chuyển instance, cập nhật prefix và plugin config cùng thời điểm.
4. Khi ngừng plugin, rà soát annotation không còn consumer.
5. Định kỳ kiểm tra các ID không resolve được.

### 10.4. Tự động hóa validation

Có thể kiểm tra annotation trong CI trước khi merge:

- Required annotation có tồn tại với entity type phù hợp.
- Value đúng format slug/ID.
- Không chứa URL/credential tùy ý nếu plugin không yêu cầu.
- Kubernetes ID khớp label trong manifest.
- Jenkins instance prefix thuộc danh sách instance được phép.
- Annotation key không dùng prefix dành riêng `backstage.io/` nếu là custom key.
- Annotation không bị trùng hoặc xung đột với plugin khác.

Ví dụ quy tắc nội bộ:

~~~yaml
metadata:
  annotations:
    platform.acme.example/pipeline-id: payments-release
    platform.acme.example/deployment-dashboard: production-payments
~~~

Có thể dùng JSON Schema/YAML lint hoặc script kiểm tra riêng. Nếu validation cần gọi API ngoài để xác minh resource tồn tại, nên chạy trong pipeline có credential read-only và xử lý rate limit.

## 11. Annotation tự động và annotation do con người quản lý

Không phải mọi annotation đều nên được viết thủ công trong `catalog-info.yaml`.

Một số annotation do Catalog tự thêm trong quá trình processing:

| Annotation | Ý nghĩa | Có nên tự viết? |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Location mà entity được lấy từ đó | Không; Catalog tự thêm |
| `backstage.io/managed-by-origin-location` | Location gốc dẫn tới việc đăng ký entity | Không; Catalog tự thêm |
| `backstage.io/orphan` | Entity không còn location/config giữ nó active | Không; Catalog tự thêm |
| `backstage.io/source-location` | Location tham chiếu source code của entity | Có thể khai báo khi cần |
| `backstage.io/view-url` | URL canonical để xem metadata | Có thể khai báo khi cần |
| `backstage.io/edit-url` | URL để chỉnh sửa file metadata | Có thể khai báo khi cần |

`backstage.io/source-location` hữu ích khi file Catalog được quản lý ở repository khác với source code. Nếu URL trỏ tới folder, nên kết thúc bằng dấu / để relative path resolution hoạt động ổn định.

Không ghi đè annotation do Catalog tự quản lý. Nếu cần thay đổi source/edit links, dùng `source-location`, `view-url` hoặc `edit-url` theo đúng semantics.

## 12. Troubleshooting annotation mapping

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Entity page không có tab/plugin card | Frontend plugin chưa cài hoặc filter không khớp | Kiểm tra plugin registration và entity extension filter |
| Tab hiện nhưng không có dữ liệu | Annotation thiếu/sai hoặc resource không tồn tại | Đối chiếu key/value với plugin docs và external system |
| GitHub repository link sai | Sai owner/repository slug hoặc sai host | So sánh URL repository và integration host |
| Jenkins không tìm thấy job | Thiếu folder path hoặc sai instance prefix | Kiểm tra job-full-name và instance config |
| Kubernetes không tìm thấy workload | Annotation ID không khớp resource label | Kiểm tra Deployment/Pod labels và namespace |
| Kubernetes selector không match | Label selector sai hoặc resource thiếu label | Thử query selector trực tiếp trên cluster |
| SonarQube project không hiện | Dùng display name thay vì project key | Lấy project key từ URL/Project Settings |
| Sentry không có issue | Sai organization/project slug hoặc thiếu quyền API | Kiểm tra annotation và backend token scope |
| CircleCI hiển thị project sai | Project slug sai hoặc SCM prefix không rõ | Dùng slug đầy đủ và kiểm tra plugin config |
| Dữ liệu đến từ instance khác | Annotation thiếu/nhầm instance prefix | Kiểm tra instance name và config |
| Plugin trả 401/403 | Credential hết hạn hoặc thiếu scope | Kiểm tra secret backend và quyền API |
| Plugin trả 404 | External resource đã đổi tên/xóa | Cập nhật annotation hoặc khôi phục resource |
| Catalog entity có annotation nhưng UI không dùng | Plugin không đọc key đó hoặc plugin chưa được cấu hình | Kiểm tra annotation contract của đúng plugin/version |
| Annotation custom không hoạt động | Chưa có custom plugin/backend consumer | Implement consumer đọc key và gọi API |
| Annotation không được lưu như mong đợi | Key/value không hợp lệ hoặc entity bị processor thay đổi | Xem final entity và processing errors |
| Hai plugin cùng dùng CI/CD data | Annotation GitHub/CircleCI cùng kích hoạt feature | Chọn nguồn CI/CD chính hoặc cấu hình filter |

### 12.1. Quy trình điều tra

1. Mở Catalog entity và kiểm tra final metadata.annotations.
2. Xác định plugin đang mong đợi annotation key nào.
3. So sánh value với external resource ID thật.
4. Kiểm tra plugin frontend có được nạp và entity filter có match.
5. Kiểm tra backend plugin, integration host và credential.
6. Đọc backend logs và API response code.
7. Xác minh resource có tồn tại và caller có quyền đọc.
8. Cập nhật annotation trong source of truth rồi refresh Catalog location.

Hãy kiểm tra final entity trong Catalog, không chỉ file YAML trong repository. Processor hoặc provider có thể làm giàu/thay đổi metadata trong quá trình ingest.

## 13. Bảo mật khi ánh xạ hệ thống ngoài

Annotation là metadata có thể được hiển thị trong Catalog UI và đọc bởi plugin. Vì vậy:

- Không lưu API key, password, bearer token, cookie hoặc private key trong annotation.
- Không dùng annotation làm nơi lưu secret reference nếu plugin không được thiết kế để xử lý reference đó an toàn.
- Dùng backend credential store/secret manager cho token.
- Chỉ cấp read scope cần thiết cho plugin hiển thị dữ liệu.
- Kiểm tra quyền truy cập ở backend và hệ thống đích.
- Không tin external ID do người dùng tùy ý nhập; validate format và allowlist instance.
- Nếu plugin fetch URL từ annotation, kiểm tra host allowlist để tránh SSRF.
- Tránh trả dữ liệu nhạy cảm từ backend plugin tới mọi người xem được entity.
- Không dùng annotation để vượt qua permission policy.

Ví dụ không an toàn:

~~~yaml
metadata:
  annotations:
    platform.acme.example/jenkins-token: ghp_example_secret
    platform.acme.example/deploy-url: https://internal.example/run?token=secret
~~~

Thay vào đó, chỉ lưu resource identifier:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: production:payments/main
~~~

Token được lưu ở backend secret config và plugin sử dụng token theo quyền đã cấp.

## 14. Quy trình đề xuất cho DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Service owner tạo/cập nhật catalog-info.yaml"] --> B["Chọn annotation contract"]
    B --> C["CI kiểm tra key/value và manifest labels"]
    C --> D{"Mapping hợp lệ?"}
    D -->|Không| E["Sửa slug, ID, namespace hoặc labels"]
    E --> C
    D -->|Có| F["Pull request review"]
    F --> G["Merge descriptor"]
    G --> H["Catalog ingest và process entity"]
    H --> I["Plugin đọc annotation"]
    I --> J["Backend xác thực và gọi external API"]
    J --> K["Entity page hiển thị dữ liệu"]
    K --> L["Định kỳ kiểm tra mapping còn hợp lệ"]
~~~

Phân công:

| Vai trò | Trách nhiệm |
| --- | --- |
| Service owner | Duy trì annotation cho repository, workload và project của service |
| Platform Engineering | Định nghĩa naming convention và plugin integrations |
| CI/CD owner | Duy trì job/pipeline identifiers và credential |
| SRE/Operations | Duy trì Kubernetes labels, cluster config và monitoring mapping |
| Security | Kiểm tra credential scope, permission và external URL allowlist |

### 14.1. Checklist triển khai

- [ ] Entity có owner và source of truth rõ ràng.
- [ ] Mỗi annotation dùng đúng key mà plugin hỗ trợ.
- [ ] Value là string và đúng format.
- [ ] Custom annotation dùng domain prefix của tổ chức.
- [ ] Không ghi đè annotation do Catalog tự quản lý.
- [ ] Frontend plugin và backend plugin/module đã được cài.
- [ ] Integration host/instance được cấu hình.
- [ ] Credential lưu phía backend và có scope tối thiểu.
- [ ] Kubernetes annotation khớp labels trên resources.
- [ ] Không có annotation GitHub/CircleCI xung đột ngoài dự kiến.
- [ ] Entity page hiển thị đúng resource.
- [ ] CI kiểm tra mapping và định kỳ phát hiện annotation stale.
- [ ] Permission và log không làm lộ dữ liệu nhạy cảm.

## 15. Bài thực hành định hướng

Hãy ánh xạ Component `payment-service` trong DEVOPS_BACKSTAGE tới GitHub, Jenkins, Kubernetes và SonarQube.

1. Tạo Component entity với owner, lifecycle và system.
2. Thêm `github.com/project-slug` với slug repository chính xác.
3. Thêm `jenkins.io/job-full-name` với full folder/job path.
4. Thêm `backstage.io/kubernetes-id` và namespace.
5. Gắn label `backstage.io/kubernetes-id` vào Deployment và Pod template.
6. Thêm `sonarqube.org/project-key` bằng project key thực tế.
7. Cài frontend/backend plugins và cấu hình integration trong môi trường test.
8. Đưa token vào secret config, không đặt trong Catalog YAML.
9. Mở entity page và kiểm tra từng plugin có tìm đúng resource không.
10. Thử sửa sai một slug, job path hoặc Kubernetes label; quan sát lỗi và khắc phục.
11. Tạo custom annotation `platform.acme.example/deployment-dashboard` và đọc nó trong custom plugin.
12. Viết CI validation cho annotation key/value và Kubernetes labels.
13. Đổi repository/job/project ID và cập nhật Catalog descriptor.
14. Rà soát annotation stale, plugin permissions và secret leakage.

**Kết quả mong đợi:** người học có thể thiết kế annotation contract rõ ràng, ánh xạ một Catalog entity tới đúng tài nguyên trong công cụ DevOps, cấu hình plugin/integration cần thiết, tự phát triển custom annotation consumer và duy trì mapping an toàn trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/)
- [Backstage – Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/)
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – Kubernetes Configuration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage – Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Backstage Community – SonarQube Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube)
- [Backstage Community – Jenkins Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins)
- [Backstage Community – Argo CD Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd)
