# Chuẩn bị cluster thử nghiệm, namespace và công cụ truy cập

## Mục tiêu bài học

Sau bài này, bạn có thể chuẩn bị một môi trường Kubernetes thử nghiệm có tên rõ ràng, xác nhận context và quyền cài đặt, tạo namespace quản lý Argo CD, kiểm tra công cụ truy cập và xác định các đường mạng cần thiết trước khi cài thành phần Argo CD.

Bài thuộc chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Kết quả cần đạt là một nền tảng sẵn sàng cho các bài thực hành Application, Helm/Kustomize và GitOps. Các lệnh dưới đây là hướng dẫn để người học chạy trong môi trường của mình; ví dụ chính dùng kind và Docker, với cluster tên `argocd-lab`.

## 1. Chọn mô hình lab vừa đủ cho mục tiêu

Ở giai đoạn đầu, một cluster có thể đồng thời là nơi cài Argo CD và nơi chạy ứng dụng thử nghiệm. Tách namespace giúp phân biệt thành phần quản lý với workload.

```mermaid
flowchart LR
    HOST[Máy thực hành: kubectl, argocd CLI, trình duyệt] --> API[Kubernetes API của lab]
    subgraph LAB[Cluster argocd-lab]
        API --> NSARGO[Namespace argocd: nơi sẽ cài Argo CD]
        API --> NSAPP[Namespace demo-app: nơi sẽ chạy ứng dụng]
    end
    NSARGO -->|Sau khi cài: đọc cấu hình| GIT[Git repository thử nghiệm]
    LAB -->|Tải image khi cần| REG[Container registry]
```

Chỉ cần chọn một môi trường phù hợp:

| Lựa chọn | Phù hợp khi | Điều cần chuẩn bị |
| --- | --- | --- |
| kind | Muốn cluster local dễ tạo lại bằng container | Container runtime và công cụ kind |
| minikube | Muốn môi trường local có nhiều tùy chọn driver/add-on | Driver được hỗ trợ và tài nguyên máy |
| Kubernetes local của công cụ desktop | Đã có sẵn môi trường hoạt động | Xác nhận context và phiên bản |
| Cluster sandbox từ tổ chức | Cần thực hành trong mạng hoặc hạ tầng dùng chung | Quyền được cấp và ranh giới tài nguyên rõ ràng |

Không cần tạo tất cả các loại cluster. Các bước từ kiểm tra `kubectl` trở đi vẫn có thể áp dụng cho sandbox khác, sau khi thay context đúng.

Lab ban đầu có thể dùng kiểu cài Argo CD không HA. Đây là lựa chọn để học và đánh giá; cấu hình production cần thiết kế sẵn sàng cao và vận hành riêng. [Các kiểu cài Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

## 2. Chuẩn bị công cụ và xác định vai trò

| Công cụ | Vai trò | Mức cần thiết trong bài |
| --- | --- | --- |
| `kubectl` | Truy cập Kubernetes API, tạo namespace và kiểm tra tài nguyên | Bắt buộc |
| kind | Tạo cluster cho luồng ví dụ | Bắt buộc nếu chọn kind |
| Docker | Chạy các node container của ví dụ kind | Bắt buộc cho luồng kind/Docker |
| `argocd` CLI | Truy cập API Argo CD sau khi cài server | Chuẩn bị sẵn để dùng tiếp |
| Trình duyệt | Truy cập giao diện Argo CD | Cần cho bài thực hành UI |
| Git | Quản lý cấu hình và kiểm tra source ở máy người học | Cần cho các bước làm việc local với repository |
| Helm/Kustomize | Render hoặc kiểm tra cấu hình local | Cài khi đi tới bài tương ứng |

Cài binary đúng hệ điều hành và kiến trúc CPU từ nguồn chính thức, đặt trong `PATH`, rồi mở terminal mới nếu vừa đổi `PATH`. Tài liệu Kubernetes có hướng dẫn riêng cho Windows, macOS và Linux. [Cài công cụ Kubernetes](https://kubernetes.io/docs/tasks/tools/), [cài kind](https://kind.sigs.k8s.io/docs/user/quick-start/).

Kiểm tra công cụ:

```bash
kubectl version --client
kind version
docker version
git --version
argocd version --client
```

Nếu chưa dùng Git hoặc Argo CD CLI trong bước hiện tại, có thể hoàn thiện hai công cụ này trước bài cần đến chúng. `argocd version --client` chỉ kiểm tra client, không yêu cầu đã có Argo CD server hoặc đã đăng nhập. [Tham chiếu lệnh version](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/).

Với Windows và Docker Desktop, ví dụ kind cần môi trường container Linux phù hợp. Nếu làm việc qua WSL, cần thống nhất terminal nào chứa binary, kubeconfig và kết nối runtime; không suy rằng binary cài ở một môi trường chắc chắn xuất hiện trong mọi terminal khác.

## 3. Chọn phiên bản trước khi tạo cluster

Có ba phiên bản cần ghi nhận:

```text
Kubernetes của cluster
kubectl trên máy thực hành
Argo CD dự định cài, cùng CLI phù hợp
```

Kubernetes hỗ trợ `kubectl` lệch tối đa một minor version so với `kube-apiserver`, với điều kiện bổ sung khi API server có nhiều phiên bản. [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/).

Argo CD công bố bảng Kubernetes được kiểm thử cho từng dòng phiên bản. Hãy chọn một tổ hợp trong tài liệu của bản Argo CD dự định dùng. Không mặc định rằng bản Kubernetes mới nhất bất kỳ đều là lựa chọn thích hợp cho một bản Argo CD cũ. [Tested versions của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

Với kind, node image xác định phiên bản Kubernetes. Luồng nhanh có thể dùng image mặc định của bản kind đã chọn nếu tổ hợp đó phù hợp. Khi cần tái tạo chính xác, ghi lại bản kind, node image và phiên bản Argo CD; nếu chỉ dùng tham chiếu di động thì lần tạo sau có thể khác lần trước.

Các lệnh tạo cluster trong bài dùng mặc định của kind để tránh gắn tài liệu với một node image đã cũ. Trước khi thực hành, đối chiếu image đó với tổ hợp bạn đã chọn; có thể thêm `--image` bằng node image hợp lệ theo release của kind. [Chọn image cho cluster kind](https://kind.sigs.k8s.io/docs/user/quick-start/).

## 4. Tạo cluster local bằng kind

Trước tiên kiểm tra Docker đã chạy được ở terminal hiện tại:

```bash
docker info
kind get clusters
```

`docker version` chỉ hiển thị được phần client nhưng báo không kết nối được daemon thì chưa đủ để tạo cluster. Hãy xử lý runtime trước khi đi tiếp.

Nếu chưa có cluster tên `argocd-lab`, tạo bằng:

```bash
kind create cluster --name argocd-lab --wait 120s
```

Lệnh tạo tài nguyên local và cập nhật cấu hình truy cập cluster. `--wait` yêu cầu chờ control plane sẵn sàng trong khoảng thời gian chỉ định; thời gian tải image và tốc độ máy có thể khiến quá trình thực tế khác nhau. [Tạo cluster kind](https://kind.sigs.k8s.io/docs/user/quick-start/).

Tên context thông dụng được kind tạo cho cluster này là:

```text
kind-argocd-lab
```

Nếu cluster đã tồn tại, kiểm tra và sử dụng lại khi phù hợp với bài học; không cần tạo một cluster thứ hai cùng mục đích. Nếu dùng sandbox khác, ghi nhận context thay cho `kind-argocd-lab` trong các lệnh tiếp theo.

## 5. Xác nhận context và tình trạng cluster

Chạy các lệnh chỉ đọc:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context kind-argocd-lab cluster-info
kubectl --context kind-argocd-lab get nodes -o wide
kubectl --context kind-argocd-lab get pods -A
```

Tiêu chí cơ bản:

- API cluster phản hồi.
- Các node cần sử dụng có trạng thái `Ready`.
- Những thành phần hệ thống thiết yếu đang hoạt động, không lặp lỗi kéo dài.
- Bạn nhận diện được cluster này qua context và API endpoint.

Có thể chờ node sẵn sàng bằng:

```bash
kubectl --context kind-argocd-lab wait --for=condition=Ready nodes --all --timeout=120s
```

`Ready` của node là điều kiện cần, chưa chứng minh mọi luồng mạng, quyền và cấu hình cài đặt đều đúng. Vì vậy vẫn cần các bước tiếp theo.

Bài dùng `--context` rõ ràng để các lệnh không phụ thuộc vào context vừa được một công cụ khác thay đổi. Nếu muốn đổi context mặc định cho phiên làm việc, có thể dùng `kubectl config use-context`, nhưng vẫn cần nhận diện đúng cluster trước thao tác ghi.

## 6. Kiểm tra tài nguyên còn khả dụng

Argo CD cần tài nguyên cho các thành phần quản lý, bên cạnh control plane, thành phần hệ thống và ứng dụng demo. Kích thước cần thiết thay đổi theo kiểu cài, resource requests, số ứng dụng và mức độ render; không có một con số máy tối thiểu áp dụng cho mọi lab.

Với cluster kind một node, có thể kiểm tra:

```bash
kubectl --context kind-argocd-lab describe node argocd-lab-control-plane
kubectl --context kind-argocd-lab get events -A --sort-by=.lastTimestamp
```

Đọc các phần Capacity/Allocatable, tài nguyên đã được yêu cầu và điều kiện như MemoryPressure hoặc DiskPressure nếu xuất hiện. Nếu dùng tên node khác, lấy tên từ `get nodes` thay vì sao chép nguyên ví dụ.

Khi chạy local, phải xét cả tài nguyên được cấp cho container runtime hoặc máy ảo của nó. Máy host còn RAM không có nghĩa môi trường chạy node container đã được cấp đủ RAM. Đừng tiếp tục cài khi node đang chịu áp lực tài nguyên rõ ràng rồi quy mọi lỗi Pending/OOM về Argo CD.

Lệnh `kubectl top` chỉ dùng được khi có hệ thống metrics phù hợp; không cần cài thêm metrics-server chỉ để chạy các bước chuẩn bị cơ bản trong bài.

## 7. Tạo namespace quản lý và namespace workload

Dùng `argocd` làm namespace cài đặt giúp các ví dụ ban đầu nhất quán. Dùng namespace `demo-app` cho workload để phân biệt nơi chạy ứng dụng với nơi chạy bộ điều khiển.

Trước khi tạo, kiểm tra:

```bash
kubectl --context kind-argocd-lab get namespace argocd
kubectl --context kind-argocd-lab get namespace demo-app
```

Nếu một namespace chưa tồn tại, tạo namespace đó:

```bash
kubectl --context kind-argocd-lab create namespace argocd
kubectl --context kind-argocd-lab create namespace demo-app
```

Nếu nhận `AlreadyExists`, kiểm tra lại đối tượng hiện có thay vì xóa nó để lệnh chạy lại thành công. Xóa namespace có tác động tới các tài nguyên bên trong, không phải cách làm sạch vô hại.

Có thể thể hiện cùng ý định bằng manifest trong repository lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd
---
apiVersion: v1
kind: Namespace
metadata:
  name: demo-app
```

Chọn cách khai báo phù hợp quy trình học; không cần tạo hai lần. Namespace tổ chức tài nguyên có namespace, nhưng không phải mọi tài nguyên Kubernetes đều nằm trong namespace. CRD và ClusterRole là ví dụ tài nguyên cluster scoped. [Namespaces Walkthrough](https://kubernetes.io/docs/tutorials/cluster-management/namespaces-walkthrough/).

Kiểm tra kết quả:

```bash
kubectl --context kind-argocd-lab get namespace argocd demo-app
```

Hai namespace cần ở trạng thái thích hợp để tạo tài nguyên, không đang `Terminating` từ một lần thực hành dở trước đó.

## 8. Kiểm tra quyền trước khi cài Argo CD

Có namespace chưa có nghĩa bạn có đủ quyền cài mọi thành phần. Kiểu cài tiêu chuẩn có thể bao gồm CRD, RBAC cluster scoped và tài nguyên trong namespace. Tài khoản chỉ được tạo Deployment ở một namespace thường chưa đủ.

Các kiểm tra quyền ban đầu:

```bash
kubectl --context kind-argocd-lab auth can-i create namespaces
kubectl --context kind-argocd-lab auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl --context kind-argocd-lab auth can-i create clusterroles.rbac.authorization.k8s.io
kubectl --context kind-argocd-lab auth can-i create clusterrolebindings.rbac.authorization.k8s.io
kubectl --context kind-argocd-lab -n argocd auth can-i create deployments.apps
kubectl --context kind-argocd-lab -n argocd auth can-i create services
kubectl --context kind-argocd-lab -n argocd auth can-i create secrets
```

`kubectl auth can-i` kiểm tra một hành động theo cơ chế phân quyền Kubernetes. [Tham chiếu auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Đây là các phép kiểm tra sơ bộ, không phải chứng minh toàn bộ manifest sẽ được chấp nhận: quá trình apply còn cần những verb khác, quyền bind/escalate khi liên quan và phải qua admission policy. Nếu dùng sandbox của tổ chức, xác định phần nào được quản trị viên chuẩn bị và phần nào bạn được cài.

Đối với cluster local do chính bạn tạo, quyền thường thuận tiện cho việc học. Cần giữ ranh giới giữa quyền của tài khoản cài đặt và quyền vận hành lâu dài khi học tới môi trường dùng chung.

## 9. Chuẩn bị các đường mạng và nguồn dữ liệu

| Thành phần cần kết nối | Mục đích |
| --- | --- |
| Máy thực hành → Kubernetes API | `kubectl`, kiểm tra và cài tài nguyên |
| Máy thực hành → nơi phát hành công cụ/manifests | Tải binary và dữ liệu cài đặt |
| Node/runtime → registry | Tải image của Argo CD và ứng dụng |
| Pod repo-server sau khi cài → Git/chart/dependency | Đọc cấu hình và sinh manifest |
| Trình duyệt/CLI → Argo CD API sau khi cài | Quan sát và thao tác Application |

Các kết nối này xuất phát từ môi trường khác nhau. Clone Git thành công trên máy host không chứng minh Pod repo-server sau này cũng truy cập được cùng địa chỉ.

Trước khi cài, ghi nhận các yếu tố của môi trường:

- Có proxy hoặc CA nội bộ không, và chúng được cấu hình ở host, runtime và Pod như thế nào?
- Registry cần xác thực không?
- Repository dùng HTTPS hay SSH, có thể dùng một repository lab dễ kiểm tra trước không?
- DNS của cluster có hoạt động và các Pod hệ thống liên quan có sẵn sàng không?

Nếu nguồn nằm trên `localhost` của máy host, cần thiết kế địa chỉ mà Pod có thể truy cập. `localhost` trong container không mặc định là máy host. Tránh dùng một URL chỉ hoạt động trên laptop rồi xem lỗi kết nối của repo-server là lỗi manifest.

Thông tin xác thực thật cần được quản lý bằng cơ chế phù hợp; phần chuẩn bị chỉ cần xác định nguồn và quyền cần thiết, không đưa token vào ghi chú công khai hoặc repository lab.

## 10. Chọn cách truy cập Argo CD cho bài đầu tiên

Với lab local, có thể chuẩn bị dùng port-forward để truy cập API/UI mà chưa cần triển khai ingress hoặc LoadBalancer. Hướng dẫn khởi đầu Argo CD hỗ trợ cách này. [Các phương thức truy cập Argo CD](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Sau khi bước cài đặt sau đã tạo Service `argocd-server` và Pod phù hợp hoạt động, có thể dùng:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8080:443
```

Khi đó địa chỉ truy cập dự kiến là `https://127.0.0.1:8080`. Lệnh cần tiếp tục chạy trong terminal; đây không phải cấu hình Service được công khai lâu dài. Nếu cổng 8080 đang được dùng, chọn cổng local khác và cập nhật địa chỉ truy cập tương ứng. [Tham chiếu port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Ở thời điểm chuẩn bị trước cài đặt, Service này chưa tồn tại nên chưa cần chạy lệnh. Việc biết trước phương thức truy cập giúp không phải cài ingress, DNS ngoài và chứng chỉ ngay trong bài đầu tiên. Phần đăng nhập và kiểm tra chứng chỉ sẽ thực hiện sau khi server được cài.

Đừng nhầm địa chỉ API Kubernetes từ `cluster-info` với địa chỉ API Argo CD. Hai client `kubectl` và `argocd` truy cập hai lớp quản lý khác nhau.

## 11. Xác nhận sẵn sàng bằng bằng chứng cụ thể

Trước khi chuyển sang cài Argo CD, hoàn thành các tiêu chí sau:

| Tiêu chí | Bằng chứng |
| --- | --- |
| Biết cluster lab và context | Có tên cluster, context và API endpoint đúng |
| Client hoạt động | `kubectl version --client` thành công |
| API truy cập được | `cluster-info` và `get nodes` phản hồi |
| Node sẵn sàng | Node cần dùng có điều kiện Ready |
| Có dung lượng để học tiếp | Đã xem allocatable, requests và không có áp lực rõ ràng chưa xử lý |
| Namespace quản lý sẵn sàng | `argocd` tồn tại và không Terminating |
| Namespace demo được tách | `demo-app` tồn tại hoặc đã có kế hoạch tạo theo bài workload |
| Quyền cài đặt đã rõ | Kiểm tra RBAC phù hợp kiểu cài hoặc đã xác định phần được chuẩn bị sẵn |
| Phiên bản đã chọn | Có tổ hợp Kubernetes/Argo CD tương thích và CLI phù hợp |
| Cách truy cập đã chọn | Biết sẽ dùng port-forward hoặc phương thức của sandbox |

Nếu chưa cài server, `kubectl get pods -n argocd` không có Pod là bình thường. Tương tự, chưa có CRD Application trước cài đặt không phải bằng chứng Kubernetes bị lỗi.

Một bản ghi lab ngắn có thể chứa:

```text
Cluster: argocd-lab
Context: kind-argocd-lab
Namespace Argo CD: argocd
Namespace workload: demo-app
Kubernetes: ghi phiên bản thực tế
Argo CD dự định cài: ghi phiên bản đã chọn
Truy cập dự kiến: port-forward cổng local 8080 tới Service 443
```

Không ghi kubeconfig chứa credential hoặc token vào bản ghi này.

## 12. Xử lý những lỗi chuẩn bị thường gặp

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Terminal không tìm thấy binary | Đúng file theo OS/CPU, quyền chạy và `PATH` chưa? |
| kind không kết nối được runtime | Docker/engine đã chạy và terminal có quyền truy cập chưa? |
| `kubectl` báo connection refused | Context/endpoint đúng chưa, cluster đã khởi động chưa? |
| `Unauthorized` hoặc `Forbidden` | Phân biệt credential không hợp lệ với thiếu quyền |
| Node NotReady | Xem điều kiện node, Pod hệ thống và sự kiện |
| Pod hệ thống không tải image | Kiểm tra registry, DNS, proxy và kết nối từ runtime/node |
| Namespace đã tồn tại | Xem tài nguyên hiện có, không xóa để xử lý lỗi tạo lặp |
| Có cluster nhưng cài đặt bị từ chối CRD/RBAC | Đối chiếu quyền của kiểu cài và admission policy |
| Port-forward lỗi Service không tồn tại | Server đã được cài và namespace có đúng chưa? |

Nếu cần điều tra cluster kind sâu hơn, có thể xuất logs vào một thư mục chẩn đoán được chọn bằng công cụ kind theo tài liệu. Không cần xóa cluster ngay khi gặp một lỗi truy cập; trước hết cần xác định đó là lỗi client, runtime, Kubernetes hay cấu hình quyền.

## 13. Bài tập tự kiểm tra

1. Vì sao biết `kubectl` đã được cài chưa đủ để kết luận sẵn sàng cài Argo CD?
2. Namespace `argocd` và namespace `demo-app` có vai trò khác nhau thế nào?
3. Nếu hiện tại chưa có Service `argocd-server`, lỗi port-forward có phải lỗi chuẩn bị cluster không?
4. Nếu laptop đọc được Git nhưng Pod không đọc được, cần xem lại những môi trường kết nối nào?
5. Vì sao phải ghi lại node image hoặc phiên bản Kubernetes của lab?

Gợi ý: còn context, API, node, quyền và mạng; hai namespace tách lớp quản lý/workload; Service chỉ có sau cài; host/runtime/Pod có đường mạng và trust khác nhau; ghi phiên bản giúp tái tạo và chẩn đoán tổ hợp tương thích.

Sau khi có bằng chứng cluster, namespace và công cụ đều sẵn sàng, bạn có thể chuyển sang cài Argo CD trên một nền tảng đã xác định rõ. Cách chuẩn bị này giúp các lỗi ở bài tiếp theo được phân loại nhanh thành lỗi cài đặt, lỗi truy cập hoặc lỗi cấu hình GitOps.