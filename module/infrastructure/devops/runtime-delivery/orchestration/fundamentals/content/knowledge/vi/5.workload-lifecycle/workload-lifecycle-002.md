# Tải image và xử lý phụ thuộc vào registry

Trước khi một container có thể chạy trong Pod, node phải có image tương ứng. Nếu image chưa có trong bộ nhớ đệm cục bộ, container runtime cần tải image từ một registry như Docker Hub, GitHub Container Registry hoặc registry riêng của tổ chức. Vì vậy, khả năng khởi chạy workload phụ thuộc vào tên image, quyền truy cập, kết nối mạng, chứng thư TLS, dung lượng lưu trữ và tính sẵn sàng của registry.

Một cấu hình Pod có thể đúng về cú pháp nhưng vẫn không chạy được nếu node không lấy được image. Kubernetes thường biểu diễn tình trạng này qua các trạng thái như `ErrImagePull` và `ImagePullBackOff`. Hiểu quy trình tải image và cách chẩn đoán các lỗi liên quan giúp rút ngắn thời gian khởi động, tránh gián đoạn rollout và bảo vệ chuỗi cung ứng phần mềm.

## Image và registry

Container image là gói bất biến chứa filesystem cùng metadata cần thiết để tạo container. Image thường được tạo từ nhiều layer; các layer có thể được chia sẻ giữa nhiều image để giảm dung lượng tải và lưu trữ.

**Registry** là dịch vụ lưu trữ và phân phối image. Một registry có thể chứa nhiều repository; mỗi repository lưu các phiên bản image được nhận diện bằng tag hoặc digest. Một image reference thường có dạng:

```text
registry.example.com/team/api:v2.4.1
```

Trong đó:

- `registry.example.com` là địa chỉ registry.
- `team/api` là đường dẫn repository.
- `v2.4.1` là tag chỉ phiên bản image.

Nếu bỏ phần registry, runtime thường diễn giải image theo registry mặc định được cấu hình, thường là Docker Hub. Ví dụ `nginx:1.27` là tên ngắn; còn `registry.example.com/team/api:v2.4.1` chỉ rõ registry và repository.

Tag thuận tiện cho con người nhưng có thể được di chuyển để trỏ đến image khác. Các tag như `latest` đặc biệt dễ thay đổi và làm kết quả triển khai khó tái lập. Digest là mã định danh nội dung, thường có dạng `sha256:...`, gắn với một manifest image cụ thể. Dùng digest giúp workload tham chiếu đúng nội dung đã kiểm thử:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

Trong ví dụ, chuỗi digest chỉ là giá trị minh họa; khi triển khai phải dùng digest thật do registry cung cấp. Có thể dùng cả tag và digest trong cùng reference để dễ đọc, nhưng digest mới là phần xác định nội dung image cần kéo.

## Quy trình tải image trên node

Pod được scheduler gán vào một node trước khi kubelet trên node đó yêu cầu container runtime chuẩn bị container. Khi image chưa có sẵn hoặc chính sách yêu cầu kiểm tra registry, runtime sẽ truy cập registry, xác thực nếu cần, lấy manifest và các layer còn thiếu, sau đó lưu image vào bộ nhớ cục bộ và chuẩn bị filesystem cho container.

```mermaid
flowchart TD
    A[Pod được scheduler gán vào node] --> B[Kubelet đọc image reference và pull policy]
    B --> C{Image cần tải từ registry?}
    C -->|Không| H[Runtime dùng image có sẵn]
    C -->|Có| D[Phân giải registry và xác thực]
    D --> E[Kết nối registry qua DNS và mạng]
    E --> F[Lấy manifest và các layer còn thiếu]
    F --> G[Lưu image và chuẩn bị filesystem]
    G --> H
    H --> I[Runtime tạo và khởi chạy container]
```

Các bước tải image được thực hiện trên node chạy Pod, không phải trên máy đang chạy `kubectl`. Do đó, việc máy quản trị tải image thành công không chứng minh worker node cũng có thể truy cập registry. Mỗi node cần có đường mạng, DNS, chứng thư và thông tin xác thực phù hợp.

Runtime có thể tái sử dụng layer đã tải trước đó. Nếu nhiều image dùng chung layer, lần tải tiếp theo thường chỉ cần lấy những layer còn thiếu. Tuy nhiên, việc image đã tồn tại trên một node không có nghĩa image có sẵn trên tất cả node trong cluster. Khi Pod được lập lịch sang node khác, node đó có thể phải tải image lại.

## Chính sách tải image

Trường `imagePullPolicy` trong container spec quy định khi nào kubelet yêu cầu runtime lấy hoặc kiểm tra image:

| Chính sách | Hành vi |
|---|---|
| `Always` | Mỗi lần container được khởi chạy, runtime phân giải image reference qua registry để xác định digest; các layer đã có trong cache vẫn có thể được tái sử dụng. |
| `IfNotPresent` | Chỉ tải image nếu image chưa có trên node. |
| `Never` | Không yêu cầu tải image; nếu node không có image phù hợp, container không thể khởi chạy. |

Nếu không khai báo `imagePullPolicy`, Kubernetes gán giá trị mặc định khi object được tạo:

- Nếu image reference không có tag hoặc dùng tag `latest`, mặc định là `Always`.
- Nếu dùng một tag khác `latest`, mặc định là `IfNotPresent`.
- Nếu khai báo digest mà không có tag, mặc định là `IfNotPresent`.

Giá trị mặc định được xác định khi object được tạo và không tự thay đổi chỉ vì sau đó người vận hành sửa image reference. Vì vậy, nên khai báo chính sách rõ ràng trong workload quan trọng thay vì dựa vào suy đoán về giá trị mặc định.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:v2.4.1
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
```

`IfNotPresent` phù hợp khi image được định danh bằng tag bất biến hoặc digest và cluster cần tận dụng cache trên node. Với tag có thể bị thay đổi, cache có thể khiến các node chạy nội dung khác nhau trong những lần tạo Pod khác nhau. `Always` giúp kiểm tra registry mỗi lần container khởi chạy, nhưng không buộc tải lại mọi layer nếu digest và layer đã có trong cache.

`Never` thường chỉ phù hợp với môi trường mà quy trình triển khai bảo đảm image đã được nạp trước trên đúng node. Nếu Pod có thể được scheduler đặt lên node bất kỳ, chính sách này dễ làm Pod thất bại vì thiếu image.

## Xác thực với registry riêng

Registry công khai có thể cho phép tải image mà không cần đăng nhập, nhưng registry riêng thường yêu cầu thông tin xác thực. Kubernetes hỗ trợ khai báo Secret kiểu `kubernetes.io/dockerconfigjson` hoặc `kubernetes.io/dockercfg`, sau đó tham chiếu Secret trong `imagePullSecrets`.

Ví dụ tạo Secret từ Docker config được chuẩn bị và bảo vệ trước đó:

```bash
kubectl create secret generic regcred \
  --namespace production \
  --from-file=.dockerconfigjson=/secure/path/config.json \
  --type=kubernetes.io/dockerconfigjson
```

File cấu hình phải có thông tin xác thực phù hợp với registry và được cung cấp qua quy trình quản lý bí mật của tổ chức. Không đưa password hoặc token trực tiếp vào manifest lưu trong Git, log build hay lệnh có thể bị ghi lại trong shell history. Base64 trong trường dữ liệu của Kubernetes Secret chỉ là cách biểu diễn, không phải mã hóa bí mật; cần cấu hình encryption at rest, RBAC và quy trình luân chuyển credential phù hợp.

Pod tham chiếu Secret trong cùng namespace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api
  namespace: production
spec:
  imagePullSecrets:
    - name: regcred
  containers:
    - name: api
      image: registry.example.com/private/api:v1.8.0
      imagePullPolicy: IfNotPresent
```

`imagePullSecrets` phải trỏ đến Secret trong namespace của Pod. Một Secret tồn tại ở namespace `default` sẽ không tự động dùng được cho Pod trong namespace `production`.

Nếu nhiều Pod trong namespace cùng dùng một registry, có thể cấu hình `imagePullSecrets` trên ServiceAccount mà workload sử dụng. Pod được tạo bằng ServiceAccount đó có thể nhận danh sách image pull secret tương ứng theo cơ chế admission của Kubernetes:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-runner
  namespace: production
imagePullSecrets:
  - name: regcred
```

Trong Pod template, chỉ định ServiceAccount:

```yaml
spec:
  serviceAccountName: workload-runner
  containers:
    - name: api
      image: registry.example.com/private/api:v1.8.0
```

Nếu Pod đã tồn tại trước khi cập nhật ServiceAccount, thay đổi ServiceAccount không nhất thiết tự sửa Pod đang chạy. Cần kiểm tra Pod template và tạo lại Pod khi muốn áp dụng cấu hình mới.

Một số nền tảng còn hỗ trợ kubelet credential provider hoặc tích hợp danh tính node với registry cloud. Cách này có thể tránh lưu credential tĩnh trong từng namespace, nhưng cấu hình và quyền truy cập phụ thuộc runtime, phiên bản Kubernetes và nhà cung cấp. Cần cấp quyền tải image ở mức tối thiểu cho danh tính mà node sử dụng.

## Những phụ thuộc cần có để tải image thành công

Tải image không chỉ phụ thuộc vào việc Secret có đúng hay không. Node phải hoàn thành nhiều bước trước khi container khởi chạy.

| Phụ thuộc | Điều cần kiểm tra | Dấu hiệu lỗi thường gặp |
|---|---|---|
| Image reference | Registry, repository, tag hoặc digest có chính xác và tồn tại không? | `manifest unknown`, `not found`. |
| Authentication | Credential có đúng, còn hạn và được cấp cho đúng registry không? | `unauthorized`, `authentication required`. |
| Authorization | Tài khoản có quyền pull repository hoặc project đó không? | `denied`, `forbidden`. |
| DNS | Node có phân giải được hostname registry không? | `no such host`, lỗi phân giải tên. |
| Kết nối mạng | Firewall, route, proxy và egress policy có cho phép kết nối đến registry không? | Timeout, connection refused, network unreachable. |
| TLS | Node có tin cậy CA của registry và thời gian hệ thống hợp lệ không? | `x509: certificate signed by unknown authority`, lỗi chứng thư hết hạn. |
| Dung lượng node | Filesystem chứa image có đủ dung lượng và inode không? | Lỗi ghi layer, hết dung lượng hoặc image garbage collection. |
| Kiến trúc CPU | Image có manifest phù hợp với kiến trúc node không? | `no matching manifest for ...`. |
| Giới hạn registry | Tài khoản hoặc địa chỉ IP có bị giới hạn tốc độ không? | HTTP `429 Too Many Requests`, throttling. |

Đối với registry nội bộ, cần kiểm tra thêm chứng thư CA, proxy, DNS nội bộ và đường mạng giữa mọi node pool. Một node có thể tải image thành công trong khi node khác thất bại vì subnet, security group, firewall hoặc cấu hình runtime khác nhau.

## Các lỗi tải image thường gặp

### `ErrImagePull`

Đây là trạng thái cho biết lần tải image gần nhất thất bại. Nguyên nhân cụ thể thường xuất hiện trong sự kiện của Pod. Hãy kiểm tra thông báo chi tiết để phân biệt lỗi tên image, xác thực, mạng, TLS hay giới hạn registry.

### `ImagePullBackOff`

Khi tải image thất bại, kubelet sẽ thử lại theo cơ chế backoff, tức tăng dần khoảng chờ giữa các lần thử. Trong thời gian đó, Pod có thể hiển thị `ImagePullBackOff`. Đây là trạng thái chờ thử lại sau một lỗi pull, không phải nguyên nhân gốc. Sửa đúng lỗi registry hoặc credential sẽ giúp lần thử tiếp theo thành công.

### `manifest unknown` hoặc `not found`

Thông báo này thường cho biết repository, tag hoặc digest không tồn tại hoặc không được registry công bố. Kiểm tra chính tả image reference, repository path, tag và kết quả build/push. Với tag thay đổi thường xuyên, xác minh pipeline đã push đúng tag trước khi rollout.

### `unauthorized` hoặc `denied`

Kiểm tra Pod có tham chiếu đúng `imagePullSecrets` không, Secret có ở cùng namespace không, cấu trúc Docker config có đúng không và token có quyền pull repository hay không. Token hết hạn hoặc chỉ có quyền push mà không có quyền pull cũng có thể gây lỗi.

### Lỗi DNS, timeout hoặc TLS

Kiểm tra DNS và kết nối từ node đến registry, proxy, firewall, route và CA tin cậy của container runtime. Nếu registry dùng CA nội bộ, cấu hình tin cậy phải có trên các node hoặc trong credential provider/runtime theo cách nền tảng hỗ trợ. Cài CA vào máy chạy `kubectl` không tự làm node tin cậy chứng thư đó.

### `no matching manifest`

Registry có thể chứa image chỉ dành cho một kiến trúc CPU, trong khi node dùng kiến trúc khác. Với cluster có cả `amd64` và `arm64`, nên build và push multi-platform image manifest list hoặc chọn image tương ứng với kiến trúc node. Nếu workload có ràng buộc kiến trúc cụ thể, có thể dùng node selector hoặc affinity để giới hạn nơi chạy.

### Throttling hoặc registry không sẵn sàng

Nhiều Pod khởi động đồng thời có thể tạo tải lớn lên registry hoặc chạm giới hạn pull. Có thể dùng registry mirror/cache gần cluster, điều chỉnh nhịp rollout, kiểm soát số lần khởi chạy đồng thời và phối hợp quota với nhà cung cấp registry. Mirror cần được đồng bộ và bảo vệ đúng cách; không được để mirror trở thành điểm phát tán image không đáng tin cậy.

## Chẩn đoán theo từng bước

Khi Pod không khởi chạy vì image, nên bắt đầu từ sự kiện Kubernetes và lần theo node thực thi.

```bash
# Xem Pod và node được gán
kubectl get pods -n production -o wide

# Xem thông báo chi tiết và các sự kiện của Pod
kubectl describe pod private-api -n production

# Xem các sự kiện mới nhất trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Kiểm tra ServiceAccount và image pull secret được khai báo
kubectl get pod private-api -n production -o yaml
kubectl get serviceaccount workload-runner -n production -o yaml

# Xác minh Secret tồn tại và đúng loại, không in nội dung credential
kubectl get secret regcred -n production -o jsonpath='{.type}'
```

Không nên in `.data` của Secret vào terminal hoặc gửi nội dung đó vào ticket/log. Nếu cần xác minh Docker config, hãy dùng quy trình kiểm tra được kiểm soát và không tiết lộ token.

Sau khi xác định node chạy Pod, kiểm tra tiếp log kubelet và container runtime trên node theo công cụ quản trị của nền tảng. Với cluster tự quản, có thể kiểm tra DNS, route, proxy, chứng thư và dung lượng filesystem trực tiếp trên node. Với cluster managed, một số thao tác truy cập node có thể bị giới hạn; khi đó dùng log/metric được cung cấp và hướng dẫn hỗ trợ của nhà cung cấp.

Một trình tự chẩn đoán thực tế:

1. Đọc `Events` để lấy thông báo lỗi pull đầy đủ.
2. Kiểm tra image reference và xác minh image tồn tại trong registry.
3. Nếu registry riêng, kiểm tra namespace, Secret, ServiceAccount và quyền pull.
4. Kiểm tra node có phân giải hostname và kết nối được đến registry qua TLS hay không.
5. Kiểm tra kiến trúc node, dung lượng đĩa, inode và giới hạn registry.
6. Sau khi sửa nguyên nhân, theo dõi Pod để xác nhận lần pull mới thành công và container chuyển sang trạng thái chạy.

## Tối ưu thời gian tải image và độ tin cậy rollout

Image lớn làm tăng thời gian tải, thời gian giải nén và lượng dung lượng cần dùng trên node. Khi rollout nhiều replica cùng lúc, các node có thể tải cùng một image, tạo đỉnh lưu lượng mạng và tải registry. Có thể cải thiện bằng các biện pháp sau:

- **Giảm kích thước image:** dùng base image phù hợp, multi-stage build, loại bỏ công cụ build và file không cần thiết khỏi image runtime.
- **Dùng digest:** cố định nội dung triển khai để các node chạy cùng image đã kiểm thử.
- **Dùng registry gần cluster:** đặt registry mirror hoặc cache trong cùng vùng mạng để giảm độ trễ và tải ra ngoài.
- **Điều tiết rollout:** cấu hình `maxSurge`, `maxUnavailable` phù hợp để hạn chế số Pod mới khởi chạy đồng thời.
- **Tận dụng cache có kiểm soát:** chọn `IfNotPresent` cho image bất biến; hiểu rõ node nào có cache và tránh phụ thuộc vào tag có thể thay đổi.
- **Chuẩn bị trước image khi cần:** với môi trường biên hoặc mạng hạn chế, có thể phân phối image đến node theo quy trình quản lý riêng trước khi triển khai workload.
- **Theo dõi tín hiệu:** đo thời gian pull, tỷ lệ lỗi, dung lượng image, dung lượng filesystem và số lần retry để phát hiện vấn đề trước khi rollout lớn.

Không nên dựa vào việc tải image trước trên một node nếu scheduler có thể đặt Pod lên node khác. Nếu dùng cơ chế pre-pull, cần đảm bảo tất cả node có thể nhận workload đều có đúng image và digest.

## Bảo mật chuỗi cung ứng image

Image được tải từ registry trở thành mã và filesystem chạy trong cluster. Vì vậy, bảo mật registry là một phần của bảo mật workload.

- Chỉ cấp quyền pull cho repository cần thiết và giới hạn credential theo namespace hoặc workload.
- Dùng token có thời hạn và luân chuyển credential định kỳ; ưu tiên danh tính workload/node hoặc credential provider khi nền tảng hỗ trợ.
- Quét image để phát hiện lỗ hổng và thiết lập chính sách chặn image không đạt yêu cầu trước khi triển khai.
- Xác minh chữ ký hoặc provenance của image nếu quy trình build và registry hỗ trợ.
- Ưu tiên digest để triển khai chính xác nội dung đã kiểm thử; quản lý tag theo quy ước phát hành rõ ràng.
- Hạn chế quyền ghi vào repository phát hành và ghi lại lịch sử push/pull phục vụ audit.

Pull thành công chỉ chứng minh node lấy được image; nó không chứng minh image an toàn hoặc đáng tin cậy. Việc kiểm tra nguồn gốc, chữ ký, lỗ hổng và quyền phát hành cần được thực hiện trong chuỗi CI/CD và chính sách admission phù hợp.

## Ghi nhớ

Kubernetes tải image trên node được gán cho Pod thông qua container runtime. Thành công phụ thuộc vào image reference, pull policy, cache, xác thực registry, DNS, mạng, TLS, dung lượng và kiến trúc CPU. `imagePullSecrets` cho phép Pod sử dụng credential của registry riêng; Secret phải nằm trong cùng namespace và được bảo vệ như dữ liệu nhạy cảm.

Khi gặp `ErrImagePull` hoặc `ImagePullBackOff`, hãy đọc sự kiện để tìm lỗi gốc rồi kiểm tra lần lượt image, quyền truy cập, kết nối node và điều kiện runtime. Dùng digest, image gọn, registry cache và rollout có kiểm soát để tăng tính tái lập và giảm thời gian khởi động. Đồng thời, xác minh nguồn gốc và bảo mật image trước khi cho phép workload chạy trong cluster.
