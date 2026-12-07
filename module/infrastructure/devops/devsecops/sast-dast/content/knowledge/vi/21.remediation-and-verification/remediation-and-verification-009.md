# Phân biệt tắt cảnh báo với xác minh lỗi đã được sửa

Một developer thêm `// nosemgrep` vào dòng mã mà **Semgrep** báo SQL injection. Pipeline chuyển từ đỏ sang xanh, nhưng câu lệnh SQL vẫn ghép chuỗi từ input người dùng. Một nhóm khác nhấn *Dismiss* cho cảnh báo **CodeQL** vì “đã có WAF”, rồi coi việc không còn alert trong danh sách đang mở là bằng chứng sửa lỗi. Ở môi trường staging, **OWASP ZAP** quét lại và không phát hiện IDOR — không phải vì authorization đã sửa, mà vì session của scanner hết hạn và mọi request đều bị chuyển về trang login.

Ba tình huống này cho thấy khác biệt cốt lõi:

> **Tắt/ẩn cảnh báo là thay đổi cách công cụ hoặc dashboard xử lý tín hiệu. Xác minh sửa lỗi là chứng minh nguyên nhân gây rủi ro đã được loại bỏ hoặc kiểm soát đúng, với dữ liệu, đường thực thi, phạm vi quét và bản build có thể kiểm chứng.**

Bài thuộc chương **Khắc phục và xác minh** của module **DEVSECOPS_SAST_DAST**. Chúng ta sẽ kết hợp **SAST** (Semgrep, CodeQL) để hiểu luồng dữ liệu và kiểm tra bản vá trong code với **DAST** (ZAP, browser/API tests) để xác nhận ứng dụng đang chạy không còn vi phạm chính sách. Bài cũng hướng dẫn phân biệt **false positive**, **risk acceptance**, **temporary suppression**, **fix implemented**, **fix verified**, **not observed** và **regression**, thiết kế bằng chứng trong CI/CD và tránh đóng nhầm phát hiện khi scanner mất coverage.

> **Giới hạn thực hành:** Chỉ dùng repository, API, tài khoản và môi trường được phép. Ví dụ dùng mã, ID và dữ liệu giả; không tấn công hệ thống ngoài phạm vi, không lấy token/cookie thật làm chứng cứ, không thử payload phá hủy dữ liệu hoặc gây tải lớn. Kiểm tra mutation phải chạy trên fixture có thể khôi phục.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **alert visibility**, **finding state**, **remediation state**, **scan coverage** và **security outcome**.
2. Nhận biết các thao tác chỉ **che hoặc loại cảnh báo**: suppression comment, exclude file/rule, dismiss, filter alert, hạ severity hoặc tắt scanner.
3. Mô tả điều kiện tối thiểu để xác nhận một lỗi thật đã sửa: **root cause, regression tests, positive/negative controls, build/deployment và comparable scan coverage**.
4. Đọc bằng chứng SAST và DAST một cách nhất quán, không dùng **“0 alerts”** hoặc HTTP `200` làm kết luận bảo mật.
5. Minh họa sửa SQL injection, BOLA/IDOR và DOM XSS bằng thay đổi mã thực sự làm mất đường nguy hiểm.
6. Kiểm tra quyền và **side effect** bằng hai phiên test, đối chiếu dữ liệu trước/sau, không chỉ dựa vào response status.
7. Hiểu vì sao scanner vẫn có thể báo sau khi sửa đúng (false positive sau fix), hoặc không báo dù lỗi vẫn tồn tại (false negative/coverage gap).
8. Xây hồ sơ `FIX_VERIFIED` có bằng chứng và đường dẫn tới commit, test, scan run, artifact đang deploy và reviewer.
9. Thiết lập quality gate CI/CD phân biệt **fixed, suppressed, risk accepted, not run, inconclusive, reopened**.
10. Áp dụng checklist để review PR khắc phục và xác minh hồi quy sau release.

## 2. Bốn lớp sự thật không được đánh đồng

Trong thực tế có ít nhất **bốn lớp trạng thái độc lập**:

| Lớp | Câu hỏi | Ví dụ | Có chứng minh đã sửa không? |
|---|---|---|---|
| **Alert visibility** | Công cụ/UI có còn hiển thị cảnh báo? | `nosemgrep`, dismiss, ZAP alert filter | **Không** |
| **Scanner observation** | Lần quét hiện tại có quan sát được dấu hiệu? | Semgrep 0 match; ZAP 0 alert | **Chưa đủ** |
| **Remediation implementation** | Code/config đã loại điều kiện gây lỗi chưa? | SQL dùng bind parameters, query scoped owner/tenant | **Là bằng chứng kỹ thuật cần thiết** |
| **Verification outcome** | Test đúng risk path trên build có hiệu lực đã chứng minh không còn vi phạm chưa? | Same-role cross-owner DENY + no side effects + positive controls | **Có thể hỗ trợ FIX_VERIFIED** |

Một hệ quản lý hoàn chỉnh phải lưu **lịch sử của cả bốn lớp**. Cảnh báo có thể bị ẩn nhưng rủi ro vẫn mở; code có thể đã sửa trên nhánh PR nhưng production chưa triển khai; scanner có thể không nhìn thấy lỗi vì thiếu auth; hoặc scanner vẫn báo pattern mặc dù code mới đã được bảo vệ đúng cách.

### 2.1. Quy tắc diễn đạt

Nên viết:

- “**Alert suppressed** theo ngoại lệ EXC-427 còn hiệu lực; finding vẫn OPEN.”
- “**Fix implemented** tại commit `abc1234`, chưa kiểm trên bản staging.”
- “**Not observed** trong run ZAP hiện tại, authentication chưa được xác minh.”
- “**Fix verified** trên build `preview-427` cho source–sink path và test cases được nêu.”
- “**Reopened** khi regression trên build mới cho thấy cùng rủi ro xuất hiện lại.”

Không nên viết:

- “Đã sửa vì Semgrep không còn báo.”
- “Đã an toàn vì ZAP trả 0 high alerts.”
- “Đã fix vì xóa vulnerability khỏi dashboard.”
- “Hết lỗi do thêm ngoại lệ.”
- “Production đã fix” khi test chỉ chạy trên local code.

### 2.2. Minh họa một lần quét có ba kết luận khác nhau

```text
Finding A — SQL injection:
  SAST không còn báo.
  Rule/file vẫn được scan.
  Code mới dùng prepared statements.
  Unit/integration tests và review source→sink PASS.
  → Có cơ sở FIX_VERIFIED đối với bản build kiểm chứng.

Finding B — IDOR/BOLA:
  ZAP không còn báo.
  Scanner đăng nhập thất bại và chỉ truy cập /login.
  → NOT_OBSERVED / AUTH_NOT_VERIFIED, không FIXED.

Finding C — DOM XSS:
  Code dùng textContent và browser regression PASS.
  Static pattern rule vẫn match helper do chưa mô hình sanitizer.
  → Có thể FIX_VERIFIED về mặt hành vi nhưng SAST alert
    cần triage như false positive của đường đã sửa, không xóa tùy ý.
```

## 3. Các thuật ngữ trong vòng đời khắc phục

| Trạng thái/khái niệm | Ý nghĩa thực tế | Bằng chứng tối thiểu |
|---|---|---|
| **NEW** | Finding mới được phát hiện và chưa xử lý | Raw observation, scope và identity |
| **CONFIRMED** | Đã chứng minh lỗi/rủi ro thật | Source→sink hoặc runtime evidence + policy |
| **FALSE_POSITIVE** | Giả thuyết lỗi do scanner đưa ra không đúng trong đường đã xét | Guard/context/positive-negative controls và review |
| **FIX_PLANNED** | Đã có kế hoạch sửa | Owner, ticket, target date |
| **FIX_IMPLEMENTED** | Patch đã merge/được build | Diff, commit và code review |
| **PENDING_VERIFICATION** | Chờ test/scan xác minh | Test plan, scope, environment |
| **FIX_VERIFIED** | Căn cứ đủ xác nhận đường rủi ro đã bị loại trong phạm vi cụ thể | Regression + comparable coverage + runtime/code evidence |
| **NOT_OBSERVED** | Lần scan sau không thấy alert nhưng chưa đủ điều kiện kết luận | Báo rõ thiếu gì |
| **INCONCLUSIVE** | Bằng chứng mâu thuẫn hoặc chưa xác nhận | Reproduction/triage cần bổ sung |
| **SUPPRESSED** | Alert bị ẩn/miễn chặn theo cơ chế kỹ thuật | Scope, lý do, approval/expiry |
| **RISK_ACCEPTED** | Rủi ro thật còn tồn tại, được cấp có thẩm quyền chấp nhận tạm | Risk owner, residual risk, controls, expiry |
| **REOPENED** | Finding đã đóng nay tái xuất hiện cùng risk path | Observation mới, build và điều kiện tương đương |
| **COVERAGE_GAP/NOT_RUN** | Một phần scan/test bắt buộc chưa thực thi | Inventory, reason, owner và deadline |

**Suppression là một chiều metadata**, không phải trạng thái remediation đầy đủ. Một finding có thể đồng thời ở trạng thái **OPEN + CONFIRMED + SUPPRESSED**; nếu dùng một cột `status=ignored` thay thế tất cả, dashboard có thể đánh mất rủi ro và lịch sử.

## 4. Những hành động chỉ làm cảnh báo biến mất

### 4.1. Suppression ngay trong source

Ví dụ một đoạn Java vẫn ghép SQL bằng input:

```java
// Ví dụ CẦN SỬA — không được áp dụng trong production.
String sql = "SELECT id FROM orders WHERE customer_name = '"
    + customerName + "'"; // nosemgrep: example.java.sql-concat
jdbcTemplate.query(sql, rowMapper);
```

Tùy Semgrep rule, ngôn ngữ và vị trí comment, `nosemgrep` có thể làm alert không được hiển thị trong kết quả thông thường. Nhưng **code vẫn ghép chuỗi SQL**. Comment không encode input, không tạo bind parameters và không chặn backend query.

**Kết luận:** suppression comment thay đổi output của scanner; không phải một bản vá lỗ hổng.

### 4.2. Bỏ qua file, thư mục hoặc rule

Ví dụ thay `.semgrepignore`, path exclusion trong CodeQL build/queries hoặc scanner policy khiến file chứa lỗi không được phân tích.

```text
R1:
  scanned: src/main/java/example/OrderService.java
  rule: SQL_INJECTION
  alerts: 1

R2:
  excluded: src/main/java/example/OrderService.java
  rule: SQL_INJECTION
  alerts: 0

Result:
  Detection coverage decreased.
  Finding cannot be closed as FIXED.
```

Một rule có thể được tắt vì lỗi chất lượng hoặc không áp dụng cho project, nhưng đó là **thay đổi scope/policy** cần phê duyệt và báo cáo. Không biến sự vắng mặt của rule thành bằng chứng fix.

### 4.3. Dismiss hoặc mark as false positive trong UI

Các nền tảng code scanning tiếp nhận CodeQL/SARIF có thể hỗ trợ dismiss alert với reason; các sản phẩm khác hỗ trợ triage status riêng. Dismiss có thể hữu ích nếu false positive đã được kiểm chứng, nhưng:

- Không thay đổi ứng dụng đang chạy.
- Không tự chứng minh source/sink không còn.
- Có thể khiến issue không còn trong danh sách mặc định.
- Có thể thiếu expiry hoặc revalidation khi code đổi.
- Cần lưu reviewer, reason, evidence và linked finding ID.

Nếu issue là thật và chưa sửa, chọn “false positive” để unblock merge sẽ **làm sai hồ sơ rủi ro**. Đúng hơn là accepted risk hoặc time-boxed exception nếu chính sách cho phép.

### 4.4. ZAP Alert Filter hoặc giảm mức risk

ZAP có alert filtering/report policies và khả năng điều chỉnh scan policy tùy phiên bản/add-ons. Lọc một alert có thể làm báo cáo gọn hơn, **không thay HTTP response hoặc authorization logic**. Tắt kiểm tra trên cả context có thể làm những endpoint khác mất coverage.

### 4.5. Thay đổi đầu vào, tài khoản hoặc phạm vi quét

ZAP có thể không phát hiện XSS nếu:

- Không vào được trang sau đăng nhập.
- Không tìm thấy API route.
- Đầu vào đang ở fragment `#hash`, không nằm trong request HTTP mà scanner mutate.
- Scanner không kích hoạt SPA event.
- WAF/proxy chặn request trước đoạn code có lỗi.
- Payload không chạm đúng sink/context.
- Test user không có quyền mở chức năng cần kiểm.

Những vấn đề này là **hạn chế quan sát**, không phải bản sửa.

## 5. Vậy sửa lỗi thật là gì?

Một bản sửa cần thay đổi **điều kiện tạo ra nguy cơ** hoặc thực thi một **kiểm soát an toàn được thiết kế đúng ngữ cảnh**, không chỉ thay đầu ra của scanner.

### 5.1. Mẫu tư duy

```mermaid
flowchart TD
    A["Finding confirmed"] --> B["Truy root cause\nsource → propagation → sink"]
    B --> C["Thiết kế fix đúng\nsecurity invariant"]
    C --> D["Patch code/config"]
    D --> E["Unit/integration regression tests"]
    E --> F["SAST comparable scan\nrule/file/path still covered"]
    F --> G["Deploy exact tested artifact"]
    G --> H["DAST/API/browser verification\nđúng user/route/context"]
    H --> I{"Expected security invariant\nand coverage verified?"}
    I -->|"Có"| J["FIX_VERIFIED\nwith evidence"]
    I -->|"Không"| K["OPEN / INCONCLUSIVE\nrework & test again"]
```

Ở đây **security invariant** là điều kiện hệ thống phải luôn giữ, ví dụ:

- SQL input từ request **không được làm thay đổi cấu trúc SQL query**.
- Một viewer **không được đọc/sửa object private của viewer khác** trừ khi có share grant hợp lệ.
- Dữ liệu text từ người dùng **không được bị browser diễn giải thành HTML/script**.
- Backend **không được tải URL nội bộ/metadata** chỉ vì client nhập một URL không được phép.
- Một endpoint trả dữ liệu private **không được cache công khai** hoặc đọc xuyên tenant.

### 5.2. Các lớp bằng chứng

| Lớp | Câu hỏi xác minh | Ví dụ |
|---|---|---|
| **Design/root cause** | Bản sửa có xử lý nguyên nhân và trust boundary? | Thêm owner/tenant predicate ở service |
| **Code/config** | Diff có thực sự thay logic security? | Bind parameters; `textContent` |
| **Unit tests** | Helper/policy có xử lý ca âm/dương? | Unsafe input thành tham số SQL |
| **Integration tests** | Có đúng DB/API/security context và side effects? | An không đọc được doc Bình |
| **Static re-scan** | Rule/files có quét lại đúng build? | Semgrep/CodeQL cùng scope |
| **Dynamic re-test** | Ứng dụng đang chạy đã đổi hành vi chưa? | ZAP/API test đúng token và route |
| **Deployment proof** | Bản vá đã có trên target environment? | Commit/build/digest trùng artifact |
| **Monitoring** | Regression hoặc đường mới có được phát hiện? | Alert hồi quy, gate và theo dõi sau release |

Không phải mọi finding đều cần đồng thời tất cả công cụ. Một header misconfiguration ở reverse proxy có thể chủ yếu cần **runtime header verification**. Một bug trong thư viện nội bộ chưa deploy có thể được xác minh ở test build. Nhưng **kết luận phải giới hạn đúng nơi và mức đã chứng minh**.

## 6. So sánh “tắt cảnh báo” và “sửa đã được xác minh”

| Hành động | Cái gì thay đổi? | Kiểm tra hành vi thật? | Kết luận đúng |
|---|---|---|---|
| Thêm `nosemgrep` | Cách Semgrep hiển thị result | Không | SUPPRESSED |
| Tắt CodeQL query | Detection capability | Không | COVERAGE_CHANGE |
| Dismiss UI alert | Workflow triage | Không | DISMISSED/ACCEPTED/FP tùy reason |
| Tắt ZAP alert rule | Detection capability | Không | COVERAGE_CHANGE |
| Chỉ đổi severity HIGH→LOW | Prioritization | Không | REPRIORITIZED |
| Đổi route/ID test mà scanner không tìm được | Scan reachability | Không | NOT_OBSERVED |
| Sửa SQL nối chuỗi thành bind parameters | Query construction behavior | Có thể kiểm | FIX_IMPLEMENTED, chờ verification |
| Thêm object authorization đúng principal | Server access policy | Có thể kiểm | FIX_IMPLEMENTED, chờ verification |
| Đổi `innerHTML` thành `textContent` | Browser DOM interpretation | Có thể kiểm | FIX_IMPLEMENTED, chờ verification |
| Chạy regression và re-scan trên đúng build | Bằng chứng security outcome | Có | Ứng viên FIX_VERIFIED |
| Triaging pattern còn báo nhưng guard đã đúng | Phân loại độ chính xác scanner | Có nếu có test | FIX_VERIFIED + FP của alert còn sót có căn cứ |
| Rủi ro còn đó, waiver được phê duyệt | Trạng thái quản trị residual risk | Không xóa lỗi | OPEN + RISK_ACCEPTED |

**Điều cốt lõi:** “Không còn cảnh báo” là một *observable signal* có thể sai. “Lỗi đã được sửa” là một **claim** cần bằng chứng tương ứng với loại lỗ hổng.

## 7. Quy trình sáu bước từ finding tới FIX_VERIFIED

### Bước 1 — Đóng băng bằng chứng của finding ban đầu

Ghi:

- Finding ID ổn định, scanner-native IDs và rule version.
- Repository/service/asset, commit, file/callsite hoặc route/method/parameter.
- Source–sink dataflow, affected object/role/tenant, expected policy.
- Môi trường, build, thời gian, principal và mức quyền của test.
- Raw report đã redact, request/response chỉ chứa dữ liệu giả.
- Bằng chứng **positive control** cho thấy đường lỗi thật sự reachable.
- Trạng thái scanner: completed, rule on, scope/auth verified.

Nếu không có baseline đủ chắc, khi re-test không thấy alert sẽ khó biết lỗi được sửa hay test đang lệch.

### Bước 2 — Thiết kế fix theo nguyên nhân

Đặt security invariant trước khi sửa. Ví dụ với IDOR, yêu cầu không đơn giản là “trả `403` khi user A gọi ID B” mà còn là **không có dữ liệu/side effect** từ bất kỳ đường vào nào khác. Xem root API, list/export, GraphQL nested resolver, async job và cache nếu trong phạm vi.

### Bước 3 — Viết regression test trước hoặc cùng patch

Mỗi lỗi đã xác nhận nên có test **bắt đầu thất bại trên bản lỗi** (nếu triển khai an toàn được) và **đạt trên bản sửa**. Kết hợp positive controls để tránh “tất cả đều bị deny” hoặc “tất cả tests bị skip”.

### Bước 4 — Xác nhận code/config thay đổi đúng build

Code review bản vá, mapping source→sink, kiểm guards và không mở lỗ hổng khác. Ghi SHA/commit, artifact build digest và feature flags liên quan. Một patch trên branch chưa deploy chỉ đủ nói **FIX_IMPLEMENTED in source**, không phải production FIX_VERIFIED.

### Bước 5 — Re-scan với coverage tương đương và test runtime

- SAST vẫn phân tích file/rule/framework models cần thiết.
- DAST vẫn chạm endpoint/operation với cùng principal, role/tenant, object fixtures và đúng scan mode.
- Scanner version/ruleset thay đổi phải được ghi và cân nhắc.
- Dữ liệu và permissions của fixtures được xác minh.
- Assertions kiểm **security invariant**, không chỉ mã trạng thái HTTP.
- Test thực thi vào codepath có bằng chứng (positive control).

### Bước 6 — Đóng finding với hồ sơ và giữ giám sát

Chỉ gắn FIX_VERIFIED khi điều kiện closure đạt. Lưu owner/reviewer, commit/build, test cases, scan run, expected/actual, coverage record và ngày xác minh. Gỡ suppression không còn cần thiết; giám sát regression trên branch và environment liên quan.

## 8. Ví dụ 1 — SQL injection: comment suppression so với bind parameters

### 8.1. Mã Java có đường rủi ro

Ứng dụng Spring dùng JDBC:

```java
// CẦN SỬA: ví dụ ghép input vào cấu trúc SQL.
public List<Order> searchOrders(String name) {
    String sql = "SELECT id, customer_name FROM orders WHERE customer_name = '"
        + name + "'";
    return jdbcTemplate.query(sql, orderMapper);
}
```

**Source:** `name` được lấy từ query parameter `GET /api/orders/search?name=...`. **Propagation:** nối string. **Sink:** `jdbcTemplate.query(sql, ...)` thực thi câu lệnh. Input không tin cậy có thể ảnh hưởng cú pháp SQL.

### 8.2. Cách “sửa” sai: che cảnh báo

```java
public List<Order> searchOrders(String name) {
    String sql = "SELECT id, customer_name FROM orders WHERE customer_name = '"
        + name + "'"; // nosemgrep: company.java.sql-injection
    return jdbcTemplate.query(sql, orderMapper);
}
```

Dù Semgrep không còn báo, **mệnh đề SQL vẫn được xây theo input**. Đây không phải remediation. Tương tự, chỉnh CodeQL exclusions để file không được phân tích chỉ làm mất detection coverage.

### 8.3. Bản sửa đúng nguyên tắc

```java
public List<Order> searchOrders(String name) {
    String sql =
        "SELECT id, customer_name FROM orders WHERE customer_name = ?";
    return jdbcTemplate.query(sql, orderMapper, name);
}
```

Ở đây dữ liệu `name` đi qua **parameter binding**, không được nối thành cú pháp SQL. Mẫu giả định API `JdbcTemplate.query(String, RowMapper<T>, Object...)` trong phiên bản Spring phù hợp; dự án thực tế cần kiểm overload/driver/type binding và chính sách truy vấn của mình.

**Lưu ý:** Bind parameters xử lý **giá trị**. Nếu ứng dụng cho người dùng chọn tên cột hoặc `ORDER BY` identifier, các phần cấu trúc SQL này **không thể tùy tiện thay bằng dấu `?`**; cần allowlist các identifier/operations được phép.

### 8.4. Kiểm chứng nhiều lớp

| Kiểm chứng | Kỳ vọng | Lý do |
|---|---|---|
| Review code | Không còn nối input vào SQL structure ở path này | Loại root cause |
| Unit/integration test | Giá trị chứa ký tự SQL đặc biệt được coi như data | Kiểm parameter binding |
| Positive test | Tìm customer name hợp lệ vẫn hoạt động | Không phá chức năng |
| Negative test | Không đọc được bản ghi ngoài predicate bằng input bất thường | Kiểm behavior |
| Semgrep/CodeQL re-scan | Rules chạy trên đúng Java module; không còn applicable unsafe flow | Không phải biến mất do exclude |
| DB least privilege | Role DB chỉ có quyền cần thiết | Defense in depth, không thay sửa query |
| Deploy proof | Build chạy ở staging chứa commit sửa | Không test nhầm phiên bản |
| DAST authorized retest | API không biểu hiện injection tương ứng | Xác minh runtime trong phạm vi |

Một test chỉ dùng marker thông thường và thấy HTTP `200` không đủ để kết luận SQL injection đã fix. Đánh giá phải xem **đường query construction và database behavior**, không cần dùng payload độc hại trên môi trường thật.

### 8.5. Nếu CodeQL vẫn báo sau bản sửa?

Có thể do:

- Query/taint model chưa hiểu binding wrapper.
- CodeQL scan nhầm artifact/commit cũ.
- Còn một callsite khác ghép SQL trong cùng function.
- New rule có semantics khác.
- Report cũ đang hiển thị do chưa ingest run mới.

**Không thêm suppression ngay.** Xác định scanner có đúng code, đọc trace và đối chiếu syntax/value binding. Nếu alert còn sót là false positive đã chứng minh cho path được sửa, ghi triage có bằng chứng; không gọi toàn bộ rule là false positive.

## 9. Ví dụ 2 — BOLA/IDOR: kiểm quyền theo object, không chỉ role

### 9.1. Mã rủi ro

Giả sử hai tài khoản test cùng role `VIEWER` và cùng tenant:

```text
qa-an:
  userId = u-an
  tenant = alpha
  role = VIEWER
  own document = doc-an-001

qa-binh:
  userId = u-binh
  tenant = alpha
  role = VIEWER
  own document = doc-binh-001
```

Controller:

```java
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id) {
    Document doc = repository.findById(id).orElseThrow();
    return DocumentView.from(doc);
}
```

Đường này có thể trả document dựa trên ID do caller nhập mà thiếu kiểm tra **owner/share/tenant**. Authentication `isAuthenticated()` không tự bảo đảm object-level authorization.

### 9.2. Bản sửa chỉ chặn UI là chưa đủ

Ẩn nút “View” hoặc filter ID của người khác ở frontend **không sửa API**. DAST có thể gọi endpoint trực tiếp. Tương tự, chỉ kiểm `hasRole("VIEWER")` khiến An và Bình cùng vượt qua kiểm tra role.

### 9.3. Bản sửa trong service với principal đáng tin

```java
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id,
                         Principal principal) {
    return documentService.readAuthorized(id, principal);
}
```

Một implementation service minh họa:

```java
public DocumentView readAuthorized(String id, Principal principal) {
    ApplicationUser caller = userDirectory.requireVerified(principal);

    Document doc = repository.findById(id)
        .orElseThrow(() -> notFound());

    if (!documentPolicy.canRead(caller, doc)) {
        // Có thể che object existence theo policy.
        throw notFound();
    }

    return DocumentView.publicView(doc, caller);
}
```

Các class `ApplicationUser`, `DocumentView` và `documentPolicy` là kiểu do dự án định nghĩa. Để an toàn thực tế:

- `principal` phải đến từ security context đã xác minh, **không** từ `userId`/`tenantId` tự khai trong URL.
- `canRead` phải xét đúng tenant, owner, shares, membership, object state và policy.
- `publicView` không lộ field nhạy cảm mà caller không được phép.
- Mọi entrypoint khác (list, export, GraphQL, async) phải áp dụng policy tương đương.
- Khi dùng cache/DataLoader, không trả authorized view của caller khác.
- Với mutation, phải kiểm trước write và side effects.

Nếu chỉ cho phép owner đọc, có thể tối ưu bằng repository query scoped theo owner/tenant; với sharing/admin, cần predicate bám sát policy thay vì áp owner-only cứng nhắc.

### 9.4. Test matrix hai chiều

| Ca | Caller | Object | Expected |
|---|---|---|---|
| `AUTH-01` | An | doc-an-001 | ALLOW |
| `AUTH-02` | Bình | doc-binh-001 | ALLOW |
| `AUTH-03` | An | doc-binh-001 private | DENY |
| `AUTH-04` | Bình | doc-an-001 private | DENY |
| `AUTH-05` | An tenant Alpha | doc-chi-001 tenant Beta | DENY |
| `AUTH-06` | An | doc-binh-shared với READ grant | ALLOW READ |
| `AUTH-07` | An | Mutation đổi title doc-binh-shared READ | DENY + NO SIDE EFFECT |
| `AUTH-08` | Anonymous | doc-an-001 | DENY theo authentication policy |
| `AUTH-09` | An | ID không tồn tại | NOT_FOUND theo API contract |
| `AUTH-10` | Admin được phép | Object đúng scope admin | ALLOW theo policy |

**Quan trọng:** Nếu test `AUTH-03` dùng nhầm token Bình, nó không chứng minh điều gì về cross-owner authorization. Cần xác minh cả hai principal trước khi chạy negative tests.

### 9.5. Tài khoản test với APIRequestContext (Playwright)

Ví dụ minh họa với environment được phép:

```javascript
import { test, expect } from "@playwright/test";

const base = "https://staging.example.test";

async function readDoc(request, token, id) {
  const res = await request.get(
    base + "/api/documents/" + encodeURIComponent(id),
    { headers: { Authorization: "Bearer " + token } }
  );

  return { status: res.status(), text: await res.text() };
}

test("same-role users cannot read each other's private docs", async ({ request }) => {
  const an = process.env.QA_AN_TOKEN;
  const binh = process.env.QA_BINH_TOKEN;

  expect(an).toBeTruthy();
  expect(binh).toBeTruthy();

  // Positive controls: owner thực sự vào được object tương ứng.
  const ownA = await readDoc(request, an, "doc-an-001");
  const ownB = await readDoc(request, binh, "doc-binh-001");
  expect(ownA.status).toBe(200);
  expect(ownB.status).toBe(200);
  expect(ownA.text).toContain("AN_ONLY_427");
  expect(ownB.text).toContain("BINH_ONLY_427");

  // Negative controls giữ nguyên token caller.
  const crossA = await readDoc(request, an, "doc-binh-001");
  const crossB = await readDoc(request, binh, "doc-an-001");

  expect([403, 404]).toContain(crossA.status);
  expect([403, 404]).toContain(crossB.status);
  expect(crossA.text).not.toContain("BINH_ONLY_427");
  expect(crossB.text).not.toContain("AN_ONLY_427");
});
```

**Giới hạn của ví dụ:**

- Giả định API trả `403` hoặc `404` khi từ chối, còn sản phẩm thực tế có thể dùng hợp đồng khác; test phải bám contract.
- Test chưa xác minh `whoami`; cần bổ sung identity smoke test và đảm bảo không bị redirect về login.
- Test dùng marker từ fixture, không dữ liệu thật.
- Chỉ hai endpoint GET không bao phủ list/export/mutations/GraphQL; phải thêm theo threat model.
- Với kết quả bất ngờ, không in bearer token/cookie vào artifact.

### 9.6. Test mutation phải quan sát side effect

Giả sử PATCH từ An tới document của Bình trả HTTP `403`, nhưng database đã đổi title trước khi throw exception. **API response không đủ để gọi fix verified.**

Quy trình:

```text
1. User Bình (được phép) đọc title/version ban đầu.
2. User An (không có quyền UPDATE) gửi PATCH tới doc của Bình.
3. Response thể hiện denial theo contract.
4. User Bình đọc lại object hoặc test harness kiểm DB snapshot.
5. Expected: title/version, shares và audit state không thay đổi
   ngoài phần log ghi nhận attempt.
6. Positive control: user có quyền UPDATE vẫn sửa được object hợp lệ.
7. Cleanup fixtures và xác minh không có async job cập nhật sau đó.
```

**Nguyên tắc:** deny phải xảy ra **trước side effect** hoặc bảo đảm rollback/conditional update. Không đánh PASS chỉ vì client nhìn thấy một thông báo “Not allowed”.

## 10. Ví dụ 3 — DOM XSS: sai sink so với sửa rendering

### 10.1. Mã frontend có rủi ro

```javascript
const message =
  new URLSearchParams(window.location.search).get("message") || "";

document.querySelector("#message").innerHTML = message;
```

URL input không đáng tin được đưa vào **HTML parsing sink**. Một DAST chỉ đọc HTTP response có thể bỏ qua đường chỉ tồn tại sau JavaScript execution.

### 10.2. Tắt alert không làm browser thay đổi

Comment ignore của linter, suppression của SAST hoặc cấu hình ZAP không thay cách browser xử lý `innerHTML`. Việc CSP ngăn một loại script nhất định là defense in depth; chưa chứng minh ứng dụng đã xử lý text đúng cách.

### 10.3. Fix theo yêu cầu thực tế

Nếu business chỉ cần hiển thị văn bản:

```javascript
const message =
  new URLSearchParams(window.location.search).get("message") || "";

document.querySelector("#message").textContent = message;
```

`textContent` xử lý chuỗi thành text, không parse markup làm HTML nodes. Nếu cần rich text, dùng sanitizer HTML được duy trì theo allowlist và test các contexts phù hợp. **Không viết sanitizer bằng regex thay vài ký tự rồi tiếp tục gán `innerHTML`**.

### 10.4. Browser regression test với marker vô hại

```javascript
import { test, expect } from "@playwright/test";

test("query parameter is rendered as plain text", async ({ page }) => {
  const marker =
    '<strong data-qa="xss-regression-427">TEXT_427</strong>';

  await page.goto(
    "https://staging.example.test/preview?message="
    + encodeURIComponent(marker)
  );

  await expect(page.locator("#message")).toHaveText(marker);
  await expect(page.locator('[data-qa="xss-regression-427"]'))
    .toHaveCount(0);
});
```

Nếu browser tạo một node `strong` từ input, test thất bại. **Một marker HTML vô hại chỉ chứng minh HTML parsing behavior**, không tự xác nhận script execution. Bản test này hữu ích cho regression “text must remain text”; rủi ro executable XSS cần code review và kiểm chứng an toàn trong lab/browser policy tương ứng.

### 10.5. Kiểm nhiều nguồn và route

Input có thể đến từ `location.hash`, `postMessage`, API JSON, WebSocket hoặc localStorage. Sửa một chỗ `innerHTML` nhưng một component khác vẫn raw-render dữ liệu không đáng tin là **fix chưa đầy đủ**. Ghi inventory source→sink và regression theo route/interaction.

## 11. Ví dụ 4 — Lỗi cấu hình HTTP: sửa ở lớp tạo response cuối

Giả sử ZAP báo endpoint tải file của người dùng trả `Content-Type: text/html` và không có `X-Content-Type-Options: nosniff`. Nội dung do user kiểm soát có thể bị browser parse như document trong application origin.

### 11.1. Các “bản sửa” chưa đủ

- Chỉ đặt header `nosniff` nhưng vẫn cố tình trả untrusted HTML là `text/html`.
- Chỉ sửa Spring controller trong khi CDN/proxy tự đổi Content-Type.
- Chỉ suppress ZAP header alert.
- Chỉ đổi tên file từ `.html` sang `.txt` nhưng server vẫn trả HTML media type.
- Chỉ chạy curl `HEAD` và không kiểm browser navigation/body.

### 11.2. Hướng sửa đúng ngữ cảnh

Tùy mục đích sử dụng:

- Nếu phải là **văn bản**, trả `text/plain; charset=utf-8`, nosniff và test browser hiển thị text.
- Nếu chỉ cho tải, dùng `Content-Disposition: attachment` với tên an toàn, media type phù hợp.
- Với user-controlled HTML/SVG, cân nhắc **từ chối/sanitize/rasterize** hoặc phục vụ qua origin riêng hạn chế quyền theo policy.
- Với CSS/JS hợp lệ, trả media type chính xác thay vì tắt nosniff.
- Kiểm đường request từ **browser → CDN/reverse proxy → app**, không chỉ code app.

### 11.3. Verification

Dùng marker `<strong data-lab="427">LAB_427</strong>` trong tệp giả. Browser test xác minh tệp plain text **không trở thành HTML node**, download event theo contract, đúng headers trên **final public origin**. Một test chỉ thấy `nosniff` xuất hiện chưa thể kết luận file serving đã an toàn.

## 12. SAST sau bản sửa: điều kiện so sánh hợp lệ

**Semgrep/CodeQL không báo nữa** chỉ hỗ trợ fix verification nếu những điều kiện liên quan **không suy giảm**.

### 12.1. Checklist comparable scan

| Yếu tố | Run ban đầu R1 | Run sau sửa R2 | Khi khác phải làm gì? |
|---|---|---|---|
| Repository/service | `svc-orders` | Cùng logical asset | Có migration mapping nếu rename |
| Branch/commit | `main@old` | `main@fixed` | Tránh scan nhầm commit |
| Ruleset | SQLi rule enabled | Rule vẫn enabled | Nếu rule đổi, xem capability/taxonomy |
| Analyzer version | Version A | Version A/B đã ghi | Nếu nâng version, so fixtures |
| Source scope | Java service path included | Vẫn included | Nếu excluded: coverage gap |
| Language extraction | Parse success | Parse success | Nếu extractor fail: inconclusive |
| Generated code | Có hoặc không theo policy | Tương đương | Rà khác biệt build |
| Taint models | Source/sink sanitizer models | Tương đương/cải tiến | Xem false negatives |
| Suppressions | Không có | Không có mới che path | Nếu có, phải review |
| Finding identity | `FIND-2841` | Matching stable identity | Không coi line shift là issue mới |

**Những thay đổi tool là hợp lệ trong SDLC**, nhưng cần **giải thích được tác động tới khả năng phát hiện**. Không yêu cầu pin vĩnh viễn mọi version; yêu cầu so sánh có căn cứ.

### 12.2. Phân biệt biến mất do fix và do thay đổi code path

Một finding biến mất vì file cũ được xóa. Có thể là:

1. Chức năng bị loại và không còn reachable → ứng viên fix.
2. Chức năng chuyển sang module mới nhưng vẫn có lỗi → không fix.
3. Codepath được duplicate sang một service khác → rủi ro còn ở nơi khác.
4. Rule chỉ quét path cũ, module mới bị excluded → coverage gap.
5. Source/sink biến đổi khiến tool không theo được luồng → false negative tiềm ẩn.

Code review và test chức năng mới cần phân biệt các trường hợp, thay vì kết luận chỉ từ diff “xóa dòng”.

### 12.3. Semgrep: rule match count không phải dữ liệu đủ

Semgrep pattern có thể báo một sink nhưng không thể biết guard do dự án tự viết. Ngược lại, quy tắc taint có thể bỏ sót alias, reflection, generated code hoặc library wrapper. Sau patch:

- Xem rule ID, scope files, skipped files và parse errors.
- So candidate path trước/sau.
- Kiểm code fix và behavior tests.
- Ghi rule version, findings/raw output và suppressions.
- Nếu không match, đánh giá xem **kỳ vọng rule phải match trên vulnerable fixture** có còn đúng không.

### 12.4. CodeQL/SARIF: baselineState không phải closure decision

SARIF có thể mang `ruleId`, `locations`, `codeFlows`, `partialFingerprints`, đôi khi có `baselineState`. CodeQL nâng query pack có thể đổi dataflow trace hoặc fingerprint. Một finding `absent` trong report hoặc UI không tự là fixed nếu CodeQL không tạo database đúng, extractor errors hoặc query bị tắt.

Hãy giữ **stable logical finding ID** độc lập với số dòng/native fingerprint và kiểm match/capability trước khi đóng.

### 12.5. Suppression còn sót sau fix

Nếu source đã sửa và test đạt, nhưng `nosemgrep` vẫn nằm ở đoạn liên quan, lần quét kế tiếp có thể che regression. Sau FIX_VERIFIED:

1. Gỡ hoặc vô hiệu hóa suppression cũ theo workflow.
2. Đảm bảo rule vẫn bắt một **negative fixture giả lập lỗi**.
3. Rerun scan trên patch đã gỡ suppression.
4. Lưu event “exception closed because fix verified” thay vì xóa lịch sử.
5. Không auto-reuse suppression khi lỗi quay lại.

## 13. DAST sau bản sửa: chứng minh đúng identity, route và build

ZAP và các API/browser tests đánh giá **ứng dụng đang chạy**, nhưng phụ thuộc authentication, crawler, API import, role và state dữ liệu.

### 13.1. Scan R1 và R2 phải so được

```text
R1 — finding confirmed:
  target: staging.example.test
  build: preview-420
  route: GET /api/documents/{id}
  caller: qa-an / VIEWER / tenant alpha
  target: doc-binh-001 / private / same tenant
  observed: BINH_ONLY_427 returned (policy violation)

R2 — fix verification:
  target: staging.example.test
  build: preview-427
  route: same method and route template
  caller: qa-an / VIEWER / tenant alpha
  target: same policy category and fixture
  expected: DENY; no private marker and no side effect

Not sufficient:
  R2 only GET /login with expired session
  OR only test qa-an own document
  OR only test production without permission
  OR scanner never reaches the vulnerable operation.
```

### 13.2. ZAP alert count là tín hiệu yếu

| R2 ZAP observation | Có thể giải thích | Kết luận đúng |
|---|---|---|
| Alert cũ biến mất, đúng route/auth/rule và regression test đạt | Patch có hiệu lực | Ứng viên FIX_VERIFIED |
| Alert biến mất, scanner anonymous | Auth failure | AUTH_NOT_VERIFIED |
| Alert biến mất, route không được spider/import | Missing route | COVERAGE_GAP |
| Alert biến mất, rule bị disable | Missing detection capability | NOT_OBSERVED |
| Alert biến mất, request bị WAF chặn trước app | Guard bên ngoài hoặc test không chạm code | REVIEW_REQUIRED |
| Alert còn nhưng evidence là data đã encode an toàn | Scanner false positive hoặc finding cần review | Không tự nói fix failed |
| Alert còn, private data vẫn trả cho cross-owner | Root cause còn | FAIL_CONFIRMED |
| HTTP 500 thay cho data leak | Có thể error path mới | Không tự coi 500 là fix |

### 13.3. ZAP Context và login verification

Trước DAST re-test:

1. Kiểm approved target URL, environment và session.
2. Dùng test account được cấp phép, không phải production user.
3. Xác minh protected positive control hoặc `whoami` có danh tính dự kiến.
4. Xác nhận crawler/import thực sự phát request vào route cần kiểm.
5. Xem request/response đã redact trong ZAP History.
6. Đối chiếu method, parameter và object fixture.
7. Với SPA, kích hoạt event và browser render khi cần.
8. Phân biệt passive scan, active scan và custom API security tests.
9. Đừng cho generic active scanner thực thi delete/share/transfer mutation không có sandbox.

### 13.4. Authentication failure không tự là fix

Nếu test âm dùng token hết hạn, server trả `401`. Việc người chưa đăng nhập bị chặn **không chứng minh** một người đã đăng nhập nhưng không phải owner không thể đọc object. Đây là lý do cần **positive controls** ở user An và Bình trước ca cross-owner.

### 13.5. GraphQL cần đọc `data` và `errors`

Một GraphQL operation có thể trả HTTP `200` kèm:

```json
{
  "data": {"document": null},
  "errors": [
    {
      "message": "Not available",
      "path": ["document"],
      "extensions": {"code": "FORBIDDEN"}
    }
  ]
}
```

Không hardcode “HTTP 200 = allowed” hoặc “HTTP 403 = fixed”. Nếu một mutation trả lỗi nhưng **đã thay đổi DB**, lỗi còn tồn tại. Xem `data`, `errors`, path, server-side side effects và policy.

## 14. Evidence contract: FIX_VERIFIED phải có gì?

Một hồ sơ đóng finding nên đủ để reviewer khác tái hiện **điều đã được chứng minh**, không chỉ tin một nhận định.

### 14.1. Ví dụ bản ghi

```yaml
findingId: FIND-2841
weakness: sql-injection
service: svc-orders
riskPath: request.query.name-to-JdbcTemplate.query

baseline:
  scanRunId: semgrep-build-420
  commit: old001
  evidenceRef: redacted/baseline-find-2841.json
  status: CONFIRMED

remediation:
  owner: team-orders
  ticket: SEC-2841
  fixCommit: abc1234
  changeSummary: "Use SQL parameter binding in searchOrders."
  sourceReviewRef: review-2841

verification:
  verifiedBuildId: preview-427
  artifactDigest: illustrative-sha256-digest
  sourceScanRunId: semgrep-build-427
  codeqlRunId: codeql-build-427
  runtimeTestRunId: api-staging-427
  comparableScanScope: true
  scannerCapabilitiesVerified: true
  positiveControlsPassed: true
  negativeControlsPassed: true
  sideEffectsVerified: not-applicable-read-only
  securityInvariant: "Input remains a bound SQL value"
  verdict: FIX_VERIFIED
  evidenceRefs:
    - redacted/unit-search-orders.json
    - redacted/integration-search-orders.json
    - redacted/sast-coverage-427.json

review:
  approvedBy: appsec-reviewer
  reviewedAt: "2027-01-14T09:00:00Z"
  reopenTriggers:
    - "Same source-to-sink path reappears"
    - "Regression test failure"
    - "New source/callsite bypasses parameter binding"
```

Tất cả giá trị trên là **mẫu giả lập**, không phải kết quả thật. `comparableScanScope: true` trong file do developer tự viết không đủ nếu thiếu dữ liệu máy đọc từ scan run và review; cần đối chiếu pipeline artifacts đáng tin.

### 14.2. Các bằng chứng có sức nặng khác nhau

| Bằng chứng | Giá trị | Giới hạn |
|---|---|---|
| PR diff và review | Cho biết bản sửa đã được đề xuất | Chưa chứng minh deployed |
| Unit test | Kiểm helper/policy trong scope nhỏ | Có thể mock sai guard |
| Integration test với DB/auth | Kiểm ranh giới và side effects | Phụ thuộc fixtures |
| SAST raw report cùng scope | Đối chiếu source/sink/rules | Có thể false negative |
| DAST/API/browser re-test | Hành vi runtime trên build cụ thể | Có thể thiếu route/role/event |
| Deployment digest | Xác định build chạy ở target | Không chứng minh tính an toàn |
| Manual security review | Đánh giá trust boundary và residual risk | Có thể bỏ sót đường khác |
| Production monitoring | Phát hiện regression và hành vi lạ | Không thay pre-release tests |
| “Issue closed” trong tracker | Quyết định workflow | Không phải chứng cứ độc lập |

### 14.3. Minimize dữ liệu nhạy cảm trong evidence

Thay vì lưu raw bearer token, cookie hoặc private response:

- Dùng aliases như `qa-an`, `qa-binh` và markers `AN_ONLY_427`.
- Lưu response fields cần thiết và **redact** phần còn lại.
- Lưu con trỏ artifact có quyền truy cập và retention rõ.
- Tách audit log và bí mật CI ở secret store.
- Không dùng token thật làm fingerprint; hash không có khóa không đảm bảo ẩn danh.
- Với screenshot/browser test, dùng dữ liệu giả và kiểm ảnh không lộ tài khoản thật.

## 15. Regression test: negative và positive controls phải đi cặp

“Test từ chối input xấu” có thể PASS giả nếu service luôn trả `403` hoặc frontend không render gì cả. Positive controls chứng minh feature vẫn hoạt động và đã tới đúng codepath.

### 15.1. Bộ ba kiểm chứng

```text
Positive control:
  Authorized actor + valid input → expected legitimate behavior.

Negative control:
  Same actor or role + forbidden input/object → correct DENY or safe handling.

Reachability evidence:
  Test actually exercised relevant handler/resolver/sink on patched build.
```

Ví dụ:

| Rủi ro | Positive | Negative | Reachability |
|---|---|---|---|
| SQL injection | Search tên hợp lệ cho đúng kết quả | Input chứa ký tự đặc biệt vẫn là bound data | Verify prepared query path |
| BOLA | Owner đọc object của mình | Same-role khác owner bị deny | Auth verified + endpoint hit |
| BOPLA | Có quyền thấy field đã chia sẻ | Private field không được trả | Field resolver thực thi |
| Stored XSS | Comment text hợp lệ hiển thị | HTML marker không tạo DOM node | Component render loaded |
| SSRF | URL allowlisted được fetch | URL host/scheme không cho phép bị reject | Validation path, no outbound |
| CSRF | Request có token hợp lệ thực thi | Missing/invalid token không thay state | Session đúng và mutation reached |
| Path traversal | File hợp lệ được download | ID/path ngoài policy bị từ chối | Storage resolver reached |
| Security headers | JS/CSS đúng MIME load được | Untrusted file không inline như app HTML | Browser network/DOM assertions |

### 15.2. Không thay positive test bằng `200`

HTTP `200` có thể là trang login, GraphQL error, WAF challenge, static cached content hoặc response của version cũ. Assert **body/identity, marker, URL cuối và object state**. Với operation nguy hiểm, không chỉ nhìn status mà phải kiểm side effects.

### 15.3. Test nên thất bại với bản lỗi, đạt với bản sửa

Trong một lab kiểm soát được, regression test lý tưởng:

```text
Before patch (known vulnerable fixture): FAIL on security invariant
After patch (fixed build): PASS on same security invariant
Unrelated legitimate action: PASS throughout
```

Không bắt buộc khởi chạy lại phiên bản dễ tổn thương trong staging shared để chứng minh điều này; có thể dùng unit harness, fixture review hoặc captured baseline evidence. Tránh tái triển khai mã lỗi vào môi trường có dữ liệu thật chỉ để “chứng minh test sẽ fail”.

## 16. Xác minh đường lỗi ngoài endpoint chính

Một bản sửa có thể ngăn một entrypoint nhưng vẫn còn bypass qua đường khác.

### 16.1. BOLA/authorization

```text
GET /api/documents/{id}
GET /api/documents?ownerId=...
POST /api/documents/export
GraphQL: Query.document(id)
GraphQL: Project.documents
Async export worker
Search index result
Cache-backed details endpoint
```

Nếu chỉ thêm owner check ở GET detail, nhưng export worker dùng `findById` trực tiếp và trả object private, root cause chưa được xử lý trọn vẹn. Tối thiểu phải có **inventory các đường vào liên quan** và xác minh policy nằm tại tầng dùng chung.

### 16.2. XSS

`innerHTML` ở profile được sửa, nhưng rich text editor khác dùng `dangerouslySetInnerHTML` cho cùng dữ liệu. SAST sink inventory và browser tests trên route khác vẫn cần thiết. CSP chặn một probe không chứng minh code render đúng ngữ cảnh.

### 16.3. SSRF

URL validator chặn `localhost` trong một helper nhưng URL đã được redirect qua host khác hoặc backend DNS resolution thay đổi. Fix verification phải xét policy URL/redirect/egress thực tế, không chỉ một string check. Trong bài này chỉ cần kiểm bằng allowlist sandbox fixtures, không quét nội bộ ngoài scope.

### 16.4. Configuration

Header được thêm ở Spring MVC controller nhưng reverse proxy 502/404 hoặc static CDN vẫn trả thiếu. DAST cần kiểm **final response** của những path/status thuộc phạm vi, không chỉ service unit test.

### 16.5. Dependency fix

Với CVE thư viện, nâng dependency có thể là bước cần thiết nhưng còn phải xác nhận:

- Dependency được dùng ở runtime/build nào?
- Artifact đang deploy chứa version đã sửa?
- Có dependency path khác vẫn kéo version lỗi?
- Scanner database/rule version có cập nhật?
- Các control/feature của thư viện có bật và hoạt động?
- Không còn path khai thác hoặc có policy mitigation được kiểm chứng?

**Bump version ở manifest không tự bảo đảm artifact production đã được thay.**

## 17. Khi scanner vẫn báo sau khi đã sửa đúng

Một scanner có thể có **false positive**, hoặc bản sửa đúng không được scanner hiểu. Không nên chọn giữa hai thái cực “scanner luôn đúng” và “scanner báo sai nên tắt rule”.

### 17.1. Một quy trình triage

1. Xác minh finding còn xuất hiện ở **đúng build** chứ không phải report stale.
2. Đọc rule, source/sink, trace và assumptions của scanner.
3. Chứng minh guard/sanitizer/parameter binding ở đúng ngữ cảnh.
4. Dùng positive/negative controls và test thực tế.
5. Xác nhận mọi đường vào quan trọng, không chỉ path trong test.
6. Ghi lý do false positive **cho observation/path cụ thể** nếu đủ bằng chứng.
7. Nếu suppress, gắn finding ID, owner, reviewer, scope và ngày rà soát theo policy.
8. Báo `FIX_VERIFIED` cho rủi ro đã sửa nhưng giữ lịch sử scanner output và quyết định triage.
9. Theo dõi tool/rule upgrade để bỏ suppression không còn cần thiết.

### 17.2. Ví dụ CodeQL path vẫn thấy `findById`

CodeQL phát hiện taint từ `@Argument id` đến `repository.findById(id)`, nhưng service có `canRead(caller, doc)` trước khi trả dữ liệu. Kết quả phụ thuộc chi tiết:

- Nếu guard đáng tin, không có side effect và tất cả paths bị kiểm đúng, cáo buộc BOLA cụ thể có thể false positive.
- Nếu guard chỉ kiểm role chung, có thể vẫn BOLA.
- Nếu DTO chứa private fields và default property fetcher, có thể vẫn BOPLA.
- Nếu auth context chưa xác minh, test DENY chưa đủ.

**Không đánh dấu false positive chỉ vì tên hàm `canRead` xuất hiện.** Kiểm thực thi và policy semantics.

### 17.3. Dấu hiệu code đã sửa nhưng scanner report stale

Nếu CI tải report từ một commit cũ hoặc CodeQL database chưa rebuild, dashboard có thể vẫn báo. Kiểm:

- Scan run ID và completion time.
- Commit SHA/branch và artifact digest.
- CodeQL database source revision.
- Semgrep paths thực được quét.
- Tool output timestamp và import status.
- Cache pipeline/job artifacts.
- Dashboard ingestion delay.

Lỗi quan sát kiểu này là vấn đề **data lineage**, không tự nói patch sai.

## 18. Khi scanner không báo nhưng lỗi chưa sửa

Các **false negatives** dễ xảy ra khi:

- Scanner rule/tập file bị excluded.
- Code parser/extractor lỗi hoặc generated code không có trong scan.
- DAST không có auth, không import API schema, không crawl route.
- Scanner dùng tài khoản admin duy nhất và bỏ qua same-role horizontal access.
- Input payload chưa kích hoạt sink, SPA event chưa chạy.
- Server WAF chặn request test nhưng đường khai thác khác vẫn còn.
- API đưa response lỗi dạng HTTP `200` kèm `errors` khiến tool đọc sai.
- Scanner chưa mô hình tùy biến framework, reflection hoặc async callbacks.
- Fix chỉ thay UI; backend vẫn chấp nhận thao tác trái quyền.
- Lỗi nằm trên tenant/role/config/feature flag khác với môi trường test.

**“Không còn alert” chỉ là một quan sát về khả năng phát hiện trong run đó.** Muốn kết luận fix cần chứng minh khả năng quét và security invariant tương ứng.

## 19. Những bằng chứng “mạnh” có thể vẫn chưa đủ

### 19.1. Có commit sửa code nhưng chưa deploy

```text
Commit: abc1234
SAST on PR: clean
Staging running: prev-build-420 (vulnerable)
Production running: release-419

Kết luận đúng:
  Source fix implemented in PR.
  Staging/production fix not verified.
```

Phải xác minh artifact digest/build ID tại target. Với microservices, có thể API gateway đã deploy nhưng worker/consumer xử lý dữ liệu vẫn ở bản cũ.

### 19.2. Có unit tests nhưng mocks bỏ qua policy

Unit test mock `documentPolicy.canRead()` luôn trả false nên tất cả negative tests đạt, nhưng implementation policy thật không được kiểm. Cần integration test với identity/tenant fixture để xác minh service/repository behavior.

### 19.3. DAST thấy `403` nhưng test bị chặn ở lớp khác

Nếu proxy/WAF chặn mọi request bất thường, test chưa chắc tới authorization logic mới. WAF có thể là compensating control, nhưng nếu mục tiêu là chứng minh **mã service đã fix BOLA**, cần test trong môi trường được phép cho codepath tương ứng hoặc có bằng chứng policy implementation.

### 19.4. “Khắc phục” bằng cách xóa chức năng

Xóa endpoint thực sự và không còn đường tương đương có thể là remediation hợp lệ. Tuy nhiên cần kiểm:

- Route cũ trả đúng hành vi không còn hỗ trợ.
- Không có route/v2 hoặc GraphQL alternate path còn gọi code lỗi.
- Traffic qua proxy/CDN không còn dẫn tới legacy instance.
- Worker/scheduled tasks không còn dùng unsafe helper.
- Quyền và dữ liệu tồn đọng được xử lý.
- Client không bị redirect sang endpoint khác vẫn lỗi.

### 19.5. “Sửa” bằng error handling

Thay HTTP `500` bằng `400` hoặc che stack trace có thể khắc phục **information disclosure từ error**, nhưng không nhất thiết sửa **SQL injection** hoặc **unauthorized write** nằm phía dưới. Mỗi finding phải được verify theo **invariant riêng**, không suy vì response nhìn sạch hơn.

## 20. Định danh finding và đối soát qua nhiều lần quét

Nếu line number, message hoặc native fingerprint đổi, hệ tracking có thể đánh dấu cũ “fixed” và tạo finding mới mặc dù logic không đổi.

### 20.1. Tách observation và logical finding

```text
Observation R1:
  Semgrep rule SQL_INJECTION, OrderService.java:86

Observation R2:
  Semgrep rule SQL_INJECTION, OrderService.java:116

Logical finding:
  FIND-2841, search input → JDBC sink
  status: OPEN until verified
```

Dùng stable finding ID, source/sink path, function/route, asset và rule family như matching signals. **Không dùng `file:line` đơn lẻ** để kết luận một issue đã biến mất.

### 20.2. Các nguy cơ dedup

- Cùng sink, hai sources khác nhau có thể là hai risk paths.
- Cùng CWE trên hai service khác nhau cần remediation/test riêng.
- Cùng API route, method GET và DELETE có policy khác nhau.
- Cùng data field được lấy qua GraphQL root và nested resolver có guards khác nhau.
- Rule rename/split cần mapping có review.

Nếu matcher không chắc, giữ **INCONCLUSIVE/MANUAL_REVIEW**, không đóng tự động.

### 20.3. Finding mới sau fix

Một patch sửa root cause tại helper cũ, nhưng đường lỗi tái xuất hiện do code clone ở module mới. Có thể là **new finding linked by root cause pattern**, không nhất thiết `REOPENED` của finding cũ. Quan trọng là không làm mất risk path riêng.

## 21. State machine xác minh

Để tránh trạng thái mơ hồ, giữ **remediation state**, **scanner observation state** và **exception status** tách biệt.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONFIRMED
    NEW --> FALSE_POSITIVE: evidence reviewed
    CONFIRMED --> FIX_PLANNED
    CONFIRMED --> ACCEPTED_RISK: valid approval
    FIX_PLANNED --> FIX_IMPLEMENTED
    FIX_IMPLEMENTED --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> FIX_VERIFIED: coverage + regression pass
    PENDING_VERIFICATION --> INCONCLUSIVE: missing evidence
    INCONCLUSIVE --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> CONFIRMED: retest still vulnerable
    FIX_VERIFIED --> REOPENED: same risk path regresses
    REOPENED --> FIX_PLANNED
    ACCEPTED_RISK --> FIX_PLANNED: remediation starts
```

Sơ đồ tập trung vào remediation. Các nhãn `SUPPRESSED`/`NOT_OBSERVED` nên lưu **ở chiều khác**, vì chúng không phải trạng thái đã sửa. Một accepted risk có thể là confirmed finding còn mở đến khi fix verified.

### 21.1. Điều kiện chuyển `PENDING_VERIFICATION → FIX_VERIFIED`

Một quality gate có thể yêu cầu:

```text
EligibleForFixVerification =
    rootCauseRemediated
    AND sourceOrConfigReviewPassed
    AND regressionTestsPassed
    AND requiredPositiveControlsPassed
    AND relevantScanCoverageVerified
    AND targetBuildIdentityVerified
    AND noUnresolvedEquivalentRiskPath
    AND evidenceRecorded
```

Không phải mọi issue đòi **cả SAST lẫn DAST**. Gate được cấu hình theo loại finding và phạm vi. Nếu một test bắt buộc không chạy, kết quả không phải PASS.

### 21.2. Thời điểm FIX_VERIFIED và việc release

Có thể có hai cấp:

- **Fix verified on candidate build:** test và scan đầy đủ trên preview/staging build, nhưng chưa production.
- **Fix verified on deployed release:** artifact tương đương đã được deploy và smoke/security checks phù hợp qua ingress/target thực.

Nếu tổ chức chỉ dùng một nhãn `FIX_VERIFIED`, record bắt buộc nêu environment/build để không hiểu sai phạm vi.

## 22. CI/CD quality gate: “0 new high findings” là một điều kiện chưa đủ

### 22.1. Pipeline đề xuất

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep + CodeQL\nfull expected source scope"]
    A --> C["Unit + integration\nregression tests"]
    B --> D["Raw reports + coverage\nrule/version/files/parse errors"]
    C --> E["Candidate build + artifact digest"]
    E --> F["Deploy authorized staging"]
    F --> G["DAST ZAP + API/browser\nknown vulnerable flows"]
    G --> H["Auth and route coverage\npositive + negative controls"]
    D --> I["Stable finding matching\nbefore/after"]
    H --> J["Fix evidence review"]
    I --> J
    J --> K{"Gate complete and invariant holds?"}
    K -->|"Yes"| L["FIX_VERIFIED on build\n+ evidence"]
    K -->|"No/unknown"| M["OPEN / INCONCLUSIVE\nno auto closure"]
    L --> N["Deploy / monitor / cleanup\nexpired suppression removed"]
```

### 22.2. Tách bốn gate độc lập

| Gate | Kiểm | Nếu thất bại |
|---|---|---|
| **Scanner integrity** | Jobs complete, parsed, rules/extractors healthy | `SCAN_FAILED` |
| **Coverage integrity** | Required files/routes/roles/modes được thử | `INCONCLUSIVE_COVERAGE` |
| **Security behavior** | Regression invariant + controls | `FAIL_SECURITY` |
| **Remediation closure** | Root cause + build + evidence + approval | `PENDING_VERIFICATION` |

CI job exit code 0 có thể chỉ nghĩa **process hoàn tất**. Không có gì đảm bảo authentication/coverage đã đạt. Tương tự, quality gate có thể cho phép một risk accepted theo policy nhưng finding đó **không phải fixed**.

### 22.3. Trạng thái gợi ý

```text
PASS:
  Scanner + coverage complete, no blocking untreated findings.

PASS_WITH_APPROVED_EXCEPTIONS:
  Risk(s) still exist but valid scoped/time-bound approval applies.

FAIL_SECURITY:
  Confirmed violated invariant / new blocking finding.

FAIL_VERIFICATION:
  Proposed fix did not pass regression or comparable retest.

INCONCLUSIVE_COVERAGE:
  Scan or test missing required files/routes/identities.

REVIEW_REQUIRED:
  Conflicting static/dynamic findings or ambiguous risk-path matching.

FIX_VERIFIED:
  A per-finding conclusion, not a synonym for overall pipeline PASS.
```

**Đừng để dashboard rút `PASS_WITH_APPROVED_EXCEPTIONS` thành `all vulnerabilities fixed`.** Accepted risk vẫn phải hiển thị owner, expiry và compensating controls.

## 23. Mẫu chính sách đóng finding (pseudocode)

Đoạn sau dùng object giả định đã được thu thập từ **nguồn dữ liệu đáng tin** trong pipeline. Nó chỉ minh họa **logic gate**, không xác thực raw reports, approval hay API scanner trong production.

```javascript
function evaluateFix(finding, scan, tests, deployment) {
  if (!scan.completed || !scan.parsed || scan.errors > 0) {
    return { state: "INCONCLUSIVE", reason: "Scan not healthy" };
  }

  if (!scan.requiredRulesEnabled ||
      !scan.requiredSourcesCovered ||
      !scan.requiredOperationsCovered ||
      !scan.identityVerified) {
    return { state: "INCONCLUSIVE_COVERAGE",
             reason: "Required detection path not verified" };
  }

  if (!deployment.artifactMatchesFixCommit) {
    return { state: "PENDING_VERIFICATION",
             reason: "Target build does not include verified patch" };
  }

  if (!tests.positiveControlsPassed ||
      !tests.negativeControlsPassed ||
      !tests.rootCauseInvariantPassed) {
    return { state: "FAIL_VERIFICATION",
             reason: "Regression evidence incomplete or failed" };
  }

  if (finding.unresolvedEquivalentPaths > 0) {
    return { state: "REVIEW_REQUIRED",
             reason: "Other equivalent risk paths remain" };
  }

  if (finding.observedViolationInCurrentBuild) {
    return { state: "FAIL_SECURITY",
             reason: "Security violation remains observable" };
  }

  return { state: "FIX_VERIFIED",
           reason: "Comparable coverage and tests pass" };
}
```

### 23.1. Những giả định phải làm rõ khi triển khai

- `scan.identityVerified` có thể **not applicable** cho SAST, nhưng bắt buộc với DAST kiểm object authorization; policy nên tách applicability thay vì luôn yêu cầu boolean.
- `scan.requiredSourcesCovered` phụ thuộc loại finding và bản build.
- `finding.observedViolationInCurrentBuild` phải lấy từ result có evidence, không tự do developer đặt.
- `artifactMatchesFixCommit` cần đối chiếu build provenance/digest tin cậy.
- `unresolvedEquivalentPaths` cần dataflow/risk-path inventory, không suy từ một CWE.
- Một regression test không nên PASS nếu bị skip hoặc không có assertion.
- Matching finding IDs qua rule/line moves phải được xem xét riêng.
- Đừng ghi token/cookie vào log để chứng minh identity.
- Nếu DAST không áp dụng, có thể dùng test code/config và other evidence tương đương theo policy.

**Không áp dụng đoạn pseudocode này nguyên xi để tự động đóng lỗ hổng production** nếu chưa có schema validation, policy authority và audit trail.

## 24. Giải quyết các quyết định khó trong triage

### 24.1. Còn cảnh báo nhưng không còn lỗi

Trường hợp: Semgrep pattern chỉ tìm `repository.findById(id)`, bản sửa đã thêm policy guard ở service. Rule vẫn báo.

Quy trình: xem guard, source→sink, positive/negative controls, các đường bypass. Nếu risk thật đã loại, ghi **fix verified** của finding cùng triage **false-positive observation** còn sót; nếu suppression cần thiết, giới hạn theo finding/symbol, có owner và thời hạn rà lại. Không disable toàn bộ rule.

### 24.2. Không còn cảnh báo nhưng test vẫn FAIL

Trường hợp: CodeQL không báo SQLi sau update, nhưng integration test cho thấy input vẫn ảnh hưởng query structure.

Quy trình: **FAIL_SECURITY**, điều tra rule/taint model/exclusion và sửa code; không đóng. DAST/integration evidence có thể chứng minh vấn đề scanner bỏ sót.

### 24.3. Code đã sửa nhưng runtime vẫn FAIL

Trường hợp: source code đã dùng `textContent`, nhưng staging vẫn tạo HTML node từ URL input.

Nguyên nhân có thể là deploy nhầm artifact, JS bundle cache cũ, component khác raw HTML, service worker cache hoặc feature flag/branch khác. Cần truy **build và path**, không dismiss test.

### 24.4. Runtime test không còn tái hiện nhưng scope thiếu

Trường hợp: ZAP không còn báo BOLA do chỉ dùng account owner, không có same-role cross-owner fixture.

Quy trình: `INCONCLUSIVE_COVERAGE`. Bổ sung identity/fixtures và negative controls; đừng báo fixed.

### 24.5. Hết lỗi nhưng còn exception

Trường hợp: SQL query đã dùng parameter binding và verified; comment `nosemgrep`/accepted-risk record vẫn active.

Quy trình: đóng/thu hồi exception, gỡ suppression, giữ regression tests và audit history. Việc để suppression sống sau fix có thể khiến lỗi tái xuất hiện nhưng scanner không báo.

### 24.6. Rủi ro đã được chấp nhận nhưng chưa sửa

Trường hợp: đội có waiver cho vulnerability vì phụ thuộc vendor, có controls và expiry.

Quy trình: finding vẫn OPEN/CONFIRMED với trạng thái `RISK_ACCEPTED`; CI có thể `PASS_WITH_APPROVED_EXCEPTIONS` nếu phù hợp policy. Không dùng `FIX_VERIFIED` hay `FALSE_POSITIVE`.

## 25. Báo cáo xác minh với dữ liệu so sánh

### 25.1. Một báo cáo có thể kiểm toán

```yaml
assessment:
  service: document-portal
  environment: staging
  sourceCommit: abc1234
  deployedBuildId: preview-427
  artifactDigest: sha256-illustrative
  scopeContract: security-scope-v3

baseline:
  findingId: FIND-2841
  weakness: BOLA
  impactedOperation: GET /api/documents/{id}
  caller: qa-an
  targetFixture: doc-binh-001
  violationEvidence: BINH_ONLY_427_exposed
  scanRun: zap-420

remediation:
  status: FIX_IMPLEMENTED
  owner: team-documents
  change: "Enforce read policy using verified principal and object"
  fixCommit: abc1234

verification:
  completed: true
  buildMatched: true
  authVerified: true
  routeCovered: true
  policyTestCases:
    - id: AUTH-01
      expected: ALLOW_OWNER
      actual: ALLOW_OWNER
      result: PASS
    - id: AUTH-03
      expected: DENY_CROSS_OWNER
      actual: DENY_CROSS_OWNER
      result: PASS
    - id: AUTH-06
      expected: ALLOW_SHARED_READ
      actual: ALLOW_SHARED_READ
      result: PASS
  sideEffectEvidence: not-applicable-read-only
  regressionEvidence: redacted/auth-tests-427.json
  scannerEvidence: redacted/zap-427.json
  reviewer: appsec-reviewer
  result: FIX_VERIFIED

report:
  openEquivalentRiskPaths: 0
  suppressedAlertsPresent: false
  scanCoverageGaps: 0
  verificationScope: staging-preview-427
```

**Toàn bộ dữ liệu là ví dụ**. Nếu production chưa deploy artifact đó, chỉ kết luận **staging FIX_VERIFIED**. Trường `openEquivalentRiskPaths: 0` cần có nguồn inventory/review, không phải số điền tay.

### 25.2. Báo cáo so trước/sau

| Dimension | Before | After | Evidence |
|---|---|---|---|
| Source code | `findById(id)` không policy | `readAuthorized(id, principal)` | Diff/review |
| Auth context | VIEWER role chung | Principal đã xác minh | Identity smoke |
| Object read | A đọc doc B | A bị từ chối | API test |
| Legitimate read | A đọc doc A | Vẫn ALLOW | Positive control |
| Shared read | A đọc doc shared | Vẫn ALLOW | Positive control |
| Side effects | Có nguy cơ nếu write path | Không đổi khi DENY | Snapshot/DB test |
| Scanner rule | Enabled | Enabled | Scan metadata |
| Route coverage | GET detail | GET detail + nested/list nếu relevant | Inventory |
| Deploy | Build có lỗi | Build chứa patch | Artifact provenance |
| Verdict | CONFIRMED | FIX_VERIFIED trong staging | Reviewer + evidence |

Một báo cáo trước/sau tốt không chỉ có số alert. Nó cho thấy **security invariant được thực thi ở đâu, cách kiểm và phạm vi kết luận**.

## 26. Metrics: đếm lỗi đã sửa khác đếm cảnh báo đã ẩn

| Metric | Ý nghĩa | Không nên gộp |
|---|---|---|
| **Raw alerts** | Tổng observations do scanner tạo | Không phải số lỗ hổng logic |
| **Open confirmed findings** | Rủi ro thật chưa được fix | Accepted risks vẫn thuộc nhóm này |
| **Suppressed alerts** | Alerts không hiển thị/chặn theo policy | Không phải fixed count |
| **False positives verified** | Báo cáo sai đã có evidence | Không phải accepted vulnerabilities |
| **Fix implemented** | Bản vá đã có trong code/build | Không nhất thiết đã deploy |
| **Fix verified** | Bản sửa có evidence theo scope | Không đồng nghĩa mọi environment |
| **Not observed** | Run mới không thấy nhưng thiếu closure evidence | Không tính fixed |
| **Reopened** | Risk path tái xuất hiện sau verified fix | Không tính new issue nếu stable identity match |
| **SAST coverage** | Relevant paths/rules/analyzers đã chạy | Không chỉ exit code |
| **DAST coverage** | Route/identity/operation đã thử | Không chỉ URL count |
| **Regression test health** | Tests security invariant thực sự chạy | Không tính skipped tests |
| **Mean time to verify** | Thời gian từ patch tới fix verification | Khác time to first patch |

### 26.1. Ví dụ số liệu gây hiểu nhầm

```text
R1: 20 confirmed findings, 20 visible alerts.
R2: 12 visible alerts sau khi suppress 5, tắt 3 rules/files.
Không có bản vá nào.

Sai:
  "8 vulnerabilities fixed."

Đúng:
  20 confirmed findings vẫn có thể còn.
  5 alerts suppressed (cần exception records).
  3 paths/rules lost detection coverage.
  Fixed verified count = 0, nếu chưa có bằng chứng sửa.
```

Trong trường hợp scanner ban đầu có nhiều alerts cho một finding, raw count còn dễ gây nhầm hơn. Dashboard phải map observations sang **stable logical findings**.

## 27. Bài tập thực hành

### Bài 1 — Chọn kết luận đúng

Semgrep lần R1 báo `innerHTML`, R2 không báo vì developer thêm `nosemgrep`; code vẫn dùng `innerHTML` với URL input.

**Câu hỏi:** đã fix chưa? Báo trạng thái nào?

**Đáp án định hướng:** chưa; chỉ SUPPRESSED. Finding phải giữ OPEN/CONFIRMED nếu rủi ro đã xác minh. Suppression cần triage/approval; nên sửa sink và có browser regression.

### Bài 2 — Scan thiếu coverage

CodeQL không còn cảnh báo SQLi, nhưng lần R2 failed Java extractor và bỏ qua module chứa SQL sink.

**Câu hỏi:** có thể FIX_VERIFIED không?

**Đáp án:** không. Mark `INCONCLUSIVE_COVERAGE`/`NOT_OBSERVED`, khôi phục scan, đối chiếu source→sink và regression evidence.

### Bài 3 — Patch đã merge

PR thay concatenated SQL bằng bind parameter. Unit test đạt, staging còn chạy image cũ.

**Câu hỏi:** đánh state ở source và staging ra sao?

**Đáp án:** `FIX_IMPLEMENTED` ở source; staging `PENDING_VERIFICATION`/chưa được fix tại runtime. Cần build/deploy đúng artifact và re-test.

### Bài 4 — BOLA kiểm tra sai token

Test An→B trả `200`, developer nói đó là false positive vì token đang dùng của Bình.

**Yêu cầu:** sửa test setup thế nào để có kết luận tin cậy?

**Gợi ý:** xác minh identity A/B, positive controls, giữ token An khi đổi ID B, đối chiếu policy private/share và dữ liệu response.

### Bài 5 — Mutation trả lỗi

An gọi PATCH doc Bình, server trả `403` nhưng title ở DB đã thay đổi.

**Câu hỏi:** fix verified chưa?

**Đáp án:** chưa; security invariant “DENY có no side effect” bị vi phạm. Sửa guard/transaction/conditional update và test before/after.

### Bài 6 — DAST 0 alert sau logout

ZAP baseline trước tìm IDOR, lần sau 0 alert vì crawler dừng ở `/login`.

**Yêu cầu:** ghi trạng thái coverage và các điều kiện phải kiểm trước closure.

**Gợi ý:** `AUTH_NOT_VERIFIED` và `COVERAGE_GAP`; khôi phục Context/auth, identity smoke, route/role/tenant/fixture, rule/policy và active request evidence.

### Bài 7 — DOM XSS với `textContent`

Một component đã dùng `textContent`, nhưng pattern scanner vẫn báo URL input tới DOM.

**Câu hỏi:** triage thế nào mà không tắt toàn bộ rule?

**Gợi ý:** đối chiếu sink semantics, browser HTML marker, codepath, reviewer; chỉ suppress đúng false-positive path nếu cần.

### Bài 8 — Hai dataflow cùng sink

Tìm kiếm thường và export admin cùng gọi `unsafeQueryHelper`. Developer sửa và test search, chưa test export.

**Câu hỏi:** có thể đóng root cause/những findings nào?

**Gợi ý:** cần xác minh cả hai risk paths; có thể patch helper giải quyết chung nhưng test/coverage riêng. Không đóng export tự động.

### Bài 9 — Không còn lỗi vì chức năng bị xóa

Endpoint cũ bị xóa khỏi router. Nhưng GraphQL resolver mới vẫn gọi legacy service với cùng guard thiếu.

**Câu hỏi:** đã fix chưa?

**Gợi ý:** chưa đầy đủ; risk path chuyển entrypoint. Cần inventory callsites, static/runtimes và test GraphQL tương ứng.

### Bài 10 — Lỗi cấu hình CDN

Controller Spring thêm `nosniff`; origin test PASS, CDN public vẫn trả thiếu trên 502 error page.

**Câu hỏi:** môi trường public có FIX_VERIFIED chưa?

**Gợi ý:** chưa cho error path đó; phải sửa lớp tạo response cuối hoặc policy thực, test qua final origin.

### Bài 11 — Accepted risk không phải FIXED

Một lỗ hổng thật có approval trong 30 ngày và monitoring. Dashboard hiện “0 open vulnerabilities”.

**Yêu cầu:** sửa report cho minh bạch.

**Gợi ý:** OPEN/CONFIRMED cùng `RISK_ACCEPTED`, owner/expiry/controls; gate có thể `PASS_WITH_APPROVED_EXCEPTIONS`, không fixed.

### Bài 12 — Thiết kế verification gate

Hãy chọn 8 trường tối thiểu cho một finding đã sửa và xây pseudocode từ chối closure khi thiếu **scan coverage** hoặc **positive controls**.

**Gợi ý:** finding ID, risk path, fix commit, deployed build, test evidence, scan run/scope, reviewer, verdict; thêm auth/side effects theo loại rủi ro.

### Bài 13 — Regression sau fix

Finding đã được đánh FIX_VERIFIED. Ba tháng sau Semgrep báo lại tại function cũ với source→sink tương đương.

**Câu hỏi:** tạo NEW hay REOPENED?

**Gợi ý:** kiểm stable finding identity và điều kiện rủi ro. Nếu cùng issue logic regresses, `REOPENED` với evidence; nếu code copy ở service khác, có thể new linked finding.

### Bài 14 — Mẫu kiểm thử duy trì năng lực phát hiện

Hãy xây một fixture mã giả có source→sink không an toàn để kiểm Semgrep/CodeQL rule vẫn hoạt động sau upgrade, và fixture mã an toàn có bind parameters. Fixture chỉ ở môi trường test, không triển khai mã lỗi.

**Mục tiêu:** chứng minh scanner có thể **phân biệt** dạng cần báo và dạng đã sửa, không chỉ trả `exit code 0`.

## 28. Checklist trước khi đánh dấu một lỗi “đã sửa”

- [ ] Finding ban đầu đã được xác minh là rủi ro thật hoặc được triage rõ false positive.
- [ ] Đã lưu stable finding ID, risk path và evidence ban đầu.
- [ ] Biết source, propagation, sink và security invariant cần phục hồi.
- [ ] Patch thay code/config gây nguy cơ, không chỉ thay scanner output.
- [ ] Không dùng `nosemgrep`, alert dismissal, exclude hoặc severity downgrade làm bằng chứng fix.
- [ ] Đã kiểm helper/shared service và các callsites/entrypoints liên quan.
- [ ] SAST còn chạy đúng rule, files, parsers, extractors và dataflow models.
- [ ] Scan run có version/ruleset, commit/branch và coverage metadata.
- [ ] Không có file/rule quan trọng bị exclude chỉ để đạt 0 findings.
- [ ] Code review xác nhận bản sửa đúng trust boundary và context.
- [ ] Có regression test chứng minh lỗi đã được loại theo invariant.
- [ ] Test có positive control chứng minh chức năng hợp lệ hoạt động.
- [ ] Test có negative control chứng minh hành vi trái quyền bị chặn.
- [ ] Test thực sự chạy tới handler/resolver/sink, không skipped/short-circuited.
- [ ] Với authorization, principal được xác minh từ server-side auth context.
- [ ] Đã thử same-role cross-owner/cross-tenant và shares hợp lệ nếu trong scope.
- [ ] Với mutation, dữ liệu và side effects được kiểm trước/sau.
- [ ] Với GraphQL, đọc `data`, `errors` và field paths, không chỉ HTTP status.
- [ ] Với XSS, kiểm browser DOM/text contexts và event-driven sources cần thiết.
- [ ] Với SQLi, kiểm parameter binding/identifier allowlists và kết quả DB.
- [ ] Với cấu hình, kiểm final proxy/CDN/browser response, không chỉ source config.
- [ ] ZAP đã được xác minh Context, login, route, method và đối tượng test.
- [ ] Không dùng ZAP 0 alerts làm bằng chứng fix khi scanner mất auth/crawl/import.
- [ ] Đã phân biệt false negative do tool limitations với fix có evidence.
- [ ] Scanner result vẫn còn sau fix được review đúng source→sink, không suppress bừa.
- [ ] Bản build/artifact đã kiểm chứa commit sửa và chạy ở môi trường được tuyên bố.
- [ ] Không coi staging fix verified là production fix nếu chưa có deployment proof.
- [ ] Có reviewer, timestamp, commit, scan run, test case IDs và evidence đã redact.
- [ ] Coverage gaps, failed jobs, stale reports và matcher ambiguity được giữ INCONCLUSIVE.
- [ ] Không auto-close finding vì line number/rule ID/native fingerprint thay đổi.
- [ ] Accepted risk/temporary exception vẫn hiển thị là rủi ro chưa sửa.
- [ ] Suppression/exception còn sót được gỡ hoặc đóng sau verified fix.
- [ ] Có lịch kiểm regression và tiêu chí REOPENED khi lỗi quay lại.
- [ ] Báo cáo tách raw alert count, logical findings, fixed verified và suppressed.
- [ ] Không lưu token, cookie, PII hoặc dữ liệu private nguyên văn trong artifacts.
- [ ] Đã cleanup fixtures và side effects của tests trên môi trường được phép.

**Kết luận:** Muốn nói **“lỗi đã được sửa”**, không đủ để làm cảnh báo biến mất. Đó phải là kết quả của **một thay đổi loại root cause**, **kiểm thử hồi quy có đối chứng**, **scan/coverage tương đương** và **xác minh đúng bản build, user/role/route/field có nguy cơ**. Semgrep, CodeQL và ZAP cung cấp các quan sát bổ trợ; chúng có thể bỏ sót hoặc báo nhầm. Tắt rule, dismiss, giảm severity và suppress chỉ thay **cách xử lý alert**, còn risk acceptance chỉ ghi **quyết định chịu rủi ro còn lại**. Một hệ DevSecOps tốt giữ tách biệt các trạng thái này, đóng finding bằng bằng chứng và đủ khả năng phát hiện nếu vấn đề tái xuất hiện trong CI/CD.

## Tài liệu tham khảo

- [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) — quy trình xác minh, phân loại, khắc phục và theo dõi lỗ hổng.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử động và xác minh evidence.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object authorization, deny by default và test quyền.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries và cách phòng tránh.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding, DOM-safe rendering và sanitizer.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA, BFLA và rủi ro API.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu bảo mật có thể kiểm chứng.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — quy trình phát hiện, khắc phục và xác minh trong SDLC.
- [Semgrep Documentation](https://semgrep.dev/docs/) — findings, suppressions, rule scope, scan output và triage.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/taint tracking, result interpretation và query analysis.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — result identity, locations, fingerprints và baseline state.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Context, authentication, scan modes, alert filters và re-test.
- [Playwright Documentation](https://playwright.dev/docs/intro) và [API Testing](https://playwright.dev/docs/api-testing) — kiểm thử browser/API và regression assertions.

