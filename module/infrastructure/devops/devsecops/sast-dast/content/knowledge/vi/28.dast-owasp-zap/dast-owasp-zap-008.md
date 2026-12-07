# Tự động hóa các bước chuẩn bị, khám phá, quét và xuất báo cáo

Một lần dùng OWASP ZAP bằng tay có thể phát hiện thiếu security header ở trang web thử nghiệm. Nhưng để đưa ZAP vào CI/CD, nhóm cần giải quyết nhiều câu hỏi hơn: **ứng dụng staging đã sẵn sàng chưa, tài khoản kiểm thử có đăng nhập được không, spider có đi đúng phạm vi hay không, passive scan đã xử lý hết hàng đợi chưa, active scan có được phép chạy không, báo cáo đã giảm dữ liệu nhạy cảm chưa, và exit code của job có phản ánh đúng chất lượng phép quét không?**

Nếu tự động hóa bằng một lệnh “mở ZAP, quét, xuất HTML”, hệ thống có thể tạo báo cáo trông hoàn chỉnh nhưng chỉ chứa trang đăng nhập; hoặc ngược lại, vô tình gửi nhiều request thay đổi dữ liệu tới một API thanh toán. Một pipeline DAST đúng phải điều phối **chuẩn bị → khám phá → quét → đợi hoàn tất → đánh giá → xuất báo cáo → dọn dẹp và bàn giao evidence**, với các chốt kiểm soát rõ ràng.

Bài **“Tự động hóa các bước chuẩn bị, khám phá, quét và xuất báo cáo”** thuộc chương **DAST với ZAP**, module **DEVSECOPS_SAST_DAST**. Nội dung liên kết cách dùng **ZAP Automation Framework** và các packaged scans với phương pháp chọn SAST/DAST, đọc và xác minh findings, xử lý cảnh báo sai và đưa các phép kiểm tra vào CI/CD cùng **Semgrep, CodeQL**.

**Sau bài học, bạn có thể:**

1. Thiết kế pipeline ZAP theo các bước có điều kiện và **giới hạn tác động**.
2. Phân biệt **Baseline Scan, Full Scan, API Scan và Automation Framework**, chọn chế độ phù hợp PR/staging/lịch định kỳ.
3. Xây dựng phạm vi ứng dụng bằng **Context, URLs, include/exclude regex**, tránh host/route ngoài quyền.
4. Chuẩn bị staging, dữ liệu giả, test identities, khả năng reset và auth-health checks.
5. Tự động khám phá bằng **traditional Spider, AJAX/Client Spider** khi phù hợp, nhập OpenAPI/GraphQL có kiểm soát.
6. Cấu hình **passive scan, chờ hàng đợi, active scan có phê duyệt**, và phân biệt scan kết thúc với scan đủ coverage.
7. Viết plan YAML có các job ZAP Automation Framework, xác minh plan trước khi chạy.
8. Xuất HTML/JSON/other reports bằng công cụ được phép, **hạn chế raw request/response chứa cookies/token**.
9. Đọc exit codes và áp quality gate cho **scan integrity, security findings và publication safety**.
10. Ghi provenance/canonical findings, xác minh false positives, tạo backlog, theo dõi full scans/PR scans.
11. Gỡ lỗi những tình huống thường gặp như all-401, 0 URLs, login loop, API schema mismatch, scan timeout và báo cáo rỗng.
12. Hoàn thành bài lab Spring Boot + SPA/REST API với checklist an toàn và ma trận test có đối chứng.

> **Điều kiện an toàn bắt buộc:** Chỉ quét tài sản và môi trường **đã có văn bản/phân quyền cho phép**. Ví dụ dùng `*.example.test` để chỉ host giả. Không thực hiện quét active đối với production, người dùng thật hoặc API của bên thứ ba. **Spider** vẫn tạo request thật và có thể đi vào link/action gây side effect nếu ứng dụng thiết kế thiếu an toàn; “passive scan” chỉ có nghĩa quy tắc phân tích không tự gửi payload tấn công, **không có nghĩa mọi bước khám phá đi kèm hoàn toàn không gây tác động**.

## 1. DAST tự động là kiểm thử một phiên bản ứng dụng đang chạy

**SAST** như Semgrep/CodeQL phân tích mã và các đường source–sink không cần endpoint đang mở. **DAST** như ZAP quan sát request/response, session, runtime headers và các trang/API **thực sự được truy cập**.

Với DAST, sự đầy đủ của kết quả gắn với:

- **Artifact:** image/deployment digest hoặc bản build thực sự chạy trên staging.
- **URL/Context:** những origins, paths, methods, route templates nằm trong scope.
- **Identity:** anonymous, buyer, support, admin hoặc các tài khoản giả có quyền thích hợp.
- **State:** entity test đã tạo, workflow bước 1/2/3, feature flags và session lifecycle.
- **Discovery:** routes được ZAP spider/import/traffic proxy nhìn thấy.
- **Scan policy:** passive/active rules, thresholds, request budgets, add-on versions.
- **Evidence:** kết quả request có đối chứng, tool diagnostics, report và trạng thái thực thi.
- **Thời điểm:** staging có thay đổi/deploy trong khi quét hay không.

Một lượt quét có **0 alerts** không chứng minh không có lỗ hổng nếu ZAP chỉ thấy `/login`. Một lượt quét tìm 20 alerts cũng không chứng minh có 20 lỗ hổng độc lập; chúng có thể là duplicates, false positives hoặc cùng một cấu hình sai áp lên nhiều URL.

### Chuỗi xử lý chuẩn

```mermaid
flowchart LR
    A["Phê duyệt scope + staging"] --> B["Health + fixtures + credentials"]
    B --> C["Context + auth verification"]
    C --> D["API import / spiders / browser journeys"]
    D --> E["Passive queue wait"]
    E --> F{"Có active authorization?"}
    F -->|Không| H["Không active scan"]
    F -->|Có| G["Scoped active scan + limits"]
    G --> H
    H --> I["Validate scan integrity + findings"]
    I --> J["Report restricted + safe summary"]
    J --> K["Quality gate + remediation"]
    K --> L["Reset fixtures + archive metadata"]
```

**Không tự chuyển từ bước E sang G chỉ vì “full scan cho độ phủ cao hơn”.** Cần phê duyệt riêng, kiểm soát side effect và phạm vi đúng.

## 2. Bốn lớp bảo đảm của một pipeline ZAP

| Lớp | Câu hỏi | Khi không đạt |
|---|---|---|
| **Authorization & safety** | Có được phép quét host/route/method và loại scan này? | **Không chạy**, báo `UNAUTHORIZED_SCOPE` |
| **Execution health** | Ứng dụng, auth, spider, passive queue và báo cáo đã hoàn tất hợp lệ? | `SCAN_FAILED` / `SCAN_INCOMPLETE` |
| **Coverage & evidence** | Đã tới đủ operation/role/state bắt buộc và có bằng chứng? | `COVERAGE_GAP`, không công bố “sạch” |
| **Security policy & publication** | Có findings mới đã xác minh trái policy? Report có an toàn để chia sẻ? | `BLOCK` / `REVIEW_REQUIRED` / `PUBLICATION_BLOCKED` |

**Cần phân biệt:** Failure trong scanner không đồng nghĩa không có finding. Một report chỉ chứa lỗi công cụ cần được coi là **đối tượng điều tra vận hành**, không phải kết quả security PASS.

### Ba ví dụ trái ngược

- `0 alerts + 42/42 required operations + auth healthy + passive queue drained`: có thể đạt **PASS_WITHIN_SCOPE**, tùy policy và loại lỗi cần kiểm.
- `0 alerts + chỉ 401 responses`: **SCAN_INCOMPLETE** vì không kiểm chứng được protected routes.
- `5 high-risk alerts + scanner healthy`: cần triage; chỉ confirmed findings trong policy mới tạo quyết định blocking có căn cứ, không tự xem mọi alert là exploitable.

## 3. Chọn cách tự động hóa: packaged scans hay Automation Framework?

OWASP ZAP cung cấp các script scan đóng gói trong container, đồng thời có **Automation Framework** điều phối nhiều job bằng YAML. Hình thức hỗ trợ và option có thể khác theo bản phát hành/add-on; ví dụ dưới đây cần kiểm tra với image đã pin.

| Cách | Điều thường làm | Phù hợp | Điểm cần thận trọng |
|---|---|---|---|
| **ZAP Baseline Scan** (`zap-baseline.py`) | Spider có thời hạn rồi đợi passive scan, xuất report | Smoke/post-deploy, PR staging được phép | Spider **vẫn gửi request**, route coverage có giới hạn |
| **ZAP Full Scan** (`zap-full-scan.py`) | Spider và **active scan** sau discovery | Lab/staging cô lập, đã phê duyệt | Tạo request có khả năng tác động, thời gian dài |
| **ZAP API Scan** (`zap-api-scan.py`) | Dùng OpenAPI/SOAP/GraphQL definition và active scan theo API | API staging có fixture, active được phép | Mặc định **active**, không coi là passive; có option safe mode tùy phiên bản |
| **Automation Framework (AF)** (`-autorun`) | YAML `env` + các `jobs` có thứ tự | Chương trình DAST nhiều bước, lặp lại, có gates | Phải thiết kế scope/auth/job order/report/exitStatus |
| **ZAP API/Daemon** | Orchestrator gọi các API điều khiển ZAP | Hệ thống cần tích hợp tùy chỉnh | API key, network exposure, polling, cleanup |
| **Manual-assisted ZAP** | Điều tra finding và tái hiện business path | Triage, workflow khó tự động | Không thay baseline tự động |

Theo hướng dẫn chính thức, Baseline Scan dùng spider và passive rules; Full Scan có active testing; API Scan thường có active scan dành cho API. Vì thế, **đừng dùng API Scan mặc định cho PR sản phẩm nhiều side effects** chỉ vì “API-only”. Kiểm tra safe mode và cấu hình trước.

### Khuyến nghị phân tầng

- **PR trước merge:** SAST Semgrep/CodeQL, unit/API security tests, DAST smoke/passive trong preview/staging khi môi trường sẵn sàng.
- **Sau deploy staging:** context/auth health, contract import, spider giới hạn, passive wait, report, no active by default.
- **Scheduled approved window:** full discovery theo nhiều roles; active scan chỉ cho service, path và phương thức được phép.
- **Release candidate:** tổng hợp scan health, freshness, confirmed findings, waivers và coverage gaps; không nhất thiết chạy active trong lúc promote production.

## 4. Chuẩn bị staging: điểm tựa của mọi bước sau

Không nên bắt đầu bằng `zap.sh` trước khi biết target đã sẵn sàng. Một workflow ổn định phải có bước **preflight**.

### Checklist môi trường

1. **Đúng deployment:** image digest, commit SHA, release candidate và config version.
2. **Environment isolation:** staging/lab dành cho kiểm thử, không chia database/payment/SMTP thật với production.
3. **Test identities:** anonymous, buyer-A, buyer-B, support test; role và tenant chính xác.
4. **Fixture reset:** tạo/cleanup được orders/users/demo objects trước/sau run.
5. **Non-destructive integrations:** email, webhook, SMS, billing, ERP được mock/redirect an toàn.
6. **Rate budget:** số request tối đa, tốc độ, concurrency, timeout và lịch được phê duyệt.
7. **Target allowlist:** chỉ một hoặc vài host/path cụ thể, không mở toàn domain/Internet.
8. **Egress firewall:** container/runner không thể gửi request ra host ngoài quyền, kể cả redirect.
9. **Health endpoints:** ứng dụng có thể trả được một response rõ ràng và ổn định.
10. **Authorization proof:** ticket/approval record ghi loại scan, phạm vi, owner và giờ chạy.
11. **Artifact output:** thư mục restricted có quyền đúng, không ghi tokens vào log chung.
12. **Ownership:** ai xử lý scan failure, ai triage và ai kết luận gate?

**Không lưu cookie/token thật vào YAML commit**; lấy credentials từ CI secret store với quyền tối thiểu và TTL phù hợp. Đừng dùng một tài khoản admin duy nhất rồi coi protected endpoints của buyer đã được bao phủ.

### Preflight quan sát thay vì cố khai thác

Trong một môi trường đã cấp quyền, preflight có thể chỉ gọi endpoint health/test-safe do service cung cấp:

```bash
# LAB ONLY: staging.example.test là host minh họa.
# Đây chỉ là health check, không phải bài quét lỗ hổng.
curl --fail --silent --show-error \
  --max-time 10 \
  https://staging.example.test/health
```

`curl` trả 200 không bảo đảm API auth/session hoạt động. Cần thêm **ALLOW control** với test identity sau khi seed fixture, nhưng không in token ra CI logs.

## 5. Xác định scope bằng Context trước khi khám phá

Trong ZAP, **Context** nhóm URL thuộc một web application để cấu hình scope, authentication, session và users. Trong Automation Framework, phần `env.contexts` mô tả tên context, URLs và những regex include/exclude.

### Ví dụ scope có chủ đích

```yaml
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      includePaths:
        - '^https://staging\.example\.test/(?:api/orders|api/catalog|health)(?:[/?].*)?$'
      excludePaths:
        - '^https://staging\.example\.test/(?:logout|admin/delete|payments/charge)(?:[/?].*)?$'
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
```

**Đây là mảnh plan minh họa, không được coi là rào chắn tuyệt đối**. Việc target URL, context regex và loại URL spider/import tạo ra có khớp hay không phải được thử trên ZAP version thật. Regex áp vào **URL đầy đủ**, thường cần escape dấu chấm domain; origin, scheme, path và query cần được xét. Những URI root `/` hoặc login có thể không khớp include ví dụ trên và vì vậy phải được bổ sung khi có auth/browser journey.

### Những lỗ hổng phạm vi thường gặp

- Regex chỉ so `orders` ở path nhưng không khóa host, có thể vô tình match origin khác.
- Dùng `.*` cho mọi subdomain trong khi một subdomain là bên thứ ba.
- Import OpenAPI có `servers` trỏ sang production.
- Spider follow external `Location` redirect đến OAuth/payment thật.
- GraphQL introspection/schema chứa endpoint ngoài quyền.
- AJAX Spider click logout/delete hoặc tạo hàng loạt objects.
- Định nghĩa includePaths nhưng command khác chạy không gắn context.
- Container có egress Internet không hạn chế, chỉ tin duy nhất filter ứng dụng.

**Phòng thủ nhiều lớp:** Context filters **và** allowlisted network egress **và** policy review/monitor. Exclude regex không thay trách nhiệm phê duyệt/kiểm soát tác động.

## 6. Bước chuẩn bị dữ liệu: fixture, owner và reset

ZAP không biết đối tượng nào là dữ liệu giả và API nào có thể xóa tài sản. Dùng một **seed/reset contract** riêng giúp kiểm thử có thể lặp lại:

| Bước | Dữ liệu | Kiểm soát |
|---|---|---|
| Create tenant fixture | `TEST_T1` | Tenant không dùng production |
| Create buyer-A/B | Hai tài khoản test khác quyền | Secret store và TTL |
| Create order `order-A-001` | Owner buyer-A | ID biết chắc tồn tại |
| Create order `order-B-001` | Owner buyer-B | Negative control |
| Configure mocks | Payment/email/webhooks | Không gửi ra bên ngoài |
| Record deployment | Digest + config version | Không scan trên bản đang bị cập nhật |
| Run allow/deny smoke | A đọc own order, B bị từ chối | Verify auth vs authZ |
| Teardown | Xóa test objects hoặc rollback DB snapshot | Không ảnh hưởng dữ liệu khác |

**Tránh tạo request POST/DELETE tùy ý chỉ để tăng coverage.** API importer có thể tạo hoặc thực hiện request theo contract; việc khai báo schema có operation mutating không biến nó thành an toàn. Chỉ đưa operations đã được xem xét vào profile được phép.

### Invariant của một lần scan

> Sau khi hoàn tất (dù PASS/FAIL), dữ liệu ngoài fixture không thay đổi; các hệ thống bên ngoài không nhận side effects; account test không bị khóa; và không có credential mới bị ghi ra artifact.

Nếu không có cách xác nhận invariant này, active DAST chưa phù hợp cho pipeline tự động.

## 7. Cấu trúc của ZAP Automation Framework

Automation Framework (AF) tổ chức một tệp YAML với **environment** và danh sách **jobs chạy theo thứ tự từ trên xuống**. Các add-ons có thể cung cấp thêm job tùy bản ZAP.

### Khung khái niệm

```yaml
env:
  contexts:
    - name: orders-staging
      urls: [https://staging.example.test]
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: spider
    parameters:
      context: orders-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: passive-report.html

  - type: exitStatus
    parameters:
      warnLevel: Medium
      errorLevel: High
```

**Đây là plan cho ứng dụng giả** và cần kiểm tra add-ons/report template, filesystem mount, URL health và network scope trước khi chạy. Không có `activeScan` trong plan; tuy nhiên `spider` gửi request thật. Các giá trị `warnLevel` và `errorLevel` ở job cuối thể hiện **ngưỡng alert exit status**, không phải quy tắc triage confirmed findings của tổ chức.

### Các job và mục đích

| Job | Tác dụng | Vị trí thường đặt |
|---|---|---|
| `passiveScan-config` | Thiết lập chính sách passive rules | Trước khi tạo traffic |
| `requestor` | Gửi request chọn lọc/fixture phù hợp | Preflight/đảm bảo route được chạm |
| `spider` | Traditional link/form crawling | Khám phá nhanh có giới hạn |
| `spiderAjax` hoặc `spiderClient` | Khám phá app JS bằng browser/client | Khi SPA không được spider truyền thống bao phủ |
| `openapi`, `graphql` | Nhập API definitions/operations | Trước scan và coverage check |
| `passiveScan-wait` | Chờ hàng đợi passive rules | Sau jobs sinh traffic |
| `activeScan` | Tạo active test requests | **Chỉ sau phê duyệt**, policy/scope kiểm soát |
| `report` | Tạo báo cáo theo template đã cài | Sau discovery và passive/active completion |
| `exitStatus` | Đặt process exit code theo cảnh báo/điều kiện | Cuối plan |
| `alertFilter`, `replacer` | Tinh chỉnh alert hoặc request phù hợp | Trước các jobs chịu ảnh hưởng |
| `script`/job khác | Mở rộng theo add-on đã được duyệt | Chỉ với version và quyền phù hợp |

**Thứ tự quan trọng:** đặt `passiveScan-wait` trước spider/API import chưa đủ; nếu tiếp tục gửi request sau bước wait thì cần đợi lại. Đặt alert filters sau khi alerts đã sinh có thể không sửa các alerts cũ tùy chức năng; kiểm chứng điều này trên version đã pin.

## 8. Phân tách cấu hình ứng dụng, scan policy và CI gate

Một file YAML không nên đồng thời được coi là **phê duyệt phạm vi**, **bộ test**, **báo cáo kết quả** và **chính sách release**.

### Ba lớp cấu hình

1. **ZAP plan:** Context, URL, scanner settings, jobs, report file, thresholds.
2. **Test inventory:** Expected endpoints/operations, roles, fixture ids, required response asserts.
3. **Policy gate:** Health requirements, confirmed new high/critical, accepted risk có hạn, publication safety.

Ví dụ gate phải đọc **scan manifest đã được CI cấp** thay vì tin một file do PR author tự sửa:

```yaml
# Schema KHÁI NIỆM của tổ chức; không phải ZAP AF config.
scan_manifest:
  scan_id: DAST-ZAP-008-LAB
  artifact: approved-staging-digest
  zap_image_digest: pinned-image-digest
  zap_addons: approved-addon-list
  plan_ref: reviewed-plan-commit
  context: orders-staging
  identities: [anonymous, buyer-A, buyer-B]
  expected_operations: 18
  observed_operations: PENDING
  auth_health: PENDING
  passive_queue_drained: PENDING
  active_authorization: NOT_GRANTED
  scan_status: PENDING
  raw_report_location: restricted
  public_summary_status: BLOCKED_UNTIL_SANITIZED
```

**Không tự điền `PASS` chỉ vì lệnh trả exit code 0.** `expected_operations` đến từ inventory có owner; `observed_operations` từ request/response có bằng chứng. Scan manifest nên được ký/kiểm soát quyền ghi nếu dùng làm gate.

## 9. Authenticated scanning: không chỉ là đưa username/password

Một request đi tới API protected cần identity/session thực sự hợp lệ. Những thứ cần cấu hình:

- Phương thức authentication: form, JSON, HTTP, browser-based, script/custom, OAuth/OIDC theo khả năng ZAP version.
- Session management: cookie, headers/bearer, re-authentication, rotation/refresh.
- Verification: dấu hiệu **logged in/logged out** đáng tin hoặc endpoint kiểm tra status.
- User contexts: buyer-A, buyer-B, support; không trộn session.
- Authorization oracle: user nào **được phép** thao tác nào đối với object nào.
- Fixture state: object thuộc buyer-A có tồn tại trước negative test.
- Token secrecy: không để raw bearer cookie/log trong plan committed hoặc report.
- Error behavior: redirect về login/`401` phải tạo **AUTH_FAILURE/SCAN_INCOMPLETE** nếu job cần protected routes.

### Ví dụ mẫu Browser-based Authentication

```yaml
# Trích đoạn AF cho staging/lab, chỉ khi đã xác minh add-on và flow.
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      authentication:
        method: browser
        parameters:
          loginPageUrl: https://staging.example.test/login
        verification:
          method: autodetect
      sessionManagement:
        method: autodetect
      users:
        - name: buyer-A
          credentials:
            username: '${ZAP_TEST_USER}'
            password: '${ZAP_TEST_PASSWORD}'
```

Biến `${ZAP_TEST_USER}` trong ví dụ là **cú pháp biến của Automation Framework** được lấy từ môi trường theo cách hệ thống hiện dùng. Không hardcode secret thật. Browser-based auth có thể cần các add-ons/browser drivers, và `autodetect` không đảm bảo kết quả đúng cho mọi SSO/CAPTCHA/MFA. Mọi trường hợp phải kiểm chứng login signal, session và request protected thực.

### Tại sao kiểm tra ALLOW trước DENY?

Một test cross-owner trả `401` có thể do token của buyer-B hết hạn. Nó **không chứng minh** API từ chối truy cập object của buyer-A vì policy. Phải có:

1. Buyer-A gọi được own object (`ALLOW control`).
2. Buyer-B gọi được own object hoặc một protected API khác (`session alive`).
3. Buyer-B gọi object A và nhận DENY theo contract.
4. Response/side effects không lộ data A.
5. Các request đều dùng fixture đã seed và cùng deployment.

ZAP generic không tự suy ra toàn bộ business authorization. Cần API/test harness theo ma trận quyền; ZAP cung cấp traffic và một phần alert bổ sung.

## 10. Khám phá bề mặt: traditional Spider, AJAX/Client Spider, contract import

**Discovery coverage** là cửa ngõ của DAST: endpoint không được chạm thường không được passive scan kiểm tra, và sẽ thiếu input cho active scan.

| Cơ chế | Phù hợp | Hạn chế |
|---|---|---|
| **Traditional Spider** | HTML links/forms và URL patterns | Không hiểu mọi navigation phụ thuộc JS |
| **AJAX Spider** | SPA/JS UI paths được kích hoạt qua browser | Cần browser/driver, có thể click actions gây tác động |
| **Client Spider** (nếu add-on có) | Modern client-side app navigation | Cần cấu hình, version/add-on và test reachability |
| **OpenAPI import** | REST API definitions và request schema | Spec có thể thiếu workflows, operation auth và input examples |
| **GraphQL import** | Query/mutation/field space | Không tự bao phủ business policy từng resolver |
| **Proxy via manual/API tests** | Đường nghiệp vụ cụ thể có oracle | Chỉ bao phủ các journeys thực thi |

### Chọn theo kiến trúc, không theo “quét sâu”

- Spring MVC SSR: có thể bắt đầu bằng traditional spider.
- React SPA: thêm browser/Client Spider hoặc Playwright journeys để kích hoạt routes.
- REST API chỉ JSON: ưu tiên OpenAPI import và requestor/API tests có context auth.
- GraphQL một endpoint: đo **operations và fields**, không dùng URL count làm coverage.
- WebSocket/gRPC: đánh giá add-on/protocol harness riêng; không mặc định cùng profile ZAP bao phủ mọi message.

### Giới hạn khám phá

- Đặt `maxDuration`, `maxDepth`/thông số crawler phù hợp, số requests và egress budgets.
- Tránh infinite pagination/calendar/search term generation.
- Không crawl logout, delete, transfer hoặc payment endpoints.
- Tách HTTP GET “read-only” khỏi GET endpoints có side effect do ứng dụng thiết kế sai.
- Không để browser spider bấm “submit order” trên dữ liệu thật.
- Ghi các route/operations bắt buộc mà browser không nhìn thấy.

## 11. Nhập OpenAPI an toàn: server URL, methods, schemas

ZAP hỗ trợ import OpenAPI từ URL hoặc file thông qua add-on. Automation Framework có job `openapi` và các tùy chọn như `apiFile`, `apiUrl`, `targetUrl`, `context` tùy phiên bản cài đặt.

### Trích đoạn nhập một specification giả

```yaml
jobs:
  - type: openapi
    parameters:
      context: orders-staging
      apiFile: /zap/wrk/openapi-safe.yaml
      targetUrl: https://staging.example.test
      maxMessages: 20
```

**Đây không phải một chỉ thị “chạy mọi operation an toàn”.** Cần review spec đã giảm các operations mutating/sensitive, kiểm soát server URL override và xác minh messages thật. Trong một số cơ chế import, `maxMessages` là giới hạn mềm vì redirect; nó **không thay** network egress restrictions.

### Những nguồn gây coverage giả

- OpenAPI trong repo có `servers` trỏ sang production.
- Contract mô tả `POST /payments/charge` nhưng tài khoản test có quyền gọi thật.
- Thiếu JSON example hợp lệ khiến nhiều request trả `400`.
- Endpoint yêu cầu tạo object trước thì import trực tiếp nhận `404`/`409`.
- API dùng OAuth2 client credentials nhưng ZAP không có token đúng.
- Một `/graphql` URL được đếm là một API operation dù có nhiều resolvers.
- API có version `/v1` và `/v2` nhưng chỉ import một bản.
- OpenAPI generated từ source không đồng bộ deployment đang quét.

### Đo API coverage

Sử dụng **HTTP method + normalized path template + identity + workflow state**:

```text
GET /api/orders/{id} @buyer-A, existing owned order
GET /api/orders/{id} @buyer-B, existing cross-owner order
POST /api/orders   @buyer-A, synthetic fixture only
GET /api/catalog    @anonymous, public content
```

Một response `200` ở URL random không thay thế kiểm thử đúng actor và object. Ngược lại, `401/404` hàng loạt có thể là setup failure, không được tính `DENY` hợp lệ.

## 12. Passive scanning: không gửi payload tấn công, nhưng cần traffic hợp lệ

**Passive rules** phân tích những request/response mà ZAP đã quan sát; thông thường chúng không tự phát ra payload chủ động để tìm lỗ hổng. Chúng có thể phát hiện dấu hiệu về cookies, headers, information disclosure, reflection hoặc cấu hình.

### Ví dụ những rule groups cần triage

| Nhóm | Ví dụ nhận diện | Điều cần xác minh |
|---|---|---|
| Security headers | Thiếu `X-Content-Type-Options`, CSP/anti-framing | Response type, policy bảo vệ và browser context |
| Cookie flags | Cookie thiếu `Secure`/`HttpOnly`/`SameSite` | Cookie có mang session không, scheme/domain/path |
| Cache control | Response nhạy cảm có cache policy không rõ | Có PII/credential hay public asset? |
| Information disclosure | Stack trace/debug error/header versions | Data nào thực sự bị lộ và ai thấy |
| Reflected input | Chuỗi input xuất hiện trong response | HTML/attribute/JS context có autoescape không |
| Mixed content | HTTP resource từ HTTPS page | Endpoint thực, CSP/mixed-content policies |
| CORS response | Header cho origin ngoài policy | Browser accessibility, credentials, server auth |

**Một passive alert không tự chứng minh exploitable vulnerability.** Ví dụ response trang tĩnh công khai thiếu `Cache-Control: no-store` không giống response chứa hồ sơ cá nhân được cache công khai.

### Chờ passive queue thật sự kết thúc

```yaml
jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 30

  # Sau đây phải có bước tạo traffic hợp lệ:
  - type: spider
    parameters:
      context: orders-staging
      maxDuration: 2

  - type: passiveScan-wait
    parameters:
      maxDuration: 5
```

`maxDuration` của `passiveScan-wait` được đo theo **phút** theo job documentation; điều đó khác với `env.parameters.maxDuration` (thời gian toàn plan) có thể dùng đơn vị **giây**. Không nhầm lẫn units giữa jobs. Nếu queue không drained trước timeout, phải ghi tình trạng incomplete; không tự coi là không có alerts.

## 13. Active scanning: chỉ sau phê duyệt riêng

**Active Scan** gửi các request kiểm tra chủ động, có thể khiến trạng thái ứng dụng thay đổi, tạo tải hoặc tác dụng phụ. Với hệ thống có payment, order, user management hoặc email/webhook, rủi ro không chỉ là performance.

### Điều kiện không thể bỏ

- Scope/permission ghi rõ **active** và host/path được phép.
- Staging cô lập hoặc lab chuyên dụng.
- Test fixtures có thể rollback/cleanup.
- Không gọi production DB, payment, SMS hoặc email thật.
- Không gửi tới host ngoài scope dù redirect/SSRF behavior.
- Có whitelist/blacklist hoạt động có chủ đích.
- Giới hạn thời gian, concurrency, throughput, request budget.
- Có ứng cứu/kill switch khi health giảm.
- Có người trực/owner đủ quyền dừng job.
- Scan rules/attack strength/threshold được review.
- Báo cáo raw request/response nằm ở restricted store.
- Có tiêu chí kết thúc bất thường và cleanup trên FAIL.

### Ví dụ đoạn cấu hình active scan — không gắn vào plan mặc định

```yaml
# CHỈ ĐƯỢC THÊM SAU KHI CÓ ACTIVE-SCAN APPROVAL.
# Đoạn mẫu KHÔNG tự bảo đảm scan an toàn.
jobs:
  - type: activeScan
    parameters:
      context: orders-staging
      url: https://staging.example.test/api/catalog
      maxScanDurationInMins: 10
```

Lựa chọn tham số thật (including scan policy/attack strength/threading/max duration) **phải dựa trên add-on và phiên bản ZAP được duyệt**. Đừng coi việc scan `/api/catalog` trong ví dụ là cấp phép mặc định cho endpoint bất kỳ. Kiểm tra bằng `-autocheck` trước và dùng network controls. Nếu activeScan không được cấp quyền, **giữ job vắng mặt** thay vì thêm rồi bật/tắt thủ công một cách dễ nhầm.

### Vì sao “passive only” vẫn cần scope?

Vì spider/import/browser vẫn tạo traffic thật và có thể chạy vào route mutating hoặc origin ngoài quyền. Trong pipeline, một bước discovery được thiết kế sai cũng có thể phá dữ liệu. **Safe-by-default** phải áp dụng cho toàn chuỗi, không chỉ active rules.

## 14. Tạo Automation Framework plan chỉ passive cho staging

Đây là một **mẫu plan gần với cú pháp Automation Framework** để lab có thể điều chỉnh. Nó cố ý không có `activeScan`, không hardcode credentials và chỉ dùng URL thuộc vùng giả định.

```yaml
# zap-passive-plan.yaml - LAB ONLY, phải sửa theo app đã được phép.
env:
  contexts:
    - name: orders-staging
      urls:
        - https://staging.example.test
      includePaths:
        - '^https://staging\.example\.test/(?:health|api/catalog)(?:[/?].*)?$'
      excludePaths:
        - '^https://staging\.example\.test/(?:logout|payments|admin)(?:[/?].*)?$'

  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 600

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 25

  - type: spider
    parameters:
      context: orders-staging
      url: https://staging.example.test/api/catalog
      maxDuration: 2
      maxDepth: 3

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: zap-passive-report.html
      reportTitle: "Authorized Staging Passive Review"
      displayReport: false

  - type: exitStatus
    parameters:
      warnLevel: Medium
      errorLevel: High
```

### Điều gì đáng chú ý?

- `urls` là context origin; `includePaths` và `excludePaths` dùng regex để giới hạn.
- `failOnError` và `continueOnFailure` xác định hành vi khi jobs lỗi.
- `maxDuration` toàn plan không đồng nghĩa giới hạn số request.
- `passiveScan-config` xuất hiện trước spider để áp policy trước traffic.
- `spider` có thời hạn và độ sâu.
- `passiveScan-wait` chạy sau spider, trước report.
- `reportDir` phải tồn tại/ghi được trong container và chỉ nhóm được quyền đọc.
- `exitStatus` đặt ngưỡng theo ZAP alerts; **không thay triage và quality gate của tổ chức**.

### Những điều ví dụ chưa chứng minh

- Authenticated API operations: plan này không dùng credentials; chỉ nên áp cho **public/safe endpoints** trong scope.
- API JSON-only discovery: traditional Spider có thể tìm rất ít nếu không có HTML links.
- Full coverage: hai URL/path giả định không đại diện cho mọi business operation.
- Version compatibility: add-ons, AF schema, templates và options cần được verify.
- Network safety: Context regex không thay egress firewall.
- Report sanitization: HTML raw report có thể chứa details, nên **không publish trực tiếp**.

## 15. Validate plan, chạy headless và xuất report

Automation Framework có các CLI options như `-autocheck` để kiểm tra plan, `-autorun` để chạy, `-autogenmin`/`-autogenmax` để tạo template. Nên chạy kiểm tra trước khi gửi traffic.

### Ví dụ với ZAP cài sẵn

```bash
# Chạy trên máy CI/lab đã cài ZAP CLI phù hợp.
# -autocheck chỉ kiểm tra cấu hình theo công cụ; không chứng minh
# target/credentials/scanning policy đã an toàn trong thực tế.
./zap.sh -cmd -autocheck zap-passive-plan.yaml

# CHỈ THỰC THI sau scope approval và network allowlist.
./zap.sh -cmd -autorun zap-passive-plan.yaml
```

`-cmd` giúp chạy không mở giao diện và thoát khi jobs kết thúc, phù hợp headless CI. Khi debug, có thể mở UI theo quyền được cho phép để xem Context/Sites/History mà không sửa source production.

### Container image và mount

```bash
# POSIX shell, trong thư mục lab chứa plan và restricted-output.
# Không dùng đường dẫn này để quét URL ngoài quyền.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autocheck /zap/wrk/zap-passive-plan.yaml
```

`stable` thuận tiện cho lab nhưng **không đủ để tái hiện production CI** vì tag có thể trỏ sang image mới. Pipeline thật nên pin image digest/phiên bản theo quy trình supply chain, ghi add-on versions, xác minh network và file permissions. Docker bind mount `/zap/wrk` có thể tạo report chứa chi tiết nhạy cảm trên máy host; dùng thư mục riêng và quyền phù hợp.

### Đừng coi `autocheck` là “scan completed”

Kiểm tra cú pháp không xác nhận:

- App staging có đang chạy.
- Host được truy cập qua network policy.
- Context URL khớp actual routes.
- Credentials đã đăng nhập.
- Spider có khám phá operation.
- Passive queue đã drained.
- Output report đã được tạo.
- Security gate đã PASS.

Cần **một lượt thực thi có bằng chứng** trên môi trường giả/được phép, và đánh giá health.

## 16. Packaged Baseline Scan: đường nhanh để bắt đầu tự động hóa

Để làm quen CI với DAST trước khi xây AF plan phức tạp, một nhóm có thể dùng **`zap-baseline.py`** trong container chính thức. Theo tài liệu ZAP, script chạy spider trong thời gian giới hạn (mặc định khoảng một phút), đợi passive scan và tạo report. Nó **không chạy active attack rules**, nhưng spider vẫn gửi requests để khám phá.

### Ví dụ dùng Docker trong lab

```bash
# Chạy trên host được phép, với folder riêng cho report.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 1 \
  -r baseline.html \
  -J baseline.json
```

**Điều kiện:** `staging.example.test` là host ví dụ không có thật trong bài. Thay bằng staging được ủy quyền, đặt network limits và phê duyệt rõ ràng. Các tuỳ chọn `-r` và `-J` xuất HTML và JSON vào mount theo cách packaged scan hỗ trợ. **Giữ raw reports restricted**, bởi dữ liệu trong alerts có thể chứa URL, parameters, snippets hoặc token.

### Cấu hình rule policy riêng

Packaged scan có tham số `-c` để đọc config gồm rule ID và hành động `WARN/FAIL/IGNORE/INFO`. Một report có nhiều WARN không tự đồng nghĩa có confirmed vulnerability, và config `IGNORE` không đồng nghĩa false positive. Đừng tạo config “IGNORE all” chỉ để job xanh.

### Exit codes của packaged scan

Với các phiên bản packaged scan được tài liệu ZAP mô tả, thường có:

| Exit | Ý nghĩa của script | Cách CI diễn giải |
|---|---|---|
| **0** | Không có điều kiện FAIL/WARN theo policy của script | Chưa đủ để kết luận full coverage |
| **1** | Có ít nhất một FAIL | Review finding severity/policy |
| **2** | Có WARN, không FAIL | Triage; không mặc nhiên fail release |
| **3** | Lỗi khác/scan không hoàn tất hợp lệ | **SCAN_FAILED**, sửa môi trường/tool |

**Không nuốt exit 3 thành “không có lỗ hổng”.** `-I` ở baseline có thể thay cách cảnh báo ảnh hưởng exit status; không dùng để vô hiệu gate một cách vô trách nhiệm. Với Automation Framework, exit codes mặc định và job `exitStatus` có cơ chế riêng — **không giả rằng các wrappers giống hệt nhau ở mọi version**.

## 17. Full Scan và API Scan: chọn đúng chế độ rủi ro

Ngoài Baseline, ZAP còn có các packaged scripts dành cho quét sâu hơn. Tên “Full” hoặc “API” **không phải nhãn bảo đảm an toàn**; phải biết chúng phát sinh request nào.

### Full Scan

`zap-full-scan.py` chạy bước spider (và có thể thêm browser spider) rồi **active scan**. Những request chủ động có thể làm thay đổi dữ liệu, gây tải hoặc tạo tình trạng bất thường. Vì vậy, chỉ sử dụng trong một **staging/lab đã cho phép active testing**.

```bash
# MINH HỌA, KHÔNG THỰC THI nếu chưa có active-scan approval.
# Đây KHÔNG PHẢI command cho production hoặc môi trường chia sẻ.
docker run --rm \
  -v "$(pwd):/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-full-scan.py \
  -t https://isolated-lab.example.test \
  -r restricted-full-report.html
```

Không chỉ dựa vào `-t` để kiểm soát tác động. Cần context, explicit allowlist, out-of-scope blocking, network isolation, scan policies có giới hạn, preflight và cleanup. Nếu không có các điều kiện ấy, **không chạy** Full Scan.

### API Scan

`zap-api-scan.py` sử dụng tài liệu OpenAPI/SOAP hoặc endpoint/schema GraphQL để tìm request có ý nghĩa; nó **có thể tiến hành active scan mặc định**. Với các phiên bản hỗ trợ, option `-S` là safe mode để bỏ active scan và dùng baseline-like behavior.

```bash
# Ví dụ minh họa cách nhận diện cấu hình, không chạy vào target thật.
zap-api-scan.py -h

# Dạng cú pháp API Scan theo tài liệu; chỉ dùng khi target được cấp phép:
# zap-api-scan.py -t /zap/wrk/openapi-safe.yaml -f openapi -S
```

**Đừng suy diễn** việc dùng `-S` biến mọi bước nhập OpenAPI thành tuyệt đối không tác động. Spec có thể bao gồm operations mutating, đường redirect hoặc workflow state-dependent. Cần xem chức năng importer/version và kiểm thử trên fixture an toàn.

### Bảng quyết định

| Mục tiêu | Chế độ ưu tiên | Có tự bật active? |
|---|---|---|
| Kiểm tra headers/cookie trên vài trang public-safe | Baseline/passive | Không |
| SPA authenticated routes cần discovery | AF + browser/Client Spider + passive wait | Không mặc định |
| REST inventory và passive signal | AF + OpenAPI import có giới hạn + passive | Không mặc định |
| API vulnerability checks chủ động | API Scan/AF active profile đã duyệt | Chỉ khi có active authorization |
| Deep periodic staging test | Full Scan hoặc AF active chọn lọc | Cần approval riêng |
| Cross-tenant BOLA/logic quyền | API harness + fixture/oracle, ZAP hỗ trợ traffic | Không tự phụ thuộc generic active alerts |
| Một batch worker không có HTTP surface | SAST/integration tests | ZAP web scanner có thể không phù hợp |

## 18. Tích hợp CI/CD: chia bước cho dễ kiểm chứng

Một job duy nhất “start → scan → upload report” rất khó phân biệt **scanner fail**, **coverage fail** và **finding policy fail**. Nên chia thành các giai đoạn có artifact/provenance riêng.

```mermaid
flowchart TD
    A["PR / deploy / nightly trigger"] --> B["Authorization + scope validation"]
    B --> C["Provision isolated staging"]
    C --> D["Seed fake data / test users"]
    D --> E["Health + auth smoke checks"]
    E --> F["Run AF/Baseline with pinned ZAP"]
    F --> G["Collect restricted diagnostics"]
    G --> H{"Scan/coverage PASS?"}
    H -->|Không| X["SCAN_FAILED / INCOMPLETE"]
    H -->|Có| I["Normalize / dedupe / triage"]
    I --> J["Sanitize summary"]
    J --> K{"Policy gate"}
    K -->|PASS| L["Required status check"]
    K -->|BLOCK| M["Fix + rerun"]
    K -->|REVIEW| N["Authorized review"]
    X --> O["Cleanup fixtures"]
    L --> O
    M --> O
    N --> O
```

### Các job và điều kiện

| Job | Input tin cậy | Output | Fail condition |
|---|---|---|---|
| `validate-scope` | Approved hosts, methods, scan profile | Authorization manifest | Unknown host/active không được duyệt |
| `deploy-staging` | Artifact digest, IaC approved | Ready target + URL | Deploy không khớp commit |
| `seed-fixtures` | Synthetic fixture spec | Actor/object IDs | Có data thật hoặc không rollback |
| `auth-smoke` | Test credentials restricted | Auth/ALLOW baseline | All 401, login loop, expired token |
| `zap-run` | Reviewed plan + pinned ZAP/add-ons | Raw report restricted + diagnostics | Timeout, job error, unexpected URL |
| `coverage-check` | Approved inventory + observed requests | Operation/role/state coverage | Thiếu critical route/identity |
| `normalize/triage` | Restricted report + issue baseline | Canonical finding candidates | Schema/logic unknown |
| `publish` | Sanitized allowlist fields | Summary/status check | Secret/PII leak risk |
| `policy-gate` | Scan integrity + confirmed findings + waivers | PASS/BLOCK/REVIEW | Missing evidence hoặc vi phạm |
| `teardown` | Run ID + fixture ID | Cleanup result | Fixture còn tồn tại/side effect |

**Teardown cần được thiết kế chạy cả khi scan thất bại**, nhưng bản thân việc teardown thành công **không** được làm mất trạng thái fail của scanner. Các secrets dùng trong từng job phải có scope nhỏ nhất.

## 19. GitHub Actions mẫu: baseline không active

Ví dụ dưới đây chỉ diễn giải một **workflow cho môi trường thử nghiệm được cấp phép**. Nó có tính thực hành hơn việc chỉ `echo`, nhưng vẫn cần tích hợp scope approval/health/coverage ngoài bản mẫu trước khi dùng làm required gate.

```yaml
# .github/workflows/zap-passive-lab.yml (MẪU, không dùng ngay ở prod)
name: zap-passive-authorized-lab

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  passive-scan:
    # Runner cần có network chỉ đến lab và approval đã được thiết lập.
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout reviewed config
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Make restricted output directory
        run: |
          mkdir -p restricted-zap
          chmod 700 restricted-zap

      - name: Run ZAP Baseline on approved lab target
        run: |
          docker run --rm \
            -v "${PWD}/restricted-zap:/zap/wrk:rw" \
            ghcr.io/zaproxy/zaproxy:stable \
            zap-baseline.py \
            -t https://staging.example.test \
            -m 1 \
            -r baseline.html \
            -J baseline.json

      - name: Assert restricted report exists
        run: |
          test -s restricted-zap/baseline.json
          test -s restricted-zap/baseline.html

      # Không upload raw JSON/HTML báo cáo vào public artifact.
      # CI thật cần scan-health, coverage, sanitizer và policy jobs
      # riêng sau bước thu kết quả.
```

**Không chạy nguyên workflow thành security gate hoàn chỉnh.** Các hạn chế:

- `staging.example.test` là host giả; thay bằng host được phê duyệt và **không để PR author tự định đích quét**.
- GitHub-hosted runner có thể không truy cập được staging private network. Cần runner được cấp quyền phù hợp và network egress allowlist.
- `ghcr.io/zaproxy/zaproxy:stable` là tag động; production pin image digest và add-on versions.
- `actions/checkout@v4` minh họa nhưng cần pin SHA nếu supply-chain policy yêu cầu.
- Step report `test -s` chỉ kiểm file có bytes, không bảo đảm scanner thực sự chạm đủ endpoints.
- Packaged Baseline có exit 2 nếu chỉ WARN. Mặc định GitHub Actions coi nonzero là thất bại; tổ chức cần **phân loại exit 1/2/3** và kết hợp policy, không dùng `|| true` để che mọi lỗi.
- Chưa có authenticated discovery; không nên chấm đạt protected route coverage.
- Chưa có sanitize job và branch protection; không công bố báo cáo chứa token/snippets.

### Một nguyên tắc quan trọng

**Đừng dùng `continue-on-error: true` ở bước quét rồi để workflow tự báo xanh** khi ZAP gặp timeout, 401 hàng loạt hoặc lỗi container. Nếu cần tiếp tục thu diagnostics sau failure, có thể thiết kế job sau chạy có điều kiện nhưng **required security status vẫn fail** khi integrity không đạt.

## 20. GitLab/Jenkins hoặc orchestrator khác: giữ cùng hợp đồng

Không phụ thuộc hệ CI, cần giữ các bất biến:

- ZAP image/plan/ruleset được version-control và phê duyệt.
- Chỉ scan deployment đã được đối chiếu commit/digest.
- URL target không đến từ input tùy ý của PR.
- Secrets qua secure variables/credential store, không đi vào args/logs.
- Network boundary chặn outbound không được phép.
- Passive/active profiles phân biệt rõ.
- Nonzero scan errors không bị diễn giải là 0 alerts.
- Report raw được lưu trong restricted store.
- Coverage và sanitize jobs phải chạy trước khi publish.
- Teardown được bảo đảm khi FAIL/timeout.
- Chỉ trusted status check có thể cho merge/release.

### Không để báo cáo tạo ra lỗ hổng supply chain

Nếu job quét cần một ZAP add-on được tải tự động từ network mỗi lần, **version drift hoặc nguồn add-on bị thay đổi** có thể làm results thay đổi. Chỉ cài add-ons qua nguồn/cấu hình đã duyệt, pin phiên bản khi có thể, và ghi inventory version vào scan manifest.

## 21. Thứ tự jobs và điều kiện chờ: lỗi thường bị bỏ qua

Automation Framework thực hiện jobs theo thứ tự trong plan. Đây là điểm mạnh nhưng cũng là nguồn lỗi “scan completed” giả.

### Thứ tự hợp lý

1. Load Context, variables và configs.
2. Cấu hình passive rules, filters/replacers thích hợp.
3. Tạo authenticated session/test identity nếu cần.
4. Kiểm tra ALLOW baseline và authenticated endpoint.
5. Import API contract và/hoặc chạy spider/browser journeys.
6. Chờ passive queue xử lý hết các messages đã thu.
7. **Chỉ khi được phép:** active scan policy/scan và theo dõi completion.
8. Nếu active scan sinh requests mới, đợi passive queue lần nữa.
9. Export reports và diagnostics.
10. Áp `exitStatus`, đồng thời chạy integrity/coverage checks của CI.
11. Cleanup/reset fixtures và đóng hồ sơ kết quả.

### Thứ tự sai và hậu quả

| Thứ tự sai | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| `passiveScan-wait` trước spider | Chờ khi chưa có messages | Chuyển sau khám phá |
| `report` trước passive wait | Bỏ cảnh báo còn trong hàng đợi | Đợi scanner drain rồi report |
| `alertFilter` sau report | Không áp filter đúng kết quả | Config trước các jobs sinh alert |
| `activeScan` trước auth smoke | Gửi request vào login/error page | Verify identity và scope trước |
| `openapi` sau report | API endpoints chưa vào báo cáo | Import trước scan/report |
| `exitStatus` quá sớm | Exit không phản ánh kết quả cuối | Đặt sau jobs sinh alerts |
| Teardown trước request cuối | Fixture bị mất, tất cả trả 404 | Cleanup sau hoàn tất và fail-safe |
| Thay deployment khi spider đang chạy | Results thuộc nhiều artifact | Lock release digest/run window |

### Phân biệt đợi “queue empty” với “coverage đủ”

`passiveScan-wait` chứng minh passive queue có cơ hội hoàn tất trong giới hạn; nó **không chứng minh** đã khám phá mọi route hay đăng nhập đúng. Một automation health check mạnh cần thêm **operation/role/state assertions**.

## 22. Chờ theo timeout có kiểm soát và xử lý slow staging

Một CI job phải có deadline để không treo vô hạn, nhưng timeout nhỏ quá gây false negative hoặc scan incomplete.

### Thời gian nên tách

| Thời gian | Đối tượng | Cách đánh giá |
|---|---|---|
| Application startup | Deploy/health | App có sẵn sàng cho requests? |
| Authentication | Login/refresh | Identity có hợp lệ và ổn định? |
| Spider duration | Khám phá | Đủ routes quan trọng trước stop? |
| Passive wait | Alert processing | Queue có drained hay timeout? |
| Active duration | Approved active stage | Rule/policy có kết thúc trong budget? |
| Total plan duration | AF env | Có bị kill giữa pipeline? |
| CI job timeout | Runner/orchestrator | Có thu được diagnostics và cleanup? |

**Giới hạn thời gian không tự tạo coverage guarantee**. Nếu app chậm và chỉ khám phá được 2/40 operations trước `maxDuration`, phải báo `COVERAGE_GAP` hoặc `SCAN_INCOMPLETE`, không ghi “0 high alerts, PASS”.

### Khi gặp rate limiting

Một server trả `429 Too Many Requests` có thể là **kiểm soát vận hành hợp lệ**. ZAP nên giảm tốc/điều chỉnh request budget và đánh dấu phần chưa kiểm; không tăng concurrency để “vượt qua 429”. Nếu đã vượt ngưỡng tải được cấp phép, dừng và thông báo service owner.

### Khi gặp `503` hoặc latency tăng đột biến

- Dừng/giảm scan theo runbook.
- Kiểm tra staging health và tác động side effects.
- Không tiếp tục active scan mà không đánh giá.
- Gắn `RUN_INTERRUPTED` và bảo toàn diagnostics restricted.
- Chỉ chạy lại khi môi trường ổn và có quyền tiếp tục.

## 23. Xuất báo cáo: HTML, JSON, metadata và chất lượng bằng chứng

Báo cáo DAST cần phục vụ **hai đối tượng**: người triage phải xem được bằng chứng hạn chế quyền; người quản trị/PR reviewer cần **tóm tắt giảm dữ liệu**.

### Những dạng report thường gặp

| Dạng | Công dụng | Giới hạn/rủi ro |
|---|---|---|
| HTML | Reviewer xem risk/confidence/URL và recommendations | Có thể lộ URLs, parameter values, snippets |
| JSON | Pipeline parse/normalize findings | Schema thay đổi theo report/template/versions |
| XML/Markdown | Tích hợp hệ thống/định dạng khác | Không tự sanitize |
| AF `report` template | Chọn template, file, sites, sections | Template/add-on phải được cài và xác nhận |
| Scan manifest | Provenance, scope, health, auth/coverage | Không thay bằng chứng finding |
| Sanitized summary | PR/management dashboard | Không đủ để tự xác minh root cause |

### Ví dụ AF report job

```yaml
jobs:
  - type: report
    parameters:
      template: risk-confidence-html
      reportDir: /zap/wrk/restricted-output
      reportFile: zap-staging-report.html
      reportTitle: "Authorized Staging Scan"
      reportDescription: "Synthetic data only; internal restricted evidence"
      displayReport: false
    risks:
      - high
      - medium
      - low
      - info
```

**Các parameter/template IDs là dạng được tài liệu ZAP mô tả, nhưng add-on cụ thể phải được cài.** Phải chạy thử trên image đã pin và kiểm tra file thực, không tự tin vì plan YAML hợp lệ.

### Phân cấp lưu trữ

- `restricted raw report`: chỉ AppSec/owner được phép, retention ngắn theo policy.
- `sanitized summary`: category, counts, canonical finding ID, run metadata, links restricted, không có token/raw messages.
- `CI status`: PASS/BLOCK/REVIEW/SCAN_INCOMPLETE kèm lý do an toàn.
- `audit record`: người duyệt, version, asset, deadline và kế hoạch sửa.

Một report HTML không phải “kết luận kiểm thử đã thành công”. Nó là **dữ liệu cần được kiểm chứng và quản lý**.

## 24. Giảm dữ liệu nhạy cảm trước khi publish

ZAP có thể quan sát hoặc lưu:

- `Authorization: Bearer ...`, session cookies và anti-CSRF tokens.
- Query strings chứa token, email, account IDs hoặc PII.
- JSON request/response bodies chứa địa chỉ, hồ sơ hoặc số giao dịch.
- Error details, stack traces, internal service hostnames.
- Screenshots/browser traces của trang đã đăng nhập.
- Biến test credentials/cấu hình authentication nếu reporter vô tình in.
- Source contexts của parameter hoặc HTTP History khi reviewer export.

### Quy tắc “không công bố thô”

**Không tự upload raw report file lên PR artifact, tạo issue từ toàn `request/response` hoặc gửi vào chat chung.** Trước khi publish cần field allowlist, kiểm tra dữ liệu nhạy cảm và quyền của đích.

### Mẫu sanitized summary nội bộ

```json
{
  "schema": "zap-safe-summary-v1",
  "scan_id": "ZAP-SCAN-008",
  "target_service": "orders-api",
  "artifact_ref": "approved-digest",
  "scope": "authorized-staging",
  "profile": "passive",
  "scan_integrity": "PASS",
  "auth_health": "PASS",
  "required_routes": 18,
  "verified_routes": 16,
  "coverage_state": "INCOMPLETE",
  "alerts_by_risk": {
    "high": 0,
    "medium": 2,
    "low": 4
  },
  "canonical_findings": ["SEC-ORD-017", "SEC-ORD-031"],
  "raw_evidence_ref": "restricted-evidence-store",
  "publication_status": "SANITIZED"
}
```

**Dữ liệu hoàn toàn giả.** Với `16/18` operations đạt, output đúng phải ghi **INCOMPLETE** chứ không chuyển scan result sang PASS full-coverage. `scan_integrity: PASS` ở đây nghĩa tool chạy hợp lệ, tách biệt với coverage. Không cần đẩy raw URIs, tokens hoặc response snippets vào summary.

### Không chỉ dùng regex để “cắt bí mật”

Một sanitizer chỉ xóa chuỗi khớp `Bearer [A-Za-z0-9]+` có thể bỏ lọt cookies, API keys khác định dạng hoặc dữ liệu nhạy cảm trong JSON/URL. **Ưu tiên allowlist fields tạo mới từ dữ liệu chuẩn hóa**, không sao chép nguyên alert rồi regex redaction.

## 25. Chuẩn hóa alerts để triage: risk, confidence, route, actor

ZAP alerts là **tín hiệu của tool**; sau triage, hệ thống cần quản lý **canonical findings**.

### Tối thiểu một finding có

```yaml
finding_id: SEC-ORD-017
source_tool: OWASP_ZAP
scan_id: ZAP-SCAN-008
service: orders-api
artifact_ref: approved-staging-digest
rule_id: "record-real-plugin-id"
cwe: "record-if-known"
category: "COOKIE_SECURITY_POLICY"
risk_level: MEDIUM
confidence: NEEDS_VERIFICATION
route_template: "GET /api/orders/{id}"
actor: buyer-A
tenant_context: TEST_T1
verification_state: NEEDS_VERIFICATION
owner: orders-team
observed_at: "YYYY-MM-DD"
evidence_ref: restricted-only
exception_ref: null
```

Đây là schema giả để học, không phải alert do ZAP sinh ra. Trường `risk_level` từ tool không tự là confirmed exploit severity; `confidence` do reviewer đánh giá phải có bằng chứng.

### Một alert chưa confirmed thường cần gì?

- Expected HTTP behavior và thực tế, trong đúng actor/session.
- Parameter/header liên quan **được mô tả không lộ raw value**.
- Ứng dụng dùng SSL/TLS, cookies, cache, template hoặc auth policy ra sao.
- Có false positive vì public/static response hay framework tự xử lý?
- Có controls, reachable path và điều kiện phụ không?
- Root cause thuộc code, reverse proxy, API gateway hay browser config?
- Có test an toàn trên đúng artifact/scope để tái hiện không?

### Dedupe tránh số cảnh báo tăng giả

ZAP có thể báo cùng một missing header trên 100 routes. Đó có thể là **một cấu hình reverse proxy sai** với nhiều affected responses; thường sửa bằng một thay đổi policy, không phải 100 tickets độc lập. Tuy nhiên nếu routes có security context khác nhau, giữ danh sách tác động và ngoại lệ thay vì gộp mù.

## 26. Ví dụ triage: cookie flags và security headers

### Tình huống

ZAP báo **Cookie No HttpOnly Flag** hoặc **Cookie Without Secure Flag** trên staging.

**Không kết luận** mọi cookie thiếu flag là session vulnerability. Một cookie chỉ ghi nhận tùy chọn giao diện không nhạy cảm có thể cần JavaScript đọc được; một **session cookie** mang token lại có yêu cầu bảo vệ khác.

### Bảng câu hỏi

| Câu hỏi | Điều cần kiểm |
|---|---|
| Cookie có mang session ID/credential không? | Nếu có, `HttpOnly` và `Secure`/`SameSite` theo policy |
| Cookie được set từ HTTPS origin? | Scheme, proxy TLS termination, browser behavior |
| Cookie scope nào? | `Domain`, `Path`, expiry |
| Cookie có cần JS đọc không? | Nếu là UI preference, có thể có lý do |
| Có thể bị gửi cross-site? | `SameSite`/CSRF design |
| Response có thuộc protected route? | Authenticated request và user permissions |
| Có chạy ở prod config không? | Build/env/proxy config |
| ZAP quét đúng phiên bản? | Artifact provenance và health |

### Kết luận có điều kiện

- **Confirmed issue:** session cookie thiếu flag bảo vệ quan trọng, code/config minh chứng.
- **False positive/expected behavior:** non-sensitive preference cookie cần JS, được review rõ ràng.
- **Needs verification:** không biết cookie nào là session hoặc proxy production khác.
- **Scan incomplete:** tất cả response là login error hoặc staging không ở HTTPS như contract.

Tương tự, thiếu `Content-Security-Policy` cần xét **loại trang, nguồn tài nguyên và threat model**, không tự gán “ứng dụng có XSS”. CSP là lớp defense in depth, không thay sửa unsafe HTML sink.

## 27. Ví dụ triage: reflection, XSS và SQLi khi ZAP báo

### Reflection không tự là XSS

ZAP thấy chuỗi từ `q` trở lại HTML. Nếu template render như **text đã escape** thì đây có thể là hành vi đúng. Kiểm tra context (HTML text, attribute, URL, JS string, DOM), sanitization và browser behavior bằng marker **vô hại** trong lab.

```text
<em data-zap-probe="safe-marker">TEST_ONLY</em>
```

Nếu contract là plain-text field, test mong đợi marker xuất hiện nguyên dạng chữ, không tạo element `em`. Việc element được tạo là dấu hiệu HTML injection; **chưa phải bằng chứng thực thi JavaScript** chỉ từ marker này.

### SQLi: cần chứng cứ từ source và parameter binding

Nếu ZAP gợi ý input làm query khác thường, triage với:

- Request/response fixture an toàn có đối chứng.
- Semgrep/CodeQL source-to-sink trong repo cùng artifact.
- Kiểm tra có raw SQL concat hay prepared statement.
- Dữ liệu giả trong database staging, không dùng production.
- Logging/query plans restricted, không phát tán giá trị nhạy cảm.

Một response `500` hoặc latency khác thường không tự chứng minh SQLi; có thể do validation/database outage. Ngược lại, CodeQL tìm SQL concat có thể là finding dù ZAP không chạm được route.

### BOLA/IDOR: generic ZAP không thay business oracle

Buyer A tạo order O. Buyer B dùng own token, thử đọc O theo test policy có phê duyệt. Một response `403` chỉ có ý nghĩa nếu B đã authenticated và O tồn tại; kiểm tra body/side effects không lộ dữ liệu. Đây là **API authorization test** bổ sung; đừng suy mọi BOLA được phát hiện bởi generic active scan.

## 28. Quality gates: báo ba quyết định thay vì chỉ xanh/đỏ

Một pipeline có thể trả một trong các trạng thái theo **policy của tổ chức**:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Tool healthy, coverage đạt, report sạch, policy không vi phạm | Có thể tiếp tục stage |
| `BLOCK_SECURITY` | New confirmed high/critical hoặc regression trái policy | Sửa/retest |
| `REVIEW_REQUIRED` | Alert high chưa xác minh, waiver chờ approval | Owner triage trước auto-merge |
| `SCAN_FAILED` | Container error, AF plan invalid, scan process failed | Sửa tool/môi trường |
| `SCAN_INCOMPLETE` | All 401, queue timeout, thiếu critical routes | Sửa auth/discovery/coverage |
| `SCOPE_VIOLATION` | Unexpected target host/route/active stage | Dừng ngay, điều tra |
| `PUBLICATION_BLOCKED` | Report chứa dữ liệu nhạy cảm hoặc schema unknown | Không upload, sanitize/restrict |
| `EXCEPTION_EXPIRED` | Waiver không còn hợp lệ | Re-review/risk decision |
| `NOT_APPLICABLE` | Không có HTTP app surface phù hợp và đã review scope | Dùng SAST/protocol tests khác |

Một **ZAP exit code 0** chỉ là một trong nhiều input. Các status trên là **tên trạng thái nội bộ minh họa**, không phải output enums bắt buộc của ZAP.

### Gating theo thời điểm

**PR:** ưu tiên không thêm lỗi mới, SAST fast và DAST smoke/passive scope giới hạn. Không ép active scan mỗi PR nếu không có staging cô lập.

**Scheduled:** full discovery và approved active test cho phần có thể quét an toàn; cập nhật backlog và detector coverage.

**Release:** xác nhận scan results còn tươi, full scan cần thiết đã chạy, confirmed findings/waivers trong giới hạn; không coi một PR clean scan thay full release risk review.

### Cân nhắc false positives

Không tự chặn mọi `Medium` chỉ vì ZAP gán mức risk. Cần confidence/asset exposure và điều kiện xác minh. Nhưng cũng không tự giảm `High` thành Info để cho pipeline xanh; mọi suppression/exception cần reason, scope, owner và expiry.

## 29. Đo coverage và health theo mẫu số có ý nghĩa

Một báo cáo nhiều URL không bảo đảm coverage. Với ứng dụng SPA + REST, đo theo inventory:

| Chỉ số | Mẫu số | Khi lệch |
|---|---|---|
| Operation coverage | `method + normalized route template` bắt buộc | Thiếu path: GAP |
| Authenticated operation coverage | Expected operation × actor | Missing role: GAP |
| Workflow-state coverage | Expected state transitions | Không tới transition: GAP |
| Browser route coverage | Required SPA routes/features | Lazy routes chưa đi tới: GAP |
| Passive completion | Messages cần xử lý | Queue timeout: INCOMPLETE |
| Response validity | Calls đúng contract, không all-401/404 | Environment/test setup lỗi |
| Active policy coverage | Chỉ các URL/rules đã được approve | Không được tự tăng |
| Scan freshness | Thời gian từ scan có health PASS trên artifact | Stale: review/block |
| Request budget adherence | Requests/timeout/concurrency được duyệt | Quá hạn: stop |
| Clean publication | Reports đạt allowlist/check | Fail: không publish |

### Ví dụ tính coverage

\[
C_{\text{ops}} =
\frac{\text{số required operations được kiểm đúng identity/state}}
{\text{tổng required operations đã phê duyệt}}
\]

Ví dụ có 25 required operations, 20 được kiểm bằng authenticated valid requests:

\[
C_{\text{ops}} = 20/25 = 80\%
\]

Nhưng nếu 5 operations chưa tới gồm **reset password** và **cross-tenant order lookup**, con số 80% không đủ để báo pass vì missing **critical operations**. Cần **hard requirements** theo risk thay vì chỉ tỷ lệ chung.

### Không đo “scan tốt” bằng số alerts

Một lần nâng ruleset có thể tăng số alerts dù app không thay đổi. Một lần hỏng auth có thể giảm alerts về 0. Báo **tool version, rule/add-on versions, scope, role coverage và scan health** cùng với findings.

## 30. Theo dõi lịch quét bị lỡ, thay đổi môi trường và lỗi tái phát

Scheduled scan có giá trị chỉ khi kết quả **đến đúng lịch và còn tương ứng với code đang chạy**.

### Những sự kiện cần cảnh báo

- Cron không khởi chạy do runner outage hoặc disabled schedule.
- Staging đang deploy bản khác với commit trong manifest.
- ZAP add-on/rulepack tự nâng khiến kết quả không so được.
- API schema không cập nhật theo backend.
- Cấu hình auth/SSO đổi khiến ZAP chỉ thấy login.
- Fixture seed job thất bại hoặc dọn sạch chưa đúng.
- Passive queue không drained do thời gian thiếu.
- Full active window bị hủy nhưng pipeline vẫn ghi kết quả cuối.
- Report bị lỗi/sanitizer thất bại.
- Một finding đã `FIXED_VERIFIED` xuất hiện lại (regression).

### Monitoring tối thiểu

```yaml
# Schema theo dõi của đội; KHÔNG phải config ZAP.
service: orders-api
required_full_scan_cadence: weekly
last_successful_run: "2026-12-01T03:00:00Z"
last_successful_artifact: "approved-deploy-digest"
latest_attempt:
  started_at: "2026-12-07T03:00:00Z"
  outcome: SCAN_INCOMPLETE
  reason: "AUTH_FAILURE"
next_action:
  owner: appsec-and-service-owner
  runbook: "restore test identity, verify scope, rerun"
freshness: STALE_FOR_NEW_RELEASE
```

Các ngày và values là **giả lập**. Không cập nhật `last_successful_run` khi scan mới bị lỗi; giữ lần cuối có health PASS và báo rõ **độ tươi của kết quả**.

## 31. Troubleshooting: 12 triệu chứng thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng và sửa |
|---|---|---|
| ZAP plan không chạy | YAML sai schema/thiếu add-on | `-autocheck`, log restricted, verify image |
| Spider thấy 0 URLs | Context includePaths sai/URL root không match | Validate regex full URL và health |
| Chỉ có `/login` | Cookie/token expired, SSO không được xử lý | Authentication verification, test user |
| Mọi API trả `401` | Auth config thiếu hoặc bearer không truyền | ALLOW control với test account |
| Mọi API trả `404` | Import spec targetUrl sai/deployment khác | So API contract và live routes |
| Có nhiều `400` | Request bodies/examples không hợp lệ | Contract fixture và workflow preparation |
| SPA chỉ thấy shell page | Traditional spider không chạy JS | Browser/Client Spider, guided journeys |
| Spider tạo vô hạn URL | Pagination/calendar/cursors | Limit/normalize parameters, exclude |
| Scan gây nhiều `429` | Request rate quá cao | Dừng/giảm, phối hợp owner |
| Passive report thiếu alerts | Queue chưa drained/rules bị disable | Wait/scan config/query diagnostics |
| HTML report không xuất hiện | Template/add-on/mount/permissions | Check report job output path |
| Exit 2 dù không FAIL | WARN theo packaged/AF policy | Đọc exit semantics và triage |
| Exit 3 trong packaged scan | Tool/run exception | Không gắn PASS; điều tra |
| Active scan gửi sai request | Sai approval/policy/URL scope | Dừng scan, audit, network deny |
| Report rỗng sau nâng image | Schema/add-ons/rules changed | Pin image, validate schema/profile |
| Alerts biến mất sau đổi role | Auth/coverage thay đổi | Không tự đóng findings |
| Report chứa token | Raw evidence chưa sanitize | Block publish, đánh giá revoke/rotate |
| Teardown không hoàn tất | Fixture reset lỗi | Owner xử lý môi trường trước run tiếp |

### Hướng điều tra theo tầng

1. **Authorization:** host và scan mode có được phép không?
2. **Environment:** target đúng build, seed fixture, health đủ?
3. **Authentication:** test identity thực sự logged in/authorized?
4. **Discovery:** sites/operations/roles được chạm?
5. **Scan execution:** jobs, queue, rules, timeouts đạt?
6. **Reporting:** files/schemas, secret handling đúng?
7. **Finding triage:** rule/response context và false positives?
8. **Policy:** chặn/review/cho tiếp tục dựa trên bằng chứng?

Tránh nhảy ngay sang “ZAP false negative” khi scanner **không hề đi tới endpoint**.

## 32. Case study: hai workflow cho Spring Boot + React

**Ứng dụng giả định:** `orders-platform` gồm Spring Boot backend, React SPA, REST API, cookie-based session, role `buyer` và `support`; business state `draft → submitted → approved`. Staging cô lập với buyer-A, buyer-B và 18 required operations.

### Workflow A — PR smoke/passive

**Mục tiêu:** phản hồi nhanh, không gửi active payloads.

1. Deploy image với digest đúng PR commit.
2. Seed synthetic tenant/order fixture.
3. Health + buyer-A session ALLOW control.
4. Context allowlist `/api/catalog`, `/api/orders` safe GET operations và SPA routes được phép.
5. Guided browser/API journeys hoặc OpenAPI subset chỉ có safe operations.
6. Passive Scan analysis, `passiveScan-wait`.
7. Coverage check trên critical operations phù hợp PR.
8. Export restricted report, sanitized summary.
9. Triage finding mới, check policy; không pass nếu auth/crawl incomplete.
10. Cleanup và lưu provenance.

### Workflow B — Scheduled approved active scan

**Mục tiêu:** bổ sung checks sâu hơn ở staging chuyên dụng.

1. Có **ticket active authorization**, thời gian, owner, allowed operation IDs.
2. Reset snapshot riêng và disable external integrations.
3. Seed fixtures nhiều roles/states.
4. Chạy discovery theo safe operations trước.
5. Xác nhận egress allowlist/rate budget.
6. Chạy active rules được duyệt, chỉ trên allowed paths/methods/fixture.
7. Theo dõi health, `429/503`, side effects và kill switch.
8. Chờ active completion + passive queue.
9. Xuất restricted reports, normalize và triage.
10. Đối chiếu baseline/waivers, update backlog.
11. Verify không còn side effects ngoài fixture.
12. Dọn/reset staging và xuất audit summary.

### Điều kiện chấp nhận cho cả hai

| Điều kiện | PR passive | Scheduled active |
|---|---|---|
| Scope/permission | Bắt buộc | Bắt buộc + active approval |
| Staging digest đúng | Bắt buộc | Bắt buộc |
| Test users/fixtures | Bắt buộc với authenticated routes | Bắt buộc |
| External mock/rollback | Bắt buộc nếu có mutation khả dĩ | **Bắt buộc nghiêm ngặt** |
| Passive queue drained | Bắt buộc | Bắt buộc |
| Critical operations coverage | Theo PR inventory | Theo full inventory |
| Report sanitizer | Bắt buộc | Bắt buộc |
| Network egress allowlist | Bắt buộc | Bắt buộc |
| Owner review | Theo findings | Theo findings/risk |
| Cleanup/rollback | Bắt buộc | Bắt buộc, kiểm side effect |
| Active payload generation | **Không** | Có, nhưng chỉ trong approval |

## 33. Bài thực hành: lập kế hoạch ZAP tự động có thể audit

### Nhiệm vụ 1 — Chốt phạm vi

Mô tả service, staging URL giả, actor, route inventory và policy không làm hại dữ liệu:

```yaml
exercise: DAST-ZAP-AUTOMATION-008
service: orders-platform
environment: isolated-staging
approved_origin: https://staging.example.test
permission:
  passive_discovery: REVIEW_REQUIRED
  active_scan: NOT_AUTHORIZED
required_roles: [anonymous, buyer-A, buyer-B]
required_operations:
  - "GET /api/catalog"
  - "GET /api/orders/{id}"
test_data: synthetic_only
external_integrations: mocked
artifact_ref: "approved-lab-build"
```

### Nhiệm vụ 2 — Thiết kế plan YAML

Từ mục 14, điều chỉnh Context include/exclude theo host/path được phê duyệt. **Không thêm activeScan**. Giải thích vì sao `passiveScan-wait` phải sau Spider/OpenAPI import.

### Nhiệm vụ 3 — Kiểm chứng plan trước khi chạy

- Pin ZAP image/add-ons và tạo folder report restricted.
- Dùng `-autocheck` để kiểm tra plan.
- Dùng egress allowlist và xác nhận host đúng.
- Kiểm tra credentials đến từ secret store và không đi vào git/logs.
- Chỉ chạy `-autorun` khi các điều kiện preflight đạt.

### Nhiệm vụ 4 — Xác minh auth và discovery

Tạo hai test identities với object fixtures. Với `GET /api/orders/{id}`:

- Buyer-A own object: expected ALLOW.
- Buyer-B own object: expected ALLOW.
- Buyer-B order of A: expected DENY.
- Cả hai session alive; nếu `401` toàn bộ, dừng và đánh dấu incomplete.

Ghi **route, role, expected/actual đã giảm dữ liệu**; không in session token.

### Nhiệm vụ 5 — Chờ, xuất và kiểm tra báo cáo

- Kiểm tra passive queue đã drained hay timeout.
- Ghi ZAP version, plan ref, route coverage.
- Tạo HTML/JSON report vào restricted directory.
- Chỉ xuất sanitized summary được phép sang CI.
- Nếu report không sinh hoặc JSON parser không hiểu schema, báo `REPORT_UNVERIFIED`.

### Nhiệm vụ 6 — Triage hai alerts giả định

**Alert A:** Cookie thiếu `HttpOnly` ở `/api/orders`. Xác minh đó là session cookie hay UI preference; không tự coi confirmed.

**Alert B:** Input từ `q` được phản chiếu lên search results. Kiểm tra HTML text context; nếu đã escape đúng, chỉ ghi false positive/expected reflection có bằng chứng.

### Nhiệm vụ 7 — Định nghĩa policy gate

| Test | Đầu vào | Expected |
|---|---|---|
| `ZAP-GATE-01` | Queue complete, auth healthy, coverage đạt, không vi phạm | `PASS_WITHIN_SCOPE` |
| `ZAP-GATE-02` | Container exit 3 | `SCAN_FAILED` |
| `ZAP-GATE-03` | 0 alerts nhưng all 401 | `SCAN_INCOMPLETE` |
| `ZAP-GATE-04` | Spider truy cập host ngoài allowlist | `SCOPE_VIOLATION` |
| `ZAP-GATE-05` | 2 required routes không kiểm được | `COVERAGE_GAP` |
| `ZAP-GATE-06` | Report sanitizer phát hiện token | `PUBLICATION_BLOCKED` |
| `ZAP-GATE-07` | Confirmed new high violation | `BLOCK_SECURITY` |
| `ZAP-GATE-08` | High alert chưa xác minh | `REVIEW_REQUIRED` |
| `ZAP-GATE-09` | Legacy medium có owner/SLA còn hạn | `TRACK_BACKLOG` |
| `ZAP-GATE-10` | Waiver hết hạn | `EXCEPTION_EXPIRED` |
| `ZAP-GATE-11` | Active job thiếu approval | `UNAUTHORIZED_SCOPE`, không chạy |
| `ZAP-GATE-12` | Report chỉ chứa public login | `SCAN_INCOMPLETE` |

### Nhiệm vụ 8 — Nộp hồ sơ

```yaml
exercise_id: ZAP-AUTOMATION-LAB-008
status: DESIGN_ONLY
source_commit: approved-lab-commit
deploy_digest: approved-lab-digest
zap_image_digest: NOT_PINNED
plan_review: NOT_DONE
scope_approval: NOT_GRANTED
run:
  executed: false
  job_health: NOT_VERIFIED
  auth_health: NOT_VERIFIED
  passive_queue: NOT_VERIFIED
  active: DISABLED
  critical_operation_coverage: NOT_VERIFIED
  report_generated: false
  report_sanitized: false
gate_decision: NOT_EVALUATED
owner: appsec-and-service-team
```

**`DESIGN_ONLY` không phải scan PASS.** Chỉ chuyển các trường dựa trên log/outputs từ môi trường được phép; không tự chế số findings hoặc claim đã kiểm thử.

## 34. Câu hỏi tự kiểm tra

1. **ZAP Baseline Scan có tự chạy active attack rules?** Không theo chế độ được tài liệu mô tả; nhưng spider vẫn tạo HTTP requests.
2. **Passive nghĩa là tuyệt đối không có side effect?** Không, vì bước discovery/import tạo traffic.
3. **ZAP Full Scan nên chạy trên production để chứng minh bảo mật toàn bộ?** Không; nó có active scan và cần môi trường/permission phù hợp.
4. **API Scan chỉ dùng OpenAPI nên luôn an toàn?** Không; có thể active và request operations mutating.
5. **Vì sao cần Context?** Giới hạn ứng dụng/URL và gắn cấu hình auth/session/users.
6. **Context regex có thay network firewall không?** Không; cần defense in depth.
7. **Khi import OpenAPI có server URL production, làm sao xử lý?** Review spec/targetUrl và chặn egress ngoài quyền.
8. **Một HTTP 200 có chứng minh session/authorization đúng không?** Không, cần actor/object/state và contract.
9. **Tại sao phải có ALLOW trước DENY?** Để chứng minh endpoint và account hoạt động thật.
10. **All 401 và 0 alerts là PASS?** Không; đó là dấu hiệu auth coverage failure.
11. **Traditional Spider có tìm hết route React lazy-loaded?** Không mặc định.
12. **GraphQL có một URL nghĩa là một operation?** Không; cần theo query/mutation/field.
13. **Khi nào dùng `passiveScan-wait`?** Sau các jobs tạo traffic để queue được xử lý.
14. **Đặt report trước passive wait có vấn đề gì?** Có thể thiếu alerts đang chờ.
15. **`-autocheck` có chứng minh app bảo mật?** Không; nó kiểm cấu hình plan.
16. **`-autorun` có nghĩa tự có active scan?** Không; active chỉ xảy ra nếu plan/job/profile cấu hình.
17. **`exitStatus` có thay confirmed-vulnerability triage không?** Không; nó ánh xạ alerts/conditions sang exit code.
18. **Exit 2 của packaged scan có nghĩa tool hỏng?** Thường nghĩa có WARN và không FAIL, khác exit 3.
19. **Có nên dùng `|| true` cho ZAP để giữ PR xanh?** Không, vì che scan errors.
20. **Một raw HTML report có thể đưa vào public PR artifact?** Không mặc định; có thể chứa token/PII.
21. **ZAP report chứa 0 alerts có chứng minh 100% coverage?** Không; cần operation/role/state inventory.
22. **Một missing header ở 100 URL có phải 100 vulnerabilities độc lập?** Không nhất thiết; có thể là một reverse-proxy root cause.
23. **Reflected input tự là XSS?** Không, cần xem HTML/JS/DOM context.
24. **ZAP phát hiện BOLA theo mọi business policy không?** Không; cần API tests có oracle.
25. **Quét staging đúng URL nhưng sai deployment digest có đáng tin cho release?** Không.
26. **Một active scan profile được chạy khi chưa có approval?** Không; phải ngăn từ preflight.
27. **Có thể hardcode secret trong plan YAML?** Không; dùng secure store và giới hạn quyền.
28. **Nếu queue timeout, có được xuất report?** Có thể giữ restricted diagnostics/partial report, nhưng không gọi full PASS.
29. **Report sanitizer bị lỗi thì làm gì?** Block publication, điều tra restricted.
30. **Lịch full scan không chạy có thể vẫn đánh dấu fresh?** Không; freshness phải dựa vào lần health PASS gần nhất.
31. **Khi nào có thể chốt Fixed Verified?** Sau root cause fix và regression trên đúng artifact/scope.
32. **ZAP có thay Semgrep/CodeQL không?** Không; DAST runtime và SAST source bổ sung nhau.
33. **Tại sao phải cleanup fixtures cả khi fail?** Ngăn side effects và làm lần quét sau đáng tin.
34. **Một pipeline DAST hiệu quả đo bằng gì?** Scan integrity, coverage, đúng scope, findings được xác minh, remediation và an toàn báo cáo.

## 35. Checklist trước khi đưa ZAP vào CI/CD

- [ ] Tài sản/host/route/method/scan mode được phê duyệt rõ.
- [ ] Phân biệt Baseline, Full, API Scan và AF; không tự bật active scan.
- [ ] Staging/lab cô lập và đúng artifact/deployment digest.
- [ ] Dữ liệu fixture giả, có quy trình reset/rollback.
- [ ] Payment/SMTP/SMS/webhook thực đã mock hoặc bị chặn.
- [ ] Có target allowlist, Context URLs và include/exclude regex được kiểm.
- [ ] Network egress deny host ngoài scope, kể cả redirects.
- [ ] Có test identities đủ roles/tenants và secret scope tối thiểu.
- [ ] Authentication/session verification hoạt động; không all-401.
- [ ] Có baseline ALLOW hợp lệ trước DENY/authZ tests.
- [ ] Có API/browser route inventory và coverage theo operation×role×state.
- [ ] Có Spider/AJAX/Client Spider/OpenAPI import phù hợp với kiến trúc.
- [ ] Crawler có giới hạn depth/duration/requests và tránh actions nguy hiểm.
- [ ] Passive Scan policy được cấu hình trước traffic.
- [ ] Passive queue được đợi/drained trước report.
- [ ] Active Scan chỉ chạy với approval, scan policy, budget, kill switch.
- [ ] ZAP image/add-on/report template versions được ghi/pin.
- [ ] AF plan được kiểm bằng `-autocheck` và thực thi chỉ khi preflight đạt.
- [ ] Report HTML/JSON được giữ trong restricted storage.
- [ ] Sanitized summary dùng allowlist fields, không raw request/response.
- [ ] Không upload cookies, bearer, session tokens, PII, screenshots nhạy cảm.
- [ ] Scan manifest chứa commit, digest, context, auth health và report status.
- [ ] CI phân biệt `PASS`, `REVIEW`, `BLOCK`, `SCAN_FAILED`, `SCAN_INCOMPLETE`.
- [ ] Không nuốt mọi nonzero exit và không dùng scan FAIL làm zero findings.
- [ ] Findings được triage true/false positive và dedupe theo root cause.
- [ ] Có owner/target date/waiver expiry cho backlog.
- [ ] Full scan scheduled có freshness monitoring và cảnh báo lỡ lịch.
- [ ] Lịch quét/runner có giới hạn tài nguyên và ứng cứu khi 429/503.
- [ ] Cleanup được thực thi kể cả khi scan fail/timeout, có verification.
- [ ] Có phép kiểm regression sau fix trên đúng artifact.
- [ ] SAST Semgrep/CodeQL và DAST ZAP bổ sung nhau theo source/runtime.
- [ ] Không công bố “ứng dụng không có lỗ hổng” chỉ vì job xanh.
- [ ] Chưa thực hiện Content QA học thuật STEP 6; tài liệu không là giấy phép kiểm thử hệ thống thật.

## 36. Tài liệu chính thức để tự đối chiếu phiên bản

Những trang sau là tài liệu ZAP để đối chiếu **cú pháp và hành vi phiên bản cài đặt**, không phải yêu cầu sử dụng một image/add-on luôn cập nhật tự động:

- **ZAP Automation Framework:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/
- **Automation Framework Environment:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/
- **Automation Framework Spider job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/
- **Passive Scan configuration/wait:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanconf/ và https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/
- **OpenAPI AF import:** https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/
- **Active Scan job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/
- **Report job:** https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/
- **Exit Status job:** https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/
- **Baseline/Full/API packaged scripts:** https://www.zaproxy.org/docs/docker/baseline-scan/ , https://www.zaproxy.org/docs/docker/full-scan/ và https://www.zaproxy.org/docs/docker/api-scan/

Kiểm tra **ZAP version, CLI options, add-on availability, URL handling và report schema** trước khi copy bất kỳ ví dụ nào vào pipeline thật. Khi có mâu thuẫn với bản cài đặt, dùng `-autocheck`, help/version và kiểm chứng trên lab được phép, không tự sửa rules để job xanh.

**Kết luận:** Tự động hóa ZAP hiệu quả không phải “viết một lệnh scan”; đó là một **chuỗi có chứng cứ và giới hạn tác động**: phê duyệt phạm vi, chuẩn bị staging/fixture, xác minh auth, khám phá đúng ứng dụng, chạy passive scan và chờ queue, chỉ thêm active scan khi có quyền, tạo báo cáo restricted, chuẩn hóa/triage findings, áp security/coverage/publication gates và cleanup. **Semgrep/CodeQL** giúp tìm nguyên nhân trong source; **ZAP và API/browser tests** giúp xác minh hành vi runtime. Khi CI/CD giữ đúng **scan health, route/role/state coverage, provenance, phân biệt cảnh báo sai và an toàn dữ liệu**, kết quả DAST mới có ý nghĩa để ra quyết định giao hàng và giảm nợ bảo mật.
