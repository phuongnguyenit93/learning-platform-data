# Cấp cấu hình qua biến môi trường, tệp hoặc dịch vụ cấu hình

## 1. Vì sao cần tách cấu hình khỏi image ứng dụng?

Một image container nên có thể chạy ở môi trường phát triển, kiểm thử và production mà không cần build lại chỉ vì URL database, mức log hoặc tên dịch vụ thay đổi. Những giá trị này là cấu hình triển khai, phụ thuộc môi trường và thường thay đổi độc lập với mã nguồn.

Một số giá trị còn nhạy cảm, ví dụ mật khẩu database, token truy cập, private key hoặc chứng chỉ. Các giá trị này cần được quản lý như bí mật (secret), với quyền truy cập và vòng đời chặt chẽ hơn cấu hình thông thường.

Trong Kubernetes, workload có thể nhận cấu hình theo ba cách chính:

- **Biến môi trường:** truyền giá trị vào process khi container được tạo. Phù hợp với các giá trị ngắn, đơn giản và ứng dụng đã hỗ trợ đọc environment variables.
- **Tệp được mount:** đưa cấu hình hoặc secret vào filesystem của container. Phù hợp với cấu hình nhiều dòng, định dạng YAML/JSON, chứng chỉ và ứng dụng đọc cấu hình từ file.
- **Dịch vụ cấu hình bên ngoài:** ứng dụng truy vấn một endpoint hoặc SDK để lấy cấu hình trong lúc khởi động hay khi chạy. Phù hợp khi cần quản lý tập trung, phân phối theo phiên bản, cập nhật động hoặc tích hợp với hệ thống quản lý cấu hình/secret chuyên dụng.

Kubernetes cung cấp ConfigMap và Secret để lưu và phân phối dữ liệu cấu hình cơ bản. Một dịch vụ cấu hình tập trung hoặc secret manager bên ngoài là thành phần bổ sung do tổ chức triển khai; nó không tự xuất hiện chỉ vì cluster có Kubernetes.

## 2. Chọn cách cấp cấu hình phù hợp

| Cách cấp | Cơ chế | Ưu điểm | Giới hạn cần tính đến |
|---|---|---|---|
| Biến môi trường | `env`, `envFrom`, `configMapKeyRef`, `secretKeyRef` | Đơn giản, dễ tích hợp với process và manifest | Giá trị được chụp tại thời điểm tạo container; thay đổi thường cần tạo lại Pod |
| Tệp mount | ConfigMap/Secret volume hoặc volume do CSI cung cấp | Giữ cấu trúc file, phù hợp chứng chỉ và cấu hình nhiều dòng | Ứng dụng phải đọc file; cập nhật có độ trễ và cần cơ chế reload |
| Dịch vụ cấu hình | Ứng dụng gọi API/SDK, nhận cấu hình từ hệ thống bên ngoài | Có thể tập trung quản lý, phân quyền, version và refresh | Thêm dependency mạng, xác thực, cache, timeout và xử lý khi dịch vụ không sẵn sàng |

Có thể kết hợp nhiều cách trong cùng workload. Ví dụ, `LOG_LEVEL` được cấp qua biến môi trường, file `application.yaml` được mount từ ConfigMap và chứng chỉ database được mount từ Secret hoặc external secret provider.

Cần phân biệt **cấu hình** với **bí mật**. Cấu hình không nhạy cảm như tên queue, feature flag hoặc mức log có thể lưu trong ConfigMap. Mật khẩu, token và private key phải được bảo vệ như Secret hoặc quản lý trong secret manager. Không đưa secret vào ConfigMap, image, command line hay log chỉ vì ứng dụng đang cần một chuỗi ký tự.

## 3. ConfigMap và Secret trong Kubernetes

### ConfigMap

ConfigMap lưu dữ liệu cấu hình không nhạy cảm dưới dạng key/value hoặc nội dung file. Nó là object namespaced; Pod tham chiếu ConfigMap trong cùng namespace.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: production
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
  application.yaml: |
    server:
      port: 8080
    database:
      host: orders-db.production.svc
      port: 5432
    retry:
      maxAttempts: 4
      backoffMs: 250
```

Các key trong `data` chứa chuỗi UTF-8. ConfigMap cũng có trường `binaryData` cho nội dung nhị phân đã mã hóa Base64. ConfigMap phù hợp với dữ liệu cấu hình có thể công khai cho người có quyền đọc namespace; nó không phải kho bí mật.

### Secret

Secret lưu dữ liệu nhạy cảm như password, token hoặc chứng chỉ. Dữ liệu trong trường `data` được biểu diễn dưới dạng Base64; Base64 chỉ là cách mã hóa biểu diễn, không phải mã hóa bảo mật.

Có thể dùng `stringData` khi tạo Secret để cung cấp chuỗi rõ; API server chuyển dữ liệu sang dạng lưu trữ phù hợp. `stringData` là trường ghi thuận tiện, không phải nơi để đọc lại giá trị sau khi lưu.

Ví dụ minh họa cấu trúc, giá trị bên dưới là placeholder và không phải thông tin xác thực thật:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
  namespace: production
type: Opaque
stringData:
  username: REPLACE_WITH_USERNAME
  password: REPLACE_WITH_PASSWORD
```

Một số Secret type phổ biến:

| Type | Mục đích |
|---|---|
| `Opaque` | Dữ liệu tùy ý như username, password hoặc token |
| `kubernetes.io/tls` | Chứa `tls.crt` và `tls.key` cho chứng chỉ TLS |
| `kubernetes.io/dockerconfigjson` | Thông tin xác thực registry container |

Không commit Secret chứa giá trị thật vào Git. Trong môi trường production, hãy tạo hoặc đồng bộ Secret từ pipeline có kiểm soát, hệ thống quản lý bí mật hoặc quy trình cấp phát bảo mật. Giới hạn người và workload có quyền đọc Secret.

ConfigMap và Secret thường bị giới hạn kích thước object khoảng 1 MiB. Không dùng chúng để lưu file lớn, bộ dữ liệu hoặc artifact; hãy dùng object storage hay volume phù hợp.

## 4. Cấp cấu hình qua biến môi trường

Biến môi trường phù hợp với cấu hình dạng scalar như URL, port, log level, feature flag và tên profile. Có thể lấy giá trị trực tiếp từ manifest hoặc tham chiếu từng key của ConfigMap/Secret.

Ví dụ Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.4.0
          env:
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: orders-config
                  key: LOG_LEVEL
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: password
```

`configMapKeyRef` và `secretKeyRef` lấy một key cụ thể. Nếu key hoặc object bắt buộc không tồn tại, việc tạo container có thể bị lỗi; trường `optional: true` cho phép workload tiếp tục khi giá trị đó không có. Chỉ dùng optional khi ứng dụng có giá trị mặc định an toàn hoặc biết cách xử lý việc thiếu cấu hình.

### Dùng envFrom

Khi muốn đưa nhiều key vào môi trường của container, có thể dùng `envFrom`:

```yaml
containers:
  - name: api
    image: example/orders-api:1.4.0
    envFrom:
      - configMapRef:
          name: orders-config
          prefix: APP_
      - secretRef:
          name: orders-db
          prefix: DB_
```

Các key của ConfigMap/Secret được đưa vào môi trường với prefix tương ứng. Ví dụ `LOG_LEVEL` thành `APP_LOG_LEVEL`, còn `password` thành `DB_password`. Cần tránh trùng tên biến và kiểm soát rõ biến nào có thể ghi đè giá trị khác.

Ưu điểm của biến môi trường là process đọc được ngay khi khởi động. Nhược điểm là môi trường của process đang chạy không tự thay đổi khi ConfigMap hoặc Secret được sửa. Kubelet không sửa environment variables của container đang chạy. Muốn process nhận giá trị mới, cần tạo container/Pod mới hoặc ứng dụng phải lấy cấu hình qua một cơ chế khác.

Biến môi trường cũng có thể xuất hiện trong dump process, diagnostic endpoint hoặc log nếu ứng dụng in toàn bộ environment. Không đưa secret vào log và hạn chế quyền truy cập vào công cụ debug/exec trong Pod.

## 5. Cấp cấu hình qua file mount

Khi ứng dụng cần file cấu hình có cấu trúc, có thể mount ConfigMap thành volume. Mỗi key có thể trở thành một file; key chứa nội dung nhiều dòng thường dùng làm file YAML, JSON hoặc properties.

Ví dụ Deployment mount `application.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.4.0
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: orders-config
            items:
              - key: application.yaml
                path: application.yaml
```

Container đọc cấu hình tại `/etc/orders/application.yaml`. Có thể mount Secret theo cách tương tự:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db
      items:
        - key: username
          path: username
        - key: password
          path: password
containers:
  - name: api
    image: example/orders-api:1.4.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/orders/db
        readOnly: true
```

Ứng dụng có thể đọc username và password từ hai file trong `/var/run/orders/db`. Với Secret volume, Kubernetes cung cấp nội dung dưới dạng file; quyền file và `defaultMode` cần được cấu hình phù hợp với UID/GID của process. Không đưa file secret vào image hoặc copy sang một vị trí không được bảo vệ.

### Hành vi cập nhật của volume

Khi dữ liệu trong ConfigMap hoặc Secret thay đổi, kubelet có thể cập nhật nội dung volume được mount sau một khoảng trễ. Độ trễ phụ thuộc chu kỳ đồng bộ và cơ chế cache của kubelet. Ứng dụng phải đọc lại file hoặc hỗ trợ reload thì mới sử dụng cấu hình mới.

Có hai ngoại lệ quan trọng:

- Giá trị đã đưa vào environment variables không được cập nhật trong process đang chạy.
- Volume được mount bằng `subPath` không nhận cập nhật tự động từ ConfigMap hoặc Secret.

Vì vậy, nếu ứng dụng cần reload cấu hình, hãy mount cả thư mục hoặc dùng một cơ chế reload rõ ràng. Nếu ứng dụng chỉ đọc file lúc startup, cần rollout Pod sau khi cấu hình thay đổi.

## 6. Lấy cấu hình từ dịch vụ cấu hình bên ngoài

Với hệ thống có nhiều ứng dụng, môi trường và nhóm vận hành, cấu hình có thể được lưu trong dịch vụ tập trung. Ứng dụng kết nối tới dịch vụ này qua API hoặc SDK để lấy cấu hình theo ứng dụng, môi trường, tenant hoặc phiên bản.

Một luồng tổng quát:

```mermaid
sequenceDiagram
    participant App as Container application
    participant K8s as Kubernetes
    participant Config as Configuration service
    participant Secret as Secret manager
    App->>K8s: Đọc endpoint/profile từ env hoặc file
    App->>Config: Xác thực và yêu cầu cấu hình
    Config-->>App: Trả cấu hình theo profile/version
    App->>Secret: Yêu cầu secret hoặc credential
    Secret-->>App: Trả secret được cấp quyền
    App->>App: Kiểm tra và áp dụng cấu hình
```

Dịch vụ cấu hình có thể cung cấp:

- Cấu hình theo môi trường như development, staging và production.
- Cấu hình theo ứng dụng, tenant, region hoặc phiên bản.
- Versioning, audit trail và phê duyệt thay đổi.
- Phân phối thay đổi qua polling, watch, event hoặc push.
- Rollback về phiên bản cấu hình trước.

Secret manager tập trung vào quản lý bí mật, thường có thêm rotation, lease, audit và chính sách cấp credential. Có thể cùng một nền tảng cung cấp cả hai chức năng, nhưng nên giữ ranh giới giữa cấu hình thông thường và bí mật.

### Thiết kế ứng dụng khi phụ thuộc dịch vụ cấu hình

Dịch vụ cấu hình trở thành dependency của ứng dụng. Cần quyết định rõ:

1. **Lấy cấu hình lúc startup hay runtime:** nếu startup bắt buộc phải có cấu hình, readiness nên phản ánh trạng thái khởi tạo; nếu cho phép chạy với cache, định nghĩa rõ cấu hình mặc định và last-known-good.
2. **Timeout và retry:** đặt timeout hữu hạn, retry có backoff và jitter; tránh để nhiều Pod retry đồng thời gây quá tải dịch vụ cấu hình.
3. **Cache:** cache cấu hình đã xác thực để giảm phụ thuộc mạng; không ghi đè cấu hình đang hoạt động bằng một bản mới chưa parse hoặc validate thành công.
4. **Tính nhất quán:** gắn version hoặc revision vào cấu hình để quan sát Pod nào đang dùng phiên bản nào.
5. **Xác thực:** dùng workload identity, mTLS hoặc token ngắn hạn theo cơ chế của nền tảng; không nhúng credential dài hạn trong image.
6. **Reload an toàn:** parse, kiểm tra schema và tính hợp lệ trước khi áp dụng; nếu cấu hình mới sai, tiếp tục dùng last-known-good và phát cảnh báo.

Nếu dịch vụ cấu hình ngừng hoạt động, ứng dụng có thể tiếp tục với cấu hình cache, chạy ở chế độ suy giảm hoặc không thể khởi động. Hành vi phải được thiết kế trước; không nên để một timeout vô hạn khiến container treo trong startup.

## 7. Chọn cách cấp cho từng loại dữ liệu

| Dữ liệu | Cách phù hợp thường gặp | Lý do |
|---|---|---|
| Log level, feature flag đơn giản | Environment variable hoặc ConfigMap file | Dễ triển khai, ít nhạy cảm |
| File cấu hình YAML/JSON nhiều dòng | ConfigMap volume | Giữ cấu trúc và dễ kiểm tra |
| Database password, API token | Secret volume, Secret reference hoặc external secret manager | Cần kiểm soát truy cập và rotation |
| TLS certificate/private key | Secret volume hoặc CSI secret store | Ứng dụng thường cần file certificate/key |
| Cấu hình thay đổi thường xuyên theo tenant | External configuration service | Cần phân phối và versioning tập trung |
| Credential ngắn hạn hoặc cần rotation tự động | External secret manager/workload identity | Tránh lưu credential dài hạn trong manifest |

Không có một cách cấp duy nhất phù hợp cho mọi dữ liệu. Chọn theo định dạng, tần suất thay đổi, yêu cầu reload, độ nhạy cảm và hành vi khi nguồn cấu hình không sẵn sàng.

## 8. Quản lý thay đổi và rollout cấu hình

Một thay đổi cấu hình có thể làm thay đổi hành vi ứng dụng giống như thay đổi image. Cần quản lý nó như một phần của release:

- Lưu cấu hình không nhạy cảm trong Git hoặc hệ thống quản lý cấu hình có review.
- Lưu secret trong secret manager hoặc quy trình phát hành bảo mật; không commit giá trị thật.
- Gắn version/revision vào cấu hình và ghi nhận phiên bản mà ứng dụng đang dùng.
- Validate cấu hình trước khi rollout: schema, kiểu dữ liệu, URL, port, giới hạn và dependency.
- Triển khai theo từng nhóm Pod hoặc canary nếu thay đổi có ảnh hưởng lớn.
- Có khả năng rollback về cấu hình đã biết là tốt.

### ConfigMap/Secret immutable và versioned name

Kubernetes hỗ trợ `immutable: true` cho ConfigMap và Secret. Khi đặt immutable, dữ liệu không thể được sửa; muốn thay đổi phải tạo object mới. Có thể đặt tên theo version, ví dụ `orders-config-v4`, rồi cập nhật Pod template để tham chiếu tên mới.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v4
  namespace: production
immutable: true
data:
  LOG_LEVEL: "info"
  application.yaml: |
    server:
      port: 8080
```

Khi cập nhật Deployment để dùng `orders-config-v4`, Pod template thay đổi và Deployment tạo rollout mới. Cách này làm cấu hình gắn rõ với phiên bản workload, dễ kiểm tra và rollback. Cần có quy trình dọn các object version cũ sau khi xác nhận không còn Pod nào tham chiếu.

Nếu dùng tên ConfigMap cố định và sửa nội dung, Deployment không tự động rollout chỉ vì dữ liệu ConfigMap thay đổi. Có thể dùng annotation checksum trong Pod template hoặc một controller reload chuyên dụng để kích hoạt rollout. Với Secret, cũng cần quy trình tương tự để tránh Pod mới và cũ dùng credential khác nhau ngoài dự kiến.

## 9. Bảo mật cấu hình và bí mật

Secret là API object nhạy cảm nhưng không tự động giải quyết toàn bộ bảo mật. Cần bảo vệ từ lúc tạo, lưu, phân phối, sử dụng tới thu hồi:

- **RBAC least privilege:** chỉ cấp quyền đọc Secret cho service account và người vận hành thực sự cần. Quyền tạo Pod trong namespace cũng cần kiểm soát vì người có thể tạo Pod thường có cách khiến Pod đọc Secret trong namespace đó.
- **Encryption at rest:** cấu hình mã hóa dữ liệu Secret trong etcd bằng cơ chế encryption at rest/KMS của cluster. Không mặc định coi Base64 là mã hóa.
- **Audit:** theo dõi ai tạo, sửa, đọc hoặc xóa Secret và ai triển khai workload có tham chiếu Secret.
- **Không lộ giá trị:** không in environment, Secret YAML, token, password hoặc private key vào log, CI output, shell history hay ticket.
- **Rotation:** đặt thời hạn credential, quy trình phát hành credential mới, cập nhật workload và thu hồi credential cũ.
- **Workload identity:** ưu tiên cấp quyền theo danh tính workload và credential ngắn hạn thay vì dùng một key dùng chung lâu dài.
- **Phân tách môi trường:** không tái sử dụng secret production trong development hoặc staging.
- **File permissions:** mount read-only khi phù hợp, giới hạn UID/GID và chỉ cấp quyền đọc cho process cần dùng.

Kubernetes Secret volume được quản lý như dữ liệu nhạy cảm và không nên xem như một thư mục thông thường. Nếu dùng external secret manager hoặc CSI Secrets Store Driver, xác minh cơ chế xác thực, quyền truy cập node/workload, đồng bộ, rotation và cách dữ liệu được lưu trên node.

## 10. Chẩn đoán khi ứng dụng không nhận được cấu hình

Đi từ nguồn cấu hình tới process đang chạy:

### Bước 1: Xác minh object tồn tại

```bash
# Chỉ xem tên và trạng thái object, tránh in dữ liệu Secret
kubectl get configmap orders-config -n production
kubectl get secret orders-db -n production

# Xem Pod và trạng thái container
kubectl get pods -n production -l app=orders-api -o wide
```

Với Secret, không dùng lệnh xuất toàn bộ YAML vào terminal hoặc log dùng chung. Nếu cần xác minh key, dùng công cụ kiểm tra metadata/key names có kiểm soát, không in giá trị.

### Bước 2: Kiểm tra tham chiếu trong Pod template

```bash
# Kiểm tra cấu hình tham chiếu trong Deployment
kubectl describe deployment orders-api -n production

# Xem Pod events để tìm lỗi thiếu ConfigMap/Secret hoặc key
kubectl describe pod <pod-name> -n production
```

Kiểm tra namespace, tên object, tên key, `env`, `envFrom`, volume, `items` và mount path. Pod có thể ở trạng thái `CreateContainerConfigError` nếu object hoặc key bắt buộc không tồn tại.

### Bước 3: Kiểm tra giá trị trong container theo cách an toàn

Với cấu hình không nhạy cảm, có thể kiểm tra biến môi trường hoặc file đã mount. Với Secret, chỉ xác minh file tồn tại, quyền và metadata; không `cat` giá trị ra terminal chia sẻ.

```bash
# Kiểm tra file cấu hình không nhạy cảm
kubectl exec -n production <pod-name> -- ls -l /etc/orders

# Kiểm tra process có nhìn thấy biến không nhạy cảm
kubectl exec -n production <pod-name> -- printenv LOG_LEVEL
```

### Bước 4: Kiểm tra cập nhật và reload

Nếu ConfigMap/Secret đã đổi nhưng ứng dụng vẫn dùng giá trị cũ, xác định cách cấp:

- Environment variable: tạo Pod mới để process nhận giá trị mới.
- Volume mount: kiểm tra kubelet đã cập nhật projection chưa và ứng dụng có đọc lại file không.
- `subPath`: cập nhật object không tự cập nhật file mount qua subPath.
- External config service: kiểm tra kết nối, xác thực, version, cache, polling/watch và lỗi parse.

### Bước 5: Kiểm tra lỗi nguồn ngoài

Nếu dùng dịch vụ cấu hình hoặc secret manager, kiểm tra DNS, network policy, TLS, service account/workload identity, token expiry, rate limit, timeout và log phía provider. Không đưa token hoặc response chứa secret vào log khi bật debug.

## 11. Triệu chứng thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `CreateContainerConfigError` | Thiếu ConfigMap/Secret hoặc key bắt buộc | Pod events, namespace, object name và key |
| Ứng dụng dùng giá trị cũ sau khi sửa ConfigMap | Giá trị lấy qua env hoặc ứng dụng chưa reload file | Pod creation time, volume projection, reload logic |
| File mount không đổi | Mount qua `subPath`, kubelet chưa đồng bộ hoặc ứng dụng giữ file cũ | Pod volumeMount, kubelet sync và cách process mở file |
| Container khởi động nhưng thiếu biến | Sai key, `envFrom`/prefix hoặc nguồn optional không tồn tại | Deployment spec và process environment |
| Không đọc được Secret file | UID/GID, mode hoặc security context không phù hợp | Volume mode, `defaultMode`, `fsGroup` và quyền process |
| Một số Pod dùng config khác phiên bản | Rollout chưa hoàn tất hoặc các Pod tham chiếu object/version khác nhau | Pod template, ReplicaSet, config version |
| Không lấy được cấu hình ngoài | DNS, egress, TLS, auth hoặc provider unavailable | NetworkPolicy, logs, identity và provider health |
| Credential hết hạn sau một thời gian | Chưa có rotation/reload hoặc client giữ credential cũ | Secret version, rotation schedule và app reload |

## 12. Tình huống thực hành: đổi cấu hình database an toàn

Dịch vụ `orders-api` chạy ba replica. Ban đầu các Pod đọc database endpoint và log level từ ConfigMap, còn username/password lấy từ Secret. Nhóm vận hành cần chuyển database sang endpoint mới và xoay password.

Một quy trình có kiểm soát:

1. Tạo phiên bản ConfigMap mới với endpoint database mới; validate hostname, port và profile.
2. Phát hành credential mới qua secret manager hoặc quy trình bảo mật; cập nhật Secret/version mà workload sẽ tham chiếu.
3. Đảm bảo database chấp nhận credential mới trong giai đoạn chuyển đổi; nếu có thể, duy trì cả credential cũ và mới trong khoảng overlap.
4. Cập nhật Pod template để tham chiếu ConfigMap/Secret version mới hoặc kích hoạt rollout có kiểm soát.
5. Theo dõi readiness, kết nối database, tỷ lệ lỗi, latency và log của từng replica.
6. Khi tất cả Pod mới hoạt động ổn định, thu hồi credential cũ.
7. Giữ khả năng rollback theo kế hoạch; không rollback về credential đã bị thu hồi hoặc endpoint không còn hợp lệ.

Nếu ứng dụng đọc cấu hình từ file và hỗ trợ reload, có thể cập nhật mà không cần restart toàn bộ Pod, nhưng phải xác minh ứng dụng áp dụng cấu hình nguyên tử và xử lý lỗi. Với biến môi trường, rollout Pod là cách phổ biến để process nhận giá trị mới.

## 13. Nguyên tắc thiết kế

- Đưa cấu hình theo môi trường ra khỏi image; cùng image nên có thể chạy ở nhiều môi trường.
- Chọn env cho giá trị ngắn, file cho cấu trúc nhiều dòng và dịch vụ ngoài cho nhu cầu tập trung/version/refresh.
- Dùng ConfigMap cho dữ liệu không nhạy cảm và Secret/secret manager cho credential.
- Xác định rõ thứ tự ưu tiên giữa default trong ứng dụng, file, environment và dịch vụ cấu hình; tránh hai nguồn cùng điều khiển một giá trị mà không có quy tắc.
- Validate cấu hình trước khi áp dụng; không thay cấu hình đang hoạt động bằng nội dung lỗi.
- Quy định hành vi khi nguồn cấu hình không sẵn sàng: fail fast, dùng cache hay chế độ suy giảm.
- Version hóa cấu hình, quan sát version đang chạy và có quy trình rollback.
- Không in hoặc commit secret; giới hạn RBAC, bật encryption at rest và xoay credential.
- Thiết kế reload rõ ràng: env cần Pod mới, volume cần ứng dụng đọc lại, external service cần refresh/cache.
- Giám sát lỗi parse, thiếu key, tuổi của cấu hình, lần refresh cuối, version và lỗi xác thực.

## 14. Tự kiểm tra

1. Khi nào nên cấp cấu hình qua environment variable, khi nào nên mount file?
2. ConfigMap và Secret khác nhau về mục đích và cách bảo vệ dữ liệu như thế nào?
3. Vì sao thay ConfigMap không làm environment variable trong container đang chạy đổi theo?
4. ConfigMap/Secret volume có tự làm ứng dụng nạp cấu hình mới ngay lập tức không?
5. Vì sao file mount qua `subPath` không nhận cập nhật tự động?
6. Dịch vụ cấu hình ngoài mang lại lợi ích gì và tạo thêm dependency nào?
7. Vì sao Base64 trong Secret không được xem là mã hóa bảo mật?
8. Người có quyền tạo Pod trong namespace có thể tạo rủi ro gì đối với Secret?
9. Khi credential được xoay, vì sao cần giai đoạn overlap và quan sát trước khi thu hồi giá trị cũ?
10. Nếu provider cấu hình ngừng hoạt động, ứng dụng nên xử lý cache, timeout và readiness như thế nào?

**Gợi ý trả lời:**

1. Environment variable phù hợp với giá trị ngắn được đọc khi process khởi động; file phù hợp cấu hình có cấu trúc, chứng chỉ hoặc nội dung nhiều dòng.
2. ConfigMap lưu cấu hình không nhạy cảm. Secret dành cho dữ liệu nhạy cảm và cần RBAC chặt, encryption at rest, audit và rotation.
3. Environment variables được gán khi container được tạo; process đang chạy không nhận bản cập nhật từ Kubernetes.
4. Kubelet cập nhật volume projection sau một khoảng trễ, nhưng ứng dụng phải đọc lại/reload file. Không có reload thì process vẫn dùng cấu hình cũ.
5. `subPath` mount một file hoặc thư mục con theo cơ chế không theo dõi cập nhật projection của nguồn ConfigMap/Secret.
6. Dịch vụ ngoài hỗ trợ tập trung, versioning, audit và refresh; đổi lại ứng dụng phụ thuộc mạng, xác thực, cache và tính sẵn sàng của provider.
7. Base64 chỉ chuyển đổi cách biểu diễn dữ liệu; người có dữ liệu có thể decode mà không cần key bí mật.
8. Người tạo Pod có thể khai báo Pod mount Secret cùng namespace và đọc nội dung qua process; vì vậy quyền tạo Pod cũng cần được kiểm soát.
9. Overlap giúp replica cũ và mới có thời gian chuyển sang credential mới mà không gây gián đoạn; chỉ thu hồi credential cũ sau khi xác nhận không còn workload sử dụng.
10. Đặt timeout/retry hữu hạn, cache bản cấu hình đã validate, quyết định dùng last-known-good hay fail startup, và để readiness phản ánh khả năng phục vụ thực tế.
