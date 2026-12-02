# Phân biệt mặt phẳng điều khiển và các nút thực thi workload

## Cluster được tổ chức thành những phần nào?

Trong điều phối container, cluster là tập hợp các máy tính cùng cung cấp một môi trường chạy workload và một cơ chế quản lý thống nhất. Cluster Kubernetes thường có hai nhóm thành phần chính: **mặt phẳng điều khiển (control plane)** và **các nút thực thi workload (worker nodes)**. Control plane lưu giữ và điều phối trạng thái của cluster; worker nodes cung cấp CPU, bộ nhớ, mạng và lưu trữ để chạy Pod.

Sự phân chia này giúp hệ thống quản lý nhiều máy như một nền tảng chung. Người vận hành gửi yêu cầu đến API của cluster, các thành phần control plane quyết định và điều phối cách đáp ứng yêu cầu, còn các agent trên worker node thực hiện workload đã được phân công. Hai nhóm phối hợp liên tục để trạng thái thực tế tiến gần trạng thái mong muốn.

Một worker node có thể là máy vật lý hoặc máy ảo. Pod là đơn vị workload cơ bản được Kubernetes lập lịch lên node; một Pod có thể chứa một hoặc nhiều container chia sẻ một số tài nguyên như network namespace và volume. Node không tương ứng một-một với container: một node có thể chạy nhiều Pod, tùy tài nguyên và các ràng buộc lập lịch.

## Mặt phẳng điều khiển (control plane)

Control plane cung cấp API, lưu trữ trạng thái và chạy các bộ điều khiển để quản lý vòng đời tài nguyên. Trong một cluster nhỏ, nhiều thành phần control plane có thể cùng chạy trên một máy. Trong môi trường production, chúng thường được triển khai trên nhiều máy để tăng khả năng sẵn sàng và giảm ảnh hưởng khi một máy gặp sự cố.

### kube-apiserver: cổng giao tiếp của cluster

`kube-apiserver` cung cấp Kubernetes API. Các client như `kubectl`, pipeline triển khai, controller và agent trên node giao tiếp với cluster thông qua API server. Khi nhận một yêu cầu, API server thực hiện các bước như xác thực danh tính (authentication), kiểm tra quyền (authorization), áp dụng admission control và kiểm tra tính hợp lệ của đối tượng trước khi lưu thay đổi.

API server là điểm giao tiếp trung tâm của control plane. Controller không cần truy cập trực tiếp vào cơ sở dữ liệu; chúng đọc và cập nhật tài nguyên qua API. Kubelet cũng báo cáo trạng thái node và Pod thông qua API server. Cách giao tiếp này tạo ra một giao diện thống nhất cho các thành phần trong cluster.

### etcd: nơi lưu trạng thái cluster

`etcd` là kho dữ liệu key-value phân tán lưu cấu hình và trạng thái bền vững của Kubernetes, bao gồm các đối tượng như Pod, Deployment, Secret, ConfigMap và thông tin cluster. API server sử dụng etcd làm backend lưu trữ. Khi một thay đổi được chấp nhận và ghi bền vững, các thành phần khác có thể quan sát thay đổi đó qua API.

Trong triển khai có tính sẵn sàng cao, etcd thường chạy theo cụm có số thành viên lẻ để hỗ trợ cơ chế quorum. Một cụm etcd chỉ có thể tiếp tục chấp nhận ghi khi còn đủ thành viên để đạt quorum. Vì vậy, mất kết nối hoặc mất quá nhiều thành viên etcd có thể làm gián đoạn khả năng thay đổi trạng thái cluster, ngay cả khi một số workload đang chạy trên worker node vẫn tiếp tục phục vụ.

Dữ liệu etcd rất quan trọng đối với khả năng khôi phục control plane. Cần bảo vệ truy cập, mã hóa dữ liệu nhạy cảm phù hợp, sao lưu định kỳ và kiểm thử quy trình phục hồi. Việc sao lưu node hoặc image container không thay thế cho việc sao lưu trạng thái etcd.

### kube-scheduler: chọn node cho Pod

`kube-scheduler` theo dõi các Pod chưa được gán node. Với mỗi Pod phù hợp, scheduler đánh giá các node và chọn một node có thể đáp ứng các yêu cầu. Quá trình lựa chọn thường gồm hai phần: lọc những node không đáp ứng điều kiện, sau đó chấm điểm các node còn lại để chọn vị trí phù hợp nhất.

Các yếu tố có thể ảnh hưởng đến quyết định lập lịch gồm:

- CPU và bộ nhớ mà Pod yêu cầu qua `requests`.
- `nodeSelector`, node affinity và các nhãn trên node.
- Taint trên node và toleration mà Pod khai báo.
- Ràng buộc phân bố Pod theo vùng, rack hoặc topology domain.
- Ràng buộc liên quan đến volume và khả năng gắn volume trên node.
- Chính sách ưu tiên, tài nguyên khả dụng và các plugin scheduler đang được cấu hình.

Scheduler **chọn và gán Pod vào node** thông qua API. Nó không trực tiếp tạo container trên máy được chọn. Sau khi Pod được gán node, kubelet trên node đó nhận ra Pod thuộc trách nhiệm của mình và bắt đầu thực hiện các bước khởi chạy.

### kube-controller-manager: duy trì trạng thái mong muốn

`kube-controller-manager` chạy nhiều controller tích hợp. Mỗi controller theo dõi một nhóm tài nguyên và thực hiện vòng lặp đối soát giữa trạng thái hiện tại với trạng thái mong muốn.

Ví dụ, Deployment controller theo dõi Deployment và ReplicaSet. Khi người vận hành khai báo Deployment cần ba bản sao, controller phối hợp tạo hoặc cập nhật ReplicaSet để duy trì số Pod theo yêu cầu. Nếu một Pod bị xóa, ReplicaSet controller nhận thấy số bản sao thấp hơn mục tiêu và tạo Pod thay thế. Các controller khác theo dõi node, endpoint, namespace, service account và nhiều loại tài nguyên khác.

Các controller không phải một quy trình duy nhất làm mọi việc. Chúng là những vòng lặp độc lập, thường phản ứng với sự kiện thay đổi và tiếp tục đối soát định kỳ hoặc khi được đánh thức. Vì thế, trạng thái của cluster có thể cần thời gian để hội tụ sau khi người vận hành gửi cấu hình.

### cloud-controller-manager: tích hợp hạ tầng đám mây

`cloud-controller-manager` là thành phần tùy chọn trong các môi trường cần tích hợp Kubernetes với nhà cung cấp cloud. Nó có thể quản lý thông tin node từ hạ tầng, định tuyến mạng hoặc cân bằng tải ngoài cluster, tùy theo cloud provider và cách triển khai. Cluster on-premises hoặc môi trường không cần tích hợp cloud có thể không chạy thành phần này.

## Worker node: nơi workload thực sự chạy

Worker node cung cấp tài nguyên thực thi cho Pod. Mỗi node tham gia cluster sẽ có một agent và các thành phần hỗ trợ vòng đời container, mạng và lưu trữ. Control plane quyết định Pod cần chạy ở đâu; worker node thực hiện Pod được giao và báo cáo kết quả.

### kubelet: agent quản lý Pod trên node

`kubelet` là agent chạy trên từng node. Kubelet theo dõi các Pod được gán cho node của mình, nhận mô tả Pod từ API server và bảo đảm container trong Pod được tạo, chạy và giám sát theo cấu hình. Kubelet cũng thực hiện các health probe, phối hợp gắn volume, báo cáo trạng thái Pod và cập nhật tình trạng node.

Kubelet không tự chọn Pod sẽ chạy trên node nào. Việc lựa chọn thuộc về scheduler; kubelet chỉ xử lý các Pod đã được gán cho node của nó. Nếu kubelet mất kết nối với control plane, các container hiện có có thể tiếp tục chạy trong một khoảng thời gian, nhưng trạng thái mới khó được điều phối và báo cáo chính xác cho đến khi kết nối được khôi phục.

### Container runtime: khởi chạy container

Container runtime chịu trách nhiệm tải image, tạo và quản lý container. Kubernetes giao tiếp với runtime thông qua Container Runtime Interface (CRI). Các runtime phổ biến trong cluster Kubernetes gồm `containerd` và `CRI-O`.

Khi kubelet cần chạy Pod, kubelet gọi runtime thông qua CRI để tạo sandbox và các container theo cấu hình Pod. Runtime phối hợp với cơ chế của hệ điều hành như namespaces và cgroups để cô lập tiến trình và giới hạn hoặc theo dõi tài nguyên. Runtime quản lý container ở cấp node; kubelet vẫn là thành phần chịu trách nhiệm bảo đảm Pod phù hợp với đặc tả của Kubernetes.

### Mạng node và mạng Pod

Mỗi Pod cần có địa chỉ mạng và khả năng giao tiếp theo mô hình mạng của cluster. Plugin mạng tuân theo Container Network Interface (CNI) thường đảm nhận việc cấu hình giao diện, địa chỉ và đường đi mạng cho Pod. Cách triển khai cụ thể phụ thuộc plugin như Calico, Cilium hoặc giải pháp mạng khác.

`kube-proxy` thường duy trì các quy tắc chuyển tiếp để Service có thể định tuyến lưu lượng đến các endpoint phù hợp. Một số giải pháp mạng thay thế chức năng chuyển tiếp của kube-proxy bằng dataplane riêng, chẳng hạn dựa trên eBPF. Do đó, sự hiện diện của kube-proxy phụ thuộc kiến trúc mạng được chọn.

Mạng của cluster bao gồm nhiều lớp: kết nối giữa các node, giao tiếp Pod-to-Pod, truy cập Service và lưu lượng đi vào hoặc đi ra cluster. CNI và cơ chế Service cần hoạt động đúng để các workload có thể khám phá và giao tiếp với nhau.

### Lưu trữ và volume

Pod có thể cần dữ liệu tồn tại lâu hơn vòng đời của container. Kubelet phối hợp với volume plugin để chuẩn bị và gắn volume vào Pod. Trong Kubernetes, Container Storage Interface (CSI) cung cấp giao diện chuẩn để tích hợp hệ thống lưu trữ như block storage, file storage hoặc giải pháp lưu trữ khác.

Một PersistentVolumeClaim (PVC) mô tả nhu cầu lưu trữ của workload. Tùy StorageClass và CSI driver, volume có thể được cấp phát động và gắn vào node nơi Pod chạy. Khả năng gắn volume có thể ảnh hưởng đến scheduling: Pod cần volume ở một vùng hoặc node nhất định phải được đặt vào vị trí tương thích với volume đó.

## Luồng từ yêu cầu triển khai đến container đang chạy

Giả sử người vận hành gửi một manifest Deployment yêu cầu ba bản sao của ứng dụng. Các thành phần phối hợp theo trình tự khái quát sau:

1. `kubectl` gửi yêu cầu tạo hoặc cập nhật Deployment đến `kube-apiserver`.
2. API server xác thực, kiểm tra quyền, áp dụng admission và kiểm tra đối tượng; trạng thái được lưu trong etcd.
3. Deployment controller quan sát Deployment và bảo đảm ReplicaSet tương ứng có số bản sao mong muốn.
4. ReplicaSet controller tạo các đối tượng Pod. Ban đầu, Pod chưa có node được gán.
5. Scheduler quan sát Pod chưa được lập lịch, đánh giá node phù hợp và gán Pod vào các node được chọn.
6. Kubelet trên từng node nhận Pod được giao, yêu cầu container runtime tải image và tạo container; CNI cấu hình mạng, CSI chuẩn bị volume nếu cần.
7. Kubelet theo dõi container và probe, sau đó báo cáo trạng thái Pod về API server.
8. Các controller tiếp tục đối soát cho đến khi Deployment đạt trạng thái mong muốn hoặc gặp điều kiện ngăn cản.

```mermaid
flowchart TD
    U[Người vận hành / kubectl] --> API[kube-apiserver]
    API <--> ETCD[(etcd)]
    API --> CTRL[Deployment / ReplicaSet controllers]
    CTRL --> POD[Pod chưa được gán node]
    POD --> SCH[kube-scheduler]
    SCH -->|Gán Pod vào node| K[kubelet trên worker node]
    K --> CRI[Container runtime qua CRI]
    K --> NET[CNI: cấu hình mạng]
    K --> CSI[CSI: gắn volume nếu cần]
    CRI --> RUN[Container chạy trong Pod]
    NET --> RUN
    CSI --> RUN
    K -->|Báo cáo trạng thái| API
```

Luồng này cho thấy ranh giới trách nhiệm: control plane chấp nhận yêu cầu, lưu trạng thái, tạo Pod và chọn node; worker node tạo môi trường thực thi và chạy container. API server là điểm trao đổi trạng thái giữa hai phía. Các controller và agent liên tục cập nhật trạng thái để cluster có thể phát hiện sai lệch và phản ứng.

## So sánh control plane và worker node

| Khía cạnh | Control plane | Worker node |
|---|---|---|
| Vai trò chính | Quản lý và điều phối trạng thái cluster | Chạy Pod và cung cấp tài nguyên thực thi |
| Thành phần tiêu biểu | kube-apiserver, etcd, kube-scheduler, kube-controller-manager; cloud-controller-manager khi cần | kubelet, container runtime, thành phần mạng và tích hợp lưu trữ |
| Công việc | Cung cấp API, lưu trạng thái, tạo tài nguyên cần thiết, chọn node và đối soát | Khởi chạy container, quản lý Pod, cấu hình mạng/volume và báo cáo trạng thái |
| Tài nguyên nổi bật | Tính sẵn sàng của API, CPU/bộ nhớ cho control components, độ bền dữ liệu etcd | CPU, bộ nhớ, dung lượng đĩa, băng thông mạng và khả năng gắn lưu trữ |
| Khi gặp sự cố | Có thể làm gián đoạn thao tác quản trị và điều phối mới; workload đang chạy có thể vẫn tiếp tục | Các Pod trên node bị ảnh hưởng; controller có thể tạo Pod thay thế trên node khác nếu cluster còn khả năng |
| Cách quan sát | API server, trạng thái etcd, controller, scheduler và log control-plane | Node condition, kubelet, runtime, Pod, sự kiện, mạng và volume |

Ranh giới này là ranh giới chức năng. Trong một số cluster nhỏ hoặc môi trường thử nghiệm, control plane node vẫn có thể chạy workload nếu cấu hình cho phép. Nhiều cluster production đặt taint lên control plane để scheduler không xếp workload thông thường lên đó. Đây là quyết định triển khai, không phải quy tắc bất biến của Kubernetes.

## Tính sẵn sàng cao và khả năng chịu lỗi

Một control plane chỉ có một máy có thể trở thành điểm lỗi đơn. Khi máy đó hỏng, API có thể không truy cập được và các hoạt động điều phối bị gián đoạn. Để tăng tính sẵn sàng, cluster production thường triển khai nhiều control-plane node, cân bằng tải truy cập API server và cấu hình etcd theo cụm có quorum. Các thành phần control plane cần được giám sát và nâng cấp theo cách giữ đủ số thành viên hoạt động.

Worker node cũng cần có khả năng thay thế. Khi một node chuyển sang trạng thái `NotReady`, control plane ghi nhận tình trạng node và các controller có thể đánh dấu node bằng taint phù hợp. Pod có thể bị ảnh hưởng theo chính sách eviction và toleration. Với workload do Deployment hoặc StatefulSet quản lý, controller có thể tạo Pod thay thế; scheduler sẽ tìm node khác nếu các ràng buộc và tài nguyên cho phép.

Khả năng tạo Pod thay thế không có nghĩa mọi workload đều tự động phục hồi hoàn toàn. Pod dùng dữ liệu local, volume có giới hạn vùng, ứng dụng có trạng thái hoặc workload có ràng buộc node affinity có thể cần xử lý riêng. Số node còn lại cũng phải có đủ tài nguyên để tiếp nhận workload. Thiết kế chịu lỗi cần tính cả control plane, worker, mạng, lưu trữ và cách ứng dụng xử lý gián đoạn.

Một điểm vận hành cần hiểu là control plane không nhất thiết phải điều khiển liên tục từng lệnh bên trong container đang chạy. Nếu API server tạm thời không sẵn sàng, một số container có thể vẫn tiếp tục phục vụ trên worker node. Tuy nhiên, trong thời gian đó cluster khó tiếp nhận thay đổi, lập lịch Pod mới hoặc cập nhật trạng thái; khả năng tự phục hồi và quản trị bị suy giảm. Khi control plane hoạt động trở lại, các thành phần tiếp tục đối soát trạng thái.

## Quan sát và chẩn đoán theo ranh giới thành phần

Khi một workload không chạy như mong đợi, hãy xác định vấn đề nằm ở API/control plane, scheduling hay thực thi trên node. Các lệnh sau giúp bắt đầu việc kiểm tra:

```bash
# Xem các node và trạng thái tổng quát
kubectl get nodes -o wide

# Xem điều kiện, taint, nhãn và tài nguyên của một node
kubectl describe node worker-a

# Xem Pod đang chạy ở node nào và trạng thái hiện tại
kubectl get pods -A -o wide

# Kiểm tra sự kiện của một Pod
kubectl describe pod web-7c9d8f6d5b-abcde

# Xem các thành phần control plane được triển khai dưới dạng Pod
kubectl get pods -n kube-system -o wide
```

Một số dấu hiệu thường gặp:

- **Không truy cập được API:** kiểm tra endpoint API server, cân bằng tải, chứng chỉ, mạng quản trị và tình trạng control plane/etcd.
- **Pod ở trạng thái `Pending`:** xem sự kiện scheduling. Nguyên nhân có thể là thiếu CPU hoặc bộ nhớ theo requests, node selector không khớp, taint chưa có toleration, giới hạn topology hoặc volume chưa sẵn sàng.
- **Pod đã được gán node nhưng container chưa chạy:** kiểm tra kubelet, container runtime, image pull, cấu hình Pod, quyền truy cập registry và tài nguyên node.
- **Container chạy nhưng không sẵn sàng:** kiểm tra readiness probe, ứng dụng, cấu hình, dependency và log container.
- **Pod không giao tiếp được:** kiểm tra CNI, chính sách mạng, DNS, Service, endpoint và dataplane của cluster.
- **Pod không gắn được volume:** kiểm tra PVC, PV, StorageClass, CSI driver, topology và trạng thái backend lưu trữ.
- **Node chuyển `NotReady`:** kiểm tra kubelet, runtime, áp lực tài nguyên, dung lượng đĩa, kết nối đến API server và điều kiện hệ điều hành.

Không nên chỉ nhìn trạng thái Pod để kết luận toàn cluster khỏe hay lỗi. Một Pod có thể `Running` nhưng ứng dụng chưa sẵn sàng; một node có thể `Ready` nhưng một volume hoặc đường mạng riêng vẫn gặp sự cố. Cần kết hợp trạng thái tài nguyên, sự kiện và log của thành phần liên quan.

## Phân bổ workload có chủ đích

Thông thường scheduler tự chọn node dựa trên tài nguyên và ràng buộc của Pod. Khi có yêu cầu cụ thể, người vận hành có thể khai báo nhãn và node selector. Ví dụ, gắn nhãn một nhóm node có ổ đĩa nhanh:

```bash
kubectl label node worker-a storage-tier=fast
```

Sau đó, workload có thể yêu cầu chạy trên node mang nhãn đó:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cache
  template:
    metadata:
      labels:
        app: cache
    spec:
      nodeSelector:
        storage-tier: fast
      containers:
        - name: cache
          image: redis:7
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
```

`nodeSelector` yêu cầu Pod chỉ được lập lịch lên node có nhãn phù hợp. Nếu không có node nào mang nhãn đó hoặc node không còn đủ tài nguyên, Pod có thể ở `Pending`. Trong môi trường phức tạp, node affinity diễn đạt ràng buộc linh hoạt hơn; taint và toleration giúp kiểm soát workload nào được phép chạy trên một nhóm node.

Không nên dùng nhãn node như cơ chế bảo mật duy nhất. Ràng buộc scheduling giúp đặt workload đúng nơi, nhưng quyền truy cập dữ liệu, giao tiếp mạng và đặc quyền container cần được bảo vệ bằng RBAC, NetworkPolicy, chính sách admission, cấu hình bảo mật Pod và kiểm soát ở hạ tầng.

## Kết nối kiến trúc với mục tiêu điều phối

Mặt phẳng điều khiển và worker node tạo thành một vòng phối hợp: người vận hành khai báo trạng thái mong muốn; API server tiếp nhận và lưu trạng thái; controller tạo các đối tượng cần thiết; scheduler phân bổ Pod; kubelet và runtime thực thi Pod; mạng và lưu trữ cung cấp các dịch vụ nền; trạng thái quan sát được quay lại API để controller tiếp tục đối soát.

Hiểu ranh giới này giúp xác định đúng nơi cần kiểm tra khi rollout bị kẹt, Pod không được lập lịch, node mất kết nối hoặc ứng dụng không truy cập được dịch vụ. Nó cũng giải thích cách cluster mở rộng: tăng worker node để có thêm năng lực chạy workload, đồng thời bảo đảm control plane và kho trạng thái đủ khả năng quản lý quy mô mới. Trong mô hình điều phối container, khả năng vận hành tin cậy phụ thuộc vào cả quyết định ở control plane lẫn việc thực thi ổn định trên worker nodes.
