# Phân biệt cấu hình chất lượng mã với cấu hình bảo mật

## 1. Vì sao phải phân biệt khi thiết lập SAST?

Trong chương **Thiết lập SAST** của mô-đun **DEVSECOPS_SAST_DAST**, một nhiệm vụ quan trọng là quyết định **công cụ phải tìm lỗi gì, báo cáo như thế nào và kết quả nào được phép chặn thay đổi mã**. Một hệ thống quét có thể nhận diện code khó bảo trì, biến chưa dùng, hàm quá dài, nguy cơ lỗi runtime, truy vấn SQL không an toàn hoặc lỗi phân quyền. Những phát hiện này cùng xuất hiện trong giao diện kiểm tra mã nhưng **không nhất thiết thuộc cùng một loại rủi ro**.

**Cấu hình chất lượng mã** (*code quality configuration*) thường tập trung vào tính đúng đắn, độ dễ hiểu, tính nhất quán, khả năng bảo trì và hiệu năng. **Cấu hình bảo mật** (*security configuration*) đặt ra các giả thuyết hoặc yêu cầu kiểm soát liên quan đến khả năng bị khai thác, xâm phạm dữ liệu, vượt quyền hay ảnh hưởng đến hệ thống. Một quy tắc có thể đóng góp cho cả hai mục tiêu, nhưng cách **phân loại, ưu tiên, xác minh và chặn pipeline** phải theo ý nghĩa của phát hiện chứ không theo tên công cụ.

Ví dụ: quy tắc báo *hàm dài hơn 80 dòng* nhằm giảm độ phức tạp và khó bảo trì. Quy tắc báo *đầu vào HTTP có thể được ghép vào chuỗi SQL thực thi* nhằm tìm nguy cơ SQL Injection. Nếu nhóm dùng chung một ngưỡng “có bất kỳ cảnh báo nào thì thất bại” cho cả hai loại, một lỗi định dạng nhỏ có thể làm kẹt bản vá bảo mật, còn cảnh báo bảo mật quan trọng có thể bị chìm trong hàng nghìn lỗi phong cách.

Kết thúc bài học, người học có thể:

- Phân biệt **mục tiêu kiểm soát** của rule chất lượng mã và rule bảo mật, kể cả trường hợp giao nhau.
- Thiết kế cấu hình/quy tắc **Semgrep** và phân nhóm truy vấn **CodeQL** theo mục tiêu, phạm vi và cách xử lý kết quả.
- Phân biệt **severity kỹ thuật, độ tin cậy của phát hiện và mức rủi ro thực tế** đối với tài sản của sản phẩm.
- Thiết kế **quality gate** và **security gate** phù hợp cho pull request, nhánh chính và môi trường staging, có baseline và đường xử lý cảnh báo sai.
- Xây dựng bằng chứng sửa lỗi và kiểm chứng bổ sung bằng **DAST/OWASP ZAP** khi cần kiểm tra hành vi của ứng dụng đang chạy.

## 2. So sánh mục tiêu, quy tắc và cách đánh giá

| Khía cạnh | Cấu hình chất lượng mã | Cấu hình bảo mật |
|---|---|---|
| Mục tiêu chính | Giảm lỗi, tăng khả năng đọc, bảo trì, tính nhất quán và độ tin cậy | Giảm khả năng lỗ hổng bị khai thác, lộ dữ liệu, vượt quyền, thực thi ngoài ý muốn |
| Câu hỏi mẫu | Có đoạn mã khó bảo trì, dư thừa hoặc vi phạm quy ước? | Đầu vào không tin cậy có đến sink nguy hiểm? Có đường đi bỏ qua kiểm tra quyền? |
| Rule điển hình | Biến chưa dùng, mã trùng lặp, hàm quá phức tạp, kiểu không nhất quán | SQL Injection, XSS, command injection, hard-coded secret, mật mã yếu, thiếu kiểm soát truy cập |
| Phương pháp phát hiện | Linter, formatter, type checker, static analyzer, đo độ phức tạp | SAST dựa trên mẫu/AST/taint/data flow; thêm secret scan, review và kiểm thử động khi thích hợp |
| Kết quả cần xem | Vị trí mã, quy tắc, tác động tới sửa đổi hoặc hành vi phần mềm | Vị trí, source–sink/đường đi, điều kiện, tài sản, khả năng khai thác và bằng chứng ảnh hưởng |
| Người xử lý chính | Developer, reviewer, tech lead | Developer phối hợp với AppSec/security reviewer và chủ sở hữu dịch vụ |
| Cách ưu tiên | Tác động đến build, nợ kỹ thuật, độ phức tạp, tiêu chuẩn codebase | Mức độ nghiêm trọng, độ tin cậy, độ phơi bày, dữ liệu và nghiệp vụ bị ảnh hưởng |
| Phép xác minh | Lint/type check, unit test, kiểm tra hồi quy, review mã | Review đường đi, xác minh mã, test có điều kiện, DAST/API test và kiểm tra cấu hình runtime |
| Phát hành | Ngưỡng lint/test/coverage do dự án định nghĩa | Gate theo rủi ro đã xác minh, yêu cầu bắt buộc và ngoại lệ được phê duyệt |

**Ranh giới không tuyệt đối.** Quy tắc `no-eval` trong một linter có thể vừa là quy ước code vừa giảm rủi ro chèn mã. Một lỗi ép kiểu hoặc lỗi quản lý tài nguyên cũng có thể biến thành lỗ hổng tùy ngữ cảnh. Ngược lại, không phải mọi cảnh báo được công cụ gắn nhãn “security” đều là lỗ hổng có thể khai thác: một endpoint công khai có cấu hình được phép theo thiết kế có thể tạo cảnh báo cần xác minh trước khi phân loại.

Điểm phân biệt có giá trị nhất là **câu hỏi bảo mật phải được trả lời bằng bằng chứng về nguy cơ/tác động**, thay vì chỉ dựa trên hình thức mã hoặc số lượng cảnh báo.

## 3. Hiểu các lớp công cụ trong pipeline

Nhiều nhóm dùng từ “SAST” cho mọi công cụ chạy trên mã. Cần nhận diện các lớp kiểm tra để không gộp kết quả sai nghĩa.

| Lớp kiểm tra | Đầu vào | Ví dụ loại vấn đề | Điều không nên suy ra |
|---|---|---|---|
| **Formatter/linter** | Source text/AST, quy tắc style | Khoảng trắng, import thừa, cấu trúc mã vi phạm quy ước | Code qua lint thì an toàn |
| **Type checker** | Source, định nghĩa kiểu | Thao tác sai kiểu, tham số không tương thích | Không có lỗi kiểu thì không có lỗ hổng logic |
| **Static quality analyzer** | Source/bytecode, chỉ số cấu trúc | Code smell, duplicate, cyclomatic complexity, một số bug | Mọi cảnh báo đều là bảo mật |
| **Security SAST** | Source/bytecode, source–sink, quy tắc bảo mật | Injection, thực thi lệnh, secret lộ trong mã, API nguy hiểm | Mọi đường đi đã được quét hoặc đã được xác minh khai thác |
| **SCA** | SBOM, dependency manifests/lockfiles | Gói phụ thuộc có lỗ hổng đã công bố | SCA thay thế phân tích logic của source code |
| **Secret scanning** | Source, lịch sử commit, artifact tùy cấu hình | Token/khóa bị đưa vào repository | Mọi secret đều được tìm hoặc đã bị thu hồi |
| **DAST** | Ứng dụng/API đang chạy và response | Hành vi HTTP nguy hiểm, lỗi cấu hình, một số loại injection | DAST nhìn thấy hết mã và các nhánh chưa chạy |

**Semgrep** có thể được cấu hình để kiểm tra cấu trúc code và những luồng nguy hiểm, tùy bộ quy tắc/chế độ; **CodeQL** hỗ trợ truy vấn về cấu trúc và quan hệ ngữ nghĩa trong những ngôn ngữ được hỗ trợ. Tên công cụ không tự quyết định một kết quả thuộc nhóm **quality** hay **security**. Hãy đánh giá từ **mục đích, điều kiện phát hiện và tác động cần tránh** của từng rule/query.

## 4. Tạo danh mục quy tắc theo mục tiêu

Trước khi chạy scan, nhóm nên có bảng kiểm soát phiên bản cho các rule hoặc query pack đang dùng. Các trường cơ bản:

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `rule_id` | ID ổn định, tránh dùng một nhãn chung chung | `quality-console-log`, `security-untrusted-sql` |
| `category` | Mục tiêu phát hiện | `quality`, `security`, `both` |
| `language/framework` | Vùng code được hỗ trợ | JavaScript/Node.js, Java/Spring, Python/Django |
| `asset/sink` | Tài nguyên hoặc thao tác có thể chịu ảnh hưởng | Bảng khách hàng, lệnh hệ điều hành, phản hồi HTTP |
| `source/condition` | Điều kiện tạo cảnh báo | Input HTTP vào truy vấn dựng bằng chuỗi |
| `severity` | Độ nghiêm trọng theo quy tắc/công cụ | `WARNING`, `ERROR` hoặc mức riêng của tool |
| `confidence` | Độ chắc của giả thuyết phát hiện | Cao/trung bình/thấp nếu có tiêu chí đánh giá |
| `policy_action` | Cách pipeline xử lý | Thông báo, yêu cầu triage, chặn sau khi xác minh |
| `owner/reviewer` | Người duy trì rule và người xử lý cảnh báo | Tech lead, AppSec, owner module |
| `tests/version` | Mẫu dương tính/âm tính và version rule | `rules/security.yml` + bộ mẫu test |

Không nên tái sử dụng cùng một `rule_id` cho hai rule khác mục tiêu hoặc đổi ý nghĩa một rule mà không review ảnh hưởng tới baseline. Nếu một rule có ích cho cả chất lượng và bảo mật, xác định **mục tiêu chính** cùng cách đưa kết quả vào từng gate để tránh **đếm trùng như hai lỗ hổng khác nhau**.

### 4.1. Ví dụ phân loại dựa trên nguyên nhân

Giả sử repository chứa những đoạn mã:

```js
function listProducts(products) {
  const unusedCounter = 0;
  console.log('Listing products');
  return products.map((item) => item.name);
}

async function getUser(req, db) {
  const id = req.query.id;
  const sql = `SELECT id, email FROM users WHERE id = ${id}`;
  return db.query(sql);
}
```

`unusedCounter` là ứng viên cảnh báo **quality** vì biến không được dùng, ảnh hưởng khả năng đọc hoặc báo hiệu code thừa. `console.log('Listing products')` thường là vấn đề quy ước log, nhưng nếu log thực tế ghi **token, cookie hoặc dữ liệu cá nhân**, nó có thể trở thành vấn đề **security/privacy**. Ở hàm `getUser`, đầu vào `req.query.id` tham gia tạo cú pháp truy vấn SQL; đây là giả thuyết **SQL Injection** cần xác minh và sửa bằng **tham số hóa**, đồng thời kiểm tra quyền đọc email người dùng.

Không nên nói “vì đoạn code có dấu backtick nên chắc chắn SQL Injection”. Kết luận phụ thuộc việc dữ liệu có thể điều khiển cú pháp SQL, loại driver, kiểu dữ liệu và những ràng buộc trên đường đi.

## 5. Ví dụ cấu hình Semgrep: rule chất lượng mã

**Semgrep** dùng mẫu cú pháp để tìm các cấu trúc trong những ngôn ngữ được hỗ trợ. Một rule chất lượng đơn giản dành cho JavaScript có thể cảnh báo việc gọi `console.log(...)` trong mã ứng dụng, nếu nhóm đã thống nhất dùng logging có cấu trúc ở môi trường production:

```yaml
rules:
  - id: quality-avoid-console-log
    languages: [javascript]
    severity: WARNING
    message: Dùng logger có cấu trúc thay cho console.log trong mã ứng dụng.
    pattern: console.log(...)
```

**Điều kiện áp dụng:** rule có mục tiêu *quality/operability*, không chứng minh một lỗ hổng. Cần cấu hình phạm vi để tránh sample code, test fixture và công cụ nội bộ nơi `console.log` được cho phép theo chính sách. Có thể đánh giá cảnh báo mới trong pull request, hướng developer tới API log được chuẩn hóa và tránh chặn phát hành do code có chủ đích nằm ngoài phạm vi.

Lệnh minh họa khi đã cài CLI và lưu rule tại `rules/quality.yml`:

```bash
semgrep scan --config rules/quality.yml --json --output quality-report.json .
```

File JSON là **bằng chứng rule đã phát hiện cấu trúc nào**, chưa nói code có tuân thủ mọi yêu cầu chất lượng. Có thể chạy formatter, type checker, test coverage và phép đo code smell khác song song; Semgrep không nhất thiết thay thế các công cụ chuyên trách đó.

## 6. Ví dụ cấu hình Semgrep: rule có mục tiêu bảo mật

Một rule **security** phải gắn với giả thuyết nguy cơ cụ thể. Ví dụ, gọi `eval(...)` với input không tin cậy là mẫu đáng nghi vì `eval` có thể thực thi nội dung dưới dạng mã JavaScript. Để bắt đầu rà soát, có thể dùng rule cấu trúc:

```yaml
rules:
  - id: security-review-eval
    languages: [javascript]
    severity: ERROR
    message: Kiểm tra nguồn dữ liệu đi vào eval và loại bỏ khả năng thực thi mã không tin cậy.
    pattern: eval(...)
```

Điểm khác rule ở phần 5 nằm ở **mục tiêu và quy trình triage**: `eval(...)` có nguy cơ thực thi mã không mong muốn, nhưng rule đơn giản chỉ nhận diện lời gọi. Nếu đối số là một biểu thức hằng, mức rủi ro khác với trường hợp đối số đi từ `req.body`. Rule cũng có thể bỏ sót alias hoặc dạng thực thi động khác. Không nên gán mọi alert này thành **lỗ hổng đã khai thác được** chỉ vì `severity: ERROR`.

Lệnh minh họa (khi rule lưu tại `rules/security.yml`):

```bash
semgrep scan --config rules/security.yml --json --output security-report.json .
```

### 6.1. Từ mẫu cú pháp tới dữ liệu không tin cậy

Khi muốn xác minh khả năng input đi từ **source** đến **sink**, có thể cấu hình phân tích luồng dữ liệu/taint nếu công cụ và ngôn ngữ hỗ trợ. Khái niệm chung:

```text
Source:      req.query, req.body, HTTP headers hoặc dữ liệu bên ngoài
Propagation: gán biến, nối chuỗi, gọi hàm, trả về giá trị
Sink:        câu SQL dựng động, gọi lệnh hệ thống, render HTML không an toàn
Sanitizer:   kiểm soát phù hợp với chính sink và ngữ cảnh sử dụng
Output:      đường đi source → sink đáng xác minh
```

Một **taint path** giúp ưu tiên triage tốt hơn việc đếm tên API, nhưng vẫn là suy luận trên mô hình tĩnh. Chẳng hạn công cụ có thể không hiểu wrapper thư viện, nhánh bất khả thi hoặc cơ chế tham số hóa tự định nghĩa. Mỗi cảnh báo vẫn phải kiểm tra code và điều kiện thực tế, không chỉ đọc mức `ERROR`.

### 6.2. Sửa lỗi gốc trong ví dụ SQL

Ở đoạn `getUser` phần 4, nếu driver PostgreSQL hỗ trợ placeholder `$1`, cách sửa cơ bản là:

```js
async function getUser(req, db) {
  const rawId = req.query.id;
  if (typeof rawId !== 'string' || !/^[1-9]\d*$/.test(rawId)) {
    throw new Error('ID không hợp lệ');
  }

  return db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [rawId]
  );
}
```

Tham số hóa tách dữ liệu khỏi cú pháp SQL. Trong HTTP handler thật, cần chuyển lỗi thành response theo hợp đồng API, tránh phát lộ stack trace và kiểm tra người gọi **có quyền xem thông tin email** hay không. Việc code qua rule injection không tự giải quyết lỗi phân quyền.

## 7. CodeQL: phân biệt truy vấn chất lượng với truy vấn bảo mật

**CodeQL** xây cơ sở dữ liệu biểu diễn mã (tùy ngôn ngữ/cách build), sau đó chạy các truy vấn. Một truy vấn có thể tìm **bug pattern hoặc vấn đề chất lượng**, truy vấn khác theo dõi dữ liệu từ một nguồn HTTP đến điểm sử dụng nhạy cảm. Chọn đúng **bộ truy vấn (query suite/query pack)** và phạm vi là việc thiết lập quan trọng; không nên giả định mọi cấu hình mặc định đều chạy đồng thời mọi truy vấn security và quality.

| Yếu tố khi cấu hình CodeQL | Mục tiêu chất lượng | Mục tiêu bảo mật |
|---|---|---|
| Query cần chọn | Bug pattern, cấu trúc dễ lỗi, các kiểm tra reliability phù hợp | Injection, unsafe deserialization, data exposure, misuse of sensitive APIs... theo phạm vi được hỗ trợ |
| Dữ liệu phân tích | Source, kiểu, control flow và các quan hệ cần thiết | Source–sink, propagation, guard, framework models và các ràng buộc có liên quan |
| Kết quả ưu tiên | Lỗi logic hoặc độ bảo trì ảnh hưởng developer | Khả năng khai thác, tài sản bị ảnh hưởng và đường đi cần xác minh |
| Báo cáo | Vị trí, mô tả rule, mức nghiêm trọng theo query | Vị trí, mô tả, đôi khi có *path* hoặc các bước truyền dữ liệu |
| Xử lý thiếu model | Bổ sung query/test phù hợp với codebase | Đánh giá nguy cơ false negative do thiếu mô hình framework/library và test động bổ sung |

Luồng cấu hình khái niệm:

```text
Checkout đúng commit
  → Chọn ngôn ngữ và cách build/extract
  → Tạo CodeQL database
  → Chọn query suite / query pack theo mục tiêu
  → Chạy phân tích và xuất SARIF hoặc báo cáo phù hợp
  → Gắn phát hiện với commit, rule, phạm vi
  → Triage riêng quality và security
```

Trong GitHub code scanning, cần cấu hình phiên bản `github/codeql-action` hiện được hỗ trợ, quyền ghi kết quả, ngôn ngữ và cách build đúng với repository. Những tên query pack, khả năng mặc định và cách khai báo có thể thay đổi; tại dự án thực tế phải kiểm tra tài liệu/phiên bản công cụ đang triển khai. Không tự chọn một tên suite giả định rồi tuyên bố CI đã chạy các truy vấn bảo mật cần thiết.

### 7.1. Một phát hiện có nhiều bước không phải bằng chứng khai thác thành công

Khi CodeQL cung cấp các bước `HTTP input → service → repository → SQL`, đó là gợi ý để xem luồng dữ liệu giữa các hàm. Cần kiểm tra **ngữ cảnh gọi, nguồn dữ liệu thực sự không đáng tin, cơ chế sanitize/parameterization và đường đi có thể chạy**. Nếu query chỉ trả về vị trí một API nguy hiểm, không được mô tả kết quả đó như một chứng minh *interprocedural taint* hoàn chỉnh.

## 8. Phân loại severity, confidence và risk

Đây là ba khái niệm khác nhau, thường bị trộn lẫn khi kết hợp nhiều công cụ:

| Khái niệm | Nó mô tả điều gì? | Ví dụ |
|---|---|---|
| **Severity của rule** | Mức độ mà tác giả quy tắc/công cụ gán cho loại vấn đề | `ERROR` trong Semgrep, mức cảnh báo của query/tool |
| **Confidence** | Mức chắc chắn rằng cảnh báo tương ứng vấn đề đúng trong ngữ cảnh đang phân tích | Rule thấy đường input → SQL có đường đi rõ ràng; hoặc mẫu có khả năng khớp nhầm cao |
| **Risk trong sản phẩm** | Tác động và khả năng lỗ hổng xảy ra/được khai thác trên tài sản thực tế | Lộ dữ liệu tài chính trên API công khai khác với mã demo không triển khai |

Ví dụ một rule `security-review-eval` có `ERROR` là **metadata của rule**; nếu code chỉ dùng `eval` trong công cụ phát triển nội bộ không dùng dữ liệu không tin cậy, khả năng ảnh hưởng và chính sách có thể khác. Ngược lại, rule `WARNING` liên quan đến rò rỉ token từ một endpoint production có thể đáng ưu tiên hơn các lỗi code smell số lượng lớn.

Khi thống nhất gate, nên có **taxonomy nội bộ**, ví dụ:

- **`QUALITY_STYLE`**: quy ước và khả năng đọc mã; sửa tự động/kiểm tra review, thường không cần AppSec xác nhận.
- **`QUALITY_CORRECTNESS`**: lỗi khả năng hoạt động đúng hoặc lỗi runtime; có thể chặn build/test tùy tác động.
- **`SECURITY_POTENTIAL`**: phát hiện có giả thuyết rủi ro nhưng chưa đủ bằng chứng; cần triage, xác minh và chủ sở hữu.
- **`SECURITY_CONFIRMED`**: vấn đề bảo mật đã xác minh với tác động và điều kiện cụ thể; ưu tiên khắc phục theo mức rủi ro.
- **`BLOCKED`**: công cụ hoặc môi trường không chạy được; không phải trạng thái “không có lỗi”.

Các nhãn này là **quy ước minh họa của dự án**, không phải danh sách trạng thái mặc định do Semgrep, CodeQL hoặc GitHub cung cấp. Có thể dùng cách đặt tên khác, miễn định nghĩa rõ ràng và có thể truy vết.

## 9. Thiết kế quality gate và security gate riêng

Một **gate** là tập điều kiện mà pipeline kiểm tra trước khi chuyển sang giai đoạn tiếp theo. Không có lý do kỹ thuật nào bắt buộc hai gate phải có cùng ngưỡng.

| Tình huống | Quality gate mẫu | Security gate mẫu |
|---|---|---|
| Pull request thêm biến chưa dùng | Yêu cầu sửa vì vi phạm lint bắt buộc | Không có hành động nếu chưa có yếu tố bảo mật |
| Hàm có complexity tăng vượt ngưỡng | Hiển thị nợ kỹ thuật hoặc chặn theo chính sách team | Chỉ mở yêu cầu security nếu có đường đi rủi ro cụ thể |
| Mã ghép input HTTP trực tiếp vào SQL | Có thể báo code smell tùy công cụ | Tạo phát hiện cần xác minh; chặn khi xác nhận rủi ro thuộc ngưỡng chặn |
| Quét SAST không chạy do lỗi cấu hình | Ghi lỗi công cụ nếu ảnh hưởng quality check | `BLOCKED`, không chấp nhận là “0 security findings” |
| Rule security được xem là false positive | Không tính như quality bug | Đóng có lý do, bằng chứng, phạm vi cụ thể và người duyệt |
| Lỗi bảo mật mức cao đã xác minh còn mở | Các quality check khác có thể đã PASS | Chặn phát hành hoặc yêu cầu ngoại lệ được phê duyệt theo chính sách |

### 9.1. Ví dụ chính sách dự án, không phải tiêu chuẩn chung

Giả sử nhóm vận hành API thương mại quy định:

```yaml
# Pseudocode CHÍNH SÁCH NỘI BỘ, không phải file config chạy trực tiếp.
quality_gate:
  fail_on:
    - lint_required_rule_violation_on_changed_code
    - unit_tests_failed
  report_only:
    - technical_debt_in_existing_files

security_gate:
  fail_on:
    - new_confirmed_critical_or_high_finding
    - required_authz_test_failed
  require_review:
    - new_potential_security_finding
  blocked_is_pass: false
  exceptions_require:
    - approver
    - documented_reason
    - scope
    - expiry_date
```

Ví dụ này mô tả **quyết định của một đội dự án**, không phải cấu hình hợp lệ của một sản phẩm cụ thể. Trong CI thực, phải chuyển chính sách thành bước đánh giá trên **đầu ra đã chuẩn hóa**, kiểm tra exit code, thông tin quét thất bại và trạng thái ngoại lệ. Không nên kết luận một job đạt chỉ vì lệnh tạo ra file JSON có nội dung hoặc `exit code 0`: ngữ nghĩa exit code và chính sách phát hiện có thể khác nhau theo công cụ/flags.

### 9.2. Baseline để xử lý phát hiện cũ

Một codebase cũ có thể chứa nhiều cảnh báo chất lượng và bảo mật. **Baseline** giúp phân biệt phát hiện đã tồn tại với phát hiện mới trên commit/PR hiện tại. Có thể triển khai theo từng giai đoạn:

1. Ghi lại commit cơ sở, bộ quy tắc, phiên bản công cụ và phạm vi đã quét.
2. Triaging ngay các vấn đề bảo mật mức rủi ro cao trong baseline; không xem “lỗi cũ” là “lỗi được chấp nhận”.
3. Chặn **phát hiện mới** thuộc nhóm đã định để ngăn nợ kỹ thuật/rủi ro tăng.
4. Đặt kế hoạch xử lý **phát hiện cũ**, ưu tiên theo tác động và deadline riêng.
5. Khi thay rule, query pack hoặc công cụ, hiệu chỉnh baseline để tránh hiểu nhầm cảnh báo tăng vì thay đổi cách phát hiện.

Baseline là phương tiện quản lý, không phải **bảo chứng ứng dụng an toàn**. Không tự động suppress lỗ hổng nghiêm trọng chỉ vì nó tồn tại trước khi bắt đầu quét.

## 10. Quy trình CI/CD minh họa

Có thể chia phản hồi nhanh trên pull request và phép phân tích sâu ở nhánh chính/staging:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["Lint, format, type check"]
    B --> D["Quality gate"]
    D --> F{"Quality gate đạt?"}
    F -- Có --> C["SAST rule chất lượng và bảo mật"]
    C --> E["Triage các phát hiện security mới"]
    E --> G{"Security gate đạt?"}
    F -- Không --> H["Sửa mã và chạy lại"]
    G -- Không --> H
    G -- Có --> I["Build và unit tests"]
    I --> J["Phân tích chuyên sâu theo chính sách"]
    J --> K["Deploy staging với dữ liệu tổng hợp"]
    K --> L["DAST ZAP + API/authz tests"]
    L --> M["Đối chiếu rủi ro trước phát hành"]
    M --> N["Quyết định phát hành"]
    H --> A
```

Sơ đồ minh họa **chạy lần lượt hai gate** để thấy rõ điều kiện chuyển bước: quality gate đạt thì đánh giá security gate, và chỉ khi cả hai đạt mới tiếp tục. Pipeline thực có thể chạy job song song, nhưng phải cấu hình dependency và tổng hợp kết quả để cả hai gate đều được xét trước khi build hoặc phát hành. Khi kiểm thử DAST, chỉ quét host staging được phép, giới hạn tải và dùng dữ liệu tổng hợp; không chạy active scan tùy tiện lên production. Những phép kiểm phân quyền như khách hàng A đọc dữ liệu B cần **ca test có hai tài khoản**; ZAP Baseline đơn thuần không thay thế được.

### 10.1. Tách file cấu hình để reviewer dễ đọc

Một cách tổ chức trong repository (chỉ là ví dụ cấu trúc, không bắt buộc) là:

```text
rules/
  quality.yml      # Quy tắc chuẩn hóa và anti-pattern cho mã ứng dụng
  security.yml     # Quy tắc có giả thuyết rủi ro và yêu cầu triage
ci/
  quality-policy   # Chính sách chuyển kết quả linter/test thành quality gate
  security-policy  # Chính sách đánh giá phát hiện bảo mật, ngoại lệ và rủi ro
```

Cấu trúc file không tự tạo sự cách ly về bảo mật. Cần **quản lý quyền sửa rule, review thay đổi cấu hình, kiểm soát việc bỏ qua rule, kiểm tra rule hoạt động đúng** và ghi rõ phạm vi áp dụng. Một PR tự sửa `security-policy` để nới gate cần được người chịu trách nhiệm bảo mật xem xét theo quy trình của nhóm.

### 10.2. Giữ tính tái hiện và an toàn của pipeline

- **Phiên bản và phạm vi:** lưu commit SHA, tool version, rule/config version, ngôn ngữ, thư mục được quét và thư mục bị loại trừ.
- **Phân biệt trạng thái:** `PASS`, `FAIL`, `BLOCKED`, `NEEDS_REVIEW`; job lỗi không được quy đổi thành `PASS`.
- **Dữ liệu nhạy cảm:** giới hạn quyền truy cập SARIF/JSON/report, che credential, token và dữ liệu cá nhân trong artifact.
- **Quyền CI:** job chạy mã PR không đáng tin cậy không nên có secret production; credential nên tối thiểu và có phạm vi theo môi trường.
- **Thời gian và hiệu suất:** chạy kiểm tra nhanh trên PR, kiểm tra tốn tài nguyên theo nhánh/lịch nếu phù hợp; không để thay đổi code chưa được quét đi thẳng tới phát hành.
- **Ngoại lệ:** lưu người duyệt, lý do, phạm vi rule/vị trí, ngày hết hạn và lịch xem lại; không tắt cả bộ quy tắc để “làm xanh” báo cáo.

## 11. Đọc, xác minh và xử lý cảnh báo sai

Quy trình triage có thể giống nhau ở bước thu thập thông tin, nhưng **tiêu chí kết luận** phải khác nhau theo loại phát hiện:

1. **Xác định loại:** rule là `quality`, `security` hay `both`? Cảnh báo mô tả code smell, lỗi runtime hay giả thuyết lỗ hổng?
2. **Đọc bằng chứng:** file, dòng mã, rule/query ID, source/sink nếu có, đường gọi liên quan, dữ liệu và môi trường áp dụng.
3. **Kiểm tra tính khả thi:** lời gọi có được thực thi, input có không đáng tin, dữ liệu có đi qua guard/sanitizer phù hợp và code có deploy thật không?
4. **Đánh giá tác động:** dữ liệu/tài sản nào bị ảnh hưởng, người gọi cần quyền gì, điều kiện khai thác ra sao, có cơ chế bảo vệ bổ sung nào?
5. **Tái hiện an toàn:** dùng test cục bộ hoặc staging có dữ liệu/tài khoản tổng hợp; không thử trên hệ thống ngoài phạm vi được phép.
6. **Ra quyết định:** sửa, đánh dấu false positive có bằng chứng, ghi chưa đủ bằng chứng hoặc xử lý ngoại lệ rủi ro có thời hạn.
7. **Đóng vòng:** thêm regression test, quét lại và lưu kết quả trên commit/phiên bản đã sửa.

### 11.1. Ví dụ một cảnh báo chất lượng

Rule `quality-avoid-console-log` phát hiện lệnh `console.log('Starting test fixture')` trong một file chỉ dùng để chuẩn bị môi trường kiểm thử. Nếu chính sách chỉ cấm `console.log` ở mã ứng dụng production, đây có thể là **cảnh báo ngoài phạm vi**, cần cập nhật điều kiện quét hoặc exclude chính xác. Không nhất thiết tạo ticket lỗ hổng bảo mật.

### 11.2. Ví dụ một cảnh báo bảo mật

Rule báo `db.query(sql)` và gợi ý SQL Injection. Nếu `sql` được xây từ một hằng số cố định hoặc driver đã tham số hóa đúng thông qua wrapper được kiểm tra, có thể là **false positive của rule**. Nếu input HTTP được ghép thành cú pháp truy vấn mà không có cơ chế tách dữ liệu, cần xem xét như vấn đề bảo mật thật. Kết luận dựa trên **source, propagation, sink, ngữ nghĩa driver và đường đi có thể chạy**, không chỉ vì một chuỗi chứa chữ `SQL`.

### 11.3. Khi nào cần DAST để xác minh?

Với phát hiện về header/cookie, XSS hoặc hành vi endpoint, **OWASP ZAP** hoặc bài kiểm thử HTTP trên staging có thể giúp quan sát phản hồi thực tế. Với lỗi quyền sở hữu tài nguyên, cần test API có tài khoản A/B và dữ liệu riêng của mỗi tài khoản. Tuy vậy, **không tái hiện được bằng DAST chưa đủ chứng minh SAST sai**: endpoint có thể chưa được khám phá, cần đăng nhập hoặc phụ thuộc trạng thái chưa được thiết lập. Một số lỗi chỉ lộ trong cấu hình production khác staging; cần ghi rõ khoảng trống còn lại.

## 12. Đo lường hai nhóm mà không tạo động cơ sai

Các thước đo nên phản ánh mục tiêu, có mẫu số và giới hạn rõ ràng:

| Nhóm | Chỉ số hữu ích | Điều cần tránh |
|---|---|---|
| Chất lượng | Tỷ lệ PR đạt lint/type check, lỗi mới, tỷ lệ test thất bại, nợ kỹ thuật theo mức ưu tiên | Đánh đồng số dòng code nhiều với chất lượng thấp |
| Bảo mật | Thời gian từ phát hiện đến triage, thời gian sửa lỗi đã xác minh, số rủi ro cao còn mở, độ bao phủ endpoint nhạy cảm | Đo bảo mật chỉ bằng “0 SAST alerts” |
| Độ tin cậy công cụ | Tỷ lệ job quét hoàn tất, số file/ngôn ngữ được phân tích, false positive rate trên nhóm đã triage | Tính job bị timeout thành kết quả sạch |
| Tính hiệu quả quy trình | Phần phát hiện có owner, bằng chứng, kết quả retest và ngoại lệ còn hiệu lực | Tạo nhiều ticket giống nhau mà không có hành động |

Nếu nhóm có 20 security findings nhưng chỉ 5 được xác minh và 15 chưa đủ thông tin, không nên trình bày “đang có 20 lỗ hổng đã được chứng minh”. Ngược lại, khi rule set chỉ quét một số thư mục, “không có phát hiện” không chứng minh các thư mục còn lại đã an toàn.

## 13. Bài thực hành: phân loại và đặt gate cho một pull request

Giả sử PR của dịch vụ đặt hàng có bốn phát hiện:

| ID | Kết quả quét | Thông tin bổ sung |
|---|---|---|
| `F-01` | Linter báo một import không dùng | Nằm trong mã production, không ảnh hưởng hành vi trực tiếp |
| `F-02` | Semgrep báo `console.log(...)` | Chỉ xuất hiện trong test helper |
| `F-03` | Security rule báo ghép `req.query.id` vào SQL | Endpoint đơn hàng đang triển khai trên staging |
| `F-04` | CodeQL nêu đường dữ liệu từ HTTP input tới hàm nhạy cảm | Đường đi qua wrapper riêng, chưa xác minh sanitization |

**Yêu cầu thực hành:**

1. Gắn `quality/security/both` cho mỗi phát hiện và nêu mục tiêu của rule.
2. Xác định phát hiện nào có thể tự sửa, phát hiện nào phải triage source–sink hoặc đường gọi.
3. Đề xuất trạng thái `PASS/FAIL/BLOCKED/NEEDS_REVIEW` cho **từng gate** nếu `F-01` còn mở, `F-02` ngoài phạm vi, `F-03` đã xác minh injection và `F-04` chưa đủ bằng chứng.
4. Thiết kế một test API trên staging dùng dữ liệu tổng hợp để xác minh `F-03`; nếu quy tắc đề cập phân quyền, bổ sung tài khoản A/B.
5. Viết mô tả ngoại lệ tối thiểu cho trường hợp rule sai: rule ID, vị trí, lý do, bằng chứng, người duyệt và thời hạn xem lại.

**Hướng giải:** `F-01` là quality, xử lý theo policy lint của nhóm. `F-02` cũng thuộc quality và có thể ngoài phạm vi chính sách nếu test helper được miễn. `F-03` là security, cần sửa truy vấn bằng tham số hóa và kiểm thử lại; nếu đã xác minh, nó có thể chặn security gate theo quy định. `F-04` là security finding **cần xem xét**; phải đọc wrapper và đường đi dữ liệu trước khi kết luận, không tự đóng do “đã có F-03”. Hai gate có thể đưa ra kết quả khác nhau; release gate tổng hợp cả **điều kiện bắt buộc và rủi ro còn mở**.

## 14. Checklist thiết lập SAST trong dự án

- [ ] Xác định codebase, ngôn ngữ, framework và các thư mục/nhánh cần kiểm tra.
- [ ] Phân loại rule/query theo **mục tiêu chất lượng, bảo mật hoặc cả hai**.
- [ ] Với rule security, ghi rõ source, sink, điều kiện, loại tài sản và giới hạn của phép phân tích khi có thể.
- [ ] Tách báo cáo và chính sách xử lý của **quality gate** và **security gate**.
- [ ] Có quy tắc triage severity, confidence, risk và cách xử lý false positive/false negative.
- [ ] Có bộ mẫu kiểm tra rule với trường hợp **phải phát hiện** và **không được phát hiện**.
- [ ] Quy định baseline, phát hiện mới/cũ, owner, thời hạn xử lý và ngoại lệ có hạn.
- [ ] Chạy Semgrep/CodeQL với cấu hình được quản lý phiên bản và log phạm vi quét.
- [ ] Kiểm tra job lỗi, timeout và file không được phân tích sẽ không bị tính là `PASS`.
- [ ] Bổ sung API test/DAST trên staging để xác minh những rủi ro phụ thuộc hành vi runtime.
- [ ] Giới hạn quyền của CI, bảo vệ token và làm sạch báo cáo trước khi chia sẻ.
- [ ] Có quy trình sửa nguyên nhân gốc, bổ sung regression test và quét lại bản đã sửa.

## 15. Tổng kết

**Cấu hình chất lượng mã** giúp phát triển phần mềm dễ đọc, nhất quán, ít lỗi và dễ bảo trì. **Cấu hình bảo mật** tìm những điểm có thể dẫn đến xâm phạm dữ liệu hoặc vượt qua ranh giới tin cậy, nên cần bằng chứng source–sink, đường đi hoặc hành vi ứng dụng để xác minh rủi ro. Hai loại kiểm tra bổ trợ nhau nhưng **không dùng chung một thước đo hay cùng một điều kiện chặn một cách máy móc**.

Trong **DEVSECOPS_SAST_DAST**, hãy cấu hình Semgrep/CodeQL theo mục tiêu và loại rủi ro, duy trì rule/query và baseline có phiên bản, tách quality/security gate, xử lý cảnh báo sai minh bạch và dùng **ZAP cùng các ca API test** khi cần nhìn ứng dụng đang chạy. Kết quả tốt là một pipeline cho biết **đã kiểm tra điều gì, phát hiện nào cần sửa, bằng chứng nào xác nhận đã sửa và phần nào chưa được kiểm chứng** — không đơn thuần là báo cáo xanh hoặc số lượng cảnh báo bằng không.
