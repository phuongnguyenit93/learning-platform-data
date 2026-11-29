# Ngăn bí mật xuất hiện trong Git, log, manifest kết xuất và thông tin chẩn đoán

> **Chương:** Secret  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Thiết kế luồng quản lý Kubernetes Secret để credential **không bị đưa vào Git, pipeline logs, manifest đã render, công cụ chẩn đoán hoặc bằng chứng sự cố**.

Kubernetes giúp đưa ứng dụng từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling theo **trạng thái mong muốn**. Nhưng một Deployment hoạt động đúng không đồng nghĩa dữ liệu xác thực của nó an toàn. Một token được commit vào Git rồi đưa qua Helm có thể đi qua **lịch sử commit, CI logs, rendered manifest, Kubernetes API, log ứng dụng và ticket sự cố**. Chỉ cần một điểm trong đường đi đó làm lộ giá trị, bí mật có thể bị sao chép và tồn tại lâu hơn chính Pod sử dụng nó.

Bài này tập trung vào **ngăn bí mật xuất hiện ở những bề mặt không được phép chứa bí mật** và **cách điều tra sự cố mà không tự phát tán credential**. Những giá trị minh họa trong bài đều là placeholder hoặc chuỗi giả dùng cho lab, **không phải mật khẩu, token hay khóa có hiệu lực**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Kubernetes Secret** với **ConfigMap**, hiểu `data` base64 **không phải mã hóa** và Secret vẫn cần chính sách truy cập, lưu trữ và vòng đời.
2. Liệt kê các đường rò rỉ từ Git, Git history, commit/PR, artifact build, CI logs, Helm/Kustomize render, `kubectl`, ứng dụng, audit log, dump và bộ công cụ chẩn đoán.
3. Thiết kế manifest chỉ chứa **tên Secret và tên key**; không chứa mật khẩu/token thật trong YAML, Helm values hoặc output dùng chia sẻ.
4. Thiết lập kiểm soát nhiều lớp: quy tắc lưu trữ ngoài repository, secret scanning trước commit và trong CI, giới hạn logs/artifacts, RBAC và review.
5. Viết cách cung cấp Secret cho Pod qua `secretKeyRef` hoặc volume mà không in giá trị ra stdout/stderr hay log.
6. Giải thích rủi ro riêng của environment variables, file mounts, `subPath`, lệnh debug/exec, CI debug mode và audit level `RequestResponse`.
7. Áp dụng runbook chẩn đoán chỉ hiển thị **metadata, trạng thái, tên key và mã lỗi cần thiết**, không hiện dữ liệu `Secret.data`.
8. Thực hiện mô phỏng phát hiện rò rỉ và ứng phó: **thu hồi/xoay vòng credential, cô lập nguồn phát tán, kiểm tra phạm vi, làm sạch lịch sử khi phù hợp và xác nhận ứng dụng phục hồi**.

## 1. Mô hình đe dọa: một bí mật có thể đi qua những đâu?

Giả sử `payments-api` dùng token để gọi cổng thanh toán. Bạn cần triển khai token tới container nhưng **không muốn giá trị token** xuất hiện ở bất kỳ nơi nào sau:

- **Repository Git:** file YAML, `values.yaml`, `.env`, scripts, test fixture, commit, branch, tag, pull request hoặc Git history.
- **Build/CI:** stdout/stderr, log từng bước, debug trace, môi trường chạy job, cache, artifact, báo cáo kiểm thử.
- **Manifest kết xuất:** output `helm template`, `helm install/upgrade --dry-run --debug`, template của GitOps/IaC hoặc file JSON/YAML xuất từ ứng dụng.
- **Kubernetes diagnostics:** `kubectl get secret -o yaml/json`, `kubectl exec ... env`, `printenv`, `set -x`, support bundle, audit logs và sự kiện/annotation tùy công cụ.
- **Runtime:** application logs, exception, HTTP request/response body, stack trace, process environment, crash dump, profiler, host files và container filesystem.
- **Kênh chia sẻ:** ticket, chat, email, screenshot, hệ thống monitoring, các bản paste vào công cụ AI, shell history và clipboard.

~~~mermaid
flowchart TD
    SRC["Nguồn credential: secret manager / hệ thống cấp quyền"] --> CI["CI/CD và GitOps"]
    CI --> R["Render manifest / release artifact"]
    R --> API["Kubernetes API / Secret"]
    API --> POD["Pod: env hoặc volume"]
    POD --> APP["Ứng dụng dùng credential"]
    CI -. "Nguy cơ rò rỉ" .-> LOG["Logs / artifacts / PR"]
    R -. "Nguy cơ rò rỉ" .-> LOG
    API -. "Nguy cơ rò rỉ" .-> DIAG["kubectl / audit / support bundle"]
    POD -. "Nguy cơ rò rỉ" .-> DIAG
    APP -. "Nguy cơ rò rỉ" .-> LOG
~~~

Mục tiêu thiết kế an toàn là **đường đi cho phép** giữa secret manager, Kubernetes và ứng dụng đủ để vận hành, trong khi các đường phụ sang Git, log, render công khai và chẩn đoán bị **ngăn chặn hoặc giảm thiểu**.

### 1.1. "Bí mật" gồm những gì?

| Loại dữ liệu | Ví dụ | Nếu bị lộ |
| --- | --- | --- |
| Credential truy cập dịch vụ | API token, OAuth client secret, access key | Có thể bị dùng để gọi API hoặc giả mạo dịch vụ |
| Mật khẩu kết nối | Database password, broker credentials | Có thể truy cập dữ liệu hoặc thực hiện thao tác |
| Khóa mật mã riêng | TLS private key, signing key | Có thể giả mạo danh tính/chữ ký, giải mã trong bối cảnh phù hợp |
| Token ngắn hạn | ServiceAccount token, session token | Có giá trị trong khoảng còn hiệu lực; không an toàn chỉ vì ngắn hạn |
| Chuỗi kết nối | `postgres://user:password@host/db` | Có thể nhúng mật khẩu dù tên trường là URL |
| Thông tin xác thực trong header | `Authorization`, `Cookie`, `X-API-Key` | Có thể tái sử dụng phiên hoặc quyền |
| Recovery material | Backup encryption key, recovery code, webhook signing secret | Mất khả năng kiểm soát/khôi phục hoặc bị giả mạo |

**Phải phân loại theo nội dung và tác dụng**, không dựa vào tên file. `application.properties`, `values.yaml` hay `LOGGING_URL` cũng có thể chứa token hoặc password.

### 1.2. Mô hình bốn ranh giới

1. **Source-control boundary:** ai có thể xem commit/PR và mọi bản sao repository?
2. **Build boundary:** ai có thể xem job logs, artifacts, cache và runtime của CI?
3. **Cluster boundary:** ai có quyền đọc Secret qua API hoặc tạo Pod có thể mount Secret?
4. **Diagnostic boundary:** ai có quyền tải support bundle, xem log, trace, dump và gửi ticket?

Một nguồn an toàn **không làm các ranh giới còn lại tự an toàn**. Ví dụ, credential được lấy từ cloud secret manager đúng cách nhưng bị shell in ra CI log vẫn là một lần rò rỉ.

## 2. Kubernetes Secret là một đối tượng API, không phải một "hộp an toàn tuyệt đối"

Một Kubernetes Secret là đối tượng namespaced có thể chứa dữ liệu dùng cho Pod. Ví dụ cấu trúc — **chỉ để nhận diện schema**, không lưu thông tin thật:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-runtime-credentials
  namespace: demo
type: Opaque
data:
  client-token: <BASE64_VALUE_NOT_FOR_GIT>
~~~

**Không áp dụng đoạn YAML trên**: `<BASE64_VALUE_NOT_FOR_GIT>` là placeholder không hợp lệ. Nếu thay placeholder bằng token base64 thật rồi commit, bạn đã tạo nguy cơ rò rỉ.

### 2.1. `data` base64 là encoding, không phải encryption

Kubernetes Secret có thể dùng:

- `data`: byte values được biểu diễn bằng **base64** trong API YAML/JSON.
- `stringData`: nhận chuỗi rõ khi tạo/cập nhật và chuyển sang `data` phía server; không phù hợp để chứa bí mật thật trong manifest commit vào Git.
- `type`: định dạng/ý nghĩa, ví dụ `Opaque`, `kubernetes.io/tls` hoặc một số loại credential đặc thù.

**Base64 có thể đảo ngược dễ dàng**. Người có quyền đọc `data` có thể giải mã. Tên object là `Secret` không có nghĩa nó được mã hóa ở mọi bề mặt lưu trữ hoặc xuất ra.

### 2.2. Những biện pháp bảo vệ bắt buộc xem xét

| Lớp bảo vệ | Cần làm | Giới hạn |
| --- | --- | --- |
| Kubernetes RBAC | Hạn chế quyền `get/list/watch secrets` và quyền tạo/patch Pod có thể truy cập Secret | RBAC sai hoặc workload bị chiếm quyền vẫn có thể lộ |
| Encryption at rest | Cấu hình encryption cho dữ liệu Secret tại etcd hoặc KMS được hỗ trợ | Không bảo vệ khỏi người có quyền API hợp lệ hoặc log bị in ra |
| TLS/API access | Bảo vệ truyền thông giữa client và API server/kubelet theo cấu hình | Không thay thế bảo vệ stdout/artifacts |
| Namespace separation | Tách môi trường và quyền quản trị | Namespace không phải ranh giới chống mọi quyền cluster-admin |
| Least privilege cho workload | Mount đúng key, ServiceAccount/token và capabilities cần thiết | Container đã nhận credential vẫn có khả năng sử dụng/đọc nó |
| Rotation & expiration | Token ngắn hạn, cấp quyền tối thiểu, thu hồi khi cần | Rotation thiếu cập nhật ứng dụng có thể làm outage |
| Secret scanner | Phát hiện rò rỉ trong Git/CI | Không thể bảo đảm tìm được mọi định dạng hoặc mọi bản copy |
| Log/artifact policy | Không log giá trị, giới hạn quyền xem và retention | Redaction theo mẫu có thể bỏ sót encoding/biến đổi |

### 2.3. Quyền tạo Pod cũng là đường tiếp cận Secret

Giả sử một người không có quyền `get secrets` qua API, nhưng có quyền **tạo Pod** trong namespace nơi Secret tồn tại. Tùy chính sách admission và quyền khác, người đó có thể tạo một Pod **mount Secret** rồi đọc dữ liệu từ container.

Vì thế:

- Không chỉ kiểm tra `kubectl auth can-i get secrets`.
- Cần xem cả quyền tạo/sửa Pod, Deployment, Job, debug/exec và ServiceAccount trong namespace.
- Dùng admission policies, namespace isolation, workload identity và RBAC phù hợp.
- Hạn chế quyền shell/exec vào Pod đang chứa credential.

**RBAC `get secrets` = no không đồng nghĩa "không thể tiếp cận dữ liệu Secret trong mọi hoàn cảnh".**

## 3. Chặn bí mật ngay từ Git và lịch sử commit

### 3.1. Không commit credential rõ — kể cả vào repo private

Các anti-pattern cần tránh:

~~~yaml
# ANTI-PATTERN: minh họa bằng giá trị giả, KHÔNG dùng thật.
database:
  user: demo-user
  password: TRAINING_PLACEHOLDER_NOT_A_PASSWORD
~~~

~~~dotenv
# ANTI-PATTERN: đây là giá trị giả để học.
PAYMENT_TOKEN=TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

~~~yaml
# ANTI-PATTERN nếu thay placeholder bằng giá trị base64 thật và commit.
apiVersion: v1
kind: Secret
metadata:
  name: credentials
type: Opaque
data:
  api-token: BASE64_TRAINING_PLACEHOLDER
~~~

Ngay cả khi repository private:

- Người có quyền read có thể clone và lưu bản sao.
- Pull request, fork, mirror, backup hoặc CI runner có thể tạo thêm bản copy.
- Secret có thể còn trong **Git history** dù file hiện tại đã xóa dòng.
- Các bản build/cache/artifact đã tạo trước đó không tự biến mất.

**Một credential đã commit phải được xem là có khả năng đã lộ**. Chỉ đổi file ở commit mới chưa đủ.

### 3.2. `.gitignore` giúp ngăn một số file mới, không chữa file đã track

Ví dụ quy tắc tham khảo:

~~~gitignore
# Local development only — điều chỉnh theo layout repository.
.env
.env.*
!.env.example
*.pem
*.p12
*.pfx
local-secrets/
private-values.yaml
~~~

**Các giới hạn:**

- `.gitignore` **không ngăn việc commit secret nằm trong file không bị ignore**, ví dụ `values.yaml` hoặc `deployment.yaml`.
- File đã được Git theo dõi trước đó vẫn có thể tiếp tục được commit dù thêm ignore rule.
- Một số file certificate/keystore có thể là tài liệu/fixture hợp lệ; rule phải được review để tránh giấu sai file.
- Có thể cố tình `git add -f` để vượt ignore.
- Ignore không quét nội dung token trong code, comments, test logs hoặc generated files.

Vì vậy **Git ignore chỉ là một lớp**, không phải chiến lược bảo mật Secret.

### 3.3. Chỉ commit tham chiếu, không commit giá trị

Manifest Deployment an toàn hơn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: example.invalid/payments-api:v1
          env:
            - name: PAYMENT_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: payments-runtime-credentials
                  key: client-token
                  optional: false
~~~

`example.invalid/payments-api:v1` là **image giả** dùng minh họa; không áp dụng trực tiếp. Trong Git chỉ có **tên Secret và tên key**, không có token. Một cơ chế cấp Secret độc lập phải tạo `payments-runtime-credentials` đúng namespace trước khi app chạy.

**Tên key và metadata cũng có thể tiết lộ thông tin hệ thống**, nên vẫn review theo chính sách tổ chức; tuy nhiên nguy cơ thấp hơn nhiều so với nhúng credential thực.

### 3.4. Mẫu `.env.example` đúng mục đích

File ví dụ được phép commit nên chỉ chứa **tên biến và placeholder không có quyền truy cập thật**:

~~~dotenv
# .env.example — không chứa credential hoạt động.
PAYMENT_API_TOKEN=REPLACE_WITH_LOCAL_DEV_VALUE
PAYMENT_API_ENDPOINT=https://sandbox.example.invalid
LOG_LEVEL=info
~~~

**Không đưa secret test còn hiệu lực** vào `.env.example` chỉ vì gọi nó là "test". Nếu account sandbox có quyền thao tác dữ liệu/thanh toán thật, credential của nó vẫn cần bảo vệ.

### 3.5. Secret scanning nhiều lớp

Một quy trình đáng tin cậy:

| Lớp kiểm tra | Mục tiêu | Hạn chế |
| --- | --- | --- |
| Editor/IDE hoặc pre-commit | Phát hiện sớm file, chuỗi khóa, private key trước commit | Người dùng có thể bỏ qua hook |
| Pre-push | Kiểm tra diff/commit chuẩn bị đẩy | Không phát hiện mọi secret trong lịch sử |
| CI trên pull request | Chặn merge khi phát hiện mẫu secret/token | Log scanner và artifact cũng cần bảo vệ |
| Server-side/repository protection | Chặn push chứa secret theo chính sách hệ thống | Có thể không hỗ trợ mọi loại token |
| Quét toàn bộ Git history | Tìm secret đã lộ trong commit cũ | Có false positive và secret scanner không biết mọi định dạng |
| Giám sát provider/token | Phát hiện credential bị dùng bất thường và hỗ trợ thu hồi | Chỉ có hiệu quả nếu provider có telemetry/alert |

Công cụ thường được các nhóm dùng gồm **Gitleaks**, **TruffleHog** hoặc secret scanning của nền tảng Git. Hãy xác minh phiên bản, khả năng xác minh token, quyền của runner và cấu hình rule; không coi kết quả **0 findings** là bằng chứng chắc chắn repo sạch mọi bí mật.

**Quan trọng:** Output của scanner đôi khi chứa **đoạn trích giá trị nghi vấn**. Không bật chế độ in full match vào CI log công khai. Hãy cấu hình **redaction**, quyền xem report, retention ngắn và cách triage riêng.

### 3.6. Kiểm tra tên file và staged changes không làm lộ nội dung

Một số lệnh chỉ đọc dùng trong repo bạn sở hữu:

~~~bash
# Kiểm tra file nào chuẩn bị commit, không in nội dung bí mật.
git diff --cached --name-only

# Kiểm tra file nào đã được track, có thể có file nhạy cảm.
git ls-files

# Kiểm tra trạng thái mà không in file contents.
git status --short
~~~

Tránh đưa **`git diff` đầy đủ** của file nghi ngờ chứa credential lên màn hình chia sẻ hoặc gửi vào ticket. Nếu cần phân tích nội dung, dùng secret scanner có redaction trong môi trường được phép và báo cáo chỉ chứa metadata an toàn.

### 3.7. Đã commit rồi thì sao?

**Không chỉ xóa dòng và tạo commit mới.** Ưu tiên:

1. Báo sự cố theo kênh bảo mật nội bộ, giới hạn người được xem giá trị.
2. **Thu hồi hoặc xoay vòng credential ngay** tại nơi cấp quyền; tạo credential mới với quyền tối thiểu.
3. Kiểm tra dấu hiệu sử dụng trái phép trong khoảng thời gian credential có thể đã lộ.
4. Xác định các bản sao: commit, branch/tag, fork, PR, cache CI, artifacts, log và mirror.
5. Sau khi containment, xem xét **rewrite history** hoặc cơ chế xóa nội dung nhạy cảm theo chính sách repo; phối hợp với quản trị và những người đang clone vì thay lịch sử có tác động lớn.
6. Xác nhận secret không còn được pipeline/ứng dụng sử dụng và không còn lộ ở đường đi khác.

Ngay cả khi rewrite Git history thành công, **không thể bảo đảm** xóa được bản copy đã clone, cache, screenshot hoặc log bên ngoài Git. **Revocation/rotation là bước bảo vệ quyền truy cập**, không thể thay bằng dọn lịch sử.

## 4. Ngăn credential rơi vào application logs và CI/CD logs

### 4.1. Đừng log request/response chứa credential

Các trường rất dễ bị log vô tình:

- HTTP `Authorization`, `Cookie`, `Set-Cookie` và `X-API-Key`.
- Query params như `access_token`, `api_key`, `signature`, `password`.
- Request body có `password`, `refresh_token`, `client_secret`.
- Database URL có username/password.
- Exception của HTTP client in cả headers/body.
- JWT, bearer token, OAuth authorization code, signing material.
- Giá trị environment khi application startup hoặc error dump.

**Ví dụ log không an toàn (dùng placeholder giả):**

~~~text
ERROR payment failed
authorization=Bearer TRAINING_PLACEHOLDER_NOT_A_TOKEN
databaseUrl=postgres://demo:TRAINING_PLACEHOLDER@db.invalid/payments
~~~

**Ví dụ log có cấu trúc và tối thiểu:**

~~~json
{
  "level": "error",
  "event": "payment_upstream_request_failed",
  "trace_id": "trace-demo-001",
  "http_status": 503,
  "upstream": "payment-provider",
  "error_code": "UPSTREAM_UNAVAILABLE",
  "credential_present": true,
  "credential_value": "[REDACTED]"
}
~~~

Log an toàn nên ghi **loại sự kiện, trạng thái, correlation ID, thời điểm, phiên bản ứng dụng và lý do kỹ thuật**, không ghi raw credential.

### 4.2. Ưu tiên allowlist khi log

Hai cách thường gặp:

- **Denylist/redact:** tạo log đầy đủ rồi tìm field nhạy cảm để che. Rủi ro là bỏ sót tên trường mới, bản mã hóa/biến đổi, credential nằm trong URL hoặc blob.
- **Allowlist:** chỉ xây log từ những field **đã được phép ghi**. Đây là hướng mạnh hơn cho API authentication, request body, exception và hệ thống thanh toán.

Khuyến nghị:

1. Chỉ đưa các trường đã phân loại an toàn vào log event.
2. Không dùng `toString()` trên toàn bộ request/response/config object nếu object có credential.
3. Không dùng middleware HTTP debug ghi toàn bộ header/body trong production.
4. Không log biến môi trường của container, kể cả khi khởi động lỗi.
5. Kiểm thử redaction bằng **chuỗi giả** đặc biệt, không dùng token thật.
6. Tách quyền xem log production, lưu giữ theo thời hạn phù hợp, kiểm soát export.

### 4.3. Shell debug có thể in bí mật ra CI log

**Anti-pattern:**

~~~bash
# Không chạy với secret thật:
# set -x
# curl -H "Authorization: Bearer $PAYMENT_TOKEN" https://api.example.invalid/...
# env
# printenv
~~~

Khi bật `set -x` (xtrace), shell có thể in câu lệnh **sau khi mở rộng biến**, khiến token xuất hiện trong log. Một số lệnh chứa secret trong arguments còn có thể bị nhìn thấy qua process inspection/CI step metadata.

**Không nghĩ rằng `set +x` sau khi chạy là đủ**: giá trị có thể đã được ghi ra output trước đó. Tốt hơn:

- Không bật xtrace cho bước xử lý credential.
- Dùng input qua file descriptor/stdin hoặc cơ chế client/SDK phù hợp để tránh tham số dòng lệnh chứa secret, đồng thời kiểm soát cả nơi lưu file và cách tool log request.
- Tách bước lấy secret khỏi bước build/test thông thường theo quyền tối thiểu.
- Không in body/header raw của HTTP client trong verbose mode.
- Không đưa secret vào output variable hoặc summary được CI lưu lại.

### 4.4. Masking của CI không phải lá chắn tuyệt đối

Nền tảng CI có thể hỗ trợ đánh dấu giá trị bí mật để che trong log, nhưng masking thường có giới hạn:

- Token có thể bị chia nhỏ, encode, URL-encode hoặc base64 rồi in ra ở dạng khác.
- Một số công cụ in giá trị qua stack trace/exception trước khi bộ lọc nhận diện.
- Secret có thể xuất hiện trong artifact, cache hoặc file build **không nằm trong log**.
- Pipeline từ PR không tin cậy có thể thao túng steps hoặc cố gửi secret ra ngoài.
- Giá trị không được đăng ký đúng với cơ chế masking có thể lọt.

**Nguyên tắc tốt hơn là không phát tán giá trị ra output ngay từ đầu**, rồi mới dùng masking như tuyến phòng thủ bổ sung.

### 4.5. Secrets và môi trường CI

Một mô hình bảo mật:

| Vấn đề | Kiểm soát gợi ý |
| --- | --- |
| PR từ nguồn không tin cậy | Không cấp credential production vào job chạy code PR |
| Build image | Không đưa secret vào Dockerfile `ARG`/`ENV` hoặc layer/cache; dùng cơ chế secret mount của build tool khi cần |
| Deploy job | Tách quyền deploy, chỉ lấy credential tại bước cần thiết, hạn chế thời gian tồn tại |
| Registry authentication | Dùng identity ngắn hạn/OIDC workload identity nếu nền tảng hỗ trợ |
| Helm/template render | Không gửi rendered Secret vào stdout/log hoặc artifact công khai |
| CI artifact | Chỉ lưu output không nhạy cảm; giới hạn quyền truy cập và retention |
| Debug/re-run | Không bật verbose dump environment; kiểm soát ai được rerun với quyền secret |
| Runner | Dùng runner tin cậy, cô lập môi trường, dọn workspace theo chính sách |

### 4.6. Log của Kubernetes Pod cũng là nơi có thể rò rỉ

Khi ứng dụng tự in Secret vào stdout/stderr, lệnh:

~~~bash
kubectl -n demo logs deployment/payments-api
~~~

có thể **phát tán lại** bí mật đến terminal, log aggregator hoặc session recording. Vì vậy bảo vệ ở application logger phải là **mặc định**, không chỉ dặn SRE "đừng chạy kubectl logs".

Khi nghi ngờ logs chứa token, chỉ người có thẩm quyền nên truy cập, không copy log thô vào issue; dùng quy trình **redact trước khi chia sẻ**, với kiểm soát việc token có bị lộ ở nguồn log tập trung hay không.

## 5. Ngăn bí mật xuất hiện trong manifest được kết xuất

### 5.1. Source manifest và rendered manifest là hai bề mặt khác nhau

Giả sử Git chứa:

~~~yaml
api:
  image:
    repository: example.invalid/payments-api
    tag: "1.0.0"
  existingSecret: payments-runtime-credentials
~~~

Khi chart chỉ tham chiếu `existingSecret`, rendered Deployment có thể chỉ chứa tên:

~~~yaml
env:
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
~~~

**Đây là mẫu tốt:** Git và rendered Deployment **không mang giá trị token**. Secret được tạo và quản lý bằng một luồng độc lập.

Ngược lại, nếu chart có values:

~~~yaml
# ANTI-PATTERN — placeholder giả minh họa.
api:
  token: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

và template tạo:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-runtime-credentials
stringData:
  client-token: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

thì **rendered output** có thể chứa token rõ, ngay cả khi values được đưa vào Helm từ một nguồn không nằm trong Git. Đầu ra `helm template` hay `--dry-run --debug` có thể trở thành bề mặt rò rỉ.

### 5.2. Các công cụ kết xuất cần được coi là xử lý dữ liệu nhạy cảm

| Công cụ/luồng | Nguy cơ | Cách hạn chế |
| --- | --- | --- |
| **Helm template** | In Secret object/`stringData`/`data` vào stdout hoặc file kết xuất | Dùng tham chiếu existing Secret khi có thể; không in/bảo quản rendered secret công khai |
| **Helm dry-run/debug** | Có thể hiển thị manifest và values chứa credential | Chỉ dùng trong môi trường được kiểm soát; xác minh hành vi ẩn Secret theo phiên bản công cụ, không dựa vào che output duy nhất |
| **Kustomize build** | Có thể kết xuất Secret từ generator/literals/files | Không lưu source secret rõ trong repo; giới hạn artifact/output |
| **GitOps controller** | Có thể đọc manifests mã hóa, render/đồng bộ và ghi logs/sự kiện | Phân tách quyền decrypt, giữ key ngoài repo, giảm logs và access |
| **Terraform/Pulumi/SDK IaC** | Có thể chứa secret trong state/plan/logs | Dùng secret-sensitive features phù hợp, state encryption/ACL, không publish plan/state thô |
| **Support bundle** | Có thể thu thập manifest đã kết xuất hoặc object Secret | Thiết kế allowlist, redaction và review trước khi gửi |

**Cấu hình `noLog` hoặc tùy chọn hide-secret của một công cụ cụ thể không thay thế kiểm soát pipeline**; phiên bản khác nhau có thể hỗ trợ hoặc render khác nhau. Hãy kiểm thử hành vi thực tế bằng credential giả trong môi trường kiểm soát.

### 5.3. Đừng xuất toàn bộ release vào artifact khi chưa phân loại

Những thao tác dễ dẫn đến rủi ro:

~~~bash
# CẢNH BÁO: khi chart thực chứa Secret, output có thể nhạy cảm.
# helm template payments ./chart -f private-values.yaml
# helm install payments ./chart --dry-run --debug
# kubectl get all,secret,configmap -A -o yaml
~~~

Không chạy những lệnh này với credential thật rồi tải output lên chat/ticket. Lệnh `kubectl get all` **không bao gồm toàn bộ loại tài nguyên Kubernetes**, nhưng khi bạn **thêm `secret` vào danh sách**, output có thể chứa `Secret.data`.

Nên:

1. Render/kiểm thử trong job có quyền xem phù hợp.
2. Dùng **dummy values** cho preview công khai.
3. Không bật log toàn bộ rendered YAML ở CI.
4. Nếu cần lưu artifact render có nhạy cảm, mã hóa, giới hạn ACL/retention và tránh phân phối rộng.
5. Chỉ xuất bản bản tóm tắt an toàn: image digest, namespace, tên resource, loại thay đổi, kết quả policy/test và rollout status.

### 5.4. Encrypted manifests vẫn cần key management

Các giải pháp như **SOPS** hoặc **Sealed Secrets** có thể cho phép lưu payload đã mã hóa trong Git theo mô hình riêng; một số tổ chức dùng **External Secrets Operator** để đồng bộ giá trị từ secret manager ngoài cluster. Nhưng:

- Cần biết **ai giữ private key/KMS decrypt permission**.
- Không đưa key giải mã vào cùng repository.
- Bảo vệ log/debug/artifact ở **bước giải mã và render**.
- Phân quyền GitOps controller và môi trường triển khai theo namespace/cluster.
- Xử lý rotation/revocation của **credential thực**, không chỉ thay ciphertext.
- Theo dõi lifecycle của Secret được sync vào Kubernetes nếu cơ chế có tạo Secret nội bộ.

**Encrypted-at-rest-in-Git không đồng nghĩa an toàn sau khi giải mã**. Một pipeline có thể lưu ciphertext an toàn, nhưng vẫn rò rỉ plaintext trong lệnh debug hoặc support bundle.

### 5.5. Tránh secret trong metadata

**Annotations, labels, tên Pod/Secret, ConfigMap và thông tin release** thường được in trong `kubectl describe`, audit/event, dashboards hoặc monitoring. Không đặt token/credential vào:

- `metadata.annotations["token"]` hay `labels["password"]`.
- Tên Secret/Pod chứa toàn bộ identifier có quyền truy cập.
- Checksum được tạo từ secret quá ngắn/dễ đoán rồi chia sẻ công khai như một "hash bảo mật".
- Docker image labels hoặc Helm release notes tự động.

Nếu cần biết version cấu hình, dùng **opaque revision ID** được cấp riêng, không tiết lộ nội dung hoặc hash của secret độ entropy thấp.

## 6. Chẩn đoán Kubernetes mà không in Secret ra màn hình

### 6.1. Nguyên tắc "metadata trước, nội dung không"

Khi một Pod báo `CreateContainerConfigError` do thiếu Secret, thường **không cần đọc giá trị token** để chẩn đoán. Bạn cần trả lời:

1. Pod đang dùng đúng cluster/namespace không?
2. Secret **có tồn tại** và đúng tên không?
3. Key được tham chiếu **có tồn tại** không?
4. Pod/Deployment tham chiếu đúng `secretKeyRef` hoặc volume chưa?
5. Events có lỗi mount/key/permission nào?
6. ServiceAccount, admission, CSI/external controller có hoạt động đúng không?

Các câu này thường có thể trả lời từ **metadata, Pod spec, Events và controller status**.

### 6.2. Những lệnh nên tránh đưa output vào ticket

~~~bash
# DỄ LÀM LỘ DỮ LIỆU — không chạy rồi chia sẻ output:
# kubectl -n demo get secret payments-runtime-credentials -o yaml
# kubectl -n demo get secret payments-runtime-credentials -o json
# kubectl -n demo get secret payments-runtime-credentials \
#   -o jsonpath='{.data.client-token}'
# kubectl -n demo exec pod/payments-api-xyz -- env
# kubectl -n demo exec pod/payments-api-xyz -- printenv
# kubectl -n demo exec pod/payments-api-xyz -- cat /var/run/secrets/.../token
~~~

**Base64 trong output vẫn là dữ liệu bí mật.** Copy nó vào ticket/Slack/chat là một lần phát tán có thể khai thác được.

Ngoài ra, `kubectl get secret -o yaml` có thể hiển thị annotations/metadata. Không dùng nó làm bước chẩn đoán mặc định chỉ để kiểm tra "Secret tồn tại không".

### 6.3. Các lệnh kiểm tra tương đối an toàn

Trong namespace `demo`, tên Secret `payments-runtime-credentials`:

~~~bash
# Xác định context và namespace.
kubectl config current-context
kubectl get namespace demo

# Kiểm tra Secret có tồn tại, không xuất trường data.
kubectl -n demo get secret payments-runtime-credentials \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# Xác minh tên Deployment, số replica và trạng thái; không lấy Secret.data.
kubectl -n demo get deployment payments-api
kubectl -n demo get pods -l app=payments-api -o wide

# Xem các điều kiện/Events của một Pod cụ thể.
kubectl -n demo describe pod TEN_POD
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

**Nhắc lại:** `describe pod` có thể chứa image, biến môi trường khai báo trực tiếp và thông tin metadata; trong môi trường thật cần **review/redact output** trước khi chia sẻ. Nó không an toàn tuyệt đối nếu Pod spec đã chứa credential rõ trong `env.value`.

### 6.4. Kiểm tra key có tồn tại mà không xuất value

Trong một số tình huống, `kubectl describe secret` hiển thị **tên key và số byte**, không hiển thị giá trị `data` như `get secret -o yaml`. Tuy vậy, metadata/tên key vẫn có thể nhạy cảm, output thay đổi theo phiên bản và chính sách. Chỉ sử dụng trong terminal tin cậy, không chia sẻ trực tiếp.

Phương án khác là API truy vấn có **JSONPath giới hạn đúng tên trường**:

~~~bash
# Chỉ xuất tên Secret và type.
kubectl -n demo get secret payments-runtime-credentials \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\n"}'
~~~

Để xác minh một key bắt buộc có tồn tại **mà không in value**, một script có quyền đọc Secret có thể kiểm tra sự hiện diện trong `data` và chỉ trả `present/absent`. **Không in object/giá trị trong lỗi, không log raw API response.** Script phải được kiểm thử và review, không nên ứng biến bằng `kubectl get secret -o json` rồi copy raw JSON vào công cụ phân tích bên ngoài.

### 6.5. Kiểm tra references trong Pod spec

~~~bash
kubectl -n demo get deployment payments-api -o yaml
kubectl -n demo describe pod TEN_POD
~~~

**Chỉ xem hoặc chia sẻ nếu đã xác minh manifest không nhúng secret rõ**. Một Deployment tham chiếu Secret bằng:

~~~yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
~~~

thường cho biết **tên** mà không hiện giá trị. Nhưng nếu Deployment dùng:

~~~yaml
# ANTI-PATTERN — giá trị giả; không áp dụng với secret thật.
env:
  - name: PAYMENT_API_TOKEN
    value: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

thì `get deployment -o yaml` đã chứa dữ liệu rõ và có thể lộ trong support bundle.

### 6.6. Lỗi phổ biến khi Secret thiếu

| Triệu chứng | Nguyên nhân có thể | Chẩn đoán không cần xem value |
| --- | --- | --- |
| `CreateContainerConfigError` | `secretKeyRef` trỏ Secret/key không tồn tại | `describe pod`, Events, metadata Secret, tham chiếu Pod |
| `FailedMount` | Secret volume không có, items key sai, driver CSI lỗi | Pod Events, tên Secret, volume spec, CSI controller status |
| `ImagePullBackOff` | Registry credential/`imagePullSecret` sai hoặc image thiếu | Pod Events, tên `imagePullSecrets`, registry permissions; tránh in docker config |
| App Running nhưng HTTP 401/403 | Secret có thể sai/hết hạn/không đúng scope | Provider error code, config revision, credential ID không nhạy cảm, rotation history |
| Pod mới nhận token, Pod cũ không | Env snapshot hoặc reload khác nhau | Pod UID, rollout history, Secret revision metadata (nếu được phép) |
| `kubectl get secret` bị Forbidden | RBAC không cho đọc Secret | `kubectl auth can-i get secrets`, liên hệ owner có thẩm quyền |
| Key tồn tại nhưng app không thấy | Tên env, mountPath, permissions, app config | Pod spec, redacted app logs, file existence/permissions không đọc nội dung |

**Không cần đưa token thật vào log để chứng minh authentication failure.** Provider thường có mã lỗi hoặc request ID giúp đối chiếu tại hệ thống sở hữu credential.

### 6.7. `kubectl exec`/`debug` là quyền mạnh

Người có quyền `exec` vào container mang credential có thể xem:

- Biến môi trường của tiến trình trong phạm vi quyền OS.
- File Secret đã mount.
- Một số process metadata/crash dump/cache nếu có quyền.

Ephemeral debug container cũng cần được quản trị vì nó có thể tăng khả năng quan sát/tác động trong Pod theo cấu hình/runtime. **Không cài công cụ debug bừa vào Pod production** hoặc chuyển file Secret ra ngoài để "kiểm tra nhanh".

Khi cần debug, ưu tiên:

1. Status/Events an toàn.
2. Telemetry có redaction.
3. Kiểm tra existence, size, quyền và hash revision **không phái sinh trực tiếp từ secret yếu**.
4. Quy trình break-glass có audit và thời hạn khi thật sự phải xem dữ liệu.

## 7. Secret khi đi vào Pod: env, volume và các đường rò rỉ còn lại

### 7.1. Truyền một key qua env

~~~yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
        optional: false
~~~

**Ưu điểm:** đơn giản với ứng dụng dùng environment. **Rủi ro:** ứng dụng có thể in environment, thư viện debug có thể chụp config, child process kế thừa env, thao tác `exec env` có thể tiết lộ giá trị. Env được nạp khi **container khởi tạo**; đổi Secret không cập nhật environment của tiến trình đang chạy.

### 7.2. Dùng `envFrom.secretRef`

~~~yaml
envFrom:
  - prefix: AUTH_
    secretRef:
      name: payments-runtime-credentials
~~~

Điều này có thể đưa **nhiều key** Secret thành environment variables. Chỉ nên dùng nếu ứng dụng thực sự cần bộ key đó. `envFrom` quá rộng làm tăng số credential mà container có thể đọc và in nhầm. Khi một tên key không hợp lệ làm biến môi trường theo quy tắc runtime, Pod có thể báo Event hoặc bỏ qua key; cần kiểm tra hướng dẫn phiên bản cluster.

**Ưu tiên chọn đúng key bằng `secretKeyRef`** khi chỉ cần một hay hai credential, thay vì inject toàn bộ Secret.

### 7.3. Mount Secret làm file

~~~yaml
spec:
  containers:
    - name: api
      image: example.invalid/payments-api:v1
      volumeMounts:
        - name: runtime-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: runtime-credential
      secret:
        secretName: payments-runtime-credentials
        items:
          - key: client-token
            path: client-token
~~~

Container có thể đọc file `/run/credentials/client-token` theo quyền được cấp. Cách này:

- Tránh phải đưa secret vào **environment** khi SDK/app hỗ trợ đọc file.
- Cho phép giới hạn key bằng `items`.
- Dễ phân quyền file và giới hạn mount vào đúng container cần thiết.
- Nhưng **không chống được** một tiến trình/attacker trong container có quyền đọc file; credential vẫn tồn tại tại runtime.

**Không ghi nội dung file ra stdout/stderr**, không gửi nó theo `kubectl cp` hoặc đính kèm support bundle nếu không có nhu cầu và quyền phù hợp.

### 7.4. Cập nhật Secret và `subPath`

Secret volume mount thông thường có thể được kubelet cập nhật sau một khoảng trễ khi Secret thay đổi. Ứng dụng phải **đọc lại/reload**, và không có cam kết cập nhật tức thì. Secret volume được mount qua `subPath` **không nhận các cập nhật tự động** theo cùng cách.

Ngược lại, env từ `secretKeyRef`/`envFrom` là snapshot tại lúc tạo container. Một quy trình rotation đáng tin phải xác nhận:

1. Credential mới đã có tại nguồn cấp.
2. Secret object/volume/env được cập nhật theo đường đi của ứng dụng.
3. Ứng dụng đã **thực sự dùng** credential mới.
4. Credential cũ được thu hồi theo thời điểm bảo đảm không gây gián đoạn không cần thiết.

### 7.5. Image pull credentials cũng là Secret

Khi dùng `imagePullSecrets`, token registry có thể được Kubernetes dùng để kéo image. Nó không nhất thiết xuất hiện trong env của container ứng dụng, nhưng vẫn là credential và cần:

- Quyền registry hẹp.
- Rotation theo provider.
- Namespace và ServiceAccount/Pod reference đúng.
- Không xuất `.dockerconfigjson` ra log/manifest render.
- Không dùng Docker login làm để lộ password trên dòng lệnh hoặc cache không bảo vệ.

### 7.6. Secret không phải lựa chọn duy nhất

Đối với ứng dụng chạy trong cloud, có thể dùng **workload identity/federation** để lấy quyền truy cập ngắn hạn theo danh tính workload thay cho secret tĩnh lưu trong Kubernetes, nếu dịch vụ/SDK hỗ trợ. Một số hệ thống dùng Secret Store CSI driver hoặc external secret controller để phân phối credential từ vault/secret manager.

**Những cách này giảm chỗ lưu credential lâu dài nhưng không loại bỏ hoàn toàn bí mật/runtime credentials.** Quyền identity, token được cấp, CSI mounts và application logs vẫn cần bảo vệ.

## 8. CI/GitOps an toàn: tham chiếu + cấp quyền ngoài repository

### 8.1. Kiến trúc mục tiêu

~~~mermaid
flowchart LR
    G["Git: Deployment, Secret name/key, policy"] --> CD["GitOps / CI có quyền hạn tối thiểu"]
    SM["Secret manager: credential thật"] --> SC["Secret sync / CSI / workload identity"]
    SC --> KS["Kubernetes Secret hoặc runtime mount"]
    CD --> DP["Deployment Pod template chỉ chứa reference"]
    DP --> PO["Pod mới"]
    KS --> PO
    PO --> APP["Ứng dụng dùng credential"]
    PO -. "Không log value" .-> L["Telemetry chỉ có metadata/redaction"]
~~~

**Nguyên tắc:** Giá trị thật không cần nằm trong Git, Helm values hoặc rendered Deployment, nếu ứng dụng chỉ tham chiếu một Secret được cấp độc lập.

### 8.2. External Secret tham chiếu nguồn ngoài

Một số tổ chức dùng một custom resource kiểu **ExternalSecret** để mô tả:

- Tên Secret sẽ được tạo trong namespace.
- Secret store/provider được phép đọc.
- Tên/định danh key trong secret manager.
- Quy tắc đồng bộ và thời gian refresh.

**Không có một YAML ExternalSecret duy nhất phù hợp mọi cluster:** CRD, API version, provider, policy và auth phụ thuộc operator đã cài. Không tự apply CRD giả vào production. Hãy xác minh schema bằng `kubectl api-resources`/`kubectl explain` hoặc tài liệu của operator đang dùng.

Điều quan trọng để chống rò rỉ là object GitOps thường chỉ chứa **reference tới remote key**, trong khi controller có danh tính được cấp phép và đồng bộ giá trị trực tiếp tới đích. Remote key name có thể tiết lộ metadata và vẫn cần review, nhưng không phải credential.

### 8.3. Hợp đồng triển khai theo thứ tự

| Giai đoạn | Điều kiện cần xác minh | Nguy cơ nếu bỏ qua |
| --- | --- | --- |
| Trước build | Repo/PR không chứa credential rõ | Secret vào Git history |
| Build | Không copy secret vào image/layer/cache | Credential tồn tại trong image registry |
| Render | Chart/Kustomize chỉ kết xuất references, không in plaintext | Secret trong build log/artifact |
| Provision | Secret manager/sync/identity cấp quyền đúng namespace | Pod lỗi hoặc controller quá quyền |
| Deploy | Pod tham chiếu đúng Secret name/key, không in value | Lỗi `CreateContainerConfigError` hoặc lộ dữ liệu |
| Observe | Logs/metrics chỉ có metadata, redaction được kiểm thử | Token lọt vào logging backend |
| Rotate | App nhận credential mới, old credential được revoke | Outage hoặc token cũ vẫn dùng được |

### 8.4. GitOps có thể làm thay đổi quay lại

Nếu bạn tạo hoặc chỉnh Secret/Deployment bằng `kubectl` trực tiếp nhưng GitOps controller đang quản lý chúng, thay đổi có thể bị reconcile về trạng thái trong Git. Trước khi sửa:

1. Xác định **source of truth** và owner.
2. Cập nhật reference/remote secret tại đúng hệ thống.
3. Kiểm tra quyền decrypt/sync.
4. Đảm bảo các Pod mới/reload nhận đúng version.
5. Giám sát health của ứng dụng và khả năng xác thực với backend.

**Không lặp đi lặp lại lệnh sửa tay Secret** để chạy đua với GitOps. Điều này vừa khó audit vừa dễ dẫn đến lỗi rotation.

## 9. Bảo vệ audit logs, support bundles và công cụ chẩn đoán

### 9.1. Kubernetes audit có thể chứa request/response body

Kubernetes audit policy có các cấp ghi nhận khác nhau. Ở mức ghi **nội dung request/response** như `RequestResponse`, thao tác tạo/cập nhật/đọc Secret có thể dẫn tới việc log chứa dữ liệu Secret, tùy audit policy, pipeline và các thành phần liên quan.

**Không giả định "đã dùng Secret nên audit log chỉ thấy tên"**. Với object nhạy cảm:

- Xây audit policy giảm thiểu hoặc loại trừ **request/response body** cho Secrets theo yêu cầu và khả năng nền tảng.
- Bảo vệ quyền xem audit backend, thời gian lưu, encryption và truy xuất.
- Cân bằng nhu cầu điều tra `ai đã làm gì` với việc không thu thập credential.
- Kiểm tra admission/webhook/proxy có log object thô hay không.

Ở managed Kubernetes, mức truy cập và policy audit có thể do provider quản lý; cần kiểm tra cấu hình được tổ chức hỗ trợ thay vì suy đoán.

### 9.2. Events không phải nơi để ghi token

Kubernetes Events thường dùng để báo lỗi schedule, image, mount, probe, RBAC... Không nên đưa dữ liệu mật vào:

- Message của Events tự tạo từ operator/controller.
- Annotation/label được bộ công cụ chẩn đoán thu thập.
- Logs của webhook, controller, CSI/secret sync.
- Thông báo lỗi trả về cho client khi Secret resolution thất bại.

Thông báo tốt chỉ cho biết: `secretRef missing`, `key not found`, `permission denied`, `provider authentication failed` và **định danh correlation an toàn**; không in giá trị secret.

### 9.3. Support bundle cần allowlist rõ

Một bộ chẩn đoán Kubernetes có thể gồm:

- `kubectl describe nodes/pods`.
- Pod/deployment manifests.
- Controller logs.
- Container logs.
- Events.
- Configuration snapshots.
- `kubectl get ... -A -o yaml`.

Nếu công cụ tự thu thập **Secrets, config values, environment, raw HTTP headers, database URLs hoặc crash dumps**, bundle có thể là một kho credential. Trước khi gửi bundle cho vendor:

1. Dùng bộ thu thập **allowlist** loại resource `Secret` và trường dữ liệu nhạy cảm.
2. Redact thông tin từ Pod spec nếu `env.value` có token rõ.
3. Kiểm tra cả logs, annotations và embedded manifests.
4. Chỉ lưu file trong nơi bảo vệ, với retention ngắn và người nhận xác định.
5. Có người review nội dung đã redact trước khi export.
6. Nếu phát hiện Secret đã lộ trong bundle, xử lý như incident và thu hồi credential tương ứng.

### 9.4. Không dùng hash thô của password yếu để "ẩn" password

Một số người muốn thay secret bằng `SHA-256(secret)` rồi in hash để so sánh phiên bản. Với mật khẩu/secret có entropy thấp hoặc format dễ đoán, hash công khai có thể hỗ trợ **tấn công đoán giá trị offline**. Hơn nữa hash cố định có thể liên kết các lần dùng cùng secret.

Nếu cần theo dõi cấu hình đã thay đổi hay chưa, hãy dùng:

- **Version ID** của secret manager, không chứa giá trị.
- Deployment revision/Pod template annotation **không phái sinh trực tiếp từ secret yếu**.
- Metadata thời gian/actor/rotation event được kiểm soát.
- Chỉ số `credential_active_version` giả lập bằng ID không nhạy cảm do hệ thống cấp.

Không in checksum thô của credential thật vào public metric để "tránh in plaintext".

## 10. Ứng phó khi phát hiện bí mật đã xuất hiện ở bề mặt không được phép

### 10.1. Đầu tiên: giảm thời gian credential còn có hiệu lực

Giả sử một người phát hiện bearer token thật trong CI log. **Không copy token vào ticket** để minh họa; thay bằng tên credential, khoảng thời gian và vị trí được bảo vệ.

Ưu tiên:

1. **Thông báo đội security/on-call và owner** của credential theo kênh sự cố được phê duyệt.
2. Xác định token có quyền gì, TTL bao lâu, nguồn cấp nào và các hệ thống bị ảnh hưởng.
3. **Revoke/disable/rotate** credential theo mức độ khẩn cấp và runbook ứng dụng; phối hợp để tránh outage không cần thiết.
4. Thu hẹp ACL và truy cập đối với log/artifact/repo đang chứa giá trị, hạn chế bản copy mới.
5. Xem audit/provider activity để phát hiện dấu hiệu lạm dụng.
6. Triển khai credential mới qua kênh an toàn, quan sát health và backend auth.
7. Dọn nội dung bị lộ ở Git history/artifact/log/bundle theo chính sách, nhưng **không coi dọn là thay thế revoke**.

### 10.2. Phân loại phạm vi phơi nhiễm

| Nơi phát hiện | Cần kiểm tra thêm | Điều không nên làm |
| --- | --- | --- |
| Git commit/PR | Branch/tag/fork/clone/mirror, CI đã chạy theo commit, commit history | Chỉ tạo commit xóa dòng rồi tuyên bố an toàn |
| CI log | Quyền xem job, artifact/cache, runner, debug/xtrace, retention | Chụp màn hình log chứa token gửi chat nhóm |
| Rendered manifest | Helm/Kustomize output, artifact, release record, GitOps logs | Đưa toàn bộ `helm template` vào issue |
| Pod log | Aggregation backend, export/dashboards, log retention, logger code | Tiếp tục bật debug để tái hiện bằng token thật |
| `kubectl` output | Terminal recording, screen share, clipboard, shell history, ticket | Copy `Secret.data` vào công cụ phân tích công khai |
| Support bundle | File được gửi cho ai, bản backup của vendor, link chia sẻ | Giả định bundle an toàn vì tạo bởi tool nội bộ |
| Image layer | Registry, build cache, mirrors, deployed digests | Chỉ sửa Dockerfile mà không rotate và làm sạch artifact |

### 10.3. Không gây thêm rò rỉ trong quá trình điều tra

Một mẫu báo cáo sự cố **không chứa giá trị secret**:

~~~text
Incident: SEC-TRAINING-001
Detected at: 2026-11-29T00:00:00Z (ví dụ minh họa)
Exposure surface: CI job log, deployment pipeline
Affected credential: payment-provider-token / version-id-17
Value: [NOT RECORDED]
Scope: namespace demo, deployment payments-api
Credential status: revoked; new version provisioned
Evidence location: restricted incident record
Downstream check: no unauthorized request found within available telemetry
Remediation: removed debug echo, added scanner and protected logs
Next verification: post-rotation auth success and no recurrence
~~~

**Khi chưa có bằng chứng**, không điền `no unauthorized request found` như một khẳng định đã điều tra xong; dùng trạng thái `under investigation` hoặc nêu giới hạn telemetry. Mẫu trên là dữ liệu giả chỉ để minh họa cấu trúc báo cáo.

### 10.4. Xóa log hoặc rewrite history có giới hạn

Xóa một file ở Git branch hiện tại có thể giảm nguy cơ cho người mới clone snapshot, nhưng **lịch sử cũ, forks, caches và mirrors** vẫn tồn tại. Rewriting history có thể tác động tới clone, commit references, PR, tags và audit chain; thực hiện theo quy trình security/repository admin.

Tương tự, yêu cầu nhà cung cấp log xóa bản chứa secret có thể cần thời gian và có bản sao backup/retention không xóa được ngay. **Chính sách ứng phó phải giả định giá trị đã rò có thể đã được sao chép**.

### 10.5. Rotation không chỉ là thay Secret object

Một quy trình rotation đúng cần phối hợp:

~~~text
Tạo credential mới tại provider
     ↓
Phân phối vào Secret manager/Kubernetes đúng namespace
     ↓
Ứng dụng reload file hoặc rollout Pod mới nhận env
     ↓
Kiểm tra ứng dụng dùng credential mới thành công
     ↓
Thu hồi credential cũ theo runbook/scope/phụ thuộc
     ↓
Giám sát lỗi auth, backlog, retries và access audit
~~~

Trong incident nghiêm trọng, **revoke credential cũ ngay** có thể quan trọng hơn việc bảo toàn không gián đoạn; quyết định phải theo playbook/risk owner. Nếu hệ thống hỗ trợ giai đoạn **dual credential** an toàn, có thể dùng để chuyển tiếp không gián đoạn, nhưng không kéo dài vô hạn token cũ đã lộ.

## 11. Thực hành lab: triển khai chỉ bằng tham chiếu và chẩn đoán không lộ token

Lab **không dùng credential thật** và **không yêu cầu truy cập provider bên ngoài**. Bạn sẽ tạo một Secret từ file local chứa **chuỗi đào tạo vô hiệu**, tham chiếu nó trong một Pod, chỉ xác minh **biến có tồn tại** (không in giá trị), kiểm tra lỗi khi key thiếu và dọn đúng tài nguyên.

### 11.1. Điều kiện và phạm vi

- Cluster lab, namespace `demo` đã được cấp phép sử dụng, quyền tạo Pod/Secret và đọc trạng thái.
- Đã xác nhận kubeconfig/context trước mọi thao tác.
- Không có Secret/Pod trùng tên được người khác sở hữu.
- Lab dùng image BusyBox từ registry được cho phép; có thể cần điều chỉnh theo Pod Security Standards của tổ chức.
- Không dùng môi trường production; không dùng token sandbox còn hiệu lực.

### 11.2. Manifest Pod chỉ chứa Secret reference

Lưu thành `secret-safe-demo.yaml`; đây là manifest **có thể lưu trong Git của lab** vì chỉ chứa reference và lệnh kiểm tra độ dài:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-safe-demo
  namespace: demo
  labels:
    app: secret-safe-demo
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: verifier
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ -n "$DEMO_TOKEN" ]; then
            echo "credential present; value intentionally suppressed"
          else
            echo "credential absent"
            exit 1
          fi
          exec sleep 3600
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-safe-credential
              key: demo-token
              optional: false
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Mục tiêu code:** chỉ kiểm tra "có giá trị hay không" và in `credential present`, **không bao giờ in `$DEMO_TOKEN`**. Đây là kiểm tra sự hiện diện, **không xác nhận token hợp lệ về mặt nghiệp vụ**.

### 11.3. Tạo Secret chứa chuỗi giả ngoài manifest

Trong shell local dành cho lab (ví dụ Bash) và namespace được phép:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo

# Tạo file tạm ngoài Git bằng chuỗi giả, KHÔNG có quyền truy cập thật.
umask 077
printf '%s' 'TRAINING_ONLY_NO_REAL_PERMISSION' > ./demo-token-local.txt
chmod 600 ./demo-token-local.txt

# Chỉ làm với namespace lab; tạo Secret từ file không in nội dung.
kubectl -n demo create secret generic demo-safe-credential \
  --from-file=demo-token=./demo-token-local.txt

# Xác minh chỉ metadata (không -o yaml).
kubectl -n demo get secret demo-safe-credential \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
~~~

**Cảnh báo:** đường file `./demo-token-local.txt` phải ở **thư mục lab nằm ngoài repository Git** nếu bạn có thể. Trước khi chạy, kiểm tra không có file cùng tên cần giữ. Chuỗi trong ví dụ là dummy; **đừng thay bằng token thật để luyện tập**. Để thao tác với secret thật, hãy dùng secret manager hoặc quy trình cấp quyền được phê duyệt; không đặt credential thực trong shell command/history.

File demo local có thể là bản sao trên disk; khi hoàn thành lab hãy dọn theo quy trình local. Không sao chép file đó vào Git hoặc upload như artifact.

### 11.4. Tạo Pod và quan sát an toàn

~~~bash
kubectl apply -f secret-safe-demo.yaml
kubectl -n demo wait --for=condition=Ready pod/secret-safe-demo --timeout=120s

kubectl -n demo get pod secret-safe-demo -o wide
kubectl -n demo describe pod secret-safe-demo
kubectl -n demo logs pod/secret-safe-demo -c verifier --tail=10
~~~

Log kỳ vọng:

~~~text
credential present; value intentionally suppressed
~~~

Bạn **không cần** chạy:

~~~bash
# KHÔNG CHẠY / KHÔNG CHIA SẺ:
# kubectl -n demo exec secret-safe-demo -- printenv DEMO_TOKEN
# kubectl -n demo get secret demo-safe-credential -o yaml
~~~

Các lệnh này có thể làm xuất giá trị, dù trong lab chỉ là chuỗi giả. Mục tiêu là luyện thói quen **không cần xem value vẫn điều tra được**.

### 11.5. Mô phỏng tham chiếu key không tồn tại

**Không chỉnh Pod live để thay key**: nhiều trường của Pod spec không cho sửa trực tiếp. Nếu muốn thử lỗi, hãy tạo **bản Pod thứ hai** với tên `secret-missing-demo` và đổi key:

~~~yaml
metadata:
  name: secret-missing-demo
spec:
  containers:
    - name: verifier
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-safe-credential
              key: intentionally-missing-key
              optional: false
~~~

Đoạn trên là **trích đoạn hướng dẫn thay đổi so với manifest đầy đủ**; giữ các trường còn lại theo mẫu gốc trong file lab riêng `secret-missing-demo.yaml`.

Sau đó:

~~~bash
kubectl apply -f secret-missing-demo.yaml
kubectl -n demo get pod secret-missing-demo
kubectl -n demo describe pod secret-missing-demo
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Kỳ vọng Pod có thể bị kẹt `CreateContainerConfigError` vì key bắt buộc không tồn tại. **Events và reference tên key thường đủ để giải thích**, không cần giải mã/print giá trị Secret.

### 11.6. Dọn đúng tài nguyên lab

~~~bash
# Chỉ xóa hai Pod lab và một Secret giả do chính bạn đã tạo.
kubectl -n demo delete pod secret-safe-demo secret-missing-demo --ignore-not-found
kubectl -n demo delete secret demo-safe-credential --ignore-not-found

# Kiểm tra metadata của tài nguyên lab.
kubectl -n demo get pods -l app=secret-safe-demo
~~~

Đối với **file local giả** `demo-token-local.txt`, hãy kiểm tra lại đúng path và nội dung là chuỗi lab trước khi xóa thủ công. Xóa file local thông thường **không đảm bảo xóa vật lý tuyệt đối** khỏi mọi filesystem/backup; đó cũng là lý do bài lab không dùng secret thật.

Không xóa namespace `demo` nếu namespace dùng chung; không chạy `kubectl delete secrets --all -A` hoặc dọn những Secret không do bạn sở hữu.

## 12. Case study: token bị in ra khi Helm dry-run

### 12.1. Bối cảnh

Một nhóm triển khai `billing-api` bằng Helm. Repository không chứa token thật, nhưng pipeline lấy token từ secret manager rồi truyền vào chart để chart render Kubernetes Secret. Một thành viên bật `--dry-run --debug` để điều tra lỗi deploy. Bản render và debug output được ghi vào CI log có nhiều người xem.

~~~text
Git repo: chart không chứa token
     ↓
CI lấy token thật
     ↓
Helm values chứa token tại runtime
     ↓
Helm render Secret object
     ↓
CI --debug in rendered manifest
     ↓
Credential xuất hiện trong CI log/artifact
~~~

**Tại sao đây vẫn là sự cố?** Không commit token vào Git là một biện pháp đúng, nhưng **đường render/log** tạo ra bản sao plaintext hoặc base64 ở bề mặt không được phép. Base64 vẫn có thể giải mã.

### 12.2. Cách điều tra mà không lặp lại rò rỉ

Thay vì chạy lại pipeline với token thật để lấy bằng chứng:

1. Xác định job ID, thời điểm, release, runner và người có quyền xem log.
2. **Không dán đoạn log có token** vào ticket.
3. Làm việc với owner credential để thu hồi/xoay vòng.
4. Dùng **dummy token** trong môi trường kiểm soát để tái hiện xem chart và flags có in Secret không.
5. Kiểm tra Helm template/values path, logging settings và loại artifact được CI giữ.
6. Thay thiết kế chart sang `existingSecret` hoặc cơ chế tham chiếu secret ngoài để pipeline không cần cầm plaintext.
7. Chặn log raw rendered manifest trong CI, bảo vệ debug mode và thêm policy scan/redaction.
8. Kiểm tra rollout của `billing-api` với credential mới và xem backend auth metrics.

### 12.3. Thiết kế mới đề xuất

~~~yaml
# values.yaml — dữ liệu tham chiếu không nhúng credential.
api:
  existingSecret:
    name: billing-api-credential
    key: access-token
~~~

~~~yaml
# Deployment template đã render — chỉ có Secret reference.
env:
  - name: BILLING_ACCESS_TOKEN
    valueFrom:
      secretKeyRef:
        name: billing-api-credential
        key: access-token
~~~

Secret `billing-api-credential` được cấp bởi secret manager/sync/workload-identity theo quy trình cluster. CI có thể kiểm tra **object existence, quyền, reference name và readiness**, không cần đưa token vào rendered YAML.

**Điều vẫn còn phải bảo vệ:** quyền của secret-sync controller, Kubernetes Secret object, Pod runtime, ứng dụng logger, audit policies, rotation và quyền truy cập logs.

## 13. Bài tập tự kiểm tra

### Bài tập 1 — Base64 có an toàn trong Git không?

Một người viết Kubernetes Secret YAML có `data.api-key` chứa chuỗi base64 của API token thật rồi commit vào repository private. Có an toàn vì không có plaintext không?

**Gợi ý đáp án:** **Không.** Base64 là encoding có thể đảo ngược. Người đọc YAML có thể giải mã; Git history/PR/cache cũng có thể lưu lâu dài. Phải revoke/rotate token nếu đã commit.

### Bài tập 2 — `.gitignore` sau khi file đã track

File `private-values.yaml` đã được commit năm lần. Sau đó nhóm thêm nó vào `.gitignore`. Những commit cũ có tự mất không?

**Gợi ý đáp án:** Không. Ignore không xóa lịch sử hay chắc chắn dừng track file đã được commit. Phải xử lý exposure, revoke credential và cleanup theo quy trình repository.

### Bài tập 3 — Secret không trong Git nhưng trong CI log

CI lấy token từ vault rồi truyền vào Helm template; `helm --dry-run --debug` in Secret value. Repo được quét sạch. Có được coi là an toàn không?

**Gợi ý đáp án:** Không. Credential bị lộ qua log/render. Cần revoke/rotate, hạn chế ACL/log retention, thay chart sang reference/giảm output và kiểm tra toàn pipeline.

### Bài tập 4 — Chẩn đoán thiếu key

Pod có `secretKeyRef.key: oauth-client-secret` nhưng bị `CreateContainerConfigError`. Có cần chạy `kubectl get secret -o yaml` để xem value?

**Gợi ý đáp án:** Thường không. Đọc `describe pod`, Events, Pod reference và metadata/tên key của Secret bằng cách không in `data`; xác định sai tên, key hay namespace.

### Bài tập 5 — Env không đổi sau rotation

Secret token được cập nhật, nhưng Pod đang chạy vẫn dùng giá trị cũ trong `PAYMENT_API_TOKEN`. Tại sao?

**Gợi ý đáp án:** Environment là snapshot lúc container khởi tạo. Cần cơ chế tạo container/Pod mới qua rollout phù hợp và xác nhận ứng dụng nhận credential mới trước khi revoke theo runbook.

### Bài tập 6 — Secret volume và `subPath`

Một Pod mount file Secret bằng `subPath`. Secret manager đồng bộ giá trị mới vào Kubernetes Secret, nhưng file trong Pod vẫn cũ. Có bất thường không?

**Gợi ý đáp án:** Đây có thể là hành vi dự kiến vì `subPath` không nhận cập nhật projection tự động. Dùng mount thông thường + reload hoặc rollout, tùy ứng dụng.

### Bài tập 7 — RBAC `get secrets` bị từ chối

Một developer không có quyền `get secrets` nhưng có thể tạo/exec vào Pod trong namespace chứa Secret. Có thể khẳng định họ không thể đọc Secret không?

**Gợi ý đáp án:** Không. Pod có thể mount Secret nếu admission/policy cho phép; quyền tạo/exec workload cũng là đường tiếp cận. Cần RBAC và admission cho toàn bộ nhóm hành động liên quan.

### Bài tập 8 — Log request body

Logger ghi toàn bộ HTTP request body để debug thanh toán. Body có `card_token` và `client_secret`. Masking của CI có đủ không?

**Gợi ý đáp án:** Không. Log runtime có thể đi tới aggregator/ticket, CI masking không nhất thiết áp dụng. Dùng allowlist, không log body nhạy cảm, redaction được kiểm thử và chính sách truy cập/retention.

### Bài tập 9 — Rendered manifest artifact

Pipeline lưu output `helm template` thành artifact cho mọi developer tải, còn chart sinh `kind: Secret` với dữ liệu thật. Rủi ro là gì?

**Gợi ý đáp án:** Artifact chứa secret rõ hoặc base64 có thể giải mã. Không export/public render chứa credential; dùng dummy preview, existingSecret, giới hạn ACL/retention và xử lý incident nếu đã lưu.

### Bài tập 10 — Hash secret làm fingerprint

Để tránh in password, nhóm log SHA-256 của mật khẩu 6 ký tự. Có an toàn không?

**Gợi ý đáp án:** Không nên. Password entropy thấp có thể bị đoán offline từ hash; còn có nguy cơ liên kết các lần sử dụng. Dùng version ID độc lập do hệ thống cấp hoặc metadata an toàn.

### Bài tập 11 — Audit ở mức RequestResponse

Cluster bật audit policy ghi cả request/response body khi người dùng tạo/đọc Secret. Điều gì cần thay đổi?

**Gợi ý đáp án:** Xem policy để giảm hoặc loại trừ việc ghi Secret body, bảo vệ audit backend, retention và quyền xem; vẫn giữ thông tin đủ để điều tra actor/action theo yêu cầu an ninh.

### Bài tập 12 — Quy trình xử lý token đã lộ

Bạn phát hiện token thật trong Git history. Có nên rewrite history trước rồi mới revoke token?

**Gợi ý đáp án:** Ưu tiên **revoke/rotate và containment** theo incident response. Rewrite chỉ là một phần cleanup; không bảo đảm xóa forks, clones, PR hoặc logs đã có.

### Bài tập 13 — Tên ConfigMap không phải bí mật nhưng giá trị là bí mật

Một nhóm dùng `kind: ConfigMap` với key `DATABASE_URL` có URL chứa user/password. Có an toàn vì tên key không phải `PASSWORD` không?

**Gợi ý đáp án:** Không. Phải đánh giá **nội dung**. URL nhúng password là credential; cần Secret/secret manager và không log giá trị.

### Bài tập 14 — Secret được cấp từ cloud secret manager

Ứng dụng dùng external secret controller, repo chỉ có remote key reference. Vậy đã có thể bỏ log review và RBAC không?

**Gợi ý đáp án:** Không. Credential còn ở runtime, có thể được sync vào native Secret, bị Pod đọc/in log, hoặc lộ khi controller debug. Cần RBAC, identity scope, logging/redaction, audit và rotation.

### Bài tập 15 — Điều tra lỗi 401 không in token

API gọi backend trả 401 sau rotation. Bạn nên ghi thông tin gì vào ticket thay vì dán token?

**Gợi ý đáp án:** Trace/request ID, timestamp, status 401, credential version ID không nhạy cảm, Deployment/Pod revision, namespace và kết quả rotation; liên hệ provider audit và kiểm tra app đã nạp credential mới.

### Bài tập 16 — Pod logs có token từ framework

Ứng dụng không gọi `logger.info(token)`, nhưng HTTP client verbose log in `Authorization` header khi gặp exception. Đây có phải đường rò rỉ cần chặn không?

**Gợi ý đáp án:** Có. Dependency/framework logging cũng là application logs. Tắt verbose headers, cấu hình allowlist/redaction và kiểm thử bằng dummy; không coi việc code ứng dụng không gọi log là đủ.

## 14. Checklist triển khai và vận hành Secret an toàn

### Trước khi commit / build

- [ ] Không có password, token, private key hoặc connection string chứa credential trong code, YAML, Helm values, test fixture hay `.env.example`.
- [ ] `.gitignore` đã áp dụng cho local secret files nhưng không được dùng làm phòng tuyến duy nhất.
- [ ] Scanner chạy trước commit/push và trong CI; báo cáo được redact, không in full matches.
- [ ] Không lưu real secret trong image layers, Dockerfile `ARG`/`ENV`, build cache hoặc test artifact.
- [ ] Job chạy mã PR không tin cậy không nhận credential production.
- [ ] Manifest/values trong Git chỉ chứa reference hoặc payload mã hóa theo cơ chế được kiểm soát key.

### Khi render và triển khai

- [ ] Helm/Kustomize/IaC không in plaintext/base64 credential vào logs, debug output hoặc artifact dễ truy cập.
- [ ] Secret được cấp từ nguồn an toàn, quyền truy cập hẹp và namespace đúng.
- [ ] Pod chỉ mount/keyRef các key thật sự cần; hạn chế `envFrom` rộng không cần thiết.
- [ ] Đã xét quyền tạo Pod/exec/debug, không chỉ quyền `get secrets`.
- [ ] Kubernetes Secret được bảo vệ bằng RBAC, encryption-at-rest và chính sách audit phù hợp.
- [ ] Có quy trình rotate/expire và app reload hoặc rollout đúng cách.
- [ ] Biết ai sở hữu Secret: GitOps, operator, CSI, external manager hay manual procedure.

### Khi giám sát/chẩn đoán

- [ ] Không chạy/xuất `get secret -o yaml/json` hoặc `exec env/printenv` rồi chia sẻ output.
- [ ] `describe pod`, Deployment YAML và support bundle đã được kiểm tra nội dung nhạy cảm trước khi gửi.
- [ ] App không log header/body credential, environment dump, connection string hoặc raw exceptions chứa token.
- [ ] Metrics/dashboard dùng version ID/correlation IDs an toàn, không dùng hash của secret yếu.
- [ ] CI log/artifact retention và quyền xem được kiểm soát.
- [ ] Audit/admission/controller logs không ghi Secret body theo chính sách an toàn.
- [ ] Có alert về credential misuse và playbook xử lý sự cố.

### Khi phát hiện rò rỉ

- [ ] Ngừng tái xuất giá trị và hạn chế người xem.
- [ ] Báo owner/security, phân loại quyền/TTL và đánh giá hệ thống có thể bị ảnh hưởng.
- [ ] Revoke/rotate credential theo mức độ khẩn cấp, xác nhận ứng dụng dùng bản mới.
- [ ] Điều tra provider audit, dấu hiệu sử dụng trái phép và tất cả bản copy có thể tồn tại.
- [ ] Dọn Git history, PR, CI logs/artifacts và support bundles theo quy trình mà không coi cleanup thay thế revoke.
- [ ] Cập nhật guardrails scanner, logging, render, RBAC để ngăn lặp lại.

## 15. Kết luận

Secret là **dữ liệu có quyền truy cập**, không đơn thuần là một đối tượng YAML mang tên `kind: Secret`. Kubernetes Secret hỗ trợ phân phối credential tới Pod nhưng **không tự che giá trị khỏi Git, manifest render, CI logs, stdout/stderr, lệnh debug hoặc support bundles**. Base64 không phải encryption, một token đã commit vẫn có thể nằm trong Git history, và một credential lấy từ vault vẫn có thể lộ trong bước Helm debug.

| Bề mặt | Nguyên tắc ngắn gọn |
| --- | --- |
| **Git** | Chỉ commit reference/placeholder hoặc ciphertext được quản lý key an toàn, **không commit credential hoạt động** |
| **Log** | Ghi metadata và mã lỗi đã allowlist, **không ghi token/header/body nhạy cảm** |
| **Manifest render** | Dùng existing Secret/reference và không publish rendered Secret |
| **kubectl/diagnostics** | Kiểm tra names, keys, Events và Pod status; **không xuất `Secret.data`** |
| **Pod runtime** | Cấp đúng key, hạn chế quyền và container access; có reload/rotation phù hợp |
| **Sự cố** | Revoke/rotate trước, giảm bản copy, điều tra phạm vi và sửa nguyên nhân tạo rò rỉ |

**Nguyên tắc vận hành an toàn nhất:** thiết kế để **credential không bao giờ cần đi qua nơi không được phép chứa nó**. Trong Kubernetes, hãy tách nguồn cấp bí mật khỏi source control, dùng references thay vì giá trị trong Pod template, giới hạn người và tiến trình có quyền truy cập, theo dõi trạng thái mong muốn mà không in dữ liệu nhạy cảm, đồng thời kiểm tra tuyến đường từ **secret manager → Secret/runtime → ứng dụng → log/diagnostics**. Đó là nền tảng bảo vệ thông tin xác thực khi triển khai, cập nhật, giám sát, autoscaling và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn.
