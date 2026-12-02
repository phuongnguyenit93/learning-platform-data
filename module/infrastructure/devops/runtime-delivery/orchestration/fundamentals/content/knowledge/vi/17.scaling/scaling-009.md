# Giới hạn mở rộng đối với ứng dụng có trạng thái và tài nguyên chuyên dụng

## Vì sao tăng replica không phải lúc nào cũng tăng được năng lực xử lý?

Horizontal scaling thường được hiểu là tăng số Pod để xử lý nhiều request hơn. Với API stateless, cách làm này tương đối trực tiếp: tạo thêm replica, đưa chúng vào Service và phân phối request. Với ứng dụng có trạng thái hoặc phụ thuộc tài nguyên chuyên dụng, số Pod chỉ là một phần của bài toán.

Một database có thể cần đồng bộ dữ liệu giữa replica, bầu primary, chia shard và duy trì quorum. Một hệ thống xử lý message có thể bị giới hạn bởi số partition hoặc số consumer hoạt động song song. Một workload AI có thể cần GPU đúng loại và dung lượng bộ nhớ thiết bị; thêm Pod không tạo thêm GPU nếu node pool đã hết thiết bị. Một ứng dụng dùng local NVMe hoặc volume theo zone có thể chỉ chạy được trên nhóm node có dữ liệu tương thích.

**Scaling limit (giới hạn mở rộng)** là giới hạn thực tế khiến việc tăng số replica hoặc tài nguyên không còn làm năng lực xử lý tăng tương ứng, thậm chí làm hệ thống chậm hơn hoặc kém ổn định. Giới hạn có thể đến từ kiến trúc dữ liệu, đồng bộ, storage, mạng, thiết bị, quota, khả năng cấp node hoặc chi phí.

Trong module điều phối container, cần phân biệt ba câu hỏi:

- Workload có thể tạo thêm Pod hay không?
- Scheduler có thể đặt Pod mới lên node đáp ứng mọi yêu cầu hay không?
- Khi Pod mới chạy, hệ thống dữ liệu và dependency có thực sự xử lý được thêm tải hay không?

HPA có thể tăng số Pod nhưng không tự chia shard database, tạo partition cho message broker, cấp GPU mới hoặc di chuyển dữ liệu sang node khác. Mở rộng thành công cần phối hợp giữa autoscaler, scheduler, storage, ứng dụng và hệ thống dữ liệu.

## Phân biệt scale up và scale out

Hai hướng mở rộng phổ biến có đặc điểm khác nhau:

| Hướng | Cách thực hiện | Điểm mạnh | Giới hạn thường gặp |
|---|---|---|---|
| Scale up (vertical) | Tăng CPU, memory, IOPS hoặc cấu hình của một instance | Ít thay đổi topology; tránh một phần chi phí đồng bộ giữa replica | Bị giới hạn bởi kích thước máy/instance, quota và thời gian resize; có thể cần restart hoặc downtime |
| Scale out (horizontal) | Thêm instance, Pod, node, shard hoặc consumer | Tăng song song và có thể tăng khả năng chịu lỗi | Cần phân chia dữ liệu, điều phối thành viên, đồng bộ, network và capacity tương ứng |

Scale up có thể phù hợp với database đơn thể hoặc tiến trình cần bộ nhớ lớn. Scale out phù hợp khi ứng dụng có thể chia tải hoặc dữ liệu theo cách an toàn. Nhiều hệ thống kết hợp hai hướng: tăng kích thước mỗi node đến một mức hợp lý rồi thêm node hoặc replica.

Không nên đánh giá hiệu quả chỉ bằng CPU utilization. Một database có thể chỉ dùng 40% CPU nhưng đã chạm giới hạn connection, IOPS, lock contention hoặc replication lag. Một GPU workload có thể sử dụng GPU cao nhưng bị giới hạn bởi CPU preprocessing hoặc tốc độ đọc dữ liệu. Cần đo đúng tài nguyên đang là nút thắt.

## Vì sao ứng dụng có trạng thái khó scale out?

### Trạng thái không tự được chia sẻ giữa các Pod

Nếu trạng thái quan trọng chỉ nằm trong bộ nhớ của một Pod, replica mới không tự biết session, transaction hoặc dữ liệu mà Pod cũ đang giữ. Khi tăng replica, request có thể đến một Pod chưa có trạng thái cần thiết. Ứng dụng cần chuyển state ra hệ thống dùng chung, dùng sticky session có chủ đích, hoặc thiết kế cơ chế đồng bộ/replication.

Với database, tăng số Pod database không đồng nghĩa tăng khả năng ghi. Nhiều database dùng mô hình primary-replica: primary nhận ghi, replica phục vụ đọc hoặc dự phòng. Thêm read replica có thể tăng năng lực đọc nhưng không tăng tuyến ghi nếu mọi transaction vẫn đi qua primary. Muốn scale write thường cần partitioning/sharding, phân vùng dữ liệu hoặc một kiến trúc multi-writer có kiểm soát.

### Đồng bộ và replication tạo thêm chi phí

Khi có nhiều replica, dữ liệu có thể phải truyền qua mạng để đồng bộ. Replication đồng bộ thường tăng độ trễ ghi vì cần xác nhận từ nhiều thành viên; replication bất đồng bộ có thể có replication lag và rủi ro mất một phần dữ liệu khi failover. Tăng số thành viên cũng làm tăng lượng traffic, số kết nối và công việc quản lý membership.

Nếu mỗi request cần khóa một bản ghi hoặc cập nhật cùng một tài nguyên, nhiều Pod có thể tranh chấp lock. Throughput không tăng tuyến tính theo số replica vì thời gian chờ khóa và transaction retry tăng lên. Cần đo lock wait, deadlock, transaction abort và replication lag trước khi tiếp tục scale.

### Quorum và số thành viên

Một số hệ thống phân tán dùng quorum để xác định trạng thái được chấp nhận. Với quorum đa số, cụm có `N` thành viên cần ít nhất `floor(N/2) + 1` thành viên để đạt majority. Vì vậy, tăng số thành viên không phải lúc nào cũng tăng khả năng chịu lỗi theo cách đơn giản; cấu hình topology và phân bố failure domain mới quyết định cụm có giữ được quorum khi mất node hoặc zone hay không.

Ví dụ, cụm ba thành viên có thể tiếp tục hoạt động khi mất một thành viên; cụm bốn thành viên vẫn cần ba thành viên để đạt majority. Thêm thành viên có thể tăng dung lượng hoặc phân bố dữ liệu theo thiết kế của sản phẩm, nhưng cũng có thể tăng chi phí replication và yêu cầu mạng. Phải theo hướng dẫn của database/broker cụ thể thay vì tự thay số replica theo HPA.

## StatefulSet không phải bộ điều khiển tự động mở rộng dữ liệu

StatefulSet cung cấp danh tính ổn định, thứ tự ordinal và PVC riêng cho từng Pod thông qua `volumeClaimTemplates`. Nó phù hợp với workload cần danh tính thành viên như database, broker hoặc hệ thống lưu trữ phân tán.

Tuy nhiên, tăng `replicas` của StatefulSet chỉ tạo thêm Pod và PVC tương ứng. Nó không tự động:

- Thêm node mới vào membership của database hoặc broker.
- Chia lại shard, partition hoặc dữ liệu hiện có.
- Rebalance dữ liệu giữa các thành viên.
- Chuyển primary hoặc leader theo đúng chính sách của ứng dụng.
- Cập nhật replication factor, quorum hoặc topology của cụm dữ liệu.
- Bảo đảm Pod mới đã sẵn sàng phục vụ trước khi nhận tải.

Ví dụ StatefulSet ba thành viên có PVC riêng:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: database
          image: registry.example.com/ledger-db:1.0.0
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-zonal
        resources:
          requests:
            storage: 100Gi
```

Khi tăng `replicas` từ 3 lên 4, StatefulSet tạo Pod `ledger-3` và PVC riêng. Ứng dụng phải có quy trình gia nhập thành viên, đồng bộ dữ liệu và xác nhận node mới khỏe trước khi dùng nó. Nếu không có Operator hoặc automation quản lý membership, Pod mới có thể chạy nhưng không tham gia cụm dữ liệu đúng cách.

Với workload stateful, scale down cũng cần quy trình. Giảm replica có thể xóa Pod có ordinal cao nhất, nhưng không nhất thiết xóa PVC của nó. Việc giữ PVC giúp bảo toàn dữ liệu khi Pod được tạo lại; nó cũng có nghĩa dữ liệu cũ vẫn tiêu thụ storage và cần chính sách dọn dẹp riêng. Trước khi loại thành viên, ứng dụng thường cần decommission, chuyển shard/partition, xác nhận replica còn lại đủ quorum và chỉ sau đó mới giảm số Pod.

## Những nút thắt thường gặp khi scale ứng dụng stateful

| Nút thắt | Dấu hiệu | Vì sao thêm Pod không giải quyết được |
|---|---|---|
| Primary chỉ nhận ghi | CPU/connection của primary cao; read replica còn nhàn | Tất cả write vẫn dồn về một điểm |
| Lock contention | Lock wait, deadlock và transaction retry tăng | Nhiều replica tranh chấp cùng dữ liệu |
| Replication lag | Replica đọc dữ liệu cũ hoặc lag tăng | Đồng bộ không theo kịp tốc độ ghi |
| Connection limit | Lỗi từ chối kết nối hoặc pool chờ lâu | Mỗi Pod mới mở thêm connection đến database có giới hạn |
| Storage IOPS/throughput | I/O latency tăng dù CPU còn thấp | Volume hoặc backend storage đã chạm giới hạn |
| Data locality | Pod Pending do volume node affinity/topology | Node mới không truy cập được volume hiện tại |
| Partition/shard thiếu | Một số shard quá nóng, shard khác nhàn | Phân bố dữ liệu không đều; tăng replica không tự chia lại dữ liệu |
| Quorum/membership | Thành viên không đồng thuận hoặc election kéo dài | Số Pod tăng nhưng topology/quorum không được cấu hình đúng |
| Network | Latency, retransmission hoặc băng thông giữa node cao | Replication và giao tiếp peer bị giới hạn bởi mạng |
| Hot key/hot partition | Một khóa hoặc partition nhận phần lớn request | Tải tập trung vào một đơn vị dữ liệu không thể song song hóa |

Trước khi scale, xác định nút thắt nằm ở compute, storage, network, database semantics hay giới hạn nghiệp vụ. Thêm Pod chỉ hữu ích khi nó làm tăng năng lực ở đúng lớp đang bị giới hạn.

## Autoscaling cho workload stateful cần tín hiệu phù hợp

HorizontalPodAutoscaler (HPA) điều chỉnh số replica của workload dựa trên metrics. HPA hoạt động tốt với ứng dụng có thể xử lý thêm tải khi có thêm Pod. Với workload stateful, metric CPU có thể không phản ánh đúng khả năng phục vụ.

Các tín hiệu hữu ích tùy loại workload:

- **API/worker:** request rate, số request đang chờ, queue depth, thời gian xử lý và CPU/memory.
- **Message consumer:** lag theo partition, số message chưa xử lý và tốc độ tiêu thụ; số consumer hữu ích còn phụ thuộc số partition và giới hạn consumer group.
- **Database:** connection saturation, query latency, IOPS, replication lag, lock wait và dung lượng. Những metric này có thể dẫn đến scale up, thêm read replica hoặc shard, nhưng không nhất thiết tăng trực tiếp Pod bằng HPA.
- **Stream processor:** partition lag, throughput, checkpoint duration và số task có thể chạy song song.
- **GPU inference:** request queue, batch wait, GPU utilization, GPU memory, model load time và latency theo batch.

HPA tính số replica mong muốn dựa trên chênh lệch giữa metric hiện tại và metric mục tiêu, sau đó bị giới hạn bởi `minReplicas`, `maxReplicas` và behavior policy. Với CPU utilization theo phần trăm request, container cần khai báo CPU requests; nếu thiếu request phù hợp, HPA không thể tính utilization theo cách đó cho container.

Ví dụ HPA cho worker stateless tiêu thụ job từ queue:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
```

Ví dụ này dùng CPU để scale worker có thể chạy độc lập. `maxReplicas` và behavior cần đặt theo capacity của queue, database và cluster; không nên sao chép các con số minh họa vào production mà chưa đo tải.

### HPA không thay thế quy trình scale database

Không nên gắn HPA trực tiếp vào StatefulSet database chỉ vì CPU tăng. Việc thêm database member có thể cần bootstrap, join cluster, replicate dữ liệu, rebalance partition và cập nhật client routing. Scale down có thể yêu cầu decommission và bảo đảm quorum. Nếu quy trình này không được tự động hóa an toàn, HPA có thể làm membership thay đổi nhanh hơn khả năng hội tụ của hệ thống.

Với database, thường dùng autoscaling có kiểm soát theo lớp:

1. Scale up compute/storage của primary hoặc database node nếu sản phẩm hỗ trợ và giới hạn cho phép.
2. Thêm read replica khi tải đọc có thể phân phối và ứng dụng chấp nhận consistency semantics.
3. Thêm shard/partition khi có chiến lược phân vùng và rebalance dữ liệu.
4. Chỉ tự động hóa các bước trên khi Operator hoặc control plane của database hỗ trợ quy trình an toàn, có ngưỡng, cooldown và rollback.

## Queue và giới hạn song song của consumer

Queue depth cao có thể là tín hiệu để tăng worker. Nhưng số worker hữu ích có thể bị giới hạn bởi số partition, thứ tự message, downstream rate limit hoặc database connection capacity.

Ví dụ, một topic có 8 partition trong consumer group thường chỉ cho phép tối đa 8 consumer hoạt động song song có dữ liệu riêng để đọc tại cùng thời điểm. Tăng lên 20 Pod không làm tăng mức song song hữu ích nếu 12 Pod không được gán partition. Nếu message của một khách hàng phải giữ thứ tự, partition key có thể khiến một partition nóng trong khi các partition khác ít tải.

KEDA có thể scale workload dựa trên event source như queue length hoặc consumer lag, nếu cluster đã cài KEDA và scaler phù hợp. Scale-to-zero có thể phù hợp với worker không cần luôn chạy, nhưng cần tính thời gian khởi động, độ trễ nhận message và khả năng giữ kết nối. KEDA không tự tăng số partition hoặc giải quyết hot partition; việc thay đổi topology queue cần một quy trình riêng.

## Giới hạn mở rộng do tài nguyên chuyên dụng

Một số workload không thể chạy trên node bất kỳ vì cần thiết bị hoặc cấu hình phần cứng cụ thể:

- GPU cho huấn luyện hoặc inference.
- FPGA hoặc accelerator chuyên dụng.
- SR-IOV virtual function, RDMA hoặc NIC có tính năng đặc biệt.
- HugePages cho ứng dụng cần vùng bộ nhớ kích thước trang lớn.
- CPU pinning, NUMA locality hoặc thiết bị gắn với một NUMA node.
- Local NVMe hoặc thiết bị lưu trữ cần topology node cụ thể.

Scheduler chỉ có thể đặt Pod lên node quảng bá tài nguyên phù hợp và đáp ứng các ràng buộc khác. Tăng replica khi node pool không còn thiết bị trống sẽ tạo Pod Pending, không tạo thêm năng lực xử lý.

### Extended resources và device plugin

Thiết bị như GPU thường được node công bố qua extended resource do device plugin đăng ký. Pod yêu cầu tài nguyên đó trong `resources.limits` hoặc request tương ứng. Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-inference
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-inference
  template:
    metadata:
      labels:
        app: image-inference
    spec:
      nodeSelector:
        accelerator: nvidia-gpu
      containers:
        - name: inference
          image: registry.example.com/image-inference:3.1.0
          resources:
            requests:
              cpu: "2"
              memory: 8Gi
            limits:
              cpu: "4"
              memory: 12Gi
              nvidia.com/gpu: 1
```

`nvidia.com/gpu` là tên tài nguyên minh họa; tên thực tế phụ thuộc device plugin và cấu hình node. GPU là extended resource, không được overcommit theo cơ chế tài nguyên chuẩn của Kubernetes. Khi dùng cấu hình GPU thông thường, một Pod yêu cầu một GPU sẽ cần một thiết bị còn trống được scheduler nhìn thấy.

Một số nền tảng hỗ trợ chia sẻ GPU qua MIG hoặc time-slicing do device plugin/runtime cấu hình. Đây là khả năng của thiết bị và plugin, không phải việc Kubernetes tự chia một GPU thành các phần tùy ý chỉ bằng cách khai báo số thập phân. Cần kiểm tra isolation, memory limit, hiệu năng và chính sách chia sẻ của giải pháp cụ thể.

### Dedicated node pool, taint và toleration

Node có GPU hoặc thiết bị đặc biệt thường được tách thành node pool riêng để tránh workload thông thường chiếm tài nguyên. Có thể dùng label, taint và toleration:

```bash
# Gắn nhãn cho node pool GPU (ví dụ trên node đã xác định)
kubectl label node gpu-worker-01 accelerator=nvidia-gpu

# Đánh dấu node chỉ dành cho workload có toleration tương ứng
kubectl taint node gpu-worker-01 dedicated=gpu:NoSchedule
```

Pod cần khai báo node selector/affinity và toleration phù hợp. Toleration chỉ cho phép Pod được xem xét trên node có taint; nó không bắt buộc Pod phải chạy ở node đó. Label hoặc node affinity dùng để chọn node có thiết bị cần thiết. Trong production, node label/taint thường được quản lý qua node pool, provisioning system hoặc automation thay vì gắn thủ công từng node.

Nếu có nhiều loại GPU hoặc dung lượng VRAM khác nhau, một label chung `accelerator=nvidia-gpu` có thể chưa đủ. Cần phân biệt model, memory class, MIG profile hoặc capability để Pod không bị lập lịch lên thiết bị không tương thích.

### CPU, NUMA và HugePages

Workload latency-sensitive hoặc network-intensive có thể cần CPU pinning và bộ nhớ nằm gần thiết bị trên cùng NUMA node. Kubernetes CPU Manager với policy `static` có thể cấp CPU độc quyền cho container đủ điều kiện, thường là Pod QoS Guaranteed có CPU request/limit là số nguyên. Topology Manager có thể phối hợp quyết định CPU và thiết bị theo policy được cấu hình trên node.

HugePages cần được cấu hình và dành trước trên node; Pod chỉ yêu cầu loại và dung lượng HugePages có sẵn. Ví dụ:

```yaml
resources:
  requests:
    memory: 2Gi
    hugepages-2Mi: 512Mi
  limits:
    memory: 2Gi
    hugepages-2Mi: 512Mi
```

Ví dụ yêu cầu 512 MiB HugePages kích thước 2 MiB; node phải có đủ lượng HugePages loại này được cấp phát trước. HugePages không thể thay thế memory thông thường cho mọi cấp phát; ứng dụng phải hỗ trợ sử dụng vùng nhớ đó.

## Cluster Autoscaler không tạo ra thiết bị ngay lập tức

Khi Pod Pending do thiếu CPU, memory hoặc extended resource, Cluster Autoscaler có thể yêu cầu tăng node trong một node group nếu node group đó có cấu hình phù hợp và autoscaler nhận diện Pod có thể chạy trên node mới. Tuy nhiên, quá trình tạo node có thể mất thời gian do cloud quota, capacity, boot, device plugin, image pull và warm-up model.

Với GPU, có thể cần node pool chuyên dụng, quota GPU, driver, device plugin và image đã cache. Nếu node pool hết quota hoặc cloud provider không còn capacity, Pod vẫn Pending dù HPA tiếp tục tăng replica. Cluster Autoscaler không thể tự tạo một loại GPU mà node group không được cấu hình để cung cấp.

Các cách giảm thời gian chờ gồm:

- Duy trì một số node dự phòng hoặc warm pool cho tải cần phản hồi nhanh.
- Dùng node pool riêng theo từng loại accelerator.
- Kiểm tra quota và capacity vùng trước khi đặt SLO cho thời gian scale-out.
- Chuẩn bị driver, device plugin và image trước khi đưa node vào phục vụ.
- Giới hạn HPA/KEDA max replicas theo capacity thiết bị thực tế.
- Có hàng đợi hoặc cơ chế admission để điều tiết request khi thiết bị đã bận.

## Kết hợp HPA, VPA và Cluster Autoscaler

Ba cơ chế giải quyết các lớp khác nhau:

| Cơ chế | Thay đổi | Không tự giải quyết |
|---|---|---|
| HPA | Số replica của workload | Không tạo node hoặc chia dữ liệu; không bảo đảm dependency chịu tải |
| VPA | CPU/memory requests và có thể limits theo mode/cấu hình | Không thay thế HPA cho số replica; cập nhật có thể cần restart Pod tùy mode |
| Cluster Autoscaler | Số node trong node group | Không tạo quota/thiết bị không có trong node group; không giải quyết logic stateful |

HPA dựa trên CPU utilization và VPA cùng điều chỉnh CPU requests có thể ảnh hưởng lẫn nhau vì utilization được tính tương đối với request. Cần chọn chiến lược rõ ràng: dùng VPA cho workload không cần HPA theo CPU, dùng VPA ở chế độ chỉ khuyến nghị, hoặc dùng HPA dựa trên custom/external metrics khi phù hợp. Không nên để nhiều controller cùng thay đổi một trường hoặc một mục tiêu mà không hiểu vòng phản hồi.

Với workload chuyên dụng, VPA có thể đề xuất memory/CPU cho container nhưng không tự tăng số GPU hoặc chọn GPU model khác. GPU request thường là extended resource rời rạc; việc đổi loại thiết bị cần Pod template, node selector/affinity và node pool tương ứng.

## Scale down có thể nguy hiểm hơn scale up

Scale down làm giảm replica hoặc giải phóng node, nhưng workload stateful và accelerator cần quy trình dừng an toàn:

- Ngừng nhận công việc mới trước khi terminate worker.
- Hoàn tất, checkpoint hoặc đưa tác vụ đang chạy về hàng đợi.
- Decommission thành viên database/broker và chuyển shard/partition trước khi xóa Pod.
- Bảo đảm quorum và replication factor vẫn đạt yêu cầu.
- Chờ Pod dừng theo `terminationGracePeriodSeconds` và xử lý `SIGTERM`/`preStop` phù hợp.
- Kiểm tra PVC, local data và chính sách retention trước khi dọn dẹp.
- Tránh scale down đồng thời với node drain hoặc rollout nếu chúng cùng giảm capacity.

HPA có `behavior.scaleDown.stabilizationWindowSeconds` và policy để làm chậm việc giảm replica khi metric dao động. Đây là công cụ giảm flapping, không thay thế decommission logic của database hoặc consumer. Với StatefulSet, giảm replica theo ordinal có thể ảnh hưởng thành viên cuối; cần hiểu ứng dụng sẽ xử lý thành viên đó như thế nào.

PodDisruptionBudget giới hạn voluntary eviction qua Eviction API trong phạm vi của nó, nhưng không tự ngăn mọi thao tác xóa Pod hoặc node failure. PDB cũng không hiểu quorum database; cấu hình `minAvailable` phải tương thích với membership và quy trình decommission của ứng dụng.

## Kiểm soát tải lên dependency dùng chung

Một giới hạn phổ biến là các Pod ứng dụng scale nhanh hơn database. Nếu mỗi Pod mở tối đa 30 connection và HPA tăng lên 40 replica, tổng số connection lý thuyết có thể lên đến 1.200, chưa tính worker, migration và tác vụ quản trị. Database có thể hết connection trước khi CPU đạt ngưỡng.

Các biện pháp kiểm soát:

1. Giới hạn connection pool trên mỗi Pod dựa trên max replicas và connection budget của database.
2. Dùng proxy/pooling service khi phù hợp với protocol và semantics của database.
3. Đặt HPA max replicas theo năng lực dependency, không chỉ theo capacity của cluster.
4. Dùng queue để hấp thụ burst và xử lý theo tốc độ mà backend chịu được.
5. Tách read/write path hoặc dùng read replica nếu ứng dụng và consistency model cho phép.
6. Theo dõi connection wait, query latency, lock contention và replication lag.

Scale-out ứng dụng nên có giới hạn đầu vào. Nếu mọi replica cùng retry một dependency đang quá tải, tải có thể tăng theo cấp số nhân. Timeout, backoff, jitter, circuit breaker và admission control giúp bảo vệ dependency trong giai đoạn scale.

## Đo lường hiệu quả và tìm giới hạn thực tế

Trước khi tăng replica, đo baseline và xác định throughput trên mỗi instance. Sau đó tăng tải theo từng bước và quan sát khi nào throughput không còn tăng tương ứng.

Các chỉ số nên theo dõi:

| Lớp | Metrics gợi ý |
|---|---|
| Ứng dụng | Request rate, throughput, p95/p99 latency, in-flight requests, error rate |
| Database | Active connections, pool wait, query latency, lock wait, deadlock, IOPS, replication lag |
| Queue/stream | Queue depth, consumer lag, partition utilization, processing rate, retry/dead-letter count |
| Kubernetes | Desired/ready replicas, Pending Pods, HPA conditions, scheduling events, node allocatable |
| Storage | IOPS, throughput, latency, volume queue depth, attach/mount failures |
| Accelerator | GPU utilization, memory, temperature, device errors, batch size, model load time |
| Network | Throughput, packet loss, retransmission, peer latency và bandwidth giữa node |
| Chi phí | Node-hour, GPU-hour, storage, network egress và chi phí idle capacity |

Một phép đo hữu ích là hiệu suất tăng thêm: so sánh throughput khi có `N` replica và `N + k` replica trong cùng điều kiện tải. Nếu replica tăng 50% nhưng throughput chỉ tăng 5%, cần tìm contention hoặc giới hạn dependency trước khi tiếp tục mở rộng.

## Chẩn đoán Pod Pending khi thiếu tài nguyên chuyên dụng

Khi Pod yêu cầu GPU, HugePages hoặc tài nguyên mở rộng khác, scheduler có thể báo không có node phù hợp. Cần kiểm tra yêu cầu Pod, tài nguyên node quảng bá, taint, label, quota và node pool.

```bash
# Xem Pod và lý do Pending
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production

# Xem capacity/allocatable và label của node
kubectl describe node <node-name>
kubectl get nodes --show-labels

# Xem HPA và trạng thái metrics
kubectl get hpa -n production
kubectl describe hpa image-inference -n production

# Xem sự kiện scheduling và node provisioning
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Xem StatefulSet, PVC và tình trạng volume
kubectl get statefulset,pvc -n production
kubectl get pods -n production -o wide
```

Một số nguyên nhân thường gặp:

- `Insufficient nvidia.com/gpu`: không còn GPU phù hợp được device plugin quảng bá.
- `Insufficient hugepages-2Mi`: node chưa dành trước đủ HugePages hoặc các Pod khác đã sử dụng hết.
- `node(s) had untolerated taint`: Pod thiếu toleration cho node pool chuyên dụng.
- Node selector/affinity không khớp: Pod yêu cầu model GPU hoặc zone không có node tương ứng.
- Volume node affinity conflict: PVC/PV chỉ dùng được ở topology khác với node ứng viên.
- Node pool không scale: Cluster Autoscaler không có group tương thích, quota hết hoặc cloud không có capacity.
- Pod request quá lớn: CPU/memory/GPU request không thể được đặt vừa trên một node dù tổng tài nguyên cluster còn đủ.

Không nên giảm request GPU hoặc bỏ node affinity chỉ để Pod chuyển sang `Running`; việc đó có thể khiến ứng dụng chạy trên thiết bị không tương thích hoặc không đạt hiệu năng. Cần xác định yêu cầu thực sự của workload và bổ sung đúng loại capacity.

## Quy trình thiết kế scaling cho ứng dụng stateful và chuyên dụng

1. **Xác định mô hình trạng thái:** state nằm trong memory, database, PVC, queue hay object storage; ai sở hữu quyền ghi?
2. **Xác định giới hạn song song:** shard, partition, consumer group, quorum, lock và hot key giới hạn số replica hữu ích như thế nào?
3. **Xác định nút thắt:** CPU, memory, IOPS, connection, network, GPU, HugePages hay quota?
4. **Chọn hướng mở rộng:** scale up, read replica, sharding, thêm consumer, thêm GPU node hoặc tăng capacity storage.
5. **Thiết kế vòng đời thành viên:** bootstrap, join, replication, rebalance, decommission, failover và phục hồi.
6. **Cấu hình autoscaling có giới hạn:** chọn metric phù hợp, min/max replicas, stabilization window, scale policy và cooldown.
7. **Đồng bộ với node provisioning:** node pool, taint/label, device plugin, quota, warm pool và thời gian cấp node.
8. **Bảo vệ dependency:** connection budget, queue, rate limit, timeout, retry và circuit breaker.
9. **Kiểm thử scale up/down:** đo latency, throughput, data consistency, quorum, Pod Pending và chi phí.
10. **Đặt điều kiện dừng:** ngừng scale khi replication lag, error rate, connection saturation hoặc chi phí vượt ngưỡng đã định.

## Tình huống tổng hợp: mở rộng hệ thống inference dùng GPU

Một API inference chạy trong Kubernetes nhận request ảnh. Mỗi Pod cần một GPU và model chiếm nhiều bộ nhớ thiết bị. Khi tải tăng, HPA tăng replica nhưng cluster chỉ có hai GPU node và cả hai GPU đã được cấp phát. Pod mới ở trạng thái Pending; API latency tăng dù số replica mong muốn đã tăng.

Để mở rộng đúng, cần phối hợp:

- HPA hoặc KEDA dựa trên queue depth và latency, có `maxReplicas` phù hợp với số GPU dự kiến.
- Cluster Autoscaler có node group GPU đúng loại, quota và capacity vùng.
- Device plugin quảng bá GPU sau khi driver/runtime sẵn sàng.
- Node label/taint và Pod affinity/toleration chọn đúng loại GPU.
- Image và model được cache hoặc tải trước để giảm thời gian warm-up.
- Readiness chỉ thành công sau khi model nạp xong và endpoint có thể phục vụ.
- Request được xếp hàng hoặc từ chối có kiểm soát khi không còn GPU, tránh tạo Pod vô hạn.
- Scale down chỉ diễn ra khi request đang xử lý hoàn tất hoặc được chuyển an toàn.

```mermaid
flowchart TD
    A[Request rate / queue depth tăng] --> B[HPA hoặc KEDA tăng desired replicas]
    B --> C[Scheduler tìm node có GPU phù hợp]
    C --> D{Còn GPU allocatable?}
    D -->|Có| E[Pod được schedule]
    D -->|Không| F[Pod Pending]
    F --> G[Cluster Autoscaler yêu cầu GPU node pool]
    G --> H[Node boot, driver và device plugin sẵn sàng]
    H --> C
    E --> I[Model warm-up và readiness]
    I --> J[Service đưa endpoint vào nhận traffic]
    J --> K[Theo dõi latency, GPU memory và queue]
```

Nếu node pool không thể mở rộng do quota hoặc thiếu capacity, autoscaler không thể tạo thiết bị. Hệ thống cần giới hạn queue, áp dụng admission control hoặc trả lỗi quá tải có kiểm soát. Việc tăng desired replicas trong HPA không phải bằng chứng rằng năng lực inference đã tăng.

## Nguyên tắc lựa chọn cuối cùng

Với ứng dụng stateless, thêm replica thường là cách tăng năng lực đơn giản nhất khi node và dependency còn capacity. Với ứng dụng stateful, cần hiểu ownership, replication, quorum, shard và quy trình thêm/bớt thành viên trước khi tự động thay đổi replica. Với workload dùng GPU, HugePages, RDMA hoặc thiết bị chuyên dụng, phải tính đến loại thiết bị, topology, device plugin, quota và thời gian cấp node.

Hãy scale theo nút thắt đo được, đặt giới hạn dựa trên khả năng của dependency và kiểm thử cả scale up lẫn scale down. StatefulSet, HPA và Cluster Autoscaler là các công cụ điều phối những phần khác nhau của hệ thống; chúng chỉ tạo ra kết quả tốt khi được kết hợp với cơ chế dữ liệu và phần cứng phù hợp. Mục tiêu không phải có nhiều Pod nhất, mà là tăng năng lực xử lý mà vẫn giữ dữ liệu nhất quán, latency trong ngưỡng và chi phí có thể kiểm soát.
