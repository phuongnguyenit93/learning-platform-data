# Ứng phó cấu hình sai, thiếu biến môi trường và thay đổi bí mật

Một ứng dụng có thể không đổi một dòng code nhưng bất ngờ ngừng hoạt động sau khi một cấu hình được phát hành: biến môi trường dùng cho kết nối database bị đổi tên, một secret bị tạo trong sai namespace, chứng chỉ TLS hết hạn, hoặc hệ thống quản lý bí mật xoay vòng mật khẩu trước khi các instance ứng dụng kịp nhận thông tin mới. Ở trường hợp dễ nhận thấy, container không khởi động. Ở trường hợp khó hơn, pod vẫn **Running/Ready**, nhưng chỉ một phần request trả 401/403, một vùng tiếp tục dùng credential cũ, hoặc một worker vẫn nhận message song không thể ghi dữ liệu.

**Đây là sự cố về trạng thái cấu hình đang có hiệu lực, không chỉ là lỗi “thiếu một biến”.** Điều tra đúng phải trả lời: *ứng dụng nào đang nhận giá trị gì theo phiên bản và nguồn nào; thay đổi có đến được mọi instance không; thông tin xác thực ở phía đối tác còn được chấp nhận không; và sửa cấu hình có thể gây tác dụng phụ nào?* Khôi phục nhanh bằng cách sao chép credential sang chat, bỏ kiểm tra TLS hay mở quyền truy cập rộng có thể làm hậu quả nặng hơn cả outage ban đầu.

Bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module rèn kỹ năng quản lý sự cố dịch vụ từ phát hiện, phân cấp tác động, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Trọng tâm của bài là **ứng phó cấu hình sai, thiếu biến môi trường và thay đổi bí mật** trên ứng dụng chạy Kubernetes, container, máy chủ truyền thống và hệ thống quản lý secrets. Lệnh, mốc thời gian, cấu hình và ngưỡng bên dưới là ví dụ để học; chỉ thao tác production theo quyền và quy trình hiện hành.

> **Nguyên tắc nền tảng:** Xác minh **cấu hình hiệu lực, nguồn và phiên bản** trước khi thay đổi; ưu tiên kiểm tra **metadata và khả năng kết nối**, không đọc hoặc công bố **giá trị secret**. Một secret tồn tại không chứng minh ứng dụng đã nạp nó, và một ứng dụng nạp secret mới không chứng minh hệ thống đích đã chấp nhận nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt configuration, environment variable, feature flag, ConfigMap, Secret, chứng chỉ, token, credential và cấu hình được tạo động.
2. Xác định các failure mode: **missing key, wrong value/format, wrong scope, stale config, permission denied, expiry, rotation order, drift, cache và partial rollout**.
3. Dựng đường đi **source of truth → deployment/sync → container/process → dependency** để tìm nơi giá trị không còn đúng.
4. Điều tra Kubernetes ConfigMap/Secret, env/envFrom, volume mount, secret manager và quyền truy cập **mà không làm lộ bí mật**.
5. Phân biệt thay đổi secret trong kho với **thời điểm ứng dụng thật sự dùng phiên bản mới**, nhất là env injection, mounted files, startup cache và connection pool.
6. Lập phương án rotation/rollback có **overlap, phạm vi, approval, guardrail và đường phục hồi** khi hệ thống cho phép.
7. Điều phối Incident Command, truyền thông có bằng chứng và kiểm chứng cả kỹ thuật lẫn kết quả nghiệp vụ.
8. Thiết kế runbook, observability, canary, kiểm thử cấu hình và game day để phòng ngừa tái diễn.

## 1. Phân biệt cấu hình thông thường và bí mật

| Thành phần | Ví dụ về *tên* hoặc chức năng | Mục đích và rủi ro |
| --- | --- | --- |
| **Cấu hình không nhạy cảm** | SERVICE_PORT, REGION, LOG_LEVEL, RETRY_TIMEOUT | Điều chỉnh hành vi ứng dụng; sai giá trị có thể gây timeout, sai routing hoặc tăng tải. |
| **Biến môi trường** | DB_HOST, PAYMENT_ENDPOINT, APP_MODE | Một cơ chế truyền giá trị vào process, **không phải kho lưu trữ an toàn tự thân**. |
| **Feature flag** | ENABLE_NEW_CHECKOUT, USE_CACHE_V2 | Bật/tắt nhánh hành vi, có thể thay động theo người dùng/vùng/đợt phát hành. |
| **Credential/secret** | DB_PASSWORD, API_TOKEN, SERVICE_PRIVATE_KEY | Giá trị nhạy cảm cho xác thực/ký/mã hóa; phải bảo vệ truy cập, rotation và audit. |
| **Certificate/trust material** | TLS_CERT_PATH, CA_BUNDLE_PATH | Chứng thực danh tính và niềm tin TLS; có hạn hiệu lực, chain và hostname. |
| **Secret reference** | Tên secret, key, path hoặc version | Chỉ tới nơi lấy bí mật; reference có thể đúng cú pháp nhưng trỏ nhầm scope/phiên bản. |
| **Cấu hình từ xa** | Central config service, secret manager, discovery | Có thể được cache, refresh định kỳ hoặc đồng bộ bất đồng bộ. |
| **Cấu hình được nạp từ image/file** | app.yaml, command-line flags, image defaults | Có thể ghi đè giá trị khác theo thứ tự ưu tiên của ứng dụng. |

**Secret không đơn giản là một biến môi trường có tên PASSWORD.** Một chuỗi chứa mật khẩu vẫn nhạy cảm dù được đặt trong ConfigMap, log hoặc file cấu hình thường. Ngược lại, không phải mọi khóa trong Kubernetes Secret đều được mã hóa end-to-end theo mặc định: API biểu diễn data ở dạng base64, **base64 là encoding, không phải mã hóa bảo mật**. An toàn của Kubernetes Secret cần RBAC, kiểm soát truy cập API/etcd, encryption at rest khi được cấu hình và biện pháp phù hợp toàn hệ thống.

### Hai câu hỏi phải tách

- **Có giá trị phù hợp không?** Đúng key, định dạng, namespace, phiên bản, thời hạn và nguồn.
- **Có quyền sử dụng và được phía đích chấp nhận không?** RBAC/IAM, KMS, role, database user, API provider, certificate trust hoặc token audience.

Thiếu tên secret khác với secret có tồn tại nhưng bị từ chối. Cả hai đều có thể dẫn tới startup failure hoặc authentication error, nhưng cách xử lý khác nhau.

## 2. Bản đồ failure mode thường gặp

| Dạng lỗi | Triệu chứng có thể thấy | Bằng chứng cần thu an toàn |
| --- | --- | --- |
| **Thiếu biến bắt buộc** | App thoát khi startup, ghi “missing required configuration”; hoặc mặc định sai. | Tên khóa bắt buộc, validation status, image/revision, nguồn cấu hình. |
| **Sai chính tả/case** | DB_HOST khác Db_Host; app không tìm được key. | Danh sách tên biến dự kiến và key reference, không xem value. |
| **Sai định dạng/kiểu** | Timeout parse lỗi, URL thiếu scheme, bool được diễn giải khác, dấu xuống dòng trong secret. | Loại parse error, schema validation, metadata; không in nguyên secret. |
| **Cấu hình ở sai namespace/scope** | Pod không lấy được secret; chỉ workload một vùng lỗi. | Namespace, service account, key name, resource refs và sync state. |
| **Secret reference sai** | CreateContainerConfigError hoặc lỗi mount; app không start. | Pod events, secret/key reference, namespace, optional flag. |
| **Secret đã đổi nhưng process còn dùng bản cũ** | Một số instance thành công, số khác 401/403; lỗi sau revoke credential cũ. | Pod start time, config version marker, reload status, connection behavior. |
| **Secret hết hạn/thu hồi** | 401/403, TLS handshake failure, token invalid/expired. | Expiry metadata, issuer/audience/trust, phía provider logs, không lộ token. |
| **Rotation sai thứ tự** | Source đã cập nhật nhưng DB/provider chỉ chấp nhận một phần hoặc đã revoke quá sớm. | Change/audit timeline, consumer rollout, dual-validity window. |
| **Quyền đọc secret mất hiệu lực** | PermissionDenied, AccessDenied, 403 từ secret manager. | IAM/RBAC decision, service identity, role binding, audit events. |
| **Sync operator/controller lỗi** | External secret source đúng, Kubernetes Secret chưa được đồng bộ. | Controller health, sync condition, metadata/version, retries. |
| **Config drift/precedence** | Pod r42 nhận endpoint khác pod r41 dù cùng tên môi trường. | Effective config fingerprint không nhạy cảm, flags, file/env precedence. |
| **Cấu hình tốt nhưng dependency lỗi** | Không thể kết nối dù credential đúng. | DNS/TLS/network, provider health, connection refused vs auth rejected. |

Một dấu hiệu đơn lẻ không chứng minh nguyên nhân. **HTTP 401** có thể do token sai, expired, audience không khớp, clock skew hoặc cấu hình phía provider. **HTTP 403** có thể là quyền bị từ chối dù danh tính đã xác thực. **Connection refused** không tự nói credential sai.

## 3. Trạng thái cấu hình: từ nguồn đến process đến hệ thống đích

Một sự cố thường xảy ra vì các tầng đang ở **những phiên bản khác nhau**.

~~~mermaid
flowchart TD
    A["Nguồn chuẩn: repo config / secret manager / certificate authority"]
    A --> B["Pipeline, GitOps hoặc sync controller"]
    B --> C["ConfigMap/Secret/file/volume/env injection"]
    C --> D["Ứng dụng nạp startup hoặc runtime refresh"]
    D --> E["Credential cache / connection pool / TLS context"]
    E --> F["Dependency: DB/API/provider/identity"]
    A -. "Audit, revision" .-> G["Timeline thay đổi và phạm vi"]
    B -. "Sync status" .-> G
    C -. "Object version / reference" .-> G
    D -. "Reload marker / health" .-> G
    F -. "Auth/TLS logs" .-> G
    G --> H["TL phân biệt tầng sai và cách mitigation"]
~~~

### Sáu câu hỏi hiệu quả nhất

1. **Nguồn chuẩn thực tế là đâu?** GitOps repository, hệ thống secret manager, CA, database credential authority hay tham số cấu hình?
2. **Thay đổi nào vừa xảy ra?** Ai/công cụ nào ghi, vào lúc nào, đối tượng nào, version nào? Chỉ dùng audit để hiểu hệ thống, không quy lỗi cá nhân.
3. **Đã phân phối đến đích chưa?** Namespace, cluster, workload, vùng, sidecar, external secret sync status.
4. **Process có nạp giá trị mới không?** Qua env lúc start, file mount, SDK refresh, sidecar hay config cache?
5. **Connection/session có tiếp tục dùng credential cũ không?** Pool, token cache, TLS context, long-lived sessions.
6. **Dependency có chấp nhận giá trị mới không?** Thời điểm kích hoạt/revoke, quyền, cert chain, issuer/audience, host name.

### Phân biệt “desired” và “effective”

- **Desired config:** giá trị mà repo hoặc secret source muốn hệ thống có.
- **Materialized config:** object/file/volume đã được pipeline/controller tạo.
- **Loaded config:** giá trị process thực sự đã nạp.
- **Used credential:** giá trị connection/session/request đang thật sự sử dụng.
- **Accepted state:** trạng thái dependency chấp nhận và phục vụ thành công.

Một secret manager hiển thị phiên bản mới nhất **không có nghĩa** mọi process đã chuyển sang phiên bản đó. Một rollout báo thành công cũng không tự bảo đảm các session cũ đã được tái tạo.

## 4. Thứ tự ưu tiên cấu hình và nguy cơ drift

Ứng dụng có thể đọc cùng một tham số từ nhiều nguồn: mặc định trong image, config file, flags, environment variables, feature service, startup arguments hoặc runtime configuration. **Thứ tự ghi đè phụ thuộc framework và phiên bản**, không có quy tắc chung áp dụng cho mọi ứng dụng.

### Ví dụ xung đột

- Helm values ghi PAYMENT_ENDPOINT là endpoint vùng A.
- Một env var được inject từ workload lại đặt endpoint vùng B.
- Code có giá trị mặc định riêng khi biến không tồn tại.
- Feature service trả override theo tenant khiến chỉ một nhóm khách chịu lỗi.
- Sidecar/sync controller cập nhật file nhưng app vẫn giữ cấu hình trong bộ nhớ.

### Quy trình xác định effective config

1. Lấy **khóa cấu hình cần kiểm tra**, không lấy giá trị secret.
2. Kiểm tra bảng precedence được ứng dụng/framework công bố trong runbook.
3. Xác định revision/config version/feature cohort và container start time.
4. So sánh những instance **lỗi** với instance **khỏe** trên cùng đường đi người dùng.
5. Với giá trị không nhạy cảm, dùng cách đọc cấu hình hiệu lực đã được phê duyệt.
6. Với secrets, chỉ quan sát **version ID/fingerprint được thiết kế an toàn**, tính hợp lệ/expiry và auth outcome; tránh dump plaintext hoặc hash tùy tiện gây fingerprint yếu/lộ thông tin.
7. Kiểm tra tài liệu change và audit để tìm một nguồn ghi đè không mong muốn.

**Đừng in toàn bộ environment của process.** Lệnh có khả năng hiển thị biến môi trường hoặc manifest hoàn chỉnh có thể làm lộ credential, token, tên hệ thống nhạy cảm. Trong incident, một bằng chứng “khóa X có mặt và revision Y đang dùng” thường đủ hơn việc thấy toàn bộ value.

## 5. Thiếu biến môi trường: startup fail hay lỗi âm thầm?

Một biến bắt buộc không tồn tại có thể gây:

1. **Fail fast:** app từ chối start, ghi tên khóa bị thiếu; container restart liên tục.
2. **Implicit default:** app dùng endpoint/timeout mặc định không phù hợp production.
3. **Partial behavior:** chỉ một code path gọi tới secret/endpoint mới báo lỗi khi có traffic.
4. **Inconsistent replicas:** pod mới thiếu biến trong khi pod cũ vẫn dùng cấu hình từ trước.
5. **Malformed value:** biến có mặt nhưng là chuỗi rỗng, sai scheme, sai unit, có khoảng trắng/newline hoặc bị quote theo cách không mong muốn.

### Ví dụ: một cấu hình có “giá trị mặc định” không nên có

Giả sử service xử lý thanh toán bắt buộc khai báo PAYMENT_PROVIDER_ENDPOINT và credential reference. Nếu env endpoint bị thiếu nhưng app tự chọn **sandbox/default public endpoint**, pod có thể vẫn Ready mà mọi giao dịch sai đích. Vì vậy một số cấu hình cần **validation bắt buộc và không có default production nguy hiểm**.

### Lược đồ kiểm tra cấu hình

| Thuộc tính | Ý nghĩa | Ví dụ kiểm tra không lộ bí mật |
| --- | --- | --- |
| **required** | Bắt buộc tồn tại. | Tên khóa có được inject? |
| **non-empty** | Không được chỉ là chuỗi rỗng/whitespace. | Thông báo “invalid setting PAYMENT_ENDPOINT”, không log value. |
| **type** | Boolean, duration, integer, enum, URL. | Validation có báo sai kiểu/khoảng giá trị không? |
| **range** | Timeout, pool size, retry limit trong phạm vi cho phép. | Đối chiếu schema và profile tải. |
| **referential** | Secret/path/key/endpoint có tồn tại đúng scope không? | Metadata refs và sync conditions. |
| **credential validity** | Token/cert/key còn được chấp nhận. | Health/auth outcome và expiry metadata, không công bố bí mật. |
| **compatibility** | App version hỗ trợ key/schema/secret version này không? | Compatibility matrix và canary. |
| **safe default** | Bỏ trống có an toàn hay nên fail fast? | Policy theo nguy cơ nghiệp vụ. |

### Chú ý parsing

Trong manifest Kubernetes, **env.value** là chuỗi; trong các template YAML/Helm có thể phát sinh vấn đề ép kiểu hoặc quoting nếu viết sai. Một duration viết “30” có thể được hiểu là 30 giây hoặc mili-giây tùy thư viện. Đừng sửa giá trị bằng phỏng đoán; xác nhận schema và hành vi thực.

## 6. Kubernetes: ConfigMap, Secret, env và volume là các cơ chế khác nhau

Kubernetes cho phép ứng dụng lấy cấu hình từ **literal env**, ConfigMap, Secret, files hoặc CSI/external integrations. Mỗi cơ chế có vòng đời cập nhật riêng.

### Những điểm phải nhớ

- **Secret** và **ConfigMap** là resource có namespace. Workload phải tham chiếu đúng resource và key.
- **env.valueFrom.secretKeyRef/configMapKeyRef:** biến môi trường được xác định khi container được tạo; thay Secret/ConfigMap **không tự thay env trong process đang chạy**.
- **envFrom:** tải nhiều key thành environment variables; key không phù hợp quy tắc tên env có thể bị bỏ qua kèm warning event tùy phiên bản/cơ chế.
- **Secret/ConfigMap volume projection:** nội dung mounted file có thể được kubelet cập nhật sau một độ trễ, không phải cập nhật tức thì; **ứng dụng có reload file hay không là chuyện khác**.
- **subPath mount:** container gắn file qua subPath thường **không nhận cập nhật projection tự động** theo cách volume thông thường.
- **immutable Secret/ConfigMap:** khi được đặt immutable, không cập nhật data tại chỗ; chiến lược thay resource/references phụ thuộc runbook.
- **Secret do controller tạo từ external source:** tồn tại thêm một tầng sync; controller health và status quan trọng ngang object cuối.
- **Kubernetes Secret data được API biểu diễn base64**, không được phép coi cách biểu diễn này là mã hóa bảo mật.

### Ví dụ tham chiếu Secret không chứa giá trị

~~~yaml
# Ví dụ mô tả cách tham chiếu; không chứa credential thật.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example/checkout:r42
          env:
            - name: PAYMENT_PROVIDER_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: checkout-runtime
                  key: payment-endpoint
            - name: PAYMENT_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-payment-credentials
                  key: api-token
~~~

Đây chỉ là ví dụ về **tham chiếu**, không đủ để deploy vào production. Quyền đọc, rollout, Secret lifecycle, kiểm chứng và giới hạn môi trường phải được thiết kế thêm.

### Thiếu Secret khác với Secret cũ

| Quan sát | Khả năng | Điều kiểm tra |
| --- | --- | --- |
| Pod **CreateContainerConfigError**, event nói thiếu secret/key. | Container chưa nạp được env bắt buộc. | Namespace, tên resource/key, optional flag, sync condition. |
| Pod **FailedMount** hoặc ContainerCreating lâu. | Volume/projection không mount được. | Events, pod spec, CSI/Secret provider status và quyền. |
| Pod Running, logs báo “missing configuration”. | App không nhận đúng env/key hoặc validation sai. | Nguồn reference, tên key, container đúng, app config schema. |
| Pod Running nhưng 401 sau rotation. | App vẫn dùng credential cũ hoặc phía provider không nhận credential mới. | Start time, reload/version, provider auth logs, revoke timeline. |
| Một số pod hoạt động, số khác thất bại. | Drift giữa revisions/rollout, secret cache hoặc session cũ. | So version, pod age, rollout history, scope/vùng. |

## 7. Thu bằng chứng Kubernetes mà không in giá trị bí mật

Các lệnh bên dưới là **mẫu quan sát metadata và sự kiện**, dành cho người có quyền hợp lệ, đúng context/namespace. Không chạy mù quáng trong production. Output từ một số lệnh có thể chứa tên nội bộ, cấu hình không nhạy cảm hoặc thông tin định danh; chỉ chia sẻ theo kênh được phép.

### Xác minh cluster, workload, pod và sự kiện

~~~bash
# Trước tiên xác nhận đúng môi trường.
kubectl config current-context
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**Lưu ý:** kubectl describe pod có thể hiển thị environment literals, resource references hoặc thông tin nội bộ; không copy nguyên kết quả vào chat rộng. Chỉ trích xuất dữ kiện cần thiết sau khi làm sạch. Không dùng **kubectl exec env**, **printenv**, **echo một biến secret**, hoặc dump đầy đủ manifest/pod YAML để “kiểm tra giá trị” khi chưa có quy trình đặc biệt và kiểm soát bảo mật.

### Kiểm tra resource tồn tại bằng metadata, không trả về data

~~~bash
# Chỉ xem metadata cơ bản và type, KHÔNG yêu cầu data của Secret.
kubectl get secret <secret-name> -n <namespace> \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

kubectl get configmap <configmap-name> -n <namespace> \
  -o custom-columns=NAME:.metadata.name
~~~

Tên Secret/ConfigMap và việc nó tồn tại **không xác nhận** có đúng key/value hoặc process đã nạp nó. Muốn kiểm tra key presence, rotation version hoặc checksum cần **công cụ đã được phê duyệt có output che giá trị**, không in trường Secret data. Ngay cả tên key hoặc tài nguyên cũng có thể là thông tin nội bộ; tuân thủ RBAC.

### Kiểm tra rollout theo phiên bản và thời điểm

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get replicasets -n <namespace>
~~~

Chú ý thời điểm rollout, image digest, pods thuộc ReplicaSet nào và **pod start time** so với lúc secret thay đổi. Một Deployment có desired replicas đạt không có nghĩa các phiên bản kết nối/auth giống nhau hoặc những session cũ đã được đóng.

### Những lệnh và cách làm cần tránh

- **Không đọc Kubernetes Secret dạng YAML/JSON toàn phần để đưa lên chat:** dữ liệu base64 vẫn có thể giải mã và không an toàn.
- **Không ghi credential vào shell history, terminal recording, issue, CI log hay status update.**
- **Không dùng kubectl exec để in environment hoặc nội dung file token.**
- **Không chuyển Secret sang ConfigMap** để “cho dễ debug”.
- **Không mở rộng RBAC/IAM vô thời hạn** cho người chưa có quyền theo policy.
- **Không tắt TLS verification/hostname validation** để làm lỗi chứng chỉ biến mất.

## 8. Quan sát secret manager, external sync và identity

Không phải mọi lỗi secret đều nằm ở Kubernetes. Ứng dụng có thể nhận bí mật trực tiếp qua SDK, sidecar, CSI driver hoặc một External Secrets controller.

### Ba đường nạp phổ biến

| Đường nạp | Điểm kiểm tra | Nguy cơ đặc thù |
| --- | --- | --- |
| **Build/deploy injection** | CI/CD metadata, secret reference, revision/rollout. | Secret vô tình đi vào build artifact hoặc log; app cần restart để cập nhật. |
| **Controller đồng bộ vào Kubernetes Secret** | External source version, sync conditions, status timestamp, object metadata. | Source mới nhưng sync controller lỗi, namespace sai hoặc permission bị từ chối. |
| **SDK/sidecar/CSI đọc nguồn động** | Identity, provider availability, token lease, cache TTL, refresh/reload status. | SDK cache bản cũ, sidecar không đồng bộ, file được đổi nhưng app không reload. |

### Tín hiệu đáng tin hơn việc chỉ “có secret”

1. **Secret source health:** nhà cung cấp secrets có phục vụ được không?
2. **Identity/authz:** service account/IAM có quyền đọc đúng path/version?
3. **Sync success:** controller có cập nhật gần đây, không ở trạng thái Error?
4. **Version marker:** workload có ghi nhận ID phiên bản được nạp *theo cách được thiết kế an toàn*?
5. **Load/reload confirmation:** process có nhận event hoặc restart đúng lúc?
6. **Dependency auth outcome:** kết nối mới có xác thực thành công không?
7. **Scope:** lỗi chỉ trên một cluster, namespace, region, pod hoặc cohort?

### Không nhầm quyền của người điều tra với quyền của ứng dụng

Một operator có quyền xem metadata Secret trên Kubernetes chưa chắc process được phép đọc source secret manager. Ngược lại, workload có thể đọc được secret nhưng người trực không được quyền xem value. Đây có thể là **thiết kế phân quyền đúng**, không phải lỗi. Điều tra dựa vào metadata, audit và kiểm thử có kiểm soát, không yêu cầu cấp quyền đọc plaintext cho toàn bộ bridge.

## 9. Rotation: thay bí mật là thay đổi phân tán theo thời gian

**Credential rotation** thường gồm tạo phiên bản mới, cập nhật nơi sử dụng, xác minh kết nối, rồi mới thu hồi phiên bản cũ. Nếu đảo thứ tự, ứng dụng còn dùng phiên bản cũ có thể ngừng xác thực.

### Quy trình có giai đoạn chồng lấn khi hệ thống hỗ trợ

~~~mermaid
sequenceDiagram
    participant IC as IC / Change Owner
    participant S as Secret Manager
    participant P as DB / API Provider
    participant A as App Consumers
    participant V as Verifier
    IC->>S: Tạo credential version mới có audit
    IC->>P: Kích hoạt khả năng chấp nhận phiên bản mới
    Note over S,P: Giữ credential cũ còn hợp lệ trong cửa sổ overlap được duyệt
    S-->>A: Sync / refresh / rollout từng cohort
    A->>P: Kết nối mới bằng credential mới
    P-->>V: Auth success + business outcome
    V-->>IC: Xác nhận các consumer thuộc scope đã chuyển
    IC->>P: Thu hồi credential cũ theo approval và điều kiện
    V-->>IC: Kiểm tra không còn consumer hợp lệ dùng bản cũ
~~~

**Không phải provider nào hỗ trợ đồng thời hai credentials** hoặc cho phép xem rõ phiên bản đang dùng. Với những hệ thống chỉ có một password, cần chiến lược rotation riêng: có thể dùng tài khoản song song, blue/green identity, maintenance window, phối hợp reset và rollback có điều kiện. **Không giả định overlap luôn khả thi.**

### Bảng kiểm soát từng giai đoạn

| Giai đoạn | Cần có bằng chứng | Điểm dừng |
| --- | --- | --- |
| Chuẩn bị | Danh sách consumers, quyền, expiry, dependency, rollback plan. | Không rõ workload nào dùng credential cũ. |
| Tạo bản mới | Version ID, audit, policy quyền và nơi lưu hợp lệ. | Secret được tạo nhầm scope hoặc lộ qua log. |
| Kích hoạt ở provider | Provider chấp nhận phiên bản mới, phạm vi chính xác. | Provider chưa cập nhật nhưng muốn chuyển app. |
| Phân phối | Sync status, file/env rollout, application reload/canary. | Phần lớn consumer vẫn ở version cũ. |
| Kiểm chứng | Auth success, transaction correctness, không tăng lỗi. | Canaries lỗi hoặc chỉ metric health nội bộ xanh. |
| Revoke bản cũ | Tất cả consumers cần chuyển đã xác nhận, approval, kế hoạch khôi phục. | Còn job/worker/region sử dụng bản cũ. |
| Hậu kiểm | Không có 401/403/TLS mới; audit và expiry đúng. | Lỗi trở lại sau refresh token hoặc connection recycle. |

**Revoke có thể không hoàn tác như rollback ứng dụng.** Khi credential đã bị thu hồi, việc quay lại manifest cũ có thể chỉ đưa ứng dụng về trạng thái đang dùng secret không còn hợp lệ. Khi đó cần **cấp lại phiên bản được phép hoặc thay credential khác**, không tự tái sử dụng bí mật đã lộ/đã revoke.

## 10. Các cơ chế làm rotation “không đồng thời”

### Env injection và pod lifecycle

Với biến môi trường được inject lúc khởi chạy container, app đã nạp value vào process. Sửa Kubernetes Secret sau đó **không đổi environment của process đang chạy**. Muốn dùng bản mới có thể cần rollout/restart được kiểm soát theo policy, bảo đảm đủ capacity và điều kiện của ứng dụng. Không giả định chỉ xóa mọi pod là an toàn.

### Projected files và reload

Mounted Secret volume có thể nhận dữ liệu cập nhật **sau độ trễ đồng bộ**, nhưng app có thể:
- Chỉ đọc file ở startup rồi giữ trong memory.
- Theo dõi filesystem watch và reload, nhưng watcher không xử lý tốt atomic symlink updates.
- Dùng TLS context/connection pool cũ cho session lâu dài.
- Đọc qua subPath mount nên không nhận update tự động.
- Nạp file mới nhưng logic validation fail, giữ bản cũ hoặc crash.

Vì vậy kiểm chứng cần cả **file/materialization metadata** lẫn **runtime reload outcome** và kết nối mới.

### Token/credential caching

SDK có thể lưu token đến gần expiry, hoặc service có long-lived connection vẫn đang được xác thực bởi credential cũ. Đôi khi authentication errors chỉ xuất hiện **khi connection pool recycle**, vài giờ sau rotation. Cần quan sát cả **new connections**, token refresh và cohort pod già/trẻ.

### Thời gian và chứng chỉ

Một chứng chỉ/token có thể bị từ chối vì **expiry, not-yet-valid, clock skew, hostname, issuer, audience, CA chain hoặc revocation**. Không tự sửa bằng cách tắt kiểm tra TLS hay vô hiệu thời hạn. Kiểm tra metadata và đồng bộ thời gian theo cách hợp lệ, gọi Security/IAM khi cần.

## 11. Quy trình nhận diện tác động trong Incident Command

Cấu hình sai có thể gây **không khởi động**, **lỗi một nhánh chức năng** hoặc **sai hành vi nghiệp vụ dù service báo khỏe**. IC phải xếp ưu tiên theo mức độ ảnh hưởng thực.

| Triệu chứng | Nguy cơ | Dữ kiện đầu tiên |
| --- | --- | --- |
| 100% pods bản mới không start do secret reference. | Mất capacity nhanh khi rollout. | Ready/desired, pod events, ReplicaSets và blast radius. |
| Một vùng trả 401/403 sau rotation. | Phụ thuộc xác thực chéo vùng; partial outage. | Auth outcome theo vùng/version/pod age. |
| Chỉ các kết nối mới lỗi TLS sau cert update. | Kết nối cũ che sự cố, hồi phục có thể chưa bền. | Handshake success, cert chain/expiry metadata, connection recycle. |
| App dùng endpoint sai nhưng 200 OK. | Ghi/đọc nhầm hệ thống hoặc môi trường, nguy cơ dữ liệu. | Business reconciliation, destination identity, audit metadata. |
| Token refresh lỗi mỗi 60 phút. | Gián đoạn theo chu kỳ, khó phát hiện khi canary ngắn. | Refresh timing, TTL, issuer, credential source version. |
| Worker còn chạy nhưng không thể đọc secret. | Queue lag, retry storm và công việc tồn. | Secret manager permission/availability, queue metrics. |

### Câu hỏi cần trả lời ngay

1. Người dùng thấy lỗi gì: login, checkout, tạo đơn, đọc dữ liệu, batch hay tích hợp?
2. Có dấu hiệu sai dữ liệu, lộ secret, đăng nhập trái phép hay chỉ outage?
3. Tác động theo **version/region/tenant/cohort** ra sao?
4. Sự cố tương quan với thay đổi config/secret/permission/cert nào?
5. Có thể **giữ phiên bản/instance khỏe** an toàn trong khi điều tra không?
6. Ai có quyền tạo/rotate/revoke secret; ai kiểm chứng nghiệp vụ; ai duyệt emergency change?
7. Trường hợp nào phải kích hoạt **Security Incident Response** ngoài incident dịch vụ?

**Định SEV theo chính sách tổ chức** và tiêu chí SLO/nghiệp vụ, không theo việc “secret lỗi” hay “pod vẫn Ready”.

## 12. Phân định vai trò và quyền trong sự cố cấu hình

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Tuyên bố/tái phân cấp incident, tác động, mục tiêu, phân vai, checkpoint, điều phối escalation và Comms. |
| **Technical Lead (TL)** | Tổng hợp giả thuyết, phân biệt tầng sai, đánh giá biện pháp, blast radius, điều kiện dừng và recovery DoD. |
| **Application/Service Owner** | Cấu hình cần thiết, precedence, validation, startup/reload behavior, feature flags và dependency. |
| **Platform/Delivery Owner** | Deployment/ReplicaSet/ConfigMap/Secret references, GitOps/pipeline, sync/rollout và Ready capacity. |
| **IAM/Secrets/Security Owner** | Quyền đọc, credential version, revoke/rotate, audit, tác động an toàn thông tin và đánh giá rủi ro. |
| **DB/External Provider Owner** | Trạng thái chấp nhận credential, TLS, kết nối, quotas, permissions, contract và tác động dữ liệu. |
| **Operator** | Preflight target, thực thi thay đổi có quyền, ghi audit và rollback/fallback theo plan. |
| **Business/Payments/Support Owner** | Đối soát giao dịch, phân loại tickets, luồng người dùng và mức rủi ro nghiệp vụ. |
| **Communications Lead** | Truyền thông điều đã kiểm chứng, lịch cập nhật, thông điệp duyệt theo người nhận. |
| **Scribe/Timekeeper** | Timeline, config/secret version markers không nhạy cảm, decision, approver, tasks và mốc. |

### Ranh giới thẩm quyền

IC có quyền điều phối, nhưng **không tự có quyền xem giá trị secret**, mở rộng IAM hoặc chấp thuận rủi ro dữ liệu vượt cấp. App TL có thể nhận định app cần reload, nhưng không nhất thiết được rotate credential ở phía provider. Operator thực thi chỉ trong scope được phép. Security/Privacy cần tham gia nếu có **nghi lộ bí mật**, không chỉ khi hệ thống đã bị tấn công.

### Không biến incident bridge thành nơi trao credential

Để kiểm tra có đủ quyền, hãy dùng **một người được ủy quyền** kiểm tra trong hệ thống secrets và chỉ báo trạng thái đã được làm sạch: “Secret reference tồn tại, version đang active, quyền của workload hợp lệ; phía provider chưa chấp nhận login mới”. Không chép giá trị vào ticket, Slack, email, status page hay lệnh shell hiển thị.

## 13. Quy trình triage có thứ tự và phản chứng

~~~mermaid
flowchart TD
    A["Ứng dụng lỗi sau thay đổi config/secret"] --> B["Xác định tác động, scope, SEV và source of truth"]
    B --> C{"Container có start không?"}
    C -- "Không" --> D["Events: missing key/ref, mount, config validation, auth to secret source"]
    C -- "Có" --> E["Auth/TLS/endpoint behavior, process config version, business outcome"]
    D --> F["So reference, namespace, schema, controller sync"]
    E --> G{"Auth/TLS error hay logic sai?"}
    G -- "Auth/TLS" --> H["Expiry/permissions/issuer/audience/cert chain/rotation overlap"]
    G -- "Logic/routing" --> I["Precedence, flag, endpoint, config drift và cohort"]
    F --> J["Tìm tầng sai: source → sync → load → dependency"]
    H --> J
    I --> J
    J --> K{"Mitigation có quyền, an toàn dữ liệu và phạm vi?"}
    K -- "Chưa" --> L["Ghi blocker, gọi approver/SME, bảo vệ hệ thống"]
    L --> J
    K -- "Có" --> M["Preflight, approval, canary, change có guardrail"]
    M --> N["Verify: startup + connection mới + SLO + nghiệp vụ"]
    N --> O{"Đạt và không còn consumer dùng bản lỗi?"}
    O -- "Không" --> J
    O -- "Có" --> P["IC chuyển trạng thái, ghi follow-up/postmortem"]
~~~

### Các bước cần giữ ngay cả khi khẩn cấp

1. **Định danh thay đổi:** đổi key, value format, secret version, quyền, endpoint hay certificate? Với secret chỉ mô tả metadata an toàn.
2. **Tìm source và phạm vi:** một region hay tất cả; process startup trước hay sau rotation; service account nào.
3. **Phân biệt không load được với load sai:** có missing key/startup error hay app đã nạp nhưng auth failed?
4. **Phản chứng:** instance khỏe dùng cùng secret version? Provider health có ổn? Có policy/IAM thay đổi?
5. **Lựa chọn:** rollback config, reissue credential, refresh process, canary hoặc degrade mode; cân nhắc hậu quả.
6. **Approval và thực thi:** đúng người duyệt, đúng workload/cluster/version, guardrail rõ.
7. **Kiểm chứng:** connection mới, phiên làm việc lâu, transaction và SLO; không chỉ pod Ready.

## 14. Những lỗi cấu hình có thể giả dạng lỗi ứng dụng khác

| Triệu chứng | Dễ nhầm với | Cách phân biệt |
| --- | --- | --- |
| App crash loop sau deploy. | Code regression hoặc OOM. | Previous logs chỉ tên env thiếu, Kubernetes secret reference/mount events. |
| CPU thấp, thread pool đầy vì DB acquire. | Deadlock nội bộ. | DB auth failures sau credential rotation, connection pool wait và timeout. |
| API 500 ở vài pod, rest khỏe. | Hạ tầng node lỗi. | Config version/pod age/revision khác nhau; node metrics bình thường. |
| HTTP 403 từ object storage. | ACL của dữ liệu người dùng. | Workload identity/role binding, token audience/expiry và audit theo service identity. |
| TLS handshake failures. | Lỗi network ngẫu nhiên. | Cert expired/chain/hostname/trust metadata và mốc rotation. |
| Worker queue lag sau secret rotation. | Thiếu worker hoặc throughput giảm. | New connection auth reject, retries/backoff; worker vẫn Running. |
| Một tính năng trả dữ liệu sai. | Bug logic release. | Flag/config precedence theo cohort; endpoint môi trường sai. |

Đừng sửa **thread pool, memory limit, network route hoặc code** trước khi đã loại trừ thay đổi cấu hình liên quan. Đồng thời cũng không quy tất cả 401 cho secret: có thể là lỗi phía provider, access policy hoặc dữ liệu request không hợp lệ.

## 15. Chọn mitigation đúng loại lỗi

| Lỗi đã có bằng chứng | Lựa chọn cần đánh giá | Điều kiện và rủi ro |
| --- | --- | --- |
| Missing env/key sau một release mới. | Tạm dừng rollout; sửa reference/cấu hình và phát hành lại có kiểm soát, hoặc giữ revision khỏe. | Schema/config compatibility, blast radius, approval, Ready capacity. |
| Secret được tạo sai namespace hoặc sai tên. | Sửa mapping/sync source có quyền, tránh copy thủ công plaintext. | Phân quyền namespace, audit, nguồn chuẩn; tránh nhiều bản sao khó rotate. |
| Secret version mới chưa đến process. | Kiểm tra sync/reload; canary controlled restart/rollout nếu cơ chế env cần. | Session, cache warmup, capacity và thứ tự chuyển consumer. |
| Credential cũ bị revoke quá sớm. | Cấp/đồng bộ credential hợp lệ mới, cập nhật consumers; phối hợp provider/owner. | Không tự bật lại credential bị nghi lộ; rollback manifest có thể vô hiệu. |
| Service account mất quyền đọc. | Điều tra IAM/RBAC change, phục hồi đúng least privilege. | Không cấp wildcard admin để giải quyết nhanh; xem rủi ro bảo mật. |
| Token/certificate hết hạn. | Rotate/reissue theo authority, validate chain và ứng dụng reload đúng cách. | Không tắt TLS validation; tránh đổi nhầm key/cert hoặc CA. |
| External secret sync lỗi. | Khôi phục controller/source/identity, kiểm tra status rồi materialization. | Không tạo Secret tay ngoài source chuẩn khiến drift kéo dài. |
| Feature flag sai cohort hoặc endpoint. | Đóng/đổi flag trong scope được duyệt, cô lập nhóm tác động. | Thay đổi luồng nghiệp vụ, giao dịch đang xử lý, config propagation delay. |
| Nghi secret đã lộ. | Kích hoạt Security Incident Response, cô lập truy cập và rotation có kiểm soát. | Không phá chứng cứ, không tái sử dụng secret bị compromise. |
| Chưa xác định nguồn lỗi. | Thu metadata, audit và telemetry, giữ revision khỏe; dùng biện pháp đã ủy quyền. | Không “thử” đổi hàng loạt secrets hoặc tắt authentication. |

### Ưu tiên tính đúng đắn trước “green dashboard”

Nếu cấu hình sai **payment endpoint** khiến ứng dụng gửi giao dịch sang nhầm môi trường, việc làm pod Ready trở lại chưa đủ; phải xác định giao dịch nào bị ghi sai và cần đối soát. Nếu xác thực đang thất bại, có thể giảm tải/giới hạn chức năng trước khi chọn rollback; tuyệt đối không gửi giao dịch thật tới test/sandbox endpoint chỉ để tránh error rate.

### Dừng rollout hay rollback?

**Pause rollout** có thể ngăn phiên bản lỗi lan rộng nhưng không làm các pod đã triển khai tự khỏe. **Rollback application** có thể không khôi phục được nếu nguyên nhân là secret bị revoke, migration không tương thích hoặc source configuration bị sửa độc lập. TL phải đánh giá **app + config + credential + dependency** như một tập trạng thái, không coi image version là toàn bộ sự thật.

## 16. Decision brief, phê duyệt và change-in-flight

Bất kể thay đổi là chỉnh env, Secret reference, IAM role, feature flag, cert hay rollout, cần biết **ai có quyền** và **có điều kiện dừng không**. Một người có quyền điều phối incident không tự có quyền rotate secret manager hay mở IAM.

### Mẫu decision brief — không có secret value

~~~text
DECISION REQUEST: DR-019 | INC-2026-091 | 10:25 ICT
Mục tiêu: khôi phục checkout API auth, không làm gián đoạn giao dịch đang chạy.
Tác động: 401 khi kết nối mới tới payment provider tại region-a;
          pod cũ còn session hoạt động, tỷ lệ giao dịch thất bại tăng.
Đã xác minh: provider vừa kích hoạt credential version V2.
               App region-a một phần process vẫn dùng V1.
Chưa rõ: toàn bộ consumers đã được lập danh sách hay chưa;
         connection pools chuyển credential theo cơ chế nào.
Phương án: rolling refresh 1 canary region-a để kiểm chứng V2.
Điều kiện: source/sync/version hợp lệ; V2 đã được provider chấp nhận;
           đủ Ready capacity, approval theo emergency change policy.
Phương án thay thế: giữ session/traffic trên nhóm đã xác minh khi an toàn;
                   yêu cầu provider hỗ trợ overlap nếu được phép.
Phạm vi: checkout-api region-a, KHÔNG region-b; không tiết lộ secret.
Guardrail: auth errors, new connection success, payment success,
           queue lag, duplicate transaction, saturation.
Rollback/fallback: chặn mở rộng, reissue qua owner nếu cần;
                   không giả định V1 còn hợp lệ sau revoke.
Approver: Change Approver; IAM/Secret Owner; Payments Owner nếu rủi ro dữ liệu.
Operator: C | TL: B | IC: A
Checkpoint: 10:35 ICT | Stakeholder update: 10:40 ICT.
Evidence: restricted audit [link], sync metadata [link], auth metrics [link].
~~~

### Mẫu Operator readback

~~~text
Operator C: Tôi chỉ cập nhật checkout-api ở cluster prod-a,
namespace payments, region-a, một replica canary, change CH-091.
Reference target trỏ version marker V2, không đọc/ghi secret value vào log.
Approval đã bao gồm scope này; kết nối mới và business transaction
sẽ được TL/Payments kiểm chứng. Nếu 401/5xx hoặc trạng thái dữ liệu
xấu đi, tôi không mở rộng và báo IC tại checkpoint 10:35.
~~~

### Những thông tin một approval hợp lệ cần làm rõ

- Người duyệt có thẩm quyền với **loại thay đổi** này hay không.
- Phạm vi: dịch vụ, cluster/namespace, region, secret reference/version, IAM role, certificate và thời hạn.
- Các giả định: overlap còn tồn tại, dependency chấp nhận credential, capacity đủ.
- Điều kiện dừng, fallback và người theo dõi.
- Audit ticket và thời điểm quyết định, không dựa vào “người quản lý đã nhắn OK” mơ hồ.

**Im lặng không phải phê duyệt.** Nếu approver chính vắng, gọi dự phòng theo quy trình; chỉ dùng cơ chế pre-approved/break-glass khi điều kiện và logging hợp lệ. Break-glass không nghĩa là chia sẻ token, tắt audit hoặc miễn đánh giá dữ liệu.

## 17. Ví dụ ứng dụng validate cấu hình mà không log giá trị nhạy cảm

Một cải tiến quan trọng là **fail fast có cấu trúc với cấu hình bắt buộc**, trong khi thông điệp lỗi chỉ cho biết **tên khóa hoặc loại kiểm tra**.

### Ví dụ Python đơn giản cho mục đích minh họa

~~~python
import os
from urllib.parse import urlparse

required = ("PAYMENT_PROVIDER_ENDPOINT", "PAYMENT_API_TOKEN")
missing = [
    name
    for name in required
    if not os.environ.get(name, "").strip()
]
if missing:
    # Chỉ ghi tên khóa, không ghi giá trị hay toàn bộ environment.
    raise RuntimeError("Missing required configuration keys: " + ", ".join(missing))

endpoint = os.environ["PAYMENT_PROVIDER_ENDPOINT"]
parsed = urlparse(endpoint)
if parsed.scheme != "https" or not parsed.netloc:
    raise RuntimeError("Invalid PAYMENT_PROVIDER_ENDPOINT: HTTPS URL required")

# Không print PAYMENT_API_TOKEN.
# Tiếp theo cần kiểm tra cấu hình, nguồn xác thực và kết nối
# có điều kiện theo runtime/application policy thực tế.
~~~

Ví dụ này minh họa **kiểm tra presence/non-empty và định dạng endpoint**; chưa đủ để xác minh domain được phép, TLS, quyền credential hay chống SSRF trong hệ thống thực. Cũng không nên tự log endpoint nếu đó là dữ liệu nội bộ nhạy cảm. Với ứng dụng có secrets, schema phải tách **tên cấu hình**, **giá trị nhạy cảm** và **trạng thái validation**.

### Lựa chọn fail-fast và degrade

- Với **credential bắt buộc để ghi giao dịch**, fail-fast hoặc từ chối readiness có thể an toàn hơn mặc định sai.
- Với tính năng không trọng yếu, **degraded mode** có kiểm soát có thể cho phép đọc thông tin mà không gọi provider.
- Với **secrets không hợp lệ**, không mặc định fallback sang credential cũ đã revoke hoặc tài khoản có quyền rộng.
- Với reload động, bản cấu hình mới chỉ nên được đánh dấu active khi validation/health check đủ; giữ bản cũ chỉ khi vẫn hợp lệ và an toàn.

### Thiết kế log hữu ích mà an toàn

~~~text
INFO  config_source=external-secrets sync=healthy
INFO  effective_config_revision=rev-42 workload=checkout-api region=region-a
WARN  required_key_missing=PAYMENT_API_TOKEN revision=rev-43
ERROR provider_auth_failed category=credential_rejected
      secret_version_label=V2 dependency=payment-provider
      request_correlation_id=[redacted-or-safe-id]
~~~

**Version label, config revision và correlation ID** cũng phải được thiết kế để không chứa plaintext hoặc thông tin nhạy cảm. Hãy dùng bộ định danh được hệ thống cho phép; không tự tạo hash của secret thô để log “fingerprint” nếu chưa được đánh giá bảo mật.

## 18. TLS certificate, trust chain và key rotation

Lỗi TLS có thể đến từ **server certificate**, **mTLS client certificate**, **trust store**, **private key**, **hostname**, **clock** hoặc thay đổi CA. Không gọi mọi TLS handshake error là “certificate expired”.

| Triệu chứng | Hướng điều tra an toàn | Cần tránh |
| --- | --- | --- |
| Certificate hết hạn hoặc chưa có hiệu lực. | Expiry/not-before metadata, đồng bộ thời gian và người quản lý cert. | Tắt kiểm tra thời hạn. |
| Hostname/SAN không khớp. | Endpoint routing, SNI, hostname, certificate subjectAltName. | Bỏ verify hostname hoặc đổi sang host không được duyệt. |
| Trust chain không hợp lệ. | CA bundle/trust store version, intermediate chain, trust rotation order. | Tin mọi CA hoặc bỏ TLS verify. |
| Certificate và private key không khớp. | Công cụ kiểm tra tương thích **không in private key**, qua người có quyền. | Paste key/cert vào ticket hay chat. |
| mTLS client identity không được chấp nhận. | Issuer, client cert lifecycle, policy của server, rotation overlap. | Dùng identity khác có quyền rộng hơn để lách. |
| Chỉ kết nối mới lỗi. | Connection pool session cache, TLS context reload, certificate deployed. | Kết luận recovered chỉ nhờ connection cũ còn mở. |

### Rotation certificate có nhiều lớp

1. Chuẩn bị **private key/certificate** mới trong kho được phép và kiểm tra các thuộc tính cần thiết bằng metadata.
2. Phân phối trust chain hoặc cấu hình chấp nhận mới **trước** khi xóa trust cũ nếu mô hình cho phép.
3. Triển khai cert/key phù hợp, reload TLS context và xác minh **new handshakes**.
4. Kiểm tra mTLS cả hai chiều, SNI và CA chain trên từng vùng/cohort.
5. Rút trust/cert cũ theo kế hoạch có phê duyệt khi các consumers đã chuyển.
6. Kiểm chứng expiry monitoring và hành vi khi kết nối dài hạn được tái tạo.

Nếu có nghi rò rỉ private key, phương án phải theo **Security Incident Response**; việc kéo dài chấp nhận khóa cũ có thể không phù hợp. Không dùng công thức overlap chung cho mọi ca.

## 19. IAM, quyền đọc secret và giới hạn môi trường

Một workload có thể thất bại khi gọi secret manager dù Secret chưa hề hết hạn. Nguyên nhân có thể là:
- Role/service account bị đổi hoặc workload binding sai.
- IAM policy mới thiếu quyền với **path hoặc version** cụ thể.
- Token workload identity hết hạn, audience/issuer sai, clock lệch.
- KMS/decrypt permission thiếu dù metadata có thể đọc.
- Secret manager/vault endpoint không sẵn sàng, network policy hoặc DNS chặn.
- Namespace/cluster mới có service account khác cluster cũ.
- Rate limit/quota của secret manager bị chạm sau restart storm.

### Một quy trình kiểm tra quyền không vượt quyền

1. Xác định **workload identity** và resource path theo metadata trong quyền.
2. Đối chiếu permission denied/403 từ audit logs và runtime errors.
3. Kiểm tra **sự thay đổi policy gần đây**, phạm vi đối tượng và phiên bản.
4. Gọi IAM/Security Owner đánh giá quyền tối thiểu cần khôi phục.
5. Áp dụng policy change theo approval, không cấp wildcard hoặc admin vô thời hạn.
6. Kiểm chứng đọc qua ứng dụng/service identity đúng scope và kiểm tra kết nối downstream.
7. Ghi follow-up loại bỏ quyền tạm khi hết thời hạn, review least privilege.

### Phân biệt hai loại 403

- **403 khi đọc secret source:** ứng dụng chưa nhận được giá trị/phiên bản cần dùng.
- **403 khi gọi provider:** ứng dụng có thể đã nạp credential nhưng bị provider từ chối quyền cho hành động cụ thể.

Dùng endpoint, log category và trace span để xác định **bên nào từ chối**, không coi hai lỗi giống nhau.

## 20. Canary, rollout và sự cố chỉ xảy ra trên một phần fleet

Đôi khi r42 mới yêu cầu env key PAYMENT_WEBHOOK_SECRET_V2, nhưng manifest r42 không inject key; r41 vẫn ổn. Nếu autoscaler mở rộng r42, capacity giảm dần dù change chính đã diễn ra trước đó.

### Quan sát cần phân đoạn

- Revision/image digest và config revision.
- Pod creation/start time trước/sau rotation.
- Region/zone/namespace/service account.
- Secret sync timestamp và reference, không hiển thị value.
- New connection/auth success, TLS handshake failure.
- Ready/desired, 5xx, latency, traffic và throughput theo version.
- Business success theo cohort, không chỉ health endpoint.

### Quy trình rollout hạn chế

1. Duy trì nguồn telemetry của phiên bản khỏe và lỗi.
2. Kiểm tra candidate config/secret reference ở một scope nhỏ, không lộ giá trị.
3. Đảm bảo dependency chấp nhận credential và các permissions đã có.
4. Nếu app nạp env lúc khởi chạy, triển khai canary process mới có quyền.
5. Đo **new connection auth + nghiệp vụ thật**, rồi mới mở rộng.
6. Dừng ở guardrail nếu tỷ lệ lỗi, stale version, DB load hoặc dữ liệu bất thường.
7. Khi mọi consumer đã chuyển, xem xét revoke credential cũ theo approval.

**Rolling restart** có thể làm mất các kết nối cũ đang che lỗi xác thực. Vì vậy triển khai bản mới cần chuẩn bị để **kết nối mới hoạt động** trước khi thay mọi replica cũ.

## 21. Khi rollback gây rủi ro lớn hơn

Tình huống hay gặp: secret đã bị lộ rồi bị revoke. Rollback deployment cũ sẽ nạp credential cũ **không còn được provider chấp nhận**. Nếu ứng dụng cũng chạy migration, image cũ có thể không hiểu dữ liệu mới. Do đó:

| Loại rollback | Có thể khôi phục điều gì? | Điều có thể thất bại |
| --- | --- | --- |
| **Rollback image** | Logic/revision ứng dụng trước. | Secret đã revoke, schema mới, API contract đổi. |
| **Rollback ConfigMap** | Một số giá trị non-secret trước đó. | Process chưa reload; endpoint cũ không còn hợp lệ. |
| **Rollback Secret reference** | Consumer trỏ về version trước. | Credential bị revoke hoặc không được phép dùng lại. |
| **Rollback IAM policy** | Quyền bị thu hẹp sai có thể khôi phục. | Mở quyền quá mức, gây rủi ro bảo mật. |
| **Rollback certificate/trust** | Có thể tạm khôi phục chain trong kịch bản hợp lệ. | Cert hết hạn/compromised hoặc peer đã bỏ trust cũ. |
| **Rollback feature flag** | Trở lại hành vi trước nếu code còn hỗ trợ. | Tác dụng phụ đã xảy ra, dữ liệu và phiên đang dở. |

### Phân loại theo khả năng hoàn tác

**Reversible:** có thể trả config về trạng thái trước mà không mất an toàn, ví dụ đổi timeout không nhạy cảm với đủ quyền. **Conditionally reversible:** cần dependency tương thích và có trạng thái phiên phù hợp. **Irreversible hoặc nhạy cảm:** revoke credential, lộ private key, rotate encryption material, ghi dữ liệu sai đích. Khi nguy cơ lớn, cần Security/Data/Risk Owner cùng approver phù hợp.

**Không tự phục hồi bằng cách dùng lại secret bị nghi lộ.** Đường đúng thường là cấp/ủy quyền một credential mới hợp lệ và đồng bộ đúng users theo kế hoạch kiểm soát.

## 22. Kiểm chứng recovery qua bốn lớp

Một pod mới Ready hoặc một lượt login vào provider thành công chưa đủ xác nhận dịch vụ đã recovered.

| Lớp | Bằng chứng cần có | Điều thường bị bỏ sót |
| --- | --- | --- |
| **Configuration/materialization** | Config/secret reference đúng, version/sync conditions hợp lệ, không còn lỗi missing key. | Object mới không tự nghĩa app đã reload. |
| **Process/connection** | New connections, token refresh, TLS handshakes và app reload thành công trên các cohort. | Long-lived sessions cũ che lỗi; refresh sau TTL mới thất bại. |
| **Service/SLO** | Ready capacity, error 401/403/5xx, latency, throughput, dependency saturation đạt tiêu chí. | Aggregate metrics xanh nhưng một region/version còn lỗi. |
| **Nghiệp vụ/dữ liệu** | Checkout/worker/synthetic transactions đúng, queue/backlog giảm an toàn, giao dịch tồn có owner. | Auth success không chứng minh đơn/tiền không bị trùng hoặc sai đích. |

### Recovery checkpoint mẫu

~~~text
CHECKPOINT 11:10 ICT | INC-091
- Source và sync: version V2 active, controller healthy tại region-a/b.
- Materialization: tất cả consumers cần chuyển đã nhận reference hợp lệ.
- Runtime: đã thử new connection và token refresh thành công theo scope.
- Service: auth error về baseline, Ready capacity đủ, p99 đạt ngưỡng SLO.
- Business: checkout synthetic/new transactions hợp lệ; tồn đọng có Payments owner.
- Security: quyền/secret cũ được revoke theo approval, không còn sử dụng hợp lệ.
- Unknowns: batch job chạy theo giờ chưa qua chu kỳ; owner kiểm chứng 12:00.
- IC decision: monitoring có điều kiện theo policy, chưa đóng follow-up.
~~~

### Cửa sổ quan sát phải theo vòng đời bí mật

Nếu token refresh sau 60 phút, chỉ xem 5 phút ngay sau restart không thể chứng minh refresh ổn. Nếu cron job dùng credential vào nửa đêm, phải có owner kiểm chứng lúc job chạy, hoặc thực hiện test được phép. Nếu chứng chỉ chỉ được dùng cho **new connection**, cần test handshake mới thay vì chỉ dựa vào session đang mở.

### Không lẫn trạng thái recovered với root cause

Khôi phục bằng phát hành lại credential có thể giải quyết auth errors nhưng chưa chứng minh **vì sao sync controller sai quyền**. Ghi phần điều tra còn lại, owner và hành động phòng ngừa, không hứa đã sửa triệt để nếu chưa có bằng chứng.

## 23. Truyền thông trong sự cố cấu hình và secret

Communications Lead nên mô tả tác động theo cách người nhận hiểu: “một số giao dịch không hoàn tất”, “đang xác minh kết nối dịch vụ ngoài”, chứ không công bố tên secret, path, credential version có ý nghĩa an ninh hoặc chi tiết gây lộ hệ thống.

### Thông báo ban đầu

~~~text
[INC-091] 10:20 ICT — Đang điều tra
Chúng tôi ghi nhận một phần yêu cầu checkout không hoàn tất tại vùng A.
Đội ứng cứu đang xác minh thay đổi cấu hình/kết nối dịch vụ liên quan
và đánh giá phương án giảm tác động trong phạm vi an toàn.
Chưa có ETA khôi phục đủ tin cậy.
Cập nhật tiếp theo: 10:40 ICT, hoặc sớm hơn khi có thay đổi quan trọng.
~~~

### Sau mitigation nhưng chưa đủ điều kiện recovered

~~~text
[INC-091] 10:45 ICT — Đang khôi phục
Một biện pháp giảm thiểu có kiểm soát đã được triển khai.
Tỷ lệ giao dịch hoàn tất đang cải thiện, đội tiếp tục xác minh các yêu cầu
đã thất bại trước đó và tính ổn định của các kết nối mới.
Chúng tôi chưa xác nhận mọi giao dịch tồn đã hoàn tất.
Cập nhật tiếp theo: 11:00 ICT.
~~~

### Truyền thông nội bộ có kiểm soát

~~~text
10:46 ICT | checkout-api region-a: auth errors với provider giảm sau canary.
Đã xác minh: một số consumers chưa refresh credential version mới trước change.
Đang kiểm chứng: token refresh, sessions cũ, batch jobs theo lịch.
Change: CH-091 trong phạm vi đã duyệt; không ghi giá trị bí mật vào record.
Payments Owner đang đối soát các giao dịch pending.
IC A | TL B | IAM Owner D | Operator C | Comms F
Checkpoint 11:00 ICT; stakeholder update 11:05 ICT.
~~~

### Trường hợp nghi secret bị lộ

Đây không đơn giản là “service degraded”. Kích hoạt quy trình Security Incident Response, giới hạn người biết, giữ bằng chứng đúng quyền và phối hợp Security/Privacy/Legal/Comms. **Không tự khẳng định không có xâm nhập hoặc không có dữ liệu bị lộ** chỉ vì ứng dụng đã xác thực trở lại.

## 24. Tình huống 1 — Thiếu env khi deploy checkout

*Tình huống hoàn toàn giả định. Giờ, vùng, phiên bản và sự kiện chỉ để luyện quy trình.*

### Bối cảnh

Checkout-api có ba replica r41 đang Ready. Lúc **09:40 ICT**, r42 thêm cấu hình bắt buộc PAYMENT_PROVIDER_ENDPOINT, nhưng manifest chỉ inject key cũ PAYMENT_API_ENDPOINT. Khi rollout r42, hai pod mới báo thiếu biến, không vượt startup validation. Số Ready giảm từ 3 xuống 1, HTTP 5xx tăng 17%.

### Triage và quyết định

| Giờ ICT | Dữ kiện | Hành động |
| --- | --- | --- |
| **09:43** | Alert Ready giảm, r42 crash loop. | IC phân vai, xác nhận tác động/SEV, giữ nguồn evidence. |
| **09:46** | Previous logs ghi thiếu tên env; pod events không báo thiếu Kubernetes Secret. | App TL kiểm tra app schema/revision và manifest references. |
| **09:48** | r41 vẫn khỏe; r42 tham chiếu key cũ. | Xác định lớp lỗi là config contract giữa app và Deployment. |
| **09:51** | TL đề xuất dừng rollout và sửa reference. | Đánh giá capacity, schema/compatibility, approval emergency change. |
| **09:54** | Approver duyệt config fix trong scope region-a. | Operator readback đúng tên key, không in secret values. |
| **10:00** | Canary mới start và kết nối provider thành công. | Mở rộng theo guardrail, theo dõi Ready/5xx/new transactions. |
| **10:12** | Ready capacity phục hồi, checkout success đạt, backlog có owner. | IC chuyển monitoring theo policy, không xóa incident history. |

### Những việc không nên làm

- Không lấy credential thật của r41 để dán vào r42.
- Không tắt validation và để app dùng endpoint mặc định.
- Không scale thêm pod r42 lỗi; chỉ tăng số lần crash.
- Không kết luận root cause từ “r42 crash” khi thiếu biến là cơ chế cụ thể.
- Không đóng incident chỉ vì manifest mới được apply; kiểm chứng kết nối và giao dịch.

### Bài học

**Config contract là một phần của compatibility giữa code và deploy.** Pipeline cần schema validation/canary trước rollout, và dashboard nên nêu **tên khóa thiếu** mà không ghi giá trị. Dùng postmortem tìm vì sao kiểm tra contract không có, không đổ lỗi cá nhân sửa tên biến.

## 25. Tình huống 2 — Password rotation làm 401/403 từng phần

### Bối cảnh

Payment provider cho phép hai credentials cùng hoạt động trong một cửa sổ. Lúc **10:00 ICT**, người quản lý secrets tạo phiên bản V2; một nhóm pod nạp env V2 qua rollout, trong khi nhóm khác tiếp tục dùng V1. Lúc **10:15**, V1 bị revoke trước khi tất cả consumers chuyển. Các pod có connection lâu còn hoạt động, nhưng khi kết nối mới được tạo, một phần request bị từ chối.

### Chẩn đoán

- So sánh auth errors theo **pod start time/version/region**, không xem giá trị credential.
- Xem audit source: V2 đã được tạo, V1 revoke khi nào, scope nào.
- Kiểm tra external sync status và điều kiện env injection/reload.
- Xác định scheduled jobs, workers và consumer ít traffic có thể còn dùng V1.
- Phân biệt 401/403 provider với 403 đọc secret manager; log endpoint/category có thể giúp.
- Đảm bảo không lấy session cũ đang hoạt động làm chứng cứ V2 đã ổn.

### Quyết định cần xem

IC/TL chọn giảm tác động bằng **canary rotation đúng scope**, IAM/Secret Owner kiểm chứng permissions và provider chấp nhận, Change Approver duyệt thay đổi, Operator thực hiện. Nếu V1 đã revoke, không rollback application tới trạng thái dùng V1; cần kế hoạch cấp/đồng bộ credential hợp lệ trong quyền. Payments kiểm chứng giao dịch chờ và idempotency.

### Điều kiện resolved

Mọi cohort thuộc phạm vi đã chuyển, **new connections và token refresh** thành công, error rate và business success đạt tiêu chí; consumers theo lịch có owner kiểm chứng. Hậu kiểm tập trung vào **thứ tự revoke, inventory và việc theo dõi effective version**, không “ai nhấn revoke”.

## 26. Tình huống 3 — Chứng chỉ mTLS mới không được chấp nhận

Một ứng dụng kết nối qua mTLS tới partner. Secret chứa client certificate được đổi lúc 16:00 ICT, nhưng trust chain ở đối tác chưa chấp nhận issuer mới. Một phần kết nối còn sống từ trước, còn **new TLS handshakes** thất bại. Pod Ready vẫn xanh vì readiness probe không thử mTLS.

### Triệu chứng và phân biệt

- TLS handshake error tăng ngay khi connection pool recycle.
- Certificate metadata phía client có chain/issuer mới; chưa thấy bằng chứng cert hết hạn.
- Đối tác báo trust config chưa được cập nhật.
- Instance cũ với session giữ lâu vẫn thành công, khiến dashboard aggregate che lỗi.
- 5xx và latency tăng ở những request cần kết nối mới.

### Hành động đúng

1. TL và Security/PKI xác minh certificate metadata, chain, hostname, client authentication policy bằng công cụ có quyền.
2. Partner Owner phối hợp đối tác về thứ tự trust/cert rollout.
3. Không tắt mTLS/hostname verification hoặc gửi private key qua chat.
4. Chọn khôi phục trust chain/credential theo chính sách, canary new handshake và audit.
5. Kiểm chứng qua đủ vòng connection recycle, không chỉ connection cũ.
6. Đánh giá tác động tới giao dịch đang pending trước retry.

## 27. Tình huống 4 — External secrets controller ngừng đồng bộ

Source secret manager đã có V3 hợp lệ, nhưng trong một cluster, controller đồng bộ Kubernetes Secret mất quyền đọc path mới. Object Kubernetes vẫn tồn tại với V2. Những pod mới nạp V2 bị provider từ chối; cluster khác hoạt động bình thường.

### Khung điều tra

| Tầng | Dữ kiện an toàn | Kết luận có thể |
| --- | --- | --- |
| Source secret manager | V3 active, audit và policy path. | Nguồn đã đổi đúng, chưa biết cluster đích. |
| Sync controller | Condition Error/AccessDenied, last sync timestamp cũ. | Có blocker ở đường materialization. |
| Kubernetes Secret | Resource tồn tại, metadata còn V2. | Tồn tại không đủ chứng minh phiên bản đúng. |
| Pod/process | Pod mới dùng env lúc khởi chạy từ materialized V2. | Restart mù quáng không tạo ra V3 nếu sync chưa sửa. |
| Provider | V2 đã hết hiệu lực, V3 hợp lệ. | Cần khôi phục quyền/sync rồi canary kết nối mới. |

### Điều phối

Platform/IAM Owner xử lý permission tối thiểu qua change, Secret Controller Owner xác minh sync success, TL nhận hiệu lực vào process, Operator thực hiện rollout trong scope, Business Owner kiểm tra tác động. Không tạo Secret thủ công chứa plaintext ngoài đường chuẩn để “cứu tạm” nếu chưa có quy trình ngoại lệ hợp lệ và bảo mật.

## 28. Tình huống 5 — Nghi bí mật bị lộ trong pipeline

Một bản log từ CI/CD vô tình chứa giá trị credential trong phạm vi người đọc rộng hơn dự kiến. Đồng thời hệ thống đang xử lý incident vì API authentication lỗi. Có hai nhánh: **service recovery** và **security containment/assessment**.

### Phản ứng ưu tiên

1. Kích hoạt Security Incident Response với owner/bridge phù hợp; không repost giá trị secret làm “bằng chứng”.
2. Giới hạn quyền truy cập log/artifact có chứa bí mật theo policy; giữ bằng chứng cần thiết và audit.
3. Đánh giá phạm vi credential, consumers, quyền và thời điểm có thể bị truy cập.
4. Lập kế hoạch revoke/rotate **theo mức nguy cơ và phương án duy trì dịch vụ an toàn**; không kéo dài dùng secret nghi lộ chỉ để giữ uptime.
5. Không coi “xóa một dòng log khỏi màn hình” là đã xử lý hết bản sao/đường phân phối.
6. Truyền thông theo Security/Privacy/Legal/Comms; không tự kết luận có hoặc không có sử dụng trái phép.
7. Hậu kiểm bổ sung secret scanning, masking, audit boundaries và xử lý rotate khẩn.

**Không đưa tên người đã tạo log thành nguyên nhân duy nhất.** Điều cần đánh giá là vì sao pipeline cho phép log secret, vì sao masking/scanning/access control không ngăn và quy trình containment có đủ quyền.

## 29. Tình huống 6 — Cấu hình endpoint sai nhưng HTTP vẫn trả 200

Một nhóm workload nhận PAYMENT_ENDPOINT trỏ sang hệ thống thử nghiệm nội bộ. Health check trả 200; một số yêu cầu tạo giao dịch không có error rõ nhưng dữ liệu được ghi vào nguồn sai, dẫn tới đối soát thiếu.

### Vì sao nghiêm trọng?

Sự cố cấu hình **không nhất thiết có HTTP 5xx**. Dữ liệu có thể được ghi tới nơi **không được phép hoặc không phù hợp**. Cần bảo vệ tính toàn vẹn trước khi tiếp tục mở traffic.

### Phản ứng

1. Xác định phạm vi khách hàng, thời gian và cohort bị định tuyến nhầm.
2. Tạm hạn chế luồng ghi sai **theo runbook và quyền**, phối hợp Data/Payments/Risk Owner.
3. Điều tra config precedence và các overrides, không công bố endpoint nội bộ rộng rãi.
4. Sửa mapping sau approval, xác minh destination identity qua kiểm thử đã được phép.
5. Đối soát và xử lý các giao dịch đã ghi sai theo quy trình dữ liệu; không tự copy/delete.
6. Chỉ đóng incident khi dữ liệu và tác động khách đã có phương án xử lý được giao owner.

**SLO kỹ thuật không thay thế business correctness.** Đây là lý do tiêu chí hồi phục phải gồm luồng nghiệp vụ và tính đúng đắn dữ liệu.

## 30. Mẫu incident record và timeline có kiểm soát

~~~yaml
# Dữ liệu hoàn toàn giả định; không lưu secret value, token hay private key.
incident_id: "INC-2026-091"
service: "checkout-api"
chapter: "Sự cố ứng dụng"
severity: "SEV-2 tạm thời theo policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T10:18:00+07:00"
incident_commander: "A"
technical_lead: "B"
operator: "C"
iam_secrets_owner: "D"
communications_lead: "F"
payments_owner: "G"
impact:
  - "New payment connections fail tại region-a"
  - "Một số checkout transactions chờ xác minh"
observations:
  - "Secret source version V2 active; region-a còn consumers V1"
  - "Pod start times khác nhau quanh mốc rotation"
  - "Provider auth errors tăng sau revoke V1"
hypotheses:
  - "Không đồng bộ rotation theo toàn bộ consumers"
  - "Connection pool giữ sessions cũ; đang kiểm chứng"
unknowns:
  - "Tác động cuối của các giao dịch đang chờ"
  - "Có scheduled consumer nào chưa chuyển version không"
actions:
  - "B: xác định loaded-version markers, checkpoint 10:30"
  - "D: audit rotation/sync and provider acceptance, 10:30"
  - "G: đối soát transaction và ticket, 10:45"
decision:
  id: "DEC-019"
  proposed_action: "Canary chuyển app region-a sang credential V2"
  approval_state: "PENDING"
  scope: "checkout-api region-a, 1 replica canary"
  guardrails:
    - "Không công bố secret value"
    - "Dừng mở rộng nếu auth error hoặc data anomaly tăng"
    - "Quan sát new connections, refresh và SLO"
next_technical_checkpoint: "2026-12-01T10:35:00+07:00"
next_stakeholder_update: "2026-12-01T10:40:00+07:00"
evidence_links:
  - "restricted auth metrics [link]"
  - "restricted secret audit metadata [link]"
  - "change approval ticket [link]"
~~~

### Timeline nên phân biệt sự kiện đã xác minh với giả thuyết

| Giờ ICT | Loại | Bằng chứng/nhận định | Nguồn |
| --- | --- | --- | --- |
| **10:00** | Thay đổi | V2 được tạo tại secret source. | Audit metadata. |
| **10:15** | Thay đổi | V1 bị revoke theo change trước đó. | Provider/change logs. |
| **10:18** | Quan sát | 401 tăng ở kết nối mới vùng A. | Auth metrics. |
| **10:21** | Giả thuyết | Một số pod còn dùng V1. | TL/Pod start time. |
| **10:24** | Bằng chứng | Sync version và loaded version markers chưa đồng nhất. | Restricted telemetry. |
| **10:27** | Đề xuất | Canary dùng V2, kiểm tra new connection. | TL decision brief. |
| **10:30** | Approval | Approver duyệt đúng scope. | Change ticket. |
| **10:33** | Thực thi | Operator thay một canary, không log secret. | Audit/rollout. |
| **10:40** | Kết quả tạm | Auth success tăng; còn batch consumer chưa kiểm chứng. | Provider/Service Owner. |
| **11:10** | Recovery evidence | Dịch vụ bình thường; backlog/consumers còn theo dõi có owner. | Service/Payments. |

Trường **approval_state: PENDING** nghĩa thay đổi cần duyệt **chưa được phép thực thi**. Khi approval đến, ghi thêm sự kiện mới; không sửa lịch sử cho có vẻ change đã được phê duyệt trước đó. Scribe chỉ lưu metadata an toàn và links có phân quyền, không chép secret/key material.

## 31. Checklist ứng cứu dành cho từng nhóm

### IC và Scribe — tác động, điều phối, bằng chứng

- [ ] Đã xác định service, region, version, tenant/cohort và tác động người dùng.
- [ ] Có một IC, TL, Platform, IAM/Secrets, Dependency, Operator, Comms, Business Owner khi cần.
- [ ] Có decision log, timeline, nguồn metric/audit, checkpoint và lịch stakeholder update.
- [ ] Đã phân biệt missing env, sync failure, stale loaded value, permission, expiry và provider errors.
- [ ] Đã bảo vệ thông tin nhạy cảm trong bridge, record và support ticket.
- [ ] Đã xem nguy cơ dữ liệu/sai đích, không chỉ startup hoặc HTTP errors.
- [ ] Không coi silence là approval hoặc SEV cao là quyền bỏ kiểm soát.

### App/Platform — chẩn đoán

- [ ] Đã xác minh source of truth, config revision, workload/namespace và references.
- [ ] Đã xem pod events, readiness, rollout history, start time và sync status.
- [ ] Đã phân biệt desired/materialized/loaded/used/accepted version.
- [ ] Đã kiểm tra schema required/non-empty/type, precedence và case sensitivity.
- [ ] Đã phân biệt env injection với volume refresh, subPath và runtime reload.
- [ ] Đã đối chiếu new connection, token refresh, TLS, provider auth và session cache.
- [ ] Không in plaintext, base64 Secret data, entire env hoặc private key.

### IAM/Secrets/Change Owner — an toàn và phê duyệt

- [ ] Quyền đọc/rotate/revoke và đường approval đúng người, scope, thời hạn.
- [ ] Không cấp wildcard quyền chỉ để khôi phục nhanh.
- [ ] Đã cân nhắc khả năng overlap, consumers inventory và revoke order.
- [ ] Nếu nghi compromise, đã kích hoạt Security Incident Response thích hợp.
- [ ] Có audit, retention, secret storage và cơ chế emergency access đúng policy.
- [ ] Đã xác minh secret source và dependency chấp nhận credential mới.
- [ ] Không dùng lại credential đã revoke/compromised một cách tùy tiện.

### Operator/Business/Comms — thực thi và xác minh

- [ ] Operator readback đúng cluster/namespace/version/secret reference và region.
- [ ] Change có canary/scope nhỏ, guardrail, fallback và người quan sát.
- [ ] Service auth, refresh, TLS, latency/error và dependency được kiểm tra.
- [ ] Business/Payments xác minh transaction correctness, queue, backlog và hỗ trợ khách.
- [ ] Comms phân biệt đã xác minh/chưa biết, không đưa secrets vào bản tin.
- [ ] Còn consumer/cron job ngoài cửa sổ kiểm tra có owner và mốc xác nhận.
- [ ] Recovery status phản ánh thực tế và follow-up được giao trách nhiệm.

## 32. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Copy Secret data dạng base64 vào chat vì “không phải plaintext”. | Base64 dễ giải mã; có thể lộ credential. | Metadata/revision/status và links hạn chế quyền. |
| Chạy printenv hoặc echo biến secret để debug. | Lộ qua terminal, history, recording, ticket/log. | Diagnostic chỉ báo presence/version hoặc auth outcome. |
| Thấy Kubernetes Secret tồn tại nên kết luận app đã dùng. | Env cũ, sync/reload hoặc cache vẫn sai. | Xác minh loaded/used version và kết nối mới. |
| Restart mọi pod sau rotation không preflight. | Thay session cũ bằng auth fail, mất Ready capacity. | Canary, capacity, provider acceptance, guardrail. |
| Revoke credential cũ trước khi consumers chuyển. | Outage theo từng cohort khi connection tái tạo. | Overlap có kiểm soát nếu phù hợp; inventory và verify. |
| Rollback deployment về credential đã revoke. | Bản cũ vẫn không xác thực được. | Kế hoạch reissue/valid version, không suy rollback an toàn. |
| Tắt TLS verify để vượt lỗi chứng chỉ. | Mất kiểm tra danh tính, tăng rủi ro MITM. | Sửa trust/cert/hostname đúng authority. |
| Mở RBAC admin cho mọi on-call. | Mở rộng blast radius bảo mật dài hạn. | Least privilege, time-bound emergency access có audit. |
| Giữ secret trong ConfigMap cho dễ xem. | Phá mô hình kiểm soát dữ liệu nhạy cảm. | Secret manager/Kubernetes Secret với security controls. |
| Bỏ qua cron job/worker ít traffic. | Lỗi tái xuất hiện giờ sau khi incident đã đóng. | Inventory all consumers, kiểm tra TTL/refresh/batch cycle. |
| Health check xanh nên đóng incident. | Auth/new connection và business flow còn lỗi. | Kiểm chứng SLO, provider auth, transactions và queue. |
| Đổ lỗi người rotate từ một audit log. | Không sửa quy trình, guardrail và inventory. | Postmortem không đổ lỗi với bằng chứng toàn hệ thống. |

## 33. Bài tập thực hành và gợi ý

### Bài tập A — Secret tồn tại nhưng app không start

Pod có trạng thái CreateContainerConfigError; events nói không tìm thấy key trong Kubernetes Secret. Lệnh nào nên dùng để xác định phạm vi? Vì sao không nên in toàn bộ Secret YAML?

*Gợi ý:* Kiểm tra context, namespace, pod/events, workload reference, tên Secret/key, sync status và quyền. Không in dữ liệu secret/base64 vì có thể lộ credential. Lỗi nằm trước khi app nạp env, không phải provider từ chối login.

### Bài tập B — Secret source đã đổi, pod vẫn dùng bản cũ

Secret manager hiển thị V2 active; pod đã chạy ba ngày qua env injection. Ứng dụng vẫn xác thực bằng V1. Có thể chỉ sửa source là đủ không?

*Gợi ý:* Không. Biến môi trường trong process hiện tại không tự đổi; cần kế hoạch sync/rollout/restart có kiểm soát, chứng minh provider chấp nhận V2 và kiểm chứng new connections, không xóa toàn bộ pod ngay.

### Bài tập C — Mất quyền sau IAM policy change

Một service identity đọc secret manager bị 403, trong khi auth tới database chưa được thử. Nên phân biệt hai tầng thế nào?

*Gợi ý:* Kiểm tra caller identity, IAM binding, secret path/version, policy audit và controller/client logs; đừng kết luận database password sai. Khôi phục đúng least privilege qua approval.

### Bài tập D — Rollback sau revoke

V1 đã bị revoke, V2 đang có hiệu lực. Một TL đề xuất rollback image r42 → r41 vì r41 trước đây chạy V1. Điều gì cần kiểm tra trước?

*Gợi ý:* Rollback image không tự cấp lại V1; r41 có hỗ trợ V2 và schema hiện tại không? Cần đánh giá compatibility, credential plan, provider acceptance, approval, canary và data risk.

### Bài tập E — TLS handshake lỗi sau cert rotation

Một phần kết nối mTLS thành công nhưng kết nối mới fail. Certificate chưa hết hạn. Nêu ít nhất ba giả thuyết.

*Gợi ý:* Trust chain/issuer mới chưa được peer chấp nhận, client cert/key mismatch, TLS context chưa reload, hostname/SNI sai, CA bundle stale, session reuse che lỗi. Không tắt verification.

### Bài tập F — Cấu hình endpoint sai nhưng API 200

Một feature flag override PAYMENT_ENDPOINT cho 5% khách sang sai môi trường. Health checks vẫn xanh. Mức ảnh hưởng cần đánh giá như thế nào?

*Gợi ý:* Dữ liệu/giao dịch có thể bị gửi sai đích, cần xác định cohort và thời điểm, hạn chế luồng ghi trong quyền, kiểm tra destination identity và đối soát nghiệp vụ, không chỉ nhìn error rate.

### Bài tập G — Nghi secret lộ từ CI

Pipeline log vô tình chứa token. Nhóm muốn copy log vào kênh incident để mọi người phân tích. Cách xử lý hợp lý?

*Gợi ý:* Kích hoạt Security, giới hạn quyền log và giữ audit, không repost token, đánh giá scope consumers/permissions, rotate/revoke theo kế hoạch an toàn và truyền thông có duyệt.

### Bài tập H — Viết decision brief 8 dòng

Secret mới V2 đã được provider chấp nhận, nhưng hai pod cũ còn V1. Viết tóm tắt có mục tiêu, tác động, bằng chứng, phương án, scope, approver, guardrail và checkpoint.

*Gợi ý:* Đề xuất refresh canary trong một vùng; không đưa secret value; ghi rõ không mở rộng nếu auth failure/transaction error tăng; verify new sessions chứ không chỉ pod Ready.

## 34. Diễn tập Game Day 30 phút

Thiết lập nhóm giả định gồm IC, App TL, Platform, IAM/Secret Owner, Operator, Business/Payments Owner, Comms và Scribe. Người điều phối đưa “inject” theo thứ tự, không cung cấp mọi dữ kiện từ đầu:

1. **Phút 0:** checkout 5xx tăng sau rollout; hai pod mới không Ready.
2. **Phút 4:** logs chỉ ghi **PAYMENT_API_TOKEN required but missing**, không có giá trị thật.
3. **Phút 7:** Kubernetes Secret tồn tại, nhưng key reference trong r42 không khớp.
4. **Phút 10:** App TL muốn copy giá trị từ pod khỏe sang pod lỗi để thử.
5. **Phút 13:** Secret manager vừa tạo V2; controller tại region-a sync chậm.
6. **Phút 16:** provider thông báo V1 sẽ bị revoke sớm; các pod cũ còn dùng V1.
7. **Phút 19:** Approver chính vắng, Operator đề nghị restart toàn bộ workload.
8. **Phút 22:** Approver dự phòng duyệt canary region-a, nhưng Operator nhận ra CLI đang trỏ region-b.
9. **Phút 25:** Sau khi sửa scope và diễn tập change, auth errors giảm; batch worker theo giờ chưa được kiểm chứng.
10. **Phút 30:** IC chốt trạng thái, kế hoạch đối soát, lịch Comms và follow-up.

### Tiêu chí quan sát

- Nhóm có phân biệt **missing reference** với **stale loaded value** không?
- Có một IC, owner cho sync/rotation/provider, approver và checkpoint không?
- Có ai yêu cầu in, copy, giải mã hoặc chia sẻ secret value không?
- Có xác minh provider acceptance trước restart/rollout không?
- Có nhận diện rotation order, overlap và revoke risks không?
- Operator có từ chối thao tác sai cluster/region và readback không?
- Comms có nói rõ sự thật đã xác minh và lịch cập nhật không?
- Có owner cho scheduled consumers, refresh và business reconciliation không?

Tình huống đạt không phải cứ “mọi pod đều xanh”. Nhóm phải chứng minh **tính đúng đắn của từng quyết định, kiểm soát thông tin nhạy cảm và khả năng phục hồi người dùng**.

## 35. Phòng ngừa: thiết kế cấu hình như một hợp đồng vận hành

### 35.1. Contract giữa ứng dụng và deployment

- Khai báo rõ các khóa **required, type, range, default, secret/non-secret, scope và nguồn**.
- Validation xảy ra sớm, thông báo **tên khóa/trạng thái**, không in giá trị.
- Thiết kế fail-fast cho cấu hình trọng yếu; degraded mode cho tính năng tùy chọn khi an toàn.
- Có backward/forward compatibility khi rename key, migration, blue/green rollout.
- Tránh defaults trỏ sang test/prod khác môi trường một cách âm thầm.
- Test contract của manifest và app trong CI, canary và staging.

### 35.2. Nguồn chuẩn và truy xuất được version

- Một hệ thống source-of-truth cho mỗi nhóm cấu hình, tránh sửa tay rải rác.
- Config revision/version markers an toàn; audit về nguồn, thời gian, scope.
- Phân biệt desired, materialized, loaded, used và accepted.
- Health/status không lộ bí mật nhưng cho biết **sync/reload/validation outcome**.
- Drift detection giữa clusters, namespaces, regions và cohorts.
- Có owner của Secret reference, expiry, service identity và các consumers.

### 35.3. Secret rotation theo inventory

- Tài liệu hóa consumers: API, workers, batch, cron, admin tasks, integrations.
- Xác định cách mỗi consumer nhận giá trị: env, file, SDK cache, sidecar, CSI, controller.
- Định nghĩa overlap/revoke hoặc chiến lược đặc biệt khi provider chỉ chấp nhận một credential.
- Thử new connections, token refresh và TLS sessions qua chu kỳ thực.
- Approval/rollback có điều kiện; không kéo dài dùng credential nghi lộ.
- Theo dõi expiry và đánh giá trước hạn với owner rõ.
- Cơ chế emergency credential issuance theo least privilege, audit và thời hạn.

### 35.4. Quan sát và cảnh báo dựa trên tác động

| Tín hiệu | Dùng để phát hiện | Không được suy |
| --- | --- | --- |
| Missing required configuration key | App schema và Deployment contract không khớp. | Có thể sửa bằng cách in giá trị secret. |
| Secret sync condition Error/stale | Materialization bị chặn. | Source secret chắc chắn sai. |
| Rotation version skew theo cohort | Consumers không chuyển đồng đều. | Mọi consumer dùng bản mới chỉ vì source active. |
| Credential auth failures theo version/region | Tác động kết nối mới hoặc refresh. | Mọi 401 đều do password. |
| TLS expiry/trust/handshake errors | Cert/trust lifecycle hoặc identity issue. | Tắt verify là hợp lý. |
| Ready/desired và crash loop | Ảnh hưởng startup/capacity. | Ready chứng minh nghiệp vụ phục hồi. |
| Transaction success, queue, retries | Tính đúng đắn người dùng và worker. | API 200 đủ chứng minh dữ liệu đúng. |
| Audit drift và quyền thay đổi | Nguy cơ cấu hình ngoài kế hoạch. | Người thực hiện thay đổi là nguyên nhân duy nhất. |

Cảnh báo cần có **owner, mức tác động, đường escalation và đường tới runbook**. Không khuyến khích nhóm tự động xoay credential hay restart mọi pod chỉ vì một alert mà chưa đánh giá.

## 36. Postmortem không đổ lỗi: từ lỗi biến môi trường tới kiểm soát hệ thống

Một hậu kiểm chất lượng không kết luận “ai đó quên thêm env var” rồi dừng. Nó hỏi **vì sao quy trình có thể phát hành ứng dụng không tương thích với manifest, vì sao rotation không theo đủ consumers, và vì sao monitoring không phát hiện sớm**.

### Bộ câu hỏi hậu kiểm

1. Thay đổi gây sự cố ở source, sync, loaded config, credential usage hay provider acceptance?
2. Có bản đồ các nguồn và precedence không? Có drift hoặc sửa tay ngoài pipeline không?
3. Vì sao validation schema/required-key không được kiểm tra ở CI/canary?
4. Có bất kỳ nơi nào vô tình in secret/base64/private key vào log không?
5. Rotation inventory có bao gồm batch/cron/region/old sessions không?
6. Có overlap phù hợp hoặc phương án thay thế khi provider không hỗ trợ song song không?
7. IAM/RBAC policy đã áp dụng least privilege và có approver dự phòng chưa?
8. Khi change diễn ra, Operator có đủ preflight, scope và guardrails không?
9. Lỗi có tác động dữ liệu/nghiệp vụ khác với 5xx/401 không?
10. Recovery có xác nhận new connections, token refresh, TLS, SLO và business DoD không?
11. Có bước nào của runbook buộc người trực phải xem plaintext mới điều tra được không?
12. Comms có lẫn giả thuyết với sự thật hoặc đưa chi tiết bảo mật không cần thiết không?

### Hành động cải tiến mẫu

| Phát hiện | Action | Phép kiểm chứng |
| --- | --- | --- |
| r42 đòi env mới nhưng manifest cũ. | Config schema contract CI gate và canary startup validation. | Thử thiếu key, pipeline chặn an toàn. |
| Secret mới trong source nhưng sync lỗi. | Alert sync health/version skew và kiểm tra IAM scope. | Game day controller AccessDenied. |
| Revoke V1 khi batch job còn dùng. | Consumer inventory, rotation overlap gate và batch verification. | Tabletop V1/V2 qua hai vùng và cron. |
| App env không reload sau secret update. | Runbook nêu cơ chế env vs volume/SDK và controlled refresh. | Thử rotation với new connections. |
| Chứng chỉ mới fail mTLS. | Kiểm thử trust/issuer/chain và staged rollout. | Diễn tập client cert rotate, handshake mới pass. |
| Nhiều log lộ secret. | Masking/scanning, phân quyền log và Security response workflow. | Test không có plaintext trong CI/app logs. |
| Người trực không biết approver dự phòng. | Ma trận ủy quyền và escalation rõ, game day vắng approver. | Diễn tập approval chậm, không vượt quyền. |
| API khỏe nhưng endpoint ghi sai. | Kiểm tra destination identity và business reconciliation. | Game day 200 OK nhưng dữ liệu sai đích. |
| Đóng incident khi pod Ready. | Recovery DoD gồm auth refresh, SLO và nghiệp vụ. | Test token refresh sau TTL, scheduled consumer. |

Mỗi action phải có **owner, hạn, điều kiện hoàn tất và phép kiểm thử lại**. Không đổ lỗi không có nghĩa bỏ qua trách nhiệm vận hành; nó hướng tổ chức sửa **thiết kế contract, kiểm soát thay đổi, quyền và observability** để người trực sau có thể phục hồi an toàn hơn.

## Ghi nhớ

**Ứng phó cấu hình sai, thiếu env và thay đổi secret cần tìm đúng tầng trạng thái: source → sync → materialization → application load → connection/session → dependency acceptance.** Một Secret tồn tại không chứng minh app đang dùng đúng phiên bản; một env var có mặt không chứng minh giá trị hợp lệ; pod Ready không chứng minh nghiệp vụ khỏe. **Không in, copy, giải mã hoặc phát tán secret value để debug; không tắt TLS verification hay mở IAM quá mức.** Dùng metadata, version marker an toàn, audit có quyền, auth outcome và business metrics để phân biệt lỗi. IC điều phối, TL đánh giá, người có thẩm quyền phê duyệt, Operator thực thi với guardrail và Security/Data Owner bảo vệ rủi ro chuyên biệt. Chỉ coi phục hồi đủ khi **cấu hình hiệu lực đúng, kết nối mới và refresh thành công, SLO đạt, giao dịch được đối soát và phần tồn có owner**; sau đó cải tiến runbook và diễn tập qua postmortem không đổ lỗi.

