# Giữ mức dự phòng khi bảo trì và khi một phần cụm ngừng hoạt động

Một dịch vụ có nhiều Pod vẫn có thể ngừng phục vụ nếu các bản sao cùng nằm trên một node, nếu bảo trì làm dừng quá nhiều Pod cùng lúc, hoặc nếu các node còn lại không đủ tài nguyên để nhận workload thay thế. Tính sẵn sàng vì vậy phụ thuộc đồng thời vào số bản sao khỏe, cách phân bố qua miền lỗi, năng lực dự phòng và cách thực hiện các thao tác vận hành.

Kubernetes cung cấp nhiều cơ chế hỗ trợ duy trì mức phục vụ: Deployment replica và rolling update, topology spread, Pod anti-affinity, PodDisruptionBudget (PDB), eviction API, readiness và autoscaling. Mỗi cơ chế giải quyết một phần của bài toán. Người vận hành cần kết hợp chúng để một lần bảo trì có kế hoạch hoặc một sự cố node/zone không làm mất quá nhiều bản sao cùng lúc.

## 1. Tính sẵn sàng và mức dự phòng

Tính sẵn sàng (availability) thể hiện khả năng dịch vụ tiếp tục đáp ứng yêu cầu trong một khoảng thời gian. Với một ứng dụng chạy nhiều Pod, số Pod đang tồn tại không đồng nghĩa với số Pod có thể phục vụ. Cần quan sát số replica `Ready`, endpoint Service, lỗi request và năng lực của các bản sao còn lại.

**Dự phòng (redundancy)** là việc duy trì nhiều bản sao hoặc nhiều thành phần có thể đảm nhiệm cùng chức năng. Khi một bản sao hoặc miền lỗi gặp sự cố, các bản sao khác tiếp tục phục vụ trong lúc hệ thống phục hồi.

Ví dụ một API có ba replica:

| Trạng thái | Pod tồn tại | Pod Ready | Ý nghĩa |
| --- | ---: | ---: | --- |
| Bình thường | 3 | 3 | Cả ba bản sao có thể nhận traffic |
| Một Pod đang được bảo trì | 3 hoặc 2 tùy thời điểm | 2 | Dịch vụ còn hai bản sao phục vụ |
| Một node bất ngờ hỏng | 2 hoặc 3 tùy thời điểm controller tạo Pod thay thế | 2 | Cần đủ năng lực trên node còn lại để tiếp tục phục vụ |
| Cả ba Pod cùng nằm trên node bị lỗi | 0 bản sao phục vụ | 0 | Có nhiều replica nhưng không có dự phòng theo miền lỗi |

Mức dự phòng cần được xác định từ mục tiêu dịch vụ. Nếu ứng dụng cần tối thiểu hai bản sao khỏe để chịu tải, thiết kế phải duy trì hai bản sao đó cả trong bảo trì và khi một phần hạ tầng ngừng hoạt động.

### Availability không chỉ là số replica

Một thiết kế có nhiều replica vẫn có thể không sẵn sàng nếu:

- Các Pod cùng nằm trên một node, rack hoặc zone.
- Các node còn lại không đủ CPU, memory, GPU hoặc dung lượng network để nhận Pod thay thế.
- Readiness sai khiến Pod lỗi vẫn nhận traffic hoặc Pod khỏe bị loại nhầm.
- Một dependency dùng chung như database, DNS, storage hoặc load balancer trở thành điểm lỗi đơn.
- PVC bị ràng buộc vào zone đã mất và không thể attach ở miền còn lại.
- Ứng dụng stateful mất quorum hoặc không có quy trình failover phù hợp.

Do đó, cần xem availability ở cả tầng ứng dụng, Pod, node, zone, storage và các dịch vụ phụ thuộc.

## 2. Phân biệt gián đoạn có kế hoạch và sự cố bất ngờ

Kubernetes xử lý hai loại gián đoạn này theo cách khác nhau.

| Loại gián đoạn | Ví dụ | Cơ chế liên quan | Có thể kiểm soát trước không? |
| --- | --- | --- | --- |
| Voluntary disruption | Drain node để nâng cấp, thay kernel, bảo trì phần cứng; thao tác eviction có chủ đích | Eviction API, PDB, quy trình bảo trì | Có thể lên lịch và giới hạn số Pod bị gián đoạn |
| Involuntary disruption | Node mất điện, kernel panic, máy chủ hỏng, zone mất mạng | Node controller, workload controller, scheduler, readiness và cơ chế phục hồi ứng dụng | Không thể ngăn hoàn toàn; cần thiết kế chịu lỗi |
| Rollout workload | Cập nhật image hoặc Pod template của Deployment | Deployment rolling update strategy | Có thể cấu hình `maxUnavailable`, `maxSurge` và theo dõi rollout |

PDB chủ yếu kiểm soát voluntary disruption thông qua Eviction API. Nó không ngăn node hoặc zone bị hỏng, không bảo vệ trước mọi thao tác xóa trực tiếp và không thay thế chiến lược rolling update của Deployment.

Khi một node bất ngờ hỏng, số Pod khỏe có thể giảm dưới mức PDB mong muốn. PDB không thể ngăn sự cố đó; nhưng khi hệ thống đã mất một Pod khỏe, PDB có thể chặn các lần drain tiếp theo để tránh làm mức dự phòng giảm thêm.

## 3. PodDisruptionBudget bảo vệ mức sẵn sàng khi eviction

`PodDisruptionBudget` khai báo số lượng hoặc tỷ lệ Pod tối thiểu cần giữ khỏe trong một nhóm workload khi có gián đoạn tự nguyện. PDB thường được dùng khi drain node hoặc khi một công cụ vận hành gọi Eviction API.

PDB có hai cách khai báo chính:

- `minAvailable`: số lượng hoặc tỷ lệ Pod phải còn khỏe sau một lần disruption.
- `maxUnavailable`: số lượng hoặc tỷ lệ Pod tối đa được phép không khỏe do disruption so với quy mô mong muốn của workload.

Thông thường chỉ chọn một trong hai trường. Với tỷ lệ phần trăm, Kubernetes làm tròn lên khi tính số Pod. Vì vậy, cần tính thử theo số replica thực tế; một tỷ lệ tưởng nhỏ vẫn có thể làm PDB không cho phép disruption nào ở workload ít replica.

### Ví dụ: giữ ít nhất hai trong ba replica

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: commerce
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders
```

PDB chọn các Pod có label `app: orders` trong namespace `commerce`. Khi cả ba Pod đều khỏe, Kubernetes có thể cho phép một disruption tự nguyện tại một thời điểm. Sau khi một Pod bị eviction và chỉ còn hai Pod khỏe, `disruptionsAllowed` thường về 0; một eviction tiếp theo sẽ bị chặn cho tới khi mức khỏe phục hồi.

Có thể biểu diễn cùng mục tiêu với `maxUnavailable: 1` nếu workload có ba replica và bộ điều khiển cung cấp quy mô mong muốn phù hợp. `minAvailable: 2` diễn đạt trực tiếp số bản sao tối thiểu cần duy trì, còn `maxUnavailable` hữu ích khi muốn giới hạn số bản sao được phép gián đoạn.

### Đọc trạng thái PDB

PDB status có một số trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `currentHealthy` | Số Pod hiện được xem là khỏe theo điều kiện readiness |
| `desiredHealthy` | Số Pod khỏe tối thiểu cần giữ theo PDB |
| `disruptionsAllowed` | Số Pod có thể bị voluntary disruption tại thời điểm quan sát |
| `expectedPods` | Quy mô Pod mà PDB đang dùng để tính ngân sách |
| `disruptedPods` | Các Pod đã được chấp nhận disruption và đang được theo dõi trong quá trình rời đi |

Ví dụ xem PDB:

```bash
kubectl get pdb -n commerce
kubectl describe pdb orders-pdb -n commerce
```

Nếu `disruptionsAllowed` bằng 0, thao tác eviction có thể bị từ chối hoặc chờ. Hãy xem `currentHealthy`, `desiredHealthy`, selector và trạng thái Pod để hiểu lý do.

### Selector phải khớp đúng workload

PDB dùng label selector để chọn Pod. Nếu selector không khớp Pod của ứng dụng, PDB có thể không bảo vệ workload như dự định. Nếu selector khớp quá rộng, PDB có thể gom Pod của nhiều ứng dụng vào cùng ngân sách và chặn bảo trì ngoài ý muốn.

Với API `policy/v1`, selector rỗng `{}` chọn tất cả Pod trong namespace. Vì vậy, không dùng selector rỗng trừ khi chủ đích thực sự là áp dụng PDB cho toàn bộ Pod trong namespace.

### Xử lý Pod không khỏe

PDB có trường `unhealthyPodEvictionPolicy` để xác định cách xử lý Pod không khỏe khi eviction. Giá trị mặc định `IfHealthyBudget` chỉ cho phép eviction Pod không khỏe khi ngân sách khỏe hiện tại vẫn đáp ứng điều kiện PDB. `AlwaysAllow` cho phép eviction Pod không khỏe ngay cả khi ngân sách không đáp ứng, giúp drain không bị kẹt chỉ vì một Pod đã không thể phục vụ.

Ví dụ:

```yaml
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders
```

Chỉ thêm trường này vào PDB hiện có khi đã xác định chính sách phù hợp với workload và phiên bản Kubernetes hỗ trợ. `AlwaysAllow` không làm Pod khỏe hơn; nó cho phép di chuyển hoặc kết thúc Pod vốn đã không khỏe trong quá trình eviction.

## 4. PDB có giới hạn gì?

PDB là ngân sách cho voluntary eviction, không phải cam kết availability tuyệt đối.

- **Không ngăn involuntary disruption:** node hỏng, mất điện hoặc kernel panic vẫn có thể làm nhiều Pod dừng cùng lúc.
- **Không điều khiển trực tiếp rolling update:** Deployment dùng `strategy.rollingUpdate.maxUnavailable` và `maxSurge` để quản lý rollout; PDB không thay thế hai trường này.
- **Không chặn mọi cách xóa Pod:** xóa Pod trực tiếp bằng API hoặc thao tác của controller không nhất thiết đi qua Eviction API và có thể không tuân theo PDB.
- **Không bảo đảm đủ năng lực phục vụ:** hai Pod còn Ready vẫn có thể quá tải nếu chỉ đủ tài nguyên cho một Pod.
- **Không bảo đảm quorum hoặc replication:** PDB không hiểu vai trò leader, follower hay trạng thái đồng bộ của database.
- **Không tự tạo Pod thay thế:** Deployment/StatefulSet/Job và scheduler mới duy trì hoặc lập lịch workload.

Vì vậy, không nên coi PDB là cơ chế duy nhất để bảo vệ dịch vụ. Cần phối hợp replica, topology, tài nguyên dự phòng, readiness, rollout strategy và cơ chế phục hồi của ứng dụng.

## 5. Cordon và drain node khi bảo trì

Khi cần bảo trì node, hai thao tác thường dùng là `cordon` và `drain`:

- **Cordon:** đánh dấu Node là unschedulable. Pod mới không được scheduler đặt lên node đó, nhưng Pod đang chạy vẫn tiếp tục hoạt động.
- **Drain:** yêu cầu eviction các Pod thông thường trên node thông qua Eviction API, tôn trọng PDB và thời gian graceful termination. Workload controller có thể tạo Pod thay thế trên node khác nếu còn vị trí phù hợp. Node thường được cordon trong quá trình drain.
- **Uncordon:** bỏ trạng thái unschedulable sau khi bảo trì xong để node có thể nhận Pod mới.

Ví dụ quy trình cơ bản:

```bash
# Ngăn scheduler đặt Pod mới lên node
kubectl cordon worker-03

# Evict workload thông thường, bỏ qua Pod do DaemonSet quản lý
kubectl drain worker-03 --ignore-daemonsets

# Sau khi bảo trì và xác minh node khỏe
kubectl uncordon worker-03
```

Lệnh `drain` có thể dừng hoặc chờ nếu PDB không cho phép eviction. Đây là tín hiệu cần xem lại mức khỏe và ngân sách, không phải lý do tự động xóa PDB. Pod do DaemonSet quản lý thường không bị drain xóa; `--ignore-daemonsets` cho phép tiếp tục và DaemonSet vẫn duy trì Pod của nó trên node.

Nếu Pod sử dụng `emptyDir`, drain có thể từ chối tiếp tục trừ khi người vận hành cho phép xóa dữ liệu tạm bằng `--delete-emptydir-data`. Chỉ dùng tùy chọn đó sau khi xác nhận dữ liệu trong `emptyDir` có thể mất. Pod dùng local PersistentVolume có thể không chạy được trên node khác vì PV gắn với node; cần kiểm tra topology trước khi bảo trì.

### Vì sao drain có thể bị chặn?

- PDB không còn `disruptionsAllowed`.
- Pod không thuộc controller quản lý và drain không được phép xóa theo mặc định.
- Pod sử dụng `emptyDir` mà chưa chấp nhận mất dữ liệu tạm.
- Pod có volume hoặc local storage không thể gắn trên node khác.
- Pod termination kéo dài vì ứng dụng chưa hoàn tất graceful shutdown.
- Node khác không đủ tài nguyên hoặc không thỏa affinity/taint/topology để nhận Pod thay thế.

Khi drain bị chặn, hãy kiểm tra Pod cụ thể, PDB, volume và năng lực node còn lại. Không thêm `--force`, `--disable-eviction` hoặc xóa PDB chỉ để hoàn tất lệnh mà chưa hiểu tác động tới workload và dữ liệu.

## 6. Kết hợp PDB với Deployment rolling update

Khi cập nhật image hoặc Pod template, Deployment thay thế Pod theo chiến lược rolling update. Hai trường quan trọng:

- `maxUnavailable`: số hoặc tỷ lệ replica tối đa được phép không khả dụng trong rollout.
- `maxSurge`: số hoặc tỷ lệ Pod có thể được tạo vượt quá số replica mong muốn trong rollout.

Ví dụ Deployment có bốn replica, cho phép tối đa một Pod không khả dụng và tạo thêm tối đa một Pod mới:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
```

Readiness quyết định Pod mới đã có thể nhận traffic chưa. Deployment chờ Pod mới sẵn sàng theo tiến trình rollout trước khi tiếp tục thay thế các replica cũ, trong giới hạn chiến lược đã cấu hình.

PDB bảo vệ các thao tác eviction tự nguyện như drain; `maxUnavailable` của Deployment kiểm soát rollout do Deployment controller thực hiện. Nếu đồng thời có bảo trì node và rollout, cần tính tổng số Pod có thể mất khả năng phục vụ từ cả hai hoạt động. Không nên cho phép nhiều quy trình giảm replica cùng lúc mà không phối hợp.

## 7. Phân bố Pod qua miền lỗi

PDB chỉ giới hạn số Pod bị gián đoạn; nó không bảo đảm các Pod nằm trên các node hoặc zone độc lập. Để chịu được lỗi node/zone, cần phân bố replica qua failure domain.

Các miền thường dùng:

| Miền | Nhãn topology thường gặp | Sự cố cần giảm ảnh hưởng |
| --- | --- | --- |
| Node | `kubernetes.io/hostname` | Một máy chủ hoặc máy ảo bị lỗi |
| Zone | `topology.kubernetes.io/zone` | Một availability zone mất điện hoặc mạng |
| Region | `topology.kubernetes.io/region` | Sự cố diện rộng ở một khu vực |
| Rack hoặc miền nguồn | Nhãn tùy chỉnh của hạ tầng | Sự cố switch, nguồn hoặc rack |

### Topology spread constraints

`topologySpreadConstraints` giúp scheduler phân bố Pod theo số lượng qua các miền. Ví dụ sau yêu cầu ba replica trải đều qua zone và ưu tiên trải qua hostname:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: orders
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: orders
```

Constraint đầu tiên yêu cầu chênh lệch số Pod giữa các zone đủ điều kiện không vượt quá một; nếu không thỏa, scheduler không đặt Pod mới. Constraint thứ hai ưu tiên phân bố qua node nhưng cho phép scheduler linh hoạt khi thiếu lựa chọn. Selector phải khớp label trong Pod template.

Trong cluster nhiều zone, có thể gặp tình huống một zone tạm thời không còn node đủ điều kiện. Trường `minDomains` trong topology spread có thể quy định số miền tối thiểu được kỳ vọng; nếu số miền đủ điều kiện thấp hơn giá trị này, scheduler dùng global minimum bằng 0 khi tính skew. Điều đó có thể khiến constraint `DoNotSchedule` chặt hơn trong lúc mất zone và Pod thay thế ở Pending. Chỉ đặt `minDomains` khi đã cân nhắc rõ hành vi mong muốn lúc một miền lỗi; cấu hình này là một phần của chính sách phục hồi, không chỉ là tham số cân bằng bình thường.

### Pod anti-affinity

Pod anti-affinity có thể ngăn các Pod cùng nhóm chạy trên một hostname hoặc cùng zone. `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện cứng; `preferredDuringSchedulingIgnoredDuringExecution` là ưu tiên mềm.

Anti-affinity cứng theo hostname có thể bảo đảm mỗi node chỉ có tối đa một Pod khớp selector, nhưng nếu số node khả dụng ít hơn số replica thì Pod còn lại sẽ Pending. Topology spread thường linh hoạt hơn khi cần phân bố cân bằng nhiều replica qua các miền.

### PDB và topology giải quyết hai vấn đề khác nhau

| Cơ chế | Bảo vệ điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| PDB | Giới hạn số Pod bị voluntary eviction | Không phân bố Pod qua node/zone và không ngăn node hỏng |
| Topology spread | Phân bố Pod mới qua các miền topology | Không giới hạn số Pod bị drain cùng lúc |
| Pod anti-affinity | Tránh đặt các Pod khớp selector cùng miền | Không tự bảo đảm đủ capacity hoặc replica khỏe |
| Deployment strategy | Giới hạn số Pod unavailable/surge trong rollout | Không thay thế PDB khi drain node |

## 8. Dự phòng tài nguyên: liệu Pod thay thế có chỗ chạy?

Sau khi node bị drain hoặc hỏng, Pod cần được lập lịch lên node khác. Nếu cluster không còn CPU, memory, GPU, IP hoặc volume phù hợp, Pod sẽ ở `Pending` dù controller đã tạo Pod thay thế.

Năng lực dự phòng nên được tính theo **resource requests** vì scheduler dùng request để quyết định Pod có thể đặt lên node hay không. Chỉ nhìn CPU utilization hiện tại hoặc tổng dung lượng vật lý có thể đánh giá sai vì request đã được giữ chỗ cho workload khác.

### Mô hình N+1

Với một nhóm có N node cần phục vụ workload, thiết kế N+1 dự trữ năng lực tương đương một node để khi một node được bảo trì hoặc bị lỗi, các workload vẫn có thể được lập lịch. Trong cluster lớn, dự phòng có thể được tính theo phần trăm hoặc theo từng node pool/zone.

Ví dụ:

- Ba node mỗi node có 8 vCPU và 32 GiB RAM.
- Workload đang yêu cầu tổng cộng 12 vCPU và 48 GiB RAM.
- Nếu muốn chịu được mất một node, hai node còn lại phải có đủ allocatable capacity cho workload và system daemon sau khi node mất. Ví dụ này chỉ minh họa tổng năng lực; cần trừ tài nguyên hệ thống và kiểm tra khả năng đặt từng Pod trên từng node.

Không chỉ tính tổng cluster. Pod phải được đặt trên một node cụ thể và còn phải thỏa node affinity, taint/toleration, topology, GPU và volume. Tổng CPU trống có thể đủ nhưng không node nào riêng lẻ đáp ứng request của một Pod lớn.

### Autoscaling không thay thế capacity planning

HPA có thể tăng số replica khi metric tăng, nhưng Pod mới cần node có chỗ chạy. Cluster Autoscaler hoặc cơ chế cấp node có thể bổ sung node, song cần thời gian khởi tạo và phụ thuộc quota, giới hạn IP, node pool, cloud capacity và topology.

Trong sự cố zone, autoscaler chỉ giúp nếu có node pool ở zone còn khỏe và hạ tầng còn quota. Không nên tính năng lực phục hồi tức thời dựa hoàn toàn vào việc autoscaler sẽ tạo node sau khi sự cố xảy ra.

### Tài nguyên của hệ thống cũng cần được dự trữ

Node mới hoặc node còn lại phải đủ chỗ cho DaemonSet, CNI, logging agent, monitoring agent và các thành phần hệ thống. Khi tính N+1, cần trừ phần allocatable dành cho kube/system và workload nền. Không thể dùng toàn bộ CPU/memory vật lý cho ứng dụng.

## 9. Khi một node hoặc zone ngừng hoạt động

### Mất một node

Khi một node không còn heartbeat, control plane cập nhật trạng thái Node theo timeout và chính sách của cluster. Pod trên node đó có thể chuyển sang trạng thái không sẵn sàng; Service ngừng chọn các endpoint không Ready. Deployment/StatefulSet có thể tạo Pod thay thế, nhưng Pod mới cần scheduler tìm node và volume phù hợp.

Nếu các Pod khác vẫn đủ khỏe và đủ capacity, dịch vụ có thể tiếp tục phục vụ trong khi bản sao mới được tạo. PDB không ngăn sự cố node, nhưng sau khi số Pod khỏe giảm, PDB có thể chặn drain thêm node khác.

### Mất một zone

Nếu ba replica được trải đều qua ba zone, mất một zone có thể làm mất một replica. Hai replica còn lại cần đủ năng lực xử lý tải. Pod thay thế có thể được lập lịch vào zone còn lại nếu topology policy, resource và volume cho phép.

Nếu dùng `DoNotSchedule` với topology spread cứng, scheduler có thể giữ Pod mới ở Pending khi không thể duy trì độ lệch đã khai báo. Đây là lựa chọn giữa giữ quy tắc phân bố và khả năng đặt Pod ở miền còn lại. Cần chọn policy theo mục tiêu phục hồi và kiểm tra hành vi khi một zone bị loại khỏi tập node khả dụng.

### Không nhầm Pod recovery với application failover

Kubernetes có thể tạo Pod mới và mount lại volume, nhưng không tự quyết định database replica nào trở thành leader hoặc có đủ quorum hay không. Ứng dụng stateful cần replication, election, fencing và quy trình phục hồi dữ liệu. Với volume gắn theo zone, Pod có thể không chạy ở zone khác nếu backend không hỗ trợ di chuyển hoặc replication.

## 10. Quorum và ứng dụng có trạng thái

Một số hệ thống phân tán cần quorum để chấp nhận ghi hoặc bầu leader. Ví dụ một cụm ba thành viên có thể cần đa số hai thành viên hoạt động để tiếp tục quyết định. Nếu hai thành viên cùng nằm trong một zone, mất zone đó có thể làm mất quorum dù cluster Kubernetes còn nhiều node.

Thiết kế cần phối hợp:

- Phân bố thành viên database qua các failure domain độc lập.
- Đặt PVC riêng theo thành viên và kiểm tra topology của volume.
- Bảo đảm storage backend có thể phục hồi hoặc có bản sao dữ liệu phù hợp.
- Dùng PDB để giới hạn voluntary eviction trong bảo trì.
- Tính quorum và replication lag ở tầng database.
- Không cưỡng bức detach volume hoặc chạy hai writer cùng lúc khi node cũ có thể vẫn hoạt động.
- Thử nghiệm mất node/zone và khôi phục dữ liệu theo runbook.

PDB có thể giúp tránh drain đồng thời nhiều thành viên database, nhưng không hiểu trạng thái đồng bộ hoặc vai trò leader. Ngưỡng PDB phải được chọn cùng với quorum và chính sách failover của ứng dụng.

## 11. Readiness và graceful termination trong bảo trì

Khi Pod bị eviction, kubelet và control plane cần phối hợp để Pod rời khỏi luồng traffic một cách có trật tự. Readiness probe giúp đánh dấu Pod không còn sẵn sàng; EndpointSlice cập nhật endpoint; ứng dụng xử lý `SIGTERM`, đóng listener và hoàn tất request đang mở trong `terminationGracePeriodSeconds`.

Một quy trình shutdown tốt thường gồm:

1. Ứng dụng chuyển sang trạng thái draining và readiness trả thất bại.
2. EndpointSlice và dataplane có thời gian cập nhật để ngừng chọn Pod cho kết nối mới.
3. Ứng dụng ngừng nhận request mới, tiếp tục hoàn tất request đang xử lý.
4. Khi nhận `SIGTERM`, ứng dụng flush dữ liệu, đóng kết nối và kết thúc trong grace period.
5. Nếu vượt thời hạn, kubelet có thể kết thúc tiến trình cưỡng bức.

PDB cho phép hoặc từ chối eviction; nó không bảo đảm ứng dụng xử lý shutdown đúng. Cần kiểm tra `preStop`, readiness, thời gian xử lý request dài và `terminationGracePeriodSeconds` trước khi vận hành drain hàng loạt.

## 12. Lập kế hoạch bảo trì an toàn

Một quy trình bảo trì node nên được thực hiện tuần tự, xác minh sức khỏe sau mỗi bước trước khi chuyển sang node tiếp theo.

### Trước bảo trì

- Kiểm tra số replica mong muốn, số Pod Ready và endpoint Service.
- Kiểm tra PDB, selector, `currentHealthy`, `desiredHealthy` và `disruptionsAllowed`.
- Xác nhận các workload quan trọng được phân bố qua node/zone khác nhau.
- Kiểm tra năng lực allocatable của node còn lại, bao gồm DaemonSet và workload nền.
- Kiểm tra HPA, Cluster Autoscaler, quota và node pool dự phòng.
- Kiểm tra PVC/PV, volume topology, local storage và trạng thái attach.
- Xác nhận không có sự cố đang diễn ra hoặc rollout khác làm giảm replica khỏe.
- Thông báo cửa sổ bảo trì và chuẩn bị cách rollback hoặc dừng thao tác.

### Trong bảo trì

1. Cordon một node để ngăn Pod mới được lập lịch lên đó.
2. Drain node bằng Eviction API, theo dõi PDB và tiến độ eviction.
3. Chờ Pod thay thế được lập lịch, mount volume và chuyển Ready.
4. Xác nhận endpoint Service và metric lỗi/latency trở lại bình thường.
5. Thực hiện nâng cấp hoặc sửa node.
6. Kiểm tra Node Ready, CNI, CSI, DaemonSet và system Pod sau khi node khởi động lại.
7. Uncordon node và xác minh cluster ổn định trước khi bảo trì node tiếp theo.

### Sau bảo trì

- Kiểm tra replica Ready và PDB `disruptionsAllowed` đã phục hồi.
- Kiểm tra Pod phân bố lại đúng topology mong muốn.
- Kiểm tra volume attach/mount và ứng dụng stateful đã đồng bộ.
- Đối chiếu metric availability, error rate, latency và event trong cửa sổ bảo trì.
- Ghi lại thời gian drain, thời gian phục hồi, lỗi phát sinh và thay đổi cần bổ sung vào runbook.

Không drain nhiều node cùng lúc chỉ vì mỗi node riêng lẻ có vẻ không quan trọng. Hãy tính tác động tổng hợp lên số Pod khỏe, quorum và capacity trước khi cho phép bảo trì song song.

## 13. Chẩn đoán khi PDB hoặc bảo trì bị chặn

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `kubectl drain` báo không thể evict vì PDB | `disruptionsAllowed` bằng 0 hoặc selector/healthy count không như dự kiến | `kubectl describe pdb`; kiểm tra Pod Ready và selector |
| PDB không bảo vệ workload | Selector không khớp Pod hoặc PDB ở sai namespace | Đối chiếu label Pod, PDB selector và namespace |
| Drain hoàn tất nhưng Pod thay thế Pending | Thiếu CPU/memory, node affinity, taint, topology hoặc GPU không phù hợp | `kubectl describe pod`; kiểm tra node allocatable và events |
| Pod thay thế không mount được PVC | Volume đang gắn node cũ, topology hoặc CSI lỗi | Kiểm tra PVC/PV, VolumeAttachment và CSI events |
| Một zone mất nhưng Pod mới không được đặt | Topology spread cứng, anti-affinity hoặc storage ràng buộc zone | Kiểm tra constraint, nhãn zone, PV node affinity và node pool |
| PDB có `disruptionsAllowed` lớn hơn 0 nhưng drain vẫn dừng | Pod khác bị chặn bởi local storage, unmanaged Pod, DaemonSet hoặc termination kéo dài | Đọc thông báo drain và `kubectl describe pod` |
| PDB luôn có `disruptionsAllowed: 0` dù workload khỏe | `minAvailable` quá cao, `maxUnavailable` quá thấp, selector sai hoặc expected replicas không như dự kiến | Kiểm tra PDB spec/status và quy mô workload |
| Service giảm traffic dù Pod còn Running | Pod chưa Ready hoặc readiness probe thất bại | Kiểm tra Pod conditions, probe events và EndpointSlice |

Các lệnh quan sát:

```bash
# Xem node và Pod theo node
kubectl get nodes
kubectl get pods -A -o wide

# Kiểm tra PDB và ngân sách disruption
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>

# Kiểm tra Deployment và tiến độ rollout
kubectl get deployments,replicasets -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>

# Kiểm tra Pod bị Pending/NotReady
kubectl describe pod <pod-name> -n <namespace>

# Kiểm tra endpoint của Service
kubectl get endpointslices -n <namespace>

# Kiểm tra storage
kubectl get pvc,pv -A
kubectl get volumeattachments.storage.k8s.io

# Kiểm tra tài nguyên node
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -A
```

`kubectl top` cần metrics-server hoặc nguồn metrics tương ứng. `VolumeAttachment` chỉ có khi CSI driver dùng cơ chế attach tương ứng. Khi đọc PDB, hãy kiểm tra cả Pod Ready và workload scale; chỉ nhìn con số `disruptionsAllowed` mà không hiểu selector có thể dẫn tới quyết định bảo trì sai.

## 14. Những nhầm lẫn thường gặp

- **Có ba replica nghĩa là chịu được mất một node:** không đúng nếu cả ba Pod nằm trên cùng node hoặc node còn lại không đủ tài nguyên.
- **PDB ngăn mọi Pod bị mất:** không đúng. PDB chủ yếu kiểm soát voluntary eviction qua Eviction API, không ngăn node/zone failure.
- **PDB điều khiển Deployment rolling update:** không đúng. Deployment dùng `maxUnavailable` và `maxSurge` cho rollout.
- **Drain chỉ đánh dấu node không schedulable:** không đúng. Cordon ngăn Pod mới; drain còn yêu cầu eviction các Pod thông thường đang chạy.
- **PDB có `disruptionsAllowed: 1` nghĩa là luôn có thể drain một node:** không đúng. Ngân sách áp dụng cho Pod được PDB chọn; node có thể chứa nhiều workload và các ràng buộc khác có thể chặn drain.
- **Autoscaler sẽ luôn tạo node thay thế ngay lập tức:** không đúng. Quá trình cấp node có độ trễ và phụ thuộc quota, capacity, IP, node pool và topology.
- **Readiness probe bảo đảm request đang mở được hoàn tất khi drain:** không đúng. Readiness chủ yếu ảnh hưởng endpoint cho kết nối mới; ứng dụng cần graceful shutdown và connection draining.
- **PVC còn tồn tại nghĩa là Pod có thể chạy ở zone bất kỳ:** không đúng. Volume có thể bị ràng buộc zone hoặc node.
- **PDB bảo đảm quorum database:** không đúng. PDB không biết replication lag, leader hay quorum của ứng dụng.
- **Có thể xóa PDB khi drain bị chặn:** thao tác này loại bỏ giới hạn disruption và có thể làm nhiều replica dừng cùng lúc; cần khôi phục mức khỏe hoặc có kế hoạch thay thế đã được đánh giá.

## Tự kiểm tra

**Tình huống 1:** Deployment có ba replica và PDB `minAvailable: 2`. Khi cả ba Pod Ready, có thể cho phép bao nhiêu voluntary disruption? Sau khi một Pod bị eviction, trạng thái ngân sách thay đổi thế nào?

**Tình huống 2:** Một node có hai Pod thuộc cùng một ứng dụng, PDB cho phép một disruption. Vì sao drain node đó vẫn có thể bị chặn?

**Tình huống 3:** Cluster có ba zone, mỗi zone một replica. Một zone mất hoàn toàn. PDB có ngăn hai Pod còn lại bị ảnh hưởng không? Những cơ chế nào giúp giữ dịch vụ hoạt động?

**Tình huống 4:** Deployment dùng `maxUnavailable: 1` và PDB `minAvailable: 3` cho bốn replica. Hai cấu hình này kiểm soát những hoạt động nào và có thể được hiểu là một ngân sách duy nhất không?

**Tình huống 5:** `kubectl drain` bị chặn bởi PDB có `disruptionsAllowed: 0`. Hãy nêu các bước kiểm tra trước khi thay đổi PDB.

**Tình huống 6:** Sau khi mất node, Pod thay thế ở Pending dù cluster còn tổng cộng nhiều CPU. Những nguyên nhân nào có thể khiến scheduler không đặt được Pod?

Gợi ý trả lời:

1. Khi ba Pod đều khỏe và `minAvailable: 2`, ngân sách thường cho phép một voluntary disruption. Sau khi một Pod bị eviction và chỉ còn hai Pod khỏe, `disruptionsAllowed` về 0 cho tới khi số Pod khỏe tăng lại.
2. Một node drain sẽ yêu cầu eviction cả hai Pod. PDB chỉ cho phép một Pod bị gián đoạn trong nhóm; eviction Pod thứ hai bị chặn cho tới khi ngân sách được phục hồi.
3. PDB không ngăn zone failure vì đó là involuntary disruption. Topology spread/anti-affinity, replica ở zone khác, capacity dự phòng, readiness và cơ chế replication/failover của ứng dụng giúp duy trì dịch vụ.
4. `maxUnavailable` của Deployment điều khiển rollout do Deployment controller thực hiện; PDB kiểm soát voluntary eviction. Chúng là hai cơ chế riêng và không gộp thành một ngân sách chung.
5. Kiểm tra PDB selector, `currentHealthy`, `desiredHealthy`, Pod Ready, số replica, sự cố đang diễn ra, rollout, topology và khả năng phục hồi. Sau đó mới quyết định chờ, phục hồi replica hoặc điều chỉnh kế hoạch bảo trì.
6. Pod có thể bị chặn bởi CPU/memory request trên từng node, node affinity, taint/toleration, topology spread, anti-affinity, GPU/extended resource, PV topology hoặc thiếu IP.

Giữ mức dự phòng đòi hỏi ba việc đồng thời: giới hạn gián đoạn có kế hoạch bằng PDB và quy trình drain, phân bố bản sao qua các miền lỗi, và duy trì đủ năng lực để workload tiếp tục chạy khi một phần cụm mất đi. PDB giúp bảo vệ ngân sách khi bảo trì; topology và capacity giúp chịu lỗi hạ tầng; readiness, graceful shutdown và cơ chế phục hồi của ứng dụng giúp giữ luồng phục vụ ổn định.
