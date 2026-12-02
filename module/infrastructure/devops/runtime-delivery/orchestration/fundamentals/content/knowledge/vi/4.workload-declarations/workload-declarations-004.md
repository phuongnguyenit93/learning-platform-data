# Khai báo image, lệnh khởi động, cấu hình và tài nguyên cần dùng

Một Pod chỉ có thể chạy đúng khi Kubernetes biết cần tải image nào, khởi chạy tiến trình bằng lệnh gì, cung cấp cấu hình nào và workload cần bao nhiêu tài nguyên. Những thông tin này được khai báo trong Pod template của các workload như Deployment, StatefulSet, DaemonSet hoặc Job. Controller sử dụng template để tạo Pod; scheduler dùng yêu cầu tài nguyên và các ràng buộc để chọn node; kubelet cùng container runtime thực thi cấu hình trên node được chọn.

Khai báo workload vì thế là hợp đồng giữa ứng dụng và cluster. Ứng dụng mô tả điều kiện cần để chạy; nền tảng dựa trên mô tả đó để lập lịch, chuẩn bị môi trường, khởi chạy container và theo dõi trạng thái. Khai báo rõ ràng giúp môi trường phát triển, kiểm thử và production nhất quán hơn, đồng thời giúp người vận hành hiểu vì sao một Pod không thể khởi chạy hoặc không đạt hiệu năng mong muốn.

Trong module **DevOps Orchestration Fundamentals**, người học sử dụng các khai báo này để điều phối container theo trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload trên cluster Kubernetes. Bài học tập trung vào image, lệnh khởi động, cấu hình ứng dụng và tài nguyên mà mỗi workload cần để vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn và khai báo container image có thể truy vết, hiểu cách Kubernetes tải image.
- Phân biệt `command` và `args`, đồng thời xác định khi nào cần ghi đè lệnh mặc định trong image.
- Cấp cấu hình cho container qua `env`, ConfigMap, Secret và volume mount.
- Khai báo CPU, bộ nhớ và ephemeral storage bằng `requests` và `limits`.
- Đọc manifest và các trạng thái Pod để phát hiện lỗi image, lệnh, cấu hình hoặc tài nguyên.

## 1. Khai báo container image

Trường `image` xác định artifact mà container runtime cần chạy. Image thường được tạo từ mã nguồn và dependency trong quy trình build, sau đó đẩy lên registry như Docker Hub hoặc registry riêng của tổ chức.

Một image reference thường có dạng:

```text
registry.example.com/team/catalog:2.1.0
```

Trong đó:

- `registry.example.com` là địa chỉ registry.
- `team/catalog` là đường dẫn repository và tên image.
- `2.1.0` là tag dùng để nhận diện phiên bản.

Nếu không ghi registry, công cụ/container runtime sẽ áp dụng quy tắc mặc định tương ứng; trong hệ thống thực tế nên ghi rõ registry để tránh nhầm nguồn image. Tag giúp con người nhận biết phiên bản, nhưng tag có thể bị trỏ sang nội dung khác nếu registry cho phép ghi đè. Với workload cần tái lập chính xác, có thể tham chiếu image bằng digest, ví dụ `catalog@sha256:...`, vì digest gắn với nội dung image cụ thể.

Nên phát hành image theo phiên bản bất biến hoặc digest, liên kết được với commit và lần build. Tránh phụ thuộc vào tag thay đổi liên tục như `latest` trong production vì cùng một manifest có thể tải nội dung khác nhau ở những thời điểm khác nhau.

### imagePullPolicy

`imagePullPolicy` quy định cách kubelet yêu cầu runtime lấy image:

| Giá trị | Hành vi |
|---|---|
| `IfNotPresent` | Dùng image đã có trên node nếu phù hợp; chỉ tải khi image chưa có |
| `Always` | Yêu cầu kiểm tra registry khi khởi chạy; các layer đã có vẫn có thể được tái sử dụng theo digest |
| `Never` | Không tải image; nếu node không có image phù hợp, container không thể khởi chạy |

Nếu không khai báo, Kubernetes đặt giá trị mặc định dựa trên image reference khi đối tượng được tạo: tag `latest` hoặc không ghi tag thường dẫn đến `Always`; tag khác `latest` hoặc image dùng digest thường dẫn đến `IfNotPresent`. Giá trị mặc định này được gán khi tạo đối tượng và không tự thay đổi chỉ vì người vận hành sửa image tag về sau.

Với registry riêng tư, Pod có thể cần `imagePullSecrets` trỏ đến Secret chứa thông tin xác thực registry. Secret phải tồn tại trong cùng namespace với Pod. Quyền đọc image, kết nối DNS/mạng đến registry và chứng thư TLS cũng có thể ảnh hưởng đến bước tải image.

Các lỗi thường gặp gồm sai tên repository hoặc tag, image chưa được push, thiếu quyền truy cập registry, pull secret sai, chứng thư không được tin cậy hoặc node không thể kết nối đến registry. Các lỗi này thường xuất hiện dưới dạng `ErrImagePull` hoặc `ImagePullBackOff` trong trạng thái container và Events của Pod.

## 2. Khai báo lệnh khởi động với command và args

Container image có thể định nghĩa lệnh mặc định bằng `ENTRYPOINT` và tham số mặc định bằng `CMD` trong Dockerfile. Kubernetes cung cấp hai trường để thay đổi cách khởi chạy container:

- `command` ghi đè `ENTRYPOINT` của image.
- `args` ghi đè `CMD` của image.

Nếu không khai báo hai trường này, runtime sử dụng mặc định đã đóng gói trong image. Nếu chỉ khai báo `args`, `ENTRYPOINT` của image vẫn được dùng nhưng các tham số `CMD` mặc định bị thay thế. Nếu khai báo `command`, lệnh mặc định của image bị thay thế; khi cần tham số, hãy khai báo thêm `args`.

Ví dụ image có cấu hình tương đương:

```dockerfile
ENTRYPOINT ["/app/catalog"]
CMD ["--port=8080"]
```

Pod có thể chỉ thay đổi tham số:

```yaml
containers:
  - name: catalog
    image: registry.example.com/shop/catalog:2.1.0
    args: ["--port=9090", "--log-level=info"]
```

Khi đó tiến trình được khởi chạy với executable `/app/catalog` và hai tham số mới. Nếu muốn thay cả executable và tham số:

```yaml
containers:
  - name: catalog
    image: registry.example.com/shop/catalog:2.1.0
    command: ["/bin/catalog-worker"]
    args: ["--queue=orders", "--concurrency=4"]
```

`command` và `args` nên được viết dưới dạng mảng các phần tử. Kubernetes không tự diễn giải chuỗi này như một lệnh shell. Nếu thật sự cần pipe, redirect hoặc biến shell, phải gọi shell một cách tường minh, ví dụ:

```yaml
command: ["/bin/sh", "-c"]
args: ["exec /app/catalog --port=${PORT}"]
```

Tuy nhiên, nên dùng executable và tham số trực tiếp khi có thể. Cách này tránh khác biệt giữa shell, giảm lỗi escape và giúp tiến trình chính nhận tín hiệu dừng đúng cách. Lệnh cũng cần tồn tại trong image, có quyền thực thi và tương thích với kiến trúc hệ điều hành của node.

Trường `workingDir` đặt thư mục làm việc của tiến trình trong container. Nếu không khai báo, image có thể cung cấp thư mục mặc định; đường dẫn được chỉ định cần hợp lệ và tiến trình phải có quyền truy cập. Nếu ứng dụng dựa vào đường dẫn tương đối, hãy kiểm tra `workingDir` cùng với các volume mount.

## 3. Cấp cấu hình cho ứng dụng

Cấu hình thay đổi theo môi trường nên được tách khỏi image khi phù hợp. Ví dụ, cùng một image có thể kết nối đến các endpoint database khác nhau ở development, staging và production. Kubernetes cung cấp nhiều cách đưa dữ liệu cấu hình vào container.

### Biến môi trường với env

Trường `env` khai báo từng biến môi trường cho container:

```yaml
env:
  - name: APP_MODE
    value: "production"
  - name: HTTP_PORT
    value: "8080"
  - name: FEATURE_CHECKOUT_V2
    value: "true"
```

Giá trị biến môi trường là chuỗi. Ứng dụng cần tự chuyển đổi sang số, boolean hoặc kiểu dữ liệu phù hợp. Tránh đặt mật khẩu, token hoặc private key trực tiếp trong manifest được lưu trong Git vì chúng có thể bị lộ qua repository, log hoặc quyền đọc API.

### ConfigMap cho cấu hình không bí mật

**ConfigMap** lưu dữ liệu cấu hình không nhạy cảm, chẳng hạn tên môi trường, endpoint dịch vụ, feature flag hoặc tệp cấu hình. ConfigMap có thể được đưa vào container dưới dạng biến môi trường hoặc mount thành file.

Tạo ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  FEATURE_CHECKOUT_V2: "true"
```

Đưa toàn bộ key của ConfigMap vào biến môi trường bằng `envFrom`:

```yaml
envFrom:
  - configMapRef:
      name: catalog-config
```

Hoặc chỉ lấy một key bằng `configMapKeyRef`:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: catalog-config
        key: LOG_LEVEL
```

Nếu cần cung cấp cấu hình dạng file, có thể mount ConfigMap thành volume:

Đặt `volumes` và `containers` trong `spec` của Pod template:

```yaml
spec:
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.1.0
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
```

Mỗi key sẽ được biểu diễn thành một file trong thư mục mount, trừ khi khai báo `items` để chọn hoặc đổi tên key. Ứng dụng có thể đọc cấu hình từ `/etc/catalog`.

### Secret cho dữ liệu nhạy cảm

**Secret** dùng để cung cấp dữ liệu nhạy cảm như mật khẩu, token hoặc chứng thư. Secret có thể được tham chiếu từng key bằng `secretKeyRef`, đưa vào môi trường qua `envFrom.secretRef` hoặc mount thành file. Ví dụ tham chiếu một key đã tồn tại:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: catalog-credentials
        key: database-password
```

Trong ví dụ này, Secret `catalog-credentials` phải được tạo trước trong cùng namespace. Secret giúp quản lý và phân quyền truy cập dữ liệu nhạy cảm qua API Kubernetes, nhưng giá trị trong manifest YAML thường được biểu diễn bằng Base64; Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật. Cần giới hạn RBAC, bật encryption at rest cho dữ liệu Secret trong etcd theo yêu cầu, tránh in secret ra log và cân nhắc tích hợp hệ thống quản lý secret chuyên dụng.

### env và envFrom phối hợp

`envFrom` thuận tiện khi muốn đưa nhiều key từ ConfigMap hoặc Secret vào môi trường. `env` hữu ích khi cần đặt tên biến khác tên key, chọn một vài giá trị hoặc kết hợp `valueFrom`. Nếu một tên biến xuất hiện ở cả `envFrom` và `env`, giá trị khai báo trực tiếp trong `env` có độ ưu tiên cao hơn. Nên đặt tên rõ ràng và tránh để nhiều nguồn cấu hình ghi đè nhau khó kiểm soát.

Giá trị cấu hình qua biến môi trường được lấy khi container khởi chạy. Nếu ConfigMap hoặc Secret thay đổi, tiến trình đang chạy không tự nhận biến môi trường mới; cần khởi động lại Pod để nạp lại. Với volume mount thông thường, nội dung file được cập nhật sau một khoảng thời gian do cơ chế đồng bộ của kubelet; mount bằng `subPath` không nhận cập nhật tự động. Ứng dụng cũng cần có khả năng đọc lại file nếu muốn áp dụng thay đổi mà không restart.

Ngoài ConfigMap và Secret, Kubernetes hỗ trợ **Downward API** để cung cấp thông tin về Pod/container như tên Pod, namespace, nhãn, annotation hoặc một số trường tài nguyên. Cách này hữu ích khi ứng dụng cần biết metadata của chính workload mà không phải đóng gói cứng vào image.

## 4. Khai báo tài nguyên cần dùng

Scheduler cần biết workload yêu cầu bao nhiêu tài nguyên để chọn node. Kubernetes cho phép khai báo `resources.requests` và `resources.limits` cho từng container.

- **Request** là lượng tài nguyên Kubernetes dùng trong tính toán lập lịch. Scheduler xét tổng request của các Pod so với tài nguyên có thể cấp phát trên node. Request không phải mức sử dụng tối đa; container vẫn có thể dùng nhiều hơn request nếu chưa chạm limit và node có tài nguyên.
- **Limit** là giới hạn sử dụng mà runtime/kernel thực thi theo loại tài nguyên. CPU và memory có cách thực thi khác nhau.

### CPU

CPU được biểu diễn bằng đơn vị core hoặc millicore. `1` tương đương một CPU logic theo cách Kubernetes báo cáo; `100m` tương đương 0,1 CPU. CPU là tài nguyên có thể chia sẻ theo thời gian:

- `requests.cpu` ảnh hưởng đến quyết định scheduling và trọng số chia sẻ CPU khi node có tranh chấp.
- `limits.cpu` giới hạn thời gian CPU mà container có thể sử dụng; khi vượt ngưỡng, container thường bị throttling thay vì bị dừng ngay.

Nếu đặt limit quá thấp, ứng dụng có thể chậm dù node vẫn còn CPU nhàn rỗi, vì container bị giới hạn theo cấu hình của chính nó.

### Memory

Memory thường được biểu diễn bằng byte hoặc đơn vị như `Mi`, `Gi`, `M`, `G`. `Mi` và `Gi` là đơn vị nhị phân; ví dụ `128Mi` tương đương 128 mebibyte.

- `requests.memory` được scheduler dùng để tính khả năng đặt Pod lên node.
- `limits.memory` là giới hạn bộ nhớ của container. Khi container vượt quá giới hạn, cơ chế OOM của kernel có thể kết thúc tiến trình trong container; trạng thái thường thấy là `OOMKilled`.

Khác với CPU, memory không thể điều tiết bằng cách chia nhỏ thời gian sử dụng theo cùng cách. Đặt memory limit quá thấp có thể khiến ứng dụng bị OOMKilled, restart và mất ổn định.

### Ephemeral storage và tài nguyên mở rộng

Container có thể sử dụng dung lượng lưu trữ tạm trên node cho writable layer, log và các dữ liệu tạm khác. Có thể khai báo `requests.ephemeral-storage` và `limits.ephemeral-storage` để mô tả nhu cầu và giới hạn loại tài nguyên này. Dữ liệu trong lớp ghi tạm của container không nên được xem là dữ liệu bền vững; nếu cần tồn tại qua vòng đời Pod, hãy dùng volume phù hợp.

GPU và một số tài nguyên phần cứng mở rộng được khai báo bằng tên tài nguyên do device plugin đăng ký, thường là số nguyên, ví dụ `nvidia.com/gpu: 1`. Việc cấp phát phụ thuộc vào device plugin, node có thiết bị tương ứng và cấu hình cluster.

### Ví dụ requests và limits

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "512Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
    ephemeral-storage: "2Gi"
```

Trong ví dụ, scheduler tính workload cần 0,25 CPU, 256 MiB bộ nhớ và 512 MiB lưu trữ tạm khi chọn node. Runtime áp dụng giới hạn tối đa 1 CPU, 512 MiB bộ nhớ và 2 GiB lưu trữ tạm theo khả năng của nền tảng.

Nếu chỉ khai báo limit mà bỏ request, Kubernetes có thể mặc định request bằng limit khi không có admission policy hoặc LimitRange đặt giá trị mặc định khác. Vì vậy, cần khai báo tường minh cả hai để ý định scheduling và giới hạn thực thi dễ hiểu. Giá trị requests/limits cũng nên được điều chỉnh dựa trên metric và thử tải, thay vì chọn tùy ý.

## 5. Ví dụ hoàn chỉnh: Deployment với image, lệnh, cấu hình và tài nguyên

Ví dụ dưới đây tạo ConfigMap rồi khai báo Deployment cho dịch vụ `catalog`. Secret `catalog-credentials` được giả định đã tồn tại trong cùng namespace và chứa key `database-password`.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  HTTP_PORT: "8080"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      imagePullSecrets:
        - name: private-registry
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          imagePullPolicy: IfNotPresent
          command: ["/app/catalog"]
          args: ["--port=8080", "--log-format=json"]
          workingDir: /app
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          envFrom:
            - configMapRef:
                name: catalog-config
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-credentials
                  key: database-password
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "512Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "2Gi"
```

Một số điều kiện cần chuẩn bị trước khi áp dụng:

- Image `registry.example.com/shop/catalog:2.1.0` phải tồn tại và node phải truy cập được registry.
- Nếu registry yêu cầu xác thực, Secret `private-registry` phải có đúng loại thông tin đăng nhập và nằm trong cùng namespace.
- ConfigMap `catalog-config` được tạo trong cùng manifest trước Deployment.
- Secret `catalog-credentials` phải tồn tại và chứa key `database-password`.
- Image phải có executable `/app/catalog` và chương trình phải hiểu các tham số đã khai báo.
- Hai Pod cần được cluster cấp đủ tài nguyên theo requests; nếu không, một hoặc cả hai Pod có thể ở trạng thái Pending.

`containerPort` mô tả cổng mà ứng dụng lắng nghe trong container. Nó không tự tạo địa chỉ truy cập từ bên ngoài cluster. Muốn các workload khác truy cập ổn định, cần khai báo Service; muốn nhận lưu lượng từ ngoài cluster, cần thêm cơ chế như Ingress, Gateway hoặc LoadBalancer tùy kiến trúc.

## 6. Cách chọn requests và limits phù hợp

Không có một cặp giá trị requests/limits phù hợp cho mọi ứng dụng. Cách chọn nên dựa trên đặc tính workload và dữ liệu đo được:

1. Đo mức sử dụng CPU và memory khi chạy với tải đại diện, gồm cả lúc khởi động và lúc tải tăng.
2. Xác định mức tài nguyên tối thiểu để ứng dụng khởi động và phục vụ ổn định; dùng dữ liệu này để chọn request ban đầu.
3. Đặt limit theo khả năng chịu tải và mục tiêu bảo vệ node. Tránh đặt CPU limit quá thấp khiến ứng dụng bị throttling thường xuyên.
4. Kiểm tra OOMKilled, CPU throttling, restart, latency và số lần Pod Pending sau khi triển khai.
5. Điều chỉnh theo metric thực tế và tải cao điểm, đồng thời phối hợp với quota và chính sách tài nguyên của namespace.

Requests có tác động đến mật độ Pod trên node và khả năng scheduling. Nếu khai báo quá cao, cluster có thể không đặt được workload dù mức sử dụng thực tế thấp. Nếu khai báo quá thấp, nhiều Pod có thể được xếp lên cùng node, gây tranh chấp tài nguyên và giảm hiệu năng.

Kubernetes cũng phân loại QoS class của Pod dựa trên requests và limits của các container. Pod `Guaranteed` cần khai báo cả CPU và memory request bằng limit cho mọi container, bao gồm init container; Pod `BestEffort` không khai báo request/limit; các trường hợp còn lại thường là `Burstable`. QoS class có ảnh hưởng đến thứ tự xem xét khi node chịu áp lực tài nguyên, nhưng không thay thế việc sizing đúng.

## 7. Kiểm tra và chẩn đoán khai báo workload

Sau khi áp dụng manifest, cần kiểm tra cả cấu hình đã lưu và trạng thái thực tế:

```bash
kubectl apply -f catalog.yaml
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
```

Để xem cấu hình container mà API server đang lưu:

```bash
kubectl get pod <pod-name> -o yaml
```

Để kiểm tra log ứng dụng:

```bash
kubectl logs <pod-name> -c catalog
kubectl logs <pod-name> -c catalog --previous
```

Nếu cluster có Metrics Server, `kubectl top` giúp xem mức sử dụng tài nguyên hiện tại:

```bash
kubectl top pod -l app=catalog
kubectl top node
```

Bảng sau liên kết biểu hiện với phần khai báo cần kiểm tra:

| Biểu hiện | Khả năng liên quan | Cách kiểm tra |
|---|---|---|
| `ImagePullBackOff` hoặc `ErrImagePull` | Image reference, registry, imagePullSecrets, pull policy | `kubectl describe pod`, Events, quyền registry và kết nối mạng |
| Container thoát ngay sau khi khởi chạy | `command`, `args`, `workingDir`, file thực thi hoặc tham số | Exit code, `kubectl logs --previous`, kiểm tra image |
| Ứng dụng chạy nhưng dùng sai endpoint hoặc chế độ | `env`, ConfigMap, Secret, tên key hoặc namespace | `kubectl describe pod`, kiểm tra nguồn cấu hình và log mà không in secret |
| Container không đọc được file cấu hình | Volume mount, đường dẫn, quyền file, ConfigMap/Secret | Pod spec, mount path, Events và quyền truy cập trong container |
| Pod Pending với `Insufficient cpu` hoặc `Insufficient memory` | Requests quá cao so với tài nguyên có thể cấp phát | Events, `kubectl describe node`, quota và requests của các Pod |
| Container bị `OOMKilled` | Memory limit thấp hoặc ứng dụng dùng bộ nhớ tăng bất thường | Container status, metric, log và memory limit |
| CPU throttling, độ trễ tăng | CPU limit thấp hoặc thiếu năng lực node | Metric CPU, throttling và cấu hình requests/limits |
| DiskPressure hoặc ephemeral storage vượt ngưỡng | Log, writable layer hoặc dữ liệu tạm chiếm dung lượng node | Events, dung lượng node và requests/limits ephemeral storage |

Khi kiểm tra cấu hình nhạy cảm, không sao chép giá trị Secret vào ticket hoặc log. Chỉ cần xác nhận tên Secret, key, namespace và quyền tham chiếu; nếu phải xem nội dung, sử dụng quy trình truy cập được kiểm soát.

## 8. Nguyên tắc thiết kế khai báo dễ vận hành

- **Dùng image có thể truy vết:** gắn phiên bản rõ ràng hoặc digest, liên kết với lần build và kết quả kiểm thử.
- **Giữ image nhất quán giữa các môi trường:** thay đổi cấu hình theo môi trường qua ConfigMap, Secret hoặc cơ chế cấu hình phù hợp.
- **Chỉ ghi đè command khi cần:** ưu tiên lệnh mặc định đã được kiểm thử trong image; khi ghi đè, xác nhận executable, tham số và working directory tồn tại.
- **Tách dữ liệu nhạy cảm:** không commit mật khẩu và token vào Git; kiểm soát RBAC và mã hóa dữ liệu Secret khi lưu.
- **Khai báo tài nguyên dựa trên phép đo:** requests phục vụ scheduling, limits bảo vệ node và workload; theo dõi throttling, OOM và áp lực lưu trữ để hiệu chỉnh.
- **Đừng nhầm cổng container với đường truy cập dịch vụ:** dùng Service và cơ chế ingress/gateway phù hợp để cung cấp điểm truy cập.
- **Kiểm tra trạng thái sau phát hành:** xác nhận image đã tải, container đã khởi chạy, Pod Ready và workload đạt số replica mong muốn.

Một manifest tốt không chỉ hợp lệ về cú pháp. Nó phải mô tả đúng cách ứng dụng khởi chạy, nguồn cấu hình, mức tài nguyên cần thiết và các điều kiện để cluster có thể vận hành workload một cách dự đoán được.
