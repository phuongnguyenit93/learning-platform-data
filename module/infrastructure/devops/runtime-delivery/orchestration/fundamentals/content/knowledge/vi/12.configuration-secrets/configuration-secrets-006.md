# Quản lý khóa, chứng chỉ và thông tin xác thực theo vòng đời

Workload trong Kubernetes thường cần thông tin xác thực để gọi database, truy cập API, tải image riêng tư hoặc xác thực với dịch vụ khác. Chúng cũng có thể cần chứng chỉ TLS để bảo vệ kết nối và khóa mật mã để ký, mã hóa hoặc giải mã dữ liệu. Những thông tin này có vòng đời riêng: được tạo, phân phối, sử dụng, luân chuyển, thu hồi và xóa.

Kubernetes cung cấp `Secret` để đưa dữ liệu nhạy cảm vào Pod, nhưng `Secret` chỉ là một phần của quy trình quản lý bí mật. Quản trị viên vẫn phải thiết lập RBAC, mã hóa dữ liệu lưu trữ, kiểm soát quyền truy cập node, chọn cách cấp thông tin xác thực, lập kế hoạch rotation và xác minh ứng dụng đã ngừng dùng giá trị cũ. Với hệ thống lớn, secret manager hoặc dịch vụ quản lý chứng chỉ bên ngoài thường đảm nhiệm việc phát hành và luân chuyển.

## 1. Phân biệt cấu hình, thông tin xác thực, khóa và chứng chỉ

Các loại dữ liệu này thường được truyền vào container theo cách tương tự, nhưng mục đích và yêu cầu bảo vệ khác nhau.

| Loại | Ví dụ | Mục đích | Cách quản lý phù hợp |
| --- | --- | --- | --- |
| Cấu hình thông thường | Tên service, port, feature flag, log level | Điều chỉnh hành vi ứng dụng | ConfigMap hoặc cấu hình ngoài |
| Thông tin xác thực (credential) | Username/password, API token, database password | Chứng minh danh tính hoặc quyền truy cập | Secret, external secret manager, workload identity |
| Khóa mật mã | Private signing key, encryption key, key-encryption key | Ký, mã hóa hoặc giải mã | KMS/HSM hoặc secret manager có kiểm soát truy cập và rotation |
| Chứng chỉ số | TLS certificate, CA certificate | Xác thực danh tính và thiết lập kết nối TLS | PKI, cert-manager hoặc dịch vụ cấp chứng chỉ |

`ConfigMap` dành cho cấu hình không nhạy cảm. `Secret` dành cho dữ liệu nhạy cảm, nhưng tên loại tài nguyên không tự bảo đảm dữ liệu đã được mã hóa hoặc người dùng truy cập đã được giới hạn. Không đưa password, private key hay token vào ConfigMap, image, source repository hoặc log.

## 2. Kubernetes Secret lưu và cung cấp dữ liệu như thế nào?

`Secret` là API object trong một namespace, chứa các cặp key-value. Pod có thể tham chiếu Secret để đưa giá trị vào biến môi trường, mount thành file hoặc dùng làm `imagePullSecrets` để tải image từ registry riêng.

Một số kiểu Secret thường gặp:

| Type | Mục đích |
| --- | --- |
| `Opaque` | Secret tổng quát, do người dùng định nghĩa key-value |
| `kubernetes.io/tls` | Chứa chứng chỉ và private key TLS, thường dùng các key `tls.crt` và `tls.key` |
| `kubernetes.io/dockerconfigjson` | Thông tin xác thực registry trong key `.dockerconfigjson` |
| `kubernetes.io/service-account-token` | Token kiểu legacy được gắn với ServiceAccount; không nên tạo mới cho workload thông thường |

### Dữ liệu base64 không đồng nghĩa với mã hóa

Trường `data` trong Secret dùng biểu diễn base64 để truyền dữ liệu nhị phân qua API. Base64 chỉ là encoding; bất kỳ ai có giá trị đều có thể decode mà không cần khóa. `stringData` cho phép khai báo giá trị dạng chuỗi khi tạo hoặc cập nhật object, nhưng API server chuyển dữ liệu vào `data` khi lưu.

Ví dụ cấu trúc Secret (giá trị bên dưới chỉ là placeholder, không phải credential dùng thật):

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: commerce
type: Opaque
stringData:
  username: <database-username>
  password: <database-password>
```

Không commit Secret chứa giá trị thật vào Git. Dù dùng `stringData`, manifest vẫn có thể làm lộ bí mật qua pull request, lịch sử Git, artifact build hoặc log pipeline. Hãy tạo object từ secret manager hoặc quy trình bảo mật có kiểm soát.

### Đưa Secret vào Pod

Có thể đưa từng key vào biến môi trường:

```yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credentials
        key: password
```

Hoặc mount Secret thành file:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
      defaultMode: 0400
containers:
  - name: orders
    image: example.com/commerce/orders:1.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/credentials
        readOnly: true
```

Ứng dụng có thể đọc username và password từ `/var/run/credentials/username` và `/var/run/credentials/password`. Mount read-only và quyền file tối thiểu giúp giảm khả năng sửa hoặc đọc ngoài ý muốn; cần kiểm tra UID/GID của container để bảo đảm tiến trình hợp lệ vẫn đọc được file.

### Biến môi trường hay file mount?

| Cách cung cấp | Ưu điểm | Hạn chế cần biết |
| --- | --- | --- |
| Environment variable | Dễ tích hợp với ứng dụng dùng biến môi trường | Giá trị được chụp khi container khởi chạy; process con hoặc công cụ debug có thể đọc environment |
| Secret volume | Ứng dụng đọc file; volume có thể được cập nhật theo cơ chế projection | Ứng dụng cần đọc lại hoặc reload; cập nhật là eventual consistency |
| CSI secret volume | Có thể mount trực tiếp từ secret provider ngoài cluster | Phụ thuộc CSI driver, provider và cấu hình rotation |

Secret volume thông thường được kubelet cập nhật sau khi Secret thay đổi, nhưng không phải tức thời. Mount bằng `subPath` không nhận cập nhật tự động. Giá trị đã đưa vào environment không thay đổi khi Secret được cập nhật; cần restart container hoặc Pod để nhận giá trị mới. Dù volume đã được cập nhật, ứng dụng vẫn phải đọc lại file hoặc reload cấu hình để dùng giá trị mới.

## 3. Bảo vệ Secret trong control plane và trên node

Secret được lưu trong etcd cùng trạng thái cluster. Trong cấu hình Kubernetes mặc định, dữ liệu Secret không tự động được mã hóa ở tầng lưu trữ etcd. Vì vậy, việc giới hạn quyền đọc và bật encryption at rest là hai lớp bảo vệ quan trọng.

### Encryption at rest

Quản trị viên có thể cấu hình encryption provider cho API server để mã hóa các tài nguyên nhạy cảm khi ghi vào etcd. Provider có thể dùng khóa cục bộ hoặc tích hợp KMS bên ngoài. Khi dùng KMS, khóa mã hóa chính được quản lý và bảo vệ bởi dịch vụ KMS; cần có quy trình backup, rotation và khôi phục khóa.

Các điểm cần kiểm tra:

- Secret được bao phủ bởi cấu hình encryption provider của API server.
- Khóa mã hóa được bảo vệ và có quy trình khôi phục khi control plane được dựng lại.
- Dữ liệu cũ đã được mã hóa lại sau khi thay đổi cấu hình encryption; chỉ đổi cấu hình không nhất thiết tự mã hóa lại mọi object đã tồn tại trong etcd.
- Snapshot/backup của etcd cũng được bảo vệ, vì backup có thể chứa dữ liệu nhạy cảm.
- Quyền truy cập KMS được giới hạn cho control plane và các thành phần thực sự cần thiết.

Encryption at rest bảo vệ dữ liệu khi lưu trên etcd hoặc backup. Nó không ngăn người có quyền đọc Secret qua Kubernetes API, tiến trình được mount Secret, hoặc quản trị viên có quyền root trên node truy cập dữ liệu đã giải mã.

### RBAC và nguyên tắc quyền tối thiểu

Quyền `get`, `list` hoặc `watch` trên Secret có thể làm lộ nội dung bí mật. Đặc biệt, quyền list/watch ở phạm vi namespace cho phép đọc nhiều Secret hơn nhu cầu của một workload. Hãy giới hạn cả namespace, resource name và verb.

Ví dụ cấp cho một ServiceAccount quyền `get` đúng một Secret trong namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-app
  namespace: commerce
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-db-credentials
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-app-read-db-credentials
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: orders-app
    namespace: commerce
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-orders-db-credentials
```

Pod dùng ServiceAccount đó:

```yaml
spec:
  serviceAccountName: orders-app
  containers:
    - name: orders
      image: example.com/commerce/orders:1.0
```

Nếu Secret chỉ được tham chiếu trong Pod spec, kubelet lấy Secret để mount hoặc thiết lập environment; ứng dụng không nhất thiết cần quyền đọc Secret qua API. Không cấp quyền `get/list/watch secrets` cho ServiceAccount nếu ứng dụng không trực tiếp gọi API để đọc chúng.

Namespace giúp phân vùng tài nguyên và phạm vi Role, nhưng không phải ranh giới bảo mật tuyệt đối. Người có quyền cluster-admin, quyền truy cập etcd hoặc root trên node có thể có khả năng tiếp cận dữ liệu nhạy cảm. Cần bảo vệ cả control plane, node và quy trình vận hành.

### Giảm quyền truy cập ServiceAccount token

Pod thường nhận projected ServiceAccount token để gọi Kubernetes API. Nếu workload không cần API, có thể tắt tự động mount:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.com/apps/app:1.0
```

Khi workload cần xác thực với API server, nên dùng projected bound token có thời hạn, audience và quyền RBAC phù hợp. Kubelet có thể làm mới token được project vào volume. Tránh tạo token legacy dài hạn trong Secret hoặc sao chép token vào image và file cấu hình.

## 4. TLS certificate và private key

TLS bảo vệ dữ liệu trên đường truyền và xác thực đầu bên kia. Một chứng chỉ server thường chứa public key, danh tính (Subject/SAN), issuer, thời hạn hiệu lực và chữ ký của CA. Private key tương ứng phải được giữ bí mật.

Với Kubernetes, Secret type `kubernetes.io/tls` thường chứa:

- `tls.crt`: chứng chỉ server và có thể kèm certificate chain.
- `tls.key`: private key tương ứng.

Ví dụ tạo Secret từ file được lưu an toàn trên máy quản trị:

```bash
kubectl create secret tls shop-tls \
  --cert=/secure/path/tls.crt \
  --key=/secure/path/tls.key \
  --namespace=commerce
```

Đường dẫn trong ví dụ là placeholder. Không đưa nội dung private key vào terminal transcript được ghi log, shell history, ticket hoặc chat. Hãy dùng quy trình truyền file bảo mật và xóa bản tạm theo chính sách sau khi tạo Secret.

Ingress hoặc Gateway có thể tham chiếu Secret TLS để kết thúc TLS tại điểm vào. Ứng dụng bên trong cluster cũng có thể mount chứng chỉ để thiết lập mTLS hoặc TLS tới dịch vụ khác. Việc Secret có type TLS không tự xác minh chứng chỉ đã đúng hostname, còn hạn hoặc được client tin cậy; cần kiểm tra chain, SAN, thời hạn và private key khớp public key.

### Phát hành và gia hạn chứng chỉ

Kubernetes có API CertificateSigningRequest, nhưng việc phê duyệt và cấp chứng chỉ cần thành phần phù hợp. Một giải pháp phổ biến là cert-manager hoặc PKI nội bộ:

1. Ứng dụng hoặc Ingress khai báo nhu cầu chứng chỉ.
2. Issuer/ClusterIssuer xác định CA hoặc ACME provider được phép phát hành.
3. Controller tạo hoặc quản lý private key và gửi yêu cầu ký.
4. Chứng chỉ được lưu trong Secret đích.
5. Controller theo dõi thời hạn và tự gia hạn trước khi hết hạn theo cấu hình.
6. Workload hoặc Ingress controller đọc chứng chỉ mới và reload khi cần.

Việc gia hạn Secret không bảo đảm mọi tiến trình đã sử dụng chứng chỉ mới. Ingress controller có thể theo dõi Secret và reload tự động; ứng dụng tự quản lý TLS listener có thể cần reload signal hoặc restart Pod. Phải xác minh hành vi thực tế của consumer.

## 5. ServiceAccount, workload identity và credential tới cloud

Một workload có thể cần gọi object storage, secret manager, message queue hoặc API của cloud. Cách đơn giản nhưng rủi ro là lưu access key dài hạn trong Secret. Khi có hỗ trợ, nên dùng **workload identity** hoặc cơ chế federation để workload nhận credential ngắn hạn theo danh tính ServiceAccount.

Luồng khái quát:

1. Pod chạy với ServiceAccount được xác định.
2. Workload nhận projected token có audience phù hợp.
3. Provider xác minh token hoặc trao đổi token qua OIDC federation.
4. Provider cấp credential ngắn hạn với quyền gắn với workload identity.
5. SDK hoặc agent làm mới credential trước khi hết hạn.

Cách này giảm nhu cầu lưu static access key trong Secret. Tuy nhiên, cần cấu hình trust relationship, audience, subject mapping, quyền cloud IAM và thời gian sống token chính xác. Nếu workload không cần quyền truy cập cloud, không cấp identity hoặc role rộng hơn nhu cầu.

## 6. External secret manager và CSI driver

Khi số lượng credential lớn hoặc cần rotation tập trung, tổ chức có thể dùng secret manager bên ngoài Kubernetes. Hai kiểu tích hợp phổ biến có cách lưu và phân phối khác nhau.

| Cách tích hợp | Cách hoạt động | Lưu ý bảo mật và vận hành |
| --- | --- | --- |
| External Secrets Operator hoặc controller tương tự | Đọc secret từ provider và đồng bộ thành Kubernetes Secret | Ứng dụng dùng Secret quen thuộc; bản sao vẫn nằm trong etcd nên cần RBAC và encryption at rest |
| Secrets Store CSI Driver | Mount secret từ provider vào Pod qua CSI volume | Có thể tránh tạo bản sao Secret trong API nếu không bật sync; cần kiểm tra driver, quyền provider và rotation |
| Workload identity trực tiếp | Ứng dụng lấy credential ngắn hạn từ identity provider | Giảm lưu credential tĩnh; ứng dụng/SDK phải hỗ trợ token exchange và refresh |

External Secrets Operator thường tạo Kubernetes Secret từ một nguồn bên ngoài theo chu kỳ hoặc cơ chế refresh. Khi đó phải bảo vệ cả secret manager gốc lẫn bản sao Kubernetes.

Secrets Store CSI Driver có thể mount nội dung trực tiếp vào Pod từ provider thông qua `SecretProviderClass`. Khả năng tự cập nhật mount phụ thuộc cấu hình rotation và driver; nếu bật đồng bộ sang Kubernetes Secret, bản sao đó lại chịu các yêu cầu bảo vệ Secret thông thường. Pod cần được cấp identity phù hợp để CSI provider xác thực.

Không nên xem external manager là giải pháp tự động an toàn. Cần giới hạn quyền đọc theo workload, bật audit, bảo vệ kết nối tới provider, quản lý cache và kiểm tra hành vi khi provider không truy cập được.

## 7. Rotation: thay khóa và credential mà không làm gián đoạn dịch vụ

**Rotation** là thay giá trị credential, private key hoặc certificate theo lịch hoặc khi có dấu hiệu rủi ro. Mục tiêu là giới hạn thời gian một bí mật có hiệu lực và giảm tác động nếu bị lộ.

Một quy trình rotation an toàn thường gồm các bước:

1. **Chuẩn bị giá trị mới:** tạo credential/key/certificate mới và lưu trong secret manager hoặc Secret đích.
2. **Cho phép chuyển tiếp:** nếu hệ thống hỗ trợ, cho phép đồng thời giá trị cũ và mới trong một khoảng thời gian để các replica chuyển đổi.
3. **Cập nhật nơi phân phối:** cập nhật Kubernetes Secret, external secret reference hoặc certificate resource.
4. **Nạp giá trị mới vào workload:** ứng dụng đọc lại file, reload cấu hình hoặc rollout Pod theo cơ chế hỗ trợ.
5. **Xác minh:** kiểm tra mọi replica, kết nối tới dependency, handshake TLS, log lỗi xác thực và metric.
6. **Thu hồi giá trị cũ:** vô hiệu hóa credential cũ tại hệ thống phát hành sau khi xác nhận không còn consumer sử dụng.
7. **Lưu dấu vết:** ghi nhận phiên bản, thời điểm, người/phương thức thực hiện và kết quả mà không ghi giá trị bí mật vào log.

### Ví dụ rotation database password

Nếu database cho phép hai credential cùng tồn tại, có thể tạo password mới, cấp quyền tương đương, cập nhật Secret, chờ các Pod nạp password mới và xác nhận kết nối thành công. Sau đó thu hồi password cũ. Nếu database chỉ hỗ trợ một password cho một user, cần dùng user thay thế hoặc kế hoạch đổi password có cửa sổ chuyển tiếp để tránh việc một số Pod vẫn dùng giá trị cũ.

Khi cập nhật Secret:

- Environment variable không tự thay đổi; cần restart container/Pod.
- Secret volume được cập nhật eventual consistency, trừ trường hợp mount qua `subPath`; ứng dụng phải đọc lại file.
- Nếu dùng External Secrets Operator, thời gian đồng bộ phụ thuộc refresh interval hoặc cơ chế event.
- Nếu dùng CSI driver, cần kiểm tra tính năng rotation và consumer có đọc lại mount hay không.

### Rotation TLS certificate và CA

Với certificate, cần bắt đầu gia hạn trước ngày hết hạn đủ lâu để xử lý lỗi phát hành hoặc rollout. Với CA rotation, client có thể cần tin cậy đồng thời CA cũ và CA mới trong giai đoạn chuyển tiếp. Trình tự thường là phân phối trust bundle mới trước, sau đó thay certificate server, xác minh client kết nối, rồi mới gỡ CA cũ.

### Rotation khóa mã hóa dữ liệu

Khóa dùng để mã hóa dữ liệu lâu dài cần quy trình riêng với rotation password. Nếu dữ liệu cũ đã được mã hóa bằng khóa cũ, hệ thống vẫn cần khả năng giải mã dữ liệu đó. Có thể dùng key version hoặc key ID để biết khóa nào đã mã hóa từng bản ghi; dữ liệu mới được mã hóa bằng khóa mới, còn dữ liệu cũ được re-encrypt theo kế hoạch. Chỉ xóa khóa cũ sau khi đã chuyển đổi dữ liệu, kiểm tra backup và xác nhận không còn ciphertext cần khóa đó.

## 8. Thu hồi và xử lý khi credential bị lộ

Xóa Kubernetes Secret không tự thu hồi credential tại database, cloud provider hoặc API bên ngoài. Nếu credential bị lộ, cần vô hiệu hóa ở hệ thống phát hành và chặn consumer cũ càng sớm càng tốt.

Quy trình ứng phó có thể gồm:

1. Xác định phạm vi: loại credential, workload, namespace, provider và thời điểm có thể bị lộ.
2. Thu hồi hoặc disable credential tại nguồn; nếu là certificate, revoke theo quy trình CA nếu hệ thống và client hỗ trợ kiểm tra revocation.
3. Phát hành giá trị mới và phân phối tới workload hợp lệ.
4. Restart/reload consumer để loại giá trị cũ khỏi process memory và connection pool.
5. Kiểm tra audit log, API access, database login và hoạt động bất thường.
6. Xóa các bản sao không còn cần thiết theo retention policy; bảo vệ backup và log có thể chứa dữ liệu nhạy cảm.

Không thể bảo đảm một bí mật đã biến mất hoàn toàn chỉ bằng cách xóa Secret object. Giá trị có thể còn trong process memory, log, backup, cache, file tạm hoặc bản sao của external controller. Vì vậy, thu hồi tại nguồn quan trọng hơn thao tác xóa object.

## 9. Immutable Secret và quản lý phiên bản

Secret có thể khai báo `immutable: true` để ngăn cập nhật dữ liệu sau khi tạo. Cách này hữu ích khi muốn tránh thay đổi ngoài ý muốn và giảm watch load cho Secret ít thay đổi. Khi cần rotation, tạo Secret mới có tên hoặc version mới rồi cập nhật Pod template để tham chiếu phiên bản mới.

Ví dụ Pod template tham chiếu Secret theo version:

```yaml
spec:
  containers:
    - name: orders
      image: example.com/commerce/orders:1.0
      envFrom:
        - secretRef:
            name: orders-db-credentials-v2
```

Versioned Secret giúp rollout có thể quan sát và rollback, nhưng cần có quy trình xóa phiên bản cũ sau khi chắc chắn không còn Pod sử dụng. Nếu dùng tên cố định và cập nhật tại chỗ, cần biết rõ ứng dụng có reload được hay phải restart.

## 10. Quy trình vòng đời từ phát hành tới thu hồi

| Giai đoạn | Việc cần làm | Kiểm soát cần có |
| --- | --- | --- |
| Tạo (issue) | Sinh credential/key/certificate bằng provider phù hợp | Dùng nguồn entropy và công cụ đáng tin cậy; giới hạn người/role có quyền tạo |
| Lưu (store) | Lưu trong KMS, HSM, secret manager hoặc Kubernetes Secret theo nhu cầu | Encryption at rest, backup bảo vệ, audit và retention |
| Phân phối (deliver) | Cấp cho đúng Pod hoặc workload | RBAC tối thiểu, namespace, workload identity, mount read-only |
| Sử dụng (consume) | Ứng dụng đọc file/token hoặc dùng SDK | Không log giá trị, giới hạn process access, kiểm tra quyền và thời hạn |
| Theo dõi (monitor) | Quan sát expiry, lần truy cập, lỗi xác thực và hoạt động bất thường | Audit, cảnh báo hết hạn, inventory và owner rõ ràng |
| Luân chuyển (rotate) | Thay giá trị mới, cập nhật consumer và xác minh | Overlap có kiểm soát, rollout/reload, kiểm tra toàn bộ replica |
| Thu hồi (revoke) | Vô hiệu hóa giá trị cũ tại issuer/provider | Xác nhận consumer đã chuyển đổi, kiểm tra phiên và kết nối còn tồn tại |
| Xóa (retire) | Xóa Secret, key version hoặc certificate không còn dùng | Tuân thủ retention, bảo vệ backup và xác nhận không còn dữ liệu cần giải mã |

Mỗi credential cần có chủ sở hữu, mục đích, phạm vi quyền, nguồn phát hành, nơi sử dụng, thời hạn/rotation policy và quy trình khẩn cấp. Không có owner hoặc không biết workload nào đang sử dụng là rủi ro lớn khi cần rotation.

## 11. Chẩn đoán sự cố cấu hình và bí mật

Khi ứng dụng không xác thực được hoặc TLS handshake thất bại, hãy xác định lỗi ở bước phân phối, quyền truy cập, nội dung Secret, nạp lại giá trị hay hệ thống phát hành.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pod không khởi động vì Secret không tìm thấy | Sai namespace/tên Secret/key hoặc object chưa được tạo | `kubectl describe pod`; kiểm tra tên Secret và namespace, không in giá trị |
| Container không nhận environment mới sau rotation | Environment chỉ được đọc khi container khởi chạy | Kiểm tra Pod template và rollout/restart trạng thái |
| Secret volume đã đổi nhưng ứng dụng vẫn dùng password cũ | Ứng dụng không đọc lại file hoặc mount dùng `subPath` | Kiểm tra mount path, cách reload và log ứng dụng |
| `Forbidden` khi đọc Secret qua API | ServiceAccount thiếu quyền hoặc RoleBinding sai namespace | `kubectl auth can-i get secret/orders-db-credentials --as=system:serviceaccount:commerce:orders-app -n commerce` |
| TLS báo certificate expired hoặc hostname mismatch | Certificate hết hạn, SAN sai hoặc consumer đang giữ cert cũ | Kiểm tra certificate chain, SAN, thời hạn và Secret được controller tham chiếu |
| TLS báo unknown authority | CA bundle thiếu hoặc CA rotation chưa hoàn tất | Kiểm tra trust store và thứ tự phân phối CA/certificate |
| External secret không đồng bộ | Provider auth lỗi, refresh interval, IAM hoặc controller/CSI lỗi | Kiểm tra trạng thái custom resource và log controller/provider, không dump payload |
| Credential cũ vẫn hoạt động sau khi xóa Secret | Credential chưa bị thu hồi ở hệ thống phát hành hoặc còn trong process/cache | Thu hồi tại provider, reload consumer và kiểm tra session/token còn hiệu lực |

Các lệnh quan sát an toàn:

```bash
# Kiểm tra Secret tồn tại và metadata, tránh in nội dung
kubectl get secret orders-db-credentials -n commerce
kubectl describe secret orders-db-credentials -n commerce

# Kiểm tra Pod và rollout
kubectl describe pod <pod-name> -n commerce
kubectl rollout status deployment/orders -n commerce
kubectl get pods -n commerce -o wide

# Kiểm tra quyền mà không đọc giá trị Secret
kubectl auth can-i get secret/orders-db-credentials \
  --as=system:serviceaccount:commerce:orders-app -n commerce

# Kiểm tra chứng chỉ công khai từ endpoint
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com -showcerts
```

Không dùng `kubectl get secret -o yaml` hoặc `kubectl get secret -o json` trong terminal được ghi log khi không cần thiết; đầu ra có thể chứa dữ liệu nhạy cảm đã encode. Nếu phải kiểm tra nội dung, dùng môi trường được bảo vệ và không đưa giá trị vào báo cáo.

## 12. Những nhầm lẫn thường gặp

- **Secret mặc định đã được mã hóa:** không đúng. Base64 là encoding; cần cấu hình encryption at rest cho etcd và bảo vệ backup.
- **Chỉ người tạo Secret mới đọc được Secret:** không đúng. Quyền RBAC, quyền control plane và quyền trên node quyết định ai có thể truy cập.
- **Pod tham chiếu Secret thì ứng dụng cần quyền get Secret:** không nhất thiết. Kubelet phân phối Secret theo Pod spec; chỉ cấp quyền API nếu ứng dụng trực tiếp đọc qua API.
- **Cập nhật Secret tự thay đổi environment variable đang chạy:** không đúng. Cần restart container/Pod; volume mount có thể cập nhật eventual consistency nhưng ứng dụng phải reload.
- **Xóa Secret đồng nghĩa credential bị thu hồi:** không đúng. Cần revoke tại database, CA, cloud provider hoặc hệ thống phát hành.
- **Mọi TLS Secret đều có chứng chỉ hợp lệ:** không đúng. Cần kiểm tra chain, SAN, thời hạn, private key và trust store.
- **External secret manager loại bỏ mọi rủi ro trong Kubernetes:** không đúng. Nếu controller đồng bộ thành Kubernetes Secret, dữ liệu vẫn nằm trong etcd và chịu RBAC/encryption policy.
- **Rotation chỉ là đổi giá trị Secret:** không đúng. Consumer phải nạp giá trị mới, xác minh hoạt động và credential cũ phải được thu hồi.
- **ServiceAccount token trong Secret là cách tốt nhất để workload gọi API:** không đúng với workload mới. Nên dùng projected bound token ngắn hạn và chỉ cấp khi cần.
- **Xóa key cũ ngay sau khi tạo key mới luôn an toàn:** không đúng với dữ liệu đã mã hóa bằng key cũ hoặc client còn tin CA cũ; cần giai đoạn chuyển tiếp và xác minh.

## Tự kiểm tra

**Tình huống 1:** Một Secret chứa password database đã được cập nhật, nhưng Pod tiếp tục xác thực bằng password cũ. Hãy giải thích sự khác nhau giữa cách dùng environment variable và Secret volume, rồi đề xuất bước khắc phục.

**Tình huống 2:** Một nhóm ứng dụng chỉ cần đọc Secret `orders-db-credentials`. Vì sao không nên cấp quyền `list` trên toàn bộ Secret của namespace? Hãy đề xuất quyền tối thiểu.

**Tình huống 3:** Một Ingress sử dụng TLS Secret sắp hết hạn. Hãy mô tả quy trình phát hành, phân phối và xác minh certificate mới, đồng thời nêu việc cần kiểm tra ở consumer.

**Tình huống 4:** Một static cloud access key bị lộ. Vì sao xóa Kubernetes Secret chưa đủ, và cần thực hiện những hành động nào?

**Tình huống 5:** Một database mã hóa dữ liệu lâu dài bằng key version cũ. Vì sao không thể xóa key cũ ngay sau khi tạo key mới?

Gợi ý trả lời:

1. Environment variable được chụp lúc container khởi chạy nên cần restart/rollout. Secret volume được cập nhật eventual consistency trừ khi mount qua `subPath`, nhưng ứng dụng phải đọc lại file hoặc reload. Xác minh mọi replica đã dùng password mới trước khi thu hồi password cũ.
2. `list` có thể làm lộ nhiều Secret không liên quan. Cấp quyền `get` đúng resource name trong Role của namespace và bind cho ServiceAccount riêng; nếu ứng dụng không đọc API trực tiếp thì không cấp quyền đọc Secret.
3. Cấp certificate mới từ Issuer/PKI, cập nhật Secret đích, kiểm tra Ingress/Gateway controller đã reload, xác minh chain/SAN/expiry bằng TLS handshake và chỉ retire certificate cũ sau khi consumer hoạt động ổn định.
4. Credential phải được disable/revoke tại cloud provider, phát hành identity/credential mới, cập nhật workload, reload/restart consumer, kiểm tra audit log và xóa bản sao không còn cần. Secret deletion không vô hiệu hóa key ở cloud.
5. Ciphertext hiện có vẫn cần key cũ để giải mã. Cần giữ key version cũ trong thời gian chuyển đổi, re-encrypt dữ liệu và backup cần thiết bằng key mới, xác minh khả năng restore rồi mới retire key cũ.

Quản lý bí mật theo vòng đời đòi hỏi kiểm soát đồng thời nơi lưu, quyền truy cập, cách phân phối và cách thu hồi. Kubernetes Secret giúp workload nhận dữ liệu nhạy cảm, còn RBAC, encryption at rest, workload identity, secret manager, PKI và quy trình rotation bảo đảm credential và certificate được sử dụng đúng phạm vi trong suốt vòng đời của workload.
