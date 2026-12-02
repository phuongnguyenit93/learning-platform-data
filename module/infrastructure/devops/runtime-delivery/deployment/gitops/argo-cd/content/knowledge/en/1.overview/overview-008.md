# Kiến thức Git, Kubernetes, Helm, Kustomize và mạng cần chuẩn bị

Argo CD nối nguồn cấu hình với Kubernetes bằng một vòng lặp đối soát. Để học hiệu quả, bạn cần đọc được thay đổi trong Git, hiểu tài nguyên Kubernetes, dựng được manifest từ Helm/Kustomize và xác định được đường kết nối đang gặp lỗi. Không cần trở thành chuyên gia ở mọi lĩnh vực trước khi bắt đầu, nhưng phải biết mỗi lớp chịu trách nhiệm cho việc gì.

Bài học thuộc chương **Tổng quan** của module `DEVOPS_ARGO_CD`, chuẩn bị nền tảng cho Application, ApplicationSet, đồng bộ, quản lý quyền, phát hiện drift và vận hành GitOps. Mục tiêu là làm được các thao tác nhỏ có thể kiểm chứng, rồi đưa chúng vào quy trình Argo CD ở các bài tiếp theo.

## 1. Nhìn toàn bộ luồng trước khi học từng công cụ

```mermaid
flowchart LR
    U[Người phát triển] --> G[Git: cấu hình đã commit]
    G --> R[Dựng manifest: YAML / Helm / Kustomize]
    R --> A[Argo CD đối chiếu và đồng bộ]
    A --> K[Kubernetes API]
    K --> W[Controller và workload]
    W --> S[Service và đường truy cập]
```

Mỗi phần kiến thức giải quyết một câu hỏi:

| Nền tảng | Câu hỏi cần tự trả lời | Dấu hiệu đã đủ để bắt đầu |
|---|---|---|
| Git | Argo CD đang đọc phiên bản cấu hình nào? | Xác định được repo, nhánh/commit và diff của một thay đổi |
| Kubernetes | Manifest tạo tài nguyên gì và controller thực hiện thế nào? | Đọc Deployment/Service, context, namespace và events |
| Helm | Values nào tạo ra manifest cuối cùng? | Render chart và giải thích một giá trị đầu ra |
| Kustomize | Base/overlay thay đổi tài nguyên nào? | Build overlay và đối chiếu manifest kết quả |
| Mạng | Thành phần nào đang kết nối đến đâu? | Tách được DNS, TCP, TLS, xác thực và đường vào dịch vụ |

Khi gặp sự cố, hãy đặt nó vào đúng đoạn của luồng. Repo không đọc được, manifest render sai và Pod không sẵn sàng là ba loại vấn đề khác nhau dù đều có thể xuất hiện trên cùng màn hình Argo CD.

## 2. Git: từ thư mục đang sửa đến revision có thể triển khai

### 2.1. Các khái niệm tối thiểu

Git có working tree, vùng staging/index và các commit. Commit ghi một snapshot có định danh; branch là một tham chiếu có thể chuyển sang commit mới. Remote giúp trao đổi lịch sử với kho khác. Cần phân biệt thay đổi chỉ có trên máy với commit đã được chia sẻ đến nguồn mà Argo CD đọc. [Git Glossary](https://git-scm.com/docs/gitglossary)

Ví dụ thực tế:

```text
Bạn sửa values-dev.yaml trên laptop
             |
             | git add + git commit
             v
Commit mới tồn tại trong repo local
             |
             | git push / quy trình merge của nhóm
             v
Revision mới có ở nguồn Git mà Argo CD theo dõi
```

Lưu file chưa làm Argo CD thấy thay đổi. Commit chưa được push hoặc chưa vào nhánh được theo dõi cũng chưa trở thành đầu vào mới của Application đó.

### 2.2. Đọc đúng thay đổi trước khi phát hành

Trong một repo thực hành đã có sẵn:

```bash
git status --short
git branch --show-current
git rev-parse HEAD
git log -5 --oneline
git diff
git diff --cached
```

Bạn cần giải thích được:

- File nào chỉ mới sửa và file nào đã được stage?
- Commit hiện tại là gì?
- Diff thay image, replica, tài nguyên, endpoint hay quyền truy cập?
- Thay đổi có tác động đến một môi trường hay một base dùng chung?

Khi xem remote, tránh chia sẻ URL có token nhúng. Dùng credential helper hoặc cơ chế xác thực của tổ chức; không đưa mật khẩu, private key hoặc access token vào manifest để tiện thử nghiệm.

### 2.3. Revision phải được hiểu theo loại nguồn

Trong Application dùng Git, `targetRevision` có thể chọn nhánh, tag hoặc commit. Nhánh có thể tiếp tục di chuyển; commit cụ thể giúp xác định chính xác snapshot cần đọc. Đối với chart lấy từ Helm repository, revision chọn phiên bản chart, không phải Git commit. Hãy đọc cấu hình nguồn trước khi diễn giải cùng một tên trường.

Ví dụ câu hỏi kiểm tra: “Application trỏ đến `main`, nhưng tôi vừa push vào `feature/change-probe`; vì sao cluster chưa thay đổi?” Câu trả lời cần bắt đầu ở quan hệ nguồn/revision, trước khi nghĩ đến refresh hoặc sync lại.

### 2.4. Hiểu hoàn tác bằng lịch sử mới

`git revert` tạo commit mới đảo tác động của commit được chọn; đây là kiến thức cần có để hiểu cách đưa một thay đổi hoàn tác vào nguồn cấu hình. Không nên đánh đồng nó với việc xóa lịch sử hoặc trả trạng thái live về một phiên bản cũ. [git-revert](https://git-scm.com/docs/git-revert)

Trong lab, thực hiện hoàn tác một commit nhỏ trên nhánh riêng và đọc diff của commit mới. Với commit merge hoặc thay đổi có phụ thuộc, phải hiểu nội dung đảo ngược trước khi áp dụng. Một commit hoàn tác manifest cũng không tự phục hồi dữ liệu đã bị migration thay đổi.

## 3. Kubernetes: đọc tài nguyên và quan hệ điều khiển

### 3.1. Đọc được cấu trúc manifest

Kubernetes object thường có `apiVersion`, `kind`, `metadata` và phần mô tả cấu hình. `spec` biểu diễn trạng thái mong muốn; `status` phản ánh thông tin được hệ thống quan sát/cập nhật. Controller sử dụng mô hình này để đưa trạng thái thực tế về đích. [Objects In Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/)

Với một Deployment, cần chỉ được các trường sau:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: argocd-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
```

Đọc bằng lời: “Deployment `web` ở namespace `argocd-lab`, yêu cầu hai replica, tạo Pod có label `app: web`, container dùng image đã chỉ định.” Đây là cấu hình cho controller, không phải bản mô tả hai Pod có tên cố định.

### 3.2. Nắm chức năng của những tài nguyên thường gặp

| Tài nguyên/khái niệm | Điều cần biết khi học Argo CD |
|---|---|
| Namespace | Phạm vi của nhiều tài nguyên; không phải mọi tài nguyên đều thuộc namespace |
| Deployment, ReplicaSet, Pod | Quan hệ sở hữu và rollout của workload |
| Service | Đường truy cập ổn định đến tập backend phù hợp |
| ConfigMap, Secret | Cách cấu hình được đưa vào workload; Secret không đồng nghĩa được phép commit plaintext |
| Job | Công việc cần chạy đến hoàn tất, thường xuất hiện trong tác vụ triển khai |
| ServiceAccount và RBAC | Danh tính/quyền truy cập Kubernetes API |
| CRD và custom resource | Khai báo một loại tài nguyên mới và đối tượng của loại đó |
| PVC | Yêu cầu lưu trữ; vòng đời dữ liệu cần xem riêng khi xóa/khôi phục ứng dụng |

Đặc biệt, phân biệt **CRD đã được cài** với **operator/controller tương ứng đang chạy**. API có thể chấp nhận một custom resource nhưng controller xử lý nó chưa hoạt động hoặc chưa có quyền cần thiết.

### 3.3. Context, namespace và danh tính là ba dữ kiện phải biết

Một kubeconfig có thể chứa nhiều cluster, người dùng và context; context chọn tổ hợp cluster, user và namespace. CLI của bạn có thể trỏ đến cluster khác với cluster đích của Application. [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)

Các lệnh đọc để tự kiểm tra:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl version --client
kubectl -n argocd-lab get deployments
kubectl auth can-i get deployments -n argocd-lab
```

Không cần quyền quản trị toàn cluster chỉ để học đọc trạng thái ứng dụng. Kết quả `can-i` ở đây nói về danh tính kubectl hiện tại, không tự chứng minh Argo CD có cùng quyền.

Kubernetes RBAC sử dụng Role/ClusterRole để định nghĩa quyền và binding để gắn quyền với chủ thể. Học cách đọc `verbs`, `apiGroups`, `resources` và namespace trước khi mở rộng quyền xử lý một lỗi `Forbidden`. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

### 3.4. Bộ lệnh điều tra cơ bản

Với workload thực hành đã tồn tại:

```bash
kubectl -n argocd-lab get deployments,pods,services
kubectl -n argocd-lab describe deployment web
kubectl -n argocd-lab get pods -l app=web
kubectl -n argocd-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n argocd-lab rollout status deployment/web --timeout=120s
```

Sau khi chọn đúng Pod/container, đọc log để giải thích lỗi ứng dụng. Cần biết phân biệt lỗi scheduling, kéo image, khởi động container, readiness và Service không chọn đúng backend. Nếu chỉ nhìn “Pod chưa chạy” rồi sync lại, bạn chưa xác định được lớp lỗi.

## 4. YAML và dữ liệu cấu hình: một nền tảng nhỏ nhưng quan trọng

Trước khi dùng template hoặc overlay, hãy đọc chắc mapping, list, kiểu dữ liệu và thụt lề. Hai lỗi thường gặp là đặt một trường sai cấp và đổi một chuỗi thành số/boolean ngoài ý muốn.

```yaml
image:
  repository: nginx
  tag: "1.28.0"
replicaCount: 2
featureFlag: "false"
```

Ở ví dụ này, `replicaCount` là số; `featureFlag` là chuỗi chứa chữ `false`. Chương trình/template nhận hai kiểu dữ liệu khác nhau có thể xử lý khác nhau. Khi chart yêu cầu chuỗi, phải giữ đúng kiểu mà schema/template quy định.

Ngoài cú pháp, cần hiểu đơn vị tài nguyên như CPU/memory, label/selector và tên namespace. Một file YAML hợp lệ về cú pháp vẫn có thể sai schema Kubernetes hoặc sai ý định triển khai.

## 5. Helm: hiểu chart, values và manifest sau render

### 5.1. Mức kiến thức cần đạt

Bạn cần phân biệt:

- **Chart:** gói chứa metadata, template và các đầu vào liên quan.
- **Values:** dữ liệu đầu vào được template sử dụng.
- **Rendered manifests:** YAML Kubernetes thực tế sau khi xử lý chart với values.
- **Release lifecycle của Helm:** khái niệm cần tách khỏi cách Argo CD quản lý ứng dụng.

Argo CD dùng Helm để dựng chart thành manifest bằng `helm template`; vòng đời ứng dụng được Argo CD quản lý. Vì vậy, không nên dùng lịch sử `helm list` như bằng chứng đầy đủ về Application mà Argo CD triển khai từ chart. [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

### 5.2. Tự render một chart tối thiểu

Bài tập này chỉ dựng cấu hình trên máy, chưa triển khai vào cluster. Tạo một thư mục thực hành riêng:

```text
preflight-lab/
└── charts/
    └── preflight/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            └── configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: preflight
type: application
version: 0.1.0
```

`values.yaml`:

```yaml
environment: base
message: "hello from the chart"
```

`values-dev.yaml`:

```yaml
environment: dev
message: "hello from dev"
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-info
  namespace: {{ .Release.Namespace }}
data:
  ENVIRONMENT: {{ .Values.environment | quote }}
  MESSAGE: {{ .Values.message | quote }}
```

Tại `preflight-lab`, chạy:

```bash
helm lint ./charts/preflight
helm template preflight ./charts/preflight --namespace argocd-lab -f ./charts/preflight/values-dev.yaml
```

Tìm trong kết quả: tên `preflight-info`, namespace `argocd-lab`, `ENVIRONMENT: "dev"` và message dành cho dev. Sau đó thay một giá trị trong `values-dev.yaml`, render lại và giải thích đúng trường đầu ra bị đổi.

`helm template` dựng template cục bộ; việc render thành công không bao gồm mọi kiểm tra phía Kubernetes server, chẳng hạn cluster có hỗ trợ API đó không. Đây là bước kiểm tra đầu ra, chưa phải xác nhận ứng dụng triển khai được. [Helm template](https://helm.sh/docs/helm/helm_template/)

### 5.3. Những điều cần biết thêm khi chuyển sang Argo CD

Đọc được thứ tự ghi đè values, phiên bản chart và dependency. Nếu nhiều nguồn values cùng đặt một key, phải biết nguồn nào thắng. Trong Argo CD, các tầng `parameters`, `valuesObject`, `values`, `valueFiles` và values mặc định của chart có mức ưu tiên khác nhau. [Argo CD Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence)

Khi kết quả local khác Argo CD, đối chiếu đúng chart/revision, release name, namespace, values, tham số, capabilities và phiên bản công cụ. Đừng kết luận một values file là “không có tác dụng” trước khi kiểm tra nguồn ghi đè nó.

## 6. Kustomize: đọc base, overlay và đầu ra cuối cùng

Kustomize kết hợp các tài nguyên rồi áp dụng tùy biến qua `kustomization.yaml`. Bạn cần đọc được `resources`, namespace, tên tài nguyên, thay image và patches. `kubectl kustomize` cho phép dựng và xem đầu ra của một thư mục kustomization. [Kubernetes: Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)

### 6.1. Bài tập base và overlay độc lập

Trong `preflight-lab`, thêm nhánh thư mục khác với chart:

```text
deploy/
├── base/
│   ├── configmap.yaml
│   └── kustomization.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
```

`deploy/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-info
data:
  ENVIRONMENT: base
```

`deploy/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`deploy/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: argocd-lab
namePrefix: dev-
patches:
  - target:
      version: v1
      kind: ConfigMap
      name: runtime-info
    patch: |-
      - op: replace
        path: /data/ENVIRONMENT
        value: dev
```

Chạy:

```bash
kubectl kustomize ./deploy/base
kubectl kustomize ./deploy/overlays/dev
```

Đầu ra overlay cần có ConfigMap tên `dev-runtime-info`, namespace `argocd-lab` và `ENVIRONMENT: dev`. So sánh với base để chỉ ra tác động của từng cấu hình.

### 6.2. Hiểu đúng quan hệ với Helm

| Câu hỏi | Helm trong bài tập | Kustomize trong bài tập |
|---|---|---|
| Đầu vào chính | Chart và values | Tài nguyên base và kustomization |
| Cách diễn đạt thay đổi | Template sử dụng dữ liệu values | Biến đổi/patch tài nguyên |
| Bước cần kiểm tra | Render manifest | Build manifest |
| Kết quả đem đối chiếu | YAML Kubernetes sau render | YAML Kubernetes sau build |

Hai bài tập là hai nguồn độc lập. Đừng mặc định Argo CD sẽ tự chạy Helm rồi Kustomize nối tiếp chỉ vì repo chứa cả hai thư mục. Trong bài thực hành tiếp theo, Application phải chọn đúng nguồn/đường dẫn và cơ chế dựng mong muốn.

Khi dùng bản Kustomize riêng so với bản tích hợp trong kubectl hoặc repo-server, có thể gặp khác biệt phiên bản/tính năng. Ghi lại công cụ đã dùng và đối chiếu khi một patch chỉ hoạt động trên máy cá nhân.

## 7. Mạng: luôn xác định nguồn kết nối và đích kết nối

### 7.1. Các đường kết nối không thể thay thế cho nhau

| Nguồn → đích | Mục đích | Ví dụ điều kiện cần |
|---|---|---|
| Laptop/browser/CLI → Argo CD API/UI | Xem trạng thái và yêu cầu thao tác | DNS, TLS, đường truy cập và đăng nhập |
| Thành phần đọc nguồn của Argo CD → Git/Helm/OCI registry | Lấy nguồn/đầu vào triển khai | Egress, proxy, CA và credential phù hợp |
| Argo CD controller → Kubernetes API đích | Đọc và thay đổi tài nguyên | Endpoint API, kết nối, danh tính và quyền |
| Node/container runtime → container registry | Kéo image workload | DNS, network và image pull credential |
| Client → Service/Ingress/backend | Sử dụng ứng dụng | Route, port, selector, readiness và chính sách mạng |

Bạn clone được repo trên laptop chỉ chứng minh đường từ laptop đang hoạt động. Repo-server trong cluster có DNS, proxy, CA, credential và chính sách egress riêng. Tương tự, vào được giao diện Argo CD không chứng minh controller kết nối được API của cluster đích.

### 7.2. Các khái niệm cần hiểu

- **DNS:** chuyển tên thành địa chỉ, phụ thuộc nơi thực hiện truy vấn.
- **TCP/port:** xác định dịch vụ nghe ở đâu và đường mạng có đến được không.
- **TLS:** bảo vệ kết nối và xác minh danh tính server theo certificate, hostname, CA.
- **HTTP/gRPC/SSH:** các giao thức có thể xuất hiện trên những đường kết nối khác nhau.
- **Proxy, firewall, NetworkPolicy:** có thể giới hạn đường vào/ra dù ứng dụng cấu hình đúng.
- **Authentication và authorization:** kết nối được chưa có nghĩa đã xác thực hoặc được quyền thực hiện thao tác.

Không mặc định Kubernetes API luôn dùng một port cố định; đọc endpoint cấu hình thực tế. Với Git, phân biệt URL HTTPS và SSH vì cơ chế credential, xác minh server và đường mạng có thể khác.

### 7.3. Service, port và DNS nội bộ

Service có thể dùng selector để chọn backend; `port` là cổng phục vụ ở Service và `targetPort` chỉ cổng phía Pod. `containerPort` trong manifest không tự tạo Service hay tự công bố ứng dụng ra Internet. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/)

Ví dụ:

```text
Client -> Service web:80 -> Pod:8080
            port=80         targetPort=8080
```

Nếu ứng dụng thực sự nghe ở `8080` nhưng Service chuyển đến `80`, Git và cluster vẫn có thể khớp đúng cấu hình sai đó. Vì vậy, đọc manifest phải đi cùng hiểu biết về tiến trình ứng dụng.

Trong cấu hình DNS Kubernetes thông thường, một Service có thể được gọi theo tên và namespace, chẳng hạn `web.argocd-lab.svc.<cluster-domain>`. Tên ngắn có cách tìm kiếm phụ thuộc namespace và DNS configuration; không mặc định cluster domain luôn giống nhau. [Kubernetes DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

### 7.4. Đọc triệu chứng theo lớp

| Triệu chứng | Hướng điều tra đầu tiên | Chưa thể kết luận |
|---|---|---|
| Không phân giải được hostname | DNS từ đúng nguồn kết nối | Server đích đã dừng hoạt động |
| Kết nối timeout | Route, firewall, proxy, egress, endpoint | Chắc chắn token sai |
| Certificate/hostname không được tin cậy | CA, certificate chain, hostname, thời hạn | Cần tắt TLS verification |
| `401`/`403` hoặc `Forbidden` | Danh tính và quyền của bên đang gọi | Mọi thành phần đều mất kết nối mạng |
| `ImagePullBackOff` | Registry, image reference, credential và mạng từ node | Repo Git không truy cập được |
| Service không có backend sẵn sàng | Selector, label, readiness, EndpointSlice | Argo CD cần cài lại |

Các gợi ý là điểm bắt đầu, không phải chẩn đoán tuyệt đối. Ví dụ, proxy trung gian cũng có thể trả mã HTTP; phải xác định phản hồi do thành phần nào tạo ra.

## 8. Chuẩn bị công cụ và kiểm chứng năng lực

Ghi lại phiên bản công cụ của môi trường học:

```bash
git --version
kubectl version --client
helm version
```

Nếu dùng binary Kustomize riêng, thêm `kustomize version`; nếu đã có Argo CD CLI, kiểm tra phiên bản client theo tùy chọn mà CLI đang cài hỗ trợ. Chọn công cụ tương thích với môi trường khóa học và repo-server thực tế; không thay toàn bộ công cụ lên bản mới chỉ để khắc phục một lỗi chưa xác định.

Các bài tập render trong bài không yêu cầu truy cập cluster. Các lệnh `kubectl get`, `describe`, `logs`, `auth can-i` cần kubeconfig và quyền phù hợp. Khi chưa có cluster, có thể hoàn thành phần Git và render trước, rồi thực hành phần quan sát tài nguyên ở môi trường lab được cung cấp.

### Bài kiểm tra đầu vào đề xuất

| Thử thách | Kết quả cần trình bày |
|---|---|
| Sửa một cấu hình nhỏ trên nhánh lab | Commit, diff và giải thích phạm vi tác động |
| Render chart với values dev | Chỉ ra name, namespace và dữ liệu ConfigMap cuối cùng |
| Build overlay dev | Chỉ ra khác biệt với base và patch tạo ra khác biệt đó |
| Đọc một Deployment đang chạy | Namespace, image, replica mong muốn/khả dụng và conditions |
| Đọc một Service | Selector, label backend, port và targetPort |
| Phân tích lỗi kết nối giả định | Nêu nguồn, đích, lớp lỗi và bằng chứng cần lấy tiếp |

Tiêu chí là giải thích được đầu ra bằng cấu hình đầu vào, không chỉ chạy lệnh không báo lỗi.

## 9. Những nhầm lẫn cần giải quyết trước khi chuyển bài

- **“Sửa file trên máy là đã đổi desired state của Argo CD.”** Cần xem commit có ở đúng nguồn/revision mà Application đang đọc chưa.
- **“Kubectl của tôi đọc được thì Argo CD có cùng quyền.”** Hai bên có thể dùng danh tính và đường kết nối khác nhau.
- **“Render thành công là Kubernetes sẽ triển khai thành công.”** API schema, quyền, admission, quota và khả năng chạy workload còn phải được kiểm chứng.
- **“Có chart nghĩa là dùng Helm CLI để quản lý cùng ứng dụng.”** Cần thống nhất bên sở hữu vòng đời tài nguyên, tránh nhiều công cụ ghi đè nhau.
- **“Overlay dev không ảnh hưởng prod vì tên thư mục là dev.”** Phạm vi thật phụ thuộc resources/patches và Application nào sử dụng đầu ra đó.
- **“Mở được UI là mọi mạng đã ổn.”** Phải kiểm tra từng đường kết nối từ đúng nơi.

Bạn đã sẵn sàng học Argo CD khi có thể nối bốn dữ kiện: **revision nào tạo manifest nào, manifest tác động tài nguyên nào, danh tính nào thực hiện và đường kết nối nào cần hoạt động**. Nền tảng này giúp việc học Application, tự đồng bộ, drift và xử lý sự cố có nguyên nhân rõ ràng thay vì dựa vào thao tác thử lại.
