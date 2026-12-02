# Node pool, loại instance và phân bố node qua availability zone

## 1. Bài toán và mục tiêu học tập

Một ứng dụng Spring Boot đóng gói thành container có thể chạy tốt trên một ECS, nhưng khi lượng truy cập tăng, một node duy nhất sẽ trở thành điểm lỗi chung cho mọi Pod. Nếu triển khai Kubernetes mà toàn bộ worker node lại nằm ở cùng một **Availability Zone (AZ)**, lỗi của zone đó vẫn có thể khiến dịch vụ ngừng hoạt động, dù Deployment khai báo ba hay mười replica.

**Container Service for Kubernetes (ACK)** của Alibaba Cloud tổ chức các worker node thành **node pool** để cấu hình và quản trị theo nhóm: chọn loại ECS, phương thức thanh toán, image hệ điều hành, vSwitch/AZ, nhãn, taint, khả năng tự động mở rộng và quy trình vận hành. Quyết định chọn node pool ảnh hưởng trực tiếp đến **khả năng đặt Pod, năng lực CPU/RAM, địa chỉ IP, hiệu năng, chi phí và khả năng chịu lỗi**.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thực hành xây dựng ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và sự kiện, với trọng tâm an toàn, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Nền tảng container ACK** này tập trung vào **Node pool, loại instance và phân bố node qua availability zone**, tức thiết kế, quản trị và kiểm chứng lớp worker compute của ACK.

Sau bài học, người học có thể:

- Phân biệt **ACK managed control plane**, worker **ECS node**, **node pool**, Pod, Deployment và vSwitch/AZ.
- Thiết kế node pool theo loại workload, **ECS instance family**, CPU architecture, GPU, lưu trữ và yêu cầu mạng.
- Chọn một hay nhiều node pool, **multi-instance-type**, node labels/taints và cơ chế auto scaling.
- Phân biệt **phân bố node qua AZ** với **phân bố Pod qua AZ** bằng `topologySpreadConstraints` và anti-affinity.
- Lập kế hoạch node/pod capacity theo **requests, allocatable, DaemonSet overhead, max Pods, ENI/IP** và quota.
- Thử scale-out, AZ failure, drain/upgrade, quan sát và tối ưu chi phí.

> **Phạm vi:** Ví dụ dùng ACK managed cluster chạy worker ECS. Tùy loại ACK (managed, dedicated, Auto Mode, Edge), region, Kubernetes version và add-on, tên option và cơ chế quản trị có thể khác nhau. Kiểm tra tài liệu của **đúng cluster type** trước production; những tài nguyên minh họa không phải cấu hình đang tồn tại.

## 2. Kiến trúc: control plane, worker node và node pool

Trong Kubernetes, **control plane** nhận desired state, lập lịch và điều phối cluster, còn **worker node** cung cấp CPU, RAM, network và runtime để chạy Pod. Ở ACK managed cluster, Alibaba Cloud quản lý phần control plane theo dịch vụ; khách hàng vẫn chịu trách nhiệm thiết kế lớp worker, cấu hình ứng dụng, quyền truy cập, dữ liệu và khả năng sẵn sàng của workload.

```mermaid
flowchart TB
    USER["GitOps / kubectl / CI-CD"]
    CONTROL["ACK managed control plane<br/>API Server, scheduler, controllers"]
    subgraph VPC["VPC trong một region"]
      subgraph ZA["Availability Zone A"]
        AS["vSwitch A"]
        A1["ECS worker A1"]
        A2["ECS worker A2"]
      end
      subgraph ZB["Availability Zone B"]
        BS["vSwitch B"]
        B1["ECS worker B1"]
      end
      subgraph ZC["Availability Zone C"]
        CS["vSwitch C"]
        C1["ECS worker C1"]
      end
    end
    POOL["Node pool: cấu hình & chính sách scale"]
    PODS["Workload Pods: order-api"]
    USER --> CONTROL
    CONTROL --> POOL
    POOL --> A1
    POOL --> A2
    POOL --> B1
    POOL --> C1
    AS --> A1
    AS --> A2
    BS --> B1
    CS --> C1
    CONTROL -. "Scheduling" .-> PODS
    PODS -. "Chạy trên những node đủ điều kiện" .-> A1
    PODS -.-> B1
    PODS -.-> C1
```

### 2.1. Những khái niệm không thể thay thế nhau

| Khái niệm | Là gì? | Quyết định cái gì? |
|---|---|---|
**ACK cluster** | Ranh giới quản trị Kubernetes và hạ tầng liên quan | API server, network plugin, phiên bản K8s, policy cluster |
**Node pool** | Nhóm node có chung cấu hình quản trị / mẫu tạo node | Instance types, vSwitches, image, billing, scale, labels, taints |
**ECS worker node** | Máy ảo thực tế được đăng ký với Kubernetes | Tài nguyên `Allocatable` để chạy Pod |
**Availability Zone** | Miền hạ tầng độc lập trong một region | Vị trí vật lý logic và khả năng cô lập lỗi ở mức zone |
**vSwitch** | Subnet VPC gắn **một AZ** | IP của ECS/ENI và vùng đặt node |
**Pod** | Đơn vị chạy một hoặc nhiều container | Chiếm requests/limits và tài nguyên network/storage |
**Deployment/StatefulSet** | Controller duy trì desired number/identity của Pod | Replica, update, self-healing ứng dụng |
**Service/Ingress/ALB** | Cách dịch vụ được khám phá hoặc nhận traffic | Định tuyến tới Pod còn sẵn sàng |

**Node pool không phải Deployment**, còn nhiều node không đồng nghĩa nhiều replica. Một Deployment khai báo ba replica có thể bị scheduler đặt cả ba Pod trên một node nếu không có topology constraints hoặc các điều kiện khác. Và ba worker node nằm ở ba AZ vẫn không có ích cho HA nếu tất cả Pod nghiệp vụ bị ràng buộc vào zone A.

### 2.2. Node pool là template cho node mới

Theo tài liệu ACK, node pool chứa cấu hình như instance family/type, billing, zone qua vSwitch, image, labels, taints, disk, network và scaling policy. Khi thêm node, ACK tạo ECS theo template rồi join cluster. **Sửa node pool chủ yếu tác động tới node tạo sau đó**, không tự thay đổi toàn bộ ECS đang chạy. Một số tính năng có thao tác đồng bộ tags/labels/taints lên node hiện hữu; đổi loại ECS, OS/disk thường cần chiến lược thay node hoặc nâng cấp riêng.

Điều này quan trọng khi migration: sửa cấu hình node pool từ CPU architecture cũ sang mới **không tự di chuyển Pod hoặc đổi architecture của các máy hiện có**.

## 3. Những kiểu quản lý node pool và khi nào sử dụng

ACK hỗ trợ quản trị node pool theo tính năng và cluster type; không nên đánh đồng tất cả tên gọi.

| Phương án | Điểm chính | Khi nên chọn | Điều cần kiểm tra |
|---|---|---|---|
**Node pool thường** | Team vận hành chủ động cấu hình/điều chỉnh node | Có quy trình quản trị ECS riêng | Tự lên lịch cập nhật, repair, capacity |
**Managed node pool** | ACK hỗ trợ các tác vụ O&M tự động như upgrade/repair theo tùy chọn | Muốn giảm công việc bảo trì node | Lịch bảo trì, disruption, quyền, compatibility |
**Auto Mode/intelligent-managed node pool** | Tự động hóa nhiều hơn việc chọn instance, vận hành và elasticity | Workload phù hợp mô hình quản lý của dịch vụ | Giới hạn OS, billing, image, network và các tính năng hỗ trợ |
**Node pool chuyên GPU/Spot/system** | Tách tài nguyên theo nhiệm vụ | Batch, ML, workload chi phí cao hoặc system add-ons | Taint/toleration, CPU/GPU separation, spot eviction |

**Auto scaling** và **managed node pool** là **hai chiều khác nhau**: một pool có thể được quản trị node tự động nhưng không nhất thiết scale theo Pod; ngược lại, pool dùng auto scaling cần cấu hình min/max, chọn loại ECS/AZ và chấp nhận tác động khi scale-in.

Trong **ACK Auto Mode cluster**, hệ thống có thể cung cấp **system node pool** chuyên chạy thành phần cluster, dùng label/taint để cô lập khỏi business workload. Đừng tự áp tên node pool hệ thống, default taint hoặc quyền truy cập của Auto Mode sang mọi ACK managed cluster thường; kiểm tra loại cluster thật.

## 4. Chọn ECS instance type theo workload

Chọn loại worker không chỉ dựa trên `vCPU`. Cần xem memory ratio, CPU architecture, performance baseline, ENI/private IP quota, storage IOPS, disk, network bandwidth, GPU và khả dụng ở AZ tương ứng.

| Nhóm workload | Đặc tính | Loại ECS nên khảo sát | Điểm kiểm tra |
|---|---|---|---|
Spring Boot REST/API hỗn hợp | CPU + RAM tương đối cân bằng | General-purpose family (ví dụ `g` series được region hỗ trợ) | JVM heap, CPU requests, GC, network |
Xử lý event, compile hoặc encoding | CPU cao, parallelism lớn | Compute-optimized (ví dụ `c` series) | vCPU, sustained CPU, CPU architecture |
In-memory cache, search index | RAM lớn trên mỗi vCPU | Memory-optimized (ví dụ `r` series) | Memory allocatable, OOM, eviction |
AI inference/training | GPU/VRAM/driver CUDA phù hợp | GPU instance family riêng | GPU device plugin, image, quota, GPU taint |
Log/scratch có I/O đặc thù | Storage bandwidth/IOPS hoặc local disk | Family phù hợp I/O hay local storage | Disk lifecycle, mất dữ liệu khi release |
Batch không quan trọng thời gian | Có thể retry/interrupt | Spot/preemptible compute node pool | Checkpoint, eviction, fallback on-demand |
Đa kiến trúc | ARM/AMD64 workload | Pool riêng theo `kubernetes.io/arch` | Image multi-arch, native libraries, toolchain |

**Không trộn GPU và non-GPU instance types trong cùng pool** khi tạo node cho GPU workloads; tài liệu ACK khuyến nghị tách, vì scheduler và autoscaler có thể đánh giá sai tài nguyên/cost và GPU quota. Tách pool theo architecture hoặc workload cũng giúp tránh lỗi image `exec format error` và quản lý dependencies của driver.

### 4.1. Một instance type duy nhất hay nhiều lựa chọn?

- **Một instance type cố định:** dễ dự báo số lượng CPU/RAM, thuận tiện tuning, nhưng scale-out có thể thất bại nếu zone hết hàng.
- **Nhiều instance types tương đương:** tăng khả năng mua được máy khi một type/zone thiếu stock; đo và tính resource requests theo loại yếu nhất trong tập.
- **Chọn bằng instance attributes** (số vCPU, RAM, family...): ở nơi tính năng được hỗ trợ, ACK chọn các loại đáp ứng tiêu chí; tài liệu năm 2026 ghi một số chế độ được phát hành từng giai đoạn, phải xác minh account/ticket.

Một pool có thể chọn nhiều ECS types **cùng kiến trúc OS phù hợp**. Đừng đưa một ECS 2 vCPU/4 GiB và một ECS 16 vCPU/64 GiB vào cùng danh sách rồi giả định mỗi node đủ cho cùng một Pod 12 GiB. Một Pod lớn sẽ chỉ được schedule lên loại thỏa requests, dẫn đến autoscaler phải chọn đúng pool/type hoặc Pod tiếp tục Pending.

### 4.2. Quyết định hệ điều hành, disk và image

- Kiểm tra image được ACK hỗ trợ: Alibaba Cloud Linux, ContainerOS hoặc distro tương thích theo cluster type.
- Node cần system disk cho OS/container runtime và có thể data disk để lưu image layers, logs, kubelet temporary data.
- Docker/containerd image cache, `emptyDir`, log và layer chiếm **ephemeral storage**; ECS có CPU/RAM đủ vẫn có thể bị **DiskPressure** khi disk cạn.
- Không lưu dữ liệu nghiệp vụ bền vững chỉ trên `hostPath` hoặc disk tạm của node nếu workload phải chịu scale-in/upgrade. Chọn PVC/EBS CSI, NAS, OSS hoặc database phù hợp.
- Image không tương thích CPU architecture và driver GPU là nguyên nhân thường gặp của node join hoặc Pod startup failure.

## 5. Sizing node: nhìn `Allocatable`, không nhìn mỗi vCPU/RAM danh định

Một ECS worker chạy kubelet, network agent, container runtime, system daemons và DaemonSet (monitoring/security/CNI). Vì vậy **Kubernetes node Allocatable** thường nhỏ hơn vCPU/RAM danh định.

```text
Capacity:       tài nguyên vật lý/ảo ECS quảng cáo
Reserved:       phần dành cho hệ điều hành + kubelet + system agents
Allocatable:    phần Kubernetes có thể xét cho các Pod
Requests:       CPU/RAM mà scheduler dùng để xếp Pod
Actual usage:   mức dùng thực tế theo metrics

Điều kiện sơ bộ để schedule Pod:
  sum(pod resource requests)
  <= node allocatable - requests của Pod đã được đặt
```

Trong thực tế, còn phải xét `maxPods`, nodeSelector/affinity/taints, host ports, volumes, topology, available Pod IP và quota. **CPU/Memory limits không phải thứ scheduler dùng để bảo đảm chỗ ngay từ đầu**; scheduler dựa chủ yếu trên **requests**, còn limits kiểm soát tiêu thụ ở runtime.

### 5.1. Ví dụ capacity planning cho order-api

Giả định **không phải thông số ECS thật**:

```text
Một worker:
  Capacity:      4 vCPU, 16 GiB RAM
  Allocatable:   3,6 vCPU, 14 GiB RAM
  DaemonSets:    0,3 vCPU request, 1 GiB RAM request

Tài nguyên còn cho business Pods:
  CPU:           3,3 vCPU
  Memory:       13 GiB

Mỗi Pod Spring Boot:
  request.cpu:   500m
  request.mem:   1 GiB

Trần theo CPU: floor(3.300m / 500m) = 6 Pods
Trần theo RAM: floor(13 / 1)         = 13 Pods

Số có thể đặt tối đa theo hai chiều này ≈ 6 Pods/node,
TRƯỚC KHI xét IP, maxPods, storage và phân bố theo AZ.
```

Với 12 replica, lý thuyết cần tối thiểu 2 node theo phép chia CPU, nhưng **đó chưa phải thiết kế HA**: nếu một node lỗi thì phải còn sức chứa để đưa Pod về những node khác. Nên có **headroom**, nhiều node/AZ và kiểm thử failover, thay vì đặt `request` cực thấp để scheduler nhồi tất cả lên một máy.

### 5.2. Sizing Java container đúng cách

- Tính **JVM heap + metaspace + direct memory + thread stacks + agent** khi đặt memory request/limit; tránh chỉ nhìn `-Xmx`.
- CPU request quá thấp có thể gây latency/GC scheduling dưới tải; CPU limit quá chặt có thể gây throttling.
- Đặt probe readiness/liveness/startup theo thời gian warm-up; Java app khởi động chậm dễ bị restart liên tục nếu probe quá gắt.
- HPA tính theo CPU utilization dựa trên **requests**, nên thiếu requests hoặc không có metrics có thể làm chính sách không hoạt động như mong muốn.
- Giữ headroom cho rolling upgrade, node drain, node repair và AZ outage theo mức độ quan trọng của dịch vụ.

## 6. Thiết kế VPC và vSwitch theo AZ

Một **vSwitch thuộc duy nhất một AZ**. ACK node pool chọn một hoặc nhiều vSwitch đã tồn tại trong VPC cluster; những ECS tạo mới sẽ nằm ở AZ tương ứng với vSwitch được scaling policy chọn. Với HA, tài liệu ACK khuyến nghị chọn vSwitch từ **ít nhất hai AZ**, và hướng dẫn Terway network khuyến nghị cân nhắc **ba AZ** khi region hỗ trợ.

```mermaid
flowchart TB
    REGION["Region của ACK cluster"]
    VPC["VPC: 10.40.0.0/16 (minh họa)"]
    A["AZ A<br/>Node vSwitch: 10.40.1.0/24"]
    B["AZ B<br/>Node vSwitch: 10.40.2.0/24"]
    C["AZ C<br/>Node vSwitch: 10.40.3.0/24"]
    PA["Pod vSwitch A nếu dùng Terway"]
    PB["Pod vSwitch B nếu dùng Terway"]
    PC["Pod vSwitch C nếu dùng Terway"]
    NP["ACK multi-AZ node pool"]
    REGION --> VPC
    VPC --> A
    VPC --> B
    VPC --> C
    A --> NP
    B --> NP
    C --> NP
    A --- PA
    B --- PB
    C --- PC
```

**Giả định CIDR trong sơ đồ chỉ để minh họa.** Các pod vSwitch phải được cấp dải hợp lệ, đủ địa chỉ, ở cùng AZ với node tương ứng khi dùng Terway, đồng thời tránh trùng với những mạng khác theo quy tắc plugin. Service CIDR phải không chồng lấn với các dải không được phép.

### 6.1. Node IP và Pod IP có thể dùng nguồn khác nhau

ACK thường dùng **Terway** hoặc **Flannel** làm CNI, với phương thức cấp Pod IP khác nhau:

| Network mode | Pod IP được cấp như thế nào? | Điều giới hạn |
|---|---|---|
**Terway shared ENI** | Pod dùng IP trên ENI của node, có thể dùng Pod vSwitch riêng | ENI quota, private IP/ENI, vSwitch free IP |
**Terway exclusive ENI** | Pod dùng ENI chuyên dụng, tùy cấu hình hỗ trợ | ENI quota, Pod density thường thấp hơn |
**Terway IP prefix mode** | Cấp IP theo block prefix cho ENI nếu tính năng hỗ trợ | Cần cấu hình node pool/cluster, IP contiguous và phiên bản phù hợp |
**Flannel** | Pod CIDR / overlay networking theo cấu hình cluster | CIDR, maxPods và phạm vi plugin |

Ở **Terway shared ENI truyền thống**, tài liệu đưa công thức tổng quát:

```text
Max pod IP-related count/node
  ≈ (max ENIs của ECS instance type - 1)
     × số private IP trên mỗi ENI
```

Đây là công thức **theo mode tương ứng**, không áp nguyên xi cho exclusive ENI, IP prefix mode, IPv6 hay mọi version. Khi CNI hết IP, Pod có thể mắc ở `ContainerCreating` dù CPU/RAM còn rất nhiều. Khi kubelet đạt `maxPods`, Pod có thể Pending dù ENI/IP còn dư. Do đó phải theo dõi cả **ECS instance family ENI quota**, **Pod vSwitch available IP** và **node Allocatable**.

### 6.2. Kiểm tra subnet trước khi chọn instance type

Một node pool có instance đủ lớn nhưng vSwitch chỉ còn vài IP có thể scale-out thất bại. Khi triển khai ba AZ, mỗi AZ cần đủ:

- IP cho node ECS, ENI, Pod và hạ tầng khác dùng chung vSwitch.
- Quota ECS instances, vCPU, ENI, private IP, EIP/NAT nếu liên quan.
- Route/security group/NAT và truy cập tới ACR/OSS/ACK endpoints theo kiến trúc.
- Capacity thực tế của instance type tại AZ đó; dự phòng vài loại tương đương giúp giảm thiếu stock.

Đối với Terway, **Pod vSwitch phải cùng AZ với node**; thêm vSwitch ở AZ khác không tự giải quyết thiếu IP của node trong AZ đang gặp vấn đề.

## 7. Ba scaling policy và hệ quả phân bố node qua zone

Khi tạo node pool, các chính sách được tài liệu ACK mô tả gồm:

| Scaling policy | Cách chọn AZ/instance | Điểm mạnh | Đánh đổi |
|---|---|---|---|
**Priority-based** | Ưu tiên vSwitch/AZ theo thứ tự, chuyển sang AZ khác khi ưu tiên cao không cấp được máy | Phục vụ placement có chủ đích, khu vực gần dependency | Có thể dồn node vào một AZ, không tự cân bằng HA |
**Cost Optimization** | Ưu tiên type có giá vCPU thấp; với Spot, ưu tiên Spot và có cơ chế dùng on-demand bổ sung nếu bật | Tiết kiệm chi phí khi workload chịu biến động | Có thể lệch AZ, chịu spot reclaim và thay đổi giá |
**Distribution Balancing** | Phân bố ECS nodes tương đối đều giữa các AZ đã cấu hình | Tốt cho chống lỗi một AZ | Vẫn phụ thuộc stock/quota và phải rebalance khi lệch |

Một node pool có **vSwitch ở ba AZ nhưng dùng Priority-based** không bảo đảm ba AZ đều có node. Để tối ưu HA ở mức node, chọn **Distribution Balancing** hoặc thiết kế **pool riêng theo từng AZ** với desired/minimum node có chủ đích. Tuy vậy, **cân bằng node không tự bảo đảm cân bằng Pod**; cần phối hợp Kubernetes scheduling constraints.

### 7.1. Một multi-AZ pool hay một pool cho mỗi zone?

**Một multi-AZ pool:** dễ quản trị, ít template hơn, có thể dùng Distribution Balancing để san node. Phù hợp general-purpose stateless workload và chính sách tương đồng giữa các zone.

**Một pool cho mỗi AZ:** kiểm soát rõ số node/instance family, min capacity và quota theo zone; hữu ích khi cần đảm bảo dung lượng tối thiểu riêng từng AZ, khi PVC zonal, cấu hình network khác nhau hoặc autoscaling cần zone-aware. Đổi lại có thêm pool, số lượng cảnh báo và quy trình vận hành.

**Nhiều pool theo workload** là một trục khác với theo AZ: có thể có pool system, API on-demand, batch Spot và GPU tách biệt; mỗi pool tự cấu hình multi-AZ hoặc một zone tùy khả năng.

### 7.2. Dự phòng nguồn cung ECS

Khi chọn `Instance Type`, ưu tiên nhiều loại có cùng mục tiêu vCPU/RAM và cùng CPU architecture ở các AZ. Nếu một loại hết stock, pool có thể thử loại còn lại theo chính sách. Đánh giá **elasticity strength** và quota hiện tại trong ACK console; không dựa vào điều kiện đã đúng từ nhiều tháng trước.

### 7.3. Deployment set: bổ sung miền lỗi nhỏ hơn AZ

Một AZ có nhiều host vật lý; vài ECS trong cùng zone có thể cùng chịu lỗi host. **ECS deployment set** giúp phân tán instance qua các host khác nhau khi feature được hỗ trợ. Trong ACK, hỗ trợ này có giới hạn loại cluster và điều kiện cấu hình; một số trường hợp chỉ cấu hình được khi **tạo node pool**, không thể bật sau đó cho pool cũ. Deployment set không thay thế HA multi-AZ, mà bổ sung tránh phụ thuộc cùng host trong một zone.

## 8. Phân bố node khác với phân bố Pod

ACK scaling policy là quyết định **ECS mới sẽ được tạo ở AZ nào**, còn Kubernetes scheduler quyết định **Pod nào được đặt trên node nào**. Thiết kế thực sự chịu lỗi phải kiểm soát **cả hai lớp**.

```mermaid
flowchart LR
    NP["ACK node pool"]
    POLICY["Distribution Balancing"]
    NA["AZ A: ECS A"]
    NB["AZ B: ECS B"]
    NC["AZ C: ECS C"]
    DEP["Deployment 3 replicas"]
    SCHED["Kubernetes scheduler<br/>topology spread / affinity"]
    PA["Pod A"]
    PB["Pod B"]
    PC["Pod C"]
    NP --> POLICY
    POLICY --> NA
    POLICY --> NB
    POLICY --> NC
    DEP --> SCHED
    SCHED --> PA --> NA
    SCHED --> PB --> NB
    SCHED --> PC --> NC
```

### 8.1. Topology labels được Kubernetes sử dụng

ACK worker nodes có các nhãn topology phổ biến:

| Nhãn | Miền topology | Ứng dụng |
|---|---|---|
`kubernetes.io/hostname` | Một worker node | Tránh dồn replica lên một node |
`topology.kubernetes.io/zone` | Một Availability Zone | Phân bố replica qua các AZ |
`topology.kubernetes.io/region` | Region | Xác định vùng; cluster ACK thường hoạt động trong một region |
`kubernetes.io/arch` | Kiến trúc CPU, ví dụ `amd64`, `arm64` | Chọn image/binary tương thích |
Custom label như `workload=api` | Node pool hoặc nhóm workload | Hạn chế Pod vào đúng loại node |

Kiểm tra nhãn **thực tế** bằng `kubectl get nodes --show-labels` hoặc truy vấn từng label. Không giả định một custom label đã được áp từ cấu hình pool cũ nếu chưa đồng bộ tới existing nodes.

### 8.2. Deployment với topology spread theo zone và hostname

YAML sau minh họa **Deployment Spring Boot** với ba replica và hai tầng spread. Image chỉ là placeholder, cần thay bằng image được phép từ Artifact Registry/ACR hoặc registry nội bộ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: order-api
    spec:
      # Giả định node pool API đã được gắn custom label này.
      nodeSelector:
        workload: api
      topologySpreadConstraints:
        # Cố gắng giữ số Pod lệch tối đa 1 giữa các AZ đủ điều kiện.
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: order-api
        # Ưu tiên trải Pod qua nhiều host, không khóa scale tuyệt đối.
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-api
      containers:
        - name: app
          image: registry.example.com/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
          startupProbe:
            httpGet:
              path: /actuator/health
              port: http
            failureThreshold: 30
            periodSeconds: 5
```

**Giải thích và giới hạn:**

- `topologySpreadConstraints` xem số replica mang label `app=order-api` ở các domain đủ điều kiện; không tự tạo ECS mới hoặc vSwitch.
- `DoNotSchedule` giúp tránh mất cân bằng **giữa các AZ được nhìn thấy**, nhưng khi thiếu node ở zone thứ ba, scheduler không tự tạo một zone đủ điều kiện. Muốn bắt buộc số miền tối thiểu, có thể xem `minDomains` nếu Kubernetes/ACK version hỗ trợ; điều đó có thể khiến Pod **Pending** khi một AZ mất.
- `ScheduleAnyway` là **ưu tiên mềm**, cho scheduler đặt Pod khi không thể trải đều; không bảo đảm phân bố cứng.
- `nodeSelector: workload=api` đòi hỏi nhãn này đã có trên node. Nếu không, tất cả Pod sẽ Pending dù cluster còn CPU.
- Readiness endpoint chỉ hợp lệ nếu Spring Boot có Actuator và probes được cấu hình đúng. Kiểm tra đường dẫn và behavior thật trước khi deploy.
- YAML chưa có Secret, Service, HPA, RBAC hoặc network policy; đây chỉ là **minh họa scheduling**, không phải deployment production hoàn chỉnh.

### 8.3. Hard constraint hay soft constraint?

| Cách đặt | Ưu điểm | Rủi ro |
|---|---|---|
`DoNotSchedule` với spread zone | Giới hạn skew rõ ràng | Có thể giữ Pod Pending khi zone/capacity không đủ |
`ScheduleAnyway` | Ưu tiên availability, schedule được khi thiếu AZ | Replica có thể dồn về một zone trong sự cố |
Required node affinity | Chỉ dùng hardware/AZ/pool bắt buộc | Hạn chế scale-out khi thiếu stock |
Preferred node/pod anti-affinity | Cố gắng phân tán mà không khóa quá chặt | Không bảo đảm topology trong mọi trường hợp |
Tách pool từng AZ + replica spread | Kiểm soát capacity và placement rõ | Tăng chi phí và công sức quản trị |

Với dịch vụ quan trọng, nên ghi **trade-off minh bạch**: ưu tiên duy trì hai replica trong hai AZ khi một zone lỗi hay ưu tiên tuyệt đối “mỗi AZ phải có một replica” và chấp nhận không scale đủ khi zone mất? Không có một YAML phù hợp mọi SLO.

### 8.4. Pod anti-affinity không thay thế zone spread

Ví dụ anti-affinity mềm để tránh đặt hai replica cùng một hostname:

```yaml
# Fragment nằm dưới spec.template.spec của Deployment.
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          topologyKey: kubernetes.io/hostname
          labelSelector:
            matchLabels:
              app: order-api
```

Đây là **fragment bổ sung**, không paste thành root YAML rồi `kubectl apply` trực tiếp. Kết hợp anti-affinity và topology spread nên thử trong cluster có đủ node/AZ, tránh ràng buộc trùng lặp quá chặt khiến Pod không chạy.

## 9. Pod Disruption Budget và readiness khi vận hành node

**PodDisruptionBudget (PDB)** giới hạn số Pod có thể bị gián đoạn bởi **voluntary disruption** như drain node trong quy trình bảo trì. PDB **không bảo vệ khỏi sự cố AZ/host bất ngờ**, không tự tạo replica và không thay thế readiness probe.

Ví dụ với ba replica, giữ tối thiểu hai replica sẵn sàng khi thực hiện eviction được kiểm soát:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

Khi một AZ bị mất đột ngột, PDB không thể ngăn Pod đã mất; controller sẽ cố tạo Pod thay thế nếu có chỗ. Khi drain một node, PDB có thể **chặn eviction** nếu việc loại Pod khiến số ready còn dưới hai. Một số thao tác quản lý node có timeout và cách xử lý riêng khi drain thất bại; cần kiểm tra ACK feature/operation cụ thể trước bảo trì.

**Readiness** quyết định Pod có được đưa vào Service endpoints hay không; **liveness** xử lý tiến trình không khỏe; **startup** cho app đủ thời gian khởi động. Ba khái niệm cần cấu hình riêng, đặc biệt với Spring Boot warm-up và connection tới DB.

## 10. Node scaling, HPA và autoscaling: ba vòng điều khiển

Các cơ chế scaling trả lời những câu hỏi khác nhau:

| Cơ chế | Điều chỉnh | Tín hiệu | Điều không tự làm |
|---|---|---|---|
**HPA** | Số replica của Deployment/StatefulSet được hỗ trợ | CPU, RAM hoặc custom/external metrics | Không tự mua ECS nếu node không còn chỗ |
**Node scaling / instant scaling** | Số ECS worker trong node pool | Pending Pod/capacity và chính sách scaler | Không tự sửa requests/affinity sai |
**VPA** (nếu cài và phù hợp) | Đề xuất/điều chỉnh Pod resources | Lịch sử tài nguyên | Không mặc định thay thế HPA; cần xem chế độ và tương tác |
**Manual expected nodes** | Target node count theo người vận hành | Quyết định capacity | Không tự theo tải nếu không bật auto scaling |

```mermaid
flowchart LR
    TRAF["Traffic tăng"]
    HPA["HPA: tăng order-api replicas"]
    PEND["Pods mới cần chỗ"]
    SCALER["ACK node scaling"]
    ECS["Tạo worker ECS theo pool/AZ"]
    SCH["Kubernetes scheduler"]
    READY["Pods Ready nhận traffic"]
    TRAF --> HPA --> PEND --> SCALER --> ECS --> SCH --> READY
```

### 10.1. Khi nào scaler có thể không tạo được node?

- Pod có `nodeSelector`/affinity không khớp bất kỳ node pool auto scaling nào.
- Chỉ chọn một loại ECS và **AZ hết stock**, hoặc vCPU quota đã cạn.
- vSwitch thiếu IP, Terway thiếu Pod IP/ENI quota hoặc thiếu quota resource pool.
- Node mới không đủ allocatable memory/CPU, Pod yêu cầu GPU hay architecture ngoài phạm vi pool.
- Node pool chạm `maxNodes`, auto scaling chưa bật hoặc scaling policy không phù hợp.
- Pod yêu cầu PV zonal chỉ gắn được AZ khác với node đang được tạo.

ACK tài liệu năm 2026 mô tả **node instant scaling** cho nhiều cluster version hiện hành. Cần kiểm tra kiểu scaler/phiên bản cluster và rule selection thực tế; không coi tên “instant” là SLA node được tạo trong vài giây.

### 10.2. Ví dụ HPA cho order-api

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api-hpa
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

HPA này cần **metrics-server/monitoring được cấu hình** và Pod có CPU requests; nó không bảo đảm nodes sẽ tự tăng nếu chưa bật node scaling. CPU utilization 65% là **ví dụ khởi đầu**, phải thử với latency và QPS thực của Spring Boot.

### 10.3. Manual scale-in và mất dữ liệu node-local

Theo hướng dẫn ACK về điều chỉnh **Expected Nodes**, giảm số node có thể dẫn tới **release ECS** cùng system/data disks liên quan, làm mất dữ liệu local. Một số thao tác scale-in có thể **tiếp tục loại node khi drain không thành công**; với workload yêu cầu strict drain, cần dùng quy trình remove-node được hỗ trợ thay vì coi PDB là hàng rào tuyệt đối.

**Không lưu dữ liệu nghiệp vụ quan trọng trong `hostPath` hoặc `emptyDir` trên node sẽ được thu hồi**. Dùng PVC/managed database/OSS/NAS phù hợp và xác minh StorageClass reclaim policy, volume attachment và zone.

## 11. Chọn node pools theo chính sách chi phí và độ tin cậy

### 11.1. Ví dụ cấu trúc pool

| Node pool | Loại ECS | Billing | AZ | Scheduling | Mục đích |
|---|---|---|---|---|---|
`api-stable` | General-purpose nhiều loại tương đương | Pay-as-you-go hoặc subscription phù hợp | A/B/C | `workload=api` | API production cần sẵn sàng |
`worker-batch` | Compute-optimized | Spot có fallback nếu cần | A/B/C | `workload=batch`, taint | ETL/job retry được |
`cache-memory` | Memory-optimized | Stable compute | A/B/C theo data requirements | `workload=cache` | Workload RAM lớn |
`gpu-inference` | GPU tương thích | Theo demand hoặc reserved | AZ có GPU stock | `accelerator=gpu`, taint | AI inference |
`system-reserved` | Theo cluster type/managed feature | Phù hợp cluster | Nhiều AZ | System taints | Add-ons cần cô lập |

Mỗi pool có thể tách theo **environment** hoặc resource priority, nhưng đừng tạo hàng chục pool chỉ khác tên rồi gây khó giám sát. Tập trung vào khác biệt thực sự: hardware, billing, AZ, OS, labels/taints, policy O&M và bảo mật.

### 11.2. Spot pool cần có rào chắn

Spot/preemptible ECS có thể bị thu hồi, không thích hợp làm nguồn duy nhất cho API cần uptime cao. Có thể dùng:

- **On-demand stable baseline** ở ba AZ cho API, autoscale trong khoảng đã định.
- **Spot pool** cho Job, CronJob, background processing có checkpoint/retry; gắn taint để API quan trọng không chạy nhầm.
- **Spot + on-demand fallback** nếu tính năng cluster/node pool hỗ trợ, kiểm tra tỷ lệ và quota.
- **Pod priority/preemption**, PDB, graceful termination và điểm lưu state ngoài node để giảm tác động.

Đừng chỉ so đơn giá vCPU: khi spot bị thu hồi, throughput batch, retry, cache rebuild, network egress và nguy cơ downtime cũng là chi phí.

### 11.3. Taint và toleration cho batch

Giả sử pool batch có nhãn `workload=batch` và taint `dedicated=batch:NoSchedule`. Pod batch phải có selector/toleration tương ứng:

```yaml
# Fragment spec của Pod/Job, không phải tài nguyên đầy đủ.
nodeSelector:
  workload: batch
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
```

**Toleration không chủ động đưa Pod vào pool**; nó chỉ cho phép đi qua taint. `nodeSelector`/node affinity mới ràng buộc Pod vào pool. Không thêm toleration rộng cho mọi business Pod nếu muốn giữ cô lập.

## 12. Dữ liệu, volume và ràng buộc Availability Zone

Ứng dụng stateless có thể được đặt lại lên node khác dễ hơn stateful workload. **PersistentVolume (PV) dùng cloud disk** thường có ràng buộc zone; một Pod gắn disk ở AZ A có thể không attach thành công vào node ở AZ B. Điều này tác động trực tiếp khi topology spread, scale-out và mất AZ.

| Dữ liệu | Lựa chọn | Tác động lên AZ/HA |
|---|---|---|
`emptyDir` / image cache | Local ephemeral | Mất khi Pod/node bị xóa, không phù hợp lưu bền vững |
`hostPath` | Thư mục trên node | Gắn chặt vào node, không có HA tự động |
PVC sử dụng ESSD qua CSI | Block volume theo điều kiện sản phẩm | Thường bị giới hạn AZ và attachment |
NAS | Shared file service theo phạm vi hỗ trợ | Cần thiết kế network, mount, performance |
OSS | Object API | Phù hợp static assets, backups, logs; không thay file system POSIX |
RDS/PolarDB | Managed DB | HA do DB service thiết kế, phải kiểm tra zone topology riêng |

### 12.1. `WaitForFirstConsumer` khi dùng PVC

StorageClass với `volumeBindingMode: WaitForFirstConsumer` (nếu CSI/driver hỗ trợ) giúp trì hoãn việc cấp PV cho tới khi scheduler biết Pod sẽ chạy ở zone nào. Cách này giảm tình huống PVC tạo disk ở AZ A nhưng scheduler muốn đặt Pod ở B.

```yaml
# Mẫu cấu hình để THẢO LUẬN; provisioner/parameters thay theo
# phiên bản ACK CSI và StorageClass trong cluster thật.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-zonal-disk
provisioner: diskplugin.csi.alibabacloud.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Retain
parameters:
  type: cloud_essd
```

**Không áp mẫu này trực tiếp** khi chưa kiểm tra CSI driver và tham số ở cluster. Volume vẫn chịu giới hạn attach/zone, access modes và reclaim policy; `WaitForFirstConsumer` không biến ESSD thành replicated cross-zone storage.

### 12.2. StatefulSet và phân bố AZ

StatefulSet có thể duy trì tên Pod/PVC ổn định, nhưng cần thiết kế **database replication** và failure handling riêng. Đặt ba database Pods ở ba AZ không có nghĩa dữ liệu được đồng bộ đúng hoặc election an toàn. Sử dụng operator/managed service phù hợp, theo dõi quorum, latency replication và recovery.

## 13. Tài nguyên system, bảo mật và cô lập workload

Node pool là ranh giới vận hành thuận tiện, nhưng **không phải security boundary cứng mặc định**. Các Pod trên cùng ECS cùng chia sẻ kernel và nhiều tài nguyên hệ thống; node labels chỉ hỗ trợ scheduling, không tự chặn lưu lượng hay cấp quyền cloud.

### 13.1. Những kiểm soát cần phối hợp

| Lớp | Kiểm soát | Điểm cần nhớ |
|---|---|---|
Cluster API | Kubernetes RBAC, admission, audit | Người có quyền deploy không tự có quyền tạo node pool |
Alibaba Cloud IAM | RAM least privilege cho ACK/ECS/VPC/Auto Scaling | Tách quyền quản trị cluster với vận hành app |
Workload identity | RRSA hoặc cơ chế được cluster hỗ trợ | Không để Pod không tin cậy dùng rộng quyền instance RAM role |
Scheduling | Taints, tolerations, nodeSelector/affinity | Cô lập vị trí chạy, không thay network/identity |
Network | Terway NetworkPolicy/SG/PodNetworking theo mode | Kiểm tra khả năng hỗ trợ NetworkPolicy theo ENI mode |
Node OS | Patch, ContainerOS, managed upgrades, image hardening | Managed không làm image ứng dụng tự an toàn |
Secrets | Secret manager, encryption và quyền truy cập | Không gắn AccessKey dài hạn trong YAML |
Pod security | SecurityContext, non-root, capabilities | Tránh privileged container không cần thiết |
Supply chain | ACR image signing/scanning, pin digest | Giảm nguy cơ image không đáng tin |
Monitoring | Logs, metrics, events và audit | Theo dõi drift, taint/label changes, scale anomalies |

**Lưu ý với Terway:** một số capability NetworkPolicy hoặc SG per pod phụ thuộc shared/exclusive/trunk ENI mode và add-on version; đừng giả định Pod traffic luôn được chặn bởi security group ECS, đặc biệt với traffic giữa các Pod trên cùng node.

### 13.2. System workloads cần có chỗ

DaemonSet của CNI, CSI, log collector, security agent thường chạy trên nhiều node. Khi size worker, tính **requests của DaemonSet** và overhead từ OS/kubelet, tránh chỉ cộng requests của Deployment nghiệp vụ. Với ACK Auto Mode system node pool, kiểm tra taints/labels do dịch vụ cấp thay vì ghi đè thủ công; thay đổi có thể khiến add-ons không schedule được.

## 14. Quy trình tạo node pool multi-AZ trên ACK

Các bước sau là **trình tự thiết kế và thao tác trong console**, không phải một tập lệnh có thể chạy tự động trên mọi cluster. Giao diện thay đổi theo loại ACK và phiên bản; trước khi thao tác production cần có account/region và quyền phù hợp.

### Bước 1 — Xác định SLO và domain lỗi

Ví dụ nhóm đặt mục tiêu ứng dụng API duy trì tối thiểu **hai replica sẵn sàng khi mất một AZ**. Từ SLO đó suy ra yêu cầu:

- Có worker node ở ít nhất ba AZ nếu region hỗ trợ và cần chịu mất một zone mà vẫn phân tán trên hai zone.
- Có **capacity headroom** trên các AZ còn lại để tiếp nhận Pod được tạo lại.
- Dữ liệu nghiệp vụ không chỉ nằm trên disk/node trong một AZ.
- Load balancer, readiness, database/OSS, registry và egress tương thích HA.
- Có cơ chế kiểm tra cảnh báo và diễn tập failover; không chỉ tin số replica trong YAML.

### Bước 2 — Chuẩn bị mạng

Chọn VPC của cluster, tạo/kiểm tra vSwitch cho worker ở AZ A/B/C; với Terway, kiểm tra Pod vSwitch tương ứng và **IP còn trống trong từng zone**. Kiểm tra route, security group, NAT/SNAT, DNS và khả năng pull image từ ACR. Nếu vSwitch hết IP, node pool có thể gặp lỗi tạo ECS hoặc Pod sẽ kẹt ở CNI.

### Bước 3 — Chọn instance types có khả năng thay thế

Với Spring Boot, có thể khảo sát general-purpose ECS cùng architecture, RAM/vCPU ratio tương đương và giới hạn ENI đủ dùng. Chọn **nhiều type** hợp lệ trong region/AZ, tránh một type duy nhất. Nếu đòi hỏi performance predictability, đo CPU/Memory/network thay vì chỉ so giá.

### Bước 4 — Tạo pool

Trong ACK console, chọn cluster → **Nodes → Node Pools → Create Node Pool**. Các mục cần rà soát:

| Nhóm cấu hình | Ví dụ lựa chọn | Rủi ro nếu bỏ sót |
|---|---|---|
Name/owner/tag | `api-stable`, `env=prod`, team | Không biết ai chịu trách nhiệm hoặc chi phí |
Managed features | Managed node pool / auto O&M theo hỗ trợ | Nâng cấp hoặc repair ngoài kế hoạch |
Billing | Pay-as-you-go hoặc subscription phù hợp | Spot bị reclaim, không dự báo được hóa đơn |
Instance types | 2–4 loại cùng architecture và profile | Hết stock, node thiếu RAM/ENI |
VPC/vSwitch | VPC cluster, 3 vSwitch ở 3 AZ | Dồn node một AZ, thiếu IP |
Scaling policy | **Distribution Balancing** nếu cần chia đều | Priority-based dồn về một zone |
Scaling mode | Manual hoặc Auto; đặt min/max nếu Auto | Pod Pending, scale-in gián đoạn |
OS/image | Image được ACK hỗ trợ | Node join thất bại |
Disk | System/data disk đủ image/cache/log | DiskPressure hoặc chi phí disk thừa |
Labels | `workload=api` | Workload không match node |
Taints | Chỉ khi cần cô lập | Pod không có toleration sẽ Pending |
SSH/access | Hạn chế public access, cấp quyền có kiểm soát | Bề mặt tấn công lớn |
O&M window | Bảo trì, upgrade, auto repair | Drain khi không có replica dự phòng |

### Bước 5 — Xác minh pool đã thật sự phân bố

Đừng dừng lại ở trạng thái node pool **Active**. Đối chiếu:

- Số node thực theo **AZ**, bằng ACK console và node labels.
- Instance types thực tế mà ACK đã cấp; có thể khác thứ tự dự kiến.
- `Ready`, `Allocatable`, Pod IP, DiskPressure, MemoryPressure và DaemonSets.
- Mức sẵn sàng của Application Pods, không chỉ node count.
- Cloud quota và khả năng scale-out ở từng AZ sau khi đã tạo node.

### Bước 6 — Deploy ứng dụng có topology rules

Triển khai Deployment/Service/Ingress như phù hợp, thêm `topologySpreadConstraints`, requests, probes, PDB và HPA. Test mới đủ kết luận cả cluster lẫn workload đang chịu lỗi theo mục tiêu.

## 15. Nâng cấp, sửa node và rút node khỏi pool an toàn

Worker node tồn tại lâu có thể cần vá OS CVE, nâng kubelet/containerd, thay ECS family, thay image hoặc bị đánh dấu unhealthy. Managed node pool có các cơ chế upgrade và auto repair, nhưng mức tự động, concurrency, maintenance window và xử lý drain phụ thuộc chế độ/cấu hình.

### 15.1. Quy trình trước khi đổi node

1. **Chốt phạm vi:** node pool nào, số node, AZ, instance types, daemonsets, PVC và workload được đặt lên.
2. **Xem capacity:** những AZ/node còn lại có đủ requests, IP, CPU/RAM, GPU và volume attach để tiếp nhận Pod không?
3. **Xem PDB:** `kubectl get pdb -A`; tránh `minAvailable` bằng tổng replica, vì drain có thể bị chặn.
4. **Kiểm tra workload stateful/local:** `hostPath`, `emptyDir`, cache, file buffer, StatefulSet, PVC và CSI zone.
5. **Tạo node dự phòng trước khi rút node cũ**, khi có thể. Đừng mong node pool sửa instance type sẽ tự đổi các node cũ.
6. **Theo dõi một node canary:** Node Ready, CNI, CSI, GPU drivers, readiness, p95 latency, network, billing.
7. **Thực hiện rolling node replacement** theo maintenance window, tránh rút nhiều node trong cùng AZ hoặc nhiều AZ cùng lúc.
8. **Kiểm tra sau:** số Pod ready, bố trí theo AZ, HPA/node scaler, metric hệ thống và kế hoạch rollback.

### 15.2. Cordon và drain là các bước khác nhau

`kubectl cordon` đánh dấu node không nhận Pod mới; `kubectl drain` yêu cầu evict Pod có thể di chuyển (tôn trọng PDB theo điều kiện Kubernetes), để có thể bảo trì hoặc loại node.

```bash
# CHỈ ĐỌC, kiểm tra trong cluster có quyền phù hợp.
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get pdb -A

# Chỉ là mẫu thao tác cho một node đã phê duyệt thay thế.
# KHÔNG chạy với tên node production nếu chưa có change window/rollback.
# kubectl cordon <VERIFIED_NODE_NAME>
# kubectl drain <VERIFIED_NODE_NAME> --ignore-daemonsets --timeout=20m
# kubectl uncordon <VERIFIED_NODE_NAME>  # Chỉ khi node vẫn thuộc cluster và an toàn.
```

Drain có thể không hoàn tất vì PDB, Pod dùng local storage, hoặc workload không có replica; lệnh trên **cố ý không dùng** flag bỏ qua bảo vệ dữ liệu local. Không chạy `--force`, `--delete-emptydir-data` hay xóa trực tiếp ECS production chỉ để làm lệnh nhanh thành công mà chưa kiểm tra tác động. Một số thao tác ACK scale-in/auto repair có **timeout và chính sách xử lý drain thất bại** khác với `kubectl drain` thông thường; xem tài liệu của thao tác thực tế.

### 15.3. Auto repair không phải HA tuyệt đối

ACK managed node pool có thể tự phát hiện/khôi phục node không khỏe khi bật chức năng. Quá trình có thể restart kubelet hoặc ECS và cố evict Pod. Nếu số replica ít hoặc không có capacity thay thế, ứng dụng vẫn có thể bị gián đoạn. Đừng coi auto repair là lý do để bỏ PDB, multi-AZ, readiness và monitoring.

### 15.4. Điều chỉnh cấu hình node pool đã tồn tại

Sửa image/instance type/system disk/scaling policy của pool **thường dùng cho node tạo sau đó**. Nếu muốn đồng bộ labels/taints/tags lên node hiện có, sử dụng tính năng đồng bộ được ACK hỗ trợ, nhưng phải xem ảnh hưởng tới Pod:

- Xóa label mà Deployment yêu cầu có thể khiến Pod mới không được schedule.
- Gắn `NoSchedule` mới không chủ động evict Pod đang chạy; nếu muốn rút chúng cần quy trình khác.
- Gắn `NoExecute` hoặc thay toleration có thể gây eviction ngoài dự kiến.
- Thay image/architecture của node mới trước khi build image multi-arch làm Pod crash.

## 16. High availability phải được kiểm tra bằng sự cố thực tế

### 16.1. Mất một AZ: những gì phải sống sót?

Ví dụ ba AZ A/B/C, mỗi AZ có một node API và một Pod order-api. Nếu mất zone A:

1. Pod A mất hoặc bị đánh dấu NotReady; Service không nên chuyển traffic tới Pod không ready.
2. Pod B/C vẫn tiếp tục phục vụ; database, cache, DNS và load balancer phải đáp ứng cơ chế HA riêng.
3. Deployment cố khởi tạo Pod thay thế; scheduler tìm node phù hợp trong B/C hoặc chờ node scaler cấp node mới.
4. Nếu strict topology spread/PDB/PV ràng buộc quá chặt, Pod thay thế có thể Pending; độ sẵn sàng tức thời đến từ **hai Pod còn sống**, không phải Pod đã được tái tạo.
5. Khi zone A trở lại, có thể cần **rebalance node/POD** để phục hồi khả năng chịu lỗi tiếp theo; Kubernetes không nhất thiết tự chuyển Pod đang chạy chỉ vì topology có thể cân bằng đẹp hơn.

**PDB không ngăn AZ outage**, và autoscaler không tự di chuyển PV zonal sang AZ mới. SLO “mất một zone vẫn còn đủ năng lực” phải được kiểm tra qua throughput, error rate và p95/p99 trong tình huống suy giảm.

### 16.2. Bài toán dự trữ N+1 qua AZ

Giả sử tổng requests của ứng dụng tiêu thụ **60% capacity khả dụng** và được chia đều qua ba AZ. Khi mất một AZ, nếu capacity còn lại là **2/3**, tổng requests cần được đáp ứng bởi hai zone:

```text
Tỷ lệ tải yêu cầu trên capacity còn lại
  = tổng workload requests / capacity còn lại
  = 0,60 / (2/3)
  = 0,90 = 90%

Nếu trước sự cố đã dùng 75% tổng capacity:
  0,75 / (2/3) = 1,125 = 112,5%
  -> hai AZ còn lại KHÔNG đủ capacity nếu tải giữ nguyên.
```

Các phép tính là **ví dụ capacity planning**, chưa tính CPU throttling, memory variance, Pod IP, Pod scheduling, startup surge hay non-uniform traffic. Thông thường cần thêm headroom để bù burst, rolling upgrade và failure domain khác. Đặt minNodes vừa đủ chạy bình thường nhưng không đủ qua AZ failure là **cost optimization đánh đổi HA**, không nên ghi là “đã multi-AZ nên an toàn”.

### 16.3. Kiểm thử failover không làm mất dữ liệu

Trong lab hoặc change window đã phê duyệt, mô phỏng node/AZ **thông qua giảm capacity có kiểm soát**, không tự ý tắt cả hạ tầng AZ thật. Theo dõi:

- Bao nhiêu Pod còn Ready trong 30 giây đầu và sau khi điều phối?
- `kubectl get endpointslices`/Service có còn hướng vào Pod không ready?
- HPA/node scaler có tạo node/Pod ở AZ thay thế được không?
- Latency/QPS/error rate và số connection reset trong quá trình lỗi?
- PVC, DB, message queue, network endpoint có sống qua sự cố không?
- Khi khôi phục node, phân bố có quay về đa AZ không; có cần rebalance an toàn?

Ghi lại **RTO thực đo**, lỗi thực và vị trí Pod trước/sau. Không tự nhận “HA đạt” chỉ từ trạng thái cluster Ready.

## 17. Khả năng chịu lỗi khi có Spot, maintenance và burst traffic

Khả năng thiếu ECS trong một AZ xảy ra cả khi **không có sự cố vật lý**: spot reclaim, hết stock, quota, deploy tăng đột biến, bảo trì hoặc scaling quá nhanh.

| Sự kiện | Ảnh hưởng | Thiết kế bù |
|---|---|---|
Spot reclaim | Node biến mất, Pod cần chạy lại | Workload retry được, on-demand baseline và fallback |
Hết hàng instance type trong AZ | Pool không scale-out như dự định | Nhiều instance types/AZ, kiểm tra elasticity strength |
Hết Pod IP vSwitch | Pod `ContainerCreating` hoặc network allocation fail | Dự phòng CIDR, nhiều Pod vSwitch trong AZ, theo dõi IP |
Quota ECS/ENI/vCPU | Scale request thất bại | Capacity reservation/quota planning nếu cần |
Pod affinity quá chặt | Pending dù node rảnh | Xem `describe pod`, sửa policy có kiểm soát |
PDB chặn eviction | Node upgrade/repair kẹt | Dự phòng replica, điều chỉnh PDB theo SLO |
Volume gắn AZ cụ thể | Pod không chạy ở AZ thay thế | Data HA/replication, PVC topology-aware |
Image pull lỗi khi node mới | Pod startup chậm, không Ready | ACR endpoint, image caching, registry/network |
Traffic bùng nổ quá nhanh | HPA tạo Pod trước khi node sẵn sàng | Warm capacity, minNodes, rollout/queue backpressure |

Không giả định scale-out luôn tức thì. Tạo ECS, gắn ENI, pull image, chạy init container, khởi động JVM và readiness có thể mất thời gian; một ứng dụng cần phục vụ burst trong vài giây có thể phải giữ **warm capacity** và cân nhắc rate limiting/caching/queue.

## 18. Lệnh kiểm tra node, AZ và scheduling trong ACK

Ví dụ lệnh **chỉ đọc** dùng khi đã cấu hình `kubectl` đúng cluster/context. Kiểm tra context trước, tránh vô tình xem hoặc sửa production:

```bash
# Xác định cluster/context đang kết nối
kubectl config current-context

# Tổng quan node, instance size, readiness
kubectl get nodes -o wide
kubectl top nodes

# Xem zone/region/architecture/workload labels
kubectl get nodes \
  -L topology.kubernetes.io/zone \
  -L topology.kubernetes.io/region \
  -L kubernetes.io/arch \
  -L workload

# Xem Allocatable và điều kiện node
kubectl describe node <VERIFIED_NODE_NAME>

# Xem Pod và node/AZ hiện tại trong namespace của lab
kubectl get pods -n commerce -o wide
kubectl get deployment -n commerce
kubectl get pdb -n commerce
kubectl get hpa -n commerce

# Pod bị Pending: xem FailedScheduling Events
kubectl describe pod <VERIFIED_POD_NAME> -n commerce

# Xem sự kiện trong namespace, sắp theo thời gian
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
```

`kubectl top` yêu cầu metrics backend tương ứng. Các placeholder `<VERIFIED_NODE_NAME>` và `<VERIFIED_POD_NAME>` không được chạy nguyên xi; thay bằng đối tượng lab thật. Kubernetes không hiển thị toàn bộ nguyên nhân lỗi cấp ECS stock/Auto Scaling group, vì vậy khi scale-out thất bại phải xem thêm **ACK node pool events, ECS/VPC quotas và logs của scaler**.

### 18.1. Kiểm tra các node theo từng zone

Có thể xem chi tiết nhãn zone của một node:

```bash
kubectl get node <VERIFIED_NODE_NAME> \
  -o jsonpath='{.metadata.labels.topology\.kubernetes\.io/zone}'

# In các Pod order-api và node nhận Pod.
kubectl get pods -n commerce \
  -l app=order-api -o wide
```

Để lập báo cáo phân bố, đối chiếu tên node của mỗi Pod với zone label của node đó. Không nhầm **số node/node pool** với **số Pod/zone**.

## 19. Giám sát capacity, cân bằng AZ và sức khỏe node pool

Giám sát worker phải kết hợp **control plane desired state**, ACK node pool, Kubernetes scheduling, ECS metrics và network. Chỉ nhìn CPU average toàn cluster sẽ bỏ sót AZ hết IP hoặc một pool GPU không còn capacity.

| Tín hiệu | Nguồn | Hành động |
|---|---|---|
Node count desired/current/Ready theo pool | ACK console và Kubernetes | Phát hiện thiếu node, scale-out không đạt |
Node count theo AZ | Node topology labels + ACK | Phát hiện lệch phân bố hoặc AZ mất node |
Pod Ready/Pending/Unschedulable theo AZ | Kubernetes metrics/events | Phân biệt thiếu tài nguyên và lỗi app |
CPU/memory requests so với Allocatable | Kube-state-metrics/Prometheus/Grafana hoặc công cụ tương đương | Dự báo sức chứa scheduler |
CPU/memory thực, throttling, OOM | Container/node metrics | Tuning JVM, requests/limits, sizing ECS |
`maxPods` và Pod density | Node spec, kubelet/CNI metrics | Phát hiện trần Pod trên node |
ENI/private IP/vSwitch free IP | ECS/VPC/Terway metrics | Tránh `ContainerCreating` vì thiếu IP |
ECS quota và instance stock | Quota Center / ACK scaling events | Nhiều type, vùng và hạn mức dự phòng |
DiskPressure/image disk usage | Node conditions / filesystem metrics | Dọn image/cache/log hoặc nâng disk hợp lý |
Node NotReady/restarts/reboots | ACK/CloudMonitor/Kubernetes events | Điều tra CNI, kubelet, OS, cloud events |
Scale-out latency / Pod startup latency | ACK events + application metrics | Chuẩn bị warm capacity cho burst |
PDB disruptionsAllowed | Kubernetes PDB metrics | Kiểm soát maintenance tránh downtime |
Application p95/p99, error rate, QPS | ARMS/APM/Ingress/ALB và app logs | Kiểm chứng SLO chứ không chỉ node uptime |
Cost/usage theo pool/AZ/instance family | ECS/ACK/Billing/Tags | So sánh cost và redundancy |

### 19.1. Ngưỡng cảnh báo gợi ý

Các ngưỡng chỉ là **ví dụ cần chỉnh theo baseline và SLO**:

- **Pod Pending do Unschedulable > 5 phút:** kiểm tra requests, constraints, autoscaler, stock và IP.
- **Một AZ không còn Ready node** trong pool API vốn cần ba AZ: cảnh báo ngay dù ứng dụng chưa ngừng.
- **vSwitch Pod còn ít IP** so với dự báo scale-out trong một giờ: cảnh báo capacity.
- **Node pool desired > current** quá lâu: kiểm tra ECS quota/instance stock/bootstrap.
- **DiskPressure/MemoryPressure** kéo dài: cảnh báo trước khi Pod bị evict.
- **Node pool lệch AZ kéo dài** sau đợt scale: đánh giá Distribution Balancing và rebalance.
- **PDB disruptionsAllowed = 0** sát giờ maintenance: cần giảm tốc độ hoặc bổ sung Pod capacity.
- **Chi phí Spot fallback / pay-as-you-go tăng** nhanh: rà soát chính sách thay thế, tránh cú sốc ngân sách.

Tính công bằng phân bố:

```text
Giả sử count node API ở 3 AZ: A=4, B=4, C=2
  max(count) - min(count) = 4 - 2 = 2 nodes lệch

Giả sử Pods order-api: A=5, B=4, C=3
  max(pods) - min(pods) = 5 - 3 = 2 Pods lệch

Đây là hai metric KHÁC NHAU.
Node balance tốt không bảo đảm Pod spread tốt.
```

Để kết luận node pool mất cân bằng, còn phải xét capacity có chủ đích theo AZ, instance types không đồng nhất và tình trạng shortage. Không “rebalance cho đẹp” bằng cách xóa node đang phục vụ Pod quan trọng ngoài change window.

## 20. Tổng chi phí sở hữu node pool

ACK node pools tạo ra **tài nguyên ECS thật** với compute/disk/network charges. Ngoài ra còn có chi phí dịch vụ ACK theo cluster type, VPC/NAT, load balancer, image registry/traffic, log, metrics, persistent volumes và phần dự phòng multi-AZ. Không thể chọn pool dựa trên đơn giá vCPU/giờ duy nhất.

| Thành phần | Nguyên nhân phát sinh | Tối ưu có kiểm soát |
|---|---|---|
ECS vCPU/RAM | Instance type và số node/giờ | Rightsize requests/node capacity |
System/data disk | Disk trên mỗi worker kể cả disk của node tạm | Chọn image/disk hợp lý, lifecycle rõ |
Reserved HA capacity | Node dự phòng ở các AZ | Gắn headroom với yêu cầu mất AZ |
Spot/on-demand | Giá và lượng node từng loại | Tách batch Spot với API baseline |
EIP/NAT/transfer | Pull image, outbound, cross-zone traffic | Chọn endpoint private và mạng phù hợp |
Pod networking | ENI/private IP, vSwitch, quota, kiến trúc mạng | Tránh overprovision hoặc thiếu IP |
ALB/NLB/Ingress | Public/private traffic entry | Chọn đúng layer và quan sát |
OSS/NAS/ESSD PVC | Dữ liệu giữ lại khi thay node | Retention, reclaim policy, backup |
Logs/metrics/APM | Data ingest/retention và telemetry | Thu thập đúng SLO, bảo mật dữ liệu |
Cluster/management service | ACK fee theo loại cluster/plan | Đối chiếu giá và vùng |

### 20.1. Ví dụ TCO có dự phòng theo AZ

Giả sử mỗi ECS cùng loại có giá **P USD/giờ (giả định)** và một nhóm API có:

```text
Phương án A:
  Một AZ, 4 nodes
  Compute cost ≈ 4 × P × 730 giờ/tháng
  Mất AZ -> mất toàn bộ worker ở nhóm.

Phương án B:
  Ba AZ, 2 nodes mỗi AZ = 6 nodes
  Compute cost ≈ 6 × P × 730 giờ/tháng
  Nếu một AZ mất, còn 4 nodes ở hai AZ khác.

Tăng compute baseline: (6 - 4) / 4 = 50%.
Nhưng hai phương án không tương đương khả năng chịu lỗi.
```

Đây chỉ là mô hình compute đơn giản, **không phải bảng giá Alibaba Cloud**. Cần cộng disk, LB, networking, DR, discount, subscription và hoạt động thực của autoscaler. Chi phí multi-AZ phải được đánh giá cùng **chi phí downtime**, không chỉ tỷ lệ tăng hóa đơn.

### 20.2. Tránh tối ưu chi phí làm hỏng availability

- Giảm minNodes về 0 cho API production có thể làm cold start kéo dài hoặc không còn replica khi thiếu stock.
- Dùng toàn Spot cho API latency-sensitive làm tăng nguy cơ gián đoạn.
- Chọn ECS nhỏ nhất chỉ vì giá thấp có thể khiến ENI quota/maxPods thấp, tăng tổng node count và phí vận hành.
- Dồn mọi worker vào AZ rẻ nhất có thể mất HA đã cam kết.
- Dùng requests quá thấp để tăng Pod density có thể làm OOM/throttling, p99 xấu hơn.
- Dọn data disk/node không theo PV reclaim policy có thể làm mất dữ liệu hoặc để tài nguyên mồ côi tính phí.

Tối ưu hợp lý là **đo hiệu năng thực**, chọn nhiều instance types tương đương, giữ baseline on-demand ở nhiều AZ, dùng Spot cho phần chịu interrupt, và đặt guardrail để không scale-in dưới mức SLO.

## 21. Runbook xử lý lỗi node pool và Pod Pending

| Triệu chứng | Khả năng nguyên nhân | Điều tra ưu tiên |
|---|---|---|
Node pool scale-out thất bại | ECS type hết stock, vCPU quota, vSwitch hết IP | ACK scaling events → ECS quota/stock → vSwitch |
Pool Active nhưng zone C không có node | Priority-based, thiếu stock hoặc node count quá ít | Scaling policy, desired count, zone availability |
Pod Pending: `Insufficient cpu/memory` | Requests cao hơn Allocatable hoặc node đã đầy | `describe pod`, `describe node`, pool sizing |
Pod Pending: `node(s) didn't match Pod's node affinity/selector` | Label không tồn tại/khác pool | Node labels, YAML selector, synchronization |
Pod Pending: `untolerated taint` | Taint pool và toleration không khớp | Taints trên node, tolerations của Pod |
Pod Pending: `volume node affinity conflict` | PVC/PV zonal và Pod ở AZ khác | PV zone, StorageClass, scheduler topology |
Pod mắc `ContainerCreating`, lỗi gắn ENI | Terway hết Pod IP/ENI/quota | CNI logs/events, Pod vSwitch free IP |
Pod `ImagePullBackOff` | Registry, image architecture, auth, NAT/route | Image URL, ACR access, imagePullSecret, node arch |
`CrashLoopBackOff` | App/probes/startup, secret/DB | `kubectl logs`, describe, config |
Node `NotReady` | Kubelet/CNI/container runtime, disk/network | Node events, ACK health, CloudMonitor |
`DiskPressure` dù CPU thấp | Image layers, container logs, `emptyDir` | Node filesystem, ephemeral storage requests |
Autoscaler không thêm node | Pool max, không match selector, quota/stock, PV | Auto scaling events + scheduler events |
Drain bị chặn bởi PDB | Không đủ ready replicas | `kubectl get pdb`, thêm capacity/replica trước |
App chỉ chạy trên zone A | Pod placement không có spread, selector chỉ A | Topology labels, constraints và node coverage |
Mất một node gây mất dữ liệu | Workload dùng hostPath/emptyDir | Chuyển sang PVC/NAS/OSS/DB phù hợp |
Scale-in làm hóa đơn vẫn cao | Disk, EIP, volumes hoặc tài nguyên mồ côi | Billing/resource inventory, owner tags |

### 21.1. Thứ tự điều tra không bỏ sót lớp lỗi

```mermaid
flowchart TD
    START["Pod Pending / ứng dụng giảm năng lực"]
    EVENT["kubectl describe pod và scheduler events"]
    CONSTRAINT{"Selector/affinity/taint/PVC mismatch?"}
    NODE{"Node Allocatable còn đủ?"}
    SCALE["ACK node pool scaling events"]
    ECS{"ECS type stock/quota và zone?"}
    NET{"vSwitch/ENI/Pod IP đủ?"}
    FIXPOL["Sửa scheduling policy/volume một cách có kiểm soát"]
    CAP["Tăng node hoặc rightsizing"]
    FIXNET["Bổ sung capacity hoặc network IP"]
    START --> EVENT --> CONSTRAINT
    CONSTRAINT -- "Có" --> FIXPOL
    CONSTRAINT -- "Không" --> NODE
    NODE -- "Có" --> EVENT
    NODE -- "Không" --> SCALE --> ECS
    ECS -- "Thiếu stock/quota" --> CAP
    ECS -- "Đã đủ" --> NET
    NET -- "Không" --> FIXNET
    NET -- "Có" --> CAP
```

**Không sửa bằng cách xóa ngẫu nhiên Pod** liên tục: controller sẽ tạo lại Pod nhưng scheduler vẫn gặp cùng ràng buộc. Nếu hết Pod IP, mở CPU limit hoặc tăng HPA sẽ không giúp. Nếu Pod có selector sai, thêm ECS bất kỳ có thể làm tăng hóa đơn mà không giải quyết Pending.

## 22. Bài thực hành: thiết kế ACK đa AZ cho order-api

### 22.1. Bối cảnh

Đội ứng dụng bán hàng muốn chạy Spring Boot `order-api` có **ba replica tối thiểu**, tự scale đến 12 replica khi CPU tăng. Yêu cầu là sau khi mất một worker hoặc một AZ, API vẫn tiếp tục phục vụ với **ít nhất hai replica Ready** (mục tiêu giả định), trong khi tác vụ xử lý ảnh chạy batch trên Spot và không làm tăng chi phí API ổn định.

Giả sử account test có ACK managed cluster, VPC riêng, ba AZ được hỗ trợ, quyền quản trị node pool nhưng không có dữ liệu khách hàng thật. Nếu region test chỉ có hai AZ, cần điều chỉnh SLO/kiến trúc và ghi rõ giới hạn thay vì giả vờ đã có ba AZ.

### 22.2. Thiết kế đề xuất

```mermaid
flowchart TB
    IN["Client HTTPS"]
    ALB["ALB / ingress"]
    subgraph A["AZ A"]
      AAPI["API node A / order Pod"]
      ABATCH["Batch Spot node A"]
    end
    subgraph B["AZ B"]
      BAPI["API node B / order Pod"]
      BBATCH["Batch Spot node B"]
    end
    subgraph C["AZ C"]
      CAPI["API node C / order Pod"]
      CBATCH["Batch Spot node C"]
    end
    DATA["RDS/DB HA & OSS assets"]
    IN --> ALB
    ALB --> AAPI
    ALB --> BAPI
    ALB --> CAPI
    AAPI --> DATA
    BAPI --> DATA
    CAPI --> DATA
    ABATCH --> DATA
    BBATCH --> DATA
    CBATCH --> DATA
```

Hình là **mô hình mục tiêu**: số lượng thực tế của batch Spot nodes có thể bằng 0 khi không có job và thay đổi theo autoscaler. DB HA và ALB cần triển khai/kiểm thử riêng; chúng không tự đạt HA chỉ vì worker ở ba zone.

### 22.3. Các bước triển khai

1. **Kiểm tra mạng:** ghi VPC CIDR, node vSwitch ở ba AZ, Pod vSwitch khi dùng Terway, IP free, quota ENI/vCPU/ECS và đường tới registry/OSS.
2. **Thiết kế pool API:** chọn 2–4 ECS types general-purpose tương đương, cùng architecture, auto scaling min/max theo baseline và headroom; Distribution Balancing qua A/B/C, label `workload=api`.
3. **Thiết kế pool batch:** chọn compute-optimized Spot ở nhiều AZ có stock, auto scale theo demand, tag owner/cost, taint `dedicated=batch:NoSchedule`.
4. **Kiểm tra worker:** sau tạo pool, xem Node Ready, instance type thật, zone label, Allocatable, maxPods, DaemonSets, IP vSwitch và billing.
5. **Deploy order-api:** tạo namespace `commerce`, apply YAML Deployment phần 8 với image có thật, requests/probes/namespace phù hợp, bảo đảm ba replica Ready.
6. **Tạo PDB:** `minAvailable: 2` cho `app=order-api`; kiểm tra `disruptionsAllowed`.
7. **Bật HPA:** `minReplicas=3`, `maxReplicas=12` theo CPU, xác nhận metrics và scale-out tạo node nếu thiếu capacity.
8. **Kiểm chứng topology:** ghi số nodes theo AZ và số order-api Pods theo AZ; đánh giá maxSkew và ràng buộc hard/soft.
9. **Mô phỏng mất một worker:** trong lab, cordon/drain **một node** theo change window, quan sát Service endpoint, Ready Pods, p95 và autoscaler. Đây **không phải** mô phỏng đầy đủ mất cả AZ.
10. **Mô phỏng thiếu một AZ bằng capacity policy trong lab:** loại zone khỏi pool test hoặc giới hạn node theo phương án được phê duyệt, không tắt hạ tầng zone thật. Ghi hành vi Pod placement và việc phục hồi.
11. **Tạo batch Job:** dùng nodeSelector+toleration tương ứng, xác minh Pod không chạy trên API pool; với Spot reclaim, đánh giá retry/checkpoint.
12. **Tổng hợp TCO:** số node theo AZ/type, disk, LB, network, log, reservation/Spot, so sánh với phương án một AZ.
13. **Dọn lab và rollback:** kiểm tra PVC/data disk/reclaim, xóa đúng namespace/pool test đã tạo, không chạm production.

### 22.4. Bảng bằng chứng cần nộp

| Phép thử | Kỳ vọng | Bằng chứng |
|---|---|---|
Node pool phân bố A/B/C | Có Ready node ở từng AZ mục tiêu | ACK console + zone labels |
Nhiều instance types | Có fallback plan nếu type hết stock | Pool config / elasticity strength |
Pod spread | order-api 3 replica phân tán phù hợp | `kubectl get pods -o wide` và zone mapping |
PDB | Không drain vượt giới hạn voluntary disruption | PDB status + drain test an toàn |
HPA + node scaling | Tăng replica, thêm ECS khi cần | Events + HPA/pool metrics |
IP/ENI | Không có Pod bị stuck do hết IP | vSwitch free IP, CNI events |
Giả lập node failure | API vẫn đạt mục tiêu trong lab | Readiness, errors, p95, RTO |
Batch Spot isolation | Batch Pod chỉ vào pool cho phép | Node labels/taints, Job events |
PVC/DB | Không mất dữ liệu do node replacement | Backup/DB test hoặc thiết kế kiểm chứng |
Chi phí | Có TCO cho baseline + failure headroom | Billing estimate theo region |

### 22.5. Câu hỏi phân tích kết quả

Nếu pool có ba AZ nhưng tất cả order-api Pods ở A, **sai lớp nào**: ACK node placement hay Kubernetes Pod scheduling? Nếu Pods Pending ở C dù C có node, xem node selector, taint, Allocatable hay volume topology theo thứ tự nào? Nếu AZ A mất và API vẫn có 2 Ready Pods nhưng không scale bù được, thiết kế có đạt mục tiêu **tiếp tục phục vụ** nhưng chưa đạt **khả năng chịu lỗi kế tiếp** không?

## 23. Những hiểu nhầm thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
“Node pool là một máy ECS lớn.” | Node pool là nhóm node có cùng template quản trị; ECS là từng máy thật. |
“Có ba replica là đã chạy ở ba AZ.” | Scheduler có thể đặt cả ba cùng node/zone nếu không có placement rules. |
“Chọn ba vSwitch thì node tự chia đều ba AZ.” | Phụ thuộc scaling policy; Priority-based có thể dồn một AZ. |
“Cân bằng node tự cân bằng Pod.” | Node distribution và Pod topology scheduling là hai lớp khác nhau. |
“Auto scaling bật là mọi Pod Pending đều giải quyết.” | Còn selector, taint, PV, IP/ENI, stock, quota và requests. |
“HPA tự tạo ECS.” | HPA thay số Pod, node scaling mới tạo worker. |
“vCPU/RAM danh định là toàn bộ tài nguyên cho Pod.” | Kubelet/OS/DaemonSet ăn resource, xét Allocatable và requests. |
“CPU đủ thì chắc chắn schedule thêm được Pod.” | Còn RAM, maxPods, ENI/IP, taints, topology, volumes. |
“Taints tự đưa Pod tới đúng node.” | Toleration chỉ vượt taint; selector/affinity mới chọn pool. |
“Pod IP luôn lấy từ vSwitch của node.” | Với Terway có Pod vSwitch/ENI mode riêng, phải xem cấu hình CNI. |
“Đổi instance type trong pool là mọi node hiện có thay đổi.” | Cấu hình phần lớn áp cho node tạo mới, cần kế hoạch thay node. |
“PDB chặn được mất cả AZ.” | PDB giới hạn voluntary eviction, không ngăn lỗi hạ tầng đột ngột. |
“Drain thành công thì dữ liệu node-local còn nguyên.” | hostPath/emptyDir hoặc disks có thể mất khi node bị release. |
“ESSD PVC tự gắn sang mọi AZ.” | Zonal PV có node affinity; cần CSI topology/data replication. |
“Spot rẻ nên dùng cho mọi workload.” | Spot có thể bị reclaim; API critical cần baseline ổn định. |
“Node ở ba AZ là database đã HA.” | DB replica, quorum, backup và routing phải thiết kế riêng. |
“Bật managed node pool là không cần test upgrade.” | Managed O&M vẫn có drain, restart, disruption và compatibility risk. |
“Multi-AZ phải có chi phí thấp nhất.” | HA cần capacity dự phòng, nhưng phải đo TCO và downtime risk. |

## 24. Câu hỏi ôn tập

1. Node pool khác ECS worker và Kubernetes Deployment ra sao?
2. Những trường nào của ACK node pool ảnh hưởng đến loại ECS và placement AZ?
3. Vì sao nhiều instance types có thể tăng khả năng scale-out khi AZ thiếu stock?
4. Sự khác biệt của compute-optimized, general-purpose, memory-optimized và GPU pool là gì?
5. Vì sao allocatable CPU/RAM thấp hơn vCPU/RAM danh định? DaemonSet tác động thế nào?
6. Một Pod có CPU request 500m và memory request 1Gi; cần kiểm tra gì ngoài CPU/RAM trước khi schedule?
7. Terway shared ENI, exclusive ENI và Flannel khác nhau ở cấp phát Pod IP ra sao?
8. Khi vSwitch ở zone B cạn IP nhưng zone A còn nhiều, vì sao node/pod ở B vẫn có thể lỗi?
9. So sánh Priority-based, Cost Optimization và Distribution Balancing.
10. Vì sao một pool multi-AZ không đủ để bảo đảm Deployment có Pod ở nhiều AZ?
11. `DoNotSchedule` và `ScheduleAnyway` khác nhau về availability và scheduling strictness thế nào?
12. Tại sao PDB `minAvailable:2` không ngăn được outage của một AZ?
13. HPA và node scaling hỗ trợ nhau như thế nào khi QPS tăng?
14. Điều gì có thể xảy ra khi manual scale-in một ECS đang chứa dữ liệu hostPath?
15. Taints, tolerations và nodeSelector phối hợp thế nào để cô lập GPU/Spot pool?
16. `WaitForFirstConsumer` giúp giảm lỗi PV zonal thế nào và giới hạn của nó là gì?
17. Với ba AZ sử dụng 75% total capacity, mất một AZ có đủ headroom không? Hãy tính.
18. Cách điều tra Pod Pending khi còn CPU nhưng `FailedScheduling` báo volume node affinity conflict?
19. Khi nào nên tách node pool theo zone và khi nào một multi-AZ node pool đủ?
20. Những metric nào chứng minh **Pod placement HA** khác với **node count HA**?
21. Vì sao Spot claim/reclaim có thể ảnh hưởng đến RTO dù HPA và PDB đúng?
22. Hãy thiết kế một runbook canary node replacement có kiểm tra readiness, zone spread và rollback.

## 25. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud sau hỗ trợ đối chiếu cơ chế ACK năm **2026**; lựa chọn cuối phải kiểm tra lại region, loại cluster, phiên bản Kubernetes, Terway, loại ECS và giá/quota:

- [ACK — Overview of node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-overview/)
- [ACK — Create and manage node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool)
- [ACK — ACK managed cluster configuration parameters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/description-of-configuration-items-for-ack-managed-clusters)
- [ACK — Configure node pools by instance attributes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-node-pool-using-the-specified-instance-attributes)
- [ACK — Common node and node pool questions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-management)
- [ACK — Manually scale a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool)
- [ACK — Node scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/)
- [ACK — Cross-zone node scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-auto-scaling-for-cross-zone-deployment)
- [ACK — High availability architecture recommendations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration)
- [ACK — Use Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway)
- [ACK — Adjust available Pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods)
- [ACK — Manage Pod vSwitches in Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/increase-pod-vswitches-in-a-terway-cluster)
- [ACK — Use deployment sets with node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-for-associating-deployment-sets-with-node-pools)
- [ACK — Auto-repair nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-repair)
- [ACK — Auto Mode system node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/system-node-pool)
- [ACK — Add existing ECS instances to a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/add-existing-ecs-instances-to-an-ack-cluster)
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Disruptions and Pod Disruption Budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — StorageClasses / Volume Binding Modes](https://kubernetes.io/docs/concepts/storage/storage-classes/)

**Lưu ý phiên bản:** YAML Deployment, PDB và HPA sử dụng API Kubernetes phổ biến; các tính năng nâng cao như `minDomains`, quản lý Terway theo node pool, IP prefix hoặc mode Auto Scaling phụ thuộc bản Kubernetes/ACK. Các YAML fragment không phải tài nguyên có thể `kubectl apply` độc lập. Thực hiện bài tập trên account test trước khi triển khai production.

**Kết luận:** Một kiến trúc ACK có khả năng mở rộng và chịu lỗi không bắt đầu bằng việc tăng số replica, mà bằng **thiết kế node pools đủ nguồn lực, chọn instance types phù hợp, trải worker qua nhiều AZ, lập lịch Pod theo topology, giữ headroom và bảo vệ dữ liệu khi node bị thay thế**. Khi kết hợp đúng VPC/vSwitch/Terway, HPA với node scaling, PDB/readiness, giám sát và kiểm thử mất node/AZ, đội vận hành mới có cơ sở chứng minh cả hiệu năng, độ sẵn sàng và tổng chi phí.
