# Cấu hình truy cập registry và tải image trong môi trường thực hành

Trong Kubernetes, khai báo `image` cho một container **không có nghĩa image đã tồn tại trên worker node**. Sau khi Pod được scheduler gán cho một node, **kubelet** yêu cầu container runtime (thường là containerd hoặc CRI-O) kiểm tra, tải và khởi chạy image. Nếu registry không thể truy cập, thiếu quyền hoặc image không phù hợp, Pod có thể kẹt ở `ErrImagePull` hoặc `ImagePullBackOff` dù Deployment và các tài nguyên API đã được tạo thành công.

Bài học thuộc chương **Thiết lập cụm** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi vận hành Kubernetes từ Pod, Deployment và Service đến networking, scheduling, RBAC và autoscaling, cấu hình registry là bước nền tảng để triển khai workload theo **trạng thái mong muốn** một cách có thể lặp lại và xử lý sự cố an toàn.

**Kết quả học tập:** Sau bài này, bạn có thể phân biệt image công khai và image riêng tư; cấu hình `imagePullSecrets` trong đúng namespace; chạy Pod/Deployment thử nghiệm; hiểu ảnh hưởng của `imagePullPolicy` và cache trên node; lần theo các lỗi authentication, authorization, network, TLS, tag và kiến trúc CPU; đồng thời biết cách bảo vệ, xoay vòng credential dùng để kéo image.

## 1. Registry tham gia luồng khởi chạy Pod như thế nào?

**Container registry** lưu trữ image dưới dạng manifest và các lớp dữ liệu (*layers*). Địa chỉ image thường gồm:

```text
registry.example.com/team/catalog:1.2.3
|------------------| |----------| |---|
      registry         repository   tag

registry.example.com/team/catalog@sha256:<digest>
                                           ^ tham chiếu theo nội dung
```

Ở đây, `registry.example.com` là hostname minh họa, **không phải registry có sẵn**. Một địa chỉ không ghi hostname registry, như `nginx:stable-alpine`, thường được runtime hiểu là image trên Docker Hub theo quy tắc phân giải tên image của runtime.

| Khái niệm | Ý nghĩa khi triển khai |
| --- | --- |
| **Registry** | Máy chủ/dịch vụ cung cấp image, có thể công khai hoặc yêu cầu xác thực |
| **Repository** | Nhóm image theo tên, ví dụ `team/catalog` |
| **Tag** | Nhãn tham chiếu phiên bản, ví dụ `1.2.3`; nhiều registry cho phép tag bị ghi đè |
| **Digest** | Định danh dựa trên nội dung image manifest; hữu ích khi cần triển khai đúng artifact đã kiểm chứng |
| **Pull** | Worker node lấy metadata/layers cần thiết để chạy image |
| **Push** | Máy build/CI tải image lên registry; là thao tác và quyền riêng với pull |
| **Image cache** | Image/layers đã có trên node có thể được tái sử dụng tùy chính sách tải |
| **`imagePullSecrets`** | Tham chiếu tới Secret chứa credential registry được kubelet sử dụng khi pull image |

### 1.1. Ai thực sự tải image?

```mermaid
sequenceDiagram
    participant O as Người vận hành / CI
    participant A as kube-apiserver
    participant S as Scheduler
    participant K as Kubelet trên node
    participant R as Container runtime
    participant G as Registry
    O->>A: kubectl apply -f workload.yaml
    A-->>O: Lưu khai báo vào API
    S->>A: Bind Pod vào node phù hợp
    K->>A: Theo dõi Pod và nhận cấu hình
    K->>A: Đọc tham chiếu imagePullSecrets (nếu có)
    K->>R: Yêu cầu chuẩn bị image
    R->>G: Resolve image, xác thực và tải layers khi cần
    G-->>R: Manifest + image layers
    R-->>K: Image đã sẵn sàng
    K->>R: Khởi chạy container
    K->>A: Cập nhật Pod status / Events
```

Sơ đồ là mô hình logic, không biểu diễn tất cả lời gọi nội bộ CRI hay cách runtime dùng cache. Hai điểm quan trọng:

1. **`kubectl apply` chạy ở máy người vận hành không tự tải image vào node.** Kubernetes API tiếp nhận trạng thái mong muốn; quá trình pull xảy ra ở node sẽ chạy Pod.
2. **Đăng nhập Docker trên laptop không tự đăng nhập registry cho các worker node.** Môi trường Docker của laptop và container runtime trong cluster thường có cấu hình và nơi lưu credential khác nhau.

Việc pull còn phụ thuộc DNS, proxy/NAT/egress, TLS certificate, quyền truy cập registry, phiên bản/tag/digest, CPU architecture và các chính sách admission của cluster.

## 2. Chuẩn bị môi trường thực hành

### 2.1. Điều kiện đầu vào

- Có cluster thực hành hoạt động, `kubectl` kết nối đúng context, và quyền tạo namespace, Deployment/Pod/ServiceAccount/Secret theo phạm vi được cấp.
- Worker node có đường mạng đến registry cần kiểm thử, bao gồm DNS, cổng HTTPS và proxy/NAT nếu hạ tầng yêu cầu.
- Với registry riêng: có **repository thực sự tồn tại** và credential có quyền **pull/read**; không cần cấp quyền push cho node.
- Có chỗ an toàn để lưu credential tạm (ví dụ trình quản lý bí mật hoặc máy thực hành cá nhân); tránh copy token vào Git, chat, manifest hay log.

Các lệnh bên dưới dùng cú pháp `kubectl` phổ biến. Đoạn dùng `$VARIABLE`, `mktemp`, `printf` và `rm` dành cho shell **Bash** trên Linux/macOS/WSL; nếu chạy PowerShell, cần chuyển tương ứng cú pháp biến môi trường và xử lý thư mục tạm.

Kiểm tra context trước khi thay đổi cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

Tạo namespace riêng cho bài tập (chỉ khi được phép và chưa tồn tại):

```bash
kubectl create namespace image-lab

# Kiểm tra một phần quyền cần thiết trong namespace
kubectl auth can-i create deployments -n image-lab
kubectl auth can-i create pods -n image-lab
kubectl auth can-i create secrets -n image-lab
```

`kubectl auth can-i` kiểm tra quyền của danh tính `kubectl` hiện tại đối với Kubernetes API, **không kiểm tra** credential của registry hay khả năng egress của worker node. Nếu namespace hoặc một thao tác bị chính sách cluster từ chối, sử dụng namespace bài tập do người quản trị cấp và thay `image-lab` trong các lệnh; không tự mở rộng quyền.

## 3. Thực hành A — Kéo image công khai

Mục đích là xác nhận Pod có thể được tạo, xếp lịch và chạy image từ registry công khai mà không cần Secret.

### 3.1. Tạo Deployment

Lưu file `public-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: public-web
  namespace: image-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: public-web
  template:
    metadata:
      labels:
        app: public-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: Always
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
```

Ví dụ dùng tag `stable-alpine` để dễ thực hành, nhưng **tag này có thể thay đổi theo thời gian**; khi cần tái lập chính xác một bản phát hành, nên dùng image đã kiểm duyệt và ghim digest. `imagePullPolicy: Always` yêu cầu runtime kiểm tra tham chiếu với registry khi khởi động container, nhưng layers đã có trên node vẫn có thể được tái sử dụng; nó **không đồng nghĩa tải lại mọi byte** mỗi lần chạy.

Áp dụng và chờ workload hội tụ:

```bash
kubectl apply --dry-run=server -f public-web.yaml
kubectl apply -f public-web.yaml
kubectl -n image-lab rollout status deployment/public-web --timeout=120s
kubectl -n image-lab get deployment public-web
kubectl -n image-lab get pods -l app=public-web -o wide
kubectl -n image-lab get events --sort-by=.metadata.creationTimestamp
```

Kỳ vọng: Deployment có một replica `READY`, Pod có `READY 1/1` và không có sự kiện pull lỗi. Nếu node thiếu tài nguyên hoặc cluster áp dụng chính sách bảo mật image/container nghiêm ngặt, Pod có thể chưa chạy dù manifest hợp lệ; hãy dựa vào Events để xác định nguyên nhân.

### 3.2. Xác minh image mà node thực sự chạy

```bash
# Xem trạng thái từng container và các sự kiện pull/start
kubectl -n image-lab describe pods -l app=public-web

# Xem tham chiếu image trong spec và imageID thực tế của container
kubectl -n image-lab get pods -l app=public-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{"spec: "}{.spec.containers[0].image}{"\n"}{"imageID: "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

Trường `imageID` có thể thể hiện digest/reference theo runtime; nó giúp kiểm tra artifact đã được chạy, nhưng định dạng đầu ra có thể khác theo môi trường. Sự kiện `Pulling`, `Pulled` hoặc `Container image ... already present on machine` (tùy cấu hình) giúp phân biệt một phần quá trình tải và tái sử dụng cache.

**Giới hạn kiểm chứng:** Pod chạy thành công khi node đã có image chưa chứng minh rằng node luôn kéo được image từ registry trong tương lai. Với `IfNotPresent`, runtime có thể bỏ qua bước kết nối registry nếu image đã được lưu trên node. Muốn thử quyền truy cập registry, dùng chính sách pull phù hợp và đối chiếu Events; khi cần chẩn đoán sâu, kiểm tra node chưa có cache trong phạm vi môi trường thử nghiệm.

## 4. Thực hành B — Truy cập registry riêng bằng imagePullSecret

Giả sử tổ chức có registry `registry.example.com` và một image đã được push lên `registry.example.com/training/web:1.0.0`. Các tên này là **placeholder**: trước khi chạy, hãy thay bằng registry, repository và tag/digest thật mà bạn có quyền sử dụng.

### 4.1. Tại sao cần Secret kiểu dockerconfigjson?

Kubernetes hỗ trợ Secret loại `kubernetes.io/dockerconfigjson` chứa khóa `.dockerconfigjson` theo cấu trúc Docker config, ví dụ:

```json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-cua-username:token>"
    }
  }
}
```

Đây **chỉ là minh họa định dạng**, không phải tệp credential hợp lệ để triển khai. Dữ liệu base64 chỉ là cách mã hóa, **không phải mã hóa bảo mật**. Token nên là loại chỉ có quyền pull vào repository cần thiết, phạm vi ngắn và có kế hoạch xoay vòng. Bí mật đặt trong namespace sẽ được dùng bởi các Pod trong **cùng namespace** khi được tham chiếu đúng.

Một cách tạo Secret cho bài tập là **đọc một file Docker config đã có credential hợp lệ**:

```bash
kubectl -n image-lab create secret generic regcred \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/duong-dan-an-toan/docker-config.json
```

Hãy thay đường dẫn giả bằng **đường dẫn file thực tế trên máy đang chạy `kubectl`**. File Docker config phải chứa `auths` và thông tin xác thực mà node có thể dùng. Nếu Docker dùng `credsStore`/`credHelpers`, credential có thể nằm ở hệ thống lưu mật khẩu của máy, **không được nhúng vào file config**; khi ấy sao chép trực tiếp `~/.docker/config.json` vào Secret có thể không hoạt động. Tốt nhất tạo file dành riêng cho đúng registry và tài khoản chỉ có quyền pull.

Đối với một bài thực hành Bash có Docker CLI, cách tránh đưa token trực tiếp lên command line của `kubectl` là tạo config **tạm** rồi nhập từ file:

```bash
# REGISTRY_USER và REGISTRY_TOKEN phải được cấp an toàn từ trước.
# Đừng ghi token thật vào ví dụ, history, Git hay log CI.
umask 077
REGISTRY_AUTH_DIR="$(mktemp -d)"

printf '%s' "$REGISTRY_TOKEN" | docker --config "$REGISTRY_AUTH_DIR" \
  login registry.example.com --username "$REGISTRY_USER" --password-stdin

kubectl -n image-lab create secret generic regcred \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson="$REGISTRY_AUTH_DIR/config.json"

# Chỉ xóa thư mục tạm vừa được tạo cho bài tập này
rm -f "$REGISTRY_AUTH_DIR/config.json"
rmdir "$REGISTRY_AUTH_DIR"
```

Điều kiện để cách trên hoạt động là Docker CLI có sẵn, registry cho phép đăng nhập bằng token/password, và tệp tạm tạo được chứa credential trong mục `auths`; nếu Docker được cấu hình dùng helper đặc biệt, hãy kiểm tra cách xuất credential của công cụ trước khi tạo Secret. Không in nội dung `config.json`, dữ liệu Secret mã hóa base64 hoặc token lên màn hình/CI logs. Dùng giải pháp quản lý Secret của tổ chức nếu có.

**Lưu ý về phạm vi:** Secret lưu trong Kubernetes không tự được bảo vệ khỏi mọi người có quyền đọc Secret. Cần hạn chế RBAC, bảo vệ khóa mã hóa và bật cơ chế mã hóa dữ liệu Secret ở etcd theo chính sách cụm; không commit Secret có credential vào repository, kể cả bản YAML chứa giá trị base64.

### 4.2. Kiểm tra Secret đã tồn tại mà không đọc credential

```bash
kubectl -n image-lab get secret regcred
kubectl -n image-lab get secret regcred \
  -o jsonpath='{.type}'
```

Kết quả thứ hai cần là `kubernetes.io/dockerconfigjson`. Tránh lệnh `kubectl get secret regcred -o yaml` trong log, tài liệu chia sẻ hoặc màn hình livestream vì dữ liệu có thể bị trích xuất và giải mã.

### 4.3. Gắn imagePullSecret trực tiếp vào Pod

Tạo file `private-check.yaml` và **thay địa chỉ image giả** trước khi áp dụng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-check
  namespace: image-lab
  labels:
    app: private-check
spec:
  imagePullSecrets:
    - name: regcred
  containers:
    - name: app
      image: registry.example.com/training/web:1.0.0
      imagePullPolicy: Always
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
```

`imagePullSecrets` nằm trong **`Pod.spec`**, ngang hàng với `containers`, không nằm bên trong `containers[0]`. Trong Deployment, đường dẫn tương ứng là `Deployment.spec.template.spec.imagePullSecrets`. Tên Secret phải tồn tại trong **namespace của Pod**, ở ví dụ này là `image-lab`.

Chạy và quan sát:

```bash
kubectl apply --dry-run=server -f private-check.yaml
kubectl apply -f private-check.yaml
kubectl -n image-lab get pod private-check -w
```

Lệnh `-w` liên tục theo dõi đến khi bạn dừng bằng Ctrl+C. Sau đó:

```bash
kubectl -n image-lab describe pod private-check
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.status.containerStatuses[0].imageID}'
kubectl -n image-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu Pod có `imageID` hợp lệ và Events ghi nhận pull thành công, bước tải image đã thành công. **Điều này khác với việc ứng dụng chạy khỏe:** container có thể dừng vì command, config hoặc dependency ngay sau khi image được tải. Nếu image thử nghiệm là ứng dụng chạy một lần, Pod có thể kết thúc thay vì duy trì `Running`.

### 4.4. Dùng ServiceAccount để tái sử dụng imagePullSecrets

Khi nhiều Pod trong cùng namespace cần dùng registry giống nhau, có thể gắn tham chiếu Secret vào **ServiceAccount** riêng thay vì lặp lại `imagePullSecrets` trong mọi Pod template. Lưu manifest sau thành file `registry-reader.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-reader
  namespace: image-lab
imagePullSecrets:
  - name: regcred
```

Áp dụng:

```bash
kubectl apply -f registry-reader.yaml
kubectl -n image-lab get serviceaccount registry-reader -o yaml
```

Sau đó Pod có thể sử dụng:

```yaml
spec:
  serviceAccountName: registry-reader
  containers:
    - name: app
      image: registry.example.com/training/web:1.0.0
```

Đoạn sau chỉ là **phần trích từ Pod spec**, không phải manifest đầy đủ. Admission của ServiceAccount có thể đưa `imagePullSecrets` của ServiceAccount vào **Pod mới tạo** nếu Pod chưa chỉ định danh sách riêng. Thay đổi ServiceAccount không bảo đảm cập nhật ngay các Pod đã tồn tại; khi cần áp dụng thay đổi, hãy tạo Pod mới hoặc rollout Deployment theo quy trình của tổ chức. Không cần sửa ServiceAccount `default` của toàn namespace nếu chỉ một ứng dụng cần registry riêng.

**Phân biệt quyền:** `imagePullSecrets` cung cấp credential để **kéo image**; ServiceAccount/RBAC của Pod xác định quyền đối với **Kubernetes API**. Đó là hai cơ chế khác nhau. Một số cluster managed có thể dùng danh tính node hoặc plugin cung cấp credential cho kubelet; cần kiểm tra cách cấu hình thực tế của nhà cung cấp, không suy đoán rằng quyền cloud của process trong container tự giải quyết được việc pull image trước khi container chạy.

## 5. Muốn dùng image tự build thì thực hiện thế nào?

Một quy trình thông thường gồm:

1. **Build** image từ source theo Dockerfile, quét lỗ hổng và kiểm thử.
2. **Tag** image bằng địa chỉ đầy đủ của registry đích.
3. **Push** từ máy build/CI bằng credential có quyền ghi repository.
4. **Pull trên worker node** bằng credential chỉ cần quyền đọc, hoặc cơ chế nhận dạng được cluster hỗ trợ.
5. **Triển khai** manifest với tag/digest đã xác nhận và theo dõi rollout.

Ví dụ cú pháp minh họa bằng Docker CLI; repository và đường dẫn phải là thật trước khi chạy:

```bash
# Chạy trong thư mục dự án có Dockerfile
docker build -t registry.example.com/training/web:1.0.0 .
docker login registry.example.com
docker push registry.example.com/training/web:1.0.0
```

Không nên dùng cùng một token toàn quyền push/delete cho cả CI và runtime cluster. Image chạy trong Pod được lấy trên **node**; việc `docker pull` thành công ở laptop chỉ kiểm chứng quyền và kết nối từ laptop.

### Khi nào có thể dùng image local thay cho registry?

Ở cluster thử nghiệm, một số công cụ cho phép nạp image trực tiếp từ máy phát triển vào node, chẳng hạn:

```bash
# Ví dụ chỉ khi đang dùng công cụ tương ứng
kind load docker-image local-web:0.1 --name <ten-cluster-kind>
minikube image load local-web:0.1
```

Sau khi nạp image, Pod có thể dùng `image: local-web:0.1` cùng `imagePullPolicy: IfNotPresent` để dùng cache trên node. Các lệnh này **không kiểm tra** đường mạng tới registry hay credential pull; Pod vẫn có thể lỗi nếu lên node khác chưa có image, hoặc `imagePullPolicy: Always` buộc runtime tra registry không chứa image local. Đối với kịch bản đánh giá registry, hãy dùng một registry thật.

## 6. Chọn imagePullPolicy và quản lý cache đúng mục đích

| `imagePullPolicy` | Hành vi cơ bản | Khi nên dùng/cần lưu ý |
| --- | --- | --- |
| `Always` | Mỗi lần khởi chạy container, kubelet yêu cầu runtime kiểm tra tham chiếu image; layer đã có theo digest có thể được tái sử dụng | Hữu ích khi tag có thể thay đổi hoặc cần buộc kiểm tra registry; không loại trừ lỗi mạng/auth |
| `IfNotPresent` | Chỉ pull khi image phù hợp chưa có trên node | Giảm thao tác registry khi cache có sẵn; có thể che giấu lỗi auth hoặc sự khác nhau giữa các node |
| `Never` | Không pull từ registry; chỉ dùng image có sẵn trên node | Hữu ích cho lab offline đã nạp image; thiếu image sẽ dẫn đến lỗi khởi chạy |

Nếu không khai báo `imagePullPolicy`, Kubernetes thường mặc định `Always` khi tag là `latest` hoặc không chỉ định tag, và `IfNotPresent` với tag khác `latest` hoặc image theo digest. Giá trị mặc định được áp dụng **khi đối tượng được tạo**; việc đổi tag về sau không đảm bảo tự thay đổi `imagePullPolicy` đã được thiết lập.

**Khuyến nghị cho workload có yêu cầu tái lập:** tham chiếu image đã kiểm chứng bằng digest, ví dụ `registry.example.com/training/web@sha256:<digest-thuc>`. Tag giúp con người hiểu phiên bản, nhưng không bảo đảm nội dung bất biến nếu registry cho phép ghi đè tag. Hãy cập nhật digest qua pipeline triển khai có kiểm soát thay vì ghi đè ngầm cùng một tag; theo dõi nguồn gốc image và kết quả quét lỗ hổng.

**Đừng nhầm ba lớp trạng thái:**

- `Pod.status.phase` có thể là `Pending` khi image chưa pull xong.
- Cột `STATUS` của `kubectl get pods` có thể hiển thị lý do cụ thể như `ErrImagePull` hoặc `ImagePullBackOff`.
- `Deployment.status` ghi số replica ready/available; Deployment tồn tại hoặc lệnh apply thành công chưa đủ chứng minh image đã tải và ứng dụng có thể phục vụ lưu lượng.

## 7. Chẩn đoán lỗi không tải được image

Đi từ **Pod Events** và image reference trước, sau đó mới kiểm tra registry, node và cấu hình bảo mật. Đừng lặp lại việc tạo Secret hoặc tăng replica khi chưa biết loại lỗi.

### 7.1. Lệnh điều tra cơ bản

```bash
kubectl -n image-lab get pods -o wide
kubectl -n image-lab describe pod private-check
kubectl -n image-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.spec.containers[*].image}'
kubectl -n image-lab get pod private-check \
  -o jsonpath='{.spec.imagePullSecrets[*].name}'
```

Các lệnh trên giúp biết Pod được gán node nào, đang cố pull image nào và có tham chiếu `regcred` hay không. **Không cần đọc giá trị token** để xác định phần lớn lỗi thường gặp.

| Triệu chứng/Events | Nguyên nhân khả dĩ | Bước xác minh và hướng xử lý |
| --- | --- | --- |
| `ErrImagePull` rồi `ImagePullBackOff` | Lỗi pull ban đầu; kubelet áp dụng backoff khi thử lại | Đọc chi tiết `Events` để biết lỗi gốc; sửa lỗi rồi theo dõi lần retry |
| `unauthorized`, HTTP 401 | Thiếu/sai credential, token hết hạn hoặc cấu hình auth không khớp | Kiểm tra Secret đúng loại, cùng namespace, registry host, token còn hiệu lực |
| `denied`, `forbidden`, HTTP 403 | Danh tính có thể hợp lệ nhưng không có quyền repository | Kiểm tra quyền pull/read, chính sách tổ chức và account/repository |
| `manifest unknown`, `not found`, HTTP 404 | Sai repository, tag/digest; một số registry ẩn tài nguyên thiếu quyền | So image reference với artifact thực tế trong registry, xác nhận quyền |
| `FailedToRetrieveImagePullSecret` | Không tìm thấy/không truy cập được Secret tham chiếu | Kiểm tra tên, namespace, Pod spec và ServiceAccount đã được admission xử lý |
| `x509: certificate signed by unknown authority` | Node/runtime không tin cậy chứng chỉ TLS của registry | Cấu hình CA đáng tin cậy theo hướng dẫn runtime/node, hoặc sửa chain chứng chỉ |
| `no such host`, DNS lookup failed | Node không phân giải được tên registry | Kiểm tra DNS từ mạng node, CoreDNS nếu luồng liên quan, DNS upstream |
| `i/o timeout`, `connection refused` | Registry không tới được từ node, proxy/firewall/NAT/egress sai | Kiểm tra route và HTTPS từ mạng worker node, không chỉ từ laptop |
| HTTP 429 / rate limit | Registry giới hạn số lượt pull | Kiểm tra chính sách rate limit, credential phù hợp, cache/mirror và tần suất rollout |
| `no matching manifest for linux/arm64` (hoặc kiến trúc khác) | Image thiếu biến thể cho kiến trúc node | Kiểm tra architecture của node và manifest list đa nền tảng |
| `ErrImageNeverPull` | Chính sách `Never` nhưng node không có image | Nạp đúng image vào node hoặc đổi chính sách pull/địa chỉ image |
| Image pull xong nhưng `CrashLoopBackOff` | Lỗi tiến trình/container sau khi pull, không phải lỗi registry | Kiểm tra `kubectl logs`, entrypoint, config, probe, resource limits |
| `ImagePolicyWebhook`/admission denied | Chính sách bảo mật chặn image/tag/signature/registry | Xem lỗi admission, dùng image phù hợp với chính sách đã phê duyệt |

Để xem kiến trúc của node, có thể dùng:

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,ARCH:.status.nodeInfo.architecture,OS:.status.nodeInfo.operatingSystem,CRI:.status.nodeInfo.containerRuntimeVersion
```

### 7.2. Ba ca lỗi điển hình

**Ca A — Secret tồn tại nhưng không pull được:** Pod ở namespace `image-lab` tham chiếu `regcred`, nhưng Secret chỉ tồn tại ở namespace `default`. Việc `kubectl get secret regcred` không chỉ rõ `-n` có thể gây hiểu nhầm. Hãy kiểm tra `kubectl -n image-lab get secret regcred`, rồi tạo credential đúng namespace theo quy trình đã phê duyệt.

**Ca B — Một node chạy được, node khác báo 401:** Pod trên node thứ nhất dùng image đã có trong cache với `IfNotPresent`, trong khi Pod trên node thứ hai phải truy cập registry và thất bại. Hãy kiểm tra `imagePullPolicy`, Events theo từng Pod/node và quyền registry thực tế. Việc một Pod `Running` không chứng minh cấu hình pull chung đã đúng.

**Ca C — Kéo image thành công nhưng Service chưa có endpoint Ready:** Đây là lỗi ở giai đoạn **sau image pull**: có thể sai lệnh khởi động, container crash hoặc readiness probe thất bại. Kiểm tra `kubectl describe pod`, `kubectl logs` và nhãn/selector Service trước khi thay credential registry.

## 8. Nguyên tắc an toàn khi vận hành registry

1. **Giảm quyền và phạm vi bí mật:** dùng token chỉ có quyền pull cho runtime, giới hạn repository và thời hạn; token CI có quyền push nên lưu riêng.
2. **Bảo vệ credential trong toàn bộ vòng đời:** nhập qua Secret manager hoặc file tạm kiểm soát truy cập; không đưa vào manifest nguồn, command history, ảnh chụp/log hoặc file Docker config được chia sẻ. Cấu hình mã hóa dữ liệu Secret trong etcd và kiểm soát RBAC theo chính sách tổ chức.
3. **Dùng HTTPS và certificate hợp lệ:** sửa CA/trust ở mức registry và node khi dùng CA nội bộ. Tránh tắt xác thực TLS hoặc cấu hình insecure registry chỉ để vượt qua lỗi `x509`.
4. **Giới hạn registry được phép dùng:** phối hợp admission policy, kiểm tra vulnerability, nguồn gốc image và chữ ký khi nền tảng hỗ trợ; có quy trình cập nhật phiên bản.
5. **Tái lập triển khai:** ghim digest hoặc quản lý tag bất biến; lưu record image digest, kết quả CI và phiên bản manifest cho từng lần phát hành.
6. **Kiểm tra khả năng pull trên các node:** cân nhắc khác biệt kiến trúc CPU, cache, egress, DNS, proxy và CA trust theo node pool; đừng chỉ xác minh trên laptop.
7. **Theo dõi tín hiệu vận hành:** cảnh báo số Pod `ImagePullBackOff`, lỗi registry, thời gian pull tăng, rate limit và token sắp hết hạn; kiểm tra tác động trước khi xoay vòng credential.

### 8.1. Xoay vòng imagePullSecret

Một quy trình có thể kiểm soát gồm: tạo credential mới ở registry với quyền tối thiểu; tạo Secret tên mới như `regcred-v2` trong đúng namespace; cập nhật `imagePullSecrets` trên **Pod template** của Deployment hoặc ServiceAccount áp dụng cho Pod mới; triển khai lại Pod theo rolling update; kiểm tra pull từ node phù hợp; sau đó thu hồi token cũ và xóa Secret cũ khi đã chắc chắn không còn được sử dụng.

Đối với một Pod độc lập, nhiều phần của `spec` là bất biến; cách thực tế thường là **tạo lại Pod** với Secret mới. Với Deployment, cập nhật `spec.template` tạo thay đổi Pod template và cho phép rollout có kiểm soát. Nếu chỉ đổi nội dung Secret cũ, các container đang chạy sẽ không tự pull lại image; cần đánh giá thời điểm khởi chạy Pod mới và kế hoạch chuyển đổi.

Trong thực hành không có phụ thuộc lâu dài, có thể xóa các đối tượng thử nghiệm sau khi xác minh:

```bash
kubectl -n image-lab delete pod private-check --ignore-not-found
kubectl -n image-lab delete deployment public-web --ignore-not-found
kubectl -n image-lab delete serviceaccount registry-reader --ignore-not-found
kubectl -n image-lab delete secret regcred --ignore-not-found
```

Chỉ xóa namespace `image-lab` nếu bạn **đã tạo riêng** nó cho bài tập, đã kiểm tra không chứa tài nguyên của người khác và không còn dữ liệu cần giữ:

```bash
kubectl delete namespace image-lab
```

## 9. Bài tập tự kiểm tra

1. Vì sao chạy `docker login` thành công trên laptop không bảo đảm Pod trong cluster kéo được image riêng tư?
2. `imagePullSecrets` phải được khai báo ở vị trí nào của Pod, và Secret phải nằm ở namespace nào?
3. Vì sao tag `stable-alpine` với `imagePullPolicy: IfNotPresent` có thể tạo ra kết quả không đồng nhất giữa hai node?
4. Một Pod báo `ImagePullBackOff` và Events ghi `x509: certificate signed by unknown authority`. Nên sửa ở lớp nào? Có nên tắt xác minh TLS không?
5. Khi nào cần tạo ServiceAccount có `imagePullSecrets` thay vì lặp lại cấu hình trong mỗi Pod?
6. Nếu `imageID` đã xuất hiện nhưng Pod liên tục `CrashLoopBackOff`, bước điều tra tiếp theo là gì?
7. Giải thích khác nhau giữa credential dùng để `docker push` ở CI và credential dùng để kéo image trên worker node.

**Gợi ý đáp án:** (1) Node dùng runtime, network và credential riêng. (2) Trong `Pod.spec` hoặc `Deployment.spec.template.spec`, tham chiếu Secret **cùng namespace**. (3) Cache khác nhau có thể khiến một node dùng image cũ trong khi node khác phải pull mới. (4) Kiểm tra chuỗi chứng chỉ và CA trust của registry/node, không tắt TLS. (5) Khi nhiều workload cùng dùng một cơ chế pull và cần quản lý tập trung với phạm vi hợp lý. (6) Kiểm tra logs, command, config, tài nguyên và probe vì image đã tải. (7) CI cần quyền ghi để phát hành artifact, runtime chỉ cần đọc để chạy.

**Chuỗi cần ghi nhớ:** **Manifest → Pod được gán node → kubelet/CRI kiểm tra image → xác thực và truy cập registry → tải hoặc dùng cache → khởi chạy container → cập nhật trạng thái Pod.** Luôn xác minh từng chặng bằng Pod spec, Events, `imageID` và điều kiện Ready để biết lỗi thuộc **registry**, **scheduling**, **runtime** hay **ứng dụng**.
