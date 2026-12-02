# Phối hợp mở rộng workload với bổ sung hoặc thu hẹp năng lực nút

Khi tải tăng, Kubernetes có thể tạo thêm Pod để tăng năng lực phục vụ. Nếu các Pod mới không còn node phù hợp, cluster cần bổ sung năng lực tính toán bằng cách mở rộng node pool. Khi tải giảm, hệ thống có thể giảm số Pod và thu hẹp node pool để tiết kiệm chi phí. Hai quá trình này liên quan chặt chẽ nhưng do các controller khác nhau điều khiển.

Horizontal Pod Autoscaler (HPA) điều chỉnh số replica của workload dựa trên metric. Scheduler tìm node phù hợp cho các Pod mới dựa trên resource requests và ràng buộc scheduling. Cluster Autoscaler hoặc node autoscaler của nền tảng bổ sung node khi có Pod không thể lập lịch và có node group phù hợp để mở rộng. Khi thu hẹp, autoscaler phải xác định node có thể loại bỏ, di chuyển Pod và tôn trọng các giới hạn disruption áp dụng.

Mở rộng hiệu quả cần phối hợp cả ba lớp: nhu cầu của workload, khả năng đặt Pod lên node và khả năng cung cấp node. Chỉ tăng replica mà không có capacity sẽ tạo Pod `Pending`; chỉ thêm node mà workload không tăng replica có thể làm lãng phí tài nguyên. Khi scale down, giảm Pod và xóa node sai thứ tự có thể làm gián đoạn dịch vụ hoặc khiến Pod không thể chuyển sang vị trí mới.

## Ba lớp điều khiển khi mở rộng cluster

Một luồng mở rộng phổ biến diễn ra như sau:

1. Metric cho thấy workload cần thêm năng lực.
2. HPA tăng số replica của Deployment hoặc StatefulSet.
3. Scheduler thử đặt các Pod mới lên node hiện có dựa trên requests, taint, affinity, topology, volume và các điều kiện khác.
4. Nếu một số Pod không thể lập lịch vì thiếu capacity, chúng ở trạng thái `Pending` với sự kiện `FailedScheduling`.
5. Cluster Autoscaler hoặc node autoscaler nhận diện Pod chưa thể lập lịch và tìm node group có thể đáp ứng yêu cầu.
6. Node mới được cấp phát, tham gia cluster và trở thành `Ready`.
7. Scheduler lập lịch Pod lên node mới; Pod khởi động, vượt qua readiness và tham gia phục vụ.

```mermaid
flowchart TD
    A[Metric tải hoặc nhu cầu tăng] --> B[HPA điều chỉnh replicas]
    B --> C[Pod mới được tạo]
    C --> D[Scheduler đánh giá requests và ràng buộc]
    D --> E{Có node phù hợp?}
    E -->|Có| F[Pod được gán node]
    E -->|Không| G[Pod Pending / FailedScheduling]
    G --> H[Cluster Autoscaler tìm node group phù hợp]
    H --> I[Node mới được cấp phát và tham gia cluster]
    I --> D
    F --> J[Container khởi động và readiness thành công]
    J --> K[Workload nhận thêm lưu lượng]
```

HPA không trực tiếp tạo node. Cluster Autoscaler cũng không tự tăng replica ứng dụng chỉ vì CPU node cao. Mỗi lớp phản ứng với tín hiệu và tài nguyên khác nhau; cần theo dõi độ trễ giữa các bước để biết điểm nghẽn nằm ở workload, scheduler hay hạ tầng.

## Horizontal scaling và vertical scaling

Có hai hướng chính để tăng năng lực cho workload:

| Hướng mở rộng | Thay đổi | Phù hợp khi | Giới hạn thường gặp |
|---|---|---|---|
| Horizontal scaling | Tăng hoặc giảm số Pod replica. | Ứng dụng có thể chạy nhiều instance và chia tải qua Service/queue. | Cần xử lý state, session, đồng bộ và giới hạn dependency khi nhiều replica cùng hoạt động. |
| Vertical scaling | Tăng hoặc giảm CPU/memory request và có thể cả limit của Pod. | Một tiến trình cần thêm tài nguyên hoặc ứng dụng khó chia nhỏ. | Node phải đủ capacity; thay đổi request có thể yêu cầu tạo lại Pod tùy cơ chế cập nhật. |

Horizontal scaling thường được điều khiển bằng HPA. Vertical Pod Autoscaler (VPA) có thể đề xuất hoặc áp dụng request/limit dựa trên mức sử dụng. VPA không bổ sung node; nếu request mới không vừa node hiện có, Pod vẫn cần scheduler và có thể khiến node autoscaler mở rộng cluster.

Không phải workload nào cũng scale ngang an toàn. Database có thể cần thêm replica theo giao thức riêng, chuyển shard hoặc tham gia quorum. StatefulSet chỉ tạo thêm ordinal và PVC; nó không tự cấu hình replication hay phân phối dữ liệu. Với workload stateful, cần dùng database operator hoặc runbook được hỗ trợ.

## Resource requests là cơ sở để scheduler đặt Pod

Scheduler chủ yếu dùng `requests` để đánh giá lượng tài nguyên cần giữ chỗ trên node. `limits` đặt giới hạn thực thi của container theo cơ chế CPU/memory; chúng không thay thế requests trong quyết định đặt Pod thông thường.

Ví dụ một container khai báo:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Scheduler cần tìm node còn đủ 500 millicore CPU và 512 MiB memory allocatable sau khi tính các Pod đã được cấp phát. Một node có CPU usage thấp vẫn có thể không nhận thêm Pod nếu tổng requests đã gần hết allocatable.

Đối với node, cần phân biệt:

- `capacity`: tổng tài nguyên mà node cung cấp.
- `allocatable`: tài nguyên có thể cấp cho Pod sau khi dành phần cho hệ điều hành, kubelet và các thành phần hệ thống.
- Tổng requests đã được đặt: lượng tài nguyên scheduler đã tính cho các Pod đang được gán trên node.
- Usage thực tế: CPU/memory đang được tiêu thụ; số liệu này hữu ích cho capacity planning nhưng không phải cơ sở duy nhất của scheduler.

Requests quá thấp có thể khiến scheduler xếp quá nhiều Pod lên node, dẫn đến contention và throttling. Requests quá cao làm giảm mật độ Pod và khiến autoscaler mở rộng node pool sớm hơn. Nên đo p95/p99 usage trong tải thực tế, xét burst và mức dự phòng, rồi điều chỉnh requests theo chu kỳ.

## HPA điều chỉnh số replica

HPA là controller định kỳ đọc metric và điều chỉnh trường scale của workload mục tiêu. HPA thường áp dụng cho Deployment và StatefulSet thông qua scale subresource. Các nguồn metric phổ biến gồm:

- **Resource metrics:** CPU hoặc memory của Pod, thường lấy từ Metrics Server.
- **Custom metrics:** metric của Pod hoặc ứng dụng, ví dụ số request đang xử lý hoặc độ trễ hàng đợi.
- **External metrics:** metric bên ngoài Kubernetes, ví dụ độ dài queue hoặc số message chưa xử lý từ hệ thống giám sát.

Với metric tỷ lệ, công thức khái quát thường dùng để tính replica mong muốn là:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetricValue}{targetMetricValue} \right\rceil
\]

Ví dụ có 4 replica, CPU utilization trung bình là 80% và mục tiêu là 50%:

\[
\left\lceil 4 \times \frac{80}{50} \right\rceil = 7
\]

HPA sẽ tính số replica mong muốn xấp xỉ 7 trước khi áp dụng giới hạn min/max và các chính sách scale. Công thức thực tế còn chịu ảnh hưởng của metric thiếu, Pod chưa Ready, tolerance và các quy tắc xử lý của controller.

### Ví dụ HPA theo CPU

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

HPA giữ tối thiểu 3 và tối đa 20 replica. Scale-up có thể tăng theo các policy khai báo; scale-down có cửa sổ ổn định 300 giây để tránh giảm replica ngay khi tải vừa hạ trong thời gian ngắn. Các giá trị chỉ là ví dụ, cần dựa trên tốc độ khởi động Pod và khả năng chịu tải của dependency.

Với CPU `averageUtilization`, utilization được tính tương đối với CPU requests. Nếu container không khai báo CPU request, metric utilization cho container đó không thể được tính đầy đủ và HPA có thể không đưa ra quyết định như mong đợi. Hãy bảo đảm requests được khai báo nhất quán cho container mà HPA cần đánh giá.

### Chọn metric phản ánh nhu cầu thực

CPU không phải lúc nào cũng phản ánh đúng tải. Một API có thể chờ database hoặc giới hạn concurrency trong khi CPU thấp. Một worker có thể cần scale theo số message đang chờ thay vì CPU. Chọn metric theo điểm nghẽn của ứng dụng:

| Loại workload | Metric có thể phù hợp |
|---|---|
| HTTP API | Request rate, số request đang xử lý, latency hoặc CPU tùy bottleneck. |
| Queue worker | Queue depth, oldest message age, số message trên mỗi worker. |
| Stream processor | Consumer lag, partition assignment và throughput. |
| Batch workload | Số job đang chờ, thời gian hoàn thành mục tiêu hoặc parallelism được phép. |
| Database | Thường cần cơ chế scale/replication riêng; không chỉ tăng replica theo CPU. |

Metric phải có nguồn đáng tin cậy và không bị thiếu khi tải tăng. Nếu metric adapter hoặc monitoring system gặp lỗi, HPA có thể không tính được replica mong muốn. Cần giám sát trạng thái HPA và sự kiện metric, không chỉ nhìn số replica.

## Điều tiết tốc độ scale-up và scale-down

Scale-up quá chậm có thể làm tăng latency và backlog. Scale-up quá nhanh tạo nhiều Pod cùng tải image, mở connection pool, warm cache và gọi dependency, gây startup storm. Scale-down quá nhanh có thể làm mất capacity trước khi tải thực sự ổn định hoặc làm gián đoạn request đang xử lý.

HPA `behavior` cho phép điều chỉnh:

- `stabilizationWindowSeconds`: khoảng thời gian xem xét các replica đề xuất gần đây để giảm dao động.
- `policies`: giới hạn số Pod hoặc tỷ lệ phần trăm thay đổi trong một chu kỳ.
- `selectPolicy`: chọn cách áp dụng các policy, ví dụ mức tăng lớn nhất hoặc nhỏ nhất.
- `selectPolicy: Disabled`: tắt hướng scale tương ứng trong khi vẫn giữ hướng còn lại hoạt động.

Thường nên cho scale-up phản ứng nhanh hơn scale-down. Khi tải tăng, thêm capacity giúp xử lý backlog. Khi tải giảm, chờ đủ lâu giúp tránh dao động do burst ngắn. Tuy nhiên, cửa sổ quá dài giữ nhiều Pod nhàn rỗi và tăng chi phí; cần dựa vào đặc tính tải.

HPA không thay thế cơ chế retry/backoff của ứng dụng. Nếu dependency đang quá tải, tăng replica có thể làm tổng số request hoặc connection tăng thêm. Cần đặt connection pool, concurrency limit, rate limit và circuit breaker phù hợp với capacity của dependency.

## VPA điều chỉnh tài nguyên cho Pod

Vertical Pod Autoscaler có thể quan sát mức sử dụng và đưa ra đề xuất CPU/memory requests. Tùy phiên bản và cấu hình VPA, nó có thể chỉ cung cấp khuyến nghị hoặc áp dụng thay đổi bằng cách cập nhật Pod, có thể dẫn đến việc tạo lại Pod.

Ví dụ VPA ở chế độ chỉ khuyến nghị:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: catalog-api-vpa
  namespace: production
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  updatePolicy:
    updateMode: "Off"
```

`Off` yêu cầu VPA tạo recommendation mà không tự cập nhật Pod. VPA cần được cài đặt riêng; đây không phải API built-in mặc định của mọi cluster. Trước khi dùng chế độ tự cập nhật, cần hiểu hành vi evict/recreate hoặc in-place update được hỗ trợ bởi phiên bản và cấu hình đang triển khai.

Không nên để VPA và HPA cùng thay đổi CPU requests trong khi HPA đo CPU utilization dựa trên requests mà không đánh giá tương tác. Khi VPA tăng request, utilization tương đối có thể giảm và HPA có thể scale down; khi VPA giảm request, utilization có thể tăng và HPA scale up. Một mô hình phổ biến là HPA theo custom/external metric cho số replica và VPA tối ưu requests, hoặc phân công mỗi controller quản lý các chiều tài nguyên khác nhau sau khi kiểm tra hỗ trợ.

## Cluster Autoscaler bổ sung node khi Pod không thể lập lịch

Cluster Autoscaler thường quan sát Pod `Pending` do scheduler đánh dấu không thể lập lịch. Nó đánh giá các node group có thể mở rộng để xem nếu thêm node vào group đó thì Pod có thể được đặt hay không. Nếu có node group phù hợp và còn trong giới hạn cấu hình, autoscaler yêu cầu nhà cung cấp hạ tầng tạo node mới.

Cluster Autoscaler không đơn giản thêm node khi CPU trung bình của cluster cao. Nếu mọi Pod đều đã được lập lịch và không có Pod unschedulable, node autoscaler có thể không mở rộng dù node usage cao. Trong trường hợp đó, cần xem lại requests, giới hạn workload, HPA metric hoặc năng lực của Pod hiện có.

Các điều kiện ảnh hưởng khả năng mở rộng node:

- Node group có cấu hình CPU architecture, GPU, memory và loại instance phù hợp.
- Taint/toleration và node affinity cho phép Pod chạy trên node mới.
- Node pool chưa chạm giới hạn `maxSize` hoặc quota của cloud provider.
- Topology và zone của volume cho phép Pod được đặt ở vị trí mới.
- Node template có đủ Pod capacity, allocatable và tài nguyên mở rộng.
- Image, CNI, CSI và bootstrap node có thể hoàn tất để node trở thành Ready.

Nếu Pod yêu cầu GPU nhưng node group không có GPU, hoặc Pod bắt buộc ở zone không có node pool, thêm node vào một nhóm không phù hợp không giải quyết được `Pending`. Cần đọc sự kiện `FailedScheduling` và cấu hình node group trước khi thay đổi autoscaler.

## Node pool và giới hạn mở rộng

Node pool là nhóm node có cấu hình tương tự, thường chia theo loại máy, zone, kiến trúc hoặc workload class. Mỗi pool thường có giới hạn số node tối thiểu và tối đa. Cluster Autoscaler hoặc node autoscaler có thể thay đổi số node trong phạm vi đó.

Một cluster có thể có nhiều pool:

| Node pool | Mục đích | Ví dụ ràng buộc |
|---|---|---|
| General | API và worker thông thường | CPU/memory phổ thông, Linux. |
| Memory optimized | Cache hoặc xử lý dữ liệu lớn | RAM cao, memory request lớn. |
| GPU | Inference hoặc batch ML | GPU resource, driver và runtime tương thích. |
| System | CoreDNS, metrics và thành phần nền tảng | Ưu tiên độ sẵn sàng và capacity dự phòng. |

Giới hạn pool cần tính đến quota cloud, giới hạn IP của CNI, subnet, địa chỉ IP cho Pod, giới hạn volume attach và thời gian bootstrap. Có thể còn quota theo vùng hoặc loại instance dù node pool chưa đạt maxSize.

Để tăng khả năng scale, nên tránh ràng buộc node affinity quá cụ thể nếu workload không thật sự cần. Ngược lại, với GPU hoặc dữ liệu nhạy cảm, ràng buộc chuyên biệt có thể là yêu cầu bắt buộc; cần bảo đảm node pool tương ứng có thể mở rộng.

## Scale-up end-to-end: ví dụ một API tăng tải

Giả sử API có 3 replica, mỗi Pod request 500m CPU và 512 MiB memory. HPA theo CPU mục tiêu 60% tăng lên 8 replica khi tải tăng. Cluster hiện chỉ còn đủ capacity cho 2 Pod mới, nên 3 Pod còn lại ở trạng thái `Pending`.

Quy trình:

1. HPA cập nhật scale target lên 8 replica.
2. Deployment tạo Pod mới theo rollout/replica controller.
3. Scheduler đặt được một số Pod lên node hiện tại; phần còn lại không vừa requests hoặc ràng buộc.
4. Cluster Autoscaler nhận các Pod unschedulable và đánh giá node group.
5. Autoscaler tăng node pool phù hợp trong giới hạn quota và maxSize.
6. Node mới hoàn tất bootstrap, CNI/CSI và chuyển sang `Ready`.
7. Scheduler gán Pod `Pending` lên node mới.
8. Pod tải image, mount volume nếu cần, khởi động và vượt qua readiness.
9. Service/EndpointSlice đưa Pod Ready vào tập backend; tải được phân phối trên nhiều replica.

Thời gian mở rộng tổng thể gồm thời gian phát hiện metric, chu kỳ HPA, tạo Pod, phát hiện unschedulable, cấp phát VM/node, bootstrap node, pull image và khởi động ứng dụng. Nếu mục tiêu phản hồi tải chỉ vài giây, autoscaling node từ đầu có thể quá chậm; cần duy trì capacity dự phòng hoặc dùng chiến lược overprovisioning phù hợp.

## Overprovisioning và capacity dự phòng

Node mới có thể mất vài phút để được cấp phát và sẵn sàng. Với workload có burst đột ngột, có thể duy trì một phần capacity trống để Pod mới được lập lịch ngay. Overprovisioning đánh đổi chi phí nhàn rỗi để giảm thời gian chờ scale-up.

Các cách thường dùng:

- Duy trì node pool với số node tối thiểu cao hơn nhu cầu trung bình.
- Giữ một số Pod dự phòng có priority thấp và request tài nguyên để chiếm chỗ; khi Pod ưu tiên cao xuất hiện, scheduler có thể preempt Pod dự phòng.
- Dùng node pool chuyên dụng cho workload có thời gian phản hồi scale ngắn.
- Dự báo tải theo lịch và scale node pool trước thời điểm cao điểm nếu nền tảng hỗ trợ.

Overprovisioning bằng placeholder Pod cần thiết kế cẩn thận: Pod dự phòng phải có priority thấp, không tạo tải ứng dụng và không giữ tài nguyên ngoài dự kiến. Cần kiểm tra preemption, PDB và khả năng scheduling của workload ưu tiên cao. Capacity dự phòng cũng phải được tính đến trong ngân sách chi phí.

## Scale-down workload và thu hẹp node pool

Khi tải giảm, HPA có thể giảm replica theo stabilization window và scale-down policies. Deployment controller sẽ giảm số Pod theo số replica mong muốn. Đây là thay đổi workload; nó không đồng nghĩa node được xóa ngay.

Sau khi Pod giảm, một số node có thể trở nên ít sử dụng. Cluster Autoscaler có thể đánh giá node có thể scale down nếu các Pod trên đó di chuyển được sang node khác và việc di chuyển không vi phạm điều kiện vận hành. Quá trình thường gồm:

1. Xác định node ít sử dụng theo tiêu chí autoscaler.
2. Kiểm tra Pod trên node có thể được lập lịch ở nơi khác không.
3. Cordon node và yêu cầu eviction cho các Pod phù hợp.
4. Chờ quá trình eviction hoàn tất và xác nhận workload controller có thể tạo lại Pod trên node còn lại; PDB giúp giữ ngân sách disruption trong giới hạn.
5. Khi node đã drain theo chính sách của autoscaler, yêu cầu cloud provider xóa node. Pod thay thế có thể tiếp tục khởi động sau khi node cũ đã được loại bỏ.

Scale-down node có thể bị chặn bởi PDB, local storage, Pod không do controller quản lý, node affinity, topology, PVC zone, giới hạn tài nguyên trên node còn lại hoặc workload không thể di chuyển. Pod do DaemonSet quản lý được xử lý theo quy tắc riêng và thường không bị drain như Pod thông thường; hành vi cụ thể tùy autoscaler và cấu hình nền tảng.

### PDB và scale-down node

Cluster Autoscaler thường dùng Eviction API để tôn trọng PDB khi di chuyển Pod. Nếu `disruptionsAllowed` bằng 0, node có thể không được loại bỏ. PDB quá chặt làm node pool khó thu hẹp; PDB quá lỏng làm nhiều replica có thể bị di chuyển cùng lúc.

PDB không bảo vệ trực tiếp thao tác giảm replicas do HPA hoặc người vận hành thay đổi scale target. Deployment controller có thể xóa Pod để đáp ứng replica count mới mà không dùng Eviction API. Vì vậy, `minAvailable` không phải giới hạn cho HPA scale-down; hãy dùng HPA behavior và chính sách ứng dụng để điều tiết giảm replica.

### Local storage và Pod không thể di chuyển

Pod dùng `emptyDir` có thể mất dữ liệu khi node bị xóa. Pod dùng local PersistentVolume thường bị ràng buộc với node cụ thể và không thể di chuyển sang node khác như volume mạng. Pod độc lập không có controller cũng có thể ngăn autoscaler loại node vì không có cơ chế tạo lại Pod.

Trước khi dùng local storage, cần quyết định dữ liệu có thể mất hay phải được sao lưu/chuyển đi. Với workload stateful, cần quy trình decommission và detach volume phù hợp. Không xóa node chỉ vì utilization thấp nếu Pod trên node chưa có đường di chuyển an toàn.

## Phối hợp HPA với Cluster Autoscaler

HPA và Cluster Autoscaler có thể tạo một chuỗi phản ứng nhưng không chia sẻ cùng một metric mục tiêu. HPA tăng Pod; scheduler phát hiện thiếu capacity; autoscaler tăng node. Để tránh dao động:

- Đặt `minReplicas` đủ cao để chịu tải nền và giảm độ trễ scale-up.
- Chọn HPA metric gắn với nhu cầu thực, không chỉ CPU nếu bottleneck ở dependency.
- Giới hạn scale-up để không tạo quá nhiều Pod cùng lúc.
- Đặt node pool min/max phù hợp và giữ quota dự phòng.
- Dùng requests sát nhu cầu để scheduler và autoscaler dự đoán capacity đúng.
- Đặt scale-down stabilization để tránh xóa Pod ngay sau burst ngắn.
- Cân nhắc thời gian node bootstrap và image pull khi đặt mục tiêu phản hồi.
- Theo dõi HPA, Pending Pod, node provisioning và thời gian Pod Ready như một chuỗi.

Nếu HPA tăng replica nhưng Cluster Autoscaler không thêm node, kiểm tra Pod events, node group template, max size, quota, taint/affinity và volume topology. Nếu node mới được tạo nhưng Pod vẫn Pending, có thể node không đáp ứng đúng requests hoặc ràng buộc của Pod.

## Autoscaling cho workload stateful

Không nên mặc định dùng HPA để tăng replica của mọi StatefulSet. Với database, tăng replica có thể tạo thành viên mới nhưng không tự động thêm vào replication group, tạo shard, phân phối dữ liệu hoặc thay đổi quorum. Scale-down có thể xóa ordinal cao nhất nhưng không tự decommission member khỏi database.

Trước khi scale stateful workload:

- Xác định database có hỗ trợ thêm/bớt member trực tuyến hay không.
- Dùng operator hoặc công cụ database để bootstrap, join và decommission member.
- Kiểm tra PVC được tạo cho từng ordinal và storage topology.
- Bảo đảm đủ node phù hợp với zone của volume.
- Kiểm tra quorum, replication lag và số bản sao dữ liệu trước khi giảm replica.
- Không để HPA tự động thay đổi replica nếu quy trình nghiệp vụ không hỗ trợ scale ngang an toàn.

Với workload xử lý queue hoặc partitioned stream, cần bảo đảm số consumer không vượt số partition hữu ích hoặc giới hạn downstream. Scale vượt quá điểm đó chỉ tạo Pod nhàn rỗi và có thể làm tăng chi phí.

## Chẩn đoán khi HPA tăng replica nhưng Pod Pending

Bắt đầu bằng việc kiểm tra HPA và trạng thái Pod:

```bash
# Xem HPA, metric hiện tại và replica mong muốn
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production

# Xem số replica của Deployment
kubectl get deployment catalog-api -n production

# Xem Pod Pending và node được gán
kubectl get pods -n production -o wide

# Xem lý do scheduler không thể đặt Pod
kubectl describe pod <pending-pod> -n production
```

Kiểm tra node và capacity:

```bash
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl top pods -n production
```

`kubectl top` cần Metrics Server hoặc nguồn metric tương thích. Đọc thêm `Allocatable`, requests đã cấp phát, taint, label và sự kiện node. Usage hiện tại thấp không chứng minh node còn đủ request để đặt Pod.

Kiểm tra node pool/autoscaler qua log và trạng thái của thành phần được triển khai trong cluster hoặc console của nhà cung cấp. Các tên tài nguyên và lệnh khác nhau theo Cluster Autoscaler, Karpenter hoặc dịch vụ Kubernetes được quản lý. Không giả định mọi nền tảng có cùng API node pool.

Một số nguyên nhân phổ biến:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| HPA báo `unknown` hoặc thiếu metric | Metrics Server, custom metrics adapter, quyền truy cập hoặc metric không có dữ liệu. |
| HPA tăng replicas nhưng Pod `Insufficient cpu/memory` | Node hết allocatable theo requests; node pool có thể chưa scale hoặc đã chạm giới hạn. |
| Pod không khớp node affinity/selector | Không có node pool phù hợp hoặc label không đúng. |
| Pod có untolerated taint | Node pool chuyên dụng có taint mà Pod không tolerate. |
| Pod yêu cầu GPU nhưng không có node phù hợp | Node group GPU chưa có, hết quota hoặc cấu hình resource name sai. |
| PVC/volume không tương thích zone | Storage topology giới hạn vị trí; cần node ở zone phù hợp hoặc quy trình storage khác. |
| Node mới tạo nhưng chưa Ready | Bootstrap, CNI, kubelet, IAM/credential, quota hoặc lỗi provider. |
| HPA scale lên xuống liên tục | Metric nhiễu, stabilization/policies chưa phù hợp hoặc requests thay đổi gây dao động. |

## Chẩn đoán khi node pool không thu hẹp

Khi tải đã giảm nhưng node vẫn tồn tại, kiểm tra:

```bash
# Xem phân bố Pod trên từng node
kubectl get pods -A -o wide

# Xem PDB và disruption budget
kubectl get pdb -A
kubectl describe pdb -n production <pdb-name>

# Xem node và trạng thái scheduling
kubectl get nodes
kubectl describe node <node-name>

# Xem Pod dùng local/ephemeral storage và PVC
kubectl get pods -A -o yaml
kubectl get pvc -A
```

Không chia sẻ output YAML toàn cluster nếu có thể chứa Secret hoặc dữ liệu nhạy cảm; chỉ lấy trường cần thiết và redaction trước khi gửi báo cáo.

Các nguyên nhân thường gặp gồm PDB chặn eviction, Pod dùng local storage, Pod unmanaged, ràng buộc anti-affinity không cho Pod chuyển, node còn lại không đủ requests, PVC gắn zone, quy tắc xử lý Pod hệ thống/DaemonSet hoặc autoscaler chưa đủ thời gian ổn định. Với từng nguyên nhân, cần sửa điều kiện hoặc thay đổi kế hoạch bảo trì thay vì xóa node cưỡng bức.

## Runbook phối hợp mở rộng và thu hẹp

### Khi tải tăng

1. Xác nhận metric phản ánh tải thực và dependency còn khả năng nhận thêm traffic.
2. Kiểm tra HPA đang tính số replica nào, metric có thiếu hay nhiễu không.
3. Kiểm tra Pod mới được tạo và sự kiện `FailedScheduling`.
4. Nếu thiếu node, xác minh node pool phù hợp, quota, max size và topology.
5. Theo dõi node mới từ provisioning đến `Ready`, rồi theo dõi Pod đến Ready.
6. Kiểm tra Service endpoints, latency, error rate và tải trên database/cache.
7. Nếu downstream quá tải, giới hạn concurrency hoặc rate thay vì tiếp tục scale API.

### Khi tải giảm

1. Xác nhận tải đã giảm ổn định qua một khoảng thời gian phù hợp.
2. Kiểm tra HPA scale-down policy và số replica tối thiểu cần duy trì.
3. Để workload controller giảm Pod theo chiến lược phù hợp; bảo đảm request đang xử lý được drain.
4. Theo dõi node utilization và khả năng di chuyển Pod sang node còn lại.
5. Kiểm tra PDB, local storage, PVC topology và capacity trước khi autoscaler xóa node.
6. Xác nhận node pool giảm trong giới hạn min size và không ảnh hưởng workload hệ thống.
7. Theo dõi latency, error rate, queue depth và khả năng scale-up trở lại.

## Thiết kế mục tiêu và đánh đổi chi phí

Autoscaling là quyết định cân bằng giữa độ trễ đáp ứng và chi phí. Min replicas cao giữ capacity sẵn sàng nhưng tăng chi phí nền. Min replicas thấp tiết kiệm hơn nhưng thời gian scale-up có thể làm người dùng chịu latency cao. Node pool min size cũng có đánh đổi tương tự.

Khi lập kế hoạch, nên tính đến:

- Tải nền, tải đỉnh và tốc độ tăng tải.
- Thời gian HPA phát hiện metric và tạo Pod.
- Thời gian node provider cấp phát, bootstrap và tham gia cluster.
- Thời gian image pull, startup, cache warmup và readiness.
- Capacity dự phòng để chịu lỗi node/zone trong lúc scale.
- Chi phí node nhàn rỗi so với chi phí latency hoặc lỗi dịch vụ.
- Quota, IP address, storage attach, GPU và các giới hạn của nền tảng.

Không nên tối ưu node utilization đến mức mọi node luôn gần đầy. Một cluster không có headroom có thể không xử lý được burst hoặc node failure, dù mức sử dụng trung bình trông hiệu quả. Hãy xác định mức dự phòng theo SLO và diễn tập tình huống mất node hoặc zone.

## Ghi nhớ

HPA điều chỉnh số Pod theo metric; scheduler đặt Pod dựa trên requests và ràng buộc; Cluster Autoscaler hoặc node autoscaler bổ sung node khi Pod không thể lập lịch và có node pool phù hợp. Khi tải giảm, HPA giảm replica còn node autoscaler chỉ thu hẹp node nếu các Pod có thể di chuyển và điều kiện eviction, storage, topology cùng capacity cho phép.

Để phối hợp tốt, hãy khai báo requests sát nhu cầu, chọn metric đúng bottleneck, giới hạn tốc độ scale, duy trì headroom, thiết kế node pool phù hợp và kiểm tra PDB cùng storage trước bảo trì. Với workload stateful, scale replica phải đi cùng quy trình membership/replication của database. Theo dõi cả HPA, Pod Pending, node provisioning, Pod Ready và dependency để xác định chính xác điểm nghẽn của toàn chuỗi.
