# Tạo mẫu có lỗi và mẫu an toàn để kiểm thử quy tắc

## Mục tiêu bài học

Một quy tắc **SAST (Static Application Security Testing)** có thể tìm thấy đoạn mã trông đáng ngờ mà không cần chạy ứng dụng, nhưng để tin vào kết quả, nhóm phải chứng minh quy tắc **nhận ra trường hợp có lỗi** và **không cảnh báo nhầm trường hợp an toàn có cấu trúc gần giống**. Việc viết một rule rồi chạy trên repository thật, thấy vài cảnh báo và kết luận “rule hoạt động” là chưa đủ: rule có thể bỏ sót luồng dữ liệu qua biến trung gian, đánh dấu sai một lệnh đã tham số hóa, hoặc không chạy trên ngôn ngữ dự kiến.

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt SAST với **DAST (Dynamic Application Security Testing)**, thực hành đọc và xác minh phát hiện, xử lý cảnh báo sai, rồi tích hợp các kiểm tra vào CI/CD bằng công cụ như **Semgrep**, **CodeQL** và **ZAP**. Bài này tập trung vào **quy tắc SAST**: tạo các **mẫu có lỗi (positive/vulnerable)**, **mẫu an toàn (negative/safe)** và **mẫu biên (edge/near miss)** để kiểm thử rule một cách có phương pháp. Các ví dụ chủ yếu dùng JavaScript và Python, với dữ liệu giả và không yêu cầu kết nối tới ứng dụng thật.

Sau bài học, bạn có thể:

1. Đặc tả chính xác điều kiện rule phải cảnh báo, phạm vi ngôn ngữ/framework, giả định và giới hạn.
2. Xây bộ kiểm thử gồm ca dương, ca âm, ca biên, trường hợp đi qua biến/hàm và regression cho lỗi FP/FN.
3. Viết fixture có nhãn kỳ vọng, chạy thử **Semgrep** và hiểu mô hình **CodeQL query test** mà không nhầm công cụ báo lỗi với mã nguồn an toàn.
4. Phân biệt **false positive**, **false negative**, cảnh báo cần xác minh và thiếu độ bao phủ; đo chất lượng trên bộ dữ liệu đã gắn nhãn.
5. Đưa kiểm thử rule vào CI/CD với tiêu chí chặn, artifact, phê duyệt thay đổi và lưu bằng chứng.

## 1. Bắt đầu từ hợp đồng phát hiện, không phải cú pháp rule

Trước khi chọn `pattern` hay viết truy vấn CodeQL, hãy mô tả điều muốn phát hiện bằng các câu có thể kiểm chứng:

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Rủi ro** | Hành vi nào tạo lỗ hổng, có điều kiện nào cần đúng? | Dữ liệu do người dùng điều khiển được đưa tới API thực thi chuỗi JavaScript |
| **Ngôn ngữ/chế độ** | Parser, framework, phiên bản và loại mã được hỗ trợ? | JavaScript, một tập route Express giả lập |
| **Nguồn dữ liệu (source)** | Dữ liệu nào được xem là không tin cậy? | `req.query` hoặc dữ liệu request khác theo threat model |
| **Điểm nguy hiểm (sink)** | API nào thực sự có tác động bảo mật? | `eval(...)` khi đối số là chuỗi có thể chứa mã |
| **Biện pháp an toàn** | Điều kiện nào đủ để xem là safe? | Không thực thi chuỗi thành mã; dùng parser dữ liệu đúng mục đích |
| **Kỳ vọng rule** | Cảnh báo ở đâu, không cảnh báo ở đâu? | Dương: `eval(req.query.code)`; âm: `JSON.parse(req.query.code)` |
| **Giới hạn** | Rule không có trách nhiệm phát hiện trường hợp nào? | Rule cú pháp trực tiếp chưa đi qua biến trung gian hoặc callback |

Một rule có **phạm vi hẹp nhưng mô tả rõ** tốt hơn một rule tuyên bố phát hiện mọi lỗi injection nhưng chỉ tìm được một mẫu cú pháp. Nếu muốn mở rộng phạm vi, phải mở rộng cả **bộ mẫu kiểm thử**.

### 1.1. Định nghĩa một ca kiểm thử đúng

Một ca kiểm thử cần tối thiểu:

- **ID:** duy nhất, ổn định giữa các lần chạy.
- **Mục đích:** kiểm chứng tính chất nào của rule; lỗi hoặc hành vi an toàn nào?
- **Mã nguồn:** fixture tối giản, đúng cú pháp ngôn ngữ, không chứa secret hoặc dữ liệu thật.
- **Ground truth/kỳ vọng:** rule **phải** báo (positive) hay **không được** báo (negative), với giải thích bằng ngữ nghĩa.
- **Vị trí cảnh báo:** dòng/biểu thức/kết quả cần so khớp; nhiều rule có thể chọn vị trí báo khác nhau.
- **Điều kiện:** phiên bản công cụ, rule, ngôn ngữ, framework, giả định về source/sink và sanitizer.
- **Kết quả thực tế:** output và trạng thái test, kèm ghi chú nếu khác kỳ vọng.

“Mẫu có lỗi” là đoạn mã **có hành vi nguy hiểm theo threat model đã định**, không chỉ là đoạn được scanner gắn nhãn cảnh báo. “Mẫu an toàn” là đoạn **không vi phạm điều kiện của rule theo những giả định đã xác minh**, không có nghĩa đoạn đó an toàn tuyệt đối trước mọi kiểu tấn công.

### 1.2. Tách phát hiện pattern và phát hiện luồng dữ liệu

Hai hợp đồng thường gặp:

1. **Pattern rule:** phát hiện cấu trúc cú pháp xác định; ví dụ `eval(req.query.code)` đúng cấu trúc gọi trực tiếp. Nó không bắt buộc tìm được `const x = req.query.code; eval(x)`.
2. **Taint/data-flow rule:** theo dõi dữ liệu từ nguồn đến sink, có thể phát hiện qua một số phép gán và wrapper trong phạm vi engine hỗ trợ. Kết quả phụ thuộc mô hình truyền dữ liệu, sanitizer, độ sâu và ngôn ngữ.

Nếu kiểm thử một rule kiểu 1 bằng kỳ vọng của kiểu 2, sẽ ghi **false negative sai theo đặc tả**. Ngược lại, nếu tài liệu sản phẩm quảng bá rule bao phủ cả luồng gián tiếp mà chỉ có test trực tiếp, bộ kiểm thử lại **chưa đủ**.

## 2. Bộ mẫu chuẩn cần ba nhóm và nhiều biến thể

### 2.1. Positive — mẫu có lỗi mà rule phải tìm

Mẫu positive thường có:

- **Lỗi trực tiếp:** nguồn không tin cậy đi thẳng vào sink, không có cơ chế bảo vệ.
- **Qua biến trung gian:** một hoặc nhiều phép gán, đổi tên biến, tách biểu thức.
- **Qua hàm/helper:** source và sink nằm ở hai hàm hoặc hai module.
- **Qua nhánh và điều kiện:** dữ liệu nguy hiểm xuất hiện sau một số nhánh, vòng lặp hoặc callback.
- **Qua API tương đương:** các overload/wrapper khác nhau nhưng cùng ngữ nghĩa nguy hiểm.
- **Trường hợp biên:** nguồn/sink được viết dưới cú pháp khác như destructuring hoặc template string khi hợp đồng rule bao gồm.

Một mẫu **đúng là có lỗi** không nhất thiết phải được mọi công cụ phát hiện. Tập mẫu giúp chỉ ra khác biệt giữa khả năng rule đang có và khả năng nhóm mong muốn.

### 2.2. Negative — mẫu an toàn mà rule phải bỏ qua

Mẫu negative nên **trông giống positive** để kiểm tra rule phân biệt đúng nguyên nhân:

- Cùng sink nhưng đầu vào là **hằng số** và nguồn không tin cậy không liên quan, nếu hợp đồng quy tắc chỉ nhắm tới taint.
- Cùng dữ liệu request nhưng dùng **API xử lý dữ liệu** thay vì API thực thi mã.
- Cùng câu SQL, một bản ghép giá trị vào cú pháp và một bản **bind parameters** đúng với driver.
- Cùng hàm nhưng có **kiểm soát thực sự hiệu quả** theo ngữ nghĩa API; không lấy sự tồn tại của tên hàm `sanitize` làm bằng chứng tự động.
- Biến có tên như `userInput` nhưng giá trị đến từ nguồn tin cậy được chứng minh, hoặc đường chạy không thể dẫn đến sink.
- Các cấu trúc lân cận: comment, string literal, tên hàm tương tự nhưng không phải API nguy hiểm.

Không nên tạo negative chỉ bằng cách **xóa hẳn sink khỏi mã**. Ví dụ positive chứa `eval(...)` còn negative chỉ có `console.log(...)` quá dễ; cần thêm negative “gần trúng” để phát hiện lỗi so khớp quá rộng.

### 2.3. Edge/near miss — mẫu xác định ranh giới

Mẫu biên có thể dương hoặc âm, nhưng cần ghi rõ:

| Biến thể | Vì sao cần kiểm tra? | Kỳ vọng cần xác định từ đặc tả |
| --- | --- | --- |
| Đổi tên biến `req` thành `request` | Rule hard-code tên biến sẽ bỏ sót | Dương nếu rule tuyên bố nhận diện source theo ngữ nghĩa, không chỉ tên |
| Gán `req.query.code` vào biến `payload` | Đòi truyền taint qua phép gán | Dương cho rule taint, ngoài phạm vi rule pattern trực tiếp |
| Truyền qua helper một cấp | Phát hiện giới hạn phân tích liên thủ tục | Dương nếu rule hỗ trợ helper tương ứng |
| Sink trong nhánh không bao giờ chạy | Phân biệt khả năng cú pháp và tính khả thi runtime | Theo đặc tả của loại rule; không tự ép là safe |
| Giá trị đã xử lý bằng bộ lọc tùy ý | Kiểm tra model của sanitizer, tránh tin vào tên hàm | Chưa đủ nhãn nếu chưa chứng minh hiệu lực |
| Cùng API nhưng literal thay input | Kiểm tra FP của rule taint | Âm đối với hợp đồng “tainted input to sink” |
| Hai nguồn dữ liệu, chỉ một nguồn không tin cậy | Kiểm tra rule có theo dõi đúng nguồn không | Theo nhánh và sink được chỉ rõ |
| Mã chạy trong framework/DSL khác | Kiểm tra parser và mô hình framework | Đánh dấu thiếu hỗ trợ nếu scanner không parse |

**Đừng đưa ca chưa xác minh vào nhóm safe chỉ để tăng số lượng negative.** Có thể ghi `NEEDS_REVIEW` và xử lý riêng cho đến khi có bằng chứng.

## 3. Thiết kế ma trận kiểm thử có thể truy vết

Ví dụ mục tiêu: phát hiện dữ liệu đầu vào request được đưa vào `eval`. Đây là một hợp đồng hẹp nhằm phục vụ thực hành viết rule, không phải phát hiện mọi loại JavaScript code injection.

| ID | Tình huống kiểm tra | Kỳ vọng với rule pattern trực tiếp | Kỳ vọng với rule taint có mô hình phù hợp |
| --- | --- | --- | --- |
| P-01 | `eval(req.query.code)` | Báo | Báo |
| P-02 | `eval(req.query.payload)` | Báo nếu metavariable nhận property | Báo |
| P-03 | `const x = req.query.code; eval(x)` | Không bảo đảm; ghi giới hạn | Báo nếu theo được phép gán |
| P-04 | `const x = request.query.code; eval(x)` | Không bảo đảm nếu hard-code `req` | Báo nếu source model bao phủ `request` |
| P-05 | Giá trị qua helper tới `eval` | Không bảo đảm | Phụ thuộc engine và model liên thủ tục |
| N-01 | `JSON.parse(req.query.code)` | Không báo | Không báo đối với sink `eval` |
| N-02 | `eval("2 + 2")` | Không báo theo source pattern | Không báo theo hợp đồng taint request |
| N-03 | `console.log(req.query.code)` | Không báo | Không báo đối với sink `eval` |
| E-01 | Tệp dùng cú pháp JavaScript chưa được parser hiểu | Không kết luận âm tính | Không kết luận âm tính |
| E-02 | Cú pháp hoặc sink được viết qua wrapper mới | Phải cập nhật đặc tả/model | Phải cập nhật model hoặc ghi gap |

**Quan trọng:** `eval("2 + 2")` là âm tính **đối với rule “request data to eval”**, không phải khuyến nghị dùng `eval` trong ứng dụng. Một tổ chức có thể có **rule thứ hai cấm mọi lời gọi `eval`**, khi đó cùng đoạn mã phải được gắn nhãn khác cho rule thứ hai.

## 4. Ví dụ thực hành 1 — Rule Semgrep theo pattern

Semgrep hỗ trợ các **rule pattern** dùng cú pháp nguồn, thuận tiện cho bài tập kiểm thử với các mẫu ngắn. Ta bắt đầu bằng rule minh họa chỉ tìm lời gọi trực tiếp đưa query param vào `eval`.

### 4.1. Rule đơn giản có phạm vi hẹp

~~~yaml
# rules/js-direct-request-eval.yml
rules:
  - id: js-direct-request-eval
    languages:
      - javascript
    severity: ERROR
    message: "Request query data passed directly to eval; avoid executing untrusted code."
    pattern: eval(req.query.$FIELD)
~~~

Đặc điểm:

- `languages` chỉ khai báo JavaScript; file TypeScript hay ngôn ngữ khác cần được đánh giá và cấu hình riêng theo parser/rule.
- `$FIELD` là metavariable để nhận tên thuộc tính trong cú pháp mẫu; **không** suy ra mọi biến mang ý nghĩa “request”.
- Rule không theo dõi dữ liệu qua phép gán, hàm hay các tên biến thay thế.
- Mức `ERROR` phản ánh chính sách của rule, **không** tự chứng minh khả năng khai thác.

Các ví dụ và lệnh cần được kiểm tra với phiên bản Semgrep thực tế; quy tắc đang minh họa cách thiết kế mẫu, không phải một bộ phát hiện injection hoàn chỉnh.

### 4.2. Fixture dương/âm có chú thích

Trong bố cục thử nghiệm Semgrep thường dùng, file test nằm cùng khu vực với rule và chứa chú thích kỳ vọng `ruleid` / `ok` cho từng dòng. Ví dụ:

~~~text
rules/
  js-direct-request-eval.yml
  js-direct-request-eval.js
~~~

~~~javascript
// rules/js-direct-request-eval.js
function directVulnerable(req) {
  // ruleid: js-direct-request-eval
  eval(req.query.code);
}

function secondProperty(req) {
  // ruleid: js-direct-request-eval
  eval(req.query.payload);
}

function parseDataInstead(req) {
  // ok: js-direct-request-eval
  return JSON.parse(req.query.code);
}

function harmlessLogging(req) {
  // ok: js-direct-request-eval
  console.log(req.query.code);
}

function constantExpression() {
  // ok: js-direct-request-eval
  eval("2 + 2"); // Chỉ là kiểm thử âm đối với rule này, không nên dùng eval.
}
~~~

Chạy kiểm thử rule bằng cú pháp CLI được phiên bản công cụ hỗ trợ, ví dụ:

~~~sh
# Trong thư mục dự án có sẵn rules/:
semgrep --test --config ./rules

# Khi cần quan sát findings thông thường trên riêng fixture:
semgrep scan --config ./rules/js-direct-request-eval.yml \
  ./rules/js-direct-request-eval.js
~~~

Tùy phiên bản Semgrep, cú pháp `semgrep test` hoặc cờ cho test mode có thể khác. Xác nhận `semgrep --help`/`semgrep test --help` của bản được cài. **Chế độ scan bình thường** chỉ tạo finding, còn **chế độ rule test** đối chiếu finding với chú thích kỳ vọng; hai thao tác không thay thế nhau.

Nếu tất cả ca chú thích đi qua, chỉ có thể kết luận rule đáp ứng **những ví dụ đã đưa vào**. Không được kết luận không có false negative trên codebase lớn hoặc ngôn ngữ khác.

### 4.3. Trường hợp rule pattern bị bỏ sót

~~~javascript
function indirectVulnerable(req) {
  const userCode = req.query.code;
  eval(userCode);
}
~~~

Về ngữ nghĩa, dữ liệu request vẫn tới sink nguy hiểm. Nhưng rule chỉ tìm mẫu `eval(req.query.$FIELD)`, nên **không được kỳ vọng** tìm đường qua biến `userCode`. Đây là **lỗ hổng bao phủ của rule so với mục tiêu phát hiện rộng hơn**, không phải lỗi của parser hay dữ liệu test.

Khi bổ sung kỳ vọng “theo dõi qua biến trung gian”, hãy chuyển sang mô hình taint hoặc xây thêm rule thích hợp, đồng thời cập nhật test suite. Không gắn chú thích `ok` cho trường hợp thật sự nguy hiểm chỉ để bộ test pattern hiện tại báo xanh.

## 5. Ví dụ thực hành 2 — Mở rộng kiểm thử cho Semgrep taint

Phân tích taint mô tả **source**, **sink** và có thể thêm **sanitizer/propagator** tùy ngữ nghĩa và khả năng của engine. Rule đơn giản dưới đây minh họa ý tưởng: dữ liệu từ `req.query` không nên tới `eval`, kể cả qua biến trung gian.

### 5.1. Rule taint minh họa

~~~yaml
# rules/js-tainted-query-eval.yml
rules:
  - id: js-tainted-query-eval
    languages: [javascript]
    severity: ERROR
    message: "Untrusted query data flows into eval."
    mode: taint
    pattern-sources:
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: eval($CODE)
~~~

Rule mô hình hóa **đúng biến có tên `req`** và đường thuộc tính `req.query`; không tự động bao phủ mọi framework, alias của request object, nguồn `req.body` hay dữ liệu từ database. Nó cũng chưa mô hình hóa sanitizer chuyên biệt. Kết quả tracing phụ thuộc phiên bản engine và semantics của rule; **phải chạy test fixture để xác nhận** thay vì dự đoán chắc chắn từ cú pháp YAML.

### 5.2. Fixture cho source–sink trực tiếp và qua biến

~~~javascript
// rules/js-tainted-query-eval.js
function direct(req) {
  // ruleid: js-tainted-query-eval
  eval(req.query.script);
}

function throughAssignment(req) {
  const input = req.query.script;
  // ruleid: js-tainted-query-eval
  eval(input);
}

function parseInstead(req) {
  const data = req.query.script;
  // ok: js-tainted-query-eval
  return JSON.parse(data);
}

function literalValue() {
  // ok: js-tainted-query-eval
  eval("1 + 1"); // Negative theo mô hình taint, không khuyến nghị dùng eval.
}
~~~

Kiểm tra hai yếu tố riêng: **rule parse hợp lệ** và **engine thực sự tạo đúng findings tại các dòng có chú thích**. Nếu ca `throughAssignment` không đạt, tìm nguyên nhân: phiên bản Semgrep, vị trí source/sink match, mô hình truyền dữ liệu và phạm vi phân tích. Không tự sửa ground truth từ positive thành negative.

### 5.3. Test nâng cao khi tăng phạm vi

Khi nhu cầu sản phẩm yêu cầu phát hiện qua nhiều tên biến, thêm các nhóm test độc lập:

| Test | Lý do có ích | Cách xử lý kỳ vọng |
| --- | --- | --- |
| `request.query.x` thay vì `req.query.x` | Source model hard-code biến | Mở rộng model nếu tên biến không có ý nghĩa bảo mật |
| `req.body.x` | Nguồn dữ liệu request khác | Thêm source có chủ đích khi có threat model |
| Gán qua 2–3 biến | Kiểm tra propagation | Positive nếu rule cam kết theo chuỗi gán |
| Qua helper một hàm | Kiểm tra phân tích liên thủ tục | Positive chỉ khi engine/mode hỗ trợ hoặc có model phù hợp |
| `JSON.parse` rồi đưa object vào API xử lý dữ liệu | Phân biệt parse data với code execution | Không cảnh báo nếu không tới sink nguy hiểm |
| Sanitizer được chứng minh có tác dụng đúng ngữ cảnh | Giảm FP | Negative sau khi xác nhận semantics, không chỉ vì tên hàm |
| Hàm tên `eval` do thư viện khác định nghĩa | Kiểm tra phân giải symbol | Dựa vào API thật, namespace và rule contract |
| Escape hoặc mã hóa không đúng ngữ cảnh | Tránh FP suppression tùy tiện | Vẫn positive nếu đường tới sink còn nguy hiểm |

Không giả định các biến đổi như `trim`, `replace`, `escapeHTML` hay `encodeURIComponent` làm dữ liệu **an toàn để thực thi như code**. Sanitizer phải được đánh giá theo **sink cụ thể**.

## 6. Ví dụ thực hành 3 — Mẫu SQL injection có lỗi và mẫu tham số hóa an toàn

Một cặp mẫu tốt phải khác nhau ở **cơ chế gây lỗi**, không chỉ ở tên hàm. Ví dụ Python bên dưới giả định `user_id` đến từ yêu cầu bên ngoài và `conn` là kết nối **SQLite**:

~~~python
# positive: input được ghép vào cấu trúc SQL.
def unsafe_lookup(conn, user_id):
    statement = "SELECT id FROM users WHERE id = '" + user_id + "'"
    return conn.execute(statement)


# negative: dấu ? là placeholder của SQLite, dữ liệu được bind riêng.
def safe_lookup(conn, user_id):
    statement = "SELECT id FROM users WHERE id = ?"
    return conn.execute(statement, (user_id,))
~~~

**Vì sao khác nhau?** Ở hàm đầu, dữ liệu có thể thay đổi chuỗi SQL được thực thi. Ở hàm thứ hai, khi dùng đúng API binding của SQLite, giá trị được truyền dưới dạng parameter thay vì trở thành cú pháp SQL.

Mẫu kiểm thử nên bao gồm:

1. Dương trực tiếp: ghép input ngay tại lời gọi `execute`.
2. Dương gián tiếp: ghép input vào `statement` rồi mới gọi `execute`.
3. Âm gần giống: cùng truy vấn, cùng input, nhưng binding qua placeholder.
4. Âm với hằng số: câu SQL tĩnh và parameter không đến từ nguồn không tin cậy.
5. Biên: query qua helper/ORM wrapper, cấu trúc truy vấn động chỉ dùng danh sách cột được whitelist; cần xác minh semantics.
6. Ngoài phạm vi: API driver khác dùng placeholder khác, phải có fixture riêng thay vì áp quy tắc của SQLite cho mọi DB.

**Không nên xem việc xóa dấu nháy, dùng regex, escape tùy ý hoặc thay thế ký tự là một negative an toàn** nếu chưa chứng minh cách đó bảo vệ đúng ngữ nghĩa SQL của driver. DAST như ZAP có thể giúp xác minh phản ứng runtime của endpoint đã được ủy quyền, nhưng **không tự thay thế** bộ test rule SAST ở mức source/sink.

### 6.1. Định nghĩa nhãn theo ngữ nghĩa, không theo kết quả scanner

| Ca | Mã thay đổi gì? | Nhãn hợp lý | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| SQL ghép input vào chuỗi | Tham số vào cú pháp query | Positive | Input không tin cậy và sink thực hiện câu SQL |
| SQL bind theo đúng driver | Đưa input vào tuple parameters | Negative đối với SQL injection kiểu này | Driver thực sự bind thay vì nội suy chuỗi |
| Tên hàm `execute` nhưng không phải DB | Chỉ trùng tên API | Có thể negative | Kiểu đối tượng, ngữ nghĩa của hàm |
| Thư viện ORM wrapper nội bộ | Source/sink qua helper | Có thể positive hoặc negative | Wrapper làm gì với input? |
| Input từ cấu hình chỉ đọc | Không phải dữ liệu không tin cậy theo giả định | Cần xem xét | Trust boundary và khả năng thay đổi cấu hình |
| Không có source file do scanner bỏ qua | Không thể đánh giá | Coverage gap, **không** phải negative | Vì sao file/parser/build không được xử lý |

## 7. Với CodeQL: kiểm thử query bằng chương trình mẫu và kết quả kỳ vọng

CodeQL cho phép xây query dựa trên cơ sở dữ liệu mã, phù hợp với những phân tích cần xem source–sink, data flow, thư viện và liên kết giữa nhiều hàm. Trong quy trình phát triển query, **query test** thường có một chương trình mẫu, các query cần chạy và tệp kết quả kỳ vọng để so sánh.

### 7.1. Sơ đồ bộ test về mặt khái niệm

~~~text
security-query-pack/
  qlpack.yml                # Metadata pack theo phiên bản CodeQL dùng
  queries/
    MySecurityQuery.ql      # Query đang được phát triển
  test/
    my-security-query/
      test.js               # Các ca vulnerable/safe, có vị trí ổn định
      MySecurityQuery.qlref # Tham chiếu query cần test (nếu dùng bố cục này)
      MySecurityQuery.expected
~~~

Đây là **sơ đồ minh họa**, không phải pack hoàn chỉnh có thể chạy nguyên xi. Vị trí query, tên `.qlref`, cấu trúc `.expected` và yêu cầu tạo database cho test phụ thuộc **loại query, ngôn ngữ và phiên bản CodeQL**; kiểm tra hướng dẫn của đúng CLI/pack đang dùng.

Quy trình tổng quát:

1. Tạo fixture nhỏ, đúng ngôn ngữ và có những lỗi/thao tác an toàn tương phản.
2. Viết hoặc cập nhật query, xác định **vị trí kết quả** mong đợi, ví dụ dòng sink.
3. Chạy CodeQL query tests ở môi trường được phép, tạo/trích xuất database test nếu bộ test cần.
4. So kết quả thực tế với `.expected` (hoặc oracle định nghĩa trong harness).
5. Kiểm tra từng khác biệt: thiếu TP, thêm FP, thay đổi vị trí báo hay lỗi trích xuất.
6. Chỉ cập nhật golden expected sau khi người đánh giá **xác minh ngữ nghĩa**, không cập nhật tự động để “test pass”.

Ví dụ lệnh ở mức tổng quát:

~~~sh
# Chạy tại khu vực query pack được tổ chức cho phép:
codeql test run ./test/my-security-query
~~~

Cú pháp đường dẫn và tùy chọn phải kiểm tra theo `codeql test run --help` của phiên bản đang dùng. Nếu fixture không được parser/extractor xử lý thì **test harness lỗi**, không được tính là ca negative đã đi qua.

### 7.2. Positive/negative cho data-flow query

Giả sử query CodeQL tìm đường từ input HTTP đến sink SQL không tham số hóa:

- **Positive P1:** input vào trực tiếp một lời gọi xây câu SQL.
- **Positive P2:** input qua helper trước khi tới sink.
- **Positive P3:** input qua một lớp controller/service/repository có model phù hợp.
- **Negative N1:** cùng input nhưng dùng bind parameters đúng ngữ nghĩa.
- **Negative N2:** dữ liệu đi tới hàm ghi log, không tới sink SQL nguy hiểm.
- **Negative N3:** input được giới hạn thành kiểu hoặc tập giá trị thực sự không thể tạo cú pháp SQL nguy hiểm, với bằng chứng rõ ràng.
- **Edge E1:** source nằm ở framework khác chưa được mô hình hóa.
- **Edge E2:** wrapper hoặc sanitizer mới cần thêm model.

Với query chỉ cam kết **intra-procedural**, P2/P3 có thể là trường hợp mở rộng tương lai chứ chưa phải điều kiện pass. Với query đã cam kết interprocedural, đó là regression quan trọng. **Kỳ vọng được viết theo hợp đồng query**, không sao chép tùy tiện kỳ vọng từ Semgrep.

### 7.3. Đánh giá thay đổi query

Khi một bản sửa khiến `.expected` khác, có thể do:

| Khác biệt | Cách diễn giải |
| --- | --- |
| Mất một vị trí positive | Có thể FN; kiểm tra model source/sink, điều kiện cắt luồng |
| Có thêm kết quả ở negative | Có thể FP; kiểm tra API, sanitizer, alias, mô hình |
| Dịch dòng kết quả do fixture sửa | Có thể chỉ là thay đổi vị trí; xác minh trước khi sửa golden |
| Tăng số flow path cho cùng một sink | Có thể trùng một nguyên nhân gốc; xác định đơn vị đếm |
| Query/test không chạy được | Lỗi pack, dependency, extractor, build hoặc query; không tính TP/FP |
| Result thiếu vì ngôn ngữ/module không trích xuất | Coverage gap, không phải “không có lỗ hổng” |

## 8. Mở rộng bộ kiểm thử bằng biến đổi có kiểm soát

Để tránh rule chỉ “học thuộc” một đoạn mã mẫu, hãy dùng các biến đổi vẫn giữ nguyên hoặc thay đổi có chủ ý **ngữ nghĩa bảo mật**.

### 8.1. Biến đổi giữ nguyên lỗi (positive-preserving)

Khi hợp đồng rule không phụ thuộc tên biến hoặc định dạng, những thay đổi sau **nên giữ nguyên nhãn positive**:

- Đổi tên biến, chia biểu thức thành nhiều dòng hoặc thêm comment.
- Di chuyển source tới một phép gán tương đương.
- Đổi cách viết literal/số khoảng trắng mà ngữ nghĩa không đổi.
- Đưa lời gọi vào nhánh `if` có thể đi tới.
- Thêm wrapper truyền nguyên đối số, nếu rule đã hứa hỗ trợ liên thủ tục.
- Chuyển giữa những API cùng ngữ nghĩa được liệt kê chính thức trong rule.

Ví dụ:

~~~javascript
function positiveOne(req) {
  eval(req.query.code);
}

function positiveTwo(req) {
  const input = req.query.code;
  eval(input);
}
~~~

Hai hàm đều có rủi ro trong mô hình “request data to eval”, nhưng **không nhất thiết cùng là positive đối với một rule pattern cú pháp hẹp**. Test phải chỉ rõ đang kiểm tra yêu cầu nào.

### 8.2. Biến đổi loại bỏ nguyên nhân lỗi (negative-preserving)

Ví dụ SQL injection: thay nối chuỗi bằng prepared statement và binding đúng API là thay đổi ngữ nghĩa bảo mật có chủ đích. Một rule được thiết kế để tìm SQL injection nên dừng cảnh báo khi thao tác đã được bảo vệ đúng cách.

Một cách tạo test hữu ích là giữ cố định **input, ý định truy vấn và tên hàm**, chỉ thay phần quyết định sự an toàn; điều này buộc rule phân biệt theo yếu tố thực sự liên quan.

### 8.3. Kiểm soát test flakiness và môi trường

Rule unit tests nên:

- Không phụ thuộc mạng, thời gian, biến môi trường bất định hoặc secret.
- Dùng dữ liệu giả cố định và phiên bản rule/query được ghim.
- Không cần chạy web server, database sản xuất hoặc công cụ DAST active.
- Tách trường hợp parser không hỗ trợ khỏi trường hợp quy tắc không match.
- Ghi nguồn và nhãn của fixture để tránh chỉnh sửa không có kiểm chứng.
- Đảm bảo positive control: nếu tất cả mẫu positive đều đột ngột không được báo, kiểm tra scanner/runner/rule load trước.

Tối giản fixture **không** có nghĩa bỏ mất điều kiện gây lỗi: một test không thể tái hiện trust boundary hoặc API thật có thể tạo ground truth sai.

## 9. Đọc kết quả test và xử lý FP/FN

### 9.1. Ma trận so sánh nhãn với kết quả

| Ground truth của fixture | Scanner báo | Kết luận |
| --- | --- | --- |
| Positive | Có cảnh báo đúng vị trí/loại đã định | **TP** |
| Positive | Không có cảnh báo | **FN** trong bộ mẫu và theo hợp đồng rule |
| Negative | Có cảnh báo không đúng theo đặc tả | **FP** |
| Negative | Không có cảnh báo | **TN** |
| Chưa gắn nhãn hoặc thiếu thông tin | Có hoặc không | **Chưa kết luận** |
| Tệp không parse/không được quét | Không có kết quả | **Coverage/test failure**, không tính TN |

Không được đổi ground truth để “sửa” số liệu nếu không có bằng chứng. Ngược lại, một trường hợp có lỗi nhưng **ngoài phạm vi đã công bố** không tự biến thành bug của rule; đó là **coverage gap hoặc yêu cầu mở rộng** phải được ghi riêng.

### 9.2. Các số đo có ý nghĩa khi test suite đã gắn nhãn

Trong một bộ mẫu nhỏ, giả sử có 16 ca positive và 12 ca negative. Scanner phát hiện đúng 13 positive, bỏ sót 3, đồng thời báo sai 2 negative:

~~~text
TP = 13
FN =  3
FP =  2
TN = 10

Precision = TP / (TP + FP) = 13 / 15 ≈ 86,7%
Recall    = TP / (TP + FN) = 13 / 16 = 81,25%
~~~

Các tỷ lệ chỉ phản ánh **bộ fixture và cách gắn nhãn đó**. Chúng không phải ước lượng chắc chắn cho toàn repository, nơi tỷ lệ loại lỗi, framework, nhánh và điều kiện thực thi khác. Cần ghi quy ước **một kết quả / một dòng / một luồng / một nguyên nhân**; nếu scanner báo nhiều trace cho cùng nguyên nhân, phải gộp nhất quán.

### 9.3. Phân loại nguyên nhân khi test thất bại

| Hiện tượng | Nghi vấn | Cách điều tra |
| --- | --- | --- |
| Positive không báo | Pattern quá hẹp, source/sink model thiếu, parser bỏ sót | So AST/luồng dữ liệu, bật diagnostics, xem rule/fixture đã tải |
| Negative bị báo | Pattern quá rộng, sanitizer chưa mô hình hóa, API trùng tên | Xác minh ngữ nghĩa, thêm negative sát với positive |
| Test báo dòng khác mong đợi | Vị trí match/trace thay đổi hoặc comment đặt sai | Kiểm tra finding detail và tiêu chí so khớp vị trí |
| Mọi ca không báo | Rule chưa tải, ngôn ngữ không khớp, path exclude | Xem số tệp/rule và diagnostics, chạy positive control |
| Output chập chờn | Version khác, generated code, dependency không ghim | Ổn định runner/pack/config và fixture |
| Query test CodeQL fail trước bước so output | Build/extraction/pack lỗi | Sửa môi trường, chưa được tính FP/FN |

**False positive** là một cảnh báo không đúng theo bằng chứng và hợp đồng rule. **Risk acceptance** là quyết định chấp nhận một rủi ro có thật, không phải cách gắn nhãn false positive. **Suppression** là cơ chế ẩn hoặc bỏ qua kết quả trong phạm vi cụ thể; suppression không chứng minh lỗ hổng không tồn tại.

### 9.4. Quy trình sửa rule và test hồi quy

~~~mermaid
flowchart TD
    A["Nhận bug FP/FN hoặc yêu cầu mở rộng rule"] --> B["Tái hiện với fixture tối giản"]
    B --> C["Xác minh nhãn bằng ngữ nghĩa và threat model"]
    C --> D["Thêm positive/negative vào bộ test"]
    D --> E["Sửa pattern, taint model hoặc query"]
    E --> F["Chạy toàn bộ unit/regression tests"]
    F --> G{"Có regression khác?"}
    G -->|Có| H["Phân tích đánh đổi; sửa thêm hoặc giới hạn scope"]
    H --> E
    G -->|Không| I["Review rule + evidence + performance"]
    I --> J["Ghim phiên bản, tích hợp CI/CD"]
~~~

Trình tự tốt là **viết test trước khi sửa**: ca mới thất bại vì FP/FN được xác nhận, sau đó sửa cho test đi qua và chạy lại toàn bộ ca cũ. Nếu chỉ chỉnh rule đến khi một ca mới xanh mà làm hỏng hàng chục ca âm khác, thay đổi chưa hoàn tất.

## 10. Đưa kiểm thử rule vào CI/CD

Một pipeline sử dụng Semgrep, CodeQL và ZAP nên tách hai vấn đề:

1. **Rule quality:** rule/query có phát hiện đúng trên bộ mã đã biết nhãn không?
2. **Application scan:** rule/query có chạy trên đúng repository/commit và tạo findings để triage không?

Hai loại job không nên dùng chung một tiêu chí “0 findings = pass”. Với **unit test rule**, một fixture positive phải tạo finding; với **scan ứng dụng**, finding được ghi nhận và xử lý theo severity/chính sách.

~~~mermaid
flowchart LR
    A["PR thay đổi rule/query"] --> B["Lint/validate rule và test fixtures"]
    B --> C["Chạy positive + negative + edge cases"]
    C --> D{"Kết quả và coverage đạt?"}
    D -->|Không| E["Sửa rule/fixture, bổ sung bằng chứng"]
    E --> A
    D -->|Có| F["Review và version rule pack"]
    F --> G["Quét code thực tế bằng Semgrep/CodeQL"]
    G --> H["Triage, gộp trùng, lưu scope và findings"]
    H --> I["Kiểm thử DAST bổ sung khi cần, có ủy quyền"]
~~~

### 10.1. Một pipeline kiểm thử rule nên lưu gì?

| Artifact/metadata | Giá trị |
| --- | --- |
| **Rule/query ID và version** | Truy ra chính xác thay đổi nào tạo ra kết quả |
| **Commit của fixture và rule** | Tái hiện trên cùng mã nguồn |
| **Engine/CLI version** | Theo dõi khác biệt parser, taint engine, pack resolution |
| **Ngôn ngữ, runtime, runner image** | Giải thích lỗi môi trường và tương thích |
| **Test matrix & nhãn** | Tập positive, negative, edge và ground truth |
| **Actual vs expected** | Vị trí match, query result và danh sách ca fail |
| **Coverage của test execution** | Tệp nào đã parse, rule nào thực sự chạy |
| **Metrics và thời gian chạy** | TP/FP/FN/TN trên tập đã gắn nhãn, runtime và giới hạn |
| **Quyết định review** | Owner, lý do chỉnh rule, chấp nhận gap hoặc suppression |

### 10.2. Pseudocode quality gate cho rule pack

~~~text
fixture_set = load_reviewed_positive_negative_edge_cases()
rule_pack = load_rule_pack_at_commit()

validate_rule_syntax_and_supported_languages()
result = run_rule_tests(rule_pack, fixture_set)

if result.parser_or_engine_failed:
    mark("RULE_TEST_FAILED")
elif result.any_required_fixture_not_executed:
    mark("RULE_TEST_COVERAGE_INCOMPLETE")
elif result.has_unexpected_alerts_or_missing_expected_alerts:
    mark("RULE_REGRESSION_FAILED")
else:
    mark("RULE_TEST_PASSED")

publish_actual_expected_diffs_and_review_metadata()
~~~

Đây là **pseudocode**, không phải workflow chạy trực tiếp. Tùy chính sách nhóm, một ca biên chưa được hỗ trợ có thể được ghi thành **known limitation** với owner và thời hạn, nhưng không nên “pass” vì bỏ qua mà không hiển thị.

### 10.3. Ngăn “fix bằng cách xóa test”

Để bảo vệ chất lượng:

- Yêu cầu review khi sửa `ruleid`/`ok` hoặc golden `.expected`.
- Không chấp nhận tự động ghi lại expected từ actual khi chưa xem semantic diff.
- Không xóa ca positive đang thất bại chỉ vì muốn pipeline xanh.
- Nếu hạ phạm vi rule, cập nhật tài liệu và ghi **coverage giảm**.
- Nếu thêm sanitizer/source/sink, yêu cầu cặp positive/negative để chống giảm recall hoặc tăng FP.
- Ghim phiên bản rule pack trong job scan ứng dụng; nâng cấp engine cần chạy bộ regression.
- Phân biệt lỗi test harness, lỗi rule và finding trên mã sản phẩm.

### 10.4. Vai trò của DAST khi xác minh SAST

SAST rule tests trả lời “rule có nhận diện đúng mẫu mã theo đặc tả không?”. **DAST**, chẳng hạn ZAP trên một môi trường staging đã được cấp quyền, trả lời các câu hỏi khác: “khi ứng dụng chạy với cấu hình và dữ liệu thử này, phản ứng thực tế ra sao?”.

Khi cần xác minh finding liên quan API:

1. Gắn finding SAST với commit, hàm, source/sink và giả thuyết lỗ hổng.
2. Xác nhận staging chạy đúng build, có tài khoản test và phạm vi ủy quyền.
3. Thực hiện phép kiểm động được duyệt, thu bằng chứng không chứa thông tin nhạy cảm.
4. Nếu không tái hiện, xem điều kiện route, role, dữ liệu, feature flag và phạm vi DAST; **không tự động gọi finding SAST là false positive**.
5. Đưa nguyên nhân đã xác minh thành test hồi quy ở cấp rule hoặc mã ứng dụng, khi thích hợp.

ZAP không phải công cụ unit test cho Semgrep YAML hay CodeQL query. **Không chạy active scan** chỉ để chứng minh một rule match hay không; có thể kiểm tra logic rule hoàn toàn offline trên fixture.

## 11. Các lỗi thường gặp khi xây bộ mẫu

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một positive đơn giản | Rule có thể khớp cứng một cú pháp | Thêm biến thể tên, luồng gián tiếp và API thuộc phạm vi |
| Chỉ có negative khác hoàn toàn positive | Không thử khả năng phân biệt nguyên nhân | Tạo near-miss chỉ khác một cơ chế bảo vệ |
| Dùng output scanner làm ground truth | Không nhìn thấy false negative | Review độc lập và ca dễ tái hiện |
| Đặt `ok` cho lỗi chưa được scanner bắt | Che mất lỗ hổng của rule | Ghi known limitation/positive cho mục tiêu mở rộng |
| Đưa dữ liệu thật, token hay payload từ production vào fixture | Rò rỉ qua source control và CI artifact | Dùng dữ liệu giả, rút gọn và khử bí mật |
| Dùng sanitizer giả định theo tên hàm | FP/FN bị gắn nhãn sai | Xác minh ngữ nghĩa với sink/framework/driver thực tế |
| Không ghi phiên bản parser/engine | Test có thể khác giữa máy và CI | Ghim phiên bản và lưu metadata |
| Bỏ qua parse error | Không scan mà vẫn có “0 finding” | Tách test harness failure khỏi negative result |
| Cộng tất cả flow paths như lỗ hổng riêng | Đánh giá sai precision/recall | Chốt đơn vị đếm và chính sách gộp trùng |
| Sửa golden tự động để test xanh | Hợp thức hóa regression | Review diff và lý do thay đổi kỳ vọng |
| Test rule bằng quét hệ thống production | Tăng rủi ro không cần thiết | Unit test offline; DAST chỉ khi được duyệt và cần bằng chứng runtime |

## 12. Bài tập thực hành

### Bài tập A — Thiết kế cặp mẫu SQL injection

Một rule cần nhận biết thao tác ghép `user_id` vào câu SQL trước khi gọi `conn.execute`. Hãy viết **hai positive** (ghép trực tiếp và qua biến `statement`) cùng **hai negative** (bind parameter đúng SQLite và truy vấn tĩnh).

**Gợi ý đánh giá:** hai positive phải thể hiện rõ dữ liệu không tin cậy có thể trở thành cú pháp SQL; negative phải giữ ý định truy vấn tương tự nhưng không cho input thay đổi cấu trúc query. Đừng chỉ viết một negative không có lời gọi SQL nào.

### Bài tập B — Một rule Semgrep pattern bị hụt

Rule `pattern: eval(req.query.$FIELD)` phát hiện `eval(req.query.code)` nhưng bỏ qua:

~~~javascript
function submit(req) {
  const input = req.query.code;
  eval(input);
}
~~~

**Câu hỏi:** đây là false negative của hợp đồng hiện tại hay khoảng trống so với nhu cầu rộng hơn? Bạn sẽ viết test và sửa thế nào?

**Gợi ý:** nếu hợp đồng chỉ là cú pháp trực tiếp, trường hợp này **ngoài phạm vi rule**; nếu mục tiêu là tìm mọi đường từ request tới eval thì nó là **FN so với yêu cầu**. Cần mở rộng sang taint rule, thêm fixture dương cho đường gián tiếp và regression âm để không tăng FP.

### Bài tập C — Chỉnh sanitizer làm mất finding

Một thành viên thêm `pattern-sanitizers` cho hàm có tên `cleanInput`. Kết quả là 4 cảnh báo biến mất, nhưng chưa ai xác minh `cleanInput` thực sự ngăn đầu vào trở thành code được thực thi.

**Câu hỏi:** có nên chấp nhận thay đổi này không?

**Gợi ý:** chưa. Cần xem implementation, các loại input và ngữ nghĩa sink; tạo một negative đã được chứng minh an toàn cùng một positive qua hàm xử lý không đủ mạnh. Nếu sanitizer chưa đủ hiệu quả, việc suppress có thể tạo FN.

### Bài tập D — Test pass nhưng parser bỏ qua tệp

Semgrep báo không có finding trên 50 fixture, nhưng log chỉ cho thấy 40 tệp được nhận diện; 10 tệp chứa cú pháp mới bị parse error.

**Câu hỏi:** có thể báo 50/50 negative pass không?

**Gợi ý:** không. Phải phân biệt 40 tệp đã chạy với 10 tệp chưa được phân tích, xác định tệp có nhãn dương/âm ra sao, sửa hoặc ghi parser/coverage gap. Một fixture không chạy không phải TN.

### Bài tập E — Golden result CodeQL thay đổi

Sau khi nâng phiên bản CodeQL, query test xuất hiện thêm ba dòng trong `.expected` so với actual cũ. Đồng nghiệp đề xuất cập nhật golden ngay.

**Câu hỏi:** quy trình đánh giá thay đổi nên gồm những gì?

**Gợi ý:** so query/result với nhãn thật, xem vị trí sink, source/sink path, trùng lặp, parser/extraction/version và biến thể thư viện; phân loại TP/FP trước khi cập nhật golden. Nếu là cải thiện có ích, thêm/điều chỉnh regression test và ghi quyết định review.

### Bài tập F — Chọn quality gate cho CI

Nhóm viết 20 positive, 20 negative và 5 edge case cho bộ rule nội bộ. Một PR chỉ sửa thông báo lỗi của rule nhưng làm mất 2 positive. Đợt quét repository thật vẫn không có finding nghiêm trọng mới.

**Câu hỏi:** có nên cho qua quality gate?

**Gợi ý:** không nếu 2 positive là ca bắt buộc theo hợp đồng rule. Unit regression failure là rủi ro bỏ sót; kết quả repository scan “không có finding mới” không chứng minh rule vẫn tốt. Tìm nguyên nhân, khôi phục khả năng phát hiện và chạy lại toàn bộ test.

## 13. Checklist hoàn tất một bộ test quy tắc SAST

### Đặc tả

- [ ] Có rule/query ID, mục tiêu rủi ro, ngôn ngữ và API/framework thuộc phạm vi.
- [ ] Đã mô tả rõ source, sink, sanitizer hợp lệ và giới hạn.
- [ ] Đã chốt cách đếm finding, vị trí cảnh báo và nguyên tắc gộp trùng.
- [ ] Ground truth của fixture được review độc lập với output của scanner.

### Thiết kế mẫu

- [ ] Có positive trực tiếp và những biến thể gián tiếp thuộc phạm vi cam kết.
- [ ] Có negative gần giống positive nhưng bỏ đúng nguyên nhân gây lỗi.
- [ ] Có edge cases cho alias, wrapper, framework, cú pháp và các mô hình sanitizer.
- [ ] Không gán safe cho ca chưa xác minh hoặc parser không xử lý được.
- [ ] Dùng mã và dữ liệu giả, không chứa secret, không cần hệ thống thật.

### Thực thi và đánh giá

- [ ] Rule/query và fixture chạy trên phiên bản toolchain/engine đã ghi nhận.
- [ ] Chế độ rule test thực sự so sánh expected với actual, không chỉ in findings.
- [ ] Số tệp được parse và số case thực sự chạy khớp planned scope.
- [ ] TP/FP/FN/TN và các trường hợp unknown/coverage gap được báo cáo riêng.
- [ ] Khi sửa rule, mọi test cũ chạy lại; golden/annotation chỉ đổi sau review.
- [ ] Thời gian chạy, lỗi môi trường và các giới hạn phân tích được lưu.

### CI/CD và quản trị

- [ ] Unit test rule/query được chạy khi thay rule, model hoặc engine.
- [ ] App scan tách khỏi rule test; finding trên app không bị nhầm với test failure.
- [ ] Phiên bản rule pack và CLI được ghim, artifact có phân quyền và retention hợp lệ.
- [ ] FP suppression, known limitation và risk acceptance có owner/lý do/hạn xem lại.
- [ ] Với lỗi cần xác minh động, DAST ZAP chỉ thực hiện trên target đã ủy quyền.

## Ghi nhớ

Một quy tắc SAST tốt cần **hai chiều bằng chứng**: nó **bắt được mã có lỗi** và **không báo sai mã an toàn gần giống**, với tiêu chí dựa trên ngữ nghĩa bảo mật chứ không phụ thuộc nhãn do scanner tự tạo. Bắt đầu từ hợp đồng phát hiện, xây positive/negative/edge cases, kiểm tra kết quả bằng Semgrep hoặc CodeQL, xử lý FP/FN và giữ regression tests trong CI/CD. Mọi tệp parser bỏ qua, luồng không được mô hình hóa hoặc loại lỗi ngoài phạm vi phải được ghi như **giới hạn bao phủ**, không được biến thành kết luận an toàn. DAST bằng ZAP có thể bổ sung bằng chứng runtime ở nơi đã cho phép, nhưng không thay thế kiểm thử ngoại tuyến của chính quy tắc SAST.
