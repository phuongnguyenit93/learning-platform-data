# Sử dụng nhãn và bộ chọn để liên kết các tài nguyên

## 1. Vì sao cần nhãn và bộ chọn?

Trong Kubernetes, một ứng dụng thường gồm nhiều tài nguyên: Deployment quản lý Pod, Service cung cấp điểm truy cập cho Pod, NetworkPolicy quy định luồng mạng, còn các chính sách scheduling xác định Pod có thể chạy trên node nào. Các tài nguyên này cần nhận diện đúng nhóm đối tượng mà chúng quản lý hoặc áp dụng.

Kubernetes dùng **nhãn** (*label*) để gắn metadata dạng cặp khóa–giá trị vào tài nguyên. **Bộ chọn** (*selector*) là điều kiện dùng để tìm những tài nguyên có nhãn phù hợp. Ví dụ, Pod của API có thể mang nhãn `app: orders-api`; Service có selector `app: orders-api` để chọn các Pod đó làm backend.

Nhờ cơ chế này, tài nguyên có thể liên kết với nhau theo thuộc tính thay vì phải tham chiếu trực tiếp từng Pod. Khi Pod được tạo lại với cùng nhãn, nó có thể tự động trở thành thành viên của nhóm được Service hoặc controller chọn. Khi Pod không còn thỏa điều kiện, nó được loại khỏi nhóm tương ứng sau khi các controller cập nhật trạng thái.

Trong module điều phối container, labels và selectors là cơ chế nền tảng để mô tả nhóm workload, liên kết tài nguyên và áp dụng chính sách trên cluster. Cơ chế này hỗ trợ tính linh hoạt của workload có vòng đời thay đổi liên tục.

## 2. Nhãn (label) là gì?

Label là metadata được lưu trong `metadata.labels` của một đối tượng Kubernetes. Mỗi label gồm một khóa và một giá trị, ví dụ:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/component: api
    environment: production
```

Một đối tượng có thể mang nhiều label. Mỗi khóa chỉ có một giá trị tại một thời điểm trên cùng đối tượng; nếu cần thể hiện nhiều chiều thông tin, hãy dùng nhiều khóa riêng. Ví dụ, `app.kubernetes.io/name` mô tả tên ứng dụng, `app.kubernetes.io/component` mô tả thành phần và `environment` mô tả môi trường triển khai.

Label được thiết kế cho việc nhận diện và lựa chọn đối tượng. Giá trị của chúng nên ngắn, ổn định và có ý nghĩa với các truy vấn hoặc chính sách vận hành. Không nên đưa mật khẩu, token, khóa bí mật hoặc dữ liệu nhạy cảm vào label vì metadata có thể được nhiều người dùng có quyền đọc tài nguyên quan sát.

### 2.1. Cấu trúc khóa và giá trị

Khóa label có thể có dạng `prefix/name` hoặc chỉ `name`:

- `prefix` là tên miền DNS tùy chọn, dùng để tránh trùng khóa giữa các tổ chức hoặc công cụ.
- `name` là phần tên khóa bắt buộc.
- Giá trị là chuỗi có độ dài tối đa 63 ký tự; giá trị rỗng cũng được phép.

Phần tên khóa có tối đa 63 ký tự, phải bắt đầu và kết thúc bằng chữ hoặc số, và có thể chứa chữ, số, dấu gạch ngang (`-`), gạch dưới (`_`) hoặc dấu chấm (`.`). Nếu có prefix, prefix phải là tên miền DNS hợp lệ và có độ dài tối đa 253 ký tự. Ví dụ `app.kubernetes.io/name` là khóa có prefix; `environment` là khóa không có prefix.

Các prefix `kubernetes.io/` và `k8s.io/` được dành cho các thành phần Kubernetes. Công cụ hoặc tổ chức tự định nghĩa label nên dùng prefix thuộc quyền kiểm soát của mình nếu cần chia sẻ quy ước rộng rãi. Với label nội bộ đơn giản, khóa không prefix cũng thường được dùng.

### 2.2. Quy ước label thường gặp

Kubernetes khuyến nghị một nhóm label phổ biến có prefix `app.kubernetes.io/` để mô tả ứng dụng theo cách nhất quán:

| Label | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `app.kubernetes.io/name` | Tên ứng dụng | `orders-api` |
| `app.kubernetes.io/instance` | Tên instance cụ thể của ứng dụng | `orders-prod` |
| `app.kubernetes.io/component` | Vai trò của thành phần | `api`, `worker`, `database` |
| `app.kubernetes.io/part-of` | Ứng dụng hoặc hệ thống lớn hơn mà thành phần thuộc về | `commerce` |
| `app.kubernetes.io/version` | Phiên bản ứng dụng | `1.4.0` |
| `app.kubernetes.io/managed-by` | Công cụ quản lý tài nguyên | `helm`, `argocd` |

Nhóm phát triển có thể bổ sung các khóa phù hợp với môi trường, nhóm sở hữu hoặc miền nghiệp vụ, chẳng hạn `environment: production`, `team: commerce` hay `tier: frontend`. Điều quan trọng là thống nhất tên khóa và ý nghĩa giá trị để các manifest, công cụ giám sát và quy trình vận hành sử dụng nhất quán.

### 2.3. Label khác annotation như thế nào?

Label và annotation đều nằm trong metadata, nhưng phục vụ mục đích khác nhau:

| Thuộc tính | Label | Annotation |
| --- | --- | --- |
| Mục đích | Nhận diện và chọn nhóm đối tượng | Lưu thông tin bổ sung cho công cụ hoặc người vận hành |
| Có thể dùng trong selector | Có | Không |
| Dữ liệu phù hợp | Môi trường, ứng dụng, component, phiên bản | Mô tả dài, URL tài liệu, checksum, thông tin build |
| Ví dụ | `environment: production` | `description: API xử lý đơn hàng` |

Không nên dùng annotation để thay thế label khi cần chọn Pod cho Service, Deployment hoặc NetworkPolicy. Ngược lại, không nên nhồi các đoạn mô tả dài vào label chỉ vì muốn chúng xuất hiện trong metadata.

## 3. Bộ chọn label hoạt động như thế nào?

Selector mô tả tập đối tượng cần tìm dựa trên nhãn. Kubernetes hỗ trợ hai cách biểu diễn thường gặp: điều kiện bằng nhau và điều kiện theo tập giá trị.

### 3.1. Bộ chọn dựa trên phép so sánh

Các toán tử thường dùng trong cú pháp selector:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `environment=production` | Khóa `environment` có giá trị `production` |
| `environment==production` | Tương đương phép so sánh bằng `=` |
| `environment!=production` | Giá trị khác `production`, kể cả đối tượng không có khóa này theo ngữ nghĩa selector |
| `tier` | Đối tượng có tồn tại khóa `tier`, bất kể giá trị |
| `!tier` | Đối tượng không có khóa `tier` |

Nhiều điều kiện phân tách bằng dấu phẩy được kết hợp theo phép AND. Ví dụ:

```text
app.kubernetes.io/name=orders-api,environment=production,tier=backend
```

Selector này chỉ chọn đối tượng đồng thời thỏa cả ba điều kiện. Nó không chọn đối tượng có tên ứng dụng đúng nhưng thuộc môi trường staging hoặc có tier khác.

### 3.2. Bộ chọn theo tập giá trị

Khi cần chấp nhận nhiều giá trị cho cùng một khóa, có thể dùng các toán tử `in` và `notin`:

```text
environment in (production,staging)
tier notin (frontend,worker)
```

Điều kiện `in` chọn đối tượng có giá trị của khóa nằm trong tập chỉ định. `notin` chọn đối tượng có giá trị nằm ngoài tập đó; theo ngữ nghĩa label selector, đối tượng không có khóa cũng thỏa điều kiện `notin`. Có thể kết hợp với kiểm tra tồn tại hoặc không tồn tại khóa.

Trong manifest Kubernetes, selector theo tập giá trị được khai báo bằng `matchExpressions`:

```yaml
selector:
  matchExpressions:
    - key: environment
      operator: In
      values:
        - production
        - staging
    - key: tier
      operator: NotIn
      values:
        - frontend
        - worker
```

Các toán tử trong `matchExpressions` gồm:

| Operator | Ý nghĩa | `values` |
| --- | --- | --- |
| `In` | Giá trị của khóa nằm trong danh sách | Bắt buộc có ít nhất một giá trị |
| `NotIn` | Giá trị của khóa nằm ngoài danh sách; cũng khớp khi khóa không tồn tại | Bắt buộc có ít nhất một giá trị |
| `Exists` | Đối tượng có khóa được chỉ định | Không được khai báo |
| `DoesNotExist` | Đối tượng không có khóa được chỉ định | Không được khai báo |

### 3.3. Kết hợp `matchLabels` và `matchExpressions`

Trong các tài nguyên dùng cấu trúc `LabelSelector`, `matchLabels` là cách khai báo các cặp khóa–giá trị phải khớp chính xác. `matchExpressions` bổ sung các điều kiện theo tập hoặc theo sự tồn tại. Tất cả các điều kiện trong cùng một selector được kết hợp bằng AND.

```yaml
selector:
  matchLabels:
    app.kubernetes.io/name: orders-api
  matchExpressions:
    - key: environment
      operator: In
      values:
        - production
        - staging
    - key: tier
      operator: Exists
```

Đối tượng được chọn phải có `app.kubernetes.io/name: orders-api`, có `environment` là `production` hoặc `staging`, đồng thời tồn tại khóa `tier`. Hai giá trị trong danh sách `In` là lựa chọn OR bên trong cùng điều kiện; điều kiện đó vẫn phải đồng thời thỏa các điều kiện còn lại.

Selector Kubernetes không phải biểu thức tìm kiếm tổng quát. Nó không hỗ trợ regex, wildcard hay phép OR tùy ý giữa nhiều nhóm điều kiện. Nếu cần nhiều nhánh OR phức tạp, có thể phải tách thành nhiều chính sách hoặc thiết kế lại nhãn.

## 4. Liên kết Deployment, ReplicaSet và Pod

Deployment dùng selector để xác định nhóm Pod thuộc workload mà nó quản lý. Trong API `apps/v1`, trường `spec.selector` là bắt buộc và phải khớp với các label trong `spec.template.metadata.labels`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/instance: orders-prod
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/instance: orders-prod
        app.kubernetes.io/component: api
        environment: production
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
```

Trong ví dụ, Deployment chọn Pod có hai label `name` và `instance` tương ứng. Pod template cung cấp hai label đó cùng các nhãn bổ sung. Khi ReplicaSet tạo Pod, các nhãn trong template được gắn vào Pod; ReplicaSet tiếp tục dùng selector của nó để theo dõi nhóm Pod thuộc ReplicaSet.

Một số quy tắc cần giữ:

- Mọi label xuất hiện trong `spec.selector.matchLabels` của Deployment phải có mặt và có cùng giá trị trong Pod template.
- Selector của Deployment trong `apps/v1` là bất biến sau khi tạo. Thay đổi selector của Deployment hiện hữu thường bị API server từ chối; cần lập kế hoạch chuyển đổi workload nếu muốn đổi cách nhận diện.
- Không nên để hai controller cùng loại có selector chồng lấn trên cùng nhóm Pod. Các controller có thể cùng nhận là mình quản lý một Pod và gây ra hành vi khó dự đoán.
- Nên chọn một tập nhãn ổn định để xác định danh tính workload. Có thể thêm nhãn mô tả phiên bản hoặc môi trường mà không đưa mọi nhãn biến động vào selector quản lý.

Ví dụ, nếu selector của Deployment chứa `app.kubernetes.io/version: 1.4.0`, khi đổi image sang `1.5.0` cũng cần thay selector. Điều đó xung đột với tính bất biến của selector. Thường nên dùng tên ứng dụng và instance làm khóa nhận diện ổn định; version có thể là label bổ sung trong Pod template.

## 5. Liên kết Service với các Pod backend

Pod có thể bị thay thế trong quá trình rollout, tự phục hồi hoặc scale. Vì vậy, client không nên lưu địa chỉ IP riêng của từng Pod. Service dùng selector để chọn các Pod backend và cung cấp điểm truy cập ổn định.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

`Service.spec.selector` là map các cặp khóa–giá trị, nên nó hỗ trợ so khớp chính xác tương tự `matchLabels`; trường này không nhận cấu trúc `matchExpressions` như Deployment hoặc NetworkPolicy. Service này chọn các Pod có đủ ba label được chỉ định. Khi Pod mới do Deployment tạo ra mang các label phù hợp và đủ điều kiện nhận traffic, controller EndpointSlice sẽ cập nhật danh sách endpoint cho Service. Khi Pod bị xóa hoặc không còn phù hợp, endpoint tương ứng được điều chỉnh.

Service và Pod phải ở cùng namespace để Service selector chọn Pod. Selector chỉ dựa trên label; nó không tự kiểm tra ứng dụng có thực sự xử lý đúng request hay không. Readiness probe và trạng thái endpoint giúp loại Pod chưa sẵn sàng khỏi luồng phục vụ thông thường, nhưng kiểm thử ứng dụng vẫn cần được thực hiện ở lớp phù hợp.

Service không khai báo `spec.selector` vẫn có thể được sử dụng, nhưng Kubernetes không tự động chọn Pod để tạo endpoint dựa trên label. Trường hợp này thường dùng khi endpoint được quản lý riêng, ví dụ trỏ tới dịch vụ bên ngoài cluster. Không nên dùng một selector rỗng với giả định nó luôn có nghĩa “không chọn Pod”; ý nghĩa của selector rỗng phụ thuộc vào loại tài nguyên và trường API cụ thể. Chẳng hạn, `podSelector: {}` của NetworkPolicy chọn tất cả Pod trong namespace của chính sách.

## 6. Dùng selector trong NetworkPolicy

NetworkPolicy dùng selector để xác định nhóm Pod chịu tác động của chính sách mạng. Trường `spec.podSelector` xác định Pod đích trong namespace của NetworkPolicy. Một selector rỗng trong trường này có nghĩa chính sách áp dụng cho tất cả Pod trong namespace đó.

Ví dụ sau chọn Pod API làm đối tượng áp dụng chính sách:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/component: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: api-gateway
      ports:
        - protocol: TCP
          port: 8080
```

NetworkPolicy này chọn Pod `orders-api` trong namespace `production`, sau đó cho phép ingress TCP cổng 8080 từ Pod có label `app.kubernetes.io/name: api-gateway` trong cùng namespace. Nếu muốn chọn Pod nguồn từ namespace khác, có thể dùng `namespaceSelector`. Khi `podSelector` và `namespaceSelector` cùng nằm trong một phần tử peer, cả hai điều kiện phải đồng thời thỏa mãn; các peer riêng biệt trong danh sách `from` tạo các nhánh được phép khác nhau.

NetworkPolicy chỉ có hiệu lực khi plugin mạng của cluster hỗ trợ thực thi NetworkPolicy. Việc viết đúng selector chưa đủ nếu CNI không triển khai chức năng này. Cũng cần kiểm tra chính sách ingress/egress hiện có vì nhiều NetworkPolicy có thể cùng áp dụng và quy tắc cho phép được cộng gộp theo mô hình của Kubernetes.

## 7. Chọn node bằng nhãn và affinity

Labels không chỉ dùng để nhóm Pod. Node cũng có thể mang nhãn mô tả vùng, loại phần cứng, nhóm tài nguyên hoặc mục đích sử dụng. Pod có thể dùng `nodeSelector` để yêu cầu chạy trên node có các cặp label cụ thể.

```yaml
spec:
  nodeSelector:
    kubernetes.io/arch: amd64
    workload-class: general
```

Điều kiện trong `nodeSelector` được kết hợp bằng AND: node phải có cả hai nhãn với đúng giá trị. Nếu không node nào phù hợp, Pod sẽ ở trạng thái `Pending` cho tới khi có node thỏa mãn hoặc cấu hình được điều chỉnh.

Khi cần điều kiện linh hoạt hơn, có thể dùng node affinity:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: workload-class
                operator: In
                values:
                  - general
                  - compute
              - key: kubernetes.io/arch
                operator: In
                values:
                  - amd64
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
```

`requiredDuringSchedulingIgnoredDuringExecution` đặt điều kiện bắt buộc để scheduler chọn node. `preferredDuringSchedulingIgnoredDuringExecution` là sở thích có trọng số; scheduler ưu tiên node phù hợp nhưng có thể chọn node khác nếu cần. Trong một `nodeSelectorTerm`, các biểu thức được kết hợp bằng AND; nhiều term trong `nodeSelectorTerms` được kết hợp bằng OR.

Nhãn node có thể ảnh hưởng đến việc workload được đặt ở đâu. Với nhãn liên quan đến bảo mật hoặc phần cứng chuyên dụng, cần quản lý quyền gắn nhãn node cẩn thận; người có quyền tự gắn nhãn có thể làm workload được phép chạy trên node mà chính sách dự định hạn chế.

## 8. Dùng selector để phân bố Pod theo topology

`topologySpreadConstraints` dùng label selector để xác định nhóm Pod cần được phân bố qua các miền topology, chẳng hạn zone hoặc hostname. Mục tiêu là tránh dồn mọi replica vào cùng một node hoặc một vùng khi cluster có nhiều miền khả dụng.

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app.kubernetes.io/name: orders-api
          app.kubernetes.io/instance: orders-prod
```

Selector trong `topologySpreadConstraints` xác định nhóm Pod được tính khi phân bố. Nếu selector không khớp Pod cần điều phối, scheduler sẽ tính độ lệch trên một nhóm khác với dự kiến. Khi thiết kế, cần bảo đảm các label trong selector nhất quán với Pod template và các replica thuộc cùng workload.

`maxSkew` giới hạn mức chênh lệch số Pod giữa các miền topology theo quy tắc của scheduler. `DoNotSchedule` khiến Pod không được lập lịch nếu việc đặt Pod sẽ vi phạm ràng buộc; `ScheduleAnyway` cho phép lập lịch và chỉ ưu tiên giảm độ lệch. Ràng buộc topology có thể tương tác với node affinity, taint/toleration và tài nguyên còn trống, nên cần đánh giá đồng thời các điều kiện scheduling.

## 9. Nhãn là metadata động: membership có thể thay đổi

Selector không lưu danh sách Pod cố định. Nó đánh giá nhãn của các đối tượng tại thời điểm controller xử lý. Do đó, việc thêm, sửa hoặc xóa label có thể làm một đối tượng gia nhập hoặc rời khỏi nhóm được chọn.

Ví dụ, Service chọn `environment: production`. Nếu một Pod đang mang nhãn đó bị đổi thành `environment: staging`, Pod không còn thỏa selector của Service. EndpointSlice controller sẽ cập nhật endpoint tương ứng. Ngược lại, một Pod mới được tạo với nhãn `production` có thể được đưa vào nhóm.

Điều này tạo ra sự linh hoạt, nhưng cũng khiến thay đổi label trở thành thay đổi hành vi vận hành. Trước khi đổi label trên Pod đang chạy, cần kiểm tra những selector nào đang phụ thuộc vào khóa đó: Deployment, Service, NetworkPolicy, PodDisruptionBudget hoặc topology spread constraint. Thay đổi một label có thể đồng thời tác động đến nhiều tài nguyên.

Với Pod do Deployment quản lý, sửa label trực tiếp trên Pod thường không phải cách bền vững vì controller có thể tạo Pod thay thế theo template. Nếu muốn thay đổi label của cả nhóm, hãy cập nhật Pod template trong manifest và để Deployment thực hiện rollout.

## 10. Thực hành quản lý và truy vấn label

Một số lệnh `kubectl` hữu ích khi kiểm tra nhãn và selector:

```bash
# Hiển thị Pod cùng toàn bộ label
kubectl get pods --show-labels

# Hiển thị một số label thành cột riêng
kubectl get pods -L app.kubernetes.io/name,environment,tier

# Chọn Pod có đúng ứng dụng và môi trường
kubectl get pods -l 'app.kubernetes.io/name=orders-api,environment=production'

# Chọn Pod thuộc một trong hai môi trường
kubectl get pods -l 'environment in (production,staging)'

# Chọn Pod có khóa tier
kubectl get pods -l 'tier'

# Thêm hoặc cập nhật label trên một Pod
kubectl label pod orders-api-abc environment=staging --overwrite

# Xóa một label
kubectl label pod orders-api-abc environment-
```

Khi truy vấn, hãy dùng `-n <namespace>` để giới hạn phạm vi namespace nếu cần. Có thể xem selector của Deployment và Service bằng:

```bash
kubectl get deployment orders-api -o yaml
kubectl get service orders-api -o yaml
```

Để kiểm tra backend của Service, có thể xem EndpointSlice:

```bash
kubectl get endpointslices -l kubernetes.io/service-name=orders-api
```

Nếu Service không có backend như dự kiến, kiểm tra lần lượt:

1. Service và Pod có nằm trong cùng namespace không?
2. Selector của Service có đúng chính tả và đúng giá trị không?
3. Pod template có gắn đủ label mà Service yêu cầu không?
4. Pod có đang tồn tại và có đủ điều kiện sẵn sàng nhận traffic không?
5. Có label nào bị thay đổi hoặc bị ghi đè trong quá trình triển khai không?

Nếu Deployment không quản lý đúng Pod, so sánh `spec.selector` với `spec.template.metadata.labels`, kiểm tra selector của ReplicaSet và xem sự kiện của Deployment. Với NetworkPolicy, xác định cả Pod đích, Pod nguồn, namespace selector và khả năng thực thi của CNI.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Deployment selector không khớp Pod template | Manifest bị từ chối hoặc workload không nhận diện đúng Pod | Dùng cùng tập khóa–giá trị trong selector và template; kiểm tra trước khi apply |
| Service selector thiếu hoặc sai label | Service không có endpoint phù hợp | Kiểm tra `kubectl get pods --show-labels` và EndpointSlice |
| Dùng label version thay cho định danh ổn định trong Deployment selector | Khó cập nhật phiên bản vì selector Deployment bất biến | Dùng tên ứng dụng/instance làm selector ổn định; version là label bổ sung |
| Hai controller có selector chồng lấn | Controller có thể tranh quyền quản lý cùng Pod | Thiết kế selector riêng biệt, có chủ đích và không chồng lấn |
| Selector quá rộng | Chọn nhầm Pod của ứng dụng hoặc môi trường khác | Kết hợp các label phân biệt như name, instance, component và environment |
| Đổi label trực tiếp trên Pod do controller quản lý | Membership thay đổi tạm thời; Pod thay thế quay lại label từ template | Sửa template của workload và triển khai qua controller |
| Dùng annotation để chọn backend | Service hoặc controller không thể dùng annotation làm selector | Dùng label cho thuộc tính cần lựa chọn |
| Đưa dữ liệu bí mật vào label | Thông tin có thể lộ qua metadata và truy vấn | Lưu dữ liệu nhạy cảm trong Secret hoặc hệ thống quản lý bí mật phù hợp |

Một selector tốt cần đủ hẹp để chọn đúng nhóm, đủ ổn định để không làm đứt liên kết khi rollout và dễ đọc để đội vận hành có thể kiểm tra. Không nên thêm mọi label vào selector một cách máy móc; chỉ đưa vào những thuộc tính thực sự định nghĩa membership của nhóm tài nguyên.

## 12. Câu hỏi tự kiểm tra

1. Label và annotation khác nhau ở điểm nào? Vì sao Service dùng label selector?
2. Nếu selector gồm `app=orders-api,environment=production`, một Pod có `app=orders-api` nhưng `environment=staging` có được chọn không?
3. `matchLabels` và `matchExpressions` khác nhau như thế nào?
4. Vì sao selector của Deployment phải khớp với label trong Pod template?
5. Khi một Pod được thay thế bằng Pod mới có cùng label, Service duy trì liên kết backend ra sao?
6. `nodeSelector` và node affinity được dùng để chọn đối tượng nào?
7. Tại sao thay đổi label của Pod có thể ảnh hưởng đồng thời tới Service và NetworkPolicy?
8. Khi Service không có endpoint, những thông tin nào cần kiểm tra trước tiên?

Labels và selectors giúp Kubernetes liên kết các tài nguyên bằng thuộc tính có thể quan sát và truy vấn. Khi thiết kế bộ nhãn ổn định, selector chính xác và ownership rõ ràng, workload có thể được tạo lại, mở rộng hoặc cập nhật mà các tài nguyên phụ thuộc vẫn nhận diện đúng nhóm đối tượng cần quản lý.
