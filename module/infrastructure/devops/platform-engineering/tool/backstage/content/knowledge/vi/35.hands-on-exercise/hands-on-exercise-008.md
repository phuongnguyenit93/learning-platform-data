# Tích hợp trạng thái pipeline hoặc Kubernetes vào trang entity

Trong module `DEVOPS_BACKSTAGE`, Backstage kết nối Software Catalog với các công cụ DevOps để developer xem thông tin dịch vụ tại một nơi. Một entity có thể mô tả owner, repository, tài liệu TechDocs và các tài nguyên runtime. Khi tích hợp trạng thái pipeline hoặc Kubernetes vào trang entity, người dùng có thể trả lời nhanh những câu hỏi vận hành: bản build gần nhất đang thành công hay thất bại, workload đang chạy phiên bản nào, Pod nào chưa Ready và dịch vụ thuộc nhóm nào.

Bài thực hành này sử dụng entity `payments-api`. Bạn sẽ khai báo metadata trong Software Catalog, gắn nhãn workload Kubernetes với entity, cấu hình Kubernetes plugin theo quyền chỉ đọc và thêm tab trạng thái vào entity page. Bài cũng trình bày nhánh tích hợp CI/CD bằng GitHub Actions plugin để bạn chọn nguồn trạng thái phù hợp. Cuối bài, bạn kiểm thử quyền truy cập, dữ liệu hiển thị, xử lý lỗi tích hợp và chuẩn bị portal an toàn trước khi triển khai.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Xác định entity cần liên kết với pipeline hoặc Kubernetes workload.
- Khai báo owner, system, repository và annotation đúng trong `catalog-info.yaml`.
- Kết nối Kubernetes plugin với cluster bằng danh tính chỉ đọc.
- Gắn nhãn Deployment/Pod để Backstage tìm đúng tài nguyên của entity.
- Thêm tab Kubernetes vào trang entity bằng frontend plugin.
- Tích hợp trạng thái pipeline từ provider phù hợp và hiển thị trên cùng entity page.
- Phân biệt metadata ownership của Catalog với quyền truy cập thật ở Kubernetes, GitHub hoặc hệ thống CI/CD.
- Kiểm thử đường đi dữ liệu, chẩn đoán lỗi và triển khai thay đổi portal an toàn.

## 2. Kiến trúc tích hợp

Backstage không tự suy ra mọi trạng thái vận hành chỉ từ tên component. Các hệ thống phải có khóa liên kết ổn định để plugin biết dữ liệu nào thuộc entity nào.

```mermaid
flowchart LR
    A[Software Catalog Entity<br/>payments-api] --> B[Entity Page]
    A --> C[Annotations / Owner / System]
    C --> D[Kubernetes Plugin]
    C --> E[CI/CD Plugin]
    D --> F[Kubernetes Backend]
    F --> G[Kubernetes API<br/>Deployments / Pods / Services]
    E --> H[CI Provider API<br/>Workflow Runs]
    B --> I[Kubernetes Tab]
    B --> J[CI/CD Tab]
    G --> I
    H --> J
```

Luồng dữ liệu có thể tóm tắt như sau:

1. Software Catalog lưu entity và các annotation liên kết.
2. Frontend đọc entity hiện tại rồi hiển thị plugin phù hợp.
3. Backend plugin dùng credential được cấu hình ở phía server để truy vấn Kubernetes hoặc CI provider.
4. Plugin ánh xạ kết quả về entity và render trạng thái trên trang entity.

Entity annotation là khóa liên kết, không phải credential. `spec.owner` mô tả nhóm chịu trách nhiệm; nó không tự cấp quyền xem Pod, đọc log hoặc chạy pipeline.

## 3. Chuẩn bị entity và metadata ownership

Tạo hoặc cập nhật `catalog-info.yaml` trong repository của `payments-api`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API xử lý thanh toán và trạng thái giao dịch
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: payments
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir: .
  tags:
    - java
    - payments
    - kubernetes
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

Các giá trị `acme`, namespace, owner, system và resource là ví dụ; thay bằng tên thực tế trong Catalog của bạn. `backstage.io/kubernetes-id` là khóa dùng để tìm workload được gắn nhãn tương ứng. `backstage.io/kubernetes-namespace` giới hạn namespace cần tra cứu. `github.com/project-slug` cho GitHub Actions plugin biết repository nào chứa workflow.

### 3.1. Khai báo owner trong Software Catalog

Entity `group:default/payments` phải tồn tại trong Catalog, ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm sở hữu dịch vụ thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
```

Trong tổ chức thực tế, Group thường được đồng bộ từ nguồn danh tính hoặc directory provider. Không tạo Group giả chỉ để làm cho entity hợp lệ; hãy dùng đúng namespace và tên owner đã được tổ chức quản lý.

### 3.2. Kiểm tra entity sau khi đăng ký

Đăng ký `catalog-info.yaml` theo luồng Catalog Import hoặc cơ chế discovery mà tổ chức đang dùng. Mở Catalog và xác minh:

- Entity có kind `Component`, tên `payments-api` và namespace mong muốn.
- Owner trỏ tới Group hợp lệ.
- System và dependency được resolve đúng.
- Annotation Kubernetes và GitHub repository xuất hiện trong metadata.
- TechDocs reference trỏ tới vị trí tài liệu hợp lệ nếu repository đã bật TechDocs.

Nếu entity chưa xuất hiện, kiểm tra catalog location, quyền đọc repository và lỗi ingestion trước khi tiếp tục cấu hình plugin.

## 4. Gắn nhãn Kubernetes resource với entity

Kubernetes plugin cần tìm đúng resource của `payments-api`. Gắn cùng khóa `backstage.io/kubernetes-id` vào metadata của workload và Pod template.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
  labels:
    app.kubernetes.io/name: payments-api
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.com/payments-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
```

Thay image digest bằng giá trị thật từ registry. Selector của Deployment vẫn dùng label ứng dụng riêng; không thay selector hiện có chỉ để thêm annotation Backstage. Nhãn liên kết nên được thêm vào cả resource và Pod template để plugin có thể liên hệ workload và Pod.

Nếu một entity có nhiều workload, hãy chọn quy ước nhãn nhất quán. Có thể dùng selector annotation để tìm theo label khác khi cần, nhưng cần tránh một selector quá rộng khiến entity hiển thị tài nguyên của dịch vụ khác. Không gắn cùng một ID cho hai component không liên quan.

Áp dụng manifest và kiểm tra nhãn:

```bash
kubectl apply -f k8s/payments-api-deployment.yaml

kubectl get deployment payments-api -n payments \
  -o jsonpath='{.metadata.labels.backstage\.io/kubernetes-id}{"\n"}'

kubectl get pods -n payments \
  -l backstage.io/kubernetes-id=payments-api --show-labels
```

Kết quả mong đợi là Deployment và các Pod của `payments-api` có cùng ID. Nếu workload được tạo bởi Helm, Kustomize hoặc Software Template, cập nhật nguồn manifest/template để nhãn không bị mất ở lần render hoặc deploy kế tiếp.

## 5. Cấu hình Kubernetes plugin backend

Kubernetes plugin gồm phần backend truy vấn Kubernetes API và phần frontend hiển thị tài nguyên trong entity page. Cài package tương thích với phiên bản Backstage đang dùng; kiểm tra release notes và lockfile của repository thay vì nâng riêng một package lên phiên bản không tương thích.

Trong monorepo Backstage dùng Yarn, ví dụ cài package:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
yarn --cwd packages/app add @backstage/plugin-kubernetes
```

### 5.1. Đăng ký backend plugin

Với backend system mới, thêm plugin vào `packages/backend/src/index.ts`:

```typescript
backend.add(import('@backstage/plugin-kubernetes-backend'));
```

Đặt dòng này cùng các backend plugin khác trước `backend.start()`. Nếu ứng dụng đang dùng backend system cũ, làm theo hướng dẫn migration của đúng phiên bản Backstage; không trộn cấu hình router cũ và backend module mới trong cùng một lần thay đổi nếu chưa có kế hoạch chuyển đổi.

### 5.2. Khai báo cluster locator

Trong `app-config.yaml`, cấu hình cluster mà backend được phép đọc:

```yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: payments-prod
          url: https://kubernetes-api.example.internal
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_BACKSTAGE_TOKEN}
          caData: ${K8S_BACKSTAGE_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
          namespaces:
            - payments
```

Đây là cấu hình minh họa cho cluster locator dùng service account. Định dạng credential và trường cấu hình có thể thay đổi theo phiên bản plugin; đối chiếu schema của package đã cài trước khi áp dụng. Token và CA data phải được cấp qua secret manager hoặc environment injection ở backend runtime, không commit giá trị thật vào Git.

`multiTenant` cho phép plugin tìm resource theo entity và cluster/namespace mapping. Nếu tổ chức dùng Kubernetes service locator hoặc cluster discovery riêng, chọn locator tương ứng và khai báo rõ cluster nào thuộc phạm vi portal.

### 5.3. RBAC chỉ đọc cho Backstage

Backend chỉ cần đọc trạng thái workload. Tạo ServiceAccount cho backend trong namespace `backstage`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backstage-kubernetes-reader
  namespace: backstage
```

Cấp Role chỉ đọc resource trong namespace `payments`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-kubernetes-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
      - endpoints
      - events
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources:
      - deployments
      - replicasets
      - statefulsets
      - daemonsets
    verbs: ["get", "list", "watch"]
  - apiGroups: ["batch"]
    resources:
      - jobs
      - cronjobs
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources:
      - ingresses
    verbs: ["get", "list", "watch"]
---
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
  kind: Role
  name: backstage-kubernetes-reader
```

Role này chỉ là ví dụ tối thiểu; resource cần thiết phụ thuộc loại workload và khả năng của plugin/version. Nếu cần metrics, cấp quyền đọc resource metrics riêng và cấu hình metrics provider phù hợp. Không cấp `secrets`, `pods/exec`, `pods/portforward`, quyền create/update/delete hoặc `cluster-admin` cho mục tiêu chỉ hiển thị trạng thái.

Nếu portal cần xem nhiều namespace, tạo Role/RoleBinding theo từng namespace được phê duyệt hoặc dùng ClusterRole/ClusterRoleBinding được giới hạn cẩn thận. Không mở quyền cluster-wide chỉ vì tiện cấu hình.

### 5.4. Kiểm tra quyền trước khi bật giao diện

Kiểm tra RoleBinding đã cấp đúng danh tính:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list deployments \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i get secrets \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments
```

Hai lệnh đầu cần trả `yes`; lệnh đọc Secret cần trả `no`. Nếu lệnh impersonation yêu cầu quyền của cluster admin, người thực hiện phải dùng danh tính có quyền kiểm tra phù hợp; không cấp quyền đó cho Backstage runtime.

## 6. Thêm Kubernetes tab vào entity page

Trong `packages/app/src/components/catalog/EntityPage.tsx`, import component và predicate của plugin:

```typescript
import {
  EntityKubernetesContent,
  isKubernetesAvailable,
} from '@backstage/plugin-kubernetes';
import {
  EntityLayout,
  EntitySwitch,
} from '@backstage/plugin-catalog';
```

Thêm route vào layout của entity:

```tsx
const serviceEntityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      {/* Giữ các card overview hiện có của ứng dụng */}
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <EntityAboutCard variant="gridItem" />
        </Grid>
      </Grid>
    </EntityLayout.Route>

    <EntitySwitch>
      <EntitySwitch.Case if={isKubernetesAvailable}>
        <EntityLayout.Route path="/kubernetes" title="Kubernetes">
          <EntityKubernetesContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
```

Đoạn trên minh họa vị trí route; giữ nguyên các import, card và layout hiện tại của ứng dụng. Nếu `EntityPage.tsx` đã có `EntitySwitch`, thêm `Case` Kubernetes vào switch hiện có thay vì tạo layout lồng nhau. Component `EntityKubernetesContent` hiển thị khi entity có annotation/metadata mà plugin nhận diện.

Khởi động app, mở entity `payments-api` và chọn tab Kubernetes. Kiểm tra plugin hiển thị đúng cluster, namespace, Deployment và Pod. Không dùng trạng thái Pod từ một namespace khác để kết luận entity đang khỏe.

## 7. Nhánh thay thế: tích hợp trạng thái pipeline CI/CD

Nếu mục tiêu của entity page là cho developer biết lần build/deploy gần nhất, có thể tích hợp plugin dành cho CI provider. Backstage không áp đặt một API pipeline duy nhất cho mọi hệ thống; plugin cần khớp provider đang dùng và cách tổ chức workflow.

Ví dụ với GitHub Actions:

1. Cài `@backstage/plugin-github-actions` vào app theo phiên bản Backstage hiện tại.
2. Khai báo annotation `github.com/project-slug: acme/payments-api` trong Component entity.
3. Cấu hình proxy/backend credential để gọi GitHub API từ server.
4. Thêm `EntityGithubActionsContent` vào route CI/CD trên entity page.

Ví dụ route frontend:

```tsx
import {
  EntityGithubActionsContent,
  isGithubActionsAvailable,
} from '@backstage/plugin-github-actions';

// Thêm vào EntityLayout hiện có:
<EntitySwitch>
  <EntitySwitch.Case if={isGithubActionsAvailable}>
    <EntityLayout.Route path="/ci-cd" title="CI/CD">
      <EntityGithubActionsContent />
    </EntityLayout.Route>
  </EntitySwitch.Case>
</EntitySwitch>
```

Ví dụ proxy endpoint:

```yaml
proxy:
  endpoints:
    '/github-actions/api':
      target: https://api.github.com
      changeOrigin: true
      headers:
        Authorization: Bearer ${GITHUB_ACTIONS_READ_TOKEN}
        Accept: application/vnd.github+json
        X-GitHub-Api-Version: '2022-11-28'
```

Đường dẫn proxy và các thiết lập provider phải khớp hướng dẫn của phiên bản GitHub Actions plugin đang cài. Dùng token fine-grained chỉ có quyền đọc metadata repository và Actions/workflow run cần thiết. Token được inject vào backend proxy; không đưa vào `app-config` công khai, frontend bundle, catalog annotation hoặc browser storage.

Nếu tổ chức dùng Jenkins, GitLab CI, Azure DevOps hoặc một hệ thống nội bộ, chọn plugin tương ứng hoặc viết integration plugin nhỏ theo API được hỗ trợ. Đừng gắn annotation GitHub vào repository không dùng GitHub Actions chỉ để làm ví dụ hoạt động.

### 7.1. Đặt pipeline và Kubernetes status cạnh nhau

Một entity page có thể có hai tab:

- **CI/CD:** workflow run, branch/commit, trạng thái build/test/deploy và thời điểm chạy gần nhất.
- **Kubernetes:** cluster, namespace, Deployment rollout, Pod readiness và trạng thái runtime.

Hai nguồn dữ liệu bổ sung cho nhau. Pipeline xanh không chứng minh workload đã rollout thành công; Pod Ready không chứng minh pipeline, test hoặc business check đã đạt. Người vận hành cần xem commit/image digest trong pipeline và đối chiếu với image đang chạy ở Kubernetes.

## 8. Liên kết Software Templates và TechDocs với trải nghiệm entity

Khi developer tạo service mới bằng Software Template, template nên sinh sẵn metadata và nhãn để entity page hoạt động ngay:

- `catalog-info.yaml` có `spec.owner`, `spec.system`, repository annotation và Kubernetes ID.
- Deployment manifest có cùng `backstage.io/kubernetes-id` trên resource/Pod labels.
- Pipeline workflow được đặt trong repository và có thể được plugin CI provider nhận diện.
- TechDocs cấu hình `mkdocs.yml` và annotation `backstage.io/techdocs-ref` nếu template tạo tài liệu.
- README/runbook chỉ dẫn cách debug health check, rollout và pipeline.

Nhờ vậy, service mới không cần người tạo nhớ thêm từng annotation thủ công. Tuy nhiên, template phải dùng owner/system hợp lệ từ form input hoặc policy; không hardcode cùng một team cho mọi component.

TechDocs có thể được mở từ cùng entity page, giúp developer chuyển từ trạng thái runtime sang runbook và kiến trúc mà không rời portal. Nội dung TechDocs nên giải thích ownership, dependency, dashboard, cảnh báo và quy trình ứng phó; không đưa credential hoặc endpoint nội bộ nhạy cảm vào tài liệu hiển thị rộng.

## 9. Identity, ownership và quyền truy cập dữ liệu

Có ba lớp cần phân biệt:

| Lớp | Câu hỏi trả lời | Cơ chế |
|---|---|---|
| Catalog ownership | Ai chịu trách nhiệm với component? | `spec.owner`, Group/User entity và quan hệ catalog |
| Backstage identity | Ai đang đăng nhập portal? | Authentication provider, sign-in resolver và user/group identity |
| Runtime authorization | Backend được phép đọc hoặc thao tác tài nguyên nào? | Kubernetes RBAC, GitHub token scope, CI provider permission và Backstage permission policy |

Một user thuộc Group `payments` không tự động được Kubernetes cấp quyền. Tương tự, Backstage backend dùng một service account đọc Pod có thể nhìn thấy dữ liệu của nhiều entity; nếu mọi người dùng portal đều xem được trang đó, cần đánh giá liệu đó có đúng chính sách dữ liệu hay không.

Với thông tin runtime nhạy cảm hoặc nhiều tenant:

- Giới hạn cluster/namespace mà backend plugin được phép truy cập.
- Không cấp quyền đọc Secret, exec hoặc sửa workload nếu chỉ cần status.
- Áp dụng Backstage permission framework hoặc cơ chế phân quyền ở backend/proxy nếu một số entity chỉ được nhóm nhất định xem.
- Không coi việc ẩn tab trên frontend là kiểm soát bảo mật duy nhất; backend vẫn phải xác thực/ủy quyền request.
- Tách credential theo môi trường hoặc trust boundary khi portal quản lý nhiều cluster.
- Ghi audit cho truy cập và thay đổi quyền; không log token hoặc dữ liệu secret.

## 10. Kiểm thử tích hợp end-to-end

Thực hiện theo trình tự để khoanh vùng lỗi:

### Bước 1 — Kiểm tra Catalog

- Mở entity `payments-api`.
- Xác nhận owner, system, repository annotation và Kubernetes annotation.
- Xác nhận không có duplicate entity hoặc catalog processing error.

### Bước 2 — Kiểm tra Kubernetes discovery

- Xác nhận backend có thể kết nối cluster qua TLS.
- Xác nhận service account đọc được Pod/Deployment trong namespace `payments`.
- Xác nhận service account không đọc được Secret.
- Đối chiếu `backstage.io/kubernetes-id` ở entity và resource/Pod.
- Mở tab Kubernetes và kiểm tra workload hiển thị đúng.

### Bước 3 — Kiểm tra trạng thái thực

Trong cluster thử nghiệm, cập nhật image hoặc readiness probe có kiểm soát để tạo một rollout đang diễn ra. Quan sát:

- Desired replicas và available replicas.
- Pod Pending/Ready/NotReady và restart count.
- Deployment rollout status và events.
- Thời điểm trạng thái thay đổi trên entity page.

Không cố tình làm hỏng production để kiểm tra giao diện. Dùng namespace lab hoặc môi trường staging.

### Bước 4 — Kiểm tra CI/CD (nếu triển khai nhánh này)

- Xác nhận repository slug đúng với entity.
- Chạy workflow test có kết quả thành công và một lần thất bại có chủ đích trong repository lab.
- Kiểm tra entity page hiển thị đúng run, branch/commit và status.
- Xác nhận token chỉ được dùng phía backend và không xuất hiện trong DevTools/network response.

### Bước 5 — Đối chiếu pipeline với runtime

So sánh commit/digest trong workflow run với image reference của Deployment và Pod. Nếu pipeline vừa deploy commit `abc123` nhưng Pod vẫn chạy digest cũ, trạng thái CI xanh không có nghĩa release đã đến cluster. Ghi nhận thời gian đồng bộ và điều tra rollout/GitOps controller.

## 11. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Entity không có tab Kubernetes | Thiếu annotation hoặc predicate không khớp | Kiểm tra entity metadata và `isKubernetesAvailable` |
| Tab mở nhưng không có resource | Label ID sai, namespace sai hoặc selector quá hẹp | Đối chiếu annotation với Pod/Deployment labels và namespace |
| Backend trả 401/403 | Token hết hạn hoặc RBAC thiếu quyền đọc | Kiểm tra backend log, token injection và `kubectl auth can-i` |
| Backend không kết nối cluster | URL, CA, DNS, network policy hoặc TLS sai | Kiểm tra kết nối từ backend runtime và chứng thư CA |
| Deployment có nhưng Pod không hiển thị | Pod template thiếu label hoặc plugin query loại resource khác | Kiểm tra label trên Pod, selector và plugin version |
| Metrics không xuất hiện | Metrics API chưa được bật hoặc thiếu quyền | Kiểm tra metrics-server/provider và cấu hình plugin; trạng thái workload vẫn có thể hiển thị |
| GitHub Actions tab trống | Repository annotation sai, proxy route/token sai hoặc không có workflow run | Kiểm tra project slug, proxy log và quyền Actions read |
| Pipeline xanh nhưng runtime cũ | Pipeline chỉ build/test hoặc deploy chưa hoàn tất | Đối chiếu digest/commit với image đang chạy và rollout status |
| Người không thuộc team xem được dữ liệu nhạy cảm | Backend dùng shared identity và thiếu authorization theo entity | Rà soát permission policy và phạm vi dữ liệu được phép hiển thị |

Không khắc phục lỗi 403 bằng cách cấp `cluster-admin` hoặc token owner toàn quyền. Xác định chính xác API/resource cần đọc rồi mở quyền tối thiểu.

## 12. Triển khai portal an toàn

Trước khi đưa tích hợp vào production portal:

1. Khóa phiên bản plugin theo Backstage release và kiểm tra dependency compatibility.
2. Lưu credential trong secret manager hoặc secret injection của runtime.
3. Bật TLS verification; không dùng `skipTLSVerify: true` để né lỗi CA.
4. Cấp Kubernetes RBAC chỉ đọc và giới hạn namespace/cluster.
5. Cấp CI token theo repository và permission tối thiểu.
6. Kiểm tra quyền truy cập entity/runtime data theo nhóm người dùng.
7. Giới hạn egress backend đến Kubernetes API và CI provider cần thiết.
8. Bật health check, structured logs, metrics và alert cho backend plugin.
9. Không đưa secret, token hoặc payload nhạy cảm vào Catalog metadata/TechDocs.
10. Có rollback cho cấu hình/plugin nếu backend startup hoặc entity page lỗi.

Khi triển khai qua Kubernetes, có thể dùng Rolling Update cho Backstage backend/frontend nếu hai phiên bản tương thích với database, plugin API và config. Theo dõi readiness, error rate và backend dependency trước khi mở rộng replica. Nếu plugin yêu cầu migration hoặc thay đổi cấu hình không tương thích, thực hiện theo quy trình migration của Backstage thay vì giả định chỉ đổi image là đủ.

## 13. Bài tập mở rộng

### Bài tập A — Hiển thị Kubernetes status

1. Tạo entity `payments-api` với owner và Kubernetes annotations.
2. Thêm `backstage.io/kubernetes-id` vào Deployment và Pod labels.
3. Cấu hình Kubernetes backend với service account read-only.
4. Thêm Kubernetes tab vào EntityPage.
5. Chụp lại trạng thái Deployment/Pod và ghi nhận một trường hợp Pod NotReady.

### Bài tập B — Hiển thị pipeline status

1. Gắn repository slug vào entity.
2. Cài plugin CI provider phù hợp (GitHub Actions nếu dùng GitHub).
3. Cấu hình backend proxy/token có quyền đọc tối thiểu.
4. Thêm tab CI/CD vào entity page.
5. Chạy workflow thành công và thất bại trong repository lab; đối chiếu status trên portal.

### Bài tập C — Nối pipeline với runtime

1. Lấy commit và image digest từ pipeline run.
2. Đối chiếu với Deployment Pod template và runtime image ID.
3. Tạo một rollout staging có readiness delay.
4. Quan sát pipeline status và Kubernetes status thay đổi ở hai thời điểm khác nhau.
5. Viết runbook chỉ rõ ai xử lý khi pipeline xanh nhưng workload chưa đạt Available.

### Tiêu chí hoàn thành

| Hạng mục | Bằng chứng đạt |
|---|---|
| Catalog metadata | Entity có owner, system, repository và annotation đúng |
| Kubernetes mapping | Workload và Pod được liên kết đúng entity bằng label |
| Backend access | Plugin truy vấn được resource cần thiết; không đọc được Secret |
| Entity page | Tab Kubernetes hoặc CI/CD hiển thị trạng thái thật của đúng entity |
| Version traceability | Có thể đối chiếu pipeline commit/digest với image đang chạy |
| Security | Credential chỉ ở backend, TLS bật, quyền tối thiểu và access boundary được kiểm tra |
| Operations | Có hướng dẫn troubleshooting và rollback cấu hình plugin |

## 14. Checklist trước khi bàn giao

- [ ] `catalog-info.yaml` có `spec.owner` và các annotation cần thiết.
- [ ] Owner/Group tồn tại và được đồng bộ đúng trong Catalog.
- [ ] Kubernetes ID ở entity khớp với label trên Deployment và Pod.
- [ ] Backend plugin được đăng ký đúng với backend system của phiên bản đang dùng.
- [ ] Cluster locator trỏ đúng API endpoint và xác minh TLS.
- [ ] Service account có quyền get/list/watch cần thiết trong phạm vi được duyệt.
- [ ] Service account không có quyền đọc Secret hoặc thay đổi workload.
- [ ] Entity page chỉ hiển thị tab khi entity có annotation tương ứng.
- [ ] Pipeline plugin trỏ đúng repository và credential chỉ có quyền đọc.
- [ ] Commit/image digest của pipeline có thể đối chiếu với runtime.
- [ ] Permission policy và visibility của dữ liệu đã được rà soát.
- [ ] Backend log/metric không làm lộ token hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm tra tình huống plugin mất kết nối, RBAC thiếu quyền và workload NotReady.
- [ ] Có người sở hữu tích hợp, runbook và kế hoạch rollback.

Khi hoàn thành, trang entity của `payments-api` trở thành điểm tra cứu vận hành: developer biết ai sở hữu dịch vụ, repository và tài liệu nằm ở đâu, pipeline đang ở trạng thái nào và workload Kubernetes đang chạy ra sao. Chất lượng tích hợp phụ thuộc vào metadata liên kết chính xác, backend credential có quyền tối thiểu và khả năng đối chiếu trạng thái giữa pipeline với runtime; chỉ hiển thị một badge xanh là chưa đủ để chứng minh release đã hoạt động đúng.
