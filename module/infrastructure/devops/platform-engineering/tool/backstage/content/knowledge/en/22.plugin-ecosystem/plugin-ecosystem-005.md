# Cấu hình annotation, credential và endpoint theo tài liệu plugin

## 1. Cấu hình plugin là một hợp đồng tích hợp

Trong module **DEVOPS_BACKSTAGE**, hệ sinh thái plugin kết nối Software Catalog với Git, CI/CD, Kubernetes, chất lượng mã, GitOps, monitoring và các công cụ nội bộ. Một plugin thường cần ba nhóm thông tin:

1. **Annotation hoặc entity metadata** để xác định tài nguyên nào thuộc về Component/API/Resource đang mở.
2. **Endpoint và instance configuration** để biết backend phải truy vấn hệ thống nào, ở host nào và qua API path nào.
3. **Credential và authentication strategy** để backend hoặc người dùng có quyền truy cập đúng phạm vi dữ liệu.

Ba nhóm này có liên quan nhưng không thay thế cho nhau. Một Component có annotation GitHub hợp lệ vẫn không tải được dữ liệu nếu backend chưa có GitHub integration hoặc token không đọc được repository. Tương tự, cấu hình Jenkins endpoint và API key không giúp plugin tìm đúng job nếu annotation jenkins.io/job-full-name sai.

Bài học này trình bày quy trình cấu hình plugin theo tài liệu của đúng package/version, phân biệt frontend và backend plugin, annotation contract, endpoint, integration, credential, cấu hình nhiều instance, kiểm tra cấu hình và xử lý lỗi. Các ví dụ dùng GitHub, Jenkins, Kubernetes, SonarQube và Argo CD trong bối cảnh DEVOPS_BACKSTAGE.

## 2. Trước khi cấu hình: xác định plugin và phiên bản

Backstage có plugin core, plugin community và plugin do tổ chức tự phát triển. Chúng có thể có mức độ ổn định, package name, cấu hình và cách đăng ký khác nhau.

Không nên bắt đầu bằng cách sao chép một app-config.yaml bất kỳ. Trước hết, xác định:

| Câu hỏi | Điều cần tìm |
| --- | --- |
| Plugin phục vụ chức năng gì? | Entity tab/card, backend API, catalog ingestion, action hoặc processor |
| Package nào cần cài? | Frontend, backend, backend module, React helper hoặc common package |
| Plugin thuộc hệ thống nào? | Legacy frontend, new frontend system, legacy backend hay new backend system |
| Annotation nào được đọc? | Key chính xác, format value, entity kind và điều kiện hiển thị |
| Endpoint nào được gọi? | Base URL, API URL, public URL, instance name và path |
| Authentication nào được hỗ trợ? | Token, API key, username/password, GitHub App, OAuth/OIDC, service account |
| Permission nào được kiểm tra? | Read, create, update, delete hoặc action-specific permission |
| Cấu hình có schema không? | Tên field, kiểu dữ liệu, required/optional và secret visibility |

### 2.1. Đọc đúng tài liệu theo package

Với mỗi plugin:

1. Xác định package name trong registry/workspace.
2. Đọc README và configuration schema đúng package.
3. Kiểm tra version đang cài trong package.json và lockfile của ứng dụng.
4. Đối chiếu tài liệu của tag/release tương ứng, nhất là với plugin community.
5. Kiểm tra hướng dẫn cài frontend và backend riêng.
6. Tìm annotation contract và ví dụ Catalog entity.
7. Kiểm tra backend module/extension point cần đăng ký.
8. Chạy config validation sau khi hoàn tất.

Trang main của một repository community có thể mô tả API mới hơn package đang cài. Nếu README hiện tại nói một field đã đổi tên hoặc package đã chuyển sang alpha/new frontend system, hãy dùng tài liệu của release tương ứng thay vì đoán.

### 2.2. Phân biệt plugin frontend và backend

| Thành phần | Trách nhiệm |
| --- | --- |
| Frontend plugin | Hiển thị entity tab/card, gọi Backstage backend API |
| Backend plugin | Kết nối endpoint bên ngoài, xác thực, lấy dữ liệu và chuẩn hóa response |
| Backend module | Mở rộng một backend plugin hiện có qua extension point |
| Common/React package | Chia sẻ types, API client hoặc helper giữa các plugin |
| Catalog annotation | Cung cấp external resource ID mà plugin dùng để tra cứu |
| Integration | Cấu hình cách Backstage đọc/publish dữ liệu qua provider dùng chung |

Một số plugin chỉ cần frontend, một số cần cả frontend/backend. Không cài backend package chỉ vì có entity tab, và không cho rằng cài frontend package sẽ tự tạo kết nối tới công cụ ngoài.

### 2.3. New frontend system và legacy frontend

Các plugin mới có thể hỗ trợ feature discovery hoặc được đăng ký trong features array. Plugin legacy thường cần import component rồi gắn vào EntityPage.tsx.

New frontend system, ví dụ:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import argocdPlugin, {
  argocdTranslationsModule,
} from '@backstage-community/plugin-argocd';

export const app = createApp({
  features: [
    argocdPlugin,
    argocdTranslationsModule,
  ],
});
~~~

Legacy frontend system thường gắn component vào EntityPage:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
} from '@backstage/plugin-catalog';
import {
  EntityJenkinsContent,
  isJenkinsAvailable,
} from '@backstage-community/plugin-jenkins';

const serviceEntityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/ci-cd" title="CI/CD">
      <EntitySwitch>
        <EntitySwitch.Case if={isJenkinsAvailable}>
          <EntityJenkinsContent />
        </EntitySwitch.Case>
      </EntitySwitch>
    </EntityLayout.Route>
  </EntityLayout>
);
~~~

Đây là hai cách tích hợp minh họa cho hai frontend system khác nhau. Không trộn import alpha, legacy, feature discovery và component registration nếu README của plugin không yêu cầu.

## 3. Các lớp cấu hình và endpoint trong Backstage

Backstage dùng YAML configuration được ghép từ nhiều file và environment. Plugin chỉ đọc được các giá trị nằm trong schema/config visibility phù hợp.

### 3.1. Các file cấu hình thường gặp

| File | Mục đích |
| --- | --- |
| app-config.yaml | Cấu hình nền dùng chung |
| app-config.local.yaml | Override local, thường không commit |
| app-config.production.yaml | Override cho môi trường production |
| app-config.production.local.yaml | Override production cục bộ nếu deployment sử dụng |

Có thể chọn môi trường bằng BACKSTAGE_ENV. Ví dụ BACKSTAGE_ENV=staging nạp cấu hình nền và file staging theo thứ tự được Backstage quy định. Local override có độ ưu tiên cao hơn file môi trường tương ứng.

Không đặt token thật vào file cấu hình được commit. Với phát triển local, app-config.local.yaml cần được loại khỏi version control; với production, lấy secret từ secret manager hoặc environment injection của deployment.

### 3.2. Ba loại URL cần phân biệt

| Cấu hình | Ý nghĩa |
| --- | --- |
| app.baseUrl | URL mà trình duyệt dùng để mở Backstage frontend |
| backend.baseUrl | URL mà frontend và các client gọi Backstage backend |
| Plugin baseUrl/url | Endpoint của hệ thống ngoài như Jenkins, SonarQube, Argo CD hoặc Kubernetes API |

Ví dụ:

~~~yaml
app:
  baseUrl: https://portal.acme.example

backend:
  baseUrl: https://portal-api.acme.example

jenkins:
  baseUrl: https://jenkins.acme.example

sonarqube:
  baseUrl: https://sonarqube.acme.example
~~~

app.baseUrl và backend.baseUrl không phải endpoint của Jenkins hoặc SonarQube. Endpoint của mỗi plugin được cấu hình theo key riêng mà package đó định nghĩa.

### 3.3. Integration config và plugin config

integrations là cấu hình provider dùng chung cho các khả năng như đọc repository, publish source hoặc xử lý location. Ví dụ GitHub integration có thể được dùng bởi Catalog, Scaffolder và nhiều plugin khác.

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Plugin config là cấu hình riêng của plugin, thường gồm endpoint, instance, authentication và giới hạn truy vấn:

~~~yaml
jenkins:
  instances:
    - name: production
      baseUrl: https://jenkins.acme.example
      username: ${JENKINS_USERNAME}
      apiKey: ${JENKINS_API_KEY}
~~~

Không đưa mọi endpoint/token vào integrations. Dùng đúng root key mà README/schema của plugin yêu cầu.

### 3.4. Frontend visibility và backend-only secrets

Backstage configuration schema có thể đánh dấu giá trị được phép expose cho frontend. Theo mặc định, cấu hình plugin chỉ dành cho backend không được gửi xuống trình duyệt.

Credential, API key, private key, service account token và password phải là backend-only. Không dùng visibility frontend cho secret. Frontend chỉ nên nhận public URL hoặc dữ liệu đã được backend kiểm tra quyền và chuẩn hóa.

### 3.5. Environment variables và secret injection

Ví dụ dùng environment variable:

~~~yaml
sonarqube:
  apiKey: ${SONARQUBE_TOKEN}

argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd.acme.example
          token: ${ARGOCD_PROD_TOKEN}
~~~

Backstage cũng hỗ trợ lấy giá trị cấu hình từ nguồn như $env hoặc $file, tùy config loader và deployment. Với production, ưu tiên secret manager/Kubernetes Secret/secret injection của nền tảng triển khai. Không ghi secret vào log, output của pipeline hoặc generated catalog descriptor.

## 4. Endpoint, host và network

Endpoint phải được xác định từ góc nhìn của tiến trình đang gọi nó. Nếu Backstage backend chạy trong Kubernetes, localhost là chính container/pod của backend, không phải máy của developer hoặc máy Jenkins.

### 4.1. Checklist endpoint

- Dùng URL có scheme rõ ràng, thường là HTTPS trong production.
- Hostname phải phân giải được từ backend runtime.
- Port và path phải đúng API base URL của sản phẩm.
- Nếu endpoint nằm sau reverse proxy, kiểm tra path prefix và rewrite rules.
- TLS certificate phải được backend tin cậy.
- Firewall/network policy cho phép outbound connection.
- DNS, proxy và service mesh không làm sai route.
- Không lấy endpoint tùy ý từ Catalog annotation nếu plugin không có allowlist.

### 4.2. Endpoint nội bộ và endpoint hiển thị cho người dùng

Một số plugin hỗ trợ hai URL:

- URL nội bộ mà backend gọi để lấy dữ liệu.
- URL công khai mà trình duyệt dùng để mở trang chi tiết trên hệ thống ngoài.

Ví dụ SonarQube plugin có thể hỗ trợ baseUrl cho backend và externalBaseUrl cho URL được hiển thị. Cấu hình này hữu ích khi backend truy cập host private nhưng developer truy cập SonarQube qua domain public.

~~~yaml
sonarqube:
  baseUrl: https://sonarqube-internal.acme.example
  externalBaseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
~~~

Chỉ dùng field externalBaseUrl nếu plugin/version đang cài có hỗ trợ. Không tự thêm field cùng tên cho plugin khác.

### 4.3. TLS, CORS và proxy

Frontend thường gọi Backstage backend, còn backend gọi API ngoài. Vì vậy, phần lớn credential nên ở backend và browser không cần gọi trực tiếp Jenkins/Kubernetes/SonarQube.

- Giữ TLS verification bật; cài CA certificate cần thiết vào backend runtime khi dùng CA nội bộ.
- CORS phải cho phép đúng frontend origin, không mở wildcard kèm credentials.
- Nếu dùng reverse proxy, cấu hình app.baseUrl, backend.baseUrl, forwarded headers và path routing đồng bộ.
- Không dùng proxy để che giấu một endpoint sai hoặc bỏ qua kiểm tra TLS.
- Khi plugin hỗ trợ URL override từ entity, giới hạn bằng allowlist/regex; nếu không có cơ chế kiểm soát, không cho Catalog entity điều khiển host kết nối.

## 5. Annotation phải khớp với cấu hình plugin

Annotation là external resource identifier, không phải endpoint hay credential. Plugin thường tra cứu theo key/value chính xác.

Ví dụ:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: production/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    argocd/instance-name: production
    argocd/app-name: payment-service
~~~

| Plugin | Annotation | Giá trị phải khớp |
| --- | --- | --- |
| GitHub | github.com/project-slug | owner/repository |
| Jenkins | jenkins.io/job-full-name | instance:folder/job hoặc folder/job |
| SonarQube | sonarqube.org/project-key | instance/project-key hoặc project key mặc định |
| Kubernetes | backstage.io/kubernetes-id | Label trên Kubernetes resources |
| Kubernetes | backstage.io/kubernetes-namespace | Namespace chứa workload |
| Argo CD | argocd/app-name hoặc argocd/app-selector | Tên application hoặc label selector |
| Argo CD | argocd/instance-name | Tên instance trong backend config |

Không đặt API token hoặc password vào annotation. Nếu key/value không được plugin đọc, Catalog vẫn có thể lưu annotation nhưng plugin sẽ không dùng nó.

## 6. GitHub integration: host, API endpoint và credential

GitHub integration của Backstage được khai báo dưới integrations.github. Cấu hình này hỗ trợ các tính năng dùng chung như đọc repository/location và publish dữ liệu.

### 6.1. GitHub.com

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Với repository public, một số thao tác có thể hoạt động anonymous. Khi cần private repository hoặc organization data, token phải có quyền phù hợp.

### 6.2. GitHub Enterprise

~~~yaml
integrations:
  github:
    - host: ghe.acme.example
      apiBaseUrl: https://ghe.acme.example/api/v3
      rawBaseUrl: https://ghe.acme.example/raw
      token: ${GHE_TOKEN}
~~~

apiBaseUrl và rawBaseUrl là endpoint theo cách GitHub Enterprise triển khai. Không mặc định mọi doanh nghiệp đều dùng cùng path; kiểm tra URL API và raw content của instance.

### 6.3. Token scope và GitHub App

Quyền cần cấp tùy cách dùng:

| Nhu cầu | Quyền thường cần |
| --- | --- |
| Đọc private repository | repo hoặc quyền tương đương của GitHub App |
| Đọc organization/team data | read:org, read:user, user:email theo use case |
| Scaffolder publish repository/workflow | repo, workflow nếu template tạo GitHub Actions workflow |

Với organization lớn, GitHub App thường có mô hình permission rõ hơn và rate limit phù hợp hơn so với token cá nhân. Credentials của GitHub App gồm App ID, client ID/secret, private key và installation context; file credential phải được giữ ngoài version control.

Ví dụ cấu hình một GitHub App credential file được include:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app-credentials.yaml
~~~

File được include chứa thông tin nhạy cảm, phải được mount/inject an toàn vào backend runtime và không commit vào repository. Với GitHub Enterprise, host và API endpoint trong integration phải trỏ đúng instance.

### 6.4. GitHub integration khác GitHub sign-in

Hai cấu hình thường bị nhầm:

- integrations.github: backend dùng để đọc/publish nội dung GitHub.
- auth.providers.github: cấu hình sign-in/OAuth provider để người dùng đăng nhập Backstage.

Thêm token vào integrations.github không tự bật nút đăng nhập GitHub. Ngược lại, bật GitHub sign-in không tự cấp quyền đọc mọi private repository cho Catalog/Scaffolder.

### 6.5. Annotation repository

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

Slug phải trùng owner và repository thực tế. Nếu dùng GitHub Enterprise, integration host cũng phải khớp host trong URL repository.

## 7. Jenkins plugin: job path, instance và API key

Jenkins community plugin có frontend và backend package riêng. Backend plugin tìm instance/job và gọi Jenkins API; frontend plugin hiển thị build/run data.

Tài liệu community hiện đánh dấu Jenkins backend/frontend plugin là Alpha. Trước khi triển khai production, cần kiểm tra release đang dùng, mức độ ổn định API và khả năng nâng cấp của package; không mặc định plugin community có cùng cam kết ổn định như plugin core.

### 7.1. Cài backend plugin

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-jenkins-backend
~~~

Trong packages/backend/src/index.ts của new backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage-community/plugin-jenkins-backend'));
backend.start();
~~~

### 7.2. Cấu hình một Jenkins instance

~~~yaml
jenkins:
  baseUrl: https://jenkins.acme.example
  username: backstage-bot
  apiKey: ${JENKINS_API_KEY}
  projectCountLimit: 100
~~~

baseUrl là Jenkins root URL có thể truy cập từ backend. Dùng username/service account riêng cho Backstage và API key/token có quyền đọc job/build cần thiết.

### 7.3. Cấu hình nhiều instance

~~~yaml
jenkins:
  instances:
    - name: default
      baseUrl: https://jenkins.acme.example
      username: backstage-bot
      apiKey: ${JENKINS_PROD_API_KEY}
      projectCountLimit: 100
    - name: staging
      baseUrl: https://jenkins-staging.acme.example
      username: backstage-bot
      apiKey: ${JENKINS_STAGING_API_KEY}
      projectCountLimit: 100
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: staging:payments/main
~~~

Nếu không có prefix instance, plugin có thể dùng instance mặc định. Folder/job path phải đúng tên trong Jenkins; ví dụ payments/main tương ứng folder payments chứa job main.

### 7.4. Frontend plugin

Cài frontend package:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-jenkins
~~~

Với legacy EntityPage, thêm EntityJenkinsContent vào CI/CD route và card gần nhất nếu cần. Với new frontend system, kiểm tra package export/feature discovery của đúng version. Frontend package không chứa Jenkins API key; backend giữ credential và trả dữ liệu đã xử lý.

### 7.5. Override base URL từ entity

Một số phiên bản Jenkins plugin hỗ trợ annotation jenkins.io/override-base-url và allowedBaseUrlOverrideRegex. Đây là khả năng nhạy cảm vì entity metadata có thể ảnh hưởng host mà backend kết nối.

Chỉ bật khi có nhu cầu nhiều Jenkins endpoint cùng chia sẻ credential, và phải giới hạn regex vào domain được kiểm soát. Không cho phép arbitrary URL hoặc host do contributor không tin cậy nhập vào Catalog.

## 8. Kubernetes plugin: cluster endpoint, locator và auth

Kubernetes integration gồm hai phần:

- @backstage/plugin-kubernetes: hiển thị deployment/pod/resource trên frontend.
- @backstage/plugin-kubernetes-backend: backend kết nối cluster và lấy dữ liệu.

Backend cần endpoint API server, cluster locator, service locator và authentication strategy.

Cài hai package:

~~~bash
yarn --cwd packages/app add @backstage/plugin-kubernetes
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Đăng ký backend plugin trong new backend:

~~~ts
backend.add(import('@backstage/plugin-kubernetes-backend'));
~~~

### 8.1. Cấu hình cluster tĩnh

Ví dụ dùng config cluster locator:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: production
          title: Production Kubernetes
          url: https://k8s-api.acme.example
          authProvider: serviceAccount
          skipTLSVerify: false
          skipMetricsLookup: false
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
~~~

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| name | Cluster identifier duy nhất trong cấu hình |
| url | Kubernetes API server endpoint |
| authProvider | Cơ chế xác thực với cluster |
| serviceAccountToken | Token cho auth provider serviceAccount |
| skipTLSVerify | Có bỏ xác minh TLS hay không; mặc định nên là false |
| skipMetricsLookup | Bỏ truy vấn CPU/memory metrics nếu cần |
| title | Tên hiển thị thân thiện |

### 8.2. Chọn service locator

| Kiểu | Cách xác định cluster của Component |
| --- | --- |
| multiTenant | Giả định Component có thể chạy trên tất cả cluster đã cấu hình |
| singleTenant | Component chạy trên một cluster được chọn theo cấu hình/annotation |
| catalogRelation | Dựa vào relation dependsOn tới Resource đại diện cluster |

Không chọn multiTenant chỉ vì dễ cấu hình. Nếu service chỉ chạy ở production cluster và staging cluster, hãy mô hình hóa quan hệ hoặc chọn locator phù hợp để dữ liệu không bị trộn.

### 8.3. Chọn cluster locator

Các locator phổ biến:

- config: khai báo cluster trực tiếp trong app config.
- catalog: lấy cluster từ Resource entity có type kubernetes-cluster.
- gke: khám phá GKE clusters trong Google Cloud project.
- localKubectlProxy: dùng cho local development.
- Custom supplier: tích hợp hệ thống quản lý cluster nội bộ.

Với locator catalog, Resource cluster cần các annotation như kubernetes.io/api-server, kubernetes.io/api-server-certificate-authority và kubernetes.io/auth-provider. Component muốn lấy dữ liệu từ cluster đó cần dependsOn tới Resource.

Không đưa service account token vào Catalog annotation. Catalog entity được trả qua Catalog API; lưu token ở đó có thể làm lộ credential. Locator catalog không cung cấp cách truyền serviceAccountToken từ entity.

Với locator catalog, Backstage hiện kiểm tra URL API server theo chính sách an toàn: endpoint phải dùng HTTPS và không được trỏ tới private, link-local, loopback hoặc cloud metadata address. Những URL không đạt kiểm tra sẽ bị bỏ qua và backend ghi warning. Chỉ dùng ngoại lệ cho hostname tin cậy trong local development theo cấu hình nguy hiểm được tài liệu plugin mô tả; không mở ngoại lệ này trong production.

### 8.4. Authentication providers

Các provider được hỗ trợ phụ thuộc cluster/provider và runtime:

| Provider | Cách dùng |
| --- | --- |
| aws | IAM credentials/assume role cho EKS |
| azure | Azure identity cho AKS |
| google | Google user credential cho GKE |
| googleServiceAccount | Google Cloud service account/ADC |
| oidc | OIDC token provider đã cấu hình trong Backstage auth |
| serviceAccount | Kubernetes service account token hoặc in-cluster client |
| localKubectlProxy | Phát triển local |

Phân biệt server-side provider và client-side provider. Với server-side, người dùng Backstage có thể nhìn thấy cùng tập dữ liệu mà backend service account được phép đọc. Với client-side, mỗi user xác thực tới cluster bằng danh tính của họ; người dùng không có quyền sẽ không thấy resources.

### 8.5. RBAC và TLS

Service account nên có Role/ClusterRole chỉ đọc các resource cần hiển thị, ví dụ Deployments, Pods, Services, ReplicaSets, Events và metrics nếu bật. Không cấp cluster-admin chỉ để bật Kubernetes tab.

Giữ TLS verification bật. Nếu cluster dùng private CA, cài CA đúng cách. Không dùng skipTLSVerify: true để chữa lỗi certificate trong production.

### 8.6. Mapping Component tới workload

Component:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
~~~

Deployment và Pod template phải có label:

~~~yaml
metadata:
  labels:
    backstage.io/kubernetes-id: payment-service
~~~

Nếu dùng backstage.io/kubernetes-label-selector, selector phải match label thật trên resources. Annotation của Catalog và label của Kubernetes là hai phía của cùng một mapping contract.

## 9. SonarQube plugin: project key, token và external URL

SonarQube community plugin gồm frontend và backend package. Backend đọc metrics/quality data; frontend hiển thị card và related entities.

### 9.1. Cài package

Backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-sonarqube-backend
~~~

Đăng ký trong new backend:

~~~ts
backend.add(import('@backstage-community/plugin-sonarqube-backend'));
~~~

Frontend:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-sonarqube @backstage-community/plugin-sonarqube-react
~~~

Với legacy frontend, thêm EntitySonarQubeCard vào EntityPage. Với new frontend, plugin có thể được bật qua feature discovery hoặc import alpha export theo README của phiên bản đang cài.

### 9.2. Một instance

~~~yaml
sonarqube:
  baseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
  authType: Bearer
~~~

baseUrl là endpoint mà backend gọi. README hiện hành của community plugin ghi authType mặc định là Basic và có thể đặt thành Bearer. Hãy xác minh giá trị mặc định theo version đang cài trước khi đổi authentication mode.

Annotation:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payment-service
~~~

Value là project key, không phải tên hiển thị của project.

### 9.3. Nhiều instance

~~~yaml
sonarqube:
  instances:
    - name: default
      baseUrl: https://sonarqube.acme.example
      apiKey: ${SONARQUBE_PROD_TOKEN}
    - name: staging
      baseUrl: https://sonarqube-staging.acme.example
      apiKey: ${SONARQUBE_STAGING_TOKEN}
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: staging/payment-service
~~~

Phần trước dấu / là instance name, phần sau là project key. Nếu bỏ instance prefix, plugin dùng instance mặc định theo config.

### 9.4. Internal URL và external URL

Khi backend chỉ truy cập được internal host nhưng browser cần link public, plugin hiện hành có thể hỗ trợ:

~~~yaml
sonarqube:
  baseUrl: https://sonarqube-internal.acme.example
  externalBaseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
~~~

Kiểm tra field này trong README/schema đúng version trước khi sử dụng.

## 10. Argo CD plugin: instance URL, token và application selector

Argo CD plugin là plugin cộng đồng. Frontend hiển thị deployment lifecycle/summary; backend gọi Argo CD API.

### 10.1. Cài backend và frontend

Backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-argocd-backend
~~~

Trong new backend:

~~~ts
backend.add(import('@backstage-community/plugin-argocd-backend'));
~~~

Frontend:

~~~bash
yarn workspace app add @backstage-community/plugin-argocd
~~~

Với new frontend system, README hiện hành hướng dẫn thêm plugin và translation module vào features. Với legacy frontend, dùng legacy exports và gắn các component Argo CD vào EntityPage. Entity tabs chỉ được hiển thị cho user có permission argocd.view.read; cần cấu hình permission policy cho nhóm được phép xem deployment data.

### 10.2. Một instance và token

~~~yaml
argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd.acme.example
          token: ${ARGOCD_PRODUCTION_TOKEN}
~~~

Access token theo từng instance là phương án được README plugin khuyến nghị. Plugin cũng hỗ trợ username/password ở cấp instance hoặc credential mặc định:

~~~yaml
argocd:
  username: ${ARGOCD_USERNAME}
  password: ${ARGOCD_PASSWORD}
  appLocatorMethods:
    - type: config
      instances:
        - name: staging
          url: https://argocd-staging.acme.example
          username: ${ARGOCD_STAGING_USERNAME}
          password: ${ARGOCD_STAGING_PASSWORD}
~~~

Không khai báo token và password thật trong repository. Dùng token riêng, scope tối thiểu và quy trình rotate.

### 10.3. Nhiều instance

~~~yaml
argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd-prod.acme.example
          token: ${ARGOCD_PROD_TOKEN}
        - name: staging
          url: https://argocd-staging.acme.example
          token: ${ARGOCD_STAGING_TOKEN}
~~~

Entity có thể chọn instance:

~~~yaml
metadata:
  annotations:
    argocd/instance-name: production
    argocd/app-name: payment-service
    argocd/project-name: payments
~~~

Nếu cần hiển thị nhiều applications cho một entity, dùng argocd/app-selector:

~~~yaml
metadata:
  annotations:
    argocd/instance-name: production
    argocd/app-selector: "app.kubernetes.io/part-of=payment-platform"
    argocd/project-name: payments
~~~

Không khai báo đồng thời argocd/app-name và argocd/app-selector trên cùng entity. argocd/app-name phù hợp khi ánh xạ một application; selector phù hợp khi Component tương ứng nhiều applications.

Một số phiên bản Argo CD plugin chỉ hiển thị entity tabs cho user có permission argocd.view.read. Nếu tab không xuất hiện, kiểm tra permission policy cùng annotation và backend endpoint.

## 11. Credential lifecycle và quyền tối thiểu

Mỗi plugin nên dùng credential riêng. Tránh một token quản trị dùng chung cho GitHub, Jenkins, Kubernetes và SonarQube.

### 11.1. Credential matrix

| Hệ thống | Credential | Quyền nên cấp |
| --- | --- | --- |
| GitHub | GitHub App hoặc PAT/token | Chỉ repository/org data mà Backstage cần |
| Jenkins | Service account + API token | Read job/build metadata; không cấp admin |
| Kubernetes | Service account, cloud identity hoặc OIDC | Read resources/metrics cần thiết |
| SonarQube | Project/global token phù hợp | Read project analysis/quality metrics |
| Argo CD | Project-scoped token nếu khả thi | Read applications/project data cần hiển thị |

### 11.2. Quy tắc quản lý secret

- Secret được lưu trong secret manager hoặc được inject vào backend runtime.
- Dùng placeholder environment variable trong YAML thay cho literal secret.
- Không commit app-config.local.yaml có token.
- Không đưa secret vào metadata.annotations, spec, labels, template outputs hoặc frontend config.
- Không log Authorization header, API key, password hoặc token.
- Có lịch rotate và quy trình revoke khi nhân sự/service account thay đổi.
- Dùng credential riêng cho staging và production.
- Theo dõi expiry và rate limit của provider.

### 11.3. Xoay vòng credential

Quy trình gợi ý:

1. Tạo credential mới với quyền tối thiểu tương đương.
2. Cập nhật secret manager/environment của backend.
3. Deploy/restart backend theo quy trình môi trường.
4. Kiểm tra API call và plugin UI.
5. Thu hồi credential cũ sau khi xác nhận.
6. Ghi nhận owner, ngày rotate và expiry kế tiếp.

Không rotate bằng cách thay token trong Catalog annotation; Catalog chỉ giữ external resource identifier.

## 12. Endpoint security và permission

Plugin backend thường hoạt động như một service account đại diện cho ứng dụng. Điều này có nghĩa user Backstage có thể thấy dữ liệu mà backend credential đọc được, trừ khi plugin áp dụng permission/user-scoped access riêng.

Trước khi bật plugin:

- Xác định dữ liệu nào được hiển thị cho mọi người xem entity.
- Kiểm tra Backstage permission policy và permission của plugin.
- Nếu cần user-specific access, dùng auth flow tương ứng thay vì credential toàn cục.
- Giới hạn outbound network theo danh sách host cần thiết.
- Không cho entity metadata điều khiển endpoint tùy ý.
- Kiểm tra SSRF khi plugin hỗ trợ URL override.
- Giữ TLS verification bật và validate certificate.
- Dùng API endpoint chính thức, tránh endpoint nội bộ không được hỗ trợ.
- Cấu hình rate limit/cache nếu plugin có hỗ trợ.

### 12.1. Không nhầm integration với user authorization

Integration credential trả lời câu hỏi: Backstage backend có thể đọc dữ liệu nào từ provider?

Backstage permission trả lời câu hỏi: User hiện tại được phép thực hiện hoặc xem hành động nào trong portal?

Hai lớp này cần được thiết kế cùng nhau. Có backend token không có nghĩa mọi user đều được phép đọc mọi dữ liệu mà token đó truy cập được.

## 13. Kiểm tra cấu hình trước khi chạy

Backstage tổng hợp configuration schema từ các package đã cài. Dùng CLI để phát hiện sai tên field, thiếu required property hoặc kiểu dữ liệu không hợp lệ:

~~~bash
yarn backstage-cli config:check
~~~

Một số workspace expose command qua package scripts; kiểm tra script hiện có nếu lệnh CLI được gọi khác trong dự án.

Kiểm tra thêm:

1. Package đã có trong đúng workspace (packages/app hoặc packages/backend).
2. Backend plugin/module đã được backend.add(...).
3. Frontend plugin đã được feature discovery hoặc EntityPage đăng ký.
4. Root config key và field name đúng theo schema.
5. Environment variables có mặt trong runtime backend.
6. Endpoint phân giải DNS và kết nối được từ backend.
7. TLS certificate được tin cậy.
8. Credential hợp lệ và đủ scope.
9. Annotation khớp external ID.
10. Entity page hiển thị plugin và dữ liệu mong đợi.

Không kiểm tra endpoint nội bộ chỉ từ laptop nếu Backstage chạy trong container/cluster khác. Hãy kiểm tra từ cùng network namespace hoặc runtime tương đương với backend.

## 14. Quy trình triển khai plugin theo từng môi trường

~~~mermaid
flowchart TD
    A["Chọn plugin và version"] --> B["Đọc README/config schema"]
    B --> C["Cài frontend/backend packages"]
    C --> D["Đăng ký plugin/module"]
    D --> E["Khai báo endpoint và instance"]
    E --> F["Inject credential từ secret store"]
    F --> G["Thêm annotation cho entity thử nghiệm"]
    G --> H["Chạy config:check"]
    H --> I{"Cấu hình hợp lệ?"}
    I -->|Không| J["Sửa field, type hoặc secret"]
    J --> H
    I -->|Có| K["Khởi động backend và frontend"]
    K --> L["Kiểm tra endpoint, permission và entity tab"]
    L --> M{"Dữ liệu đúng?"}
    M -->|Không| N["Đọc logs, HTTP status và mapping"]
    N --> E
    M -->|Có| O["Mở rộng sang staging/production"]
~~~

### 14.1. Local development

- Dùng sandbox instance hoặc test tenant.
- Credential có read scope và thời hạn ngắn.
- Dùng app-config.local.yaml đã được ignore.
- Chỉ expose endpoint local khi cần.
- Không dùng production admin token để thử plugin.

### 14.2. Staging

- Dùng endpoint staging riêng.
- Credential và service account riêng.
- Dùng một số entity/component đại diện.
- Kiểm tra permission, network, TLS và rate limit.
- Thử rotate credential và restart backend.

### 14.3. Production

- Dùng secret manager và quy trình rotate.
- Bật TLS verification.
- Giới hạn egress/network policy.
- Dùng service account có quyền tối thiểu.
- Theo dõi plugin errors, latency, rate limits và credential expiry.
- Ghi rõ owner và quy trình xử lý sự cố cho mỗi integration.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Plugin tab/card không xuất hiện | Frontend package chưa cài hoặc chưa đăng ký | Kiểm tra feature discovery, EntityPage và entity filter |
| Tab xuất hiện nhưng trống | Annotation thiếu/sai | So sánh annotation key/value với README plugin |
| Backend báo config key không hợp lệ | Copy config từ version khác | Kiểm tra config schema đúng package/version |
| Backend không khởi động | Required field thiếu hoặc environment variable rỗng | Chạy config:check, kiểm tra runtime env |
| HTTP 401 | Token/password sai hoặc hết hạn | Kiểm tra secret injection và authentication type |
| HTTP 403 | Credential thiếu permission hoặc user thiếu plugin permission | Kiểm tra provider scope, Backstage permission và RBAC |
| HTTP 404 | Base URL/path sai hoặc resource ID không tồn tại | Kiểm tra endpoint và annotation |
| ECONNREFUSED | Backend không tới được host/port | Kiểm tra DNS, network policy, service và port |
| TLS certificate error | CA chưa được trust hoặc endpoint sai certificate | Cài CA phù hợp; giữ TLS verification |
| Frontend mở link sai host | Thiếu external/public URL hoặc reverse proxy sai | Kiểm tra plugin external URL và app/backend base URL |
| Jenkins không tìm thấy job | Full folder path hoặc instance prefix sai | Kiểm tra jenkins.io/job-full-name |
| Kubernetes không có workload | Locator/service locator hoặc labels không khớp | Kiểm tra cluster config, dependsOn, namespace và labels |
| SonarQube không có project | Dùng project display name thay vì project key | Lấy project key trong SonarQube |
| Argo CD không có application | Instance hoặc app name/selector sai | Kiểm tra argocd/instance-name và annotation selector |
| Một số instance hoạt động, instance khác lỗi | Credential/CA/endpoint riêng từng instance | Kiểm tra từng instance độc lập |
| Dữ liệu bị rate limit | Token dùng chung hoặc quá nhiều request | Dùng GitHub App, cache, giới hạn truy vấn và credential riêng |
| Secret không được thay sau deploy | Backend chưa reload config hoặc deployment secret chưa cập nhật | Restart/redeploy theo quy trình và xác minh runtime environment |

### 15.1. Đọc lỗi theo lớp

1. **Catalog layer:** entity có annotation trong final entity không?
2. **Frontend layer:** plugin đã mount và điều kiện hiển thị có match không?
3. **Backstage backend layer:** route/plugin/module có khởi động không?
4. **Configuration layer:** endpoint, instance và config schema có đúng không?
5. **Network layer:** backend có resolve DNS, kết nối port và tin TLS không?
6. **Authentication layer:** token/username/password có hợp lệ không?
7. **Authorization layer:** provider và Backstage permission có cho phép đọc không?
8. **External resource layer:** repository/job/project/cluster/application có tồn tại không?

Kiểm tra từng lớp giúp phân biệt lỗi mapping với lỗi endpoint, credential hoặc quyền truy cập.

## 16. Checklist trước khi phát hành integration

### Package và version

- [ ] Đã xác định plugin, frontend/backend package và version.
- [ ] Đã đọc README/config schema đúng version.
- [ ] Đã xác định new/legacy frontend và backend system.
- [ ] Đã cài đủ package và đăng ký module/plugin.

### Annotation và endpoint

- [ ] Annotation key đúng tài liệu plugin.
- [ ] Value trỏ tới external resource tồn tại.
- [ ] Instance name khớp giữa annotation và config.
- [ ] Base URL là endpoint API đúng, không nhầm với portal URL.
- [ ] URL nội bộ và URL hiển thị được tách nếu plugin hỗ trợ.
- [ ] Endpoint có DNS/network/TLS access từ backend.

### Credential và permission

- [ ] Secret được inject từ secret store/environment.
- [ ] Không có secret trong Catalog YAML hoặc frontend config.
- [ ] Credential có quyền tối thiểu.
- [ ] Backstage permission policy phù hợp.
- [ ] Có owner, expiry và quy trình rotate/revoke.
- [ ] Không cho entity tùy ý điều khiển URL kết nối.

### Validation và vận hành

- [ ] yarn backstage-cli config:check đạt.
- [ ] Backend logs không có lỗi config/module.
- [ ] Frontend tab/card xuất hiện đúng.
- [ ] Plugin đọc đúng tài nguyên và hiển thị đúng dữ liệu.
- [ ] HTTP 401/403/404 và network errors đã được kiểm tra.
- [ ] Có dashboard/log/alert cho lỗi tích hợp quan trọng.
- [ ] Có hướng dẫn xử lý sự cố và owner chịu trách nhiệm.

## 17. Bài thực hành định hướng

Hãy tích hợp GitHub, Jenkins, Kubernetes, SonarQube và Argo CD cho Component payment-service trong DEVOPS_BACKSTAGE.

1. Chọn phiên bản plugin và đọc README/config schema tương ứng.
2. Cài frontend/backend packages theo từng plugin.
3. Đăng ký backend plugin/module trong packages/backend/src/index.ts.
4. Thêm frontend plugin vào feature list hoặc EntityPage theo frontend system.
5. Cấu hình GitHub integration với host và token/App credential chỉ có quyền cần thiết.
6. Cấu hình Jenkins endpoint, instance và API key.
7. Cấu hình Kubernetes cluster locator, service locator, auth provider và read-only RBAC.
8. Cấu hình SonarQube base URL, project key, auth type và token.
9. Cấu hình Argo CD endpoint, instance name và access token.
10. Thêm annotation phù hợp vào catalog-info.yaml.
11. Inject toàn bộ credential bằng environment/secret manager.
12. Chạy config schema validation và khởi động backend.
13. Kiểm tra DNS/TLS/network từ backend runtime.
14. Mở entity page và xác minh từng plugin đọc đúng resource.
15. Thử token hết hạn, sai project key, sai job path và sai Kubernetes label để thực hành troubleshooting.
16. Rotate một credential trong staging và xác minh plugin hoạt động lại.
17. Kiểm tra permission để người không có quyền không xem được dữ liệu nhạy cảm.

**Kết quả mong đợi:** người học có thể đọc tài liệu đúng phiên bản, cấu hình annotation/endpoint/credential theo hợp đồng của từng plugin, phân biệt frontend và backend setup, kiểm tra kết nối từ runtime thực tế và vận hành integration an toàn trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Integrations](https://backstage.io/docs/integrations/)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage – Kubernetes Configuration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage – Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage Community – Jenkins Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins-backend)
- [Backstage Community – Jenkins Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins)
- [Backstage Community – SonarQube Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube-backend)
- [Backstage Community – SonarQube Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube)
- [Backstage Community – Argo CD Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd/plugins/argocd-backend)
- [Backstage Community – Argo CD Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd/plugins/argocd)

