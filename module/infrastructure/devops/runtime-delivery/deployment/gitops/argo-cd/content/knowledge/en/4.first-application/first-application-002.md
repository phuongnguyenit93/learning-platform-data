# Tạo Application đầu tiên qua CLI hoặc UI

Application là đối tượng kết nối một nguồn cấu hình với một đích Kubernetes. Khi tạo Application, bạn khai báo **lấy manifest ở đâu**, **theo dõi revision nào**, **đưa vào cluster/namespace nào** và **đồng bộ theo chính sách gì**. Sau đó Argo CD đối chiếu và thực hiện triển khai theo cấu hình đó.

Trong chương **Ứng dụng đầu tiên** của module `DEVOPS_ARGO_CD`, bài học này đi từ repo YAML nhỏ đến một trang web chạy trong cluster. Bạn có thể tạo cùng Application bằng CLI hoặc UI, rồi dùng bằng chứng từ Git, Argo CD và Kubernetes để xác nhận kết quả.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có:

- Một repo lab chứa Deployment và Service của ứng dụng `first-web`.
- Một Application `first-web` trong namespace quản lý `argocd`.
- Workload ở namespace đích `gitops-demo` của cluster lab.
- Một lần sync thủ công được kiểm tra kết quả.
- Trang Nginx truy cập được qua đường thử port-forward.

Luồng thực hành:

```mermaid
flowchart LR
    G[Git: apps/first-web] --> A[Application first-web]
    A --> D[Argo CD đối chiếu và sync]
    D --> K[Cluster lab: namespace gitops-demo]
    K --> W[Deployment và Service first-web]
    W --> H[Kiểm tra HTTP]
```

Tạo Application và triển khai workload là hai mốc riêng. Trong bài này, dùng sync thủ công để quan sát rõ thời điểm trước và sau triển khai.

## 2. Điều kiện trước khi bắt đầu

Chuẩn bị:

| Điều kiện | Cách xác minh |
|---|---|
| Argo CD multi-tenant đã chạy | UI truy cập được hoặc CLI đã đăng nhập |
| CLI tương thích với môi trường | Đọc kết quả `argocd version` và client version |
| Có Kubernetes context của cluster lab | Kiểm tra `kubectl config current-context` |
| Có repo lab với nhánh `main` | Bạn có thể commit/push; Argo CD có thể đọc repo |
| Project cho phép nguồn và đích | Bài dùng `default` trong lab; thay project theo quy định nếu cần |
| Được phép tạo Application và sync | Tài khoản có quyền Argo CD phù hợp |
| Argo CD có quyền trên namespace đích | Controller có thể đọc/tạo Deployment, Service và tài nguyên liên quan |

Với repo private, cấu hình credential và trust cho Argo CD trước. Clone được repo trên laptop chưa chứng minh repo-server trong cluster có cùng kết nối hoặc credential.

Bài dùng cluster đang chạy Argo CD làm đích, với địa chỉ `https://kubernetes.default.svc`. Đây là địa chỉ đích theo góc nhìn Argo CD, không phải URL UI mà browser của bạn mở. Với cluster ngoài, cần đăng ký kết nối/phân quyền riêng trước khi thay đích. [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

### Phân biệt hai namespace

| Namespace | Chứa gì trong bài? |
|---|---|
| `argocd` | Application `first-web` và các thành phần quản lý Argo CD |
| `gitops-demo` | Deployment, Service và Pod của ứng dụng web |

`metadata.namespace` của Application không phải mặc định namespace của workload. Đích workload được khai báo riêng trong `spec.destination`.

## 3. Chuẩn bị repo ứng dụng nhỏ

Trong repo lab đã clone, tạo cấu trúc:

```text
argocd-lab-repo/
└── apps/
    └── first-web/
        ├── deployment.yaml
        └── service.yaml
```

Thư mục nguồn của Application là `apps/first-web`, tính từ root repo. Không điền đường dẫn tuyệt đối trên laptop vào trường này.

### 3.1. Deployment

Nội dung `apps/first-web/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: first-web
  labels:
    app: first-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: first-web
  template:
    metadata:
      labels:
        app: first-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

### 3.2. Service

Nội dung `apps/first-web/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: first-web
spec:
  type: ClusterIP
  selector:
    app: first-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Hai file không khai báo namespace cố định; Application sẽ chọn namespace đích cho các tài nguyên namespaced này. Selector Service khớp label Pod; `targetPort: http` khớp cổng có tên `http` trong container.

Image được pin bằng tag cụ thể để bài dễ tái hiện. Đây là workload lab nhỏ; môi trường có admission policy, image mirror hoặc yêu cầu tài nguyên riêng cần điều chỉnh và kiểm chứng trước.

### 3.3. Commit và push đúng nhánh

Từ root repo, xác nhận đang ở nhánh lab `main` rồi thực hiện:

```bash
git branch --show-current
git status --short
git add apps/first-web/deployment.yaml apps/first-web/service.yaml
git commit -m "Add first web application manifests"
git push origin main
git rev-parse HEAD
```

Ghi lại SHA cuối cùng và xác nhận commit đã có ở remote mà Argo CD sẽ đọc. Nếu repo của bạn dùng nhánh khác, thay revision trong cả CLI/UI tương ứng.

Nguồn directory của Argo CD đọc manifest từ thư mục được chọn; chỉ bật đọc đệ quy khi bạn thật sự muốn bao gồm các thư mục con. Bài này đặt hai file cùng cấp, không cần bật recurse. [Argo CD Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

## 4. Chuẩn bị namespace và tên tài nguyên

Kiểm tra đúng cluster trước các lệnh có thay đổi tài nguyên:

```bash
kubectl config current-context
kubectl get namespace gitops-demo
```

Nếu namespace chưa tồn tại và bạn được phép tạo namespace lab:

```bash
kubectl create namespace gitops-demo
```

Nếu đã có namespace, kiểm tra nó dành cho lab và không có Deployment/Service `first-web` thuộc công việc khác:

```bash
kubectl -n gitops-demo get deployment first-web
kubectl -n gitops-demo get service first-web
argocd app list
```

Kết quả `NotFound` ở hai tài nguyên workload là bình thường khi chưa triển khai. Nếu Application hoặc tài nguyên cùng tên đã tồn tại, xác minh quyền sở hữu và dùng tên lab riêng nếu cần; không thêm tùy chọn ghi đè để bỏ qua xung đột chưa hiểu.

## 5. Chốt cấu hình chung cho CLI và UI

| Thuộc tính | Giá trị của bài |
|---|---|
| Application name | `first-web` |
| Application namespace | `argocd` |
| Project | `default` trong lab |
| Repository URL | URL thật của repo lab đã push |
| Revision | `main` |
| Path | `apps/first-web` |
| Destination server | `https://kubernetes.default.svc` |
| Destination namespace | `gitops-demo` |
| Sync policy | Manual |
| Tự động prune/self-heal | Chưa bật trong bài này |

Chọn **một** trong hai cách tạo dưới đây. Chúng là hai giao diện cho cùng cấu hình Application; không cần tạo lại cùng tên bằng cách còn lại.

Việc theo dõi `main` có nghĩa Argo CD có thể quan sát commit mới trên nhánh đó. Manual quyết định thời điểm triển khai, không cố định nhánh ở một SHA mãi mãi. Khi thực hành, không có thay đổi đồng thời để SHA ghi nhận ở mục 3 tương ứng đích ban đầu.

## 6. Cách A — Tạo Application bằng CLI

Trong lệnh dưới, thay `REPO_URL` bằng URL thật; không nhập nguyên placeholder:

```bash
argocd app create first-web --app-namespace argocd --project default --repo REPO_URL --revision main --path apps/first-web --dest-server https://kubernetes.default.svc --dest-namespace gitops-demo
```

CLI hỗ trợ các trường nguồn/đích qua những tùy chọn trên. Bài không thêm automated sync, nên giữ bước triển khai thủ công sau khi đọc diff. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

Nếu đang dùng project khác, sửa `--project` bằng project đã cho phép repo/cluster/namespace của lab. Không sửa project thành cho phép toàn bộ chỉ để vượt qua một thông báo từ chối.

Sau khi tạo:

```bash
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

Kiểm tra repo, revision, path và destination đúng bảng. Nếu repo URL, branch hoặc path sai, sửa chính cấu hình đó trước khi yêu cầu sync.

## 7. Cách B — Tạo Application bằng UI

Đăng nhập vào UI của đúng Argo CD lab. Trên trang Applications, chọn **New App** hoặc **+ New App** theo giao diện phiên bản đang dùng.

Điền cấu hình tương ứng:

| Khu vực UI | Nội dung |
|---|---|
| General | Application Name `first-web`, Project `default`, Sync Policy `Manual` |
| Source | Repository URL thật, Revision `main`, Path `apps/first-web` |
| Destination | Cluster URL `https://kubernetes.default.svc` hoặc tên in-cluster tương ứng, Namespace `gitops-demo` |

Giữ các tùy chọn tự động/prune chưa bật. Nếu giao diện có trường namespace của chính Application, chọn `argocd`. Đọc lại phần cấu hình trước khi bấm **Create**. Quy trình tạo và sync thủ công qua UI được mô tả trong hướng dẫn Getting Started. [Tạo ứng dụng qua UI](https://argo-cd.readthedocs.io/en/stable/getting_started/#creating-apps-via-ui)

Sau khi tạo, mở thẻ ứng dụng và xem:

- Source có đúng repo, nhánh và thư mục không?
- Destination có đúng cluster/namespace không?
- Có thông báo lỗi truy cập repo, revision, path hay quyền project không?
- Danh sách desired resources có Deployment và Service `first-web` không?

Nếu thông tin chưa rõ, mở phần manifest/cấu hình Application để đối chiếu với bảng mục 5. Tên nút có thể thay đổi nhẹ giữa phiên bản, nhưng các trường nguồn/đích vẫn phải được xác minh.

## 8. Đọc trạng thái trước lần sync đầu tiên

Với lab sạch, tài nguyên chưa được tạo, bạn thường thấy:

| Quan sát | Cách hiểu |
|---|---|
| Application đã tồn tại | Khai báo nguồn/đích đã được lưu |
| `OutOfSync` | Desired manifests chưa khớp trạng thái live |
| Resource `Missing` | Deployment/Service mong muốn chưa có ở cluster |
| Chưa có operation sync thành công | Chưa có bằng chứng triển khai hoàn tất |

Đây là kết quả dự kiến của một ứng dụng mới dùng Manual, không phải lỗi cần cài lại Argo CD.

Đọc bằng CLI:

```bash
argocd app manifests first-web --app-namespace argocd
argocd app diff first-web --app-namespace argocd
argocd app get first-web --app-namespace argocd --show-operation
```

`app manifests` mặc định in manifest phía Git; tùy chọn nguồn live là một chế độ đọc khác. Bài dùng desired manifests để kiểm tra trước khi triển khai. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

Trong diff, xác nhận chỉ có hai tài nguyên của bài và đích đúng namespace. Một lệnh diff có thể trả exit code biểu thị có khác biệt; với ứng dụng chưa triển khai, khác biệt chính là điều bạn đang mong quan sát.

Trên UI, đọc phần Diff và cây/list tài nguyên tương ứng. Nếu xuất hiện nhiều tài nguyên lạ hoặc một thao tác xóa ngoài phạm vi lab, dừng tại đây để kiểm tra lại source/path và quyền sở hữu.

## 9. Thực hiện lần đồng bộ đầu tiên

### 9.1. Qua CLI

```bash
argocd app sync first-web --app-namespace argocd
argocd app wait first-web --app-namespace argocd --sync --health --timeout 180
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

`app wait` chờ điều kiện sync/health trong thời gian hữu hạn; nó không tự giải quyết nguyên nhân khiến rollout chậm hoặc lỗi. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### 9.2. Qua UI

Mở Application `first-web`, chọn **Sync**, xem phạm vi tài nguyên/revision và giữ tùy chọn prune/force không được yêu cầu. Chọn **Synchronize** để thực hiện.

Theo dõi tiến trình từng tài nguyên và message operation. Sau khi xong, đọc sync status, health và revision thực tế. Nếu quá trình còn chờ, mở đúng Deployment/Pod để xem nguyên nhân.

### 9.3. Hiểu điều đang diễn ra

Argo CD áp dụng manifest vào Kubernetes; Deployment controller/ReplicaSet tiếp tục tạo và duy trì Pod theo cấu hình. Việc tạo Pod và rollout thuộc vòng điều khiển workload của Kubernetes. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Bạn có thể quan sát Application đã `Synced` trong khi health còn `Progressing`: cấu hình đã khớp nhưng Pod chưa sẵn sàng. Vì vậy, đừng dừng kiểm tra ở nhãn `Synced`.

## 10. Xác minh trực tiếp trong Kubernetes và truy cập web

### 10.1. Kiểm tra tài nguyên

Với kubectl trỏ đúng cluster đích:

```bash
kubectl -n gitops-demo get deployment first-web
kubectl -n gitops-demo get pods -l app=first-web
kubectl -n gitops-demo get service first-web
kubectl -n gitops-demo rollout status deployment/first-web --timeout=180s
kubectl -n gitops-demo get endpointslices -l kubernetes.io/service-name=first-web
```

Xác nhận một replica khả dụng, Pod Ready và Service có backend phù hợp. Nếu Argo CD quản lý cluster khác kubeconfig hiện tại, kết quả kubectl ở đây có thể không nói về cùng một ứng dụng; luôn kiểm tra context.

### 10.2. Thử đường truy cập qua Service

Giữ terminal sau chạy:

```bash
kubectl -n gitops-demo port-forward service/first-web 8081:80
```

Mở `http://localhost:8081/` trong browser hoặc gọi HTTP client:

```bash
curl http://localhost:8081/
```

Trên Windows PowerShell có alias `curl`, dùng `curl.exe` nếu muốn gọi binary curl. Dự kiến nhận trang chào của Nginx trong image lab. Dừng port-forward sau khi kiểm tra.

Port-forward tạo một đường truy cập thử từ máy đến ứng dụng trong cluster. Nó không cấu hình Ingress/DNS công khai và không thay thế kiểm chứng đường production. [Kubernetes Port Forwarding](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/)

## 11. Các lỗi thường gặp và cách tìm đúng nguyên nhân

| Hiện tượng | Điểm kiểm tra đầu tiên |
|---|---|
| Không tạo được Application | Quyền Argo CD, namespace Application, tên đã tồn tại |
| Repo không truy cập được | URL, credential, CA/DNS/network từ repo-server |
| Không tìm thấy revision | Commit đã push vào đúng remote/nhánh chưa? |
| Path không tồn tại | Đường dẫn tính từ repo root và chữ hoa/thường |
| Desired resources rỗng hoặc quá nhiều | Thư mục nguồn, source type và recurse |
| Project từ chối | Repo, destination và kinds có được project cho phép không? |
| Namespace không tồn tại | Tạo đúng namespace lab hoặc dùng cơ chế quản lý namespace đã thống nhất |
| Sync gặp `Forbidden` | Quyền danh tính Argo CD dùng tại cluster đích |
| Pod `ImagePullBackOff` | Image reference, registry credential và mạng từ node |
| Pod `Pending` | Quota, requests, taint/toleration và khả năng scheduling |
| `Synced` nhưng chưa `Healthy` | Probe, Pod events/log và Deployment conditions |
| Service không trả dữ liệu | Label/selector, readiness, endpoint và port/targetPort |

Lấy bằng chứng ở đúng namespace:

```bash
kubectl -n gitops-demo describe deployment first-web
kubectl -n gitops-demo get events --sort-by=.metadata.creationTimestamp
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

Sau khi chọn đúng Pod từ danh sách, xem describe/log của Pod và container tương ứng. Một lỗi kéo image không được sửa bằng việc tạo lại Application; một path Git sai không được sửa bằng tăng timeout rollout.

CLI `app get` hỗ trợ refresh, hiển thị operation và chế độ cây để đọc tài nguyên. Dùng các chế độ đó để nối thông báo Application với đối tượng Kubernetes thật. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 12. Ghi nhận kết quả và giữ nguồn quản lý rõ ràng

Hoàn thành bảng bằng giá trị quan sát thực tế:

| Bằng chứng | Giá trị cần ghi |
|---|---|
| Application | `argocd/first-web` và project đang dùng |
| Nguồn | Repo URL, nhánh/revision và `apps/first-web` |
| Commit đã triển khai | SHA mà Argo CD quan sát/sync |
| Đích | Cluster server và namespace `gitops-demo` |
| Operation | Kết quả sync và message nếu có |
| Đồng bộ/sức khỏe | Sync status và health sau rollout |
| Workload | Deployment replica, Pod Ready và Service backend |
| HTTP | Kết quả truy cập qua port-forward |

CLI/UI là cách tạo ban đầu. Khi chuẩn hóa môi trường, lưu khai báo Application trong nguồn quản lý phù hợp để có lịch sử và khả năng tái tạo. Tránh để cùng Application bị nhiều quy trình sửa độc lập mà không xác định chủ sở hữu.

Giữ ứng dụng này cho các bài thay đổi cấu hình tiếp theo. Nếu dọn lab, chỉ xóa đúng Application/tài nguyên của bài sau khi hiểu cascade/finalizer; không xóa namespace đang chứa tài nguyên của công việc khác.

Bạn đã hoàn tất khi có thể giải thích đầy đủ chuỗi **Git commit → Application source/destination → diff → sync operation → rollout → HTTP response**. Đó là cơ sở để tiếp tục học tự đồng bộ, phát hiện drift, Helm/Kustomize và rollback có kiểm soát.
