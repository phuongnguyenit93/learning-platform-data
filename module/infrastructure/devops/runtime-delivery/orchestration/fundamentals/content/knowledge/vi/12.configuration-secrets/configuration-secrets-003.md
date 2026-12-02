# Phân biệt cấu hình công khai, dữ liệu nhạy cảm và bí mật

## Vì sao phải phân loại dữ liệu cấu hình?

Một workload thường cần nhiều thông tin để khởi động và hoạt động: tên môi trường, cổng lắng nghe, địa chỉ dịch vụ, chế độ log, feature flag, thông tin kết nối cơ sở dữ liệu và thông tin xác thực. Các giá trị này không có cùng mức độ nhạy cảm. Nếu lưu mật khẩu hoặc khóa API trong ConfigMap, image hay tệp cấu hình được commit vào Git, thông tin có thể bị lộ cho người không cần biết. Ngược lại, nếu mọi giá trị đều được quản lý như bí mật, việc vận hành và kiểm tra cấu hình trở nên phức tạp không cần thiết.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách cung cấp cấu hình cho workload mà vẫn giữ được khả năng triển khai, thay đổi và tự phục hồi trên cluster. Kubernetes cung cấp ConfigMap cho dữ liệu cấu hình không bí mật và Secret cho dữ liệu cần được bảo vệ. Hai loại đối tượng này có cách tham chiếu tương tự, nhưng khác nhau về mục đích, cách kiểm soát truy cập và yêu cầu bảo mật.

Có thể phân loại thông tin thành ba nhóm:

| Nhóm dữ liệu | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Cấu hình công khai | Tên môi trường, log level, cổng ứng dụng, feature flag không nhạy cảm | ConfigMap hoặc cấu hình không bí mật khác |
| Dữ liệu nội bộ/nhạy cảm | Hostname nội bộ, tên schema, định danh tenant, thông tin vận hành có thể tiết lộ cấu trúc hệ thống | Đánh giá theo chính sách tổ chức; hạn chế quyền đọc và phạm vi công bố |
| Bí mật (secret) | Mật khẩu, token, private key, chứng thư có khóa riêng, API key, credential của registry | Kubernetes Secret hoặc hệ thống quản lý bí mật chuyên dụng |

Một giá trị không trở thành bí mật chỉ vì nó nằm trong namespace nội bộ. Cần xét hậu quả nếu người ngoài hoặc người dùng nội bộ không có nhiệm vụ truy cập được giá trị đó. Ví dụ, địa chỉ database có thể không phải credential nhưng vẫn tiết lộ cấu trúc hạ tầng; mật khẩu database luôn là dữ liệu cần bảo vệ.

## 1. ConfigMap: lưu cấu hình không bí mật

ConfigMap lưu dữ liệu cấu hình dưới dạng key-value hoặc nội dung tệp. Pod có thể tham chiếu ConfigMap để đưa cấu hình vào container dưới dạng biến môi trường, tham số dòng lệnh hoặc tệp được mount.

ConfigMap phù hợp với:

- Tên môi trường như development, staging hoặc production.
- Log level, feature flag và các tùy chọn ứng dụng không chứa credential.
- Địa chỉ dịch vụ nội bộ, tên database hoặc cổng kết nối khi chính sách phân loại cho phép.
- Tệp cấu hình như YAML, JSON, properties hoặc nội dung văn bản.

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: store
data:
  APP_ENV: production
  LOG_LEVEL: info
  HTTP_PORT: "8080"
  DATABASE_HOST: postgres.data.svc.cluster.local
  app.yaml: |
    feature:
      recommendations: true
    request:
      timeoutSeconds: 5
~~~

Trường data chứa chuỗi UTF-8. Với dữ liệu nhị phân, ConfigMap có thể dùng binaryData; tuy nhiên, ConfigMap không phải nơi lưu bí mật. Tổng kích thước dữ liệu của một ConfigMap bị giới hạn, thông thường tối đa 1 MiB. Tệp cấu hình lớn hoặc dữ liệu cần phân phối theo cách khác nên dùng cơ chế phù hợp hơn.

ConfigMap là đối tượng namespaced. Pod chỉ có thể tham chiếu ConfigMap trong cùng namespace. Tách ConfigMap theo ứng dụng và môi trường giúp giảm phạm vi ảnh hưởng khi thay đổi và làm rõ cấu hình nào thuộc workload nào.

## 2. Secret: lưu dữ liệu cần bảo vệ

Secret là đối tượng Kubernetes dành cho dữ liệu nhạy cảm như mật khẩu, token, khóa riêng hoặc credential. Secret có cấu trúc gần giống ConfigMap nhưng được tách riêng để hệ sinh thái Kubernetes áp dụng các cơ chế và quy ước bảo vệ dữ liệu bí mật.

Một số loại Secret phổ biến:

| Type | Mục đích |
|---|---|
| Opaque | Dữ liệu bí mật tùy ý, dạng key-value |
| kubernetes.io/tls | Chứng thư TLS và khóa riêng, thường dùng các key tls.crt và tls.key |
| kubernetes.io/dockerconfigjson | Thông tin xác thực để kéo image từ registry |
| kubernetes.io/service-account-token | Token gắn với ServiceAccount trong các trường hợp được cấu hình; workload hiện đại thường dùng token ngắn hạn được cấp tự động |

Ví dụ Secret Opaque chỉ thể hiện cấu trúc, không chứa credential thật:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-db-credentials
  namespace: store
type: Opaque
stringData:
  username: <database-username>
  password: <inject-at-deploy-time>
~~~

Không đưa giá trị thật vào manifest được commit vào repository. Placeholder trong ví dụ phải được thay bằng cơ chế cấp bí mật an toàn tại thời điểm triển khai, chẳng hạn hệ thống secret manager hoặc pipeline có kiểm soát.

### Base64 không phải mã hóa bí mật

Trường data của Secret dùng chuỗi Base64 để biểu diễn byte. Base64 chỉ là cách mã hóa biểu diễn, không phải encryption và không ngăn người có quyền đọc Secret lấy lại giá trị gốc.

Trường stringData cho phép gửi dữ liệu dạng văn bản khi tạo hoặc cập nhật Secret; API server chuyển các giá trị này sang data. Nó giúp thao tác thuận tiện hơn nhưng không làm dữ liệu an toàn hơn. Nếu gửi manifest chứa stringData qua Git, log pipeline hoặc công cụ review, bí mật vẫn có nguy cơ bị lộ dưới dạng văn bản rõ.

Secret cũng không tự động được mã hóa khi lưu trong etcd chỉ vì loại tài nguyên mang tên Secret. Cần cấu hình encryption at rest cho dữ liệu API, quản lý khóa mã hóa và kiểm tra chính sách của cluster. Nếu không cấu hình, dữ liệu Secret có thể được lưu dưới dạng có thể đọc được trong datastore của control plane, dù API biểu diễn giá trị bằng Base64.

## 3. Đưa ConfigMap và Secret vào Pod

Pod có thể nhận cấu hình qua biến môi trường hoặc volume. Cách lựa chọn ảnh hưởng đến cách ứng dụng đọc dữ liệu và cập nhật khi cấu hình thay đổi.

### Dùng biến môi trường

Có thể lấy một key cụ thể từ ConfigMap hoặc Secret:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: store
spec:
  containers:
    - name: app
      image: example/catalog:v1
      env:
        - name: APP_ENV
          valueFrom:
            configMapKeyRef:
              name: catalog-config
              key: APP_ENV
        - name: DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: catalog-db-credentials
              key: username
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: catalog-db-credentials
              key: password
~~~

Khi container được tạo, kubelet lấy giá trị tham chiếu và đưa vào môi trường của tiến trình. Biến môi trường tiện lợi với ứng dụng đã hỗ trợ cấu hình theo environment variable. Tuy nhiên, giá trị trong tiến trình đang chạy không tự thay đổi khi ConfigMap hoặc Secret được cập nhật. Thường cần tạo lại Pod hoặc rollout workload để tiến trình nhận giá trị mới.

Tránh truyền bí mật qua đối số dòng lệnh nếu có thể. Đối số có thể xuất hiện trong process listing, log hoặc công cụ chẩn đoán. Biến môi trường cũng có thể bị lộ qua dump tiến trình, endpoint debug hoặc log ứng dụng; cần hạn chế quyền truy cập và tránh ghi chúng ra log.

### Dùng volume mount

ConfigMap hoặc Secret có thể được mount thành các tệp trong container:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: store
spec:
  containers:
    - name: app
      image: example/catalog:v1
      volumeMounts:
        - name: app-config
          mountPath: /etc/catalog
          readOnly: true
        - name: db-credentials
          mountPath: /var/run/secrets/catalog-db
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: catalog-config
    - name: db-credentials
      secret:
        secretName: catalog-db-credentials
        defaultMode: 0400
~~~

Mỗi key thường trở thành một tệp trong thư mục mount. Ứng dụng có thể đọc nội dung tệp khi khởi động hoặc đọc lại khi cần. Secret volume được cung cấp theo cơ chế chỉ đọc; quyền file cần được đặt phù hợp với UID/GID của container và chính sách bảo mật.

Khi ConfigMap hoặc Secret được cập nhật, projected volume thông thường được kubelet cập nhật sau một khoảng trễ phụ thuộc cơ chế đồng bộ và cache. Ứng dụng phải đọc lại tệp hoặc hỗ trợ reload để sử dụng giá trị mới. Mount bằng subPath không nhận cập nhật tự động từ thay đổi của ConfigMap/Secret.

### envFrom

envFrom có thể đưa toàn bộ key trong ConfigMap hoặc Secret thành biến môi trường. Cách này gọn nhưng có thể đưa vào container nhiều giá trị hơn mức cần thiết. Với bí mật, nên tham chiếu đúng key cần dùng để giảm phạm vi dữ liệu xuất hiện trong tiến trình.

## 4. Chọn ConfigMap hay Secret

Quy tắc thực tế là đặt cấu hình không bí mật vào ConfigMap và dữ liệu xác thực hoặc khóa vào Secret. Không nên dựa vào việc giá trị có vẻ khó đoán để coi nó là bí mật.

| Câu hỏi phân loại | Nếu câu trả lời là Có | Hướng xử lý |
|---|---|---|
| Giá trị có cho phép xác thực hoặc cấp quyền không? | Mật khẩu, token, API key, private key | Secret hoặc secret manager |
| Giá trị có thể bị công khai mà không gây rủi ro đáng kể không? | Log level, cổng, feature flag | ConfigMap |
| Giá trị tiết lộ cấu trúc nội bộ hoặc thông tin khách hàng? | Hostname nội bộ, tenant identifier nhạy cảm, metadata vận hành | Áp dụng phân loại nội bộ và giới hạn quyền truy cập phù hợp |
| Giá trị là chứng thư hay khóa riêng? | TLS certificate/private key | Secret loại TLS hoặc hệ thống PKI/secret manager |
| Giá trị chỉ là tham chiếu tới bí mật? | Tên secret, secret path hoặc version | Có thể đặt trong ConfigMap nếu bản thân tham chiếu không nhạy cảm |

Không lưu mật khẩu, token, private key, kubeconfig có credential hoặc nội dung Secret trong ConfigMap. Cũng không nên xem mọi dữ liệu nội bộ là an toàn để công khai; phân loại cần theo chính sách dữ liệu của tổ chức.

## 5. Phạm vi truy cập: namespace và RBAC

ConfigMap và Secret đều là tài nguyên namespaced. Pod tham chiếu chúng trong namespace của chính Pod. Namespace giúp phân tách quản lý và áp dụng policy, nhưng không tự động tạo ranh giới bảo mật tuyệt đối.

RBAC kiểm soát ai hoặc ServiceAccount nào được đọc, tạo, sửa hay xóa Secret. Quyền get, list và watch trên Secret đều có thể làm lộ dữ liệu. Đặc biệt, quyền list/watch có thể cho phép đọc nhiều Secret trong phạm vi namespace, nên cần cấp tối thiểu.

Ví dụ Role chỉ cho phép một ServiceAccount đọc một Secret cụ thể:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: store
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-catalog-db-secret
  namespace: store
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["catalog-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-secret-reader
  namespace: store
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: store
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-catalog-db-secret
~~~

Role này giới hạn quyền đọc vào một tên Secret. Nếu workload nhận Secret qua volume hoặc env do kubelet cung cấp, ứng dụng thường không cần quyền gọi API để đọc Secret. Chỉ cấp quyền API trực tiếp khi ứng dụng thực sự cần truy vấn Secret động.

Có thể kiểm tra quyền:

~~~bash
kubectl auth can-i get secret/catalog-db-credentials -n store --as=system:serviceaccount:store:catalog-reader
kubectl auth can-i list secrets -n store --as=system:serviceaccount:store:catalog-reader
~~~

Lệnh đầu nên trả về yes theo Role minh họa; lệnh thứ hai nên trả về no. Trong môi trường thật, identity dùng cho kiểm tra cần được người vận hành có quyền impersonation cho phép.

Tránh cấp rộng các quyền như cluster-admin, edit hoặc quyền list/watch secrets cho mọi workload. Người có quyền tạo Pod trong namespace có thể có nhiều cách gián tiếp để đọc Secret mà Pod được phép mount. Vì vậy, quyền tạo workload cũng cần được xem là một phần của ranh giới bảo vệ bí mật.

## 6. Bảo vệ Secret khi lưu trong cluster

Secret chỉ là một lớp API abstraction. Cần kết hợp nhiều biện pháp:

1. **Encryption at rest:** cấu hình encryption provider cho dữ liệu Secret trong etcd; quản lý và luân chuyển khóa mã hóa an toàn.
2. **RBAC least privilege:** chỉ cấp quyền cần thiết, ưu tiên get theo resourceNames khi phù hợp; hạn chế list/watch.
3. **Network protection:** bảo vệ đường truyền tới API server bằng TLS và giới hạn truy cập mạng.
4. **Audit:** ghi nhận ai truy cập hoặc thay đổi Secret, bảo vệ audit log và tránh ghi giá trị bí mật vào log.
5. **Control plane security:** hạn chế quyền truy cập etcd, backup etcd và file cấu hình encryption provider.
6. **Namespace và policy:** phân tách workload theo mức tin cậy, áp dụng admission policy và giới hạn ai có thể tạo Pod.
7. **Node security:** bảo vệ filesystem của node, quyền root, swap, debug access và dữ liệu tạm có thể chứa nội dung Secret.

Encryption at rest bảo vệ dữ liệu khi lưu trong datastore hoặc backup theo phạm vi cấu hình. Nó không ngăn một người dùng có quyền đọc Secret qua API hoặc một container đã được phép mount Secret lấy nội dung. RBAC và kiểm soát quyền workload vẫn rất quan trọng.

Kubernetes Secret thường có giới hạn kích thước 1 MiB cho mỗi đối tượng. Không nên dùng Secret làm kho lưu trữ file lớn, dữ liệu nhị phân lớn hoặc hệ thống phân phối khóa chuyên dụng.

## 7. Quản lý bí mật bên ngoài cluster

Trong môi trường production, secret manager chuyên dụng thường cung cấp khả năng quản lý vòng đời bí mật tốt hơn: kiểm soát truy cập tập trung, audit, rotation, versioning và tích hợp với KMS/HSM.

Một số mô hình tích hợp:

| Mô hình | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| Pipeline inject Secret | Pipeline lấy bí mật từ secret manager và tạo/cập nhật Kubernetes Secret | Credential pipeline có quyền lớn; cần hạn chế log và thời gian tồn tại |
| External Secrets Operator | Controller đồng bộ dữ liệu từ secret manager thành Kubernetes Secret | Giá trị vẫn được lưu trong etcd theo cấu hình cluster; cần bảo vệ cả nguồn và bản đồng bộ |
| Secrets Store CSI Driver | Mount bí mật từ provider bên ngoài vào Pod dưới dạng volume | Phụ thuộc provider, node plugin, rotation và khả năng ứng dụng reload |
| Ứng dụng gọi secret manager trực tiếp | Workload xác thực với provider rồi lấy bí mật lúc chạy | Cần identity workload, network path, retry và cache có kiểm soát |

Một hệ thống bên ngoài không tự động làm Kubernetes Secret biến mất. Nếu operator đồng bộ giá trị vào Secret object, cần tiếp tục áp dụng encryption at rest và RBAC cho Secret đó. Nếu mount trực tiếp từ provider qua CSI, cần kiểm tra cách driver giữ dữ liệu trên node và cơ chế cập nhật.

### Identity của workload

Ứng dụng không nên dùng một credential quản trị dùng chung để đọc tất cả bí mật. Hãy cấp identity riêng cho workload, chẳng hạn ServiceAccount được liên kết với cloud workload identity hoặc cơ chế xác thực tương đương. Identity đó chỉ nên được phép truy cập đúng secret path hoặc secret version cần dùng.

Nếu ứng dụng không cần gọi Kubernetes API, có thể tắt tự động mount ServiceAccount token:

~~~yaml
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
~~~

Nếu workload cần gọi API, hãy cấp token theo cơ chế phù hợp và quyền RBAC tối thiểu. Không mount token chỉ vì đó là mặc định; token là thông tin xác thực và cần được bảo vệ như một bí mật.

## 8. Rotation: thay đổi bí mật mà không làm gián đoạn workload

Bí mật cần được luân chuyển khi đến hạn, khi nhân sự hoặc quyền truy cập thay đổi, khi nghi ngờ bị lộ hoặc theo chính sách bảo mật. Rotation có hai phần:

- **Provider-side rotation:** tạo credential hoặc key mới, cập nhật secret manager và có thể duy trì song song credential cũ trong một khoảng chuyển tiếp.
- **Workload adoption:** cung cấp giá trị mới cho Pod và xác nhận ứng dụng đã sử dụng thành công trước khi thu hồi giá trị cũ.

Nếu Secret được đưa vào biến môi trường, Pod đang chạy không tự nhận giá trị mới. Cần rollout hoặc restart có kiểm soát để tiến trình nhận biến mới. Nếu Secret được mount thành volume, kubelet có thể cập nhật nội dung sau một khoảng trễ; ứng dụng cần đọc lại file hoặc có cơ chế reload. Mount qua subPath không nhận cập nhật tự động.

Một quy trình rotation an toàn có thể là:

1. Tạo credential mới ở hệ thống đích, giữ credential cũ còn hiệu lực trong giai đoạn chuyển tiếp nếu hệ thống hỗ trợ.
2. Cập nhật secret manager hoặc Kubernetes Secret qua kênh an toàn.
3. Kích hoạt reload hoặc rollout workload để ứng dụng nhận giá trị mới.
4. Kiểm tra readiness, logs đã được lọc bí mật và kết nối tới dependency.
5. Xác nhận các replica đã dùng credential mới.
6. Thu hồi credential cũ và theo dõi lỗi xác thực sau rotation.

Không thu hồi credential cũ trước khi workload đã chuyển sang credential mới nếu việc đó có thể làm gián đoạn dịch vụ. Với chứng thư TLS, cần tính thời gian phân phối certificate, reload listener và thời hạn certificate cũ.

### Kích hoạt rollout khi cấu hình thay đổi

ConfigMap hoặc Secret thay đổi không tự động tạo rollout cho Deployment. Một cách phổ biến là đưa checksum của cấu hình vào Pod template annotation để mỗi lần nội dung thay đổi, template cũng thay đổi:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<computed-config-checksum>"
~~~

Giá trị checksum cần được pipeline hoặc công cụ render tính từ nội dung cấu hình phù hợp. Không đưa giá trị bí mật thô vào annotation, label hoặc metadata; metadata có thể được đọc rộng hơn Secret. Với secret manager, có thể dùng version identifier hoặc một trigger an toàn không tiết lộ nội dung bí mật.

## 9. Immutable ConfigMap và Secret

ConfigMap và Secret có thể đặt immutable: true để ngăn sửa đổi data sau khi tạo. Điều này hữu ích khi muốn bảo đảm một cấu hình đã phát hành không bị thay đổi âm thầm.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: store
immutable: true
data:
  LOG_LEVEL: info
  HTTP_PORT: "8080"
~~~

Khi cấu hình immutable cần thay đổi, tạo đối tượng mới với tên hoặc version mới rồi cập nhật Pod template để tham chiếu đối tượng mới. Không thể đổi immutable về false hoặc sửa data của đối tượng đã khóa. Cần có quy trình dọn đối tượng cũ sau khi không còn Pod sử dụng.

Immutable không có nghĩa dữ liệu được mã hóa hoặc chỉ người tạo mới đọc được. Nó chỉ ngăn cập nhật dữ liệu sau khi tạo; RBAC và encryption at rest vẫn cần thiết.

## 10. Những nơi không nên lưu bí mật

Không đưa credential vào:

- Git repository, kể cả file values, manifest, sample config hoặc commit đã xóa ở phiên bản sau.
- Dockerfile, image layer, build argument hoặc image environment mặc định.
- ConfigMap, label, annotation, tên resource hoặc metadata dễ được truy cập.
- Log ứng dụng, log pipeline, trace, metric label, error message hoặc crash dump.
- Đối số dòng lệnh có thể quan sát qua process listing.
- Tệp tạm không được bảo vệ hoặc thư mục dùng chung ngoài phạm vi cần thiết.
- Tài liệu hướng dẫn, ticket, chat hoặc ảnh chụp màn hình.

Nếu bí mật đã bị commit vào Git, xóa dòng đó trong commit mới không làm bí mật cũ biến mất khỏi lịch sử. Cần thu hồi hoặc rotate credential, xử lý lịch sử repository theo quy trình của tổ chức và kiểm tra log, artifact, cache hoặc bản sao liên quan.

## 11. Chẩn đoán lỗi cấu hình và bí mật

Khi Pod không khởi động hoặc ứng dụng không kết nối được dependency, hãy xác định lỗi ở bước tham chiếu, phân phối, quyền truy cập hay nội dung cấu hình:

~~~bash
# Xem Pod và sự kiện
kubectl get pods -n store
kubectl describe pod <pod-name> -n store

# Xem tên ConfigMap và Secret, không in nội dung bí mật
kubectl get configmaps -n store
kubectl get secrets -n store

# Kiểm tra quyền của ServiceAccount
kubectl auth can-i get secret/catalog-db-credentials -n store --as=system:serviceaccount:store:catalog-reader

# Xem trạng thái rollout
kubectl rollout status deployment/catalog -n store
kubectl rollout history deployment/catalog -n store
~~~

Không dùng lệnh in toàn bộ Secret ra terminal hoặc log để kiểm tra thông thường. Lệnh get secret -o yaml hiển thị dữ liệu Base64 và có thể làm lộ bí mật trong lịch sử terminal hoặc bản ghi phiên.

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| CreateContainerConfigError | ConfigMap/Secret hoặc key được tham chiếu không tồn tại | Kiểm tra tên, namespace và key trong Pod spec |
| Pod không mount được Secret volume | Secret chưa tồn tại, quyền hoặc lỗi kubelet/volume projection | Xem Pod events, Secret metadata và node/kubelet events |
| Ứng dụng báo thiếu biến môi trường | env/envFrom tham chiếu sai key hoặc Pod chưa được tạo lại | Kiểm tra Pod template và rollout |
| Ứng dụng dùng giá trị cũ | Biến môi trường không tự cập nhật hoặc ứng dụng chưa reload file | Restart/rollout có kiểm soát hoặc triển khai cơ chế reload |
| Forbidden khi đọc Secret qua API | ServiceAccount thiếu quyền RBAC | Kiểm tra Role, RoleBinding và identity thực tế |
| Secret volume chưa đổi nội dung | Kubelet chưa đồng bộ, dùng subPath hoặc ứng dụng giữ cache | Kiểm tra kiểu mount, thời gian đồng bộ và cơ chế reload |
| Xác thực dependency thất bại sau rotation | Workload chưa nhận credential mới hoặc provider đã thu hồi credential cũ | Kiểm tra version, rollout, thời gian chuyển tiếp và trạng thái credential |
| Bí mật xuất hiện trong log | Ứng dụng hoặc pipeline ghi giá trị nhạy cảm | Giới hạn log, xóa/khóa quyền truy cập log theo quy trình và rotate bí mật |

## 12. Ví dụ kết hợp ConfigMap và Secret trong một Deployment

Ví dụ sau đưa cấu hình không bí mật vào ConfigMap, credential vào Secret và mount một tệp cấu hình cho ứng dụng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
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
      containers:
        - name: app
          image: example/catalog:v1
          env:
            - name: APP_ENV
              valueFrom:
                configMapKeyRef:
                  name: catalog-config
                  key: APP_ENV
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-db-credentials
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-db-credentials
                  key: password
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog
              readOnly: true
            - name: tls
              mountPath: /var/run/tls
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-config
        - name: tls
          secret:
            secretName: catalog-tls
            items:
              - key: tls.crt
                path: tls.crt
              - key: tls.key
                path: tls.key
            defaultMode: 0400
~~~

Manifest giả định ConfigMap catalog-config, Secret catalog-db-credentials và Secret catalog-tls đã được tạo trong namespace store bằng quy trình an toàn. Không thêm giá trị thật vào YAML này. Chỉ cấp các key ứng dụng cần dùng; không mount toàn bộ Secret nếu workload chỉ cần một phần dữ liệu.

Sau khi triển khai, cần xác minh Pod Ready, ứng dụng đọc được cấu hình, TLS certificate hợp lệ và kết nối database thành công. Khi rotation, phải bảo đảm ứng dụng reload certificate/credential hoặc rollout Pod theo kế hoạch.

## 13. Checklist thiết kế cấu hình và bí mật

- Phân loại từng giá trị theo hậu quả nếu bị lộ.
- Đặt dữ liệu không bí mật vào ConfigMap; đặt credential và khóa vào Secret hoặc secret manager.
- Không commit giá trị bí mật thật vào Git hoặc manifest.
- Dùng namespace, RBAC và ServiceAccount riêng cho workload.
- Chỉ cấp quyền get/list/watch Secret khi thật sự cần; ưu tiên quyền hẹp theo resource.
- Cấu hình encryption at rest cho Secret trong etcd và bảo vệ khóa mã hóa.
- Chọn env hoặc volume theo khả năng reload của ứng dụng.
- Kiểm thử cách cập nhật ConfigMap/Secret và kích hoạt rollout.
- Thiết kế rotation có giai đoạn chuyển tiếp, xác nhận workload đã dùng giá trị mới rồi mới thu hồi giá trị cũ.
- Kiểm tra log, trace, metric, debug endpoint và artifact để tránh lộ bí mật.
- Theo dõi audit và kiểm thử quy trình khôi phục khi secret manager hoặc provider tạm thời không truy cập được.

## 14. Tự kiểm tra mức độ hiểu

1. ConfigMap có phù hợp để lưu mật khẩu database không? **Không.** Mật khẩu là dữ liệu bí mật và phải được quản lý bằng Secret hoặc secret manager.
2. Base64 trong trường data của Secret có phải encryption không? **Không.** Base64 chỉ là cách biểu diễn byte; cần encryption at rest để bảo vệ dữ liệu lưu trong etcd.
3. Secret thay đổi có làm biến môi trường của tiến trình đang chạy thay đổi không? **Không.** Cần tạo lại Pod/rollout để tiến trình nhận giá trị mới.
4. Secret volume có tự cập nhật khi Secret thay đổi không? **Kubelet có thể cập nhật nội dung volume sau một khoảng trễ; ứng dụng phải đọc lại file. Mount bằng subPath không nhận cập nhật tự động.**
5. Vì sao quyền list Secret cần hạn chế? **Vì list có thể làm lộ nhiều Secret trong namespace, vượt quá nhu cầu đọc một bí mật cụ thể.**
6. Encryption at rest có thay thế RBAC không? **Không.** Người có quyền đọc qua API vẫn có thể lấy nội dung Secret đã giải mã.
7. Khi rotation, vì sao không nên thu hồi credential cũ quá sớm? **Vì một số replica có thể chưa nhận credential mới; thu hồi sớm có thể làm gián đoạn workload.**

Phân biệt cấu hình công khai, dữ liệu nhạy cảm và bí mật giúp chọn đúng cơ chế lưu trữ và kiểm soát truy cập. ConfigMap dành cho cấu hình không bí mật; Secret hoặc secret manager dành cho credential và khóa. Base64 không bảo vệ dữ liệu, vì vậy cần encryption at rest, RBAC tối thiểu, audit và bảo vệ node/control plane. Khi cấu hình hoặc bí mật thay đổi, phải tính đến cách ứng dụng nhận giá trị mới, cơ chế reload/rollout và quy trình rotation để workload tiếp tục hoạt động an toàn.
