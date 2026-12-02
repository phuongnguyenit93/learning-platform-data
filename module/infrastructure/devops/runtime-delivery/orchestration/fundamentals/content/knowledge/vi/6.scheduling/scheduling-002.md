# Phân biệt điều kiện bắt buộc với ưu tiên khi chọn vị trí

Khi Kubernetes lập lịch một Pod, scheduler phải chọn một node đáp ứng các điều kiện của workload và phù hợp với trạng thái tài nguyên của cluster. Có những điều kiện là ranh giới cứng: node không đáp ứng thì Pod không thể được đặt ở đó. Cũng có những mong muốn chỉ mang tính ưu tiên: scheduler cố gắng chọn node phù hợp hơn, nhưng có thể chọn phương án khác nếu cần.

Phân biệt **điều kiện bắt buộc (hard constraints)** với **ưu tiên (soft preferences)** giúp người thiết kế kiểm soát vị trí chạy workload mà vẫn giữ được khả năng sử dụng tài nguyên linh hoạt. Nếu biến mọi mong muốn thành điều kiện bắt buộc, Pod có thể Pending dù cluster còn tài nguyên. Nếu chỉ dùng ưu tiên cho một yêu cầu an toàn hoặc tuân thủ, scheduler có thể chọn vị trí không đáp ứng mục tiêu đó.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu scheduling như một phần của quá trình duy trì trạng thái mong muốn trên cluster. Các lựa chọn placement ảnh hưởng đến khả năng phân tán replica, sử dụng node chuyên dụng, gắn volume, tự phục hồi và autoscaling. Bài này tập trung vào cách Kubernetes áp dụng điều kiện bắt buộc và ưu tiên khi chọn vị trí cho Pod.

## 1. Hard constraint và soft preference khác nhau thế nào?

**Hard constraint** xác định tập node hợp lệ. Nếu một node vi phạm bất kỳ điều kiện bắt buộc nào, scheduler loại node đó khỏi danh sách ứng viên. Nếu không còn node nào hợp lệ, Pod chưa thể được schedule và thường ở trạng thái Pending với lý do trong Events.

**Soft preference** thể hiện mức độ mong muốn của người thiết kế. Scheduler ưu tiên node đáp ứng mong muốn đó khi xếp hạng các node hợp lệ. Nếu không có node nào đáp ứng preference, scheduler vẫn có thể chọn node khác miễn là node đó vượt qua tất cả điều kiện bắt buộc.

Ví dụ, một API cần chạy trên Linux là yêu cầu bắt buộc. Nhóm vận hành thích chạy API ở zone-a vì độ trễ đến cơ sở dữ liệu thấp hơn là một ưu tiên. Nếu zone-a hết tài nguyên nhưng zone-b vẫn đáp ứng các yêu cầu cứng, scheduler có thể chọn zone-b.

| Khía cạnh | Điều kiện bắt buộc | Ưu tiên |
|---|---|---|
| Mục tiêu | Xác định node được phép chạy Pod | Xếp hạng node phù hợp hơn |
| Khi không đáp ứng | Node bị loại khỏi ứng viên | Node nhận điểm thấp hơn hoặc không được cộng điểm |
| Kết quả khi không có node phù hợp | Pod có thể Pending | Scheduler vẫn có thể chọn node khác hợp lệ |
| Ví dụ | Phải chạy trên Linux; phải có GPU; không được đặt cùng node với workload khác | Thích zone-a; thích node có SSD; thích phân tán replica |
| Cách diễn đạt thường gặp trong Kubernetes | required, selector, DoNotSchedule, resource fit | preferred, ScheduleAnyway, scoring |

Scheduler không xem preference là giấy phép vi phạm hard constraint. Một node có điểm ưu tiên cao vẫn bị loại nếu không đáp ứng điều kiện bắt buộc.

## 2. Scheduler chọn node theo những bước nào?

Ở mức khái quát, scheduler xử lý một Pod chưa được gán node theo hai giai đoạn chính:

1. **Filter:** loại các node không đáp ứng điều kiện bắt buộc. Các điều kiện có thể gồm tài nguyên, node selector, node affinity, taints/tolerations, yêu cầu volume, cổng đã sử dụng và các ràng buộc khác.
2. **Score:** chấm điểm các node còn lại dựa trên các tiêu chí ưu tiên. Scheduler chọn node có kết quả xếp hạng phù hợp nhất theo cấu hình plugin và trọng số hiện hành.

Sơ đồ đơn giản:

~~~mermaid
flowchart TD
    A["Pod chưa được gán node"] --> B["Đọc yêu cầu và trạng thái cluster"]
    B --> C["Filter: loại node vi phạm hard constraints"]
    C --> D{"Còn node hợp lệ?"}
    D -->|Không| E["Pod Pending; ghi nhận lý do scheduling"]
    D -->|Có| F["Score: đánh giá preferences và chính sách"]
    F --> G["Chọn node phù hợp nhất"]
    G --> H["Bind Pod vào node"]
    H --> I["Kubelet trên node tiếp nhận Pod"]
~~~

Đây là mô hình khái quát. Scheduler thực tế có các extension point và plugin cho nhiều giai đoạn khác nhau như PreFilter, Filter, PreScore, Score, Reserve, Permit, PreBind và Bind. Một plugin có thể tham gia nhiều giai đoạn. Tuy nhiên, nguyên tắc cần nhớ là điều kiện cứng quyết định node có hợp lệ hay không, còn điểm số giúp chọn giữa các node hợp lệ.

Scheduler chỉ quyết định Pod sẽ được gán vào node nào. Kubelet và container runtime trên node tiếp tục thực hiện việc chuẩn bị volume, tải image và khởi chạy container. Pod được bind thành công chưa có nghĩa ứng dụng đã Ready.

## 3. Những cách khai báo điều kiện bắt buộc

### nodeSelector: chọn node theo nhãn

nodeSelector là cách đơn giản để yêu cầu Pod chỉ chạy trên node có tất cả cặp key/value được khai báo. Đây là điều kiện bắt buộc.

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    nodepool: general
~~~

Pod chỉ phù hợp với node có cả nhãn kubernetes.io/os=linux và nodepool=general. Nếu thiếu một trong hai nhãn hoặc giá trị không khớp, node bị loại.

nodeSelector dễ đọc và phù hợp với yêu cầu đơn giản. Khi cần biểu đạt nhiều lựa chọn, điều kiện phủ định hoặc kết hợp logic, node affinity linh hoạt hơn.

### required node affinity: điều kiện nhãn có logic

nodeAffinity cho phép mô tả điều kiện phức tạp hơn nodeSelector. Trường requiredDuringSchedulingIgnoredDuringExecution tạo điều kiện bắt buộc khi scheduler chọn node.

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/os
                operator: In
                values:
                  - linux
              - key: nodepool
                operator: In
                values:
                  - general
                  - compute
~~~

Trong node affinity:

- Các biểu thức matchExpressions trong cùng một nodeSelectorTerm được kết hợp bằng AND.
- Nhiều nodeSelectorTerms được kết hợp bằng OR.
- In yêu cầu giá trị nhãn nằm trong danh sách.
- NotIn loại node có giá trị nằm trong danh sách.
- Exists yêu cầu nhãn tồn tại.
- DoesNotExist yêu cầu nhãn không tồn tại.
- Gt và Lt so sánh giá trị nhãn dạng số nguyên với ngưỡng được khai báo.

Ví dụ trên yêu cầu node chạy Linux và thuộc nodepool general hoặc compute. Nếu muốn node thuộc general hoặc compute nhưng không nhất thiết cả hai cùng lúc, có thể dùng một biểu thức In với hai giá trị như trên.

Tên trường requiredDuringSchedulingIgnoredDuringExecution có hai phần ý nghĩa:

- DuringScheduling: điều kiện được xét khi scheduler chọn node.
- IgnoredDuringExecution: nếu nhãn node thay đổi sau khi Pod đã chạy, Kubernetes không tự động đuổi Pod chỉ vì điều kiện node affinity không còn đúng.

Nếu workload cần tiếp tục đáp ứng chính sách sau khi đã chạy, đội vận hành phải có cơ chế quản lý thay đổi nhãn và kiểm soát vòng đời phù hợp. Hard constraint ở thời điểm scheduling không tự trở thành cơ chế eviction liên tục.

### Pod affinity và pod anti-affinity

node affinity xét nhãn của node. Pod affinity và pod anti-affinity xét vị trí tương đối của Pod so với các Pod khác dựa trên nhãn và topology.

- **Pod affinity:** yêu cầu hoặc ưu tiên đặt Pod gần các Pod có nhãn phù hợp. Ví dụ, đặt một worker gần cache để giảm độ trễ mạng.
- **Pod anti-affinity:** yêu cầu hoặc ưu tiên đặt Pod tránh các Pod có nhãn phù hợp. Ví dụ, phân tán các replica của một API để giảm ảnh hưởng khi một node gặp sự cố.

Pod affinity có thể được khai báo ở dạng requiredDuringSchedulingIgnoredDuringExecution hoặc preferredDuringSchedulingIgnoredDuringExecution. Pod anti-affinity cũng có hai dạng tương ứng.

Ví dụ, yêu cầu cứng để không đặt hai replica có nhãn app=payments trên cùng một node:

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: payments
          topologyKey: kubernetes.io/hostname
~~~

topologyKey xác định miền topology dùng để so sánh vị trí. Với kubernetes.io/hostname, các Pod được phân biệt theo node. Nếu dùng topology.kubernetes.io/zone, điều kiện được xét theo zone.

Điều kiện anti-affinity cứng có thể làm giảm mạnh số node hợp lệ. Ví dụ, ba replica cần nằm trên ba node khác nhau nhưng cluster chỉ có hai node phù hợp thì ít nhất một Pod sẽ Pending. Điều này có thể xảy ra ngay cả khi tổng CPU và memory của cluster còn đủ.

Pod affinity/anti-affinity còn hỗ trợ xác định namespace áp dụng cho Pod được so khớp. Khi thiết kế selector và namespace, cần kiểm tra phạm vi đối tượng thật sự tham gia điều kiện; một selector quá rộng có thể khiến scheduler không tìm được vị trí.

### Topology spread constraints

Topology spread constraints điều khiển cách phân bố các Pod theo các miền topology như node, zone hoặc rack. Trường whenUnsatisfiable quyết định cách xử lý khi việc giữ mức phân tán mong muốn không thể thực hiện:

- DoNotSchedule: điều kiện phân tán được áp dụng như ràng buộc cứng; Pod có thể Pending nếu không thể giữ maxSkew.
- ScheduleAnyway: scheduler vẫn có thể đặt Pod, nhưng ưu tiên node giúp cải thiện mức phân tán.

Ví dụ:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: payments
~~~

maxSkew giới hạn chênh lệch số Pod phù hợp giữa các topology domain theo cách Kubernetes tính toán. topologyKey xác định nhãn dùng để chia miền. labelSelector xác định nhóm Pod được tính trong phép phân bố.

Nếu mục tiêu là ưu tiên phân tán mà vẫn muốn tận dụng node còn trống khi cluster mất cân bằng, ScheduleAnyway thường linh hoạt hơn. Nếu yêu cầu phân bố là điều kiện sẵn sàng hoặc tuân thủ, DoNotSchedule có thể phù hợp, nhưng cần chấp nhận khả năng Pod Pending khi không đủ miền topology.

## 4. Những cách khai báo ưu tiên

### preferred node affinity

preferredDuringSchedulingIgnoredDuringExecution biểu diễn mong muốn về node. Mỗi preference có một weight từ 1 đến 100 và một node selector term.

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
        - weight: 30
          preference:
            matchExpressions:
              - key: nodepool
                operator: In
                values:
                  - compute
~~~

Scheduler cộng điểm theo các preference phù hợp và kết hợp kết quả với điểm từ các plugin khác. Weight lớn hơn thể hiện mức quan trọng cao hơn trong phạm vi plugin node affinity, nhưng không phải xác suất và không đảm bảo node đó luôn được chọn. Node vẫn phải vượt qua tất cả hard constraint và có thể được xếp hạng bởi các tiêu chí khác như tài nguyên, topology hoặc chính sách scheduler.

Nếu zone-a không có node hợp lệ, Pod vẫn có thể được đặt ở zone khác. Đây chính là khác biệt giữa preference và required affinity.

### preferred pod affinity và anti-affinity

Có thể dùng preferred pod anti-affinity để khuyến khích phân tán replica, thay vì bắt buộc mỗi replica phải nằm trên một node riêng.

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 90
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: payments
            topologyKey: kubernetes.io/hostname
~~~

Nếu có đủ node, scheduler thường ưu tiên đặt các Pod payments trên những node khác nhau. Nếu cluster chỉ còn một node phù hợp, scheduler vẫn có thể đặt thêm replica ở đó thay vì để Pod Pending chỉ vì mong muốn phân tán.

### ScheduleAnyway trong topology spread

Khi dùng topologySpreadConstraints với whenUnsatisfiable: ScheduleAnyway, scheduler cố gắng chọn node giúp giảm độ lệch phân bố nhưng không từ chối Pod chỉ vì không đạt maxSkew. Đây là một cách biểu đạt ưu tiên phân tán theo topology.

## 5. Taints và tolerations: kiểm soát node được phép nhận Pod

Taints và tolerations thường được dùng cùng node affinity nhưng có ngữ nghĩa riêng:

- **Taint** được đặt trên node để đánh dấu node không nên nhận các Pod không có toleration tương ứng.
- **Toleration** được đặt trên Pod để cho phép Pod chấp nhận một taint phù hợp.

Điểm quan trọng: toleration chỉ cho phép Pod được xem xét trên node có taint đó; toleration không tự thu hút Pod đến node. Muốn Pod ưu tiên hoặc bắt buộc chạy trên node chuyên dụng, cần kết hợp toleration với node affinity hoặc nodeSelector.

Ba effect thường gặp:

| Effect | Hành vi |
|---|---|
| NoSchedule | Không schedule Pod mới lên node nếu Pod không có toleration phù hợp |
| PreferNoSchedule | Cố gắng tránh node đối với Pod không tolerate taint, nhưng có thể vẫn schedule nếu cần |
| NoExecute | Không schedule Pod mới và có thể loại Pod đang chạy nếu Pod không tolerate taint |

Ví dụ, node chuyên dụng có taint workload=batch:NoSchedule. Pod batch cần khai báo:

~~~yaml
spec:
  tolerations:
    - key: workload
      operator: Equal
      value: batch
      effect: NoSchedule
~~~

Pod này có thể được xem xét trên node có taint tương ứng. Nhưng nếu Pod không có nodeSelector hoặc node affinity, scheduler không có lý do để chỉ chọn node batch; nó vẫn có thể chạy ở một node khác không có taint.

Với NoExecute, toleration có thể có tolerationSeconds để xác định khoảng thời gian Pod được tiếp tục tồn tại sau khi taint xuất hiện. Sau thời gian đó, Pod có thể bị evict nếu taint vẫn còn và không có toleration khác phù hợp.

## 6. Ví dụ kết hợp: bắt buộc đúng hệ điều hành, ưu tiên zone và cho phép node chuyên dụng

Giả sử một API cần:

- Chỉ chạy trên node Linux.
- Ưu tiên zone-a để giảm độ trễ.
- Cố gắng phân tán replica theo zone.
- Có thể chạy trên node chuyên dụng mang taint workload=api.
- Yêu cầu tài nguyên tối thiểu để scheduler đánh giá khả năng đáp ứng.

Một Pod template có thể khai báo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments
  template:
    metadata:
      labels:
        app: payments
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - linux
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: topology.kubernetes.io/zone
                    operator: In
                    values:
                      - zone-a
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 90
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: payments
                topologyKey: kubernetes.io/hostname
      tolerations:
        - key: workload
          operator: Equal
          value: api
          effect: NoSchedule
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: payments
      containers:
        - name: payments
          image: example/payments:2.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
~~~

Trong ví dụ:

- Node không chạy Linux bị loại bởi required node affinity.
- Node ở zone-a được cộng điểm ưu tiên, nhưng zone khác vẫn có thể được chọn.
- Pod anti-affinity ưu tiên phân tán replica theo hostname.
- Toleration cho phép Pod chạy trên node mang taint workload=api:NoSchedule.
- Topology spread với ScheduleAnyway khuyến khích phân bố Pod cân bằng giữa các zone.
- CPU và memory requests tham gia kiểm tra khả năng đáp ứng tài nguyên của node.

Nếu yêu cầu thực tế là mỗi replica bắt buộc phải ở một zone khác nhau, cần chuyển topology spread sang DoNotSchedule và đánh giá khả năng cluster có đủ zone/node phù hợp. Nếu API tuyệt đối không được chạy trên node không chuyên dụng, cần thêm điều kiện placement phù hợp và bảo đảm các node được gắn nhãn/taint nhất quán. Chỉ có toleration không tạo ra yêu cầu bắt buộc chạy trên node chuyên dụng.

## 7. Điều kiện ngầm định cũng có thể loại node

Pod có thể Pending dù manifest không khai báo node affinity hay taints. Scheduler còn xét nhiều điều kiện khác:

**CPU và memory requests.** Scheduler sử dụng requests để đánh giá node có đủ tài nguyên cấp phát cho Pod hay không. CPU/memory limits không thay thế requests trong phép tính fit thông thường. Một node có mức sử dụng thực tế thấp nhưng allocatable đã bị requests của các Pod khác chiếm hết vẫn có thể bị loại.

**Extended resources.** Workload yêu cầu GPU hoặc tài nguyên mở rộng khác chỉ có thể chạy trên node quảng bá tài nguyên đó và còn đủ lượng cần thiết.

**Volume và topology lưu trữ.** PersistentVolume có node affinity, zone hoặc ràng buộc topology. Pod cần gắn volume có thể chỉ chạy trên một nhóm node phù hợp. StorageClass với volumeBindingMode WaitForFirstConsumer cho phép việc bind/provision volume được trì hoãn để xét vị trí Pod.

**Cổng hostPort.** Nếu Pod yêu cầu một hostPort đã được sử dụng trên node, node đó có thể không còn phù hợp.

**Pod density và allocatable.** Node có giới hạn số Pod hoặc tài nguyên khả dụng. Việc CPU còn trống không có nghĩa node còn chỗ cho thêm Pod.

**Node condition và taint do hệ thống đặt.** Node NotReady, memory pressure, disk pressure hoặc PID pressure có thể mang taint khiến scheduler tránh hoặc loại node tùy effect và toleration.

Vì vậy, không nên chỉ nhìn node affinity khi điều tra Pending. Cần đọc lý do FailedScheduling và trạng thái tài nguyên, volume, node.

## 8. Hệ quả của việc chọn hard constraint quá chặt

Hard constraint làm rõ yêu cầu, nhưng mỗi điều kiện bổ sung đều thu hẹp tập node hợp lệ. Khi nhiều điều kiện được kết hợp, tập hợp node hợp lệ là giao của tất cả các tập điều kiện.

Ví dụ:

- node phải thuộc zone-a;
- node phải có nhãn nodepool=gpu;
- Pod phải tránh node đang chạy một Pod khác cùng ứng dụng;
- node phải còn đủ 4 CPU và 16 GiB memory;
- volume phải gắn được ở topology tương ứng.

Nếu không có node nào đáp ứng đồng thời các điều kiện, Pod Pending là kết quả đúng theo cấu hình. Scheduler không thể tự bỏ qua yêu cầu cứng chỉ vì ứng dụng cần chạy.

Một số hệ quả cần cân nhắc:

- **Giảm khả năng tận dụng tài nguyên:** node còn trống nhưng không nằm trong tập hợp hợp lệ không thể nhận Pod.
- **Giảm khả năng tự phục hồi:** sau khi node lỗi, Pod thay thế có thể không tìm được node khác đáp ứng điều kiện.
- **Rollout bị chặn:** anti-affinity cứng hoặc maxSkew cứng có thể khiến replica mới không schedule được trong lúc replica cũ vẫn chiếm vị trí.
- **Autoscaler không giải quyết được mọi ràng buộc:** autoscaler chỉ có thể mở rộng node group phù hợp với yêu cầu và cấu hình của nó. Nếu không có node group nào đáp ứng nhãn, taint, tài nguyên hoặc topology cần thiết, tăng số node chung không nhất thiết giúp Pod schedule.

Trước khi dùng hard constraint, hãy hỏi liệu yêu cầu có thực sự bắt buộc trong mọi tình huống hay chỉ là mong muốn tối ưu. Nếu là mong muốn, soft preference thường cho cluster nhiều lựa chọn hơn.

## 9. Chọn loại ràng buộc theo mục tiêu

| Mục tiêu | Cách khai báo phù hợp | Lưu ý |
|---|---|---|
| Chỉ chạy trên Linux | nodeSelector hoặc required node affinity | Điều kiện bắt buộc |
| Chỉ chạy trên node có GPU | required node affinity hoặc yêu cầu extended resource GPU | Cần kiểm tra cả tài nguyên GPU còn khả dụng |
| Ưu tiên zone gần dependency | preferred node affinity | Scheduler có thể chọn zone khác nếu cần |
| Bắt buộc replica không cùng node | required pod anti-affinity với hostname topology | Có thể làm replica Pending khi thiếu node |
| Ưu tiên phân tán replica giữa node | preferred pod anti-affinity | Vẫn có thể co-locate khi cluster thiếu lựa chọn |
| Bắt buộc giới hạn chênh lệch replica giữa zone | topology spread với DoNotSchedule | Cần đủ topology domain và node hợp lệ |
| Ưu tiên cân bằng replica giữa zone | topology spread với ScheduleAnyway | Có thể schedule dù phân bố chưa đạt mục tiêu tối ưu |
| Cho phép workload chạy trên node chuyên dụng | toleration tương ứng với taint | Toleration không tự thu hút Pod đến node đó |
| Chỉ chạy trên node chuyên dụng | toleration kết hợp required node affinity/selector | Cần quản lý nhãn và taint nhất quán |

## 10. Chẩn đoán Pod Pending do scheduling

Khi Pod ở trạng thái Pending, hãy bắt đầu bằng lý do scheduler ghi nhận:

~~~bash
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
~~~

Trong phần Events, thông báo FailedScheduling thường cho biết một hoặc nhiều nguyên nhân như node không đáp ứng node affinity, taint chưa được tolerate, thiếu CPU/memory, không đủ hostPort hoặc volume không phù hợp.

Sau đó kiểm tra nhãn và taint của node:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,topology.kubernetes.io/zone,nodepool
kubectl describe node <node-name>
~~~

Đối chiếu chính xác key, operator và value trong selector/affinity với nhãn node. Kiểm tra cả việc node có taint tương ứng và Pod có toleration đúng key, value, operator, effect hay không.

Kiểm tra tài nguyên:

~~~bash
kubectl describe node <node-name>
kubectl get pods -A -o wide
~~~

Đọc Allocatable, requests đã được cấp phát và giới hạn số Pod. Không dùng mức CPU hiện đang tiêu thụ để thay thế phép tính dựa trên requests của scheduler.

Kiểm tra PVC và topology volume:

~~~bash
kubectl get pvc
kubectl describe pvc <claim-name>
kubectl get pv
~~~

Nếu có Pod affinity hoặc topology spread, kiểm tra selector có khớp đúng nhóm Pod hay không, topologyKey có tồn tại trên các node liên quan không và số domain hiện có. Nếu dùng hard anti-affinity, xác nhận còn node riêng cho replica mới.

Khi đã xác định nguyên nhân, sửa đúng lớp cấu hình:

- Nếu nhãn node sai, sửa quy trình gắn nhãn hoặc selector theo yêu cầu thực tế.
- Nếu hard constraint quá chặt, xem xét chuyển mong muốn thành preference khi nghiệp vụ cho phép.
- Nếu thiếu tài nguyên, điều chỉnh requests, phân bổ lại workload hoặc mở rộng đúng node pool.
- Nếu taint/toleration không khớp, xác định Pod có thực sự được phép chạy trên node đó không rồi cập nhật chính sách.
- Nếu volume bị giới hạn topology, chọn StorageClass và placement tương thích.

Không nên xóa hàng loạt affinity, toleration hoặc taint chỉ để làm Pod chạy được. Những trường đó có thể đang bảo vệ ranh giới tài nguyên, độ sẵn sàng hoặc yêu cầu cô lập.

## 11. Những nhầm lẫn thường gặp

**“preferred nghĩa là scheduler phải chọn node đó nếu node còn trống.”** Preferred chỉ đóng góp vào điểm xếp hạng. Node còn phải vượt qua các hard constraint và có thể thua điểm tổng thể trước node khác.

**“requiredDuringSchedulingIgnoredDuringExecution sẽ đuổi Pod nếu nhãn node đổi.”** Điều kiện này được xét khi scheduling. Phần IgnoredDuringExecution có nghĩa thay đổi nhãn sau đó không tự động khiến Pod bị evict.

**“Toleration làm Pod được đưa đến node có taint.”** Toleration chỉ cho phép Pod chịu được taint phù hợp. Cần node affinity hoặc nodeSelector nếu muốn yêu cầu hay ưu tiên node đó.

**“Pod anti-affinity luôn giúp tăng độ sẵn sàng.”** Hard anti-affinity có thể ngăn replica mới được schedule khi số node phù hợp không đủ. Cần cân bằng mục tiêu cô lập với khả năng phục hồi và mở rộng.

**“Còn CPU thực tế nghĩa là scheduler có thể đặt Pod.”** Scheduler xét requests, allocatable, giới hạn số Pod, volume và nhiều điều kiện khác. Mức sử dụng CPU tức thời thấp không đảm bảo node còn khả năng nhận Pod theo phép tính scheduling.

**“Autoscaler sẽ tạo node để thỏa mãn mọi yêu cầu.”** Autoscaler phụ thuộc node group và cấu hình có sẵn. Nó không thể tự tạo một loại node mới nếu hạ tầng chưa định nghĩa node group phù hợp.

## 12. Tự kiểm tra

1. Một Pod bắt buộc chạy trên Linux nhưng chỉ thích zone-a. Trường nào nên dùng cho mỗi yêu cầu? Điều gì xảy ra nếu zone-a hết tài nguyên?
2. Một Pod có toleration cho taint workload=batch:NoSchedule nhưng không có node affinity. Pod có chắc chắn được đặt trên node batch không? Giải thích.
3. Cluster có hai node phù hợp nhưng Deployment có ba replica và required pod anti-affinity theo hostname. Điều gì có thể xảy ra với replica thứ ba?
4. topologySpreadConstraints dùng DoNotSchedule khác ScheduleAnyway như thế nào khi cluster mất cân bằng giữa các zone?
5. Vì sao Pod có thể Pending dù node vẫn hiển thị CPU sử dụng thấp?
6. Một node đổi nhãn sau khi Pod đã chạy. requiredDuringSchedulingIgnoredDuringExecution có tự động evict Pod không?
7. Khi Events báo FailedScheduling vì volume topology, nên kiểm tra những đối tượng và thuộc tính nào?

Khi phân biệt được điều kiện bắt buộc với ưu tiên, người học có thể thiết kế placement rõ ràng, giữ các yêu cầu về hệ điều hành, tài nguyên và cô lập, đồng thời cho scheduler đủ linh hoạt để sử dụng cluster. Đây là nền tảng để xử lý Pod Pending, lập kế hoạch mở rộng và duy trì workload ổn định khi node hoặc topology thay đổi.
