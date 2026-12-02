# Xử lý nút mất kết nối khi chưa biết workload cũ còn chạy hay không

## Vì sao mất kết nối node là tình huống nguy hiểm?

Trong Kubernetes, Pod được gán vào một node cụ thể và kubelet trên node đó chịu trách nhiệm tạo, theo dõi và kết thúc container. Khi node mất kết nối với control plane, API server không còn nhận được heartbeat hoặc trạng thái mới từ kubelet. Tuy nhiên, việc control plane không liên lạc được với node **không chứng minh máy đã tắt hoặc tiến trình bên trong đã dừng**.

Một node có thể mất nguồn, hỏng hệ điều hành hoặc container runtime dừng. Nhưng cũng có thể chỉ bị phân vùng mạng: kubelet không liên lạc được API server trong khi máy vẫn chạy, ứng dụng vẫn xử lý request và volume vẫn được truy cập. Control plane nhìn thấy node không phản hồi, còn client hoặc hệ thống lưu trữ có thể vẫn nhìn thấy workload cũ.

Đây là tình huống đặc biệt quan trọng với workload có trạng thái hoặc tác vụ không thể chạy trùng. Nếu Kubernetes tạo Pod thay thế trên node khác trong khi tiến trình cũ vẫn chạy trên node bị cô lập, hai tiến trình có thể cùng nhận ghi hoặc cùng thực hiện một công việc. Với database, điều đó có thể gây split-brain và làm sai lệch dữ liệu; với Job, có thể xử lý một giao dịch hai lần.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách Kubernetes phát hiện node không phản hồi, cách taint và toleration ảnh hưởng đến eviction, vì sao Pod thay thế không chứng minh tiến trình cũ đã dừng, và cách phối hợp fencing trước khi khôi phục workload có rủi ro chạy trùng.

## Heartbeat và trạng thái node

Kubelet gửi trạng thái node định kỳ và gia hạn một đối tượng Lease tương ứng trong namespace hệ thống **kube-node-lease**. Lease cung cấp tín hiệu heartbeat gọn để control plane nhận biết kubelet còn hoạt động. Node controller trong control plane theo dõi heartbeat cùng trạng thái node.

Khi heartbeat không được cập nhật trong khoảng thời gian giám sát đã cấu hình, control plane có thể chuyển condition Ready của node sang Unknown. Nếu kubelet báo rõ node không sẵn sàng, condition có thể là False. Hai trạng thái đều cho biết node không thể được coi là nơi chạy workload bình thường, nhưng nguyên nhân khác nhau:

- **Ready=False:** control plane đã nhận được trạng thái cho biết node không sẵn sàng, ví dụ kubelet báo lỗi tài nguyên hoặc điều kiện node.
- **Ready=Unknown:** control plane không nhận được thông tin đủ mới để xác định node còn khỏe hay không; mất liên lạc là một khả năng.

Node controller áp dụng taint tương ứng như **node.kubernetes.io/not-ready** hoặc **node.kubernetes.io/unreachable**. Taint với effect NoExecute có thể khiến Pod không có toleration phù hợp bị eviction sau thời gian dung thứ. Taint cũng ngăn workload mới được đặt lên node không phù hợp.

~~~mermaid
flowchart TD
    Kubelet[Kubelet trên node] -->|Cập nhật Node Status và Lease| API[Kubernetes API]
    API --> NC[Node controller theo dõi heartbeat]
    NC -->|Heartbeat bình thường| Ready[Node Ready]
    NC -->|Quá thời gian giám sát| Unknown[Node Ready Unknown]
    NC -->|Node báo không sẵn sàng| NotReady[Node Ready False]
    Unknown --> Taint[Áp taint unreachable]
    NotReady --> Taint2[Áp taint not-ready]
    Taint --> Evict[Taint-based eviction theo toleration]
    Taint2 --> Evict
    Evict --> Controller[Workload controller reconciliation]
    Controller --> Replacement[Pod thay thế nếu cần và đủ điều kiện]
~~~

Sơ đồ mô tả luồng điều khiển ở mức khái niệm. Thời gian phát hiện, tốc độ eviction, toleration và chính sách của cluster ảnh hưởng thời điểm từng bước xảy ra. Quan trọng nhất: trạng thái node không phản hồi là bằng chứng về mất khả năng liên lạc, không phải bằng chứng chắc chắn rằng mọi tiến trình trên node đã dừng.

Có thể xem node và Lease bằng:

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get lease -n kube-node-lease <node-name> -o yaml
kubectl get events -A --sort-by=.lastTimestamp
~~~

Lease có tên tương ứng với node. Trường renewTime giúp kiểm tra thời điểm heartbeat gần nhất mà API server đã ghi nhận. Nếu node không phản hồi, dữ liệu đó có thể đã cũ; cần đối chiếu với giám sát hạ tầng, console máy ảo, hệ thống quản lý nguồn hoặc thông tin từ nhà cung cấp.

## Taint và toleration quyết định thời điểm eviction

Taint là thuộc tính gắn lên node để hạn chế Pod được lập lịch hoặc tiếp tục chạy trên node. Toleration trong Pod cho biết Pod chấp nhận một taint nhất định. Toleration không buộc Pod phải chạy trên node đó; nó chỉ cho phép Pod vượt qua ràng buộc taint tương ứng.

Hai effect thường gặp:

- **NoSchedule:** scheduler không đặt Pod mới lên node nếu Pod không có toleration phù hợp. Pod đang chạy không bị eviction chỉ vì taint này.
- **NoExecute:** Pod không có toleration phù hợp có thể bị eviction khỏi node; Pod có toleration với tolerationSeconds sẽ được phép tiếp tục trong khoảng thời gian đã chỉ định.

Với taint not-ready hoặc unreachable, Kubernetes thường tự thêm toleration mặc định có thời hạn 300 giây cho Pod thông thường nếu admission plugin DefaultTolerationSeconds được bật và không có cấu hình khác ghi đè. Giá trị thực tế phụ thuộc phiên bản, cấu hình control plane và toleration khai báo trong Pod. Pod do DaemonSet quản lý thường có toleration not-ready/unreachable không thời hạn để agent vẫn có thể tồn tại trên node trong các tình huống này.

Có thể khai báo thời gian dung thứ rõ ràng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-worker
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-worker
  template:
    metadata:
      labels:
        app: catalog-worker
    spec:
      tolerations:
        - key: node.kubernetes.io/not-ready
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 300
        - key: node.kubernetes.io/unreachable
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 300
      containers:
        - name: worker
          image: registry.example.com/shop/catalog-worker:v1.2.0
~~~

Ví dụ cho phép Pod dung thứ tối đa 300 giây đối với hai taint trên trước khi bị eviction theo cơ chế taint-based eviction. Nó không chứng minh tiến trình cũ đã dừng sau 300 giây. Khi node chỉ bị phân vùng mạng, container có thể tiếp tục chạy sau thời hạn này.

Tăng tolerationSeconds giúp tránh eviction quá sớm trong một số môi trường mạng chập chờn, nhưng kéo dài thời gian workload không được thay thế. Giảm thời gian dung thứ giúp controller sớm tạo Pod thay thế, nhưng có thể làm tăng nguy cơ chạy trùng nếu node cũ vẫn hoạt động. Không có một giá trị chung phù hợp cho mọi workload.

## Điều gì xảy ra với Pod khi node không phản hồi?

Pod đã được gán node vẫn gắn với node đó. Scheduler không đơn giản chuyển chính Pod đang tồn tại sang một node khác. Một controller có thể tạo Pod mới khi Pod cũ bị xóa hoặc không còn đáp ứng trạng thái mong muốn, nhưng hành vi phụ thuộc loại workload và trạng thái đối tượng trong API.

Một số diễn biến có thể xảy ra:

1. Node ngừng gửi heartbeat; control plane đánh dấu node không sẵn sàng hoặc không thể xác định trạng thái.
2. Node controller áp taint not-ready hoặc unreachable.
3. Pod có toleration tiếp tục tồn tại trong khoảng thời gian được cho phép; Pod không có toleration hoặc đã hết toleration có thể bị eviction.
4. Khi Pod cũ bị xóa khỏi API, Deployment, ReplicaSet, StatefulSet hoặc Job controller có thể tạo Pod thay thế theo trạng thái mong muốn và các quy tắc riêng của controller.
5. Pod mới được lập lịch lên node khác nếu đủ điều kiện.
6. Nếu node cũ vẫn chạy và chưa bị fencing, tiến trình cũ có thể tiếp tục thực hiện công việc trong khi Pod thay thế đã bắt đầu.

Pod ở trạng thái **Terminating** cũng không chứng minh tiến trình đã dừng. Khi kubelet không liên lạc được, control plane có thể không nhận được xác nhận rằng container đã kết thúc. Một đối tượng Pod bị xóa khỏi API cũng không thể tự gửi tín hiệu dừng đến máy đã mất kết nối.

### Phân biệt Deployment, Job và StatefulSet

| Loại workload | Hành vi khi Pod bị xóa/eviction | Rủi ro cần xem xét |
| --- | --- | --- |
| Deployment / ReplicaSet | Controller cố duy trì số replica mong muốn bằng Pod mới | Tiến trình cũ có thể tiếp tục chạy và xử lý request trùng trong lúc node bị cô lập |
| Job | Job controller có thể tạo Pod khác để hoàn thành số lần chạy mong muốn theo chính sách | Một tác vụ có side effect có thể chạy đồng thời hoặc được thực hiện hai lần |
| StatefulSet | Controller duy trì định danh và thứ tự Pod; thay thế Pod cùng ordinal cần xử lý trạng thái Pod cũ | Hai tiến trình cùng định danh hoặc cùng truy cập dữ liệu có thể gây mất nhất quán |
| DaemonSet | Pod thường có toleration đặc biệt để tồn tại trên node không sẵn sàng | Agent có thể còn tồn tại trên node; cần kiểm tra node thực tế trước khi coi agent đã dừng |

Với StatefulSet, việc force delete Pod trên node không phản hồi đặc biệt nhạy cảm. Nếu API object bị xóa ngay và controller tạo Pod cùng định danh trên node khác, tiến trình cũ có thể vẫn hoạt động. Kubernetes không thể tự xác minh rằng tiến trình cũ đã dừng chỉ bằng cách xóa object. Cần xác nhận node đã bị tắt hoặc được fencing trước khi buộc xóa Pod có trạng thái.

## Phân vùng mạng và nguy cơ split-brain

Mất kết nối giữa node và control plane có thể chỉ là một chiều hoặc chỉ ảnh hưởng một số đường mạng. Ví dụ:

- Kubelet không truy cập được API server nhưng ứng dụng vẫn truy cập client.
- Node vẫn truy cập storage backend trong khi control plane không liên lạc được node.
- Node giao tiếp được với một số replica database nhưng không giao tiếp được với các replica khác.
- Node bị cô lập khỏi cluster network nhưng vẫn có đường đến hệ thống bên ngoài.

Với workload stateless, hai bản sao xử lý request đồng thời có thể chấp nhận được nếu hệ thống thiết kế theo mô hình nhiều replica, có idempotency và không giữ trạng thái ghi cục bộ quan trọng. Với database primary, bộ điều phối tác vụ đơn hoặc workload giữ quyền ghi độc quyền, chạy đồng thời hai bản sao có thể gây split-brain.

Ví dụ, database primary trên node A mất kết nối với control plane nhưng vẫn nhận ghi từ một số client. Operator hoặc hệ thống quản trị dữ liệu có thể quyết định promote replica trên node B thành primary. Nếu node A chưa bị ngăn ghi, hai primary có thể cùng chấp nhận transaction. Việc có hai Pod Ready hoặc một Pod mới chạy thành công không giải quyết được xung đột dữ liệu.

~~~mermaid
flowchart TD
    subgraph CP["Control plane"]
        API[API server / controllers]
    end
    subgraph A["Node A bị phân vùng mạng"]
        Old[Primary cũ vẫn có thể chạy]
        OldStore[(Volume / data path)]
    end
    subgraph B["Node B còn kết nối"]
        New[Replica được promote thành primary mới]
        NewStore[(Volume / data path)]
    end
    API -.->|Không liên lạc được| Old
    API -->|Điều phối failover| New
    Old -->|Có thể vẫn nhận ghi| OldStore
    New -->|Nhận ghi mới| NewStore
~~~

Đây là ví dụ rủi ro, không phải kết quả tất yếu của mọi cluster. Replication protocol, quorum, storage fencing và kiến trúc mạng quyết định hệ thống có ngăn được hai primary hay không.

## Fencing: chứng minh workload cũ không thể tiếp tục tác động

**Fencing** là hành động ngăn một node hoặc tiến trình cũ tiếp tục truy cập tài nguyên quan trọng trước khi cho phép workload thay thế hoạt động. Mục tiêu là biến giả định “node có lẽ đã chết” thành bằng chứng có thể kiểm tra rằng node cũ không còn khả năng thực hiện thao tác nguy hiểm.

Một số cách fencing có thể dùng tùy hạ tầng:

- **Power fencing:** tắt hoặc reset máy vật lý qua BMC/IPMI, hoặc máy ảo qua API của hypervisor/cloud control plane; xác minh trạng thái nguồn đã tắt.
- **Storage fencing:** thu hồi quyền truy cập volume, detach hoặc khóa đường ghi từ node cũ bằng cơ chế được storage backend hỗ trợ. Phải xác minh thao tác có hiệu lực, không chỉ gửi yêu cầu detach.
- **Network fencing:** chặn node cũ khỏi client, replica, storage và các đường ghi quan trọng bằng thiết bị hoặc hệ thống mạng độc lập.
- **Fencing token / epoch:** hệ thống dữ liệu hoặc dịch vụ nhận ghi yêu cầu token có thế hệ mới; mọi thao tác từ primary cũ với token cũ bị từ chối.
- **Quorum và leader election:** hệ thống dữ liệu yêu cầu đủ thành viên để cấp quyền lãnh đạo mới và từ chối node không còn thuộc quorum. Cần kiểm tra giao thức thực tế có bảo đảm stale leader không tiếp tục ghi hay không.

Một khóa phân tán hoặc lease đơn thuần có thể chưa đủ nếu tiến trình cũ bị pause lâu, mất kết nối đến lock service nhưng vẫn truy cập được database hoặc storage. Fencing token có giá trị khi tài nguyên nhận thao tác kiểm tra epoch và từ chối lệnh từ chủ thể cũ. Với database, dùng cơ chế HA/failover được database và operator hỗ trợ, không tự xây dựng thao tác promotion chỉ dựa trên trạng thái Pod.

### Vì sao RWO không thay thế fencing?

PersistentVolume access mode ReadWriteOnce (RWO) mô tả volume được mount read-write bởi một node tại một thời điểm theo khả năng của driver. Nó không phải cơ chế chứng minh tiến trình cũ đã dừng, không đảm bảo mọi backend cưỡng chế fencing giống nhau và không thay thế khóa hoặc quorum ở tầng database.

Nếu backend không thể xác nhận detach node cũ, việc ép gắn volume vào node mới có thể tạo rủi ro ghi đồng thời hoặc hỏng filesystem. ReadWriteOncePod (RWOP) giới hạn volume read-write cho một Pod khi driver hỗ trợ, nhưng cũng cần xác minh hành vi của CSI và backend trong tình huống node bị phân vùng. Không coi access mode là phương án fencing độc lập.

## Quy trình xử lý khi chưa biết node cũ còn chạy hay không

Khi node không phản hồi, hãy tách việc khôi phục hạ tầng khỏi việc cho phép workload thay thế nhận ghi. Một quy trình thận trọng có thể gồm các bước sau.

### 1. Xác định phạm vi và trạng thái node

Thu thập node condition, Lease, taint, Pod trên node, event và tín hiệu từ monitoring. Xác định workload nào stateless, workload nào có trạng thái, workload nào thực hiện side effect không thể chạy trùng.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get lease -n kube-node-lease <node-name> -o yaml
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
~~~

Không suy ra node đã tắt chỉ từ Ready=Unknown hoặc từ việc Pod không phản hồi. Đối chiếu với console máy ảo, BMC, cloud provider, hypervisor, hệ thống mạng và storage.

### 2. Ngăn workload mới bị đặt lên node không đáng tin cậy

Node controller thường áp dụng taint khi phát hiện node không sẵn sàng. Người vận hành có thể xem taint và trạng thái scheduling. Nếu node còn truy cập được và cần bảo trì có kế hoạch, có thể cordon để ngăn Pod mới được lập lịch:

~~~bash
kubectl cordon <node-name>
kubectl describe node <node-name>
~~~

Cordon chỉ đánh dấu node unschedulable cho Pod mới; nó không dừng container đang chạy, không cô lập mạng và không fencing node. Với node đã mất kết nối, lệnh có thể không thay đổi được tình trạng thực tế. Không coi cordon là biện pháp chặn tiến trình cũ.

### 3. Xác minh tiến trình và chọn phương án fencing

Liên hệ nhóm hạ tầng hoặc nhà cung cấp để xác minh máy có còn hoạt động không. Với workload có trạng thái, xác định các tài nguyên mà tiến trình cũ có thể ghi: volume, database endpoint, message broker, object store hoặc dịch vụ bên ngoài.

Chọn fencing phù hợp và xác nhận hoàn tất. Ví dụ, power fence cần xác nhận máy đã tắt; storage fence cần xác nhận backend đã thu hồi quyền ghi của node cũ; fencing token cần xác nhận hệ thống nhận ghi đã từ chối epoch cũ.

Nếu chưa chứng minh được node cũ đã bị ngăn tác động, không promote replica mới hoặc ép chạy một bản sao có cùng quyền ghi độc quyền.

### 4. Chỉ xóa Pod hoặc tạo bản thay thế sau khi đã đánh giá rủi ro

Với workload stateless, controller có thể tạo replica thay thế theo chính sách eviction sau khi Pod cũ được xóa. Vẫn cần xem xét side effect, tác vụ đang xử lý và khả năng retry trùng.

Với StatefulSet, database primary, singleton worker hoặc Job không idempotent, phải xác nhận fencing và trạng thái dữ liệu trước khi xóa Pod cũ hoặc cho phép bản thay thế thực hiện thao tác ghi. Lệnh force delete bỏ qua việc chờ kubelet xác nhận kết thúc:

~~~bash
kubectl delete pod <pod-name> -n <namespace> --grace-period=0 --force
~~~

Lệnh này chỉ xóa object khỏi API server ngay; nó không tắt máy và không đảm bảo process trên node mất kết nối đã dừng. Chỉ dùng khi đã có bằng chứng node cũ không thể tiếp tục chạy hoặc đã được fencing theo quy trình được phê duyệt.

### 5. Khôi phục node và xác minh workload

Sau khi mạng, hệ điều hành, kubelet và runtime được khôi phục, kiểm tra node condition, Lease, taint, Pod cũ và volume attachment. Nếu node đã được cordon thủ công và đủ điều kiện nhận workload, có thể uncordon:

~~~bash
kubectl uncordon <node-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

Không uncordon chỉ vì API server nhìn thấy node trở lại. Cần xác nhận node ổn định, runtime và CNI/CSI hoạt động, dữ liệu không còn trạng thái ghi xung đột và workload được phép chạy trên node.

Cuối cùng, xác minh Pod thay thế Ready, Service có endpoint đúng, database có một primary hợp lệ, replication đã bắt kịp và dữ liệu nghiệp vụ nhất quán. Ghi lại thời gian phát hiện, fencing, eviction, failover và khôi phục để cải thiện runbook.

## PodDisruptionBudget có ngăn được tình huống này không?

PodDisruptionBudget (PDB) đặt mức gián đoạn tối thiểu hoặc tối đa mà một nhóm Pod nên chịu trong các thao tác eviction tự nguyện được hỗ trợ, ví dụ drain node có kiểm soát. PDB hữu ích khi lập kế hoạch bảo trì để tránh cùng lúc loại quá nhiều replica khỏe.

PDB không thể giữ một node đã mất nguồn tiếp tục hoạt động, không chứng minh tiến trình cũ đã dừng và không phải cơ chế fencing. Lỗi node là gián đoạn ngoài ý muốn; PDB không bảo đảm ngăn tác động của node failure hoặc split-brain. Vì vậy, PDB bổ sung cho thiết kế availability nhưng không thay thế fencing, replication và quy trình failover an toàn.

## Thiết kế workload để chịu được tình huống chạy trùng

Ngoài điều phối của Kubernetes, ứng dụng và hệ thống dữ liệu nên có cơ chế giảm tác hại nếu một tiến trình cũ tiếp tục chạy:

- **Idempotency key:** một yêu cầu hoặc tác vụ được nhận diện bằng khóa ổn định; lần xử lý lặp lại không tạo thêm tác động nghiệp vụ.
- **Unique constraint hoặc deduplication:** kho dữ liệu từ chối bản ghi hoặc giao dịch trùng theo định danh nghiệp vụ.
- **Lease và leader election:** xác định một chủ thể được phép điều phối công việc; cần kết hợp fencing để ngăn leader cũ hoạt động sau khi mất quyền.
- **Fencing token/epoch:** mỗi leader mới có thế hệ lớn hơn; dịch vụ nhận ghi từ chối token cũ.
- **Quorum replication:** chỉ cho phép promotion khi thỏa điều kiện quorum và quy tắc nhất quán của database.
- **At-least-once processing có kiểm soát:** consumer chấp nhận khả năng nhận lại message và thiết kế handler idempotent.
- **Tách quyền đọc và ghi:** chỉ một primary hoặc writer được cấp quyền ghi; replica đọc không được tự động chuyển thành writer nếu chưa qua quy trình promotion.

Không có một mẫu chung cho mọi database hoặc message broker. Hãy dùng cơ chế HA được sản phẩm hỗ trợ, kiểm tra cách nó xử lý network partition và diễn tập tình huống primary cũ không thể liên lạc với control plane nhưng vẫn truy cập storage.

## Kịch bản thực hành và tiêu chí hoàn tất

Giả sử một StatefulSet PostgreSQL có primary trên node worker-a và replica trên worker-b. Node worker-a ngừng gửi heartbeat, nhưng nhóm vận hành chưa biết máy đã tắt hay chỉ mất kết nối control plane.

Một quy trình thực hành nên kiểm tra:

1. Xác định worker-a có Ready=Unknown hay False, thời điểm Lease được gia hạn gần nhất và taint hiện tại.
2. Liệt kê Pod, PVC, Service và các endpoint liên quan; xác định Pod primary còn được ghi nhận trong API không.
3. Kiểm tra từ hệ thống hạ tầng xem worker-a còn chạy và có thể truy cập storage hay không.
4. Nếu node còn chạy nhưng bị phân vùng mạng, thực hiện fencing bằng cơ chế được thiết kế cho database trước khi promotion replica.
5. Sau khi fencing được xác nhận, dùng operator hoặc quy trình database HA để promote replica và xử lý Pod cũ theo hướng dẫn sản phẩm.
6. Xác minh chỉ có một primary nhận ghi, replication ổn định, PVC được gắn đúng và ứng dụng truy cập dữ liệu bình thường.
7. Khôi phục node cũ vào cluster sau khi kiểm tra runtime, storage và trạng thái dữ liệu.

### Tiêu chí hoàn tất

- Có bằng chứng về trạng thái nguồn hoặc fencing của node cũ.
- Không còn hai tiến trình cùng giữ quyền ghi độc quyền.
- Pod thay thế được lập lịch và đạt Ready.
- Volume được gắn ở đúng node và không có dấu hiệu ghi đồng thời không an toàn.
- Database hoặc hệ thống dữ liệu báo topology hợp lệ, replication ổn định và không có split-brain.
- Ứng dụng hoàn thành kiểm tra nghiệp vụ sau failover.
- Event, log và thời gian xử lý được lưu để phục vụ post-incident review.

## Nguyên tắc vận hành

- Xem Ready=Unknown là mất thông tin về node, không phải bằng chứng node đã tắt.
- Dùng heartbeat, Lease, Node condition, taint và event để hiểu tiến trình phát hiện lỗi.
- Đọc toleration thực tế của Pod; thời gian mặc định có thể thay đổi theo cấu hình cluster và loại workload.
- Hiểu rằng eviction và force delete tác động đến object trong API, không trực tiếp chứng minh process cũ đã dừng.
- Với StatefulSet, database primary, singleton worker và Job có side effect, xác minh fencing trước khi thay thế hoặc promotion.
- Không coi cordon, PDB hoặc ReadWriteOnce là cơ chế fencing.
- Dùng power, storage, network hoặc application-level fencing phù hợp với hạ tầng.
- Thiết kế idempotency, quorum và fencing token để giảm rủi ro xử lý trùng.
- Sau khôi phục, xác minh cả trạng thái Kubernetes lẫn tính nhất quán dữ liệu ở tầng ứng dụng.

Kubernetes có thể phát hiện node không phản hồi, áp taint, eviction Pod theo toleration và tạo workload thay thế theo trạng thái mong muốn. Nhưng control plane không thể suy ra chắc chắn tiến trình cũ đã dừng chỉ từ việc mất heartbeat. Khi có nguy cơ hai tiến trình cùng thực hiện thao tác độc quyền, fencing và xác minh dữ liệu phải đi trước việc cho phép bản thay thế hoạt động. Đây là điều kiện quan trọng để tự phục hồi mà không biến một sự cố node thành sự cố dữ liệu.
