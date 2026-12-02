# Vai trò của API, kho trạng thái, bộ lập lịch và bộ điều khiển

## Vì sao cluster cần một mặt phẳng điều khiển?

Khi chạy container trên một máy, người vận hành có thể trực tiếp gọi container runtime để tạo, dừng hoặc kiểm tra container. Khi ứng dụng chạy trên nhiều máy, cần thêm một cơ chế điều phối để nhận yêu cầu chung, lưu cấu hình của cluster, chọn máy phù hợp cho workload và liên tục xử lý các thay đổi phát sinh.

Trong Kubernetes, các chức năng này thuộc về **control plane** (mặt phẳng điều khiển). Bốn thành phần giữ vai trò trung tâm là:

- **kube-apiserver** cung cấp API để người dùng và các thành phần hệ thống gửi yêu cầu, đọc và cập nhật đối tượng của cluster.
- **etcd** lưu dữ liệu trạng thái của cluster một cách bền vững.
- **kube-scheduler** chọn node phù hợp cho Pod chưa được gán node.
- **kube-controller-manager** chạy nhiều controller để đưa trạng thái thực tế tiến gần trạng thái mong muốn.

Các thành phần này phối hợp qua Kubernetes API. API server là điểm giao tiếp chung; scheduler và các controller đọc, theo dõi hoặc cập nhật đối tượng thông qua API server. Chúng không tự ý trao đổi trạng thái bằng cách ghi trực tiếp vào etcd. Trên worker node, kubelet nhận thông tin Pod được giao cho node và phối hợp với container runtime để chạy container.

## Nhìn tổng thể luồng điều khiển

Người vận hành thường mô tả workload bằng manifest YAML hoặc công cụ như **kubectl**. Yêu cầu được gửi đến API server. Sau khi xác thực, kiểm tra quyền, chạy các bước admission và kiểm tra hợp lệ, API server lưu thay đổi vào etcd. Các thành phần quan tâm theo dõi API để nhận biết đối tượng mới hoặc thay đổi. Controller xử lý những thay đổi thuộc trách nhiệm của nó; scheduler chọn node cho Pod đang chờ lịch. Kubelet trên node được chọn sau đó thực thi Pod.

~~~mermaid
flowchart TB
    User[Người vận hành / kubectl / CI-CD] -->|Yêu cầu API| API[kube-apiserver]
    API <-->|Đọc và ghi trạng thái| ETCD[(etcd)]
    API -->|Watch / List| CTRL[kube-controller-manager<br/>các controller]
    API -->|Watch Pod chưa được gán node| SCHED[kube-scheduler]
    CTRL -->|Tạo hoặc cập nhật đối tượng| API
    SCHED -->|Gán Pod vào node qua API| API
    API -->|Pod đã được gán node| KUBELET[kubelet trên worker node]
    KUBELET --> RUNTIME[Container runtime]
    RUNTIME --> POD[Container trong Pod]
    KUBELET -->|Cập nhật trạng thái node / Pod| API
~~~

Luồng trên là mô hình khái niệm. Một cluster có thể có nhiều API server, nhiều worker node và nhiều Pod. Các thành phần control plane có thể được triển khai trên cùng một máy hoặc trên nhiều máy để tăng khả năng sẵn sàng. Điểm quan trọng là trạng thái và thao tác quản lý đều đi qua API Kubernetes.

## API server: cổng giao tiếp và kiểm soát thay đổi

**kube-apiserver** cung cấp giao diện RESTful của Kubernetes. **kubectl**, hệ thống CI/CD, dashboard, scheduler, controller và các thành phần khác gửi yêu cầu đến API server để tạo, đọc, cập nhật hoặc xóa đối tượng như Pod, Deployment, Service, Node và ConfigMap.

API server đảm nhiệm nhiều việc trong quá trình xử lý một yêu cầu:

1. **Xác thực (authentication):** xác định danh tính của người hoặc thành phần gửi yêu cầu.
2. **Ủy quyền (authorization):** kiểm tra danh tính đó có quyền thực hiện hành động trên tài nguyên được yêu cầu hay không. RBAC là một cơ chế ủy quyền phổ biến.
3. **Admission control:** áp dụng các chính sách có thể thay đổi hoặc từ chối đối tượng trước khi lưu, ví dụ áp đặt nhãn, giới hạn hoặc quy tắc bảo mật.
4. **Kiểm tra hợp lệ và xử lý API:** kiểm tra cấu trúc, kiểu dữ liệu và các ràng buộc của đối tượng theo phiên bản API.
5. **Đọc hoặc lưu trạng thái:** lấy dữ liệu cần thiết hoặc ghi thay đổi vào kho dữ liệu bền vững.

API server cũng cung cấp cơ chế **watch**. Thành phần client có thể theo dõi một loại tài nguyên và nhận thông báo khi đối tượng được thêm, sửa hoặc xóa. Nhờ vậy, controller và scheduler không cần liên tục hỏi toàn bộ cluster theo cách thủ công. Client thường kết hợp **list** để lấy trạng thái ban đầu với **watch** để theo dõi các thay đổi tiếp theo; nếu kết nối bị gián đoạn, client có thể đồng bộ lại.

API server không phải nơi tự quyết định mọi Pod sẽ chạy ở node nào. Nó tiếp nhận và lưu các yêu cầu, sau đó cung cấp giao diện để những thành phần chuyên trách thực hiện công việc. Ví dụ, khi nhận một Deployment, API server có thể lưu đối tượng đó dù các Pod tương ứng chưa được tạo hoặc chưa chạy.

Vì là cổng giao tiếp chung, API server cần được bảo vệ bằng TLS, xác thực và phân quyền phù hợp. Trong cluster có yêu cầu sẵn sàng cao, có thể chạy nhiều bản sao API server phía sau một load balancer. Khi một bản sao gặp lỗi, các bản sao còn lại tiếp tục phục vụ yêu cầu nếu phần phụ thuộc, đặc biệt là etcd, vẫn hoạt động.

## etcd: nơi lưu trạng thái bền vững của cluster

**etcd** là kho dữ liệu key-value phân tán được Kubernetes sử dụng để lưu trạng thái của cluster. Dữ liệu này bao gồm các đối tượng và thông tin cấu hình mà API server quản lý, chẳng hạn spec của workload, metadata, trạng thái tài nguyên và dữ liệu điều phối cần được duy trì qua lần khởi động lại của control plane.

Có thể hình dung etcd là nơi lưu câu trả lời có tính bền vững cho câu hỏi: “Cluster đã ghi nhận những đối tượng và cấu hình nào?”. API server cung cấp giao diện có cấu trúc để đọc và thay đổi các dữ liệu đó. Người dùng và các controller thông thường không thao tác trực tiếp với etcd.

etcd sử dụng thuật toán đồng thuận Raft để các thành viên thống nhất các thay đổi được chấp nhận. Một cụm etcd cần có **quorum** (đa số thành viên còn hoạt động) để tiếp tục chấp nhận ghi. Ví dụ, cụm ba thành viên cần ít nhất hai thành viên có thể tham gia; cụm năm thành viên cần ít nhất ba. Nếu mất quorum, cluster có thể không ghi được trạng thái mới dù một số máy etcd vẫn đang chạy.

Một số điểm cần lưu ý khi vận hành etcd:

- Đặt etcd trên hạ tầng có độ trễ đĩa và mạng ổn định, vì các thao tác ghi trạng thái phụ thuộc vào việc đồng thuận và lưu bền vững.
- Theo dõi dung lượng đĩa, độ trễ ghi, tình trạng thành viên và cảnh báo liên quan đến quorum.
- Thực hiện snapshot định kỳ và lưu bản sao ở vị trí phù hợp với kế hoạch khôi phục thảm họa.
- Kiểm thử quy trình khôi phục snapshot; có bản backup nhưng chưa từng thử phục hồi chưa đủ để chứng minh khả năng khôi phục.
- Hạn chế quyền truy cập trực tiếp và bảo vệ dữ liệu etcd bằng xác thực, TLS và mã hóa phù hợp với môi trường.

etcd không phải cơ sở dữ liệu nghiệp vụ cho ứng dụng. Không nên lưu đơn hàng, hồ sơ người dùng hoặc dữ liệu giao dịch của ứng dụng vào etcd. Nó phục vụ trạng thái và cấu hình của Kubernetes. Dữ liệu nghiệp vụ cần dùng hệ thống lưu trữ được thiết kế cho ứng dụng.

## kube-scheduler: chọn node phù hợp cho Pod

Khi một Pod được tạo mà chưa có node đích, Pod đó nằm trong hàng đợi chờ lập lịch. **kube-scheduler** theo dõi các Pod chưa được gán node, đánh giá các node có thể chạy Pod và chọn một node phù hợp.

Quy trình lập lịch có thể hiểu qua ba giai đoạn:

1. **Lấy Pod cần lập lịch:** scheduler nhận biết Pod chưa có trường node được gán.
2. **Lọc node (filter):** loại những node không đáp ứng yêu cầu, chẳng hạn thiếu CPU hoặc bộ nhớ theo requests, không thỏa node selector, affinity, taint/toleration hoặc ràng buộc khác.
3. **Chấm điểm và chọn node (score):** đánh giá các node còn lại theo những tiêu chí và plugin lập lịch đang bật, rồi chọn node có điểm phù hợp. Scheduler gửi yêu cầu bind để gán Pod vào node đã chọn thông qua API server.

Các trường **resources.requests** có vai trò quan trọng trong quyết định này. Requests cho biết lượng tài nguyên được yêu cầu để scheduler tính khả năng đặt Pod lên node. **limits** đặt giới hạn sử dụng tài nguyên cho container; chúng không thay thế requests trong phép tính tài nguyên còn có thể cấp phát khi lập lịch.

Ngoài tài nguyên, scheduler có thể xét:

- **nodeSelector** và node affinity để giới hạn hoặc ưu tiên nhóm node có nhãn phù hợp.
- Pod affinity và anti-affinity để đặt các Pod gần nhau hoặc tách nhau theo quy tắc.
- Taints trên node và tolerations của Pod để kiểm soát workload nào được phép đặt lên node đó.
- Topology spread constraints để phân bố bản sao theo miền lỗi như node hoặc zone.
- Ràng buộc volume và các plugin lập lịch được cấu hình trong cluster.

Scheduler chỉ quyết định **Pod sẽ được gán vào node nào**. Nó không trực tiếp gọi container runtime để khởi chạy container. Sau khi Pod được gán node, kubelet trên node đó quan sát thông tin Pod qua API server, chuẩn bị tài nguyên cần thiết và yêu cầu container runtime thực thi container.

Nếu không node nào đáp ứng điều kiện, Pod tiếp tục ở trạng thái **Pending**. Đây không nhất thiết là lỗi của scheduler: nguyên nhân có thể là cluster thiếu tài nguyên, yêu cầu node không tồn tại, taint không có toleration tương ứng hoặc volume chưa thể gắn. Người vận hành cần xem event và mô tả Pod để xác định lý do cụ thể.

## kube-controller-manager: duy trì trạng thái mong muốn

Controller là một vòng lặp điều khiển chuyên trách một loại tài nguyên hoặc một nhóm hành vi. Controller quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn được lưu qua API, rồi thực hiện hành động để giảm khác biệt giữa hai trạng thái. Quá trình lặp lại này thường được gọi là **reconciliation**.

**kube-controller-manager** là tiến trình chạy nhiều controller tích hợp của Kubernetes. Mỗi controller có trách nhiệm riêng, không có một controller duy nhất quản lý mọi thứ. Ví dụ:

- **Deployment controller** theo dõi Deployment và quản lý các ReplicaSet tương ứng khi cấu hình hoặc số replica thay đổi.
- **ReplicaSet controller** tạo hoặc xóa Pod để số Pod phù hợp với số bản sao mong muốn.
- **Node controller** theo dõi tình trạng node và cập nhật thông tin khi node không còn phản hồi theo các điều kiện được cấu hình.
- **Job controller** theo dõi các Job và Pod liên quan để xác định công việc đã hoàn tất hay cần tiếp tục.
- Các controller khác quản lý endpoint, namespace, service account hoặc những tài nguyên tích hợp khác.

Controller thường dùng API để theo dõi tài nguyên bằng **list** và **watch**, sau đó ghi kết quả bằng cách cập nhật đối tượng hoặc tạo đối tượng liên quan. Các controller được thiết kế để có thể chạy lặp lại: nếu một lần xử lý bị gián đoạn, vòng lặp tiếp theo vẫn đọc trạng thái hiện tại và tiếp tục điều chỉnh. Vì các thay đổi diễn ra bất đồng bộ, trạng thái mong muốn và trạng thái thực tế có thể khác nhau trong một khoảng thời gian ngắn.

Controller không đảm bảo mọi yêu cầu đều thành công. Nếu thiếu tài nguyên, image không tồn tại, cấu hình sai hoặc node không khả dụng, controller có thể tiếp tục thử điều chỉnh nhưng workload vẫn chưa đạt trạng thái mong muốn. Event, condition và log giúp người vận hành biết hệ thống đang chờ hoặc gặp trở ngại nào.

### Phân biệt controller và controller manager

- **Controller** là logic điều khiển một trách nhiệm cụ thể, ví dụ giữ đủ số Pod của một ReplicaSet.
- **Controller manager** là tiến trình đóng gói và chạy nhiều controller tích hợp trong control plane.

Một số controller có thể được triển khai độc lập ngoài **kube-controller-manager**, ví dụ controller do nhà cung cấp hoặc ứng dụng cài thêm. Dù chạy ở đâu, controller Kubernetes thường tương tác với API server để theo dõi và cập nhật đối tượng.

## Bốn thành phần phối hợp khi tạo một Deployment

Giả sử người vận hành muốn chạy ba bản sao của ứng dụng **catalog**. Manifest mô tả Deployment có **replicas: 3** và image cụ thể:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

Khi người vận hành chạy lệnh **kubectl apply -f catalog.yaml**, các bước chính diễn ra như sau:

1. **kubectl** gửi yêu cầu tạo hoặc cập nhật Deployment đến API server.
2. API server xác thực người gửi, kiểm tra quyền, áp dụng admission và xác thực đối tượng. Nếu hợp lệ, API server lưu thay đổi vào etcd rồi trả kết quả cho client.
3. Deployment controller nhận biết Deployment mới qua API. Nó tạo ReplicaSet tương ứng với template và số replica đã khai báo.
4. ReplicaSet controller nhận biết ReplicaSet cần ba Pod và tạo các Pod còn thiếu qua API server.
5. Scheduler nhận biết ba Pod chưa được gán node. Nó lọc, chấm điểm node và gán từng Pod vào node phù hợp thông qua API.
6. Kubelet trên các node được chọn nhận cấu hình Pod, làm việc với container runtime để tải image và chạy container.
7. Kubelet báo cáo trạng thái Pod và node qua API server. Các controller tiếp tục quan sát trạng thái để xác định Deployment đã đạt điều kiện mong muốn hay chưa.

Luồng này cho thấy không thành phần nào đơn lẻ hoàn thành toàn bộ quá trình. API server tiếp nhận và điều phối giao tiếp; etcd lưu trạng thái; controller tạo và duy trì các đối tượng workload; scheduler chọn vị trí chạy; kubelet thực thi trên node.

## Điều gì xảy ra khi một thành phần gặp sự cố?

Ảnh hưởng phụ thuộc vào thành phần nào gặp lỗi và cluster được triển khai dự phòng ra sao. Một số biểu hiện thường gặp:

| Thành phần gặp sự cố | Ảnh hưởng thường thấy | Hướng kiểm tra |
| --- | --- | --- |
| API server không sẵn sàng | Client và các thành phần control plane khó đọc hoặc cập nhật trạng thái; thao tác quản trị có thể thất bại | Kiểm tra health endpoint, log API server, load balancer, chứng chỉ và kết nối tới etcd |
| etcd mất quorum hoặc không truy cập được | API server không thể đọc/ghi trạng thái cần thiết; thay đổi cluster không được lưu bền vững | Kiểm tra thành viên etcd, quorum, đĩa, độ trễ mạng và log |
| Scheduler dừng | Pod mới chưa được gán node có thể nằm ở **Pending**; Pod đang chạy thường tiếp tục chạy | Kiểm tra trạng thái scheduler, leader election, event của Pod và ràng buộc lập lịch |
| Controller manager dừng | Nhiều vòng lặp reconciliation tạm ngừng; workload hiện tại có thể tiếp tục chạy nhưng trạng thái sai lệch khó được sửa | Kiểm tra tiến trình, log controller và trạng thái leader election |
| Kubelet hoặc node gặp sự cố | Pod trên node có thể không được quản lý hoặc báo cáo trạng thái; workload cần được đánh giá và lập lịch lại nếu điều kiện cho phép | Kiểm tra tình trạng node, kubelet, runtime, mạng và event |

Các workload đang chạy thường không lập tức dừng chỉ vì scheduler hoặc controller manager gặp sự cố. Tuy vậy, cluster có thể không tạo được Pod mới, không thay thế được Pod bị mất hoặc không cập nhật được trạng thái. Nếu API server hay etcd không hoạt động, các thao tác điều khiển và ghi nhận trạng thái bị ảnh hưởng rộng hơn.

Trong môi trường production, cần thiết kế control plane có khả năng chịu lỗi: nhiều API server, etcd có số thành viên phù hợp để duy trì quorum, giám sát các vòng lặp điều khiển và kiểm thử khôi phục. Dự phòng control plane không thay thế việc sao lưu etcd và kiểm tra khả năng phục hồi dữ liệu.

## Quan sát hoạt động của control plane

Khi điều tra vấn đề điều phối, nên bắt đầu từ trạng thái đối tượng và event, sau đó mới đi sâu vào log của thành phần liên quan. Các lệnh sau thường hữu ích:

~~~bash
# Kiểm tra node và Pod
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Xem lý do một Pod chưa được lập lịch hoặc không khởi chạy
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Kiểm tra trạng thái workload và các bản sao
kubectl get deployments,replicasets -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>

# Kiểm tra các thành phần control plane nếu chúng được hiển thị như Pod
kubectl get pods -n kube-system
~~~

Một số cách đọc dấu hiệu:

- Pod **Pending** kèm event như **FailedScheduling** thường hướng đến tài nguyên hoặc ràng buộc mà scheduler không thể thỏa mãn.
- Deployment chưa đủ số bản sao trong khi ReplicaSet thiếu Pod có thể liên quan đến quá trình tạo Pod hoặc điều kiện cluster.
- Pod đã được gán node nhưng không chạy cần kiểm tra kubelet, container runtime, image, volume và cấu hình container.
- Không thể tạo hoặc cập nhật đối tượng qua **kubectl** cần kiểm tra kết nối API server, xác thực, phân quyền và trạng thái etcd.

Trong cluster tự quản lý, log và metric của API server, etcd, scheduler và controller manager cung cấp thêm bằng chứng. Với cluster do nhà cung cấp quản lý, một phần control plane có thể không hiển thị trực tiếp; người vận hành cần dùng dashboard, log và metric mà nhà cung cấp công bố.

## Nguyên tắc thiết kế và vận hành

Bốn thành phần có ranh giới trách nhiệm rõ ràng, nhưng phụ thuộc lẫn nhau. API server là giao diện quản lý chung; etcd giữ trạng thái bền vững; scheduler quyết định vị trí cho Pod; controller duy trì các đối tượng theo trạng thái mong muốn. Hiểu đúng ranh giới này giúp khoanh vùng sự cố nhanh hơn.

Khi thiết kế và vận hành cluster, cần lưu ý:

- Dùng API server làm giao diện quản lý và kiểm soát quyền truy cập theo nguyên tắc quyền tối thiểu.
- Bảo vệ etcd, theo dõi quorum và kiểm thử snapshot/restore định kỳ.
- Khai báo requests, affinity, taints và topology spread phù hợp để scheduler có đủ thông tin chọn node.
- Theo dõi trạng thái và event của workload để biết controller đang hội tụ hay bị chặn bởi điều kiện nào.
- Triển khai control plane dự phòng và kiểm tra quy trình failover, nâng cấp, khôi phục.
- Không xem việc một đối tượng đã được API server chấp nhận là bằng chứng ứng dụng đã sẵn sàng phục vụ; cần theo dõi tiến trình tạo Pod, readiness và tình trạng dịch vụ.

Khi một yêu cầu triển khai đi qua API server, được ghi vào etcd, xử lý bởi controller, gán node bởi scheduler và thực thi bởi kubelet, cluster đã chuyển một khai báo mong muốn thành workload đang chạy. Đây là nền tảng kiến trúc giúp Kubernetes quản lý ứng dụng trên nhiều máy theo cách nhất quán và có thể quan sát.
