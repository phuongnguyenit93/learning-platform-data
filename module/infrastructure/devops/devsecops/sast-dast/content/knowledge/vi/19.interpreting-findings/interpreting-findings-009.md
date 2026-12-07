# Nhận diện báo cáo rỗng do không có lỗi hay do không quét được

Một pipeline bảo mật kết thúc với thông điệp **“0 findings”** có thể khiến đội phát triển yên tâm. Nhưng con số 0 cũng xuất hiện khi công cụ không tìm thấy file, không nạp được rule, database CodeQL được tạo từ sai source, scanner ZAP chỉ nhìn thấy trang đăng nhập, phiên xác thực hết hạn, hoặc tiến trình scan bị ngắt rồi hệ thống vẫn tạo một tệp JSON trống.

Hai trường hợp đó **không tương đương**:

- **Không phát hiện cảnh báo trong phạm vi đã kiểm thành công** là một kết quả quan sát có giá trị, nhưng không chứng minh phần mềm không có lỗ hổng.
- **Không thực hiện được phép kiểm dự kiến** là vấn đề chất lượng phân tích (**analysis incomplete**), không được biến thành tín hiệu an toàn.

Bài **“Nhận diện báo cáo rỗng do không có lỗi hay do không quét được”** thuộc chương **Đọc kết quả** của module **DEVSECOPS_SAST_DAST**. Module giúp phân biệt **SAST** (phân tích mã nguồn) với **DAST** (kiểm thử ứng dụng đang chạy), sử dụng kết quả để xác minh điểm yếu, xử lý cảnh báo sai và đưa Semgrep, CodeQL, OWASP ZAP vào CI/CD. Trong bài này, ta học cách **đọc kết quả cùng bằng chứng về độ bao phủ và sức khỏe của phép quét**, không chỉ xem số lượng alerts.

> **Nguyên tắc trọng tâm:** Báo cáo `0 findings` chỉ có ý nghĩa khi bạn chứng minh được **đúng đối tượng đã được kiểm, đúng các phép kiểm đã chạy và dữ liệu kết quả được xuất đầy đủ**. Nếu thiếu bằng chứng đó, hãy ghi **chưa đủ dữ liệu để kết luận**, không ghi “PASS bảo mật”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt rõ **zero findings**, **no scan**, **partial scan**, **scanner failure**, **filtered results** và **confirmed clean within tested scope**.
2. Xây bộ bằng chứng từ **mục tiêu dự kiến, rule thực chạy, source/route đạt được, authentication, thời gian thực thi và đầu ra báo cáo**.
3. Phát hiện báo cáo rỗng do Semgrep không nhận diện file, rule không nạp, tệp bị ignore hoặc rule không áp dụng.
4. Phát hiện CodeQL tạo database thiếu mã, build/extraction lỗi hoặc query suite không chứa loại kiểm tra mong đợi.
5. Phát hiện ZAP không crawl được, chỉ thấy response `401/403/302`, mất session, scope sai, passive/active không chạy hoặc endpoint API chưa được khám phá.
6. Đọc kết quả JSON/SARIF với **cấu trúc và trạng thái chạy**, không chỉ đếm phần tử `results`.
7. Thiết kế **preflight, execution gates và report gates** cho CI/CD theo nguyên tắc **fail-closed khi phân tích không đầy đủ**.
8. Dùng **positive control/synthetic fixture an toàn**, kiểm phạm vi và log đã làm sạch để xác nhận scanner thực sự hoạt động.
9. Triage false positive, false negative và coverage gap thành kết luận có bằng chứng.
10. Viết báo cáo chỉ rõ **đã kiểm gì, chưa kiểm gì, công cụ nào và kết quả còn giới hạn nào**.

## 1. Vì sao “0 finding” là một kết quả mơ hồ?

Một file JSON có thể chứa:

```json
{
  "results": []
}
```

Nhưng **cấu trúc đó tự nó không cho biết**:
- Công cụ đã khởi chạy chưa?
- Đã nạp bao nhiêu rule/query?
- Có bao nhiêu file hoặc HTTP operation thực sự được kiểm?
- Có lỗi parse/build/authentication không?
- Có rule nào phù hợp với ngôn ngữ/framework của target không?
- Bị timeout giữa chừng hay đã hoàn thành?
- Report có bị filter, suppress hoặc chọn sai file không?
- Đây là report của phiên bản mã/deployment nào?
- Có những phần quan trọng bị loại khỏi phạm vi không?

Vì vậy không được gắn nhãn **“secure”** chỉ dựa trên kích thước hoặc trường `results` rỗng.

### 1.1. Bảng bốn tình huống rất dễ nhầm

| Tình huống | Dấu hiệu bề ngoài | Thực tế | Trạng thái nên ghi |
| --- | --- | --- | --- |
| SAST quét đúng file, rules chạy, không match | `results: []` | Chưa phát hiện theo **rule và source scope đã chạy** | **NO_FINDINGS_IN_SCANNED_SCOPE** |
| Semgrep quét 0 file vì config ignore | `results: []` | Không có source phù hợp được phân tích | **NO_COVERAGE** |
| CodeQL chạy query trên database tạo thiếu module | `runs[].results: []` | Phân tích **một phần source** | **PARTIAL / INCONCLUSIVE** |
| ZAP chỉ crawl login page, không tới API private | `alerts: []` | Chưa kiểm các endpoint private | **AUTH_COVERAGE_GAP** |

Không phải công cụ nào cũng xuất đúng các nhãn trên. Đây là **trạng thái báo cáo nội bộ đề xuất**; cần xây bộ chuyển đổi từ log/artifact thật của từng tool.

### 1.2. Phân biệt “không thấy” và “không có”

**Không thấy lỗi** là một quan sát trong điều kiện cụ thể.

**Không có lỗi** là phát biểu rộng hơn nhiều, đòi bằng chứng gần như không thể đạt với một bộ scanner hữu hạn. Ngay cả khi công cụ chạy đúng, nó chỉ có thể tìm những lỗi nằm trong:
- Bộ quy tắc/query hỗ trợ.
- Ngôn ngữ và framework được phân tích.
- Phần code được trích xuất hoặc ứng dụng được truy cập.
- Dữ liệu và trạng thái có thể quan sát.
- Điều kiện xác thực, quyền, tính năng và môi trường lúc chạy.

Cách diễn đạt đúng: **“Không có finding mới theo bộ rule X, trên 142/142 file dự kiến, ở commit Y; vẫn còn các giới hạn Z.”** Không viết **“Ứng dụng không có lỗ hổng.”**

## 2. Sáu trạng thái cần phân biệt khi đọc kết quả

Một hệ thống CI nên dùng ít nhất các nhóm kết luận sau:

| Trạng thái nội bộ | Điều kiện | Cách xử lý |
| --- | --- | --- |
| **NOT_RUN** | Job chưa khởi chạy hoặc bị skip trước scanner | Không tính pass; xác định tại sao |
| **SCANNER_ERROR** | Tool lỗi cấu hình, rule, build, query hoặc execution | Sửa pipeline và quét lại |
| **NO_COVERAGE** | Tool chạy nhưng không chạm đối tượng cần kiểm | Sửa scope/discovery/source |
| **PARTIAL_COVERAGE** | Có kiểm một phần nhưng thiếu phần bắt buộc | Đánh dấu inconclusive cho phần thiếu |
| **COMPLETED_WITH_FINDINGS** | Chạy đủ điều kiện, có cảnh báo | Triage, xác nhận hoặc loại với bằng chứng |
| **COMPLETED_NO_FINDINGS** | Chạy đủ điều kiện trong scope; không có cảnh báo | Ghi **no findings in tested scope** |

Có thể có trạng thái riêng **COMPLETED_WITH_ACCEPTED_GAPS** khi tổ chức chủ động chấp nhận loại trừ và owner phê duyệt. **Chấp nhận có điều kiện** không biến các phần chưa kiểm thành đã kiểm.

### 2.1. Hai trục độc lập: sức khỏe scan và findings

| Sức khỏe phân tích | 0 findings | Có findings |
| --- | --- | --- |
| **Hoàn thành đầy đủ scope dự kiến** | Kết quả 0 có ý nghĩa trong scope | Triage findings |
| **Thiếu scope/rule/phiên hoặc lỗi** | **Inconclusive** | Vừa phải triage các finding đã thấy, vừa sửa coverage |
| **Không chạy** | Không thể kết luận | Findings có thể từ artifact cũ; cần xác thực provenance |

**Có finding không chứng minh toàn bộ scan thành công.** Một tool chạy lỗi giữa chừng vẫn có thể xuất vài finding của phần đã kiểm; phải báo cáo cả findings **và** mức độ hoàn tất.

## 3. Bảy lớp bằng chứng của một lượt quét đáng tin

Khi một report trống, kiểm theo chuỗi sau:

1. **Identity:** job có chạy cho đúng commit, branch, image, target environment và scan ID không?
2. **Startup:** scanner có thực sự bắt đầu và nạp cấu hình đúng không?
3. **Rule readiness:** bộ rule/query/plugin dự kiến có nạp và bật không?
4. **Target discovery:** file/module/host/route/operation có được tìm thấy không?
5. **Reachability:** công cụ có đọc, build, compile, đăng nhập hoặc gửi request đến **đúng điểm kiểm** không?
6. **Execution completion:** bước kiểm có hoàn tất mà không timeout, crash, skip hoặc silently recover không?
7. **Report integrity:** artifact có đúng run, đúng định dạng, không bị lọc mất, ghi đầy đủ kết quả và cảnh báo lỗi không?

```mermaid
flowchart TD
  A["Đúng scan ID / commit / môi trường?"] --> B{"Scanner khởi chạy?"}
  B -- "Không" --> X["NOT_RUN"]
  B -- "Có" --> C{"Rules/queries/plugins được nạp?"}
  C -- "Không" --> E["SCANNER_ERROR / NO_COVERAGE"]
  C -- "Có" --> D{"Files/operations mục tiêu đạt được?"}
  D -- "Không" --> E
  D -- "Một phần" --> P["PARTIAL_COVERAGE"]
  D -- "Đủ" --> F{"Execution hoàn tất không lỗi?"}
  F -- "Không" --> P
  F -- "Có" --> G{"Report có đúng run và không bị lọc?"}
  G -- "Không" --> E
  G -- "Có" --> H{"Số finding > 0?"}
  H -- "Có" --> I["Triage findings"]
  H -- "Không" --> J["NO_FINDINGS trong phạm vi đã kiểm"]
```

**Mọi nhánh đều cần evidence**. Số file “dự kiến” hay route “phải có” lấy từ manifest/kiến trúc do chủ dự án cung cấp, không tự đoán từ report rỗng.

### 3.1. Định nghĩa bằng chứng tối thiểu

| Lớp | SAST Semgrep | SAST CodeQL | DAST ZAP |
| --- | --- | --- | --- |
| Identity | Commit, config/rule IDs | Commit, database, suite | Image digest, target, scan ID |
| Startup | CLI exit/log | DB creation/analysis log | Startup/API, context, proxy |
| Rule readiness | Config và rule matchers | Query pack/suite thực chạy | Passive/active rules, policy |
| Discovery | Files scanned/skipped | Files/modules extracted | URLs/operations, SPA/API discovery |
| Reachability | Parse AST/taint paths | Build/extraction success | Đúng auth, handler, method, role |
| Completion | Errors, timeouts | Extraction/query failures | Spider/scan progress, auth lost |
| Report integrity | JSON/SARIF đúng run | SARIF runs/results/notifications | JSON/HTML alerts + execution log |

Không được dùng **duy nhất một chỉ số chung** để thay cả bảy lớp.

## 4. Thiết lập “expected scope” trước khi quét

Bạn không thể biết 0 files là sai nếu không biết **trước đó dự kiến quét bao nhiêu file**. Tương tự, không biết ZAP có bỏ sót private API nếu danh sách operation chưa từng được ghi lại.

### 4.1. SAST expected scope

Có thể lập từ repository/build manifest:
- Source roots phải quét.
- Ngôn ngữ/framework trong phạm vi.
- Module/package và build targets.
- Loại file được tính; file generated/vendor có thể được exclude có lý do.
- Các rule groups/taint policies liên quan.
- Những đường bắt buộc có (ví dụ controller, security configuration).
- Những module thay đổi trong PR.
- Các ngoại lệ được phê duyệt.

**Không dùng số file tuyệt đối cố định** nếu repo thay đổi nhanh. Nên so **actual scan input** với inventory đã được version cùng code hoặc bộ tiêu chí tối thiểu được owner phê duyệt.

### 4.2. DAST expected scope

Có thể lấy từ:
- OpenAPI/GraphQL schema.
- Inventory route × HTTP method.
- Các trang và workflow quan trọng.
- Những principal test cần có: anonymous, buyer, support, admin.
- Tenant và object fixture.
- Các entrypoint mới trong release.
- Feature flags, staging deployment và gateway rewrite.
- Đường tạo cookie, callback SSO và worker nếu cần.
- Các route bị loại vì side effect cao, có reason rõ ràng.

**Đã crawl 100 URL** không có nghĩa **đã kiểm 100 operation**. `GET /orders` và `POST /orders` có thể cùng path nhưng là hai chức năng khác; `/graphql` có thể mang hàng chục query/mutation.

### 4.3. Phạm vi scanner hỗ trợ khác phạm vi sản phẩm

Một công cụ có thể không hỗ trợ đầy đủ:
- Một ngôn ngữ/phiên bản mới trong source.
- Macro/generated code hoặc custom framework.
- GraphQL subscriptions hoặc WebSocket messages.
- Client-side JavaScript workflow của SPA.
- Auth state/CSRF/SSO phức tạp.
- Service-to-service operations không public.
- Business-logic authorization có yêu cầu nhiều vai trò.

Phần **không thể kiểm bằng tool đó** phải được ghi là gap hoặc bù bằng công cụ/test khác; không vì tool không báo mà kết luận an toàn.

## 5. Vì sao exit code 0 chưa chứng minh quét thành công?

Một CLI có thể trả mã thoát `0` khi **chạy thành công theo định nghĩa của công cụ**, kể cả khi tìm thấy vulnerability; hoặc một CI wrapper có thể dùng cấu hình cho phép tiếp tục sau lỗi.

Ngược lại, mã thoát khác 0 có thể do:
- Có findings vượt ngưỡng policy.
- Rule/config lỗi.
- File parse/build lỗi.
- Network/scanner lỗi.
- Report exporter lỗi.
- Timeout/kill signal.
- Một số trường hợp khác theo version và flags.

**Phải đọc contract exit code của lệnh và flags thực chạy**, không đồng nhất:
- `exit code = 0` với “không lỗ hổng”;
- `exit code != 0` với “đã phát hiện lỗ hổng”.

### 5.1. Sai lầm khi làm pipeline “luôn xanh”

```bash
# Ví dụ chống mẫu: làm lỗi scanner biến mất khỏi status.
semgrep scan --config security/rules/ . || true
```

Cú pháp `|| true` có thể khiến bước shell thành công dù scanner thất bại. Tương tự, trong CI một job có thể đặt `continue-on-error` và downstream vẫn hiện **green**.

Không phải mọi trường hợp tiếp tục sau lỗi đều sai: có thể đội muốn **không block release vì findings chưa triage**. Nhưng phải **tách riêng trạng thái hoàn tất phân tích** với **policy xử lý findings**, giữ đầy đủ evidence và không biến scanner failure thành “0 issues”.

### 5.2. Một bản dựng có thể tạo file report dù scanner lỗi

Các tình huống:
- CI tạo `report.json` bằng `echo '{}'` trước khi scan.
- Scanner ghi file dở rồi crash.
- Step tải artifact cũ do tên file không gắn run ID.
- Report merger bỏ qua input file lỗi.
- Report parser bắt ngoại lệ rồi trả `[]`.
- Pipeline đọc sai đường dẫn hoặc workspace khác.

**File có tồn tại** không chứng minh nó được tạo bởi **lượt scan hiện tại**. Cần lưu scan ID, timestamp, commit, tool version và metadata thực thi.

## 6. Semgrep: 0 results có thể đến từ 0 files

Semgrep hỗ trợ quét source bằng rule/policy. Một báo cáo JSON có `results` rỗng có thể hoàn toàn hợp lệ, nhưng phải kiểm đồng thời **config, rules loaded, scanned paths, skipped paths và errors**.

### 6.1. Một cấu trúc kết quả minh họa

```json
{
  "results": [],
  "errors": [],
  "paths": {
    "scanned": ["src/controllers/OrderController.java"],
    "skipped": []
  },
  "version": "version-recorded-in-run"
}
```

Đây là **ví dụ rút gọn**, không phải schema cứng của mọi bản Semgrep. Những trường/phân nhánh cụ thể có thể khác theo CLI version, output mode và flags; pipeline phải kiểm bộ schema thật đang dùng.

Báo cáo trên gợi ý **ít nhất một file** đã được xem trong phạm vi xuất ra, nhưng **chưa đủ** để biết rule nào thực thi, liệu rule có tương thích file Java và có đủ các file quan trọng khác không.

### 6.2. Những nguyên nhân khiến Semgrep không quét được dự kiến

| Nguyên nhân | Dấu hiệu | Cách xác minh |
| --- | --- | --- |
| Lệnh chạy sai cwd | Files ở thư mục khác | In cwd và scan roots từ CI |
| File bị ignore | `paths.skipped` hoặc diagnostics | Xem ignore policy và phạm vi exclude |
| Rule cho sai ngôn ngữ | 0 match trên repo Java với rule Python | Đối chiếu `languages` của rules với file types |
| Rule không nạp | Cảnh báo config/parse | Xem stderr, lỗi config và số rules |
| Không tìm thấy file | `paths.scanned` rỗng | Kiểm checkout/submodule/build source |
| File vượt giới hạn | Skipped vì size/complexity | Ghi skipped reason, xem có file quan trọng |
| Parser không hỗ trợ cú pháp | Parse errors | Đọc errors và version parser |
| Chỉ scan changed files | File khác không chạy | Xem policy PR diff và full-scan schedule |
| Rule bị tắt/suppress | Match có thể không hiện trong report cuối | So raw results và policy |
| Kết quả bị lọc severity | Report tổng hợp trống | Kiểm raw JSON trước filter |
| Tool timeout/chết giữa chừng | Artifacts rỗng hoặc thiếu | Xem exit status, log và execution duration |

Nếu `paths.scanned` không có những file đã cam kết kiểm, cần xem đây là **coverage gap** dù report có 0 findings.

### 6.3. Chạy Semgrep với metadata cần lưu

Ví dụ lệnh minh họa trên repository được phép:

```bash
semgrep scan \
  --config security/rules \
  --json \
  --output semgrep-results.json \
  .
```

Giả định thư mục rule `security/rules` có thật và CLI phù hợp. Ngoài JSON, pipeline cần thu:
- Exit status của **chính lệnh quét**, không của lệnh `cat` hoặc report parser chạy sau.
- Tool version và config path/revision.
- stdout/stderr đã che secret.
- Source root và commit.
- File count/paths scanned, skipped, errors.
- Rule IDs hoặc chính sách rule dự kiến có thực nạp không.
- Giới hạn thời gian và trạng thái hoàn tất.

Không nhất thiết log toàn bộ mã nguồn hoặc finding chứa dữ liệu nhạy cảm.

### 6.4. Semgrep báo 0 trên thư mục rỗng

```text
Expected:
  src/controllers/
  src/services/
  src/security/

Actual scanner input:
  build/reports/
  (không có mã Java/Python)

Result:
  0 findings
```

**Kết luận:** NO_COVERAGE, không phải PASS. Nguyên nhân có thể là CI chạy ở sai working directory hoặc repository chưa được checkout.

## 7. Semgrep: rule được nạp chưa chắc áp dụng đúng source

Một rule đơn giản minh họa:

```yaml
rules:
  - id: training.java.review-sql-string-concatenation
    languages: [java]
    severity: WARNING
    message: "Review SQL built from concatenated values"
    pattern: $QUERY + $INPUT
```

Rule này **rất rộng, chỉ có giá trị dạy cách đọc configuration**, không phải detector SQL injection chính xác. Nó có thể match nhiều phép nối chuỗi không liên quan SQL.

Nếu repository chỉ chứa JavaScript, rule Java trên sẽ không tạo kết quả có ý nghĩa. Nếu source Java có những điểm yếu khác mà pattern này không mô hình hóa, `0 finding` cũng không nói gì về chúng.

### 7.1. Hai điều phải chứng minh

- **Rule readiness:** bộ rule/query được nạp và tương thích với file types dự kiến.
- **Analysis relevance:** rule thực sự phát hiện **loại lỗi cần kiểm**, không chỉ tên rule có vẻ liên quan.

Không thể dựa vào “500 rules loaded” để nói ứng dụng đã được kiểm đầy đủ. Có thể 500 rules chỉ tập trung ngôn ngữ và framework **không sử dụng**.

### 7.2. Positive control trong một fixture có chủ đích

Một cách xác nhận rule có thể hoạt động là dùng **test fixture an toàn ở repository lab riêng**, ví dụ một đoạn code giả cố ý match pattern, rồi kiểm scanner phát hiện nó. Không đưa mã dễ bị khai thác vào application production chỉ để tạo alert.

```java
// Chỉ nằm trong thư mục test fixture riêng, không thuộc ứng dụng phát hành.
class RuleSmokeFixture {
    String demo(String left, String right) {
        return left + right; // Heuristic rule có thể match nối chuỗi.
    }
}
```

**Lưu ý:** Match trên fixture chỉ chứng minh **rule có khả năng nhận đúng mẫu đó trong lab**. Nó **không chứng minh** rule bao phủ mọi đường dữ liệu nguy hiểm ở app thật. Positive control là một phần của validation, không phải thay xác minh scope.

### 7.3. Kiểm rule có vô tình bị loại khỏi config không

Một pipeline có thể:
- Dùng `--config auto` thay vì nội bộ `security/rules`.
- Sử dụng config path không tồn tại.
- Chọn profile chỉ chứa generic lint, không có security rules.
- Bị policy ignore file rule hoặc code.
- Sử dụng một rule set mới không cùng phiên bản với bản trước.

Cần gắn **rule config digest/revision** vào report để so sánh qua thời gian.

## 8. CodeQL: 0 findings có thể do database không chứa mã cần kiểm

Khác Semgrep chạy trên mã theo cách quét source, CodeQL thường tạo **database** biểu diễn code rồi thực thi **queries** trên database đó. Một database có thể được tạo thành công ở mức file system nhưng vẫn **không trích xuất đủ source/module** nếu quá trình build sai hoặc không đúng source root.

### 8.1. Chuỗi bằng chứng của CodeQL

```mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Chọn ngôn ngữ + source roots"]
    B --> C["Build / extract code database"]
    C --> D{"Module và file cần kiểm có được extract?"}
    D -- "Không" --> X["PARTIAL / NO_COVERAGE"]
    D -- "Có" --> E["Chọn query suite / packs"]
    E --> F{"Queries thực chạy thành công?"}
    F -- "Không" --> Y["SCANNER_ERROR / PARTIAL"]
    F -- "Có" --> G["Xuất SARIF + log"]
    G --> H["Kiểm results, notifications, provenance"]
```

Nếu module quan trọng không được trích xuất, kết quả query 0 **không phản ánh** code của module đó.

### 8.2. Các nguyên nhân thường gặp

| Nhóm lỗi | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Sai source root** | Database xây từ parent trống hoặc project khác | Query không có code thực |
| **Sai ngôn ngữ** | Chọn Python cho repo Java | Không có extraction đúng mục tiêu |
| **Build/extraction thiếu** | Java module quan trọng không được biên dịch | Analysis không nhìn thấy module đó |
| **Build command sai profile** | Chỉ build module demo, không build service chính | Coverage một phần |
| **Generated code/framework mapping** | Query không thấy đường gọi runtime | False negative theo mô hình |
| **Query suite khác dự kiến** | Không có security queries phù hợp | Report rỗng nhưng chưa kiểm loại lỗi mong đợi |
| **Query runtime failure** | Một hoặc nhiều query lỗi/timeout | Kết quả không hoàn chỉnh |
| **SARIF exporter/parser lỗi** | Report trống hoặc chỉ một phần runs | Chất lượng artifact không đảm bảo |
| **Code thay đổi sau DB creation** | SARIF của database cũ | Không đúng commit/revision |
| **Các query bị disable/filter** | Kết quả bị ẩn khi merge | 0 hiển thị không bằng 0 raw findings |

Đừng suy từ việc lệnh `codeql database analyze` tồn tại trong YAML rằng toàn bộ source đã được phân tích.

### 8.3. Ví dụ commands tham khảo

```bash
codeql database create ./codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Lệnh cần CodeQL CLI/pack và build Maven Wrapper phù hợp. **Không chạy trong bước viết bài**. Khi sử dụng thật phải xác minh:
- Build trả thành công.
- Source root đúng.
- Module chính được extract.
- Query pack thực sự được cài và chạy.
- Log không có extraction/query warnings quan trọng.
- SARIF tạo cho đúng commit.
- Các cảnh báo lỗi không bị CI wrapper nuốt.

### 8.4. Làm thế nào biết database “đủ”?

Không chỉ dựa vào số MB. Cần kiểm:
1. Danh sách module/file dự kiến.
2. Log build và extraction.
3. Các ngôn ngữ đã trích xuất.
4. Có source files quan trọng và entrypoints trong phạm vi phân tích.
5. Không có fatal error/query failure.
6. Truy vấn hoặc kiểm tra smoke trên fixture đã biết khi cần.
7. Database được tạo ở đúng revision.

Một database lớn có thể chứa nhiều generated code mà **không có service quan trọng**.

## 9. SARIF: `results: []` chỉ là một phần của cấu trúc

**SARIF** (Static Analysis Results Interchange Format) là định dạng trao đổi kết quả phân tích tĩnh. Nhiều công cụ, trong đó có CodeQL, có thể xuất SARIF. Trong một báo cáo SARIF, `runs[]` biểu thị những lượt chạy/tool runs, và `results[]` của mỗi run chứa kết quả được báo.

### 9.1. SARIF rút gọn minh họa

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "1.0.0",
          "rules": [
            {"id": "example/security-rule-1"}
          ]
        }
      },
      "invocations": [
        {"executionSuccessful": true}
      ],
      "results": []
    }
  ]
}
```

Đây là **ví dụ cấu trúc**, không phải báo cáo CodeQL đầy đủ. Có `executionSuccessful: true` là một tín hiệu về trạng thái invocation, **chưa đủ để chứng minh** đúng source/modules và quy tắc mục tiêu đã được kiểm.

### 9.2. Những trường cần xem trong SARIF

| Thành phần | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| `version` | SARIF version | Parser không hỗ trợ version có thể mất dữ liệu |
| `runs[]` | Các lượt chạy | Có thể 0 runs hoặc nhiều runs |
| `tool.driver.name/version` | Công cụ và version | Có thể report từ tool/phiên bản sai |
| `tool.driver.rules[]` | Metadata các rule được báo trong run | Không luôn đồng nghĩa toàn bộ rules đã thực thi |
| `invocations[]` | Thông tin invocation nếu được xuất | Có thể thiếu hoặc chứa trạng thái lỗi |
| `invocations[].executionSuccessful` | Cờ thành công do producer ghi | Không thay kiểm source coverage |
| `results[]` | Các finding được xuất | 0 không nói vì sao 0 |
| `artifacts[]` | File artifacts khi có | Không nhất thiết là inventory toàn bộ source |
| `toolExecutionNotifications` hoặc diagnostics | Cảnh báo/lỗi runtime theo cấu trúc hỗ trợ | Không được bỏ qua khi đọc 0 results |
| `result.ruleId` | Rule tạo một finding | Chỉ tồn tại khi có finding |
| `locations/relatedLocations` | Vị trí kết quả | Không nhất thiết đầy đủ mọi flow trong source |

**Không giả định** mỗi producer đều điền mọi optional field. Không suy “0 rule trong `driver.rules`” là 0 rule chạy trong mọi bản SARIF; một số exporter chỉ liệt kê rules được dùng hoặc chuyển metadata sang cách biểu diễn khác.

### 9.3. Ba dạng report cần phân biệt

```json
{"version":"2.1.0","runs":[]}
```

Có thể là **không có run được ghi**, cần điều tra exporter/tool. Không được tính pass.

```json
{
  "version":"2.1.0",
  "runs":[{"tool":{"driver":{"name":"ExampleAnalyzer"}},"results":[]}]
}
```

Có run nhưng **không đủ metadata để biết execution/coverage**. Không tự tính pass.

```json
{
  "version":"2.1.0",
  "runs":[{
    "tool":{"driver":{"name":"ExampleAnalyzer","rules":[{"id":"review-rule"}]}},
    "invocations":[{"executionSuccessful":false}],
    "results":[]
  }]
}
```

Có dấu hiệu execution failed; **0 results không có nghĩa không finding**.

Một pipeline trưởng thành phải đọc cả **SARIF và log/build/extraction/query artifacts**; không kỳ vọng SARIF tự mô tả mọi chiều coverage.

## 10. Một report rỗng có thể bị lọc kết quả

Đôi khi scanner thật sự phát hiện vấn đề nhưng report mà người review đọc không hiển thị:
- Chỉ giữ severity từ medium trở lên.
- Chỉ giữ **new findings** so với baseline.
- Ẩn suppressed/ignored findings.
- Merge trùng kết quả bằng fingerprint.
- Chỉ export một branch/module.
- Lọc một rule group hoặc CWE category.
- UI chỉ hiện open findings và ẩn triaged/closed.
- Một bước chuyển đổi sai làm rơi `warning` hoặc `error`.
- Đọc report từ artifact khác tên nhưng cùng đường dẫn.

### 10.1. Ba con số phải ghi riêng

| Con số | Nghĩa |
| --- | --- |
| **Raw findings** | Tất cả kết quả công cụ xuất cho run trong scope |
| **After policy/filter** | Kết quả sau baseline, severity filter, suppressions |
| **Actionable confirmed** | Những vấn đề đã triage/được xác nhận cần xử lý |

Ví dụ:

```text
Raw findings:             12
Suppressed by approved baseline: 8
Below display threshold:   4
Visible findings:          0
Confirmed security issues: chưa triage đủ
```

**Visible 0 không đồng nghĩa raw 0.** Và suppressions có thể hợp lệ, nhưng phải có owner, phạm vi, lý do và thời hạn review.

### 10.2. Đừng “sửa lỗi CI” bằng cách lọc tất cả warnings

Nếu mục tiêu là giảm nhiễu, hãy cải thiện triage và policy, không cấu hình filter khiến dashboard luôn xanh. Một reporting layer phải có chỉ số **“hidden/suppressed”** để audit.

## 11. ZAP: report rỗng có thể vì scanner chỉ thấy trang đăng nhập

DAST phụ thuộc **bề mặt ứng dụng đang chạy và trạng thái phiên**. Một trang private có thể tồn tại, nhưng nếu ZAP không đăng nhập được, các request của scanner chỉ trả:
- `401 Unauthorized`.
- `403 Forbidden`.
- `302 Found` về trang login.
- HTML login page với `200 OK` (redirect hoặc middleware xử lý).
- Trang lỗi proxy/WAF.
- Response từ mock/stub thay vì service mục tiêu.

Một lượt quét với 0 alerts trong những điều kiện này **không chứng minh** private API an toàn.

### 11.1. Sơ đồ kiểm reachability

```mermaid
flowchart TD
    A["ZAP request tới private operation"] --> B{"Response đi vào handler thật?"}
    B -- "401 / 302 login" --> C["AUTH_NOT_READY"]
    B -- "403 do CSRF/policy khác" --> D["Kiểm request validity và role"]
    B -- "404 / 405" --> E["Kiểm method/route/schema"]
    B -- "200 login HTML" --> F["Sai positive control; có thể là login page"]
    B -- "Đúng endpoint, đúng identity" --> G["Có thể đánh giá rule execution"]
    C --> H["COVERAGE GAP"]
    D --> H
    E --> H
    F --> H
```

Status không phải bằng chứng duy nhất. Ví dụ `404` có thể là chính sách cố ý ẩn object; cần **positive control** với principal/fixture đủ quyền để chứng minh operation thực tồn tại.

### 11.2. Test xác thực trước khi quét

Giả sử API có `GET /api/me`:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token>
Accept: application/json
```

Kỳ vọng theo contract minh họa:

```json
{
  "userId": "buyer-a-test",
  "role": "BUYER",
  "tenant": "tenant-a-test"
}
```

Chỉ khi response **đúng principal, role và tenant** mới tiếp tục bài kiểm cần tài khoản này. Không dùng status `200` đơn thuần nếu response là **HTML login page**.

### 11.3. Không tự đổi sang admin chỉ để qua 403

Nếu buyer không được vào admin route, đó có thể là **đúng phân quyền**. DAST cần:
- Một principal buyer để kiểm buyer workflow.
- Một principal admin test **nếu** bài kiểm admin được cấp phép.
- Một ma trận expected và positive/negative tests theo role.
- Session/cookie/token jar riêng cho từng principal.
- Không dùng tài khoản thật, token dài hạn hoặc credential trong report.

**Permission failure** của role thấp **không đồng nghĩa scanner lỗi**, nếu phép kiểm cố ý xác minh quyền bị từ chối. Nó chỉ là coverage gap khi scanner cần vào handler mà chưa có principal đúng.

## 12. ZAP: passive, spider, AJAX và active là các giai đoạn khác nhau

Một scan ZAP có thể bao gồm một hoặc nhiều giai đoạn:
- Open context/target, nhập API definitions.
- Traditional spider hoặc AJAX/browser discovery.
- Passive analysis của traffic.
- Active scanning với rule/policy được chọn.
- Scripts/authentication/access control checks.
- Xuất report và lưu logs.

Nếu **một giai đoạn không thực thi**, report về giai đoạn khác có thể vẫn hợp lệ, nhưng không được trình bày như **đã thực hiện toàn bộ kế hoạch**.

### 12.1. Một bảng phân biệt

| Giai đoạn | Bằng chứng đã chạy | Một tín hiệu rỗng đáng nghi |
| --- | --- | --- |
| Spider/crawl | URLs discovered, crawl completion | 0 URLs dù homepage reachable |
| API import | Operation count + methods | Có schema nhưng 0 operations imported |
| Passive analysis | Traffic count, passive scan queue completed | Không có response để phân tích |
| Active scanning | Rule IDs, start/end, target URLs/parameters | Active policy không được bật |
| Authentication | Session healthcheck, user aliases | 100% request private thành login |
| Reporting | Alerts + scan metadata/trace | File trắng từ job bị hủy |

**Không có active checks** có thể hoàn toàn đúng nếu job được thiết kế **passive-only**. Đó không phải failure, miễn là report ghi rõ phạm vi **chỉ passive** và không tuyên bố đã kiểm injection bằng active scan.

### 12.2. Ví dụ baseline ZAP

```bash
# Chỉ minh họa cho môi trường staging được cấp phép.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-baseline.json
```

Baseline thường định hướng passive scanning sau khi thu traffic. Nó **không tự kiểm toàn bộ các lớp XSS/SQL injection/BOLA** và không bảo đảm đến được SPA/API private. Các tên script/flags phụ thuộc gói ZAP đang dùng; phải kiểm version và log thật.

### 12.3. Report có thể rỗng khi scan mới đang chạy

Trong một số workflow, API có thể trả trạng thái đang chạy rồi người dùng xuất báo cáo quá sớm. Khi đó:
- Scanner khởi động nhưng chưa hoàn tất discovery/active.
- Passive scan queue vẫn đang xử lý.
- Authentication flow đang lỗi/retry.
- Report được lấy từ một ZAP process/session khác.

**Gate phải xác nhận hoàn tất các stage cần thiết trước khi xuất report**, không dùng một `sleep 5` cứng để hy vọng scanner xong.

## 13. DAST: đếm URL không bằng bao phủ API operation

Một REST API có thể dùng cùng path cho nhiều method:

| Operation | Role | Risk cần kiểm |
| --- | --- | --- |
| `GET /api/orders/{id}` | Buyer | BOLA/object read |
| `POST /api/orders` | Buyer | Create/validation |
| `PATCH /api/orders/{id}` | Buyer + owner | Property authorization |
| `DELETE /api/orders/{id}` | Admin hoặc cấm | Function-level authorization |
| `GET /api/orders/export` | Support | Bulk data disclosure |

Một crawler chỉ gửi GET có thể thấy `/api/orders/A1` và ghi “URL visited”, nhưng **chưa kiểm POST/PATCH/DELETE**.

### 13.1. GraphQL làm nhầm lẫn lớn hơn

Một ứng dụng GraphQL có thể chỉ expose `/graphql` nhưng bên trong có:
- Query user/order.
- Mutation update/cancel.
- Field resolver admin.
- Nested object authorization.
- Cost/depth/pagination.
- Subscriptions nếu triển khai.

“1/1 URL covered” **không phản ánh** số operations/fields/roles đã thực thi. Report phải có operation-level coverage hoặc ghi **not tested** cho phần còn lại.

### 13.2. SPA cần workflow discovery

React/Vue/Angular SPA có thể chỉ có HTML shell trên `/`; JavaScript mới gọi API khi:
- User đăng nhập.
- Nhấn tab hoặc modal.
- Đi qua multi-step workflow.
- Thay đổi trạng thái dữ liệu.
- Chuyển role/tenant.

Spider HTML không đủ để đến những operation ấy. Phải kết hợp browser/AJAX discovery, OpenAPI hoặc E2E test traffic **trong scope an toàn**, và ghi các workflow chưa đạt.

### 13.3. WebSocket/queue/worker

Một HTTP report sạch có thể không bao phủ:
- WebSocket message/subscription authorization.
- Worker dùng queue.
- File xử lý bất đồng bộ.
- RPC service nội bộ.
- Email/PDF renderer.

Không mở rộng kết luận DAST web sang những bề mặt mà scanner chưa thực thi.

## 14. Positive control và “known-good” để chứng minh scanner hoạt động

**Positive control** là một phép kiểm **được thiết kế trước** có kết quả kỳ vọng rõ ràng. Với SAST, đó có thể là một fixture source chứa mẫu **vô hại, được đặt riêng khỏi production**. Với DAST, đó có thể là một route test phát header/cookie được kiểm soát trong local/staging cô lập, hoặc một request login healthcheck.

### 14.1. Những loại positive control khác nhau

| Loại | Ví dụ | Nó chứng minh gì? | Nó không chứng minh gì? |
| --- | --- | --- | --- |
| **SAST rule fixture** | Mã demo cố ý match rule riêng | Rule và parser có thể match mẫu | Toàn bộ repo đã quét đủ |
| **CodeQL database smoke** | Query kiểm một module/fixture đã biết | Database/query có nhìn thấy phần mã đó | Tất cả taint paths được mô hình hóa |
| **DAST connectivity** | `GET /health` với status/identity đúng | Scanner tới đúng service | Authenticated API đã được kiểm |
| **DAST auth healthcheck** | `GET /api/me` đúng role/tenant | Phiên của user test hợp lệ | Từng operation đã tới handler |
| **DAST harmless rule canary** | Response test có header cố ý theo fixture | Rule phù hợp có thể phân tích traffic | Toàn bộ rule/policy chạy đủ |
| **Report parser test** | JSON/SARIF fixture có 1 result | Parser và tổng hợp không làm rơi finding | Scanner tạo đúng report hiện tại |

### 14.2. Không đặt “lỗ hổng giả” vào production

Không cần mở endpoint dễ bị tấn công hoặc lưu mật khẩu thật chỉ để thử scanner. Có thể:
- Dùng fixture trong repository kiểm thử riêng.
- Dùng local lab hoặc container cô lập không public.
- Chọn kiểm kỹ thuật vô hại theo rule.
- Dùng **synthetic reports** để test report parser.
- Dùng E2E route đã có để kiểm connectivity/auth.
- Ghi rõ canary là **bằng chứng rule/tool readiness**, không là finding production.

### 14.3. Canary match không bằng coverage

Một rule match 1 file demo vẫn có thể **bỏ qua 2.000 source files thật** nếu exclude glob sai. Vì vậy positive control **bổ sung** file inventory và scan completion, không thay thế chúng.

## 15. Negative control: đối chứng cũng quan trọng

**Negative control** giúp phát hiện nhiễu hoặc kết luận giả.

Ví dụ kiểm DAST BOLA:
- Buyer A đọc A1: **200 với dữ liệu đúng** (positive operation control).
- Buyer A đọc B2: **từ chối và không lộ dữ liệu** (negative authorization control).
- Buyer B đọc B2: **200** (chứng minh B2 tồn tại).

Nếu cả ba request đều trả `302` về login, scanner **không kiểm BOLA**, dù dashboard có `0 alerts`.

Ví dụ SAST:
- Rule phát hiện mẫu nguy hiểm trong fixture dương.
- Rule không phát hiện mẫu an toàn trong fixture âm.
- Với repo thật, file inventory xác nhận mọi source bắt buộc được quét.

**Một rule không báo trên mã an toàn** là tốt; **một rule không chạy trên mã nguy hiểm** là coverage failure. Phải có cả hai đối chứng.

## 16. Đọc logs: thông tin nào bắt buộc giữ?

Không cần lưu toàn bộ stdout hàng nghìn dòng hay proxy history chứa credential. Nhưng cần giữ **thông tin quyết định**:

| Phần | Thông tin tối thiểu |
| --- | --- |
| Job identity | CI run ID, commit SHA/image digest, branch |
| Tool identity | Semgrep/CodeQL/ZAP version, add-ons/query packs |
| Configuration | Rule IDs/config revision, scan policy, include/exclude |
| Start/end | Thời gian, completion status, duration |
| Execution | Exit/status theo từng stage, retries/timeout |
| Source coverage | Files scanned/skipped, modules extracted |
| DAST coverage | Hosts, operations, methods, principals và response classes |
| Authentication | Healthcheck đúng user/role/tenant, tỷ lệ 401/302 |
| Errors | Parse/build/query/auth/network/report diagnostics |
| Result counts | Raw, suppressed/filtered, visible, confirmed |
| Artifact integrity | Tên report, hash/provenance, parser validation |
| Limitations | Not tested, inconclusive, policy exclusions |

**Bảo vệ bí mật:** Log không cần raw bearer token, cookie, secret, full PII hoặc toàn bộ request body để chứng minh scan completeness.

### 16.1. Dấu hiệu đáng nghi trong logs

- `0 files scanned`.
- `all files ignored`.
- `invalid rule configuration`.
- `query pack not found`.
- `database extraction failed`.
- `scan stopped by timeout`.
- `active scanner not started`.
- `0 nodes discovered` dù target có routes.
- `all requests redirected to /login`.
- `passive scanning still running` khi report đã xuất.
- `report parse failed; returning []`.
- `no data / no artifacts` sau một job màu xanh.

Đây chỉ là **ví dụ cách diễn đạt**; thông điệp thật thay đổi theo tool/version. Cần dựa vào log thực tế và trạng thái thực thi được công cụ cung cấp.

## 17. Tạo “scan manifest” độc lập với finding count

Một thiết kế hữu ích là xuất metadata của **lượt chạy** trong một file manifest do CI wrapper tạo, tách khỏi JSON/SARIF của công cụ.

```yaml
# Cấu trúc nội bộ minh họa, KHÔNG phải schema của công cụ.
scan_manifest:
  run_id: "ci-1234"
  revision: "record-real-commit"
  image_digest: "record-real-digest"
  tool: "Semgrep"
  tool_version: "record-real-version"
  expected_source_roots:
    - "src/main/java"
    - "src/main/kotlin"
  actual_scanned_files: "populate-from-tool-evidence"
  skipped_files: "populate-from-tool-evidence"
  expected_rule_groups:
    - "java-security"
  loaded_rule_groups: "populate-from-tool-evidence"
  started: false
  completed: false
  scanner_errors: ["not-executed-example"]
  raw_finding_count: null
  filtered_finding_count: null
  report_path: null
  coverage_decision: "NOT_RUN"
```

Giá trị mẫu **cố ý ghi NOT_RUN**. Một manifest chỉ có ích khi mọi trường được điền bằng **bằng chứng từ tool và CI**, không phải tự gán `completed: true` trước khi gọi scanner.

### 17.1. Phân biệt declaration và observation

- `expected_source_roots`: **dự kiến**.
- `actual_scanned_files`: **quan sát từ scanner**.
- `expected_rule_groups`: **yêu cầu**.
- `loaded_rule_groups`: **bằng chứng thực tế**.
- `completed`: chỉ true khi stage hoàn thành có kiểm chứng.
- `coverage_decision`: kết quả so sánh dự kiến với quan sát.

Đừng chép `expected` vào `actual` để đủ schema. Điều đó tạo **ảo giác coverage**.

## 18. CI/CD: phải có hai security gates riêng

Một CI pipeline nên tách:

1. **Analysis integrity gate:** Scanner đã chạy đầy đủ, đúng scope và report hợp lệ chưa?
2. **Finding policy gate:** Những findings nào cần block/triage/accept risk?

```mermaid
flowchart TD
    A["CI chạy scanner"] --> B{"Integrity gate PASS?"}
    B -- "Không" --> C["SCAN_INCOMPLETE: sửa tool/scope và chạy lại"]
    B -- "Có" --> D{"Findings theo policy?"}
    D -- "Không" --> E["NO_FINDINGS_IN_SCANNED_SCOPE"]
    D -- "Có" --> F["Triage + remediation / exception"]
```

Tách hai gate cho phép đội xử lý **false positive** mà không che đi **scanner failure**. Ví dụ cho phép một finding đã triage có thể hợp lý; **không cho phép scan trên 0 files mà vẫn báo “security passed”**.

### 18.1. Khái niệm “fail-closed” trong CI

**Fail-closed** nghĩa là khi thiếu bằng chứng scan hoàn tất, pipeline **không cấp kết quả bảo đảm bảo mật**, dù các stage khác có thể tiếp tục vì nhu cầu vận hành.

Cách làm có thể là:
- Fail job bắt buộc ở PR.
- Gắn trạng thái **incomplete** thay vì green security.
- Chặn release ở risk gate nếu thiếu kiểm bắt buộc.
- Tạo ticket có owner, thời hạn và phạm vi để khắc phục.

Không nhất thiết bắt mọi report rỗng phải block release bằng cùng một quy tắc. Quyết định release phụ thuộc tổ chức, nhưng **không được nói phân tích đã xong khi nó chưa chạy**.

### 18.2. Anti-pattern thường gặp

```yaml
# PSEUDOCODE CHỐNG MẪU: chỉ để giải thích vấn đề.
security_job:
  run: "scanner ..."
  ignore_all_failures: true
  if_report_missing:
    create_empty_results: true
  decision:
    visible_findings_equal_zero: "PASS"
```

Sai ở ba điểm:
- Ẩn lỗi.
- Tạo report trống giả.
- Quyết định dựa trên visible findings thay vì integrity/coverage.

### 18.3. Mô hình policy đúng hơn

```yaml
# Pseudocode nội bộ, không phải GitHub Actions/GitLab/ZAP config.
security_job:
  preflight:
    assert_correct_revision: true
    assert_required_source_or_routes_exist: true
    assert_rules_and_tool_version_known: true
  execute:
    capture_exit_status_and_stderr: true
    require_expected_stages: true
    enforce_timeout: true
  validate:
    report_parseable: true
    expected_scope_reached: true
    diagnostics_reviewed: true
    required_rule_groups_present: true
    report_run_matches_ci_run: true
  decisions:
    if_analysis_incomplete: "FAIL_ANALYSIS_GATE"
    else_if_findings_violate_policy: "TRIAGE_OR_FAIL_FINDING_GATE"
    else: "NO_NEW_FINDINGS_IN_SCANNED_SCOPE"
```

Những khóa trên là **yêu cầu thiết kế**. CI chỉ thực hiện chúng nếu có scripts/tools và metadata thật triển khai kiểm tra tương ứng.

## 19. Code ví dụ: kiểm chứng báo cáo dựa trên envelope bằng chứng

Để tránh xử lý report chỉ bằng `len(results)`, có thể dùng một **envelope nội bộ** gom bằng chứng từ scanner. Ví dụ Python dưới đây chỉ xử lý dữ liệu trong bộ nhớ, **không gọi scanner, không mở mạng**.

### 19.1. Mô hình dữ liệu

```python
# training_scan_integrity.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class ScanEvidence:
    tool: str
    run_id_matches: bool
    started: bool
    completed: bool
    report_parseable: bool
    expected_targets: int
    reached_targets: int
    required_checks: int
    executed_checks: int
    scanner_errors: int
    findings: Optional[int]


def classify_scan(e: ScanEvidence) -> str:
    if not e.run_id_matches:
        return "ARTIFACT_MISMATCH"
    if not e.started:
        return "NOT_RUN"
    if not e.report_parseable:
        return "INVALID_REPORT"
    if e.scanner_errors > 0:
        return "SCANNER_ERROR"
    if e.expected_targets <= 0 or e.required_checks <= 0:
        return "INVALID_EXPECTATION"
    if e.reached_targets <= 0 or e.executed_checks <= 0:
        return "NO_COVERAGE"
    if not e.completed:
        return "PARTIAL_COVERAGE"
    if (
        e.reached_targets < e.expected_targets
        or e.executed_checks < e.required_checks
    ):
        return "PARTIAL_COVERAGE"
    if e.findings is None or e.findings < 0:
        return "INVALID_REPORT"
    if e.findings > 0:
        return "COMPLETED_WITH_FINDINGS"
    return "COMPLETED_NO_FINDINGS"


def complete_example(**updates) -> ScanEvidence:
    base = {
        "tool": "ExampleScanner",
        "run_id_matches": True,
        "started": True,
        "completed": True,
        "report_parseable": True,
        "expected_targets": 4,
        "reached_targets": 4,
        "required_checks": 3,
        "executed_checks": 3,
        "scanner_errors": 0,
        "findings": 0,
    }
    base.update(updates)
    return ScanEvidence(**base)


class ScanIntegrityTests(unittest.TestCase):
    def test_no_findings_when_scope_completed(self):
        self.assertEqual(
            classify_scan(complete_example()),
            "COMPLETED_NO_FINDINGS",
        )

    def test_findings_when_scope_completed(self):
        self.assertEqual(
            classify_scan(complete_example(findings=2)),
            "COMPLETED_WITH_FINDINGS",
        )

    def test_job_not_run(self):
        self.assertEqual(
            classify_scan(complete_example(started=False)),
            "NOT_RUN",
        )

    def test_zero_targets_is_no_coverage(self):
        self.assertEqual(
            classify_scan(complete_example(reached_targets=0)),
            "NO_COVERAGE",
        )

    def test_missing_required_target(self):
        self.assertEqual(
            classify_scan(complete_example(reached_targets=3)),
            "PARTIAL_COVERAGE",
        )

    def test_missing_required_rule(self):
        self.assertEqual(
            classify_scan(complete_example(executed_checks=2)),
            "PARTIAL_COVERAGE",
        )

    def test_scanner_error_is_not_clean(self):
        self.assertEqual(
            classify_scan(complete_example(scanner_errors=1)),
            "SCANNER_ERROR",
        )

    def test_report_parse_failure(self):
        self.assertEqual(
            classify_scan(complete_example(report_parseable=False)),
            "INVALID_REPORT",
        )

    def test_artifact_from_old_run(self):
        self.assertEqual(
            classify_scan(complete_example(run_id_matches=False)),
            "ARTIFACT_MISMATCH",
        )

    def test_interrupted_execution(self):
        self.assertEqual(
            classify_scan(complete_example(completed=False)),
            "PARTIAL_COVERAGE",
        )

    def test_no_expected_rules_is_not_clean(self):
        self.assertEqual(
            classify_scan(complete_example(required_checks=0)),
            "INVALID_EXPECTATION",
        )

    def test_unavailable_finding_count(self):
        self.assertEqual(
            classify_scan(complete_example(findings=None)),
            "INVALID_REPORT",
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu tự lưu thành `training_scan_integrity.py` trong lab:

```bash
python -m unittest -v training_scan_integrity
```

**Trong bước biên soạn bài này không chạy Python**. Test chỉ minh họa **logic phân loại**, không phải kiểm chứng Semgrep, CodeQL hoặc ZAP thực.

### 19.2. Các điều kiện mà mô hình đơn giản chưa xử lý

- `expected_targets` cần chia theo **mức quan trọng**, không phải mọi file/route như nhau.
- `executed_checks` không phải con số thống nhất giữa các tool: một rule SAST có thể phân tích nhiều file, một ZAP rule có thể chạy trên nhiều requests.
- Một query CodeQL có thể thành công nhưng không hỗ trợ framework liên quan.
- DAST có thể reach route nhưng **không reach handler** vì login redirect.
- Báo cáo có thể chứa partial findings khi scanner lỗi.
- Có những exclusion được duyệt; mô hình phải lưu chúng riêng.
- Một tool dùng incremental scanning nên expected scope là **phần thay đổi**, kèm lịch full scan.
- Report parser phải kiểm schema/format/version thật.
- Không được tự đặt `completed=true` chỉ vì subprocess exit 0.

Do vậy hãy dùng bộ test như **xương sống của integrity policy**, sau đó triển khai adapter theo công cụ và mô hình coverage của từng dự án.

## 20. Tạo adapter khác nhau cho Semgrep, CodeQL và ZAP

Một lỗi kiến trúc phổ biến là ép ba loại scanner vào một mô hình **“số findings + exit code”**, rồi đánh mất bằng chứng đặc thù.

### 20.1. Adapter Semgrep

Cần thu từ tool/wrapper:
- Source roots và số file thực được scan.
- Những file bị skipped/ignored và lý do.
- Config/rule IDs được nạp.
- Parser/config/runtime errors.
- Tool completion/exit status.
- JSON results và filters applied.
- Rule fixture smoke test khi cần.

Nếu trường `paths` vắng mặt trong output của một version, adapter phải **đọc nguồn bằng chứng khác hoặc ghi unknown**, không tự gán 0 skipped hay completed.

### 20.2. Adapter CodeQL

Cần thu:
- Database build/extraction stage status.
- Ngôn ngữ, source root, module/file inventory.
- Query packs/suite và kết quả thực thi query.
- SARIF runs/results cùng query errors/notifications.
- Exit/status của database creation và analysis.
- Commit/revision liên kết database.
- Các module không extract được.

Nếu database có nhưng query pack không chạy, **không dùng `runs[].results=[]` làm pass**.

### 20.3. Adapter ZAP

Cần thu:
- Target và scope context.
- Rule groups/policy (passive/active/scripted).
- Discovered URLs và **operation/method inventory**.
- Authentication/session healthchecks.
- Response classes và request counts.
- Spider/API import/active/passive completion.
- Exclusions và side-effect limits.
- JSON alerts/report cùng runtime diagnostics.
- Deployment image và request correlation ID.

Nếu ZAP baseline chỉ có passive checks, adapter phải ghi **passive_only=true**, không tự yêu cầu active coverage. Nếu job được thiết kế authenticated DAST, thiếu `/api/me` đúng user là lỗi readiness.

## 21. Kiểm report rỗng từ parser: cấu trúc phải hợp lệ

Một lớp report parser kém có thể vô tình “nuốt lỗi”:

```python
# CHỐNG MẪU: không nên dùng trong security gate.
def get_findings_unsafe(text):
    try:
        import json
        data = json.loads(text)
        return data.get("results", [])
    except Exception:
        return []  # Sai: report hỏng biến thành 0 findings.
```

**Cách nghĩ đúng**:
- Parse thất bại là **INVALID_REPORT**.
- Thiếu field bắt buộc theo schema là **INVALID_REPORT** hoặc **UNSUPPORTED_SCHEMA**.
- `runs=[]` trong SARIF cần điều tra có run nào thực sự được ghi không.
- Không nhận một tệp trống/`{}` như “0 findings” nếu policy đòi envelope cụ thể.
- Không tự chuyển `null` thành `[]`.
- Không bỏ qua parse warnings hoặc unknown report version mà không ghi.

### 21.1. Một số loại report thường gặp

| File | Cạm bẫy |
| --- | --- |
| JSON 0 byte | Scanner/exporter không tạo dữ liệu |
| `{}` | Không có metadata bắt buộc |
| JSON bị cắt giữa chừng | Crash/timeout/IO lỗi |
| SARIF `runs=[]` | Không có run được khai báo |
| HTML chứa “No alerts” | Có thể chỉ là **visible alert list** |
| JSON alerts 0 nhưng tool errors >0 | Scan failed/partial |
| Báo cáo sai target/scan ID | Artifact mismatch/stale |
| Báo cáo từ job passive-only | Không suy active checks đã chạy |
| Report merger có 0 kết quả | Có thể bỏ toàn bộ child reports vì lỗi adapter |

### 21.2. Công cụ có thể đổi schema khi nâng version

Đừng viết parser phụ thuộc mù quáng một nested field không bắt buộc. Khi tool được nâng version:
1. Dùng fixture theo đúng output version.
2. Có schema validation hoặc kiểm bắt buộc theo adapter.
3. Test báo cáo có 0/1 findings, có errors, partial, unknown version.
4. Không tự chấp nhận output mới theo default “empty”.
5. Ghi tool version trong artifact và báo cáo.

## 22. Độ bao phủ phải đo theo chất lượng, không chỉ tỷ lệ số lượng

**Coverage 95%** có thể rất tệ nếu 5% còn lại là module auth/payment. **Coverage 70%** có thể chấp nhận tạm nếu những phần chưa test đã có owner và biện pháp bù, tùy risk policy.

### 22.1. Phân biệt ba loại coverage

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Input coverage** | Scanner đã nhận đủ dữ liệu nguồn/bề mặt chưa? | 142/142 Java files; 28/30 API operations |
| **Check coverage** | Đã áp những rule/policy phù hợp chưa? | Query suite security Java, ZAP passive+targeted |
| **Semantic coverage** | Đã đi tới logic cần kiểm với trạng thái đúng chưa? | Buyer A/B ownership test ở handler, không chỉ 200 login |

Chỉ khi **cả ba phù hợp với mục tiêu** thì báo cáo không findings mới có ý nghĩa.

### 22.2. Ma trận quan trọng hơn tỷ lệ trung bình

| Thành phần | Input đạt? | Check đạt? | Runtime state đạt? | Kết luận |
| --- | --- | --- | --- | --- |
| Public catalog | Có | Có | Có | No findings within tests |
| Auth/session | Có | Một phần | Scanner login fail | Inconclusive |
| Order BOLA | Có route | Không có test A/B | Không | Not tested |
| Admin export | Không | Không | Không | Excluded/coverage gap |
| Input validation Java | Có source | Semgrep phù hợp | Không cần runtime cho SAST | No static findings |
| Worker PDF | Source chưa extract | Không | Không | No coverage |

Một summary “4/6 components green” có thể che đi một component **admin export chưa kiểm**. Cần giữ bảng theo chức năng nhạy cảm.

### 22.3. Quét phần thay đổi so với quét toàn bộ

Một PR chạy chỉ trên changed files có thể cho **0 findings** dù repo cũ còn issues:
- Đó là **no new findings in scanned changes**, không phải 0 findings toàn repository.
- Phải ghi rõ baseline và phần diff.
- Cần full-scan định kỳ hoặc theo release policy.
- Nếu PR thay common auth configuration ảnh hưởng toàn ứng dụng, changed-file scan có thể không đủ.
- Query/dataflow liên file có thể cần context rộng hơn changed lines.

Không gộp kết quả incremental và full-scan vào một chỉ số không ghi phạm vi.

## 23. Trường hợp tool chạy “thành công” nhưng sai artifact

Một lỗi kín đáo:
1. PR build image B.
2. Semgrep quét source commit B.
3. CodeQL dùng database của commit A.
4. ZAP chạy trên staging đang deploy image A.
5. Dashboard gộp cả ba và ghi “security checks passed for B”.

Sai vì **kết quả không cùng artifact/revision**.

### 23.1. Provenance tối thiểu

Cần gắn:
- Commit SHA hoặc source revision.
- Container image digest/deployment ID.
- Database CodeQL creation metadata.
- Rule config/query pack revision.
- CI run ID và timestamp.
- ZAP target URL + deployment revision.

**Tool version và scan duration** giúp debug, nhưng không thay revision mapping.

### 23.2. Không gắn nhãn “verified fix” khi deployment còn cũ

Nếu SAST thấy code sửa nhưng DAST đang thử image cũ, không thể kết luận bản sửa đã được kiểm runtime. Đó là **deployment mismatch**, cần sửa CI/cập nhật staging trước khi tuyên bố đã xác minh.

## 24. Tình huống rỗng do authentication nhưng không phải mọi 403 đều lỗi

Một tài khoản buyer gọi `/api/admin` nhận `403`:
- Nếu mục tiêu là kiểm buyer **không được vào** admin, đây có thể là **test thành công**.
- Nếu mục tiêu là active scan chức năng admin, đây là **chưa tới handler**.

Cùng status nhưng ý nghĩa khác nhau vì **test oracle** khác.

### 24.1. Bảng phân loại request

| Request và mục tiêu | Response | Kết luận ban đầu |
| --- | --- | --- |
| Anonymous vào private API, kỳ vọng bị chặn | 401 | Auth negative test có thể pass |
| Buyer vào admin API, kỳ vọng bị chặn | 403 | BFLA negative test có thể pass |
| Admin test vào admin API để kiểm input | 403 | Chưa vào logic; cần xác minh role/CSRF |
| Buyer gọi private API sau token expiry | 302 login | Auth scan không còn hợp lệ |
| Buyer gọi order B2 thuộc Bob | 404 | Có thể là chặn BOLA; cần positive control với Bob |
| Scanner gửi POST không CSRF token | 403 | Có thể là CSRF guard, chưa kiểm function logic |
| Scanner gửi PUT vào GET-only route | 405 | Method không supported, không phải proof authz |
| Browser SPA trả HTML login với HTTP 200 | 200 | Có thể là **login response**, không phải API success |

**Không xây gate “chỉ cần vài 200 thì có coverage”.** Một trang login có thể trả 200 cho mọi request không hợp lệ.

## 25. Phân biệt false positive và false negative với scan quality

- **False positive (FP):** scanner tạo finding nhưng logic/bằng chứng không chứng minh điểm yếu trong bối cảnh thực.
- **False negative (FN):** điểm yếu tồn tại nhưng scanner không báo dù bài kiểm có thể liên quan.
- **Coverage gap:** phép kiểm cần thiết **chưa được thực hiện** hoặc không tới bề mặt.
- **Scanner failure:** công cụ không hoàn thành phân tích theo hợp đồng.
- **Inconclusive:** có quan sát nhưng thiếu điều kiện để xác nhận/kết luận.

**Không được gọi coverage gap là false negative khi không biết điểm yếu có tồn tại hay không.** Cũng không gọi report rỗng là false positive; FP chỉ áp cho **finding đã được tạo**.

### 25.1. Một ví dụ ba lớp

CodeQL không báo SQL injection ở module checkout:
- Nếu module chưa được extract: **NO_COVERAGE**.
- Nếu module đã extract nhưng query suite không có injection rule: **CHECK_GAP**.
- Nếu query chạy, code được phân tích nhưng lỗi tinh vi không được mô hình hóa: có thể là **false negative** nếu lỗ hổng được xác nhận bằng bằng chứng độc lập.
- Nếu không có SQL injection theo code review/test: chỉ có thể nói **không có bằng chứng lỗi trong phạm vi kiểm**, không phải chứng minh tuyệt đối.

### 25.2. Khi nào nên bổ sung manual review?

- Authentication/authorization nhiều tenant.
- Business logic và workflow state.
- Tác vụ queue/worker.
- Các framework custom khó mô hình hóa.
- DAST không có oracle.
- Những route có side effect không được phép active-scan.
- Tình huống SAST nghi ngờ nhưng DAST không tới sink.
- Một report sạch mâu thuẫn với incident/bug đã biết.

**Công cụ bổ sung nhau**, không được dùng “Semgrep rỗng” để bác bỏ DAST finding đã có bằng chứng.

## 26. Phân tích ví dụ kết hợp Semgrep, CodeQL và ZAP

Giả sử một ứng dụng Spring Boot + React có:
- `src/main/java` với 120 file dự kiến.
- Một module Java `payments` với 22 file.
- `src/frontend` với 80 file TypeScript.
- REST API private với 30 operations.
- ZAP staging cần buyer A/B và admin test.
- Full SAST trong CI; targeted DAST theo release plan.

Kết quả giả lập:

| Công cụ | Report | Bằng chứng bổ sung | Đánh giá |
| --- | --- | --- | --- |
| Semgrep | 0 results | Chỉ scan 80 TS files; Java exclude do glob | **PARTIAL**: Java thiếu |
| CodeQL | 0 results | Build chỉ extract main module, bỏ payments | **PARTIAL**: payments thiếu |
| ZAP | 0 alerts | Đến 3 public URLs; private API trả login | **AUTH_COVERAGE_GAP** |
| API regression | 8/8 pass | Chạy đúng buyer A/B với fixture order | Có evidence cho **8 test** cụ thể |
| Manual review | 1 issue | Confirmed missing export authorization | Issue tồn tại dù scanner reports rỗng |

**Kết luận tổng:** Không được báo “0 vulnerabilities”. Phải sửa pipeline SAST, cấu hình DAST auth/scope và xử lý issue manual đã xác nhận. Các test API đã chạy vẫn có giá trị cho phạm vi riêng của chúng.

### 26.1. Đừng bỏ phần có giá trị của report partial

Một report thiếu coverage không nhất thiết vô dụng:
- Findings đã quan sát vẫn cần triage.
- Các file đã phân tích có thể giữ bằng chứng hữu ích.
- Những test đã pass có thể dùng làm baseline cho regression.
- Nhưng **không được nâng kết luận lên toàn bộ hệ thống**.

## 27. Checklist điều tra một “báo cáo rỗng” trong 10 bước

1. **Đúng artifact?** So CI run ID, commit, image digest, scanner version.
2. **Job thật sự chạy?** Kiểm scheduler conditions, skip, path filters.
3. **Tool khởi động và kết thúc?** Kiểm exit/status của từng command/stage.
4. **Rules được nạp?** Đọc rule IDs/query pack/add-on/policy, diagnostics.
5. **Input có vào tool?** Semgrep paths, CodeQL extraction, ZAP discovery.
6. **Đúng bề mặt?** Modules, HTTP methods, GraphQL operations, roles, tenants.
7. **Reachability có đúng?** Login healthcheck, handler, object fixtures, CSRF.
8. **Có lỗi/skip/timeout?** Kiểm warning/error, partial execution, upload.
9. **Report có bị lọc/đọc sai?** Validate JSON/SARIF, raw vs visible, run ID.
10. **Kết luận có giới hạn?** Ghi COMPLETED_NO_FINDINGS hoặc GAP/ERROR có bằng chứng.

Nếu bất kỳ câu hỏi **bắt buộc** nào không có câu trả lời đáng tin, chuyển trạng thái **INCONCLUSIVE/INCOMPLETE**, không “PASS”.

## 28. Các bài tập tình huống

### Tình huống A — Semgrep 0 findings, 0 source files

CI checkout sai directory, chỉ có `README.md` nhưng rule chỉ quét Java.

**Đáp án:** NO_COVERAGE. Sửa checkout/cwd/source root; không “green security”.

### Tình huống B — Semgrep 0 findings, 200 files nhưng rule chỉ dành cho Python

Codebase chủ yếu Java và Kotlin.

**Đáp án:** CHECK_GAP. Cần bộ rule phù hợp ngôn ngữ và policy đã cam kết. Số file không đủ.

### Tình huống C — Semgrep có 12 raw findings nhưng dashboard hiện 0

Báo cáo tổng lọc bỏ toàn bộ findings dưới severity cao và baseline suppressions.

**Đáp án:** Không phải raw 0; report phải trình bày filters/suppressed count. Triage policy riêng.

### Tình huống D — CodeQL database tạo thành công nhưng thiếu module

Database 300 MB, nhưng module authentication không nằm trong build command.

**Đáp án:** PARTIAL_COVERAGE. Kích thước database không chứng minh module auth có mặt.

### Tình huống E — CodeQL SARIF `runs: []`

Pipeline thấy file `codeql-results.sarif` và đánh dấu pass.

**Đáp án:** INVALID/INCONCLUSIVE REPORT cho mục tiêu đã cam kết; kiểm query execution và exporter.

### Tình huống F — CodeQL query suite thiếu security rules

Database đầy đủ, nhưng job chạy một suite chủ yếu style/quality.

**Đáp án:** CHECK_GAP. Phải xác minh query packs/rules phù hợp.

### Tình huống G — ZAP có 0 alerts và chỉ một `302 /login`

Ứng dụng có nhiều private APIs.

**Đáp án:** AUTH_COVERAGE_GAP. Kiểm login/session và `/api/me`, không báo private API sạch.

### Tình huống H — ZAP passive-only đúng theo plan

Job chỉ cần kiểm cookie/headers public và đã quan sát đúng HTTP responses.

**Đáp án:** 0 passive alerts có thể là kết quả hợp lệ **trong phạm vi passive đã kiểm**, không phải active scan success.

### Tình huống I — ZAP active policy chưa được bật

Dashboard vẫn có report HTML với “No alerts”.

**Đáp án:** Nếu plan yêu cầu active checks, đó là CHECK_GAP/SCANNER_INCOMPLETE. Nếu plan chỉ passive, báo đúng phạm vi.

### Tình huống J — API trả HTTP 200 nhưng là login HTML

Scanner coi tất cả request private đều thành công.

**Đáp án:** Positive control sai. Phải kiểm content type, identity và handler/response contract.

### Tình huống K — GraphQL chỉ có một URL

ZAP ghi “100% URL coverage”.

**Đáp án:** Không đủ operation/field/role coverage; bổ sung GraphQL query/mutation inventory.

### Tình huống L — Report JSON bị cắt nhưng parser trả `[]`

Một lỗi `json.loads` bị catch rồi biến thành danh sách trống.

**Đáp án:** INVALID_REPORT; sửa adapter, không coi 0 findings.

### Tình huống M — Report cũ được dùng lại

CI run mới thất bại khi download artifact, dashboard dùng file từ run tuần trước.

**Đáp án:** ARTIFACT_MISMATCH. Đòi run ID/commit/provenance khớp và fail khi thiếu artifact mới.

### Tình huống N — Quét changed files nhưng report ghi toàn repo sạch

Chỉ ba file mới được phân tích.

**Đáp án:** Overclaim scope. Viết “no findings in changed files” và cung cấp full-scan theo policy.

### Tình huống O — Role thấp bị 403 ở chức năng admin

Mục tiêu là kiểm buyer không truy cập admin, positive admin test hoạt động.

**Đáp án:** Có thể **negative authorization test pass**. Không gọi 403 là coverage gap của chính test ấy.

### Tình huống P — 403 ở POST vì thiếu CSRF

Scanner định kiểm quyền export nhưng không có CSRF token.

**Đáp án:** INCONCLUSIVE cho authorization export. Positive control với CSRF đúng; đừng tắt CSRF.

### Tình huống Q — Semgrep có canary match nhưng source root chính bị ignore

Rule smoke fixture báo một finding.

**Đáp án:** Rule hoạt động trong lab, nhưng code thật vẫn NO_COVERAGE. Canary không thay source inventory.

### Tình huống R — Scanner có 3 findings rồi timeout

Report có results và CI chỉ nhìn `len(results)>0`.

**Đáp án:** Triage ba findings, đồng thời đánh dấu PARTIAL_COVERAGE/SCANNER_ERROR; không gọi analysis completed.

### Tình huống S — ZAP không có alerts, nhưng manual test phát hiện BOLA

Buyer A đọc đơn của Buyer B trái policy trong test fixture.

**Đáp án:** BOLA confirmed theo evidence; ZAP không tự có object ownership oracle nên report rỗng không mâu thuẫn.

### Tình huống T — Tool nâng version, parser không hiểu format mới

Các results nằm ở trường khác và parser trả mảng rỗng.

**Đáp án:** UNSUPPORTED_SCHEMA/INVALID_REPORT. Cập nhật schema adapter và test fixtures trước khi dùng số 0.

## 29. Bài thực hành: xây bộ phân loại báo cáo cho pipeline

Giả sử nhóm có ba report:

```text
semgrep-results.json
codeql-results.sarif
zap-baseline.json

Expected:
  Semgrep: Java/Kotlin source đã giao, java-security rules
  CodeQL: database trích xuất app+payments, security query suite
  ZAP: authenticated buyer API GET routes và passive checks

Actual:
  Semgrep: no results, 0 Java files
  CodeQL: no results, payments module absent
  ZAP: no alerts, 100% private requests redirect login
```

### 29.1. Yêu cầu

1. Ghi **tool**, **expected scope**, **actual scope**, **check readiness**, **error/completion state**.
2. Phân loại mỗi công cụ bằng trạng thái nội bộ ở mục 2.
3. Chỉ rõ **một bằng chứng tối thiểu còn thiếu** cho từng công cụ.
4. Đề xuất thay đổi CI để chặn sự lặp lại.
5. Nêu câu thông báo phù hợp cho release manager, không dùng câu “0 vulnerabilities”.
6. Xác định một **positive control** an toàn cho mỗi công cụ.
7. Tách những findings đã quan sát khỏi tình trạng scan không đầy đủ.

### 29.2. Mẫu bảng người học điền

| Tool | Expected | Actual | Integrity | Findings | Decision |
| --- | --- | --- | --- | --- | --- |
| Semgrep | Java + security rules | 0 Java files | FAIL | 0 | NO_COVERAGE |
| CodeQL | app + payments | Thiếu payments | FAIL | 0 | PARTIAL_COVERAGE |
| ZAP | Private GET authenticated | 302 login | FAIL | 0 | AUTH_COVERAGE_GAP |
| Overall | Ba job đầy đủ | Không đạt | FAIL | Không thể kết luận tổng | ANALYSIS_INCOMPLETE |

### 29.3. Một đoạn thông báo đúng

> “Ba bộ phân tích hiện chưa đạt điều kiện bao phủ dự kiến: Semgrep không nhận source Java, CodeQL không trích xuất module payments, ZAP chưa vào được private API. Các báo cáo hiện hiển thị 0 findings, nhưng **không đủ bằng chứng để kết luận không có cảnh báo trong phạm vi bắt buộc**. Cần khắc phục cấu hình và chạy lại trước khi cấp trạng thái hoàn thành kiểm tra bảo mật.”

Đây là cách nêu đúng vấn đề mà không phóng đại rằng “chắc chắn có vulnerability”.

## 30. Mẫu báo cáo cuối cùng cho một run không có findings

```yaml
# Ví dụ cấu trúc báo cáo nội bộ, các giá trị thực cần lấy từ tool.
scan_validation_report:
  run_id: "example-ci-run"
  revision: "record-actual-commit"
  deployment: "record-actual-image-digest"
  tool: "Semgrep"
  tool_version: "record-version"
  config_revision: "record-rule-set-digest"

  expected:
    source_roots:
      - "src/main/java"
    rule_groups:
      - "java-security"
    required_files: "derive-from-approved-inventory"

  observed:
    files_scanned: "fill-from-tool"
    files_skipped: "fill-from-tool"
    rule_groups_loaded: "fill-from-tool"
    scanner_errors: "fill-from-tool"
    completed: "fill-from-evidence"

  findings:
    raw: null
    suppressed: null
    visible: null
    confirmed: null

  validation:
    source_coverage: "NOT_VERIFIED"
    check_coverage: "NOT_VERIFIED"
    report_integrity: "NOT_VERIFIED"
    artifact_matches_run: "NOT_VERIFIED"

  decision: "ANALYSIS_INCOMPLETE"
  limitations:
    - "This template does not describe an executed scan"
```

Mẫu cố ý không gắn `PASS` giả. Với run thật:
- Điền actual bằng dữ liệu scanner/log.
- Chỉ chuyển sang `COMPLETED_NO_FINDINGS` khi **mọi gate bắt buộc đạt**.
- Nếu có exclusions được duyệt, ghi reason và owner.
- Nếu raw report có findings nhưng visible 0, ghi riêng các con số.
- Nếu một phần chưa chạy, ghi phần nào chưa chạy và cách xử lý.

## 31. Kiểm soát để report rỗng không bị hiểu nhầm khi bàn giao

Một dashboard hoặc báo cáo PDF nên tách thành ba khối thông tin:

1. **Analysis health** — hoàn tất/partial/error, đúng source/target chưa?
2. **Security findings** — raw/new/suppressed/confirmed findings.
3. **Coverage and limitations** — files/modules/operations/rules/roles chưa kiểm.

Ví dụ một dòng trạng thái:

```text
Analysis health: INCOMPLETE
Observed findings: 0
Reason: Authenticated ZAP access failed
Tested scope: Public catalog only
Missing: /api/orders, /api/reports, admin operations
Next action: Fix test user session and rerun
```

So với câu **“ZAP PASS — 0 alerts”**, dòng đầu ít đẹp hơn nhưng **đúng sự thật và hành động được**.

### 31.1. Kết luận theo mức đảm bảo

Dùng ngôn ngữ cụ thể:
- “Không phát hiện finding theo bộ rule đã nạp trong 120 file Java được quét thành công.”
- “Chưa có kết luận cho 22 file payments chưa extract.”
- “ZAP chỉ chạy passive checks trên trang public; API private chưa có coverage.”
- “Đã kiểm negative authorization A/B cho ba operation được liệt kê.”
- “Kết quả incremental chỉ áp trên changed files.”
- “Một finding đã xác nhận vẫn tồn tại dù dashboard filter hiển thị 0.”

Tránh:
- “Không có lỗ hổng.”
- “Scanner xanh nên deploy an toàn tuyệt đối.”
- “HTTP 200 nghĩa là đã test được.”
- “SARIF rỗng nghĩa là CodeQL chạy hết.”
- “Không thấy alert tức là không có lỗi.”
- “Đã quét một URL GraphQL nên GraphQL API đã hoàn tất.”

## 32. Checklist xác minh báo cáo rỗng

### Preflight

- [ ] Biết rõ commit/image digest, branch và scan ID của run.
- [ ] Có danh sách source roots hoặc operation inventory được phê duyệt.
- [ ] Tool/version và rule/query/scan policy được ghi lại.
- [ ] Có expected modules/files/roles hoặc exclusions có lý do.
- [ ] Đã kiểm CI conditions không skip scanner ngoài dự kiến.
- [ ] Có fixture/canary/healthcheck an toàn nếu cần.

### Đối với SAST

- [ ] Semgrep xác nhận files scanned/skipped và nạp rule phù hợp.
- [ ] Không có parser/config errors bị bỏ qua.
- [ ] Scan root và ignore policies đúng mục tiêu.
- [ ] CodeQL database được tạo cho đúng source revision.
- [ ] Build/extraction bao phủ các module cần thiết.
- [ ] Queries/packs thực chạy, không có critical query failures.
- [ ] SARIF `runs`/`results`/`invocations` được kiểm theo schema.
- [ ] Không lấy `0 results` thay cho bằng chứng scan completion.
- [ ] Rule smoke fixture chỉ được dùng làm **tín hiệu bổ sung**, không thay coverage.

### Đối với DAST

- [ ] ZAP target/context và HTTPS staging đúng deploy.
- [ ] Discovery/import thấy đúng URLs/operations/HTTP methods.
- [ ] Authentication healthcheck cho đúng principal/tenant.
- [ ] Phân biệt 401/403/302/login HTML với response handler.
- [ ] Passive queue/spider/active stage cần thiết đã hoàn thành.
- [ ] Rule IDs/policy phù hợp với mục tiêu đã chạy.
- [ ] Không coi passive-only là kiểm active injection.
- [ ] Không quên SPA/GraphQL/WebSocket/worker coverage gaps.
- [ ] Không gửi active requests ngoài scope hoặc có side effect chưa được duyệt.
- [ ] Log, proxy history và report được redaction.

### Báo cáo và CI/CD

- [ ] Analysis integrity gate độc lập với finding severity gate.
- [ ] Report parse failure không được chuyển thành empty findings.
- [ ] Có raw vs filtered/suppressed counts.
- [ ] Artifact khớp scan ID và release revision.
- [ ] Tool errors/timeouts/partial statuses không bị `continue-on-error` che.
- [ ] Có trạng thái NOT_RUN, NO_COVERAGE, PARTIAL, SCANNER_ERROR và COMPLETE.
- [ ] Có công khai những exclusions và untested critical operations.
- [ ] Nếu không đủ bằng chứng, kết luận **ANALYSIS_INCOMPLETE**, không “security pass”.
- [ ] Mỗi remediation/coverage fix có owner và regression test.
- [ ] Không chạy STEP QA chuyên môn thay cho kiểm chứng kỹ thuật của tool.

### Ghi nhớ

- **“0 findings” chỉ là kết quả đếm**, không phải bằng chứng đầy đủ về chất lượng phân tích.
- Với **Semgrep**, cần biết rule nạp, source files scanned/skipped và errors; với **CodeQL**, cần biết database extraction, query pack và SARIF run; với **ZAP**, cần biết URL/operation, user/session và stage completion.
- **Exit code 0, file report tồn tại, HTTP 200 hoặc dashboard xanh** đều có thể gây hiểu nhầm nếu không đối chiếu log và expected scope.
- **Không quét được phải được báo là chưa kiểm**, không phải không có lỗi. Partial scan có thể vẫn có findings có giá trị, nhưng không cấp kết luận toàn hệ thống.
- **Positive controls** chứng minh một phần tool hoạt động; **coverage inventory** chứng minh đối tượng dự kiến có được kiểm hay không. Cần cả hai.
- **SAST và DAST bổ sung nhau**: source có thể lộ rủi ro mà DAST chưa tới được, còn runtime có thể khác cấu hình code.
- **Integrity gate đi trước finding gate**. Chỉ sau khi kiểm đúng artifact, scope, rule, execution và report, con số 0 mới được diễn giải là “không phát hiện trong phạm vi đã kiểm”.
