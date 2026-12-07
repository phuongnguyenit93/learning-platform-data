# Mô hình hóa nguồn dữ liệu và điểm sử dụng nguy hiểm bằng quy tắc taint

Một cảnh báo bảo mật có ý nghĩa không chỉ cho biết mã nguồn chứa lời gọi **subprocess.run**, **executeQuery** hoặc **innerHTML**. Câu hỏi cốt lõi là **giá trị chưa tin cậy có thể đi từ đâu, qua những biến và phép biến đổi nào, tới điểm có nguy cơ diễn giải dữ liệu thành lệnh, truy vấn, HTML hoặc địa chỉ mạng hay không**. Đây là bài toán **taint analysis** (phân tích dòng dữ liệu có mức độ tin cậy).

Trong chương **SAST với Semgrep** của mô-đun **DEVSECOPS_SAST_DAST**, bài này hướng dẫn viết và đánh giá **quy tắc taint** để mô hình hóa **source (nguồn dữ liệu)**, **propagation (lan truyền)**, **sanitizer/barrier (xử lý an toàn)** và **sink (điểm sử dụng nguy hiểm)**. Theo mục tiêu mô-đun, người học đồng thời biết phân biệt **SAST với DAST**, đọc và xác minh findings, nhận diện false positive/false negative, cũng như kết hợp **Semgrep, CodeQL, ZAP** trong CI/CD.

**Sau khi học, bạn có thể:**

- Giải thích sự khác biệt giữa một pattern tìm lời gọi nguy hiểm và một **source-to-sink taint flow**.
- Viết quy tắc **mode: taint** với **pattern-sources, pattern-sinks**; chọn phạm vi source/sink bằng **exact** và **focus-metavariable**.
- Phân biệt những giá trị **chưa tin cậy** với những giá trị thật sự có thể thay đổi cấu trúc SQL, shell command, HTML, URL hoặc lệnh template.
- Dùng **pattern-sanitizers** có trách nhiệm, không khai báo hàm validation bất kỳ là sanitizer; hiểu giới hạn của xử lý **by-side-effect**.
- Nhận biết khi cần **custom propagators, taint labels, interprocedural/interfile analysis** và các tính năng phụ thuộc phiên bản/engine.
- Xây bộ **rule tests** có positive/negative fixtures, chạy kiểm tra YAML/rules và đọc **taint traces**.
- Triển khai rules vào pipeline với cơ chế **scanner health, triage, suppression, coverage và retest**.
- Biết kết hợp **CodeQL** để đối chiếu dataflow và **ZAP/kiểm thử tích hợp** để xác minh hành vi runtime trong môi trường được cấp quyền.

> **Phạm vi an toàn:** Mọi ví dụ dùng ứng dụng/giá trị giả trong lab hoặc source được phép kiểm tra. Không thử khai thác trên production, không làm lộ secret/PII trong findings hoặc CI artifacts. Rule SAST tạo **tín hiệu cần xác minh**; một alert không tự chứng minh lỗ hổng có thể khai thác. Tài liệu này chỉ biên soạn kiến thức và ví dụ, **không chạy Semgrep, Docker, Java hoặc ZAP**.

## 1. Tại sao cần taint analysis thay vì chỉ tìm hàm nguy hiểm?

Một rule ở **search mode** có thể phát hiện tất cả lời gọi **eval(...)**, **Runtime.exec(...)** hoặc **Statement.executeQuery(...)**. Nhưng không phải mọi lời gọi đều bị khai thác:

~~~python
import subprocess

# Command structure fixed by application; arguments remain data.
subprocess.run(["grep", "--", "literal", "fixture.txt"], check=True)

# Dangerous shell interpretation if name is untrusted.
cmd = "grep -- " + user_input()
subprocess.run(cmd, shell=True)
~~~

Trong trường hợp thứ nhất, ứng dụng truyền argument list không dùng shell. Trong trường hợp thứ hai, giá trị từ user có thể trở thành một phần của shell command line vì **shell=True**. Một rule chỉ tìm mọi lời gọi subprocess.run sẽ gây nhiều nhiễu; một rule chỉ tìm biến tên **cmd** thì bỏ sót những tên khác. Ta cần mô hình **đường truyền dữ liệu và ngữ cảnh của sink**.

### 1.1. Sơ đồ nguồn, lan truyền và sink

~~~mermaid
flowchart LR
    A["HTTP parameter / file / queue"] --> B["Source: untrusted"]
    B --> C["Assignment / concatenation / helper"]
    C --> D{"Correct context-specific protection?"}
    D -- "Không" --> E["Dangerous sink"]
    D -- "Có" --> F["Safer data use"]
    E --> G["Taint finding cần xác minh"]
~~~

**Taint** nghĩa là theo mô hình rule, dữ liệu có nguồn chưa tin cậy hoặc thuộc lớp nhạy cảm cần theo dõi. **Tainted không tự đồng nghĩa độc hại**, và **không có taint finding không tự đồng nghĩa an toàn**.

### 1.2. Taint analysis khác dataflow nói chung

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Dataflow** | Mối quan hệ giá trị được tạo/truyền qua chương trình | x = request.args.get("q"); y = x |
| **Taint analysis** | Dataflow kết hợp nhãn trust/provenance và sink policy | q chưa tin → shell command |
| **Source** | Vị trí tạo/giới thiệu dữ liệu cần theo dõi | request.args.get("q") |
| **Propagation** | Chuyển taint từ biểu thức sang giá trị khác | formatted = "prefix" + q |
| **Sanitizer** | Chuyển/loại dữ liệu nguy hiểm **đúng ngữ cảnh** | HTML-text encoder cho HTML-text sink |
| **Sink** | Vị trí cần một điều kiện bảo mật trước khi dùng dữ liệu | subprocess.run(cmd, shell=True) |
| **Barrier/guard** | Điều kiện chặn path hoặc ràng buộc giá trị | Return khi không nằm allowlist |
| **Finding** | Đường source→sink theo mô hình phân tích | Rule ID + code location + trace |

Một source **có thể** dẫn tới nhiều sink; một sink **có thể** nhận từ nhiều source. Một công cụ có thể chỉ hiện **một taint trace đại diện**, nên khi triage phải tự xem những đường còn lại. Theo tài liệu Semgrep hiện hành, taint results có trace và dedup khi nhiều luồng cùng dẫn đến một sink.

## 2. Thiết kế threat model trước khi viết YAML

Không bắt đầu với cú pháp Semgrep trước khi trả lời:

1. **Chúng ta lo lỗ hổng gì?** SQLi, command injection, XSS, SSRF, unsafe deserialization, path traversal hay secret leakage?
2. **Dữ liệu chưa tin từ đâu?** HTTP query/body/header/cookie, upload filename, message queue, DB field do tenant nhập, webhook, CSV?
3. **Dữ liệu qua tầng nào?** Controller, service, helper, serializer, object field, map/collection, repository?
4. **Sink nào thật sự nguy hiểm?** Argument thứ mấy; shell=True hay list arguments; raw SQL string hay prepared bound value?
5. **Biện pháp bảo vệ nào phù hợp?** Parameter binding, allowlist, output encoding theo context, URL policy, fixed command argument vector?
6. **Rule cần chạy ở phạm vi nào?** Language/framework, module, codebase, engine, runtime build?
7. **Đầu ra nào là đúng/sai?** Positive fixture và negative fixture có đáp án review độc lập.

### 2.1. Bảng nguồn và sink theo lớp ứng dụng

| Lỗi cần phát hiện | Source thường gặp | Sink đáng kiểm | Không nên tự coi là sanitizer |
|---|---|---|---|
| SQL injection | HTTP query/body, CSV, persisted user data | Raw SQL execution, dynamic JPQL/HQL | Regex validate chung, replace dấu nháy |
| Command injection | Form field, job payload, import | Shell interpreter, command string với shell=True | trim, lower, quote đơn giản |
| XSS | Request/DB content do user nhập | HTML/JS/DOM rendering không encode | SQL parameter binding, HTML encoder sai context |
| SSRF | URL/path/header do user điều khiển | HTTP client/fetch/connect | Regex hostname, check URL ban đầu nhưng follow redirect |
| Path traversal | Filename, path segment | File open/write/delete | Loại chuỗi "../" đơn thuần |
| Unsafe deserialization | Cookie, upload, queue payload | Deserializer dạng thực thi đối tượng nguy hiểm | Base64 decode, JSON parse hình thức |
| Log injection | HTTP header, query | Unstructured log line | SQL parameterization |
| Sensitive data leak | Secret/PII từ DB/config | Public log/response/third-party sink | Chỉ kiểm input hợp lệ |

**Một source không nhất thiết là HTTP.** Khi DB/queue lưu dữ liệu do người dùng cung cấp, một worker dùng lại dữ liệu đó để tạo raw SQL vẫn có nguy cơ **second-order SQLi**.

### 2.2. Phạm vi tài sản và môi trường

Một đường source→sink trong test helper có thể không nằm trong build production. Ngược lại, code production có thể bị route firewall chặn và nguy cơ khai thác phụ thuộc cấu hình. Rule chỉ là lớp phân tích source; **triage phải ghi source commit, deploy version, guard, role, tenant, asset**.

## 3. Cấu trúc cơ bản của Semgrep taint rule

Một quy tắc Semgrep nằm trong YAML với các field chính:

~~~yaml
rules:
  - id: demo-python-command-taint
    languages: [python]
    severity: WARNING
    mode: taint
    message: >
      Review untrusted input reaching a shell command.
      Prefer a fixed argument list without shell=True.
    pattern-sources:
      - pattern: user_input(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
~~~

**Diễn giải:**

- **rules:** danh sách một hoặc nhiều quy tắc.
- **id:** định danh ổn định để gắn finding, tests, dashboard, suppression; đây là ID giả.
- **languages:** parser ngôn ngữ mã nguồn, ở đây Python.
- **severity:** tín hiệu triage ban đầu do rule quy định, **không** chứng minh exploitability.
- **mode: taint:** cho phép theo dõi dữ liệu từ source đến sink.
- **pattern-sources:** các biểu thức được coi là nguồn dữ liệu cần theo dõi.
- **pattern-sinks:** những biểu thức hoặc đối số mà taint chạm tới cần cảnh báo.
- **focus-metavariable:** ở đây giới hạn **sink là đối số command string**, không đánh dấu mọi đối số của subprocess.run.

Đây là **rule giảng dạy phạm vi hẹp**, chưa được kiểm thực thi trong tác vụ biên soạn. Trước khi dùng trên repository thật, cần kiểm parser/version, thêm variants (subprocess.Popen, os.system, wrappers), và kiểm rule tests. Những ví dụ về **user_input(...)** đại diện một API giả của lab, không phải source được Semgrep tự nhận diện cho mọi ứng dụng.

### 3.1. Các nhóm pattern

| YAML key | Chức năng | Bắt buộc trong mẫu điển hình? |
|---|---|---|
| **pattern-sources** | Định nghĩa dữ liệu bị gắn taint | Có |
| **pattern-sinks** | Định nghĩa hành vi cần chặn/đánh giá | Cần cho rule kiểu phát hiện source→danger |
| **pattern-sanitizers** | Mô hình chuyển dữ liệu thành an toàn theo context | Tùy chọn |
| **pattern-propagators** | Mô hình truyền taint tùy chỉnh ngoài propagation mặc định | Tùy chọn; kiểm engine/edition |
| **options** | Điều chỉnh sensitivity, behavior, interfile khi được hỗ trợ | Tùy chọn |
| **metadata** | CWE, category, references, confidence/rule ownership | Nên có cho production rules |

Theo tài liệu Semgrep, các nhóm pattern có thể dùng các operators như **pattern, patterns, pattern-either, pattern-regex**, cùng phạm vi matching phù hợp. Không giả định mọi phiên bản/engine hỗ trợ tất cả **advanced/pro features**.

### 3.2. Taint rule không phải lúc nào cũng là lựa chọn tốt nhất

| Tình huống | Kỹ thuật phù hợp |
|---|---|
| Cấm gọi weak hash algorithm | Search rule đơn giản |
| Hardcoded debug=true | Search mode |
| HTTP input đi qua nhiều biến tới shell | Taint mode |
| Mọi response thiếu HSTS trên runtime | DAST ZAP hoặc header integration test |
| User A đọc object B trái quyền | A/B authorization integration test, bổ trợ SAST |
| Secret nằm trong commit history | Secret scanning / SCM history check |
| Dependency CVE | SCA/lockfile/SBOM và applicability |
| SSRF bị chặn bởi runtime egress proxy | Kết hợp SAST + runtime network test |

Đừng ép taint rule nhận diện những thuộc tính mà source code không đủ chứng cứ, đặc biệt là **business authorization** và **runtime gateway policy**.

## 4. Quy tắc đầu tiên theo bước: từ Python source tới shell sink

Giả sử ứng dụng lab có hàm **user_input()** đọc dữ liệu không tin cậy, và sink chạy lệnh shell khi **shell=True**.

~~~python
import subprocess

def user_input():
    return "fixture-value"

def vulnerable():
    raw = user_input()
    command = "grep -- " + raw
    # Candidate: untrusted command string interpreted by shell.
    subprocess.run(command, shell=True, check=True)
~~~

**Về bảo mật:** Shell diễn giải cú pháp của command string. Tùy input, tài nguyên và quyền process, có nguy cơ **command injection**. Không cần thực thi giá trị có ý định phá hoại để kiểm rule; test static trên fixture là đủ cho bước SAST.

### 4.1. Trình tự phân tích

~~~text
user_input()       -> SOURCE
raw                -> tainted variable
"grep -- " + raw   -> tainted concatenation
command            -> tainted assignment
subprocess.run(...) with shell=True, command argument
                   -> SINK
finding             -> source-to-sink taint path
~~~

Nếu thay command bằng literal cố định trong một nhánh, rule phải xem liệu **còn đường taint có thể tới sink** không. Nếu đổi sang **subprocess.run(["grep", "--", raw, "fixture.txt"], check=True)** với **shell=False**, đó không phải shell command string injection qua cùng sink; vẫn phải xét command option injection và binary/path permissions riêng.

### 4.2. Positive và negative controls

~~~python
import subprocess

def user_input():
    return "fixture"

def positive_case():
    data = user_input()
    command = "grep -- " + data
    # ruleid: demo-python-command-taint
    subprocess.run(command, shell=True)

def negative_case():
    data = user_input()
    # ok: demo-python-command-taint
    subprocess.run(["grep", "--", data, "fixture.txt"], check=True)

def constant_shell_command():
    # ok: demo-python-command-taint
    subprocess.run("echo fixed", shell=True)
~~~

**Chú ý:** Một shell command hằng vẫn nên review policy và runtime permissions, nhưng không phải source→shell flow từ **user_input(...)**. Label **ok** ở đây chỉ nói rule này không nên báo finding, **không là chứng chỉ an toàn toàn chương trình**.

### 4.3. Rule không tự biết mọi hàm đọc dữ liệu

Nếu input đến từ **flask.request.args.get("q")** hoặc **request.get_json()**, rule source giả **user_input(...)** sẽ bỏ sót. Hãy mở rộng theo đúng framework và những trường hợp rule thực sự cần. Ví dụ:

~~~yaml
pattern-sources:
  - pattern-either:
      - pattern: request.args.get(...)
      - pattern: request.form.get(...)
      - pattern: request.headers.get(...)
    exact: true
~~~

Ví dụ này giả định biến **request** đã được import và dùng theo API Flask, không mô hình mọi aliases hoặc custom wrappers. Rule nào cũng cần test với source thực trong codebase.

## 5. Metavariables và cú pháp pattern trong taint rule

**Metavariable** của Semgrep bắt đầu bằng **$**, ví dụ **$CMD**, **$SOURCE**, **$SQL**, **$URL**. Dấu **...** biểu thị vùng mã/argument biến thiên theo grammar phù hợp.

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: subprocess.run($CMD, shell=True)
      - focus-metavariable: $CMD
~~~

Tức là:

- Tìm lời gọi **subprocess.run** có đối số command và tham số shell=True đúng hình thức pattern.
- Gán phần khớp command cho **$CMD**.
- Giới hạn sink tại **$CMD** để taint trong tham số khác không gây alert ngoài ý định.
- Nếu tên hàm bị alias, keyword args đổi vị trí hoặc có wrapper, cần thêm patterns/tests.

### 5.1. Scope của metavariable ở source khác sink

Theo tài liệu Semgrep, **các metavariables cùng tên xuất hiện ở pattern-sources và pattern-sinks không tự được unify**. Taint engine liên kết dữ liệu bằng dataflow, **không phải so tên $X trong hai patterns**. Tùy chọn **taint_unify_mvars** dùng khi thật sự có lý do cần ràng buộc cú pháp, nhưng thường nên tránh vì có thể bỏ sót flow đã đổi biến.

### 5.2. Tìm chính xác argument sink

Ví dụ:

~~~python
report(value, audit_metadata)
~~~

Nếu chỉ argument **value** nguy hiểm:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: report($VALUE, ...)
      - focus-metavariable: $VALUE
~~~

Đây là mô hình generic. Nếu áp vào API thực, cần kiểm overload/signature và xác định **argument nào thực sự là sensitive sink**, không chọn theo suy đoán.

### 5.3. Pattern-inside và context

Có thể giới hạn trong controller, annotation, import hoặc class, dùng **pattern-inside** kết hợp **pattern**. Nhưng pattern-inside quá rộng dễ biến mọi biến trong một class thành source; pattern-inside quá hẹp bỏ sót helper. Hãy kiểm cả positive và negative fixtures, nhất là khi dùng **focus-metavariable** với formal parameters.

## 6. Exact matching: tránh gắn taint quá rộng hoặc sanitize quá mức

Mặc định theo tài liệu hiện hành:

- **pattern-sources** có **exact: false** nếu không đặt.
- **pattern-sanitizers** có **exact: false** nếu không đặt.
- **pattern-sinks** có **exact: true** nếu không đặt.

Khác biệt này ảnh hưởng false positives/negatives.

### 6.1. Exact source

~~~yaml
pattern-sources:
  - pattern: user_input(...)
    exact: true
~~~

Với **exact: true**, chỉ expression khớp source được gắn taint, không tự gắn tất cả subexpressions bên trong source call. Nếu source được viết quá rộng, ví dụ **source(sink(x))**, mặc định non-exact có thể làm **x** bị coi là source dù x không tự mang dữ liệu chưa tin.

### 6.2. Exact sanitizer

~~~yaml
pattern-sanitizers:
  - pattern: escape_html_text(...)
    exact: true
~~~

Chỉ kết quả của lời gọi được xem là đã xử lý an toàn trong rule về **HTML text context**. Không nên coi mọi subexpression nằm trong lời gọi escape là an toàn; chúng vẫn là dữ liệu chưa tin nếu được dùng ở sink khác. Khi cần, đặt **exact** tường minh để tài liệu/rule không lệ thuộc mặc định thay đổi.

### 6.3. Sinks và khả năng bỏ sót expression con

Nếu sink khớp lời gọi **sink(...)**, mặc định exact sink không nhất thiết coi mọi subexpression bên trong là sink. Điều này hạn chế nhiễu, nhưng có tình huống tainted control flow nằm bên trong một biểu thức mà sink nên đánh giá. **exact: false** ở sink làm phạm vi rộng hơn; hãy dùng chỉ khi threat model thực sự yêu cầu.

**Quy tắc thực hành:** Bắt đầu với **exact: true** cho source/sanitizer được hiểu rõ; dùng **focus-metavariable** để chọn đúng sink argument; xây negative fixtures cho nested calls để bắt overmatching.

## 7. Lan truyền dữ liệu: assignments, operators và calls

Một taint rule không chỉ tìm source và sink trên cùng một dòng. Nó theo dõi **các bước lan truyền theo khả năng của engine và ngôn ngữ**.

~~~python
def process():
    raw = user_input()
    cleaned_looking = raw.strip()
    prefix = "report: "
    command = prefix + cleaned_looking
    subprocess.run(command, shell=True)
~~~

**strip()** bỏ khoảng trắng đầu/cuối nhưng không biến shell text thành dữ liệu an toàn. Vì vậy, trong threat model command injection, **cleaned_looking vẫn tainted**; phép nối và assignment tiếp tục mang taint đến sink.

### 7.1. Taint qua control flow

~~~python
def handle(mode):
    value = user_input()
    if mode == "normal":
        text = value
    else:
        text = "fixed"
    subprocess.run(text, shell=True)
~~~

Một path hợp lệ có thể đưa **value** tới sink khi mode == normal. Engine tĩnh có thể báo dù chưa chạy runtime path; cần kiểm điều kiện reachable và API thật. Với branch guard:

~~~python
def handle_safe(allowed):
    candidate = user_input()
    if candidate not in allowed:
        return
    # The outcome depends on what "allowed" contains and who controls it.
    subprocess.run(candidate, shell=True)
~~~

**Không tự gọi đây là safe**: một allowlist từ người dùng hoặc list có shell fragments không làm dữ liệu an toàn. Nếu mọi entry là literal command được ứng dụng sở hữu và không có user input trong structure, mới có cơ sở phân tích bảo vệ. Một rule không mô hình guard có thể gây false positive, còn rule mô hình quá rộng có thể gây false negative.

### 7.2. Opaque functions

Khi Semgrep CE không nhìn xuyên function call để xác minh thân hàm, nó có thể coi lời gọi **opaque** với output chịu ảnh hưởng bởi input. Điều này có ích để không bỏ sót:

~~~python
raw = user_input()
derived = custom_helper(raw)
subprocess.run(derived, shell=True)
~~~

Nhưng nếu **custom_helper** chắc chắn đưa về một giá trị safe qua mechanism được xác minh, rule có thể báo nhiễu. Tùy chọn **taint_assume_safe_functions: true** giảm những FP này nhưng có thể gây **false negatives nghiêm trọng** khi helpers thật vẫn truyền input. Không bật toàn rule chỉ để giảm cảnh báo trước khi thử negative/positive fixtures.

### 7.3. Dòng dữ liệu qua collections

~~~python
items = []
value = user_input()
items.append(value)
text = items.pop()
subprocess.run(text, shell=True)
~~~

Semgrep có thể cần kiến thức đặc thù **append/pop** để biết taint trong value lan sang collection rồi phần tử được lấy ra. Không nên mặc định engine cơ bản luôn mô hình mọi collection/framework API. Custom propagator được đưa vào khi implicit propagation không đủ, với điều kiện engine hỗ trợ.

### 7.4. Field sensitivity và aliasing

Một object có thể có các field với mức tin cậy khác nhau:

~~~python
obj.publicTitle = user_input()
obj.internalCode = "fixed"
~~~

Theo tài liệu, Semgrep có **field sensitivity cơ bản**: có thể theo dõi **obj.publicTitle** mà không coi tất cả fields luôn bị nhiễm. Tuy nhiên taint engine **theo biến, không mô hình đầy đủ object aliasing trong bộ nhớ**. Với object cloning, reflection, serialization hoặc callback framework, cần kiểm behavior trên fixture thực và nêu giới hạn.

## 8. Sanitizer: bảo vệ đúng **sink context**, không phải nhãn “input sạch” chung

Một sanitizer chỉ có ý nghĩa khi nó **thực sự loại khả năng ảnh hưởng cú pháp/đích ở sink tương ứng**. Chuyển một string sang lowercase, trim whitespace, escape cho JSON hoặc base64 encode không tự khử nguy cơ SQLi/SSRF/command injection.

### 8.1. Ví dụ HTML text

Giả sử **escape_html_text()** là hàm đã kiểm đúng cách encode khi dựng HTML text node, không phải chuỗi HTML tùy ý:

~~~yaml
rules:
  - id: demo-unsafe-html-text
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review untrusted value in HTML text output.
    pattern-sources:
      - pattern: user_input(...)
        exact: true
    pattern-sanitizers:
      - pattern: escape_html_text(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: html_text_output($HTML)
          - focus-metavariable: $HTML
~~~

~~~python
raw = user_input()

# ruleid: demo-unsafe-html-text
html_text_output(raw)

# ok: demo-unsafe-html-text
html_text_output(escape_html_text(raw))

# Not necessarily safe in JavaScript, URL, CSS, or attribute contexts.
javascript_output(escape_html_text(raw))
~~~

**Chú ý:** Hai functions **escape_html_text** và **html_text_output** là API giả phục vụ bài học. Rule cần được gắn vào framework/output API thật. Đừng đưa **escape_html_text** vào sanitizer cho JavaScript, CSS, URL hoặc HTML attribute context nếu chưa có chứng cứ tương thích.

### 8.2. SQL parameter binding không phải “escape input”

~~~java
// Vulnerable SQL construction:
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
statement.executeQuery(sql);

// SQL structure fixed; code is bound as data:
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM orders WHERE code = ?");
ps.setString(1, code);
ps.executeQuery();
~~~

Rule SQLi nên **tập trung vào SQL text nhận dữ liệu chưa tin** khi đi tới raw query execution, không đánh dấu mọi **setString(1, code)** là sink. Trong trường hợp này, **parameter binding ở JDBC API** là cơ chế tách data/syntax, không phải một hàm escape tạo string “sạch” để nối tiếp vào SQL.

Nếu rule gắn sanitizer là mọi lời gọi **validate(code)**, một developer có thể thêm validate không liên quan rồi làm cảnh báo biến mất dù raw SQL concat vẫn còn. Đó là **false negative do rule model**.

### 8.3. URL allowlist cho SSRF

Một **startsWith("https://safe.example")** không phải kiểm đích URL đầy đủ; những host/path lạ vẫn có thể vượt một phép so prefix ngây thơ. Đối với SSRF, các guards có thể cần **scheme, parsed hostname, exact port, DNS/address, redirects, connect-time policy và egress**. Chỉ khai báo sanitizer khi đã xác minh **contract** của helper và các đường bypass liên quan.

### 8.4. Giá trị có quyền truy cập và giá trị safe cho interpreter khác nhau

Một **invoiceId** có thể được ép kiểu số và parameterized trong SQL, nhưng vẫn là ID của tenant B. **Taint removal cho SQLi không có nghĩa BOLA/IDOR được xử lý**. Cần integration tests về **resource owner, role, tenant, state**.

## 9. Sanitizers có thể tạo false negatives như thế nào?

Xem rule sau:

~~~yaml
pattern-sanitizers:
  - pattern: validate(...)
~~~

Nó có thể vô hiệu hóa findings ở mọi value trả về từ **validate(...)**, dù validate chỉ kiểm độ dài:

~~~python
def validate(text):
    if len(text) > 100:
        raise ValueError("too long")
    return text

raw = user_input()
checked = validate(raw)
subprocess.run("echo " + checked, shell=True)
~~~

Chỉ giới hạn độ dài **không ngăn shell syntax injection**. Nếu tool coi validate là sanitizer, rule có thể bỏ sót nguy cơ ở subprocess.run.

### 9.1. Cần định nghĩa sanitizer bằng một “hợp đồng bảo vệ”

Trước khi thêm một pattern-sanitizer, ghi:

~~~text
sanitizerName: exactHtmlTextEncode
inputContext: untrusted string used as HTML text
outputContract: cannot introduce HTML markup in text node
notSafeFor:
  - JavaScript source
  - CSS value
  - URL navigation or HTTP destination
  - shell command string
  - SQL template
evidence:
  - library/version docs
  - positive and negative unit tests
  - code review
owner: security-engineering
~~~

Với SQLi, **PreparedStatement binds** thường tốt hơn việc tạo “sanitizeSqlString()”. Với command injection, **fixed command + argument vector + "--" khi phù hợp** tốt hơn escape tùy ý. Mỗi sink phải có giải pháp tương ứng.

### 9.2. Sanitizer theo side effect khác sanitizer theo return value

~~~python
raw = user_input()
verify_and_replace_in_place(raw)
subprocess.run(raw, shell=True)
~~~

Nếu helper thật sự **thay đổi raw bằng cách side effect** và đảm bảo output safe, Semgrep cần biết sau lời gọi biến đã được sanitized. Nhưng string Python thường bất biến, nên ví dụ trên không hợp lý nếu helper chỉ nhận một string; side-effect sanitizer nên gắn với **mutable object/l-value** và behavior có chứng cứ. Xem ví dụ cụ thể ở mục kế tiếp.

### 9.3. Không được đánh dấu một phép kiểm quyền là sanitizer chung

~~~java
authorizationService.checkRole(user, "VIEWER");
String sql = "SELECT ... WHERE id = '" + id + "'";
statement.executeQuery(sql);
~~~

**checkRole** có thể xác minh identity, nhưng không loại SQL syntax taint khỏi **id**. Hai kiểm soát giải những vấn đề khác nhau.

## 10. Source và sanitizer **by-side-effect**

Không phải mọi API trả dữ liệu từ return value. Có API sửa biến hoặc object đã truyền vào. Semgrep hỗ trợ cách mô hình bằng **by-side-effect: true** hoặc **only** cho sources/sanitizers khi target là **l-value** được focus.

### 10.1. Source gắn taint cho đối tượng qua side effect

Giả sử API lab **populate_from_request(box)** sửa **box** bằng dữ liệu HTTP:

~~~python
box = Box()
populate_from_request(box)
dangerous_sink(box.value)
~~~

Mẫu rule:

~~~yaml
pattern-sources:
  - patterns:
      - pattern: populate_from_request($BOX)
      - focus-metavariable: $BOX
    by-side-effect: true
~~~

**focus-metavariable: $BOX** là điểm mấu chốt để match **l-value** cụ thể. Theo tài liệu Semgrep, **by-side-effect: true** làm cả occurrence tại lời gọi và những lần dùng sau mang taint; **by-side-effect: only** có thể tránh gắn taint cho occurrence ngay tại lời gọi, chỉ theo trạng thái sau side effect. Cần test với method/data structure thật.

### 10.2. Sanitizer thay đổi object sau khi xác minh

Một ví dụ giả định: **validate_and_overwrite(box)** kiểm và ghi lại **box** bằng representation an toàn theo đúng sink:

~~~yaml
pattern-sanitizers:
  - patterns:
      - pattern: validate_and_overwrite($BOX)
      - focus-metavariable: $BOX
    by-side-effect: true
    exact: true
~~~

Chỉ dùng nếu helper **thực sự** thay đổi object đã truyền và đảm bảo những value về sau không ảnh hưởng sink context. Nếu helper chỉ kiểm rồi trả boolean, không nên coi tất cả field của box được sanitize.

### 10.3. Vì sao không dùng pattern-inside + ellipsis thay cho side effect?

Một workaround kiểu **pattern-inside: call($X); ...** rồi đánh dấu mọi occurrence sau đó là sanitized có thể:

- Vẫn gọi value safe dù nó bị ghi lại bằng data chưa tin về sau (**false negative**).
- Không nhận biết đầy đủ nhánh điều kiện và thứ tự (**false positive/negative**).
- Gắn nhãn mọi occurrence theo syntax thay vì state.

Vì vậy, khi cần side-effect semantics, ưu tiên API **by-side-effect** được engine hỗ trợ, kèm fixtures về re-taint/branching.

## 11. Custom propagators: khi collection hoặc library chuyển taint đặc biệt

Mặc định Semgrep theo dõi các phép assignments/operators và một số calls; nhưng phương thức thư viện có thể đẩy dữ liệu vào structure mà engine không hiểu.

~~~python
entries = set()
name = user_input()
entries.add(name)

candidate = entries.pop()
subprocess.run(candidate, shell=True)
~~~

Để nói rằng **entries.add(name)** truyền taint từ **name** sang **entries**, Semgrep có **pattern-propagators**:

~~~yaml
pattern-propagators:
  - pattern: $SET.add($ELEMENT)
    from: $ELEMENT
    to: $SET
~~~

- **from** và **to** là metavariables trong một pattern.
- Khi **$ELEMENT** tainted, rule truyền taint sang **$SET**.
- Với **by-side-effect** mặc định của propagator, l-value đích tiếp tục mang taint sau lời gọi.
- Điều này hữu ích cho collection, builder, buffering, callback registration và framework-specific APIs.

**Lưu ý phiên bản/edition:** Tài liệu Semgrep hiện hành ghi **custom taint propagators là tính năng Semgrep Pro** và propagators tùy chỉnh hoạt động **trong phạm vi hàm/method**. Không tự yêu cầu CE chạy được phần nâng cao này; kiểm license, engine và phiên bản thực tế. Các docs/blog phiên bản cũ có thể không phản ánh toàn bộ giới hạn hiện nay.

### 11.1. Chỉ lan truyền đến đúng destination

Nếu API **addIfValid($X)** chỉ thêm phần tử khi hợp một allowlist, việc gắn taint lên toàn collection có thể làm tăng FP. Phải kiểm behavior thật và phân loại:

- Luôn đưa input vào collection.
- Chỉ thêm input đã chuyển đổi an toàn.
- Chỉ thêm một token cố định đã allowlist.
- Có thể từ chối/throw exception trước khi thêm.

Một propagator quá tổng quát như **$OBJ.add($INPUT)** dễ gắn mọi add calls kể cả thư viện không liên quan. Giới hạn API qua import/type/context khi có thể.

### 11.2. Điều chỉnh by-side-effect ở propagator

Có thể dùng **by-side-effect: false** cho tình huống chỉ cần truyền taint trong phạm vi match, không làm thay đổi trạng thái l-value đích sau lời gọi. Đây là hành vi nâng cao; phải xác nhận bằng rule fixtures thay vì thêm theo suy đoán.

### 11.3. Custom propagator không thay interprocedural engine

Nếu dữ liệu qua **controller → service → repository** trong nhiều functions/files, một propagator cho **.add()** không giúp engine mặc định nhìn xuyên lời gọi giữa các functions. Cần lựa chọn engine và models tương ứng theo mục 12.

## 12. Giới hạn CE, Pro intrafile và Pro interfile

Đây là điểm ảnh hưởng trực tiếp tới lựa chọn cách viết rule và kỳ vọng coverage.

| Khả năng | Ý nghĩa | Lưu ý thực hành |
|---|---|---|
| **Semgrep CE taint** | Phân tích taint trong phạm vi một hàm/method | Không mặc định theo luồng xuyên hàm/xuyên file |
| **Semgrep Pro intrafile** | Phân tích interprocedural giữa functions trong cùng file | Có thể cần invocation/entitlements phù hợp |
| **Semgrep Pro interfile** | Theo dõi giữa nhiều files khi ngôn ngữ và rule hỗ trợ | Thường đòi memory/cấu hình cao hơn |
| **Custom propagators** | Lan truyền qua library API đặc thù | Theo docs hiện hành thuộc Pro |
| **Taint labels và advanced sensitivity** | Theo dõi nhiều loại nhãn, conditions, precision | Nhiều mục được docs đánh dấu experimental/Pro |

Các chế độ CLI được Semgrep mô tả gồm **--pro-intrafile** và **--pro**; với interfile rule thường còn cần **options: interfile: true** nếu feature/ngôn ngữ phù hợp. **Không tự kết luận bật flag là đủ**: quyền truy cập Pro, language support, runtime resources và ruleset đều quyết định. Kiểm docs theo phiên bản sử dụng trước khi đặt quality gate.

### 12.1. Ví dụ ba hàm

~~~python
def controller():
    raw = user_input()
    return normalize(raw)

def normalize(value):
    return value.strip()

def sink_call(text):
    subprocess.run(text, shell=True)
~~~

Trong code thực, nếu controller **chuyển kết quả tới sink_call**, Semgrep CE có thể không tái dựng full flow qua functions. Có thể:

- Dùng engine hỗ trợ interprocedural/interfile cho đường đó.
- Thiết kế rule bổ trợ đặc thù tại method boundary nếu có contract đủ rõ.
- Dùng CodeQL dataflow/query library phù hợp để đối chiếu.
- Viết integration test trên đường HTTP→sink ở sandbox, không suy từ 0 findings.

### 12.2. Interfile không đồng nghĩa “mọi path được hiểu”

Các hạn chế còn có thể gồm:

- Reflection/dynamic dispatch hoặc code sinh runtime.
- Framework dependency injection và annotations chưa được model.
- Native calls, SQL stored procedures, remote services.
- Queue/event flow giữa processes.
- Aliasing, collections, field/index sensitivity trong những trường hợp phức tạp.
- Language không hỗ trợ interfile ở phiên bản engine.
- Build/generated sources thiếu khỏi input scan.
- Resource/time limits làm scan incomplete.

**Một rule alert không biến mất nhờ tự động đổi từ CE sang Pro**, và 0 alerts của Pro không chứng minh an toàn. Đo **fixture recall/precision** cho framework cụ thể.

## 13. Taint labels và logic điều kiện phức tạp

Với một số rule, chỉ gắn nhãn “tainted hay không” là quá thô. Có thể cần phân biệt **dữ liệu chưa tin** với **dữ liệu đã đi qua một phép biến đổi tạo command string**.

Semgrep có **taint labels** cùng **label** và **requires**. Đây là tính năng nâng cao đang được docs đánh dấu experimental/Pro; kiểm khả năng trước khi dùng production.

### 13.1. Ví dụ minh họa nhiều bước

~~~yaml
rules:
  - id: demo-labeled-shell-flow
    mode: taint
    languages: [python]
    severity: WARNING
    message: Review untrusted input turned into a shell command.
    pattern-sources:
      - pattern: user_input(...)
        label: UNTRUSTED
        exact: true
      - pattern: make_shell_command(...)
        requires: UNTRUSTED
        label: SHELL_COMMAND
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
        requires: SHELL_COMMAND
~~~

Ý tưởng:

1. **user_input(...)** tạo nhãn **UNTRUSTED**.
2. **make_shell_command(...)** chỉ thêm nhãn **SHELL_COMMAND** khi data đầu vào đã mang **UNTRUSTED**.
3. Sink chỉ báo khi command argument mang **SHELL_COMMAND**.

**Đây là minh họa rule nâng cao, không được chạy/kiểm trong STEP 4**, và thực tế cần xem Semgrep phiên bản/engine có suy luận nhãn trên lời gọi như kỳ vọng không. Không dùng nó thay cho rule phổ thông phát hiện mọi shell injection khi input không đi qua **make_shell_command**.

### 13.2. Kết hợp nhiều labels

Tài liệu hỗ trợ biểu thức logic kiểu **requires: LABEL_A and not LABEL_B**, hoặc conditions trên metavariables riêng khi sink có nhiều arguments. Chỉ sử dụng khi có threat model và fixtures chứng minh tương quan. Một rule có requirements quá chặt sẽ tạo **false negatives**, còn một rule quá lỏng cho **noise**.

### 13.3. Metavariable unification khác taint labels

**taint_unify_mvars: true** buộc các metavariables ở source/sink có cùng tên khớp theo syntax, không thay thế **dataflow** và cũng không phải hệ thống labels. Với biến qua helper đổi tên, unification có thể loại mất path. Nên để mặc định trừ khi có test minh họa tại sao cần.

## 14. Khi nào dùng source, guard, sanitizer, propagator hay sink?

| Hiện tượng trong code | Khái niệm rule | Ví dụ |
|---|---|---|
| Hàm trả giá trị từ request | **source** | request.args.get("q") |
| Formal parameter từ @RequestParam trong controller | **source** theo signature/framework | Java Spring parameter |
| Một biến nhận giá trị tainted | **implicit propagation** | y = x |
| Taint được thêm vào set | **custom propagator** khi cần | s.add(x) |
| Giá trị được HTML-text encode đúng | **sanitizer** theo context | escape_html_text(x) |
| Giá trị được chuẩn hóa lower/trim | **propagation, không sanitizer chung** | x.strip() |
| Parse IP/host rồi check connect-time policy | **guard/sanitizer tùy contract** | verified outbound destination |
| Dùng raw SQL string từ input | **sink** | Statement.executeQuery(sql) |
| Bind dữ liệu bằng PreparedStatement | **data path an toàn cho SQL text** | ps.setString(1, x) |
| Kiểm user có quyền với object ID | **authorization oracle**, không SQL sanitizer | object owner guard |
| Logging bearer token thật | **sensitive-data sink** | log.info(token) |
| A/B unauthorized read | **DAST/integration scenario**, SAST bổ trợ | 403/404 + ownership evidence |

Chọn **sink chính xác** thường quan trọng hơn thêm nhiều sources tràn lan: một sink model sai có thể báo tất cả argument truyền vào hàm, hoặc bỏ sót argument raw SQL/URL thật.

## 15. Mô hình hóa nguồn Java/Spring: annotations, HttpServletRequest và JSON body

Trong Java/Spring, dữ liệu chưa tin có thể đến từ nhiều entry points:

~~~java
@GetMapping("/search")
public List<OrderDto> search(
        @RequestParam String q,
        @RequestHeader("X-Client-Name") String clientName,
        HttpServletRequest request) {

    String fromQuery = request.getParameter("filter");
    // ...
}
~~~

- **@RequestParam:** giá trị do HTTP query/form cung cấp.
- **@PathVariable:** biến từ URL path.
- **@RequestHeader:** header có thể bị client chi phối trừ khi gateway ký/xác thực và chỉ nhận giá trị trusted.
- **@CookieValue:** cookie do client gửi, không tự đáng tin vì có HttpOnly.
- **@RequestBody:** JSON/XML/form được deserialize; fields bên trong có thể mang untrusted data.
- **HttpServletRequest.getParameter/getHeader/getInputStream:** nguồn dữ liệu raw từ request.
- **Messaging @KafkaListener / @RabbitListener:** payload do upstream producer tạo, có thể được điều khiển gián tiếp bởi user.
- **DB-persisted text:** dữ liệu user nhập từ lần trước, không trở thành safe chỉ vì được đọc lại từ DB.

### 15.1. Rule cho Servlet parameter source và JDBC raw SQL sink

~~~yaml
rules:
  - id: java-servlet-input-raw-sql
    languages: [java]
    mode: taint
    severity: WARNING
    message: >
      Potential untrusted request data in raw JDBC SQL text.
      Confirm source-to-sink path and parameterize query values.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
      - pattern: $REQ.getHeader(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $STMT.executeQuery($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $STMT.executeUpdate($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $CONN.prepareStatement($SQL)
          - focus-metavariable: $SQL
~~~

**Quy tắc demo/candidate**, chưa validate trong STEP 4:

- **Statement.executeQuery(sql)** và **executeUpdate(sql)** dùng một raw SQL string; taint ở argument SQL cần xem.
- **Connection.prepareStatement(sql)** cũng nguy hiểm nếu **sql đã được nối input trước khi prepare**. Nếu template là constant và data được bind sau đó, argument SQL không tainted nên rule không nên báo.
- Các metavariables **$REQ/$STMT/$CONN** đang match tên receiver **theo cú pháp**, chưa chứng minh type thực là **HttpServletRequest/java.sql.Statement/Connection**. Có thể phát **false positive** ở library có cùng method name; cần type constraints/import patterns và tests.
- Rule không tự nhận diện **@RequestParam formal parameters** hoặc custom request wrappers nếu không thêm source patterns phù hợp.
- Taint qua functions/files tùy engine (CE/Pro) như mục 12; không khẳng định nhận mọi Controller→Service→Repository flow.

### 15.2. Fixture Java minh họa

~~~java
void handle(HttpServletRequest req, Statement stmt) throws SQLException {
    String code = req.getParameter("code");
    String sql =
        "SELECT id FROM orders WHERE code = '" + code + "'";

    // ruleid: java-servlet-input-raw-sql
    stmt.executeQuery(sql);
}

void handleSafely(HttpServletRequest req, Connection con)
        throws SQLException {
    String code = req.getParameter("code");

    // ok: java-servlet-input-raw-sql
    try (PreparedStatement ps = con.prepareStatement(
            "SELECT id FROM orders WHERE code = ?")) {
        ps.setString(1, code);
        ps.executeQuery();
    }
}
~~~

Thực tế muốn test **2 method cùng class** có imports và declarations hợp lệ; mã trên là fragment minh họa. Chú thích **ruleid/ok** phải đặt đúng chỗ theo test framework, và fixture cần tương thích parser Java/version.

### 15.3. Source từ formal parameter @RequestParam

Một rule chỉ match **request.getParameter** sẽ bỏ lỡ:

~~~java
@GetMapping("/search")
public void search(@RequestParam String code) {
    String sql = "SELECT ... '" + code + "'";
    // ...
}
~~~

Đối với entrypoint framework, cần gắn taint đúng **formal parameter** bằng **pattern-inside** hoặc pattern đủ nhận ra method signature, kèm **focus-metavariable** vào parameter binding. Ví dụ dưới đây minh họa ý tưởng, **chưa được kiểm parser**:

~~~yaml
pattern-sources:
  - patterns:
      - pattern-inside: |
          $RET $METHOD(..., @RequestParam $TYPE $INPUT, ...) {
            ...
          }
      - focus-metavariable: $INPUT
~~~

Với annotation forms **@RequestParam("q")**, Lombok, Kotlin annotations, generic signatures, multiline params hoặc methods overloaded, cần các variants và test. **Không thay focus-metavariable bằng pattern: $INPUT** nếu làm như vậy khiến mọi lần dùng biến bên trong method bị gắn nguồn trở lại, làm hỏng sanitizer semantics.

### 15.4. @RequestBody và nested fields

Với DTO:

~~~java
record SearchRequest(String code, List<String> statuses) {}

@PostMapping("/search")
public List<OrderDto> search(@RequestBody SearchRequest body) {
    return service.search(body.code(), body.statuses());
}
~~~

Có thể chọn source là **body** hoặc những field/ accessor cụ thể tùy rủi ro. Nếu rule gắn toàn body là tainted, có thể báo một số field an toàn vì cùng object; nếu chỉ gắn **body.code()**, có thể bỏ sót **statuses** hoặc biến thể DTO. Semgrep có field sensitivity cơ bản nhưng không bảo đảm mọi aliasing; cần tests phản ánh cách ứng dụng thật dựng/đọc DTO.

## 16. Mô hình SQL injection: nguy cơ nằm ở SQL **text**, không ở mọi data value

SQL parameterization giữ câu lệnh cố định và gửi dữ liệu qua binding API. Vì vậy, **sink rule** phải chấm đúng nơi SQL **text** được tạo/giải mã:

| Code | SQLi dataflow candidate? | Giải thích |
|---|---|---|
| Statement.executeQuery("SELECT ... " + input) | Có | Input vào cú pháp raw SQL |
| Connection.prepareStatement(rawSqlFromInput) | Có | SQL template đã bị điều khiển |
| Connection.prepareStatement("SELECT ... WHERE id = ?") | Không theo pattern này | Template fixed |
| PreparedStatement.setString(1, userInput) | Không | Dữ liệu được bind, không thành SQL syntax |
| JdbcTemplate.queryForList(staticSql, String.class, userInput) | Không nếu overload bind đúng | Data value đi riêng |
| JdbcTemplate.queryForList(dynamicSqlContainingInput) | Có thể | Query string không static |
| EntityManager.createQuery(dynamicJpql) | Có thể | JPQL/HQL injection |
| NamedParameterJdbcTemplate with allowed fragments + params | Có thể an toàn | Fragments fixed, values bind |
| SQL fragment from untrusted sort column | Nguy hiểm | Identifier/keyword không bind như data |

### 16.1. Vì sao không gắn sanitizer: replace("'", "''")?

~~~java
String escaped = input.replace("'", "''");
String sql = "SELECT id FROM orders WHERE code = '" + escaped + "'";
statement.executeQuery(sql);
~~~

Manual escaping phụ thuộc **dialect, encoding, context và SQL mode**; không dùng như giải pháp chính hoặc sanitizer mặc định. Thay bằng PreparedStatement và bind. Một Semgrep rule với **pattern-sanitizers: - pattern: $INPUT.replace(...)** có thể gây FN khi developer thêm replace nhưng query vẫn có đường SQLi khác.

### 16.2. SQL syntax khác business authorization

Một query:

~~~java
PreparedStatement ps = con.prepareStatement(
    "SELECT amount FROM invoices WHERE id = ?");
ps.setLong(1, requestedId);
~~~

có thể miễn SQLi nhưng vẫn bị **IDOR/BOLA** nếu user A có thể đọc invoice của B. Đó là vấn đề khác: phải kiểm **owner/tenant permissions** và kết quả runtime. Không xây rule SQLi như thể parameterization bảo đảm mọi data access.

### 16.3. SQL dynamic identifiers

Nếu controller cho **sortField** nhập tên cột rồi nối vào ORDER BY, bind placeholders không thay identifier. Dùng **enum/allowlist mapping** tới literals cố định, và review những queries sử dụng dynamic SQL. Một sanitizer “isValidIdentifier(input)” chỉ đáng được model khi trả về hoặc guard thật sự **restrict** vào tập columns được phép; regex chữ/số không đủ bảo đảm role/column policy.

## 17. Mô hình SSRF: URL source tới network sink

SSRF không phải mọi HTTP client call. Rủi ro xuất hiện khi nguồn chưa tin cậy có thể ảnh hưởng **đích mà server kết nối tới**, vượt chính sách đích cho phép.

~~~java
// Candidate unsafe flow for review.
String url = req.getParameter("url");
String response = restTemplate.getForObject(url, String.class);
~~~

### 17.1. Rule phác thảo riêng cho RestTemplate

~~~yaml
rules:
  - id: java-http-request-url-to-resttemplate
    languages: [java]
    severity: WARNING
    mode: taint
    message: >
      Review user-controlled URL reaching an outbound HTTP request.
      Validate destination and enforce egress restrictions.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CLIENT.getForObject($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $CLIENT.postForEntity($URL, ...)
          - focus-metavariable: $URL
~~~

**Chỉ là rule review-only**, vì không type-restrict **$CLIENT** thành RestTemplate và có thể báo các APIs cùng method name. Thêm type/import patterns hoặc Semgrep type-aware constraints và test cụ thể để giảm FP.

### 17.2. SSRF sanitizer không chỉ là URI parser

~~~java
URI target = URI.create(req.getParameter("url"));
httpClient.send(target);
~~~

**URI.create** chỉ parse; không xác minh host an toàn. Một bảo vệ đúng có thể cần:

- Schemes được phép (**https** nếu product yêu cầu).
- Hostname/IP chính xác nằm trong policy, không chỉ string prefix.
- Port whitelist; không nhầm host có hậu tố.
- DNS resolution và connect-time address policy, tránh DNS rebinding.
- Redirect policy, không follow ra ngoài allowlist.
- Internal egress restrictions; chặn metadata/private networks.
- Auth headers không được forward tới unknown host.

Do đó **URI.create** không phải sanitizer SSRF. Một helper **validateDestination** cũng chỉ được coi sanitizer nếu semantics được review/verified, kể cả redirect/DNS/connect-time behavior.

### 17.3. Runtime proof khác SAST alert

Nếu request bị egress proxy từ chối, dataflow source→HTTP client vẫn có thể tồn tại trong code. Ghi **mitigated by verified network control**, không tự gọi **FALSE_POSITIVE** hoặc **FIXED**. ZAP/DAST trong sandbox có thể kiểm bằng **internal HTTP sink giả**; không tự gửi callback tới cloud metadata, localhost sản xuất hoặc domain người khác.

## 18. Mô hình XSS: output sink có nhiều ngữ cảnh

Đối với frontend JavaScript hoặc Node.js:

~~~javascript
const userValue = req.query.note;
const html = "<p>" + userValue + "</p>";
response.send(html);
~~~

Một XSS rule phải hiểu **rendering context**. HTML text, HTML attribute, JavaScript string, CSS và URL navigation có yêu cầu encoding khác nhau.

### 18.1. DOM XSS sink đơn giản

~~~javascript
const userValue = new URLSearchParams(location.search).get("note");

// Candidate unsafe:
element.innerHTML = userValue;

// Safer text rendering:
element.textContent = userValue;
~~~

Một rule phác thảo:

~~~yaml
rules:
  - id: js-url-query-to-innerhtml
    languages: [javascript]
    severity: WARNING
    mode: taint
    message: Untrusted URL query value reaches an HTML parsing sink.
    pattern-sources:
      - pattern: new URLSearchParams(location.search).get(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $ELEMENT.innerHTML = $HTML
          - focus-metavariable: $HTML
~~~

**Phạm vi mẫu:** chỉ source đúng hình thức URLSearchParams và sink innerHTML assignment. Nếu code dùng **document.location, window.location, jQuery.html, insertAdjacentHTML, framework raw HTML binding**, cần thêm variants. Trái lại, **textContent** render như text, không phải HTML parser sink cho loại này.

### 18.2. Tránh sanitizer toàn cục cho HTML

**escapeHtmlText(raw)** phù hợp HTML text nhưng không tự an toàn trong script block, href javascript:, CSS URL hay iframe src. Một sanitizer dùng ở mọi XSS sink làm FN. Khi tạo rules cho từng context, nên dùng **source/sink/sanitizer sets khác nhau**, có positive/negative fixtures.

### 18.3. SAST không tự hiểu hết browser runtime

CSP, Trusted Types, framework templating autoescape và browser parsing có thể giảm hoặc thay đổi tác động, nhưng cần kiểm **runtime context**. ZAP và browser tests trong môi trường cô lập giúp xác minh marker vô hại có bị diễn giải thành HTML/JS hay không. Không cần dùng payload thực thi gây tác động để chứng minh rule hoạt động; static fixtures có thể đủ để test taint model.

## 19. Command injection: shell string khác command argument vector

Một trong những lỗi mô hình sink phổ biến nhất là coi mọi **subprocess.run(...)** như nhau.

~~~python
# Review: string interpreted by shell.
command = "grep -- " + user_input()
subprocess.run(command, shell=True)

# Prefer fixed executable and argument list.
needle = user_input()
subprocess.run(["grep", "--", needle, "fixture.txt"], check=True)
~~~

### 19.1. Sink cần điều kiện shell=True

Một rule quá rộng:

~~~yaml
pattern-sinks:
  - pattern: subprocess.run(...)
~~~

sẽ báo cả argument-list safe calls. Một rule tốt hơn:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: subprocess.run($CMD, shell=True)
      - focus-metavariable: $CMD
~~~

**Tuy nhiên**, có những nguy cơ khác ngoài shell injection:

- Executable path được chọn bởi user.
- Command option injection khi thiếu **--** ở tool có hỗ trợ.
- Environment variables, PATH search hijacking.
- Wrapper function tự bật shell=True bên trong.
- os.system, Popen, shell-specific methods.

Những trường hợp này cần rules riêng với sink/contract đúng; không “sửa” bằng việc chặn tất cả lời gọi subprocess.

### 19.2. Validation dữ liệu không thay cấu trúc command

Một regex **[A-Za-z0-9_-]+** có thể chặn shell metacharacters trong một field, nhưng có thể thay đổi theo yêu cầu nghiệp vụ và không xử lý mọi sink/wrapper. Đối với case dùng argument vector với command cố định, việc tách dữ liệu khỏi shell parser là kiểm soát chủ đạo. Nếu input có thể chọn executable, phải map vào **allowlist commands** và kiểm quyền.

### 19.3. Không thử payload phá dữ liệu trong CI

Dùng **static rule fixtures** có dữ liệu giả và unit tests để xác minh rule. Với DAST, chỉ dùng commands/mock executors trong lab, không thử thực thi shell trên host CI có secrets hoặc production.

## 20. Unsafe deserialization: cùng một source, sink khác

Trong Python, **pickle.loads(...)** trên bytes chưa tin có thể thực thi hành vi không mong muốn vì tính chất của pickle; rule có thể tìm giá trị từ cookie/upload/queue đến deserialization sink.

~~~python
import base64
import pickle

cookie = read_test_cookie()
raw = base64.b64decode(cookie)
result = pickle.loads(raw)  # Candidate unsafe sink.
~~~

**base64.b64decode** không làm dữ liệu an toàn. Nó chỉ decode biểu diễn.

~~~yaml
rules:
  - id: py-untrusted-to-pickle
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review untrusted serialized bytes passed to pickle.loads.
    pattern-sources:
      - pattern: read_test_cookie(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: pickle.loads($SERIALIZED)
          - focus-metavariable: $SERIALIZED
~~~

Rule dùng **read_test_cookie** giả định, không tự cover Flask/Django requests. **Không tạo hoặc thực thi pickle payload độc hại** để test rule; fixture static với bytes vô hại và review source→sink đủ để kiểm detection logic.

### 20.1. Không gắn mọi deserializer chung một mức rủi ro

**json.loads** xử lý JSON data, khác **pickle.loads** về đối tượng và khả năng thực thi. Java deserialization cũng phụ thuộc ObjectInputStream, gadget classes, trust model và guards. Nên viết rules riêng cho API/sink có rủi ro cụ thể; đừng đánh dấu mọi parser JSON là RCE.

### 20.2. Correct remediation

Tránh unsafe binary object deserializer cho dữ liệu người dùng. Thay bằng định dạng dữ liệu có schema/validation (ví dụ JSON với type checks) khi phù hợp, xác minh integrity/authentication khi cần, giới hạn kích thước và quyền. Chỉ mã hóa/base64 hoặc đổi tên content type không sửa root cause.

## 21. Taint để theo dõi dữ liệu nhạy cảm ra log/response

Không phải mọi taint có nghĩa “attacker-controlled”. Một mô hình khác là **confidential data**:

~~~python
token = load_secret_from_test_vault()
logger.info("session token: %s", token)
~~~

Ở đây source là **secret-bearing value**, sink là **log, response, telemetry hoặc external analytics**. Taint label có nghĩa dữ liệu **cần bảo mật**, không nhất thiết bị user điều khiển.

~~~yaml
rules:
  - id: py-secret-to-logger
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review secret-bearing value included in an application log.
    pattern-sources:
      - pattern: load_secret_from_test_vault(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $LOGGER.info($FORMAT, $VALUE)
          - focus-metavariable: $VALUE
~~~

**Giới hạn rõ:** rule chỉ match logger.info với hai arguments và value ở thứ hai. Nếu code dùng interpolation, %-format với nhiều args, logger.debug/exception, hoặc helper trung gian, có thể bị bỏ sót. Không nên cho FP ở mọi log nội bộ vì không phải mọi value là secret; cần phân loại source/retention/sink.

### 21.1. Confidentiality khác trustworthiness

Đừng dùng cùng nhãn **UNTRUSTED** cho secret do hệ thống tạo và header do user điều khiển rồi áp một sanitizer chung. Hai security policies khác nhau:

- Untrusted → SQL/shell/HTML: lo **integrity / code interpretation**.
- Secret/PII → logs/public response: lo **confidentiality / data exfiltration**.

Taint labels có thể giúp phân biệt, nhưng rule design và data classification còn quan trọng hơn kỹ thuật YAML.

## 22. Mô hình nguồn và sink theo công nghệ: bảng quyết định

| Framework/Language | Sources cần xác minh | Dangerous sinks | Safe patterns để làm negative tests |
|---|---|---|---|
| Java Servlet | getParameter, getHeader, getReader | raw JDBC SQL, exec, HTTP client URL | PreparedStatement bind, fixed args |
| Spring MVC | @RequestParam/@PathVariable/@RequestBody | JdbcTemplate raw SQL, RestTemplate, template raw output | Named params + allowed routes/URI |
| Spring WebFlux | reactive request body/params | WebClient.uri, raw SQL | URI builder with verified destination |
| Node/Express | req.query/body/params/headers | child_process.exec, raw SQL, res.send HTML | Parameterized DB library, escape by context |
| Browser JS | location/search/hash, postMessage | innerHTML, document.write, dynamic script | textContent/DOM APIs, Trusted Types policy |
| Python Flask | request.args/form/json/cookies | subprocess(shell=True), pickle, raw SQL | Arg list, safe serializer, SQL bind |
| Python Django | request.GET/POST, file upload | raw queries, template unsafe rendering | ORM parameterization/autoescape |
| Go net/http | r.URL.Query, r.Body, headers | os/exec with unsafe shell wrapper, SQL string concat | database/sql placeholders, args |
| Java/Kotlin workers | queue payload, DB fields, CSV | HTTP client URL, dynamic query | Egress allowlists, safe templates |
| gRPC | protobuf request fields/metadata | network, filesystem, SQL | Role policies, bind, bounded types |

**API names trong bảng là gợi ý tạo source/sink inventory**, không phải rule có sẵn cho mọi version. Cần kiểm imports, type resolution, aliases, wrappers và framework-specific data binding.

## 23. Kiểm thử quy tắc bằng positive và negative fixtures

Viết một taint rule giống như viết một đoạn mã kiểm tra bảo mật: nó cần **tests có đáp án mong đợi**, lịch sử phiên bản và người chịu trách nhiệm. Không thể đánh giá đúng/sai của rule chỉ bằng cách chạy trên repository thật và thấy vài alerts, vì repository đó không cho ta biết đầy đủ những lỗi **đáng lẽ phải phát hiện** và những trường hợp **đáng lẽ không được báo**.

### 23.1. Cấu trúc bộ rule test

Ví dụ một thư mục dành cho quy tắc Python, được mô tả để người học tự tạo trong phòng lab sau bài:

~~~text
security-rules/
  python/
    demo-shell-taint.yaml
    demo-shell-taint.py
  java/
    demo-jdbc-taint.yaml
    demo-jdbc-taint.java
~~~

File **demo-shell-taint.yaml**:

~~~yaml
rules:
  - id: demo-shell-taint
    languages: [python]
    severity: WARNING
    mode: taint
    message: Untrusted value reaches a shell command string.
    pattern-sources:
      - pattern: get_user_text(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
~~~

File **demo-shell-taint.py**, chứa **positive control** và **negative control**:

~~~python
import subprocess

def get_user_text():
    return "fixture"

def positive_direct():
    raw = get_user_text()
    cmd = "echo " + raw
    # ruleid: demo-shell-taint
    subprocess.run(cmd, shell=True)

def positive_transformation():
    raw = get_user_text()
    cmd = "echo " + raw.strip()
    # ruleid: demo-shell-taint
    subprocess.run(cmd, shell=True)

def negative_argument_vector():
    raw = get_user_text()
    # ok: demo-shell-taint
    subprocess.run(["echo", raw], check=True)

def negative_constant():
    # ok: demo-shell-taint
    subprocess.run("echo fixture", shell=True)
~~~

Các annotations **ruleid** và **ok** là convention của Semgrep rule testing: một vị trí phải được phát hiện hoặc không được phát hiện. Đặt comment ngay trước dòng kỳ vọng và dùng đúng rule ID. Với fixture trong ngôn ngữ yêu cầu class/import, hãy viết source hợp cú pháp để parser thực sự xử lý.

### 23.2. Kiểm cấu hình và chạy test

~~~bash
# Validate the rule YAML/semantics against the installed CLI version.
semgrep --validate --config security-rules/python/demo-shell-taint.yaml

# Evaluate ruleid/ok comments using Semgrep rule testing.
semgrep --test security-rules/python/

# Inspect findings for a sandbox code target.
semgrep scan \
  --config security-rules/python/demo-shell-taint.yaml \
  ./sample-app
~~~

**Các lệnh là hướng dẫn, không được chạy trong bước biên soạn bài này**. Một lỗi validate chứng minh **rule chưa sẵn sàng để dùng**, không có nghĩa ứng dụng an toàn. Một test suite pass chứng minh rule khớp các fixtures đã khai báo, **không** chứng minh nó nhận diện tất cả variant ngoài đời.

### 23.3. Ba điều kiện cần có ở một fixture tốt

1. **Source rõ ràng:** hàm get_user_text trả dữ liệu được coi chưa tin theo mô hình.
2. **Sink đúng ngữ cảnh:** Python subprocess với shell=True diễn giải command string, khác argument list.
3. **Yếu tố thay đổi tối thiểu:** positive và negative giữ phần lớn code giống nhau, chỉ thay ranh giới thực sự ảnh hưởng an toàn.

Nếu hai fixtures khác quá nhiều biến, khi rule sai sẽ khó biết sai vì source, propagation, sanitizer hay sink.

### 23.4. Các biến thể cần thêm khi productionize

- Source qua request params, body JSON, header, cookie hoặc message queue.
- Hai assignments, concatenation, conditional branch, collection/field.
- Alias của module/function và wrappers nội bộ.
- Source và sink ở cùng hàm, khác hàm, khác file.
- Sink bằng positional và keyword argument.
- Một sanitizer đúng context và một sanitizer sai context.
- Sanitize rồi sau đó **re-taint** bằng dữ liệu mới.
- Code trong test fixture cố ý vulnerable so với code production thật.
- Parser fail, ignored file, quá thời gian, rule không chạy.
- Bản cập nhật framework/library đổi method signatures.

### 23.5. Rule tests không phải application tests

Semgrep **test** kiểm cấu trúc và khả năng match của quy tắc, còn unit/integration tests của ứng dụng kiểm chức năng và quyền truy cập. Ví dụ sửa SQLi bằng PreparedStatement phải có:

~~~text
SAST rule test:
  old raw-SQL flow -> finding
  prepared/bound SQL -> no SQLi finding under this rule

Application integration test:
  valid code containing apostrophe -> correct exact-match result
  user-A cannot read tenant-B resource
  dynamic filters and pagination preserve behavior
~~~

SAST không tự xác minh tenant isolation khi rule chỉ kiểm SQLi, và DAST không tự xác minh source-to-sink graph khi chỉ nhìn HTTP.

## 24. Ma trận 30 phép kiểm taint rule có tính phản chứng

Các ca dưới đây là **những ý tưởng fixture**; không phải một quy tắc duy nhất phải phát hiện toàn bộ loại lỗ hổng. Với từng ca phải gắn vào **threat model, source/sink và test mode** thích hợp.

| ID | Điều kiện thử nghiệm trong lab | Kết quả mong đợi |
|---|---|---|
| T01 | HTTP parameter đi vào raw SQL concat | SQLi finding nếu source và sink được model |
| T02 | Cùng parameter đi vào PreparedStatement.setString | Không báo SQL text taint |
| T03 | Giá trị hợp lệ chứa dấu nháy nhưng được bind | Negative control SQLi |
| T04 | @RequestParam truyền trực tiếp vào Statement.executeQuery | Finding nếu formal source được model |
| T05 | getParameter qua biến trung gian vào JDBC raw sink | Finding |
| T06 | Data vào raw HQL/JPQL string | Finding với ORM-specific rule |
| T07 | Stored procedure chỉ an toàn ở lời gọi ngoài, dynamic SQL bên trong | Ghi coverage gap nếu body chưa quét |
| T08 | Optional SQL filter có một nhánh dùng concat | Finding ở nhánh nguy hiểm |
| T09 | Sort field từ request nối ORDER BY | Finding hoặc review structural input |
| T10 | Sort key được map sang literal allowlist cố định | Negative control sau review |
| T11 | Form field đi vào shell command với shell=True | Command injection candidate |
| T12 | Cùng field là phần tử của argument vector không dùng shell | Negative cho rule shell-string |
| T13 | Field qua strip/lower rồi đi vào shell | Vẫn mang taint |
| T14 | Field đi qua wrapper ở file khác | Test giới hạn CE/Pro và models |
| T15 | Collection add/pop chuyển taint tới sink | Test custom propagator khi có |
| T16 | Mutable object được gắn taint qua side effect | Test by-side-effect |
| T17 | Giá trị đã sanitize sau đó được gán input mới | Taint phải xuất hiện lại khi hợp path |
| T18 | Sanitizer đúng context rồi tới sink tương ứng | Negative control |
| T19 | HTML text sanitizer đi tới JavaScript context | Không tự loại rủi ro JS |
| T20 | URL query value tới innerHTML | DOM XSS candidate |
| T21 | URL query value tới textContent | Negative cho HTML-parser sink |
| T22 | URL từ request tới RestTemplate URL argument | SSRF candidate |
| T23 | URL chỉ được parse bằng URI.create trước HTTP client | Vẫn chưa xác thực destination |
| T24 | URL chọn hoàn toàn từ server-owned allowlist | Negative với policy đã kiểm |
| T25 | Redirect đổi sang đích ngoài allowlist | Không công nhận sanitizer SSRF ngây thơ |
| T26 | DB persisted user text được đưa vào raw SQL ở worker | Second-order taint source |
| T27 | Cookie base64decode rồi vào pickle.loads | Deserialization candidate |
| T28 | Secret-bearing source vào logger.info | Confidentiality rule finding |
| T29 | Hằng số bình thường vào logger.info | Negative cho secret data source |
| T30 | File bị loại, language parse fail hoặc rule không chạy | INCOMPLETE, không tính 0 vulnerability |

**Cách dùng:** Với từng rule, đánh dấu các trường hợp **EXPECTED_POSITIVE, EXPECTED_NEGATIVE, NOT_APPLICABLE, NOT_TESTED**, và ghi rõ engine đang dùng. Không biến **NOT_TESTED** thành pass hoặc chấm Semgrep CE kém vì chưa bật một tính năng chỉ có trong Pro.

### 24.1. Một cặp test chỉ thay yếu tố bảo mật quyết định

~~~python
raw = get_user_text()

# Expected finding: value interpreted by a shell.
subprocess.run("echo " + raw, shell=True)

# Expected negative: value stays a data argument.
subprocess.run(["echo", raw], check=True)
~~~

Nếu rule báo cả hai, kiểm **sink pattern**; nếu không báo cả hai, kiểm **source pattern, taint propagation, file được scan và parser**. Không cần chạy shell command thật để đánh giá static rule.

### 24.2. Kiểm parser và engine trước khi quy trách nhiệm cho rule

Một test không có finding có thể do: file không được scan, Semgrep không hiểu ngôn ngữ/phiên bản syntax, code fragment không parse, source nằm ngoài hàm được phân tích, thiếu Pro engine hoặc rule config bị tắt. Báo **SCAN_INCOMPLETE/COVERAGE_GAP** đúng nguyên nhân trước khi kết luận rule có false negative thực.

## 25. Đọc finding và taint trace theo thứ tự

Một finding sau Semgrep scan có thể cung cấp:

~~~text
ruleId: java-servlet-input-raw-sql
source: request.getParameter("code")
path:
  - controller local variable
  - string concatenation
  - sql variable
sink: statement.executeQuery(sql)
file: OrderRepository.java
line: [test-line-number]
severity: WARNING
engine: [record CE/Pro mode]
sourceCommit: [record SHA]
ruleVersion: [record version]
~~~

**Đây là bản tóm tắt cấu trúc bằng chứng, không phải JSON/SARIF schema thực của Semgrep.** Đường taint là kết quả của mô hình tĩnh, không phải bản ghi exploit runtime. Khi nhiều sources cùng chạm một sink, engine/report có thể chỉ hiện một trace; triage phải xem toàn method/call sites.

### 25.1. Mười câu hỏi khi review một finding

1. Scanner có chạy đúng **commit, rule, parser, engine và file** không?
2. Source được đánh dấu có thật sự user-controlled hoặc secret-bearing không?
3. Những phép truyền giá trị trên path có xảy ra trong code được build không?
4. Sink có phải **dangerous argument** theo API semantics không?
5. Dữ liệu đã được bind/encoded/allowlisted bởi guard đúng context chưa?
6. Có **nguồn khác** cùng chạm sink hay không?
7. Có nhánh unreachable, feature flag, authorization guard hoặc dependency bất hoạt không?
8. Nếu lỗi đúng, impact là dữ liệu/hành động nào, role/tenant nào?
9. Cần CodeQL hay integration/DAST evidence gì để xác nhận?
10. Bản sửa và regression test nào đủ để đóng finding?

### 25.2. Severity và confidence không đồng nhất

**Severity** mô tả độ nghiêm trọng tiềm năng theo bối cảnh; **confidence** thể hiện mức tin cậy rằng finding là lỗi. Một finding high-confidence nhưng chỉ nằm trong test module không deploy có impact khác một flow trên public API thực sự tới dữ liệu nhạy cảm.

### 25.3. Không sửa theo vị trí báo lỗi một cách máy móc

Nếu sink ở **OrderRepository.executeQuery**, fix có thể nằm tại query builder bằng parameter binding, không phải chặn mọi dấu nháy từ controller. Nếu sink ở DOM innerHTML, fix phù hợp có thể là dùng textContent hoặc encode theo rendering context. **Sanitizer chung cho mọi chỗ sử dụng** thường là một bản vá yếu.

### 25.4. Trace và bằng chứng runtime bổ sung nhau

~~~mermaid
flowchart LR
    A["Semgrep taint trace"] --> B["Code review"]
    B --> C{"Is source-to-sink valid?"}
    C -- "Không" --> D["Scoped FP with evidence"]
    C -- "Có / chưa rõ" --> E["Safe integration/DAST verification"]
    E --> F{"Observed violation under authorized test?"}
    F -- "Có" --> G["Confirmed finding + fix"]
    F -- "Không/chưa đủ" --> H["Inconclusive or mitigated; document gap"]
~~~

**Không cần exploit phá hoại** để xác nhận một đường SQL injection rõ ở code. Nếu runtime testing không an toàn hoặc thiếu quyền, ghi hạn chế và xử lý bằng code evidence/patch/tests được phê duyệt.

## 26. Nhận diện và giảm false positive có trách nhiệm

| Nguyên nhân | Dấu hiệu | Hướng đánh giá |
|---|---|---|
| Source quá tổng quát | Mọi getParameter ở class không phải HTTP | Type/import/context filtering |
| Sink quá rộng | Mọi subprocess.run kể cả argument list | Focus đúng command khi shell=True |
| Sanitizer thiếu | Encoder đúng output context bị báo | Model sanitizer **exact** có test |
| Thiếu type awareness | API helper khác cũng có executeQuery | Constrain receiver/import |
| Branch guard không model | Chỉ fixed allowlist literals đến sink | Review code path và guard |
| Opaque helper | Rule giả định output phụ thuộc input | Đọc helper, nâng engine nếu cần |
| Collection overtaint | Một field nhiễm làm mọi field bị coi nguy hiểm | Kiểm field sensitivity/propagator |
| Code test-only | Fixture cố tình có sink nguy hiểm | Mark test scope, không bỏ cả production rule |
| Dead/disabled feature | Không được build/deploy | Ghi source/build applicability |
| Static SQL fragments | Chỉ ghép literals do ứng dụng sở hữu | Negative fixture cho structural choices |

### 26.1. Ví dụ dynamic ORDER BY thật sự allowlisted

~~~java
String column = switch (requestSort) {
    case "date" -> "created_at";
    case "amount" -> "amount";
    default -> throw new IllegalArgumentException("unsupported");
};
String sql = "SELECT id FROM orders ORDER BY " + column;
~~~

Nếu các giá trị **column** chỉ là literal do code sở hữu, input của caller không trở thành SQL syntax tùy ý. Rule có thể báo vì không mô hình được switch. Cách làm là **xác nhận mapping đầy đủ**, rồi cải thiện rule hoặc suppress **đúng finding cụ thể**, không disable toàn rule SQLi.

### 26.2. Autoescaping không tương đương mọi XSS context

Một template engine autoescape cho HTML text có thể bảo vệ đúng context nhưng không cho JavaScript source/href/CSS. Nếu rule không hiểu framework, thêm test fixture và model **đúng encoder/context**, không khai báo mọi **render(...)** là safe.

### 26.3. False positive phải có vòng đời

Record tối thiểu: finding fingerprint, rule ID/version, source commit, evidence về guard/sanitizer, reviewer, owner và thời hạn review lại. Tránh suppress theo cả đường dẫn/module nếu chỉ một instance đã được giải thích.

## 27. False negatives: những đường đi bị bỏ sót

| Nguyên nhân | Ví dụ | Cách khắc phục |
|---|---|---|
| Thiếu source | @RequestBody DTO, Kafka payload chưa định nghĩa | Thêm source patterns |
| Thiếu sink | Wrapper gọi native JDBC trong helper | Model sink/wrapper |
| Sanitizer quá rộng | validate() chỉ kiểm độ dài nhưng cắt taint | Thu hẹp sanitizer |
| CE chưa theo luồng xuyên hàm | Controller→Service→Repository | Pro/CodeQL hoặc targeted test |
| Reflection/dynamic dispatch | Method được chọn runtime | Manual review + focused rules |
| Side effect/collection | list.add rồi pop | Custom propagator khi được hỗ trợ |
| Aliasing/field sensitivity | Hai references cùng object | Fixture kiểm field/index behavior |
| Parser không hỗ trợ | Generated/dynamic syntax bị skip | Fix scan scope/parser |
| Exclusion quá rộng | src/main vô tình bị ignore | Review config và paths |
| Second-order data | DB user text đọc lại ở worker | Persisted data source model |
| Remote service/queue | Taint qua network boundary | Service-specific models và integration |
| Requires/labels quá chặt | Rule chỉ báo khi cả hai labels tồn tại | Positive tests cho label combinations |
| Tool timeout | Rule chưa chạy hết repository | INCOMPLETE + resource budget |

### 27.1. Ví dụ thiếu nguồn từ CSV import

~~~python
def nightly_import(csv_record):
    value = csv_record["command"]
    subprocess.run(value, shell=True)
~~~

Rule chỉ định source **Flask request.args.get** sẽ không báo, dù **csv_record** có thể chứa input người dùng từ import. Cần làm rõ boundary producer/import, bổ sung source hoặc rule riêng, tránh tự gắn mọi dictionary access là untrusted và gây noise.

### 27.2. Checklist khi scanner trả 0 findings

~~~text
Source SHA / scanned build correct?
Language parser and dependencies supported?
Files inventoried, ignore rules reviewed?
Rule enabled and config valid?
Source/sink patterns covered framework variants?
Engine mode correct (CE, Pro intrafile, Pro interfile)?
Source-to-sink paths within supported analysis scope?
Expected positive fixture still detected?
Exit code, timeouts and extraction/parse errors recorded?
Report generated and parsed successfully?
~~~

Nếu một trong các điều kiện trọng yếu thất bại, **0 finding không được ghi thành PASS**. Một regression trong taint rule có thể khiến tất cả findings “biến mất” mà không có fix nào trong ứng dụng.

## 28. Tối ưu rule: phạm vi, chính xác và hiệu năng

Một taint rule quá rộng có thể mất nhiều thời gian, báo nhiều findings trùng hoặc làm reviewer không còn tin kết quả. Nhưng nếu tối ưu bằng cách loại bỏ nguồn/sink hoặc bật sanitizer quá rộng, ta sẽ tạo false negatives. Hãy cân bằng theo **khả năng phát hiện có kiểm chứng**, không chỉ số dòng output.

### 28.1. Bắt đầu bằng một cặp source–sink cụ thể

Thay vì một rule kết hợp mọi input HTTP với mọi logging, SQL, shell, file và network sink, hãy tạo từng rule theo CWE/threat model:

~~~text
java-servlet-to-raw-sql
java-http-input-to-outbound-url
javascript-location-to-html-parser
python-user-input-to-shell-true
python-cookie-to-pickle
secret-value-to-public-log
~~~

Mỗi rule có fixtures riêng, owner riêng và remediation riêng. Có thể dùng chung test infrastructure nhưng không áp một sanitizer cho mọi context.

### 28.2. Hạn chế source bằng API/type/framework

~~~yaml
# Pattern quá rộng, cần xem lại.
pattern-sources:
  - pattern: $X.get(...)
~~~

Nó có thể match nhiều APIs không liên quan đến input chưa tin, đặc biệt là collections và caches. Một source **request.args.get(...)** cụ thể thường chính xác hơn; nếu có nhiều framework phải định nghĩa nhiều sources hoặc rules để kiểm.

### 28.3. Hạn chế sink đúng argument

Một API có nhiều arguments với semantics khác nhau; chỉ một số argument làm tăng nguy cơ:

~~~python
subprocess.run(command, shell=True, timeout=3)
~~~

Argument **command** là sink cho shell-string taint trong ví dụ này; **timeout** không phải. Tương tự, một HTTP client có **URL**, **headers**, **body** khác vai trò; URL chưa kiểm là sink SSRF, trong khi body có thể liên quan data leakage hoặc injection ở server nhận request, cần rule riêng.

### 28.4. Không mở rộng sanitizer vì noise

Một số nhóm thấy nhiều findings qua **sanitize()** rồi thêm:

~~~yaml
pattern-sanitizers:
  - pattern: $ANY.sanitize(...)
~~~

**Không nên làm** nếu không chứng minh cụ thể sanitizer an toàn cho sink. Một tên hàm là tín hiệu yếu; có thể nó chỉ trim, normalize hoặc validate business length. Bất kỳ thay đổi sanitizer nào phải có **positive fixture sẽ bị bắt nếu sanitizer sai**.

### 28.5. Kiểm công cụ và giới hạn resource

- Ghi Semgrep CLI/engine version, commit và quy tắc đang dùng.
- Review số files đã scan, file bị exclude, parser errors và timeout.
- Theo dõi thời gian/CPU/memory khi bật Pro/interfile hoặc thêm nguồn rộng.
- Dùng run profile nhanh cho PR và profile sâu hơn ở lịch riêng nếu policy cho phép.
- Không dùng baseline “scan 0 issues” trong khi rule test/scan bị skip.
- Không tắt parser error reporting hoặc chuyển mọi errors thành success.
- Kiểm tác động khi language upgrade/framework đổi annotation/wrapper.

### 28.6. Precision/recall trên fixtures

Một bộ fixtures có ground truth:

~~~text
TruePositive: unsafe code path detected
FalsePositive: safe negative fixture detected as unsafe
FalseNegative: unsafe fixture missed
TrueNegative: safe fixture not reported

Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Nếu có 10 unsafe fixtures, rule bắt 8 và bỏ 2, recall **trong bộ test đó** là 80%. Không kết luận rule bắt được 80% mọi command injection trên Internet. Với Semgrep CE chỉ intraprocedural, fixtures xuyên hàm nên ghi **OUT_OF_ENGINE_SCOPE** hoặc dùng phép đo riêng sau khi bật Pro, không âm thầm trộn samples khác profile.

## 29. Tích hợp Semgrep taint rules vào CI/CD

Một pipeline DevSecOps nên chia hai luồng:

1. **Validation của rule**: security-rules repository/PR kiểm YAML, syntax, expected positives và negatives.
2. **Scanning ứng dụng**: chạy ruleset đã được review trên đúng source commit, ghi finding/evidence và decision theo chính sách.

~~~mermaid
flowchart TD
    R["Ruleset change PR"] --> V["semgrep --validate"]
    V --> T["semgrep --test on positive/negative fixtures"]
    T --> Q{"Rule tests pass?"}
    Q -- "No" --> F["Fix rule or test expectations"]
    Q -- "Yes" --> P["Security review + version rule pack"]
    P --> A["Application PR scan"]
    A --> H{"Scanner health and source scope OK?"}
    H -- "No" --> I["INCOMPLETE, do not report 0 vulnerabilities"]
    H -- "Yes" --> G["Finding triage + policy gate"]
    G --> X["Remediation and regression tests"]
    X --> A
~~~

### 29.1. Mẫu pipeline kiểm quy tắc

Ví dụ workflow YAML về logic cần có (một fragment GitHub Actions, không tự hoàn chỉnh khi chưa chọn runner/version phù hợp):

~~~yaml
name: Verify custom Semgrep taint rules

on:
  pull_request:
    paths:
      - "security-rules/**"
      - ".github/workflows/semgrep-rules.yml"

permissions:
  contents: read

jobs:
  verify-rules:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      # Install a trusted, version-pinned Semgrep CLI by approved method.
      # This template deliberately does not invent a specific installer.
      - name: Validate all custom rules
        run: semgrep --validate --config security-rules/

      - name: Verify expected detections
        run: semgrep --test security-rules/
~~~

**Quan trọng:** Bản này giả định Semgrep CLI đã được cài trên runner hoặc một bước setup đáng tin. Để áp dụng thực tế, cần cài bằng pinned version/digest và kiểm command behavior với phiên bản dùng. Không đặt production secrets trong runner chạy code từ PR chưa được tin cậy, không chạy privileged workflow với scripts lấy từ fork.

### 29.2. Ví dụ scan ứng dụng

~~~bash
# Run on the authorized repository checkout.
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-taint-report.json \
  ./src
~~~

Khi dùng **--error**, Semgrep có thể đặt nonzero exit status nếu có findings theo cấu hình; còn trong chế độ khác findings vẫn được xuất nhưng exit status có thể không fail. **Không suy từ exit 0 rằng không có findings**; parse report, scanner health và policy đúng profile. Tùy Semgrep version, chế độ scan/ci và output behaviors khác; đọc tài liệu CLI dùng trong tổ chức.

### 29.3. Phân biệt policy gate và công cụ trả mã thoát

| Trạng thái | Căn cứ | Hành động |
|---|---|---|
| **PASS** | Scan đầy đủ, rule test/health đạt, không có blocking finding chưa xử lý | Cho tiếp tục theo policy |
| **FAIL** | Confirmed hoặc blocking finding đúng rule/branch policy | Chặn merge/release |
| **REVIEW** | Alert mới cần người xác minh, chưa đủ verdict | Assign owner và triage |
| **INCOMPLETE** | Parser/config/timeout/extraction/report lỗi | Không gọi PASS |
| **COVERAGE_GAP** | Không quét worker/module hoặc xuyên file chưa hỗ trợ | Bổ sung engine/rule/tests |
| **FALSE_POSITIVE_REVIEWED** | Có bằng chứng sai rule trên instance cụ thể | Suppress có scope/version |
| **RISK_ACCEPTED** | Rủi ro thật được chấp nhận bởi người có thẩm quyền | Ghi thời hạn, residual risk |

**Không tự biến tất cả findings thành hard fail** khi rule còn chưa có negative fixtures, vì dễ làm team vô hiệu hóa cả scanner. Có thể thử **report-only** rồi nâng thành gate sau khi precision ổn định; quy trình exceptions phải được review.

### 29.4. Bảo vệ ruleset trước chỉnh sửa ác ý

Nếu người gửi PR có thể sửa ruleset, họ có thể làm biến mất finding bằng cách xóa source, thêm sanitizer toàn cục hoặc đổi file exclude. Do đó:

- Tách **trusted rule pack** khỏi code không tin cậy nếu cần.
- Yêu cầu CODEOWNERS/AppSec review cho changes tới rules, suppression và CI.
- Pin rule version/digest được triển khai.
- Chạy rule tests độc lập với application scan.
- Không cho contributor sửa workflow rồi skip job mà vẫn báo PASS.
- Ghi exceptions và scanner-health trong artifact do CI trusted sinh.
- Với third-party rules, review nguồn và phiên bản, không lấy arbitrary untrusted config.

### 29.5. SARIF/JSON và bảo vệ artifact

Semgrep có khả năng xuất các dạng máy đọc được tùy CLI/edition. Một report có thể chứa source snippets, code path, file names và metadata nhạy cảm; cần quyền truy cập, retention và redaction phù hợp. Nếu dùng SARIF trong code scanning, chuẩn hóa **ruleId, location, message, fingerprint và commit** để deduplicate; không gộp các findings khác sink chỉ vì cùng CWE.

### 29.6. Findings khác scanners có thể trùng root cause

CodeQL và Semgrep đều có thể báo raw SQL sink cùng dòng; thống nhất bằng **canonical finding instance** sau review, nhưng giữ riêng provenance của từng công cụ và evidence. Nếu một tool im lặng sau fix, phải kiểm rule vẫn chạy đúng commit trước khi kết luận remediation thành công.

## 30. Kết hợp CodeQL và ZAP để xác minh taint finding

Semgrep, CodeQL và ZAP bổ sung nhau:

| Câu hỏi | Semgrep taint | CodeQL | ZAP / integration test |
|---|---|---|---|
| Input từ HTTP có tới SQL text không? | Theo source/sink patterns và engine | Theo dataflow query/library | Quan sát hành vi trong môi trường test |
| Helper nhiều lớp có còn taint? | CE/Pro tùy mode, models | Interprocedural analysis tùy query | Không tự biết code path |
| Có warning sai do sanitizer thật? | Cần rule tests/review | Cần path/guard review | Có thể hỗ trợ runtime behavior |
| API báo lỗi SQL khi dùng giá trị có dấu nháy? | Phát hiện raw SQL concat candidate | Path SQLi candidate | Quan sát response và safe fixture |
| Cookie/SameSite/CSP và runtime headers? | Source/config patterns tùy rule | Source/config queries tùy model | Quan sát HTTP response thật |
| User A có đọc dữ liệu tenant B? | Missing guard rule có thể gợi ý | Có thể hỗ trợ code review | A/B assertions và ownership fixture |
| SSRF bị network deny? | Code path còn tồn tại | Có thể thấy URL flow | Internal egress test sink với quyền |
| Scan thất bại? | Kiểm CLI/parser/files | Kiểm extraction/query run | Kiểm auth/coverage/exit/report |

### 30.1. Ví dụ SQLi: ba bằng chứng có phạm vi khác nhau

~~~text
Semgrep:
  request.getParameter -> raw SQL concatenation -> Statement.executeQuery

CodeQL:
  source-to-sink path agrees or highlights different wrapper

Integration test:
  PreparedStatement fix returns exact legitimate input value
  and tenant A cannot read tenant B's row

DAST ZAP (approved staging only):
  HTTP input yields correct behavior, no SQL error disclosure
  with clear scanner auth/scope coverage
~~~

Nếu ZAP Baseline không phát SQLi, điều đó không bác bỏ Semgrep finding: Baseline chủ yếu spider/passive, không mặc định chạy active injection checks. Chỉ active scan khi có approval, test data và giới hạn side effects.

### 30.2. SSRF: safe test sink và egress controls

Một Semgrep rule có thể thấy user-controlled URL vào RestTemplate. Để xác minh chính sách mà không gửi request ra ngoài scope:

1. Dùng isolated staging với HTTP sink giả.
2. Tạo route cho phép và route bị chặn theo policy.
3. Đặt DNS/egress deny cho production/internal metadata.
4. Kiểm xem client có follow redirect ra host cấm hay không qua test sink.
5. Xác nhận request logs và không lộ credentials.
6. Nếu scanner chưa chạy đúng path, ghi **INCONCLUSIVE/COVERAGE_GAP**.

### 30.3. Authorization không phải biến thể của SQL sanitizer

Một query parameterized có thể vẫn đọc record của tenant B khi caller A chọn ID đó. Semgrep SQLi có thể PASS nhưng BOLA integration test FAIL. **Không dùng một taint rule để kết luận mọi vấn đề authorization đã được khắc phục**.

## 31. Tình huống xuyên suốt: cải thiện rule cho Java/Spring raw SQL

### 31.1. Bối cảnh

Một service giả **orders-api** có:

~~~text
Controller:
  @RequestParam code
  @RequestHeader X-Report-Key
  @RequestBody SearchRequest

Service:
  normalize code
  build dynamic filters

Repository:
  Statement.executeQuery(sql)
  PreparedStatement.setString(index, value)
  JdbcTemplate.queryForList(sql, args)

Worker:
  read saved user text from DB
  generate export query
~~~

### 31.2. Version 1: rule quá hẹp

~~~yaml
pattern-sources:
  - pattern: $REQ.getParameter(...)
    exact: true

pattern-sinks:
  - patterns:
      - pattern: $STMT.executeQuery($SQL)
      - focus-metavariable: $SQL
~~~

**Điểm có thể bỏ sót:**

- @RequestParam không qua getParameter.
- @RequestBody DTO fields.
- SQL text truyền vào prepareStatement sau khi nối.
- JdbcTemplate nhận query string động.
- Value lưu trong DB rồi worker đọc lại.
- Controller và repository ở hai files khi engine chưa hỗ trợ interfile.

### 31.3. Version 2: cải thiện có kiểm soát

Đừng thêm một pattern **$ANY** vào mọi method; chọn cải thiện theo test coverage:

1. Bổ sung source **formal params được annotate** và DTO fields trên đúng framework.
2. Bổ sung các **SQL text sink arguments** thực tế đang dùng.
3. Tạo negative controls cho PreparedStatement bind.
4. Thêm fixture code qua helper/service để quyết định engine CE/Pro hoặc CodeQL.
5. Kiểm dynamic identifier allowlist vs raw sort.
6. Ghi second-order persisted field source khi thuộc threat model.
7. Giới hạn receiver types để giảm false positive.
8. Thêm rule tests cho every newly-supported path.
9. Chạy thử trên repository nhỏ, review findings rồi mở rộng.
10. Version rule, ghi breaking behavior/suppression migration.

### 31.4. Ví dụ fix ứng dụng

~~~java
// Before:
String sql =
    "SELECT id FROM orders WHERE tenant_id = '" +
    tenantId + "' AND code = '" + code + "'";
statement.executeQuery(sql);

// After:
String sql =
    "SELECT id FROM orders WHERE tenant_id = ? AND code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, verifiedTenantId);
    ps.setString(2, code);
    ps.executeQuery();
}
~~~

**Điểm cần lưu ý:** tenantId phải đến từ authorized context, không tin request tenantId chưa xác minh; PreparedStatement giải nguy cơ injection vào SQL text nhưng không thay business authorization. Cần test **code chứa dấu nháy hợp lệ**, tenant A/B và negative permission cases.

### 31.5. Xác minh không còn tìm thấy finding là chưa đủ

Một retest đầy đủ:

~~~text
Check exact source SHA/build artifact.
Check Semgrep ruleset still enabled and parsed.
Check known positive rule fixture still triggers.
Check unsafe SQL builder removed on all relevant paths.
Check all values are bound and structural identifiers allowlisted.
Run unit/integration tests on matching DB dialect.
Run authorized HTTP tests on isolated staging if useful.
Check tenant A/B ownership and no unauthorized side effects.
Record decision, reviewer and any remaining coverage gaps.
~~~

**Một finding biến mất vì file bị ignore, rule bị disable hoặc scan timeout không phải remediation verified.**

## 32. Bài tập tình huống kèm hướng giải

### Bài A — Rule search mode báo mọi executeQuery

**Tình huống:** Quy tắc tìm mọi **executeQuery(...)** và báo SQL injection, kể cả PreparedStatement với SQL template tĩnh.

**Hướng giải:** Tách **raw SQL text source-to-sink** khỏi những lời gọi PreparedStatement đã bind. Dùng **mode: taint**, source và sink argument chính xác, negative fixture với bind API. Một **SQL execution API** không tự là SQL injection.

### Bài B — Gắn cả request object làm source

**Tình huống:** Developer cho mọi object **request** là tainted, sau đó mọi local field trong handler đều bị báo.

**Hướng giải:** Đặt source ở đúng method/parameter đại diện input chưa tin, dùng **exact** và **focus-metavariable** khi phù hợp. Kiểm field sensitivity và aliases; không gắn toàn scope source bằng pattern quá tổng quát.

### Bài C — Source từ annotation Spring chưa được model

**Tình huống:** Controller dùng **@RequestParam String code** thay vì **request.getParameter("code")**, rule chỉ bắt pattern thứ hai.

**Hướng giải:** Thêm source pattern cho formal param/annotation với fixtures Java parse được; chạy trên engine phù hợp. Không coi 0 finding là an toàn khi thiếu input source.

### Bài D — Sanitizer chỉ làm trim

**Tình huống:** Team dùng **pattern-sanitizers: - pattern: $X.trim()** và alerts shell injection biến mất.

**Hướng giải:** Trim không loại shell interpreter semantics. Bỏ sanitizer đó; chọn fixed command/argument vector hoặc allowlist theo threat model. Thêm negative fixture đúng và positive fixture “trim vẫn nguy hiểm”.

### Bài E — SQL binding bị hiểu là sanitizer string

**Tình huống:** Rule coi **setString(1, value)** là làm sạch biến **value** cho tất cả SQL sau này.

**Hướng giải:** Parameter binding bảo vệ **một lời gọi prepared statement** bằng cách tách data khỏi SQL syntax; nó không thay đổi string thành safe universal value. Nếu cùng value sau đó bị nối vào raw SQL khác, path đó vẫn cần finding.

### Bài F — HTML-text encoding được dùng tại JS sink

**Tình huống:** Một rule XSS có sanitizer **escapeHtmlText** cho cả JavaScript source.

**Hướng giải:** Sai context. Dùng separate sink models và sanitizer theo từng encoding context, kèm tests cho HTML text, JS, attribute, URL và CSS khi phù hợp.

### Bài G — Có setter nhưng không có return

**Tình huống:** **populate_from_request(box)** ghi dữ liệu vào box; rule chỉ tìm nguồn ở return value.

**Hướng giải:** Cân nhắc **by-side-effect** source trên đúng l-value bằng focus-metavariable và positive/negative fixtures; xác nhận API side effects và tính năng engine/version hỗ trợ.

### Bài H — Taint chảy qua set.add/pop

**Tình huống:** Semgrep tìm được raw input nhưng không nối được path qua collection.

**Hướng giải:** Kiểm implicit propagation và phiên bản; nếu cần, thêm **custom propagator** từ element sang collection, lưu ý tính năng Pro/giới hạn trong function. Không cho tool kết luận source không mang taint nữa.

### Bài I — Nhiều source mang cùng tên metavariable

**Tình huống:** Team bật **taint_unify_mvars** để “tăng chính xác” nhưng các flows qua renamed variable biến mất.

**Hướng giải:** Source-sink dataflow không cần tên metavariable giống nhau; tắt unification nếu không có requirement cú pháp rõ và regression fixtures. Một tên biến thay đổi không được làm taint path mất đi khi engine vẫn hỗ trợ.

### Bài J — Code qua helper ở file khác

**Tình huống:** CE quét Controller→Service→Repository rồi không báo dù có raw SQL concat.

**Hướng giải:** Kiểm mode CE intraprocedural và need for Pro interprocedural/interfile hoặc CodeQL; dùng fixtures phân biệt same-function/same-file/cross-file. Không gán 0 finding thành pass.

### Bài K — SSRF dùng URI.create

**Tình huống:** Team khai báo mọi **URI.create(...)** là sanitizer và rule không còn báo.

**Hướng giải:** Parse URL không xác minh target, redirect hoặc DNS/connect-time policy. Bỏ sanitizer quá rộng, thiết kế URL guard và egress deny thực sự; dùng internal test sink đã được cấp quyền.

### Bài L — Shell execution dùng argument list

**Tình huống:** Rule báo **subprocess.run(["grep", "--", text, "file"])** như một shell string injection.

**Hướng giải:** Xem **shell=True** và argument command string; với shell=False argument list, đây là negative cho **rule shell-string**. Vẫn kiểm option injection, executable/path riêng nếu threat model yêu cầu.

### Bài M — Rule Java bắt nhầm method executeQuery của object khác

**Tình huống:** Class domain có method executeQuery không phải JDBC và bị báo.

**Hướng giải:** Bổ sung type/import/context filters và tests có receiver khác. Không suppress cả đường dẫn; điều chỉnh đúng điểm match.

### Bài N — Finding trùng từ CodeQL và Semgrep

**Tình huống:** Hai tool báo cùng SQL statement trên một commit.

**Hướng giải:** Dedupe thành canonical finding sau code review, giữ provenance từ từng scanner và điều kiện scan. Không coi hai alerts là hai vulnerabilities mới.

### Bài O — False positive trên test fixture

**Tình huống:** Bản fixture cố tình unsafe để kiểm rule bị báo trong báo cáo production.

**Hướng giải:** Dùng scope/metadata/exclusions được duyệt, tách security rule test target khỏi production code, nhưng **không tự loại hết test directories** nếu test code có thể nằm trong build hoặc chứa secrets thật.

### Bài P — Incomplete vì tool không parse TypeScript mới

**Tình huống:** Semgrep CLI cũ không hiểu syntax mới, output chỉ có 0 findings.

**Hướng giải:** SCAN_INCOMPLETE. Cập nhật/pin compatible CLI và kiểm các file được parse; tiếp tục rule tests rồi mới xem 0 findings là kết quả hợp lệ trong scope.

### Bài Q — Một label quá chặt

**Tình huống:** Rule yêu cầu cả **UNTRUSTED** và **SHELL_COMMAND**, nhưng input đi thẳng tới shell without helper.

**Hướng giải:** Taint requires chỉ báo khi labels xuất hiện đúng logic, nên path trực tiếp có thể bị bỏ sót. Có thể dùng rule chung bổ trợ hoặc broaden conditions; tạo positive fixture cho direct path và transformed path.

### Bài R — Có report warning nhưng CI xanh

**Tình huống:** Pipeline luôn dùng **continue-on-error** với Semgrep và không đọc JSON report.

**Hướng giải:** Tách **scanner exit health** và **finding policy decision**, parse report và thực thi gate đúng; fail/incomplete khi tool không chạy. Tắt mọi cảnh báo bằng continue-on-error là sai mục tiêu DevSecOps.

### Bài S — Lỗi được xác nhận nhưng scanner “không thấy” sau fix

**Tình huống:** Một rule bị xóa khỏi config, rồi ứng dụng chưa sửa SQL nhưng report trở về 0.

**Hướng giải:** Không đóng finding. Kiểm ruleset version, source SHA, positive rule fixture và sink path; only close after code remediation, tests và verified deployment.

### Bài T — Có authorization guard nhưng raw SQL concat vẫn còn

**Tình huống:** checkRole() chạy trước raw SQL execution; developer muốn xem nó là sanitizer.

**Hướng giải:** Role guard giải quyền truy cập chứ không thay SQL data/syntax separation. Giữ finding SQLi nếu source→SQL text còn, đồng thời kiểm authorization riêng.

## 33. Câu hỏi tự đánh giá

**Câu 1.** Một quy tắc taint cần mô hình những gì?

**Đáp án:** Sources, sinks, data propagation và sanitizers/barriers đúng context; có thể thêm custom propagators, labels và options theo engine khi cần.

**Câu 2.** Tại sao một source tainted không có nghĩa malicious?

**Đáp án:** Taint biểu thị provenance/mức độ tin cậy trong mô hình, không phải bằng chứng người dùng đã gửi payload độc hại.

**Câu 3.** Khi nào nên chọn search mode thay vì taint mode?

**Đáp án:** Khi chỉ cần phát hiện API/config/structural pattern cụ thể mà không cần source-to-sink flow.

**Câu 4.** Field **focus-metavariable** ở sink giúp gì?

**Đáp án:** Giới hạn vị trí cần theo dõi/đánh dấu vào đúng argument hoặc subexpression, tránh coi mọi argument của lời gọi là dangerous.

**Câu 5.** Exact matching ở source/sanitizer để làm gì?

**Đáp án:** Giới hạn chính xác subexpression được gắn taint hoặc coi sanitized, tránh overmatching/unsound sanitization.

**Câu 6.** Có được coi trim/lowercase là SQLi/command injection sanitizer không?

**Đáp án:** Không. Chúng đổi biểu diễn, không bảo đảm ranh giới interpreter.

**Câu 7.** Tại sao PreparedStatement có thể vẫn bị SQLi?

**Đáp án:** Nếu SQL template đã bị nối raw input trước khi prepare; phải bind các data values và kiểm structural identifiers.

**Câu 8.** Parameter binding có loại BOLA không?

**Đáp án:** Không. Quyền tenant/object là chính sách độc lập với SQL injection.

**Câu 9.** Tại sao URI.create chưa đủ phòng SSRF?

**Đáp án:** Parser URL không xác minh exact host/port/IP, DNS rebinding, redirects, connect-time egress policy.

**Câu 10.** Vì sao HTML-text sanitizer không tự bảo vệ JavaScript sink?

**Đáp án:** Mỗi output context có parser/syntax riêng; sanitizer phải đúng sink context.

**Câu 11.** Tính năng nào cần khi collection.add đưa input sang collection object?

**Đáp án:** Có thể cần **pattern-propagators** mô tả from→to và side effects, tùy engine/version hỗ trợ.

**Câu 12.** CE và Pro khác gì ở phân tích xuyên hàm?

**Đáp án:** CE taint thường trong phạm vi function/method; các chế độ Pro có intrafile/interfile với giới hạn language, entitlement và cấu hình cụ thể.

**Câu 13.** Rule test annotation **ruleid** và **ok** có ý nghĩa gì?

**Đáp án:** Lần lượt chỉ vị trí mong đợi có finding và không có finding trong fixture.

**Câu 14.** Nếu 0 findings nhưng parse fail, gate nên ghi gì?

**Đáp án:** INCOMPLETE, không phải PASS.

**Câu 15.** Một source→sink path của Semgrep có tự chứng minh exploitability không?

**Đáp án:** Không. Cần review guard, build, reachability và evidence phù hợp; không nhất thiết phải dùng payload phá hoại.

**Câu 16.** Vì sao sanitizer pattern quá rộng nguy hiểm?

**Đáp án:** Nó xóa taint ở những flows chưa được bảo vệ, tạo false negatives.

**Câu 17.** Có nên suppress một SQLi rule vì một instance false positive không?

**Đáp án:** Không. Scope suppression đúng finding, có evidence/owner và kỳ review.

**Câu 18.** Trong CI, xác minh gì ngoài alert count?

**Đáp án:** Rule validation/tests, parser/scan health, files scanned, version, source SHA, report integrity, coverage và gate decision.

**Câu 19.** Semgrep và CodeQL bổ sung nhau ra sao?

**Đáp án:** Cả hai phân tích source, có rules/query models khác nhau; dùng kết quả đối chiếu và review, không cộng mọi alert thành lỗi khác nhau.

**Câu 20.** ZAP Baseline im lặng trước SQLi có bác bỏ taint finding không?

**Đáp án:** Không. Baseline chủ yếu spider/passive; chưa chạy active SQLi test. Cần code review và test được cấp quyền.

## 34. Checklist xây dựng, kiểm thử và triển khai Semgrep taint rule

### A. Threat model và nguồn dữ liệu

- [ ] Rule giải một loại weakness cụ thể và có CWE/security policy.
- [ ] Đã ghi source inputs theo framework và data provenance.
- [ ] Source không chỉ gồm HTTP mà xét queue/DB-persisted user data nếu liên quan.
- [ ] Đã phân biệt untrusted data với confidential secret data.
- [ ] Source pattern không quá rộng và có test receiver/type.
- [ ] Formal parameters/annotations và DTO accessors đã được kiểm.
- [ ] Input từ aliases/wrappers được xem xét.
- [ ] Rule không suy mọi static constant là tainted.
- [ ] Source exact/focus behavior được kiểm qua nested-call tests.

### B. Sinks và propagation

- [ ] Đã xác định dangerous sink **argument**, không chỉ method name.
- [ ] SQL sink nhận SQL text chứ không nhầm PreparedStatement data binding.
- [ ] Shell sink phân biệt shell=True với argument-vector APIs.
- [ ] SSRF sink nhìn đúng URL/destination argument.
- [ ] XSS sinks phân tách HTML text/attribute/JS/URL/CSS contexts.
- [ ] Deserialization sink phân biệt pickle/object execution với JSON data parser.
- [ ] Secret leakage sink có chính sách về log/response/third-party.
- [ ] Có tests cho assignments, concatenation, branches và opaque helper.
- [ ] Collection/field/side-effect flows được kiểm khi dùng.
- [ ] Custom propagators, labels và interfile features chỉ dùng nếu engine hỗ trợ.
- [ ] Aliasing, reflection và dynamic dispatch gaps được ghi lại.
- [ ] Không dùng taint_unify_mvars tùy tiện làm mất renamed data flows.

### C. Sanitizers và guard

- [ ] Mọi sanitizer có **contract cụ thể cho sink context**.
- [ ] Không coi trim/lower/URL parse/base64 là sanitizer an ninh chung.
- [ ] Không coi manual SQL escaping là thay thế parameter binding.
- [ ] Không coi checkRole là SQLi sanitizer.
- [ ] Sanitizer exact behavior có positive/negative tests.
- [ ] Có test re-taint sau sanitizer và conditional paths.
- [ ] Side-effect sanitizer thật sự sửa mutable target và được test.
- [ ] SSRF guard xét redirect, DNS/address và connect-time policy.
- [ ] Dynamic identifier allowlist chỉ chọn literals do ứng dụng kiểm soát.
- [ ] Guard không bị xóa khỏi model vì một cảnh báo noise.

### D. Rule testing và chất lượng phát hiện

- [ ] Rule YAML có stable ID, severity, message và metadata.
- [ ] semgrep --validate thành công theo pinned tool version.
- [ ] semgrep --test có ruleid/ok fixtures tối thiểu.
- [ ] Các positive controls đúng source→sink đều được báo.
- [ ] Các negative controls có safe binding/encoding không bị báo sai.
- [ ] Rules có tests cho framework wrappers và source variants.
- [ ] Có test SQLi, XSS, SSRF, command injection theo threat model.
- [ ] Chạy engine CE/Pro đúng tính năng và license.
- [ ] Language parser và supported syntax được kiểm.
- [ ] Scanner không bị timeout/ignore mất module.
- [ ] False positive/false negative được ghi thành regression fixtures.
- [ ] Traces được reviewer kiểm thay vì chỉ đọc severity.
- [ ] Một số liệu precision/recall chỉ được báo cho fixture set đã đánh giá.

### E. CI/CD và sửa lỗi

- [ ] Rule pack được bảo vệ bằng review/owner và version control.
- [ ] PR changes tới rules/suppressions/CI được review bởi security owner.
- [ ] Không chạy untrusted PR code trên runner mang production secrets.
- [ ] Source SHA, scanner version và rule version xuất hiện trong report.
- [ ] CI phân biệt PASS, FAIL, REVIEW, INCOMPLETE, COVERAGE_GAP.
- [ ] Findings không bị che bởi continue-on-error không có policy gate.
- [ ] Report JSON/SARIF có ACL, retention và redaction.
- [ ] Dedupe Semgrep/CodeQL alerts theo canonical instances với provenance.
- [ ] Bản vá sửa root cause theo sink semantics (SQL bind, text render, URL guard).
- [ ] Sau fix, positive rule fixtures vẫn bắt unsafe code.
- [ ] Đường code đã sửa không còn vulnerable source→sink flow.
- [ ] Integration tests chứng minh behavior và quyền tenant/object khi cần.
- [ ] ZAP/DAST chỉ chạy trên môi trường có quyền, đúng scope và dữ liệu giả.
- [ ] Không đóng finding chỉ vì scanner bị disable hoặc file bị exclude.
- [ ] Suppressions và risk exceptions có reviewer, lý do, thời hạn.
- [ ] Có lịch cập nhật engine, rulesets, framework models và fixtures.

## Tài liệu tham khảo

- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — cấu trúc sources, sinks, sanitizers, propagators, labels, exact và side effects.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax/) — YAML rules, matching operators, metavariables và metadata.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — annotations ruleid/ok, semgrep --test và hướng dẫn fixtures.
- [Semgrep — Writing custom rules](https://semgrep.dev/docs/writing-rules/overview/) — thiết kế rules và review.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference/) — các lệnh validate/scan/test và output options theo phiên bản.
- [Semgrep — Understanding Semgrep Pro versus Community Edition](https://semgrep.dev/docs/semgrep-code/semgrep-pro-vs-oss/) — ranh giới engine/tính năng, cần đối chiếu license hiện hành.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — dataflow, taint tracking và path queries.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — so sánh models JS/TS.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries, allowlists và escaping.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding theo context.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — destination validation và network controls.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — validation và ranh giới với sanitizer.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — spider, passive analysis và giới hạn.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — xác minh runtime theo scope.
- [MITRE CWE-89 — SQL Injection](https://cwe.mitre.org/data/definitions/89.html) — định nghĩa loại weakness.
- [MITRE CWE-78 — OS Command Injection](https://cwe.mitre.org/data/definitions/78.html) — định nghĩa command injection.
- [MITRE CWE-918 — SSRF](https://cwe.mitre.org/data/definitions/918.html) — định nghĩa SSRF.

**Ghi nhớ:** Một Semgrep **taint rule** tốt bắt đầu từ **threat model rõ**, nhận biết **nguồn dữ liệu** theo framework, theo dõi **lan truyền giá trị** và chỉ cảnh báo khi taint chạm **đúng đối số của sink nguy hiểm** mà chưa được bảo vệ tương ứng. **Sanitizer không phải hàm có tên “validate”**; nó phải được chứng minh đúng context. **CE/Pro và engine mode ảnh hưởng phạm vi source-to-sink**, không có finding không đồng nghĩa không có lỗi. Hãy dùng **positive/negative rule fixtures, scanner-health checks, code review và tests runtime được cấp quyền** để xử lý false positives/false negatives, xác minh remediation và vận hành Semgrep song hành CodeQL, ZAP trong CI/CD.
