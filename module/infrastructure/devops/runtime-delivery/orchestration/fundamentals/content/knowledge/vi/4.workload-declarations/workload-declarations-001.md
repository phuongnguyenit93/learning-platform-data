# Biểu diễn danh tính, thuộc tính mong muốn và trạng thái báo cáo của tài nguyên

## Tài nguyên Kubernetes được biểu diễn như thế nào?

Trong một cluster Kubernetes, workload và các thành phần hỗ trợ được quản lý thông qua các **đối tượng API (API objects)**. Một đối tượng có thể mô tả Pod, Deployment, Service, ConfigMap, Secret, PersistentVolumeClaim hoặc một loại tài nguyên khác. Người vận hành gửi đối tượng đến Kubernetes API bằng manifest YAML/JSON hoặc thông qua client như `kubectl`; API server kiểm tra, chuẩn hóa và lưu trạng thái của đối tượng để các thành phần trong cluster cùng quan sát.

Để hiểu một đối tượng, cần phân biệt ba nhóm thông tin:

- **Danh tính và metadata:** đối tượng thuộc loại nào, tên gì, nằm trong namespace nào và mang nhãn hay thông tin bổ sung nào.
- **Trạng thái mong muốn (`spec`):** người vận hành hoặc hệ thống quản lý khai báo tài nguyên cần có cấu hình và hành vi ra sao.
- **Trạng thái được báo cáo (`status`):** các thành phần Kubernetes phản ánh tình hình thực tế mà chúng quan sát được, chẳng hạn Pod đã sẵn sàng hay Deployment có đủ replica hay chưa.

Ba nhóm này kết hợp tạo nên hợp đồng giữa người khai báo tài nguyên và hệ thống điều phối. Danh tính giúp xác định đúng đối tượng cần quản lý; `spec` thể hiện mục tiêu; `status` cung cấp bằng chứng về tiến độ và kết quả thực hiện.

## Danh tính của một đối tượng

Một manifest Kubernetes thường bắt đầu bằng các trường `apiVersion`, `kind` và `metadata`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
```

`apiVersion` cho biết phiên bản API được dùng để biểu diễn đối tượng. Với tài nguyên thuộc API group lõi, giá trị có thể là `v1`, như Pod, Service hoặc ConfigMap. Với Deployment, API group là `apps` và phiên bản ổn định hiện dùng phổ biến là `apps/v1`. `kind` chỉ ra loại đối tượng, ví dụ `Deployment`, `Pod` hoặc `Service`.

Kết hợp API group/version và kind tạo thành định danh kiểu (Group-Version-Kind, GVK), cho biết Kubernetes cần diễn giải nội dung manifest theo schema nào. API resource endpoint có tên tài nguyên dạng số nhiều, chẳng hạn `deployments`; tên resource này không nhất thiết giống chuỗi `kind`.

Trong `metadata`, hai trường quan trọng nhất để định vị một đối tượng thông thường là `name` và `namespace`:

- `metadata.name` là tên của đối tượng trong phạm vi tài nguyên tương ứng.
- `metadata.namespace` xác định namespace chứa đối tượng nếu loại tài nguyên đó có phạm vi namespace.

Ví dụ, hai Deployment có thể cùng tên `web` nếu chúng nằm trong hai namespace khác nhau, như `staging` và `production`. Trong cùng một namespace, tên phải duy nhất đối với cùng loại tài nguyên. Một số tài nguyên có phạm vi toàn cluster, chẳng hạn Node, Namespace, PersistentVolume và ClusterRole; chúng không được đặt trong namespace. Nếu bỏ trường namespace khi tạo một tài nguyên namespaced, client thường sử dụng namespace hiện tại hoặc namespace mặc định theo ngữ cảnh truy cập.

Kubernetes còn gán các thông tin nhận dạng và quản lý ở phía server:

| Trường metadata | Ý nghĩa |
|---|---|
| `uid` | Định danh duy nhất của một vòng đời đối tượng trong cluster. Xóa rồi tạo lại đối tượng cùng tên sẽ tạo UID mới. |
| `creationTimestamp` | Thời điểm API server ghi nhận đối tượng được tạo. |
| `resourceVersion` | Phiên bản quan sát của đối tượng dùng trong cơ chế đồng bộ, watch và kiểm soát cập nhật đồng thời. Đây là giá trị opaque; không dùng nó như số phiên bản ứng dụng hoặc so sánh số học để suy ra độ mới. |
| `generation` | Số thế hệ của cấu hình mong muốn đối với các loại tài nguyên hỗ trợ trường này; thường tăng khi `spec` thay đổi. |
| `managedFields` | Thông tin quyền sở hữu field do API server ghi nhận, gồm field manager nào đang quản lý những trường nào. |

Các trường do server quản lý thường xuất hiện khi đọc đối tượng từ cluster. Không nên sao chép nguyên trạng mọi giá trị này vào manifest nguồn. Khi cần cập nhật đồng thời, API server dùng `resourceVersion` để phát hiện xung đột và giúp client tránh ghi đè thay đổi mới của bên khác.

## Labels, annotations và quan hệ giữa các đối tượng

Metadata còn cho phép gắn nhãn và thông tin bổ sung để hỗ trợ quản lý tài nguyên.

### Labels: nhóm và chọn tài nguyên

Label là cặp key-value có thể được dùng để phân nhóm và chọn đối tượng. Controller, Service, người vận hành hoặc công cụ tự động hóa có thể dùng label selector để tìm đúng tập tài nguyên.

```yaml
metadata:
  labels:
    app.kubernetes.io/name: web
    app.kubernetes.io/instance: storefront
    app.kubernetes.io/component: frontend
    environment: production
```

Các lệnh sau truy vấn đối tượng theo nhãn:

```bash
kubectl get deployments -n production -l app.kubernetes.io/name=web
kubectl get pods -n production -l environment=production
```

Label có cú pháp và giới hạn độ dài theo quy định của Kubernetes. Nên dùng key có ý nghĩa ổn định, thống nhất giữa các nhóm triển khai. Với Deployment, `spec.selector` xác định những Pod thuộc về Deployment thông qua label trên Pod template. Các nhãn trong selector phải khớp với nhãn được gắn vào Pod; nếu không, controller không quản lý đúng tập Pod dự kiến.

### Annotations: lưu thông tin bổ sung

Annotation cũng là cặp key-value, nhưng được dùng để gắn thông tin phục vụ công cụ, quy trình hoặc con người, thay vì chọn tài nguyên. Ví dụ, annotation có thể chứa địa chỉ tài liệu vận hành, mã build, thời điểm triển khai hoặc cấu hình được một controller tích hợp sử dụng.

```yaml
metadata:
  annotations:
    example.com/change-ticket: "OPS-4821"
    example.com/build-revision: "a1b2c3d"
```

Label phù hợp khi cần truy vấn, lọc hoặc chọn nhóm tài nguyên; annotation phù hợp khi cần đính kèm dữ liệu mô tả. Không nên đưa bí mật hoặc dữ liệu nhạy cảm vào annotation vì metadata có thể được nhiều người có quyền đọc đối tượng truy cập.

### Owner references và finalizers

`ownerReferences` mô tả quan hệ sở hữu giữa các đối tượng Kubernetes. Ví dụ, Pod do ReplicaSet tạo thường có owner reference trỏ về ReplicaSet; ReplicaSet lại được Deployment quản lý. Quan hệ này giúp Kubernetes thực hiện garbage collection khi đối tượng chủ sở hữu bị xóa theo chính sách phù hợp.

`finalizers` là các khóa đánh dấu rằng cần hoàn thành một số thao tác dọn dẹp trước khi xóa đối tượng. Khi nhận yêu cầu xóa, API server có thể đặt `deletionTimestamp` và giữ đối tượng lại cho đến khi controller thực hiện xong công việc rồi gỡ finalizer. Nếu controller không hoạt động hoặc không hoàn tất cleanup, đối tượng có thể ở trạng thái đang chờ xóa. Không nên tự ý xóa finalizer khi chưa hiểu tài nguyên phụ thuộc nào cần được dọn dẹp.

## Trạng thái mong muốn: trường `spec`

`spec` là nơi khai báo cấu hình mà tài nguyên cần đạt tới. Nội dung cụ thể phụ thuộc vào từng loại đối tượng. Với Deployment, `spec` mô tả số replica, selector và template của Pod. Với Service, `spec` mô tả kiểu truy cập, cổng và selector. Với PersistentVolumeClaim, `spec` mô tả dung lượng, access mode và StorageClass cần dùng.

Ví dụ sau khai báo một Deployment chạy ba bản sao ứng dụng web:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
  labels:
    app.kubernetes.io/name: web
  annotations:
    example.com/change-ticket: "OPS-4821"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: web
  template:
    metadata:
      labels:
        app.kubernetes.io/name: web
    spec:
      containers:
        - name: web
          image: registry.example.com/storefront/web:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Trong ví dụ này, `spec.replicas: 3` thể hiện số Pod mà Deployment cần duy trì. `spec.template` là mẫu dùng để tạo Pod; image, cổng, tài nguyên và readiness probe được khai báo bên trong Pod spec. Selector của Deployment khớp với label của Pod template để controller nhận diện đúng Pod thuộc workload.

Người vận hành thường lưu manifest trong hệ thống quản lý phiên bản rồi áp dụng vào cluster:

```bash
kubectl diff -f web-deployment.yaml
kubectl apply -f web-deployment.yaml
kubectl rollout status deployment/web -n production
```

Lệnh `apply` gửi cấu hình mong muốn đến API server. Các controller quan sát thay đổi và thực hiện những hành động cần thiết. Manifest là nguồn mô tả ý định; đối tượng sau khi được API server chấp nhận có thể có thêm giá trị mặc định hoặc thay đổi do admission controller, vì vậy nội dung đọc từ cluster có thể khác file nguồn.

## Trạng thái được báo cáo: trường `status`

`status` phản ánh trạng thái mà Kubernetes quan sát được đối với tài nguyên. Với Deployment, status có thể cho biết số replica mong muốn đã được quan sát, số replica đã cập nhật, số replica sẵn sàng và điều kiện rollout. Với Pod, status thể hiện phase, điều kiện, địa chỉ mạng và trạng thái từng container.

Một ví dụ rút gọn về status Deployment sau khi ba Pod đã sẵn sàng:

```yaml
status:
  observedGeneration: 4
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
      message: Deployment has minimum availability.
```

Đây là phần trạng thái do controller cập nhật. Người vận hành thường đọc status để đánh giá kết quả và chẩn đoán. Không nên đưa status giả định vào manifest để cố ép tài nguyên sang trạng thái sẵn sàng; trạng thái phải phản ánh những gì hệ thống thực sự quan sát và xác nhận.

Không phải mọi loại tài nguyên đều có cấu trúc `spec` và `status` giống nhau, và một số loại tài nguyên đơn giản không có trường status. Cần tra schema của từng kind thay vì giả định mọi đối tượng đều chứa đủ ba nhóm trường theo cùng một cấu trúc.

### Conditions: giải thích trạng thái

Nhiều loại tài nguyên sử dụng danh sách `conditions` trong status. Mỗi condition thường có `type`, `status`, `reason`, `message` và dấu thời gian liên quan. `status` của condition thường là `True`, `False` hoặc `Unknown`; giá trị này mô tả một khía cạnh cụ thể của tài nguyên.

Ví dụ, Deployment có thể có condition `Available=True` khi đạt mức khả dụng tối thiểu. Trong một lần rollout, condition `Progressing` cung cấp thông tin về tiến trình cập nhật. Một condition `Progressing=False` với lý do như `ProgressDeadlineExceeded` cho biết rollout không đạt tiến độ trong thời hạn cấu hình. Khi đọc condition, cần xem cả `reason`, `message` và thời điểm cập nhật để hiểu nguyên nhân.

### observedGeneration: controller đã quan sát cấu hình nào?

`metadata.generation` biểu diễn thế hệ cấu hình mong muốn hiện tại của tài nguyên. Ở những loại tài nguyên có trường `status.observedGeneration`, giá trị này cho biết controller đã quan sát và xử lý đến thế hệ nào. Nếu `observedGeneration` nhỏ hơn `generation`, controller có thể chưa xử lý xong thay đổi mới nhất hoặc chưa kịp cập nhật status. Khi hai giá trị bằng nhau, controller đã quan sát thế hệ hiện tại; điều đó tự nó chưa chứng minh workload đã sẵn sàng. Cần kiểm tra thêm conditions, replica và trạng thái Pod.

Ví dụ, nếu người vận hành đổi image hoặc số replica, API server lưu cấu hình mới và generation tăng. Controller cần quan sát thế hệ mới, điều chỉnh ReplicaSet và theo dõi Pod. Trong khoảng thời gian này, `generation` có thể lớn hơn `status.observedGeneration`; sau khi controller xử lý, status được cập nhật để phản ánh tiến trình.

## `spec` và `status` phối hợp trong vòng lặp điều phối

Mối quan hệ giữa `spec` và `status` là nền tảng của mô hình khai báo. Người vận hành cập nhật mục tiêu trong `spec`; controller quan sát đối tượng, thực hiện hành động và cập nhật `status`. Quá trình tiếp tục cho đến khi trạng thái thực tế đạt mục tiêu hoặc có điều kiện ngăn cản.

```mermaid
flowchart TD
    A[Người vận hành sửa manifest] --> B[API server xác thực và lưu đối tượng]
    B --> C[Đối tượng có metadata và spec mới]
    C --> D[Controller quan sát generation]
    D --> E[Đối soát trạng thái thực tế với spec]
    E --> F[Thực hiện hành động: tạo hoặc cập nhật tài nguyên]
    F --> G[Quan sát Pod / node / dependency]
    G --> H[Cập nhật status và conditions]
    H --> I{Đạt mục tiêu?}
    I -->|Có| J[Workload đạt trạng thái mong muốn]
    I -->|Chưa| E
```

Ví dụ, Deployment có `spec.replicas: 3` nhưng `status.readyReplicas: 2`. Chênh lệch này cho biết mới có hai Pod sẵn sàng. ReplicaSet có thể đã tạo đủ ba Pod, nhưng một Pod chưa sẵn sàng do image chưa tải được, readiness probe thất bại, ứng dụng chưa khởi động hoặc node gặp sự cố. Chỉ nhìn số lượng Pod tồn tại sẽ không đủ để kết luận Deployment đã đạt mục tiêu.

Với thay đổi image, controller điều phối rollout và cập nhật trạng thái khi các Pod phiên bản mới được tạo, sẵn sàng và thay thế Pod cũ theo chiến lược triển khai. Nếu một Pod bị xóa ngoài ý muốn, controller có thể tạo Pod thay thế để đưa số lượng về mức khai báo. Nếu cluster thiếu tài nguyên hoặc volume không gắn được, status và events giúp phát hiện lý do trạng thái chưa hội tụ.

## Những trường server quản lý và quyền sở hữu field

Khi nhiều người hoặc công cụ cùng cập nhật một đối tượng, cần hiểu ai đang quản lý từng trường. Server-Side Apply cho phép client gửi cấu hình khai báo kèm field manager; API server theo dõi quyền sở hữu field trong `metadata.managedFields`. Nếu một manager khác cố thay đổi field đang do manager khác sở hữu, API server có thể báo xung đột để tránh thay đổi ngoài ý muốn. Người vận hành có thể xử lý xung đột bằng cách phối hợp nguồn cấu hình hoặc chủ động force ownership khi đã hiểu tác động.

`resourceVersion` và `managedFields` phục vụ hai mục đích khác nhau: resourceVersion giúp kiểm soát đồng bộ và cập nhật dựa trên phiên bản đối tượng; managedFields ghi nhận quyền sở hữu các trường theo field manager. Không nên tự sửa hai trường này trong manifest thông thường.

Đối với một trường cụ thể, nên có một nguồn quản lý rõ ràng. Ví dụ, nếu GitOps controller quản lý `spec.replicas`, việc chạy lệnh imperative để thay đổi replica trực tiếp có thể tạo ra sai lệch tạm thời; lần đồng bộ tiếp theo có thể đưa giá trị về cấu hình trong Git. Nếu cần điều chỉnh lâu dài, hãy cập nhật nguồn cấu hình đã được quản lý và để pipeline hoặc GitOps áp dụng thay đổi.

## Đọc và kiểm tra đối tượng trong cluster

Các lệnh sau giúp quan sát danh tính, metadata, cấu hình mong muốn và trạng thái được báo cáo:

```bash
# Liệt kê tài nguyên API và phạm vi namespace
kubectl api-resources

# Xem schema và mô tả trường của Deployment
kubectl explain deployment
kubectl explain deployment.spec.template.spec.containers

# Xem đối tượng cùng metadata, spec và status
kubectl get deployment web -n production -o yaml

# Xem trạng thái tổng quát và sự kiện liên quan
kubectl describe deployment web -n production

# Lọc đối tượng bằng label selector
kubectl get pods -n production -l app.kubernetes.io/name=web
```

Khi chẩn đoán, có thể lần lượt đặt câu hỏi:

1. Đối tượng có đúng `apiVersion`, `kind`, `name` và `namespace` không?
2. Label selector có khớp với nhãn trên Pod template hoặc tài nguyên đích không?
3. `spec` trong cluster có đúng với cấu hình mong muốn mới nhất không?
4. `generation` và `status.observedGeneration` có cho thấy controller đã quan sát thay đổi mới chưa?
5. Các conditions, replica, Pod events và container states giải thích điều gì về tiến trình?
6. Có finalizer, owner reference, field manager hoặc admission mutation nào ảnh hưởng đến vòng đời hay cấu hình không?

## Những nhầm lẫn thường gặp

- **Tên không phải UID:** tên định vị đối tượng trong namespace; UID phân biệt vòng đời cụ thể của đối tượng, kể cả khi một đối tượng mới được tạo lại với cùng tên.
- **Label không phải annotation:** label phục vụ phân nhóm và selector; annotation lưu thông tin bổ sung và không được dùng làm label selector.
- **`spec` không phải trạng thái thực tế:** `spec` thể hiện mục tiêu; `status` phản ánh kết quả quan sát được. Hai phần có thể khác nhau trong quá trình hội tụ hoặc khi có lỗi.
- **Pod `Running` chưa chắc đã sẵn sàng:** phase `Running` cho biết Pod đã được gắn node và có ít nhất một container đang chạy hoặc khởi động; readiness condition mới cho biết Pod có nên nhận traffic theo cơ chế tương ứng hay không.
- **`resourceVersion` không phải phiên bản triển khai:** không dùng giá trị này để đặt thứ tự phiên bản ứng dụng hoặc làm số thứ tự release.
- **`observedGeneration` bằng `generation` chưa đủ kết luận thành công:** controller đã quan sát cấu hình mới, nhưng workload vẫn có thể thiếu replica sẵn sàng hoặc có condition báo lỗi.
- **Không phải mọi tài nguyên đều có cùng schema:** cần tra tài liệu/API schema của kind cụ thể, đặc biệt với Custom Resource do CRD định nghĩa.

## Vận dụng trong điều phối workload

Khi thiết kế manifest cho một workload, hãy xác định rõ danh tính và phạm vi namespace, dùng label nhất quán để liên kết các tài nguyên, đặt cấu hình mong muốn trong `spec`, rồi xác định những tín hiệu trong `status` cần theo dõi để biết workload đã sẵn sàng. Với Deployment, điều đó thường bao gồm số replica, Pod template, readiness, điều kiện rollout và sự kiện khi có lỗi. Với Service, cần kiểm tra selector và endpoint; với PVC, cần kiểm tra trạng thái bind và khả năng mount.

Trong môi trường nhiều nhóm cùng vận hành cluster, quản lý manifest bằng phiên bản và thống nhất field ownership giúp hạn chế xung đột. Người vận hành có thể review thay đổi trước khi áp dụng, truy vết ai thay đổi cấu hình, và đối chiếu trạng thái báo cáo để phát hiện sai lệch. Đây là nền tảng để rollout, tự phục hồi, discovery và lưu trữ được phối hợp thành một quy trình điều phối đáng tin cậy.
