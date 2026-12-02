# Phân định quyền sở hữu khi nhiều bộ điều khiển tác động cùng tài nguyên

Trong Kubernetes, một ứng dụng thường được quản lý bởi nhiều thành phần: Deployment controller tạo và điều chỉnh ReplicaSet, ReplicaSet controller duy trì Pod, Horizontal Pod Autoscaler (HPA) thay đổi số bản sao, còn công cụ GitOps có thể liên tục đồng bộ cấu hình từ kho Git. Các thành phần này có thể cùng đọc hoặc cập nhật những API object liên quan. Nếu không phân định rõ phần trạng thái mà mỗi thành phần chịu trách nhiệm, chúng có thể ghi đè thay đổi của nhau hoặc khiến workload liên tục dao động.

Để duy trì ứng dụng ổn định, cần hiểu ba khái niệm thường được gọi chung là quyền sở hữu: quan hệ sở hữu tài nguyên, quyền quản lý từng field và trách nhiệm đối soát trạng thái. Kubernetes cung cấp cơ chế hỗ trợ cho từng khía cạnh, nhưng thiết kế hệ thống vẫn phải xác định rõ thành phần nào là nguồn quyết định cho mỗi phần cấu hình.

## Vì sao nhiều bộ điều khiển có thể cùng tác động một tài nguyên?

Kubernetes được xây dựng từ nhiều controller chuyên trách. Mỗi controller quan sát một tập API object và điều chỉnh trạng thái trong phạm vi nhiệm vụ của mình. Một controller có thể tạo object mới; controller khác theo dõi object đó và quản lý vòng đời của nó. Một công cụ bên ngoài như hệ thống GitOps cũng có thể gửi yêu cầu cập nhật vào API server.

Ví dụ, một Deployment có thể chịu ảnh hưởng của các thành phần sau:

- Deployment controller quản lý các ReplicaSet tương ứng với phiên bản Pod template.
- ReplicaSet controller tạo hoặc xóa Pod để đáp ứng số bản sao được yêu cầu trong ReplicaSet.
- HPA quan sát metric rồi cập nhật số bản sao mong muốn của workload thông qua scale subresource.
- Công cụ GitOps đồng bộ manifest từ kho Git vào cluster.
- Mutating admission webhook có thể bổ sung nhãn, annotation, sidecar hoặc thiết lập mặc định khi object đi qua API server.

Việc nhiều thành phần cùng tham gia là bình thường. Vấn đề xuất hiện khi hai thành phần cùng cố gắng quyết định một giá trị, chẳng hạn HPA muốn tăng `spec.replicas` lên năm trong khi công cụ GitOps liên tục áp dụng manifest có `spec.replicas: 2`. Mỗi lần một bên ghi giá trị của mình, bên kia lại có thể đưa giá trị về mức cũ. Kết quả là số Pod thay đổi qua lại, gây lãng phí tài nguyên và làm tải ứng dụng thiếu ổn định.

## Phân biệt ba lớp quyền sở hữu

### Quyền sở hữu vòng đời của object

Trường `metadata.ownerReferences` biểu diễn quan hệ giữa một object phụ thuộc và object chủ của nó. Quan hệ này giúp Kubernetes xác định tài nguyên nào có liên quan về vòng đời, đặc biệt khi thực hiện garbage collection.

Ví dụ, Deployment thường tạo ReplicaSet; ReplicaSet tạo các Pod. Pod có thể tham chiếu ReplicaSet làm owner, còn ReplicaSet tham chiếu Deployment. Khi owner bị xóa theo chính sách cascading deletion, các dependent phù hợp cũng có thể được garbage collector xóa theo.

```yaml
metadata:
  name: web-7d9c8f
  ownerReferences:
    - apiVersion: apps/v1
      kind: ReplicaSet
      name: web-7d9c8f
      uid: "<replicaset-uid>"
      controller: true
```

`ownerReferences` trả lời câu hỏi “object này thuộc vòng đời của object nào?”. Nó không phải khóa độc quyền ngăn controller khác sửa field của dependent. Một Pod có owner là ReplicaSet vẫn có thể được admission webhook bổ sung cấu hình hoặc được thành phần khác quan sát và tác động theo nhiệm vụ của nó.

Trường `controller: true` đánh dấu owner reference đại diện cho controller quản lý dependent. Một object chỉ có tối đa một owner reference được đánh dấu là controller owner. Những owner reference khác, nếu có, vẫn có thể biểu diễn quan hệ phụ thuộc về vòng đời.

### Quyền quản lý field trong API object

Một object Kubernetes chứa nhiều field có mục đích khác nhau. Các thành phần có thể cùng quản lý một object nếu chúng làm việc trên những field riêng biệt. Ví dụ, HPA cần điều chỉnh số bản sao, trong khi công cụ triển khai quản lý image và Pod template.

Với Server-Side Apply (SSA), API server theo dõi thông tin quản lý field trong `metadata.managedFields`. Mỗi field manager đại diện cho một tác nhân áp dụng cấu hình. Thông tin này giúp API server phát hiện xung đột khi một manager muốn thay đổi field hiện do manager khác sở hữu.

Ví dụ, công cụ triển khai quản lý image của container:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
        - name: web
          image: registry.example.com/web:v2
```

Trong khi đó, HPA quản lý quy mô workload thông qua scale subresource. Hai tác nhân có thể phối hợp trên cùng Deployment mà không cần cùng tranh quyền trên một field, nếu manifest và chính sách đồng bộ được thiết kế phù hợp.

`managedFields` là dữ liệu theo dõi field manager và các field được quản lý qua những thao tác API. Nó không phải cơ chế phân quyền truy cập. Quyền một tác nhân được phép gọi API vẫn do authentication, authorization như RBAC và các cơ chế admission quyết định.

### Trách nhiệm đối soát trạng thái

Controller chịu trách nhiệm đối soát một phần trạng thái cần có đủ thông tin để xác định mục tiêu, quan sát thực tế và điều chỉnh độ lệch. Trách nhiệm này có thể bao gồm một object hoặc chỉ một tập field trong object đó.

API server không tự động chọn một controller duy nhất làm chủ mọi field. Nếu nhiều controller cùng liên tục ghi một field theo các mục tiêu khác nhau, hệ thống có thể dao động dù từng controller đều hoạt động đúng theo logic riêng. Vì vậy, ranh giới đối soát phải được thiết kế rõ trong manifest, API và cấu hình của các controller.

## Server-Side Apply và xung đột field manager

Server-Side Apply cho phép một tác nhân khai báo tập field mà nó muốn quản lý. Khi một field manager khác áp dụng giá trị khác cho field đã được quản lý, API server có thể trả về lỗi conflict. Đây là tín hiệu cho biết cần thống nhất quyền quản lý field đó.

Có thể xem thông tin field manager của Deployment bằng lệnh:

```bash
kubectl get deployment web -o yaml --show-managed-fields
```

Khi áp dụng manifest bằng SSA, nên đặt tên field manager có ý nghĩa để việc chẩn đoán dễ hiểu:

```bash
kubectl apply --server-side \
  --field-manager=platform-gitops \
  -f deployment.yaml
```

Nếu một field manager khác đã sở hữu field và giá trị mới xung đột, thao tác apply có thể bị từ chối. Người vận hành cần xác định tác nhân nào nên quản lý field đó, rồi điều chỉnh manifest hoặc cấu hình controller tương ứng.

Tùy chọn `--force-conflicts` cho phép tác nhân áp dụng giành quyền quản lý field đang xung đột. Đây là hành động thay đổi quyền sở hữu field, không phải cách sửa lỗi mặc định. Nếu sử dụng mà chưa hiểu tác nhân hiện tại, một lần đồng bộ tiếp theo có thể làm thay đổi bị đảo ngược hoặc khiến controller khác mất quyền quản lý dữ liệu của nó.

Không nên nhầm `managedFields` với một khóa ghi ở mức object. Các client dùng thao tác Update hoặc những kiểu patch khác vẫn có thể cập nhật object theo quy tắc API tương ứng. `resourceVersion` và cơ chế kiểm tra xung đột cập nhật giúp phát hiện một số trường hợp ghi đồng thời, còn SSA cung cấp thêm cơ chế ownership ở mức field.

## Ví dụ: HPA và GitOps cùng quản lý số bản sao

Giả sử manifest GitOps khai báo Deployment với hai bản sao:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
```

HPA quan sát tải và quyết định cần năm bản sao. Nó cập nhật số lượng mong muốn thông qua scale subresource của Deployment. Nếu GitOps tiếp tục áp dụng `replicas: 2`, số bản sao có thể bị kéo về hai; HPA lại tăng lên năm khi lần đánh giá tiếp theo diễn ra. Sự cạnh tranh này khiến trạng thái không ổn định.

Khi HPA là thành phần quyết định quy mô, cấu hình nguồn triển khai nên để HPA quản lý `spec.replicas`. Một cách phổ biến là bỏ field `replicas` khỏi manifest do GitOps đồng bộ và cấu hình công cụ GitOps bỏ qua field này khi so sánh hoặc áp dụng, tùy khả năng của công cụ. Manifest khi đó tập trung quản lý image, Pod template, nhãn và các cấu hình triển khai khác; HPA quản lý số bản sao.

Ví dụ manifest Deployment sau khi bỏ `replicas`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
```

HPA có thể được khai báo riêng với mục tiêu và giới hạn số bản sao:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Trong thiết kế này, GitOps vẫn quản lý định nghĩa Deployment và HPA từ Git, nhưng field quy mô được dành cho HPA điều chỉnh trong lúc chạy. Nguồn cấu hình phải thể hiện ranh giới đó để mỗi lần đồng bộ không vô tình hoàn tác quyết định autoscaling.

## Ví dụ: controller và mutating admission webhook

Một mutating admission webhook có thể bổ sung sidecar vào Pod khi Pod được tạo. Trong khi đó, một controller khác có thể tạo Pod từ template của workload. Nếu webhook và controller cùng sửa một phần cấu hình mà không có quy ước, kết quả có thể khó dự đoán qua các lần cập nhật.

Admission webhook chạy trong luồng xử lý yêu cầu API và thường thực hiện biến đổi tại thời điểm create hoặc update. Nó không tự trở thành một vòng lặp đối soát liên tục chỉ vì đã thay đổi object. Nếu cần duy trì cấu hình sidecar lâu dài, cần xác định rõ sidecar do webhook tiêm vào hay do workload template khai báo, và đảm bảo lần cập nhật tiếp theo không xóa hoặc nhân đôi sidecar.

Một quy ước dễ vận hành là để workload template quản lý container ứng dụng, còn webhook chỉ thêm phần mở rộng được quy định rõ. Các thay đổi của webhook nên có tính lặp lại an toàn để một yêu cầu được xử lý lại không tạo thêm nhiều bản sao sidecar hoặc lặp nhãn, annotation.

## Thiết kế ranh giới quyền sở hữu

Khi nhiều thành phần cùng tác động đến cluster, có thể áp dụng các nguyên tắc sau:

1. **Chọn một nguồn quyết định cho mỗi field quan trọng.** Xác định ai quản lý image, số bản sao, Pod template, nhãn và cấu hình mở rộng.
2. **Chia field theo trách nhiệm.** Cho phép nhiều tác nhân cùng quản lý một object nếu chúng làm việc trên những field riêng biệt và không ghi đè nhau.
3. **Dùng API phù hợp với vai trò.** Controller quản lý vòng đời dependent có thể dùng owner references; controller cập nhật trạng thái nên dùng status subresource; tác nhân áp dụng cấu hình khai báo có thể dùng Server-Side Apply.
4. **Không ghi lại toàn bộ object nếu chỉ cần đổi một phần.** Ưu tiên patch hoặc SSA với field manager rõ ràng để giảm nguy cơ xóa thay đổi do tác nhân khác quản lý.
5. **Thống nhất hành vi giữa GitOps và autoscaling.** Nếu HPA quản lý số bản sao, cấu hình đồng bộ phải tránh liên tục áp đặt một giá trị `replicas` cố định.
6. **Định nghĩa cách xử lý xung đột.** Khi SSA báo conflict, xác minh chủ sở hữu field và ý định thay đổi trước khi chuyển quyền bằng force.
7. **Theo dõi trạng thái sau mỗi thay đổi.** Quan sát `managedFields`, sự kiện, trạng thái rollout và số bản sao để nhận ra việc ghi đè hoặc dao động.

Với controller tự phát triển, nên giới hạn rõ field mà controller có quyền thay đổi. Controller nên đọc trạng thái mới nhất trước khi quyết định, chỉ cập nhật phần nó chịu trách nhiệm và xử lý lỗi xung đột bằng cách đọc lại rồi đối soát. Nếu controller cần lưu kết quả tính toán, nên cân nhắc dùng `status` subresource để tách dữ liệu quan sát khỏi cấu hình đầu vào trong `spec`.

## Bảng phân biệt cơ chế và mục đích

| Cơ chế | Phạm vi câu hỏi | Điều cơ chế này hỗ trợ |
|---|---|---|
| `ownerReferences` | Quan hệ vòng đời giữa các object | Xác định dependent và hỗ trợ garbage collection khi owner bị xóa. |
| `metadata.managedFields` và SSA | Quyền quản lý field | Theo dõi field manager và phát hiện xung đột khi nhiều manager muốn thay đổi cùng field. |
| RBAC | Quyền gọi API | Quyết định user, service account hoặc nhóm nào được phép thực hiện thao tác API. |
| `resourceVersion` | Đồng bộ cập nhật object | Giúp phát hiện một số cập nhật đồng thời dựa trên phiên bản object. |
| `spec` và `status` | Phân biệt đầu vào và kết quả quan sát | Tách trạng thái mong muốn khỏi trạng thái do hệ thống báo cáo. |

Các cơ chế trên bổ trợ nhau. `ownerReferences` không cấp quyền ghi field; `managedFields` không cấp quyền truy cập API; RBAC không quyết định controller nào là nguồn sự thật cho một field; còn `resourceVersion` không thay thế thiết kế ranh giới đối soát.

## Chẩn đoán khi tài nguyên liên tục bị thay đổi

Khi một field thay đổi qua lại hoặc cấu hình bị ghi đè, hãy xác định tác nhân nào đang cập nhật object trước khi sửa manifest. Có thể bắt đầu bằng các lệnh sau:

```bash
# Xem field manager được lưu trên Deployment
kubectl get deployment api -o yaml --show-managed-fields

# Xem trạng thái, điều kiện và sự kiện của Deployment
kubectl describe deployment api

# Kiểm tra HPA đang nhắm đến workload nào và số bản sao hiện tại
kubectl get hpa
kubectl describe hpa api

# Theo dõi số bản sao và Pod theo thời gian
kubectl get deployment api -w
kubectl get pods -l app=api -w

# Xem các sự kiện gần đây trong namespace
kubectl get events --sort-by=.metadata.creationTimestamp
```

Khi đọc kết quả, hãy chú ý:

- Nếu `spec.replicas` liên tục thay đổi, kiểm tra HPA, manifest GitOps và các thao tác scale thủ công.
- Nếu SSA trả về conflict, xem field manager đang sở hữu field và quyết định tác nhân nào nên tiếp tục quản lý nó.
- Nếu Pod hoặc ReplicaSet bị xóa theo owner, kiểm tra `ownerReferences` và chính sách garbage collection.
- Nếu sidecar hoặc annotation liên tục xuất hiện rồi biến mất, kiểm tra mutating webhook và công cụ đồng bộ cấu hình.
- Nếu cập nhật thất bại với lỗi phiên bản object, đọc lại trạng thái mới nhất và thử đối soát lại thay vì gửi lại một bản object cũ.

Không nên xóa `managedFields` hoặc dùng force để che lỗi ownership. Những thao tác đó có thể làm mất dấu vết cần thiết để chẩn đoán hoặc chuyển quyền quản lý ngoài dự định. Trước tiên hãy sửa ranh giới field trong manifest và cấu hình controller, sau đó quan sát một chu kỳ đối soát để xác nhận trạng thái ổn định.

## Ghi nhớ

Nhiều controller cùng tác động một API object là đặc điểm bình thường của Kubernetes. Hệ thống hoạt động ổn định khi mỗi thành phần có phạm vi trách nhiệm rõ ràng: owner references mô tả quan hệ vòng đời, Server-Side Apply và managedFields hỗ trợ quản lý field, còn controller thực hiện đối soát theo mục tiêu được giao. RBAC kiểm soát ai được gọi API và `resourceVersion` hỗ trợ phát hiện cập nhật đồng thời; mỗi cơ chế giải quyết một lớp vấn đề riêng.

Khi thiết kế workload, hãy xác định tác nhân quyết định cho từng field quan trọng. Đặc biệt, tránh để GitOps, HPA và thao tác thủ công cùng liên tục ghi `spec.replicas`. Khi phát hiện cấu hình dao động, hãy kiểm tra field manager, owner references, sự kiện và các controller liên quan để tìm đúng nơi cần điều chỉnh.
