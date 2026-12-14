# Bí mật bị lộ qua biến môi trường, lệnh và nhật ký

## Mục tiêu học tập và phạm vi

Trong chương **Quản lý bí mật** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này nghiên cứu các con đường một bí mật (*secret*) có thể **rời khỏi nơi lưu trữ dự kiến và đi vào biến môi trường, tham số dòng lệnh hoặc nhật ký**. Những nguồn lộ này thường không đòi hỏi kẻ tấn công phải vượt qua cơ chế cách ly container: chỉ cần một job CI được cấp quyền đọc log, một công cụ debug in toàn bộ môi trường, một lệnh Docker/Kubernetes hiển thị metadata, hoặc một ứng dụng vô tình ghi header `Authorization` vào log.

Phạm vi module là bảo mật container xuyên suốt **build image → phân phối qua registry → chạy workload → hạn đặc quyền Linux → quản lý secrets → chính sách Pod/Kubernetes → giám sát và ứng phó sự cố**. Quản trị secrets nối các lớp đó lại: token dùng khi build, registry credential khi push/pull, mật khẩu database khi chạy, ServiceAccount/workload identity trong Kubernetes và signing key của release đều có thể mất giá trị bảo vệ nếu bị đưa vào kênh quan sát rộng hơn.

Sau bài này, người học có thể:

1. Vẽ **luồng bí mật từ nguồn cấp tới process**, liệt kê các điểm sao chép và những người có thể đọc được env, argv, filesystem, image metadata, container API hoặc logs.
2. Phân biệt **khả năng nhìn thấy secret** qua biến môi trường, tham số CLI, shell history, `ps`/`/proc`, Docker image/container inspect và Kubernetes PodSpec/Secret; không khẳng định mọi người dùng đều đọc được tất cả nguồn.
3. Giải thích vì sao `ENV`, `ARG`, `RUN`, shell `set -x` và logging CI có thể làm lộ secret ở các artefact build/cache/log khác nhau; sử dụng **BuildKit secret mounts** khi build thực sự cần credential.
4. Lựa chọn giữa **env injection, file/volume mount, secret manager, workload identity hoặc short-lived token**, và nhận biết mỗi phương án vẫn có rủi ro riêng.
5. Thiết kế cấu hình Docker/Kubernetes hạn lộ bí mật; so sánh Secret env với Secret volume, rotation, RBAC, admission và storage at rest.
6. Viết quy tắc log an toàn, redaction, CI gates và phép thử âm **không in hay sao chép secret thật**.
7. Xử lý sự cố lộ secret qua log/command/environment theo các bước **cô lập, thu hồi hoặc xoay vòng credential, xác minh tác động và ngăn tái diễn**.

> **Nguyên tắc:** Bí mật nên đi từ **nguồn tin cậy đến đúng consumer trong thời gian và phạm vi tối thiểu**; không biến thành một chuỗi có thể đọc từ command history, image layer, deployment manifest, CI output hoặc nhật ký tập trung. **Chuyển từ env sang file chỉ thay đổi bề mặt lộ, không làm secret an toàn tuyệt đối** nếu process hoặc actor có quyền đọc file đó đã bị chiếm.

## 1. Xác định bí mật, tài sản và ranh giới tin cậy

### 1.1. Thế nào là một secret trong vòng đời container?

Một secret là giá trị mà nếu người hoặc workload không được phép biết hoặc sử dụng có được nó thì có thể gây tác động tới **tính bí mật, toàn vẹn hoặc sẵn sàng**. Ví dụ: password database, API key, bearer token, registry push/pull credential, private key, signing key, cloud service credential, webhook signing secret, encryption key hoặc session cookie.

Không phải mọi chuỗi trong env là secret. Các giá trị như `LOG_LEVEL=info`, `APP_PORT=8080` hoặc `API_TOKEN_FILE=/run/secrets/api-token` thường là **configuration**, mặc dù đường dẫn và endpoint đôi khi vẫn có thể là metadata nhạy cảm tùy môi trường. Ngược lại, một JWT, OAuth token hoặc private key là secret dù được đặt tên `CONFIG_VALUE` hay `DEBUG_HEADER`.

| Nhóm | Ví dụ giả định | Giá trị bị lộ đem lại cho actor điều gì? | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| **Database credential** | `DB_PASSWORD` | Đăng nhập theo phạm vi tài khoản DB; có thể đọc/sửa dữ liệu | Identity hẹp, secret manager, rotate, DB ACL/network policy |
| **Registry credential** | Token để `docker login` | Pull/push/tag/delete artefact theo token scope | Token ngắn hạn và scope hẹp, CI role separation, registry audit |
| **CI/release token** | Signing/publish key | Giả mạo artefact hoặc thay pipeline output nếu quyền cho phép | Không cấp cho untrusted PR, signer tách biệt, ký/provenance/audit |
| **Kubernetes/cloud token** | ServiceAccount token, workload identity credential | Gọi API theo RBAC/IAM đã cấp | Least privilege, hạn mount/identity, expiration và audit |
| **Application API key** | Token để gọi payment provider | Gọi API/dùng quota/thực hiện hành động được token cho phép | Secret delivery đúng workload, rotation, outbound controls |
| **TLS/private signing key** | File PEM | Mạo danh server/client hoặc ký artefact theo loại khóa | Phân quyền, key management/HSM/KMS khi phù hợp, lifecycle và revoke |

**Phạm vi rủi ro là quyền đi kèm credential**, không phải chỉ số ký tự hay độ khó đoán. Một token chỉ đọc một môi trường test và hết hạn sau vài phút khác đáng kể một private key production tồn tại nhiều năm. Tuy nhiên **giá trị test cũng cần được giả lập an toàn**; không dùng token production làm dữ liệu của bài thực hành.

### 1.2. Nguồn → truyền tải → nơi sử dụng → nơi bị sao chép

```mermaid
flowchart TD
    STORE[Secret manager / CI vault / K8s Secret] --> INJECT{Đường cấp secret}
    INJECT --> ENV[Environment variable]
    INJECT --> FILE[Secret file / projected volume]
    INJECT --> ID[Workload identity / token ngắn hạn]
    ENV --> APP[Application process]
    FILE --> APP
    ID --> APP
    APP --> API[Database / registry / service API]
    ENV -.-> PROC[Process environment / inspect / crash dump]
    APP -.-> LOG[Application log / exception / tracing]
    API -.-> LOG
    INJECT -.-> BUILD[Build commands / history / CI output]
    LOG --> OBS[Collector / SIEM / log archive / ticket]
    PROC --> AUDIT[Debug / support / process inspection]
    BUILD --> ART[Image layers / CI artifacts / caches]
```

Nét chấm là **đường lộ tiềm tàng, tùy cách triển khai và quyền thực tế**, không có nghĩa mọi hệ thống mặc định sao chép tất cả secrets vào mọi nơi. Mục tiêu là xác minh từng đường có tồn tại và ai có khả năng tiếp cận chúng.

### 1.3. Những actor cần tính đến

| Actor và quyền ban đầu | Kênh có thể tiếp cận | Điều kiện làm lộ secret | Biện pháp giới hạn |
| --- | --- | --- | --- |
| Developer có quyền xem CI logs | Log job, console output và artifacts | Script in env, xtrace, HTTP header, error message | Không cấp secret release cho job không tin cậy, log sanitization, RBAC |
| Người dùng được quyền quản trị Docker daemon | Image/container metadata, filesystem, process | Secret đặt trong `ENV`, `docker run -e`, mount/volume | Bảo vệ daemon socket/API, dùng secret delivery hạn phạm vi, account isolation |
| Kubernetes user có `get/list` Pods/Secrets hoặc exec | PodSpec, Secret resource, container process | Literal env trong manifest, Secret API access, debug shell | RBAC/admission/etcd encryption, tách namespaces, hạn exec/debug |
| Actor khai thác RCE trong ứng dụng | Process memory, env và files app đọc được | Secret hiện hữu để ứng dụng gọi API | Least-privilege credential, TTL ngắn, egress, detection/rotation |
| Log platform/operator | Central logs, traces, crash diagnostics | Logger hoặc agent thu giá trị chưa redact | Field allowlist, sensitive-data filtering, access/retention policy |
| Dependency hoặc build step độc hại | Build environment, shell, network, cache | CI inject secret vào job đang chạy mã không tin cậy | Build isolation, secret-scoped steps, protected release jobs |

Không nên viết “bất cứ user host nào cũng xem được secret trong `/proc/<pid>/environ`”: quyền đọc phụ thuộc **UID, ptrace access checks, procfs options, namespace, LSM và kernel policy**. Nhưng ngược lại, không được coi biến môi trường là nơi lưu bí mật chuyên dụng chỉ vì một user khác bị chặn đọc trực tiếp. Actor **có đủ quyền với process, Docker daemon hoặc môi trường CI** vẫn có thể có nhiều đường quan sát hợp lệ.

### 1.4. Threat statement định hướng

**T-SECRET-ENV-01:** Một ứng dụng `invoice-api` nhận `PAYMENT_API_TOKEN` qua env. Một endpoint debug nội bộ, được mở sai cho public, trả lại danh sách biến môi trường. Actor Internet đọc được token và gọi payment API theo **quyền thực tế** của token. Rootless runtime hoặc `USER 10001` có thể hạn host privilege nhưng **không ngăn chính ứng dụng tiết lộ giá trị mà nó biết**. Kiểm soát: bỏ endpoint debug, tách token khỏi env khi phù hợp, hạn API scope/TTL, authentication/network access, redaction và rotate credential.

**T-SECRET-CMD-02:** CI chạy lệnh `client --token <giá-trị>` từ một biến đã được shell mở rộng. Chuỗi token có thể xuất hiện trong **process argv** hoặc log câu lệnh nếu `set -x`/runner trace bật. Control cần thay **cách truyền credential**, không chỉ đổi permission của file Dockerfile.

**T-SECRET-LOG-03:** Middleware ghi toàn bộ HTTP request headers để debug và chứa `Authorization: Bearer ...`. Log tập trung có nhiều reader và retention dài; secret đã **vượt ranh giới từ API memory sang hệ thống log**. Xóa log ở ứng dụng sau này không đồng nghĩa xóa bản sao trong log backend, cache, export hoặc incident ticket.

## 2. Biến môi trường: tiện nhưng không phải kho bí mật

### 2.1. Cơ chế môi trường của process

Trong hệ Linux, process được tạo với **environment variables** dưới dạng cặp tên/giá trị. Process có thể đọc bằng các API như `getenv`, `os.environ` hoặc `process.env`; các process con có thể **kế thừa environment** từ parent trừ khi chương trình chủ động thu hẹp. Environment được thiết kế cho **cấu hình của process**, không có bảo đảm mã hóa/kiểm soát truy cập chi tiết cho từng key.

Ví dụ một chương trình được cấp `PAYMENT_API_TOKEN` bằng env thường có thể truy cập token ở bộ nhớ của nó. Một thư viện lỗi, crash dump, debug command hoặc malicious dependency **chạy cùng process và quyền** có thể đọc giá trị đó. Đổi tên biến hay đặt `USER` non-root không khiến credential trở nên bất khả đọc đối với chính ứng dụng.

### 2.2. Những điểm một env value có thể xuất hiện

| Vị trí | Khi nào có thể chứa giá trị | Ai có thể đọc? | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| **Process memory** | App đã nhận token qua env | Process, debugger hoặc actor có quyền tương ứng | Credential scope/TTL, hạn debug, memory protections |
| **`/proc/<pid>/environ`** | Linux procfs cung cấp môi trường của process theo semantics kernel | Phụ thuộc procfs, UID/ptrace/LSM/namespace và quyền | Không coi `/proc` luôn public; không coi env là vault |
| **Child process environment** | App spawn tool và để thừa toàn bộ env | Child, crash/trace/child tool nếu có quyền | Chỉ chuyển những biến child thực sự cần |
| **Docker container config** | Lệnh tạo container có `-e KEY=VALUE`/Compose env; metadata lưu cấu hình | Người có quyền với daemon/API và metadata liên quan | Bảo vệ socket, không lưu literal secret khi có cơ chế khác |
| **Image config** | Dockerfile khai `ENV KEY=value` | Người đọc được image manifest/config/layers theo phạm vi truy cập | Không nhúng bí mật trong `ENV` hoặc history |
| **Kubernetes PodSpec** | Literal `env.value` hoặc giá trị template render vào PodSpec | Actor có quyền xem PodSpec, audit/export nếu bị log | Tránh literal secrets trong manifest; Secret references/workload identity |
| **CI job environment/log** | CI inject secret vào step và script in ra | Job và các actors có quyền log/artefact, tùy masking | Secret-scoped jobs, masking và kiểm thử không lộ |

**Quan trọng về `/proc/<pid>/environ`:** file này không nhất thiết phản ánh mọi thay đổi environment được ứng dụng thực hiện sau khi khởi chạy theo cách người học kỳ vọng; nó có thể thể hiện vùng môi trường ban đầu của process, phụ thuộc cách bộ nhớ được thay đổi. Đây là công cụ quan sát kernel, **không phải giải pháp rotation đáng tin**. Không khuyến nghị đọc nội dung `/proc/.../environ` của process production vì có thể hiển thị secrets ra terminal/log; nếu cần inventory, thu **tên biến hoặc trạng thái** bằng cơ chế được phê duyệt và tránh lưu value.

### 2.3. `export`, biến shell và scope

Một **biến shell không export** thường không tự truyền vào environment của process con, trong khi `export KEY=...` cho phép child process nhận được. Tuy nhiên biến shell vẫn có thể bị shell trace, history, core dump hoặc script in ra. Việc `unset KEY` về sau có thể giảm sự hiện diện trong environment ở những bước tiếp theo nhưng **không thu hồi những bản sao đã vào argv, log, memory, CI artefact hoặc container metadata**.

```bash
# Ví dụ hoàn toàn không chứa secret thật.
PUBLIC_CONFIG=staging
export APP_PORT=8080

# In giá trị không nhạy cảm để minh họa hai kiểu biến.
printf 'port=%s\n' "$APP_PORT"

# KHÔNG chạy `env`, `printenv`, `set` hoặc `export -p` để dump
# toàn bộ môi trường trên một host/runner có credential production.
```

Một process có thể cố tình lọc environment khi spawn subprocess, ví dụ tạo **env allowlist** thay vì thừa kế toàn bộ. Đây thường là phòng vệ hữu ích khi ứng dụng gọi `git`, `curl`, converter, package manager hoặc plugin không tin cậy. Nhưng nếu child **cần** dùng credential để làm nhiệm vụ, phải chọn đường truyền được hỗ trợ, TTL và quyền riêng, không mặc định environment là kênh duy nhất.

### 2.4. Environment injection và rotation

Credential được tiêm vào **environment lúc container khởi động** thường được process giữ nguyên cho tới khi process/app cập nhật nó hoặc được restart/recreate. Thay giá trị trong secret manager hay Kubernetes Secret **không tự sửa environment của process đang chạy**. Các app chỉ đọc env một lần lúc startup càng cần **lifecycle rotation** được thiết kế: rollout/restart có kiểm soát, grace/drain, thời gian chồng lấn giữa old/new credentials hoặc workload identity tự làm mới token khi hỗ trợ.

Mặt khác, xoay credential trong vault không tự xóa các bản sao cũ khỏi log/image/cache. **Rotation giảm hiệu lực của credential cũ sau khi thu hồi tại hệ thống xác thực**, chứ không xóa lịch sử bị lộ. Các bước xử lý hậu sự cố vẫn cần xác định ai đã truy cập log/artefact và tác động của token trước khi hết hiệu lực.

## 3. Dòng lệnh và đối số process: đường lộ khó nhận ra

### 3.1. Vì sao `--password=...` và `--token ...` rủi ro?

Khi một chương trình nhận credential bằng **tham số CLI**, chuỗi đó có thể xuất hiện trong argv mà process/runtime/monitoring có quyền quan sát (ví dụ process listing, `/proc/<pid>/cmdline`, debug tooling, CI trace, audit). Điều kiện truy cập vào argv khác nhau theo hệ điều hành, namespace và policy; không khẳng định mọi actor đều thấy nó, nhưng **argv là một bề mặt không phù hợp để lưu secret dài hạn**.

```bash
# ANTI-PATTERN — CHỈ GIẢ ĐỊNH, tuyệt đối không thay bằng token thật.
payment-client --token 'DEMO_FAKE_TOKEN_NOT_VALID' charge --dry-run

# ANTI-PATTERN — shell expand SECRET_TOKEN thành một CLI argument.
# KHÔNG THỰC THI với credential thật:
# payment-client --token "$SECRET_TOKEN" charge --dry-run
```

Hai nguy cơ khác nhau: (1) giá trị **được nhập trực tiếp** vào shell command có thể được lưu trong command history/terminal recording; (2) lệnh dùng biến shell như `"$SECRET_TOKEN"` có thể **không lộ value trong history** nếu history chỉ ghi tên biến, nhưng **sau expansion** giá trị vẫn có thể được chuyển trong argv của child và in khi xtrace bật. Vì thế “tôi đã dùng biến thay literal” **chưa đủ** nếu tool vẫn nhận token bằng argv.

### 3.2. Lệnh an toàn hơn phải được chính công cụ hỗ trợ

Ưu tiên một trong những kênh sau, theo độ phù hợp với công cụ:

- **Workload identity / credential helper / OIDC federation:** app/tool nhận quyền ngắn hạn qua cơ chế xác thực chính thức, tránh hard-code static secret vào tham số.
- **File descriptor/stdin:** nếu CLI hỗ trợ `--password-stdin`, `--token-file`, `--config-file` hoặc API tương đương, truyền qua stream/file permission hẹp theo tài liệu của công cụ, không thêm secret vào argv.
- **Secret mount:** mount read-only file cho đúng container/step, truyền **đường dẫn** (không phải nội dung secret) trong argv; bảo vệ người có thể đọc file và tránh log nội dung.
- **Dedicated client library:** app tự lấy credential và dùng API, tránh spawn một tool với token trong command-line.

Không tự giả định mọi CLI có `--password-stdin`; option và semantics **phụ thuộc phiên bản sản phẩm**. Một lệnh nhập qua stdin vẫn có thể bị lộ nếu shell pipeline/debug log in **đầu vào của pipe** hoặc nếu chương trình phản chiếu data ra stderr.

### 3.3. Ví dụ với Docker registry login

Với Docker CLI hỗ trợ `--password-stdin`, cách được khuyến nghị hơn truyền `-p <secret>` trong argv là:

```bash
# CHỈ MINH HỌA luồng từ secret file do secret manager/runner cấp.
# Không in file, không bật shell xtrace, không dùng token thật trong lab.
docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin < /run/secrets/registry-password
```

**Điều kiện:** `/run/secrets/registry-password` phải thực sự có trong **môi trường được cấp phép**, có quyền hạn đúng và chỉ chứa credential dành cho registry/user đó. Trong CI lab, dùng fake registry hoặc token chỉ có quyền test. `docker login` có thể tạo/sử dụng **credential store** trong cấu hình Docker; `--password-stdin` **chỉ giảm lộ qua argv/history**, không thay thế việc bảo vệ `~/.docker/config.json`/credential helper, log runner, Docker API access hoặc việc logout/thu hồi token sau job.

### 3.4. Shell history, `set -x` và CI command echo

| Nguồn lộ | Điểm dễ mắc | Biện pháp |
| --- | --- | --- |
| **Shell history** | Gõ trực tiếp `tool --password=actual-value` hoặc `export KEY=literal` trong terminal | Không nhập secret literal; dùng secret store, CLI prompt/credential helper, chính sách terminal |
| **Shell xtrace (`set -x`)** | Trace câu lệnh sau expansion, gồm argv và một số assignments | Không bật xtrace trong bước có secret; kiểm soát runner debug logs |
| **CI step logging** | Runner in command/script, plugin echo env/headers | Phân tách secret-scoped steps, dùng mask/redaction, review plugin actions |
| **Remote command/SSH** | Command chứa credential truyền qua shell hoặc audit | Dùng identity/credential file/agent được quản lý; không nhúng vào remote command string |
| **Support ticket/chat** | Copy nguyên command kèm token để nhờ debug | Chỉ chia sẻ skeleton đã redact, không gửi value vào kênh hỗ trợ |
| **Process/audit tools** | `ps`, process agent hoặc syscall audit ghi argv | Hạn credential trong argv; phân quyền, retention và lọc telemetry |

Không nên đề xuất `HISTFILE=/dev/null` hoặc tắt mọi audit như **giải pháp chính**. Điều này không ngăn token vào argv/xtrace/CI logs và có thể gây mất khả năng điều tra. Cách đúng là **đổi kênh truyền credential**, rồi thiết lập chính sách log/audit thu thập metadata cần thiết mà không ghi content nhạy cảm.

## 4. Nhật ký: vì sao một dòng debug có thể nhân bản secret nhiều lần?

### 4.1. Log là một hệ thống phân phối dữ liệu riêng

Log của container có thể đi từ stdout/stderr → container runtime/kubelet → agent thu thập → queue → observability platform/SIEM → alert → export dashboard → support ticket hoặc backup. Mỗi chặng có **danh tính được cấp quyền đọc, retention, nơi lưu và bản sao** khác nhau. Một secret chỉ xuất hiện một lần trong ứng dụng có thể bị sao chép sang nhiều điểm mà ứng dụng không điều khiển.

```mermaid
flowchart LR
    APP[App / SDK / proxy] --> STD[stdout / stderr]
    STD --> RUNTIME[Docker logging driver / kubelet]
    RUNTIME --> AGENT[Log collector / sidecar]
    AGENT --> PIPE[Pipeline / queue]
    PIPE --> SIEM[SIEM / observability]
    SIEM --> DASH[Dashboard / saved query]
    SIEM --> ALERT[Alert / notification]
    SIEM --> EXPORT[Export / support ticket / archive]
    ALERT --> CHAT[Chat / email integration]
```

Nhiều tổ chức cấp **quyền đọc logs rộng hơn quyền đọc production secrets** để hỗ trợ điều tra. Khi secret được ghi vào log, nó có thể vượt qua mô hình phân quyền ban đầu. Xóa message ở log UI không bảo đảm những **replica, exports, archive, backup, alerts và caches** đã được thu hồi.

### 4.2. Những lỗi ghi log thường gặp

| Tình huống | Dữ liệu có thể lộ | Hướng sửa |
| --- | --- | --- |
| HTTP middleware log **mọi headers** | `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, signed URL | Field allowlist; loại hoặc redact sensitive headers ở **nguồn** |
| Debug log toàn bộ request/response JSON | Password, access token, refresh token, private key, PII | Schema-aware logging; chỉ ghi ID/status/timing/whitelisted fields |
| Exception chứa DSN hoặc kết nối DB | `postgres://user:password@host/...`, query params | Tránh in raw DSN; log loại lỗi/host alias/error code |
| HTTP client ghi URL có query string | `?api_key=...`, presigned URL, password reset token | Không đưa secret vào URL; log route template không query hoặc sanitize |
| Application config dump | Env map, object chứa secrets, SDK config | Chỉ in **tên key**, trạng thái “configured”, không in value |
| Shell `set -x` khi cài dependency | Token mở rộng từ env, private registry URL | Tắt trace cho đoạn bí mật và kiểm soát bước build |
| CI/plugin chạy `env`/`printenv` | Tất cả env, kể cả token được inject | Không dump env; sử dụng allowlist tên biến, debug theo từng giá trị không nhạy cảm |
| Runtime crash diagnostic | Env, command line, core dump/heap dump, stack arguments | Bảo vệ crash artifacts, access/retention; không bật thu thập rộng mặc định |
| Proxy/Ingress access log | Authorization query/header hoặc session token | Mask upstream, drop sensitive fields, hạn log body/header |
| Error telemetry/tracing tags | API key trong span attributes/baggage/custom tags | Semantic filtering, attributes allowlist, redaction trước export |

**Không phải mọi lỗi `401 Unauthorized` đều nên log Bearer token để debug.** Thông tin vận hành thường đủ gồm `request_id`, route template, service name, thời điểm, status code, category lỗi và **token identifier không nhạy cảm** nếu hệ thống cấp loại ID đó. Không tự lấy 6 ký tự đầu/cuối của secret làm identifier nếu chính phần đó có thể làm giảm bí mật hoặc bị dùng để tương quan người dùng ngoài chủ đích.

### 4.3. Ví dụ logging an toàn và không an toàn

```python
# ANTI-PATTERN: không dùng trong ứng dụng thật.
# request.headers có thể chứa Authorization, Cookie, API keys.
logger.debug("request=%s headers=%r", request.path, dict(request.headers))

# HƯỚNG TỐT HƠN: chỉ trường được phê duyệt, không chứa credentials.
logger.info(
    "http_request_finished",
    extra={
        "route": "/v1/invoices/{invoice_id}",
        "method": request.method,
        "status_code": response.status_code,
        "request_id": validated_request_id,
        "duration_ms": duration_ms,
    },
)
```

Các biến `logger`, `request`, `response`, `validated_request_id` và `duration_ms` chỉ minh họa; snippet không chạy độc lập. **`request_id` cũng phải được kiểm tra độ dài/ký tự**, tránh log injection hoặc lạm dụng trường trace để đưa payload bất thường vào pipeline. Không để user kiểm soát toàn bộ `extra` hay structured log attributes mà không giới hạn schema.

### 4.4. Redaction tại nguồn và tại collector khác nhau thế nào?

- **Tại nguồn (ưu tiên):** app/SDK/proxy không bao giờ serialize sensitive values vào log, trừ khi có nhu cầu đặc biệt được phê duyệt. Giảm nguy cơ ngay từ stdout/stderr và mọi hệ thống downstream.
- **Tại collector/pipeline:** thêm lớp lọc phòng vệ để phát hiện Bearer token, credentials trong URL, known key names, PEM blocks, các trường JSON nhạy cảm trước storage/export; cần test để tránh bỏ sót format khác.
- **Ở log UI:** ẩn giá trị khi hiển thị **không đồng nghĩa** bản log gốc đã được bảo vệ; các API, export hoặc backup có thể vẫn chứa content.

**Không phụ thuộc duy nhất vào regex DLP.** Tokens có nhiều format, có thể được encode/escape/split qua nhiều trường hoặc bị đổi tên key. Một rule mask nhầm cũng có thể xóa thông tin quan trọng cần điều tra. Kết hợp **field allowlist, schema validation, sensitive-type tagging, pattern filters, giới hạn size, quyền truy cập và test redaction**.

### 4.5. Logging lỗi xác thực cần giữ khả năng điều tra

Không tắt toàn bộ audit để giấu token. Đối với login/registry/secret retrieval, hãy log **actor identity không nhạy cảm, action, resource alias, quyết định allow/deny, status/error category, time, source/workload ID** và liên kết các event bằng correlation IDs. Hạn chế in raw JWT, password, refresh token, request body, private keys hoặc Authorization header. Một hệ thống log chỉ ghi `login failed` không có context cũng khó phát hiện brute force hoặc misuse.

## 5. Dockerfile và build: bí mật có thể tồn tại sau khi đã xóa file

### 5.1. Phân biệt ARG, ENV, RUN và layer artefacts

| Đường truyền trong Dockerfile | Rủi ro thường gặp | Bẫy nhận thức |
| --- | --- | --- |
| `ENV API_TOKEN=...` | Giá trị có thể đi vào **image configuration** và runtime env | `ENV` không phải secret store và có thể tồn tại trong image cuối |
| `ARG API_TOKEN=...` hoặc `docker build --build-arg` | Build args có thể lộ qua **metadata, history/provenance, logs hoặc build tooling** tùy builder | `ARG` không tự an toàn chỉ vì không trở thành runtime env |
| `RUN curl -H "Authorization: ..."` | Shell/xtrace/CLI argv và build output có thể chứa credential | Giá trị được expand khi RUN thực thi, không biến mất khỏi log vì xóa layer sau |
| `COPY .npmrc`, `.env` hoặc private key rồi `RUN rm ...` | Có thể còn trong **layer cũ hoặc build cache** | Xóa ở layer sau không xóa mọi bản sao đã tạo trước đó |
| Package manager tự in lỗi auth/URL | Token bị đưa vào CI build log hoặc cache | Tool tự động cũng cần log-safe configuration |
| Multi-stage build | Giúp giảm artefacts ở final stage, nhưng builder/cache vẫn có thể giữ secret | **Không đảm bảo** secret đã được xóa khỏi cache/CI artifacts của stage trước |

```dockerfile
# CÁC MẪU CẦN TRÁNH: placeholder KHÔNG PHẢI secret thật.
FROM example/runtime:tag

ARG BUILD_TOKEN=DEMO_FAKE_VALUE
ENV API_TOKEN=DEMO_FAKE_VALUE

# Dùng token literal hoặc build ARG trong URL/header là không nên.
# RUN curl -H "Authorization: Bearer ${BUILD_TOKEN}" https://example.invalid/private

# COPY key rồi xóa ở RUN sau KHÔNG bảo đảm key không còn trong layer/cache.
# COPY ./secrets/private-key.pem /tmp/private-key.pem
# RUN rm -f /tmp/private-key.pem
```

Không dùng ví dụ này để build/push lên registry: nó minh họa **tư duy sai**, không phải pipeline được phê duyệt. Một image do registry giữ, nếu có credentials trong image config/layers, phải được xử lý như **artefact nhạy cảm có khả năng bị sao chép**, kể cả khi tag bị xóa sau đó.

### 5.2. BuildKit secret mount cho bước cần xác thực

Với Docker BuildKit/Dockerfile frontend hỗ trợ, `RUN --mount=type=secret` cung cấp **secret tạm thời cho đúng bước build** thay vì đặt vào `ARG`/`ENV` hoặc `COPY` thông thường. Ví dụ package manager Node.js cần `.npmrc` chứa token do CI secret manager cấp:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./

# BuildKit mount secret trong đúng RUN; file mount không được lưu trực tiếp
# thành filesystem layer kết quả nếu lệnh không sao chép nó nơi khác.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

COPY ./src ./src
RUN npm run build

# Final image chỉ copy artefacts cần chạy; ví dụ cần chỉnh theo ứng dụng.
FROM node:22-alpine AS runtime
WORKDIR /opt/app
COPY --from=build /src/dist ./dist
USER 10001:10001
CMD ["node", "dist/server.js"]
```

Lệnh build trên **runner lab được phê duyệt** (file nguồn do secret manager cung cấp, không commit vào repository):

```bash
# Tham số CLI chỉ chứa ĐƯỜNG DẪN file secret, không chứa value token.
docker buildx build \
  --secret id=npmrc,src=/secure/ci-secrets/npmrc \
  --tag registry.example.com/security-lab/app:lab \
  .
```

**Những giới hạn quan trọng:**

- Dùng image base/version/digest được duyệt; ví dụ `node:22-alpine` chỉ minh họa syntax. Stage runtime này **chưa là cấu hình chạy đầy đủ** cho mọi ứng dụng Node.js: thư viện runtime/dependencies, ownership, ports và UID phải kiểm thử. `npm ci --ignore-scripts` có thể khiến dependencies cần install scripts không hoạt động; cần review thay vì bật/tắt mù quáng.
- File `.npmrc` **được cung cấp trong một RUN**, không trở thành image layer chỉ vì mount. **Nhưng** package manager, build script hoặc malicious dependency vẫn có thể đọc rồi copy/in/gửi secret đi; BuildKit không cô lập secret khỏi command được phép dùng nó.
- `--secret` bảo vệ đường truyền tốt hơn build args, **không** thay thế CI trust isolation, egress policy, log redaction, token TTL, registry audit hoặc artifact scanning.
- Tùy builder hỗ trợ, có cách cấp secret từ môi trường thay vì file (`env=...`); cần xác minh cú pháp phiên bản sử dụng và không để literal value xuất hiện trong CLI command.
- Đừng đặt `set -x` cho RUN nhạy cảm; đừng in `/root/.npmrc` khi debug; kiểm tra output của npm/yarn/pip trong trường hợp lỗi auth/registry URL.

### 5.3. BuildKit SSH mount và token thay thế

Một số build cần truy cập repository Git private; BuildKit có cơ chế **SSH mount/agent forwarding** khi được bật và cấu hình đúng. Đây là lựa chọn khác với copy private key vào image, nhưng **build step có quyền dùng agent** vẫn có thể thực hiện các hành động trong phạm vi key/agent được cấp. Hãy tách **read-only deploy keys, ephemeral tokens, protected branches, short TTL và egress allowlists**. Không cho PR job không tin cậy access signing key hoặc SSH agent release chỉ vì đang build trong rootless Docker.

### 5.4. Các nguồn cần kiểm tra khi nghi lộ build secret

Không chỉ nhìn image chạy cuối: cần đánh giá **CI logs, build job output, artifact storage, intermediate image/layer, remote/shared build cache, build provenance/history theo cấu hình builder, package manager caches, registry mirrors và nơi tải image**. Mức xuất hiện khác nhau theo tool/version và build workflow; phải thu evidence trước khi kết luận một secret cụ thể đã phát tán.

Nếu đã đưa **token thật** vào Dockerfile, build arg hoặc log, xử lý đầu tiên thường là **revoke/rotate credential và giới hạn khả năng sử dụng**, rồi lập kế hoạch xóa/giới hạn artefact chứa bản sao. **Rebuild image sạch không tự vô hiệu token cũ** trong image hoặc log đã lưu.

## 6. Docker runtime và Docker Compose: bí mật có thể đi vào metadata

### 6.1. Những cách inject secret khi chạy container

Docker CLI hỗ trợ `-e`/`--env` để đặt environment. Ví dụ với giá trị giả:

```bash
# MINH HỌA anti-pattern trên máy LAB, không dùng credential thật.
docker run --rm \
  -e API_TOKEN='DEMO_FAKE_TOKEN_NOT_VALID' \
  registry.example.com/security-lab/demo:lab
```

Giá trị literal xuất hiện trên command line đã nhập; engine có thể lưu vào **container configuration**. Dạng `-e API_TOKEN` lấy từ môi trường client có thể tránh đặt literal trong argv của lệnh Docker, nhưng **giá trị vẫn được gửi tới daemon/container config**, và shell/CI environment của client vẫn cần bảo vệ. Vì thế đây là giảm một kênh lộ, không phải secret manager đầy đủ.

| Cách cấp | Điều được cải thiện | Rủi ro còn lại |
| --- | --- | --- |
| `docker run -e KEY=value` | Dễ vận hành | Literal có thể đi vào argv/history; container metadata có value |
| `docker run -e KEY` | Không đưa literal vào đối số `docker run` nếu env đã có | Env của client và container metadata vẫn có giá trị; child/tool có thể đọc |
| `--env-file` | Giảm số literal xuất hiện trong CLI command | File phải được bảo vệ; values vẫn thành container env/config; CI/artifact có thể copy file |
| Compose `environment:` | Khai báo cấu hình dễ theo dõi | Literal secret trong repo/rendered config là rủi ro; env injection vẫn có mặt |
| Compose `env_file:` | Tách file giá trị khỏi Compose YAML | `.env`/env file không phải vault; quyền file, gitignore và runtime env vẫn quan trọng |
| Docker/Compose secret file mount | Không mặc định chuyển value thành process env | File vẫn có thể bị đọc bởi process được mount; local Compose và Swarm có cơ chế implementation khác nhau |

### 6.2. Docker Compose secrets: file path thay vì env value

Một Compose service có thể khai secret được gắn vào container như **file**, thường ở `/run/secrets/<name>` theo implementation. Ví dụ **giả định**, file nguồn có sẵn từ secret manager ngoài repository:

```yaml
services:
  api:
    image: registry.example.com/security-lab/api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: /secure/runtime-secrets/db_password
```

Đây là **cấu hình minh họa**, cần thay digest/path bằng giá trị thật trong môi trường được cấp phép. App phải **hỗ trợ đọc file từ `DB_PASSWORD_FILE`**; nhiều ứng dụng không tự hiểu hậu tố `_FILE`. Nếu app yêu cầu `DB_PASSWORD` dạng giá trị, chuyển sang file không tự giải quyết được nếu entrypoint lại làm `export DB_PASSWORD="$(cat ...)"` và đưa token về env. Phải thiết kế consumer phù hợp.

**Phân biệt Docker Compose local với Swarm/Kubernetes:** Compose file-backed secrets trên local có thể được triển khai theo cơ chế bind mount và **không bảo đảm cùng semantics về memory, encryption hoặc mode remapping** như Docker Swarm secrets. Các thuộc tính `uid`/`gid`/`mode` khi cấu hình long syntax có giới hạn implementation ở local file source; không suy rằng mọi Compose runtime tự đổi owner của source file. Xác minh **quyền file gốc trên host, quyền path trong container và actor có quyền Docker API**.

### 6.3. Không dùng `docker inspect` để in toàn bộ môi trường production

`docker inspect` có thể trả về **metadata chứa giá trị env**, tùy container config; chạy dump toàn bộ ra terminal hoặc upload vào ticket có thể tự tạo một sự cố mới. Khi cần kiểm tra **tên** biến hoặc app có được cấu hình đúng không, ưu tiên công cụ inventory chỉ thu **tên field, loại tham chiếu và trạng thái**, không trả content. Giới hạn `docker inspect`/daemon socket tới người có trách nhiệm bảo mật vì socket Docker rootful có thể mang quyền host rất rộng; ngay cả socket rootless vẫn có quyền quản lý tài sản của engine user.

### 6.4. Các file credential trong home của runner

`docker login` có thể lưu trạng thái xác thực ở Docker CLI credential helper hoặc config của user. Điều này khác với secrets mount trong container. Khi một CI runner chia sẻ `$HOME`, `~/.docker/config.json`, SSH agent hoặc credential helper giữa PR job và release job, **rootless daemon không tự bảo vệ credential của cùng user host**. Tách runners/identities, tránh mount home vào workload không tin cậy và thu hồi login token sau job theo khả năng công cụ.

## 7. Kubernetes Secrets: env, volume, PodSpec, API và quyền truy cập

### 7.1. Secret resource không phải mã hóa tự động ở mọi tầng

Kubernetes có resource loại **Secret** để lưu dữ liệu nhạy cảm và cung cấp cho Pod thông qua cơ chế khác nhau, phổ biến là **biến môi trường** hoặc **volume mount**. Secret API có thể chứa `data` với dữ liệu **base64-encoded**, hoặc `stringData` ở manifest đầu vào. **Base64 chỉ là mã hóa biểu diễn, không phải encryption**; người có dữ liệu có thể decode. Kubernetes API server, etcd, kubelet, node và các quyền quản trị tương ứng phải được bảo vệ theo mô hình threat.

| Điểm chứa/truyền | Mối đe dọa | Kiểm soát |
| --- | --- | --- |
| Secret manifest trong Git/CI artefact | Secret literal/base64 bị commit, đưa vào PR/diff/log | Không commit giá trị; vault/external secret mechanism, secret scanning |
| Kubernetes API/etcd | Actor có RBAC/API/backend access lấy secret | RBAC tối thiểu, **encryption at rest for Secrets** được cấu hình/kiểm chứng, API auditing |
| Pod `env.value` literal | Người có quyền xem PodSpec có thể thấy trực tiếp giá trị | Không khai literal credential trong PodSpec; dùng Secret ref hoặc identity |
| Pod `env.valueFrom.secretKeyRef` | Value không xuất hiện literal trong PodSpec, nhưng process vẫn nhận env | Hạn quyền Pod/Secret và env inspection, không coi reference là bảo vệ hoàn toàn |
| Secret volume | App đọc secret file ở mount path | Hạn container được mount, UID/GID/mode/LSM, rotation, tránh debug/log file |
| Node/kubelet/runtime | Secret đã được cấp cho node/process thực tế | Node isolation, authn, kubelet API security, audit, OS hardening |
| ServiceAccount token | Actor có quyền trong Pod có thể gọi Kubernetes API | Dedicated SA, RBAC, `automountServiceAccountToken: false` nếu không cần API |

Các cluster có thể bật **encryption at rest** cho Secret trong etcd, nhưng không mặc định mọi cluster đã cấu hình đúng. Mã hóa at rest **không** ngăn một API client hợp lệ theo RBAC, kubelet hay process có quyền đọc mount lấy secret; kiểm soát đó bảo vệ một lớp lưu trữ cụ thể.

### 7.2. So sánh `env.value`, `secretKeyRef` và Secret volume

```yaml
# Ví dụ RỦI RO: không ghi password literal trong PodSpec thật.
env:
  - name: DB_PASSWORD
    value: DEMO_FAKE_PASSWORD_NOT_VALID
```

```yaml
# Tham chiếu Secret để không đặt value trực tiếp trong PodSpec.
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: invoice-api-credentials
        key: db-password
```

```yaml
# Cách khác: app đọc credential từ file volume và env chỉ chứa đường dẫn.
env:
  - name: DB_PASSWORD_FILE
    value: /run/secrets/db-password
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets
    readOnly: true
volumes:
  - name: db-credentials
    secret:
      secretName: invoice-api-credentials
      items:
        - key: db-password
          path: db-password
```

Các đoạn YAML là **trích đoạn để so sánh**, không phải manifest đầy đủ. Secret tên `invoice-api-credentials` phải được provision bằng **quy trình được duyệt**, không được tạo bằng cách paste mật khẩu vào command line. `secretKeyRef` cải thiện sự hiện diện của **literal trong PodSpec**, nhưng process vẫn thấy secret **như env**, và người có thể truy cập Secret resource/memory có thể lấy giá trị. Volume chuyển sang **file path** nhưng process được phép đọc file vẫn có thể đọc secret đó.

### 7.3. Kubernetes Secret environment không tự động refresh

Nếu một Secret được cập nhật trong Kubernetes, giá trị lấy từ `secretKeyRef` khi khởi tạo **environment của một container đang chạy không tự thay đổi**. Thông thường cần restart/recreate container/Pod hoặc dùng ứng dụng có cơ chế khác để lấy credential mới. Với Secret **volume projection**, kubelet có thể cập nhật file theo eventual-consistency/sync semantics sau khi Secret thay đổi, trừ một số trường hợp đặc biệt như **mount bằng `subPath` không nhận cập nhật tự động**. Tuy nhiên app phải **đọc lại file** hoặc nhận tín hiệu reload hợp lệ; nếu cache token trong memory từ lúc startup, volume update không tự làm API client dùng key mới.

| Cách sử dụng | Hành vi rotation cần dự liệu | Test phù hợp |
| --- | --- | --- |
| Secret → env `secretKeyRef` | Container env cũ tồn tại cho đến khi restart/recreate | Rollout dùng new credential; old token được revoke theo cutover plan |
| Secret → projected volume file | Kubelet có thể cập nhật file sau độ trễ; app cần reread/reload | Đo propagation, file access, app re-auth, không log content |
| Secret volume với `subPath` | Không tự nhận update như mount thông thường | Có kế hoạch rollout hoặc bỏ `subPath` nếu cần live rotation |
| External secret/CSI integration | Tùy provider/CSI driver refresh semantics | Test provider version, mount owner/permission, eventual consistency |
| Workload identity token | SDK/agent có thể refresh token theo cơ chế identity platform | Test token TTL, refresh failure, revoke và audit |

**Không hứa “dùng volume là xoay secret tức thì”.** Hệ thống xác thực đích (database, registry, API provider) mới quyết định thời điểm old credential bị vô hiệu. Khi có thời gian chuyển đổi hai credential, phải kiểm tra policy để tránh old credential được chấp nhận vô hạn.

### 7.4. Quyền file của Secret volume với process non-root

Secret file phải đọc được bởi **đúng process**. File mode càng hẹp càng tốt nhưng phải xét owner/group và runtime. Ví dụ một Pod chạy UID/GID 10001 có thể dùng **`fsGroup` và file mode `0440`** khi kubelet/volume driver hỗ trợ ownership/group semantics tương ứng; cần kiểm chứng trên cluster thực tế.

```yaml
# TRÍCH ĐOẠN cho Secret volume đã được provision; không chứa value.
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: api
      image: registry.example.com/security-lab/api@sha256:REPLACE_WITH_REAL_DIGEST
      env:
        - name: API_TOKEN_FILE
          value: /run/secrets/api-token
      volumeMounts:
        - name: api-secret
          mountPath: /run/secrets
          readOnly: true
  volumes:
    - name: api-secret
      secret:
        secretName: invoice-api-credentials
        defaultMode: 0440
        items:
          - key: api-token
            path: api-token
```

**Đây là cấu hình minh họa, chưa phải manifest sản xuất**: image digest là placeholder, `fsGroup`/group ownership phải kiểm tra theo kubelet, driver và chính sách của môi trường; cần thêm seccomp, capability drop, service account và resource settings trước khi triển khai. YAML `0440` là ký pháp bát phân hợp lệ trong YAML của manifest thường dùng; khi biểu diễn dạng JSON, mode là **số thập phân tương ứng**, không viết số bát phân dưới dạng JSON không hợp lệ. Nếu ứng dụng không thuộc nhóm có quyền đọc, nó vẫn có thể nhận `Permission denied` dù Secret đã mount; **không sửa bằng `chmod 777` hoặc chạy Pod privileged**.

### 7.5. Quyền Kubernetes API quan trọng hơn định dạng secret

RBAC cần hạn các động từ **`get`, `list`, `watch` trên Secrets** cho đúng nhóm, namespace và resource khi có thể. Một principal có quyền tạo Pod/Deployment hoặc exec/debug trong namespace có thể có **khả năng gián tiếp** yêu cầu workload mount/read một Secret mà nó không trực tiếp có quyền `get`, tùy admission, ServiceAccount, runtime và policy khác. Vì vậy review chỉ quyền `get secrets` mà bỏ quyền **create/update Pods, exec, ephemeral containers và workload controllers** là chưa đủ.

```text
Ví dụ đường truy cập cần threat model:

Actor có quyền thay đổi Pod spec
    → Có thể yêu cầu mount một Secret trong namespace nếu admission cho phép
    → Chương trình trong Pod được quyền đọc mounted file
    → Có khả năng gửi giá trị ra endpoint hoặc ghi log nếu không bị chặn
```

Đây là **đường tấn công có điều kiện**, không khẳng định mọi actor có `create pods` luôn lấy được mọi secret ở mọi cluster. Admission policies, service accounts, node and security context, image restrictions và network controls có thể thu hẹp đường đó. Mục tiêu là review **quyền tạo workload** cùng với quyền đọc Secrets.

### 7.6. Một Deployment tham khảo dùng Secret file, không chứa secret literal

```yaml
# DEMO để review, KHÔNG APPLY nguyên trạng.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/security-lab/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
          env:
            - name: DB_PASSWORD_FILE
              value: /run/secrets/db-password
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: db-secret
              mountPath: /run/secrets
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: db-secret
          secret:
            secretName: invoice-api-credentials
            defaultMode: 0440
            items:
              - key: db-password
                path: db-password
```

Ứng dụng cần đọc **`DB_PASSWORD_FILE` như đường dẫn** và không log nội dung. Secret phải tồn tại trong đúng namespace; PodSpec, volumes và CSI/Kubernetes version cần được kiểm tra trên lab. Manifest thiếu các chi tiết Service/probes/Ingress/NetworkPolicy và digest thật, nên **không dùng làm production manifest hoàn chỉnh**. Một ứng dụng có DB password file vẫn cần database account least privilege, network TLS, credential rotation, và policy bảo vệ logs/metrics.

## 8. Thiết kế ứng dụng: dùng secret mà không nhân bản nó

### 8.1. Secret chỉ nên tồn tại ở những nơi thật sự cần

Khi đọc secret từ file hoặc secret manager, ứng dụng có thể cần giữ credential trong memory để gọi API. Đây không phải lỗi tự thân. Nhưng cần tránh **sao chép giá trị** sang global config object có thể được serialize, exception messages, command-line arguments của child process, HTTP access logs, tracing attributes, debug endpoints hoặc những cache không được bảo vệ.

Một thiết kế thực dụng:

1. Tại startup/refresh, lấy credential từ **nguồn tin cậy** với danh tính workload đã được hạn quyền.
2. Kiểm tra định dạng/độ dài cần thiết mà **không in value** khi lỗi.
3. Giữ credential trong phạm vi component dùng nó, không đưa vào object logging/metrics config.
4. Dùng thư viện client gửi credential trong **header/request theo API contract** qua TLS, không trong URL/query string nếu có lựa chọn an toàn hơn.
5. Khi refresh, xử lý old/new credentials có giới hạn, cache/TTL và failure path; không log old key.
6. Khi shutdown, ngừng gọi API, thu hồi/rotate theo chính sách nếu cần, không xem zeroization trong managed languages là bảo đảm tuyệt đối.

### 8.2. Ví dụ Python đọc file và không log giá trị

```python
from pathlib import Path
import os
import logging

logger = logging.getLogger("invoice-api")

def load_db_password() -> str:
    # Chỉ đường dẫn nằm trong env; VALUE nằm ở Secret volume.
    path = os.environ.get("DB_PASSWORD_FILE")
    if not path:
        raise RuntimeError("DB_PASSWORD_FILE is not configured")

    try:
        # File do platform provision, phải có quyền đọc và TLS/DB policy riêng.
        password = Path(path).read_text(encoding="utf-8").rstrip("\n")
    except (OSError, UnicodeError) as exc:
        # Không log raw path nếu path có thể chứa dữ liệu nhạy cảm.
        logger.error("database credential unavailable", extra={"error_type": type(exc).__name__})
        raise RuntimeError("database credential unavailable") from None

    if not password:
        raise RuntimeError("database credential is empty")

    logger.info("database credential source configured", extra={"source": "file"})
    return password
```

**Đây là ví dụ nguyên lý**, không phải SDK DB hoàn chỉnh. `rstrip("\n")` giả định file chứa password dưới dạng text có newline tùy chọn; **không dùng thao tác này cho binary keys, password mà newline ở cuối là một phần có nghĩa**, hoặc format cần bytes nguyên vẹn. Việc tạo Python string không bảo đảm xoá sạch memory ngay sau sử dụng. Không dùng `print(password)`, `logger.debug(password)` hay exception được format kèm nội dung file. Khi cần rotate live, tạo cơ chế **reread và tái tạo connection/client** có deadline theo contract của provider thay vì chỉ giữ string từ startup.

### 8.3. Không lộ secret qua cấu hình kết nối và exception

Một thư viện DB có thể nhận DSN chứa credential, ví dụ `postgresql://user:password@db/...`. Nếu ứng dụng log nguyên DSN ở startup hoặc exception, token có thể vào log. Khi thư viện hỗ trợ **tham số password riêng** hoặc credential callback, ưu tiên tách khỏi URL hiển thị; nếu phải dùng DSN, redaction cả **user-info** và các query parameters nhạy cảm trước khi log, cấm in raw exception nếu exception bao gồm DSN. Việc `try/except` xong log `str(exc)` **có thể vẫn làm lộ** nếu thư viện đưa connection string vào exception.

### 8.4. Khi app spawn subprocess

Một app Python/Node/Go có thể cần gọi CLI tool. Đừng mặc định truyền toàn bộ environment/secret cho child. Nếu subprocess không cần `DB_PASSWORD`, tạo **environment allowlist** gồm `PATH`, locale và các biến cấu hình thật sự cần. Nếu CLI cần xác thực, ưu tiên SDK, credential helper, secret file hẹp hoặc stdin nếu tool hỗ trợ.

```python
# Ví dụ minh họa gọi tool KHÔNG cần secrets.
import os
import subprocess

safe_env = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "LANG": "C.UTF-8",
}

# Không dùng shell=True để ghép command chứa dữ liệu không tin cậy.
result = subprocess.run(
    ["/usr/bin/tool", "--version"],
    env=safe_env,
    capture_output=True,
    text=True,
    timeout=10,
    check=True,
)

# Chỉ log status/version đã được review, không in environment/argv nhạy cảm.
```

Đường dẫn `/usr/bin/tool` là placeholder; tool có thể không tồn tại. Ví dụ nhằm minh họa **`env=` allowlist và argv array**, không phải chương trình vận hành hoàn chỉnh. `capture_output` vẫn thu stdout/stderr trong memory; nếu tool có thể in token, phải có cơ chế safe handling/redaction và không đưa raw output vào logs.

### 8.5. Workload identity có thể giảm nhu cầu static secret

Khi platform hỗ trợ, **workload identity/federation** có thể cho Pod hoặc CI job lấy token ngắn hạn thông qua danh tính được xác thực, thay việc phân phối static API key/password lâu dài. Cần kiểm tra token audience/scope/TTL, IAM/RBAC, token projection/mount, network path tới identity provider, refresh/revoke và audit. Workload identity **không biến token thành không nhạy cảm**: process bị chiếm vẫn có thể dùng token hoặc yêu cầu token mới trong phạm vi quyền của workload.

### 8.6. Rootless, non-root và read-only rootfs giúp tới đâu?

Chạy container với UID non-root, seccomp/LSM, capabilities tối thiểu, rootless daemon và read-only rootfs có thể giảm **quyền host/kernel và khả năng ghi ngoài scope**. Nhưng secret vẫn phải được app đọc để gọi DB/API. Actor RCE **trong chính app** có thể dùng credential theo quyền được cấp. Vì vậy secret scope, IAM/RBAC, egress restrictions, application authorization, monitoring và TTL mới quyết định blast radius của credential bị lộ. Không sử dụng non-root/rootless như lý do bỏ qua secret management.

## 9. CI/CD, registry, artefact và observability: ranh giới của một release

### 9.1. Secret ở build job và release job không nên là một

Một job CI có thể chạy **mã chưa được tin cậy** đến từ pull request hoặc dependency từ Internet. Nếu những job đó được cấp token registry push, signing key, cloud deployment credential hoặc secret của môi trường production, mã trong job có thể truy cập credential trong phạm vi runner. Đây là vấn đề **nguồn mã và trust boundary**, không được giải quyết chỉ bằng Docker container non-root, rootless BuildKit hoặc việc mask CI log.

| Pipeline stage | Bí mật cần có, nếu thực sự cần | Kiểm soát ưu tiên | Rủi ro chưa được loại bỏ |
| --- | --- | --- | --- |
| Untrusted PR lint/unit tests | Lý tưởng không có release secret; chỉ token read-scope/hạn chế | Runner/job cô lập, không nhận secrets của protected jobs | Malicious code vẫn có thể đọc job files và env được cấp |
| Dependency restore | Token read-only với package repository private, TTL ngắn | BuildKit secret mount, package credential helper, egress policy | Dependency install script có thể đọc token nếu chạy cùng step |
| Build image | Credential phù hợp cho đúng source/artifact | Secret mount thay ARG/ENV, scope per-step, cache isolation | Tool build có thể ghi dữ liệu vào layers/logs nếu cấu hình sai |
| Scan/SBOM | Thường chỉ cần image read access | Token read-only, scanner logs không dump config secrets | Scanner/plugin có thể đọc image filesystem/metadata |
| Sign/provenance release | Signing identity hoặc key được bảo vệ | Protected workflow, signer/KMS/identity federation, approval | Release job có quyền ký/publish vẫn cần giám sát và bảo vệ |
| Push registry | Push token cho đúng repo/tag/digest | Short-lived token, protected namespaces/tags, signing policy | Docker credential store/CI output và registry audit |
| Deploy Kubernetes | Service identity cần update đúng resources | Namespace-scoped RBAC, admission, GitOps/approval | Actor có quyền thay PodSpec có thể mở đường đọc mounted Secrets |

**Quy tắc:** PR job không cần biết production signing key để tạo SBOM hoặc chạy unit tests. Một release job tin cậy có thể cần credential ký/push, nhưng nó không nên dùng cùng **user home, Docker socket, cache writable, container registry config hay SSH agent** với untrusted PR tasks.

### 9.2. CI masking chỉ là một lớp kiểm soát

Các CI platform thường có chức năng **mask/redact** một số giá trị đã đăng ký là secret. Nó hữu ích, nhưng có giới hạn: token có thể bị transform/encode/split, nằm trong multiline private key, xuất hiện trong binary artefact, metadata của build hoặc log do plugin in trước khi masking áp dụng; trường hợp value không được đăng ký cũng có thể không bị chặn. Không biến `echo "$SECRET"` thành một phép test CI masking trên production.

Nếu muốn kiểm tra masking, dùng **mẫu giá trị hoàn toàn giả** hoặc test fixture có hình thức giống token nhưng không hợp lệ, trong một runner lab được phê duyệt; xem **source log và exported artifacts** theo quyền hợp lệ. Dữ liệu giả nên đủ rõ để không bị hiểu nhầm là credential có thể dùng.

### 9.3. Phân biệt log command và log response

Giả sử bước deploy gọi API với token. Kể cả CLI không đưa secret vào argv, API response/error có thể chứa **header, serialized request, URL query hoặc field nhạy cảm**. Do đó CI gate cần kiểm tra **cả command trace, stdout/stderr, task logs, debug artifacts, error handling và notifications**. Chặn credential ở argv là cần nhưng **không đủ** nếu HTTP SDK log raw request.

### 9.4. Registry credentials và signing keys phải có contract riêng

- **Registry pull token:** nên scope read-only cho đúng repo/namespace và thời gian sử dụng; ứng dụng runtime không nhất thiết cần token pull trong process env nếu platform đã dùng imagePullSecrets/identity ở pull path.
- **Registry push token:** không cấp cho application Pods khi không cần. Một lỗ hổng ứng dụng không nên cho quyền push image mới.
- **Signing key:** ưu tiên signer/workload identity, KMS/HSM hoặc cơ chế ký được quản trị; không copy private key vào Dockerfile/image build context.
- **CI release key:** chỉ cấp trong protected job, không gửi vào `docker build --build-arg` hoặc script có shell trace.
- **Deploy credential:** giới hạn đúng cluster/namespace/resources; không dùng admin kubeconfig để deploy một service bình thường nếu có thể tránh.

Quyền registry/Kubernetes API quyết định impact: một bearer token read-only và một token delete/push trên toàn registry **không thể cùng mức residual risk** chỉ vì đều được giấu khỏi terminal output.

### 9.5. Secret scanning nên nhìn cả source lẫn artefact

Các điểm quét hữu ích: source tree và Git history mới sửa, Dockerfile/Compose YAML, CI config, generated manifests/Helm output, final image config/layers, build logs, runtime log sampling và artefacts được xuất. Không quét production secret store bằng cách dump tất cả giá trị vào máy scan không được phép; ưu tiên **scanners có quyền kiểm soát và kết quả chỉ chứa finding location, fingerprint/hash an toàn theo policy, severity, remediation status**, không copy raw secret vào output.

Một scanner phát hiện chuỗi giống token có thể tạo **false positive** (mẫu data, fake key), hoặc bỏ sót chuỗi không theo format. Người xử lý cần phân loại **có phải credential thật, còn hiệu lực, quyền gì, đã đi tới đâu** rồi mới quyết định rotate/delete. Không để hệ thống tự gửi raw token qua email/chat để “xác nhận finding”.

## 10. Threat modeling rủi ro lộ secret theo từng kênh

### 10.1. Một lần lộ secret là một chuỗi điều kiện

Đánh giá một kịch bản bằng các câu hỏi:

1. **Tài sản:** Credential cấp quyền gì? Môi trường nào, giới hạn nào, có TTL/revoke không?
2. **T0 của actor:** Một PR contributor, log viewer, developer workstation user, Kubernetes API reader, app RCE hay admin đã có quyền cao?
3. **Đường vào:** Secret nằm trong env/argv/history, image config/layer, Secret API, volume, app log hay crash dump?
4. **Ranh giới:** Actor có thật sự đọc được đường đó theo RBAC/host permissions/namespace/LSM không?
5. **Lạm dụng:** Credential có thể gọi service nào từ mạng actor tiếp cận? API có mTLS, IP allowlist, token audience và scope khác không?
6. **Tác động:** Rủi ro C/I/A, dữ liệu nào đã bị đọc/sửa, khả năng persistence, audit available?
7. **Kiểm soát hiệu lực:** Những biện pháp nào được **thử thực tế**, không chỉ được khai báo trong manifest?
8. **Còn lại:** Credential còn hiệu lực không, có bản sao ở log/artefact/backup chưa xử lý, cần rotate hay điều tra gì?

### 10.2. Ma trận kênh lộ và blast radius

| ID | Kịch bản cụ thể | Bề mặt bị lộ | Điều rootless/non-root giúp hoặc không giúp | Kiểm soát bổ sung |
| --- | --- | --- | --- | --- |
| `R-E01` | Secret trong `ENV` của image | Image config và runtime env | Non-root app **không xóa giá trị trong artefact** | Secret mount/identity, không bake vào image, revoke token cũ |
| `R-E02` | API token trong Docker container env | Daemon config, process memory/env | Rootless giảm một số quyền host, **socket user vẫn quản trị engine** | Bảo vệ socket/metadata, secret delivery hẹp, TTL |
| `R-C01` | CLI `--token=...` khi CI bật xtrace | argv, shell trace, log | Không phụ thuộc UID non-root | Dùng stdin/file/identity, tắt trace, log allowlist |
| `R-C02` | Private package token qua `--build-arg` | Build metadata/history/log/cache tùy builder | Rootless builder không làm ARG thành secret mount | BuildKit secret mount, per-step credential và CI isolation |
| `R-L01` | App log `Authorization` header | stdout → logs/SIEM/alerts | Read-only rootfs không ngăn stdout leak | Redact tại nguồn, field allowlist, viewer RBAC/retention |
| `R-L02` | Crash dump chứa env/memory | Diagnostics/core/heap artifacts | Non-root process vẫn có token trong memory | Cấu hình crash capture, storage encryption, restricted access |
| `R-K01` | Kubernetes PodSpec có `env.value` literal | Pod manifest/API/audit/repo | Pod `runAsNonRoot` không che PodSpec | Secret ref/identity, RBAC, GitOps secret controls |
| `R-K02` | Attacker có quyền tạo Pod mount Secret | Container filesystem/API indirect path | Userns không là Kubernetes API authorization | Workload admission, RBAC, image policy, network egress |
| `R-S01` | Secret file được gắn cho app RCE | Volume và process memory | Hạn UID host không ngăn app đọc secret hợp lệ | Scoped secret/identity, TTL, API permission và detection |

### 10.3. Residual risk phải gắn với quyền và bằng chứng

Ví dụ **giả định**: một token registry có quyền push mọi repository và không có TTL. Kể cả đã chuyển từ argv sang BuildKit secret mount, rủi ro **job độc hại đang dùng token hợp lệ để push image** vẫn tồn tại. Nếu CI chạy untrusted PR code trong step có mount secret, actor có thể đọc file mount trong step theo quyền build. Cần thêm **tách untrusted/trusted jobs, hạn token scope/TTL, sign/provenance enforcement, registry audit và egress policy**.

Một risk register nên chứa `actor/T0`, `secret identity`, `scope/TTL`, `channel`, `permissions`, `inherent risk`, `proposed controls`, `evidence/confidence`, `residual risk`, `owner`, `decision` và `review trigger`. Nếu chỉ bật `mask=true` và chưa chạy test exported logs, residual risk **không được tự hạ về thấp**.

### 10.4. Ví dụ hồ sơ đánh giá minh họa

```yaml
# Worksheet, không phải Kubernetes resource hay kết quả thực thi.
risk_id: R-CI-SECRET-EXAMPLE-01
asset: release-registry-push-token
actor_and_initial_access: untrusted_pr_code_executed_by_ci
source: ci-secret-manager
exposure_channel: build_step_environment_or_logging
credential_scope: REPLACE_WITH_APPROVED_REPO_SCOPE
credential_ttl: REPLACE_WITH_OBSERVED_TTL
inherent_risk: HIGH_EXAMPLE_ONLY
controls:
  - isolate_untrusted_and_release_jobs
  - short_lived_repo_scoped_token
  - no_secret_in_argv_or_build_arg
  - buildkit_secret_mount_for_trusted_steps_only
  - log_field_allowlist_and_export_scanning
required_evidence:
  - negative_pr_secret_access_test
  - sanitized_build_log_test
  - registry_audit_and_revoke_test
residual_risk: NOT_ASSESSED
confidence: LOW
decision: INCONCLUSIVE
owner: devsecops-platform
review_by: REPLACE_WITH_APPROVED_DATE
```

Mẫu cố ý dùng `NOT_ASSESSED`/`INCONCLUSIVE`; không khẳng định kiểm soát đã thực thi khi chưa có log/test. Khi có incident, hồ sơ phải liên kết **credential ID**, không chép raw secret vào report.

## 11. DLP, phát hiện leak và thiết kế quan sát không làm lộ thêm

### 11.1. Khi kiểm tra hệ thống, bản thân công cụ tìm kiếm có thể gây leak

Một sự cố thường phát triển thêm khi điều tra viên chạy `env`, `docker inspect`, `kubectl get secret -o yaml` hoặc `grep <real-token> /var/log/...`, khiến raw token xuất hiện trong terminal scrollback, shell history, query history hoặc ticket. Điều tra cần **giảm giá trị nhạy cảm được đưa vào công cụ**:

- Dùng **identifier/fingerprint được quản trị** thay vì paste raw secret vào search query.
- Nếu secret manager cung cấp credential ID/key version, search **theo ID và thời gian** thay vì raw value.
- Khi chỉ cần biết có trường môi trường hay không, thu **tên biến**, không in value.
- Khi kiểm thử output masking, dùng **dummy canary không hợp lệ** có dạng được định nghĩa rõ.
- Khi phải truy cập artefact/log nghi chứa raw secret, dùng workspace/permission/retention theo IR; không gửi bản log gốc vào chat/email công khai.

### 11.2. Ba loại kiểm tra bổ trợ

| Kiểm tra | Đối tượng | Có thể chứng minh | Không chứng minh |
| --- | --- | --- | --- |
| **Static lint/policy** | Dockerfile `ENV`/`ARG`, Compose, PodSpec, CI YAML | Có chỉ thị/field rủi ro và cấu hình không được phép | App/runtime thật không log secret |
| **Scanning/DLP** | Source, image config/layers, build output, log exports | Phát hiện mẫu giống credential hoặc literal fixture | Không bảo đảm bắt mọi loại key/encoding |
| **Behavioral tests** | Chạy app/CI với fake token và tác vụ lỗi có kiểm soát | Secret giả không bị xuất ở kênh đã thử, rotation/deny hoạt động | Không chứng minh tuyệt đối mọi error path đều sạch |

### 11.3. Test với canary secret giả

Giả sử môi trường lab cấp token không hợp lệ `DEMO_FAKE_CANARY_NOT_VALID` cho một ứng dụng test. Người học gây **những tình huống chức năng vô hại** như authentication failure, timeout, invalid input và startup config error; sau đó kiểm tra **các kênh được phép** xem canary có bị in không. **Không dùng token hợp lệ** để tạo log test. Có thể tự động fail test nếu dummy marker xuất hiện ở **sample log đã được cấp quyền**; không yêu cầu học viên truy cập production secrets.

```text
Test plan cho canary giả:

source_secret = DEMO_FAKE_CANARY_NOT_VALID
expected_in_application_log = ABSENT
expected_in_CI_console = ABSENT
expected_in_exported_artifact = ABSENT
expected_in_tracing_tags = ABSENT
expected_in_runtime_argv = ABSENT
consumer_can_use_test_credential = NOT_REQUIRED (canary vô hiệu)
```

Để test **cách ứng dụng thật gọi API**, nên dùng token ngắn hạn **chỉ có quyền với mock/test backend**, dưới sự cho phép của team bảo mật; vẫn không paste raw token vào log/report. Test must distinguish **value appears in an authorized secret mount** (đó là kênh mong đợi) với **value appears in log/export** (không mong đợi).

### 11.4. Những log fields có thể giữ an toàn

| Sự kiện | Fields được gợi ý | Fields không nên có |
| --- | --- | --- |
| Secret load | `source_type`, `credential_id` không nhạy cảm, `status`, `latency_ms` | Raw password/token, file body, URL có query secret |
| Registry authentication | Registry alias, user/service identity, outcome, request ID | Password/personal access token, auth header |
| DB connection fail | DB service alias, error category, retry count | Raw DSN với password, query chứa PII |
| HTTP request | Method, route template, status, request ID, duration | Authorization/Cookie, request body nhạy cảm, signed URL |
| K8s Secret rotation | Secret resource name được phê duyệt, key version/rotation event, Pod rollout state | Secret `.data` values hoặc entire manifest dump |
| Incident triage | Finding ID, access scope, timestamps, affected systems | Raw credential trong ticket/chat/alert |

Secret **tên resource** hoặc đường dẫn cũng có thể nhạy cảm nếu tiết lộ customer/tenant identity; theo dữ liệu thực tế, log alias hoặc hash/surrogate được phê duyệt thay vì toàn bộ resource path.

### 11.5. Metrics riêng cho việc lộ secret

Có thể theo dõi **số findings secret leak theo nguồn**, tỉ lệ credential đã revoke, thời gian từ leak detection tới revoke, số CI steps nhận protected secrets, số exception token không có TTL, số container dùng `env.value` literal, lượng log exports chứa canary, quyền Kubernetes `get/list/watch secrets` ngoài baseline và số secret rotation tests chưa hoàn thành. Tất cả cần mẫu số/owner và tránh đếm **false-positive finding như compromise đã xác nhận**.

## 12. Ứng phó sự cố: secret đã xuất hiện trong log, command hoặc image

### 12.1. Một credential bị lộ cần được coi là có khả năng bị sử dụng

Nếu xác nhận một secret **thật** đã xuất hiện trong kênh có người/ứng dụng ngoài phạm vi được phép đọc, **không chỉ xóa dòng log** rồi đóng ticket. Cần xác định credential còn hiệu lực, quyền được cấp, thời điểm bắt đầu leak, ai có thể đọc bản sao, đã có dấu hiệu sử dụng bất thường không và cách cắt quyền an toàn. Độ ưu tiên phụ thuộc **khả năng dùng credential và mức tác động**: private signing key production và token read-only test khác nhau, nhưng cả hai cần đánh giá thực tế.

### 12.2. Quy trình phản ứng từng pha

| Pha | Hành động | Điều cần xác minh |
| --- | --- | --- |
| **1. Tiếp nhận/xác nhận** | Nhận finding từ secret scanner, DLP, CI hoặc log alert. Xác định có phải credential thật mà **không copy raw value** | Secret identity/version, nguồn, loại leak, thời điểm bắt đầu, confidence |
| **2. Giới hạn phơi lộ** | Hạn quyền đọc log/artefact, dừng job gây leak hoặc tắt debug endpoint theo change/IR policy | Leak đã dừng; bảo toàn evidence trong nơi giới hạn quyền |
| **3. Thu hồi/rotate** | Revoke token/key cũ tại identity/registry/DB/KMS/provider; cấp credential mới qua kênh được quản trị | Token cũ thực sự bị từ chối; consumer dùng key mới mà không outage ngoài SLA |
| **4. Điều tra tác động** | Đối chiếu API access, registry events, cloud audit, DB queries, CI runner logs theo identifier và thời gian | Có/không có dấu hiệu sử dụng trái phép; phạm vi ảnh hưởng còn unknown nào |
| **5. Xử lý bản sao** | Giới hạn hoặc purge logs/artifacts/caches/exports khi có thể, bảo đảm retention/legal hold/forensics | Không làm mất evidence IR cần giữ; hiểu bản sao không thể xóa hết |
| **6. Sửa nguyên nhân** | Đổi `ENV`/argv/`set -x`/HTTP logging/build secret path/CI job boundaries | Kênh rò ban đầu bị loại hoặc được bảo vệ bằng control có thể đo |
| **7. Test và giám sát** | Chạy canary giả, positive/negative tests, kiểm tra token mới, theo dõi API abuse | Không tái xuất hiện leak ở các kênh đã thử; alerts chuyển tới owner |
| **8. Hậu kiểm** | Cập nhật threat model, risk register, policy, training và incident report đã redact | Có owner, hành động, hạn và trigger review |

**Thứ tự phải điều chỉnh theo tính khẩn cấp:** Với token production quyền cao đang lộ công khai, thu hồi ngay có thể ưu tiên trước nhiều bước thu thập evidence; đồng thời bảo toàn audit an toàn khi có thể. Với hệ thống stateful, một số credential rotation cần **dual-credential overlap** hoặc kế hoạch cutover để tránh gây outage. Quyết định cần người có thẩm quyền IR/operations, không trì hoãn revoke chỉ vì chờ test đẹp.

### 12.3. Xử lý theo nơi secret xuất hiện

**Trong CI logs:** Giới hạn quyền xem job logs và exported artifacts; xem CI job nào đã có secret, secret có được truyền vào command/argv hay chỉ vào stdout; revoke token và tách untrusted jobs; kiểm tra notifications, uploaded logs, build cache và external plugins. Không dùng lại job log chứa token làm tài liệu học.

**Trong image layers/config:** Coi image/tag/digest bị ảnh hưởng là artefact chứa secret. Revoke credential đã bake, ngừng phát hành image đó, dựng image mới từ source/cache đã được làm sạch theo quy trình, cập nhật registry allowlist và kiểm tra mirror/caches/host đã pull. **Xóa tag không xóa mọi bản sao của layer** hoặc vô hiệu token đã lộ.

**Trong Kubernetes env/PodSpec:** Xác định secret được đưa vào PodSpec literal hay `secretKeyRef`, ai có quyền đọc Pods/Secrets và liệu audit/CI/GitOps export có chứa value. Revoke/rotate, thay manifest bằng reference hoặc workload identity, rollout Pods nếu env cần làm mới. Không `kubectl get secret -o yaml` rồi đính kèm kết quả vào incident ticket công khai.

**Trong application logs:** Chặn việc log tại nguồn, giảm phạm vi đọc, xử lý retention/backups theo IR, đánh giá người/role có quyền đọc và audit data access, revoke/rotate. Một redaction rule thêm sau sự cố **không xóa** token đã lưu trong log store cũ.

**Trong command argv/process:** Thay đổi phương thức truyền token (stdin/secret file/identity), xem actor/agent nào từng thu argv/diagnostics, rotate nếu value đã tới kênh ngoài phạm vi. Chấm dứt process hoặc `unset` env chỉ giảm phơi lộ đang diễn ra, **không thu hồi bản sao**.

### 12.4. Khi secret là signing key hoặc credential production có quyền cao

Nếu private signing key bị lộ, ngoài revoke/rotate cần xác minh **artefacts đã ký** có bị giả mạo, trust roots/verification policies được cập nhật ra sao, bản phát hành nào cần thu hồi hoặc rebuild. Nếu registry push token bị lộ, kiểm tra image digest/tag/history, unauthorized push/delete, signatures và provenance. Nếu cloud token bị lộ, kiểm tra **IAM changes, resource access, data exfiltration, persistence** trong phạm vi token có quyền, không chỉ nhìn số lần login thất bại.

### 12.5. Mẫu báo cáo không chứa raw secret

```yaml
# Incident worksheet — tuyệt đối không ghi token/password/private key vào file.
incident_id: SEC-LEAK-EXAMPLE-01
detected_at: REPLACE_WITH_TIMESTAMP
environment: staging-lab
credential_identity: secret-manager-ref-or-version-id
credential_type: registry-push-token
access_scope: REPLACE_WITH_REVIEWED_REPOSITORY_SCOPE
confirmed_exposure:
  - ci-build-log
suspected_copies:
  - exported-ci-artifacts
  - log-notifications
exposure_start: REPLACE_WITH_EVIDENCE_TIME
credential_status: REVOKE_PENDING
immediate_containment: REPLACE_WITH_OWNER_ACTION
rotation_owner: release-platform
validation:
  old_credential_rejected: NOT_TESTED
  new_credential_scope_verified: NOT_TESTED
  dummy_canary_log_test: NOT_RUN
observed_misuse: UNKNOWN
evidence_reference: REPLACE_WITH_RESTRICTED_IR_CASE
review_by: REPLACE_WITH_APPROVED_DATE
```

Không kết luận `NO_MISUSE` nếu log/audit không đủ độ phủ. Ghi `UNKNOWN` khi chưa thể xác minh. Các trường `credential_identity` và `evidence_reference` cũng có thể là metadata nhạy cảm nên chỉ lưu trong case management được phân quyền.

## 13. Kế hoạch kiểm thử an toàn: chứng minh secret không vào sai kênh

### 13.1. Positive test khác negative test

**Positive test:** consumer **được phép** lấy credential giả từ đường được thiết kế, xác thực thành công với **mock/test backend**, xử lý công việc bình thường và không ghi raw value ra log.

**Negative test:** giá trị giả không xuất hiện trong image config/layer, command argv, exported logs, CI artifacts, tracing hoặc PodSpec literal theo những bề mặt đang kiểm tra; actor không được cấp quyền không thể đọc Secret hoặc gọi API ngoài scope.

Không dùng token production trong test, không cố ý lấy secret của user/namespace khác. Nếu không có quyền chạy test trên resource thật, ghi `NOT_RUN`/`INCONCLUSIVE`, không cố dùng `sudo`, privileged Pod hoặc Docker rootful socket để vượt authorization.

### 13.2. Ma trận kiểm thử cho môi trường Docker/Kubernetes/CI

| Test ID | Positive test | Negative test / trường hợp bị từ chối | Evidence dự kiến |
| --- | --- | --- | --- |
| `S-ENV-01` | App nhận config không nhạy cảm qua env | App không log dump toàn env, không in raw token | App logs redacted, CI test output |
| `S-CMD-01` | CLI kết nối test registry qua `--password-stdin`/file hợp lệ | Token giả không nằm trong argv/history/xtrace theo harness lab | Command design, process argv inspection được phép |
| `S-BLD-01` | Trusted build dùng BuildKit secret mount đúng RUN | Secret giả không vào final image config/layers/provenance/log output trong các nguồn đã xét | Build args/steps, image scanner, log inspection |
| `S-BLD-02` | Package client truy cập private test registry trong step được phép | Untrusted PR step không đọc được build secret | Per-step scope, CI role/job isolation |
| `S-K8S-01` | Pod dùng Secret file mount và app đọc được bằng UID non-root | PodSpec không chứa credential literal và unauthorized actor bị RBAC deny | Manifest sanitized, auth can-i/policy tests, UID/mode |
| `S-K8S-02` | Volume Secret được cập nhật rồi app refresh credential | Env injection không tự thay đổi trong process đang chạy; `subPath` limitation được hiểu | Rotation test timestamps, app re-auth, audit |
| `S-LOG-01` | App log request/status/time và request ID không nhạy cảm | Fake Authorization/DB token không xuất trong stdout/stderr, app errors | Test log fixture, canary scan, error path coverage |
| `S-LOG-02` | Log pipeline nhận expected security metadata | Fake token không xuất trong SIEM export/alert/chat notification | Export permissions, sampled sanitized outputs |
| `S-IAM-01` | Service identity được gọi đúng API test theo scope | Token read-only không thực hiện được operation write | IAM/DB/registry policy và test API được phép |
| `S-ROT-01` | App lấy new credential qua đường được duyệt | Old credential bị provider từ chối sau revoke | Provider audit, old/new identity test không log value |
| `S-IR-01` | IR có thể truy credential ID và timeline | Incident report không đính kèm raw secret | Restricted case, redact test |
| `S-RUNTIME-01` | Container non-root chạy với Secret mount hợp lệ | Process/container khác không đọc được secret file ngoài scope | Runtime mounts, UID/GID/ACL/LSM, canary isolation tests |

**Đặc biệt:** `S-BLD-01` chỉ PASS khi image cuối, build log và các **artefacts thuộc phạm vi test** được xem xét. Không tuyên bố secret không còn ở bất kỳ đâu trên Internet vì scanner không tìm thấy một mẫu trong source. `S-K8S-01` cũng không chứng minh actor đã có toàn quyền node/cluster bị chặn bởi Pod RBAC; phải xác định actor/privilege T0.

### 13.3. Không tạo một sự cố mới khi kiểm chứng

Ví dụ kiểm tra **chỉ tên environment variables** được khai trong Pod manifest, không in secret values:

```bash
# Chỉ với namespace/Pod được phép đọc; lệnh in tên env, KHÔNG in values.
kubectl -n security-lab get pod invoice-api-demo \
  -o jsonpath='{range .spec.containers[*]}{.name}{" -> "}{range .env[*]}{.name}{" "}{end}{"\n"}{end}'
```

Lệnh cho biết tên biến trong **PodSpec**, không bảo đảm đó là toàn bộ environment process (có thể có biến được runtime/service bổ sung, envFrom, image config). Không dùng `kubectl exec -- env` trên Pod giữ secrets thật để tạo report. Nếu cần xác minh Secret volume, chỉ xem **metadata được phép** như mount path, key names và mode, không `cat` secret file.

### 13.4. Gherkin acceptance criteria

```gherkin
Feature: Container secret delivery without exposure via env, argv and logs

Scenario: Application reads a mounted test secret without logging it
  Given a non-root application with a read-only Secret file mount
  And a disposable canary credential valid only for a mock backend
  When the application authenticates to the mock backend
  Then authentication succeeds for the approved action
  And the canary value is absent from application and exported logs
  And the canary does not appear as a literal in PodSpec

Scenario: An untrusted build cannot use release credentials
  Given a pull request job executing untrusted code
  When that job executes its build workflow
  Then release secrets and signing keys are not injected into the job
  And it cannot control the protected release runner or builder socket
  And the CI logs contain no credential values

Scenario: Rotation invalidates an exposed test credential
  Given an expiring credential in a staging secret manager
  When a replacement credential is issued and the workload reloads it
  Then the workload authenticates using the new credential
  And the old credential is rejected at the provider
  And the credential contents never enter the verification report
```

Gherkin là đặc tả test, **không có nghĩa đã chạy**. Khi chấm, người học phải thu observed result ở **đúng môi trường và actor**, nhưng report không được chứa dữ liệu bí mật dù là để “chứng minh đã đọc”.

### 13.5. Mẫu hồ sơ evidence an toàn

```yaml
# Không chứa token, password hay private key.
verification_id: SECRET-EXPOSURE-EXAMPLE-01
owner: devsecops-platform
environment: security-lab
image_digest: REPLACE_WITH_APPROVED_DIGEST
ci_run_id: REPLACE_WITH_APPROVED_ID
kubernetes_namespace: security-lab
secret_reference: invoice-api-credentials
expected_consumption: read_only_secret_file
expected_untrusted_access: DENIED
tests:
  - id: S-ENV-01
    expected: NO_ENV_DUMP
    observed: NOT_RUN
  - id: S-BLD-01
    expected: NO_SECRET_IN_FINAL_ARTIFACTS_OR_LOGS_IN_SCOPE
    observed: NOT_RUN
  - id: S-LOG-02
    expected: CANARY_ABSENT_FROM_EXPORTED_LOGS
    observed: NOT_RUN
  - id: S-ROT-01
    expected: OLD_CREDENTIAL_REJECTED
    observed: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

Trong báo cáo, “PASSED” chỉ có nghĩa **không thấy canary ở những kênh đã kiểm tra và chức năng đạt**, không chứng minh không còn bất kỳ leak path nào. Kết quả phải liên kết với CI pipeline, logging agent, collector, image/runtime version và retention policy vì các yếu tố đó có thể thay đổi.

## 14. Chuyển đổi an toàn từ env/argv/literal sang secret delivery được quản trị

### 14.1. Inventory trước khi thay đổi nguồn credential

Một ứng dụng lâu năm có thể đọc `DB_PASSWORD` khi startup, không hỗ trợ secret file hoặc rotation live. Nếu lập tức xóa biến env nhưng không sửa consumer, app có thể không khởi động. Nếu chuyển sang projected file nhưng app chỉ đọc một lần, việc update volume không tự làm app dùng credential mới. Kế hoạch đúng gồm **inventory → thay consumer → bổ sung đường truyền → test → cutover → revoke old credential**.

```mermaid
flowchart TD
    A[Inventory secret, consumer, channel, owner] --> B[Phân loại scope, TTL và criticality]
    B --> C[Chọn workload identity / secret file / stdin]
    C --> D[App đọc nguồn mới và log an toàn]
    D --> E[Canary giả và staging credential tests]
    E --> F{Chức năng và no-leak tests đạt?}
    F -->|Không| G[Sửa permission, consumer, log, rotation]
    G --> E
    F -->|Có| H[Canary rollout và xoay credential]
    H --> I[Old credential bị provider từ chối]
    I --> J[Xóa đường literal/env/argv cũ]
    J --> K[Audit và review khi cấu hình thay đổi]
```

### 14.2. Ma trận chuyển đổi theo điểm lộ

| Thiết kế cũ | Đích đến khi phù hợp | Thay đổi phải thực hiện | Bằng chứng cần có |
| --- | --- | --- | --- |
| `ENV DB_PASSWORD=literal` trong Dockerfile | Runtime secret manager/volume hoặc workload identity | Xóa literal, rebuild từ nguồn/cache sạch, revoke old key | Final image/layer/build audit, revoked old key |
| `docker run -e DB_PASSWORD=literal` | File mount/identity, hoặc hạn chế env tạm thời có kiểm soát | App nhận path/identity và đổi startup behavior | Không còn literal trong CLI/metadata theo contract |
| Compose `environment: TOKEN: literal` trong repo | Compose `secrets` file source ngoài repo hoặc provider | Quyền host file, `TOKEN_FILE` consumer, git/CI scanning | Repo scan, volume permission và app functional tests |
| CLI `--token "$TOKEN"` | Stdin/file/credential helper nếu tool hỗ trợ | Đổi CLI command và quyền job | Canary không có trong argv/xtrace/log và auth pass |
| Docker `--build-arg TOKEN` | BuildKit `RUN --mount=type=secret` | Trusted RUN dùng secret, untrusted RUN không được cấp | Build output/layers/cache/provenance kiểm tra theo phạm vi |
| Pod `env.value` literal | `secretKeyRef`, Secret volume hoặc identity | Không đưa value vào Git/PodSpec/audit export | RBAC/manifests sanitized và app tests |
| Kubernetes `secretKeyRef` env lâu dài | File projection + app reload, short-lived identity hoặc controlled rollout | Client rotation, readiness/grace lifecycle | New key in use, old key revoked, no leak |
| Log raw headers/config | Structured logs với field allowlist + collector sanitization | Sửa middleware, SDK errors và log pipeline | Fake header absent từ stdout đến log export |

**Không mặc định đổi env sang file luôn an toàn hơn trong mọi trường hợp.** Env có rủi ro process/container metadata, file có rủi ro mount/permissions/backup/inspection, cả hai vẫn có thể bị process bị chiếm đọc. Quyết định theo threat model và khả năng ứng dụng. Khi chưa thể sửa consumer, `secretKeyRef` env kết hợp RBAC/TTL/log hardening có thể là biện pháp tạm thời có owner, thời hạn và test.

### 14.3. Cutover/rotation có kiểm soát

Ví dụ database cho phép đồng thời credential cũ/mới trong khoảng được phê duyệt:

1. Cấp **credential mới có quyền bằng hoặc hẹp hơn**, TTL và owner được xác định.
2. Bảo đảm consumer đã hỗ trợ **đường nhận credential mới**, không log content.
3. Deploy canary dùng credential mới, test chức năng, logs/CI artifacts và authorization.
4. Rollout dần, quan sát lỗi auth, latency, request failures, jobs đang chạy và ứng dụng phụ thuộc.
5. Khi đủ bằng chứng old token không còn cần, **revoke old token tại provider**; test token cũ bị từ chối bằng phương pháp an toàn không in value.
6. Rà soát scheduled jobs, sidecars, init containers, backup agents và quy trình recovery còn dùng old token không.

Nếu đã xác nhận credential **thật** lộ ra kênh ngoài phạm vi được phép, ưu tiên ứng phó **revoke/rotate khẩn cấp** theo IR hơn là giữ overlap lâu chỉ để rollout đẹp. Một số lần cutover cần gián đoạn có kiểm soát để chặn lạm dụng.

### 14.4. Rollback không được mang secret cũ quay lại

Rollback app nên giữ image sạch và cách đọc secret được phê duyệt, **không khôi phục image/manifest chứa token cũ** hoặc bật lại key đã revoke. Nếu version cũ chưa hỗ trợ Secret file, có thể cần phiên bản chuyển tiếp hoặc token **mới, scope hẹp** được cấp theo ngoại lệ có thời hạn. Kiểm tra startup, batch job, migration script, init container, shutdown hook và error path: một main app dùng volume nhưng init container vẫn có literal `env.value` là migration chưa hoàn chỉnh.

### 14.5. Quyết định go/no-go

| Quyết định | Tiêu chí minh họa |
| --- | --- |
| **GO** | Consumer đọc nguồn mới; RBAC/permission/rotation pass; canary không lộ qua kênh đã thử; rollback sẵn sàng |
| **CONDITIONAL_GO** | Có rủi ro đã được duyệt, phạm vi canary/expiry/compensating controls rõ; không có secret production đang lộ không kiểm soát |
| **NO_GO** | Untrusted PR có release key; secret thật vẫn trong image; private key xuất hiện trong log; rotation không revoke credential bị lộ; app không đọc nguồn mới |
| **INCONCLUSIVE** | Thiếu evidence: quyền volume/CSI, log exports, provider revoke/TTL hoặc runner trust chưa được xác minh |

`CONDITIONAL_GO` không phải lối thoát cho một credential bị lộ công khai vẫn còn hiệu lực nếu vượt risk appetite. Risk owner và người có thẩm quyền IR quyết định ngoại lệ, không phải worker hoặc một kết quả scanner riêng lẻ.

## 15. Bài thực hành tổng hợp: `invoice-api` lộ token qua CI và logs

### 15.1. Bối cảnh giả định

Một đội phát triển triển khai `invoice-api` lên Kubernetes. Dịch vụ gọi một API thanh toán, đọc database và lưu kết quả vào volume. CI build image, quét lỗ hổng, tạo SBOM, push qua private registry rồi phát hành vào staging/production. Đội thấy một số dấu hiệu **giả định**, chưa có evidence đủ để kết luận credential production đã thực sự bị lộ:

| ID | Quan sát | Câu hỏi còn thiếu |
| --- | --- | --- |
| `F1` | Dockerfile có `ARG PACKAGE_TOKEN` và `RUN` dùng token | Token được expand qua đâu? Có trong build history/cache/log/provenance không? |
| `F2` | CI bật `set -x` lúc lỗi auth | Trace có in giá trị sau expansion không, ai đọc/export log? |
| `F3` | Build context từng có `.env` chứa test/production config | File có vào image layer, Git history hoặc CI artifact không? |
| `F4` | Manifest cũ từng khai literal `env.value` | Có value thật trong GitOps/Pod API/audit không? |
| `F5` | Middleware đang debug toàn bộ HTTP headers | `Authorization`, `Cookie` có vào stdout/SIEM/alerts không? |
| `F6` | `invoice-api` chạy UID non-root và rootfs read-only | App có vẫn đọc token trong memory/env/log theo quyền hợp lệ không? |
| `F7` | Developer có quyền xem CI logs nhưng không `get secrets` | Có đường gián tiếp xem credential qua CI/log không? |
| `F8` | Team muốn chuyển env sang Secret volume | App hỗ trợ `*_FILE`, `fsGroup`/UID và rotation hay chưa? |
| `F9` | Release token có quyền push toàn registry | Có thể giới hạn repo, TTL và tách protected release job khỏi PR? |
| `F10` | Một nhân viên đề xuất `kubectl exec -- env` để chụp màn hình | Có kiểm chứng an toàn nào không in raw credential? |

**Mục tiêu:** thay thiết kế đang có nguy cơ lộ secret bằng cách giảm giá trị secret trong env/argv/log/build artefact, đồng thời duy trì chức năng. Mọi thực hành sử dụng **dummy canary không hợp lệ** và mock backend; không lấy, in hoặc gửi credentials production.

### 15.2. Nhiệm vụ người học

1. Xác định **tài sản và actor T0**: PR contributor, CI runner, release signer, developer log viewer, Kubernetes Pod reader, app process, Docker/CRI daemon và payment/DB provider.
2. Vẽ đường **CI secret store → build step → image/registry** và **Kubernetes Secret → Pod → app → backend**, đánh dấu secret có thể bị sao chép vào env, argv, logs, history/cache và tracing.
3. Đối với `F1`–`F10`, ghi `CONFIRMED`, `SUSPECTED` hoặc `UNKNOWN`; nêu evidence thiếu, không suy đoán việc secret bị sử dụng trái phép.
4. Liệt kê ít nhất **sáu đường lộ cụ thể**, người có quyền đọc ở mỗi đường và tác động dựa trên scope của credential.
5. Sửa thiết kế Dockerfile: BuildKit secret mount cho private dependency **chỉ trong trusted step**, không `ARG`/`ENV` với token hoặc copy file secret vào layer.
6. Thiết kế Kubernetes Deployment dùng Secret file (hoặc workload identity nếu hỗ trợ), UID non-root, Secret mount read-only và `automountServiceAccountToken: false` nếu không cần K8s API; giải thích rotation và quyền file.
7. Sửa middleware và error handling: structured logs theo field allowlist, không in full headers, request body, raw DSN, exceptions chứa credential hoặc process environment.
8. Tách CI PR khỏi protected release theo runner identity, Docker socket/cache, registry token, signing key và secret injection scope.
9. Viết **positive/negative tests** bằng canary giả cho stdout, CI output, exported logs, trace attributes, image config/layers, PodSpec literal và credential rotation.
10. Viết IR playbook khi xác nhận **production token** đã xuất hiện trong logs: containment, revoke/rotate, credential blast radius, reader access, exports/backups, provider audit, monitoring và postmortem.
11. Quyết định `GO`, `CONDITIONAL_GO`, `NO_GO` hoặc `INCONCLUSIVE` với evidence, confidence, risk owner và thời hạn.

### 15.3. Phân tích ba anti-pattern

**Dockerfile dùng ARG/ENV cho credential (cấm dùng cho release):**

```dockerfile
# ANTI-PATTERN chỉ mô phỏng. DEMO_FAKE_* không có giá trị xác thực.
FROM example/node-runtime:tag
ARG PACKAGE_TOKEN=DEMO_FAKE_CANARY_NOT_VALID
ENV PAYMENT_TOKEN=DEMO_FAKE_CANARY_NOT_VALID
WORKDIR /app
COPY . .
RUN echo "debug token=$PACKAGE_TOKEN"
CMD ["node", "server.js"]
```

Cần phát hiện: ARG/ENV và `RUN` có thể nhân bản token vào config/history/log/cache; `COPY . .` có thể kéo `.env` vào build; hai loại **package credential tại build** và **payment credential tại runtime** không được tách. Xóa `ENV` ở cuối Dockerfile **không bảo đảm** các bản sao trong layers/history đã biến mất. Đổi sang BuildKit secret mount và runtime Secret file/identity, rồi scan toàn phạm vi artefact được phép.

**CI dùng shell xtrace khi gọi API (cấm chạy với credential thật):**

```bash
# ANTI-PATTERN, không thực thi trên hệ thống có token thật.
set -x
# curl -H "Authorization: Bearer $PAYMENT_TOKEN" https://example.invalid/api
set +x
```

Ngay cả khi biến `$PAYMENT_TOKEN` không nằm trong YAML literal, shell expansion có thể đưa nó vào argv và trace. Cách sửa: không gọi API production ở bước build nếu không cần; dùng mock test service, tool có cơ chế stdin/file/identity, tắt debug trace trong secret-scoped step, xem cả output/error logs và hạn quyền egress.

**Middleware ghi toàn bộ HTTP headers (không dùng thật):**

```python
# ANTI-PATTERN: dump headers có thể ghi Authorization/Cookie.
logger.debug("all_headers=%r", dict(request.headers))

# HƯỚNG TỐT HƠN: chỉ log trường được phê duyệt.
logger.info("payment_api_request_finished", extra={
    "provider": "mock-payment-service",
    "route": "/v1/payment/authorize",
    "status_code": response.status_code,
    "duration_ms": elapsed_ms,
})
```

Đoạn Python là ví dụ nguyên lý; `logger`, `request`, `response`, `elapsed_ms` không có định nghĩa ở đây. Học viên cần review thêm SDK HTTP client, lỗi exception, tracing, proxy access log và collector pipeline; thay một câu lệnh debug **chưa chứng minh** tất cả kênh đã sạch.

### 15.4. Test matrix cho `invoice-api`

| Test | Đối chứng hợp lệ | Kết quả kỳ vọng | Cần tránh nhầm lẫn |
| --- | --- | --- | --- |
| `LAB-01` | Mock API với disposable test credential | App authenticate qua nguồn cấp mới | Kết nối thành công không tự chứng minh logs sạch |
| `LAB-02` | Trusted CI build với BuildKit secret giả | Canaries không vào final artefacts/logs được kiểm tra | Trusted RUN có mount vẫn được phép đọc secret |
| `LAB-03` | Request có fake Authorization header | Không có canary ở stdout/SIEM export/alert | Log UI mask không bảo đảm raw storage đã sạch |
| `LAB-04` | Non-root Pod + fake Secret file | Process đọc file đúng quyền, không cần privileged | RCE trong process vẫn có thể đọc file được cấp |
| `LAB-05` | Untrusted PR job giả | Không nhận protected signing/registry key/socket | Chỉ mask stdout không phải identity isolation |
| `LAB-06` | Rotation trên mock provider | New credential hoạt động, old credential bị reject | File volume update không tự refresh app memory |
| `LAB-07` | Fake incident detection | Alert đến owner; report không đính kèm raw token | Không tạo sự cố thật để tập IR |

### 15.5. Gợi ý quyết định cho các tình huống

| Kết quả quan sát | Hành động và quyết định |
| --- | --- |
| Token production còn hiệu lực đã được ghi vào log đọc rộng | Kích hoạt **IR ngay**, thu hồi/xoay token, giới hạn log access và điều tra impact |
| Chỉ fake token ở log test | Sửa log và test lại; không khẳng định production leak khi chưa có evidence |
| Secret file không đọc được do UID/`fsGroup` | `NO_GO` cho triển khai cụ thể; sửa permission/CSI/consumer, không bật privileged |
| Untrusted PR job nhận release key | `NO_GO` với trust boundary hiện tại, tách identities/runners rồi đánh giá lại |
| Không biết token có nằm trong image/cache/CI export không | `INCONCLUSIVE`, thu evidence có kiểm soát; dự phòng rotate nếu token thật có khả năng bị lộ |
| IAM/TTL/CI isolation và no-leak tests đạt theo scope | Có thể xét `GO` canary với owner, rollback và giám sát |

### 15.6. Rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| **Nắm các đường lộ** | Phân biệt env, argv/history, CI/build metadata, log/telemetry và mounted file |
| **Threat model** | Actor/T0, scope token, blast radius, confirmation status và trust boundaries rõ |
| **Build/CI** | Không ARG/ENV/copy token vào image; BuildKit secret đúng step và PR/release isolation |
| **Kubernetes** | RBAC/Secret volume/file permissions/rotation đúng, không đưa literal vào PodSpec |
| **Application** | Không dump env/headers/DSN, child process nhận env tối thiểu, log fields allowlisted |
| **Validation** | Test canary giả, expected/observed, evidence mà không chứa raw credential |
| **Response** | Revoke/rotate và điều tra bản sao/lạm dụng, không chỉ xóa log message |

## 16. Những nhầm lẫn và lỗi vận hành phổ biến

### 16.1. Những khẳng định thiếu điều kiện

| Nhận định sai/chưa đủ | Vì sao không đúng | Cách thiết kế hoặc kiểm chứng |
| --- | --- | --- |
| “`ENV TOKEN=value` chỉ tồn tại lúc runtime.” | `ENV` có thể vào image config và tiếp tục qua layers/runtime | Không bake secret; kiểm tra final config/layers và rotate token cũ |
| “`ARG TOKEN` an toàn vì không nằm trong image ENV.” | Build args có thể lộ qua build metadata/history/provenance/logs | BuildKit secret mount và kiểm chứng builder/cache/output |
| “Copy private key vào image rồi `rm` là hết.” | Layer cũ/build cache có thể giữ key | Không COPY key; dùng secret/SSH mounts ở step cần, revoke nếu đã lộ |
| “`docker run -e TOKEN=...` chỉ container mới thấy.” | Literal trên command, metadata daemon và process env có thể chứa | Dùng kênh hạn exposure và bảo vệ Docker API/metadata |
| “Dùng `docker run -e TOKEN` không lộ nữa.” | Bớt literal argv nhưng container env/config và child vẫn có value | Xét đúng channel, cân nhắc file/identity, TTL/rotation |
| “`--env-file` là secret manager.” | File có thể nằm trong repo, backup, CI artifacts và value thành process env | Secret manager/permission/CI scope; không commit env file |
| “`SECRET` trong Kubernetes là encryption.” | `data` dùng base64; at-rest encryption cần cấu hình riêng | Kiểm chứng encryption at rest, RBAC/API/audit/node controls |
| “Dùng `secretKeyRef` thì app không thấy token.” | Kubelet đưa **giá trị** vào environment của process | Scope token, không dump env, cân nhắc volume/identity |
| “Dùng Secret volume thì RCE không đọc được token.” | App được phép đọc file, attacker chiếm app có thể dùng quyền đó | Giới hạn role/TTL, application/network controls và detection |
| “File Secret `0400` luôn an toàn cho non-root Pod.” | File có thể root-owned và non-root không đọc được | Xác minh owner/group/`fsGroup`/CSI/LSM, dùng mode hẹp **đọc được** |
| “`fsGroup` sửa quyền mọi file Secret/CSI luôn như nhau.” | Hành vi phụ thuộc loại volume, CSI và runtime | Test thực tế, không dùng chmod/chown rộng làm mặc định |
| “Cập nhật Kubernetes Secret đổi ngay env trong Pod.” | Process env đã được tạo không tự refresh | Rollout/restart hoặc app dùng file/identity với refresh được test |
| “Volume Secret update tức thì.” | Kubelet sync/update có thể trễ, app có thể cache và `subPath` có giới hạn | Đo propagation, app reload, kiểm tra old-key revoke |
| “Một developer không có `get secrets` là không thể lấy credential.” | Có thể có quyền Pod creation/exec/logs hoặc CI export gián tiếp | Review workload, log, Pod access, admission và RBAC toàn luồng |
| “`USER 10001`/rootless làm env thành bí mật.” | Process app vẫn đọc env và có thể log/egress token | Runtime hardening **và** secret scope, egress, app security |
| “Dùng `$TOKEN` thay literal tránh lộ trong argv.” | Shell expansion vẫn truyền value cho CLI child | Stdin/credential file/SDK khi tool hỗ trợ |
| “Tắt shell history là đủ.” | Còn argv, xtrace, logs, image, process env | Đổi cách truyền, hạn quyền và audit có redaction |
| “CI masking sẽ chặn mọi secret.” | Giá trị encode/split/không đăng ký và artefacts khác vẫn có thể lộ | Field allowlist, log tests, CI isolation, short TTL |
| “Không thấy token trong dashboard nghĩa storage sạch.” | UI masking có thể khác raw storage/export/backup | Kiểm chứng pipeline/artefact theo policy và IR |
| “Log toàn headers sẽ giúp debug nhanh nhất.” | Có thể ghi Authorization/Cookie/keys vào nhiều hệ thống | Log route/status/request ID, redact tại nguồn |
| “Secret trong URL query không sao vì dùng HTTPS.” | HTTPS bảo vệ truyền tải, không ngăn URL vào logs/traces/history | Không đưa token vào URL nếu API hỗ trợ header/identity |
| “Đổi token trong vault là xóa log cũ.” | Rotation vô hiệu credential khi provider revoke; log copies vẫn tồn tại | IR containment, revoke, xử lý bản sao và audit |
| “Xóa image tag là không còn secret trong registry.” | Digest/layer/cache/mirror/host pulls có thể giữ bản sao | Revoke trước, loại artefact và scan các nguồn được phép |
| “Một finding scanner là bằng chứng credential bị lạm dụng.” | Có false positives và thiếu evidence sử dụng API | Xác nhận identity, phạm vi lộ, provider audit và confidence |
| “Muốn kiểm tra leak phải in token thật rồi grep.” | Chính test có thể tạo bản sao trong logs/query/ticket | Canary vô hiệu, metadata/fingerprint, restricted IR workspace |
| “Secret file luôn an toàn hơn env và không cần review.” | File vẫn có owner/mount/backup/debug exposure, app cần reread | Chọn theo threat model, permission, rotation và IAM |

### 16.2. Cách chẩn đoán một lỗi secret delivery

Khi Pod dùng Secret file nhưng app trả lỗi kết nối DB, **không lập tức đọc và in toàn bộ secret**. Triager nên phân biệt:

1. **Nguồn:** Secret resource có được provision đúng name/namespace/key không? Có policy provider/CSI khác không?
2. **Mount:** PodSpec có đúng volume/mountPath, projection/event không? File có tồn tại và đúng mode/UID/group (chỉ xem metadata)?
3. **Consumer:** App đang đọc `DB_PASSWORD_FILE` hay vẫn đọc `DB_PASSWORD`? Có cache credential cũ không?
4. **Bí mật tại provider:** Credential còn hiệu lực, scope/role/audience/TTL, có policy IP/mTLS/network restrictions không?
5. **Lỗi thực tế:** DB/API báo authentication, network timeout, TLS failure, file permission hay DNS? Không quy mọi lỗi kết nối thành “Secret sai”.
6. **Observability:** Log có error category/request ID không? Có vô tình in raw DSN/secret khi exception xảy ra không?
7. **Khắc phục:** Sửa đúng path/permissions/identity/rotation, test mock/staging và theo dõi canary. Không bật privileged, `chmod 777` hoặc `kubectl exec -- env` để bỏ qua ranh giới.

### 16.3. Ngoại lệ phải có hạn và người chịu trách nhiệm

Một ứng dụng legacy chỉ nhận password qua env có thể chưa sửa ngay được; một CLI không hỗ trợ stdin/file có thể buộc dùng cơ chế khác tạm thời. Ngoại lệ không được viết “đã mask logs nên an toàn”. Cần ghi **ứng dụng/secret identity, actor có quyền, loại kênh lộ, credential scope/TTL, compensating controls, kế hoạch chuyển đổi, owner, risk approver, expiry và bằng chứng test**. Nếu thực tế đã lộ secret còn hiệu lực, **không dùng exception để trì hoãn IR bắt buộc**.

```yaml
# Governance worksheet, không chứa credential.
exception_id: EX-SECRET-ENV-EXAMPLE-01
workload: legacy-payment-client
reason: client_library_only_supports_environment_credential
affected_secret_identity: secret-manager-reference-only
scope: staging-only
expiry: REPLACE_WITH_APPROVED_DATE
compensating_controls:
  - short_lived_test_only_token
  - restricted_log_and_debug_access
  - no_shell_xtrace_or_environment_dump
  - isolated_runner_and_network_allowlist
  - monitoring_for_credential_use
remediation: update_client_to_support_file_or_workload_identity
owner: application-security
risk_approver: designated-risk-owner
decision: PENDING_APPROVAL
```

Ngay cả với ngoại lệ, bảo vệ Docker/Kubernetes API access, Secret resource permissions và log pipeline vẫn là **bắt buộc theo chính sách tổ chức**. Những hoạt động nới quyền host hoặc mở log access mới phải được review riêng.

## 17. Checklist trước khi phát hành image, triển khai workload và đóng sự cố

### 17.1. Phạm vi, actor và quyền credential

- [ ] Có inventory secret theo **nguồn, consumer, owner, TTL, scope, môi trường và cách revoke/rotate**; không lưu raw value trong inventory.
- [ ] Đã xác định actor ban đầu (PR contributor, CI runner, app RCE, Docker admin, Pod/log reader) và quyền thực tế của từng actor.
- [ ] Mỗi secret chỉ được cấp cho workload/job thật sự cần; **test, staging và production** không dùng chung credential quyền cao vô cớ.
- [ ] Đã review rootless/non-root, user namespace, Docker socket, Pod RBAC, ServiceAccount và cloud IAM **như các lớp riêng**, không coi non-root là secret isolation.
- [ ] Đã xác định đường egress/API mà actor có credential có thể sử dụng, không suy quyền từ token name.

### 17.2. Dockerfile và build pipeline

- [ ] Không đưa password/token/private key vào `ENV`, `ARG` hoặc `RUN` command literal trong Dockerfile.
- [ ] Không dùng `COPY` để nhúng `.env`, `.npmrc` chứa token, SSH/private keys hoặc secret manager export vào image layers.
- [ ] Có `.dockerignore` và allowlist `COPY` phù hợp; image config/history/layers/cache được quét theo policy.
- [ ] BuildKit secrets/SSH mounts chỉ xuất hiện ở **RUN/trusted stage cần dùng**; build step không log/sao chép/đẩy token ra nơi khác.
- [ ] CI PR jobs không nhận registry push/signing keys và không dùng chung release Docker socket/home/cache có credential.
- [ ] Logging trong build, dependency manager và scanner không hiển thị URL có credential, auth headers, secret files hoặc expanded shell values.
- [ ] Các image được pin digest, scan/SBOM/provenance/signing và registry policy đúng scope; khi có secret leak thì revoke trước, rebuild/remediate artefact sau.

### 17.3. Env, CLI, container API và filesystem

- [ ] Không truyền credential literal vào CLI argv, shell history, remote command string hoặc `docker run -e KEY=value` khi có phương án an toàn hơn.
- [ ] Dùng stdin, credential helper, Secret file hoặc workload identity **theo khả năng công cụ**; không tự giả định option CLI nào cũng được hỗ trợ.
- [ ] Shell/CI không bật `set -x` trong secret-scoped steps; không dump `env`, `printenv`, `set`, process environment hoặc full Docker inspect lên logs.
- [ ] Container metadata/Image Config/PodSpec không có secret literal ngoài trường hợp ngoại lệ đã review; Docker/CRI socket và API access được bảo vệ.
- [ ] Process chỉ nhận environment variables cần thiết; subprocess/SDK/plugin không kế thừa credential không liên quan.
- [ ] Secret file mount read-only và quyền đọc đúng UID/GID/group/LSM; các volume/CSI path được kiểm chứng trên môi trường thực.
- [ ] Secrets không được đưa vào `$HOME`, tmp/cache, core/heap dumps, debug artifacts hoặc container writable layers ngoài kế hoạch quản lý.

### 17.4. Kubernetes Secret, IAM và rotation

- [ ] `data` base64 **không được xem là encryption**; etcd encryption at rest, API TLS, RBAC và audit được kiểm chứng.
- [ ] Phân quyền `get/list/watch secrets` hẹp; review cả `create/update Pods/Deployments`, `exec`, ephemeral debug access và quyền gián tiếp.
- [ ] Không lưu credential literal trong `env.value` của PodSpec/Helm/GitOps; nếu có `secretKeyRef` thì hiểu process vẫn nhận secret như env.
- [ ] Nếu dùng Secret volume, app thực sự đọc từ file và có kế hoạch reread/reload; `subPath`, provider/CSI behavior và propagation latency được thử.
- [ ] Nếu dùng env injection, có controlled rollout/restart và test old credential bị revoke sau rotation.
- [ ] Dedicated ServiceAccount và cloud IAM quyền tối thiểu; `automountServiceAccountToken: false` khi workload không cần Kubernetes API.
- [ ] Registry pull/push/signing/DB credentials có **scope/TTL khác nhau**, không dùng cùng token quyền rộng cho nhiều nhiệm vụ.

### 17.5. Logging, detection và incident response

- [ ] App/middleware/SDK/proxy dùng structured log **field allowlist**, không log Authorization/Cookie, body chứa secret, raw DSN, full env hoặc exception có credential.
- [ ] Log collector/SIEM/DLP có sanitization bổ sung, quyền xem/export/retention giới hạn và không coi UI masking là xóa raw storage.
- [ ] Có canary giả/test fixture vô hiệu; test absence trên stdout/stderr, CI output, tracing, exported logs và notifications theo phạm vi.
- [ ] Runtime/CI/audit có metadata đủ điều tra (actor, workload, image digest, key ID được phép, action, request ID, time), không đưa raw token vào event.
- [ ] Có alert về secret-in-layer/log/CI, quyền registry bất thường, token/SA misuse và credential gần hết hạn.
- [ ] Playbook leak có **owner và quyền revoke**, containment, rotate/cutover, access investigation, bản sao trong logs/caches/artifacts, evidence protection và postmortem.
- [ ] Khi xác nhận secret thật đã bị lộ, không đánh dấu resolved chỉ vì message đã bị xóa hoặc mask rule đã được thêm.
- [ ] Mọi kiểm thử và incident ticket có `expected/observed`, environment, evidence reference, confidence; **không lưu secret thật** trong report.
- [ ] Ngoại lệ có scope, hạn hết, approver và remediation; cập nhật khi image/CI/Pod/secret store/identity/log pipeline thay đổi.

## Tài liệu tham khảo kỹ thuật

Để triển khai trên các phiên bản platform khác nhau, hãy đối chiếu tài liệu chính thức và **kiểm thử trên đúng runtime/cluster**, đặc biệt đối với BuildKit secrets, Docker Compose secrets và việc cập nhật Kubernetes Secret volumes:

1. [Docker Build secrets và SSH mounts](https://docs.docker.com/build/building/secrets/).
2. [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/).
3. [Docker Compose — sử dụng secrets](https://docs.docker.com/compose/how-tos/use-secrets/).
4. [Kubernetes — Secret concept và lưu ý bảo mật](https://kubernetes.io/docs/concepts/configuration/secret/).
5. [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).
6. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).
7. [OWASP Cheat Sheet — Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
8. [OWASP Cheat Sheet — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## Kết luận

**Bí mật có thể bị lộ dù container chạy non-root, rootless, dùng read-only filesystem và image đã qua scan.** Ba kênh cần được kiểm soát đặc biệt là **biến môi trường** (process memory, child inheritance, runtime metadata), **dòng lệnh** (literal history, shell expansion, argv, debug trace) và **nhật ký** (ứng dụng, CI, proxy, collector, SIEM, export, alert). Các kênh có ranh giới truy cập khác nhau, nhưng đều có thể biến một credential cấp cho đúng consumer thành một dữ liệu có nhiều người/ứng dụng được phép nhìn thấy hơn.

Trong `DEVSECOPS_CONTAINER_SECURITY`, giải pháp không chỉ là “đổi env thành file” hoặc “mask token trong dashboard”, mà là **giảm nhu cầu static credential → cấp quyền ngắn hạn/đúng scope → truyền qua secret manager, workload identity hoặc file/stdin được công cụ hỗ trợ → không đưa value vào image, argv hoặc logs → kiểm chứng bằng canary giả và negative tests → giám sát và revoke/rotate khi có sự cố**. Một hệ thống đáng tin phải chứng minh cả **consumer hoạt động đúng** và **credential không xuất hiện trong các kênh ngoài ý định đã xác định**, đồng thời có owner, bằng chứng và kế hoạch ứng phó cho những trường hợp giới hạn của kiểm soát.
