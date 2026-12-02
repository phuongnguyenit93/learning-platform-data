# Kết nối thông tin triển khai từ Argo CD hoặc công cụ tương ứng

## 1. Mục tiêu của tích hợp thông tin triển khai

Developer thường phải mở nhiều hệ thống để trả lời các câu hỏi: service đang chạy ở môi trường nào, phiên bản nào đã được triển khai, lần đồng bộ gần nhất thành công hay thất bại, tài nguyên Kubernetes có khỏe mạnh không và nhóm nào chịu trách nhiệm khi deployment gặp sự cố. Một developer portal có thể đưa những thông tin này về cùng trang với source repository, API, ownership và tài liệu vận hành.

Argo CD là nguồn dữ liệu phù hợp khi tổ chức sử dụng GitOps. Argo CD theo dõi trạng thái mong muốn trong Git, so sánh với trạng thái thực tế trên cluster và thực hiện đồng bộ theo chính sách. Backstage có thể kết nối Argo CD để hiển thị Application, sync status, health status, revision và lịch sử triển khai trên trang Catalog entity.

Trong module **DEVOPS_BACKSTAGE**, tích hợp này giúp Software Catalog trở thành điểm quan sát vòng đời service. Developer mở Component để xem metadata, owner, TechDocs và thông tin deployment. Platform Team chuẩn hóa cách ánh xạ Catalog entity tới Argo CD Application, quản lý nhiều Argo CD instances và cấp quyền đọc theo phạm vi project.

## 2. Phân biệt trạng thái CI, GitOps và runtime

Không nên gom mọi trạng thái triển khai thành một nhãn duy nhất. Các hệ thống theo dõi những giai đoạn khác nhau:

| Nguồn | Câu hỏi được trả lời | Ví dụ trạng thái |
| --- | --- | --- |
| CI pipeline | Build, test và đóng gói artifact có thành công không? | success, failed, cancelled |
| Git repository | Desired configuration đang ở commit nào? | branch, tag, commit SHA |
| Argo CD | Cluster đã đồng bộ với desired state trong Git chưa? | Synced, OutOfSync, Unknown |
| Argo CD health | Workload được đánh giá khỏe mạnh tới mức nào? | Healthy, Progressing, Degraded, Missing |
| Kubernetes | Resource hiện có trạng thái nào trong cluster? | Available replicas, Pod phase, conditions |
| Runtime observability | Service có đang phục vụ request đúng SLA không? | latency, error rate, availability |

CI thành công không có nghĩa deployment đã hoàn tất. Argo CD báo Synced cũng không có nghĩa service đang hoạt động tốt: sync mô tả sự khác biệt giữa desired và live state, còn health mô tả đánh giá tài nguyên. Muốn biết service thực sự đáp ứng người dùng, cần kết hợp health check, metrics, logs và traces.

## 3. Kiến trúc tích hợp Argo CD với Backstage

Community Argo CD plugin có hai package riêng: frontend và backend. Backend kết nối Argo CD API bằng credential do server quản lý; frontend hiển thị thông tin deployment trên entity page.

~~~mermaid
flowchart LR
    CAT[Software Catalog Component] --> ANN[Argo CD annotations]
    ANN --> FE[Backstage Argo CD frontend]
    FE --> BE[Argo CD backend plugin]
    BE --> AUTH[Instance config and token]
    AUTH --> API[Argo CD API]
    API --> BE
    BE --> FE
    FE --> UI[Deployment Summary and Lifecycle]
    GIT[Git desired state] --> APP[Argo CD Application]
    APP --> K8S[Kubernetes cluster]
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| Catalog entity | Khai báo service, owner, System và thông tin ánh xạ Application |
| Frontend plugin | Hiển thị Deployment Summary và Deployment Lifecycle |
| Backend plugin | Gọi Argo CD API, chọn instance và trả dữ liệu cho frontend |
| argocd.appLocatorMethods | Khai báo các Argo CD instances mà backend được phép kết nối |
| Argo CD token | Xác thực backend với Argo CD theo quyền được cấp |
| Argo CD Application | Mô tả source, destination, project, sync policy và trạng thái triển khai |
| Kubernetes | Nơi workload thực sự được tạo và chạy |

Backstage không thay thế Argo CD controller. Argo CD tiếp tục reconcile desired state; Backstage đọc và trình bày thông tin từ Argo CD.

## 4. Chọn plugin phù hợp

Có nhiều triển khai Argo CD plugin cho Backstage. Nên chọn một plugin family dựa trên khả năng cần dùng và cách tổ chức vận hành.

| Lựa chọn | Package | Đặc điểm |
| --- | --- | --- |
| Backstage Community Argo CD | @backstage-community/plugin-argocd và @backstage-community/plugin-argocd-backend | Frontend/backend tách biệt, hỗ trợ nhiều instance, annotations, deployment lifecycle/summary và Actions API |
| Roadie Argo CD | @roadiehq/backstage-plugin-argo-cd và @roadiehq/backstage-plugin-argo-cd-backend | Một triển khai thay thế, có cách cấu hình proxy/backend và annotation riêng theo phiên bản |
| Custom integration | Backend module/API client do tổ chức viết | Phù hợp khi cần dữ liệu hoặc workflow đặc thù chưa được plugin có sẵn hỗ trợ |

Các package trên là những lựa chọn thay thế. Không trộn frontend của một family với backend hoặc annotation contract của family còn lại nếu chưa kiểm tra tương thích. Ví dụ trong bài này dùng **Backstage Community Argo CD plugin** làm luồng chính vì tài liệu package công bố rõ cấu hình multi-instance, annotations và Actions API. Nếu hệ thống đã chuẩn hóa Roadie plugin, hãy theo đúng README của phiên bản đang dùng.

## 5. Cài đặt Argo CD backend plugin

Tại thư mục root của Backstage app, cài package backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-argocd-backend
~~~

Đăng ký plugin trong packages/backend/src/index.ts:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage-community/plugin-argocd-backend'));

backend.start();
~~~

Backend plugin cung cấp API trung gian để frontend truy vấn Argo CD. Giữ credential ở backend giúp token không bị đưa vào JavaScript bundle hoặc request trực tiếp từ browser tới Argo CD.

Sau khi thêm package, kiểm tra version tương thích với Backstage release đang dùng, chạy typecheck/build backend và xem log khởi động để xác nhận plugin đã được mount thành công.

## 6. Cấu hình một Argo CD instance

Backend plugin dùng argocd.appLocatorMethods để khai báo instance. Cấu hình đơn giản:

~~~yaml
argocd:
  appLocatorMethods:
    - type: 'config'
      instances:
        - name: primary
          url: https://argocd.example.com
          token: ${ARGOCD_AUTH_TOKEN}
~~~

| Field | Ý nghĩa |
| --- | --- |
| type: config | Chọn locator đọc instance từ cấu hình |
| name | Tên logic dùng để tham chiếu instance từ Catalog annotation |
| url | Base URL của Argo CD server |
| token | Access token dùng khi backend gọi Argo CD API |

Tên instance primary là tên logic do tổ chức đặt, không nhất thiết trùng hostname. Giữ tên ổn định vì Catalog entities có thể tham chiếu nó qua argocd/instance-name.

Token nên được inject từ secret manager hoặc biến môi trường của backend runtime. Không commit token thật vào app-config.yaml, không ghi token trong catalog-info.yaml và không đưa token vào frontend configuration.

## 7. Cấu hình nhiều Argo CD instances

Tổ chức có thể có Argo CD riêng cho development, staging, production hoặc theo vùng/đơn vị. Khai báo từng instance với credential riêng:

~~~yaml
argocd:
  appLocatorMethods:
    - type: 'config'
      instances:
        - name: production
          url: https://argocd-prod.example.com
          token: ${ARGOCD_PROD_TOKEN}
        - name: staging
          url: https://argocd-staging.example.com
          token: ${ARGOCD_STAGING_TOKEN}
        - name: development
          url: https://argocd-dev.example.com
          token: ${ARGOCD_DEV_TOKEN}
~~~

Backend plugin hiện hỗ trợ các cách xác thực theo thứ tự ưu tiên: token riêng của instance, username/password riêng của instance, rồi username/password mặc định ở cấp argocd. Access token riêng cho từng instance thường dễ quản lý và thu hồi độc lập hơn.

Nếu không chỉ định instance trên Catalog entity, plugin có thể tìm trên tất cả instances đã cấu hình. Với môi trường nhiều instance, nên gắn argocd/instance-name rõ ràng để tránh truy vấn thừa và giảm thời gian tìm Application.

## 8. Ánh xạ Catalog entity tới Argo CD Application

Backstage cần biết Application nào tương ứng với Component đang xem. Community plugin hỗ trợ hai cách chính:

- **argocd/app-selector**: chọn các Application khớp label selector; phù hợp khi một Component liên kết với nhiều Argo CD Applications.
- **argocd/app-name**: chỉ định tên một Application; phù hợp khi mapping một-một.

Không khai báo đồng thời hai annotation này trên cùng entity vì plugin xem đây là cấu hình xung đột.

Ví dụ một Component ánh xạ tới các Application có label app.kubernetes.io/instance=payments-api:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    argocd/app-selector: 'app.kubernetes.io/instance=payments-api'
    argocd/project-name: payments
    argocd/instance-name: production
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
~~~

Ví dụ mapping một Application cụ thể:

~~~yaml
metadata:
  name: payments-worker
  annotations:
    argocd/app-name: payments-worker
    argocd/project-name: payments
    argocd/instance-name: production
~~~

argocd/app-selector có thể trả về nhiều Application phù hợp. argocd/app-name được giữ để tương thích với cấu hình single-application và có giới hạn: nó trả về Application đầu tiên từ mỗi instance. Nếu một entity cần hiển thị nhiều Application, hãy dùng selector.

## 9. Các annotation bổ sung và application namespace

Community plugin hỗ trợ các annotation bổ sung:

| Annotation | Ý nghĩa |
| --- | --- |
| argocd/project-name | Lọc/định danh Argo CD Project chứa Application |
| argocd/app-namespace | Namespace nơi Argo CD Application resource được lưu khi bật applications-in-any-namespace |
| argocd/instance-name | Chỉ định một hoặc nhiều instance name trong backend config |

Ví dụ:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: 'app.kubernetes.io/part-of=commerce'
    argocd/project-name: commerce
    argocd/app-namespace: argocd-apps
    argocd/instance-name: 'production,staging'
~~~

argocd/app-namespace là namespace của chính Application custom resource trong Kubernetes, không phải namespace đích mà workload được deploy. Destination namespace nằm trong spec.destination.namespace của Argo CD Application. Hai khái niệm này dễ bị nhầm khi Argo CD bật chế độ quản lý Application ở namespace khác.

Annotation argocd/app-namespace chỉ nhận một namespace. Nếu cần truy vấn Application ở nhiều namespace, dùng argocd/app-selector để lọc theo labels thay vì cố truyền danh sách namespace vào annotation này.

Nếu không có argocd/instance-name, plugin tìm trên tất cả instances đã cấu hình. Khi annotation có nhiều tên, phân tách bằng dấu phẩy; thứ tự hiển thị tuân theo thứ tự tên được khai báo.

## 10. Cài đặt Argo CD frontend plugin với New Frontend System

Cài package frontend:

~~~bash
yarn workspace app add @backstage-community/plugin-argocd
~~~

Với New Frontend System, thêm plugin và translations module vào features:

~~~tsx
import argocdPlugin, {
  argocdTranslationsModule,
} from '@backstage-community/plugin-argocd';

export const app = createApp({
  features: [
    // Các feature khác
    argocdPlugin,
    argocdTranslationsModule,
  ],
});
~~~

Deployment Summary và Deployment Lifecycle tabs được đăng ký tự động cho entity có Argo CD annotations. Tabs chỉ hiển thị cho người dùng được phép argocd.view.read; permission này còn yêu cầu catalog.entity.read theo permission topology của plugin.

## 11. Tích hợp với Classic/Legacy Frontend

Nếu app chưa dùng New Frontend System, import từ subpath /legacy:

~~~tsx
import {
  ArgocdDeploymentSummary,
  ArgocdDeploymentLifecycle,
  isArgocdConfigured,
} from '@backstage-community/plugin-argocd/legacy';
~~~

Thêm summary card vào Component overview:

~~~tsx
const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <EntitySwitch>
      <EntitySwitch.Case if={entity => Boolean(isArgocdConfigured(entity))}>
        <Grid item sm={12}>
          <ArgocdDeploymentSummary />
        </Grid>
      </EntitySwitch.Case>
    </EntitySwitch>
  </Grid>
);
~~~

Thêm deployment lifecycle vào nội dung CI/CD:

~~~tsx
const cicdContent = (
  <EntitySwitch>
    <EntitySwitch.Case if={entity => Boolean(isArgocdConfigured(entity))}>
      <Grid item sm={12}>
        <ArgocdDeploymentLifecycle />
      </Grid>
    </EntitySwitch.Case>
  </EntitySwitch>
);
~~~

Legacy frontend cần đăng ký translations theo README của plugin. Không import các component /legacy vào New Frontend System; hai cách tích hợp có vòng đời và API extension khác nhau.

## 12. Đọc Deployment Summary và Deployment Lifecycle

Argo CD frontend plugin cung cấp hai góc nhìn:

| Thành phần | Nội dung |
| --- | --- |
| Deployment Summary | Tóm tắt các Application được ánh xạ tới entity, trạng thái sync/health và thông tin triển khai |
| Deployment Lifecycle | Lịch sử các lần triển khai, revision và chi tiết thay đổi theo dữ liệu Argo CD |

Deployment Summary giúp trả lời nhanh Application có đang đồng bộ và khỏe mạnh không. Deployment Lifecycle giúp lần theo revision, commit và các lần triển khai trước để điều tra khi có thay đổi gây lỗi.

Plugin backend cũng cung cấp thông tin chi tiết như project, namespace, revision SHA, operation phase/message, destination, số resource được quản lý và số history entries qua các action API. Những dữ liệu này có thể được dùng trong dashboard hoặc workflow khác nếu đã được cấp quyền.

Mặc định frontend loại bỏ một số entry trùng trong Deployment history để giao diện gọn hơn. Nếu cần hiển thị đầy đủ lịch sử, cấu hình:

~~~yaml
argocd:
  fullDeploymentHistory: true
~~~

Chỉ bật khi người dùng thực sự cần xem toàn bộ history; số lượng revision lớn có thể làm trang khó đọc hơn.

## 13. Hiểu đúng Sync Status, Health Status và Operation Phase

Argo CD trả về các trạng thái độc lập:

| Trường | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Sync status | Synced, OutOfSync, Unknown | Desired state trong Git có khớp live state trên cluster không |
| Health status | Healthy, Suspended, Progressing, Missing, Degraded, Unknown | Đánh giá sức khỏe của resource/Application |
| Operation phase | Running, Succeeded, Failed, Error | Trạng thái của thao tác sync hoặc operation gần nhất |
| Revision | Git SHA/tag | Phiên bản source đã được Argo CD render và theo dõi |

Ví dụ:

- **Synced + Healthy:** desired state đã được áp dụng và tài nguyên được đánh giá khỏe mạnh.
- **OutOfSync + Healthy:** workload hiện tại có thể vẫn phục vụ, nhưng live state khác cấu hình mong muốn trong Git.
- **Synced + Degraded:** cluster đã khớp desired state nhưng một hoặc nhiều resource có health kém.
- **OutOfSync + Progressing:** có khác biệt và resource đang trong quá trình thay đổi hoặc chưa ổn định.
- **Unknown:** Argo CD chưa xác định được trạng thái; cần kiểm tra controller, API và resource health.

Không dùng riêng Synced làm tiêu chí xác nhận deployment thành công. Cũng không coi Healthy là bằng chứng mọi request nghiệp vụ hoạt động đúng; health check của Argo CD dựa trên trạng thái Kubernetes resource và custom health checks đã cấu hình.

## 14. Tích hợp nhiều Application và nhiều môi trường

Một Component có thể được triển khai thành nhiều Application, ví dụ một Application cho backend, một cho worker và một cho migration job. Có thể dùng selector chung nếu các Application mang label thống nhất:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: 'backstage.io/component=payments-api'
    argocd/project-name: payments
    argocd/instance-name: 'development,staging,production'
~~~

Để kết quả rõ ràng, cần có quy ước label và tên Application:

| Label/field | Ví dụ | Mục đích |
| --- | --- | --- |
| backstage.io/component | payments-api | Liên kết Application với Catalog Component |
| environment | production | Phân biệt môi trường |
| app.kubernetes.io/instance | payments-api-prod | Nhận diện instance workload |
| Argo CD Project | payments | Phân quyền và nhóm Application |
| Argo CD instance | production | Chọn control plane quản lý Application |

Không dựa hoàn toàn vào tên Application để suy ra môi trường nếu tên không theo quy ước. Metadata label, project và instance mapping nên được chuẩn hóa trong GitOps repository hoặc ApplicationSet template.

## 15. Kết hợp với Argo Rollouts và Kubernetes plugin

Argo CD cho biết trạng thái GitOps Application; Argo Rollouts cung cấp thông tin rollout nâng cao như canary/blue-green và AnalysisRuns. Community Argo CD frontend plugin có thể hiển thị Rollouts khi tích hợp với Kubernetes plugin.

Cài và cấu hình Kubernetes backend plugin, sau đó khai báo custom resources:

~~~yaml
kubernetes:
  customResources:
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: rollouts
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: analysisruns
~~~

ServiceAccount mà Kubernetes backend dùng cần quyền đọc custom resources. Ví dụ ClusterRole tối thiểu cho hai loại resource:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-argorollouts-read
rules:
  - apiGroups:
      - argoproj.io
    resources:
      - rollouts
      - analysisruns
    verbs:
      - get
      - list
~~~

Để ánh xạ Rollout với Catalog entity, Kubernetes resources cần label backstage.io/kubernetes-id tương ứng với entity name hoặc dùng Kubernetes label selector. Để liên kết Rollout với Argo CD Application, gắn label app.kubernetes.io/instance bằng tên GitOps Application.

Ví dụ:

~~~yaml
metadata:
  labels:
    backstage.io/kubernetes-id: payments-api
    app.kubernetes.io/instance: payments-api-production
~~~

Không cấp quyền create, update, patch hoặc delete nếu portal chỉ cần hiển thị trạng thái. Kubernetes RBAC cho plugin phải được giới hạn ở cluster/resource mà Backstage cần quan sát.

## 16. Dùng Argo CD Actions API trong Software Templates

Community Argo CD backend plugin có thể đăng ký actions với Backstage Actions API. Các action được cung cấp gồm:

| Action ID | Công dụng | Đặc tính |
| --- | --- | --- |
| backstage-community-argocd:create-resources | Tạo Argo CD Project và Application cho repository | Ghi dữ liệu, không idempotent; cần kiểm soát quyền |
| backstage-community-argocd:argocd:find-applications | Tìm Application theo tên trên các instance | Read-only, idempotent |
| backstage-community-argocd:argocd:get-application | Lấy chi tiết một Application | Read-only, idempotent |
| backstage-community-argocd:argocd:get-revision-details | Lấy author, ngày và commit message của revision | Read-only, idempotent |
| backstage-community-argocd:argocd:list-applications | Liệt kê Application theo instance, selector, project hoặc namespace | Read-only, idempotent |

Để bật discovery cho Actions API, cấu hình plugin source:

~~~yaml
backend:
  actions:
    pluginSources:
      - backstage-community-argocd
~~~

Sau đó kiểm tra danh sách action tại /create/actions. Các action được đăng ký cũng có thể được dùng trong Software Templates theo schema input/output mà backend plugin công bố.

Ví dụ template truy vấn Application:

~~~yaml
steps:
  - id: lookupDeployment
    name: Kiểm tra trạng thái Argo CD
    action: backstage-community-argocd:argocd:get-application
    input:
      instanceName: production
      appName: payments-api
      project: payments

  - id: report
    name: Ghi nhận kết quả
    action: debug:log
    input:
      message: |
        Application: ${{ steps.lookupDeployment.output.name }}
        Sync: ${{ steps.lookupDeployment.output.syncStatus }}
        Health: ${{ steps.lookupDeployment.output.healthStatus }}
        Revision: ${{ steps.lookupDeployment.output.revision }}
~~~

Ví dụ minh họa việc đọc dữ liệu; xác nhận output schema của phiên bản plugin đã cài trước khi sử dụng. Không dùng action tạo resource trong template công khai nếu chưa giới hạn owner, project, repository, destination và quyền thực thi. Với GitOps, ưu tiên tạo/cập nhật manifest trong Git để Argo CD reconcile thay vì gọi API tạo Application trực tiếp nếu quy trình của tổ chức yêu cầu mọi thay đổi phải qua review.

## 17. Bảo mật credential và Argo CD RBAC

Backend token là credential có thể đọc hoặc thay đổi Application tùy RBAC. Không dùng tài khoản admin cho tích hợp portal chỉ đọc. Tạo identity riêng, giới hạn project/application và chỉ cấp các quyền mà plugin cần.

Argo CD hỗ trợ Project Role token gắn với policy của một AppProject. Ví dụ role chỉ đọc Application trong project payments:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: payments
  namespace: argocd
spec:
  roles:
    - name: backstage-reader
      description: Read deployment state for Backstage
      policies:
        - p, proj:payments:backstage-reader, applications, get, payments/*, allow
~~~

Tạo token có thời hạn:

~~~bash
argocd proj role create-token payments backstage-reader --expires-in 24h
~~~

Lưu token vào secret manager, inject vào backend như ARGOCD_PROD_TOKEN và cấu hình trong app-config.yaml. Policy applications, get là điểm bắt đầu cho màn hình chỉ đọc trong phạm vi project; cần kiểm tra API calls thực tế và chỉ bổ sung quyền cần thiết nếu plugin sử dụng thêm resource/action.

Project Role token được giới hạn theo policy của AppProject. Nếu cần đọc nhiều project, có thể tạo role/token theo project hoặc dùng local service account/API token với RBAC được giới hạn rõ. Token không có expiry mặc định có thể tồn tại vô thời hạn; nên đặt expiry, rotation và quy trình revoke.

Có hai lớp quyền độc lập:

- **argocd.view.read** là permission của Backstage để kiểm soát ai được xem plugin/tab.
- **Argo CD RBAC** quyết định backend credential có thể đọc hoặc thay đổi Application nào ở Argo CD.

Cho phép xem tab trong Backstage không tự cấp quyền Argo CD; ngược lại, token backend có quyền rộng cũng không có nghĩa mọi người dùng Backstage nên được xem dữ liệu đó. Cần đồng bộ policy của portal với phân quyền ở nguồn dữ liệu.

## 18. TLS, network và quản lý nhiều môi trường

Backend phải kết nối tới Argo CD API qua HTTPS với certificate được tin cậy. Không tắt xác minh TLS trong production chỉ để khắc phục lỗi certificate. Nếu dùng private CA, cài CA chain vào runtime/container hoặc cấu hình trust store phù hợp.

Các nguyên tắc vận hành:

- Chỉ cho backend egress tới các Argo CD host đã cấu hình.
- Dùng token riêng cho production/staging/development.
- Không chia sẻ token giữa nhiều instance nếu không cần thiết.
- Không log token, Authorization header hoặc response nhạy cảm.
- Đặt timeout và retry hợp lý ở lớp HTTP/proxy nếu môi trường có latency cao.
- Kiểm tra DNS, ingress, reverse proxy và gRPC/HTTP2 requirements theo topology Argo CD.
- Nếu Argo CD bật applications-in-any-namespace, cấu hình namespacedApps và argocd/app-namespace theo phiên bản plugin và cách triển khai thực tế.
- localDevelopment: true chỉ dùng cho môi trường phát triển theo hướng dẫn plugin; không dùng như cách bỏ qua TLS trong production.

Với nhiều instance, nên có log fields chứa instance name, entity reference và application name để truy vết request lỗi. Tránh hiển thị token hoặc toàn bộ URL nội bộ nhạy cảm trong UI nếu người dùng không cần biết.

## 19. Nhận sự kiện triển khai và thông báo

Polling trạng thái giúp Backstage cập nhật dữ liệu khi người dùng mở trang hoặc khi backend truy vấn. Với các sự kiện cần phản hồi nhanh như sync succeeded, sync failed hoặc health degraded, có thể tích hợp Argo CD Notifications để gửi event tới Backstage.

Luồng khái quát:

1. Argo CD Notifications theo dõi trạng thái Application.
2. Trigger xác định sự kiện cần gửi, ví dụ sync operation hoàn tất hoặc health chuyển degraded.
3. Template tạo payload chỉ chứa thông tin cần thiết như application, project, revision, phase và timestamp.
4. Notification service gửi tới endpoint tích hợp của Backstage.
5. Backstage ghi nhận hoặc chuyển event tới UI/notification system phù hợp.

Không coi notification là nguồn trạng thái duy nhất. Event có thể bị trễ, lặp hoặc mất trong quá trình truyền; khi mở trang, nên có khả năng truy vấn trạng thái hiện tại từ Argo CD để đối chiếu. Notification nên mang correlation ID và application identity để tránh cập nhật nhầm entity.

## 20. Tích hợp công cụ tương ứng khi không dùng Argo CD

Không phải tổ chức nào cũng dùng Argo CD. Có thể giữ cùng nguyên tắc thiết kế và thay nguồn dữ liệu:

| Công cụ/nguồn | Dữ liệu có thể đưa vào Backstage | Cách tích hợp gợi ý |
| --- | --- | --- |
| GitHub Actions | Workflow runs, commit, job result, artifact links | GitHub Actions plugin hoặc backend integration dùng GitHub API |
| Jenkins | Job/build status, build number, console link | Jenkins plugin hoặc custom backend client |
| GitLab CI/CD | Pipeline, stage, job, environment deployment | GitLab integration/plugin hoặc custom API client |
| Kubernetes | Workloads, pods, events, rollout state | Kubernetes plugin với service account RBAC read-only |
| Flux CD | Kustomization/HelmRelease reconciliation, source revision | Flux integration nếu có trong plugin ecosystem hoặc custom backend module |
| Spinnaker/Octopus/Cloud deploy service | Release, environment, deployment history | Plugin tương ứng hoặc custom backend module |

Nếu chưa có plugin phù hợp, xây một backend integration theo mẫu:

1. Xác định nguồn dữ liệu là hệ thống nào và API nào là source of truth.
2. Thêm annotation vào Catalog entity để định danh project, pipeline, application hoặc environment.
3. Lưu base URL và credential trong backend configuration/secret manager.
4. Viết backend service gọi API nguồn, validate response và chuẩn hóa status.
5. Trả dữ liệu qua plugin API hoặc entity card; không gọi API nội bộ có credential trực tiếp từ browser.
6. Áp dụng Backstage permissions và quyền read-only ở hệ thống nguồn.
7. Bổ sung timeout, caching, pagination, rate-limit handling và observability.

Không dùng một trạng thái CI như success để đại diện cho deployment runtime. Nên thể hiện rõ nguồn và giai đoạn: Build, Release, GitOps Sync, Kubernetes Health hoặc Runtime Observability.

## 21. Troubleshooting tích hợp Argo CD

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy Deployment Summary/Lifecycle | Frontend plugin chưa cài, entity thiếu annotation hoặc user thiếu permission | Kiểm tra plugin registration, annotations và argocd.view.read |
| Backend trả 401 | Token hết hạn/sai hoặc credential ưu tiên không đúng | Kiểm tra secret, token instance và authentication configuration |
| Backend trả 403 | Argo CD RBAC không cho phép đọc Application/Project | Kiểm tra Project Role policy và application object |
| Application không được tìm thấy | Sai app-name, selector, project, namespace hoặc instance | So khớp annotation với Argo CD Application labels/spec |
| Một entity hiển thị nhiều Application ngoài dự kiến | Selector quá rộng hoặc không giới hạn project | Thu hẹp label selector, project và instance |
| Multi-instance truy vấn chậm | Không khai báo argocd/instance-name, plugin tìm trên mọi instance | Gắn instance name rõ ràng |
| app-name không trả đủ ứng dụng | Annotation này có giới hạn single-application compatibility | Chuyển sang argocd/app-selector |
| App namespace không đúng | Nhầm namespace Application resource với destination namespace | Kiểm tra argocd/app-namespace và spec.destination.namespace |
| Tab Argo CD không xuất hiện trong New Frontend System | Thiếu plugin hoặc translations module, hoặc permission bị từ chối | Kiểm tra features array và permission policy |
| Tab hiện nhưng dữ liệu rỗng | Backend không tìm được app hoặc request API lỗi | Kiểm tra backend log, Argo CD API và entity mapping |
| Rollout không hiển thị | Kubernetes customResources hoặc ClusterRole thiếu | Kiểm tra Rollouts/AnalysisRuns API group, version, plural và labels |
| Deployment history thiếu entry | Plugin loại bỏ duplicate history entries mặc định | Cân nhắc argocd.fullDeploymentHistory: true |
| Local chạy nhưng production fail | TLS CA, network, token hoặc DNS khác nhau | Kiểm tra certificate chain, network policy và runtime secret |
| Sync hiển thị thành công nhưng service lỗi | Sync status không đại diện health/runtime | Kiểm tra health status, Kubernetes conditions, metrics và logs |

Thứ tự điều tra nên là **Catalog entity/annotations → frontend plugin/permission → backend instance config → token/RBAC → Argo CD API → Application labels/project/namespace → Kubernetes resources**. Điều này giúp phân biệt lỗi mapping với lỗi xác thực và lỗi runtime.

## 22. Bài thực hành

Tích hợp Argo CD vào Component payments-api trong Backstage development environment:

1. Cài backend plugin và đăng ký trong backend entrypoint.
2. Cài frontend plugin và bật theo New Frontend System hoặc Classic Frontend System.
3. Tạo một Argo CD Project thử nghiệm tên payments.
4. Tạo Project Role backstage-reader chỉ có quyền đọc Application trong project.
5. Tạo token có expiry, lưu vào secret manager và inject vào backend runtime.
6. Cấu hình argocd.appLocatorMethods với instance name production và URL thử nghiệm.
7. Thêm argocd/app-selector, argocd/project-name và argocd/instance-name vào catalog-info.yaml.
8. Đăng ký Component và xác nhận plugin tìm đúng Application.
9. Mở Deployment Summary và Deployment Lifecycle, kiểm tra sync status, health status và revision.
10. Thử một Application OutOfSync hoặc Degraded trong môi trường lab để đọc đúng ý nghĩa trạng thái.
11. Nếu cần, bật Kubernetes plugin custom resources để quan sát Argo Rollouts/AnalysisRuns.
12. Kiểm tra user không có argocd.view.read không thấy tab; token backend không có quyền ghi/sync.
13. Thử token hết hạn hoặc sai instance URL để quan sát lỗi 401/network, sau đó khôi phục.
14. Thu hồi token thử nghiệm và xác nhận backend không còn truy cập được bằng token đó.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Backend plugin | Backend khởi động và mount plugin thành công | ... |
| Frontend plugin | Deployment tabs xuất hiện đúng entity | ... |
| Entity mapping | Selector/app name trỏ đúng Application | ... |
| Instance mapping | Đúng Argo CD instance được truy vấn | ... |
| Authentication | Token đọc được API, không lộ ở frontend/log | ... |
| Authorization | User permission và Argo CD RBAC được áp dụng | ... |
| Sync/health | Hiểu và hiển thị đúng hai trạng thái độc lập | ... |
| Lifecycle | Revision và history khớp Argo CD UI/API | ... |
| Multi-instance | Staging/production không bị trộn dữ liệu | ... |
| Rollouts (nếu bật) | Rollout và AnalysisRun được đọc đúng | ... |
| Revocation | Token thử nghiệm được thu hồi | ... |

## 23. Checklist production

Trước khi đưa tích hợp deployment vào developer portal production, hãy xác nhận:

- [ ] Đã chọn rõ Community, Roadie hoặc custom integration; package và annotation contract không bị trộn.
- [ ] Frontend và backend plugin tương thích với Backstage version đang pin.
- [ ] Backend kết nối Argo CD qua HTTPS với certificate được xác minh.
- [ ] argocd.appLocatorMethods khai báo đúng instance URL và tên logic.
- [ ] Mỗi instance có credential riêng và được lưu trong secret manager.
- [ ] Token có expiry/rotation/revoke; không dùng tài khoản admin cho read-only integration.
- [ ] Argo CD RBAC giới hạn project/application và chỉ cấp quyền cần thiết.
- [ ] argocd.view.read và catalog.entity.read được cấu hình theo policy người dùng.
- [ ] Catalog entity có argocd/app-selector hoặc argocd/app-name, không dùng cả hai.
- [ ] argocd/instance-name, argocd/project-name và argocd/app-namespace được dùng đúng nghĩa.
- [ ] Label selector thống nhất với labels của Argo CD Application.
- [ ] Đã hiểu khác biệt giữa Sync Status, Health Status, Operation Phase và CI status.
- [ ] Deployment history được cấu hình theo nhu cầu và không gây quá tải UI.
- [ ] Argo Rollouts/Kubernetes integration chỉ bật khi cần và dùng ClusterRole read-only.
- [ ] Actions API chỉ bật action ghi/tạo resource cho nhóm được phép.
- [ ] Không để frontend/browser nhận Argo CD token hoặc gọi API quản trị trực tiếp.
- [ ] Backend có timeout, logging an toàn, metrics và cảnh báo lỗi kết nối/API.
- [ ] Multi-instance mapping không quét toàn bộ instance nếu entity đã biết môi trường.
- [ ] Đã kiểm tra các trường hợp 401, 403, app not found, selector sai và TLS/network failure.
- [ ] Có quy trình xử lý token bị lộ, thu hồi credential và rà soát quyền định kỳ.
- [ ] Với công cụ khác Argo CD, trạng thái được gắn nhãn đúng nguồn và đúng giai đoạn vòng đời.

Người học hoàn thành chủ đề **Tích hợp DevOps — Kết nối thông tin triển khai từ Argo CD hoặc công cụ tương ứng** khi có thể cài frontend/backend plugin, cấu hình nhiều Argo CD instances, ánh xạ Catalog entity tới Application bằng annotations, đọc đúng sync/health/lifecycle, cấp quyền read-only và mở rộng sang Rollouts hoặc hệ thống CI/CD khác. Đây là nền tảng để **DEVOPS_BACKSTAGE** cung cấp một góc nhìn triển khai thống nhất, có thể truy vết và tuân thủ quyền truy cập trong developer portal.

## Tài liệu tham khảo

- [Backstage Community — Argo CD Frontend Plugin README](https://github.com/backstage/community-plugins/blob/main/workspaces/argocd/plugins/argocd/README.md)
- [Backstage Community — Argo CD Backend Plugin README](https://github.com/backstage/community-plugins/blob/main/workspaces/argocd/plugins/argocd-backend/README.md)
- [Backstage Community — Argo CD Plugin Workspace](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd)
- [Argo CD — API Documentation and Authentication](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/)
- [Argo CD — RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Argo CD — User Management and Project Role Tokens](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/)
- [Argo CD — Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)
- [Argo CD — Projects and Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
