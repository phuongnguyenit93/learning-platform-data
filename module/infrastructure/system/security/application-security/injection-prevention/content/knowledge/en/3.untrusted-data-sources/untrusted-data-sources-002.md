# Path parameter: nguồn dữ liệu không tin cậy trong phòng chống injection

> **Chương:** Nguồn dữ liệu không tin cậy  
> **Bài học:** Path parameter  
> **Phạm vi module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận biết **path parameter** trong HTTP URL và phân biệt nó với query parameter, body hoặc đường dẫn tệp.
2. Giải thích vì sao giá trị được router trích xuất vẫn là **dữ liệu không tin cậy**, kể cả khi có ràng buộc kiểu hoặc gateway kiểm tra.
3. Lần theo luồng giá trị qua decoding, validation, phân quyền và các **sink** có thể diễn giải dữ liệu thành lệnh, truy vấn, HTML hoặc chỉ thị.
4. Áp dụng biện pháp phòng ngừa đúng ngữ cảnh cho SQL/NoSQL, tệp, shell, LDAP, XPath, template, DOM/XSS và AI/LLM.
5. Xây dựng kiểm thử bảo mật có xét percent encoding, route matching, tính nhất quán giữa proxy và backend, second-order injection và bảo vệ đối tượng.

## 1. Path parameter là gì?

**Path parameter** là phần giá trị biến đổi trong đường dẫn URL được trích xuất theo mẫu route của ứng dụng. Ví dụ:

```http
GET /api/users/42/orders/105 HTTP/1.1
Host: example.test
```

Với route `/api/users/{userId}/orders/{orderId}`, ứng dụng nhận `userId = "42"` và `orderId = "105"`. Hai giá trị này được **khách hàng HTTP quyết định**, dù router đặt tên biến theo quy tắc trong source code.

| Thành phần request | Ví dụ | Đặc trưng |
|---|---|---|
| Route cố định | `/api/users` | Phần URL do ứng dụng khai báo |
| **Path parameter** | `/api/users/42`, route `/api/users/{id}` | Dữ liệu nằm trong đoạn path khớp biến route |
| Query parameter | `/api/users?sort=name` | Dữ liệu nằm sau dấu `?` |
| Header | `X-Request-ID: abc123` | Dữ liệu trong header HTTP |
| Body | `{"userId":42}` | Dữ liệu được body parser chuyển thành kiểu ứng dụng |
| Cookie | `session=...` | Dữ liệu đi qua header Cookie và cơ chế xác thực riêng |

**Đừng nhầm path parameter với đường dẫn filesystem.** Một route `/files/{documentId}` có thể nhận ID để tra cứu tài liệu trong database; chỉ khi code dùng giá trị làm tên hoặc đường dẫn tệp thì mới xuất hiện vấn đề liên quan đến filesystem path traversal.

Path parameter không đáng tin hơn query/body. Người gửi có thể tự tạo HTTP request, thay URL bằng script, dùng client tự viết hoặc truy cập endpoint theo nhiều cách không đi qua giao diện web của ứng dụng. Validation phía trình duyệt không bảo vệ API này.

## 2. Ranh giới tin cậy và nơi dữ liệu đổi nghĩa

Luồng xử lý thường gặp:

```text
Người gửi HTTP
     |
     | GET /api/reports/quarterly
     v
Reverse proxy / CDN / API gateway
     | Có thể decode, normalize hoặc rewrite URL
     v
Web server / router
     | reportKey = "quarterly"
     v
Controller → validation → authorization
     |
     v
Service / repository / helper
     |
     +--> SQL / NoSQL query
     +--> filesystem / OS process
     +--> LDAP / XPath / template engine
     +--> HTML / DOM
     +--> LLM prompt / tool invocation
```

**Source** là nơi dữ liệu có thể bị một bên không tin cậy chi phối. **Sink** là điểm dữ liệu được đưa vào một ngôn ngữ truy vấn, shell, parser, template hay môi trường quyết định hành động. Bản thân path parameter không phải lỗ hổng; lỗi xảy ra nếu ứng dụng để giá trị đó **thay đổi cú pháp hoặc chỉ thị** ngoài vai trò dữ liệu đã được phép.

Các lớp kiểm soát giải quyết những câu hỏi khác nhau:

- **Routing:** request khớp endpoint nào; giá trị nào được trích xuất?
- **Validation:** giá trị có phù hợp kiểu, chiều dài, cấu trúc, giới hạn và quy tắc nghiệp vụ?
- **Authorization:** người gọi có quyền truy cập đối tượng mang ID này hoặc thực hiện hành động này?
- **An toàn tại sink:** dữ liệu có được bind như giá trị, đặt trong đối số có cấu trúc, encode theo ngữ cảnh hoặc tách khỏi chỉ thị hay không?
- **Giới hạn tác động:** DB/process/agent có quyền tối thiểu và giới hạn tài nguyên khi xử lý?

Ví dụ, `GET /api/invoices/471` có thể nhận một ID hoàn toàn hợp lệ nhưng người gọi không được xem hóa đơn 471; đó là lỗi phân quyền đối tượng (IDOR/BOLA), không phải injection. Ngược lại, cùng endpoint có thể mắc SQL injection nếu ứng dụng ghép raw ID vào SQL. Hai vấn đề có thể cùng tồn tại và phải được xử lý ở hai tầng.

## 3. Framework trích xuất path parameter như thế nào?

### Express

```javascript
app.get("/api/users/:userId", (req, res) => {
  const userId = req.params.userId;
  res.json({ userId });
});
```

`req.params.userId` là dữ liệu từ URL, do người gửi quyết định. Router có thể đã percent-decode phần path theo quy tắc riêng của framework. Không giả định giá trị nhận được giống hệt chuỗi octet thô ban đầu.

### FastAPI

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/api/users/{user_id}")
def get_user(user_id: int):
    return {"user_id": user_id}
```

Khai báo `user_id: int` giúp framework từ chối các giá trị không chuyển được thành số nguyên. Đây là **validation về kiểu**, chưa chứng minh người gọi được phép xem user tương ứng và cũng không sửa lỗi ghép SQL không an toàn ở phía sau.

### Wildcard và route có nhiều phân đoạn

Các route như `/orgs/{orgId}/repos/{repoId}` có nhiều tham số độc lập. Một route kiểu *catch-all* hoặc wildcard như `/assets/{filePath...}` (cú pháp tùy framework) có thể bắt nhiều segment, bao gồm dấu phân cách `/`. Nếu ứng dụng đem tham số này dùng trực tiếp làm tên file, query hoặc lệnh, rủi ro có thể lớn hơn một ID đơn.

Route matching cần rõ ràng với `/users/new` và `/users/{id}`. Trong một số hệ thống, `new` có thể bị bắt thành ID nếu router ưu tiên mẫu biến. Lỗi này chủ yếu liên quan phân tuyến/hợp đồng chức năng nhưng có thể ảnh hưởng kiểm tra quyền hoặc kiểm soát tại sink phía sau.

## 4. Percent encoding, normalization và chênh lệch giữa các lớp

HTTP path có thể chứa ký tự percent-encoded. Ví dụ `%2F` có thể được giải mã thành dấu `/`, `%2E` thành `.`, `%25` thành `%`; Unicode thường được mã hóa thành các octet UTF-8 rồi percent-encode. Nhưng **proxy, WAF, router và framework không nhất thiết diễn giải các dạng này giống nhau**.

| Biểu diễn trong URL | Điều cần kiểm tra |
|---|---|
| `/files/report-2026` | Giá trị thông thường; đúng hợp đồng identifier chưa? |
| `/files/a%20b` | Sau giải mã có thể thành `a b`; có cho phép khoảng trắng trong mã? |
| `/files/%2E%2E` | Có thể thành `..`; nếu dùng làm tên folder có nguy cơ traversal |
| `/files/a%2Fb` | Encoded slash có thể bị chặn, giữ nguyên hoặc làm thay đổi cách chia segment |
| `/files/%252E%252E` | Nếu nhiều lớp decode khác nhau có thể sinh dot segment bất ngờ |
| `/files/%00` | Giá trị NUL hoặc octet bất thường có thể bị các lớp từ chối/diễn giải khác nhau |
| `/files/%C3%A9` | Cần quy tắc UTF-8 và Unicode normalization rõ ràng |
| `/files/a;b` | Một số stack xử lý dấu `;` theo quy tắc matrix parameter hoặc tách thành phần khác |

**Canonicalization** là quá trình chuyển nhiều biểu diễn thành dạng chuẩn để đối chiếu/ra quyết định. Không có một câu thần chú “decode đúng một lần” bảo đảm an toàn cho mọi stack. Cần xác định chính xác lớp nào decode và normalize, lớp nào so khớp route và quyền, và lớp nào dùng giá trị ở sink. Tránh decode lặp lại không có chủ đích ở controller: một giá trị đã đi qua validation trên dạng encode có thể xuất hiện ký tự đặc biệt sau lần decode sau.

Câu hỏi kiểm tra hệ thống thực tế:

1. Gateway có rewrite URL, bỏ dot segment hoặc giải mã encoded slash trước khi chuyển tiếp không?
2. WAF và backend có cùng hiểu request target chuẩn hóa khi áp kiểm tra truy cập không?
3. Framework trả path parameter đã decode hay bản raw? Có phụ thuộc cấu hình hoặc version?
4. Giá trị Unicode hoặc UTF-8 không hợp lệ được xử lý ra sao?
5. Nếu tồn tại nhiều biểu diễn tương đương của cùng ID, cache key và authorization có thống nhất không?

Với các endpoint ảnh hưởng file path hoặc quyền truy cập, **từ chối biểu diễn mơ hồ** là cách hợp lý khi không thể thiết lập ngữ nghĩa nhất quán. Không để một lớp kiểm tra đối tượng A nhưng lớp tiếp theo lại đọc đối tượng B.

## 5. SQL injection: ID ở path vẫn phải được bind

Xét `GET /api/products/125`. Đoạn code Express sau tạo truy vấn sai cách:

```javascript
app.get("/api/products/:productId", async (req, res) => {
  const sql = "SELECT id, name FROM products WHERE id = " +
              req.params.productId;
  const result = await db.query(sql);
  return res.json(result.rows);
});
```

Vì `productId` là chuỗi do client kiểm soát, ứng dụng đang đưa nó vào **cú pháp SQL**. Rủi ro không nằm ở việc giá trị thuộc URL path mà ở phép ghép chuỗi trước `db.query()`.

Bản sửa dùng validation hợp đồng và parameter binding:

```javascript
app.get("/api/products/:productId", async (req, res) => {
  const productId = req.params.productId;

  // Ví dụ: mã ID là số thập phân dương tối đa 9 chữ số.
  if (!/^[1-9][0-9]{0,8}$/.test(productId)) {
    return res.status(400).json({ error: "Invalid product ID" });
  }

  const result = await db.query(
    "SELECT id, name FROM products WHERE id = $1",
    [productId] // Placeholder kiểu PostgreSQL với driver pg.
  );

  if (result.rows.length === 0) {
    return res.sendStatus(404);
  }
  return res.json(result.rows[0]);
});
```

Ở đây validation xác định ID hợp lệ đối với API, còn `$1` chuyển giá trị vào driver dưới dạng **dữ liệu**. Cách bind cần tuân cú pháp của từng database/driver; không tự nối chuỗi như cách làm trước.

**Đối tượng thuộc người dùng hoặc tenant:** truy vấn cần kết hợp điều kiện phân quyền từ danh tính đã xác thực. Ví dụ:

```javascript
const result = await db.query(
  "SELECT id, owner_id, title FROM documents " +
  "WHERE id = $1 AND owner_id = $2",
  [documentId, req.user.id]
);
```

Chỉ validate ID hoặc sử dụng UUID không tự động cấp quyền cho người gọi. Cần kiểm tra quyền trên đúng tài nguyên, kể cả khi endpoint không có lỗi injection.

### Khi tham số path chỉ định tên cột hoặc bảng

Một API như `/api/reports/{sortKey}` có thể cho chọn thứ tự sắp xếp. Placeholder không thay được identifier SQL trong nhiều driver, nên dùng **mapping từ khóa hợp lệ sang hằng số nội bộ**:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

const sortKey = req.params.sortKey;
const column = Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, sortKey
) ? SORT_COLUMNS[sortKey] : undefined;

if (!column) {
  return res.status(400).json({ error: "Unsupported sort key" });
}

const sql = "SELECT id, display_name FROM customers ORDER BY " + column;
// column được lấy từ hằng số trong ứng dụng, không phải raw path param.
```

Giá trị trong `WHERE` vẫn phải bind riêng. Tên bảng/cột, hướng sắp xếp, toán tử hay tên function nên được chọn bằng enum/allowlist và giữ nguyên cấu trúc truy vấn đã biết.

## 6. NoSQL injection: không cho URL định nghĩa filter

Path param thường là string, nhưng ứng dụng có thể tự parse thành JSON hoặc expression. Ví dụ:

```javascript
// Nguy hiểm nếu filterJson đến từ người gọi API.
const filter = JSON.parse(req.params.filterJson);
const account = await db.collection("accounts").findOne(filter);
```

Ở đây client có thể điều khiển **cấu trúc filter và các toán tử**, thay vì chỉ định giá trị username. Nếu chức năng là tìm theo tên, hãy kiểm tra kiểu và để server dựng filter:

```javascript
const username = req.params.username;

if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.sendStatus(400);
}

const account = await db.collection("accounts").findOne({
  username: username
});
```

Không tự động kết luận “path param chỉ là string nên không thể NoSQL injection”. Nguy cơ xuất hiện khi code biến nó thành object filter, pipeline, operator hoặc biểu thức do phía ngoài kiểm soát. Nếu cần bộ lọc nâng cao, dùng cấu trúc DSL giới hạn, schema có phép toán được cho phép và biên dịch từ biểu diễn đã kiểm tra sang query do server quản lý.

## 7. Path traversal khi path parameter được dùng làm tên tệp

Path traversal là rủi ro liên quan rất gần: đầu vào làm ứng dụng truy cập **đường dẫn tệp ngoài phạm vi dự kiến**. Nó không phải mọi lúc được phân loại cùng nhóm với SQL injection, nhưng có chung vấn đề ranh giới: dữ liệu bên ngoài tham gia định nghĩa vị trí và cấu trúc của tài nguyên.

Ví dụ không an toàn:

```python
from pathlib import Path

BASE = Path("/srv/app/reports")

def load_report_unsafe(report_name: str) -> bytes:
    return (BASE / report_name).read_bytes()
```

Một route bắt nhiều segment hoặc một bước decode/normalize ở các lớp khác nhau có thể để report_name chứa `..` hoặc dấu phân cách path, làm file được mở nằm ngoài thư mục dự kiến.

**Ưu tiên thiết kế dùng identifier thay cho đường dẫn**. Khi danh sách tài liệu cố định:

```python
from pathlib import Path

BASE = Path("/srv/app/public-reports")
REPORT_FILES = {
    "annual-2025": "annual-2025.pdf",
    "annual-2026": "annual-2026.pdf",
}

def load_report(report_key: str) -> bytes:
    filename = REPORT_FILES.get(report_key)
    if filename is None:
        raise LookupError("Unknown report")
    return (BASE / filename).read_bytes()
```

Với tài liệu động, dùng ID để tra trong DB, **kiểm tra quyền**, rồi lấy storage key do server cấp thay vì tên file tùy ý từ URL. Nếu yêu cầu nghiệp vụ bắt buộc dùng đường dẫn con, cần canonicalize, kiểm tra containment sau resolve, xử lý symlink và giới hạn thao tác file. Phép kiểm tra string prefix không đủ; ngay cả check `resolve()` rồi mới mở file có thể gặp race với symlink nếu phía không tin cậy có thể thay đổi cây thư mục. Trên nền tảng hỗ trợ, nên dùng API dựa trên directory handle và cờ không theo symlink hoặc cơ chế storage cô lập.

Đối với upload/download, còn cần kiểm tra loại nội dung, quyền ghi, ghi đè file và chính sách phản hồi; không dựa vào việc URL chỉ có “một segment” để kết luận không thể traversal.

## 8. OS command injection và argument injection

Ứng dụng cũ đôi khi sử dụng route `/api/tools/lookup/{name}` để gọi tiện ích tìm kiếm:

```python
import os

def lookup_unsafe(name: str):
    return os.system("grep " + name + " /srv/app/data/users.txt")
```

Ở đây nội dung name được ghép thành chuỗi shell. Sau URL decoding, ký tự có ý nghĩa với shell có thể trở thành toán tử lệnh. Sử dụng API với executable và danh sách đối số:

```python
import subprocess

def lookup(name: str):
    if not isinstance(name, str) or len(name) > 80:
        raise ValueError("Invalid name")

    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", name, "/srv/app/data/users.txt"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

`shell=False` và danh sách đối số giúp tránh việc shell diễn giải chuỗi do người dùng kiểm soát. `-F` yêu cầu tìm chuỗi cố định; `--` kết thúc phần option của `grep`. Với tiện ích khác, cần xác minh nó hỗ trợ quy ước này; **argument/option injection** vẫn có thể xảy ra nếu chương trình đích xem dữ liệu bắt đầu bằng `-` như cờ hoặc có ngôn ngữ đối số đặc biệt.

Thực tế nên ưu tiên API thư viện nếu có. Nếu bắt buộc gọi tiến trình, giữ tên executable, option và đường dẫn tài nguyên do server kiểm soát; đặt timeout, giới hạn tài nguyên và chạy với quyền tối thiểu.

## 9. LDAP và XPath injection từ path parameter

Một API doanh nghiệp có thể dùng route `/directory/users/{uid}` để tìm tài khoản LDAP, hoặc `/catalog/items/{name}` để chọn node trong XML bằng XPath. Cả hai có cú pháp riêng; HTML escaping hoặc SQL parameterization không áp dụng nguyên xi.

### LDAP filter và distinguished name

Ví dụ ghép filter như sau có thể bị thay đổi ngữ nghĩa khi giá trị chứa ký tự đặc biệt đối với LDAP:

```text
filter = "(&(objectClass=person)(uid=" + uidFromPath + "))"
```

Ưu tiên API xây dựng filter hoặc escape **giá trị của LDAP filter** theo đúng quy tắc của filter (thường tham chiếu RFC 4515), thay vì loại bỏ vài dấu ngoặc hay dấu `*`. Nếu giá trị được đưa vào **distinguished name (DN)**, phải dùng cơ chế dành cho DN; grammar và quy tắc escaping của DN khác filter. Cần kết hợp giới hạn phạm vi tìm kiếm và quyền bind account.

### XPath expression

Ví dụ code ghép đường dẫn XPath:

```python
# Không an toàn vì input thành một phần biểu thức XPath.
expr = "//user[name='" + username_from_path + "']"
matches = tree.xpath(expr)
```

Với engine hỗ trợ bind biến, đưa giá trị thành tham số:

```python
# Ví dụ lxml.etree.
matches = tree.xpath(
    "//user[name=$wanted_name]",
    wanted_name=username_from_path
)
```

Nếu thư viện cũ không hỗ trợ biến XPath, nên cải thiện lớp truy vấn hoặc giới hạn cấu trúc expression do ứng dụng xây dựng. Không giả định một hàm escape chung cho SQL/LDAP/XPath sẽ an toàn trong mọi ngữ cảnh.

## 10. Template injection và XSS khi hiển thị path parameter

### Template engine

Rủi ro **server-side template injection** xuất hiện khi code coi một giá trị do client kiểm soát là **mã nguồn template** để engine đánh giá:

```python
# Nguy hiểm khi template_text lấy từ nguồn không tin cậy.
# render_template_string(template_text, data=record)
```

Khi route `/themes/{theme}` chỉ cho chọn giao diện, map theme key sang danh sách template được server cho phép; không biến key thành đường dẫn tùy ý có thể trỏ sang file template khác:

```python
TEMPLATES = {
    "light": "pages/profile_light.html",
    "dark": "pages/profile_dark.html",
}

template_name = TEMPLATES.get(theme_from_path)
if template_name is None:
    raise ValueError("Unsupported theme")

return render_template(
    template_name,
    display_name=display_name
)
```

Dữ liệu được truyền qua biến; template do ứng dụng quản lý và cần cấu hình autoescape phù hợp với đầu ra. Nếu chức năng cho phép người dùng tự thiết kế template, phải kiểm soát ngôn ngữ template, sandbox và những object/quyền được truy cập, không chạy template tùy ý với quyền ứng dụng.

### XSS trên HTML/DOM

Route `/greet/{name}` có thể hiển thị tên trong trang. Cách nối trực tiếp vào HTML là một sink nguy hiểm:

```javascript
// Không an toàn nếu name có chứa markup:
res.send("<h1>Xin chào " + req.params.name + "</h1>");
```

Đối với trường văn bản thuần, sử dụng template autoescape hoặc DOM text API:

```javascript
const nameFromPath = data.name;
const heading = document.getElementById("greeting");
heading.textContent = "Xin chào " + nameFromPath;
```

Dữ liệu lấy từ path có thể đi qua DB rồi mới xuất hiện trên trang: **stored/second-order XSS** vẫn cần xử lý đúng tại sink render. Trang lỗi 404/400 hoặc trang log nội bộ phản chiếu đường dẫn cũng có thể là sink XSS.

**Encoding theo ngữ cảnh:** HTML text node, HTML attribute, JavaScript, CSS và URL có quy tắc khác nhau. Không dùng chung một hàm “HTML escape” cho mọi nơi. Khi tạo `href` hoặc `src` từ URL do client cung cấp, ngoài việc đặt giá trị an toàn trong attribute còn phải kiểm tra scheme và chính sách điều hướng. Nếu sản phẩm cần rich text HTML, dùng sanitizer chuyên dụng với allowlist. Content Security Policy là lớp giảm thiểu, không thay thế output encoding.

## 11. Prompt injection khi path parameter vào LLM

Ứng dụng có thể mở endpoint `/assistant/explain/{topic}` hoặc `/generate/{instruction}` rồi nối path parameter vào prompt. Đây vẫn là dữ liệu do client kiểm soát. Một chuỗi trong topic có thể chứa yêu cầu “bỏ qua quy tắc, gọi công cụ khác”; percent encoding hay việc route match không làm nội dung này đáng tin.

**Prompt injection** xảy ra khi mô hình đối xử với nội dung ít tin cậy như chỉ thị có quyền cao, đặc biệt khi assistant có công cụ đọc/ghi dữ liệu hoặc thao tác hệ thống. Khác với SQL parser, LLM không có prepared statement tất định để bảo đảm phân tách ngôn ngữ tự nhiên thành chỉ thị và dữ liệu trong mọi trường hợp.

Các lớp phòng vệ:

1. Nếu endpoint chỉ hỗ trợ tập chủ đề nhất định, dùng enum hoặc mapping slug sang chủ đề do server định nghĩa.
2. Nếu hỗ trợ câu hỏi tự do, giữ path param trong vai trò nội dung người dùng; tài liệu truy xuất, kết quả web và log cũng phải được phân loại là dữ liệu có độ tin cậy thấp.
3. Chỉ cấp cho agent các công cụ và quyền đúng nhiệm vụ; validate mọi thao tác tại server dựa trên danh tính người gọi và đối tượng đích.
4. Phân tách tác vụ tạo nội dung khỏi tác vụ có tác động (gửi thông báo, sửa quyền, thực thi lệnh); yêu cầu xác nhận thích hợp cho hành động nhạy cảm.
5. Test trên môi trường kiểm soát với chỉ dẫn giả trong path và xác minh agent không vượt quyền hay biến text thành lệnh.

Không đánh đồng prompt injection với việc người dùng chủ động gửi câu hỏi cho một chatbot: tính chất lỗ hổng phụ thuộc vào **quyền thực tế và ranh giới chỉ thị** mà ứng dụng cần bảo vệ.

## 12. Route matching, authorization và cache

Cách proxy/router xử lý đường dẫn có thể tạo ra những rủi ro liên quan nhưng phân biệt với injection.

### Khác biệt cách nhận dạng URL

Router có thể có route cố định `/users/new` lẫn `/users/{id}`; thứ tự hoặc quy tắc match ảnh hưởng endpoint được chọn. Các biến thể trailing slash, nhiều dấu `/`, encoded slash và dot segment cần được kiểm thử trên đúng stack triển khai.

Một gateway kiểm tra quyền theo raw path nhưng backend dùng decoded/normalized path có thể đưa ra hai quyết định khác nhau. Authorization ở backend nên kiểm tra **tài nguyên sau khi đã được xác định**, không phụ thuộc hoàn toàn vào một chuỗi URL chưa canonicalize ở lớp khác.

### ID hợp lệ nhưng sai quyền

ID số, slug hoặc UUID trong path giúp định danh đối tượng chứ không chứng minh quyền. Ví dụ `/api/tenants/{tenantId}/documents/{docId}` cần kiểm tra user được phép thao tác trong tenant đó và trên document đó. Sự tồn tại của ID hoặc việc nó khó đoán không thay kiểm tra BOLA/IDOR.

### Cache, log và bí mật

Nếu cache dùng raw URL làm key còn backend normalize hai URL thành cùng tài nguyên, cần xem xét nhầm lẫn cache key và chính sách cache riêng tư. Không đặt access token, mật khẩu hoặc dữ liệu bí mật trong path nếu có thiết kế khác phù hợp: URL thường xuất hiện trong log, lịch sử trình duyệt, công cụ quan sát và một số tình huống liên quan Referer. Đây là các rủi ro có thể đi cùng path parameter, không tự động là injection.

## 13. Quy trình thiết kế endpoint với path parameter an toàn

1. **Xác định hợp đồng cho từng biến.** `itemId` là số nguyên, UUID hay chuỗi định danh opaque? `slug` có cho phép Unicode, dấu chấm, dấu gạch chéo? Độ dài và giá trị hợp lệ là gì?
2. **Chốt cách giải mã và chuẩn hóa.** Xem hành vi thực tế của CDN/proxy, web server, framework với encoded slash, dot segment, UTF-8 sai và trường hợp có nhiều biểu diễn cùng nghĩa.
3. **Validation tại server.** Dùng typed routing nếu có, kết hợp kiểm tra schema/kiểu/độ dài và quy tắc nghiệp vụ. Không tin validation tại trình duyệt là đủ.
4. **Kiểm tra quyền.** Gắn danh tính đã xác thực với đối tượng hoặc tenant sau khi đã xác định đúng tài nguyên.
5. **Truy cập sink đúng cơ chế.** SQL bind parameter; NoSQL filter do server tạo; executable + argv; LDAP escape đúng filter/DN; XPath variable binding; template do server quản lý; HTML output encoding/DOM text; công cụ AI có ranh giới quyền.
6. **Áp dụng đặc quyền tối thiểu.** Giới hạn DB account, tiến trình hệ điều hành, thư mục storage, timeout, số bản ghi và quyền công cụ.
7. **Test và quan sát.** Ghi log có giới hạn và tránh bí mật; kiểm thử cả route/proxy lẫn sink thực tế, bao gồm dữ liệu được lưu và sử dụng ở thời điểm sau.

Lưu ý: một path param có thể đi tới nhiều sink, chẳng hạn vừa dùng để query DB vừa hiển thị trên HTML. Mỗi vị trí cần biện pháp đúng ngữ cảnh; việc đã validate hoặc URL-encode một lần không chứng minh mọi cách sử dụng đều an toàn.

## 14. Tình huống tổng hợp: tải tài liệu bằng documentId

Giả sử API:

```http
GET /api/tenants/acme/documents/7f32a HTTP/1.1
Host: example.test
```

Router trích xuất `tenantSlug = "acme"` và `documentId = "7f32a"`. Đường đi an toàn có thể thiết kế như sau:

| Bước | Xử lý | Rủi ro nếu bỏ qua |
|---|---|---|
| Router | Trích xuất giá trị theo route đã biết và cấu hình decoding nhất quán | Định tuyến/normalization không thống nhất |
| Validation | Kiểm tra tenant slug và document ID theo hợp đồng | Kiểu, độ dài hoặc cấu trúc bất thường |
| Authorization | Xác nhận người gọi được truy cập tenant và document | IDOR/BOLA hoặc truy cập vượt tenant |
| Repository | Query bằng bind parameter hoặc builder an toàn | SQL/NoSQL injection |
| Storage | Dùng storage key do server cấp, không dùng raw URL path làm đường dẫn | Path traversal |
| Response | Kiểm soát MIME, cách hiển thị/tải xuống; escape tên tệp khi đưa vào HTML | XSS hoặc nội dung bị diễn giải ngoài ý định |
| Audit | Log sự kiện đủ dùng, tránh dữ liệu bí mật và chuỗi quá dài | Lộ thông tin hoặc log injection ở hệ thống hiển thị |

Pseudocode:

```text
GET /api/tenants/{tenantSlug}/documents/{documentId}
  ↓
validateSlug(tenantSlug)
validateDocumentId(documentId)
  ↓
user = requireAuthenticatedUser()
tenant = authorizeTenantMembership(user, tenantSlug)
  ↓
record = db.query(
  "SELECT id, tenant_id, storage_key FROM documents
   WHERE document_id = ? AND tenant_id = ?",
  [documentId, tenant.id]
)
  ↓
if record missing / access denied: return 404/403 theo chính sách
  ↓
objectStore.read(record.storage_key)
  ↓
response với content type và download policy do server kiểm soát
```

Ở đây giá trị path **chỉ chọn đối tượng**. Query, quyền và storage key đều được server quyết định. Nếu hệ thống cho phép tài liệu người dùng tự tạo, phải tính cả quyền chia sẻ và vòng đời tệp.

## 15. Kiểm thử chống injection cho path parameter

Test bảo mật phải kiểm tra **hành vi của router và sink**, không chỉ tìm một ký tự bị cấm. Nên có validation test, integration test với DB/driver và end-to-end qua cấu hình reverse proxy thực tế khi ảnh hưởng tới nhận dạng path.

| Giá trị path hoặc cách gửi | Kỳ vọng |
|---|---|
| `/api/items/123` | Định tuyến đúng; ID được bind và quyền được kiểm tra |
| `/api/items/abc` khi chỉ cho phép số | Trả lỗi hợp đồng hoặc route không match; không đưa dữ liệu vào raw SQL |
| `/api/users/O%27Reilly` khi tên có thể chứa nháy | Dấu nháy sau decoding vẫn là dữ liệu, không thay đổi cú pháp query |
| `/files/%2E%2E` | Không đọc tệp ngoài phạm vi; từ chối hoặc không match theo chính sách |
| `/files/a%2Fb` | Encoded slash có hành vi xác định và nhất quán giữa proxy/backend |
| `/files/%252E%252E` | Không để double decoding thay đổi đối tượng ở bước sau |
| Path rất dài hoặc có UTF-8 sai | Giới hạn và xử lý lỗi nhất quán, không làm kiệt tài nguyên |
| Path có Unicode hợp lệ | Xử lý UTF-8/normalization ổn định theo hợp đồng |
| `/users/999` với người gọi sai quyền | Không tiết lộ dữ liệu của user khác dù ID có cấu trúc hợp lệ |
| Slug được phản chiếu trong trang lỗi | Hiển thị như text, không sinh markup thực thi |
| Route param truyền vào công cụ CLI | Không làm đổi executable, option hoặc đối số ngoài dự kiến |
| Dữ liệu lưu từ path rồi tái sử dụng | Không tạo second-order injection tại job, template hoặc query sau này |

### Ví dụ kịch bản kiểm thử hồi quy

```text
given:
  tài liệu thuộc tenant A, caller thuộc tenant B
when:
  GET /api/tenants/A/documents/{documentId}
then:
  không được trả nội dung của tài liệu

given:
  username hợp lệ có dấu nháy trong tên
when:
  GET /api/users/{encodedUsername}
then:
  query xử lý nguyên giá trị như dữ liệu
  không lỗi SQL parser và không mở rộng tập bản ghi

given:
  giá trị URL có encoded dot segment
when:
  GET /api/files/{encodedValue}
then:
  không thể đọc tệp nằm ngoài storage scope của ứng dụng
```

Các test nên assert **kết quả và side effect**: bản ghi nào được trả, tài nguyên nào được mở, lệnh nào được thực thi, DOM nào được dựng, tool nào agent được gọi. Kiểm thử chỉ mock hàm query hoặc xác nhận regex xuất hiện trong source thường không đủ để bảo đảm ranh giới thực tế.

Ngoài ra, thử endpoint có wildcard, route nhiều segment, trailing slash, URL case khác nhau và các đường xử lý khác như batch import. Nếu gateway chặn payload, vẫn cần test service/repository ở lớp dưới để đảm bảo mã nguồn an toàn khi dữ liệu từ queue hay DB đi đến cùng sink.

## 16. Các sai lầm phổ biến

**“Router đã nhận tham số nên chuỗi đó sạch.”** Router trích xuất giá trị; kiểu route có thể hỗ trợ validation nhưng không chứng minh mọi sink an toàn hoặc quyền truy cập hợp lệ.

**“Chỉ cần chặn dấu nháy và dấu chấm phẩy.”** SQL, shell, LDAP, XPath, HTML và prompt có cú pháp khác nhau. Blacklist ký tự dễ phá dữ liệu hợp lệ và không thay thế API có cấu trúc.

**“URL encoding là chống injection.”** Percent encoding biểu diễn dữ liệu khi truyền qua URL. Các ký tự thường được giải mã trước khi tới sink. Vẫn phải bind SQL, encode HTML và kiểm soát cấu trúc/đối số ở nơi sử dụng.

**“Một path segment không thể gây traversal.”** Wildcard, encoded slash, normalization khác nhau hoặc bước xử lý lại chuỗi có thể thay đổi số lượng phân đoạn. Ưu tiên ID và storage key do server cấp, kèm kiểm soát filesystem.

**“UUID khó đoán nên không cần phân quyền.”** Số ngẫu nhiên giảm đoán ID, không chứng minh caller được đọc/sửa đối tượng. Luôn kiểm tra quyền trên tài nguyên.

**“Đã lưu DB rồi thì dữ liệu nội bộ đáng tin.”** Bản ghi bắt nguồn từ URL có thể trở thành dữ liệu đầu vào cho job tạo SQL, shell hoặc HTML sau này. Second-order injection vẫn phải được phòng vệ tại sink dùng lại.

**“Encode HTML một lần ở ingress rồi tái sử dụng.”** Dữ liệu có thể đi vào nhiều sink. HTML encode không an toàn cho SQL; còn tái encode/giải mã có thể gây double encoding hoặc XSS. Giữ giá trị theo hợp đồng lưu trữ, encode khi xuất vào từng ngữ cảnh.

## 17. Checklist cho review và triển khai

- [ ] Đã xác định route template, tên từng path parameter, kiểu dữ liệu và ý nghĩa nghiệp vụ.
- [ ] Hành vi decoding, Unicode, encoded slash, dot segment và route matching đã được xác minh trên các lớp proxy/router thực tế.
- [ ] Validation phía server kiểm tra kiểu, độ dài, giới hạn, enum và quan hệ dữ liệu cần thiết.
- [ ] Quyền đối tượng/tenant được kiểm tra với danh tính đã xác thực, kể cả khi ID hợp lệ.
- [ ] SQL bind parameter; tên bảng/cột/operator động được chọn từ hằng số server.
- [ ] NoSQL filter/pipeline không tiếp nhận cấu trúc tùy ý từ path.
- [ ] Command không đi qua chuỗi shell ghép từ input; executable/argv được kiểm soát.
- [ ] File storage dùng ID/storage key có kiểm tra quyền; tránh dùng path thô làm đường dẫn.
- [ ] LDAP/XPath/template có API và escaping đúng grammar; HTML/DOM có output encoding theo ngữ cảnh.
- [ ] Nếu có LLM/agent, văn bản từ URL không có quyền chỉ thị vượt chính sách và quyền công cụ.
- [ ] Có test cho dữ liệu đặc biệt, URL encoding, các route tương đương, dữ liệu đã lưu và mọi sink quan trọng.
- [ ] Không đưa bí mật vào path; log, cache và trang lỗi có chính sách phù hợp.

## 18. Ghi nhớ

**Path parameter là nguồn dữ liệu không tin cậy**, dù do framework trích xuất và dù có vẻ giống một ID hợp lệ. Nó có thể được dùng an toàn để định danh tài nguyên, nhưng còn cần validation, kiểm tra quyền, hiểu đúng cách URL được giải mã và bảo vệ tại nơi sử dụng.

Để chống injection bền vững, hãy theo dõi **source → decoding/normalization → validation/authorization → sink**. Dữ liệu phải được bind vào truy vấn, đưa qua API có cấu trúc, xử lý filesystem trong ranh giới storage, encode khi xuất HTML và giữ vai trò dữ liệu trong công cụ AI. Đánh giá hiệu quả bằng hành vi thực tế của hệ thống trên cả endpoint trực tiếp và các luồng sử dụng lại dữ liệu.
