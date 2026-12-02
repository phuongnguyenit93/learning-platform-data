# Thiết lập health checks, resource requests và giới hạn tài nguyên

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của health service trong backend Backstage.
2. Phân biệt startup, readiness và liveness probes của Kubernetes.
3. Cấu hình probe dựa trên thời gian khởi động và hành vi thực tế của ứng dụng.
4. Phân biệt CPU/memory requests với limits và hiểu tác động của CPU throttling, OOM kill.
5. Ước lượng tài nguyên cho Backstage backend dựa trên số liệu tải và mức sử dụng.
6. Quản lý ephemeral storage cho workspace, task và log.
7. Kết hợp HPA, PodDisruptionBudget và rolling update để duy trì khả năng phục vụ.
8. Theo dõi health, CPU, memory, restart và lỗi plugin sau triển khai.
9. Chẩn đoán probe failure, OOMKilled, eviction và resource starvation.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata ownership, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Backend có thể nhận request UI, đồng bộ Catalog, chạy Scaffolder task, gọi CI/CD provider và phục vụ API cùng lúc. Health checks và resource limits cần bảo đảm portal tiếp tục phản hồi khi một plugin hoặc tác vụ nền gặp tải cao.

## 1. Vì sao health checks và resource limits cần đi cùng nhau?

Health checks cho orchestrator biết một instance có thể nhận traffic hay cần được khởi động lại. Resource requests và limits quyết định instance được đặt ở node nào, có thể sử dụng bao nhiêu CPU/memory và khi nào bị throttling hoặc OOM kill.

Nếu probe quá nhạy, một đợt CPU throttling ngắn có thể làm liveness timeout và Kubernetes restart container. Nếu memory limit quá thấp, process bị OOM kill trước khi probe có cơ hội báo lỗi. Nếu readiness quá dễ, pod có thể nhận traffic khi database hoặc plugin thiết yếu chưa sẵn sàng. Nếu readiness quá phụ thuộc hệ thống ngoài, một sự cố CI provider có thể làm toàn portal ngừng nhận traffic.

Cần thiết kế ba lớp cùng nhau:

- **Application health:** Backstage process và những dịch vụ cốt lõi có khả năng phục vụ.
- **Container health:** Kubernetes biết khi nào cần chờ, ngừng route traffic hoặc restart container.
- **Resource envelope:** CPU, memory và ephemeral storage đủ cho tải bình thường, burst hợp lý và startup.

Một health endpoint trả thành công không thay thế kiểm tra nghiệp vụ. Catalog, Scaffolder, TechDocs và CI integration vẫn cần smoke test riêng sau deployment.

## 2. Health service của Backstage

### 2.1. Root Health Service

Backstage new backend có Root Health Service cung cấp hai endpoint cơ bản:

| Endpoint | Mục đích | Cách dùng |
| --- | --- | --- |
| /.backstage/health/v1/liveness | Kiểm tra backend process còn sống | Kubernetes liveness probe |
| /.backstage/health/v1/readiness | Kiểm tra backend đã sẵn sàng phục vụ | Kubernetes readiness probe |

Các endpoint này được phục vụ bởi backend. Trong cấu hình Kubernetes, probe thường gọi trực tiếp container port qua Pod IP, không cần đi vòng qua public ingress.

Port trong ví dụ thường là 7007, nhưng phải khớp backend.listen.port và containerPort của deployment thực tế. Nếu ứng dụng được đặt sau reverse proxy với path prefix, cần phân biệt URL public của portal với path mà kubelet gọi trực tiếp vào container.

### 2.2. Liveness không phải dependency monitor

Liveness trả lời câu hỏi: process có còn hoạt động đủ để tiếp tục chạy không? Nó nên phát hiện tình trạng process không thể tự phục hồi, ví dụ event loop hoặc server bị kẹt theo cách health handler không thể phản hồi.

Không nên làm liveness thất bại chỉ vì:

- PostgreSQL đang bảo trì ngắn hạn.
- SCM provider hoặc CI provider tạm thời không truy cập được.
- Object storage bị chậm.
- Một scheduled task hoặc một plugin không thiết yếu đang lỗi.

Nếu liveness phụ thuộc mọi external service, một sự cố ngoài có thể tạo restart storm: nhiều pod cùng restart, kết nối database bị tạo lại đồng loạt và hệ thống càng khó phục hồi.

### 2.3. Readiness phản ánh khả năng nhận traffic

Readiness cho biết instance có nên nằm trong Service endpoints và nhận request mới hay không. Khi readiness thất bại, Kubernetes đánh dấu pod NotReady và ngừng route traffic tới pod đó; container không bị restart chỉ vì readiness failure.

Với Backstage, readiness cần phản ánh các thành phần cốt lõi mà request bình thường phụ thuộc. Nếu ứng dụng có custom readiness check cho database hoặc service nội bộ, chỉ thêm dependency thật sự thiết yếu và đặt timeout ngắn. Không biến readiness thành một bài kiểm tra đầy đủ mọi tích hợp.

Cần xác nhận semantics của Root Health Service trong Backstage release và các health indicator mà ứng dụng đăng ký. Không mặc định endpoint readiness tự kiểm tra tất cả plugin, provider hoặc database nếu chưa cấu hình điều đó.

## 3. Phân biệt startup, readiness và liveness probes

Kubernetes có ba loại probe với hành vi khác nhau:

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| startupProbe | Ứng dụng đã khởi động xong chưa? | Sau ngưỡng failure, container bị restart |
| readinessProbe | Pod có thể nhận traffic chưa? | Pod bị loại khỏi Service endpoints |
| livenessProbe | Container có cần restart không? | Container bị restart |

### 3.1. Startup probe

Startup probe dành cho ứng dụng khởi động chậm. Trong khi startup probe chưa thành công, Kubernetes chưa chạy readiness và liveness probes. Điều này ngăn liveness restart một ứng dụng đang cần thêm thời gian để load plugin, đọc config hoặc hoàn thành initialization.

Ví dụ startup probe có periodSeconds 10 và failureThreshold 30 cho phép tối đa khoảng 300 giây trước khi bị xem là startup failure. Chọn khoảng thời gian theo phân bố startup duration thực tế, không tăng vô hạn để che lỗi khởi động.

### 3.2. Readiness probe

Readiness có thể thất bại tạm thời khi backend đang warm up hoặc dependency thiết yếu không sẵn sàng. Pod sẽ không nhận traffic mới cho tới khi probe thành công trở lại.

Không đặt initialDelaySeconds quá dài nếu startupProbe đã đảm nhiệm giai đoạn khởi động. Startup probe thành công sẽ mở khóa readiness và liveness.

### 3.3. Liveness probe

Liveness nên có ngưỡng chịu được spike ngắn và CPU throttling. Một probe quá ngắn, ví dụ timeout một giây trong lúc Node.js event loop bận, có thể tạo restart dù process vẫn có thể tự phục hồi.

Liveness không nên kiểm tra mọi endpoint nghiệp vụ hoặc chạy query nặng. Handler health cần nhẹ, nhanh và không tạo thêm tải đáng kể khi backend đang quá tải.

### 3.4. Ví dụ cấu hình probes

Ví dụ dưới đây dùng Root Health Service của Backstage new backend. Các giá trị là điểm bắt đầu để thử trên staging:

```yaml
containers:
  - name: backstage
    image: registry.example.com/devops-backstage@sha256:REPLACE_WITH_DIGEST
    ports:
      - name: backend
        containerPort: 7007

    startupProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: backend
        scheme: HTTP
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 30

    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: backend
        scheme: HTTP
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 3
      successThreshold: 1

    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: backend
        scheme: HTTP
      periodSeconds: 20
      timeoutSeconds: 5
      failureThreshold: 3
```

Trong ví dụ:

- Startup probe cho phép tối đa khoảng năm phút để backend khởi động.
- Readiness có thể đánh dấu pod NotReady sau vài lần probe thất bại.
- Liveness cần ba lần thất bại liên tiếp trước khi restart.
- Probe gọi named port backend, tránh lặp số port ở nhiều nơi.

Kubernetes HTTP probe chạy từ kubelet tới Pod IP. Nếu backend chỉ bind localhost, kubelet có thể không truy cập được; backend cần listen trên interface phù hợp trong container. Nếu dùng HTTPS hoặc custom port, cấu hình scheme/port theo endpoint thật.

## 4. Chọn ngưỡng probe từ dữ liệu

### 4.1. Đo startup duration

Đo thời gian từ container start tới khi readiness thành công qua nhiều lần deploy:

- Startup bình thường khi cache nóng.
- Startup lạnh sau khi node thay thế.
- Startup khi database có latency cao.
- Startup khi plugin set đầy đủ và migration cần chạy.
- Startup trong lúc node CPU bị cạnh tranh.

Dùng p95/p99 startup duration để chọn startup probe budget và cộng thêm headroom có chủ đích. Nếu thời gian startup tăng đột biến, tìm nguyên nhân như plugin init chậm, migration, DNS, secret mount hoặc thiếu CPU.

### 4.2. Tính failure window

Với probe định kỳ, failure window gần đúng là:

periodSeconds × failureThreshold

Ví dụ periodSeconds 10 và failureThreshold 6 tương đương khoảng 60 giây, chưa tính timeout và lịch probe cụ thể. Đây là ước lượng để thiết kế; Kubernetes scheduling và thời gian phản hồi thực tế có thể làm thay đổi thời điểm phát hiện.

- Failure window quá ngắn: dễ restart hoặc remove pod vì spike tạm thời.
- Failure window quá dài: phát hiện lỗi chậm, traffic có thể chờ lâu.
- timeoutSeconds quá thấp: false negative khi CPU throttling hoặc event loop delay.
- periodSeconds quá thấp: probe tự tạo tải không cần thiết.

### 4.3. Không dùng probe thay monitoring

Probe là quyết định điều phối traffic và restart, không phải hệ thống cảnh báo đầy đủ. Theo dõi thêm latency, error rate, event loop delay, DB pool, queue/task backlog và external provider errors.

Nếu health endpoint trả 200 nhưng Catalog ingestion bị dừng, đó là lỗi nghiệp vụ hoặc plugin cần alert riêng, không nhất thiết phải restart backend.

## 5. CPU và memory requests/limits

### 5.1. Requests và limits khác nhau thế nào?

| Thuộc tính | Ý nghĩa | Tác động |
| --- | --- | --- |
| CPU request | Mức CPU dùng để scheduler tính khả năng đặt pod | Pod được xếp lịch dựa trên tổng requests của node |
| CPU limit | Mức CPU tối đa container được phép dùng | Có thể bị throttling khi vượt quota |
| Memory request | Mức memory scheduler dùng để đặt pod | Được dùng trong quyết định placement và một số hành vi eviction |
| Memory limit | Giới hạn memory cgroup | Vượt giới hạn có thể dẫn tới OOM kill |
| Ephemeral-storage request | Dung lượng local ephemeral dự kiến | Scheduler tính local storage capacity |
| Ephemeral-storage limit | Giới hạn local ephemeral storage | Container/pod có thể bị eviction khi vượt |

CPU là tài nguyên có thể bị throttle; memory là tài nguyên không thể throttle theo cách tương tự. Khi vượt memory limit, process có thể bị kernel OOM killer chấm dứt. Do đó, đặt memory limit sát mức sử dụng bình thường có thể làm container restart khi có burst hoặc heap tăng.

### 5.2. CPU request

CPU request nên phản ánh mức tiêu thụ thường xuyên của container trong điều kiện tải đại diện. Request quá thấp khiến scheduler xếp quá nhiều workload lên cùng node và HPA tính CPU utilization không phù hợp. Request quá cao làm giảm mật độ pod và có thể khiến rollout/HPA khó xếp lịch.

Theo dõi CPU usage qua cả giờ cao điểm và batch/scheduled tasks. Với Backstage, cần tính các hoạt động:

- HTTP request từ frontend.
- Catalog ingestion và refresh.
- Scaffolder task chạy song song.
- Search indexing.
- TechDocs metadata hoặc publish-related work nếu backend thực hiện.
- Scheduled tasks và plugin background work.

### 5.3. CPU limit và throttling

CPU limit giới hạn thời gian CPU container có thể sử dụng trong một chu kỳ quota. Khi hết quota, container bị throttle cho đến chu kỳ kế tiếp.

Hệ quả có thể là:

- Request latency tăng dù CPU usage trung bình chưa cao.
- Node.js event loop bị chậm.
- Health handler timeout.
- Catalog processing và Scaffolder task kéo dài.
- HPA phản ứng muộn nếu chỉ nhìn average utilization.

Một số nền tảng chọn đặt CPU request nhưng không đặt CPU limit chặt cho workload latency-sensitive, để tránh throttling trong burst ngắn. Quyết định này phụ thuộc chính sách cluster, quota và khả năng bảo vệ node. Nếu đặt CPU limit, hãy kiểm tra throttling dưới tải thực.

### 5.4. Memory request và limit

Memory request cần đủ cho working set thường xuyên và mức tải đại diện. Memory limit phải có headroom cho burst, garbage collection, buffer, native memory và startup peak.

Node.js process memory không chỉ là V8 old-space heap. RSS còn gồm young generation, code, native allocations, Buffer/external memory, shared libraries và các thành phần runtime. Vì vậy không đặt max-old-space-size bằng toàn bộ memory limit của container.

Ví dụ nếu container memory limit là 2 GiB, có thể thử heap cap thấp hơn đáng kể, chẳng hạn 1280 MiB, rồi đo RSS và GC dưới tải. Đây không phải con số khuyến nghị chung; phải điều chỉnh theo Node.js version, plugin, concurrency và profile thực tế.

Nếu heap cap quá thấp, process có thể báo JavaScript heap out of memory trước khi container chạm memory limit. Nếu heap cap quá cao, process có thể bị OOM kill khi cộng thêm native memory và buffer.

### 5.5. Ví dụ resource requests và limits

Ví dụ ban đầu cho một Backstage backend replica:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 1Gi
    ephemeral-storage: 1Gi
  limits:
    cpu: "2"
    memory: 2Gi
    ephemeral-storage: 3Gi
```

Các giá trị trên chỉ minh họa cách khai báo. Không sao chép thẳng vào production. Để chọn cấu hình:

1. Chạy load test với số entity, plugin và concurrent task đại diện.
2. Thu thập CPU usage, memory RSS, heap, GC, event loop delay và ephemeral storage.
3. Lấy baseline p50/p95/p99 theo thời gian và theo loại workload.
4. Chọn request phản ánh mức sử dụng bình thường có headroom.
5. Chọn limit dựa trên burst, node capacity và chính sách cluster.
6. Lặp lại test với HPA và rolling update để xác nhận pod mới vẫn schedule được.

## 6. Quản lý Node.js memory trong container

### 6.1. Heap không bằng container memory

Node.js V8 quản lý JavaScript heap riêng, trong khi container memory limit áp dụng cho toàn bộ memory cgroup. Đo tối thiểu:

- process.memoryUsage().rss
- process.memoryUsage().heapUsed
- process.memoryUsage().heapTotal
- process.memoryUsage().external
- Heap size limit của V8.
- GC duration/frequency nếu đã instrument.

RSS là số liệu quan trọng để so sánh với container memory limit. HeapUsed thấp không chứng minh container còn nhiều memory nếu external/buffer/native memory đang cao.

### 6.2. Đặt heap cap có headroom

Có thể truyền V8 heap cap qua NODE_OPTIONS:

```yaml
env:
  - name: NODE_OPTIONS
    value: --max-old-space-size=1280
```

Con số trong ví dụ tính theo MiB. Hãy để khoảng trống cho phần memory ngoài old-space, các thread, native libraries, buffers và memory tăng trong quá trình GC. Đo container RSS trước khi chốt.

Không tăng heap cap để che memory leak. Nếu heap tăng liên tục sau mỗi request hoặc task, cần kiểm tra object retention, cache không giới hạn, listener bị giữ lại hoặc task output lớn.

### 6.3. Tác động của concurrency

Một backend replica có thể nhận đồng thời nhiều request và Scaffolder tasks. Concurrency càng cao thì tổng số object, buffers, response payload và database result đang giữ càng lớn.

Khi memory tăng:

- Giới hạn số task đồng thời nếu action nặng.
- Phân trang query và xử lý theo batch.
- Không giữ toàn bộ archive hoặc file lớn trong memory.
- Dùng stream khi phù hợp.
- Đặt timeout và giới hạn response size.
- Xem xét tách worker cho workload nặng thay vì tăng limit vô hạn.

## 7. Ephemeral storage và workspace

### 7.1. Những gì tiêu thụ ephemeral storage?

Kubernetes local ephemeral storage thường bao gồm writable container layer, container logs và các volume như emptyDir. Backstage có thể tạo file tạm trong quá trình:

- Scaffolder task checkout repository và render skeleton.
- Custom action tải archive hoặc tạo file.
- TechDocs local build nếu cấu hình builder local.
- Plugin xử lý export hoặc artifact.
- Application logs được ghi ra filesystem thay vì stdout.

Một task nhiều file có thể làm storage tăng nhanh dù memory và CPU vẫn bình thường.

### 7.2. Giới hạn emptyDir và container storage

Ví dụ volume workspace có giới hạn:

```yaml
volumes:
  - name: task-workspace
    emptyDir:
      sizeLimit: 2Gi

containers:
  - name: backstage
    volumeMounts:
      - name: task-workspace
        mountPath: /tmp/backstage-workspaces
```

Đường dẫn mount cần khớp với workspace/task configuration của Scaffolder hoặc ứng dụng. Chỉ khai báo emptyDir không tự động chuyển workspace của Backstage sang volume này.

Nếu emptyDir dùng medium Memory, dữ liệu được lưu trong tmpfs và tính vào memory limit thay vì local ephemeral storage thông thường. Không dùng memory-backed emptyDir cho archive hoặc workspace lớn nếu chưa tính memory budget.

### 7.3. Cleanup và persistence

Workspace cho task thường là dữ liệu tạm. Cần:

- Cleanup workspace sau khi task kết thúc theo lifecycle của Scaffolder.
- Đặt retention cho task logs và serialized workspace nếu bật recovery.
- Giới hạn kích thước file, archive và số lượng file.
- Theo dõi ephemeral storage usage và eviction.
- Dùng object storage hoặc artifact repository cho dữ liệu cần lưu lâu dài.
- Không xem container filesystem là nơi lưu dữ liệu bền vững.

Backstage backend nên giữ trạng thái bền vững trong database hoặc storage provider phù hợp. Khi pod bị thay thế, dữ liệu cần thiết không được phụ thuộc vào writable layer của container.

## 8. QoS, scheduling và eviction

### 8.1. Kubernetes QoS classes

Kubernetes phân loại Pod theo CPU và memory requests/limits:

| QoS class | Điều kiện tổng quát | Hành vi |
| --- | --- | --- |
| Guaranteed | Mọi container có CPU và memory request bằng limit, đều được khai báo | Ưu tiên bảo vệ cao hơn khi node pressure |
| Burstable | Có request/limit nhưng không đáp ứng điều kiện Guaranteed | Phổ biến cho ứng dụng backend |
| BestEffort | Không khai báo CPU/memory request hoặc limit | Dễ bị ảnh hưởng khi node pressure |

QoS class không thay thế requests/limits; nó ảnh hưởng thứ tự ưu tiên trong một số tình huống eviction. Ephemeral-storage request/limit không quyết định QoS class CPU/memory.

### 8.2. Node pressure và eviction

Kubelet có thể evict pod khi node thiếu memory, disk hoặc inode. Pod có request/limit không hợp lý hoặc tiêu thụ vượt request trong tình huống pressure có thể bị chọn eviction theo QoS và mức vượt request.

Theo dõi:

- Node memory available và disk pressure.
- Pod/container working set và ephemeral storage.
- Evicted pod reason.
- Container restart reason như OOMKilled.
- Node allocatable so với tổng requests đã schedule.

Đừng chỉ nhìn limit của một container. Cần tính tổng requests và limits của mọi container/sidecar trong pod cùng node allocatable.

### 8.3. Placement và topology

Với hai hoặc nhiều replicas, cân nhắc topologySpreadConstraints hoặc podAntiAffinity để tránh tất cả replicas nằm trên một node. Điều này giảm rủi ro một node failure làm portal mất toàn bộ backend.

Đảm bảo cluster còn đủ capacity để schedule pod mới trong rolling update. Nếu replicas=2, maxSurge=1, scheduler cần tài nguyên cho pod mới trước khi pod cũ được thay thế.

## 9. HPA, PodDisruptionBudget và rolling update

### 9.1. Horizontal Pod Autoscaler

HPA điều chỉnh số replicas theo metric. Với CPU utilization target, CPU request là mẫu số để tính utilization. Nếu không khai báo CPU request, HPA không thể tính utilization cho container theo cách mong đợi.

Ví dụ:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: backstage
  namespace: backstage
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: backstage
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Ví dụ dùng CPU utilization 70%, min 2 và max 6 replicas để minh họa. Chọn target theo load test và latency objective. HPA cần Metrics Server hoặc resource metrics API hoạt động.

CPU utilization cao có thể do CPU request đặt quá thấp hoặc workload thực sự tăng. Kiểm tra cả CPU throttling và request latency trước khi chỉ tăng replicas.

### 9.2. Scale theo metric phù hợp

Backstage có thể bị giới hạn bởi CPU, memory, database connection pool hoặc external API rate limit. HPA theo CPU không giải quyết được mọi bottleneck.

Có thể xem xét custom/external metrics nếu hệ thống đã instrument, ví dụ request rate, queue depth hoặc Scaffolder task backlog. Cần tránh scale theo metric không ổn định hoặc tạo vòng lặp: thêm replicas làm mỗi pod chạy thêm scheduled task, khiến backlog hoặc API calls tăng.

Kiểm tra scheduler behavior của plugin và tác vụ nền trước khi scale nhiều replicas. Nếu workload không được thiết kế cho distributed execution, cần coordination hoặc worker architecture phù hợp.

### 9.3. PodDisruptionBudget

PDB giúp giới hạn số pod có thể bị gián đoạn bởi voluntary disruptions thông qua Eviction API, ví dụ node drain. PDB không thay thế Deployment rollingUpdate strategy và không ngăn mọi dạng node failure.

Ví dụ cho deployment có hai replicas:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: backstage
  namespace: backstage
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: backstage
```

Selector phải khớp labels của pod. Nếu PDB đặt quá chặt, thao tác drain có thể bị block; nếu đặt quá lỏng, có thể không bảo đảm mức availability mong muốn.

### 9.4. Rolling update và capacity

Ví dụ deployment:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
```

Với maxUnavailable=0, Deployment cố giữ đủ số pod mong muốn trong quá trình update. maxSurge=1 cho phép tạo thêm một pod mới tạm thời. Cluster phải có đủ CPU/memory request capacity cho pod mới; nếu không, rollout có thể đứng ở Pending.

Readiness probe quyết định khi nào pod mới được coi là Available. Probe sai có thể làm rollout dừng hoặc đưa traffic vào pod chưa thực sự sẵn sàng.

## 10. Graceful shutdown và drain traffic

Khi Deployment thay thế pod, Kubernetes gửi SIGTERM và chờ trong terminationGracePeriodSeconds trước khi kết thúc cưỡng bức. Backend cần có thời gian dừng nhận request mới, hoàn tất request đang chạy và đóng connection.

Ví dụ:

```yaml
spec:
  terminationGracePeriodSeconds: 60
```

Chọn thời gian dựa trên request duration, task execution model và shutdown behavior của backend. Scaffolder task dài không nhất thiết chạy xong trong thời gian grace period; task recovery và workspace provider cần được cấu hình đúng nếu muốn tiếp tục sau restart.

Lưu ý:

- Readiness cần chuyển sang NotReady khi instance không còn nhận traffic mới.
- Không để liveness restart process trong lúc graceful shutdown.
- Tránh preStop sleep dài không có lý do; nó tiêu thụ thời gian termination budget.
- Đảm bảo server đóng database connections và các resource khi process kết thúc.
- Kiểm tra behavior khi pod bị delete, node drain và rolling update trên staging.

## 11. Monitoring và alerting

### 11.1. Health và Kubernetes state

Theo dõi:

- Pod readiness và số replicas available.
- Container restart count và last termination reason.
- Deployment rollout progress và pod Pending.
- Probe failure theo loại startup/readiness/liveness.
- Node memory pressure, disk pressure và eviction.
- HPA desired/current replicas và metric availability.

### 11.2. CPU và memory

Các chỉ số cần xem cùng nhau:

| Chỉ số | Câu hỏi |
| --- | --- |
| CPU usage | Process đang dùng bao nhiêu CPU? |
| CPU throttling | Có bị quota giới hạn thường xuyên không? |
| Memory working set/RSS | Container thực tế chiếm bao nhiêu memory? |
| V8 heap used/limit | JavaScript heap có gần trần không? |
| GC duration/frequency | Garbage collection có làm latency tăng không? |
| Event loop delay | Node.js có bị block hoặc thiếu CPU không? |
| OOMKilled | Container có bị kernel kết thúc vì memory không? |

### 11.3. Ephemeral storage

Theo dõi container writable layer, logs, emptyDir và node filesystem. Alert khi usage tăng nhanh hoặc gần quota; kiểm tra task workspace cleanup, archive extraction và log retention.

### 11.4. Backstage application metrics

Kết hợp metrics Kubernetes với telemetry của Backstage:

- HTTP request rate, latency và error rate.
- Catalog entity processing duration và error count.
- Scaffolder task count, duration và failure.
- Database connection pool usage, query latency và acquire timeout.
- External provider latency, rate limit và error.

Tên metric phụ thuộc plugin, version và instrumentation. Xác minh metric thực tế trước khi tạo alert. Root Health endpoints cũng không thay thế dashboard/alert của các luồng nghiệp vụ.

### 11.5. Alert có ý nghĩa

Alert nên dựa trên ảnh hưởng và thời gian kéo dài:

- Không đủ replicas Ready trong một khoảng thời gian.
- Restart/OOM tăng liên tục.
- CPU throttling kéo dài đồng thời latency tăng.
- Memory working set tiến gần limit và tiếp tục tăng.
- Ephemeral storage gần quota hoặc node disk pressure.
- Catalog/Scaffolder critical flow error tăng.
- HPA không scale được do thiếu metrics hoặc thiếu node capacity.

Tránh alert chỉ vì một probe thất bại đơn lẻ. Kết hợp duration, số pod bị ảnh hưởng và user-facing error.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Startup probe thất bại | App init chậm, config/DB lỗi, thiếu CPU | Container logs, startup duration, DB, resource pressure |
| Readiness thất bại | Backend chưa sẵn sàng hoặc dependency thiết yếu lỗi | Root health response, readiness indicators, DB connectivity |
| Liveness restart liên tục | Probe quá nhạy, event loop bị block, process deadlock | Restart reason, probe timeout, event loop delay |
| OOMKilled | Memory limit thấp, heap/native memory tăng, concurrency cao | RSS, heap, external memory, cgroup limit |
| CPU throttling | CPU limit thấp hoặc node contention | Throttled periods, CPU usage, latency |
| Pod Pending | Node không đủ requests capacity, quota hoặc affinity | describe pod, scheduler events, node allocatable |
| Evicted | Node memory/disk/inode pressure hoặc ephemeral quota | Pod status reason, node conditions, filesystem usage |
| Rollout đứng | Pod mới không Ready hoặc không schedule được | Deployment conditions, probe, HPA, capacity |
| HPA không scale | CPU request thiếu, metrics server lỗi, target không phù hợp | HPA conditions, resource requests, metrics API |
| Scaffolder task fail khi restart | Workspace/task recovery chưa phù hợp | Task events, workspace provider, termination behavior |
| Docs build làm tăng disk | Builder/workspace không cleanup | emptyDir usage, workspace retention, CI artifact |

### 12.1. Lệnh chẩn đoán Kubernetes

```bash
kubectl -n backstage get pods -o wide
kubectl -n backstage describe pod <pod-name>
kubectl -n backstage logs <pod-name> -c backstage --previous
kubectl -n backstage get events --sort-by=.lastTimestamp
kubectl -n backstage top pods
kubectl -n backstage top nodes
kubectl -n backstage describe hpa backstage
kubectl -n backstage describe pdb backstage
```

Lệnh top cần Metrics Server/resource metrics API. Logs --previous chỉ có dữ liệu nếu container đã restart và runtime còn giữ log trước đó.

### 12.2. Phân biệt OOM và heap exhaustion

- JavaScript heap out of memory: V8 đạt heap limit và process thường tự kết thúc với thông báo heap.
- OOMKilled: kernel/container runtime kết thúc process vì memory cgroup limit.
- Evicted: kubelet loại pod do node pressure hoặc ephemeral storage policy.

Ba trường hợp có cách xử lý khác nhau. Tăng container memory limit không giải quyết leak; tăng V8 heap có thể làm OOMKilled nặng hơn nếu không có headroom.

## 13. Quy trình triển khai và hiệu chỉnh

1. Xác nhận Backstage release dùng Root Health Service và endpoint đúng.
2. Đo startup duration, CPU, RSS, V8 heap, event loop delay và ephemeral storage.
3. Cấu hình startup/readiness/liveness với timeout và failure window có chủ đích.
4. Khai báo CPU/memory/ephemeral-storage requests.
5. Chọn limits theo cluster policy và burst profile.
6. Nếu dùng NODE_OPTIONS, đặt heap cap thấp hơn container memory limit với headroom.
7. Cấu hình workspace volume và cleanup nếu Scaffolder/TechDocs cần local storage.
8. Xác nhận resource requests có thể schedule trong rolling update.
9. Cấu hình HPA nếu workload cần scale ngang và có metrics phù hợp.
10. Cấu hình PDB theo mức availability cần bảo vệ khi voluntary disruption.
11. Chạy load test và rolling update trên staging.
12. Theo dõi probe failures, throttling, OOM, eviction và business metrics.
13. Điều chỉnh một biến mỗi lần để hiểu tác động.
14. Lưu baseline, manifest và release evidence trước khi promote.

### Checklist trước production

- [ ] Probe dùng đúng Root Health endpoint của Backstage release.
- [ ] Startup probe đủ thời gian cho startup p95/p99 có headroom.
- [ ] Readiness phản ánh khả năng nhận traffic và không phụ thuộc mọi external provider.
- [ ] Liveness nhẹ, nhanh và không restart chỉ vì dependency tạm thời lỗi.
- [ ] Probe timeout/failure window chịu được spike ngắn.
- [ ] CPU/memory requests dựa trên workload measurement.
- [ ] CPU limit được kiểm tra về throttling.
- [ ] Memory limit có headroom cho RSS ngoài V8 heap.
- [ ] NODE_OPTIONS không đặt old-space bằng toàn bộ container memory.
- [ ] Ephemeral storage đủ cho task workspace và log, có cleanup.
- [ ] HPA có CPU requests và metrics API hoạt động nếu được bật.
- [ ] PDB selector khớp pod labels và không block drain ngoài ý muốn.
- [ ] Rolling update có đủ capacity cho maxSurge.
- [ ] Graceful shutdown và termination grace period đã được kiểm tra.
- [ ] Có dashboard/alert cho readiness, restart, OOM, throttling và disk pressure.

## 14. Bài thực hành: health và resources cho DEVOPS_BACKSTAGE

**Bối cảnh:** DEVOPS_BACKSTAGE chạy hai backend replicas trong Kubernetes. Portal có Catalog ingestion định kỳ, Scaffolder tasks tạo repository và CI status integration. Trong giờ cao điểm, pod có lúc CPU throttling, một số request chậm và Scaffolder workspace dùng nhiều disk.

### Nhiệm vụ

1. Xác nhận Root Health Service được đăng ký trong backend và truy cập được hai endpoint readiness/liveness.
2. Đo startup duration qua ít nhất vài lần restart trên staging.
3. Cấu hình startup probe có budget theo p95/p99 startup.
4. Cấu hình readiness và liveness riêng, tránh health check gọi CI provider.
5. Chạy load test với Catalog refresh và Scaffolder tasks đồng thời.
6. Thu thập CPU usage, throttling, RSS, heap, GC và event loop delay.
7. Chọn CPU/memory requests và limits từ kết quả đo.
8. Thử heap cap thấp hơn memory limit và quan sát RSS/GC.
9. Đo ephemeral storage trong lúc template checkout và xử lý archive.
10. Cấu hình emptyDir sizeLimit và xác nhận workspace cleanup.
11. Bật HPA với CPU target phù hợp; xác nhận pod mới schedule được.
12. Cấu hình PDB và thử node drain trong staging.
13. Thực hiện rolling update trong khi có traffic và task đang chạy.
14. Xác nhận readiness loại pod cũ khỏi traffic và graceful shutdown không làm mất dữ liệu cần recovery.
15. Ghi lại probe failure, OOM/throttling và các thay đổi đã thực hiện.

Mẫu ghi chép:

```markdown
# DEVOPS_BACKSTAGE Health and Resource Review

## Runtime
- Backstage version:
- Node.js version:
- Backend port:
- Replicas:
- Container image digest:

## Health probes
- Readiness endpoint:
- Liveness endpoint:
- Startup probe budget:
- Startup p95/p99:
- Readiness period/timeout/failure threshold:
- Liveness period/timeout/failure threshold:
- External dependencies included in readiness:

## Resources
- CPU request/limit:
- CPU usage p95:
- CPU throttling:
- Memory request/limit:
- RSS p95/peak:
- V8 heap used/limit:
- GC duration:
- Event loop delay:
- Ephemeral storage request/limit:
- Workspace peak usage:

## Scaling and availability
- HPA min/max:
- HPA target:
- Metrics API:
- PDB:
- Rolling update maxSurge/maxUnavailable:
- Termination grace period:
- Node capacity headroom:

## Validation
- Startup test:
- Readiness removal test:
- Liveness restart test:
- Load test:
- OOM/throttling observation:
- Workspace cleanup:
- HPA scale test:
- Node drain:
- Rolling update with active traffic:

## Decision
- Resource changes:
- Probe changes:
- Known constraints:
- Alerts:
- Rollback plan:
- Owner:
```

### Tiêu chí tự đánh giá

- Phân biệt chính xác startup, readiness và liveness.
- Chọn probe path đúng với Backstage Root Health Service.
- Hiểu vì sao liveness không nên phụ thuộc mọi external provider.
- Giải thích được CPU throttling và memory OOM kill.
- Định cỡ Node.js heap với headroom ngoài V8 heap.
- Tính được requests cần thiết khi rolling update và HPA scale.
- Kiểm soát ephemeral storage cho Scaffolder/TechDocs workspace.
- Hiểu QoS, eviction, PDB và graceful shutdown.
- Có baseline, monitoring và kết quả staging load test.

## 15. Kết nối với các năng lực DEVOPS_BACKSTAGE

Health và resource management ảnh hưởng trực tiếp đến các năng lực developer portal:

- **Software Catalog:** ingestion và entity processing cần CPU, database connection và thời gian nền phù hợp.
- **Software Templates:** task checkout, render, archive và custom actions cần ephemeral storage, concurrency và cleanup.
- **TechDocs:** build/publish workload có thể dùng CPU, memory và disk lớn; nên tách CI builder khi phù hợp.
- **CI/CD integrations:** polling/webhook và provider latency cần được quan sát riêng, không biến mọi lỗi provider thành liveness failure.
- **Authentication và Permission:** auth callback, token validation và policy checks cần backend sẵn sàng và latency ổn định.
- **Plugin ecosystem:** plugin init và background work ảnh hưởng startup time, heap và CPU.
- **Platform operations:** probes, requests/limits, HPA, PDB, monitoring và graceful shutdown tạo nền tảng vận hành ổn định.

Cấu hình tốt phải dựa trên hành vi quan sát được của portal. Probe quyết định khi nào pod nhận traffic hoặc restart; requests/limits quyết định pod được schedule và bị giới hạn ra sao. Cả hai cần được kiểm tra cùng tải thực, rolling update và các luồng tự phục vụ trọng yếu.

## Tài liệu tham khảo

Tài liệu chính thức:

- [Backstage Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): readiness và liveness endpoints.
- [Deploying Backstage with Kubernetes](https://backstage.io/docs/deployment/k8s/): Kubernetes deployment và cấu hình container.
- [Backstage Monitoring](https://backstage.io/docs/golden-path/deployment/monitoring/): OpenTelemetry, logs, metrics và health.
- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): semantics, thresholds và probe behavior.
- [Kubernetes Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests, limits và ephemeral storage.
- [Kubernetes Pod Quality of Service](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): Guaranteed, Burstable và BestEffort.
- [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): HPA và resource utilization.
- [Kubernetes Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): voluntary disruptions và minAvailable/maxUnavailable.
- [Node.js CLI Options](https://nodejs.org/api/cli.html): NODE_OPTIONS và max-old-space-size.
