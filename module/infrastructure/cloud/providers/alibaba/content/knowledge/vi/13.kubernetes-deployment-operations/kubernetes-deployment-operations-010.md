# Nâng cấp cluster, node drain và bảo trì không gián đoạn trên Alibaba Cloud ACK

## 1. Bài toán thực tế và mục tiêu

Ứng dụng Orders chạy trên **Alibaba Cloud Container Service for Kubernetes (ACK)**. Đội Platform cần nâng Kubernetes lên phiên bản còn được hỗ trợ, vá lỗi bảo mật cho các ECS worker nodes và thay operating system image cho một node pool. Hệ thống vẫn đang tiếp nhận yêu cầu đặt hàng, thanh toán, ghi log và xử lý tác vụ nền. Nếu bảo trì bằng cách khởi động lại đồng thời mọi node, Pod có thể bị ngắt, request thất bại, dữ liệu trên disk tạm mất hoặc cluster không còn đủ capacity.

Kế hoạch an toàn phải tách hai câu hỏi:

1. **Nâng cấp cái gì?** Control plane, kubelet/container runtime trên worker nodes, operating system/system disk, add-on hay bản thân ứng dụng.
2. **Ứng dụng chịu được gián đoạn nào?** Số replica khỏe tối thiểu, thời gian dừng xử lý một request, tính nhất quán dữ liệu, ngưỡng lỗi, khả năng khôi phục và mức tài nguyên dự phòng.

Trong chương **Triển khai và vận hành Kubernetes** thuộc module **CLOUD_PROVIDERS_ALIBABA**, bài học tập trung vào ACK managed cluster, ECS node pools, PodDisruptionBudget (PDB), `cordon`/`drain`/`uncordon`, maintenance window, kiểm chứng sau nâng cấp và xử lý sự cố. Nội dung kết nối với VPC, ECS, ALB, RAM, RDS, OSS/NAS, giám sát và tối ưu chi phí.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

- Phân biệt nâng cấp control plane, node pool **in-place**, thay system disk, thay node pool mới và cập nhật ứng dụng.
- Kiểm tra compatibility, API deprecation, add-on, runtime, OS, quota, dữ liệu và đường kết nối trước khi nâng cấp.
- Dùng `kubectl cordon`, `kubectl drain` và `kubectl uncordon` đúng ý nghĩa và rủi ro.
- Thiết kế Deployment đa replica/đa AZ, readiness, graceful shutdown và PDB để bảo trì có kiểm soát.
- Nâng cấp ACK theo thứ tự **control plane → node pools** và quan sát từng batch, không triển khai thay đổi nghiệp vụ song song.
- Xác định khi nào **không thể** cam kết zero downtime và vì sao **không hỗ trợ downgrade** control plane/kubelet/container runtime.
- Viết runbook preflight, canary, go/no-go, pause, recovery và hậu kiểm có tiêu chí cụ thể.
- Xử lý đặc thù StatefulSet, cloud disk theo AZ, NAS, `emptyDir`, `hostPath`, long-running connections và job đang chạy.

**Khái niệm cần nhớ:** *Không gián đoạn* là **mục tiêu dịch vụ được kiểm chứng qua SLO và load test**, không phải thuộc tính tự xuất hiện khi bật tính năng managed upgrade. Một cluster hoàn thành nâng cấp về mặt hạ tầng vẫn có thể làm ứng dụng lỗi nếu chỉ có một Pod, thiếu node dự phòng hoặc ứng dụng không xử lý shutdown đúng.

## 2. Bản đồ bảo trì: mỗi loại thay đổi có phạm vi riêng

```text
Người dùng
  |
 DNS / ALB / Ingress
  |
 Service -> Pods trên ACK worker nodes (ECS)
                |
                +-- container runtime + kubelet + node OS
                +-- CNI / CSI / logging / monitoring add-ons
                +-- PV/PVC -> ESSD / NAS
                +-- RDS / OSS / queue / dịch vụ phụ thuộc

ACK managed control plane:
  API Server / Scheduler / Controller Manager / etcd
```

| Tác vụ | Thành phần được thay đổi | Ảnh hưởng có thể xảy ra | Điều kiện phòng ngừa |
| --- | --- | --- | --- |
| Nâng cấp **control plane** | API server và các thành phần Kubernetes do ACK quản lý | Kết nối API gián đoạn ngắn, controllers/webhooks/CI cần retry | Kiểm tra API compatibility, freeze deploy, chạy precheck |
| Nâng cấp **node pool in-place** | Kubelet/container runtime trên ECS hiện tại | Thành phần node được cập nhật; thường không thay disk/drain Pod | Kiểm tra sức khỏe node, runtime, compatibility và workload |
| Nâng cấp **node pool bằng thay system disk** | System disk/OS + tái khởi tạo node | ACK drain Pod, system disk data bị xóa, node trở lại với cấu hình node pool | PDB, dự phòng capacity, snapshot, tách dữ liệu khỏi system disk |
| **Change Operating System** node pool | OS image và system disk | Cần drain/thay system disk theo batch | Đọc OS release notes, data backup, node labels/taints |
| Tạo **node pool mới rồi chuyển workload** | Worker capacity mới, dịch chuyển Pod | Hai pool cùng tồn tại, có thể phát sinh chi phí kép | Scheduling, labels, quota, từng batch, rollback placement |
| Upgrade **add-on** | CNI, CSI, CoreDNS, Ingress controller, monitoring | Mạng, DNS, storage, ingress có thể ảnh hưởng dịch vụ | Compatibility matrix, thứ tự phụ thuộc và riêng từng đợt |
| **Rolling update ứng dụng** | Container image và cấu hình Deployment/StatefulSet | Pod được thay phiên bản, request/state cần xử lý | Readiness, maxSurge/maxUnavailable, migration tương thích |

**Phân biệt quan trọng:** `kubectl drain` chỉ di chuyển/evict Pod khỏi node và đánh dấu node không thể schedule thêm. Nó **không nâng cấp phiên bản Kubernetes**, **không tự sửa disk** và **không trực tiếp tạo node mới**. Các thao tác upgrade thực tế phải chạy qua ACK Console/API hoặc quy trình vận hành được hỗ trợ.

## 3. Chính sách phiên bản và giới hạn không thể rollback

Theo tài liệu ACK được cập nhật cuối tháng 10/2026:

- Control plane phải nâng tuần tự qua các **minor versions được hỗ trợ**, theo đường nâng cấp Console cho phép; không nhảy nhiều minor versions tùy ý ở bước điều khiển.
- **Không hỗ trợ downgrade/rollback** control plane, kubelet hoặc container runtime sau nâng cấp. Có thể rollback **ứng dụng hoặc cấu hình workload**, nhưng không đồng nghĩa hạ phiên bản Kubernetes.
- Các ACK managed clusters dùng Kubernetes **1.30 trở lên** được áp dụng chính sách từ **07/07/2026**: control plane có thể cao hơn kubelet thấp nhất tối đa **hai minor versions**. Ví dụ control plane 1.32 có thể cùng tồn tại tạm thời với kubelet 1.30, trong phạm vi được ACK cho phép.
- Với chính sách trên, node pool có thể nâng kubelet **trực tiếp lên phiên bản control plane** khi chức năng hỗ trợ, không cần lần lượt qua mỗi minor version trung gian. Điều này **không** cho phép vượt quá bảng compatibility/version skew.
- Phiên bản Kubernetes cũ hết hỗ trợ khiến thiếu bản vá và có thể thuộc chính sách nâng cấp bắt buộc của ACK; theo dõi thông báo bảo trì và version guide.

| Tình huống | Cách xử lý |
| --- | --- |
| Control plane đang 1.30, target 1.31 | Chạy precheck, nâng 1.30 → 1.31 nếu ACK hỗ trợ |
| Control plane 1.30, target 1.32 | Nâng tuần tự qua minor trung gian theo Console; hậu kiểm sau từng lần |
| Cluster 1.32, kubelet node thấp nhất 1.30 | Trong phạm vi skew mới của ACK managed 1.30+, nhưng cần nâng node pools sớm |
| Cluster đã lên 1.32 nhưng muốn quay về 1.31 | **Không có nút rollback/downgrade**; phải xử lý ứng dụng hoặc dựng cụm mới đúng thiết kế nếu thật sự cần |
| Node pool upgrade bị lỗi một phần | Giữ trạng thái, đọc task logs, không giả định mọi node đã nâng xong |

### 3.1. Những nâng cấp buộc phải xử lý runtime/OS

- Kubernetes **1.24+** không hỗ trợ Docker như runtime tích hợp; một số đường nâng cấp từ cluster cũ yêu cầu **migrate Docker → containerd**.
- Từ ACK Kubernetes **1.30**, một số OS cũ như **CentOS và Alibaba Cloud Linux 2** không được hỗ trợ theo hướng dẫn ACK. Việc đổi OS đòi **thay system disk**.
- Windows node pools, GPU drivers, ContainerOS và tùy biến kernel/containerd có giới hạn riêng. Không áp dụng một runbook Linux ECS chung cho mọi loại node.

**Nguyên tắc:** chọn phiên bản đích dựa trên **support policy + release notes + compatibility**, không chỉ theo nút “Upgrade” xuất hiện trên Console.

## 4. Kiến trúc mục tiêu: Orders API phục vụ đa AZ khi một node bảo trì

Giả sử ứng dụng Orders chạy trong ACK managed Pro, qua ALB Ingress:

```mermaid
flowchart TB
    U["Client HTTPS"] --> ALB["ALB / Ingress / health checks"]
    subgraph CLUSTER["ACK managed Pro — Region R"]
      CP["ACK managed control plane"]
      subgraph ZA["AZ A"]
        A1["ECS node A1 — Orders Pod 1"]
        A2["ECS node A2 — Orders Pod 2"]
      end
      subgraph ZB["AZ B"]
        B1["ECS node B1 — Orders Pod 3"]
        B2["ECS node B2 — Orders Pod 4"]
      end
      ALB --> A1
      ALB --> A2
      ALB --> B1
      ALB --> B2
    end
    A1 --> DB["RDS HA / OSS / NAS"]
    B1 --> DB
```

Mục tiêu bảo trì: chỉ drain một node tại một thời điểm trong lab, giữ ít nhất ba replica `Ready`, chờ Pod thay thế healthy trước node tiếp theo, và không làm mất request/dữ liệu đang xử lý.

**Sơ đồ là mục tiêu, không phải kết quả mặc định.** Scheduler có thể xếp hai Pod cùng node hoặc cùng AZ nếu thiếu capacity/constraints. ALB không tự hiểu ứng dụng đã hoàn tất giao dịch chỉ vì TCP kết nối; cần readiness, connection draining và logic nghiệp vụ.

### 4.1. Điều kiện năng lực dự phòng

Giả sử mỗi Pod có `requests.cpu=500m`, `requests.memory=512Mi`; để di chuyển một Pod, các node còn lại phải có đủ **allocatable** CPU/memory, IP/ENI, quota disk attach, scheduling/taints và vùng đặt Pod phù hợp.

```text
Tải ứng dụng cần phục vụ trong maintenance:
  = request_rate thực tế × tài nguyên trung bình / request

Capacity khỏe khi drain một node:
  = tổng capacity của các Pod Ready còn lại
  + capacity của Pod thay thế sau khi khởi động

Nếu capacity khỏe < nhu cầu tải -> tăng replica/node trước khi drain
```

Không dùng tỷ lệ CPU trung bình 30% để kết luận có thể drain 50% node: cần xét peak traffic, memory, network, conn pool RDS, Pod startup, node selectors và failure domain.

## 5. Các thành phần ứng dụng giúp bảo trì ít gián đoạn

### 5.1. Replica, readiness, graceful shutdown

Ứng dụng cần có nhiều Pod, readiness probe phản ánh khả năng **nhận request mới**, và quy trình dừng để xử lý request đang chạy. Ví dụ Deployment mẫu:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-lab
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 90
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: registry.example.invalid/orders/api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
          startupProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 24
```

Đây là **manifest minh họa**: tên namespace, image và endpoint `/ready`/`/health` phải được triển khai thật trước khi áp dụng. Domain `.invalid` không phải registry hoạt động. `topologySpreadConstraints` có thể khiến Pod Pending nếu AZ còn lại không có node đủ tài nguyên; cần tạo đúng node pools/vSwitch ở nhiều AZ trước.

**Readiness** trả false khi app chưa thể nhận request; **liveness** phát hiện process bị kẹt cần restart; **startupProbe** tránh khởi động chậm bị liveness giết quá sớm. Các probe cần kiểm tra logic riêng, không biến một DB timeout ngắn thành liveness failure khiến mọi Pod đồng loạt restart.

### 5.2. Graceful termination và ALB

Khi Kubernetes evict Pod, kubelet gửi tín hiệu kết thúc theo lifecycle: chạy `preStop` nếu có, gửi SIGTERM tới process, rồi ép dừng khi hết `terminationGracePeriodSeconds`. App phải ngừng nhận request mới, hoàn tất hoặc checkpoint request đang xử lý, đóng kết nối, flush log và thoát trong thời gian cho phép.

```text
Eviction được chấp thuận
  -> Pod Terminating / EndpointSlice giảm khả năng nhận traffic
  -> ALB/Ingress và kube-proxy cập nhật backend (không tức thời tuyệt đối)
  -> Ứng dụng thực hiện graceful shutdown, drain connections
  -> Container exit, disk unmount nếu cần
  -> Pod thay thế Ready, backend mới có traffic
```

Không dùng một lệnh `sleep 30` làm bằng chứng zero downtime. Nếu cần `preStop`, hãy dùng hook đúng ứng dụng (ví dụ gọi endpoint drain nội bộ) rồi chờ đủ cho backend routing propagation, không kéo dài vô hạn. Với WebSocket/gRPC, streaming hoặc request dài, kiểm tra idle timeout và connection draining của ALB/Ingress; Pod không thể giữ mãi kết nối vượt grace period.

## 6. PodDisruptionBudget: điều kiện để eviction được phép

**PDB** giới hạn số Pod thuộc workload có thể cùng bị gián đoạn vì **voluntary disruption**, chẳng hạn node drain phục vụ bảo trì. PDB **không nhân bản Pod**, không tự tạo node, không ngăn mất điện/AZ failure và không thay thế rolling-update policy của Deployment.

Ví dụ Orders có bốn replica và muốn ít nhất ba Pod sẵn sàng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders-lab
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders-api
```

| Trạng thái | Ý nghĩa |
| --- | --- |
| 4 replicas, 4 `Ready`, `minAvailable=3` | Thông thường cho phép tối đa **một** Pod khỏe bị evict tại thời điểm đó |
| 4 replicas, chỉ 3 `Ready` | Không còn budget cho eviction thêm một Pod khỏe; drain có thể chờ |
| 1 replica, `minAvailable=1` | Không có khả năng bảo trì tự nguyện mà vẫn giữ Pod; drain có thể bị chặn |
| 3 replicas quorum, `minAvailable=2` | Giữ tối thiểu hai replica, nhưng vẫn cần logic quorum/state replication đúng |
| Pod không `Ready` và `AlwaysAllow` | Có thể evict Pod lỗi dù budget của Pod khỏe không cho phép; giúp drain không kẹt vì Pod bất thường |

`unhealthyPodEvictionPolicy: AlwaysAllow` chỉ tác động tới **Pod đang không khỏe** theo khả năng Kubernetes version, không cho phép bỏ qua PDB để evict Pod khỏe. Nếu cluster dùng version cũ không hỗ trợ field, kiểm tra API server/feature trước khi áp dụng.

### 6.1. Kiểm tra budget trong vận hành

```bash
kubectl get pdb -A
kubectl describe pdb orders-api-pdb -n orders-lab
kubectl get deploy orders-api -n orders-lab
kubectl get pods -n orders-lab -l app=orders-api -o wide
```

Xem `Allowed disruptions`, `Current healthy`, `Desired healthy`, `Expected pods` trên PDB. **Budget bằng 0 là tín hiệu dừng drain**, không phải lỗi phải sửa bằng `--force` ngay.

### 6.2. PDB không sửa được mọi đường gián đoạn

Kubernetes Deployment rolling upgrade trực tiếp có cách điều khiển availability bằng `maxSurge`/`maxUnavailable` và **không phải một eviction luôn bị PDB điều khiển**. Cần cấu hình cả hai. Một Pod bị OOM, node chết bất ngờ hay AZ ngừng hoạt động không được PDB “chặn” trước; PDB chỉ giới hạn một số hành động gián đoạn có chủ đích.

## 7. Preflight trước khi nâng cấp ACK cluster

### 7.1. Thu thập inventory

| Nhóm | Thông tin cần chốt | Câu hỏi go/no-go |
| --- | --- | --- |
| Cluster | Cluster ID/Region/edition, current Kubernetes version, target version, maintenance window | Có quyền và phiên bản hỗ trợ không? |
| Nodes | Node pools, số lượng/AZ, kubelet/runtime/OS, GPU và addon đặc biệt | Có đủ capacity khi mất một node/pool batch không? |
| Pod placement | Replica, resource requests, topology spread, taints/affinity, priority | Pod sau eviction có node đích khả dụng không? |
| PDB | `minAvailable`/`maxUnavailable`, allowed disruptions | Có PDB nào bằng 0 hoặc chặn drain vô hạn không? |
| Networking | Terway/Flannel, ENI, vSwitch IP, Ingress/ALB, CoreDNS, NetworkPolicy | CNI và routing còn tương thích với target version? |
| Storage | CSI version, ESSD AZ, NAS mount, local `hostPath`/`emptyDir` | Có dữ liệu không thể tái tạo trên system disk không? |
| APIs/add-ons | Deprecated/removed APIs, CRDs, admission webhooks, controllers | Có manifest/plugin gọi API đã bỏ không? |
| Security | RAM/RBAC, certificates, KMS, registry images và vulnerability policy | Có mất quyền hay không thể pull image sau restart? |
| Backup | Manifest, secrets theo chính sách, PV snapshots, DB backup và restore test | Có checkpoint hợp lệ và người chịu trách nhiệm không? |
| Observability | ALB 5xx/p95, Pod Ready, kube errors, DB connections, alerts | Có số liệu baseline và ngưỡng dừng? |

### 7.2. Lệnh kiểm tra ban đầu

Các lệnh chỉ đọc trong đúng kubeconfig/context của cluster:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get deploy,statefulset,daemonset -A
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get pvc -A
kubectl get pv
kubectl get apiservices
kubectl get crd
kubectl get events -A --sort-by=.lastTimestamp
```

Không xuất toàn bộ Kubernetes Secrets, kubeconfig token, thông tin tài khoản RAM hay AccessKey vào tài liệu sự cố không được bảo vệ. Lưu manifest/bản sao chính sách vào hệ quản lý cấu hình có quyền và retention thích hợp, không upload dữ liệu Production vào bucket public.

### 7.3. Kiểm tra API deprecation và add-on

ACK **precheck** phát hiện một phần deprecated APIs và add-on không tương thích, nhưng **không kiểm chứng hết tất cả ứng dụng**. Cần soát:

- CI/CD manifests, Helm charts, GitOps repos, webhooks, custom controllers và CRDs.
- API đã bị removed trong Kubernetes target; thay manifest trước khi control plane nâng phiên bản.
- CoreDNS, kube-proxy, CNI, CSI, ALB Ingress controller, cert-manager, monitoring/logging, service mesh.
- Docker runtime legacy khi nâng lên 1.24+, OS CentOS/Alibaba Cloud Linux 2 khi đi tới 1.30+.
- Image binary/Kubernetes client libraries còn tương thích với API mới, TLS và RBAC.

**Add-on upgrade phải theo ma trận tương thích và thứ tự phụ thuộc của từng phiên bản ACK.** Ví dụ nhóm storage có `storage-operator`, `csi-plugin`, `csi-provisioner`; không tự nâng cả ba theo thứ tự ngẫu nhiên hoặc mặc định control plane upgrade sẽ tự nâng mọi add-on.

### 7.4. Dữ liệu và tài nguyên dự phòng

Kiểm tra hệ thống không dùng `hostPath` trên system disk để lưu thông tin duy nhất; có kế hoạch snapshot/backup cho PV và database. Trước disk replacement, backup system disk nếu cần giữ trạng thái. Đặt sẵn node capacity/vSwitch IP để có thể di chuyển Pod; với stateful volume, kiểm tra AZ/topology và thời gian attach/detach.

## 8. Lập maintenance window, trách nhiệm và ngưỡng dừng

Một đợt nâng cấp phải có runbook được phê duyệt:

| Thời điểm minh họa | Hoạt động | Owner | Bằng chứng |
| --- | --- | --- | --- |
| T-7 ngày | Review version/release notes, precheck Staging, thử API deprecations | Platform + App | Risk register, compatibility checklist |
| T-2 ngày | Load test, diễn tập drain, backup/restore, kiểm tra SLO | SRE + Data | Kết quả rehearsal và recovery |
| T-1 ngày | Chốt node pool, quota, PDB, change freeze và dashboard | Incident lead | Go/no-go checklist |
| T0 | Nâng control plane một minor theo Console | Platform | ACK task history, API/Pod health |
| T+ | Canary node pool hoặc chọn node đầu tiên | SRE | Batch 1 PASS, Pods Ready |
| T++ | Nâng các batch tiếp theo, giám sát giữa các batch | SRE + App | Metric đạt ngưỡng từng giai đoạn |
| Kết thúc | Hậu kiểm API, workload, CSI/CNI, security và cost | Platform + QA | Biên bản hoàn tất |

Thời điểm là ví dụ, không phải cam kết ACK hoàn thành trong khoảng đó. Khoảng bảo trì phải dựa vào số node, snapshot duration, drain timeout, độ dài request, khả năng scale và phê duyệt nghiệp vụ.

**Nguyên tắc nhất quán:** không đồng thời upgrade cluster, deploy ứng dụng, thay DB schema, đổi ingress và rotate secret trong một cửa sổ nếu không có lý do/chấp thuận đặc biệt. Khi lỗi xảy ra, một thay đổi tại một thời điểm giúp khoanh vùng nguyên nhân.

### 8.1. Go/no-go

Chỉ bắt đầu khi: cluster healthy, capacity đủ, PDB cho phép, backup mới và đã test restore, precheck không còn blocker, release notes được đọc, chủ hệ thống xác nhận và dashboard có người theo dõi trực tiếp.

Nếu báo cáo có warning về deprecated API, hostPath, disk/cgroup/runtime hoặc add-on: không tự chọn **Ignore Warnings** để vượt qua. Phải giải thích tác động, chấp nhận rủi ro hoặc khắc phục trước.

## 9. Nâng cấp ACK control plane qua Console

Theo hướng dẫn ACK managed hiện hành:

1. Mở **ACK Console → Clusters**, chọn đúng Region và cluster.
2. Vào **Operations → Upgrade Cluster**.
3. Xem **Destination Version** mà ACK cho phép, đối chiếu support policy và release notes.
4. Mở tab **Control Plane Upgrade**, chạy **Precheck**; xử lý `Abnormal` và deprecated APIs trước khi nhấn nâng.
5. Freeze hoạt động rollout/GitOps, node scaling và thay đổi tài nguyên cluster trong cửa sổ nâng cấp theo hướng dẫn.
6. Chạy **Upgrade** theo Console và theo dõi task status/history.
7. Khi hoàn tất, kiểm tra API Server/core components, thử gọi `kubectl`, tạo Pod thử nghiệm và chạy smoke test ứng dụng.
8. Nếu cần tiếp tục tới minor version sau, lặp lại từ precheck sau khi cluster đã ổn định.

**Control plane do ACK quản lý** thường được nâng theo rolling procedure và các Pod đang chạy không bị dừng chỉ vì API server khởi động lại. Tuy nhiên ứng dụng phụ thuộc liên tục vào Kubernetes API, operator, CI/CD và admission webhook có thể gặp lỗi timeout hoặc watch reconnect; chúng cần retry/backoff.

### 9.1. Vì sao phải nâng control plane trước node pool?

Nâng kubelet lên phiên bản mới hơn control plane có thể vi phạm compatibility/skew policy. Trình tự **control plane → node pools** giúp ACK quản lý phiên bản. Từ chính sách ngày 07/07/2026, cụm managed chạy Kubernetes 1.30+ có thể lệch tới hai minor versions trong giai đoạn chuyển tiếp có giới hạn, nhưng không được coi đó là trạng thái nên duy trì mãi.

### 9.2. Hậu kiểm control plane

```bash
kubectl version
kubectl get nodes
kubectl get --raw /readyz
kubectl get pods -n kube-system
kubectl get apiservices
kubectl get events -A --sort-by=.lastTimestamp
```

`/readyz` có thể yêu cầu quyền RBAC phù hợp; nếu bị `Forbidden` thì không khẳng định control plane hỏng. Ngoài trạng thái API, cần kiểm tra **Pods có được tạo/schedule bình thường**, DNS có phân giải, CSI còn mount volume, ingress còn nhận request và application SLO.

## 10. Nâng cấp node pool: in-place khác thay system disk

ACK node pool hỗ trợ các phương pháp tùy version/node family:

| Khía cạnh | In-place upgrade | Upgrade by replacing system disk |
| --- | --- | --- |
| Mục tiêu | Cập nhật kubelet/runtime hoặc thành phần trên node tại chỗ | Tái khởi tạo node bằng OS/system disk image mục tiêu |
| ECS instance identity | Giữ node/instance | Theo cơ chế ACK, thường giữ node name, instance ID và IP |
| System disk | Không thay disk | **Thay disk, xóa dữ liệu system disk cũ** |
| Data disk đính kèm riêng | Không tự thay | Theo hướng dẫn ACK, data disk không bị xóa bởi thao tác thay system disk |
| Pod handling | Pod thường tiếp tục chạy trong thao tác nâng tại chỗ được hỗ trợ | **Drain/evict** sang node khỏe rồi thay disk |
| Config chỉnh tay trên node | Có thể bị ghi đè ở phần ACK-managed | Node tái khởi tạo từ **node pool config**, chỉnh tay có thể mất |
| Thời gian gián đoạn | Thường thấp hơn, nhưng vẫn phải kiểm tra runtime/app | Tùy drain, snapshot, Pod start và thời gian batch |
| Rủi ro chính | Version mismatch, custom runtime/kubelet settings | HostPath/data loss, PDB blocking, không đủ capacity |

**Không gọi thao tác disk replacement là “tạo ECS instance mới”**: tài liệu ACK mô tả thao tác này thường giữ instance ID/IP và thay system disk. **Tạo node pool mới** ở phần sau mới là một chiến lược thay capacity với các ECS mới.

### 10.1. Các quy tắc node pool trước nâng cấp

- Chuyển orphan/unmanaged nodes vào node pool phù hợp nếu cần được ACK nâng cấp thống nhất.
- Kiểm tra software repo/OS image nếu đã tùy chỉnh: cơ chế upgrade có thể dùng package manager và cần kết nối.
- Không sửa tay các thư mục Kubernetes/container runtime như `/var/lib/kubelet`, `/etc/kubernetes`, `/var/lib/containerd` ngoài quy trình được ACK hỗ trợ.
- Kiểm tra ContainerOS, cgroup v2, GPU/NVIDIA driver và node lifecycle tùy phiên bản.
- Kiểm tra dữ liệu `emptyDir`, `hostPath`, local logs và temporary build artifacts trước khi node bị drain hoặc thay disk.

## 11. Cấu hình upgrade batch và canary node

Trong **ACK → Operations → Upgrade Cluster → Node Pool Upgrade**:

1. Chọn node pool và chạy **Precheck** về node status, disk, network, runtime, OS và quota.
2. Chọn **Update Nodes**: nâng một số node trước để canary, hoặc toàn bộ nếu đã kiểm chứng.
3. Chọn **In-place** hoặc **Replace System Disk** theo compatibility; cân nhắc snapshot trước thay disk.
4. Chọn **Maximum Number of Nodes per Batch** nhỏ, đặc biệt với workload critical.
5. Chọn chính sách tự động pause/interval và khoảng giữa các batch để quan sát metric.
6. Theo dõi từng batch, không tiếp tục khi Pods chưa Ready hoặc SLO vượt ngưỡng.
7. Sau khi node pool đã nâng, kiểm tra kubelet/runtime version và việc tạo Pod mới.

Tài liệu upgrade manual mô tả số node nâng từng batch có thể tăng dần **1 → 2 → 4 → ...** tới giới hạn đã cấu hình; nếu đặt max concurrency 4, trình tự có thể là `1,2,4,4,...`. **Đây là chính sách ACK theo phiên bản**, không phải lời khuyên nhất thiết phải nâng 4 node cùng lúc. Với ngân sách lỗi thấp, chọn max nodes phù hợp với PDB, AZ và dự phòng capacity.

### 11.1. Ví dụ xác định batch size

Giả sử cụm có 6 ECS nodes, 3 ở mỗi AZ, ứng dụng Orders có 4 replica, PDB `minAvailable:3`, ngoài ra còn Ingress, CoreDNS và workers khác. Batch tối đa an toàn **không suy ra trực tiếp từ 6 node**: nếu hai Pod Orders nằm chung một node, drain node đó có thể cần hai disruptions, vượt budget 1; PDB sẽ chờ.

Quy trình: kiểm tra placement → tăng replicas/spread nếu cần → chọn một node canary ít rủi ro → drain/upgrade → đo SLO → mới quyết định batch tiếp theo.

### 11.2. 30 phút drain timeout

Theo tài liệu ACK, **disk replacement upgrade** thường có thời hạn chờ drain mặc định **30 phút**; nếu Pod không thể evict/migrate trong khoảng này, ACK kết thúc hoặc báo thất bại cho tác vụ để bảo vệ tính ổn định. Đây **không phải bảo đảm** mọi Pod có thể hoàn tất request dài 30 phút; PDB, `terminationGracePeriodSeconds` và thời gian chờ storage có thể khiến drain kẹt sớm hoặc muộn theo phương án cụ thể.

## 12. Cordon, drain và uncordon: quy trình bảo trì node thủ công

### 12.1. Phân biệt ba lệnh

| Lệnh | Tác dụng | Điều không làm |
| --- | --- | --- |
| `kubectl cordon NODE` | Đặt node **Unschedulable**, ngăn Pod thông thường mới được schedule lên đó | Không xóa/evict Pod đang chạy |
| `kubectl drain NODE` | Cordon và yêu cầu eviction các Pod phù hợp, chờ graceful termination | Không evict DaemonSet/mirror Pods theo cách thường; không nâng node |
| `kubectl uncordon NODE` | Đặt node **Schedulable** trở lại | Không đảm bảo Pod cũ tự quay về node, không tự rollback workload |

### 12.2. Runbook an toàn trên một node lab

**Điều kiện tiên quyết:** cluster đúng kubecontext, node là node lab được phép, đủ replica/capacity ở node khác, PDB cho phép disruption, không có dữ liệu `hostPath` hoặc `emptyDir` phải giữ, đã biết người phụ trách và phương án dừng.

```bash
# Thay NODE_NAME bằng tên chính xác từ kubectl get nodes.
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
kubectl get pdb -A

# Chỉ ngăn Pod mới lên node; Pod cũ vẫn chạy.
kubectl cordon NODE_NAME
kubectl get nodes

# Evict Pod từ từ, tôn trọng Eviction API và PodDisruptionBudget.
# --ignore-daemonsets không có nghĩa xóa DaemonSet Pods.
kubectl drain NODE_NAME --ignore-daemonsets --timeout=30m

# Sau khi bảo trì node đã xong và xác nhận Ready:
kubectl get nodes
kubectl uncordon NODE_NAME
```

**Không đặt `--force`, `--disable-eviction`, `--delete-emptydir-data` vào lệnh mặc định.** `--force` cho phép xử lý một số Pod unmanaged; `--disable-eviction` bỏ qua Eviction API/PDB và có thể làm dịch vụ mất khả dụng; `--delete-emptydir-data` chấp nhận mất dữ liệu `emptyDir`. Chỉ sử dụng sau khi có đánh giá cụ thể ở môi trường được phép.

Nếu drain báo lỗi do Pod unmanaged hoặc `emptyDir`, **dừng và xác định chủ workload**, sao lưu/migrate dữ liệu trước; không cố “cho qua” bằng flags phá an toàn.

### 12.3. Các trường hợp đặc biệt

- **DaemonSet Pods:** ví dụ CNI, CSI, logging agent. `--ignore-daemonsets` cho phép drain hoàn tất mà không trực tiếp xóa các Pod này; chúng tiếp tục trên node cho đến bước bảo trì.
- **Static/mirror Pods:** không bị delete bởi kubectl drain theo cơ chế thông thường.
- **Standalone Pods:** Pod không có ReplicaSet/Deployment/StatefulSet/Job controller có thể làm drain từ chối; xóa Pod có thể mất workload vĩnh viễn nếu không có controller tái tạo.
- **Pod dùng `emptyDir`:** dữ liệu sẽ mất khi Pod bị evict/recreate; có thể là cache hoặc file nghiệp vụ, phải phân loại trước.
- **Pod có finalizer hoặc graceful shutdown rất dài:** có thể kéo thời gian drain vượt maintenance window.
- **PDB Allowed disruptions = 0:** eviction sẽ chờ/retry; đây thường là bảo vệ có chủ đích, không phải API hỏng.

## 13. Bảo trì node qua ACK Console thay vì sửa ECS trực tiếp

ACK quản lý mối quan hệ node ↔ node pool ↔ ECS. Đối với node được ACK quản lý, ưu tiên:

1. **ACK Console → Clusters → Nodes → Nodes hoặc Node Pools**.
2. Chọn node, xem **Node status**, Pods, Resource Allocation và event.
3. Dùng thao tác **Drain / Set Node Schedulability** trong phạm vi sản phẩm hỗ trợ.
4. Chờ Pods được di chuyển và ứng dụng healthy; sau đó mới thực hiện hành động bảo trì thực tế theo ACK.
5. Nếu cần **Remove Node**, dùng ACK Console với lựa chọn Drain Node/Release ECS Instance sau khi xét dữ liệu và phí.

**Không tự xóa ECS của node ACK trong ECS Console hoặc gọi API release độc lập** khi vẫn thuộc node pool: có thể làm cluster mất node bất ngờ, ảnh hưởng Pod/PV và khiến ACK tạo ECS thay thế ngoài kế hoạch. **Remove Node + Release ECS Instance** là thao tác phá hủy compute (và có thể cả data disks) theo tùy chọn; không dùng cho một cuộc diễn tập drain đơn thuần.

Nếu đã `cordon` node nhưng chưa hoàn tất bảo trì, không quên trạng thái `SchedulingDisabled` kéo dài khiến Pod mới Pending hoặc autoscaling thay đổi.

## 14. Stateful workloads, jobs và kết nối dài khi drain

### 14.1. Cloud disk theo AZ, NAS qua VPC

**Cloud disk / ESSD:** PV/PVC `ReadWriteOnce` thường gắn vào node trong cùng AZ với disk. Khi Pod bị evict và scheduler chỉ tìm thấy node khác AZ, Pod có thể Pending với **volume node affinity conflict**. `WaitForFirstConsumer` giải quyết placement cho **volume được tạo lần đầu**, không di chuyển disk đã tồn tại qua AZ.

**NAS NFS:** nhiều Pod có thể dùng `ReadWriteMany` qua mount target trong VPC. Dù NAS chia sẻ được giữa AZ theo loại file system, vẫn cần route, DNS, permission group và POSIX UID/GID. NFS mount bị gián đoạn có thể khiến process chờ I/O; đừng coi trạng thái Pod `Running` là I/O thành công.

### 14.2. StatefulSet và quorum

Với database/message broker tự quản lý:

- Kiểm tra thứ tự eviction, quorum và replication lag. Ba replica với quorum hai chỉ có thể chấp nhận một replica không sẵn sàng theo thiết kế tương ứng.
- Không scale-in node pool khi chỉ có một bản dữ liệu trên local disk.
- Có snapshot/backup application-consistent, không dựa đơn thuần vào snapshot crash-consistent của cloud disk khi database đang ghi.
- Trước drain, chuyển leader nếu ứng dụng hỗ trợ, kiểm tra replica lag; tránh cùng lúc drain nhiều AZ hoặc nhiều members của một quorum.

### 14.3. Batch Jobs và CronJobs

Một Job đang xử lý file lớn có thể mất tiến độ khi Pod bị evict. Job controller có thể tạo Pod mới nhưng không tự khôi phục checkpoint bên trong process. Thiết kế:

- Checkpoint và state bền vững trên OSS/RDS/NAS.
- Idempotency key để retry không tạo kết quả trùng.
- `activeDeadlineSeconds`, retry/backoff và giám sát thất bại phù hợp.
- Nếu có `CronJob`, xác nhận lần chạy không bị trùng khi control plane/watch bị gián đoạn.
- Chọn thời điểm bảo trì sau khi job quan trọng đã hoàn tất hoặc được pause theo ứng dụng.

### 14.4. Cache và dữ liệu `emptyDir`

`emptyDir` và `hostPath` trên system disk không phải nơi lưu bản duy nhất của hóa đơn, message queue hoặc database. Disk replacement sẽ xóa nội dung system disk. Nếu dữ liệu là cache tái tạo được, runbook có thể chấp nhận mất cache và đo thời gian warm-up; nếu dữ liệu không tái tạo, phải migrate trước.

## 15. Ingress, ALB và trải nghiệm người dùng trong maintenance

Một Pod bị evict không nên nhận **request mới** sau khi đã mất readiness; tuy nhiên cập nhật EndpointSlice, kube-proxy và ALB/Ingress controller có thể có độ trễ. Người dùng còn gặp:

- Kết nối keep-alive, WebSocket, gRPC stream bị ngắt trước khi app shutdown hoàn tất.
- Client retry tạo đơn hàng hai lần nếu backend đã commit giao dịch nhưng response mất.
- DB pool connections tăng đột biến khi Pod thay thế cùng khởi động.
- 502/503/504 do backend không `Ready` hoặc chưa đăng ký health check.
- Những route dùng `externalTrafficPolicy: Local` có thể bị ảnh hưởng khi backend chuyển node, theo cảnh báo ACK.

**Cần kiểm chứng end-to-end**:

1. Client retry có giới hạn và idempotency token cho request thay đổi trạng thái.
2. Backend stop accepting và drain in-flight requests theo `terminationGracePeriodSeconds`.
3. ALB/Ingress health checks khớp với application readiness và draining behavior.
4. Node/Pod capacity đủ để không vượt DB connection cap, CPU hoặc memory khi restart.
5. Ghi lại 5xx, p95/p99 latency, request loss, consumer lag và RDS errors theo từng batch.

**Không thay DNS public** chỉ vì đổi ECS node trong cùng ALB/Ingress. Đường vào thông thường vẫn trỏ tới ALB; backend membership thay đổi bên trong. Nếu có thiết kế dùng NodePort/SLB trực tiếp, phải kiểm tra mapping và health checks riêng.

## 16. Giám sát trong thời gian bảo trì và ngưỡng dừng

| Nhóm tín hiệu | Theo dõi ở đâu | Phản ứng khi xấu |
| --- | --- | --- |
| Control plane | ACK Upgrade Cluster status, API health, audit/events | Dừng O&M song song, xem task và liên hệ hỗ trợ nếu bị chặn |
| Nodes | `kubectl get nodes`, pool events, kubelet/runtime version | Không chuyển batch khi node còn NotReady |
| Pods | Ready/Available, restart, Pending/CrashLoopBackOff | Kiểm tra events, requests, probes, capacity |
| PDB | `Allowed disruptions`, healthy/current/desired | Không ép drain; sửa điều kiện chặn theo review |
| Ingress/ALB | Healthy target count, HTTP 5xx, p95/p99, connection reset | Pause node pool upgrade và giữ backend cũ khỏe |
| DNS/Network | CoreDNS, CNI, ENI IP, network policy, packet loss | Điều tra add-on và VPC quota |
| Storage | FailedMount, attach/detach, disk latency, NAS I/O | Dừng batch và xác minh PV/PVC/data |
| Dữ liệu | RDS replication lag, write errors, queue depth, file consistency | Không tiếp tục khi có nguy cơ mất dữ liệu |
| Chi phí | Node chạy song song, disk snapshot, EIP/NAT/log | Theo dõi budget/cost allocation |

### 16.1. Ví dụ ngưỡng go/no-go

Đội vận hành có thể quy định (chỉ là **ví dụ**, cần định lượng từ SLO thực):

- Tối thiểu ba Orders Pods `Ready` trong mỗi giai đoạn bảo trì.
- Không có đợt tăng 5xx vượt ngưỡng cảnh báo đã phê duyệt; p95 latency không vượt ngân sách lỗi.
- Không có PVC `Pending`/volume mount error mới, không vượt connection pool limit.
- Không có PDB quan trọng ở trạng thái chặn dự kiến và không có node bị NotReady ngoài phạm vi canary.
- Cửa sổ quan sát sau mỗi batch đủ dài để phát hiện lỗi delayed startup, memory leak và queue lag.

Nếu vượt **một** ngưỡng quan trọng, tạm dừng batch mới, giữ trạng thái hiện tại và đánh giá. **Pause không phải rollback version**: những node đã nâng xong vẫn ở phiên bản mới.

## 17. Auto Upgrade, managed node pool và lịch bảo trì

ACK hỗ trợ **automatic cluster upgrade** để lên kế hoạch theo maintenance window, kiểm tra trước và chạy theo chính sách. Với ACK managed/Auto Mode, một phần node operations cũng được tự động hóa. Tuy nhiên:

- Tự động hóa **không bảo đảm zero downtime** nếu PDB, probes và replica placement chưa đúng.
- Người quản trị phải theo dõi **Kubernetes version support**, release notes, thông báo bắt buộc và khả năng của các add-ons.
- Cấu hình maintenance window đủ rộng cho precheck/control plane/node pool, đặc biệt nếu có snapshot hoặc Pods shutdown lâu.
- Duy trì môi trường Staging và canary nodes để phát hiện các lỗi mà precheck không thấy.
- Trong managed node pool, **auto repair** có thể drain/reboot node khi phát hiện lỗi; PDB và HA vẫn cần thiết.
- Theo quy trình tự động, **cancel plan** có thể hủy kế hoạch tương lai nhưng không hạ phiên bản những thành phần đã nâng.

Không dựa hoàn toàn vào maintenance window để tránh các sự cố không dự báo được như ECS system events hay AZ outage; ứng dụng vẫn phải có high availability trong vận hành bình thường.

## 18. Xử lý sự cố khi nâng cấp hoặc drain

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và biện pháp |
| --- | --- | --- |
| ACK precheck `Abnormal` | Deprecated API, add-on cũ, OS/disk/network không hỗ trợ | Đọc chi tiết và sửa, precheck lại; không `Ignore Warnings` bừa |
| Control plane mới, application controller lỗi | Webhook/operator dùng API đã removed hoặc certificate lỗi | Xem logs/controllers, cập nhật manifest/CRD trước đợt tiếp |
| `kubectl` timeout lúc nâng | API server đang rolling restart hoặc network | Retry/backoff; phân biệt gián đoạn ngắn và lỗi kéo dài |
| PDB `DisruptionsAllowed=0` | Replica thiếu/không Ready, ngân sách quá chặt | Scale/khôi phục Ready trước, không disable eviction |
| Drain báo Pod unmanaged | Pod standalone không có controller tái tạo | Xác định chủ Pod, chuyển sang Deployment/Job theo kế hoạch |
| Drain báo `emptyDir` | Local temporary data có nguy cơ mất | Phân loại, checkpoint/copy dữ liệu; chỉ dùng flag khi được phép |
| `FailedScheduling` sau drain | Node thiếu CPU/memory/IP, taints/affinity, topology spread | Scale node pool, sửa scheduling/quotas trước batch tiếp |
| `volume node affinity conflict` | Cloud disk zonal không attach được AZ mới | Cấp node đúng AZ hoặc thiết kế replication/DR |
| `FailedMount` NAS/CSI | CSI plugin, mount target, permission, network | Kiểm tra CSI add-on, DNS, SG, NFS và UID/GID |
| ALB 502/503 sau evict | Readiness sai, target health chậm, quá ít replica | Pause, kiểm tra probes/draining, thêm capacity |
| Streaming/gRPC bị reset | Grace period ngắn hoặc app không drain connection | Sửa graceful shutdown và client retry/idempotency |
| Node pool replace disk rồi mất cấu hình | Chỉnh tay trên system disk/hostPath bị ghi đè | Khôi phục từ backup, đưa config vào node pool/IaC |
| Batch bị dừng sau 30 phút | Pod không migrate vì PDB/finalizer/termination hoặc thiếu capacity | Xem events; xử lý blocker, canary lại |
| Kubelet/runtime lệch version lâu | Node pool chưa nâng hoặc một số nodes lỗi | Inventory từng node, kiểm tra skew và lên kế hoạch hoàn tất |
| CoreDNS/CNI/Ingress lỗi sau nâng | Add-on không tương thích hoặc thiếu tài nguyên | Đối chiếu release notes, nâng riêng add-on theo hướng dẫn |
| Chi phí tăng mạnh | Pool cũ/mới chạy đồng thời, snapshots tồn dư | Xem bill/tag/retention, dọn sau khi nghiệm thu |

### 18.1. Không ép bằng force flags khi chưa biết nguyên nhân

Khi drain bị chặn, **`--disable-eviction` bỏ qua PDB**, còn `--force` cho phép xóa các Pod không được controller quản lý trong một số tình huống. Chúng có thể biến thao tác bảo trì có bảo vệ thành gián đoạn dịch vụ hoặc mất dữ liệu. Đường xử lý chuẩn là **khôi phục replica, thêm capacity, xử lý Pod unhealthy, chia nhỏ batch và thử lại**.

Nếu cần can thiệp khẩn cấp trong sự cố nghiêm trọng, phải ghi nhận người phê duyệt, mức data-loss chấp nhận và quy trình khôi phục; không dùng lệnh hủy bảo vệ như một shortcut vận hành thường xuyên.

## 19. Rollback và recovery: cái gì có thể, cái gì không?

**Phân biệt ba lớp phục hồi:**

| Lớp | Có thể rollback bằng gì? | Giới hạn |
| --- | --- | --- |
| **Ứng dụng** | `kubectl rollout undo`, Helm/GitOps revert, route trở lại backend cũ | Chỉ hợp lệ nếu schema dữ liệu và config tương thích |
| **Node capacity** | Pause batch, uncordon node chưa thay, tạo node pool mới có cấu hình được hỗ trợ | Không bảo đảm hạ version kubelet/runtime của node đã nâng |
| **Kubernetes control plane** | **Không hỗ trợ downgrade/rollback phiên bản** | Khắc phục compatibility hoặc dựng cluster mới/migration theo kế hoạch |
| **Dữ liệu** | ECS disk snapshot, CSI snapshots, NAS backup, RDS backup/PITR theo sản phẩm | Cần kiểm thử restore, có RPO/RTO và không làm mất giao dịch mới |

### 19.1. Ví dụ runbook nếu canary node pool lỗi

1. **Pause** node pool upgrade tại ACK Console (nếu task hỗ trợ), dừng drain thêm.
2. Giữ các node cũ đang khỏe và các Pod đã `Ready`; không `uncordon` node đang ở giữa disk replacement.
3. Xem Events, add-on logs, version skew, data disk/PVC và ALB SLO.
4. Nếu lỗi chỉ là ứng dụng version mới, rollback Deployment/Helm/GitOps theo điều kiện DB compatibility.
5. Nếu node OS/runtime mới không tương thích, cân nhắc **tạo node pool mới** với OS/runtime **được control plane hiện tại hỗ trợ** rồi chuyển workload qua, thay vì cố downgrade trực tiếp node đã nâng.
6. Phối hợp Alibaba Cloud Support khi cluster upgrade bị kẹt hoặc trạng thái version không nhất quán; không sửa thủ công các thành phần managed control plane.
7. Khi có căn cứ, kiểm thử lại trên Staging, khắc phục blockers và lập đợt hoàn tất node pool sau.

### 19.2. Vì sao snapshot không rollback được Kubernetes API server?

Snapshot dữ liệu node/volume có thể giúp khôi phục disk hoặc database. **Control plane ACK managed** không cho phép khôi phục phiên bản qua snapshot của worker node. Một bản sao manifest/etcd backup không phải lệnh được hỗ trợ để “hạ version ACK” sau upgrade. Nếu ứng dụng chỉ chạy được trên phiên bản cũ, phương án là sửa incompatibility hoặc dựng/migrate sang cluster khác được phép với version phù hợp.

## 20. Chiến lược thay node pool mới thay cho upgrade tại chỗ

Với thay đổi OS lớn, host customization hoặc yêu cầu canary chặt, **rolling migration sang node pool mới** là phương án khác do ACK giới thiệu:

```text
Old node pool (OS A, runtime A)
     |
     | Scale up new pool first
     v
New node pool (OS B, runtime B)
     |
     | Test canary Pods, labels/taints/affinity
     v
Cordon/drain từng node cũ
     |
     | App Pod Ready / PDB / SLO pass
     v
Remove old pool only after acceptance
```

**Ưu điểm:** có thời gian kiểm thử workload trên node mới, dễ dừng migration bằng cách ngừng drain node cũ, dễ quan sát khác biệt OS/runtime. **Nhược điểm:** hai pool cùng phát sinh phí compute; disk zonal/stateful Pods cần xử lý kỹ; thay node không rollback version control plane.

Một số bước vận hành:

1. Tạo node pool mới trong ACK với instance types, OS, container runtime, labels/taints, vSwitch ở AZ phù hợp, custom kubelet/containerd configs chính thức.
2. Tăng số node mới, kiểm tra `Ready`, CSI/CNI/agents và ImagePull.
3. Dùng scheduling rules cho Pod canary trong lab; bảo đảm load balancer chỉ đưa traffic vào backend khỏe.
4. Cordon/drain từng node cũ, quan sát PDB, Pod placement, PV attach và SLO.
5. Chờ kết thúc cửa sổ rollback theo quyết định nghiệp vụ; chỉ remove old nodes/pool khi đã có backup, không còn phụ thuộc và team phê duyệt.

Đừng xóa node pool cũ ngay sau khi thấy Pod `Running`: cần kiểm tra khối lượng request thật, long-running jobs, queue lag, DB connections và thông tin được cấu hình ngoài Kubernetes.

## 21. Bài thực hành: drain một node mà Orders API vẫn đáp ứng

### 21.1. Mục tiêu và phạm vi

Thực hành trong **ACK lab được phép** với ít nhất ba ECS worker nodes, nếu có thể trải ở hai AZ, workload Orders API dạng Deployment **4 replicas**, PDB `minAvailable=3`, Service/Ingress phù hợp và dashboard quan sát. Không bắt buộc nâng phiên bản thật nếu chưa có quyền/ngân sách; có thể diễn tập **cordon/drain/uncordon** và viết kế hoạch upgrade.

**Không thực hiện drain, replace system disk hoặc node release trên Production chỉ để hoàn thành bài tập.** Lưu số liệu thực nếu đã chạy; nếu chỉ mô phỏng thì ghi rõ điều đó.

### 21.2. Nhiệm vụ

1. Kiểm tra phiên bản cluster, add-on quan trọng và node pools/AZ bằng ACK Console và `kubectl`.
2. Lập inventory tất cả Pod trên node canary, xác định Pod unmanaged, `emptyDir`/`hostPath`, PVC và PDB.
3. Triển khai Deployment mẫu đã thay image thật và PDB `minAvailable=3`; xác minh 4 Pod `Ready`.
4. Gắn Service/Ingress/ALB trong lab; tạo HTTP load test an toàn, ghi baseline 5xx, latency và request success.
5. Dùng `kubectl cordon NODE_NAME`, xác minh node chuyển `SchedulingDisabled` nhưng Pod cũ vẫn chạy.
6. Kiểm tra `Allowed disruptions`; chạy `kubectl drain NODE_NAME --ignore-daemonsets --timeout=30m` **nếu đã đủ điều kiện an toàn**.
7. Quan sát Pod replacement, thời gian Ready, topology placement, PDB và request success; kiểm tra node khác có đủ capacity.
8. Nếu drain bị PDB chặn, **không dùng force flags**; thêm replica/capacity hoặc xử lý Pod unhealthy rồi thử lại.
9. Bảo trì/reboot node **chỉ khi được lab cho phép**, xác minh `Ready`, sau đó `kubectl uncordon NODE_NAME`.
10. Đọc ACK Console **Control Plane Precheck** và **Node Pool Precheck** (nếu quyền cho phép); viết kế hoạch upgrade canary/batch **không cần nhấn Upgrade**.
11. Xác định nếu node pool thay system disk thì dữ liệu nào mất, snapshot nào cần giữ, vì sao không thể downgrade control plane.
12. Nộp báo cáo gồm log commands, PDB trạng thái trước/sau, thời gian gián đoạn, chi phí và runbook recovery.

### 21.3. Bảng nghiệm thu

| Test | Phép kiểm | Tiêu chí đạt |
| --- | --- | --- |
| T01 | Đọc phiên bản/đầu vào | Đúng cluster/Region/context, node pools và target version |
| T02 | Deployment health | Đủ 4 Pod Ready trước bảo trì, health checks có ý nghĩa |
| T03 | PDB | `minAvailable=3`, Allowed disruptions phản ánh trạng thái Pod |
| T04 | Cordon | Node `SchedulingDisabled`; Pod cũ chưa bị xóa |
| T05 | Drain | Eviction qua API theo PDB, không dùng force/disable-eviction |
| T06 | Placement | Pods được đặt lại trên node/AZ phù hợp, không Pending kéo dài |
| T07 | Availability | End-to-end request metrics nằm trong ngưỡng SLO lab |
| T08 | Data safety | Không mất dữ liệu bền vững, nhận diện `emptyDir`/hostPath dễ mất |
| T09 | Uncordon | Node Ready và Schedulable sau bảo trì |
| T10 | Upgrade precheck | Biết xử lý deprecated API/add-on/OS warning |
| T11 | Recovery | Có phương án pause/retry mà không giả định downgrade cluster |
| T12 | Cost | Biết chi phí node dự phòng, snapshot và hai pool cùng tồn tại |

### 21.4. Gợi ý báo cáo

```text
Cluster / Region / Kubernetes version:
Node canary / AZ:
Số Pod Ready trước drain:
PDB Allowed disruptions trước / trong / sau:
Thời gian Pod replacement Ready:
HTTP request success, p95 latency, 5xx:
Các lỗi Pending / FailedMount / Ingress:
Điều kiện go/no-go và quyết định:
Ảnh hưởng dữ liệu, snapshot/backup:
Thao tác uncordon và hiện trạng cuối:
```

Nếu Pod vì thiếu capacity không thể được tạo lại, bài thực hành chưa đạt mục tiêu bảo trì không gián đoạn — đây là **dữ kiện học tập quan trọng**, không phải lý do để bỏ ghi kết quả.

## 22. Checklist bảo trì Production

- [ ] Đã xác định target Kubernetes version, version skew và thông báo hỗ trợ/upgrade policy.
- [ ] Đã đọc release notes; loại bỏ deprecated/removed APIs và xử lý add-on incompatibility.
- [ ] Có Staging rehearsal, backup/restore test, maintenance window và owner chịu trách nhiệm.
- [ ] Không có thay đổi ứng dụng/DB/mạng song song ngoài kế hoạch.
- [ ] Đã chốt replica counts, zone spread, node capacity, PDB và health checks.
- [ ] PDB quan trọng có Allowed disruptions phù hợp; không dùng `--disable-eviction` để “ép nhanh”.
- [ ] App có readiness, liveness/startup probes, graceful shutdown và retry/idempotency.
- [ ] ALB/Ingress health, connection drain, long-running requests và latency được kiểm thử.
- [ ] Hệ thống stateful có replication, backup và kế hoạch AZ/PV attach; không chứa dữ liệu duy nhất ở hostPath/emptyDir.
- [ ] Node pool disk replacement có snapshot khi cần và biết system disk sẽ bị xóa.
- [ ] CNI/CSI/CoreDNS, RAM, registry, monitoring và network quota tương thích.
- [ ] Control plane được nâng trước, node pools theo batch/canary sau, có kiểm tra giữa các giai đoạn.
- [ ] Có ngưỡng pause và kế hoạch recovery không dựa vào downgrade Kubernetes.
- [ ] Cordon/drain/uncordon được thực hiện trên đúng cluster/node, không release ECS ngoài ACK Console.
- [ ] Kiểm tra lại Pod Ready, PDB, kubelet/runtime version, request metrics, dữ liệu và báo cáo sau nâng cấp.
- [ ] Có phương án dọn snapshot/node pool tạm sau rollback window để kiểm soát chi phí.

## 23. Nguồn tài liệu chính thức

Đối chiếu tài liệu hiện hành, vì tính năng và chính sách nâng cấp có thể thay đổi theo Kubernetes version, loại cluster và Region:

- [Alibaba Cloud ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/) — overview, upgrade impact, control plane/node pools, không hỗ trợ downgrade (cập nhật 30/10/2026).
- [Alibaba Cloud ACK — Manually upgrade a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-kubernetes-version-of-an-ack-cluster) — precheck và thao tác Console, batch policies (09/2026).
- [ACK — 2026 changes to cluster upgrade policy](https://www.alibabacloud.com/help/en/ack/product-overview/product-announcement-announcement-changes-on-optimization-of-ack-cluster-upgrade-strategy) — skew 2 minor versions cho managed 1.30+ và direct node upgrade (áp dụng từ 07/07/2026).
- [ACK — Change operating system](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/replace-the-operating-system) — disk replacement, drain/PDB, hostPath data loss (10/2026).
- [ACK — Upgrade a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates) — nâng node pool, in-place và replace system disk.
- [ACK — Remove a node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/remove-a-node-11) — drain node, release ECS instance và rủi ro data disk.
- [ACK — Enable auto repair for managed node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-repair) — node repair, events, eviction và giới hạn.
- [ACK — Support policy for Kubernetes versions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/support-for-kubernetes-versions/) — phiên bản hỗ trợ và giới hạn tạo/nâng.
- [Kubernetes — Safely drain a node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/) — cordon, drain và DaemonSet.
- [Kubernetes — Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — Eviction API, graceful termination và voluntary/involuntary disruptions.
- [Kubernetes — kubectl drain reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/) — flags và giới hạn.

**Lưu ý triển khai:** Tên node, namespace, image, số replica, khoảng thời gian và giá trị ngưỡng trong bài là ví dụ. Những lệnh có khả năng thay đổi workload (`cordon`, `drain`, `uncordon`, upgrade node/cluster) chỉ dùng trong cluster được phép theo change management. **Hoàn thành tác vụ upgrade về mặt hạ tầng không phải bằng chứng dịch vụ không gián đoạn; phải có quan sát và kiểm chứng nghiệp vụ trước, trong và sau bảo trì.**
