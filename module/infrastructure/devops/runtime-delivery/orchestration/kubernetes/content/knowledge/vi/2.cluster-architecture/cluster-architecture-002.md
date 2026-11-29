# etcd và dữ liệu trạng thái của control plane

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích etcd lưu gì, vì sao Kubernetes cần một kho dữ liệu trạng thái bền vững và thành phần nào được phép trao đổi trực tiếp với etcd.
- Theo dõi hành trình từ một thay đổi khai báo bằng Kubernetes API đến khi các controller, scheduler và kubelet đưa hệ thống về trạng thái mong muốn.
- Phân biệt trạng thái mong muốn, trạng thái quan sát được, lịch sử thay đổi và trạng thái thực tế của tiến trình trên node.
- Tính quorum, lý giải ảnh hưởng của việc mất thành viên etcd hoặc mất kết nối mạng lên khả năng vận hành cluster.
- Biết các nguyên tắc cơ bản về bảo vệ, giám sát, sao lưu và khôi phục etcd; kiểm tra trạng thái qua các giao diện Kubernetes an toàn.

## 1. etcd đứng ở đâu trong kiến trúc Kubernetes?

**etcd** là kho dữ liệu khóa–giá trị phân tán, nhất quán, có khả năng lưu bền vững. Trong Kubernetes, đây là nơi lưu trạng thái được ghi nhận của phần lớn đối tượng API: Deployment, Pod, Service, ConfigMap, Secret, Node, Role, RoleBinding, Lease, các đối tượng tùy biến (custom resources), v.v.

Kubernetes vận hành theo mô hình **trạng thái mong muốn (desired state)**: người dùng khai báo hệ thống cần có gì, các thành phần control plane quan sát trạng thái hiện tại rồi liên tục thực hiện những thay đổi cần thiết để tiến gần cấu hình đã khai báo. etcd cung cấp bộ nhớ bền vững cho vòng lặp điều phối ấy.

~~~mermaid
flowchart TB
    Client["kubectl / CI-CD / người dùng / operator"]
    API["kube-apiserver<br/>xác thực, phân quyền, kiểm tra, cung cấp API"]
    ETCD[("Cụm etcd<br/>dữ liệu đối tượng API bền vững")]
    CM["kube-controller-manager<br/>reconcile"]
    SCHED["kube-scheduler<br/>chọn node"]
    KUBE["kubelet trên các node<br/>thực thi và báo trạng thái"]

    Client <-->|"HTTPS Kubernetes API"| API
    CM <-->|"LIST / WATCH / UPDATE"| API
    SCHED <-->|"WATCH / BIND"| API
    KUBE <-->|"WATCH / STATUS"| API
    API <-->|"giao tiếp lưu trữ được cấu hình"| ETCD
~~~

Điểm mấu chốt: **kube-apiserver là cổng truy cập dữ liệu trạng thái cho các thành phần Kubernetes**. Controller, scheduler, kubelet và ứng dụng quản trị gọi Kubernetes API; thông thường chúng **không truy cập etcd trực tiếp**. kube-apiserver có lớp cache và cơ chế phục vụ yêu cầu đọc, vì vậy không phải mọi lệnh đọc API đều tương ứng với một lần đọc thẳng xuống etcd.

### etcd lưu gì và không lưu gì?

| Loại thông tin | Có trong trạng thái Kubernetes được lưu qua API? | Ý nghĩa |
|---|---|---|
| Deployment: số replica mong muốn, image, chiến lược rollout | Có | Phần khai báo trong *spec*. |
| Pod: định nghĩa Pod, node được gán, điều kiện và trạng thái container đã được báo cáo | Có | Pod là đối tượng API; *status* là lần quan sát gần nhất, có thể trễ so với thực tế. |
| Service, EndpointSlice, ConfigMap, Secret | Có | Cấu hình mạng, endpoint và dữ liệu cấu hình do Kubernetes quản lý. |
| Node, Namespace, RBAC, CRD và custom resources | Có | Thông tin và chính sách của cluster thể hiện dưới dạng đối tượng API. |
| Lease | Có | Ví dụ phục vụ phối hợp và bầu chọn leader của các thành phần. |
| Log ứng dụng, chỉ số Prometheus, nội dung dữ liệu trong PersistentVolume | Không phải dữ liệu lưu mặc định trong etcd | Các dữ liệu này thuộc hệ thống log/metrics/storage tương ứng. |
| Tiến trình container đang chạy, bộ nhớ tiến trình, scheduler cache | Không | Đó là trạng thái thực tế hoặc trạng thái tạm thời của từng thành phần. |

Không nên hiểu rằng etcd lưu *mọi thứ* trong cluster. etcd lưu trạng thái **được phản ánh thành đối tượng Kubernetes API**; các hoạt động bên ngoài API, như nội dung ổ đĩa của một cơ sở dữ liệu trong Pod, nằm ở nơi khác.

## 2. Từ thay đổi khai báo đến trạng thái hội tụ

Giả sử một Deployment tên *web* yêu cầu ba Pod. Người vận hành áp dụng tài nguyên sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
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
        - name: nginx
          image: nginx:stable
          ports:
            - containerPort: 80
~~~

Chuỗi xử lý được đơn giản hóa như sau:

1. Người vận hành dùng *kubectl apply* để gửi yêu cầu tới kube-apiserver. API server thực hiện xác thực, phân quyền, admission và kiểm tra tính hợp lệ trước khi ghi thay đổi.
2. Trạng thái Deployment đã chấp nhận được lưu bền vững vào etcd. API server có thể thông báo thay đổi tới các client đang theo dõi qua cơ chế *watch*.
3. Deployment controller quan sát Deployment và tạo/cập nhật ReplicaSet qua API. ReplicaSet controller tạo số đối tượng Pod cần thiết, cũng thông qua API.
4. Scheduler theo dõi những Pod chưa được gán node, lựa chọn node phù hợp rồi ghi quyết định gán qua API.
5. Kubelet của node được chọn nhận thông tin Pod, làm việc với container runtime để chạy container và cập nhật trạng thái Pod qua API.
6. Các controller tiếp tục đối chiếu *spec* với *status* và những đối tượng liên quan. Nếu Pod lỗi hoặc bị xóa, hệ thống cố gắng tạo lại để đáp ứng yêu cầu ba replica, tùy các ràng buộc tài nguyên và chính sách.

~~~mermaid
sequenceDiagram
    participant U as kubectl
    participant A as kube-apiserver
    participant E as etcd
    participant C as Controllers
    participant S as Scheduler
    participant K as Kubelet

    U->>A: Apply Deployment (replicas=3)
    A->>E: Ghi trạng thái Deployment
    E-->>A: Xác nhận ghi thành công
    A-->>U: Phản hồi API
    A-->>C: Watch: Deployment thay đổi
    C->>A: Tạo ReplicaSet / Pods
    A->>E: Ghi các đối tượng mới
    A-->>S: Watch: Pods chưa gán node
    S->>A: Gán Pod vào node
    A-->>K: Watch: Pod được gán
    K->>K: Khởi chạy container
    K->>A: Cập nhật trạng thái Pod
    A->>E: Lưu trạng thái đã báo cáo
~~~

**Phân biệt *spec* và *status*:**

- *spec* diễn tả trạng thái người dùng hoặc controller mong muốn, ví dụ *spec.replicas = 3*.
- *status* diễn tả trạng thái do các thành phần quan sát và báo cáo, ví dụ *status.readyReplicas = 2*.
- Trạng thái thực tế ở node có thể đã thay đổi nhưng *status* chưa kịp cập nhật do độ trễ mạng, lỗi API hoặc nhịp đồng bộ.

Nếu có ba Pod được yêu cầu nhưng chỉ hai Pod Ready, etcd vẫn có thể đang lưu cấu hình mong muốn là ba và trạng thái được báo gần nhất là hai. etcd **không tự tạo Pod**; các controller và kubelet mới là nơi thực thi quy trình điều phối.

## 3. etcd đảm bảo nhất quán thế nào?

Một cụm etcd gồm nhiều **member**. etcd sử dụng thuật toán đồng thuận **Raft** để chọn leader và sao chép các thay đổi giữa thành viên. Một bản ghi chỉ được coi là đã cam kết khi được đa số thành viên của cụm chấp thuận (*quorum*). Cơ chế này cho phép các bản ghi đã cam kết không bị chia thành hai lịch sử hợp lệ khác nhau trong tình huống phân vùng mạng.

Công thức quorum đối với cụm gồm *N* thành viên:

\[
\mathrm{quorum} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Số member | Quorum ghi | Số member có thể mất mà vẫn giữ quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Vì vậy, thường chọn **3 hoặc 5 member** để cân bằng khả năng chịu lỗi với chi phí vận hành. Tăng từ 3 lên 4 member không tăng số lỗi đồng thời mà cụm có thể chịu; tăng member còn làm tăng chi phí đồng thuận. Một member thường có thư mục dữ liệu riêng và cần được bố trí trên các failure domain phù hợp, tránh để tất cả cùng mất điện hoặc mất kết nối.

Ví dụ với cụm ba member A, B, C:

- A mất kết nối, B và C vẫn liên lạc được: hai member tạo quorum; cụm tiếp tục chấp nhận ghi sau khi có leader.
- A liên lạc được với B nhưng C cô lập: nhóm A+B vẫn đủ quorum, nhóm C không được tự chấp nhận ghi.
- Chỉ còn A hoạt động: không có quorum; các yêu cầu cần đọc/ghi trạng thái nhất quán có thể lỗi hoặc treo chờ. Những Pod đang chạy trên node **không tự động dừng ngay**, nhưng việc tạo mới, cập nhật và điều phối workload sẽ bị ảnh hưởng.

Mất leader có thể kích hoạt bầu chọn leader mới và gây gián đoạn ngắn. Nếu nhiều kube-apiserver cùng sử dụng một cụm etcd, việc tăng số API server **không thay thế** yêu cầu duy trì quorum của etcd.

### Watch, revision và compaction

etcd duy trì revision để nhận biết thay đổi và cho phép theo dõi các sự kiện khóa–giá trị. Kubernetes xây dựng các thao tác **LIST/WATCH** lên cơ chế lưu trữ của control plane để client đồng bộ dữ liệu hiệu quả.

- API trả về *metadata.resourceVersion* cho đối tượng/danh sách, dùng khi đồng bộ LIST và WATCH. Trong ứng dụng Kubernetes, hãy coi *resourceVersion* là **giá trị opaque** theo hợp đồng Kubernetes API; đừng tự cộng, trừ hoặc suy ra thứ tự giữa các loại tài nguyên.
- Controller thường LIST trạng thái ban đầu, sau đó WATCH các thay đổi. Nếu lịch sử cần theo dõi đã bị thu gọn (*compaction*) và API báo resource version quá cũ, client cần LIST lại rồi thiết lập WATCH mới theo cách mà client library khuyến nghị.
- etcd compaction loại bỏ các revision lịch sử không còn cần thiết cho truy vấn cũ; *defragmentation* là thao tác khác, dùng để thu hồi không gian tập tin cơ sở dữ liệu sau khi dữ liệu đã được loại bỏ. Cả hai đều cần chính sách vận hành phù hợp.

Không nên xây dựng logic ứng dụng dựa trên đường dẫn khóa nội bộ trong etcd (chẳng hạn các khóa lịch sử dưới tiền tố */registry/*) hoặc dựa vào biểu diễn nhị phân của đối tượng. Đây là chi tiết lưu trữ nội bộ, không phải giao diện tương thích công khai của Kubernetes.

## 4. Triển khai etcd trong control plane có tính sẵn sàng cao

Kubernetes có thể dùng các bố trí khác nhau:

| Mô hình | Bố trí | Cân nhắc |
|---|---|---|
| **Stacked etcd** | etcd chạy trên cùng các máy control-plane; thường gặp với cụm do kubeadm triển khai. | Gọn và ít máy hơn, nhưng một máy hỏng có thể làm mất đồng thời một API server và một member etcd. |
| **External etcd** | Cụm etcd chạy trên các máy/VM tách khỏi các control-plane node. | Tách failure domain và tài nguyên tốt hơn; cần quản lý thêm mạng, TLS, sao lưu và vòng đời etcd. |
| **Managed control plane** | Nhà cung cấp quản lý API server và kho trạng thái phía sau. | Giao diện Kubernetes API vẫn là nơi thao tác; khả năng xem member, snapshot và khôi phục phụ thuộc dịch vụ. |

Số replica của kube-apiserver, số member etcd và số worker node phục vụ **những mục tiêu khác nhau**. Một cluster có ba kube-apiserver không nhất thiết có ba etcd member, và việc có nhiều worker không giúp etcd giữ quorum.

Trong kubeadm, etcd có thể chạy dưới dạng static Pod trên control-plane node; không nên suy rộng mô hình này sang mọi bản phân phối Kubernetes.

## 5. Bảo mật: etcd chứa dữ liệu nhạy cảm

etcd có thể chứa Secret và thông tin cấu hình hệ thống, nên người có quyền truy cập trực tiếp vào dữ liệu etcd có thể vượt qua các lớp kiểm soát vốn được áp dụng ở Kubernetes API.

1. **Giới hạn truy cập mạng.** Chỉ những thành phần được cấp quyền mới giao tiếp tới cổng client etcd (thường là TCP 2379) và cổng giao tiếp giữa member (thường là TCP 2380). Các cổng có thể khác nếu cấu hình thay đổi; không công bố chúng ra Internet.
2. **Bảo vệ kết nối và danh tính.** Dùng TLS, thường là mutual TLS (mTLS) cho client và peer; quản lý chứng thư và khóa riêng theo nguyên tắc đặc quyền tối thiểu.
3. **Phân biệt hai lớp phân quyền.** RBAC của Kubernetes áp dụng khi gọi kube-apiserver; nó **không** tự động kiểm soát người truy cập thẳng vào etcd. etcd cần biện pháp bảo vệ riêng.
4. **Mã hóa dữ liệu khi lưu.** Secret không nên được mặc định xem là đã mã hóa trong etcd: cần kiểm tra chính sách **encryption at rest** của API server/nhà cung cấp. Trong cluster tự quản, có thể cấu hình EncryptionConfiguration với nhà cung cấp mã hóa phù hợp; đồng thời bảo vệ khóa mã hóa, ổ đĩa và bản sao lưu.
5. **Kiểm soát bản sao lưu.** Snapshot chứa dữ liệu trạng thái nhạy cảm; mã hóa, giới hạn truy cập, giữ bản sao ở nơi độc lập và kiểm tra khả năng phục hồi.

**Không chỉnh sửa trực tiếp các khóa Kubernetes trong etcd** bằng lệnh ghi thô. Việc đó có thể phá vỡ bất biến của API, bỏ qua admission/RBAC và tạo trạng thái không nhất quán đối với controller. Quản lý tài nguyên Kubernetes qua kube-apiserver.

## 6. Sao lưu, khôi phục và vận hành an toàn

Mất quorum tạm thời khác với **mất vĩnh viễn dữ liệu trạng thái**. Quorum giúp giữ nhất quán và tiếp tục hoạt động khi còn đa số thành viên; **quorum không thay cho backup** nếu dữ liệu bị xóa nhầm, hỏng hàng loạt, ransomware hoặc cần khôi phục về một thời điểm trước đó.

### Quy trình sao lưu điển hình

1. Xác định mô hình triển khai và đường dẫn chứng thư qua tài liệu của cụm thực tế. Bảo đảm có quyền thích hợp nhưng hạn chế tối đa việc phân phối khóa riêng.
2. Tạo snapshot nhất quán qua API bảo trì của etcd, ví dụ *etcdctl snapshot save* với chứng thư client hợp lệ. Tên endpoint, chứng thư và vị trí lưu tùy hệ thống.
3. Kiểm tra metadata và tính sử dụng được của snapshot bằng công cụ tương ứng phiên bản etcd (ví dụ *etcdutl snapshot status* ở các phiên bản hỗ trợ).
4. Lưu snapshot ở nơi tách biệt, mã hóa và thử diễn tập khôi phục trên môi trường riêng. Ghi lại thời điểm snapshot, phiên bản etcd/Kubernetes và quy trình tái tạo control plane.

Ví dụ minh họa cho môi trường đã cấp sẵn công cụ và chứng thư (thay các đường dẫn theo cấu hình thực, không chạy nguyên xi trên production):

~~~bash
# Snapshot nhất quán từ một endpoint etcd đang hoạt động
etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/path/to/ca.crt \
  --cert=/path/to/client.crt \
  --key=/path/to/client.key \
  snapshot save snapshot.db

# Kiểm tra snapshot bằng etcdutl nếu phiên bản đang dùng hỗ trợ
etcdutl snapshot status snapshot.db --write-out=table
~~~

Việc copy tùy tiện thư mục dữ liệu của etcd khi server đang chạy **không tương đương** một snapshot nhất quán. Khôi phục disaster recovery là thao tác có khả năng thay thế trạng thái toàn cluster; thường cần dừng hoặc cách ly các tiến trình liên quan, khôi phục snapshot vào các data directory phù hợp, tái lập cấu hình member/cluster, xử lý revision và khởi động control plane theo runbook của đúng bản phân phối. **Không khôi phục trực tiếp lên cluster đang hoạt động chỉ để thử lệnh.**

### Cần giám sát tín hiệu nào?

| Tín hiệu | Vì sao quan trọng | Hướng kiểm tra |
|---|---|---|
| Khả năng đạt quorum và tần suất bầu chọn leader | Mất quorum chặn các cập nhật trạng thái; bầu chọn liên tục gây chập chờn. | Member health, log etcd, sự cố mạng giữa các member. |
| Độ trễ fsync/commit của ổ lưu trữ | etcd nhạy với độ trễ ghi đĩa; đĩa chậm làm tăng thời gian phản hồi API. | Metrics etcd, độ trễ disk I/O và dung lượng. |
| Kích thước database, quota backend, cảnh báo *NOSPACE* | Hết quota có thể ngăn ghi dù node còn dung lượng hệ thống. | Metrics/alarm etcd, chính sách compaction và defragmentation có kiểm soát. |
| Độ trễ và lỗi của kube-apiserver tới etcd | Đánh giá tác động trực tiếp lên yêu cầu Kubernetes API. | Log, metric API server và kiểm tra kết nối/TLS. |
| Tuổi snapshot và kết quả diễn tập restore | Backup không kiểm thử chưa chứng minh được khả năng khôi phục. | Lịch sử snapshot, checksum, restore test trên môi trường cách ly. |

Defragmentation có thể tiêu tốn tài nguyên và tạm chặn xử lý ở member được thao tác; cần thực hiện theo đúng hướng dẫn của phiên bản etcd, thường lần lượt từng member và trong khung bảo trì phù hợp.

## 7. Nhận diện sự cố liên quan đến etcd

**Triệu chứng không đủ để kết luận nguyên nhân.** Lỗi *kubectl* có thể đến từ xác thực, kube-apiserver, đường mạng, DNS, RBAC, admission webhook hoặc etcd. Ưu tiên đối chiếu dữ liệu từ nhiều lớp.

| Triệu chứng | Khả năng liên quan đến etcd | Cách tiếp cận |
|---|---|---|
| Lệnh ghi/đọc API chậm hoặc timeout trên nhiều resource | etcd quá tải, mất kết nối, leader thay đổi hoặc không đạt quorum. | Xem readiness/log API server; đối chiếu metric, log và member health của etcd. |
| Pod cũ vẫn chạy nhưng không tạo/sửa được Deployment | Control plane có thể không ghi được trạng thái mới. | Kiểm tra API server, quorum và lỗi truy cập dữ liệu; tránh xóa Pod đang chạy để “thử”. |
| API server báo lỗi lưu trữ hoặc hết không gian | Quota backend, disk full, TLS hoặc endpoint etcd. | Kiểm tra dung lượng, cảnh báo *NOSPACE*, chứng thư và các log liên quan. |
| Một controller không nhận thay đổi mới | WATCH mất đồng bộ, lỗi kết nối API hoặc resourceVersion hết hạn; không nhất thiết do etcd hỏng. | Kiểm tra controller, retry LIST/WATCH, lỗi API và tài nguyên đích. |
| Một node báo NotReady | Có thể là kubelet hoặc mạng node; chưa đủ bằng chứng nói etcd lỗi. | Kiểm tra Node conditions, kubelet, node network và trạng thái control plane. |

Trên cluster cho phép truy cập endpoint kiểm tra sức khỏe của kube-apiserver, có thể bắt đầu bằng:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'
~~~

Trong kết quả *readyz*, các health check thường giúp khoanh vùng lỗi phụ thuộc lưu trữ (chẳng hạn *etcd*). Kết quả còn tùy phiên bản, cấu hình và quyền truy cập; một lệnh thất bại không tự chứng minh etcd lỗi.

Ở cluster kubeadm với stacked etcd, có thể quan sát các mirror Pod nếu API còn phục vụ:

~~~bash
kubectl -n kube-system get pods -l component=etcd -o wide
~~~

Lệnh này **không áp dụng cho mọi cluster**: external etcd và managed control plane có thể không hiển thị Pod etcd trong namespace *kube-system*. Khi Kubernetes API mất kết nối hoàn toàn, cần sử dụng đường quản trị control plane/etcd do đơn vị vận hành cung cấp.

## 8. Thực hành: quan sát dữ liệu trạng thái qua Kubernetes API

**Điều kiện:** một cluster thực hành (ví dụ kind hoặc minikube), cấu hình *kubectl* đã kết nối và quyền tạo/xóa namespace, Deployment. Bài thực hành **không cần** truy cập trực tiếp etcd.

### Bước 1 — Tạo tài nguyên có trạng thái mong muốn

~~~bash
kubectl create namespace etcd-lab
kubectl -n etcd-lab create deployment web --image=nginx:stable --replicas=3
kubectl -n etcd-lab get deployment web
~~~

Trong kết quả của lệnh cuối, quan sát cột *READY* và thời điểm Pod được khởi chạy. Nếu image không kéo được hoặc node thiếu tài nguyên, Deployment có thể chưa đạt 3/3; sự chênh lệch đó là dữ liệu hữu ích để phân tích trạng thái.

### Bước 2 — Phân biệt spec, status và resourceVersion

~~~bash
kubectl -n etcd-lab get deployment web -o yaml
kubectl -n etcd-lab get replicaset
kubectl -n etcd-lab get pods -o wide
~~~

Trong YAML của Deployment, tìm:

- *spec.replicas*: số lượng replica được yêu cầu.
- *status.replicas*, *status.readyReplicas*, *status.availableReplicas*: các số liệu controller ghi nhận. Một trường *status* có thể chưa xuất hiện khi chưa có giá trị.
- *metadata.resourceVersion*: phiên bản tài nguyên do API cung cấp, dùng để phối hợp cập nhật/quan sát; không suy ra thời gian hoặc số lần rollout từ giá trị này.

Hãy so sánh các trường ấy với số Pod Ready trong danh sách. Đó là cách quan sát **trạng thái được lưu qua API** thay vì đoán từ số container đang chạy.

### Bước 3 — Thay đổi desired state và xem controller hội tụ

Ở terminal thứ nhất:

~~~bash
kubectl -n etcd-lab get deployment web --watch
~~~

Ở terminal thứ hai:

~~~bash
kubectl -n etcd-lab scale deployment/web --replicas=5
kubectl -n etcd-lab rollout status deployment/web
kubectl -n etcd-lab get deployment web -o yaml
~~~

Giải thích kết quả: thao tác *scale* thay đổi *spec.replicas* qua kube-apiserver; các controller phản ứng với thay đổi, tạo thêm Pod và cập nhật *status*. Watch cho phép thấy các trạng thái trung gian. Mọi giai đoạn này có thể mất thời gian, và nếu không đủ tài nguyên thì không nhất thiết đạt 5/5.

### Bước 4 — Dọn dẹp môi trường thực hành

Dừng lệnh *--watch* bằng Ctrl+C, sau đó:

~~~bash
kubectl delete namespace etcd-lab
~~~

Chỉ xóa namespace thực hành vừa tạo; lệnh này cũng xóa các tài nguyên trong namespace đó. Kiểm tra lại bằng *kubectl get namespace etcd-lab* nếu cần.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “etcd điều khiển Pod chạy.” | etcd lưu trạng thái; controller, scheduler, kubelet và runtime thực hiện điều phối. |
| “Mọi lần chạy kubectl get đều đọc trực tiếp etcd.” | Truy cập thông qua kube-apiserver; API server có thể dùng cache và cơ chế đọc nhất quán thích hợp. |
| “Cứ có nhiều API server là dữ liệu an toàn.” | Tính sẵn sàng của API server và quorum/bản sao lưu etcd là hai vấn đề riêng. |
| “Ba member chịu lỗi ba máy.” | Cụm ba member cần quorum hai, nên chỉ chịu được một member mất kết nối/hỏng đồng thời. |
| “status = thực tế tuyệt đối tại thời điểm truy vấn.” | Status là quan sát đã được báo cáo và lưu, có thể đến chậm so với node. |
| “Secret mặc nhiên an toàn vì Kubernetes có RBAC.” | RBAC bảo vệ đường Kubernetes API; còn phải bảo vệ etcd, mã hóa at rest và backup. |
| “Có quorum thì khỏi cần snapshot.” | Quorum giải quyết tính nhất quán/sẵn sàng trước một số lỗi; snapshot phục vụ phục hồi dữ liệu khi xảy ra mất mát hoặc xóa nhầm. |

## 10. Câu hỏi tự kiểm tra

1. Vì sao một controller của Kubernetes nên dùng LIST/WATCH qua kube-apiserver thay vì mở kết nối thẳng đến etcd?
2. Một cụm etcd năm member cần bao nhiêu member còn liên lạc để ghi thành công? Vì sao việc mất ba member khiến control plane gặp vấn đề dù các Pod cũ có thể vẫn đang chạy?
3. Deployment khai báo năm replica nhưng chỉ ba Pod Ready. Trường nào thể hiện số mong muốn, trường nào thể hiện trạng thái quan sát và ai thực hiện quá trình thu hẹp chênh lệch?
4. Vì sao không nên diễn giải *resourceVersion* như một đồng hồ thời gian hoặc tự tính toán trên giá trị của nó?
5. Nếu cần khôi phục cluster sau khi dữ liệu etcd bị xóa nhầm, tại sao backup cần được thử restore trên môi trường cách ly trước khi có sự cố?

**Ghi nhớ:** etcd là nền tảng lưu trữ trạng thái Kubernetes API, kube-apiserver là lớp giao tiếp chính thức, còn reconciliation là quá trình khiến thực tế tiến gần trạng thái mong muốn. Hiểu rõ ba vai trò này giúp triển khai, cập nhật, quan sát và xử lý sự cố Kubernetes an toàn hơn.
