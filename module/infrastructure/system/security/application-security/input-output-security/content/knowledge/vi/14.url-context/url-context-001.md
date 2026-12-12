# Percent encoding cho parameter value

## Mục tiêu và phạm vi

Query parameter thường mang dữ liệu do client kiểm soát: từ khóa tìm kiếm, tên hiển thị, bộ lọc, mã tham chiếu hoặc một URL callback. Nếu ghép giá trị đó trực tiếp vào query string, các ký tự như `&`, `=`, `#`, `?`, `%` hoặc dấu cách có thể bị hiểu là dấu phân cách hay cú pháp URL thay vì dữ liệu. Percent encoding giúp biểu diễn byte của một giá trị thành các nhóm `%HH` để parser không nhầm nội dung của value với cấu trúc query.

Bài học thuộc chương **URL context** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Trong phạm vi này, cần biết cách encode đúng từng parameter value, parse và decode đúng một lần, đồng thời không nhầm percent encoding với validation URL, kiểm tra quyền hoặc HTML encoding.

Percent encoding là biểu diễn dữ liệu trong URL. Nó không mã hóa bí mật, không làm một URL trở thành đáng tin cậy và không tự ngăn XSS, open redirect, SSRF hoặc injection ở sink khác. Sau khi parser khôi phục parameter value, ứng dụng vẫn phải validate theo schema, kiểm tra quyền và dùng API an toàn tại nơi sử dụng.

## 1. Cấu trúc query string và vai trò của parameter value

Một URL có thể chứa path, query và fragment. Query thường bắt đầu bằng `?`; các cặp key/value thường được phân tách bằng `&`, còn key và value thường được phân tách bằng `=`:

```text
https://app.example/search?q=coffee&page=2#results
                         │       │       └─ fragment
                         │       └─ parameter page = 2
                         └─ parameter q = coffee
```

Trong ví dụ này, `&` và `=` là ký tự cấu trúc của query. Nếu giá trị `q` là `tea&role=admin` mà ghép thẳng vào URL:

```text
/search?q=tea&role=admin
```

parser có thể hiểu thành hai parameter: `q=tea` và `role=admin`. Nếu `&` thuộc dữ liệu của `q`, nó phải được encode thành `%26`; dấu `=` bên trong value cũng phải được encode thành `%3D`.

Ví dụ đúng:

```text
/search?q=tea%26role%3Dadmin
```

Sau khi query parser decode đúng một lần, ứng dụng nhận lại value `tea&role=admin` như dữ liệu của parameter `q`, không phải một parameter mới.

### 1.1. Parameter value và parameter name

Key và value đều là thành phần dữ liệu và cần được đưa vào URL bằng API phù hợp. Không cho client tự tạo tên parameter đặc quyền bằng cách nối chuỗi. Với parameter name do ứng dụng kiểm soát, dùng tên cố định. Nếu tên được client chọn, giới hạn bằng allowlist và vẫn dùng URL API để serialize.

Không dùng một chuỗi query thô để quyết định quyền. Ví dụ `role=admin`, `tenantId=...` hoặc `isPaid=true` trong query không phải bằng chứng về vai trò, tenant hay trạng thái thanh toán. Server phải lấy danh tính từ principal đã xác thực và kiểm tra quyền trên tài nguyên.

## 2. Percent encoding hoạt động như thế nào

Percent encoding biểu diễn một byte bằng dấu `%` theo sau là hai chữ số thập lục phân. Ví dụ byte `0x26` (ký tự `&`) được biểu diễn thành `%26`; byte `0x20` (dấu cách) thành `%20` trong percent encoding thông thường.

Với văn bản Unicode, quy trình là:

1. Chuyển value thành byte theo encoding được giao thức quy định, thông thường là UTF-8.
2. Giữ nguyên các byte/ký tự được phép trong component theo quy tắc của API.
3. Biểu diễn các byte cần escape bằng `%HH`.

Ví dụ UTF-8:

| Giá trị | Byte UTF-8 | Percent-encoded (minh họa) |
| --- | --- | --- |
| `A` | `41` | `A` |
| Dấu cách | `20` | `%20` |
| `&` | `26` | `%26` |
| `=` | `3D` | `%3D` |
| `+` | `2B` | `%2B` |
| `#` | `23` | `%23` |
| `ế` | `E1 BA BF` | `%E1%BA%BF` |

Phần trăm trong `%HH` thường dùng chữ số hex hoa hoặc thường đều được parser chấp nhận; serializer thường tạo dạng chữ hoa để biểu diễn nhất quán. Mỗi `%HH` đại diện cho một byte, không nhất thiết là một ký tự Unicode hoàn chỉnh. Một ký tự UTF-8 nhiều byte sẽ trở thành nhiều nhóm `%HH`.

Percent encoding áp dụng cho từng component. Không encode toàn bộ URL vì các dấu phân cách cấu trúc như `:`, `/`, `?`, `&` và `=` phải được giữ ở vị trí phù hợp để URL còn cấu trúc hợp lệ.

## 3. Query parameter và form-urlencoded

Trong thực tế web, query parameter thường được xử lý theo quy tắc `application/x-www-form-urlencoded`, cũng là quy tắc mà `URLSearchParams` của trình duyệt sử dụng khi serialize query:

- Dấu cách được serialize thành `+`.
- Dấu cộng literal `+` được encode thành `%2B`.
- Các ký tự phân cách như `&` và `=` trong value được percent-encode.
- Byte UTF-8 được biểu diễn bằng các nhóm `%HH` khi cần.

Điều này khác với cách nhiều người hiểu percent encoding chung, trong đó dấu cách thường được viết là `%20`. Cả `%20` và `+` có thể biểu diễn dấu cách trong ngữ cảnh form-urlencoded, nhưng `+` không phải lúc nào cũng có nghĩa là dấu cách trong mọi URI parser.

| Query thô | Khi parse theo form-urlencoded |
| --- | --- |
| `q=hello+world` | `q` là `hello world` |
| `q=hello%20world` | `q` là `hello world` |
| `q=C%2B%2B` | `q` là `C++` |
| `q=C++` | `q` thường là `C  ` theo quy tắc form-urlencoded |
| `q=A%26B` | `q` là `A&B` |

Vì vậy, nếu value cần chứa dấu cộng literal, phải encode thành `%2B`. Không tự thay dấu cách bằng `+` hoặc `%20` bằng thao tác chuỗi khi đã có URL API quản lý serialization.

### 3.1. Dùng URLSearchParams trong JavaScript

`URLSearchParams` nhận giá trị thô và tự encode khi serialize:

```js
const url = new URL("https://app.example/search");
url.searchParams.set("q", "C++ & trà sữa");
url.searchParams.set("page", "2");

console.log(url.toString());
// https://app.example/search?q=C%2B%2B+%26+tr%C3%A0+s%E1%BB%AFa&page=2
```

Đừng gọi `encodeURIComponent()` trước khi đưa value vào `searchParams.set()`. Nếu value đã thành `C%2B%2B`, URLSearchParams sẽ coi dấu `%` là dữ liệu và encode nó thành `%25`, tạo ra `C%252B%252B`. Sau một lần parse, server nhận chuỗi literal `C%2B%2B` thay vì `C++`.

### 3.2. Dùng URLSearchParams để parse

Ở phía nhận, parser cũng decode parameter theo quy tắc form-urlencoded:

```js
const url = new URL(request.url);
const query = url.searchParams;

const searchTerm = query.get("q");
const pageValues = query.getAll("page");
```

`get()` trả về giá trị đầu tiên nếu key lặp; `getAll()` trả về tất cả giá trị. Ứng dụng cần quy định cách xử lý parameter trùng lặp. Với parameter ảnh hưởng đến quyền, redirect, tenant hoặc trạng thái nghiệp vụ, thường nên từ chối trường hợp có nhiều giá trị thay vì để proxy, framework và ứng dụng chọn first/last khác nhau.

## 4. Encode đúng value, không encode cả URL

Giả sử cần tạo URL tìm kiếm có value chứa `&`, `#` và dấu cách. Cách ghép chuỗi trực tiếp dễ làm thay đổi cấu trúc:

```js
// Không an toàn: q có thể chứa dấu phân cách query hoặc fragment.
const href = "/search?q=" + userInput;
```

Thay bằng URL API:

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", userInput);
const href = url.toString();
```

URL API chịu trách nhiệm đặt value vào đúng component và serialize. Ứng dụng vẫn cần kiểm tra URL base và quyền điều hướng nếu URL được dùng làm redirect hoặc link ngoài.

### 4.1. Khi parameter value bản thân là một URL

Đôi khi một parameter mang một URL khác, ví dụ callback hoặc return target. URL bên trong là value của parameter bên ngoài; do đó hãy parse/validate URL bên trong theo chính sách riêng, sau đó đưa chuỗi URL đó làm value thô cho URL API bên ngoài:

```js
const returnTarget = new URL(candidateReturnUrl);

if (returnTarget.protocol !== "https:" ||
    returnTarget.origin !== "https://portal.example") {
  throw new Error("Redirect target is not allowed");
}

const outer = new URL("https://app.example/continue");
outer.searchParams.set("returnTo", returnTarget.toString());
```

URLSearchParams sẽ percent-encode dấu `:`, `/`, `?`, `&` và các ký tự cần thiết của URL bên trong để nó nằm nguyên vẹn trong một parameter value. Khi server parse URL bên ngoài một lần, `returnTo` trở lại thành chuỗi URL bên trong. Sau đó ứng dụng parse URL đó và kiểm tra lại allowlist trước khi redirect.

Percent encoding không chứng minh `returnTo` đáng tin cậy. Kẻ tấn công có thể encode hoàn toàn đúng một URL tới domain độc hại. Redirect target cần kiểm tra scheme, host/origin, port và quy tắc path theo allowlist; ưu tiên ánh xạ một mã đích nội bộ sang URL cấu hình sẵn.

### 4.2. Path segment không giống query value

Query parameter value, path segment và toàn bộ URL có quy tắc khác nhau. `URLSearchParams` dành cho query. Nếu cần đặt dữ liệu vào một path segment, encode segment riêng bằng API phù hợp; không để dấu `/` trong input vô tình tạo thêm segment.

```js
const itemId = "folder/name?draft=true";
const url = new URL("https://app.example/items/");
url.pathname += encodeURIComponent(itemId);
```

Trong ứng dụng thực tế, cần tránh nối vào `pathname` theo cách làm thay đổi encoding đã có của các segment khác. Hãy dùng router/URL builder phù hợp và kiểm thử cách framework parse path. Không encode toàn bộ path hoặc toàn bộ URL như một value.

## 5. Decode đúng một lần và tránh double decoding

Percent encoding là biểu diễn byte trong một component. Khi parser nhận URL, nó thường percent-decode component theo hợp đồng của giao thức/framework. Sau bước đó, handler thường nhận value đã decode.

Ví dụ:

| Giá trị | Ý nghĩa qua các bước |
| --- | --- |
| `A&B` | Giá trị gốc có dấu `&`. |
| `A%26B` | Biểu diễn URL của giá trị `A&B`. |
| `A%2526B` | Biểu diễn URL của chuỗi literal `A%26B`. |

Một lần decode `A%2526B` cho kết quả `A%26B`. Nếu decode lần hai, kết quả trở thành `A&B`. Nếu lớp đầu đã validate chuỗi literal `%26` nhưng lớp sau decode thêm, giá trị sử dụng sẽ khác giá trị đã kiểm tra. Điều này có thể tạo parameter injection, path traversal hoặc bypass allowlist.

Quy tắc:

1. Xác định framework đã parse và decode query/path tới mức nào.
2. Dùng giá trị đã parse từ framework; không gọi `decodeURIComponent()` thêm nếu không có hợp đồng rõ ràng yêu cầu decode một lớp dữ liệu lồng nhau.
3. Nếu parameter value theo nghiệp vụ chứa một chuỗi percent-encoded khác, xử lý lớp bên trong như một định dạng riêng sau khi parse lớp URL bên ngoài; validate trước khi decode lớp đó.
4. Không lặp decode cho đến khi chuỗi không còn `%HH`.
5. Kiểm tra và từ chối percent escape sai định dạng theo chính sách parser; không tự sửa chuỗi lỗi theo cách khác nhau giữa các tầng.

Ví dụ lỗi thường gặp:

```js
// Framework đã parse query parameter thành giá trị.
const value = new URL(request.url).searchParams.get("path");

// Tránh: decode lần hai khi không có hợp đồng dữ liệu lồng nhau.
const path = decodeURIComponent(value ?? "");
```

Nếu client gửi literal `%2F` làm dữ liệu, serializer phải encode dấu `%` thành `%25`, tạo `%252F`. Sau một lần parse, ứng dụng nhận literal `%2F`. Decode lần hai sẽ biến nó thành `/`, có thể làm thay đổi ranh giới path.

## 6. Validate sau khi parse và decode

Percent encoding chỉ bảo vệ ranh giới cú pháp của component. Sau khi parser decode value, server vẫn phải kiểm tra:

- Kiểu dữ liệu và schema: chuỗi, số, enum, ngày hoặc mã định danh.
- Độ dài, kích thước và giới hạn số lượng parameter.
- Tập giá trị cho phép hoặc grammar cụ thể.
- Unicode, ký tự điều khiển và chính sách normalization nếu trường yêu cầu.
- Quy tắc nghiệp vụ, ví dụ page number dương và page size có giới hạn.
- Quyền truy cập vào tài nguyên được tham chiếu bởi value.

Không kiểm tra allowlist trên chuỗi percent-encoded thô rồi giả định giá trị sau decode giữ nguyên. Ví dụ, allowlist chỉ chấp nhận chữ cái có thể bị bypass nếu ứng dụng kiểm tra trước decode nhưng lớp sau decode thành dấu phân cách. Quy trình phải thống nhất: parser decode theo hợp đồng, validation chạy trên giá trị đã parse/canonicalize, rồi các lớp sau dùng chính giá trị đó.

### 6.1. Parameter pollution và key trùng lặp

Query có thể chứa cùng key nhiều lần:

```text
/transfer?account=100&account=200
```

Một thư viện có thể trả giá trị đầu tiên, thư viện khác trả giá trị cuối, còn một lớp khác giữ cả mảng. Nếu proxy kiểm tra `account=100` nhưng ứng dụng dùng `account=200`, quyết định bảo mật có thể bị bypass.

Đối với parameter quan trọng:

- Quy định key nào được phép lặp (ví dụ `tag`) và key nào phải duy nhất.
- Với key đơn trị như `redirect`, `tenant`, `role`, `amount` hoặc `account`, từ chối khi có nhiều giá trị.
- Dùng một parser thống nhất giữa gateway và ứng dụng; không parse raw query theo hai quy tắc khác nhau.
- Không lấy thứ tự parameter làm cơ chế phân quyền.

### 6.2. Percent escape không hợp lệ và UTF-8

Ví dụ `%`, `%2`, `%GG` không phải percent escape hoàn chỉnh. Sau khi giải mã các `%HH` thành byte, chuỗi byte cần tuân theo encoding được giao thức quy định, thông thường là UTF-8 cho dữ liệu văn bản.

Parser có thể khác nhau về việc từ chối, giữ nguyên hoặc thay thế escape sai và UTF-8 không hợp lệ. Chọn một chính sách rõ ràng ở ranh giới; với parameter ảnh hưởng tới định danh, đường dẫn, quyền hoặc routing, nên từ chối dữ liệu sai thay vì thay thế bằng ký tự khác. Không để proxy và backend có cách diễn giải khác nhau.

Không dùng `decodeURIComponent()` như một validator tổng quát rồi bỏ qua lỗi. Hàm có thể ném exception với escape sai hoặc chuỗi UTF-8 không hợp lệ; hãy bắt lỗi và trả phản hồi validation phù hợp, không lộ stack trace.

## 7. Percent encoding không phải bảo vệ cho mọi sink

Parameter value sau khi parse trở lại là dữ liệu. Khi dùng nó ở nơi khác, phải dùng cơ chế bảo vệ của sink đó:

| Nơi sử dụng | Cách xử lý | Vì sao percent encoding không đủ |
| --- | --- | --- |
| HTML text/attribute | Template auto-escaping hoặc DOM API như `textContent`/`setAttribute` | URL decoding khôi phục ký tự; HTML parser có grammar riêng. |
| JavaScript | Tránh nhúng vào source; dùng JSON/API và DOM API | Percent encoding không phải JavaScript string escaping. |
| URL redirect | Parse URL, allowlist scheme/host/origin/path và áp dụng chính sách redirect | URL độc hại vẫn có thể percent-encode hoàn toàn hợp lệ. |
| SQL | Prepared statement/parameterized query | Query value có thể chứa dấu nháy hoặc ký tự SQL sau decode. |
| Shell/process | API chuyên biệt và truyền đối số riêng; tránh shell | Percent encoding không ngăn shell diễn giải ký tự sau decode. |
| Log | Structured logger, escape control characters và redact secrets | Newline/control characters có thể hợp lệ sau decode và làm giả log. |

Ví dụ, query value `q=%3Cscript%3E` được parse thành `<script>`. Nếu hiển thị trong HTML, cần HTML text encoding hoặc `textContent`. Không được nghĩ rằng vì nó đã đi qua percent encoding nên có thể gán vào `innerHTML`.

## 8. Ví dụ end-to-end

Giả sử API tìm kiếm nhận `q` và `page`. Một luồng xử lý an toàn có thể là:

```ts
function parseSearchRequest(requestUrl: string) {
  const url = new URL(requestUrl, "https://app.example");
  const params = url.searchParams;

  // q là một giá trị đơn; từ chối parameter lặp để tránh parser ambiguity.
  const qValues = params.getAll("q");
  if (qValues.length !== 1) {
    throw validationError("q_must_appear_once");
  }

  const pageValues = params.getAll("page");
  if (pageValues.length > 1) {
    throw validationError("page_must_appear_at_most_once");
  }

  const q = qValues[0];
  if (q.length > 200) throw validationError("q_too_long");

  const rawPage = pageValues[0] ?? "1";
  if (!/^[0-9]+$/.test(rawPage)) {
    throw validationError("invalid_page");
  }
  const page = Number(rawPage);
  if (!Number.isSafeInteger(page) || page < 1 || page > 100) {
    throw validationError("page_out_of_range");
  }

  return { q, page };
}
```

Ví dụ minh họa giả định `requestUrl` đã được cung cấp bởi framework theo URL hợp lệ; ứng dụng thực tế nên dùng URL object của request và parser chuẩn mà framework đã cấu hình. `URLSearchParams` đã decode parameter. Không gọi `decodeURIComponent(q)` lần nữa. Sau đó, khi truy vấn database, dùng parameterized query; khi hiển thị `q`, dùng text API hoặc template auto-escaping.

Tạo link tương ứng:

```ts
function buildSearchUrl(q: string, page: number): string {
  const url = new URL("/search", "https://app.example");
  url.searchParams.set("q", q);
  url.searchParams.set("page", String(page));
  return url.toString();
}
```

Builder nhận value thô. Không truyền `encodeURIComponent(q)` vào `set()` vì URLSearchParams sẽ encode dấu `%` lần nữa.

## 9. Kiểm thử percent encoding

Kiểm thử nên xác nhận hai chiều: serializer tạo URL có cấu trúc đúng và parser khôi phục đúng value. Cũng cần kiểm tra input bất thường và hành vi parser thật của framework.

| Giá trị gốc | Query value mong đợi theo form-urlencoded | Giá trị sau parse |
| --- | --- | --- |
| `hello world` | `hello+world` | `hello world` |
| `C++` | `C%2B%2B` | `C++` |
| `A&B` | `A%26B` | `A&B` |
| `x=y` | `x%3Dy` | `x=y` |
| `100%` | `100%25` | `100%` |
| `a#b` | `a%23b` | `a#b` |
| `trà sữa` | `tr%C3%A0+s%E1%BB%AFa` | `trà sữa` |
| Literal `%2F` | `%252F` | `%2F` |

Các test cần bao gồm:

- Dấu phân cách `&`, `=`, `?`, `#`, dấu cộng `+`, dấu phần trăm `%` và dấu cách.
- Unicode tiếng Việt, emoji và chuỗi nhiều byte UTF-8.
- Escape sai như `%`, `%2`, `%GG`; UTF-8 sai sau percent decoding.
- Value chứa literal `%2F`, `%26` hoặc `%25` để xác nhận chỉ decode một lần.
- Query key trùng lặp, key không biết, parameter rỗng và parameter thiếu.
- URL lồng trong parameter, bao gồm host ngoài allowlist, scheme không hỗ trợ và port/path bất thường.
- So sánh hành vi giữa gateway, framework, service và cache key.
- Kiểm tra value đã parse khi đưa vào HTML, SQL, redirect và log.

Test round-trip với URL API:

```js
const samples = [
  "hello world",
  "C++ & trà sữa",
  "100%",
  "a#b?c=d",
  "%2F",
  "<script>alert(1)</script>"
];

for (const sample of samples) {
  const url = new URL("https://app.example/search");
  url.searchParams.set("q", sample);
  const parsed = new URL(url.toString());
  if (parsed.searchParams.get("q") !== sample) {
    throw new Error("Query value round-trip mismatch");
  }
}
```

Round-trip test chỉ xác minh encode/decode của component; nó không chứng minh redirect target an toàn, dữ liệu hợp lệ về nghiệp vụ hoặc sink cuối đã được bảo vệ.

## 10. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nối input trực tiếp vào `?q=` | `&`, `#` hoặc `=` có thể thay đổi cấu trúc query. | Dùng URL API/URLSearchParams. |
| Encode toàn bộ URL | Dấu phân cách cấu trúc bị mã hóa, URL không còn đúng. | Encode riêng parameter value hoặc path segment. |
| Encode trước rồi đưa vào URLSearchParams | `%` bị encode thành `%25`, tạo double encoding. | Đưa giá trị thô cho URL API. |
| Decode parameter hai lần | `%252F` có thể biến thành `/` sau lần decode ngoài dự kiến. | Tin parser boundary và decode đúng một lần. |
| Coi `+` luôn là dấu cộng | Trong form-urlencoded, `+` thường được parse thành dấu cách. | Dùng `%2B` cho dấu cộng literal và hiểu quy tắc parser. |
| Dùng percent encoding để “làm sạch” URL redirect | URL độc hại vẫn có thể encode hợp lệ. | Parse URL và allowlist scheme/host/origin/path. |
| Không xử lý key trùng lặp | Proxy và ứng dụng có thể chọn giá trị khác nhau. | Từ chối duplicate cho key đơn trị; quy định rõ key đa trị. |
| Validate chuỗi thô trước khi parser decode | Giá trị sau decode có thể khác giá trị đã kiểm tra. | Parse một lần rồi validate trên value đã parse/canonicalize. |
| Tin parameter xác định quyền | Client có thể sửa `role`, `tenant`, `account` hoặc `price`. | Lấy principal từ server và kiểm tra authorization độc lập. |
| Cho rằng URL-encoded value an toàn cho HTML/SQL/shell | Sink sẽ diễn giải dữ liệu sau decode theo grammar riêng. | Dùng output encoding hoặc API an toàn tại sink. |

## 11. Checklist review

- [ ] URL được xây dựng bằng parser/builder chuẩn; không ghép query bằng chuỗi input.
- [ ] Parameter name và value được đặt qua API component phù hợp.
- [ ] Non-ASCII text được mã hóa theo UTF-8; percent triplet biểu diễn đúng byte.
- [ ] Phân biệt quy tắc form-urlencoded (`+` là space) với percent encoding tổng quát; dấu cộng literal được biểu diễn `%2B` khi cần.
- [ ] Không encode toàn bộ URL khi chỉ cần encode query value hoặc path segment.
- [ ] Framework/parser decode đúng một lần; không có decode lặp ở middleware/service.
- [ ] Escape sai và UTF-8 không hợp lệ được xử lý nhất quán, ưu tiên từ chối ở dữ liệu nhạy cảm.
- [ ] Validation chạy trên value đã parse và canonicalize theo chính sách.
- [ ] Duplicate parameter có chính sách rõ; key đơn trị không bị parser chọn first/last mơ hồ.
- [ ] Redirect target được parse và kiểm tra allowlist độc lập với percent encoding.
- [ ] Parameter không được dùng làm danh tính, vai trò hoặc quyền nếu chưa xác minh ở server.
- [ ] Dữ liệu đã decode được bảo vệ lại theo sink HTML, JavaScript, SQL, shell và log.
- [ ] Có test round-trip cho dấu phân cách, `%`, `+`, Unicode, literal percent sequence, malformed escape và parameter trùng.

## Kết luận

Percent encoding giúp parameter value nằm nguyên vẹn trong query bằng cách biểu diễn các byte cần escape dưới dạng `%HH`; với web text, các byte Unicode thường được tạo từ UTF-8. Hãy dùng `URLSearchParams` hoặc URL builder để đặt giá trị thô, hiểu rõ quy tắc form-urlencoded trong đó `+` biểu diễn dấu cách, và chỉ decode tại parser boundary một lần. Sau khi decode, vẫn phải validate schema, xử lý parameter trùng lặp, kiểm tra quyền và bảo vệ đúng sink. Percent encoding giữ cấu trúc URL; nó không xác thực redirect target và không thay thế HTML encoding, parameterized SQL hay API process an toàn.
