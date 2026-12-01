# Ngăn đưa bí mật vào log triển khai, artifact hoặc cờ định tuyến

**Chương: Cấu hình và bí mật**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Trong quá trình triển khai Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes/cloud, pipeline phải truyền cấu hình, xác thực registry, truy cập cloud, kết nối database, gọi API và điều khiển traffic. Các giá trị nhạy cảm có thể đi qua nhiều công cụ và lớp trung gian: CI runner, shell, build system, container image, Helm, GitOps controller, Kubernetes API, log collector, tracing backend và hệ thống feature flag.

Một bí mật bị lộ trong log hoặc artifact thường tồn tại lâu hơn lần triển khai gây ra nó. Log có thể được sao chép sang nhiều nơi; image có thể được cache hoặc mirror; release bundle có thể được tải xuống; route config có thể được lưu trong Git hoặc lịch sử triển khai. Vì vậy, cần thiết kế secret flow từ lúc cấp phát đến lúc thu hồi, giới hạn nơi bí mật được giải mã, và kiểm tra mọi đầu ra có thể lưu trữ.

Nguyên tắc cốt lõi: **log, artifact và routing/feature flag là dữ liệu vận hành có thể được nhiều hệ thống và người dùng đọc; chúng không phải nơi lưu bí mật.** Chỉ truyền secret đến thành phần thực sự cần sử dụng, trong thời gian ngắn nhất, với quyền tối thiểu và khả năng thu hồi.

## 1. Nhận diện bí mật và nơi có thể rò rỉ

Bí mật là dữ liệu mà người không được phép biết có thể dùng để truy cập, giả mạo, giải mã hoặc thực hiện hành động thay mặt hệ thống.

| Nhóm | Ví dụ | Rủi ro nếu lộ |
|---|---|---|
| Authentication credential | Password, API key, access token, refresh token | Truy cập trái phép vào service hoặc tài khoản |
| Signing/encryption key | Private key, JWT signing key, KMS data key | Giả mạo token hoặc giải mã dữ liệu |
| Database credential | Username/password, connection string có mật khẩu | Đọc, sửa hoặc xóa dữ liệu |
| Cloud credential | Access key, service account key, kubeconfig | Chiếm quyền tài nguyên cloud/cluster |
| Registry credential | Token đăng nhập container registry | Tải hoặc đẩy image trái phép |
| TLS material | Private key, client certificate và private key | Giả mạo endpoint hoặc giải mã kết nối trong một số tình huống |
| Webhook/integration secret | Signing secret, webhook token | Giả mạo callback hoặc gọi tích hợp |
| Recovery material | Backup encryption key, recovery code | Truy cập bản sao dữ liệu hoặc khôi phục trái phép |

Không phải mọi cấu hình đều là bí mật. Hostname, port, timeout, replica count và route weight thường là cấu hình thông thường. Tuy nhiên, connection string có thể chứa password; URL có thể chứa token; route rule có thể chứa thông tin định danh nhạy cảm. Phân loại theo nội dung thực tế, không theo tên file.

Các bề mặt rò rỉ phổ biến:

- CI/CD console output và command trace.
- Shell history, process arguments và environment dump.
- Build log, test report, crash dump và debug bundle.
- Docker build context, image layer và build cache.
- Helm values, rendered manifest, release history và GitOps diff.
- Kubernetes Secret, ConfigMap, annotation và event.
- Application log, access log, audit log và distributed trace.
- Feature flag, routing rule, request header, URL query và cookie.
- Artifact repository, SBOM, provenance, package registry và backup.
- Ticket, chat, screenshot hoặc file đính kèm được tạo trong lúc xử lý sự cố.

## 2. Mô hình secret lifecycle trong delivery pipeline

Secret cần có vòng đời rõ ràng: tạo/cấp phát, phân phối, sử dụng, luân chuyển và thu hồi.

~~~mermaid
flowchart LR
    A["Secret manager / KMS"] -->|"Short-lived identity"| B["CI/CD runner"]
    B -->|"Build without embedding"| C["Image / artifact"]
    B -->|"Deploy reference only"| D["Kubernetes / cloud runtime"]
    D -->|"Workload identity"| A
    A -->|"Runtime secret"| E["Application process"]
    E --> F["Use in memory or protected file"]
    G["Logs / traces / artifacts"] -.->|"Must exclude secret values"| H["Redaction and scanning"]
~~~

Một thiết kế tốt có các đặc điểm:

- Secret có owner, mục đích, scope và expiration/rotation policy.
- CI runner dùng identity ngắn hạn thay vì static cloud key nếu nền tảng hỗ trợ.
- Build stage chỉ nhận secret khi thật sự cần; không ghi vào image layer hoặc cache.
- Deployment artifact chỉ chứa tham chiếu đến secret, không chứa plaintext.
- Workload lấy secret bằng workload identity hoặc cơ chế runtime injection được kiểm soát.
- Application chỉ đọc secret cần cho chức năng của nó.
- Logs/traces chỉ ghi metadata đã allowlist, không ghi credential hoặc payload nhạy cảm.
- Secret có thể rotate/revoke độc lập với image release.
- Mọi lần truy cập secret được audit ở mức phù hợp.

Không nên chuyển secret qua tất cả các tầng chỉ vì pipeline có thể truy cập nó. Build job không cần database production credential nếu chỉ biên dịch source code.

## 3. Không coi CI/CD masking là ranh giới bảo mật

CI platform thường hỗ trợ secret store và masking để che một số giá trị trong console output. Đây là lớp giảm rủi ro, không phải bảo đảm bí mật không thể lộ.

Masking có thể không hoạt động khi:

- Giá trị bị encode, escape, chia nhỏ hoặc biến đổi.
- Tool in một phần secret hoặc một cấu trúc chứa secret.
- Log được tạo ở tool phụ hoặc container con.
- Secret chưa được đăng ký với masking system.
- Giá trị xuất hiện trong multiline output.
- Secret được ghi vào artifact/report thay vì console.
- Một lệnh debug in toàn bộ environment hoặc request headers.

Vì vậy, quy tắc đầu tiên là không in secret. Masking là defense-in-depth cho trường hợp vô tình, không phải lý do để cho phép debug output chứa credential.

## 4. Ngăn secret lộ trong CI logs và shell

Các lệnh debug tiện lợi thường gây rò rỉ:

~~~bash
# Không dùng trong job có secret
set -x
env
printenv
cat .env
curl -v -H "Authorization: Bearer $API_TOKEN" "$API_URL"
docker login -u "$REGISTRY_USER" -p "$REGISTRY_PASSWORD"
~~~

Các trường hợp trên có thể ghi giá trị vào console, shell trace, process list hoặc log của tool. Không dùng shell tracing quanh đoạn xử lý secret. Không đưa credential vào command-line argument nếu tool hỗ trợ stdin, file descriptor hoặc secret file an toàn hơn; command line có thể xuất hiện trong process inspection hoặc diagnostic log.

Cách làm an toàn hơn:

- Lấy secret từ CI secret store hoặc secret manager khi job thực sự cần.
- Tắt shell tracing cho đoạn xử lý nhạy cảm.
- Dùng cơ chế đăng nhập bằng stdin hoặc credential helper thay vì truyền password qua argument.
- Không chạy env, printenv, set, cat trên file bí mật hoặc dump request object.
- Không in response body/header từ API xác thực.
- Không dùng curl verbose hoặc debug HTTP ở đường đi có Authorization/Cookie.
- Hạn chế quyền đọc log của runner; dùng runner ephemeral và xóa workspace sau job.
- Tránh chia sẻ cùng một runner giữa job không tin cậy và job có production secret.
- Dùng short-lived token với audience/scope hạn chế và tự hết hạn.
- Xóa file tạm có chứa secret trong bước cleanup; ưu tiên runner ephemeral và tmpfs khi phù hợp.

Ví dụ đăng nhập registry bằng stdin:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" |
  docker login registry.example.com     --username "$REGISTRY_USER"     --password-stdin
~~~

Ví dụ này tránh đưa password vào tham số -p và không chủ động in giá trị. Vẫn phải bảo đảm shell không bật xtrace, không bật debug logging ở wrapper và không lưu environment vào artifact.

### 4.1. Không đưa secret vào URL

Tránh:

~~~text
https://deploy.example.com/release?token=SECRET_VALUE
https://api.example.com/v1?api_key=SECRET_VALUE
~~~

URL có thể xuất hiện trong access log, browser history, proxy log, tracing span, monitoring và referrer. Dùng header Authorization hoặc cơ chế identity phù hợp, đồng thời cấu hình log không ghi header nhạy cảm. Với webhook, ưu tiên signature header và timestamp chống replay thay vì token trong query string.

### 4.2. Tránh secret trong exception và test output

Test framework có thể in toàn bộ request, environment hoặc object khi assertion thất bại. Thiết kế test helper để redaction trước khi serialize. Không đưa secret thật vào fixture; dùng credential sandbox có quyền hạn tối thiểu và có thể thu hồi.

## 5. Dùng workload identity và credential ngắn hạn

Static access key trong CI variables có thể tồn tại nhiều tháng, được sao chép giữa môi trường và khó xác định nơi đang sử dụng.

Nếu nền tảng hỗ trợ, dùng federation/OIDC hoặc workload identity:

1. Runner nhận identity token có audience xác định.
2. Cloud IAM xác minh issuer, subject, repository/environment và policy.
3. IAM cấp credential tạm thời với thời hạn ngắn.
4. Credential chỉ có quyền cần cho job.
5. Token hết hạn sau job; có thể revoke trust policy khi cần.

Giới hạn trust theo repository, branch/tag, environment, workflow và audience. Không cấp quyền production cho mọi branch hoặc pull request từ fork.

Ở Kubernetes, workload identity cho Pod có thể cho phép application truy cập cloud secret manager mà không cần mount static cloud service account key. Tắt tự động mount service account token nếu Pod không cần Kubernetes API; nếu cần, giới hạn RBAC và audience/token lifetime phù hợp.

## 6. Lưu trữ secret trong secret manager

Secret manager/KMS cung cấp nơi quản lý giá trị nhạy cảm với access policy, audit và rotation.

Các yêu cầu nên có:

- Phân tách secret theo environment, service và purpose.
- Least privilege ở cấp secret/path/secret version.
- Audit access, denied access và rotation events.
- Versioning và trạng thái current/previous.
- Rotation có overlap để consumer đổi credential an toàn.
- Expiration hoặc kiểm tra credential không được dùng quá lâu.
- Backup/recovery cho key management theo policy.
- Phân tách quyền quản trị secret với quyền deploy application.
- Không cấp quyền list/read toàn bộ vault cho một workload chỉ cần một secret.

Không dùng cùng một password giữa dev, staging và production. Nếu staging bị lộ, production không nên bị ảnh hưởng.

## 7. Kubernetes Secret: Base64 không phải encryption

Kubernetes Secret object biểu diễn các giá trị data bằng Base64 trong YAML/JSON. Base64 chỉ là encoding, không bảo vệ bí mật. Nếu Secret được lưu trong etcd, cần cấu hình encryption at rest và bảo vệ quyền truy cập API/etcd.

Các biện pháp:

- Bật encryption at rest cho Secret trong etcd, ưu tiên envelope encryption với KMS phù hợp.
- RBAC chỉ cho ServiceAccount/namespace cần thiết đọc đúng Secret.
- Hạn chế quyền get, list, watch trên secrets; quyền list có thể lộ nhiều secret cùng namespace.
- Không mount mọi Secret vào mọi container.
- Không đưa Secret vào ConfigMap, annotation, label hoặc manifest Git dạng plaintext.
- Giới hạn quyền exec/debug vào Pod vì người có quyền exec có thể đọc file/env của process.
- Dùng network policy và workload identity cho truy cập secret manager.
- Audit việc đọc và sửa Secret.
- Không dùng kubectl get secret -o yaml trong log hoặc chia sẻ output.

Nếu dùng GitOps, chỉ commit reference hoặc manifest mã hóa bằng công cụ được quản lý key phù hợp. Không log rendered plaintext manifest hoặc diff đã giải mã.

### 7.1. Tham chiếu Secret từ Pod

Ví dụ Deployment chỉ tham chiếu Secret đã được provision trước:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          volumeMounts:
            - name: database-credentials
              mountPath: /var/run/app-secrets/database
              readOnly: true
      volumes:
        - name: database-credentials
          secret:
            secretName: catalog-db-credentials
            defaultMode: 0400
~~~

Manifest không chứa password; nó chỉ tham chiếu object Secret. Application đọc đúng file cần thiết từ volume. Cần bảo đảm UID/GID của process có thể đọc file và các container khác không được mount volume đó.

Secret volume được cập nhật theo cơ chế projection của Kubernetes, nhưng ứng dụng phải đọc lại file để nhận phiên bản mới. Mount qua subPath không nhận cập nhật tự động như volume projection thông thường. Nếu dùng environment variable, giá trị không tự đổi trong process đang chạy; thường cần restart Pod sau rotation.

### 7.2. Secret qua environment variable hay file mount?

| Cách | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| Environment variable | Dễ tích hợp với ứng dụng cũ | Có thể lộ qua process inspection, crash dump, debug endpoint hoặc env dump; không tự cập nhật khi rotate |
| Read-only secret volume | Tránh đặt giá trị trong manifest và process environment | Cần quản lý file permission, reload và volume projection |
| Secret manager SDK | Truy cập theo identity và có thể lấy version mới | Application phải quản lý cache, retry, timeout và audit |
| CSI/external secret integration | Tách secret lifecycle khỏi image | Phụ thuộc controller/provider và cấu hình quyền |

Chọn cách phù hợp với runtime và threat model. Không có phương thức nào an toàn nếu application tự log giá trị sau khi đọc.

## 8. Dùng External Secret hoặc CSI để chỉ lưu reference trong manifest

Một mô hình thường dùng là External Secrets Operator hoặc Secrets Store CSI Driver. Manifest chứa tên secret/path và mapping key; controller/driver lấy giá trị từ secret manager theo identity được cấp.

Ví dụ khái niệm:

~~~yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: catalog-db-credentials
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: catalog-db-credentials
  data:
    - secretKey: username
      remoteRef:
        key: production/catalog/database
        property: username
    - secretKey: password
      remoteRef:
        key: production/catalog/database
        property: password
~~~

Đây là ví dụ theo External Secrets Operator; API version và CRD phải khớp phiên bản đã cài trong cluster. Manifest chứa reference và key name, không chứa secret value. Bảo vệ cả quyền đọc ExternalSecret, Secret đích, controller identity và log của controller.

## 9. Không bake secret vào container image hoặc build artifact

Một lỗi nghiêm trọng là đưa credential vào Dockerfile, build argument hoặc environment của image.

Không làm:

~~~dockerfile
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
COPY .env /app/.env
RUN echo "$API_TOKEN" > /app/token.txt
~~~

Các giá trị có thể được lưu trong image metadata, build history, layer, cache hoặc file system. Xóa file ở layer sau không xóa dữ liệu khỏi layer trước. Multi-stage build có thể giảm bề mặt nhưng không cứu được secret đã được đưa vào layer/cache có thể truy cập.

Không truyền secret qua ARG/ENV để build. Nếu build thật sự cần tải dependency riêng tư, dùng BuildKit secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM alpine:3.20 AS build
RUN --mount=type=secret,id=repo_token ./fetch-private-dependency.sh --token-file /run/secrets/repo_token
~~~

Secret mount không tự động bảo đảm an toàn nếu script in token, ghi nó vào file, cache hoặc command output. Script phải dùng token trong memory/đầu vào được bảo vệ và không log giá trị.

Truyền secret cho build bằng cơ chế secret mount của builder, không đưa giá trị vào build context hoặc command-line argument. Bật kiểm soát truy cập cho build cache; cache cũng có thể chứa dữ liệu nhạy cảm nếu build script ghi nhầm.

### 9.1. Giới hạn build context

Dùng .dockerignore để loại file không cần thiết:

~~~text
.git
.env
.env.*
*.pem
*.key
kubeconfig*
secrets/
credentials/
*.tfstate
~~~

Danh sách này là ví dụ, cần điều chỉnh theo repository. .dockerignore giảm nguy cơ gửi file nhạy cảm vào build context nhưng không thay thế secret scanning và review Dockerfile.

### 9.2. Kiểm tra artifact sau build

Trước khi publish image/package:

- Quét filesystem và các image layer.
- Kiểm tra image history, metadata và labels.
- Kiểm tra package archive, test report và generated config.
- Kiểm tra build cache theo quyền truy cập.
- Quét secret pattern và entropy bất thường.
- Xác nhận artifact không chứa .env, kubeconfig, private key hoặc token.
- Kiểm tra SBOM/provenance không chứa secret trong metadata hoặc command parameters.

SBOM và provenance là tài liệu minh bạch chuỗi cung ứng; chúng không phải secret store. Chỉ đưa package/version, digest, build identity và thông tin cần cho truy xuất.

## 10. Không đưa secret vào Helm values hoặc rendered manifest

Helm values thường được lưu trong repository, CI log, release metadata hoặc được xem qua lệnh debug. Không truyền password/API token qua values.yaml, --set, --set-string hoặc rendered manifest.

Tránh:

~~~bash
helm upgrade --install catalog-api ./chart   --set database.password="$DB_PASSWORD"   --debug
~~~

Giá trị có thể xuất hiện trong command log, shell trace, process arguments, Helm release record hoặc debug output. Không giả định --hide-secret hoặc masking sẽ bảo vệ mọi output; kiểm tra behavior của đúng phiên bản Helm và plugin.

Dùng reference:

~~~yaml
database:
  existingSecret: catalog-db-credentials
  usernameKey: username
  passwordKey: password
~~~

Chart chỉ lưu tên Secret và tên key. Không log rendered manifest chứa dữ liệu đã được inject. Nếu cần lưu encrypted secret manifest, dùng công cụ mã hóa có KMS/key ownership rõ ràng và chỉ giải mã trong môi trường có quyền.

## 11. Ngăn secret rò rỉ qua log ứng dụng, access log và audit log

Ngay cả khi pipeline không in secret, application có thể ghi lại credential khi xử lý request hoặc lỗi.

Các nguồn thường bị log nhầm:

- Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- Query parameter như token, key, password, signature.
- Request/response body chứa thông tin xác thực.
- Database connection string.
- Exception message chứa URL hoặc header.
- Environment/config dump.
- SQL statement có literal credential hoặc dữ liệu cá nhân.
- Webhook payload/signature.
- Debug object chứa toàn bộ request context.

Thiết kế logging theo allowlist:

- Chỉ ghi field đã xác định là an toàn.
- Redact header nhạy cảm trước khi log hoặc export trace.
- Loại query parameter nhạy cảm khỏi URL được ghi.
- Không log request body mặc định; dùng schema-specific field allowlist nếu cần.
- Redact exception trước khi serialize.
- Không ghi token vào span attribute, baggage hoặc metric label.
- Dùng request ID/trace ID để liên kết sự kiện thay vì ghi credential.
- Giới hạn quyền đọc log, thời gian retention và khả năng export.
- Test redaction với giá trị giả lập trước khi release.

Ví dụ log an toàn:

~~~json
{
  "event": "outbound_request_failed",
  "service": "catalog-api",
  "dependency": "inventory-service",
  "http_status": 503,
  "duration_ms": 820,
  "release": "4.8.2",
  "request_id": "req-test-1042",
  "authorization": "[REDACTED]"
}
~~~

Tốt hơn nữa là không tạo field authorization trong log nếu không cần. Redaction nên diễn ra trước khi dữ liệu rời process, không chờ đến dashboard mới che.

## 12. Tracing, baggage và metrics cũng là nơi có thể lộ bí mật

Distributed tracing thường truyền metadata qua nhiều service. Nếu đưa access token, cookie, email hoặc raw user identifier vào span attribute/baggage, dữ liệu có thể được sao chép qua collector và tracing backend.

Quy tắc:

- Không ghi Authorization/Cookie vào span.
- Không đưa password, API key hoặc private key vào baggage.
- Chỉ truyền correlation ID hoặc cohort ID đã được phê duyệt.
- Không dùng secret/token làm metric label.
- Không dùng raw URL chứa query token làm span name.
- Đặt allowlist attribute và giới hạn kích thước.
- Kiểm tra auto-instrumentation có tự thu thập header/body không.
- Redact ở SDK/collector trước khi export.
- Giới hạn quyền truy cập trace và retention.

Metric label có cardinality cao cũng có thể làm lộ dữ liệu nếu chứa user ID, email hoặc token. Chỉ dùng dimension có giới hạn như route template, region, release và bounded cohort.

## 13. Routing rule và feature flag không phải secret store

Cờ định tuyến và feature flag quyết định request/job nào đi đến version hoặc behavior nào. Chúng thường được lưu trong config repository, database, control plane hoặc dashboard có nhiều người truy cập.

Không lưu trong flag hoặc route config:

- API key, password, access/refresh token.
- Private signing key hoặc certificate private key.
- Webhook secret.
- Connection string có credential.
- Secret dùng để xác thực giữa service.
- URL query chứa token hoặc credential.

Flag nên chứa dữ liệu điều khiển có thể công khai trong phạm vi vận hành:

- Enable/disable một tính năng.
- Canary weight hoặc rollout phase.
- Region/route allowlist.
- Cohort identifier đã được chuẩn hóa hoặc pseudonym hóa.
- Release/version selector.
- Kill switch và thời điểm hết hạn.

Ví dụ:

~~~yaml
routing:
  service: catalog-api
  stable:
    weight: 90
  candidate:
    weight: 10
  match:
    region:
      - ap-southeast-1
    cohort: internal-test
~~~

Ví dụ này chỉ chứa routing metadata. Nếu route cần credential để gọi upstream, cấu hình route nên tham chiếu đến identity/secret riêng của proxy hoặc workload; không nhúng token vào rule.

### 13.1. Không dùng secret làm routing key

Không route dựa trên bearer token, API key hoặc cookie chứa credential. Giá trị này có thể bị log ở proxy, cache key, trace, analytics và audit trail.

Dùng thuộc tính được thiết kế cho targeting:

- Header không nhạy cảm do gateway xác thực và chuẩn hóa.
- Cohort ID ngẫu nhiên hoặc pseudonymous.
- Tenant tier đã giới hạn cardinality.
- Region hoặc release channel.
- Stable hash trên identifier đã được phê duyệt, nếu cần phân phối nhất quán.

Không đưa PII hoặc raw user ID vào feature flag nếu không cần. Tôn trọng consent, retention và access policy.

### 13.2. Bảo vệ flag administration

Feature flag có thể không chứa secret nhưng quyền thay đổi nó có thể ảnh hưởng production traffic. Áp dụng RBAC, approval cho flag rủi ro cao, audit log và expiry cho temporary flag. Tách quyền sửa routing weight khỏi quyền đọc secret manager.

Một flag rollback nhanh không thay thế rotation/revocation của credential bị lộ. Nếu token đã bị lộ, phải thu hồi token ở nơi phát hành; tắt route hoặc flag chỉ là biện pháp giảm exposure tạm thời.

## 14. Bảo vệ manifest, config và GitOps

GitOps repository nên chứa declarative configuration và secret references. Cần ngăn plaintext secret xuất hiện trong:

- Deployment/StatefulSet manifest.
- ConfigMap.
- Helm values và chart defaults.
- Kustomize patch/overlay.
- Argo CD/Flux diff hoặc rendered output.
- CI generated manifest.
- Release bundle và backup của repository.

Biện pháp:

- Dùng secret manager hoặc encrypted secret workflow đã được phê duyệt.
- Không commit .env, private key hoặc kubeconfig.
- Bật secret scanning pre-commit và server-side.
- Bảo vệ branch, review và signed commit theo policy.
- Giới hạn quyền xem CI logs và deployment artifacts.
- Tắt debug output có thể hiển thị decrypted values.
- Kiểm tra generated manifests trước khi apply.
- Không gửi manifest có Secret plaintext vào ticket/chat.

.gitignore chỉ ngăn một số file chưa được track; nó không xóa secret đã commit. Secret đã commit cần được coi là đã lộ cho mọi người có thể đọc repository trong thời gian đó.

## 15. Secret scanning và policy enforcement trong CI

Secret scanning cần chạy ở nhiều điểm:

| Điểm kiểm tra | Nội dung |
|---|---|
| Developer/pre-commit | Phát hiện key/token trước khi commit |
| Pull request | Quét diff và file mới |
| Repository history | Phát hiện secret cũ đã từng commit |
| Build context | Kiểm tra file được gửi vào builder |
| Image/package | Quét layer, metadata và archive |
| Rendered manifest | Tìm plaintext trong output deployment |
| Logs/reports | Kiểm tra output và test artifact |
| Runtime | Phát hiện secret access bất thường và policy violation |

Các scanner có thể phát hiện pattern đã biết hoặc entropy cao, nhưng không bảo đảm tìm được mọi secret. Secret tùy biến, token đã encode hoặc credential bị chia nhỏ có thể lọt qua. Kết hợp scanner với allowlist có lý do, policy-as-code và review.

Một pipeline nên:

1. Chạy secret scan trước build.
2. Chặn merge/publish khi có finding mức nghiêm trọng chưa được xử lý.
3. Quét image/artifact sau build.
4. Quét rendered manifests trước deploy.
5. Kiểm tra logs và test reports.
6. Ghi finding ID, file/path và loại secret đã phát hiện, nhưng không ghi giá trị secret vào report.
7. Chỉ cho phép exception có owner, expiry và justification.

Không dùng regex scanner làm lý do để lưu secret vào artifact. Kết quả scan sạch chỉ là một bằng chứng kiểm soát, không thay thế thiết kế secret flow an toàn.

## 16. Rotation, revocation và rollout không gián đoạn

Secret rotation là thay credential bằng phiên bản mới và loại bỏ credential cũ. Quá trình này phải phối hợp với rollout vì nhiều Pod/region có thể đang chạy song song.

Một chu trình an toàn thường gồm:

1. Tạo credential mới với quyền phù hợp.
2. Cho phép cả credential cũ và mới cùng hợp lệ trong một cửa sổ ngắn nếu hệ thống đích hỗ trợ.
3. Cập nhật secret manager version hoặc external secret reference.
4. Làm application reload/restart theo cơ chế đã thiết kế.
5. Xác minh mọi Pod/region đã dùng credential mới.
6. Kiểm tra request thành công và không còn authentication failure.
7. Thu hồi credential cũ.
8. Kiểm tra audit log và xác nhận credential cũ không còn được dùng.

Với Kubernetes Secret qua environment variable, Pod thường cần restart để nhận giá trị mới. Secret volume có thể được cập nhật theo cơ chế projection, nhưng application phải đọc lại file; subPath không nhận cập nhật tự động như projected volume thông thường. Kiểm thử behavior trước khi áp dụng production.

Nếu phát hiện secret đã lộ:

- Revoke/rotate ngay credential có thể bị khai thác.
- Xác định scope, owner, quyền và thời điểm lộ.
- Kiểm tra access/audit log để tìm dấu hiệu sử dụng.
- Xóa hoặc hạn chế artifact/log/repository access theo incident policy.
- Tìm bản sao trong image, cache, registry, CI artifact, backup và ticket.
- Phát hành lại workload nếu cần để loại secret khỏi runtime.
- Không chỉ xóa dòng log hoặc rewrite Git history rồi coi sự cố đã kết thúc.
- Ghi nhận incident và đánh giá ảnh hưởng dữ liệu.

Xóa secret khỏi Git history hoặc image tag không thu hồi credential đã bị sao chép. Rotation/revocation là bước kiểm soát quan trọng nhất.

## 17. Secret trong log triển khai: quy tắc vận hành

Trước khi chạy deploy job:

- Xác định chính xác secret nào job cần.
- Dùng identity ngắn hạn và scope nhỏ.
- Tắt shell tracing ở đoạn nhạy cảm.
- Không bật debug/verbose của tool có thể in headers, values hoặc rendered manifests.
- Không dump environment hoặc toàn bộ config.
- Không truyền secret qua URL hoặc argument.
- Không lưu secret vào generated artifact.
- Xác nhận log redaction hoạt động với test value.
- Hạn chế ai có thể xem log và artifact.
- Đặt retention theo nhu cầu vận hành.

Trong lúc chạy:

- Chỉ log tên secret reference/version, không log giá trị.
- Không log token hoặc credential đã decode.
- Không echo response của secret manager.
- Không đưa secret vào exception message.
- Không ghi secret vào output variable của pipeline trừ khi cơ chế được thiết kế để bảo vệ giá trị.
- Không tải log debug lên chat/ticket nếu chưa kiểm tra redaction.

Sau khi chạy:

- Kiểm tra log và artifact bằng scanner.
- Kiểm tra registry và build cache.
- Kiểm tra release history/rendered manifest.
- Thu hồi credential tạm nếu không tự hết hạn.
- Ghi audit record của lần truy cập.

## 18. Ví dụ pipeline an toàn ở mức khái niệm

Một workflow nên tách build và deploy:

~~~text
Build job:
  checkout source
  secret scan
  compile and test
  build image without production secrets
  scan image and package
  publish immutable image digest
  create SBOM and provenance without secret values

Deploy job:
  authenticate using short-lived workload identity
  fetch only deployment permissions
  render manifest with secret references
  validate policy and scan rendered output
  apply deployment
  wait for health and rollout
  verify traffic and release health
  revoke temporary credentials / end session
~~~

Build job không cần production database password. Deploy job thường cũng không cần đọc giá trị database password; nó chỉ cần quyền cập nhật manifest hoặc secret reference. Application runtime mới là thành phần cần credential để kết nối database.

### 18.1. Ví dụ application runtime đọc secret file

Pseudocode:

~~~python
from pathlib import Path

def load_database_password():
    secret_path = Path("/var/run/app-secrets/database/password")
    return secret_path.read_text(encoding="utf-8").strip()

def create_database_pool():
    password = load_database_password()
    return build_pool(password=password)
~~~

Đây là ví dụ minh họa. Không log biến password, object connection string hoặc exception chứa credential. Trong production, cần xử lý permission, reload/rotation, file replacement và pool recreation an toàn.

## 19. Runbook ngăn và xử lý secret leak

**Bước 1 – Phân loại dữ liệu**

- Liệt kê secret, config thường và routing metadata.
- Xác định owner, environment, scope và expiration.
- Xác định thành phần nào thực sự cần secret.

**Bước 2 – Lập bản đồ đường đi**

- CI runner và shell.
- Build context, image layer và cache.
- Helm/GitOps/rendered manifest.
- Kubernetes Secret và runtime volume.
- Application logs, traces và audit.
- Feature flag, routing config và release artifact.

**Bước 3 – Đóng các đường rò rỉ**

- Chuyển secret vào secret manager.
- Dùng workload identity/short-lived credentials.
- Bỏ secret khỏi build arguments, image và manifest.
- Cấu hình redaction allowlist cho log/trace.
- Xóa secret khỏi route/flag và thay bằng reference phù hợp.
- Bật scanner ở source, artifact và deployment stages.

**Bước 4 – Kiểm chứng trước deploy**

- Quét source, image và rendered manifest.
- Kiểm tra CI logs với secret test value.
- Kiểm tra artifact không có file/key nhạy cảm.
- Kiểm tra RBAC và workload identity.
- Kiểm tra rotation/reload behavior.
- Xác nhận route/flag chỉ có metadata cần thiết.

**Bước 5 – Nếu phát hiện leak**

- Revoke/rotate credential.
- Pause rollout nếu credential mới chưa được phân phối an toàn.
- Xác định nơi có thể đã lưu bản sao.
- Kiểm tra audit access và hoạt động bất thường.
- Hạn chế quyền truy cập log/artifact/repository liên quan.
- Redeploy workload và xác minh credential mới.
- Ghi incident, scope và hành động khắc phục.

**Bước 6 – Xác minh sau xử lý**

- Scanner không còn finding chưa xử lý trong artifact hiện tại.
- Credential cũ bị revoke.
- Runtime đang dùng secret version mới.
- Log/trace không ghi secret trong test case.
- Route/flag không chứa credential.
- Access policy và audit hoạt động đúng.
- Các region/Pod đã hội tụ.

## 20. Bài thực hành: kiểm tra secret flow trong một lần triển khai

Thực hiện trong repository và cluster lab/staging bằng credential giả có thể thu hồi. Không đưa production secret vào bài thực hành.

**Bước 1 – Tạo secret test**

- Tạo một token sandbox với quyền tối thiểu.
- Lưu trong secret manager hoặc secret store của lab.
- Ghi lại secret reference và version, không ghi giá trị token vào phiếu.

**Bước 2 – Kiểm tra CI logs**

- Chạy job build/deploy thử nghiệm.
- Kiểm tra shell tracing, environment dump và tool verbosity.
- Dùng test value để xác nhận masking/redaction.
- Xác minh log chỉ có secret reference hoặc trạng thái, không có giá trị.

**Bước 3 – Kiểm tra image/artifact**

- Quét build context và image layers.
- Kiểm tra Dockerfile, build args, ENV và COPY.
- Kiểm tra archive, test report, SBOM và provenance.
- Xác nhận secret test không xuất hiện trong artifact/cache.

**Bước 4 – Kiểm tra Kubernetes manifest**

- Render chart hoặc manifest.
- Tìm password/token/private key trong output.
- Xác minh Deployment chỉ tham chiếu Secret.
- Kiểm tra RBAC và quyền đọc Secret.
- Kiểm tra Secret volume read-only và file permission.

**Bước 5 – Kiểm tra log và tracing**

- Gửi request thử nghiệm có Authorization header và query marker giả.
- Tạo lỗi có kiểm soát.
- Kiểm tra application log, access log, trace và exception.
- Xác minh giá trị nhạy cảm đã bị loại bỏ trước khi export.

**Bước 6 – Kiểm tra routing và feature flag**

- Tạo Canary flag có weight và cohort test.
- Kiểm tra route config không có token/password.
- Xác minh targeting không dùng bearer token hoặc raw PII.
- Kiểm tra audit và RBAC của flag administration.

**Bước 7 – Rotation và revoke**

- Tạo secret version mới.
- Cập nhật runtime và xác nhận application sử dụng version mới.
- Revoke token cũ.
- Xác minh request mới thành công và credential cũ bị từ chối.
- Kiểm tra không có restart storm hoặc gián đoạn ngoài dự kiến.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Secret inventory | Loại, owner, environment và secret reference |
| Identity | Workload identity, scope và thời hạn credential |
| CI logs | Shell tracing, masking và redaction result |
| Build | Build context, args, layers và cache scan |
| Artifact | Image/package/SBOM/provenance scan |
| Manifest | Helm values, rendered output và Secret reference |
| Runtime | Secret volume/env, permission và reload behavior |
| Logs/traces | Header/body/query redaction và exception safety |
| Routing/flags | Weight, cohort, route metadata và admin RBAC |
| Rotation | Version mới, credential cũ revoked và runtime verification |
| Kết luận | Pass / Fail / Inconclusive và rủi ro còn lại |

## 21. Tiêu chí hoàn thành

Một quy trình triển khai ngăn bí mật rò rỉ tốt khi nhóm vận hành chứng minh được:

- Secret được phân loại, có owner, purpose, scope và rotation policy.
- CI/CD dùng secret manager và credential ngắn hạn khi có thể.
- Shell trace, command arguments, environment dump và debug output không làm lộ secret.
- Build context, Dockerfile, image layer, cache và package không chứa credential.
- Helm values và rendered manifests chỉ lưu secret reference.
- Kubernetes Secret được bảo vệ bằng encryption at rest, RBAC và audit phù hợp.
- Runtime chỉ nhận secret cần thiết qua file mount, secret manager hoặc cơ chế được bảo vệ.
- Application logs, access logs, traces, baggage và metrics không chứa credential.
- Routing rule và feature flag chỉ chứa control metadata, không chứa secret hoặc token dùng làm routing key.
- Secret scanning được thực hiện ở source, build, artifact và deployment stages.
- Rotation có thể diễn ra trong rollout mà không gây gián đoạn ngoài dự kiến.
- Khi leak, credential được revoke/rotate và các bản sao tiềm ẩn được điều tra.
- Có evidence, owner, audit record và runbook cho cả prevention lẫn response.

Bí mật phải được quản lý như một tài nguyên có vòng đời và quyền truy cập riêng. Log dùng để quan sát, artifact dùng để phân phối phần mềm, còn routing/feature flag dùng để điều khiển hành vi và traffic. Khi các lớp này chỉ giữ metadata cần thiết và application lấy credential từ nguồn được kiểm soát tại runtime, nhóm có thể triển khai, chuyển traffic và rollback mà không phát tán bí mật theo mỗi bản phát hành.
