# Cấu hình image, tag, digest và chính sách tải image

Trong Kubernetes, **container image** là đầu vào để kubelet và container runtime tạo container bên trong Pod. Một Deployment có thể đã được API server chấp nhận nhưng vẫn không chạy được vì image sai tên, tag không tồn tại, thiếu quyền truy cập registry, image không hỗ trợ kiến trúc CPU của node hoặc cấu hình tải image không phù hợp. Ngược lại, một tag được cập nhật ở registry không nhất thiết khiến các Pod đang chạy được thay bằng phiên bản mới.

Bài học thuộc chương **Pod và container**, giúp bạn vận hành workload trên Kubernetes theo nguyên tắc trạng thái mong muốn: khai báo image rõ ràng, triển khai và cập nhật có kiểm soát, quan sát image thực tế, đồng thời xử lý sự cố tải image an toàn. Các kỹ năng này kết nối trực tiếp với Deployment, scheduling, RBAC, networking, registry, CI/CD và bảo mật chuỗi cung ứng phần mềm.

Sau bài học, bạn sẽ có thể:

- Phân biệt **image repository**, **tag** và **digest**, đọc đúng định dạng image reference.
- Giải thích ba giá trị `imagePullPolicy` là `Always`, `IfNotPresent` và `Never`, bao gồm quy tắc mặc định và cơ chế cache.
- Dùng digest để khóa chính xác nội dung image, hiểu ý nghĩa của manifest list/image index trên cluster đa kiến trúc.
- Khai báo image trong Pod/Deployment, cập nhật image, theo dõi rollout và truy vết image đang chạy.
- Cấu hình truy cập registry riêng bằng `imagePullSecrets` hoặc cơ chế cấp credential phù hợp với bản phân phối.
- Phân biệt `ErrImagePull`, `ImagePullBackOff`, `InvalidImageName` với lỗi khởi chạy ứng dụng sau khi image đã được tải.

## 1. Container image tham gia vào vòng đời Pod như thế nào?

Người vận hành khai báo image trong `spec.containers[].image` (hoặc `initContainers[].image`). API server ghi nhận PodSpec; scheduler chọn node; kubelet trên node yêu cầu **container runtime** thông qua CRI bảo đảm image sẵn có rồi mới tạo container. Runtime có thể phải giao tiếp với registry, giải quyết tag/digest và sử dụng lớp dữ liệu đã cache trên node.

~~~mermaid
flowchart TD
    USER["Manifest / GitOps / kubectl"] --> API["kube-apiserver lưu PodSpec"]
    API --> SCHED["kube-scheduler gán Pod vào node"]
    SCHED --> K["kubelet trên node"]
    K --> POLICY{"imagePullPolicy"}
    POLICY -->|"Always"| RESOLVE["Kiểm tra/resolve image qua registry"]
    POLICY -->|"IfNotPresent"| CACHE{"Image phù hợp có trong node cache?"}
    POLICY -->|"Never"| LOCAL{"Image đã có trên node?"}
    CACHE -->|"Chưa có"| RESOLVE
    CACHE -->|"Đã có"| CRI["Container runtime tạo container"]
    LOCAL -->|"Có"| CRI
    LOCAL -->|"Không"| FAIL["Không thể bắt đầu container"]
    RESOLVE -->|"Có quyền, image và platform hợp lệ"| CRI
    RESOLVE -->|"Không"| FAIL
    CRI --> RUN["Container chạy, probes và Pod status được cập nhật"]
~~~

Sơ đồ tóm lược logic, không mô tả mọi thao tác nội bộ runtime. Kubelet không trực tiếp chạy `docker pull`; nó gọi runtime CRI đang được cấu hình, thường là containerd hoặc CRI-O. Một node có thể tải image thành công trong khi node khác không tải được do cấu hình registry, credential, mạng, kiến trúc hoặc cache khác nhau.

**Phân biệt ba trạng thái:** (1) Pod đã được tạo trong API; (2) image đã có thể dùng trên node; (3) container đã chạy và sẵn sàng nhận traffic. Hoàn thành bước trước không bảo đảm bước sau thành công. Một Pod `Running` cũng chưa chắc `Ready` nếu readiness probe thất bại.

## 2. Cấu trúc tên image: registry, repository, tag và digest

Image reference có thể xuất hiện dưới những dạng sau:

~~~text
nginx
nginx:stable-alpine
docker.io/library/nginx:stable-alpine
registry.example.com/team/checkout-api:2.4.1
registry.example.com/team/checkout-api@sha256:<MANIFEST_DIGEST>
registry.example.com/team/checkout-api:2.4.1@sha256:<MANIFEST_DIGEST>
~~~

Trong ví dụ, `<MANIFEST_DIGEST>` là **placeholder** cần thay bằng digest thật do registry cung cấp; không thể sao chép nguyên văn vào một manifest chạy được.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Registry** | `registry.example.com` | Máy chủ/lược đồ registry chứa image, có thể yêu cầu xác thực |
| **Repository** | `team/checkout-api` | Đường dẫn logic xác định image trong registry |
| **Tag** | `2.4.1` hoặc `stable-alpine` | Tên tham chiếu dễ đọc, thường đại diện một bản phát hành hoặc kênh |
| **Digest** | `sha256:<MANIFEST_DIGEST>` | Mã băm nội dung của một manifest/image index; định danh nội dung theo dữ liệu registry |
| **Image reference đầy đủ** | `registry.example.com/team/checkout-api:2.4.1` | Giá trị dùng trong `containers[].image` |

Với những tên ngắn như `nginx`, các runtime thông dụng có thể áp dụng registry và namespace mặc định theo quy tắc phân giải của chúng, thường dẫn tới Docker Hub `docker.io/library/nginx`. Với CI/CD và production, nên ghi **registry đầy đủ** để giảm nhầm lẫn về nguồn image.

### 2.1. Tag có thể thay đổi nội dung

Một **tag** là con trỏ có tên tới một manifest trong registry. Tùy chính sách registry, tag có thể được gán lại để trỏ tới nội dung mới.

~~~text
Ngày 1:
  checkout-api:2.4.1 --> sha256:AAA...

Ngày 2, nếu registry cho phép ghi đè tag:
  checkout-api:2.4.1 --> sha256:BBB...
~~~

Điều này dẫn tới các rủi ro:

- Hai node cùng pull `:2.4.1` ở hai thời điểm có thể nhận **hai nội dung khác nhau**.
- Pod cũ vẫn đang chạy image đã tạo container từ lần pull trước; registry đổi tag không làm container ấy tự cập nhật.
- Một node có image với tag đó trong cache và `IfNotPresent` có thể tiếp tục dùng bản đã cache trong khi node mới kéo bản khác.
- Điều tra sự cố chỉ từ `Pod.spec.containers[].image` có thể không phân biệt được hai bản nội dung, vì PodSpec vẫn ghi cùng một tag.

Các tag như `latest`, `stable`, `prod` hoặc `1.0` **không tự bảo đảm** bất biến. Tag có số phiên bản cũng có thể bị ghi đè nếu registry không bật quy tắc immutable tag.

### 2.2. Digest xác định nội dung, nhưng cần hiểu đúng đối tượng được băm

Digest dạng `sha256:...` thường tham chiếu đến **OCI image manifest**, **Docker image manifest** hoặc **image index/manifest list** theo dữ liệu mà registry trả về. Nội dung manifest xác định config và các image layers (trực tiếp hoặc qua manifest con nếu là image index). Vì vậy dùng digest giúp khóa một artifact cụ thể.

Ví dụ với một digest **đã xác minh**:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/checkout-api@sha256:<MANIFEST_DIGEST>
    imagePullPolicy: IfNotPresent
~~~

Digest phải có đúng giá trị hex thực tế, đúng manifest và đúng registry/repository. Việc đặt `sha256:<MANIFEST_DIGEST>` chỉ minh họa cách viết.

**Digest giúp tính lặp lại, nhưng không tự bảo đảm image an toàn.** Một image độc hại cũng có thể được tham chiếu bằng digest. Production cần kết hợp nguồn registry được tin cậy, quyền publish, scan lỗ hổng, SBOM, chữ ký/provenance và policy xác thực phù hợp.

### 2.3. Có thể ghi cả tag và digest

Cú pháp tham chiếu có thể chứa đồng thời:

~~~yaml
image: registry.example.com/team/checkout-api:2.4.1@sha256:<MANIFEST_DIGEST>
~~~

Khi cả tag và digest cùng xuất hiện, **digest xác định nội dung cần pull**; tag giúp con người nhận biết ý định phiên bản nhưng không quyết định nội dung tải về. Tag hiển thị không thay thế việc kiểm tra digest chính xác.

Nếu registry đã thay tag sang nội dung khác, tham chiếu có digest vẫn hướng tới digest cũ. Tuy nhiên, nó chỉ còn pull được nếu artifact vẫn được registry lưu và người dùng/node có quyền truy cập; **pin digest không ngăn registry xóa artifact** theo retention policy.

### 2.4. Image đa kiến trúc (multi-architecture)

Cluster có thể gồm node `amd64` và `arm64`. Registry thường phát hành **image index/manifest list** trỏ tới manifest tương ứng cho từng hệ điều hành và kiến trúc.

~~~mermaid
flowchart TD
    IDX["Image index digest: sha256:INDEX..."] --> A["linux/amd64 manifest"]
    IDX --> B["linux/arm64 manifest"]
    A --> L1["Config + layers amd64"]
    B --> L2["Config + layers arm64"]
~~~

Pin digest **image index** có thể vẫn cho phép runtime chọn manifest theo platform của node. Pin digest **manifest đơn kiến trúc** trên node không hỗ trợ platform đó có thể thất bại khi pull hoặc chạy (ví dụ `exec format error`). Khi đưa image vào sản xuất:

1. Xác nhận các platform được công bố trong registry.
2. Kiểm tra `kubernetes.io/arch` và `kubernetes.io/os` của node.
3. Kiểm thử Pod trên đúng nhóm node đích.
4. Dùng `nodeSelector`/affinity nếu workload chỉ hỗ trợ một kiến trúc.

Ví dụ:

~~~bash
kubectl get nodes -L kubernetes.io/arch -L kubernetes.io/os
~~~

## 3. imagePullPolicy: Always, IfNotPresent và Never

Trường `imagePullPolicy` nằm trong cấu hình **từng container**, không nằm ở metadata Pod hay Deployment:

~~~yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/checkout-api:2.4.1
      imagePullPolicy: IfNotPresent
~~~

| Giá trị | Cách kubelet/runtime xử lý khi cần bắt đầu container | Khi nào cân nhắc? | Rủi ro cần nhớ |
| --- | --- | --- | --- |
| **Always** | Mỗi lần khởi chạy container, kubelet yêu cầu resolve image qua registry; dữ liệu image đã có với digest phù hợp có thể được tái sử dụng từ cache | Muốn luôn resolve tag ở registry; môi trường yêu cầu kiểm tra quyền pull | Phụ thuộc registry/network/auth để resolve; **không đồng nghĩa tải lại mọi byte** |
| **IfNotPresent** | Chỉ pull nếu image phù hợp chưa tồn tại trong cache của node | Workload có tag phiên bản ổn định hoặc digest; giảm lượt kết nối registry | Với tag có thể thay đổi, cache tại các node có thể không cùng nội dung |
| **Never** | Không pull từ registry; chỉ dùng image đã có trên node | Air-gapped lab hoặc kiểm thử image đã preload, khi quản lý image trên node chặt chẽ | Pod thất bại nếu node được chọn không có image; khó mở rộng sang node mới |

### 3.1. `Always` không có nghĩa “luôn tải lại toàn bộ”

Ở chế độ `Always`, kubelet kiểm tra registry để xác định nội dung image được tham chiếu. Nếu runtime đã có các lớp tương ứng với digest mà registry trả về, dữ liệu đã cache thường được dùng lại. Vì vậy:

- Không kết luận registry “không được hỏi” chỉ vì không thấy tải image nhiều megabyte.
- Registry hoặc credential gặp sự cố có thể ảnh hưởng lần khởi chạy container mới dù node đã có layer cache.
- `Always` **không cập nhật container đang chạy** ngay khi tag thay đổi; cần tạo lại container/Pod theo một thay đổi vận hành phù hợp.

### 3.2. `IfNotPresent` và tính nhất quán giữa các node

Với `IfNotPresent` và tag có thể thay đổi:

~~~text
Node A đã cache team/api:prod   -> digest D1
Registry đổi tag :prod          -> digest D2
Node B chưa cache và cần Pod    -> pull digest D2
Node A khởi chạy Pod mới        -> có thể dùng cached digest D1
~~~

Kết quả là những Pod có cùng `spec.containers[].image` nhưng chạy hai bản nội dung khác nhau. **Giải pháp tin cậy nhất cho deployment có thể tái lập là dùng digest đã xác minh**, thay vì chỉ chuyển sang `Always`.

### 3.3. `Never` chỉ phù hợp khi quản lý image node chủ động

`Never` yêu cầu image có sẵn trong image store của đúng container runtime trên **node được schedule**. Image tồn tại trên laptop quản trị, trong Docker Engine khác hoặc trên node khác không có nghĩa kubelet nhìn thấy.

Nếu node không có image, trạng thái có thể báo lỗi như `ErrImageNeverPull`. Để dùng `Never` trên cluster nhiều node phải bảo đảm các node có thể nhận Pod đều đã được preload đúng image reference/nội dung, hoặc buộc scheduling vào nhóm node đã chuẩn bị.

Không nên dùng `Never` chỉ để né lỗi mạng hoặc quyền registry trong production: giải pháp đó làm rollout và khôi phục trên node mới kém tin cậy.

## 4. Quy tắc mặc định của imagePullPolicy và những bẫy khi sửa image

Khi người dùng **không khai báo** `imagePullPolicy`, Kubernetes xác định giá trị mặc định tại thời điểm tạo đối tượng:

| Image được khai báo khi tạo | `imagePullPolicy` mặc định |
| --- | --- |
| Không có tag (ví dụ `nginx`) | `Always` |
| Tag `:latest` (ví dụ `nginx:latest`) | `Always` |
| Tag khác `latest` (ví dụ `nginx:1.27` hoặc `nginx:stable-alpine`) | `IfNotPresent` |
| Tham chiếu digest `@sha256:...` | `IfNotPresent` |

Đây là quy tắc mặc định phổ biến của Kubernetes; admission policy hoặc cấu hình cấp cluster có thể điều chỉnh hành vi thực tế. Một số cluster bật admission controller **AlwaysPullImages** nhằm bắt buộc policy `Always` để kiểm soát truy cập image tốt hơn khi chia sẻ cache giữa người dùng.

### 4.1. Giá trị mặc định được đặt khi tạo, không tự đổi theo tag mới

Điểm này rất dễ gây lỗi trong quá trình cập nhật:

1. Bạn tạo Deployment với `image: nginx:1.27` nhưng không ghi `imagePullPolicy`. Container trong Pod template nhận mặc định `IfNotPresent`.
2. Bạn sửa image thành `nginx:latest`. Kubernetes **không tự chuyển** policy đã được mặc định hóa sang `Always` chỉ vì image đổi thành `:latest`.
3. Kết quả: Pod mới có thể tiếp tục dùng `IfNotPresent` nếu không cập nhật rõ policy.

Tình huống ngược lại cũng có thể xảy ra: tạo với `:latest` rồi chuyển sang tag phiên bản cụ thể nhưng policy vẫn là `Always`.

**Thực hành tốt:** ghi `imagePullPolicy` tường minh trong các manifest có yêu cầu vận hành rõ ràng, nhất là khi chuyển giữa tag và digest hoặc khi sử dụng template/Helm chart có nhiều giá trị khác nhau. Đừng suy đoán policy chỉ từ image hiện tại; hãy đọc trường thực tế:

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> \
  -o jsonpath='{.spec.template.spec.containers[*].imagePullPolicy}{"\n"}'
~~~

### 4.2. Tag được cập nhật ở registry không tạo rollout mới

Deployment controller theo dõi thay đổi **Pod template** và các trường cấu hình của Deployment, không theo dõi trực tiếp việc một tag trong registry trỏ tới manifest mới.

Ví dụ hai lần build/push đều dùng `checkout-api:prod`:

~~~text
CI push lần 1: checkout-api:prod -> digest A
Deployment Pod template: image=checkout-api:prod

CI push lần 2: checkout-api:prod -> digest B
Deployment Pod template vẫn không đổi
=> Deployment không tự rolling update vì registry vừa đổi tag
~~~

Một số Pod tái khởi chạy sau đó có thể dùng A hoặc B tùy policy/cache. Để triển khai có thể truy vết, CI/CD nên tạo **thay đổi manifest rõ ràng**, chẳng hạn cập nhật digest từ A sang B trong Pod template rồi để Deployment rollout.

~~~yaml
# Trước
image: registry.example.com/team/checkout-api@sha256:<DIGEST_A>
# Sau
image: registry.example.com/team/checkout-api@sha256:<DIGEST_B>
~~~

Hai dòng trên là ví dụ trạng thái trước/sau, **không** phải hai khóa `image` đồng thời trong một container.

## 5. Lấy và xác minh digest đúng cách

Digest tham chiếu trong `image: ...@sha256:...` nên lấy từ **registry đã xác minh** ở thời điểm phát hành artifact. Có thể lấy qua hệ thống CI/CD, công cụ registry hoặc CLI phù hợp.

Ví dụ trên máy có `crane` (một công cụ registry CLI; không phải lệnh có sẵn mặc định của Kubernetes):

~~~bash
crane digest docker.io/library/nginx:stable-alpine
~~~

Đầu ra có thể là một chuỗi `sha256:...`. Nếu dùng Docker Buildx trên máy đã cài Docker/Buildx:

~~~bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
~~~

Kiểm tra digest của index hoặc manifest cùng danh sách platform hỗ trợ. **Digest có thể thay đổi theo lần publish và theo loại manifest được chọn**; không sao chép một digest ngẫu nhiên trên Internet vào production.

### 5.1. Image ID của Pod có phải manifest digest để pin?

Quan sát image từ Kubernetes:

~~~bash
kubectl -n <NAMESPACE> get pods -o custom-columns='NAME:.metadata.name,REQUESTED_IMAGE:.spec.containers[*].image,RUNTIME_IMAGE_ID:.status.containerStatuses[*].imageID'
~~~

`status.containerStatuses[].imageID` cho biết định danh image mà runtime báo. Tùy runtime, nó có thể ở dạng `docker-pullable://...@sha256:...`, `containerd://sha256:...` hoặc dạng khác, **không bảo đảm luôn là manifest digest thích hợp để đặt sau `@sha256:`**. Có runtime báo digest của image config hoặc giá trị nội bộ.

Vì vậy:

- Dùng `imageID` để **điều tra và so sánh** image thực tế giữa Pod.
- Lấy **manifest/index digest có thể pull được** từ registry hoặc metadata artifact được CI/CD xuất bản để **pin** manifest.
- Nếu dùng registry mirror/proxy hoặc kiến trúc đa nền tảng, kiểm tra image reference thực tế mà các node sử dụng.

### 5.2. Ghi nhận artifact trong pipeline

Một thông tin bàn giao có thể gồm:

~~~yaml
release:
  application: checkout-api
  sourceCommit: "<commit-id>"
  imageRepository: "registry.example.com/team/checkout-api"
  imageTag: "2.4.1"
  imageDigest: "sha256:<VERIFIED_MANIFEST_OR_INDEX_DIGEST>"
  platforms:
    - linux/amd64
    - linux/arm64
  verification:
    registryAccess: passed
    signaturePolicy: passed
    vulnerabilityScan: passed
~~~

Đây là **ví dụ bản ghi phát hành**, không phải manifest Kubernetes và không mang kết quả kiểm tra thật. Nó giúp CI/CD, security và DevOps truy vết từ commit sang image digest và Deployment đang chạy.

## 6. Khai báo image trong Pod, Deployment và init container

### 6.1. Pod đơn giản

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-single
  namespace: image-lab
  labels:
    app: image-demo
spec:
  containers:
    - name: web
      image: docker.io/library/nginx:stable-alpine
      imagePullPolicy: IfNotPresent
      ports:
        - containerPort: 80
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
~~~

PodSpec chứa **từng container** và image riêng. Khi Pod có nhiều container hoặc init container, chính sách pull của từng container cũng được đặt riêng, ví dụ:

~~~yaml
spec:
  initContainers:
    - name: prepare-data
      image: registry.example.com/team/prepare-data:1.3.0
      imagePullPolicy: IfNotPresent
      command: ["sh", "-c", "echo ready"]
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:<MANIFEST_DIGEST>
      imagePullPolicy: IfNotPresent
~~~

Phần trên chỉ minh họa `spec`; không phải manifest Pod đầy đủ. Nếu image của init container pull thất bại, Pod có thể chưa đi đến bước chạy container ứng dụng.

### 6.2. Deployment và đường cập nhật đúng

Một Deployment phù hợp hơn Pod độc lập khi muốn quản lý số replica và rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: image-lab
  labels:
    app: image-demo
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: image-demo
  template:
    metadata:
      labels:
        app: image-demo
    spec:
      containers:
        - name: web
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
~~~

`Deployment.spec.template.spec.containers` chính là nơi khai báo image của các Pod do Deployment tạo. Khi thay image digest trong Pod template, Deployment controller tạo/điều chỉnh ReplicaSet, ReplicaSet controller tạo Pod mới; scheduler chọn node, kubelet/runtime tải image và readiness quyết định Pod đã sẵn sàng.

**Không nên sửa trực tiếp image trong Pod do Deployment quản lý** để triển khai phiên bản mới. Khi Pod bị thay thế, controller sẽ tạo Pod từ template của Deployment/ReplicaSet; sửa trực tiếp Pod không duy trì thay đổi theo desired state.

## 7. Registry riêng và imagePullSecrets

Với image thuộc private registry, node cần có cách xác thực hợp lệ để tải image. Kubernetes có cơ chế **`imagePullSecrets`**: tham chiếu một Secret dạng Docker registry credentials tại namespace của Pod.

### 7.1. Ba điểm phải đúng

1. **Endpoint và DNS/network:** node/container runtime phải kết nối được đến registry, đi qua proxy/firewall/CA nếu có.
2. **Credential hợp lệ:** tài khoản/token có quyền đọc đúng repository; token còn hiệu lực và đúng registry host.
3. **Secret nằm đúng namespace:** `imagePullSecrets` của Pod chỉ tham chiếu Secret ở **cùng namespace**. Secret ở namespace khác không được dùng trực tiếp.

Ví dụ Pod dùng Secret đã được tạo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api
  namespace: team-a
spec:
  imagePullSecrets:
    - name: registry-pull-credentials
  containers:
    - name: app
      image: registry.example.com/team/private-api@sha256:<MANIFEST_DIGEST>
      imagePullPolicy: IfNotPresent
~~~

Trong hệ thống có nhiều workload dùng chung registry, cũng có thể đặt `imagePullSecrets` trên **ServiceAccount** để Pod dùng ServiceAccount đó nhận cấu hình phù hợp khi được tạo. Cần kiểm tra kết quả Pod thực tế, vì thay đổi ServiceAccount không nhất thiết cập nhật ngay những Pod đã tồn tại.

### 7.2. Tạo Secret từ credential file

Nếu bạn đã có file Docker config JSON chứa credential đọc image, có thể tạo Secret trong namespace đích:

~~~bash
kubectl -n team-a create secret generic registry-pull-credentials \
  --from-file=.dockerconfigjson=/secure/path/config.json \
  --type=kubernetes.io/dockerconfigjson
~~~

**Không đặt token thật vào bài học, Git repository hoặc log CI.** File `config.json` phải có cấu trúc Docker credential hợp lệ, được tạo/phân phối qua secret manager hoặc cơ chế được tổ chức phê duyệt. Secret Kubernetes thông thường lưu trường `data` dưới dạng base64; base64 **không phải mã hóa bảo mật**. Giới hạn quyền RBAC đọc Secret, bật encryption at rest phù hợp và luân chuyển token theo chính sách.

Nếu dùng lệnh `kubectl create secret docker-registry ... --docker-password=...`, mật khẩu truyền trong tham số dòng lệnh có thể lộ qua lịch sử shell hoặc thông tin tiến trình. Hãy ưu tiên quy trình secret management hạn chế phơi lộ credential.

### 7.3. Registry credentials không phải ServiceAccount token

ServiceAccount thường dùng để xác thực với **Kubernetes API**, còn `imagePullSecrets` chứa credential cho **container image registry**. Hai loại quyền này khác nhau:

- Pod có quyền gọi Kubernetes API không có nghĩa runtime tự có quyền pull image private.
- Node có sẵn image cache không chứng minh credential kéo image của Pod đã đúng.
- Một số môi trường managed dùng **node identity**, **credential provider plugin** hoặc tích hợp registry riêng thay vì/ngoài `imagePullSecrets`; phải làm theo hướng dẫn của bản phân phối và nhà cung cấp.
- RBAC Kubernetes kiểm soát ai được tạo/sửa/đọc Secret và Pod; quyền đọc repository do registry/cloud IAM quyết định.

### 7.4. Lỗi CA, proxy và image registry mirror

Trong cluster doanh nghiệp, node có thể cần trust CA của registry nội bộ hoặc đi qua mirror/proxy. Cấu hình registry/trust được áp dụng tại **node và container runtime**, không chỉ trong container ứng dụng. Cài CA vào image ứng dụng thường **không sửa được** lỗi TLS khi runtime chưa pull được image.

Không tắt TLS verification để “cho Pod chạy tạm” trong production. Nên bổ sung CA tin cậy, sửa endpoint/credential và xác minh image digest sau khi thông suốt.

## 8. Bài thực hành: quan sát image và chính sách pull

### 8.1. Chuẩn bị

Điều kiện: một cluster thử nghiệm có `kubectl` truy cập được, quyền tạo namespace/Deployment, node kết nối được tới Docker Hub hoặc registry mirror phù hợp. **Không cần private-registry credential** cho bài lab cơ bản.

Các lệnh dưới đây giả định Bash/Unix shell. Nếu dùng PowerShell, nhập lệnh nhiều dòng thành một dòng hoặc đổi sang cú pháp nối dòng phù hợp.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace image-lab
~~~

Tạo file `image-demo.yaml` trên máy quản trị với **Deployment `web` ở mục 6.2**. Sau đó:

~~~bash
kubectl -n image-lab apply -f image-demo.yaml
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab get deployment,replicaset,pod -l app=image-demo -o wide
~~~

Nếu cluster không cho phép kéo `docker.io/library/nginx:stable-alpine`, thay bằng image Nginx tương đương trong registry nội bộ đã được nhóm vận hành cho phép và ghi rõ reference thực tế để có thể lặp lại lab.

### 8.2. Xem image trong template và Pod thật

~~~bash
# Image mà Deployment mong muốn cho các Pod tiếp theo
kubectl -n image-lab get deployment web \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{"\t"}{.image}{"\t"}{.imagePullPolicy}{"\n"}{end}'

# Image requested và imageID runtime báo cho từng Pod
kubectl -n image-lab get pods -l app=image-demo \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,POLICY:.spec.containers[*].imagePullPolicy,IMAGE_ID:.status.containerStatuses[*].imageID,NODE:.spec.nodeName'
~~~

Kỳ vọng: Pod template dùng `IfNotPresent`, Pod có cùng image reference. ImageID chỉ có ý nghĩa khi runtime đã tạo/báo container; khi Pod chưa pull/chưa chạy, nó có thể trống. Nếu imageID khác nhau giữa Pod cùng tag, cần kiểm tra registry, cache, platform và thời điểm pull.

### 8.3. Xem events về image pull

~~~bash
kubectl -n image-lab get pods -l app=image-demo
kubectl -n image-lab get events --sort-by=.lastTimestamp
kubectl -n image-lab describe deployment web
~~~

Chọn một tên Pod thật từ lệnh `get pods`:

~~~bash
kubectl -n image-lab describe pod <POD_NAME>
~~~

Trong Events có thể thấy thông điệp `Pulling`, `Pulled`, `Created`, `Started` hoặc lỗi nếu registry/runtime gặp sự cố. Khi image đã có sẵn trong cache, thông điệp có thể nói image already present. **Events có thời gian lưu trữ giới hạn**, không phải log vĩnh viễn mọi thao tác.

### 8.4. Kiểm nghiệm “restart không đồng nghĩa phiên bản mới”

~~~bash
kubectl -n image-lab rollout restart deployment/web
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab get replicasets,pods -l app=image-demo
~~~

`rollout restart` thay đổi annotation trong Pod template, làm Deployment tạo Pod mới. **Đây là thay đổi template có chủ ý**, nhưng khi image tham chiếu một tag có thể thay đổi và policy `IfNotPresent`, không thể kết luận Pod mới đã nhận artifact mới. Một số Pod có thể dùng cache. Truy vết chính xác cần digest từ registry và imageID runtime.

### 8.5. Thử thay image có kiểm soát

Để minh họa rollout khi khai báo image thay đổi, trong lab có thể đổi từ `stable-alpine` sang một tag Nginx khác hiện có, chẳng hạn `stable`, nếu registry của bạn cung cấp tag đó:

~~~bash
kubectl -n image-lab set image deployment/web web=docker.io/library/nginx:stable
kubectl -n image-lab rollout status deployment/web --timeout=180s
kubectl -n image-lab rollout history deployment/web
kubectl -n image-lab get pods -l app=image-demo \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,NODE:.spec.nodeName'
~~~

Khác với việc chỉ push lại tag ở registry, `set image` thực sự đổi `Deployment.spec.template` và kích hoạt rollout. Dù vậy, tag `stable` vẫn **mutable**; khi vận hành production cần chuyển sang digest đã xác minh.

Nếu cập nhật thất bại, lệnh `rollout status` có thể hết thời gian chờ; hãy xem `describe deployment`, các Pod mới và events. Không mặc định nâng version bằng cách dùng tag mới sẽ luôn thành công.

### 8.6. Thử digest pin (mở rộng)

Lấy **manifest hoặc image index digest** thật của image từ registry bằng công cụ phù hợp (mục 5). Sau khi xác nhận digest có thể được kéo trên platform node đích:

~~~bash
# Thay <VERIFIED_DIGEST> bằng đúng chuỗi sha256:... lấy từ registry.
# Lệnh dưới chỉ là mẫu, không chạy nguyên placeholder.
kubectl -n image-lab set image deployment/web \
  'web=docker.io/library/nginx@<VERIFIED_DIGEST>'
kubectl -n image-lab rollout status deployment/web --timeout=180s
~~~

Ví dụ giá trị truyền vào `web=...@sha256:...` phải có digest hợp lệ. Sau cập nhật, Pod template ghi nhận image reference mới; CI/CD có thể lưu digest đó làm bằng chứng artifact được triển khai.

### 8.7. Dọn lab

~~~bash
kubectl delete namespace image-lab
~~~

Chỉ chạy sau khi xác nhận namespace này được tạo riêng cho thực hành và không chứa dữ liệu cần giữ. Xóa namespace ảnh hưởng **toàn bộ** tài nguyên namespaced bên trong.

## 9. Quy trình cập nhật image an toàn với Deployment và GitOps

Một quy trình phát hành lặp lại được nên có chuỗi:

~~~mermaid
flowchart LR
    SRC["Source commit"] --> BUILD["Build image"]
    BUILD --> TEST["Test + scan + kiểm tra provenance"]
    TEST --> PUSH["Push registry"]
    PUSH --> DIGEST["Ghi nhận image digest"]
    DIGEST --> GIT["Cập nhật manifest/Helm/GitOps"]
    GIT --> ROLL["Deployment rollout"]
    ROLL --> VERIFY["Readiness + image + logs + SLO"]
~~~

**Các bước quan trọng trong CI/CD:**

1. Build một artifact xác định và push lên registry đã kiểm soát quyền.
2. Lấy digest thật **sau khi push**; nếu cần multi-arch, ghi digest image index và các platform đã kiểm thử.
3. Chạy scan/chữ ký/provenance và áp dụng chính sách chấp nhận image phù hợp.
4. Cập nhật `Deployment.spec.template.spec.containers[].image` sang digest được phê duyệt trong nguồn khai báo (GitOps/Helm/Kustomize).
5. Rollout có `readinessProbe`, `resources.requests`, `maxSurge`/`maxUnavailable` phù hợp với capacity, quota và yêu cầu availability.
6. Quan sát `rollout status`, `status.conditions`, imageID, error rate, latency và chỉ số ứng dụng; giữ thông tin nguồn artifact để điều tra.
7. Có chiến lược quay về digest đã biết hoạt động nếu kiểm thử/giám sát thất bại.

### 9.1. Thay image qua kubectl

Với Deployment không bị GitOps quản lý hoặc trong lab:

~~~bash
kubectl -n <NAMESPACE> set image deployment/<DEPLOYMENT_NAME> \
  '<CONTAINER_NAME>=registry.example.com/team/api@sha256:<VERIFIED_DIGEST>'

kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT_NAME>
~~~

Đây là mẫu lệnh có placeholder. Trong production GitOps, thay đổi trực tiếp bằng `kubectl set image` có thể bị controller GitOps ghi đè; cập nhật source manifest trong Git thường là lựa chọn phù hợp.

### 9.2. Rollback và giới hạn của rollback

~~~bash
kubectl -n <NAMESPACE> rollout undo deployment/<DEPLOYMENT_NAME>
kubectl -n <NAMESPACE> rollout status deployment/<DEPLOYMENT_NAME>
~~~

`rollout undo` đưa Deployment về một Pod template của revision trước đó **nếu lịch sử ReplicaSet còn được giữ**; nó không bảo đảm registry còn giữ artifact của image cũ, dữ liệu ứng dụng vẫn tương thích hoặc schema database đã rollback. Nếu tag mutable bị ghi đè, một revision cũ dùng cùng tag cũng không bảo đảm tái tạo đúng artifact cũ. Pin digest giúp giảm rủi ro này, song vẫn cần artifact retention và kế hoạch rollback dữ liệu.

### 9.3. Cân nhắc rollout strategy và tài nguyên

Image lớn hoặc registry giới hạn tốc độ có thể làm rollout chậm, gây áp lực network/disk trên node. Với `maxSurge`, `maxUnavailable` và `readinessProbe`:

- **MaxSurge** quyết định số Pod có thể tạo thêm trong rolling update, không tăng capacity node.
- **MaxUnavailable** giới hạn số Pod không khả dụng trong giai đoạn cập nhật theo semantics của Deployment.
- **Readiness** giúp tránh đưa Pod chưa sẵn sàng vào đường phục vụ traffic.
- **PodDisruptionBudget** và autoscaling có thể ảnh hưởng đến vận hành, nhưng PDB không phải cơ chế bảo đảm thành công của mọi rolling update.
- **Image garbage collection của kubelet/runtime** có thể xóa image cache khi thiếu disk; cache không nên được coi là kho artifact bền vững.

## 10. Khắc phục lỗi tải image theo triệu chứng

Khi Pod không khởi động được, kiểm tra trạng thái và Events trước khi sửa manifest:

~~~bash
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

| Tín hiệu / triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| `InvalidImageName` | Image reference sai cú pháp, digest thiếu/không hợp lệ | Đọc `spec.containers[].image`, kiểm tra registry/repo/tag/digest |
| `ErrImagePull` | Không pull được: tag/digest không tồn tại, registry lỗi, 401/403, TLS, network, platform | Đọc nguyên văn message trong `describe pod`, log kubelet/runtime |
| `ImagePullBackOff` | Kubelet đã pull thất bại và đang chờ trước khi retry | Tìm lỗi kéo image gốc trong Events; sửa nguyên nhân, đợi retry hoặc triển khai image đúng |
| `ErrImageNeverPull` | `imagePullPolicy: Never` nhưng node chưa có image | Preload đúng runtime trên node được chọn hoặc thay policy/phương thức phân phối |
| `401 Unauthorized` / `403 Forbidden` | Secret sai namespace, token hết hạn/thiếu quyền, registry identity không đúng | Kiểm tra `imagePullSecrets`, ServiceAccount, node identity và quyền repo |
| `manifest unknown` / `not found` | Tag/digest hoặc đường dẫn repository không tồn tại/không được công bố | Xác minh artifact trên registry, digest và retention |
| `no matching manifest for ...` | Image không cung cấp platform của node | Xem OS/architecture node, image index và manifest con |
| `x509: certificate signed by unknown authority` | Runtime/node không trust CA của registry | Kiểm tra CA/trust store của runtime, registry endpoint/proxy |
| `i/o timeout`, `connection refused`, DNS lỗi | Node không tới được registry hoặc proxy/firewall/DNS có vấn đề | Kiểm tra network từ node, DNS và cấu hình registry mirror |
| `toomanyrequests` / rate limit | Registry giới hạn lượt tải, token/anonymous quota thấp | Xem chính sách registry, dùng auth, cache/mirror phù hợp |
| `ContainerCreating` kéo dài | Có thể là image pull, CNI hoặc CSI/volume | Xem Events; không gán mọi trường hợp cho image |
| `CrashLoopBackOff` sau `Pulled`/`Started` | Container đã chạy rồi thoát hoặc probe/config làm restart | `kubectl logs`, `--previous`, exit code, liveness/startup probes |

### 10.1. Lỗi image, lỗi scheduler và lỗi ứng dụng không giống nhau

~~~text
Pod Pending, FailedScheduling:
    -> kiểm tra CPU/memory, node selector, affinity, taints, PVC binding

Pod được gán node, ErrImagePull / ImagePullBackOff:
    -> kiểm tra image reference, registry, auth, network, platform

Container đã được tạo, CrashLoopBackOff:
    -> kiểm tra entrypoint, app logs, config, probes, dependencies

Pod Running nhưng không Ready:
    -> kiểm tra readiness probe, app/port/dependencies và Service endpoints
~~~

Ví dụ, Pod `Pending` có `FailedScheduling` vì node thiếu CPU là lỗi scheduling; đổi `imagePullPolicy` sẽ không giúp scheduler có thêm tài nguyên. Ngược lại, nếu image đã được kéo thành công rồi ứng dụng crash, cần xem log ứng dụng thay vì chỉ thử pull lại.

### 10.2. Trình tự điều tra có thể tái lập

**Bước 1 — Xác nhận workload và namespace:**

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -o wide
~~~

**Bước 2 — Xem Pod được tạo trên node nào, image và policy gì:**

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.containers[*].image}{"\n"}{.spec.containers[*].imagePullPolicy}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
~~~

**Bước 3 — Đọc Events và message nguyên bản:**

~~~bash
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Các Events có thời hạn lưu trữ và có thể bị gộp; đôi khi cần log kubelet/runtime tại đúng node. Với managed Kubernetes, dùng cơ chế log node/control plane mà nhà cung cấp hỗ trợ.

**Bước 4 — Nếu image đã chạy nhưng container lỗi:**

~~~bash
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME>
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` chỉ có dữ liệu khi runtime còn lưu log của container instance trước đó. Nếu Pod chưa tạo được container vì image pull lỗi, `kubectl logs` có thể chưa có nội dung; Events hữu ích hơn.

**Bước 5 — Khắc phục tại nguồn cấu hình:** sửa image reference/digest/credential/CA hoặc registry mirror trong GitOps/manifest/node runtime tùy nguyên nhân, rồi quan sát rollout mới. Hạn chế xóa hàng loạt Pod để “thử lại”: nếu desired state vẫn sai, controller sẽ tạo các Pod mới với cùng lỗi.

## 11. Vận hành an toàn: version, registry, RBAC và chuỗi cung ứng

### 11.1. Chọn chính sách theo tình huống

| Tình huống | Cách cấu hình ưu tiên | Lý do |
| --- | --- | --- |
| Deployment production cần tái lập | Pin manifest/index digest đã xác minh, `IfNotPresent` hoặc policy do tổ chức yêu cầu | Mỗi revision trỏ tới artifact xác định |
| Cluster có admission `AlwaysPullImages` | Tuân theo `Always` và credential policy | Bảo đảm policy truy cập registry được áp dụng theo cơ chế cluster |
| Lab với image công khai | Tag rõ ràng và policy tường minh; có thể dùng `IfNotPresent` | Dễ thực hành, nhưng vẫn nên ghi nhận artifact khi tái lập kết quả |
| Image cập nhật thường xuyên cùng một tag | Chuyển sang mỗi lần release có digest khác nhau trong manifest | Tránh node dùng tag cache không nhất quán |
| Cluster offline/air-gapped | Registry nội bộ hoặc preload image đã kiểm chứng; `Never` chỉ khi kiểm soát đủ node | Không phụ thuộc registry bên ngoài khi khởi chạy |
| Cluster đa kiến trúc | Pin image index phù hợp, test từng platform | Giảm lỗi không có manifest cho kiến trúc node |

Không có lựa chọn policy đơn lẻ nào thay thế các kiểm tra trước phát hành. Chẳng hạn `Always` giúp resolve qua registry nhưng không chứng minh image đã được ký hay quét lỗ hổng; `IfNotPresent` với digest vẫn cần quyền pull khi node chưa có artifact.

### 11.2. Kiểm soát registry và artifact

Những nguyên tắc có tác động lớn:

1. **Quyền publish tối thiểu:** chỉ CI/CD hoặc tài khoản phát hành có quyền push; môi trường chạy chỉ cần pull.
2. **Immutable tags/retention:** nếu dùng tag phiên bản, cân nhắc chặn ghi đè; đặt retention giữ đủ artifact của các revision cần rollback.
3. **Digest pinning:** ghi digest vào manifest nguồn, giữ liên kết với commit, build provenance và kết quả test.
4. **Image scanning và ký artifact:** dùng kiểm tra lỗ hổng, chữ ký/provenance, SBOM và admission policy phù hợp với yêu cầu tổ chức.
5. **Node/registry trust:** cấu hình CA, proxy, DNS, mirror và credential provider đúng trên nhóm node, đặc biệt khi có autoscaler tạo node mới.
6. **Hạn chế đặc quyền:** imagePullSecrets và quyền RBAC phải nằm đúng namespace/ServiceAccount; Secret không được để trong log/chat hoặc commit lên Git ở dạng plaintext/base64.
7. **Theo dõi trạng thái thực:** so sánh PodSpec, `imageID`, events, release digest và chỉ số ứng dụng; không chỉ nhìn tag hiển thị.

### 11.3. Image pull và network có các lớp trách nhiệm khác nhau

Tải image xảy ra trước khi container ứng dụng chạy. Lỗi kéo image thường liên quan **kết nối từ node/runtime tới registry**, không nhất thiết liên quan đến mạng Pod do CNI tạo. Một NetworkPolicy giới hạn Pod traffic không phải cơ chế duy nhất hoặc trực tiếp kiểm soát được registry access của node. Khi gặp `ImagePullBackOff`, kiểm tra node-to-registry path trước; khi container đã chạy mà ứng dụng không giao tiếp được, điều tra DNS, Service, CNI/NetworkPolicy và các dependency tiếp theo.

## 12. Câu hỏi tự kiểm tra

**1. Tag `:2.4.1` có đồng nghĩa image không bao giờ thay đổi không?**  
Không. Tag có thể trỏ sang manifest khác nếu registry cho phép ghi đè. Để khóa nội dung, cần digest của artifact đã xác minh.

**2. `imagePullPolicy: Always` có bắt runtime tải lại mọi layer cho mỗi Pod không?**  
Không. Runtime có thể tái sử dụng layer đã cache khi digest trùng khớp; `Always` chủ yếu buộc kiểm tra/resolve image qua registry mỗi lần kubelet khởi chạy container.

**3. Tạo Deployment bằng `nginx:1.27`, rồi sửa image thành `nginx:latest`. Policy tự chuyển sang `Always` không?**  
Không thể giả định. Chính sách mặc định được điền lúc tạo object; nếu muốn đổi hành vi, cập nhật `imagePullPolicy` rõ ràng và kiểm tra Pod template.

**4. Vì sao cùng tag `api:prod` mà Pod trên node A và B có imageID khác nhau?**  
Có thể tag được ghi đè ở registry, policy/cache/đường mirror khác nhau hoặc image khác platform. So sánh digest, node architecture, registry resolution và thời điểm pull.

**5. Pod báo `ImagePullBackOff`, có nên thử `kubectl logs` trước không?**  
Nếu container chưa tạo được, logs có thể chưa tồn tại. Nên đọc `kubectl describe pod` và Events để tìm lỗi registry, image, auth hoặc network gốc trước.

**6. Secret kéo image ở namespace `a` có thể được Pod trong namespace `b` tham chiếu trực tiếp không?**  
Không. `imagePullSecrets` yêu cầu Secret cùng namespace với Pod. Cần cấp credential phù hợp ở namespace đích hoặc dùng cơ chế node/provider được hỗ trợ.

**7. Pin digest của image chỉ có `linux/amd64` trên node `arm64` có an toàn không?**  
Không bảo đảm. Phải xác minh image index/platform hoặc giới hạn node scheduling; digest pin không tự chuyển đổi kiến trúc.

**8. Tag ở registry đã được thay bằng bản mới nhưng Deployment không thay Pod. Vì sao?**  
Vì thay đổi tag tại registry không làm thay đổi `Deployment.spec.template`. Cần rollout có kiểm soát, ưu tiên cập nhật manifest sang digest mới.

**9. Pod có `imageID` rồi, có thể copy chuỗi đó vào `image: ...@sha256:...` không?**  
Không luôn đúng. Runtime có thể báo config digest/ID nội bộ. Cần lấy manifest hoặc image index digest từ registry/pipeline để pin.

**10. `rollout undo` có bảo đảm quay về đúng binary cũ khi dùng mutable tag không?**  
Không. Revision cũ có thể dùng tag đã đổi và registry có thể đã xóa artifact. Digest pin và retention được quản lý là điều kiện quan trọng cho khả năng tái lập.

## 13. Bảng ghi nhớ nhanh và tài liệu tham khảo

| Cần làm | Ví dụ hoặc trường cần xem |
| --- | --- |
| Khai báo image | `spec.containers[].image` |
| Khai báo policy rõ ràng | `spec.containers[].imagePullPolicy` |
| Khóa nội dung image | `registry/repository@sha256:<MANIFEST_DIGEST>` |
| Đọc image trong Deployment | `kubectl get deployment <NAME> -o yaml` |
| Đọc image Pod thực tế | `kubectl get pod <NAME> -o yaml` và `status.containerStatuses[].imageID` |
| Thay image để rollout | `kubectl set image deployment/<NAME> <CONTAINER>=<IMAGE>` |
| Theo dõi rollout | `kubectl rollout status deployment/<NAME>` |
| Điều tra lỗi kéo image | `kubectl describe pod <NAME>` và `kubectl get events` |
| Cấu hình private registry | `spec.imagePullSecrets` hoặc ServiceAccount/node credential provider được hỗ trợ |
| Xem kiến trúc node | `kubectl get nodes -L kubernetes.io/arch -L kubernetes.io/os` |

Tài liệu chính thức để tra cứu theo phiên bản Kubernetes và runtime đang dùng:

- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, tag/digest và imagePullPolicy.
- [Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — Docker registry credentials và imagePullSecrets.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod template, rolling update và rollout.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — trạng thái Pod/container và ý nghĩa các lỗi khi chạy.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — ServiceAccount và cách Pod dùng thông tin xác thực.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, config, layers và image index.

**Tư duy cốt lõi:** `image` trong PodSpec diễn tả artifact mà workload muốn chạy; **tag** là tên tham chiếu có thể thay đổi, **digest** giúp khóa nội dung, còn **imagePullPolicy** quyết định kubelet/runtime kiểm tra registry và sử dụng cache ra sao khi bắt đầu container. Một lần triển khai đáng tin cậy cần image reference có thể truy vết, quyền registry đúng, hỗ trợ platform node, rollout được quan sát và phương án khôi phục dựa trên artifact đã biết.
