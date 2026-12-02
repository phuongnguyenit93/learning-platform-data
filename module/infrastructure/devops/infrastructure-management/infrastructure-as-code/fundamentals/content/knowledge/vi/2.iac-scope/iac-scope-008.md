# Mối liên hệ giữa IaC, container, Kubernetes và GitOps

Một ứng dụng hiện đại thường chạy trên nhiều lớp hạ tầng: mạng, máy chủ hoặc cụm tính toán, hệ điều hành, container runtime, Kubernetes và các dịch vụ hỗ trợ. Khi triển khai ứng dụng, nhóm còn phải xây dựng image, lưu trữ image, mô tả cách chạy ứng dụng và giữ cấu hình giữa các môi trường nhất quán. Infrastructure as Code (IaC), container, Kubernetes và GitOps giải quyết những phần khác nhau của bài toán này và phối hợp với nhau trong một quy trình triển khai.

**IaC mô tả và cấp phát nền tảng hạ tầng; container đóng gói ứng dụng cùng các phụ thuộc cần thiết; Kubernetes điều phối container trên cụm máy; GitOps dùng Git làm nguồn khai báo mong muốn và bộ điều khiển để liên tục đưa hệ thống về trạng thái đó.** Khi phân định rõ trách nhiệm của từng lớp, nhóm có thể tạo lại môi trường, triển khai ứng dụng nhất quán và truy vết thay đổi từ mã nguồn đến hạ tầng đang chạy.

## Bốn khái niệm và vai trò của chúng

### Infrastructure as Code

IaC là cách mô tả hạ tầng bằng mã và quản lý vòng đời tài nguyên thông qua công cụ tự động hóa. Mã IaC có thể định nghĩa mạng, subnet, firewall, máy ảo, cụm Kubernetes, node pool, registry, quyền truy cập, cân bằng tải, lưu trữ và các dịch vụ nền tảng.

Với các công cụ như Terraform hoặc OpenTofu, nhóm khai báo trạng thái mong muốn. Công cụ đọc cấu hình, đối chiếu với state và hạ tầng thực tế, tạo kế hoạch thay đổi rồi thực thi khi được chấp thuận. IaC giúp chuẩn hóa cách tạo và thay đổi nền tảng, quản lý phụ thuộc giữa tài nguyên và phát hiện một phần sai lệch cấu hình.

IaC thường sở hữu các tài nguyên có vòng đời tương đối dài như mạng, cụm máy, cluster, danh tính nền tảng và dịch vụ lưu trữ. Phạm vi cụ thể tùy kiến trúc. IaC cũng có thể quản lý một số đối tượng Kubernetes thông qua provider, nhưng nhóm cần quy định rõ công cụ nào chịu trách nhiệm cho từng đối tượng để tránh nhiều bộ điều khiển cùng ghi đè một cấu hình.

### Container

Container là cách đóng gói và chạy một tiến trình ứng dụng trong môi trường được cô lập bằng các tính năng của hệ điều hành. Một container image thường chứa mã ứng dụng, runtime, thư viện và các tệp cần thiết để chạy. Image được xây dựng từ chỉ dẫn như `Dockerfile`, sau đó có thể được lưu trong container registry và chạy trên những máy có container runtime tương thích.

Container giúp giảm khác biệt giữa môi trường phát triển, kiểm thử và sản xuất vì ứng dụng được phân phối cùng một bộ phụ thuộc đã đóng gói. Image có thể được xây dựng một lần rồi triển khai ở nhiều môi trường. Cấu hình theo môi trường, dữ liệu bền vững, bí mật và quyền truy cập thường được cung cấp lúc chạy thay vì nhúng vào image.

Container image là một tạo phẩm phần mềm, không phải toàn bộ hạ tầng chạy ứng dụng. Việc có image không tự tạo ra mạng, cluster, registry, quyền truy cập hay khả năng mở rộng. Những phần đó thuộc trách nhiệm của nền tảng và các công cụ quản lý hạ tầng.

### Kubernetes

Kubernetes là nền tảng điều phối container. Người vận hành khai báo những đối tượng như Deployment, Service, Ingress, ConfigMap, Secret, PersistentVolumeClaim và các chính sách liên quan. Control plane cùng các node thực hiện việc lập lịch, khởi chạy, giám sát và thay thế workload để tiến gần trạng thái mong muốn.

Ví dụ, một Deployment khai báo số replica, image cần chạy, cổng container, tài nguyên CPU/bộ nhớ và các probe. Kubernetes theo dõi Pod thực tế và tạo hoặc thay thế Pod khi số lượng hoặc trạng thái không đáp ứng khai báo. Service cung cấp một điểm truy cập ổn định tới nhóm Pod; Ingress hoặc Gateway API có thể định tuyến lưu lượng từ bên ngoài tùy thành phần được cài đặt.

Kubernetes điều phối workload bên trong cluster, nhưng cluster vẫn cần hạ tầng bên dưới: máy tính, mạng, lưu trữ, DNS, chứng thư, danh tính và quyền. Với dịch vụ Kubernetes được quản lý, nhà cung cấp chịu trách nhiệm một phần control plane; tổ chức vẫn cần cấu hình cluster, node, quyền, mạng, workload và chính sách theo mô hình trách nhiệm tương ứng.

### GitOps

GitOps là cách vận hành trong đó trạng thái mong muốn của hệ thống được lưu trong Git, còn một bộ điều khiển chạy trong hoặc gắn với môi trường sẽ lấy cấu hình từ kho mã và liên tục đối chiếu với trạng thái thực tế. Khi phát hiện khác biệt, controller có thể áp dụng cấu hình trong Git để đưa hệ thống trở lại trạng thái khai báo, theo chính sách và phạm vi đã thiết lập.

Trong Kubernetes, công cụ GitOps như Argo CD hoặc Flux theo dõi một hoặc nhiều kho Git, đọc manifest, Helm chart hoặc Kustomize overlay, rồi đồng bộ đối tượng lên cluster. Thay đổi cấu hình đi qua commit và review, nhờ đó có lịch sử và khả năng truy vết. Bộ điều khiển thường hoạt động theo mô hình pull: controller trong cluster chủ động lấy cấu hình từ Git và áp dụng, thay vì yêu cầu hệ thống CI đẩy quyền quản trị cluster trong mỗi lần triển khai.

GitOps không thay thế Git, Kubernetes hoặc IaC. Nó là mô hình quản lý và đồng bộ trạng thái mong muốn, thường được dùng để vận hành cấu hình và workload của Kubernetes. IaC có thể cấp phát cluster và cài đặt bộ điều khiển GitOps; sau đó GitOps quản lý các ứng dụng và đối tượng Kubernetes thuộc phạm vi được giao.

## Phân biệt phạm vi trách nhiệm

| Thành phần | Câu hỏi chính | Đối tượng thường quản lý | Đầu ra điển hình |
|---|---|---|---|
| IaC | Nền tảng cần có những tài nguyên nào? | Mạng, máy, cluster, node pool, registry, IAM, lưu trữ, dịch vụ nền tảng | Hạ tầng đã được cấp phát và cấu hình nền tảng |
| Container | Ứng dụng và phụ thuộc cần được đóng gói ra sao? | Dockerfile, build context, image, tag, digest | Image có thể phân phối và chạy trên runtime tương thích |
| Kubernetes | Workload cần chạy và được kết nối như thế nào? | Deployment, Pod, Service, Ingress, cấu hình, volume, policy | Workload được điều phối trên cluster |
| GitOps | Cấu hình khai báo nào là nguồn sự thật và cần đồng bộ ra sao? | Kho cấu hình, manifest, chart, overlay và chính sách đồng bộ | Cluster được liên tục đối chiếu với cấu hình đã commit |

Các lớp này liên kết với nhau nhưng không đồng nghĩa. IaC không tự đóng gói mã ứng dụng thành container image. Container không tự cung cấp cluster. Kubernetes không tự quyết định mã cấu hình nào được phê duyệt trong Git. GitOps không tự thay thế công cụ cấp phát mạng, máy chủ hay tài khoản cloud.

Ranh giới có thể linh hoạt. Chẳng hạn, Terraform có provider để tạo một số đối tượng Kubernetes hoặc cài Helm chart; một công cụ GitOps cũng có thể quản lý Helm chart. Vấn đề cần kiểm soát là **một đối tượng hoặc một thuộc tính phải có chủ sở hữu cấu hình rõ ràng**. Nếu Terraform và Argo CD cùng quản lý một Deployment, hai công cụ có thể liên tục ghi đè thay đổi của nhau. Hãy chọn một công cụ làm nguồn sự thật cho từng phạm vi.

## Quy trình phối hợp từ mã nguồn đến ứng dụng đang chạy

Một quy trình triển khai thường bắt đầu từ mã nguồn ứng dụng, đi qua bước xây dựng image, sau đó cập nhật cấu hình triển khai trong Git. IaC đảm bảo nền tảng cần thiết đã tồn tại; GitOps đưa cấu hình workload lên Kubernetes và duy trì trạng thái đó.

```mermaid
flowchart TD
    A[Mã nguồn ứng dụng và Dockerfile] --> B[CI: kiểm thử, quét và build image]
    B --> C[Container registry: image theo digest]
    C --> D[Pull request cập nhật cấu hình triển khai]
    D --> E[Git repository chứa manifest hoặc Helm chart]
    F[Repository IaC] --> G[CI: validate và plan hạ tầng]
    G --> H[Phê duyệt và apply]
    H --> I[Cluster, mạng, node và quyền]
    I --> J[GitOps controller]
    E --> J
    J --> K[Kubernetes API]
    K --> L[Pods và Services đang chạy]
    L --> M[Giám sát, health check và phản hồi]
```

Luồng này có thể được tổ chức thành hai nhánh liên kết:

1. **Nhánh nền tảng:** mã IaC được kiểm tra, tạo plan, review và áp dụng để cấp phát hoặc cập nhật mạng, cluster, node pool, registry, danh tính, lưu trữ và các dịch vụ cần thiết. Khi cluster sẵn sàng, quy trình bootstrap cài đặt hoặc cấu hình GitOps controller và cấp cho nó quyền tối thiểu cần thiết.
2. **Nhánh ứng dụng:** CI kiểm thử mã, quét lỗ hổng, xây dựng image và đẩy image vào registry. Sau khi image được xác định bằng digest, một thay đổi manifest hoặc chart tham chiếu digest đó được tạo trong repository cấu hình. Khi thay đổi được review và merge, GitOps controller phát hiện commit mới, đồng bộ đối tượng Kubernetes và theo dõi trạng thái rollout.

Sau khi triển khai, hệ thống giám sát kiểm tra tình trạng Pod, dịch vụ, tài nguyên, log và metric. Lỗi có thể dẫn đến sửa mã ứng dụng, thay đổi cấu hình workload hoặc thay đổi nền tảng. Mỗi loại thay đổi cần đi qua nguồn sự thật và quy trình sở hữu tương ứng.

## Xây dựng và quản lý container image

Image nên được xây dựng trong pipeline từ mã nguồn đã được kiểm soát. Ví dụ tối giản:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

Đây chỉ là ví dụ minh họa. Ứng dụng thực tế cần chọn phiên bản runtime được hỗ trợ, khóa phiên bản dependency, kiểm tra đầu vào build, loại bỏ tệp không cần thiết, dùng user không đặc quyền và quét image trước khi phát hành. Multi-stage build có thể giúp tách công cụ build khỏi image chạy ứng dụng.

Pipeline thường thực hiện các bước:

1. Lấy mã nguồn từ commit đã xác định.
2. Chạy unit test, kiểm tra chất lượng và quét dependency.
3. Build image bằng Dockerfile hoặc công cụ tương thích OCI.
4. Quét image, kiểm tra cấu hình và tạo SBOM hoặc provenance nếu quy trình yêu cầu.
5. Đẩy image lên registry với tag dễ truy vết, chẳng hạn mã commit hoặc phiên bản phát hành.
6. Lấy digest của image và dùng digest đó trong cấu hình triển khai.

Tag thuận tiện cho con người nhưng có thể được trỏ sang image khác nếu registry cho phép ghi đè. Digest xác định nội dung image cụ thể, giúp cấu hình triển khai tái lập hơn. Nên ưu tiên tham chiếu dạng `registry.example.com/team/service@sha256:...` cho môi trường cần kiểm soát chặt chẽ.

Không đưa mật khẩu, token, private key hoặc dữ liệu môi trường vào image. Image thường được chia sẻ qua registry và có thể xuất hiện trong cache của nhiều node. Bí mật cần được cấp tại thời điểm chạy thông qua secret manager hoặc cơ chế tích hợp bảo mật phù hợp.

## Kubernetes triển khai container như thế nào?

Kubernetes nhận đối tượng khai báo qua Kubernetes API. Scheduler chọn node cho Pod; kubelet trên node yêu cầu container runtime tải image và khởi chạy container; các controller theo dõi đối tượng để tạo hoặc cập nhật tài nguyên cần thiết.

Ví dụ Deployment rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/team/web@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
```

Trong ví dụ, Deployment yêu cầu ba replica và tham chiếu một image theo digest. Kubernetes cố gắng duy trì ba Pod phù hợp với selector. `resources.requests` giúp scheduler tính toán tài nguyên cần thiết; `limits` giới hạn mức sử dụng theo cơ chế của runtime. Readiness probe cho biết khi nào container sẵn sàng nhận lưu lượng. Một Service có thể chọn các Pod mang nhãn `app: web` để cung cấp địa chỉ truy cập ổn định.

Kubernetes chỉ có thể điều phối workload trong phạm vi tài nguyên và chính sách mà cluster cung cấp. Nếu node hết CPU hoặc bộ nhớ, Pod có thể không được lập lịch. Nếu image không tải được do registry, credential hoặc mạng, Pod không thể khởi chạy. Nếu PersistentVolume không được cấp phát, workload cần volume có thể không hoạt động. Vì vậy, IaC, registry, mạng, lưu trữ và Kubernetes cần được thiết kế như các lớp phụ thuộc.

## GitOps giữ cấu hình Kubernetes nhất quán

Trong mô hình GitOps, repository chứa cấu hình mong muốn của workload. Một controller theo dõi repository và đồng bộ cấu hình đó với cluster. Cấu hình có thể được viết trực tiếp bằng YAML, tổ chức bằng Kustomize hoặc đóng gói bằng Helm chart.

Ví dụ cấu trúc repository:

```text
platform-infra/
  modules/
  environments/
    dev/
    staging/
    production/

platform-config/
  apps/
    web/
      base/
      overlays/
        dev/
        staging/
        production/
  clusters/
    production/
      applications/

web-service/
  src/
  Dockerfile
  tests/
```

`platform-infra` có thể chứa mã IaC cho mạng, cluster và dịch vụ nền tảng. `platform-config` chứa cấu hình Kubernetes mà GitOps controller quản lý. `web-service` chứa mã ứng dụng và quy tắc build image. Đây là một cách tổ chức minh họa; tổ chức có thể dùng mono-repo hoặc nhiều repository tùy quyền sở hữu, quy trình review và cách phát hành.

Một đối tượng Application của Argo CD có thể khai báo nguồn Git và đích cluster/namespace. Ví dụ khái niệm:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: web-production
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.com/platform/platform-config.git
    targetRevision: main
    path: apps/web/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

Đây là ví dụ rút gọn để minh họa ý tưởng. Trong môi trường thực tế, cần cấu hình quyền truy cập repository, xác định phiên bản hoặc commit phù hợp, kiểm soát phạm vi đích và đánh giá cẩn thận hành vi prune. Khi bật prune, tài nguyên bị xóa khỏi cấu hình nguồn có thể bị xóa khỏi cluster trong phạm vi ứng dụng được quản lý. `selfHeal` cho phép controller sửa một số thay đổi trực tiếp trên cluster để hội tụ về Git. Hai tùy chọn này cần được áp dụng theo chính sách và mức độ rủi ro của từng môi trường.

GitOps đem lại một số lợi ích:

- **Lịch sử thay đổi:** commit và pull request ghi lại ai đề xuất, ai review và cấu hình thay đổi ra sao.
- **Đồng bộ liên tục:** controller phát hiện thay đổi trong Git và áp dụng theo chính sách, giảm thao tác kubectl thủ công.
- **Phát hiện sai lệch:** trạng thái cluster có thể được so sánh với cấu hình nguồn; controller báo trạng thái out-of-sync hoặc tự đồng bộ tùy cấu hình.
- **Tách quyền triển khai:** pipeline build image không nhất thiết cần quyền quản trị trực tiếp cluster; controller trong cluster có thể lấy cấu hình và thực thi bằng danh tính riêng.
- **Tái tạo cấu hình:** có thể khôi phục đối tượng Kubernetes từ repository khi cluster hoặc môi trường được tạo lại, miễn là các phụ thuộc bên ngoài cũng được phục hồi.

GitOps không bảo đảm ứng dụng hoạt động tốt chỉ vì manifest đã đồng bộ. Controller có thể báo sync thành công trong khi Pod crash, dịch vụ không kết nối được cơ sở dữ liệu hoặc ứng dụng trả lỗi. Cần kết hợp trạng thái đồng bộ với health check, rollout status, log, metric và kiểm thử sau triển khai.

## Cách IaC và GitOps phối hợp quản lý cluster

Một thiết kế phổ biến chia vòng đời thành hai phần:

- IaC quản lý nền tảng: mạng, cluster, node pool, IAM, registry, storage class hoặc dịch vụ nền tảng tùy phạm vi.
- GitOps quản lý workload và cấu hình Kubernetes: namespace, Deployment, Service, Ingress, policy, Helm release và ứng dụng.

IaC có thể bootstrap GitOps controller sau khi cluster được tạo. Bootstrap có thể được thực hiện bằng provider Kubernetes/Helm, script có kiểm soát hoặc quy trình cài đặt nền tảng. Sau bước này, GitOps controller quản lý các đối tượng ứng dụng được giao. Cần giữ một ranh giới rõ ràng để IaC không liên tục ghi lại đối tượng do GitOps sở hữu.

Sơ đồ vòng đời:

```mermaid
flowchart TD
    A[Mã IaC] --> B[Plan, review và apply]
    B --> C[Mạng, IAM, registry, cluster và node]
    C --> D[Bootstrap GitOps controller]
    E[Git repository cấu hình Kubernetes] --> D
    D --> F[Đồng bộ manifest hoặc Helm chart]
    F --> G[Deployment, Service, policy và workload]
    H[Container registry] --> G
    G --> I[Kiểm tra rollout và vận hành]
```

Có một số trường hợp cần phối hợp chặt chẽ:

1. **Tạo cluster mới:** IaC cấp phát cluster và quyền; sau đó controller GitOps được cài đặt và kết nối với repository cấu hình. Workload chỉ nên triển khai khi cluster, mạng, DNS, storage và quyền cần thiết đã sẵn sàng.
2. **Nâng cấp cluster:** thay đổi phiên bản control plane hoặc node pool thường thuộc quy trình IaC/nền tảng. Cấu hình workload do GitOps quản lý cần tương thích với phiên bản Kubernetes mới. Nên kiểm tra API đã bị loại bỏ, CRD, controller và admission policy trước khi nâng cấp.
3. **Thay đổi cấu hình ứng dụng:** cập nhật manifest hoặc chart qua pull request. GitOps đồng bộ thay đổi mà không cần sửa mã IaC của cluster nếu nền tảng không đổi.
4. **Thay đổi hạ tầng nền:** đổi subnet, node pool, storage hoặc quyền có thể ảnh hưởng workload. Cần đánh giá kế hoạch IaC cùng trạng thái ứng dụng và phối hợp thời điểm triển khai.
5. **Xóa môi trường:** xác định thứ tự xóa workload, dữ liệu bền vững, GitOps controller và hạ tầng. Xóa cluster trước khi xử lý tài nguyên dữ liệu có thể làm mất khả năng quản lý hoặc truy cập chúng.

## State, desired state và drift ở từng lớp

Từ “state” và “desired state” xuất hiện ở nhiều lớp nhưng mang ý nghĩa khác nhau:

| Lớp | Nguồn mong muốn | Trạng thái thực tế được theo dõi | Cách xử lý sai lệch |
|---|---|---|---|
| IaC | Mã cấu hình hạ tầng | State của công cụ và thuộc tính đọc được từ provider/API | Tạo plan, điều tra drift, cập nhật mã hoặc hội tụ hạ tầng |
| Kubernetes | Manifest, chart hoặc đối tượng khai báo | Đối tượng trong Kubernetes API và trạng thái Pod/controller | Kubernetes controller điều phối workload; thay đổi khai báo nên đi qua nguồn cấu hình được chọn |
| GitOps | Commit/branch/tag hoặc revision đã cấu hình trong Git | Trạng thái đối tượng mà GitOps controller quan sát trong cluster | Báo out-of-sync, đồng bộ lại hoặc tự sửa theo chính sách |
| Container image | Dockerfile, dependency lock và quy trình build | Image artifact trong registry và image đang được node chạy | Build lại, quét, phát hành image mới và cập nhật digest trong cấu hình |

State của Terraform không phải là trạng thái của Kubernetes API. Git cũng không chứa toàn bộ trạng thái runtime như số Pod đang Ready, node nào được chọn hay lưu lượng thực tế. Git lưu định nghĩa và lịch sử thay đổi; controller và hệ thống quan sát cung cấp thông tin về trạng thái thực tế.

Drift có thể xảy ra ở nhiều lớp. Ví dụ, người vận hành sửa Deployment bằng `kubectl`; GitOps có thể phát hiện và khôi phục cấu hình theo Git. Nếu người vận hành sửa node pool trực tiếp trên cloud console, công cụ IaC có thể phát hiện khác biệt ở lần plan tiếp theo. Nếu image tag bị thay đổi nội dung trong registry, cấu hình YAML có thể không đổi dù image thực tế được kéo về khác nhau; tham chiếu digest giúp giảm rủi ro này.

Không nên bật tự động hội tụ một cách thiếu kiểm soát. Một thao tác thủ công có thể là biện pháp khắc phục sự cố tạm thời hoặc thay đổi khẩn cấp đã được phê duyệt. Hãy điều tra nguồn gốc, đánh giá tác động và cập nhật nguồn sự thật thích hợp trước khi cho controller ghi đè.

## Kiểm thử và bảo mật xuyên suốt quy trình

Vì các lớp phụ thuộc nhau, kiểm thử cần bao gồm cả mã ứng dụng, image, cấu hình Kubernetes và hạ tầng:

- **Mã ứng dụng:** unit test, integration test, kiểm tra dependency và chất lượng mã.
- **Container image:** kiểm tra Dockerfile, quét lỗ hổng, xác minh nguồn gốc image, SBOM và chính sách registry.
- **Mã IaC:** format, validate, lint, kiểm tra chính sách, plan và review hành động tạo/xóa/thay thế.
- **Manifest Kubernetes:** kiểm tra schema, policy, resource request/limit, probe, quyền RBAC, network policy và cấu hình storage.
- **GitOps:** kiểm tra đường dẫn nguồn, revision, đích cluster/namespace, quyền controller, hành vi prune và self-heal.
- **Sau triển khai:** kiểm tra rollout, health endpoint, kết nối dịch vụ, log, metric và hành vi người dùng.

Quản lý bí mật cần được thiết kế riêng cho từng lớp:

1. Không nhúng secret vào Dockerfile, build argument, image layer, manifest công khai hoặc commit Git dạng văn bản thuần.
2. Dùng secret manager và danh tính workload để cấp thông tin xác thực tại thời điểm cần thiết.
3. Nếu cần lưu tham chiếu secret trong Git, chỉ lưu tên hoặc đường dẫn tham chiếu; controller hoặc external secret operator lấy giá trị từ kho bí mật theo quyền được cấp.
4. Hạn chế quyền của IaC provider, GitOps controller, service account và pipeline build theo đúng phạm vi trách nhiệm.
5. Mã hóa dữ liệu nhạy cảm, bảo vệ state IaC, registry credential, log và bản sao lưu.
6. Quét và cập nhật image nền, dependency, chart, provider và phiên bản controller theo lịch.

GitOps tăng khả năng truy vết nhưng cũng khiến repository cấu hình trở thành tài sản quan trọng. Người có quyền merge thay đổi có thể tác động đến workload đang chạy. Vì vậy, cần bảo vệ nhánh, yêu cầu review, kiểm tra policy, phân quyền theo môi trường và lưu lịch sử phê duyệt.

## Ví dụ luồng phát hành một phiên bản ứng dụng

Giả sử nhóm cần phát hành phiên bản `1.4.0` của dịch vụ web:

1. Nhà phát triển merge mã ứng dụng vào nhánh phát hành. CI chạy test và kiểm tra dependency.
2. CI xây dựng container image, quét image và đẩy image vào registry. Pipeline ghi nhận digest của image đã phát hành.
3. Một pull request cập nhật manifest môi trường staging để tham chiếu digest mới. Review xác nhận image, tài nguyên, probe, cấu hình và chính sách phù hợp.
4. Sau khi merge, GitOps controller phát hiện revision mới và đồng bộ Deployment vào cluster staging.
5. Kubernetes tạo ReplicaSet và Pod mới, kéo image từ registry, chờ readiness probe và điều chỉnh rollout theo chiến lược Deployment.
6. Pipeline hoặc hệ thống phát hành kiểm tra rollout status, health endpoint, log, metric và các bài kiểm thử smoke.
7. Khi staging đạt yêu cầu, một pull request riêng cập nhật cấu hình production. Sau khi được phê duyệt, GitOps đồng bộ phiên bản mới vào cluster production.
8. Nếu triển khai có lỗi, nhóm có thể tạo thay đổi cấu hình quay về digest trước đó và review theo quy trình. Việc quay lại image cũ không tự khôi phục thay đổi schema cơ sở dữ liệu hoặc dữ liệu đã bị biến đổi; những thay đổi đó cần kế hoạch tương thích và phục hồi riêng.

Trong luồng này, IaC đã cung cấp cluster, node, mạng, quyền và registry từ trước. Việc phát hành phiên bản ứng dụng chủ yếu thay đổi image và cấu hình workload trong repository GitOps. Nếu cần thay đổi dung lượng node pool hoặc mạng, đó là thay đổi nền tảng cần được đánh giá trong quy trình IaC.

## Những lỗi thiết kế thường gặp

- **Nhầm container với máy ảo:** container chia sẻ kernel của hệ điều hành host và có mô hình cô lập khác máy ảo. Không nên giả định container cung cấp ranh giới bảo mật giống một máy ảo riêng biệt.
- **Cho rằng image chứa toàn bộ cấu hình runtime:** endpoint, secret, volume và giới hạn tài nguyên thường phụ thuộc môi trường. Hãy cung cấp chúng qua cấu hình khi chạy.
- **Dùng tag có thể ghi đè trong production:** cùng một tag có thể trỏ tới nội dung khác theo thời gian. Dùng digest hoặc chính sách tag bất biến để xác định artifact.
- **Để IaC và GitOps cùng quản lý một Deployment:** hai hệ thống có thể ghi đè lẫn nhau. Phân chia quyền sở hữu theo lớp và đối tượng.
- **Cài GitOps controller trước khi nền tảng sẵn sàng:** thiếu DNS, mạng, quyền hoặc registry access có thể khiến controller không thể đồng bộ workload. Xác định phụ thuộc và thứ tự bootstrap.
- **Coi trạng thái Synced là ứng dụng khỏe:** đồng bộ cấu hình không chứng minh ứng dụng xử lý yêu cầu thành công. Cần health check và giám sát runtime.
- **Cấp quyền cluster-admin rộng cho mọi pipeline:** điều này làm tăng phạm vi ảnh hưởng khi workflow hoặc credential bị xâm phạm. Ưu tiên quyền tối thiểu và danh tính riêng.
- **Bật prune và self-heal mà không hiểu hậu quả:** controller có thể xóa đối tượng bị bỏ khỏi cấu hình hoặc hoàn tác thao tác thủ công. Review phạm vi và chính sách trước khi bật.
- **Lưu secret trực tiếp trong Git:** repository và lịch sử commit có thể được sao chép rộng. Dùng secret manager và cơ chế mã hóa được kiểm soát.
- **Không phối hợp nâng cấp cluster với workload:** phiên bản Kubernetes mới có thể loại bỏ API hoặc làm thay đổi hành vi của controller. Kiểm tra tương thích trước khi nâng cấp.

## Khi nào nên dùng từng thành phần?

IaC phù hợp khi cần tạo, thay đổi và tái tạo hạ tầng có vòng đời rõ ràng. Container phù hợp khi cần đóng gói và phân phối ứng dụng cùng phụ thuộc theo cách nhất quán. Kubernetes phù hợp khi cần điều phối nhiều container, quản lý rollout, mở rộng và tự phục hồi workload trên cụm. GitOps phù hợp khi nhóm muốn quản lý cấu hình triển khai qua Git, review thay đổi và đồng bộ trạng thái cluster liên tục.

Không phải mọi ứng dụng đều cần Kubernetes hoặc GitOps. Một ứng dụng nhỏ có thể chạy trên máy ảo hoặc nền tảng container được quản lý mà không cần tự vận hành cluster. Một nhóm cũng có thể bắt đầu bằng IaC và pipeline triển khai đơn giản, sau đó áp dụng Kubernetes hoặc GitOps khi số lượng dịch vụ, môi trường và nhu cầu kiểm soát tăng lên.

Khi kết hợp các thành phần, hãy xác định rõ: IaC quản lý tài nguyên nào; pipeline nào xây dựng image; registry nào lưu artifact; Kubernetes quản lý workload nào; GitOps controller theo dõi repository và phạm vi nào; ai có quyền thay đổi từng nguồn sự thật; và cách kiểm tra trạng thái sau triển khai. Những câu trả lời này tạo thành hợp đồng vận hành giữa nhóm nền tảng và nhóm ứng dụng.

## Kết luận

IaC, container, Kubernetes và GitOps bổ sung cho nhau trong quá trình xây dựng và vận hành ứng dụng. IaC chuẩn bị nền tảng, container đóng gói ứng dụng, Kubernetes điều phối workload và GitOps đồng bộ cấu hình khai báo từ Git. Mỗi lớp có trạng thái, công cụ, quyền truy cập và vòng đời riêng; vì vậy cần xác định nguồn sự thật và chủ sở hữu rõ ràng để tránh xung đột.

Khi được phối hợp đúng cách, nhóm có thể truy vết thay đổi từ commit ứng dụng đến image, manifest, cluster và hạ tầng bên dưới. Quy trình kiểm tra, review, quản lý bí mật, kiểm soát quyền và giám sát sau triển khai giúp môi trường có thể tái tạo, thay đổi nhất quán và vận hành an toàn hơn.
