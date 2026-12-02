# Giãn bản sao qua máy, vùng hoặc miền lỗi

Khi một ứng dụng có nhiều Pod, đặt tất cả bản sao lên cùng một node hoặc cùng một vùng có thể khiến chúng cùng ngừng hoạt động khi miền đó gặp sự cố. Kubernetes cung cấp các cơ chế lập lịch để phân bố Pod qua những miền topology như máy, vùng khả dụng hoặc miền lỗi do tổ chức hạ tầng định nghĩa.

Mục tiêu là giảm nguy cơ một sự cố cục bộ làm mất toàn bộ bản sao của dịch vụ. Ví dụ, một API có sáu Pod có thể được phân bố qua ba availability zone, mỗi vùng hai Pod, rồi tiếp tục trải đều qua các node trong từng vùng. Khi một node hoặc một vùng gặp sự cố, các bản sao ở miền khác vẫn có cơ hội phục vụ.

Trong Kubernetes, hai cơ chế thường dùng là **topology spread constraints** và **pod anti-affinity**. Cả hai ảnh hưởng đến quyết định scheduling, nhưng cung cấp mức kiểm soát khác nhau: topology spread hướng tới phân bố cân bằng theo số lượng, còn anti-affinity có thể cấm hoặc ưu tiên tránh đặt các Pod cùng nhóm vào một miền.

## 1. Miền lỗi và nhãn topology

**Miền lỗi (failure domain)** là một nhóm tài nguyên có thể cùng bị ảnh hưởng bởi một sự cố chung. Miền lỗi có thể nhỏ như một máy chủ hoặc lớn như một vùng hạ tầng.

| Cấp topology | Ví dụ | Sự cố có thể ảnh hưởng |
| --- | --- | --- |
| Node / host | Một máy vật lý hoặc máy ảo | Mất nguồn, kernel panic, lỗi đĩa hoặc lỗi kubelet |
| Rack | Nhóm máy cùng tủ rack, cùng switch hoặc nguồn điện | Switch, nguồn hoặc hạ tầng của rack gặp sự cố |
| Zone | Availability zone trong một region | Mất điện, mạng hoặc dịch vụ hạ tầng của một vùng khả dụng |
| Region | Khu vực địa lý hoặc vùng cloud | Sự cố diện rộng, kết nối liên vùng hoặc dịch vụ vùng |

Kubernetes dùng nhãn trên Node để biểu diễn topology. Một số nhãn chuẩn thường gặp:

| Nhãn Node | Ý nghĩa | Dùng để giãn Pod qua |
| --- | --- | --- |
| `kubernetes.io/hostname` | Tên node | Các máy khác nhau |
| `topology.kubernetes.io/zone` | Zone của node | Các availability zone |
| `topology.kubernetes.io/region` | Region của node | Các region |
| Nhãn tùy chỉnh, ví dụ `topology.example.com/rack` | Miền topology do tổ chức tự định nghĩa | Rack, cụm nguồn điện hoặc miền lỗi nội bộ |

Giá trị nhãn phải phản ánh hạ tầng thực tế. Nếu một nhóm node không có nhãn zone hoặc rack, scheduler có thể không xem nhóm đó như một miền hợp lệ cho constraint tương ứng. Hãy kiểm tra nhãn trước khi cấu hình:

```bash
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region
```

Tên nhãn không tự tạo ra khả năng chịu lỗi. Hai node mang hai giá trị zone khác nhau chỉ thực sự độc lập nếu nhà cung cấp hạ tầng bảo đảm chúng dùng các miền nguồn, mạng và dịch vụ nền phù hợp. Cần hiểu cấu trúc failure domain của nền tảng đang vận hành.

## 2. Vì sao cần phân bố bản sao?

Giả sử một dịch vụ có sáu Pod. Nếu cả sáu Pod cùng nằm trên một node, node đó gặp sự cố sẽ làm dịch vụ mất toàn bộ bản sao. Nếu sáu Pod được chia đều qua ba zone và nhiều node, sự cố một node hoặc một zone ít có khả năng làm mất tất cả bản sao.

Ví dụ phân bố sáu Pod qua ba zone:

| Zone | Phân bố tập trung | Phân bố cân bằng |
| --- | ---: | ---: |
| `zone-a` | 6 | 2 |
| `zone-b` | 0 | 2 |
| `zone-c` | 0 | 2 |
| Tổng | 6 | 6 |

Phân bố cân bằng giảm phạm vi ảnh hưởng của lỗi ở một miền. Tuy nhiên, nó không tự bảo đảm dịch vụ tiếp tục hoạt động: các Pod còn lại vẫn cần đủ CPU, bộ nhớ, kết nối mạng, volume và khả năng xử lý tải sau sự cố. Cần tính trước năng lực dự phòng (spare capacity) ở các miền còn lại.

## 3. Topology spread constraints

`topologySpreadConstraints` cho phép khai báo cách các Pod cùng nhóm được phân bố qua những miền topology. Scheduler dùng constraint để đánh giá node ứng viên khi lập lịch Pod mới.

Các trường chính:

| Trường | Ý nghĩa |
| --- | --- |
| `maxSkew` | Độ chênh lệch tối đa cho phép giữa số Pod khớp selector ở các miền topology đủ điều kiện |
| `topologyKey` | Nhãn Node xác định miền topology, ví dụ hostname hoặc zone |
| `whenUnsatisfiable` | Cách xử lý khi đặt Pod vào node sẽ làm vi phạm độ chênh lệch |
| `labelSelector` | Chọn nhóm Pod được đếm khi tính độ chênh lệch |

Hai giá trị thường dùng của `whenUnsatisfiable`:

- **`DoNotSchedule`:** constraint cứng. Scheduler không đặt Pod vào node nếu việc đặt đó làm độ lệch vượt `maxSkew`. Pod có thể ở `Pending` nếu không còn node phù hợp.
- **`ScheduleAnyway`:** constraint mềm. Scheduler vẫn có thể đặt Pod dù không đạt độ cân bằng mong muốn, nhưng ưu tiên node giúp giảm độ lệch.

`maxSkew` là số nguyên dương. Với `maxSkew: 1`, mục tiêu là giữ số Pod khớp selector giữa các miền đủ điều kiện chênh nhau không quá một Pod sau khi đặt Pod mới. Kết quả còn phụ thuộc tập node đủ điều kiện, số miền topology hiện có và các ràng buộc scheduling khác.

### Ví dụ: giãn API qua zone và node

Manifest sau yêu cầu Deployment chạy sáu Pod, phân bố cân bằng qua zone và ưu tiên trải đều trên các node:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 6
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
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: example.com/commerce/checkout-api:1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
```

Constraint thứ nhất yêu cầu phân bố qua zone với `DoNotSchedule`. Nếu một zone đã có nhiều Pod hơn các zone khác, scheduler sẽ tránh đặt thêm Pod vào zone đó khi việc này làm vượt `maxSkew`. Constraint thứ hai dùng hostname với `ScheduleAnyway`, nên scheduler cố gắng trải các Pod qua nhiều node nhưng vẫn có thể đặt chung node nếu thiếu lựa chọn phù hợp.

`labelSelector` phải khớp với label trong Pod template. Nếu selector sai hoặc không chọn đúng nhóm Pod, scheduler sẽ đếm sai tập Pod cần phân bố. Trong ví dụ, cả selector và template đều dùng `app: checkout-api`.

### Cách scheduler áp dụng constraint

Quá trình lập lịch tổng quát:

1. Scheduler tìm các node đáp ứng điều kiện cơ bản như resource requests, node affinity, node selector, taints/tolerations, giới hạn volume và các ràng buộc khác.
2. Scheduler xác định miền topology của các node đủ điều kiện dựa trên `topologyKey` và nhãn Node.
3. Scheduler đếm các Pod khớp `labelSelector` trong từng miền và tính độ lệch sau khi giả định đặt Pod mới.
4. Với `DoNotSchedule`, node làm vi phạm constraint bị loại khỏi tập node có thể chọn. Với `ScheduleAnyway`, điểm số ưu tiên node cải thiện độ cân bằng.
5. Scheduler chọn node cuối cùng theo tổng hợp các plugin và chính sách scheduling, rồi bind Pod vào node đó.

Topology spread không bỏ qua các điều kiện khác. Một node có thể giúp cân bằng zone nhưng vẫn không được chọn vì thiếu CPU, không thỏa node affinity, bị taint hoặc không truy cập được volume cần thiết.

### Chọn DoNotSchedule hay ScheduleAnyway?

| Tiêu chí | `DoNotSchedule` | `ScheduleAnyway` |
| --- | --- | --- |
| Mức bảo đảm phân bố | Cứng theo constraint đã khai báo | Ưu tiên cân bằng nhưng cho phép lệch |
| Khi thiếu node hoặc miền phù hợp | Pod có thể ở `Pending` | Pod vẫn có thể được đặt ở miền còn khả dụng |
| Đánh đổi | Có thể giảm khả năng đặt Pod trong lúc thiếu tài nguyên | Có thể tạo phân bố không đều trong tình huống xấu |
| Dùng khi | Cần giữ giới hạn chênh lệch để tránh tập trung bản sao | Cần ưu tiên khả năng chạy Pod nhưng vẫn muốn cân bằng |

Một cách thiết kế phổ biến là dùng constraint cứng cho zone và constraint mềm cho hostname. Cấu hình này tránh tập trung tất cả bản sao vào một zone, nhưng vẫn cho phép scheduler linh hoạt khi một số node không còn tài nguyên.

## 4. Pod anti-affinity

Pod anti-affinity cho phép Pod tránh được những Pod khác có nhãn nhất định trong một miền topology. Cơ chế này phù hợp khi cần bảo đảm các bản sao không cùng nằm trên một node hoặc muốn ưu tiên đặt chúng xa nhau.

Có hai cách khai báo:

- **`requiredDuringSchedulingIgnoredDuringExecution`:** điều kiện cứng khi lập lịch. Scheduler không đặt Pod nếu miền topology đã có Pod khớp selector. Nếu số node không đủ, một số Pod sẽ không được lập lịch.
- **`preferredDuringSchedulingIgnoredDuringExecution`:** điều kiện mềm. Scheduler ưu tiên node tránh Pod khớp selector, nhưng có thể chọn node vi phạm nếu cần.

Tên `IgnoredDuringExecution` nhấn mạnh rằng điều kiện được kiểm tra khi lập lịch. Nếu topology hoặc nhãn thay đổi sau khi Pod đã chạy, anti-affinity không tự di chuyển Pod đang tồn tại.

### Ví dụ: mỗi node chỉ có một Pod của ứng dụng

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payment-api
  template:
    metadata:
      labels:
        app: payment-api
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: payment-api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: api
          image: example.com/commerce/payment-api:1.0
          ports:
            - containerPort: 8080
```

Với cấu hình này, scheduler không đặt hai Pod có label `app: payment-api` lên cùng hostname. Nếu cluster chỉ có hai node đủ điều kiện mà Deployment yêu cầu ba replica, Pod thứ ba có thể ở `Pending`. Điều này bảo vệ quy tắc một Pod mỗi node nhưng làm giảm tính linh hoạt khi thiếu node.

Để cho phép scheduler linh hoạt hơn, có thể dùng `preferredDuringSchedulingIgnoredDuringExecution` với trọng số. Khi đó anti-affinity là ưu tiên, không phải điều kiện bắt buộc.

### Anti-affinity theo zone

Có thể thay `topologyKey` bằng `topology.kubernetes.io/zone` để tránh đặt các Pod khớp selector trong cùng zone. Tuy nhiên, nếu số replica lớn hơn số zone, anti-affinity cứng theo zone có thể khiến các Pod còn lại không thể lập lịch. Với mục tiêu phân bố nhiều bản sao qua nhiều zone, topology spread thường linh hoạt hơn vì cho phép nhiều Pod trong một zone nhưng kiểm soát độ lệch giữa các zone.

## 5. So sánh topology spread, anti-affinity và node affinity

Ba cơ chế này thường được dùng cùng nhau nhưng giải quyết các câu hỏi khác nhau:

| Cơ chế | Câu hỏi | Hành vi |
| --- | --- | --- |
| Topology spread constraints | Các Pod cùng nhóm nên được chia đều qua các miền như thế nào? | Kiểm soát độ chênh lệch số lượng Pod giữa các miền |
| Pod anti-affinity | Pod này có được đặt cùng miền với các Pod có nhãn nhất định không? | Cấm hoặc ưu tiên tránh miền đã có Pod khớp selector |
| Node affinity / nodeSelector | Pod được phép hoặc nên chạy trên loại node nào? | Chọn node theo label của chính Node, ví dụ SSD, GPU, OS hoặc nhóm phần cứng |

Ví dụ, node affinity có thể yêu cầu API chỉ chạy trên node Linux. Topology spread có thể chia API qua ba zone trong tập node Linux đó. Pod anti-affinity có thể ngăn hai bản sao API cùng nằm trên một hostname. Mỗi điều kiện thu hẹp hoặc xếp hạng tập node theo mục đích riêng.

Không nên thêm nhiều constraint cứng mà không kiểm tra số node, số zone và tài nguyên khả dụng. Kết hợp node affinity quá hẹp, anti-affinity bắt buộc và topology spread cứng có thể khiến scheduler không tìm được node nào dù cluster vẫn còn CPU tổng thể.

## 6. Chọn miền topology phù hợp với mục tiêu chịu lỗi

Chọn `topologyKey` theo loại sự cố muốn giảm thiểu:

| Mục tiêu | topologyKey gợi ý | Lưu ý |
| --- | --- | --- |
| Tránh lỗi một máy làm mất mọi bản sao | `kubernetes.io/hostname` | Cần đủ số node phù hợp và phân bố tài nguyên hợp lý |
| Tránh lỗi một availability zone | `topology.kubernetes.io/zone` | Cluster cần có node ở nhiều zone; các zone phải là miền lỗi độc lập theo hạ tầng |
| Tránh lỗi một region | `topology.kubernetes.io/region` | Phù hợp khi ứng dụng và dữ liệu hỗ trợ độ trễ, kết nối và vận hành liên vùng |
| Tránh lỗi một rack hoặc nhóm nguồn | Nhãn topology tùy chỉnh | Hạ tầng phải gắn nhãn chính xác và nhất quán trên mọi node liên quan |

Miền càng lớn thì mức cô lập lỗi tiềm năng càng cao, nhưng chi phí và độ phức tạp cũng tăng. Phân bố qua region có thể làm tăng latency giữa các replica, chi phí truyền dữ liệu và độ phức tạp của quorum. Với cơ sở dữ liệu, cần xem xét vị trí leader, replication lag, quorum và chính sách ghi trước khi trải thành viên qua region.

## 7. Kết hợp với volume và workload có trạng thái

Giãn Pod không thể tách rời topology của lưu trữ. Một PersistentVolume có thể chỉ được gắn trong một zone hoặc có ràng buộc node cụ thể. Nếu StatefulSet cần gắn PVC đã nằm ở `zone-a`, Pod tương ứng không thể tự do chuyển sang `zone-b` chỉ vì topology spread muốn cân bằng.

Với storage được cấp động, `volumeBindingMode: WaitForFirstConsumer` cho phép trì hoãn việc chọn hoặc tạo volume cho đến khi scheduler biết Pod sẽ chạy ở đâu. Nhờ đó, provisioner có thể tạo volume trong topology phù hợp với Pod. Cơ chế này không di chuyển volume đã tồn tại và cũng không thay thế việc thiết kế replication dữ liệu.

Ví dụ StorageClass minh họa:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-wait
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
```

Tên provisioner ở trên là placeholder; cần dùng CSI driver thực tế của cluster. Khi triển khai StatefulSet qua nhiều zone, cần xác nhận storage backend hỗ trợ cấp volume tại các zone đó và ứng dụng có thể phục hồi khi một zone mất kết nối.

## 8. Giãn bản sao không tự bảo đảm tính sẵn sàng

Topology spread và anti-affinity quyết định vị trí Pod mới. Chúng không tự bảo đảm dịch vụ còn đủ năng lực khi miền lỗi xảy ra. Một thiết kế chịu lỗi cần kết hợp nhiều yếu tố:

- **Đủ số replica:** số bản sao phải phù hợp với số miền cần bảo vệ. Một Pod không thể đồng thời hiện diện ở nhiều zone.
- **Dự phòng tài nguyên:** các node còn lại phải đủ CPU, bộ nhớ và tài nguyên mạng để gánh tải sau khi mất một node hoặc zone.
- **Readiness và Service:** Pod chưa sẵn sàng không nên nhận lưu lượng mới; Service cần có endpoint từ các miền còn khỏe.
- **PodDisruptionBudget (PDB):** giới hạn số Pod có thể bị gián đoạn bởi các thao tác voluntary disruption như drain node. PDB không ngăn lỗi bất ngờ của node hoặc zone và không thay thế topology spread.
- **Ứng dụng và dữ liệu:** replica cần phối hợp đúng cách, xử lý retry và bảo vệ nhất quán dữ liệu. Với database, cần hiểu quorum và replication.
- **Autoscaling và năng lực cluster:** HPA có thể tăng số Pod, nhưng nếu node không còn chỗ, Pod mới vẫn Pending. Cluster Autoscaler hoặc cơ chế cấp node cần có khả năng bổ sung năng lực ở các miền phù hợp.

Ví dụ, ba Pod được chia đều qua ba zone vẫn có thể mất khả năng phục vụ nếu ứng dụng yêu cầu quorum ba thành viên và một zone ngừng hoạt động. Việc phân bố giảm rủi ro tập trung nhưng không tự định nghĩa mức quorum hay chính sách failover của ứng dụng.

## 9. Hành vi khi một miền lỗi

Giả sử Deployment có sáu Pod, được chia hai Pod trên mỗi zone. Khi `zone-a` mất kết nối, các Pod ở `zone-b` và `zone-c` có thể tiếp tục phục vụ. Control plane phát hiện node không sẵn sàng theo heartbeat và chính sách của cluster; controller có thể tạo Pod thay thế nếu trạng thái mong muốn yêu cầu.

Tuy nhiên, Pod thay thế phải thỏa các constraint. Nếu dùng `DoNotSchedule` và các miền còn lại đã có số Pod khiến việc đặt thêm vượt `maxSkew`, Pod mới có thể chờ. Nếu dùng `ScheduleAnyway`, scheduler có thể đặt Pod ở miền còn tài nguyên dù phân bố không còn cân bằng hoàn toàn.

Đây là đánh đổi giữa **giữ quy tắc phân bố** và **đặt được Pod để phục hồi dung lượng**. Hãy chọn dựa trên yêu cầu dịch vụ:

- Nếu không muốn tập trung quá nhiều replica vào một zone, dùng `DoNotSchedule` và chấp nhận có thể thiếu replica trong lúc sự cố.
- Nếu ưu tiên phục hồi số lượng Pod và chấp nhận phân bố lệch tạm thời, dùng `ScheduleAnyway`.
- Nếu cần ngăn hai bản sao cùng node, dùng anti-affinity theo hostname; hãy bảo đảm cluster có đủ node để đáp ứng replica mục tiêu.

Pod đã chạy không tự di chuyển sang node khác chỉ vì topology thay đổi. Scheduler áp dụng constraint khi lập lịch Pod mới. Muốn tái cân bằng Pod hiện có có thể cần quy trình rollout có kiểm soát hoặc công cụ descheduler riêng; việc di chuyển phải tính đến gián đoạn và dữ liệu gắn với Pod.

## 10. Chẩn đoán khi Pod không được giãn như mong đợi

Khi Pod ở `Pending` hoặc các bản sao tập trung vào một miền, hãy kiểm tra từ nhãn Node đến điều kiện scheduling và selector.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pod `Pending` với `FailedScheduling` | Constraint cứng không thể thỏa, thiếu node, thiếu nhãn topology hoặc thiếu tài nguyên | `kubectl describe pod <pod>`; đọc events và kiểm tra nhãn node |
| Pod tập trung ở một zone | Constraint thiếu, selector không khớp, zone label không đầy đủ hoặc chỉ một zone có node đủ điều kiện | `kubectl get nodes -L topology.kubernetes.io/zone`; `kubectl get pods -o wide` |
| Anti-affinity làm một số replica không được lập lịch | Số node hoặc zone đủ điều kiện ít hơn số Pod cần đặt | Kiểm tra `requiredDuringSchedulingIgnoredDuringExecution`, node affinity và số node khả dụng |
| Pod stateful không thể chạy ở zone khác | PVC/PV có topology cố định hoặc volume chưa detach khỏi node cũ | `kubectl get pvc,pv`; `kubectl describe pod`; kiểm tra StorageClass và sự kiện CSI |
| Sau khi thêm node vẫn không cân bằng | Pod cũ không tự được di chuyển; node mới thiếu label hoặc không thỏa điều kiện | Kiểm tra nhãn node và xác định có cần rollout/descheduler hay không |

Các lệnh thường dùng:

```bash
# Kiểm tra nhãn topology của node
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region

# Xem vị trí thực tế của Pod
kubectl get pods -l app=checkout-api -o wide

# Xem constraint và sự kiện của Pod chưa lập lịch
kubectl describe pod <pod-name>

# Xem workload, storage và disruption budget
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pvc,pv
kubectl get poddisruptionbudgets -A
```

Khi đọc `FailedScheduling`, chú ý thông điệp về topology spread, pod anti-affinity, taint, node affinity, resource requests và volume. Một Pod có thể không được đặt dù cluster còn tổng tài nguyên, vì không có node đơn lẻ nào đáp ứng đồng thời tất cả điều kiện.

## 11. Những nhầm lẫn thường gặp

- **Topology spread tự di chuyển Pod đang chạy để cân bằng:** không đúng. Constraint được áp dụng khi lập lịch Pod; Pod hiện có không tự di chuyển.
- **`DoNotSchedule` bảo đảm dịch vụ luôn có đủ replica:** không đúng. Nó có thể giữ Pod ở `Pending` nếu không thể đáp ứng phân bố đã khai báo.
- **`ScheduleAnyway` bảo đảm số Pod bằng nhau ở mọi miền:** không đúng. Đây là ưu tiên khi chấm điểm, không phải điều kiện bắt buộc.
- **Pod anti-affinity và topology spread giống nhau:** không đúng. Anti-affinity tránh hoặc cấm đồng vị trí với Pod khớp selector; topology spread kiểm soát độ lệch số lượng giữa các miền.
- **Node affinity dùng để phân bố bản sao:** node affinity chọn loại node được phép hoặc được ưu tiên; nó không trực tiếp cân bằng số Pod qua miền.
- **PDB thay thế topology spread:** không đúng. PDB giới hạn voluntary disruption; topology spread và anti-affinity điều khiển vị trí khi lập lịch.
- **Khác zone label nghĩa là mọi hạ tầng hoàn toàn độc lập:** không đúng. Cần xác minh miền lỗi thực tế của nhà cung cấp và các phụ thuộc chung.
- **Có nhiều replica thì tự động chịu được mất zone:** không đúng nếu các replica cùng nằm trong một zone, thiếu năng lực dự phòng hoặc ứng dụng không chịu được mất thành viên.

## Tự kiểm tra

**Tình huống 1:** Một Deployment có sáu replica trong cluster ba zone. Bạn muốn số Pod giữa các zone chênh nhau tối đa một. Hãy chọn `topologyKey`, `maxSkew` và `whenUnsatisfiable` phù hợp.

**Tình huống 2:** Một ứng dụng có ba replica nhưng cluster chỉ có hai node đủ điều kiện. Pod anti-affinity cứng theo hostname được khai báo. Điều gì có thể xảy ra và vì sao?

**Tình huống 3:** StatefulSet có Pod `db-1` với PVC chỉ gắn được ở `zone-a`. Topology spread yêu cầu Pod ở `zone-b`. Vì sao Pod có thể không được lập lịch?

**Tình huống 4:** Sau khi thêm một node mới ở `zone-c`, các Pod hiện có vẫn tập trung ở `zone-a` và `zone-b`. Vì sao scheduler không tự chuyển chúng sang node mới?

Gợi ý trả lời:

1. Dùng `topologyKey: topology.kubernetes.io/zone`, `maxSkew: 1` và `whenUnsatisfiable: DoNotSchedule` nếu cần quy tắc cứng; dùng `ScheduleAnyway` nếu ưu tiên đặt Pod ngay cả khi phân bố lệch.
2. Hai Pod có thể được đặt trên hai node, Pod thứ ba ở `Pending` vì không node nào thỏa điều kiện không đồng vị trí với Pod đã có.
3. Scheduler phải thỏa cả constraint topology và ràng buộc node/zone của volume. Nếu volume chỉ gắn ở `zone-a`, node ở `zone-b` không đáp ứng được yêu cầu lưu trữ.
4. Scheduler chỉ chọn node cho Pod chưa được gán. Pod đang chạy không tự di chuyển khi topology thay đổi; cần một quy trình tái cân bằng có kiểm soát nếu muốn phân bố lại.

Khi giãn bản sao, hãy bắt đầu từ miền lỗi cần bảo vệ, xác minh nhãn topology phản ánh đúng hạ tầng, rồi chọn topology spread hoặc anti-affinity với mức cứng phù hợp. Kết quả scheduling chỉ là một phần của tính sẵn sàng; năng lực dự phòng, storage, discovery và khả năng phục hồi của ứng dụng cũng phải phù hợp với cùng mục tiêu.
