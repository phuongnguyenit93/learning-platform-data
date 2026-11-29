# Ảnh hưởng của requests, volume và ràng buộc topology tới lập lịch Pod

## 1. Vấn đề thực tế: Pod Pending không nhất thiết do thiếu CPU

Một ứng dụng được triển khai bằng Deployment với ba replica. Cluster còn CPU và RAM theo dashboard, nhưng một Pod đứng ở trạng thái `Pending` và sự kiện báo `0/3 nodes are available`. Đội vận hành thử tăng số node, tuy nhiên Pod vẫn không được đặt. Nguyên nhân có thể là PVC đã gắn với một availability zone cụ thể, trong khi Pod bắt buộc chạy ở zone khác qua `nodeAffinity`; hoặc Pod bị ràng buộc anti-affinity/topology spread khiến không còn node hợp lệ.

**Kubernetes scheduler không chỉ tìm node "còn tài nguyên".** Nó phải tìm node thỏa **tất cả điều kiện bắt buộc** về tài nguyên, trạng thái node, taint, nhãn, volume và vị trí tương đối với các Pod khác. Chỉ sau đó scheduler mới ưu tiên giữa các node hợp lệ.

Bài thuộc chương **Lập lịch Pod** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, nơi người học thực hành điều phối Pod, Deployment, Service, networking, lưu trữ, RBAC và autoscaling theo trạng thái mong muốn, đồng thời biết quan sát và khắc phục sự cố workload an toàn.

Sau bài học, bạn sẽ có thể:

1. Mô tả các bước lọc node, chấm điểm và gán Pod của scheduler.
2. Phân biệt `requests` với `limits` và mức sử dụng thực tế; đọc `Node Allocatable` cùng tổng request đã cấp phát.
3. Hiểu cách PVC/PV, StorageClass, CSI topology, `WaitForFirstConsumer`, access mode và volume attach limit ảnh hưởng tới nơi Pod có thể chạy.
4. Phân biệt `nodeSelector`, node affinity, taint/toleration, pod affinity/anti-affinity và `topologySpreadConstraints`.
5. Phân tích một Pod không thể schedule do **tổ hợp** nhiều ràng buộc, thay vì tìm lỗi trong từng cơ chế riêng lẻ.
6. Dùng `kubectl describe pod`, Node conditions, Events và trạng thái PVC để tìm nguyên nhân `FailedScheduling`.
7. Thực hành trên cluster lab với một Pod schedule được, một Pod bị chặn bởi label không tồn tại, và một ví dụ phân bố topology có điều kiện.
8. Lập quy trình điều chỉnh requests, storage và topology mà không làm mất dữ liệu hoặc giảm availability trên production.

> **Phạm vi lab:** Không cố làm cạn CPU/RAM, không taint/cordon/drain node thật và không sửa nhãn node dùng chung. Mọi thao tác ghi đều giới hạn trong namespace lab được xác nhận. Những ví dụ PVC cần StorageClass có thật chỉ là phần **tùy chọn**.

## 2. Scheduler chọn node như thế nào?

Pod được tạo với `spec.nodeName` rỗng sẽ chờ scheduler xử lý nếu không có cơ chế đặc biệt khác. Khi gán Pod vào node, scheduler phải xét một tập điều kiện; có thể hiểu quá trình ở mức khái niệm:

```mermaid
flowchart TD
    A["Pod mới: spec.nodeName chưa có"] --> B["Đọc snapshot node, Pod, PV/PVC và policy"]
    B --> C{"Filter: node có thỏa tất cả ràng buộc bắt buộc?"}
    C -->|Không có node hợp lệ| D["Pod Pending / PodScheduled=False"]
    D --> E["Event FailedScheduling, chờ thay đổi và thử lại"]
    E --> B
    C -->|Có một hoặc nhiều node hợp lệ| F["Score: ưu tiên các node hợp lệ"]
    F --> G["Chọn node và thực hiện binding"]
    G --> H["Kubelet trên node chuẩn bị Pod, volume và image"]
    H --> I["Container chạy, probes xác định Ready"]
```

Đây là mô hình logic chứ không phải một phép thử đồng bộ duy nhất. Scheduler dùng nhiều plugin trong framework và cập nhật trạng thái bất đồng bộ; với PVC, quá trình giả định volume binding/provisioning còn có những bước dự trữ/đồng bộ riêng.

### 2.1. Hard constraints và soft preferences

| Loại quyết định | Ví dụ | Khi không đáp ứng |
| --- | --- | --- |
| **Bắt buộc (hard)** | Node còn đủ requests, node selector, required node affinity, PV node affinity, untolerated `NoSchedule` taint, required pod anti-affinity, topology spread `DoNotSchedule` | Node bị loại ở bước Filter; nếu không còn node hợp lệ, Pod `Pending` |
| **Ưu tiên (soft)** | Preferred node affinity, preferred pod anti-affinity, topology spread `ScheduleAnyway` | Vẫn có thể schedule lên node không tối ưu nếu hard constraints cho phép |
| **Điều kiện sau scheduling** | Image pull, volume attach/mount thực tế, khởi động container, readiness probe | Pod có thể đã có `spec.nodeName` nhưng chưa `Running` hoặc chưa `Ready` |

**Không nhầm `Pending` với lỗi scheduler trong mọi trường hợp.** Pod đã gán node vẫn có thể ở phase `Pending` do image pull, tạo sandbox hoặc mount volume đang chờ. Khi chẩn đoán, kiểm tra `PodScheduled` và `spec.nodeName` trước tiên.

### 2.2. Requests, volume và topology giao nhau như thế nào?

Ví dụ cluster có ba node:

| Node | Zone | CPU allocatable còn tính theo requests | PVC có thể dùng | Nhãn workload |
| --- | --- | ---: | --- | --- |
| `worker-a` | `zone-a` | 1.0 CPU | PVC ở `zone-a` | `tier=batch` |
| `worker-b` | `zone-b` | 2.0 CPU | PVC ở `zone-b` | `tier=web` |
| `worker-c` | `zone-b` | 0.5 CPU | PVC ở `zone-b` | `tier=batch` |

Pod yêu cầu **0.8 CPU**, PVC đã ràng buộc vào `zone-a` và `nodeSelector: tier=web`:

- `worker-a` đủ CPU, đúng zone của PVC, **nhưng không có nhãn `tier=web`**.
- `worker-b` đủ CPU, có `tier=web`, **nhưng không thuộc zone PVC**.
- `worker-c` không đủ CPU và cũng không đúng zone.
- Kết quả: **không có node hợp lệ**, dù tổng CPU rảnh của cluster có vẻ đủ.

Đây là bài toán giao của các tập ràng buộc, không phải “scheduler chưa tìm đủ lâu”. Muốn giải quyết phải thay **ít nhất một giả định**: cấp volume ở topology phù hợp, sửa nhãn/affinity theo chính sách, thay kiến trúc lưu trữ hoặc chọn node pool có cả capacity lẫn volume accessibility.

## 3. Requests quyết định điều kiện về tài nguyên

### 3.1. Scheduler xem `requests`, không chỉ CPU/RAM đang dùng

Trong Pod template, mỗi container có thể khai báo:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
    ephemeral-storage: "512Mi"
```

- `requests.cpu: 250m` tương đương **0.25 CPU** cần được xét khi đặt Pod.
- `requests.memory: 256Mi` tương đương 256 mebibytes dự trù.
- `requests.ephemeral-storage: 128Mi` bổ sung ngân sách local ephemeral storage cho placement khi tài nguyên được hỗ trợ.
- `limits` kiểm soát mức sử dụng trong lúc chạy theo cơ chế từng tài nguyên; **không phải** đầu vào thay thế cho requests ở Filter.

Node có CPU 4 vCPU nhưng các Pod trên đó đã có tổng `requests.cpu=3.9` thì một Pod mới request `250m` có thể **không schedule được lên node đó**, ngay cả khi `kubectl top node` đang chỉ ra CPU dùng thực tế rất thấp.

**Không dùng `kubectl top` để kết luận scheduler "sai".** `kubectl top` chủ yếu phản ánh sử dụng CPU/RAM gần hiện tại; scheduler dùng snapshot các yêu cầu tài nguyên đã đăng ký cùng Node Allocatable và các quy tắc của scheduler.

### 3.2. Node Capacity khác Node Allocatable

Node `status.capacity` là tài nguyên node báo cáo ở cấp tổng, còn `status.allocatable` là lượng tài nguyên Kubernetes dự kiến cho Pods sau phần dành cho hệ thống và các ngưỡng liên quan.

```text
Node Capacity
  - phần dành cho kube/system
  - phần dự trữ theo cấu hình node
  - các yếu tố allocatable/eviction tương ứng
≈ Node Allocatable dành cho Pods
```

Không lấy đúng công thức trừ đơn giản này để tính mọi Node Allocatable vì thành phần và cấu hình khác nhau giữa cluster; hãy đọc **giá trị Node Allocatable thực tế** từ API.

Ví dụ node có `allocatable.cpu: 3900m`, tổng Pod requests đã cấp là `3700m`, chỉ còn **200m** theo cách tính giản lược. Một Pod request 300m có thể nhận `Insufficient cpu` dù dashboard báo mức dùng CPU hiện tại dưới 10%.

### 3.3. Tổng requests ở Pod nhiều container

Với Pod chỉ có hai app container:

```yaml
containers:
  - name: web
    image: nginx:stable-alpine
    resources:
      requests:
        cpu: "200m"
        memory: "128Mi"
  - name: proxy
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    resources:
      requests:
        cpu: "100m"
        memory: "64Mi"
```

Tổng requests app containers trong ví dụ là **300m CPU và 192Mi RAM**.

**Với init container, cách tính tinh vi hơn:** Init container thông thường chạy tuần tự nên scheduler xét **mức request đỉnh của từng pha init**, không cộng tất cả init thông thường như chúng cùng chạy. Native sidecar được khai báo trong `initContainers` với `restartPolicy: Always` có thể tiếp tục chạy cùng app, nên phải tính phần tài nguyên chồng lấn đó. Ngoài ra có thể có Pod overhead hoặc tính năng pod-level resources tùy phiên bản/cấu hình.

Vì vậy không được tính tài nguyên bằng cách cộng tất cả phần tử `spec.initContainers[]` với tất cả `spec.containers[]` trong mọi trường hợp. Để điều tra cụ thể, đọc Pod spec, Node `Allocated resources` và quy tắc phiên bản cluster đang sử dụng.

### 3.4. Không khai báo request có thể tạo overcommit

Một container không khai báo requests CPU/memory thường đóng góp rất ít hoặc bằng 0 vào tài nguyên được scheduler dùng để dự trù, **trừ khi admission/defaulting đã đặt request**.

**Nuance quan trọng:** Nếu chỉ khai báo `limits.cpu` hoặc `limits.memory` mà không khai báo request tương ứng và không có cơ chế mặc định khác, Kubernetes có thể sao chép limit thành request lúc admission. Vì vậy đừng kết luận "không có trường requests trong file YAML" đồng nghĩa effective request luôn bằng 0; hãy đọc **Pod object sau admission**.

Requests quá thấp khiến nhiều Pod được schedule dù cùng lúc có thể dùng nhiều tài nguyên hơn, kéo theo contention/OOM/eviction. Requests quá cao khiến Pod `Pending` và lãng phí capacity đặt chỗ. Chọn request dựa trên phân phối tải và đo đạc thay vì luôn đặt bằng mức sử dụng cực đại.

### 3.5. Extended resources, GPU và các giới hạn khác

Với GPU hoặc thiết bị được device plugin công bố, scheduler xét **extended resources** như `nvidia.com/gpu` theo tài nguyên node có. Ví dụ một Pod request 1 GPU không thể chạy trên node chỉ có CPU/RAM dù còn rất nhiều capacity.

Ngoài CPU, RAM, ephemeral-storage, các ràng buộc khác có thể gồm:

- Giới hạn số Pod mỗi node (ví dụ tài nguyên `pods` trong Node status).
- Host ports hoặc những hạn chế network/node tương ứng.
- ResourceQuota/LimitRange ở namespace: thường chặn ở admission, **trước khi** Pod được scheduler xét.
- Các extended resources có tính nguyên/thiết bị cụ thể.
- Topology và driver/thiết bị cho workload đặc thù.

Không giải thích mọi `FailedScheduling` bằng CPU hoặc memory khi Pod còn yêu cầu GPU, host port hoặc một volume chỉ nằm trên một node.

## 4. PersistentVolume và PVC có thể giới hạn nơi đặt Pod

Một Pod tham chiếu PVC:

```yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
```

Phần này là đoạn trích Pod spec, chưa phải manifest hoàn chỉnh. Scheduler không chỉ kiểm tra tên claim có xuất hiện; nó cần xét binding và những ràng buộc của volume tương ứng.

### 4.1. PVC, PV, StorageClass và CSI

| Thành phần | Trách nhiệm liên quan scheduling |
| --- | --- |
| **PVC** | Khai báo dung lượng, access mode và StorageClass; Pod yêu cầu dùng đúng claim |
| **PV** | Đại diện volume có thông tin capacity, access mode, topology và `nodeAffinity` nếu có |
| **StorageClass** | Chỉ định provisioner, tham số, reclaim policy và `volumeBindingMode` |
| **CSI driver/provisioner** | Tạo volume ở nơi được hỗ trợ, công bố topology và attach/mount theo driver |
| **Scheduler** | Kiểm tra tính phù hợp volume binding/topology, phối hợp các bước cần thiết trong scheduling |
| **Kubelet/CSI node plugin** | Sau khi Pod được gán node, thực hiện các bước mount/volume setup để container sử dụng |

**`PVC.status.phase: Bound` không tự chứng minh Pod có thể chạy trên bất kỳ node nào.** PV đã bound có thể có `nodeAffinity` giới hạn zone/hostname, hoặc access mode/attach constraint khiến node mới không dùng được.

### 4.2. PV node affinity và zone

Một PV có thể khai báo điều kiện node affinity (minh họa, **không phải PV hoàn chỉnh để apply**):

```yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

Nếu PVC của Pod đã bound vào PV này, Pod chỉ nên được schedule lên các node đáp ứng topology mà PV hỗ trợ. Nếu Node affinity trong Pod lại yêu cầu `zone-b`, scheduler có thể báo `volume node affinity conflict`.

Một volume block cloud gắn với một AZ thường không thể được attach tùy ý trên node AZ khác. Đổi `nodeSelector` để ép Pod sang AZ mới **không tự di chuyển dữ liệu volume**. Cần cơ chế snapshot/replication/migration hoặc storage topology đúng theo quy trình.

### 4.3. `Immediate` so với `WaitForFirstConsumer`

`StorageClass.volumeBindingMode` là chìa khóa hiểu thời điểm PVC được cấp/bind.

| Mode | Khi nào bind/provision? | Ảnh hưởng |
| --- | --- | --- |
| `Immediate` | Binding/provisioning được bắt đầu ngay khi PVC được tạo, không đợi biết vị trí Pod consumer | Volume có thể được cấp ở topology không phù hợp với ràng buộc khác của Pod |
| `WaitForFirstConsumer` | Đợi có Pod sử dụng claim và scheduler xem xét cả ràng buộc Pod lẫn storage | Cho phép quyết định zone/node phù hợp trước khi provision/bind trong các kịch bản được hỗ trợ |

`WaitForFirstConsumer` đặc biệt hữu ích khi storage có topology như local PV hoặc volume zonal. Nó **không bảo đảm** provision thành công nếu không đủ capacity, driver không hỗ trợ hoặc tất cả node đều bị loại bởi các ràng buộc khác.

**Hai lưu ý quan trọng:**

1. Với PVC thuộc StorageClass `WaitForFirstConsumer`, trạng thái `Pending` **trước khi có Pod consumer được schedule** có thể hoàn toàn bình thường; không vội kết luận PVC hỏng.
2. Nếu người dùng gán thẳng `spec.nodeName` cho Pod, có thể **bỏ qua scheduler**, khiến cơ chế `WaitForFirstConsumer` không hoạt động đúng và PVC còn Pending. Nếu phải ràng buộc một node, dùng `nodeSelector` hoặc node affinity để scheduler vẫn tham gia.

```mermaid
flowchart LR
    Pod["Pod có CPU/RAM, affinity, PVC"] --> Sch["Scheduler xét node và volume"]
    PVC["PVC chưa bound, StorageClass WFFC"] --> Sch
    SC["CSI topology và StorageClass"] --> Sch
    Sch --> Decision{"Có node hợp lệ?"}
    Decision -->|Không| Pending["Pod Pending, kiểm tra FailedScheduling"]
    Decision -->|Có| Bind["Chọn node / hỗ trợ binding hoặc provisioning"]
    Bind --> Vol["PV/PVC Bound và attach/mount theo CSI"]
    Vol --> Run["Kubelet khởi động Pod"]
```

### 4.4. Access modes và attach limits

- `ReadWriteOnce` (**RWO**) thường nghĩa volume có thể được mount read-write bởi **một node tại một thời điểm**; nó **không** tự bảo đảm chỉ một Pod trên cùng node được dùng.
- `ReadWriteOncePod` (**RWOP**) nhắm tới yêu cầu chỉ **một Pod** được dùng volume đó, trong môi trường/CSI driver hỗ trợ.
- `ReadWriteMany` (**RWX**) cho phép mount read-write trên nhiều node **nếu storage backend và driver hỗ trợ**.
- CSI hoặc cloud provider có thể giới hạn **số volume attach trên một node**. Pod có thể không được schedule hoặc gặp lỗi attach khi vượt giới hạn, dù CPU/RAM đủ.
- Pod dùng nhiều PVC với các PV bị giới hạn ở các zone/node **không giao nhau** có thể hoàn toàn không có vị trí khả thi.

Ví dụ Pod A và Pod B sử dụng cùng PVC RWO trên hai node khác nhau có thể gây multi-attach conflict. Giải pháp không phải xóa PVC để "thử lại" khi dữ liệu quan trọng; cần xác định access mode, detach/attach, node placement và thiết kế chia sẻ đúng.

### 4.5. Các volume không nên đánh đồng

| Volume | Tác động thường gặp lên scheduling |
| --- | --- |
| `emptyDir` trên đĩa | Không có PV topology riêng, nhưng `requests.ephemeral-storage` và capacity node ảnh hưởng |
| `emptyDir.medium: Memory` | Tính vào ngân sách memory/pressure khi dùng tmpfs |
| PVC với PV zonal/local | Có node/zone affinity, khả năng attach/bind |
| Generic ephemeral volume qua PVC | Có thể dùng cơ chế CSI/StorageClass topology và phải xét volume binding |
| `hostPath` | Ràng buộc thực tế tới dữ liệu/node cụ thể; rủi ro bảo mật và portability; không nên dùng cho dữ liệu production trừ trường hợp được kiểm soát |
| Projected Secret/ConfigMap | Thường không có PV zone affinity, nhưng vẫn cần object tồn tại và kubelet có thể mount sau scheduling |

Đặt tên là “ephemeral” không có nghĩa volume không tạo constraint. Phải đọc loại volume, StorageClass, driver và topology thực tế.

## 5. Node selector và node affinity

### 5.1. `nodeSelector`: một yêu cầu nhãn đơn giản

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
```

Scheduler chỉ chọn node có nhãn `kubernetes.io/os=linux`, đồng thời thỏa **mọi** yêu cầu khác. Chỉ nhìn `kubectl get nodes` ở cột STATUS không đủ; cần đọc node labels.

```bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os -L topology.kubernetes.io/zone
```

Nhãn node là metadata được vận hành bằng chính sách cluster; không tự gắn nhãn “gpu” hoặc “zone-a” lên node chỉ để đánh lừa scheduler khi node không có khả năng tương ứng.

### 5.2. Required node affinity: điều kiện bắt buộc

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
                - zone-b
```

Ý nghĩa: Pod chỉ được schedule ở node có nhãn zone thuộc `zone-a` hoặc `zone-b`; nếu node không có nhãn đó, không đáp ứng điều kiện.

Trong `nodeSelectorTerms`, các term có ngữ nghĩa **OR**, còn các `matchExpressions` trong **một term** thường được kết hợp **AND**. Đồng thời, `nodeSelector` (nếu có) và required node affinity đều phải được thỏa; không phải một cái thay thế cái còn lại.

### 5.3. Preferred node affinity: ưu tiên chứ không bảo đảm

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: ["zone-a"]
```

Pod sẽ **ưu tiên** node ở `zone-a` theo scoring, nhưng vẫn có thể vào zone khác nếu phù hợp các điều kiện bắt buộc và kết quả scoring tổng thể. Đây không phải cam kết tuyệt đối “80% Pod ở zone-a”.

### 5.4. `IgnoredDuringExecution` không có nghĩa Pod sẽ tự di chuyển

Với các dạng affinity trên, tên `IgnoredDuringExecution` nói rằng thay đổi nhãn node sau khi Pod đã được schedule **không khiến scheduler tự dời/evict Pod** để khớp điều kiện mới. Nếu yêu cầu chuyển Pod sang nhóm node khác, phải thiết kế rollout/drain/eviction và đảm bảo storage/network được hỗ trợ.

Đừng sửa nhãn node rồi kết luận Pod đang chạy sai chỉ vì vị trí không đổi; đây là hành vi dự kiến cho mô hình affinity này.

## 6. Taint và toleration là một chiều lọc khác

Node có taint có thể từ chối một số Pod:

```bash
kubectl describe node NODE_NAME
```

Đọc mục `Taints` sau khi thay `NODE_NAME` bằng node thật. Những effect phổ biến:

| Effect | Ý nghĩa khái quát |
| --- | --- |
| `NoSchedule` | Pod không toleration phù hợp sẽ không được schedule mới lên node |
| `PreferNoSchedule` | Scheduler cố tránh node nhưng không phải điều kiện bắt buộc tuyệt đối |
| `NoExecute` | Có thể ngăn scheduling và làm Pod đang chạy bị evict nếu không có toleration thích hợp, với thời hạn nếu cấu hình |

Pod có thể khai báo:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
```

**Toleration không phải node selector.** Nó chỉ cho phép Pod **không bị loại vì taint tương ứng**, chứ không yêu cầu scheduler phải chọn node đó. Nếu muốn workload batch chỉ chạy ở node chuyên dụng, thường cần **cả taint trên node, toleration trên Pod và node affinity/selector** theo chính sách đội nền tảng.

Không tự thêm toleration cho mọi taint hệ thống (`node.kubernetes.io/not-ready`, pressure hoặc control-plane) để ép workload production vào node không khỏe. Với `NoExecute`, có thể ảnh hưởng eviction và thời gian chịu đựng mất kết nối; cần quy trình riêng.

## 7. Pod affinity và anti-affinity ảnh hưởng cách phân bố

**Pod affinity** chọn nơi chạy dựa trên **nhãn của các Pod khác**. **Pod anti-affinity** tránh colocate với các Pod khớp nhãn trong một miền topology.

### 7.1. Ví dụ required anti-affinity theo hostname

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payment-api
        topologyKey: kubernetes.io/hostname
```

Với các Pod `app=payment-api` đã hiện diện trong phạm vi selector/namespace áp dụng, Pod mới không được schedule vào **cùng topology domain theo hostname** nếu không đáp ứng anti-affinity.

Nếu cluster chỉ có một node có thể chạy workload này, strict anti-affinity theo hostname có thể khiến replica thứ hai `Pending`. Đây có thể là đánh đổi **có chủ đích** khi yêu cầu chống đặt hai replica cùng node, nhưng không được diễn giải là lỗi ngẫu nhiên của scheduler.

Để có tính linh hoạt, dùng preferred anti-affinity khi tình huống thiếu node được phép làm giảm mức phân tán mà vẫn cần duy trì số replica.

### 7.2. Khi nào chọn affinity?

- Đặt thành phần xử lý gần cache/worker cùng node để giảm độ trễ (affinity).
- Tránh hai replica của một service cùng node để giảm ảnh hưởng từ một node failure (anti-affinity).
- Giảm tác động “noisy neighbor” trong phạm vi nhãn có thể quan sát.
- Tối ưu truyền dữ liệu nội cụm **chỉ khi** thực tế đo chứng minh ích lợi.

**Cẩn trọng:** Affinity không giải quyết network policy hay Service routing. Các Pod cùng node không mặc nhiên có quyền gọi nhau; chúng vẫn phải tuân thủ network và authentication.

### 7.3. Label selector phải chọn đúng các Pod cần xét

Nếu selector `app: payment-api` bị ghi sai, anti-affinity có thể không ảnh hưởng gì; nếu quá rộng, nó có thể chặn cả workload không liên quan. Cần kiểm tra nhãn trên **Pod template**, chứ không chỉ nhãn metadata của Deployment.

```bash
kubectl -n NAMESPACE get pods --show-labels
kubectl -n NAMESPACE get deployment DEPLOYMENT_NAME -o yaml
```

`NAMESPACE` và `DEPLOYMENT_NAME` là placeholder phải thay trước khi chạy. Đừng tự thêm nhãn cho Pod của controller khác nếu không có quyền thay đổi nguồn cấu hình.

## 8. Topology spread: cân bằng Pod giữa các miền lỗi

`topologySpreadConstraints` cho phép đưa ra yêu cầu phân bố các Pod khớp nhãn giữa các topology domain, thường là **node** hoặc **zone**. Một cấu hình đơn giản:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: api-demo
```

Ý nghĩa khái quát:

- `topologyKey` quy định miền phân bố — ở đây là từng hostname node.
- `labelSelector` chọn tập Pod được tính vào số lượng.
- `maxSkew` giới hạn độ chênh được phép giữa các miền hợp lệ khi dùng `DoNotSchedule`.
- `whenUnsatisfiable: DoNotSchedule` biến yêu cầu phân bố thành ràng buộc cứng.
- `whenUnsatisfiable: ScheduleAnyway` chuyển sang ưu tiên phân bố, cho phép chọn node dù mức skew không lý tưởng.

### 8.1. Topology domain cần có nhãn thật

Nếu muốn trải qua nhiều zone:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: api-demo
```

Cluster một node hoặc node không có nhãn zone tương ứng **không thể tự tạo nhiều zone vật lý** bằng cách thêm YAML. Scheduler chỉ có thể cân nhắc topology được node labels và policy thực tế công bố.

**Quan trọng:** `maxSkew: 1` với `DoNotSchedule` **không tự bảo đảm Pod phải nằm trên ít nhất hai zone**. Tập domain có thể chỉ chứa một domain hợp lệ, và việc tính skew chịu ảnh hưởng của `minDomains`, node affinity/taint policy và cấu hình cluster. Trên các phiên bản hỗ trợ, `minDomains` có thể dùng với `DoNotSchedule` để thể hiện số miền tối thiểu mong muốn. Cần kiểm tra phiên bản/API và capacity trước khi dùng, vì nó có thể làm Pod Pending khi không đủ domain.

### 8.2. Tính skew minh họa

Giả sử có ba node hợp lệ `a`, `b`, `c` theo `topologyKey=kubernetes.io/hostname`. Có ba Pod cùng nhãn cần phân bố:

| Node | Số Pod được tính |
| --- | ---: |
| `a` | 2 |
| `b` | 1 |
| `c` | 0 |

Với `maxSkew=1` và `DoNotSchedule`, một Pod mới thêm vào `a` sẽ khiến chênh lệch so với miền ít nhất là 3, không đạt. Thêm vào `c` có thể làm phân bố thành 2-1-1, đạt skew 1. Tuy nhiên quyết định cuối còn cần **CPU/memory requests, PV topology, taints, affinity**. Nếu `c` không đủ CPU hoặc không truy cập PVC, scheduler không thể chọn nó chỉ vì muốn đẹp về phân bố.

### 8.3. So sánh anti-affinity và topology spread

| Cơ chế | Đặt mục tiêu | Đánh đổi |
| --- | --- | --- |
| Required anti-affinity theo hostname | Không colocate hai Pod khớp selector trên một node | Có thể chặn replica khi thiếu node |
| Preferred anti-affinity | Ưu tiên tách Pod, vẫn cho phép colocate | Không bảo đảm tách vật lý |
| Topology spread `DoNotSchedule` | Giữ độ chênh Pod giữa các miền theo maxSkew | Có thể Pending khi placement sẽ làm skew vượt ngưỡng |
| Topology spread `ScheduleAnyway` | Ưu tiên cân bằng nhưng ưu tiên vẫn là schedule được | Có thể tạo phân bố không đều |
| Node affinity theo zone | Giới hạn hoặc ưu tiên một nhóm zone/node | Không nhất thiết đảm bảo nhiều replica được trải đều |

Không kết hợp đồng thời tất cả điều kiện cứng nếu chưa chứng minh có đủ node và volume phù hợp cho cả **replica hiện tại lẫn replica trong rollout/scale-up**.

## 9. Tác động kết hợp trong Deployment, autoscaling và rolling update

### 9.1. Scale up không có nghĩa thêm node sẽ giải quyết mọi thứ

Khi HPA hoặc người vận hành tăng `spec.replicas`:

1. ReplicaSet tạo Pod mới.
2. Scheduler xét requests, volume binding và topology cho **từng Pod mới**.
3. Nếu không có node hợp lệ, Pod đứng `Pending`.
4. Cluster/node autoscaler (nếu được cài đặt) có thể cân nhắc bổ sung node **khi cấu hình node group cho phép** giải quyết các ràng buộc.
5. Nếu PVC chỉ nằm zone-a nhưng node pool mới chỉ tạo node zone-b, hoặc required affinity yêu cầu nhãn không bao giờ được cấp, tăng node có thể **không xử lý được lỗi**.

HPA điều khiển số replica theo metrics, không trực tiếp cấp PVC mới hay sửa nhãn node. Node autoscaler tạo capacity, không tự sửa `nodeAffinity` vô lý.

### 9.2. Rolling update và surge làm bài toán khó hơn

Ví dụ Deployment có `replicas: 4`, `maxSurge: 1` và `maxUnavailable: 0`. Khi nâng image, controller có thể tạo Pod thứ năm tạm thời **trước khi xóa Pod cũ**. Nếu requests đã dùng gần hết Node Allocatable hoặc anti-affinity không cho phép Pod mới colocate, rollout có thể đứng chờ.

Khi Pod mới cần PVC chỉ có thể attach vào zone/node của Pod cũ, thời điểm detach/attach và access mode còn ảnh hưởng khả năng chuyển giao. Đối với StatefulSet, Pod ordinal và PVC gắn danh tính rõ hơn, nhưng volume topology vẫn phải được tôn trọng.

**Đừng chỉ sửa `maxSurge` cho “nhanh” mà không kiểm tra capacity và disruption budget.** `maxUnavailable` lớn hơn có thể làm giảm năng lực phục vụ; xử lý phải dựa trên SLO và điều kiện tồn tại Pod thật.

### 9.3. PodDisruptionBudget không điều khiển scheduling

PodDisruptionBudget hỗ trợ giới hạn một số voluntary disruption qua Eviction API; nó không giúp scheduler tìm node hợp lệ và không bảo đảm các Pod được phân bố ở các zone khác nhau. Để tăng resilience, cần thiết kế đồng thời:

- Readiness/startup probe phù hợp.
- Pod topology spread hoặc anti-affinity theo miền lỗi.
- Storage replication/volume topology phù hợp.
- Đủ capacity cho failure + rollout/scale-up.
- PDB và graceful shutdown cho các thao tác drain được hỗ trợ.

### 9.4. Đặt `spec.nodeName` có thể vô hiệu hóa điều phối mong muốn

`spec.nodeName` ép Pod đến một node, bỏ qua con đường scheduler thông thường. Điều này dễ làm mất tác dụng của các rule và volume binding kiểu `WaitForFirstConsumer`. Trong các workload thông thường, **không gán `nodeName` để sửa lỗi Pending**; dùng node affinity/selector hoặc điều chỉnh ràng buộc và capacity đúng nguồn.

## 10. Lab A: so sánh Pod schedule được và Pod bị chặn bởi ràng buộc node

Bài lab này **không làm thiếu tài nguyên node**. Pod đầu chỉ request rất nhỏ và yêu cầu Linux node; Pod thứ hai yêu cầu nhãn node **cố ý không tồn tại** nên để scheduler giải thích lý do Pending. Không sửa hoặc gắn nhãn bất kỳ node nào.

### 10.1. Tiền điều kiện

- Có `kubectl` và cluster thử nghiệm với ít nhất một node `Ready` dùng Linux, cho phép pull `busybox:1.36`.
- Có quyền tạo Namespace/Pod ở môi trường lab.
- Ví dụ dùng context `kind-lab-k8s`; **phải thay tất cả chỗ này bằng tên context cluster lab thực tế** nếu khác.
- Namespace `scheduling-lab` phải thuộc bài học; không xóa/sửa namespace người khác.
- Không thực hành các lệnh gây Pending có chủ ý trên production.

Xác minh trước khi ghi:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -L kubernetes.io/os
kubectl --context=kind-lab-k8s get nodes -L topology.kubernetes.io/zone
```

Nếu không có node Linux `Ready`, chỉ đọc phần phân tích hoặc điều chỉnh example theo hệ điều hành node đang được phép sử dụng và image tương thích. Đừng biến một cluster Windows thành Linux bằng cách sửa label.

### 10.2. Tạo namespace lab

```bash
kubectl --context=kind-lab-k8s create namespace scheduling-lab
kubectl --context=kind-lab-k8s -n scheduling-lab auth can-i create pods
```

Nếu namespace đã tồn tại, xác minh chủ sở hữu và danh sách resource rồi mới dùng lại; đừng coi `AlreadyExists` là quyền ghi đè.

### 10.3. Pod có thể schedule

Lưu file `scheduler-fit.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-fit
  namespace: scheduling-lab
  labels:
    app: scheduling-fit
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo scheduled; sleep 3600"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
```

Áp dụng khi đã xác minh đúng context và namespace:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f scheduler-fit.yaml
kubectl --context=kind-lab-k8s apply -f scheduler-fit.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab \
  wait --for=condition=PodScheduled pod/scheduler-fit --timeout=90s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit -o wide
```

Lệnh `wait` chỉ xác nhận Pod đã được **scheduler gán node**, không xác nhận image pull hoặc readiness thành công. Nếu cluster đủ tài nguyên và registry truy cập được, thử tiếp:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  wait --for=condition=Ready pod/scheduler-fit --timeout=180s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'
```

Nếu Pod đã có `spec.nodeName` nhưng chưa Ready, kiểm tra `describe pod` để tìm image/network/mount, **không** lập tức kết luận scheduler chọn sai node.

### 10.4. Pod cố ý không có node thỏa `nodeSelector`

Đầu tiên xác minh key thử nghiệm không tồn tại trên node:

```bash
kubectl --context=kind-lab-k8s \
  get nodes -L lesson.scheduling.example.invalid/placement
```

Nếu bất kỳ node nào đã có key này, chọn một key dành riêng khác trong namespace nhãn lab và kiểm tra lại; mục tiêu là **không có node nào mang nhãn yêu cầu**.

Lưu `scheduler-blocked.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-blocked
  namespace: scheduling-lab
  labels:
    app: scheduling-blocked
spec:
  restartPolicy: Always
  nodeSelector:
    lesson.scheduling.example.invalid/placement: deliberately-absent-008
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo should-not-be-scheduled; sleep 3600"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
```

Áp dụng **chỉ trong lab**:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f scheduler-blocked.yaml
kubectl --context=kind-lab-k8s apply -f scheduler-blocked.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab get pods -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab \
  describe pod scheduler-blocked
```

Kỳ vọng `scheduler-blocked` ở `Pending`, không có `NODE` được gán, điều kiện `PodScheduled=False` và Events có `FailedScheduling`. Thông báo thường chứa ý nghĩa tương tự “node(s) didn't match Pod's node affinity/selector”; tên reason và số node phụ thuộc cluster thực tế.

Đọc riêng trạng thái:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-blocked \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Không có container chạy ở Pod này, nên `kubectl logs` không giúp tìm nguyên nhân: ưu tiên `describe` và scheduling events.

### 10.5. Sửa bằng manifest, không sửa node

Đừng thêm nhãn giả cho node thật. Với bài lab, **xóa Pod bị chặn** rồi giữ Pod `scheduler-fit` để đối chiếu:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  delete pod scheduler-blocked
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit -o wide
```

Nếu cần mô phỏng “fix” đầy đủ, có thể sửa file `scheduler-blocked.yaml` local để dùng `nodeSelector: {kubernetes.io/os: linux}`, rồi tạo lại Pod bằng manifest đã review. Nhiều trường scheduling của Pod **không thể sửa trực tiếp** sau khi tạo, nên không giả định `kubectl apply` sẽ thay nodeSelector của Pod đang Pending tại chỗ.

**Kết luận lab A:** Cùng requests nhỏ và cùng image, Pod có node selector hợp lệ được schedule; Pod có selector không có node nào đáp ứng vẫn Pending. Tăng CPU/RAM hoặc lặp lại lệnh `apply` không giải quyết mâu thuẫn nhãn.

## 11. Lab B: quan sát topology spread bằng Deployment

Bài tập này tạo Deployment hai replica với **ưu tiên spread mềm** theo hostname, để trên cluster một node vẫn chạy được mà không cố ý giữ replica Pending.

### 11.1. Manifest có spread mềm

Lưu `spread-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spread-demo
  namespace: scheduling-lab
  labels:
    app: spread-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: spread-demo
  template:
    metadata:
      labels:
        app: spread-demo
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: spread-demo
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo spread-demo-started; sleep 3600"]
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Áp dụng trong namespace lab:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f spread-demo.yaml
kubectl --context=kind-lab-k8s apply -f spread-demo.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab \
  rollout status deployment/spread-demo --timeout=180s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pods -l app=spread-demo -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get deployment spread-demo -o yaml
```

**Kỳ vọng phụ thuộc topology:** Nếu có nhiều node Linux đủ tài nguyên, hai Pod có thể được phân bố trên node khác nhau. Nếu chỉ có một node phù hợp, cả hai có thể chạy trên cùng node do `ScheduleAnyway`. Không coi điều đó là một lỗi scheduler: ràng buộc ở đây **là ưu tiên**, không phải cam kết phân tán.

### 11.2. Vì sao không dùng strict anti-affinity cho lab mặc định?

Khi chỉ có một worker node, required anti-affinity theo hostname cho hai replica sẽ khiến replica thứ hai Pending; điều đó có thể đúng theo chính sách HA nhưng làm lab cơ bản thất bại không cần thiết.

Nếu hệ thống production **bắt buộc** có replica trên hai failure domains, cần:

1. Có ít nhất hai domain thật với node phù hợp và capacity.
2. Đảm bảo PVC/CSI có thể cấp volume ở các domain cần thiết.
3. Dùng hard constraint hoặc `minDomains` phù hợp với phiên bản và SLO.
4. Chấp nhận Pod Pending thay vì âm thầm colocate khi không đáp ứng yêu cầu bảo vệ sự cố.
5. Có alert về `readyReplicas` và scheduling failures, không chỉ quan sát số desired.

Bài lab dùng `ScheduleAnyway` để không tạo hard dependency vào cấu hình nhiều node của người học.

## 12. Lab C (tùy chọn): kiểm tra PVC với `WaitForFirstConsumer`

**Chỉ thực hiện nếu cluster lab có một StorageClass được quản trị cho phép dùng, `volumeBindingMode: WaitForFirstConsumer` và đủ dung lượng cho PVC 1Gi.** Một PVC có thể gây cấp phát đĩa thực tế hoặc chi phí trên cloud, nên không tự tạo khi chưa xác nhận chính sách. Không tạo StorageClass mới để vượt yêu cầu.

### 12.1. Chỉ đọc StorageClass và topology trước

```bash
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
kubectl --context=kind-lab-k8s get csidrivers
kubectl --context=kind-lab-k8s get nodes -L topology.kubernetes.io/zone
```

Chọn StorageClass có `volumeBindingMode: WaitForFirstConsumer` và đã được cấp phép, ghi lại **tên thật** của nó. Nếu không có, **bỏ qua lab C**; nội dung về WFFC ở mục 4 vẫn có thể học từ khái niệm và các lệnh chỉ đọc.

### 12.2. Tạo PVC sau khi đã chọn StorageClass

Lưu `wffc-lab.yaml`; **thay `REPLACE_WITH_APPROVED_WFFC_CLASS` bằng tên StorageClass hợp lệ trước dry-run/apply**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: scratch-wffc
  namespace: scheduling-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_APPROVED_WFFC_CLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-consumer
  namespace: scheduling-lab
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: scratch-wffc
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo volume-ready; sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Không thêm `spec.nodeName` vào Pod: với WFFC, phải để scheduler tham gia chọn node.

### 12.3. Quan sát PVC và Pod

Khi đã thay placeholder và được phép cấp storage:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f wffc-lab.yaml
kubectl --context=kind-lab-k8s apply -f wffc-lab.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab get pvc scratch-wffc
kubectl --context=kind-lab-k8s -n scheduling-lab get pod volume-consumer -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab describe pvc scratch-wffc
kubectl --context=kind-lab-k8s -n scheduling-lab describe pod volume-consumer
```

Nếu Provisioner, node topology và storage capacity phù hợp, PVC có thể trở thành `Bound` sau khi consumer kích hoạt quy trình scheduling và Pod được mount volume thành công. Thứ tự thời gian/kết quả còn phụ thuộc CSI và cluster.

Nếu Pod `Pending` vì claim không provision được, hãy đọc cả **PVC Events** lẫn **Pod FailedScheduling Events**. Các lỗi như thiếu storage capacity, permission của CSI, topology không khả dụng, hoặc `nodeSelector` quá hạn chế không được chữa bằng cách xóa bừa PVC.

Kết quả lab C chỉ chứng minh **quá trình volume binding và Pod placement** trong môi trường đó, không chứng minh PVC có backup/replication hoặc chịu được mất zone.

### 12.4. Dọn riêng volume nếu đã cấp phát

Trước khi xóa PVC, xác nhận đây là tài nguyên thử nghiệm không chứa dữ liệu cần giữ:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod volume-consumer
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pvc scratch-wffc
```

Khi được phép, xóa **Pod tiêu thụ trước**, rồi mới xóa claim:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab delete pod volume-consumer
kubectl --context=kind-lab-k8s -n scheduling-lab delete pvc scratch-wffc
```

Xóa PVC có thể dẫn đến xóa backend volume nếu PV có reclaim policy `Delete`. **Không chạy cleanup này trên claim có dữ liệu cần giữ**, và không suy ra việc xóa PV/PVC là thao tác miễn phí trong mọi storage provider.

## 13. Chẩn đoán Pod `Pending` từ sự kiện và trạng thái

### 13.1. Runbook sáu bước

1. **Xác minh đích:** current context, namespace, tên Pod/UID, controller sở hữu và thời gian tạo.
2. **Đọc PodScheduled và nodeName:** `spec.nodeName` rỗng và `PodScheduled=False` thường hướng tới scheduler; đã có nodeName thì tìm lỗi kubelet, image, volume attach/mount.
3. **Đọc `describe pod` và Events:** xem nguyên văn `FailedScheduling`, không chỉ cột `STATUS`.
4. **Đọc ràng buộc:** requests CPU/RAM/ephemeral, nodeSelector/affinity, tolerations, pod affinity/anti-affinity, topology spread, PVC/volume.
5. **Đối chiếu node và storage:** Node Allocatable/Allocated resources, labels/taints/conditions, PVC Binding/StorageClass mode/PV node affinity, CSI events.
6. **Sửa nguồn cấu hình:** điều chỉnh Pod template/PVC/StorageClass/node pool theo quyền được cấp, triển khai có kiểm chứng và quan sát số Pod Ready/Available.

Các lệnh chỉ đọc mẫu:

```bash
kubectl config current-context
kubectl -n scheduling-lab get pods -o wide
kubectl -n scheduling-lab describe pod scheduler-blocked
kubectl -n scheduling-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L topology.kubernetes.io/zone
```

Nếu Pod `scheduler-blocked` đã bị xóa ở lab A, lệnh `describe` sẽ `NotFound`; dùng một Pod hiện đang tồn tại hoặc log sự kiện đã lưu ở hệ thống quan sát để điều tra. Không tự tạo lại Pod chỉ để sao chép output khi đang làm việc trên production.

### 13.2. Bảng nguyên nhân thường gặp

| Hiện tượng | Nơi tìm bằng chứng | Giải pháp đúng hướng |
| --- | --- | --- |
| `Insufficient cpu` hoặc `Insufficient memory` | `describe pod`, Node Allocatable, requests đã phân bổ | Rightsize requests, thêm capacity phù hợp, kiểm tra workload khác |
| `Insufficient ephemeral-storage` | `describe node` và requests disk tạm | Phân tích storage requests, local disk capacity và nhu cầu log/scratch |
| Node không khớp affinity/selector | `spec.nodeSelector`, `nodeAffinity`, node labels | Sửa quy tắc đặt node hoặc xây node pool có nhãn/capability thật |
| Untolerated taint | Node `Taints` và Pod `tolerations` | Phân công node pool, thêm toleration có phê duyệt, không bỏ qua taint health |
| Pod anti-affinity không thỏa | Selector của Pod khác, topologyKey, eligible nodes | Thêm failure domain/node hoặc điều chỉnh hard/soft theo SLO |
| Topology spread `DoNotSchedule` chặn | Node topology labels, maxSkew, selector, minDomains và node eligibility | Tăng domain/capacity hoặc chủ đích điều chỉnh policy |
| `volume node affinity conflict` | PV `nodeAffinity`, Pod node affinity, node zone | Chọn node/zone phù hợp hoặc thiết kế migration/replication volume |
| PVC chưa bound | PVC Events, StorageClass binding mode, CSI | Nếu WFFC có consumer, kiểm tra scheduler/topology; nếu provisioning lỗi, xử lý provisioner |
| Attach limit/multi-attach | PVC access mode, CSI Events, VolumeAttachment | Đánh giá RWO/RWOP/RWX, node placement và thời gian detach/attach |
| Pod đã gán node nhưng `ContainerCreating` lâu | Kubelet Events, image pull, sandbox, mount | Không coi đây là bước Filter của scheduler |
| `ImagePullBackOff` | Pod Events và registry auth/network | Xử lý image/registry, không sửa node affinity mù quáng |
| `FailedScheduling` sau scale-up | HPA/Deployment desired vs Ready, node pool capacity | Kiểm tra khả năng tạo node phù hợp các constraint chứ không chỉ tăng replicas |
| Rollout đứng chờ Pod mới | Deployment strategy, requests/volume/affinity và `maxSurge` | Cân đối capacity và rollout theo SLO |
| Scheduler không thể preempt | Event preemption và hard constraints | Preemption không tạo PV ở zone khác hay sinh nhãn node thiếu |

### 13.3. Đọc Node Allocated resources và PV/PVC

Sau khi lấy tên node liên quan:

```bash
kubectl describe node NODE_NAME
kubectl -n scheduling-lab get pvc
kubectl -n scheduling-lab describe pvc PVC_NAME
kubectl get pv PV_NAME -o yaml
```

Thay `NODE_NAME`, `PVC_NAME`, `PV_NAME` bằng giá trị **thực có**. `get pv` là truy vấn tài nguyên cấp cluster, có thể cần RBAC riêng; nếu không được phép, yêu cầu đội nền tảng cung cấp phần dữ liệu topology cần thiết thay vì nâng quyền tùy tiện.

Đọc trường:

- `status.allocatable` và mục `Allocated resources` của node.
- `spec.nodeAffinity` trên PV; `spec.storageClassName`, `spec.accessModes` trên PVC.
- `StorageClass.volumeBindingMode` và provisioner khi cần.
- `metadata.labels` và taints của node.
- `spec.affinity`, `spec.topologySpreadConstraints` và `spec.tolerations` của Pod.
- `status.conditions` trên Pod/Node và Events theo thời điểm xảy ra sự cố.

## 14. Preemption, Cluster Autoscaler và các giới hạn cứu hộ

### 14.1. Preemption có thể giúp với capacity, không xóa hard constraint

Với PriorityClass thích hợp, scheduler có thể xem xét việc **preempt các Pod ưu tiên thấp hơn** để nhường tài nguyên cho một Pod ưu tiên cao. Tuy nhiên:

- Không dùng preemption để vượt `nodeSelector` không khớp hoặc taint không được toleration.
- Không dùng preemption để chuyển một PV zonal tới zone khác.
- Preemption không đảm bảo Pod sẽ schedule ngay: Pod bị chọn victim phải thực sự chấm dứt, dữ liệu/volume và các constraint còn phải thỏa.
- Việc tăng PriorityClass sai có thể gây gián đoạn workload quan trọng khác.

**Không tùy tiện nâng priority** cho Pod bị Pending để “đè” các Pod khác khi nguyên nhân là affinity/topology hoặc PVC.

### 14.2. Node autoscaler có thể thêm capacity nếu topology cho phép

Cluster Autoscaler hoặc hệ thống điều phối node tương đương có thể cân nhắc các node group/pool mới để phục vụ Pending Pod. Nhưng hiệu quả phụ thuộc:

- Các node pool có thể tạo được node với **nhãn, taints, kiến trúc CPU/GPU, zone** cần thiết.
- Giới hạn cloud quota, cluster quota, max node count và giá.
- Storage/CSI cho phép volume đi cùng node mới.
- Topology spread/affinity có thể đạt được với số node mới.

Nếu yêu cầu hai zone nhưng node pool chỉ mở rộng một zone, hoặc PV cố định ở node đã hỏng, thêm hàng chục node không tự sửa mâu thuẫn. Cần hiểu **simulation của node autoscaler** và thông điệp unschedulable thực tế.

### 14.3. Các workload có dữ liệu còn cần tính đến thời gian chuyển node

Ngay cả khi scheduler đã gán Pod mới ở node khác, volume detach/attach hoặc khôi phục dữ liệu có thể cần thời gian. Với `ReadWriteOnce`, có thể phải chờ volume tách khỏi node cũ; với local PV, dữ liệu không tự chuyển đi khi node mất.

**PodScheduled=True không có nghĩa data path sẵn sàng.** Hãy theo dõi `ContainerCreating`, `FailedMount`, CSI events, startup/readiness probe và tính đúng đắn ứng dụng.

## 15. Quy trình thiết kế placement an toàn cho production

### 15.1. Bắt đầu từ yêu cầu nghiệp vụ và failure domain

Trước khi chọn rule, xác định:

- Workload cần chống lỗi một **Pod**, một **node** hay một **availability zone**?
- Có dữ liệu gắn chặt với zone/node hoặc yêu cầu đồng bộ nhiều zone không?
- Hệ thống cần bao nhiêu replica **Ready** khi rollout hoặc mất node?
- Node pool nào có CPU/RAM, GPU, ephemeral-storage và các nhãn hợp lệ?
- Có taint dành riêng cho batch/GPU/system hoặc chính sách cô lập dữ liệu không?
- StorageClass và CSI driver thực tế hỗ trợ topology/attach/access modes nào?

Nếu chỉ có một node thật, không viết `nodeAffinity`/spread và tuyên bố đã có HA đa zone.

### 15.2. Chọn hard hay soft có chủ đích

| Yêu cầu | Gợi ý cơ chế | Cách xác minh |
| --- | --- | --- |
| Chỉ node Linux hoặc có thiết bị bắt buộc | Required node affinity/selector và resource request | Node labels/capacity và Events |
| Ưu tiên zone gần downstream nhưng có fallback | Preferred node affinity | Quan sát node placement thực tế |
| Phân bố replica khi có đủ node | Topology spread `ScheduleAnyway` | Kiểm tra distribution và điều kiện Ready |
| Không được colocate nhiều replica critical | Required anti-affinity hoặc strict topology theo policy phù hợp | Kiểm tra số failure domains, rollout/surge |
| PVC chỉ gắn zone-a | PV node affinity + compatible Pod affinity/selector | PV/PVC, CSI Events và node zone |
| Node pool chuyên dụng | Taint + toleration + node affinity/selector | Xem cả chiều cho phép và chiều chọn node |
| Workload cần tăng theo tải | HPA + đủ capacity/node autoscaler | Desired/Ready, Pending, node autoscaler |
| Cần dữ liệu không mất sau node failure | Backend storage/replication phù hợp | Diễn tập failover/restore; không chỉ placement |

### 15.3. Đặt requests theo tải và kiểm tra rollout

Requests quá lớn có thể làm Pod Pending; quá nhỏ có thể gây contention/eviction. Khi thay requests trong Deployment, Pod template đổi và có thể gây rolling update. Vì vậy cần kiểm tra:

1. Baseline usage, phân phối CPU/RAM theo tải, disk scratch và metrics.
2. Node Allocatable/Allocated resources theo node pool/zone.
3. Số Pod thêm tạm thời trong rollout (`maxSurge`).
4. Ràng buộc anti-affinity/spread và PV topology cho Pod mới.
5. Tốc độ image pull, volume provisioning và readiness.
6. Rollout status, availability và lỗi người dùng.

Không chỉ dùng lệnh `kubectl apply` trả thành công để kết luận workload đã schedule và sẵn sàng phục vụ.

### 15.4. Có chiến lược theo dõi và rollback

Gợi ý alert:

- Pending Pod tồn tại vượt ngưỡng theo workload và cause, không chỉ đếm tổng Pending.
- `FailedScheduling` theo nhóm `Insufficient cpu/memory`, selector, taint, volume và topology.
- Deployment `availableReplicas` thấp hơn mục tiêu; rollout không tiến triển.
- PVC Pending kéo dài; CSI provisioning/attach lỗi.
- Node `MemoryPressure`/`DiskPressure`, áp lực CPU/RAM và giới hạn số Pod/volume attach.
- Thiếu failure domains thực tế so với thiết kế HA.

Khi một rule mới khiến Pod không schedule được, rollback **nguồn manifest/GitOps** theo quy trình có kiểm soát. Không tự xóa PVC/PV hoặc “nới lỏng tất cả” bằng cách bỏ taint/affinity khi dữ liệu và bảo mật yêu cầu ràng buộc đó.

## 16. Dọn dẹp lab an toàn

Chỉ sau khi xác nhận namespace `scheduling-lab` được tạo **riêng cho bài học** và không chứa dữ liệu hoặc workload của người khác:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pods,deployments,pvc
kubectl --context=kind-lab-k8s get namespace scheduling-lab
```

Nếu đã chạy lab C, trước hết xác nhận chính sách PV/StorageClass; việc xóa PVC có thể xóa **backend volume** theo reclaim policy. Khi đã được phép xóa toàn bộ tài nguyên thử nghiệm:

```bash
kubectl --context=kind-lab-k8s delete namespace scheduling-lab
```

**Cảnh báo:** Xóa namespace sẽ xóa **mọi resource namespaced**, bao gồm PVC của lab. Nếu namespace được dùng chung, không xóa cả namespace; chỉ xóa đúng Pod/Deployment/PVC thử nghiệm đã xác minh owner và quyền dọn dẹp. Không xóa PV hoặc StorageClass cấp cluster chỉ để kết thúc bài.

## 17. Bài tập và tình huống kiểm tra

### Bài 1 — Tổng requests không giống CPU usage

Node có allocatable 4 CPU và tổng requests đã cấp 3.7 CPU. Pod mới request 500m CPU, trong khi dashboard cho thấy CPU dùng thực tế 15%. Tại sao Pod có thể Pending? Kết quả `kubectl top` có đủ để phủ nhận `Insufficient cpu` không?

### Bài 2 — Requests, volume và topology giao nhau

Node A ở zone-a còn 1 CPU, node B ở zone-b còn 2 CPU. Pod yêu cầu 750m CPU, PVC bound vào PV zone-a, nhưng required node affinity chỉ cho phép zone-b. Hãy liệt kê node còn hợp lệ và đề xuất hai thay đổi kiến trúc **không làm mất dữ liệu**.

### Bài 3 — `Immediate` vs `WaitForFirstConsumer`

Một StorageClass provision volume ngay khi PVC tạo, trước khi Pod có node affinity rõ ràng. Vì sao có thể cấp volume ở zone không phù hợp? Khi dùng WFFC, điều gì xảy ra nếu Pod lại khai báo thẳng `spec.nodeName`? Cách đúng để giới hạn một node mà scheduler vẫn tham gia là gì?

### Bài 4 — Anti-affinity và topology spread

Cluster một worker node, Deployment hai replica với required pod anti-affinity theo hostname. Điều gì xảy ra với replica thứ hai? Nếu đổi sang spread `ScheduleAnyway`, kỳ vọng thay đổi thế nào? Trường hợp nào phải chấp nhận Pending để tuân thủ yêu cầu HA?

### Bài 5 — Giải thích toleration

Node chuyên dụng có taint `dedicated=batch:NoSchedule`. Một Pod có toleration cho taint nhưng không có node affinity. Pod có chắc chắn được chọn vào node chuyên dụng không? Làm thế nào để vừa bảo vệ node khỏi workload không được phép, vừa chọn đúng workload batch?

### Bài 6 — Rolling update không tiến triển

Deployment 3 replica có `maxSurge: 1`, mỗi replica request 2 CPU. Cluster chỉ đủ 6 CPU requests và dùng required anti-affinity để mỗi replica một node. Khi nâng image, Pod mới Pending. Nêu những điều cần xem trước khi tăng `maxUnavailable` hoặc thêm node.

### Bài 7 — Thực hành đọc sự kiện

Một Pod hiển thị `Pending`. Bạn cần những lệnh nào để phân biệt (a) chưa được scheduler gán node vì selector, (b) đã có node nhưng `ImagePullBackOff`, (c) đã có node nhưng PVC không mount được? Hãy chỉ rõ trường `spec.nodeName`, `PodScheduled`, Events và trạng thái PVC.

### Bài 8 — RWO, RWOP và RWX

Hai Pod cần ghi vào cùng một volume. So sánh ràng buộc của `ReadWriteOnce`, `ReadWriteOncePod` và `ReadWriteMany`. Khi nào chọn cách cho phép chia sẻ volume, và khi nào nên thiết kế mỗi Pod có PVC riêng hoặc chuyển sang dịch vụ dữ liệu?

### Bài 9 — Topology spread và các miền thiếu nhãn

Ba node có CPU đủ nhưng chỉ hai node mang nhãn `topology.kubernetes.io/zone`. Một Deployment cấu hình spread theo zone và bắt buộc `DoNotSchedule`. Node thiếu nhãn có được tính như một zone hợp lệ không? Cần kiểm tra yếu tố nào trước khi tuyên bố Pod được phân bổ chống lỗi AZ?

### Bài 10 — Node autoscaling và volume

Một HPA tăng replicas, Cluster Autoscaler tạo thêm node ở zone-b, trong khi các Pod mới dùng PVC đã bound vào PV zone-a. Vì sao vẫn có Pod Pending? Đề xuất cách kiểm tra node group, CSI topology, PV affinity và chế độ volume binding trước khi mở rộng tiếp.

## 18. Ghi nhớ trọng tâm

- **Scheduler chọn giao của các ràng buộc bắt buộc** về requests, node conditions, taints, affinity, topology và volume. Tổng tài nguyên cluster đủ không có nghĩa có **một node** hợp lệ.
- **Requests quyết định scheduling**, limits chủ yếu chi phối thực thi và admission; mức dùng CPU/RAM trong `kubectl top` không thay thế tổng requests so với Node Allocatable.
- **PVC/PV có thể khóa topology** qua `nodeAffinity`, access modes và CSI attach/provisioning. `Bound` không đồng nghĩa volume dùng được trên mọi node.
- **`WaitForFirstConsumer`** giúp trì hoãn binding/provisioning tới khi scheduler biết Pod constraints; tránh đặt `spec.nodeName` để không bỏ qua quy trình đó.
- **Node selector/required affinity** là hard constraints; preferred affinity là soft. Toleration cho phép chịu taint, **không** chủ động chọn node.
- **Pod anti-affinity và topology spread** có thể tăng resilience nhưng cũng có thể chặn scheduling khi thiếu miền phù hợp. `ScheduleAnyway` không bảo đảm HA; `DoNotSchedule` không tự tạo node/zone.
- **Pod Pending phải đọc theo giai đoạn:** chưa có `nodeName`/`PodScheduled=False` là hướng scheduler; đã gán node nhưng chưa chạy thường là kubelet, image pull hoặc volume mount.
- **Scale-up và rolling update tạo thêm nhu cầu**, cả tài nguyên lẫn topology. Node autoscaler không sửa selector sai hoặc di chuyển volume bị khóa zone.
- **Vận hành an toàn:** dùng lab có request nhỏ, không chỉnh node chung, không làm đầy tài nguyên, không xóa PVC khi chưa hiểu reclaim policy và luôn sửa nguồn manifest chính thức.

### Tài liệu tham khảo

- [Kubernetes — Kubernetes Scheduler](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/)
- [Kubernetes — Scheduling Framework](https://kubernetes.io/docs/concepts/scheduling-eviction/scheduling-framework/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes and Volume Binding Modes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — CSI Volume Limits](https://kubernetes.io/docs/concepts/storage/storage-limits/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [kubectl describe](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/)
