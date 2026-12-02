# Bản đồ khái niệm: cụm, nút, workload, bản sao, bộ lập lịch và bộ điều khiển

## Vì sao cần một bản đồ khái niệm?

Một container có thể chạy tốt trên máy cá nhân, nhưng một hệ thống thực tế thường cần nhiều container, nhiều bản sao, nhiều máy và khả năng tiếp tục phục vụ khi một thành phần gặp sự cố. Khi đó, ta cần một lớp điều phối để quyết định workload nào phải chạy, chạy ở đâu, có bao nhiêu bản sao và làm gì khi trạng thái thực tế lệch khỏi trạng thái mong muốn.

Kubernetes là một nền tảng điều phối container phổ biến. Kubernetes cung cấp các đối tượng khai báo để mô tả trạng thái mong muốn, sau đó các thành phần trong cluster phối hợp đưa hệ thống về trạng thái đó. Để hiểu các tính năng như rollout, tự phục hồi, autoscaling hay chẩn đoán sự cố, trước hết cần phân biệt sáu khái niệm nền tảng:

- **Cluster (cụm):** toàn bộ môi trường Kubernetes, gồm control plane và các node.
- **Node (nút):** máy tính tham gia cluster và cung cấp tài nguyên để chạy Pod.
- **Workload:** đối tượng mô tả cách tạo và quản lý các Pod phục vụ một nhiệm vụ.
- **Replica (bản sao):** một Pod thuộc cùng workload với các Pod khác, cùng thực hiện một vai trò.
- **Scheduler (bộ lập lịch):** thành phần chọn node phù hợp cho Pod chưa được gán node.
- **Controller (bộ điều khiển):** thành phần liên tục so sánh trạng thái mong muốn với trạng thái quan sát được và thực hiện thay đổi để hai trạng thái tiến gần nhau.

Các khái niệm này liên quan chặt chẽ nhưng không thay thế cho nhau. Workload mô tả điều cần duy trì; controller hiện thực hóa yêu cầu đó; scheduler chọn nơi chạy Pod; kubelet trên node phối hợp với container runtime để khởi chạy container.

## 1. Cluster: môi trường điều phối tổng thể

Một **Kubernetes cluster** là tập hợp các thành phần điều khiển và các node chạy ứng dụng. Cluster cung cấp một mặt phẳng quản lý chung: người vận hành gửi yêu cầu tới API của Kubernetes, còn các thành phần bên trong phối hợp thực hiện yêu cầu trên những máy phù hợp.

Cluster thường được nhìn qua hai nhóm thành phần:

| Nhóm | Vai trò | Thành phần tiêu biểu |
|---|---|---|
| Control plane | Lưu trạng thái cluster, tiếp nhận yêu cầu và điều phối hoạt động | `kube-apiserver`, `etcd`, `kube-scheduler`, `kube-controller-manager` |
| Worker nodes | Cung cấp CPU, bộ nhớ, mạng và môi trường chạy Pod | `kubelet`, container runtime, thành phần mạng của node |

Một số thành phần quan trọng của control plane:

- **kube-apiserver** cung cấp Kubernetes API. Các lệnh `kubectl`, controller và những thành phần khác đọc hoặc thay đổi đối tượng cluster thông qua API server.
- **etcd** lưu trữ dữ liệu trạng thái của cluster dưới dạng key-value. API server là giao diện truy cập được các thành phần Kubernetes sử dụng; ứng dụng thông thường không nên truy cập trực tiếp etcd.
- **kube-scheduler** theo dõi các Pod chưa được gán node và quyết định node đích cho từng Pod.
- **kube-controller-manager** chạy nhiều controller tích hợp, mỗi controller phụ trách một loại trạng thái hoặc tài nguyên.

Trên worker node, **kubelet** nhận thông tin về Pod được giao cho node đó và phối hợp với container runtime để bảo đảm các container tương ứng được chạy. Runtime chịu trách nhiệm tải image khi cần và tạo, chạy, dừng container. Mạng Pod và Service còn phụ thuộc vào plugin mạng cùng các thành phần dataplane của cluster.

Sơ đồ dưới đây thể hiện luồng khái quát, không phải thứ tự đồng bộ tuyệt đối của mọi thao tác:

```mermaid
flowchart TB
    U[Người vận hành hoặc CI/CD] -->|Khai báo trạng thái mong muốn| API[kube-apiserver]
    API <--> DB[(etcd)]
    API --> C[Controllers]
    API --> S[kube-scheduler]
    C -->|Tạo hoặc cập nhật Pod| API
    S -->|Gán Pod vào node| API
    API -->|Thông tin Pod đã được gán| K[kubelet trên node]
    K --> R[Container runtime]
    R --> P[Container trong Pod]
```

Điểm cần nhớ là cluster quản lý trạng thái ở cấp toàn hệ thống, trong khi việc chạy container diễn ra trên từng node. Một cluster có thể có một hoặc nhiều control plane node và nhiều worker node; cách triển khai cụ thể phụ thuộc yêu cầu về độ sẵn sàng, quy mô và dịch vụ Kubernetes được sử dụng.

## 2. Node: nơi Pod được thực thi

**Node** là một máy vật lý hoặc máy ảo được đăng ký vào cluster. Mỗi node có dung lượng tài nguyên hữu hạn, chẳng hạn số CPU, bộ nhớ và khả năng cung cấp tài nguyên lưu trữ hoặc mạng. Scheduler sử dụng thông tin tài nguyên và các ràng buộc của Pod để đánh giá node nào có thể nhận Pod.

Kubernetes biểu diễn node bằng đối tượng `Node`. Một số thông tin thường gặp:

- **Capacity:** tổng dung lượng tài nguyên mà node công bố.
- **Allocatable:** phần tài nguyên node có thể phân bổ cho Pod sau khi dành chỗ cho hệ thống và các tiến trình cần thiết.
- **Conditions:** trạng thái sức khỏe, ví dụ node có sẵn sàng hay đang thiếu bộ nhớ.
- **Labels:** nhãn dùng để chọn node theo thuộc tính như vùng, loại phần cứng hoặc nhóm vận hành.
- **Taints:** dấu hiệu hạn chế việc đặt Pod lên node; Pod cần có toleration tương ứng mới có thể được cân nhắc chạy tại đó.

Pod được gán vào một node trong quá trình scheduling. Sau khi được gán, kubelet trên node chịu trách nhiệm theo dõi và thực thi Pod. Nếu node mất kết nối hoặc chuyển sang trạng thái không sẵn sàng, control plane có thể đánh dấu node bất thường; các workload controller và cơ chế liên quan sẽ xử lý việc duy trì hoặc tạo lại Pod theo chính sách của workload.

Không nên hiểu node là một bản sao ứng dụng. Node là nơi cung cấp tài nguyên; một node có thể chạy nhiều Pod thuộc nhiều workload khác nhau, miễn là đáp ứng các giới hạn tài nguyên và ràng buộc liên quan.

## 3. Pod và workload: đơn vị chạy và đối tượng quản lý

Trong Kubernetes, **Pod** là đơn vị nhỏ nhất được lập lịch. Một Pod chứa một hoặc nhiều container có quan hệ chặt chẽ, cùng chia sẻ một số tài nguyên như địa chỉ IP và không gian mạng, đồng thời có thể chia sẻ volume. Mô hình phổ biến là một container ứng dụng chính trong mỗi Pod; các container phụ trợ như sidecar có thể được đặt cùng Pod khi cần chia sẻ vòng đời hoặc tài nguyên.

Pod có vòng đời riêng. Khi Pod bị xóa và được tạo lại, Pod mới có thể nhận UID và địa chỉ IP khác. Vì vậy, một Pod thường không được xem là một máy chủ có danh tính cố định để các thành phần khác kết nối trực tiếp lâu dài.

**Workload** là đối tượng cấp cao hơn mô tả cách Kubernetes tạo và quản lý Pod. Người vận hành thường khai báo workload thay vì tự tạo từng Pod. Các loại workload phổ biến gồm:

| Loại workload | Cách quản lý Pod | Trường hợp sử dụng điển hình |
|---|---|---|
| `Deployment` | Duy trì một tập Pod stateless thông qua ReplicaSet; hỗ trợ cập nhật phiên bản và rollback | Web API, frontend, dịch vụ stateless |
| `StatefulSet` | Quản lý Pod có danh tính và thứ tự ổn định; thường kết hợp với volume riêng cho từng Pod | Cơ sở dữ liệu hoặc hệ thống cần danh tính ổn định |
| `DaemonSet` | Đảm bảo Pod chạy trên các node phù hợp theo cấu hình | Agent giám sát, thu thập log hoặc plugin node |
| `Job` | Tạo Pod để hoàn thành một công việc hữu hạn | Tác vụ xử lý dữ liệu một lần |
| `CronJob` | Tạo Job theo lịch | Sao lưu định kỳ, tổng hợp dữ liệu theo giờ |

Các workload khác nhau có chính sách về danh tính, thứ tự, số lượng và vòng đời Pod khác nhau. Chọn đúng loại workload giúp Kubernetes áp dụng cơ chế quản lý phù hợp với đặc điểm ứng dụng.

## 4. Replica: số bản sao Pod cần duy trì

Với một ứng dụng cần phục vụ liên tục, chạy một Pod duy nhất có thể tạo ra điểm lỗi đơn. Workload dạng Deployment thường khai báo số lượng Pod mong muốn bằng trường `spec.replicas`. Mỗi Pod được tạo theo cùng một Pod template và thường đảm nhận cùng vai trò.

Ví dụ, nếu Deployment khai báo ba replica thì mục tiêu là duy trì ba Pod phù hợp với selector và template của Deployment. Trạng thái thực tế có thể tạm thời khác ba trong lúc rollout, node gặp sự cố hoặc controller đang xử lý thay đổi. Controller sẽ tiếp tục đối chiếu và đưa số lượng Pod về mục tiêu khi điều kiện cho phép.

Phân biệt ba con số thường được quan sát:

- **Desired replicas:** số bản sao được yêu cầu trong cấu hình.
- **Current replicas:** số Pod hiện tồn tại thuộc tập workload quản lý.
- **Ready replicas:** số Pod đã sẵn sàng nhận lưu lượng theo readiness probe và trạng thái liên quan.

Ba con số này không nhất thiết bằng nhau tại mọi thời điểm. Ví dụ, `desired=3`, `current=3`, `ready=2` có nghĩa là đã có ba Pod nhưng chỉ hai Pod đang sẵn sàng phục vụ. Nếu một Pod bị lỗi và bị thay thế, trong giai đoạn chuyển tiếp số lượng hiện tại hoặc sẵn sàng có thể thay đổi.

Trong Deployment, **ReplicaSet** là đối tượng trực tiếp duy trì số Pod theo selector và template. Deployment quản lý ReplicaSet để thực hiện rollout, giữ lịch sử revision và hỗ trợ rollback. Do đó, khi nói “Deployment có ba replica”, ta thường đang nói đến ba Pod mà ReplicaSet do Deployment quản lý.

Replica ở đây thường là bản sao của **Pod**, không đồng nghĩa với số container. Một Pod có thể chứa nhiều container; nếu Deployment có ba replica và mỗi Pod chứa hai container thì workload có ba Pod, tổng cộng sáu container ứng dụng/phụ trợ theo cấu hình đó.

Kubernetes không mặc định bảo đảm mọi replica nằm trên các node khác nhau. Muốn tăng khả năng chịu lỗi, người vận hành có thể dùng pod anti-affinity hoặc topology spread constraints để hướng các replica phân bố theo node, zone hay miền lỗi phù hợp.

## 5. Scheduler: chọn node cho Pod

**kube-scheduler** chịu trách nhiệm chọn node cho Pod chưa có node đích. Scheduler quan sát các Pod đang chờ lập lịch, đánh giá những node hiện có rồi ghi nhận quyết định gán Pod vào một node thông qua Kubernetes API.

Quá trình lập lịch có thể hiểu qua hai nhóm bước:

1. **Lọc (filtering):** loại các node không đáp ứng điều kiện bắt buộc. Ví dụ, node không đủ CPU hoặc bộ nhớ theo `requests`, không khớp `nodeSelector` hay node affinity, không đáp ứng taint/toleration, hoặc không phù hợp với ràng buộc volume.
2. **Chấm điểm (scoring):** chấm điểm các node còn lại theo chính sách và plugin lập lịch đang cấu hình, sau đó chọn node có điểm phù hợp nhất.

Các yếu tố thường ảnh hưởng đến quyết định gồm:

- `resources.requests.cpu` và `resources.requests.memory` của container trong Pod;
- nhãn node, `nodeSelector` và node affinity;
- taint trên node và toleration của Pod;
- pod affinity, pod anti-affinity và topology spread constraints;
- yêu cầu gắn volume hoặc các chính sách scheduling khác.

`requests` có ý nghĩa trực tiếp trong việc đánh giá khả năng tiếp nhận Pod. `limits` quy định mức tài nguyên tối đa mà container được phép sử dụng theo cơ chế thực thi của runtime và hệ điều hành; không nên coi `limits` là dung lượng được dành trước cho Pod khi scheduler chọn node.

Scheduler **không tự khởi chạy container**. Scheduler chỉ quyết định Pod sẽ được gán vào node nào. Sau khi quyết định được ghi nhận, kubelet trên node đó mới nhận trách nhiệm thực thi Pod thông qua container runtime. Nếu không có node phù hợp, Pod có thể ở trạng thái `Pending`; sự kiện của Pod thường cho biết lý do như thiếu tài nguyên hoặc không thỏa mãn ràng buộc.

## 6. Controller: duy trì trạng thái mong muốn

**Controller** là một vòng lặp điều khiển. Nó đọc trạng thái mong muốn từ các đối tượng trong API, quan sát trạng thái hiện tại, so sánh hai trạng thái rồi gửi yêu cầu thay đổi nếu cần. Vòng lặp tiếp tục chạy để xử lý thay đổi mới hoặc lỗi phát sinh.

Ví dụ với Deployment có `replicas: 3`:

- Nếu chỉ có hai Pod phù hợp, controller liên quan sẽ tạo thêm Pod để tiến tới đủ ba.
- Nếu có bốn Pod phù hợp, controller sẽ điều chỉnh để số lượng trở về mục tiêu.
- Nếu Pod bị xóa hoặc không còn tồn tại, controller sẽ phát hiện chênh lệch và yêu cầu tạo Pod thay thế.
- Khi Pod template thay đổi, Deployment controller tạo hoặc cập nhật ReplicaSet để thực hiện rollout theo chiến lược đã cấu hình.

Một số controller phổ biến:

| Controller | Trách nhiệm chính |
|---|---|
| Deployment controller | Điều phối ReplicaSet và tiến trình rollout của Deployment |
| ReplicaSet controller | Duy trì số Pod khớp selector và số replica mong muốn |
| StatefulSet controller | Duy trì các Pod theo danh tính và thứ tự của StatefulSet |
| DaemonSet controller | Duy trì Pod trên các node thuộc phạm vi DaemonSet |
| Job controller | Theo dõi Pod và trạng thái hoàn thành của Job |
| Node controller | Theo dõi tình trạng node và cập nhật trạng thái liên quan |

Controller thường hoạt động theo hướng **reconciliation** (đối soát và hội tụ), chứ không thực hiện một chuỗi lệnh một lần rồi kết thúc. Vì vậy, trạng thái cluster có thể mất một khoảng thời gian để hội tụ sau khi người vận hành cập nhật cấu hình. Controller cũng có thể thử lại khi thao tác thất bại. Người vận hành nên mô tả trạng thái cuối cần đạt và quan sát tiến trình hội tụ, thay vì giả định một lệnh cập nhật sẽ làm mọi thành phần thay đổi đồng thời.

## 7. Ghép các khái niệm thành một luồng hoạt động

Giả sử cần chạy một dịch vụ web với ba Pod:

1. Người vận hành khai báo một Deployment với `replicas: 3` và Pod template mô tả image, cổng, tài nguyên cùng cấu hình container.
2. API server kiểm tra và tiếp nhận đối tượng; trạng thái cluster được lưu trong etcd.
3. Deployment controller nhận biết Deployment mới và tạo ReplicaSet tương ứng.
4. ReplicaSet controller tạo các Pod để đạt số lượng mong muốn.
5. Scheduler chọn node phù hợp cho từng Pod chưa được gán node và ghi nhận kết quả.
6. Kubelet trên mỗi node được chọn nhận Pod, yêu cầu container runtime tạo và chạy container.
7. Trạng thái Pod được cập nhật. Khi Pod vượt qua các điều kiện sẵn sàng, nó có thể được đưa vào tập endpoint phục vụ của Service phù hợp.
8. Nếu một Pod bị mất, controller quan sát số bản sao thực tế thấp hơn mục tiêu và yêu cầu tạo Pod thay thế. Pod mới được scheduler chọn node và kubelet thực thi như quy trình trên.

Sơ đồ quan hệ giữa các đối tượng và thành phần:

```mermaid
flowchart TD
    D[Deployment<br/>replicas = 3] -->|quản lý| RS[ReplicaSet]
    RS -->|duy trì số lượng| P1[Pod replica 1]
    RS --> P2[Pod replica 2]
    RS --> P3[Pod replica 3]
    S[kube-scheduler] -->|chọn node cho Pod chưa gán| N1[Node A]
    S --> N2[Node B]
    S --> N3[Node C]
    P1 --> N1
    P2 --> N2
    P3 --> N3
    N1 --> K1[kubelet + runtime]
    N2 --> K2[kubelet + runtime]
    N3 --> K3[kubelet + runtime]
```

Sơ đồ minh họa một cách phân bố có thể xảy ra. Trong thực tế, scheduler có thể đặt nhiều Pod trên cùng một node nếu tài nguyên và ràng buộc cho phép. Muốn phân bố replica theo miền lỗi, cần khai báo chính sách tương ứng.

Một Deployment tối giản minh họa cấu hình ba replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
          image: nginx:stable
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
```

Trong ví dụ, Deployment mô tả ba Pod mong muốn. Selector xác định Pod thuộc ReplicaSet; template là khuôn mẫu để tạo Pod; `requests` cung cấp thông tin tài nguyên cho scheduler. Tệp YAML không chỉ định node cụ thể, vì việc chọn node thuộc trách nhiệm của scheduler. Khi triển khai thực tế, image nên được quản lý phiên bản rõ ràng và có thể pin theo digest để tăng tính tái lập.

Để ứng dụng khác truy cập các Pod ổn định, thường tạo thêm **Service** với selector khớp nhãn Pod. Service cung cấp một địa chỉ logic ổn định và tập endpoint được cập nhật theo trạng thái Pod. DNS trong cluster giúp workload tìm Service bằng tên. Nhờ vậy, client không cần lưu địa chỉ IP riêng của từng Pod, vốn có thể thay đổi khi Pod được tạo lại.

## 8. Phân biệt các trách nhiệm dễ nhầm lẫn

| Thành phần hoặc khái niệm | Câu hỏi mà nó trả lời | Trách nhiệm không thuộc về nó |
|---|---|---|
| Cluster | Toàn bộ môi trường điều phối gồm những gì? | Không phải một máy chạy một container |
| Node | Pod được thực thi trên máy nào? | Không quyết định số replica mong muốn của workload |
| Workload | Cần quản lý Pod theo chính sách nào? | Không trực tiếp chạy container trên máy |
| Replica | Cần bao nhiêu Pod cùng vai trò? | Không có nghĩa mỗi replica chỉ chứa đúng một container |
| Scheduler | Pod chưa được gán sẽ chạy trên node nào? | Không tạo container hoặc duy trì số replica |
| Controller | Trạng thái thực tế cần thay đổi thế nào để khớp trạng thái mong muốn? | Không trực tiếp thực thi container trên node |
| Kubelet và runtime | Pod được thực thi trên node như thế nào? | Không quyết định chính sách replica ở cấp Deployment |

Một cách ghi nhớ hữu ích là: **workload mô tả mục tiêu, controller duy trì mục tiêu, scheduler chọn nơi chạy, kubelet và runtime thực thi trên node**. Cluster là phạm vi bao quanh toàn bộ quá trình.

## 9. Dùng bản đồ để đọc trạng thái và chẩn đoán sự cố

Khi một workload không hoạt động như mong đợi, hãy xác định tầng đang có vấn đề trước khi thay đổi cấu hình:

| Dấu hiệu | Tầng cần kiểm tra trước | Câu hỏi chẩn đoán |
|---|---|---|
| Pod ở `Pending` | Scheduler, node, tài nguyên và volume | Có node đáp ứng `requests`, selector, taint/toleration và yêu cầu volume không? |
| Pod đã được gán node nhưng container không chạy | Kubelet, runtime, image và cấu hình Pod | Node có tải được image và khởi chạy container không? Pod events báo lỗi gì? |
| Pod chạy nhưng chưa `Ready` | Ứng dụng và readiness probe | Ứng dụng đã sẵn sàng nhận yêu cầu chưa? Probe có đúng đường dẫn và cổng không? |
| Số Pod thấp hơn `spec.replicas` | Workload controller và ReplicaSet | Controller có tạo Pod không? Có quota, lỗi admission hay thiếu tài nguyên không? |
| Pod liên tục được tạo lại | Vòng đời Pod và ứng dụng | Pod bị xóa, node lỗi hay container thoát/crash? Nguyên nhân trong events và logs là gì? |
| Pod `Ready` nhưng client không truy cập được | Service, selector, endpoint và mạng | Service có chọn đúng nhãn Pod và có endpoint sẵn sàng không? |

Một số lệnh đọc trạng thái hữu ích:

```bash
# Xem workload và số replica
kubectl get deployments
kubectl get replicasets

# Xem Pod, node đang chạy và trạng thái
kubectl get pods -o wide
kubectl get nodes

# Đọc sự kiện và chi tiết của một Pod
kubectl describe pod <pod-name>

# Xem log của container trong Pod
kubectl logs <pod-name>

# Kiểm tra Service và endpoint
kubectl get services
kubectl get endpointslices
```

Nên bắt đầu từ đối tượng cấp cao nhất có dấu hiệu sai, sau đó lần theo quan hệ sở hữu và sự kiện xuống ReplicaSet, Pod, node và container. Ví dụ, nếu Deployment yêu cầu ba replica nhưng chỉ có hai Pod Ready, hãy kiểm tra ReplicaSet và Pod trước; nếu Pod đang Pending, đọc events để xác định scheduler không tìm được node vì nguyên nhân nào. Cách lần theo quan hệ này giúp tránh thay đổi ngẫu nhiên nhiều lớp cấu hình cùng lúc.

## 10. Tự kiểm tra mức độ hiểu

1. Một cluster có ba node và một Deployment yêu cầu năm replica. Có thể có nhiều Pod trên cùng node không? **Có.** Scheduler có thể đặt nhiều Pod trên một node nếu tài nguyên và các ràng buộc cho phép.
2. Khi scheduler đã gán Pod vào node, thành phần nào khởi chạy container? **Kubelet trên node phối hợp với container runtime.**
3. Nếu một Pod bị xóa trong khi Deployment vẫn yêu cầu ba replica, thành phần nào phát hiện và yêu cầu tạo Pod thay thế? **Các workload controller liên quan, đặc biệt ReplicaSet controller dưới Deployment.**
4. `desired=3`, `current=3`, `ready=2` có nghĩa là gì? **Có ba Pod hiện diện nhưng chỉ hai Pod sẵn sàng phục vụ.**
5. Có thể dựa vào số replica để kết luận ứng dụng luôn sẵn sàng không? **Không.** Cần xem trạng thái Ready, sức khỏe ứng dụng, Service endpoint, tài nguyên và khả năng chịu lỗi của cách phân bố Pod.

Khi đã nắm được quan hệ giữa cluster, node, workload, replica, scheduler và controller, người học có thể đọc các đối tượng Kubernetes như một hệ thống phối hợp: cấu hình khai báo mục tiêu, controller duy trì số lượng và vòng đời, scheduler chọn node, còn kubelet thực thi Pod. Đây là nền tảng để học sâu hơn về rollout, tự phục hồi, discovery, lưu trữ, autoscaling, phân quyền và xử lý sự cố trên cluster.
