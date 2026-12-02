# URL decoding: giải mã đúng tại ranh giới tin cậy để phòng chống injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **percent-encoding** và **URL decoding**, phân biệt giải mã ký tự với phân tích cấu trúc URL.
2. Mô tả những khác biệt khi giải mã path, query string và giá trị trong biểu mẫu `application/x-www-form-urlencoded`.
3. Nhận diện **double decoding**, chuỗi mã hóa nhiều lớp và lỗi diễn giải không thống nhất giữa CDN, reverse proxy, framework và ứng dụng.
4. Thiết kế thứ tự xử lý **parse → decode đúng thành phần → canonicalize theo hợp đồng → validate/authorize → dùng API an toàn**.
5. Phân tích đường đi từ dữ liệu URL đến path traversal, bypass bộ lọc, SQL/NoSQL injection, XSS, OS command injection và các sink khác.
6. Xây dựng ca kiểm thử để xác nhận cùng một đầu vào được các tầng hiểu nhất quán và bị từ chối nếu vi phạm hợp đồng.

## 1. URL decoding là gì?

Một URL chứa các thành phần khác nhau: scheme, authority/host, path, query và fragment. Trong các thành phần nhất định, **percent-encoding** biểu diễn một byte bằng ký hiệu `%HH`, với `HH` là hai chữ số hệ thập lục phân. Ví dụ:

- `%20` biểu diễn byte khoảng trắng `0x20`.
- `%2F` biểu diễn byte dấu gạch chéo `/`.
- `%3F` biểu diễn byte dấu hỏi `?`.
- `%25` biểu diễn byte dấu phần trăm `%`.
- `%C3%A9` là hai byte UTF-8 tạo nên ký tự `é`.

**URL decoding** là quá trình khôi phục dữ liệu đã được percent-encode theo quy tắc của thành phần và bộ mã ký tự tương ứng. Trong ứng dụng web, nó thường xảy ra khi framework giải mã tham số trên path, parser đọc query string hoặc thư viện xử lý form.

Ví dụ, request:

```http
GET /search?q=hello%20world&file=a%2Fb HTTP/1.1
Host: api.example.test
```

Khi parser query giải mã các **giá trị**, `q` có thể là chuỗi `hello world`, còn `file` là `a/b`. Dấu `/` vừa xuất hiện là **dữ liệu trong tham số query**, không tự trở thành dấu phân tách segment của path. Trái lại, nếu một hệ thống giải mã `%2F` bên trong path trước khi phân định các segment, nó có thể làm thay đổi cách khớp route. Vì vậy, **thời điểm và ngữ cảnh giải mã** là một phần quan trọng của an toàn ứng dụng.

URL decoding tự nó không phải lỗ hổng. Nguy cơ xuất hiện khi giá trị bị giải mã **nhiều lần, sai thành phần, sai thứ tự**, hoặc khi các tầng kiểm tra và sử dụng hai cách biểu diễn khác nhau.

## 2. Phân tích URL trước khi giải mã giá trị

Xét URL:

```text
https://shop.example.test/products/a%2Fb?q=red%26blue#details
\___/   \_______________/ \_____________/  \___________/ \_____/
scheme       authority           path           query       fragment
```

Ví dụ minh họa ý nghĩa của ranh giới cấu trúc:

| Vị trí | Biểu diễn ban đầu | Khi giải mã như **dữ liệu thành phần** | Điểm cần chú ý |
| --- | --- | --- | --- |
| Query value `q` | `red%26blue` | `red&blue` | `&` là dữ liệu trong giá trị đã parse; không parse lại thành hai tham số |
| Path segment | `a%2Fb` | `a/b` | `/` có thể bị xem là dấu phân đoạn nếu một tầng giải mã lại cả path |
| Query value `next` | `%2Fdashboard%3Fx%3D1` | `/dashboard?x=1` | Nếu dùng làm đích chuyển hướng, phải kiểm tra chính sách URL đích |
| Query value `name` | `A%20B` | `A B` | Kiểm tra theo kiểu và độ dài sau giải mã |
| Ký tự phần trăm nguyên văn | `%25` | `%` | Không được ngầm hiểu `%` đó là một yêu cầu giải mã mới |

**Không nên giải mã toàn bộ chuỗi URL rồi mới xác định `?`, `&`, `=` và `/`**: ký tự phân tách được mã hóa trong dữ liệu có thể bị chuyển thành cú pháp phân tách thật. Thay vào đó, dùng URL parser theo chuẩn, lấy đúng thành phần rồi áp dụng quy tắc kiểm tra của thành phần đó.

Phần `#fragment` thông thường **không được trình duyệt gửi đến server trong HTTP request**. Tuy nhiên, mã JavaScript phía client có thể đọc fragment rồi đưa giá trị vào DOM, AJAX hoặc API khác; lúc ấy nó vẫn là nguồn dữ liệu không tin cậy.

### Path khác query string và form encoding

Trong định dạng query/form theo quy tắc `application/x-www-form-urlencoded`, dấu `+` biểu diễn khoảng trắng, còn `%2B` biểu diễn dấu cộng thực. Nhưng hàm percent-decoding thông thường như `decodeURIComponent` **không** tự đổi `+` thành khoảng trắng.

```js
decodeURIComponent("a+b");        // "a+b"
decodeURIComponent("a%2Bb");      // "a+b"

new URLSearchParams("q=a+b").get("q");    // "a b"
new URLSearchParams("q=a%2Bb").get("q");  // "a+b"
```

Điều này quan trọng đối với email, chữ ký, chuỗi tìm kiếm và token có ký tự `+`. Đừng dùng một hàm giải mã tùy ý cho mọi thành phần URL. Cần xác định dữ liệu **đến từ URL path, query/form hay một định dạng khác** và dựa vào parser phù hợp.

## 3. Canonicalization và nguyên tắc một lần giải mã có chủ đích

**Canonicalization** là đưa các biểu diễn được phép của cùng một giá trị về dạng thống nhất để các quyết định kiểm tra, so sánh và sử dụng cùng dựa trên một ý nghĩa. URL decoding có thể là một bước trong quá trình đó, nhưng **không đồng nghĩa toàn bộ canonicalization**: một hệ thống có thể còn có chính sách Unicode, chữ hoa/chữ thường, đường dẫn hoặc định danh tài nguyên.

Ví dụ, `admin` và `%61dmin` có thể trở thành cùng giá trị `admin` sau khi giải mã percent-encoding. Nếu một lớp kiểm tra `%61dmin` còn lớp sau dùng `admin`, chính sách về các giá trị dành riêng có thể bị áp dụng không nhất quán.

Một mô hình xử lý an toàn:

```mermaid
flowchart TD
    A["Request URL từ bên ngoài"] --> B["HTTP/URL parser chuẩn: xác định cấu trúc"]
    B --> C["Giải mã đúng thành phần theo hợp đồng"]
    C --> D["Chuẩn hóa cần thiết, quy tắc thống nhất"]
    D --> E["Kiểm tra kiểu, định dạng, độ dài, giới hạn"]
    E --> F["Xác thực, phân quyền, kiểm tra nghiệp vụ"]
    F --> G["Dùng API an toàn: SQL parameter, path ID, DOM text..."]
    G --> H["Encode đầu ra theo ngữ cảnh khi cần"]
```

Sơ đồ mô tả đường đi logic của dữ liệu. Trong thực tế, middleware xác thực có thể chạy trước hoặc song song với validation; điều quyết định là **mỗi lớp phải biết dữ liệu ở trạng thái nào**.

Hợp đồng ở biên nên trả lời được:

1. Thành phần nào đang được giải mã: path segment, query value, header chứa URL hay chuỗi URL đầy đủ?
2. Parser nào chịu trách nhiệm giải mã? Framework có giải mã route parameter hoặc query **sẵn** chưa?
3. Có chấp nhận ký tự phân tách đã mã hóa như `%2F`, `%3F` hoặc dấu `%` không?
4. Unicode được giải mã theo UTF-8 nghiêm ngặt hay có quy tắc khác được công bố?
5. Ứng dụng kiểm tra quyền trên **giá trị đã được hiểu thống nhất** hay trên biểu diễn thô?
6. Sau khi hợp lệ, dữ liệu sẽ đi đến điểm sử dụng nào và cần biện pháp bảo vệ nào?

**Không được gọi `decodeURIComponent` nhiều lần chỉ để “làm sạch hơn”.** Một parser query có thể đã giải mã giá trị; gọi thêm lần nữa sẽ đổi nội dung người dùng và tạo điều kiện vượt kiểm tra. Khi cần lưu dấu vết, nên giữ riêng bản raw phục vụ quan sát an toàn và một bản giá trị đã được parser xử lý với hợp đồng rõ ràng.

## 4. Double decoding: lỗi kinh điển trong kiểm soát dữ liệu

Một chuỗi có thể được mã hóa hai lớp. Ví dụ:

```text
Input             : %252e%252e%252f
Giải mã lần thứ 1 : %2e%2e%2f
Giải mã lần thứ 2 : ../
```

Trong bước thứ nhất, `%25` trở thành dấu `%`; ở bước thứ hai, những chuỗi `%2e` và `%2f` mới được hiểu thành dấu chấm và gạch chéo. Nếu bộ lọc của gateway kiểm tra sau một lần giải mã nhưng dịch vụ phía sau lại giải mã tiếp, giá trị mà dịch vụ **sử dụng** có thể khác hẳn giá trị mà gateway **đã chấp nhận**.

Một số chuỗi hữu ích cho việc hiểu cơ chế:

| Input | Sau một lần percent-decoding | Sau hai lần | Ý nghĩa |
| --- | --- | --- | --- |
| `%2e%2e%2f` | `../` | `../` | Chứa ký tự di chuyển lên thư mục |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Dấu phân tách xuất hiện ở lần hai |
| `%2f` | `/` | `/` | Có thể ảnh hưởng phân đoạn path |
| `%252f` | `%2f` | `/` | Gạch chéo bị che bởi một lớp mã hóa |
| `%2527` | `%27` | `'` | Dấu nháy có thể xuất hiện sau lần hai |
| `%253Cscript%253E` | `%3Cscript%3E` | `<script>` | Markup xuất hiện sau giải mã tiếp |

Không thể kết luận dữ liệu an toàn chỉ vì “đã không thấy `../` hoặc `<`” trong biểu diễn ban đầu. Bộ kiểm tra và nơi tiêu thụ phải dùng **cùng một giá trị đã giải mã theo hợp đồng**, rồi xử lý an toàn theo ngữ cảnh.

Ví dụ mã dễ mắc lỗi:

```js
// GIẢ ĐỊNH req.query.name đã được framework parse và giải mã.
const name = req.query.name;

if (typeof name === "string" && !name.includes("../")) {
  const decodedAgain = decodeURIComponent(name); // SAI: decode lần nữa
  // Dùng decodedAgain làm đường dẫn hoặc biểu thức truy vấn.
}
```

Với dữ liệu ban đầu mã hóa hai lớp, `name` có thể là `%2e%2e%2f`. Bộ kiểm tra không thấy `../`, nhưng `decodedAgain` trở thành `../`. Cách sửa là **bỏ giải mã lặp**, kiểm tra trực tiếp giá trị parser đã cung cấp và dùng chiến lược truy cập tài nguyên không phụ thuộc vào đường dẫn do client chọn.

Điều đó không có nghĩa cứ gặp ký tự `%` là phải từ chối toàn bộ input. Ví dụ `50% discount` là một chuỗi văn bản bình thường. Quyết định cho phép hay từ chối `%` phụ thuộc vào hợp đồng và điểm sử dụng; vấn đề cốt lõi là **không diễn giải lại dữ liệu một cách âm thầm**.

## 5. Path traversal: khi giải mã thay đổi cách hiểu đường dẫn

Xét API tải tài liệu dùng tham số tên tệp:

```http
GET /download?file=%2e%2e%2fprivate%2fconfig.yml HTTP/1.1
Host: api.example.test
```

Sau khi query parser giải mã, `file` là `../private/config.yml`. Nếu backend nối chuỗi này vào đường dẫn thư mục công khai, quá trình chuẩn hóa đường dẫn có thể đưa kết quả **ra ngoài thư mục được phép**.

```js
// KHÔNG AN TOÀN: fileName do client điều khiển.
const fileName = req.query.file;
const fullPath = "/srv/public/" + fileName;
// Sau đó gọi thư viện file để đọc fullPath.
```

Điều cần phòng vệ:

- Tách **định danh tài nguyên** (ID tài liệu) khỏi **đường dẫn lưu trữ**. Client chọn ID; server tra metadata và khóa lưu trữ do server quản lý.
- Kiểm tra quyền của người gọi đối với tài liệu trước khi đọc.
- Nếu nghiệp vụ thật sự cần xử lý đường dẫn, định nghĩa rõ cách giải mã và chuẩn hóa, kiểm tra đường dẫn kết quả nằm trong thư mục cho phép bằng API filesystem phù hợp.
- Đừng dựa riêng vào `startsWith("/srv/public")`: `/srv/publicity` cũng có cùng tiền tố chuỗi. Cần kiểm tra ranh giới path segment, symlink, đường dẫn tuyệt đối và khác biệt nền tảng.
- Symlink và thay đổi filesystem đồng thời có thể khiến kiểm tra path dạng chuỗi không đủ. Ở môi trường nhạy cảm, dùng API mở file giới hạn theo thư mục gốc hoặc thiết kế lưu trữ qua ID.

Ví dụ định tuyến theo ID thay vì tên đường dẫn:

```js
// Ví dụ Express + PostgreSQL; requireAuth đã xác minh phiên.
app.get("/files/:id/download", requireAuth, async (req, res, next) => {
  const id = req.params.id;
  if (typeof id !== "string" || !/^[a-fA-F0-9]{32}$/.test(id)) {
    return res.status(400).json({ code: "INVALID_FILE_ID" });
  }

  try {
    const result = await db.query(
      "SELECT storage_key FROM files WHERE id = $1 AND owner_id = $2",
      [id, req.auth.userId]
    );
    if (result.rowCount === 0) return res.sendStatus(404);

    // storage_key do hệ thống tạo và quản lý, không nhận từ request URL.
    const file = await fileStore.openByKey(result.rows[0].storage_key);
    return file.pipe(res);
  } catch (error) {
    return next(error);
  }
});
```

`requireAuth`, `db` và `fileStore` là các thành phần giả định. Ví dụ tập trung vào ranh giới giữa URL đầu vào và tên tệp lưu trữ: ID phải được kiểm tra, truy vấn phải tham số hóa và quyền truy cập phải gắn với phiên được xác minh. Trong sản phẩm thật cần thêm xử lý stream lỗi, metadata phản hồi và các kiểm soát lưu trữ thích hợp.

### Đường dẫn và phân đoạn đã mã hóa

Encoded slash `%2F`, encoded backslash `%5C` và dot segment `%2E` có thể được mỗi web server/framework xử lý khác nhau. Chẳng hạn gateway có thể giữ `%2F` nguyên dạng để định tuyến, trong khi framework lại giải mã thành `/` trong biến route. Nếu chính sách ở gateway áp dụng cho route khác với route mà backend xử lý, kiểm tra quyền theo đường dẫn có thể sai.

Vì vậy, cần thử nghiệm **giá trị được nhìn thấy tại từng tầng**, không chỉ nhìn chuỗi URL trên trình duyệt. Với API không có nhu cầu dùng ký tự phân đoạn đã mã hóa bên trong identifier, việc từ chối những dạng path mơ hồ từ biên mạng thường giúp giảm diện tích rủi ro.

## 6. Query parameter pollution và cách parse không thống nhất

Không chỉ phần trăm mới gây nhập nhằng. Một URL có thể chứa cùng tham số nhiều lần:

```http
GET /search?role=user&role=admin HTTP/1.1
Host: api.example.test
```

Tùy parser, giá trị có thể là phần tử đầu, phần tử cuối, một mảng hoặc danh sách. Nếu gateway chỉ kiểm tra `role=user` nhưng backend lấy giá trị cuối `admin`, chính sách ở hai tầng đã khác nhau. Đây là **HTTP parameter pollution**, có thể kết hợp với các chuỗi percent-encode để làm phức tạp hành vi của parser.

Đối với tham số được thiết kế nhận **một giá trị**, áp dụng chính sách nhất quán:

```js
const url = new URL(req.url, "https://api.example.test");
const roles = url.searchParams.getAll("role");

if (roles.length !== 1 || !["user", "viewer"].includes(roles[0])) {
  return res.status(400).json({ code: "INVALID_ROLE" });
}
```

Đoạn mã trên chỉ minh họa cách kiểm soát **một giá trị query**. Trường `role` trong một hệ thống thật **không được dùng để tự cấp quyền**: vai trò phải đến từ session/token được xác minh và cơ chế phân quyền server-side. Nếu tham số cho phép nhiều giá trị, hợp đồng phải định nghĩa rõ cách parse, số lượng, kiểu và ý nghĩa thứ tự.

Khi URL hoặc một phần URL được chuyển qua nhiều dịch vụ, không nên nối lại chuỗi query bằng tay sau khi đã giải mã. Dùng URL builder để tạo URL mới, giữ dữ liệu như dữ liệu:

```js
const target = new URL("/search", "https://app.example.test");
target.searchParams.set("q", "red&blue");
target.searchParams.set("page", "2");
// target.search tự mã hóa dấu & trong giá trị q.
```

Nếu ghép `"q=" + decodedValue` vào URL, ký tự `&`, `=` hay `#` trong giá trị có thể làm thay đổi cấu trúc URL mới.

## 7. Unicode, bộ mã ký tự và URL decoding

Percent-encoding ở mức URL hoạt động trên **byte**. Để biến các byte thành ký tự, hệ thống còn phải giải mã theo character encoding, thông thường là UTF-8. Ví dụ:

```js
decodeURIComponent("%C3%A9"); // "é"
decodeURIComponent("%E9");    // ném URIError: byte này không tạo UTF-8 hợp lệ
```

Các tình huống cần chú ý:

- Chuỗi percent-encoding bị hỏng như `%2`, `%GG` hoặc byte UTF-8 không hợp lệ cần được **từ chối có kiểm soát** theo chính sách parser. Không tự sửa bằng cách lặng lẽ bỏ byte rồi chuyển tiếp giá trị khác.
- Hai chuỗi Unicode có thể hiển thị giống nhau nhưng có biểu diễn khác, ví dụ ký tự `é` dạng tổ hợp và `e` + dấu thanh kết hợp. Nếu nghiệp vụ đòi hỏi so sánh theo dạng chuẩn, cần thống nhất Unicode normalization, thường là NFC, **sau khi có chuỗi Unicode hợp lệ**.
- NFKC có thể biến đổi nhiều ký tự tương thích thành biểu diễn khác, vì vậy chỉ dùng khi yêu cầu nghiệp vụ được xác định rõ; không áp dụng mặc định lên mọi password, token, chữ ký hay định danh.
- Đổi chữ hoa/thường của URL là việc phụ thuộc thành phần: tên host không phân biệt hoa/thường theo DNS, nhưng path và giá trị query có thể phân biệt. Không `toLowerCase()` toàn bộ URL trước khi quyết định quyền.
- Kiểm tra độ dài cần nêu rõ đang tính theo byte, code unit, code point hay ký tự hiển thị. Một giá trị có thể ngắn về số ký tự nhưng dài về số byte UTF-8.

Đặc biệt, **token, chữ ký số, OAuth state và các giá trị bí mật** thường có quy tắc byte-level hoặc ASCII nghiêm ngặt. Thay đổi biểu diễn, chuẩn hóa Unicode hoặc giải mã lặp trước khi so sánh có thể làm hỏng xác minh hoặc tạo khác biệt giữa các dịch vụ.

## 8. Từ URL decoding đến các dạng injection

URL decoding nằm **trước** nhiều điểm sử dụng có ngữ pháp riêng. Một giá trị đã giải mã đúng vẫn có thể chứa ký tự có ý nghĩa đặc biệt tại điểm sử dụng:

| Điểm sử dụng | Ví dụ sau giải mã | Rủi ro nếu ghép thành cú pháp | Phòng vệ chính |
| --- | --- | --- | --- |
| SQL | Chuỗi chứa dấu nháy và toán tử | SQL injection nếu nối vào câu SQL | Prepared statement, tham số hóa giá trị |
| NoSQL | JSON/text điều khiển cấu trúc filter | NoSQL operator injection khi chuyển object tùy ý vào query | Kiểm tra kiểu/schema, dựng filter bằng code server |
| OS shell | Chuỗi chứa ký tự điều khiển lệnh | Command injection nếu ghép vào shell string | API thư viện hoặc tiến trình `shell: false`, allowlist đối số |
| LDAP/XPath | Ký tự đặc biệt trong filter/biểu thức | Chèn điều kiện mới vào filter/expression | Builder/escaping đúng ngữ pháp và điểm đặt |
| Template | Biểu thức theo cú pháp template engine | Server-side template injection | Tên template cố định, dữ liệu là biến, autoescape |
| HTML/DOM | `%3Cscript%3E` thành markup | XSS nếu đưa vào HTML dưới dạng mã | `textContent`, output encoding theo ngữ cảnh |
| Redirect/URL fetch | URL đến host ngoài ý muốn | Open redirect hoặc SSRF theo điểm sử dụng | Parse URL và kiểm tra đích/host/IP theo chính sách |
| LLM/agent | Đoạn văn được mã hóa thành lời chỉ dẫn | Prompt injection nếu dữ liệu được coi là lệnh có quyền cao | Tách dữ liệu khỏi chỉ dẫn, giới hạn quyền công cụ |

Ví dụ từ query đến SQL:

```js
// url.searchParams.get() đã trả về giá trị query được giải mã.
const url = new URL(req.url, "https://api.example.test");
const values = url.searchParams.getAll("q");
if (values.length !== 1 || values[0].length > 100) {
  return res.status(400).json({ code: "INVALID_QUERY" });
}

const q = values[0];
const rows = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1",
  ["%" + q + "%"]
);
```

Nếu query chứa `%27`, giá trị `q` có thể chứa dấu nháy đơn `'`; nó vẫn chỉ là **giá trị SQL parameter**. Nếu nghiệp vụ muốn tìm ký tự `%` và `_` theo nghĩa nguyên văn, cần thêm quy tắc escape wildcard cho `LIKE`, nhưng đó là vấn đề **ngữ nghĩa tìm kiếm**, không phải thay thế SQL parameterization.

Tương tự, `%3Cscript%3E` trở thành `<script>` khi parser giải mã; nếu hiển thị `q` qua DOM API `textContent`, nội dung được hiển thị như văn bản. Không được nối trực tiếp giá trị này vào `innerHTML`.

**URL encoding không phải là biện pháp khử injection tổng quát.** Encode URI chỉ bảo vệ cách biểu diễn khi vận chuyển trong URL. Khi dữ liệu đi tới SQL, HTML, shell hay template, phải áp dụng biện pháp chuyên biệt cho **sink** đó. Không thể “encode một lần để an toàn ở mọi nơi”.

## 9. Các tầng hạ tầng phải thống nhất cách hiểu request

Một request thực tế có thể đi qua nhiều thành phần:

```mermaid
flowchart LR
    U["Client"] --> C["CDN/WAF"]
    C --> P["Reverse proxy/API gateway"]
    P --> R["Router/framework"]
    R --> A["Code nghiệp vụ"]
    A --> S["Filesystem/SQL/HTML/AI"]
```

Mỗi thành phần có thể có parser, chế độ giải mã, quy tắc slash, chuẩn hóa dot segment và cơ chế khớp route khác nhau. Các vấn đề thường gặp:

1. CDN kiểm tra một path đã giải mã, nhưng proxy chuyển tiếp raw path hoặc giải mã tiếp.
2. Gateway áp dụng chính sách quyền trên `/api/user/%2Fadmin`, còn framework nhận một đường dẫn có dấu `/` thật và khớp route khác.
3. Lớp cache dùng một cache key khác với cách backend xác định tài nguyên, dẫn đến cache poisoning hoặc trả dữ liệu sai người dùng.
4. Một service chuyển giá trị query đã giải mã sang URL khác bằng cách nối chuỗi, làm `&` hoặc `#` trở thành dấu phân cách mới.
5. Logger hoặc hệ thống bảo mật chỉ nhìn raw URL, còn nghiệp vụ dùng giá trị đã decode nhiều lần; tín hiệu giám sát không phản ánh hành vi thực.

Biện pháp tổ chức:

- Xác định rõ **tầng nào parse/normalize route** và bảo đảm routing/authorization dùng cùng biểu diễn.
- Cấu hình chính sách đối với encoded slash, backslash, dot segment, escape sequence sai và các dạng mơ hồ theo hành vi thực của stack.
- Tránh giải mã bổ sung trong service khi framework đã cung cấp dữ liệu đã parse; hạn chế truyền chuỗi URL thô giữa các tầng.
- Nếu proxy hoặc cache cần khóa chính sách theo URL, kiểm thử đồng nhất kết quả giữa các tầng với những biến thể encoding được phép.
- Ghi log có cấu trúc cho request identifier và đường dẫn/route đã xử lý; tránh ghi lại token hoặc dữ liệu nhạy cảm, và không hiển thị raw input thành HTML không escape.

Trong các API có yêu cầu bảo mật cao, có thể lựa chọn **từ chối biểu diễn mơ hồ** thay vì cố diễn giải linh hoạt. Tuy nhiên phải quyết định theo hợp đồng cụ thể để không vô tình cấm dữ liệu hợp lệ như chuỗi chứa `%` hoặc ký tự có dấu.

## 10. Thiết kế một hợp đồng parse và validation cụ thể

Giả sử API tìm kiếm sản phẩm hỗ trợ `GET /search?q=...&page=...`. Các quy tắc có thể là:

1. Backend dùng URL parser chuẩn để lấy đúng một giá trị `q` và đúng một giá trị `page`.
2. Parser xử lý percent-decoding và quy tắc form query `+` khi lấy query value; backend **không decode lần nữa**.
3. `q` là string Unicode hợp lệ, không rỗng, tối đa 100 code point; chuẩn hóa NFC nếu hợp đồng tìm kiếm quy định.
4. `page` được parse từ string thập phân dương với giới hạn rõ ràng; không chấp nhận array, object hoặc chuỗi mơ hồ.
5. Truy vấn tìm kiếm được tạo bằng SQL parameter, có giới hạn kết quả; API xác thực/phân quyền nếu dữ liệu yêu cầu.

Ví dụ Node.js:

```js
function parseSearchRequest(rawRequestUrl) {
  const url = new URL(rawRequestUrl, "https://api.example.test");
  const queryValues = url.searchParams.getAll("q");
  const pageValues = url.searchParams.getAll("page");

  if (queryValues.length !== 1 || pageValues.length !== 1) {
    throw new Error("q và page phải xuất hiện đúng một lần");
  }

  // URLSearchParams đã xử lý percent decoding của query.
  // Không gọi decodeURIComponent(queryValues[0]) một lần nữa.
  const q = queryValues[0].normalize("NFC");
  if (q.length === 0 || [...q].length > 100) {
    throw new Error("q không hợp lệ");
  }

  const rawPage = pageValues[0];
  if (!/^[1-9][0-9]{0,4}$/.test(rawPage)) {
    throw new Error("page không hợp lệ");
  }

  const page = Number(rawPage);
  if (!Number.isSafeInteger(page) || page > 1000) {
    throw new Error("page vượt giới hạn");
  }
  return { q, page };
}
```

Đây là ví dụ **hợp đồng đầu vào**; nó không trực tiếp bảo đảm URL parser và HTTP server có cùng chính sách đối với mọi escape sequence sai. Khi triển khai cần kiểm tra hành vi thực của thư viện/parser, cấu hình từ chối request mơ hồ, giới hạn tổng độ dài URL và thống nhất xử lý lỗi thành phản hồi 4xx. Trong ví dụ, `normalize("NFC")` chỉ dùng vì giả định nghiệp vụ tìm kiếm cho phép chuẩn hóa này; không nên áp dụng cho token và chữ ký.

Nếu API nhận URL làm dữ liệu, chẳng hạn `?target=https%3A%2F%2Fexample.com`, quy trình có thêm bước: lấy query value đã decode, dùng URL parser để parse **giá trị URL như một đối tượng riêng**, sau đó kiểm tra scheme, host, port, quyền truy cập mạng, redirect và đích cuối theo chính sách SSRF/open redirect. Đây là **phân tích một URL lồng nhau theo yêu cầu nghiệp vụ**, không phải giải mã phần trăm tùy tiện lần hai.

## 11. Bộ kiểm thử URL decoding và canonicalization

Chỉ dùng môi trường và endpoint kiểm thử được phép. Quan sát **giá trị ở backend sau parser**, route được khớp, kết quả phân quyền và tác động cuối cùng, không chỉ mã HTTP. Các tình huống cần kiểm tra:

| Ca kiểm thử | Ví dụ đầu vào | Điều mong đợi |
| --- | --- | --- |
| Ký tự cơ bản | `q=hello%20world` | Parser trả `hello world`; không còn bước decode thừa |
| Dấu cộng trong query | `q=a+b`, `q=a%2Bb` | Lần lượt là `a b` và `a+b` khi theo form query |
| Dấu `&` được mã hóa | `q=red%26blue` | Chỉ có một tham số `q` với giá trị `red&blue` |
| Encoded slash | `/items/a%2Fb` | Quy tắc route nhất quán; không bị chuyển sang route khác ngoài dự kiến |
| Dot segment mã hóa | `file=%2e%2e%2fsecret` | Không đọc ngoài phạm vi tài nguyên được cấp quyền |
| Double encoding | `file=%252e%252e%252fsecret` | Không bị decode lần hai để vượt kiểm tra |
| Dấu nháy trong query | `q=%27` hoặc `q=%2527` | Không gây SQL injection; truy vấn dùng parameter |
| HTML đã mã hóa | `q=%3Cscript%3E` | Khi hiển thị, chỉ là văn bản nhờ output encoding/DOM text |
| Escape lỗi | `q=%GG`, `q=%2` | Bị từ chối hoặc xử lý theo chính sách parser nhất quán, không tự decode nhiều lần |
| UTF-8 | `q=%C3%A9` | Diễn giải đúng Unicode; chính sách normalization rõ ràng |
| UTF-8 không hợp lệ | `q=%E9` | Không âm thầm đổi thành chuỗi khác rồi bypass kiểm tra |
| Query lặp | `?page=1&page=2` | Từ chối nếu hợp đồng chỉ cho một giá trị |
| Path/raw khác nhau | `/a/../b`, `/a/%2e%2e/b` | Quyết định route và quyền thống nhất tại gateway/backend |
| Đường dẫn lồng nhau | URL được truyền như giá trị `target` | Parse và áp chính sách URL đích; không nối string hoặc tải tùy ý |

Khi viết test, nên ghi nhận **raw request target, kết quả parser và định danh route/tài nguyên được chọn** bằng cơ chế quan sát nội bộ (che thông tin nhạy cảm). Với path, một số HTTP client tự rút gọn đoạn `.` hoặc `..`; cần bảo đảm client kiểm thử thực sự gửi chính xác biến thể được mô tả.

Ví dụ gọi API kiểm thử với curl:

```bash
# Một ký tự dấu nháy đã percent-encode trong query.
curl -i "https://api.example.test/search?q=%27&page=1"

# Ví dụ double encoding trong path; chỉ sử dụng ở môi trường kiểm thử.
# --path-as-is ngăn curl tự chuẩn hóa một số dot segment.
curl --path-as-is -i "https://api.example.test/files/%252e%252e%252fsecret"
```

Các ca kiểm thử sâu hơn nên bao gồm property-based testing/fuzzing cho tổ hợp `%`, byte UTF-8, ký tự phân tách, query trùng, URL quá dài và nhiều bước chuyển tiếp. Một kết quả HTTP 400 chưa đủ kết luận nếu có đường đi khác tới cùng tài nguyên; cần xác minh đường truy cập thực tế và các tầng trung gian.

## 12. Bài tập tình huống: gateway và dịch vụ tải file

Hệ thống gồm gateway và một dịch vụ `GET /download?name=...`. Gateway giải mã query một lần rồi cấm giá trị chứa `../`. Dịch vụ nhận giá trị đã chuyển tiếp và gọi `decodeURIComponent(name)` trước khi nối với `/srv/public/`.

Một request thử nghiệm có tham số:

```text
name=%252e%252e%252fprivate%252fsecrets.txt
```

**Câu hỏi:** Gateway và dịch vụ có thể nhìn thấy những giá trị nào? Vì sao bộ lọc ở gateway không đủ? Đề xuất thiết kế an toàn hơn, kể cả với trường hợp đường dẫn chứa symlink.

**Gợi ý đáp án:**

1. Sau một lần giải mã, giá trị là `%2e%2e%2fprivate%2fsecrets.txt`; kiểm tra chuỗi `../` có thể không phát hiện đường dẫn vượt thư mục.
2. Nếu dịch vụ giải mã lần nữa, giá trị thành `../private/secrets.txt`. Khi đem nối vào path, một bộ xử lý filesystem có thể di chuyển ra ngoài `/srv/public/`.
3. Định nghĩa rõ giá trị nào đã được giải mã ở gateway/framework, bỏ giải mã lặp và thống nhất chính sách trước khi route/authorization.
4. Sử dụng ID tài liệu hoặc storage key do backend quản lý; truy vấn quyền sở hữu bằng ID và chỉ mở tệp được phép. Không chuyển raw path từ client thành đường dẫn hệ thống.
5. Nếu bắt buộc truy cập path, cần canonicalize/resolve theo API filesystem, kiểm tra confinement thực sự và xem xét symlink, race condition cùng chính sách của hệ điều hành; kiểm tra tiền tố chuỗi đơn giản không đủ.
6. Thêm test cho các dạng mã hóa một lớp, hai lớp, encoded slash, query lặp, UTF-8 bất thường và khác biệt cách parse giữa gateway/backend.

## Ghi nhớ

URL decoding là bước giải nghĩa dữ liệu khi truyền qua URL, **không phải bộ lọc bảo mật hoặc cơ chế khử injection**. Điều quan trọng là ứng dụng biết chính xác **thành phần nào được giải mã, bởi ai và mấy lần**, để bộ kiểm tra và nơi sử dụng cùng nhìn thấy một giá trị nhất quán. Định tuyến, validation, phân quyền và xử lý sink phải dựa trên hợp đồng đó; SQL parameterization, output encoding, API filesystem an toàn và các kiểm soát theo ngữ cảnh vẫn là những lớp bảo vệ bắt buộc.
