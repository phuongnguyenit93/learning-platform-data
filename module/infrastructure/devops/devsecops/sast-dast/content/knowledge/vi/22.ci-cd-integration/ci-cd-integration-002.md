# Quét SAST trong pull request và phản hồi gần dòng mã thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **pull request (PR)** là một thời điểm phù hợp để phản hồi SAST và vì sao quét **đủ ngữ cảnh mã** khác với chỉ **báo cáo cảnh báo gần các dòng thay đổi**.
- Xác định đúng **base/head, merge-base, diff hunk, file đổi tên, đường luồng source–sink và baseline** để phân biệt finding mới, tồn đọng hoặc chỉ mới được công cụ nhận biết.
- Thiết kế quy trình dùng **Semgrep, CodeQL** để quét PR, xuất kết quả cấu trúc như **SARIF 2.1.0 khi được hỗ trợ**, rồi đưa cảnh báo đến giao diện code review đúng vị trí.
- Xây phản hồi hữu ích gồm rule, đoạn mã, mức tin cậy, rủi ro, gợi ý sửa, liên kết tới bằng chứng và owner mà không làm rò secrets hoặc gây nhiễu cho reviewer.
- Thiết kế **scan health gate, security policy gate, ngoại lệ có thời hạn, baseline triage**, tránh chặn mọi PR bởi nợ bảo mật cũ hoặc cho qua scanner lỗi.
- Bảo vệ môi trường CI khi phân tích PR không tin cậy, nhất là PR từ fork: quyền token, secrets, sự kiện CI, bước build và việc chạy mã do tác giả PR kiểm soát.
- Thiết lập bài thực hành, đo lường hiệu quả phản hồi, xác minh false positive và liên kết với **DAST (ví dụ OWASP ZAP)** ở staging được phép.

## 1. Pull request là điểm phản hồi sớm của DevSecOps

Trong module **DEVSECOPS_SAST_DAST**, **SAST (Static Application Security Testing)** phân tích mã nguồn, cú pháp, luồng dữ liệu và một số mẫu cấu hình mà **không cần gửi request khai thác tới ứng dụng đang chạy**. Các công cụ như **Semgrep** và **CodeQL** giúp reviewer phát hiện những tình huống có rủi ro trước khi merge. **DAST (Dynamic Application Security Testing)**, ví dụ **OWASP ZAP**, lại đánh giá hành vi của một bản ứng dụng đã deploy trong phạm vi kiểm thử được phê duyệt.

PR là thời điểm lý tưởng để một tác giả sửa lỗi trong chính phần thay đổi họ đang xem. Một phản hồi tốt:

1. Đến sớm, có liên hệ rõ ràng với code mới hoặc đường dữ liệu bị ảnh hưởng.
2. Gắn với vị trí mã đúng **commit và revision**.
3. Nói rõ **giả thuyết bảo mật**, không tự tuyên bố có lỗ hổng đã bị khai thác.
4. Phân biệt **cảnh báo mới do PR**, **backlog đã biết** và **vùng được mở rộng coverage**.
5. Đưa ra hướng khắc phục an toàn và cách kiểm tra, không chỉ một tên rule.
6. Không tạo quá nhiều bình luận trùng nhau hoặc tiết lộ dữ liệu nhạy cảm.
7. Có cơ chế xử lý scanner lỗi, suppression và ngoại lệ một cách minh bạch.

### 1.1. Quy trình lý tưởng từ lúc mở PR đến khi merge

~~~mermaid
flowchart TD
    A[PR mở hoặc được cập nhật] --> B[Xác định base/head, merge-base, commit]
    B --> C[Chuẩn bị công cụ và bộ rule được pin]
    C --> D[Quét mã đủ ngữ cảnh: Semgrep và CodeQL]
    D --> E{Scan health và coverage đạt?}
    E -->|Không| F[FAIL_SCAN / INCONCLUSIVE, báo rõ lý do]
    E -->|Có| G[Chuẩn hóa kết quả theo repo và revision]
    G --> H[So baseline, đổi tên file và các dòng diff]
    H --> I[Phân loại new / backlog / affected / ambiguous]
    I --> J[SARIF/code scanning hoặc phản hồi PR có chọn lọc]
    J --> K[Triage, fix, test và chạy lại trên commit mới]
    K --> L{Chính sách merge}
    L -->|Không đạt| K
    L -->|Đạt| M[Merge và theo dõi release]
~~~

**Phân biệt:** Việc workflow đã chạy thành công **không chứng minh ứng dụng an toàn**. Cũng không phải mọi finding đều do code của PR tạo ra, và một alert không được hiển thị trên diff **không có nghĩa lỗi không tồn tại**.

### 1.2. Hai mục tiêu khác nhau trong một quy trình PR

| Mục tiêu | Câu hỏi | Tư duy kiểm thử |
|---|---|---|
| **Phát hiện** (detection) | Trong mã đang xét có đường dữ liệu, cấu trúc hoặc chính sách nguy hiểm không? | Quét đủ ngữ cảnh cần thiết; không cắt mất các đường gọi liên quan |
| **Phản hồi trên PR** (feedback) | Finding nào liên quan đến thay đổi và reviewer nên xem ở đâu? | Dùng diff, nguồn thay đổi, baseline, metadata rule và khả năng hiển thị annotation |
| **Policy gate** | PR có được merge theo chính sách bảo mật không? | Phân biệt finding đã xác nhận, candidate, backlog, scanner failure và ngoại lệ |
| **Hồi quy sau merge** | Lỗi có còn ở build triển khai hoặc tái xuất hiện không? | Quét nhánh mục tiêu, integration test và DAST phù hợp |

Một phương pháp thường có lợi là **quét phạm vi phân tích đủ rộng nhưng ưu tiên hiển thị findings có liên quan PR**. Có trường hợp quét cục bộ file thay đổi giúp phản hồi nhanh; tuy nhiên không nên coi kết quả đó là tương đương quét toàn repo khi rule cần quan hệ liên file, dependency hoặc context runtime.

## 2. SAST nhìn thấy gì trong một PR?

### 2.1. Các loại phân tích thường gặp

| Loại SAST | Ví dụ | Điều công cụ có thể bỏ sót |
|---|---|---|
| Pattern/AST | Lời gọi API nguy hiểm, hardcoded secret, cấu hình mở | Không nhất thiết có input từ user hoặc đường code reachable |
| Dataflow/taint | Source HTTP → helper → SQL/shell/HTML sink | Mô hình framework chưa đầy đủ; sanitizer hoặc reflection khó theo |
| Rule bảo mật framework | SecurityFilterChain, annotation, handler, template | Policy có thể nằm ở gateway/service hoặc config runtime |
| Data exposure trong code | Logging dữ liệu nhạy cảm, trả response quá rộng | Ngữ cảnh dataset, masking, quyền thực tế chưa biết |
| Dependency/config analysis riêng | Package và cấu hình có nguy cơ | Không tự là phân tích source-code SAST; phạm vi và tool khác |

**Semgrep** thường được dùng với rule matching cú pháp, và có các chế độ phân tích dữ liệu tùy sản phẩm/rule được cấu hình. **CodeQL** sử dụng cơ sở dữ liệu mã và bộ query để truy vấn cấu trúc, lời gọi, control/data flow theo ngôn ngữ. Không có công cụ nào mặc định hiểu toàn bộ business authorization, cấu hình gateway hoặc mọi đường runtime.

### 2.2. Một PR nhỏ vẫn có thể làm phát sinh lỗi ở dòng mã cũ

Giả sử nhánh base đã có một hàm thực hiện query:

~~~java
// File A: repository helper đã tồn tại từ trước.
List<Report> findByUnsafeFilter(String filter) {
    String sql = "SELECT * FROM reports WHERE " + filter;
    return jdbcTemplate.query(sql, rowMapper);
}
~~~

PR thêm controller mới:

~~~java
// File B: dòng code mới từ PR.
@GetMapping("/api/reports/search")
List<Report> search(@RequestParam String filter) {
    return repository.findByUnsafeFilter(filter);
}
~~~

Đây là **ví dụ cố ý không an toàn để minh họa**, không phải code được khuyến nghị. Nếu filter được user điều khiển và helper ghép vào cú pháp SQL, PR có thể tạo đường từ HTTP input tới sink **trên dòng code cũ**.

Một công cụ phân tích đủ luồng có thể chỉ ra:

~~~text
Source: ReportController.java: dòng vừa thêm
   ↓
Call: repository.findByUnsafeFilter(filter)
   ↓
Sink: ReportRepository.java: dòng không nằm trong diff
~~~

Nếu pipeline chỉ giữ findings có **primary location** nằm trên dòng vừa thêm và bỏ mọi kết quả khác, trường hợp này có thể **không xuất hiện trong PR**, dù chính PR mới khiến đường sink nguy hiểm trở nên reachable. Do đó cần xem **source, sink, flow và relation với thay đổi** khi rule có hỗ trợ, không chỉ so số dòng.

### 2.3. Phân tích sai lầm: “chỉ quét file diff là đủ”

Quét chỉ các file đổi có thể:

- Không hiểu helper hoặc sanitizer trong file không đổi.
- Không thấy source và sink nằm hai file khác nhau.
- Bỏ sót cấu hình bảo mật ở gateway/CI/Spring security chain.
- Mất đủ build context cần để CodeQL dựng database chính xác.
- Không phát hiện lỗi tồn tại bị một route mới gọi vào.

Một số rule cú pháp **độc lập từng file** có thể sử dụng diff-scoped scan như tối ưu về thời gian, nhưng phải ghi **độ bao phủ đã giảm**. Với security gate toàn repo, cần có cơ chế quét đầy đủ định kỳ, trên nhánh mục tiêu hoặc theo yêu cầu của từng lớp quy tắc.

### 2.4. Quét đầy đủ không nhất thiết bình luận mọi lỗi cũ

Quét toàn repo giúp không bỏ sót ngữ cảnh, nhưng nếu trả lại hàng trăm cảnh báo cũ vào mỗi PR sẽ tạo **alert fatigue**. Một chính sách thực tế có thể:

- Hiển thị findings **mới được đưa vào hoặc bị ảnh hưởng bởi PR**, có nguồn gốc rõ.
- Giữ **backlog cũ** trong dashboard/ticket của nhóm, không spam vào từng PR.
- Nêu cảnh báo nghiêm trọng tồn đọng có ảnh hưởng trực tiếp tới thay đổi khi cần review.
- Đặt **gate riêng** cho confirmed vulnerabilities đang tác động release, dù chúng không nằm trên dòng đổi.

Không sử dụng một bộ lọc hiển thị PR để xóa bản ghi finding khỏi hệ thống quản trị.

## 3. Xác định chính xác base, head và dòng đã thay đổi

### 3.1. Base, head và merge-base

~~~text
main:    A -- B -- C -- D
              \
feature:       E -- F -- G

Base branch hiện tại: main ở D
PR head: feature ở G
Merge base của D và G: B
Diff PR thường dựa trên B...G, tùy hệ thống/đích so sánh
~~~

**Base branch** là nhánh mục tiêu PR; **head** là nhánh/commit đề xuất merge. **Merge-base** là một tổ tiên chung thích hợp của hai lịch sử commit theo mô hình Git. Khi target branch tiến thêm commit, hoặc PR được rebase, tập dòng diff và kết quả baseline có thể thay đổi.

Hai dấu chấm và ba dấu chấm của Git không có cùng ý nghĩa trong mọi lệnh. Trong ngữ cảnh **git diff BASE...HEAD**, Git thường so sánh **merge-base(BASE,HEAD)** với HEAD; cần kiểm tra mục tiêu cụ thể và hướng diff. Không dùng một kết quả diff từ commit cũ để annotation cho PR đã được force-push cập nhật.

### 3.2. Lệnh Git tham khảo để đọc diff

~~~bash
# Ví dụ chỉ đọc, dùng trong bản checkout test đã có đủ history.
git merge-base origin/main HEAD

# Liệt kê file đổi giữa merge-base và HEAD.
git diff --name-status origin/main...HEAD

# Diff không có nội dung file được hiển thị ở đây.
git diff --unified=0 origin/main...HEAD -- src/main/java/
~~~

Đây là **lệnh minh họa**, không phải script được chạy trong dự án này. Nếu CI checkout dạng shallow history, merge-base có thể không tìm được; cần fetch đủ commit theo chính sách. Việc dùng tên origin/main cũng chỉ hợp lệ khi remote/target thực sự tên đó.

### 3.3. Diff hunk và “dòng mới”

Một hunk dạng:

~~~diff
@@ -20,2 +20,4 @@
 old line
+String input = request.getParameter("filter");
+repository.findByUnsafeFilter(input);
 context line
~~~

Các số ở vùng sau dấu cộng trong header hunk biểu diễn **phạm vi dòng của file sau thay đổi**. Khi hiển thị inline annotation trên PR, nền tảng thường cần mapping từ **source revision** tới vị trí trong diff được hỗ trợ; không phải mọi dòng trong file đều thuộc patch view.

Không thể lấy **số dòng ở base commit** rồi gắn thẳng vào diff tại head. Nếu đã thêm hoặc xóa các đoạn phía trên, cùng source line có thể dịch vị trí đáng kể.

### 3.4. File đổi tên, xóa và generated code

| Thay đổi PR | Nguy cơ khi phản hồi |
|---|---|
| Đổi tên file | Fingerprint dựa path có thể đổi, finding cũ bị coi là mới |
| Di chuyển hàm | Source/sink nằm ở dòng mới; cần identity review |
| Xóa file | Không thể comment trên source location đã bị xóa ở head |
| Đổi file generated | Bản scan có thể ồn; cần xác minh nguồn sinh và chính sách exclusion |
| Thêm route mới gọi helper cũ | Primary location ở file không đổi; diff-only filter dễ bỏ sót |
| Đổi dependency/config | Flow nguy hiểm có thể đổi mà không chỉnh vào dòng sink |
| Rebase/force-push | Comment và snapshot của lần scan trước có thể trở nên stale |

Khi không thể gắn finding vào một dòng PR đáng tin, có thể dùng **PR-level summary hoặc kết quả trong code scanning dashboard** thay vì bịa dòng mã.

## 4. “Finding mới” và “finding nằm gần dòng đổi” không đồng nghĩa

### 4.1. Bốn chiều so sánh

| Câu hỏi | Ý nghĩa |
|---|---|
| Finding lần đầu được scanner thấy? | First-observed theo tool/scope, có thể do rule mới |
| Finding khác baseline có phạm vi tương đương? | New-to-baseline; chưa chắc code PR tạo lỗi |
| Primary location trên diff không? | Có vị trí để comment inline, nhưng chưa chứng minh PR tạo root cause |
| Source/sink/codeflow phụ thuộc thay đổi PR không? | Mối liên hệ kỹ thuật sâu hơn, cần công cụ và review hỗ trợ |

Trong thực hành, nên gắn nhãn riêng: **NEW_CANDIDATE**, **BACKLOG**, **AFFECTED_BY_PR**, **FIRST_SEEN_AFTER_RULE_CHANGE**, **BASELINE_INCOMPARABLE** hoặc **MATCH_AMBIGUOUS**, tùy chính sách nội bộ.

### 4.2. Ví dụ một lỗi cũ nằm ở dòng đổi

PR chỉ đổi tên biến ở dòng có lời gọi nguy hiểm, khiến đoạn code cũ xuất hiện như một dòng cộng mới trong diff. Scanner báo finding ở dòng đó. **Annotation gần dòng mới vẫn hữu ích** vì tác giả đang sửa đoạn mã, nhưng không thể kết luận PR **đã tạo lỗ hổng** nếu lỗi đã tồn tại trước thay đổi.

Ngược lại, PR thêm một API mới gọi tới sink cũ không có trong diff: có thể tạo **đường tấn công mới thật sự**, dù primary location không nằm ở dòng đổi. Đây là lý do phải lưu cả **tính mới về root cause** và **khả năng hiển thị trong PR**.

### 4.3. SAST trên PR không thay thế kiểm tra sau merge

Một công cụ có thể quét head commit độc lập trong khi ứng dụng sau merge là sự kết hợp của head và target branch đã tiến. Nếu thay đổi ở hai nhánh tương tác, kết quả sau merge có thể khác. Tùy nền tảng, CI có thể kiểm tra **merge commit giả lập** hoặc trực tiếp PR head; cần ghi rõ **revision nào đã được quét**.

Sau khi merge, nên có scan trên nhánh mục tiêu/build thực, nhất là khi:

- PR đã được rebase hoặc cherry-pick.
- Có nhiều PR đồng thời thay cùng security policy.
- Dependencies hoặc generated sources thay đổi trong build.
- CodeQL cần build đúng hệ thống build của repository.
- Một lỗi đang được triage theo bản triển khai, không chỉ code đề xuất.

## 5. Tích hợp Semgrep vào vòng phản hồi của PR

### 5.1. Chọn đúng rule và phạm vi

Một pipeline Semgrep cho PR cần được trả lời trước:

| Quyết định | Ví dụ hợp lý | Rủi ro khi bỏ qua |
|---|---|---|
| Bộ rule | Rule Java/Spring, SQL injection, command injection, xử lý dữ liệu nhạy cảm | Nhiều cảnh báo không liên quan hoặc bỏ sót framework |
| Ngôn ngữ | Java, YAML, JavaScript theo repo thực | Quét thiếu thư mục đa ngôn ngữ |
| Thư mục include | Source của service và cấu hình cần kiểm tra | Bỏ sót backend hoặc policy |
| Thư mục exclude | Output sinh ra từ build, vendor đã có policy riêng | Exclude quá rộng có thể che lỗi |
| Chế độ rule | Pattern hoặc taint analysis theo rule được cấu hình | Gán nhầm kết quả pattern thành flow đã chứng minh |
| Ngưỡng tài nguyên | Timeout, bộ nhớ, dung lượng file, số workers | Pipeline chậm hoặc bị kill giữa chừng |
| Dữ liệu kết quả | JSON/SARIF với rule ID, location, severity gốc | Mất đường dẫn và nội dung triage |
| Version | CLI và registry/ruleset được pin, thử nghiệm | Rule thay đổi làm baseline không so được |

Đừng bật một bộ rule rộng không được review rồi đặt tất cả finding thành merge blocker ngay. Nên có **fixture kiểm thử rule**, số liệu false positive và chính sách triage.

### 5.2. Lệnh chạy mẫu cho repository được phép

Giả sử CI job đã cài **một phiên bản Semgrep được pin và kiểm tra**:

~~~bash
# Ví dụ chạy trong checkout của PR; không thực thi trong bài viết.
# p/owasp-top-ten là tên cấu hình minh họa từ registry,
# phải kiểm tra tính khả dụng và phạm vi theo môi trường đang dùng.
semgrep scan --config p/owasp-top-ten \
  --sarif --output semgrep-pr.sarif .
~~~

Semgrep CLI có thể cung cấp các tùy chọn khác để chọn rule, đặt ngưỡng lỗi hoặc phục vụ sản phẩm CI tích hợp; chúng có thể thay đổi theo phiên bản. **Đừng giả định** các mode có cùng quy tắc exit code hoặc so baseline. Với một pipeline dùng trực tiếp Semgrep CLI, cần quản lý hai kết quả tách biệt:

- **Lần quét kỹ thuật có hoàn tất không?** Có parse rule, đọc file và sinh báo cáo như mong đợi không?
- **Có finding vượt chính sách không?** Kết quả đó được xem là candidate hay đã xác minh và liên quan PR tới đâu?

Một exit code khác 0 có thể phát sinh vì lỗi scan hoặc vì mode cấu hình trả khác 0 khi có finding. Nếu pipeline gộp hai lý do, nó sẽ khó phân biệt **FAIL_SCAN** với **FAIL_SECURITY_POLICY**.

### 5.3. Quy tắc custom cho mã Java: ví dụ review-only

Giả sử muốn tìm nơi code Java ghép chuỗi vào một câu SQL gửi qua JDBC:

~~~yaml
rules:
  - id: training.java.jdbc-concat-review
    languages: [java]
    severity: WARNING
    message: >-
      Rà soát giá trị ghép vào câu SQL;
      xác minh nguồn dữ liệu, query binding và reachability.
    patterns:
      - pattern: $JDBC.query($BASE + $INPUT, ...)
~~~

Rule này có mục tiêu **gợi ý review cú pháp**, không chứng minh $INPUT do người dùng kiểm soát. Nó có thể bỏ sót những cách viết truy vấn khác, và cần thử parser/matching với đúng phiên bản Semgrep. Dữ liệu động được đưa vào một phương thức query cũng **không tự chứng minh SQL injection** nếu query cuối dùng cơ chế binding phù hợp; cần đọc logic thật.

Ví dụ một phản hồi sai:

~~~text
CRITICAL: SQL injection confirmed; block release immediately!
~~~

Phản hồi tốt hơn ở giai đoạn candidate:

~~~text
Rule: training.java.jdbc-concat-review
Vị trí: src/main/java/example/ReportRepository.java:48
Quan sát: Có biểu thức ghép chuỗi ở lời gọi JDBC.
Cần kiểm tra: $INPUT có đến từ request không, có được
truyền như tham số dữ liệu an toàn không, có đường
thực thi nào đi qua sink này không?
Ưu tiên: NEEDS_REVIEW; chưa xác minh runtime.
~~~

Để phản hồi tốt hơn, tổ chức có thể bổ sung rule taint với nguồn/sink/sanitizer phù hợp Java/Spring; không được tự coi một pattern đơn lẻ có chất lượng tương đương.

### 5.4. Những cảnh báo cần đặt ngữ cảnh trước khi comment

Giả sử code cũ có hàm executeUnsafe(...), PR thêm một dòng gọi tới đó. Semgrep pattern chỉ tìm lời gọi executeUnsafe trên dòng mới, nhưng chưa biết dữ liệu vào có được kiểm soát:

1. Gắn finding với đúng file/commit/head.
2. Đọc ngữ cảnh lời gọi và mức tin cậy của đối số.
3. Kiểm tra chính sách phân quyền hoặc validation áp dụng trước đó.
4. Xác minh rule đang cảnh báo **mẫu cần review**, không phải chứng cứ exploit.
5. Đưa hành động cụ thể: parameterization, allowlist, API an toàn, test bổ sung.

Nếu rule gây báo sai thường xuyên, cải tiến rule hoặc thêm ngữ cảnh và kiểm thử fixture. Không nên tắt cả bộ rule chỉ vì một lần PR có nhiều alert.

## 6. Tích hợp CodeQL: cơ sở dữ liệu mã, query và kết quả

### 6.1. CodeQL không chỉ là “grep đoạn thay đổi”

CodeQL thường cần trích xuất một **code database** từ source/build và thực hiện query trên database đó. Với Java/Kotlin, chất lượng thông tin phụ thuộc chế độ xây database, cấu hình build và cách code được trích xuất.

Một pipeline có thể dùng CodeQL CLI, một action chính thức được phiên bản hóa, hoặc tích hợp của nền tảng code scanning. Các bước khái niệm:

~~~text
Checkout source đã chọn theo chính sách CI
        ↓
Khởi tạo CodeQL database/extractor
        ↓
Thực hiện build nếu quy trình phân tích yêu cầu
        ↓
Chạy security queries được chọn
        ↓
Xuất SARIF 2.1.0 hoặc định dạng được consumer hỗ trợ
        ↓
Xác minh run, context và source paths
        ↓
Phản hồi và so baseline theo PR
~~~

**Điểm quan trọng:** Nếu database chỉ chứa một module, query không thể cho bảo đảm về những module không được trích xuất. Với các repo nhiều ngôn ngữ hoặc project có generated code, phải kiểm tra cả expected language, file count và build status.

### 6.2. Lệnh CLI tham khảo

~~~bash
# Cú pháp minh họa cho dự án Java; phải thay build command
# và query suite theo repository, pin phiên bản CodeQL CLI.
codeql database create codeql-db \
  --language=java-kotlin \
  --command="mvn -DskipTests package"

codeql database analyze codeql-db codeql/java-queries \
  --format=sarifv2.1.0 \
  --output=codeql-pr.sarif
~~~

Lệnh trên **không được thực thi ở đây** và không bảo đảm phù hợp mọi loại project. Một số dự án dùng build Gradle, các chế độ build tự động/none hoặc khác ở môi trường CI. Cần xác nhận lại tham số CLI, bộ query và cách pin dependency ở phiên bản đang sử dụng.

Nếu chạy CodeQL trên PR đến từ fork **không tin cậy**, bước build có thể thực thi script, plugin, test hoặc lệnh do nội dung PR chi phối. Vì vậy phải kiểm soát secrets/permissions, không coi build chỉ là thao tác đọc source. Phần an toàn này sẽ được phân tích riêng bên dưới.

### 6.3. Kết quả primary location và đường taint

Ví dụ một finding có source ở controller mới và sink ở service cũ:

~~~text
ReportController.java:24   <- source mới ở PR
ReportService.java:81      <- propagation
ReportRepository.java:43   <- sink cũ
~~~

CodeQL query dataflow có thể cung cấp **codeFlows** khi được mô hình hóa và exporter hỗ trợ. Giao diện code scanning có thể hiển thị flow dưới dạng các bước truy vết thay vì một bình luận inline ở dòng vừa thêm.

Nếu primary location ở sink cũ, có thể xảy ra:

- Finding mới so với baseline nhưng **không nằm trên dòng diff**.
- Cần cung cấp comment ở **dòng controller được thay đổi**, nếu xác định được relation và nền tảng hỗ trợ.
- Nếu không, xuất **PR summary** kèm đường flow và link tới finding thay vì tạo vị trí giả.

**Không tự sửa primaryLocation trong SARIF thành một dòng tùy ý chỉ để bắt UI hiển thị comment.** Điều đó làm mất nguồn gốc kết quả và gây nhầm lẫn cho người sửa.

### 6.4. Cảnh báo nhiều source/sink cần xử lý riêng

Nếu một sink nhận dữ liệu từ hai source khác nhau, có thể có hai findings hợp lệ ở cùng vị trí sink. Không chỉ dùng **file + dòng** để deduplicate. Cần xem rule semantics, flow endpoints và thuật toán fingerprint của producer.

Khi CodeQL query pack được cập nhật, một result mới có thể là **FIRST_OBSERVED_AFTER_RULE_CHANGE**, không nhất thiết PR vừa tạo ra lỗi. Khi truy vấn biến mất khỏi pack, không có result không đồng nghĩa vấn đề đã được sửa.

## 7. SARIF và phản hồi gần dòng mã

### 7.1. Dữ liệu cần có để ánh xạ finding về PR

**SARIF (Static Analysis Results Interchange Format)** phiên bản 2.1.0 có các thành phần thường gặp:

| Trường | Mục đích với PR |
|---|---|
| runs[].tool.driver | Tên/version công cụ phát hiện |
| rules[] | Mô tả rule, tài liệu, metadata |
| results[].ruleId | Rule gắn với từng finding |
| results[].message | Thông điệp gửi reviewer |
| results[].level | Mức thông báo, không tự bằng severity nghiệp vụ |
| results[].locations | File/line/column của vị trí chính |
| results[].codeFlows | Source→sink khi producer cung cấp |
| partialFingerprints/fingerprints | Hỗ trợ nhận diện qua các scan theo thuật toán producer |
| properties | Metadata riêng khi exporter/consumer chấp nhận |

SARIF là **dữ liệu trao đổi**, không phải bộ quét. Một file SARIF parse được chưa đủ chứng minh findings đã được kiểm chứng hoặc sẽ xuất hiện đúng trong giao diện PR.

### 7.2. Ví dụ SARIF rút gọn

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "training.java.jdbc-concat-review",
              "shortDescription": {
                "text": "Review SQL string concatenation"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "training.java.jdbc-concat-review",
          "level": "warning",
          "message": {
            "text": "Review potentially unsafe SQL string construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/ReportRepository.java"
                },
                "region": {
                  "startLine": 48,
                  "startColumn": 9
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

**ExampleSAST** là công cụ giả định; đoạn trên không phải kết quả do Semgrep/CodeQL thật tạo. Khi ingest:

- Cần biết repo root, revision và tệp thực sự chứa vị trí 48:9.
- Không tự suy result thuộc diff chỉ vì file đó được thay đổi ở một chỗ khác.
- Không tự gán SARIF level warning thành mức rủi ro HIGH đã xác nhận.
- Không có codeFlows thì không được tưởng tượng một đường source–sink.
- Không có fingerprint thì cần phương pháp identity/baseline phù hợp, không đếm số dòng làm issue ID duy nhất.

### 7.3. Khi nào cảnh báo xuất hiện “gần dòng thay đổi”?

Giao diện code review có thể hiển thị:

- **Inline annotation** đúng dòng mới trên diff, khi nền tảng hỗ trợ và vị trí map hợp lệ.
- **Code scanning alert** gắn với file/dòng trong repository, với link từ PR.
- **PR status/check** báo số findings và link kết quả chi tiết.
- **Summary comment/check-run** chỉ nêu các issue cần chú ý, có đường dẫn tới code.

Không bảo đảm consumer sẽ comment trực tiếp vào mọi dòng chỉ vì SARIF có physicalLocation. Khả năng hiển thị phụ thuộc **quyền nền tảng, product tier, commit, base/head, file mapping, category và quy tắc PR annotation**.

### 7.4. Tránh bịa vị trí và tạo comment trùng

Khi primary location không nằm trên dòng diff:

1. Giữ **primary location gốc** của producer.
2. Nếu flow đi qua dòng đổi, có thể nêu **related changed location** trong bản ghi triage được thiết kế rõ.
3. Chỉ comment inline nếu comment đó **thực sự liên quan dòng đó** và API platform cho phép.
4. Nếu không đủ chắc, chọn **summary/check** với link tới kết quả gốc.

Mỗi lần PR push commit mới không nên tạo thêm hàng loạt bình luận y hệt. Dùng stable finding identity hoặc hệ thống code scanning có cơ chế cập nhật/check-run để đánh dấu kết quả của **commit hiện tại**. Bình luận cũ phải được nhận biết là stale khi commit/path đã thay đổi.

## 8. Kiến trúc workflow CI cho pull request

### 8.1. Các thành phần chức năng

~~~text
PR event
  |
  +--> Job thu nhận revision, base/head, scope (đặc quyền thấp)
  |
  +--> Job Semgrep (đọc mã, xuất raw/SARIF)
  |
  +--> Job CodeQL (trích xuất/build nếu cần, xuất SARIF)
  |
  +--> Job kiểm tra tính hợp lệ kết quả và scan health
  |
  +--> Job so baseline + đánh dấu new/backlog/affected
  |
  +--> Job xuất findings/check summary tới PR
  |
  +--> Merge gate theo policy + owner/exception
~~~

Không nhất thiết phải có từng job riêng. Một pipeline nhỏ có thể gộp các bước để tiết kiệm thời gian, nhưng về **logic** cần giữ riêng provenance, scan health, phát hiện và quyết định policy.

### 8.2. Blueprint pipeline trung lập nền tảng

~~~yaml
# Mô hình khái niệm, KHÔNG phải file thực thi của GitHub/GitLab/Jenkins.
workflow: pull-request-sast
trigger: [pull_request_open, pull_request_update]
inputs:
  target_branch: "main"
  source_revision: "<PR_HEAD_COMMIT>"
  baseline_revision: "<TRUSTED_BASELINE_COMMIT>"
  repository: "example/reports-api"
scan:
  - tool: Semgrep
    tool_version: "<PINNED_AND_TESTED_VERSION>"
    ruleset: "security-rules-r4"
    scope: "source + relevant configuration"
    output: "semgrep-pr.sarif"
  - tool: CodeQL
    tool_version: "<PINNED_AND_TESTED_VERSION>"
    query_suite: "security-queries-r4"
    build_profile: "java-pr-analysis"
    output: "codeql-pr.sarif"
validation:
  verify_json: true
  verify_sarif_21_schema: true
  verify_source_revision: true
  verify_scan_completeness: true
  preserve_tool_errors: true
comparison:
  baseline_requires_compatible_scope: true
  evaluate_renamed_files: true
  evaluate_changed_line_relations: true
feedback:
  inline_when_location_is_valid: true
  fallback_to_summary: true
  include_rule_and_fix_guidance: true
gate:
  invalid_scan_is_not_pass: true
  evaluate_new_confirmed_findings: true
  honor_approved_temporary_exceptions: true
privacy:
  read_only_scan_identity: true
  redact_secrets: true
  restrict_raw_artifacts: true
~~~

Blueprint này chỉ mô tả **mục tiêu**. Không có schema CI phổ quát cho những trường trên; để chạy thực tế, phải chuyển chúng sang cú pháp của nền tảng và pin đúng các action/container/CLI đã được phê duyệt.

### 8.3. Ví dụ cấu trúc workflow GitHub Actions, có placeholder

Một ví dụ giúp nhận diện ranh giới giữa công việc quét và công việc upload:

~~~yaml
# MẪU SƯỜN CHƯA THỂ CHẠY NGUYÊN TRẠNG:
# Cần thay mọi PINNED_* bằng commit/action hoặc tool đã được duyệt,
# thiết lập scanner trong runner, kiểm tra yêu cầu code scanning của repo.
name: PR SAST review
on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  scan-semgrep:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout PR revision
        uses: actions/checkout@PINNED_REVIEWED_COMMIT
        with:
          persist-credentials: false

      - name: Install approved Semgrep
        run: echo "Replace with a pinned, approved tool installation"

      - name: Run SAST
        run: |
          semgrep scan --config p/owasp-top-ten \
            --sarif --output semgrep-pr.sarif .

      - name: Validate scan output
        run: |
          test -s semgrep-pr.sarif
          jq -e '.version == "2.1.0" and
            (.runs | type == "array")' semgrep-pr.sarif
~~~

**Không đưa nguyên workflow trên vào production:** actions/checkout@PINNED_REVIEWED_COMMIT chỉ là placeholder, bước cài Semgrep chưa thực hiện và quy trình scan chưa có đủ handling các nhánh lỗi/gating. Mẫu chỉ minh họa cách **trigger PR, dùng quyền đọc và tạo artifact kiểm tra được**.

Tùy phiên bản và cấu hình, trường on và cú pháp event thuộc GitHub Actions; với GitLab CI/Jenkins phải dùng hợp đồng tương ứng. Không coi workflow này là bài kiểm thử production đã được thực hiện.

### 8.4. Quản lý checkout, cache và snapshot

Một PR có thể được update trong lúc scanner đang chạy. Để tránh kết quả stale:

1. Ghi **SHA của source revision được quét** vào manifest ngay đầu job.
2. Xác nhận SARIF/annotation đang gắn với **SHA đó**, không phải tên nhánh đang chuyển động.
3. Hủy hoặc đánh dấu stale những run cũ theo chiến lược concurrency của CI.
4. Nếu dùng dependency cache, dùng cache key có ràng buộc đáng tin; không để cache chứa output do fork không tin cậy ghi được rồi được chạy với đặc quyền cao.
5. Khi PR rebase hoặc target branch đổi, tái tạo diff/baseline và kiểm tra compatibility.
6. Lưu merge-base chính xác nếu dùng để so source code; không thay bằng commit đầu PR trong mọi trường hợp.

Một check pass cho commit c100 **không tự pass** cho commit c101 mới push. Branch protection cần yêu cầu **check hợp lệ ở revision hiện tại** theo tính năng nền tảng.

### 8.5. Không phải mọi repository đều nên quét theo cùng chu kỳ

| Loại thay đổi | Chiến lược gợi ý |
|---|---|
| PR chỉ sửa tài liệu | Có thể bỏ qua tool cần build nặng nếu path policy xác định và không ảnh hưởng cấu hình bảo mật |
| PR đổi Java/Spring service | Semgrep + CodeQL theo scope đủ, ưu tiên feedback code |
| PR đổi security policy, CI, ingress | Quét rule cấu hình và review trust boundary, không chỉ source Java |
| PR đổi dependency/build script | Cần chú ý nguồn cung ứng và rủi ro bước build trong CI |
| PR đổi generated code | Review nguồn sinh; không tự exclude mọi mã có thể thực thi |
| PR lớn/refactor đa module | Quét liên module đầy đủ hoặc dùng build profile đủ scope |

Không được tối ưu cho tốc độ bằng cách bỏ qua **mọi** kiểm tra khi PR chỉ thay file YAML: YAML có thể chứa security policy, workflow token permissions hoặc cấu hình Actuator/ingress.

## 9. Bảo vệ môi trường CI khỏi PR không tin cậy

### 9.1. Mã nguồn trong PR có thể là dữ liệu không tin cậy

Đặc biệt với PR từ fork hoặc người chưa được cấp quyền, nội dung checkout có thể chứa:

- Code thực thi khi build, annotation processor, script setup, plugin hoặc test.
- Tệp cấu hình của scanner hoặc lệnh shell bị thay đổi.
- Dependencies, hook, package script có tác động bên ngoài.
- Nội dung cố làm lộ environment variables, credentials hoặc token.
- File path hoặc message không an toàn khi được đưa vào shell command.

**SAST không phải lúc nào chỉ “đọc file”.** Semgrep ở một số chế độ có thể đọc rules/config ngoài và CodeQL có thể cần thực hiện build; các bước CI khác có thể chạy code PR trực tiếp.

### 9.2. Quy tắc quyền tối thiểu

| Thành phần | Chính sách gợi ý |
|---|---|
| Job quét PR không tin cậy | Token quyền đọc cần thiết; không có secrets production |
| Checkout | Không giữ credential trong workspace nếu không cần |
| Runner | Cô lập, ngắn hạn, không dùng máy có đặc quyền nội bộ rộng |
| Build | Không cấp cloud credentials, deployment tokens hoặc quyền sửa repository |
| Artifact | Không tự coi đầu ra từ PR không tin cậy là dữ liệu an toàn để thực thi |
| Job bình luận/ingest | Dùng quyền phù hợp từ trusted context, kiểm tra input và provenance |
| Network | Giới hạn egress nếu hạ tầng cho phép; không nối thẳng vào mạng production |
| Cache | Không dùng cache không tin cậy làm nguồn script cho privileged job |

Nếu workflow cần quyền upload SARIF vào code scanning hoặc đăng comment, **quyền đó có thể khác nhau theo event/fork và nền tảng**. Không cấp quyền ghi tràn lan cho toàn workflow chỉ để làm một bước nhỏ.

### 9.3. Cảnh báo đặc biệt về pull_request_target

Trong GitHub Actions, sự kiện **pull_request_target** chạy trong ngữ cảnh của nhánh mục tiêu và có đặc điểm quyền khác với **pull_request**. Một mẫu nguy hiểm là:

~~~text
Privileged PR-target workflow
   + Checkout nội dung head của fork không tin cậy
   + Chạy build/npm install/script từ fork
   + Có secret hoặc write-token trong job
   = Ranh giới tin cậy bị phá vỡ
~~~

Không chuyển mọi job sang pull_request_target chỉ để khắc phục giới hạn upload/bình luận của PR từ fork. Nếu cần **tách một job đặc quyền xử lý kết quả**, thiết kế trust boundary rõ: job quét không có secret; job tin cậy chỉ đọc/kiểm tra cấu trúc báo cáo, xác minh nguồn và **không thực thi mã/script/artifact do PR tạo ra**.

Một workflow_run/job tiếp nhận artifact từ workflow không tin cậy cũng có thể tạo đường vượt quyền nếu giải nén không kiểm soát đường dẫn, thực thi script hoặc tin trực tiếp metadata trong artifact. Cần validation và giới hạn quyền ở mọi bước.

### 9.4. Rule/config được lấy từ đâu?

Nếu PR có thể sửa file rule của Semgrep hoặc config CI, nó có thể làm giảm coverage hoặc vô hiệu hóa rule mà dashboard vẫn báo “0 finding”.

Thiết kế tốt cần:

- Pin phiên bản tool/ruleset hoặc lấy policy quan trọng từ **nguồn tin cậy** phù hợp.
- Đặt review bắt buộc cho thay đổi rule, include/exclude, security workflow và tool install.
- Ghi hash/version ruleset trong manifest scan để so baseline.
- Tách kiểm tra **rule file có hợp lệ** và **rule thực sự chạy**.
- Có những fixture tự tạo finding để phát hiện việc scanner bị tắt hoặc mất coverage.

Không xem một tệp rule nằm trong nhánh PR là bằng chứng chắc chắn rằng bộ rule đã được chủ bảo mật phê duyệt.

### 9.5. Chống lộ secrets trong thông báo và log

Một warning có thể chứa giá trị literal của code, URL, tên file hoặc HTTP evidence. Khi xuất SARIF hoặc gửi comment:

- Không in giá trị token, mật khẩu, private key, secret hardcoded.
- Che hoặc loại code snippet chứa dữ liệu nhạy cảm khi xuất sang bề mặt nhiều người xem.
- Không tự đính kèm raw request/response private từ ZAP vào PR công khai.
- Giới hạn artifact permission và retention; cân nhắc environment/sensitivity của kho lưu.
- Không dùng một URL chứa credential làm liên kết nguồn.
- Không echo toàn bộ môi trường CI để debug scanner failure.

Nếu gặp secret thật, thực hiện quy trình ứng phó/rotation phù hợp thay vì tăng thêm các bản sao của secret vào ticket, log và report.

## 10. So baseline và phân loại finding trước khi gửi feedback

### 10.1. Một baseline so sánh tốt cần gì?

~~~yaml
# Ví dụ manifest nội bộ, KHÔNG phải schema của tool.
baseline_id: "base-main-c100"
repository: "example/reports-api"
source_revision: "c100-example"
branch: "main"
scanner:
  tool: "CodeQL"
  version: "<PINNED_VERSION>"
  query_pack_version: "r4"
scope:
  language: [java]
  include: [src/main/java]
  exclude: [generated]
run_health:
  completed: true
  database_build_complete: true
~~~

Kết quả scan hiện tại phải được đối chiếu với baseline có **cùng loại rule, phạm vi và nguồn code tương thích**. Một lỗi đầu tiên được thấy sau khi bật rule mới nên được ghi **FIRST_OBSERVED_AFTER_RULE_CHANGE**, không tự gọi lỗi do PR vừa tạo.

### 10.2. Identity cho một source alert

Đối với SAST, ứng viên identity có thể gồm:

~~~text
repo + rule semantics + normalized source location
    + primary sink / code flow identity + producer fingerprint
~~~

**Không chỉ dùng file + line** vì thêm dòng hoặc di chuyển file có thể đổi tọa độ. Không dùng severity, thời gian scan hay tên PR làm thành phần cốt lõi của issue identity; chúng dễ đổi mà root cause không đổi.

Nếu producer cung cấp fingerprint hoặc partialFingerprints, có thể dùng chúng kèm kiểm tra collision/độ ổn định. Không giả định hai công cụ cùng dùng cùng thuật toán hoặc một fingerprint tồn tại qua mọi refactor.

### 10.3. Quy tắc phân loại thực tế

| Kết quả so sánh | Nhãn và hành động |
|---|---|
| Finding trong baseline và vẫn còn, cùng root cause | BACKLOG / OBSERVED_AGAIN |
| Không có finding tương đương, scan cùng scope/rule và PR tạo code path mới | NEW_CANDIDATE; xác minh nguyên nhân |
| Result ở file được đổi tên, flow không đổi | IDENTITY_REVIEW; có thể backlog tiếp tục |
| Rule pack mới vừa phát hiện code cũ | FIRST_OBSERVED_AFTER_RULE_CHANGE; triage nợ hiện hữu |
| Primary location ở file cũ nhưng source từ dòng mới | AFFECTED_BY_PR, có thể cần review khẩn |
| Đã FIXED_VERIFIED rồi xuất hiện lại sau thay đổi | REOPEN_PENDING_REVIEW, xác minh regression |
| Scanner bỏ sót module hoặc lỗi build | OUT_OF_COVERAGE / RUN_PARTIAL, không tự đóng |
| Không xác định được identity do thay cấu trúc | MATCH_AMBIGUOUS; cần review, không gộp |

Không tự chuyển finding **NOT_OBSERVED** thành **FIXED_VERIFIED** chỉ vì run mới không có result. Cần bằng chứng bản sửa, quét đủ phạm vi và test hồi quy.

### 10.4. Bộ lọc cho người review phải có lý do

Một policy xuất feedback có thể ưu tiên:

1. Finding mới **trên dòng diff** với confidence/risk đáng chú ý.
2. Finding mới do **luồng dữ liệu mới**, primary location ở mã cũ.
3. Finding từng được xác nhận đã sửa nhưng PR đưa trở lại.
4. Finding backlog đang chặn release theo policy, nếu thay đổi PR tương tác với nó.
5. Bản ghi cần review do rule/scope thay đổi nhưng không đủ chứng minh PR tạo lỗ hổng.

Mỗi item nên có **why-shown**: trên diff, trong flow bị ảnh hưởng, reintroduced, hay ảnh hưởng release policy. Tránh tạo cảm giác rằng tất cả cảnh báo hiển thị trên PR đều do tác giả PR gây ra.

### 10.5. Trường hợp PR chỉ “chạm” vào sink

Một thay đổi chỉ format/refactor làm primary location nằm trên hunk mới, nhưng source và sink vẫn tồn tại trước đó. Nếu base scan đầy đủ đã có finding giống hệt:

~~~text
Relation to PR: touched-location
Issue lifecycle: backlog-open
Created by PR: not established
Suggested action: fix if feasible, or link existing owner/ticket
~~~

Đây là phản hồi hữu ích mà không quy trách nhiệm sai. Mức gate tùy policy: có tổ chức yêu cầu “boy scout rule” cho file đã chạm, có tổ chức phân tách nợ cũ; cần ghi rõ thay vì tùy ý cho qua hoặc chặn tất cả.

## 11. Thiết kế phản hồi có thể hành động ngay trong code review

### 11.1. Một comment bảo mật tốt trả lời năm câu hỏi

1. **Ở đâu?** File, dòng và phiên bản được quét.
2. **Vấn đề gì?** Rule phát hiện cấu trúc/luồng nào.
3. **Vì sao liên quan PR?** Dòng diff, source mới, sink bị ảnh hưởng hay hồi quy.
4. **Cần xác minh điều gì?** Reachability, quyền, sanitizer, độ tin cậy hoặc ngữ cảnh runtime.
5. **Sửa thế nào?** Giải pháp mẫu, kiểm thử hồi quy, liên kết rule hoặc ticket có quyền xem.

Ví dụ comment **kém hữu ích**:

~~~text
HIGH VULNERABILITY! Fix immediately!
Rule: java-sql-concat
~~~

Comment **có thể hành động** hơn:

~~~text
SAST / NEEDS_REVIEW
Rule: training.java.jdbc-concat-review
Vị trí: src/main/java/example/ReportRepository.java:48
Liên quan PR: Controller mới truyền filter từ request tới helper này.

Quan sát:
  Giá trị filter có thể tham gia biểu thức ghép SQL.
Chưa xác minh:
  Đường gọi có thật trong bản deploy và input có được chuẩn hóa không?
Đề xuất:
  Xem việc dùng tham số ràng buộc thay vì ghép cấu trúc SQL;
  bổ sung test với dữ liệu tổng hợp và kiểm tra tenant scope.
Nguồn:
  Báo cáo CodeQL/Semgrep được phân quyền, commit c120.
~~~

Không nên đưa payload nhạy cảm, token/PII hoặc nội dung source riêng không cần thiết vào comment. Nếu finding chưa được xác nhận, dùng **candidate/needs review**, không tự ghi “lỗ hổng đã khai thác”.

### 11.2. Kết quả inline và summary nên bổ sung nhau

| Hình thức | Khi dùng | Hạn chế |
|---|---|---|
| Inline comment | Có vị trí chính xác trên hunk hiện tại, hành động sửa rõ | Có thể ồn hoặc stale sau rebase |
| Code scanning annotation | Producer/consumer map được SARIF về file/line | Phụ thuộc nền tảng, quyền và source path |
| Check-run summary | Nhiều findings hoặc primary location ngoài diff | Ít trực quan hơn comment trên code |
| Dashboard/ticket | Backlog cũ, correlation và owner/SLA | Không tự hiện cạnh dòng PR |
| Security review blocking status | Finding vượt policy merge | Phải có lý do và quy trình ngoại lệ |

Một pipeline tốt **không nhất thiết phải bình luận trên mọi finding**. Nếu CodeQL report một flow ở sink cũ, hãy giữ code scanning result và cung cấp **liên kết cùng phần giải thích** trong PR; khi có mapping an toàn tới dòng source mới mới xem xét inline feedback.

### 11.3. Cấu trúc dữ liệu phản hồi chuẩn hóa

~~~yaml
# Bản ghi nội bộ minh họa, không phải schema SARIF/GitHub Checks.
finding_id: "FND-PR-EXAMPLE-17"
producer: "CodeQL"
source_rule_id: "lab.java.sql-flow"
repository: "example/reports-api"
revision: "c120-example"
source_location:
  file: "src/main/java/example/ReportRepository.java"
  line: 48
change_relation:
  type: "FLOW_TOUCHES_CHANGED_LINE"
  changed_file: "src/main/java/example/ReportController.java"
  changed_line: 24
baseline_classification: "NEW_CANDIDATE"
triage_status: "NEEDS_REVIEW"
priority: null
owner: "team-reports"
feedback:
  surface: "PR_SUMMARY_WITH_SOURCE_LINK"
  body: "Review request input reaching SQL construction."
  suggested_fix: "Use a bound parameter and add a regression test."
evidence_ref: "restricted-artifact://scan-17"
~~~

Mọi URL/ID chỉ là fixture. Tệp trên là mô hình bản ghi **trước khi render**, không phải YAML mà nền tảng sẽ tự nhận để tạo comment. Trường changed_line chỉ nên có khi mối quan hệ của flow được kiểm chứng; không bịa vị trí để ép tạo inline annotation.

### 11.4. Đề xuất sửa phải giữ chức năng và policy

Với truy vấn Java, gợi ý kiểu:

~~~java
// Hướng minh họa: binding tham số dữ liệu, không nối input vào cú pháp SQL.
String sql = "SELECT * FROM reports WHERE title LIKE ?";
String pattern = "%" + requestedText + "%";
return jdbcTemplate.query(sql, reportMapper, pattern);
~~~

Đoạn này không tự giải quyết mọi yêu cầu: wildcard trong LIKE cần xử lý nếu nghiệp vụ cần tìm literal, query phải có điều kiện tenant/owner nếu tài nguyên private, và phải có test xác nhận behavior mong đợi.

Với finding authentication/authorization, “sửa bằng cách ẩn nút UI” là **không đủ**. Comment nên hướng về backend policy và kiểm thử actor/action/object.

### 11.5. Chống spam và giữ phản hồi đúng commit

Những quy tắc nên có:

- Mỗi finding identity có tối đa một comment đang hoạt động theo chính sách.
- Comment được gắn scan ID, head SHA, tool/ruleset và đường dẫn nguồn.
- Khi PR cập nhật, giữ link tới kết quả hiện tại; đánh dấu summary cũ là stale.
- Một alert lặp qua hai công cụ có thể **correlate** trong phần giải thích nhưng vẫn giữ nguồn gốc riêng.
- Nếu suppression hoặc triage đổi, cập nhật trạng thái thay vì thêm comment y hệt.
- Không xóa toàn bộ lịch sử khi comment bị resolve; lưu evidence/decision trong kho bảo mật.
- Cho reviewer đường phản hồi **“cần thêm bằng chứng” hoặc “đề nghị false positive”** với lý do.

Đôi khi phản hồi chậm nhưng chính xác và ít ồn có giá trị hơn nhiều comment được tạo ngay nhưng sai vị trí. Cần đo cả latency, tỷ lệ false positive và mức sử dụng thực tế, không chỉ số comment.

## 12. Chính sách merge gate: scan health khác rủi ro

### 12.1. Hai loại gate riêng

**Scan health gate** đánh giá khả năng tin cậy của lần quét:

~~~text
Tool installed and pinned?
Rules parsed and expected rules loaded?
Expected languages/files/modules scanned?
Database build/extraction complete?
SARIF/native report structurally valid?
Results associated with correct revision?
Scan timeouts/crashes handled?
~~~

Nếu thiếu các điều kiện đó, kết quả nên **FAIL_SCAN**, **BLOCKED** hoặc **INCONCLUSIVE**, không phải “PR an toàn vì 0 finding”.

**Security policy gate** đánh giá những vấn đề đã được quan sát và triage:

~~~text
New confirmed vulnerability over threshold?
Known confirmed high-risk backlog affecting release?
Reintroduced issue after a verified fix?
Risk exception approved, scoped and still valid?
Finding uncertain enough to require a human security review?
~~~

Không tự coi SARIF level error hoặc Semgrep severity là **confirmed critical**. Cần biết định nghĩa rule, confidence, impact và ngữ cảnh repo.

### 12.2. Ma trận gate minh họa

| Tình trạng | Trạng thái gợi ý | Quyết định |
|---|---|---|
| Scanner không chạy hoặc không phân tích module dự kiến | FAIL_SCAN | Chặn việc coi check đã đạt, khắc phục pipeline |
| SARIF sai schema/file path | FAIL_INGEST | Sửa exporter và rerun |
| Một pattern SAST mới nhưng chưa được review | NEEDS_REVIEW | Theo policy: cảnh báo hoặc yêu cầu triage |
| Lỗ hổng mới do PR tạo ra đã xác nhận và vượt ngưỡng | CONFIRMED_NEW | Chặn merge theo policy hoặc ngoại lệ có thẩm quyền |
| Vấn đề tồn đọng P2 không bị PR tác động | BACKLOG | Theo dõi ticket/SLA; gate theo risk policy toàn sản phẩm |
| Lỗi từng FIXED_VERIFIED nay quay lại có chứng cứ | REINTRODUCED | Ưu tiên escalation và regression fix |
| Finding được xác minh false positive | FALSE_POSITIVE | Suppress có lý do, scope và reviewer |
| Accepted risk còn hiệu lực | ACCEPTED_RISK | Theo approval, không tự xóa hoặc coi đã sửa |
| DAST không xác thực được principal test | BLOCKED_AUTH | Không tính PASS hoặc xác minh BOLA đã được sửa |

Đây là policy **ví dụ**, không phải ngưỡng bắt buộc của ngành. Tổ chức cần xác định ai được block, ai được phê duyệt ngoại lệ và thời hạn hiệu lực.

### 12.3. Lựa chọn chiến lược baseline cho gate

Một số workflow áp dụng mục tiêu **“không thêm lỗi mới vượt ngưỡng”** để PR không phải gánh toàn bộ nợ trước đó. Để thực hiện an toàn:

1. Có backlog confirmed được quản lý độc lập theo owner/SLA.
2. Mốc baseline có scan/ruleset/scope tương thích.
3. Những lỗi **bị PR làm reachable hoặc bị tái đưa vào** không bị che bởi bộ lọc chỉ xem primary location.
4. Có chính sách xử lý một backlog severity rất cao ảnh hưởng release.
5. Khi baseline bị lỗi, không chuyển mặc định mọi finding thành “cũ” để pass gate.

Một PR chỉ format code không nên bị quy là tạo SQL injection đã có từ nhiều tháng trước; nhưng một PR mở quyền truy cập mới cho endpoint chứa sink cũ có thể làm tăng rủi ro đáng kể và cần review.

### 12.4. Ngoại lệ không thay thế bản sửa

Khi tổ chức cho phép tạm chấp nhận rủi ro, ngoại lệ nên có:

| Trường | Lý do |
|---|---|
| Issue ID và fingerprint | Biết chính xác finding nào được chấp nhận |
| Repo/branch/endpoint/scope | Không vô hiệu hóa rule trên toàn sản phẩm |
| Lý do và bằng chứng | Phân biệt false positive với rủi ro có thật |
| Người phê duyệt | Trách nhiệm rõ ràng |
| Thời hạn hết hiệu lực | Bắt buộc review lại |
| Biện pháp bù | Giảm khả năng tiếp cận hoặc tác động trong thời gian chờ |
| Kế hoạch sửa | Không để issue trở thành suppression vĩnh viễn |

**Suppression** có thể ở công cụ, ở code hoặc hệ thống quản trị; mỗi hình thức có giới hạn riêng. Không tắt toàn bộ rule hay exclude module chỉ để PR xanh. Khi thời hạn hết hoặc ngữ cảnh đổi, ngoại lệ phải được đánh giá lại.

### 12.5. Tách trạng thái phát hiện với quyết định của người review

Một mô hình dễ hiểu:

~~~text
Tool result:     warning / rule matched
Analysis state:  new-candidate / backlog / affected-by-PR
Triage state:    needs-review / confirmed / false-positive
Policy decision: warn / hold / fail / accepted exception
Release state:   pending / merged / deployed / verified
~~~

Đừng dùng một cột status duy nhất để mang cả năm ý nghĩa. Ví dụ tool warning vẫn có thể trở thành confirmed P1 sau khi DAST/integration test có bằng chứng, hoặc bị đóng false positive khi đã chứng minh dữ liệu được parameterize an toàn.

## 13. Triage ngay trong PR: xử lý cảnh báo sai và chưa đủ bằng chứng

### 13.1. Năm mức phản hồi cần phân biệt

| Nhãn | Ý nghĩa | Việc nên làm |
|---|---|---|
| CANDIDATE | Một rule khớp pattern hoặc dataflow nghi vấn | Đọc code, rule và context |
| NEEDS_REVIEW | Chưa biết source/guard/reachability | Chỉ rõ câu hỏi và người xác minh |
| CONFIRMED | Có đủ bằng chứng hành vi trái policy hoặc đường nguy hiểm | Đề xuất fix, test, severity/priority |
| FALSE_POSITIVE | Giả thuyết finding đã được phủ định bằng bằng chứng phù hợp | Ghi lý do và giới hạn suppression |
| INCONCLUSIVE | Dữ liệu thiếu, scan fail, sai phiên hoặc không có fixture | Không tính PASS, xác định blocker |

Không gọi mọi kết quả Semgrep/CodeQL là CONFIRMED chỉ vì công cụ đã chạy thành công. Ngược lại, một finding không được scanner phát hiện ở lần tiếp theo không đủ để đóng khi rule hoặc scope bị thay đổi.

### 13.2. Một ví dụ false positive về shell command

Semgrep đánh dấu lời gọi:

~~~java
new ProcessBuilder("sh", "-c", command).start();
~~~

Lời gọi shell đáng review, nhưng để quyết định có **command injection** thực sự không, cần biết:

- command được tạo từ input user hay từ một tập lệnh cố định?
- Có allowlist, mapping enum hay validation đúng ngữ cảnh không?
- Có đường code khác bỏ qua guard không?
- Có được thực thi trên môi trường có quyền nhạy cảm không?
- Có cơ chế an toàn hơn để tránh shell altogether không?

Nếu command được chọn từ enum server và không thể bị user điều khiển ngoài danh sách, **giả thuyết injection** có thể bị phủ định sau review. Nhưng rule chỉ tuyên bố “có lời gọi shell cần kiểm tra” vẫn có thể là một finding cú pháp **đúng**. Đừng kết luận mọi cảnh báo về lời gọi shell đều false positive.

### 13.3. CodeQL dataflow cũng cần xác minh

Một query CodeQL cho biết dòng request field có thể đi đến sink. Reviewer cần:

1. Kiểm tra source thực sự do người dùng hoặc nguồn ít tin cậy kiểm soát.
2. Đọc luồng qua các nhánh và sanitizer; không mặc định toàn bộ flow reachable.
3. Phân biệt bảo vệ đúng ngữ cảnh SQL, shell, HTML hoặc path.
4. Xem authorization và feature flag có cho principal truy cập không.
5. Kiểm tra bản build và rule/query version tương ứng commit.
6. Khi cần xác nhận hành vi, dùng unit/integration fixture hoặc DAST **được cấp phép**.

Một test DAST không tái hiện do auth hết hạn hoặc WAF chặn request không tự làm finding CodeQL thành false positive. Khi thiếu bằng chứng runtime, giữ **NEEDS_REVIEW/INCONCLUSIVE** theo chính sách.

### 13.4. Quy trình yêu cầu suppression có kiểm toán

~~~text
Reviewer yêu cầu suppression
  -> nêu rule, file/flow, source revision, bằng chứng
  -> xác nhận nguyên nhân: false positive hay accepted risk
  -> security owner/approver review theo policy
  -> giới hạn phạm vi áp dụng (đường mã hoặc finding identity)
  -> đặt expiry khi là ngoại lệ có thời hạn
  -> lưu decision trong backlog/canonical record
  -> theo dõi thay đổi rule/code và review lại
~~~

Không thêm một suppress comment vào mọi file chỉ để giảm số cảnh báo. Với một false positive do framework modeling chưa đủ, cải thiện rule/model có thể có giá trị hơn suppress lặp lại ở hàng chục dòng.

### 13.5. Khi nào tìm bằng chứng DAST?

Một số finding SAST phù hợp với integration test hơn DAST:

- SQL query có được parameterize an toàn không?
- DTO có lọc trường role/tenant được phép sửa không?
- Service có check owner đúng với fixture không?
- Code xử lý file có giới hạn path và extension không?

DAST phù hợp khi mục tiêu là kiểm tra **ứng dụng chạy thật qua API**: response, session, role, tenant, HTTP method, cấu hình header và tác dụng runtime. Nhưng không thể đòi mọi PR phải chạy active scan rộng: hoạt động đó có thể chậm và gây tác động.

## 14. Kết hợp PR SAST với DAST trên staging đúng phạm vi

### 14.1. Hai cột bằng chứng bổ sung

| SAST trên PR | DAST hoặc integration sau deploy |
|---|---|
 Source mới từ @RequestParam đến sink nguy hiểm | Yêu cầu HTTP của account test có chạm được luồng đó không? |
 Một controller thiếu guard tại method | Endpoint có được phân quyền ở filter/service không? |
 Code xử lý header/token bất thường | Cookie, redirect và session hoạt động thế nào? |
 Một hàm có khả năng path traversal | Fixture có bị thoát khỏi thư mục được phép không? |
 Một rule về thông tin nhạy cảm trong log | Log ở staging có che dữ liệu test theo chính sách không? |
 Code còn dấu hiệu cấu hình debug | Route chẩn đoán có được expose trái quyền không? |

SAST có thể giúp **lựa chọn những route cần test DAST**, còn DAST có thể giúp đánh giá tác động thực tế của một giả thuyết SAST. Không tự tuyên bố chúng “xác minh” nhau nếu không cùng code revision, environment, principal, route và điều kiện nghiệp vụ.

### 14.2. Một workflow staged verification

~~~mermaid
flowchart TD
    A[PR SAST: candidate] --> B[Review code/taint/guard]
    B --> C{Có cần runtime evidence?}
    C -->|Không| D[Unit/integration assertions trên code]
    C -->|Có| E[Deploy bản test theo PR revision ở staging]
    E --> F[Xác minh test identity, scope và fixture]
    F --> G[DAST ZAP/API test có kiểm soát]
    G --> H[Response + side effect + owner/tenant proof]
    H --> I[Triage, fix và regression test]
    D --> I
    I --> J[Quét lại PR và kiểm tra tại release]
~~~

Không tự bật active scan ZAP trên các endpoint có thể tạo, sửa hoặc xóa dữ liệu thật. Với POST/PATCH/DELETE, dùng integration test cô lập, dữ liệu giả, rollback và owner cho phép.

### 14.3. Ví dụ phối hợp khi PR thêm route xem báo cáo

PR mới:

~~~java
@GetMapping("/api/reports/{id}")
ReportDto get(@PathVariable UUID id) {
    return reportService.load(id);
}
~~~

SAST có thể đánh dấu rằng method không có @PreAuthorize và service dùng ID từ request. Đó là **ứng viên review**, không phải bằng chứng thiếu quyền nếu security check nằm ở filter/service khác.

Một kế hoạch integration/DAST an toàn:

~~~text
Fixture:
  RPT-A thuộc MEMBER_A (tenant T1), chưa chia sẻ cho MEMBER_B.

Positive:
  MEMBER_A GET /api/reports/RPT-A => dữ liệu A được trả đúng.

Negative:
  MEMBER_B GET /api/reports/RPT-A => không lộ dữ liệu A.

Checks:
  Identity của mỗi request được xác minh.
  Cùng host, deployment revision, method và object fixture.
  Không nhầm 200 của login/SPA shell với response của API.
  Cache, gateway và policy chia sẻ được xem xét khi cần.
~~~

Nếu ca âm bị chặn bởi 403 do CSRF/WAF **trước** object guard, đó chưa chắc là bằng chứng backend đã sửa chính sách BOLA. Xác minh đúng lớp bảo vệ cần test hợp pháp và observability phù hợp.

### 14.4. Phân tách PR gate và release gate

Một PR có thể pass SAST rule, nhưng runtime có lỗi từ cấu hình ingress/secret/environment chưa hiện ở source. Vì vậy:

- **PR gate:** bảo vệ thay đổi mã và phản hồi sớm, không khẳng định production an toàn.
- **Staging/release gate:** tích hợp config, runtime behavior, DAST được cho phép và các regression test.
- **Production monitoring:** xác minh deploy revision, cảnh báo thực tế và bảo vệ dữ liệu; không mặc định chạy active attacks.

Một finding SAST được sửa ở commit c100 **không có nghĩa** production đang chạy c100; cần theo dõi backport, release branch và deployment thực.

### 14.5. Tránh nhầm tích hợp với bao phủ toàn diện

ZAP xuất báo cáo nhưng không có ca authenticated cho MEMBER_B thì không thể kết luận BOLA đã an toàn. CodeQL báo 0 finding nhưng database không gồm service chính thì cũng không thể kết luận source code an toàn. Kết hợp hai số không thành công cũng không tạo thành một bằng chứng an toàn.

**Mọi báo cáo phải ghi** phần nào đã được phân tích, phần nào chưa, tool/rule version, deployment revision và những kết quả BLOCKED/INCONCLUSIVE.

## 15. Đo chất lượng phản hồi SAST trong PR

### 15.1. Đừng lấy số alert làm thước đo duy nhất

Một pipeline tạo 100 cảnh báo trong một PR có thể làm code review chậm, nhưng không nhất thiết phát hiện được nhiều lỗi thực hơn pipeline tạo 10 cảnh báo có chất lượng. Ngược lại, “0 alerts” có thể chỉ vì tool lỗi hoặc ruleset không được tải.

Nên đánh giá ít nhất bốn nhóm chỉ số:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| **Scan health** | Tỷ lệ run hoàn tất với phạm vi và ruleset đúng | Bảo đảm tín hiệu cảnh báo có giá trị |
| **Độ bao phủ** | Ngôn ngữ, module, file và loại security rule được quét | Biết cái gì chưa được phân tích |
| **Chất lượng feedback** | Finding đúng vị trí, đúng commit, có action và được reviewer xác minh | Đánh giá trải nghiệm code review |
| **Kết quả xử lý** | Thời gian triage, fix, reopen và ngoại lệ | Đo xem cảnh báo có cải thiện mã không |

### 15.2. Một số phép đo mẫu

~~~text
Scan-health completion rate =
  số run hoàn tất và đủ scope theo policy
  / tổng số run được kỳ vọng

Feedback placement accuracy =
  số annotation được reviewer xác minh liên quan đúng vị trí
  / số annotation đã được reviewer kiểm tra

False-positive rate among triaged findings =
  số findings được đóng FALSE_POSITIVE với bằng chứng
  / số findings đã được review và có kết luận phù hợp

Time to first valid feedback =
  thời điểm phát hành phản hồi hợp lệ đầu tiên
  - thời điểm PR revision được hệ thống nhận

Remediation lead time =
  thời điểm fix được xác minh
  - thời điểm finding được xác nhận cần sửa
~~~

**Lưu ý mẫu số:** Nếu reviewer mới xem 20 trong 50 source alerts, không lấy 8 false positives/50 để báo tỷ lệ false positive của tập đã review. Nếu 10 alerts là duplicate do hai run cùng commit, phải nói rõ đo theo **source alerts hay canonical issues**.

### 15.3. Ví dụ đọc báo cáo đúng

Một tháng có 80 PR được quét:

~~~text
Tổng PR revisions kỳ vọng scan:             100
Run hoàn tất đủ scope:                       92
Run lỗi/truncated/thiếu module:               8
Tổng source alerts của run hoàn tất:        150
Issue candidates sau identity review:       100
Đã triage:                                   60
Confirmed security issues:                   28
False positive:                              20
Inconclusive:                                12
Chưa triage:                                 40
~~~

Tỷ lệ run hoàn tất đúng scope là **92/100 = 92%**. Tỷ lệ false positive **trong 60 issue đã triage** là **20/60 ≈ 33,3%**, tỷ lệ confirmed là **28/60 ≈ 46,7%**, còn lại 20% inconclusive. Không thể suy 40 issue chưa review có cùng phân bố nếu không có phương pháp lấy mẫu đáng tin.

**Không nên viết “92% bảo mật”**: 92% ở đây chỉ là hoàn tất run đúng scope, hoàn toàn không phải tỷ lệ ứng dụng an toàn. Dashboard cần ghi nhãn đơn vị rõ ràng.

### 15.4. Tỷ lệ phản hồi gần diff

Để đo khả năng hiển thị gần dòng thay đổi, có thể theo dõi:

~~~text
Inline eligible findings =
  finding có source location ánh xạ được vào diff hiện tại

Inline feedback rate =
  số finding eligible được hiển thị đúng gần diff
  / tổng số finding inline eligible

Off-diff relevant findings =
  finding primary location ngoài diff nhưng liên quan
  codeFlow, call graph hoặc policy thay đổi
~~~

Đừng đặt mục tiêu “100% findings đều inline” vì một số finding có **primary location ngoài diff** hoặc là cảnh báo cấp repo không có dòng cụ thể. Mục tiêu là **feedback đúng nơi và đúng ngữ cảnh**, không phải ép mọi kết quả thành comment trên dòng mới.

### 15.5. Chất lượng và thời gian

Mục tiêu phản hồi cần cân bằng:

- **Fast checks** với rule nhẹ để có comment sớm.
- **Deeper checks** dùng CodeQL/build lâu hơn nếu cần luồng liên file.
- Cơ chế đánh dấu kết quả từ commit cũ là stale.
- Chính sách timeout, retry và report lỗi rõ.
- Tránh liên tục quét lại nhiều commit bị superseded trong một PR lớn.
- Không hy sinh những rule quan trọng chỉ để số phút CI giảm.

Một mẫu thiết kế là chạy Semgrep sớm và CodeQL sâu song song hoặc nối tiếp tùy tài nguyên; chỉ tổng hợp gate khi các **required checks** thật sự đạt. Thời điểm hiển thị cảnh báo đầu tiên không cần trùng thời điểm policy gate cuối.

### 15.6. Hiệu quả suppression và reopening

Khi nhiều finding cùng một rule được suppress, cần kiểm tra:

- Rule có quá rộng hoặc source/sink chưa đúng?
- Những suppression cũ có hết hiệu lực khi code thay đổi không?
- Có trường hợp một finding từng FIXED_VERIFIED nay quay lại trong PR không?
- Lỗi thật bị false-positive label che mất không?
- Reviewer có dùng link tới rule docs và suggested fix không?

Theo dõi **tỷ lệ regression** trong một cohort issues đã sửa, với cửa sổ thời gian phù hợp; không tính mọi finding do rule update là regression.

## 16. Kịch bản thực hành: PR thêm endpoint tìm kiếm

### 16.1. Tài nguyên lab giả định

Nhóm DevSecOps có một repo **reports-api**, nhánh mục tiêu main ở commit b100, PR head ở commit f110. Tất cả file và dữ liệu là fixture; không yêu cầu quét repository thực hay gọi API ngoài phạm vi.

~~~text
Repository: example/reports-api
Target branch: main
Base commit: b100
Head commit: f110
Merge-base: b100
Language: Java / Spring
SAST: Semgrep rule pack r4; CodeQL query pack r4
Deployment: staging sandbox build f110-test
Accounts: MEMBER_A, MEMBER_B trong tenant T1
Data: báo cáo giả RPT-A, RPT-B
~~~

**Mã tại base:** Một helper đã tồn tại ở file repository:

~~~java
// ReportRepository.java ở base b100, dòng giả định 48.
public List<Report> findByUnsafeFilter(String filter) {
    String sql = "SELECT * FROM reports WHERE " + filter;
    return jdbcTemplate.query(sql, reportMapper);
}
~~~

**PR thay đổi:** Thêm một endpoint mới:

~~~diff
--- a/src/main/java/example/ReportController.java
+++ b/src/main/java/example/ReportController.java
@@ -18,0 +19,5 @@
+@GetMapping("/api/reports/search")
+public List<Report> search(@RequestParam String filter) {
+    return repository.findByUnsafeFilter(filter);
+}
+
~~~

Các snippet là **ví dụ cố ý không an toàn**: nối request field vào cấu trúc truy vấn SQL có thể có nguy cơ injection. Không dùng mẫu này để viết ứng dụng thật.

### 16.2. Ba nguồn kết quả scan

| Mã | Nguồn | Location/flow | Kết quả |
|---|---|---|---|
| S-1 | Semgrep pattern | ReportRepository.java:48, code cũ | Cảnh báo nối chuỗi SQL đã có trong base |
| C-1 | CodeQL dataflow | Controller.java:20 → Repository.java:48 | Có đường request mới tới sink cũ theo query |
| S-2 | Semgrep pattern | ReportController.java:19 | Rule phát hiện route public chưa có annotation quyền |

**Chưa đủ bằng chứng để kết luận S-2 là BFLA:** SecurityFilterChain hoặc service có thể kiểm soát quyền. Với S-1, việc khớp pattern chưa chứng minh input được user điều khiển trong bản base; C-1 có thể cung cấp một giả thuyết sâu hơn về luồng mới.

### 16.3. Tình huống cập nhật PR

Tác giả sửa PR ở f111:

~~~java
// Controller hiện map input vào enum server-defined, dùng builder an toàn.
@GetMapping("/api/reports/search")
List<Report> search(@RequestParam String sort) {
    SortKey safeKey = SortKey.fromExternalValue(sort);
    return reportService.searchWithAllowedSort(safeKey);
}
~~~

Giả định hàm fromExternalValue chỉ cho phép **danh sách giá trị cố định** và service dùng query binding/allowlist đúng ngữ cảnh. CodeQL không còn đường request tới SQL string construction. Tuy nhiên cần xem **implementation của builder/service, các đường gọi khác và test** trước khi đóng finding C-1 là đã sửa.

Một endpoint GET dùng enum vẫn cần authorization, tenant scoping, validation và bảo vệ dữ liệu. Không tự suy mọi bug đã được xử lý chỉ vì một flow CodeQL biến mất.

### 16.4. Tình huống thay đổi ruleset

Sau đó nhóm nâng CodeQL query pack r4 lên r5 và thêm một rule về logging thông tin nhạy cảm. Một finding xuất hiện tại một file **không đổi** từ b100. Không đủ cơ sở gọi lỗi do PR f110 tạo ra. Cần ghi **FIRST_OBSERVED_AFTER_RULE_CHANGE**, phân loại rủi ro và backlog nếu xác nhận.

### 16.5. Tình huống tool failure

Một run CodeQL khác trên f111 bị lỗi build và không thu được module ReportRepository. File SARIF vẫn có thể tồn tại với ít hoặc không có kết quả. Đây là **RUN_PARTIAL/FAIL_SCAN**, không phải đã sửa SQL injection.

Điều kiện “result không còn xuất hiện” chỉ có ý nghĩa sau khi xác minh code path được phân tích, rule vẫn hoạt động và build/source revision khớp.

### 16.6. Nhiệm vụ A — So sánh diff với kết quả SAST

Dựa trên b100 và f110:

1. S-1 có thuộc dòng thay đổi của PR không? Có được coi là lỗi do PR mới tạo không?
2. C-1 có điểm nào liên quan trực tiếp đến PR? Primary location ở ReportRepository.java:48 nằm ngoài diff có làm nó không liên quan không?
3. Bạn muốn hiển thị C-1 theo hình thức nào: inline comment tại controller, summary hay code scanning alert? Cần bằng chứng gì trước khi chọn?
4. Nếu công cụ chỉ quét ReportController.java, nó có thể phát hiện đầy đủ source-to-sink flow không? Tại sao?
5. Nếu main tiến từ b100 tới b102 khi PR chưa cập nhật, bạn cần làm lại bước nào?

**Yêu cầu đầu ra:** Một bảng ba cột finding / relation-to-PR / feedback surface và ít nhất một lý do cụ thể cho mỗi hàng.

### 16.7. Nhiệm vụ B — Viết phản hồi PR

Viết comment ngắn cho C-1, không quá một màn hình đọc, có:

- Rule/producer, file/source location.
- Mối liên hệ từ request parameter ở controller tới SQL sink ở repository.
- Trạng thái candidate/needs review và điều kiện để xác nhận.
- Gợi ý sử dụng parameter binding/allowlist và bổ sung test.
- Link nội bộ giả định tới finding gốc; không dán payload hoặc secret.

Viết thêm **PR summary** cho S-1 nếu nó là backlog cũ, làm rõ không tự quy đó là lỗi vừa tạo từ PR.

### 16.8. Nhiệm vụ C — Xác minh false positive

Tình huống f111 dùng SortKey.fromExternalValue. Bạn cần xem những gì trước khi đóng C-1? Hãy kiểm tra:

1. Hàm mapping có thật sự chỉ tạo các enum giá trị tin cậy không?
2. Query cuối có nối input thô vào SQL không?
3. Có đường gọi khác dùng helper cũ không?
4. Có regression test khi user gửi giá trị sort không nằm trong allowlist không?
5. CodeQL có chạy đủ scope/ruleset và đúng commit f111 không?

Vì sao một lần chạy CodeQL không thấy result chưa đủ để khẳng định vấn đề đã được sửa?

### 16.9. Nhiệm vụ D — Chọn merge gate

Cho các trường hợp:

| Ca | Thông tin |
|---|---|
| G1 | C-1 được triage là confirmed, PR mới mở đường user input vào SQL sink |
| G2 | S-1 là backlog cũ đã có owner, không bị PR thay đổi behavior |
| G3 | S-2 chưa được review, có thể được bảo vệ bởi SecurityFilterChain |
| G4 | Một lỗi BOLA từng FIXED_VERIFIED được tái đưa vào PR, đã có test xác minh |
| G5 | CodeQL bị lỗi build nhưng Semgrep chạy thành công |
| G6 | Finding mới được suppress do accepted risk, đã hết hạn |

Hãy gán NEEDS_REVIEW, FAIL_SCAN, FAIL_SECURITY_GATE, BACKLOG_TRACKED hoặc BLOCKED_APPROVAL theo **chính sách giả định**: confirmed new/high-impact regression không được merge; scanner bắt buộc phải hoàn tất; ngoại lệ phải còn hiệu lực.

### 16.10. Nhiệm vụ E — Thiết kế workflow an toàn cho PR từ fork

Viết thứ tự các bước:

1. Checkout PR ở runner không có secret ghi.
2. Chạy SAST và build cần thiết trong ngữ cảnh cách ly.
3. Kiểm tra raw/SARIF có đủ scope và schema.
4. Gửi summary/annotation bằng cơ chế của nền tảng hoặc trusted job.
5. Bảo đảm privileged job không chạy script từ PR và không tin raw artifact không kiểm tra.

Giải thích vì sao **pull_request_target + checkout fork head + build có secrets** là một tổ hợp nguy hiểm và cần tránh.

### 16.11. Nhiệm vụ F — Quản lý finding khi rebase

PR đổi tên ReportRepository.java thành SearchRepository.java, thêm 20 dòng đầu file và chạy Semgrep lại. Finding cũ dịch từ dòng 48 sang dòng 68. Hãy nêu cách dùng rule semantics, fingerprint/flow, baseline và revision để **tránh đếm thành hai issue**, và khi nào phải review thủ công.

### 16.12. Nhiệm vụ G — Đo chất lượng pipeline

Trong một tháng:

| Chỉ số | Số lượng |
|---|---:|
| Run bắt buộc được kỳ vọng | 120 |
| Run hoàn tất đủ scope | 111 |
| Source alerts | 90 |
| Issue candidates sau dedup/correlation | 64 |
| Issue candidates đã review | 40 |
| Confirmed | 19 |
| False positive | 13 |
| Inconclusive | 8 |
| Chưa review | 24 |
| Inline annotations đã được reviewer kiểm tra | 25 |
| Inline annotations đúng vị trí và liên quan diff | 22 |

Hãy tính:

- Tỷ lệ run hoàn tất đủ scope.
- Tỷ lệ false positive trên **issue đã review**.
- Tỷ lệ confirmed trên **issue đã review**.
- Accuracy của inline annotation đã được reviewer kiểm tra.
- Vì sao không thể nói “90 source alerts = 90 lỗ hổng”?

### 16.13. Nhiệm vụ H — Kết nối với DAST

Giả sử reviewer muốn xác minh S-2 liên quan tới quyền đọc báo cáo. Hãy thiết kế:

- Ca GET dương với MEMBER_A sở hữu RPT-A.
- Ca GET âm với MEMBER_B không có quyền đọc RPT-A.
- Cách xác minh identity, object owner, tenant và response không phải login/SPA shell.
- Cách ghi tình trạng BLOCKED nếu không được phép hoặc fixture không sẵn.
- Cách liên kết bằng chứng DAST với finding SAST **mà không xóa nguồn của hai công cụ**.

Không yêu cầu chạy GET lên một endpoint thật ngoài scope; chỉ mô tả test với account và dữ liệu giả trong môi trường được duyệt.

### 16.14. Gợi ý đáp án

**A — Phân tích diff:** S-1 ở sink code cũ và đã có trong baseline, nên không tự là lỗi do PR tạo. C-1 liên quan rõ vì source mới từ @RequestParam ở controller nối tới sink cũ; vẫn cần review đường flow. Nếu nền tảng không hỗ trợ comment đúng vị trí cho finding gốc, dùng PR summary/code scanning link, không gán source location giả. Quét chỉ controller có thể bỏ helper/sink; khi base/head đổi phải làm lại diff và baseline.

**B — Ví dụ phản hồi:**

~~~text
SAST / NEEDS_REVIEW — CodeQL lab.java.sql-flow
PR thêm @RequestParam filter ở ReportController.java.
Query flow cho thấy giá trị có thể tới ghép SQL ở
ReportRepository.java:48 (sink cũ, ngoài diff).
Cần kiểm tra source và binding. Nên dùng tham số ràng
buộc, thêm test xử lý giá trị không tin cậy và tenant scope.
Chi tiết: restricted-artifact://finding-C1
~~~

Với S-1, summary có thể nói “backlog đã có ở base, không quy PR này trực tiếp tạo nhưng PR mở đường tới sink nên cần review ảnh hưởng”. Đây là **ví dụ nội dung phản hồi**, không phải xác nhận runtime.

**C — False positive:** Kiểm tra implementation của SortKey, mọi đường gọi, query cuối và test dữ liệu giả. Nếu PR loại bỏ đường nguy hiểm và scan đầy đủ cộng test đạt, có thể xác minh fix cho phạm vi đó. Chỉ thấy “không còn finding” khi CodeQL build thiếu module, rule bị tắt hoặc source/sink chuyển chỗ là chưa đủ.

**D — Gate:** G1 và G4 thuộc **FAIL_SECURITY_GATE** theo policy sau khi confirmed. G2 là **BACKLOG_TRACKED**, nhưng nếu policy release không cho tồn đọng nghiêm trọng thì vẫn cần gate/exception riêng. G3 **NEEDS_REVIEW**; không tự coi là lỗi chắc chắn. G5 **FAIL_SCAN**, không gộp với Semgrep pass. G6 **BLOCKED_APPROVAL** do ngoại lệ hết hạn, cần phê duyệt mới hoặc sửa.

**E — Trust boundary:** Job đọc/quét PR không có secret hay write-token; scan/build trong runner cách ly; artifact được kiểm tra schema/provenance và che nội dung; trusted publisher không checkout/runs code từ PR. pull_request_target có ngữ cảnh quyền cao hơn, kết hợp build head fork không tin cậy có thể thực thi mã đối thủ với secrets.

**F — Identity:** Đối chiếu cùng rule semantics, source/sink và mã sau file rename. Dòng 48→68 không tự là issue mới; cần review khi flow khác, rule pack đổi, fingerprint mất ổn định hoặc có hai findings khác nhau cùng sink.

**G — Phép tính:** Scan-health = **111/120 = 92,5%**; false positive trên tập đã review = **13/40 = 32,5%**; confirmed = **19/40 = 47,5%**; inline placement accuracy = **22/25 = 88%**. Source alerts có thể chứa duplicates và candidates chưa triage, nên 90 không phải số vulnerabilities đã xác nhận.

**H — DAST:** Hai account test, cùng route/object/revision, một ca owner dương và một ca khác owner âm; xem status, Content-Type, body, redirect, session và policy chia sẻ. Nếu không có fixture/permission, ghi BLOCKED/INCONCLUSIVE; giữ code flow SAST và request/response đã che secret từ DAST thành hai evidence references cùng một issue nếu triage xác nhận liên quan.

### 16.15. Tiêu chí hoàn thành bài thực hành

- Đã chỉ ra ít nhất một finding **liên quan PR nhưng sink nằm ngoài diff**.
- Đã phân biệt pattern, codeFlow và runtime proof.
- Đã viết comment hoặc summary có vị trí, bằng chứng, hướng xử lý và trạng thái xác minh.
- Có logic không bình luận trùng sau rebase và không bịa source location.
- Có chính sách FAIL_SCAN riêng với FAIL_SECURITY_GATE và ngoại lệ.
- Có kế hoạch chống PR từ fork không tin cậy lấy được secrets.
- Tính đúng các tỷ lệ với đúng mẫu số và không suy 0 alerts = an toàn.
- Có ca xác minh SAST bằng DAST/integration test an toàn khi cần.

## 17. Chẩn đoán sự cố khi đưa SAST vào PR

### 17.1. “Semgrep chạy nhưng PR không có comment”

Những việc cần kiểm tra theo thứ tự:

1. File SARIF/native có thật sự chứa result không? Tool có dùng ruleset phù hợp không?
2. Result có file path, region và revision đúng với PR hiện tại không?
3. Location có nằm trên diff hay chỉ ở source/sink ngoài diff?
4. Job upload/bình luận có chạy không, có đủ quyền theo event/fork policy không?
5. Nền tảng code scanning có hỗ trợ kiểu result/location đó không?
6. Finding có bị suppression, baseline filter hoặc duplicate detection ẩn đi không?
7. Comment thuộc commit trước đã stale hay đang chờ reviewer mở panel?

Không kết luận “không có finding” khi SARIF có result nhưng giao diện PR không tạo annotation. Đặt một check summary hoặc link nội bộ phù hợp để người review vẫn có tín hiệu.

### 17.2. “CodeQL báo không có lỗ hổng sau khi sửa”

Hãy xác minh:

- Database tạo đúng revision và chứa module Java/Spring bị ảnh hưởng.
- Các query có liên quan vẫn được bật; query pack/version không bị thay.
- Build không skip/generated sai phần logic hoặc thất bại thầm lặng.
- Source/sink không bị đổi tên khiến identity matcher mất dấu.
- Test hồi quy có đối chứng âm/dương đúng logic.
- Bản deploy liên quan đã dùng commit chứa fix nếu báo trạng thái released.

Nếu thiếu một yếu tố quan trọng, giữ **FIX_PENDING_VERIFICATION**. Đừng tự chuyển FIXED_VERIFIED dựa trên 0 results của một run không đủ coverage.

### 17.3. “Bình luận được tạo ở dòng khác sau rebase”

Nguyên nhân có thể:

- Tool phân tích SHA cũ nhưng publisher dùng head SHA mới.
- URI file không còn khớp sau rename.
- Dòng base bị nhầm với dòng head.
- Git checkout shallow không xác định được merge-base.
- Source map hoặc generated code làm thay đổi line mapping.
- Converter sửa source location khi xây SARIF.

**Cách khắc phục:** Pin revision per run; tái tạo diff từ source SHA đó; kiểm tra source root, file rename và artifact URI; không gắn comment ở vị trí chưa chắc chắn. Khi không map được, chuyển sang summary có link đến source finding thay vì một chú thích sai.

### 17.4. “PR từ fork chạy scan được nhưng không upload kết quả”

Trong nhiều nền tảng, token của workflow chạy PR từ fork bị giới hạn quyền. Đó là một cơ chế bảo vệ. Không nên cấp quyền viết cho toàn bộ job hoặc chuyển sang sự kiện có quyền cao rồi chạy build từ fork.

Phương án cần đánh giá theo tổ chức:

- Dùng cơ chế code scanning tích hợp hỗ trợ PR với quyền phù hợp.
- Tạo artifact có kiểm soát từ job unprivileged và báo check summary khi có thể.
- Dùng trusted publisher riêng chỉ đọc/validate kết quả, **không chạy** mã từ PR.
- Nếu không được phép upload, ghi BLOCKED_PUBLISH/NEEDS_REVIEW, không coi scan là không có finding.

Không giả định mọi repository/plan/CI product hỗ trợ cùng cơ chế upload, comment hoặc security-events permissions.

### 17.5. “PR bị chặn vì 300 alerts cũ”

Phân tích:

1. Base scan có đầy đủ và dùng cùng ruleset/scope không?
2. Các alerts cũ đã có issue ID và owner trong backlog chưa?
3. Có finding nào thực sự do PR tạo ra hoặc làm reachable không?
4. Có lỗi tái xuất hiện sau một fix đã xác minh không?
5. Chính sách release có yêu cầu xử lý một backlog severity cao dù PR không liên quan không?

Sửa policy/baseline/triage để **tách lỗi mới và nợ cũ**, không xóa tất cả alerts. Khi một issue confirmed vượt ngưỡng, vẫn cần review release gate với owner/approver dù là backlog cũ.

### 17.6. “Workflow xanh vì scanner lỗi nhưng script bỏ qua exit code”

Một số script vô tình bỏ qua lỗi hoặc đặt lệnh quét trong pipeline mà không kiểm tra từng exit status. Kết quả là:

~~~text
Scanner process failed
Output file missing
Parser skipped
Report says 0 results
Status check says success
~~~

**Không làm như vậy.** Phải phân biệt lỗi scanner, lỗi ingest và finding policy. Nếu file SARIF không tồn tại, rỗng hoặc chưa được validate, trạng thái nên là FAIL_SCAN/FAIL_INGEST, không phải PASS_SECURITY.

### 17.7. “Một rule đột nhiên tạo nhiều cảnh báo mới”

Kiểm tra changelog/ruleset version và các thay đổi:

- Rule ID, message, sanitizer/source/sink model.
- Phạm vi ngôn ngữ hoặc dependency mới.
- Path include/exclude.
- Tính năng mới của scanner.
- Thuật toán baseline/fingerprint khác.

Các finding mới này có thể là **nợ tồn đọng mới được nhìn thấy**. Review ưu tiên dựa trên tác động, không tự quy tất cả cho PR hiện tại và không tắt rule không kiểm soát chỉ vì số lượng tăng.

### 17.8. “Một finding biến mất nhưng lỗi lại xuất hiện ở staging”

Đối chiếu:

| Điều cần xác minh | Câu hỏi |
|---|---|
| Code scan | Có chạy đúng commit và mọi module? |
| Ruleset | Query/rule phát hiện lỗi trước còn hoạt động? |
| Build | Service thực dùng artifact nào, code path nào? |
| Deployment | Staging chạy commit mới hay build trước sửa? |
| Gateway | Có rewrite/cache/policy làm behavior khác source? |
| Fixture | DAST dùng đúng role/tenant/object và expected policy? |
| Correlation | Finding SAST và DAST có cùng root cause hay chỉ cùng loại lỗi? |

Không đặt thành FALSE_POSITIVE chỉ vì SAST không còn alert. Có thể là **SAST coverage gap**, **deployment mismatch**, **lỗi config runtime** hoặc **regression thật**. Giữ hai nguồn chứng cứ và điều tra tới khi có kết luận phù hợp.

## 18. Checklist trước khi bật PR SAST cho một repository

### Phạm vi, revision và baseline

- [ ] Repository, ngôn ngữ và framework thực tế đã được inventory.
- [ ] PR trigger được chọn đúng, bao phủ các lần update cần thiết.
- [ ] Đã xác nhận sẽ quét head commit, merge commit giả lập hay cấu hình khác.
- [ ] Có SHA, target branch, merge-base và source root ghi trong scan manifest.
- [ ] Có đủ Git history để so diff theo cơ chế nền tảng.
- [ ] File rename, line shift, deleted lines và flow xuyên file được xử lý đúng.
- [ ] Scan không tự giới hạn chỉ dòng diff khi rule cần ngữ cảnh liên file.
- [ ] Baseline có rule/scope/version tương thích, hoặc được gắn nhãn không so được.
- [ ] Không gọi mọi first-observed finding là lỗi PR mới tạo.

### Semgrep, CodeQL và định dạng kết quả

- [ ] Version tool/ruleset/query pack được pin, kiểm tra và ghi vào kết quả.
- [ ] Các ngôn ngữ, modules và security config dự kiến đều được bao phủ.
- [ ] Có fixture rule để phát hiện việc scanner không chạy/không nạp rule.
- [ ] CodeQL database/build đủ source cần thiết; lỗi build không bị che.
- [ ] Kết quả source/rule/location/codeFlows được giữ nguyên theo khả năng exporter.
- [ ] SARIF hoặc raw report được kiểm tra cú pháp/schema/consumer compatibility.
- [ ] Không chuyển mức thông báo SARIF thành verified severity tự động.
- [ ] Không tạo vị trí mã hoặc đường flow giả cho finding.

### Phản hồi PR và triage

- [ ] Mỗi cảnh báo có rule, location, lý do xuất hiện và bước xử lý rõ.
- [ ] Inline comment chỉ dùng khi vị trí thuộc diff hợp lệ và liên quan.
- [ ] Finding ngoài diff nhưng bị PR ảnh hưởng vẫn có summary/link để xem.
- [ ] PR update không tạo bình luận trùng trên mỗi lần scan.
- [ ] Reviewer biết phân biệt backlog, new candidate và reintroduced.
- [ ] Có quy trình request false positive với bằng chứng và owner.
- [ ] Suppression hoặc accepted risk được giới hạn và có thời hạn review.
- [ ] Có regression test cho các lỗi đã được sửa.

### An toàn CI và quyền

- [ ] PR từ fork chạy dưới token có quyền tối thiểu và không chứa secrets nhạy cảm.
- [ ] Bước build và cài dependency của PR được coi là **thực thi mã không tin cậy**.
- [ ] Không checkout/run fork head trong privileged pull_request_target job.
- [ ] Trusted publisher không thực thi artifact hoặc script của PR.
- [ ] Cấu hình rule và security workflow thay đổi cần review tin cậy.
- [ ] Không dùng cache untrusted để cấp lại dữ liệu/script cho privileged runner.
- [ ] Artifact được che secrets, giới hạn người xem và retention.

### Merge gate, DAST và đo lường

- [ ] Scan health failure không bị báo 0 findings hoặc PASS_SECURITY.
- [ ] Security policy gate có mức ưu tiên, owner và quy trình ngoại lệ rõ.
- [ ] Backlog cũ có owner/SLA riêng, không chỉ bị ẩn trong PR UI.
- [ ] Finding đã FIXED_VERIFIED tái xuất hiện được review với bằng chứng.
- [ ] DAST/integration test chỉ chạy trong scope, với dữ liệu giả và tài khoản test.
- [ ] Có ghi số ca blocked/inconclusive, không coi như PASS.
- [ ] Dashboard tách source alerts, canonical issues, confirmed và chưa review.
- [ ] Các tỷ lệ dùng mẫu số có ý nghĩa và có thông tin coverage.
- [ ] Kết quả được lưu gắn commit/deploy revision, không suy an toàn toàn sản phẩm từ một PR.

## Tổng kết

**Quét SAST trong pull request và phản hồi gần dòng mã thay đổi** là một cách đưa an ninh vào luồng phát triển thường ngày. Tuy nhiên, kỹ thuật cốt lõi không phải chỉ cắt diff rồi chạy scanner. **Semgrep và CodeQL cần đủ ngữ cảnh để phát hiện cấu trúc hoặc luồng dữ liệu nguy hiểm**, còn diff, baseline và source location giúp **chọn finding nào liên quan PR và trình bày nó chính xác**.

Một PR có thể tạo ra đường tấn công mới đến sink cũ; một file bị refactor có thể làm finding cũ trông như mới; một scanner bị lỗi có thể trả số kết quả bằng không; và một CodeQL finding có primary location ngoài diff vẫn có thể yêu cầu tác giả PR xử lý. Do đó pipeline cần tách **phát hiện, identity/baseline, khả năng hiển thị và policy gate**, đồng thời bảo vệ runner khỏi code không tin cậy và giữ nguyên bằng chứng từ công cụ.

Trong module **DEVSECOPS_SAST_DAST**, phản hồi PR là bước đầu của quy trình dài hơn: triage, sửa code, thêm test hồi quy, xác minh bằng SAST và khi cần bằng **DAST/OWASP ZAP** ở môi trường được phép, rồi theo dõi bản triển khai. Một hệ thống PR SAST có giá trị khi giúp reviewer hiểu **điều gì đang bị nghi ngờ, vì sao thay đổi này liên quan, cần kiểm tra/sửa ra sao và mức độ chắc chắn đến đâu**, thay vì chỉ xuất nhiều comment hoặc gắn nhãn “an toàn” cho một lượt quét không có alert.
