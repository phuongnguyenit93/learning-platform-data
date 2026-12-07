# Thiết kế quy tắc taint từ nguồn dữ liệu đến điểm sử dụng nguy hiểm

Trong phân tích bảo mật tĩnh (SAST), một lời gọi tới API nhạy cảm chưa đủ để kết luận có lỗ hổng. **Câu hỏi quan trọng hơn là dữ liệu không đáng tin có thể đi từ đâu, đi qua những phép biến đổi nào và cuối cùng tới điểm nguy hiểm nào mà chưa được kiểm soát phù hợp.** Đó là mục tiêu của **taint analysis**, còn gọi là phân tích lan truyền dữ liệu không đáng tin.

Bài học thuộc chương **Quy tắc SAST** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt SAST với DAST, chọn kỹ thuật phù hợp để phát hiện rủi ro trong mã và ứng dụng đang chạy, đọc và xác minh cảnh báo, xử lý false positive, rồi đưa Semgrep, CodeQL và OWASP ZAP vào CI/CD. Riêng bài này tập trung cách **thiết kế, thử nghiệm và cải tiến một quy tắc taint**: từ mô hình rủi ro đến source, sink, propagation, sanitizer, regression tests và tiêu chí triển khai.

Sau bài học, bạn có thể:

- Nhận diện **source**, **sink**, **taint propagation**, **sanitizer/barrier** và điều kiện thực thi của luồng dữ liệu.
- Phân biệt quy tắc tìm mẫu cú pháp với quy tắc **theo vết dữ liệu (taint tracking)**.
- Xây dựng quy tắc Semgrep taint cho tình huống SQL query ghép chuỗi từ request, có test dương tính và âm tính.
- Giải thích cách mô hình hóa luồng source–sink bằng CodeQL, cùng ý nghĩa của **path query**.
- Phân loại false positive, false negative, coverage gap; tinh chỉnh quy tắc mà không bỏ qua nguy cơ thật.
- Thiết lập quy trình quản lý rule và quality gate phù hợp trong CI/CD.

## 1. Vì sao cần phân tích taint?

Xét một endpoint Python dùng Flask và DB-API:

~~~python
from flask import request

def search_users(cursor):
    name = request.args.get("name", "")
    sql = "SELECT id, name FROM users WHERE name = '" + name + "'"
    cursor.execute(sql)
    return cursor.fetchall()
~~~

Ở đây, **name** đến từ query parameter của HTTP request. Chương trình nối nó vào SQL rồi truyền toàn bộ chuỗi cho **cursor.execute**. Đây là cấu trúc cần xem xét vì dữ liệu bên ngoài có thể thay đổi cú pháp truy vấn nếu không dùng tham số hóa đúng cách.

Một phép quét chỉ tìm mẫu **cursor.execute(...)** sẽ báo cả trường hợp an toàn:

~~~python
from flask import request

def search_users_safe(cursor):
    name = request.args.get("name", "")
    cursor.execute(
        "SELECT id, name FROM users WHERE name = %s",
        (name,)
    )
    return cursor.fetchall()
~~~

Với **driver dùng placeholder %s** theo giao diện trên, tham số được truyền tách khỏi câu SQL. Cú pháp placeholder thay đổi giữa các driver; cần dùng đúng API của driver đang triển khai. Câu truy vấn đã cố định về cấu trúc, nên không thể coi việc có request input trong tuple tham số là bằng chứng SQL injection.

Điểm khác nhau của hai phiên bản:

| Câu hỏi | Ghép chuỗi vào SQL | Câu truy vấn tham số hóa |
|---|---|---|
| Có dữ liệu từ request? | Có | Có |
| Dữ liệu được dùng để tạo **cú pháp câu SQL**? | Có | Không, với placeholder và driver dùng đúng |
| Sink thực sự nhận gì? | Chuỗi SQL chứa input | Chuỗi SQL cố định + tham số dữ liệu riêng |
| Tín hiệu phù hợp cho rule này | Cần báo cảnh báo | Không nên báo chỉ vì tham số do người dùng nhập |
| Bằng chứng khi review | Source → biến SQL → execute | Kiểm tra driver, placeholder và cách bind parameter |

**Taint rule** có thể theo dõi dữ liệu từ **request.args.get(...)**, qua phép gán và ghép chuỗi, đến **đối số chứa câu truy vấn** trong **cursor.execute(...)**. Một quy tắc tốt phải biết **đối số nào** nguy hiểm ở sink để tránh báo nhầm trên tuple tham số đã được bind an toàn.

## 2. Năm thành phần của mô hình source–sink

### 2.1. Source: điểm dữ liệu được coi là không đáng tin

**Source** là vị trí sinh ra dữ liệu chưa được tin cậy hoặc có thể bị kiểm soát từ bên ngoài. Đó có thể là đầu vào HTTP, message broker, nội dung file, dữ liệu từ API của đối tác hoặc giá trị trong một bảng dữ liệu có nguồn gốc không tin cậy.

| Nguồn dữ liệu | Ví dụ thường gặp | Lưu ý |
|---|---|---|
| HTTP query/path | req.query.name, request.args.get("name") | Không nên giả định dữ liệu hợp lệ vì có trên URL |
| HTTP body/form | request.form, req.body, JSON | Cần xét parser, kiểu, schema, phân quyền |
| Header/cookie | User-Agent, Cookie, X-Forwarded-* | Một số header có thể bị client thay đổi |
| File upload | Tên file, metadata, nội dung | Có thể ảnh hưởng đường dẫn, parser, template |
| Message queue/WebSocket | Nội dung message | Không tự tin cậy chỉ vì đến từ dịch vụ nội bộ |
| Database hoặc cache | Trường được ghi từ người dùng trước đó | Có thể gây **second-order injection** |
| Giá trị hằng trong mã | Literal do lập trình viên viết | Thường không phải source cho rule input từ request |

**Source là một mô hình cho một loại rủi ro cụ thể.** Không phải mọi giá trị trong chương trình đều nên bị đánh dấu tainted; nếu đặt source quá rộng, số lượng cảnh báo sai sẽ tăng. Ngược lại, chỉ nhận mỗi HTTP query nhưng bỏ qua body, message queue hoặc wrapper tự viết có thể khiến rule bỏ sót đường nguy hiểm.

### 2.2. Propagation: dữ liệu lan truyền thế nào?

**Propagation** (lan truyền taint) là các bước biến đổi hoặc chuyển giao dữ liệu khiến ảnh hưởng của source còn tồn tại.

~~~python
from flask import request

def search_users(cursor):
    raw = request.args.get("name", "")      # Source
    normalized = raw.strip()                # Không loại bỏ nguy cơ SQL
    statement = "SELECT * FROM users WHERE name = '" + normalized + "'"
    cursor.execute(statement)               # Sink
~~~

Luồng dữ liệu:

~~~mermaid
flowchart LR
    S["Source: request.args.get"] --> A["raw"]
    A --> B["raw.strip()"]
    B --> C["normalized"]
    C --> D["Ghép thành statement"]
    D --> E["Sink: cursor.execute(statement)"]
~~~

Các phép như **strip**, chuyển chữ hoa/thường, nối chuỗi, định dạng hoặc copy object thường **không làm dữ liệu trở thành an toàn cho SQL**. Taint tracking cần theo chúng tới sink nếu ảnh hưởng của input còn tồn tại.

Một số lan truyền liên quan tới:

- Phép gán và toán tử nối/format chuỗi.
- Đối số và kết quả trả về của hàm.
- Trường object, phần tử collection, mutation qua alias.
- Hàm wrapper nội bộ, serializer và thư viện bên ngoài.
- Các bước chỉ có ý nghĩa trong một framework hoặc ngôn ngữ cụ thể.

Động cơ SAST có thể tự mô hình hóa nhiều bước thông dụng; bước qua thư viện hoặc cấu trúc dữ liệu đặc biệt đôi khi cần **custom propagator**, summary hoặc model phù hợp.

### 2.3. Sink: điểm sử dụng nguy hiểm cần kiểm soát

**Sink** là điểm đưa dữ liệu đến một hoạt động có thể gây rủi ro nếu đầu vào thiếu kiểm soát.

| Loại nguy cơ | Sink ví dụ | Hướng bảo vệ điển hình |
|---|---|---|
| SQL injection | Chuỗi truy vấn đưa vào API thực thi SQL | Câu truy vấn tham số hóa, bind dữ liệu đúng driver |
| OS command injection | Tạo shell command từ chuỗi input | API truyền argument tách biệt, tránh shell khi có thể |
| XSS | Ghi HTML không escape vào DOM hoặc response | Output encoding đúng ngữ cảnh, text sink, sanitization thích hợp |
| Path traversal | Đường dẫn file do input quyết định | Giới hạn thư mục gốc, kiểm canonical path, danh sách định danh hợp lệ |
| SSRF | Client HTTP gọi URL do người dùng quyết định | Allowlist đích, kiểm scheme/host/IP, redirect và egress |
| Unsafe deserialization | Deserialize dữ liệu không tin cậy bằng API nguy hiểm | Định dạng an toàn, hạn chế loại dữ liệu, bỏ cơ chế thực thi tùy ý |
| Open redirect | Chuyển hướng tới URL không được kiểm soát | Giới hạn đích, kiểm URL sau parse |

**Không phải mọi đối số của một lời gọi đều là sink như nhau.** Với DB-API, đối số đầu chứa cấu trúc câu truy vấn khác với tuple chứa giá trị bind. Với một API ghi HTML, chính nội dung HTML được render là vị trí cần bảo vệ, không phải một tham số về timeout hoặc encoding không liên quan.

### 2.4. Sanitizer/barrier: điều gì thật sự cắt luồng nguy hiểm?

**Sanitizer** trong quy tắc taint là phép xử lý mà người viết rule **có cơ sở xác nhận** khiến dữ liệu không còn nguy hiểm **đối với loại sink đang kiểm tra**.

Ví dụ:

- Tham số hóa đúng API giúp SQL không bị thay đổi cú pháp bởi dữ liệu được bind.
- **textContent** dùng để hiển thị văn bản trong DOM tránh trình duyệt diễn giải chuỗi thành HTML.
- Escape HTML đúng **ngữ cảnh HTML text** giúp xử lý đầu ra trong ngữ cảnh đó.
- Đối với tên cột/bảng SQL (không thể thay trực tiếp bằng parameter placeholder ở nhiều driver), có thể dùng **allowlist hẹp các định danh** rồi ánh xạ tới hằng số đã xác thực.

Không coi các xử lý sau là sanitizer chung:

- **trim/strip**, **lower/upper**, **Base64**, **URL encode**, **JSON stringify**.
- Kiểm **độ dài** hoặc **kiểu chuỗi** mà không kiểm chính sách an toàn của sink.
- Escape HTML nhưng dữ liệu tiếp tục được ghép vào câu SQL.
- Một hàm đặt tên **sanitizeInput** nhưng chưa biết triển khai hoặc ngữ cảnh.

Trong công cụ taint, một khai báo sanitizer quá rộng **có thể làm biến mất cảnh báo của lỗ hổng thật**. Phải có test chứng minh sanitizer hoạt động đúng trên đường đi và ngữ cảnh tương ứng.

### 2.5. Guard và điều kiện nhánh

**Guard** là điều kiện ảnh hưởng tới việc một nhánh có thể chạy hay không, ví dụ kiểm role, kiểm kiểu, kiểm một trường nằm trong allowlist rồi return sớm. Guard có thể làm một luồng khả thi hoặc bất khả thi, nhưng **không nhất thiết** biến dữ liệu thành an toàn.

~~~python
def example(cursor, raw_name):
    if len(raw_name) > 20:
        return
    sql = "SELECT * FROM users WHERE name = '" + raw_name + "'"
    cursor.execute(sql)
~~~

Giới hạn 20 ký tự không phải biện pháp SQL parameterization. Phân tích đường đi có thể xem điều kiện **len(raw_name) <= 20**, nhưng rule **không nên** loại bỏ cảnh báo chỉ vì có kiểm độ dài.

## 3. Phân biệt quy tắc mẫu cú pháp với quy tắc taint

### 3.1. Search-mode pattern: tìm cấu trúc mã

Ví dụ rule tìm bất kỳ chỗ gọi API truy vấn:

~~~yaml
rules:
  - id: python-db-execute-audit
    languages: [python]
    severity: INFO
    message: "Review how this SQL statement is constructed."
    pattern: $CURSOR.execute(...)
~~~

Đây là **rule để kiểm kê/review**, không tự xác định injection. Nó tìm lời gọi theo cú pháp bất kể dữ liệu đến từ đâu. Với codebase lớn, cách này có thể tạo nhiều finding không phải lỗ hổng.

### 3.2. Taint-mode rule: theo luồng từ source tới sink

Taint rule tìm kết nối dữ liệu giữa một nguồn và một vị trí sink được chỉ định. Nếu source không thể tới sink theo mô hình hiện tại, rule không nên báo chỉ vì cả hai đều xuất hiện trong cùng file.

~~~mermaid
flowchart LR
    I["Source: HTTP request"] --> J["Gán và biến đổi"]
    J --> K{"Sanitizer phù hợp?"}
    K -- "Có, được mô hình hóa đúng" --> S["Luồng rủi ro được chặn"]
    K -- "Không" --> N["Sink: SQL query/HTML/command"]
    N --> A["Finding cần được xác minh"]
~~~

Một taint rule cũng có thể tạo false positive vì gộp nhánh, alias hoặc call site; hoặc false negative nếu mô hình thiếu source, sink, bước propagation hay nhầm sanitizer. **Taint analysis là xấp xỉ hành vi, không phải phép chứng minh khai thác.**

## 4. Thiết kế một quy tắc Semgrep taint: từ mục tiêu đến YAML

Ví dụ xuyên suốt: **phát hiện khi dữ liệu từ HTTP request của Flask trở thành chuỗi câu SQL truyền cho cursor.execute**. Đây là rule giảng dạy phạm vi hẹp; trước khi dùng trong dự án thật cần kiểm tra framework, driver, wrapper và phiên bản Semgrep.

### 4.1. Xác định đặc tả rule trước khi viết

| Thành phần | Quyết định thiết kế |
|---|---|
| Nguy cơ | SQL injection do tự ghép câu truy vấn |
| Ngôn ngữ | Python |
| Source | request.args.get(...), request.args[...] |
| Sink | Đối số chứa **SQL statement** trong **$CURSOR.execute($SQL, ...)** |
| Propagation | Gán biến, nối chuỗi, format và một số lời gọi phổ biến được engine hỗ trợ |
| Sanitizer | Chưa khai báo; tránh giả định helper nào cũng an toàn |
| Ca cần báo | Input query vào SQL statement rồi gọi execute |
| Ca không nên báo | Câu truy vấn cố định, input chỉ nằm trong tuple bind parameter |
| Ngoại lệ/giới hạn | API wrapper khác, source từ body, các driver và ORM khác chưa nằm trong rule này |
| Bằng chứng | Line source, dòng tạo query, đối số sink và test chạy theo rule |

Bắt đầu **hẹp và kiểm chứng được** có ích hơn một rule nhận mọi dữ liệu và mọi API để rồi tạo hàng trăm cảnh báo không hành động được.

### 4.2. Quy tắc minh họa hoàn chỉnh

Giả sử quy tắc lưu với tên **tainted-sql-query.yml** (chỉ là ví dụ nội dung trong bài):

~~~yaml
rules:
  - id: python-flask-request-to-raw-sql
    languages:
      - python
    severity: WARNING
    message: >
      Untrusted Flask request input may reach a SQL statement.
      Use driver-supported parameter binding.
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
        exact: true
      - pattern: request.args[...]
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CURSOR.execute($SQL, ...)
          - focus-metavariable: $SQL
~~~

Đọc từng phần:

1. **id** là định danh ổn định để liên kết alert, test và chính sách CI.
2. **languages** xác định parser ngôn ngữ; ở đây là Python.
3. **severity** và **message** giúp người xử lý hiểu mục đích và hướng sửa.
4. **mode: taint** chuyển quy tắc sang phân tích luồng dữ liệu.
5. **pattern-sources** định nghĩa nơi dữ liệu bị coi là không đáng tin; **exact: true** tránh taint lan rộng do coi mọi biểu thức con bên trong pattern là source.
6. **pattern-sinks** chỉ dùng **$SQL** làm sink với **focus-metavariable**; các tham số bind ở vị trí tiếp theo không được coi là SQL statement chỉ vì có input.
7. Không khai báo **pattern-sanitizers** ở phiên bản đầu vì ví dụ an toàn được nhận biết qua cấu trúc **SQL là literal cố định**, không phải vì một tên hàm sanitizer chung.

**Quan trọng:** Các metavariable như **$CURSOR** và **$SQL** là ký hiệu mẫu của Semgrep. Tính đúng đắn của rule phải được xác nhận bằng **semgrep --validate** và **semgrep --test** với phiên bản/engine thực dùng. Rule minh họa không được xem là bộ nhận diện toàn diện mọi SQL injection: nó không tự theo dõi tất cả body sources, các API truy vấn khác, raw query từ ORM hoặc truy cập dữ liệu qua nhiều module khi engine không hỗ trợ.

### 4.3. Vì sao nên tập trung vào đối số SQL?

So sánh hai lần gọi:

~~~python
cursor.execute(
    "SELECT id FROM users WHERE name = '" + name + "'"
)

cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,)
)
~~~

Ở lần gọi thứ nhất, đối số SQL **phụ thuộc name** nên đáng cảnh báo. Ở lần thứ hai, SQL cố định và name được cung cấp như dữ liệu bind nên không nên báo với rule này.

Nếu rule vô tình đánh dấu **toàn bộ lời gọi execute** là sink theo cách kể cả tuple bind cũng bị đánh dấu rủi ro, nó có thể gây false positive lớn. Việc dùng **focus-metavariable: $SQL** giúp giới hạn đúng biểu thức cần đánh giá.

**Chú ý driver:** một số thư viện dùng placeholder **?**, **:name** hoặc kiểu khác. Thiết kế rule cần dựa trên API binding và lớp ORM thực tế, không mặc định mỗi câu có ký tự **%s** đều an toàn. Nếu lập trình viên tự thay thế chuỗi **%s** bằng phép format trước khi gọi execute thì vẫn có thể tạo injection.

## 5. Kiểm thử quy tắc bằng ví dụ dương tính và âm tính

Một rule đáng tin phải có **ít nhất một test thực sự báo** và **một test thực sự không báo**, sau đó mở rộng sang các biến thể quan trọng.

### 5.1. Ca đích minh họa

Giả sử rule có id **python-flask-request-to-raw-sql**. Tệp test Python cùng tên gốc với tệp rule có thể chứa:

~~~python
from flask import request

def raw_sql_direct(cursor):
    name = request.args.get("name", "")
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    # ruleid: python-flask-request-to-raw-sql
    cursor.execute(sql)

def raw_sql_index(cursor):
    name = request.args["name"]
    statement = "SELECT id FROM users WHERE name = '" + name + "'"
    # ruleid: python-flask-request-to-raw-sql
    cursor.execute(statement)

def safe_parameterized_query(cursor):
    name = request.args.get("name", "")
    # ok: python-flask-request-to-raw-sql
    cursor.execute(
        "SELECT id FROM users WHERE name = %s",
        (name,)
    )

def safe_literal_query(cursor):
    # ok: python-flask-request-to-raw-sql
    cursor.execute("SELECT id FROM users")
~~~

Semgrep hỗ trợ chú thích **ruleid: id** ở ngay trước vị trí cần báo và **ok: id** trước vị trí không nên báo. Trên một số cấu trúc nhiều dòng, vị trí alert có thể là một biểu thức khác dòng người viết test dự đoán; hãy kiểm tra line được công cụ đánh dấu và điều chỉnh test cho đúng, không chỉnh expected outcome chỉ để làm test xanh.

### 5.2. Lệnh chạy và đọc kết quả

Trong một thư mục bài thực hành riêng do nhóm tạo, nếu đã có các tệp tương ứng:

~~~text
rules/
  tainted-sql-query.yml
  tainted-sql-query.py
~~~

Lệnh kiểm tra cấu hình:

~~~bash
semgrep --validate --config rules/tainted-sql-query.yml
~~~

Lệnh test rule:

~~~bash
semgrep --test rules/
~~~

Lệnh quét nội dung thử nghiệm và xuất JSON:

~~~bash
semgrep scan --config rules/tainted-sql-query.yml \
  --json --output semgrep-results.json .
~~~

**Không hiểu kết quả quét JSON rỗng là “không có SQL injection”.** Nó chỉ cho biết không tìm thấy finding theo đúng rule, engine, file và phạm vi đã quét. Nếu test rule không qua, không dùng rule đó làm quality gate nghiêm ngặt.

### 5.3. Bảng test nên mở rộng

| Trường hợp | Dự kiến | Điều chứng minh |
|---|---|---|
| request.args.get được nối vào SQL | **Alert** | Source đi tới đúng đối số SQL |
| request.args[...] được nối vào SQL | **Alert** | Không bỏ sót cú pháp index |
| Dữ liệu đi qua biến trung gian | **Alert** | Propagation qua assignment |
| Dữ liệu qua strip/lower rồi nối SQL | **Alert** nếu engine mô hình hóa | Biến đổi không tương đương sanitizer |
| Query literal, input trong tuple bind | **Không alert** | Loại một false positive thường gặp |
| Toàn bộ query là literal | **Không alert** | Sink tồn tại nhưng không có source |
| Source ở request.form.get | **Chưa được rule bao phủ** | Nhận ra khoảng trống source |
| SQL qua hàm wrapper tự viết | **Phụ thuộc mô hình/engine** | Cần bổ sung sink/flow |
| Dữ liệu vào tên bảng/cột | **Tùy cách xây query** | Parameterization thông thường không dùng cho mọi identifier |
| Trường hợp parser/library đặc biệt | **Cần test riêng** | Tránh khẳng định quá khả năng engine |

Không nên viết duy nhất test happy path. Bộ ca âm tính đại diện code hợp lệ là hàng rào quan trọng để tránh một rule “đúng về ý tưởng” làm đội phát triển ngập cảnh báo.

## 6. Khi nào thêm sanitizer vào rule?

**Sanitizer chỉ hợp lý khi bảo vệ thực sự tương thích với nguy cơ đang kiểm tra.** Đối với SQL injection, nhiều câu truy vấn an toàn nhờ API parameter binding, nghĩa là input không phải trở thành SQL string trước khi được thực thi. Vì vậy cách chọn sink theo **đối số statement** thường tốt hơn khai báo “mọi giá trị đi qua hàm clean() đều an toàn”.

Với rule khác như **XSS trong HTML text**, có thể cần mô hình hóa một hàm escape HTML do dự án đã kiểm chứng, ví dụ:

~~~yaml
pattern-sanitizers:
  - pattern: escape_html_text(...)
    exact: true
~~~

Đây **chỉ là đoạn cấu hình minh họa cho một rule XSS riêng**, không phải khuyến nghị thêm nguyên xi vào rule SQL phía trên. Hàm **escape_html_text** chỉ nên được công nhận nếu có triển khai được review và các test chứng minh nó escape phù hợp với **HTML text context**. Nó không nhất thiết an toàn cho HTML attribute, URL, script block, CSS, shell hoặc SQL.

**Vì sao exact quan trọng?** Nếu một pattern sanitizer khớp một biểu thức lớn và mặc định xem các biểu thức con là đã được làm sạch, nó có thể chặn luôn cảnh báo bên trong phép xử lý vốn không an toàn. Cấu hình **exact: true** giúp giới hạn phạm vi khớp của sanitizer, song vẫn cần xác nhận ngữ nghĩa chức năng.

### 6.1. Không khai báo sanitizer chỉ vì tên hàm “đẹp”

~~~python
def sanitize_input(value):
    return value.strip()
~~~

Nếu một rule XSS hoặc SQL injection đánh dấu **sanitize_input(...)** là sanitizer, nó có thể tạo false negative vì **strip** không loại bỏ bản chất nguy hiểm. Tên hàm không phải bằng chứng.

### 6.2. Khi nào phải theo trạng thái dữ liệu?

Có những xử lý chỉ khử được **một thuộc tính rủi ro**. Ví dụ một giá trị đường dẫn có thể đã loại bỏ **../** nhưng vẫn là đường dẫn tuyệt đối; hoặc một chuỗi đã escape HTML text nhưng chưa an toàn ở JavaScript string context.

Trong CodeQL, **flow state** có thể mô hình hóa nhiều trạng thái/thuộc tính của dữ liệu và các barrier tương ứng. Việc đánh dấu chung là “sạch/bẩn” quá thô có thể bỏ sót rủi ro theo ngữ cảnh. Với Semgrep, nên chia rule theo sink/context và dùng sanitizer hẹp đã kiểm chứng, thay vì hợp nhất mọi sink vào một sanitizer.

## 7. Custom propagator: khi phép gán thông thường chưa đủ

Động cơ taint thường theo được nhiều bước thông dụng như gán, toán tử và các lời gọi được mô hình hóa. Nhưng với container, thao tác mutation hoặc wrapper riêng, dữ liệu tainted có thể đi tới sink theo đường không mặc định được nhận diện.

Ví dụ Python:

~~~python
from flask import request

def do_work(cursor):
    pending = []
    pending.append(request.args.get("name", ""))
    name = pending.pop()
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    cursor.execute(sql)
~~~

Ở đây, source được thêm vào list, sau đó lấy ra bằng **pop**. Nếu engine không theo được side effect của **append**, luồng có thể đứt và rule không báo.

Trong Semgrep, một **custom taint propagator** có thể được mô tả theo cú pháp từ metavariable chứa dữ liệu sang container:

~~~yaml
pattern-propagators:
  - pattern: $LIST.append($VALUE)
    from: $VALUE
    to: $LIST
~~~

**Quan trọng về phiên bản/tính năng:** tài liệu Semgrep hiện mô tả custom propagators và phân tích liên hàm/lien tệp ở những mức tính năng **Semgrep Pro**; mức hỗ trợ khác nhau giữa engine, edition, ngôn ngữ và phiên bản. Không mặc định cấu hình thêm propagator sẽ hoạt động trong mọi lần chạy CLI Community. Trong một số trường hợp, mô hình này cũng cần đánh giá cách dữ liệu được lấy ra từ container để đường đi hoàn chỉnh.

Propagator xác định **taint lan từ đâu sang đâu**; nó không tự xác định nơi nào là sink và không có chức năng làm sạch dữ liệu.

### 7.1. Khi nào thêm propagator?

Chỉ thêm khi có ca test cho thấy **đường đi thật bị bỏ sót** bởi engine hiện tại và xác định được cách dữ liệu lan qua API cụ thể. Nếu mô hình quá rộng, ví dụ mọi hành động trên collection đều lan taint sang tất cả phần tử, false positive có thể tăng.

### 7.2. Phân tích xuyên hàm và xuyên tệp

Một request có thể đi qua controller → service → repository → hàm thực thi SQL ở file khác. Khả năng theo được đường này phụ thuộc tính năng **interprocedural/interfile** và mô hình thư viện của engine. Không kết luận một rule bảo vệ toàn bộ hệ thống chỉ vì nó phát hiện được mẫu trong cùng hàm.

Khi cần xử lý ứng dụng lớn, phải thử các trường hợp:

- Source và sink nằm trong **một hàm**.
- Source đi qua **helper cùng file**.
- Source đi qua **helper khác file**.
- Dữ liệu được ghi vào **field của object** và đọc từ alias khác.
- Dữ liệu qua thư viện DB/ORM hoặc wrapper nội bộ.
- Dữ liệu nằm trong callback, async operation hoặc container.

Không có quy tắc taint đơn lẻ nào đảm bảo theo mọi đường đi của mọi thư viện mà không cần mô hình phù hợp.

## 8. Thiết kế cùng ý tưởng bằng CodeQL

CodeQL mô hình hóa **DataFlow::Node** và các quan hệ dữ liệu; người viết query chỉ định **source**, **sink**, có thể bổ sung **isBarrier** hoặc **isAdditionalFlowStep**. Với taint tracking, thư viện còn cho phép các bước lan truyền không nhất thiết giữ nguyên giá trị.

Một path query cho biết **theo mô hình phân tích** dữ liệu có thể đi từ source nào đến sink nào, kèm đường giải thích. Điều này giúp reviewer kiểm tra các biến trung gian và lời gọi liên hàm.

### 8.1. Skeleton QL minh họa

Đoạn sau là **khung ý tưởng**, phần TODO cần thay bằng predicate/call model phù hợp với ngôn ngữ và API thực tế trước khi chạy. Không xem đây là truy vấn QL hoàn chỉnh đã được kiểm thử:

~~~ql
/**
 * @name Demo untrusted input to a dangerous sink
 * @description Illustrative taint query; implement framework-specific predicates.
 * @kind path-problem
 */
import javascript

module MyConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    // TODO: match expressions that read untrusted request values.
  }

  predicate isSink(DataFlow::Node sink) {
    // TODO: match the argument that forms an unsafe query/HTML/command.
  }

  predicate isBarrier(DataFlow::Node node) {
    // TODO: only recognize a verified, context-appropriate barrier.
  }
}

module MyFlow = TaintTracking::Global<MyConfig>;
import MyFlow::PathGraph

from MyFlow::PathNode source, MyFlow::PathNode sink
where MyFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Potential flow from untrusted input to a sensitive operation."
~~~

**Các thành phần cần nhớ:**

- **@kind path-problem:** đánh dấu loại kết quả cần có path graph.
- **isSource:** định nghĩa node nhận dữ liệu không tin cậy.
- **isSink:** định nghĩa node cần kiểm tra (nên là **đối số nguy hiểm**).
- **isBarrier:** chặn một luồng khi có cơ sở kỹ thuật, không chỉ tên helper.
- **TaintTracking::Global<MyConfig>:** mô hình taint toàn cục với các bước lan truyền không bảo toàn giá trị; khác với data flow thuần khi cần theo ảnh hưởng của dữ liệu qua phép biến đổi.
- **PathGraph** và **flowPath:** cho phép hiển thị đường luồng từ source tới sink trong alert.
- **select:** chọn vị trí sink và các node đường đi cho kết quả.

Trong tài liệu CodeQL hiện đại, API **modular data flow** thay cho mẫu legacy. Các lớp/predicate cụ thể cho Flask, Express, SQL driver, HTML sink hoặc thư viện tùy ngôn ngữ; cần sử dụng tài liệu standard library tương ứng và chạy query test.

### 8.2. Semgrep và CodeQL giống và khác ở đâu?

| Vấn đề | Semgrep taint rule | CodeQL taint query |
|---|---|---|
| Đặc tả | YAML, pattern-sources/sinks/sanitizers/propagators | QL, cấu hình isSource/isSink/isBarrier/flow steps |
| Điểm mạnh | Bắt đầu nhanh từ mẫu code có tính đặc thù dự án | Truy vấn cấu trúc và luồng với thư viện ngôn ngữ phong phú |
| Đường đi | Taint trace của alert, tùy rule và engine | Path query với PathGraph/flowPath |
| Mở rộng | Viết pattern, custom propagator, chọn engine | Predicate, mô hình thư viện, flow state và custom steps |
| Giới hạn | Phụ thuộc rule và khả năng engine/edition/ngôn ngữ | Phụ thuộc database, mô hình ngôn ngữ, query và tài nguyên |
| Bài toán thực tế | Phát hiện mẫu wrapper SQL riêng của đội | Xây query điều tra nhiều luồng code, phân tích sâu theo ngôn ngữ |

Hai công cụ không nên được đánh giá chỉ bằng **số lượng alert**. Cần kiểm recall trên ca lỗi đã biết, precision trên code an toàn, tính giải thích được của bằng chứng và chi phí duy trì rule.

### 8.3. Path query không chứng minh lỗ hổng khai thác

Một đường source→sink hiển thị trong báo cáo CodeQL/Semgrep **không tự chứng minh mọi điều kiện nhánh đồng thời khả thi**. Phải kiểm tra thêm guard, branch, call-site, field, alias, luồng framework và chính sách nghiệp vụ.

Ngược lại, một truy vấn không trả kết quả có thể vì **source/sink chưa được mô hình hóa**, thiếu bước propagation hoặc một file/thư viện không được phân tích.

## 9. Tinh chỉnh để giảm false positive và false negative

### 9.1. False positive: cảnh báo chưa phản ánh rủi ro thật

Một số nguyên nhân phổ biến:

- **Sink quá rộng:** coi mọi đối số của cursor.execute là câu SQL, bao gồm tuple bind.
- **Source quá rộng:** đánh dấu cả object request hoặc mọi chuỗi trong một file.
- **Sanitizer không được nhận diện:** đã có bước bảo vệ đúng ngữ cảnh nhưng rule chưa mô hình hóa.
- **Nhánh không khả thi:** source chỉ được gán ở nhánh A nhưng sink chỉ chạy ở nhánh loại trừ A.
- **Call-site hoặc field bị trộn:** dữ liệu tainted thuộc lần gọi/field khác với đầu ra thực sự được dùng.
- **Không có khả năng thực thi tại runtime:** API/bộ xử lý không nhận dữ liệu theo đường mà phân tích giả định.

Cách xử lý: giữ **trace** và đưa ra bằng chứng cụ thể rằng điểm nào không khả thi; thêm ca âm tính phù hợp vào regression tests, rồi chỉnh pattern/sanitizer đủ hẹp.

### 9.2. False negative: lỗ hổng có thật nhưng rule im lặng

Các nguyên nhân:

- Bỏ sót input từ **request.form**, JSON body, message queue hoặc file.
- Bỏ sót sink như **ORM raw query**, helper tự viết, shell wrapper hoặc HTML sink khác.
- Không theo được **collection mutation**, alias, callback hoặc luồng liên tệp.
- Mô hình sanitizer/barrier quá rộng khiến dữ liệu bị coi là an toàn sai.
- Bộ lọc file/ngôn ngữ, cấu hình rule hoặc scan scope không bao gồm mã liên quan.
- Engine chạm giới hạn timeout/bộ nhớ, database build thất bại hoặc phân tích chỉ một phần.

Cách xử lý: tạo **test dương tính nhỏ nhất tái hiện được lỗi**, xác định bước flow bị đứt, rồi cập nhật source, sink hoặc model; chạy lại bộ test và đánh giá tác động tới false positive.

### 9.3. Đừng xem báo cáo rỗng là PASS tuyệt đối

Một báo cáo không có finding chỉ có ý nghĩa khi biết rõ:

- Rule nào đã được bật, phiên bản nào.
- Code, nhánh và commit nào được quét.
- Engine có hỗ trợ ngôn ngữ và luồng đang xét không.
- Có lỗi parse, timeout, skip hoặc lỗi build database không.
- Các mẫu dương tính/âm tính của rule đã qua kiểm thử không.
- Những loại lỗ hổng nào nằm **ngoài phạm vi của rule**.

Nếu công cụ không chạy thành công hoặc coverage không đủ, trạng thái thích hợp là **INCOMPLETE**, không phải **SECURE**.

## 10. Quy trình triage khi nhận một taint finding

Một alert Semgrep hoặc CodeQL nên được xử lý như **giả thuyết có bằng chứng tĩnh**:

1. **Định danh:** ghi rule/query ID, commit, file, dòng, engine, ngôn ngữ và severity.
2. **Xác minh source:** dữ liệu có thực sự đến từ bên ngoài hoặc không đáng tin theo threat model không?
3. **Đọc propagation:** liệt kê phép gán, biến đổi, helper, field, call-site; tìm chỗ flow bị gộp hoặc thiếu.
4. **Xác minh sink:** xác định đúng **đối số/ngữ cảnh** có thể gây rủi ro; API của thư viện có thực hiện như mô hình không?
5. **Kiểm sanitizer/barrier:** kiểm implementation, đúng ngữ cảnh và vị trí trên đường đi.
6. **Kiểm reachability:** điều kiện nhánh, quyền, trạng thái ứng dụng, feature flag và các tiền điều kiện.
7. **Tái hiện có kiểm soát:** dùng unit/integration test hoặc staging được cấp phép, dữ liệu giả; không quét ngoài phạm vi.
8. **Phân loại và sửa:** true positive, false positive, needs investigation, not applicable hoặc accepted risk có lý do.
9. **Thêm regression test:** một ca trước đây có alert đúng hoặc false positive sẽ không lặp lại sau khi chỉnh rule.
10. **Đối chiếu lại:** chạy SAST và phép kiểm thử động phù hợp để xác minh hành vi.

### Ví dụ phân tích ngắn

**Finding:** source từ **request.args.get("name")**, sink là biểu thức **sql** trong **cursor.execute(sql)**.

**Kiểm tra:** cursor có thực thi query string hay chỉ ghi log? Biến sql có được bind theo driver không? Source có đi qua helper làm thay đổi hoàn toàn cấu trúc không? Có nhánh nào ngăn thực thi sink không?

**Kết luận có thể:** nếu source được nối vào SQL thật sự, xác nhận nguy cơ và sửa thành parameter binding. Nếu source chỉ nằm trong tuple bind, xem rule có chọn sai đối số sink không. Nếu không thể kiểm chứng vì thiếu implementation của wrapper, giữ trạng thái **needs investigation**.

## 11. Kết hợp DAST để xác minh kết quả SAST

**SAST** giúp phát hiện luồng dữ liệu đáng ngờ ngay ở pull request. **DAST** tương tác với ứng dụng đang chạy và có thể bổ sung bằng chứng: endpoint thực sự tồn tại, trạng thái xác thực, request/response, cấu hình triển khai và hành vi thực tế.

Với cảnh báo SQL injection, đội kiểm thử có thể ưu tiên **test tích hợp trên staging cô lập** với dữ liệu và tài khoản thử nghiệm để xác minh query handling; OWASP ZAP có thể hỗ trợ đánh giá API HTTP trong phạm vi được cấp phép. Không mặc định một scan ZAP không có alert là bằng chứng code không có SQL injection.

Trong môi trường có hệ thống nhạy cảm, nên dùng ca test đã thiết kế rõ ràng cho đúng endpoint và dữ liệu giả. **Không cần thử payload khai thác trên production** để kết luận một cách xây dựng SQL bằng nối chuỗi là không an toàn.

| Kết quả | Ý nghĩa |
|---|---|
| SAST báo, test runtime tái hiện hành vi trái mong đợi | Có bằng chứng mạnh để xác nhận và sửa |
| SAST báo, test runtime không tái hiện | Cần xem nhánh, state, role, input; chưa chắc false positive |
| SAST không báo, DAST/test thấy lỗi | Xem lại source/sink/model/coverage; bổ sung regression |
| Cả hai không báo | Không có bằng chứng lỗi trong phạm vi đã kiểm; không chứng minh an toàn tuyệt đối |
| Công cụ lỗi hoặc quét không đủ | INCOMPLETE; phải xử lý trước khi dùng kết quả làm gate |

DAST không thay thế phân tích rule: scanner tự động có thể bỏ sót endpoint cần auth, luồng nhiều bước, điều kiện hiếm hoặc API không khám phá được.

## 12. Đưa rule vào CI/CD với chất lượng có thể kiểm chứng

Một quy trình lý tưởng kiểm tra chính quy tắc **trước khi** dùng nó để chặn pull request.

~~~mermaid
flowchart TD
    A["Thay đổi rule + ca test"] --> B["Validate YAML/syntax"]
    B --> C["Semgrep --test: positive & negative"]
    C --> D{"Rule test PASS?"}
    D -- "Không" --> E["Sửa rule hoặc test, giải thích nguyên nhân"]
    E --> A
    D -- "Có" --> F["Scan code PR: Semgrep/CodeQL"]
    F --> G["Triage alert và đánh giá mức độ"]
    G --> H{"Vượt ngưỡng policy?"}
    H -- "Có" --> I["Sửa code, bổ sung regression"]
    I --> F
    H -- "Không" --> J["Deploy staging cô lập"]
    J --> K["DAST/ZAP + test hành vi có mục tiêu"]
    K --> L["Ghi finding, coverage và bằng chứng"]
    L --> M["Quality gate phát hành"]
~~~

### 12.1. Ba lớp kiểm tra trong pipeline

| Giai đoạn | Phép kiểm tra | Điều kiện đạt |
|---|---|---|
| **Rule PR** | Validate rule + test fixture | YAML đúng, ca positive/negative đúng, không suy giảm bất ngờ |
| **Application PR** | Semgrep/CodeQL trên commit hiện tại | Scanner chạy xong, finding được xử lý theo ngưỡng chính sách |
| **Staging/release** | Unit/integration tests, ZAP/DAST được phép | Đúng scope, có phiên, không có test phân quyền/đầu vào trọng yếu đang fail |

Ví dụ kiểm tra rule và xuất báo cáo:

~~~bash
semgrep --validate --config rules/tainted-sql-query.yml
semgrep --test rules/
semgrep scan --config rules/ --json \
  --output semgrep-results.json .
~~~

Trong CI, **mã thoát** và điều kiện thất bại cần cấu hình theo chính sách. Các chế độ xuất báo cáo chỉ tạo artifact; không nên dựa vào sự tồn tại của file JSON để suy ra job pass. Lưu thêm version Semgrep, engine, commit và số file thực sự được phân tích.

Với **CodeQL**, bảo đảm database extraction/build và query packs thành công; lưu cảnh báo cùng đường source–sink để review. Query tự viết cần có test tương ứng, và cần xác nhận các API QL đang dùng hợp lệ với phiên bản ngôn ngữ/standard libraries.

### 12.2. Triển khai rule theo giai đoạn

1. **Thử trên bộ mẫu nhỏ:** kiểm tra true positive và false positive.
2. **Chạy thử trên repository thực:** quan sát số finding và phân loại các trường hợp đại diện.
3. **Chỉnh pattern/model:** hạn chế source/sink quá rộng và bổ sung coverage có bằng chứng.
4. **Chạy chế độ cảnh báo:** thu feedback của người sửa code trước khi chặn toàn bộ PR.
5. **Đặt gate cho finding mới, đáng tin và có tác động cao:** quy định rõ ngoại lệ có người chịu trách nhiệm và thời hạn.
6. **Đo định kỳ:** tỷ lệ finding được xác minh, cảnh báo sai, lỗ hổng lọt qua rule và thời gian triage.

Một rule tạo ra rất nhiều alert không hành động được có thể làm giảm hiệu quả an ninh dù có vẻ “bắt được nhiều mã nguy hiểm”.

## 13. Thực hành tự thiết kế một rule mới

### Bài tập A — XSS qua DOM

Bạn đang review một SPA có đoạn sau:

~~~javascript
const query = new URLSearchParams(location.search);
const name = query.get("name");
const cleanName = name ? name.trim() : "";
document.querySelector("#welcome").innerHTML = cleanName;
~~~

Hãy xác định:

- **Source:** query parameter do URL điều khiển.
- **Propagation:** từ name qua trim tới cleanName.
- **Sink:** giá trị được gán vào innerHTML.
- **Sanitizer:** chưa có xử lý chứng minh an toàn HTML.
- **Cách sửa:** nếu chỉ hiển thị text, dùng **textContent** thay innerHTML.
- **Test âm tính:** gán một literal hằng, hoặc dùng textContent cho dữ liệu từ URL.

Không được coi **trim** là sanitizer chỉ vì chuỗi đã được “làm sạch khoảng trắng”.

### Bài tập B — Custom wrapper SQL

Một dự án dùng helper nội bộ:

~~~python
from flask import request

def run_query(cursor, sql, params=None):
    if params is None:
        return cursor.execute(sql)
    return cursor.execute(sql, params)

def list_users(cursor):
    q = request.args.get("name", "")
    statement = "SELECT * FROM users WHERE name = '" + q + "'"
    return run_query(cursor, statement)
~~~

Hãy trả lời:

1. Source và sink thực sự là gì?
2. Nếu rule chỉ tìm **cursor.execute** trong cùng một hàm, nó có theo từ **list_users** qua **run_query** được không?
3. Cần thêm model/engine/interprocedural test nào?
4. Nếu **run_query** được gọi với SQL literal và params hợp lệ, có nên báo cùng một finding không?

**Gợi ý:** source là request query; sink nằm tại **cursor.execute(sql)**; luồng đi qua tham số **sql** của helper. Kết quả của scanner phụ thuộc khả năng theo qua hàm, mô hình driver và rule. Đừng đổi helper thành “sanitizer” chỉ vì có nhánh bind params; nhánh params=None vẫn thực thi statement dạng chuỗi.

### Bài tập C — Collection và field

~~~python
def collect_names(req):
    record = {
        "trusted_label": "Danh sách",
        "submitted_label": req.args.get("label", "")
    }
    return record

def render(record):
    return "<h2>" + record["submitted_label"] + "</h2>"
~~~

Câu hỏi: nếu mô hình gộp mọi trường object, rule có thể báo sai ở đâu? Nếu chỉ theo field **trusted_label** mà bỏ qua **submitted_label**, rule có thể bỏ sót gì?

**Gợi ý:** cần phân tích **field-sensitive** để biết trường nào thực sự được đọc; nếu render dùng submitted_label, dữ liệu chưa tin cậy tới HTML và cần output encoding theo ngữ cảnh.

### Tiêu chí đánh giá bài thực hành

Một bài giải tốt có **threat model rõ**, định nghĩa source/sink chính xác theo biểu thức và API, chỉ thêm sanitizer có bằng chứng, trình bày đường đi, có ca positive và negative, phân tích giới hạn công cụ, đồng thời đề xuất cách kiểm thử runtime được cấp phép. Chỉ liệt kê API nguy hiểm mà không xác định source và propagation chưa phải một thiết kế taint rule hoàn chỉnh.

## 14. Những ngộ nhận cần tránh

| Nhận định | Cách hiểu đúng |
|---|---|
| “Có lời gọi execute/eval là chắc chắn có lỗ hổng.” | Cần biết dữ liệu đến từ đâu và vào đối số/ngữ cảnh nào. |
| “Taint nghĩa là input đã chứa payload độc hại.” | Taint cho biết dữ liệu có thể không đáng tin, chưa chứng minh có tấn công. |
| “Mọi input từ người dùng đều cần sanitizer chung.” | Bảo vệ phụ thuộc sink: SQL, HTML, đường dẫn, shell có cách xử lý khác nhau. |
| “Kiểm độ dài, strip hoặc encode Base64 là đã sạch.” | Các phép đó thường không loại bỏ nguy cơ của sink đang xét. |
| “Một rule Semgrep taint quét được mọi hàm/file.” | Phụ thuộc engine, edition, ngôn ngữ, rule và mô hình propagation. |
| “Có path của CodeQL nghĩa là lỗ hổng khai thác được.” | Path là luồng theo mô hình; cần kiểm điều kiện và hành vi runtime. |
| “Không có cảnh báo nghĩa là an toàn.” | Có thể thiếu source, sink, file scan, thư viện hoặc coverage. |
| “Giảm false positive bằng cách thêm mọi helper vào sanitizer.” | Sanitizer quá rộng có thể tạo false negative nghiêm trọng. |
| “Test duy nhất một trường hợp lỗi là đủ.” | Cần ca không nên báo, biến thể nguồn/sink và regression. |
| “DAST không tìm ra lỗi thì rule SAST sai.” | DAST có thể không tới đúng nhánh, quyền hoặc dữ liệu tiền đề. |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Source, propagation và sink của chuỗi **request.args.get → strip → SQL string → cursor.execute** là gì?

**Đáp án:** Source là giá trị từ request; propagation gồm gán, strip và ghép chuỗi; sink là đối số chứa SQL statement đưa vào execute. **strip không làm SQL an toàn**.

**Câu 2.** Vì sao một taint rule chỉ nên xem biểu thức **$SQL** trong execute là sink đối với SQL injection?

**Đáp án:** Vì tuple/dictionary dùng để bind parameter có thể chứa dữ liệu người dùng một cách an toàn. Nếu coi mọi đối số là SQL string, rule dễ báo nhầm.

**Câu 3.** Có thể dùng **escape_html_text** làm sanitizer cho rule SQL không?

**Đáp án:** **Không.** Escape HTML text không chứng minh an toàn cho SQL. Cần biện pháp đúng ngữ cảnh, thường là parameter binding.

**Câu 4.** Một alert chỉ hiển thị helper chứa SQL và không rõ caller nào đưa request input tới helper. Nên làm gì?

**Đáp án:** Kiểm call site, tham số và flow model; nếu không có khả năng theo liên hàm hoặc thiếu mã thư viện, báo **needs investigation/coverage gap**, không tự khẳng định lỗi đã được xác minh.

**Câu 5.** Rule báo false positive với câu query literal và tuple bind. Đầu tiên nên xem gì?

**Đáp án:** Xem rule đã đặt sink ở đúng đối số statement hay chưa, và taint có bị gán nhầm sang literal từ các đối số khác không. Thêm test âm tính trước khi tinh chỉnh.

**Câu 6.** Muốn đưa rule mới vào CI/CD làm quality gate, phải kiểm điều kiện nào?

**Đáp án:** Validate rule, test dương tính và âm tính, xác nhận scan đã hoàn thành, triage dữ liệu thực, đặt ngưỡng và ngoại lệ có trách nhiệm, theo dõi coverage và false positive.

## Tài liệu tham khảo

- [Semgrep — Taint analysis overview](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview) — mode: taint, pattern-sources, pattern-sinks, sanitizers, propagators và giới hạn engine.
- [Semgrep — Test rules](https://docs.semgrep.dev/writing-rules/testing-rules) — comment ruleid/ok, validate rule và chạy semgrep --test.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — cấu trúc YAML và pattern/metavariable.
- [CodeQL — About data flow analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — data flow, taint tracking và mô hình luồng.
- [CodeQL — Creating path queries](https://codeql.github.com/docs/writing-codeql-queries/creating-path-queries/) — @kind path-problem, isSource/isSink và PathGraph/flowPath.
- [CodeQL — Data flow cheat sheet for JavaScript](https://codeql.github.com/docs/codeql-language-guides/data-flow-cheat-sheet-for-javascript/) — TaintTracking::Global và mẫu truy vấn theo luồng.
- [CodeQL — Using flow state for precise data flow analysis](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — mô hình hóa trạng thái dữ liệu và barrier.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — cách kiểm chứng rủi ro trên ứng dụng web.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST và kiểm tra hành vi ứng dụng trong phạm vi được cấp phép.

**Ghi nhớ:** quy tắc taint có giá trị khi mô hình chính xác **đầu vào nào chưa đáng tin**, **cách ảnh hưởng dữ liệu lan truyền** và **đối số/ngữ cảnh nào trở nên nguy hiểm**. Chỉ công nhận sanitizer đã được chứng minh phù hợp; luôn giữ test có cảnh báo đúng và test không nên báo. Kết hợp bằng chứng Semgrep/CodeQL với test runtime qua ZAP hoặc test tích hợp để xử lý finding và cải tiến chất lượng CI/CD.
