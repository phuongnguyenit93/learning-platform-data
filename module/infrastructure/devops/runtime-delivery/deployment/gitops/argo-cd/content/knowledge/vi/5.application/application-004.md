# Cấu hình destination bằng tên cluster hoặc địa chỉ API server

`spec.destination` của Application xác định nơi Argo CD đối chiếu và triển khai tài nguyên. Bạn có thể chọn cluster bằng tên đã đăng ký trong Argo CD hoặc bằng địa chỉ Kubernetes API server. Hiểu hai cách tham chiếu này giúp tránh chọn nhầm môi trường, phân biệt lỗi cấu hình với lỗi kết nối và kiểm tra đúng giới hạn của AppProject.

Bài này dùng một cluster lab đã được Argo CD quản lý. Bạn sẽ xác định tên và API URL của cluster, viết destination theo hai cách tương đương và kiểm tra rằng chúng cùng chỉ đến một đích. Các tên context và URL trong ví dụ là dữ liệu minh họa cần thay bằng giá trị thực tế.

## 1. Phân biệt các tên và địa chỉ trước khi cấu hình

Một môi trường thường có nhiều tên chứa chữ “cluster” hoặc “server”, nhưng chúng phục vụ các vai trò khác nhau:

| Giá trị | Ví dụ minh họa | Được dùng ở đâu? |
| --- | --- | --- |
| Địa chỉ Argo CD API/UI | `argocd.example.com` | CLI đăng nhập vào Argo CD, trình duyệt mở UI |
| Context trong kubeconfig của bạn | `lab-admin-context` | `kubectl --context ...`, đầu vào cho thao tác đăng ký cluster |
| Tên cluster Argo CD biết | `lab-east` | `spec.destination.name` |
| Kubernetes API URL Argo CD biết | `https://k8s-lab.example.com:6443` | `spec.destination.server` |
| Namespace workload | `gitops-demo` | `spec.destination.namespace` |

Kubeconfig context kết hợp thông tin cluster, danh tính truy cập và namespace mặc định cho client Kubernetes. Context là cấu hình phía client; tên context trên laptop không tự trở thành tên cluster mà mọi hệ thống cùng biết. [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)

Ví dụ, context `lab-admin-context` có thể trỏ tới cluster được Argo CD đặt tên `lab-east`. Bạn dùng context để quản trị qua kubectl, nhưng Application chọn `name: lab-east`. Dùng tên sai vẫn sai dù hai tên có vẻ cùng mô tả một môi trường.

Một điểm dễ nhầm khác: cờ CLI toàn cục `--server` chọn **Argo CD server** mà CLI gọi tới; cờ `--dest-server` trong lệnh tạo/sửa Application chọn **Kubernetes API server đích**. Địa chỉ UI Argo CD không được đặt vào `spec.destination.server`.

## 2. Hai cách biểu diễn cùng một cluster đích

Giả sử danh sách cluster của Argo CD có đúng một đăng ký:

```text
SERVER                                      NAME
https://k8s-lab.example.com:6443              lab-east
```

Đây là phần trích minh họa hai cột liên quan, không phải đầu ra bắt buộc giống mọi phiên bản.

### 2.1. Chọn bằng tên đã đăng ký

```yaml
spec:
  destination:
    name: lab-east
    namespace: gitops-demo
```

Argo CD tìm cluster có tên `lab-east`, lấy thông tin kết nối của cluster đó rồi sử dụng namespace đã khai báo. Tên này là một tham chiếu tới đăng ký cluster, không phải DNS được truy vấn trực tiếp để tìm Kubernetes API.

### 2.2. Chọn bằng API server URL

```yaml
spec:
  destination:
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

Argo CD tra cluster theo API URL. Khai báo URL không tự đăng ký một cluster mới, không tạo credentials và không cấp quyền Kubernetes. Hãy dùng URL mà Argo CD đã biết; cùng một cluster có thể có nhiều địa chỉ mạng nhưng không vì vậy mọi địa chỉ đều là khóa tham chiếu thay thế hợp lệ. Cấu trúc destination được mô tả tại [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 2.3. Chọn đúng một trường định danh cluster

Trong một destination của Application, khai báo **một trong hai** `name` hoặc `server`. Cả hai cùng có giá trị gây lỗi; bỏ trống cả hai cũng không cung cấp đủ đích. Không điền hai trường để yêu cầu Argo CD đối chiếu chéo hoặc dùng một trường làm dự phòng.

Với cách dùng tên, tên không tồn tại hoặc cùng tên khớp nhiều cluster đều khiến Argo CD không phân giải được một đích duy nhất. Đây là hành vi thể hiện trong hàm phân giải destination của mã nguồn chính thức. [Destination resolution trong Argo CD](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/util/argo/argo.go)

Ví dụ cấu hình cần sửa:

```yaml
spec:
  destination:
    name: lab-east
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

Dù tên và URL ở đây có thể mô tả cùng một cluster, Application vẫn cần chọn một cách tham chiếu. Xóa hẳn trường không dùng sẽ làm cấu hình rõ ràng hơn để review.

## 3. Xác định cluster Argo CD đang biết

### 3.1. Xem danh sách trước khi viết YAML

Với CLI đã đăng nhập đúng Argo CD server và tài khoản có quyền xem cluster:

```bash
argocd cluster list
```

Ghi lại tên, server URL và thông tin trạng thái của cluster lab. Không suy ra đích chỉ từ context kubectl hiện tại. Nếu Argo CD server đang đăng nhập khác môi trường bạn mong đợi, một tên quen thuộc có thể tham chiếu một đăng ký hoàn toàn khác. Lệnh hỗ trợ nhiều định dạng xuất nếu bạn cần xem chi tiết. [argocd cluster list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_list/)

Có thể xem một cluster theo tên hoặc URL:

```bash
argocd cluster get lab-east
argocd cluster get https://k8s-lab.example.com:6443
```

Chỉ đọc các trường cần xác nhận; không đưa thông tin xác thực hoặc bản xuất chứa dữ liệu nhạy cảm vào tài liệu công khai. Hai truy vấn trên phải mô tả cùng cluster trong tình huống lab. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/)

### 3.2. Nếu cluster chưa được đăng ký

Đăng ký cluster là bước quản trị riêng. Một cách thông thường là sử dụng context kubeconfig:

```bash
kubectl config get-contexts
argocd cluster add lab-admin-context --name lab-east
```

Lệnh đầu liệt kê các context cục bộ; hãy kiểm tra thông tin context trước khi dùng context đó. [kubectl config get-contexts](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/kubectl_config_get-contexts/)

Lệnh `cluster add` có thể cài các tài nguyên và quyền cần thiết trên cluster đích; đây không phải thao tác chỉ thêm một tên hiển thị. Người thực hiện cần quyền thích hợp và phải dùng quy trình đăng ký được đội vận hành chấp nhận. Nếu cluster đã được quản lý, không chạy lại lệnh để thử sửa lỗi destination. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/)

Cờ `--name lab-east` đặt tên đăng ký trong Argo CD. Nếu dùng đăng ký theo namespace hoặc cơ chế xác thực cloud, các lựa chọn và quyền cần được cấu hình theo môi trường. Hãy xem `argocd cluster add --help`; không sao chép thêm cờ cấp quyền rộng khi bài thực hành chỉ cần đọc và chọn một đích đã có. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/)

### 3.3. Đăng ký khai báo cũng có tên và server

Khi quản trị khai báo, thông tin cluster thường nằm trong Kubernetes Secret có nhãn `argocd.argoproj.io/secret-type: cluster` ở namespace Argo CD. Trong dữ liệu Secret, `name` là tên cluster, `server` là API URL và `config` chứa cấu hình kết nối/xác thực. Tên Kubernetes object của Secret không phải mặc nhiên là `destination.name`.

Một đăng ký còn có thể giới hạn namespace hoặc phạm vi project. Các giới hạn đó tiếp tục có tác dụng sau khi Application đã tìm được cluster; chọn đúng tên không tự mở rộng quyền. Bài này không yêu cầu xuất toàn bộ Secret hay chép credentials vào manifest Application. [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters)

## 4. Chọn tên hay URL trong cấu hình của đội?

Hai cách chọn cùng một đăng ký sẽ dùng cùng thông tin kết nối và danh tính Kubernetes của đăng ký đó. Chúng không phải hai chế độ cấp quyền khác nhau.

| Tiêu chí review | Theo `name` | Theo `server` |
| --- | --- | --- |
| Đọc ý nghĩa môi trường | Có thể rõ với quy ước như `lab-east`, `prod-west` | Cần biết URL thuộc môi trường nào |
| Phụ thuộc cấu hình Argo CD | Cần tên đúng và duy nhất | Cần URL đăng ký đúng |
| Khi đổi tên đăng ký | Cần kiểm tra các Application tham chiếu tên | Không phụ thuộc tên hiển thị nếu URL giữ nguyên |
| Khi đổi endpoint | Cần kiểm tra lại ánh xạ tên và thông tin đăng ký | Cần cập nhật tham chiếu URL cùng đăng ký và chính sách liên quan |
| Nguy cơ vận hành | Tên bị tái sử dụng hoặc ánh xạ sai | Sao chép nhầm URL hoặc URL không dùng được từ Argo CD |

Bảng là cách đánh giá cấu hình để review, không phải bảo đảm thay endpoint tự động thành công. Một alias đọc dễ hơn vẫn cần quy trình quản lý tên. Một URL tường minh vẫn cần mạng, chứng chỉ, credentials và quyền phù hợp.

Nếu dùng tên, hãy đặt quy ước có môi trường/vùng rõ ràng và xem việc đổi ánh xạ là thay đổi có tác động tới ứng dụng. Nếu dùng URL, nên lấy từ danh sách đăng ký đã kiểm chứng và quản lý đồng bộ với cấu hình cluster. Không chọn một cách chỉ vì muốn vượt qua lỗi project hoặc lỗi TLS.

## 5. Địa chỉ API phải dùng được từ phía Argo CD

### 5.1. Laptop kết nối được chưa chứng minh controller kết nối được

Luồng cần xét gồm:

```text
CLI hoặc trình duyệt của bạn -> Argo CD API
Argo CD ở cluster quản lý -> Kubernetes API của cluster đích
```

Hai chặng có đường mạng và chứng chỉ riêng. VPN trên laptop có thể cho phép bạn chạy kubectl, trong khi Pod Argo CD không có route tới endpoint riêng của cluster đích. Tương tự, `localhost` trong kubeconfig lab có thể chỉ đúng API qua một cổng trên laptop, nhưng từ trong Pod nó chỉ trỏ về chính môi trường mạng của Pod.

Nếu destination chọn bằng tên, controller vẫn phải dùng API URL ở đăng ký cluster. Cách dùng tên không giải quyết DNS, firewall hay route sai.

Khi điều tra, đọc thông báo cluster/Application và log phù hợp, rồi kiểm tra kết nối từ môi trường chạy các thành phần Argo CD liên quan. Tài liệu FAQ có hướng dẫn kiểm tra cluster Secret và thử cấu hình kết nối trong môi trường Argo CD. [Argo CD cluster troubleshooting](https://argo-cd.readthedocs.io/en/stable/faq/#argo-cd-is-unable-to-connect-to-my-cluster-how-do-i-troubleshoot-it)

### 5.2. Cluster tại chỗ có địa chỉ đặc biệt quen thuộc

Với cluster đang chạy Argo CD, cấu hình thông thường có đích tại chỗ:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

Địa chỉ này là Kubernetes Service nội bộ của **cluster chạy Argo CD**; nó không có nghĩa “cluster mà kubectl trên máy tôi đang chọn”. Bạn có thể thấy tên `in-cluster` trong danh sách đăng ký. Nếu muốn dùng tên đó, hãy xác nhận nó thực sự có trong instance và được cho phép; quản trị viên có thể tắt cấu hình in-cluster. [Cluster Management — in-cluster](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/#removing-a-cluster)

Không thay URL của cluster từ xa bằng `kubernetes.default.svc` chỉ vì endpoint từ xa đang lỗi. Điều đó có thể đổi hẳn nơi triển khai sang cluster quản lý.

### 5.3. TLS và credentials thuộc đăng ký kết nối

Nếu lỗi là chứng chỉ không được tin cậy, hostname không khớp hoặc credentials hết hiệu lực, sửa cấu hình kết nối ở nơi quản lý cluster. Application destination không có trường để gắn bearer token hay CA theo từng đoạn YAML đích.

Cờ `--insecure` của Argo CD CLI liên quan kiểm tra chứng chỉ trên chặng CLI gọi Argo CD server. Không suy ra thêm cờ đó sẽ sửa việc controller tin cậy chứng chỉ Kubernetes API của cluster đích. Cần phân biệt chặng lỗi trước khi thay cấu hình.

## 6. Namespace và AppProject vẫn giới hạn nơi triển khai

### 6.1. Namespace Application khác namespace workload

Với Application lưu tại `metadata.namespace: argocd` và destination là `lab-east`/`gitops-demo`:

- Object Application tồn tại trong namespace `argocd` trên cluster quản lý.
- Workload được tạo trên cluster `lab-east`, theo namespace của manifest và cấu hình render/đích.
- Khi kiểm tra workload bằng kubectl, bạn phải chọn context của `lab-east`, không chỉ thêm `-n gitops-demo` trên một context bất kỳ.

`destination.namespace` bổ sung namespace cho tài nguyên namespaced chưa có namespace trong manifest. Nó không ghi đè mọi `metadata.namespace` đã được render và không giới hạn tài nguyên cluster-scoped vào một namespace. Định nghĩa API nêu rõ hành vi này. [ApplicationDestination API type](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/types.go)

Nếu namespace chưa có, bạn có thể cấp sẵn theo quy trình nền tảng, quản lý manifest Namespace hoặc dùng `CreateNamespace=true` khi phù hợp. Chỉ ghi tên namespace trong destination chưa khiến namespace được tạo ngay khi lưu Application. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace)

### 6.2. Project cho phép tổ hợp cluster và namespace

Ví dụ một phần AppProject chỉ cho phép đích lab:

```yaml
spec:
  destinations:
    - server: https://k8s-lab.example.com:6443
      namespace: gitops-demo
```

Đây là fragment minh họa để đọc rule, không phải AppProject đầy đủ để apply. Project còn cần nguồn và quyền loại tài nguyên phù hợp. Quy tắc cho phép và từ chối destination được áp dụng cùng nhau; một destination cần được cho phép và không bị rule từ chối chặn. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Chọn Application bằng `name: lab-east` vẫn được phân giải về cluster cụ thể trước khi kiểm tra project. Vì vậy một rule dựa trên server của cluster vẫn liên quan; dùng tên không phải đường vòng để bỏ kiểm tra URL hoặc namespace. Mã nguồn kiểm tra project dùng cluster đã phân giải với thông tin tên và server của nó. [AppProject destination permission](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/app_project_types.go)

Ngoài project, danh tính Argo CD dùng trên Kubernetes đích vẫn phải đủ quyền. Destination hợp lệ trong project chưa bảo đảm có quyền tạo Deployment, Service, Namespace hay CRD.

## 7. Manifest Application hoàn chỉnh cho lab

Điều kiện của ví dụ:

1. `lab-east` là tên duy nhất của cluster có API URL minh họa ở trên.
2. Repository của bạn có `apps/first-web` trên nhánh `main`, chứa workload lab chưa khai báo namespace.
3. Namespace `gitops-demo` đã được tạo trên cluster đích.
4. Project `default` hiện cho phép nguồn, cluster/namespace và loại tài nguyên của lab; Argo CD đọc được repository và có quyền trên cluster.

Thay URL repository rồi lưu thành `first-web-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    name: lab-east
    namespace: gitops-demo
```

Ví dụ không bật automated sync để bạn đọc lại đích và diff trước khi triển khai. Nếu chọn URL, thay **toàn bộ phần destination** bằng:

```yaml
  destination:
    server: https://k8s-lab.example.com:6443
    namespace: gitops-demo
```

Hai phiên bản là hai lựa chọn cho cùng Application, không phải hai Application cùng quản lý bộ workload. Khi muốn thử cách tham chiếu còn lại, giữ nguyên cluster vật lý và namespace đã xác minh; đừng tiện thể chuyển sang một môi trường khác.

## 8. Chọn đích qua CLI hoặc UI

### 8.1. CLI dùng các cờ destination riêng

Nếu bạn muốn tạo Application qua CLI thay vì apply YAML, chọn một trong hai lệnh sau sau khi thay repository và đích thực tế:

```bash
argocd app create first-web --app-namespace argocd --project default --repo https://github.com/your-org/gitops-demo.git --revision main --path apps/first-web --dest-name lab-east --dest-namespace gitops-demo
```

Hoặc:

```bash
argocd app create first-web --app-namespace argocd --project default --repo https://github.com/your-org/gitops-demo.git --revision main --path apps/first-web --dest-server https://k8s-lab.example.com:6443 --dest-namespace gitops-demo
```

Không chạy cả hai để tạo hai lần, và không dùng lệnh create như cách đổi đích tùy tiện cho Application đã tồn tại. `--dest-name`, `--dest-server`, `--dest-namespace` tương ứng với các trường đích; `--app-namespace` là namespace lưu Application. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

CLI cũng có `argocd app set` để thay các trường này. Nếu cấu hình Application được quản lý từ Git hoặc ApplicationSet, nên sửa nguồn khai báo đang quản lý nó và đọc lại object sau khi controller xử lý. Thay trực tiếp có thể bị nguồn quản lý ghi đè. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

### 8.2. UI chọn cluster đã có rồi kiểm tra cấu hình lưu

Trong phần tạo/sửa Application, chọn cluster đích đã đăng ký và namespace workload. Nhãn và bố cục UI có thể khác theo phiên bản, vì vậy kiểm tra lại phần YAML hoặc chi tiết Application sau khi lưu. Bạn cần biết lựa chọn trong UI đã tạo `name` hay `server`, và giá trị đó đang trỏ về đăng ký nào.

Đừng chỉ dựa vào tên “production” hoặc màu hiển thị. Đối chiếu cluster, namespace và project với yêu cầu thay đổi trước khi bắt đầu một operation sync.

## 9. Thực hành kiểm chứng hai cách tham chiếu

### Bước 1: Lập bảng ánh xạ của lab

Từ thông tin đã được đội vận hành xác nhận, ghi:

| Thông tin | Giá trị cần ghi |
| --- | --- |
| Instance Argo CD | Server/instance bạn đang sử dụng |
| Cluster đích | Tên Argo CD và API URL tương ứng |
| Context kiểm tra workload | Context kubectl trỏ đúng cluster đích |
| Namespace workload | `gitops-demo` hoặc namespace lab được cấp |
| Project | Project cho phép nguồn và đích |
| Nguồn quản lý Application | File Git, ApplicationSet hoặc cấu hình lab trực tiếp |

Xem project nếu cần kiểm tra rule, với quyền phù hợp:

```bash
argocd proj get default -o yaml
```

Project `default` có thể đã bị giới hạn, nên phải đọc cấu hình thực tế. [argocd proj get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_get/)

### Bước 2: Lưu manifest dùng tên

Trong lab quản lý Application trực tiếp, chọn context cluster chứa Argo CD. `argo-control-context` dưới đây là chỗ giữ chỗ phải thay:

```bash
kubectl --context argo-control-context apply --dry-run=server -f first-web-application.yaml
kubectl --context argo-control-context apply -f first-web-application.yaml
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

Dry-run của Kubernetes không chứng minh Argo CD kết nối được cluster đích. Sau khi lưu, hãy đọc conditions, destination và kết quả quan sát. Khi workload chưa tồn tại và chưa sync, `OutOfSync` có thể là kết quả bình thường của cấu hình manual; lỗi phân giải destination hoặc kết nối cần được xử lý riêng. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### Bước 3: Thay bằng URL của chính cluster đó

Trong cùng file, bỏ `name`, thêm `server` bằng đúng API URL đã ghi ở bước 1; giữ nguyên tên Application, namespace workload, nguồn và project. Review diff rồi apply và đọc lại như bước 2. Với Application do Git quản lý, thực hiện thay đổi qua nguồn Git và quy trình của lab.

Kết quả cần xác nhận: cả hai cấu hình đều phân giải về cùng cluster; project vẫn chấp nhận cùng namespace; không có lỗi do thiếu cluster, trùng tên hoặc cùng khai báo hai trường.

Bài tập này kiểm chứng cách chọn đích, chưa phải chứng nhận workload đã chạy. Khi tiếp tục sync, còn cần review manifest/diff, theo dõi operation rồi kiểm tra tài nguyên trên context **cluster đích**. Chỉ nhìn Application lưu thành công chưa đủ.

## 10. Khoanh vùng lỗi theo lớp

| Dấu hiệu | Điều cần kiểm tra trước |
| --- | --- |
| Destination có cả name và server | Giữ một trường định danh trong Application |
| Không tìm thấy tên cluster | Tên đăng ký, instance Argo CD, quyền xem và danh sách cluster |
| Tên khớp nhiều cluster | Làm rõ ánh xạ; chọn URL chính xác hoặc sửa quy ước tên qua quy trình quản trị |
| Không tìm được cluster theo URL | URL đăng ký thực tế, scheme/host/port; không chỉ kiểm tra DNS |
| Project không cho phép đích | Cluster đã phân giải, namespace, rule cho phép/từ chối và phạm vi cluster |
| DNS, timeout, connection refused | Đường mạng từ Argo CD tới API đích, endpoint, proxy, firewall |
| Lỗi x509 phía Kubernetes API | CA, hostname/SNI, chứng chỉ và cấu hình TLS của đăng ký cluster |
| Unauthorized hoặc Forbidden | Phân biệt credentials hết hiệu lực với thiếu quyền Kubernetes |
| Namespace không tồn tại | Namespace được cấp trước hay cơ chế tạo namespace khi sync |
| Không thấy Pod ở namespace đã chọn | Context kubectl, namespace thực tế trong manifest render và kết quả operation |

Một lỗi repository hoặc render có thể xuất hiện trên cùng Application dù destination đúng. Đọc message cụ thể và lần theo lớp lỗi; không chuyển cluster để thử khắc phục một lỗi thuộc nguồn.

Nếu dự định đổi destination sang **cluster khác**, hãy coi đó là một thay đổi triển khai riêng. Cần kiểm tra API/CRD đích, quyền, tài nguyên dùng chung, dữ liệu, traffic và cách xử lý tài nguyên ở đích cũ. Sửa một trường tham chiếu không tự chuyển dữ liệu hay tự xác nhận rằng đích cũ đã được dọn đúng.

Sau bài này, bạn nên xác định được ba điều từ một Application: cluster được tham chiếu theo tên hay URL; tham chiếu đó phân giải về đăng ký nào; project và kết nối có cho phép làm việc tại namespace đích hay không. Đó là bằng chứng cần có trước khi đưa một lần sync tới cluster thực tế.
