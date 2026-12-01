# Phân biệt thay đổi artifact với thay đổi cấu hình khi triển khai

> **Chương: Cấu hình và bí mật.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này phân biệt **thay đổi artifact (mã/image/package)** với **thay đổi cấu hình runtime và secret**, giải thích cách quản lý version, đưa cấu hình vào workload, rollout và rollback an toàn.

## 1. Artifact và configuration là hai đầu vào khác nhau của một lần chạy

Một ứng dụng production thường được tạo từ nhiều thành phần:

- **Artifact:** binary, package, container image, static assets hoặc chart được build và phát hành.
- **Configuration:** các giá trị quyết định ứng dụng hoạt động như thế nào trong một môi trường, ví dụ endpoint, timeout, feature setting, giới hạn concurrency và tên queue.
- **Secret:** thông tin xác thực hoặc dữ liệu nhạy cảm cần bảo vệ, ví dụ password, API token, private key, certificate và database credential.

Artifact trả lời câu hỏi “chạy phần mềm nào?”. Configuration trả lời “phần mềm đó hoạt động với tham số nào?”. Secret trả lời “phần mềm được phép xác thực và truy cập bằng thông tin bảo mật nào?”.

Ví dụ cùng một image \`orders-api\` có thể chạy ở staging và production:

| Thành phần | Staging | Production |
| --- | --- | --- |
| Image | \`orders-api@sha256:abc...\` | Cùng image digest |
| Database endpoint | \`orders-staging.internal\` | \`orders-prod.internal\` |
| Log level | \`debug\` | \`info\` |
| Payment mode | Sandbox | Live |
| DB credential | Credential staging | Credential production |
| Replica count | 1 | 6 |

Build một image riêng cho mỗi môi trường chỉ để thay endpoint hoặc log level sẽ làm giảm tính tái lập. Một mô hình phổ biến là build artifact bất biến một lần, sau đó cung cấp configuration và secret riêng cho môi trường khi deploy.

## 2. Phân biệt build-time configuration và runtime configuration

Không phải mọi giá trị cấu hình đều có thể thay đổi sau khi build.

### 2.1. Build-time configuration

Build-time configuration được đưa vào artifact trong quá trình compile hoặc bundle:

- Feature được loại bỏ bằng compiler flag.
- URL/API endpoint được bake vào static frontend bundle.
- Phiên bản dependency hoặc schema code generation.
- Giá trị tối ưu hóa, target architecture hoặc build profile.

Thay đổi các giá trị này thường cần build artifact mới. Nếu frontend bundle chứa endpoint production, không thể chỉ đổi ConfigMap ở backend rồi kỳ vọng bundle tự đổi theo.

### 2.2. Runtime configuration

Runtime configuration được cung cấp khi process khởi động hoặc trong lúc process chạy:

- Database/Redis/broker endpoint.
- Timeout, retry, concurrency và batch size.
- Log level và sampling rate.
- Feature flag hoặc giới hạn nghiệp vụ.
- Region, tenant policy hoặc integration mode.

Runtime config có thể được cung cấp qua environment variable, file mount, configuration service hoặc feature flag service. Việc thay đổi có cần restart hay không phụ thuộc cách ứng dụng đọc và reload giá trị.

### 2.3. Bảng phân biệt

| Đặc điểm | Artifact change | Runtime config change |
| --- | --- | --- |
| Nội dung | Code, binary, dependency, asset | Tham số vận hành và policy |
| Tạo ra bằng | Build/package pipeline | Config management/deployment pipeline |
| Nhận dạng | Version, tag bất biến, digest | Config revision/version/checksum |
| Thay đổi thường cần | Build và deploy artifact mới | Cập nhật config, reload hoặc restart |
| Kiểm thử | Unit, integration, compatibility, security | Schema validation, policy validation, runtime smoke test |
| Rollback | Chạy artifact revision trước | Khôi phục config revision trước |
| Rủi ro | Code behavior, dependency, schema/API | Giá trị sai, thiếu key, sai môi trường, secret hết hạn |

Một release thực tế có thể thay cả artifact và config. Cần ghi lại cả hai revision để biết chính xác tổ hợp nào đang chạy.

## 3. Artifact bất biến và khả năng tái lập

Artifact nên được xem là một đầu ra bất biến của build:

- Build từ source commit đã xác định.
- Gắn version và build metadata.
- Lưu checksum/digest.
- Scan dependency và image.
- Ký artifact nếu pipeline hỗ trợ.
- Promote cùng artifact qua staging và production.
- Không sửa nội dung image sau khi đã promote.

Ví dụ Kubernetes Deployment dùng digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest xác định nội dung image cụ thể. Tag như \`latest\` có thể trỏ tới nội dung khác ở thời điểm sau, vì vậy không nên dùng tag mutable làm bằng chứng duy nhất về artifact đang chạy.

### 3.1. Release identity gồm artifact và config

Để tái dựng một lần phát hành, cần lưu tối thiểu:

- Source commit/build ID.
- Artifact version và image digest.
- Helm chart/manifests revision.
- Config revision/checksum.
- Secret reference/version hoặc rotation generation, không ghi secret value.
- Feature flag state/targeting revision.
- Database schema version và migration ID.
- Environment, region và deployment timestamp.

Ví dụ release record:

~~~yaml
release:
  service: orders-api
  artifact:
    version: "3.2.0"
    imageDigest: "sha256:0123456789abcdef..."
    sourceCommit: "7f3a91c"
  configuration:
    revision: "orders-prod-config-42"
    checksum: "sha256:89abcdef..."
  secrets:
    databaseCredentialRef: "orders-db/versions/18"
    paymentCredentialRef: "payments/versions/7"
  schema:
    minimum: 18
    current: 19
~~~

Đây là ví dụ metadata. Release record không được chứa password, token hoặc private key; chỉ lưu reference/version đủ để truy vết quyền truy cập và rotation.

## 4. Những loại cấu hình thường gặp

| Nhóm | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Environment | Region, environment name, tenant scope | Config theo môi trường, kiểm tra giá trị hợp lệ |
| Endpoint | Database, cache, broker, downstream URL | Allowlist, TLS, network policy |
| Timeout/retry | Request timeout, retry count, backoff | Có giới hạn và tổng deadline |
| Capacity | Worker concurrency, pool size, batch size | Tính theo resource/downstream capacity |
| Feature/policy | Feature flag, rate limit, business rule | Version, owner, rollout và audit |
| Observability | Log level, sampling, metric toggle | Kiểm soát chi phí và tránh lộ dữ liệu |
| Secret | Password, API key, signing key, certificate | Secret manager, rotation, least privilege |
| Trust material | CA bundle, public certificate | Versioning, expiry monitoring, trust chain |

Không phải giá trị nào cũng nên để trong một file config duy nhất. Tách nhóm theo độ nhạy, quyền sở hữu, tốc độ thay đổi và blast radius.

## 5. Configuration source và thứ tự ưu tiên

Ứng dụng có thể nhận config từ nhiều nguồn:

- Giá trị mặc định trong code.
- File cấu hình đóng gói cùng artifact.
- Config file được mount.
- Environment variables.
- Command-line arguments.
- Configuration service/feature flag service.
- Secret manager cho giá trị nhạy cảm.

Thứ tự ưu tiên phải được quy định rõ. Nếu hai nguồn cùng khai báo một key, ứng dụng cần có quy tắc xác định nguồn thắng và log ra nguồn/revision mà không log giá trị secret.

Ví dụ:

~~~text
Code defaults
    |
    v
Environment config file
    |
    v
Mounted runtime config
    |
    v
Environment variables / explicit overrides
    |
    v
Validated effective configuration
~~~

Đây chỉ là một thứ tự ví dụ; framework có thể dùng precedence khác. Tài liệu triển khai cần nêu chính xác thứ tự thực tế, cách xử lý key trùng, giá trị rỗng và biến không được khai báo.

### 5.1. Fail fast khi config không hợp lệ

Ứng dụng nên kiểm tra cấu hình ngay khi khởi động:

- Key bắt buộc có mặt.
- Kiểu dữ liệu đúng.
- URL có scheme/host hợp lệ.
- Timeout/concurrency nằm trong giới hạn.
- Các giá trị liên quan không mâu thuẫn.
- Environment không dùng nhầm endpoint hoặc credential.
- Feature dependency được bật theo thứ tự hợp lệ.

Không tự động thay một giá trị quan trọng bằng default nguy hiểm. Ví dụ thiếu payment mode mà mặc định sang live có thể gây giao dịch thật ngoài ý muốn. Với config bắt buộc, nên từ chối startup và báo lỗi rõ mà không tiết lộ secret.

### 5.2. Ví dụ schema validation

~~~typescript
type RuntimeConfig = {
  environment: "staging" | "production";
  databaseUrl: string;
  requestTimeoutMs: number;
  workerConcurrency: number;
  paymentMode: "sandbox" | "live";
};

function validateConfig(config: RuntimeConfig) {
  if (!config.databaseUrl.startsWith("postgres://")) {
    throw new Error("DATABASE_URL must use the approved PostgreSQL scheme");
  }
  if (config.requestTimeoutMs < 100 || config.requestTimeoutMs > 30_000) {
    throw new Error("REQUEST_TIMEOUT_MS is outside the allowed range");
  }
  if (config.workerConcurrency < 1 || config.workerConcurrency > 64) {
    throw new Error("WORKER_CONCURRENCY is outside the allowed range");
  }
  if (config.environment === "production" && config.paymentMode !== "live") {
    throw new Error("Production payment mode does not match policy");
  }
}
~~~

Đây là pseudocode minh họa. Kiểm tra production payment mode chỉ phù hợp với hệ thống có chính sách như ví dụ; một môi trường production có thể chủ động chạy read-only hoặc sandbox trong một workflow riêng. Không in toàn bộ config object khi validation thất bại vì có thể làm lộ credential.

## 6. Configuration trong Kubernetes

Kubernetes có các cơ chế phổ biến để truyền config vào Pod:

- ConfigMap cho cấu hình không bí mật.
- Secret cho dữ liệu nhạy cảm ở cấp Kubernetes API.
- Environment variables.
- Volume mount.
- External Secrets Operator hoặc CSI driver kết nối secret manager bên ngoài.

ConfigMap và Secret chỉ là cơ chế phân phối dữ liệu tới workload. Chúng không tự xác thực semantics của ứng dụng, không tự bảo đảm rotation an toàn và không thay thế quy trình quản lý quyền.

### 6.1. ConfigMap và environment variables

Ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v42
  namespace: production
data:
  LOG_LEVEL: "info"
  REQUEST_TIMEOUT_MS: "2500"
  WORKER_CONCURRENCY: "8"
  PAYMENT_MODE: "live"
~~~

Deployment:

~~~yaml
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
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          envFrom:
            - configMapRef:
                name: orders-api-config-v42
~~~

Environment variables được đưa vào process khi container khởi chạy. Nếu ConfigMap thay đổi sau đó, environment variables trong process đang chạy không tự thay đổi. Cần tạo Pod mới/restart rollout để process nhận giá trị mới.

### 6.2. Mount ConfigMap dưới dạng file

~~~yaml
volumes:
  - name: app-config
    configMap:
      name: orders-api-config-v42
containers:
  - name: api
    volumeMounts:
      - name: app-config
        mountPath: /etc/orders
        readOnly: true
~~~

Kubernetes cập nhật projected ConfigMap volume theo cơ chế eventual propagation. Ứng dụng chỉ dùng config mới nếu nó đọc lại file hoặc có cơ chế reload. Mount bằng subPath không nhận cập nhật tự động theo cách volume projection thông thường; cần kiểm tra hành vi của cấu hình cụ thể.

Ngay cả khi file đã được cập nhật, ứng dụng có thể vẫn giữ config cũ trong memory. Cần có signal/reload endpoint hoặc restart Pod theo thiết kế.

### 6.3. Immutable ConfigMap và versioned name

Một cách giảm config drift là tạo ConfigMap mới cho mỗi revision thay vì sửa tại chỗ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v43
  namespace: production
immutable: true
data:
  LOG_LEVEL: "warn"
  REQUEST_TIMEOUT_MS: "3000"
  WORKER_CONCURRENCY: "6"
  PAYMENT_MODE: "live"
~~~

Deployment đổi tham chiếu từ \`orders-api-config-v42\` sang \`orders-api-config-v43\`, tạo một Pod template revision mới. Có thể giữ revision trước trong thời gian rollback và xóa sau khi hết retention. Immutable/versioned config giúp biết chính xác Pod nào dùng revision nào.

## 7. Secret khác ConfigMap như thế nào?

Secret chứa dữ liệu cần bảo vệ:

- Database username/password.
- API token và webhook signing secret.
- Private key và certificate.
- OAuth client secret.
- Credential truy cập broker hoặc object storage.

Không đưa secret vào:

- Source code hoặc Git repository.
- Dockerfile build argument hoặc image layer.
- Container image.
- ConfigMap.
- Log, trace, metric label hoặc error message.
- CI output/artifact không được bảo vệ.

Kubernetes Secret mặc định là đối tượng API được mã hóa base64 khi biểu diễn trong manifest, nhưng base64 không phải encryption. Cần bật encryption at rest cho etcd, RBAC least privilege, bảo vệ backup và kiểm soát ai có thể đọc Secret.

### 7.1. Dùng Secret qua environment hoặc volume

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db-credentials-v18
  namespace: production
type: Opaque
stringData:
  username: orders_app
  password: REPLACE_WITH_SECRET_MANAGER_INJECTION
~~~

Ví dụ manifest chỉ minh họa cấu trúc. Không commit password thật vào Git. Production nên đồng bộ từ secret manager hoặc inject qua pipeline/CSI/External Secrets với quyền tối thiểu.

Deployment tham chiếu key:

~~~yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-api-db-credentials-v18
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-api-db-credentials-v18
        key: password
~~~

Giống ConfigMap environment variables, secret được đưa vào process lúc container start. Thay Secret object không tự thay giá trị environment variable của process đang chạy; cần restart/reload theo thiết kế. Tránh để secret xuất hiện trong diagnostic dump hoặc crash report.

### 7.2. External secret manager

Một secret manager chuyên dụng có thể cung cấp:

- Centralized access policy và audit.
- Secret versioning.
- Rotation và expiry.
- Dynamic credential có thời hạn.
- KMS-backed encryption.
- Integration với workload identity.

Ví dụ nguồn có thể là cloud secret manager hoặc Vault. Pod nên dùng workload identity/service account được cấp đúng quyền, không nhúng credential dài hạn của secret manager vào image.

## 8. Rotation secret không giống đổi config thông thường

Thay password/token có thể làm gián đoạn kết nối nếu credential cũ bị thu hồi trước khi tất cả instance chuyển sang credential mới.

Một quy trình rotation an toàn thường có các bước:

1. Tạo credential mới trong hệ thống đích, tạm thời cho phép cả credential cũ và mới.
2. Cấp secret version mới cho workload.
3. Reload hoặc rollout Pod để process dùng credential mới.
4. Xác minh connection mới, request thành công và không còn instance dùng credential cũ.
5. Thu hồi credential cũ.
6. Theo dõi lỗi authentication và đóng rotation record.

Với database, có thể cần hai user/credential riêng hoặc cơ chế password overlap. Với certificate, phải kiểm tra trust chain, SAN, expiry và client reload. Không thu hồi credential cũ ngay khi secret store đã cập nhật nếu process vẫn đang giữ connection pool được xác thực bằng credential cũ.

### 8.1. Secret rotation và connection pool

Ứng dụng có thể đọc password mới nhưng connection pool hiện tại vẫn giữ kết nối đã mở bằng credential cũ. Cần biết:

- Connection mới được tạo bằng credential nào?
- Pool có thể recycle connection không?
- Credential cũ còn hiệu lực bao lâu?
- Có thể drain pool mà không làm mất request không?
- Có cần rollout từng Pod để giữ capacity?

## 9. Configuration drift và quản lý desired state

Configuration drift xảy ra khi cấu hình thực tế khác với cấu hình được phê duyệt hoặc lưu trong source of truth:

- Người vận hành sửa ConfigMap trực tiếp trong production.
- Console cloud thay đổi timeout nhưng IaC không cập nhật.
- Một Pod nhận secret version mới, Pod khác vẫn dùng version cũ.
- Feature flag thay đổi nhưng không ghi release record.
- Helm values và manifest đang chạy không còn đồng bộ.

Drift gây khó tái lập, audit và rollback. Cách giảm:

- Quản lý desired config bằng GitOps/IaC hoặc config registry có version.
- Dùng immutable/versioned ConfigMap/Secret reference khi phù hợp.
- Gắn revision/checksum vào Pod template.
- Theo dõi effective config version theo Pod.
- Hạn chế quyền sửa trực tiếp production.
- Có quy trình emergency change và reconcile về source of truth.

### 9.1. Config checksum trigger rollout

Một cách phổ biến là thêm checksum của config vào Pod template annotation. Khi nội dung config thay đổi, checksum thay đổi và tạo Pod template revision mới:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256:89abcdef0123456789abcdef0123456789abcdef0123456789abcdef01234567"
~~~

Annotation chỉ là metadata; pipeline/Helm/Kustomize phải tính và cập nhật checksum chính xác. Không đặt secret value vào annotation. Với secret, dùng secret version/reference hoặc checksum an toàn không tiết lộ nội dung; tránh hash trực tiếp secret có entropy thấp vì có thể hỗ trợ đoán giá trị.

## 10. Thay đổi artifact và config theo các chiến lược triển khai

Artifact và config có thể rollout cùng lúc hoặc tách riêng. Cách chọn ảnh hưởng tới việc xác định nguyên nhân và rollback.

| Chiến lược | Artifact rollout | Config rollout | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Recreate | Dừng Pod cũ, chạy image mới | Cấu hình mới được nạp khi process mới start | Downtime; config sai có thể khiến toàn bộ instance không Ready |
| Rolling Update | Thay Pod từng bước | Pod mới có thể dùng config revision mới trong lúc Pod cũ vẫn dùng revision trước | Mixed config/version; hai nhóm có thể ghi dữ liệu khác semantics |
| Blue-Green | Hai pool image cùng tồn tại | Có thể mỗi pool có config revision riêng hoặc cùng dùng một config | Green có thể ghi state mà Blue không hiểu khi rollback |
| Canary | Một cohort chạy artifact mới | Có thể bật config/flag mới cho cùng cohort | Khó xác định lỗi do code hay config nếu đổi cả hai mà không gắn revision |

### 10.1. Thay config có cần rollout không?

Tùy cách ứng dụng đọc config:

- Environment variable: thường cần tạo process/container mới.
- Mounted config file: file có thể được cập nhật; ứng dụng cần đọc lại/reload.
- Config service/feature flag: có thể cập nhật động nếu client hỗ trợ.
- Secret: có thể cần reload credential và recycle connection.
- Build-time config: cần build artifact mới.

Không giả định “đã sửa ConfigMap” nghĩa là mọi Pod đang chạy đã dùng config mới. Phải xác minh effective config version trên từng instance.

### 10.2. Tách thay đổi code và config để điều tra

Nếu thay image và 20 config key cùng lúc, khi metric xấu đi sẽ khó biết nguyên nhân. Khi rủi ro cho phép, nên:

1. Chuẩn hóa config và xác minh baseline.
2. Triển khai artifact mới với config tương thích/giữ nguyên.
3. Đánh giá release health.
4. Thay đổi config theo revision riêng hoặc từng nhóm nhỏ.
5. Theo dõi và lưu mối liên hệ giữa config revision với outcome.

Với một thay đổi cần code và config cùng tồn tại, hãy phát hành theo thứ tự có compatibility window, không tách một cách máy móc.

## 11. Config compatibility giữa phiên bản cũ và mới

Trong Rolling Update hoặc Blue-Green, hai phiên bản có thể cùng đọc config. Vì vậy config cũng là một hợp đồng có version.

Ví dụ:

- v3.1 đọc key \`PAYMENT_TIMEOUT_MS\`.
- v3.2 đọc \`PAYMENT_REQUEST_TIMEOUT_MS\`.
- Nếu config mới xóa key cũ ngay, Pod v3.1 còn chạy có thể fail startup.

Quy trình tương thích:

1. Thêm key mới, giữ key cũ.
2. Deploy code có thể đọc cả hai, ưu tiên key mới nếu có.
3. Cập nhật config để cung cấp key mới.
4. Xác minh mọi Pod/worker đã dùng code mới.
5. Chờ rollback window kết thúc.
6. Xóa key cũ trong revision config riêng.

### 11.1. Deprecation cho config key

Mỗi key quan trọng nên có:

- Owner và mô tả.
- Kiểu dữ liệu, range và default.
- Môi trường/region được phép dùng.
- Phiên bản bắt đầu hỗ trợ.
- Phiên bản deprecated và ngày loại bỏ dự kiến.
- Metric/log cho biết còn instance nào đọc key cũ.
- Hướng dẫn migration.

Không log secret value khi theo dõi config usage. Có thể log tên key, source và revision.

## 12. Feature flag không đồng nghĩa configuration thông thường

Feature flag điều khiển việc bật/tắt một hành vi hoặc giới hạn cohort. Nó có thể thay đổi mà không deploy artifact, nhưng vẫn có thể tạo thay đổi nghiệp vụ và dữ liệu.

Phân biệt:

- **Operational flag:** kill switch, tắt một dependency path hoặc giới hạn tải.
- **Release flag:** bật tính năng mới theo cohort.
- **Experiment flag:** phân chia variant để đo tác động.
- **Permission flag:** quyết định user/tenant có được sử dụng chức năng.

Feature flag cần owner, default an toàn, expiry/cleanup, audit và targeting rõ. Flag không thay thế authorization; quyền truy cập phải được kiểm tra phía server.

### 12.1. Flag có thể tạo state không tương thích

Nếu flag mới khiến ứng dụng ghi schema v2, tắt flag không tự chuyển dữ liệu v2 về v1. Trước khi dùng flag như rollback mechanism, xác minh:

- Hành vi mới có side effect không?
- Có thể tắt flag khi request đang chạy không?
- Dữ liệu đã ghi có đọc được khi flag tắt không?
- Có cần data repair/forward-fix không?
- Các phiên bản cũ có hiểu state hiện tại không?

## 13. Rollback artifact và rollback configuration

Artifact và config cần được rollback độc lập nhưng phải kiểm tra tương thích theo cặp.

| Tình huống | Hành động |
| --- | --- |
| Image lỗi, config hiện tại tương thích với image cũ | Đưa image về digest trước |
| Config timeout sai, image không lỗi | Khôi phục config revision trước hoặc chỉnh giá trị đã xác minh |
| Secret mới không xác thực được | Chuyển sang credential hợp lệ theo rotation plan; kiểm tra connection pool |
| Image mới yêu cầu config key mới | Khôi phục cả image/config theo một cặp tương thích |
| Config mới đã tạo dữ liệu hoặc side effect | Đánh giá state/data trước khi rollback config |
| Feature flag gây lỗi nhưng không thay schema | Tắt flag nếu kill switch đã được kiểm chứng |

Không khôi phục config cũ một cách máy móc nếu code mới đã phụ thuộc vào key mới hoặc dữ liệu đã được ghi theo semantics mới. Một release cần lưu cặp artifact/config đã biết là hoạt động tốt, cùng secret reference version và schema compatibility.

### 13.1. Release manifest có thể tái dựng

~~~yaml
service: orders-api
environment: production
artifact:
  image: registry.example.com/team/orders-api
  digest: sha256:0123456789abcdef...
configuration:
  configMap: orders-api-config-v42
  revision: "42"
secrets:
  database: orders-db/versions/18
  payment: payments/versions/7
featureFlags:
  checkoutV2: "10-percent-cohort"
compatibility:
  databaseSchema: "18-19"
rollbackTarget:
  artifactDigest: sha256:fedcba9876543210...
  configRevision: "41"
~~~

Ví dụ chỉ lưu reference và trạng thái flag đã được phê duyệt, không chứa secret. Rollback target phải được kiểm tra với schema/state hiện tại trước khi sử dụng.

## 14. Bảo mật và least privilege

Quản lý config và secret cần phân quyền theo workload:

- Service chỉ đọc secret nó cần.
- Không dùng chung một credential production cho mọi service.
- Tách quyền đọc Secret khỏi quyền sửa Deployment/Pod nếu có thể.
- Hạn chế quyền exec vào container vì process environment có thể chứa secret.
- Không đưa secret vào command line hoặc log.
- Dùng workload identity thay cho long-lived cloud key khi hỗ trợ.
- Mã hóa in transit và at rest.
- Audit read/write/rotation.
- Có quy trình revoke khi credential bị lộ.
- Giới hạn secret tồn tại trong process memory và crash dump theo khả năng runtime.

Config không bí mật vẫn có thể nhạy cảm. Internal hostname, tenant routing, security policy hoặc feature targeting có thể tiết lộ cấu trúc hệ thống; kiểm soát quyền truy cập theo phân loại dữ liệu.

## 15. Quan sát config và secret trong production

Dashboard/release record nên theo dõi:

- Artifact version/digest theo Pod.
- Config revision/checksum theo Pod.
- Secret reference/version hoặc rotation generation.
- Startup validation failure theo key name.
- Config reload success/failure.
- Credential authentication error và expiry.
- Feature flag revision/cohort.
- Pod restart và readiness sau config rollout.
- Drift giữa desired state và actual state.

Không đưa secret value vào metric, log hoặc annotation. Có thể ghi metadata không nhạy cảm như secret version ID, expiry timestamp hoặc rotation generation.

### 15.1. Phân biệt lỗi artifact và lỗi config

Khi release lỗi, đối chiếu:

1. Pod lỗi có cùng image digest không?
2. Pod lỗi có cùng config revision không?
3. Lỗi có bắt đầu sau khi secret rotation không?
4. Có region/tenant nào dùng config khác không?
5. Lỗi có xuất hiện ở image cũ với config mới không?
6. Lỗi có xuất hiện ở image mới với config cũ không?

Nếu an toàn, có thể dùng staging/canary matrix để kiểm tra hai chiều. Không thử ghép tổ hợp không tương thích trực tiếp trên production.

## 16. Bài thực hành: tách image release và config change

### Bối cảnh

Một dịch vụ \`orders-api\` đang chạy image v3.1 với ConfigMap revision 41. Nhóm chuẩn bị:

- Nâng image lên v3.2.
- Đổi database endpoint sang read replica mới.
- Tăng request timeout từ 2 giây lên 3 giây.
- Rotate database password.
- Bật feature flag checkout v2 cho 10% user.

Sau khi triển khai, một số Pod không kết nối database và checkout completion giảm.

### Nhiệm vụ

1. Phân loại thay đổi nào thuộc artifact, config, secret và feature flag.
2. Thiết kế release record để truy vết image/config/secret/flag revision.
3. Đề xuất thứ tự rollout giảm khó khăn khi tìm nguyên nhân.
4. Xác định cách kiểm tra Pod đang dùng credential mới hay cũ.
5. Quyết định khi nào rollback image, config, secret hoặc tắt flag.
6. Nêu các điều kiện phải kiểm tra trước khi đưa về image v3.1.

### Gợi ý lời giải

Image v3.2 là artifact change; database endpoint và timeout là runtime config; password là secret rotation; checkout v2 là feature flag. Nên lưu từng revision riêng và kiểm tra tương thích. Nếu cần thay đổi đồng thời, chia thành các bước có thể quan sát: xác minh endpoint read replica và quyền truy cập; thực hiện credential overlap/rotation; triển khai code tương thích; sau đó bật flag theo cohort. Thứ tự cụ thể phụ thuộc v3.2 có bắt buộc endpoint mới hoặc credential format mới hay không.

Đối chiếu image digest, config revision và secret version theo từng Pod. Không in password để xác định credential; dùng secret reference/version và kết quả xác thực. Nếu image v3.2 lỗi nhưng config/secret mới tương thích v3.1, có thể rollback image. Nếu config endpoint sai, khôi phục config revision sau khi xác minh database role. Nếu credential mới không hoạt động, dùng rotation procedure để khôi phục credential hợp lệ, bảo đảm connection pool được làm mới. Nếu checkout v2 gây lỗi nhưng không có side effect không tương thích, tắt flag và reconcile giao dịch đã phát sinh.

Trước khi đưa v3.1 trở lại, xác minh nó đọc được schema/data hiện tại, hiểu config revision được chọn và có thể xác thực bằng credential đang active. Không thu hồi credential cũ trước khi tất cả Pod đã chuyển và xác minh thành công.

## 17. Checklist trước khi phát hành artifact/config/secret

### Artifact

- [ ] Artifact được build từ source commit xác định.
- [ ] Image/package có version và digest bất biến.
- [ ] Artifact đã được scan/test và promote nhất quán qua môi trường.
- [ ] Release record lưu source commit, image digest và chart revision.

### Configuration

- [ ] Phân biệt build-time và runtime config.
- [ ] Có schema/type/range/default và validation.
- [ ] Thứ tự ưu tiên config source được tài liệu hóa.
- [ ] Config revision/checksum được gắn với Pod/release.
- [ ] Biết config change cần reload hay restart.
- [ ] Không có config drift chưa được giải thích.
- [ ] Phiên bản cũ/mới đọc được config trong compatibility window.

### Secret

- [ ] Không có secret trong Git, image, ConfigMap, log hoặc CI output.
- [ ] Secret được cấp từ nguồn được quản lý và có least privilege.
- [ ] Encryption at rest/in transit và RBAC đã cấu hình.
- [ ] Rotation có overlap, xác minh và thu hồi theo trình tự.
- [ ] Connection pool/process đã nhận credential mới.
- [ ] Có expiry monitoring và audit.

### Deployment và recovery

- [ ] Artifact/config/secret/flag revision được ghi riêng.
- [ ] Rolling/Blue-Green/Canary có cách quan sát từng revision.
- [ ] Rollback target là một cặp artifact/config đã kiểm thử.
- [ ] Secret rollback tuân thủ rotation/revocation policy.
- [ ] Feature flag không được xem là data rollback.
- [ ] Có metric theo Pod/version/config revision và business outcome.
- [ ] Sau rollback đã xác minh readiness, authentication và nghiệp vụ.

## Ghi nhớ

Artifact, configuration và secret là ba đầu vào khác nhau của một workload. Artifact xác định phần mềm; runtime configuration xác định cách phần mềm vận hành; secret cung cấp thông tin xác thực cần được bảo vệ. Build artifact bất biến giúp tái lập, còn config/secret cần version, quyền truy cập, validation và rotation riêng.

Thay ConfigMap không tự cập nhật environment variable trong process; mounted file chỉ có tác dụng khi ứng dụng đọc lại; secret rotation phải tính tới connection pool và thời điểm thu hồi credential cũ. Trong Rolling Update, Blue-Green và Canary, nhiều revision có thể cùng tồn tại nên config schema phải tương thích. Ghi lại image digest, config revision, secret reference và feature flag state để phân tích sự cố và chọn rollback đúng. Không rollback image/config/secret một cách độc lập nếu tổ hợp mới không còn tương thích với dữ liệu và hệ thống đang chạy.
