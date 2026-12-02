# Tách image ứng dụng khỏi dữ liệu cấu hình theo môi trường

Một ứng dụng thường chạy ở nhiều môi trường như development, staging và production. Mã nguồn và các thư viện cần thiết có thể giống nhau, nhưng địa chỉ database, endpoint dịch vụ, mức log, giới hạn xử lý và thông tin xác thực thường khác nhau. Nếu đóng gói những giá trị này trực tiếp vào container image, đội ngũ phải build một image riêng cho từng môi trường và dễ phát hành nhầm cấu hình.

Nguyên tắc phù hợp là **xây dựng một image có thể tái sử dụng, sau đó cung cấp cấu hình khi triển khai**. Image chứa mã ứng dụng và dependency; ConfigMap chứa cấu hình không nhạy cảm; Secret hoặc hệ thống quản lý bí mật cung cấp thông tin nhạy cảm; Deployment kết nối các dữ liệu đó với container qua biến môi trường hoặc volume. Nhờ vậy, cùng một artifact có thể đi qua nhiều môi trường mà vẫn giữ được khả năng truy vết và kiểm soát phát hành.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu cách cluster quản lý workload, vòng đời và cấu hình khi triển khai. Bài học này giải thích cách tách image khỏi dữ liệu cấu hình theo môi trường bằng các đối tượng Kubernetes, cách cập nhật cấu hình an toàn và cách bảo vệ thông tin bí mật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao image nên độc lập với cấu hình của từng môi trường.
- Phân biệt dữ liệu cấu hình thông thường với dữ liệu bí mật.
- Chọn cách đưa ConfigMap và Secret vào container qua biến môi trường hoặc volume mount.
- Mô tả cách cấu hình thay đổi được áp dụng và khi nào cần rollout Pod mới.
- Tổ chức cấu hình development, staging và production mà vẫn tái sử dụng cùng image.
- Áp dụng nguyên tắc tối thiểu quyền truy cập và bảo vệ Secret trong cluster.

## 1. Tách artifact khỏi cấu hình lúc chạy

Container image nên chứa những thành phần cần giống nhau ở mọi môi trường:

- Mã ứng dụng đã build.
- Runtime và thư viện phụ thuộc.
- Các tệp cần thiết để khởi chạy ứng dụng.
- Entrypoint hoặc command mặc định.

Các giá trị thay đổi theo môi trường nên được cung cấp lúc chạy, ví dụ:

- Địa chỉ database, cache, message broker hoặc API nội bộ.
- Mức log, feature flag và giới hạn xử lý.
- Tên bucket, namespace hoặc endpoint của dịch vụ phụ trợ.
- Username, password, API token, private key và chứng thư riêng.

Một image `catalog:2.4.1` có thể được triển khai ở staging và production. Staging dùng endpoint database thử nghiệm; production dùng endpoint database thật. Image vẫn giữ nguyên, chỉ dữ liệu cấu hình được tham chiếu trong manifest hoặc hệ thống phát hành thay đổi.

```mermaid
flowchart TD
    A[Source code va dependency] --> B[Build mot container image]
    B --> C[Image registry: catalog 2.4.1]
    C --> D[Deployment staging]
    C --> E[Deployment production]
    F[ConfigMap staging] --> D
    G[Secret staging] --> D
    H[ConfigMap production] --> E
    I[Secret production] --> E
    D --> J[Pod staging]
    E --> K[Pod production]
```

Việc dùng cùng image giúp giảm sai khác giữa môi trường. Nếu staging kiểm thử một digest image nhưng production chạy một image được build lại từ cùng mã nguồn, hai môi trường vẫn có thể khác dependency hoặc nội dung build. Với quy trình kiểm soát chặt, nên phát hành cùng một image digest qua các môi trường và chỉ thay cấu hình runtime.

Không nên đưa endpoint môi trường hoặc password vào `Dockerfile`, build argument hay layer image. Những giá trị được ghi trong layer có thể tồn tại trong image history và registry ngay cả khi đã xóa khỏi filesystem ở layer sau. Build argument cũng không phải kho bí mật. Image cần được build một lần từ source và cấu hình build hợp lệ, còn dữ liệu runtime được cung cấp bằng cơ chế phù hợp.

## 2. Phân biệt ConfigMap và Secret

Kubernetes có hai resource phổ biến để tách dữ liệu cấu hình khỏi image.

| Resource | Dữ liệu phù hợp | Ví dụ |
|---|---|---|
| ConfigMap | Cấu hình không nhạy cảm | `LOG_LEVEL`, endpoint nội bộ, tên queue, file YAML ứng dụng |
| Secret | Thông tin nhạy cảm | Password, token, private key, chứng thư và thông tin xác thực |

ConfigMap không được thiết kế để giữ dữ liệu bí mật. Secret có cơ chế truy cập riêng và được các API resource tham chiếu, nhưng bản thân Secret trong Kubernetes không tự động được mã hóa an toàn ở mọi lớp. Mặc định, giá trị trong trường `data` được biểu diễn bằng Base64; Base64 chỉ là mã hóa biểu diễn, ai có quyền đọc vẫn có thể giải mã.

### ConfigMap cho cấu hình không nhạy cảm

Ví dụ ConfigMap cho dịch vụ `catalog`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: shop
data:
  APP_ENV: "production"
  LOG_LEVEL: "info"
  CATALOG_TIMEOUT: "3s"
  app.yaml: |
    http:
      port: 8080
    catalog:
      pageSize: 50
      cacheEnabled: true
```

ConfigMap lưu dữ liệu dạng key-value hoặc nội dung tệp. Kubernetes không hiểu ý nghĩa nghiệp vụ của `LOG_LEVEL` hay `pageSize`; ứng dụng phải đọc và xác thực các giá trị này.

### Secret cho thông tin nhạy cảm

Secret có thể được tạo bởi quy trình phát hành được bảo vệ, công cụ quản lý bí mật hoặc External Secrets Operator đồng bộ từ một secret manager bên ngoài. Deployment chỉ cần tham chiếu đến tên Secret và key cần dùng.

Ví dụ cấu trúc Secret minh họa:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db
  namespace: shop
type: Opaque
stringData:
  username: "<được-cấp-từ-secret-manager>"
  password: "<được-cấp-từ-secret-manager>"
```

Các chuỗi trong ví dụ là placeholder. Không commit giá trị bí mật thật vào Git, manifest công khai, log hoặc ticket. Trong production, nên để secret manager hoặc quy trình cấp phát được kiểm soát tạo Secret; hạn chế người và service account có quyền đọc nó.

## 3. Đưa cấu hình vào container qua biến môi trường

Biến môi trường phù hợp với các giá trị đơn giản như endpoint, mức log, cổng hoặc tên tính năng. Có thể tham chiếu từng key bằng `configMapKeyRef`/`secretKeyRef`, hoặc nạp nhiều key bằng `envFrom`.

Ví dụ Deployment nhận cấu hình từ ConfigMap và thông tin xác thực từ Secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          env:
            - name: APP_ENV
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: APP_ENV
            - name: LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: LOG_LEVEL
            - name: CATALOG_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: catalog-runtime
                  key: CATALOG_TIMEOUT
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: password
          ports:
            - name: http
              containerPort: 8080
```

Khi container khởi chạy, kubelet cung cấp các giá trị được tham chiếu cho tiến trình. Nếu ConfigMap hoặc Secret không tồn tại, hoặc key bắt buộc bị thiếu, Pod có thể không tạo được container trừ khi tham chiếu được đánh dấu `optional: true`. Với cấu hình quan trọng, nên để tham chiếu bắt buộc để lỗi xuất hiện sớm thay vì khởi động ứng dụng với giá trị thiếu.

Biến môi trường là một phần môi trường của tiến trình. Ứng dụng thường đọc chúng lúc khởi động; khi ConfigMap hoặc Secret thay đổi, giá trị trong tiến trình đang chạy không tự thay đổi. Muốn áp dụng giá trị mới qua env, cần tạo Pod mới, ví dụ bằng rollout restart hoặc cập nhật Pod template.

Không nên in toàn bộ environment ra log khi debug, vì Secret được inject dưới dạng biến môi trường cũng có thể bị lộ. Quyền truy cập vào container, debug endpoint và log cần được kiểm soát.

## 4. Đưa cấu hình vào container qua volume mount

ConfigMap và Secret cũng có thể được mount thành file. Cách này phù hợp khi ứng dụng đọc cấu hình từ file, cần nhiều cấu trúc lồng nhau hoặc hỗ trợ reload file mà không cần đổi image.

Ví dụ mount ConfigMap thành thư mục cấu hình:

```yaml
spec:
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.4.1
      volumeMounts:
        - name: runtime-config
          mountPath: /etc/catalog
          readOnly: true
  volumes:
    - name: runtime-config
      configMap:
        name: catalog-runtime
        items:
          - key: app.yaml
            path: app.yaml
```

Ứng dụng đọc file `/etc/catalog/app.yaml`. Với Secret, cách mount tương tự nhưng dùng `secret` làm nguồn volume:

```yaml
volumes:
  - name: database-credentials
    secret:
      secretName: catalog-db
      defaultMode: 0400
```

Mount Secret thành file giúp ứng dụng dùng thư viện đọc credential từ đường dẫn và tránh đưa giá trị trực tiếp vào command line. Tuy vậy, file vẫn có thể bị đọc bởi tiến trình trong container nếu quyền filesystem cho phép. Hãy dùng `readOnly: true`, `defaultMode` phù hợp, user/group tối thiểu và chỉ mount vào container thật sự cần dữ liệu.

### Cập nhật volume có độ trễ

Khi ConfigMap hoặc Secret được cập nhật, kubelet cập nhật nội dung volume được project vào Pod theo chu kỳ đồng bộ và cơ chế cache. Thay đổi không nhất thiết xuất hiện ngay lập tức. Ứng dụng cần theo dõi file hoặc có cơ chế reload để đọc cấu hình mới.

Có một ngoại lệ quan trọng: volume mount bằng `subPath` không nhận cập nhật tự động từ ConfigMap hoặc Secret. Nếu cần cập nhật nội dung, hãy mount cả thư mục, dùng cơ chế restart Pod hoặc triển khai phương án cập nhật khác đã được kiểm thử.

Ngay cả khi file trong volume đã đổi, ứng dụng không tự động sử dụng cấu hình mới nếu chỉ đọc file một lần khi khởi động. Cần xác định rõ ứng dụng có hỗ trợ reload, có thể reload an toàn hay phải restart.

## 5. Tổ chức cấu hình theo development, staging và production

Mỗi môi trường cần một tập cấu hình riêng, nhưng cấu trúc và tên key nên nhất quán. Ví dụ:

| Khóa cấu hình | Development | Staging | Production |
|---|---|---|---|
| `APP_ENV` | `development` | `staging` | `production` |
| `LOG_LEVEL` | `debug` | `info` | `warn` |
| `DB_HOST` | Database local/dev | Database staging | Database production |
| `FEATURE_CHECKOUT_V2` | Có thể bật | Bật để kiểm thử | Theo phê duyệt phát hành |
| Database credential | Secret dev | Secret staging | Secret production |

Các giá trị trong bảng chỉ minh họa cách phân tách. Không nên dùng chung credential giữa môi trường. Production thường có quyền truy cập dữ liệu và hệ thống quan trọng hơn, vì vậy cần identity, network policy và secret riêng.

### Dùng manifest base và overlay

Kustomize cho phép định nghĩa phần chung trong `base` và ghi đè phần khác nhau trong từng `overlay`. Nhờ vậy, image, selector, port và cấu trúc Deployment có thể dùng chung, trong khi ConfigMap, replica, tài nguyên hoặc policy thay đổi theo môi trường.

Ví dụ cấu trúc thư mục:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    staging/
      kustomization.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      config-patch.yaml
```

Một `kustomization.yaml` trong overlay có thể tham chiếu base và khai báo ConfigMap riêng:

```yaml
resources:
  - ../../base
configMapGenerator:
  - name: catalog-runtime
    literals:
      - APP_ENV=staging
      - LOG_LEVEL=info
      - CATALOG_TIMEOUT=3s
```

Overlay production có thể tạo ConfigMap cùng tên với các giá trị production và thay đổi replica hoặc resource requests. Kustomize có thể thêm hash vào tên ConfigMap được generate và cập nhật tham chiếu trong workload. Khi nội dung cấu hình đổi, tên resource thay đổi, Pod template cũng đổi và Deployment tạo ReplicaSet mới để rollout.

Secret không nên được tạo từ literal bí mật trong file Kustomize được commit. Có thể dùng `secretGenerator` với file được bảo vệ khỏi Git hoặc tích hợp với công cụ quản lý bí mật. Trong môi trường có yêu cầu bảo mật cao, ưu tiên external secret manager và quy trình đồng bộ có audit.

## 6. Khi nào thay đổi cấu hình tạo rollout?

Kubernetes không mặc định tạo rollout Deployment chỉ vì nội dung ConfigMap được cập nhật. Deployment controller theo dõi Pod template của Deployment; nếu template không đổi, ReplicaSet hiện tại không tự tạo Pod mới chỉ vì một ConfigMap được tham chiếu đã thay đổi.

Có ba cách phổ biến để áp dụng cấu hình mới:

1. **Cập nhật Pod template:** thêm checksum hoặc version của ConfigMap/Secret vào annotation trong `spec.template.metadata`. Khi giá trị thay đổi, Pod template đổi và Deployment rollout.
2. **Dùng tên resource có phiên bản/hash:** tạo ConfigMap mới với tên mới rồi cập nhật tham chiếu trong Pod template. Kustomize generator hỗ trợ cách làm này.
3. **Chủ động restart workload:** dùng `kubectl rollout restart deployment/catalog` sau khi thay ConfigMap/Secret nếu ứng dụng chỉ đọc cấu hình lúc khởi động.

Ví dụ restart sau khi cập nhật ConfigMap:

```bash
kubectl apply -f catalog-config.yaml
kubectl rollout restart deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop
```

Nếu ứng dụng hỗ trợ reload an toàn từ file được mount, có thể không cần restart. Dù chọn cách nào, phải kiểm tra thời điểm cấu hình được áp dụng và khả năng tương thích giữa Pod cũ và mới. Với thay đổi có thể ảnh hưởng schema hoặc giao thức, cần rollout theo thứ tự và có kế hoạch rollback.

## 7. Bảo vệ Secret trong cluster

Kubernetes Secret là resource dành cho dữ liệu nhạy cảm, nhưng không nên hiểu rằng chỉ cần dùng Secret là dữ liệu tự động được bảo vệ hoàn toàn.

Các nguyên tắc cần áp dụng:

- **RBAC tối thiểu:** chỉ cấp `get`, `list` hoặc `watch` Secret cho principal thật sự cần. Quyền `list` có thể làm lộ nhiều Secret trong namespace.
- **Encryption at rest:** cấu hình encryption provider cho dữ liệu Secret lưu trong etcd; xác nhận cách quản lý và luân chuyển encryption key.
- **TLS khi truyền:** bảo vệ kết nối đến API server và secret manager bằng TLS.
- **Namespace và phạm vi:** tách workload theo namespace và quyền; Secret chỉ được tham chiếu trong phạm vi phù hợp của Pod.
- **Không ghi bí mật vào log:** tránh in env, file credential, token hoặc nội dung request nhạy cảm.
- **Luân chuyển credential:** có lịch rotate, thu hồi và cập nhật Secret; theo dõi thời gian credential còn hiệu lực.
- **Bảo vệ bản sao:** backup của etcd hoặc manifest có thể chứa Secret; cần mã hóa, giới hạn truy cập và retention phù hợp.
- **Hạn chế mount:** chỉ container cần credential mới được mount hoặc nhận biến môi trường đó.

ServiceAccount token tự động mount vào Pod cũng là một loại credential. Nếu ứng dụng không cần gọi Kubernetes API, cân nhắc `automountServiceAccountToken: false` trong Pod spec hoặc ServiceAccount phù hợp. Nếu cần API, chỉ cấp Role/RoleBinding với đúng resource và verb cần thiết.

### Dùng secret manager bên ngoài

Với hệ thống production, tổ chức có thể lưu bí mật trong dịch vụ quản lý khóa và Secret tập trung. External Secrets Operator hoặc CSI Secret Store driver có thể kết nối nguồn đó với workload theo cơ chế của nền tảng. Lợi ích là quản lý vòng đời, audit và rotation tập trung; tuy nhiên, cần cấu hình identity, quyền truy cập và hành vi khi secret manager tạm thời không sẵn sàng.

Không nên đưa secret vào Helm values công khai, Git history hoặc CI log. Cần kiểm tra cả artifact trung gian, output của pipeline và bản sao cấu hình để tránh rò rỉ ngoài cluster.

## 8. Xác thực cấu hình và tránh sai khác giữa môi trường

Tách cấu hình khỏi image giúp thay đổi nhanh hơn, nhưng cũng tạo khả năng triển khai cấu hình không hợp lệ. Ứng dụng nên xác thực cấu hình khi khởi động:

- Kiểm tra key bắt buộc có tồn tại.
- Kiểm tra kiểu dữ liệu, phạm vi số và định dạng URL.
- Từ chối cấu hình mâu thuẫn hoặc thiếu dependency quan trọng.
- Không tự thay giá trị production bằng endpoint mặc định của development khi key bị thiếu.
- Log tên cấu hình và trạng thái kiểm tra nhưng không log giá trị bí mật.

CI/CD có thể kiểm tra YAML, schema cấu hình và policy trước khi apply. Sau khi triển khai, cần kiểm tra rollout status, readiness và metric ứng dụng. Với cấu hình quan trọng, nên phát hành theo từng bước hoặc canary để phát hiện lỗi trước khi thay toàn bộ replica.

Để giảm drift, nên quản lý manifest bằng GitOps hoặc pipeline có kiểm soát phiên bản. Mỗi môi trường cần có lịch sử thay đổi rõ ràng, người phê duyệt và khả năng khôi phục cấu hình trước đó. Bí mật thực tế có thể được cấp từ secret manager thay vì lưu giá trị trong Git.

## 9. Ví dụ luồng triển khai cùng image cho hai môi trường

Giả sử image `registry.example.com/shop/catalog:2.4.1` đã được build và kiểm thử. Hai môi trường dùng cùng image nhưng tham chiếu ConfigMap và Secret khác nhau.

| Thành phần | Staging | Production |
|---|---|---|
| Image | `catalog:2.4.1` | `catalog:2.4.1` |
| ConfigMap | `catalog-runtime-staging` | `catalog-runtime-production` |
| Secret | `catalog-db-staging` | `catalog-db-production` |
| Replica | 2 | 4 |
| Database | Endpoint staging | Endpoint production |

Quy trình điển hình:

1. CI build image từ commit và gắn tag/version hoặc digest bất biến.
2. CI chạy test và đẩy image lên registry.
3. Pipeline staging áp dụng manifest, ConfigMap và tham chiếu Secret staging.
4. Kiểm tra rollout, readiness, log và chức năng ứng dụng.
5. Sau phê duyệt, pipeline production triển khai cùng image digest với ConfigMap và Secret production.
6. Theo dõi rollout và metric; nếu cấu hình gây lỗi, khôi phục phiên bản cấu hình trước hoặc rollback workload theo quy trình.

Điểm cần giữ nhất quán là artifact. Nếu production dùng một image được build lại riêng, quy trình không còn chứng minh được rằng chính image đã qua kiểm thử staging là image đang chạy.

## 10. Kiểm tra và chẩn đoán cấu hình

Một số lệnh hữu ích:

```bash
kubectl get configmap -n shop
kubectl describe configmap catalog-runtime -n shop
kubectl get secret -n shop
kubectl describe secret catalog-db -n shop
kubectl describe deployment catalog -n shop
kubectl get pods -n shop -l app=catalog
kubectl rollout status deployment/catalog -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
```

`kubectl describe secret` hiển thị metadata và kích thước key, không hiển thị giá trị; tránh dùng lệnh xuất toàn bộ Secret hoặc `kubectl get secret -o yaml` trong terminal được ghi log hay phiên chia sẻ.

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod `CreateContainerConfigError` | ConfigMap/Secret không tồn tại hoặc thiếu key được tham chiếu | Pod Events, tên resource, namespace và key |
| Ứng dụng dùng endpoint sai | ConfigMap của môi trường khác hoặc overlay áp dụng nhầm | Deployment references, Kustomize output và lịch sử pipeline |
| Thay ConfigMap nhưng ứng dụng không đổi | Env var không cập nhật trong tiến trình hoặc Deployment chưa rollout | Pod template, rollout history, cách ứng dụng đọc config |
| File mount vẫn là nội dung cũ | Dùng `subPath`, cache của ứng dụng hoặc thời gian đồng bộ kubelet | VolumeMount, file trong Pod và cơ chế reload |
| Secret access bị từ chối | RBAC, ServiceAccount hoặc namespace sai | Role, RoleBinding, identity của Pod và Events |
| Pod khởi động nhưng thoát ngay | Cấu hình thiếu/sai, parse lỗi hoặc credential hết hạn | Container logs, exit code và kiểm tra cấu hình không in bí mật |
| Rollout không hoàn tất | Pod mới không Ready hoặc cấu hình không tương thích | `kubectl describe pod`, readiness probe và log ứng dụng |

Khi debug, chỉ xem các key không nhạy cảm hoặc xác minh sự tồn tại của Secret. Không sao chép giá trị password/token vào ticket, chat hoặc log. Nếu cần xác nhận credential, dùng phép thử xác thực có kiểm soát và chỉ ghi lại kết quả thành công/thất bại.

## 11. Những lỗi thiết kế thường gặp

**Build image riêng cho từng môi trường.** Cách này làm tăng số artifact và có thể khiến staging kiểm thử một image khác production. Hãy giữ cùng image digest và thay runtime config.

**Đưa password vào ConfigMap hoặc image.** ConfigMap không phải kho bí mật; image có thể bị tải và phân tích bởi nhiều thành phần. Dùng Secret hoặc secret manager và giới hạn quyền.

**Cho rằng Base64 là mã hóa.** Base64 chỉ biểu diễn dữ liệu. Cần encryption at rest, RBAC và bảo vệ đường truyền.

**Cho rằng cập nhật ConfigMap tự restart Deployment.** Pod template không tự đổi chỉ vì ConfigMap được sửa. Cần cơ chế version/checksum hoặc chủ động rollout.

**Mount một file bằng `subPath` rồi chờ nó tự cập nhật.** `subPath` không nhận cập nhật projected volume. Dùng mount thư mục hoặc rollout/reload có kiểm soát.

**Dùng cùng Secret cho mọi môi trường.** Sự cố ở một môi trường có thể ảnh hưởng môi trường khác. Tách credential, identity và quyền truy cập.

**Log toàn bộ cấu hình khi khởi động.** Cấu hình có thể chứa credential hoặc token. Chỉ log tên key, nguồn và kết quả validation; che hoặc loại bỏ dữ liệu nhạy cảm.

## 12. Nguyên tắc vận hành

- **Build một lần, triển khai nhiều môi trường:** dùng cùng image digest đã kiểm thử; thay đổi cấu hình runtime theo môi trường.
- **Phân loại dữ liệu:** ConfigMap cho cấu hình không nhạy cảm; Secret/secret manager cho credential và khóa.
- **Chọn cách inject phù hợp:** env cho giá trị đơn giản; volume mount cho file cấu hình hoặc credential mà ứng dụng đọc từ file.
- **Xác định cơ chế reload:** biết rõ thay đổi có cần restart, cập nhật volume hay hỗ trợ reload động.
- **Quản lý cấu hình có phiên bản:** dùng GitOps, overlay hoặc config hash để truy vết và rollback.
- **Bảo vệ Secret nhiều lớp:** RBAC tối thiểu, encryption at rest, TLS, rotation và log an toàn.
- **Kiểm tra sau phát hành:** xác thực cấu hình, theo dõi rollout, readiness, lỗi và hành vi ứng dụng.

Tách image khỏi cấu hình theo môi trường giúp một artifact được kiểm thử có thể đi xuyên suốt quy trình phát hành. ConfigMap và Secret cung cấp dữ liệu runtime theo đúng phạm vi; volume hoặc biến môi trường đưa dữ liệu đến container; rollout và cơ chế reload giúp ứng dụng nhận thay đổi. Khi cấu hình được quản lý có phiên bản và Secret được bảo vệ đúng cách, việc triển khai nhiều môi trường trở nên nhất quán, dễ kiểm soát và an toàn hơn.
