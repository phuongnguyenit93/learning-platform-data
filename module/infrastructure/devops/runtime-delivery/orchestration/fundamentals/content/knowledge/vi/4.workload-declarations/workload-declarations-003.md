# Phân biệt ứng dụng không trạng thái, có trạng thái và tác vụ theo nút

Khi khai báo workload trên Kubernetes, người vận hành cần chọn loại tài nguyên phản ánh đúng cách ứng dụng được chạy và duy trì. Một dịch vụ web có các bản sao có thể thay thế cho nhau thường phù hợp với `Deployment`. Một cơ sở dữ liệu cần định danh và volume ổn định thường phù hợp với `StatefulSet`. Một agent cần chạy trên từng node phù hợp thường được quản lý bằng `DaemonSet`.

Ba loại workload này đều mô tả trạng thái mong muốn để controller liên tục đối chiếu với trạng thái thực tế. Khác biệt nằm ở cách xác định số Pod, danh tính của Pod, cách gắn lưu trữ và phạm vi node cần chạy. Chọn đúng loại workload giúp scheduling, discovery, storage và cập nhật vòng đời hoạt động theo đúng đặc tính của ứng dụng.

## 1. Ba kiểu workload và bài toán chúng giải quyết

| Kiểu workload | Tài nguyên Kubernetes tiêu biểu | Cách xác định Pod | Đặc điểm cần quan tâm |
| --- | --- | --- | --- |
| Ứng dụng không trạng thái (stateless) | `Deployment` | Số bản sao do `spec.replicas` khai báo | Các Pod có thể thay thế cho nhau; cập nhật và mở rộng theo số bản sao |
| Ứng dụng có trạng thái (stateful) | `StatefulSet` | Số bản sao có định danh ổn định theo thứ tự | Danh tính mạng và volume ổn định gắn với từng Pod |
| Workload theo nút (node-scoped) | `DaemonSet` | Một Pod trên mỗi node phù hợp với điều kiện chọn | Số Pod thay đổi theo tập node đủ điều kiện; thường phục vụ hoặc bổ trợ cho node |

Không nên chỉ nhìn tên ứng dụng để chọn loại workload. Một ứng dụng web có thể lưu phiên trong bộ nhớ của từng Pod và khi đó hành vi không còn hoàn toàn stateless. Ngược lại, một ứng dụng có trạng thái vẫn có thể chạy bằng `Deployment` nếu kiến trúc và cơ chế lưu trữ của nó không cần danh tính Pod ổn định. Hãy dựa vào yêu cầu về dữ liệu, định danh, vị trí chạy và vòng đời.

## 2. Ứng dụng không trạng thái và Deployment

Một workload **stateless** xử lý yêu cầu mà không cần giữ trạng thái nghiệp vụ duy nhất trong bộ nhớ hoặc filesystem cục bộ của một Pod giữa các lần xử lý. Trạng thái cần lưu lâu dài thường được đặt ở dịch vụ bên ngoài như cơ sở dữ liệu, object storage, cache dùng chung hoặc một hệ thống lưu trữ chuyên biệt.

Ví dụ thường gặp gồm web frontend, API stateless, gateway, dịch vụ xử lý yêu cầu độc lập và các worker có thể nhận việc từ hàng đợi dùng chung.

### Vì sao Deployment phù hợp?

`Deployment` quản lý một tập Pod thông qua `ReplicaSet`. Người vận hành khai báo số bản sao mong muốn; ReplicaSet controller tạo hoặc xóa Pod để đưa số lượng về mục tiêu. Các Pod không có danh tính ổn định: khi một Pod bị thay thế, Pod mới có tên và UID khác, và có thể được scheduler đặt trên node khác.

Đặc điểm này hữu ích khi các bản sao có thể thay thế cho nhau:

- **Mở rộng:** tăng `spec.replicas` để có thêm Pod xử lý tải; giảm số bản sao để thu hồi tài nguyên.
- **Tự phục hồi:** khi Pod bị xóa hoặc không còn tồn tại, ReplicaSet tạo Pod thay thế.
- **Rollout:** khi Pod template thay đổi, Deployment tạo ReplicaSet mới và điều chỉnh dần số Pod giữa phiên bản cũ và mới theo chiến lược cập nhật.
- **Discovery:** Service chọn các Pod theo label và cung cấp điểm truy cập ổn định, trong khi Pod IP có thể thay đổi.
- **Autoscaling:** Horizontal Pod Autoscaler (HPA) có thể điều chỉnh số bản sao dựa trên metric và chính sách đã cấu hình.

### Ví dụ Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-api
  template:
    metadata:
      labels:
        app: web-api
    spec:
      containers:
        - name: api
          image: example.com/team/web-api:1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Đây là manifest minh họa; thay image và endpoint probe bằng giá trị của ứng dụng thực tế. `replicas: 3` yêu cầu controller duy trì ba Pod. Scheduler chọn node cho từng Pod mới dựa trên resource requests, affinity, taints/tolerations và các ràng buộc khác. Kubelet trên node được chọn thực thi container.

Nếu Pod `web-api` bị xóa, Pod thay thế không kế thừa bộ nhớ hoặc filesystem ghi tạm của Pod cũ. Vì vậy, ứng dụng phải có khả năng khởi động trên bất kỳ node phù hợp nào và lấy dữ liệu cần thiết từ dịch vụ bên ngoài. Service có thể tiếp tục cung cấp cùng tên DNS dù các Pod phía sau được tạo lại.

### Những điều cần kiểm tra với workload stateless

- Yêu cầu xử lý một request có thể được đáp ứng bởi bất kỳ bản sao nào hay không?
- Session, file upload và dữ liệu nghiệp vụ có được lưu ở nơi bền vững hoặc chia sẻ phù hợp không?
- Ứng dụng có xử lý request retry mà không tạo tác dụng phụ trùng lặp không?
- Readiness probe có phản ánh khả năng nhận lưu lượng, và shutdown có xử lý yêu cầu đang chạy trước khi Pod kết thúc không?
- Nếu dùng PVC, nhiều bản sao có thể mount và ghi theo access mode cũng như ngữ nghĩa của storage backend hay không?

Stateless không có nghĩa là ứng dụng không dùng dữ liệu hoặc không được phép dùng volume. Nó mô tả cách ứng dụng quản lý trạng thái và danh tính khi Pod bị thay thế. Một Deployment vẫn có thể gắn volume; cần xác định rõ dữ liệu có thể chia sẻ giữa các bản sao hay không và ai chịu trách nhiệm đồng bộ dữ liệu.

## 3. Ứng dụng có trạng thái và StatefulSet

Workload **stateful** cần giữ mối liên hệ ổn định giữa một bản sao ứng dụng với danh tính, dữ liệu hoặc vai trò của nó. Ví dụ gồm thành viên của cụm cơ sở dữ liệu, hệ thống lưu trữ phân tán, message broker và một số hệ thống cần thứ tự hoặc định danh cố định.

Một Pod stateful thường cần hai loại ổn định:

1. **Danh tính ổn định:** Pod có tên theo ordinal, chẳng hạn `db-0`, `db-1`, `db-2`. Khi Pod được tạo lại, tên và ordinal có thể được giữ nguyên dù UID và tiến trình mới khác với Pod cũ.
2. **Lưu trữ ổn định:** mỗi Pod có thể nhận một PersistentVolumeClaim riêng thông qua `volumeClaimTemplates`. Khi Pod được thay thế, claim tương ứng có thể được dùng lại theo chính sách lưu trữ và vòng đời đã cấu hình.

### StatefulSet quản lý điều gì?

`StatefulSet` quản lý các Pod có định danh ổn định theo thứ tự. Mỗi Pod được gắn với ordinal; StatefulSet có thể tạo, xóa và cập nhật các Pod theo chính sách quản lý thứ tự. Các đặc điểm thường dùng gồm:

- **Tên Pod có quy luật:** `db-0`, `db-1`, ... giúp thành viên trong cụm nhận biết nhau.
- **Network identity ổn định:** thường kết hợp với một headless Service để công bố DNS riêng cho từng Pod.
- **PVC riêng theo Pod:** `volumeClaimTemplates` tạo claim tương ứng với ordinal, giúp dữ liệu không bị gắn nhầm giữa các bản sao.
- **Quản lý thứ tự:** chính sách mặc định tạo hoặc xóa Pod theo thứ tự; có thể điều chỉnh hành vi khi workload cần khởi chạy song song.
- **Cập nhật có kiểm soát:** chiến lược rollout của StatefulSet cần được cân nhắc theo khả năng tương thích phiên bản và cơ chế replication của ứng dụng.

StatefulSet cung cấp cơ chế định danh và gắn lưu trữ. Nó không tự thực hiện replication dữ liệu, bầu leader, giải quyết xung đột ghi hay bảo đảm giao dịch nhất quán. Các chức năng đó thuộc về ứng dụng hoặc hệ thống dữ liệu.

### Headless Service và discovery

Service thông thường cung cấp một địa chỉ ổn định cho một nhóm endpoint. Với StatefulSet, headless Service (`clusterIP: None`) thường được dùng để công bố DNS gắn với từng Pod. Mẫu tên DNS thường có dạng:

```text
<pod-name>.<service-name>.<namespace>.svc.cluster.local
```

Ví dụ, Pod `db-0` thuộc StatefulSet dùng Service `db-headless` trong namespace `data` có thể được nhận diện qua tên `db-0.db-headless.data.svc.cluster.local`. Khả năng phân giải tên Pod còn phụ thuộc cách endpoint được công bố, trạng thái readiness và cấu hình DNS của cluster.

### Ví dụ StatefulSet

Service và StatefulSet thường được khai báo cùng nhau:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-headless
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: example.com/team/database:1.0
          ports:
            - name: client
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 10Gi
```

Đây là ví dụ cấu trúc, không phải cấu hình cơ sở dữ liệu có thể đưa thẳng vào production. Cần thay image, đường dẫn dữ liệu, cấu hình khởi tạo, credential, probe, StorageClass và chính sách bảo vệ dữ liệu theo ứng dụng. `volumeClaimTemplates` yêu cầu một claim cho mỗi Pod; ví dụ ba replica sẽ có các claim riêng gắn với `db-0`, `db-1` và `db-2`.

Khi `db-1` bị thay thế, StatefulSet tạo Pod mới với ordinal `1`. Pod mới có thể dùng lại PVC tương ứng nếu claim và volume còn tồn tại và có thể gắn vào node được chọn. Pod mới vẫn phải được scheduler lập lịch và kubelet khởi chạy; định danh ổn định không có nghĩa tiến trình cũ được tiếp tục.

### Những điều cần kiểm tra với workload stateful

- Mỗi replica có dữ liệu riêng hay nhiều replica cùng truy cập một tập dữ liệu?
- Ứng dụng tự replication và đồng bộ dữ liệu như thế nào?
- Có cần leader election, quorum hoặc fencing để tránh hai thành viên cùng ghi không?
- StorageClass, access mode, topology và thời gian attach/detach có đáp ứng yêu cầu phục hồi không?
- Khi rollout hoặc scale down, thứ tự dừng thành viên có ảnh hưởng đến quorum và tính sẵn sàng không?
- Đã có backup, restore và quy trình kiểm tra tính nhất quán dữ liệu chưa?

Không nên tăng `replicas` của một StatefulSet cơ sở dữ liệu chỉ để tăng khả năng chịu tải nếu chưa hiểu cơ chế gia nhập cụm và replication của database. Kubernetes tạo thêm Pod và volume; ứng dụng cần cấu hình thành viên mới đúng cách.

## 4. Workload theo nút và DaemonSet

Một workload **theo nút (node-scoped)** cần có một Pod trên mỗi node thỏa điều kiện lựa chọn. Pod thường thực hiện công việc hỗ trợ node hoặc thu thập thông tin cục bộ thay vì cung cấp một replica nghiệp vụ tùy ý cho toàn cluster.

Ví dụ thường gặp:

- Agent thu thập log hoặc metric từ từng node.
- Agent bảo mật, kiểm tra tuân thủ hoặc giám sát node.
- Thành phần mạng hoặc lưu trữ cần chạy trên các node phù hợp.
- Tiến trình đồng bộ cấu hình hoặc dọn dẹp tài nguyên cục bộ.

### DaemonSet hoạt động như thế nào?

`DaemonSet` bảo đảm có một Pod trên mỗi node phù hợp với selector, affinity, toleration và các điều kiện scheduling. Khi một node mới đủ điều kiện tham gia cluster, controller tạo Pod cho node đó. Khi node không còn thuộc tập node mục tiêu, Pod tương ứng có thể bị loại bỏ theo trạng thái và chính sách quản lý.

Điểm khác biệt quan trọng là DaemonSet không dùng `spec.replicas` để đặt số lượng Pod. Số Pod mong muốn được suy ra từ số node đủ điều kiện. Nếu cluster có 8 node Linux nhưng chỉ 6 node mang nhãn được chọn, DaemonSet có thể duy trì 6 Pod thay vì 8.

Pod DaemonSet vẫn phải được lập lịch và thực thi trên node. Controller xác định các node mục tiêu; scheduler và kubelet tham gia đặt và chạy Pod. `nodeSelector`, node affinity và tolerations giúp xác định node nào có thể chạy workload.

### Ví dụ DaemonSet

Ví dụ dưới đây minh họa agent đọc log node từ thư mục `/var/log`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
spec:
  selector:
    matchLabels:
      app: node-log-agent
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: example.com/platform/log-agent:1.0
          volumeMounts:
            - name: host-logs
              mountPath: /host/var/log
              readOnly: true
      volumes:
        - name: host-logs
          hostPath:
            path: /var/log
            type: Directory
```

Image trong ví dụ là placeholder. Cấu hình thực tế cần xác định thư mục log, quyền đọc, resource requests/limits, cấu hình agent và cách gửi dữ liệu tới backend. `nodeSelector` giới hạn workload vào node Linux; có thể dùng node affinity hoặc toleration khi cần điều kiện phức tạp hơn.

Vì DaemonSet thường truy cập tài nguyên node, cần giới hạn quyền ở mức tối thiểu. Chỉ mount đúng thư mục cần thiết, ưu tiên read-only khi có thể, tránh `privileged` nếu không cần, giới hạn ServiceAccount/RBAC và xác định rõ node nào được phép chạy agent.

### Khi nào không nên dùng DaemonSet?

- Khi chỉ cần một số lượng replica cố định cho dịch vụ nghiệp vụ; dùng Deployment.
- Khi cần định danh và volume riêng cho từng thành viên dữ liệu; dùng StatefulSet.
- Khi công việc chạy đến khi hoàn tất rồi dừng; dùng Job.
- Khi công việc cần bắt đầu theo lịch; dùng CronJob.

DaemonSet phù hợp với agent hoặc thành phần nền cần hiện diện trên mỗi node mục tiêu. Nó không phải công cụ tổng quát để chạy một tác vụ hữu hạn một lần trên tất cả node.

## 5. Phân biệt DaemonSet với Job và CronJob

Cụm từ “tác vụ theo nút” có thể gây nhầm lẫn giữa công việc chạy thường trực trên node và công việc batch chạy đến khi hoàn tất. Kubernetes có các tài nguyên khác nhau cho hai nhu cầu:

| Tài nguyên | Mục tiêu | Vòng đời |
| --- | --- | --- |
| `DaemonSet` | Duy trì agent trên từng node phù hợp | Pod được duy trì khi node còn thuộc tập mục tiêu |
| `Job` | Thực hiện một công việc hữu hạn đến khi đạt số lần hoàn tất mong muốn | Pod chạy, kết thúc thành công hoặc thất bại; Job theo dõi kết quả |
| `CronJob` | Tạo Job theo lịch | Mỗi lần đến lịch tạo một Job mới, chịu ảnh hưởng của concurrency policy và lịch sử Job |

Ví dụ, agent giám sát CPU và log cần chạy liên tục trên từng node là DaemonSet. Một tác vụ kiểm tra dung lượng filesystem một lần trên mỗi node có thể cần một thiết kế Job có ràng buộc vị trí rõ ràng hoặc cơ chế điều phối batch riêng; DaemonSet sẽ khiến Pod tiếp tục được duy trì sau khi tiến trình kết thúc, nên không phù hợp với công việc hữu hạn đó.

## 6. Sơ đồ chọn loại workload

```mermaid
flowchart TD
    A[Phân tích yêu cầu chạy workload] --> B{Cần một Pod trên mỗi node phù hợp?}
    B -->|Có| C[DaemonSet]
    B -->|Không| D{Cần danh tính ổn định hoặc volume riêng theo replica?}
    D -->|Có| E[StatefulSet]
    D -->|Không| F{Công việc hữu hạn hoặc chạy theo lịch?}
    F -->|Có| G[Job hoặc CronJob]
    F -->|Không| H[Deployment]
```

Sơ đồ là điểm bắt đầu. Một ứng dụng có thể gồm nhiều loại workload cùng phối hợp: Deployment chạy API, StatefulSet chạy database và DaemonSet chạy agent thu thập log. Mỗi tài nguyên chịu trách nhiệm cho một kiểu vòng đời riêng.

## 7. So sánh sâu theo scheduling, discovery, storage và lifecycle

| Khía cạnh | Deployment | StatefulSet | DaemonSet |
| --- | --- | --- | --- |
| Số Pod | Số replica được khai báo | Số replica được khai báo, có ordinal | Một Pod trên mỗi node đủ điều kiện |
| Danh tính Pod | Có thể thay đổi khi thay thế | Tên và ordinal ổn định; UID thay đổi khi Pod được tạo lại | Gắn với node mục tiêu; Pod có thể được tạo lại |
| Scheduling | Scheduler chọn node phù hợp cho từng Pod | Scheduler chọn node, đồng thời chịu ràng buộc của volume/topology | Controller xác định node mục tiêu; Pod được đặt lên node đó theo cơ chế scheduling |
| Discovery | Thường dùng Service chọn các Pod theo label | Thường dùng headless Service để có DNS theo từng Pod | Thường phục vụ nội bộ node hoặc agent; Service chỉ dùng khi có nhu cầu truy cập cụ thể |
| Storage | Thường lấy dữ liệu từ dịch vụ bên ngoài; có thể dùng PVC nếu thiết kế phù hợp | Có thể tạo PVC riêng cho từng ordinal bằng `volumeClaimTemplates` | Có thể mount dữ liệu node qua `hostPath` hoặc volume phù hợp; cần quản lý rủi ro gắn với node |
| Scale | Tăng/giảm replica độc lập | Tăng/giảm ordinal; cần hiểu ảnh hưởng tới thành viên và dữ liệu | Số Pod thay đổi theo số node đủ điều kiện |
| Update | Deployment quản lý rollout qua ReplicaSet | StatefulSet quản lý cập nhật theo chính sách thứ tự và trạng thái | DaemonSet cập nhật Pod trên các node mục tiêu theo update strategy |
| Trường hợp điển hình | API, web, frontend, worker stateless | Database, broker, thành viên hệ thống lưu trữ | Log agent, monitoring agent, node networking/storage agent |

Tất cả các loại workload đều phụ thuộc tài nguyên cluster. Nếu node thiếu CPU hoặc bộ nhớ theo requests, Pod có thể không được lập lịch. Với StatefulSet, ràng buộc topology của volume cũng có thể làm giảm tập node ứng viên. Với DaemonSet, node selector hoặc toleration không phù hợp có thể khiến một số node không có Pod.

## 8. Kết hợp các workload trong một hệ thống

Một nền tảng thương mại điện tử có thể dùng cả ba loại:

1. **Deployment `catalog-api`:** chạy nhiều bản sao API stateless. Service `catalog-api` cung cấp tên DNS ổn định và phân phối lưu lượng tới các Pod sẵn sàng.
2. **StatefulSet `catalog-db`:** chạy các thành viên cơ sở dữ liệu có danh tính ổn định, mỗi thành viên có PVC riêng. Cơ sở dữ liệu chịu trách nhiệm replication, quorum và nhất quán dữ liệu.
3. **DaemonSet `node-observer`:** chạy agent trên mỗi node Linux phù hợp để thu thập log và metric. Agent gửi dữ liệu về hệ thống quan sát tập trung.

```mermaid
flowchart TB
    U[Client] --> S[Service catalog-api]
    S --> D1[Deployment Pod]
    S --> D2[Deployment Pod]
    S --> D3[Deployment Pod]
    D1 --> DB[StatefulSet database]
    D2 --> DB
    D3 --> DB
    DB --> V1[(PVC db-0)]
    DB --> V2[(PVC db-1)]
    DB --> V3[(PVC db-2)]
    N1[Node A] --- A1[DaemonSet agent]
    N2[Node B] --- A2[DaemonSet agent]
    N3[Node C] --- A3[DaemonSet agent]
    A1 --> O[Monitoring / log backend]
    A2 --> O
    A3 --> O
```

Sơ đồ khái quát quan hệ giữa các workload. Trong triển khai thực tế, database có thể có Service riêng cho client và Service headless cho discovery từng thành viên; cơ chế client truy cập primary hoặc replica phụ thuộc vào thiết kế của database.

Điểm quan trọng là không yêu cầu một loại workload giải quyết mọi vấn đề. Deployment quản lý các bản sao API có thể thay thế; StatefulSet duy trì danh tính và claim của từng thành viên dữ liệu; DaemonSet bảo đảm agent hiện diện trên các node mục tiêu.

## 9. Lệnh quản lý và chẩn đoán

Một số lệnh cơ bản để quan sát từng loại workload:

```bash
# Xem workload và Pod
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide

# Kiểm tra chi tiết controller
kubectl describe deployment <deployment-name>
kubectl describe statefulset <statefulset-name>
kubectl describe daemonset <daemonset-name>

# Kiểm tra rollout
kubectl rollout status deployment/<deployment-name>
kubectl rollout status statefulset/<statefulset-name>

# Kiểm tra storage và discovery
kubectl get pvc,pv
kubectl get services,endpointslices -A

# Kiểm tra node và sự kiện scheduling
kubectl get nodes --show-labels
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Các dấu hiệu thường gặp:

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Deployment thiếu replica sẵn sàng | Xem ReplicaSet, Pod events, readiness probe, image pull và tài nguyên node |
| StatefulSet Pod bị kẹt ở `Pending` | Kiểm tra PVC, StorageClass, volume topology, resource requests và sự kiện scheduling |
| StatefulSet Pod mới chạy nhưng không gia nhập cụm dữ liệu | Kiểm tra DNS, headless Service, cấu hình peer discovery, replication và log ứng dụng |
| DaemonSet thiếu Pod trên một số node | So sánh label node, nodeSelector/affinity, taint/toleration, OS/architecture và tài nguyên node |
| Agent DaemonSet chạy nhưng không đọc được log | Kiểm tra hostPath, mount path, quyền đọc, SELinux/AppArmor và cấu hình agent |
| Rollout làm dịch vụ giảm khả dụng | Kiểm tra readiness, update strategy, số replica, Pod disruption budget và khả năng tương thích phiên bản |

Khi chẩn đoán, cần phân biệt controller đã tạo đủ Pod với ứng dụng thực sự sẵn sàng. `kubectl get` cho biết trạng thái được API server quan sát; `kubectl describe`, events, logs, endpoint và kiểm tra kết nối từ client giúp xác định bước đang gặp lỗi.

## 10. Những nhầm lẫn thường gặp

- **Ứng dụng có trạng thái thì luôn phải dùng StatefulSet:** không hẳn. Chỉ cần StatefulSet khi cần định danh, thứ tự hoặc volume ổn định theo từng Pod. Một ứng dụng vẫn có thể lưu trạng thái ở dịch vụ bên ngoài và chạy bằng Deployment.
- **StatefulSet tự bảo đảm dữ liệu được nhân bản:** không đúng. Nó quản lý Pod và claim; ứng dụng hoặc database phải thực hiện replication và nhất quán.
- **Pod StatefulSet được tạo lại là cùng một tiến trình cũ:** không đúng. Tên và ordinal có thể giữ nguyên, nhưng UID, container và tiến trình là mới.
- **DaemonSet có số replica cố định:** không đúng. Số Pod phụ thuộc số node thỏa điều kiện chạy.
- **DaemonSet là cách chạy một lệnh một lần trên từng node:** không đúng. DaemonSet duy trì Pod; tác vụ hữu hạn phù hợp với Job hoặc CronJob kết hợp cơ chế phân phối công việc thích hợp.
- **Pod của cả ba loại được scheduler xử lý khác nhau hoàn toàn:** tất cả Pod thông thường đều phải được đặt lên node phù hợp; controller quyết định tập Pod và các ràng buộc, scheduler chọn vị trí theo điều kiện.
- **Dùng `hostPath` là cách lưu dữ liệu bền vững cho mọi node:** không đúng. `hostPath` gắn dữ liệu với filesystem của node cụ thể và cần được dùng có chủ đích; nó không thay thế PersistentVolume dùng cho dữ liệu cần tồn tại qua việc thay node.

## Tự kiểm tra

**Tình huống 1:** Một API có năm bản sao, mọi bản sao có thể xử lý cùng loại request và dữ liệu nghiệp vụ nằm trong database dùng chung. Loại workload nào phù hợp? Khi một Pod bị thay thế, ứng dụng cần bảo đảm điều gì?

**Tình huống 2:** Một database cần mỗi thành viên có tên ổn định và volume riêng. Vì sao Deployment thông thường không cung cấp sẵn những đặc tính quản lý đó như StatefulSet?

**Tình huống 3:** Cluster có 12 node Linux và 4 node Windows. Agent chỉ hỗ trợ Linux cần được chạy trên các node phù hợp. Nên dùng loại workload nào và điều kiện chọn node nào cần khai báo?

**Tình huống 4:** Một chương trình cần chạy một lần mỗi đêm để tổng hợp báo cáo rồi kết thúc. Vì sao DaemonSet không phù hợp?

Gợi ý trả lời:

1. Dùng Deployment. Các Pod phải có khả năng thay thế cho nhau, không phụ thuộc dữ liệu cục bộ của Pod cũ và nên xử lý retry an toàn.
2. Deployment quản lý các Pod có thể thay thế, không cung cấp ordinal và PVC riêng theo từng Pod như StatefulSet. StatefulSet hỗ trợ danh tính và lưu trữ ổn định, còn database vẫn phải tự quản lý replication và nhất quán.
3. Dùng DaemonSet với `nodeSelector` hoặc node affinity để chọn node Linux (và thêm nhãn nếu chỉ một nhóm node được phép chạy). Cần kiểm tra tài nguyên, taint và toleration trên các node mục tiêu.
4. DaemonSet duy trì Pod trên các node đủ điều kiện. Một công việc hữu hạn chạy theo lịch phù hợp với CronJob tạo Job cho mỗi lần chạy.

Khi chọn workload, hãy xác định ba câu hỏi: **các Pod có thể thay thế cho nhau không**, **mỗi Pod có cần danh tính và dữ liệu ổn định không**, và **workload có cần hiện diện trên từng node phù hợp không**. Câu trả lời giúp chọn Deployment, StatefulSet hoặc DaemonSet, đồng thời làm rõ trách nhiệm của ứng dụng đối với dữ liệu và khả năng phục hồi.
