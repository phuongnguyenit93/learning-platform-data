# Topology spread, affinity và PodDisruptionBudget trong Alibaba Cloud ACK

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS và OSS đến cơ sở dữ liệu, Kubernetes, container, serverless, tích hợp sự kiện, giám sát và tối ưu chi phí. Bài thuộc chương **Triển khai và vận hành Kubernetes** này hướng dẫn cách giữ ứng dụng **sẵn sàng phục vụ khi node bị hỏng, một Availability Zone (AZ) gặp sự cố hoặc đội vận hành phải bảo trì node pool**.

Trên **Alibaba Cloud Container Service for Kubernetes (ACK)**, có node ở nhiều Zone chưa đồng nghĩa Pod của ứng dụng đã nằm ở nhiều Zone. Kubernetes scheduler cần được hướng dẫn bằng **`topologySpreadConstraints`**, **node/pod affinity hoặc anti-affinity**. Khi cần bảo trì, **`PodDisruptionBudget` (PDB)** giúp giới hạn số Pod có thể bị *evict có chủ đích* cùng một lúc. Ba nhóm tính năng này giải quyết **ba câu hỏi khác nhau**:

- **Topology spread:** “Các replica nên phân bố *đều đến mức nào* giữa các node/Zone?”
- **Affinity/anti-affinity:** “Pod này *phải/ưu tiên* chạy ở đâu, gần hoặc xa những Pod nào?”
- **PDB:** “Trong một thao tác **voluntary eviction** như `kubectl drain` hoặc một lần nâng cấp ACK có drain node, có thể tạm mất bao nhiêu Pod đang phục vụ?”

> **Kết luận cốt lõi:** scheduling policy định hình **vị trí** Pod; PDB định hình **giới hạn gián đoạn tự nguyện**. Không cơ chế nào một mình bảo đảm HA. Cần kết hợp đủ replica, nhiều node/Zone, capacity dự phòng, readiness, graceful termination, storage/network phù hợp và kiểm thử quy trình bảo trì.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **node, Zone, Region, fault domain, replica, eligible domain và scheduling** trong ACK.
2. Cấu hình `topologySpreadConstraints` với `topologyKey`, `maxSkew`, `whenUnsatisfiable`, `labelSelector` và `minDomains`; tính được độ lệch trong các ví dụ cụ thể.
3. Phân biệt **nodeSelector**, **node affinity**, **podAffinity**, **podAntiAffinity** và hard/soft constraints: `requiredDuringSchedulingIgnoredDuringExecution` so với `preferredDuringSchedulingIgnoredDuringExecution`.
4. Phối hợp **spread theo Zone và hostname** trong một Deployment, hiểu hệ quả khi Zone thiếu node hoặc Pod mới bị `Pending`.
5. Tạo **PodDisruptionBudget** với `minAvailable` hoặc `maxUnavailable`; đọc `disruptionsAllowed`, `currentHealthy` và `desiredHealthy`.
6. Phân biệt **voluntary** và **involuntary disruptions**, nhận biết PDB không ngăn node crash, mất Zone, Spot reclaim hoặc trực tiếp xóa Pod.
7. Phân tích tác động của PDB lên **`kubectl drain` và nâng cấp node pool ACK**, không nhầm với `Deployment RollingUpdate`.
8. Thực hành trên ACK đa Zone với manifest Kubernetes, lệnh `kubectl`, kiểm thử eviction và runbook bảo trì.
9. Chẩn đoán `FailedScheduling`, PDB chặn drain, thiếu capacity, thiếu topology labels, ràng buộc storage/taints và đánh đổi chi phí liên Zone.
10. Thiết kế deployment có khả năng phục hồi mà không tạo các quy tắc scheduling quá cứng gây đình trệ ứng dụng.

## 2. Hình dung cơ chế HA trên ACK

Giả sử một API học tập có **4 replica**, chạy trên hai Zone của cùng một Region. Mỗi Zone có ít nhất hai worker node ECS được ACK quản lý. Nếu cả bốn Pod nằm trên đúng một node, một lỗi node sẽ ngắt toàn bộ API; nếu đều nằm trong một Zone, sự cố Zone có thể làm mất cả dịch vụ.

~~~mermaid
flowchart LR
  USER["Client / Ingress / ALB"] --> SVC["Kubernetes Service"]
  SVC --> ZA1["AZ A: node-a1, web-1"]
  SVC --> ZA2["AZ A: node-a2, web-2"]
  SVC --> ZB1["AZ B: node-b1, web-3"]
  SVC --> ZB2["AZ B: node-b2, web-4"]
  SPREAD["Topology spread: tối ưu 2 Pod/AZ"] -.-> ZA1
  SPREAD -.-> ZB1
  ANTI["Pod anti-affinity: tránh chung node"] -.-> ZA2
  ANTI -.-> ZB2
  PDB["PDB minAvailable=3: tối đa 1 eviction khi cả 4 healthy"] -.-> SVC
~~~

**Sơ đồ chỉ minh họa bố trí mong muốn**, không có nghĩa mỗi Pod được scheduler “khóa” vĩnh viễn với một node. Khi node bị cordon hoặc mất, controller tạo Pod thay thế và scheduler áp dụng các ràng buộc tại thời điểm lập lịch mới. Những Pod đã chạy không tự động cân bằng lại khi chỉ thêm node vào cluster.

### 2.1. Những lớp thường bị nhầm

| Lớp | Đối tượng điều khiển | Giúp ích | Không tự bảo đảm |
| --- | --- | --- | --- |
| **ACK node pools / ECS / vSwitch** | Nguồn compute, Zone, node count | Có node ở nhiều AZ để chạy workload | Pod tự phân bố đều |
| **Topology spread** | Quy tắc scheduler tính số replica theo domain | Phân phối Pod giữa Zone/hostname | Thêm node khi thiếu, tự di chuyển Pod đã chạy |
| **Node affinity** | Nhãn của node | Chọn loại máy, Zone, GPU/SSD, pool ổn định | Tránh nhiều replica dồn cùng node nếu không có rule bổ sung |
| **Pod affinity** | Nhãn của Pod khác | Ưu tiên co-locate để giảm latency | Độc lập lỗi giữa các replica |
| **Pod anti-affinity** | Nhãn của Pod khác | Phân tán replica, tránh chung node/Zone | Đủ chỗ cho Pod trong mọi tình huống |
| **PDB** | Eviction API của Pod được chọn | Giới hạn **evictions tự nguyện** | Ngăn crash, Spot thu hồi, scale-to-zero trực tiếp |
| **Readiness + termination** | Pod phục vụ/đóng kết nối | Chuyển traffic và đóng request có kiểm soát | Khả năng chạy ứng dụng ở Zone khác |
| **HPA + node autoscaling** | Replica count và capacity | Bù tải và bổ sung node | Tự xử lý mọi hard constraint hoặc tạo inventory luôn sẵn |

### 2.2. Nhãn topology trên node ACK

Theo hướng dẫn kiến trúc HA ACK, các node pool ECS thông thường có những nhãn topology như:

| Node label | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| `kubernetes.io/hostname` | Định danh node | Tránh hai replica trên cùng ECS/node |
| `topology.kubernetes.io/zone` | Availability Zone của node | Chia Pod giữa các AZ trong Region |
| `topology.kubernetes.io/region` | Region của node | Nhóm miền vùng; một ACK cluster thường triển khai trong một Region |
| Nhãn tự đặt, ví dụ `workload-tier=stable` | Phân loại node pool | Node affinity hoặc nodeSelector |
| Nhãn `node.kubernetes.io/instance-type` (nếu có) | Loại ECS instance | Ưu tiên compute phù hợp |

Kiểm tra trên cluster thật:

~~~bash
# Chỉ đọc; kubectl đã cấu hình context đúng ACK cluster.
kubectl config current-context
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get nodes --show-labels

# Kiểm tra node có Ready, Zone và loại node mong muốn.
kubectl describe node <NODE_NAME>
~~~

Không mặc định mọi **virtual node/ECI** có cùng cơ chế scheduler như node ECS. Tài liệu ECI-based Pods mô tả thêm ResourcePolicy, cấu hình vSwitch và annotation riêng có thể tác động placement. Bài thực hành chính sử dụng **ACK worker nodes chạy trên ECS**; khi chuyển sang ECI phải rà soát đúng loại ACK, plugin và tính năng theo Region/phiên bản.

## 3. Topology spread constraints: cân bằng replica theo fault domain

Kubernetes hỗ trợ `spec.topologySpreadConstraints` trong **PodSpec**, dùng trực tiếp ở Pod hoặc thông qua `Deployment.spec.template.spec`, StatefulSet, Job và các workload controller khác.

Mẫu cấu hình khái niệm:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: learning-web
~~~

### 3.1. Các trường và ngữ nghĩa

| Trường | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `topologyKey` | `topology.kubernetes.io/zone` hoặc `kubernetes.io/hostname` | Node có **cùng giá trị label** là cùng một topology domain |
| `maxSkew` | Số nguyên dương, ví dụ `1` | Mức chênh tối đa cho phép, tính theo chính sách DoNotSchedule |
| `whenUnsatisfiable` | `DoNotSchedule` | Nếu đặt Pod làm vi phạm skew, Pod mới **Pending** |
| `whenUnsatisfiable` | `ScheduleAnyway` | Có thể schedule Pod dù phân bố chưa cân bằng; ưu tiên node cải thiện skew |
| `labelSelector` | `app: learning-web` | **Pod nào được đếm** để tính phân bố |
| `minDomains` | Ví dụ `2` | Số eligible domains tối thiểu mong đợi; chỉ dùng cùng `DoNotSchedule` |
| `nodeAffinityPolicy` | `Honor` hoặc `Ignore` | Có xét nodeAffinity/nodeSelector khi xác định eligible domains không |
| `nodeTaintsPolicy` | `Honor` hoặc `Ignore` | Có loại node với taint mà Pod không tolerate khỏi phép tính không |
| `matchLabelKeys` | Ví dụ `pod-template-hash` | Kết hợp giá trị label Pod mới vào selector khi tính matching Pods, có điều kiện phiên bản |

**Quy tắc quan trọng:** `labelSelector` phải khớp với **nhãn thực trên Pod template**. Nếu viết `app=learning-web` ở selector nhưng Pod có `app=web`, scheduler có thể đếm sai, gây kết quả bất ngờ.

### 3.2. Skew được tính như thế nào?

Với `whenUnsatisfiable: DoNotSchedule`, sau khi đặt Pod, số Pod phù hợp trong **domain đích** không được vượt **global minimum + maxSkew**. Global minimum là số matching Pods nhỏ nhất trong các **eligible domains**; nếu số eligible domains nhỏ hơn `minDomains`, global minimum được xem là **0**.

Ví dụ có ba Zone A/B/C đủ điều kiện, đang có:

| Zone | Số matching Pods trước | Nếu đặt Pod mới tại Zone | Số sau, global minimum | Có vi phạm `maxSkew: 1`? |
| --- | ---: | --- | --- | --- |
| A | 2 | A | 3, min vẫn 1, skew = 2 | **Có** |
| B | 2 | B | 3, min vẫn 1, skew = 2 | **Có** |
| C | 1 | C | 2, min = 2, skew = 0 | **Không** |

Khi đang có **[2, 2, 1]**, Pod mới chỉ có thể được đặt vào **C** nếu dùng `DoNotSchedule` và các điều kiện resource/taint khác đều thỏa. Ngược lại, `ScheduleAnyway` coi cân bằng là **một tín hiệu scoring**, không phải điều kiện cứng; Pod có thể vào A khi những tiêu chí scheduler khác thắng điểm.

~~~mermaid
flowchart TD
  P["Pod mới của learning-web"] --> ELIG["Lọc node: resource, taint, affinity, topologyKey"]
  ELIG --> COUNT["Đếm matching Pods theo từng Zone/hostname"]
  COUNT --> SKEW["Giả lập đặt vào từng domain và tính skew"]
  SKEW --> MODE{"whenUnsatisfiable?"}
  MODE -->|"DoNotSchedule"| HARD{"Skew hợp lệ?"}
  HARD -->|"Có"| BIND["Node có thể được chọn nếu mọi filter khác pass"]
  HARD -->|"Không"| PENDING["Pod Pending / FailedScheduling"]
  MODE -->|"ScheduleAnyway"| SCORE["Ưu tiên domain giúp cân bằng, vẫn có thể lệch"]
~~~

**Không nhầm `maxSkew` với số replica tối đa/Zone.** Một Zone có thể chứa nhiều replica; skew chỉ điều chỉnh **chênh lệch** giữa các domain đủ điều kiện.

### 3.3. `minDomains` và sự đánh đổi giữa tính sẵn sàng và ràng buộc

Ví dụ yêu cầu tối thiểu **3 Zone**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    minDomains: 3
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: learning-web
~~~

Nếu chỉ còn **2 eligible Zones**, global minimum được xem bằng **0**. Khi mỗi Zone đã có 1 replica thì Pod thứ ba được thử vào một Zone sẽ tạo count=2, skew=2, vượt `maxSkew: 1` nên **Pending**, dù node còn CPU/RAM. Đây là hành vi **đúng theo constraint nhưng có thể làm thiếu replica phục vụ**.

- **Chọn `minDomains: 3`** khi yêu cầu phân tán ba miền quan trọng đến mức thà để Pending hơn là dồn thêm replica.
- **Không chọn quá cứng** nếu ứng dụng phải ưu tiên khôi phục năng lực phục vụ sau khi một AZ lỗi. Có thể dùng `ScheduleAnyway` hoặc không dùng `minDomains` trong thiết kế tương ứng.
- `minDomains` chỉ hợp lệ với `DoNotSchedule`; nếu bỏ trống, hoạt động như giá trị **1**.
- Cần kiểm tra phiên bản Kubernetes ACK: trường này đã được sử dụng mặc định từ các phiên bản hiện đại, nhưng cluster cũ có thể không hỗ trợ hoặc bị feature gate giới hạn.

### 3.4. Eligible domains: node affinity, taints và nhãn bị thiếu

Một domain được tính dựa trên **những node đáp ứng chính sách**:

- `nodeAffinityPolicy: Honor`: chỉ tính node thỏa nodeAffinity/nodeSelector của Pod (đây là hành vi mặc định theo tài liệu hiện hành).
- `nodeAffinityPolicy: Ignore`: khi tính topology spread, không lọc theo node affinity; **không** có nghĩa Pod được schedule lên node vi phạm hard node affinity.
- `nodeTaintsPolicy: Honor`: loại node có taints không được tolerate khi tính eligible domains.
- `nodeTaintsPolicy: Ignore`: vẫn tính node có taint trong spread (mặc định); scheduler thực tế vẫn phải thỏa điều kiện taint/toleration để bind Pod.
- Node thiếu `topologyKey` được chọn sẽ không tham gia phân bố theo key đó; cần rà soát labels toàn bộ node pool.

Nếu đặt cả **zone spread** và **hostname spread**, scheduler xét **cả hai constraints**; với `DoNotSchedule` ở cả hai, một Pod chỉ được đặt nếu cả hai đều hợp lệ. Điều đó cải thiện phân tán, nhưng có thể tăng `Pending` nếu node/Zone không đủ.

## 4. Affinity và anti-affinity: chọn nơi đặt Pod có điều kiện

### 4.1. `nodeSelector` so với node affinity

`nodeSelector` là cách ngắn gọn để yêu cầu node có đúng cặp label:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
~~~

`nodeAffinity` linh hoạt hơn: match nhiều expressions, danh sách giá trị, ưu tiên có trọng số và hai mức ràng buộc.

- **`requiredDuringSchedulingIgnoredDuringExecution`**: **hard** — Pod mới chỉ schedule lên node thỏa yêu cầu.
- **`preferredDuringSchedulingIgnoredDuringExecution`**: **soft** — scheduler ưu tiên node thỏa, nhưng vẫn có thể chọn node khác nếu không thỏa.
- **`IgnoredDuringExecution`**: sau khi Pod đã được đặt, nếu label node thay đổi thì Pod **không tự động bị đuổi khỏi node vì rule affinity đó**.

Nếu có **cả nodeSelector và nodeAffinity**, node phải thỏa **cả hai**. Trong hard node affinity, các `nodeSelectorTerms` kết hợp theo **OR**; các `matchExpressions` trong **một term** kết hợp theo **AND**.

Ví dụ chỉ chạy trên Linux, **ưu tiên** node pool `stable`:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["stable"]
~~~

Nhãn `workload-tier=stable` ở ví dụ là **nhãn tự định nghĩa trên node pool**, không phải nhãn luôn có sẵn trên ACK. Khi cấu hình label trong node pool, đánh giá quy tắc ACK giữ/ghi lại labels lúc nâng cấp hoặc thay ECS.

### 4.2. Pod affinity: đưa hai workload lại gần

`podAffinity` chọn node dựa trên **sự hiện diện của Pod khác** trong cùng topology domain. Ví dụ web cần gần cache để giảm latency liên AZ:

~~~yaml
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: course-cache
          topologyKey: topology.kubernetes.io/zone
~~~

Ý nghĩa: **ưu tiên** Zone đang có Pod `app=course-cache`. Nếu không có cache Pod phù hợp hoặc không có node hợp lệ, web vẫn có thể schedule do đây là **soft rule**. Đừng dùng hard pod affinity một cách máy móc khi cache có thể tự mất; có thể gây vòng phụ thuộc và làm web `Pending`.

### 4.3. Pod anti-affinity: tránh đặt replica cùng chỗ

~~~yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: learning-web
          topologyKey: kubernetes.io/hostname
~~~

Quy tắc này **ưu tiên tránh** đặt hai `learning-web` trên cùng hostname. Nếu node không đủ, scheduler vẫn có thể co-locate. Nếu thay bằng `requiredDuringSchedulingIgnoredDuringExecution` với hostname, mỗi node chỉ cho phép một Pod matching selector ở cùng domain; 4 replica cần ít nhất 4 node phù hợp — dễ `Pending` khi node pool scale xuống.

**Hard pod anti-affinity theo custom topologyKey** có thể bị admission controller `LimitPodHardAntiAffinityTopology` giới hạn chỉ được dùng `kubernetes.io/hostname`, tùy cấu hình cluster. Để cân bằng cứng theo Zone, `topologySpreadConstraints` thường dễ biểu đạt hơn.

### 4.4. Namespace và label selector của pod affinity

Pod affinity/anti-affinity mặc định xét Pod **cùng namespace** khi không khai báo `namespaces` hay `namespaceSelector`. Nếu match Pod giữa nhiều namespace, phải khai báo namespace selection rõ ràng và kiểm tra rủi ro policy của tổ chức. Không dùng selector `app=web` quá rộng nếu nhiều đội dùng cùng label: có thể tác động lập lịch của các workload không liên quan.

Inter-pod affinity/anti-affinity đòi hỏi scheduler tính toán nhiều mối quan hệ giữa Pods, có thể làm chậm scheduling ở cụm rất lớn (Kubernetes khuyến nghị cân nhắc khi vượt vài trăm nodes). Với yêu cầu **phân tán số lượng replica** đơn giản, ưu tiên topology spread thay vì tạo hàng trăm hard anti-affinity rules.

### 4.5. Chọn cơ chế theo ý định

| Ý định | Cơ chế ưu tiên | Ví dụ |
| --- | --- | --- |
| Giữ Pod trên node Linux/GPU | Hard node affinity / nodeSelector | `kubernetes.io/os=linux` |
| Ưu tiên node pool ECS On-Demand | Soft node affinity | `workload-tier=stable` |
| Phân bố 6 replica lên 3 AZ | Topology spread theo `zone` | `maxSkew: 1` |
| Không muốn hai replicas chung node | Topology spread theo `hostname` hoặc pod anti-affinity | Hard/soft tùy năng lực node pool |
| Đặt web gần cache cùng AZ | Pod affinity theo `zone` | `app=course-cache` |
| Đảm bảo ít nhất N Pod healthy khi drain | PDB | `minAvailable: 3` |
| Chuyển traffic trước khi Pod tắt | Readiness, preStop, termination | App đóng kết nối/graceful shutdown |

**Ràng buộc hard không thay thế capacity.** Nếu không có node đủ CPU, memory, volume topology hoặc đúng label, scheduler không thể tự tạo một vị trí hợp lệ. Cần node autoscaling có thể cấp phát đúng AZ/type và quan sát lý do `FailedScheduling`.

## 5. PodDisruptionBudget: kiểm soát eviction có chủ đích

**PodDisruptionBudget (PDB)** là resource `policy/v1` mô tả số Pod khỏe mạnh cần duy trì khi một actor dùng **Eviction API** để thực hiện **voluntary disruption**. Ví dụ: người vận hành chạy `kubectl drain`, hoặc ACK thay system disk/nâng cấp node pool và cần chuyển Pod sang node khác.

Không phải mọi việc mất Pod đều chịu giới hạn PDB.

### 5.1. Voluntary và involuntary disruption

| Tình huống | Loại gián đoạn | PDB có chặn được? |
| --- | --- | --- |
| `kubectl drain` dùng Eviction API | **Voluntary** | **Có**, nếu PDB phù hợp và Eviction API được tôn trọng |
| ACK upgrade node pool có drain trước khi thay node | **Voluntary** | **Có**, theo quy trình ACK hỗ trợ |
| Node autoscaler thu hẹp node bằng eviction | **Voluntary** khi eviction được dùng | **Có** nếu thành phần tôn trọng PDB |
| ECS host đột ngột hỏng / node mất điện | **Involuntary** | **Không** |
| Cả Availability Zone mất kết nối | **Involuntary** | **Không** |
| Spot ECS bị thu hồi bắt buộc | **Involuntary** | **Không bảo đảm**; dù controller dự báo trước, PDB không giữ máy lại |
| `kubectl delete pod` trực tiếp | Không đi qua budget-aware Eviction API | **Không được PDB chặn như drain** |
| Deployment rolling update | Controller thay Pod theo rollout strategy | **PDB không giới hạn trực tiếp** việc rollout |
| `kubectl scale deployment` giảm replicas | Thay đổi desired state của controller | **Không được PDB bảo vệ như một eviction** |

**PDB không phải “công tắc chống xóa Pod”**. Nó bảo vệ tính sẵn sàng **trong những thao tác tự nguyện có tôn trọng Eviction API**; còn node hỏng, mất AZ và người dùng xóa Pod trực tiếp phải được ứng dụng tự chịu lỗi bằng replica, health check, persistence và retry.

### 5.2. `minAvailable` và `maxUnavailable`

Một PDB thông thường chọn nhóm Pod bằng `spec.selector.matchLabels` và đặt **duy nhất một** trong hai phương án:

- `minAvailable`: số lượng hoặc tỷ lệ Pod khỏe mạnh **ít nhất** cần duy trì.
- `maxUnavailable`: số lượng hoặc tỷ lệ Pod **được phép không sẵn sàng** so với desired replicas của controller.

Ví dụ Deployment **4 replicas**, tất cả đều `Ready`:

| PDB | Số healthy cần duy trì (mong đợi) | `disruptionsAllowed` ban đầu |
| --- | ---: | ---: |
| `minAvailable: 3` | 3 | **1** |
| `maxUnavailable: 1` | 3 | **1** |
| `minAvailable: 100%` | 4 | **0** — drain không có chỗ |
| `maxUnavailable: 0` | 4 | **0** — drain bị chặn |
| `minAvailable: 50%` | 2 | **2** |
| `maxUnavailable: 25%` | 3 | **1** |

Khi dùng phần trăm, Kubernetes **làm tròn lên** số Pod tương ứng. Ví dụ với 3 replicas, `maxUnavailable: "30%"` cho phép **ceil(0,9) = 1** Pod, tương đương có thể có hơn 30% không sẵn sàng. Không dùng tỷ lệ mà không kiểm tra kết quả làm tròn tại replica count nhỏ.

Giả sử PDB `minAvailable: 3` và Deployment mong muốn 4 replica:

~~~text
Desired replicas = 4
Current healthy = 4
Desired healthy = 3
Disruptions allowed = 1   # có thể evict một Pod Ready

Sau khi một Pod đã mất Ready:
Current healthy = 3
Desired healthy = 3
Disruptions allowed = 0   # chờ hồi phục

Khi replacement Pod Ready:
Current healthy = 4
Desired healthy = 3
Disruptions allowed = 1   # mới tiếp tục drain
~~~

**Chú ý:** tình trạng thực có thể phụ thuộc Pod `Ready`, scale của controller, các eviction đã cấp phép và thời điểm PDB controller cập nhật status. Không tự tính trong script rồi coi là authoritative; quan sát `kubectl get pdb`.

### 5.3. Mẫu PDB và điều kiện selector

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-web-pdb
  namespace: demo-ha
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-web
  unhealthyPodEvictionPolicy: AlwaysAllow
~~~

- **Selector phải khớp** Pod template do Deployment/StatefulSet quản lý. Nếu không chọn được Pod nào, PDB không bảo vệ workload dự kiến.
- `unhealthyPodEvictionPolicy: AlwaysAllow` cho phép eviction các **Running Pod chưa healthy**, giúp node drain không kẹt chỉ vì một Pod `CrashLoopBackOff` hoặc chưa `Ready`. Các Pod **khỏe mạnh** vẫn phải tuân thủ budget. Kiểm tra **phiên bản Kubernetes/ACK** hỗ trợ trường này trước khi áp dụng.
- Giá trị mặc định khi không chỉ định tương đương **`IfHealthyBudget`**: Pod đang Running nhưng không khỏe chỉ được evict khi ứng dụng đáp ứng ngưỡng budget. Điều này an toàn theo một số tình huống, nhưng có thể chặn bảo trì khi Pod lỗi dai dẳng.
- Không chọn **cùng một Pod bởi nhiều PDB khác nhau**; eviction có thể bị từ chối vì selector chồng lấn.
- Với Deployment/HPA, PDB dựa trên số replicas **mong muốn từ owner** tại thời điểm hiện tại; cần kiểm thử lại khi HPA thay đổi scale.

### 5.4. PDB và readiness

PDB tính **healthy Pods** chủ yếu từ điều kiện `Ready`, không đo trực tiếp “request API có thành công không”. Vì vậy:

- Pod có thể `Running` nhưng **không Ready** nếu readiness probe lỗi.
- Pod `Ready` có thể vẫn xử lý lỗi ứng dụng nếu readiness probe không đúng.
- PDB phải đi cùng **readinessProbe**, graceful termination, connection draining và cơ chế reschedule.
- Một Pod thay thế chưa Ready **không tạo thêm disruption allowance**.

**Ví dụ PDB sai:** Deployment chỉ có **1 replica** và `minAvailable: 1` sẽ không cho voluntary eviction của replica duy nhất. Với ACK node pool cần bảo trì, drain có thể chờ vô hạn hoặc hết timeout. Giải pháp thường là **tăng replica/capacity**, không xóa PDB hoặc dùng `--force` tùy tiện.

## 6. Kết hợp ba cơ chế trong một Deployment trên ACK

### 6.1. Mục tiêu triển khai

Ví dụ tạo workload `learning-web` với:

- **4 replicas** của một web server minh họa.
- **2 Zones** có node pool ACK, tổng ít nhất **4 worker nodes** để thử phân tán.
- **Soft topology spread theo Zone và hostname** nhằm ưu tiên 2/2 mà vẫn có thể schedule khi một Zone thiếu capacity.
- **Soft pod anti-affinity** để tránh hai replica chung node khi có đủ nguồn.
- **Soft node affinity** ưu tiên node có nhãn tự tạo `workload-tier=stable`, nhưng không bắt buộc.
- **PDB `minAvailable: 3`** để drain không đồng thời làm mất hơn một healthy Pod ở trạng thái đủ 4 healthy.
- **RollingUpdate** đặt riêng `maxSurge: 1` và `maxUnavailable: 0`, vì PDB không giới hạn trực tiếp rollout.
- Readiness/liveness probes, resource requests và graceful termination.

**Vì sao dùng soft spread ở ví dụ này?** Nếu Zone A không còn capacity, scheduler vẫn được đặt Pod lên Zone B để duy trì số replica phục vụ, đổi lại phân bố có thể lệch 1–3 hoặc 0–4. Với ứng dụng có yêu cầu phân tán Zone nghiêm ngặt hơn mức phục vụ, có thể chuyển một số rule sang `DoNotSchedule`, nhưng phải chấp nhận `Pending` và thiết kế fallback.

### 6.2. Manifest đầy đủ cho lab

Lưu dưới tên tự chọn, ví dụ `learning-web-ha.yaml`, **ở môi trường lab do bạn kiểm soát** (bài này chỉ cung cấp nội dung, không tự ghi file vào cluster):

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-ha
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-web
  namespace: demo-ha
spec:
  replicas: 4
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: learning-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: learning-web
    spec:
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-web
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-web
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 50
              preference:
                matchExpressions:
                  - key: workload-tier
                    operator: In
                    values: ["stable"]
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: learning-web
                topologyKey: kubernetes.io/hostname
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
---
apiVersion: v1
kind: Service
metadata:
  name: learning-web
  namespace: demo-ha
spec:
  type: ClusterIP
  selector:
    app: learning-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-web-pdb
  namespace: demo-ha
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-web
  unhealthyPodEvictionPolicy: AlwaysAllow
~~~

**Đây là manifest minh họa cơ chế scheduling**, không phải cấu hình bảo mật/hiệu năng production. `nginx:stable-alpine` là image demo; trong hệ thống thật phải dùng image đã được đánh giá, version/digest cố định và cấu hình non-root, NetworkPolicy, secret, resource tuning phù hợp.

**`preStop: sleep 5` chỉ mô phỏng khoảng chờ** khi container bị kết thúc, không đảm bảo mọi request đang chạy hoàn tất. Ứng dụng thật cần ngừng nhận kết nối mới, làm sạch trạng thái, phối hợp readiness/Service endpoint update và đóng connection trong `terminationGracePeriodSeconds`. Với job dài, cần checkpoint bên ngoài Pod.

### 6.3. Tại sao không nhồi mọi hard rule vào cùng manifest?

Nếu cùng lúc buộc:

- `nodeAffinity required` chỉ cho node pool A,
- `podAntiAffinity required` trên hostname,
- `topologySpreadConstraints DoNotSchedule` theo 3 Zone,
- `minDomains: 3`,
- PDB `minAvailable: 100%`,

thì chỉ một node pool không đủ capacity hoặc một Zone lỗi có thể khiến **Pod mới Pending** trong khi PDB **không cho phép drain node cũ**. Kết quả bảo trì bị kẹt và hệ thống không bổ sung được replica. Đó không phải “HA nghiêm ngặt”, mà là **ràng buộc tự gây deadlock**.

**Cách cân bằng:** đặt **hard** chỉ cho yêu cầu bất biến như kiến trúc CPU/OS, security isolation hoặc volume bắt buộc; dùng **soft** cho topology/cost preference khi cần ưu tiên uptime; đặt PDB cho mức gián đoạn cho phép; chuẩn bị node pool có capacity thay thế.

## 7. ACK multi-Zone: kiểm tra hạ tầng trước khi đòi Pod spread

### 7.1. Node pool cần hiện diện ở nhiều AZ

ACK docs khuyến nghị:

1. Cấu hình **nhiều vSwitch ở các Zone** khi tạo node pool hoặc nhiều node pools tương ứng.
2. Cân nhắc scaling policy **Distribution Balancing** để phân bố ECS worker nodes qua AZ.
3. Xem xét **deployment sets** nhằm hạn chế nhiều ECS cùng vật lý host khi sản phẩm hỗ trợ.
4. Đảm bảo node pools có **số node Ready và capacity đủ** cho tất cả replicas, bao gồm headroom khi bảo trì.
5. Kiểm tra nhãn `topology.kubernetes.io/zone`, `kubernetes.io/hostname` sau khi node được thêm hoặc thay.
6. Rà soát **taints/tolerations, node selectors, StorageClass, quotas, Pod IP và vSwitch IP** — tất cả có thể ảnh hưởng scheduling.
7. Nếu có cluster autoscaler, thử tình huống Pod Pending; xác minh autoscaler thực sự có thể mở rộng **đúng Zone/instance type**.

Kubernetes không thể đảm bảo 4 replicas phân bố 2/2 nếu ACK chỉ có worker nodes đủ điều kiện ở **một Zone**. Tương tự, một PVC cloud disk **chỉ mount hợp lệ trong Zone cụ thể** có thể chặn Pod chuyển Zone dù spread policy muốn phân tán.

### 7.2. So sánh trạng thái mong muốn và quan sát

~~~bash
# Chỉ đọc; đảm bảo kubeconfig đang trỏ đúng ACK cluster.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

# Sau khi apply manifest ở lab:
kubectl -n demo-ha get deploy learning-web
kubectl -n demo-ha get pods -o wide -l app=learning-web
kubectl -n demo-ha get pdb learning-web-pdb -o wide

# Nếu cần biết lý do placement:
kubectl -n demo-ha describe pod <POD_NAME>
kubectl -n demo-ha get events --sort-by=.lastTimestamp
~~~

Một Pod `Running` không chứng minh rule đã tạo phân bố 2/2; phải **map Pod → Node → Zone** và đếm thực tế. `kubectl get pods -o wide` hiển thị Node; dùng `kubectl get nodes -L topology.kubernetes.io/zone` để ghép Node với Zone.

### 7.3. Tương tác với lưu trữ, mạng và các nguồn compute khác

| Thành phần | Rủi ro khi trải nhiều Zone | Cách xử lý |
| --- | --- | --- |
| **Alibaba Cloud Disk CSI/PVC** | Disk/PV có topology Zone; Pod sang Zone khác có thể không attach volume | Kiểm tra PV `nodeAffinity`, StorageClass binding mode, thiết kế volume/replication |
| **NAS / object storage OSS** | Dùng tài nguyên qua mạng, latency/permission/cost khác nhau | Chọn dịch vụ phù hợp, đo băng thông và SLA |
| **RDS/PolarDB** | Replica web nhiều Zone nhưng DB primary vẫn là điểm nghẽn | Dùng HA database và kết nối/failover được thiết kế |
| **Ingress/ALB/NLB** | Backend nằm ở nhiều AZ nhưng load balancer/target health có giới hạn | Cấu hình đủ Zone, health checks và graceful draining |
| **ECS Spot node pools** | Node có thể bị thu hồi ngoài ý muốn | Baseline On-Demand cho dịch vụ trọng yếu, không dựa vào PDB ngăn reclaim |
| **ECI virtual nodes** | Scheduler/resource policy, annotation và inventory khác ECS | Đọc hướng dẫn ACK/ECI đúng cluster type và version |
| **Cross-zone traffic** | Phí mạng và latency có thể tăng | Đo traffic, colocate khi phù hợp, không tối ưu chi phí bằng cách bỏ HA |
| **vSwitch/IP quota** | Zone còn CPU nhưng hết IP cho Pod/node | Giám sát quota ENI/Pod IP, chọn vSwitch có headroom |

## 8. PDB khi drain và nâng cấp node pool ACK

### 8.1. Luồng hoạt động

~~~mermaid
sequenceDiagram
  participant OP as Operator/ACK Node Upgrade
  participant API as Kubernetes API
  participant PDB as PDB Controller
  participant N as Node A
  participant RS as ReplicaSet
  participant S as Scheduler/Nodes B,C
  OP->>API: Cordon node A và request Eviction
  API->>PDB: Kiểm tra disruptionsAllowed
  alt Budget còn chỗ
    PDB-->>API: Allow eviction
    API->>N: Kết thúc Pod theo grace period
    RS->>API: Tạo replacement Pod
    API->>S: Schedule theo spread + affinity
    S-->>PDB: Pod mới Ready
    OP->>API: Tiếp tục eviction tiếp theo
  else Budget bằng 0
    PDB-->>API: Reject eviction tạm thời
    OP->>API: Retry đến khi healthy trở lại hoặc timeout
  end
~~~

**ACK nâng cấp node pool bằng phương án thay system disk** sẽ **drain** trước, evict Pods sang node còn hoạt động và tôn trọng PDB. Tài liệu ACK cập nhật 2026 nêu thời gian chờ **drain mặc định 30 phút**; nếu Pod không di chuyển xong trong khoảng này, tác vụ nâng cấp có thể bị dừng để giữ tính ổn định. Đây là mô tả cho loại quy trình ACK tương ứng, không phải tất cả thao tác cập nhật node đều drain giống nhau.

### 8.2. PDB khác Deployment RollingUpdate

**Khi nâng cấp image của Deployment:**

- `strategy.rollingUpdate.maxUnavailable` và `maxSurge` điều khiển thứ tự thay Pod của chính Deployment.
- PDB **không hạn chế trực tiếp** controller thực hiện rolling update, dù những Pod chưa Ready do rollout vẫn làm giảm `disruptionsAllowed` cho hoạt động drain khác.
- Vì vậy phải cấu hình **cả** rollout strategy và PDB; không chỉ PDB.

**Khi nâng cấp node pool:**

- Việc thay node dẫn tới eviction nhiều workload khác nhau trên cùng node.
- Mỗi workload có PDB riêng; ACK/drain phải tôn trọng những PDB chọn Pod bị evict.
- Nếu Pod của bất kỳ workload quan trọng nào bị PDB chặn và không thể phục hồi quota, node upgrade có thể chờ hết timeout.
- Không tăng số node nâng cấp đồng thời lớn hơn **khả năng chịu lỗi thực tế**; nhiều PDB trên các workload không đồng nghĩa đảm bảo toàn bộ cluster vẫn đủ capacity.

### 8.3. Vì sao PDB có thể làm bảo trì bế tắc?

Ví dụ Deployment **4 replica**, `minAvailable: 3`, nhưng hiện **chỉ có 3 Ready** vì một Pod đang Pending do hard affinity/thiếu resource. Khi operator chạy `kubectl drain`, `disruptionsAllowed=0` nên eviction của Pod healthy không được duyệt. Cần:

1. Tìm Pod thứ tư Pending do điều kiện gì.
2. Thêm node/khắc phục label, taint, volume hoặc image/readiness.
3. Đợi Pod mới **Ready**, PDB cho phép thêm một voluntary eviction.
4. Nếu vẫn phải bảo trì khẩn cấp, quyết định thay đổi budget/tải/maintenance phải được owner phê duyệt, có kế hoạch ảnh hưởng dịch vụ. **Không dùng force eviction để “vượt PDB cho nhanh”**.

Trường hợp `replicas: 1` với PDB `minAvailable: 1` là ví dụ phổ biến khiến drain chờ vô hạn — không thể vừa bảo đảm 1 Pod luôn Ready vừa tự nguyện đuổi đi replica duy nhất mà không có bản thay thế.

### 8.4. Runbook trước/sau nâng cấp ACK

**Trước:**

- Kiểm tra **ACK cluster version, node pool, Zone distribution và upgrade mode**.
- Đánh giá Kubernetes version compatibility của API `policy/v1` và các trường nâng cao; dùng manifest phù hợp.
- Kiểm tra tất cả workload critical có ≥2 replicas, readiness đúng, Pod ở nhiều node, PDB không quá cứng.
- Kiểm tra đủ headroom ở node khác và HPA/cluster-autoscaler hoạt động; xác minh các PVC có thể dùng trên node thay thế.
- Kiểm tra `kubectl get pdb -A`, xác minh **`ALLOWED DISRUPTIONS`** trước khi chạy drain.
- Chọn maintenance window, snapshot/backup dữ liệu bền vững nếu cần, đặt số node nâng cấp đồng thời phù hợp.
- Theo dõi khả năng kết nối ALB/NLB, service latency, queue backlog và alert.

**Trong:**

- Quan sát eviction, PDB status, Pods Pending, event `FailedScheduling`, time-to-Ready.
- Nếu xảy ra `Cannot evict pod as it would violate the pod's disruption budget`, xác minh nguyên nhân thay vì ép.
- Không làm nhiều thay đổi `replicas`, `PDB`, nodeAffinity và node pool cùng một lúc mà không có kế hoạch so sánh.

**Sau:**

- Xác nhận node trở lại `Ready`, ứng dụng đủ replicas, phân bố Zone phù hợp.
- Kiểm tra `PDB.disruptionsAllowed` phục hồi khi hệ thống Healthy.
- Đo error rate, p95 latency, số connection bị rớt và volume mounts.
- Ghi nhận phiên bản, thời gian drain và điểm cần cải thiện vào runbook lần sau.

## 9. Bài thực hành: deploy, quan sát spread và thử bảo trì node

### 9.1. Chuẩn bị lab an toàn

Sử dụng **ACK cluster lab được ủy quyền**, không sử dụng node pool production hoặc node chứa dữ liệu quan trọng. Điều kiện:

- ACK có ít nhất **2 Zone với worker ECS** và ít nhất **4 node Ready** phân bố tương đối đều. Cluster một Zone vẫn có thể thực hành hostname spread/PDB, nhưng **không chứng minh tính sẵn sàng liên AZ**.
- Kubernetes version của cluster hỗ trợ `policy/v1` PDB và những fields đã dùng. Nếu không hỗ trợ `unhealthyPodEvictionPolicy`, điều chỉnh manifest theo API/version được ACK hỗ trợ.
- Có `kubectl` với context trỏ đến đúng ACK và quyền tạo namespace/Deployment/Service/PDB trong môi trường được phép.
- Có quyền quan sát node labels và đọc events; **quyền drain chỉ dùng nếu được phép quản trị cluster lab**.
- Node pool đủ **CPU/memory/IP headroom** để Pod di chuyển mà không phải chờ tạo ECS mới.
- Chi phí: ECS nodes, ACK, NAT/ALB/NLB (nếu tạo), logs và các dịch vụ bổ sung vẫn có thể phát sinh; đặt ngân sách và kế hoạch cleanup.

> **Không thực hiện `kubectl drain` trên node production để “thử cho biết”.** Drain sẽ tác động đến **mọi Pod có thể evict trên node**, không chỉ Pod `learning-web` của bài học; workload khác có thể có PDB riêng hoặc dữ liệu `emptyDir` chưa lưu.

### 9.2. Bước 1 — Xác nhận topology thật

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

# Chỉ xem labels và taints của node lab.
kubectl describe node <LAB_NODE_NAME>
~~~

Ghi bảng kết quả:

| Node | Zone từ label | Ready | Có taint quan trọng? | CPU/memory available |
| --- | --- | --- | --- | --- |
| `node-a1` | Đo thực tế | Đo | Đo | Đo |
| `node-a2` | Đo thực tế | Đo | Đo | Đo |
| `node-b1` | Đo thực tế | Đo | Đo | Đo |
| `node-b2` | Đo thực tế | Đo | Đo | Đo |

Nếu cluster chỉ có node ở một Zone, điều chỉnh topology của lab hoặc giới hạn bài kiểm tra ở **hostname spread**; không điền giả rằng đã có hai Zone.

### 9.3. Bước 2 — Triển khai manifests

Dùng file `learning-web-ha.yaml` từ Mục 6 đã tạo trong thư mục lab được phép:

~~~bash
# Thao tác thay đổi cluster: CHỈ thực hiện trên ACK lab đúng context.
kubectl apply -f learning-web-ha.yaml

# Đợi Deployment có 4 replicas Available.
kubectl -n demo-ha rollout status deployment/learning-web --timeout=180s

# Quan sát Deployment, Pod và PDB.
kubectl -n demo-ha get deploy,svc,pdb
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
~~~

**Kỳ vọng:** `AVAILABLE=4` nếu cluster đủ capacity và image tải được. PDB khi bốn Pod Ready có `ALLOWED DISRUPTIONS=1`. Nếu chưa đủ bốn Pod Ready, **không tiến hành drain**; kiểm tra scheduler events, image pull, network, storage, readiness.

### 9.4. Bước 3 — Đo spread theo Zone/hostname

Ghép danh sách Pod với Node rồi map Node vào Zone:

~~~bash
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
~~~

Điền:

| Zone | Số Pod thực | Mục tiêu lý tưởng với 4 replicas/2 Zones | Đạt? |
| --- | ---: | ---: | --- |
| Zone A | Đo | 2 | Kiểm tra |
| Zone B | Đo | 2 | Kiểm tra |

Do `ScheduleAnyway` là **soft spread**, 2/2 là **ưu tiên** chứ không phải cam kết cứng. Nếu nhận 3/1 hoặc 4/0, xem node capacity, labels, taints, image pulls và các scoring priorities khác. **Không kết luận Pod đã cân bằng chỉ vì có hai Zone trong node pool**.

### 9.5. Bước 4 — So sánh hard và soft spread trên giấy hoặc staging riêng

Giữ nguyên workload đang hoạt động. Trước khi đổi chính sách thực, tính kết quả bằng bảng:

| Tình huống | Hard: `DoNotSchedule` + `maxSkew:1` | Soft: `ScheduleAnyway` |
| --- | --- | --- |
| 2 Zone, replicas4, đủ capacity | Có thể đạt 2/2 | Ưu tiên 2/2 |
| 2 Zone, Zone A hết node, Zone B còn chỗ | Có thể `Pending` nếu đặt vào B làm skew vượt 1 | Có thể đặt B để giữ năng lực |
| 3 Zone, `minDomains:3`, chỉ còn 2 eligible Zone | Một số Pod sẽ `Pending` khi count vượt min+1 với global min=0 | `minDomains` không dùng được với chế độ soft |
| Hostname hard anti-affinity, replicas4 nhưng chỉ có 3 nodes | Ít nhất 1 Pod `Pending` | Hostname soft có thể co-locate Pod |
| Thiếu CPU/Pod IP ở mọi node | `Pending` bất kể spread mode | `Pending` do resource, không phải ưu tiên |

Muốn kiểm chứng bằng cluster, tạo **Deployment thử riêng với tên/labels khác** và resources nhỏ, không thay hard policy đột ngột trên ứng dụng đang phục vụ. Không dùng sai `labelSelector` dẫn đến các Deployment thử “đếm” Pod của nhau.

### 9.6. Bước 5 — Quan sát PDB và drain một node lab

**Chỉ tiếp tục khi đã được cấp quyền quản trị node pool lab, xác nhận node không chạy workload quan trọng, có đủ capacity thay thế và bốn Pod `learning-web` đều Ready.** Nếu không, dừng ở bước **đọc PDB status**, không thực hiện drain.

~~~bash
kubectl -n demo-ha get pdb learning-web-pdb -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
kubectl -n demo-ha get pods -l app=learning-web -o wide

# Thao tác gây eviction: chỉ dùng tên node LAB đã được kiểm tra.
# Không dùng --force hay --disable-eviction để vượt PDB.
kubectl drain <LAB_NODE_NAME> --ignore-daemonsets --timeout=3m
~~~

Trong quá trình drain, một Pod bị evict; controller tạo Pod thay thế. Nếu replacement Pod mới chưa Ready, PDB có thể chuyển `ALLOWED DISRUPTIONS` từ **1** xuống **0** và ngăn eviction tiếp theo. Nếu vẫn còn Pod khác của workload trên node đó, drain chỉ tiếp tục khi budget hồi phục.

**Nếu drain thất bại:** ghi lại thông báo, xem PDB, events và Pod Pending. Không cưỡng bức xóa Pod. Sau bài thử, **mở lại scheduling của node lab**:

~~~bash
# Chỉ chạy trên node lab đã cordon/drain, sau khi được phép.
kubectl uncordon <LAB_NODE_NAME>

# Kiểm tra Pods, PDB và Node readiness.
kubectl get nodes
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
~~~

Lệnh drain có thể từ chối khi node chứa Pod dùng `emptyDir`, unmanaged Pod hoặc workload khác. **Không thêm `--delete-emptydir-data` hoặc `--force` một cách phản xạ**: các tùy chọn đó có thể xóa dữ liệu tạm hoặc vượt bảo vệ khác. Với cluster production, dùng runbook bảo trì riêng.

### 9.7. Bước 6 — So sánh với rollout Deployment

Trong namespace lab, có thể khởi động lại Deployment để quan sát rolling strategy:

~~~bash
# Thay Pods theo rolling update; chỉ cho ứng dụng lab.
kubectl -n demo-ha rollout restart deployment/learning-web
kubectl -n demo-ha rollout status deployment/learning-web --timeout=180s

# Quan sát replicas và PDB sau khi rollout hoàn tất.
kubectl -n demo-ha get deploy learning-web
kubectl -n demo-ha get pdb learning-web-pdb -o wide
~~~

**Kết luận cần ghi:** rollout chịu điều khiển `maxSurge/maxUnavailable` của Deployment, **không phải PDB trực tiếp**. PDB vẫn phản ánh healthy Pods và có thể khiến drain node khác phải chờ nếu rollout đang giảm readiness.

### 9.8. Bước 7 — Dọn lab

Chỉ khi `demo-ha` là namespace **riêng của bài thử và không có resource dùng chung**, có thể xóa:

~~~bash
# CHỈ dùng sau khi đã xác minh namespace chỉ chứa tài nguyên lab.
kubectl delete namespace demo-ha
~~~

Xác minh node đã **uncordon**, các PDB/Deployments lab không còn và không có tài nguyên Alibaba Cloud ngoài cluster được tạo thêm. Không xóa node pool, vSwitch hoặc resource production để dọn một bài thực hành.

## 10. Các lỗi thường gặp và thứ tự chẩn đoán

### 10.1. `Pending` vì topology/affinity

| Triệu chứng/event | Nguyên nhân có thể | Kiểm tra/giải pháp |
| --- | --- | --- |
| `didn't match Pod's node affinity/selector` | Hard node affinity sai label/Zone, nodeSelector quá hẹp | Xem `kubectl describe pod`, `kubectl get nodes --show-labels`; sửa label/constraint đúng nghiệp vụ |
| `didn't match pod topology spread constraints` | `DoNotSchedule` + `maxSkew/minDomains` không thỏa | Đếm Pod theo eligible domains; sửa rule hoặc thêm capacity đúng Zone |
| `didn't match pod anti-affinity rules` | Hard anti-affinity, không đủ hostname hoặc Pod selector quá rộng | Tăng số node, đổi soft nếu phù hợp, giới hạn selector |
| `Insufficient cpu/memory` | Node hết resource requests khả dụng | Kiểm tra resource requests, quota, node autoscaling |
| `had untolerated taint` | Pod không có toleration, node tainted | Đối chiếu taints; không thêm toleration tùy tiện vào node dành riêng |
| Node thiếu `topology.kubernetes.io/zone` | Label topology thiếu/sai, node không được tính | Kiểm tra loại node, plugin, pool labels; sửa theo quy trình ACK |
| Pod bị `Pending` sau AZ lỗi | Hard spread/minDomains hoặc PV gắn Zone cũ | Tính lại eligible domains; kiểm tra PV/nodeAffinity, data failover |
| Pod lỗi `volume node affinity conflict` | PV/Cloud Disk chỉ hợp lệ AZ nhất định | Xem PV/StorageClass/CSI, không ép mount qua AZ trái phép |
| Pod trước đây ở một Node vẫn ở đó sau thêm node | Constraint chỉ xét **lúc scheduling**, không tự rebalance | Lên lịch rollout/drain có kiểm soát nếu cần đổi placement |
| Node autoscaler không bổ sung được node | Không có inventory, thiếu vSwitch IP, quota hoặc mô phỏng node không thỏa hard rules | Xem autoscaler logs/events, pool/Zone/instance type và hạn mức |

### 10.2. PDB và eviction

| Triệu chứng | Khả năng | Hướng xử lý |
| --- | --- | --- |
| `kubectl drain` báo vi phạm PDB | `disruptionsAllowed=0` | Kiểm tra healthy Pods, tăng replica hoặc chữa Pod chưa Ready |
| PDB chọn 0 Pods | Selector khác label Pod template/namespace | Sửa selector và xác nhận owner phù hợp |
| `PDB minAvailable=100%` chặn mọi drain | Không cho phép mất Pod tự nguyện | Chọn budget có headroom, tăng replica hoặc maintenance plan phù hợp |
| PDB có `currentHealthy` thấp | Readiness fail, Pod CrashLoop, Pending hoặc image pull lỗi | Kiểm tra ứng dụng, image, probe, scheduler trước |
| Unhealthy Pod làm drain kẹt | `IfHealthyBudget` mặc định và Pod chưa Ready | Kiểm tra `unhealthyPodEvictionPolicy: AlwaysAllow` khi version hỗ trợ; sửa nguyên nhân Pod lỗi |
| Deploy rollout gây mất nhiều Pod hơn PDB tưởng cho phép | Deployment controller tuân theo rollout strategy, không PDB trực tiếp | Sửa `maxSurge`/`maxUnavailable`, readiness và test rollout |
| Node bị hỏng dù PDB chặt | PDB không ngăn involuntary disruptions | Multi-node/AZ, nhiều replicas, recovery và backups |
| ACK upgrade timeout vì Pod chưa di chuyển | PDB, hard scheduling, thiếu capacity, storage dependency | Xem drain events, node pool headroom, PV và app readiness |
| Nhiều PDB match một Pod | Selector chồng lấn | Tách phạm vi selector, một PDB cho một tập Pod đúng |
| Pod vẫn được xóa qua `kubectl delete pod` | Direct delete không theo Eviction API | Tăng quyền bảo vệ thao tác, quy trình audit/RBAC, không xem PDB là khóa xóa |

### 10.3. Quy trình điều tra

1. **Đúng context và namespace chưa?** Kiểm tra `kubectl config current-context`, `kubectl get pods -A`.
2. **Pod đã `Pending` hay `Running but NotReady`?** Xem `kubectl describe pod`, events và probes.
3. **Node/Zone có sẵn?** Xem `kubectl get nodes -L topology.kubernetes.io/zone`, capacity, taints, quota.
4. **Constraints có mâu thuẫn?** Kiểm tra nodeSelector, nodeAffinity, podAffinity/anti-affinity và **tất cả** topologySpreadConstraints.
5. **Volume/network có chặn không?** Xem PVC/PV topology, CNI/ENI, image pulls và security.
6. **Nếu drain bị kẹt**, xem PDB `ALLOWED DISRUPTIONS`, `currentHealthy`, `desiredHealthy` và các workload khác cùng node.
7. **Nếu là ACK upgrade**, xem node pool upgrade history, stage, timeout, cluster autoscaler và sự thay đổi OS/runtime.
8. **Sau khi khắc phục**, xác minh replica Ready, phân bố thực, SLO latency/error rate và thời gian drain hồi phục.

Không có một YAML “one size fits all”. Ưu tiên xác định **ràng buộc nào là bắt buộc vì an toàn và ràng buộc nào chỉ để tối ưu** trước khi sửa `DoNotSchedule` thành `ScheduleAnyway` hoặc giảm PDB.

## 11. Giám sát và chi phí: HA là kết quả vận hành, không chỉ cấu hình

### 11.1. Metrics nên có

| Lớp | Chỉ số/nguồn | Điều cần quan sát |
| --- | --- | --- |
| Application | HTTP 5xx, p95/p99 latency, active connections | Service có mất traffic khi node đổi không? |
| Pod readiness | Ready vs desired replicas, restart count | Có bao nhiêu replica thực sự phục vụ? |
| Placement | Replica per Zone/per hostname | Spread có đúng mục tiêu và thay đổi sau reschedule không? |
| Scheduling | Pending age, `FailedScheduling` rate, scheduler latency | Ràng buộc hard/capacity có gây thiếu Pod không? |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Drain có thể bắt đầu/tiếp tục không? |
| Node pools | Ready nodes/Zone, autoscaler attempts, spot vs stable | Có headroom ở mỗi AZ và đủ vSwitch IP không? |
| Lifecycle | Drain duration, eviction failures, upgrade timeout | Node maintenance có bị mắc kẹt? |
| Storage | PVC binding, disk topology, attach/mount failures | Dữ liệu có hoạt động khi Pod sang Zone khác không? |
| Networking | ALB/NLB target health, cross-zone traffic | Traffic có được phân phối/chuyển đúng không? |
| Billing | ECS/node count, inter-AZ data transfer, LB/egress | Chi phí HA có vượt budget không? |

Có thể dùng **ACK Console, Kubernetes Events, CloudMonitor/Prometheus-compatible monitoring, SLS** theo các component đã triển khai. PDB status là thông tin từ Kubernetes API; để cảnh báo tự động cần một collector/exporter có khả năng thu metrics tương ứng. Không suy ra mọi metric đã sẵn có trong CloudMonitor nếu chưa cài agent/integration.

### 11.2. Đánh đổi giữa HA, hiệu năng và chi phí

- **Trải nhiều AZ** giảm rủi ro mất một Zone nhưng tăng khả năng **cross-zone latency/traffic cost** giữa ứng dụng, database và cache.
- **Co-locate bằng affinity** có thể giảm latency nhưng tập trung lỗi khi những Pod quan trọng cùng node/Zone.
- **Spread cứng** giữ fault-domain isolation tốt trong điều kiện đủ node nhưng có thể gây thiếu replicas khi AZ mất capacity.
- **PDB cứng** tránh tự nguyện mất nhiều Pod cùng lúc, nhưng làm upgrade/drain bị chặn khi node không đủ headroom.
- **Nhiều node và replicas** tăng chi phí compute; cần cân đối với RTO, RPO và SLO nghiệp vụ.
- **Node autoscaling** giúp bù capacity nhưng có thời gian khởi động ECS và phụ thuộc inventory; không cam kết thay thế trước deadline bảo trì.
- **Stateful workloads** cần thiết kế storage/replication thật, không coi topology spread là cơ chế nhân bản dữ liệu.

Mục tiêu không phải “mọi lúc 2/2 tuyệt đối”, mà là **giữ đủ request phục vụ và có kế hoạch phục hồi**, với phân bố topology được đo và trade-off được chấp nhận có chủ đích.

## 12. Bài tập tình huống tổng hợp

### 12.1. Bối cảnh

Một hệ thống Spring Boot trên ACK phục vụ **50.000 học viên đồng thời**. Ứng dụng dùng ALB/Ingress, API stateless và RDS HA. Cluster nằm trong một Region Alibaba Cloud, có **3 AZ** nhưng node pool hiện tại chỉ chạy ở hai AZ; một số Pod bị dồn vào cùng node. Nhóm định nâng cấp node pool ACK vào cuối tuần. Workload có **6 replicas**, PDB hiện tại `minAvailable: 6` và vài node có dung lượng gần hết.

### 12.2. Câu hỏi thiết kế và vận hành

1. Chỉ ra những điểm sai ở kiến trúc: 3 AZ trong Region không đồng nghĩa cluster đủ node/Pod trên cả 3 AZ; `minAvailable: 6` với 6 replicas sẽ làm gì với drain?
2. Đề xuất số node và vSwitch cho **3 AZ**, node pool balancing và headroom cần cho một lần bảo trì; xem xét quota/khả năng cấp ECS.
3. Viết topology spread yêu cầu **`maxSkew: 1` theo Zone**. So sánh `DoNotSchedule` với `ScheduleAnyway` khi AZ thứ ba thiếu node.
4. Khi chọn `minDomains: 3`, mô phỏng chỉ có hai Zone eligible và 6 replicas mong muốn. Có bao nhiêu Pod có thể Pending và tại sao?
5. Viết pod anti-affinity **preferred** theo hostname, so sánh với hard anti-affinity nếu chỉ có 5 node cho 6 replica.
6. Đề xuất node affinity ưu tiên On-Demand/ổn định cho API; workload batch có thể ưu tiên Spot hoặc ECI theo chính sách riêng.
7. Chọn PDB phù hợp: ví dụ `minAvailable: 5` hoặc `maxUnavailable: 1` cho 6 replicas; nêu điều kiện để drain bắt đầu được.
8. Thiết kế Deployment RollingUpdate riêng: với `replicas: 6`, `maxSurge: 1`, `maxUnavailable: 0`, giải thích vì sao PDB không thay thế rollout strategy.
9. Vẽ thứ tự **cordon → eviction → replacement Pod → readiness → tiếp tục drain** và điểm có thể bị kẹt.
10. Lập danh sách các bằng chứng trước upgrade: Ready Pods, PDB `disruptionsAllowed`, node pool health, capacity, PV topology, ingress health và backup.
11. Giả sử một Zone chết thật, giải thích vì sao PDB **không** chặn mất Pod và cách scheduler/cluster autoscaler khôi phục, kể cả nguy cơ hard topology constraints gây `Pending`.
12. Đánh giá tác động cross-AZ traffic, phí ECS dự phòng và yêu cầu data locality của RDS/OSS/NAS.
13. Thiết kế dashboard với pending Pods, replica-per-Zone, PDB status, drain duration, 5xx và p95 latency.
14. Viết runbook rollback/khôi phục khi node upgrade dừng do PDB, không dùng `--force` để vượt kiểm soát.

### 12.3. Ma trận đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Fault domains | Node/Pod thực sự trải nhiều node/Zone; không chỉ có cấu hình YAML |
| Topology | `topologyKey`, `maxSkew`, `minDomains` được chọn có lý do |
| Affinity | Phân biệt hard/soft và pod vs node affinity; selector đúng |
| PDB | Có budget chấp nhận bảo trì; phân biệt eviction có chủ đích với node crash |
| Rollout | `maxSurge/maxUnavailable` tương thích readiness và PDB |
| Capacity | Có headroom, autoscaler phù hợp Zone/volume/IP constraints |
| Storage | Dữ liệu bền vững/replication; PVC không bị buộc sang Zone không hỗ trợ |
| Observability | Đo `Ready`, `Pending`, `disruptionsAllowed` và thời gian drain |
| Security | Chỉ người có quyền mới thay node pool/PDB; thao tác được audit |
| Chi phí | Nhìn thấy chi phí replica/headroom và cross-zone traffic |
| Lab | Đã kiểm tra context, manifest, rollout, PDB và phục hồi sau drain |
| An toàn | Không force eviction/delete Pod production để kiểm thử |

### 12.4. Câu hỏi tự kiểm tra

1. `topologySpreadConstraints` khác `podAntiAffinity` ở điểm nào?
2. `topology.kubernetes.io/zone` và `kubernetes.io/hostname` biểu diễn hai cấp fault domain ra sao?
3. Khi có counts `[2, 2, 1]` và `maxSkew: 1`, Pod mới nên schedule vào Zone nào với `DoNotSchedule`?
4. `ScheduleAnyway` có bảo đảm đặt Pod đúng Zone ít replica nhất không?
5. `minDomains: 3` có thể làm Pod `Pending` khi chỉ còn 2 Zone không?
6. `IgnoredDuringExecution` trong node affinity có nghĩa Pod sẽ bị đuổi nếu label node thay đổi không?
7. Có cả `nodeSelector` và hard nodeAffinity, scheduler cần thỏa bao nhiêu điều kiện?
8. Vì sao hard anti-affinity theo hostname có thể làm replica thứ sáu `Pending` nếu chỉ có năm node?
9. PDB `minAvailable: 3` với 4 replicas đang Ready cho phép bao nhiêu voluntary evictions đồng thời?
10. PDB có chặn node hỏng, mất Zone, Spot ECS bị thu hồi bắt buộc không?
11. `kubectl delete pod` có được PDB bảo vệ giống `kubectl drain` không?
12. PDB có giới hạn trực tiếp Deployment RollingUpdate không?
13. Vì sao một Pod `Running` nhưng NotReady chưa làm `disruptionsAllowed` tăng?
14. Khi ACK nâng cấp node bằng disk replacement, PDB liên quan thế nào đến drain?
15. Khi PDB chặn drain, có nên dùng `--force` để vượt budget không?
16. Node mới được thêm vào Zone mới có tự di chuyển mọi Pod cũ sang Zone đó không?
17. Nếu PVC dùng cloud disk ở Zone A, Pod có thể tự do chạy ở Zone B không?
18. Vì sao chi phí HA phải tính thêm cross-zone traffic và node headroom?

**Định hướng đáp án:** (1) Spread tính số replica theo topology domain, anti-affinity xét sự hiện diện Pod matching; (2) Zone vs một node; (3) Zone C; (4) không, chỉ ưu tiên; (5) có; (6) không; (7) tất cả yêu cầu hard; (8) thiếu hostname riêng; (9) một khi tất cả Healthy; (10) không; (11) không; (12) không, rollout strategy mới điều khiển; (13) PDB xét Ready; (14) drain dùng Eviction API và tôn trọng PDB; (15) không, phải sửa nguyên nhân/được phê duyệt; (16) không, chỉ các Pod được schedule mới xét; (17) chỉ khi volume topology/replication cho phép; (18) đây là chi phí thực của dự phòng fault domain.

## 13. Tổng kết và nguồn tham khảo

**Topology spread**, **node/pod affinity** và **PodDisruptionBudget** bổ trợ lẫn nhau:

- **Spread** giúp replica không dồn vào một fault domain, nhưng phải chọn cứng/mềm dựa trên capacity và mục tiêu phục hồi.
- **Affinity/anti-affinity** biểu diễn yêu cầu node, colocate hoặc tách replica; hard constraints quá chặt có thể làm Pod không schedule được.
- **PDB** giới hạn eviction tự nguyện khi drain/nâng cấp ACK; không bảo vệ khỏi sự cố bất ngờ hoặc thay đổi trực tiếp của Deployment.
- **Ứng dụng thật** cần đủ replicas, readiness, graceful shutdown, node pool đa Zone, storage topology đúng và dashboard xác nhận phân bố/khả năng phục vụ.
- **Bảo trì an toàn** nghĩa là quan sát budget, thay Pod theo capacity khả dụng và không cưỡng bức vượt PDB khi chưa đánh giá ảnh hưởng.

### Tài liệu chính thức Kubernetes

- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Assign Pods to Nodes: nodeSelector, affinity, anti-affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Specifying a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — Disruptions: voluntary, involuntary and eviction](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Perform a Rolling Update on a Deployment](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)

### Tài liệu chính thức Alibaba Cloud ACK

- [ACK — Recommended HA configurations for ACK clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration)
- [ACK — Upgrade a node pool; drain và PDB](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates)
- [ACK — Upgrade clusters and prepare nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/)
- [ACK — Node pool concepts and lifecycle](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-overview)
- [ACK — Spread ECI-based Pods across Zones and configure affinities](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/spread-elastic-container-instance-based-pods-across-zones-and-configure-affinities)
