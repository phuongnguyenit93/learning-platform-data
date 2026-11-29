# ImagePullSecret để xác thực với registry riêng

## 1. Vì sao một Pod không tải được image dù manifest hợp lệ?

Một đội vận hành triển khai Deployment dùng image `registry.example.invalid/team/api:1.0.0`. Kubernetes API server chấp nhận manifest, Deployment/ReplicaSet tạo Pod, nhưng Pod mãi ở trạng thái `Pending` và `kubectl get pods` hiển thị `ErrImagePull` hoặc `ImagePullBackOff`. Nguyên nhân có thể không nằm ở application code hay readiness probe: **node đang chạy Pod chưa tải được container image từ registry**.

Nếu registry yêu cầu xác thực, kubelet/container runtime cần một phương thức được cấp quyền để lấy image. **ImagePullSecret** là cách phổ biến để cung cấp thông tin xác thực registry cho quá trình image pull qua một Kubernetes Secret.

Bài thuộc chương **Secret** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, tập trung triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes theo trạng thái mong muốn. Kiến thức gắn trực tiếp với Pod, Deployment, ReplicaSet, ServiceAccount, RBAC, scheduling và kết nối mạng từ node tới registry.

Sau bài học, bạn có thể:

1. Mô tả luồng kubelet → container runtime → private registry và vai trò của `imagePullSecrets`.
2. Giải thích Secret kiểu `kubernetes.io/dockerconfigjson`, khóa `.dockerconfigjson` và cấu trúc Docker `auths`.
3. Tạo ImagePullSecret từ thông tin đăng nhập thử nghiệm, file Docker config hoặc pipeline quản lý bí mật mà **không đưa credential thật vào repository/log**.
4. Gắn Secret trực tiếp trên Pod template hoặc thông qua ServiceAccount trong cùng namespace; hiểu thời điểm kế thừa.
5. Đọc Events để phân biệt lỗi secret thiếu, token hết hạn, sai image/tag, registry DNS/TLS và giới hạn kết nối.
6. Thiết kế xoay vòng credential, quyền RBAC tối thiểu, kiểm soát cache image và kiểm chứng rollout an toàn.
7. Thực hành tạo Secret bằng dữ liệu **giả**, kiểm tra Pod manifest bằng dry-run và, nếu có registry lab hợp lệ, chạy một Pod dùng image riêng.

**Quy tắc an toàn:** Tất cả tên registry thuộc miền `example.invalid` trong bài đều **không phải endpoint có thể sử dụng**. Không sao chép credential thật vào ví dụ, lịch sử shell, Git, ticket hoặc câu trả lời khi gỡ lỗi. Các lệnh dùng secret giả chỉ minh họa cấu trúc; chúng **không thể** xác thực với registry thật.

## 2. Image pull diễn ra ở đâu trong Kubernetes?

Khi Deployment yêu cầu một Pod mới, các thành phần tham gia có trách nhiệm khác nhau:

```mermaid
sequenceDiagram
    participant U as Người triển khai
    participant API as API server
    participant S as Scheduler
    participant K as Kubelet trên node
    participant R as Container runtime
    participant Reg as Private registry
    U->>API: Apply Deployment và tham chiếu imagePullSecrets
    API->>S: Pod chưa được gán node
    S->>API: Chọn node
    API-->>K: Pod spec, tham chiếu Secret
    K->>API: Lấy dữ liệu Secret được tham chiếu
    K->>R: Kéo image với credential hợp lệ
    R->>Reg: Request image manifest/layers qua TLS
    Reg-->>R: Cho phép hoặc từ chối
    R-->>K: Image sẵn sàng hoặc pull error
    K->>K: Tạo container nếu image pull thành công
    K->>API: Cập nhật Pod status và Events
```

Ở luồng này:

- **API server** lưu Pod và Secret nhưng không phải thành phần thực thi chương trình trong image.
- **Scheduler** chọn node theo tài nguyên và ràng buộc placement; nó không xác thực registry thay cho kubelet.
- **Kubelet và container runtime trên node** thực hiện image pull. Vì vậy một lỗi CA hoặc DNS của node có thể khiến pull thất bại ngay cả khi laptop của bạn `docker pull` thành công.
- **Registry** kiểm tra credential, repository/tag/digest và quyền pull tương ứng.
- Khi image đã có và container chạy, các probe kiểm tra sức khỏe ứng dụng mới có ý nghĩa. Readiness/liveness probe không giải quyết lỗi xác thực ở bước image pull.

### 2.1. Không nhầm Secret trong Pod với quyền truy cập registry

Có ít nhất bốn loại thông tin/khả năng khác nhau:

| Cơ chế | Dùng để làm gì? | Không tự làm gì? |
| --- | --- | --- |
| `spec.imagePullSecrets` | Cung cấp tham chiếu Secret cho kubelet khi kéo image | Không tự inject token registry vào environment của app |
| `env.valueFrom.secretKeyRef` | Cung cấp một key của Secret thành biến môi trường trong container | Không giúp kubelet xác thực registry trước khi container chạy |
| Secret volume/CSI secret provider | Trình bày dữ liệu cần dùng cho ứng dụng hoặc tác vụ được cấp phép | Không tự thay thế `imagePullSecrets` |
| `serviceAccountName` và RBAC | Xác định Kubernetes identity/quyền API của workload và các thiết lập ServiceAccount | Không mặc định tạo quyền pull trên private registry |

Cùng một Kubernetes Secret có thể bị dùng sai mục đích nếu gắn trực tiếp vào app. Với credential chỉ cần cho **image pull**, nên để nó làm ImagePullSecret, không mount credential vào container nếu ứng dụng không cần đọc.

### 2.2. Namespace là một ràng buộc quan trọng

Pod ở namespace `registry-lab` phải tham chiếu ImagePullSecret **cùng namespace**. Secret trùng tên ở namespace `default` không được tự tìm kiếm hoặc dùng thay. Đây là một nguyên nhân rất phổ biến của `FailedToRetrieveImagePullSecret`.

Khi điều tra, luôn xác định đồng thời:

```text
cluster/context
namespace
Pod hoặc Pod template
tên image (registry host:port / repository / tag hoặc digest)
spec.imagePullSecrets
Secret type và tên
ServiceAccount đang sử dụng
node được scheduler gán
```

Cụm thông tin trên là “bản đồ truy vết” trước khi kết luận lỗi là do mật khẩu.

## 3. Secret kiểu Docker registry và cấu trúc `.dockerconfigjson`

Kubernetes hỗ trợ Secret kiểu **`kubernetes.io/dockerconfigjson`** để mang thông tin xác thực theo định dạng Docker config JSON. Một số cluster vẫn hỗ trợ kiểu cũ `kubernetes.io/dockercfg`, nhưng với workflow mới nên ưu tiên `dockerconfigjson` trừ khi có lý do tương thích.

Ví dụ **cấu trúc minh họa, chứa toàn bộ credential giả**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: pull-demo
  namespace: registry-lab
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "registry.example.invalid": {
          "username": "demo-user",
          "password": "not-a-real-token",
          "auth": "ZGVtby11c2VyOm5vdC1hLXJlYWwtdG9rZW4="
        }
      }
    }
```

`auth` ở ví dụ là biểu diễn base64 của chuỗi dạng `username:password`. **Base64 không phải mã hóa bảo mật**: có thể khôi phục giá trị ban đầu; đây chỉ là một cách mã hóa dữ liệu để truyền/lưu trong JSON.

**Không áp dụng manifest minh họa này vào production.** Nó minh họa khóa bắt buộc và cấu trúc JSON, không phải quy trình phát hành credential. Trong production, thông tin thật nên được quản lý qua secret manager hoặc luồng cấp phát credential được kiểm soát và audit.

### 3.1. Phân biệt `stringData` và `data`

| Trường | Cách khai báo | Kubernetes xử lý |
| --- | --- | --- |
| `stringData` | Giá trị **chuỗi plaintext** trong YAML | API server chuyển thành dữ liệu Secret tương ứng khi lưu; là trường write-only trong API |
| `data` | Giá trị là chuỗi **base64** | API server giải mã và lưu dưới dạng bytes của Secret |
| `.dockerconfigjson` | Key bắt buộc cho Secret kiểu `kubernetes.io/dockerconfigjson` | Nội dung phải là JSON có thể parse; API validation **không xác minh** credential pull có hợp lệ |
| `type` | Phải là `kubernetes.io/dockerconfigjson` trong cơ chế này | Secret kiểu `Opaque` không tương đương image pull credential định dạng Docker |

Đừng nhầm hai tầng base64: bản thân Docker config JSON có thể chứa một trường `auth` base64; nếu đưa JSON qua `Secret.data[".dockerconfigjson"]`, toàn bộ JSON lại được encode base64 để biểu diễn theo Kubernetes API. Cả hai tầng **không** tạo ra cơ chế mã hóa bí mật.

### 3.2. Auths, registry endpoint và repository

Registry reference thường có dạng:

```text
registry.example.invalid/team/web:1.0.0
registry.example.invalid:5000/team/web:1.0.0
registry.example.invalid/team/web@sha256:<digest>
```

Kubelet/container runtime cần chọn thông tin xác thực phù hợp với registry đang được yêu cầu. Hãy đối chiếu **host, port và đường dẫn** theo cấu hình thực tế: `registry.example.invalid` và `registry.example.invalid:5000` không được tự coi là một endpoint. Một số cấu hình hỗ trợ quy tắc match theo path hoặc pattern registry đặc thù; không tự thêm wildcard khi chưa hiểu ngữ nghĩa và phạm vi quyền.

Đường dẫn namespace/repository trong registry **khác** với Kubernetes namespace. Một tài khoản registry chỉ được pull `team/web` không mặc nhiên pull được `other-team/db`, dù Kubernetes Secret được tạo trong cùng namespace.

### 3.3. Không import mù quáng Docker config trên máy cá nhân

File `~/.docker/config.json` có thể chứa:

- `auths`: credential cho từng registry hoặc thông tin liên quan.
- `credsStore` / `credHelpers`: cấu hình Docker CLI lấy credential qua helper cục bộ.

Một Kubernetes Secret được sinh chỉ từ file có `credsStore` mà **không có auth usable** có thể là JSON hợp lệ nhưng **không đủ thông tin để node xác thực registry**. Kubernetes kubelet không mặc định chạy credential helper Docker trên laptop của người phát triển.

**Không tải thẳng toàn bộ `~/.docker/config.json` lên cluster** nếu nó chứa credential cho nhiều registry không liên quan. Tạo nguồn credential **giới hạn đúng registry/repository và môi trường**, dùng token ngắn hạn hoặc robot account chỉ có quyền pull.

## 4. Cách tạo ImagePullSecret: demo, file an toàn và nguồn tự động

### 4.1. Cách A — `kubectl create secret docker-registry` (demo với giá trị giả)

Để học cú pháp, sử dụng placeholder **không có tác dụng đăng nhập**:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret docker-registry pull-demo \
  --docker-server=registry.example.invalid \
  --docker-username=demo-user \
  --docker-password=not-a-real-token
```

Cách này giúp làm quen với `type: kubernetes.io/dockerconfigjson` và key `.dockerconfigjson`. Secret tạo ra có dữ liệu giả, **không thể dùng pull image thật**.

Với **credential thực**, tránh truyền token/password trực tiếp qua `--docker-password` trên command line vì chúng có thể bị ghi vào shell history, log CI, danh sách process hoặc hệ thống ghi nhận command. Không dùng các ví dụ truyền mật khẩu thật qua chat hoặc tài liệu.

### 4.2. Cách B — Tạo từ Docker config JSON được cấp phát an toàn

Giả sử một pipeline/secret manager cung cấp **file Docker config JSON riêng**, chỉ có auth cần thiết, tại đường dẫn được kiểm soát `/secure/registry/pull-config.json`. File này phải là JSON Docker config có `auths` thích hợp, không chỉ là file token rời.

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret generic pull-credential \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/registry/pull-config.json
```

Ưu điểm: credential không phải xuất hiện trực tiếp trong tham số `--docker-password`. Nhưng **file nguồn và hệ thống tạo file vẫn chứa bí mật**: không commit, không để ở thư mục dùng chung, giới hạn quyền đọc và dọn dẹp theo quy trình.

Có thể dùng cách tương ứng với `kubectl create secret docker-registry ... --from-file=...` khi CLI và nguồn file phù hợp; trọng tâm là tạo Secret **đúng type** với key `.dockerconfigjson` và cấu trúc JSON được kubelet sử dụng.

### 4.3. Cách C — Quản lý từ secret manager/External Secrets/CSI hoặc pipeline

Trong production, mô hình phổ biến là:

```mermaid
flowchart LR
    IAM["Registry: robot account / token chỉ có pull"] --> M["Secret manager được kiểm soát"]
    M --> Sync["Controller/pipeline đồng bộ an toàn"]
    Sync --> KS["Kubernetes Secret cùng namespace"]
    KS --> K["Kubelet dùng khi cần image pull"]
    K --> REG["Private registry"]
    Deploy["Deployment Pod template"] --> KS
```

Các thành phần cần thiết:

1. Registry credential được cấp đúng quyền **read/pull** và có hạn sử dụng/rotation theo policy.
2. Cơ chế đồng bộ credential vào cluster có scope namespace đúng và quyền Kubernetes tối thiểu.
3. Secret có `type: kubernetes.io/dockerconfigjson`, key `.dockerconfigjson` hợp lệ.
4. Deployment/ServiceAccount tham chiếu **đúng tên Secret**.
5. Quy trình rotation, thu hồi, audit và xử lý thời gian chuyển giao credential.
6. Kiểm tra workload thật có thể pull bằng credential mới trước khi xóa credential cũ.

Các sản phẩm secret manager khác nhau có CRD/field và cơ chế đồng bộ riêng. Bài này không giả định có sẵn External Secrets Operator hoặc bất kỳ plugin nào trong cluster.

### 4.4. Phân biệt cách tạo với nơi tiêu thụ

`kubectl create secret ...` chỉ tạo Secret tại API server. **Không có Pod nào tự được gán Secret đó chỉ vì tên là `pull-credential`**. Cần gắn bằng `spec.imagePullSecrets` hoặc ServiceAccount được chọn.

Tương tự, lệnh `kubectl create secret docker-registry` có thể thành công dù registry host sai, token hết hạn hoặc image không tồn tại. Việc xác thực thật chỉ được kiểm chứng khi kubelet kéo **một image riêng mà registry yêu cầu quyền**.

## 5. Gắn ImagePullSecret trực tiếp vào Pod hoặc Deployment

### 5.1. Tham chiếu ở cấp Pod

Một Pod dùng private image và Secret `pull-credential`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-test
  namespace: registry-lab
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: pull-credential
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      imagePullPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - "echo image-pull-success; sleep 300"
```

**Đây là manifest khung để học, không phải workload chạy được khi chưa thay registry, image và credential.** Miền `example.invalid` sẽ không phân giải đến một registry thật. Khi chạy với registry lab thực, bảo đảm repository chứa image tương thích với `/bin/sh`, ví dụ một bản mirror được ủy quyền của BusyBox.

Các điều kiện bắt buộc:

- Pod và Secret ở cùng namespace `registry-lab`.
- `imagePullSecrets[].name` đúng tên Secret.
- Secret có thông tin phù hợp với registry đang pull.
- Node truy cập được DNS, network và TLS của registry.
- Credential được cấp quyền pull **đúng repository/tag/digest**.
- Image tồn tại và tương thích hệ điều hành/kiến trúc node, chính sách admission và runtime.

### 5.2. Khi dùng Deployment, đặt ở Pod template

Trong Deployment, trường không nằm ở `Deployment.metadata` hay `Deployment.spec` trực tiếp, mà ở **`Deployment.spec.template.spec.imagePullSecrets`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: private-web
  namespace: registry-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: private-web
  template:
    metadata:
      labels:
        app: private-web
    spec:
      imagePullSecrets:
        - name: pull-credential
      containers:
        - name: web
          image: registry.example.invalid/team/web:1.0.0
          imagePullPolicy: Always
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
```

Ở đây:

- Deployment controller/ReplicaSet tạo hai Pod theo template.
- Kubelet mỗi node sử dụng Secret được tham chiếu khi cần kéo image.
- Nếu pull thất bại, Pod có thể chưa bao giờ khởi chạy container, nên `kubectl logs` chưa có log ứng dụng.
- Thay `imagePullSecrets` trong **Pod template** là thay đổi `spec.template`, có thể kích hoạt rolling update. Chỉ thay Secret data không tự làm Deployment tạo Pod mới.

### 5.3. Một Pod dùng nhiều Secret khi cần

```yaml
spec:
  imagePullSecrets:
    - name: registry-team-a
    - name: registry-shared
```

Mỗi Secret có thể chứa thông tin đăng nhập cho một hoặc nhiều registry. Đây không phải chính sách tự cấp quyền rộng: credential trong từng Secret vẫn quyết định repository nào được pull. Tránh cấu hình thừa nhiều credential trong một namespace vì tăng phạm vi rủi ro khi quyền tạo Pod hoặc đọc Secret bị lạm dụng.

**Không dùng tên Secret ở namespace khác:** API chỉ cho tham chiếu tên, không cho cú pháp `other-namespace/pull-credential` ở trường này.

## 6. Gắn qua ServiceAccount: phù hợp nhiều workload trong cùng namespace

Nếu nhiều Pod cùng sử dụng một registry, có thể khai báo `imagePullSecrets` trên **ServiceAccount** riêng. Khi một Pod mới sử dụng ServiceAccount này và chưa khai báo danh sách image pull secrets của riêng nó, cơ chế ServiceAccount admission có thể đưa danh sách từ ServiceAccount vào Pod khi tạo.

### 6.1. ServiceAccount chuyên dụng

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: registry-lab
imagePullSecrets:
  - name: pull-credential
```

Pod mới chọn ServiceAccount:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: via-service-account
  namespace: registry-lab
spec:
  serviceAccountName: registry-puller
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - "echo registry-auth-test; sleep 300"
```

`automountServiceAccountToken: false` là lựa chọn phù hợp khi Pod **không cần truy cập Kubernetes API**. Việc không mount token ServiceAccount vào container **khác** với việc kubelet sử dụng ImagePullSecret để kéo image. Đừng bỏ `automountServiceAccountToken: false` chỉ vì muốn kéo image riêng.

### 6.2. Những điều kế thừa cần biết

1. ServiceAccount phải tồn tại **trong cùng namespace** với Pod.
2. Pod phải tham chiếu đúng `serviceAccountName` (hoặc dùng ServiceAccount mặc định theo chính sách namespace).
3. Danh sách `imagePullSecrets` được áp dụng khi **Pod được tạo**; sửa ServiceAccount sau đó không tự chỉnh mọi Pod đã tồn tại.
4. Nếu Pod khai báo `spec.imagePullSecrets` riêng, **không mặc định Kubernetes sẽ cộng dồn** toàn bộ Secret của ServiceAccount. Kiểm tra **Pod object thực tế** sau admission để biết danh sách kubelet sẽ dùng.
5. Khi triển khai với Deployment, muốn mọi replica mới kế thừa ServiceAccount, đặt `serviceAccountName` trong `spec.template.spec`.
6. Không tự sửa ServiceAccount `default` ở namespace production cho tiện: hành động đó có thể mở rộng quyền sử dụng registry credential cho tất cả Pod mới dùng mặc định.

Để quan sát Pod sau khi được tạo:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod via-service-account \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}'
```

Đây là kiểm tra tham chiếu **không xuất nội dung Secret**.

### 6.3. Không nhầm RBAC với quyền registry

Một ServiceAccount **không cần được cấp `get secrets` qua RBAC** chỉ để imagePullSecrets có hiệu lực theo cơ chế bình thường. Kubelet lấy Secret được tham chiếu thông qua quyền của thành phần node/API thích hợp; Pod không phải tự gọi API server để đọc Secret.

Ngược lại, một người có quyền tạo Pod trong namespace có thể có khả năng yêu cầu pull image bằng Secret tồn tại trong namespace theo policy cluster. Vì vậy, ranh giới bảo mật không chỉ là “ai có quyền `get secrets`”; cần kiểm soát quyền tạo Pod/Deployment, ServiceAccount được dùng, admission policy và phạm vi credential registry.

## 7. `imagePullPolicy` và cache: vì sao một Pod chạy được chưa chứng minh auth đúng?

Kubelet/container runtime có thể có image đã được lưu trên node. Kết quả phụ thuộc `imagePullPolicy` và khả năng xác thực registry ở thời điểm cần pull.

| Chính sách | Hành vi tổng quát | Nguy cơ hiểu sai |
| --- | --- | --- |
| `Always` | Mỗi khi khởi chạy container, kubelet cố xác định image theo registry; nếu layer/digest đã cached có thể tái sử dụng dữ liệu | Không nhất thiết tải lại tất cả layer, nhưng thường cần tương tác với registry |
| `IfNotPresent` | Nếu image đã có cục bộ, có thể sử dụng mà không tải lại | Pod chạy trên node A không chứng minh credential còn hợp lệ trên node B chưa có image |
| `Never` | Chỉ dùng image có sẵn trên node | Không dùng để kiểm chứng ImagePullSecret trên registry |

Nếu không chỉ định `imagePullPolicy` khi object được tạo, Kubernetes có các quy tắc mặc định liên quan image tag (chẳng hạn `:latest` hoặc thiếu tag thường mặc định `Always`; tag khác thường `IfNotPresent`). Giá trị mặc định được đặt khi tạo Pod/Pod template theo quy tắc API và **không nên giả định tự đổi** chỉ vì bạn sửa tag về sau.

**Trong lab xác minh private registry**, dùng `imagePullPolicy: Always` để yêu cầu kubelet kiểm tra image registry theo cơ chế runtime, nhưng vẫn phải ghi nhớ rằng cache và credential provider của node có thể ảnh hưởng kết quả. Bằng chứng mạnh hơn là một image **thực sự private**, không có quyền anonymous pull, cùng Pod Events và registry audit logs khi có.

### 7.1. Tag và digest

Ví dụ:

```text
registry.example.invalid/team/web:1.0.0
registry.example.invalid/team/web@sha256:<digest>
```

Tag có thể bị cập nhật/trỏ sang nội dung khác nếu registry cho phép. Digest xác định nội dung image cụ thể; pin bằng digest giúp triển khai có thể tái lập và điều tra supply chain rõ hơn. Tuy nhiên **digest không bỏ qua quyền xác thực**: node vẫn có thể cần credential để lấy manifest/layers của private image.

Đừng đổi tag/ngữ nghĩa image trong lúc chỉ muốn kiểm thử credential, vì sẽ tạo thêm một biến độc lập làm khó xác định nguyên nhân thất bại.

### 7.2. Các cách khác để node có credential

ImagePullSecret là một cơ chế, không phải lựa chọn duy nhất. Trong cluster do nền tảng quản lý, node/container runtime có thể sử dụng:

- Kubelet credential provider plugin lấy token động từ hệ thống được cấu hình.
- Identity của node hoặc cơ chế registry integration do managed Kubernetes/cloud cung cấp.
- Node-level registry auth được quản lý bởi đội nền tảng.

Khi đã có phương thức xác thực ở cấp node, Pod có thể kéo private image mà không khai báo ImagePullSecret. Trước khi tạo thêm Secret phân tán, kiểm tra thiết kế của cluster. Tuy nhiên, **không** coi Kubernetes ServiceAccount RBAC thông thường là quyền registry trực tiếp nếu chưa có cơ chế tích hợp rõ ràng.

## 8. Lab A: tạo và kiểm tra Secret bằng credential giả

Phần này có thể thực hiện trên cluster lab **không có private registry thật**. Mục tiêu là thực hành **Secret type, namespace, reference và dry-run**, không phải thử auth thành công.

### 8.1. Điều kiện và xác nhận cluster

Bạn cần quyền tạo Namespace, Secret, ServiceAccount; nếu chỉ chạy dry-run một Pod manifest, cần quyền thích hợp theo môi trường. Ví dụ giả định context `kind-lab-k8s`: **thay bằng context lab đã được xác nhận**. Không dùng các lệnh dưới đây trên production.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace registry-lab
```

Nếu namespace `registry-lab` đã tồn tại, kiểm tra chủ sở hữu và tài nguyên trước khi sử dụng. Không ghi đè một namespace có dữ liệu người khác chỉ vì trùng tên.

### 8.2. Tạo Secret giả có định dạng hợp lệ

Chỉ dùng **giá trị fake công khai** dưới đây:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret docker-registry pull-demo \
  --docker-server=registry.example.invalid \
  --docker-username=demo-user \
  --docker-password=not-a-real-token
```

Lệnh tạo một Kubernetes Secret đúng kiểu dữ liệu dành cho registry. Nó không thử đăng nhập registry. Nếu báo `AlreadyExists`, dừng và xác minh object đã có; không ghi đè một Secret cùng tên do người khác quản lý.

Kiểm tra metadata/type **không in dữ liệu mật**:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  get secret pull-demo \
  -o jsonpath='{.metadata.name}{"\n"}{.type}{"\n"}'
kubectl --context=kind-lab-k8s -n registry-lab get secrets
```

Kỳ vọng type là `kubernetes.io/dockerconfigjson`. `kubectl get secrets` thường cho thấy tên, type, số data keys và tuổi Secret, **không hiển thị giá trị trực tiếp**.

**Không thực hành bằng cách xuất** `kubectl get secret pull-demo -o yaml` rồi dán vào ticket; trường `data` vẫn chứa credential được encode có thể giải mã được. Ngay cả khi ở lab, hãy tập thói quen quan sát tối thiểu.

### 8.3. Tham chiếu trực tiếp vào Pod nhưng chỉ chạy dry-run

Lưu file `private-image-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-test
  namespace: registry-lab
  labels:
    app.kubernetes.io/name: image-pull-lab
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: pull-demo
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
      imagePullPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - "echo private-image-pulled; sleep 300"
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Kiểm tra mà **không tạo Pod**:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=client -f private-image-pod.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server -f private-image-pod.yaml
```

Server-side dry-run có thể xác minh API/schema/admission, **nhưng không kéo image và không thử token registry**. Bài lab A **dừng ở dry-run** để tránh chủ động tạo Pod lỗi DNS với hostname `example.invalid`.

### 8.4. Tạo ServiceAccount và xem cấu hình kế thừa

Lưu file `registry-puller-sa.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: registry-lab
imagePullSecrets:
  - name: pull-demo
```

Chỉ trên cluster lab:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f registry-puller-sa.yaml
kubectl --context=kind-lab-k8s apply -f registry-puller-sa.yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get serviceaccount registry-puller -o yaml
```

Trong Pod template sử dụng ServiceAccount, cấu hình:

```yaml
spec:
  serviceAccountName: registry-puller
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/lab/busybox:1.36
```

Đoạn này là **trích đoạn Pod spec**, không phải Pod manifest hoàn chỉnh. Khi tạo một Pod thực tế dựa trên nó, kiểm tra `spec.imagePullSecrets` của Pod để biết danh sách đã được điền theo ServiceAccount chưa. Không áp dụng Pod sử dụng hostname giả trong lab A.

### 8.5. Kiểm tra quyền trước thao tác

```bash
kubectl --context=kind-lab-k8s -n registry-lab auth can-i get secrets
kubectl --context=kind-lab-k8s -n registry-lab auth can-i create secrets
kubectl --context=kind-lab-k8s -n registry-lab auth can-i create pods
kubectl --context=kind-lab-k8s -n registry-lab auth can-i patch deployments
```

Các câu hỏi trả về `yes/no` về RBAC/authorization của **người đang thực hiện lệnh**, không phải quyền kéo image của token registry. Nếu `no`, cần người có quyền thực hiện thao tác tương ứng; không tự cấp `cluster-admin` để vượt chính sách.

## 9. Lab B (tùy chọn): kiểm chứng pull trên private registry thật trong lab

Chỉ làm phần này khi bạn có **registry thử nghiệm hợp lệ**, image đã đẩy lên, token/robot account được cấp quyền read/pull và cluster node được phép kết nối tới registry. Không cần có registry để hoàn thành lab A.

### 9.1. Chuẩn bị bảo mật bên ngoài repository

Đội nền tảng/secret manager cấp tệp Docker config JSON **chỉ cho registry lab**. Không chia sẻ nội dung credential với người đọc bài, không in file vào console hoặc lưu vào repository.

Ví dụ đường dẫn file bảo mật được pipeline cung cấp:

```text
/secure/registry/pull-config.json
```

Thay bằng đường dẫn thực tế trong môi trường có quyền, sau đó tạo Secret. Nếu đã tạo `pull-demo` với credential giả, **tạo tên mới** để tránh nhập nhằng:

```bash
kubectl --context=kind-lab-k8s -n registry-lab create secret generic pull-credential \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/registry/pull-config.json
```

Không dùng command `cat` hoặc `kubectl get secret -o yaml` để “xác minh” token. Kiểm tra type và tên như lab A; nếu file nguồn là Docker config chỉ có `credsStore` mà không có auth usable, sửa **nguồn credential** thay vì nghĩ tạo Secret thành công đã chứng minh registry auth.

### 9.2. Sửa Pod manifest để dùng image và Secret thật của lab

Trong file `private-image-pod.yaml`:

- Đổi `imagePullSecrets[].name` thành `pull-credential`.
- Đổi `image` sang repository/tag hoặc digest có thật trên registry lab mà node được phép truy cập.
- Đảm bảo image chứa `/bin/sh` và chương trình `sleep` nếu giữ `command` minh họa; nếu image khác, thay bằng lệnh giữ container chạy thích hợp.
- Đảm bảo node tin cậy chứng chỉ TLS của registry và có đường mạng đến endpoint.

Nếu registry thật được cấu hình rồi, có thể áp dụng:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f private-image-pod.yaml
kubectl --context=kind-lab-k8s apply -f private-image-pod.yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test -o wide
kubectl --context=kind-lab-k8s -n registry-lab \
  describe pod private-image-test
```

Khi image pull thành công và container có thể chạy/được đánh giá Ready:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  wait --for=condition=Ready pod/private-image-test --timeout=180s
kubectl --context=kind-lab-k8s -n registry-lab \
  logs pod/private-image-test -c worker --tail=20
```

Dấu hiệu mong đợi: Pod Events có các bước pull/pulled/created/started tùy điều kiện image cache và runtime; container log có dòng `private-image-pulled`. Đây mới là bằng chứng thực hành về một lần image pull, nhưng vẫn cần phân tích image cache và audit của registry nếu muốn **chứng minh** lần thử thực sự dùng credential mới.

### 9.3. Quan sát khi pull thất bại

Nếu Pod `ErrImagePull` hoặc `ImagePullBackOff`:

```bash
kubectl --context=kind-lab-k8s -n registry-lab \
  describe pod private-image-test
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test -o yaml
kubectl --context=kind-lab-k8s -n registry-lab \
  get secret pull-credential -o jsonpath='{.type}{"\n"}'
```

`get pod -o yaml` cho thấy **tên** Secret và trạng thái container, không tự chứa giá trị của Secret. Dù vậy, review output trước khi chia sẻ vì có thể có metadata nhạy cảm của tổ chức.

**Đừng phụ thuộc vào `kubectl logs` khi image chưa pull xong:** container chưa được tạo nên thường không có log ứng dụng. Events và thông báo trạng thái pull là điểm bắt đầu đúng.

Nếu không sửa manifest theo đúng điều kiện ở 9.2, hostname `registry.example.invalid` sẽ khiến thử nghiệm live thất bại là **điều dự kiến**; đó không phải bằng chứng token Kubernetes sai.

### 9.4. Dọn dẹp tài nguyên thử nghiệm

Trước khi dọn, xác minh đúng context, namespace và những object thực sự được tạo trong lab:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n registry-lab \
  get pods,serviceaccounts,secrets
```

Chỉ khi namespace `registry-lab` **được tạo riêng cho bài học**, không có workload/credential của người khác và không cần giữ dữ liệu thử nghiệm, mới xóa toàn namespace:

```bash
kubectl --context=kind-lab-k8s delete namespace registry-lab
```

Xóa namespace sẽ xóa **mọi resource namespaced** trong đó, không chỉ Secret giả hay Pod thử nghiệm. Nếu namespace được dùng chung, hãy xác minh quyền sở hữu rồi chỉ xóa những Pod, ServiceAccount và Secret demo đã được phép dọn; không xóa Secret sản xuất hoặc tài khoản registry ở hệ thống ngoài. Xóa Kubernetes Secret **không tự thu hồi** token registry đã được cấp; muốn thu hồi credential thật phải thực hiện tại registry/secret manager theo quy trình riêng.

## 10. Xử lý lỗi ImagePullSecret và registry theo nguyên nhân

Bảng sau nên được dùng cùng `kubectl describe pod` và Events thực tế, không phán đoán từ một chuỗi `ImagePullBackOff` duy nhất.

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và xử lý |
| --- | --- | --- |
| `FailedToRetrieveImagePullSecret` | Pod tham chiếu Secret không tồn tại, sai namespace hoặc lỗi đọc Secret | Kiểm tra `spec.imagePullSecrets`, Pod namespace, Secret name/type, Events |
| `ErrImagePull` / `ImagePullBackOff` | Lỗi tổng quát; kubelet retry với backoff | Đọc **message gốc trong Events** thay vì xem đây là nguyên nhân |
| Registry trả `401 Unauthorized` | Credential thiếu, hết hạn, sai hoặc server không nhận được auth phù hợp | Kiểm tra registry host/path, credential rotation, identity của robot account; xem audit registry |
| Registry trả `403 Forbidden` | Đã xác thực nhưng không có quyền pull repository/tag hoặc policy từ chối | Kiểm tra ACL/token scope và repository; không mở quyền push/admin để khắc phục |
| `manifest unknown` / `not found` | Sai tên repository/tag/digest hoặc image chưa được push | So sánh image reference với registry catalog được phép truy cập |
| `x509: certificate signed by unknown authority` | Node/container runtime không tin CA của registry | Cấu hình CA tin cậy **ở node/runtime** theo quy trình; không tắt TLS verification |
| `no such host` | DNS node không phân giải được registry | Kiểm tra node DNS, proxy, host/port, firewall, private DNS |
| Timeout / connection refused | Node không truy cập được registry, proxy/network/port lỗi | Kiểm tra egress của **node**, route, firewall, registry health và endpoint |
| `429 Too Many Requests` | Registry rate limit/quota | Kiểm tra quota, token scope, pacing/cache và policy registry |
| Pull được trên laptop nhưng node không pull được | Laptop có credential helper/CA/network khác node | So sánh config node/runtime, registry URL, auth source và connectivity |
| Pod cũ chạy nhưng Pod mới `ImagePullBackOff` | Image cache cũ, credential bị thu hồi, khác node hoặc tag mới | Kiểm tra `imagePullPolicy`, Pod node, image digest và thời điểm rotation |
| Secret đúng type nhưng vẫn 401 | JSON `auths` thiếu credential usable hoặc sai registry | Kiểm tra luồng tạo Docker config bằng kênh an toàn; không in auth/token |
| Pod dùng SA mà `imagePullSecrets` trống | SA sai namespace/tên hoặc Pod đã tạo trước khi SA thay đổi | Đọc ServiceAccount và Pod spec, tạo lại Pod theo controller khi cần |
| Workload đã sửa `imagePullSecrets` nhưng vẫn lỗi | Deployment chưa tạo Pod mới hoặc image/policy khác dự kiến | Đọc Pod template, rollout status, Pod thực tế và Events |
| `CreateContainerConfigError` | Lỗi cấu hình container/Secret/ConfigMap khác, không nhất thiết image pull | Đọc Events và các reference thay vì đổ lỗi registry |
| Pull thành công, Pod `CrashLoopBackOff` | Image đã có nhưng tiến trình bên trong container lỗi | Chuyển sang logs/lastState/probes, không sửa ImagePullSecret vô căn cứ |

### 10.1. Quy trình điều tra an toàn, không lộ credential

Xác nhận context rồi dùng namespace/tên Pod thực tế:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n registry-lab get pods -o wide
kubectl --context=kind-lab-k8s -n registry-lab describe pod private-image-test
kubectl --context=kind-lab-k8s -n registry-lab \
  get pod private-image-test \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.imagePullSecrets[*].name}{"\n"}{.spec.containers[*].image}{"\n"}'
kubectl --context=kind-lab-k8s -n registry-lab get serviceaccounts
kubectl --context=kind-lab-k8s -n registry-lab get secrets
```

Quy trình từng bước:

1. **Đúng cluster và namespace?** Không suy tên Secret là duy nhất toàn cluster.
2. **Đúng Pod/image?** Đối chiếu registry host/port, repository, tag/digest với registry catalog.
3. **Pod đang sử dụng Secret nào?** Đọc `spec.imagePullSecrets` và ServiceAccount đã admission.
4. **Secret có tồn tại và đúng type không?** Xem metadata/type mà không xuất `data`.
5. **Node có kết nối registry và tin CA không?** Nhớ rằng image pull diễn ra trước app container.
6. **Registry chấp nhận token và scope không?** Dựa trên registry logs/audit, không gửi token cho người hỗ trợ.
7. **Có cache/registry credential provider khác không?** Kiểm tra `imagePullPolicy` và cách node thực sự xác thực.
8. **Sau khi sửa, Pod mới có dùng cấu hình mới không?** Kiểm tra rollout/Pod template, Events và điều kiện Ready.

### 10.2. Đừng khắc phục 401 bằng cách mở quyền quá rộng

Nếu robot account chỉ được pull `team/web`, lỗi 403 khi pull `team/db` có thể do repository không được phép. Biện pháp đúng là xác nhận image reference, mục đích sử dụng và cấp **scope read/pull chính xác** nếu được duyệt. Không chuyển robot account sang admin, không đưa token của người quản trị registry vào ImagePullSecret.

Tương tự, `kubectl auth can-i get secrets` không trả lời credential registry đúng hay sai. RBAC Kubernetes và registry ACL là **hai lớp phân quyền khác nhau**.

## 11. Rotation và vận hành vòng đời ImagePullSecret

### 11.1. Credential có vòng đời độc lập với container đang chạy

Khi token registry hết hạn:

- Container đã **chạy từ trước** có thể tiếp tục hoạt động; nó không cần pull lại image chỉ vì token hết hạn.
- Pod mới được tạo hoặc container mới cần image trên node chưa cached có thể thất bại.
- Secret được cập nhật không có nghĩa kubelet sẽ khởi động lại Pod đang chạy; Kubernetes không tự rollout Deployment chỉ vì Secret data đổi.
- Với Secret mới, lần image pull kế tiếp có thể dùng credential mới theo thời điểm controller/kubelet nhận thông tin, kết nối registry và image policy.

Chính vì vậy, sự cố credential thường lộ ra ở **đợt scale-up, rollout, node replacement hoặc khôi phục sau lỗi node**, chứ không nhất thiết ngay thời điểm token bị thu hồi.

### 11.2. Quy trình rotation có thể kiểm chứng

Một quy trình production nên ưu tiên **tạo Secret phiên bản mới và chuyển reference** qua nguồn triển khai chính thức:

1. Tạo token registry mới có quyền **pull** và thời hạn hợp lý, nhưng chưa thu hồi token cũ.
2. Đồng bộ nó thành Secret mới, ví dụ `pull-credential-v2`, ở đúng namespaces; không commit credential.
3. Kiểm tra type/metadata và thử pull từ một Pod thử nghiệm ở môi trường được phép, có chú ý cache image.
4. Cập nhật `Deployment.spec.template.spec.imagePullSecrets` hoặc ServiceAccount được dùng, theo quy trình GitOps/CI.
5. Triển khai có giám sát: Pod mới `Ready`, Events không báo pull error, registry audit cho biết token mới được chấp nhận khi có thể kiểm tra.
6. Chỉ thu hồi token cũ sau khi xác nhận không còn workload/namespaces/nodes phụ thuộc vào nó và có kế hoạch rollback.
7. Xóa Secret cũ theo chính sách quản lý credential, cập nhật inventory, ghi ngày hiệu lực và audit.

Nếu đang dùng một External Secrets controller quản lý Secret, chỉnh nguồn từ secret manager/CR chính thức; **không patch trực tiếp dữ liệu do controller quản lý** để tránh bị reconcile ghi đè.

### 11.3. Có thể cập nhật Secret tại chỗ không?

Có thể nếu Secret không đánh dấu immutable và người vận hành có quyền, nhưng đổi cùng tên làm khó chứng minh Pod nào đã dùng phiên bản credential nào trong một cửa sổ chuyển tiếp. Dùng Secret mới/Pod template mới giúp kiểm soát và audit tốt hơn.

Nếu phải cập nhật tại chỗ, kiểm tra cơ chế cache, thời gian truyền cập nhật, kế hoạch đợi các Pod cần pull, và thử một Pod mới trong namespace lab. Không dựa vào việc `kubectl apply` thành công để kết luận token mới đã được registry chấp nhận.

### 11.4. ImagePullSecret immutable

Kubernetes Secret có thể khai báo `immutable: true`. Khi đó không thể sửa `data` tại chỗ; để rotation phải tạo **Secret mới** và cập nhật reference. Cách này phù hợp với chính sách versioned secrets và giảm thao tác sửa nhầm, nhưng cần kiểm soát số lượng bản cũ và không xóa trước khi mọi consumer đã chuyển.

## 12. Bảo mật ImagePullSecret theo nhiều lớp

### 12.1. Nguyên tắc đặc quyền tối thiểu

| Lớp | Điều cần giới hạn | Tại sao? |
| --- | --- | --- |
| **Registry** | Token chỉ có pull repository cụ thể; không có push/delete/admin | Nếu token lộ, giảm tác động lên artifact và chuỗi cung ứng |
| **Kubernetes RBAC** | Hạn chế create/update/get/list/watch Secret; kiểm soát tạo Pod/Deployment | Secret có thể chứa credential có thể giải mã |
| **Namespace** | Mỗi môi trường/đội có Secret và quyền riêng | Tránh reuse token production ở dev |
| **ServiceAccount** | Gắn pull Secret vào SA chuyên dụng, không mở rộng SA default tùy tiện | Tránh mọi Pod vô tình dùng token chung |
| **Storage/etcd** | Mã hóa Secret at rest và bảo vệ backup/etcd, TLS trong đường truyền | Base64 trong Secret không phải mã hóa dữ liệu |
| **Pipeline/secret manager** | Kiểm soát nơi lưu token và log, cấp phát/rotation/audit | Tránh lộ trong Git, terminal, CI artifact |
| **Node/runtime** | Trust store TLS chính xác, node identity, network egress | Image pull xảy ra ở node, trước app |
| **Image supply chain** | Pin digest, scan/sign/verify images theo policy | Token hợp lệ không có nghĩa image an toàn |

**Đặc biệt:** Một user được phép `list secrets` trong namespace có thể đọc dữ liệu các Secret trả về qua API, nên `list/watch` cần được đánh giá kỹ, không chỉ `get`. Khóa dữ liệu ở mức credential không chỉ là chuyện tránh in base64 ra màn hình.

### 12.2. TLS của registry không được “sửa” bằng cách tắt xác thực

Khi node báo lỗi `x509`, vấn đề thường là trust chain hoặc endpoint certificate sai. Vì kubelet/runtime kéo image, thêm CA file **vào container ứng dụng** không giúp pull thành công: container còn chưa được tạo.

Cách xử lý là quản lý CA/registry trust **trên các node hoặc runtime** bằng cơ chế do nền tảng hỗ trợ, đồng nhất các node và kiểm tra certificate SAN, expiry, DNS. Tránh cấu hình “insecure registry” hoặc bỏ qua TLS verification để chữa nhanh, trừ trường hợp chính sách lab riêng có kiểm soát và hiểu rõ rủi ro.

NetworkPolicy thông thường áp dụng cho Pod traffic; đường kết nối từ container runtime trên node tới registry có thể không tuân theo cùng đường đi. Khi pull timeout, cần kiểm tra **node egress, private DNS, firewall, NAT/proxy và registry health**, thay vì chỉ đọc NetworkPolicy của Pod.

### 12.3. Không trộn quyền pull image và bí mật runtime

ImagePullSecret nên được dùng đúng mục đích kéo image. Nếu ứng dụng cần database credential hoặc API key để chạy, đó là một dependency riêng: Secret/runtime secret provider, quyền và cơ chế rotation riêng. Không dùng token registry làm identity của ứng dụng hoặc đưa `.dockerconfigjson` vào environment cho app.

### 12.4. Kiểm soát việc lộ credential khi gỡ lỗi

Không chia sẻ:

```bash
# KHÔNG dùng các lệnh dưới để chụp màn hình/dán ticket:
kubectl get secret pull-credential -o yaml
kubectl get secret pull-credential -o jsonpath='{.data}'
```

Đây là **ví dụ lệnh không nên thực hiện để chia sẻ output**, không phải bước thực hành. Giá trị `data` trong output là base64 có thể giải mã.

Thay vào đó, cung cấp:

```text
Context/namespace được phép chia sẻ
Pod name/UID và node
Tên Secret (nếu chính sách cho phép), Secret type
Image registry/repository/tag sau khi loại bỏ thông tin nội bộ nhạy cảm
Reason/message của Events đã rà soát
Thời điểm token rotation và kết quả thử pull không lộ token
```

Nếu nghi ngờ credential đã lộ, không chỉ xóa file local: cần **thu hồi token/robot account hoặc rotate credential** ở registry và kiểm tra audit theo quy trình phản ứng sự cố.

## 13. Câu hỏi tình huống và thực hành bổ sung

### Bài 1 — Phân biệt namespace và registry scope

Deployment ở namespace `payments` dùng image `registry.example.invalid/payments/api:2.0`, nhưng ImagePullSecret cùng tên chỉ tồn tại trong namespace `default`. Pod sẽ tham chiếu Secret nào? Cách khắc phục phù hợp là gì nếu nhóm payments chỉ được pull repository của mình?

### Bài 2 — Secret hợp lệ nhưng Pod vẫn `401`

`kubectl create secret docker-registry` trả thành công. Pod vẫn báo `401 Unauthorized`. Hãy liệt kê ít nhất sáu giả thuyết: host/port sai, token hết hạn, Docker config chỉ chứa credential helper, image tag/repository sai, thiếu quyền pull, node không có đường kết nối hoặc cache làm hiểu sai kết quả.

**Phân biệt:** `401` gắn với auth, còn DNS/TLS có lỗi riêng; đừng gom mọi lỗi image pull thành lỗi credential.

### Bài 3 — Pod đang chạy với token đã bị thu hồi

Một Deployment có ba Pod Ready. Token robot account bị thu hồi; các Pod vẫn hoạt động. Sau khi node bị drain, Pod mới không pull được image. Hãy giải thích tại sao điều này không mâu thuẫn và viết quy trình rotation/verification để giảm downtime.

### Bài 4 — ServiceAccount và imagePullSecrets

Một Pod mới chọn `serviceAccountName: registry-puller` nhưng trong Pod template có `imagePullSecrets` khác. Có thể giả định hai danh sách tự động gộp không? Muốn kiểm tra giá trị mà kubelet thực sự sử dụng, bạn đọc trường nào trên Pod đã được tạo?

### Bài 5 — Quyền Kubernetes khác quyền registry

Một ServiceAccount có quyền `get pods` nhưng không có quyền `get secrets`. Pod của SA đó có thể kéo image bằng ImagePullSecret được gắn hợp lệ không? Nếu có, kubelet dùng quyền nào để lấy Secret? Vì sao user có quyền tạo Pod trong namespace vẫn cần được kiểm soát dù không có quyền trực tiếp đọc Secret?

### Bài 6 — Cache đánh lừa kết quả

Một Pod dùng `imagePullPolicy: IfNotPresent` chạy trên node A nhưng thất bại trên node B. Nêu cách kiểm tra cache, image tag/digest, registry token, node CA/network và cách thiết kế phép thử xác minh credential mới.

### Bài 7 — Quyết định giữa Pod field và ServiceAccount

Bạn vận hành 20 Deployment cùng registry. So sánh việc khai báo `imagePullSecrets` trực tiếp ở từng Pod template với dùng ServiceAccount chuyên biệt. Đề xuất ranh giới namespace, quy trình rotation và cách cập nhật Pod mới mà không mở rộng quyền cho ứng dụng không liên quan.

### Bài 8 — Runbook `ImagePullBackOff`

Viết runbook cho ca trực: từ xác minh context → Pod Events → Secret type/reference → registry authorization → node TLS/network → image policy/cache → sửa source of truth → kiểm tra rollout/Ready. Những output nào **không được** chia sẻ vì có thể chứa credential?

## 14. Ghi nhớ trọng tâm

- **ImagePullSecret giải quyết xác thực ở thời điểm kubelet/container runtime kéo image**, trước khi app container khởi động.
- Secret registry nên dùng **`type: kubernetes.io/dockerconfigjson`** với key **`.dockerconfigjson`**; base64 chỉ là biểu diễn dữ liệu, không phải mã hóa bí mật.
- **Pod và Secret phải ở cùng namespace**; tham chiếu qua `spec.imagePullSecrets` hoặc ServiceAccount được áp dụng khi Pod mới tạo.
- **Quyền RBAC của ServiceAccount khác registry ACL**. Pod không cần quyền `get secrets` chỉ để kubelet pull image, nhưng quyền tạo Pod và quyền đọc Secret vẫn cần được kiểm soát.
- **ImagePullSecret tạo thành công không chứng minh credential hợp lệ**. Cần một lần pull image private thật trên node phù hợp, kiểm tra Events, TLS, mạng và cache.
- **`ErrImagePull`/`ImagePullBackOff` là biểu hiện**, không phải nguyên nhân duy nhất; phân biệt 401, 403, manifest missing, DNS, CA, rate limit.
- **Rotate có kiểm chứng**: cấp token mới có pull-only scope, đồng bộ Secret mới, cập nhật reference, quan sát Pod Ready và registry audit, rồi mới thu hồi token cũ.
- **Không sửa nhanh bằng cách lộ token, cấp quyền admin hoặc tắt TLS**. Giữ một source of truth cho credential và Pod template, tuân thủ nguyên tắc vận hành an toàn.

### Tài liệu tham khảo

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Images and Image Pull Policy](https://kubernetes.io/docs/concepts/containers/images/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Kubernetes — Kubernetes Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Image Credential Provider Configuration](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/)
- [kubectl create secret docker-registry](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_docker-registry/)
