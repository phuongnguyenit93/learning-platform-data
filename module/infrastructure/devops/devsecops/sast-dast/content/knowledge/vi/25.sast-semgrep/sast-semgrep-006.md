# Viết mẫu có lỗi, mẫu an toàn và kiểm thử quy tắc

## Mục tiêu bài học

Một quy tắc Semgrep có thể nhìn rất hợp lý trên giấy nhưng lại **không phát hiện đoạn mã cần bắt**, hoặc báo quá nhiều đoạn mã thực tế đã an toàn. Chỉ viết YAML rồi thấy lệnh chạy thành công chưa đủ: người xây quy tắc cần chứng minh quy tắc **bắt được mẫu có lỗi**, **không bắt nhầm mẫu an toàn** và tiếp tục làm đúng sau khi thay framework, refactor hoặc nâng phiên bản Semgrep.

Bài này thuộc chương **SAST với Semgrep** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học phân biệt SAST phân tích mã nguồn với DAST kiểm thử ứng dụng chạy; thực hành đọc, xác minh, xử lý cảnh báo sai và đưa các phép kiểm tra của **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Trọng tâm ở đây là phương pháp **thiết kế mẫu dương/âm, viết fixture và chạy kiểm thử hồi quy cho quy tắc Semgrep**; không coi kết quả match tĩnh là bằng chứng một cuộc tấn công đã xảy ra trong runtime.

Sau bài học, bạn có thể:

- Xác định **rule contract**: điều gì bắt buộc báo, điều gì không nên báo và vì sao.
- Viết quy tắc Semgrep **structural matching** cho một API không được dùng, cùng mẫu **có lỗi/đúng**.
- Tạo quy tắc **taint** minh họa source → sink và nhận biết giới hạn mô hình dataflow.
- Dùng chú thích fixture **ruleid** và **ok** để kiểm thử cả tình huống dương và âm; hiểu khi nào cần ghi ca chưa hỗ trợ.
- Phân biệt **test rule** với **quét ứng dụng thực tế**, **false positive** với **false negative**, và lỗi cú pháp với kết quả không tìm thấy finding.
- Tổ chức tập fixture gồm ca trực tiếp, biến trung gian, wrapper, sanitizer, nhiều ngôn ngữ và trường hợp biên.
- Đo precision/recall trên bộ nhãn độc lập, triage lỗi match, tối ưu rule, versioning và CI gate.
- Viết tiêu chí nghiệm thu để custom rule không bị vô hiệu hóa âm thầm khi pipeline thay đổi.

## 1. Quy tắc Semgrep cũng là mã cần được kiểm thử

Khi xây chức năng thông thường, developer có:

- **Input** của hàm.
- **Expected output**.
- Các **unit tests** để ngăn lỗi tái diễn.

Quy tắc SAST cũng có ba thành phần tương ứng:

| Thành phần trong lập trình | Thành phần của Semgrep rule |
| --- | --- |
| Đặc tả hàm | Rule ID, điều kiện phát hiện, ngôn ngữ, severity, message |
| Test input | Đoạn mã mẫu có lỗi và mẫu an toàn |
| Expected output | Vị trí dòng được cảnh báo hoặc được bỏ qua |
| Test runner | Semgrep rule test command, báo cáo test pass/fail |
| Regression | Giữ fixture khi sửa rule hoặc nâng cấp engine |
| Release policy | Chỉ đưa rule đã kiểm thử vào profile CI phù hợp |

Với một rule cấm gọi API, kiểm thử có thể chỉ cần hai dòng code. Với quy tắc phát hiện dữ liệu không tin cậy đi vào sink nguy hiểm, cần mẫu có **source, propagation, sink** và các nhánh không đi tới sink, kèm trường hợp an toàn.

~~~mermaid
flowchart TD
    A["Security requirement"] --> B["Rule contract: cần báo / không báo"]
    B --> C["Viết rule YAML"]
    B --> D["Mẫu có lỗi (positive)"]
    B --> E["Mẫu an toàn (negative)"]
    C --> F["Semgrep rule tests"]
    D --> F
    E --> F
    F --> G{"Expected matches đúng?"}
    G -->|Không| H["Sửa rule hoặc nhãn fixture, ghi nguyên nhân"]
    H --> F
    G -->|Có| I["Pilot trên mã đại diện"]
    I --> J["Triage FP/FN, CI profile, regression"]
~~~

**Hai loại câu hỏi khác nhau:** “Semgrep chạy được không?” là **kiểm tra kỹ thuật**; “quy tắc phát hiện đúng và đáng hành động không?” là **kiểm tra chất lượng học thuật/bảo mật**. Một file YAML hợp lệ vẫn có thể phát hiện sai ý định.

## 2. Bắt đầu bằng rule contract, không bắt đầu bằng regex

Một rule contract ngắn nên xác định:

1. **Đối tượng:** ngôn ngữ/framework/API nào đang cần kiểm soát?
2. **Điều kiện phải báo:** cấu trúc mã hay đường dữ liệu nào là vi phạm?
3. **Điều kiện không báo:** mẫu an toàn, vùng test, biến thể API hoặc kiểm soát hợp lệ?
4. **Vị trí kỳ vọng:** dòng lời gọi API, source, sink hay một node AST khác?
5. **Ý nghĩa finding:** cảnh báo cần review hay phát hiện có độ chắc chắn cao?
6. **Giới hạn:** dynamic dispatch, wrapper, thư viện ngoài, cross-file flow, code chưa deploy?
7. **Bằng chứng cần lưu:** rule ID, file/line, commit, trace nếu engine hỗ trợ.
8. **Owner/test:** ai duy trì rule, ai review false positives, khi nào nâng cấp?

Ví dụ hợp đồng minh họa:

~~~yaml
rule_contract:
  id: org.javascript.no-eval
  intent: "Không dùng eval trực tiếp trong source JavaScript sản phẩm"
  target_languages: ["javascript", "typescript"]
  must_report:
    - "eval(userInput)"
    - "eval('1 + 1')"
  must_not_report:
    - "JSON.parse(input)"
    - "String(input)"
    - "Chuỗi hoặc comment chứa chữ eval mà không gọi hàm"
  limitations:
    - "Không bao phủ mọi hình thức dynamic execution"
    - "Không tự xác minh runtime exploit"
  owner: "application-security"
~~~

Đây là **mô hình hợp đồng nội bộ**, không phải cấu hình native Semgrep. Ở ví dụ này, đội **cấm dùng eval kể cả với hằng số** nên mẫu eval('1 + 1') **vẫn là positive**; không được tùy ý đánh dấu âm tính chỉ vì input không đến từ user. Nếu yêu cầu là chỉ tìm **dữ liệu do user kiểm soát chảy vào eval**, phải viết một **rule khác** theo dataflow.

### Mẫu dương và mẫu âm nên đối xứng

| Tình huống | Nhãn kỳ vọng | Lý do |
| --- | --- | --- |
| Gọi trực tiếp eval(variable) | Positive | Vi phạm quy định cấm eval |
| Gọi trực tiếp eval('constant') | Positive | Cấm API bất kể nguồn input |
| JSON.parse(text) | Negative | Phân tích JSON, không gọi eval |
| Một string ghi “eval(input)” | Negative | Chỉ là nội dung chuỗi, không phải lời gọi |
| Comment nhắc tên eval | Negative | Không thực thi lời gọi |
| Wrapper chạy code động không dùng eval trực tiếp | Chưa bao phủ | Cần rule bổ sung nếu nằm trong yêu cầu |

Đặt nhãn theo **chính hợp đồng**, không theo cảm giác rằng “đoạn này trông nguy hiểm”.

## 3. Cấu trúc một bộ rule + fixture trong repository

Một cách tổ chức **minh họa**:

~~~text
security/
  semgrep/
    rules/
      no-eval.yml
      flask-command-flow.yml
    tests/
      no-eval.js
      flask-command-flow.py
    README-for-team (nếu được phép theo cấu trúc dự án)
ci/
  security/
    test-semgrep-rules.sh
    run-semgrep.sh
~~~

Các tên thư mục và script trên là **thiết kế ví dụ**, không phải những tệp đã có sẵn trong dự án đang được giao. Để tránh nhầm lẫn giữa layout và khả năng tìm fixture của runner, có thể **đặt test target cạnh rule** hoặc truyền **đường dẫn target rõ ràng** theo cú pháp CLI đang sử dụng. Các phiên bản Semgrep có thể thay đổi cách khám phá fixtures; cần kiểm tra help/tài liệu của bản đã pin.

### Ba loại dữ liệu khác nhau

- **Rule YAML:** định nghĩa điều kiện scanner cần match.
- **Fixture code:** code ví dụ có nhãn expected matches; không phải code production.
- **Scan output:** kết quả thực tế Semgrep phát hiện trên fixture hoặc source repository.

Không ghi đè **fixture** bằng output, không lấy **scan result từ main** làm expected answer mà không review. Với các mẫu cố tình thiếu an toàn, luôn giữ trong **thư mục test chuyên biệt** để đội không copy nhầm thành implementation.

## 4. Ví dụ A — Viết structural rule cấm eval

### 4.1. Rule YAML

~~~yaml
rules:
  - id: org.javascript.no-eval
    languages: [javascript, typescript]
    severity: ERROR
    message: >-
      Không gọi eval trực tiếp. Hãy chuyển sang parser/API
      chuyên dụng phù hợp dữ liệu cần xử lý.
    pattern: eval(...)
    metadata:
      category: security
      cwe:
        - "CWE-95: Improper Neutralization of Directives in Dynamically Evaluated Code"
      confidence: HIGH
~~~

**Giải thích**:

- **id:** định danh quy tắc; giữ ổn định để so diff findings và rule tests.
- **languages:** parser áp dụng cho JavaScript/TypeScript.
- **severity:** nhãn mức quan trọng do tác giả gán, **không tự chứng minh exploitability**.
- **pattern: eval(...)**: match cú pháp lời gọi eval, không phải tìm chuỗi ký tự bằng regex đơn thuần.
- **...** là ellipsis trong pattern của Semgrep, đại diện vùng cú pháp phù hợp; cần kiểm tra kết quả matcher trên từng dạng code.
- **metadata:** phục vụ phân loại/triage; CWE không phải bằng chứng runtime.

### 4.2. Code mẫu có lỗi — intentionally unsafe

~~~javascript
function evaluateExpression(userInput) {
  // Ví dụ vi phạm chính sách: KHÔNG dùng trong sản phẩm.
  return eval(userInput);
}

function evaluateConstant() {
  // Vẫn vi phạm hợp đồng "cấm mọi lời gọi eval".
  return eval("1 + 1");
}
~~~

**Không cần** một payload tấn công để test rule này: việc lời gọi **eval(...)** xuất hiện là điều hợp đồng muốn phát hiện. Về bảo mật thực tế, mức tác động còn phụ thuộc input và ngữ cảnh, nên khi triage không tự suy “remote code execution đã xảy ra”.

### 4.3. Code mẫu an toàn với dữ liệu JSON

~~~javascript
function parseProfileJson(jsonText) {
  const parsed = JSON.parse(jsonText);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new TypeError("Profile must be an object");
  }
  return parsed;
}
~~~

JSON.parse là API dành cho **dữ liệu JSON**, không thực thi biểu thức JavaScript như eval. Tuy nhiên **parse JSON đúng không tự chứng minh object được phép có mọi field**; nếu dữ liệu sẽ đi vào nghiệp vụ, vẫn phải validate schema, kích thước, quyền và type.

### 4.4. Fixture dùng annotation ruleid/ok

~~~javascript
function testExamples(input) {
  // ruleid: org.javascript.no-eval
  eval(input);

  // ruleid: org.javascript.no-eval
  eval("1 + 1");

  // ok: org.javascript.no-eval
  JSON.parse(input);

  // ok: org.javascript.no-eval
  const sample = "eval(input) is only text";

  // ok: org.javascript.no-eval
  const value = String(input);
  return [sample, value];
}
~~~

Trong fixture:

- **ruleid: ID** trước một dòng có nghĩa là **kỳ vọng rule báo** tại dòng tương ứng.
- **ok: ID** nghĩa là **kỳ vọng rule không báo** ở dòng tương ứng.
- **Rule ID** phải khớp đúng với YAML đang kiểm thử.
- Annotation là comment của ngôn ngữ fixture: **//** ở JavaScript, **#** ở Python.

Để test rõ ràng, đặt annotation **ngay trước dòng mục tiêu** và tránh một dòng chứa nhiều vị trí match mà test harness có thể đếm khác kỳ vọng. Semgrep so các matches thực tế với annotations; chỉ thấy test runner trả exit 0 không đủ nếu các file target không được tìm thấy.

## 5. Chạy rule test khác gì chạy scan thông thường?

**Rule test** so kết quả match với nhãn expected trong fixture. **Scan** áp rule lên mã thật, thường không có những annotation expected đó.

Ví dụ lệnh kiểm tra phiên bản:

~~~bash
semgrep --version
semgrep test --help
~~~

Lệnh **semgrep test** là cơ chế kiểm thử rule của Semgrep; cú pháp chọn tệp rule, test target, hỗ trợ flag và việc tự phát hiện fixture cần được **xác minh với bản Semgrep đang pin**. Tùy layout, một lời gọi minh họa:

~~~bash
# Ví dụ: rules/tests được chuẩn bị theo layout của CLI hiện hành.
semgrep test --config ./security/semgrep/rules
~~~

Nếu layout của dự án tách targets ra thư mục khác, phải dùng cách chỉ định **test targets** được phiên bản CLI hỗ trợ; không mặc định một lệnh trên sẽ tự tìm mọi tệp trong tests/. Khi chạy thực tế cần xác minh **số rule và số test files được phát hiện**. Một lần chạy “đạt” do không có fixture không có giá trị nghiệm thu.

Quét mã dự án (không phải đối chiếu annotation):

~~~bash
semgrep scan --config ./security/semgrep/rules \
  --json --output ./security-reports/semgrep-findings.json
~~~

Thư mục và đường dẫn file đều là **giả định cần được tạo bởi dự án**; CLI flags có thể khác theo phiên bản/edition, vì vậy hãy kiểm tra help và lệnh trong môi trường được pin trước khi tích hợp. Không đưa mã sample cố tình không an toàn lên production chỉ để “kiểm tra rule”.

### Bảng so sánh

| Tác vụ | Input | Kết quả cần xem | Kết luận được phép |
| --- | --- | --- | --- |
| Validate YAML | Rule config | Parse/schema errors | Rule có thể được đọc đúng cú pháp |
| **Rule test** | Rule + fixture có annotations | Expected vs actual matches, pass/fail | Rule phù hợp **các ví dụ đã gán nhãn** |
| **Repository scan** | Rules + mã thật | Findings, parse errors, scan scope | Có tín hiệu cần triage trong phạm vi quét |
| **Integration/DAST** | Ứng dụng chạy + fixture/role | HTTP/DOM/side effect | Hành vi runtime trong bối cảnh kiểm thử |

Rule test PASS **không chứng nhận ứng dụng an toàn**. Repository scan không có finding **không chứng nhận quy tắc bao phủ tất cả biến thể**. Và Semgrep báo một dòng code cũng không chứng minh khai thác runtime đã xảy ra.

## 6. Fixture không được chỉ chứa một positive

Một rule cấm API có thể cần ít nhất bốn lớp:

1. **Positive cơ bản:** dạng cú pháp phổ biến phải match.
2. **Positive biến thể:** code format khác, tham số khác, có biến trung gian hoặc wrapper nằm trong hợp đồng.
3. **Negative cơ bản:** API an toàn hoặc chuỗi/comment giống code nguy hiểm.
4. **Negative biên:** trường hợp có tên giống nhau, dữ liệu đã được kiểm soát, test-only exception hoặc framework wrapper đúng.

Ví dụ các câu hỏi cần đưa vào test matrix:

| Nhóm | Tình huống | Kỳ vọng với rule no-eval |
| --- | --- | --- |
| Positive | eval(userInput) | Match |
| Positive | eval('2 + 2') | Match vì chính sách cấm mọi eval |
| Negative | JSON.parse(data) | Không match |
| Negative | Chuỗi chứa chữ eval | Không match |
| Negative | Comment chỉ nhắc eval | Không match |
| Biên | globalThis.eval(expr) | Cần kiểm chứng behavior matcher và quyết định scope |
| Biên | Một wrapper gián tiếp gọi dynamic execution | Không được tự coi rule hiện tại bao phủ |
| Biên | File .tsx hoặc .jsx | Kiểm tra languages/parser và cú pháp thực |

Đừng viết test để **ép rule PASS bằng cách xóa ca khó**. Nếu yêu cầu cần bắt nhiều biến thể, bổ sung patterns hoặc quy tắc khác có kiểm thử tương ứng; nếu nằm ngoài scope, phải ghi rõ giới hạn.

## 7. Ví dụ B — Quy tắc taint cho dữ liệu HTTP đi vào lệnh hệ điều hành

Khi mục tiêu chuyển từ **cấm API bất kể input** sang **chỉ báo đường dữ liệu không tin cậy**, structural pattern có thể quá nhiễu hoặc không đủ. Một quy tắc **taint** cố gắng phân biệt:

**Source (nguồn không tin cậy) → Propagation (lan truyền) → Sink (điểm xử lý nguy hiểm)**.

Ví dụ tình huống học tập: một route Flask đọc query parameter và đưa thẳng vào **os.system**. Đây là mẫu code cố ý không an toàn để test **SAST**, không phải một dịch vụ phải triển khai và thử tấn công thực.

### 7.1. Quy tắc taint minh họa

~~~yaml
rules:
  - id: org.python.flask-command-flow
    languages: [python]
    severity: ERROR
    message: >-
      Dữ liệu từ Flask request có thể đi vào os.system.
      Xác minh nguồn, đường truyền dữ liệu và dùng API
      không thực thi shell khi không cần thiết.
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: os.system(...)
    metadata:
      category: security
      cwe:
        - "CWE-78: Improper Neutralization of Special Elements used in an OS Command"
      confidence: MEDIUM
~~~

Ý nghĩa:

- **mode: taint:** yêu cầu engine theo dõi dữ liệu từ nguồn đến sink theo mô hình.
- **pattern-sources:** lời gọi đọc request query value.
- **pattern-sinks:** lời gọi os.system là điểm cần theo.
- Không khai báo sanitizer chung trong ví dụ vì chưa có biện pháp làm input an toàn cho **shell command** được chứng minh.

**Đây là rule minh họa với source/sink rất hẹp**, không bao phủ mọi Flask API, mọi subprocess API, alias/import khác, code liên hàm hoặc những hình thức thực thi lệnh khác. Hành vi taint, khả năng liên hàm và kết quả trace phụ thuộc **engine, phiên bản và cấu hình thực tế**. Cần chạy rule test trước khi xem là rule sản xuất.

### 7.2. Mẫu có lỗi — direct flow

~~~python
from flask import Flask, request
import os

app = Flask(__name__)

@app.get("/demo")
def demo():
    user_command = request.args.get("cmd", "")
    os.system(user_command)  # SINK: Không sử dụng trong production.
    return "demo"
~~~

Đường dữ liệu:

~~~text
request.args.get("cmd", "")
    → user_command
    → os.system(user_command)
~~~

Ta có source rõ ràng và sink rõ ràng. Nếu rule đúng yêu cầu, nó phải báo dòng **os.system(user_command)**. Một kết quả SAST có source/sink không phải bằng chứng đã có request khai thác thành công; bước remediation là loại bỏ nhu cầu chạy shell tùy ý.

### 7.3. Mẫu an toàn — không thực thi input như shell command

~~~python
from flask import Flask, request
import subprocess

app = Flask(__name__)

@app.get("/preview")
def preview():
    text = request.args.get("text", "")
    if not isinstance(text, str) or len(text) > 120:
        return "Invalid text", 400

    # Ví dụ dùng chương trình cố định, truyền input như một đối số.
    result = subprocess.run(
        ["/usr/bin/printf", "%s", text],
        check=True,
        capture_output=True,
        text=True,
        timeout=3,
    )
    return result.stdout, 200
~~~

Ở ví dụ này, người dùng **không chọn tên chương trình hoặc cú pháp shell**; chương trình cố định và input truyền dưới dạng argument list, không shell=True. Đây là một **phương án giảm nguy cơ command injection**, không phải lời khuyên rằng ứng dụng web nên gọi subprocess để hiển thị text. Trong sản phẩm thật, nếu chỉ cần echo/render văn bản, **nên xử lý trực tiếp trong Python/framework** và kiểm soát output/response đúng ngữ cảnh.

### 7.4. Fixture dương và âm của rule taint

~~~python
from flask import request
import os
import subprocess

def direct():
    value = request.args.get("cmd", "")
    # ruleid: org.python.flask-command-flow
    os.system(value)

def local_propagation():
    raw = request.args.get("cmd", "")
    formatted = raw.strip()
    # ruleid: org.python.flask-command-flow
    os.system(formatted)

def constant_case():
    # ok: org.python.flask-command-flow
    os.system("echo fixed")

def argument_list():
    value = request.args.get("text", "")
    # ok: org.python.flask-command-flow
    subprocess.run(["/usr/bin/printf", "%s", value], check=True)
~~~

Vì rule contract là **“Flask query value đi vào os.system”**, constant_case là **negative cho rule taint này**, dù đội phát triển có thể có một quy tắc **riêng** cấm mọi os.system. Đừng trộn hai yêu cầu vào cùng một bộ nhãn rồi kết luận scanner sai.

**Trường hợp formatted = raw.strip():** strip() không biến input thành shell-safe data. Trong mô hình của rule, đây là một bước truyền dữ liệu, không phải sanitizer; cần xem engine có nhận diện đúng flow hay không.

### 7.5. Một ca chưa chắc rule theo được

~~~python
def read_command():
    return request.args.get("cmd", "")

def run_command(command):
    os.system(command)

def call_chain():
    command = read_command()
    run_command(command)
~~~

Đường liên hàm phụ thuộc phạm vi phân tích và tính năng engine; không tự gán expected **ruleid** nếu chưa xác minh phiên bản có thể theo path đó và rule contract yêu cầu như vậy. Đây là **ca đánh giá coverage** nên được đưa vào danh sách test biên hoặc đánh dấu công việc bổ sung, không bị xóa khỏi yêu cầu bảo mật.

## 8. Hai kiểu quy tắc giải quyết hai loại yêu cầu khác nhau

| Tiêu chí | Structural rule: cấm eval | Taint rule: HTTP → os.system |
| --- | --- | --- |
| Điều cần phát hiện | Lời gọi API dù input là gì | Dữ liệu từ source cụ thể chạm sink |
| Cần hiểu source? | Không | Có |
| Có thể báo hằng số? | Có, nếu gọi API cấm | Không theo hợp đồng taint đã nêu |
| Mẫu dương | eval(userInput), eval('constant') | request.args.get(...) → os.system(...) |
| Mẫu âm | JSON.parse(input) | os.system('constant') hoặc dùng argument-list API |
| Giới hạn chủ đạo | Wrapper/alias/indirect call | Dataflow model, alias, helper, sanitizer, interfile |
| Triage | “API này bị cấm hay không?” | “Input này có đi tới sink và guard bảo vệ nào?” |

**Không biến một rule structural thành quy tắc taint bằng cách đổi message**. Nếu rule chỉ match os.system(...), nó có thể báo lời gọi với literal. Nếu rule contract chỉ yêu cầu luồng từ Flask, match mọi os.system sẽ tạo false positives theo hợp đồng.

~~~python
def fixed_diagnostic():
    os.system("echo fixed")  # Positive với "cấm mọi os.system".

def dynamic_diagnostic():
    value = request.args.get("cmd", "")
    os.system(value)         # Positive với rule taint từ Flask.
~~~

Hai kiểu quy tắc đều hợp lệ **nếu mục tiêu được mô tả trung thực**; không lấy kết quả của loại này tuyên bố đã đáp ứng hợp đồng của loại kia.

## 9. Mẫu an toàn không phải chỉ “thay tên API”

Đoạn mã sau có thể tránh match một rule tìm đúng cú pháp **eval(...)** nhưng không mặc nhiên an toàn:

~~~javascript
// Không sử dụng trong sản phẩm: chỉ minh họa một cách gọi gián tiếp.
window["eval"](userInput);
~~~

Nếu vẫn thực thi nội dung do user điều khiển, **rủi ro không được khắc phục**. Đánh dấu âm tính chỉ vì matcher chưa bắt được là che false negative.

Ba tầng “an toàn” phải phân biệt:

1. **Không match rule hiện tại:** kết quả kỹ thuật.
2. **Không vi phạm rule contract:** kết luận theo phạm vi đã thỏa thuận.
3. **Không còn lỗ hổng liên quan:** kết luận rộng hơn, cần review và có thể cần runtime tests.

### Ví dụ SQL parameterization

Mã Java/Spring tạo query SQL bằng ghép chuỗi, **không an toàn**:

~~~java
List<User> searchUsers(String name) {
    String sql = "SELECT id, name FROM users WHERE name = '" + name + "'";
    return jdbcTemplate.query(sql, userMapper);
}
~~~

Sửa thành parameter binding:

~~~java
List<User> searchUsers(String name) {
    String sql = "SELECT id, name FROM users WHERE name = ?";
    return jdbcTemplate.query(sql, userMapper, name);
}
~~~

Điểm khác biệt không phải chỉ “có dấu ?”, mà là SQL template và giá trị được chuyển tới API **thực sự bind tham số**. Một custom Semgrep rule nhắm **query text ghép đầu vào** cần test cả hai mẫu và wrapper tương ứng. Nếu rule chỉ tìm tên query(...), nó báo cả code an toàn và chưa đáp ứng yêu cầu. Dataflow rule vẫn có thể cần framework model phù hợp.

## 10. Các annotation fixture và ý nghĩa

Rule tests thường dùng **ruleid** cho positive và **ok** cho negative. Rule ID trong comment phải khớp với rule YAML.

| Annotation | Kỳ vọng | Khi dùng |
| --- | --- | --- |
| **ruleid: org.example.rule** | Có finding tại dòng được đánh dấu | Đoạn code phải match |
| **ok: org.example.rule** | Không có finding tại dòng đó | Mẫu an toàn hoặc ngoài phạm vi |
| **todoruleid: ...** | Ca mong muốn được phát hiện nhưng còn thiếu, tùy test harness | Theo dõi false negative tồn đọng |
| **todook: ...** | Ca không muốn báo nhưng đang báo, tùy test harness | Theo dõi false positive tồn đọng |

Cách xử lý các marker **todo** có thể phụ thuộc phiên bản Semgrep/test runner. Chúng **không nên được sử dụng để biến lỗi bảo mật quan trọng thành gate xanh không có ticket**. Với kiểm thử bắt buộc, ưu tiên **ruleid/ok** cho những yêu cầu đã cam kết.

~~~python
from flask import request
import os

def sample():
    # ruleid: org.python.flask-command-flow
    os.system(request.args.get("cmd", ""))

    # ok: org.python.flask-command-flow
    os.system("echo fixed")
~~~

Đặt annotation **ngay trước dòng mục tiêu**, để rule test có thể đối chiếu. Với một statement nhiều dòng hoặc một dòng chứa nhiều matches, xem quy ước về primary location/count của runner và thiết kế fixture tránh mơ hồ.

### Khi expected location lệch

- Xem Semgrep trả **primary match** ở source hay sink đối với rule cụ thể.
- Kiểm tra formatter làm expression trải nhiều dòng không.
- Đối chiếu engine/version và rule diff.
- Chỉ chuyển annotation khi semantics/expectation thực sự không đổi và ghi lý do.
- Nếu tool báo **0 tests discovered**, không coi là rule test PASS.

## 11. Ma trận dương/âm/biên cho taint rule

| Case | Đường dữ liệu | Kỳ vọng theo hợp đồng |
| --- | --- | --- |
| T-01 | request.args.get(...) → os.system(...) | Positive |
| T-02 | Request value → biến trung gian → os.system | Positive |
| T-03 | Request → strip() → os.system | Positive: strip không phải sanitizer shell |
| T-04 | Literal → os.system | Negative theo hợp đồng taint |
| T-05 | Request → subprocess.run([...], shell=False) | Negative theo sink này |
| T-06 | Request → helper khác file → os.system | Nâng cao, tùy engine/interfile |
| T-07 | request.form thay request.args | Chưa bao phủ nếu source chưa khai báo |
| T-08 | Alias/import đổi tên source/sink | Cần kiểm chứng matcher |
| T-09 | Nhánh unreachable theo điều kiện code | Phụ thuộc phân tích control flow |
| T-10 | Dữ liệu đã lưu trong DB có nguồn từ user | Cần mô hình source bổ sung |

Khi muốn T-07/T-08/T-10 được báo, phải **mở rộng đặc tả và patterns/models**, rồi thêm regression tests. Không mặc định engine sai khi rule chỉ khai báo nguồn request.args.get.

### Sanitizer rất dễ bị mô hình hóa sai

~~~python
def some_handler():
    cmd = request.args.get("cmd", "")
    cmd = cmd.strip().replace("\n", "")
    os.system(cmd)
~~~

Không coi strip() hoặc replace() là sanitizer đủ để biến dữ liệu thành safe shell command. Cách sửa ưu tiên là **không chạy shell tùy ý**, chọn operation cố định và truyền input như dữ liệu/argument. Nếu thêm pattern-sanitizers quá rộng, Semgrep có thể bỏ sót hàng loạt lỗi thật — **false negatives do rule design**.

## 12. Debug một rule test FAIL theo trình tự

Khi Semgrep test không đạt, đừng vội xóa annotation hoặc hạ severity. Xác định loại sai khác trước.

~~~mermaid
flowchart TD
    A["Rule test FAIL"] --> B{"YAML parse/schema/language lỗi?"}
    B -->|Có| C["Sửa config, rule ID, pattern syntax"]
    B -->|Không| D{"Expected positive nhưng thiếu match?"}
    D -->|Có| E["False negative: kiểm tra pattern/source/sink/flow"]
    D -->|Không| F{"Expected negative nhưng bị match?"}
    F -->|Có| G["False positive: xem contract/guard/context"]
    F -->|Không| H["So location, count, fixture discovery, version"]
    C --> I["Rerun toàn bộ positive + negative"]
    E --> I
    G --> I
    H --> I
    I --> J["Pilot trên mã đại diện"]
~~~

### 12.1. Lỗi YAML hoặc cấu hình

Các nguyên nhân hay gặp:

- Thụt lề YAML sai, thiếu **rules**, dùng nhầm tên field hoặc sai quote.
- Hai quy tắc có **ID trùng** làm fixture khó phân biệt.
- Ngôn ngữ khai báo không tương ứng file test, parser không hỗ trợ syntax.
- Sử dụng tính năng/flag không có trong phiên bản đã pin.
- Tệp fixture được đặt ở vị trí test runner không tìm được.

Hãy sửa config/test setup trước khi chỉnh expected verdict. **Scanner không chạy được** không phải là “không tìm thấy vấn đề”.

### 12.2. False negative: positive không bị phát hiện

~~~javascript
// Theo chính sách cấm mọi kiểu gọi eval, ca này vẫn cần review.
const result = window.eval(input);
~~~

Nếu rule **eval(...)** không match biến thể trên, có thể là **thiếu phạm vi về cách gọi**. Cần xem AST matching của phiên bản Semgrep, rồi quyết định thêm pattern hoặc một rule riêng, kèm fixture mới. Không tự tuyên bố rule bao phủ mọi hình thức dynamic execution.

Với taint rule, nguyên nhân có thể gồm:

- Thiếu source/sink wrapper hoặc import alias.
- Dòng dữ liệu đi qua helper/interfile mà engine không theo được.
- Pattern-sanitizers mô hình hóa quá rộng.
- File bị exclude hoặc parser lỗi.
- Mã dùng reflection, dynamic dispatch hoặc framework model chưa có.

### 12.3. False positive: negative bị cảnh báo

Rule structural tìm **$ELEMENT.innerHTML = $VALUE** sẽ báo cả đoạn:

~~~javascript
const helpHtml = "<strong>Help</strong>";
document.querySelector("#help").innerHTML = helpHtml;
~~~

Nếu hợp đồng là chỉ tìm **untrusted data chảy vào HTML parsing sink**, đây là một false positive theo đặc tả. Có thể chuyển sang rule taint, định nghĩa source, sink và guard đúng ngữ cảnh. **Không loại trừ mọi biến tên safe/trusted**: tên biến không chứng minh dữ liệu an toàn.

### 12.4. Sai location/count hoặc thiếu fixture

Nếu expected match ở dòng 15 nhưng report ở dòng 16:

- Kiểm tra annotation nằm ngay trước lời gọi/sink tương ứng.
- Xem pattern có match một expression nhiều dòng không.
- Kiểm tra khác biệt phiên bản và cách rule engine đặt primary location.
- Chỉ điều chỉnh fixture khi kết luận kỳ vọng thực sự hợp lý.
- Đảm bảo test runner phát hiện **đúng số rules và fixtures**.

### 12.5. Ghi lại lỗi rule

| Field | Ví dụ |
| --- | --- |
| Rule ID | org.python.flask-command-flow |
| Tool version | Phiên bản đã pin của CI |
| Fixture | T-03: request → strip → os.system |
| Expected | Một finding ở sink |
| Actual | Không có finding |
| Error class | False negative hoặc parse/coverage gap |
| Suspected cause | Propagation model hoặc phiên bản engine |
| Action | Kiểm tra rule/engine, thêm regression case |
| Owner | AppSec rule maintainer |

## 13. Không nhầm lỗi rule với lỗ hổng runtime

| Kịch bản | Loại kết quả | Bước tiếp theo |
| --- | --- | --- |
| YAML sai, scanner không khởi tạo | Configuration failure | Sửa YAML; không báo 0 findings |
| Positive fixture không match | False negative trong rule/test setup | Triage và cải thiện rule |
| Negative fixture bị match | False positive hoặc nhãn sai | Xem lại contract và code |
| Fixture không parse được | Test data/parser failure | Sửa fixture/syntax hoặc scope |
| Rule test PASS, scan repository rỗng | Không tìm thấy trong scope | Không tự chứng minh an toàn |
| Scan repository có cảnh báo, reviewer kết luận sai | Finding false positive | Tuning hoặc suppression hẹp |
| DAST staging thấy hành vi khác | Runtime observation | Đối chiếu commit, deploy và quyền |

Chất lượng rule là một phần của DevSecOps, nhưng **không thay thế secure design, code review, kiểm thử nghiệp vụ và DAST**.

## 14. Đo chất lượng rule trên bộ nhãn độc lập

Fixture nhỏ kiểm tra regression, chưa đại diện cho codebase lớn. Để đo hiệu quả trong phạm vi đã định nghĩa, dùng **golden set** được review độc lập:

| | Thực sự vi phạm hợp đồng | Không vi phạm hợp đồng |
| --- | ---: | ---: |
| **Rule báo** | **TP** (True Positive) | **FP** (False Positive) |
| **Rule không báo** | **FN** (False Negative) | **TN** (True Negative) |

### Công thức

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

\[
F_1 = \frac{2 \times \text{Precision} \times \text{Recall}}
{\text{Precision}+\text{Recall}}
\]

Giả sử có **60 ca** được review: 20 positive và 40 negative. Rule báo đúng 16 positive, bỏ sót 4 positive, báo nhầm 6 negative và không báo 34 negative.

| Loại | Số ca |
| --- | ---: |
| TP | 16 |
| FN | 4 |
| FP | 6 |
| TN | 34 |

Khi đó:

- **Precision** = 16 / (16 + 6) ≈ **72,7%**.
- **Recall** = 16 / (16 + 4) = **80%**.
- **FPR** = 6 / (6 + 34) = **15%**.
- **F1** ≈ **76,2%**.

Đây là **dữ liệu ví dụ**, không phản ánh hiệu suất thực tế Semgrep. Với trường hợp mẫu số bằng 0, chỉ số đó phải được ghi **không xác định/không áp dụng** theo quy ước báo cáo, không tự điền 100%.

### Định nghĩa đơn vị đếm trước khi chấm

Một taint rule có thể tạo nhiều paths tới một sink; structural rule có thể match nhiều callsites cùng root cause. Cần quyết định:

- Một **callsite** là một ca?
- Một **source–sink pair** là một ca?
- Một **root cause** là một issue?
- Một **fixture function** là một ca?

Nếu annotation theo dòng nhưng benchmark theo root cause, phải có **mapping/dedup rõ**. Không coi mọi raw alert là một TP độc lập rồi tính precision sai.

### Tránh thiên lệch

- Không lấy tất cả positive từ output của chính rule đang được đánh giá.
- Không chỉ dùng code demo với tên biến dễ đoán.
- Có các mẫu từ nhiều module/framework và nguồn code đã ẩn dữ liệu nhạy cảm.
- Nhờ reviewer xác nhận nhãn độc lập với tác giả rule.
- Ghi parse errors/incomplete coverage **riêng**, không tính true negative.
- Giữ một tập **holdout cases** chưa dùng khi tuning để đo hiệu quả sau chỉnh sửa.

## 15. Test rule, scan repository và DAST trả lời những gì?

~~~mermaid
flowchart LR
    A["Custom Semgrep rule"] --> B["Rule tests: có match đúng fixtures?"]
    B --> C["Scan source revision"]
    C --> D["Triage code source/sink, guard, false positives"]
    D --> E["Fix + static regression"]
    E --> F["Deploy staging phù hợp"]
    F --> G["API/browser/DAST kiểm tra behavior"]
    G --> H["Verify fixed và lưu evidence"]
~~~

**Semgrep:** đưa ra bằng chứng tĩnh về vị trí/cấu trúc/luồng theo mô hình rule. **CodeQL:** có thể bổ sung path query/mô hình liên hàm phù hợp. **ZAP:** kiểm tra request/response trên bản deploy, nhưng không tự chỉ ra toàn bộ code path hoặc chính sách nghiệp vụ.

Ví dụ Semgrep tìm code nối SQL input. Nếu ZAP không báo injection, chưa được gọi Semgrep false positive: DAST có thể thiếu auth, chưa tới đúng endpoint hoặc rule runtime không tái hiện được. Ngược lại, một HTTP 500 do DAST tạo ra chưa tự chứng minh SQL injection. Phải đọc evidence và triage độc lập trước khi liên kết hai phía.

## 16. Quy trình TDD cho custom Semgrep rules

Một cách xây rule bền vững là áp dụng **test-driven development**: viết ca mong muốn trước, thấy nó thất bại hợp lý, sửa rule, rồi xác minh các ca cũ vẫn đạt.

### Bước 1 — Ghi điều kiện bảo mật và nhãn

Ví dụ: “Không cho phép lời gọi eval trực tiếp trong source sản phẩm.” Viết một fixture có hai positive và ba negative như mục 4. Đừng chỉ viết rule rồi tự dán nhãn theo kết quả hiện tại.

### Bước 2 — Tạo rule tối thiểu

Viết YAML với rule ID ổn định, languages, severity, message và **pattern phù hợp với hợp đồng**. Chưa cần tối ưu mọi trường hợp hiếm nếu chưa có test hoặc yêu cầu.

### Bước 3 — Chạy rule test

Kiểm tra:

- Parser đọc được rule và fixture.
- Rule test runner **phát hiện đúng số files/cases**.
- Mọi positive đã gắn **ruleid** được match ở expected location.
- Mọi negative **ok** không bị báo.
- Không có trường hợp bị bỏ qua do sai language/scope.

### Bước 4 — Mở rộng positive theo trường hợp code thực

Thêm formatting variants, imports, alias, helper, input propagation và framework patterns **cần có**. Với rule taint, đưa vào ca source qua nhiều biến hoặc function khi công cụ hỗ trợ.

### Bước 5 — Mở rộng negative và giảm false positives

Thêm constant, parser an toàn, sink đã được bảo vệ, code test-only hoặc wrapper an toàn được xác minh. **Không thêm sanitizer chỉ vì một test đỏ**: trước hết phải chứng minh guard đúng semantics.

### Bước 6 — Pilot trên repository đại diện

Chạy rule ở **chế độ quan sát** trên code được phép, so review verdict, runtime, coverage và số findings phải triage. Ghi những ca tool không parse được, không coi chúng là TN.

### Bước 7 — Chặn hồi quy và phát hành

Đưa test rule vào CI của repository quản lý rules, pin engine version; rollout **warn → required** nếu chất lượng đủ. Khi một false positive/negative mới được xác minh, bổ sung fixture tái hiện **trước khi sửa rule** để tránh lặp lại.

~~~mermaid
flowchart LR
    A["Viết rule spec"] --> B["Positive/negative fixtures"]
    B --> C["Rule test"]
    C --> D{"Có test fail?"}
    D -->|Có| E["Sửa rule/test sau review"]
    E --> C
    D -->|Không| F["Pilot trên code đại diện"]
    F --> G["Đo FP/FN/coverage/runtime"]
    G --> H["Peer review + version"]
    H --> I["CI shadow → warn → required"]
    I --> J["Regression/upgrade tests"]
    J --> B
~~~

## 17. Đưa rule tests vào CI/CD mà không nuốt lỗi

Một pipeline SAST tốt nên có hai bước độc lập:

1. **Test custom rules:** kiểm chứng YAML/rule logic với fixture.
2. **Scan source dự án:** tìm findings trên revision đang build, kiểm tra tool status và độ phủ.

Nếu rule test thất bại, không tiếp tục coi output scanner là sạch. Nếu repository scan bị parser error, không chỉ xuất số findings=0 rồi pass.

### Workflow GitHub Actions minh họa

~~~yaml
name: semgrep-rules-and-scan

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Check pinned Semgrep version
        run: semgrep --version
      - name: Test custom rules against labeled fixtures
        run: ./ci/security/test-semgrep-rules.sh
      - name: Scan application and collect report
        run: ./ci/security/scan-semgrep.sh
      - name: Evaluate scanner status and rule policy
        if: always()
        run: ./ci/security/evaluate-semgrep-gate.sh
~~~

Đây là **khung cấu trúc**, không phải pipeline chạy ngay: các script giả định phải được xây, Semgrep phải được cài đặt/ghim phiên bản trong CI, rule paths/fixture discovery phải được kiểm tra. Với production, nên cân nhắc **pin actions và tool images theo reviewed commit SHA/digest**, cấp quyền tối thiểu, không cho PR không tin cậy truy cập secrets.

### Hợp đồng của test-semgrep-rules.sh

~~~text
INPUT:
  - Semgrep version và rule pack revision
  - Danh sách rule IDs bắt buộc
  - Đường dẫn labeled fixtures và expected case count

WORK:
  - Validate rule config và parser
  - Chạy rule tests theo CLI được pin
  - So số tests discovered/expected
  - Báo positive/negative mismatches và fixture parse errors

OUTPUT:
  - status: COMPLETED / FAILED_RULE_CONFIG / TEST_FAILURE / INCOMPLETE
  - count: rules tested, positive cases, negative cases, errors
  - artifact refs, run ID, source commit và reviewer owner
~~~

**Một lần test runner exit 0 nhưng phát hiện 0 fixture không phải PASS.** Nếu không đủ fixture vì sai đường dẫn/runner lỗi, trạng thái là **INCOMPLETE**. CI cần kiểm tra điều kiện này trước khi đánh giá findings trên ứng dụng.

### Hợp đồng của scan-semgrep.sh

~~~text
INPUT:
  - Repository commit và scan root
  - Rule profile/version đã được test
  - Required languages/modules, excludes được duyệt

OUTPUT:
  - Finding JSON có rule IDs và source locations
  - Scan status, warnings/errors, parse failures
  - Files/modules analyzed, files excluded, missing required coverage
  - Time budget, runner status và policy evaluation input
~~~

Lệnh quét có thể trả exit nonzero vì **findings theo options/policy** hoặc vì **tool error**. Gate phải phân loại theo **CLI mode, report và log thực tế**, không hard-code “nonzero là lỗi scanner” hoặc “zero là ứng dụng an toàn”.

## 18. Versioning, regression và quản trị rule

Một custom rule cần quản lý như **mã có chủ sở hữu**:

| Hạng mục | Quy định gợi ý |
| --- | --- |
| Rule ID | Ổn định; thay khi semantics thay đổi đáng kể theo policy |
| Source control | Rule YAML, fixtures, review comment và changelog được version hóa |
| Tool version | Pin Semgrep version/edition phù hợp, ghi trong báo cáo |
| Test cases | Positive/negative/edge do hai phía developer–AppSec review |
| PR rule change | Có test diff và reason, không chỉ sửa message |
| FP suppression | Hẹp theo finding/path, có lý do và owner, review khi code thay đổi |
| CI rollout | Shadow hoặc warn trước khi enforce nếu rule mới nhiều nhiễu |
| Rule upgrade | So cùng code revision, profile, phạm vi, baseline |
| Maintenance | Owner được nhắc khi framework/sink/source API đổi |
| Rollback | Có bản quy tắc và test suite ổn định để khôi phục |

### Khi nâng Semgrep version

1. Chạy **tất cả rule tests** trên version cũ và mới với cùng fixtures.
2. So kết quả match/non-match, vị trí line, parse errors và execution time.
3. Kiểm tra engine hoặc language parser có thay đổi semantics không.
4. So findings trên **cùng commit/scope** của repository đại diện.
5. Triage khác biệt và cập nhật fixture chỉ khi có lý do bảo mật đúng.
6. Kiểm tra artifacts/JSON schema, report ingestion và required checks.
7. Chỉ nâng version sau review, không đổi engine/rule mà không có baseline.

Nếu số cảnh báo giảm sau nâng cấp, nguyên nhân có thể là **rule tốt hơn** hoặc **mất coverage**. Nếu số cảnh báo tăng, có thể là rule phát hiện thêm hoặc sinh false positives; không tự gán tất cả thành lỗi mới do developer gây ra.

## 19. False positive, false negative và suppression

Một rule pattern cấm API có thể được thiết kế cố tình **báo rộng**: hễ dùng API cấm thì báo, kể cả đầu vào là constant. Đó **không phải false positive** nếu hợp đồng cấm API tuyệt đối.

Ngược lại, nếu hợp đồng chỉ tìm **untrusted input tới sink**, match một constant có thể là false positive. Kết luận phải theo **rule intent**, không theo severity/CWE.

### Khi triage false positive

- Xem code và bối cảnh đầy đủ; không dựa vào tên hàm.
- Kiểm tra nguồn dữ liệu và sink mà tool thực sự match.
- Đọc guard/sanitizer/authorization **trước khi sink**, đúng ngữ cảnh.
- Xác minh rule model đang dùng có phù hợp framework không.
- Tạo **negative fixture** mô tả đúng lý do an toàn.
- Tinh chỉnh rule hoặc tạo suppression **cụ thể, có lý do và review**.

### Khi triage false negative

- Xác nhận positive mẫu thực sự vi phạm hợp đồng.
- Xem thiếu pattern syntax, source/sink, wrapper hoặc dataflow scope ở đâu.
- Kiểm tra file có được scan và parse thành công không.
- Thêm **positive fixture** tái hiện trước khi sửa.
- Nếu engine không hỗ trợ, ghi coverage gap và chọn control bổ sung: query CodeQL, code review, API test hoặc DAST phù hợp.

### Đừng dùng suppression để đạt kết quả đẹp

~~~text
Issue: Custom Semgrep rule báo sai ở một helper cụ thể.
Sai:
  - Tắt toàn rule trên mọi repo.
  - Xóa fixture negative khó.
  - Ghi finding "risk accepted" thành false positive.

Đúng:
  - Xác minh helper bảo vệ source/sink thật sự.
  - Viết negative fixture tương ứng.
  - Tune rule hoặc suppress hẹp, có owner và lịch review.
  - Giữ full test suite tránh sinh false negatives mới.
~~~

**False positive:** điều kiện rule mô tả không tạo ra rủi ro trong ngữ cảnh đã xác minh. **Risk accepted:** rủi ro thật vẫn tồn tại nhưng được chấp nhận theo quyền hạn/điều kiện; không được gộp thành một loại.

## 20. Bài tập thực hành 1 — Thiết kế fixture cho quy tắc cấm eval

Giả định nhóm có chính sách: **“Không gọi eval trực tiếp trong JavaScript/TypeScript source.”** Rule khởi đầu:

~~~yaml
rules:
  - id: org.javascript.no-eval
    languages: [javascript, typescript]
    severity: ERROR
    message: "Avoid direct eval"
    pattern: eval(...)
~~~

### Yêu cầu

Viết file fixture với ít nhất:

- **Ba mẫu dương:** eval(variable), eval(constant), eval(expression).
- **Ba mẫu âm:** JSON.parse(value), String(value), một comment/string nhắc tên eval.
- Một trường hợp **biên**: globalThis.eval(value), nêu rõ đã kiểm chứng rule có match hay chưa và có nằm trong chính sách không.
- Sau khi chạy rule test, ghi **rule version, số positive/negative và mismatch**.

### Lời giải tham khảo

~~~javascript
function ruleFixture(userInput) {
  // ruleid: org.javascript.no-eval
  eval(userInput);

  // ruleid: org.javascript.no-eval
  eval("1 + 1");

  // ruleid: org.javascript.no-eval
  eval(userInput + " ");

  // ok: org.javascript.no-eval
  const obj = JSON.parse(userInput);

  // ok: org.javascript.no-eval
  const text = String(userInput);

  // ok: org.javascript.no-eval
  const message = "eval(userInput) is text, not a call";

  return [obj, text, message];
}
~~~

**Lưu ý:** đây là fixture học tập có code cố tình vi phạm chính sách; không gọi hàm này trong production. Trường hợp **globalThis.eval** phải được thử riêng trên Semgrep version đang pin, không tự gán ruleid chỉ vì tên chứa eval. Nếu tổ chức cấm mọi hình thức dynamic execution, phải xây thêm rule/controls cho những hình thức ngoài hợp đồng trực tiếp này.

**Câu hỏi tự kiểm:** Vì sao eval('1+1') vẫn là positive? Vì **hợp đồng cấm API**, không chỉ cấm dữ liệu đến từ request.

## 21. Bài tập thực hành 2 — Đọc và sửa một test taint

Cho quy tắc nguồn **request.args.get(...)** và sink **os.system(...)**. Xem code:

~~~python
from flask import request
import os

def case_a():
    command = request.args.get("cmd", "")
    os.system(command)

def case_b():
    command = request.args.get("cmd", "").strip()
    os.system(command)

def case_c():
    os.system("echo ready")
~~~

### Câu hỏi

1. Case nào là positive theo hợp đồng source-to-sink?
2. Case nào là negative theo hợp đồng đó?
3. Vì sao **strip()** không phải sanitizer hợp lệ của shell command?
4. Nếu case_b không bị báo, bạn cần kiểm tra những gì trước khi bổ sung pattern?
5. Nếu quy định tổ chức cấm **mọi os.system**, bộ nhãn phải đổi thế nào?
6. Nếu engine không theo được helper khác file, có được coi case đó an toàn không?

### Đáp án

**1.** **A và B** là positive theo ý định rule: dữ liệu ngoài tới sink. Cần xác minh khả năng thực tế của matcher/taint engine trên version được pin.

**2.** **C** là negative đối với **rule taint chỉ báo nguồn Flask**, dù policy khác có thể cấm dùng os.system nói chung.

**3.** strip() chỉ loại khoảng trắng đầu/cuối; nó không chuyển dữ liệu thành một **argument tách khỏi shell syntax**.

**4.** Đầu tiên xác nhận rule YAML, source pattern, sink pattern, parser và dataflow propagation. Kiểm tra file đã được phân tích và engine hỗ trợ chuỗi gọi. Đưa ca này vào regression fixtures, không bỏ nhãn chỉ để đạt PASS.

**5.** C trở thành positive nếu hợp đồng đổi thành **cấm mọi os.system**. Khi ấy structural rule có thể phù hợp hơn; đó là một yêu cầu khác, không phải bug của rule taint cũ.

**6.** Không. Đây là **coverage gap** hoặc false negative cần xử lý bằng model, query/tool bổ sung hoặc review. **Không tìm thấy finding không phải bằng chứng đã an toàn.**

## 22. Bài tập thực hành 3 — Tính chất lượng và sửa quy tắc

Một nhóm có 60 ca đã gán nhãn: 20 ca vi phạm hợp đồng, 40 ca an toàn. Rule báo 22 cảnh báo sau khi dedup đúng đơn vị, trong đó có 16 ca thật và 6 ca sai.

### Câu hỏi

1. TP, FP, FN, TN bằng bao nhiêu?
2. Precision, recall, FPR và F1 bằng bao nhiêu?
3. Nếu 6 FP làm tốn 12 phút review mỗi ca, thời gian review là bao nhiêu?
4. Nếu có 4 FN đều ở **wrapper riêng của framework** chưa được model, bạn sẽ thay gì?
5. Nếu parser lỗi ở 10 ca khác ngoài 60 ca trên, có được đưa chúng vào TN không?

### Đáp án

**1.** TP=16, FP=6, FN=4, TN=34.

**2.** Precision≈**72,7%**; recall=**80%**; FPR=**15%**; F1≈**76,2%**.

**3.** 6 × 12 = **72 phút** review cho mẫu này, chưa tính việc trao đổi và fix.

**4.** Kiểm tra framework model, source/sink wrapper hoặc khả năng liên hàm của engine; bổ sung positive fixtures và rerun toàn bộ negative để tránh tăng FP.

**5.** Không. Lỗi parse là **chưa được đánh giá**, không phải true negative. Cần sửa parser/scope hoặc chọn phương án kiểm tra khác và báo coverage gap.

## 23. Kịch bản vận hành — rule test đã PASS nhưng CI vẫn cần chặn

Tình huống:

~~~text
Rule tests:
  org.javascript.no-eval      PASS (3 positive, 3 negative)
  org.python.flask-command-flow PASS (2 positive, 2 negative)

Repository scan:
  Tool started: true
  JS files analyzed: 120/120
  Python files analyzed: 85/100
  Python parse errors: 15 files
  Findings: 0 from analyzed files

Proposed dashboard: "0 vulnerabilities, security PASS"
~~~

### Vì sao dashboard này sai?

- Rule test PASS chỉ nói **mẫu đã gán nhãn** được nhận diện đúng.
- Repo scan chưa phân tích được **15/100 file Python**.
- “0 findings” chỉ thuộc **205 file đã được phân tích thành công**, không phải toàn bộ required scope.
- Nếu 15 file Python là source/module bắt buộc theo policy, gate phải ghi **INCOMPLETE_SAST_COVERAGE** và xử lý trước khi cho qua kiểm tra bắt buộc.

### Mẫu kết quả nội bộ minh họa

~~~yaml
semgrep_check:
  run_id: "ci-demo-042"
  source_revision: "example-commit-42"
  tool_version: "pinned-version"
  rule_pack_revision: "rules-example-v4"

  rule_tests:
    status: "completed"
    rules_expected: 2
    rules_tested: 2
    positive_expected: 5
    negative_expected: 5
    mismatch_count: 0

  repository_scan:
    status: "partial"
    javascript_files_expected: 120
    javascript_files_analyzed: 120
    python_files_expected: 100
    python_files_analyzed: 85
    parse_error_files: 15
    findings_observed: 0

  gate:
    decision: "BLOCK"
    reason: "Required Python scope not fully analyzed"
    owner: "appsec-ci"
    next_action: "Fix parser/scan scope, rerun same revision"
~~~

Schema này **do đội tự thiết kế**, không phải output native Semgrep. Nó phân biệt **quy tắc đạt test**, **source scan chưa đủ** và **quyết định của gate**. Bản kết quả sau sửa phải gắn đúng commit/ruleset và nêu rõ coverage thực tế.

## 24. Các sai lầm phổ biến và biện pháp tránh

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ viết một mẫu có lỗi | False positives không bị phát hiện | Luôn có positive + negative + edge cases |
| Viết nhãn sau khi thấy output, không có spec | Rule “đúng” vì expected được sửa theo scanner | Xác định rule contract trước |
| Gọi mọi match là lỗ hổng exploitable | Sai severity, tăng noise | Triage source/sink, guard và runtime khi cần |
| Gọi ca không match là an toàn | Bỏ sót false negatives | Review hợp đồng và expected positive variants |
| Không phân biệt pattern với taint | Báo hằng số hoặc không theo nguồn | Chọn kiểu quy tắc theo yêu cầu |
| Coi strip()/replace() là sanitizer shell | Tạo false negatives nghiêm trọng | Mô hình hóa control thật, tránh shell |
| Đặt annotation ở dòng khác match | Rule test báo mismatch giả | Đối chiếu primary finding location |
| Chỉ kiểm tra test command exit 0 | 0 fixture discovered vẫn trông xanh | Kiểm tra expected rule/case counts |
| Fixture sai cú pháp nhưng vẫn tính TN | Giảm giả tạo tỷ lệ FN | Ghi parse/coverage gap |
| Chạy quét chỉ file đổi cho dataflow liên hàm | Thiếu source/sink ở tệp khác | Phạm vi phân tích phù hợp loại rule |
| Bỏ test wrapper/import alias | False negative ngoài fixture đơn giản | Thêm edge/real-world cases |
| Suppress global chỉ vì một FP | Che lỗi thật ở toàn repo | Suppress hẹp, review và expiry |
| Gọi rule test PASS là app an toàn | Sai phạm vi bằng chứng | Scan source và kiểm thử runtime khi cần |
| Dùng CodeQL/ZAP để chấm cú pháp Semgrep | So sai đối tượng | Mỗi công cụ có đơn vị bằng chứng riêng |
| Tắt rule khi CI chậm mà không có kế hoạch thay | Mất bảo vệ | Tối ưu profile, schedule, đo coverage |
| Nâng engine không retest | Rules thay semantics bất ngờ | Pin version, rerun golden tests và pilot |
| Không bảo vệ rule scripts trên PR không tin cậy | Rò secret/chiếm runner | Least privilege, review và isolation |
| Lưu raw report chứa token/source bí mật | Tạo sự cố bảo mật mới | Redact, RBAC, retention |
| Chỉ nhìn số alerts giảm | Tưởng rule tốt hơn dù parser lỗi | Theo dõi TP/FP/FN, scan completion, scope |

## 25. Checklist nghiệm thu quy tắc Semgrep

**Đặc tả**

- [ ] Có rule ID duy nhất, ngôn ngữ và mục đích rõ.
- [ ] Có **điều kiện bắt buộc báo** và **điều kiện không nên báo**.
- [ ] Phân biệt **cấm API structural** với **taint source-to-sink**.
- [ ] Mô tả giới hạn engine, framework, wrapper và liên hàm.
- [ ] Có owner và quy trình review false positives/negatives.

**Fixture và kiểm thử**

- [ ] Fixture có **ruleid** cho positive và **ok** cho negative.
- [ ] Rule ID trong annotations khớp với YAML.
- [ ] Có direct, intermediate, safe alternative và edge cases.
- [ ] Không gán safe chỉ vì scanner không báo hoặc code đổi tên API.
- [ ] Tệp fixture có syntax hợp lệ, đúng parser/language.
- [ ] Test runner đọc **đúng số rules và fixtures** dự kiến.
- [ ] Mọi mismatch được phân loại config, FP, FN, location hoặc coverage.
- [ ] Có golden/holdout set được review độc lập.
- [ ] Khi sửa rule, tất cả regression fixtures cũ vẫn đạt.

**Kết quả và bằng chứng**

- [ ] Có tool/version/ruleset, commit và scan root trong báo cáo.
- [ ] Findings có rule ID, file/line/message, trace nếu engine hỗ trợ.
- [ ] Không tự suy runtime exploit hoặc độ chắc chắn từ CWE/severity.
- [ ] Có đánh giá precision/recall và đơn vị đếm rõ khi pilot.
- [ ] Parser/build/scan errors không được coi là 0 findings.
- [ ] False positive và risk accepted có kết luận khác nhau.

**CI/CD**

- [ ] Rule tests là required check trước khi publish rule quan trọng.
- [ ] Repository scan còn kiểm tra status và phạm vi ngôn ngữ/module.
- [ ] Scanner failure/timeout/missing artifact không tự động PASS.
- [ ] Rule mới có rollout shadow/warn/required thích hợp.
- [ ] Có người phê duyệt, version pin, changelog và rollback.
- [ ] Báo cáo được redacted, kiểm soát quyền và retention.
- [ ] PR không tin cậy không chạy rule scripts với production/staging secrets.

## Ghi nhớ

**Một quy tắc Semgrep chỉ đáng tin khi nó được kiểm thử cả theo hướng phát hiện và không phát hiện.** Hãy viết hợp đồng trước: mẫu nào **phải báo** và mẫu nào **phải an toàn**; tạo fixture với **ruleid/ok**, chạy rule tests, phân loại mismatch rồi thử trên mã đại diện. Structural rule phù hợp với **cấm API hoặc nhận diện cú pháp**, còn taint rule phù hợp với **nguồn dữ liệu không tin cậy tới sink**, miễn là source/sink/sanitizer và khả năng engine được mô hình hóa đúng. Không coi test PASS là ứng dụng an toàn; tiếp tục đọc mã, triage, dùng CodeQL/DAST khi cần, theo dõi precision/recall và đưa rule đã review vào CI/CD có **quản lý phiên bản, kiểm tra coverage và fail-safe khi scanner lỗi**.
