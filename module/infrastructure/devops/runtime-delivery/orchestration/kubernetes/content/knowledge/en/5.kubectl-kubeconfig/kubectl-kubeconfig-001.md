# Cấu trúc kubeconfig: cluster, user, context và namespace mặc định

Hãy hình dung một kỹ sư DevOps dùng cùng chiếc laptop để kiểm tra ứng dụng trên hai cluster Kubernetes: **staging** để thử nghiệm và **production** phục vụ khách hàng. Lệnh `kubectl get pods` rất ngắn, nhưng nó chỉ hữu ích khi chúng ta trả lời được các câu hỏi:

- `kubectl` đang gửi yêu cầu đến **API server nào**?
- Yêu cầu đó dùng **danh tính và thông tin xác thực nào**?
- Nếu không ghi `-n`, lệnh đang thao tác trong **namespace nào**?
- Chuyển từ staging sang production có làm thay đổi quyền truy cập và phạm vi thao tác không?

**Kubeconfig** là cấu hình phía máy khách trả lời các câu hỏi trên. Nó ghép thông tin kết nối cluster, thông tin xác thực của user và lựa chọn context để `kubectl` biết phải gửi yêu cầu Kubernetes API đi đâu và với danh tính nào. Hiểu cấu trúc kubeconfig là bước quan trọng trong chương **kubectl và kubeconfig**, trước khi triển khai Deployment, Service, kiểm tra networking, lưu trữ, scheduling, RBAC, autoscaling, theo dõi và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn.

> **Ý chính:** `cluster` mô tả **đích kết nối**; `user` mô tả **cách xác thực**; `context` liên kết cluster, user và namespace; `current-context` chỉ định context được chọn mặc định cho phiên thao tác với kubeconfig.

## 1. Kubeconfig là gì và không phải là gì?

Kubeconfig thường là tệp YAML có `apiVersion: v1` và `kind: Config`. `kubectl`, cùng các công cụ dựa trên thư viện Kubernetes client, có thể dùng cấu hình này để kết nối và xác thực với API server.

Một cấu hình có thể chứa **nhiều** cluster, user và context. Điều này cho phép sử dụng một bộ công cụ để làm việc với nhiều môi trường mà không cần thay đường dẫn máy chủ, chứng chỉ và namespace trong từng câu lệnh.

Kubeconfig **không** phải:

- Một đối tượng Pod, Deployment hay Service được tạo trong cluster bằng `kubectl apply`.
- Cơ sở dữ liệu chứa quyền RBAC: quyền được xác định từ danh tính đã xác thực và chính sách phía API server.
- Một bản sao cấu hình của toàn bộ control plane.
- Bằng chứng rằng kết nối đến cluster hiện còn hoạt động: các lệnh như `kubectl config get-contexts` có thể chỉ đọc cấu hình cục bộ.

Thông thường kubeconfig nằm ở `~/.kube/config`. Đây là đường dẫn quy ước, không bắt buộc: có thể chọn tệp khác bằng `--kubeconfig` hoặc biến môi trường `KUBECONFIG`.

### 1.1. Đường đi của một lệnh kubectl

~~~mermaid
flowchart TD
    A["kubectl get pods"] --> B["Nạp kubeconfig và các cờ lệnh"]
    B --> C["Chọn current-context<br/>hoặc --context"]
    C --> D["context.cluster → cấu hình API server"]
    C --> E["context.user → thông tin xác thực"]
    C --> F["context.namespace → namespace mặc định"]
    D --> G["Gửi yêu cầu HTTPS tới kube-apiserver"]
    E --> G
    F --> G
    G --> H["API server xác thực<br/>và kiểm tra RBAC"]
    H --> I["Trả kết quả hoặc mã lỗi"]
~~~

Trong sơ đồ, các cờ dòng lệnh có thể ghi đè phần lựa chọn mặc định. Với tài nguyên **cluster-scoped** như Node hoặc Namespace, tham số namespace không quyết định phạm vi của tài nguyên đó.

## 2. Bốn khái niệm cần phân biệt

| Thành phần | Vị trí trong kubeconfig | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- | --- |
| **Cluster** | Danh sách `clusters` | Kết nối API server nào và tin cậy chứng chỉ TLS ra sao? | `staging-cluster` |
| **User** | Danh sách `users` | Client dùng chứng chỉ, token hay plugin nào để xác thực? | `staging-operator` |
| **Context** | Danh sách `contexts` | Ghép cluster nào với user nào và namespace mặc định nào? | `staging-shop` |
| **Current context** | Trường `current-context` | Mặc định chọn context nào khi không có `--context`? | `staging-shop` |

**Namespace** không phải một danh sách đối tượng độc lập trong kubeconfig; nó là một giá trị có thể có tại `contexts[].context.namespace`. Namespace thật tồn tại ở phía cluster và được API server quản lý; ghi tên namespace vào kubeconfig **không tự tạo namespace**.

Tên của cluster, user và context ở bên trái các mục `name` là **bí danh trong cấu hình client**. Ví dụ, `user: staging-operator` không nhất thiết là một đối tượng `User` trong Kubernetes: Kubernetes không có kiểu API `User` thông thường để bạn tạo bằng một manifest đơn giản. Danh tính thực mà API server nhận được phụ thuộc chứng chỉ, token, OIDC, auth plugin hoặc cơ chế xác thực khác.

### 2.1. Tư duy “ba mũi tên”

~~~text
current-context: staging-shop
                    |
                    v
contexts[name=staging-shop]
    |                  |                   |
    v                  v                   v
cluster:            user:              namespace:
staging-cluster     staging-operator   shop-staging
    |                  |                   |
    v                  v                   v
API server + TLS    thông tin đăng nhập   phạm vi mặc định
~~~

**Một context chỉ là ánh xạ.** Nó không tạo cluster, không tạo tài khoản và không cấp quyền. Có thể tạo nhiều context sử dụng **cùng cluster** nhưng dùng các user hoặc namespace khác nhau; ngược lại có thể dùng cùng một user alias trên nhiều context nếu cơ chế xác thực tương thích.

## 3. Đọc một tệp kubeconfig hoàn chỉnh

Đây là **ví dụ minh họa**, với hostname và đường dẫn chứng chỉ giả định. Nó dùng hai cách xác thực để người học thấy rõ sự khác biệt, **không thể kết nối thật nếu chưa được cấu hình bằng thông tin hợp lệ**.

~~~yaml
apiVersion: v1
kind: Config
preferences: {}

clusters:
  - name: staging-cluster
    cluster:
      server: https://api.staging.example.invalid:6443
      certificate-authority: /path/to/staging-ca.crt
  - name: production-cluster
    cluster:
      server: https://api.production.example.invalid:6443
      certificate-authority: /path/to/production-ca.crt

users:
  - name: staging-operator
    user:
      client-certificate: /path/to/staging-client.crt
      client-key: /path/to/staging-client.key
  - name: production-operator
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: /path/to/trusted-auth-plugin
        interactiveMode: Never
        provideClusterInfo: false

contexts:
  - name: staging-shop
    context:
      cluster: staging-cluster
      user: staging-operator
      namespace: shop-staging
  - name: production-shop
    context:
      cluster: production-cluster
      user: production-operator
      namespace: shop-production

current-context: staging-shop
~~~

Theo ví dụ trên, khi chạy:

~~~bash
kubectl get pods
~~~

`kubectl` sẽ tìm `current-context: staging-shop`, lấy cluster alias `staging-cluster`, dùng `staging-operator` để xác thực, và nếu lệnh thao tác trên tài nguyên theo namespace thì sử dụng mặc định `shop-staging`. API server vẫn có quyền từ chối nếu tài khoản không được phép `list pods` hoặc namespace không tồn tại.

### 3.1. Cách đọc trường cluster

~~~yaml
- name: staging-cluster
  cluster:
    server: https://api.staging.example.invalid:6443
    certificate-authority: /path/to/staging-ca.crt
~~~

- `name`: bí danh dùng để context tham chiếu. Nó có thể khác tên cluster trên dịch vụ cloud.
- `server`: URL của Kubernetes API server, thông thường là HTTPS, có thể đi qua load balancer hoặc endpoint được quản lý.
- `certificate-authority`: đường dẫn tới chứng chỉ CA mà client dùng để kiểm tra chứng chỉ của API server.
- `certificate-authority-data`: một lựa chọn khác, chứa dữ liệu CA được mã hóa base64 ngay trong kubeconfig; nó vẫn biểu diễn dữ liệu chứng chỉ, không phải mật khẩu.
- `tls-server-name`: có thể xuất hiện khi cần xác định tên TLS dùng để kiểm tra chứng chỉ máy chủ trong trường hợp đặc biệt.

Chứng chỉ CA giúp client biết mình đang nói chuyện với API server được tin cậy. **Không bật `insecure-skip-tls-verify: true` để vượt qua lỗi chứng chỉ** trong vận hành bình thường: cách đó bỏ qua bước xác minh TLS quan trọng. Hãy sửa CA, endpoint hoặc tên máy chủ cho đúng.

Khi giá trị chứng chỉ/khóa dùng đường dẫn tệp, kubeconfig có thể tham chiếu đường dẫn tương đối theo vị trí tệp kubeconfig. Nếu di chuyển cấu hình sang máy khác mà không mang theo các tệp chứng chỉ/khóa tương ứng, việc xác thực hoặc kiểm tra TLS sẽ thất bại.

### 3.2. Cách đọc trường user

~~~yaml
- name: staging-operator
  user:
    client-certificate: /path/to/staging-client.crt
    client-key: /path/to/staging-client.key
~~~

`client-certificate` và `client-key` cung cấp chứng chỉ cùng khóa riêng của client. API server kiểm tra danh tính được xác thực theo cấu hình PKI/cơ chế xác thực tương ứng, rồi áp dụng chính sách quyền.

Những dạng cấu hình khác có thể gặp:

| Cơ chế | Trường thường thấy | Lưu ý thực tế |
| --- | --- | --- |
| Chứng chỉ client | `client-certificate`, `client-key` hoặc dữ liệu nhúng `*-data` | Cần giữ bí mật **khóa riêng**; chứng chỉ có thời hạn |
| Bearer token | `token` hoặc cơ chế cấp token khác | Token có thể hết hạn, bị thu hồi; không đưa vào log hay repository |
| External exec plugin | `user.exec.command`, `args`, `env` | Plugin được gọi để lấy credentials động; chỉ dùng plugin đáng tin cậy |
| Các cơ chế cloud/OIDC tích hợp | Thường thông qua `exec` hoặc công cụ đăng nhập của nhà cung cấp | Quy trình và thời gian sống credentials phụ thuộc nhà cung cấp |

**Exec plugin là mã thực thi:** một kubeconfig nhận từ nguồn không tin cậy có thể chứa `users[].user.exec.command`, khiến công cụ client chạy chương trình trên máy của bạn. Vì vậy phải kiểm tra nội dung kubeconfig trước khi dùng, chỉ chạy plugin do tổ chức hoặc nhà cung cấp tin cậy cung cấp, và bảo vệ môi trường phát triển.

Tên `production-operator` trong `users[].name` **không tự chứng minh** danh tính đã xác thực mang tên đó. Có thể kiểm tra danh tính được API server xác định bằng lệnh như `kubectl auth whoami` trên phiên bản cluster/client hỗ trợ, hoặc qua thông tin xác thực và audit log phù hợp.

### 3.3. Cách đọc trường context

~~~yaml
- name: staging-shop
  context:
    cluster: staging-cluster
    user: staging-operator
    namespace: shop-staging
~~~

Context là **liên kết ba giá trị**. `cluster` và `user` phải tham chiếu tới các alias tương ứng trong kubeconfig; `namespace` là giá trị tùy chọn.

Nếu xóa riêng dòng `namespace: shop-staging` trong context, các lệnh sử dụng tài nguyên theo namespace sẽ mặc định ở namespace tên **`default`**, trừ khi có lựa chọn khác trên dòng lệnh. Cách này không làm biến mất namespace `shop-staging` và không chuyển dữ liệu giữa các namespace.

Không nên đặt tên context quá mơ hồ như `dev` khi có nhiều tổ chức hoặc region. Quy ước tên rõ ràng, chẳng hạn `company-staging-eu-team-a`, giúp giảm nguy cơ thao tác nhầm môi trường. Tên dễ nhận biết chỉ là biện pháp hỗ trợ; người vận hành vẫn cần kiểm tra context trước những thay đổi quan trọng.

### 3.4. Cách đọc current-context

~~~yaml
current-context: staging-shop
~~~

Đây là **tên context được chọn mặc định**. Nếu dùng `kubectl config use-context production-shop`, giá trị này được thay thành `production-shop` trong cấu hình được ghi. Nó không trực tiếp sửa `server`, `user` hay `namespace` của hai context.

Nếu `current-context` rỗng hoặc tham chiếu một tên context không có trong cấu hình đã nạp, lệnh API không được cung cấp đủ thông tin để chọn context hợp lệ. Lỗi này khác với `403 Forbidden` do RBAC sau khi kết nối.

## 4. Namespace mặc định nằm ở đâu?

Namespace là phạm vi tổ chức tài nguyên bên trong **một cluster**. Ví dụ, hai namespace `shop-staging` và `shop-production` có thể chứa Deployment cùng tên `web` mà không xung đột tên ở cấp namespace. Không phải mọi loại tài nguyên đều có namespace; Node, Namespace, PersistentVolume và StorageClass là ví dụ **cluster-scoped**.

Kubeconfig xác định **namespace mặc định của context**; `kubectl` dùng nó khi lệnh cần namespace mà người vận hành không chỉ định namespace cụ thể.

### 4.1. Thứ tự ưu tiên của namespace

Với một lệnh thao tác **tài nguyên namespaced**:

1. `-n TEN_NAMESPACE` hoặc `--namespace=TEN_NAMESPACE` trên **lệnh hiện tại** có ưu tiên cao nhất.
2. Nếu không ghi cờ namespace, dùng `contexts[].context.namespace` của context được chọn.
3. Nếu context không có trường `namespace`, mặc định dùng namespace tên `default`.

Ví dụ context đang chọn `staging-shop` với namespace `shop-staging`:

| Lệnh | Phạm vi tìm Pod | Có sửa kubeconfig không? |
| --- | --- | --- |
| `kubectl get pods` | `shop-staging` | Không |
| `kubectl -n shop-production get pods` | `shop-production` trong **cluster hiện tại** | Không |
| `kubectl --namespace=default get pods` | `default` trong cluster hiện tại | Không |
| `kubectl get pods -A` | Các namespace mà danh tính có thể liệt kê trong cluster hiện tại | Không |
| `kubectl get nodes` | Node của cluster hiện tại; Node không thuộc namespace | Không |

Lưu ý `-A`/`--all-namespaces` là yêu cầu xem tài nguyên ở nhiều namespace, cần quyền tương ứng; nó không tạo một context mới. Với lệnh có `-A`, không nên đồng thời yêu cầu một namespace cụ thể.

### 4.2. Tên namespace trong context không phải giấy phép truy cập

Ví dụ, đổi namespace context từ `shop-staging` sang `kube-system` chỉ khiến một số lệnh mặc định truy vấn `kube-system`. API server vẫn áp dụng RBAC. Nếu danh tính không được phép đọc Secret ở `kube-system`, yêu cầu sẽ bị từ chối, dù kubeconfig đã trỏ namespace đó.

Một khác biệt khác: **namespace trong kubeconfig không làm thay đổi DNS namespace của các Pod đã chạy**. DNS search suffix trong Pod do cấu hình mạng/DNS của Pod và namespace nơi Pod được tạo quyết định, không dựa vào context của máy tính đang chạy `kubectl`.

## 5. Xác định kubectl đang nạp kubeconfig nào

Trước khi phân tích context, cần biết **tệp nào đang được nạp**. Theo cách dùng thông thường:

| Cách chỉ định | Ý nghĩa |
| --- | --- |
| `kubectl --kubeconfig=/path/to/config.yaml ...` | Dùng đúng tệp được chỉ định cho lệnh đó |
| Biến môi trường `KUBECONFIG` | Nạp danh sách tệp theo cú pháp phân tách của hệ điều hành và hợp nhất theo quy tắc kubeconfig |
| Không có hai lựa chọn trên | Dùng đường dẫn mặc định `~/.kube/config` |

Ví dụ trên shell Unix:

~~~bash
echo "$KUBECONFIG"
ls -l ~/.kube/config
kubectl config current-context
kubectl config get-contexts
~~~

Trên PowerShell, xem biến môi trường bằng:

~~~powershell
$env:KUBECONFIG
kubectl config current-context
kubectl config get-contexts
~~~

Không cần in toàn bộ kubeconfig chứa credentials để kiểm tra context.

### 5.1. Khi KUBECONFIG chứa nhiều tệp

Trên Linux/macOS, danh sách tệp trong `KUBECONFIG` thường phân tách bằng **dấu hai chấm** (`:`), còn trên Windows bằng **dấu chấm phẩy** (`;`).

~~~bash
# Ví dụ minh họa trên Linux/macOS
export KUBECONFIG="$HOME/.kube/staging.yaml:$HOME/.kube/production.yaml"
kubectl config get-contexts
~~~

~~~powershell
# Ví dụ minh họa trên Windows PowerShell
$env:KUBECONFIG = 'C:\Users\Alice\.kube\staging.yaml;C:\Users\Alice\.kube\production.yaml'
kubectl config get-contexts
~~~

Khi hợp nhất nhiều kubeconfig, cấu hình sử dụng **giá trị đầu tiên gặp được cho các khóa trùng tên** theo thứ tự tệp (các quy tắc chi tiết còn áp dụng cho ánh xạ, context và giá trị lựa chọn). Không nên trông đợi tệp sau “ghi đè hết” thông tin của tệp trước. Nếu hai tệp cùng định nghĩa context `staging` trỏ tới cluster khác nhau, có thể dẫn tới kết quả bất ngờ.

**Thực hành tốt:** đặt tên cluster/user/context phân biệt rõ môi trường và kiểm tra kết quả hợp nhất bằng `kubectl config get-contexts`, `kubectl config view`. Với thay đổi cấu hình, luôn xác định rõ tệp nguồn sẽ được ghi, nhất là khi `KUBECONFIG` trỏ tới nhiều tệp.

## 6. Các lệnh quan sát cấu hình an toàn

### 6.1. Liệt kê context và đọc context đang hoạt động

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
~~~

Ví dụ bảng `get-contexts`:

~~~text
CURRENT   NAME              CLUSTER              AUTHINFO              NAMESPACE
*         staging-shop      staging-cluster      staging-operator      shop-staging
          production-shop   production-cluster   production-operator   shop-production
~~~

Các cột:

- `CURRENT` có dấu `*` trước context đang chọn.
- `NAME` là alias của context.
- `CLUSTER` và `AUTHINFO` là alias được context tham chiếu.
- `NAMESPACE` là namespace mặc định nếu được khai báo; cột trống thường có nghĩa fallback `default`.

`kubectl config view --minify` hiển thị phần cấu hình liên quan tới context đang chọn, hữu ích khi muốn xem endpoint và liên kết cấu hình. Lệnh này vẫn là **đọc kubeconfig cục bộ**; nó không xác nhận API server có đáp ứng hay không.

### 6.2. Lấy một giá trị cụ thể bằng JSONPath

~~~bash
kubectl config view --minify -o jsonpath='{.current-context}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.cluster}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.user}'
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
~~~

Với `--minify`, phần cấu hình liên quan context hiện tại được giữ lại, nên các phần tử tương ứng nằm ở vị trí đầu của danh sách. Nếu namespace không được khai báo, lệnh JSONPath đọc `namespace` có thể trả **chuỗi rỗng**; khi đó namespace hiệu lực cho lệnh namespaced thông thường là `default`.

Khi cần xem cả cấu hình, dùng:

~~~bash
kubectl config view
~~~

**Cảnh báo về dữ liệu nhạy cảm:** tránh đưa `kubectl config view --raw` hoặc bản `--flatten` chứa dữ liệu thông tin xác thực vào ticket, terminal log, ảnh chụp màn hình hoặc Git repository. Tùy lựa chọn lệnh và dữ liệu gốc, các kết quả này có thể làm lộ token, khóa riêng hoặc dữ liệu chứng chỉ được nhúng. Cần giới hạn người đọc, xử lý như bí mật và che thông tin trước khi chia sẻ.

## 7. Chuyển context và namespace đúng mục đích

### 7.1. Chuyển context mặc định

~~~bash
kubectl config get-contexts
kubectl config use-context staging-shop
kubectl config current-context
~~~

`use-context` thay đổi giá trị `current-context` được lưu trong kubeconfig. Những lệnh `kubectl` sau đó không ghi `--context` sẽ dùng context mới. Nếu đang làm việc đồng thời với nhiều cluster trong nhiều terminal, đây là lý do phải kiểm tra context trước thao tác thay đổi tài nguyên.

Với một lệnh nhất thời, dùng `--context` thay vì chuyển mặc định:

~~~bash
kubectl --context=production-shop get namespaces
kubectl --context=staging-shop get deployments -n shop-staging
~~~

Hai lệnh này **không sửa `current-context`**. Chúng chỉ chọn context cho mỗi lần thực thi. `kubectl --context=production-shop -n shop-staging get deployments` có nghĩa truy vấn namespace `shop-staging` **trên production-cluster** trong ví dụ; cờ `-n` không chọn lại cluster. Đây là lỗi thao tác rất dễ gặp nếu nhầm lẫn namespace với môi trường.

### 7.2. Đổi namespace mặc định của context hiện tại

~~~bash
kubectl config current-context
kubectl config set-context --current --namespace=shop-staging
kubectl config get-contexts
~~~

`config set-context --current --namespace=...` cập nhật trường namespace của **context đang chọn trong kubeconfig**. Lệnh này không tạo namespace, không thay đổi danh tính và không sửa các Pod đang chạy.

Nếu chỉ cần kiểm tra tạm trong namespace khác, ưu tiên:

~~~bash
kubectl -n shop-production get pods
~~~

Cách dùng `-n` tránh để lại thay đổi mặc định gây bất ngờ ở lệnh tiếp theo.

### 7.3. Tạo một context mới với cùng cluster và user

Giả sử đã có `staging-cluster` và `staging-operator` trong kubeconfig, ta có thể tạo context dành riêng cho namespace `shop-qa`:

~~~bash
kubectl config set-context staging-shop-qa \
  --cluster=staging-cluster \
  --user=staging-operator \
  --namespace=shop-qa
kubectl config get-contexts
~~~

Đây là ví dụ cú pháp cho shell Unix; trong PowerShell có thể viết cùng lệnh trên **một dòng**:

~~~powershell
kubectl config set-context staging-shop-qa --cluster=staging-cluster --user=staging-operator --namespace=shop-qa
~~~

Lệnh chỉ sửa cấu hình client; nó không tạo namespace `shop-qa` và không cấp quyền cho `staging-operator`. Chỉ sử dụng context này để gọi API khi namespace và quyền truy cập đã được chuẩn bị.

### 7.4. Tập trung kiểm tra trước lệnh ghi

Trước các lệnh có thể thay đổi cluster như `apply`, `delete`, `scale` hoặc `rollout restart`, hãy xác nhận:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
kubectl get namespace shop-staging
kubectl auth can-i create deployments -n shop-staging
~~~

`kubectl get namespace` và `kubectl auth can-i` là lệnh **gọi API server**, vì vậy chúng có thể thất bại do mạng, chứng chỉ, credentials hoặc RBAC; đây lại là bằng chứng hữu ích trước khi triển khai. Cần nhớ `can-i` chỉ đánh giá quyền theo thông tin và thuộc tính yêu cầu được mô tả, không đảm bảo mọi webhook admission hay chính sách khác sẽ cho phép thao tác thực tế.

## 8. Bài thực hành độc lập: xem và chỉnh kubeconfig mẫu

Mục tiêu: quan sát quan hệ cluster–user–context–namespace và thay context **trong một tệp thử nghiệm riêng** để không ảnh hưởng cấu hình đang sử dụng. Phần này chỉ cần công cụ `kubectl`; **không cần cluster thật** để thực hiện các lệnh `kubectl config` bên dưới.

### 8.1. Tạo tệp kubeconfig thử nghiệm

Tạo file `kubeconfig-lab.yaml` với nội dung:

~~~yaml
apiVersion: v1
kind: Config
preferences: {}
clusters:
  - name: lab-east
    cluster:
      server: https://east.example.invalid:6443
  - name: lab-west
    cluster:
      server: https://west.example.invalid:6443
users:
  - name: lab-reader
    user:
      token: DUMMY-NOT-A-REAL-TOKEN
contexts:
  - name: lab-east-dev
    context:
      cluster: lab-east
      user: lab-reader
      namespace: dev
  - name: lab-east-qa
    context:
      cluster: lab-east
      user: lab-reader
      namespace: qa
  - name: lab-west-dev
    context:
      cluster: lab-west
      user: lab-reader
      namespace: dev
current-context: lab-east-dev
~~~

Các địa chỉ `example.invalid` và token là **dữ liệu giả** để đọc cấu trúc, không phải endpoint hoặc credentials dùng được. Bài lab cố ý bỏ qua CA vì không thực hiện kết nối API; khi dùng cluster thật phải thiết lập cơ chế tin cậy TLS phù hợp. Đừng chạy `kubectl get pods` dựa trên file này và kỳ vọng kết nối thật. `users[].user.token` được dùng trong ví dụ để dễ nhận diện; môi trường production nên dùng quy trình xác thực bảo mật và vòng đời token phù hợp.

### 8.2. Quan sát ba context

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
kubectl --kubeconfig=./kubeconfig-lab.yaml config view --minify
~~~

Kỳ vọng:

1. Có ba context: `lab-east-dev`, `lab-east-qa`, `lab-west-dev`.
2. Dấu `*` ở `lab-east-dev`.
3. `lab-east-dev` và `lab-east-qa` dùng **cùng** cluster/user nhưng namespace khác.
4. `lab-east-dev` và `lab-west-dev` có **cùng** namespace tên `dev` nhưng là **hai cluster khác nhau**.

### 8.3. Đổi context và thay namespace trong tệp lab

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config use-context lab-west-dev
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
kubectl --kubeconfig=./kubeconfig-lab.yaml config set-context --current --namespace=qa
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts
~~~

Bạn cần quan sát:

- `current-context` đổi sang `lab-west-dev`.
- Sau `set-context --current --namespace=qa`, context `lab-west-dev` có namespace mặc định `qa`.
- Bí danh vẫn là `lab-west-dev`: **tên context không bắt buộc phải phản ánh chính xác namespace hiện tại**. Đây là lý do việc đặt tên rõ ràng và xem lại cấu hình sau khi đổi rất quan trọng.
- Context `lab-east-dev` và `lab-east-qa` giữ nguyên liên kết nếu không được sửa.

### 8.4. Phân biệt context được lưu và override cho một lệnh

~~~bash
kubectl --kubeconfig=./kubeconfig-lab.yaml config get-contexts lab-east-qa
kubectl --kubeconfig=./kubeconfig-lab.yaml config current-context
~~~

Lệnh thứ nhất đọc thông tin một context cụ thể, còn lệnh thứ hai cho biết `current-context` **được lưu trong tệp**. Các lệnh `kubectl config` này không gọi API và không mô phỏng việc override bằng `--context` trong một lệnh gọi API.

Trong môi trường có cluster thật và quyền đọc, cú pháp override có thể là (thay `staging-shop` và namespace bằng giá trị đã kiểm chứng từ kubeconfig thật):

~~~bash
kubectl --context=staging-shop -n shop-staging get pods
kubectl config current-context
~~~

Lệnh đầu chọn context và namespace **chỉ cho lượt gọi API đó**; lệnh sau vẫn in giá trị `current-context` được lưu trong kubeconfig hiện hành. Với bài lab offline, dừng ở bước quan sát `config get-contexts`: đừng thử kết nối API giả và diễn giải lỗi kết nối là lỗi cấu trúc kubeconfig.

**Không cần** dùng các lệnh `delete-context` hoặc xóa kubeconfig thực để làm bài. Sau bài tập, tệp `kubeconfig-lab.yaml` là dữ liệu giả và có thể giữ lại để đối chiếu hoặc xóa bằng công cụ quản lý file cục bộ khi không còn cần thiết.

## 9. Sự khác nhau giữa lỗi kubeconfig, xác thực và RBAC

Một lệnh `kubectl get pods` thất bại có thể do nhiều nguyên nhân ở các lớp khác nhau. Trước khi sửa, hãy xác định **lỗi xuất hiện ở bước nào**:

~~~mermaid
flowchart TD
    A["kubectl gọi API"] --> B{"Đọc được kubeconfig<br/>và chọn context?"}
    B -->|Không| C["Kiểm tra tệp, alias, current-context"]
    B -->|Có| D{"Kết nối HTTPS tới<br/>API server?"}
    D -->|Không| E["server URL, DNS, firewall, proxy, TLS CA"]
    D -->|Có| F{"Xác thực hợp lệ?"}
    F -->|Không - 401| G["token/cert hết hạn, exec plugin, IAM/OIDC"]
    F -->|Có| H{"RBAC cho phép?"}
    H -->|Không - 403| I["Role/ClusterRole, binding, namespace"]
    H -->|Có| J["Truy vấn resource và namespace"]
~~~

| Triệu chứng thường gặp | Ý nghĩa khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| `current-context is not set` hoặc context không tồn tại | Chưa chọn context hợp lệ | `kubectl config get-contexts` và `current-context` |
| `no configuration has been provided` | Chưa nạp được cấu hình dùng được | `--kubeconfig`, `KUBECONFIG`, `~/.kube/config` |
| `connection refused`, `i/o timeout` | Endpoint không tới được hoặc API server không phản hồi | `clusters[].cluster.server`, mạng/VPN, firewall, trạng thái API server |
| `x509: certificate signed by unknown authority` | Không tin cậy chuỗi chứng chỉ TLS của API server | CA, endpoint và chứng chỉ máy chủ; không tắt TLS verification |
| `Unauthorized` hoặc HTTP `401` | Credentials thiếu, không hợp lệ hoặc hết hạn | Token, client cert, exec login, đồng bộ thời gian |
| `Forbidden` hoặc HTTP `403` | Danh tính đã được nhận diện nhưng yêu cầu không được phép; có thể do authorizer/policy | `kubectl auth can-i`, binding, namespace, audit |
| `namespaces "X" not found` hoặc không thấy Pod | Namespace hoặc tên tài nguyên sai; đôi khi truy vấn nhầm cluster | Context, namespace, `kubectl get ns`, `-n` |
| Plugin auth lỗi | Command `exec` thiếu hoặc không trả credential hợp lệ | Tên binary/đường dẫn, phiên bản plugin, login và quyền chạy |

Lưu ý các mã HTTP và thông báo có thể được bọc trong lỗi client hoặc proxy; cần đọc toàn bộ thông báo và xác định nơi phát sinh. Trên cluster quản lý theo IAM/cloud provider, một số lỗi xác thực có thể hiện dưới dạng thông báo riêng.

### 9.1. Quy trình khoanh vùng lệnh get pods thất bại

1. **Đọc cấu hình cục bộ:** `kubectl config current-context`, `get-contexts`, `view --minify`. Xác nhận cluster alias, server, user alias và namespace.
2. **Kiểm tra kết nối API:** `kubectl --request-timeout=10s cluster-info` hoặc lệnh đọc phù hợp. Nếu lỗi DNS/TLS/timeout, chưa cần suy đoán RBAC.
3. **Kiểm tra xác thực:** nếu HTTP 401 hoặc plugin auth lỗi, xác minh cơ chế đăng nhập và thời hạn token/chứng chỉ theo quy trình được cấp.
4. **Kiểm tra quyền:** `kubectl auth can-i list pods -n TEN_NAMESPACE`, đồng thời bảo đảm đang dùng context đúng. Kết quả `no` thường cần xử lý RBAC/IAM bởi người có thẩm quyền.
5. **Kiểm tra tài nguyên và namespace:** `kubectl -n TEN_NAMESPACE get pods`, `kubectl get namespace TEN_NAMESPACE`. Namespace không tồn tại khác với namespace trống.

Không sử dụng kubeconfig với quyền cluster-admin để “chạy thử cho nhanh” khi chỉ cần quyền `get/list`. Quyền tối thiểu làm giảm thiệt hại nếu context bị chọn nhầm hoặc credentials bị lộ.

## 10. Quản lý kubeconfig an toàn trong vận hành

Kubeconfig thường là **tài sản nhạy cảm**: đôi khi chứa token, client-key, dữ liệu chứng chỉ, đường dẫn đến credentials hoặc lệnh auth plugin có thể thực thi. Cần tuân thủ các nguyên tắc:

### 10.1. Bảo vệ dữ liệu xác thực

- Không commit kubeconfig chứa thông tin xác thực vào Git, không gửi toàn bộ nội dung lên chat công khai, issue tracker hoặc tài liệu chia sẻ.
- Giới hạn quyền đọc tệp. Trên Unix, có thể dùng `chmod 600 ~/.kube/config` cho tệp riêng cá nhân nếu đúng với chính sách hệ thống; trên Windows quản lý ACL thích hợp.
- Dùng token ngắn hạn, cơ chế exec/OIDC/cloud IAM hoặc chứng chỉ có quy trình cấp/thu hồi phù hợp khi hạ tầng hỗ trợ.
- Không chia sẻ kubeconfig có quyền admin để mọi thành viên tiện sử dụng; dùng danh tính riêng và RBAC theo vai trò.
- Khi thu hồi nhân sự, mất thiết bị hoặc lộ credentials, cần thu hồi/luân chuyển thông tin xác thực thực tế; chỉ xóa tệp kubeconfig **không** làm token hoặc chứng chỉ đã cấp hết hiệu lực.

### 10.2. Đọc kỹ kubeconfig từ nguồn ngoài

Trước khi dùng tệp mới, kiểm tra ít nhất:

1. `clusters[].cluster.server` có trỏ tới API server đúng của tổ chức không?
2. `certificate-authority` hoặc `certificate-authority-data` đến từ nguồn đáng tin cậy không?
3. `users[].user.exec.command` có gọi chương trình không mong muốn không?
4. Tệp có chứa token hoặc khóa riêng cần bảo vệ không?
5. Context mặc định có đang trỏ tới production hoặc cluster khác với kỳ vọng không?

Không chạy `kubectl` với kubeconfig không đáng tin cậy trước khi rà soát: exec plugin có thể bị gọi trong quá trình tạo client và lấy thông tin xác thực.

### 10.3. Quy tắc trước khi thay đổi workload

Ví dụ thao tác cập nhật Deployment có thể ảnh hưởng người dùng:

~~~bash
kubectl config current-context
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
kubectl --context=staging-shop -n shop-staging get deployment web
kubectl --context=staging-shop -n shop-staging rollout status deployment/web
~~~

Xác nhận context và namespace tường minh trong những thao tác quan trọng; trước khi `apply` hoặc `delete`, xem diff hoặc kế hoạch thay đổi theo quy trình của đội. Chọn đúng context mới chỉ là điều kiện ban đầu; phải kiểm tra thêm trạng thái workload, quyền và tác động đến người dùng.

## 11. Kết nối với Pod, Deployment, Service và những bài học tiếp theo

Lựa chọn kubeconfig xuất hiện trong gần như mọi thao tác Kubernetes:

- **Triển khai workload:** `kubectl apply -f deployment.yaml` sẽ tạo hoặc sửa tài nguyên trên **cluster và namespace hiệu lực**. Manifest có `metadata.namespace` riêng có thể ảnh hưởng cách chọn namespace, vì vậy cần đọc manifest và xử lý xung đột namespace một cách tường minh.
- **Quan sát:** `kubectl get pods` chỉ liệt kê Pod trong namespace được chọn; có thể thấy “No resources found” dù Pod nằm ở namespace khác.
- **Service và DNS:** Service namespaced có tên DNS nội bộ phụ thuộc namespace mà **Service thực sự tồn tại**, không dựa vào namespace mặc định trên laptop.
- **Scheduling:** Node là cluster-scoped; `kubectl get nodes` không dùng namespace của context để lọc node.
- **Lưu trữ:** PVC là namespaced, trong khi PersistentVolume và StorageClass là cluster-scoped. Sai namespace có thể khiến Pod không thấy PVC cần mount.
- **RBAC:** quyền có thể giới hạn theo namespace hoặc toàn cluster. Chuyển context chỉ thay cách client gửi danh tính/phạm vi; không tự cấp quyền.
- **Autoscaling:** HPA là namespaced và gắn với scale target trong namespace. Kiểm tra nhầm namespace khiến HPA hoặc Deployment cần tìm dường như “biến mất”.

### Trường hợp dễ nhầm: manifest có metadata.namespace

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: shop-production
spec:
  # ... phần spec được lược bỏ trong ví dụ
~~~

Đây chỉ là **đoạn YAML minh họa**, không phải Deployment đủ trường để apply. Nó biểu thị rằng tài nguyên đã khai báo namespace `shop-production`, độc lập với tên context. Khi dùng `kubectl -n` mà manifest lại chỉ định một namespace khác, hành vi/kiểm tra của lệnh tùy thao tác và phiên bản; Kubernetes thường phát hiện xung đột namespace đối với thao tác đọc/ghi manifest. **Quy tắc an toàn:** không trông chờ một cờ ghi đè im lặng namespace có sẵn trong file; thống nhất namespace ở manifest và lệnh trước khi triển khai.

## 12. Bài tập tự đánh giá

1. Trong kubeconfig, `clusters[].cluster.server`, `users[].user` và `contexts[].context` khác nhau ở nhiệm vụ nào? Vì sao context cần tham chiếu cả cluster lẫn user?
2. Context `team-a` trỏ tới `cluster-x`, user `readonly`, namespace `dev`. Lệnh `kubectl -n qa get pods` sẽ truy vấn cluster nào và namespace nào? Nó có thay namespace của context hay không?
3. Hai context `dev-a` và `dev-b` có cùng cluster/user nhưng namespace khác nhau. Có thể kết luận đây là hai cluster khác nhau không? Vì sao?
4. Bạn chạy `kubectl get pods` và nhận “No resources found”. Hãy đưa ra bốn bước xác minh context, namespace, RBAC và sự tồn tại của Pod trước khi kết luận cluster trống.
5. Khi namespace không được khai báo trong context, namespace mặc định là gì? Lệnh `kubectl get nodes` có bị namespace này giới hạn không?
6. Một kubeconfig tải từ Internet có `user.exec.command` chạy file lạ. Bạn nên xử lý thế nào và vì sao lệnh `kubectl config view --raw` không phù hợp để dán lên kênh trao đổi chung?
7. So sánh `kubectl config use-context production-shop` và `kubectl --context=production-shop get pods` về tác động lên cấu hình lưu trên đĩa.
8. Một kỹ sư cấu hình namespace mặc định thành `kube-system` nhưng vẫn nhận `Forbidden` khi truy vấn Secret. Vì sao đổi namespace không giải quyết được lỗi này?
9. Khi `KUBECONFIG` trỏ tới nhiều tệp có context trùng tên, điều gì cần được kiểm tra để tránh chọn sai cluster?
10. Vì sao lỗi `x509: certificate signed by unknown authority` phải được chẩn đoán ở lớp TLS thay vì chỉnh RoleBinding?

### Gợi ý đối chiếu

- Câu 1: cluster là đích và TLS; user là cơ chế xác thực; context ghép đích, danh tính, namespace.
- Câu 2: vẫn là `cluster-x`, namespace `qa` cho lệnh hiện tại; kubeconfig không bị sửa.
- Câu 3: không; namespace là phân vùng bên trong một cluster.
- Câu 4: `current-context`/`get-contexts`, namespace của context, quyền `can-i`, thử namespace tường minh hoặc `-A` nếu được phép.
- Câu 5: `default`; Node là cluster-scoped.
- Câu 6: rà soát nguồn và lệnh exec, chỉ dùng plugin tin cậy; `--raw` có thể bộc lộ credential.
- Câu 7: `use-context` ghi `current-context`; `--context` chỉ áp dụng cho lần chạy đó.
- Câu 8: namespace chỉ chọn phạm vi; RBAC vẫn từ chối danh tính thiếu quyền.
- Câu 9: thứ tự tệp và quy tắc hợp nhất, bí danh context/cluster/user, endpoint và current-context hiệu lực.
- Câu 10: client chưa xác minh được chứng chỉ phía API server; thay RoleBinding không sửa CA hoặc tên TLS.

## 13. Checklist làm việc hằng ngày với kubectl

| Trước thao tác | Lệnh/kiểm tra | Điều cần xác nhận |
| --- | --- | --- |
| Xác định context | `kubectl config current-context` | Đúng môi trường dự kiến |
| Xác định endpoint | `kubectl config view --minify` | Cluster alias/server hợp lệ và tin cậy |
| Xác định namespace | `kubectl config get-contexts` hoặc dùng `-n` | Đúng namespace ứng dụng |
| Kiểm tra kết nối | `kubectl --request-timeout=10s cluster-info` | API server truy cập được |
| Kiểm tra quyền | `kubectl auth can-i VERB RESOURCE -n NAMESPACE` | Danh tính được phép thực hiện thao tác cần thiết |
| Kiểm tra đối tượng | `kubectl -n NAMESPACE get RESOURCE NAME` | Tài nguyên tồn tại và trạng thái khớp kỳ vọng |
| Thay đổi có kiểm soát | Thêm `--context` và `-n` tường minh ở thao tác nhạy cảm | Giảm nhầm cluster/namespace |

Với các lệnh chạy trong automation, nên **chỉ định kubeconfig/context/namespace rõ ràng** qua cấu hình pipeline hoặc tham số, lưu credentials trong hệ thống quản lý bí mật và kiểm tra quyền tối thiểu. Không phụ thuộc vào context tình cờ còn lại từ phiên terminal trước.

## Ghi nhớ

Kubeconfig là bản đồ kết nối của công cụ Kubernetes client: **`cluster` chọn đích API và thông tin TLS; `user` cung cấp cơ chế xác thực; `context` ghép cluster, user và namespace mặc định; `current-context` chọn context dùng khi không ghi override.** Với tài nguyên namespaced, `-n` ưu tiên hơn namespace trong context, và nếu context không có namespace thì mặc định là `default`. Context chỉ là cấu hình phía client; danh tính thực, quyền RBAC, sự tồn tại của namespace, tình trạng API server và trạng thái workload vẫn phải được kiểm chứng ở cluster. Kiểm tra context và namespace trước mỗi thay đổi quan trọng là một thói quen nhỏ giúp vận hành Kubernetes chính xác và an toàn.
