# Cập nhật công cụ, bộ quy tắc và trình duyệt theo quy trình kiểm chứng

Một pipeline SAST/DAST có thể chạy ổn định nhiều tháng rồi đột nhiên báo thêm 200 cảnh báo, không tìm thấy Java source, hoặc ZAP không mở được trình duyệt để khám phá React routes. Không phải mọi biến động đều do code ứng dụng thay đổi. **Phiên bản công cụ, rule/query pack, browser, driver, add-on, hệ điều hành, JDK và cấu hình CI** đều có thể thay đổi **điều mà công cụ nhìn thấy** và **điều mà công cụ quyết định báo**.

Ví dụ, nhóm chạy CodeQL trên commit X và nhận 12 findings. Sau khi cập nhật query packs, cũng commit X có thể cho ra 18 findings. Sáu findings mới có thể là lỗi cũ vừa được detector nhận diện, chứ không phải hồi quy do một pull request. Ngược lại, khi cập nhật browser nhưng AJAX Spider chỉ nhìn thấy trang login, report 0 alerts là **mất khả năng đo**, không phải ứng dụng được bảo vệ tốt hơn.

Bài **“Cập nhật công cụ, bộ quy tắc và trình duyệt theo quy trình kiểm chứng”** thuộc chương **Tối ưu vận hành** trong module **DEVSECOPS_SAST_DAST**. Mục tiêu là giúp đội phân biệt **SAST** với **DAST**, đọc và xác minh lỗ hổng trên mã nguồn/ứng dụng chạy, xử lý cảnh báo sai và đưa **Semgrep, CodeQL, OWASP ZAP** vào **CI/CD** mà vẫn kiểm soát được thay đổi phiên bản. Các ví dụ về Burp Suite, SonarQube và Playwright được dùng ở mức bổ trợ cho hệ sinh thái kiểm thử; không thay thế phạm vi ba công cụ chính.

**Sau bài này, bạn có thể:**

1. Lập **danh mục phiên bản** của scanner, rules, query packs, browser, add-ons và toolchain.
2. Giải thích khác nhau giữa **cập nhật detector** và **cập nhật source/application**.
3. Dùng **pin/lock/digest/provenance** để tái hiện lần quét trước và sau nâng cấp.
4. Thiết kế **candidate upgrade**, test trên baseline cố định, canary và rollback rõ ràng.
5. Phân biệt **new-by-code, new-by-rule, new-by-coverage, false positive, scan incomplete**.
6. Kiểm chứng Semgrep target selection/rules, CodeQL extraction/queries và ZAP crawling/auth/passive rules trước khi cho lên production pipeline.
7. Đánh giá ảnh hưởng thay đổi browser/driver tới DOM XSS, SPA discovery, authenticated scanning và log/traces.
8. Định nghĩa positive/negative/failure controls cho phép đo **đúng, đủ và an toàn**.
9. Đặt quality gate cho hiệu năng, target coverage, parser health, findings và tính bảo mật của báo cáo.
10. Tổ chức phê duyệt, staged rollout, rollback, exception, lịch cập nhật và incident response nếu detector bị lỗi.

> **Giới hạn:** Mọi ví dụ chạy trong repository hoặc **staging/lab được cấp phép**, với tài khoản/dữ liệu giả. Không đưa active DAST vào production chỉ để thử phiên bản scanner mới. Không tự tải add-on/query pack từ nguồn lạ, không tăng request rate để vượt WAF/429. Các lệnh và tên tập tin trong bài là mẫu học tập; cần dùng phiên bản/đường dẫn đã phê duyệt và đối chiếu `--help`/release notes trước khi đưa vào pipeline thực.

## 1. Vì sao cập nhật công cụ bảo mật cũng là một thay đổi bảo mật?

Một công cụ được cập nhật có thể:

- **Phát hiện nhiều hơn:** bổ sung source/sink model, CWE rule hoặc browser DOM coverage.
- **Phát hiện ít hơn:** rule bị tắt, path exclusions thay đổi, parser lỗi hoặc mất auth.
- **Đổi kết luận:** severity, confidence, rule ID hoặc threshold khác nhau.
- **Đổi evidence:** SARIF/JSON schema, codeflow trace, HTTP response normalization khác.
- **Đổi side effects:** crawler click thêm UI controls, active scan gửi thêm request hoặc truy cập một route mới.
- **Đổi môi trường:** container image hoặc browser cần library mới, JDK build behavior thay đổi.
- **Đổi độ ổn định:** timeout, memory, CPU, concurrency và cache invalidation.
- **Đổi supply-chain exposure:** image/add-on có dependency mới và artifact provenance khác.

Vì vậy, việc nâng cấp không chỉ là **“cài đặt bản mới”**. Đó là thay đổi **hành vi của hệ thống kiểm soát**, cần một bằng chứng trước–sau như khi nâng thư viện authentication hay đổi firewall policy.

### Tình huống minh họa

```text
Commit ứng dụng A:
  Semgrep CLI cũ + rules cũ → 15 alerts
  Semgrep CLI mới + rules cũ → 14 alerts
  Semgrep CLI mới + rules mới → 21 alerts

Không thể suy:
  21 - 15 = 6 lỗ hổng do developer vừa tạo

Cần điều tra:
  Có rule mới?
  Có rule ID/severity đổi?
  Target/parsing coverage có thay?
  Có duplicate/false positive mới?
  Có lỗi cũ nay mới được phát hiện?
```

**Giữ commit ứng dụng cố định** mới có cơ sở tách tác động của scanner/rules khỏi thay đổi code.

## 2. Sáu lớp phiên bản cần quản lý cùng nhau

```mermaid
flowchart TD
    A["Source commit + deploy artifact"] --> B["Build / extractor / compiler"]
    B --> C["SAST scanners: Semgrep / CodeQL"]
    D["Rule/Query packs + policy profiles"] --> C
    A --> E["Staging + API/browser surface"]
    F["ZAP core + add-ons + browser/driver"] --> E
    E --> G["DAST scan + HTTP/DOM evidence"]
    C --> H["Results + schema + normalizer"]
    G --> H
    H --> I["Coverage / findings / publication gates"]
    I --> J["Release decision + audit + rollback"]
```

| Lớp | Ví dụ | Những gì có thể thay đổi |
|---|---|---|
| **Source/artifact** | Commit SHA, image digest, feature flags | Call paths và runtime behavior |
| **Tool binary** | Semgrep CLI, CodeQL CLI, ZAP core | Parsers, engine, performance, output semantics |
| **Detectors** | Semgrep rules, CodeQL query packs, ZAP scan rules/add-ons | Findings, severity/confidence, taint model |
| **Execution dependencies** | JDK, Gradle, Maven, Node, Python runtime, OS libraries | Compilation, extraction, imports và tool startup |
| **Browser stack** | Chromium/Firefox/WebKit, Playwright, Selenium, WebDriver | DOM/navigation, headless rendering, cookie policy |
| **Integration** | CI action, wrapper script, report parser, baseline, gate | File discovery, results mapping, threshold, status |

**Quản lý cả sáu.** Chỉ pin `semgrep --version` nhưng để ruleset từ registry cập nhật ngầm vẫn chưa tái hiện được phép quét. Chỉ pin ZAP core nhưng để add-ons thay đổi cũng chưa giữ cố định behavior của DAST.

## 3. “Pin” không đồng nghĩa “không bao giờ cập nhật”

Ba trạng thái cần phân biệt:

- **Baseline được pin:** hệ thống đang chạy được xác định bằng version/digest/lockfile và có evidence.
- **Candidate đã xác định:** một bản nâng cấp cụ thể được đưa vào kiểm thử song song.
- **Approved release:** candidate vượt tiêu chí, được review và triển khai theo kế hoạch.

Một pin phục vụ **reproducibility**. Một chính sách cập nhật phục vụ **security maintenance**. Cả hai phải cùng tồn tại.

### Kiểm soát phiên bản theo mức độ tin cậy

| Cách khai báo | Ví dụ | Hạn chế |
|---|---|---|
| Floating tag | `stable`, `latest` | Có thể đổi sau khi job chạy lại |
| Major/minor range | `^1.2.0`, `v2` | Có thể nhận patch/minor ngoài ý muốn |
| Exact version | `1.2.3` (giả lập) | Tốt hơn, nhưng binary có thể được đóng gói lại |
| Immutable digest | `image@sha256:<digest>` | Khóa image content; cần quy trình đổi digest |
| Lockfile | `package-lock.json`, `codeql-pack.lock.yml` | Khóa phụ thuộc có thể resolve; cần review file diff |
| Source commit | Git SHA của custom rules | Xác định nội dung rules/version |
| Signature/attestation | Artifact provenance, digest/signature | Bổ sung tin cậy nguồn; không tự chứng minh detector đúng |

**Khi sử dụng placeholder `<digest>` trong bài, không thay bằng chuỗi tùy ý**. Pipeline phải lấy digest thực đã được duyệt từ registry/metadata tin cậy và xác minh nó trong job.

### Quy tắc đơn giản

> “Đúng scanner” = đúng binary **và** đúng detector set **và** đúng target configuration **và** đúng build/browser/runtime **và** đúng source snapshot.

Một biến bị thả nổi có thể làm kết quả hôm nay khác kết quả ngày mai ngay cả khi code không đổi.

## 4. Viết manifest phiên bản: hồ sơ làm chuẩn cho so sánh

Manifest nên có **cả current và candidate** cùng phạm vi kiểm chứng.

```yaml
# Schema nội bộ minh họa, KHÔNG là file cấu hình trực tiếp của tool.
change_id: SEC-TOOLCHAIN-UPGRADE-008
service: orders-platform
approval_state: CANDIDATE
owner: appsec-platform
application:
  source_commit: approved-fixed-commit
  deploy_digest: approved-staging-digest
  config_profile: staging-synthetic
baseline:
  semgrep:
    cli_version: approved-old-version
    cli_artifact_digest: old-digest
    rules_ref: approved-rules-commit
  codeql:
    cli_version: approved-old-version
    bundle_ref: approved-old-bundle
    query_pack_lock_ref: old-lock-commit
  zap:
    image_digest: approved-old-image
    core_version: recorded-old-version
    addon_inventory_ref: old-addons-list
  browser:
    playwright_package_ref: old-package-lock
    chromium_revision: recorded-old-revision
    os_image_digest: approved-old-runner
candidate:
  semgrep_cli_version: approved-new-version
  semgrep_rules_ref: candidate-rules-commit
  codeql_cli_version: approved-new-version
  codeql_pack_lock_ref: candidate-lock-commit
  zap_image_digest: candidate-image-digest
  zap_addon_inventory_ref: candidate-addons-list
  playwright_package_ref: candidate-package-lock
  browser_revision: recorded-candidate-revision
tests:
  static_positive_negative: NOT_RUN
  sast_extraction_coverage: NOT_VERIFIED
  dast_auth_coverage: NOT_VERIFIED
  browser_journeys: NOT_RUN
  report_schema: NOT_VERIFIED
rollout: NOT_AUTHORIZED
rollback_ref: baseline-approved-manifest
```

**Đây là dữ liệu giả.** Không điền `APPROVED` chỉ vì các lệnh cài đặt thành công. Manifest phải phản ánh **phiên bản thực đã quan sát** và kết quả kiểm chứng có log, không chỉ version mong muốn.

### Những trường cần có trong hồ sơ cuối

- Người mở thay đổi, reviewer, người phê duyệt và thời điểm.
- Why upgrade: bug/security advisory, rule coverage, browser compatibility, support lifecycle.
- Baseline tool versions và candidate versions; nguồn tải/digests.
- Same-source/same-fixture evaluation evidence.
- Delta findings, coverage, scan errors, performance, privacy.
- Kế hoạch canary, rollback, time window và alerting.
- Quyết định: `APPROVED` / `REJECTED` / `NEEDS_INVESTIGATION`.
- Sau rollout: observed production CI outcomes và ngày review tiếp.

## 5. Thứ tự nâng cấp: không đổi cả thế giới một lần

Khi đồng thời nâng Semgrep, CodeQL, ZAP và browser, số giả thuyết giải thích thay đổi trở nên quá lớn.

### Chiến lược đề xuất: từng trục, rồi kiểm thử tích hợp

1. **Khóa baseline**: source commit, app artifact, fixtures, configs, tools/rules/browser hiện hành.
2. **Candidate A – Semgrep CLI:** giữ rules và source, so parsing/targets/findings.
3. **Candidate B – Semgrep rules:** giữ CLI candidate, xem rule delta và FP/FN.
4. **Candidate C – CodeQL CLI/extractors:** giữ query suites, so DB extraction.
5. **Candidate D – CodeQL query packs:** giữ CLI+DB phù hợp, so query results.
6. **Candidate E – ZAP core/add-ons:** giữ app/plan/auth fixtures, so discovery/alerts.
7. **Candidate F – Browser/driver:** giữ ZAP config, so DOM/routes/session, launch health.
8. **Integration:** dùng full candidate stack sau khi từng trục đạt.
9. **Canary:** chạy trên vài service/runner có đại diện.
10. **Rollout:** nâng dần, quan sát, rollback khi vi phạm invariant.

Đây là thứ tự **thiết kế thí nghiệm**, không phải thứ tự bắt buộc cho mọi thay đổi. Nếu một security advisory yêu cầu nâng **CLI và dependency cùng lúc**, ghi rõ sự phụ thuộc đó, test cả bộ và ưu tiên vá theo quy trình khẩn.

### Ma trận so sánh có thể mở rộng

| Lần | App source | Semgrep CLI | Rules | CodeQL CLI | Query pack | Browser | Mục tiêu |
|---|---|---|---|---|---|---|---|
| `B0` | X | S0 | R0 | Q0 | P0 | W0 | Baseline |
| `S1` | X | S1 | R0 | Q0 | P0 | W0 | CLI delta |
| `R1` | X | S1 | R1 | Q0 | P0 | W0 | Rule delta |
| `Q1` | X | S1 | R1 | Q1 | P0 | W0 | Extractor/CLI delta |
| `P1` | X | S1 | R1 | Q1 | P1 | W0 | Query delta |
| `W1` | X | S1 | R1 | Q1 | P1 | W1 | Browser delta |

Thực tế **ZAP core/add-ons** cũng cần tách thành các cột riêng, và khi nâng backend framework có thể cần nhiều phép kiểm hơn. Nhãn S0/R0/Q0/P0/W0 là mã phân loại **giả định**, không phải version thực.

## 6. Cập nhật Semgrep CLI: kiểm target trước khi đếm finding

Semgrep dùng **source file selection + parsing + rule matching/taint analysis**, nên cập nhật CLI có thể đổi cách parser nhận diện syntax, file size limits, reporting hoặc skip behavior. Nếu quét ít file hơn sau nâng cấp, số alerts giảm chưa chắc là cải thiện.

### Preflight kiểm phiên bản

```bash
# Trong một môi trường đã cài Semgrep từ nguồn được duyệt.
semgrep --version
semgrep scan --help

# Dùng một ruleset local đã được review và pin bằng Git commit.
semgrep scan --config rules/security \
  --json --output restricted-semgrep.json \
  services/orders/src/main web/src
```

Đường dẫn `rules/security`, `services/orders/src/main` và `web/src` là cây ví dụ, không giả định có trong workspace thật. Chỉ chạy trong repository được phép.

### Tiêu chí so baseline vs candidate

| Dữ liệu | Phải so |
|---|---|
| Source roots | Working directory và target arguments |
| File discovery | Required modules/files được chọn |
| Skipped reasons | Ignore, binary, too-large, unknown language |
| Parse/extraction errors | Syntax và failed files |
| Rules loaded | IDs, severities và profile |
| Findings | Canonical IDs, root cause và evidence |
| Performance | Wall-clock, CPU/RAM, timeout |
| JSON/SARIF output | Schema, fields và fingerprints |
| Exit codes | Job policy và wrapper semantics |

**Không so duy nhất `results.length`.** Một parser hiểu thêm TypeScript syntax có thể phát hiện nhiều alerts mới, nhưng cũng có thể tạo false positives cần kiểm.

## 7. Cập nhật rule Semgrep: chọn nguồn và kiểm thay đổi theo detector

Bộ quy tắc Semgrep có thể nằm ở:

- File YAML local trong repository, được version bằng commit.
- Bộ rules do tổ chức phân phối qua một Git repo/registry/private package.
- Cấu hình registry/policy do nền tảng quản trị, có thể thay đổi **ngoài commit ứng dụng**.
- Config tham chiếu tới public ruleset như `p/…`, dễ dùng nhưng **không mặc định đóng băng nội dung mãi mãi**.

### Khuyến nghị reproducibility

Nếu mục tiêu là đánh giá ứng dụng commit X theo detector R0 hôm nay và tháng sau, phải có **bản rules/manifest xác định nội dung** hoặc một cơ chế ghi snapshot/version có thể tái hiện. Khi dùng managed registry, ghi policy/config revision và tài liệu cách tái tạo đúng trạng thái; đừng suy `--config p/…` là rule lockfile.

### Một quy trình thay rule

1. Diff IDs, patterns, language filters, `paths.include/exclude`, taint sources/sinks/sanitizers.
2. Phân loại: thêm rule, xóa rule, sửa rule, đổi severity, đổi scope.
3. Test **positive fixture** cho lỗ hổng mong muốn.
4. Test **negative fixture** cho code dùng API an toàn.
5. Test **scope fixture** cho required code path và generated code.
6. Đo timeouts/parse errors và findings trên baseline source X.
7. Reviewer kiểm các false positives mới, nhất là custom wrappers.
8. Gắn provenance rule revision trong mỗi báo cáo.
9. Canary rollout và có cơ chế rollback ruleset.
10. Chỉ sau đó đổi required checks hoặc threshold.

### Ví dụ positive/negative fixture SQLi

```java
// POSITIVE: LAB ONLY - source cố ý sai.
String sql = "SELECT id FROM orders WHERE name='" + userInput + "'";
jdbcTemplate.queryForList(sql);

// NEGATIVE: giá trị được bind trong prepared query.
jdbcTemplate.queryForList(
    "SELECT id FROM orders WHERE name = ?",
    userInput
);
```

Đây là **fragment minh họa**, không phải file Java có thể compile nguyên xi. Mỗi fixture phải được đặt trong test harness, với matcher đã duyệt. Nếu positive case không match sau nâng rule, đó là **detector regression** hoặc test harness/scope lỗi cần điều tra; không tự gọi “code an toàn”.

## 8. CodeQL CLI, extractor và query pack là ba phần cần hiểu

**CodeQL database** tạo mô hình từ source/build. Sau đó query pack chạy trên mô hình đó. Việc cập nhật **CLI/extractor** và việc nâng **query pack** có thể tạo khác biệt độc lập.

### Cách tách nguyên nhân

- **CLI/extractor thay, pack giữ:** kiểm parser/build support, database coverage, compiler tooling.
- **Pack thay, database giữ (khi tương thích):** kiểm rule/query/dataflow modeling delta.
- **Cả hai thay:** phải có test riêng từng thành phần nếu hỗ trợ, hoặc ghi rõ chỉ có kết luận theo toàn bộ bundle.
- **Source/build thay:** không được gán toàn bộ findings delta cho query pack.
- **Report converter thay:** cùng result có thể xuất SARIF khác metadata/fingerprints.

### Preflight CodeQL

```bash
codeql version
codeql resolve languages
codeql resolve qlpacks

# Dưới thư mục query pack của lab đã được phép:
# codeql pack ci <pack-directory>
# codeql database create ... (trên fixed source)
# codeql database analyze ... (cùng suite/profile)
```

Các dấu `...` là **placeholder không thể chạy nguyên xi**. Lệnh CodeQL thực được xác định theo version/toolchain được pin; không tự đoán language, pack path hoặc build command của dự án.

## 9. Khóa dependency của CodeQL query packs

Khi tự quản lý **CodeQL query pack**, tệp `qlpack.yml`/`codeql-pack.lock.yml` kiểm soát dependencies. Tài liệu GitHub nêu rằng `codeql pack install` có thể sinh/cập nhật lockfile; `codeql pack ci` được thiết kế cho CI, dùng phiên bản đã khóa và fail nếu lockfile thiếu/không tương thích. Vì vậy, **không dùng `pack upgrade` ngầm trong mỗi PR security job**.

### Minh họa metadata pack

```yaml
# qlpack.yml - ví dụ schema rút gọn; chỉ mô phỏng pack nội bộ.
name: example-security/java-queries
version: 0.4.0
dependencies:
  codeql/java-all: "^1.0.0"
```

Các số phiên bản chỉ để minh họa syntax; không cam kết compatibility với bản CodeQL nào. Lệnh làm việc trong một repository pack riêng:

```bash
# Sau khi đổi dependency constraints có review:
codeql pack install

# Trong CI, xác nhận đúng lockfile:
codeql pack ci

# Chỉ trong PR nâng dependency chủ đích:
# codeql pack upgrade
```

**Không ghi nhận `codeql pack ci` là đã phân tích app.** Nó kiểm môi trường dependency của pack, sau đó mới có `database create/analyze`, scan health và kết quả SARIF.

### Ghi những delta cần chú ý

- Query IDs mới/không còn và severity/precision thay đổi.
- Source/sink/sanitizer models thay, đặc biệt với Spring, ORM hoặc internal wrappers.
- Dataflow paths mới có thể tạo false positives hoặc tìm lỗi cũ.
- Query timeout/CPU/RAM thay đổi.
- Database extractor thiếu module sau thay toolchain.
- SARIF `ruleId`/`codeFlows`/fingerprints khác.
- Kết quả fixed không còn xuất hiện **vì query đã bị xóa** chứ không phải vì code sửa.

## 10. Nâng ZAP core, image và add-ons: một tag không đủ

ZAP có các image thường gọi là **stable, weekly, nightly**. Tài liệu chính thức mô tả stable được cập nhật theo full release và còn **được build lại định kỳ** với base image/add-ons mới, ngay cả khi core không đổi. Weekly/nightly có nhịp thay đổi nhanh hơn. Do đó, **tag `stable` không đồng nghĩa image bytes/add-on inventory bất biến**.

### Một mô hình quản trị

| Thành phần | Cần ghi |
|---|---|
| ZAP core | Version chính xác |
| Container | Registry, image digest, base OS |
| Add-ons | ID, version, source và danh sách enabled |
| AF plan | Git commit/hash của YAML |
| Context | Origins, include/exclude paths, auth settings |
| Scan modes | Passive vs active, rules/policies |
| Report template | Template/add-on version và output schema |
| Runner/network | Proxy, CA trust, egress scope |
| Browser/driver | Engine/revision và OS dependencies |
| Auth fixture | Test account/identity loại, không ghi secret |

### Nguy cơ với `-addonupdate` trong job bình thường

ZAP Automation Framework documentation hiện nêu có thể dùng command-line option `-addonupdate` và cho biết job `addOns` trong AF đã không còn là cách cập nhật hữu hiệu. Nhưng chạy `-addonupdate` ngay trước mỗi lần scan **làm detector set biến động** và phá reproducibility nếu không có bước test/review.

**Chính sách hợp lý:**

1. Trong pipeline thường ngày, dùng **image/add-on inventory đã duyệt**.
2. Trong **upgrade pipeline riêng**, cố ý lấy bản mới qua nguồn tin cậy.
3. Kiểm manifest/add-on changes, chạy trên staging cô lập.
4. Lưu digest/tập addons của candidate sau validation.
5. Canary và promote image đã được duyệt; không tự cập nhật ngầm khi quét.

### DAST safety khác SAST

Rule mới có thể tạo thêm HTTP requests, đi tới input mới hoặc dùng active checks khác. Vì vậy, **ZAP upgrade test cần thêm yêu cầu “không vượt scope, không gây side effects ngoài fixture, không tăng tải quá budget”**. Đó là điều kiện phải đạt **trước** khi thảo luận false positives.

## 11. Trình duyệt, driver và engine: vì sao DAST discovery có thể đổi

Trong DAST với ứng dụng **SPA/React**, browser-driven scanning cần browser thực thi JavaScript, điều hướng, xử lý cookies và xác thực. Một browser mới có thể:

- Hỗ trợ cú pháp JS khác và thay hydration behavior.
- Thay SameSite/cookie defaults, redirect hoặc mixed-content handling.
- Phản hồi khác với SPA CSP/CORS/permissions.
- Đổi DOM APIs, headless implementation hoặc timing.
- Yêu cầu WebDriver/Playwright/browser binaries tương thích.
- Đổi cách xử lý storage, sessions và service workers.
- Gây lỗi browser launch vì thiếu OS libraries/sandbox.
- Đổi screenshot/trace behavior và thông tin nhạy cảm xuất hiện.

**Không dùng “Chrome/Chromium đã được cài” để khẳng định automation chạy đúng.** Phải biết **browser engine/build revision, driver/protocol, test package version và OS dependencies**.

### Playwright là ví dụ dễ hiểu

Tài liệu Playwright cho biết **mỗi phiên bản package cần browser binaries tương ứng**. Khi nâng `@playwright/test`, có thể cần chạy lại `npx playwright install`. Trong container, package và Docker image versions nên khớp.

```bash
# Trong repository kiểm thử được phép, npm lockfile đã review:
npm ci

# Cài browser mà package được pin yêu cầu (runner Linux nếu phù hợp):
npx playwright install --with-deps chromium

# Kiểm phiên bản của package CLI đang dùng:
npx playwright --version

# Chạy suite test trên lab/staging có permission:
npx playwright test
```

Không đưa `npm install -D @playwright/test@latest` vào job PR thường ngày. **Upgrade version là thay đổi chủ động** trong PR riêng, sau đó update lockfile, browser binaries, image và kiểm thử.

### Với Selenium/WebDriver, Chrome for Testing, ZAP browser add-ons

Không tự gán một số version WebDriver cho mọi Chrome release. Hãy dùng **compatibility guidance của provider/driver manager đã được duyệt**, pin/ghi resolved versions và kiểm tra handshake/launch thật. **ZAP AJAX/Client Spider** có thể dùng các add-ons/browser-driver phù hợp phiên bản; kiểm tra add-on availability thay vì kết luận từ tên menu.

## 12. Kiểm chứng browser update: smoke trước, bảo mật sau

Một browser version mới chỉ có ích khi nó thực sự **đi đến đúng UI state**.

### 12 phép kiểm tối thiểu

1. Launch headless thành công với sandbox/OS dependencies đúng.
2. Truy cập đúng HTTPS staging origin được phép.
3. Load SPA assets và không có fatal JS errors.
4. Authentication của test identity hoạt động.
5. Session cookie/token được giữ qua route navigation.
6. Buyer-A thấy được own order; buyer-B thấy được own object.
7. Browser không bị chuyển tới login khi đang kiểm protected route.
8. Lazy loaded components/routes được mount.
9. Modal/error toast cần kiểm xuất hiện qua đúng workflow.
10. Response và DOM không lộ token vào screenshot/trace.
11. Synthetic marker trong text-only field không tạo raw DOM element.
12. Không có request ngoài allowlist, side effects hoặc rate budget.

### Ma trận trình duyệt

| Browser profile | Kiểm chính | Rủi ro |
|---|---|---|
| Chromium headless | CI speed, SPA smoke | Headless/launcher behavior đổi |
| Chrome branded | Tương đồng browser user nếu chính sách cho phép | Version/channel drift |
| Firefox | Khác engine/cookie/DOM handling | Biến động selector/timing |
| WebKit | Kiểm tương thích engine khác | OS platform dependencies |
| ZAP browser automation | Auth/spider/crawl integration | Add-on + driver + browser compatibility |

Không cần chạy tất cả browsers trong mọi PR nếu thời gian không cho phép; nhưng security-critical behavior cần ít nhất một **browser profile có evidence**, và một lịch **cross-browser regression** theo rủi ro sản phẩm.

## 13. Nâng trình duyệt có thể tạo false negatives nguy hiểm

Ví dụ sau là **tình huống giả định**:

```text
Trước nâng:
  Browser mở /orders → user buyer-A logged in
  AJAX spider tới /orders/:id, /account, /search
  21 required routes; 20 reached; 7 passive alerts

Sau nâng:
  Browser mở /orders → bị redirect về /login
  AJAX spider thấy 2 routes
  0 passive alerts

Kết luận KHÔNG ĐÚNG:
  "Browser mới giúp hệ thống an toàn hơn."

Kết luận đúng:
  AUTH_FAILURE + DISCOVERY_GAP → SCAN_INCOMPLETE
```

Một release không được promote chỉ dựa vào alert count giảm. **Đo route/role/state coverage, session-health control và DOM evidence** trước khi so findings.

### Khi nào vẫn có thể có finding tốt?

Ngay cả một scan không đầy đủ có thể phát hiện missing security header thật trên trang public. Có thể giữ finding đó để triage, nhưng **không được cấp chứng nhận full DAST coverage** cho toàn app.

## 14. Toolchain Java/Kotlin và JavaScript cũng là phần của phép đo

Cập nhật JDK, Gradle, Maven, Node hoặc TypeScript compiler có thể tác động tới:

- CodeQL Java/Kotlin extraction/build observation.
- Annotation processor/generated Java source.
- Semgrep parser/match behavior với syntax mới.
- Frontend bundle/hydration và browser route.
- API contracts, serializer defaults và runtime security settings.
- Test runner/timing, TLS trust store và network.
- Container base image và system libraries.

### Một ví dụ CodeQL trên Spring

Nếu Gradle task được cache và không compile module `shared/security` khi CodeQL tạo database, một query có thể không thấy flow qua shared authorization helper. **Build successful** không tự chứng minh extractor coverage.

### Một ví dụ React

Khi TypeScript/React nâng version, DOM rendered output hoặc `dangerouslySetInnerHTML` path có thể đổi. Một browser canary phải kiểm cả **source code → deployed artifact → DOM behavior**, không chỉ chạy linter.

### Inventory phải có chủ sở hữu

- Backend owner: JDK/Gradle/Maven và generated source.
- Frontend owner: Node/package lock/browser package.
- AppSec: Semgrep/CodeQL/ZAP rules và scan profiles.
- Platform: runner OS images, CA trust, proxies/egress.
- QA: test fixtures, auth journeys và regression baselines.

## 15. Baseline có ý nghĩa: source cố định, input cố định, policy cố định

Một comparison có giá trị khi **lý do thay đổi được cô lập**. Hãy đóng băng:

| Đối tượng | Cách giữ |
|---|---|
| Application code | Git commit SHA bất biến |
| Runtime artifact | Container digest, config/feature flags |
| Test data | Seed/reset fixture version và IDs synthetic |
| User identities | Roles/tenants/test secrets scope và expiry |
| Scope | Approved URL/path/method inventory |
| Scanner settings | Config/scan policy/timeout/limits |
| Rules/query packs | Version/commit/lockfile |
| Browser | Browser/driver/package/OS revision |
| Reports | Raw restricted + sanitized schema |
| Time budget | CPU/RAM/rate/scan timeout trong điều kiện tương đương |

### Biến động môi trường không thể đóng băng hoàn toàn

Ngay cả khi khóa tất cả, timing, network latency, autoscaler hoặc background load có thể thay đổi. Vì vậy cần **tolerances và repeated controls** cho hiệu năng; không tự quy mọi thay đổi timing thành lỗ hổng mới.

### Evidence baseline tối thiểu

- Lệnh/plan đã chạy, exit status, tool versions thực.
- Source/target coverage và lỗi parser/extractor.
- DAST role/session/route coverage, count of valid responses.
- Danh sách canonical findings và source locations/route templates.
- Tỷ lệ FP/needs verification từ triage mẫu.
- Wall-clock, CPU/RAM, request count, error rate.
- Raw evidence ở nơi restricted và sanitized summary.

**Khi baseline chưa khỏe, không thể dùng nó làm “chuẩn vàng” cho candidate.** Trước hết sửa baseline hoặc ghi giới hạn rõ.

## 16. Xây bộ test kiểm chứng nâng cấp trước khi cần dùng đến nó

Test upgrade không nên được viết **sau khi** scanner mới đã làm hỏng pipeline. Một bộ kiểm chứng tốt chứa cả trường hợp phát hiện được và trường hợp **không được phép** báo sai.

### Ba nhóm fixture

| Nhóm | Định nghĩa | Nếu không đạt |
|---|---|---|
| **Positive controls** | Một vi phạm được tạo có chủ đích trong lab phải được detector tương ứng nhận diện | Có thể là rule/model/coverage regression |
| **Negative controls** | Cách dùng API an toàn có bối cảnh tương đương không được tạo confirmed finding sai | Cần triage false positive và precision regression |
| **Failure controls** | Khi scanner không thấy source/route, timeout hoặc auth sai, gate phải báo fail/incomplete | Nguy cơ “0 alerts” giả |

### Những fixture nên có cho SAST

- Java SQL string concatenation nhận user input, so với prepared statement.
- Java XML parser hoặc deserialization mode không an toàn, so với cấu hình hardened.
- TSX raw `innerHTML`/`dangerouslySetInnerHTML` từ input ngoài tin cậy, so với `textContent` hoặc escaped React text.
- Sensitive value được đưa vào logger, so với log metadata không chứa credential.
- Internal security wrapper/source–sink model cần CodeQL/Semgrep rule biết.
- Path/ignore fixture bắt buộc phải được scan và một generated code fixture phải được phân loại rõ.
- Build fixture thiếu module `shared/security` để gate nhận ra coverage gap.

### Những fixture nên có cho DAST/browser

- Public route có security headers đúng và một response fixture thiếu header cần được báo.
- Session-authenticated route với user A/B có expected ALLOW/DENY.
- SPA route được lazy-load; crawler/browser phải đi tới.
- Error toast có plain-text marker; browser không tạo element HTML ngoài contract.
- API contract có GET safe operation và test API operation cần workflow state.
- Failure: session expired → `AUTH_FAILURE`, không là “không có BOLA”.
- Failure: browser cannot launch → `SCAN_FAILED`, không là zero findings.
- Failure: ZAP passive queue timeout → `SCAN_INCOMPLETE`.
- Failure: scan chỉ nhận 429/503 → dừng và báo coverage gap.

**Không dùng exploit destructive làm positive control.** Chỉ xây test fixture synthetic và dùng safe assertions, hoặc dùng source-only SAST case khi DAST sẽ có side effects.

## 17. Ma trận kiểm chứng: hơn một dòng “test passed”

Mỗi candidate cần một **acceptance matrix** có ba cột expected, observed và evidence.

| Nhóm | Expected cho candidate | Điều chặn promote |
|---|---|---|
| Tool supply chain | Digest/signature/source approved | Binary không xác minh |
| CLI startup | `--version`/help và startup hợp lệ | Tool crash/mismatch |
| Rules/packs | All mandatory rules resolve | Rule/query bị mất |
| File coverage | Required source modules đủ | Mất `shared/security` hoặc Java/TS |
| Parser/extraction | Không có critical parse failures | Build thành công nhưng DB thiếu module |
| Positive fixtures | Mandatory high-risk detectors pass | Detector hồi quy |
| Negative fixtures | Precision không giảm ngoài tolerance | FP tăng không được đánh giá |
| Browser auth | Logged-in ALLOW control pass | Login loop, cookie lost |
| DAST discovery | Required routes/roles/states đạt | Chỉ còn public/login |
| Scan safety | Requests trong scope và budget | Out-of-scope hoặc side effect |
| Reports | Schema được parser/gate chấp nhận | Report cannot parse |
| Privacy | Raw restricted, summary allowlist | Token/PII bị upload |
| Performance | Thời gian/CPU/requests trong budget | Timeout/OOM/429 đại trà |
| Regression | Known fixed issues không xuất hiện lại | Security regression |
| Rollback | Baseline có thể chạy lại | Không thể khôi phục hợp lệ |

**Mỗi “PASS” phải có đối tượng chứng minh**, chẳng hạn scan manifest, fixture test ID và raw evidence reference. Một checkbox “đã xem” hoặc log `echo "PASS"` không phải phép kiểm.

## 18. So sánh findings đúng: phép phân loại 5 chiều

Khi nâng detector, thay đổi findings cần được phân tách thành ít nhất:

1. **NEW_BY_CODE:** source ứng dụng đổi, detector/scope giữ và có mới.
2. **NEW_BY_DETECTOR:** source giữ, rule/query mới tìm thấy đường đã tồn tại.
3. **NEW_BY_COVERAGE:** parser/target/auth/crawl mới tới một vùng trước đây không quét.
4. **CHANGED_CLASSIFICATION:** cùng root cause nhưng severity/precision/confidence/ID thay.
5. **NOT_REOBSERVED:** cảnh báo cũ không còn thấy, nhưng chưa biết do fix hay mất phép kiểm.

### Bảng minh họa

| Old run | New run | Phân tích trước khi kết luận |
|---|---|---|
| 0 SQLi alerts | 1 SQLi alert, source X không đổi | Query mới/model mới hoặc parser coverage tăng |
| 1 SQLi alert | 0, source X không đổi | Query disabled, coverage giảm, FP đã sửa, tool bug? |
| 2 XSS alerts | 4, browser đổi | DOM routes mới tới, duplicate/behavior khác |
| 3 ZAP headers alerts | 1, config proxy không đổi | Alert filter/rule changed hoặc pages không được crawl |
| 7 CodeQL findings | 12, same DB | Query pack diff, models/metadata |
| 10 Semgrep findings | 0, CLI mới | Kiểm target/parse/rules trước khi cho pass |

### Cách nối canonical findings

Không chỉ dùng exact line number hoặc URL có dynamic IDs. Một canonical record có thể sử dụng:

- Service/module và root cause component.
- Rule/CWE category và query/rule revision.
- Source/sink hoặc route template/actor/state.
- Normalized source path (restricted) và artifact.
- Stable finding identifier từ tool **nếu có** nhưng phải kiểm tính ổn định.
- Evidence location riêng, không đưa raw secret vào dedupe key.

**Không kết luận “nâng cấp tìm thêm 6 lỗ hổng mới”** trước khi biết 6 kết quả mới thuộc NEW_BY_DETECTOR hay là source regression thật. Hai loại này đều cần triage nhưng trách nhiệm/gating khác nhau.

## 19. Duy trì quyền so sánh: không để report format phá pipeline

SAST/DAST outputs rất đa dạng: Semgrep JSON/SARIF, CodeQL SARIF, ZAP HTML/JSON/AF reports, browser traces/JUnit. Khi nâng phiên bản, **schema/field semantics** có thể thay.

### Sai lầm thường gặp

```text
Trước:
  parser lấy results[*].ruleId
Sau:
  producer đổi metadata / fields
  parser tự gán ruleId = "unknown"
  results bị bỏ khỏi summary

Pipeline vẫn exit 0 và hiển thị:
  "0 high alerts"

Đây là REPORT_INTEGRITY_FAILURE, không là bảo mật tốt hơn.
```

### Checklist report adapter

- Nhận đúng producer và version/schema.
- Kiểm parse và các trường bắt buộc.
- Kiểm số `runs`/rules/queries/alerts hợp lý theo config.
- Không bỏ unknown mandatory fields im lặng.
- Có fixture report cũ/mới để chạy regression adapter.
- Mỗi lần fail parse phải báo `REPORT_UNVERIFIED`, không trả 0.
- Ghi checksum/report digest và link restricted.
- Chỉ publish **allowlisted fields**; không copy `message.text`, body, codeflow, cookies ra PR.
- Test trạng thái khi report truncated/empty/corrupt.
- Xác nhận upload/report processing xong trước khi CI gate PASS.

### Một schema sanitized summary giả

```json
{
  "schema": "sast-dast-upgrade-evaluation-v1",
  "change_id": "SEC-TOOLCHAIN-UPGRADE-008",
  "source_artifact": "approved-commit-digest",
  "baseline_ref": "B0",
  "candidate_ref": "C1",
  "scan_integrity": "PASS",
  "required_modules": 5,
  "verified_modules": 5,
  "required_routes": 24,
  "verified_routes": 22,
  "coverage_state": "INCOMPLETE",
  "findings_delta": {
    "new_by_detector": 3,
    "new_by_code": 0,
    "changed_classification": 2,
    "not_reobserved": 1
  },
  "publication": "SANITIZED",
  "approval": "NOT_GRANTED"
}
```

Dữ liệu trên **hoàn toàn giả**. Vì chỉ 22/24 routes được xác minh, không được promote với lý do “scan integrity PASS”; cần giải quyết **COVERAGE_INCOMPLETE** ở scope bắt buộc.

## 20. Hiệu năng và false positive rate: tối ưu mà không bỏ qua lỗ hổng

Một update có thể tăng thời gian từ 10 phút lên 50 phút nhưng phát hiện thêm các flows quan trọng. Quyết định giữ/rollback cần xét **value, cost và risk**, không chỉ benchmark thô.

### Những chỉ số nên so

| Chỉ số | Ý nghĩa | Cảnh báo |
|---|---|---|
| Wall-clock p50/p95 | Tốc độ job | Phân biệt CPU contention/network |
| CPU/RAM peak | Resource requirement | OOM/cost pressure |
| Parse/extractor errors | Chất lượng dữ liệu đầu vào | Missing analysis |
| Required file count | SAST coverage | Giảm bất thường |
| Mandatory rules executed | Detector coverage | Rule disabled |
| Browser launch success | DAST automation health | Headless crash |
| Authenticated route ratio | DAST actor coverage | All-401/login |
| HTTP request count/rate | Load/safety | Tăng quá budget |
| 429/503 rate | Tác động app/scanner | Stop/reconfigure |
| New confirmed true positives | Giá trị phát hiện | Không tự coi mọi alert là TP |
| Confirmed false positives | Precision cost | Tăng backlog không cần thiết |
| Triage minutes/finding | Chi phí reviewer | Alert storms |
| Report privacy failures | Data handling risk | Publication blocked |
| Regression fixtures pass | Semantics không suy giảm | Fail closed |

### Công thức gợi ý

\[
\text{Verified detection recall on fixture suite}
=
\frac{\text{mandatory positive fixtures matched correctly}}
{\text{mandatory positive fixtures}}
\]

\[
\text{Observed precision on reviewed sample}
=
\frac{\text{confirmed true positives in reviewed sample}}
{\text{reviewed positives}}
\]

**Quan trọng:** Đây là các chỉ số **trên bộ fixtures/mẫu được review**, không là recall/precision tuyệt đối trên toàn thế giới. Không biết số lỗ hổng thật trong toàn codebase thì không thể ước lượng full recall chỉ từ scanner results.

### Khi hiệu năng tăng quá mức

- Xem parser/build change, không loại bừa security modules.
- Tách suites theo mức độ PR vs scheduled full, nhưng phải giữ **coverage contract**.
- Giới hạn concurrency/active DAST và có staged budget.
- Cân nhắc cache được pin theo tool/rules/source; không dùng cache cũ mà chưa kiểm invalidation.
- Dedupe alerts nhưng không suppress nhóm rule quan trọng không có bằng chứng.
- Ghi `PERFORMANCE_DEGRADATION` và quyết định tradeoff có owner.

## 21. Test nâng Semgrep rule với positive/negative controls

Một ca kiểm thực hành có thể đặt hai sample Java methods trong repo **fixture riêng**: một unsafe concat SQL string, một dùng parameter binding. Sử dụng ruleset local đã duyệt, chạy cùng source trên old/new CLI/rules.

### Phác thảo lệnh baseline và candidate

```bash
# Môi trường lab, không tải công cụ trực tiếp từ Internet.
# Các đường dẫn/versions phải do hệ thống kiểm thử cung cấp.

# Dùng Semgrep binary đã pin bản B0:
semgrep --version
semgrep scan --config rules/security \
  --json --output restricted-baseline.json \
  lab-fixtures/

# Chạy candidate trong môi trường image/tool tách biệt:
# semgrep --version
# semgrep scan --config rules/security ...
```

Không cùng lúc thay thư mục `lab-fixtures` để tránh khiến khác biệt do **source mới** thay vì rule. Nên có file expected findings được owner review, nhưng **không ghi expected=0 cho toàn repo**.

### Bốn kết quả cần ghi

| Fixture | Old | Candidate | Kết luận |
|---|---|---|---|
| Unsafe SQL concat | Found | Found | Detector cơ bản không lùi |
| Safe parameter binding | Not found | Not found | Negative control ổn |
| Wrapper SQLi | Not found | Found | Model mới tăng coverage, cần triage |
| First-party required source | Analyzed | Skipped | **Reject** nếu chưa có kiểm soát bù |

**Không trộn target coverage và rule detection.** Một false negative do file không được scan cần sửa `--include`/ignore/build path; đổi pattern rule không giải quyết nguồn gốc.

### Thay Semgrep config từ registry

Nếu job dùng một public/managed ruleset có thể thay theo thời gian, lưu **resolved rule identity/snapshot** trong manifest. Nếu không có cơ chế pin đúng behavior, coi đây là **moving dependency**, có lịch đánh giá thay đổi và alerting, không trình bày là hoàn toàn reproducible.

## 22. Test nâng CodeQL theo database và query suite

CodeQL có **hai nguồn drift** lớn: model/extraction và queries. Quy trình lý tưởng có hai phép thử.

### A. Cố định source, nâng CodeQL CLI/extractor

- Tạo database cho Java/Kotlin hoặc JS/TS từ đúng commit X.
- Dùng build command, JDK/Gradle, source root và dependency versions đã xác định.
- So required module/source presence và parser/extractor diagnostics.
- Không chỉ nhìn directory database tồn tại; có thể thiếu compile units.
- Nếu build cache khiến extractor không quan sát compile cần thiết, điều tra theo CLI mode.
- Chạy mandatory query suite phù hợp và so results với baseline.

### B. Giữ database/snapshot tương thích, nâng query packs

- Diff `qlpack.yml`, `codeql-pack.lock.yml` và code/query IDs.
- Chạy `codeql pack ci` để kiểm dependency lock trong CI.
- Chạy `database analyze` với suite approved old/new trên database phù hợp.
- So `ruleId`, `codeFlows`, source-to-sink, metadata và timeouts.
- Triage alerts mới do model/new query, không gắn blame nhầm developer.
- Nếu CodeQL báo một path chỉ vì sanitizer model đổi, dùng positive/negative fixtures để xác minh.

### Nếu không thể giữ database cũ

Một số bản nâng cấp có khác biệt schema/extractor khiến database cần tạo lại. **Không cưỡng ép so từ DB không tương thích**. Tạo lại hai DB với source và toolchain đồng nhất theo phương án cho phép, ghi rõ tính chất đổi extractor, và ưu tiên so behavior trên fixtures có known expected.

### Bảng kiểm CodeQL

| Kiểm | Bắt buộc? |
|---|---|
| `codeql version` và pack IDs/digests | Có |
| `resolve languages/qlpacks` thành công | Có |
| Lockfile query pack đúng | Nếu quản lý custom pack |
| Java/Kotlin build/extraction đủ module | Có nếu stack có Java/Kotlin |
| JS/TS source extraction đủ frontend | Có nếu stack có frontend |
| Mandatory queries loaded/executed | Có |
| Positive/negative fixtures | Có theo priority CWE |
| SARIF parse và rule metadata | Có |
| Codeflow/FP triage sample | Có cho change lớn |
| Không lưu raw source snippets ở public artifacts | Có |

## 23. Test nâng ZAP: không để “tìm thêm route” đồng nghĩa “được phép quét thêm”

Khi ZAP core/add-on/browser thay, crawler có thể khám phá URL/route mới. Điều đó có thể tăng coverage, nhưng cũng có rủi ro vượt **điểm được phép**.

### Ma trận DAST

| Test | Expected | Hậu quả khi không đạt |
|---|---|---|
| Context origin match | Chỉ staging hosts được duyệt | `SCOPE_VIOLATION` |
| URL/path exclusions | Không tới logout/delete/payment thật | `SCOPE_VIOLATION` |
| Egress restriction | Redirect ngoài scope bị chặn ở network | `SCOPE_VIOLATION` |
| Browser launch | Driver/add-on tương thích | `SCAN_FAILED` |
| Login ALLOW | Test account có session hợp lệ | `AUTH_FAILURE` |
| API route discovery | Required operation templates đạt | `DISCOVERY_GAP` |
| Passive rules loaded | Mandatory scan policy áp dụng | `RULE_COVERAGE_GAP` |
| Passive wait | Queue drained trong budget | `SCAN_INCOMPLETE` |
| Report generation | HTML/JSON theo schema expected | `REPORT_UNVERIFIED` |
| Side effects | Chỉ fixture được tạo/đổi theo plan | Dừng/rollback/incident |
| Performance | Trong request/time budget | Limit/429/503 failure |
| Privacy | Raw report restricted | `PUBLICATION_BLOCKED` |

**Đặc biệt:** Nếu trình duyệt mới click thêm `POST /api/orders/submit` mà trước đây crawler không chạm, không được coi đó là “coverage thắng lợi” khi không có approval/rollback cho operation ấy.

### Lệnh xác minh AF plan

```bash
# Máy hoặc container có ZAP CLI đã duyệt.
zap.sh -version

# Kiểm plan YAML trên image candidate, không tự tạo traffic.
zap.sh -cmd -autocheck /zap/wrk/zap-review-plan.yaml

# Chỉ sau authorization + staging health + egress allowlist:
# zap.sh -cmd -autorun /zap/wrk/zap-review-plan.yaml
```

Có thể cần syntax khác tùy bản cài đặt/host OS; đối chiếu `zap.sh -help` và Automation Framework documentation. `-autocheck` **không chứng minh URL có phép hoặc auth đúng**; nó chỉ giúp validate plan với tool/add-ons đang có.

### Không âm thầm cài add-on lúc chạy scan

Trong candidate pipeline, được phép kiểm thử add-on mới nếu đã phê duyệt. Nhưng scan production CI thường ngày nên chạy trên **tập add-ons đã được xác nhận**, không tự update ngầm trước mỗi run. Nếu có emergency security patch, tạo thay đổi được theo dõi, có validation tối thiểu và rollback.

## 24. Kiểm chứng nâng browser cho SPA và DOM security

Một bộ Playwright test ngắn có thể chứng minh browser candidate vẫn giữ được những điều kiện tiên quyết của DAST. Ví dụ dưới đây là **skeleton**; yêu cầu app lab và fixtures thực.

### Test trình duyệt dùng Playwright Test

```typescript
// tests/security-browser-upgrade.spec.ts
// LAB ONLY - baseURL và session test được cấu hình riêng.
// Không truy cập production, không sử dụng account cá nhân.
import { test, expect } from "@playwright/test";

test("trang catalog public và HTML marker được render như text", async ({ page }) => {
  await page.goto("/catalog");

  await expect(page.locator("[data-testid='catalog-ready']")).toBeVisible();

  const marker = '<em data-security-probe="browser-upgrade">TEST_ONLY</em>';

  // Đây là minh họa một form test-only dùng GET/không tạo side effect.
  await page.locator("[data-testid='search-input']").fill(marker);
  await page.locator("[data-testid='search-submit']").click();

  // Contract yêu cầu hiển thị đúng chuỗi như text.
  await expect(page.locator("[data-testid='search-query-display']"))
    .toHaveText(marker);

  // Không tạo element HTML thực từ marker user-controlled.
  await expect(page.locator('em[data-security-probe="browser-upgrade"]'))
    .toHaveCount(0);
});
```

Đây là ví dụ **có điều kiện**: `data-testid`, routes, form behavior và `baseURL` phải có trong lab. `toHaveText(marker)` không thay phép kiểm XSS cho mọi context/DOM sink; nó chỉ chứng minh contract của một component.

### Test login/role health phải là một bài khác

Đừng dùng một test anonymous catalog để chứng minh protected route coverage. Cần kiểm session của buyer-A/B, ALLOW own-object và negative cross-owner trên fixture **được tạo/rollback**. Token không được viết vào browser trace/screenshot hoặc console logs.

### Mở rộng test browser theo budget

- Headless Chromium CI smoke thường xuyên.
- Firefox/WebKit scheduled compatibility khi sản phẩm yêu cầu.
- Branded Chrome/Edge khi deployment policy cần.
- Browser-driven ZAP crawler smoke để đo discovery.
- Screenshot/trace privacy scanner nếu có export.
- OS/library update regression, đặc biệt sandbox và TLS certificate store.

## 25. Browser compatibility: bảo vệ khỏi “test flaky giả”

Sau nâng browser, một test có thể fail do timing/selector, không do security regression. Nhưng “flaky” cũng có thể che việc auth bị hỏng hoặc DOM thay cấu trúc nhạy cảm.

### Phân loại đúng

| Hiện tượng | Nguồn có thể | Phép kiểm |
|---|---|---|
| Browser launch fail | Missing binary/OS lib/driver mismatch | Version/installer/launch log |
| Login loop | Cookie/SameSite/SSO policy | Auth verification và status |
| Lazy route timeout | SPA hydration/network | DOM ready state và JS errors |
| DOM marker khác | Escaping/rendering behavior | Contract + browser context |
| Test fails ngẫu nhiên | Concurrent requests/cache | Repeated test trên fixed fixture |
| ZAP crawler giảm routes | Navigation/selector/driver changes | Required route coverage |
| New errors trong console | Browser/JS compatibility | Exact stack/category |
| Screenshot chứa user info | Report privacy failure | Sanitize/disable capture |

**Không sửa test bằng cách bỏ assertion chính**. Nếu selector đổi vì UI refactor, cập nhật locator có review và giữ đúng invariant. Nếu session failure, đừng tăng timeout vô hạn để né FAIL.

### Retry có thể che regression

Retries có thể hợp lý cho transient infrastructure hiccups, nhưng:

- Ghi số lần retry và nguyên nhân.
- Không gọi pass nếu mọi lần đầu đều fail auth.
- Không auto-retry active DAST mutation không idempotent.
- Giới hạn rate budget và timeout.
- Nếu quá ngưỡng flaky, chặn promote hoặc chuyển `REVIEW_REQUIRED`.

## 26. Quality gate cho upgrade: hai tầng và một điều kiện an toàn

### Tầng 0 — Quyền và supply-chain safety

- Binary/image/add-ons từ nguồn tin cậy, có digest/provenance hợp lệ.
- Không chạy untrusted scanner code với secrets mạnh.
- DAST target, path/method, role và active mode được phép.
- Không có outbound host ngoài allowlist.
- Có fixtures/teardown, không thay đổi dữ liệu thật.

### Tầng 1 — Scan integrity và coverage

- Mandatory parsers/extractors/rules hoạt động.
- Required modules/files đúng, không có critical skips.
- Browser driver launch/auth và required routes đạt.
- Passive/active jobs hoàn tất theo profile.
- Report schema/normalizer không lỗi.
- Không lộ token/source snippets ở kênh công khai.
- Performance/health trong policy.

### Tầng 2 — Findings và rủi ro ứng dụng

- New confirmed HIGH/CRITICAL trái policy?
- Regression của finding đã `FIXED_VERIFIED`?
- False-positive increase chưa được triage?
- Query/model change cần review severity/classification?
- Exception hết hạn/không đủ scope?
- Baseline có finding cũ cần backlog?
- Full scan còn tươi cho release candidate?

### Ma trận quyết định

| Sự kiện | Trạng thái | Hành động |
|---|---|---|
| Binary digest không đúng | `SUPPLY_CHAIN_BLOCK` | Không chạy |
| App staging không đúng artifact | `TARGET_MISMATCH` | Hủy phép so |
| Java parser fail/CodeQL missing module | `SCAN_INCOMPLETE` | Không promote |
| Browser mới chỉ tới login | `AUTH_FAILURE` | Fix compatibility |
| ZAP chạy ngoài host được phép | `SCOPE_VIOLATION` | Dừng/điều tra |
| Positive fixture không được detect | `DETECTOR_REGRESSION` | Reject hoặc investigate |
| Reports không parse | `REPORT_UNVERIFIED` | Không publish |
| FP rate tăng đáng kể | `TRIAGE_REQUIRED` | Review/adjust detector |
| New confirmed critical | `BLOCK_SECURITY` | Fix hoặc risk process |
| Scope, detector và health đều đạt | `PROMOTE_CANDIDATE` | Review phê duyệt |
| Canary sau rollout có lỗi nghiêm trọng | `ROLLBACK_REQUIRED` | Quay baseline |

**`PROMOTE_CANDIDATE` không phải approval tự động.** Nó chỉ cho biết các kiểm thử sơ bộ đạt, còn cần thay đổi được phê duyệt theo quyền.

## 27. Thiết kế canary rollout và rollback

Một nâng cấp scanner có thể tạo alert storms trên hàng trăm repositories. Không bắt buộc áp ngay cho tất cả pipeline.

### Quy trình canary

1. Chọn 1–3 services đại diện: Java/Spring, TypeScript/SPA và API-only nếu có.
2. Giữ baseline scanner trong required gate chính.
3. Chạy candidate ở **shadow mode**, không block PR khi chưa được phê duyệt (nhưng vẫn fail/report integrity nếu dùng làm evidence).
4. Thu thập coverage/FP/TP/CPU/DOM discovery và privacy.
5. AppSec xác nhận issues mới theo canonical triage.
6. Chọn một service chuyển candidate thành required check.
7. Theo dõi độ ổn định đủ số runs và loại PR thay đổi.
8. Mở rộng rollout theo đợt, ghi kết quả.
9. Có kill switch **cho bản candidate**, không tự tắt toàn bộ security checks.
10. Rollback đúng artifact/digest, rulepack, browser/driver và CI config **theo baseline manifest**.

### Rollback không có nghĩa bỏ qua phát hiện thật

Nếu candidate vừa phát hiện một SQLi confirmed đã tồn tại, rollback do scanner crash không làm lỗ hổng biến mất. Cần **giữ canonical finding và remediation ticket** ngay cả khi detector mới tạm dừng.

### Các điều kiện rollback khẩn

- Scanner chủ động gửi request ngoài scope hoặc tạo side effects.
- Lộ token/PII trong reports.
- Mất auth/coverage hàng loạt.
- Parser/query không chạy trên ngôn ngữ bắt buộc.
- False-positive storm làm gate tắc, chưa có phương án triage.
- CI job resource exhaustion kéo dài và làm gián đoạn delivery.
- Artifact provenance không còn đáng tin.
- Report adapter tạo 0 findings giả.

**Rollback phải giữ audit trail**: lý do, người duyệt, thời điểm, phiên bản trở lại, những findings cần tiếp tục xử lý.

## 28. Bảo vệ dữ liệu khi so sánh hai lần scan

Khi làm upgrade evaluation, lượng raw evidence **tăng gấp đôi** vì lưu baseline và candidate. Điều này làm tăng rủi ro lộ dữ liệu.

### Nơi có thể lộ bí mật

- Semgrep/CodeQL SARIF có source snippets, hardcoded test tokens, code paths.
- ZAP/Burp HTTP history có cookies, bearer, OAuth code, JSON PII.
- Playwright trace/screenshot chứa trang đăng nhập hoặc dữ liệu user.
- Browser console logs ghi auth headers hoặc stack traces.
- `docker inspect`/CI logs in environment variables.
- Scan manifest copy test credential thay vì chỉ reference.
- Diff report ghép nguyên message/URI mà không redaction.

### Chính sách an toàn

- Dùng **test identities** và dữ liệu giả có hạn.
- Raw artifacts giữ ở restricted evidence store theo retention.
- Summary chỉ có safe allowlist fields như tool/commit, category, count, health.
- Không copy raw request/response hoặc codeflow snippets lên public PR.
- Dùng reviewer có quyền truy cập evidence restricted.
- Khi phát hiện secret thật bị lộ, xử lý revoke/rotation theo incident policy.
- Chỉ làm normalized comparisons dựa trên metadata được phép.
- Không để sandbox browser có truy cập tới production accounts/SSO thật.

### Ví dụ summary an toàn

```yaml
change_id: SEC-TOOLCHAIN-UPGRADE-008
baseline_ref: B0
candidate_ref: C1
app_artifact_ref: synthetic-staging-digest
verified_required_modules: 5
verified_required_routes: 24
scan_integrity: PASS
new_detector_findings: 3
review_status: NEEDS_VERIFICATION
raw_evidence_ref: restricted
publication: SAFE_SUMMARY_ONLY
```

Đây là ví dụ, không phải kết quả scan đã chạy. Nếu một consumer báo **“unknown fields”**, chặn publish trước khi thay bằng dữ liệu rỗng.

## 29. Lỗi và anti-pattern thường gặp

| Anti-pattern | Điều có thể xảy ra | Biện pháp |
|---|---|---|
| Dùng `latest` trong required gate | Rule/binary drift không kiểm soát | Pin, candidate PR riêng |
| Chạy ZAP `-addonupdate` mỗi lần | Detector set đổi ngầm | Promote image/add-ons đã test |
| Nâng CodeQL CLI + packs + JDK cùng PR | Không biết nguyên nhân delta | Tách trục hoặc ghi dependency bundle |
| `codeql pack upgrade` trong job mặc định | Lockfile đổi khi CI chạy | Lockfile review, `pack ci` |
| Nâng Playwright nhưng giữ browser image cũ | Browser executable mismatch | Match versions và launch smoke |
| Chỉ so alert count | Che coverage loss/FP | So source/route/rule/health |
| Chỉ chạy một test login | Không có tenant/role coverage | ALLOW/DENY fixtures |
| Disable failing rules để CI xanh | Mất detection | Root-cause investigation |
| Update scanner bằng cách chạy trực tiếp trên prod | Side effects/secret exposure | Lab/staging có phép |
| Tăng active scan rate cho nhanh | 429/503, tác động hệ thống | Budget, stop/kill switch |
| Upload raw reports | Lộ token/PII/code | Restricted storage + allowlist summary |
| Bỏ qua query timeout | Zero findings giả | `SCAN_INCOMPLETE` |
| Đóng finding khi alert biến mất | False fixed | Regression đúng artifact/scope |
| Rollback mà xóa findings mới | Bỏ lỡ rủi ro thật | Giữ canonical backlog |
| Cache không gắn version | Phân tích stale | Key theo source/rules/tool/OS |
| Không có owner cho update | Drift lâu dài | Patch cadence + SLA |
| Chỉ kiểm PR không full scheduled scan | Không thấy code cũ/entry paths | Có full scan theo lịch |

**Câu hỏi phản biện:** “Tôi có thể giải thích vì sao một finding xuất hiện/biến mất bằng dữ liệu phiên bản và coverage, không dùng giả định không?” Nếu không, chưa đủ để đánh giá upgrade.

## 30. Runbook nâng cấp định kỳ: ai làm gì và khi nào?

Chương trình DevSecOps không nên đợi scanner thất bại mới kiểm tra version. Hãy xác định **chu kỳ theo dõi release/security advisories** và quy trình nâng bản riêng biệt.

### Phân vai và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| AppSec/detection owner | Chọn rules/queries, positive/negative fixtures, triage delta |
| Platform/DevOps | Image, runner, digests, cache, permissions, staged rollout |
| Backend owner | JDK/Gradle/CodeQL extractor coverage, Java source/wrappers |
| Frontend owner | Node/Playwright, browser/SPA navigation và DOM behavior |
| QA/Test owner | Synthetic fixtures, ALLOW/DENY state machine, regression |
| Service owner | DAST scope, staging side effects, request budget, release impact |
| Security approver | Active DAST permission, security exceptions, risk acceptance |
| Release manager | Upgrade window, canary status và rollback coordination |

### Nhịp vận hành gợi ý

- **Hằng tuần:** rà release/security notes, advisories, scan failures và browser compatibility.
- **Hằng tháng hoặc theo policy:** mở candidate update PR, kiểm acceptance matrix.
- **Khi có security patch khẩn:** expedited review, chạy mandatory tests, staged rollout.
- **Trước release quan trọng:** đối chiếu tool/rules/browser versions và scan freshness.
- **Sau incident/false negative:** thêm fixture và detector/model regression test.
- **Hằng quý:** review unsupported versions, stale suppressions, waivers và baselines.

Cadence này **chỉ là ví dụ**; sản phẩm có regulatory requirements hoặc exposure cao có thể phải theo dõi cập nhật thường xuyên hơn.

### Definition of done

Candidate chỉ được coi đã nâng thành công khi version/digest, source/route coverage, fixtures, findings delta, privacy, performance và canary được **ghi nhận có bằng chứng**, sau đó được người có quyền phê duyệt/promote. **Merge PR tăng version chưa phải kết thúc quy trình.**

## 31. Xử lý bản vá khẩn: nhanh nhưng không bỏ điều kiện an toàn

Một advisory ảnh hưởng scanner hoặc browser có thể đòi hỏi hành động gấp. Cần phân biệt **không còn an toàn để chạy phiên bản cũ** với **candidate chưa đủ bằng chứng hoạt động**.

```mermaid
flowchart TD
    A["Security advisory / dependency incident"] --> B["Check affected versions and exposure"]
    B --> C{"Urgent upgrade needed?"}
    C -->|No| D["Scheduled upgrade and monitoring"]
    C -->|Yes| E["Get approved candidate and provenance"]
    E --> F["Minimal fixture + startup + integrity tests"]
    F --> G{"Scope/privacy/mandatory detection pass?"}
    G -->|No| H["Contain / alternate control / escalate"]
    G -->|Yes| I["Canary with short observation"]
    I --> J["Promote and schedule full regression"]
    J --> K["Monitor and rollback if needed"]
```

### Những phép kiểm không được bỏ

1. Candidate đến từ nguồn tin cậy và có digest/provenance.
2. Có baseline rollback đã xác minh.
3. Tool khởi động, mandatory rules/queries resolve.
4. Required source/modules/routes chính không mất.
5. Có positive/negative fixture cho detector trọng yếu.
6. Browser/auth launcher và ALLOW route hoạt động nếu dùng DAST.
7. Không gửi request ngoài scope hoặc gây side effects.
8. Report parser/gate không tạo zero findings giả.
9. Raw evidence không phát tán token/source snippets.
10. Có owner/on-call, approval và lịch hậu kiểm sâu.

Nếu không đủ điều kiện, có thể **cô lập job bị ảnh hưởng, giới hạn quyền, tạm giữ release hoặc dùng kiểm soát thay thế đã duyệt**. Không tắt required security gate âm thầm để giải quyết một deadline.

## 32. Mẫu proposal trước khi chạm pipeline

```yaml
# Hồ sơ nội bộ minh họa; KHÔNG phải ZAP/Semgrep/CodeQL config.
id: SEC-UPDATE-008
title: "Upgrade SAST/DAST scanners and browser toolchain"
reason: "Maintain supported toolchain and improve detector coverage"
owner: appsec-platform
scope:
  services: [orders-api, orders-web]
  environment: isolated-staging
  production_active_dast: forbidden
changes:
  - component: semgrep-cli
    from: approved-baseline-ref
    to: approved-candidate-ref
  - component: codeql-query-pack
    from: baseline-lockfile
    to: candidate-lockfile
  - component: zap-image
    from: old-immutable-digest
    to: new-immutable-digest
  - component: browser
    from: old-playwright-lock
    to: new-playwright-lock
prerequisites:
  - manifest-snapshots-approved
  - synthetic-fixtures-ready
  - restricted-evidence-storage-ready
  - staging-egress-allowlist-verified
verification:
  sast_positive_negative: NOT_RUN
  required_source_modules: NOT_VERIFIED
  codeql_extraction_health: NOT_VERIFIED
  query_pack_lock: NOT_VERIFIED
  zap_auth_and_scope: NOT_VERIFIED
  passive_queue: NOT_VERIFIED
  browser_dom_journeys: NOT_VERIFIED
  report_schema_and_privacy: NOT_VERIFIED
  performance_budget: NOT_VERIFIED
release:
  canary: NOT_STARTED
  approver: PENDING
  rollback_ref: approved-baseline
  approval: NOT_GRANTED
```

Các refs là placeholders. Một hệ thống thật phải ghi versions/digests và evidence IDs thực. **Một PR thay tool config không nên được quyền tự đổi acceptance criteria** để vượt gate; kỳ vọng nên đến từ inventory có owner review.

## 33. CI/CD pipeline minh họa: candidate không tự promote

Dưới đây là **skeleton** cho lab, không chứa bước tải `latest` hoặc secrets có quyền cao.

```yaml
# KHÔNG dùng nguyên mẫu này làm required production gate.
name: security-toolchain-candidate-validation

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate-candidate:
    runs-on: ubuntu-latest
    timeout-minutes: 75
    steps:
      - name: Checkout fixed source snapshot
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Verify provisioned tool versions
        run: |
          semgrep --version
          codeql version
          npx playwright --version
          # Runner phải có tools và package lock được pin bởi policy.

      - name: Run fixture checks
        run: |
          test -d lab-fixtures
          semgrep scan --config rules/security \
            --json --output restricted-semgrep-candidate.json lab-fixtures

      - name: Browser smoke against isolated staging
        run: |
          npm ci
          npx playwright install --with-deps chromium
          npx playwright test tests/security-browser-upgrade.spec.ts

      - name: Reject until actual coverage checker is wired
        run: |
          echo "Needs source/rule/route/health/privacy verification"
          exit 1
```

**Workflow trên cố ý kết thúc với `exit 1`**, vì không có một gate tự tạo báo PASS giả. Trước khi áp dụng thật phải có:

- Runner được cấp Semgrep/CodeQL/Node/Playwright đã phê duyệt; immutable action refs theo supply-chain policy.
- Query pack lock verification, CodeQL database creation và mandatory queries.
- Source inventory, positive/negative/failure fixture expectations.
- ZAP plan/scan job tách riêng với target và active-permission approval.
- Browser auth/role/route coverage, request side-effect budget.
- Structured report/scan manifest verification và summary đã sanitize.
- Rollback, canary và approval **không do PR author tự cấp**.

### Điều kiện thực của gate thay cho `exit 1`

```text
1. Verify tool/image digests.
2. Compare source/rule/query inventory to approved manifest.
3. Assert mandatory detector positive and negative fixtures.
4. Verify parser/extractor/build health.
5. Assert browser and DAST scope/auth/route/side-effect health.
6. Validate report schema and generate sanitized summary.
7. Compare canonical findings against approved baseline.
8. Only then issue PASS_CANDIDATE for authorized promotion.
```

**`test -s report.json` chỉ chứng minh tệp có bytes**, không chứng minh quét đủ. Nếu một command thất bại mà pipeline cần thu diagnostics, vẫn phải để required check cuối trả FAIL/INCOMPLETE.

## 34. Case study: browser mới khiến DAST báo 0 alerts

**Bối cảnh giả định:** Đội nâng Playwright/browser image để hỗ trợ React SPA; commit ứng dụng không thay đổi.

### B0 — Trước nâng

```text
deployment: orders-staging digest X
browser launcher: PASS
login buyer-A: PASS
required authenticated routes: 14/14
passive queue: drained
confirmed findings: 2
report: valid
```

### C1 — Sau nâng

```text
deployment: orders-staging digest X
browser launcher: PASS
login buyer-A: FAIL / redirect loop
required authenticated routes: 1/14
passive queue: drained
scanner alerts: 0
report: valid
```

### Câu hỏi

- C1 có tốt hơn vì số alerts giảm về 0 không?
- Browser launch thành công nhưng auth không hoạt động có thể dùng làm DAST evidence không?
- Có nên bỏ assertion login để CI xanh không?
- Nên kiểm browser cookie, SameSite, redirect, session persistence hay timing?
- Có thể tăng timeout vô hạn để né lỗi không?

### Lời giải có định hướng

1. **Không**. C1 là `AUTH_FAILURE + DISCOVERY_GAP`; không được gọi DAST PASS.
2. Giữ hai confirmed findings B0 trong backlog; không tự đánh dấu Fixed.
3. Kiểm login success criteria, browser/network console, cookie/session và protected ALLOW route.
4. So Playwright package/driver/browser revision và OS libraries với manifest.
5. Nếu là timing/selector issue, sửa harness nhưng giữ invariant **buyer-A phải truy cập được own-object**.
6. Chạy lại route/role/DOM fixtures, sau đó mới so findings.
7. Nếu candidate không đạt trong budget, rollback bản browser đã duyệt.
8. Nếu việc nâng browser là security patch khẩn, dùng risk owner và kiểm soát bổ sung; không tự thông báo candidate đạt full coverage.

**Bài học:** Browser **khởi chạy được** khác với browser **giúp scanner thực sự quan sát đúng ứng dụng**.

## 35. Case study: CodeQL query pack tìm vấn đề cũ nhờ model mới

### Tình huống

- Commit ứng dụng X không đổi.
- CodeQL database/source inventory được xác minh.
- Query pack P0 không báo `LegacyQueryHelper`.
- P1 bổ sung model cho helper, phát hiện đường dữ liệu từ HTTP controller tới raw SQL execution.

### Quy trình xác minh

1. Ghi CodeQL CLI/query pack versions và lockfile P0/P1.
2. Xác nhận source/helper đã ở trong database theo cả hai lần.
3. Đọc `codeFlows` hoặc truy vấn source-to-sink tương ứng trong SARIF.
4. Kiểm helper thực dùng prepared statements hay string concat.
5. Chạy positive/negative fixtures cho custom wrapper.
6. Nếu vi phạm invariant, ghi **NEW_BY_DETECTOR + CONFIRMED**.
7. Tạo remediation ticket cho source cũ; không quy lỗi nhầm cho PR vừa nâng scanner.
8. Nếu FP, sửa model hoặc suppression hẹp, có bằng chứng.
9. Không tự rollback query pack chỉ để che lỗ hổng thật.
10. Khi patch source, tạo database trên commit mới, test lại với P1 và kiểm CI.

### Kết luận

Một lần nâng detector **đúng đắn có thể tăng số alerts/backlog**. Chất lượng nằm ở phát hiện thêm root causes thật trong coverage đã biết, cùng khả năng triage false positives, không ở số alerts thấp.

## 36. Case study: ZAP `stable` thay add-ons và mất SPA coverage

### Tình huống

Hai lần quét đều khai báo image `ghcr.io/zaproxy/zaproxy:stable` nhưng không lưu digest. Run trước có browser-driven crawler hoạt động, run sau browser/add-on tương tác không như trước, chỉ thấy trang shell hoặc login.

### Chẩn đoán

- Tag `stable` có thể được cập nhật thành image khác.
- Add-on inventory có thể thay dù ZAP core ít đổi.
- Browser/driver/OS dependencies có thể không tương thích.
- AF plan vẫn hợp lệ về cấu trúc nhưng browser/crawler job không đạt.
- Route/role coverage giảm; alert count thấp **không** là cải thiện bảo mật.

### Cách xử lý

1. Thu baseline digest/add-on inventory nếu còn evidence.
2. Pin candidate image theo digest và so core/add-on versions.
3. Kiểm `-autocheck`, browser launch, context regex, auth và SPA routes.
4. Chạy passive-only plan trên staging lab, không active.
5. So số **required operations thực đạt** chứ không chỉ URL count.
6. Đối chiếu network egress, proxy, CA trust và report schema.
7. Sửa compatibility hoặc rollback image đã duyệt.
8. Bổ sung check add-on inventory và browser smoke cho lần update tiếp.

**Không chạy `-addonupdate` tự động ngay trước scan production CI** như một cách sửa tạm: làm detector set biến động ngoài review.

## 37. Bài thực hành: đánh giá một candidate nâng cấp

**Môi trường giả:** Monorepo `orders-platform` gồm Spring Boot Java API, React TypeScript SPA, Semgrep rules local, CodeQL Java/TS, ZAP passive trong staging riêng và Playwright browser journeys. Có `buyer-A`/`buyer-B` và fixture đơn hàng của từng người.

### Bài 1 — Chụp baseline B0

Ghi:

- Source commit và deployment digest.
- Semgrep CLI/rules revision; CodeQL CLI/query pack lock.
- ZAP core/image/add-ons và Automation Framework plan.
- Playwright package lock, browser revision/driver/OS.
- Required Java/TypeScript modules và 10 API operations × role/state.
- Positive/negative/failure fixtures và kết quả baseline.
- Raw restricted evidence và sanitized summary.
- Tài liệu phê duyệt DAST scope, request budget và side effects.

### Bài 2 — Chọn một candidate C1

Chỉ thay **một trục** trước: Semgrep rulepack hoặc CodeQL pack hoặc Playwright/browser. Đặt mục tiêu rõ như hỗ trợ cú pháp mới, thêm model SQL helper hay sửa browser authentication.

### Bài 3 — Điền acceptance matrix

| ID | Điều kiện | Expected |
|---|---|---|
| `UP-01` | Candidate digest/supply chain | Verified |
| `UP-02` | Required Java/TS modules | All analyzed |
| `UP-03` | Unsafe SQL positive fixture | Detected by intended rule |
| `UP-04` | Prepared-statement negative | No confirmed SQLi |
| `UP-05` | Buyer-A session/own-object | ALLOW |
| `UP-06` | Buyer-B cross-owner | DENY, session alive |
| `UP-07` | SPA HTML marker | Rendered as text |
| `UP-08` | Browser/driver startup | PASS |
| `UP-09` | ZAP passive queue/report | Complete, no active |
| `UP-10` | Scanner parser/timeout health | No critical skips |
| `UP-11` | Report schema | Valid and sanitized |
| `UP-12` | Out-of-scope requests | Zero |
| `UP-13` | Request rate/side effects | Within budget |
| `UP-14` | Rollback reference | Available/approved |

### Bài 4 — Phân loại findings delta

Tạo bảng có `rule ID`, `root cause`, `B0/C1 outcome` và nhãn `NEW_BY_DETECTOR`, `NEW_BY_CODE`, `NEW_BY_COVERAGE`, `CHANGED_CLASSIFICATION` hoặc `NOT_REOBSERVED`. Ghi riêng phần chưa đủ bằng chứng.

### Bài 5 — Thử failure control an toàn

Trong **lab cô lập**, mô phỏng một trường hợp:

- Bỏ một required source root khỏi scan.
- Làm CodeQL lockfile incompatible trong workspace test.
- Browser launch fail do thiếu binary.
- Test identity hết hạn.
- Report adapter nhận schema không tương thích.

Expected là `SCAN_INCOMPLETE` hoặc `REPORT_UNVERIFIED`, **không phải PASS**. Không dùng destructive request trên hệ thống thật để tạo sự cố.

### Bài 6 — Canary và rollback

Chọn một service đại diện, lưu B0 là rollback. Mô tả ngưỡng dừng: coverage drop, auth failure, FP storm, OOM, report leak hoặc out-of-scope requests. Kết luận candidate chỉ sau khi review.

### Bài 7 — Nộp phiếu quyết định

```yaml
exercise_id: OPERATIONAL-UPGRADE-008
status: DESIGN_ONLY
source_commit: approved-lab-commit
baseline_manifest_ref: PENDING
candidate_manifest_ref: PENDING
single_variable_upgrade: PENDING
tests:
  tool_supply_chain: NOT_RUN
  sast_positive_negative: NOT_RUN
  codeql_extraction_and_lock: NOT_RUN
  browser_auth_routes: NOT_RUN
  zap_scope_and_passive: NOT_RUN
  report_and_publication: NOT_RUN
  failure_controls: NOT_RUN
delta_findings:
  categorized: false
  review_owner: PENDING
rollout:
  approved: false
  canary: NOT_STARTED
  rollback_ref: PENDING
decision: NOT_EVALUATED
```

**`DESIGN_ONLY` không đồng nghĩa đã kiểm thử.** Chỉ điền PASS khi có log/outputs thật từ môi trường được phép.

## 38. Câu hỏi tự kiểm tra

1. **Pin version có nghĩa không cần nâng cấp nữa?** Không; pin để tái hiện, nâng theo quy trình.
2. **ZAP `stable` có luôn là cùng image digest?** Không; image có thể build lại và add-ons thay đổi.
3. **Nâng Semgrep CLI, giữ rules, alerts tăng do đâu?** Có thể parser/target/rule execution/report behavior đổi.
4. **Semgrep `--config p/...` tự khóa rules mãi mãi?** Không nên giả định nếu không có snapshot/version kiểm soát.
5. **CodeQL CLI/extractor và query pack giống nhau?** Không; extraction/model khác logic queries.
6. **`codeql-pack.lock.yml` dùng để làm gì?** Khóa resolved pack dependencies.
7. **`codeql pack ci` có trực tiếp tìm SQLi trong app?** Không; nó kiểm dependency lock của pack.
8. **Vì sao không `pack upgrade` ở mỗi PR?** Làm detector dependencies drift ngoài review.
9. **Playwright package mới dùng browser binary cũ tùy ý được không?** Không; cần browser revision tương thích.
10. **Browser launch PASS chứng minh SPA route coverage đủ?** Không; còn auth/navigation/DOM state.
11. **Vì sao giữ source commit cố định khi test scanner?** Cô lập thay đổi detector/tool.
12. **Positive fixture không match nghĩa app an toàn hơn?** Không; có thể detector regression.
13. **Negative fixture báo alert có thể vì sao?** Model/precision false positive, cần triage.
14. **Failure control auth 401 dùng để chứng minh gì?** Gate không coi missed protected routes là PASS.
15. **Alerts giảm sau nâng có thể là điều tốt?** Có thể, sau khi loại trừ mất coverage/rules.
16. **New-by-detector có phải new-by-code?** Không, nhưng có thể là rủi ro thật.
17. **CodeQL finding biến mất vì query disabled được đóng Fixed?** Không.
18. **DAST crawler thấy thêm route luôn tốt?** Chỉ khi route được phép và side effects kiểm soát.
19. **HTML marker tạo DOM element chứng minh gì?** HTML injection ở context đó, không tự chứng minh JS execution.
20. **Khi nâng ZAP cần ghi gì?** Core, add-ons, image, browser, AF plan, scope, auth, reports.
21. **Có nên chạy active DAST trên production để test scanner mới?** Không; cần môi trường và phê duyệt riêng.
22. **Parser không hiểu SARIF/JSON mới nên trả 0 findings?** Không; phải `REPORT_UNVERIFIED`.
23. **Positive fixture pass rate có là full recall của SAST?** Không, chỉ đo trên bộ fixture.
24. **False-positive storm có nên tắt toàn rulepack?** Không, triage/canary rollback khi cần.
25. **Rollback scanner có xóa lỗ hổng mới confirmed?** Không; giữ remediation.
26. **Khi nào promote candidate?** Sau coverage, fixtures, privacy, performance, approval và canary đạt.
27. **Tại sao cần canary?** Giảm blast radius, đo behavior đại diện trước rollout rộng.
28. **Shadow scan nên thành required gate ngay?** Không trước khi được review; vẫn phải báo shadow errors.
29. **Vì sao rollback cần chuẩn bị từ đầu?** Tránh outage/coverage loss kéo dài.
30. **Emergency patch được bỏ toàn bộ kiểm chứng?** Không; giữ tối thiểu supply-chain/mandatory coverage/safety.
31. **Scan freshness là gì?** Độ mới của kết quả health PASS trên đúng artifact/scope.
32. **Tool upgrade có thể tạo sự cố lộ secret?** Có khi log/report handling đổi.
33. **Ai nên review query changes?** Detection owner/AppSec và code owner liên quan.
34. **Coverage gap khác false positive thế nào?** Coverage gap là thiếu phép kiểm; FP là finding không đúng sau verification.
35. **Rule mới phát hiện lỗi cũ được gọi regression của developer mới nhất?** Không; thường là NEW_BY_DETECTOR.
36. **Mục tiêu cuối của tối ưu cập nhật bảo mật?** Tăng/giữ phép phát hiện đáng tin, an toàn, tái hiện và hành động được.

## 39. Checklist phê duyệt nâng cấp và vận hành

- [ ] Mục tiêu nâng rõ: patch bảo mật, detection coverage, compatibility hoặc hiệu năng.
- [ ] Có owner, reviewer, approval, staging scope, thời hạn và rollback.
- [ ] Baseline lưu source commit, deploy digest, versions và cấu hình.
- [ ] Tool binaries/images/add-ons được lấy từ nguồn đã duyệt và có provenance/digest.
- [ ] Không coi tag `stable/latest` là immutable.
- [ ] Không tự update registry rules/query packs/add-ons trong required CI nếu cần reproducibility.
- [ ] CodeQL pack lockfile được review; `codeql pack ci` dùng ở CI custom packs khi phù hợp.
- [ ] Playwright package/browser/driver/OS dependencies tương thích và launch test đạt.
- [ ] ZAP core/addons/AF Context và scan policies được ghi rõ.
- [ ] Chỉ thay một trục trước khi kiểm tích hợp, nếu khả thi.
- [ ] Source, deploy artifact, fixture/role/state và scope giữ ổn định khi so.
- [ ] Semgrep required files, excludes, rules và parser health đạt.
- [ ] CodeQL extraction/queries và Java/TypeScript required modules đủ.
- [ ] Mandatory security positive và negative fixtures đạt.
- [ ] Failure controls khiến gate fail closed đúng.
- [ ] Browser mở đúng SPA route, session/role/state và DOM contract giữ.
- [ ] ZAP passive wait/report hoàn tất; active chỉ khi có approval.
- [ ] Egress, context, rate, request budget và side effects không vượt.
- [ ] Report/schema parser hoạt động với bản tool mới.
- [ ] Không publish raw token/PII/source snippets/traces.
- [ ] Findings delta được tách new-by-code, detector, coverage, classification và not-reobserved.
- [ ] Không gắn Fixed khi alert chỉ biến mất do query/profile/scope đổi.
- [ ] Confirmed findings mới vẫn có remediation owner dù scanner rollback.
- [ ] CPU/RAM/timeouts/429/503 trong tolerance.
- [ ] Canary và staged rollout được review bởi người có quyền.
- [ ] Rollback artifact, lockfiles, runner images và configs thật sự dùng lại được.
- [ ] Không rollback bằng cách tắt toàn bộ security checks.
- [ ] Shadow findings được triage trước khi thành required gate.
- [ ] Emergency upgrade có expedited flow nhưng vẫn giữ safety controls.
- [ ] Theo dõi scan freshness, incidents, detector regressions, FP spikes sau promote.
- [ ] Decision records có approver, timestamp, evidence refs và ngày review lại.
- [ ] Đã đối chiếu release notes/docs của đúng version đang được dùng.
- [ ] Bài chưa qua Content QA chuyên môn STEP 6; không thay chính sách phê duyệt của tổ chức.

## 40. Tài liệu chính thức để kiểm chứng phiên bản

Những tài liệu chính thức sau cung cấp căn cứ cho **quy tắc update và compatibility**. Hãy đối chiếu tiếp release notes/changelog của **phiên bản đang pin**, không suy một ví dụ version trong bài là “mới nhất”:

- **Semgrep documentation và CLI/rules:** https://semgrep.dev/docs/
- **Semgrep product updates (thay đổi detector và policy):** https://semgrep.dev/products/product-updates/
- **CodeQL query packs và `codeql-pack.lock.yml`:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli/codeql-query-packs
- **CodeQL `pack ci` để kiểm dependency lock:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/pack-ci
- **CodeQL `pack upgrade` khi cố ý nâng dependencies:** https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/pack-upgrade
- **ZAP Docker stable/weekly/nightly images:** https://www.zaproxy.org/docs/docker/about/
- **ZAP Automation Framework và add-on update behavior:** https://www.zaproxy.org/docs/automate/automation-framework/
- **Playwright browser binaries và version matching:** https://playwright.dev/docs/browsers
- **Playwright Docker images và tương thích package:** https://playwright.dev/docs/docker
- **Playwright CI/browser installation:** https://playwright.dev/docs/ci

**Lưu ý về thời điểm:** Versions, support windows, release notes và CLI options thay đổi. Mỗi lần nâng phải xác minh từ tài liệu chính thức **ở thời điểm triển khai**, ghi version/digest thực, rồi kiểm thử trên môi trường/runner của tổ chức.

**Kết luận:** Cập nhật công cụ bảo mật là một **thay đổi về năng lực quan sát và phát hiện**, không chỉ thay binary. Quy trình tin cậy là **khóa baseline → cô lập candidate → kiểm chứng detector, source/route coverage, browser/auth và schema báo cáo → phân loại findings delta → triage false positives và rủi ro thật → canary → promote hoặc rollback có bằng chứng**. Với **Semgrep**, phải giữ file/rule coverage; với **CodeQL**, phải kiểm extractor/query pack/lockfile; với **ZAP**, phải kiểm core/add-ons/browser, scope, session và passive/active safety. Khi kết hợp kiểm thử này với **CI/CD quality gates**, nhóm DevSecOps có thể cải thiện độ phát hiện mà không tạo “0 cảnh báo giả”, không che lỗ hổng cũ và không đánh mất niềm tin vào báo cáo SAST/DAST.
