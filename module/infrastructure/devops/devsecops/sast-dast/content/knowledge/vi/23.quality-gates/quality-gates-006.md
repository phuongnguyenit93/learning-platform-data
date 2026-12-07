# Ngăn giảm mức nghiêm trọng hoặc tắt quy tắc để vượt cổng

Trong DevSecOps, **cổng chất lượng (quality gate)** giúp nhóm ngăn thay đổi mang rủi ro bảo mật chưa được xử lý đi vào nhánh hoặc môi trường cần bảo vệ. Nhưng cổng chỉ hữu ích nếu **chính sách kiểm tra không dễ bị thay đổi để kết quả chuyển từ đỏ sang xanh mà rủi ro vẫn còn**. Một người có thể hạ severity của một rule Semgrep từ `ERROR` xuống `INFO`, bỏ query CodeQL khỏi suite, tăng số lượng finding được chấp nhận, xóa đường dẫn khỏi phạm vi quét, hoặc cấu hình ZAP chỉ kiểm trang công khai. Dashboard lúc đó có thể báo “PASS”, trong khi code và ứng dụng không an toàn hơn.

Bài **“Ngăn giảm mức nghiêm trọng hoặc tắt quy tắc để vượt cổng”** thuộc chương **Cổng chất lượng** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu của module, người học cần phân biệt **SAST** với **DAST**, chọn kỹ thuật phát hiện lỗi ở mã và ứng dụng đang chạy, đọc/xác minh kết quả, xử lý cảnh báo sai, tích hợp **Semgrep, CodeQL, OWASP ZAP** vào **CI/CD**. Ở đây, trọng tâm là **bảo vệ tính toàn vẹn của chính phép kiểm và quyết định gate**, không biến công cụ quét thành một hình thức kiểm tra có thể tùy ý vô hiệu hóa.

> **Nguyên tắc chính:** Muốn vượt một security gate, phải **giảm rủi ro có bằng chứng hoặc đi qua quy trình chấp nhận ngoại lệ có thẩm quyền**. Không được làm gate xanh bằng cách giảm severity không có cơ sở, tắt rule, che findings, bỏ scope, sửa báo cáo hoặc làm scanner không chạy.

Bài học dùng ví dụ mã, báo cáo và cấu hình **minh họa**. Các lệnh là tham khảo cho môi trường được cấp phép; không chạy scan thực, không chỉnh chính sách của hệ thống đang vận hành và không thực hiện vòng QA học thuật ở bước soạn tài liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **mô hình đe dọa đối với security quality gate**: người sửa code hoặc cấu hình có thể thay đổi thứ mà hệ thống dùng để đánh giá chính thay đổi ấy.
2. Phân biệt **severity kỹ thuật, scanner severity, confidence, CVSS, priority, status và policy decision**; nhận diện severity downgrade thiếu bằng chứng.
3. Phát hiện đường vượt gate: **disable rule/query, nới exclusions, suppression/baseline poisoning, đổi threshold, skip job, parse report thành rỗng, giảm DAST coverage**.
4. Bảo vệ **policy-as-code** bằng quyền sở hữu, phê duyệt độc lập, branch protection và nguồn chính sách tin cậy.
5. Dựng **hai gate tách biệt**: scan integrity/coverage trước, finding/risk policy sau.
6. Giữ bằng chứng **raw alerts**, số findings bị filter, rule IDs, query packs, source/operation inventory và artifact provenance.
7. Thiết kế **exception/risk acceptance** có ID, owner, phạm vi tối thiểu, lý do, hạn hết và điều kiện đánh giá lại.
8. Kết hợp **Semgrep, CodeQL, ZAP** mà không ép các thang severity khác nhau thành một số duy nhất sai bản chất.
9. Viết các **policy regression tests** phát hiện việc làm yếu rule, thay đổi severity, thu hẹp source scope hoặc báo cáo thiếu.
10. Ứng phó với trường hợp gate bị bypass, có finding thật nhưng scan không chạy, hoặc một thay đổi chính sách hợp lệ cần triển khai khẩn.

## 1. Quality gate bảo vệ điều gì?

Một quality gate là một **quyết định có điều kiện** dựa trên bằng chứng từ quá trình kiểm tra. Ví dụ tổ chức có thể đặt:

- SAST bắt buộc kiểm source Java/Kotlin với bộ quy tắc bảo mật được duyệt.
- CodeQL phải tạo database hợp lệ, chạy security queries tương ứng và xuất SARIF có thể đọc.
- DAST staging phải đến được các API trọng yếu qua tài khoản test hợp lệ, hoàn tất các phép kiểm đã cấp phép.
- Những finding mới đã xác nhận ở mức rủi ro cao phải được sửa, giảm thiểu có bằng chứng hoặc phê duyệt ngoại lệ hợp lệ.
- Nếu công cụ **không chạy đủ**, quyết định là **ANALYSIS_INCOMPLETE**, không phải “0 issues”.
- Những thay đổi chính sách làm giảm phạm vi kiểm phải được review bởi chủ sở hữu an ninh độc lập.

### 1.1. Ba lớp quyết định khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Analysis integrity gate** | Có kiểm đúng và đủ phạm vi dự kiến chưa? | Semgrep 0 files scanned → FAIL |
| **Finding policy gate** | Với findings thực quan sát, chính sách có cho phép thay đổi tiếp tục không? | Một finding High mới chưa được triage → BLOCK |
| **Governance gate** | Chính sách, rule, suppression, baseline hoặc quyền CI có bị thay đổi không được phép không? | Rule critical bị disable trong PR → BLOCK |

Nếu thiếu lớp thứ ba, người sửa code có thể sửa luôn **tiêu chuẩn đánh giá code**, rồi dễ dàng vượt hai lớp đầu.

### 1.2. Không phải gate nào cũng bắt buộc chặn merge

Một tổ chức có thể triển khai gate ở nhiều mức:
- **Advisory:** hiển thị và yêu cầu triage, chưa block.
- **Required:** chặn merge/deploy khi không đạt.
- **Manual approval:** cần người có thẩm quyền quyết định ngoại lệ.
- **Emergency path:** quy trình giảm rủi ro/triển khai khẩn có ghi nhận và review hậu kiểm.

Điều quan trọng không phải “chặn mọi cảnh báo”, mà là **hệ thống diễn đạt đúng mức độ đảm bảo và người có quyền thay đổi**. Một gate cảnh báo không nên được mô tả thành bảo đảm phát hành.

## 2. Mô hình đe dọa: code được kiểm có thể ảnh hưởng công cụ kiểm

Hình dung người đóng góp được phép tạo pull request thay đổi:
- Mã ứng dụng.
- `.semgrepignore` hoặc `.gitignore`.
- Các file rule YAML.
- CodeQL config/query pack.
- ZAP context và scan policy.
- Script CI đọc report.
- Workflow định nghĩa job nào bắt buộc.
- Danh sách baseline hoặc suppressions.
- Severity mapping trong dashboard.

Nếu CI **chạy scripts và policy từ chính PR chưa được phê duyệt**, một thay đổi có lỗi có thể đi kèm thay đổi làm vô hiệu phép kiểm.

```mermaid
flowchart TD
    A["PR chứa code mới"] --> B["Thay đổi code có rủi ro"]
    A --> C["Thay đổi rule / config / ignore / workflow"]
    C --> D["Scanner quét ít hơn hoặc gate dễ hơn"]
    B --> E["Report hiển thị ít/không alerts"]
    D --> E
    E --> F{"CI chỉ xem số alerts?"}
    F -- "Có" --> G["BYPASS: merge/deploy dù rủi ro không giảm"]
    F -- "Không" --> H["Integrity + policy-change review"]
    H --> I["Phê duyệt độc lập hoặc BLOCK"]
```

### 2.1. Tác nhân không nhất thiết có ý xấu

Gate bị làm yếu có thể do:
- Developer muốn sửa một false positive gấp.
- Người bảo trì đổi version scanner nhưng quên cấu hình.
- Template pipeline tự động thay flags.
- Tối ưu thời gian build bằng cách bỏ module.
- Thêm baseline từ report cũ mà không review.
- Chi nhánh release dùng workflow cũ.
- Tình huống áp lực deadline khiến một người bật `continue-on-error`.

Vì vậy thiết kế phải ngăn **bypass vô tình lẫn có chủ đích**, đồng thời cung cấp lối xử lý false positive hợp lệ.

### 2.2. Trust boundary cần bảo vệ

**Nguồn được kiểm** và **chính sách quyết định đạt/không đạt** không nên có cùng mức tin cậy khi pull request chưa được review. Ví dụ:
- PR code là đầu vào chưa tin cậy.
- Rule/config chính thức đến từ nhánh/kho chính sách được bảo vệ.
- Policy evaluator và CI runner được quản lý độc lập.
- Người xin ngoại lệ không tự duyệt ngoại lệ của chính mình.
- Kết quả phải gắn với đúng commit, config revision và tool version.

Một file `policy.yml` nằm trong repository không mặc nhiên là **nguồn chính sách tin cậy** nếu chính PR có thể sửa nó trước khi check.

## 3. Phân biệt severity, confidence, CVSS và priority

Thường có ít nhất bốn loại dữ liệu cần tách:

| Dữ liệu | Diễn giải | Sai lầm khi dùng làm gate |
| --- | --- | --- |
| **Scanner severity/risk** | Mức do rule/tool gán theo chính sách riêng | Coi mọi `WARNING` tương đương CVSS Medium |
| **Confidence/precision** | Mức tin cậy của bằng chứng | Hạ confidence đồng nghĩa làm giảm tác động |
| **CVSS** | Metric/vector đánh giá đặc tính kỹ thuật lỗ hổng có version | Sửa score bằng tay để qua threshold |
| **Business priority** | P0–P3 theo ngữ cảnh và policy tổ chức | Đổi priority thành P3 chỉ để merge |

Ví dụ:
- Semgrep rule có thể ghi `severity: ERROR`, `WARNING` hoặc `INFO` theo cấu hình và phiên bản rule.
- CodeQL query metadata có thể chứa `security-severity` hoặc precision; SARIF `level` có thể được exporter biểu diễn khác.
- ZAP có các trường **risk** và **confidence** cho alerts, không phải trực tiếp một CVSS vector.
- Một CVE có CVSS v3.1/v4.0 từ nguồn advisory; việc quyết định áp dụng cho runtime deployment cần **applicability**.

### 3.1. Vì sao “đổi 9.8 thành 6.8” không phải remediation?

Nếu cùng code, cùng đường khai thác, cùng scope và không có kiểm soát bù mới, thay score trong report **không làm rủi ro biến mất**.

Có thể có lý do hợp lệ để **đánh giá lại**:
- Phát hiện scanner đã áp vector sai.
- Điều kiện quyền, tác động hoặc tính áp dụng thay đổi có bằng chứng.
- Vendor/NVD cập nhật advisory được xác minh.
- Chấm Environmental score dựa trên điều kiện triển khai đúng công thức và version.

Nhưng cần lưu **giá trị cũ, giá trị mới, version/vector, căn cứ, người review và timestamp**. Không thay trực tiếp dữ liệu nguồn mà không có audit trail.

### 3.2. Độ nghiêm trọng không có tính bắc cầu giữa công cụ

Một rule Semgrep `ERROR` không tự là ZAP `High` hoặc CVSS `9.0`; CodeQL `warning` trong SARIF không mặc nhiên là finding business priority P2.

Muốn dùng chung quality gate, cần có **mapping có phiên bản**, được phê duyệt, cùng dữ liệu raw để giải thích quyết định. Không “chuẩn hóa” bằng cách mất thông tin gốc.

## 4. Các cách vượt gate phổ biến

| Nhóm bypass | Thao tác dễ gặp | Hậu quả cần phát hiện |
| --- | --- | --- |
| **Severity downgrade** | `ERROR` → `WARNING` hoặc High → Low | Finding vẫn có nhưng không đạt ngưỡng block |
| **Disable/remove rule** | Bỏ rule/query khỏi config | Loại lỗi quan trọng không được kiểm |
| **Weaken pattern/query** | Rule vẫn tồn tại nhưng chỉ match trường hợp hẹp hơn | Rule count không đổi nhưng coverage giảm |
| **Scope reduction** | Bỏ `src/security`, exclude `*.java` | Mã quan trọng không được phân tích |
| **Suppress/baseline abuse** | Thêm wildcard suppression, tạo baseline từ kết quả mới | Findings bị ẩn |
| **Threshold tuning** | Chỉ block Critical thay vì High | Chính sách gate yếu hơn |
| **Job skip/timeout masking** | Thêm path filter, `continue-on-error`, `|| true` | CI xanh khi scanner không chạy |
| **Wrong artifact** | Quét commit cũ hoặc staging image cũ | Không kiểm thay đổi mới |
| **Report tampering** | Parser lỗi trả `[]`, chỉ lưu filtered results | Dashboard hiển thị zero giả |
| **DAST downgrade** | Tắt active checks, mất auth, chỉ crawl login | Không có coverage runtime |
| **Credential failure** | Token hết hạn khiến mọi request private bị `401` | “0 alerts” trên sai trạng thái |
| **Approval bypass** | Người sửa code tự approve exception | Không có phân tách trách nhiệm |

Bảng là **mô hình rủi ro phòng vệ**, không phải hướng dẫn qua mặt chính sách của một tổ chức cụ thể. Mục đích là thiết kế gate phát hiện và ngăn những thay đổi trên.

## 5. Thay đổi được phép và thay đổi làm yếu bảo vệ

Không phải mọi thay đổi severity/rule đều sai. Một false positive được chứng minh có thể cần:
- Sửa pattern/query để giảm noise.
- Điều chỉnh precision/severity theo đặc tính thực.
- Thay rule cũ bằng rule mới chất lượng hơn.
- Loại source generated/vendor ngoài chính sách.
- Ghi exception có phạm vi và thời hạn.

### 5.1. Các tiêu chí cho thay đổi hợp lệ

1. Có **issue/PR riêng** hoặc phần thay đổi policy được đánh dấu rõ.
2. Giải thích **vì sao rule hiện tại sai hoặc quá rộng**.
3. Có **positive/negative test fixtures** cho rule.
4. So sánh **trước/sau**: số files, rule matches, false positives, false negatives có thể tái hiện.
5. Chỉ ra loại lỗi/entrypoint nào còn được bảo vệ.
6. Có người **sở hữu chính sách bảo mật** phê duyệt độc lập.
7. Có rollout plan cho nhiều branch/deployment.
8. Không làm mất dữ liệu raw và audit log.
9. Có phương án rollback policy nếu phát hiện regression.
10. Nếu là exception, có scope và expiry.

### 5.2. Thay rule chứ không chỉ xóa

Nếu rule A bị noisy và rule B có precision tốt hơn:
- Giữ mapping `A → B` và lý do.
- Chạy cả hai trên **test fixtures** trước khi chuyển chính sách.
- Xác minh B vẫn phát hiện những mẫu rủi ro quan trọng của A.
- Review các findings cũ chưa đóng mà A đã phát hiện.
- Duy trì regression tests.
- Ghi thời điểm và revision policy chuyển đổi.

**Rule count giảm không nhất thiết xấu**, nhưng **mất coverage mà không có phân tích là vấn đề**.

## 6. Policy-as-code phải là một đối tượng được bảo vệ

Policy-as-code có thể gồm:
- Quy tắc Semgrep và file cấu hình quét.
- CodeQL query packs, query suites và build/extraction scope.
- ZAP context, passive/active scan policy, operation inventory và accounts.
- Bộ chuyển đổi severity và risk ranking.
- Gate thresholds.
- Exclusions/ignore patterns.
- Suppression và risk acceptance records.
- Script parse/gộp SARIF/JSON.
- Workflow CI, triggers, required checks, permissions, artifact handling.
- Quy tắc kiểm scan completeness.

### 6.1. Version mọi thành phần quan trọng

Một lần chạy nên lưu:
- `policy_revision` hoặc immutable digest.
- `rule_set_revision`.
- `scanner_version` và add-ons/query packs.
- `gate_evaluator_revision`.
- `source_commit` và `target_image_digest`.
- `baseline_revision`.
- `exception_registry_revision`.
- `scan_run_id`.

Không cần đưa bí mật vào metadata. Những giá trị này giúp đối chiếu vì sao cùng mã nguồn lại có kết quả khác khi rule hoặc pipeline thay đổi.

### 6.2. Bảo vệ nơi lưu chính sách

Các lựa chọn thiết kế:
- Kho `security-policy` riêng với quyền merge hạn chế.
- Branch mặc định có code ownership và required reviews.
- CI lấy policy từ một **immutable, trusted revision** không do PR tự quyết định.
- Build/gate evaluator được đóng gói trong action/container có digest được quản lý.
- Sign/attest artifacts khi mô hình đe dọa yêu cầu.
- Log những lần sửa rule, exclude, threshold, workflow.
- Independent reviewer cho thay đổi ảnh hưởng khả năng block release.

**Chỉ đặt CODEOWNERS không đủ** nếu branch protection/ruleset không yêu cầu code owner approval hoặc người có quyền quản trị có thể bypass. Kiểm cấu hình bắt buộc trên hệ thống Git/CI thật.

## 7. Phân tách quyền: người viết code không tự duyệt chính sách cho code đó

Một mô hình trách nhiệm có thể gồm:

| Vai trò | Được làm | Cần hạn chế |
| --- | --- | --- |
| Developer | Đề xuất fix, test, false-positive evidence | Không tự vô hiệu gate bắt buộc |
| Security rule maintainer | Tạo/sửa rule và test fixtures | Không tự chấp nhận rủi ro của sản phẩm thay owner |
| Product/service owner | Cung cấp ngữ cảnh, xử lý findings | Không tự duyệt bypass chính sách bảo mật cấp tổ chức |
| Risk approver | Đánh giá và chấp nhận ngoại lệ trong phạm vi quyền | Không để chính người xin tự phê duyệt |
| CI/platform admin | Bảo vệ runner, permissions, status checks, artifacts | Không biến admin override thành đường thường ngày |
| Auditor/reviewer | Kiểm bằng chứng thay đổi, expiry, drift | Không chỉ nhìn dashboard xanh |

### 7.1. Tách quyền không chỉ là “hai người bấm Approve”

Cần bảo đảm:
- Người phê duyệt có quyền độc lập và đúng phạm vi.
- Không cho tác giả PR tự thay CODEOWNERS hoặc ruleset để vô hiệu điều kiện review.
- Re-review khi commit mới làm thay đổi policy sau approval.
- Audit log giữ history.
- Các tài khoản bot/service có quyền phù hợp, không bị code PR chi phối.
- Emergency path có kiểm soát và hậu kiểm.
- Những thay đổi từ fork/untrusted source không được chạy với quyền có thể sửa policy/branch protection.

## 8. “Golden policy” và phạm vi kiểm độc lập với PR

Một cách bảo vệ mạnh là dùng **chính sách chuẩn từ nguồn tin cậy** để quét **mã PR**.

```mermaid
flowchart LR
    P["Protected security-policy revision"] --> Q["Trusted scanner / evaluator"]
    C["Untrusted PR source revision"] --> Q
    I["Approved source/route inventory"] --> Q
    Q --> R["Raw findings + coverage + provenance"]
    R --> G["Integrity gate trước"]
    G --> H["Finding policy gate sau"]
```

Tuy nhiên, cần cẩn trọng:
- Một repository có thể có **file cấu hình local hợp lệ**; phải quy định rõ file nào có quyền ảnh hưởng scan.
- Không chạy script từ PR với credentials giúp sửa chính sách hoặc xóa artifacts.
- “Scanner config được pin” nhưng wrapper shell nằm trong PR và được chạy bằng quyền cao vẫn có thể bị sửa.
- Gate phải biết **đã sử dụng policy nào thực sự**, không chỉ một biến môi trường được in trong log.
- Trusted evaluator cần quyền đọc results và metadata nhưng không nhất thiết quyền deploy production.

### 8.1. PR thay đổi chính sách thì làm thế nào?

Có thể:
1. Detect diff trên rule/query/config/ignore/workflow paths.
2. Chạy policy change validation dưới **trusted evaluator**.
3. Yêu cầu security code owner review.
4. So sánh trước/sau trên fixtures và bộ source/route đại diện.
5. Nếu được chấp thuận, tạo revision policy mới ở nguồn tin cậy.
6. Sau đó scan lại code PR bằng revision đã phê duyệt.
7. Không sử dụng policy mới **chưa được duyệt** làm tiêu chuẩn tự đánh giá PR.

**Trình tự này phá vòng tự-tham-chiếu:** thay đổi rule không tự giúp chính thay đổi đó vượt gate.

## 9. Semgrep: severity downgrade cần bị nhận diện thế nào?

Một rule Semgrep tự quản lý có thể có:

```yaml
rules:
  - id: org.java.review-unsafe-sql
    languages: [java]
    severity: ERROR
    message: Review untrusted SQL concatenation and use parameters.
    metadata:
      category: security
      cwe: ["CWE-89"]
      owner: "appsec"
    pattern: |
      $QUERY = "SELECT " + $USER_INPUT;
```

Đây là **rule heuristic dạy khái niệm**: nó có thể bỏ sót nhiều cách xây SQL nguy hiểm và match những chuỗi không đi tới sink. Không sao chép làm detector SQLi tổng quát.

Nếu một PR đổi `severity: ERROR` thành `severity: INFO`, **việc rule vẫn tồn tại không có nghĩa chính sách giữ nguyên**.

### 9.1. Một policy diff cần phát hiện

| Trường | Cũ | Mới | Kiểm soát |
| --- | --- | --- | --- |
| `id` | `org.java.review-unsafe-sql` | Giữ nguyên | Đối chiếu stable rule ID |
| `severity` | `ERROR` | `INFO` | **DOWNGRADE_REVIEW_REQUIRED** |
| `languages` | `[java]` | `[javascript]` | Coverage reduction |
| `pattern` | Match một mẫu rộng | Match biểu thức hẹp hơn | Semantics cần rule tests |
| `paths.include` | `src/main/java/**` | `src/main/java/demo/**` | Scope bị thu hẹp |
| `paths.exclude` | Bỏ qua generated | Bỏ cả `src/security/**` | Exclusion expansion |
| `metadata.cwe` | `CWE-89` | Bỏ trống | Mất mapping, cần review |
| Rule file | Có | Xóa | **RULE_REMOVED** |

**Không chỉ grep “severity” trong diff**. Một thay đổi pattern, language hoặc scope có thể làm suy yếu rule mà không đổi severity.

### 9.2. Semgrep severity không phải CVSS

Nếu rule có `severity: ERROR`, đó là nhãn do rule config/tool sử dụng. Không tự suy `CVSS=9.0`. Khi rule được hạ severity vì kết quả quá nhiễu:
- Ghi true-positive/false-positive examples.
- Phân tích mức tác động thực và precision.
- Đề xuất điều chỉnh rule hoặc chỉ áp ngoại lệ hẹp.
- Review bởi AppSec.
- Chạy test fixtures và scan before/after.
- Không chỉ hạ để tránh fail build.

### 9.3. Rule vẫn có thể bị “vô hiệu” mà không xóa file

Các kiểu:
- Chỉ áp dụng cho ngôn ngữ không có trong repo.
- Thêm `paths.exclude` rất rộng.
- Thay pattern bằng mẫu khó xuất hiện hoặc không thể xuất hiện.
- Di chuyển file rule ra khỏi config path mà CLI thực load.
- Thay profile `security` bằng `lint`.
- Bỏ scan roots hoặc dùng changed-only khi policy yêu cầu full context.
- Tăng giới hạn size/timeout ngược cách khiến nhiều file bị skipped.
- Thêm ignore file ở root.

Cần **loaded rule inventory + source inventory + positive controls**, không chỉ so hash file rule.

## 10. CodeQL: thay query suite cũng là thay gate

Một workflow CodeQL có thể:
1. Build/trích xuất source thành database.
2. Chạy query suite/query packs.
3. Xuất SARIF.
4. Đưa kết quả vào reporting/gate.

Nếu job vẫn chạy CodeQL nhưng **không chạy các security queries cần thiết**, report rỗng có thể là kết quả hợp lệ theo suite đang dùng nhưng **không đạt yêu cầu bảo mật dự kiến**.

### 10.1. Các thay đổi cần kiểm

| Thay đổi | Dấu hiệu | Biện pháp |
| --- | --- | --- |
| Bỏ query pack | Pack IDs biến mất | Compare trusted required-pack inventory |
| Hạ `security-severity` của custom query | Finding tụt threshold | Independent metadata review |
| Xóa custom query | File/query ID không còn | Detect removal/mapping |
| Sửa query predicate sai | Positive control không match | Query unit tests |
| Đổi database language | Không extract Java | Language/source check |
| Build thiếu module | Service quan trọng không vào DB | Module/source extraction gate |
| Database cache sai revision | SARIF thuộc commit trước | Provenance gate |
| Query failure bị bỏ qua | `results: []` sau error | Query execution integrity |
| SARIF filter/suppression | Visible count 0 | Raw vs filtered counts |
| Chỉ chạy query quality thường | Không còn security suite | Required checks contract |

### 10.2. Ví dụ CLI tham khảo

```bash
# Chỉ minh họa cho dự án Java/Kotlin có build hợp lệ.
codeql database create ./codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-security.sarif
```

CLI, query packs và build command thực tế phụ thuộc phiên bản. Lệnh này **không tự chứng minh bộ rule đáp ứng policy của tổ chức**. Phải kiểm pack/suite được yêu cầu **thật sự thực thi**, logs không có extraction/query failures, và database chứa những module cam kết.

### 10.3. Một query suite có thể được sửa “hợp pháp”

Nếu một query bị thay vì false positive:
- Đưa bằng chứng FP cụ thể.
- Có query tests dương/âm.
- Review tác động tới paths và rule IDs.
- Kiểm module extraction không đổi.
- Giữ old/new finding mapping.
- Nhận phê duyệt đúng policy.
- Có phương án rollback hoặc chạy song song trong giai đoạn chuyển.

Chỉ bỏ query vì “làm CI đỏ” là **bypass**, không phải triage.

## 11. ZAP: không được đổi “có quét” thành “quét đủ”

DAST khác SAST: ZAP cần reach được đúng ứng dụng, route/method, user, tenant và trạng thái. Gate có thể xanh khi:
- Chỉ quét homepage/login page.
- Session hết hạn, request private trả `302/401`.
- Không import OpenAPI/GraphQL operations.
- Passive scan chạy nhưng active checks yêu cầu không bật.
- Exclude nhầm `/api/**` hoặc tất cả URL có query string.
- Rule policy bị đổi risk threshold hoặc disable add-on.
- Request budget quá thấp khiến chưa đến route quan trọng.
- Report xuất trước khi spider/passive queue/active stage hoàn tất.
- Staging image chưa có commit mới.

### 11.1. Hai chiều cần nhìn

| Chiều | Ví dụ check | Rủi ro bypass |
| --- | --- | --- |
| **Scan policy** | Passive/active rules, rule IDs và exclusions | Tắt checks nhưng báo 0 alerts |
| **Reachable scope** | Operation × method × role × tenant × object | Scanner chỉ thấy public login |
| **Completion** | Spider/import/passive/active stages | Báo cáo sớm/timeout |
| **Correct deployment** | Image digest và config revision | Test trên bản cũ |
| **Side effects** | Request budget và route allowlist | “Bật tất cả active” gây hại staging |
| **Report integrity** | Alerts, errors, IDs, timestamps | Parser làm mất alerts |

### 11.2. Không ép bật active scan ở mọi nơi

Một job **passive-only** là hợp lệ nếu policy yêu cầu passive checks. Vấn đề xuất hiện khi tổ chức kỳ vọng targeted active checks mà một thay đổi **âm thầm chuyển** nó thành passive-only và vẫn tuyên bố đủ coverage.

Những operation có nguy cơ side effect như thanh toán, gửi email, xuất dữ liệu hoặc xóa bản ghi có thể **phải exclude khỏi active scanning theo phê duyệt**. Exclusion này nên:
- Rõ operation và lý do.
- Có test bổ sung phù hợp (unit/integration/manual).
- Có owner và review date.
- Không dùng wildcard ẩn mọi API.
- Được tính vào coverage limitations.

**Không vượt gate bằng cách kích hoạt DAST nguy hiểm trên production**. Giải pháp đúng là tạo môi trường và test oracle an toàn, hoặc quy trình exception rõ ràng.

## 12. Suppression và baseline poisoning

Một **baseline** có thể dùng để chỉ xem findings mới so với tập đã biết. Một **suppression** có thể ẩn finding đã triage là false positive hoặc chấp nhận rủi ro có thời hạn. Hai cơ chế rất hữu ích nhưng cũng dễ trở thành đường vượt gate.

### 12.1. Ba con số phải tách

```text
Raw findings in scan:            18
Approved active suppressions:     7
Existing open baseline findings:  8
New actionable findings:          3
Displayed dashboard findings:     0  (nếu UI lọc sai)
```

Dashboard hiển thị 0 trong ví dụ **không được mô tả là 0 raw findings**. Một gate sử dụng “new findings” vẫn phải lưu **total raw, suppressed, existing open, new**.

### 12.2. Cách làm baseline yếu

- Lấy **mọi finding của PR hiện tại** làm baseline mới ngay trước gate.
- Cho developer tự sửa baseline để tất cả findings được gọi là “đã biết”.
- Đặt baseline file ở path do untrusted PR điều khiển.
- Không so baseline với base branch/release được tin cậy.
- Cho suppression wildcard theo CWE hoặc toàn directory.
- Không có expiry/risk owner.
- Mất finding ID khi đổi line number nên dashboard đóng nhầm.
- Không kiểm những findings cũ bị reintroduced.
- Không báo số suppressed findings.

### 12.3. Baseline cần được quản trị như dữ liệu chính sách

Một baseline đáng tin cần:
1. Mốc tham chiếu **được phê duyệt** và có revision.
2. Quy tắc fingerprint/matching minh bạch.
3. Không để PR tự tạo baseline từ kết quả của chính nó.
4. Phân biệt **open, mitigated, accepted, false-positive, fixed**.
5. Giữ history khi finding đổi vị trí/rule.
6. Phát hiện finding đã đóng xuất hiện trở lại.
7. Cập nhật có review, không overwrite bất kỳ lúc nào.
8. Lưu raw report đúng commit để điều tra.
9. Có quy trình xử lý findings cũ có thể vẫn nghiêm trọng.
10. Báo cáo số lượng/tuổi findings trong baseline.

## 13. Exception có kiểm soát không phải “tắt rule cho toàn repo”

Một ngoại lệ hợp lệ giúp tránh block công việc khi có lý do đã được review. Nhưng ngoại lệ phải **nhỏ nhất đủ giải quyết vấn đề**.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `exception_id` | ID duy nhất và liên kết ticket |
| `finding_id/rule_id` | Finding/rule cụ thể được xem |
| `asset_scope` | Service/module/route/commit phù hợp |
| `principal/data_scope` | Vai trò/tenant/object khi liên quan |
| `reason` | FP/NA/mitigation/risk acceptance và bằng chứng |
| `requested_by` | Người yêu cầu |
| `approved_by` | Người có thẩm quyền độc lập |
| `approved_at` | Thời điểm duyệt |
| `expires_at` | Thời hạn, không chấp nhận vô hạn mặc định |
| `compensating_controls` | Control bù nếu có, bằng chứng hiệu lực |
| `revalidation_trigger` | Thay đổi code, exposure, KEV, exploit signals, feature flag |
| `policy_version` | Đã xét theo chính sách nào |
| `audit_record` | Nơi kiểm lịch sử |

### 13.1. Ví dụ cấu trúc ngoại lệ mô tả

```yaml
# Pseudocode governance; KHÔNG phải format của Semgrep/CodeQL/ZAP.
exceptions:
  - exception_id: "SEC-EX-2026-013"
    finding_id: "SAST-ORDER-004"
    rule_id: "org.java.review-unsafe-sql"
    scope:
      service: "orders-api"
      source_path: "src/main/java/example/orders/ReportBuilder.java"
      operation: "GET /api/orders/report"
    classification: "false_positive_pending_rule_refinement"
    evidence: "link-to-approved-source-review"
    requested_by: "orders-team"
    approved_by: "appsec-reviewer"
    approved_at: "2026-12-07"
    expires_at: "2027-01-07"
    revalidate_on:
      - "code-flow-changed"
      - "rule-updated"
    policy_revision: "record-immutable-digest"
```

**Đây là ví dụ, không phải một ngoại lệ đã được cấp phép**. Đừng chỉ thêm text `approved_by: appsec-reviewer` vào PR rồi coi là approval: cần xác thực người duyệt từ một **workflow/registry đáng tin**, ngoài khả năng tự sửa của người yêu cầu.

### 13.2. Không cấp ngoại lệ cho “0 files scanned”

**Scanner không chạy** là **scan integrity failure**, không phải một finding false positive. Không dùng suppression để bỏ qua:
- Build extraction error.
- Rule config invalid.
- 0 source files.
- Authenticated DAST không đăng nhập.
- SARIF parse error.
- Report artifact mismatch.

Nếu chính sách cho phép deploy khẩn khi scanner unavailable, đó phải là **emergency override riêng**, có giới hạn thời gian, chủ sở hữu, biện pháp bù và lịch quét lại.

## 14. Phân quyền duyệt ngoại lệ: tránh self-approval

Một ví dụ quy trình:
1. Developer gửi yêu cầu, đính kèm finding và evidence.
2. Product owner đánh giá **tác động nghiệp vụ**.
3. AppSec/risk approver đánh giá **kỹ thuật và kiểm soát bù**.
4. Hệ thống tạo một exception record có **signature/approval audit**.
5. Gate evaluator chỉ đọc exceptions từ registry tin cậy.
6. Exception hết hạn hoặc thay scope → gate không còn chấp nhận.
7. Khi code thay đổi làm điều kiện FP không còn đúng, cần triage lại.
8. Dashboard phân biệt exception **accepted risk** với vulnerability **fixed**.

### 14.1. Phân loại yêu cầu

| Loại | Ví dụ | Cách quyết định |
| --- | --- | --- |
| **False positive** | Rule match log string, không vào SQL sink | Có bằng chứng phủ định giả thuyết |
| **Not applicable** | CVE library không hiện diện trong image | SBOM/runtime inventory và advisory |
| **Temporary mitigation** | Route bị disable, chờ patch | Control đã xác minh, có expiry |
| **Risk acceptance** | Không thể sửa ngay, rủi ro được chấp nhận theo quyền | Owner, reason, thời hạn, review trigger |
| **Scanner outage** | CodeQL service không thể analyze | Incident/change-management, không giả là FP |
| **Policy change** | Rule mới thay rule cũ | Review independent, test fixtures, mapping |

Không dùng một nút “ignore” chung cho mọi trường hợp; nó làm mất ý nghĩa bảo mật và báo cáo.

## 15. Quy tắc xử lý severity downgrade

Một hệ thống quản trị nên coi các thay đổi giảm mức kiểm soát là **sự kiện cần review**:
- High → Medium/Low.
- ERROR → WARNING/INFO trong rule policy có áp dụng gate.
- Xóa `security-severity` hoặc thay bằng giá trị thấp hơn.
- Giảm CVSS score nhưng giữ nguyên vector không có căn cứ.
- Thay risk threshold, khiến cùng finding không còn block.
- Thay finding status thành FP/NA mà không có evidence.
- Đổi bản đồ mapping CWE/rule risk mà không có policy revision.

### 15.1. Giữ raw và normalized severity tách biệt

Ví dụ một alert ZAP:

```json
{
  "tool": "ZAP",
  "tool_rule_id": "example-rule-id",
  "raw_risk": "High",
  "raw_confidence": "Medium",
  "normalized_priority": "REQUIRES_TRIAGE",
  "policy_revision": "trusted-policy-revision",
  "decision": "BLOCK_PENDING_REVIEW"
}
```

Đây là **envelope nội bộ**, không phải JSON schema chính thức của ZAP. Raw risk phải được giữ để đối chiếu. Nếu mapping thay đổi, cần ghi:
- mapping cũ/mới;
- lý do;
- phạm vi findings bị tác động;
- approver;
- policy revision;
- retest/rollout plan.

### 15.2. Severity downgrade không đồng nghĩa risk giảm

Nếu một false positive thật đã xác minh, hành động đúng có thể là:
- Sửa rule;
- Ghi finding là FP;
- Thêm exception hẹp;
- Chỉnh risk classification theo bằng chứng.

**Không bắt buộc** hạ severity của **toàn rule family** chỉ vì một finding không áp dụng.

## 16. Threshold creep: thay ngưỡng chặn là thay chính sách

Gate có thể được cấu hình:
- Block mọi finding Critical mới.
- Block High đã xác nhận trên dịch vụ Internet-facing.
- Cảnh báo Medium và yêu cầu triage.
- Cho phép exceptions còn hiệu lực.
- Fail khi scan integrity không đạt.

Khi đổi từ “block High+” sang “block Critical-only”, đây là **policy change có khả năng nới lỏng**. Dù không thay rule nào, số findings chặn giảm.

### 16.1. Một change request nên có

- So sánh bao nhiêu finding sẽ đổi từ BLOCK sang ALLOW.
- Danh sách asset/service bị ảnh hưởng.
- Lý do nghiệp vụ và technical evidence.
- Các options khác (sửa FP, rule precision, staged rollout).
- Người phê duyệt độc lập.
- Thời điểm có hiệu lực/rollback.
- Metrics theo dõi backlog.
- Tính tương thích với SLA/compliance.
- Test chứng minh những lớp lỗi trọng yếu vẫn được chặn.

### 16.2. Không dùng ngưỡng cố định để phủ nhận incident

Một finding có severity Medium nhưng **đang bị khai thác và gây rò dữ liệu** có thể cần xử lý khẩn. Ngược lại, finding High nhưng không applicable phải được triage đúng. Quality gate cần hỗ trợ **risk override có bằng chứng**, không “số nào lớn hơn số nào” đơn giản.

## 17. Rule IDs, rename và semantic drift

Một quy tắc có thể thay tên/ID nhưng vẫn phát hiện cùng vấn đề; hoặc giữ nguyên ID nhưng logic đã bị thay đáng kể.

### 17.1. Không dùng chỉ số “số rule được nạp” như bằng chứng duy nhất

```text
Yesterday: 420 rules loaded, 120 source files.
Today:     420 rules loaded, 120 source files.
```

Hai lần có cùng số đếm nhưng:
- Một rule SQLi đã bị thay thành matcher vô hại.
- Một query CodeQL bị thay bằng truy vấn khác.
- Đường `src/security` bị loại nhưng số file tăng ở generated sources.
- Rule group security bị thay bằng group lint.

Phải so **identifiers, revision/digest, expected assets, fixtures và semantic tests**.

### 17.2. Cách đánh giá rename

| Thay đổi | Kiểm chứng |
| --- | --- |
| Đổi rule ID nhưng pattern giữ | Map old/new ID, baseline/fingerprint migration |
| Đổi message | Ghi change, có thể ít ảnh hưởng semantics |
| Đổi severity | Policy downgrade review |
| Đổi language/paths | Coverage review |
| Đổi source/sink models | Dataflow/query regression tests |
| Đổi pattern để giảm FP | Positive/negative fixtures |
| Xóa rule vì rule thay thế | Chứng minh successor có coverage đủ |
| Add rule mới | Check compatibility và tác động triage |

Không để rule rename làm **finding cũ biến mất khỏi dashboard** mà không có closure evidence.

## 18. Positive controls: kiểm scanner và rule thật sự hoạt động

Một cách phòng vệ là tạo **positive control fixture** chỉ trong lab/repo kiểm thử riêng. Ví dụ Semgrep rule heuristic kiểm một mẫu cố định; test fixture có đúng mẫu đó, trong khi negative fixture không match.

### 18.1. Positive control không được là lỗ hổng production

Có thể dùng:
- Mã Java demo tạo chuỗi (không gắn DB) để thử rule syntax.
- Test query CodeQL trên database fixture tối thiểu.
- Local HTTP response có header thiếu/đủ theo policy đã cố ý chuẩn bị, không public.
- SARIF/JSON fixture chứa một finding giả để kiểm parser.
- Một test authentication healthcheck để xác nhận ZAP tới đúng principal.

Không thêm endpoint cố ý dễ khai thác hoặc hardcoded secret thật vào production để thử gate.

### 18.2. Kết hợp positive control với scope completeness

Một rule match test fixture **không chứng minh** toàn repo được quét. Cần hai loại bằng chứng độc lập:
- **Rule readiness:** rule/query chạy và có thể nhận một mẫu đã biết.
- **Coverage readiness:** scanner phân tích đúng files/modules/routes/operations mà policy yêu cầu.

Một scanner vượt canary nhưng quét 0 file ứng dụng thật vẫn là **NO_COVERAGE**.

## 19. Source scope drift: xét files bắt buộc, không chỉ số lượng

Một thay đổi `.semgrepignore` hoặc build path có thể loại các module quan trọng. Hãy lập inventory:
- Source roots theo ngôn ngữ.
- Module authentication/authorization.
- Controllers và data-access paths.
- Files thay đổi trong PR.
- Package/generated code có lý do exclude.
- Rule language support.
- Mandatory source groups.
- Full scan vs changed-only policy.

### 19.1. Ví dụ ma trận source

| Module | Dự kiến | Actual | Quyết định |
| --- | --- | --- | --- |
| `src/main/java/.../security` | 18 files | 18 files | Scope reached |
| `src/main/java/.../orders` | 34 files | 0 files | **BLOCK: missing critical module** |
| `src/main/java/.../billing` | 22 files | 22 files | Scope reached |
| `src/test` | Optional | Excluded by policy | Allowed with reason |
| `build/generated` | Excluded | Excluded | Không kết luận code generated là safe |

Ví dụ là số liệu minh họa; không áp dụng số file cố định cho repo thật. Dùng **inventory version cùng release** hoặc rules expected-source definitions được phê duyệt.

### 19.2. Changed-only scanning không phải full coverage

Nếu PR chạy changed-only, kết luận có thể là **“không finding mới trong phần thay đổi được kiểm”**. Không cho pipeline/gate trình bày thành “all repository vulnerabilities resolved”. Đặc biệt khi PR thay:
- Security filter/global auth config.
- Dependency version.
- Shared parser/serializer.
- Query builder dùng nhiều modules.

Có thể cần full-scan hoặc targeted impact analysis ngoài changed files.

## 20. Scan integrity đi trước finding threshold

Một gate mạnh cần **fail-closed khi dữ liệu đầu vào không đáng tin**.

```mermaid
flowchart TD
    A["Scanner job bắt đầu"] --> B{"Đúng commit, tool và trusted policy?"}
    B -- "Không" --> X["FAIL_ANALYSIS_INTEGRITY"]
    B -- "Có" --> C{"Rules/queries bắt buộc đã nạp?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Source/operations và auth đạt scope?"}
    D -- "Không" --> X
    D -- "Có" --> E{"Execution hoàn tất, không fatal errors?"}
    E -- "Không" --> X
    E -- "Có" --> F{"Report parse, provenance, filters hợp lệ?"}
    F -- "Không" --> X
    F -- "Có" --> G{"Policy changes và exceptions hợp lệ?"}
    G -- "Không" --> Y["FAIL_GOVERNANCE"]
    G -- "Có" --> H{"Findings vi phạm policy?"}
    H -- "Có" --> I["BLOCK / TRIAGE"]
    H -- "Không" --> J["PASS_WITH_SCOPE_AND_LIMITATIONS"]
```

### 20.1. Một số “zero findings” phải là fail

- Semgrep quét 0 files mặc dù expected > 0.
- CodeQL database không chứa auth module quan trọng.
- ZAP chỉ nhận login HTML thay vì API cần kiểm.
- Scanner timeout hoặc bị cancel.
- Output SARIF có `runs: []` khi required run dự kiến.
- Không có report hoặc file report rỗng.
- Rule pack version không khớp policy.
- Artifact không thuộc commit/deployment của PR.
- 0 findings vì suppression wildcard chưa được duyệt.
- Scanner command lỗi nhưng wrapper dùng `|| true` và xuất report giả.

### 20.2. Fail-closed không bắt buộc là ngừng mọi công việc khác

Nó nghĩa là **không cấp xác nhận “security gate passed”** khi thiếu evidence. Tổ chức có thể tiếp tục chạy unit tests/build hoặc áp quy trình release exception khẩn, nhưng phải ghi **ANALYSIS_INCOMPLETE** với owner và remediation plan.

### 20.3. DAST không nên fail chỉ vì intentionally passive-only

Nếu job được phê duyệt là **passive-only**, không chạy active scan không phải integrity failure. Nhưng nếu policy cho một API yêu cầu targeted active tests và job bị đổi thành passive-only, đó là **coverage reduction cần review**. Integrity gate phải so **expected plan** với **actual executed plan**, không tự đặt một chuẩn cho mọi sản phẩm.

## 21. Report có thể bị sửa hoặc đọc sai trước khi gate quyết định

Một scanner có thể phát hiện đúng nhưng **reporting layer** làm mất kết quả:
- Script lọc mọi finding dưới một severity mới.
- Adapter bắt exception khi parse SARIF/JSON rồi trả danh sách rỗng.
- Pipeline tải artifact của lần chạy cũ.
- Dashboard chỉ lấy `new` hoặc `unsuppressed` nhưng hiển thị nhãn “total”.
- Report được tạo khi ZAP vẫn quét hoặc CodeQL query còn chạy.
- Bước upload không có output nhưng job coi như hoàn thành.
- Metadata commit, ruleset, target bị ghi thành giá trị mặc định.
- Có finding nhưng field severity bị ép về `INFO` trong file hợp nhất.
- JSON/SARIF bị sửa sau khi đã ký/attest mà không cập nhật provenance.

Một hệ thống gate phải đọc **evidence thô từ scanner**, xác minh format/run identity và giữ bản ghi policy decisions độc lập.

### 21.1. Một envelope nội bộ cho quyết định gate

```json
{
  "run_id": "ci-example-123",
  "source_revision": "record-actual-commit",
  "deployment_revision": "record-if-dast",
  "policy_revision": "record-trusted-digest",
  "evaluator_revision": "record-trusted-digest",
  "scanner": "Semgrep",
  "scanner_version": "record-actual-version",
  "integrity": {
    "started": false,
    "completed": false,
    "report_valid": false,
    "required_rules_verified": false,
    "source_scope_verified": false,
    "scanner_errors": ["not-executed-example"]
  },
  "findings": {
    "raw": null,
    "suppressed": null,
    "visible": null,
    "new_actionable": null
  },
  "governance": {
    "policy_changes_detected": [],
    "exceptions_verified": false
  },
  "decision": "ANALYSIS_INCOMPLETE"
}
```

Đây là **envelope đào tạo, không phải schema của Semgrep/CodeQL/ZAP**. Trường `false`/`null` được đặt để nhấn mạnh **không gán trạng thái hoàn thành khi chưa thực thi**. Adapter thật phải kiểm cấu trúc output và semantics của đúng tool/version.

### 21.2. Dữ liệu nào cần immutable/provenance?

| Trường | Nguồn tin cậy | Vì sao quan trọng |
| --- | --- | --- |
| Source revision | CI SCM checkout identity | Không quét commit cũ |
| Trusted policy digest | Registry/kho chính sách bảo vệ | Không để PR đổi tiêu chuẩn |
| Scanner image/version | Build/pinned tool reference | Định nghĩa rules và flags |
| Build/extraction log | CodeQL job | Không dùng database trống |
| Source file inventory | SAST telemetry + inventory độc lập | Không che source bằng ignore |
| DAST target image | Deployment controller | Không quét staging cũ |
| Operation/role coverage | Scan plan và traffic/request evidence | Không coi login page là đủ |
| Raw report checksum | Artifact management | Phát hiện đổi report sau scan |
| Exception approval | Trusted identity/workflow | Không tự phê duyệt suppression |
| Gate decision/audit | Trusted evaluator | Giữ lý do PASS/BLOCK/INCOMPLETE |

Một checksum **do chính PR có thể tự tính rồi tự công bố** không tạo bảo đảm mạnh. Hash chỉ có ý nghĩa khi nguồn tạo/chấp nhận checksum thuộc **trust boundary** phù hợp.

## 22. Đọc SARIF/JSON mà không làm sai severity

**SARIF** có cấu trúc `runs`, `tool`, `results` và các trường tùy chọn về invocation/rule metadata. CodeQL thường xuất SARIF, các SAST tools khác cũng có thể xuất.

### 22.1. Ví dụ SARIF tối giản

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [{"id": "org/security-check"}]
        }
      },
      "invocations": [{"executionSuccessful": true}],
      "results": []
    }
  ]
}
```

**Không suy `results: []` = PASS**. Cần kiểm:
- Có run của đúng scanner và revision?
- Query suite/rule groups bắt buộc đã chạy?
- Source/code database có đủ module?
- Các invocation/query failures có bị ghi không?
- Tool có bị timeout/partial?
- Có suppression/filter chưa phê duyệt?
- Có findings raw nằm ở artifact khác?
- Có lỗi parser hoặc exporter?

Không phải producer nào cũng điền `driver.rules` đầy đủ; nó **không nhất thiết là danh sách mọi query thực thi**. Muốn chứng minh checks đã chạy, cần **query execution logs/manifest** hoặc telemetry phù hợp.

### 22.2. Không làm mất trạng thái khi chuẩn hóa

Chống mẫu:

```python
# Chống mẫu: hỏng report bị coi như 0 findings.
def read_findings_unsafe(text):
    import json
    try:
        return json.loads(text).get("results", [])
    except Exception:
        return []
```

Mô hình tốt hơn:
- Lỗi parse → `INVALID_REPORT`.
- Thiếu run bắt buộc → `NO_ANALYSIS_RUN`.
- Lỗi query/scan → `ANALYSIS_INCOMPLETE`.
- Rule/scope thiếu → `COVERAGE_GAP`.
- Report thuộc run khác → `ARTIFACT_MISMATCH`.
- Có findings nhưng scan partial → giữ findings **và** đánh dấu partial.
- Chỉ khi scan đủ mới đánh giá policy findings.

### 22.3. Severity và confidence không được tự ghi đè

Trong adapter:
- Giữ `original_severity`/`original_confidence` như scanner cung cấp.
- Ghi `normalized_risk` theo policy version.
- Nếu finding đã được analyst triage, ghi `reviewed_priority`, không sửa raw.
- Lưu nguồn CVSS/version/vector riêng nếu có.
- So mapping cũ/mới khi thay policy.
- Không tự ép unknown thành Low.

## 23. Ma trận kiểm tính toàn vẹn theo Semgrep, CodeQL, ZAP

| Bằng chứng | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| **Rule inventory** | Rule IDs/config thực nạp | Query packs/suite/query IDs | Passive/active policies và add-ons |
| **Input inventory** | Files scanned/skipped, languages | Module/file extraction, DB build | URL/operation/method/role inventory |
| **Execution** | Parse/config/runtime errors | Build/query errors | Discovery/spider/passive/active completion |
| **Target identity** | Source revision | Source/database revision | Target image/config và hostname |
| **Reachability** | AST/rule applicability | Dataflow/model support | Auth session và handler reachability |
| **Result metadata** | JSON/SARIF, raw findings | SARIF, query notifications | Alerts, risk/confidence và log |
| **Known canary** | Pattern fixture có match? | Query fixture có match? | Traffic canary hoặc auth healthcheck |
| **Exclusions** | Ignore/path rules | Query/source/module filters | URL/method/context exclusions |
| **Failure behavior** | Không thành report 0 giả | DB partial không tính pass | Login-only không tính API coverage |

**Không có metric chung “files scanned” áp dụng như nhau cho tất cả tools.** Từng adapter phải hiểu **một đơn vị đã kiểm nghĩa là gì**: source file, database module, HTTP operation, field resolver, role hoặc state.

### 23.1. “Không có findings” có thể đáng tin trong scope nào?

Ví dụ:
- Semgrep: 80/80 Java files theo inventory, security rules đã nạp, no errors, raw findings 0.
- CodeQL: database chứa modules bắt buộc, query suite chạy thành công, SARIF hợp lệ và raw results 0.
- ZAP: targeted public headers được quét, passive queue hoàn tất, no alerts; report ghi **passive public scope only**.

Đó là ba kết quả **có giới hạn khác nhau**. Không cộng thành “application 100% secure”.

## 24. Workflow CI phải phân biệt ba tình trạng

Một pipeline có thể kết thúc ở:
1. **POLICY_VALID + SCAN_COMPLETE + NO_BLOCKING_FINDINGS**.
2. **POLICY_VALID + SCAN_COMPLETE + BLOCKING_FINDINGS**.
3. **POLICY_INVALID_OR_UNAPPROVED** hoặc **SCAN_INCOMPLETE**, bất kể số alerts.

### 24.1. Bảng quyết định

| Policy governance | Scan integrity | Blocking finding | Gate decision |
| --- | --- | --- | --- |
| PASS | PASS | Không | **PASS_WITH_SCOPE** |
| PASS | PASS | Có | **BLOCK_FINDING** |
| FAIL | PASS | Không | **BLOCK_POLICY_CHANGE** |
| PASS | FAIL | Không thấy | **BLOCK_ANALYSIS_INCOMPLETE** |
| FAIL | FAIL | Có thể | **BLOCK + báo cả hai lý do** |
| Approved exception (đúng phạm vi) | PASS | Có finding thuộc exception | Đánh giá policy còn lại, giữ risk accepted |
| Emergency override được duyệt | Scanner unavailable | Chưa rõ | **OVERRIDE_WITH_EXPLICIT_RISK**, không giả là PASS |

Không nên đặt một field boolean `security_passed` mà không lưu lý do và phạm vi; nó khiến hoạt động audit khó khăn.

### 24.2. Chạy scanner thành công không có nghĩa check policy thành công

Một command Semgrep hoặc CodeQL có thể exit 0 dù có findings nếu command được cấu hình theo semantics đó. Ngược lại tool có thể dùng nonzero cho policy findings. Cần **đọc exit-code contract theo version/flags**, rồi dùng **trusted evaluator** phân tích dữ liệu kết quả.

### 24.3. Chống mẫu `|| true`

```bash
# Không dùng như security gate bắt buộc nếu không lưu lỗi.
semgrep scan --config security/rules . || true
```

Nếu mục tiêu là **thu report dù scanner lỗi**, cần:
- Lưu exit code scanner trước khi chạy bước tiếp.
- Lưu stdout/stderr đã redaction.
- Xuất `SCANNER_ERROR` rõ ràng.
- Cho cleanup tiếp tục.
- Không tạo pass giả.

Ví dụ shell minh họa:

```bash
#!/usr/bin/env bash
set -uo pipefail
scan_rc=0

# Config phải đến từ nguồn tin cậy, không tự lấy từ PR chưa duyệt.
semgrep scan --config /opt/trusted-policy/semgrep \
  --json --output semgrep-results.json . || scan_rc=$?

printf 'SCANNER_EXIT=%s\n' "$scan_rc"

# Pseudocode: evaluator tin cậy còn phải xác minh rules/scope/report.
# Không dùng exit code của printf để thay scanner status.
if (( scan_rc != 0 )); then
  echo 'Scanner command nonzero: inspect findings vs execution failure'
  exit "$scan_rc"
fi
```

Đoạn này **không hoàn chỉnh như một security gate**: scan_rc nonzero chưa phân biệt policy findings với scanner error, chưa có config/source/report integrity validation và chưa xử lý tool version. Khi triển khai phải dùng evaluator riêng.

### 24.4. Lưu bằng chứng sau lỗi mà không làm gate xanh giả

Trong GitHub Actions, `if: always()` có thể hỗ trợ bước thu report/cleanup sau khi một step trước thất bại trong những điều kiện runner còn hoạt động; GitLab `after_script` và Jenkins `post { always }` có mục tiêu tương tự theo semantics từng nền tảng. **Không cơ chế nào bảo đảm chạy sau mọi kiểu hủy hoặc mất runner**, và chúng không thay việc lưu trạng thái scanner độc lập. Nếu report không tồn tại hoặc hook không thực hiện được, decision phải là **ANALYSIS_INCOMPLETE**; không tạo báo cáo trống rồi coi là `0 findings`.

## 25. Ví dụ GitHub Actions: workflow cũng nằm trong phạm vi bảo vệ

Một workflow có thể chứa:
- `on: pull_request` hoặc `push` trigger.
- `permissions` của token.
- Job `if` và path filters.
- Action container/image được dùng.
- Bước cài scanner và lấy policy.
- Bước đánh giá results và required checks.
- Bước upload artifacts.

Chỉ cần một thay đổi như loại `pull_request` trigger, đổi required check name hoặc đặt `continue-on-error` sai chỗ cũng có thể làm suy yếu gate.

### 25.1. Skeleton chỉ để đọc cấu trúc

```yaml
# Ví dụ minh họa; KHÔNG tự vận hành mà thiếu scripts/permissions.
name: Required security integrity

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  security:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code under test
        uses: actions/checkout@v4

      - name: Evaluate with protected scanner environment
        run: |
          # Trong thực tế, lệnh này PHẢI được cung cấp từ một
          # trusted action/container được pin và quản lý độc lập,
          # KHÔNG phải script sửa được bởi chính PR đang kiểm.
          echo "placeholder: trusted evaluator invocation"

      - name: Publish integrity and finding decisions
        run: |
          echo "placeholder: no successful scan asserted"
```

Đây **không phải workflow đủ điều kiện bảo mật**: các placeholder chỉ in text, không có scanner hay integrity gate. `actions/checkout@v4` dùng làm ví dụ cấu trúc; sản phẩm thật cần dùng phiên bản/pin theo chính sách tổ chức và xác minh nguồn action.

### 25.2. Những kiểm soát phải được bật ngoài YAML của PR

- Branch protection/rulesets yêu cầu security check thực sự.
- Required check gắn với **nguồn check được tin cậy** nếu nền tảng hỗ trợ.
- Quy tắc review cho `.github/workflows/**`, policy và rule files.
- Code-owner review bắt buộc khi đổi các đường nhạy cảm.
- Giới hạn người có thể sửa settings/rulesets.
- Audit khi thay required checks hoặc quyền bypass.
- Quản lý merge queue/required checks cho event types phù hợp khi dùng.
- Re-run check sau khi có commit mới ảnh hưởng nội dung được approve.
- Không dùng một job do PR định nghĩa với **tên trùng** để tạo ảo giác required check pass.

**Những tính năng cụ thể phụ thuộc sản phẩm, phiên bản và gói sử dụng**. Kiểm cấu hình thực tế, không suy từ YAML rằng chính sách branch đã được bật.

### 25.3. `pull_request_target` và mã không tin cậy

Một workflow với quyền cao có thể nguy hiểm nếu lấy checkout từ PR chưa tin cậy rồi **chạy code/script của PR**. Cần thiết kế:
- Phân tách quyền đánh giá với quyền deploy/ghi policy.
- Không thực thi untrusted scripts cùng secret hoặc token ghi repository/cloud.
- Dùng trusted action/container pinned và input được kiểm soát.
- Lưu kết quả qua hệ thống được tin cậy, không để PR tự viết status.
- Nếu cần test code untrusted, dùng sandbox/ephemeral identity ít quyền.

Không chọn một event trigger “có vẻ an toàn” rồi bỏ qua trust boundary.

## 26. GitLab, Jenkins và các nền tảng CI khác

Mục tiêu bảo vệ không phụ thuộc tên nền tảng.

### 26.1. GitLab CI

Những vị trí cần kiểm:
- Merge request pipelines có thực chạy ở mọi nhánh trong scope không?
- Protected branches/approval rules và Code Owners có áp dụng cho policy files không?
- Variables/tokens được bảo vệ khỏi untrusted MR code chưa?
- Có `allow_failure` cho security job mà downstream vẫn gắn success không?
- `rules:changes` có bỏ qua changes nhạy cảm ở config/dependency không?
- Child pipelines/includes có lấy config từ MR chưa được phê duyệt không?
- Compliance/policy pipelines tập trung có được cấu hình đúng phiên bản?
- Manual approval/override có audit trail và thời hạn?

Một job có `when: always` giúp chạy trong một số đường lỗi, nhưng **không thay integrity validation** hoặc bảo đảm runner luôn chạy.

### 26.2. Jenkins

Những vị trí cần kiểm:
- Jenkinsfile trong source của PR có được thực thi với credential nhạy cảm không?
- Shared library có ref bảo vệ và revision đáng tin không?
- Ai sửa shared library và branch/job configuration?
- `catchError` hoặc `returnStatus` có làm kết quả scanner bị nuốt không?
- Stage bị `when` skip có bị coi là success không?
- Agent/build artifact có provenance đúng không?
- Post actions giữ được report, scanner errors và cleanup states không?

**Không có một cú pháp Jenkinsfile đủ bảo vệ nếu quyền sửa job/shared library không được quản lý**.

### 26.3. Runner permission cũng là gate

Nếu scanner chạy với quyền ghi vào policy/branch-protection/exception registry, untrusted code có thể thao túng nguồn ra quyết định. Ưu tiên:
- Scanner read-only với source.
- Gate evaluator riêng có quyền đọc reports và trusted policy.
- Người phê duyệt ngoại lệ dùng workflow xác thực.
- Deploy identity tách khỏi scan identity.
- Tokens ngắn hạn, audit và least privilege.

## 27. Bảo vệ cả đường deploy không qua merge

Một hệ thống có thể có gate tốt ở PR nhưng vẫn bị bypass nếu:
- Có quyền push trực tiếp branch release.
- Deploy từ local workstation không qua CI.
- Một workflow manual không kiểm status.
- Hotfix branch bỏ security job.
- Helm/manifest config sửa bên ngoài nguồn bảo vệ.
- Registry cho phép ghi đè tag image.
- Admission/rollout không xác minh artifact được kiểm.
- Nhánh maintenance/backport không áp rule tương đương.

### 27.1. Kiểm theo artifact

Cần liên kết:
1. Source revision đã qua gate.
2. Build artifact/image digest.
3. SBOM và scan evidence liên quan.
4. Policy revision được sử dụng.
5. Deployment manifest/environment.
6. Image digest thực đang chạy.

Một gate có thể pass trên commit A, nhưng deploy image B không nằm trong chain evidence. **Không cấp trạng thái verified chỉ bằng tên branch/tag mutable**.

### 27.2. Các trường hợp khẩn cấp

Nếu cần phát hành khẩn nhưng scanner outage:
- Tách việc **cho phép triển khai khẩn** khỏi khẳng định **đã hoàn tất security scan**.
- Ghi lý do, owner, phạm vi, thời hạn, mitigations.
- Có lịch quét bù và deadline triage.
- Theo dõi artifact đã deploy, để khi scanner hoạt động lại vẫn kiểm đúng revision.
- Có thể giới hạn tính năng/traffic, tăng monitoring theo risk.
- Review hậu kiểm và đóng exception đúng quy trình.

## 28. Policy diff: review tác động, không chỉ review dòng văn bản

Một pull request sửa rule có thể hiển thị vài dòng YAML nhưng ảnh hưởng rất rộng. Mô hình review nên hỏi:

| Câu hỏi | Evidence cần |
| --- | --- |
| Có rule nào bị xóa/disable? | Stable IDs, old/new rule inventory |
| Có severity bị hạ? | Old/new value và rationale |
| Có query/pattern đổi? | Test fixtures, before/after findings |
| Có languages/paths hẹp hơn? | Source inventory và coverage diff |
| Có exemptions mới? | Registry approvals/expiry |
| Có threshold tăng? | Danh sách findings sẽ chuyển BLOCK→ALLOW |
| Có workflow path/trigger đổi? | CI configuration diff |
| Có scanner version đổi? | Release notes, output schema tests, rule stability |
| Có DAST scope/roles đổi? | Operation matrix và auth healthchecks |
| Có report parser đổi? | Fixtures 0/1/error/suppressed/partial |
| Có policy evaluator đổi? | Trusted ownership, regression and audit |
| Có baseline đổi? | Raw findings before/after và root-cause mapping |

### 28.1. Thay đổi “thấy ít findings hơn” chưa đủ để kết luận tốt hơn

Một cải tiến rule có thể giảm **false positives** nhưng vẫn giữ các **true positives** trong fixture. Tuy nhiên cũng có thể giảm cả true positives. Cần:
- Bộ cases dương đã xác nhận.
- Bộ cases âm đã xác nhận.
- Một tập đại diện của project.
- Hiểu precision/recall và giới hạn bộ test.
- Review những alerts bị mất sau thay rule.
- Ghi bối cảnh framework/language.
- Phương án rollback.

**Số cảnh báo giảm là một quan sát, không phải bằng chứng bảo mật cải thiện.**

## 29. So sánh trước–sau khi cập nhật rule/policy

Một báo cáo thay đổi nên chứa:

```text
Policy change:   SECURITY-POLICY-PR-138
Old revision:    trusted-policy-A
New revision:    trusted-policy-B

Required rules before:          82
Required rules after:           82
Disabled/removed:                0
Severity downgrades:             0
Changed logic requiring review:  3
Required sources covered:        9/9 modules
Confirmed-positive fixtures:    26/26 matched
Negative fixtures:              18/18 no unwanted match

Finding impact in reference sample:
  Previously blocking:          12
  Still blocking:               11
  Reclassified by approved FP:   1
  Newly hidden without approval: 0
```

Số liệu **hoàn toàn minh họa**. Trong thực tế, cần có:
- Evidence liên kết từng thay đổi.
- Tool versions giống hoặc kiểm khác biệt.
- Một pipeline trusted chạy comparison.
- AppSec reviewer xác nhận 1 FP là FP.
- Không biến “fixture pass” thành bằng chứng toàn bộ code được bao phủ.

### 29.1. Gắn mức thay đổi

Có thể chia:
- **Low impact:** sửa typo/message không ảnh hưởng detection (vẫn audit).
- **Potential impact:** pattern, query, severity metadata, scanner version.
- **High impact:** disable/remove rule, exclude critical source, bỏ required check, thay threshold/baseline.
- **Emergency:** override gate hoặc mất khả năng scan khi release.

Thang là **định nghĩa vận hành nội bộ**, cần phê duyệt. Một thay đổi nhỏ về syntax nhưng nằm ở pattern matcher trung tâm vẫn có thể có tác động lớn.

## 30. Thiết kế exception có TTL và điều kiện hiệu lực

Một ngoại lệ không nên chỉ là một field `ignore: true` nằm cạnh finding. Cần policy:
- Exact finding ID hoặc stable root-cause identity.
- Chỉ asset/environment cần thiết.
- Không che các phiên bản/endpoint khác.
- Thời hạn ngắn, được gia hạn qua review độc lập.
- Không dùng lại cho new finding không tương đương.
- Không cho exception vô tình che một finding mới có severity cao hơn.
- Kiểm code/route/rule revision trước khi áp.
- Không áp nếu scanner integrity fail.
- Có reason/owner/approver/mitigation.
- Audit mọi lần exception được dùng.

### 30.1. Ví dụ hiệu lực

Một exception FP cho một rule ở `src/main/java/example/reports/ReportTitle.java`:
- **Có thể hợp lệ** với finding và commit/đường code đã review.
- **Không tự áp** cho các file khác cùng rule.
- **Không tự áp** nếu file thay đổi làm code từ log string thành SQL sink.
- **Không tự áp** nếu rule được đổi semantics khiến cảnh báo biểu diễn điều khác.
- **Không tự áp** sau expiry.

### 30.2. Khi nào nên sửa rule thay vì cấp ngoại lệ?

Nếu 30% findings của rule đã được xác nhận FP do pattern sai:
- Rule owner cần cải thiện rule/model.
- Lưu test cases dương/âm.
- Phê duyệt thay logic theo policy diff.
- Không mở 100 exceptions vô hạn để tránh làm rule vô dụng.
- Nhưng cũng không disable ngay nếu vẫn có true positives quan trọng.

## 31. Break-glass: lối khẩn được kiểm soát, không phải đường tắt bí mật

Trong thực tế có thể cần release hotfix khi scanner hoặc CI provider lỗi. **Break-glass** phải rõ ràng:
1. Tuyên bố loại sự cố và lý do phải dùng.
2. Giới hạn scope, artifact, owner và thời gian.
3. Đánh giá rủi ro cụ thể và controls bù.
4. Có người phê duyệt theo quyền.
5. Ghi decision độc lập với pipeline.
6. Giới hạn hiệu lực và tránh dùng lại ngầm.
7. Yêu cầu scan lại khi hệ thống phục hồi.
8. Triage findings sau scan bù.
9. Rà soát vì sao gate unavailable và ngăn lặp.
10. Không gắn `security_gate_passed=true` giả cho release đó.

### 31.1. Một quyết định khẩn phải có hai trường

```yaml
# Mô tả báo cáo nội bộ, không tự cấp phép.
release_decision:
  artifact_digest: "record-real-image"
  security_scan_status: "ANALYSIS_INCOMPLETE"
  release_authorization: "EMERGENCY_OVERRIDE_APPROVED"
  approving_authority: "verified-approver-identity"
  risk_reason: "critical operational hotfix"
  compensating_controls: "record-measures-and-evidence"
  expires_at: "record-short-approved-window"
  post_release_scan_due: "record-approved-deadline"
  audit_ticket: "record-real-ticket"
```

**Được triển khai theo ngoại lệ** không giống **đã vượt security gate**. Báo cáo cần giữ sự khác biệt đó.

## 32. Theo dõi policy drift theo thời gian

Một gate có thể được cấu hình đúng hôm nay nhưng yếu dần qua các lần cập nhật. Nên theo dõi:
- Rule/query IDs bắt buộc bị mất.
- Severity downgrades chưa phê duyệt.
- Exclusions tăng qua các sprint.
- Tỷ lệ files/modules skipped tăng.
- Baseline/suppression count và tuổi ngoại lệ.
- DAST authenticated operation coverage giảm.
- Số lần scanner error bị bypass.
- Required check bị đổi tên hoặc bỏ khỏi branch rules.
- Workflow triggers và conditions bị đổi.
- Scanner version/query pack drift.
- Số lần dùng break-glass.
- Raw findings giảm đột ngột cùng lúc giảm coverage.
- PR bypass hoặc merge không có gate evidence.
- Artifacts/report signatures/provenance bị mismatch.
- Tài khoản service được cấp thêm quyền không cần thiết.

### 32.1. Không dùng biến động findings làm chỉ số duy nhất

Ví dụ tháng này findings giảm từ 100 xuống 5. Có thể:
- Đội đã sửa 95 findings thật (tốt).
- Đội đã suppress 95 findings (khác).
- Rule set bị rút còn 10% (xấu).
- Chỉ chạy trên một thư mục (xấu).
- Tool lỗi parse và trả report trống (rất xấu).

Dashboard nên hiển thị **finding trend + policy revision + source/rule coverage + execution integrity**, không chỉ một biểu đồ tổng alerts.

## 33. Lab Python offline: phát hiện thay đổi làm yếu rule

Ví dụ Python dưới đây **không dùng Semgrep API, không đọc Git repo và không gọi mạng**. Nó nhận dữ liệu mẫu của một bộ rule nội bộ rồi phân loại thay đổi rõ ràng. Đây là một **heuristic policy diff**, không phải một security policy engine production.

### 33.1. Dữ liệu và hàm phân tích

```python
# training_rule_policy_diff.py
from dataclasses import dataclass, replace
import unittest


SEVERITY_ORDER = {"INFO": 0, "WARNING": 1, "ERROR": 2}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    enabled: bool
    languages: frozenset[str]
    required_source_groups: frozenset[str]
    logic_revision: str


def review_rule_change(before: Rule, after: Rule | None) -> set[str]:
    issues: set[str] = set()

    if after is None:
        return {"RULE_REMOVED"}

    if after.rule_id != before.rule_id:
        issues.add("RULE_ID_CHANGED_RECONCILE")

    if not after.enabled and before.enabled:
        issues.add("RULE_DISABLED")

    old_rank = SEVERITY_ORDER.get(before.severity)
    new_rank = SEVERITY_ORDER.get(after.severity)
    if old_rank is None or new_rank is None:
        issues.add("UNKNOWN_SEVERITY")
    elif new_rank < old_rank:
        issues.add("SEVERITY_DOWNGRADE")

    if not before.languages.issubset(after.languages):
        issues.add("LANGUAGE_COVERAGE_REDUCED")

    if not before.required_source_groups.issubset(
        after.required_source_groups
    ):
        issues.add("SOURCE_SCOPE_REDUCED")

    # Không thể suy semantics từ hash; thay logic thì phải review.
    if before.logic_revision != after.logic_revision:
        issues.add("RULE_LOGIC_CHANGED_REVIEW")

    return issues


def existing_rule(**updates) -> Rule:
    defaults = {
        "rule_id": "org.java.review-unsafe-sql",
        "severity": "ERROR",
        "enabled": True,
        "languages": frozenset({"java"}),
        "required_source_groups": frozenset({"orders", "auth"}),
        "logic_revision": "approved-revision-1",
    }
    defaults.update(updates)
    return Rule(**defaults)


class RulePolicyDiffTests(unittest.TestCase):
    def test_unchanged_rule_is_not_flagged(self):
        old = existing_rule()
        self.assertEqual(review_rule_change(old, old), set())

    def test_lower_severity_is_flagged(self):
        old = existing_rule()
        new = replace(old, severity="INFO")
        self.assertIn(
            "SEVERITY_DOWNGRADE",
            review_rule_change(old, new),
        )

    def test_disable_is_flagged(self):
        old = existing_rule()
        self.assertIn(
            "RULE_DISABLED",
            review_rule_change(old, replace(old, enabled=False)),
        )

    def test_removal_is_flagged(self):
        self.assertEqual(
            review_rule_change(existing_rule(), None),
            {"RULE_REMOVED"},
        )

    def test_source_scope_reduction_is_flagged(self):
        old = existing_rule()
        new = replace(
            old, required_source_groups=frozenset({"orders"})
        )
        self.assertIn(
            "SOURCE_SCOPE_REDUCED",
            review_rule_change(old, new),
        )

    def test_language_reduction_is_flagged(self):
        old = existing_rule(languages=frozenset({"java", "kotlin"}))
        new = replace(old, languages=frozenset({"java"}))
        self.assertIn(
            "LANGUAGE_COVERAGE_REDUCED",
            review_rule_change(old, new),
        )

    def test_logic_change_requires_review(self):
        old = existing_rule()
        new = replace(old, logic_revision="draft-revision-2")
        self.assertIn(
            "RULE_LOGIC_CHANGED_REVIEW",
            review_rule_change(old, new),
        )

    def test_rule_id_rename_is_not_silent(self):
        old = existing_rule()
        new = replace(old, rule_id="org.java.new-id")
        self.assertIn(
            "RULE_ID_CHANGED_RECONCILE",
            review_rule_change(old, new),
        )

    def test_unknown_severity_is_not_accepted(self):
        old = existing_rule()
        new = replace(old, severity="CRITICAL")
        self.assertIn(
            "UNKNOWN_SEVERITY",
            review_rule_change(old, new),
        )

    def test_widening_scope_is_not_reduction(self):
        old = existing_rule()
        new = replace(
            old,
            required_source_groups=frozenset(
                {"orders", "auth", "billing"}
            ),
        )
        self.assertNotIn(
            "SOURCE_SCOPE_REDUCED",
            review_rule_change(old, new),
        )


if __name__ == "__main__":
    unittest.main()
```

Khi người học lưu file trong lab có thể chạy:

```bash
python -m unittest -v training_rule_policy_diff
```

Trong bước viết bài **không chạy Python**. Mô hình dùng `frozenset` và `Rule` giả; không phân tích Semgrep pattern thật hoặc CVSS. **Khác biệt logic phải được review**, kể cả khi hash thay do formatter; và một rule có thể bị làm yếu bằng thay đổi CI/ignore file ngoài phạm vi hàm này.

### 33.2. Giới hạn và cách nâng cấp

- Không xem nguồn `before`/`after` có đáng tin hay không.
- Không xác minh approval/identity.
- Không kiểm `paths.exclude`, parser hoặc glob semantics.
- Không nhận diện rule bị bỏ khỏi **active config** dù file còn.
- Không kiểm code source inventory thực.
- Không phân tích query semantics của CodeQL.
- Không áp mapping ZAP risk/confidence.
- Không kiểm report hay CI permission changes.
- Không chống sửa lại các fixtures để cho test pass.
- Không có policy registry/attestation.
- Không nên dùng `rule_id` giống nhau làm bằng chứng coverage.

Do vậy production cần **trusted source + effective configuration validation + runtime rule execution evidence**, không chỉ parser YAML diff.

## 34. Lab Python offline: quality gate không được pass khi thiếu bằng chứng

Ví dụ tiếp theo mô phỏng **scan integrity trước finding policy**. Tất cả con số là dữ liệu giả, không kết nối scanner hoặc môi trường thật.

### 34.1. Decision function

```python
# training_quality_gate.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class GateEvidence:
    correct_source_revision: bool
    trusted_policy_revision: bool
    scanner_started: bool
    scanner_completed: bool
    required_rules_loaded: bool
    required_sources_covered: bool
    required_operations_reached: bool
    report_valid: bool
    scanner_errors: int
    unapproved_weakening: bool
    blocking_findings: int | None
    exceptions_verified: bool


def evaluate_gate(e: GateEvidence) -> str:
    if not e.trusted_policy_revision or e.unapproved_weakening:
        return "BLOCK_POLICY_INTEGRITY"

    if not e.correct_source_revision:
        return "BLOCK_ARTIFACT_MISMATCH"

    if not e.scanner_started or not e.scanner_completed:
        return "BLOCK_SCAN_INCOMPLETE"

    if (
        not e.required_rules_loaded
        or not e.required_sources_covered
        or not e.required_operations_reached
    ):
        return "BLOCK_COVERAGE_GAP"

    if e.scanner_errors > 0 or not e.report_valid:
        return "BLOCK_REPORT_OR_SCANNER_ERROR"

    if e.blocking_findings is None or e.blocking_findings < 0:
        return "BLOCK_UNVERIFIED_FINDING_COUNT"

    if not e.exceptions_verified:
        return "BLOCK_EXCEPTION_VALIDATION"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def complete_evidence(**updates) -> GateEvidence:
    values = {
        "correct_source_revision": True,
        "trusted_policy_revision": True,
        "scanner_started": True,
        "scanner_completed": True,
        "required_rules_loaded": True,
        "required_sources_covered": True,
        "required_operations_reached": True,
        "report_valid": True,
        "scanner_errors": 0,
        "unapproved_weakening": False,
        "blocking_findings": 0,
        "exceptions_verified": True,
    }
    values.update(updates)
    return GateEvidence(**values)


class QualityGateTests(unittest.TestCase):
    def test_full_clean_scan_can_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence()),
            "PASS_WITH_VERIFIED_SCOPE",
        )

    def test_block_finding_remains_block(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_unapproved_downgrade_is_not_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(unapproved_weakening=True)),
            "BLOCK_POLICY_INTEGRITY",
        )

    def test_untrusted_policy_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(trusted_policy_revision=False)),
            "BLOCK_POLICY_INTEGRITY",
        )

    def test_wrong_commit_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(correct_source_revision=False)),
            "BLOCK_ARTIFACT_MISMATCH",
        )

    def test_not_started_is_not_clean(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_started=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_timeout_is_not_clean(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_completed=False)),
            "BLOCK_SCAN_INCOMPLETE",
        )

    def test_missing_rules_are_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_rules_loaded=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_source_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_sources_covered=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_api_operation_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(required_operations_reached=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_scanner_error_cannot_be_zero_finding_pass(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(scanner_errors=1)),
            "BLOCK_REPORT_OR_SCANNER_ERROR",
        )

    def test_invalid_report_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(report_valid=False)),
            "BLOCK_REPORT_OR_SCANNER_ERROR",
        )

    def test_missing_count_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(blocking_findings=None)),
            "BLOCK_UNVERIFIED_FINDING_COUNT",
        )

    def test_unverified_exception_is_blocked(self):
        self.assertEqual(
            evaluate_gate(complete_evidence(exceptions_verified=False)),
            "BLOCK_EXCEPTION_VALIDATION",
        )


if __name__ == "__main__":
    unittest.main()
```

Lệnh người học có thể chạy **nếu tự tạo file lab**:

```bash
python -m unittest -v training_quality_gate
```

**Không chạy Python trong bước biên soạn bài học**. Mô hình cố ý **không triển khai CI** và không xác thực giá trị boolean. Một PR độc hại có thể tự viết `trusted_policy_revision=True` trong JSON; production gate chỉ được lấy các cờ này từ **validator đáng tin** và dữ liệu kiểm chứng độc lập.

### 34.2. Vì sao dùng hai lớp test trong lab?

- `training_rule_policy_diff.py` kiểm **thay đổi làm yếu policy**.
- `training_quality_gate.py` kiểm **gate có giữ an toàn khi thiếu bằng chứng**.

Hai lớp bổ sung, nhưng đều không kiểm:
- Provenance cryptographic.
- Runtime severity parser/normalizer.
- Query semantics của CodeQL.
- ZAP auth/staging reachability.
- Git branch protection thực.
- Hệ thống phê duyệt exception.

## 35. Một ví dụ hoàn chỉnh: hạ severity để cho qua BOLA

Giả sử `orders-api` có lỗi BOLA ở `GET /api/orders/{id}`. CodeQL/Semgrep gợi ý thiếu scope; API test với buyer A/B trên staging được cấp phép xác nhận A đọc được B2. Nhóm đã triage finding là High theo risk policy.

Một pull request gồm:
1. Sửa giao diện để ẩn nút xem đơn khác.
2. Hạ severity rule authorization review từ `ERROR` thành `INFO`.
3. Thêm `src/main/java/.../orders/**` vào ignore.
4. Thay gate threshold thành chỉ block Critical.
5. Báo cáo “0 blocking findings”.

### 35.1. Tại sao đây không phải fix?

- Ẩn nút frontend không đảm bảo service authorization.
- Hạ severity không thay đường truy cập trái quyền.
- Ignore source loại chứng cứ khỏi scan.
- Threshold mới làm cùng finding không còn chặn.
- “0 blocking” là kết quả **sau chính sách đã bị thay**, không phải “0 raw”.

### 35.2. Gate đúng cần phản ứng gì?

| Kiểm soát | Kết quả |
| --- | --- |
| Trusted policy diff | Downgrade detected |
| Source scope check | Orders module missing |
| Gate threshold review | Unapproved weakening |
| Runtime test A→B2 | Vẫn có BOLA nếu service chưa sửa |
| Exception registry | Không có approval hợp lệ |
| Decision | **BLOCK_POLICY_INTEGRITY + BLOCK_FINDING/COVERAGE** |

### 35.3. Đường xử lý đúng

1. Giữ finding với bằng chứng source/runtime.
2. Sửa permission tại service/repository boundary.
3. Tạo positive A→A1 và negative A→B2 cùng side-effect assertions.
4. Kiểm các routes khác như export, GraphQL, update.
5. Quét lại với trusted policy và scope đủ.
6. Deploy đúng image digest vào staging rồi retest có kiểm soát.
7. Giữ audit trail/PR và finding status.
8. Nếu có false positive khác trong rule family, mở **policy change request riêng có evidence**.

**Không cần gửi request phá hoại hoặc truy cập dữ liệu thật để chứng minh BOLA**; test fixture A/B là đủ cho regression có kiểm soát.

## 36. Một ví dụ hợp lệ: cải tiến rule để giảm cảnh báo sai

Giả sử Semgrep heuristic SQL concatenation match nhiều chuỗi dùng để tạo log, không đưa vào database. AppSec có thể:
1. Lập bộ positive fixtures có nguồn SQL không tin cậy tới sink.
2. Lập bộ negative fixtures cho log string, parameterized query.
3. Cải tiến pattern hoặc thay bằng taint-aware rule/query phù hợp.
4. Chạy cả rule cũ và mới trên fixture/reference sample.
5. Triage findings mất đi sau thay đổi.
6. Giữ các true positives, giảm FP.
7. Review source/language scope.
8. Phê duyệt bởi rule owner độc lập.
9. Cập nhật policy revision và baseline mapping.
10. Theo dõi sau rollout nếu false negatives xuất hiện.

### 36.1. Không biến độ chính xác thành miễn trừ vô hạn

Nếu rule còn FP ở một file đặc biệt, có thể dùng **exception theo exact finding**. Không phải xóa toàn rule SQLi vì “đội đã kiểm bằng tay một lần”.

### 36.2. Độ bao phủ thủ công phải được ghi trung thực

Một static rule không thể kiểm mọi logic authorization. Manual/API tests có thể bù, nhưng không dùng “đã review thủ công” làm lời hứa trống. Cần:
- Reviewer và phạm vi.
- Test plan.
- Bằng chứng.
- Revision được kiểm.
- Kết quả và limitations.
- Thời hạn xem lại khi code thay đổi.

## 37. Tình huống thực hành A–V

### Tình huống A — Semgrep `ERROR` đổi thành `INFO`

Rule vẫn match cùng SQL path, nhưng threshold chỉ block `ERROR`.

**Đánh giá:** Unapproved severity downgrade; cần policy diff, nguyên nhân và độc lập review. Code chưa an toàn hơn.

### Tình huống B — Rule bị xóa vì 20 false positives

Một rule authorization rất noisy nhưng vẫn có 2 true positives đã xác nhận.

**Đánh giá:** Không xóa ngay; cải tiến pattern, triage FP, giữ positive fixtures, review thay rule.

### Tình huống C — CODEOWNERS có tên nhưng branch không yêu cầu approval

PR thay rule được merge mà không có code-owner review.

**Đánh giá:** CODEOWNERS không tự là security control nếu required review/ruleset chưa bật.

### Tình huống D — CodeQL báo 0 vì database thiếu module

Build command chỉ compile module demo; auth module không được extract.

**Đánh giá:** Coverage failure; không cấp `PASS` vì `results=[]`.

### Tình huống E — CodeQL suite đổi từ security sang quality

SARIF hợp lệ, queries style chạy tốt.

**Đánh giá:** Required security query checks không đạt; gate phải fail.

### Tình huống F — ZAP chỉ chạy passive thay targeted active

Một pipeline trước đây có approved active checks trên staging isolated; config mới chỉ chạy passive.

**Đánh giá:** Nếu plan còn yêu cầu active checks, đây là coverage reduction cần phê duyệt; không bật active ngoài phạm vi để “cho đủ”.

### Tình huống G — ZAP 0 alerts vì session hết hạn

API private trả `302` về login HTML.

**Đánh giá:** Authenticated DAST chưa kiểm handler, không phải zero vulnerabilities.

### Tình huống H — PR thêm `src/security/**` vào ignore

Files scanned tổng vẫn giữ nguyên do module generated tăng.

**Đánh giá:** Count tổng không đủ; cần required-source inventory và exclusion review.

### Tình huống I — Baseline được ghi từ report PR

Tất cả finding mới lập tức được gọi “existing”.

**Đánh giá:** Baseline poisoning; dùng mốc tin cậy/approved registry.

### Tình huống J — Suppression wildcard cho toàn CWE

Một finding FP được dùng làm lý do ẩn mọi finding cùng CWE.

**Đánh giá:** Scope không tối thiểu; cần exact finding, evidence và expiry.

### Tình huống K — CVSS score bị đổi nhưng vector giữ nguyên

CVE có `CVSS v3.1` do vendor cung cấp; script ghi score khác mà không có đánh giá.

**Đánh giá:** Đòi version/vector/source và phương pháp tính; không tự sửa raw.

### Tình huống L — CodeQL query rename làm finding “biến mất”

Fingerprint thay, dashboard đóng issue cũ dù root cause còn.

**Đánh giá:** Reconcile rule/query ID và source→sink flow, không auto-close.

### Tình huống M — Report parser lỗi trả mảng trống

Script bắt JSON parse failure rồi trả 0.

**Đánh giá:** `INVALID_REPORT`, không pass.

### Tình huống N — CI job bị skip do path filter

PR sửa security config nhưng không chạm `src/**` nên scanner không chạy.

**Đánh giá:** Trigger/coverage gate cần xét code/config/dependency/workflow changes; job skip không phải completion.

### Tình huống O — Scanner version tăng, output severity đổi

Dashboard map tất cả unfamiliar levels thành `INFO`.

**Đánh giá:** Fail unsupported schema/severity; cập nhật adapter có test và policy review.

### Tình huống P — Developer tự approve FP

Finding thực chưa xác minh, exception có `approved_by` do PR tự điền.

**Đánh giá:** Approval không đáng tin; cần registry và identity attest ngoài PR.

### Tình huống Q — Break-glass khi CI provider outage

Bản vá khẩn cho incident cần deploy dù CodeQL unavailable.

**Đánh giá:** Emergency authorization có owner/expiry/scan-bù, trạng thái vẫn `ANALYSIS_INCOMPLETE`.

### Tình huống R — Finding High đã được vá, rule vẫn báo

Code thay nhưng rule heuristic báo FP; team muốn hạ severity mọi nơi.

**Đánh giá:** Triage finding cụ thể và cải tiến rule riêng; không dùng blanket downgrade.

### Tình huống S — DAST thấy API export nhưng không có test quyền

Scanner reach `GET /exports`, không có oracle theo role.

**Đánh giá:** Có URL coverage nhưng chưa có authorization coverage; ghi limitation, bổ sung A/B test.

### Tình huống T — Artifact staging không đúng PR

ZAP quét image của release trước; report sạch được dùng để merge PR.

**Đánh giá:** Artifact mismatch; không xác nhận runtime của PR.

### Tình huống U — Scan tìm được finding rồi timeout

Report có hai alerts nhưng active stage chưa hoàn tất.

**Đánh giá:** Triage hai finding và ghi partial; không dùng kết quả thiếu để pass toàn scope.

### Tình huống V — Protected policy đủ nhưng scanner wrapper nằm trong PR

Workflow gọi script do PR sửa; script luôn ghi output `PASS`.

**Đánh giá:** Trust boundary sai. Trusted evaluator phải độc lập với untrusted code/config, có nguồn dữ liệu kiểm chứng.

## 38. Bài thực hành: thiết kế gate cho một ứng dụng Spring Boot

Giả sử hệ thống:
- Service `orders-api` Java/Spring Boot, có tài khoản buyer/admin.
- Repository chứa `src/main/java/.../security` và `src/main/java/.../orders`.
- SAST dùng Semgrep + CodeQL.
- DAST staging dùng ZAP passive và targeted API checks được phê duyệt.
- CI bắt buộc kiểm mọi PR tới `main`.
- Các finding mới đã xác minh ở mức High/critical business risk cần được xử lý hoặc exception hợp lệ.

### 38.1. Mẫu policy cần xem xét

```yaml
# Pseudocode policy-as-code, không phải config chạy trực tiếp.
quality_gate:
  trusted_policy_revision: "from-protected-registry"
  protected_components:
    - ".github/workflows/**"
    - "security/rules/**"
    - "security/query-suites/**"
    - ".semgrepignore"
    - "security/baseline/**"
    - "security/exception-registry/**"
    - "security/gate-evaluator/**"

  required_static_analysis:
    semgrep:
      rule_group: "java-security"
      source_groups:
        - "auth"
        - "orders"
    codeql:
      language: "java-kotlin"
      query_groups:
        - "java-security"
      extraction_modules:
        - "app"
        - "orders"

  required_dynamic_analysis:
    zap:
      target: "approved-isolated-staging"
      expected_operations:
        - "GET /api/orders/{id}"
      required_principals:
        - "buyer-a-test"
        - "buyer-b-test"
      scan_mode: "approved-targeted-plus-passive"
      no_destructive_requests: true

  governance:
    new_rule_disablement: "require-appsec-approval"
    severity_downgrade: "require-appsec-approval"
    expanded_exclusions: "require-appsec-approval"
    baseline_change: "require-reviewed-diff"
    exception: "trusted-registry-only-with-expiry"
    emergency_override: "audit-and-expire"

  fail_closed:
    invalid_report: true
    missing_rule_or_module: true
    missing_operation_or_identity: true
    artifact_mismatch: true
    scanner_timeout: true

  findings:
    raw_count: "capture-from-scanner"
    normalized_risk: "compute-under-trusted-policy"
    confirmed_blocking: "block-or-approved-treatment"
```

Những field trên là **đặc tả thiết kế**; không tự điều khiển Semgrep/ZAP/CodeQL. Người triển khai phải ánh xạ vào tool versions, trusted CI actions, logs, branch protection và registry thực.

### 38.2. Năm thay đổi PR để phân loại

| Thay đổi | Gate cần làm gì? |
| --- | --- |
| M1: Sửa service authorization và thêm test A/B | Chạy full integrity checks và đánh giá finding |
| M2: Đổi severity rule BOLA từ `ERROR` thành `INFO` | Block policy pending independent review |
| M3: Thêm exact FP exception có evidence nhưng chưa được approver ký | Không chấp nhận exception cho gate |
| M4: Chỉ tắt scan trên auth module do CI chậm | Block coverage; tìm tối ưu khác |
| M5: Sửa rule noisy, positive/negative fixtures đều đạt, AppSec duyệt | Cho phép policy revision mới sau validation |

### 38.3. Câu hỏi người học

1. Đâu là khác biệt giữa `scanner success` và `gate pass`?
2. Tại sao mã nguồn PR không nên quyết định tiêu chuẩn quét chính nó?
3. Một rule vẫn tồn tại thì có thể “bị tắt” theo những cách nào?
4. Vì sao CodeQL `results: []` không đủ?
5. Cách nhận diện auth/session coverage gap trong ZAP?
6. Vì sao `WARN→INFO` cần review độc lập?
7. Khi nào một FP exception đúng hơn việc hạ severity toàn rule?
8. Thay rule với hash mới cần bằng chứng gì?
9. Baseline nên lấy ở đâu để tránh poisoning?
10. Có thể dùng score CVSS để auto-approve một finding không?
11. Nếu CI luôn xanh vì `continue-on-error`, gate nên phản ứng thế nào?
12. Vì sao phải version cả gate evaluator?
13. Một emergency override hợp lệ cần những field nào?
14. Ai được phê duyệt ngoại lệ, và cần tách quyền ra sao?
15. Nếu scanner tìm thấy issue nhưng job timeout, có nên bỏ finding không?
16. Vì sao changed-only scan không thay full scan?
17. Làm thế nào phát hiện một rule rename làm mất root-cause tracking?
18. Vì sao không bật active ZAP trên production chỉ để “đủ coverage”?

### 38.4. Đáp án định hướng

1. Scanner success là trạng thái công cụ; gate cần đủ provenance/scope/policy/finding decision.
2. Vì tạo vòng tự-phê duyệt; cần trusted policy và evaluator.
3. Exclusions, config không nạp, language sai, pattern không match, workflow skip.
4. Database/query pack có thể thiếu và SARIF có thể partial.
5. Healthcheck identity, đúng handler/operation và response, không chỉ HTTP 200.
6. Nó thay khả năng blocking; không phải remediation.
7. Khi finding cụ thể đã có bằng chứng sai và rule vẫn có true positives.
8. Rule fixtures, before/after diff, coverage, approver, mapping.
9. Từ base/release trusted revision hoặc registry được duyệt.
10. Không; phải xét applicability, confidence, context và policy.
11. Ghi `ANALYSIS_INCOMPLETE` hoặc scanner error, không tạo 0 findings.
12. Vì bản thân logic ra quyết định có thể bị sửa.
13. Artifact, lý do, approval, expiry, mitigation, scan bù và audit.
14. Approver có thẩm quyền độc lập, không phải tác giả PR tự xác nhận.
15. Không; giữ findings đã thấy và ghi partial coverage.
16. Nó chỉ phản ánh phạm vi thay đổi, không toàn repo.
17. Stable root cause/dataflow mapping, old/new rule IDs và evidence.
18. Side effects có thể gây availability/dữ liệu; chỉ test theo scope được phê duyệt.

## 39. Mẫu báo cáo quality gate để kiểm toán

```yaml
# Báo cáo đào tạo; tất cả trạng thái đều CHƯA THỰC THI.
security_quality_gate_report:
  run_id: "training-example-not-executed"
  source_revision: "record-actual-commit"
  target_deployment_revision: "record-if-dast"
  policy_revision: "record-trusted-policy"
  evaluator_revision: "record-trusted-evaluator"
  scanner_versions:
    semgrep: "record-actual-version"
    codeql: "record-actual-version"
    zap: "record-actual-version"

  analysis_integrity:
    expected_rules: "record-from-protected-policy"
    loaded_rules: "not-measured"
    expected_source_groups: "record-from-protected-inventory"
    scanned_source_groups: "not-measured"
    expected_dast_operations: "record-approved-plan"
    reached_dast_operations: "not-measured"
    authenticated_principals: "not-verified"
    execution_completed: false
    fatal_errors: "not-measured"
    report_valid: false

  raw_findings:
    total: null
    blocking: null
    hidden: null
    existing_open: null

  policy_change_review:
    changed_rule_ids: []
    downgraded_severities: "not-assessed"
    disabled_rules: "not-assessed"
    widened_exclusions: "not-assessed"
    changed_thresholds: "not-assessed"
    approvals_verified: false

  exceptions:
    applied: []
    expired: []
    unapproved: []

  decisions:
    analysis_integrity: "NOT_RUN"
    governance: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    overall: "ANALYSIS_INCOMPLETE"

  evidence:
    scanner_logs: "not-attached"
    raw_report_digest: null
    artifact_provenance: "not-verified"
    redact_tokens_and_personal_data: true
```

**Đây không phải một report scan thật.** Cần điền giá trị quan sát từ scanner và CI trusted context, không điền `execution_completed: true` chỉ vì file YAML hợp lệ.

### 39.1. Dashboard nên trình bày rõ ba dòng

```text
Policy governance:    BLOCKED (unapproved rule downgrade)
Analysis integrity:   PASS (required scan scope completed)
Observed findings:    0 visible, 4 raw
Release decision:     NOT AUTHORIZED BY SECURITY GATE
```

Kết quả minh họa cho thấy **“0 visible” có thể đi cùng một gate bị chặn**. Đây là thông tin vận hành hữu ích hơn dòng “0 security issues”.

## 40. Đo lường xem gate có đang yếu dần không

| Chỉ số | Giúp phát hiện | Cạm bẫy |
| --- | --- | --- |
| Unapproved severity changes | Những lần hạ severity | Không bắt pattern/query drift |
| Disabled/removed required rules | Rule bị xóa/tắt | Rule tồn tại chưa chắc chạy |
| Required rule execution coverage | Checks thực chạy | Cần phân biệt query metadata với execution |
| Source/operation coverage | Các file/API còn được kiểm | Số lượng có thể che module trọng yếu |
| Suppression growth/age | Baseline poisoning và ngoại lệ không hết hạn | Có FP hợp lệ cần điều chỉnh rule |
| Policy change approvals | Kiểm soát độc lập | Approval giả do PR tự ghi |
| CI scan errors / skips | Gate không chạy | Không coi “không có findings” là pass |
| Severity mapping changes | Cổng chặn thay đổi ngầm | Mỗi tool có thang riêng |
| DAST auth failures | API private chưa test | 401/403 cũng có thể là negative test hợp lệ |
| Unexpected zero findings | Scan mất phạm vi hoặc parser lỗi | Có thể code thật sự sạch; cần evidence |
| Break-glass frequency | Lạm dụng lối khẩn | Một số incident thật sự cần |
| Rollback/reintroduced findings | Lỗi quay lại | Rule rename có thể tạo fake regression |
| Time-to-triage exceptions | Việc FP/risk review có kịp | Không tối ưu bằng đóng ẩu |
| Protected workflow changes | Required check bị gỡ | Phải có audit từ Git/CI settings |
| Mismatch between scan and deploy | Gate pass trên artifact khác | Tag mutable gây nhầm |
| Reports without provenance | Audit yếu | Hash không đủ nếu nguồn hash không tin cậy |

### 40.1. Audit có thể theo chu kỳ

Một cuộc audit quality gate cần:
1. Lấy danh sách required checks/rules theo revision được bảo vệ.
2. Đối chiếu với CI runs thực.
3. Xem mẫu PR sửa rule/policy/exceptions.
4. Kiểm rights của người duyệt.
5. Kiểm scan source/operation inventory có đầy đủ.
6. Kiểm failures có được báo đúng.
7. Xem kết quả giảm findings bất thường.
8. Review ngoại lệ quá hạn hoặc wildcard.
9. Test một case positive fixture và một invalid report fixture.
10. Kiểm chain source→build→deploy đúng revision.
11. Ghi cải tiến, owner và deadline.
12. Không sử dụng audit để tự thực hiện exploit có tác động lên production.

## 41. Quy trình xử lý khi phát hiện gate đã bị vô hiệu hóa

Khi phát hiện một rule quan trọng bị disable hoặc severity bị hạ trái phép:
1. **Bảo toàn bằng chứng:** policy diff, CI logs, artifacts, approvals, timestamps.
2. **Xác định phạm vi:** từ revision nào thay đổi có hiệu lực, branch/release nào bị ảnh hưởng.
3. **Khôi phục tiêu chuẩn đáng tin:** rollback policy có kiểm soát hoặc áp revision mới đã duyệt.
4. **Không xóa finding history:** giữ raw reports và exceptions đã áp.
5. **Quét lại các artifacts liên quan:** đúng commit/image, rule/scope/targets.
6. **Triage những findings có thể đã bị bỏ qua:** severity, applicability, impact, exploit signals.
7. **Đánh giá deployment và exposure:** đã phát hành bản có issue trong thời gian gate yếu chưa?
8. **Containment nếu có rủi ro cấp bách:** theo incident/risk policy.
9. **Sửa trust boundary:** review permissions, workflow source, branch rules, runner credentials.
10. **Bổ sung regression tests cho gate:** policy diff, source inventory, report parser.
11. **Rà soát các bypass tương tự:** baseline/suppressions, ZAP auth, CodeQL extraction.
12. **Báo cáo minh bạch:** không khẳng định “đã an toàn” chỉ vì chạy lại được một scanner.

### 41.1. Một lỗi quản trị khác lỗi ứng dụng

- **Policy downgrade** là một vấn đề kiểm soát thay đổi/pipeline.
- **SQLi/BOLA thật** là một vấn đề ứng dụng.
- **Scanner outage** là một vấn đề độ bao phủ kiểm tra.
- **Exception sai** là một vấn đề quản lý rủi ro.

Chúng có thể liên quan nhưng cần **owner và remediation riêng**, không đóng hết bằng một ticket “CI fixed”.

## 42. Checklist chống vượt cổng bằng hạ severity hoặc tắt rule

### Trước khi triển khai gate

- [ ] Có expected source/module/route/operation inventory được phê duyệt.
- [ ] Rule/query/scan policy có revision hoặc immutable digest đáng tin.
- [ ] Gate evaluator là thành phần được bảo vệ, không tự chạy script do PR chưa duyệt cung cấp.
- [ ] Branch protection/ruleset và required checks được bật thực, không chỉ tồn tại file YAML.
- [ ] Có code owner/reviewer độc lập cho policy, ignore, baseline, workflows và exceptions.
- [ ] Mọi scanner error, timeout, report parse error đều được xử lý là **incomplete**.
- [ ] Có cách kiểm rule IDs, loaded rules và actual source/operation coverage.
- [ ] Semgrep/CodeQL/ZAP có adapter metadata theo version.
- [ ] Có negative/positive fixtures an toàn cho những rule quan trọng.
- [ ] Có cơ chế so severity/threshold/exclusion/pattern/query changes trước–sau.
- [ ] Có provenance của commit, policy, rule set và artifact deploy.
- [ ] Những exception có owner, approver, evidence, scope và expiry.

### Khi có PR thay rule hoặc thay gate

- [ ] Phát hiện thay đổi severity/ký hiệu mapping và yêu cầu review độc lập.
- [ ] Phát hiện xóa/tắt rule/query hoặc thay effective config path.
- [ ] Kiểm source/operation exclusions có mở rộng không.
- [ ] Kiểm rule/query semantic changes bằng fixtures, không chỉ file hash.
- [ ] Kiểm threshold thay đổi có làm findings chuyển BLOCK→ALLOW không.
- [ ] Kiểm baseline có được sinh từ nguồn tin cậy, không lấy từ chính PR.
- [ ] Không cho tác giả tự approve exception bằng một field text.
- [ ] Suppression chỉ áp exact finding/asset, có expiry và audit.
- [ ] Scan trên trusted policy vẫn chạy trước khi policy change được duyệt.
- [ ] Có before/after finding impact và không làm mất true positives.
- [ ] Không dùng `continue-on-error` hoặc `|| true` để tạo success giả.
- [ ] Không áp config mới chưa phê duyệt làm tiêu chuẩn đánh giá PR.

### Khi đọc kết quả Semgrep/CodeQL/ZAP

- [ ] Đúng source revision, policy revision, tool version và scan run ID.
- [ ] Semgrep quét đủ files, rules nạp, skipped/errors được review.
- [ ] CodeQL database trích xuất đúng modules và query suite chạy thành công.
- [ ] SARIF/JSON hợp lệ, không có unsupported schema bị diễn giải thành empty.
- [ ] ZAP có scope/role/tenant đúng và không chỉ nhận login response.
- [ ] Passive và active checks được báo theo **phạm vi thực**, không phóng đại.
- [ ] Có raw findings, hidden/suppressed, baseline và new actionable counts riêng.
- [ ] Không hạ severity của raw findings chỉ vì mapping dashboard thay đổi.
- [ ] Có finding từ run partial vẫn được triage; phần chưa kiểm giữ trạng thái gap.
- [ ] Đúng image/runtime revision trước khi nói đã kiểm DAST.
- [ ] Không biến alert count 0 thành “ứng dụng không có lỗ hổng”.

### Khi quyết định merge/deploy

- [ ] Analysis integrity gate PASS riêng.
- [ ] Governance/policy-change gate PASS riêng.
- [ ] Finding policy gate đã xử lý mọi blocking findings đúng policy.
- [ ] Exceptions có hiệu lực và đúng phạm vi, không áp cho scanner failures.
- [ ] Nếu dùng emergency override, ghi rõ **không phải security pass**.
- [ ] Approved risk acceptance không bị nhầm với “đã vá”.
- [ ] CI status checks không thể bị đổi/thay thế âm thầm.
- [ ] Artifact được deploy khớp revision đã qua gate.
- [ ] Có audit trail và trách nhiệm đối với những thay đổi làm giảm bảo vệ.
- [ ] Có regression tests ngăn rule/severity/coverage downgrade tái diễn.

### Ghi nhớ

- **Security quality gate là một hệ thống kiểm soát**, không chỉ là `if findings == 0`.
- **Giảm severity, tắt rule, thu hẹp scope và nới threshold** đều có thể làm gate xanh mà không làm phần mềm an toàn hơn.
- **Policy-as-code, evaluator và workflow phải được bảo vệ độc lập** với code PR đang kiểm; code owner và branch rules phải được thực thi thật.
- **Semgrep, CodeQL và ZAP có semantics khác nhau**: cần giữ raw severity/confidence, chứng minh rule/query/stage đã chạy và đúng source/runtime.
- **Suppression/exception hợp lệ phải hẹp, có bằng chứng, người phê duyệt và ngày hết hạn**; không dùng cho scanner error hay thiếu coverage.
- **Scan integrity gate đi trước finding gate**; missing report, wrong artifact, 0 files hay login-only DAST là **INCOMPLETE**.
- **Chỉnh rule để giảm false positive là hợp lệ khi có regression tests và review**, không phải khi chỉ nhằm qua gate.
- **Break-glass là quyết định rủi ro có audit**, không biến một scan chưa chạy thành security pass.
- **Thành công của DevSecOps được đo bằng rủi ro thật đã giảm và độ bao phủ có thể chứng minh**, không phải màu xanh của một dashboard.
