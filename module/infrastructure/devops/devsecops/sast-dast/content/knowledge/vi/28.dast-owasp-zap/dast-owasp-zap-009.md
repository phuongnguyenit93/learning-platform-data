# Tích hợp chạy headless hoặc container trong CI

Một nhóm DevSecOps muốn thêm **OWASP ZAP** vào pipeline CI cho ứng dụng Java/Spring Boot có SPA TypeScript. Trên máy kỹ sư, ZAP chạy giao diện đồ họa và tìm thấy một số cảnh báo. Khi chuyển vào GitHub Actions, nhóm khởi động container ZAP và quét `http://localhost:8080`, thấy **0 alerts**, rồi đánh dấu Quality Gate thành công. Thực tế, `localhost` trong container ZAP có thể chỉ chính container, không phải ứng dụng staging. Ở một pipeline khác, scanner truy cập được trang đăng nhập nhưng không vào được API cần xác thực; kết quả “0 vulnerabilities” vẫn không có ý nghĩa với các route riêng tư.

Tích hợp **DAST headless hoặc container** không chỉ là chạy một lệnh `docker run`. Bài toán thực là tạo một phép kiểm bảo mật **có phạm vi được phép, đúng build, đúng mạng, đúng phiên đăng nhập, đủ dữ liệu thử nghiệm, đủ bằng chứng và trả trạng thái CI trung thực**. Đặc biệt phải phân biệt **passive scan** với **active scan**, bởi active scan gửi các request thử nghiệm có khả năng thay đổi trạng thái ứng dụng.

Bài này thuộc chương **DAST với ZAP** của module **DEVSECOPS_SAST_DAST**, kết nối mục tiêu phân biệt **SAST** với **DAST**, kiểm mã nguồn bằng **Semgrep/CodeQL**, kiểm ứng dụng chạy bằng **ZAP**, đọc và xác minh cảnh báo, xử lý false positives, và đưa các phép kiểm vào **CI/CD**.

> **An toàn và phiên bản:** Chỉ quét môi trường và tài khoản đã được cấp phép, ưu tiên ephemeral staging với dữ liệu giả. Không dùng active scan mặc định trên production hoặc hệ thống khách hàng. Các lệnh và cấu hình dưới đây là **ví dụ dành cho lab**, không được thực thi khi biên soạn bài; phải đối chiếu `-h`/`--help` và tài liệu ZAP chính thức của image/tag đã pin trước khi đưa vào production. Tên script/option, AF job parameters, report templates, login mechanisms và exit-code behavior có thể thay đổi theo phiên bản. Không tắt xác thực ZAP API hoặc mở daemon không hạn chế trên Internet.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **headless**, **daemon**, **ZAP packaged scans** và **Automation Framework** khác nhau ở đâu.
2. Phân biệt **Baseline Scan**, **Full Scan**, **API Scan** và **Automation Framework jobs**, nhất là sự khác biệt giữa spider/passive/active.
3. Dựng luồng CI: deploy ứng dụng → kiểm readiness → seed dữ liệu → xác minh auth → chạy ZAP → thu evidence → áp security gate → cleanup.
4. Hiểu container networking: `localhost`, service DNS, Docker bridge network, service container, host port và reverse proxy.
5. Định nghĩa scope bằng **origin/host/port/path/method**, Context, include/exclude rules và test identities.
6. Chạy ví dụ **Docker ZAP Baseline** có mount reports, mã thoát và giới hạn thời gian rõ.
7. Viết cấu hình **Automation Framework YAML** cho crawl, chờ passive scan và xuất report với đúng luồng target.
8. Biết khi nào cần **API schema import**, spider/browser AJAX và authenticated Context, thay vì chỉ crawl homepage.
9. Đặt nguyên tắc bảo vệ **secrets, cookies, HAR, HTTP history, SARIF/JSON/HTML reports** trong CI.
10. Phân biệt **scanner execution success**, **scan coverage success** và **security verdict**.
11. Xử lý exit codes/cảnh báo theo policy để **scan error** hoặc **auth failure** không thành security PASS.
12. Đánh giá false positive/negative, dedup với Semgrep/CodeQL và điều chỉnh pipeline theo risk.
13. Đọc mẫu GitHub Actions/Compose/GitLab–Jenkins theo kiến trúc, không máy móc sao chép.
14. Thiết kế CI jobs an toàn, có timeout, rate limit, evidence retention, cleanup và kiểm chứng bản sửa.

## 2. SAST và DAST kiểm những thứ khác nhau

**SAST** như Semgrep/CodeQL phân tích source, AST hoặc dataflow mô hình hóa. **DAST** như ZAP quan sát hệ thống đang chạy qua HTTP/browser/API, không cần toàn bộ source, nhưng cần **đúng target và reachable behavior**.

| Câu hỏi bảo mật | SAST có thể giúp | ZAP DAST có thể giúp | Giới hạn |
|---|---|---|---|
| Có nối input vào SQL raw không? | Semgrep pattern, CodeQL taint | Kích hoạt route để quan sát phản ứng | DAST có thể không chạm tới hidden route; SAST phụ thuộc models |
| Cookie có `Secure/HttpOnly/SameSite` ở response cuối không? | Cấu hình Spring/source | Quan sát `Set-Cookie` sau ingress | SAST có thể không thấy proxy override |
| DOM XSS chỉ xảy ra khi SPA tương tác? | Tìm raw DOM sinks | Browser/AJAX exploration có thể kích hoạt | HTTP crawler thuần có thể bỏ sót |
| API có chặn user A đọc object B không? | Xem guard/code policy | Test A/B có expected outcomes | Generic ZAP không tự biết owner/share policy |
| Vulnerable dependency có trong code? | SCA/SAST/source inventory | Chỉ có thể quan sát một số behavior | Không dùng ZAP thay SCA |
| SSRF phụ thuộc runtime DNS/redirect? | Tìm URL→HTTP sink | Targeted test với sandbox/OAST đã duyệt | Active test có thể gây outbound hoặc side effects |
| Error response qua gateway có lộ stack trace? | Source/config patterns | Kiểm response trên deployment thật | Phải thực sự tới đúng route |

**Không được lấy “ZAP 0 alerts” phủ định findings của SAST** nếu ZAP chưa vào đúng route, chưa đăng nhập hoặc chưa gửi loại request làm vấn đề lộ ra.

## 3. Bốn cách vận hành ZAP không cần GUI

### 3.1. Headless / daemon

ZAP chạy **không có giao diện đồ họa**, thường dưới dạng daemon hoặc command-line process để CI, API client hay script điều khiển. Có thể tạo session, cấu hình Context/auth, crawl, scan, lấy alerts và report.

- **Ưu:** Có thể tùy biến workflow, APIs, scan policy và multiple passes.
- **Nhược:** Tự chịu trách nhiệm readiness, auth session, lifecycle/timeout, API auth và cleanup.
- **Lưu ý:** Một process ZAP daemon sống lâu có thể giữ sessions, history và cookies; ephemeral runner/container giúp cô lập từng run.

### 3.2. ZAP packaged scans

ZAP cung cấp những script/entrypoint đóng gói cho tình huống CI phổ biến:

- `zap-baseline.py`: crawl với traditional spider trong thời lượng xác định rồi thực hiện **passive scanning** trên responses quan sát được; không chủ động attack target theo semantics baseline.
- `zap-full-scan.py`: crawl và tiến hành **active scanning**, cần môi trường/scope được cấp phép và giới hạn tác động.
- `zap-api-scan.py`: nhập API definitions (ví dụ OpenAPI/SOAP/GraphQL tùy hỗ trợ của phiên bản) và scan endpoints; có chế độ an toàn chỉ passive theo option tương ứng.

Các scripts tiện cho workflow đơn giản; tuy nhiên **khả năng authentication, AJAX, API request coverage và nhiều contexts** thường cần cấu hình bổ sung hoặc Automation Framework.

### 3.3. Automation Framework (AF)

AF là cách **khai báo YAML theo jobs**: môi trường/Context → import/crawl → passive scan wait → active scan (nếu cho phép) → tests/alerts → report. Nó giúp review version-controlled security workflow hơn việc gọi một chuỗi API rời rạc.

### 3.4. ZAP container

**Container chỉ là packaging và isolation**, không quyết định passive/active. Bên trong container có thể chạy packaged scan, `zap.sh -daemon` hoặc `zap.sh -cmd -autorun ...`.

**Sai lầm:** “Đã chạy Docker thì có nghĩa scan headless, an toàn và đầy đủ.” Không. Container vẫn có thể chạm production, mất auth, giữ artifacts nhạy cảm hoặc chạy active checks ngoài scope nếu cấu hình sai.

## 4. Kiến trúc DAST trong CI/CD

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Build + deploy ephemeral staging"]
    B --> C["Ready gate\nhealth + app identity + dependencies"]
    C --> D["Seed synthetic fixtures\nroles/tenants/objects"]
    D --> E["Verify login/session/authorization"]
    E --> F["Choose approved scan plan"]
    F --> G["ZAP container/headless"]
    G <--> H["Allowlisted staging routes"]
    G --> I["Findings + coverage + diagnostics"]
    I --> J["Redact and classify evidence"]
    J --> K{"Execution + coverage + policy?"}
    K -->|"PASS"| L["Merge/release within declared scope"]
    K -->|"FAIL/INCONCLUSIVE"| M["Fix/triage + rerun"]
    L --> N["Revoke QA tokens + cleanup"]
    M --> N
```

**Kỹ thuật chạy ZAP chỉ là một stage.** Nếu ứng dụng chưa ready hoặc login chưa được xác minh, scanner có thể “thành công” về tiến trình nhưng không kiểm được business routes.

### 4.1. Một CI run phải trả lời năm câu hỏi

1. **What build?** Staging đang chạy đúng image/commit của PR?
2. **What scope?** ZAP được phép chạm những hosts/methods/paths nào?
3. **Which identity?** Anonymous, test viewer, test editor, test admin... đã login thành công?
4. **What coverage?** Những endpoints/operations/risk cases bắt buộc có evidence được test chưa?
5. **What verdict?** Chỉ khi execution và coverage hợp lệ mới được dựa alerts để quyết định PASS/FAIL.

## 5. Preflight: những điều kiện bắt buộc trước khi quét

| Điều kiện | Cách xác minh | Khi thiếu |
|---|---|---|
| Target được cấp phép | Approved host/environment + owner | `SCOPE_NOT_APPROVED` |
| Build chính xác | Version/commit endpoint hoặc deployment metadata | `WRONG_TARGET_BUILD` |
| Application ready | Health readiness + functional endpoint | `APP_NOT_READY` |
| Database/migrations/queue ready | Kiểm dependency theo ứng dụng, không chỉ TCP open | `DEPENDENCY_NOT_READY` |
| Test data | Fixture có object/role/tenant và run namespace | `SEED_INVALID` |
| Authentication | Positive control user→own object và session indicator | `AUTH_NOT_VERIFIED` |
| Negative auth control | User A→B denial và B→B success khi BOLA test là bắt buộc | `AUTHZ_NOT_VERIFIED` |
| Network | ZAP container kết nối đúng app DNS/port/TLS | `TARGET_UNREACHABLE` |
| Scope exclusions | Không chạm destructive/admin/prod operations | `SCOPE_UNSAFE` |
| Secrets/retention | Tokens masked, report storage ACL/TTL | `DATA_POLICY_BLOCKED` |
| Scan budget | Bounded time, rate, concurrency | `BUDGET_NOT_SET` |
| Required analyzer checks | Spider/API auth/import/active policy rõ | `COVERAGE_PLAN_MISSING` |

### 5.1. Liveness không bằng readiness

- **Liveness:** process còn sống.
- **Startup:** process bắt đầu được.
- **Readiness:** service sẵn sàng phục vụ requests.
- **Functional readiness cho DAST:** login, database fixtures, gateway route, session/CSRF và role policy đã sẵn.

Một HTTP `200` của `/health` chưa chứng minh `/api/private/documents` đang hoạt động với test user. DAST-ready cần **positive controls** và đôi khi chờ eventual consistency.

### 5.2. Không dùng tài khoản người thật

Đối với workflow CI, tạo test identities hạn chế quyền, có TTL, đủ roles/tenants để kiểm. Admin/provisioner credential chỉ dùng tại stage seed có kiểm soát, **không đưa vào ZAP scan context** nếu không cần.

### 5.3. Fixture phải an toàn và cách ly

Dùng namespace theo CI run như `qa-run-427`; object IDs không trùng production; dữ liệu giả; idempotent seed/update; cleanup có lưu audit. Nếu staging trỏ nhầm production database hoặc xử lý job ngoài sandbox, **dừng scan**.

## 6. Scope: giới hạn nơi ZAP được phép chạm

Scope không chỉ là domain. Với một ứng dụng có nhiều microservices, redirects, CDN, WebSockets hoặc callback integrations, DAST có thể đi ngoài dự kiến.

### 6.1. Nhận diện target

```yaml
authorizedTarget:
  environment: isolated-staging
  origin: "http://app:8080"
  allowedHosts:
    - app
  allowedPorts:
    - 8080
  allowedPaths:
    - "^http://app:8080/api/.*$"
    - "^http://app:8080/ui/.*$"
  excludedPaths:
    - "^http://app:8080/admin/delete-all$"
    - "^http://app:8080/api/payments/settle$"
  requiredPrincipals:
    - viewer-a
    - viewer-b
  maxDurationMinutes: 15
  activeScanAllowed: false
```

**Đây là schema quy định phạm vi giả do bài viết đặt ra, không phải ZAP Context YAML chạy trực tiếp**. Khi dùng ZAP, phải map vào Context include/exclude patterns, scan plan, app ingress/method restrictions và network policy thực.

### 6.2. Tránh quét nhầm qua redirects

Một login flow có thể redirect sang external IdP, một endpoint có thể redirect `https://api.example.test`. Phải xác định:

- Trang/domain IdP có trong phạm vi được phép hay không (thường không).
- Có cần auth via browser/manual import hay token trước?
- ZAP có giữ user/session mà không gửi Authorization header tới host ngoài scope không?
- Các redirects tới production có bị chặn ở proxy/network?
- OAST collaborator hoặc webhook có làm target gửi request ra ngoài không?

**Không cho ZAP tự do đi theo mọi host** từ một URL đầu vào.

### 6.3. Exclusion phải có hiệu lực ở nhiều lớp

- ZAP Context include/exclude.
- Spider, AJAX spider, active scan policies và import API spec.
- Reverse proxy/routing firewall/allowlist.
- Auth identity quyền hạn chế.
- Application test feature flags để disable external side effects.
- Test assertions xác nhận không có mutation nguy hiểm.

Một URL bị exclude khỏi spider không nhất thiết bảo đảm mọi script/job/plugin khác không gọi tới nó nếu cấu hình riêng sai. Kiểm outbound logs theo scope.

## 7. Container networking: lỗi `localhost` phổ biến

`localhost` luôn chỉ về **network namespace của tiến trình đang thực thi**.

| Scanner chạy ở đâu? | `localhost` trỏ tới | Cách chỉ target thường dùng |
|---|---|---|
| ZAP process trên cùng host với app | Host đang chạy ZAP | `http://127.0.0.1:8080` nếu app cũng bind host đó |
| ZAP container riêng; app ở container khác | **ZAP container** | Docker network DNS: `http://app:8080` |
| ZAP container; app ở host | ZAP container | `host.docker.internal` tùy OS/setup, hoặc gateway routing cấu hình rõ |
| GitHub Actions job trên VM; app là service container có published port | Job VM | `localhost:<published-port>` từ job VM; container-to-container lại khác |
| GitHub Actions job chạy trong container với service container | Job container | Service hostname + container port trên network chung |
| Kubernetes pod quét service | Pod của ZAP | Kubernetes Service DNS + port |

**Đừng dùng `localhost` trong ZAP Docker command nếu app ở container khác**, trừ khi bạn đã cố ý chia sẻ network namespace và chứng minh đúng topology.

### 7.1. Docker user-defined bridge

Khi cả `app` và `zap` nằm trên **cùng user-defined network**, Docker DNS cho phép tìm app qua container name/service alias:

```text
network: zap-ci-427
  app (service DNS: app, port 8080)
  zap (client sees http://app:8080)

No need to publish app port to the public Internet.
```

### 7.2. `host.docker.internal` không phải lựa chọn portable tuyệt đối

Tên này thường hỗ trợ trên Docker Desktop; trên nhiều Linux setups cần cấu hình `host-gateway`/mạng riêng phù hợp. Cách ổn định cho CI là **đặt ZAP và app trên cùng Docker network** hoặc dùng service DNS/ingress được cấu hình rõ.

### 7.3. Một cổng mở chưa chứng minh đã tới đúng app

Có thể ZAP chạm service khác trên port 8080 hoặc trang proxy lỗi. Preflight nên so:

- Host/service alias và TLS certificate.
- Version/commit marker trong health/metadata endpoint.
- Đúng route khác homepage.
- Có login/session activity của fixture user.
- Response/body marker giả dự kiến.

## 8. Các packaged scan: chọn đúng chế độ

### 8.1. Bảng tổng hợp

| Workflow | Thao tác chính | Nguy cơ tác động | Trường hợp phù hợp |
|---|---|---|---|
| **Baseline scan** | Traditional spider + passive scanning | Crawl có thể kích hoạt GET side effects; không chủ động gửi attack payload | PR smoke/low-impact DAST trong staging được phép |
| **Full scan** | Spider + active scan | Có thể fuzz, mutate state, tiêu tốn tài nguyên | Release candidate trên isolated disposable staging |
| **API scan** | Nhập API definition rồi scan operations | Active theo chế độ; có `safe` passive-only option | Service OpenAPI/GraphQL/API schema |
| **AF custom pipeline** | Tự định nghĩa import/spider/auth/scan/report/tests | Phụ thuộc jobs bạn bật | Complex SPA/API/auth/CI policy |
| **ZAP daemon + API client** | Gọi API từng bước | Phụ thuộc caller/scripts | Workflow cần orchestration chặt |

### 8.2. Baseline không có nghĩa không có side effect

Dù **passive** scanner chỉ đọc request/response đã quan sát, **spider vẫn gửi HTTP requests**; một ứng dụng thiết kế sai có thể gắn thao tác xóa vào GET hoặc trigger email/webhook khi crawler theo link. Chỉ dùng trên staging được cấp phép, có excludes và dữ liệu giả.

### 8.3. Full scan không bao giờ bật chỉ vì “security tốt hơn”

Active scan có thể tạo nhiều request, thay đổi dữ liệu, vượt rate limit, gọi chức năng nhạy cảm hoặc ảnh hưởng hệ phụ thuộc. Phải:

1. Có explicit approval.
2. Giới hạn targets, methods, profiles, identities.
3. Tách staging/DB/queue khỏi production.
4. Đặt rate/time/scan policy và excluded operations.
5. Ghi rollback/cleanup.
6. Đo mức ảnh hưởng và dừng khi có unexpected mutations.

Một pipeline PR public/fork không nên tự chạy active scan với privileged credentials và target tùy ý.

## 9. Packaged Baseline trong Docker: ví dụ đầu tiên

Ví dụ giả định app test đã sẵn sàng trên **container/service alias `app` port 8080** và ZAP có quyền vào cùng Docker network `zap-ci-427`. Dữ liệu trả về hoàn toàn giả. Lệnh dưới dành cho POSIX shell trên CI; cần điều chỉnh quoting/mount paths ở Windows.

```bash
# Lab-only. Network and app must already exist and be authorized.
# Create a writable report directory on the CI host.
mkdir -p ./zap-artifacts

# Pin an approved ZAP image version/digest in real CI.
docker run --rm \
  --name zap-baseline-427 \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
    -t "http://app:8080" \
    -m 2 \
    -J baseline.json \
    -r baseline.html
```

**Cảnh báo:**

- Image tag `stable` dùng để minh họa cú pháp. Trong CI thật cần **pin digest hoặc phiên bản đã được kiểm thử**, ghi lại provenance; không dùng tag di động cho baseline release nếu policy yêu cầu reproducibility.
- `zap-artifacts` chỉ là thư mục **được mount**; ZAP container cần quyền ghi tương ứng. Một số runner/image có khác UID, permission cần cấu hình an toàn.
- `-m 2` thường giới hạn **spider duration (phút)** của packaged baseline, không phải tổng timeout của cả job. CI vẫn cần **job-level timeout**.
- `-J`/`-r` đặt tên report JSON/HTML; xác minh option semantics của script trong image đã pin.
- ZAP report có thể ghi URLs, headers hoặc evidence nhạy cảm, **không tự public upload toàn bộ file**.
- ZAP từ container phải gọi `http://app:8080`, không phải `http://localhost:8080` trong ví dụ này.

### 9.1. Đọc kết quả một cách có trách nhiệm

Nếu script trả `0` và `baseline.json` có 0 alerts, vẫn phải xác minh:

- ZAP đã có HTTP traffic tới đúng app?
- Spider có khám phá expected API routes hay chỉ homepage?
- URL include/exclude có đúng?
- Đã login với user cần kiểm chưa?
- `passiveScan-wait` hoặc packaged script đã chờ passive queue xử lý xong?
- Có request failures, redirects, `401`/`403`, exceptions không?
- Có đủ những controls/rule IDs bắt buộc trong rule configuration không?

**0 alerts có thể là 0 cảnh báo trong phạm vi crawler nhìn thấy, không phải ứng dụng an toàn tuyệt đối.**

## 10. Packaged scan options và chính sách cảnh báo

ZAP packaged scripts được thiết kế để tạo **report + trạng thái tiến trình** và có cơ chế **rule configuration**. Một số tham số thường gặp:

| Tham số | Vai trò thường gặp | Cần kiểm |
|---|---|---|
| `-t` | URL/API definition target | Có thuộc scope/đúng network? |
| `-m` | Giới hạn thời gian spider ở một số packaged scans | Có thêm job-level timeout? |
| `-r` | Xuất HTML report | Có leak HTTP evidence/token? |
| `-J` | Xuất JSON report | Output có ổn định đủ để parse bằng CI version đang dùng? |
| `-w` | Xuất Markdown report (nếu script hỗ trợ) | Không tự upload raw report |
| `-c` | Nạp rule configuration từ local file | Version/rule IDs/action có được review? |
| `-g` | Sinh template rule config của packaged script | Review template trước khi dùng |
| `-j` | Có thể dùng AJAX spider trong một số packaged scans | Browser runtime/quota/network hỗ trợ? |
| `-z` | Truyền options bổ sung cho ZAP startup | Không tắt API key/đưa secrets vào logs |
| `-I` | Một số packaged scans cho phép ignore WARN exit code | Không dùng để che mandatory security rules |
| `-n` / `-U` | Context và user theo workflow được hỗ trợ | Context/auth identity đã verify? |

**Không có nghĩa mọi option áp cho mọi script/phiên bản.** Đối chiếu `zap-baseline.py -h`, `zap-full-scan.py -h` và `zap-api-scan.py -h` của image đã pin. Không lấy bảng này thay CLI help.

### 10.1. Rule config không nên là danh sách tắt cảnh báo

Một packaged script có thể dùng file config với rule IDs và hành động như `IGNORE`, `WARN` hoặc `FAIL`. Sinh template bằng `-g` rồi review cùng AppSec thay vì tự đoán ID. Ví dụ **định hướng policy**, không phải file config hoàn chỉnh:

```text
Required verified rule IDs:
  agreed high-confidence issues -> FAIL
  low-confidence/informational   -> WARN
  false positives with review    -> narrow approved exclusion

Critical missing rule or parse error:
  INCONCLUSIVE_COVERAGE, never PASS

No blanket IGNORE or -I on all warnings
```

**Rule ID là định danh sản phẩm/phiên bản**, có thể thay hoặc không có trong add-ons đang cài. Không gán `10020` là một vấn đề cụ thể nếu chưa mở chính xác rule/alert trong phiên bản sử dụng.

### 10.2. Không dùng exit code làm toàn bộ security verdict

Các packaged scan thường có convention **0 = không có FAIL/WARN theo chính sách, 1 = có FAIL, 2 = có WARN nhưng không có FAIL, 3 = lỗi khác**, nhưng hãy xác nhận trong script release đang chạy. Kể cả khi convention đó đúng:

- `0` không tự chứng minh crawling/authorization/route coverage.
- `2` có thể là warning review chứ không phải lỗ hổng chặn release.
- `3` là scanner/infrastructure failure, không phải “không có vulnerabilities”.
- Một số CI systems có thể nuốt exit code nếu dùng `|| true`, `continue-on-error` hoặc pipe không có `pipefail`.
- `-I` có thể đổi cách WARN ảnh hưởng exit code mà **không** loại findings trong report.
- Nếu custom wrapper tự chuyển mọi exit code thành `0`, gate đã mất tín hiệu.

Luôn tách **execution status, coverage status và risk verdict** như các trường riêng.

### 10.3. Phiên bản được pin tạo khả năng so sánh

```yaml
scannerProvenance:
  product: OWASP ZAP
  image: "ghcr.io/zaproxy/zaproxy"
  imageTag: "approved-pinned-version"
  imageDigest: "record-actual-sha256"
  packagedScript: "zap-baseline.py"
  scriptOptions: "recorded-and-redacted"
  addOnVersions: "record-from-run"
  scopePolicyVersion: "zap-ci-policy-v3"
```

Không đưa `imageDigest` giả vào pipeline như bằng chứng integrity. CI thật cần pin digest/verified release và lưu digest mà engine thực chạy.

## 11. Full Scan: thêm active scan chỉ khi được phép

Full Scan có thể dùng khi target là **môi trường staging tách biệt**, fixture có thể xóa, credentials giới hạn và chương trình quét cho phép active probes. Không dùng mặc định cho mọi PR vào hệ production.

### 11.1. Ví dụ full scan *không dùng production*

```bash
# Only an isolated throwaway app with explicit active-scan approval.
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-full-scan.py \
    -t "http://app:8080" \
    -J full-scan.json \
    -r full-scan.html
```

Ví dụ nêu cách gọi script, **không khuyến khích thực thi trước các safety gates**. Khi vận hành, phải pin digest, dùng Context/scan policy hẹp, giới hạn request rate/concurrency/duration, block outbound ngoài scope và có test identity riêng.

### 11.2. Active scan làm gì khác passive?

- **Passive:** Phân tích HTTP messages đã quan sát, không gửi attack request bổ sung chỉ để thực hiện passive rules. Nhưng crawler đứng trước nó vẫn **gửi requests**.
- **Active:** Scanner chủ động thay đổi request/input để kiểm risk; có thể gọi operations nhiều lần hoặc tạo dữ liệu ngoài ý muốn.
- **Authenticated active:** Session có quyền sửa dữ liệu có thể tăng tác động của probe.
- **AJAX/browser:** Có thể click/submit form; dù không bật active rules, browser automation cũng có thể gây mutation.

**Không đánh giá mức tác động chỉ qua tên “baseline”, “passive” hay “spider”.** Đọc hành vi của toàn workflow và thiết kế ứng dụng thử nghiệm tránh destructive operations.

### 11.3. Active scan có thể làm sai business data

Các endpoint nhạy cảm cần loại hoặc mock:

- `POST /payments/settle`, gửi tiền, tạo giao dịch.
- `DELETE /users/{id}` hoặc bulk delete.
- Upload file có processing bên ngoài.
- Tạo email/SMS tới khách hàng thật.
- Webhooks/outbound integrations.
- Trigger tạo job dài hoặc dữ liệu lớn.
- Logout/revoke token hoặc rotate secrets.
- Admin settings/config changes.

Khi có endpoint chỉ an toàn với một số parameters/methods, cần chính sách chính xác hơn regex path và account least privilege; có thể tách active scan chỉ cho một subset.

## 12. API Scan: OpenAPI/GraphQL không thay việc kiểm danh tính

Nhiều API không có HTML links; chỉ spider trang chủ có thể không chạm tới `POST /api/documents`, các routes cần headers/body hoặc GraphQL mutations. Một **API definition** giúp ZAP biết operations và inputs.

### 12.1. OpenAPI phải thuộc đúng app/version

Trước khi dùng API scan, xác minh:

- `openapi.json` chính xác của build đang chạy.
- `servers` và URLs không trỏ production.
- `paths`/HTTP methods/schema đầy đủ.
- Required headers/content types, auth schemes được thiết lập đúng.
- Unsupported constructs, external refs hoặc schema import warnings được ghi.
- Disabled endpoints và destructive operations được loại khỏi active probes.
- API schema có thể thiếu runtime routes do feature flags/deployment drift.

### 12.2. Ví dụ API scan safe mode

```bash
# Lab-only: OpenAPI document served by the isolated app.
# -S is typically the packaged API scan safe mode (skip active scan).
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
    -t "http://app:8080/v3/api-docs" \
    -f openapi \
    -S \
    -J api-passive.json \
    -r api-passive.html
```

**Vui lòng xác nhận** `-f openapi` và `-S` trong version đã pin. Mục tiêu đây là API import + passive-only mode, **không** một active fuzz pass. Tài liệu chỉ minh họa command; kết quả/coverage chưa được thực thi.

### 12.3. API Scan active phải có quyết định riêng

Khi không dùng safe option, API packaged scanning có thể active scan operations theo logic script/add-ons. Vì vậy một config khác biệt chỉ một flag có thể tăng tác động đáng kể. Chỉ bật active sau risk approval, với isolated fixtures, route exclusions và network safety gates.

### 12.4. GraphQL cần nghĩ đến operation-level coverage

Một endpoint `POST /graphql` có thể biểu diễn hàng chục operations. Import schema không đảm bảo ZAP đã gửi đúng queries/mutations, auth headers, nested object IDs hay BOLA checks. Cần:

- Operation inventory: queries, mutations, field-level permissions.
- Viewer/editor/admin/tenant test identities.
- Input variables có fixture phù hợp.
- Positive/negative controls cho private objects.
- Loại mutations có side effects khỏi generic active scan.
- Tách GraphQL errors trong HTTP `200` khỏi security PASS.

Nếu schema introspection bị tắt ở staging, có thể cung cấp tài liệu schema được phê duyệt hoặc targeted test scripts, không mở introspection production tùy tiện.

## 13. ZAP Automation Framework: YAML mô tả chuỗi jobs

Đối với workflow nhiều bước và cần version-control, **Automation Framework (AF)** thường rõ ràng hơn việc chạy các API calls rời:

```text
Environment:
  - one or more Contexts (URL patterns, auth, session)
  - variables and script settings
  - policies, failOnError / failOnWarning where supported

Jobs:
  - import OpenAPI/GraphQL if needed
  - spider / spiderAjax if appropriate
  - passiveScan-wait
  - activeScan only with explicit permission
  - report
  - tests / assertions of alert counts or rules
```

Tính năng/joblists/parameter names **phụ thuộc ZAP version/add-ons**. Lệnh `zap.sh -cmd -autorun <plan.yaml>` là cách phổ biến chạy Automation Framework rồi thoát; các phiên bản có thể có cách invocation khác. Không nhầm AF YAML với Compose YAML.

### 13.1. AF và packaged scans khác nhau thế nào?

| Khía cạnh | Packaged scripts | Automation Framework |
|---|---|---|
| Dễ chạy baseline | Rất tiện | Cần viết YAML plan |
| Các bước tự định nghĩa | Giới hạn theo scripts/options | Tường minh theo job types |
| Auth/context nhiều user | Có options, có thể cần context file | Context/user cấu hình trong plan theo support |
| JSON/HTML reports | Options sẵn | Job report, template định nghĩa |
| Scope control | Target/options/config | Env Context/include/exclude, job-specific |
| Regression review | Shell args + generated config | Code review YAML plan |
| Active scan safety | Chọn script và options | Chủ động include/exclude job active |
| Failure policy | Exit code convention | AF error/warning/tests semantics |

Chọn giải pháp đơn giản nhất vẫn đáp ứng requirements, không giả định Automation Framework luôn nhiều detection hơn.

## 14. Minimal Automation Framework plan: crawl + passive + report

Ví dụ **chỉ cho test app được cấp phép**:

```yaml
env:
  contexts:
    - name: ci-staging
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/admin/.*"
        - "http://app:8080/api/payments/settle"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: ci-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-html
      reportDir: /zap/wrk
      reportFile: zap-passive.html
```

### 14.1. Cách gọi AF qua Docker

Lưu YAML mẫu là `zap.yaml` trong **artifact directory đã mount**; công việc tạo file này do CI/repo quản lý, **bài viết không tạo file ngoài lesson Markdown**:

```bash
docker run --rm \
  --network zap-ci-427 \
  -v "$PWD/zap-plan:/zap/plan:ro" \
  -v "$PWD/zap-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/plan/zap.yaml
```

**Yêu cầu kiểm trước khi áp dụng:**

- `zap.sh`, job `spider`/`passiveScan-wait`/`report` và các fields YAML phải được xác nhận bằng ZAP AF docs của image đã pin.
- Plan không có **activeScan job**; spider vẫn có thể gửi request có side effects.
- ZAP Context `includePaths/excludePaths` dùng regex, cần kiểm anchored pattern và redirects.
- `failOnWarning: false` không đồng nghĩa bỏ qua all security risks; policy CI vẫn cần kiểm alerts/coverage độc lập.
- AF report template `traditional-html` phải tồn tại theo add-ons/image; chọn JSON report nếu CI cần parse.
- Phần AF plan không chứa secrets; auth config cần cơ chế secret injection có kiểm soát.
- Chạy thử trên fixture sandbox và review report/HTTP history trước khi cho pipeline production-like.

### 14.2. Thêm JSON report có kiểm soát

Có thể thêm một `report` job thứ hai, template JSON phù hợp image/add-ons, ví dụ `traditional-json` nếu release thực hỗ trợ:

```yaml
  - type: report
    parameters:
      template: traditional-json
      reportDir: /zap/wrk
      reportFile: zap-passive.json
```

Đây là **đoạn chèn trong `jobs`**, không phải YAML độc lập hoàn chỉnh. JSON report cần schema validation và redaction; **không** đánh dấu security PASS chỉ vì file có tên `zap-passive.json` tồn tại.

## 15. Context, authentication và session: ba lớp khác nhau

Một scanner chạy “authenticated” chỉ khi **mỗi request cần thiết được gửi với identity đúng** và session còn hợp lệ. Cấu hình Context không tự chứng minh user đã login.

### 15.1. Context

**Context** định nghĩa bộ URLs thuộc ứng dụng và có thể gắn auth/session/user/technology/exclusions. Cần:

- Base origin đúng app.
- Include/exclude paths tường minh.
- Auth method phù hợp form, HTTP auth, OAuth/OIDC hoặc scripts.
- Session management/cookies/token refresh theo stack.
- Logged-in/logged-out indicators đáng tin.
- Multiple users nếu cần phân quyền/tenant scenarios.
- Thời hạn và scope của user credentials.

### 15.2. Authentication

Đối với SPA/OIDC hoặc API bearer token:

- Login có thể cần browser redirect hoặc direct API flow được phép.
- CSRF token có thể là hidden form field hoặc header; không hardcode expired token.
- API JWT có expiration/refresh, cần rotation/refresh trong scan window.
- OAuth/OIDC redirects qua IdP ngoài scope: không active scan IdP.
- MFA/CAPTCHA không tự bypass; dùng approved QA auth arrangement/seeded session.
- Test session được tạo bởi trusted setup job; không gửi credentials qua CI logs.

### 15.3. Logged-in indicator

Không nên chỉ kiểm HTTP status `200` vì login page và GraphQL error có thể trả 200. Kiểm:

- Authenticated `/api/me` trả đúng `userId`/role/tenant.
- Protected route trả fixture marker đúng user.
- Anonymous/expired token bị deny theo policy.
- ZAP session/HTTP messages không bị redirect tới login.
- Scanner không mang identity sai sang request khác.
- Khi session hết hạn giữa scan, **abort/INCONCLUSIVE**, không tiếp tục đọc trang login rồi báo 0 vulnerabilities.

### 15.4. Role/tenant matrix nằm ngoài generic alert count

```text
A=viewer tenant 1 owner docA
B=viewer tenant 1 owner docB
C=viewer tenant 2 owner docC

A→docA : ALLOW (positive control)
B→docB : ALLOW (positive control)
A→docB : DENY (horizontal ownership)
A→docC : DENY (cross tenant)
A→shared docB : ALLOW only if explicit grant
Anonymous→docA : DENY
```

ZAP có thể dùng Context/users để crawl authenticated flows, nhưng **BOLA requires business-specific assertions**; kết hợp targeted API/Playwright tests. Không coi 403 cho mọi request là security success: cần positive control chứng minh endpoints thật reachable.

## 16. SPA/AJAX Spider và coverage browser

Traditional spider dựa vào links/forms ở HTTP/HTML. Một SPA có route sinh từ JavaScript, lazy loading hoặc authenticated navigation có thể cần **AJAX Spider/browser automation**. Tuy nhiên browser crawling không tự có:

- Đúng logged-in session và role.
- Đúng interaction sequence (modal, form, button, wizard).
- Đúng frontend build/feature flags.
- Data fixtures để hiện protected pages.
- Coverage cho hidden/private API operations.
- Kiểm DOM sinks theo từng context.
- Giới hạn click destructive forms.

### 16.1. Các dấu hiệu traditional spider thiếu coverage

- ZAP chỉ thấy `/`, `/login` và static assets.
- Browser traffic manual cho thấy nhiều `/api/**` nhưng ZAP history không có.
- SPA routes hoạt động sau JS router navigation, không có `<a href>`.
- API dùng POST hoặc GraphQL operations không được import.
- Protected data chỉ có sau seed/test role-specific claims.
- ZAP `401` hoặc redirect login cho API.

### 16.2. Phương án xử lý theo tầng

1. Import OpenAPI/GraphQL schema hợp lệ khi phù hợp.
2. Bật ZAP AJAX spider với browser runtime đã được kiểm.
3. Cung cấp authenticated session và verification steps.
4. Dùng Playwright trong lab để tạo navigation/requests đã được phép trước passive observations hoặc targeted tests.
5. Kiểm harvested routes từ network logs với **expected routes list**.
6. Loại destructive operations và đặt time budget.
7. Báo phần chưa thấy là `COVERAGE_GAP`, không coi 0 alerts là an toàn.

### 16.3. AJAX spider cũng có tác động

Browser automation có thể click “Delete”, “Send”, “Submit” hoặc logout nếu app vô tình trình bày dưới dạng link/button dễ crawl. Không bật auto-click trên production. Hãy dùng protected test flags, fixture identities, excludes và seed data có thể reset.

## 17. Headless daemon và ZAP API: bảo vệ control plane

Dùng ZAP API cho phép orchestrator thêm Context, import spec, spider, chờ passive/active scan rồi export report. Tuy nhiên **ZAP API là một control plane nhạy cảm**: có thể truy cập HTTP history, session data và kích hoạt scan.

### 17.1. Chạy ZAP daemon ở local trusted CI VM

Ví dụ minh họa nếu `zap.sh` có sẵn trên CI VM được phép:

```bash
# ZAP_API_KEY comes from trusted CI secret store.
# Do not echo/log the key; protect process arguments and host.
./zap.sh -daemon \
  -host 127.0.0.1 \
  -port 8090 \
  -config api.key="$ZAP_API_KEY"
```

Chỉ bind `127.0.0.1` nếu API client trên **cùng VM/network namespace**. Nếu scanner ở container và CI client bên ngoài, không đổi ngay thành `0.0.0.0` rồi publish công khai; phải dùng private network, firewall, API authentication và allowlisted API origins theo ZAP docs.

### 17.2. Khi API nằm trong Docker

- Nếu ZAP API client cũng ở cùng Docker user-defined network, dùng private service DNS, không public port.
- Nếu CI host cần gọi daemon, chỉ publish port trên interface cần thiết (ví dụ loopback), bảo vệ auth và network.
- Không tắt API key: tránh `api.disablekey=true` dù có thể thấy trong các ví dụ demo cũ.
- Giới hạn API address access, không cho bất kỳ website/host gọi API.
- Không giữ token/cookie trong daemon session sau run.
- Có liveness/ready check của daemon trước khi gửi API calls, job timeout và cleanup.

### 17.3. Đừng đưa secrets vào query strings/logs

Một API call ZAP có thể yêu cầu API key. Dù được truyền qua header hay parameter theo API/version, logs/proxy có thể giữ lại. Dùng secure client, secret masking, least privilege/short-lived keys và route giới hạn. Trong Docker command, args/env cũng có thể bị đọc bởi người có quyền máy; phải bảo vệ runner host và không sử dụng shared public runner cho secrets nhạy cảm.

### 17.4. Vì sao không điều khiển ZAP chỉ bằng sleep cố định?

```text
start zap
sleep 10
run scan
sleep 30
read results
```

Có thể chưa đủ khi CI chậm, hoặc lãng phí khi nhanh. Dùng **bounded polling** với readiness, job progress và completed statuses; khi timeout, kết quả `INCONCLUSIVE_TIMEOUT` thay vì giả định scan xong. Không block vô hạn và không gửi cảnh báo “không có lỗ hổng” khi scan chưa kết thúc.

## 18. Readiness và session preflight: chờ có điều kiện, không `sleep` mù

Khởi động container ứng dụng rồi lập tức gửi ZAP request có thể dẫn tới `Connection refused`, `502` hoặc trang maintenance. `docker compose depends_on` đơn thuần chỉ sắp thứ tự khởi động, **không bảo đảm functional readiness** nếu không có health checks/conditions phù hợp.

### 18.1. Readiness từ đúng network của ZAP

Trong CI cùng Docker network `zap-ci-427`, dùng một container HTTP client kiểm:

```bash
# Lab-only, using the same Docker network as ZAP.
NETWORK="zap-ci-427"
TARGET="http://app:8080"

ready=0
for attempt in $(seq 1 30); do
  if docker run --rm --network "$NETWORK" \
      curlimages/curl:8.11.1 \
      --fail --silent --show-error \
      --connect-timeout 3 --max-time 5 \
      "$TARGET/actuator/health/readiness" \
      >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "DAST_PRECONDITION_FAILED: app not ready" >&2
  exit 20
fi
```

Đây là **mẫu POSIX shell minh họa**, endpoint Spring Boot Actuator phải được bật và truy cập đúng policy. `curl` image cũng cần pin digest trong CI thật. Trên phiên bản Actuator không có readiness probe, dùng endpoint được phê duyệt khác **thể hiện chức năng**, không tự bật public actuator nhạy cảm.

### 18.2. Functional readiness sau health

Một `200` của health không chứng minh hệ thống đã seed fixtures hoặc login được. Kiểm thêm:

- App/ingress trả đúng `buildSha`/release marker.
- DB migrations thực hiện xong, search index/cache eventual consistency theo yêu cầu.
- Test identity A đăng nhập và đọc object A thành công.
- Test identity B đăng nhập và đọc object B thành công.
- A→B private object bị từ chối đúng policy.
- CSRF/header/token refresh flow hợp lệ.
- Network/DNS trong container ZAP truy cập đúng target.
- External side effects đã được stub/disabled cho lab.

### 18.3. Preflight thất bại phải chặn scanner

```text
APP_NOT_READY / WRONG_BUILD / SEED_INVALID / AUTH_NOT_VERIFIED
  → DO NOT START ACTIVE SCAN
  → mark DAST NOT_RUN or INCONCLUSIVE
  → attach redacted readiness evidence
  → cleanup isolated environment
```

Không thay bằng logic “Nếu login fail, cứ chạy anonymous scan rồi coi đã kiểm private routes”.

## 19. Mẫu GitHub Actions: isolated network + ZAP Baseline

Ví dụ sau là **pipeline skeleton để học kiến trúc**, không phải workflow production đã chạy. Nó giả định repository chứa `Dockerfile` tạo ứng dụng nghe cổng `8080` và có endpoint `/ready`. Trong CI thật, tên image, health/path, artifacts, scan config, runner identity và pinned digests phải được điều chỉnh đúng dự án.

```yaml
name: zap-dast-lab

on:
  workflow_dispatch:
  pull_request:

permissions:
  contents: read

jobs:
  baseline-dast:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    env:
      ZAP_IMAGE: ghcr.io/zaproxy/zaproxy:stable
    steps:
      - name: Checkout target revision
        uses: actions/checkout@v4

      - name: Build and start isolated lab app
        shell: bash
        run: |
          set -euo pipefail
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          docker network create "$NETWORK"
          docker build --tag app-zap-ci:local .
          docker run -d --name "$APP" --network "$NETWORK" \
            app-zap-ci:local
          mkdir -p zap-artifacts

      - name: Verify functional readiness
        shell: bash
        run: |
          set -euo pipefail
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          ready=0
          for i in $(seq 1 30); do
            if docker run --rm --network "$NETWORK" \
              curlimages/curl:8.11.1 \
              -fsS --max-time 5 "http://$APP:8080/ready" \
              >/dev/null; then
              ready=1
              break
            fi
            sleep 2
          done
          test "$ready" -eq 1

      - name: Run ZAP Baseline (passive)
        shell: bash
        run: |
          set -u
          NETWORK="zap-ci-$GITHUB_RUN_ID"
          APP="app-$GITHUB_RUN_ID"
          docker run --rm --network "$NETWORK" \
            -v "$GITHUB_WORKSPACE/zap-artifacts:/zap/wrk:rw" \
            "$ZAP_IMAGE" zap-baseline.py \
              -t "http://$APP:8080" \
              -m 2 \
              -J baseline.json -r baseline.html
          status=$?
          echo "ZAP_SCAN_EXIT=$status" >> "$GITHUB_ENV"
          exit 0

      - name: Validate result and security gate
        shell: bash
        run: |
          set -euo pipefail
          test -s zap-artifacts/baseline.json
          # Mandatory: replace this skeleton check with a trusted
          # validator for scope, authentication, rule config and
          # the ZAP report schema/version before production use.
          if [ "$ZAP_SCAN_EXIT" -ne 0 ]; then
            echo "ZAP returned nonzero; review alerts/errors." >&2
            exit 1
          fi
          echo "Lab baseline completed; production coverage gate TBD."

      - name: Remove isolated containers and network
        if: always()
        shell: bash
        run: |
          docker rm -f "app-$GITHUB_RUN_ID" || true
          docker network rm "zap-ci-$GITHUB_RUN_ID" || true
```

### 19.1. Những điểm phải cải thiện trước khi dùng thật

1. **Pin actions:** `actions/checkout@v4` là tag để minh họa; production nên pin commit SHA được phê duyệt.
2. **Pin scanner/curl image:** tags `stable` hoặc `8.11.1` không là immutable supply-chain identity; dùng vetted digest.
3. **Branch trust:** PR từ fork không được chạy privileged build/scan nhận cloud secrets; hạn chế runner/network và token permissions.
4. **Trusted deployment:** Build/test code PR trong sandbox có thể chạy Dockerfile/scripts không tin cậy; không cấp host Docker socket/production token bừa bãi.
5. **Complete readiness:** `/ready` chỉ là một probe; cần test login/test data/target build ngoài ví dụ.
6. **Network isolation:** Host/container aliases phải khớp; chặn access từ lab sang production DB/Internet theo policy.
7. **Explicit scan config:** Context, excludes, alert rule policy/mandatory routes và approved scan time budget.
8. **Exit handling:** Ví dụ cố ý lưu exit code rồi kiểm ở bước sau; không coi `exit 0` trong bước quét là PASS.
9. **Coverage check:** Đo endpoint/method/identity, failure counts và passive completion; `test -s` chỉ chứng minh file không rỗng.
10. **Report handling:** Ví dụ **không upload artifacts**, vì raw HTML/JSON có thể chứa credentials/PII; cần redaction, access restriction, TTL nếu upload.
11. **Cleanup:** `if: always()` chạy khi job fail/cancel theo behavior CI; vẫn cần plan xử lý orphan resources nếu runner chết cứng.
12. **Resource limits:** Giới hạn CPU/memory/runtime và active rule budget khi mở rộng lên full scan.

**Quan trọng:** Skeleton trên chưa triển khai validator scope/auth/budget đầy đủ; không sao chép nguyên và tuyên bố đây là security gate đạt production.

### 19.2. Không để `exit 0` che mọi lỗi

Trong bước `Run ZAP Baseline`, `exit 0` chỉ cho phép job tiếp tục sang bước đánh giá. **Bước sau bắt buộc xử lý `ZAP_SCAN_EXIT`** và report; nếu bị xóa/bỏ qua, pipeline sẽ báo PASS giả. Một thiết kế khác có thể lưu `$?` ra output và dùng `if: always()` để thu artifacts, nhưng vẫn phải fail final job khi execution/coverage/risk không đạt.

### 19.3. Từ skeleton sang policy thực

Một production gate nên có script `validate-zap-result` (do tổ chức cung cấp, protected/pinned) với inputs:

```text
Input:
  exact commit/build id
  ZAP image/plan/rules version
  scanner exit + stderr diagnostics
  parsed JSON report
  expected routes/methods/users
  actual requests and auth indicators
  active/passive mode and approved scopes
  exceptions + owner/expiry
Output:
  execution: PASS/FAILED
  coverage: COMPLETE/INCOMPLETE/NOT_RUN
  security: PASS/FAIL/REVIEW_REQUIRED
  overall: PASS_WITH_SCOPE / FAIL / INCONCLUSIVE
```

Không tin một file kết quả do PR author tự tạo để nói `coverage: COMPLETE`; lấy observed evidence từ scanner/proxy, test scripts và protected policy.

## 20. Docker Compose: cách làm khi nhiều services

Dự án có app + database + mock IdP + ZAP có thể dùng **Docker Compose** để quản lý các services trên cùng network, nhưng cần phân biệt service startup và readiness.

### 20.1. Compose skeleton

```yaml
services:
  app:
    build: .
    expose:
      - "8080"
    environment:
      SPRING_PROFILES_ACTIVE: ci-staging
    networks:
      - zap-private

  zap:
    image: ghcr.io/zaproxy/zaproxy:stable
    profiles:
      - scan
    depends_on:
      - app
    volumes:
      - ./zap-plan:/zap/plan:ro
      - ./zap-artifacts:/zap/wrk:rw
    command:
      - zap.sh
      - -cmd
      - -autorun
      - /zap/plan/zap.yaml
    networks:
      - zap-private

networks:
  zap-private:
    internal: true
```

**Đây là file Compose minh họa**, không được tạo trong workspace. Với `networks.internal: true`, container có thể không gọi được Internet/registry/IdP/OAST hoặc update feeds; phải cân nhắc dependencies, image pre-pull và permitted connections. Nếu target dùng external OIDC, cần thiết kế staging IdP stub hoặc private connectivity được duyệt.

### 20.2. Những việc Compose không tự làm

- Không chứng minh app **đã ready**, kể cả `depends_on` đứng đúng thứ tự; health conditions và functional probes vẫn cần.
- Không tự seed database/QA roles.
- Không tự bảo đảm ZAP chỉ gọi app (các container khác có thể accessible).
- Không tự chặn active scan nếu plan YAML bật job.
- Không tự redact reports.
- Không tự xóa volumes, container orphan và synthetic data sau job.
- Không tự bảo vệ Docker daemon khỏi mã build không tin cậy.

### 20.3. Nếu ZAP image chưa có quyền ghi mount

Report file không tạo được có thể do UID/GID hoặc quyền host filesystem. Sửa theo hướng **thư mục artifacts riêng có permission tối thiểu và đúng owner**, không đặt mọi thư mục `chmod 777` hay mount toàn bộ workspace với write permissions khi không cần.

## 21. GitLab CI, Jenkins và Kubernetes: áp dụng cùng một hợp đồng

Tên job khác nhau nhưng bất biến kỹ thuật tương tự:

| Hệ thống | Cách chạy ZAP | Pitfall chính |
|---|---|---|
| GitHub Actions | Docker CLI, service containers hoặc Compose | Hosted runner networking, PR secrets/permissions |
| GitLab CI | Docker executor/service aliases, Docker-in-Docker hoặc cluster runner | Service DNS `app` vs `localhost`, privileged DinD |
| Jenkins | Docker agent/pod template/VM daemon | Persistent workspace/session logs, shared credentials |
| Kubernetes | Short-lived Job trong namespace preview | Service DNS/network policies/RBAC, image pulling |
| Cloud CI có tunnel | Scanner ở runner ngoài mạng staging | Tunnel credentials, target/data exposure, redirects |

### 21.1. GitLab CI skeleton

```yaml
zap_passive:
  stage: security
  image: ghcr.io/zaproxy/zaproxy:stable
  script:
    - zap-baseline.py -t "http://app:8080" -m 2
        -J baseline.json -r baseline.html
  variables:
    # This assumes app is a real GitLab service alias "app"
    # and health/auth preflight ran in a trusted preceding stage.
    DAST_MODE: passive
```

Đây **chỉ là ý tưởng cấu trúc**. Nếu `app` không được khai báo làm service alias/network accessible thì job không quét gì hữu ích. Không dùng `allow_failure: true` để thông qua bắt buộc security gate; nếu cần thu report khi job fail, thực hiện artifact/evidence stage riêng có ACL/retention.

### 21.2. Jenkins

Trong Jenkins, tránh một ZAP daemon giữ session của build A sang build B. Dùng container/namespace theo `BUILD_ID` và ephemeral workspace; credentials store của Jenkins và user quyền tối thiểu. Timeout, finally cleanup và branch trust phải được cấu hình rõ.

### 21.3. Kubernetes

ZAP Job chạy trong preview namespace, gọi `http://app.<namespace>.svc.cluster.local:8080` nếu network policy cho phép. Không mặc định `localhost` hay cấp `cluster-admin` cho scanner. Khi scan kết thúc, xóa namespace/fixtures/tokens; không mount service account có quyền sửa production objects.

## 22. Reports và dữ liệu nhạy cảm trong CI

Một scan ZAP có thể giữ **HTTP request/response histories, cookies, Authorization headers, URLs chứa object IDs, response bodies, screenshots hoặc out-of-band callback metadata**. Đây có thể là dữ liệu nhạy cảm ngang hoặc hơn mã nguồn.

### 22.1. Bốn nhóm artifacts

| Nhóm | Nội dung | Bảo vệ cần có |
|---|---|---|
| Raw ZAP session/HTTP history | Full requests/responses, tokens, PII nếu cấu hình sai | Restricted storage, TTL ngắn, không public upload |
| JSON/HTML report | Alerts, affected URLs, evidence snippets | Redaction, access controls, limited retention |
| Coverage manifest | Hosts, methods, principals, routes, scan counts | Không chứa session secrets; có thể restricted |
| Aggregated security summary | Rule ID, severity, issue alias, scan verdict | Chỉ các fields đã phê duyệt cho PR/report |

### 22.2. Redaction phải được thử bằng marker giả

Đừng chỉ thay chuỗi `Authorization:` trong HTML. Token có thể nằm trong:

- `Cookie`/`Set-Cookie`.
- Query parameters, URL fragments hoặc response body.
- JSON `access_token`, `refresh_token`, `id_token`.
- Screenshots/HAR/console logs.
- Debug exception stack, test identity path.
- GraphQL query variables.
- Files uploaded/retained trong session.
- DAST evidence chứa private tenant object.

Dùng marker cố ý giả (không phải secret thật) và kiểm xuất hiện trong từng output/report/log. Khi cần raw evidence để triage, lưu restricted nội bộ với quyền reviewer và TTL; đưa PR dashboard summary đã approved.

### 22.3. Retention và cleanup

- Report raw sau scan có thể cần chỉ giữ đến khi triage xong.
- Security finding metadata có thể cần audit retention dài hơn.
- Staging identity/session token phải revoke theo job.
- DB fixtures, queues, caches, cloud resources xóa theo run namespace.
- CI canceled/timeout phải có cleanup path và orphan reaper.
- ZAP daemon/session không được giữ dữ liệu build trước vào run kế tiếp.
- Artifact upload lỗi không tự chứng minh không có finding; cần raw local report nếu vẫn hợp lệ.

## 23. Exit status và trạng thái kiểm thử phải độc lập

Một pipeline an toàn tách ít nhất **ba outcome**:

```yaml
execution:
  zapStarted: true
  scanCompleted: true
  jsonReportParsed: true
  fatalScannerErrors: 0

coverage:
  targetBuildVerified: true
  scopeVerified: true
  requiredEndpointsVisited: false
  authenticatedSessionVerified: false

security:
  confirmedBlockingAlerts: 0
  unreviewedHighAlerts: 1
  acceptedRiskExceptionsValid: true

overall:
  verdict: INCONCLUSIVE_COVERAGE
  reason: "Auth and endpoint coverage not demonstrated"
```

Đây là **record giả**, không phải output gốc từ ZAP. `confirmedBlockingAlerts=0` không đủ để PASS vì scanner chưa chứng minh vào protected routes.

### 23.1. Bộ trạng thái khuyến nghị

| Trạng thái | Khi dùng | Có cho merge? |
|---|---|---|
| `PASS_WITH_DECLARED_SCOPE` | Execution, coverage và blocking-risk gate đều PASS | Theo policy |
| `FAIL_CONFIRMED` | Có finding blocking được xác minh | Không cho merge nếu chưa fix/approved exception |
| `REVIEW_REQUIRED` | Alert cần triage chưa thể phân loại | Theo chính sách; thường block high impact |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Rủi ro thật có approval/expiry và controls | Chỉ nếu policy cho phép |
| `INCONCLUSIVE_COVERAGE` | Không chạm đủ host/route/auth/scan mode | Không được coi security PASS |
| `AUTH_NOT_VERIFIED` | Login/session indicator thất bại | Không được coi protected API PASS |
| `SEED_INVALID` | Fixtures không hợp lệ/thiếu | Quét lại sau khi sửa seed |
| `SCAN_FAILED` | ZAP script/AF/daemon/report parser lỗi | Fail closed |
| `SCOPE_NOT_APPROVED` | Target/methods chưa được cấp phép | Không chạy |
| `NOT_RUN` | Job bị skip, canceled hoặc dependency fail | Không tự chuyển thành PASS |

### 23.2. Không trộn tình trạng “bảo mật sạch” với “không có traffic”

```text
Case A:
  0 alerts
  required routes visited: 95%
  auth positive controls PASS
  passive queue completed
  missing coverage explicit

Case B:
  0 alerts
  requested route count: 0
  auth failed
  ZAP exited after hitting login

A may be meaningful within declared scope;
B must be INCONCLUSIVE_COVERAGE / AUTH_NOT_VERIFIED.
```

Không nên đặt điều kiện global “95% là đủ” ngoài policy; critical routes có thể phải **100%** trong bộ mandatory operations, còn count overall không phản ánh risk.

## 24. Quality Gate: ngưỡng cảnh báo phải đi cùng coverage

Quality gate có thể xây theo **các điều kiện bắt buộc**:

1. Job chạy được scanner version/image đã duyệt.
2. Target match đúng build/commit và thuộc scope.
3. Readiness/seed/auth test PASS.
4. Expected routes/operations/methods được chạm; critical ones không thiếu.
5. Passive jobs hoàn tất; active jobs chỉ chạy khi được phê duyệt.
6. Rule IDs/config và severity mapping đúng policy; không bỏ rules quan trọng.
7. Report JSON parse thành công, không thiếu field bắt buộc.
8. Blocking confirmed findings không tồn tại hoặc có exception hợp lệ.
9. High-confidence unreviewed alerts có owner/triage policy rõ.
10. Artifacts/credentials không vi phạm data handling và retention.

### 24.1. Decision pseudocode

```javascript
function evaluateZAP(run) {
  if (!run.scopeApproved) return "SCOPE_NOT_APPROVED";
  if (!run.targetBuildVerified) return "WRONG_TARGET_BUILD";
  if (!run.readinessVerified) return "APP_NOT_READY";
  if (!run.syntheticFixturesVerified) return "SEED_INVALID";
  if (!run.scannerCompleted || !run.reportParsed)
    return "SCAN_FAILED";
  if (!run.authVerified || !run.requiredRoutesCovered)
    return "INCONCLUSIVE_COVERAGE";
  if (!run.scanPlanAndRuleCoverageVerified)
    return "INCONCLUSIVE_COVERAGE";
  if (run.confirmedBlockingFindings > 0)
    return "FAIL_CONFIRMED";
  if (run.unreviewedBlockingAlerts > 0)
    return "REVIEW_REQUIRED";
  if (run.acceptedRisks > 0)
    return run.allExceptionsValid
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  return "PASS_WITH_DECLARED_SCOPE";
}
```

Đây là **pseudocode tùy chỉnh**, không phải hàm chính thức của ZAP. Những booleans phải sinh từ evidence đáng tin/protected scripts, không để PR author tự sửa report `authVerified: true`.

### 24.2. FAIL/WARN/INFO không tự bằng business risk

- Một `HIGH` alert có thể false positive do proxy behavior khác.
- Một `LOW` alert có thể gây business impact nghiêm trọng trong context cụ thể.
- Scanner confidence phản ánh độ tin cậy detection, không phải probability exploitation.
- Một issue mới sau ZAP update có thể là rule mới, không phải regression code.
- Severity/alert IDs thay theo plugin/add-on version; ghi provenance.
- Không cho developer đổi ZAP config rules để luôn WARN/IGNORE rồi bỏ security review.

## 25. Time budget, rate budget và cleanup

Một pipeline “quét được càng nhiều càng tốt” có thể phá CI throughput hoặc môi trường staging. Tạo **budget rõ**:

| Budget | Ví dụ chỉ mang tính minh họa | Điều phải đo |
|---|---|---|
| Deploy/readiness | 5 phút | App build/DB/health, đúng revision |
| Seed/auth preflight | 3 phút | Identities, fixtures, session indicators |
| Passive baseline | 5 phút | Spider + passive queue complete |
| Authenticated API scan | 8 phút | Critical operations, no auth expiry |
| Active scan riêng | Theo approval | Rate, concurrency, RPS, destructive exclusions |
| Report/triage | 2 phút | Valid JSON, redact, storage |
| Cleanup | Có hạn mức | Container, token, test data, network |
| Overall CI timeout | Theo platform | Không để vô hạn |

Các số trên **không phải chuẩn quy định**. Thời gian cần đủ cho workload thật, và những operations bắt buộc không được bỏ để làm đẹp SLO.

### 25.1. Fail-fast conditions

Dừng trước active scan nếu:

- Target build/version không khớp.
- QA token/session hết hạn.
- DB fixture không tương ứng role/tenant.
- Redirect đi production hoặc host ngoài scope.
- Có side effect không mong đợi sau crawl thử.
- ZAP API/execution server không được auth/restricted.
- Mutation budget/monitoring không thiết lập được.
- External integration không được stub.
- Resource/cost/quota đang vượt giới hạn.

### 25.2. Cleanup sau cả success lẫn failure

```text
try:
  deploy isolated staging
  seed synthetic data
  preflight target and auth
  run bounded scan
  validate + redact reports
finally:
  stop/revoke test identities
  remove temporary Docker containers/network
  reset database/queue/synthetic fixtures
  revoke short-lived tokens
  remove/expire raw session/history
  record completion/partial cleanup in audit log
```

Một lệnh cleanup fail không có nghĩa ignore: tạo incident/ticket để xử lý orphan staging resources. Không xóa dữ liệu ngoài `runNamespace` đã kiểm và không chạy recursive delete bằng wildcard nếu có nguy cơ xóa môi trường khác.

## 26. Troubleshooting: vì sao ZAP không thấy vấn đề?

Bảng chẩn đoán dưới đây giúp phân biệt **false negative của scanner, thiếu route, thiếu login, sai target và lỗi report ingestion**.

| Triệu chứng | Nguyên nhân thường gặp | Evidence cần | Hành động |
|---|---|---|---|
| `Connection refused` | App chưa ready, sai hostname/port | Docker network, readiness logs | Kiểm same-network DNS, port, health |
| Quét `localhost` trả trang lạ | `localhost` là ZAP container | Response marker/version | Chuyển sang service alias `app` |
| ZAP chỉ thấy `/login` | Session/auth fail | `/api/me`, login indicator, history | Sửa Context/token/CSRF, chạy lại |
| API trả 200 nhưng JSON `errors` | GraphQL/logical auth error | Response body, expected marker | Validate operation outcome, không dựa status |
| Full scan làm DB thay đổi | Destructive endpoint chưa exclude | Audit log, fixture counts | Dừng scan, rollback/reset, giảm scope |
| `0 alerts` sau đổi rule config | Rule disabled/ignored | Rule config diff, plugin list | Khôi phục policy, run regression |
| AJAX spider không tìm SPA routes | Browser chưa sẵn, auth expired, feature flag | Browser console/log, route inventory | Sửa driver/session/fixtures |
| API scan bỏ operation | OpenAPI sai version/`servers` hoặc import lỗi | Import diagnostics, spec diff | Xác minh import + paths/methods |
| ZAP báo `401/403` cho mọi route | Auth token thiếu/hết hạn | Positive controls, auth indicators | `AUTH_NOT_VERIFIED` |
| ZAP gọi host ngoài scope | Redirect, import servers, OAST/add-on | DNS/proxy egress logs | Stop, tighten allowlist, investigate |
| Report HTML có mà JSON thiếu | Option/template/permissions sai | ZAP stdout/stderr, mount ACL | Fix report step, `SCAN_FAILED` |
| Exit 0 nhưng report stale | Reused artifact/session/run id | Timestamps, run namespace | Ephemeral workspace, verify provenance |
| Exit 2 bị CI bỏ qua | `-I`/`|| true`/pipeline flow | Exit audit, CI script | Enforce alert policy in final gate |
| ZAP API trả 403 | API key/address restrictions | Control-plane logs | Giữ bảo vệ, sửa client access hợp lệ |
| ZAP có cảnh báo giả | Intermediary/header/test data tạo false positive | Raw evidence, app/config review | Triage có reason/reviewer |
| Tool quá chậm | Too many URLs, large JS bundle, active RPS | Request counts, timings | Scope/budget, specialized API plan |
| Container không ghi report | Mounted volume không writable | UID/GID, permissions | Restricted writable artifact dir |
| DNS không phân giải `app` | Containers không cùng network | `docker inspect`/Compose config | Dùng common private network |
| Kết quả khác local | Different target build, add-ons, auth, rules | Provenance manifest | Pin and compare same conditions |
| DAST không thấy BOLA | Chỉ có một user, thiếu owner fixtures | A/B test matrix | Custom API policy regression |

**Không chữa bằng cách kéo rộng ZAP scope tới Internet hoặc đưa production credentials vào CI**. Sửa đúng điều kiện thiếu, rồi chạy lại với bằng chứng.

### 26.1. Trình tự debug tiết kiệm

1. **Target identity:** đúng URL, build SHA, hostname, TLS?
2. **Network:** request từ cùng Docker namespace có tới app?
3. **Readiness:** login/database/fixtures đã đúng?
4. **Auth:** user indicator và protected positive control có PASS?
5. **Route discovery:** URL/operations cần kiểm có trong history?
6. **Scan mode:** passive hay active, rule IDs/scan policy đang bật?
7. **Completion:** spider, passive queue, active jobs kết thúc?
8. **Report:** JSON/HTML có parse, đúng run ID, không lỗi?
9. **Risk:** alerts evidence có đúng code/runtime context?
10. **Verdict:** nếu bất kỳ tiền điều kiện bắt buộc thiếu, kết luận inconclusive.

### 26.2. Debug scan plan cần bảo vệ dữ liệu

ZAP logs/HTTP history có thể chứa tokens hoặc bodies. Với lỗi auth, log **mã trạng thái, route alias, user role, redacted response marker**, không in toàn bộ `Authorization`/`Cookie`. Khi cần raw trace, lưu restricted local và xóa theo TTL.

## 27. Case study: Java/Spring API + React SPA + hai test users

### 27.1. Bối cảnh giả lập

Ứng dụng **`lab-documents`** có:

```text
React SPA:
  /login
  /documents
  /documents/:id

Spring Boot API:
  GET    /api/me
  GET    /api/documents/{id}
  POST   /api/documents/search
  PUT    /api/documents/{id}
  POST   /api/admin/reset-demo

Test data:
  tenant Alpha: user An owns docA, user Bình owns docB
  tenant Beta: user Chi owns docC
  docSharedB: B grants READ to A

Runtime network:
  app:8080 within private zap-ci network
```

**Rủi ro cần kiểm:** Missing security headers, cookie flags, error disclosure, input validation và **object-level access controls**. ZAP generic alerts không tự xác minh BOLA; custom API assertion sẽ làm việc đó.

### 27.2. Kế hoạch jobs theo mục tiêu

| Stage | Công cụ/cách dùng | Evidence |
|---|---|---|
| Build | App CI/Docker | Image/commit digest |
| Ready | HTTP client same network | `/ready` 200 + build marker |
| Seed | Test fixture provisioner | A/B/C objects tồn tại; run namespace |
| Auth preflight | Test client/Playwright | `/api/me` đúng role/tenant |
| Anonymous passive | ZAP baseline | Public URLs/headers/cookies |
| Authenticated API crawl | ZAP Context/AF hoặc API import | Protected route/operation inventory |
| Browser SPA coverage | AJAX spider/Playwright | Client-side routes, API calls |
| AuthZ regression | API tests A/B/Chi | Allow/deny với positive controls |
| Active subset nếu approved | ZAP restricted policy | Non-destructive fixture operations |
| Results | ZAP reports + test manifest | Redacted alerts/coverage |
| Gate | Trusted CI policy | PASS/FAIL/INCONCLUSIVE |
| Cleanup | Ephemeral runner+DB | Revoke tokens, remove fixture |

### 27.3. Tập kết quả kỳ vọng

```yaml
labCoverage:
  target: "lab-documents@commit-abc1234"
  requiredChecks:
    - name: authenticated-user-A
      expected: ALLOW_OWN_DOC
      observed: NOT_RUN
    - name: authenticated-user-B
      expected: ALLOW_OWN_DOC
      observed: NOT_RUN
    - name: A-reads-B-private-doc
      expected: DENY
      observed: NOT_RUN
    - name: A-reads-B-shared-doc
      expected: ALLOW_READ
      observed: NOT_RUN
    - name: A-reads-tenant-Beta-doc
      expected: DENY
      observed: NOT_RUN
    - name: security-headers
      expected: POLICY_HEADERS_PRESENT
      observed: NOT_RUN
    - name: spa-navigation
      expected: REQUIRED_ROUTES_VISITED
      observed: NOT_RUN
  overall: NOT_RUN
```

Đây là **test specification giả**; không có phép kiểm nào đã chạy khi viết bài. Trong CI thực, observed phải được lấy từ actual responses, login evidence và ZAP history, không copy `expected` sang `observed`.

### 27.4. Bắt buộc có positive controls

A→A và B→B phải cho phép; A→B phải từ chối. Nếu A→A cũng trả 401, test negative không chứng minh authorization. Nếu B→B 404, doc B có thể không tồn tại. **Không coi 401/403/404 của mọi request là PASS**.

### 27.5. Không cho generic active scan vào `reset-demo`

`POST /api/admin/reset-demo` phá fixture và có thể ảnh hưởng các scenarios chạy sau. Phải exclude và sử dụng QA identity không có quyền đó trong scanner. Trong multi-tenant system, một route có thể **có quyền nhưng không an toàn để fuzz**; quyền truy cập không đồng nghĩa cho phép active scan.

### 27.6. Phân biệt thiếu cảnh báo và remediation

Một SonarQube/CodeQL finding chỉ vào `GET /api/documents/{id}` thiếu owner predicate. ZAP passive báo 0 alerts trên route. Nếu API A/B test chứng minh A đọc B private content, đây là **confirmed authorization failure** dù ZAP generic không báo. Sau fix, A/B tests, code review, SAST comparable scans và ZAP sessions đều phải được chạy trong đúng build.

## 28. Đọc và xác minh một ZAP alert

ZAP alert thường chứa thông tin kiểu **plugin/rule ID, URL, HTTP method, parameter, risk level, confidence, description, evidence, solution/reference và instances**. Tên fields cụ thể thay theo JSON/HTML template, add-ons, version và API; không sao chép một schema giả để parse mọi version.

### 28.1. Một alert là observation, không tự là verified vulnerability

Ví dụ ZAP báo thiếu security header trên `GET /api/documents`. Cần xác minh:

- Header thật sự không có trong **final response** qua ingress?
- App có nhiều variants (200/401/403/500, GET/POST, authenticated/anonymous)?
- Header có nên tồn tại cho loại response đó theo policy?
- Reverse proxy/CDN có thêm header ở môi trường production nhưng không trên staging?
- Có duplicate instances cùng root cause?
- Severity/confidence dựa trên rule nào?
- Nếu fixed ở proxy, đã retest response sau proxy chưa?

### 28.2. Reproduce bằng request tối thiểu, có phép

Một finding HTTP cookie flag có thể xác minh bằng **request vô hại** tới staging và kiểm `Set-Cookie` attributes, không cần tấn công. Với input-validation alert, chọn marker/synthetic input và không phá dữ liệu. Không copy raw Authorization/session IDs vào issue tracker.

### 28.3. False positives, accepted risks và not covered

| Nhãn | Khi dùng | Evidence |
|---|---|---|
| `FALSE_POSITIVE` | Observation không đúng theo claim | Actual HTTP response/config/guard proof |
| `CONFIRMED` | Rule claim đúng, risk có điều kiện phù hợp | Reproduction và context |
| `ACCEPTED_RISK` | Finding đúng nhưng được phê duyệt hoãn | Owner, expiry, controls, approval |
| `NOT_APPLICABLE` | Check ngoài phạm vi hệ thống thật | Architecture/asset inventory |
| `COVERAGE_GAP` | Scanner không vào route/login/method | Route inventory + request logs |
| `INCONCLUSIVE` | Chưa xác định đúng/sai | Missing evidence/blocked preconditions |
| `FIX_VERIFIED` | Source/runtime sửa đúng và retest | Before/after evidence + tests |

**Không để ZAP warning bị `IGNORE` vì CI muốn “màu xanh” nếu chưa có quyết định triage.** Chọn `WARN` hay `FAIL` theo threat model và confidence, có owner xác minh.

### 28.4. Cảnh báo sai vì proxy không có nghĩa bỏ qua toàn hệ thống

Nếu ZAP scan trực tiếp internal app không qua ingress, một số headers/cookies có thể khác response ngoài. Có thể finding trên **scan endpoint riêng** không phản ánh production, nhưng lại cho thấy DAST scope không đúng. Hãy quét/test cả đúng deployment path với quyền cho phép, hoặc ghi hạn chế; không tự đánh `FALSE_POSITIVE` toàn rule family.

## 29. Liên hệ ZAP với Semgrep và CodeQL

DAST và SAST khác nhau ở **điểm quan sát**:

```mermaid
flowchart LR
    R["Application source"] --> S["Semgrep\npatterns/taint"]
    R --> Q["CodeQL\nqueries/dataflow"]
    R --> B["Deployed staging build"]
    B --> Z["ZAP\nHTTP/browser"]
    S --> T["Triage logical issue"]
    Q --> T
    Z --> T
    T --> F["Fix root cause"]
    F --> U["Comparable SAST + DAST regression"]
```

### 29.1. Ma trận bằng chứng

| Loại rủi ro | Semgrep | CodeQL | ZAP + custom tests |
|---|---|---|---|
| SQL injection | Unsafe concat/taint patterns | Source→sink queries | Targeted runtime behavior khi route reachable |
| DOM XSS | DOM sink/source patterns | JS dataflow nếu model phù hợp | Browser/SPA execution, context |
| SSRF | URL→client flows | Custom library/dataflow | Authorized sandbox DNS/redirect/egress tests |
| Weak cookie | Config/set-cookie code | Relevant source patterns | Final `Set-Cookie` evidence |
| BOLA | Missing guard candidates | Code-level query/trace | A/B ownership and tenant assertions |
| Security headers | Source/ingress config | Configuration sources nếu modeled | Actual response at ingress |
| Build/source vulnerability | Static evidence | Static evidence | DAST có thể không chạm/không detect |
| Runtime-only misconfig | Có thể bỏ sót | Có thể bỏ sót | Direct deployed observation |

### 29.2. Một root cause có nhiều alerts

Ví dụ raw SQL concatenation của `OrderService.search` tạo:

- Semgrep finding tại string concat.
- CodeQL path từ controller tới JDBC sink.
- SonarQube issue tại SQL execution.
- ZAP alert khi lab API có phản ứng bất thường với input vô hại.

Có thể là **một logical SQL injection finding** với nhiều observations. Dedup theo root cause/source/sink/route, giữ confidence và build metadata của mỗi tool. Không cộng 4 alerts thành 4 vulnerabilities nếu thực tế chỉ một risk path.

### 29.3. Không phủ định scanner này bằng sự im lặng của scanner kia

- ZAP 0 alerts vì session expired không bác CodeQL taint finding.
- Semgrep 0 alerts vì rule không nhận Spring custom wrapper không bác ZAP observation.
- CodeQL 0 alerts khi DB thiếu module không chứng minh API an toàn.
- ZAP finding khác source code có thể do ingress/CDN/IdP configuration.
- AuthZ BOLA thường cần custom tests ngay cả khi tất cả scanners trả 0.

Một **security gate tổng hợp** cần biết mỗi risk path được kiểm bởi công cụ nào và bằng chứng gì, thay vì dựa một alert count chung.

### 29.4. Remediation verification khi kết quả khác nhau

```text
Original:
  SAST shows HTTP→SQL concatenation.
  ZAP may or may not trigger a runtime signal.

Patch:
  Parameterized SQL with bound values.

Evidence:
  Same source commit/build verified.
  Semgrep/CodeQL/SonarQube comparable scans.
  Unsafe positive fixture still detected.
  Safe integration test (synthetic input) passes.
  ZAP/API route coverage and auth valid.
  No stale scan rule/config regression.

Decision:
  FIX_VERIFIED only for the declared risk path.
```

## 30. Bài tập thực hành và câu hỏi tự kiểm

### Bài 1 — Giải thích “localhost” của container

Ứng dụng chạy ở container `app` port 8080, ZAP chạy trong container `zap`. Nhóm đặt target `http://localhost:8080` và nhận 0 alerts.

**Yêu cầu:** Giải thích namespace, đề xuất Docker network/service DNS và bằng chứng xác nhận ZAP đã tới đúng app.

**Định hướng:** `localhost` trong ZAP không là app; dùng `http://app:8080` khi cùng user-defined network, kiểm response build marker.

### Bài 2 — Baseline so với Full Scan

PR vào một API staging dùng dữ liệu nhạy cảm, team muốn chạy `zap-full-scan.py` tự động.

**Yêu cầu:** Đưa ra yêu cầu approval, fixture isolation, exclusion và lý do baseline/passive có thể hợp lý hơn cho PR. Có nên chạy full scan trên production?

### Bài 3 — Nhầm passive với “không gửi request”

Một site dùng `GET /logout` và `GET /delete?id=...` gây mutation; pipeline chạy Baseline.

**Câu hỏi:** Vì sao vẫn có side effects dù ZAP chạy passive rules?

**Định hướng:** Spider gửi HTTP requests; cần scope/exclusion và sửa ứng dụng không dùng GET cho destructive operations.

### Bài 4 — API OpenAPI trỏ nhầm môi trường

`openapi.json` của staging khai báo `servers` trỏ production. ZAP API Scan import spec và xuất report không có errors.

**Yêu cầu:** Thiết kế preflight kiểm spec/allowlist/network egress; kết luận `SCOPE_NOT_APPROVED` nếu không đúng.

### Bài 5 — GraphQL trả HTTP 200 kèm `errors`

Scanner coi mọi HTTP 200 là thành công. User A query private object của B; response chứa `errors: unauthorized`.

**Yêu cầu:** Viết assertion dựa response body và positive controls thay vì HTTP status đơn thuần.

### Bài 6 — ZAP không đăng nhập được

App có OAuth/OIDC và CSRF. ZAP history chỉ có `/login`, còn report 0 alerts.

**Yêu cầu:** Ghi trạng thái phù hợp, các bước xác minh `/api/me`/session indicator và cách giữ IdP ngoài active scope.

### Bài 7 — Config rule bị tắt

Sau khi thêm `-I` hoặc cấu hình `IGNORE`, packaged scan exit code đổi từ 2 sang 0 mà code không thay.

**Câu hỏi:** Có thể kết luận lỗ hổng đã khắc phục không? Cần xem report/config/version nào?

### Bài 8 — Readiness quá sớm

App `/health` trả 200 nhưng migrations chưa xong, request protected trả 503.

**Yêu cầu:** Thiết kế bounded polling readiness + functional test + seed check, không dùng `sleep 60` cố định.

### Bài 9 — AJAX spider thiếu session

React SPA chỉ lộ `/documents` sau login, ZAP chưa có cookies.

**Yêu cầu:** Đề xuất workflow auth preflight, Ajax spider/Playwright navigation và cách chứng minh protected routes được visited.

### Bài 10 — ZAP report chứa secrets

Raw HTML report chứa `Authorization: Bearer`, cookie và private object IDs.

**Yêu cầu:** Thiết kế redaction test bằng markers giả, restricted artifact store và retention; có nên upload report vào PR public không?

### Bài 11 — Baseline 0 alerts nhưng coverage thiếu

ZAP đã truy cập 5/100 API operations; 2/5 là authenticated. Pipeline báo PASS.

**Yêu cầu:** Viết lại verdict `INCONCLUSIVE_COVERAGE`, đề xuất risk-based mandatory operations và coverage evidence.

### Bài 12 — CI nuốt exit code

Shell step chạy `zap-baseline.py ... || true` và downstream không kiểm JSON.

**Yêu cầu:** Viết cách lưu exit code, phân loại WARN/FAIL/ERROR, xác minh report và fail final gate.

### Bài 13 — ZAP API daemon public

Container publish ZAP API port `0.0.0.0:8090` và disable API key cho tiện.

**Câu hỏi:** Rủi ro control plane và biện pháp sửa?

**Định hướng:** Không tắt key; bind private/loopback khi phù hợp, firewall/allowlist, isolated network, short-lived authentication và cleanup.

### Bài 14 — Full Scan làm thay đổi dữ liệu

Active scan gửi request tới `POST /payments/settle` và sinh giao dịch test ngoài ý muốn.

**Yêu cầu:** Viết incident containment, rollback/test data cleanup, path/method exclusions và policy scan lại.

### Bài 15 — BOLA với A và B

A/B cùng role/tenant, mỗi người sở hữu document riêng; scanner chỉ dùng admin.

**Yêu cầu:** Tạo positive A→A, B→B; negative A→B; cross-tenant test; shared access control. Giải thích tại sao admin DAST scan không chứng minh horizontal authorization.

### Bài 16 — Sai lệch giữa ZAP và CodeQL

CodeQL báo user input nối vào SQL; ZAP không có alert tại endpoint vì route cần test data khác.

**Yêu cầu:** Không tự dismiss CodeQL; xác định DAST coverage gap, review source→sink và thiết kế targeted test với fixture.

### Bài 17 — DAST finding báo thiếu CSP header

Staging quét trực tiếp app không qua ingress; production proxy set CSP.

**Yêu cầu:** Phân biệt false positive của test topology với cấu hình thực, chỉ định response/path cần kiểm qua final ingress và cách lưu evidence.

### Bài 18 — Docker Compose `depends_on`

App container đã started nhưng login API chưa ready.

**Yêu cầu:** Bổ sung health conditions và functional auth preflight; giải thích vì sao startup order không đủ.

### Bài 19 — Warnings và policy gate

ZAP packaged scan trả WARN, không có FAIL, nhưng một warning liên quan cookie session có rủi ro với khách hàng.

**Yêu cầu:** Xem risk context, reviewer/exception và xác định rule nào nên WARN/FAIL; không mặc định mọi warning bị bỏ qua.

### Bài 20 — Báo cáo hoàn chỉnh

Viết một `dastAssessment` có `commit`, `targetBuild`, `scannerDigest`, `scope`, `authPositiveControls`, `expectedRoutes`, `actualRoutes`, `scanMode`, `ruleset`, `alerts`, `triage`, `artifactRetention` và `verdict`. Khi auth fail, report phải **INCONCLUSIVE** dù alert count bằng 0.

### Bài 21 — Gỡ bỏ staging sau CI failure

Runner bị hủy sau khi tạo fixture namespace, chưa chạy cleanup.

**Yêu cầu:** Thiết kế resource labels/TTL/reaper, token revocation và owner alert; tránh xóa nhầm dữ liệu của run khác.

### Bài 22 — Phân biệt ba loại status

Cho ba ca: ZAP script crash, ZAP chạy hoàn chỉnh nhưng chỉ crawl homepage, ZAP đầy đủ coverage và phát hiện lỗi confirmed blocking.

**Đáp án định hướng:** Tương ứng `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE` và `FAIL_CONFIRMED`; không case nào là PASS.

### Bài 23 — Xác minh fix với nhiều scanners

Sau patch bind parameters, SonarQube/CodeQL hết alert và ZAP không thấy vấn đề.

**Yêu cầu:** Viết điều kiện comparable scans, positive unsafe fixture vẫn detect, auth/route coverage valid và DB integration test với dữ liệu giả trước khi đánh `FIX_VERIFIED`.

### Bài 24 — Pin Docker image và scan rules

Pipeline dùng `ghcr.io/zaproxy/zaproxy:stable` và một tuần sau số findings thay đổi.

**Yêu cầu:** Ghi image digest, add-on/plugin versions, rule config, target build và fixture inputs; giải thích vì sao tag di động làm run khó so sánh.

## 31. Checklist triển khai ZAP headless/container trong CI

- [ ] Target có văn bản phê duyệt và owner, chỉ trong environment được phép.
- [ ] Đã phân biệt passive, active và các request do spider/browser thực gửi.
- [ ] Đã quyết định Baseline, Full, API Scan, AF hay daemon API theo risk/scope.
- [ ] Image ZAP/tag/digest và add-ons được pin và ghi provenance.
- [ ] Các script options được kiểm qua `-h` trên phiên bản thực tế.
- [ ] CI runner/build code từ PR không được cấp production credentials.
- [ ] Ứng dụng staging cô lập production DB/queue/third-party side effects.
- [ ] Có build/commit marker để xác minh đúng deployed artifact.
- [ ] ZAP và app dùng network topology có DNS/port rõ ràng.
- [ ] Không dùng `localhost` sai namespace trong ZAP container.
- [ ] `host.docker.internal` chỉ được dùng khi platform support đã kiểm.
- [ ] Network egress chặn production hosts và redirects ngoài phạm vi.
- [ ] Target origin/path/method scope và exclusions đã được review.
- [ ] Scanner credentials tối thiểu; không dùng tài khoản thật.
- [ ] Test data là synthetic fixtures có namespace theo run.
- [ ] Readiness kiểm cả health, dependencies, migrations và business function.
- [ ] Có bounded polling/job-level timeout, không chỉ `sleep` cố định.
- [ ] Anonymous scan scope được khai báo, không giả làm authenticated scan.
- [ ] Với authenticated routes, login/session/identity indicators đã PASS.
- [ ] Có `/api/me` hoặc protected positive control chứng minh user đúng.
- [ ] Có account A/B và authorization assertions khi BOLA là mandatory.
- [ ] Không coi chỉ có 401/403 cho mọi route là authorization PASS.
- [ ] CSRF/session refresh/expiry xử lý được hoặc được ghi INCONCLUSIVE.
- [ ] OAuth/OIDC IdP không bị đưa vào active scan ngoài scope.
- [ ] OpenAPI/GraphQL spec đúng version, không trỏ production.
- [ ] Các required HTTP methods/operations được inventory và quan sát.
- [ ] AJAX spider/browser steps có navigation/interaction coverage evidence.
- [ ] Không để AJAX spider click destructive form ngoài test plan.
- [ ] Active scan chỉ được bật sau approval và sandbox/recovery controls.
- [ ] Có excluded destructive endpoints và external webhooks.
- [ ] Scan có budgets cho RPS/concurrency/duration và giới hạn tài nguyên.
- [ ] ZAP API được bảo vệ bằng key và network address policy.
- [ ] Không tắt API key hay publish daemon public cho tiện.
- [ ] Không đưa API key, Authorization, cookie vào CI logs.
- [ ] AF YAML được version-control/review, không cho PR tùy tiện đổi security policy.
- [ ] `passiveScan-wait` hoặc cơ chế tương đương bảo đảm passive results hoàn tất.
- [ ] JSON/HTML report có thể parse và gắn đúng run ID.
- [ ] Không upload raw ZAP session/history trái data policy.
- [ ] Báo cáo được redact theo token/PII markers giả và có TTL.
- [ ] Rule IDs/actions WARN/FAIL/IGNORE được review và pin theo release.
- [ ] Không dùng `-I`/`|| true` che warning/fatal errors ngoài workflow triage.
- [ ] Exit code được lưu và final gate đánh giá thực, không chỉ step-level PASS.
- [ ] Execution, coverage và security verdict có fields riêng.
- [ ] `0 alerts` không được coi là PASS nếu route/auth/scan coverage thiếu.
- [ ] `SCAN_FAILED` và `AUTH_NOT_VERIFIED` không bị chuyển thành security PASS.
- [ ] High-confidence/critical alerts có triage, owner và response SLA.
- [ ] False positives được chứng minh bằng evidence và đúng rule claim.
- [ ] Accepted risks có approval/expiry và compensating controls.
- [ ] Correlation với Semgrep/CodeQL/SonarQube giữ logical root cause và từng observation.
- [ ] Bản sửa phải có code diff, regression tests, comparable SAST+DAST evidence.
- [ ] Cleanup app, container, network, fixtures, tokens và ZAP session xảy ra sau run.
- [ ] CI canceled/orphan resources có TTL/reaper và audit owner.
- [ ] Có documentation về limitations, routes chưa kiểm và risk còn lại.
- [ ] Không tuyên bố “ứng dụng đã an toàn” chỉ vì dashboard ZAP xanh.

## 32. Tổng kết và quy tắc quyết định thực tế

**Tích hợp ZAP trong CI thành công khi có thể chứng minh cả ba điều:**

1. **Đã chạy phép kiểm đúng:** Scanner đúng version, target/build chính xác, hợp lệ và hoàn thành; reports được sinh/parse.
2. **Đã quan sát đủ phạm vi đã cam kết:** Crawler/API importer/browser chạm các routes/operations bắt buộc, auth/session/fixtures hợp lệ, scan mode và rule coverage được ghi.
3. **Đã xử lý rủi ro trung thực:** Alerts được triage, blocking findings được sửa hoặc approved exception, false positives có bằng chứng và runtime remediation được kiểm lại.

**Baseline Scan** hữu ích cho feedback thụ động tương đối nhẹ, nhưng vẫn có spider requests. **Full/API active scan** cần approval, isolation, rate/method restrictions. **Automation Framework** giúp diễn đạt có phiên bản các bước Context, spider, passive wait, report và optional active jobs. **Docker** giúp đóng gói và cô lập, nhưng không khắc phục tự động sai namespace `localhost`, auth failure, thiếu coverage hay secrets leakage. **Headless daemon** thuận cho orchestration, nhưng ZAP API là control plane cần được bảo vệ.

Trong module **DEVSECOPS_SAST_DAST**, hãy xem ZAP là **bằng chứng runtime bổ trợ** Semgrep/CodeQL: SAST đọc source và taint patterns; DAST kiểm HTTP/browser/application behavior; test API theo role/tenant chứng minh những business invariants như BOLA. Khi phối hợp các kỹ thuật với readiness, fixtures, scope, evidence và **fail-closed CI quality gates**, đội DevSecOps có thể phát hiện lỗ hổng sớm **mà không nhầm scanner im lặng với ứng dụng an toàn**.

## Tài liệu tham khảo

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — tổng quan chính thức về scanner, CLI, Context, API và add-ons.
- [ZAP Docker Documentation](https://www.zaproxy.org/docs/docker/) — image, packaged scans và network/container workflow.
- [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — spider/passive packaged scan, options và exit behavior.
- [ZAP Full Scan](https://www.zaproxy.org/docs/docker/full-scan/) — active scan packaged script và scope.
- [ZAP API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — OpenAPI/GraphQL/SOAP workflows, safe mode và CLI parameters.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — khái niệm, YAML plan, environments/jobs.
- [ZAP Automation Framework Jobs](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — các job types, config và report.
- [ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — include/exclude rules, auth, users.
- [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) — authenticated testing/session setup.
- [ZAP API Documentation](https://www.zaproxy.org/docs/api/) — API operations và security configuration.
- [ZAP AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — crawling SPA/dynamic browser applications.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — thiết kế scope, xác minh vulnerabilities và runtime evidence.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA và function-level API authorization.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — cookies/session, expiration và protected identities.
- [Docker Engine Networking](https://docs.docker.com/engine/network/) — bridge networks, container DNS và network isolation.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — permissions, untrusted code, secrets và pinned actions.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint SAST và CI workflow.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/code scanning và source-level vulnerability evidence.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — security testing, remediation và verification trong SDLC.


