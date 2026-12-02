# Chuẩn bị repository manifest và cluster đích

Trước khi tạo Application đầu tiên, cần chuẩn bị hai đầu của đường phân phối: repository chứa trạng thái mong muốn và cluster mà Argo CD được phép quản lý. Một repository đúng cú pháp chưa đủ nếu Argo CD không đọc được; một cluster truy cập được từ máy cá nhân cũng chưa đủ nếu controller không kết nối hoặc không có quyền.

Bài học thuộc chương **Ứng dụng đầu tiên**. Kết quả cần đạt là bộ thông tin nguồn–đích đã được xác minh, cùng một tập manifest nhỏ có thể dùng ở bước tạo Application tiếp theo.

Sau bài học, bạn có thể:

- Tổ chức thư mục manifest và xác định đúng repository, revision, path.
- Chuẩn bị một Deployment và Service có quan hệ rõ ràng.
- Phân biệt quyền truy cập Git của máy cá nhân với quyền của Argo CD.
- Chọn cluster/namespace dev và kiểm tra các điều kiện triển khai.
- Xác định AppProject, credential và phạm vi quyền cần được chuẩn bị.
- Bàn giao một bộ đầu vào không chứa thông tin bí mật.

## 1. Chốt phạm vi thực hành

Ví dụ dùng một ứng dụng HTTP tên `hello` với các thông số:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Repository | `https://git.example.com/training/runtime-config.git` |
| Branch thực hành | `main` |
| Đường dẫn nguồn | `apps/hello/dev` |
| Project dự kiến | `training` |
| Namespace workload | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Deployment và Service | `hello` |
| Cổng HTTP trong container | `8080` |
| Service | ClusterIP, cổng `80` |

Domain Git và image trong bài phải được thay bằng giá trị của môi trường. Dùng namespace dev riêng, tránh đưa ứng dụng đầu tiên vào namespace của Argo CD hoặc một namespace đang phục vụ workload quan trọng.

Bài học chưa yêu cầu tạo Application hoặc triển khai workload bằng kubectl. Việc chuẩn bị cluster, namespace và project phải được thực hiện theo quyền mà môi trường đã giao.

### Điều kiện sẵn có

- Có Git, kubectl và Argo CD CLI tương thích với môi trường.
- Argo CD đã được cài và đăng nhập bằng danh tính phù hợp.
- Có quyền tạo hoặc cập nhật repository thực hành.
- Có người quản trị chuẩn bị namespace, project và kết nối cluster khi cần.
- Có image HTTP thực sự tồn tại, phù hợp kiến trúc node và hợp đồng ứng dụng của ví dụ.

Nếu thiếu một điều kiện, ghi rõ người sở hữu và việc cần hoàn tất. Không thay bằng credential quản trị dùng chung chỉ để đi tiếp.

## 2. Bốn đường kết nối phải được nhìn riêng

~~~mermaid
flowchart LR
    Laptop["Máy người học"] -->|"push cấu hình"| Git["Git repository"]
    Repo["Argo CD repository server"] -->|"đọc nguồn"| Git
    Controller["Argo CD application controller"] -->|"đọc và quản lý tài nguyên"| Kube["Kubernetes API đích"]
    Node["Node và container runtime"] -->|"kéo image"| Registry["Container registry"]
    Laptop -->|"quản trị qua UI hoặc CLI"| Server["Argo CD API server"]
~~~

Mỗi đường có thể có DNS, TLS, proxy và credential riêng.

| Kết quả quan sát | Điều chưa thể suy ra |
|---|---|
| Máy cá nhân clone Git được | Repository server đọc được cùng nguồn |
| Máy cá nhân chạy kubectl được | Controller có cùng quyền và đường mạng |
| CI push image thành công | Node kéo image được |
| Đăng nhập Argo CD thành công | Người dùng được phép tạo ứng dụng trong mọi project |
| Project cho phép destination | Credential Kubernetes có đủ quyền ở destination |

Đây là lý do cần kiểm tra nguồn và đích từ góc nhìn của hệ thống sẽ thực thi, không chỉ từ laptop.

## 3. Tổ chức repository có đường dẫn nguồn rõ ràng

Một cấu trúc nhỏ có thể dùng:

~~~text
runtime-config/
├── README.md
├── apps/
│   └── hello/
│       └── dev/
│           ├── deployment.yaml
│           └── service.yaml
├── platform/
│   └── namespaces/
│       └── gitops-lab.yaml
└── argocd/
    └── projects/
        └── training.yaml
~~~

Trong ví dụ:

- `apps/hello/dev` chỉ chứa manifest workload mà Application sẽ đọc.
- Namespace được chuẩn bị ở phạm vi nền tảng.
- AppProject nằm ở thư mục quản trị Argo CD.
- README giải thích hợp đồng ứng dụng và các giá trị đã chọn.

Việc đặt các tài nguyên trong cùng repository không có nghĩa chúng phải được cùng một Application quản lý. Quyền review cho thư mục nền tảng có thể khác thư mục ứng dụng.

### Chọn đúng loại nguồn

Bài này dùng **plain manifest directory**. Argo CD có thể nạp các file YAML/JSON phù hợp ở thư mục nguồn. Việc đọc thư mục con cần cấu hình recurse nếu dùng cấu trúc lồng; đừng giả định chọn gốc repository sẽ tự tìm đúng mọi tài nguyên. [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

Nếu chọn Helm hoặc Kustomize, cấu trúc và cách kiểm tra đầu ra sẽ khác. Không đặt một file `kustomization.yaml` vào thư mục rồi vẫn coi đầu vào là plain YAML mà không đánh giá việc nhận diện công cụ.

### Tránh nguồn quá rộng

Nếu Application trỏ tới gốc repository và bật recurse, nó có thể đọc thêm tài nguyên quản trị hoặc môi trường khác ngoài ý định. Với ứng dụng đầu tiên, đường dẫn hẹp giúp dự đoán tập tài nguyên sẽ triển khai.

## 4. Chuẩn bị image trước khi hoàn thiện Deployment

Manifest dưới đây dùng placeholder `IMAGE_REFERENCE_REPLACE_ME`. Phải thay bằng image thật trước khi kiểm tra và commit.

Image được chọn cần đáp ứng:

- Có sẵn trong registry mà node có thể truy cập.
- Chạy được trên hệ điều hành và kiến trúc node.
- Lắng nghe HTTP trên `0.0.0.0:8080`.
- Trả thành công cho `GET /` khi sẵn sàng.
- Khởi động bằng entrypoint mặc định, hoặc manifest đã có command/args đúng.
- Phù hợp chính sách bảo mật của namespace.
- Có yêu cầu tài nguyên nằm trong khả năng của môi trường thực hành.

Nếu dùng image có cổng hoặc endpoint khác, phải sửa container port, probe và Service tương ứng. Khai báo `containerPort: 8080` không làm chương trình tự chuyển sang lắng nghe cổng 8080.

### Pin artifact

Ưu tiên digest khi cần khóa nội dung. Nếu dùng tag, cần biết registry có cho ghi đè tag không và chính sách của nhóm là gì.

Digest định danh nội dung image, trong khi tag là tên có thể thay đổi tham chiếu tùy registry. Pin commit Git không tự pin nội dung đứng sau một tag mutable. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/)

Không cần tạo một hệ thống build mới để làm bài này nếu tổ chức đã có image thử nghiệm phù hợp. Ghi lại nguồn và định danh artifact được chọn trong README.

## 5. Viết manifest workload tối thiểu

### 5.1. Deployment

File `apps/hello/dev/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hello
  namespace: gitops-lab
  labels:
    app.kubernetes.io/name: hello
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: hello
  template:
    metadata:
      labels:
        app.kubernetes.io/name: hello
    spec:
      containers:
        - name: hello
          image: IMAGE_REFERENCE_REPLACE_ME
          ports:
            - name: http
              containerPort: 8080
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
~~~

Các giá trị tài nguyên là số liệu minh họa cho workload nhỏ, không phải mức phù hợp cho mọi image. Cần điều chỉnh nếu image được chọn cần khác, đồng thời đáp ứng quota và LimitRange của namespace.

Bài đầu tiên giữ một replica và không dùng dữ liệu bền vững để dễ quan sát vòng đời. Điều này không phải cấu hình sẵn sàng production.

### 5.2. Service

File `apps/hello/dev/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: hello
  namespace: gitops-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: hello
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Ba mối quan hệ phải khớp:

1. Deployment selector khớp label của Pod template.
2. Service selector khớp label của Pod.
3. `targetPort: http` trỏ tới named port `http` trên container.

Service ClusterIP phù hợp để giữ phạm vi bài học bên trong cluster. Cách truy cập ứng dụng sẽ được kiểm tra sau khi Application triển khai.

### 5.3. Những gì không đưa vào thư mục nguồn

- Secret bản rõ, token Git hoặc kubeconfig.
- File values không phải Kubernetes manifest khi nguồn được chọn là plain directory.
- Bản export có status, resourceVersion và dữ liệu runtime không cần quản lý.
- Manifest môi trường khác chỉ vì muốn lưu cùng một chỗ.
- Application hoặc AppProject mà nhóm không định cho chính workload này quản lý.

## 6. Đưa cấu hình lên revision có thể truy cập

Nếu dùng repository mới đã tạo trên Git server, clone về máy:

~~~powershell
git clone https://git.example.com/training/runtime-config.git
Set-Location ./runtime-config
~~~

Thay URL minh họa bằng URL repository thật. Nếu repository đã được checkout, dùng checkout hiện có và kiểm tra trạng thái trước khi sửa.

Sau khi tạo file và thay image, kiểm tra:

~~~powershell
git status --short
git branch --show-current
git diff -- apps/hello/dev
~~~

Tìm placeholder còn sót trong hai file đã tạo:

~~~powershell
Select-String -Path ./apps/hello/dev/deployment.yaml,./apps/hello/dev/service.yaml -Pattern 'IMAGE_REFERENCE_REPLACE_ME'
~~~

Kết quả mong đợi là không có dòng khớp. Nếu còn placeholder, dừng để chọn artifact thật.

### Commit có phạm vi rõ

Theo quy trình repository, tạo branch/pull request hoặc commit vào nhánh thực hành được cho phép. Với repository mới dành riêng cho bài thực hành, ví dụ:

~~~powershell
git add apps/hello/dev/deployment.yaml apps/hello/dev/service.yaml
git commit -m "Prepare hello manifests for GitOps lab"
git push --set-upstream origin main
~~~

Chỉ dùng lệnh push trên khi `main` là branch thực hành phù hợp và quy trình repository cho phép. Nếu branch được bảo vệ, đi qua pull request rồi dùng revision sau merge.

### Xác minh thứ đã push

~~~powershell
git rev-parse HEAD
git ls-remote origin refs/heads/main
git show HEAD:apps/hello/dev/deployment.yaml
~~~

Commit local chưa được push thì Argo CD không thể lấy từ Git server. Nếu có pull request, commit sau merge có thể khác commit trên branch làm việc.

Ghi lại:

~~~text
repoURL:
targetRevision dự kiến:
commit đã có trên remote:
path: apps/hello/dev
loại nguồn: plain manifests
~~~

Path là đường dẫn tương đối từ gốc repository, không phải đường dẫn trên ổ đĩa máy người dùng và không phải URL tới trang xem file của Git provider.

## 7. Xác minh Argo CD đọc được repository

### Repository công khai

Với một repository không cần credential, có thể thêm nguồn để kiểm tra:

~~~powershell
argocd repo add https://git.example.com/training/runtime-config.git
argocd repo list
~~~

Ví dụ chỉ phù hợp khi URL thật cho phép đọc theo cách đó và danh tính đang dùng được phép quản lý repository.

Một repository công khai có thể được sử dụng theo cấu hình Application phù hợp mà không cần credential; việc kết nối trước giúp làm rõ tình trạng nguồn ở bước chuẩn bị.

### Repository riêng tư

Cần cấu hình credential cho Argo CD, chẳng hạn HTTPS token, SSH key hoặc cơ chế danh tính được môi trường hỗ trợ. Dùng giao diện hoặc cơ chế Secret được quản lý của tổ chức; không đặt token vào URL để commit cùng manifest.

Mục tiêu là Argo CD có quyền đọc revision cần thiết. CI hoặc bot cập nhật Git có thể cần quyền ghi riêng; không mặc định chia sẻ credential đó cho repository server.

Tài liệu Argo CD mô tả các cách xác thực repository riêng tư, yêu cầu tin cậy TLS/SSH và lưu ý một số Git provider cần URL có hậu tố `.git` thay vì redirect. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### Những gì cần kiểm tra từ phía Argo CD

| Điều kiện | Câu hỏi |
|---|---|
| DNS và mạng | Repository server tới được Git host không? |
| Xác thực | Credential có đúng scope và còn hiệu lực không? |
| Tin cậy máy chủ | CA HTTPS hoặc SSH host key đã được thiết lập chưa? |
| URL | Có phải clone URL thật và nhất quán với nguồn được cho phép không? |
| Revision | Branch/tag/commit có tồn tại và đọc được không? |
| Path | Thư mục có ở revision đó không, đúng chữ hoa/thường không? |
| Dependency | Nếu có submodule/base/chart ngoài, chúng có đọc được không? |

Kết nối repository thành công chưa tự xác nhận mọi path và công cụ render. Với bài này, giữ plain manifest đơn giản để giảm dependency cần kiểm tra.

## 8. Xác định cluster đích bằng danh tính cụ thể

### 8.1. Phân biệt context và địa chỉ API

Kubecontext trên laptop chứa mối liên hệ giữa cluster, user và namespace mặc định. Nó không phải tên bắt buộc mà Application phải dùng.

Application có thể chọn destination bằng server hoặc tên cluster đã đăng ký trong Argo CD theo cách được hỗ trợ. Cần ghi giá trị thực tế của instance.

Quan sát các context:

~~~powershell
kubectl config get-contexts
argocd cluster list
~~~

Không đổi context hàng loạt hoặc đăng ký mọi context chỉ vì chúng xuất hiện trong kubeconfig. Chọn một cluster dev đã được giao.

### 8.2. Cùng cluster với Argo CD

Với bản cài có quyền in-cluster phù hợp, destination thường dùng:

~~~text
server: https://kubernetes.default.svc
namespace: gitops-lab
~~~

Địa chỉ này có ý nghĩa bên trong cluster nơi Argo CD chạy. Nó không chỉ tới một cluster bên ngoài theo kubecontext hiện tại của laptop.

Hướng dẫn bắt đầu Argo CD phân biệt triển khai cùng cluster với bước đăng ký credential cho cluster bên ngoài. Quyền thực tế vẫn phụ thuộc cách Argo CD được cài và cấu hình. [Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

### 8.3. Cluster bên ngoài

Nếu cần dùng cluster dev khác và đã được giao quyền đăng ký, khung lệnh là:

~~~text
argocd cluster add TARGET_CONTEXT --name training-dev --namespace gitops-lab
~~~

`TARGET_CONTEXT` là placeholder phải thay bằng context đã xác minh. Lệnh cluster add có thể tạo ServiceAccount và tài nguyên RBAC trên cluster đích; đây không chỉ là lưu một tên hiển thị.

Cờ giới hạn namespace cần được đánh giá cùng quyền read/watch, tài nguyên cluster và credential thực tế. Nhóm nền tảng có thể chọn đăng ký bằng cấu hình declarative hoặc danh tính được cấp sẵn thay cho luồng tạo mặc định. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/)

### Endpoint phải truy cập được từ controller

Một API server ghi là `https://127.0.0.1:PORT` trong kubeconfig có thể hoạt động từ laptop nhưng không có cùng nghĩa từ Pod Argo CD. Tương tự, VPN hoặc proxy cá nhân không mặc nhiên tồn tại trong cluster.

Cần kiểm tra mạng, CA và cơ chế xác thực từ nơi controller hoạt động. Với xác thực cloud hoặc exec plugin, các dependency lúc runtime phải được chuẩn bị trong môi trường Argo CD.

## 9. Chuẩn bị namespace workload

Trong ví dụ, namespace được quản lý như một tài nguyên nền tảng riêng:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-lab
  labels:
    app.kubernetes.io/part-of: gitops-training
~~~

Nhóm có quyền phù hợp có thể lưu file này tại `platform/namespaces/gitops-lab.yaml` và áp dụng vào đúng context:

~~~powershell
kubectl --context TARGET_CONTEXT apply --filename ./platform/namespaces/gitops-lab.yaml
kubectl --context TARGET_CONTEXT get namespace gitops-lab
~~~

Thay placeholder trước khi chạy. Nếu namespace đã được nền tảng cấp sẵn, dùng namespace được giao thay vì tạo một namespace mới ngoài quy trình.

Tách namespace khỏi nguồn workload giúp bài đầu tiên chỉ cần Deployment và Service, đồng thời tránh để việc xóa ứng dụng được hiểu nhầm là quyết định xóa cả namespace.

### Các điều kiện tại namespace

- Có quota và LimitRange nào ảnh hưởng requests/limits không?
- Pod Security hoặc admission policy yêu cầu gì?
- ServiceAccount mặc định hoặc được chỉ định có phù hợp không?
- ImagePullSecret đã được cung cấp nếu image riêng tư?
- NetworkPolicy có cho phép đường mạng cần thiết không?
- Có tài nguyên tên `hello` đã thuộc chủ thể khác không?

Các câu hỏi này liên quan điều kiện chạy workload, không chỉ việc namespace tồn tại.

## 10. Chuẩn bị phạm vi AppProject

AppProject kết nối nguồn được tin cậy với đích và loại tài nguyên được phép. Repository đã kết nối và cluster đã đăng ký vẫn có thể bị project từ chối nếu nguồn–đích không nằm trong phạm vi đó.

Một project thực hành hẹp cho ví dụ cùng cluster:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: training
  namespace: argocd
spec:
  description: Phạm vi cho ứng dụng thực hành hello
  sourceRepos:
    - https://git.example.com/training/runtime-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: gitops-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
~~~

Thay URL và destination bằng dữ liệu thật. Nhóm quản trị Argo CD chuẩn bị project qua nguồn quản lý được giao, không yêu cầu người học tự nâng quyền.

Trong thiết kế này, namespace đã được chuẩn bị ngoài Application, nên workload không cần quyền khai báo Namespace. Deployment và Service là hai loại đầu ra dự kiến của nguồn.

Project giới hạn nguồn, đích và loại tài nguyên, nhưng không tự cấp quyền Kubernetes cho controller hoặc quyền sử dụng API Argo CD cho người học. Các lớp quyền phải cùng phù hợp. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

### Namespace của Application và namespace workload

- `argocd` trong ví dụ là nơi đặt tài nguyên Application/AppProject theo mô hình cài đặt thông thường.
- `gitops-lab` là nơi workload `hello` sẽ chạy.

Hai namespace phục vụ hai mục đích. Không đổi `metadata.namespace` của Application thành namespace workload chỉ vì đó là destination.

## 11. Kiểm tra manifest mà chưa triển khai workload

Sau khi image placeholder đã được thay và namespace được chuẩn bị, có thể kiểm tra client-side:

~~~powershell
kubectl --context TARGET_CONTEXT --namespace gitops-lab apply --dry-run=client --filename ./apps/hello/dev
~~~

Tiếp theo, nếu môi trường và quyền cho phép:

~~~powershell
kubectl --context TARGET_CONTEXT --namespace gitops-lab apply --dry-run=server --filename ./apps/hello/dev
~~~

Dry-run server đưa yêu cầu qua xử lý API theo chế độ không lưu tài nguyên; nó giúp phát hiện nhiều lỗi schema, quyền và admission của yêu cầu được gửi. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/)

### Giới hạn của kết quả

Dry-run thành công không chứng minh:

- Node kéo được image.
- Container chạy được hoặc đáp ứng probe.
- Deployment controller sẽ tạo Pod thành công trong mọi điều kiện.
- Quyền của người chạy kubectl giống quyền Argo CD.
- Mọi chính sách áp dụng cho tài nguyên con đã được kiểm tra đầy đủ.
- Service sẽ có endpoint sẵn sàng.

Nó là một lớp kiểm tra đầu vào, chưa phải kiểm tra rollout.

### Không triển khai trước bằng đường thứ hai

Để quan sát rõ lần triển khai đầu tiên bằng Argo CD, không cần bỏ `--dry-run` rồi apply workload trực tiếp. Nếu workload đã tồn tại từ lần thử trước, phải ghi nhận chủ thể đang quản lý và kế hoạch tiếp nhận thay vì tạo hai đường quản lý không rõ ràng.

Namespace và AppProject là phần chuẩn bị hạ tầng trong ví dụ; Deployment và Service sẽ được bàn giao cho Application ở bước sau.

## 12. Bảng điều kiện sẵn sàng nguồn–đích

| Hạng mục | Bằng chứng cần có |
|---|---|
| Repository | Clone URL thật, người sở hữu và phạm vi đọc |
| Revision | Branch/tag hoặc commit đã có trên remote |
| Path | Đúng thư mục ở revision đã chọn |
| Manifest | Chỉ chứa tài nguyên dự kiến, không còn placeholder |
| Image | Artifact tồn tại, hợp đồng cổng/probe và kiến trúc phù hợp |
| Argo CD → Git | Kết nối và credential từ hệ thống đã được kiểm tra |
| Cluster | Định danh và API endpoint mà Argo CD dùng |
| Argo CD → cluster | Mạng, CA và danh tính runtime phù hợp |
| Namespace | Đã tồn tại hoặc có cơ chế tạo được phê duyệt |
| Project | Cho phép đúng nguồn, đích và loại tài nguyên |
| Người học | Quyền tạo/quản lý Application trong phạm vi được giao |
| Quyền controller | Đủ đọc và thao tác tài nguyên theo phạm vi quản lý |
| Kiểm tra đầu vào | Kết quả dry-run và các giới hạn đã biết |
| Vận hành | Người hỗ trợ và cách xác minh sau rollout |

Không đánh dấu “đã kiểm tra” nếu chỉ suy ra từ việc laptop truy cập được. Ghi rõ loại kiểm tra và danh tính đã thực hiện.

## 13. Lỗi chuẩn bị thường gặp

| Hiện tượng | Nguyên nhân cần xem |
|---|---|
| Argo CD báo repository không truy cập được | Credential, DNS, CA, SSH host key, URL hoặc proxy |
| Revision không tồn tại | Chưa push, sai branch/tag hoặc commit không có ở remote |
| Thư mục không tìm thấy | Sai path hoặc chữ hoa/thường, path không có ở revision |
| Render gặp YAML không phải tài nguyên | Nguồn quá rộng hoặc trộn loại đầu vào |
| Image được khai báo nhưng Pod sau này không khởi động | Artifact, kiến trúc, command, quyền runtime hoặc resource |
| Project từ chối destination | Server/namespace chưa nằm trong phạm vi |
| Laptop dùng kubectl được nhưng Argo CD không kết nối | API endpoint và cơ chế mạng/xác thực chỉ hoạt động cục bộ |
| Apply bị Forbidden | Quyền của danh tính gọi API, khác với policy project |
| Service không có endpoint sau rollout | Selector, label hoặc readiness không khớp |
| Tài nguyên trùng tên đã có | Lần thực hành trước hoặc chủ thể khác đang quản lý |
| Namespace tạo được nhưng Pod bị từ chối | Chính sách bảo mật/admission hoặc điều kiện tài nguyên con |

Không nên mở rộng project thành mọi repository và mọi cluster để che một lỗi nguồn–đích cụ thể. Sửa đúng thông tin và quyền cần thiết giúp kết quả thực hành có thể dùng lại.

## 14. Bàn giao cho bước tạo Application

Hoàn thành bộ thông tin sau bằng dữ liệu thật:

~~~text
Tên Application dự kiến: hello-dev
Project: training

Source:
  repoURL:
  targetRevision:
  commit đã xác minh:
  path: apps/hello/dev
  loại nguồn: plain manifests

Destination:
  server hoặc tên cluster:
  namespace: gitops-lab

Artifact:
  image reference:
  cổng container:
  endpoint readiness:
  kiến trúc hỗ trợ:

Tài nguyên nguồn dự kiến:
  Deployment/hello
  Service/hello

Các điều kiện đã kiểm tra:
Các giới hạn hoặc việc còn lại:
Nhóm hỗ trợ:
~~~

Không ghi token, SSH private key hoặc kubeconfig vào bản bàn giao.

Bài thực hành hoàn tất khi repository chứa đúng manifest ở revision truy cập được, Argo CD có đường đọc nguồn và quản lý đích phù hợp, cùng phạm vi project đã được chuẩn bị. Ở bước tiếp theo, các giá trị này sẽ trở thành đầu vào của Application đầu tiên.
