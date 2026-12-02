# Phân bố hoặc đặt gần workload theo quan hệ affinity và anti-affinity

## Vì sao cần điều khiển vị trí workload?

Kubernetes scheduler thường tự chọn node phù hợp cho Pod dựa trên tài nguyên, ràng buộc và điểm đánh giá của từng node. Tuy nhiên, có những workload cần chạy trên nhóm node có phần cứng hoặc đặc tính riêng; một số ứng dụng cần đặt gần nhau để giảm độ trễ giao tiếp; các replica của dịch vụ quan trọng lại cần phân tán để tránh cùng phụ thuộc vào một node hoặc một vùng lỗi.

Kubernetes cung cấp các cơ chế **affinity** và **anti-affinity** để mô tả những quan hệ vị trí này. Affinity thể hiện mong muốn hoặc yêu cầu đặt Pod trên node có thuộc tính phù hợp, hoặc gần Pod khác thỏa điều kiện. Anti-affinity thể hiện mong muốn hoặc yêu cầu tránh một số node hay miền topology đang chứa Pod được chọn.

Trong module điều phối container, các cơ chế này bổ sung cho scheduling thông thường: scheduler vẫn phải kiểm tra CPU, bộ nhớ, taint, volume và những điều kiện khác; affinity chỉ thêm quy tắc về nơi workload được phép hoặc nên được đặt. Một Pod có thể có manifest hợp lệ nhưng vẫn ở `Pending` nếu các ràng buộc vị trí không thể thỏa mãn trong cluster hiện tại.

## Phân biệt ba loại quan hệ

Kubernetes có ba nhóm affinity chính trong Pod spec:

| Cơ chế | Đối tượng được so khớp | Mục tiêu |
|---|---|---|
| `nodeAffinity` | Label trên node | Chọn node theo đặc tính như loại phần cứng, node pool, vùng hoặc nhóm vận hành |
| `podAffinity` | Label của Pod đang tồn tại trong một miền topology | Đặt Pod mới cùng miền với các Pod được chọn, ví dụ cùng zone |
| `podAntiAffinity` | Label của Pod đang tồn tại trong một miền topology | Tránh đặt Pod mới cùng miền với các Pod được chọn, ví dụ tránh cùng hostname hoặc zone |

`nodeAffinity` trả lời câu hỏi “Pod nên chạy trên loại node nào?”. `podAffinity` và `podAntiAffinity` trả lời câu hỏi “Pod nên ở gần hay tránh xa nhóm Pod nào, xét theo miền topology nào?”.

## Điều kiện bắt buộc và ưu tiên mềm

Mỗi loại affinity có thể được khai báo theo hai cách:

- **Required** (`requiredDuringSchedulingIgnoredDuringExecution`): điều kiện bắt buộc khi scheduler chọn node. Nếu không có node nào thỏa điều kiện, Pod không được lập lịch và thường tiếp tục ở `Pending`.
- **Preferred** (`preferredDuringSchedulingIgnoredDuringExecution`): điều kiện ưu tiên. Scheduler cộng điểm cho các node đáp ứng quy tắc, nhưng vẫn có thể chọn node không đáp ứng nếu các node khác phù hợp hơn theo tổng điểm hoặc không có lựa chọn tốt hơn.

Với preferred rule, trường `weight` có giá trị từ 1 đến 100 để thể hiện mức độ ưu tiên tương đối của quy tắc. Điểm này được kết hợp với các tiêu chí chấm điểm khác của scheduler; nó không phải xác suất và không bảo đảm workload luôn được đặt đúng vị trí ưu tiên.

Tên `IgnoredDuringExecution` thể hiện một điểm quan trọng: các điều kiện này được xét trong lúc scheduling. Nếu nhãn node hoặc nhãn Pod thay đổi sau khi Pod đã được gán node, Kubernetes không tự động di chuyển Pod đang chạy chỉ vì điều kiện affinity ban đầu không còn đúng. Muốn thay đổi vị trí, cần một hành động điều phối khác, chẳng hạn tạo Pod mới thông qua rollout hoặc thay đổi workload có kiểm soát.

## Chọn node bằng node affinity

Node affinity sử dụng label gắn trên node. Nhãn có thể mô tả loại máy, vùng địa lý, kiến trúc CPU, GPU, loại ổ đĩa hoặc nhóm node được dành cho một workload. Nhóm hạ tầng chịu trách nhiệm gắn và duy trì nhãn chính xác.

Ví dụ, một node được gắn nhãn node pool và vùng:

```bash
kubectl label node worker-a node-pool=general
kubectl label node worker-a topology.kubernetes.io/zone=zone-a
```

Pod có thể yêu cầu chạy trên node thuộc pool `general` và ưu tiên zone `zone-a`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node-pool
                operator: In
                values:
                  - general
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 70
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
  containers:
    - name: worker
      image: registry.example.com/report-worker:1.3.0
```

Trong ví dụ này, node không có `node-pool=general` sẽ bị loại khỏi tập node đủ điều kiện. Trong số các node phù hợp, scheduler ưu tiên node có nhãn zone `zone-a`, nhưng có thể chọn zone khác nếu tổng đánh giá cho thấy đó là lựa chọn tốt hơn.

### Các toán tử label thường dùng

Trong `matchExpressions`, node affinity hỗ trợ các toán tử như:

| Toán tử | Ý nghĩa |
|---|---|
| `In` | Giá trị label phải nằm trong danh sách `values` |
| `NotIn` | Giá trị label không nằm trong danh sách `values` |
| `Exists` | Label phải tồn tại; không cần `values` |
| `DoesNotExist` | Label không được tồn tại; không cần `values` |
| `Gt` | Giá trị label dạng số phải lớn hơn giá trị so sánh |
| `Lt` | Giá trị label dạng số phải nhỏ hơn giá trị so sánh |

Trong một `NodeSelectorTerm`, các biểu thức được kết hợp theo logic AND: node phải thỏa tất cả biểu thức trong term đó. Nhiều `nodeSelectorTerms` được kết hợp theo logic OR: node chỉ cần thỏa ít nhất một term. Quy tắc này giúp biểu diễn nhiều nhóm node thay thế nhau.

Ví dụ, có thể cho phép workload chạy trên node thuộc pool `general` hoặc pool `compute`:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: node-pool
          operator: In
          values: [general]
    - matchExpressions:
        - key: node-pool
          operator: In
          values: [compute]
```

`nodeSelector` là cách đơn giản hơn khi chỉ cần khớp chính xác một tập nhãn key-value. Có thể dùng đồng thời `nodeSelector` và `nodeAffinity`; khi đó node phải thỏa cả hai. Node affinity phù hợp khi cần toán tử, nhiều lựa chọn hoặc preferred rules linh hoạt hơn.

## Đặt Pod gần Pod khác bằng pod affinity

Pod affinity chọn vị trí dựa trên những Pod đang tồn tại có nhãn phù hợp. Trường `labelSelector` xác định Pod đích; `topologyKey` chỉ ra nhãn trên node dùng để chia cluster thành các miền topology. Nếu dùng `topology.kubernetes.io/zone`, các Pod phù hợp được xem là gần nhau khi nằm trong cùng zone. Nếu dùng `kubernetes.io/hostname`, chúng được xem là gần nhau khi nằm trên cùng node.

Ví dụ, một workload xử lý cache cần được đặt trong cùng zone với Pod cache để giảm độ trễ truy cập:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache-client
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cache-client
  template:
    metadata:
      labels:
        app: cache-client
    spec:
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: cache
              topologyKey: topology.kubernetes.io/zone
      containers:
        - name: client
          image: registry.example.com/cache-client:2.1.0
```

Scheduler chỉ có thể đặt Pod mới vào một zone có Pod mang nhãn `app=cache` thỏa selector. Nếu không có Pod đích nào trong các miền topology hiện tại, hoặc không node nào trong miền đó còn đủ điều kiện khác, Pod có thể không được lập lịch.

Pod affinity thường hữu ích khi các workload cần trao đổi dữ liệu với nhau qua mạng và việc cùng zone giúp giảm độ trễ hoặc chi phí truyền dữ liệu. Tuy nhiên, đặt quá nhiều thành phần trên cùng node hoặc cùng zone có thể làm tăng cạnh tranh tài nguyên và tạo ra điểm lỗi chung. Cần chọn topology phù hợp với mục tiêu thực tế: cùng node, cùng rack, cùng zone hay cùng region.

Theo mặc định, selector của Pod affinity xét Pod trong cùng namespace với Pod đang được lập lịch. Có thể mở rộng phạm vi bằng `namespaces` hoặc `namespaceSelector` khi cần so khớp Pod ở namespace khác; khi đó cần kiểm tra rõ phạm vi và quyền quản trị nhãn namespace để tránh ghép workload ngoài dự kiến.

## Tránh đặt Pod gần nhau bằng pod anti-affinity

Pod anti-affinity dùng selector và topologyKey tương tự Pod affinity, nhưng thể hiện vùng cần tránh. Cơ chế này thường được dùng để phân tán replica của một dịch vụ qua nhiều node hoặc zone, giảm nguy cơ một sự cố đơn lẻ làm gián đoạn toàn bộ replica.

Ví dụ sau yêu cầu các Pod của Deployment `api` không nằm cùng hostname:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: api
          image: registry.example.com/api:3.2.0
          ports:
            - name: http
              containerPort: 8080
```

Với quy tắc bắt buộc này, mỗi node chỉ có thể nhận tối đa một Pod khớp selector `app=api` trong miền hostname tương ứng. Nếu cluster chỉ có hai node đủ điều kiện mà Deployment cần ba replica, replica còn lại sẽ không được lập lịch. Đây là hành vi đúng với yêu cầu đã khai báo: scheduler không được phá vỡ ràng buộc cứng chỉ để đủ số replica.

Nếu ưu tiên phân tán nhưng vẫn muốn tận dụng node khi cluster thiếu chỗ, dùng preferred anti-affinity:

```yaml
podAntiAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: api
        topologyKey: kubernetes.io/hostname
```

Scheduler sẽ ưu tiên node không chứa Pod `app=api`, nhưng vẫn có thể đặt thêm replica trên node đã có Pod phù hợp nếu cần cân bằng với các điều kiện scheduling khác. Đây thường là lựa chọn linh hoạt hơn khi cluster có quy mô thay đổi hoặc có nhiều workload cạnh tranh tài nguyên.

## Hiểu đúng topologyKey

`topologyKey` là tên label trên node xác định ranh giới của một miền topology. Các node có cùng giá trị của label đó thuộc cùng miền đối với phép so khớp Pod affinity hoặc anti-affinity.

| topologyKey | Phạm vi quan hệ | Tình huống điển hình |
|---|---|---|
| `kubernetes.io/hostname` | Một node | Tránh đặt hai replica trên cùng máy hoặc ưu tiên cùng node |
| `topology.kubernetes.io/zone` | Một zone | Phân tán hoặc đặt gần workload trong cùng vùng sẵn sàng |
| `topology.kubernetes.io/region` | Một region | Điều khiển vị trí theo vùng địa lý lớn |
| Label rack do tổ chức định nghĩa | Một rack | Hạn chế ảnh hưởng khi rack hoặc nguồn điện gặp sự cố |

Các node cần có label topology tương ứng và giá trị phải phản ánh đúng hạ tầng. Nếu label thiếu hoặc không nhất quán, scheduler có thể không đánh giá được miền topology như mong đợi. Nhóm vận hành nên chuẩn hóa label node, cập nhật khi thêm node và kiểm tra chúng trong quy trình quản lý hạ tầng.

## Kết hợp node affinity với Pod affinity và anti-affinity

Một Pod có thể dùng đồng thời nhiều loại affinity. Ví dụ, một dịch vụ có thể yêu cầu chạy trên node thuộc pool `compute`, ưu tiên cùng zone với cache, đồng thời tránh cùng hostname với replica của chính nó. Mọi điều kiện required phải có thể thỏa cùng lúc; preferred rules chỉ ảnh hưởng điểm ưu tiên.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: node-pool
                    operator: In
                    values: [compute]
        podAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 60
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: pricing-cache
                topologyKey: topology.kubernetes.io/zone
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: checkout
                topologyKey: kubernetes.io/hostname
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.6.0
```

Trong ví dụ này, node pool `compute` là điều kiện bắt buộc. Scheduler ưu tiên zone có `pricing-cache` và hostname chưa có Pod `checkout`, nhưng hai mong muốn này có thể không đồng thời đạt tối đa nếu tài nguyên hoặc topology của cluster hạn chế. Khi đó scheduler chọn vị trí theo tổng điểm và các ràng buộc còn lại.

Không nên thêm quá nhiều điều kiện required chỉ vì muốn mô tả mọi sở thích vận hành. Một workload bị giới hạn bởi nhiều ràng buộc cứng có thể không được lập lịch khi node mất, zone bảo trì hoặc cluster mở rộng không đúng nhãn. Hãy phân biệt rõ yêu cầu bắt buộc về chức năng với mong muốn tối ưu hiệu năng.

## Khi nào dùng topology spread constraints?

Pod anti-affinity thường phù hợp khi cần thể hiện quan hệ tránh một nhóm Pod trong một topology domain. Tuy nhiên, nếu mục tiêu là phân bố replica tương đối đồng đều qua các node hoặc zone, `topologySpreadConstraints` thường diễn đạt ý định trực tiếp hơn.

Ví dụ sau yêu cầu phân bố Pod `web` cân bằng giữa các zone:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: registry.example.com/web:4.0.0
```

`maxSkew: 1` giới hạn mức chênh lệch số Pod giữa các miền topology đủ điều kiện theo cách tính của scheduler. `DoNotSchedule` biến giới hạn này thành ràng buộc cứng; nếu không thể duy trì độ lệch cho phép, Pod mới sẽ không được lập lịch. Nếu chọn `ScheduleAnyway`, scheduler vẫn có thể đặt Pod và chỉ ưu tiên miền giúp giảm độ lệch.

Topology spread constraints và pod anti-affinity có mục đích gần nhau nhưng cách diễn đạt khác nhau. Anti-affinity thường nói “không đặt chung miền với Pod có nhãn này”; topology spread nói “giữ số lượng Pod phân bố tương đối cân bằng giữa các miền”. Khi cần phân bố nhiều replica trên nhiều zone hoặc node, topology spread thường dễ kiểm soát hơn. Hai cơ chế có thể kết hợp, nhưng phải kiểm tra để không tạo ra các ràng buộc cứng mâu thuẫn.

## Phân biệt affinity với taints và tolerations

Affinity và anti-affinity là quy tắc chọn vị trí dựa trên label của node hoặc Pod. Taints và tolerations giải quyết một câu hỏi khác: node có từ chối Pod theo mặc định hay không, và Pod có được phép chạy trên node mang taint đó không.

Ví dụ, node GPU có thể được gắn taint để tránh workload thông thường:

```bash
kubectl taint nodes gpu-a dedicated=gpu:NoSchedule
```

Pod cần GPU phải có toleration tương ứng để được phép vào node đó. Tuy nhiên, toleration chỉ cho phép Pod chịu được taint; nó không tự động thu hút Pod đến node GPU. Nếu muốn Pod chỉ chạy trên nhóm node GPU, cần kết hợp toleration với node affinity hoặc nodeSelector dựa trên label thích hợp.

| Cơ chế | Vai trò |
|---|---|
| Node affinity | Chọn hoặc ưu tiên node có label phù hợp |
| Pod affinity | Chọn hoặc ưu tiên miền topology có Pod phù hợp |
| Pod anti-affinity | Tránh hoặc ưu tiên tránh miền topology có Pod phù hợp |
| Taint | Đánh dấu node để đẩy lùi Pod không có toleration |
| Toleration | Cho phép Pod được lập lịch lên node mang taint tương ứng; không bảo đảm Pod sẽ được chọn vào node đó |

Kết hợp đúng các cơ chế này giúp tách biệt yêu cầu vị trí, khả năng chấp nhận workload và mục tiêu phân tán.

## Theo dõi và chẩn đoán Pod không được lập lịch

Khi Pod ở `Pending`, hãy kiểm tra events trước khi sửa affinity. Các lệnh sau giúp quan sát node, nhãn và lý do scheduler từ chối vị trí:

```bash
# Xem Pod và node đã được gán hay chưa
kubectl get pods -n production -o wide

# Xem sự kiện và thông báo scheduling của Pod
kubectl describe pod checkout-7c8f5d9b6d-abcde -n production

# Xem nhãn node để kiểm tra nodeAffinity và topologyKey
kubectl get nodes --show-labels

# Kiểm tra nhãn topology cụ thể
kubectl get nodes -L node-pool,kubernetes.io/hostname,topology.kubernetes.io/zone

# Xem Pod đang tồn tại và label được dùng trong affinity
kubectl get pods -A --show-labels
```

Các thông báo như `0/5 nodes are available` có thể đi kèm nhiều lý do: node không khớp node affinity, Pod affinity/anti-affinity không thỏa, thiếu CPU/bộ nhớ, node bị taint, volume không tương thích hoặc node không sẵn sàng. Một Pod có thể đồng thời vi phạm nhiều điều kiện; cần đọc toàn bộ events và kiểm tra từng nhóm ràng buộc.

Quy trình kiểm tra có thể đi theo thứ tự:

1. Xác nhận Pod đang Pending vì chưa được scheduler gán node hay vì lý do chuẩn bị khác.
2. Kiểm tra label selector của workload và label thực tế trên node/Pod đích.
3. Xác minh `topologyKey` tồn tại trên các node và phân miền topology đúng như dự kiến.
4. Đánh giá điều kiện required có thể thỏa đồng thời với requests, taints, volume và các giới hạn khác không.
5. Xem các preferred rule có đang tạo kỳ vọng quá cao hay chỉ là ưu tiên mềm.
6. Nếu cần, nới lỏng điều kiện hoặc bổ sung node/label theo thay đổi hạ tầng đã được kiểm soát; sau đó quan sát lại scheduling events.

## Những giới hạn và lưu ý khi thiết kế

- **Required affinity có thể làm workload không thể lập lịch:** nếu số node hoặc topology domain ít hơn số replica cần tách biệt, một số Pod sẽ Pending. Cần tính cả tình huống mất node hoặc bảo trì.
- **Preferred không phải cam kết:** scheduler có thể chọn vị trí không thỏa sở thích nếu tổng điểm hoặc các ràng buộc khác dẫn đến lựa chọn đó.
- **Label là một phần của hợp đồng vận hành:** node label và Pod label cần nhất quán, có quy trình thay đổi và không được gắn tùy tiện.
- **Affinity không di chuyển Pod đang chạy:** hậu tố `IgnoredDuringExecution` có nghĩa thay đổi label sau khi lập lịch không khiến kubelet tự dời Pod.
- **Pod affinity có thể tăng chi phí scheduling:** việc so khớp Pod và topology cần đánh giá thêm dữ liệu cluster, đặc biệt khi có nhiều Pod và quy tắc liên Pod phức tạp.
- **Tránh tạo điểm lỗi chung:** đặt các thành phần phụ thuộc cùng node có thể giảm độ trễ nhưng cũng khiến một node lỗi ảnh hưởng đồng thời nhiều thành phần.
- **Không dùng affinity thay cho bảo mật:** affinity không kiểm soát quyền API, truy cập mạng, quyền file hoặc khả năng đọc Secret. Cần RBAC, NetworkPolicy và các cơ chế bảo mật phù hợp.
- **Kiểm tra tương tác với autoscaling:** nếu Pod Pending do required affinity nhưng không có node pool phù hợp hoặc autoscaler không thể mở rộng nhóm node tương ứng, tăng replica không giải quyết được vấn đề.

## Chọn quy tắc theo mục tiêu workload

Khi thiết kế vị trí cho workload, trước hết xác định điều gì là bắt buộc: phần cứng, vùng dữ liệu, node pool hay ranh giới lỗi. Dùng node affinity để chọn node theo thuộc tính hạ tầng; dùng pod affinity khi có lý do rõ ràng để đặt workload trong cùng miền với một nhóm Pod; dùng pod anti-affinity khi cần tránh tập trung các replica; dùng topology spread constraints khi mục tiêu là phân bố tương đối đều.

Với dịch vụ cần tính sẵn sàng cao, preferred pod anti-affinity theo hostname hoặc topology spread theo zone thường giữ được tính linh hoạt khi cluster thay đổi. Chỉ dùng required anti-affinity khi việc tách biệt là yêu cầu cứng và cluster có đủ node/topology để đáp ứng cả trong kịch bản suy giảm. Với ứng dụng nhạy độ trễ, pod affinity có thể giúp đặt các thành phần gần nhau, nhưng cần cân nhắc tác động của việc cùng chia sẻ tài nguyên và cùng chịu một sự cố hạ tầng.

Affinity và anti-affinity giúp scheduler hiểu mối quan hệ vị trí mà ứng dụng cần. Khi kết hợp chúng với requests/limits, taints/tolerations, topology spread, volume topology và autoscaling, người vận hành có thể kiểm soát việc phân bố workload có chủ đích mà vẫn duy trì khả năng lập lịch và phục hồi của cluster.
