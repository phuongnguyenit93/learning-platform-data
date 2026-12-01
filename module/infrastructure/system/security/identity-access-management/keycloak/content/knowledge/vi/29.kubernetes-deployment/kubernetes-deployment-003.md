# Secret, ConfigMap và nguồn thông tin xác thực

## Mục tiêu và phạm vi

Triển khai Keycloak trên Kubernetes cần nhiều loại dữ liệu: hostname, giới hạn pool, CA tin cậy, mật khẩu database, private key TLS và credential tích hợp. Đưa tất cả vào một manifest hoặc một ConfigMap làm tăng nguy cơ lộ lọt và khiến việc xoay bí mật khó kiểm soát.

Bài học thuộc chương **Triển khai Kubernetes**, giúp bạn:

- Phân loại dữ liệu nên ở ConfigMap, Secret hoặc nguồn bí mật bên ngoài.
- Tham chiếu đúng key và namespace mà không nhúng giá trị thật vào cấu hình được chia sẻ.
- Phân biệt biến môi trường, file mount và các trường của Keycloak Operator.
- Hiểu ai cấp credential, ai phân phối và ai thực sự thu hồi nó.
- Xác minh cập nhật đến mọi Pod, tiến trình và kết nối mới.
- Kiểm soát quyền đọc Secret, quyền tạo Pod, logging và phục hồi.

Ví dụ dùng namespace `identity-prod`, Keycloak, PostgreSQL và các tích hợp LDAP/SMTP/IdP. Nội dung tập trung hạ tầng bảo mật chung, không phụ thuộc ngôn ngữ hoặc framework ứng dụng. Các manifest là minh họa cấu trúc tham chiếu, cần đối chiếu phiên bản Kubernetes, Keycloak, Operator và CRD trước khi dùng.

## 1. Phân loại theo tính bí mật và tính toàn vẹn

### 1.1. ConfigMap và Secret phục vụ hai mục đích

| Dữ liệu | Nơi thường phù hợp | Lý do |
|---|---|---|
| Hostname, database host, pool size | ConfigMap hoặc cấu hình CR được quản lý | Không phải credential, cần review và phiên bản hóa |
| Chứng thư CA công khai | ConfigMap/nguồn trust material được bảo vệ | Cần bảo vệ tính toàn vẹn, không cần giấu như private key |
| Database password | Secret hoặc nguồn bí mật bên ngoài | Có thể dùng để xác thực và truy cập dữ liệu |
| Private key TLS | Secret phù hợp loại dữ liệu hoặc cơ chế cấp file bảo mật | Là vật liệu nhạy cảm của điểm kết thúc TLS |
| LDAP bind password, SMTP credential, IdP client secret | Nguồn secret và đường tiêu thụ được Keycloak hỗ trợ | Không để trong cấu hình công khai của realm/deployment |
| Registry credential | Cơ chế image pull secret phù hợp | Xác thực với registry, khác credential của Keycloak |
| Token danh tính workload | Cơ chế service account/workload identity phù hợp | Có audience, quyền và thời hạn riêng |

ConfigMap không cung cấp tính bí mật. Secret là đối tượng dành cho dữ liệu nhạy cảm, nhưng dữ liệu `data` dùng base64 không có nghĩa đã được mã hóa an toàn. Xem [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) và [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 1.2. Không bí mật vẫn có thể tác động an ninh

Một hostname hoặc CA công khai không phải password, nhưng sửa chúng có thể đổi nơi Keycloak gửi credential hoặc đổi máy chủ được tin. Quyền sửa ConfigMap/CR cần được bảo vệ như quyền thay cấu hình an ninh.

Không coi ConfigMap là dữ liệu ai cũng được sửa. Phân biệt **không cần giữ bí mật** với **không cần kiểm soát**.

### 1.3. Không chuyển mọi dữ liệu Keycloak thành Kubernetes Secret

Một số dữ liệu realm và vật liệu khóa được Keycloak quản lý trong database/provider theo cấu hình. Kubernetes Secret không tự trở thành nơi lưu mọi client secret hoặc khóa ký realm chỉ vì Keycloak chạy trong Pod.

Chỉ nạp giá trị từ Secret khi có đường tiêu thụ được hỗ trợ và mục đích rõ. Không xuất private key từ hệ thống đang được quản lý ra manifest để “chuẩn hóa Kubernetes”.

## 2. Nguồn sở hữu khác đối tượng phân phối

```mermaid
flowchart LR
    O[Database / IdP / SMTP / Directory] -->|Cấp hoặc chấp nhận credential| V[Kho quản lý bí mật]
    V -->|Đồng bộ hoặc cấp file| S[Kubernetes Secret / Volume]
    S -->|Tham chiếu hoặc mount| K[Keycloak Pod]
    C[ConfigMap / CR không chứa secret] --> K
    K -->|Xác thực qua kết nối được bảo vệ| O
```

Sơ đồ có thể thay đổi nếu workload lấy bí mật trực tiếp từ kho ngoài. Điều quan trọng là xác định ai có thẩm quyền tạo và thu hồi credential.

| Vai trò | Trách nhiệm |
|---|---|
| Hệ thống cấp credential | Tạo, xác nhận hiệu lực và thu hồi tại database/IdP/SMTP/LDAP |
| Kho bí mật | Lưu version, phân quyền, audit và cung cấp giá trị |
| Bộ đồng bộ/agent/CSI/controller | Đưa giá trị đến vị trí được workload tiêu thụ |
| Kubernetes | Quản lý đối tượng, tham chiếu và phân phối theo cơ chế tương ứng |
| Keycloak/Operator | Áp dụng cấu hình và sử dụng credential đúng trường |
| Nhóm vận hành | Kiểm chứng, theo dõi hạn và phối hợp thay đổi |

Tạo một Secret mới không tự đổi password ở database. Xóa Secret không làm database từ chối giá trị đã bị sao chép. Thu hồi phải đến đúng hệ thống sở hữu quyền xác thực.

## 3. Thiết kế object và namespace

### 3.1. Tách theo môi trường và mục đích

Ví dụ tên tham chiếu:

```text
identity-prod/keycloak-db-credentials
identity-prod/keycloak-server-tls
identity-prod/keycloak-mail-credentials
identity-prod/keycloak-runtime
identity-prod/keycloak-corporate-ca
```

Tên có namespace giúp con người và hệ thống phân biệt, nhưng quyền phải thực sự giới hạn. Workload staging không nên đọc Secret production chỉ vì cùng nhóm triển khai quản lý cả hai.

Không nhét credential không liên quan vào một Secret lớn rồi cấp nó cho nhiều Pod. Việc chia object theo mục đích giúp giảm phạm vi đọc, xoay và audit, miễn không tạo cấu trúc quá phức tạp để vận hành.

### 3.2. Key phải là hợp đồng rõ ràng

Một Secret tên đúng nhưng thiếu key `password` không đáp ứng reference yêu cầu key đó. Viết rõ:

```text
Tên object và namespace
Tên key
Loại dữ liệu/encoding mong đợi
Nguồn cấp và version
Workload/field tiêu thụ
Cách áp dụng cập nhật
```

Tham chiếu Secret/ConfigMap của Pod và các reference Operator thường yêu cầu object cùng namespace theo cơ chế tương ứng. Không tự suy rằng thêm namespace vào tên sẽ tạo quyền đọc chéo namespace.

### 3.3. Không đưa giá trị secret vào Git dưới dạng base64

`data` base64 và `stringData` tiện biểu diễn không biến manifest thành tài liệu an toàn để commit. Người đọc repository có thể khôi phục giá trị hoặc đọc thẳng plaintext.

Nếu quy trình GitOps dùng artifact mã hóa hoặc chỉ lưu tham chiếu kho ngoài, cần quản lý khóa giải mã, controller và quyền truy cập tương ứng. Mã hóa manifest chỉ giải quyết một phần vòng đời; giá trị vẫn phải được bảo vệ khi phân phối và sử dụng.

## 4. Ví dụ Pod tự quản: ConfigMap và secretKeyRef

### 4.1. ConfigMap chứa giá trị không nhạy cảm

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: keycloak-runtime
  namespace: identity-prod
data:
  KC_HOSTNAME: "https://sso.example.org"
  KC_DB_URL_HOST: "db.internal.example.org"
  KC_DB_URL_DATABASE: "keycloak"
  KC_DB_POOL_MAX_SIZE: "25"
```

Đây là nguồn giá trị cho workload; Keycloak không tự đọc object Kubernetes chỉ vì ConfigMap có các tên đó. Pod cần nhận chúng qua environment hoặc file được cấu hình.

Giá trị số/boolean ở trường environment được biểu diễn như chuỗi. Không trộn schema Kubernetes với định dạng `keycloak.conf` hoặc trường server tùy chọn.

### 4.2. Tham chiếu cụ thể, không chép password

Đoạn dưới là phần của Pod template do bạn tự quản, không phải toàn bộ Deployment và không phải cú pháp của Keycloak CR:

```yaml
spec:
  containers:
    - name: keycloak
      env:
        - name: KC_HOSTNAME
          valueFrom:
            configMapKeyRef:
              name: keycloak-runtime
              key: KC_HOSTNAME
        - name: KC_DB_URL_HOST
          valueFrom:
            configMapKeyRef:
              name: keycloak-runtime
              key: KC_DB_URL_HOST
        - name: KC_DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: keycloak-db-credentials
              key: username
        - name: KC_DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: keycloak-db-credentials
              key: password
```

Secret thật được cấp qua quy trình bí mật, bài không chứa giá trị để áp dụng. Các trường khác như image, command, database engine, TLS và resources vẫn phải được cấu hình phù hợp.

`envFrom` có thể thuận tiện, nhưng đưa toàn bộ object vào environment làm phạm vi tiêu thụ khó thấy hơn và có thể tạo xung đột key. Reference cụ thể giúp review trường nào được phép nhận.

### 4.3. Quyền đọc runtime vẫn quan trọng

Environment nằm trong tiến trình và có thể bị người có quyền đủ cao với workload/runtime/debug đọc. Không in `env` hoặc toàn bộ cấu hình khi chẩn đoán.

Tham chiếu Secret giúp manifest không chứa plaintext, nhưng không bảo vệ khỏi một người đã có quyền thực thi mã tùy ý trong container nhận secret. Bảo vệ cả quyền `exec`, ephemeral/debug container, sửa workload và đọc dump/log.

## 5. Mount file: TLS, CA và secret dạng file

### 5.1. Ví dụ TLS Secret được mount read-only

Đoạn Pod template minh họa:

```yaml
spec:
  containers:
    - name: keycloak
      env:
        - name: KC_HTTPS_CERTIFICATE_FILE
          value: /run/keycloak-tls/tls.crt
        - name: KC_HTTPS_CERTIFICATE_KEY_FILE
          value: /run/keycloak-tls/tls.key
      volumeMounts:
        - name: server-tls
          mountPath: /run/keycloak-tls
          readOnly: true
  volumes:
    - name: server-tls
      secret:
        secretName: keycloak-server-tls
        items:
          - key: tls.crt
            path: tls.crt
          - key: tls.key
            path: tls.key
```

Secret loại TLS thường dùng các key `tls.crt` và `tls.key`. Cần chứng thư/chuỗi, hostname và private key đúng cặp; Kubernetes object tồn tại không chứng minh TLS bắt tay thành công.

`readOnly` bảo vệ đường ghi qua mount theo cách được áp dụng, không giấu dữ liệu khỏi tiến trình được phép đọc. Quyền file, UID/GID và security context phải được kiểm tra trong image/nền tảng thật; không sao chép một mode rồi mở quyền rộng nếu container không đọc được.

### 5.2. CA công khai có thể ở ConfigMap

Trust material không có private key có thể được cấp bằng ConfigMap hoặc nguồn được quản lý tương đương. Tính toàn vẹn vẫn quan trọng: sửa CA có thể thay máy chủ/client được tin.

Đừng bỏ private key vào ConfigMap cùng file CA cho tiện. Đừng mount đè cả thư mục cấu hình của image nếu việc đó che những file mặc định cần thiết. Dùng đường riêng và cấu hình rõ file nào được đọc.

### 5.3. Secret có file chưa đồng nghĩa Keycloak biết đọc

Một password được mount ở `/run/secrets/db-password` không tự được server dùng nếu chưa có configuration source được hỗ trợ. Không điền đường dẫn vào `KC_DB_PASSWORD` rồi mong nó đọc nội dung; không tự suy mọi biến có biến thể `_FILE`.

Vault của Keycloak có những field realm hỗ trợ riêng. Nếu dùng file-based vault cho LDAP/SMTP/IdP, cần bật/configure provider, resolver và tên secret đúng. Nó khác cơ chế cấp database password cho server. Xem [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

## 6. Khi dùng Keycloak Operator

### 6.1. Dùng field chính thức của CR

Operator có schema riêng để tham chiếu credential và TLS. Ví dụ theo CRD hiện hành được tài liệu minh họa:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  instances: 2
  db:
    vendor: postgres
    host: db.internal.example.org
    database: keycloak
    usernameSecret:
      name: keycloak-db-credentials
      key: username
    passwordSecret:
      name: keycloak-db-credentials
      key: password
  http:
    tlsSecret: keycloak-server-tls
  hostname:
    hostname: https://sso.example.org
```

Đây là ví dụ cấu trúc reference, chưa bao gồm database TLS, network, ingress, resources và mọi yêu cầu production. `apiVersion` phải khớp CRD đã cài, không dùng theo trí nhớ từ một bản khác. Xem [Keycloak Operator: Basic deployment](https://www.keycloak.org/operator/basic-deployment).

Không trộn `env` của Pod vào `spec.db` của Keycloak CR. Tương tự, `KC_DB_PASSWORD` là tên cấu hình environment của server, không phải key tùy ý để thay field `passwordSecret` trong CR.

### 6.2. additionalOptions và nguồn cấu hình

Với tùy chọn chưa có field cấp cao, Operator có thể hỗ trợ `additionalOptions` với value hoặc Secret reference. Ưu tiên field chính thức khi có và dùng đúng tên option theo tài liệu.

Đừng dùng custom environment để ghi đè một option mà logic Operator quản lý qua field/option chính thức. Operator có thể không suy trạng thái cấu hình từ biến đó. Xem [Keycloak Operator: Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Không sửa Deployment/Pod do Operator sinh ra như nguồn cấu hình lâu dài; reconciliation có thể ghi đè thay đổi. Thay đúng CR/nguồn được quản lý và kiểm tra tài nguyên kết quả.

### 6.3. Reference có thể kích hoạt rollout

Tài liệu Operator hiện hành mô tả việc theo dõi Secret/ConfigMap được tham chiếu và rolling restart khi phát hiện thay đổi có ý nghĩa. Điều đó khác hành vi mặc định của một Deployment tự quản.

Cần đối chiếu đúng phiên bản, object nào được Operator biết tới và cơ chế phát hiện. Không coi mọi file do một agent ngoài ghi hoặc mọi Secret cùng namespace đều được Operator tự theo dõi.

Theo dõi reconciliation, rollout, readiness và luồng mới sau cập nhật. “Secret đã đổi” chưa chứng minh mọi Pod đã dùng giá trị mới.

## 7. Hành vi cập nhật: ba mốc phải tách biệt

```text
Giá trị mới tại nguồn
    -> object/file tại cluster đã cập nhật
    -> tiến trình và kết nối mới thực sự dùng giá trị mới
```

### 7.1. Environment không đổi trong tiến trình đã chạy

Giá trị lấy qua `secretKeyRef`/`configMapKeyRef` cho environment được cấp khi container khởi tạo. Sửa object không tự thay environment của tiến trình hiện tại; cần cơ chế tái tạo/rollout phù hợp.

### 7.2. Volume có cơ chế cập nhật riêng

Mount Secret/ConfigMap dạng volume có thể được kubelet cập nhật theo cơ chế của Kubernetes, không nhất thiết tức thời. Mount bằng `subPath` không nhận cùng kiểu cập nhật tự động. Xem hành vi chi tiết trong [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) và [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Ngay cả khi file đã mới, ứng dụng phải có cơ chế đọc lại. Không mặc định mọi tùy chọn Keycloak hot reload. Chứng thư, cấu hình server và realm provider có thể có vòng đời áp dụng khác nhau.

### 7.3. Immutable object và tên có phiên bản

Nếu dùng object immutable hoặc tên theo revision, thay đổi bằng cách tạo object mới và cập nhật reference. Cần giữ các version còn cần cho rollout/rollback, rồi thu dọn đúng lịch.

Không dùng checksum/annotation chứa plaintext secret hoặc hash dễ dò của password như bằng chứng công khai. Dùng revision/version ID an toàn và quy trình của controller được chọn.

## 8. Nguồn credential bên ngoài và danh tính workload

### 8.1. Những mô hình phổ biến

| Mô hình | Giá trị đi qua đâu? | Điều cần kiểm soát |
|---|---|---|
| Automation tạo Kubernetes Secret | Kho nguồn → API Secret → Pod | Quyền controller, encryption at rest, backup và rollout |
| CSI/agent cấp file | Kho nguồn → volume/file → workload | Quyền kho, thời gian cập nhật, file permissions và reload |
| Workload lấy trực tiếp bằng API | Workload identity → kho → tiến trình | Library/provider hỗ trợ, timeout, token lifetime và quyền |
| GitOps với dữ liệu mã hóa/tham chiếu | Repo → controller → Secret/nguồn runtime | Khóa giải mã, quyền pipeline và plaintext sau giải mã |

Không có mô hình nào tự làm secret không bao giờ xuất hiện trong bộ nhớ nơi sử dụng. Chọn theo yêu cầu audit, khả năng vận hành và phạm vi hỗ trợ, rồi kiểm tra toàn bộ đường.

### 8.2. Service account Kubernetes khác service account Keycloak

Service account Kubernetes là danh tính của workload đối với Kubernetes và các tích hợp phù hợp. Service account của một Keycloak client là danh tính ứng dụng trong realm. Chúng có vòng đời, audience và quyền khác nhau.

Không dùng một token Kubernetes để thay database password hoặc OIDC client secret trừ khi cơ chế đó được hệ thống đích và tổ hợp triển khai hỗ trợ rõ ràng.

Khi tích hợp workload identity, ưu tiên cơ chế token có thời hạn/audience phù hợp thay vì sao chép token dài hạn không được quản lý. Nếu workload không cần Kubernetes API, đánh giá hạn chế việc cấp token tự động theo cơ chế được triển khai hỗ trợ. Xem [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 8.3. Credential động cần cơ chế làm mới

Một token ngắn hạn cấp lúc startup có thể hết hạn trong khi Pod vẫn chạy. Cần biết ai gia hạn, Keycloak đọc lại ra sao và connection pool mở kết nối mới bằng giá trị nào.

Không chỉ thay secret tĩnh bằng một token có TTL ngắn rồi coi vòng đời đã hoàn tất. Thử cả hết hạn, nguồn kho tạm mất kết nối, node mới và failover.

## 9. RBAC và quyền gián tiếp đọc bí mật

### 9.1. Không chỉ kiểm tra quyền get Secret

`get`, `list` và `watch` Secret là những quyền nhạy cảm. Đồng thời, người có thể tạo/sửa Pod trong namespace có thể tìm cách mount hoặc chạy workload đọc Secret, tùy các chính sách áp dụng.

Vì vậy, cần xem cùng nhau:

- Quyền đọc Secret trực tiếp.
- Quyền tạo/sửa workload và chọn service account.
- Quyền exec/debug hoặc thêm container.
- Quyền sửa ConfigMap/CR/endpoint.
- Quyền controller/Operator và phạm vi namespace nó quản lý.
- Quyền node/control plane và backup.

Các thực hành được trình bày trong [Kubernetes: Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

### 9.2. Tách danh tính và phạm vi

Operator cần quyền điều phối tài nguyên được quản lý; Pod Keycloak không mặc định cần cùng quyền đó. Bộ đồng bộ secret cũng không cần quyền sửa mọi CR hoặc đọc mọi môi trường.

Cấp quyền tối thiểu theo vai trò và namespace. Nếu một controller có thể đọc tất cả secret production, cần đánh giá phạm vi tác động của chính controller, image và đường cập nhật của nó.

### 9.3. Encryption at rest, audit và backup

Cấu hình mã hóa lưu trữ Secret theo khả năng cluster và chính sách. Bảo vệ cả khóa mã hóa, etcd/control-plane backup và quyền tải bản sao. Base64 trong API representation không thay bước này.

Audit cần giúp xác định ai đọc/thay đổi/tham chiếu dữ liệu mà không tự tạo một bản sao plaintext trong log. Kiểm tra mức ghi request/response của audit policy và quyền người đọc hệ thống audit.

## 10. Xoay secret theo nguồn và theo Pod

### 10.1. Runbook chung

1. Xác định credential, nguồn sở hữu, mọi consumer và cách cập nhật từng loại.
2. Kiểm tra nguồn có cho phép hai credential/tài khoản chuyển tiếp không.
3. Cấp giá trị mới và đưa vào kho theo version được quản lý.
4. Đồng bộ object/file hoặc cập nhật reference đúng namespace/key.
5. Để Operator rollout hoặc thực hiện cơ chế áp dụng được chọn cho workload tự quản.
6. Tạo kết nối/flow mới trên các Pod đại diện, gồm Pod mới tạo.
7. Thu hồi credential cũ tại hệ thống đích khi đủ điều kiện, rồi xác minh lại.
8. Thu dọn version/bản tạm theo lịch và lưu metadata kết quả.

Không giả định thay Kubernetes Secret đã kết thúc mọi kết nối database dùng password cũ. Pool cũ có thể tiếp tục hoạt động, che việc một Pod chưa cập nhật.

### 10.2. Quy trình có thể gây rollout và ảnh hưởng capacity

Tính số Pod đồng thời, connection budget và thời gian drain. Một Secret dùng cho nhiều deployment có thể kích hoạt nhiều rollout, tùy cơ chế controller.

Nếu đổi username và password, cần giữ đúng cặp. Cập nhật hai key/đối tượng rời nhau có thể tạo cửa sổ không khớp nếu quy trình không bảo đảm thứ tự và cách áp dụng.

### 10.3. Rollback phải khớp nguồn cấp

Quay lại reference cũ chỉ có ích nếu credential cũ còn được nguồn chấp nhận và còn an toàn. Không rollback về một giá trị đã lộ hoặc đã bị thu hồi.

Sau restore cluster/Secret từ backup, phải đối chiếu version đang được database/IdP/SMTP/LDAP chấp nhận. Không hồi sinh credential cũ chỉ vì object backup vẫn có nó.

## 11. Chẩn đoán an toàn

### 11.1. Kiểm tra metadata trước

Có thể xem tên/type/key mà không chủ động giải mã giá trị, ví dụ:

```bash
kubectl -n identity-prod get secret keycloak-db-credentials \
  -o go-template='{{.metadata.name}}{{"\n"}}{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}'
```

Lệnh chỉ định dạng tên/key trong đầu ra, nhưng vẫn là một thao tác API đọc object Secret và cần quyền phù hợp. Công cụ/client có thể nhận dữ liệu object; không coi output đã che là một ranh giới phân quyền mới.

Không dùng `kubectl get secret ... -o yaml` rồi gửi toàn bộ vào ticket. Không in environment hoặc nội dung volume để “chứng minh Pod nhận đúng”.

### 11.2. Bảng lỗi thường gặp

| Triệu chứng | Câu hỏi cần kiểm tra |
|---|---|
| Pod không start do reference | Object có đúng namespace/name/key không? |
| Pod chạy nhưng xác thực lỗi | Giá trị nguồn, ký tự, version và endpoint có đúng không? |
| Secret đổi nhưng hành vi không đổi | Environment/volume/Operator/reload áp dụng theo cơ chế nào? |
| Chỉ Pod mới lỗi | Mount, quyền, image, source hoặc reference có khác không? |
| File đã mới nhưng kết nối cũ vẫn hoạt động | Tiến trình/pool có còn dùng giá trị cũ không? |
| Operator sửa lại cấu hình | Có đang sửa tài nguyên sinh ra thay vì CR không? |
| Secret nguồn đúng nhưng server nhận khác | Shell/template/cơ chế nội suy có biến đổi ký tự không? |
| Permission denied với file | UID/GID/security context và quyền mount có khớp không? |

Với ký tự `$` hoặc biểu thức trong credential, đối chiếu cơ chế bảo toàn giá trị của release Keycloak, chẳng hạn tiền tố `KCRAW_` khi được hỗ trợ. Không tự đổi tên biến trong CR do Operator quản lý nếu nó có field chính thức; phải dùng đường được Operator hỗ trợ.

## 12. Ma trận kiểm chứng

Dùng secret thử và tài nguyên trong phạm vi được phép. Không đưa credential production vào môi trường thử để xác nhận kết nối.

| Trường hợp | Bằng chứng mong đợi |
|---|---|
| ConfigMap không chứa secret | Review schema/nội dung và pipeline không nhúng giá trị bí mật |
| Key bắt buộc thiếu | Lỗi rõ, không fallback password hoặc endpoint yếu |
| Reference sai namespace | Không đọc ngầm secret môi trường khác |
| Người không có quyền đọc | RBAC/admission giữ đúng ranh giới trực tiếp và qua Pod |
| Update qua environment | Pod được tái tạo theo cơ chế đã định, version mới được dùng |
| Update volume/subPath | Hành vi được hiểu và có bước áp dụng phù hợp |
| Operator reference thay đổi | Reconcile/rollout và luồng mới đạt |
| Secret có ký tự đặc biệt | Giá trị tới consumer được bảo toàn |
| Kho ngoài tạm lỗi | Hành vi đúng thiết kế, không lộ log hoặc dùng credential mặc định |
| Xoay database/IdP/LDAP/SMTP | Consumer mới hoạt động, credential cũ được nguồn thu hồi |
| Restore | Không dùng nhầm version đã thu hồi và không mở rộng quyền |
| Logging/debug | Không có plaintext, token hoặc private key trong dữ liệu thu thập |

Đóng thay đổi bằng metadata như object/reference, secret version, Pod revision, thời điểm rollout và kết quả kết nối mới. Không cần lưu giá trị thật trong biên bản.

## 13. Bài tập áp dụng

Một nhóm đặt hostname và database password vào cùng ConfigMap. Secret TLS được mount bằng `subPath`. Khi password database đổi, họ chỉ cập nhật ConfigMap rồi thấy các Pod vẫn healthy. Họ dùng Operator nhưng sửa environment trực tiếp ở Deployment do nó sinh ra. Nhân viên hỗ trợ không có quyền `get Secret` nhưng có thể tạo Pod tùy ý trong namespace.

**Yêu cầu:** chỉ ra các đường rủi ro và đề xuất cấu trúc quản lý đúng.

**Hướng phân tích:**

1. Chuyển password sang nguồn secret được quản lý, đánh giá giá trị đã bị lộ qua ConfigMap/repository/log và thu hồi khi cần. Giữ hostname trong cấu hình được bảo vệ tính toàn vẹn.
2. Xác định việc cập nhật TLS qua `subPath` không tự theo cùng cơ chế volume cập nhật. Dùng phương án mount/rollout/reload phù hợp và thử bắt tay mới.
3. Health của Pod có thể không buộc mở kết nối database mới. Cần kiểm tra credential version, tiến trình và pool mới.
4. Thay field/reference trong Keycloak CR theo schema, tránh sửa tài nguyên sinh ra sẽ bị reconciliation ghi đè.
5. Xem lại quyền tạo Pod, service account, exec/debug và admission, không chỉ quyền `get Secret`.
6. Thử node/Pod mới và restore để chứng minh quy trình không phụ thuộc một bản plaintext hoặc state cũ đang được giữ trong tiến trình.

Mẫu hợp đồng phân phối một credential:

```text
Mục đích, môi trường và hệ thống sở hữu:
Kho nguồn và version:
Kubernetes namespace/object/key hoặc đường volume:
Workload identity và quyền đọc:
Keycloak field/configuration source tiêu thụ:
Operator/self-managed và cách áp dụng cập nhật:
Thời gian phân phối, reload/rollout và thử kết nối mới:
Thu hồi tại nguồn và rollback:
Audit/retention/backup:
Bằng chứng kiểm thử và người chịu trách nhiệm:
```

Secret và ConfigMap là các công cụ trong chuỗi phân phối, không phải toàn bộ hệ thống quản lý credential. Thiết kế tốt giữ giá trị nhạy cảm khỏi artifact chia sẻ, giới hạn quyền ở từng chặng và chứng minh được phiên bản nào đang được Keycloak sử dụng trên mọi Pod cần thiết.