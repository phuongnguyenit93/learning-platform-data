# Liên kết dịch vụ với tập bản sao bằng nhãn và bộ chọn

Trong Kubernetes, Pod thường được tạo và thay thế liên tục. Một Deployment có thể duy trì ba hoặc nhiều bản sao của ứng dụng, nhưng địa chỉ IP của từng Pod không ổn định: Pod có thể bị xóa, tạo lại hoặc chuyển sang node khác. Nếu client phải ghi nhớ IP của từng Pod, mỗi lần workload thay đổi đều có thể làm kết nối bị gián đoạn.

Service giải quyết vấn đề này bằng một địa chỉ truy cập ổn định và một tập endpoint đại diện cho các Pod phù hợp. **Label** gắn thông tin nhận diện lên Pod; **selector** của Service dùng các label đó để tìm đúng tập Pod cần nhận lưu lượng. Khi số replica hoặc trạng thái Pod thay đổi, Kubernetes tự cập nhật EndpointSlice để phản ánh những Pod đủ điều kiện phục vụ.

## Label và selector phối hợp như thế nào?

Label là cặp key/value được gắn vào metadata của Kubernetes object. Label có thể mô tả tên ứng dụng, thành phần, môi trường, nhóm vận hành hoặc phiên bản. Một Pod có thể mang nhiều label cùng lúc.

Ví dụ:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
    environment: production
```

Selector là điều kiện tìm object dựa trên label. Service sử dụng `spec.selector` để chọn Pod trong cùng namespace. Các cặp key/value trong selector phải cùng khớp; có thể hiểu chúng được kết hợp theo AND.

Ví dụ, selector sau chỉ chọn Pod có cả hai label:

```yaml
selector:
  app.kubernetes.io/name: catalog
  app.kubernetes.io/component: api
```

Pod chỉ có `app.kubernetes.io/name: catalog` nhưng thiếu `app.kubernetes.io/component: api` sẽ không được chọn. Tương tự, nếu value của một key khác với selector, Pod đó cũng không thuộc tập đích.

Label không phải tên tài nguyên và cũng không tạo ra quan hệ sở hữu. Service không cần biết Pod được tạo bởi Deployment, StatefulSet hay một manifest Pod độc lập. Nó chỉ kiểm tra các label trên Pod trong namespace của chính Service.

## Service chọn Pod và tạo tập endpoint

Với Service có selector, control plane theo dõi Pod phù hợp và duy trì các EndpointSlice tương ứng. EndpointSlice chứa địa chỉ endpoint và thông tin port cần thiết để các thành phần mạng trong cluster định tuyến lưu lượng đến backend.

```mermaid
flowchart TD
    A[Client truy cập địa chỉ Service] --> B[Service có selector và ClusterIP ổn định]
    B --> C[Selector so khớp label trên Pod cùng namespace]
    C --> D[EndpointSlice controller theo dõi Pod phù hợp]
    D --> E[EndpointSlice ghi địa chỉ và port của endpoint]
    E --> F[Data plane trong cluster chuyển lưu lượng]
    F --> G[Pod backend đủ điều kiện nhận lưu lượng]
    H[Replica hoặc readiness thay đổi] --> D
    I[Label Pod thay đổi] --> C
```

Service là điểm truy cập ổn định; EndpointSlice là danh sách backend được cập nhật theo trạng thái cluster. Khi Deployment tăng replica, Pod mới mang label phù hợp và trở nên Ready, endpoint mới sẽ được bổ sung. Khi Pod bị xóa, mất Ready hoặc không còn khớp selector, EndpointSlice được điều chỉnh tương ứng.

Service selector không trỏ đến Deployment hoặc ReplicaSet. Nó chọn trực tiếp Pod. Vì thế, cần đảm bảo Pod template của workload tạo ra các label mà Service mong đợi.

## Thiết kế label nhất quán trong Deployment và Service

Deployment dùng `.spec.selector` để xác định Pod thuộc phạm vi quản lý của nó. Selector của Deployment phải khớp với label trong `.spec.template.metadata.labels`. Service có selector riêng để xác định Pod nào nhận lưu lượng. Hai selector này thường dùng chung một tập label ổn định, nhưng chúng phục vụ hai mục đích khác nhau.

Ví dụ dưới đây tạo ba replica cho API `catalog`. Deployment và Service cùng dùng hai label ổn định `app.kubernetes.io/name` và `app.kubernetes.io/component`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/component: api
        environment: production
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog/api:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Trong cấu hình này:

- Deployment tạo và duy trì ba Pod mang label `catalog` và `api`.
- Service `catalog-api` chọn mọi Pod trong namespace `production` có đủ hai label đó.
- Client truy cập Service qua port `80`; Service chuyển tiếp đến port có tên `http` trên Pod, tương ứng với container port `8080`.
- Readiness probe xác định khi nào ứng dụng sẵn sàng phục vụ; Pod chưa Ready sẽ không được dùng như backend sẵn sàng thông thường của Service.

Service không cần khai báo danh sách IP Pod. Khi replica tăng từ ba lên năm, Service tự nhận thêm Pod phù hợp khi chúng sẵn sàng. Khi rollout thay phiên bản, Pod mới vẫn tham gia tập backend nếu giữ các label ổn định và vượt qua readiness probe.

## Chọn label ổn định cho selector

Label dùng trong selector nên mô tả danh tính hoặc vai trò ổn định của workload. Các label phổ biến theo quy ước Kubernetes gồm:

| Label | Ý nghĩa thường dùng |
|---|---|
| `app.kubernetes.io/name` | Tên ứng dụng, ví dụ `catalog`. |
| `app.kubernetes.io/component` | Vai trò thành phần, ví dụ `api`, `worker` hoặc `frontend`. |
| `app.kubernetes.io/instance` | Tên một instance cài đặt của ứng dụng. |
| `app.kubernetes.io/part-of` | Ứng dụng lớn hoặc hệ thống mà thành phần thuộc về. |
| `environment` | Môi trường như `production`, `staging` hoặc `development`. |

Không nên đưa label thay đổi theo từng lần phát hành vào selector của Service nếu mục tiêu là phục vụ đồng thời cả phiên bản cũ và mới trong quá trình rollout. Ví dụ, nếu Service chọn `version: v2` nhưng Pod mới mang `version: v3`, các Pod mới sẽ không được chọn. Điều này có thể làm Service chỉ gửi lưu lượng đến phiên bản cũ hoặc không còn endpoint khi phiên bản cũ bị xóa.

Một cách thiết kế phổ biến là dùng label ổn định để xác định ứng dụng và thành phần; dùng label phiên bản để quan sát, phân tích hoặc phục vụ một Service chuyên biệt khi thực sự cần. Selector của Service nên thể hiện đúng tập backend mà client được phép gọi.

## Selector của Service và selector của workload khác nhau

Không phải mọi selector trong Kubernetes có cùng cấu trúc. Deployment dùng `spec.selector.matchLabels` hoặc `matchExpressions` để xác định Pod do nó quản lý. Service dùng `spec.selector` dưới dạng map key/value, tương ứng với phép so khớp equality.

| Đặc điểm | Service selector | Deployment selector |
|---|---|---|
| Đối tượng được chọn | Pod trong cùng namespace | Pod thuộc phạm vi quản lý của Deployment |
| Cấu trúc | Map key/value trong `spec.selector` | `matchLabels` và/hoặc `matchExpressions` |
| Phép so khớp | Mỗi cặp key/value phải bằng nhau | Hỗ trợ equality và biểu thức tập hợp như `In`, `NotIn`, `Exists`, `DoesNotExist` |
| Mục đích | Xác định backend nhận lưu lượng | Xác định tập Pod mà Deployment quản lý qua ReplicaSet |

Ví dụ Deployment có thể dùng selector theo biểu thức:

```yaml
selector:
  matchExpressions:
    - key: app.kubernetes.io/name
      operator: In
      values:
        - catalog
        - catalog-canary
    - key: app.kubernetes.io/component
      operator: Exists
```

Service không hỗ trợ viết `matchExpressions` trong `spec.selector`. Nếu cần lựa chọn linh hoạt theo tập hợp, hãy thiết kế label để các Pod cần phục vụ cùng có một cặp key/value ổn định mà Service có thể so khớp.

## EndpointSlice và trạng thái sẵn sàng của Pod

EndpointSlice là API resource lưu các endpoint cho Service. Kubernetes có thể tạo nhiều EndpointSlice khi số lượng backend tăng; mỗi slice thường chứa các endpoint có cùng tập thông tin port và address family phù hợp. Label `kubernetes.io/service-name` liên kết EndpointSlice với Service tương ứng.

EndpointSlice lưu các điều kiện như `ready`, `serving` và `terminating`. Trong trường hợp thông thường, endpoint sẵn sàng có `ready: true`. Trạng thái này chịu ảnh hưởng bởi readiness của Pod và vòng đời endpoint. Khi Pod không còn Ready, Service thường ngừng gửi lưu lượng mới đến endpoint đó. Cơ chế cụ thể khi endpoint đang terminating còn phụ thuộc trạng thái endpoint và cách data plane xử lý.

Điều này giải thích vì sao Pod có thể tồn tại và container vẫn chạy nhưng chưa nhận traffic. Nếu readiness probe thất bại, Pod không được coi là backend sẵn sàng. Readiness probe nên phản ánh khả năng xử lý yêu cầu thực tế của ứng dụng, tránh chỉ kiểm tra tiến trình có tồn tại hay không.

Service có trường `publishNotReadyAddresses: true` dành cho những tình huống đặc biệt cần công bố endpoint chưa Ready, ví dụ một số mô hình peer discovery. Không nên bật trường này cho Service ứng dụng thông thường nếu chưa hiểu tác động, vì client có thể gửi lưu lượng đến Pod chưa sẵn sàng.

Có thể xem EndpointSlice của Service bằng lệnh:

```bash
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=catalog-api
```

Để xem chi tiết địa chỉ, port và điều kiện endpoint:

```bash
kubectl describe endpointslice \
  -n production \
  <endpointslice-name>
```

Lệnh `kubectl get endpoints` vẫn hữu ích để xem danh sách endpoint tương thích cũ, nhưng EndpointSlice là API được dùng để mở rộng và biểu diễn endpoint hiện đại trong Kubernetes.

## Ánh xạ port của Service

Service thường có ba khái niệm port cần phân biệt:

- `port`: port mà client sử dụng khi gọi Service.
- `targetPort`: port đích trên endpoint Pod. Có thể là số hoặc tên port của container.
- `nodePort`: port mở trên node khi dùng Service type `NodePort` hoặc `LoadBalancer` theo cấu hình phù hợp.

Ví dụ:

```yaml
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: 8080
```

Client gọi `catalog-api:80`; lưu lượng được chuyển đến port `8080` trên Pod. Nếu `targetPort` là tên, tên đó phải khớp với một container port được khai báo trong Pod template. Ứng dụng cũng phải thực sự lắng nghe trên port tương ứng và interface phù hợp.

Trường `containerPort` trong Pod spec chủ yếu mô tả port của container; khai báo nó không tự mở socket hoặc cấu hình firewall. Nếu Service có endpoint nhưng kết nối vẫn thất bại, hãy kiểm tra port đích, giao thức, tiến trình ứng dụng và chính sách mạng.

## DNS và địa chỉ truy cập ổn định

Với Service thông thường có ClusterIP, DNS trong cluster tạo tên ổn định dựa trên tên Service và namespace. Pod trong cùng namespace có thể gọi bằng tên ngắn như `catalog-api`; Pod ở namespace khác có thể dùng tên đầy đủ hơn:

```text
catalog-api.production.svc.cluster.local
```

Tên miền đầy đủ có dạng `<service>.<namespace>.svc.<cluster-domain>`. `cluster.local` là cluster domain mặc định phổ biến, nhưng cluster có thể cấu hình domain khác.

Client nên dùng DNS hoặc ClusterIP của Service thay vì lưu IP Pod. ClusterIP đại diện cho Service; EndpointSlice cho biết những backend hiện tại. Khi Pod được tạo lại và IP thay đổi, client vẫn truy cập cùng tên Service.

## Khi nào Service không có selector?

Service có thể không khai báo selector khi backend không phải Pod được chọn tự động trong cluster, hoặc khi một hệ thống bên ngoài quản lý danh sách endpoint. Trong trường hợp này, Kubernetes không tự tạo EndpointSlice từ label Pod cho Service đó. Người vận hành hoặc controller bên ngoài phải cung cấp EndpointSlice phù hợp, với label `kubernetes.io/service-name` để liên kết nó với Service.

Mô hình không selector hữu ích khi muốn giữ một tên Service ổn định cho dịch vụ bên ngoài hoặc khi endpoint được quản lý qua một cơ chế riêng. Nó đòi hỏi quy trình cập nhật endpoint chính xác; nếu danh sách endpoint cũ không được cập nhật, Service có thể gửi lưu lượng đến địa chỉ không còn hợp lệ.

Với workload Pod thông thường, nên dùng selector để Kubernetes tự đồng bộ endpoint theo label và trạng thái Pod.

## Thay đổi replica và rollout ảnh hưởng đến Service ra sao?

Service không cần biết replica count của Deployment. Nó chọn tập Pod khớp selector ở thời điểm hiện tại.

- Khi scale từ ba lên năm replica, Pod mới được tạo. Sau khi chúng mang label phù hợp và Ready, endpoint được bổ sung.
- Khi scale từ năm xuống hai, Pod bị xóa dần; endpoint tương ứng được loại khỏi tập backend theo vòng đời Pod.
- Khi rollout image, ReplicaSet mới tạo Pod mới. Nếu label ổn định, cả Pod cũ và mới đều có thể là backend trong giai đoạn chuyển tiếp khi Ready.
- Khi một Pod không còn Ready, endpoint của Pod đó không còn được coi là backend sẵn sàng thông thường.

Điều này hỗ trợ rollout liên tục mà không cần client cập nhật địa chỉ Pod. Tuy nhiên, ứng dụng vẫn cần xử lý kết nối đang mở, shutdown graceful và tương thích giữa các phiên bản trong giai đoạn chạy song song.

## Chẩn đoán khi Service không tìm thấy backend

Nếu client không truy cập được Service, cần xác định vấn đề nằm ở selector, endpoint, port, readiness, DNS hay mạng. Bắt đầu bằng các lệnh sau:

```bash
# Xem Service và selector
kubectl get service catalog-api -n production -o yaml

# Xem label trên các Pod trong namespace
kubectl get pods -n production --show-labels

# Lọc Pod bằng đúng các label mà Service yêu cầu
kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog,app.kubernetes.io/component=api

# Xem EndpointSlice gắn với Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Xem trạng thái và sự kiện của Pod
kubectl describe pod <pod-name> -n production
```

Một số tình huống phổ biến:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Service không có EndpointSlice hoặc không có endpoint | Selector không khớp label Pod, Service và Pod ở khác namespace, hoặc chưa có Pod phù hợp. |
| Pod được chọn nhưng endpoint chưa Ready | Readiness probe thất bại, container chưa sẵn sàng hoặc Pod đang trong quá trình khởi động/termination. |
| Endpoint có địa chỉ nhưng kết nối thất bại | Sai `port`/`targetPort`, ứng dụng không lắng nghe, sai giao thức hoặc NetworkPolicy chặn lưu lượng. |
| Chỉ một số replica nhận traffic | Một số Pod không Ready, label khác nhau hoặc endpoint bị loại theo trạng thái. |
| Service DNS không phân giải | Kiểm tra tên Service, namespace, CoreDNS và cấu hình DNS của Pod client. |
| Service gửi traffic đến nhầm workload | Selector quá rộng hoặc dùng label chung bị nhiều ứng dụng khác tái sử dụng. |

Để kiểm tra DNS từ trong cluster, có thể chạy một Pod chẩn đoán có công cụ DNS phù hợp rồi truy vấn tên Service. Ví dụ:

```bash
kubectl run dns-check \
  --namespace production \
  --image=busybox:1.36 \
  --restart=Never \
  --rm -it \
  -- nslookup catalog-api.production.svc.cluster.local
```

Image chẩn đoán cần được phép tải từ registry của cluster. Nếu môi trường không cho phép tạo Pod tạm, dùng một Pod công cụ đã được phê duyệt trong namespace.

## Nguyên tắc thiết kế selector an toàn

Khi thiết kế label và selector cho ứng dụng, nên áp dụng các nguyên tắc sau:

1. **Dùng label có ý nghĩa và ổn định.** Ưu tiên tên ứng dụng, thành phần và instance thay vì giá trị tạm thời.
2. **Đồng bộ label giữa Pod template và Service.** Kiểm tra chính xác key/value trước khi triển khai.
3. **Giữ selector đủ hẹp.** Tránh selector chỉ dựa trên label chung như `app: api` nếu nhiều workload không liên quan có thể dùng cùng giá trị.
4. **Không ghim Service vào một phiên bản ngoài chủ đích.** Dùng label phiên bản trong selector chỉ khi muốn phân luồng rõ ràng, ví dụ canary hoặc blue/green.
5. **Để readiness phản ánh khả năng nhận traffic.** Pod chạy nhưng chưa sẵn sàng không nên được xem là backend phục vụ.
6. **Kiểm tra EndpointSlice sau thay đổi.** Xác minh địa chỉ, port và điều kiện endpoint khi rollout hoặc thay đổi label.
7. **Quản lý namespace nhất quán.** Service chỉ chọn Pod trong namespace của nó; không thể dùng selector để gom Pod từ namespace khác.

## Ghi nhớ

Service cung cấp điểm truy cập ổn định cho client; selector của Service chọn Pod bằng cách so khớp các cặp label key/value trong cùng namespace. Kubernetes duy trì EndpointSlice theo tập Pod phù hợp và trạng thái sẵn sàng, nhờ đó endpoint thay đổi tự động khi scale, rollout, Pod mất Ready hoặc bị xóa.

Hãy thiết kế label ổn định, selector đủ cụ thể, ánh xạ port chính xác và readiness probe phù hợp. Khi Service không nhận được traffic, kiểm tra selector, label Pod, EndpointSlice, readiness, port, DNS và NetworkPolicy theo từng lớp để tìm đúng nguyên nhân.
