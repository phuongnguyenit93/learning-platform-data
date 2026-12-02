# Triển khai cấu hình và bí mật cho workload Kubernetes trên Alibaba Cloud ACK

## 1. Bối cảnh và mục tiêu

Trong chương **Triển khai và vận hành Kubernetes** của module **CLOUD_PROVIDERS_ALIBABA**, các ứng dụng thường chạy dưới dạng Deployment, StatefulSet, Job hoặc CronJob trên **Container Service for Kubernetes (ACK)**. Một ứng dụng Spring Boot có thể cần địa chỉ ApsaraDB RDS, tên bucket OSS, endpoint nội bộ, ngưỡng timeout, feature flags và mật khẩu database. Nếu đóng tất cả vào image, mỗi lần chỉnh cấu hình phải build lại image; nếu đưa tất cả vào ConfigMap thì vô tình làm lộ thông tin nhạy cảm.

Kubernetes tách cấu hình khỏi container image bằng các tài nguyên như **ConfigMap** và **Secret**, sau đó đưa giá trị vào Pod qua **environment variables**, **files/volumes** hoặc cơ chế tích hợp với hệ thống quản lý bí mật. Alibaba Cloud bổ sung bối cảnh vận hành qua **ACK**, **Resource Access Management (RAM)**, **Key Management Service (KMS)** và các phương án Secret Manager/integration tùy phiên bản, region và điều kiện sản phẩm.

Mục tiêu của bài:

1. Phân loại dữ liệu nên nằm trong image, ConfigMap, Secret, Secret Manager hoặc trong hệ thống dữ liệu nghiệp vụ.
2. Hiểu cách ConfigMap/Secret được tạo, đặt tên, giới hạn theo namespace và tham chiếu trong Deployment/Pod.
3. Triển khai cấu hình dạng **env**, **envFrom**, **valueFrom**, **ConfigMap volume**, **Secret volume** và **projected volume**.
4. Giải thích tác động của thay đổi cấu hình: vì sao env không tự cập nhật, volume có thể cập nhật có độ trễ và **subPath** có ngoại lệ.
5. Bảo vệ Secret bằng RBAC, phân quyền cloud, mã hóa khi lưu trữ, quản lý khóa, giới hạn Pod/namespace và kiểm soát log.
6. Thiết kế quy trình **secret rotation**, rollout, kiểm tra ứng dụng đã nhận phiên bản mới và rollback.
7. So sánh Secret nội bộ Kubernetes với cách đồng bộ/mount bí mật từ KMS hoặc kho bí mật bên ngoài khi ACK hỗ trợ.
8. Vận hành cấu hình qua CI/CD, Helm, Kustomize hoặc GitOps mà không commit plaintext secret.
9. Chẩn đoán lỗi Pod do thiếu key, sai namespace, quyền volume, cấu hình ứng dụng và token hết hạn.
10. Thực hành với workload Spring Boot kết nối database/OSS, dùng config không nhạy cảm và credentials tách riêng.

**Phạm vi:** Các mẫu YAML dùng Kubernetes API ổn định phổ biến; tính năng ACK/KMS, tên add-on, cách tích hợp, quota và chi phí cần xác nhận theo **phiên bản ACK, region, loại cluster và tài khoản** tại thời điểm triển khai. Ví dụ không chứa credential thật và không được xem là cấu hình production có thể áp dụng nguyên trạng.

## 2. Tại sao cấu hình phải tách khỏi image?

Image nên chứa **code, runtime và dependency** được phát hành bất biến; môi trường triển khai cung cấp thông tin thay đổi theo nơi chạy.

| Loại dữ liệu | Ví dụ | Nơi lưu phù hợp | Lý do |
| --- | --- | --- | --- |
| Giá trị build bất biến | JAR, thư viện, cấu hình mặc định không nhạy cảm | Image | Tái lập được |
| Cấu hình triển khai không bí mật | Log level, timeout, feature flags, tên endpoint nội bộ | ConfigMap hoặc cấu hình triển khai | Thay đổi theo môi trường |
| Thông tin xác thực | DB password, API key, token ký, private key | Secret hoặc kho bí mật được quản lý | Cần hạn chế đọc, rotate và audit |
| Credential tạm cho dịch vụ cloud | Quyền truy cập OSS qua workload identity | RAM role/RRSA nếu hỗ trợ | Hạn chế AccessKey dài hạn |
| Dữ liệu nghiệp vụ | Hồ sơ người dùng, giao dịch, cấu hình tenant lớn | Database/OSS hoặc dịch vụ phù hợp | Không phải config tĩnh của Pod |
| Chứng thư công khai | CA bundle/public certificate | ConfigMap hoặc cơ chế trust quản trị | Không cần coi mọi certificate là secret |
| TLS private key | Key ký TLS | Secret kiểu TLS hoặc external secret manager | Mất key gây sự cố nghiêm trọng |

Tách cấu hình giúp dùng **một image digest** cho dev, staging và production, nhưng cần kiểm soát không cho môi trường staging đọc credential production. Cùng một image không có nghĩa mọi môi trường có cùng quyền.

### 2.1. Những câu hỏi cần tự hỏi trước khi lưu một giá trị

- Ai cần đọc giá trị: ứng dụng, operator, CI, node hay toàn bộ namespace?
- Nếu lộ giá trị, kẻ tấn công có thể làm gì?
- Giá trị có cần đổi nóng không? Ứng dụng có đọc lại được không?
- Có hạn sử dụng/rotation không?
- Kích thước và tần suất cập nhật có phù hợp ConfigMap/Secret không?
- Cần version, audit, rollback và quy trình phê duyệt ra sao?
- Có thể dùng RAM role/identity thay cho lưu token tĩnh không?

**Không dùng ConfigMap cho mật khẩu chỉ vì nó dễ tạo. Không dùng Secret làm kho chứa file lớn hoặc database ứng dụng.**

## 3. Tổng quan ConfigMap và Secret

**ConfigMap** lưu các cặp key/value cho dữ liệu **không nhạy cảm**. Các giá trị có thể là chuỗi đơn hoặc nội dung file cấu hình dưới một key.

**Secret** có API gần giống nhưng dành cho dữ liệu nhạy cảm. Kubernetes hỗ trợ những kiểu Secret khác nhau, ví dụ **Opaque**, **kubernetes.io/tls** và **kubernetes.io/dockerconfigjson**.

| Thuộc tính | ConfigMap | Secret |
| --- | --- | --- |
| Mục đích | Cấu hình không bí mật | Credential, token, private key |
| Phạm vi | Namespaced | Namespaced |
| Dữ liệu thường dùng | data, binaryData | data, stringData khi ghi |
| Giá trị dạng data | Chuỗi UTF-8 | Base64 trong biểu diễn API YAML/JSON |
| Có thể đưa vào env? | Có | Có |
| Có thể mount thành file? | Có | Có |
| Tự cập nhật env trong container đang chạy? | Không | Không |
| Volume có thể nhận cập nhật? | Có độ trễ với điều kiện hỗ trợ | Có độ trễ với điều kiện hỗ trợ |
| Tự động mã hóa toàn vẹn khi lưu? | Không có bảo đảm đó | Không mặc định chỉ vì là Secret |
| Cần Kubernetes RBAC? | Có | Đặc biệt chặt |
| Dung lượng phù hợp | Nhỏ; ConfigMap thông thường tối đa 1 MiB | Nhỏ; một Secret thông thường tối đa 1 MiB |

### 3.1. Secret không đồng nghĩa dữ liệu đã được bảo vệ tuyệt đối

**data** trong Secret manifest là **base64**, không phải thuật toán mã hóa. Người có thể đọc Secret value thường giải mã được nội dung. Kubernetes Secret cần nhiều lớp bảo vệ:

- Quyền truy cập Kubernetes API và **RBAC**.
- **Encryption at rest** cho dữ liệu Secret trong etcd nếu được cấu hình trên control plane/ACK.
- Bảo vệ đường truyền qua TLS và danh tính node/kubelet.
- Quyền đọc Secret đối với Pod và người triển khai.
- Quản lý Secret ngoài Git, audit, rotation và revoke.
- Bảo vệ process environment, memory, file mount và log ứng dụng.

Việc bật một tùy chọn mã hóa ở control plane **không ngăn** Pod được phép truy cập Secret đọc được giá trị; mã hóa at rest giải quyết một lớp rủi ro khác.

### 3.2. Kích thước giới hạn và phạm vi namespace

ConfigMap và Secret nên chứa cấu hình nhỏ. Mặc dù giới hạn tối đa phổ biến là khoảng **1 MiB mỗi tài nguyên**, không nên đợi chạm trần vì mỗi lần cập nhật và watch cũng tiêu tốn tài nguyên API server/etcd/node.

ConfigMap trong namespace **team-a** không tự được mount bởi Pod trong namespace **team-b**. Secret cũng vậy. Nếu nhiều namespace cần chung cấu hình, nên có pipeline quản trị/phân phối và review chứ không coi Secret ở **default** là toàn cluster.

## 4. Cấu trúc ConfigMap và ví dụ

Một ConfigMap đơn giản:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-settings
  namespace: shop-lab
  labels:
    app: shop-api
    managed-by: platform
data:
  LOG_LEVEL: "INFO"
  REQUEST_TIMEOUT_SECONDS: "10"
  FEATURE_NEW_CHECKOUT: "false"
  OSS_BUCKET_NAME: "shop-assets-sandbox"
~~~

Các giá trị trong **data** là chuỗi. Đừng ghi boolean hoặc số không đặt trong dấu nháy với kỳ vọng Kubernetes tự coi là kiểu đó; khi ứng dụng đọc env, giá trị luôn là **chuỗi**, cần parse sang boolean/integer đúng cách.

### 4.1. Lưu cấu hình theo file

Một key trong ConfigMap có thể chứa cả một file YAML:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-spring-config
  namespace: shop-lab
data:
  application.yaml: |
    server:
      port: 8080
      shutdown: graceful
    spring:
      datasource:
        url: jdbc:mysql://db.example.internal:3306/shop
    logging:
      level:
        root: INFO
    shop:
      feature:
        checkout-v2: false
      external:
        request-timeout: 10s
~~~

Địa chỉ database trên là **placeholder**, không phải endpoint ApsaraDB RDS thật. Nếu một endpoint chứa thông tin hạ tầng nhạy cảm theo chính sách tổ chức, cũng cần xem xét phạm vi bảo vệ thích hợp. **Username/password** không xuất hiện trong ConfigMap này.

Khi mount volume ở đường dẫn **/etc/shop/config**, key **application.yaml** trở thành file **/etc/shop/config/application.yaml**, sau đó ứng dụng có thể được cấu hình để đọc file đó.

### 4.2. Những kiểu key cần lưu ý

- Key trong **data** thường dùng làm tên file; cần tuân quy tắc Kubernetes về tên key.
- Nếu dùng **envFrom**, key không hợp lệ dưới dạng tên environment variable sẽ bị bỏ qua hoặc sinh Event cảnh báo theo phiên bản.
- File cấu hình có dấu chấm như **application.yaml** phù hợp volume, nhưng không nên tùy tiện đưa nguyên nó qua envFrom như một tên biến môi trường.
- Cần phân biệt key viết hoa có gạch dưới dùng cho env với key file YAML/JSON có dấu chấm.

## 5. Tạo, xem và cập nhật ConfigMap

Các lệnh sau minh họa trong **namespace sandbox**, không được chạy trên production nếu chưa có phê duyệt.

~~~bash
# Bảo đảm namespace test đã được cấp quyền quản trị phù hợp
kubectl create namespace shop-lab

# Xem các ConfigMap trong namespace
kubectl -n shop-lab get configmaps

# Sau khi áp dụng manifest do đội vận hành duyệt:
kubectl -n shop-lab get configmap shop-api-settings
kubectl -n shop-lab describe configmap shop-api-settings
~~~

Trong triển khai thực tế, lưu manifest ConfigMap **không bí mật** trong Git và dùng **kubectl apply -f**, Helm, Kustomize hoặc GitOps. Ví dụ:

~~~bash
# Giả định file được tạo bởi pipeline cấu hình, không phải file bí mật.
kubectl apply -f shop-api-configmap.yaml
kubectl -n shop-lab get configmap shop-spring-config
~~~

### 5.1. Dùng lệnh tạo từ file

~~~bash
# Chỉ tham khảo cú pháp, file application.yaml phải không chứa password/token.
kubectl -n shop-lab create configmap shop-spring-config \
  --from-file=application.yaml=./application.yaml
~~~

Lệnh **create** sẽ lỗi nếu ConfigMap cùng tên đã tồn tại, đó là điều kiện cần xử lý chứ không nên xóa tài nguyên đang dùng. Với GitOps, ưu tiên manifest định nghĩa và reconcile có kiểm soát.

### 5.2. binaryData không phải secret

ConfigMap có **binaryData** cho dữ liệu dạng byte mã hóa base64 trong biểu diễn API. Đừng nhầm nó là phương án mã hóa bí mật: ai có quyền đọc ConfigMap vẫn có thể giải mã. Với private key hoặc credential, chọn Secret hoặc kho bí mật chuyên dụng.

## 6. Secret: kiểu dữ liệu và vòng đời

Các kiểu Kubernetes Secret thường gặp:

| Secret type | Dùng cho | Ghi chú |
| --- | --- | --- |
| **Opaque** | DB password, API token, khóa ứng dụng | Loại thông dụng cho dữ liệu tùy ý |
| **kubernetes.io/tls** | TLS certificate và private key | Có key như tls.crt, tls.key; phải quản lý rotation |
| **kubernetes.io/dockerconfigjson** | Xác thực pull private container image | Dùng qua imagePullSecrets; không phải app database password |
| **kubernetes.io/basic-auth** | username/password cơ bản | Cấu trúc được quy ước |
| **kubernetes.io/ssh-auth** | SSH private key | Bảo vệ đặc biệt và hạn chế nhu cầu |
| **bootstrap.kubernetes.io/token** | Bootstrap token theo quy trình cụ thể | Không dùng như một kho credential tùy ý |

**ServiceAccount token** ngày nay thường được cấp bằng **projected, time-bound tokens** qua TokenRequest API. Không nên mặc định tạo thủ công Secret dạng legacy **kubernetes.io/service-account-token** cho mọi Pod.

### 6.1. Cách thể hiện data và stringData

Secret ví dụ với giá trị minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: shop-db-credentials-demo
  namespace: shop-lab
type: Opaque
stringData:
  username: "DEMO_USER_NOT_FOR_PRODUCTION"
  password: "REPLACE_FROM_APPROVED_SECRET_SOURCE"
~~~

**Cảnh báo:** Manifest trên chỉ dùng giải thích. **Không commit plaintext production secret** vào Git, ticket, log hoặc ví dụ. Trường **stringData** được API server chuyển thành **data** khi tiếp nhận và không nên xem là trường bền vững trả lại như đã nhập. **stringData** còn có những hạn chế khi dùng server-side apply; cần đọc Kubernetes docs nếu lựa chọn công cụ đó.

Đối với dữ liệu **data**, các giá trị biểu diễn bằng base64. Đừng tự tưởng một giá trị base64 che được password khỏi người đọc manifest hoặc log.

### 6.2. Tạo Secret trong hệ thống thật bằng cách nào?

Những phương án nên cân nhắc theo độ nhạy cảm và khả năng nền tảng:

1. Secret do **secret management controller** đồng bộ từ kho bí mật ngoài cluster.
2. Mount bí mật trực tiếp qua **CSI Secrets Store** hoặc integration hỗ trợ để giảm việc lưu Secret lâu dài trong Kubernetes API.
3. CI/CD lấy secret từ kho được phê duyệt và tạo/cập nhật Kubernetes Secret qua kênh bảo mật, không viết plaintext vào Git/log.
4. Secret được cấp bởi platform team với RBAC rất hẹp và vòng đời rotation.

Một ví dụ không nên làm ở production là:

~~~text
kubectl create secret generic shop-db --from-literal=password=REAL_PASSWORD
~~~

Cách này có thể làm lộ giá trị qua shell history, process arguments hoặc log CI, nên chỉ được nêu như **anti-pattern**. Nên đưa credential qua secret manager/identity và cơ chế Secret delivery đã được duyệt.

## 7. Đưa ConfigMap/Secret vào Pod qua environment variables

Đây là cách thuận tiện khi ứng dụng hỗ trợ cấu hình bằng env.

### 7.1. Một biến từ một key

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-env-demo
  namespace: shop-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api-env-demo
  template:
    metadata:
      labels:
        app: shop-api-env-demo
    spec:
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          env:
            - name: APP_LOG_LEVEL
              valueFrom:
                configMapKeyRef:
                  name: shop-api-settings
                  key: LOG_LEVEL
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: password
~~~

Image domain, resource name và password là **placeholder**; manifest không thể chạy nếu chưa tạo đủ tài nguyên, chưa thay image bằng bản có thật và chưa đáp ứng điều kiện cluster.

### 7.2. envFrom để nhập nhiều key

~~~yaml
envFrom:
  - configMapRef:
      name: shop-api-settings
  - secretRef:
      name: shop-runtime-flags
~~~

Trong ví dụ, key hợp lệ trở thành environment variables trong container. Dùng envFrom cần tránh **trùng tên key**: thứ tự nguồn và những biến được khai báo tường minh có quy tắc ưu tiên của Kubernetes, nên phải kiểm tra PodSpec và kết quả thực, không dựa vào may rủi. Với Secrets, import toàn bộ các key có thể tiết lộ dữ liệu ứng dụng không cần dùng.

**Ưu tiên secretKeyRef cho từng key cần thiết** nếu muốn giới hạn mức dữ liệu được expose và dễ review.

### 7.3. optional không thay được quy trình quản trị

Có thể cấu hình **optional: true** cho tham chiếu key/ConfigMap/Secret trong những trường hợp thiếu cấu hình vẫn cho phép ứng dụng chạy. Nhưng không nên dùng optional để che việc thiếu password bắt buộc: ứng dụng có thể khởi động với default không an toàn hoặc lỗi muộn khi có traffic.

## 8. Thay đổi ConfigMap/Secret có làm env tự đổi không?

**Không.** Environment variables của container được thiết lập khi tiến trình được tạo. Nếu bạn sửa ConfigMap hoặc Secret trong Kubernetes API, những biến đã đưa vào Pod/container đang chạy thường **không được cập nhật tự động**.

Ví dụ:

~~~text
10:00  ConfigMap LOG_LEVEL=INFO
10:05  Pod A khởi chạy, nhận APP_LOG_LEVEL=INFO
10:10  ConfigMap đổi LOG_LEVEL=DEBUG
10:11  Pod A vẫn nhìn thấy APP_LOG_LEVEL=INFO
10:15  Tạo Pod B mới, nếu tham chiếu đúng: APP_LOG_LEVEL=DEBUG
~~~

Muốn ứng dụng nhận env mới, phải **tạo lại container/Pod**, thường bằng rollout Deployment.

### 8.1. Rollout restart

~~~bash
# Chỉ dùng sau khi đã đánh giá tác động rollout và có quyền thay đổi
kubectl -n shop-lab rollout restart deployment/shop-api-env-demo
kubectl -n shop-lab rollout status deployment/shop-api-env-demo --timeout=180s
~~~

Các lệnh này cần được chạy trên **cluster và namespace đã xác minh**, không phải một cluster shared production mặc định. Nếu database secret mới chưa hoạt động, restart toàn bộ Pod có thể khiến dịch vụ mất kết nối; cần chuẩn bị rotation trước.

### 8.2. Đừng ngầm dựa vào restart ngẫu nhiên

Nếu config/secret thay đổi nhưng Pod không được rollout, hai phiên bản Pod có thể dùng cấu hình khác nhau. Một đợt node replacement khiến Pod mới lấy config mới còn Pod cũ vẫn dùng config cũ, dẫn đến lỗi khó tái hiện.

Hãy thiết kế rõ: **ai chịu trách nhiệm trigger rollout khi config thay đổi** và có gate kiểm tra thế nào.

## 9. Mount ConfigMap và Secret dưới dạng files

Mount volume phù hợp khi ứng dụng đọc file cấu hình như **application.yaml**, truststore, chứng chỉ TLS hoặc secret dạng file.

### 9.1. ConfigMap volume

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-config-file
  namespace: shop-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api-config-file
  template:
    metadata:
      labels:
        app: shop-api-config-file
    spec:
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          volumeMounts:
            - name: app-config
              mountPath: /etc/shop/config
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: shop-spring-config
~~~

Sau khi mount, container có thể thấy **/etc/shop/config/application.yaml**. Ứng dụng vẫn cần biết đường dẫn và cách đọc file; Kubernetes không tự yêu cầu Spring Boot nạp một file bất kỳ nếu không cấu hình đúng.

### 9.2. Secret volume

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-volume-demo
  namespace: shop-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/learning/shop-api:v1
      volumeMounts:
        - name: db-secret
          mountPath: /run/app-secrets
          readOnly: true
  volumes:
    - name: db-secret
      secret:
        secretName: shop-db-credentials
        defaultMode: 288
~~~

Ở đây **defaultMode: 288** là dạng thập phân của quyền file **0440** trong Unix. Đó chỉ là một lựa chọn minh họa; chủ sở hữu tệp và nhóm tiến trình trong container phải được xem xét để ứng dụng **thực sự đọc được** mà không mở quyền quá rộng. Trạng thái mount readOnly không có nghĩa container khác cùng Pod không thể đọc secret nếu nó cũng được mount.

### 9.3. Chỉ mount key được phép

Có thể dùng **items** để chọn key và tên file:

~~~yaml
volumes:
  - name: db-secret
    secret:
      secretName: shop-db-credentials
      items:
        - key: password
          path: db-password
~~~

Như vậy chỉ key được chọn xuất hiện trong volume tương ứng. Nếu key bắt buộc không tồn tại, Pod có thể không mount thành công; **optional** chỉ dùng nếu ứng dụng được thiết kế để thiếu giá trị.

## 10. Đưa Secret vào cấu hình Spring Boot

Spring Boot có nhiều cách lấy cấu hình từ env, file và config tree. Nên chọn **một hợp đồng cấu hình có thể test**, tránh cùng lúc khai báo trùng giá trị ở nhiều nguồn.

### 10.1. Mẫu phổ biến dùng env cho password

Ví dụ Spring Boot có thể nhận:

~~~text
SPRING_DATASOURCE_URL=jdbc:mysql://db.example.internal:3306/shop
SPRING_DATASOURCE_USERNAME=<from-secretKeyRef>
SPRING_DATASOURCE_PASSWORD=<from-secretKeyRef>
~~~

Địa chỉ database có thể đến từ ConfigMap, username/password từ Secret. Điểm yếu là giá trị env **không đổi trong tiến trình**, vì vậy rotation thường đòi rollout/restart và kiểm thử database connections.

### 10.2. Config tree từ Secret volume

Với Spring Boot phiên bản hỗ trợ **configtree**, có thể mount Secret thành file có tên là property key, sau đó import thư mục như một nguồn cấu hình:

~~~yaml
# Chỉ là phần liên quan trong container của Deployment đã có
env:
  - name: SPRING_CONFIG_IMPORT
    value: "optional:configtree:/run/app-secrets/"
volumeMounts:
  - name: db-secret
    mountPath: /run/app-secrets
    readOnly: true
volumes:
  - name: db-secret
    secret:
      secretName: shop-spring-db-secret
~~~

Một Secret tương ứng có thể chứa các key tên **spring.datasource.username** và **spring.datasource.password**. Tài liệu Spring Boot phiên bản dùng trong ứng dụng quyết định cách import/precedence. Việc file Secret thay đổi **không bảo đảm** DataSource/JDBC pool tự kết nối bằng mật khẩu mới: ứng dụng có thể chỉ đọc config một lần lúc startup.

### 10.3. Ưu và nhược điểm env so với files

| Tiêu chí | Env secret | File-mounted secret |
| --- | --- | --- |
| Dễ dùng với nhiều framework | Cao | Cần app hiểu path hoặc config import |
| Giá trị tự đổi trong process | Không | File có thể đổi nhưng app phải đọc lại |
| Nguy cơ lộ qua crash dump/process diagnostics | Có | Có nguy cơ khác qua filesystem/debug |
| Có thể hạn chế key được mount | Qua secretKeyRef | Qua items |
| Quyền file Unix | Không áp dụng | Cần defaultMode/ownership/fsGroup |
| Khả năng ứng dụng đọc thay đổi | Thường cần restart | Có thể reload nếu ứng dụng hỗ trợ |
| Secret cũ trong memory | Có thể còn đến hết process | Cũng có thể còn trong app/cache |
| Phù hợp key/cert nhiều dòng | Khó đọc/escape hơn | Thường thuận tiện |

Không khẳng định volume mặc nhiên an toàn hơn trong mọi tình huống: Pod đã bị compromise có thể đọc Secret mà nó có quyền truy cập, dù Secret được đưa qua env hay file.

## 11. Volume update, kubelet sync và ngoại lệ subPath

Với ConfigMap/Secret volume thông thường, Kubernetes **có thể cập nhật nội dung file sau khi nguồn thay đổi**, nhưng việc cập nhật **không tức thời**. Kubelet cần nhận cập nhật và đồng bộ volume; độ trễ phụ thuộc chiến lược watch/cache/sync.

~~~mermaid
sequenceDiagram
    participant O as Platform/GitOps
    participant A as Kubernetes API
    participant K as Kubelet
    participant V as ConfigMap/Secret volume
    participant P as Process ứng dụng
    O->>A: Update ConfigMap hoặc Secret
    A-->>K: Watch/cache cập nhật theo cơ chế
    K->>V: Đồng bộ file volume có độ trễ
    P->>V: Đọc lại file khi ứng dụng hỗ trợ
    V-->>P: Nội dung mới
~~~

**Điều kiện:** App phải **chủ động đọc lại file** hoặc có file-watch/reload mechanism. Nếu ứng dụng nạp config một lần lúc start, file có thay đổi cũng không khiến logic áp dụng ngay.

### 11.1. subPath thường không nhận cập nhật tự động

Ví dụ:

~~~yaml
volumeMounts:
  - name: app-config
    mountPath: /app/application.yaml
    subPath: application.yaml
    readOnly: true
~~~

**ConfigMap/Secret được mount bằng subPath không nhận các bản cập nhật tự động như mount volume thông thường.** Đây là lỗi vận hành hay gặp: operator sửa ConfigMap nhưng file trong Pod không đổi. Khi cần reload động, ưu tiên mount thư mục hoặc thiết kế rollout Pod rõ ràng.

### 11.2. Ứng dụng theo dõi file cũng cần xử lý an toàn

Kubernetes có thể thay đổi symlink/target file theo cơ chế atomic writer của projected volumes. Một file watcher chỉ theo dõi inode cũ có thể không thấy bản mới. Hãy kiểm thử cơ chế reload trên đúng container runtime và thư viện; không mặc định mọi library FileWatchService đều tương đương.

## 12. Projected volumes và lựa chọn cấu hình nhiều nguồn

**Projected volume** cho phép kết hợp dữ liệu từ nhiều nguồn được Kubernetes hỗ trợ trong một volume, ví dụ ConfigMap, Secret và Downward API.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: projected-demo
  namespace: shop-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/learning/shop-api:v1
      volumeMounts:
        - name: runtime-data
          mountPath: /run/runtime-data
          readOnly: true
  volumes:
    - name: runtime-data
      projected:
        sources:
          - configMap:
              name: shop-api-settings
              items:
                - key: LOG_LEVEL
                  path: config/log-level
          - secret:
              name: shop-db-credentials
              items:
                - key: password
                  path: secrets/db-password
          - downwardAPI:
              items:
                - path: pod/name
                  fieldRef:
                    fieldPath: metadata.name
~~~

Projected volume có thể thuận tiện cho sidecar và ứng dụng cần một cây thư mục cấu hình, nhưng cần cân nhắc **trùng path** và quyền file. Khi hai nguồn cùng muốn tạo một đường dẫn, kết quả phải theo quy tắc Kubernetes và không nên thiết kế dựa vào overwrite mơ hồ.

### 12.1. Downward API không phải kho secret

Downward API cung cấp metadata của Pod như tên Pod, namespace, một số labels/annotations và thông tin tài nguyên được hỗ trợ. Nó không phải cơ chế lấy DB password hay API key.

### 12.2. ServiceAccount projected token

Projected volumes còn có khả năng cung cấp **serviceAccountToken** với thời hạn và audience, phục vụ gọi Kubernetes API hoặc tích hợp workload identity theo cấu hình. Token này khác với **imagePullSecret** dùng để kéo private image trước khi container khởi chạy.

Không tự cho rằng token Kubernetes có thể gọi Alibaba Cloud OSS/ACR hoặc KMS nếu chưa có cơ chế RRSA/federation/identity tương thích được cấu hình.

## 13. Mã hóa Secret và quản lý khóa trong ACK

### 13.1. Ba lớp cần bảo vệ khác nhau

Một Kubernetes Secret có thể đi qua những nơi sau:

~~~mermaid
flowchart TD
    Source["Kho bí mật hoặc CI có quyền"] --> API["Kubernetes API Server"]
    API --> ETCD["Dữ liệu lưu trữ control plane / etcd"]
    API --> KUBELET["Kubelet của node chạy Pod"]
    KUBELET --> VOL["Secret volume hoặc env khi container start"]
    VOL --> APP["Ứng dụng trong Pod"]
    APP --> TARGET["ApsaraDB RDS / dịch vụ khác"]
~~~

Chính sách bảo vệ cần xét:

| Bề mặt | Mối nguy | Biện pháp |
| --- | --- | --- |
| Git/CI | Plaintext secret bị commit hoặc xuất ra logs | Secret manager, CI masking, quy trình review |
| Kubernetes API | Người dùng/automation đọc Secret trái quyền | RBAC, admission policy, audit |
| Control plane storage | Dữ liệu at-rest bị truy cập | Encryption at rest, quản trị khóa KMS |
| Node/kubelet | Credential nằm trên node phục vụ Pod | Harden node, giới hạn quyền, patching |
| Pod volume/env | App hoặc tiến trình bị xâm nhập đọc credential | Least privilege, file permissions, Pod isolation |
| Log/debug | Secret in qua env dump, stack trace, crash dump | Redaction, hạn chế exec/debug, retention |
| Network | Truyền Secret hoặc kết nối backend bị nghe lén | TLS, certificate verification, network rules |
| Downstream | Token bị lộ vẫn có quyền quá rộng | Short TTL, rotation, revoke, DB account scope |

**Mã hóa at rest không thay thế kiểm soát người có quyền đọc qua API.** Một Pod được phép dùng Secret vẫn có thể đọc nội dung Secret qua volume/env.

### 13.2. Kubernetes encryption at rest và Alibaba Cloud KMS

Vanilla Kubernetes hỗ trợ **EncryptionConfiguration** của API server để mã hóa những tài nguyên được chọn khi lưu trong etcd. Trên ACK managed cluster, cấu hình control plane do dịch vụ quản lý; các lựa chọn mã hóa Secret và liên kết **Alibaba Cloud Key Management Service (KMS)** phải tuân theo khả năng chính thức của loại cluster.

Quy trình kiểm tra:

1. Xác định loại ACK cluster, phiên bản Kubernetes và region.
2. Kiểm tra tài liệu/Console về **Secret encryption at rest** và integration KMS được hỗ trợ.
3. Xác định key ownership, IAM/RAM, key policy, rotation, backup/restore và chi phí.
4. Bật tính năng qua **phương thức quản trị được ACK hỗ trợ**, không tự sửa file encryption config trên control plane managed.
5. Xác minh trạng thái mã hóa, audit API/KMS và phương án rollback/khôi phục.
6. Xem ảnh hưởng nếu KMS/key unavailable hoặc key bị disabled/deleted.

**Không khẳng định rằng mọi ACK cluster đã bật mã hóa Secret bằng KMS theo mặc định.** Trạng thái phải được xác minh trên cluster thực tế.

### 13.3. Hai loại rotation khác nhau

- **Rotate encryption key:** thay/đổi khóa dùng để mã hóa dữ liệu at rest hoặc cơ chế envelope encryption. Điều này **không đồng nghĩa** password database thay đổi.
- **Rotate application credential:** đổi DB password/API token/TLS private key thực tế, cập nhật nơi ứng dụng lấy Secret và kiểm tra kết nối.

Có thể cần cả hai, nhưng thứ tự và tác động hoàn toàn khác. Không tắt key cũ trước khi dữ liệu được giải mã/chuyển đổi theo quy trình KMS được hỗ trợ.

## 14. Kho bí mật bên ngoài: KMS Secrets Manager, CSI và controller

Với hệ thống nhiều cluster hoặc cần policy, audit và rotation trung tâm, có thể sử dụng một kho bí mật chuyên dụng thay vì tạo mọi credential thủ công trong Kubernetes API.

Các mô hình tổng quát:

| Mô hình | Luồng dữ liệu | Ưu điểm | Trách nhiệm/rủi ro |
| --- | --- | --- | --- |
| Kubernetes Secret thuần | Platform tạo Secret qua API | Đơn giản, Kubernetes native | Phải quản lý mã hóa, RBAC và rotation |
| External secret sync controller | Controller đọc secret manager → tạo/cập nhật Kubernetes Secret | App dùng env/Secret volume thông thường | Credential vẫn tồn tại trong Kubernetes API/etcd |
| CSI Secrets Store | CSI provider lấy secret ngoài → mount file vào Pod | Có thể không cần Kubernetes Secret dài hạn cho dữ liệu mount | Tính năng driver/provider, update semantics, node permissions |
| Workload identity + trực tiếp gọi secret manager | App dùng token tạm để đọc secret runtime | Tránh mirror toàn bộ secret vào Kubernetes | App tích hợp SDK/cache/refresh/availability |
| IaC/CI secret injection | Pipeline lấy secret và tạo Secret | Phù hợp quy trình triển khai tập trung | Cần giữ pipeline/logs an toàn, token không bị lưu lâu |

### 14.1. ACK và KMS Secrets Manager

Alibaba Cloud có dịch vụ quản lý khóa/bí mật và các cách tích hợp container tùy sản phẩm. Trước khi lựa chọn một add-on hoặc CSI provider:

- Xác minh **đúng tên integration** được ACK/KMS hỗ trợ ở region/cluster version.
- Xác định cơ chế identity: node RAM role, Pod identity/RRSA hoặc controller identity.
- Kiểm tra Secret nào được mount, ai có quyền đọc và phạm vi RAM policy.
- Xem tần suất refresh, retry, caching và hành vi khi KMS không khả dụng.
- Kiểm tra có hay không tùy chọn **sync as Kubernetes Secret**.
- Kiểm tra rotation có làm thay file/Secret hiện có và app có reload được không.
- Xem chi phí API calls, key/secret storage và khả năng rate limiting.

**Không giả định một tài nguyên SecretProviderClass hay một tên add-on sẽ hoạt động trên mọi ACK cluster.** Chỉ dùng manifest tương ứng sau khi cài driver/provider được hỗ trợ và xem tài liệu phiên bản cụ thể.

### 14.2. Mô hình mount qua CSI

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet / CSI
    participant M as Provider tích hợp
    participant SM as Secret Manager / KMS
    K->>M: Mount yêu cầu Secret được cho phép
    M->>SM: Authenticate theo identity hợp lệ
    SM-->>M: Secret data qua kênh bảo vệ
    M-->>K: Cung cấp dữ liệu cho mounted volume
    K-->>P: Mount file được phép đọc
    P->>P: Nạp cấu hình và khởi chạy
~~~

Đây là **sơ đồ logic**, không phải mô tả rằng mọi CSI driver giao tiếp/ghi dữ liệu giống nhau. Một số driver lưu file trên node, cache hoặc đồng bộ thành Kubernetes Secret; bảo vệ node và provider cũng quan trọng.

### 14.3. Giới hạn và tình huống sự cố

- Secret manager tạm lỗi có thể ảnh hưởng Pod mới hoặc lần refresh.
- Nếu identity hết hạn/mất quyền, mount hoặc reconcile có thể fail.
- Khi kubelet/CSI chưa sẵn sàng, Pod báo lỗi volume thay vì lỗi application.
- Nếu refresh file nhưng ứng dụng không reload, credential cũ vẫn còn trong process.
- Nếu đồng bộ thành Kubernetes Secret, dữ liệu vẫn chịu rủi ro RBAC/etcd như Secret thông thường.
- Nếu một Pod có quyền gọi secret manager trực tiếp, SDK/cache/token cũng phải bảo vệ.

**Một giải pháp external secret tốt cần có kiểm thử khi provider lỗi**, không chỉ kiểm thử happy path.

## 15. Kubernetes RBAC, RAM và quyền truy cập bí mật

### 15.1. Đừng đồng nhất các loại danh tính

| Danh tính | Hệ thống xác thực | Quyền điển hình |
| --- | --- | --- |
| Developer/Operator | Kubernetes API RBAC | Tạo/sửa Deployment, ConfigMap theo vai trò |
| CI/GitOps controller | Kubernetes RBAC + CI identity | Apply manifests trong namespace được phép |
| Kubelet/node | Kubernetes node identity | Nhận PodSpec, lấy Secret phục vụ Pod |
| Pod ServiceAccount | Kubernetes token/RRSA nếu cấu hình | Gọi Kubernetes API hoặc Alibaba Cloud APIs theo policy |
| RAM role | Alibaba Cloud IAM/RAM | Truy cập OSS, KMS, RDS API và dịch vụ khác |
| DB user | Database IAM/account | Kết nối và thao tác dữ liệu DB |

**Kubernetes RBAC get Secret không phải điều kiện mà application ServiceAccount mặc định phải có để kubelet mount Secret vào Pod.** Kubelet lấy giá trị theo quyền/luồng của node, trong khi app chỉ đọc file/env do PodSpec cấp.

### 15.2. Role giới hạn một Secret cụ thể

Mẫu RBAC cho một principal/operator chuyên quản trị Secret (không dành cho mọi app Pod):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: inspect-db-secret
  namespace: shop-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["shop-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: inspect-db-secret-binding
  namespace: shop-lab
subjects:
  - kind: ServiceAccount
    name: secret-audit-operator
    namespace: shop-lab
roleRef:
  kind: Role
  name: inspect-db-secret
  apiGroup: rbac.authorization.k8s.io
~~~

Mẫu RoleBinding giả định **secret-audit-operator** là ServiceAccount đã được tổ chức cấp và có nhiệm vụ được phép xem Secret đó. Khi có quyền **get**, principal có thể đọc giá trị Secret, nên cần đánh giá kỹ chủ sở hữu, logging và mục đích sử dụng. Với nhiều yêu cầu audit, nên **đọc metadata/audit log** thay vì đọc plaintext secret.

Không cấp **list/watch secrets** toàn namespace chỉ để lấy trạng thái một Secret, vì các quyền đó có thể mở khả năng đọc rộng. Khi muốn hạn chế theo **resourceNames**, hành vi list/watch còn có yêu cầu field selector đặc thù.

### 15.3. Quyền tạo Pod cũng có thể dẫn tới lộ Secret

Ngay cả khi người dùng không có RBAC **get secrets**, nếu họ có thể tạo Pod trong cùng namespace với một Secret, họ có thể triển khai Pod tham chiếu Secret đó, rồi khiến workload đọc/exfiltrate nội dung. Vì vậy:

- Không xem việc tắt get secrets là đủ để cô lập dữ liệu khi cho phép tạo Pod tùy ý.
- Phân tách namespace/ServiceAccount theo ranh giới tin cậy.
- Dùng admission policy kiểm soát image, Secret references, host access và security context khi phù hợp.
- Hạn chế người có quyền exec, ephemeral debug container hoặc sửa Deployment/Pod trong namespace nhạy cảm.
- Dùng network policy/egress controls để giảm đường exfiltration, dù chúng không thay thế RBAC.
- Audit mọi thao tác tạo workload và thay đổi Secret references.

### 15.4. RAM/RRSA đối với Alibaba Cloud

Đối với ứng dụng cần gọi **OSS** hoặc KMS API, cân nhắc **RAM role/ RRSA hoặc cơ chế workload identity tương thích của ACK** để nhận credential tạm thay vì đưa **AccessKey Secret** cố định vào Kubernetes Secret.

Nhưng không nhầm:
- RAM role cho cloud APIs **không mặc định** là Kubernetes RBAC.
- RRSA/workload identity không tự thay DB username/password nếu database chỉ dùng SQL credentials.
- Danh tính ứng dụng đã chạy khác với **imagePullSecrets** phục vụ kubelet tải container image trước khi start.
- Khi dùng CSI provider, xác định provider dùng **node identity hay Pod identity** và giới hạn policy đúng principal.

## 16. Đưa cấu hình vào Deployment Spring Boot một cách nhất quán

Ta có một Spring Boot API chạy trên ACK, kết nối ApsaraDB RDS để lưu thông tin và OSS để ghi dữ liệu đối tượng. Giả sử ứng dụng cần:

- URL database, request timeout, log level và tên bucket: **không lưu password trong ConfigMap**.
- Database username/password: **Secret được tạo từ nguồn an toàn**.
- Quyền OSS: **RAM role/workload identity** nếu môi trường hỗ trợ, không hard-code static AccessKey.
- Image: lấy từ registry được cấp quyền theo imagePullSecrets hoặc ACK–ACR integration.
- Health probes, resources và rollout strategy để cập nhật an toàn.

### 16.1. ConfigMap cho cấu hình không nhạy cảm

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-api-config-v1
  namespace: shop-lab
data:
  application.yaml: |
    server:
      port: 8080
      shutdown: graceful
    spring:
      datasource:
        url: jdbc:mysql://db.example.internal:3306/shop
    management:
      endpoint:
        health:
          probes:
            enabled: true
    logging:
      level:
        root: INFO
    shop:
      oss:
        bucket: shop-assets-sandbox
      http:
        timeout: 10s
~~~

Phải thay URL và bucket bằng tài nguyên sandbox thực tế. Đây là ví dụ cấu hình logic Spring Boot; DB driver, JDK, profile và cấu hình OSS SDK cần được ứng dụng cài đặt tương ứng.

### 16.2. Secret cần được provision riêng

Bài thực hành giả định platform đã tạo một Secret:

~~~text
Namespace: shop-lab
Secret name: shop-db-credentials
Required keys:
  username
  password
Nguồn: secret manager/pipeline được duyệt
Không lưu password trong file manifests của bài
~~~

Nếu Secret chưa tồn tại, Pod tham chiếu key bắt buộc sẽ không chạy. Đây là hành vi đúng: tránh khởi động với password trống.

### 16.3. Deployment tích hợp ConfigMap và Secret

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop-lab
  labels:
    app: shop-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
      annotations:
        app.example/config-release: "v1"
    spec:
      serviceAccountName: shop-api
      terminationGracePeriodSeconds: 40
      containers:
        - name: api
          image: registry.example.invalid/learning/shop-api:v1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "optional:file:/etc/shop/config/"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: password
          volumeMounts:
            - name: spring-config
              mountPath: /etc/shop/config
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 30
            periodSeconds: 15
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
      volumes:
        - name: spring-config
          configMap:
            name: shop-api-config-v1
~~~

**Yêu cầu trước khi apply:**

- Namespace, ConfigMap, Secret và ServiceAccount **shop-api** phải tồn tại.
- Image phải được thay bằng image thật từ registry có quyền pull và đúng architecture; domain ví dụ không tồn tại.
- Health endpoints yêu cầu Spring Boot Actuator/config hoạt động; nếu không, probes cần điều chỉnh.
- Database và OSS phải có kết nối mạng/RAM phù hợp.
- Mức CPU/RAM, ngưỡng readiness, shutdown và rollout phải phù hợp với SLO/capacity thực.

Không copy manifest vào production rồi mong đủ các điều kiện. Đây là một **khung tham chiếu** để giải thích hợp đồng cấu hình.

### 16.4. Vì sao không lưu AccessKey OSS trong Secret nếu có thể tránh?

Nếu ứng dụng chạy trên ACK với một cơ chế workload identity được Alibaba Cloud hỗ trợ, nó có thể nhận **temporary credentials** theo RAM role để gọi OSS. Cách này tránh phân phối AccessKey Secret dài hạn vào nhiều Pod, giảm công việc rotate thủ công và hạn chế phạm vi nếu policy đúng.

Nếu môi trường chưa hỗ trợ phương án đó, cần một thiết kế Secret/refresh an toàn; không vì tiện mà chép AccessKey của tài khoản chính vào deployment.yaml.

## 17. Chiến lược cập nhật cấu hình và rollout không gián đoạn

Một ConfigMap/Secret mới chưa đủ. Phải biết **container nào sẽ nhận phiên bản nào** và làm sao dừng/rollback nếu giá trị mới khiến ứng dụng lỗi.

### 17.1. Ba chiến lược phổ biến

| Chiến lược | Cách thực hiện | Phù hợp |
| --- | --- | --- |
| **Update in place + app reload** | Cập nhật ConfigMap/Secret mounted volume; ứng dụng đọc lại | Cấu hình có hỗ trợ dynamic reload, không phụ thuộc env |
| **Update + rollout restart** | Cập nhật nguồn rồi tạo Pod mới | Env variables, SDK/framework chỉ nạp lúc startup |
| **Immutable/versioned resource** | Tạo ConfigMap/Secret tên có version/hash, sửa PodSpec tham chiếu | Muốn xác định chính xác cấu hình theo release và rollback |

### 17.2. Versioned ConfigMap và tham chiếu rõ ràng

~~~text
shop-api-config-v1  -> Deployment revision A
shop-api-config-v2  -> Deployment revision B

Khi release B:
  Tạo ConfigMap v2
  Review diff không chứa secrets
  Sửa template Deployment dùng v2
  RollingUpdate với readiness
  Quan sát logs/metrics/SLO
  Nếu fail -> rollback về template v1
~~~

**Không xóa ConfigMap v1 ngay** nếu còn Pod revision A hoặc kế hoạch rollback. Khi tất cả workload đã xác nhận chuyển sang v2 và retention cho phép, mới dọn v1.

### 17.3. Rollout bằng thay đổi Pod template

Kubernetes Deployment tạo ReplicaSet mới khi **Pod template** đổi, ví dụ thay reference ConfigMap tên v1→v2 hoặc cập nhật một annotation trong template.

Một lệnh thủ công có thể dùng trong sandbox:

~~~bash
# Sau khi ConfigMap/Secret đã được áp dụng và kiểm tra nguồn
kubectl -n shop-lab rollout restart deployment/shop-api
kubectl -n shop-lab rollout status deployment/shop-api --timeout=180s

# Nếu lỗi và điều kiện cho phép rollback revision trước
kubectl -n shop-lab rollout history deployment/shop-api
kubectl -n shop-lab rollout undo deployment/shop-api
~~~

**Cảnh báo:** Rollback Deployment **không tự hoàn nguyên** nội dung của Secret/ConfigMap đã bị sửa tại cùng tên. Muốn rollback cấu hình, cần giữ phiên bản cũ hoặc có hệ thống quản lý lịch sử an toàn. Với credential đã thu hồi, quay về Pod template cũ không làm password cũ tự có hiệu lực.

### 17.4. Kustomize, Helm và GitOps

- **Kustomize configMapGenerator** có thể tạo tên gắn hash nội dung và cập nhật reference trong manifests phù hợp, khiến thay đổi config dẫn đến Pod template change.
- **Helm** thường dùng checksum annotation từ ConfigMap/Secret templates để kích hoạt rollout khi nội dung đổi, nhưng phải bảo đảm không làm lộ plaintext secret vào Git/artifact.
- **GitOps controller** có thể reconcile trạng thái mong muốn; Secret được quản lý qua nguồn mã hóa hoặc controller bí mật riêng.
- Nếu secret được rotate ngoài Git, cơ chế Helm/GitOps dựa vào checksum template cũ **có thể không tự phát hiện** thay đổi; cần phối hợp secret controller và restart/reload strategy.

Không dùng Secret generator từ file password plaintext đã commit vào repository. Nếu dùng công cụ mã hóa manifest như SOPS/Sealed Secrets hay tương đương, phải quản trị key, quyền giải mã, phạm vi và audit; **ciphertext trong Git không thay RBAC/Secret policy ở cluster**.

## 18. Xoay vòng mật khẩu, API token và chứng chỉ an toàn

Secret rotation là một **quy trình nghiệp vụ có trạng thái**, không chỉ là thay một key trong Kubernetes API.

### 18.1. Quy trình hai pha khi backend hỗ trợ nhiều credential

Ví dụ backend cho phép **cả credential cũ và mới** hoạt động trong một khoảng ngắn:

~~~mermaid
sequenceDiagram
    participant O as Operator/Secret Manager
    participant B as DB hoặc dịch vụ đích
    participant K as Kubernetes Secret/CSI
    participant D as Deployment Pods
    O->>B: Tạo credential mới, giữ credential cũ còn hiệu lực
    O->>K: Cập nhật bí mật mới
    O->>D: Rollout/reload ứng dụng
    D->>B: Xác nhận kết nối bằng credential mới
    O->>B: Thu hồi credential cũ
    O->>O: Audit và kiểm tra service health
~~~

Các bước:

1. Xác định credential đang được dùng bởi bao nhiêu workload/cluster.
2. Cấp credential mới với quyền tối thiểu; chưa revoke credential cũ.
3. Phân phối qua Secret Manager/CSI/Kubernetes Secret an toàn.
4. Trigger rollout nếu env hoặc ứng dụng không reload.
5. Kiểm tra kết nối thật, health, error rate và dependency logs.
6. Chờ mọi Pod cũ dùng credential cũ được thay hoặc hết nhu cầu.
7. Revoke credential cũ, xác minh không còn truy cập trái phép.
8. Đóng incident/change ticket và theo dõi.

Nếu backend **chỉ cho phép một password duy nhất**, phải thiết kế giao thức thay đổi có downtime/rolling compatibility tương ứng. Không giả định mọi ApsaraDB RDS instance hoặc API đều cho hai password đồng thời; kiểm tra sản phẩm và kế hoạch tương thích.

### 18.2. Vấn đề connection pool

Ngay cả sau khi Secret được cập nhật, một JDBC connection pool có thể giữ các connection được mở bằng credential cũ. Nếu password cũ bị revoke trong khi Pod chưa thay connection, có thể xảy ra:
- Connection cũ còn hoạt động một thời gian rồi thất bại.
- Mọi connection mới đều lỗi authentication.
- Readiness vẫn trả OK nếu health check không thử đường DB thực.

Cần kiểm thử **tạo connection mới** sau rotation và điều chỉnh lifecycle/rolling strategy, không chỉ xem Secret object đã có generation mới.

### 18.3. TLS certificate rotation

Khi đổi certificate/key:
- Xác định ứng dụng/Ingress/controller nào thực sự sử dụng Secret TLS.
- Đảm bảo certificate mới có hostname/SAN và chain hợp lệ.
- Chuyển trust anchor theo thời gian overlap khi thay CA.
- Kiểm tra thời hạn, mTLS handshake, certificate cache và reload support.
- Có cảnh báo trước ngày hết hạn.
- Không xuất private key qua logs hoặc API response.

Một Ingress controller có thể tự reload Secret theo tính năng của nó, trong khi một ứng dụng Java đọc key-store lúc startup có thể yêu cầu restart. **Đọc hành vi thành phần cụ thể**, không gộp mọi TLS Secret thành một cách xử lý.

### 18.4. Rollback khi credential cũ đã bị thu hồi

Nếu đã revoke token cũ, **không rollback bằng cách khôi phục giá trị cũ không còn hợp lệ**. Rollback lúc đó phải dùng một credential mới hợp lệ, hoặc giữ khả năng tương thích khi thiết kế để tránh downtime. Việc phục hồi Secret manifest cũ từ Git/backup có thể còn gây rủi ro bảo mật nếu token đã bị lộ.

## 19. Quan sát cấu hình và bí mật mà không làm lộ chúng

### 19.1. Những thông số cần theo dõi

| Nhóm | Metric/event cần chú ý |
| --- | --- |
| Deployment | Desired/updated/available replicas, rollout duration, restarts |
| Pod | Pending, CreateContainerConfigError, CrashLoopBackOff, FailedMount |
| Config references | Missing ConfigMap/Secret, missing key, invalid env key |
| Secret sync | Controller error, provider auth failure, last sync success |
| Expiry | Token/secret/certificate expiry hoặc tuổi credential |
| Runtime | Auth failures, TLS handshakes, DB connect errors, config parse failures |
| Security | Kubernetes Secret get/list attempts, unexpected updates, RAM/KMS audit |
| Network | Secret Manager/KMS endpoint latency/timeout khi Pod lấy secret |
| SLO | p95/p99 latency, HTTP 5xx, readiness failures |
| Cost | KMS API calls, external secret requests, node/pod restart overhead |

### 19.2. Không ghi log giá trị nhạy cảm

Không nên:
- Log toàn bộ environment variables khi startup.
- Ghi password vào exception/trace.
- Dùng lệnh kubectl get secret -o yaml trong ticket/chat.
- In payload của Secret Manager request/response.
- Đặt giá trị secret vào Pod annotations/labels, Helm notes hoặc config checksum được tính sai cách.

Nên:
- Log **tên tài nguyên, namespace, key name, version/hash không khôi phục giá trị, request ID**, trạng thái và thời gian.
- Mask token/password trong CI.
- Dùng audit log có policy, retention và kiểm soát người đọc.
- Tách logging config không nhạy cảm khỏi giá trị bí mật.

### 19.3. Cảnh báo có chủ đích

Ví dụ:
- Deployment không có available replica đủ trong hơn X phút sau rollout.
- Secret sync thất bại nhiều lần hoặc token sắp hết hạn.
- Container CreateContainerConfigError do secretRef missing.
- FailedMount từ CSI Secret Store/volume không thể lấy dữ liệu.
- DB authentication failures tăng ngay sau một đợt rotation.
- Kubernetes Secret được sửa bởi principal lạ.
- KMS key bị disabled hoặc secret manager không phản hồi trong luồng cần thiết.

Không thiết lập alarm chỉ theo “Secret age đã 30 ngày” nếu không biết TTL/policy; cần so ngày hết hạn thực tế và quy định của tổ chức.

## 20. Troubleshooting khi Pod không đọc được cấu hình

### 20.1. Bảng triệu chứng

| Triệu chứng | Giả thuyết | Hướng kiểm tra |
| --- | --- | --- |
| **CreateContainerConfigError** | Secret/ConfigMap/key bắt buộc không tồn tại | Describe Pod/Events, tên và namespace |
| **FailedMount** | Volume reference sai, provider lỗi hoặc không lấy được Secret | Events và trạng thái Secret/CSI driver |
| Env không có giá trị mong muốn | Nhầm key, sai name, envFrom invalid key, Pod chưa rollout | PodSpec, ConfigMap/Secret metadata, restart plan |
| ConfigMap đã đổi nhưng ứng dụng vẫn cũ | Env không cập nhật tự động | Rollout Pod mới hoặc dùng file reload |
| File mount không đổi sau update | subPath hoặc kubelet sync/app file watcher | Kiểm tra volumeMount, chờ sync và cơ chế reload |
| Container lỗi permission denied khi đọc file | UID/GID, defaultMode/fsGroup | Container securityContext và file permissions |
| Spring Boot không đọc application.yaml | Mount path hoặc config import/location sai | Kiểm tra mount, Spring profile và startup diagnostics |
| Spring Boot đọc được nhưng config sai | Precedence source, env override | Kiểm tra thứ tự cấu hình mà không log password |
| Database 1045/authentication failure | Secret value cũ/sai, DB user/host restriction | Test credential qua đường quản trị an toàn |
| Token hết hạn sau vài giờ | External credential không refresh | Secret manager/CSI/controller TTL và logs |
| Pod chạy nhưng dùng Secret tenant khác | Namespace/ServiceAccount/Pod references sai | Review RBAC, admission, Secret access |
| ImagePullBackOff | Registry auth/network, imagePullSecret | Không nhầm với DB Secret của container |
| FailedMount trên Pod mới sau nâng cấp ACK | CSI driver/provider/node plugin không tương thích | Phiên bản addon, node identity, logs và quota |
| Rotation làm toàn bộ Pod không Ready | Revoke quá sớm hoặc rollout thiếu headroom | Compatibility window, probes và rollback |
| ConfigMap quá lớn | Vượt API object size limit | Chuyển file lớn sang OSS/NAS/khác theo mục đích |

### 20.2. Lệnh chẩn đoán an toàn

~~~bash
# Chỉ xem metadata và trạng thái; không xuất plaintext Secret
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab get configmaps
kubectl -n shop-lab get secrets
kubectl -n shop-lab get deployments
kubectl -n shop-lab get events --sort-by=.metadata.creationTimestamp

# Với Pod name lấy được từ kết quả trên:
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n shop-lab describe pod "$POD_NAME"

# Xem ServiceAccount được tham chiếu
kubectl -n shop-lab get serviceaccounts
~~~

Trên môi trường nhạy cảm, ngay cả **describe pod** cũng có thể tiết lộ tên key/endpoint/annotation nội bộ; cần tuân chính sách tổ chức. Không chạy **printenv** hoặc cat Secret volumes để chia sẻ output lên ticket.

### 20.3. Luồng khoanh vùng

~~~mermaid
flowchart TD
    A["Pod lỗi sau thay config/secret"] --> B{"Pod bị Pending/ConfigError/FailedMount?"}
    B -->|Có| C["Kiểm tra references, namespace, key, CSI/Secret sync"]
    B -->|Không| D{"Container start nhưng app lỗi?"}
    D -->|Có| E["Kiểm tra config precedence, mount path, DB auth/TLS"]
    D -->|Không| F{"App chạy nhưng vẫn dùng giá trị cũ?"}
    F -->|Có| G["Env vs volume, subPath, reload/rollout"]
    F -->|Không| H["Đo SLO, dependency health và audit"]
    C --> I["Sửa nguyên nhân đúng lớp, rollout có kiểm soát"]
    E --> I
    G --> I
~~~

### 20.4. Nếu việc sửa Secret làm hết lỗi tạm thời

Đừng dừng tại trạng thái xanh. Kiểm tra:
- Secret được cấp từ nguồn nào?
- Có controller khác sẽ ghi đè vào giá trị cũ không?
- Cơ chế rotation có bị kẹt?
- Credential được dùng bởi bao nhiêu replica/cluster?
- Pod mới trong node pool mới có mount/đọc được không?
- Còn plaintext lộ trong commit/CI/log không?
- Có cần revoke credential từng bị lộ hoặc cập nhật quyền RAM?

## 21. Bài thực hành A: ConfigMap và env/file

**Môi trường:** ACK sandbox hoặc Kubernetes test cluster được phê duyệt. Không thao tác trên production namespace. Nếu không có cluster, có thể phân tích manifests và mô phỏng thay đổi theo mô hình.

### 21.1. Yêu cầu

Một ứng dụng demo nhận:
- **LOG_LEVEL** và **REQUEST_TIMEOUT_SECONDS** từ ConfigMap qua env.
- **application.yaml** từ một ConfigMap khác qua file.
- Không có Secret plaintext trong Git.

### 21.2. Các bước

1. Tạo namespace **shop-lab** nếu được phép.
2. Áp dụng ConfigMap shop-api-settings và shop-spring-config từ các manifest ở phần trước.
3. Tạo Deployment demo tham chiếu env/file config, dùng image ứng dụng test thật đã được cấp quyền pull.
4. Kiểm tra Pod tạo thành công và ứng dụng nhận đúng log level/timeout theo telemetry không nhạy cảm.
5. Đổi LOG_LEVEL từ INFO sang DEBUG.
6. Chứng minh rằng Pod cũ **không tự nhận env mới**.
7. Rollout restart và chứng minh Pod mới có giá trị mới.
8. Thử thay application.yaml trên ConfigMap volume và quan sát sự khác biệt giữa **file được cập nhật** và **ứng dụng đã reload**.
9. Tạo một Pod test dùng subPath và ghi nhận ngoại lệ không cập nhật file.
10. Khôi phục mức log trước khi kết thúc.

### 21.3. Câu hỏi đánh giá

- Vì sao sửa ConfigMap không đủ để env đổi?
- Mount thư mục và subPath khác nhau ra sao?
- Nếu ConfigMap chứa key **application.yaml**, nên dùng envFrom hay file mount?
- Vì sao log level DEBUG có thể mang rủi ro lộ dữ liệu trong production?
- Lúc rollout, vì sao cần readiness probe và đủ replica/capacity?

## 22. Bài thực hành B: cấp Secret và rotation an toàn

**Môi trường:** Chỉ dùng tài khoản DB sandbox/test và Secret manager hoặc pipeline đã được cấp quyền. Không dùng mật khẩu thật trong tài liệu bài tập.

### 22.1. Tình huống

Spring Boot API cần kết nối database qua username/password. Platform team cấp:
- Secret **shop-db-credentials** trong namespace **shop-lab**.
- Hai key **username** và **password**.
- Quy trình rotation và điều kiện rollback.
- Quyền truy cập RDS network qua VPC/Security Group được cấu hình riêng.

### 22.2. Các bước

1. Kiểm tra Secret tồn tại bằng tên/type/metadata, **không xuất data**.
2. Tham chiếu username/password qua secretKeyRef trong Deployment.
3. Kiểm tra Pod đã chạy, readiness đạt và API thực hiện được truy vấn test.
4. Tạo credential mới bằng quy trình được phê duyệt; nếu backend hỗ trợ, giữ tạm credential cũ.
5. Cập nhật Secret qua controller/kho bí mật.
6. Rollout Pod theo kế hoạch; theo dõi sự kiện và tỷ lệ DB authentication failures.
7. Kiểm tra **connection mới** thực sự dùng credential mới.
8. Revoke credential cũ sau khi tất cả workload đã chuyển.
9. Nếu phải rollback, xác minh credential còn hiệu lực thay vì khôi phục một token đã thu hồi.
10. Ghi bằng chứng kết nối/health, không ghi giá trị password.

### 22.3. Bảng quan sát

| Bước | Secret version/timestamp | Pod revision | Readiness | DB auth failures | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Trước đổi | ... | ... | ... | ... | ... |
| Sau cấp secret mới | ... | ... | ... | ... | ... |
| Sau rollout | ... | ... | ... | ... | ... |
| Sau revoke cũ | ... | ... | ... | ... | ... |

**Tiêu chí hoàn thành:** Không có plaintext secret trong Git/log, không mất toàn bộ replica phục vụ, kiểm tra được kết nối mới sau rotation, và có kế hoạch phục hồi nếu điều kiện không đạt.

## 23. Bài thực hành C: lỗi có chủ đích và tìm nguyên nhân

Chỉ dùng namespace sandbox và resources riêng. Không vô hiệu hóa mã hóa, không xóa Secret production, không dùng token thật trong output.

| Test | Điều kiện tạo lỗi | Kỳ vọng |
| --- | --- | --- |
| C1 | Pod trỏ Secret chưa tồn tại | CreateContainerConfigError hoặc FailedMount tùy cách tham chiếu |
| C2 | secretKeyRef có key sai | Container không khởi chạy vì thiếu key bắt buộc |
| C3 | ConfigMap có key envFrom không hợp lệ | Event/skip key theo Kubernetes version |
| C4 | Secret volume file mode quá chặt với non-root | App lỗi đọc file |
| C5 | Cập nhật env secret nhưng không rollout | Pod cũ vẫn dùng env cũ |
| C6 | ConfigMap volume mount bằng subPath | File không nhận cập nhật như volume thường |
| C7 | External secret sync/provider bị ngắt trong sandbox | Pod mới/reconcile báo lỗi phù hợp |
| C8 | DB credential cũ bị thu hồi trong môi trường test | Auth failure, cảnh báo/rollout theo runbook |
| C9 | ImagePullSecret không đúng | ImagePullBackOff, phân biệt với app Secret |
| C10 | Secret được cấp nhầm namespace | Pod namespace khác không thấy Secret |

Ghi **Events, resource metadata, container restart status, log đã redact** và giải thích nguyên nhân theo lớp. Một test không được xem là thành công chỉ vì lỗi đã biến mất sau khi cấp quyền cluster-admin.

## 24. Chi phí, hiệu năng và tác động đến độ sẵn sàng

ConfigMap và Secret thông thường là tài nguyên Kubernetes API, nhưng việc lưu/đồng bộ và tích hợp cloud có chi phí vận hành:

| Yếu tố | Tác động |
| --- | --- |
| Số lượng ConfigMap/Secret | Tăng áp lực API watch/etcd nếu dùng quá nhiều hoặc cập nhật liên tục |
| KMS/Secret Manager | Có thể phát sinh phí key, secrets, API operations theo sản phẩm |
| CSI/controller refresh | Pod mount/sync latency, API calls, retries và rate limits |
| Rolling restart | Tiêu thụ capacity tạm, thời gian cold start và load lên DB |
| Credentials có TTL rất ngắn | Tăng tần suất refresh và phụ thuộc độ sẵn sàng của provider |
| Secret quá lớn | Lãng phí API storage; có thể vượt giới hạn resource |
| Rollout hàng loạt | Tăng image pulls, connection churn và database saturation |
| Backup/audit | Retention, encryption, logging và compliance costs |

### 24.1. Dự phòng replica khi đổi secret

Một API có hai replica và cấu hình rollout:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
~~~

Có thể giữ các Pod cũ phục vụ trong lúc Pod mới khởi động, **nếu** cluster còn tài nguyên, scheduler cho phép và readiness phản ánh ứng dụng thật. Không có bảo đảm không downtime khi:
- DB password cũ bị revoke quá sớm.
- Mọi Pod mới cùng có cấu hình sai.
- Cluster hết tài nguyên, không tạo được Pod mới.
- Readiness trả OK dù các dependency quan trọng đã lỗi.
- PodTerminationGracePeriod hoặc connection draining không phù hợp.

### 24.2. Tách trách nhiệm bảo mật và hiệu năng

Không tối ưu bằng cách xóa toàn bộ Secret checks, tắt TLS hoặc bỏ KMS chỉ vì startup chậm. Cần đo:
- Time-to-mount secret.
- Time-to-ready.
- Provider/KMS call latency và error rate.
- Auth success sau rotation.
- Memory/CPU overhead của agent/controller.
- Chi phí tương ứng theo region và workload.

## 25. Checklist triển khai production

- [ ] Đã phân loại rõ config không nhạy cảm và bí mật.
- [ ] Không đưa DB password, AccessKey, API token, private key vào ConfigMap.
- [ ] Không commit plaintext Secret/stringData vào Git, Helm values hoặc CI logs.
- [ ] Secret được provision bằng nguồn và quy trình đã được phê duyệt.
- [ ] Namespaces, Secret names, key names và Pod references khớp.
- [ ] Secret nhỏ, có thời hạn/owner/rotation policy; không dùng làm kho file lớn.
- [ ] Kubernetes RBAC giới hạn get/list/watch Secret và quyền tạo/sửa Pod.
- [ ] Đã xem trạng thái encryption at rest và KMS integration của ACK.
- [ ] Có audit cho đọc/sửa Secret, thay RBAC/RAM và thay Pod references.
- [ ] Nếu dùng KMS/CSI/external controller, đã kiểm tra addon/region/identity/refresh.
- [ ] Không dùng static cloud AccessKey nếu có workload identity được hỗ trợ.
- [ ] Application dùng env hoặc file volume theo hợp đồng cấu hình rõ.
- [ ] Đã biết env không tự đổi khi Secret/ConfigMap được cập nhật.
- [ ] Đã kiểm tra subPath, file mode, UID/GID và khả năng reload.
- [ ] Với config tree/volume, đã test app thực sự đọc đúng path và source precedence.
- [ ] Đã thiết kế rollout/rollback tương ứng config version và secret rotation.
- [ ] Có readiness/liveness probes và đủ capacity cho rolling update.
- [ ] Có kiểm tra DB connection mới sau khi rotate credential.
- [ ] Có cơ chế revoke credential cũ, phát hiện token/cert sắp hết hạn.
- [ ] Logs/Events/dashboard không tiết lộ password hoặc signed tokens.
- [ ] Có test thiếu key/Secret, provider unavailable, node replacement và wrong namespace.
- [ ] Có kế hoạch KMS key recovery, secret manager availability và ngân sách.
- [ ] Đã lập owner, tài liệu runbook và kỳ rà soát security/cost.

## 26. Tài liệu chính thức cần đối chiếu

Bài này xây dựng trên khái niệm Kubernetes ổn định và các dịch vụ Alibaba Cloud trong phạm vi **CLOUD_PROVIDERS_ALIBABA**. Khi triển khai, cần dùng tài liệu hiện hành của **đúng phiên bản Kubernetes/ACK/region** cho các chủ đề:

1. **Kubernetes – ConfigMaps:** dữ liệu, env/volume, immutable ConfigMaps, giới hạn và propagation.
2. **Kubernetes – Secrets:** Secret types, data/stringData, bảo vệ RBAC, at-rest encryption, kích thước và projected updates.
3. **Kubernetes – Distribute credentials securely using Secrets:** patterns env và volume, tác động khi Secret thay đổi.
4. **Kubernetes – Configure a Pod to use a ConfigMap:** configMapKeyRef, envFrom, file mounting, subPath.
5. **Kubernetes – Projected Volumes:** ConfigMap/Secret/Downward API/serviceAccountToken.
6. **Kubernetes – RBAC:** Role, RoleBinding, resourceNames, hạn chế get/list/watch secrets.
7. **Kubernetes – Deployments/RollingUpdate:** Pod template changes, rollout, history/undo, readiness.
8. **Alibaba Cloud ACK – Cluster security / Secret encryption:** hỗ trợ KMS encryption, kiểm soát control plane và hành vi của từng cluster type.
9. **Alibaba Cloud KMS / Secrets Manager:** phân quyền RAM, vòng đời secrets, key management, API quotas và giá.
10. **ACK – Secret management integrations/CSI drivers:** tên add-on/provider, identity, refresh và sync behavior được hỗ trợ.
11. **ACK – RRSA và workload identity:** quyền cloud cho Pod mà không dùng AccessKey Secret tĩnh.
12. **Alibaba Cloud ApsaraDB RDS/OSS:** quyền, network, rotation và dependency SLO.
13. **Spring Boot – Externalized Configuration và Config Data:** env precedence, configtree, profiles và behavior khi update.
14. **Helm/Kustomize/GitOps tools:** generated resource names, checksum, secret ciphertext và sync policies.

Trang khởi đầu để kiểm tra:

- Kubernetes ConfigMaps: https://kubernetes.io/docs/concepts/configuration/configmap/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes Projected Volumes: https://kubernetes.io/docs/concepts/storage/projected-volumes/
- Kubernetes Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Alibaba Cloud ACK: https://www.alibabacloud.com/help/en/ack/
- Alibaba Cloud KMS: https://www.alibabacloud.com/help/en/kms/
- Spring Boot Externalized Configuration: https://docs.spring.io/spring-boot/reference/features/external-config.html

Tính năng, giá, quota và các API cụ thể của ACK/KMS phải kiểm tra lại trên sản phẩm thật. Những ví dụ Secret, registry, endpoint và identity trong bài chỉ mô tả **mẫu thiết kế an toàn**, không phải credential hoặc tài nguyên có thật.

**Kết luận:** Triển khai cấu hình Kubernetes tốt không đơn giản là đặt password vào Secret và chỉnh LOG_LEVEL trong ConfigMap. Cần phân biệt loại dữ liệu, lựa chọn env hoặc file, hiểu thời điểm ứng dụng đọc cấu hình, dùng RBAC và mã hóa theo khả năng ACK, quản trị external secrets nếu cần, **xoay vòng credential theo quy trình tương thích** và kiểm thử rollout trên Pod mới. Khi kết hợp những thực hành đó với RAM, KMS, VPC, ApsaraDB RDS, OSS và giám sát trên Alibaba Cloud, workload trở nên dễ tái lập, đáng tin cậy và có thể vận hành an toàn qua nhiều môi trường.
