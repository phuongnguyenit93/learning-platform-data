# Chuẩn bị năng lực thay thế trước khi thu hẹp cụm

## Vì sao phải chuẩn bị capacity trước khi bỏ node?

Thu hẹp Kubernetes cluster thường nhằm giảm chi phí, thay node cũ, thay đổi node pool hoặc kết thúc một đợt bảo trì. Nhưng khi một node bị loại khỏi cluster, các Pod đang chạy trên node đó phải được di chuyển, tạo lại hoặc kết thúc theo chính sách của workload. Nếu cluster không còn đủ năng lực tiếp nhận các Pod này, chúng có thể chuyển sang Pending, làm giảm số replica sẵn sàng hoặc khiến dịch vụ gián đoạn.

Một node có thể đang chạy nhiều Pod với CPU và memory requests đáng kể. Việc xóa node làm mất phần allocatable capacity đó ngay cả khi mức sử dụng CPU tại thời điểm kiểm tra đang thấp. Scheduler đặt Pod dựa trên requests và các ràng buộc placement, không chỉ dựa trên CPU/memory usage quan sát bằng dashboard. Vì vậy, nhìn thấy node còn ít CPU usage không có nghĩa Pod trên node có thể được chuyển sang các node còn lại.

Chuẩn bị năng lực thay thế nghĩa là xác nhận trước rằng các workload có thể được đặt lên những node còn lại hoặc node mới đã sẵn sàng. Capacity phải phù hợp theo từng tài nguyên, vùng sẵn sàng, node pool, taint, affinity, topology, storage và quota. Đồng thời, quá trình di dời cần tôn trọng PodDisruptionBudget (PDB), thời gian graceful shutdown và tính toàn vẹn dữ liệu.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần lập kế hoạch thu hẹp cluster an toàn, bổ sung capacity trước khi drain node, kiểm tra điều kiện scheduler, xử lý PDB và storage, rồi xác minh workload ổn định trước khi loại node khỏi hạ tầng.

## Thu hẹp cluster khác với xóa một máy ảo

Cluster có nhiều lớp trạng thái cần được phối hợp:

- **Workload controller:** Deployment, StatefulSet, DaemonSet và Job quản lý vòng đời Pod theo mục tiêu riêng.
- **Scheduler:** chọn node phù hợp cho Pod mới dựa trên requests và ràng buộc scheduling.
- **Node controller và kubelet:** theo dõi trạng thái node, container và quá trình kết thúc Pod.
- **Eviction API:** xử lý việc di dời Pod tự nguyện và áp dụng PDB.
- **Cluster Autoscaler hoặc node pool autoscaler:** điều chỉnh số node theo nhu cầu và khả năng di dời workload.
- **Hạ tầng cloud hoặc máy vật lý:** cấp phát, tắt và xóa node thực tế.

Xóa máy ảo hoặc instance trước khi di dời workload có thể làm Pod mất đột ngột, khiến kubelet không kịp kết thúc tiến trình và ứng dụng không có cơ hội đóng kết nối hoặc flush dữ liệu. Quy trình an toàn thường là chuẩn bị capacity, ngăn node nhận workload mới, eviction Pod có kiểm soát, xác minh workload đã được thay thế, rồi mới giảm node pool hoặc decommission máy.

~~~mermaid
flowchart TD
    Plan[Inventory workload và capacity] --> Add[Thêm capacity thay thế]
    Add --> Ready{Node mới Ready và schedulable?}
    Ready -->|Chưa| Wait[Khắc phục provisioning, CNI, CSI hoặc quota]
    Wait --> Ready
    Ready --> Check[Kiểm tra PDB và scheduling constraints]
    Check --> Cordon[Cordon node mục tiêu]
    Cordon --> Drain[Drain qua Eviction API]
    Drain --> Moved{Pod đã được di dời?}
    Moved -->|Chưa| Resolve[Giải quyết PDB, storage hoặc capacity]
    Resolve --> Drain
    Moved -->|Rồi| Verify[Kiểm tra replacement Pod và service health]
    Verify --> Healthy{Workload ổn định?}
    Healthy -->|Chưa| Recover[Giữ node cũ, khôi phục capacity]
    Healthy -->|Rồi| ScaleIn[Giảm node pool / loại node]
    ScaleIn --> Observe[Quan sát cluster sau scale-in]
~~~

Điểm quyết định không phải chỉ là lệnh drain trả về thành công. Cần xác nhận Pod thay thế đã được lập lịch, đạt Ready và hệ thống vẫn đáp ứng SLO trước khi xóa node khỏi hạ tầng.

## Tính capacity theo requests và điều kiện scheduling

### Allocatable mới là ngân sách scheduler sử dụng

Mỗi node có capacity phần cứng và **allocatable** capacity sau khi dành tài nguyên cho hệ điều hành, kubelet và các thành phần hệ thống. Scheduler đặt Pod dựa trên requests của Pod so với tài nguyên còn khả dụng trên node.

Khi lập kế hoạch, cần kiểm tra:

- tổng CPU requests của Pod cần di dời;
- tổng memory requests;
- ephemeral storage requests nếu workload dùng;
- GPU hoặc extended resources;
- số Pod tối đa và Pod IP capacity;
- requests của DaemonSet sẽ chạy trên node mới;
- phần capacity cần để chịu tải tăng trong quá trình bảo trì;
- quota ở namespace và giới hạn của node pool.

Lệnh sau cho thấy capacity và requests đã được phân bổ theo node:

~~~bash
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -A
~~~

Trong output của describe node, phần Allocatable thể hiện ngân sách tài nguyên node có thể cấp cho Pod; phần Allocated resources cho thấy tổng requests/limits đã khai báo. kubectl top hiển thị mức sử dụng quan sát được tại thời điểm lấy mẫu. Hai loại dữ liệu trả lời câu hỏi khác nhau: scheduler dựa trên requests, còn usage giúp đánh giá mức tiêu thụ thực tế và khả năng headroom.

### Ước tính lượng capacity cần thay thế

Một cách lập kế hoạch ban đầu là cộng requests của tất cả Pod cần di dời trên node mục tiêu, rồi cộng thêm phần dự phòng cho DaemonSet, workload tăng tải và các Pod phát sinh trong thời gian bảo trì.

Ví dụ node worker-07 đang chạy:

| Tài nguyên | Requests trên node cần bỏ | Headroom dự phòng giả định | Nhu cầu thay thế ước tính |
| --- | ---: | ---: | ---: |
| CPU | 6.5 cores | 1.5 cores | 8 cores |
| Memory | 18 GiB | 4 GiB | 22 GiB |
| Ephemeral storage | 20 GiB | 5 GiB | 25 GiB |

Đây là ví dụ tính toán tổng hợp. Không thể chỉ cộng tài nguyên toàn cluster rồi kết luận đủ capacity. Scheduler phải tìm được một node cụ thể phù hợp với từng Pod. Một Pod cần 6 CPU không thể chạy nếu mỗi node còn trống 3 CPU, dù tổng CPU trống toàn cluster là 12 core.

Cần tính theo từng nhóm node và từng miền failure domain. Pod có GPU phải có GPU; Pod có nodeSelector phải có node mang label phù hợp; Pod có volume theo zone phải có node trong zone mà volume hỗ trợ. Capacity dư ở một nhóm node khác không nhất thiết thay thế được capacity đang mất.

### Dự phòng N+1 và khả năng chịu mất node

Một cluster có thể đặt mục tiêu chịu được việc mất một node mà không làm dịch vụ cốt lõi thiếu replica. Đây là mô hình dự phòng N+1 ở cấp capacity: sau khi loại một node, phần còn lại vẫn đủ chỗ cho các Pod cần thiết.

Cần kiểm tra kịch bản mất node lớn nhất hoặc node pool quan trọng nhất, không chỉ trường hợp bỏ node nhỏ nhất. Với node có GPU, local storage hoặc nhiều Pod quan trọng, lượng capacity thay thế có thể lớn hơn đáng kể.

Đối với cluster nhiều zone, không nên chỉ đảm bảo tổng capacity. Nếu workload phải chạy ở ba zone, mỗi zone cần có capacity và node phù hợp để chịu được tình huống một zone/node pool mất. Topology spread và volume topology có thể khiến Pod không thể chuyển sang zone còn trống dù tổng tài nguyên vẫn đủ.

## Node mới phải sẵn sàng trước khi di dời workload

Provisioning node có thể mất thời gian. Sau khi instance được tạo, node còn cần đăng ký với cluster, chuyển sang Ready, khởi động CNI, CSI, kube-proxy hoặc thành phần dataplane tương ứng, kéo image và chạy DaemonSet.

Trước khi drain node cũ, hãy xác minh node thay thế:

~~~bash
kubectl get nodes -o wide
kubectl describe node <replacement-node>
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -A
~~~

Kiểm tra các điều kiện:

- Node có condition Ready=True và không có pressure condition bất thường.
- Node có đúng label, taint, zone, instance type và tài nguyên cần thiết.
- CNI cấp Pod IP và network policy hoạt động.
- CSI có thể attach/mount volume cần thiết.
- DaemonSet như network, storage, monitoring và security agent đã chạy.
- Node pool có đủ Pod capacity và không chạm giới hạn số Pod.
- Image registry và secret pull hoạt động.
- Không có quota hoặc admission policy ngăn Pod thay thế được tạo.

Node ở trạng thái Ready nhưng chưa có DaemonSet quan trọng hoặc chưa mount được storage vẫn có thể không phục vụ được workload mục tiêu. Cần kiểm tra theo loại Pod sẽ được di dời.

## Xem workload nào đang phụ thuộc node mục tiêu

Trước khi cordon, hãy lập danh sách Pod trên node và xác định controller quản lý, mức độ quan trọng, tài nguyên, volume, PDB và các ràng buộc scheduling.

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl get pvc -A
kubectl describe node <node-name>
~~~

Với từng Pod, xác định:

- thuộc Deployment, ReplicaSet, StatefulSet, Job, DaemonSet hay không có controller;
- có bao nhiêu replica Ready ở các node khác;
- PDB nào chọn Pod;
- Pod có dùng emptyDir, hostPath, local PersistentVolume hoặc PVC không;
- có nodeSelector, node affinity, taint/toleration hoặc topology spread không;
- Pod có yêu cầu GPU, hugepages, device plugin hoặc tài nguyên đặc biệt không;
- có annotation ngăn Cluster Autoscaler evict hay không;
- ứng dụng có thể graceful shutdown và khởi động lại an toàn không.

Pod do DaemonSet quản lý có vòng đời riêng. Lệnh drain thường yêu cầu tùy chọn ignore-daemonsets vì các Pod này không được eviction như Pod thông thường; chúng tiếp tục tồn tại trên node cho đến khi node bị loại. Static Pod do kubelet quản lý cũng không được xử lý như Pod thông thường thông qua API.

Pod không được controller quản lý cần được xem xét riêng. Drain có thể từ chối xóa chúng nếu không có tùy chọn force phù hợp. Không nên dùng force chỉ để làm lệnh thành công; trước tiên xác định Pod có dữ liệu hoặc tiến trình quan trọng nào không và tạo phương án chuyển đổi.

## PodDisruptionBudget bảo vệ mức sẵn sàng khi eviction

PodDisruptionBudget (PDB) đặt giới hạn gián đoạn tự nguyện đối với một nhóm Pod. Khi drain node qua Eviction API, Kubernetes kiểm tra PDB trước khi chấp nhận eviction.

Ví dụ Deployment có ba replica và PDB yêu cầu tối thiểu hai Pod luôn healthy:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/checkout-api:v2.4.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-budget
  namespace: commerce-prod
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~

PDB cho phép tối đa một Pod healthy bị gián đoạn tự nguyện trong điều kiện hiện tại. Nếu một Pod đã không Ready và chỉ còn hai Pod healthy, eviction thêm một Pod có thể bị chặn cho đến khi hệ thống phục hồi hoặc ngân sách thay đổi.

Có thể dùng maxUnavailable thay cho minAvailable:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-budget
  namespace: analytics
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: batch-worker
~~~

Không khai báo đồng thời minAvailable và maxUnavailable trong cùng một PDB. Chọn cách biểu đạt phù hợp với quy mô replica và mục tiêu availability.

### PDB không tạo capacity và không bảo vệ mọi loại lỗi

PDB chỉ kiểm soát một số voluntary disruptions thông qua Eviction API. Nó không tự tạo node thay thế, không đảm bảo Pod sẽ được scheduler đặt thành công và không ngăn được node failure ngoài ý muốn. Nếu node đột ngột mất nguồn, PDB không thể giữ Pod trên node đó.

PDB cũng không phải cách đảm bảo một ứng dụng có HA. Nếu ba replica đều nằm trên cùng một node, việc mất node có thể làm mất cả ba dù PDB yêu cầu minAvailable bằng hai. Cần kết hợp replica, topology spread/anti-affinity, capacity theo zone và readiness.

Khi drain bị chặn bởi PDB:

1. Dừng thao tác scale-in và giữ node cũ.
2. Kiểm tra PDB currentHealthy, desiredHealthy và disruptionsAllowed.
3. Kiểm tra Pod không Ready và nguyên nhân.
4. Nếu ứng dụng cần nhiều replica hơn, tăng replica hoặc điều chỉnh HPA minReplicas theo quy trình đã thống nhất.
5. Chờ các Pod bổ sung đạt Ready trên các node khác.
6. Chỉ tiếp tục eviction khi ngân sách disruption cho phép.

Không dùng tùy chọn bỏ qua Eviction API để vượt PDB trong quy trình thông thường. Cần có quyết định vận hành rõ ràng nếu phải chấp nhận gián đoạn ngoài ngân sách.

## Ràng buộc scheduling có thể khiến Pod không chuyển được

Ngay cả khi tổng CPU và memory còn dư, Pod vẫn có thể Pending do ràng buộc placement.

| Ràng buộc | Vì sao Pod không chuyển được | Cần chuẩn bị |
| --- | --- | --- |
| nodeSelector / required node affinity | Node mới không có label phù hợp | Thêm node đúng pool và label được quản trị |
| Taint và toleration | Pod không chấp nhận taint của node thay thế | Chọn node pool phù hợp hoặc điều chỉnh toleration có chủ đích |
| Topology spread | Không còn node ở zone/domain cần thiết hoặc maxSkew không cho phép | Bổ sung capacity đúng zone và kiểm tra topology |
| Pod anti-affinity | Pod không thể cùng node hoặc domain với Pod khác | Đảm bảo đủ node/failure domain để phân tán |
| GPU/extended resource | Node mới không có thiết bị hoặc device plugin chưa Ready | Bổ sung node đúng loại và xác minh plugin |
| Pod count / IP limit | Node hết slot Pod hoặc subnet không còn IP | Mở rộng node/subnet hoặc điều chỉnh thiết kế mạng |
| PVC topology | Volume chỉ attach được ở zone hoặc node nhất định | Bổ sung node đúng topology, kiểm tra CSI |
| Namespace quota | Không đủ quota để tạo Pod thay thế | Điều chỉnh quota qua quy trình quản trị |
| Admission policy | Pod mới bị từ chối do policy hoặc cấu hình | Xem admission error và sửa manifest phù hợp |

Với workload trải trên nhiều zone, topology spread có thể giữ các replica cân bằng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: commerce-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/commerce/checkout-api:v2.4.0
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

Ràng buộc trên yêu cầu phân bố Pod tương đối cân bằng theo zone. Nếu một zone không có node hoặc capacity, Pod có thể Pending thay vì dồn vào zone khác. Đây là hành vi có chủ đích để bảo vệ phân tán, nhưng người vận hành phải chuẩn bị capacity ở các zone cần thiết.

## Storage và dữ liệu cục bộ cần được xử lý riêng

Pod sử dụng PVC có thể cần detach volume khỏi node cũ rồi attach vào node mới. Thời gian và khả năng di chuyển phụ thuộc access mode, CSI driver, storage backend và topology. Với volume ReadWriteOnce, volume thường được mount read-write bởi một node tại một thời điểm; detach/attach có thể mất thời gian và cần xử lý nếu node cũ không phản hồi.

Các trường hợp cần lưu ý:

- **emptyDir:** dữ liệu tồn tại trong vòng đời Pod; khi Pod bị eviction, nội dung sẽ mất.
- **hostPath:** dữ liệu nằm trên filesystem node; Pod chuyển sang node khác không mang theo dữ liệu này.
- **Local PersistentVolume:** volume gắn với node cụ thể qua node affinity; Pod thường không thể chuyển sang node khác nếu không có phương án di chuyển dữ liệu.
- **Network PersistentVolume:** có thể attach ở node khác nếu driver, access mode, zone và backend cho phép.
- **StatefulSet volume:** danh tính Pod và PVC thường được giữ qua lần tạo Pod mới, nhưng cần xác minh attach/detach và khả năng phục hồi dữ liệu.

Trước khi drain, hãy xác định dữ liệu nào có thể bỏ, dữ liệu nào phải sao lưu hoặc di chuyển. Không dùng tùy chọn xóa dữ liệu emptyDir nếu ứng dụng đang giữ checkpoint hoặc file cần thiết để phục hồi.

Với local PV, cần di chuyển hoặc replicate dữ liệu trước khi loại node. Nếu workload không có bản sao dữ liệu an toàn, có thể phải giữ node hoặc chuyển workload sang kiến trúc storage khác trước khi thu hẹp.

## Graceful shutdown giúp workload rời node an toàn

Khi Pod bị eviction, Kubernetes yêu cầu container kết thúc theo grace period. Kubelet gửi tín hiệu dừng (thường là SIGTERM), chạy lifecycle hook nếu có và sau thời hạn sẽ buộc kết thúc tiến trình còn lại.

Ứng dụng nên:

- ngừng nhận request mới khi bắt đầu termination;
- rút khỏi readiness hoặc ngừng nhận traffic;
- hoàn tất request đang xử lý trong giới hạn thời gian;
- đóng kết nối database và message broker;
- commit hoặc trả lại message theo semantics của hệ thống;
- flush log/metric cần thiết;
- ghi checkpoint cho tác vụ dài nếu có thể;
- kết thúc trước terminationGracePeriodSeconds.

Ví dụ Pod template đặt thời gian kết thúc cho API:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.com/commerce/checkout-api:v2.4.0
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - sleep 5
~~~

Ví dụ chỉ minh họa hook chờ ngắn để phối hợp với cơ chế ngừng nhận traffic của ứng dụng hoặc ingress. Sleep không tự drain connection; ứng dụng vẫn cần xử lý SIGTERM và đóng request đúng cách. Thời gian hook cũng tiêu thụ trong termination grace period tổng.

Với worker xử lý message hoặc batch dài, cần đảm bảo tiến trình có thể hoàn tất, checkpoint hoặc trả lại công việc an toàn khi bị dừng. Nếu không, drain có thể gây xử lý trùng hoặc mất công việc dù Pod replacement đã chạy.

## Quy trình thu hẹp node an toàn

### Bước 1: kiểm kê và xác định node mục tiêu

Xác định node cần bỏ, workload đang chạy, tài nguyên requests, PDB, storage, node pool và zone.

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl get pvc -A
kubectl describe node <node-name>
~~~

Ghi lại số replica Ready, HPA min/max, Job đang chạy và các workload singleton. Nếu node chứa workload duy nhất hoặc volume local không thể di chuyển, chưa nên tiếp tục scale-in.

### Bước 2: chuẩn bị capacity thay thế

Có thể dùng capacity trống hiện có hoặc tăng node pool trước. Với planned maintenance, tăng node pool hoặc min/desired capacity trước khi drain giúp tránh phải chờ autoscaler phản ứng sau khi Pod đã bị eviction.

Xác nhận node mới Ready, đúng zone, label, taint và tài nguyên. Đảm bảo CNI/CSI, DaemonSet và image pull hoạt động. Kiểm tra quota và ràng buộc scheduling của các Pod sẽ chuyển.

### Bước 3: kiểm tra PDB và khả năng phục hồi workload

Xem disruptionsAllowed của PDB, số replica healthy và phân bố Pod theo node/zone. Nếu PDB không cho phép eviction, giải quyết nguyên nhân bằng cách khôi phục Pod không Ready hoặc tăng replica có kiểm soát.

Với Deployment có HPA, thay đổi số replica nên thực hiện qua HPA minReplicas hoặc cơ chế quản lý autoscaling của tổ chức. Không để lệnh scale thủ công xung đột với HPA.

### Bước 4: cordon node mục tiêu

Cordon đánh dấu node unschedulable để scheduler không đặt Pod mới lên node đó:

~~~bash
kubectl cordon <node-name>
kubectl get nodes
~~~

Cordon không dừng Pod đang chạy và không giải phóng capacity. Đây là bước ngăn workload mới được đặt lên node trong khi chuẩn bị di dời.

### Bước 5: drain qua Eviction API

Thực hiện drain để eviction Pod thông thường và tôn trọng PDB:

~~~bash
kubectl drain <node-name> --ignore-daemonsets --timeout=10m
~~~

Tùy chọn ignore-daemonsets cho phép drain tiếp tục dù node có Pod do DaemonSet quản lý; các Pod DaemonSet không bị drain như workload thông thường. Nếu Pod dùng emptyDir, lệnh có thể yêu cầu người vận hành xác nhận rõ việc xóa dữ liệu trước khi tiếp tục. Chỉ dùng tùy chọn delete-emptydir-data khi đã xác minh dữ liệu đó có thể bỏ:

~~~bash
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data --timeout=10m
~~~

Không thêm tùy chọn force hoặc disable-eviction chỉ để lệnh chạy qua. Force có thể cho phép xóa Pod không được controller quản lý; disable-eviction bỏ qua cơ chế PDB. Các thao tác này cần đánh giá riêng và có phê duyệt vận hành khi thật sự cần thiết.

Drain có thể eviction được một số Pod rồi bị chặn ở Pod khác do PDB hoặc storage. Quá trình không phải transaction nguyên tử. Khi lệnh bị chặn, kiểm tra những Pod đã di chuyển, giữ node cũ và xử lý nguyên nhân trước khi chạy tiếp.

### Bước 6: xác minh Pod thay thế và service health

Sau drain, kiểm tra Pod trên node cũ, Pod mới ở các node khác, readiness, endpoint và lỗi ứng dụng:

~~~bash
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Xác minh:

- Pod không còn trên node mục tiêu, ngoại trừ DaemonSet hoặc static Pod theo thiết kế.
- Pod replacement đã được scheduler đặt lên node phù hợp.
- Replica Ready/Available đáp ứng mục tiêu.
- Service EndpointSlice có backend Ready đúng.
- Stateful workload đã attach volume và phục hồi dữ liệu.
- Job/worker không mất phần việc hoặc tạo side effect trùng.
- Error rate, latency và saturation không tăng bất thường.
- Capacity còn lại vẫn đủ để chịu tải và sự cố kế tiếp.

Drain trả về thành công chỉ cho biết các Pod cần drain đã được xử lý khỏi node theo điều kiện của lệnh; không tự chứng minh mọi replacement Pod đã Ready hoặc dịch vụ vẫn khỏe.

### Bước 7: loại node khỏi node pool hoặc hạ tầng

Chỉ sau khi xác minh workload ổn định mới giảm desired size của node pool hoặc dùng cơ chế decommission được nhà cung cấp hỗ trợ. Với Cluster Autoscaler, để autoscaler loại node theo chính sách scale-down sau khi xác nhận Pod có thể di chuyển. Với managed node pool, dùng API hoặc quy trình nâng cấp/scale của nhà cung cấp để đồng bộ trạng thái instance và Kubernetes Node object.

Không xóa object Node khỏi API trong khi máy thực tế vẫn chạy và còn kết nối cluster. Với máy vật lý, thực hiện decommission sau drain, rồi xóa Node object theo quy trình hạ tầng.

### Bước 8: quan sát sau scale-in

Theo dõi ít nhất qua một khoảng thời gian đủ để phát hiện vấn đề:

- Pod Pending hoặc restart mới;
- PDB disruptionsAllowed;
- Deployment/StatefulSet available replicas;
- HPA current/desired replicas;
- node utilization và pressure;
- PVC attach/mount;
- Service latency/error;
- queue depth và Job completion;
- log của scheduler, kubelet, CNI/CSI và workload.

Nếu phát hiện capacity không đủ hoặc lỗi ứng dụng, bổ sung node trở lại và xử lý workload trước khi tiếp tục thu hẹp.

## Cluster Autoscaler và node pool autoscaling

Cluster Autoscaler thường tăng node khi có Pod Pending không thể scheduling vì thiếu tài nguyên hoặc không có node phù hợp. Nó có thể giảm node khi node không cần thiết và các Pod trên node có thể được di dời sang node khác mà không vi phạm các điều kiện được autoscaler xét đến.

Tuy nhiên, không nên mặc định Cluster Autoscaler sẽ tạo sẵn capacity thay thế trước một đợt drain thủ công. Nó thường phản ứng với Pod không schedule được; nếu chờ đến sau eviction mới tăng node, quá trình bảo trì có thể bị kéo dài và Pod có thể Pending trong thời gian provisioning.

Với planned scale-in:

- tăng node pool trước hoặc bảo đảm có headroom sẵn;
- kiểm tra min/max node count và quota của cloud provider;
- giữ capacity ở đúng zone và node type;
- xác minh Cluster Autoscaler không bị giới hạn bởi max node group hoặc cloud quota;
- kiểm tra annotation safe-to-evict và các điều kiện khiến node không thể scale down;
- dùng cơ chế scale-down của autoscaler thay vì giảm số VM trực tiếp khi autoscaler đang quản lý node pool.

Một số annotation như cluster-autoscaler.kubernetes.io/safe-to-evict có thể ảnh hưởng việc Cluster Autoscaler xem xét Pod để scale-down. Hành vi và hỗ trợ phụ thuộc phiên bản, cấu hình và nhà cung cấp. Không gắn safe-to-evict=false đại trà vì có thể khiến node không bao giờ được thu hẹp; chỉ dùng cho workload thực sự cần giữ lại.

Nếu node pool có autoscaling, đặt min size đủ để bảo vệ baseline capacity, DaemonSet/system overhead và yêu cầu HA. Min size không nên chỉ dựa trên tải trung bình; cần xét tình huống mất node hoặc zone và khả năng tăng node trong thời gian provisioning.

## Những tình huống nên dừng scale-in

Dừng thao tác và khôi phục capacity nếu gặp một trong các tình huống:

- Pod replacement bị Pending do thiếu tài nguyên hoặc ràng buộc placement.
- PDB không cho phép eviction và số replica healthy đang thấp.
- Node mới chưa Ready hoặc CNI/CSI chưa hoạt động.
- PVC không thể detach/attach hoặc volume bị giới hạn zone.
- Node chứa local PV, hostPath hoặc dữ liệu chưa được di chuyển.
- Pod singleton hoặc Job không idempotent chưa có phương án phục hồi.
- HPA đã chạm maxReplicas hoặc namespace quota ngăn tạo thêm Pod.
- Các service error rate/latency tăng sau khi drain.
- Node còn chạy workload hệ thống cần thiết hoặc agent quan sát/bảo mật chưa được thay thế.
- Cloud provider không còn quota hoặc không cấp được instance type thay thế.

Nếu bảo trì bị hủy trước khi node bị xóa, có thể uncordon để cho phép scheduler đặt workload mới lên node:

~~~bash
kubectl uncordon <node-name>
kubectl get nodes -o wide
~~~

Uncordon không tự chuyển Pod đã được di dời quay lại node; nó chỉ cho phép node nhận Pod mới. Kiểm tra lại trạng thái và capacity sau khi mở scheduling.

## Thực hành: thu hẹp node pool từ bốn node xuống ba node

Giả sử cluster có bốn worker node trong cùng một node pool. Nhóm vận hành muốn bỏ worker-04 để giảm chi phí. Node này đang chạy một số Pod của Deployment, một worker Job và một Pod dùng PVC.

Thực hiện:

1. Lấy danh sách Pod trên worker-04, xác định controller, requests, PDB, volume và node affinity.
2. Kiểm tra các node còn lại có allocatable capacity đủ cho Pod cần di dời hay không.
3. Nếu thiếu capacity, tăng node pool tạm thời hoặc bổ sung node thay thế ở đúng zone.
4. Chờ node mới Ready, CNI/CSI và DaemonSet hoạt động.
5. Kiểm tra PDB, replica health, HPA, quota và trạng thái volume.
6. Cordon worker-04 để ngăn Pod mới được lập lịch lên node.
7. Drain qua Eviction API; xử lý PDB hoặc emptyDir theo quy trình đã đánh giá.
8. Theo dõi Pod replacement đến khi Ready; xác minh PVC đã mount và Job tiếp tục an toàn.
9. Kiểm tra service endpoint, latency, error rate, node pressure và capacity còn lại.
10. Giảm node pool từ bốn xuống ba bằng cơ chế quản lý hạ tầng được hỗ trợ.
11. Theo dõi cluster sau scale-in và xác nhận autoscaler không tạo lại node do thiếu capacity.

Tiêu chí hoàn tất:

- Worker-04 đã được cordon và drain thành công.
- Không còn Pod ứng dụng cần giữ trên node mục tiêu.
- Pod thay thế đạt Ready và workload đáp ứng số replica mong muốn.
- PDB không bị vi phạm; dịch vụ vẫn đáp ứng SLO.
- PVC và dữ liệu được gắn/khôi phục đúng.
- Node pool còn đủ capacity theo requests và các ràng buộc placement.
- Cluster không có Pod Pending ngoài dự kiến, node pressure hoặc lỗi CNI/CSI mới.
- Hạ tầng đã giảm node count đúng mục tiêu và Kubernetes Node object được đồng bộ.

## Nguyên tắc vận hành

- Tính capacity thay thế theo requests, allocatable và ràng buộc scheduling; không chỉ nhìn CPU/memory usage.
- Chuẩn bị node mới và chờ Ready trước khi drain node cũ trong planned maintenance.
- Đảm bảo capacity ở đúng zone, node pool, GPU class và storage topology.
- Kiểm tra workload, PDB, HPA, quota, local storage và DaemonSet trước khi cordon.
- Dùng cordon để ngăn Pod mới và drain qua Eviction API để tôn trọng PDB.
- Không dùng force hoặc disable-eviction như cách xử lý mặc định.
- Xác minh Pod replacement Ready, volume mount và service health trước khi xóa node khỏi hạ tầng.
- Thiết kế graceful shutdown, checkpoint và idempotency cho ứng dụng.
- Phối hợp Cluster Autoscaler với node pool autoscaling; không giảm VM trực tiếp khi autoscaler đang quản lý.
- Dừng scale-in và bổ sung capacity nếu Pod Pending, PDB chặn hoặc storage không thể di chuyển.
- Theo dõi workload, node, storage và SLO sau khi thu hẹp cluster.

Thu hẹp cluster an toàn bắt đầu bằng việc chứng minh workload có nơi chạy thay thế. Capacity cần đúng loại tài nguyên, đúng zone và đáp ứng mọi ràng buộc scheduling; PDB bảo vệ giới hạn gián đoạn tự nguyện; drain cho workload cơ hội kết thúc và được tạo lại; còn kiểm tra sau drain xác nhận dịch vụ thực sự ổn định. Chỉ khi các điều kiện đó đạt, nhóm vận hành mới nên giảm node pool hoặc loại node khỏi hạ tầng.
