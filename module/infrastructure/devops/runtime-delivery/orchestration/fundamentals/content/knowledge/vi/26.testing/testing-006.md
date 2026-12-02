# Thử nghiệm mất bản sao, mất nút và kết nối gián đoạn có kiểm soát

## Vì sao cần chủ động thử nghiệm các dạng lỗi này?

Trong Kubernetes, một workload có nhiều replica, PodDisruptionBudget (PDB), readiness probe và node ở nhiều zone vẫn có thể ngừng phục vụ khi một Pod biến mất, một node mất liên lạc hoặc các dịch vụ không thể kết nối với nhau. Cấu hình khai báo mô tả cách hệ thống nên hoạt động; thử nghiệm lỗi xác minh hành vi thực tế của ứng dụng, control plane, network và storage khi điều kiện thay đổi.

Thử nghiệm mất replica, mất node và gián đoạn kết nối là những bài kiểm tra nền tảng của khả năng chịu lỗi. Chúng giúp trả lời các câu hỏi cụ thể:

- Khi một Pod bị dừng đột ngột, controller có tạo bản sao thay thế không và Service có ngừng gửi request đến endpoint không sẵn sàng không?
- Khi một node không còn hoạt động, workload có được lập lịch lại ở node khác trong thời gian mục tiêu không?
- Khi hai dịch vụ không thể liên lạc hoặc kết nối chậm, ứng dụng có timeout, retry và phục hồi đúng cách không?
- Trong lúc lỗi, dữ liệu có nhất quán không, request có bị xử lý trùng không và các replica còn lại có bị quá tải không?

**Thử nghiệm có kiểm soát** bắt đầu từ một giả thuyết, giới hạn phạm vi lỗi, quan sát các tín hiệu đã chọn và có điều kiện dừng rõ ràng. Mục tiêu là kiểm chứng một thuộc tính vận hành cụ thể, không phải tạo sự cố ngẫu nhiên để xem hệ thống phản ứng ra sao.

## Phân biệt ba dạng fault cần kiểm chứng

| Dạng lỗi | Điều được mô phỏng | Cơ chế Kubernetes liên quan | Rủi ro ứng dụng cần kiểm tra |
|---|---|---|---|
| Mất replica | Một Pod hoặc container không còn phục vụ | Deployment/ReplicaSet/StatefulSet, kubelet, readiness, EndpointSlice | Mất request đang xử lý, cold start, quá tải replica còn lại, xử lý trùng |
| Mất node | Một worker không còn chạy hoặc mất liên lạc với control plane | Node condition, taint, eviction, scheduler, node controller, storage attach/detach | Gián đoạn nhiều Pod cùng lúc, thiếu capacity, split-brain, volume chưa detach |
| Kết nối gián đoạn | Một đường truyền giữa client và service hoặc giữa hai service bị lỗi/chậm | CNI, Service dataplane, NetworkPolicy, DNS, Gateway/mesh | Timeout, retry storm, circuit breaker, stale connection, message redelivery |

Ba dạng lỗi có thể dẫn đến cùng một biểu hiện như request timeout, nhưng cơ chế phục hồi khác nhau. Xóa một Pod do Deployment quản lý thường kích hoạt ReplicaSet tạo Pod mới. Drain node là voluntary eviction và có thể bị PDB giới hạn. Node mất đột ngột là involuntary disruption. Mất kết nối giữa hai dịch vụ có thể xảy ra trong khi cả hai Pod vẫn `Running` và `Ready`.

## Thiết kế giả thuyết và tiêu chí đạt

Không bắt đầu bằng câu “ứng dụng phải luôn hoạt động”. Hãy viết giả thuyết có thể đo được, gắn với chức năng nghiệp vụ và thời gian phục hồi.

Ví dụ giả thuyết cho mất replica:

> Khi xóa một Pod API trong Deployment có ba replica ở staging, Service vẫn có ít nhất hai endpoint Ready, tỷ lệ request thành công không giảm dưới ngưỡng đã định, Pod thay thế trở thành Ready trong vòng 90 giây và không có giao dịch bị ghi trùng.

Ví dụ giả thuyết cho mất node:

> Khi một worker node trong staging bị cô lập, các workload stateless được lập lịch lại trên node còn lại, số endpoint phục vụ không xuống dưới mức tối thiểu và SLI trở về baseline trong giới hạn RTO. Stateful workload không được tạo hai writer cùng sở hữu một volume hoặc một partition.

Ví dụ giả thuyết cho kết nối gián đoạn:

> Khi kết nối từ `orders-api` đến `inventory-api` bị mất trong 60 giây, request kết thúc trong timeout đã cấu hình, retry có giới hạn, không tạo retry storm và hệ thống phục hồi sau khi đường truyền được khôi phục.

Mỗi giả thuyết nên chỉ rõ:

1. **Fault:** xóa Pod, cô lập node, thêm latency, packet loss, connection reset hay blackhole.
2. **Target:** workload, namespace, Pod selector, node hoặc cặp nguồn/đích cụ thể.
3. **Baseline:** trạng thái bình thường trước khi tạo lỗi.
4. **Expected behavior:** số replica/endpoint còn lại, cách ứng dụng xử lý request và dữ liệu.
5. **Recovery objective:** thời gian để Pod, node, kết nối và SLI trở lại mức bình thường.
6. **Abort condition:** ngưỡng khiến người điều phối phải dừng thử nghiệm.
7. **Evidence:** metrics, logs, traces, Kubernetes events và timestamp cần lưu.

Ngưỡng phải dựa trên SLO, RTO/RPO và baseline thực tế của hệ thống. Các con số trong ví dụ chỉ minh họa cách viết giả thuyết, không phải giá trị mặc định cho mọi cluster.

## Chuẩn bị và giới hạn blast radius

Trước khi kích hoạt fault, xác nhận đúng cluster, namespace, workload và đối tượng sẽ bị tác động. Nên bắt đầu ở dev/staging có topology gần production. Nếu cần diễn tập production, phải có quy trình vận hành được phê duyệt, phạm vi nhỏ, người giám sát và cách dừng/khôi phục đã kiểm chứng.

Các điều kiện cần xác nhận:

- Workload đang ổn định, replica và endpoint đã đạt baseline.
- Node còn lại có đủ CPU, memory, IP, GPU và volume topology để nhận Pod thay thế.
- PDB, topology spread, affinity/anti-affinity và taint/toleration đã được hiểu.
- Database, queue và storage có trạng thái khỏe; có cơ chế backup/restore phù hợp với dữ liệu thử nghiệm.
- Có dashboard, log, trace, events và người theo dõi trong suốt thử nghiệm.
- Có lệnh hoặc công cụ để dừng fault injection và khôi phục cấu hình mạng/node.
- Không chạy đồng thời rollout, migration, backup hoặc bảo trì khác có thể làm sai lệch kết quả.
- Các hệ thống ngoài phạm vi thử nghiệm không bị dùng chung đường mạng hoặc dữ liệu test ngoài dự kiến.

Giới hạn blast radius theo thứ tự tăng dần: một Pod thử nghiệm, một replica trong Deployment, một node test, một luồng mạng giữa hai workload test, rồi mới đến nhóm node hoặc failure domain rộng hơn. Mỗi lần chỉ nên thay đổi một điều kiện chính để có thể xác định nguyên nhân và đánh giá kết quả.

## Thiết lập baseline và tín hiệu quan sát

Trước khi tạo lỗi, ghi nhận ít nhất một khoảng thời gian đủ đại diện cho trạng thái bình thường.

### Chỉ số từ ứng dụng

- Request rate, throughput và số request đang xử lý.
- Tỷ lệ request thành công, lỗi 5xx, timeout và lỗi nghiệp vụ.
- p50, p95 và p99 latency.
- Số giao dịch hoàn tất, bị retry, xử lý trùng hoặc cần đối soát.
- Queue depth, consumer lag, retry count và dead-letter count.

### Chỉ số từ Kubernetes

- Desired, updated, ready và available replicas.
- Pod phase, readiness condition, restart count và thời gian startup.
- EndpointSlice và số endpoint Ready/Serving.
- Node condition, taint, allocatable capacity và số Pod Pending.
- PDB `disruptionsAllowed` và trạng thái eviction.
- VolumeAttachment, PVC events, attach/mount latency và lỗi CSI.
- CNI agent, DNS, Service dataplane và NetworkPolicy status.

### Chỉ số từ dependency và hạ tầng

- Database connection count, query latency, lock wait và replication lag.
- Network latency, packet loss, retransmission, reset và DNS failure.
- CPU/memory/network saturation trên các replica còn lại.
- Storage IOPS, throughput, I/O latency và lỗi filesystem.
- Load balancer target health, Gateway route status và service mesh telemetry.

Ghi timestamp của thời điểm bắt đầu fault, thời điểm phát hiện, thời điểm tác động đạt đỉnh, thời điểm bỏ fault và thời điểm SLI trở lại baseline. Nếu chỉ nhìn số liệu trung bình dài hạn, một gián đoạn ngắn có thể bị che khuất.

## Thử nghiệm 1: mất một replica của Deployment

Đây là thử nghiệm đầu tiên phù hợp với ứng dụng stateless. Nó kiểm tra khả năng tự phục hồi của ReplicaSet, readiness, Service endpoint và khả năng tiếp nhận tải của các replica còn lại.

### Điều kiện trước thử nghiệm

- Deployment có ít nhất hai replica; ba replica thường giúp dễ quan sát hành vi khi mất một bản sao.
- Các Pod đang Ready và phân bố trên node phù hợp với mục tiêu thử nghiệm.
- Service selector khớp với Pod labels và EndpointSlice có endpoint Ready.
- Readiness probe phản ánh khả năng phục vụ request của ứng dụng.
- Tải thử nghiệm không vượt capacity của số replica còn lại.
- Nếu ứng dụng giữ trạng thái, session hoặc transaction trong memory, đã xác định cách xử lý khi Pod biến mất.

### Thực hiện trong staging

```bash
# Xác nhận đúng cluster và workload
kubectl config current-context
kubectl get deployment orders-api -n staging

# Xem Pod và node đang chạy
kubectl get pods -n staging -l app=orders-api -o wide

# Ghi nhận endpoint trước thử nghiệm
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api

# Chọn một Pod thuộc Deployment thử nghiệm và xóa Pod đó
kubectl delete pod <pod-name> -n staging

# Theo dõi Pod thay thế
kubectl get pods -n staging -l app=orders-api -w
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# Kiểm tra endpoint sau khi Pod mới sẵn sàng
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api
```

Lệnh xóa Pod ở trên chỉ dùng với Pod test được xác định rõ. Đây là phép thử terminate Pod theo quy trình Kubernetes; nó không tương đương với việc process bị kill đột ngột hoặc node mất nguồn. ReplicaSet của Deployment sẽ tạo Pod thay thế để đạt số replica mong muốn. Việc Pod mới xuất hiện chưa có nghĩa nó đã sẵn sàng; cần chờ readiness và kiểm tra EndpointSlice. Lệnh xóa Pod trực tiếp cũng không kiểm chứng PDB vì PDB bảo vệ voluntary eviction qua Eviction API; dùng node drain để kiểm tra hành vi đó.

### Điều cần quan sát

- Pod bị xóa có ngừng nhận kết nối mới sau khi readiness thay đổi không?
- Request đang xử lý tại Pod bị mất được hoàn tất, hủy hay bị client retry?
- ReplicaSet tạo Pod mới trong bao lâu?
- Pod mới có bị Pending vì thiếu tài nguyên hoặc image pull chậm không?
- Các replica còn lại có tăng CPU, memory, connection hoặc latency quá ngưỡng không?
- EndpointSlice có loại endpoint không sẵn sàng và thêm endpoint mới đúng lúc không?
- Có request hoặc message bị xử lý trùng do client retry hay không?

### Tiêu chí đạt

- Deployment quay lại số replica mong muốn.
- Số endpoint Ready không giảm dưới mức tối thiểu đã định.
- Error rate và latency nằm trong ngưỡng thử nghiệm.
- Pod mới Ready trong recovery objective.
- Không có giao dịch bị mất hoặc nhân đôi ngoài semantics đã chấp nhận.

## Vai trò của readiness, liveness và startup probe

Probe quyết định cách Kubernetes nhìn nhận tình trạng container, nhưng mỗi loại có mục đích khác nhau:

| Probe | Câu hỏi | Hành động khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã khởi động xong chưa? | Kubelet tiếp tục kiểm tra; liveness/readiness chưa được thực thi cho đến khi startup thành công |
| Readiness | Pod có thể nhận traffic mới không? | Pod không được coi là Ready; endpoint có thể bị loại khỏi tập endpoint phục vụ |
| Liveness | Tiến trình có còn ở trạng thái cần thiết để tiếp tục chạy không? | Kubelet restart container khi vượt ngưỡng thất bại |

Readiness nên phản ánh khả năng phục vụ của chính instance. Nếu liveness phụ thuộc trực tiếp vào database hoặc dịch vụ ngoài, một sự cố dependency có thể làm tất cả Pod restart đồng loạt, tạo restart storm đúng lúc hệ thống cần giữ các replica còn sống.

Probe không tự xử lý request đang chạy khi Pod bị terminate. Ứng dụng cần graceful shutdown: ngừng nhận request mới, xử lý hoặc hủy request đang chạy trong giới hạn grace period, đóng connection và dừng worker an toàn. Cần kiểm thử cả trường hợp Pod bị xóa bình thường và container bị kill đột ngột.

## Thử nghiệm 2: mất replica trong StatefulSet

StatefulSet quản lý Pod có ordinal và danh tính ổn định, thường gắn với PVC riêng. Xóa một Pod StatefulSet thường khiến controller tạo lại Pod cùng ordinal và gắn lại PVC tương ứng. Điều này khác Deployment stateless vì Pod thay thế có thể tiếp tục sử dụng dữ liệu cũ.

Trước khi thử nghiệm:

- Xác định replica là primary, leader, follower hay member của quorum.
- Kiểm tra replication lag, quorum, leader election và tình trạng storage.
- Xác nhận PVC/PV và node topology của Pod.
- Xác định cách ứng dụng ngăn hai tiến trình cùng sở hữu quyền ghi.
- Dùng dữ liệu thử nghiệm có thể đối soát và có kế hoạch phục hồi.

Ví dụ quan sát StatefulSet:

```bash
kubectl get statefulset ledger -n staging
kubectl get pods -n staging -l app=ledger -o wide
kubectl get pvc -n staging
kubectl get pv
kubectl describe pod ledger-1 -n staging
```

Nếu cần xóa Pod để kiểm tra self-healing, chỉ chọn một member test và tuân thủ hướng dẫn của database/operator. Không xóa nhiều member cùng lúc hoặc xóa primary/leader nếu chưa hiểu quorum và failover behavior.

### Những rủi ro riêng của stateful workload

- Pod thay thế có thể cần thời gian recovery log hoặc đồng bộ dữ liệu trước khi Ready.
- Volume có thể chưa detach khỏi node cũ hoặc attach sang node mới bị chậm.
- Một node mất liên lạc có thể vẫn chạy process cũ và còn truy cập được storage.
- Leader election có thể bầu leader mới trong khi leader cũ chưa biết mình mất quyền.
- Replica có thể phục hồi từ dữ liệu cũ và cần catch-up trước khi phục vụ đọc.
- Nếu ứng dụng không có fencing hoặc concurrency control, có thể xuất hiện hai writer cùng hoạt động.

Kết quả đạt phải bao gồm tính nhất quán dữ liệu, trạng thái quorum/leader và khả năng đọc/ghi sau phục hồi. Pod `Running` hoặc PVC `Bound` không đủ để chứng minh database đã phục hồi an toàn.

## Thử nghiệm 3: drain một node có kế hoạch

Drain mô phỏng bảo trì chủ động như vá kernel, nâng runtime hoặc thay node. `kubectl drain` đánh dấu node không nhận Pod mới và dùng Eviction API để evict Pod phù hợp. Controller có thể tạo Pod thay thế trên node khác nếu còn capacity.

PDB giới hạn voluntary disruption qua Eviction API. Ví dụ PDB cho Deployment ba replica, yêu cầu ít nhất hai Pod khả dụng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: staging
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Trước drain, kiểm tra node, workload, PDB và capacity:

```bash
# Pod trên node mục tiêu
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# PDB và số disruption còn được phép
kubectl get pdb -A
kubectl describe pdb orders-api-pdb -n staging

# Drain node trong môi trường test
kubectl drain <node-name> --ignore-daemonsets

# Sau khi kiểm thử xong và node đã sẵn sàng nhận workload
kubectl uncordon <node-name>
```

Không thêm `--force` hoặc `--disable-eviction` để vượt PDB trong bài kiểm thử PDB. Nếu drain bị chặn vì `disruptionsAllowed` bằng 0, đó là tín hiệu cần đánh giá replica, PDB và capacity. `--ignore-daemonsets` bỏ qua Pod do DaemonSet quản lý vì DaemonSet controller chịu trách nhiệm chạy agent tương ứng trên node.

### PDB không bảo vệ mọi dạng mất node

PDB chủ yếu giới hạn voluntary eviction. Nó không ngăn node crash, mất điện hoặc network partition; những tình huống đó là involuntary disruption. PDB cũng không bảo đảm Pod thay thế có node để chạy và không hiểu quorum của database.

Kiểm thử drain cần trả lời:

- Có bao nhiêu Pod bị eviction và bao nhiêu Pod Ready còn lại?
- Scheduler có tìm được node thay thế thỏa affinity, taint, resource request và volume topology không?
- PDB có chặn drain đúng theo mục tiêu availability không?
- Service có cập nhật endpoint đúng và request có tiếp tục thành công không?
- Stateful member có được decommission/failover đúng quy trình không?

## Thử nghiệm 4: mất node đột ngột

Node failure khác drain. Khi node bị tắt hoặc mất kết nối, kubelet có thể không gửi heartbeat; control plane cần thời gian phát hiện và cập nhật Node condition/taint. Việc xử lý Pod và tạo Pod thay thế phụ thuộc node lifecycle, toleration, workload controller, storage và cấu hình cluster.

Chỉ thực hiện mô phỏng abrupt node loss trên node test hoặc môi trường đã được cô lập. Có thể dùng công cụ fault injection của hạ tầng để tắt VM test hoặc chặn kết nối quản trị/control-plane theo phạm vi đã xác định. Không dùng thao tác tắt node production tùy tiện để thay cho diễn tập.

### Trình tự quan sát

1. Ghi nhận node và các Pod đang chạy trên node trước fault.
2. Kích hoạt lỗi node trong phạm vi test.
3. Quan sát thời điểm Node chuyển `NotReady` hoặc condition tương ứng.
4. Quan sát taint, eviction và trạng thái Pod theo node lifecycle.
5. Theo dõi Pod thay thế, scheduling events và capacity của node còn lại.
6. Kiểm tra Service EndpointSlice và request thực tế.
7. Với stateful workload, kiểm tra volume detach/attach, leader election, fencing và dữ liệu.
8. Khôi phục node hoặc loại node lỗi theo quy trình; xác minh cluster ổn định trước khi kết thúc.

Lệnh quan sát:

```bash
# Theo dõi node condition
kubectl get nodes -w
kubectl describe node <node-name>

# Xem Pod đang và đã được lập lịch lại
kubectl get pods -A -o wide
kubectl get pods -A --field-selector status.phase=Pending

# Kiểm tra event liên quan node và Pod
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Kiểm tra volume attach khi có stateful workload
kubectl get pvc,pv -A
kubectl get volumeattachments
```

### Tình huống node cũ phục hồi sau network partition

Một node có thể mất liên lạc với control plane nhưng process/container vẫn chạy. Trong lúc đó, control plane có thể coi node không sẵn sàng và workload controller tạo Pod thay thế ở node khác. Nếu node cũ sau đó kết nối lại, tiến trình cũ có thể vẫn tồn tại.

Với ứng dụng stateless, request mới thường được điều hướng đến endpoint Ready; cần vẫn kiểm tra connection cũ và quá trình shutdown. Với stateful workload, nguy cơ nghiêm trọng hơn: hai process có thể cùng tin mình là leader hoặc cùng ghi dữ liệu. Cần fencing token, lease/lock có kiểm tra tại data store hoặc cơ chế quorum của ứng dụng. Việc Pod cũ bị đánh dấu `Unknown` không tự chứng minh process đã chết.

Không force detach volume hoặc xóa Pod stateful chỉ để rút ngắn test khi chưa xác minh trạng thái node cũ và backend storage. Có thể gây split-brain hoặc filesystem corruption.

## Thử nghiệm 5: gián đoạn kết nối giữa hai dịch vụ

Network fault có thể làm một service không truy cập được service khác trong khi Pod vẫn `Running` và `Ready`. Điều này kiểm tra timeout, retry, circuit breaker, connection pool, graceful degradation và cách ứng dụng xử lý kết quả không rõ ràng.

Các kiểu fault thường gặp:

| Kiểu lỗi | Biểu hiện | Điều cần kiểm chứng |
|---|---|---|
| Connection reset/refused | Kết nối bị đóng hoặc không được chấp nhận | Client tạo kết nối lại, retry có giới hạn và không lặp side effect |
| Packet loss | Một phần packet bị mất, request chậm hoặc retransmit | Timeout và latency budget đủ hợp lý; không tạo request treo lâu |
| Added latency | Kết nối vẫn hoạt động nhưng phản hồi chậm | Deadline được truyền xuyên service; queue và connection pool không bị cạn |
| Blackhole | Packet bị bỏ mà không có phản hồi | Client timeout hữu hạn; không giữ thread/connection vô hạn |
| DNS failure | Không phân giải được service name hoặc upstream name | Resolver retry/cache hợp lý; ứng dụng phục hồi khi DNS trở lại |
| Partial partition | Chỉ một chiều hoặc một nhóm endpoint mất kết nối | Phát hiện bất đối xứng; không giả định hai bên có cùng quan sát |
| Dependency overload | Kết nối có nhưng dependency từ chối hoặc xử lý chậm | Backpressure, circuit breaker và rate limit bảo vệ hệ thống |

### Cách giới hạn fault

Ưu tiên công cụ fault injection có selector theo namespace, Pod label, source/destination và thời gian. Ví dụ, chỉ làm chậm traffic từ `orders-api` đến `inventory-api` trong staging. Ghi lại rule và thời gian hết hạn để có thể gỡ bỏ chính xác.

NetworkPolicy có thể cho phép hoặc chặn lưu lượng theo policy, nhưng không tự mô phỏng packet loss hoặc latency. Nếu dùng policy để thử chặn kết nối, cần xác minh CNI thực thi NetworkPolicy và xóa policy sau thử nghiệm. Để mô phỏng latency, loss hoặc reset, dùng proxy test hoặc công cụ chaos/network phù hợp; tránh áp dụng `tc netem` trên host dùng chung vì có thể ảnh hưởng các workload ngoài phạm vi.

### Kiểm tra trước và sau fault

```bash
# Xem Pod và Service đích
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get pods -n staging -l app=inventory-api -o wide
kubectl get svc,endpointslice -n staging

# Kiểm tra DNS và HTTP từ một test Pod trong namespace
kubectl run netcheck --rm -it -n staging \
  --image=busybox:1.36 --restart=Never -- sh

# Trong test Pod
nslookup inventory-api.staging.svc.cluster.local
wget -S -O- --timeout=3 \
  http://inventory-api.staging.svc.cluster.local/health/ready
```

Image test cần được phép dùng trong môi trường. Lệnh kiểm tra chỉ xác minh đường truy cập từ test Pod; để chứng minh ứng dụng thực tế xử lý đúng, cần gửi request qua `orders-api` và quan sát metrics/logs/traces của cả hai service.

## Timeout, retry và circuit breaker khi kết nối gián đoạn

Một hệ thống chịu lỗi mạng tốt cần giới hạn thời gian chờ và lượng công việc được retry.

### Timeout và deadline

Mỗi outbound call cần timeout hữu hạn. Deadline tổng thể của request nên được truyền xuống service con để tổng thời gian xử lý không vượt ngân sách của client. Nếu mỗi tầng tự đặt timeout dài và độc lập, một request có thể tiếp tục chạy sau khi client đã bỏ cuộc.

Ví dụ request có ngân sách 2 giây: API gateway dùng 2 giây; `orders-api` dành một phần cho validation và tối đa phần còn lại cho `inventory-api`; service con không được phép giữ kết nối vô hạn. Con số cụ thể cần căn cứ latency baseline và SLO.

### Retry có giới hạn

Retry hữu ích với lỗi tạm thời, nhưng retry không giới hạn có thể làm dependency quá tải. Nên dùng:

- Giới hạn số lần retry và tổng retry budget.
- Exponential backoff và jitter để tránh nhiều client retry cùng lúc.
- Chỉ retry lỗi được xác định là tạm thời.
- Tránh retry thao tác không idempotent nếu không có idempotency key hoặc cơ chế deduplication.
- Không nhân retry ở mọi tầng; nhiều lớp retry có thể làm số request tăng theo cấp số nhân.
- Tôn trọng deadline còn lại của request.

### Circuit breaker và bulkhead

Circuit breaker tạm ngừng gọi dependency khi tỷ lệ lỗi vượt ngưỡng, sau đó cho phép thử lại có kiểm soát ở trạng thái half-open. Bulkhead giới hạn số request/connection đang chờ dependency để một service chậm không chiếm hết tài nguyên của toàn ứng dụng.

Thử nghiệm cần xác minh circuit breaker mở đúng lúc, không giữ trạng thái mở vô hạn sau khi dependency phục hồi và không cho quá nhiều request thử lại đồng thời. Với chức năng không thiết yếu, ứng dụng có thể degraded gracefully bằng cache hoặc kết quả một phần nếu semantics nghiệp vụ cho phép.

## Readiness và dependency failure

Khi một dependency mất kết nối, có nên đánh dấu Pod không Ready hay không phụ thuộc hợp đồng phục vụ của ứng dụng.

- Nếu API không thể phục vụ bất kỳ request quan trọng nào khi dependency mất, readiness có thể phản ánh trạng thái đó để ngừng gửi traffic mới.
- Nếu ứng dụng vẫn phục vụ được phần lớn chức năng hoặc có fallback, readiness quá chặt có thể loại tất cả replica cùng lúc.
- Liveness không nên thất bại chỉ vì dependency bên ngoài tạm thời không truy cập được; nếu không, mọi replica có thể restart cùng lúc.
- Startup probe hữu ích cho quá trình khởi động lâu, nhưng không thay thế readiness cho trạng thái phục vụ hiện tại.

Thử nghiệm network partition nên kiểm tra số endpoint Ready, request thực tế và khả năng phục vụ fallback. Một Pod vẫn Ready trong lúc dependency lỗi không nhất thiết là sai; điều quan trọng là readiness phản ánh đúng hợp đồng dịch vụ và không tạo hiệu ứng domino.

## Ảnh hưởng của replica và node failure đến queue worker

Worker có thể nhận message rồi mất Pod hoặc node trước khi acknowledgment được ghi nhận. Broker có thể giao lại message cho worker khác. Đây là hành vi bình thường của nhiều hệ thống at-least-once.

Thử nghiệm nên xác minh:

- Message đang xử lý có được ack sau khi commit kết quả không?
- Khi worker chết giữa xử lý, message có được giao lại không?
- Consumer có idempotency key hoặc deduplication để tránh side effect trùng không?
- Visibility timeout/lease có phù hợp với thời gian xử lý không?
- Retry và dead-letter policy có hoạt động đúng không?
- Consumer lag có giảm về baseline sau khi replica mới sẵn sàng không?

Không dùng việc message được giao lại như bằng chứng lỗi broker nếu consumer chết trước acknowledgment. Điều cần kiểm tra là semantics được thiết kế có giữ dữ liệu và tránh side effect lặp hay không.

## Ma trận thử nghiệm tham khảo

| ID | Fault | Phạm vi | Chỉ số chính | Kết quả mong đợi |
|---|---|---|---|---|
| REP-01 | Xóa một Pod Deployment | Một replica stateless | Ready replicas, EndpointSlice, error rate, latency | ReplicaSet tạo Pod mới; traffic tiếp tục trong ngưỡng |
| REP-02 | Kill container trong Pod test | Một container | Restart count, startup/readiness time | Kubelet restart theo restart policy; không tạo lỗi lan rộng |
| REP-03 | Xóa một StatefulSet Pod theo runbook | Một member test | Quorum, leader, replication lag, PVC | Pod cùng ordinal phục hồi; dữ liệu nhất quán |
| NODE-01 | Drain một node | Một worker | PDB, Pod Pending, reschedule time | Eviction đúng giới hạn; workload được lập lịch lại |
| NODE-02 | Mô phỏng node mất đột ngột | Một node test | Node condition, taint, endpoint, RTO | Hệ thống phát hiện và phục hồi theo node lifecycle |
| NODE-03 | Node cũ kết nối lại sau partition | Một node test/stateful member | Leader identity, fencing, storage | Writer cũ bị ngăn hoặc gia nhập lại an toàn |
| NET-01 | Connection reset | Một cặp service | Error rate, retry count, traces | Retry có giới hạn; không lặp side effect |
| NET-02 | Thêm latency | Một luồng service | p95/p99, timeout, pool saturation | Deadline được tôn trọng; không tạo queue vô hạn |
| NET-03 | Packet loss/blackhole | Một luồng service test | Timeout, retransmission, request duration | Client timeout hữu hạn và phục hồi sau khi bỏ fault |
| NET-04 | DNS failure | Namespace test | DNS error, cache, recovery time | Ứng dụng phát hiện lỗi và phục hồi khi DNS trở lại |
| QUEUE-01 | Worker mất trong lúc xử lý | Một consumer | Redelivery, duplicate count, lag | Message được xử lý lại an toàn và idempotent |

Không cần chạy mọi test trong một phiên. Chọn test theo rủi ro, chạy từng fault độc lập, khôi phục baseline trước khi bắt đầu test tiếp theo.

## Điều kiện dừng thử nghiệm

Người điều phối cần dừng fault injection nếu xuất hiện một trong các điều kiện đã thống nhất trước:

- Error rate vượt ngưỡng an toàn hoặc SLI tiêu thụ error budget quá nhanh.
- Số endpoint Ready hoặc replica khả dụng xuống dưới mức tối thiểu.
- Node ngoài phạm vi thử nghiệm chuyển `NotReady` hoặc workload không liên quan bị ảnh hưởng.
- Database replication lag, lock wait, queue lag hoặc storage error vượt giới hạn.
- Có dấu hiệu mất dữ liệu, duplicate transaction hoặc split-brain.
- Fault không được giới hạn đúng target hoặc không thể gỡ bỏ theo kế hoạch.
- Không còn quan sát được trạng thái hệ thống hoặc người chịu trách nhiệm không thể can thiệp.

Điều kiện dừng nên gắn với hành động cụ thể: tắt fault, khôi phục network rule, uncordon node nếu phù hợp, dừng mở rộng thử nghiệm và kích hoạt runbook phục hồi. Không tiếp tục thử nghiệm chỉ để thu thập thêm dữ liệu khi đã vượt ngưỡng an toàn.

## Khôi phục sau mỗi fault

Sau khi dừng fault, không kết thúc ngay khi Pod hoặc node trở lại `Ready`. Cần xác minh toàn bộ đường phục vụ và dữ liệu:

1. Gỡ fault injection, proxy rule hoặc NetworkPolicy test theo đúng đối tượng đã tạo.
2. Khôi phục node, network route hoặc dependency về trạng thái bình thường.
3. Xác minh Pod, node, EndpointSlice và PDB trở lại baseline.
4. Kiểm tra volume attach/mount và trạng thái leader/quorum nếu có stateful workload.
5. Chạy request nghiệp vụ và kiểm tra error rate/latency.
6. Đối soát giao dịch, message và dữ liệu để tìm thao tác mất hoặc lặp.
7. Theo dõi SLI và dependency metrics đến khi ổn định.
8. Ghi lại thời điểm phục hồi, thời gian gián đoạn và hành động cần cải tiến.

Nếu node cũ quay lại sau network partition, xác minh process cũ đã dừng hoặc bị fencing trước khi cho phép nó ghi dữ liệu. Nếu network rule được tạo bằng automation, dùng cùng công cụ để xóa rule thay vì chỉnh tay một phần và để sót trạng thái.

## Ví dụ kế hoạch thử nghiệm tổng hợp

Một API đơn hàng có ba replica, một inventory service có hai replica và một worker tiêu thụ message `order.created`. Mục tiêu là xác minh hệ thống chịu được mất một replica, mất một worker node và gián đoạn kết nối API-to-inventory.

| Giai đoạn | Fault | Giả thuyết | Tiêu chí đạt |
|---|---|---|---|
| 1 | Xóa một Pod `orders-api` | Deployment thay Pod và Service tiếp tục phục vụ | Còn ít nhất hai endpoint Ready; SLI trong ngưỡng; Pod mới Ready trong thời gian mục tiêu |
| 2 | Drain một node chứa worker | Worker được tạo lại trên node khác và broker giao lại message chưa ack | Consumer lag phục hồi; không mất message; không có side effect trùng |
| 3 | Thêm latency giữa `orders-api` và `inventory-api` | Client timeout và retry theo budget; API không giữ connection vô hạn | p99 trong ngưỡng thử nghiệm; dependency không bị retry storm |
| 4 | Khôi phục network | Kết nối được thiết lập lại; circuit breaker chuyển qua half-open và đóng lại sau các lần thử thành công theo policy | Error rate và latency trở về baseline; không cần restart toàn bộ replica |

Các bước nên chạy riêng biệt, với baseline mới sau mỗi lần khôi phục. Nếu bước 1 chưa đạt, không tiếp tục bước 2 vì trạng thái ứng dụng chưa ổn định.

## Báo cáo kết quả và chuyển thành cải tiến

Một báo cáo thử nghiệm nên ghi:

- Test ID, mục tiêu, giả thuyết và phạm vi fault.
- Cluster, namespace, workload, image version và cấu hình liên quan.
- Baseline trước fault và timestamp bắt đầu/kết thúc.
- Công cụ, selector và tham số fault injection.
- Replica/node/endpoint bị ảnh hưởng và hành vi controller.
- Metrics, logs, traces, events và lỗi nghiệp vụ.
- Thời gian phát hiện, thời gian phục hồi và mức suy giảm SLI.
- Kết quả kiểm tra dữ liệu, queue và tính nhất quán.
- Điều kiện dừng có xảy ra không và cách khôi phục.
- Kết luận PASS/FAIL, nguyên nhân và action item có owner.

Nếu test thất bại, hãy phân loại nguyên nhân trước khi tăng replica hoặc thay timeout. Ví dụ:

- Pod thay thế Pending vì thiếu capacity: xem node pool, request, affinity và autoscaler.
- Endpoint vẫn trỏ đến Pod lỗi: xem readiness, selector và EndpointSlice.
- Node mất nhưng Pod stateful mới không mount được volume: xem CSI, attachment state và fencing.
- Network phục hồi nhưng request vẫn lỗi: xem connection pool, DNS cache, circuit breaker và retry state.
- Worker xử lý message trùng: xem acknowledgment timing, idempotency và deduplication.

Sau khi sửa, chạy lại đúng test case với cùng tiêu chí để chứng minh vấn đề đã được giải quyết. Có thể đưa các test quan trọng vào game day hoặc pipeline kiểm thử resilience định kỳ.

## Những hiểu lầm thường gặp

- **Xóa Pod là mô phỏng đầy đủ mất node:** xóa một Pod không tái hiện việc nhiều Pod cùng mất, node condition, taint và storage detach.
- **Drain và node crash giống nhau:** drain dùng voluntary eviction và có thể bị PDB giới hạn; node crash là involuntary disruption.
- **PDB ngăn mọi Pod bị xóa:** PDB chủ yếu bảo vệ eviction qua Eviction API; xóa Pod trực tiếp không phải cách kiểm thử PDB.
- **Pod mới `Running` nghĩa là đã phục hồi:** cần readiness, endpoint và request nghiệp vụ.
- **Node `NotReady` chứng minh process cũ đã chết:** node có thể bị partition nhưng process vẫn chạy.
- **NetworkPolicy mô phỏng packet loss:** NetworkPolicy kiểm soát allow/deny; latency/loss cần công cụ fault injection phù hợp.
- **Retry càng nhiều càng an toàn:** retry không giới hạn có thể tạo retry storm và side effect trùng.
- **Liveness nên kiểm tra mọi dependency:** dependency lỗi có thể làm toàn bộ replica restart cùng lúc.
- **Không có alert nghĩa là không có lỗi:** telemetry có thể mất trong chính thử nghiệm.
- **Pod phục hồi nghĩa là dữ liệu đã phục hồi:** cần kiểm tra quorum, transaction, message và checksum/invariant.

## Câu hỏi tự kiểm tra

- Mất replica, mất node và network partition khác nhau ở cơ chế phục hồi nào?
- Vì sao cần baseline và giả thuyết trước khi tạo fault?
- Khi xóa Pod Deployment, controller nào tạo Pod thay thế và EndpointSlice thay đổi ra sao?
- Vì sao StatefulSet cần kiểm tra ordinal, PVC, quorum và fencing trước khi thử nghiệm?
- PDB áp dụng cho voluntary eviction như thế nào? Vì sao không bảo vệ node crash?
- Drain node khác abrupt node loss ở điểm nào?
- Tại sao node cũ có thể vẫn ghi dữ liệu sau khi mất kết nối control plane?
- Network latency, packet loss, reset và blackhole tạo ra các triệu chứng khác nhau thế nào?
- Timeout, retry budget, exponential backoff và circuit breaker phối hợp ra sao?
- Vì sao liveness probe không nên phụ thuộc trực tiếp vào database bên ngoài?
- Làm thế nào kiểm tra queue worker mất giữa lúc xử lý mà không tạo side effect trùng?
- Những điều kiện nào buộc người điều phối phải dừng thử nghiệm?

Thử nghiệm mất replica, mất node và kết nối gián đoạn có kiểm soát biến các giả định về self-healing và resilience thành bằng chứng vận hành. Khi fault có phạm vi rõ, baseline và tiêu chí đạt được xác định trước, đội ngũ có thể quan sát controller, scheduler, Service, CNI, CSI và ứng dụng phối hợp ra sao. Kiểm tra cả request, dữ liệu và thời gian phục hồi giúp phát hiện điểm yếu như thiếu capacity, probe sai, retry storm, storage attachment chậm hoặc writer cũ chưa bị fencing trước khi những tình huống đó xảy ra với người dùng.
