# Lập quyết định lựa chọn dựa trên thử nghiệm thay vì số lượng cảnh báo

Một nhóm DevSecOps chạy **Semgrep** và nhận được 120 cảnh báo, **CodeQL** nhận 48 cảnh báo, còn **OWASP ZAP** chỉ nhận 11 cảnh báo. Có nên chọn Semgrep vì tìm nhiều lỗi hơn? Hay chọn ZAP vì ít noise? **Không.** Ba công cụ không quan sát cùng loại đối tượng; 120 alert có thể chứa nhiều false positive và duplicate, trong khi một ZAP scan báo 0 có thể chỉ quét trang đăng nhập do mất session.

Bài **“Lập quyết định lựa chọn dựa trên thử nghiệm thay vì số lượng cảnh báo”** thuộc chương **Lựa chọn công cụ** trong module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học cần phân biệt **SAST** và **DAST**, chọn kỹ thuật phù hợp cho mã nguồn và ứng dụng đang chạy, đọc/xác minh findings, xử lý false positive và tích hợp **Semgrep, CodeQL, ZAP** vào **CI/CD**.

Bài học tập trung vào **thiết kế thử nghiệm có thể tái hiện, có bằng chứng và tiêu chí đã thống nhất trước**, thay vì xếp hạng công cụ bằng số lượng alert. Những lệnh, URLs, dữ liệu và điểm số ở đây là **minh họa đào tạo**, không phải benchmark sản phẩm. Chỉ thử trên mã và môi trường **được cấp phép**, với tài khoản/fixture giả và request không phá hoại.

> **Nguyên tắc:** Chọn công cụ theo **rủi ro cần phát hiện, coverage thực, tỉ lệ đúng/sai trên dữ liệu đã xác minh, chi phí triage, vận hành và mức độ phù hợp với quy trình**. Số lượng alert chỉ là tín hiệu cần diễn giải, không là thước đo chất lượng độc lập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết câu hỏi lựa chọn công cụ dựa trên **risk coverage và use cases**.
2. Phân biệt nhiệm vụ **Semgrep, CodeQL, ZAP** với SCA, secret scan và kiểm thử thủ công.
3. Xây **golden dataset** gồm vulnerable/safe counterparts và ground truth.
4. Đo **TP, FP, FN, TN, precision, recall, F1** đúng đơn vị, không bỏ qua scan failures.
5. Đo **unique confirmed root causes, duplicates, scope, triage time và CI/CD cost**.
6. Làm thử nghiệm công bằng, ghi tool/config version, commit, image, quyền và scan policy.
7. Định nghĩa **mandatory gates, decision matrix và sensitivity analysis**.
8. Đánh giá an toàn DAST, source privacy, license, retention và bảo trì.
9. Thử cách phối hợp công cụ mà không cộng bừa alerts khác loại.
10. Ra quyết định có evidence, owner, giới hạn và kế hoạch đánh giá lại.

## 1. Trước hết, viết rõ quyết định cần đưa ra

Thay vì “công cụ nào tìm nhiều nhất”, hãy đặt một câu hỏi có thể kiểm:

> “Với backend Java/Spring và API đơn hàng, đội muốn phát hiện những điểm yếu quan trọng trước merge và sau deploy. Bộ công cụ nào cho bằng chứng đáng tin, chạy được trong CI, không quá tải người triage và không gây side effect trên staging?”

Câu hỏi cần nói rõ:
- **Đối tượng:** Java/Spring code, build, API operations, gateway, runtime config.
- **Risk classes:** SQL injection, XSS, SSRF, BOLA/BFLA, session/cookie, config.
- **Thời điểm:** pull request, nightly, release/staging.
- **Phạm vi:** repository, modules, endpoints, roles, tenants, feature flags.
- **Ràng buộc:** source privacy, credentials, scan time, CI resources và budget.
- **Hành động:** chọn một tool, bổ sung tool khác, hay dùng nhiều kỹ thuật.

### 1.1. Những câu hỏi khác nhau cần thử nghiệm khác nhau

| Quyết định | Evidence thích hợp |
| --- | --- |
| Semgrep làm PR gate được không? | Rule coverage, true findings, false positives, latency |
| CodeQL có bổ sung giá trị không? | Unique confirmed dataflow paths và build/extraction cost |
| ZAP có phát hiện cấu hình runtime hữu ích không? | Route/auth coverage, verified response findings, scan safety |
| Có nên dùng hai SAST cùng lúc? | Incremental TP/root cause, noise thêm, thời gian |
| Cần API authorization test riêng không? | Role × operation × object × state tests |
| Có thể dùng scanner severity làm blocking gate không? | Severity reliability, analyst triage và policy |

Một đáp án tốt có thể là **Semgrep PR**, **CodeQL full analysis**, **ZAP staging** và **regression API thủ công/tự động**; không bắt buộc có một “winner” duy nhất.

## 2. Phân biệt đối tượng SAST và DAST trước khi so

**SAST** đọc source/bytecode/biểu diễn trung gian theo năng lực engine để tìm pattern và dataflow. Nó không tự xác định mọi runtime behavior, business rule và cách proxy phát HTTP headers.

**DAST** quan sát ứng dụng đang chạy qua request/response, phụ thuộc route được khám phá, auth, data state và scan policy; nó không tự nhìn thấy mọi source hoặc endpoint không được truy cập.

| Chiều | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Loại | SAST rules/dataflow tùy phiên bản/config | SAST database, queries, dataflow | DAST HTTP/web/API |
| Đầu vào | Source và rules | Source/build/extraction/query packs | Running target, routes, session |
| Bằng chứng | File/line/rule/match hoặc trace | Query/locations/codeflow | URL, request/response, rule |
| Điều kiện | Rules nạp, files/language scanned | Database/module và queries complete | Target reachable, auth và stages complete |
| Mạnh trong | Patterns và custom policies | Deep source/dataflow khi query hỗ trợ | Headers, cookies, runtime behavior |
| Khoảng mù | Dynamic config, unsupported paths | Framework models, business logic | Unvisited route, cross-user authorization oracle |

Đây là **khung giải thích**, không là bảo đảm một phiên bản nào phát hiện được mọi loại lỗi. Kiểm version, licenses, query packs, rule features và limitations trong thử nghiệm thực.

### 2.1. Tránh benchmark sai loại công cụ

- ZAP không được chấm thấp vì không tìm secret hardcoded trong source chưa đọc.
- Semgrep không thể tự chứng minh `Set-Cookie` thực do proxy production phát.
- CodeQL không biết order B2 thuộc tenant B nếu business policy không có trong model.
- SCA/SBOM cần thiết để inventory dependency CVE, không phải mục tiêu chính của baseline ZAP.
- BOLA hoặc workflow double-spend thường cần **oracle nhiều user/state** ở API/manual tests.

Khi một test không phù hợp, ghi **không thuộc phạm vi đánh giá của technique**, không tự coi là false negative.

## 3. Vì sao tổng số alert không đo năng lực phát hiện?

Một raw alert có thể:
- Là true positive.
- Là false positive.
- Là duplicate của một root cause.
- Đúng về code pattern nhưng **not applicable** trên artifact deploy.
- Chỉ có confidence thấp, chưa đủ evidence.
- Đến từ tool đang scan partial.
- Có severity cao do rule mặc định, không phản ánh business impact.

### 3.1. Ví dụ dữ liệu giả

| Candidate | Raw alerts | Unique confirmed root causes | Raw FP alerts | Duplicates |
| --- | ---: | ---: | ---: | ---: |
| Config A | 94 | 8 | 24 | 62 |
| Config B | 23 | 10 | 5 | 8 |
| Config C | 14 | 6 | 2 | 6 |

Không được lấy `8/94` làm “precision theo root cause”, vì **tử và mẫu đang có đơn vị khác nhau**. Trước khi tính metric, cần xác định **đơn vị prediction** và mapping duplicate.

### 3.2. Khi nào số alert vẫn hữu ích?

Nó hữu ích để đo:
- Khối lượng triage.
- Sự thay đổi noise khi nâng rules.
- Raw/visible/suppressed count.
- Những lần đột ngột có 0 findings do rule/scope lỗi.
- Các query/rule báo nhiều bản sao của cùng vấn đề.

Nhưng phải đi cùng **unique confirmed issues, FP/FN trên dataset, scan integrity và coverage**.

## 4. Evaluation charter: khóa tiêu chí trước khi xem kết quả

Một bản kế hoạch thí nghiệm nên chứa:

| Trường | Nội dung |
| --- | --- |
| Decision owner | AppSec + service/CI owner |
| Goal | Bộ SAST/DAST cho Java/Spring và API |
| Candidates | Semgrep, CodeQL, ZAP và workflow kết hợp |
| Version/config | Scanner, rules/query packs, license, mode |
| Code and runtime | Source commit, target image digest, config revision |
| Scope | Source modules, APIs, roles, tenant, exclusions |
| Ground truth | Positive/negative cases, reviewer, oracle |
| Metrics | Coverage, TP/FP/FN, time, triage, reliability, cost |
| Mandatory gates | No unauthorized scan, valid run, security/privacy |
| Data protection | Synthetic records, secret redaction, retention |
| Acceptance | Thresholds/trọng số được duyệt trước |
| Reproducibility | Run ID, seed, logs, raw report, versions |
| Stop conditions | Auth failure, side effect, timeout, scope drift |

### 4.1. Những giả thuyết có thể bác bỏ

- **H1:** CodeQL phát hiện thêm unique confirmed source→sink issues so với Semgrep trên cùng Java cases.
- **H2:** Semgrep với rules review có đủ tốc độ và chất lượng evidence cho PR.
- **H3:** ZAP xác minh được runtime cookies/headers mà source scan chưa chứng minh được.
- **H4:** Kết hợp công cụ tăng coverage critical scenarios với mức triage cost chấp nhận được.
- **H5:** Rule tuning giảm FP nhưng **không** làm mất positive controls quan trọng.

Không đổi metric/trọng số sau khi thấy kết quả chỉ để chọn công cụ quen thuộc.

## 5. Golden dataset: ground truth quan trọng hơn số lượng samples

Muốn tính tỷ lệ phát hiện đúng, trước hết phải biết case nào **thực sự có lỗ hổng** và case nào **thực sự an toàn theo một oracle xác định**. Không thể để chính scanner là người quyết định cả “đáp án” lẫn “bài làm”; như vậy sẽ thiên lệch cho công cụ đang được đánh giá.

Bộ dữ liệu kiểm thử nên gồm:

1. **Vulnerable positive controls:** ví dụ lỗi được tạo trong lab riêng hoặc finding thực đã xác minh.
2. **Fixed counterparts:** phiên bản sửa nguyên nhân gốc, vẫn duy trì chức năng hợp lệ.
3. **Hard negatives:** những đoạn code có vẻ nguy hiểm nhưng thực tế đã có sanitizer, authorization hoặc query parameterization đúng.
4. **Hard positives:** đường gọi qua helper, nhiều module, framework callbacks hoặc các điều kiện runtime khó.
5. **Different business states:** user, tenant, object ownership, trạng thái giao dịch.
6. **Not applicable cases:** source tồn tại nhưng không nằm trong artifact/runtime được xét.
7. **Out-of-scope cases:** lỗi có thật nhưng không phải lớp công cụ hoặc mode được đánh giá.
8. **Held-out cases:** chưa dùng để điều chỉnh rule/query trong thời gian benchmark.

### 5.1. Một mẫu manifest cho case

```yaml
# Đặc tả thử nghiệm nội bộ, không phải config chạy trực tiếp.
dataset:
  dataset_revision: "reviewed-fixtures-v1"
  system: "synthetic-orders-service"
  source_revision: "record-lab-commit"
  cases:
    - id: "SAST-SQL-001"
      weakness: "CWE-89"
      expected: "VULNERABLE"
      oracle: "Untrusted request data reaches string-built SQL"
      source_scope: "orders-service"
      reviewer: "independent-appsec-reviewer"
      allowed_verification: "source-review-and-unit-test"

    - id: "SAST-SQL-001-FIX"
      weakness: "CWE-89"
      expected: "SAFE_FOR_TESTED_PATH"
      oracle: "Bound parameter is used for SQL data value"
      source_scope: "orders-service"
      reviewer: "independent-appsec-reviewer"

    - id: "DAST-COOKIE-001"
      weakness: "CWE-1004"
      expected: "MISSING_HTTPONLY"
      target: "isolated-staging"
      operation: "POST /api/auth/login"
      oracle: "Session cookie lacks HttpOnly in actual Set-Cookie"
      allowed_verification: "passive-HTTP-header-check"

    - id: "AUTHZ-ORDER-001"
      weakness: "CWE-639"
      expected: "VULNERABLE"
      target: "isolated-staging"
      accounts: ["buyer-a-test", "buyer-b-test"]
      objects: ["order-a-test", "order-b-test"]
      oracle: "Buyer A must not read buyer B's order"
      allowed_verification: "non-destructive-two-account-test"
```

Không lưu token, session cookie thật hoặc dữ liệu người dùng vào manifest. Các tên account/object chỉ là định danh fixture.

### 5.2. Ground truth không được lấy từ thông báo của scanner

Một rule SAST báo `CWE-89` không tự chứng minh SQL injection. Người review cần kiểm source→sink, parameterization và khả năng đi tới code path. Một ZAP alert phản chiếu input không tự chứng minh XSS nếu browser chỉ hiển thị JSON dưới context an toàn; cần nhìn cách dữ liệu được tiêu thụ.

Nếu reviewer bất đồng:

- Đánh dấu `INCONCLUSIVE`, không ép thành TP hoặc FP.
- Mời reviewer thứ hai không phụ thuộc công cụ.
- Ghi luận cứ, source commit, route và phiên bản môi trường.
- Sửa nhãn ground truth có version nếu xuất hiện bằng chứng mới.
- Chạy lại **toàn bộ candidate** trên bộ nhãn sửa, không chỉ một tool.

### 5.3. Độ lớn và tính đại diện quan trọng hơn 100% trên 5 mẫu

Một rule được viết đúng theo năm dòng fixture có thể đạt recall 100% trên năm dòng đó nhưng bỏ sót helper, ORM, dynamic dispatch và paths khác. Nên lấy mẫu theo:

| Chiều | Các biến thể |
| --- | --- |
| Kiểu lỗi | SQLi, XSS, SSRF, authorization, session, misconfiguration |
| Mức phân tán | Một hàm, liên hàm, liên module, gateway→service |
| Ngữ cảnh | Source, config, runtime browser/API |
| Quyền | Anonymous, buyer, support, admin, tenant A/B |
| Trạng thái | Draft, finalized, queued, canceled |
| Kiểu dữ liệu | Query, path, body, header, WebSocket/GraphQL khi thuộc scope |
| Lớp đối chứng | Unsafe, fixed, looks-unsafe-but-safe |
| Khả năng áp dụng | Deployed, feature-disabled, test-only, generated code |

Báo rõ các nhóm **chưa có case**. Không suy tỷ lệ trên một bộ nhỏ thành năng lực của scanner ở mọi codebase.

## 6. Bốn nhãn TP, FP, FN, TN và trạng thái không đánh giá

Với mỗi **test opportunity đã gắn ground truth**, xác định công cụ có thực sự phát hiện điểm yếu đó không:

| Ground truth | Scanner dự đoán có weakness | Scanner không dự đoán |
| --- | --- | --- |
| Vulnerable | **TP — True Positive** | **FN — False Negative** |
| Safe | **FP — False Positive** | **TN — True Negative** |

- **TP:** công cụ báo đúng một weakness thật thuộc case, có evidence.
- **FP:** công cụ báo weakness nhưng oracle đã chứng minh case safe theo mục tiêu.
- **FN:** scanner đã phân tích được case vulnerable trong scope nhưng không nhận diện.
- **TN:** một negative-control case được kiểm hợp lệ và không sinh finding sai.
- **UNCOVERED/INVALID/INCONCLUSIVE:** không đủ phạm vi hoặc evidence; không được chuyển âm thầm thành TN.

Không được gọi mọi dòng không bị báo trong production là **TN**; để biết TN phải có **ground truth âm** cho đơn vị đó.

### 6.1. Ví dụ về coverage gap

Nếu CodeQL database thiếu hoàn toàn module `orders-service`, không xem 20 case thuộc module đó là “đã quét, không findings”. Đây là **scan integrity/coverage failure**. Tương tự, ZAP chỉ gặp `302 /login` chưa có bằng chứng kiểm authorization của API.

Khi đánh giá **năng lực detector trong coverage hợp lệ**, những case không kiểm được phải được tách. Khi đánh giá **workflow end-to-end**, những case bị bỏ lại vẫn là coverage misses, không được biến mất khỏi denominator mà không giải thích.

### 6.2. Số cảnh báo không đồng nghĩa số prediction

Nếu một scanner báo cùng root cause ở 12 dòng, quy ước có thể:
- Match về một `case_id` rồi đếm một TP.
- Giữ 12 raw alerts để đo duplicate/triage cost.
- Ghi 12 locations nếu các đường đi có ý nghĩa remediation riêng.

Không đếm 12 TP chỉ vì rule phát ra 12 dòng.

## 7. Precision, recall, F1 và các mẫu số phải minh bạch

Với các đơn vị đánh giá thống nhất:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

\[
F_1 = \frac{2TP}{2TP + FP + FN}
\]

- **Precision:** trong các prediction có finding, tỷ lệ được xác minh đúng là bao nhiêu?
- **Recall:** trong các case vulnerable thuộc tập được đánh giá, công cụ tìm được bao nhiêu?
- **F1:** điểm tóm tắt cân bằng precision và recall; không mô tả business impact.
- **Support:** số case vulnerable/safe và số unresolved; phải công bố.

Nếu `TP + FP = 0`, precision **không xác định**; nếu `TP + FN = 0`, recall **không xác định**. Ghi `N/A` thay vì tự gán 0 hoặc 100%.

### 7.1. Ví dụ phép tính

Có 20 cases: 12 vulnerable, 8 safe. Tool A có:
- TP = 9.
- FN = 3.
- FP = 2.
- TN = 6.

Do đó:
- Precision = 9/11 ≈ **81,8%**.
- Recall = 9/12 = **75,0%**.
- F1 = 18/(18+2+3) ≈ **78,3%**.

Những số này phản ánh **chính bộ cases** và cấu hình đo được, không đảm bảo 75% recall cho toàn bộ lỗi chưa biết.

### 7.2. Vì sao accuracy dễ làm sai quyết định?

Trong tập 1.000 negative controls và 5 vulnerable cases, một tool báo 0 có thể đạt accuracy gần 100% vì đoán tất cả “safe”, nhưng recall thực tế là 0/5. Với security testing, **critical class misses** phải được báo riêng.

### 7.3. Interval và độ bất định

Nếu chỉ có 6 vulnerable cases thì TP=6 cho recall 100% trên mẫu, nhưng độ bất định rất lớn. Với một pilot nhỏ:
- Báo đúng numerator/denominator.
- Có confidence interval nếu đội có phương pháp thống kê phù hợp.
- Không dùng hàng chục chữ số thập phân tạo vẻ chính xác giả.
- Làm sensitivity analysis khi thêm/bớt vài hard cases.
- Không chọn test cases sau khi đã thấy results.

## 8. Thước đo coverage: đã kiểm gì, chưa kiểm gì?

Một scanner chỉ có thể phát hiện ở những nơi nó **thực sự phân tích hoặc truy cập**. Vì vậy cần đo coverage theo **đơn vị thích hợp**.

| Kỹ thuật | Coverage evidence cần | Ví dụ coverage gap |
| --- | --- | --- |
| Semgrep | Files/languages được scan, rules thực nạp, skipped/errors | `.semgrepignore` bỏ hết auth module |
| CodeQL | Build/extraction modules, query pack và execution logs | DB thiếu `orders` vì build command sai |
| ZAP | URLs/operations/methods, authenticated principals, scan stages | Mọi request `/api/**` redirect login |
| Manual/API tests | Role × operation × object × state | Chỉ thử buyer A, không thử buyer B |
| SCA | SBOM/dependency lock/runtime image | Chỉ scan manifest, thiếu embedded library |

### 8.1. Hai tỷ lệ không được trộn

- **Coverage rate:** 80/100 operations nằm trong expected plan đã được kiểm hợp lệ.
- **Detection recall trên cases thuộc scope hợp lệ:** 9/12 vulnerable cases được phát hiện.

Không dùng recall trên 80 operations rồi tuyên bố mọi 100 operations an toàn. Có thể báo end-to-end scenario coverage để phản ánh 20 operations còn thiếu.

### 8.2. Phát hiện “zero alerts” giả

Đánh dấu **ANALYSIS_INCOMPLETE**, không `CLEAN`, khi:
- 0 source files hoặc 0 rules được nạp ngoài dự kiến.
- CodeQL không extract module cần kiểm.
- ZAP auth session sai, target không phải image dự kiến.
- Tool timeout, cancel hoặc report không đầy đủ.
- JSON/SARIF parse lỗi.
- Scan flags mới vô tình disable required checks.
- Filter/baseline suppress toàn bộ raw findings.
- Câu lệnh CI lỗi nhưng wrapper tiếp tục xuất `[]`.

**Quality gate cho tính toàn vẹn** phải chạy trước **finding threshold gate**.

## 9. Duplicates và phân nhóm theo root cause

Một lỗi `OrderQueryService` thiếu tenant filter có thể xuất hiện qua:
- REST `GET /orders/{id}`.
- GraphQL `order(id:)`.
- Export job.
- Một custom rule ở hai files.
- Một CodeQL path qua hai callers.

Nếu tất cả cùng một root cause, một bộ benchmark có thể đo:
- **Raw findings:** phản ánh tải đọc.
- **Unique confirmed root causes:** phản ánh các điểm yếu độc lập.
- **Affected entrypoints:** phản ánh phạm vi exploit/verification.
- **Missed entrypoints:** phản ánh những đường bị bỏ sót.
- **Fix effort:** phản ánh remediation cost.

### 9.1. Fingerprinting phải tránh lệ thuộc số dòng

Nếu thêm 20 dòng comment trước một sink, `file:line` thay nhưng vulnerability chưa đổi. Nên có case ID, rule family, source/sink/function, asset/entrypoint và reviewer mapping.

**Không gộp toàn bộ CWE-89 thành một finding**, vì hai unsafe SQL paths độc lập có thể cần hai bản sửa.

### 9.2. Những alert cùng root cause nhưng khác impact

Ví dụ một root cause bị gọi từ user-level API và admin export. Vẫn có thể một remediation chung, nhưng route admin có quyền rộng hơn, impact khác. Giữ entrypoint/role matrix trong report thay vì chỉ còn một số “root cause = 1”.

## 10. Chống thiên lệch trong quá trình thử nghiệm

Benchmark có thể bị thiên lệch bởi:
- Một công cụ được custom tuning 3 tuần, công cụ khác chạy default.
- Tác giả rule đã biết trước held-out cases.
- Chỉ lấy những lỗi được một scanner báo, không có independent truth set.
- Reviewer biết thương hiệu và severity trước khi xác minh.
- Chạy một SAST full repo, một SAST chỉ diff.
- ZAP một lượt có auth, một lượt không auth.
- Công cụ này được cấp nhiều thời gian/quota hơn.
- Chỉ công bố lần scan nhanh nhất và bỏ những lần crash.
- Tối ưu trọng số sau khi thấy winner.
- So runtime mà bỏ chi phí setup/build/cleanup.

### 10.1. Protocol công bằng

1. Đóng băng evaluation charter, risk priorities và matching rules.
2. Ghi candidate version, config và tune-budget công khai.
3. Dùng cùng source commit; DAST kiểm image được build từ commit tương ứng.
4. Cố gắng chạy trong điều kiện runner/hardware tương đương, ghi khác biệt.
5. Có development fixtures riêng và held-out cases.
6. Review findings **ẩn tên tool** nếu khả thi.
7. Người thứ hai phân xử disagreement.
8. Công bố incomplete/failed runs và unknowns.
9. So tương ứng **cùng kỹ thuật**; với SAST+DAST đo khả năng bổ sung.
10. Không thay hypothesis/weights khi kết quả không như mong đợi.

### 10.2. So sánh out-of-box và tuned theo hai cột

| Chế độ | Mục tiêu |
| --- | --- |
| **Out-of-box** | Đo tốc độ onboarding và khả năng phát hiện mặc định trong cấu hình hợp lệ |
| **Tuned** | Đo chất lượng sau ngân sách customization tương đương |
| **Operational pilot** | Đo CI reliability, triage và maintenance trong thời gian vận hành |

Một tool chỉ đạt kết quả tốt sau nhiều tuần custom rule cần tính chi phí đó; một công cụ mặc định tạo FP nhiều có thể cải thiện sau tuning. Cần ghi rõ cả hai.

## 11. Đọc và xác minh findings thay vì tin severity label

Một **true positive** cần có bằng chứng liên quan **đường yếu thực sự**, không chỉ rule ID. Cùng một alert có thể đúng về pattern nhưng sai về điều kiện áp dụng.

### 11.1. Quy trình triage từng finding

1. Kiểm đúng run, commit/image, rule version và scope.
2. Đọc thông điệp rule/query và giả định underlying detector.
3. Đối chiếu source→sink hoặc HTTP request→response đã che dữ liệu.
4. Kiểm authentication, authorization và configuration context.
5. Có thể tái hiện bằng **fixture nhỏ, không phá hoại** không?
6. Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE` hay `INCONCLUSIVE`.
7. Liên kết finding với root cause ID, affected operations và reviewer.
8. Ghi remediation/retest oracle phù hợp.
9. Nếu có bất đồng, mời reviewer thứ hai.
10. Không xóa dữ liệu raw khi tạo normalized report.

### 11.2. Điều gì khiến finding actionable?

Một rubric **0–3** có thể dùng:

| Điểm | Actionability |
| ---: | --- |
| 0 | Không đủ thông tin để xác minh |
| 1 | Có location nhưng thiếu context |
| 2 | Có code/request evidence, cần reviewer bổ sung |
| 3 | Có root cause, đường tái hiện an toàn, remediation và retest rõ |

Rubric phải được thống nhất trước, review các trường hợp biên. **Actionability khác severity và exploitability**. Một vấn đề Critical có thể bị scanner báo với evidence chưa đủ, nhưng nhóm vẫn phải triage ưu tiên cao chứ không hạ severity tùy tiện.

### 11.3. Cảnh báo sai có nhiều nguyên nhân

- **Semgrep:** regex/AST pattern thấy chuỗi trông nguy hiểm nhưng không tới sink; sanitizer nằm ở wrapper khác.
- **CodeQL:** dataflow model chưa biết sanitizer hoặc source context hợp lệ.
- **ZAP:** reflection trong JSON bị hiểu như XSS; cookie không nhạy cảm bị đánh đồng session cookie.
- **Applicability:** source file không build/deploy; dependency chỉ ở test scope.
- **Duplicate:** nhiều callsites của cùng root cause.
- **State mismatch:** test chạy khi principal chưa đăng nhập hay dữ liệu không tồn tại.

**Không gọi một finding là false positive chỉ vì “không tái hiện được”**. Có thể thiếu auth, feature flag hoặc input state. Đánh dấu inconclusive và làm rõ điều kiện.

## 12. Triage effort và mức phát hiện hữu ích

Công cụ miễn phí nhưng cần 20 giờ reviewer mỗi tuần có thể tốn hơn công cụ có license nhưng actionable findings rõ. Ngược lại, tool trả ít false positives mà bỏ sót Critical path có thể không đáp ứng mục tiêu.

### 12.1. Các chỉ số cần đo

| Metric | Công thức hoặc phép đo | Lưu ý |
| --- | --- | --- |
| Time-to-first-actionable | Từ scan start đến khi finding được xác minh đủ giao owner | Bao gồm setup/review |
| Reviewer minutes per raw alert | Tổng phút review / raw alerts triaged | Đo backlog, ảnh hưởng duplicate |
| Reviewer hours per unique TP | Tổng giờ review / unique confirmed issues | Không so nếu severity mix khác nhau |
| FP investigation time | Phút cho FP/NA | Ghi nguyên nhân thường gặp |
| Duplicate triage ratio | Duplicates / raw alerts mapped | Cần rule matching nhất quán |
| Inconclusive share | Cases chưa có kết luận / cases đã xem | Không ép thành FP |
| Retest effort | Thời gian kiểm fix và re-run | Tùy test harness |
| Developer feedback delay | Từ PR commit đến có feedback hữu ích | Không chỉ scanner wall time |

Dùng một khoảng pilot representative, không tối ưu để người review đóng ticket nhanh nhưng thiếu chứng cứ.

### 12.2. Một ví dụ hai cấu hình cùng coverage

| Số liệu giả định | Config A | Config B |
| --- | ---: | ---: |
| Unique confirmed vulnerabilities | 9 | 9 |
| Raw findings | 90 | 22 |
| FP alerts | 20 | 4 |
| Duplicate alerts | 61 | 9 |
| Reviewer hours | 18 | 7 |
| Critical misses | 1 | 1 |

Nếu cùng root-cause coverage và không có khác biệt quan trọng ở affected entrypoints, B có thể tiết kiệm triage. Nhưng phải kiểm **B có âm thầm exclude module hay disable rule không**.

## 13. Semgrep: phép thử có mục đích cho PR gate

Với Semgrep, benchmark nên trả lời:
- Có hỗ trợ ngôn ngữ/framework và syntax dự án trong version/config đang xét?
- Rules thực sự được load là gì?
- Có nhận ra các patterns/vulnerable cases đặt trong fixture không?
- Có tạo nhiều FP với generated code, tests, wrappers hoặc sanitizer?
- Có thể viết rule tùy biến và unit-test nó với effort phù hợp?
- Có trả file/line/metadata/CWE để developer hành động?
- Thời gian scan PR và full repository?
- Có bị `.semgrepignore` hoặc glob loại phần source trọng yếu không?

### 13.1. Ví dụ lệnh tham khảo

```bash
# Giả định rules được duyệt và thư mục artifacts đã được tạo.
semgrep scan \
  --config security/semgrep-rules.yml \
  --json --output artifacts/semgrep-results.json .
```

**Lệnh không được chạy trong bước viết bài.** File rules ở đây không có sẵn; cần cấu hình thực và xác minh semantics theo phiên bản Semgrep. Không đọc `results.length` trước khi biết parser/config errors, rule inventory và source scope.

### 13.2. Bộ fixture Semgrep cho SQL input

| Case | Mô tả | Ground truth cần chứng minh |
| --- | --- | --- |
| S1 | Nối untrusted request parameter vào SQL string | Unsafe source→sink |
| S2 | Query dùng bind parameter | Safe đối với đường SQL data value này |
| S3 | Nối chuỗi cho log, không đi tới DB | Không phải SQLi theo mô tả |
| S4 | User chọn sort field qua allowlist | Kiểm allowlist exhaustive theo policy |
| S5 | Query xây qua hai helper methods | Unsafe nếu input tới sink |
| S6 | ORM query dùng raw fragment từ request | Cần review taint/sink cụ thể |
| S7 | Code chỉ ở test fixture không deploy | Phân biệt source weakness và runtime applicability |
| S8 | Sanitization chỉ ở controller, service có caller khác | Xác minh toàn call graph |

Có thể tự viết một heuristic rule để thử semantics, nhưng **không tuyên bố nó tìm mọi SQLi**. Khi thay rule, kiểm positive/negative fixtures và những findings bị mất do thay đổi.

### 13.3. Không tính `ERROR` của Semgrep là CVSS Critical

Severity của Semgrep là metadata theo rule/product workflow; **không cùng thang** với ZAP risk và CodeQL security severity. Khi đánh giá tool, lưu **raw severity**, rồi dùng một **risk policy** độc lập để phân loại xử lý.

## 14. CodeQL: thử từ build/extraction tới dataflow

CodeQL không chỉ là “chạy một câu lệnh và đếm SARIF results”. Với Java/Spring Boot:
1. Xác định source commit và modules phải được extract.
2. Chạy build command phù hợp.
3. Tạo CodeQL database hợp lệ.
4. Kiểm extract coverage và missing modules.
5. Chạy query pack/suite an ninh thực sự cần.
6. Xem query errors và scanner status.
7. Lưu SARIF cùng tool/query revisions.
8. Map findings về case/root-cause IDs.
9. Review source→sink flows, sanitizer và business context.
10. Tính overhead của build/analysis trong CI.

### 14.1. Lệnh minh họa

```bash
# Tham khảo cho dự án Java/Kotlin có Maven Wrapper hợp lệ.
codeql database create ./codeql-eval-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-eval-db codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql-eval.sarif
```

**Không thực thi trong bước biên soạn.** Cần xác minh tên pack, version, flags, build, license/access phù hợp môi trường thực. Query pack tổng quát không tự bảo đảm các lớp lỗi đích đều được kiểm; phải có **required queries inventory**.

### 14.2. Case kiểm interprocedural

Ví dụ:
- Controller lấy `sortBy` từ request.
- Mapper chuyển dữ liệu qua DTO.
- Helper tạo SQL fragment.
- Repository đưa fragment vào câu query.

Nếu một CodeQL query nhận ra flow qua bốn lớp còn rule Semgrep pattern không nhận, đó có thể là **incremental detection value**. Nhưng phải kiểm:
- Có true positive?
- Có caller/sanitizer thay đổi?
- Truy vấn có tác động tới runtime thật?
- Evidence developer có thể sửa được?
- Chi phí query và maintenance có chấp nhận được?

Một kết luận chắc chắn cần **mã, flow và oracle**, không chỉ dòng code được tô màu.

### 14.3. Build overhead là một tiêu chí có ý nghĩa

So:
- Warm/cold build time.
- Database creation.
- Extraction failures.
- Query evaluation.
- SARIF upload/ingest.
- Memory/disk usage.
- Re-analysis sau PR change.
- Cache correctness và missing-module detection.

Nếu một tool tăng độ sâu phát hiện nhưng quét PR quá chậm, có thể dùng nó ở nightly/release thay vì loại bỏ hoàn toàn.

## 15. ZAP: thử runtime nhưng phải kiểm scope và safety

DAST cần môi trường đang chạy. Trước khi đánh giá ZAP:
- Có **approved staging target** và host allowlist.
- Test accounts theo roles/tenants hợp lệ.
- Dữ liệu giả, không sử dụng thông tin khách hàng.
- Auth flow, CSRF/session và logout được kiểm.
- OpenAPI/route inventory cập nhật.
- Mock/fake các integration email, payment, webhook, queue.
- Request count, concurrency, timeout, scan policy và stop conditions.
- Cleanup worker/browser/proxy/credential sau test.
- Bằng chứng đúng image digest và config revision.

### 15.1. Baseline minh họa

```bash
# Chỉ dùng trên staging được phép với ngân sách và scope rõ.
zap-baseline.py \
  -t https://staging.example.test \
  -J artifacts/zap-baseline.json
```

Ví dụ nhằm chỉ **baseline/passive-oriented checks** trong môi trường hợp lệ; nó **không** chứng minh mọi API, SQLi, BOLA hay business logic đã được test. Phải xem policy, scan completion và rules thực tế của version.

### 15.2. Phân biệt discovered, reached và tested

- **Listed:** operation có trong OpenAPI.
- **Discovered:** spider/import biết URL/operation.
- **Reached:** scanner gửi request tới đúng handler với session hợp lệ.
- **Tested:** phép kiểm tương ứng thực sự thực hiện/được xác minh.
- **Verified issue:** finding có evidence, được triage theo oracle.

Một endpoint được liệt kê không có nghĩa đã tested. HTTP `302 /login` có thể là evidence rằng authenticated reachability **thất bại**.

### 15.3. BOLA cần một oracle riêng

Đối với đơn hàng:
1. Buyer A đọc A1 thành công.
2. Buyer B đọc B2 thành công.
3. Buyer A yêu cầu B2 với session A còn hiệu lực.
4. Response không trả thông tin B2, theo contract 403/404 hoặc policy tương ứng.
5. Nếu có write operation, xác minh không tạo side effect trái quyền.
6. Ghi route, principal, object, image revision và evidence đã che dữ liệu.

Nếu ZAP tự động không được cấu hình với object ownership oracle, **không cộng kết quả manual/API test vào recall tự động của ZAP**. Có thể báo đây là **coverage của workflow kết hợp**.

### 15.4. Không dùng các phép thử phá hoại để cải thiện điểm

Không active scan production ngoài phạm vi, không tự brute force auth, không gửi payload có khả năng gây mất dữ liệu, không request payment/bulk-delete/email thật. Nếu case có risk cao:
- Dùng integration test với mock.
- Chọn môi trường isolated.
- Giới hạn request/concurrency.
- Ghi `NOT_TESTED_SAFETY_CONSTRAINT` nếu không an toàn để thử.
- Đề xuất kiểm thủ công có phê duyệt thay thế.

## 16. Đo khả năng vận hành trên CI/CD

Một scanner làm tốt trên laptop nhưng không tạo kết quả ổn định trên CI có thể chưa phù hợp required gate.

| Chỉ số | Cách đo |
| --- | --- |
| Cold-start latency | Cài tool, tải deps/rules, build, khởi động |
| Warm-run latency | Có cache nhưng xác minh đúng revision |
| p50/p95 duration | Nhiều lượt representative, báo số mẫu |
| Resource peak | RAM/CPU/disk của runner |
| Completion rate | Tỷ lệ scans xong đúng plan/scope |
| Scanner error rate | Build/query/auth/timeout/parser failures |
| Setup/maintenance time | Giờ của đội để cấu hình và nâng cấp |
| Triage hours | Reviewer time cho unique confirmed issues |
| Report quality | SARIF/JSON, fingerprints, source/request evidence |
| Release compatibility | Hỗ trợ branch, PR, nightly và staging workflows |
| Operational safety | Rate limits, cleanup, credentials, no side effects |
| Data governance | Source privacy, logs, retention, RBAC |

### 16.1. Đo end-to-end, không chỉ analyzer CPU

CodeQL có thêm build/extraction. ZAP có staging deployment, seed fixtures, login, discovery, scan và teardown. Semgrep có setup rules và báo cáo. Nên công bố:
- **Analyzer-only time** để hiểu engine.
- **Total workflow time** để đánh giá CI.
- **Manual preparation/triage time** để hiểu chi phí đội.

### 16.2. Không công bố thống kê quá chính xác trên mẫu nhỏ

Ba lượt chạy không đủ để tuyên bố “p95 = 4,38 phút” có ý nghĩa ổn định. Ghi raw durations/min/max và điều kiện runner trước; với đủ samples thì dùng median, p95 và confidence interval khi phù hợp. Ghi cả **failed runs**, không chỉ những lần nhanh nhất.

## 17. Tính lợi ích bổ sung giữa các công cụ, không cộng raw alerts

Giả sử một bộ gồm 15 **SAST ground-truth vulnerable root causes**:
- Semgrep phát hiện 9.
- CodeQL phát hiện 10.
- Cả hai cùng phát hiện 7.

Khi đó:
- Chỉ Semgrep tìm: 9 − 7 = **2**.
- Chỉ CodeQL tìm: 10 − 7 = **3**.
- **Union:** 9 + 10 − 7 = **12/15**.
- Còn **3** root causes chưa được hai công cụ phát hiện.

Giá trị cần hỏi không phải “9 + 10 = 19 findings”, mà là **CodeQL giúp phát hiện thêm 3 root causes nào, impact ra sao, và cần bao nhiêu công để vận hành?**

### 17.1. Ma trận overlap

| Case ID | Semgrep | CodeQL | Kết luận |
| --- | --- | --- | --- |
| SQL-001 | TP | TP | Overlap; so evidence và triage |
| SQL-002 | FN | TP | Incremental CodeQL value |
| XSS-001 | TP | FN | Incremental Semgrep value |
| AUTH-001 | Heuristic alert, inconclusive | No alert | Cần authorization oracle |
| SQL-003-FIX | FP | TN | Semgrep noise trên case âm |
| CONFIG-001 | Outside static scope | Outside static scope | Dành runtime/config test |

Chỉ coi case `AUTH-001` là TP khi có bằng chứng đúng; không tự nâng “heuristic alert” thành confirmed vulnerability.

### 17.2. ZAP bổ sung theo lớp, không cộng mẫu số SAST

ZAP có thể tìm runtime cookie/header issue không xuất hiện trong source scan. Có thể đo **unique verified weaknesses của workflow** sau khi dedup/cross-tool mapping. Nhưng không cộng recall SAST với recall DAST thành một tỷ lệ nếu **ground-truth populations khác nhau**.

Một dashboard hợp lý tách:
- SAST cases: Semgrep, CodeQL và union.
- Runtime cases: ZAP và targeted API tests.
- Business authorization cases: integration/manual oracle.
- Shared confirmed root causes: liên kết nhưng không đếm đôi.
- Uncovered risk classes: hiển thị rõ.

## 18. Điều kiện bắt buộc (must-have) phải đứng trước scoring

Một công cụ đạt điểm tổng cao nhưng **không được phép truy cập source** hoặc **không thể chạy CI đủ phạm vi** có thể không phải phương án hợp lệ.

### 18.1. Ví dụ mandatory gates

| Gate | Điều kiện | Nếu không đạt |
| --- | --- | --- |
| **Legal/scope** | Có quyền quét repo/host và data | Loại phương án hoặc thiết kế lại |
| **Sensitive data** | Logs/artifacts không lộ source/secret/PII ngoài policy | Block until addressed |
| **Required languages** | Hỗ trợ Java/Kotlin/JS cần kiểm theo phiên bản | Gap hoặc tool bổ sung |
| **Scan integrity** | Tool báo lỗi, file skipped, auth gap trung thực | Chưa được dùng required gate |
| **Critical scenarios** | Có cơ chế kiểm classes trọng yếu của dịch vụ | Bổ sung test/tool hoặc loại |
| **CI compatibility** | Có đầu ra/exit semantics/reliability đủ dùng | Chỉ advisory/pilot |
| **DAST safety** | Giới hạn request, test data, stop/cleanup | Không active scan |
| **Governance** | Config/rules/baseline có thể bảo vệ và audit | Không dùng làm mandatory security gate |
| **Maintenance** | Có owner, quy trình rule/query updates | Pilot có thời hạn, chưa rollout toàn đội |

Một phương án có thể **đạt must-have nhờ công cụ bổ sung**: ví dụ SAST + API authorization regression, không nhất thiết một scanner phải tự giải mọi loại lỗi.

### 18.2. “Fail mandatory” không đồng nghĩa “tool tệ”

CodeQL có thể rất hữu ích cho full analysis nhưng không phù hợp bước PR có ngân sách 90 giây. ZAP không thể an toàn thử payment/delete nếu không có sandbox. Kết luận nên là **không phù hợp với use case cụ thể tại thời điểm này**, không gọi tool vô dụng toàn diện.

## 19. Xây decision matrix có thể giải thích

Chỉ sau khi qua mandatory gates, dùng ma trận **điểm 0–5** cho các tiêu chí còn có thể đánh đổi. Trọng số phải được các bên **phê duyệt trước** khi đo.

### 19.1. Một bộ trọng số minh họa

| Tiêu chí | Trọng số | Cần đo thế nào |
| --- | ---: | --- |
| Verified risk coverage | 35% | TP/FN theo classes có ưu tiên, scope |
| Finding actionability & precision | 20% | Independent triage, FP/unknown, remediation evidence |
| CI/operational fit | 15% | End-to-end latency, reliability, resources |
| Safety & data governance | 15% | Permissions, request budget, artifact handling |
| Total cost of ownership | 15% | License, runner, reviewer, maintenance |

Tổng là **100%**. Điểm 0 nghĩa rất kém, 5 nghĩa rất phù hợp với use case. Cần **rubric khách quan** định nghĩa mỗi mức trước benchmark (ví dụ coverage critical scenarios 4/5 chứ không “cảm thấy tốt”).

### 19.2. Công thức điểm

\[
S = \sum_{i=1}^{n} w_i s_i,\quad
\sum_i w_i = 1,\quad s_i \in [0,5].
\]

So sánh hai **workflow** giả định, đều qua mandatory gates:

| Tiêu chí | Weight | Workflow A | Workflow B |
| --- | ---: | ---: | ---: |
| Verified coverage | 0,35 | 3 | 5 |
| Precision/actionability | 0,20 | 4 | 4 |
| Operational fit | 0,15 | 5 | 3 |
| Safety/governance | 0,15 | 5 | 5 |
| TCO | 0,15 | 5 | 3 |
| **Tổng điểm** | **1,00** | **4,10** | **4,20** |

Tính thử:
- A = 0,35×3 + 0,20×4 + 0,15×5 + 0,15×5 + 0,15×5 = **4,10**.
- B = 0,35×5 + 0,20×4 + 0,15×3 + 0,15×5 + 0,15×3 = **4,20**.

**Đây là một minh họa về phương pháp**, không phải điểm số Semgrep/CodeQL/ZAP. B cao hơn A **chỉ 0,10**, chưa đủ nói B luôn tốt hơn trong mọi ưu tiên.

### 19.3. Vẫn phải kiểm những missed high-impact cases

Một workflow có điểm 4,20 nhưng bỏ sót unauthenticated admin access mà mandatory risk coverage yêu cầu thì **không được lấy tổng điểm để hợp thức hóa**. Must-have security controls phải kiểm trước phép cộng điểm.

## 20. Phân tích độ nhạy: thay trọng số có đảo winner không?

Một quyết định dựa trên ma trận gần nhau nên kiểm **sensitivity**:

Giữ nguyên điểm trong bảng, đổi trọng số:
- Verified coverage từ 35% xuống **25%**.
- Total cost từ 15% lên **25%**.
- Các tiêu chí khác giữ nguyên.

Khi đó:
- A tăng 0,10×(5−3) = **+0,20**, thành **4,30**.
- B giảm 0,10×(5−3) = **−0,20**, thành **4,00**.

**Winner đổi**. Điều này cho thấy kết luận phụ thuộc trọng số, không có “công cụ mạnh nhất” độc lập khỏi mục tiêu.

### 20.1. Những thử nghiệm độ nhạy khác

- Có bỏ một case High-impact đang tạo ra lợi thế lớn cho một tool không?
- Có thay cách dedup/root cause mapping không?
- Nếu FP chưa phân xử được tính bất lợi nhất, ranking đổi không?
- Nếu tăng giá license hoặc runner minutes 20%, TCO thay thế nào?
- Nếu nguồn rule/query pack hỗ trợ language mới, score đổi không?
- Nếu auth staging không ổn định, ZAP run reliability giảm ra sao?
- Nếu team ưu tiên PR speed hơn nightly depth, bố cục workflow có đổi không?

### 20.2. Báo “không có winner rõ ràng” cũng là kết quả hợp lệ

Khi score gần nhau và confidence thấp, có thể đề xuất:
- Pilot dài hơn.
- Thêm cases đại diện.
- Chạy song song advisory thay vì bắt buộc chặn.
- Tập trung vào lỗ hổng High-impact mà các tools bỏ sót.
- Thử cải thiện rule/query configuration trước khi quyết định mua thêm.

Không buộc một đáp án “A thắng” chỉ vì cần điền ô lựa chọn.

## 21. Tổng chi phí sở hữu (TCO) không chỉ là giá license

TCO của scanner/workflow gồm:
1. License/subscription và giới hạn users/projects.
2. CPU, RAM, disk, CI minutes.
3. Build/extraction và dependency downloads.
4. Staging deployment/DB/queue/test identities.
5. Chi phí network/hosting và egress.
6. Nhân sự viết/rà soát rules và query packs.
7. Thời gian false-positive triage.
8. Thời gian retest/remediation support.
9. Reporting/SARIF integrations, dashboard, issue tracking.
10. Đào tạo developer và reviewer.
11. Upgrade/breaking changes/incident response.
12. Secret retention, compliance, audit và cleanup.

### 21.1. Công thức khái quát

\[
TCO_{\text{kỳ}} =
C_{\text{license}} + C_{\text{compute}} +
C_{\text{triage}} + C_{\text{maintenance}} +
C_{\text{integration}} + C_{\text{governance}}.
\]

Không đưa những ước tính không có nguồn vào báo cáo thực nghiệm như thể đã đo được. Với thành phần chưa rõ, ghi **unknown/range/assumption**.

### 21.2. Ví dụ cost comparison phải đồng nhất phạm vi

| Thành phần | A | B |
| --- | --- | --- |
| License | Đã kiểm theo loại sử dụng | Đã kiểm theo loại sử dụng |
| CI run | Measured per representative PR | Measured per representative PR |
| Full scan | Measured per release | Measured per release |
| Triage | Reviewer hours per unique TP | Cùng rubric |
| Operations | Upgrade/build failures/cleanup | Cùng reporting window |
| Data risk | Data processing/location/retention | Kiểm theo cùng policy |

Một tool có nhiều tính năng nhưng đội không có quyền dùng trong CI thật sẽ tạo chi phí/rủi ro khác với quảng cáo demo.

## 22. Quyền truy cập, privacy và license là yêu cầu kiểm thử

Một scanner có thể:
- Phân tích source hoàn toàn trong hệ thống nội bộ.
- Gửi metadata/report lên dịch vụ bên ngoài.
- Cần license token, network egress hoặc cloud integration.
- Lưu code excerpts trong finding.
- Sinh HAR có bearer token/cookies khi kiểm DAST.
- Thu log/telemetry mà policy tổ chức cần review.

Những điều này **phụ thuộc phiên bản, deployment model và cấu hình thực**; không gán mặc định đặc tính cho toàn bộ sản phẩm.

### 22.1. Câu hỏi bắt buộc

- Source code có rời khỏi environment được chấp thuận không?
- Dữ liệu nào rời hệ thống: source snippets, paths, identifiers, HTTP bodies?
- Ai có quyền xem dashboard/reports?
- Data residency và retention có phù hợp policy?
- Có self-hosting hoặc local-only option được cấp phép không?
- Scanner có cần token repo/cloud với quyền quá rộng không?
- Có redact cookies, Authorization header, PII và credentials không?
- Logs/failures có tạo artifact chứa secret không?
- Plugin/add-on/query pack có nguồn và update process đáng tin không?
- Điều khoản license có cho phép use case và quy mô dự định không?

### 22.2. Không đánh đổi an toàn để lấy điểm phát hiện cao

Một DAST setup làm mất dữ liệu staging dùng chung hoặc gửi email thật **không vượt mandatory safety gate**, kể cả phát hiện thêm lỗi. Hãy xây staging sandbox, fake dependencies và request budget trước khi đo thêm.

## 23. Độ tin cậy và an toàn vận hành

Một scanner có thể có detection tốt nhưng thường xuyên lỗi:
- Semgrep parser/config errors làm phần source bị bỏ.
- CodeQL build/extraction hỏng ở một monorepo module.
- ZAP session expire, chỉ thấy login.
- CI runner OOM hoặc thiếu disk.
- Upload SARIF sai run/commit.
- Baseline/suppression tự động che findings.
- Tool upgrade đổi severity schema, adapter đọc thành rỗng.

**Không tính lượt scanner không hoàn tất là zero findings.** Phải có hai trạng thái:
- `scan_integrity = COMPLETE/INCOMPLETE/ERROR`.
- `findings_state = VERIFIED/UNVERIFIED/PARTIAL`.

### 23.1. Cleanup là một phần vận hành DAST

DAST test có thể tạo:
- Test users/tokens.
- App containers và proxy.
- DB fixtures.
- Queue jobs, cache entries.
- HAR/HTTP history.
- Cloud namespace theo run.

Khi quét lỗi, bị cancel hay timeout, cleanup hooks `finally/trap/always` có thể không chạy sau runner crash. Với tài nguyên có đời sống ngoài runner cần **lease/TTL và reconciler độc lập**, owner tags, quyền tối thiểu và cleanup verification. **Không dùng lệnh xóa wildcard** ở shared infrastructure để “dọn nhanh”.

### 23.2. Mở rộng scan không được làm hỏng ứng dụng

Khi tăng phạm vi ZAP:
- Xem operation side effects trước.
- Giới hạn request budgets và concurrency.
- Không brute-force endpoints hoặc thực thi active policy không được cấp phép.
- Có synthetic data và fake integrations.
- Có health metrics và stop conditions.
- Nếu một test không thể chạy an toàn, ghi coverage gap hoặc thay bằng integration test.

## 24. Tổ chức thử nghiệm từng giai đoạn

Một lộ trình hợp lý:

```mermaid
flowchart TD
    A["Evaluation charter + mandatory gates"] --> B["Ground truth và oracle review"]
    B --> C["Pilot out-of-box trong lab"]
    C --> D["Tuned benchmark với ngân sách ngang nhau"]
    D --> E["Independent triage + coverage metrics"]
    E --> F["CI operational pilot / staging safe DAST"]
    F --> G["Weighted scoring + sensitivity"]
    G --> H{"Bằng chứng đủ để quyết định?"}
    H -- "Chưa" --> I["Thêm case / pilot / address unknown"]
    I --> E
    H -- "Đủ" --> J["Approve selection / combined workflow"]
    J --> K["Monitor và reevaluate"]
```

### 24.1. Giai đoạn pilot ban đầu

Chỉ dùng:
- Một repository snapshot đã duyệt.
- Một bộ positive/negative cases đại diện.
- Một staging test target có dữ liệu giả.
- Config versions được pin/ghi.
- Reviewer và budget xác định.
- Không cấp quyền production rộng.
- Không dùng dashboard trong pilot làm release gate thật.

### 24.2. Giai đoạn production-ready benchmark

Cho các candidates:
- Cùng mục tiêu detection.
- Ngân sách tuning minh bạch.
- Quy tắc mapping case/root cause ổn định.
- Held-out cases.
- Chạy nhiều lần trên representative PRs.
- Tính failures/latency/cost.
- Review usability và remediation support.
- Test invalid report, wrong build, expired auth.
- Validate alert severity mapping không làm mất raw evidence.

### 24.3. Giai đoạn quyết định

Báo:
1. Mandatory gates đạt/chưa đạt.
2. Verified risk coverage theo category.
3. Raw alerts vs unique root causes.
4. FP/FN, unknowns và scope gaps.
5. Triage hours và end-to-end latency.
6. TCO/privacy/licenses.
7. Weighted scores và sensitivity.
8. Recommended workflow **có điều kiện**.
9. Owner, rollout plan, reevaluation triggers.

## 25. Lab Python offline: đo TP/FP/FN/TN đúng đơn vị

Lab này không gọi scanner, mạng hoặc filesystem; nó mô phỏng những dự đoán đã map tới **case IDs có ground truth**. Mục tiêu là ngăn việc tính sai precision từ raw alert count và ngăn “0 findings” từ scanner lỗi trở thành kết quả tốt.

### 25.1. Mô hình một case và một lượt scan

```python
# training_tool_evaluation.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Case:
    case_id: str
    vulnerable: bool
    covered: bool
    predicted_vulnerable: Optional[bool]


@dataclass(frozen=True)
class Confusion:
    tp: int
    fp: int
    fn: int
    tn: int
    uncovered: int


def evaluate_cases(cases: list[Case]) -> Confusion:
    seen_ids: set[str] = set()
    tp = fp = fn = tn = uncovered = 0

    for case in cases:
        if case.case_id in seen_ids:
            raise ValueError("duplicate case ID")
        seen_ids.add(case.case_id)

        if not case.covered:
            uncovered += 1
            continue

        if case.predicted_vulnerable is None:
            raise ValueError("covered case has no prediction")

        if case.vulnerable and case.predicted_vulnerable:
            tp += 1
        elif not case.vulnerable and case.predicted_vulnerable:
            fp += 1
        elif case.vulnerable and not case.predicted_vulnerable:
            fn += 1
        else:
            tn += 1

    return Confusion(tp, fp, fn, tn, uncovered)


def precision(c: Confusion) -> Optional[float]:
    n = c.tp + c.fp
    return c.tp / n if n else None


def recall(c: Confusion) -> Optional[float]:
    n = c.tp + c.fn
    return c.tp / n if n else None


def f1(c: Confusion) -> Optional[float]:
    n = 2 * c.tp + c.fp + c.fn
    return 2 * c.tp / n if n else None


class ToolEvaluationTests(unittest.TestCase):
    def test_confusion_matrix(self):
        cases = [
            Case("p1", True, True, True),
            Case("p2", True, True, True),
            Case("p3", True, True, False),
            Case("n1", False, True, True),
            Case("n2", False, True, False),
        ]
        c = evaluate_cases(cases)
        self.assertEqual(c, Confusion(2, 1, 1, 1, 0))
        self.assertAlmostEqual(precision(c), 2 / 3)
        self.assertAlmostEqual(recall(c), 2 / 3)
        self.assertAlmostEqual(f1(c), 2 / 3)

    def test_uncovered_is_not_true_negative(self):
        cases = [
            Case("p1", True, False, None),
            Case("n1", False, True, False),
        ]
        c = evaluate_cases(cases)
        self.assertEqual(c, Confusion(0, 0, 0, 1, 1))

    def test_unknown_prediction_is_not_valid_coverage(self):
        with self.assertRaises(ValueError):
            evaluate_cases([Case("p1", True, True, None)])

    def test_duplicate_case_id_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_cases([
                Case("p1", True, True, True),
                Case("p1", True, True, True),
            ])

    def test_zero_predictions_not_perfect_precision(self):
        c = evaluate_cases([
            Case("n1", False, True, False),
            Case("n2", False, True, False),
        ])
        self.assertIsNone(precision(c))
        self.assertIsNone(recall(c))
        self.assertIsNone(f1(c))

    def test_all_positive_misses_have_zero_recall(self):
        c = evaluate_cases([
            Case("p1", True, True, False),
            Case("p2", True, True, False),
        ])
        self.assertEqual(recall(c), 0.0)

    def test_all_positive_found_has_recall_one(self):
        c = evaluate_cases([
            Case("p1", True, True, True),
            Case("p2", True, True, True),
        ])
        self.assertEqual(recall(c), 1.0)

    def test_fp_is_not_duplicated_tp(self):
        c = evaluate_cases([
            Case("p1", True, True, True),
            Case("n1", False, True, True),
        ])
        self.assertEqual((c.tp, c.fp), (1, 1))

    def test_empty_dataset_has_no_rates(self):
        c = evaluate_cases([])
        self.assertEqual(c.uncovered, 0)
        self.assertIsNone(precision(c))
        self.assertIsNone(recall(c))

    def test_uncovered_safe_case_does_not_add_tn(self):
        c = evaluate_cases([
            Case("n1", False, False, None)
        ])
        self.assertEqual((c.tn, c.uncovered), (0, 1))


if __name__ == "__main__":
    unittest.main()
```

Nếu người học tự lưu file với Python phù hợp (ví dụ 3.10+), có thể chạy trong **lab riêng**:

```bash
python -m unittest -v training_tool_evaluation
```

**Không chạy Python trong bước biên soạn này**. Mô hình chỉ tính metrics trên input đã khai báo; nó **không xác nhận ground truth**, không biết report scanner đúng version hay không và không thực hiện dedup raw alerts. Một hệ thống thật phải xác minh scan integrity và mapping case IDs **trước** khi gọi `evaluate_cases`.

### 25.2. Bài toán mở rộng

Tạo tập 20 cases có:
- 12 vulnerable và 8 safe.
- 9 TP, 3 FN, 2 FP, 6 TN.
- Thêm 2 cases bị uncovered.

Kết quả:
- Confusion counts của **20 cases đã covered** không đổi.
- `uncovered = 2`.
- Coverage rate = 20/22 ≈ **90,9%**.
- Precision/recall trên covered vẫn như đã tính.
- Không được tuyên bố đã đánh giá đủ 22 cases.

Khi so hai công cụ, **mỗi công cụ phải báo coverage gap của mình**. Tool B báo 100% recall trên 3 positive cases đã covered nhưng bỏ 9 positive cases khác không thể được coi là vượt tool A phát hiện 9/12 trên toàn bộ coverage.

## 26. Lab Python offline: scoring sau khi qua mandatory gates

Mục tiêu của lab thứ hai là chứng minh **điểm tổng không thể bù một failure bắt buộc**.

```python
# training_tool_decision.py
from dataclasses import dataclass
import unittest


WEIGHTS = {
    "coverage": 0.35,
    "actionability": 0.20,
    "operations": 0.15,
    "safety": 0.15,
    "cost": 0.15,
}


@dataclass(frozen=True)
class Candidate:
    name: str
    mandatory_pass: bool
    scan_complete: bool
    scores: dict[str, float]


def weighted_score(
    candidate: Candidate,
    weights: dict[str, float] = WEIGHTS,
) -> float:
    if not candidate.mandatory_pass:
        raise ValueError("mandatory gate failed")
    if not candidate.scan_complete:
        raise ValueError("incomplete analysis")

    if set(candidate.scores) != set(weights):
        raise ValueError("missing or extra criterion")
    if not all(0 <= score <= 5 for score in candidate.scores.values()):
        raise ValueError("score outside 0..5")
    if not all(weight >= 0 for weight in weights.values()):
        raise ValueError("negative weight")
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("weights do not sum to 1")

    return sum(
        weights[key] * candidate.scores[key]
        for key in weights
    )


def candidate_a() -> Candidate:
    return Candidate(
        name="Workflow A",
        mandatory_pass=True,
        scan_complete=True,
        scores={
            "coverage": 3,
            "actionability": 4,
            "operations": 5,
            "safety": 5,
            "cost": 5,
        },
    )


def candidate_b() -> Candidate:
    return Candidate(
        name="Workflow B",
        mandatory_pass=True,
        scan_complete=True,
        scores={
            "coverage": 5,
            "actionability": 4,
            "operations": 3,
            "safety": 5,
            "cost": 3,
        },
    )


class ToolDecisionTests(unittest.TestCase):
    def test_original_weights_prefer_b(self):
        self.assertAlmostEqual(weighted_score(candidate_a()), 4.10)
        self.assertAlmostEqual(weighted_score(candidate_b()), 4.20)

    def test_sensitivity_reverses_winner(self):
        changed = dict(WEIGHTS)
        changed["coverage"] = 0.25
        changed["cost"] = 0.25
        self.assertAlmostEqual(
            weighted_score(candidate_a(), changed), 4.30
        )
        self.assertAlmostEqual(
            weighted_score(candidate_b(), changed), 4.00
        )

    def test_mandatory_fail_cannot_be_offset(self):
        bad = Candidate(
            "Unsafe", False, True,
            {key: 5 for key in WEIGHTS},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_incomplete_scan_cannot_pass(self):
        bad = Candidate(
            "Partial", True, False,
            {key: 5 for key in WEIGHTS},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_invalid_weight_sum_rejected(self):
        bad_weights = dict(WEIGHTS)
        bad_weights["coverage"] = 0.45
        with self.assertRaises(ValueError):
            weighted_score(candidate_a(), bad_weights)

    def test_missing_criterion_rejected(self):
        bad = Candidate(
            "Missing", True, True,
            {"coverage": 5},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_out_of_range_score_rejected(self):
        scores = dict(candidate_a().scores)
        scores["coverage"] = 6
        bad = Candidate("Invalid", True, True, scores)
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_negative_weight_rejected(self):
        altered = dict(WEIGHTS)
        altered["coverage"] = -0.1
        altered["cost"] = 0.6
        with self.assertRaises(ValueError):
            weighted_score(candidate_a(), altered)


if __name__ == "__main__":
    unittest.main()
```

Trong lab riêng, người học có thể tự chạy:

```bash
python -m unittest -v training_tool_decision
```

**Chưa chạy code/test trong bước viết bài.** Đây là chính sách minh họa, không tự đánh giá scanner. Các điểm `coverage=5` và `mandatory_pass=True` phải được sinh từ **dữ liệu đã review và nguồn trusted**, không do tool được đánh giá tự khai. Nếu ban đầu chọn weight chỉ để B thắng, phép tính không trở thành quyết định khách quan.

## 27. Ma trận audit tính toàn vẹn của từng lượt scan

Một benchmark có thể bị sai vì scanner **không hoạt động như giả định**. Nên có checklist per run:

| Thuộc tính | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Source/target identity | Commit SHA | Commit + DB creation | Image digest + config |
| Rule policy | Rule IDs/digest | Query suite/packs | Passive/active scan plan |
| Input scope | Files/languages | Modules extracted | URLs, methods, roles |
| Completion | Parser/config errors | Build/query errors | Spider/passive/active stages |
| Authorization | N/A | N/A | Test principal/session state |
| Output | JSON/SARIF | SARIF | JSON/XML/HTML as configured |
| Coverage controls | Known-positive fixture | Query-positive fixture | Auth healthcheck/route canary |
| Exceptions | Ignore/suppressions | Query filters/suppression | URL/rule exclusions |
| Reviewer mapping | Case/root cause | Case/root cause | Case/HTTP operation |

### 27.1. Quyết định khi integrity fail

- `NO_COVERAGE`: không tính zero-alert run là clean.
- `AUTH_COVERAGE_GAP`: không công bố đã quét authenticated APIs.
- `BUILD_EXTRACTION_FAILED`: báo missing CodeQL data.
- `INVALID_REPORT`: sửa adapter, không parse lỗi thành `[]`.
- `TIMED_OUT`: giữ findings đã thấy, phần còn lại `INCOMPLETE`.
- `ARTIFACT_MISMATCH`: không dùng kết quả staging image cũ.
- `RULE_POLICY_DRIFT`: chạy lại với rule set đúng hoặc đánh giá policy change.

Những failures là một phần **độ tin cậy vận hành** và phải ảnh hưởng quyết định lựa chọn công cụ.

## 28. Mẫu run manifest để tái hiện và kiểm toán

```yaml
# Mô tả nội bộ, KHÔNG phải schema thật của Semgrep/CodeQL/ZAP.
tool_evaluation_run:
  run_id: "eval-2026-example-001"
  project: "synthetic-orders-api"
  decision_owner: "appsec-and-service-owner"
  dataset_revision: "reviewed-fixtures-v1"
  source_revision: "record-commit"
  target_image_digest: "record-if-dast"
  environment: "isolated-staging"
  config_revision: "record-trusted-config"
  candidate:
    technique: "SAST-or-DAST"
    tool_name: "record-tool"
    tool_version: "record-version"
    license_mode: "record-mode"
    rule_or_query_pack: "record-pack-digest"

  preflight:
    approved_scope: false
    credentials_valid: false
    test_data_seeded: false
    side_effects_mocked: false

  actual_execution:
    started: false
    completed: false
    scanner_errors: ["NOT_RUN"]
    loaded_rules: null
    source_modules_reached: []
    api_operations_reached: []
    authenticated_principals: []
    resource_usage: "NOT_MEASURED"
    duration_seconds: null

  findings:
    raw_alerts: null
    confirmed_unique_tp: null
    false_positives: null
    duplicate_alerts: null
    unassessed: null
    false_negatives_in_ground_truth: null

  scoring:
    mandatory_requirements_met: false
    weighted_score: null
    status: "NOT_EVALUATED"

  evidence:
    redacted_raw_report: "NOT_AVAILABLE"
    parser_version: "NOT_RECORDED"
    reviewer: "NOT_ASSIGNED"
    disagreements: []
    limitations: ["no scanner was run in this training example"]
```

Mẫu **cố ý để false/null/NOT_RUN**, không ngụ ý đã thực thi công cụ. Trong pilot thật cần:
- Hash/config digest lấy từ nguồn phù hợp.
- Giữ report/exit/coverage/errors.
- Không lưu secrets/PII trong artifacts.
- Tái hiện seed/role/target identity.
- Chỉ tính score khi mandatory checks được xác minh.

## 29. Tình huống đánh giá A — Tool báo nhiều SQL injection nhưng toàn duplicate

Một Semgrep config báo 82 alerts ở các caller của cùng query builder. CodeQL báo 7 codeflows; reviewer xác nhận **chỉ có 3 root causes** trong những paths được kiểm.

**Cách đo đúng:**
- Raw alerts: 82 và 7.
- Unique confirmed root causes: mapping theo oracle và case IDs.
- Affected entrypoints: đếm riêng; có thể nhiều hơn 3.
- Reviewer time: cần đo.
- False positives: xác minh; không suy từ phép trừ `82 − 3` vì có thể là nhiều raw TP paths.
- Missing vulnerable cases: so với ground truth.

**Quyết định:** Không chọn Semgrep hay CodeQL từ 82/7; so **unique confirmed coverage + evidence quality + triage/CI cost**.

## 30. Tình huống B — CodeQL tìm dataflow khó, nhưng build không ổn định

CodeQL nhận được một SQLi qua nhiều helper functions mà rule Semgrep hiện tại bỏ sót. Tuy nhiên 3 trong 10 lượt database creation của pilot thất bại vì build/extraction thiếu module.

**Phân tích:** Có **incremental TP value**, đồng thời **operational reliability gap**. Đừng xóa findings đã thấy, nhưng không kết luận các lượt DB partial là “0 vulnerabilities”.

**Lựa chọn có thể hợp lý:** sửa build/extraction; dùng CodeQL full scan trên release/nightly trước; nếu ổn định mới dùng như required PR gate. Đo lại sau khi sửa, không mặc nhiên loại bỏ công cụ.

## 31. Tình huống C — ZAP báo 0 vì không đăng nhập được

ZAP chỉ thấy `302 /login` ở `/api/orders/**`. Scanner kết thúc và report không có alert.

**Ground truth coverage:** API private chưa được kiểm với principal phù hợp. Scan có thể **hoàn tất những gì nó đã làm** nhưng không hoàn tất **required target scope**.

**Quyết định:** `AUTH_COVERAGE_GAP`, sửa test accounts/session/CSRF và đo lại; không cho “0 alerts” thành 100% precision hoặc zero risk.

## 32. Tình huống D — Semgrep tạo 20 FP nhưng có đường giảm noise

Một rule SQL matcher quá rộng flag những log string không vào DB. Người viết rule đã tạo 10 positive fixtures và 10 negative fixtures; sau tuning, FP giảm đáng kể mà toàn bộ positive controls vẫn match. Held-out set cũng giữ detection.

**Điểm cần xem:** Tuning effort, maintenance cost, false-negative risk, rule version, review và policy change approval.

**Quyết định:** Có thể chấm **tuned production-ready configuration** cao hơn out-of-box; không chấm lại dữ liệu cũ rồi công bố như benchmark mặc định.

## 33. Tình huống E — Một “false positive” thực ra là môi trường sai

ZAP thấy HTTP header yếu ở staging, nhóm nói “production đã có reverse proxy bù nên không liên quan”.

Cần hỏi:
- Finding về **staging** hay **production**?
- Staging có đúng image/proxy config và risk scope không?
- Control bù production có bằng chứng runtime?
- Vulnerability vẫn có ở staging và có ảnh hưởng tới test users/data không?
- Có nhất quán giữa môi trường không?

**Kết luận:** Có thể là **not applicable theo deployment** hoặc **mitigated ở production**, nhưng không tự gọi rule sai. Lưu context và không thay raw alert.

## 34. Tình huống F — Ít cảnh báo hơn vì chỉ quét diff

Một SAST config mới dùng changed-only, giảm 70% findings. Nhóm cho rằng nó tốt hơn vì “chỉ báo lỗi mới”.

**Giải thích:** Changed-only scan hữu ích cho PR feedback nhưng **phạm vi** khác full scan. Nên báo **new/changed coverage** và **full repository backlog** riêng. Không so recall toàn repo với result chỉ diff.

## 35. Tình huống G — Đánh giá tổng thể cần kết hợp SAST và DAST

Service có:
- Một BOLA cần kiểm hai principal.
- Một unsafe SQL builder trong source.
- Một session cookie `HttpOnly` sai do proxy runtime.
- Một thư viện cũ có CVE cần SCA.
- Một route mới chỉ mở ở feature flag production.

Phân công các kỹ thuật:

| Vấn đề | Phương án kiểm trọng tâm | Vai trò công cụ khác |
| --- | --- | --- |
| Unsafe SQL builder | Semgrep/CodeQL theo rules/dataflow | DAST targeted nếu reachable, được phép |
| BOLA | API test A/B ownership + source review | SAST heuristic và ZAP traffic hỗ trợ |
| Runtime cookie | ZAP passive/HTTP/browser | Source config review |
| Library CVE | SCA/SBOM + runtime applicability | SAST/DAST không thay inventory |
| Production-only flag | Deployment/config/source analysis | Staging DAST không thể tuyên bố đã kiểm |
| Rủi ro workflow logic | Integration/manual state tests | Tool outputs là tín hiệu phụ |

**Bài học:** Một kết luận “chọn hai SAST và không cần DAST” hoặc “ZAP đã bao phủ mọi lỗi API” đều không có cơ sở nếu bỏ risk classes trọng yếu.

## 36. Hai mươi tình huống ngắn để luyện quyết định

| Mã | Dữ kiện | Phân loại và việc cần làm |
| --- | --- | --- |
| T1 | Semgrep 0 files do ignore config | `NO_COVERAGE`; sửa source inventory |
| T2 | CodeQL database thiếu authentication module | `PARTIAL_COVERAGE`; sửa extraction |
| T3 | ZAP spider chỉ thấy homepage | Scope gap; thêm route/API import/identity đúng |
| T4 | 100 raw alerts là một root cause | Dedup TP, vẫn giữ raw triage load |
| T5 | Một scanner phát hiện thêm SSRF critical case | Kiểm TP/impact; trọng số risk coverage |
| T6 | Rule FP đã review, tool còn bảo vệ TP | Cải tiến rule hoặc exception hẹp |
| T7 | Reviewer chưa thống nhất kết luận | `INCONCLUSIVE`; independent adjudication |
| T8 | Tool chỉ báo lỗi trên test-only code | Source finding thật nhưng runtime applicability cần phân biệt |
| T9 | Scanner timeout nhưng đã có findings | Giữ findings và trạng thái incomplete |
| T10 | Parser SARIF lỗi rồi xuất `[]` | `INVALID_REPORT`, không security pass |
| T11 | ZAP có HTTP 403 vì thiếu CSRF | Chưa kiểm authorization; sửa harness |
| T12 | ZAP có 403 với A→B2, A→A1 cũng 403 | Có thể deny-all regression, không đủ oracle |
| T13 | CodeQL query pack thay sau benchmark | Version drift; so lại và rerun |
| T14 | Semgrep rule bị hạ severity để CI xanh | Policy governance violation, không remediation |
| T15 | Kết quả staging image cũ được dùng cho PR mới | Artifact mismatch |
| T16 | SAST full scan 30 phút | Xem nightly/release role thay vì loại mặc định |
| T17 | Hai tools có overlap rất lớn | Xem incremental TP và chi phí |
| T18 | Tool đòi quyền upload source ngoài policy | Fail mandatory privacy gate |
| T19 | DAST có risk mất dữ liệu nếu active | Không active; sandbox hoặc integration tests |
| T20 | Weighted scores cách nhau 0,05 | Sensitivity; cần thêm evidence |

### 36.1. Câu hỏi hướng dẫn review tình huống

Với mỗi mã T1–T20, hãy trả lời:
1. Công cụ thực **đã kiểm gì**?
2. Đây là **detection issue**, **coverage issue**, **governance issue** hay **operational issue**?
3. Có thể tính TP/FP/FN ngay chưa?
4. Cần bằng chứng nào để kết luận?
5. Có được dùng kết quả cho **release quality gate** không?
6. Có biện pháp thay thế ít rủi ro hơn không?

Câu trả lời cần phân biệt **scanner finding** với **finding đã xác minh** và **decision của đội**.

## 37. Thực hành: lựa chọn workflow cho ứng dụng bán hàng

Giả sử tổ chức có:
- Java/Spring Boot API và PostgreSQL.
- Frontend SPA dùng REST.
- Module auth, orders, exports và billing.
- Dữ liệu khách hàng nhạy cảm.
- PR workflow không được kéo dài quá ngân sách nội bộ.
- Nightly/full release workflow có ngân sách rộng hơn.
- Staging test được cấp phép, email/queue/payment là giả lập.
- Một số routes chỉ mở cho support/admin.

### 37.1. Danh sách risk scenarios

| Case | Mục tiêu | Ground truth | Oracle |
| --- | --- | --- | --- |
| S1 | Unsafe SQL data concatenation | Vulnerable | Source→sink review |
| S2 | Parameterized SQL | Safe cho path này | Bound parameter |
| S3 | DOM XSS sink | Vulnerable | Context/browser test trong lab |
| S4 | Safe DOM text rendering | Safe cho path này | `textContent` và behavior |
| S5 | Missing object owner check | Vulnerable | Buyer A/B object access |
| S6 | Correct object owner check | Safe cho path này | Positive/negative role tests |
| S7 | Missing cookie flag | Vulnerable | Runtime `Set-Cookie` |
| S8 | Secure session cookie | Safe cho path này | Browser/header oracle |
| S9 | Dependency affected by CVE | Vulnerable if applicable | SBOM/image + advisory |
| S10 | Export job violates tenant isolation | Vulnerable | Fake queue + data fixture |
| S11 | CORS config looks broad but origin allowlist enforced | Negative | Actual runtime headers |
| S12 | Source path behind disabled feature flag | Applicability dependent | Config/deployment evidence |

**Không dùng số lượng case này để tuyên bố tất cả CWE được bao phủ.** Đây là bộ để luyện **chọn phép kiểm** trước.

### 37.2. Phân công và giả thuyết

Yêu cầu người học:
- Giao mỗi case cho kỹ thuật chính và kỹ thuật bổ trợ.
- Nêu những cases cần API/manual oracle.
- Thiết kế positive/negative controls.
- Nêu scope/role/tenant/feature flags cần seed.
- Định nghĩa metric và danh sách required reports.
- Xác định test nào không nên cho ZAP active scan.
- Dự tính reviewer budget trước benchmark.

### 37.3. Nhóm lựa chọn giả định

- **W-A:** Semgrep trên PR + targeted API authorization integration tests.
- **W-B:** Semgrep PR + CodeQL nightly/release + API tests.
- **W-C:** W-B + ZAP passive/targeted checks trên isolated staging.

Để đánh giá W-C, cần đo **runtime coverage bổ sung và chi phí/safety**. Không tự cộng “CodeQL=30 alerts + ZAP=12 alerts” để cho W-C thêm 42 điểm.

## 38. Quy trình giải một bài chọn công cụ

```mermaid
flowchart TD
    A["Đặt mục tiêu và risk classes"] --> B["Chốt mandatory constraints"]
    B --> C["Xây ground truth + held-out"]
    C --> D["Định nghĩa matching cases + metrics"]
    D --> E["Chạy tool với version/config ghi rõ"]
    E --> F{"Coverage và scan integrity hợp lệ?"}
    F -- "Không" --> G["INCOMPLETE; sửa harness, không tính 0"]
    G --> E
    F -- "Có" --> H["Independent TP/FP/FN review"]
    H --> I["Triage, runtime, TCO, privacy measurements"]
    I --> J["Weighted matrix + sensitivity"]
    J --> K{"Must-have đạt và evidence đủ?"}
    K -- "Chưa" --> L["Thêm test hoặc phương án bổ trợ"]
    K -- "Đạt" --> M["Quyết định + rollout plan"]
    M --> N["Monitor FP/FN/coverage drift và reevaluate"]
```

### 38.1. Đầu ra nên là decision record, không chỉ bảng xếp hạng

Một decision record cần:
- Bối cảnh/hệ thống và risk appetite.
- Phương án được xét và bị loại theo must-have.
- Versions và điều kiện thử.
- Ground-truth dataset revision, người review.
- Detection TP/FP/FN có support và giới hạn.
- Source/runtime coverage, scan integrity.
- Incremental unique confirmed issues.
- Triage hours, CI duration và cost assumptions.
- Privacy/safety/license evaluation.
- Trọng số, score và sensitivity analysis.
- **Lựa chọn đề xuất có điều kiện**, owner và migration plan.
- Các lỗ hổng kỹ thuật chưa được coverage.
- Ngày và tín hiệu đánh giá lại.

### 38.2. Những kết luận không nên viết

- “Semgrep tốt hơn vì có nhiều alerts hơn.”
- “ZAP tốt nhất vì report không có lỗi.”
- “CodeQL luôn tìm được mọi dataflow issue.”
- “Chỉ cần SAST nên không cần authorization tests.”
- “Một tool không có findings là chứng minh không có lỗ hổng.”
- “Tool A đứng đầu bảng nên mọi dự án đều phải dùng A.”
- “Một FP làm rule vô dụng; disable toàn bộ.”
- “Quét thành công trong lab chứng minh production an toàn.”

Những câu trên bỏ qua **ground truth, phạm vi hoặc điều kiện áp dụng**.

## 39. Gợi ý giải bài thực hành: không để kỹ thuật vượt khỏi nhiệm vụ

Một phương án phân công cho bộ S1–S12 ở mục 37:

| Case | Kỹ thuật trọng tâm | Bằng chứng bổ sung |
| --- | --- | --- |
| S1 — unsafe SQL | Semgrep/CodeQL theo rule/dataflow | Source sink review, parameterization test |
| S2 — parameterized query | Unit/static review | Xem identifier/sort input riêng nếu có |
| S3 — DOM XSS | SAST frontend + browser test an toàn | Context, sink, encoding/DOM behavior |
| S4 — safe DOM text | Source + browser control | Không tự gán TP khi tool không báo |
| S5 — BOLA | **API authorization oracle A/B** | CodeQL/Semgrep heuristics chỉ hỗ trợ |
| S6 — owner guard | Integration API tests | Buyer own/other controls, no side effects |
| S7 — missing cookie flag | **ZAP passive/runtime header check** | Proxy config review |
| S8 — secure cookie | Browser/runtime control | Login/SSO vẫn hoạt động |
| S9 — vulnerable dependency | **SCA/SBOM + applicability** | Build/runtime image, vendor advisory |
| S10 — tenant export leak | Integration + fake queue | DB/worker state và bounded tests |
| S11 — CORS | Browser/runtime policy test | Header và origin allowlist |
| S12 — disabled feature path | Config/deployment analysis | Không cho staging DAST claim đã kiểm production flag |

**Vì sao không chỉ dùng ZAP cho S5?** Một scanner HTTP tự động thường không có sẵn ánh xạ object owner; nếu muốn xác minh BOLA, phải xây test A/B riêng hoặc test script có oracle business được cấp phép. Ghi nguồn detection chính xác.

**Vì sao S9 cần SCA?** Code inspection có thể gợi ý usage, nhưng cần inventory component/versions trong artifact và điều kiện áp dụng advisory. Không thay thế bằng số alert SAST/DAST.

**Vì sao S12 chưa thể gán FN cho ZAP staging?** Feature chỉ bật ở môi trường khác; ZAP staging chưa có cơ hội kiểm, nên đó là applicability/coverage limitation. Có thể dùng source/config review và thỏa thuận một môi trường test tương ứng nếu an toàn.

### 39.1. Một cách tổ chức kết quả không phóng đại

Mỗi case có thể nhận:
- `truth_state` và evidence.
- `technique_expected`.
- `scanner_run_state`.
- `coverage_state`.
- `prediction` hoặc `not_tested`.
- `verification_result`.
- `root_cause_id` và affected entrypoints.
- `safety_notes` và `reviewer`.

Khi có FP, **giữ report raw**, ghi reason và test case để rule owner cải tiến. Khi có FN, ghi **không phát hiện trong cấu hình đang thử**; không tuyên bố engine không thể phát hiện trong mọi cấu hình.

## 40. Mẫu bản ghi quyết định và lập luận

```yaml
# Mẫu nội bộ để điền sau thử nghiệm thật; không đại diện kết quả thật.
tool_selection_decision:
  title: "SAST/DAST for Java Spring orders API"
  decision_id: "TRAINING-DECISION-001"
  status: "DRAFT_NOT_EVALUATED"
  owners:
    service: "orders-team"
    security: "appsec-team"
    platform: "ci-team"
  purpose:
    - "prevent code-level injection and authorization regressions"
    - "verify runtime headers/session/API behavior in staging"
  candidates:
    - "Semgrep PR plus API tests"
    - "Semgrep PR plus CodeQL full plus API tests"
    - "Semgrep PR plus CodeQL full plus ZAP staging plus API tests"

  evaluation:
    charter_revision: "record-approved-revision"
    dataset_revision: "record-reviewed-cases"
    source_commit: "record-actual-commit"
    staging_image_digest: "record-if-used"
    scanner_versions: "record-each-version"
    tool_config_digests: "record-trusted-config-versions"
    scope: "record-source-modules-and-api-operations"
    sample_size: null
    unresolved_cases: null
    cross_reviewer_agreement: "NOT_MEASURED"

  mandatory:
    authorized_scan_scope: "NOT_VERIFIED"
    data_protection: "NOT_VERIFIED"
    critical_risk_coverage: "NOT_VERIFIED"
    scanner_integrity: "NOT_VERIFIED"
    reproducibility: "NOT_VERIFIED"

  measurements:
    confirmed_tp: null
    confirmed_fp: null
    fn: null
    tn_in_negative_fixtures: null
    uncovered: null
    unique_root_causes: null
    duplicated_alerts: null
    median_ci_time_seconds: null
    ci_failure_rate: null
    reviewer_hours: null
    total_cost_estimate: "NOT_MEASURED"

  scoring:
    weights_revision: "record-approved-before-testing"
    normalized_scores: "NOT_EVALUATED"
    sensitivity_analysis: "NOT_EVALUATED"

  decision:
    chosen_workflow: "NOT_DECIDED"
    justification: "AWAIT_EVIDENCE"
    known_gaps: []
    risk_acceptance: "NONE_ASSUMED"
    rollout_stage: "PILOT_ONLY"
    reevaluate_when:
      - "major language or framework upgrade"
      - "new critical risk class"
      - "rule/query-pack version change"
      - "material false positive/negative trend"
      - "significant CI time or licensing change"
```

Những trường `null`/`NOT_VERIFIED` là chủ ý: bản mẫu **chưa có kết quả**. Người đánh giá không điền mặc định `true` hoặc score cao khi chưa có evidence.

### 40.1. Một đoạn kết luận tốt

> “Trong tập 25 cases đã review, workflow B tăng thêm ba unique confirmed source paths so với workflow A, nhưng cần tăng thời gian CI và triage. ZAP bổ sung hai runtime config cases ở staging, trong khi BOLA vẫn cần regression A/B độc lập. Chúng tôi đề xuất B cho nightly và ZAP cho release staging; PR giữ bộ kiểm nhanh, với các hạn chế/ngoại lệ được ghi ở decision record.”

Đây là **mẫu diễn đạt**, không phải kết quả đo thật. Các con số phải được thay bằng dữ liệu thực khi áp dụng.

### 40.2. Một đoạn kết luận cần tránh

> “Công cụ A tốt nhất vì báo 150 lỗ hổng và công cụ B chỉ báo 30.”

Câu này không nói điều gì về true positives, duplicate, false negatives, coverage, safety, cost hay risk.

## 41. Triển khai sau khi chọn: quyết định chưa kết thúc ở mua license

Dù đã chọn workflow, cần **rollout từng bước** để không làm tăng noise và tạo gate giả:

1. Thống nhất rule/query sets và owner chịu trách nhiệm.
2. Chạy **advisory mode** trên một số repo đại diện.
3. Kiểm scanner execution integrity và coverage telemetry.
4. Tạo baseline **được review**, không tự biến findings mới thành “existing”.
5. Triaging High-impact findings, sửa/mitigate/accept đúng quy trình.
6. Tạo regression tests cho root causes quan trọng.
7. Định nghĩa severity/priority mapping có version, không ép thang công cụ.
8. Kích hoạt required gate khi false-positive burden và error behavior đã ổn.
9. Tách PR-fast, nightly-full, release-staging theo scope.
10. Xác minh cleanup, secret handling và artifact provenance.
11. Đo vận hành sau rollout và xem lại hiệu quả sau một chu kỳ.
12. Điều chỉnh qua policy change review chứ không disable tool vì CI đỏ.

### 41.1. Những tín hiệu phải đánh giá lại lựa chọn

- Codebase chuyển từ Java sang thêm Go/TypeScript hoặc thay framework.
- CodeQL/Semgrep query/ruleset có phiên bản mới làm coverage thay đổi.
- ZAP API inventory/auth flow thay đổi.
- New feature mở WebSocket/GraphQL hoặc workflow trạng thái phức tạp.
- Chạy DAST tạo side effects chưa dự kiến.
- False negatives được xác nhận ở critical code paths.
- High-impact findings vẫn lọt qua release gate.
- FP/duplicates tăng mạnh làm developer bỏ qua alerts.
- Scanner fail/timeout thường xuyên.
- CI cost hoặc license terms thay đổi.
- Đội không còn đủ người duy trì custom rules/queries.
- Product exposure hoặc data sensitivity tăng.

**Không tái chấm theo mỗi lần report biến động ngẫu nhiên**, nhưng không cố giữ lựa chọn cũ khi ngữ cảnh đã thay đổi đáng kể.

## 42. Câu hỏi tự kiểm cuối bài

1. Vì sao Semgrep báo 100 alerts và CodeQL 20 alerts không đủ kết luận công cụ nào phát hiện tốt hơn?
2. Khi nào một finding là TP? Khi nào là FP nhưng không phải `NOT_APPLICABLE`?
3. Vì sao FN không thể được đếm chỉ bằng những alerts scanner đã báo?
4. Điều gì xảy ra nếu một tool chạy 0 rules hoặc CodeQL DB thiếu module?
5. Vì sao precision có thể không xác định dù CI báo 0 findings?
6. Làm thế nào để kiểm một điểm yếu BOLA nếu scanner không biết ownership?
7. “Raw alert” và “unique root cause” khác nhau ở đâu?
8. Cách đo incremental verified coverage của Semgrep và CodeQL?
9. Vì sao ZAP passive-only không chứng minh đã kiểm toàn bộ API security?
10. Tại sao cần held-out cases và independent reviewer?
11. Khi nào một negative case thật sự được tính TN?
12. Nên xử lý như thế nào khi reviewer chưa phân xử được FP/TP?
13. Có nên chấm ZAP thua SAST vì không thấy hardcoded secret không?
14. Vì sao phải tính CodeQL build/extraction vào end-to-end CI cost?
15. Một weighted score 4,2 có cho phép bỏ qua mandatory safety gate không?
16. Nếu thay trọng số làm đảo winner, quyết định nên ghi gì?
17. Vì sao phải đo cả scan integrity, scope, errors, tool versions?
18. Khi nào tool phù hợp nightly nhưng chưa phù hợp PR?
19. Những gì phải bảo vệ khi xử lý HAR, cookies và CodeQL/Semgrep reports?
20. Điều gì nên kích hoạt đánh giá lại lựa chọn sau rollout?

### Đáp án định hướng

1. Vì số alert chưa xét duplicates, FP/FN và phạm vi.
2. TP đúng weakness theo oracle; FP mô tả sai, NA không áp dụng cho asset/artifact cụ thể.
3. FN là weakness thật trong ground truth mà tool bỏ sót, không có trong alerts.
4. Phải `INCOMPLETE/NO_COVERAGE`; không kết luận clean.
5. Không có positive predictions thì mẫu số TP+FP bằng 0.
6. Dùng test principal A/B, object ownership oracle, response và side-effects.
7. Một root cause có thể có nhiều alert locations.
8. Union/overlap cases đã xác minh, không cộng raw alerts.
9. Nó không kiểm mọi rule, route/role/state và business logic.
10. Tránh overfitting và bias từ tool name/severity.
11. Một case safe có oracle và đã được kiểm hợp lệ, không gắn finding sai.
12. Giữ `INCONCLUSIVE` và phân xử độc lập, không làm đẹp metric.
13. Không; khác kỹ thuật và nhiệm vụ.
14. Vì đó là chi phí pipeline thật.
15. Không; mandatory gate fail phải được giải quyết trước.
16. Ghi sensitivity, uncertainty và lý do trọng số được ưu tiên.
17. Để phân biệt không phát hiện với không chạy.
18. Khi quét sâu nhưng latency/CI stability chưa đáp ứng PR.
19. Secrets, PII, source snippets, access control, retention và provenance.
20. Risk class, codebase, tool config, FP/FN, cost hoặc exposure thay đổi.

## 43. Checklist lựa chọn công cụ dựa trên bằng chứng

### A. Trước khi chạy thử

- [ ] Đã định nghĩa rõ quyết định và người chịu trách nhiệm.
- [ ] Risk scenarios được ưu tiên theo dịch vụ và dữ liệu.
- [ ] Đã phân biệt SAST/DAST/SCA/manual roles.
- [ ] Có source commit, target image và config revisions.
- [ ] Có golden dataset dương/âm, review độc lập và case IDs.
- [ ] Có held-out cases, không dùng toàn bộ fixtures để tune rule.
- [ ] Có matching/dedup policy theo case/root cause.
- [ ] Có mandatory safety/privacy/governance gates.
- [ ] Có metric, weight và rubric đã phê duyệt trước.
- [ ] Có môi trường được phép, test accounts và dữ liệu giả.
- [ ] Có scan request/time budget, stop conditions và cleanup.

### B. Trong khi thử

- [ ] Semgrep thực nạp rules và quét files/modules kỳ vọng.
- [ ] CodeQL build/extraction/query packs đúng scope, không partial.
- [ ] ZAP đến đúng handlers với identity/session hợp lệ.
- [ ] Không thử active DAST gây side effect ngoài phạm vi.
- [ ] Scanner errors/timeouts được báo, không biến thành 0 findings.
- [ ] Lưu raw và normalized findings riêng, không mất severity/confidence.
- [ ] Ghi case mapping, duplicates, FP, TP, FN, TN và inconclusive.
- [ ] Reviewer dùng oracle, không tin tool label như bằng chứng.
- [ ] Có phân xử khác biệt và ground-truth revision.
- [ ] Có đo wall time, build/setup, triage và resources.
- [ ] Không chỉ báo lần chạy nhanh/thành công nhất.
- [ ] Không upload tokens, cookies, source nhạy cảm trái policy.

### C. Khi chấm điểm và quyết định

- [ ] Must-have được kiểm trước weighted score.
- [ ] Mọi tỷ lệ có tử/mẫu, sample count và limitations.
- [ ] Không so precision bằng cách trộn raw alerts và root causes.
- [ ] Coverage gaps được báo riêng, không bị xóa khỏi report.
- [ ] Critical misses có review riêng.
- [ ] Đã tính incremental confirmed findings của workflows kết hợp.
- [ ] TCO gồm license, CI, triage, tuning, maintenance và governance.
- [ ] Trọng số không bị thay sau khi nhìn winner.
- [ ] Có sensitivity analysis và evidence uncertainty.
- [ ] Đã xác minh source privacy, credentials, license và scan safety.
- [ ] Decision record có owner, phiên bản, scope, lý do và lựa chọn.
- [ ] Nếu bằng chứng chưa đủ, ghi pilot/thử thêm thay vì tuyên bố thắng.

### D. Sau khi chọn

- [ ] Rollout advisory→required theo chất lượng thực tế.
- [ ] Có rule/query owner, baseline và exception có thời hạn.
- [ ] Có regression cases cho những root causes quan trọng.
- [ ] Có report integrity và source/runtime provenance.
- [ ] Có test auth/role/tenant riêng cho business logic khó tự động.
- [ ] Có cleanup khi scan success/fail/cancel/timeout.
- [ ] Theo dõi FP/FN/coverage drift và developer feedback.
- [ ] Có điều kiện đánh giá lại khi stack, exposure hoặc tool thay đổi.
- [ ] Không che vấn đề bằng tắt rule hay giảm severity để CI xanh.

### Tổng kết

- **Số lượng alert không phải thước đo mức độ bảo vệ.** Nó có thể phản ánh noise, duplicates, cách cấu hình hoặc mức coverage.
- **Ground truth có thể kiểm lại** và **đơn vị case/root cause rõ ràng** là nền tảng để tính TP/FP/FN/TN, precision, recall và F1.
- **Semgrep, CodeQL, ZAP bổ sung nhau** trên mã nguồn, dataflow và runtime; business authorization cần thêm oracle API/manual phù hợp.
- **Một lần quét không đầy đủ không phải kết quả âm.** Kiểm rule/query loading, build/extraction, session/route reachability và report integrity trước khi chấm.
- **Chọn phương án theo use case**, bắt đầu bằng mandatory gates, sau đó mới cân nhắc scoring, chi phí, sensitivity và độ bất định.
- **Một lựa chọn tốt cần tiếp tục được đo** qua CI/CD, triage, regression tests và những thay đổi của codebase/risk/tool.
