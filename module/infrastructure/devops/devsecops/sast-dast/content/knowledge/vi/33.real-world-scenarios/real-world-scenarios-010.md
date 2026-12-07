# Nâng cấp scanner làm thay đổi baseline và số lượng phát hiện

## 1. Tình huống mở đầu: dashboard tăng cảnh báo sau một bản nâng cấp

Sáng thứ Hai, nhóm DevSecOps nâng phiên bản **Semgrep CLI và ruleset** cho kho mã Java, đồng thời cập nhật **CodeQL query pack** trong CI/CD. Hôm trước dashboard hiển thị **84 observations đang mở**; hôm sau hiển thị **103 observations** trên cùng nhánh phát hành. Trưởng nhóm hỏi: “Có phải đêm qua chúng ta tạo thêm 19 lỗ hổng không? Có cần chặn toàn bộ release không?” Một kỹ sư đề nghị **reset baseline** để số lượng trở về gần như cũ.

Nếu chỉ nhìn (103-84=19), cả hai kết luận đều vội vàng. Một tool mới có thể phát hiện **đường dữ liệu trước đây bị bỏ sót**, một query đổi rule ID có thể tạo “finding mới” dù code không thay đổi, quy tắc cũ có thể ít nhiễu hơn, hoặc scanner có thể **bỏ qua tệp** sau khi thay default ignore. Thậm chí dashboard tăng vì **cách deduplicate** đổi, không phải ứng dụng vừa phát sinh lỗi mới.

Bài thuộc chương **Tình huống thực tế** của module **DEVSECOPS_SAST_DAST**. Mục tiêu của module là phân biệt **SAST** và **DAST**, kiểm chứng lỗ hổng bằng **Semgrep, CodeQL, OWASP ZAP** và đưa phép kiểm tra vào **CI/CD**. Chủ đề ở đây là một vấn đề vận hành quan trọng: **nâng cấp scanner khiến baseline và số lượng cảnh báo thay đổi**, phải điều tra bằng dữ liệu nào và ra quyết định phát hành ra sao để không mất khả năng phát hiện bảo mật.

> **Nguyên tắc:** Số lượng cảnh báo là **số quan sát theo cấu hình và phạm vi nhất định**, không phải số lỗ hổng đã được xác minh hay một thước đo an toàn độc lập.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Tách **scanner engine**, **ruleset/query pack**, **framework models**, **target scope**, **authentication và report processing** thành các biến độc lập.
2. Ghi **provenance** cho baseline cũ và bản nâng cấp: commit, image, tool version, rules, config, environment, timestamp.
3. Tổ chức chạy **before/after trên cùng source revision** và một đợt **canary/shadow run** trong CI/CD.
4. So sánh **finding identity, rule IDs, source–sink paths, endpoints, fingerprints** thay vì chỉ đếm alerts.
5. Phân loại số cảnh báo **tăng, biến mất, chuyển ID, thay severity, gộp/tách** và thiếu do scan failure.
6. Kiểm **scan health, source/module coverage, DAST authentication, crawling và rule selection** trước khi khẳng định cải thiện.
7. Nhận ra **true newly detected risks**, **false positives**, **baseline drift** và **measurement artifacts**.
8. Quyết định **migrate baseline, triage backlog, giữ chất lượng gate, rollback scanner** trong từng tình huống.
9. Viết **runbook nâng cấp và quyết định phát hành** có owner, review, SLA, evidence và tiêu chí thành công.
10. Thực hành so hai reports giả lập rồi giải thích vì sao **+19 observations không tự là +19 vulnerabilities**.

### 1.2. Giới hạn và đạo đức kiểm thử

Các tên ứng dụng, số liệu và reports trong bài đều là **hư cấu dành cho lab**. Không suy từ ví dụ rằng một phiên bản Semgrep, CodeQL hay ZAP cụ thể có bug hoặc làm tăng/giảm findings theo số liệu nêu. Nâng cấp DAST chỉ kiểm trên **lab/staging được chủ sở hữu cho phép**, dùng test identities và fixtures tổng hợp, quota, điều kiện dừng và cleanup. Không dùng scanner active với production hoặc mục tiêu bên ngoài phạm vi.

## 2. Phân biệt baseline, observation và verified vulnerability

**Baseline** là một tập kết quả hoặc quyết định dùng làm mốc để nhận ra sự thay đổi giữa các lần kiểm. Nó không nhất thiết là một danh sách “những thứ được phép bỏ qua”. Một hệ thống có thể có nhiều baseline:

- **Detection baseline:** kết quả scanner trên source/build với cấu hình đã xác định.
- **Reviewed finding baseline:** các observations được người có trách nhiệm triage, gộp và xác minh.
- **Accepted legacy debt:** những vấn đề còn tồn tại với owner, SLA hoặc ngoại lệ đúng thẩm quyền.
- **CI new-code baseline:** mốc so phát hiện mới trên PR; phụ thuộc revision/branch và policy.
- **Runtime DAST baseline:** hành vi từ staging cụ thể, với phiên xác thực, route và test data xác định.

### 2.1. Ba con số không nên gộp

| Chỉ số | Đếm gì? | Không được kết luận |
| --- | --- | --- |
| **Raw observations** | Mỗi kết quả do scanner xuất | Tương đương số lỗ hổng độc lập |
| **Canonical findings** | Các vấn đề sau correlation/deduplication | Mọi finding đều đã confirmed |
| **Confirmed unresolved vulnerabilities** | Lỗi được xác minh và chưa xử lý đủ | Tool mới chắc đã phát hiện toàn bộ |

Ví dụ cùng một SQL source→sink có thể được Semgrep và CodeQL báo dưới **hai rule IDs**, nhưng vẫn chỉ là **một root cause** ở một controller. Ngược lại, một rule ID xuất hiện trên hai services với hai fixes độc lập có thể là **hai findings**.

### 2.2. Baseline cần có điều kiện so sánh

~~~text
Baseline B0 =
  source revision
  + scanner executable/version
  + rule/query/add-on versions
  + effective configuration
  + source/route selection and exclusions
  + environment, identity and test fixtures
  + reporting/deduplication rules
  + scan health and completion status
~~~

Không thể so công bằng nếu “trước” quét `src/test/java` còn “sau” quét `src/main/java`, hoặc ZAP trước login thất bại nhưng sau crawl được toàn bộ authenticated routes. Các khác biệt này có thể là **coverage improvement**, chứ không là security regression phát sinh trong code.

## 3. Những thành phần có thể thay đổi khi “nâng cấp scanner”

Trong thực tế, cụm từ “upgrade Semgrep/CodeQL/ZAP” thường bao gồm **nhiều phiên bản và cấu hình** được thay cùng một lúc. Mỗi thành phần có thể ảnh hưởng đến output theo một cách khác.

| Thành phần | SAST (Semgrep/CodeQL) | DAST (ZAP) | Hệ quả đối với baseline |
| --- | --- | --- | --- |
| **Core engine** | Parser, matcher, dataflow, timeout defaults | HTTP handling, spider, analyzer engine | Có thể thêm/mất detections |
| **Rule/query pack** | Rule IDs, severity, source/sink/sanitizer models | Passive/active scan rules, add-ons | Alerts xuất hiện hoặc biến mất vì logic rule |
| **Language/framework support** | Java AST, Spring/JDBC models, generated code | Auth/API schema handling, JS/SPAs | Thay đổi semantic coverage |
| **Scanner config** | Include/exclude, taint mode, thresholds | Context, users, scan policy, attack strength | Scope và mức test khác |
| **Input revision/build** | Commit, dependencies, generated sources | Deployed image, environment config | Không còn so cùng target |
| **Credentials** | SCM/hosted integration token | Login, OAuth, cookies, test user roles | Coverage hoặc quyền thay đổi |
| **Post-processing** | SARIF normalization, fingerprinting, severity mapping | Dedup, alert IDs, report conversion | Dashboard count đổi dù finding giống |
| **Infrastructure** | Runner RAM, timeouts, cache | Network, proxy, WAF, rate limits | Partial scans hoặc artifacts lỗi |

### 3.1. Một biến phải có provenance riêng

~~~yaml
# Manifest minh họa để đối chiếu; không phải config scanner.
comparison_manifest:
  source_commit: LAB-SOURCE-R42
  target_image: LAB-IMAGE-R42
  scanner_engine:
    old: approved-version-A
    new: approved-version-B
  rule_pack:
    old: rules-revision-A
    new: rules-revision-B
  effective_config: verify-identical-or-document-diff
  scope: agreed-required-java-modules-and-api-routes
  environment: isolated-staging
  identity_fixtures: synthetic-A-and-B
  report_processor: normalization-version-recorded
~~~

**Thời điểm cài CLI** không đủ để biết bộ quy tắc đã được dùng: một registry reference hoặc query pack có thể được resolve lại. Ghi **hash/digest, resolved IDs và versions** của đầu vào thực khi hệ thống hỗ trợ.

## 4. Môi trường case study: hai lượt quét và một kho mã cố định

Giả sử một công ty vận hành ứng dụng Java Spring **orders-api** và **billing-api**; source revision được khóa tại **R42**, staging image **IMG-R42**. CI đã có Semgrep và CodeQL, ZAP chỉ chạy ở môi trường staging tách biệt.

~~~text
Trusted source commit R42
  orders-api/
    OrdersController.java
    OrderRepository.java
    OrderSecurityConfig.java
  billing-api/
    BillingController.java
    PaymentValidator.java
  shared/
    AuthHelpers.java
    QueryBuilders.java

SAST:
  Semgrep + CodeQL -> normalized SARIF/results

DAST (authorized staging only):
  ZAP -> orders/billing API endpoints, test identities

Evidence:
  old run A -> old baseline
  new run B -> upgraded detections
  compare -> correlation + triage + gate decision
~~~

### 4.1. Điều kiện đóng băng bài thử

- Cùng **source revision R42**; không trộn fix commits giữa hai lần.
- Với DAST, cùng **deployed image IMG-R42**, fixtures và API contracts.
- Cùng **required path/route list** và exclusions hoặc ghi thay đổi có kiểm soát.
- Cùng **actor, role, tenant**, auth coverage và request budget nếu phép đo có thể so.
- Ghi **scanner/ruleset/config/report normalization** của mỗi lần.
- Có **scan-health proof**, không chỉ file report.

Nếu những điều kiện này không giữ được, nhóm phải ghi **non-equivalent comparisons**, tách phần khác biệt do phạm vi hoặc source thay đổi trước khi đánh giá lỗ hổng.

## 5. Bộ số liệu trước và sau nâng cấp: đọc chênh lệch đúng cách

Giả sử dashboard xuất số lượng **raw observations** trên source R42:

| Chỉ số | Lượt A: scanner cũ | Lượt B: scanner mới | Chênh lệch |
| --- | ---: | ---: | ---: |
| Raw observations | **84** | **103** | **+19** |
| Cùng identity theo cách match ban đầu | 68 | 68 | — |
| Chỉ thấy ở lượt A theo fingerprint ban đầu | 16 | 0 | — |
| Chỉ thấy ở lượt B theo fingerprint ban đầu | 0 | 35 | — |

Các số trên **là dữ liệu hư cấu**, không phải kết quả thực nghiệm một scanner. Có thể kiểm số học:

~~~text
Old count = 68 matched + 16 old-only = 84
New count = 68 matched + 35 new-only = 103
Net delta = 35 - 16 = +19
~~~

**Không được kết luận “có 35 vulnerabilities mới”**. Hai sets được tính theo cách tạo identity của report processor; khi rule ID, fingerprint hoặc vị trí dòng đổi, cùng một vấn đề có thể chuyển từ matched sang new-only/old-only.

### 5.1. Câu hỏi đầu tiên cần gửi cho CI owner

1. Source commit của cả hai run có đúng là **R42** không?
2. Bản nâng cấp đã thay **engine, ruleset/query pack, config, schema hoặc dedup logic** nào?
3. Có **required modules** bị bỏ qua hoặc mới được thêm vào không?
4. Tất cả rule/query IDs của hai lần có chạy thành công?
5. Những “new alerts” có thật là **new source/sink paths** hay chỉ **đổi identity**?
6. Những “disappeared alerts” có phải **được sửa**, bị suppress hay mất do scan failure?

Chỉ khi có câu trả lời từ **manifest, diagnostics, rule diff và code review**, nhóm mới có cơ sở cập nhật baseline.

## 6. Reconcile số lượng sau khi chuẩn hóa identity

Trong 16 old-only và 35 new-only, reviewer phát hiện **6 pairs** biểu thị **cùng issue** nhưng đổi **rule ID hoặc fingerprint format**. Sau khi mapping:

~~~text
Initial unchanged identities:         68
Old-only:                            16
New-only:                            35

Equivalent pairs after review:        6 old <-> 6 new
Canonical unchanged instances:       68 + 6 = 74
Remaining old-only:                  16 - 6 = 10
Remaining new-only:                  35 - 6 = 29

Reconciled old raw count:            74 + 10 = 84
Reconciled new raw count:            74 + 29 = 103
Reconciled net:                      29 - 10 = +19
~~~

**Identity mapping không làm thay đổi tổng raw alerts**, mà thay đổi cách hiểu mối liên hệ giữa hai reports. Những pairs bị đổi tên không phải “vulnerabilities mới và cũ độc lập”.

### 6.1. Phân rã 29 new-only và 10 old-only còn lại

| Nhóm giả định sau phân tích | Số observation | Phân loại | Việc cần làm |
| --- | ---: | --- | --- |
| New queries/rules được bật | 11 mới | Detection policy change | Triage TP/FP, ghi rule provenance |
| Engine/dataflow phát hiện thêm paths | 9 mới | Improved detection candidate | Đọc source→sink và asset impact |
| New path/modules được phân tích | 7 mới | Scope coverage change | So inventory, có/không nằm trong planned upgrade |
| Report processor tách đôi một occurrence | 2 mới | Deduplication artifact | Sửa mapping, không tự tính 2 bugs |
| Old rules bị bỏ hoặc giảm nhiễu theo policy | 4 biến mất | Rule behavior change | Xác nhận chưa ẩn confirmed risk |
| Required paths bị exclude sau nâng cấp | 3 biến mất | **Coverage regression** | HOLD, khôi phục phạm vi |
| Parser/timeouts làm mất phân tích | 3 biến mất | **Scan health regression** | HOLD, fix parser/runner |
| **Tổng** | **29 mới, 10 biến mất** | Nhiều nguyên nhân | Không suy từ một số delta |

Bảng trên phân nhóm **theo nguyên nhân chính của từng observation cho mục đích học tập**. Trong vận hành thật, một alert có thể vừa đổi rule ID vừa thay code location; cần **record nhiều nhãn nguyên nhân** thay vì ép một taxonomy nếu không có bằng chứng.

### 6.2. Kết luận đúng lúc này

**Không đủ dữ liệu để công bố số lỗ hổng tăng hay giảm.** Có ít nhất **6 observations cũ bị mất do coverage/scan-health regression**, nên lượt B chưa đủ điều kiện làm mốc an toàn. Đồng thời 20 observations trong nhóm rules mới/engine mới (**11 + 9**) đáng được triage vì có thể chỉ ra lỗi tồn tại từ trước.

Không được xóa 20 cảnh báo chỉ vì “đến từ upgrade”, cũng không được coi 6 mất tích là **fixed**. Đó là hai hướng điều tra độc lập.

## 7. Thiết kế phép thử đối chứng khi có nhiều biến thay đổi

Trong môi trường production CI, có khi engine và query pack được nâng cùng lúc. Để biết nguyên nhân, tốt nhất chạy các **tổ hợp có kiểm soát**, miễn là tool/pack tương thích. Nếu không tương thích thì ghi giới hạn thay vì cưỡng ép một tổ hợp sai.

| Lượt | Source | Engine | Rules/query pack | Scope/config | Mục đích |
| --- | --- | --- | --- | --- | --- |
| **A** | R42 | E-old | P-old | C-old | Baseline ban đầu |
| **B** | R42 | E-new | P-new | C-new | Thay đổi thực tế |
| **C** | R42 | E-new | P-old *nếu tương thích* | C-old | Cô lập tác động engine |
| **D** | R42 | E-old *nếu tương thích* | P-new | C-old | Cô lập tác động pack |
| **E** | R42 | E-new | P-new | C-old | Cô lập thay đổi config/scope |

### 7.1. Khi nào không thể làm đối chứng đầy đủ?

- Query pack mới yêu cầu engine tối thiểu; **E-old + P-new** không chạy hợp lệ.
- API scanning add-on mới phụ thuộc core ZAP mới.
- Java parser mới hỗ trợ syntax mà engine cũ không hiểu.
- Auth setup phụ thuộc browser hoặc IdP integration đã đổi.

Khi không chạy được tổ hợp, ghi **NOT_COMPARABLE**, dùng **rule diff, tool changelog nội bộ, kiểm source thủ công và canary tests**. Không xem một run lỗi do incompatibility là “0 findings”.

### 7.2. Không làm giảm phạm vi để chạy nhanh

Nếu run B quá chậm và người thực hiện bỏ `billing-api` để đủ ngân sách, B không còn tương đương A. Có thể dùng **sample canary project** hoặc CI batch có kế hoạch, nhưng phải ghi coverage thay đổi, và **không thay đổi required security gate** cho các services chưa được phân tích.

## 8. Ngăn source-code change gây nhiễu cho phép đo upgrade

Trong tuần release, branch chính tiếp tục nhận PR. Nếu lượt A chạy R41 và lượt B chạy R42, một alert mới có thể do **code mới**, không phải engine mới. Phải tách hai yếu tố:

~~~text
Question A: Same code, different scanner?
  Scan R42 with old and new scanners.

Question B: Same scanner, different code?
  Scan R41 and R42 with the pinned scanner/config.

Question C: Both changed?
  Do not attribute every difference to either one.
  Require a controlled comparison or mark uncertain.
~~~

### 8.1. Ma trận hai chiều

| | Scanner cũ | Scanner mới |
| --- | --- | --- |
| **Source R41** | A1 | A2 |
| **Source R42** | B1 | B2 |

So **A1→A2** để tìm tác động scanner trên R41; **B1→B2** trên R42. So **A1→B1** để thấy code change dưới scanner cũ; **A2→B2** dưới scanner mới. Chỉ suy nhân quả khi các cấu hình và điều kiện khác được kiểm.

### 8.2. Baseline PR cần ràng buộc vào commit

Một quality gate không nên dùng SARIF của **R41** như tình trạng cuối cho PR head **R42** sau force-push. Ghi source SHA, ruleset/config digest, run ID và timestamp; thiếu hoặc stale evidence phải chuyển **HOLD**, không coi result cũ là pass.

## 9. Semgrep: engine, ruleset và phạm vi có thể đổi độc lập

Trong lần nâng cấp Semgrep, phân biệt ít nhất ba thành phần: **phiên bản CLI/engine**, **nội dung rules đã resolve** và **effective scan configuration**. Một CLI mới không mặc nhiên là một bộ quy tắc mới; ngược lại, cùng CLI nhưng ruleset cập nhật cũng có thể thay đổi nhiều alerts.

### 9.1. Các nguyên nhân tăng số findings

- **Pattern matching/AST parsing** được cải thiện, rule trước đây không match đúng code Java.
- **Rule mới** được thêm vào cấu hình, ví dụ kiểm injection/secret/configurations trước đây không có.
- **Taint model** nhận diện thêm source hoặc sink qua Spring/JDBC wrapper.
- **Default ignore hoặc include behavior** làm nhiều tệp được scan hơn.
- Một rule được **tách thành nhiều rule IDs** để phân loại chi tiết hơn.
- Công cụ **bỏ suppression/dedup trước đây** hoặc thay vị trí gắn result.

### 9.2. Các nguyên nhân làm cảnh báo giảm

- Rule bị **loại hoặc đổi default profile**.
- Parser hoặc engine thay đổi khiến một pattern không còn match; có thể là fix FP hoặc detector regression.
- File bị exclude do thay `.semgrepignore`, `.gitignore`, target path hoặc file-size threshold.
- Scanner bị timeout hay parse fail trên một module quan trọng.
- Severity/filter mới ẩn một loại results khỏi dashboard mà **raw report vẫn có**.
- Đổi rule ID làm dashboard mất mối liên hệ tới finding cũ.

**Không xác định “improvement” chỉ bằng việc số alerts giảm**. Cần đọc ruleset diff và chứng minh detector vẫn hoạt động trên **positive fixtures**.

### 9.3. Mẫu lệnh chạy đối chứng local, không truy cập môi trường thật

~~~powershell
# Chạy trong repository synthetic đã được phép.
# Mỗi run dùng executable/venv hoặc container image được team pin riêng.
semgrep --version

# Chọn đúng CLI/version và ruleset đã kiểm, chỉ quét source lab.
semgrep scan `
  --config .\rules\approved-local.yml `
  --metrics=off `
  --json `
  --output .\reports\semgrep-compare.json `
  .\src\main\java

$scanExit = $LASTEXITCODE
Write-Output "Semgrep process exit: $scanExit"
~~~

Lệnh là **ví dụ cho các phiên bản có hỗ trợ flags trên**; cần đối chiếu `semgrep scan --help` của version thực. Cần bảo đảm file rules và output paths **đã được chủ lab tạo/duyệt**; đoạn code không phải một pipeline có thể chạy nguyên xi trong mọi repo.

### 9.4. Những thứ phải đối chiếu khi Semgrep thay version

| Nhóm kiểm | Evidence |
| --- | --- |
| CLI/engine | Executable version, image digest |
| Rules | Config file digest, resolved rule IDs và revision |
| Scope | Required Java files, ignored/skipped paths, exclusions |
| Health | Parser errors, timeouts, exit/report validity |
| Raw results | Rule ID, path, start/end, message, severity, metadata |
| Triage | Source/sink/caller/guard, reviewer disposition |
| Fingerprint | Report identity mapping version và normalized path |

Một report `results: []` chỉ có ý nghĩa khi scanner **đã phân tích đủ required source và rule selection**. Không dùng nó để nói tất cả injection, authorization hay crypto bugs đã được loại bỏ.

## 10. CodeQL: nâng CLI khác nâng query pack hoặc database extraction

CodeQL có ít nhất các lớp có thể thay đổi: **CLI version**, **database extraction**, **query pack/suite**, **model của framework/libraries**, và cách xuất **SARIF**. Các lớp này có thể thay đổi số lượng và đường đi phát hiện độc lập.

### 10.1. Vì sao query pack mới báo thêm?

Một query Java security cải thiện modeling của controller/DAO có thể tìm thấy đường:

~~~text
@RequestParam category            [HTTP source]
  -> QueryFilter.of(category)     [custom wrapper]
  -> ReportBuilder.buildSql(...)  [string construction]
  -> JdbcTemplate.query(...)      [SQL sink]
~~~

Nếu code R42 **không đổi**, đây là một **newly detected pre-existing issue candidate**, không phải chứng cứ rằng developer vừa đưa lỗ hổng vào. Để confirmed cần code review theo source và sink thật, đường sanitizer/validation và khả năng hiện diện trong build.

### 10.2. Vì sao query pack mới báo ít hơn?

- Query trước đây quá rộng đã được cải thiện và giảm FP.
- Rule/query ID được **rename hoặc deprecate**, mapping của dashboard chưa cập nhật.
- Thay query suite từ full security sang một subset nhỏ hơn.
- Database extraction thiếu modules do build tool hoặc dependency changes.
- Có lỗi query execution/pack resolution nhưng report processor vẫn tạo artifact.
- Framework/source models thay đổi, tạo false negative cần điều tra.

### 10.3. Kiểm database/pack trước khi dùng counts

~~~yaml
# Record vận hành giả định, không phải CodeQL CLI schema.
codeql_run:
  source_commit: R42
  language: java
  cli_version: captured
  database_id: recorded
  extraction_health: verify_required_modules
  query_pack_versions: record_resolved_versions
  selected_query_ids: record_resolved_set
  analysis_errors: record_count_and_impact
  sarif_output: restricted-evidence-reference
  ruleset_equivalence: unknown_until_checked
~~~

Không chạy một query suite chưa được verify rồi so báo cáo của nó với bộ query khác như một phép đo thuần về engine. Nếu query pack mới yêu cầu CLI mới, ghi **compatibility boundary**, không ép run không tương thích thành “control”.

### 10.4. SARIF và tool identity

SARIF có thể chứa **rule IDs, result locations, partial fingerprints, code flows** tùy công cụ/phiên bản. Cách hiển thị **fingerprint hoặc rule identity** còn phụ thuộc platform import. Không mặc định `partialFingerprints` luôn có, ổn định giữa các engine, hay có thể dùng làm khóa nhận dạng duy nhất.

**Bằng chứng tốt:** SARIF gốc được bảo vệ + source/query manifest + normalization script/version + reviewer mapping. Một biến động ở code-flow display không nhất thiết là một vulnerability mới nếu source–sink và guard vẫn là cùng root cause.

## 11. OWASP ZAP: active/passive rules, add-ons và authenticated coverage

DAST khác SAST vì phụ thuộc **ứng dụng đang chạy, session, route, request state, network và scan policy**. Nâng phiên bản ZAP hoặc add-ons có thể tăng alert count, nhưng nếu crawler hoặc auth setup thay đổi, không thể quy tất cả cho scan rules.

### 11.1. Các nguyên nhân biến động phổ biến

| Thay đổi | Biểu hiện | Cách xác minh |
| --- | --- | --- |
| Passive rule/add-on mới | Alert trên response cũ | So rule ID/version và response evidence |
| Active scan policy đổi | Một số loại issue mới được thử | Kiểm approved policy, strength/threshold |
| Spider/AJAX spider xử lý route tốt hơn | Thêm URLs/operations trong scope | So crawled route coverage |
| Authentication setup được sửa | Có dữ liệu protected API thay login page | Positive auth controls và business fields |
| Test account role đổi | Nhìn thấy thêm/bớt endpoints | So identity/role/tenant |
| Session timeout giữa scan | Rất nhiều 401/302/login HTML | Ghi auth health, không đếm là negative tests |
| API schema/import đổi | Phát hiện thêm operations | So OpenAPI/GraphQL input version |
| WAF/rate limit can thiệp | 403/429/5xx thay đổi | Kiểm trace IDs, quota và gateway behavior |
| ZAP report formatter/dedup đổi | Alert count đổi nhưng traffic tương tự | So raw alert/URI/rule identities |

### 11.2. Ma trận auth cần ổn định trước khi so

| Positive/negative control | Kỳ vọng |
| --- | --- |
| `/lab/me` với user A | Xác nhận A, tenant/role đúng |
| `/lab/me` với user B | Xác nhận B, session còn hạn |
| B đọc object B1 | Business JSON đúng dữ liệu B1 |
| B thử đọc A1 (nếu được cấp phép) | Không lộ private fields của A1 |
| Logout/expired session | Auth behavior đúng, không dùng làm proof BOLA |

Nếu B không đọc được B1 do session hết hạn, một response 403 khi B đọc A1 **chưa xác minh object authorization**. Không lấy số alerts/response của lượt ZAP mới để bảo đảm tăng detection nếu auth/setup đã không đạt.

### 11.3. Passive và active không tương đương

**Passive scanning** quan sát traffic được proxy/crawler tạo và áp rules lên response; **active scanning** chủ động gửi các requests để thử behaviors và có thể gây tác động. Một baseline passive-only không thể so trực tiếp với active scan về số alert. Active chỉ được thực hiện với **authorization rõ, sandbox synthetic, allowed operations, request quota và stop conditions**.

### 11.4. DAST coverage metric cần đọc cùng alert count

~~~text
Old ZAP run:
  authenticated business endpoints reached: 15
  eligible routes in approved scope:        30
  alerts:                                    6

New ZAP run:
  authenticated business endpoints reached: 28
  eligible routes in approved scope:        30
  alerts:                                   14

Question:
  Are 8 more alerts new vulnerabilities?

Answer:
  Not enough information. Coverage rose substantially.
  Compare route/rule/identity/evidence per finding.
~~~

Số liệu là **giả định**; không coi `15/30` hay `28/30` là tỷ lệ coverage đầy đủ nếu có operations phức tạp, permissions, GraphQL fields hoặc WebSocket messages không được thống kê.

## 12. Một vụ “tăng cảnh báo” thực ra là crawler đăng nhập thành công

Giả sử ZAP phiên cũ do lỗi test login chỉ scan public homepage, phần lớn protected routes trả HTML login. Sau khi nâng add-on và sửa auth config, phiên mới crawl được **orders**, **billing** và **account** API.

### 12.1. Điều gì đúng?

- Scanner mới có thể có **runtime coverage tốt hơn**.
- Findings mới có thể là các vấn đề **đã tồn tại từ lâu** nhưng trước đây không được quan sát.
- Baseline cũ bị đánh dấu **incomplete authenticated coverage**, không còn phù hợp để ước lượng toàn bộ app.
- Cần triage các findings mới theo **policy và business impact**, không dismiss hàng loạt.

### 12.2. Điều gì sai?

- Kết luận “bản release tuần này gây ra 8 lỗ hổng mới” khi deployed image không đổi.
- Ghi “8 false positives do upgrade” không đọc response.
- Reset baseline để biến toàn bộ alerts thành “old issues” không có owner/SLA.
- Cho CI PASS vì old baseline đang có ít alerts hơn.

### 12.3. Xác minh đúng một alert

~~~text
Observation:
  A ZAP rule reports sensitive response information.

Required context:
  correct staging image IMG-R42
  valid synthetic identity + role
  allowed endpoint and operation
  business JSON rather than login page
  response fields actually sensitive under policy
  cache and gateway behavior understood
  redacted evidence + owner

Disposition:
  TP / FP / NEEDS_VERIFICATION with rationale.
~~~

**Không tự gọi một warning “đã khai thác thành công”** nếu chưa có hành vi sai security property được xác minh. Cần tách **rule observation** khỏi **runtime exploit proof**, nhất là các loại authorization, CSRF, XSS và SQL injection.

## 13. Finding identity: vì sao rule ID và fingerprint có thể thay đổi?

Một scanner report có thể chứa **rule ID, file path, line/column, message, fingerprint và metadata**. Nhưng các thuộc tính này có thể thay đổi khi nâng phiên bản mà **root cause của code không đổi**.

### 13.1. Ví dụ đổi định danh

~~~text
Before:
  Rule: java.lang.security.audit.sql-string-concatenation
  File: orders-api/src/main/java/lab/OrdersController.java
  Line: 41
  Fingerprint: OLD-74F (synthetic)

After:
  Rule: java.spring.security.sql-injection
  File: orders-api/src/main/java/lab/OrdersController.java
  Line: 44
  Fingerprint: NEW-893 (synthetic)

Reviewed source:
  Same HTTP category -> SQL construction -> JDBC sink.
  No source revision change.
~~~

Nếu dashboard chỉ match theo `ruleId+line+fingerprint`, nó có thể báo **một finding cũ biến mất** và **một finding mới xuất hiện**. Việc review để ghép equivalence không chứng minh SQL issue đã sửa; chỉ sửa **liên kết định danh** giữa hai observations.

### 13.2. Khóa định danh nhiều chiều

| Thành phần | Lợi ích | Hạn chế |
| --- | --- | --- |
| Rule/query ID | Nêu detector nào báo | Có thể rename/split/merge |
| Repository + relative path | Xác định component | File có thể move/rename |
| Source commit | Chốt nội dung | Không map tự động qua revisions |
| Line/column | Giúp mở code | Dễ lệch khi thêm imports |
| Source and sink | Xác định security path | Một detector có thể thiếu taint path |
| HTTP operation/actor/tenant | Ngữ cảnh DAST | Auth/role/route có thể thay |
| Fingerprint | Hữu ích cho automation | Thuật toán/đầu vào có thể đổi |
| Canonical root-cause ID | Quản trị remediation | Cần review và rule mapping |

**Không có một khóa luôn đúng**. Nếu hai findings tương tự nhưng nằm ở **hai tenants/services khác nhau**, không tự gộp; nếu một fix ở shared helper sửa cả hai paths, vẫn phải lưu **affected operations** để regression kiểm đủ.

## 14. Đối sánh trước–sau theo nhiều tầng

Nên dùng một quy trình có **candidate matching** tự động, sau đó reviewer xác nhận các trường hợp nguy cơ cao hoặc không chắc chắn. Không dùng thuật toán khớp gần đúng như căn cứ duy nhất để xóa/suppress findings.

### 14.1. Thứ tự đề xuất

~~~mermaid
flowchart TD
  A["Load before/after reports + manifests"] --> B{"Cả hai scan hợp lệ?"}
  B -->|Không| X["HOLD; fix health/coverage before comparing"]
  B -->|Có| C["Normalize paths, source and rule metadata"]
  C --> D["Exact identity matches"]
  D --> E["Map reviewed rule ID renames"]
  E --> F["Compare root-cause/source-sink or endpoint evidence"]
  F --> G{"Confidence đủ?"}
  G -->|Không| H["Human review; retain both observations"]
  G -->|Có| I["Record canonical link and reasoning"]
  H --> J["Classify remaining new/vanished results"]
  I --> J
  J --> K["Triage security impact and baseline decision"]
~~~

### 14.2. Pseudocode cho correlation có kiểm chứng

~~~text
for each old_observation:
    compare with new observations on same approved source/image
    if stable exact fingerprint and rule identity:
        label POSSIBLE_STABLE
    else if reviewed rule-ID mapping and same root-cause path:
        label REIDENTIFIED
    else:
        label UNMATCHED_OLD

for each remaining new_observation:
    label UNMATCHED_NEW

for each ambiguous or high-impact mapping:
    require independent review
    keep both original evidence references

do not auto-close unmatched old as FIXED
do not auto-accept unmatched new as LEGACY
~~~

Đây là **giả mã quy trình**, không phải đoạn script để import SARIF trực tiếp. Format và semantics fingerprints khác nhau theo tools/report versions; không nên khẳng định một field cụ thể luôn có trong mọi SARIF hoặc ZAP report.

### 14.3. Ba trường hợp khó

**Rule split:** một query cũ thành hai query mới. Một observation cũ có thể map tới hai observations mới; phải kiểm chúng là **hai sink/affected paths riêng** hay cùng root cause.

**Rule merge:** hai alerts cũ gộp thành một rule mới. Cần kiểm có mất **một affected asset** không, không đơn thuần lấy số mới ít hơn.

**File move/refactor:** relative path và line đổi dù behavior không đổi. Dựa vào **source method/call path, commit diff và review**; không dùng path similarity duy nhất.

## 15. Lưu ledger các biến động thay vì một delta tổng

Một **delta ledger** nên có record theo observation hoặc canonical finding với nguyên nhân và owner.

### 15.1. Ví dụ ledger

| Record | Old | New | Delta category | Reviewer action |
| --- | --- | --- | --- | --- |
| `OBS-001` | Rule A, path P | Rule B, path P | REIDENTIFIED | Map ID, giữ canonical |
| `OBS-002` | Không có | Query mới, path Q | NEWLY_DETECTED | Review source/sink |
| `OBS-003` | Rule A, path R | Không có | MISSING_PATH | HOLD, restore scan |
| `OBS-004` | Two rules on same sink | One normalized result | DEDUP_CHANGED | Verify affected paths |
| `OBS-005` | Có alert trên static string | Không còn | RULE_TIGHTENED | Kiểm FP và negative fixture |
| `OBS-006` | Không crawl API order | Alert trên authenticated route | COVERAGE_GAINED | Tri­age new exposed behavior |

### 15.2. Record JSON giả định

~~~json
{
  "changeId": "UPG-LAB-002",
  "oldObservation": "OBS-001-A",
  "newObservation": "OBS-001-B",
  "category": "REIDENTIFIED",
  "reason": "rule identifier changed; same source-to-sink path",
  "canonicalFinding": "SEC-ORDERS-017",
  "sourceRevision": "R42",
  "confidence": "reviewed",
  "reviewer": "assigned-appsec-lab",
  "evidenceRefs": ["old-report-id", "new-report-id"]
}
~~~

Giữ **raw report IDs**, không paste secrets hoặc toàn source vào ledger. Một quyết định được review vẫn có thể cần mở lại nếu **library source model, business context hoặc target environment** đổi.

### 15.3. Taxonomy vận hành

| Nhãn | Ý nghĩa | Ảnh hưởng baseline |
| --- | --- | --- |
| **UNCHANGED** | Cùng root cause và observation tương đương | Carry forward có proof |
| **REIDENTIFIED** | Rule/fingerprint/path identifier đổi | Migrate ID có linkage |
| **NEWLY_DETECTED** | R42 đã có code đó nhưng detector cũ không phát hiện | Triage và lập owner/SLA |
| **NEW_CODE_REGRESSION** | Chỉ khi source revision thực sự đổi | Xử lý theo new-code gate |
| **COVERAGE_GAINED** | Mới phân tích route/file đã tồn tại | Triage, không gọi code regression |
| **COVERAGE_LOST** | Required path bị bỏ qua | HOLD scan health |
| **RULE_REMOVED** | Detector không còn trong policy | Xác minh chính sách và finding continuity |
| **RULE_TIGHTENED** | Detector giảm nhiễu | Dùng positive/negative fixture để kiểm |
| **DUPLICATE_CHANGED** | Mapping/gộp khác | Review canonical links |
| **INCONCLUSIVE** | Chưa xác định nguyên nhân | Giữ owner, không auto-close |

## 16. SARIF/JSON import và tác động của report processor

Nâng scanner chưa chắc đổi số alerts thực; **đổi cách import** cũng có thể làm dashboard tăng. SARIF có thể có nhiều runs, rules và results, còn JSON của scanner khác có schema riêng. **Report processor** chịu trách nhiệm normalize IDs, severity, paths và duplicates, nên cần được version như một thành phần của pipeline.

### 16.1. Các kiểu sai lệch thường thấy

- Một SARIF chứa nhiều **runs** bị import hai lần.
- Nhiều tools cùng đẩy vào một project nhưng logic dedup chưa biết cùng root cause.
- Processor đổi cách **normalize path** từ absolute sang relative, khiến fingerprint khác.
- Severity mapping đổi, dashboard mặc định chỉ lọc **high/critical**, làm số liệu giảm.
- Rule ID rename khiến tool tự tạo một issue mới dù có issue cũ được reviewer xử lý.
- Processor quên ghi **source commit** khiến results cũ gắn với PR head mới.
- Report bị truncate nhưng processor vẫn tạo “success” nếu JSON có cấu trúc hợp lệ.

### 16.2. Kiểm report validity

~~~text
VALID_REPORT requires:
  file readable and schema/format supported
  correct tool/run provenance
  correct source revision and target scope
  complete required rules and modules
  no unresolved errors affecting required analysis
  import/dedup version recorded

VALID_REPORT does NOT automatically mean:
  zero vulnerabilities
  every vulnerability is confirmed
  dashboard count is comparable with old run
~~~

### 16.3. Bảo vệ tính toàn vẹn và nguồn gốc

Lưu **hash của original raw report**, **hash của normalized report**, config/dedup version và kết quả correlation review. Nếu report chứa source snippets, credentials hay HTTP sessions, dùng **artifact store theo project, encryption, access control và redaction khi chia sẻ**. Không làm mất raw evidence đang cần kiểm toán hoặc incident hold chỉ để dashboard ổn định.

## 17. Khi nào baseline cần được migrate?

**Baseline migration** là chuyển mốc so sánh để tool/version mới có thể tiếp tục theo dõi **các vấn đề đã biết** mà không biến mọi thay đổi định danh thành “new code vulnerability” hoặc biến finding chưa sửa thành “resolved”. Nó là một **controlled change**, không phải thao tác xóa report cũ rồi ghi lại trạng thái sạch.

### 17.1. Ba chiến lược

| Chiến lược | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Giữ baseline cũ, scanner mới shadow** | Đang điều tra delta, chưa đủ mapping | Có thêm chi phí nhưng an toàn để review |
| **Migrate canonical mapping** | Identity changes được review, scan healthy | Sai mapping có thể ẩn issue hoặc tạo duplicate |
| **Rebaseline toàn bộ trên version mới** | Thay engine/ruleset lớn, có migration plan | “Grandfather” rủi ro nếu không triage/owner/SLA |

**Rebaseline không đồng nghĩa risk acceptance.** Mỗi confirmed finding chưa được sửa phải giữ **ticket, owner, risk classification, deadline/exception** ngay cả khi được gắn nhãn pre-existing trong new-code gate.

### 17.2. Trình tự migrate khuyến nghị

1. Khóa **old report và source commit**; không sửa bản gốc để làm sạch số lượng.
2. Chạy new scanner ở **shadow mode** trên cùng input, ghi health/scope.
3. So **rule/query pack changes**, configuration, coverage và report processor.
4. Match stable observations và **review mapping** với changed IDs/fingerprints.
5. Triage **unmatched new** theo severity/impact; không bỏ qua vì “upgrade-only”.
6. Điều tra **unmatched old**: code fixed hay detector lost? Required gaps → HOLD.
7. Chỉ sau khi mapping/triage đủ, chọn **cutover** và xuất baseline mới có version.
8. Ghi **migration ledger** và liên kết old/new artifact IDs tới canonical issues.
9. Kiểm negative cases của gate trước khi dùng baseline mới cho PR.
10. Theo dõi một giai đoạn sau cutover, có rollback/hold nếu detector regression.

### 17.3. Mẫu baseline migration record

~~~yaml
# Pseudocode record, không phải API scanner.
baseline_migration:
  id: BLM-LAB-R42
  source_revision: R42
  old_run: SCAN-A
  new_run: SCAN-B
  old_engine: E-old
  new_engine: E-new
  old_ruleset: P-old
  new_ruleset: P-new
  old_result_count: 84
  new_result_count: 103
  initial_exact_matches: 68
  reviewed_reidentifications: 6
  remaining_old_only: 10
  remaining_new_only: 29
  required_coverage_regressions: 6
  status: HOLD_PENDING_COVERAGE_REPAIR
  owner: appsec-scanner-owner
  approver: security-platform-owner
  audit: retain_old_and_new_artifact_ids
~~~

Từ số liệu giả lập này, **không đủ điều kiện cutover** vì còn 6 observations mất do coverage/health. Khi đã xử lý, cần **re-run** và cập nhật counts mới, không giữ nguyên 103 như thể tương lai chắc chắn không đổi.

## 18. Tách “existing debt” và “newly detected pre-existing” trong issue tracker

Các công cụ quản lý issues có thể phân loại finding theo thời điểm **được phát hiện**. Sau upgrade, một lỗi tồn tại từ trước nhưng trước đây detector không nhận ra sẽ được tạo ticket hôm nay. Đó là **newly detected pre-existing issue**, chứ không thể gán **introduced by today's developer** nếu code không đổi.

### 18.1. Bốn mốc thời gian khác nhau

| Mốc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **First code present** | R38 | Issue xuất hiện trong source từ revision nào, nếu chứng minh được |
| **First detected** | Run B trên R42 | Lần đầu scanner báo |
| **First confirmed** | Reviewer sau run B | Lần đầu bằng chứng đủ để xác minh |
| **First remediation** | Fix commit R43 | Vấn đề bắt đầu được xử lý |

Không tự điền `introduced_revision=R38` chỉ vì code có vẻ lâu đời; cần **git history, review hoặc provenance**. Nếu chưa chắc, dùng `UNKNOWN` với người phụ trách kiểm.

### 18.2. Cách ưu tiên hợp lý

Với một issue mới được scanner phát hiện trên R42 nhưng tồn tại trong code đã lâu:

- **Không tự phạt tác giả PR hiện tại** nếu diff không tạo lỗi đó.
- **Không tự miễn trách nhiệm sửa** chỉ vì nó là legacy.
- Đánh giá **asset impact và reachability**; high-impact confirmed có thể cần chặn release theo policy.
- Gắn **owner/SLA và ticket** cho issue dù chưa nằm trên changed lines.
- Nếu có accepted risk, dùng **approval đúng thẩm quyền, scope, controls bù, expiry**.

### 18.3. Một sơ đồ đúng cho backlog

~~~text
Run B newly reports finding F.
  |
  +-- Code introduced on current PR? -> treat as new-code candidate.
  |
  +-- Code already present before PR? -> newly detected legacy candidate.
  |
  +-- Scanner changed identity of old F? -> reidentified, carry owner/history.
  |
  '-- Cannot tell? -> needs provenance review, not auto-accepted.
~~~

Tất cả nhánh đều phải kiểm **security property và impact**; nguồn gốc “cũ/mới” ảnh hưởng quy trình ưu tiên, **không quyết định lỗi có thật hay không**.

## 19. CI quality gate: scan health và finding policy là hai trục riêng

Một gate dựa trên `total_findings < 90` sẽ chặn mọi PR sau khi nâng scanner từ 84 lên 103, dù code không đổi. Nếu tự đổi threshold lên 120, lại có thể **cho qua lỗi mới nghiêm trọng**. Dùng tổng số alerts làm gate trực tiếp là một cơ chế giòn, khó giải trình và dễ bị thao túng.

### 19.1. Bốn kiểm tra độc lập

| Trục | Câu hỏi | Khi không đạt |
| --- | --- | --- |
| **Execution health** | Scanner/report/query chạy hợp lệ? | HOLD/FAIL |
| **Coverage health** | Required modules/rules/routes và auth được kiểm? | HOLD |
| **Finding policy** | Có confirmed blocking hoặc unreviewed high-impact issue? | FAIL/HOLD |
| **Baseline identity** | Correct commit/pack/config và migration approved? | HOLD/STALE |

Trong ví dụ, ngay cả nếu **103 alerts gồm nhiều FP**, lượt B vẫn bị **HOLD** vì mất required coverage. Ngược lại, nếu scanner healthy và phát hiện **một confirmed critical issue**, gate phải xử lý nó theo chính sách, không viện lý do “chỉ thêm một alert”.

### 19.2. Pseudocode quality gate

~~~yaml
# Pseudocode vận hành; không phải syntax GitHub/GitLab CI.
security_gate:
  input:
    source_commit: exact_pr_head
    expected_modules: approved_manifest
    scanner_versions: pinned_approved_versions
    rulesets: approved_resolved_digests
  validate:
    require_scan_execution_healthy: true
    require_required_scope: true
    require_valid_report_schema: true
    require_baseline_version_approved: true
    require_no_stale_results: true
  findings:
    block_confirmed_unapproved_blockers: true
    hold_unreviewed_high_impact: true
    allow_reviewed_false_positive: true
    require_valid_exception_if_applicable: true
  on_missing_or_unknown: HOLD
  decisions:
    PASSED: all_required_conditions_true
    HOLD: incomplete_evidence_or_required_review
    FAILED: unapproved_blocking_security_issue
~~~

Khi một CI platform không hỗ trợ trực tiếp các điều kiện này, phải có **trusted evaluator** kiểm reports và gate policy. Không cho PR của người cần được kiểm tự sửa evaluator, ruleset hay required status checks mà không qua approval.

### 19.3. Hai anti-patterns phổ biến

**Fail-open on upgrade:** scanner/query pack không tương thích khiến job exit nonzero, nhưng `continue-on-error` hoặc fallback báo 0 alerts → PR xanh. Phải báo **SCAN_FAILURE**, không PASS.

**Reset all as accepted:** đổi baseline rồi tự đánh dấu 35 “new” là accepted legacy để metrics đẹp. Mỗi finding cần **triage, correlation và decision/owner**; baseline migration không tự sinh risk approvals.

## 20. Rollout theo canary, shadow và cutover có điều kiện

Nâng scanner trên toàn tổ chức trong một lần có thể gây **CI queue quá tải, hàng nghìn tickets trùng, baseline drift và gián đoạn release**. Dùng rollout theo giai đoạn với điều kiện thoát rõ.

### 20.1. Giai đoạn đề xuất

1. **Preflight:** chốt compatibility, license/feature, rule/query pack, scope và nguồn tải binary đã duyệt.
2. **Local fixture tests:** chạy vulnerable/benign/negative samples để thấy detector không bỏ sót những case bắt buộc.
3. **Canary:** chọn một repo Java synthetic hoặc một service đại diện, so A/B trên cùng commit.
4. **Shadow CI:** chạy scanner mới nhưng chưa thay required check cũ; ghi mapping, triage và run costs.
5. **Review:** xác minh missing paths, new high-impact findings, FP patterns và compatibility.
6. **Cutover:** khi được duyệt, pin scanner/ruleset và baseline migration; bật required check mới.
7. **Post-cutover:** theo dõi scan health, false-negative fixtures, latency và backlog; rollback/hold khi có regression.

### 20.2. Vai trò của shadow mode

**Shadow mode** giúp nhóm xem delta mà không đột ngột thay gate; tuy nhiên **không có nghĩa bỏ qua mọi finding nghiêm trọng vừa lộ ra**. Nếu shadow scan phát hiện một vấn đề có nguy cơ lớn, phải **triage và escalation** theo chính sách hiện hành dù scanner chưa là required CI job.

### 20.3. Điều kiện cho phép cutover

- Các required source modules/DAST routes đã được phân tích **không kém baseline cũ**, hoặc ngoại lệ coverage được duyệt có kiểm bù.
- Không có **parser/query/authorization setup failures** phá vỡ các kiểm tra bắt buộc.
- Rule changes và fingerprint mappings đã có **reviewer evidence**.
- Confirmed high-risk newly detected findings có **owner, remediation hoặc exception hợp lệ**.
- Baseline migration và report processor đã được kiểm bằng **negative cases**.
- CI pin source revision, engine/ruleset, không dùng results stale.
- Có **rollback/incident runbook** và người chịu trách nhiệm cutover.

Một canary có **0 findings** nhưng thiếu controller không đáp ứng điều kiện. Một canary có nhiều findings nhưng scan healthy và được triage có thể tốt hơn cho việc ra quyết định.

## 21. Xử lý false positives và detector regressions sau nâng cấp

Một rule mới có thể báo quá rộng, nhưng cũng có thể tìm ra issue mà rules cũ đã bỏ qua. Để biết, tạo bộ **test corpus** có ground truth ở mức code và, nếu được cấp quyền, runtime behavior.

### 21.1. Positive, negative và ambiguous fixtures

~~~java
// POSITIVE FIXTURE: không triển khai ngoài repository lab cô lập.
String sql = "SELECT id FROM lab_orders WHERE category = '" + requestCategory + "'";
jdbcTemplate.query(sql, mapper);

// NEGATIVE FIXTURE: SQL value được bound.
jdbcTemplate.query(
    "SELECT id FROM lab_orders WHERE category = ?",
    mapper,
    requestCategory
);

// AMBIGUOUS FIXTURE: cần đọc wrapper trước khi triage.
SqlRequest plan = customQueryBuilder.fromCategory(requestCategory);
queryGateway.execute(plan);
~~~

**Positive** trên đây minh họa unsafe SQL construction nếu `requestCategory` thực sự không tin cậy; **negative** minh họa bind SQL value; wrapper **ambiguous** không tự được coi là TP hoặc FP. Với một rule pattern không theo dataflow, positive fixture có thể bị bỏ sót nếu phép nối xảy ra ở biến trung gian.

### 21.2. Test matrix theo engine và ruleset

| Fixture | Old scanner | New scanner | Diễn giải |
| --- | --- | --- | --- |
| SQL concat từ HTTP | Match | Match | Detection giữ nguyên |
| SQL concat qua wrapper | No match | Match | Candidate improved dataflow |
| Two constants concatenated | Match | No match | Candidate reduced FP |
| SQL bound parameter | No match | Match | Có thể là regression/FP; review rule |
| Required Spring controller | Parsed | Skipped | **Coverage regression**, không dùng new scan làm baseline |

Đây là **kỳ vọng minh họa**, không khẳng định tất cả engines/rules đều hành xử như vậy. Kết quả thực tế phải được lưu từ runner, đối chiếu AST/dataflow model và metadata.

### 21.3. Precision, recall và giới hạn đo

- **False positive** là alert cho hypothesis được bác bỏ bằng ground truth đã kiểm.
- **False negative** là một issue thực nằm trong khả năng/điều kiện mục tiêu mà detector **không phát hiện**.
- **Needs verification** là chưa có ground truth đủ; không tự gán vào FP hoặc TP.

Nếu một nhóm chỉ review alerts được scanner báo, họ khó đo **false negatives**. Cần **positive fixture suite, manual review sample, known-source patterns** và các phép kiểm được phép khác; không tuyên bố recall 100% từ report có 0 alerts.

### 21.4. Cách ứng xử khi FP mới tăng mạnh

1. Nhóm theo **rule ID, code context và root cause**, không suppress theo count.
2. Chọn mẫu **đa dạng modules và paths** để reviewer xác minh.
3. Giữ nguyên alerts có impact cao cho tới khi có evidence bác bỏ.
4. Điều chỉnh **rule/config riêng** với review, không bật broad ignore.
5. Re-test positive/negative fixtures sau khi tune.
6. Pin ruleset mới, ghi change reason và audit trước khi cắt sang gate chính.

## 22. Điều tra cảnh báo biến mất: không được tự gọi “đã sửa”

Trong 10 old-only chưa ghép được của case study, **6 observations biến mất vì coverage/scan-health regression** và 4 có thể do quy tắc ít nhiễu hơn. Hai nhóm cần xử lý khác nhau.

### 22.1. Checklist kiểm mỗi old-only observation

| Câu hỏi | Nếu câu trả lời không rõ |
| --- | --- |
| Source code có đổi không? | Kiểm exact R42 và working tree |
| File/method còn trong target? | Kiểm inventory/exclusions |
| Rule ID có bị rename/retire không? | Đọc resolved rule/query list |
| Sink/taint model có đổi không? | Review path và model |
| Parser/extraction có lỗi không? | Sửa scanner health |
| Detector có bị suppress trong baseline không? | Kiểm suppression config và reviewer |
| Report processor có lọc severity không? | Kiểm raw vs displayed results |
| Finding cũ có owner/exception không? | Giữ canonical lifecycle |

### 22.2. Ba kiểu “disappeared” khác nhau

**Disappeared because fixed:** chỉ có thể nói khi **source/build thay đổi**, fix được kiểm và scanner/test chạy lại đủ điều kiện. Với đối chứng **R42 cố định**, một disappearance không chứng minh code được sửa.

**Disappeared because detector improved:** query trước đây báo sai được chỉnh, có evidence FP/negative fixture. Có thể cập nhật disposition cho observation cụ thể mà không mất lịch sử.

**Disappeared because not scanned:** path bị ignore, timeout hay query fail. **HOLD**, khôi phục coverage và re-run. Đây không phải cải thiện bảo mật.

### 22.3. Một incident nhỏ có thể bị che bởi bảng biểu xanh

Nếu rule mới không parse được **SecurityConfiguration.java** nhưng dashboard bớt 3 alerts, mọi người có thể tưởng security debt giảm. Thực tế có thể bỏ qua **authentication/authorization config** quan trọng. Triage phải ưu tiên **mất required coverage** ngay cả khi các counts khác tốt hơn.

## 23. Bảo vệ chuỗi cung ứng của bản nâng cấp

Nâng scanner là thay đổi **công cụ chạy trong CI**, thường có khả năng đọc source, environment variables và upload reports. Vì vậy ngoài chất lượng detection, phải xét **nguồn binary/container, quyền network, dependencies, plugins/add-ons và credentials**.

### 23.1. Các kiểm soát trước khi nâng

- Chọn package/image từ **approved distribution** và xác minh checksum/signature theo policy.
- Pin **CLI/container digest**, không dùng floating `latest` cho required gates.
- Pin hoặc ghi **resolved rule/query pack/add-on versions**.
- Kiểm **compatibility** với runtime/JDK/OS và licenses/features được dùng.
- Không mở rộng quyền đọc secrets hoặc quyền network chỉ vì scanner mới yêu cầu setup khác.
- Tách **untrusted PR source** khỏi publisher có quyền upload/sign evidence.
- Kiểm scanner không tự xuất **source snippets, SARIF/HTTP captures hoặc credentials** sang provider chưa được duyệt.
- Có rollback image/version và báo cáo về **feature/default changes**.

### 23.2. Nguy cơ từ plugin/add-on

ZAP add-ons, CodeQL query packs hay Semgrep rules được chạy trong workflow cần quản lý **nguồn, version, review và cập nhật**. Một add-on mới có thể thay scan policy/crawl hoặc gửi request vượt quota; một ruleset mới có thể tạo metadata chứa source snippets nhạy cảm. Không xem “scanner chính là trusted” là lý do tự tin mọi extension được phép.

### 23.3. Không dùng rollback như cách xóa phát hiện

Nếu scanner mới tìm ra một confirmed risk trước đây bị bỏ sót, rollback engine do hiệu năng/compatibility không làm risk biến mất. Giữ ticket và remediation, dùng **manual/alternative detector** khi cần trong thời gian giải quyết vấn đề scanner.

## 24. Rollback, hold và change management

Rollback cần dựa trên **health/coverage, compatibility hoặc vận hành**, không chỉ vì dashboard báo nhiều findings. Có những tình huống phải rollback tool mới, và có tình huống phải giữ tool nhưng **chặn release để xử lý rủi ro vừa phát hiện**.

### 24.1. Bảng quyết định

| Tình huống sau nâng | Quyết định ưu tiên |
| --- | --- |
| New scanner crash trên required Java module | HOLD; fix config/rollback detector, không giả PASS |
| New rules tìm confirmed high-impact issue | Tạo remediation/escalation; không rollback để che issue |
| 100 alerts do đổi fingerprint, paths giống nhau | Migrate identity có review; không tạo 100 tickets mới |
| Runner latency tăng quá ngân sách CI | Tối ưu, canary, scale hoặc tạm giữ old required gate; báo rủi ro |
| Auth setup ZAP hỏng | Dừng/khôi phục DAST setup, không gọi 0 authenticated alerts là pass |
| Rule pack có FP hàng loạt | Tune rules có positive/negative fixtures; giữ high-risk observations |
| Cần đẩy engine mới vào một phần repos | Gắn trạng thái rollout từng project và gate owner |

### 24.2. Mẫu rollback record

~~~yaml
upgrade_rollback:
  change_id: SCANNER-UPG-LAB-042
  source_revision: R42
  reason: required_java_module_not_analyzed_after_upgrade
  affected_gate: sast-required
  action: revert_scanner_engine_to_last_verified_version
  current_findings:
    preserve_all_newly_detected_high_impact_issues: true
    do_not_auto_close_during_rollback: true
  approval:
    scanner_owner: assigned
    security_owner: assigned
  recovery:
    required_coverage: must_be_verified
    re_run_source_revision: R42
    follow_up_on_new_detector: scheduled_change_review
~~~

Các trường là **mẫu quản trị**, không phải YAML thực thi của một CI provider. Nếu scanner cũ cũng có known coverage gap, rollback chỉ là một biện pháp **khôi phục một phần**; risk owner phải cân nhắc kiểm bù thay vì coi đó là giải pháp hoàn chỉnh.

### 24.3. Khi nào phải mở incident?

Nếu nâng scanner dẫn tới **dữ liệu/quyền truy cập bị lộ, active DAST ngoài scope, customer impact hoặc mất kiểm soát access credentials**, dừng hoạt động liên quan và dùng **incident response** của tổ chức. Nếu chỉ là FP count tăng, dùng change management/triage, không mặc định gọi security incident.

## 25. Dashboard sau nâng cấp: nên theo dõi những gì?

Dashboard có thể vẫn hiển thị **raw alerts**, nhưng cần thêm các chỉ số giúp hiểu nguyên nhân chênh lệch, chất lượng scanner và kết quả triage.

### 25.1. Các chỉ số quan trọng

| Chỉ số | Ý nghĩa đúng | Không được hiểu là |
| --- | --- | --- |
| Raw observations old/new | Kích thước output theo mỗi config | Số vulnerabilities độc lập |
| **Canonical findings** | Các root causes đã liên kết | Tất cả đều confirmed |
| **Newly detected after upgrade** | Detector vừa báo trên code hiện hữu | Code vừa gây lỗi |
| **Rule identity migrations** | Các kết quả đổi ID/fingerprint | Lỗ hổng mới và cũ khác nhau |
| **Required coverage ratio** | Required files/rules/routes được phân tích | Toàn app bảo mật nếu =100% |
| **Scan execution failure rate** | Tỷ lệ runs invalid | Một finding severity |
| **Auth success in DAST** | Test identities vào được business handler | Mọi authorization được test |
| **FP rate on reviewed subset** | FP trong mẫu đã review | Recall/precision toàn repo nếu mẫu lệch |
| **Time to triage** | Mất bao lâu để có quyết định | Thời gian xử lý lỗ hổng |
| **Baseline migration backlog** | Số unmatched observations còn owner | Số issue mới thật |
| **Newly confirmed high impact** | Vấn đề vừa được phát hiện và xác minh | Toàn bộ nguy cơ còn tồn tại |
| **CI latency/timeout** | Chi phí vận hành nâng cấp | Chất lượng bảo mật |

### 25.2. Minh họa bảng số liệu

~~~text
Source: R42 (frozen)
Old raw observations:                    84
New raw observations:                   103
Initial matched identities:              68
Reviewed renamed/fingerprint mappings:   6
Canonical unchanged after mapping:      74
Old-only remaining:                     10
New-only remaining:                     29
Coverage/health-related old-only:         6
New-rule and new-engine candidates:      20
Other new-only (coverage/dedup):          9

Decision:
  HOLD baseline migration until coverage losses repaired.
  Triage 20 newly detected candidates.
  Do not infer net vulnerability count from +19 alerts.
~~~

Đây là **tập số liệu giả định nhất quán**, không thay thế evidence thực. Nếu kỳ đo có nhiều rules/paths biến đổi đồng thời, một “coverage percentage” đơn lẻ có thể che missing critical files; cần **per-module checklist**.

### 25.3. Tránh KPI gây động cơ sai

- KPI “giảm 30% alerts” có thể thúc đẩy suppress hoặc exclude bừa.
- KPI “0 new findings” có thể thưởng cho việc không bật rule mới.
- KPI “mọi run successful” có thể che `continue-on-error`.
- KPI “tăng detection 50%” có thể thưởng cho duplicates và FP.
- KPI “100% triaged” có thể đạt bằng auto-close mà không review evidence.

Ưu tiên **số vấn đề confirmed đã được xử lý**, **coverage hợp lệ**, **thời gian triage** và **quản trị exception**, thay vì làm đẹp raw counts.

## 26. Giao tiếp với developer, AppSec, release manager và lãnh đạo

Một bản nâng cấp scanner có thể gây lo ngại vì PR bị chặn hoặc bảng điều khiển tăng màu đỏ. Báo cáo nên **nêu đúng điều đã biết, điều chưa biết và hành động cụ thể**, không tuyên bố số lỗ hổng tăng 19 hoặc “false alarm” khi chưa có bằng chứng.

### 26.1. Báo cáo kỹ thuật cho AppSec

~~~text
Change: Scanner upgrade evaluation on frozen R42.
Old/new raw observations: 84 / 103.
Identity continuity: 68 exact + 6 reviewed remaps.
Remaining delta: 29 new-only, 10 old-only.
New-only: 11 from new rules, 9 engine candidates,
          7 gained coverage, 2 report dedup artifacts.
Old-only: 4 rule changes, 3 lost paths, 3 parser/timeouts.
Critical blocker: 6 observations missing due to scan health.
Action: restore coverage, rerun; triage new source-level candidates.
Current decision: HOLD baseline cutover.
~~~

### 26.2. Báo cáo ngắn cho release manager

> Lượt quét mới xuất thêm 19 cảnh báo thô trên cùng source revision, nhưng hiện chưa có cơ sở nói ứng dụng vừa tạo thêm 19 lỗ hổng. Nhóm đã phát hiện một vấn đề **mất phạm vi quét**, nên baseline mới **chưa đủ điều kiện trở thành required gate**. Scanner cũ đã được kiểm tiếp tục phục vụ luồng phát hành theo policy hiện hành; các phát hiện mới có mức tác động cao được AppSec triage riêng. Khi khôi phục coverage và xác minh mapping, nhóm sẽ đề xuất cutover hoặc rollback có phê duyệt.

### 26.3. Không che rủi ro vì rollout đang shadow

Nếu trong 20 candidates có một **confirmed issue ảnh hưởng dữ liệu khách hàng hoặc tenant isolation**, cần báo đúng owner và xử lý theo quy trình risk. “Chúng tôi mới chỉ thử scanner” không phải lý do bỏ qua một lỗ hổng đã được xác minh.

### 26.4. Những thông tin không nên công khai

Không gửi raw SARIF chứa mã nguồn/private paths, authenticated HAR, API tokens hoặc URLs nội bộ cho kênh rộng chỉ để giải thích delta. Dùng **redacted summary** và link tới evidence store có ACL, retention và audit phù hợp.

## 27. Runbook nâng scanner từ chuẩn bị đến hậu kiểm

### 27.1. Preflight

1. Có **change owner, security reviewer, release owner** và phạm vi rollout.
2. Chốt version/compatibility của **engine, rules/query packs, add-ons**.
3. Kiểm nguồn package/image, pin digest và quyền credentials.
4. Xác định **frozen source revisions** và approved DAST targets.
5. Lập inventory **required files/languages/modules/routes/identities**.
6. Lưu baseline old report, config, ruleset IDs và hash.
7. Thiết kế **test fixtures** positive, negative, custom wrapper và known FP.
8. Xác định tiêu chí rollback/hold và thời hạn triage backlog.

### 27.2. Controlled comparison

1. Chạy A (old) và B (new) trên cùng source/build.
2. Kiểm output validity, scanner errors và skip diagnostics.
3. So **effective scope** với inventory, không chỉ file counts.
4. Phân tích rule/query IDs, resolved pack versions và default config diff.
5. Đối sánh exact identity, reviewed ID renames và source–sink paths.
6. Phân loại remaining new-only/old-only; tạo delta ledger.
7. Kiểm FP/TP candidates và severity changes theo code/policy.
8. Xác định có **coverage regressions, stale results hoặc auth failures** không.

### 27.3. Decision và rollout

1. **HOLD** nếu required coverage hoặc execution không đạt.
2. **Triage** newly detected high-impact issues, không suppress hàng loạt.
3. Quyết định baseline migration theo canonical findings, có reviewer.
4. Chạy canary và shadow CI, đo scan health, performance và stability.
5. Kiểm negative gate cases: scanner fail, missing module, expired session, stale SHA.
6. Security/platform owner phê duyệt cutover hoặc rollback theo policy.
7. Lưu change record, report digests, reviewed mapping và owner.
8. Theo dõi hậu kiểm và mở lại nếu findings/coverage drift bất thường.

### 27.4. Ma trận trách nhiệm

| Việc | Dev team | AppSec | CI/platform | Release/risk owner |
| --- | --- | --- | --- | --- |
| Freeze source revision | R | C | C | I |
| Pin engine/rule pack | C | A/C | R | I |
| Scan-health và coverage | C | A | R | I |
| Correlation/FP review | C | A/R | C | I |
| Remediation finding mới | R/A | C | I | C |
| Baseline migration approval | C | A | R | I |
| CI cutover/rollback | I | C | R | A theo tổ chức |
| Release risk exception | C | C | I | A theo policy |

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo. Đây là **RACI minh họa**; một công ty có thể phân thẩm quyền khác. Không cho người vừa sửa CI gate của chính PR tự duyệt mọi exception hoặc che scanner errors.

## 28. Bài thực hành chính: điều tra delta 84 → 103

### 28.1. Bộ dữ liệu đầu vào

Chủ lab giả lập hai report sets:

~~~yaml
# MẪU DỮ LIỆU HỌC TẬP, không phải file output của Semgrep/CodeQL.
upgrade_case:
  project: orders-billing-lab
  source_revision: R42
  old_run:
    scanner_label: E-old+P-old
    raw_observations: 84
  new_run:
    scanner_label: E-new+P-new
    raw_observations: 103
  preliminary_comparison:
    exact_matches: 68
    old_only: 16
    new_only: 35
  reviewer_correlation:
    reidentified_pairs: 6
    old_only_after_mapping: 10
    new_only_after_mapping: 29
  known_causes_after_review:
    new_rules: 11
    engine_improvements: 9
    gained_source_coverage: 7
    dedup_artifacts: 2
    retired_or_tightened_rules: 4
    lost_required_paths: 3
    parser_or_timeout_loss: 3
~~~

Đây là **ground truth giả định cho bài tập phân tích**, không phải một kết quả đã thực thi. Người học không cần tự tạo 103 findings; có thể thực hiện trên giấy hoặc spreadsheet nội bộ được phép, miễn là không tuyên bố đã chạy scanner.

### 28.2. Nhiệm vụ A — Kiểm số học và định nghĩa mẫu số

Hãy tính:

1. Old observations từ exact matches và old-only.
2. New observations từ exact matches và new-only.
3. Net delta từ hai tập.
4. Số **canonical stable matches** sau khi review 6 cặp identity.
5. Remaining unmatched old/new.
6. Tổng số nhóm nguyên nhân còn cần triage và số cần sửa scan health.

**Gợi ý kiểm:** 68+16=84, 68+35=103; sau ghép 6 pairs, stable=74, old-only=10, new-only=29. **Chưa thể tính số vulnerabilities mới thật** vì kết quả TP/FP còn cần review.

### 28.3. Nhiệm vụ B — Thiết kế A/B comparison manifest

Điền các trường:

| Trường | Lượt A | Lượt B | Yêu cầu |
| --- | --- | --- | --- |
| Source commit | R42 | R42 | Phải khớp |
| Scanner engine | E-old | E-new | Ghi version thực |
| Ruleset/query pack | P-old | P-new | Ghi resolved IDs/digest |
| Scan scope | C-old | C-new | So từng required file |
| DAST image | IMG-R42 | IMG-R42 | Chỉ khi DAST được thực hiện |
| Identity fixture | Synthetic actor A/B | Synthetic actor A/B | Giữ roles/tenant đúng |
| Report schema/processor | Ghi version | Ghi version | Cần để hiểu fingerprint |
| Scan health | Cần xác minh | Cần xác minh | Không tự coi PASS |

Nếu khác source/image, tách phần **code change** khỏi **upgrade effect**. Nếu rule pack không tương thích với engine cũ, đánh dấu **NOT_COMPARABLE**, không cưỡng ép chạy một tổ hợp lỗi.

### 28.4. Nhiệm vụ C — Tìm missing required coverage

Trong 10 old-only, có **3 paths mất do exclude** và **3 paths mất do parser/timeout**. Người học cần:

- Liệt kê cụ thể những required modules/files ảnh hưởng.
- Đề xuất kiểm **ignore config, Java parsing, extraction logs và runner constraints**.
- Giải thích vì sao 6 observations biến mất **không phải 6 fixes**.
- Quyết định **HOLD** cutover cho đến khi được khôi phục và rerun.
- Giao CI/platform owner và thời hạn theo policy, không đổi default exclude để che warning.

**Đạt khi:** mô tả cụ thể nguyên nhân mất detection/coverage và phép kiểm chứng khắc phục, không chỉ nói “quét lại cho chắc”.

### 28.5. Nhiệm vụ D — Match 6 pairs đổi danh tính

Chủ lab cho các pairs có **old rule ID, new rule ID, file/method, source–sink và code snapshot**. Người học phải:

1. Match exact candidates theo stable identity.
2. Đối chiếu rule rename mapping và source context.
3. Xác minh 6 pairs không đại diện hai root causes khác nhau.
4. Liên kết canonical issues, giữ cả old/new evidence references.
5. Ghi confidence, reviewer và lý do correlation.

**Đạt khi:** 6 pairs được migrate có audit; không tự delete hoặc close canonical findings đang action-required.

### 28.6. Nhiệm vụ E — Triage 20 newly detected candidates

Đối với 11 findings từ rules mới và 9 từ engine/dataflow:

- Đọc **source revision R42**, rule/query ID, source/sink, framework model.
- Phân loại **TP, FP, duplicate, needs verification** với evidence.
- Kiểm path có thực reachable trong deployed app và có validation/binding không.
- Tách tool severity khỏi asset impact/priority.
- Xem code đã hiện diện từ revision nào nếu cần attribution; không tự gọi PR mới gây lỗi.
- Tạo owner/SLA hoặc ngoại lệ đúng thẩm quyền cho confirmed issues.

**Đạt khi:** không “ignore all because of upgrade”, cũng không tự gọi 20 là 20 lỗ hổng đã xác minh.

### 28.7. Nhiệm vụ F — Phân tích 7 coverage gains và 2 duplicates

Nhóm 7 findings do **newly analyzed paths** có thể cho biết scope trước đây bị thiếu. Liệt kê module và giải thích cần đưa vào **required inventory**, sau đó triage findings theo risk. Nhóm 2 do **report processor split** cần so canonical root cause, xử lý mapping mà không suppress nhầm affected paths.

### 28.8. Nhiệm vụ G — Diễn tập ZAP sau nâng cấp

Chủ lab đưa hai evidence cards:

~~~text
DAST run A:
  15 authenticated business endpoints reached / 30 expected
  6 raw alerts
  Some protected endpoints returned login HTML

DAST run B:
  28 authenticated business endpoints reached / 30 expected
  14 raw alerts
  Valid synthetic users on most protected routes
~~~

Học viên phải phân biệt **auth/crawl coverage gained** với **new vulnerabilities**. Nếu có staging được cấp quyền, dùng **positive identity/operation controls** để kiểm; nếu không, phân tích offline. Không gửi active payloads ngoài scope.

### 28.9. Nhiệm vụ H — Chọn baseline migration và CI gate

Đưa một quyết định có lý do:

- Có cutover ngay không? **Chưa**, nếu 6 coverage/health gaps chưa được sửa.
- Có xóa 20 new-rule/engine findings không? **Không**, cần triage.
- Có giữ old scanner required tạm thời không? **Có thể**, nếu old gate còn healthy và policy cho phép trong shadow rollout.
- Khi nào new baseline có hiệu lực? Khi **mappings, scope, health, finding policy và approvals** đạt điều kiện.
- CI xử lý status từ commit khác thế nào? **STALE_RESULT/HOLD**.
- Nếu một confirmed critical issue được new scanner phát hiện? **Escalate/remediate**, kể cả trong shadow.

### 28.10. Nhiệm vụ I — Báo cáo cho người ra quyết định

Nộp một **technical delta ledger** và bản **executive summary ngắn**, cùng kết luận:

~~~text
STATUS: HOLD_BASELINE_CUTOVER
SOURCE: R42
RAW: 84 -> 103 (+19 observations)
CORRELATED: 74 stable instances, 29 unmatched-new, 10 unmatched-old
BLOCKER: 6 old observations absent due to coverage/health problems
ACTION: repair + rerun, triage newly detected candidates
RISK: confirmed findings remain actionable even in shadow mode
NEXT GATE: approved migration after source/rules/scope equivalence
~~~

Đây là **kết quả mẫu của case study**, không phải trạng thái hệ thống thật hay yêu cầu release chính thức của một công ty.

## 29. Rubric chấm bài và tiêu chí nghiệm thu

### 29.1. Rubric 100 điểm

| Tiêu chí | Điểm | Đạt khi |
| --- | ---: | --- |
| Phân biệt raw/canonical/confirmed | 10 | Không suy +19 là số vulnerabilities |
| A/B provenance và frozen source | 10 | Exact revision, ruleset, scope, environment |
| Phân rã toán học | 10 | 84/103, 68/16/35, 6 pairs và counts đúng |
| Scan-health/coverage | 15 | Tìm 6 old-only mất do lỗi, không gọi fixed |
| Semgrep/CodeQL rule & identity changes | 10 | Có source–sink reasoning và canonical mapping |
| DAST auth/route coverage | 10 | Không quy tăng 6→14 alerts thành bugs mới |
| Triage FP/TP/unknown | 10 | Kết luận có reviewer evidence |
| Baseline migration | 10 | Không reset/auto-close, có cutover criteria |
| CI quality gate/rollback | 10 | Fail-safe cho missing/stale/expired |
| Report và evidence handling | 5 | Redacted, owner, audit, ngôn ngữ rõ |
| **Tổng** | **100** | |

### 29.2. Trường hợp chưa đạt dù tính toán đúng

- Tự báo **scanner đã chạy** khi chỉ xử lý số liệu giả lập.
- Nhìn 103 raw alerts rồi gắn **103 vulnerabilities**.
- Đánh dấu **FIXED** cho 6 old alerts biến mất do scope/parser.
- Gắn toàn bộ 35 new-only thành **accepted risk** không có review.
- Dùng kết quả scan từ **commit khác** để qua CI gate.
- Bỏ qua những findings high-impact trong shadow rollout.
- Quét active DAST trên URL không được owner cho phép.
- Public raw reports chứa source/secrets/session identifiers.

### 29.3. Câu hỏi của reviewer

Người đánh giá nên hỏi: “**Kết quả nào thực sự mới về security property? Kết quả nào chỉ đổi identity? Những required files nào bị mất khỏi scan? Bằng chứng ở commit nào? Ai đã duyệt baseline mới?**”

Nếu không trả lời được, chưa được phép gọi phép migration hoàn tất, dù dashboard có thể hiển thị số rất đẹp.

## 30. Ma trận 24 ca tự kiểm thử cho quy trình nâng cấp

Một hệ thống baseline migration tốt phải chịu được các **negative cases**, không chỉ làm việc khi old/new scanners chạy thành công và giữ nguyên rule IDs.

| ID | Tình huống giả lập | Hành vi đúng |
| --- | --- | --- |
| UP-01 | Cùng code, cùng rule, cùng finding | Stable/carry forward |
| UP-02 | Rule ID đổi, source–sink giống nhau | Review reidentification |
| UP-03 | Fingerprint đổi do line shift | Review code/path, không auto-new |
| UP-04 | Rule cũ tách làm hai rules | Kiểm paths và canonical links |
| UP-05 | Hai rules gộp thành một | Kiểm không mất affected assets |
| UP-06 | New rule phát hiện SQL source→sink | Triage và owner/SLA |
| UP-07 | New rule báo SQL chỉ nối constants | FP candidate sau review |
| UP-08 | Rule mới không phát hiện known positive fixture | Detection regression review |
| UP-09 | SQL bound parameter bị báo injection | Check taint/source and rule model |
| UP-10 | Required Java controller bị ignore | **HOLD coverage** |
| UP-11 | Java parse error trong module quan trọng | **SCAN_FAILURE/PARTIAL**, không PASS |
| UP-12 | CodeQL extraction thiếu dependency module | Hold/rebuild database |
| UP-13 | CodeQL query pack không tương thích CLI cũ | Mark NOT_COMPARABLE |
| UP-14 | DAST user B session hết hạn | AUTH_SETUP_FAIL |
| UP-15 | ZAP crawl thêm protected routes hợp lệ | COVERAGE_GAINED, triage findings |
| UP-16 | ZAP active scan bật không có approval | Stop; safety/process violation |
| UP-17 | SARIF import cùng run hai lần | Deduplicate import/repair processor |
| UP-18 | Severity mapping đổi, raw results giống | Display change, assess risk separately |
| UP-19 | Report old commit R41, new R42 | Non-equivalent; run frozen comparisons |
| UP-20 | Shadow scan tìm confirmed high-impact issue | Escalate/risk process dù chưa cutover |
| UP-21 | Baseline mới do PR author tự approve | Reject untrusted approval |
| UP-22 | Scanner required crash nhưng job xanh | **Fix fail-open gate** |
| UP-23 | Rollback scanner nhưng issue mới confirmed | Preserve issue and remediation |
| UP-24 | All health/coverage/migration checks pass | Candidate cutover with formal approval |

### 30.1. Ba câu hỏi “bẫy” để phát hiện quyết định sai

~~~text
Q: +19 raw findings after upgrade = +19 new vulnerabilities?
A: No. Need identity, scope, rule, health, triage reconciliation.

Q: 6 old findings disappeared without source change = 6 fixed?
A: No. Check missed paths, parser errors and rule removals.

Q: New scanner passed but required query pack was not loaded?
A: HOLD / INVALID_REQUIRED_ANALYSIS, not PASS.
~~~

### 30.2. Khi nào ghi NOT_COMPARABLE?

Không thể so A/B như phép đo thuần về upgrade nếu **source/build, target identity, scope, scan mode hoặc query suite khác** mà chưa có cách cô lập tác động. Ghi **khoảng khác biệt đã biết, reason, owner và kế hoạch chạy lại**; không ép một tỷ lệ tăng/giảm bằng biểu đồ thiếu bối cảnh.

## 31. Câu hỏi tự đánh giá

**Câu 1.** Vì sao 84→103 observations không tự chứng minh thêm 19 lỗ hổng?

**Câu 2.** Raw observation khác canonical finding và confirmed vulnerability ở đâu?

**Câu 3.** Detection baseline và reviewed finding baseline khác gì nhau?

**Câu 4.** Những biến nào cần ghi khi nâng scanner?

**Câu 5.** Khi so trước–sau, vì sao phải khóa cùng source commit?

**Câu 6.** Nếu old=84, exact matched=68, old-only=16, new-only=35, new count bằng bao nhiêu?

**Câu 7.** Sau review 6 cặp đổi identity, số stable matches là bao nhiêu?

**Câu 8.** Còn bao nhiêu unmatched old và new sau khi ghép 6 pairs?

**Câu 9.** Điều gì sai khi gọi 35 new-only là 35 confirmed vulnerabilities?

**Câu 10.** Trong case study, có bao nhiêu old-only liên quan mất coverage/health?

**Câu 11.** Vì sao một rule ID rename có thể làm dashboard tăng hai lần?

**Câu 12.** Nên dùng gì ngoài path+line để đối sánh findings?

**Câu 13.** Một rule tách thành hai rule IDs nên được gộp tự động không?

**Câu 14.** Semgrep CLI cũ/mới có thể tạo delta dù ruleset giữ nguyên vì sao?

**Câu 15.** Cùng Semgrep CLI nhưng ruleset thay đổi có thể tác động thế nào?

**Câu 16.** Khi nâng CodeQL, vì sao phải kiểm extraction và query pack?

**Câu 17.** CodeQL mới tìm đường source→sink trong code R42 cố định có nghĩa code vừa bị lỗi không?

**Câu 18.** ZAP tăng số alerts từ 6 lên 14 khi auth coverage tăng 15→28 routes nên hiểu thế nào?

**Câu 19.** Vì sao 200 HTML login không là authenticated business success?

**Câu 20.** Một response 403 của user B bị hết token có chứng minh BOLA guard đúng không?

**Câu 21.** Nếu một parser failure làm mất findings, nên chọn trạng thái gì?

**Câu 22.** Vì sao rebaseline không tự là risk acceptance?

**Câu 23.** “Newly detected pre-existing issue” có nghĩa gì?

**Câu 24.** Khi PR có source R42 nhưng report từ R41, gate xử lý thế nào?

**Câu 25.** Vì sao không dùng `total alerts < 90` làm security gate độc lập?

**Câu 26.** Shadow mode có cho phép bỏ qua confirmed critical issue không?

**Câu 27.** Khi nào nên rollback scanner mới?

**Câu 28.** Có nên xóa newly detected findings sau rollback không?

**Câu 29.** Các điều kiện cần để cutover baseline mới là gì?

**Câu 30.** Thông điệp đúng nhất cho release manager về delta +19 là gì?

### Gợi ý đáp án

1. Vì output thay đổi theo engine/rules/scope/identity/processing, còn findings phải được triage.
2. Observation là một tool result; canonical finding là root cause được liên kết; confirmed có evidence bảo mật đủ.
3. Detection baseline theo scanner config; reviewed baseline giữ triage/owner/risk decisions.
4. Engine, rules/query/add-on versions, config, source/target, auth, coverage, processor, run health.
5. Để không trộn tác động code changes với tác động scanner upgrade.
6. 103, vì 68+35=103 và 103−84=19.
7. 74, gồm 68 exact và 6 reidentified equivalents.
8. Old-only 10 và new-only 29.
9. Chưa review TP/FP, duplicates, gained coverage, rule ID migrations và scan errors.
10. 6, gồm 3 lost required paths và 3 parser/timeout-related.
11. Rule cũ mất identity và rule mới xuất hiện như result mới; một root cause bị đếm hai lifecycle events.
12. Commit, method/operation, source–sink/guard, affected asset, reviewer canonical mapping.
13. Không. Kiểm có hai affected paths/sinks thật hay chỉ một root cause.
14. Parser/matcher/dataflow, defaults hoặc xử lý kết quả có thể thay.
15. Rules thêm/xóa/siết, severity, models, IDs và số matches có thể đổi.
16. Vì database thiếu code hoặc query chưa chạy làm 0 results vô nghĩa.
17. Không. Có thể lỗi tồn tại từ trước nhưng engine/model mới phát hiện.
18. Không đủ kết luận 8 vulnerabilities mới; có thể do coverage/auth cải thiện và rule changes.
19. Status 200 là login page, không chứng minh operation protected API đã chạy với identity hợp lệ.
20. Không. Cần positive B session/B1 control và negative A1 đúng policy.
21. PARTIAL_COVERAGE/SCAN_FAILURE và HOLD cho required checks, không FIXED.
22. Rebaseline đổi mốc measurement, không phê duyệt rủi ro tồn tại; issue vẫn cần owner/SLA/approval.
23. Lỗi vốn có trong code nhưng mới được một detector tốt hơn ghi nhận.
24. STALE_RESULT/HOLD; phải chạy hoặc xác nhận status cho exact R42.
25. Tổng alerts chịu ảnh hưởng rules/coverage/FP; một confirmed blocking issue vẫn quan trọng hơn count.
26. Không. Shadow chỉ trì hoãn cutover gate, không xóa nghĩa vụ triage/escalation.
27. Khi health/coverage/compatibility hoặc vận hành bị ảnh hưởng; cần có rollback plan và approval.
28. Không. Newly detected confirmed risk còn tồn tại dù detector bị rollback.
29. Healthy scans, full required coverage, reviewed mapping, triaged high-risk findings, gate negative tests và approval.
30. 19 là delta raw observations trên R42; đang có coverage regression và mapping/triage chưa hoàn tất nên chưa kết luận số vulnerabilities.

## 32. Checklist nghiệm thu và kết luận

### 32.1. Checklist trước khi phê duyệt scanner upgrade

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| **Quyền và scope** | Scanner chỉ đọc code/target trong phạm vi được duyệt |
| **Source comparison** | Hai runs dùng cùng frozen source revision hoặc có kiểm yếu tố thay đổi |
| **Runtime comparison** | DAST trên đúng deployed image, identity/fixture/contract được kiểm |
| **Engine versions** | CLI/container version và digest được ghi |
| **Rule/query packs** | Resolved IDs, versions/hash, config diff đã review |
| **Effective target scope** | Required modules/files/routes và exclusions được đối chiếu |
| **Scan health** | Không có parser, query execution, auth hoặc timeout gaps nghiêm trọng |
| **Report validity** | JSON/SARIF schema, run metadata, raw/dedup provenance đúng |
| **Finding identity** | Fingerprint/rule ID renames có mapping được review |
| **New-only findings** | Có phân nhóm nguyên nhân và TP/FP/unknown owner |
| **Old-only findings** | Không gắn FIXED khi biến mất vì coverage/rule change |
| **Canonical lifecycle** | Existing issues/owners/SLA/exception không bị reset |
| **Severity/impact** | Rule severity khác verified business impact, không dựa vào count |
| **Positive/negative fixtures** | Known vulnerable và benign cases được kiểm qua old/new |
| **DAST safety** | Staging được cấp quyền, quota, stop conditions, synthetic sessions |
| **Data protection** | Raw source/HAR/secrets được bảo vệ, evidence đã redact khi chia sẻ |
| **Canary/shadow** | Có staged rollout và reviewer của deltas |
| **CI gate** | Scanner fail, missing scope và stale commit đều HOLD/FAIL |
| **Baseline migration** | Change record, mapping, approval và rollback path |
| **Business communication** | Nêu điều biết/chưa biết, owner và kế hoạch rõ |
| **Post-cutover** | Có monitoring, triage backlog và review period |

### 32.2. Mẫu kết luận upgrade review

~~~yaml
# Biểu mẫu đánh giá nội bộ, không phải cấu hình scanner.
upgrade_review:
  change_id: SCANNER-UPG-LAB-042
  project: orders-billing-lab
  source_revision: R42
  old_raw_observations: 84
  new_raw_observations: 103
  identity_reconciliation:
    exact_matches: 68
    reviewed_reidentified_pairs: 6
    unmatched_old: 10
    unmatched_new: 29
  validation:
    ruleset_diff_reviewed: true_in_example
    coverage_loss_observations: 6
    required_scan_health: NOT_READY
    new_detection_candidates_to_triage: 20
  decision:
    baseline_cutover: HOLD
    reason: required_path_and_parser_regressions
    next_action: repair_rerun_and_triage
    owner: assigned_appsec_ci_team
  artifacts:
    old_report: restricted-report-A
    new_report: restricted-report-B
    mapping_ledger: reviewed-delta-reference
~~~

Không coi template là bằng chứng một hệ thống thật đã được quét hoặc duyệt. Các trường `true_in_example`, `R42` và tên report đều là **giả định**; khi thực hiện cần lấy evidence/run IDs thật từ môi trường được cấp phép.

### 32.3. Quy tắc ra quyết định ngắn gọn

~~~text
FREEZE
  same source/build + approved test scope
RECORD
  scanner, rule/query pack, config, report processor
VALIDATE
  scan health, required coverage, auth/session correctness
COMPARE
  stable, renamed, new-only and old-only observations
CORRELATE
  canonical root causes, not just rule IDs/fingerprints
TRIAGE
  newly detected risks, FP, unknowns, detector regressions
MIGRATE
  reviewed mapping + ownership + audit, never silent reset
GATE
  required checks fail safely; no stale reports
CUTOVER / ROLLBACK
  evidence-based approval and post-release monitoring
~~~

### 32.4. Kết luận

**Nâng cấp scanner có thể làm thay đổi số lượng cảnh báo mà không có thay đổi mã nguồn nào.** Một bộ quy tắc mới, khả năng phân tích source→sink tốt hơn hoặc ZAP crawl được nhiều authenticated routes hơn có thể làm **những rủi ro tồn tại từ trước lần đầu được quan sát**. Ngược lại, rule ID/fingerprint thay đổi có thể tạo tickets trùng, còn parser errors, exclusions hoặc auth failures có thể làm cảnh báo biến mất mà **lỗ hổng chưa được sửa**.

Trong case study, **84 → 103 raw observations** chỉ là một **chênh lệch +19 của phép đo**. Sau khi liên kết 6 cặp đổi identity, vẫn cần điều tra **29 unmatched-new, 10 unmatched-old**, đặc biệt **6 old-only mất do scan-health/coverage regressions**. Vì vậy quyết định hợp lý là **HOLD việc chuyển baseline mới thành required gate**, sửa các lỗ hổng đo lường và triage findings có tác động cao; không reset báo cáo hay suppress toàn bộ “upgrade noise”.

Với module **DEVSECOPS_SAST_DAST**, sự phối hợp **Semgrep, CodeQL, OWASP ZAP và CI/CD** chỉ thực sự giúp DevSecOps khi **mỗi result có provenance, phạm vi, trạng thái kiểm tra và người chịu trách nhiệm rõ ràng**. Quản trị thay đổi scanner tốt phải bảo vệ đồng thời **khả năng phát hiện, tính liên tục của finding history và tính đúng đắn của release gate**. Hãy **so sánh cùng điều kiện, xem nguyên nhân từng delta, sửa coverage gaps, triage theo bằng chứng và chỉ migrate baseline khi đã có phê duyệt**.
