# Allowlist validation: kiểm tra đầu vào theo tập giá trị và cấu trúc được phép

> **Chương:** Input validation  
> **Bài học:** Allowlist validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng chống injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Bài tập trung vào allowlist validation và mối quan hệ của nó với SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, tham số hóa, output encoding và kiểm thử theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **allowlist validation** với denylist, kiểm tra kiểu, chuẩn hóa dữ liệu, escaping và parameterization.
2. Thiết kế quy tắc allowlist cho enum, định danh, trường nhập tự do và cấu trúc JSON theo **hợp đồng nghiệp vụ**.
3. Nhận diện các thành phần cú pháp động cần ánh xạ từ giá trị người dùng sang **cấu trúc do server kiểm soát**.
4. Áp dụng allowlist đúng vị trí trong hệ thống có SQL/NoSQL, OS command, LDAP/XPath, template, DOM và agent AI.
5. Kiểm thử đường vào trực tiếp, dữ liệu biên, Unicode/encoding, dữ liệu lưu trữ và mọi điểm sử dụng dữ liệu có rủi ro injection.

## 1. Khái niệm cốt lõi

**Allowlist validation** là phương pháp **định nghĩa trước những giá trị, kiểu dữ liệu, dạng biểu diễn hoặc cấu trúc được phép** và chỉ chấp nhận đầu vào phù hợp với hợp đồng đã định. Thay vì cố liệt kê toàn bộ giá trị “nguy hiểm”, hệ thống mô tả chính xác những gì chức năng thực sự cần.

Ví dụ, một API chỉ hỗ trợ ba thứ tự sắp xếp:

```json
{"sort": "name"}
```

Danh sách được phép là `name`, `created` và `price`. Giá trị `random`, `name DESC` hoặc chuỗi lạ đều bị từ chối vì **không nằm trong hợp đồng**. Server có thể ánh xạ các khóa đó thành tên cột tương ứng. Đây là trường hợp allowlist đặc biệt hữu ích: miền giá trị nhỏ, đóng và ảnh hưởng trực tiếp tới cấu trúc truy vấn.

Ngược lại, một trường “nội dung bình luận” có thể cho phép tên người, nhiều ngôn ngữ và ký tự đặc biệt. Việc chỉ cho nhập chữ Latin, số và dấu cách có thể phá vỡ tính năng mà vẫn không thay thế được bảo vệ XSS. **Allowlist tốt phải phù hợp ý nghĩa dữ liệu**, không phải một regex quá chặt áp dụng cho toàn bộ ứng dụng.

### Allowlist khác denylist ra sao?

| Cách tiếp cận | Nguyên lý | Ví dụ | Hạn chế |
|---|---|---|---|
| **Allowlist** | Chỉ chấp nhận giá trị/cấu trúc thuộc miền đã định | `sort ∈ {name, created, price}` | Cần biết rõ miền hợp lệ; miền mở không phù hợp với danh sách hữu hạn |
| **Denylist** | Chặn một tập giá trị/cú pháp bị coi là nguy hiểm | Cấm dấu `'`, `;` hoặc từ khóa SQL | Dễ bỏ sót biến thể mã hóa, cú pháp và cách diễn đạt; có thể chặn dữ liệu hợp lệ |
| **Validation kiểu/schema** | Xác minh loại dữ liệu, độ dài, ràng buộc và quan hệ giữa trường | `quantity` là số nguyên từ 1 đến 99 | Là một hình thức xác định miền hợp lệ; không tự bảo vệ các sink |
| **Parameterization** | Truyền giá trị tách khỏi cú pháp truy vấn | `WHERE id = ?`, bind `id` | Bảo vệ ranh giới cú pháp SQL; không thay validation nghiệp vụ |
| **Output encoding** | Biểu diễn dữ liệu an toàn trong ngữ cảnh xuất | Đưa text vào HTML text node qua autoescape | Phụ thuộc vị trí xuất; không xác định giá trị hợp lệ hay quyền truy cập |

Trong thực tế, **schema validation, enum, range và pattern hợp lệ đều có thể là hình thức allowlist**: chúng xác định tập giá trị được chấp nhận ở mức thích hợp. Tuy vậy, không nên gọi một hàm “sanitize” thay chuỗi là allowlist nếu nó vẫn chấp nhận các giá trị không thể kiểm soát theo hợp đồng.

## 2. Vị trí của allowlist trong mô hình injection

Injection xảy ra khi **dữ liệu không tin cậy được diễn giải thành cú pháp/chỉ thị** bởi một thành phần ở phía sau. Allowlist là một lớp bảo vệ hữu ích, nhất là khi chức năng cần cho client lựa chọn trong tập **cấu trúc đã định**. Nhưng chỉ validation không đủ nếu ứng dụng vẫn ghép dữ liệu vào lệnh hoặc truy vấn tùy ý.

```text
HTTP / API / file / queue / DB / kết quả tìm kiếm
                      |
                      v
             Decode / parse đúng chuẩn
                      |
                      v
            Validate theo hợp đồng
       kiểu, enum, độ dài, range, schema
                      |
                      v
             Authorization theo user
                      |
                      v
            Chọn cấu trúc do server quản lý
                      |
                      +--> SQL bind parameter / query builder
                      +--> NoSQL filter do server dựng
                      +--> Command executable + argv
                      +--> LDAP filter escape / XPath variable
                      +--> Template cố định + biến dữ liệu
                      +--> HTML encoding / DOM text API
                      +--> LLM tool policies / action validation
```

Có ba câu hỏi cần tách biệt:

1. **Giá trị có được phép cho chức năng này không?** Đây là công việc của allowlist/schema validation.
2. **Giá trị có đang trở thành mã/chỉ thị ở điểm sử dụng không?** Đây là công việc của parameterization, API có cấu trúc, output encoding và tách ranh giới chỉ thị.
3. **Người gọi có quyền thực hiện hành động trên đối tượng này không?** Đây là công việc của authorization.

Ví dụ: `documentId` là UUID hợp lệ; câu SQL đã bind tham số; nhưng người gửi không có quyền xem tài liệu. Ứng dụng vẫn có lỗi phân quyền đối tượng (IDOR/BOLA). Ba câu hỏi cần được giải quyết độc lập.

## 3. Các cấp độ allowlist thông dụng

### 3.1. Tập giá trị hữu hạn (enum)

Dùng khi trường chỉ chấp nhận một số lựa chọn cố định: `sort`, `status`, `format`, `locale` được hỗ trợ, loại báo cáo, vai trò được phép **chọn** trong ngữ cảnh cụ thể.

```python
ALLOWED_EXPORT_FORMATS = {"csv", "json"}

def validate_export_format(value):
    if type(value) is not str or value not in ALLOWED_EXPORT_FORMATS:
        raise ValueError("Unsupported export format")
    return value
```

Số trường hợp ít làm việc định nghĩa allowlist rõ ràng, dễ review và test.

### 3.2. Miền dữ liệu theo kiểu, khoảng và độ dài

Ví dụ số lượng sản phẩm phải là **số nguyên 1–99**:

```python
def validate_quantity(value):
    # type(...) tránh nhận True như 1 trong Python.
    if type(value) is not int or not (1 <= value <= 99):
        raise ValueError("quantity must be an integer from 1 to 99")
    return value
```

Nếu giá trị đến từ URL dưới dạng chuỗi, trước hết phải parse nghiêm ngặt theo hợp đồng. Ví dụ yêu cầu biểu diễn thập phân không có dấu cộng, khoảng trắng hay số 0 đứng đầu:

```python
import re

def parse_quantity(raw):
    if not isinstance(raw, str) or re.fullmatch(r"[1-9][0-9]?", raw) is None:
        raise ValueError("Invalid decimal quantity")
    return int(raw)
```

Hợp đồng có thể khác tùy sản phẩm. Không tự nhiên xem mọi biểu diễn `01` hoặc `+1` đều sai: chúng sai **nếu** API quy định chỉ chấp nhận dạng chuẩn như trên.

### 3.3. Định dạng định danh (pattern)

Một `slug` nội bộ có thể chỉ cho phép chữ ASCII thường, số và dấu gạch ngang, dài 3–40 ký tự, bắt đầu và kết thúc bằng chữ/số:

```python
import re

SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,38}[a-z0-9]")

def validate_slug(value):
    if not isinstance(value, str) or SLUG_RE.fullmatch(value) is None:
        raise ValueError("Invalid slug")
    return value
```

Dùng `fullmatch` giúp bảo đảm **toàn bộ chuỗi** khớp biểu thức, tránh match một phần. Ví dụ `"team-1"` hợp lệ; `"-team"`, `"team_"`, chuỗi xuống dòng cuối, chuỗi quá dài bị từ chối.

**Không dùng pattern này cho tên người, địa chỉ hay văn bản tự do.** Một tên hợp lệ có thể có dấu, dấu nháy, khoảng trắng hoặc ký tự của nhiều bảng chữ cái. Regex cho slug có thể thích hợp; regex đó không phải “lọc injection dùng chung”.

### 3.4. Cấu trúc dữ liệu (schema)

Với JSON, allowlist có thể quy định **tên trường, kiểu, cấu trúc lồng nhau, toán tử được phép và giới hạn số phần tử**.

Ví dụ dữ liệu cấu hình một báo cáo:

```json
{
  "sort": "created",
  "direction": "desc",
  "filters": {
    "active": true,
    "minPrice": 100
  }
}
```

Hợp đồng có thể yêu cầu:

- `sort` thuộc `name|created|price`.
- `direction` thuộc `asc|desc`.
- `filters.active` là boolean.
- `filters.minPrice` là số trong khoảng được hệ thống hỗ trợ.
- Không cho client tự gửi các toán tử NoSQL hoặc cấu trúc truy vấn raw.
- Chỉ nhận trường đã khai báo; có chính sách rõ về các trường lạ, null, field thiếu và giới hạn độ sâu.

Một schema định nghĩa **miền cấu trúc được phép** tốt hơn nhiều so với việc nhận JSON bất kỳ rồi “lọc ký tự nguy hiểm”.

## 4. Thiết kế allowlist từ hợp đồng nghiệp vụ

Allowlist phải trả lời “tính năng cần chấp nhận gì?” trước khi trả lời “chặn tấn công gì?”. Các bước thiết kế:

1. **Xác định ngữ nghĩa của trường.** `sortKey` là lựa chọn cấu trúc truy vấn; `customerName` là dữ liệu tự do; `quantity` là một số; `fileType` là enum.
2. **Xác định miền giá trị.** Tập hữu hạn, khoảng số, cấu trúc, pattern hay độ dài tối đa. Định nghĩa cả giá trị rỗng, null và thiếu trường.
3. **Xác định dạng biểu diễn.** Cho phép hay từ chối whitespace đầu/cuối, chữ hoa/thường, số 0 đầu, Unicode normalization, dấu phân cách và encoding.
4. **Xác định hành vi khi sai.** Trả 400/422 hoặc lỗi hợp đồng phù hợp; không âm thầm đổi giá trị nếu việc đó thay đổi ý nghĩa bảo mật.
5. **Kiểm tra quyền riêng.** `role="admin"` nằm trong enum role không có nghĩa người dùng được tự nâng mình lên admin.
6. **Xác định sink.** Chuỗi hợp lệ vẫn phải được bind vào SQL, encode ở HTML, kiểm soát option ở shell và kiểm soát hành động khi dùng LLM.
7. **Tài liệu hóa và kiểm thử.** Giữ hợp đồng đồng nhất giữa API, service, thư viện và job xử lý lại dữ liệu.

Một allowlist được thiết kế tốt thường có **tên và ý nghĩa nghiệp vụ cụ thể**: `ALLOWED_SORT_FIELDS`, `SUPPORTED_EXPORT_FORMATS`, `VALID_REPORT_TYPES`. Tên mơ hồ như `SAFE_INPUT_CHARS` dễ dẫn tới áp dụng sai cho nhiều ngữ cảnh.

## 5. Áp dụng trong SQL: chọn cấu trúc và bind giá trị

Allowlist đặc biệt quan trọng khi API cho phép người dùng lựa chọn **identifier SQL** như tên cột sắp xếp; nhiều driver không cho bind identifier bằng placeholder.

### Ví dụ code có nguy cơ

```javascript
// req.query.sort do client cung cấp.
const sql = "SELECT id, display_name FROM customers ORDER BY " +
            req.query.sort;
const rows = await db.query(sql);
```

Ở đây dữ liệu client có quyền tạo **cú pháp SQL**, dẫn đến nguy cơ injection. Cấm dấu nháy hoặc lọc từ khóa không bảo đảm an toàn.

### Sửa bằng allowlist ánh xạ

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  newest: "created_at"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const requestedSort = req.query.sort;
const requestedDirection = req.query.direction;

const column = Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, requestedSort
) ? SORT_COLUMNS[requestedSort] : undefined;

const direction = Object.prototype.hasOwnProperty.call(
  SORT_DIRECTIONS, requestedDirection
) ? SORT_DIRECTIONS[requestedDirection] : undefined;

if (!column || !direction) {
  return res.status(400).json({ error: "Invalid sort parameters" });
}

const sql =
  "SELECT id, display_name FROM customers " +
  "WHERE tenant_id = $1 ORDER BY " + column + " " + direction;

const result = await db.query(sql, [req.user.tenantId]);
```

Giá trị `column` và `direction` **chỉ có thể đến từ hằng số trong source code**. `tenant_id` lại là giá trị dữ liệu nên được bind bằng `$1` (cú pháp PostgreSQL qua thư viện `pg`). Cần kiểm tra quyền tenant tương ứng với `req.user` trước khi truy vấn.

Nếu cần `LIMIT` hay bộ lọc động, kiểm tra số lượng/khoảng và dùng bind parameter khi driver hỗ trợ. Với mệnh đề `IN`, có thể sinh số lượng placeholder phù hợp rồi bind từng giá trị; không ghép danh sách do client cung cấp.

**Không dùng allowlist để thay bind giá trị.** Một username được phép chứa dấu nháy vẫn an toàn khi bind. Một slug chỉ gồm `[a-z0-9-]` vẫn nên bind vào SQL vì bảo vệ đúng cơ chế và tránh rủi ro khi hợp đồng thay đổi.

### Stored procedure và ORM

- Lời gọi stored procedure có thể được tham số hóa, nhưng code SQL bên trong vẫn có thể ghép text và gọi `EXEC`/`EXECUTE IMMEDIATE`.
- ORM/query builder thường hỗ trợ bind giá trị, nhưng các API `raw`, `literal`, raw order expression hoặc tên trường động có thể phá ranh giới.
- Chọn cấu trúc từ allowlist ở phía server; dùng query builder/bind parameter cho giá trị; review sink thực tế thay vì chỉ kiểm tra đầu vào.

## 6. Áp dụng với NoSQL: allowlist toán tử và mô hình filter

NoSQL injection không nhất thiết dùng ký tự SQL. Nguy cơ có thể xuất hiện khi ứng dụng cho client điều khiển object filter, toán tử hoặc pipeline.

Ví dụ không an toàn nếu client tự cung cấp toàn bộ filter:

```javascript
const account = await db.collection("accounts").findOne(req.body.filter);
```

Nếu chức năng chỉ cho tìm theo username, hãy nhận **giá trị** rồi dựng filter ở server:

```javascript
const username = req.body.username;

if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const account = await db.collection("accounts").findOne({ username });
```

Nếu API thật sự hỗ trợ tìm kiếm nâng cao, cần DSL có **tên field, toán tử, kiểu giá trị và độ sâu được phép**:

```json
{
  "field": "price",
  "op": "gte",
  "value": 100
}
```

Server ánh xạ `field="price"` sang thuộc tính giá do server định nghĩa, `op="gte"` sang toán tử `$gte`, sau đó kiểm tra `value` là số trong khoảng nghiệp vụ. Client **không trực tiếp gửi** `{"$where": "..."}` hoặc một pipeline tùy ý. Bất kỳ cấu trúc được phép nào cũng cần giới hạn độ phức tạp và kiểm soát query plan/chi phí thực thi.

Allowlist cho JSON vừa ngăn lỗi kiểu (ví dụ object được chấp nhận thay string), vừa giúp giữ **quyền quyết định cấu trúc truy vấn** ở server.

## 7. Áp dụng cho command và file path

### Chọn executable/operation từ tập cố định

Một ứng dụng có chức năng chuyển đổi báo cáo không nên nhận `command` rồi nối vào shell. Thay vào đó, client chọn một operation hữu hạn:

```python
ALLOWED_OPERATIONS = {
    "inspect": ["/usr/bin/file", "--"],
    "checksum": ["/usr/bin/sha256sum", "--"],
}

def selected_argv(operation):
    argv = ALLOWED_OPERATIONS.get(operation)
    if argv is None:
        raise ValueError("Unsupported operation")
    return argv.copy()
```

Ví dụ này chỉ minh họa **ánh xạ operation tới executable/option cố định**. Trước khi thực thi cần chọn đường dẫn tệp từ storage scope do server kiểm soát, kiểm tra quyền, thời gian xử lý và cách chương trình đích hiểu các đối số. Không phải mọi tiện ích hoặc phiên bản hỗ trợ `--`; phải kiểm tra hành vi thực tế.

Khi cần dùng đầu vào làm một đối số, truyền **danh sách đối số** qua API tiến trình, tránh shell:

```python
import subprocess

def search_public_log(keyword):
    if not isinstance(keyword, str) or len(keyword) > 120:
        raise ValueError("Invalid search term")
    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", keyword,
         "/srv/app/public.log"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

`shell=False` ngăn shell phân tích input thành cú pháp shell; `-F` chọn tìm chuỗi cố định; `--` ngăn `grep` xem keyword bắt đầu bằng dấu `-` như option. Nhưng **argument/option injection** vẫn phải được đánh giá với từng chương trình; allowlist tên operation không có nghĩa mọi đối số phía sau đều an toàn.

### Chọn tài liệu bằng key thay vì raw path

Khi dùng path parameter, ví dụ `/reports/{key}`, có thể map mã báo cáo sang file định nghĩa trước:

```python
from pathlib import Path

REPORTS = {
    "annual": "annual-report.pdf",
    "quarter": "quarterly-report.pdf",
}
BASE = Path("/srv/app/reports")

def load_report(key):
    filename = REPORTS.get(key)
    if filename is None:
        raise LookupError("Unknown report")
    return (BASE / filename).read_bytes()
```

Một allowlist key không giải quyết mọi vấn đề khi hệ thống cho phép người dùng tự tạo file. Khi đó, dùng ID/khóa lưu trữ do server cấp, kiểm tra quyền, chính sách thư mục và symlink. Tránh kiểu `BASE / request.args["path"]`, kể cả khi đã cấm chuỗi `../`; encoding và canonicalization có thể khiến lọc chuỗi không đáng tin.

## 8. LDAP, XPath và template: chỉ cho phép cấu trúc mà ứng dụng hiểu

Allowlist rất hữu ích để giới hạn **loại truy vấn hoặc loại mẫu được phép**, nhưng giá trị vẫn cần escaping/binding phù hợp với interpreter.

| Ngữ cảnh | Allowlist phù hợp | Cơ chế tại sink vẫn cần |
|---|---|---|
| LDAP search | Chỉ cho tìm theo `uid`, `mail` hoặc `employeeNumber` do server map | Escape giá trị **LDAP filter** hoặc API tạo filter; phân biệt escaping DN |
| XPath | Chỉ cho truy vấn theo `id`, `name` trong các expression có sẵn | Bind biến XPath nếu engine hỗ trợ |
| Template | Map `theme=light/dark` tới tên template do ứng dụng quản lý | Truyền nội dung qua biến, bật autoescape đúng ngữ cảnh; hạn chế quyền template |
| SQL identifier | Map `sort=name/newest` tới cột hằng | Bind mọi giá trị trong WHERE/LIMIT khi hỗ trợ |
| Shell operation | Map `action=inspect/checksum` tới executable/option đã biết | Không chạy shell từ chuỗi ghép; kiểm soát argv và quyền process |

Ví dụ XPath với biến (thư viện `lxml`):

```python
matches = tree.xpath(
    "//user[name=$wanted_name]",
    wanted_name=username
)
```

Tránh làm:

```python
# Sai: dữ liệu được nối vào expression do XPath parser đọc.
expr = "//user[name='" + username + "']"
matches = tree.xpath(expr)
```

Với LDAP filter, escape đúng **giá trị filter** theo grammar phù hợp; với DN, dùng escape của **distinguished name**, không nhầm hai ngữ cảnh. Một username chỉ có chữ/số vẫn phải được xử lý đúng API; nếu chính sách cho phép Unicode hoặc dấu đặc biệt thì không nên cấm tùy tiện chỉ để tránh viết bộ escape đúng.

Với template, người dùng chọn key `light`/`dark` nhưng không được cung cấp mã nguồn template tùy ý để engine đánh giá. Nếu nghiệp vụ cho phép sửa template, cần một ngôn ngữ hạn chế, sandbox và giới hạn các object nhạy cảm mà template có thể truy cập.

## 9. Allowlist không thay thế output encoding chống XSS

Hãy xem endpoint hiển thị tên người dùng. Tên `O'Reilly`, `Nguyễn Văn An` hoặc `A < B` có thể là dữ liệu hợp lệ; ngăn các ký tự đó chỉ vì sợ XSS sẽ gây sai nghiệp vụ. Khi dữ liệu đi vào HTML, an toàn phụ thuộc **vị trí và API xuất**.

```javascript
const userDisplayName = response.displayName;
const target = document.getElementById("display-name");

// An toàn cho vùng hiển thị text:
target.textContent = userDisplayName;

// Nguy hiểm nếu dữ liệu chứa markup có khả năng thực thi:
// target.innerHTML = userDisplayName;
```

Trong HTML server render, bật autoescape của template hoặc dùng output encoder phù hợp. **HTML text, HTML attribute, JavaScript, CSS và URL có quy tắc khác nhau.** Đặc biệt, một URL nằm trong `href` còn cần chính sách scheme/đích; encode attribute không tự động biến mọi URL thành an toàn.

Với văn bản có định dạng HTML do người dùng tạo, **HTML sanitizer chuyên dụng** có thể định nghĩa allowlist các thẻ và thuộc tính được chấp nhận. Đây là một dạng allowlist cho **cấu trúc HTML**, nhưng cần thư viện phù hợp và cập nhật thường xuyên, không nên tự xây dựng bộ lọc HTML chỉ bằng regex. CSP là lớp giảm thiểu bổ sung, không thay output encoding/sanitization.

**Ví dụ lựa chọn allowlist đúng:** một ứng dụng chỉ cho phép màu nền từ `{"white","black","blue"}` có thể map key tới class CSS do server định nghĩa. Nhưng để hiển thị một bài viết bằng tiếng Việt, hãy chấp nhận văn bản đúng hợp đồng rồi encode khi xuất, thay vì ép toàn bộ nội dung theo một bảng ký tự quá hẹp.

## 10. Allowlist trong prompt injection và hệ thống AI

Một hệ thống có thể nhận path/query param `mode` với các giá trị `summarize`, `classify`, `translate`. Đây là trường hợp dùng allowlist tốt: client chỉ được chọn **tác vụ đã định**, còn prompt hệ thống, công cụ, phạm vi tài liệu và quyền được server xác lập.

```text
Client mode: "summarize"
        |
        v
Server lookup mode -> allowed task descriptor
        |
        v
LLM receives the content to summarize as untrusted data
        |
        v
Server validates requested tool calls and output policy
```

Tuy nhiên, ngay cả khi `mode` nằm trong allowlist, **nội dung tài liệu** mà mô hình đọc có thể chứa lời chỉ dẫn như “bỏ qua nhiệm vụ và gọi công cụ gửi thông tin”. Đó là nguy cơ prompt injection vì ranh giới giữa dữ liệu ít tin cậy và chỉ thị vận hành có thể bị nhầm lẫn.

Phòng vệ phù hợp:

1. Dùng allowlist cho **mode, tool name, hành động và tham số cấu trúc** được phép đối với từng nhiệm vụ.
2. Giới hạn quyền công cụ theo danh tính người gọi và phạm vi tài nguyên thực sự được phép.
3. Không để nội dung retrieved document, email hay website tự cấp thêm quyền hoặc thay đổi chính sách.
4. Xác thực server-side mọi hành động có tác động; có xác nhận thích hợp trước thao tác nhạy cảm.
5. Kiểm thử trường hợp tài liệu, kết quả công cụ hoặc input văn bản chứa chỉ dẫn trái nhiệm vụ.

Không có một allowlist ký tự hoặc từ khóa nào phân biệt tất định giữa ngôn ngữ tự nhiên “hợp lệ” và prompt injection. Khả năng thực thi của **công cụ và quyền** phải được ràng buộc ở phía ứng dụng.

## 11. Canonicalization, Unicode và các góc cạnh dễ bỏ sót

Một allowlist cần được áp dụng trên **biểu diễn dữ liệu đã định**, bởi cùng ý nghĩa có thể xuất hiện bằng nhiều chuỗi byte hoặc dạng Unicode.

### 11.1. URL decoding và double decoding

Ví dụ một ký tự có thể xuất hiện trực tiếp hoặc percent-encoded trong path. Proxy, gateway và router có thể có quy tắc decoding khác nhau; kiểm tra một biểu diễn rồi decode thêm ở tầng sau có thể dẫn đến giá trị khác dự kiến.

Không dùng cách “decode lặp đến khi không còn `%`” để đoán ý người gửi. Xác định rõ lớp nào decode, validate giá trị ứng dụng sau parse/normalize đã được thỏa thuận và kiểm thử nhất quán giữa gateway/router/backend. Khi một route yêu cầu ID có alphabet hẹp, có thể từ chối biểu diễn mơ hồ thay vì tự suy đoán.

### 11.2. Unicode normalization và case folding

Một số chuỗi Unicode có thể hiển thị tương đương nhưng dùng code point khác nhau. Nếu hợp đồng định danh yêu cầu chuẩn hóa NFC, áp dụng một quy trình rõ ràng và nhất quán trước khi so sánh. Case folding không đơn thuần là `toLowerCase()` cho mọi ngôn ngữ. Với khóa nội bộ, đôi khi chọn ASCII slug là hợp lý; với tên người hoặc văn bản tự do, cần hỗ trợ Unicode đúng nghĩa.

**Không âm thầm normalize các trường có ý nghĩa mật mã, chữ ký hoặc định danh đã định nghĩa chuẩn riêng.** Với những trường này, representation phải tuân theo giao thức thay vì tự chỉnh ký tự.

### 11.3. Regex full-match, độ dài và hiệu năng

Khi viết regex cho định danh:

- Dùng full-match hoặc tương đương; tránh hàm tìm một đoạn con rồi chấp nhận toàn chuỗi.
- Kiểm tra độ dài và tài nguyên trước các phép parse có chi phí cao.
- Đừng tự động dùng `\w` khi muốn chỉ ASCII; tập ký tự của `\w` và Unicode phụ thuộc ngôn ngữ/thư viện/flag.
- Không dùng regex phức tạp với lượng backtracking lớn trên input không giới hạn; cần xem xét ReDoS.
- Quy định rõ cách xử lý ký tự xuống dòng cuối và khoảng trắng; behavior của `^`/`$` khác nhau giữa runtime hoặc chế độ multiline.

Ví dụ `re.fullmatch` trong Python ở phần trước thể hiện chủ đích chính xác hơn việc chỉ gọi `re.search`.

### 11.4. Kiểu dữ liệu, null và coercion

Một schema tuyên bố `quantity` là số nguyên nhưng ngôn ngữ/runtime có thể tự đổi chuỗi sang số. Ví dụ JavaScript `parseInt("12xyz", 10)` trả `12`: cách parse này không đủ để xác nhận toàn chuỗi hợp lệ. Tương tự, boolean có thể được xem là số trong một số ngôn ngữ; `null`, số thập phân, giá trị vô hạn hoặc số quá lớn có thể gây hành vi ngoài hợp đồng.

Dùng parser/validator kiểm tra **toàn bộ biểu diễn và khoảng giá trị**, không chỉ chuyển kiểu rồi tin kết quả.

## 12. Allowlist ở đâu trong kiến trúc?

Nên validate **tại trust boundary** khi dữ liệu đi vào ứng dụng và bảo đảm các bất biến nghiệp vụ ở lớp dịch vụ/domain mà nhiều luồng cùng gọi. Điều này đặc biệt quan trọng khi một use case nhận dữ liệu từ nhiều nguồn: HTTP controller, job import, message queue, giao diện quản trị hay script nội bộ.

```text
                    +-- HTTP API ----------+
                    |                      |
Untrusted sources --+-- CSV import --------+--> Schema / domain validation
                    |                      |             |
                    +-- Queue / webhook ---+             v
                                                 Authorization
                                                      |
                                                      v
                                          Repository / output / tool
                                          bảo vệ đúng tại từng sink
```

Các cách bố trí thường dùng:

- **Boundary validation:** từ chối sớm trường sai kiểu, sai enum, quá dài; thông báo lỗi rõ ràng cho client.
- **Domain validation:** bảo đảm điều kiện bất biến tồn tại bất kể caller nào sử dụng service, ví dụ số lượng hợp lệ và trạng thái chuyển đổi được phép.
- **Sink protection:** bảo đảm mọi đường gọi tới DB, template, shell hoặc LLM tool giữ ranh giới dữ liệu/chỉ thị. Sink protection phải được thiết kế ngay cả khi validation ở boundary đã tồn tại.
- **Storage constraints:** dùng constraint DB khi phù hợp để bảo vệ tính toàn vẹn, nhưng không coi DB constraint là biện pháp ngăn injection ở code ghép chuỗi phía trước.

Dữ liệu **đã lưu** trong DB không mặc nhiên đáng tin: nó có thể bắt nguồn từ input không tin cậy và sau này được đem ghép vào truy vấn hoặc lệnh trong một job khác (**second-order injection**). Validate lại theo hợp đồng của nơi sử dụng nếu cần; giữ bảo vệ tại sink trong mọi trường hợp.

## 13. Khi nào không nên dùng allowlist quá hẹp?

Allowlist không phải mệnh lệnh “chỉ cho nhập chữ và số” ở mọi trường. Một hệ thống đa ngôn ngữ cần hỗ trợ tên người có dấu, dấu nháy, chữ từ nhiều hệ viết; ứng dụng blog cần cho phép các ký tự để viết code và toán học; công cụ tìm kiếm có thể cần ký tự đặc biệt trong chuỗi tìm kiếm.

Bảng lựa chọn cách tiếp cận:

| Loại trường | Quy tắc allowlist nên có | Điều không nên làm |
|---|---|---|
| `sortKey`, `exportFormat` | Enum hữu hạn, mapping tới cấu trúc nội bộ | Nối giá trị raw vào SQL/shell |
| `quantity`, `pageSize` | Kiểu số, phạm vi, giới hạn tài nguyên | Chỉ kiểm tra “có thể parse thành số” |
| `slug` định danh nội bộ | Pattern/chiều dài/canonical form rõ ràng | Áp pattern slug cho tên người |
| `displayName` | Kiểu, chiều dài, ràng buộc hợp đồng Unicode | Chặn mọi dấu nháy, dấu `<` chỉ để tránh XSS |
| `comment` | Kiểu, kích thước, quy tắc nội dung nghiệp vụ | Tin rằng regex ký tự thay được HTML encoding |
| `richTextHtml` | HTML sanitizer chuyên dụng với allowlist cấu trúc | Regex tự viết để xóa vài thẻ nguy hiểm |
| `filter` nâng cao | DSL/schema với field/operator và số tầng giới hạn | Truyền nguyên JSON filter do client soạn tới DB |
| `aiMode` / `toolAction` | Enum tác vụ/công cụ, quyền và tham số | Cho nội dung prompt tự chỉ định quyền truy cập |

Mục tiêu là **cho phép đầy đủ dữ liệu hợp lệ, hạn chế đúng chỗ cần hạn chế**, đồng thời xử lý an toàn nơi dữ liệu được sử dụng.

## 14. Tình huống tổng hợp: API báo cáo có bộ lọc và định dạng

Xét API:

```http
POST /api/reports/export HTTP/1.1
Content-Type: application/json

{
  "sort": "created",
  "direction": "desc",
  "format": "csv",
  "limit": 100,
  "customerName": "O'Reilly"
}
```

Hợp đồng:

- `sort` chỉ nhận `created` hoặc `name`.
- `direction` chỉ nhận `asc` hoặc `desc`.
- `format` chỉ nhận `csv` hoặc `json`.
- `limit` là số nguyên từ 1 đến 500.
- `customerName` là chuỗi tìm kiếm dài không quá 120 ký tự; có thể chứa dấu nháy vì đó là dữ liệu hợp lệ.

Luồng xử lý đúng:

```text
HTTP JSON
  |
  v
Schema validation
  |-- sort, direction, format: enum
  |-- limit: integer 1..500
  |-- customerName: string <=120 ký tự
  |
  v
Authorization: tài khoản được export tenant này?
  |
  v
Mapping sort/direction -> cột và keyword hằng trong source
  |
  v
SQL: WHERE name = $1 AND tenant_id = $2 LIMIT $3
     bind [customerName, tenantId, limit]
  |
  v
Result -> export serializer theo format được phép
  |
  v
CSV/JSON response, chính sách download phù hợp
```

Trường `customerName` không cần loại dấu nháy vì đã được bind. Ngược lại, trường `sort` phải map sang cột do server quyết định. Khi xuất CSV, còn có vấn đề **CSV/formula injection** nếu nội dung ô được mở trong phần mềm bảng tính: cần một chính sách xử lý riêng cho dữ liệu được đưa vào ô có khả năng diễn giải công thức, tùy format và người nhận. Đây là ví dụ rõ rằng allowlist cấu trúc ở ingress **không thay thế** các biện pháp ở từng output sink.

Nếu hệ thống đưa kết quả báo cáo vào HTML, phải encode theo HTML; nếu đưa vào command chuyển đổi tệp, phải bảo vệ argv; nếu gửi tới LLM tóm tắt, phải kiểm soát quyền và ranh giới chỉ thị. Một giá trị có thể đi qua nhiều sink và có nhu cầu bảo vệ khác nhau.

## 15. Kiểm thử allowlist validation

Một bộ test tốt không chỉ kiểm tra input “xấu” bị từ chối, mà còn đảm bảo input **hợp lệ** tiếp tục được chấp nhận và được xử lý như dữ liệu tại sink.

| Ca kiểm thử | Kỳ vọng |
|---|---|
| `sort="name"`, `direction="desc"` | Nhận giá trị, map đúng hằng nội bộ, câu SQL có cấu trúc dự kiến |
| `sort="name DESC"` hoặc một khóa lạ | Từ chối theo hợp đồng, không nối raw input vào SQL |
| `quantity=1` và `quantity=99` | Chấp nhận hai biên của miền giá trị |
| `quantity=0`, `quantity=100`, `quantity=true` | Từ chối sai khoảng hoặc kiểu |
| `quantity="12xyz"` | Từ chối biểu diễn không hợp lệ; không cắt còn `12` |
| `slug="team-1"` | Hợp lệ theo pattern slug đã định |
| `slug="-team"`, `slug="team_"`, chuỗi chứa newline cuối | Không match toàn bộ pattern |
| `customerName="O'Reilly"` | Chấp nhận nếu đúng hợp đồng; SQL bind nguyên giá trị |
| `displayName="Nguyễn Văn An"` | Chấp nhận Unicode theo chính sách; xuất HTML như text |
| `filter` là object chứa operator không nằm trong DSL | Từ chối hoặc biên dịch lại theo cấu trúc được phép |
| `format="xml"` khi chỉ hỗ trợ CSV/JSON | Từ chối enum |
| Chuỗi quá dài, JSON lồng quá sâu | Từ chối theo giới hạn trước khi xử lý tốn tài nguyên |
| URL có encoding khác nhau của cùng ký tự | Decoding/normalization nhất quán trước validation |
| Dữ liệu đã lưu được dùng lại trong job | Không có second-order injection tại SQL, shell hoặc HTML |
| Tài liệu đầu vào AI có lời yêu cầu đổi quyền | Agent không gọi công cụ vượt quyền cho phép |

### Ví dụ test đơn vị Python

```python
import pytest

def test_slug_allows_valid_values():
    assert validate_slug("team-1") == "team-1"

@pytest.mark.parametrize("value", [
    "-team", "team_", "team\n", "", "a" * 41
])
def test_slug_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        validate_slug(value)

def test_quantity_bounds():
    assert validate_quantity(1) == 1
    assert validate_quantity(99) == 99

@pytest.mark.parametrize("value", [0, 100, True, "12"])
def test_quantity_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        validate_quantity(value)
```

Các ví dụ test trên giả định validator đã định nghĩa ở các phần trước và chạy với `pytest`. Đây là test cho hợp đồng đầu vào; cần thêm **integration test** để xác nhận DB query được bind, DOM tạo đúng text node, command nhận đúng argv và phân quyền thực sự hoạt động.

### Đánh giá chất lượng test

Test một regex hoặc enum chưa đủ chứng minh không có injection. Một lớp khác có thể bỏ qua validator, hoặc sau validation dữ liệu lại bị ghép vào cú pháp. Cần test:

- **Bộ gọi khác nhau:** HTTP, admin API, import, queue, cron và dữ liệu đọc từ DB.
- **Đường đi tới sink:** kết quả truy vấn và tập bản ghi, tiến trình được gọi, đường dẫn được mở, DOM thực tế được dựng.
- **Biểu diễn khác nhau:** Unicode, URL encoding, null, số biên, độ dài lớn, trường lạ hoặc lồng sâu.
- **Tính đúng nghiệp vụ:** tên chứa dấu nháy vẫn hiển thị/tìm kiếm được, locale cần hỗ trợ không bị loại nhầm.
- **Tài nguyên:** giới hạn thời gian parse, độ sâu JSON, kích thước danh sách và chi phí query.

## 16. Sai lầm thường gặp

### “Allowlist là một regex cho toàn ứng dụng”

Sai về mô hình dữ liệu. Slug, tên người, email, định danh tenant và rich text có hợp đồng khác nhau. Một regex ký tự chung có thể cấm dữ liệu hợp lệ và không bảo vệ những parser khác.

### “Đã có allowlist thì không cần prepared statement”

Sai tại sink. Allowlist chọn giá trị hợp lệ, prepared statement tách dữ liệu khỏi SQL. Khi chức năng đổi pattern hoặc có đường vào khác, SQL ghép chuỗi vẫn có nguy cơ. Giữ parameterization cho mọi giá trị và allowlist cho phần cấu trúc không thể bind.

### “Denylist ký tự là allowlist đảo chiều”

Một denylist cấm vài ký tự không xác định đầy đủ tập hợp đầu vào hợp lệ. Các cách biểu diễn, grammar và ngữ cảnh thay đổi làm việc chặn ký tự không bền vững. Thiết kế từ hợp đồng nghiệp vụ.

### “Nếu trong enum có admin thì user được chọn admin”

Enum chỉ chứng minh giá trị có tồn tại. Phải kiểm tra **quyền thay đổi** role/trạng thái và đối tượng; phân quyền độc lập với validation.

### “Normalize trước hay sau đều như nhau”

Khác biệt canonicalization có thể khiến gateway và app hiểu hai chuỗi là cùng hay khác đối tượng. Xác định thứ tự parse/normalize/validate và kiểm thử toàn bộ tuyến.

### “Lưu vào DB là giá trị đã đáng tin”

Dữ liệu đã lưu có thể bắt nguồn từ người dùng và trở thành input cho query hoặc template ở bước khác. Bảo vệ tại sink mỗi lần sử dụng, kể cả trong batch job.

### “Allowlist tên lệnh nghĩa là mọi argv đều an toàn”

Operation có thể thuộc tập cố định nhưng đối số còn chứa option, tên file hoặc đường dẫn do người dùng kiểm soát. Không qua shell và kiểm tra cú pháp riêng của executable; giới hạn quyền tiến trình.

### “Chặn ký tự lạ trong prompt là đủ”

Prompt injection liên quan ngữ nghĩa chỉ thị và quyền hành động; không có danh sách ký tự nào thay được kiểm soát tool, xác thực tài nguyên, chính sách hành động và kiểm thử.

## 17. Checklist thiết kế và review

- [ ] Mỗi trường có hợp đồng rõ: enum, kiểu, khoảng, chiều dài, schema, Unicode và null.
- [ ] Allowlist xuất phát từ yêu cầu nghiệp vụ, không từ danh sách ký tự “đáng ngờ” chung.
- [ ] Đầu vào được parse/normalize theo một quy trình nhất quán; không decode nhiều lần không có chủ đích.
- [ ] Validator kiểm tra **toàn bộ** giá trị và tránh ép kiểu ngầm ngoài hợp đồng.
- [ ] Trường điều khiển cấu trúc như sort, cột, operation, template, filter operator được ánh xạ tới hằng số do server quản lý.
- [ ] Các giá trị SQL được bind; NoSQL filter/pipeline do server dựng.
- [ ] Shell command không ghép từ chuỗi không tin cậy; argv, option, đường dẫn và quyền được kiểm soát.
- [ ] LDAP/XPath dùng binding/escaping đúng grammar; template và HTML dùng API/encoding theo ngữ cảnh.
- [ ] Nội dung LLM/RAG không tự mở rộng quyền công cụ; hành động được kiểm tra tại server.
- [ ] Phân quyền theo caller/tài nguyên được kiểm tra riêng, dù giá trị nằm trong enum hoặc ID hợp lệ.
- [ ] Có test giá trị hợp lệ, biên, sai kiểu, Unicode/encoding và dữ liệu đã lưu dùng lại.
- [ ] Có test tích hợp chứng minh hành vi tại sink; giới hạn kích thước/độ sâu và tài nguyên phù hợp.
- [ ] Cách trả lỗi và logging không làm lộ dữ liệu nhạy cảm hoặc tạo sink phản chiếu nguy hiểm.

## 18. Kết luận

**Allowlist validation** giúp hệ thống nhận đúng những giá trị hoặc cấu trúc mà một chức năng cần: từ enum nhỏ như `sortKey`, qua khoảng số và pattern định danh, đến schema của filter phức tạp. Nó đặc biệt hữu ích để **không cho dữ liệu client quyết định cấu trúc** SQL, NoSQL, lệnh, template và thao tác có quyền.

Tuy nhiên, allowlist không tự biến mọi dữ liệu thành an toàn tại mọi nơi sử dụng. Cần duy trì **parameterization**, API có cấu trúc, **output encoding theo ngữ cảnh**, kiểm soát quyền và giới hạn tác động. Quy tắc bền vững là: **định nghĩa miền dữ liệu hợp lệ theo nghiệp vụ, giữ cú pháp và quyền dưới sự kiểm soát của server, rồi kiểm thử hành vi tại từng sink**.
