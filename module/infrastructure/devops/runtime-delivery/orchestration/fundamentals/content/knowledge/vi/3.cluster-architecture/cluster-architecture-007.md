# Đánh giá ảnh hưởng khi API, kho trạng thái hoặc nút điều khiển gặp lỗi

## 1. Nhìn đúng ranh giới giữa control plane và data plane

Một cluster điều phối container có thể tiếp tục chạy ứng dụng trong khi một phần control plane đang gặp sự cố. Điều này xảy ra vì control plane chịu trách nhiệm tiếp nhận yêu cầu, lưu trạng thái cluster và điều phối thay đổi; còn các node worker cùng container runtime thực thi workload và chuyển tiếp lưu lượng. Hai phần liên hệ chặt chẽ nhưng không thực hiện cùng một công việc.

Trong Kubernetes, các thành phần chính của control plane gồm:

- **kube-apiserver:** cổng giao tiếp với Kubernetes API. Thành phần này xác thực và phân quyền yêu cầu, áp dụng admission policy, đọc hoặc ghi đối tượng API và cung cấp cơ chế watch để các thành phần theo dõi thay đổi.
- **etcd:** kho dữ liệu key-value phân tán lưu trạng thái bền vững của cluster, chẳng hạn object, cấu hình và metadata. API server sử dụng etcd làm nơi lưu trữ.
- **kube-scheduler:** theo dõi Pod chưa được gán node, đánh giá tài nguyên và ràng buộc, sau đó chọn node phù hợp.
- **kube-controller-manager:** chạy các controller liên tục đối chiếu trạng thái hiện tại với trạng thái mong muốn, ví dụ Deployment, ReplicaSet, Node và EndpointSlice controller.
- **cloud-controller-manager (nếu dùng):** tích hợp cluster với dịch vụ của nhà cung cấp hạ tầng, chẳng hạn quản lý node, route hoặc load balancer bên ngoài.

Trên worker node, kubelet theo dõi Pod được giao cho node, làm việc với container runtime để tạo và duy trì container, đồng thời báo cáo tình trạng về API server. CNI cung cấp kết nối mạng cho Pod; CSI hỗ trợ gắn và tháo volume. Ứng dụng, container và đường truyền dữ liệu giữa các Pod thường tiếp tục hoạt động dựa trên cấu hình đã được triển khai tại node.

Luồng khái quát:

```mermaid
flowchart TB
    U[Người vận hành và API clients] --> LB[API endpoint / load balancer]
    LB --> API1[kube-apiserver 1]
    LB --> API2[kube-apiserver 2]
    API1 <--> ETCD[(etcd cluster)]
    API2 <--> ETCD
    API1 <--> S[kube-scheduler]
    API1 <--> C[kube-controller-manager]
    API1 <--> K1[kubelet trên worker]
    API1 <--> K2[kubelet trên worker]
    K1 --> R1[Container runtime và Pod]
    K2 --> R2[Container runtime và Pod]
    R1 <--> NET[Mạng workload / Service data path]
    R2 <--> NET
```

Sơ đồ cho thấy API server là điểm giao tiếp của các thành phần điều khiển, etcd giữ trạng thái bền vững, còn kubelet và runtime thực thi workload trên node. Sơ đồ được rút gọn: các thành phần còn trao đổi watch, lease, event và nhiều API khác; lưu lượng ứng dụng không nhất thiết đi xuyên qua API server.

Vì vậy, khi một thành phần điều khiển hỏng, cần trả lời hai câu hỏi riêng: **cluster còn điều khiển được thay đổi mới hay không**, và **workload đang chạy có tiếp tục phục vụ hay không**. Một câu trả lời không tự động quyết định câu còn lại.

## 2. Các loại lỗi và phạm vi ảnh hưởng

| Thành phần gặp lỗi | Ảnh hưởng trực tiếp tới control plane | Ảnh hưởng thường gặp tới workload đang chạy |
|---|---|---|
| kube-apiserver hoặc API endpoint | Client và các thành phần không thể gửi/nhận API ổn định; thao tác đọc, ghi và watch bị gián đoạn | Container hiện có thường tiếp tục chạy; thay đổi cấu hình, tạo Pod và cập nhật trạng thái bị trì hoãn |
| etcd mất quorum hoặc không truy cập được | API server không thể đọc/ghi trạng thái bền vững một cách tin cậy; nhiều API operation lỗi hoặc timeout | Pod và container đang chạy thường vẫn hoạt động; điều phối và tự phục hồi phụ thuộc control plane bị suy giảm |
| kube-scheduler | Pod mới chưa được gán node; hàng đợi Pod Pending tăng | Pod đã được gán node tiếp tục chạy; workload không cần tạo Pod mới có thể ít bị ảnh hưởng |
| kube-controller-manager | Các vòng reconcile do controller quản lý dừng hoặc chậm | Workload hiện hữu có thể tiếp tục chạy, nhưng replica, rollout, endpoint, node health và tự phục hồi có thể không được cập nhật |
| Một control-plane node | Thành phần đặt trên node đó mất đi; mức ảnh hưởng tùy kiến trúc HA và cách đặt etcd | Nếu còn control plane khỏe mạnh và worker độc lập, workload thường tiếp tục chạy |
| Toàn bộ control plane | Không còn khả năng quản lý cluster qua API hoặc reconcile | Data plane có thể tiếp tục chạy trong một khoảng thời gian, nhưng cluster mất khả năng điều phối và phản ứng với thay đổi |

Các tác động trong bảng là hành vi điển hình, không phải cam kết giống nhau ở mọi cluster. Phiên bản Kubernetes, topology, cấu hình mạng, CNI, CSI, Service proxy, admission webhook và ứng dụng phụ thuộc API có thể làm phạm vi ảnh hưởng khác đi.

## 3. Khi kube-apiserver hoặc API endpoint gặp lỗi

kube-apiserver tiếp nhận phần lớn thao tác quản trị và là điểm giao tiếp giữa client với các thành phần control plane. Nếu API endpoint không truy cập được, người vận hành có thể gặp timeout, lỗi kết nối hoặc lỗi HTTP khi chạy kubectl. Controller và kubelet cũng không thể watch hoặc gửi cập nhật qua API như bình thường.

**Điều thường vẫn hoạt động:** container đang chạy không cần gọi API server cho từng lệnh xử lý request. Kubelet đã nhận Pod assignment có thể tiếp tục quản lý container trên node. Luồng mạng đã được cấu hình tại node thường tiếp tục chuyển tiếp traffic. Một Service đang có endpoint và rule dữ liệu đã được cài đặt có thể tiếp tục phục vụ.

**Điều bị ảnh hưởng:** người vận hành không thể tin cậy vào thao tác tạo hoặc cập nhật object; scheduler không thể ghi binding Pod; controller không thể ghi kết quả reconcile; kubelet không thể cập nhật trạng thái và lease lên API. Nếu một Pod bị lỗi trong thời gian API gián đoạn, việc tạo Pod thay thế có thể không diễn ra đúng hạn. Nếu node mất kết nối, control plane cũng khó nhận biết tình trạng mới.

Lỗi có thể xuất phát từ nhiều nơi: tiến trình API server dừng, load balancer không có backend khỏe mạnh, DNS sai, firewall hoặc routing chặn kết nối, chứng chỉ hết hạn, API server quá tải CPU/bộ nhớ, admission webhook bị treo hoặc API server không truy cập được etcd. Cần xác định điểm hỏng trước khi khởi động lại hàng loạt thành phần.

Các tín hiệu hữu ích:

- API endpoint không mở được kết nối hoặc trả lỗi 5xx/timeout.
- Số lượng request lỗi tăng, độ trễ API tăng hoặc request bị giới hạn do quá tải.
- `/readyz` báo một hoặc nhiều dependency chưa sẵn sàng.
- Các thành phần client báo lỗi watch, reconnect hoặc lỗi xác thực chứng chỉ.

Một API server trong cụm HA có thể hỏng trong khi các API server khác vẫn phục vụ. Khi đó cần kiểm tra load balancer, health check và trạng thái từng backend. Nếu chỉ một backend lỗi, loại backend đó khỏi pool và khôi phục nó theo quy trình vận hành. Nếu tất cả backend đều lỗi, cần kiểm tra dependency chung như etcd, mạng, chứng chỉ và tài nguyên máy.

## 4. Khi etcd mất kết nối hoặc mất quorum

etcd lưu trạng thái bền vững mà Kubernetes API server cần để quản lý cluster. etcd sử dụng cơ chế đồng thuận Raft: một thay đổi cần được đa số thành viên xác nhận mới có thể commit. Với cụm có N thành viên, số phiếu cần thiết là:

```text
quorum = floor(N / 2) + 1
```

Ví dụ:

| Số thành viên etcd | Số thành viên cần để có quorum | Số thành viên có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Vì vậy, cụm ba thành viên có thể chịu được một thành viên hỏng; nếu hai thành viên không thể liên lạc, cụm không còn quorum. Thêm thành viên không có nghĩa là tăng khả năng chịu lỗi tuyến tính: cụm năm thành viên chịu được tối đa hai thành viên mất, còn cụm bốn thành viên vẫn chỉ cần ba phiếu và cũng chỉ chịu được một thành viên mất. Các triển khai thường chọn số thành viên lẻ để có hiệu quả chịu lỗi tốt hơn.

Khi etcd mất quorum, API server không thể cam kết các thay đổi trạng thái bền vững. Các API operation cần truy cập kho trạng thái có thể lỗi hoặc timeout; readiness của API server thường cũng bị ảnh hưởng vì dependency kiểm tra không đạt. Một số kết quả đọc có thể còn được phục vụ trong điều kiện nhất định, nhưng không được suy luận rằng API vẫn hoạt động đầy đủ hoặc dữ liệu phản ánh trạng thái mới nhất.

**Điều thường vẫn hoạt động:** Pod và container đã chạy trên worker không cần etcd cho từng request. Ứng dụng có thể tiếp tục xử lý traffic nếu mạng, storage và các dịch vụ phụ thuộc còn khỏe mạnh.

**Điều bị ảnh hưởng:** mọi thay đổi cần lưu vào API bị cản trở; controller không thể duy trì trạng thái mong muốn; thông tin mới về node, Pod, endpoint hoặc cấu hình không được cập nhật đáng tin cậy. Việc khôi phục Pod sau sự cố, rollout hoặc autoscaling có thể bị đình trệ.

Ngoài mất thành viên, etcd có thể suy giảm vì:

- Disk latency cao, disk đầy hoặc filesystem gặp lỗi khiến thao tác ghi chậm.
- Mạng giữa các thành viên bị phân mảnh hoặc độ trễ cao, gây mất heartbeat và thay đổi leader.
- Backend database vượt quota hoặc database lớn làm tăng thời gian xử lý.
- CPU, bộ nhớ hoặc I/O bị tranh chấp với workload khác.
- Chứng chỉ peer/client hết hạn hoặc cấu hình TLS không khớp.

Không nên xóa file dữ liệu, xóa member hoặc khởi tạo lại etcd một cách tùy tiện để xử lý mất quorum. Những hành động đó có thể làm mất dữ liệu hoặc khiến các thành viên còn lại không thể khôi phục cùng một lịch sử. Khi quorum mất, cần xác định chính xác trạng thái các member và thực hiện quy trình phục hồi đã được kiểm thử, thường dựa trên snapshot nhất quán.

## 5. Khi scheduler hoặc controller manager gặp lỗi

Scheduler và controller manager là hai phần khác nhau của vòng điều phối.

**Scheduler quyết định Pod sẽ chạy ở node nào.** Khi scheduler dừng, Pod chưa được gán node thường ở trạng thái Pending và không thể bắt đầu thực thi. Pod đã được gán node vẫn do kubelet tại node quản lý nên tiếp tục chạy. Việc một Pod Pending có thể do scheduler hỏng, nhưng cũng có thể do thiếu CPU/bộ nhớ, node selector, affinity, taint/toleration, volume constraint hoặc quota. Không kết luận scheduler hỏng chỉ từ số lượng Pod Pending.

**Controller manager duy trì các quan hệ mong muốn.** Khi controller manager dừng, các controller do nó quản lý không thể tiếp tục reconcile. Ví dụ:

- Deployment controller và ReplicaSet controller có thể không tạo hoặc xóa replica theo yêu cầu.
- Node controller không xử lý kịp tình trạng node mất kết nối.
- EndpointSlice controller có thể không cập nhật endpoint khi Pod thay đổi.
- Job controller không tiếp tục tạo hoặc theo dõi Pod của Job.
- HPA controller không cập nhật số replica theo chỉ số như dự kiến.

Pod đang chạy không bị dừng chỉ vì controller manager ngừng hoạt động. Tuy nhiên, nếu một Pod bị xóa hoặc node hỏng, hệ thống có thể không tạo bản thay thế. Một số thay đổi của Service discovery, Job, rollout hoặc autoscaling có thể bị chậm. Traffic hiện có có thể vẫn đi qua cấu hình endpoint trước đó; endpoint cũ có thể tồn tại lâu hơn dự kiến nếu controller không cập nhật.

Trong cấu hình HA, scheduler và controller manager thường chạy nhiều bản sao nhưng sử dụng leader election để chỉ một bản sao giữ vai trò active tại một thời điểm. Khi leader gặp lỗi, một bản sao khác có thể giành quyền sau thời gian lease và tiếp tục công việc. Trong khoảng chuyển giao, reconcile có thể tạm ngừng hoặc chậm. Cần kiểm tra log, lease và tình trạng API trước khi kết luận toàn bộ controller đã mất.

## 6. Khi một control-plane node gặp lỗi

Control-plane node là máy chủ chạy một hoặc nhiều thành phần điều khiển. Một số cluster đặt etcd cùng API server trên một node (stacked etcd); cluster khác dùng cụm etcd riêng (external etcd). Vì vậy, hỏng một máy có thể đồng thời làm mất API server, scheduler, controller manager và một thành viên etcd, hoặc chỉ làm mất một phần các thành phần đó.

Trong kiến trúc HA, việc mất một control-plane node không nhất thiết làm cluster ngừng hoạt động. API server còn lại có thể tiếp tục nhận request; scheduler và controller manager còn lại có thể tiếp quản vai trò leader; etcd có thể tiếp tục nếu vẫn giữ quorum. Tuy nhiên, năng lực dự phòng đã giảm và các lỗi tiếp theo có thể gây gián đoạn lớn hơn.

Ví dụ với ba control-plane node có etcd stacked:

- Một node hỏng: hai thành viên etcd còn lại vẫn có thể đạt quorum; API server trên hai node còn lại có thể tiếp tục phục vụ.
- Node thứ hai hỏng trước khi node đầu được phục hồi: chỉ còn một trong ba thành viên etcd, không đủ quorum; các API operation phụ thuộc etcd bị ảnh hưởng nghiêm trọng.
- Node hỏng được bật lại nhưng dữ liệu etcd cũ hoặc mạng chưa ổn định: cần xác minh member đã tham gia lại an toàn và cụm đã ổn định trước khi coi dự phòng được khôi phục.

Nếu cluster chỉ có một control-plane node, lỗi node đó thường làm mất toàn bộ khả năng quản trị cluster cho tới khi node được phục hồi. Worker node và workload có thể vẫn hoạt động, nhưng không còn control plane sẵn sàng để xử lý thay đổi.

## 7. Đánh giá tác động theo thời gian và loại hoạt động

Khi sự cố xảy ra, phân loại hoạt động giúp tránh đánh giá quá mức hoặc bỏ sót rủi ro.

| Hoạt động | Khi API/etcd gián đoạn | Khi scheduler gián đoạn | Khi controller manager gián đoạn |
|---|---|---|---|
| Request tới container đang chạy | Thường tiếp tục nếu data path và dependency khỏe | Tiếp tục | Tiếp tục |
| Tạo Pod mới | Không thể hoàn tất nếu không ghi được trạng thái; Pod không được điều phối | Pod thường Pending vì chưa được gán node | Replica controller có thể không tạo Pod; Pod đã tạo nhưng chưa schedule cũng không được xử lý |
| Pod hỏng cần thay thế | Việc quan sát và tạo thay thế có thể bị chậm | Controller có thể tạo Pod nhưng Pod mới chưa được schedule | Controller không tạo được Pod thay thế |
| Cập nhật Deployment/rollout | API write hoặc reconcile có thể thất bại | Pod mới có thể Pending | Rollout và điều chỉnh replica có thể dừng/chậm |
| Cập nhật endpoint | API/controller không thể cập nhật đáng tin cậy | Không phải tác động chính | EndpointSlice controller có thể ngừng cập nhật |
| Autoscaling | Thay đổi mong muốn không thể lưu hoặc áp dụng ổn định | Replica tăng thêm có thể Pending | HPA controller có thể không điều chỉnh replica |
| Quan sát tình trạng node | Kubelet không gửi được báo cáo/lease qua API | Ít liên quan trực tiếp | Node controller có thể không xử lý được báo cáo đã nhận |

Bảng này giúp đặt câu hỏi vận hành cụ thể: request hiện có còn phục vụ không; khả năng tạo workload mới còn không; khả năng thay thế khi có lỗi còn không; và trạng thái hiển thị có còn mới hay không. Đó là các mức suy giảm khác nhau và cần mức độ ưu tiên khác nhau.

## 8. Quy trình chẩn đoán khi control plane gặp sự cố

Bắt đầu bằng cách xác định phạm vi ảnh hưởng. Nếu chỉ kubectl không kết nối được, chưa thể kết luận ứng dụng đã ngừng chạy. Dùng kiểm tra từ một điểm mạng độc lập và kiểm tra request thực tế tới ứng dụng để phân biệt lỗi quản trị với lỗi phục vụ.

### Bước 1: Kiểm tra API endpoint

```bash
# Kiểm tra các node qua Kubernetes API
kubectl get nodes -o wide

# Kiểm tra readiness của API server
kubectl get --raw='/readyz?verbose'

# Kiểm tra liveness của API server
kubectl get --raw='/livez?verbose'

# Kiểm tra các Pod control plane nếu cluster triển khai chúng trong kube-system
kubectl get pods -n kube-system -o wide
```

Nếu lệnh không truy cập được API, kiểm tra DNS, load balancer, port, route, firewall, chứng chỉ và log của API server trên control-plane node. Với cluster dùng static Pod, có thể cần kiểm tra container qua runtime trên node vì Kubernetes API có thể đang không sẵn sàng.

### Bước 2: Kiểm tra etcd

Trên máy quản trị etcd, dùng `etcdctl` với endpoint và thông tin TLS đúng của cluster:

```bash
# Kiểm tra sức khỏe các endpoint trong cluster
etcdctl endpoint health --cluster

# Xem trạng thái member và leader
etcdctl endpoint status --cluster -w table

# Liệt kê thành viên
etcdctl member list -w table
```

Đồng thời kiểm tra dung lượng filesystem, I/O latency, log etcd, kết nối peer, chứng chỉ và cảnh báo quota. Không đưa thông tin xác thực hoặc nội dung khóa riêng vào log hay kênh chia sẻ.

### Bước 3: Kiểm tra scheduler và controller manager

Nếu API còn hoạt động, kiểm tra Pod/log của các thành phần control plane trong `kube-system`, lease leader election và event. Nếu API không hoạt động, kiểm tra trực tiếp log container hoặc dịch vụ trên control-plane node. Với scheduler, xem Pod Pending và lý do scheduling; với controller manager, xem độ trễ reconcile, lỗi watch và work queue.

### Bước 4: Kiểm tra data plane riêng

Trên worker node, kiểm tra kubelet, container runtime, trạng thái container, mạng và volume. Kiểm tra trực tiếp endpoint ứng dụng và các dependency như DNS, database, message broker. Kết quả `Running` hoặc `Ready` là tín hiệu hữu ích nhưng vẫn nên đối chiếu với request và chỉ số nghiệp vụ.

Các tín hiệu giám sát nên có gồm:

- API server: request rate, tỷ lệ lỗi, độ trễ, số kết nối và tình trạng readiness.
- etcd: leader changes, peer round-trip time, commit/apply latency, disk fsync latency, database size và quota.
- Scheduler: số Pod chưa schedule, thời gian chờ scheduling, số lần retry và lý do không thể schedule.
- Controller manager: độ sâu work queue, số lần retry, thời gian xử lý reconcile và lỗi gọi API.
- Node: heartbeat/lease, trạng thái kubelet, dung lượng đĩa, CPU, bộ nhớ và tình trạng runtime.

## 9. Khôi phục và giảm xác suất tái diễn

Thứ tự khôi phục nên đi từ dependency nền tảng tới thành phần điều phối, sau đó xác minh workload:

1. **Ổn định hạ tầng và mạng.** Xác minh DNS, routing, firewall, thời gian hệ thống, chứng chỉ, filesystem và tài nguyên CPU/bộ nhớ. Sửa nguyên nhân làm các thành phần không thể liên lạc.
2. **Khôi phục etcd và quorum.** Xác định member nào còn dữ liệu hợp lệ, member nào mất kết nối và liệu quorum còn tồn tại. Nếu còn quorum, khôi phục member hỏng theo quy trình membership đã được kiểm soát. Nếu mất quorum, thực hiện quy trình phục hồi từ snapshot đã kiểm chứng và tuân thủ tài liệu của phiên bản etcd đang dùng. Không xóa dữ liệu member tùy tiện hoặc khởi tạo các member với lịch sử không nhất quán.
3. **Khôi phục API server.** Xác nhận API server kết nối được tới etcd, readiness đạt và load balancer chỉ đưa request tới backend khỏe mạnh.
4. **Khôi phục scheduler và controller manager.** Xác nhận leader election ổn định, watch được API và các controller bắt đầu reconcile. Theo dõi Pod Pending, replica thiếu và endpoint chưa cập nhật.
5. **Kiểm chứng workload.** Xác nhận Pod, Service, volume, DNS và request nghiệp vụ. Theo dõi rollout, số replica Ready/Available và tỷ lệ lỗi trước khi đóng sự cố.
6. **Đánh giá dữ liệu và khoảng trống.** Xác định các thay đổi API nào thất bại trong thời gian gián đoạn, thao tác nào cần thực hiện lại và có trạng thái nào bị lệch cần đối chiếu với nguồn cấu hình có thẩm quyền.

Để giảm tác động của lỗi tương lai, cluster production thường cần nhiều API server sau một endpoint cân bằng tải; etcd có số thành viên phù hợp và phân bố qua các failure domain; scheduler/controller manager có leader election; control-plane node có tài nguyên và I/O riêng; cùng với backup snapshot etcd định kỳ. Backup chỉ có giá trị khi đã kiểm tra khả năng khôi phục, thời gian khôi phục và lượng dữ liệu có thể mất (RTO/RPO).

Nên giám sát sớm chứng chỉ sắp hết hạn, disk gần đầy, latency ghi etcd, API request lỗi, leader election bất thường và số Pod Pending. Thực hiện diễn tập mất một control-plane node hoặc một etcd member trong môi trường có kiểm soát giúp xác nhận topology HA thực sự chịu được lỗi như thiết kế. Sau diễn tập, phải khôi phục đủ dự phòng trước khi thực hiện thử nghiệm tiếp theo.

## 10. Tình huống thực hành: mất quorum etcd trong cluster ba control-plane node

Một cluster có ba control-plane node, mỗi node chạy một API server và một thành viên etcd. Một thành viên etcd mất kết nối do lỗi đĩa. Hai thành viên còn lại vẫn có quorum, nên API có thể tiếp tục hoạt động, dù mức dự phòng đã giảm. Sau đó, một sự cố mạng làm thành viên thứ hai mất kết nối. Lúc này chỉ còn một trong ba thành viên có thể tham gia đồng thuận, không đủ quorum.

Có thể đánh giá tác động theo trình tự:

1. **Trước khi mất quorum:** API server có thể ghi trạng thái; workload mới vẫn có thể được tạo và điều phối. Cảnh báo thành viên etcd mất kết nối là tín hiệu cần xử lý ngay vì cluster đã dùng hết một phần khả năng chịu lỗi.
2. **Sau khi mất quorum:** các thao tác cần commit trạng thái qua etcd bị lỗi hoặc timeout; API readiness có thể không đạt. kubectl apply, rollout và controller reconciliation không thể hoạt động bình thường.
3. **Trong lúc control plane suy giảm:** các Pod đang chạy có thể tiếp tục xử lý request. Tuy nhiên, nếu Pod hoặc node khác gặp lỗi, khả năng tự phục hồi và cập nhật endpoint không còn được đảm bảo.
4. **Khi khôi phục:** sửa nguyên nhân mạng/đĩa và khôi phục quorum theo đúng trạng thái member. Nếu không thể khôi phục quorum từ các member hiện có, dùng quy trình snapshot restore đã được kiểm chứng. Sau đó kiểm tra API, controller, node, Pod và request thực tế.

Bài học từ tình huống này là một cluster có thể tiếp tục phục vụ trong khi đã mất khả năng quản trị. Việc traffic vẫn thành công không phải bằng chứng rằng control plane đã khỏe mạnh; ngược lại, kubectl lỗi cũng không chứng minh mọi container đã dừng. Cần kiểm tra độc lập cả hai mặt.

## 11. Tự kiểm tra

1. Khi kube-apiserver ngừng hoạt động trong vài phút, vì sao một Pod đang chạy vẫn có thể tiếp tục xử lý request?
2. Cụm etcd có ba thành viên cần tối thiểu bao nhiêu thành viên để giữ quorum? Nếu hai thành viên mất kết nối thì điều gì xảy ra?
3. Scheduler ngừng hoạt động ảnh hưởng trực tiếp tới Pod đã được gán node hay Pod chưa được gán node?
4. Nếu controller manager ngừng hoạt động, vì sao một Pod bị xóa có thể không được tạo bản thay thế dù Deployment vẫn yêu cầu đủ replica?
5. Vì sao cần kiểm tra request thực tế bên cạnh trạng thái Pod khi đánh giá sự cố control plane?

**Gợi ý trả lời:** Pod đã chạy được kubelet và runtime tại node duy trì; request không cần API server cho từng lần xử lý. etcd ba thành viên cần hai phiếu, nên mất hai thành viên sẽ mất quorum. Scheduler chủ yếu ảnh hưởng Pod chưa được gán node; Pod đã được gán vẫn do kubelet quản lý. Controller manager thực hiện các vòng reconcile nên khi dừng, replica controller không tạo Pod thay thế. Trạng thái Pod không bao quát mọi lỗi mạng, storage hoặc dependency của nghiệp vụ; cần kiểm tra request và các tín hiệu ứng dụng.
