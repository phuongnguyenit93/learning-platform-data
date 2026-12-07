# Mô hình hóa thư viện, lớp bao và API đặc thù của ứng dụng

Một công cụ SAST có thể phát hiện lỗi SQL injection khi mã trực tiếp gọi một API truy vấn phổ biến, nhưng lại **bỏ sót cùng kiểu lỗi** nếu ứng dụng đặt một lớp bao (wrapper) có tên riêng ở giữa. Ngược lại, công cụ có thể báo sai nếu lớp bao thực sự sử dụng prepared statement mà bộ phân tích chưa hiểu. Sự khác biệt không nằm ở việc mã có an toàn hay không, mà nằm ở **mô hình thư viện và mô hình luồng dữ liệu mà bộ phân tích đang sử dụng**.

Bài này thuộc chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**. Mục đích là giúp bạn tự mô tả cách dữ liệu đi qua thư viện, helper, API nội bộ và các lớp dịch vụ để mở rộng khả năng phát hiện lỗ hổng. Nội dung thực hành với **Semgrep** và giải thích cách tiếp cận tương ứng trong **CodeQL**; kết quả được đối chiếu với hành vi của ứng dụng và phép kiểm thử DAST bằng công cụ như **OWASP ZAP** khi cần.

**Sau bài học, bạn có thể:**

- Phân loại API của ứng dụng thành nguồn dữ liệu không tin cậy (*source*), điểm dùng dữ liệu nguy hiểm (*sink*), bước truyền dữ liệu (*propagator/summary*) hoặc bước khử nguy cơ phù hợp (*sanitizer*).
- Xác định vì sao lớp bao quanh database, HTTP client, template renderer, file system hay message queue có thể tạo ra **false negative** hoặc **false positive**.
- Viết một quy tắc taint đơn giản với Semgrep cho API riêng của dự án, rồi mở rộng phạm vi theo bằng chứng.
- Mô tả thông tin mà CodeQL cần ở model thư viện, code flow và data extensions; phân biệt model có thể chạy với mô tả khái niệm.
- Tạo ca kiểm thử dương tính/âm tính cho quy tắc, phân tích kết quả, rà soát coverage và đưa rule vào CI/CD một cách có kiểm soát.

> **Phạm vi:** Mô hình hóa thư viện nhằm giúp **SAST hiểu mã tốt hơn**. Nó không thay thế việc xác minh lỗ hổng, kiểm tra quyền truy cập theo nghiệp vụ hay kiểm thử DAST trên ứng dụng đang chạy.

## 1. Vì sao thư viện và lớp bao là điểm mù của SAST?

Giả sử ứng dụng có mã sử dụng trực tiếp thư viện database:

```python
keyword = request.args.get("q", "")
query = "SELECT * FROM products WHERE name = '" + keyword + "'"
db.execute(query)  # Nguy cơ SQL injection
```

Một rule SAST có thể biết rằng `request.args.get` nhận dữ liệu do client kiểm soát và `db.execute` thực thi SQL. Nhưng các nhóm phát triển thường chủ động trừu tượng hóa truy cập dữ liệu:

```python
keyword = ReportInput.read_keyword(request)
sql = "SELECT * FROM products WHERE name = '" + keyword + "'"
ReportSql.raw_execute(sql)
```

Bây giờ, để kết luận có đường đi nguy hiểm, công cụ phải biết:

- `ReportInput.read_keyword(request)` **trả về dữ liệu do người dùng điều khiển**, dù tên phương thức không giống API HTTP chuẩn.
- `ReportSql.raw_execute(sql)` **thực thi nội dung chuỗi như SQL**; đây là điểm sử dụng nhạy cảm.
- Việc ghép chuỗi và các helper trung gian **không tự động làm dữ liệu an toàn**.
- Nếu thay bằng `ReportSql.execute_prepared(statement, params)` sử dụng parameter binding đúng cách, cách đánh giá nguy cơ của **tham số dữ liệu** phải khác với nội dung SQL được tạo động.

Nếu bộ phân tích không mô hình hóa hai API riêng này, luồng nguy hiểm có thể bị đứt dù ứng dụng vẫn dễ bị tấn công. Nếu lại đánh dấu mọi hàm có tên `execute` là sink, công cụ dễ cảnh báo vào những API không liên quan hoặc đã xử lý dữ liệu an toàn.

### Nhìn dưới dạng đồ thị luồng dữ liệu

```mermaid
flowchart LR
    A["HTTP query: ?q=..."] --> B["ReportInput.read_keyword(request)"]
    B -->|source| C["keyword"]
    C --> D["Ghép chuỗi SQL"]
    D --> E["ReportSql.raw_execute(sql)"]
    E -->|sink| F["Database"]
    G["Luồng thay thế: execute_prepared(query, params)"] --> H["Tham số được binding"]
```

SAST dùng mô hình để nối các node và đánh dấu luồng đáng ngờ. Phân tích động trên staging có thể cung cấp bằng chứng phản hồi của endpoint, nhưng sẽ không tự giải thích toàn bộ đường đi mã nếu request không chạm tới nhánh lỗi.

## 2. Năm thành phần của mô hình dữ liệu

### Source: dữ liệu đi vào từ nơi không tin cậy

**Source** là vị trí mà dữ liệu bắt đầu được xem là có thể do tác nhân bên ngoài kiểm soát. Nó có thể là giá trị trả về, tham số callback, trường của object hay nội dung được giải mã.

Ví dụ thường gặp:

| Nguồn | API trực tiếp | Lớp bao hoặc API đặc thù cần nhận diện |
|---|---|---|
| HTTP query/body/header | Framework request object | `ReportInput.read_keyword`, `ApiContext.field` |
| Dữ liệu từ hàng đợi | Message payload/consumer | `EventEnvelope.payload`, `TaskInput.read` |
| File upload | Tên file, nội dung do client gửi | `ImportBundle.filename`, `CsvAdapter.cell` |
| Webhook | Payload từ hệ thống ngoài | `PartnerWebhook.read_field` |
| Dữ liệu trong DB | Bản ghi chứa nội dung do người dùng từng lưu | `CustomerNotes.load_text` |

**Không phải mọi dữ liệu trong DB hoặc biến môi trường đều mặc nhiên nguy hiểm.** Source phải xuất phát từ threat model: ai có thể điều khiển nó, giá trị có được xác minh trước khi lưu không, và nó có thể đi đến sink nhạy cảm không. Một chuỗi là input không tin cậy cho SQL injection nhưng có thể hoàn toàn hợp lệ khi hiển thị ở một thành phần tự encode đúng ngữ cảnh.

### Sink: nơi dữ liệu được sử dụng theo cách nhạy cảm

**Sink** là điểm mà đầu vào không phù hợp có thể gây rủi ro. Thường phải chỉ rõ **tham số nào** của hàm là nguy hiểm, thay vì gắn cờ toàn bộ phương thức.

| Loại rủi ro | Ví dụ sink | Sai lầm cần tránh |
|---|---|---|
| SQL injection | Hàm chạy câu SQL dựng từ chuỗi | Gắn nhầm tham số dữ liệu của prepared statement thành SQL code |
| Command injection | Hàm chạy lệnh shell từ chuỗi | Coi mọi lần gọi process API đều dùng shell theo cách giống nhau |
| XSS | Render HTML không encode hoặc gán `innerHTML` | Đánh đồng HTML text an toàn với raw HTML |
| SSRF | HTTP client nhận URL đích do input quyết định | Chỉ kiểm tra hostname ở phía UI, bỏ qua redirect/DNS và policy mạng |
| Path traversal | File read/write/delete theo đường dẫn nhập từ client | Tưởng kiểm tra đuôi file là đủ để giới hạn thư mục |
| Rò rỉ dữ liệu | Logger/analytics/public response nhận bí mật | Coi mọi chuỗi được ghi log đều là bí mật |

Sink có thể là **lệnh chạy thực tế** hoặc **helper nội bộ** chuyển tiếp dữ liệu đến thư viện thật. Lựa chọn vị trí mô hình hóa phù hợp để tránh phát hiện trùng lặp và tránh giới hạn sai tham số.

### Propagator / data-flow summary: bước truyền dữ liệu

Một API có thể chuyển dữ liệu nguy hiểm từ tham số đầu vào sang giá trị trả về, trường object, collection hay callback:

```python
def normalize_keyword(value):
    return value.strip().lower()

keyword = normalize_keyword(ReportInput.read_keyword(request))
ReportSql.raw_execute("SELECT ... '" + keyword + "'")
```

`strip()` và `lower()` chỉ thay đổi định dạng; chúng **không làm dữ liệu miễn nhiễm với SQL injection**. Nếu engine không theo được luồng qua `normalize_keyword` (nhất là khi hàm nằm trong thư viện không có source), model cần nêu *argument 0 truyền sang return value*.

Các dạng summary khác gồm:

- Giá trị trả về từ một API truy cập object: `wrapper.get_value()`.
- Tham số được đưa vào field: `builder.set_filter(raw)` rồi `builder.build()`.
- Phương thức sửa đổi collection: `filters.append(raw)`.
- Callback/hàm bất đồng bộ: payload chuyển từ listener sang handler.
- Mã serialize/deserialize: dữ liệu không tin cậy được đưa vào object mới.

Với những lớp bao trả về constant hoặc thực sự thay thế dữ liệu bằng giá trị tin cậy, không nên tạo một đường lan truyền giả.

### Sanitizer / barrier: bước khử nguy cơ trong ngữ cảnh phù hợp

**Sanitizer** chỉ nên cắt luồng nguy hiểm khi hàm đã được **xác minh có bảo đảm bảo mật phù hợp với sink và ngữ cảnh đang xét**.

| Biện pháp | Điều có thể bảo đảm | Điều không thể suy ra |
|---|---|---|
| Parameter binding cho SQL value | Giá trị dữ liệu không được diễn giải thành cú pháp SQL khi driver thực hiện binding đúng | Không bảo vệ câu SQL đã bị ghép động trước đó; không tự xử lý identifier/bảng/cột |
| HTML escaping theo ngữ cảnh text | Ký tự đặc biệt được biểu diễn an toàn trong HTML text | Không thay thế được JavaScript, URL, CSS hoặc HTML attribute encoding |
| Allowlist URL và chặn kết nối nội bộ | Có thể giảm nguy cơ SSRF khi kiểm tra/resolve/redirect và kết nối được áp dụng nhất quán | Kiểm tra host một lần chưa bảo đảm an toàn qua redirect hoặc DNS thay đổi |
| Canonicalization + giới hạn root | Có thể hạn chế path traversal trong thao tác file cụ thể khi kiểm tra sau chuẩn hóa | Chỉ thay `../` hoặc kiểm tra extension không chứng minh path an toàn |
| Xác thực kiểu số từ allowlist chặt chẽ | Thu hẹp giá trị đầu vào cho một vị trí tham số số cụ thể | Không phải sanitizer phổ quát cho SQL, shell, HTML, path hoặc quyền truy cập |

Tránh khai báo `escape_string`, `sanitize` hoặc `validate` là sanitizer cho **mọi lỗ hổng** chỉ vì tên hàm có vẻ an toàn. Một hàm mã hóa HTML có thể vô dụng nếu giá trị sau đó lại được đưa vào `eval` hoặc chuỗi shell.

**Authentication và authorization** cũng không tự động là sanitizer của dữ liệu. Một người dùng đã đăng nhập vẫn có thể chèn SQL vào ô tìm kiếm; một URL đã được lọc kiểu dữ liệu vẫn cần kiểm soát quyền truy cập đối tượng.

### Guard / predicate và rào cản phân tích

Có những điều kiện an toàn thể hiện bằng **kiểm tra trên nhánh**, chứ không qua hàm trả về giá trị đã làm sạch:

```python
if current_user.tenant_id != order.tenant_id:
    raise Forbidden()
return order
```

Một rule taint thông thường không chắc hiểu điều kiện này có bảo đảm quyền truy cập trong mọi đường đi hay không. Với kiểm soát quyền, cần **mô hình luồng điều khiển, điều kiện nhánh, policy của ứng dụng** hoặc kiểm thử API theo role/owner; không áp đặt logic “đã gọi `authorize` thì mọi dữ liệu đều an toàn”.

## 3. Mô hình đúng vị trí và đúng độ chi tiết

Một wrapper thường có nhiều phương thức tương tự nhau nhưng bảo đảm bảo mật khác nhau:

```python
class ReportSql:
    @staticmethod
    def raw_execute(sql):
        # Thực thi SQL text; dữ liệu không được bind thành tham số.
        return database.execute(sql)

    @staticmethod
    def execute_prepared(statement, params):
        # Giả định driver hỗ trợ binding đúng nghĩa.
        return database.execute(statement, params)
```

Nếu model khai báo mọi lời gọi `ReportSql.*execute*` là SQL injection sink, một lượt gọi như:

```python
ReportSql.execute_prepared(
    "SELECT * FROM products WHERE name = ?",
    [keyword]
)
```

có thể bị báo sai. Ngược lại, nếu đánh dấu cả class `ReportSql` là “đã được bảo vệ”, lời gọi `raw_execute` sẽ bị bỏ sót.

**Quy tắc thiết kế:** mô hình theo **package/module, class, method, chữ ký và vị trí tham số**, kèm điều kiện chế độ gọi khi cần. Ví dụ:

| API | Đề xuất model | Cần quan sát thêm |
|---|---|---|
| `ReportInput.read_keyword(request)` | Source ở **return** | Có thay đổi theo route/môi trường? |
| `ReportSql.raw_execute(sql)` | SQL sink ở **tham số `sql`** | Có cơ chế binding ẩn hay không? |
| `ReportSql.execute_prepared(statement, params)` | Phân biệt query text và bound values | Có cho phép `statement` được nội suy từ input không? |
| `ReportText.normalize(value)` | Taint truyền từ argument sang return | Có loại bỏ hay chuẩn hóa nguy cơ nào được chứng minh? |
| `ReportSqlBuilder.where_raw(fragment)` | SQL fragment được duy trì ở builder | Build/execute cuối cùng diễn giải fragment thế nào? |
| `ReportSqlBuilder.where_equal(column, value)` | Phụ thuộc cách builder bind value, và cách xử lý column | `column` có được giới hạn vào allowlist tin cậy? |
| `AuditLog.write(event)` | Có thể là điểm rò rỉ secret theo rule riêng | Trường nào được ghi, có redaction đúng cách không? |

Hai API có cùng tên và cùng kiểu dữ liệu không nhất thiết có cùng tính chất bảo mật. Khi model không đủ ngữ cảnh, hãy ghi nhận **giả định** và tổ chức review thư viện; không tự xác nhận “đã sanitize” từ tên phương thức.

## 4. Quy trình nhận diện API đặc thù từ mã ứng dụng

Trước khi viết rule, xác định **luồng rủi ro muốn tìm** và liệt kê điểm khác với thư viện chuẩn:

1. **Chọn vulnerability class**: ví dụ SQL injection do dữ liệu từ HTTP query được ghép vào SQL, hoặc SSRF do URL từ webhook vào HTTP client.
2. **Xác định data entry thực tế**: request, event, config có thể bị thay đổi, file upload; ghi nơi dữ liệu bắt đầu bị xem là không tin cậy.
3. **Lần theo các lớp trung gian**: controller → service → repository → driver; đánh dấu lớp bao nhận/trả/ghi dữ liệu và các overload.
4. **Đối chiếu implementation với hợp đồng**: phương thức có thực thi raw query không, có gọi prepared API không, có normalize/sanitize gì, điều kiện nào quyết định nhánh xử lý?
5. **Viết đặc tả model ngắn**: tên hàm/class, kiểu source/sink/summary, argument index/return, loại rủi ro, điều kiện, bằng chứng và owner.
6. **Tạo fixture dương tính, âm tính trước khi dùng trên repo lớn**: có ít nhất một ca lỗi thật, một ca an toàn và một ca biên.
7. **Chạy quét, xem code flow và tinh chỉnh**: sửa mô hình khi có lý do; không chỉ chỉnh ngưỡng severity để làm đẹp báo cáo.

Có thể dùng bảng làm hợp đồng giữa security engineer và nhóm sở hữu thư viện:

| Trường model | Ví dụ | Vì sao phải ghi |
|---|---|---|
| Identifier | `app/report/sql@1` | Truy vết thay đổi model |
| Package / namespace | `acme.reporting.db` | Tránh khớp nhầm API cùng tên |
| API / signature | `ReportSql.raw_execute(sql: str)` | Xác định hàm thực sự có ý nghĩa nguy hiểm |
| Kind | `sink` | Tên vai trò trong phân tích |
| Input/output position | `Argument[0]` | Định vị tham số theo đúng index |
| Threat kind | `sql-injection` | Không dùng sanitizer của XSS cho SQL |
| Preconditions | Raw SQL được thực thi, không có binding | Giới hạn phạm vi model |
| Source evidence | Dòng implementation hoặc contract được xác minh | Chống suy đoán dựa vào tên |
| Test cases | `MODEL-SQL-01`, `MODEL-SQL-02` | Khóa lại hành vi khi thư viện thay đổi |

## 5. Thực hành Semgrep: mô hình hóa API đọc input và chạy SQL nội bộ

Ví dụ Python/Flask giả định dưới đây có hai wrapper. Đây là **mã minh họa có lỗ hổng**, chỉ dùng trong môi trường học tập:

```python
from flask import Flask, request

app = Flask(__name__)

class ReportInput:
    @staticmethod
    def read_keyword(req):
        # Dữ liệu trong query string có thể do người gọi API điều khiển.
        return req.args.get("keyword", "")

class ReportSql:
    @staticmethod
    def raw_execute(sql):
        return db.execute(sql)

    @staticmethod
    def execute_prepared(statement, params):
        return db.execute(statement, params)

@app.get("/reports/search")
def search_report():
    keyword = ReportInput.read_keyword(request)
    sql = "SELECT * FROM reports WHERE title = '" + keyword + "'"
    rows = ReportSql.raw_execute(sql)
    return {"rows": rows}
```

Nếu chỉ có rule nhận diện sink `db.execute` trong cùng hàm, nó có thể không theo được đến lời gọi `ReportSql.raw_execute` ở controller, nhất là khi mã trong thư viện khác và không có body khả dụng. Ta mô hình **wrapper đã xác minh** ngay tại call site:

```yaml
rules:
  - id: app-report-raw-sql-taint
    languages: [python]
    severity: ERROR
    mode: taint
    message: Dữ liệu từ ReportInput đi vào raw SQL; dùng parameter binding.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: ReportInput.read_keyword(...)
    pattern-sinks:
      - pattern: ReportSql.raw_execute(...)
```

Đây là cấu hình rule taint Semgrep cơ bản: **kết quả trả về** của lời gọi source được theo dõi qua biến và phép ghép chuỗi đến lời gọi sink. Mức độ theo dõi qua nhiều hàm/file, các kiểu object và framework phụ thuộc phiên bản/engine và loại phân tích; ví dụ giữ đường đi trong một handler để nêu rõ ý tưởng.

Giả sử đặt nội dung YAML minh họa vào `rules/app-report-raw-sql.yml` và mã test vào thư mục ứng dụng, lệnh kiểm tra có dạng:

```bash
semgrep scan --config rules/app-report-raw-sql.yml .
```

**Kỳ vọng:** rule gợi ý rủi ro ở lời gọi `ReportSql.raw_execute(sql)` trong `search_report`. Cần kiểm tra bằng output thực tế; một rule khớp về cú pháp không bảo đảm kết quả giống nhau trên mọi phiên bản Semgrep.

### Trường hợp an toàn cần phân biệt

Sửa handler theo cách API wrapper sử dụng parameter binding thật:

```python
@app.get("/reports/search-safe")
def search_report_safe():
    keyword = ReportInput.read_keyword(request)
    rows = ReportSql.execute_prepared(
        "SELECT * FROM reports WHERE title = ?",
        [keyword]
    )
    return {"rows": rows}
```

Rule phía trên **không khai báo** `execute_prepared` là raw SQL sink. Việc này hợp lý **chỉ khi** implementation thật sự gửi statement và params vào driver dưới dạng dữ liệu ràng buộc riêng. Cú pháp placeholder (`?`, `%s`, `$1`, ...) phụ thuộc driver; phải xác minh theo thư viện cụ thể.

Đặc biệt, `execute_prepared` **không vô hiệu hóa nguy cơ** nếu đoạn code vẫn ghép input vào statement:

```python
# Vẫn có rủi ro dù tên API chứa "prepared".
stmt = "SELECT * FROM " + request.args["table"]
ReportSql.execute_prepared(stmt, [])
```

Nếu có khả năng người gọi tự tạo **SQL query text** không tin cậy, cần model riêng cho tham số `statement` của `execute_prepared` hoặc rule yêu cầu query text là literal/được chọn từ allowlist. Không được “sanitize toàn bộ lời gọi” chỉ vì có tham số `params`.

### Khi nào thêm sanitizer hoặc propagator vào Semgrep?

Semgrep taint rule hỗ trợ các khái niệm như `pattern-sources`, `pattern-sinks`, `pattern-sanitizers` và `pattern-propagators`. Tuy nhiên, không nhất thiết thêm đủ mọi trường vào một rule.

- Dùng **sanitizer** khi có hàm kiểm soát được bảo đảm an toàn **cho loại rủi ro của rule**. Ví dụ hàm xác thực một giá trị chỉ gồm chữ số có thể được xem xét cho một **vị trí số cố định**, nhưng không phải sanitizer SQL phổ quát.
- Dùng **propagator** khi giá trị được sao chép sang object/collection hoặc thay đổi một tham số đầu ra mà engine không suy ra tự động. Chỉ rõ “from” và “to” trên API cụ thể.
- Dùng **sink khác** khi thư viện có nhiều hàm raw execution như `where_raw`, `execute_text`, nhưng chỉ sau khi xác minh ngữ nghĩa tương đương.
- Cân nhắc phạm vi namespace, kiểu/receiver hoặc ràng buộc ngữ cảnh để tránh khớp nhầm những class trùng tên ở thư viện khác.

**Không tự thêm sanitizer cho một warning chỉ vì muốn cảnh báo biến mất.** Mỗi sửa đổi cần ca test chứng minh loại bỏ false positive mà không tạo ra false negative mới.

## 6. Từ wrapper đơn lẻ đến mô hình toàn thư viện

Một service lớn thường có nhiều tầng:

```mermaid
flowchart LR
    A["request/query/event"] --> B["InputAdapter.parse"]
    B --> C["ReportService.search"]
    C --> D["QueryBuilder.where_raw"]
    D --> E["Repository.execute"]
    E --> F["DB driver"]
    B -. "summary: arg → return" .-> C
    D -. "state/field propagation" .-> E
```

Chỉ đánh dấu `Repository.execute` là sink có thể đủ để phát hiện một số đường đi, nhưng nếu taint bị mất ở `QueryBuilder.where_raw` hoặc `ReportService.search`, cần bổ sung **summary** cho API trung gian. Các trường hợp đặc biệt:

**Builder pattern.** `builder.addCondition(untrusted)` lưu dữ liệu trong field, sau đó `builder.execute()` mới sử dụng. Model cần hiểu sự di chuyển dữ liệu từ argument vào state/receiver rồi đến sink. Không nên mô hình hóa mọi `addCondition` là sink nếu builder cuối cùng có API thực hiện binding khác nhau.

**ORM.** `where("name", value)` có thể bind `value` an toàn nhưng `whereRaw(fragment)` có thể coi chuỗi là cú pháp SQL. Model phải phân biệt tham số cấu trúc và tham số dữ liệu, cả khi API có cùng kiểu `str`.

**Asynchronous API.** Dữ liệu từ callback hoặc message queue có thể chạy ở tác vụ khác. Nếu bộ phân tích không có summary cho callback, code flow có thể dừng tại lời gọi đăng ký handler.

**Serialization.** `json.loads`, `deserialize` và mapper thường **chuyển dạng** dữ liệu, không phải bước khử nguy cơ. Kết quả vẫn có thể chứa giá trị không tin cậy.

**API trả dữ liệu nhạy cảm.** Đối với rule về rò rỉ bí mật, bản ghi có nguồn dữ liệu bí mật từ `VaultClient.read_secret` hoặc `CustomerRepository.get_email` có thể được xem là *source* của dữ liệu nhạy cảm, còn `Telemetry.send` hay HTTP response công khai là *sink*. Đây là **mô hình dòng dữ liệu nhạy cảm**, không đồng nhất với dữ liệu không tin cậy của injection.

Việc mô hình hóa phải gắn với **vulnerability class**. Một API có thể là source cho quy tắc này, là sink cho quy tắc khác, hoặc chỉ là bước truyền dữ liệu.

## 7. CodeQL: mô hình API bằng data flow, taint tracking và model mở rộng

CodeQL sử dụng cơ sở dữ liệu mã nguồn và thư viện phân tích cho từng ngôn ngữ. Trong phân tích luồng dữ liệu, người viết query thường xác định **source**, **sink** và các luồng truyền dữ liệu cần theo dõi. Với thư viện riêng hoặc bên thứ ba mà bộ phân tích chưa có model, có thể mở rộng bằng các cơ chế được hỗ trợ như **query/library code** hoặc **model/data extensions** (tùy ngôn ngữ và phiên bản CodeQL).

### Bản đặc tả ngữ nghĩa trước khi viết CodeQL

Ví dụ mô tả **khái niệm**, không phải YAML/QL có thể chạy trực tiếp:

```text
MODEL A:
  namespace: acme.reporting.http
  method: ReportInput.read_keyword(request)
  data role: SOURCE
  output: return value
  threat: untrusted HTTP input

MODEL B:
  namespace: acme.reporting.db
  method: ReportSql.raw_execute(sql)
  data role: SINK
  input: argument 0
  threat: SQL injection

MODEL C:
  namespace: acme.reporting.text
  method: ReportText.normalize(value)
  data role: SUMMARY / TAINT STEP
  flow: argument 0 -> return value

MODEL D:
  namespace: acme.reporting.db
  method: ReportSql.execute_prepared(statement, params)
  data role: conditional
  note: validate SQL-text argument; bound values are not SQL syntax
```

Khi chuyển thành CodeQL, phải đối chiếu **tên package/type thật, phương thức, kiểu receiver và vị trí argument** với database. Cấu trúc QL API, định dạng model-as-data, tên extensible predicate và **kiểu rủi ro** có thể khác giữa các ngôn ngữ/phiên bản. Do đó, phần đặc tả ở trên cố ý không giả làm cú pháp CodeQL chạy được.

### Chọn cách mở rộng

| Cách | Phù hợp khi | Điểm cần thẩm định |
|---|---|---|
| Data/model extension do ngôn ngữ hỗ trợ | Muốn khai báo source/sink/summary cho thư viện theo giao diện được hỗ trợ | Schema và signature chính xác; pack chứa extension đã được load vào phân tích |
| Query QL tùy chỉnh | Cần mô hình điều kiện phức tạp, loại lỗi mới hoặc kết hợp data flow với control flow | Query có đủ source/sink, đúng dataflow library/API version và chạy được trên database |
| Đóng góp model cho thư viện dùng chung | Nhiều service sử dụng cùng một SDK/helper | Chủ sở hữu model, regression tests, review và quy trình cập nhật phiên bản |
| Test ứng dụng bổ sung | Rủi ro thuộc quyền truy cập hoặc nghiệp vụ khó biểu diễn thuần taint | Ca kiểm thử role/owner/state, bằng chứng runtime và phạm vi dữ liệu |

Một số thao tác mà query có thể cần mô hình bằng library-specific logic:

- **Additional taint step / summary:** dữ liệu từ `arg0` của `InputAdapter.rewrite` đi sang return.
- **Source access path:** dữ liệu đến từ field `payload.user_input` thay vì toàn bộ object.
- **Sink access path:** chỉ `statement` trong `execute_prepared` được kiểm tra như SQL text; danh sách `params` là dữ liệu được bind.
- **Barrier / sanitization:** hàm kiểm tra thực sự làm dữ liệu an toàn cho sink cụ thể; cần chứng minh không bỏ sót nhánh.
- **Framework hooks:** callback của queue/HTTP router hoặc dependency injection trả dữ liệu từ context mà query phải hiểu.

**Lưu ý về kết quả:** Một code flow trong báo cáo CodeQL giúp giải thích đường đi từ source tới sink, nhưng không chứng minh exploit chắc chắn xảy ra. Nếu thiếu đường đi, cần xem model và độ bao phủ database; không mặc định ứng dụng an toàn.

### Quy trình kiểm chứng model CodeQL

1. Chọn đúng language, tạo database phù hợp và ghi lại commit/source scope.
2. Xác minh những file chứa wrapper/API riêng đã nằm trong database.
3. Thêm model vào pack/query theo **schema mà phiên bản đang dùng hỗ trợ**.
4. Chạy query trên fixture có **đường đi nguy hiểm** và fixture có **parameter binding an toàn**.
5. Xem có code flow source → wrapper → sink đúng vị trí, đúng phương thức không.
6. Chạy regression khi đổi tên/signature API, tăng phiên bản thư viện hoặc thay query pack.

Một model không được load do đặt sai pack/schema có thể khiến job “chạy thành công nhưng không có thêm finding”. Kiểm chứng bằng fixture sẽ giúp nhận ra sai sót này.

## 8. Kiểm thử quy tắc với trường hợp dương tính và âm tính

**Unit test cho rule/model là bắt buộc về mặt kỹ thuật vận hành** nếu muốn mở rộng SAST đáng tin cậy. Chỉ chạy rule trên một repository rồi đếm số alert là không đủ, vì không biết nó có bỏ sót lỗi mục tiêu hoặc đánh dấu nhầm cách gọi an toàn hay không.

Ma trận fixture cho ví dụ `ReportInput` và `ReportSql`:

| ID | Mã / hành vi | Kỳ vọng | Mục tiêu |
|---|---|---|---|
| `TP-01` | `read_keyword` → ghép SQL → `raw_execute` | **Có cảnh báo** | Đường đi cơ bản |
| `TP-02` | Input → `normalize_keyword` → ghép SQL → `raw_execute` | **Có cảnh báo** nếu summary hỗ trợ | Không coi normalize là sanitizer |
| `TP-03` | Dữ liệu từ webhook → wrapper chuyển tiếp → raw SQL | **Có cảnh báo** sau khi thêm source tương ứng | Bao phủ nguồn khác HTTP |
| `TP-04` | Dữ liệu qua builder `where_raw` rồi thực thi | **Có cảnh báo** khi model builder đầy đủ | Truyền qua object state |
| `TN-01` | Keyword → prepared query với bound params | **Không cảnh báo SQL injection do value** | Phân biệt raw/bound query |
| `TN-02` | SQL text là literal tin cậy | **Không cảnh báo taint** | Không báo vì chỉ gọi sink |
| `TN-03` | Keyword chỉ dùng cho so sánh chuỗi không đưa đến SQL | **Không cảnh báo** | Không tạo sink giả |
| `TN-04` | Hàm cùng tên ở module không liên quan | **Không cảnh báo** | Giới hạn namespace |
| `EDGE-01` | SQL text động đi qua API có tên `execute_prepared` | **Phải được kiểm tra bằng rule khác hoặc model bổ sung** | Tránh cảm giác an toàn giả |

Một rule ở giai đoạn đầu có thể chỉ bao phủ `TP-01`, `TN-01` và `TN-02`. Các trường hợp `TP-03`, `TP-04` được bổ sung khi có model tương ứng; không gắn nhãn “pass” nếu chưa có khả năng theo luồng đó.

### Mẫu fixture minh họa

```python
def tp_01(request):
    value = ReportInput.read_keyword(request)
    sql = "SELECT * FROM reports WHERE title = '" + value + "'"
    return ReportSql.raw_execute(sql)  # ruleid: app-report-raw-sql-taint

def tn_01(request):
    value = ReportInput.read_keyword(request)
    return ReportSql.execute_prepared(
        "SELECT * FROM reports WHERE title = ?",
        [value],
    )  # ok: app-report-raw-sql-taint

def tn_02():
    return ReportSql.raw_execute("SELECT COUNT(*) FROM reports")  # ok: app-report-raw-sql-taint
```

Các comment `ruleid:` và `ok:` minh họa cách chú thích testcase của Semgrep; cần tuân theo định dạng mà phiên bản test runner đang dùng. Thông thường có thể chạy kiểm thử rule bằng lệnh:

```bash
semgrep --test --config rules/app-report-raw-sql.yml tests/rules/
```

Tùy phiên bản CLI, xác nhận lại cách đặt file rule và fixture theo hướng dẫn `semgrep --help` hoặc `semgrep --test --help`. **Không sử dụng kết quả “scan success” thay cho việc các ca `TP/TN` đạt kỳ vọng.**

### Đánh giá các sai lệch

**False positive:** Rule cho rằng `ReportSql.raw_execute` nguy hiểm nhưng implementation đã buộc mọi query phải là literal không sửa được, hoặc wrapper namespace trùng tên và không thực thi SQL. Xác minh triển khai, chỉnh pattern/signature và thêm fixture TN.

**False negative:** Đầu vào từ `EventInput.read_field` đi qua `TextAdapter.copy` đến `where_raw` nhưng model chỉ biết `ReportInput.read_keyword` và `raw_execute`. Bổ sung source/summary/sink có chứng cứ, thêm fixture TP và chạy lại.

**Needs verification:** Alert có code flow đáng ngờ nhưng query builder hoặc thư viện nguồn đóng chưa được hiểu đầy đủ. Gắn trạng thái chờ xác minh, nêu thông tin thiếu; không tự chuyển sang false positive.

**Accepted risk:** Nếu lỗi có thật nhưng tổ chức chấp nhận có thời hạn, giữ bằng chứng, người chịu trách nhiệm và ngày hết hạn. Không viết sanitizer chỉ để loại cảnh báo khỏi pipeline.

## 9. Những sai lầm mô hình hóa thường gây hậu quả lớn

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Đánh dấu mọi API có tên `sanitize` là sanitizer | Bỏ sót lỗi do sanitizer không phù hợp ngữ cảnh | Review implementation, scope theo threat kind, viết test trái ngữ cảnh |
| Mô hình toàn bộ wrapper là sink | Báo cả những tham số được bind hoặc không nguy hiểm | Chỉ rõ method, argument position và overload |
| Chỉ nhìn một phiên bản thư viện | Sau nâng SDK, signature thay đổi làm đứt flow | Gắn version với model và test regression sau nâng cấp |
| Không mô hình builder/state | Dữ liệu đi qua field, collection hoặc chain method bị mất | Bổ sung summary/propagator có test |
| Model source quá rộng | Tất cả giá trị hệ thống đều bị xem không tin cậy | Thu hẹp dữ liệu có thể do attacker điều khiển |
| Model source quá hẹp | Bỏ sót input từ webhook, queue hoặc file upload | Lập inventory entry points theo threat model |
| Mô hình hóa trực tiếp framework nhưng bỏ wrapper nội bộ | Rule cũ có thể không thấy source/sink sau khi refactor | Cập nhật model cùng thay đổi API |
| Chỉ dựa vào tổng số finding | Số alert tăng/giảm nhưng coverage không rõ | So đối chiếu TP/TN, file được phân tích và findings đã xác minh |
| Coi authorization helper là sanitizer phổ quát | Bỏ sót quyền theo đối tượng hoặc trạng thái nghiệp vụ | Kiểm thử role × owner × tenant × state ngoài taint rule |
| Không kiểm chứng build/code extraction | Database thiếu file chứa wrapper hoặc target thực tế | Xem log, source scope và target build trước khi đánh giá model |

Một vấn đề đặc biệt nguy hiểm là **mô hình quá lạc quan**: tự tuyên bố hàm an toàn khi chỉ biết tên hoặc tài liệu chung. Mô hình quá hẹp làm tăng false negative; mô hình quá rộng làm tăng false positive, khiến nhóm ngừng tin vào cảnh báo. Cả hai đều cần xử lý bằng **bằng chứng triển khai và test**.

## 10. Từ custom rule đến pipeline CI/CD

### Vòng đời quản lý model

Mỗi model nên có owner, phiên bản, lý do, phạm vi hỗ trợ, links tới implementation, test fixture và lịch sử thay đổi. Khi sửa một lớp bao:

1. Chủ sở hữu thư viện đổi contract/implementation và thông báo nhóm chịu trách nhiệm SAST.
2. Cập nhật model để phản ánh API mới, kể cả argument/return position.
3. Thêm hoặc cập nhật **positive/negative tests** cho mọi thay đổi bảo mật.
4. Chạy rule tests và scan thử trên codebase liên quan.
5. Review sự khác biệt trong kết quả: finding mới có phải lỗi thật, finding mất đi có phải do mất coverage?
6. Gộp phiên bản rule đã kiểm chứng và triển khai vào CI.

Một workflow tham khảo:

```mermaid
flowchart LR
    A["Thư viện / API đổi"] --> B["Review contract & taint model"]
    B --> C["Cập nhật source / sink / summary"]
    C --> D["Rule tests TP/TN"]
    D --> E{"Đạt?"}
    E -->|Chưa| C
    E -->|Đạt| F["Quét staging/repository"]
    F --> G["Triage + diff coverage"]
    G --> H["Đưa rule vào CI/CD"]
    H --> I["Theo dõi false positive / negative"]
    I --> B
```

### Tích hợp kiểm tra vào CI

**Ở pull request:** chạy unit test cho rule/model đã đổi, sau đó quét phần code liên quan hoặc toàn repository tùy chính sách. Duy trì quy tắc xử lý **finding mới có mức nghiêm trọng cao** sau triage và không cho lỗi cấu hình/analyzer bị nuốt thành scan sạch.

**Theo lịch hoặc trước release:** chạy cấu hình SAST sâu hơn (nếu công cụ hỗ trợ) trên codebase đầy đủ, bảo đảm CodeQL database đã gồm các module dùng wrapper quan trọng. Lưu **commit SHA, tool/engine version, rule/query pack, model version, extracted files và kết quả TP/TN**.

**Sau deploy staging:** chạy DAST (ví dụ ZAP) và các test nghiệp vụ. Đường đi SAST tìm được nên giúp chọn endpoint để kiểm tra; kết quả DAST có thể xác minh lỗ hổng đang biểu hiện, nhưng một lần quét không tìm ra lỗi không tự chứng minh model SAST đúng hoặc sai.

**Bảo mật pipeline:** các test cần dùng dữ liệu giả. Giới hạn quyền truy cập báo cáo chứa snippet mã nội bộ, request/response, token và secret; tránh đưa production credentials vào runner chạy code từ pull request không tin cậy.

### Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa thực tế |
|---|---|
| TP/TN pass rate theo model version | Model còn đáp ứng contract đã kiểm chứng không? |
| Số wrapper/API nhạy cảm có model và owner | Độ bao phủ API nội bộ theo inventory đã xác nhận |
| Tỷ lệ finding mới được xác minh | Đo chất lượng cảnh báo thay vì đếm tất cả |
| False positive sau triage | Nơi cần thu hẹp model hoặc cập nhật sanitizer đúng ngữ cảnh |
| Lỗi đã được tìm bằng DAST/review nhưng SAST bỏ sót | Dữ liệu đầu vào để cải thiện model hoặc bổ sung loại test khác |
| Số file/module bị bỏ qua bởi analyzer | Điều kiện cần để đánh giá độ bao phủ |
| Thời gian phản hồi và độ ổn định của pipeline | Quyết định rule nào chạy ở PR, rule nào chạy chuyên sâu |

Không đặt mục tiêu “0 finding” bằng cách tắt source/sink hay khai báo sanitizer rộng. Mục tiêu là **phát hiện đúng những đường đi có rủi ro và giải thích được bằng chứng**.

## 11. Bài thực hành: xây model cho API nội bộ mới

**Bối cảnh:** Nhóm phát triển thay thư viện database trực tiếp bằng lớp `AcmeDb`, đồng thời thêm một endpoint tìm báo cáo. API có ba phương thức:

```text
InputReader.from_query(request, name) -> str
AcmeDb.run_text(sql: str) -> rows
AcmeDb.run_params(sql: str, values: list) -> rows
```

Nhóm xác minh rằng `run_text` thực thi SQL text trực tiếp, `run_params` dùng parameter binding đúng driver. Một builder `FilterBuilder.add_raw(fragment)` có thể lưu fragment vào field rồi đến lúc `execute` mới chạy.

**Yêu cầu:**

1. Ghi hợp đồng model: `from_query` là source ở return; `run_text` là sink ở arg0; `add_raw` là bước truyền dữ liệu vào builder; `run_params` không được coi là raw sink đối với danh sách values. Cần đánh giá riêng SQL text của `run_params`.
2. Tạo rule Semgrep taint đơn giản cho đường đi `from_query → run_text` trên cùng handler. Cố gắng ràng buộc vào namespace/class phù hợp.
3. Viết ít nhất **hai ca TP** (input trực tiếp và input qua helper normalize) và **hai ca TN** (literal SQL và prepared binding).
4. Nếu rule không thấy luồng qua builder, mô tả summary/propagator còn thiếu; không tự thay nhãn “đã an toàn”.
5. Mô tả cách chuyển contract thành CodeQL model/data extension hoặc custom query phù hợp ngôn ngữ/phiên bản đang dùng, gồm package, method, argument positions và flow summary.
6. Đối chiếu với API chạy trên staging có dữ liệu giả; dùng ZAP quan sát request/response nhưng không thử active scan vượt phạm vi được cấp phép.
7. Đề xuất quality gate: rule/model test phải đạt, scan phải hoàn tất, lỗi mới đã xác minh được xử lý, ngoại lệ có hạn.

**Đáp án định hướng:** Taint không tin cậy xuất phát từ `InputReader.from_query`, đi qua phép ghép chuỗi và đến `AcmeDb.run_text`; đó là một luồng SQL injection đáng kiểm tra. Nếu mã gọi `AcmeDb.run_params("SELECT ... WHERE id = ?", [input])` và driver bind dữ liệu, không nên gắn cờ tương đương. Nếu `run_params` nhận chuỗi SQL ghép từ `input` ở tham số đầu tiên, cần một rule khác bắt trường hợp này. `FilterBuilder.add_raw` cần data-flow summary cho trạng thái builder nếu engine không tự suy ra.

### Câu hỏi tự kiểm tra

1. **Thư viện có hàm `clean(value)`; có thể đưa vào danh sách sanitizer chung không?** Không. Phải xác minh cách hàm biến đổi dữ liệu và nó có đáp ứng yêu cầu của sink, ngôn ngữ và ngữ cảnh hay không.
2. **Semgrep không báo query raw đi qua wrapper. Điều đó chứng minh query an toàn?** Không. Có thể source/sink/propagator chưa được model, rule không bao phủ file hoặc engine không theo đủ luồng.
3. **CodeQL hiển thị source → sink qua method riêng. Có cần kiểm tra implementation không?** Có. Cần xem wrapper thực thi điều gì, có binding, điều kiện guard hay đường đi khác làm thay đổi rủi ro không.
4. **Một API đọc secret từ vault là source của SQL injection hay source của rò rỉ dữ liệu?** Tùy threat model. Nó có thể là source của *sensitive data* cho rule exfiltration, không mặc định là input do attacker điều khiển.
5. **Sau nâng cấp thư viện, mọi alert từ API nội bộ biến mất. Nên coi là thành công?** Không. Cần chạy TP/TN tests, so source/extraction coverage và kiểm tra signature mới.
6. **Một helper kiểm tra quyền người dùng đã chạy trước SQL sink. Có thể bỏ rule injection?** Không. Authorization không tự ngăn việc nội suy dữ liệu vào cú pháp SQL.

## 12. Checklist trước khi phát hành custom model

- [ ] Đã xác định rủi ro mục tiêu, actor điều khiển dữ liệu và sink thực sự có thể gây tác động.
- [ ] Model có tên package/module, method, signature, argument/return positions và bằng chứng implementation.
- [ ] Đã phân biệt rõ source, sink, sanitizer đúng ngữ cảnh, propagator/summary và điều kiện nhánh.
- [ ] Không đánh dấu các helper normalize, escape không đúng ngữ cảnh, authenticate hoặc authorize là sanitizer phổ quát.
- [ ] Có testcase dương tính và âm tính, kể cả dữ liệu qua lớp bao và API sử dụng prepared statement.
- [ ] Kiểm tra rule/model được load, chạy trên đúng ngôn ngữ/engine và không mất coverage sau nâng phiên bản.
- [ ] Cảnh báo được triage theo source-to-sink evidence; false positive, false negative và accepted risk có nhãn riêng.
- [ ] CI phân biệt scanner lỗi với không có finding; báo cáo gắn tool version, rule/model version, commit và source scope.
- [ ] DAST và test nghiệp vụ được dùng để xác minh hành vi ứng dụng trong các trường hợp SAST không đủ ngữ cảnh.
- [ ] Có owner bảo trì và trigger cập nhật model khi thay API, wrapper hoặc dependency.

**Kết luận:** Mô hình thư viện và API riêng là cách “dạy” SAST nhận diện rủi ro trong kiến trúc thật của ứng dụng. Một model tốt diễn tả chính xác **dữ liệu đi từ đâu, qua đâu, đến đâu, và vì sao một thao tác cụ thể an toàn hoặc nguy hiểm**. Với Semgrep, có thể bắt đầu từ rule taint cho wrapper rõ ràng; với CodeQL, mô hình luồng dữ liệu và data extensions có thể mở rộng cách phân tích sâu hơn theo ngôn ngữ. Chất lượng được chứng minh bằng fixture và triage, không phải bằng việc số lượng alert tăng hay giảm.
