# Thiết lập baseline SAST cho kho mã có nhiều lỗi tồn đọng

## 1. Bài toán thực tế: hàng nghìn cảnh báo nhưng vẫn cần kiểm soát code mới

Khi lần đầu đưa **Static Application Security Testing (SAST)** vào một hệ thống đã phát triển nhiều năm, **Semgrep** hoặc **CodeQL** có thể phát hiện hàng trăm đến hàng nghìn cảnh báo. Trong số đó có lỗi cần sửa ngay, lỗi đã tồn tại lâu, cảnh báo sai, mã đã ngừng sử dụng, đường chưa thể khai thác và các trường hợp chưa đủ bằng chứng. Nếu pipeline **chặn mọi pull request (PR) chỉ vì tổng số cảnh báo lớn hơn 0**, nhóm phát triển có thể không thể phát hành dù PR không liên quan. Nếu tắt SAST hoặc chấp nhận mọi cảnh báo cũ không thời hạn, nhóm lại mất khả năng phát hiện lỗi nghiêm trọng mới.

**Baseline SAST** là một mốc có kiểm soát để phân biệt **lượng vấn đề đã biết tại một trạng thái mã nguồn/phạm vi/quy tắc nhất định** với **những phát hiện xuất hiện sau đó**. Nó cho phép triển khai nguyên tắc *không để nợ mới phát sinh theo chính sách* trong khi có kế hoạch xử lý **nợ bảo mật tồn đọng**.

Ví dụ tại commit `c0` của kho mã `orders-api`, một lần quét hoàn chỉnh báo 240 occurrences. Sau review, 120 được phân loại cần sửa, 65 cần xác minh thêm, 40 là false positives có bằng chứng, 15 liên quan mã không còn chạy nhưng chưa loại bỏ. Một PR thêm tính năng có thể không cần sửa toàn bộ 240 vấn đề, nhưng **không được tự tạo thêm SQL Injection, XSS, BOLA hoặc rủi ro ở mức phải chặn**. Baseline giúp đặt ranh giới này **mà không biến 240 findings thành “an toàn”**.

Trong chương **Tích hợp CI/CD** của mô-đun **DEVSECOPS_SAST_DAST**, người học phải kết nối kết quả **Semgrep, CodeQL và OWASP ZAP**, đọc findings, xác minh false positive, chọn cách xử lý và đưa các phép kiểm tra vào pipeline. Bài học này tập trung vào **thiết kế baseline SAST**, cách so sánh trong PR, quản trị các ngoại lệ, chống “xanh giả” và triển khai kế hoạch giảm backlog.

**Mục tiêu học tập:**

1. Phân biệt **baseline nợ bảo mật**, **diff baseline**, **finding occurrence**, **logical finding** và **accepted risk**.
2. Chọn commit mốc, scope, tool/rule versions và cấu trúc metadata có thể tái hiện.
3. Thiết kế đối chiếu **new/existing/fixed/reopened/newly detected/not assessed** có xét thay đổi file, rule và độ bao phủ.
4. Tạo luồng quét Semgrep/CodeQL, lưu report SARIF/JSON và thiết kế **PR security gate** không chặn vô ích vì backlog cũ nhưng không bỏ lọt lỗi mới.
5. Xử lý false positive, suppression, triage, ownership, SLA và lộ trình giảm nợ.
6. Đặt bằng chứng SAST vào mối quan hệ đúng với DAST trên bản triển khai và kiểm chứng hồi quy trong CI/CD.

## 2. Các thuật ngữ baseline cần nắm rõ

| Thuật ngữ | Nghĩa | Sai lầm thường gặp |
|---|---|---|
| **SAST finding occurrence** | Một lần công cụ báo rule tại vị trí/luồng cụ thể trong một scan | Coi số dòng file là danh tính bất biến |
| **Logical finding** | Một vấn đề có thể có nhiều occurrences/đường phát hiện qua các scan | Gộp mọi alert cùng tên rule thành một lỗi |
| **Backlog/security debt** | Những vấn đề còn tồn tại cần review, khắc phục hoặc quyết định rủi ro | Coi tất cả là false positive vì đã có từ lâu |
| **Debt baseline** | Snapshot findings và metadata ở **một trạng thái được duyệt** | Cứ chạy lại rồi thay baseline bằng trạng thái hiện tại |
| **Diff baseline** | Commit/tree dùng so source ở PR với trạng thái nền | Đồng nhất với danh sách nợ tồn đọng |
| **Newly introduced** | Vấn đề thực sự được tạo do thay đổi source/behavior được đánh giá | Gọi mọi alert mới là bug mới khi ruleset vừa đổi |
| **Newly detected** | Lần đầu thấy alert ở tool/report hiện tại | Cho rằng code vừa thay đổi gây ra alert |
| **Existing** | Vấn đề được xác nhận có từ mốc cũ với phạm vi so sánh hợp lệ | Tự động miễn xử lý vĩnh viễn |
| **Fixed/verified** | Nguyên nhân được sửa và kiểm chứng theo chính sách | Alert biến mất vì file bị exclude |
| **Not assessed/blocked** | Scan không kiểm tra đủ file, rule, build hay route | Đếm vào `PASS` hoặc `fixed` |
| **Accepted risk** | Ngoại lệ có phê duyệt, phạm vi, hạn và chủ sở hữu | Coi việc nhập finding vào baseline là đã chấp nhận rủi ro |

**Hai loại baseline phải được phân biệt:** một snapshot **nợ đã biết** để không chặn mọi PR, và một **commit so sánh** để nhận biết thay đổi trong PR. Cả hai có thể tham chiếu cùng một lần đầu, nhưng chúng **khác mục đích** và tiến triển theo lịch khác nhau.

## 3. Hai baseline: nợ đã biết và điểm so sánh của PR

Giả sử nhánh chính và PR như sau:

```text
main:
 c0 ------ c1 ------ c2 ------ c3
  \                   \
   \-- p1 --- p2       \-- q1 --- q2   (hai PR khác thời điểm)

debt baseline: snapshot kiểm kê tại c0 (không tự cập nhật)
PR #1 diff base: merge-base(main, p2) khi tạo/đánh giá PR #1
PR #2 diff base: merge-base(main, q2) khi tạo/đánh giá PR #2
```

- **Debt baseline tại `c0`** là bản kiểm kê có phê duyệt. Nó lưu logical findings/occurrences, mức độ, triage, owner, tool/ruleset, scope và hash report.
- **PR diff base** là một điểm so sánh source tree theo lịch sử Git. Nó trả lời *PR thay đổi gì so với trạng thái nền thực tế?*. Khi main tiến lên, merge-base có thể đổi; CI phải ghi SHA thật dùng cho mỗi lần quét.
- **Trạng thái hiện tại của main** phải được quét định kỳ đầy đủ để theo dõi backlog, sửa lỗi cũ, phát hiện vấn đề thoát khỏi PR gates và điều chỉnh kế hoạch xử lý.

Nếu mỗi ngày tự thay debt baseline bằng kết quả main mới mà không xét liệu có vấn đề mới nào vừa xuất hiện, **mọi lỗi mới lọt vào main sẽ bị “rửa” thành nợ cũ vào ngày hôm sau**. Một baseline chỉ đáng tin khi được **quản trị như một quyết định có lịch sử**, không phải file luôn bị ghi đè.

## 4. Chọn chiến lược khi số cảnh báo rất lớn

Không có một chế độ phù hợp cho mọi tổ chức. Một chiến lược thực tế thường ghép nhiều lớp:

| Lớp | Mục đích | Ví dụ chính sách |
|---|---|---|
| **Critical exception handling** | Không trì hoãn các lỗi cũ đã xác minh có tác động nghiêm trọng | Escalate/tạm giảm rủi ro/sửa theo SLA, có thể chặn release |
| **PR new-finding gate** | Không tạo thêm nợ có thể chặn | Chặn finding mới đủ confidence/severity sau triage |
| **Touched-code review** | Không để chỉnh sửa làm nguy cơ cũ tệ hơn | Review findings ở code bị đụng và các call paths liên quan |
| **Full scan định kỳ** | Phát hiện ngoài diff, theo dõi backlog | Quét main với ruleset có version |
| **Debt burndown** | Giảm nợ tồn đọng theo owner và ưu tiên | Phân nhóm theo root cause/asset/scope; có kế hoạch |
| **Rule migration audit** | Tiếp nhận quy tắc mới mà không làm dashboard lẫn lộn | Ghi `newly detected by rule change` riêng |
| **Runtime verification** | Kiểm chứng lỗi nghiệp vụ trên bản deploy | API tests/OWASP ZAP trên staging đúng digest |

**Không được kết luận “existing = acceptable”.** Một lỗi có thể tồn tại nhiều năm nhưng vừa trở nên khai thác được do feature flag mới, auth flow thay đổi hoặc thông tin khai thác mới. Baseline giúp **điều phối công việc**, không miễn trách nhiệm về an toàn.

## 5. Quy trình tổng quan từ quét đầu tiên tới gate

```mermaid
flowchart TD
    A["Kiểm kê repository, scope, ngôn ngữ, tool versions"] --> B["Chạy full SAST trên commit mốc sạch"]
    B --> C["Lưu report + provenance + scan manifest"]
    C --> D["Triage: dedupe, severity, owner, coverage"]
    D --> E["Phê duyệt debt baseline có thời hạn"]
    E --> F["PR: xác định diff base và source SHA"]
    F --> G["Quét PR bằng ruleset được quản lý"]
    G --> H["So new/existing + modified risk + rule changes"]
    H --> I{"Đủ scan identity và coverage?"}
    I -- "Không" --> X["BLOCKED / NEEDS_REVIEW"]
    I -- "Có" --> J{"Có finding mức chặn mới hoặc rủi ro khẩn?"}
    J -- "Có" --> K["FAIL hoặc security review"]
    J -- "Không" --> L["PASS theo policy; vẫn giữ backlog"]
    E --> M["Full scan main theo lịch + debt burndown"]
    M --> N["Cập nhật trạng thái finding, không ghi đè mù baseline"]
```

Điểm quan trọng ở bước `I`: **một scanner không chạy được, ruleset bị lỗi, chỉ quét một phần hoặc so sai commit thì không thể xem là không có finding mới**. Kết quả phải được gắn `BLOCKED/INCOMPLETE`, không tạo “xanh giả” vì output rỗng.

## 6. Kiểm kê trước khi lập baseline: phải biết mình đang quét gì

Một baseline đáng tin bắt đầu bằng inventory:

1. Repository/monorepo, module/service, thư mục source, ngôn ngữ và phần generated code.
2. Nhánh chính và release branches đang được bảo trì; source SHA và trạng thái working tree.
3. Mã backend, frontend, infrastructure/config và những library dùng chung thuộc policy.
4. Cách build thực tế, dependency lockfiles, submodules, build profiles và feature flags.
5. Công cụ và query/rule packs sẽ dùng: **Semgrep, CodeQL**, rules tự viết, phiên bản analyzer.
6. Các loại file phải exclude có lý do: dependencies vendored, generated artifacts, fixtures synthetic; **không exclude chỉ vì nhiều alerts**.
7. Coverage cần đạt: paths/files/queries, language, dataflow và business-critical modules.
8. Ownership theo service/team; policy phân loại dữ liệu/tài khoản và deadline xử lý.

### 6.1. Không xem “full scan” là khái niệm tự chứng minh

Một job mang tên `full-sast` vẫn có thể chỉ quét JavaScript, bỏ thư mục Java hoặc không hoàn tất CodeQL database. Báo cáo baseline cần ghi **thực tế đã được quét**, những phần chưa được quét và nguyên nhân. Các module không có coverage là **NOT_ASSESSED**, không phải “0 vulnerabilities”.

| Thành phần | Đã quét? | Bằng chứng | Nếu thiếu |
|---|---|---|---|
| `services/orders-api` Java | Có | Source SHA, CodeQL DB/build record, Semgrep scan | Mở blocker nếu service trọng yếu |
| `web/customer-ui` TypeScript | Có | Ruleset frontend, scan manifest | Bổ sung DOM/XSS coverage |
| `services/billing` Java | Chưa | Build database không thành công | `BLOCKED`, không coi sạch |
| `infra/gateway` Config | Một phần | Review IaC/middleware rules | Ghi rõ config ngoài model |
| Vendored source | Excluded có lý do | Exclusion policy, dependency scan riêng nếu áp dụng | Không lẫn với code tự viết |

## 7. Chọn commit mốc và đóng băng dữ liệu đầu vào

Debt baseline ban đầu nên lấy từ **một commit SHA đầy đủ trên nhánh chính được xác nhận**; scan từ checkout sạch, với tool và ruleset được pin theo policy. Không dùng mỗi tên `main` hoặc `latest` làm danh tính bất biến.

```bash
# Thực hiện trong checkout đã được CI kiểm soát.
git rev-parse HEAD
git status --porcelain
git log -1 --format='%H %cI %s'
```

Nếu có thay đổi uncommitted, `HEAD` không mô tả đủ source được scanner đọc. Có thể ghi dirty state cho thử nghiệm nội bộ, nhưng **không dùng scan đó làm baseline phát hành** nếu không thể tái hiện bytes.

### 7.1. Ghi đủ metadata để tái hiện

| Thành phần | Ví dụ |
|---|---|
| `source_commit` | SHA đầy đủ, không phải `HEAD` động |
| `source_tree_state` | `clean` |
| `repo/module` | `orders-api/services/orders` |
| `tool_version` | Semgrep/CodeQL version thực được CI ghi |
| `ruleset_ref` | Git SHA của ruleset hoặc package/digest |
| `query_pack_version` | CodeQL packs/queries được pin |
| `scope_revision` | Danh sách include/exclude có version |
| `scan_started/ended` | ISO-8601 timezone rõ |
| `scan_result` | completed/partial/failed, không chỉ exit code |
| `report_sha256` | Hash của report bytes đã lưu |
| `coverage_report` | Các file, module, query và phần chưa xét |
| `baseline_owner` | Security/platform/service owner phê duyệt |
| `approval/expires_at` | Record phê duyệt, thời điểm xem xét lại |

### 7.2. Baseline phải là phiên bản có thể kiểm tra

Ghi **baseline ID** độc lập với đường dẫn file. Khi thay baseline, tạo revision tiếp theo và giữ lịch sử; không sửa một snapshot cũ đến mức không còn biết những lỗi ban đầu là gì. Báo cáo baseline có thể lưu ở kho artifact quyền hạn chế kèm hash và provenance, không cần công khai toàn bộ source snippets hoặc dữ liệu từ sample secrets.

## 8. Ví dụ mô hình baseline ban đầu

Một record YAML nội bộ để mô tả snapshot, **không phải syntax Semgrep/CodeQL**:

```yaml
baseline_id: sast-debt-2026-01
service: DEVSECOPS_SAST_DAST
repository: git.example.test/training/orders-api
source_commit: "<BASELINE_FULL_COMMIT_SHA>"
source_tree: clean
scope_revision: sast-scope-04
toolchain:
  semgrep_version: "<PINNED_SEMGREP_VERSION>"
  codeql_version: "<PINNED_CODEQL_VERSION>"
  semgrep_ruleset_revision: security-rules-18
  codeql_query_pack: java-security-pack-pinned
scan:
  run_id: sast-full-1001
  state: completed
  report_refs:
    - "reports/semgrep-full-1001.json"
    - "reports/codeql-full-1001.sarif"
  report_sha256:
    semgrep: "<SHA256_SEMGREP_REPORT>"
    codeql: "<SHA256_CODEQL_REPORT>"
coverage:
  included_modules:
    - services/orders-api
    - web/customer-ui
  excluded_with_reason:
    - path: vendor/generated
      reason: "generated dependency; tracked separately"
  unassessed_modules: []
review:
  owner: appsec-team
  approved_by: security-policy-owner
  approved_at: "2026-12-01T09:00:00Z"
  review_by: "2027-01-31"
```

**Không nhầm metadata mẫu với hành động đã thực hiện.** Tên host, ID, thời gian và hash chỉ là placeholder/fixture. Trong dự án thật, manifest phải được CI tạo từ nguồn có thể đối chiếu và được hệ thống owner duyệt; không cho PR tự thay `approved_by` hoặc danh sách loại trừ để vượt gate.

## 9. Mô hình finding: occurrence, logical finding và quyết định triage

Một lần quét có thể báo nhiều occurrences cho một root cause hoặc cùng một lỗi qua các phiên bản. Cần tách:

```text
scan_run_id: full-sast-1001
occurrence_id: semgrep-1001-00072
logical_finding_id: SEC-417
rule_id: java-review-sql-concat
path: src/main/java/example/OrderRepository.java
symbol: OrderRepository.searchByReference
line: 87
confidence: NEEDS_REVIEW
triage_state: OPEN
owner: orders-service-team
```

**Occurrence ID** có thể chỉ ổn định trong một report; **logical finding ID** là vấn đề được quản lý qua các lần scan và bản sửa. Số dòng `87` có thể thành `112` sau một refactor; không coi line number là fingerprint duy nhất.

### 9.1. Trạng thái cần ghi với từng finding cũ

| Trạng thái | Ý nghĩa | Có được bỏ qua gate vĩnh viễn không? |
|---|---|---|
| `CONFIRMED` | Vấn đề có bằng chứng kỹ thuật | Không; vẫn phải có SLA/risk decision |
| `NEEDS_REVIEW` | Thiếu bằng chứng để kết luận | Không; có owner và hạn xác minh |
| `FALSE_POSITIVE` | Giả định rule được chứng minh không áp dụng | Có thể suppress có phạm vi và hạn |
| `ACCEPTED_RISK` | Owner được ủy quyền phê duyệt ngoại lệ cụ thể | Chỉ trong phạm vi/hạn cho phép |
| `FIX_IN_SOURCE` | Đã sửa ở commit nhưng chưa đủ retest | Không coi là runtime fixed |
| `FIXED_VERIFIED` | Sửa và xác minh theo policy | Có thể đóng, vẫn giữ lịch sử |
| `BLOCKED` | Không đủ môi trường/build/coverage để xác minh | Không cộng vào `PASS` |
| `NOT_ASSESSED` | Không thuộc phạm vi scan hiện tại | Không coi là đã sửa |

**Không tự gắn `ACCEPTED_RISK` cho mọi occurrence ngay khi nhập baseline.** Baseline chỉ lưu trạng thái ban đầu, không phải văn bản phê duyệt rủi ro cho từng lỗi.

## 10. Fingerprint: nhận biết cùng một lỗi qua các lần quét

So sánh bằng `ruleId + file + line` là dễ triển khai nhưng rất mong manh. Một đoạn code được di chuyển hoặc format lại sẽ trông như lỗi mới dù nguyên nhân không đổi. Ngược lại, cùng rule ở cùng file có thể bắt được **hai đường dữ liệu độc lập**.

| Tín hiệu | Có ích | Giới hạn |
|---|---|---|
| **Tool-provided fingerprint** | Có thể ổn định qua một số thay đổi dòng | Thuật toán/giá trị thay đổi theo tool/version |
| **Rule/query ID** | Xác định loại pattern được báo | Cùng rule có thể có nhiều lỗi |
| **Normalized path + symbol** | Phân biệt hàm/class, hỗ trợ rename mapping | Refactor lớn có thể đổi symbol |
| **Code context / snippet hash** | Phân biệt occurrences gần nhau | Formatting/rename/literal có thể làm hash đổi |
| **Source–sink pair** | Quan trọng với taint/dataflow | Một sink có nhiều source, trace có thể đổi |
| **Repository/module** | Giảm gộp nhầm monorepo | Cùng file path ở nhiều service |
| **Manual logical link** | Giữ lịch sử qua refactor có review | Cần audit và owner |

### 10.1. Đừng phát minh fingerprint rồi coi là chân lý

Với Semgrep/CodeQL, ưu tiên **fingerprints có sẵn của công cụ** trong output được pin version; nhưng vẫn phải kiểm tra thuật toán và phạm vi sử dụng của từng loại. Ví dụ SARIF có `partialFingerprints` hoặc `fingerprints` khi producer hỗ trợ; không đảm bảo mọi scan đều có khóa giống nhau.

Khi fingerprint không khớp, nên đặt finding vào hàng chờ **matching review**, dùng Git diff, rename detection, symbol và source–sink. Một phép tự động chỉ nên khẳng định `FIXED` nếu có chứng cứ rằng code path đã được đánh giá đầy đủ, không chỉ vì không còn matched ID.

## 11. Phân loại thay đổi giữa baseline và scan hiện tại

Giả sử có hai scan `B` (baseline) và `C` (current). Với một ruleset/scope đủ tương đương:

| Kết quả | Điều cần chứng minh | Trạng thái đề xuất |
|---|---|---|
| B có, C có, cùng vấn đề | Tool fingerprint + review khi cần | `EXISTING` |
| B không có, C có, code thay đổi gây lỗi | Trace/commit hoặc test xác nhận | `NEWLY_INTRODUCED` |
| B không có, C có, ruleset vừa thêm | Có ở code cũ nhưng rule chưa chạy | `NEWLY_DETECTED` |
| B có, C không có, code được sửa và scan đủ | Review fix + coverage + tests | `FIXED_CANDIDATE` → verify |
| B có, C không có, file bị exclude | Scope giảm hoặc scanner lỗi | `NOT_ASSESSED` |
| B có, C không có, query pack đổi semantics | Không còn match nhưng chưa hiểu vì sao | `NEEDS_REVIEW` |
| B có, C có, severity/impact tăng do exposed route mới | Cùng root cause, risk changed | `EXISTING_BUT_ESCALATED` |
| B có, C có, fix bị revert sau đóng | Bằng chứng tái phát | `REOPENED` |

### 11.1. “Newly detected” không có nghĩa “newly introduced”

Khi tăng chất lượng ruleset, bạn **nên muốn phát hiện nhiều vấn đề hơn**, dù code không đổi. Nếu baseline có 100 finding và ruleset mới phát hiện thêm 50 ở phần code cũ, tổng tăng lên 150 **không tự chứng minh** nhóm phát triển đã tạo 50 lỗi mới.

Mặt khác, không được bỏ hết 50 cảnh báo mới vì “do nâng rule”. Chúng vẫn cần triage; một số có thể là lỗi nghiêm trọng tồn đọng lâu nhưng chưa được công cụ nhìn thấy.

## 12. Semgrep: full scan và diff-aware scan phục vụ mục tiêu khác nhau

**Semgrep** hỗ trợ quét theo cấu hình rules và xuất JSON/SARIF. Ở một số phiên bản/kiểu chạy, CLI hỗ trợ so sánh với baseline commit để tập trung findings mới. Cần pin phiên bản và kiểm tra hành vi thực tế của mode này trong CI, **không giả định các tùy chọn/semantics giống hệt mọi phiên bản hoặc Semgrep App workflow**.

### 12.1. Full scan để kiểm kê nợ

```bash
# Lệnh tham khảo, chạy trong checkout sạch của commit baseline.
semgrep scan --config rules/security.yml \
  --json --output semgrep-baseline.json .
```

Quét lại trên current commit:

```bash
semgrep scan --config rules/security.yml \
  --json --output semgrep-current.json .
```

Hai báo cáo phải gắn **source SHA, Semgrep version, config digest, exclusions và scan status**. Không nên so tổng số cảnh báo khi `rules/security.yml` hoặc scope đã thay đổi mà không chú thích.

### 12.2. Diff scan minh họa

```bash
# Ví dụ với phiên bản Semgrep CLI có hỗ trợ --baseline-commit.
# <MERGE_BASE_SHA> phải là commit có thật và đủ Git history.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Lưu ý quan trọng:**

- Semgrep diff-aware có mục tiêu nhận diện findings mới liên quan diff, **không thay full scan** để đo toàn bộ backlog.
- Baseline commit phải có trong Git checkout; shallow clone thiếu lịch sử có thể làm scan sai hoặc không chạy được.
- Thay đổi rule/config, library hoặc semantics có thể khiến phát hiện khác với phép so dòng đơn giản; **không đồng nhất “diff scan 0 findings” với “không có mọi regression bảo mật”**.
- Khi PR thêm một lời gọi tới hàm cũ có lỗi, dù body hàm không đổi, khả năng khai thác có thể thay đổi; cần security review, integration tests và full scan cho vùng liên quan.
- Exit status/output của scanner có thể bị ảnh hưởng bởi flags/config policy; CI phải phân biệt **scanner failure** và **security findings**, không biến cả hai thành `PASS`.

### 12.3. Semgrep finding ID và vị trí

Trong kết quả Semgrep, rule ID, path, start/end location, message, severity và trường fingerprint/extra tùy phiên bản có thể giúp correlation. Đừng tự động dùng `path:line` làm khóa duy nhất. Nếu code được refactor hoặc đổi từ Java sang Kotlin, cần **re-triage** theo source–sink thay vì cho phép nợ cũ biến mất trên dashboard không giải thích.

## 13. CodeQL: baseline dựa trên SARIF và truy vết database

**CodeQL** có thể tạo database từ source/build, chạy query suites và xuất **SARIF**. Với ngôn ngữ biên dịch như Java, kết quả phụ thuộc việc database có bao gồm **đúng mã được build** và queries có hỗ trợ framework/lib. Một database thiếu module không được coi là “sạch”.

Ví dụ lệnh phân tích khi database đã được tạo hợp lệ:

```bash
# Ví dụ CLI; đường suite/pack phải tồn tại trong môi trường CI đã pin.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-current.sarif
```

**CodeQL SARIF không tự là một “baseline debt ledger”.** Có thể dùng result rule ID, locations, code flows và fingerprints để xây phép đối chiếu với report trước. Tính năng alert tracking của một code-scanning platform có thể hỗ trợ, nhưng phải hiểu **quy tắc branch, merge, fingerprint và trạng thái dismissal** của hệ thống đang dùng.

### 13.1. Phân biệt SARIF producer và hệ thống so baseline

- CodeQL tạo **analysis results**, không tự quyết định business risk hoặc approved legacy debt.
- SARIF có thể mang `baselineState` trong mô hình dữ liệu; **không giả định mọi producer sẽ điền thuộc tính này hoặc nó phản ánh đúng baseline nội bộ**.
- Nếu hệ thống import SARIF và tự so sánh, kết quả phụ thuộc cách fingerprint/rule metadata được xử lý và branch state.
- Với CodeQL dataflow, finding có thể chuyển dòng hoặc path sau refactor trong khi flow vẫn có rủi ro; cần review semantic.

## 14. SARIF: cấu trúc dùng để liên kết kết quả qua scan

SARIF là định dạng trao đổi kết quả static analysis dạng JSON. Một report minh họa rút gọn:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "PINNED_VERSION",
          "rules": [
            {"id": "review-sql-concat"}
          ]
        }
      },
      "results": [
        {
          "ruleId": "review-sql-concat",
          "level": "warning",
          "message": {"text": "Review untrusted input in SQL text."},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "services/orders/src/OrderRepository.java"
                },
                "region": {"startLine": 87}
              }
            }
          ],
          "partialFingerprints": {
            "exampleFingerprint": "synthetic-fp-417"
          }
        }
      ]
    }
  ]
}
```

Đây là **ví dụ dữ liệu giáo dục**, không phải report thật của Semgrep hay CodeQL. Một import pipeline cần xác minh SARIF schema và fields thực do công cụ xuất; lưu full source SHA, ruleset/config version và `report_sha256` trong **scan manifest đi kèm** nếu report không chứa đủ provenance.

### 14.1. Không chấm theo `baselineState` nếu thiếu nguồn tin cậy

Nếu một SARIF report không có `baselineState`, không nên tự điền `unchanged` cho mọi result. Nếu một hệ thống khác điền `new`, nó có thể dựa trên **branch baseline riêng** không trùng snapshot nợ đã phê duyệt. Hãy ghi rõ **so sánh giữa những scan run/commit/ruleset nào**.

## 15. Bộ dữ liệu minh họa: baseline 240 cảnh báo, PR thêm ba tình huống

Giả sử snapshot `B0` ở `commit-c0` có:

| Nhóm | Occurrences | Triage ban đầu |
|---|---:|---|
| SQL concatenation | 40 | Có nhóm cần sửa gấp và nhóm chỉ cần review |
| DOM/HTML sinks | 55 | Cần phân biệt HTML injection và XSS |
| Missing authorization patterns | 65 | Cần policy/owner/tenant test |
| Unsafe configuration/secret handling | 50 | Nhiều loại rủi ro khác nhau |
| Miscellaneous review rules | 30 | Có false positives và findings chưa đủ dữ liệu |
| **Tổng** | **240** | **Không phải 240 lỗ hổng đã xác minh** |

Tại PR `p1`, báo cáo current có 241 occurrences nhưng matcher tìm thấy:

- **B1:** một SQL sink mới nhận input từ route public → có thể `NEWLY_INTRODUCED`.
- **B2:** `innerHTML` cũ đổi từ dòng 30 sang dòng 90 do format → `EXISTING` nếu cùng flow.
- **B3:** rule XSS mới được thêm và phát hiện code không đổi → `NEWLY_DETECTED`, cần triage ngoài phép đếm PR.
- **B4:** một finding SQL cũ biến mất vì file bị thêm vào exclude → `NOT_ASSESSED`, không phải fixed.
- **B5:** một hàm nguy hiểm cũ được gọi thêm từ route user thường → root cause có thể cũ nhưng **exposure/risk vừa tăng**.

Không thể suy kết luận từ phép tính `241 - 240 = 1`; **những trạng thái trên có thể xảy ra đồng thời**, còn tổng occurrences không phản ánh một-một số logical findings.

### 15.1. Sơ đồ quyết định: không suy đoán từ số lượng alert

```mermaid
flowchart TD
    A["Một occurrence trong scan hiện tại"] --> B{"Scan hoàn tất, đủ scope và provenance?"}
    B -- "Không" --> X["BLOCKED / NOT_ASSESSED"]
    B -- "Có" --> C{"Ruleset và model tương thích baseline?"}
    C -- "Không" --> M["NEWLY_DETECTED candidate / rule migration review"]
    C -- "Có" --> D{"Match fingerprint + source/sink cũ?"}
    D -- "Có" --> E["EXISTING, xem thêm reachability mới"]
    D -- "Không" --> F{"Code path mới do PR gây ra?"}
    F -- "Có" --> G["NEWLY_INTRODUCED candidate + security gate"]
    F -- "Không/chưa rõ" --> H["NEEDS_REVIEW: rename, refactor, coverage"]
    E --> I{"Exposure, quyền hoặc impact tăng?"}
    I -- "Có" --> J["EXISTING_BUT_ESCALATED"]
    I -- "Không" --> K["Giữ debt owner/SLA và theo dõi"]
```

**Sơ đồ chỉ dùng để phân loại ứng viên trước triage.** Kết luận cuối vẫn cần ngữ cảnh code, thay đổi rule pack, dữ liệu theo actor/tenant và policy của tổ chức; không tự động cho phép sửa baseline khi xuất hiện nhánh `NEEDS_REVIEW`.

## 16. Pseudocode so sánh baseline: đúng chỗ đơn giản hóa

Một thuật toán so sánh thô theo fingerprint:

```python
# Pseudocode - chưa đủ để xử lý rename, taint trace, rule upgrades.
def provisional_diff(baseline_results, current_results):
    def key(result):
        return (
            result["tool"],
            result["ruleId"],
            result["fingerprint"],
        )

    old = {key(item): item for item in baseline_results}
    new = {key(item): item for item in current_results}

    existing_keys = old.keys() & new.keys()
    new_keys = new.keys() - old.keys()
    missing_keys = old.keys() - new.keys()

    return {
        "matched_existing": [new[k] for k in existing_keys],
        "new_candidates": [new[k] for k in new_keys],
        "missing_candidates": [old[k] for k in missing_keys],
    }
```

**Giới hạn cần nêu rõ:**

1. Không phải mọi result đều có fingerprint ổn định; trùng fingerprint có thể gây **dictionary collision** và gộp sai.
2. Result mới không tự chứng minh **newly introduced**: có thể do rule/version/coverage hoặc symbol mapping đổi.
3. Result “missing” không tự chứng minh **fixed**: có thể do exclude hoặc failed scan.
4. Nhiều occurrences cùng logical finding cần được giữ riêng để không mất dấu.
5. Cần review **modified hot paths**, source–sink, rule changes và baseline approval.

Vì thế output từ hàm trên chỉ là **danh sách ứng viên**, không phải verdict security tự động.

### 16.1. Thuật toán production cần kiểm tra điều kiện tiên quyết trước khi so

```text
preflight:
  sourceSHA(base) và sourceSHA(current) có thật
  tool/ruleset/query-pack versions có thể đối chiếu
  module/language/file coverage đủ và có ghi exclusions
  report hash khớp, scan completed, không timeout
  pipeline không chạy từ checkout không tin cậy với quyền cao

then:
  match tool fingerprints + rule + path/symbol + source/sink
  classify exact matches, candidates, rule-change discoveries
  review unchanged-code new exposure và touched sensitive paths
  apply approved policy gates

else:
  BLOCKED hoặc NEEDS_REVIEW, không ghi PASS
```

## 17. Security gate: “không tạo thêm nợ” có giới hạn nào?

Một chính sách minh họa:

| Finding | Gate trên PR | Lý do |
|---|---|---|
| **Mới, mức Critical/High, confidence đủ và scope đúng** | `FAIL` hoặc security review chặn merge theo policy | Không thêm lỗ hổng nghiêm trọng |
| **Mới, mức Medium** | Review trong PR; chặn hoặc SLA tùy policy | Ngăn nợ mới, tránh tắc nghẽn do false positives |
| **Mới, Low/informational** | Ghi cảnh báo, owner, deadline phù hợp | Không bỏ qua nhưng không nhất thiết chặn |
| **Existing và chưa sửa** | Không tự chặn mọi PR, vẫn theo debt plan | Legacy debt đã được kiểm kê |
| **Existing Critical có evidence khai thác** | Có thể vẫn chặn release/escalate | Baseline không tự cấp miễn trừ |
| **Finding cũ nhưng code mới làm tăng exposure** | Review lại, có thể chặn | Rủi ro vừa thay đổi dù root cause cũ |
| **False positive có quyết định hợp lệ** | Suppress có giới hạn và hạn | Không bắt team sửa thứ không phải bug |
| **Rule migration: newly detected** | Lập hàng triage riêng; emergency gate nếu rất nghiêm trọng | Không gắn nhầm lỗi vào PR |
| **Scan lỗi/thiếu scope** | `BLOCKED` | Không được hợp thức hóa output rỗng |
| **Accepted risk hết hạn** | Reopen/review | Ngoại lệ không có hiệu lực mãi |

**Không dùng “severity ≤ Low” như điều kiện bỏ qua tất cả.** Đôi khi một rule Low nằm trên tài sản nhạy cảm và bị xếp sai context. Gate phải có đường review/override có audit, không dựa một trường severity do scanner tạo.

### 17.1. Phân biệt gate kỹ thuật và quyết định release

PR gate có thể cho merge một thay đổi không tạo nợ mới, trong khi release gate vẫn có thể chặn **vì một legacy finding nghiêm trọng đã được xác minh**, một incident, thiếu kiểm thử quyền hoặc policy bắt buộc. Đây là hai quyết định khác nhau. Không nên coi `PR SAST PASS` là `production release safe`.

## 18. Quy tắc “code bị chạm” và cải thiện dần

Một chiến lược bổ sung là yêu cầu **đánh giá các findings tồn đọng khi code gần chúng được sửa**. Mục tiêu là giảm nợ theo thời gian, nhưng phải tránh quy tắc quá thô:

| Chính sách | Ưu điểm | Rủi ro |
|---|---|---|
| Chỉ chặn findings phát sinh trong PR | Ít gây tắc nghẽn | Lỗi cũ vẫn tích tụ, code mới tăng reachability |
| “Boy scout”: sửa finding cũ khi đụng hàm | Giảm nợ từng phần | PR nhỏ có thể thành refactor lớn và tăng rủi ro |
| Review finding cũ ở module được sửa | Có cơ hội đánh giá lại | Cần owner/triage, không nên buộc sửa mọi Low |
| Chặn mọi finding trong file bị chạm | Rất đơn giản để triển khai | Một thay đổi comment có thể bị chặn bởi hàng trăm lỗi cũ |
| Rule-based hotspot policy | Tập trung vùng auth, payment, deserialization | Phải quản lý hotspot và audit ngoại lệ |

**Khuyến nghị thiết kế:** áp **review bắt buộc theo rủi ro** cho auth, data access, payment, deserialization và các sensitive sinks; không máy móc “đụng một dòng = sửa mọi vấn đề trong file”. Nếu PR tạo thêm đường gọi tới hàm cũ nguy hiểm, phải kiểm tra **reachability mới** ngay cả khi SAST diff không báo ở dòng hàm.

## 19. Nợ tồn đọng phải có owner, ưu tiên và thời hạn

Một backlog không có người sở hữu chỉ là **danh sách cảnh báo**. Mỗi logical finding đáng chú ý nên được liên kết với:

| Trường | Nội dung cần có |
|---|---|
| `finding_id` | ID có thể tra cứu qua scan |
| `owner/team` | Nhóm chịu trách nhiệm xác minh/khắc phục |
| `asset/service` | Hệ thống, dữ liệu và workflow bị ảnh hưởng |
| `root_cause` | SQL sink, auth guard, unsafe DOM sink... |
| `technical_severity` | Phương pháp/phiên bản chấm, không chỉ nhãn |
| `business_impact` | Dữ liệu/tài khoản/nghiệp vụ và blast radius |
| `exploitability/preconditions` | Role, exposure, route và các guard |
| `confidence` | Observed/plausible/unknown, bằng chứng |
| `decision` | Confirmed, false positive, needs review, accepted risk... |
| `due_date` | SLA theo chính sách và mức rủi ro |
| `evidence/last_seen` | Commit, ruleset, scan run và retest |
| `exception_expiry` | Nếu có ngoại lệ, phải có hạn |

### 19.1. Ưu tiên sửa theo nguyên nhân và tài sản

Một finding lặp lại trong 50 endpoint do cùng mapper chung có thể được khắc phục bằng **một thay đổi chính sách ở service**, hiệu quả hơn sửa từng alert. Tuy nhiên, khi gộp logical findings cần giữ occurrence và test coverage để biết **đường nào đã thực sự được sửa**.

## 20. Suppression không phải là baseline

Một số công cụ hỗ trợ suppress hoặc ignore findings. Điều này hữu ích với false positives đã được review, nhưng **không phải cơ chế mặc định để xử lý nợ lớn**.

Ví dụ một chú thích trong mã:

```javascript
// Ví dụ minh họa: comment tắt rule có thể khiến scanner im lặng.
// nosemgrep: javascript.lang.security.audit.unsafe-innerhtml
element.innerHTML = userInput;
```

**Đây là cách che cảnh báo, không phải fix.** Nếu giá trị `userInput` chưa được xử lý đúng context, rủi ro vẫn còn. Không nên sinh tự động hàng nghìn `nosemgrep` hoặc tạo một exclude toàn repo chỉ để CI xanh.

### 20.1. Khi suppression có thể hợp lệ

Một false positive đã được xác minh có thể được ghi:

```yaml
# Record triage nội bộ - không phải syntax ignore của công cụ.
logical_finding_id: SEC-417
decision: FALSE_POSITIVE
rule_id: review-dom-sink
scope:
  module: web/customer-ui
  symbol: StaticHelpRenderer.render
reason: Source là HTML constant được server kiểm soát và đã review.
reviewed_commit: "<REVIEWED_COMMIT_SHA>"
evidence:
  - "source-flow-review"
  - "browser-rendering-test"
reviewer: appsec-reviewer
expires_on: "2027-02-28"
reopen_if:
  - source_becomes_user_controlled
  - renderer_changed
  - ruleset_updated
```

Các giá trị là dữ liệu minh họa. Một quyết định chỉ có hiệu lực với **phạm vi, lý do và điều kiện đã review**, không tự mở rộng cho mọi `innerHTML` hoặc mọi lần đổi source. `ACCEPTED_RISK` cho lỗi thật cần **quy trình phê duyệt riêng**, không đánh đồng với false positive.

## 21. Cập nhật baseline: hành động có phê duyệt, không phải nút reset

Những lý do hợp lệ để tạo **baseline revision mới** gồm:

1. Hoàn tất triage một nhóm legacy findings, xác minh fixes, đóng nợ đã sửa.
2. Thay ruleset/query packs và cần phân loại những findings newly detected.
3. Thay phạm vi module sau tái cấu trúc repository, có migration mapping và coverage review.
4. Hợp nhất nhiều debt snapshots sau chuyển service, vẫn giữ lịch sử trace.
5. Điều chỉnh accepted-risk/suppression theo phê duyệt và hạn.

### 21.1. Checklist khi cập nhật

- Report mới đã complete; tool/ruleset/scope/commit và hash đã xác nhận.
- Có **diff về danh sách logical findings** với snapshot cũ.
- Các **new candidates** không bị tự thêm vào nợ cũ mà chưa triage.
- Các **missing candidates** không tự gắn `FIXED` khi file bị loại khỏi scan.
- Quyết định thay đổi severity, owner hoặc exception có audit trail.
- Có review/approval của security policy owner theo quy định.
- Snapshot cũ được giữ để có thể so lại và phục vụ kiểm toán.

**Chống baseline laundering:** nếu một bot tự cập nhật baseline trên mỗi merge, một lỗi nghiêm trọng vừa lọt vào main có thể trở thành “existing” không được ai xem xét. Cần tách **quét main thường xuyên** khỏi **duyệt baseline debt**.

## 22. Khi nâng ruleset: phân biệt cải thiện detection với regression

Một nâng cấp Semgrep rule pack hoặc CodeQL queries có thể khiến:

- Số findings tăng do **new sources/sinks** được mô hình hóa.
- Số findings giảm do rule được tinh chỉnh hoặc đổi ID.
- Dataflow trace thay đổi khi analyzer cập nhật framework support.
- Severity/confidence thay đổi theo metadata ruleset.

### 22.1. “Dual run” là một biện pháp chuyển đổi an toàn

Trong một khoảng ngắn có kiểm soát:

1. Quét **cùng commit và scope** bằng ruleset `R-old` và `R-new`.
2. So outputs và xác định findings **do rule coverage mới**.
3. Triage những phát hiện mức chặn, không đợi đến lúc đưa rule mới vào PR gate.
4. Duyệt policy migration, cập nhật matcher/rule ID mapping.
5. Chuyển gate sang `R-new`, ghi rõ mốc thay đổi để biểu đồ xu hướng không hiểu lầm.

Không nên dùng trực tiếp `R-old` baseline và `R-new` current để kết luận các findings ở code không đổi là **newly introduced**.

## 23. Quản lý PR branch, merge-base và source identity

CI của PR có thể chạy trên:

| Loại checkout | Thực tế được quét | Phải ghi |
|---|---|---|
| PR head | Commit cuối nhánh PR | `head_sha`, target/base SHA |
| Synthetic merge commit | Kết quả merge tạm giữa PR và base | `merge_commit_sha`, head/base SHA và source tree |
| Main sau merge | Commit đã thực sự được tích hợp | Main SHA được build |

**Một PR có thể quét head SHA và phát hành một synthetic merge khác.** Nếu gate lấy report từ một tree nhưng release build tree khác, cần kiểm tra phép nối giữa chúng. Đối với compiled code, thay đổi từ base branch có thể ảnh hưởng đường dữ liệu SAST.

```bash
# Minh họa lấy merge base trong checkout có đủ lịch sử Git.
git merge-base <BASE_SHA> <PR_HEAD_SHA>
```

Không dùng `git merge-base` với shallow history thiếu commit rồi mặc nhiên chấp nhận output. Khi CI ở trạng thái **không xác định được diff base chính xác**, báo `BLOCKED` hoặc chạy full scan + review theo policy, thay vì quyết định PR không có issue mới.

## 24. CI/CD an toàn: scanner exit code, artifact và bí mật

Một anti-pattern dễ tạo “xanh giả”:

```bash
# KHÔNG NÊN: mọi lỗi scanner đều bị che.
semgrep scan --config rules/security.yml . || true
```

Khi scanner crash, thiếu file config hoặc mất quyền tải rules, câu lệnh trên cũng khiến step shell trả thành công. **Không nên dùng `|| true` chỉ để CI xanh**. Nếu muốn cho phép findings ở mức nào đó mà job không chặn, dùng cơ chế **tách kết quả quét và gate**: scan phải hoàn tất, report hợp lệ và coverage đạt; policy engine quyết định có chặn findings hay không.

### 24.1. Phân biệt ba trạng thái

| Trạng thái | Biểu hiện | Xử lý |
|---|---|---|
| **Scan succeeded, findings present** | Report hợp lệ, rule chạy đủ scope | Đưa findings tới matcher/triage/gate |
| **Scan succeeded, no findings in scope** | Report hợp lệ, coverage đúng | Không có findings trong phạm vi đó |
| **Scan failed/incomplete** | Config lỗi, DB build thiếu, timeout, checkout sai | `BLOCKED`, không đánh dấu “0 findings” |

### 24.2. An toàn với PR từ nhánh không tin cậy

- Không chạy code PR tùy ý với **production credentials** hoặc quyền viết vào baseline được phê duyệt.
- Lưu dữ liệu nhạy cảm như token Semgrep Code/SCM, query pack access, registry credentials ở secret manager; cấp **least privilege**.
- Tách **scan untrusted PR** và **baseline approval/update** ra workflows/quyền khác nhau.
- Artifact SARIF có thể chứa source snippets, file paths và thông tin phát hiện; áp retention/access control, redact secrets.
- Pin tool/action versions và kiểm tra nguồn rules; không để PR thay policy config để tự nới gate mà không review.
- Với CI shared runners, cách ly environment và không đưa DAST active scan vào production không có phê duyệt.

## 25. Mô hình pipeline: PR gate và debt reduction chạy song song

```mermaid
flowchart TD
    A["Pull request checkout exact SHA"] --> B["SAST Semgrep + CodeQL"]
    B --> C["Scan integrity + coverage + ruleset check"]
    C --> D{"Scan đầy đủ và tương đương baseline?"}
    D -- "Không" --> X["BLOCKED / rule-migration review"]
    D -- "Có" --> E["Fingerprint matching + diff review"]
    E --> F["New / existing / newly detected / escalated"]
    F --> G{"Finding mới mức chặn?"}
    G -- "Có" --> H["FAIL + triage ticket"]
    G -- "Không" --> I["PASS PR theo policy"]
    J["Scheduled full scan main"] --> K["Debt inventory + SLA + owner"]
    K --> L["Triage fixes/suppressions/expiry"]
    L --> M["Approved baseline revisions"]
    M --> E
    I --> N["Build artifact + staging deploy"]
    N --> O["DAST/API regression cho đường rủi ro"]
    O --> P["Release gate riêng với runtime evidence"]
```

**Bản thân PR gate không có nhiệm vụ thay DAST.** CodeQL có thể báo BOLA-related path hoặc Semgrep báo handler nguy hiểm, nhưng quyền owner/tenant, browser behavior và business impact cần được kiểm chứng bằng API/DAST trên **bản ứng dụng thật đang chạy**.

## 26. YAML pseudocode cho một pipeline có baseline

Đoạn sau mô tả **hợp đồng công việc**, **không phải cấu hình chạy ngay** của GitHub Actions, GitLab, Jenkins hoặc nền tảng khác:

```yaml
workflow: sast-baseline-and-pr-gate
stages:
  - name: checkout
    require_exact_sha: true
    require_clean_tree: true
    outputs: [source_sha, target_sha, diff_base_sha]
  - name: sast
    tools: [Semgrep, CodeQL]
    ruleset: pinned-and-approved
    outputs: [reports, tool_versions, scope, coverage, scan_status]
  - name: import_and_validate
    checks:
      - report_schema_valid
      - report_checksum_recorded
      - expected_modules_scanned
      - ruleset_compatible_with_baseline
      - no_scanner_timeout_or_failed_database
  - name: classify
    inputs: [approved_debt_baseline, pr_scan, source_diff]
    outputs:
      - matched_existing
      - candidate_new
      - newly_detected_rule_changes
      - escalated_existing
      - needs_manual_matching
  - name: pr_security_gate
    policy: security-policy-rev-12
    fail_on: confirmed_new_blocking_findings
    block_on: incomplete_scan_or_identity_mismatch
    review_on: ambiguous_matching_or_newly_detected_critical
  - name: publish
    artifacts: [sanitized_report, decision, scan_manifest]
    redact_secrets: true
```

Hệ thống thật phải triển khai script matcher, gate controller, quyền token, source checkout và tool exit handling. **Không được chỉ ghi `fail_on` trong YAML rồi cho rằng đã có enforcement**. Baseline approval chỉ được sửa từ kênh có quyền, không từ artifact do PR tự khai.

## 27. Phân bổ công việc: triage đợt đầu và lộ trình burndown

Khi bắt đầu với hàng trăm finding, có thể đi theo các đợt:

**Đợt 1 — triage tín hiệu quan trọng.** Tìm các trường hợp có nguy cơ lộ dữ liệu, account takeover, hard-coded secret còn hiệu lực, SQL Injection từ external input và authz bypass. Xác định những lỗi cần containment/fix theo SLA; không đợi toàn bộ backlog được phân loại.

**Đợt 2 — gom root causes.** Nhóm những findings có chung mapper, query helper, renderer hoặc authorization service. Review rằng chúng thực sự cùng nguyên nhân; một fix ở thư viện dùng chung có thể loại nhiều occurrences.

**Đợt 3 — phân quyền owner.** Mỗi service/team có danh sách, priority, kỳ vọng fix và khả năng retest. False positives có evidence và ngày xem lại; những gì chưa biết vẫn `NEEDS_REVIEW`.

**Đợt 4 — đưa PR gate vào vận hành.** Chọn ngưỡng bắt đầu hợp lý, nhưng luôn giữ đường escalation với lỗi mức chặn và scanner failure. Ghi ngoại lệ có hạn thay vì tắt gate.

**Đợt 5 — cải tiến liên tục.** Full scan định kỳ, nâng rule có kiểm soát, giảm backlog theo owner, xác minh fixes, đo tỷ lệ reopen và thiếu coverage.

### 27.1. Debt burndown không phải xóa dòng trong CSV

Một finding được đánh dấu fixed khi **nguyên nhân đã sửa và test xác minh theo policy**. Không đếm “đã giảm” nếu file bị exclude hoặc rule bị tắt. Có thể ghi số findings được **reclassified** riêng để phân biệt cải thiện triage với cải thiện mã nguồn.

## 28. Chỉ số đo và dashboard không gây hiểu nhầm

| Metric | Ý nghĩa | Cạm bẫy |
|---|---|---|
| **Verified outstanding logical findings** | Nợ còn tồn sau dedup/triage | Không đồng nhất với raw occurrence count |
| **New findings per PR** | Dấu hiệu PR tạo rủi ro mới trong phạm vi | Bị nhiễu khi ruleset/coverage đổi |
| **Newly detected by rule upgrade** | Chất lượng phát hiện mới | Không quy hết thành “developers introduced” |
| **Confirmed critical overdue** | Lỗi trọng yếu quá hạn xử lý | Không bị che bởi baseline |
| **Median/percentile remediation time** | Tốc độ xử lý nợ đã xác minh | Phải phân biệt fix in source và verified in runtime |
| **False-positive rate by rule** | Chất lượng quy tắc | Không chỉ tính kết quả bị dismiss không có evidence |
| **Scan coverage by module/language** | Phần mã đã được quét thực | `0 alerts` ở module chưa quét không thể coi sạch |
| **Incomplete/blocked scans** | Số lần pipeline không cung cấp bằng chứng | Không tính vào thành công |
| **Rule/scope revision changes** | Mốc biểu đồ cần chú thích | Không so raw count giữa các mốc không tương đương |
| **Reopened findings** | Chỉ báo regression hoặc matcher sai | Cần rà lại fingerprint và root cause |

Đừng chỉ vẽ “findings còn lại giảm từ 240 xuống 20” nếu 200 alerts biến mất vì thư mục vừa được exclude. Một dashboard có ý nghĩa phải cho phép người đọc đối chiếu **source revision, ruleset revision, scope và trạng thái triage**.

### 28.1. Một ví dụ diễn giải xu hướng

| Kỳ | Raw alerts | Verified open | Newly detected do rules | Coverage |
|---|---:|---:|---:|---|
| B0 | 240 | 120 | 0 | 85% module được yêu cầu |
| B1 | 265 | 105 | 40 | 95% |
| B2 | 250 | 82 | 0 | 95% |

B1 có raw alerts tăng nhưng verified open giảm và coverage mở rộng; không tự kết luận an ninh xuống cấp. B2 có thể biểu thị cải thiện nếu verified fixes được kiểm tra và scope không thu hẹp. **Các con số là minh họa, không phải dữ liệu đo được từ kho mã thật.**

## 29. Khi một finding cũ đổi mức rủi ro

Giả sử trước baseline một helper SQL nguy hiểm chỉ được gọi từ batch job nội bộ đã cách ly, nhưng PR mới thêm REST endpoint cho user thường gọi helper ấy. Finding trên dòng helper có thể vẫn giữ fingerprint và được hệ thống phân loại `EXISTING`. Tuy nhiên **reachability/exploit prerequisites thay đổi**, nên rủi ro thực có thể tăng đáng kể.

Đây là lý do cần phối hợp:

1. Diff scan ở code mới.
2. Review call graph/dataflow và đường truy cập mới.
3. Security hotspot policy cho auth, data access, serialization, command execution.
4. Integration/API tests theo role và tenant.
5. Triaging `EXISTING_BUT_ESCALATED` thành hành động cụ thể.

**Baseline không thay thế threat modeling khi kiến trúc thay đổi.** Một lỗi tồn tại lâu không mặc định an toàn hơn lỗi mới.

## 30. Liên hệ SAST baseline với DAST bằng ZAP

SAST baseline trả lời **điểm yếu mã nguồn nào đã được biết tại snapshot và có findings mới sau thay đổi**. DAST trả lời **ứng dụng đang chạy biểu hiện điều gì tại URL, build và cấu hình cụ thể**.

| Câu hỏi | SAST baseline | DAST / API tests |
|---|---|---|
| Finding trong code tồn tại từ bao giờ? | So source revision và fingerprint | Thường không xác định trực tiếp |
| Route có hoạt động trên staging không? | Code path/reachability tĩnh | Xác minh qua HTTP và auth context |
| Có thể đọc dữ liệu tenant khác không? | Tìm guard/call path đáng ngờ | Test A/B/tenant với fixture và oracle |
| DOM XSS có thực thi trong browser? | Theo source–sink | Browser/DAST kiểm chứng hành vi vô hại |
| Fix đã nằm trong image mới chưa? | Scan fix commit | Gắn image digest/deployment và retest |
| Tổng nợ cần xử lý? | Inventory logical findings từ full scan | Một số runtime findings không xuất hiện trong SAST |

Ví dụ ZAP Baseline:

```bash
# Chỉ chạy trên staging được phê duyệt và các đường spider an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline ZAP thường là **spider + passive scan**, khác **baseline SAST** của bài này. Nó không tự tạo account/tenant fixtures, không chứng minh mọi guard BOLA đúng hoặc bản sửa đã được deploy. Crawler dù chỉ dùng GET vẫn có thể gây side effect nếu ứng dụng thiết kế sai. Không biến một `0 alerts` của ZAP thành bằng chứng toàn bộ security debt đã được xử lý.

### 30.1. Hai baseline không nên trộn tên và trạng thái

**“ZAP Baseline Scan”** là tên một kiểu workflow runtime trong ZAP. **“SAST debt baseline”** là snapshot để quản trị findings mã nguồn. Cả hai có chữ baseline nhưng **không cùng nghĩa**, không dùng chung file hay phép đếm.

## 31. Case study: thiết lập baseline cho monorepo có ba nhóm dịch vụ

Một monorepo giả định:

```text
services/orders-api    Java/Spring       110 raw SAST alerts
services/billing-api   Java/Spring        70 raw SAST alerts
web/customer-ui        TypeScript         60 raw SAST alerts
TOTAL                                  240 raw occurrences
```

**Bối cảnh triển khai:**

- Team Orders sở hữu `orders-api` và muốn dùng CodeQL dataflow, Semgrep cho query/auth review.
- Team Billing có rủi ro nghiệp vụ cao, nhưng CodeQL database build lần đầu thất bại.
- Team Web có nhiều `innerHTML` findings, một số chỉ render literal HTML.
- Product muốn bật PR gate ngay mà không khóa toàn bộ phát triển.

### 31.1. Một lộ trình sai

```text
1. Quét chỉ orders-api và web; bỏ billing khỏi report vì build lỗi.
2. Ghi baseline “240 findings, accepted”.
3. Thêm 240 suppressions không có chủ sở hữu hoặc hạn.
4. PR pipeline luôn trả success nếu Semgrep/CodeQL không chạy.
5. Mỗi tuần reset baseline từ main để dashboard xanh.
```

Các lỗi trong cách làm trên: **billing chưa được quét**; không có bằng chứng chấp nhận rủi ro; suppressions che phát hiện mới; scanner lỗi bị xử lý fail-open; baseline laundering.

### 31.2. Lộ trình có thể kiểm tra

1. Ghi coverage: Orders/Web được scan, **Billing `BLOCKED`**; không tính Billing là 0.
2. Dừng xem baseline là “tất cả accepted”; triage trước các mức chặn trong Orders/Web.
3. Sửa build CodeQL của Billing hoặc đưa manual/security review tương đương tạm thời theo policy, có owner và hạn.
4. Tạo snapshot `B0` với commit/rules/coverage và danh sách occurrences; để Billing unassessed nếu chưa hoàn tất, chưa tuyên bố baseline toàn repo.
5. Tạo PR gate cho những module đã có coverage và rule được duyệt; đặt **gate coverage** cho Billing khi sửa vùng liên quan.
6. Quy định mới/cũ/changed exposure, false positive approval, rule upgrade và full-scan cadence.
7. Xác minh tác động thực của các findings trọng yếu bằng API/DAST trên staging đúng digest.
8. Đo cả backlog confirmed, newly detected, blocked scan và verification lead time; không chỉ raw count.

### 31.3. Câu hỏi phản biện

- Nếu fix 20 occurrences bằng một policy guard chung, có thực sự sửa mọi entrypoint không?
- Nếu Semgrep mới phát hiện 15 findings ở Billing sau khi mở coverage, chúng có phải lỗi được tạo bởi PR hiện tại không?
- Nếu CodeQL không còn finding sau khi một module bị exclude, có được tính `FIXED` không?
- Nếu PR đổi feature flag làm một auth route public, có phải legacy risk cần nâng cấp độ dù code sink không đổi?

Các câu trả lời phải dựa trên **scope, code flow và kiểm chứng thực tế**, không chỉ số liệu dashboard.

## 32. Bài tập thực hành: quyết định PR nào được merge

Giả sử debt baseline `B0` có những logical findings:

```yaml
# Fixture tình huống, không phải file thật được scanner tạo.
baseline:
  source_commit: "<B0_SHA>"
  ruleset: security-rules-18
  included_modules: [orders-api, customer-ui]
  findings:
    - id: SEC-101
      rule: sql-concat
      owner: orders-team
      state: CONFIRMED
      priority: HIGH
    - id: SEC-102
      rule: dom-innerhtml
      owner: web-team
      state: FALSE_POSITIVE
      review_expires: "2027-02-28"
    - id: SEC-103
      rule: missing-object-authorization
      owner: orders-team
      state: NEEDS_REVIEW
  unassessed_modules: [billing-api]
```

Các PR:

| PR | Thay đổi | Scan outcome | Bài toán gate |
|---|---|---|---|
| **PR-A** | Đổi copy hiển thị trong customer UI | Không có finding mới; scan đầy đủ | Có thể PASS PR nếu scope/rules đúng |
| **PR-B** | Thêm raw SQL query mới | Semgrep finding mới mức chặn | `FAIL`/review security theo policy |
| **PR-C** | Refactor file có `SEC-101`, finding đổi dòng | Matcher không khớp fingerprint | `NEEDS_REVIEW`, không tự coi mới/fixed |
| **PR-D** | Bật route user thường gọi helper SQL cũ | Fingerprint cũ không đổi | Risk escalated; review reachability |
| **PR-E** | Nâng CodeQL query pack | Thêm nhiều findings trên code cũ | Phân loại newly detected/rule migration |
| **PR-F** | Thay billing API khi CodeQL DB vẫn lỗi | Report SAST rỗng | `BLOCKED`; không tự PASS |

### 32.1. Nhiệm vụ

1. Xác định **PR gate status** của A–F, lý do và bước tiếp theo.
2. Giải thích vì sao `PR-C` không được coi mọi finding mất match là fixed.
3. Giải thích vì sao `PR-D` cần review dù SAST không báo thêm alert mới.
4. Thiết kế phép quét rule-migration dual run cho `PR-E`.
5. Đề xuất cách đưa Billing vào coverage mà **không tự nhận toàn bộ module sạch**.
6. Xác định ai có quyền phê duyệt một accepted-risk exception cho `SEC-101`.
7. Thiết kế một `report manifest` có SHA, scope, rule versions và report hash.
8. Nêu ba metric thể hiện debt burndown thật và không nhầm với giảm vì exclude.

### 32.2. Hướng giải

- **A:** Có thể **PASS theo PR gate** vì không tạo finding mới trong phạm vi đã quét; không hàm ý toàn repo an toàn hoặc backlog đã sửa.
- **B:** **FAIL/review chặn** theo policy vì query mới không an toàn; sửa bằng prepared statements/allowlist cho cấu trúc SQL, không suppress.
- **C:** **NEEDS_REVIEW**; dùng symbol, Git diff, tool fingerprints và code context để phân biệt cùng logical finding.
- **D:** **Review nâng rủi ro**; một sink cũ nhưng mới reachable từ endpoint ngoài có thể là thay đổi bảo mật đáng chặn.
- **E:** Tách **newly detected** khỏi **newly introduced**, dual run cùng commit và scope, triage findings nghiêm trọng.
- **F:** **BLOCKED**, không có bằng chứng CodeQL quét Billing; sửa database build hoặc áp quy trình thay thế được phê duyệt với owner/hạn.

## 33. Acceptance criteria Gherkin cho baseline và PR gate

```gherkin
Feature: Baseline SAST và kiểm soát phát hiện mới trong CI/CD

  Scenario: PR không bị chặn chỉ vì finding tồn đọng đã kiểm kê
    Given debt baseline B0 đã được duyệt với source SHA và ruleset xác định
    And PR chỉ thay đổi mã hiển thị không liên quan finding cũ
    And SAST hoàn tất với cùng phạm vi, ruleset tương thích
    When hệ thống so sánh findings và source diff
    Then không có confirmed new blocking finding
    And PR gate PASS theo policy hiện hành
    And các finding cũ vẫn có owner và hạn xử lý

  Scenario: PR tạo SQL Injection mới bị chặn
    Given baseline không có logical finding tại SQL source-sink mới
    And PR thêm truy vấn dùng input không tin cậy trực tiếp trong SQL text
    When Semgrep hoặc CodeQL ghi nhận và review xác nhận finding mới
    Then PR gate FAIL theo policy security
    And kết quả có rule ID, commit SHA và remediation action

  Scenario: Scanner lỗi không được xem là không có finding
    Given job CodeQL cần build database cho billing-api
    And database build thất bại
    When CI đọc artifact báo cáo không có findings
    Then trạng thái SAST của billing-api là BLOCKED
    And PR gate không tự PASS chỉ vì output rỗng

  Scenario: Không tự coi finding cũ biến mất khi file bị exclude
    Given baseline B0 có finding trong services/orders-api
    And current scan loại toàn thư mục services/orders-api khỏi scope
    When comparator không còn thấy fingerprint cũ
    Then finding được ghi NOT_ASSESSED
    And finding không được tự đóng FIXED_VERIFIED

  Scenario: Nâng ruleset không bị hiểu nhầm thành lỗi mới do PR
    Given baseline B0 dùng ruleset R-old
    And current scan dùng ruleset R-new
    And một finding chỉ xuất hiện khi chạy rule mới trên code không đổi
    When pipeline triage chênh lệch report
    Then finding được phân loại NEWLY_DETECTED
    And cần review theo severity nhưng không tự gán NEWLY_INTRODUCED

  Scenario: Cập nhật baseline phải có quyết định phê duyệt
    Given full scan main mới có các findings chưa được triage
    When job tự động đề xuất baseline revision B1
    Then baseline B0 vẫn bất biến
    And baseline B1 không có hiệu lực trước khi review và approval
    And những findings mới không bị tự chuyển sang accepted debt
```

Gherkin trên chỉ mô tả **hợp đồng hành vi**. Muốn chạy thật cần step definitions, fixture repo/PR, scan report loader, matcher, policy engine, approval store và assertions cụ thể. Cấu hình của từng công cụ và platform có thể khác; không mặc định tên trạng thái ở đây là tên gốc của Semgrep/CodeQL.

## 34. Checklist đưa baseline vào vận hành

- [ ] Đã phân biệt **debt baseline** với **PR diff baseline**.
- [ ] Baseline ban đầu gắn commit SHA đầy đủ, clean checkout và source tree có thể tái hiện.
- [ ] Semgrep/CodeQL versions, ruleset/query packs và config được quản lý/pin theo policy.
- [ ] Scan ghi rõ included/excluded modules, languages, source scope và lý do loại trừ.
- [ ] CodeQL database chứa đầy đủ code được kỳ vọng; missing module được ghi `BLOCKED/NOT_ASSESSED`.
- [ ] Có scan manifest chứa tool, source SHA, rule/scope revisions, report checksum và timestamp.
- [ ] Occurrence ID và logical finding ID được phân biệt; path/line không phải fingerprint duy nhất.
- [ ] Matching xử lý rename/refactor, tool ID changes và source–sink trace khi cần.
- [ ] `NEWLY_DETECTED` do rule upgrade không bị coi là `NEWLY_INTRODUCED` do PR.
- [ ] Finding biến mất vì exclude/timeout không bị tự đánh dấu `FIXED`.
- [ ] PR gate phân biệt scanner failure, legitimate zero findings và findings mức chặn.
- [ ] Không dùng `|| true` hoặc auto-ignore để che scanner failure.
- [ ] PR từ nhánh không tin cậy không thể sửa baseline được phê duyệt hoặc lấy production secrets.
- [ ] Những findings Critical/High tồn đọng có owner, SLA và risk review; không được mặc định chấp nhận.
- [ ] Có review các hot paths/entrypoints bị chạm, không chỉ dòng finding mới.
- [ ] Suppression false positive có bằng chứng, reviewer, phạm vi và hạn kiểm tra lại.
- [ ] Accepted risk được quản lý riêng với false positive/fixed, có phê duyệt và thời hạn.
- [ ] Baseline revision mới qua approval, không tự overwrite từ main để “reset” debt.
- [ ] Full scan main theo lịch và theo sự kiện ruleset/scope thay đổi.
- [ ] Metrics phân biệt raw occurrences, verified debt, newly detected, incomplete scans.
- [ ] Có kế hoạch burn-down dựa trên root causes, owner và mức độ ảnh hưởng.
- [ ] SAST findings nghiêm trọng có đường kiểm chứng bằng API/DAST trên đúng artifact deploy.
- [ ] OWASP ZAP Baseline workflow không bị nhầm với SAST debt baseline.
- [ ] CI lưu report đã redact với quyền/retention phù hợp; không để token/PII trong artifacts.
- [ ] Merge/release decisions có audit trail, owner và bằng chứng identity/coverage.

## 35. Tổng kết

**Thiết lập baseline SAST cho kho mã có nhiều lỗi tồn đọng** không có nghĩa **bỏ qua tất cả lỗi cũ**. Đó là cách xây một mốc được quản trị để **ngăn nợ bảo mật mới theo chính sách**, đồng thời theo dõi và giảm dần các vấn đề đã biết. Cần phân biệt **snapshot nợ tồn đọng** với **commit so sánh PR**, ghép finding bằng fingerprint và ngữ cảnh, xác minh thay đổi ruleset/scope, không đánh dấu “fixed” nếu scan thiếu coverage, và không cập nhật baseline tự động để che lỗi mới.

Trong **DEVSECOPS_SAST_DAST**, sử dụng **Semgrep và CodeQL** để tạo full scans, diff-aware analysis và SARIF/JSON evidence; quản lý false positives, suppressions, owner và security exceptions có hạn; thiết kế CI/CD **fail closed khi scan identity/coverage sai**. Kết hợp **OWASP ZAP và API/browser tests** trên staging có dữ liệu tổng hợp để xác minh những finding cần chứng cứ runtime. **Một baseline tốt giúp đội tiếp tục phát triển mà vẫn giảm nợ thực và không hợp thức hóa lỗ hổng mới chỉ vì dashboard trông sạch hơn.**
