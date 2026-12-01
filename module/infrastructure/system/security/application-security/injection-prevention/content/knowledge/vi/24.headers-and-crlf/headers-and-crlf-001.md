# HTTP header injection: khi dữ liệu không tin cậy vượt ranh giới phần đầu HTTP

## 1. HTTP header injection là gì?

**HTTP header injection** là nhóm lỗ hổng xảy ra khi dữ liệu chưa tin cậy được dùng để **tạo hoặc sửa cấu trúc HTTP headers** mà không giữ ranh giới giữa **giá trị dữ liệu** và **cú pháp giao thức**. Với HTTP/1.1, dấu xuống dòng dùng để kết thúc một dòng header được biểu diễn bằng cặp ký tự **CRLF**: carriage return (`\r`, byte `0D`) và line feed (`\n`, byte `0A`). Nếu một ứng dụng hoặc thành phần trung gian ghép dữ liệu có chứa ký tự phân tách thành một HTTP message thô, dữ liệu có thể bị hiểu thành **header mới**, thay đổi header có sẵn hoặc kết thúc phần headers ngoài ý định.

Đây là một trường hợp của **injection**: input vốn phải là giá trị trong một trường lại trở thành **cú pháp điều khiển parser HTTP**. Lỗi thường được mô tả bằng các thuật ngữ:

- **Response header injection:** dữ liệu làm thay đổi headers trong response server gửi đến client.
- **HTTP response splitting:** một số đường triển khai có thể khiến input phá vỡ ranh giới message, làm phần còn lại bị hiểu như response khác hoặc nội dung response, tùy parser/proxy và điều kiện khai thác.
- **Request header injection:** ứng dụng tạo outbound HTTP request từ giá trị chưa tin cậy, để input điều khiển header mới, request metadata hoặc request framing.
- **CRLF injection:** tên gọi nhấn mạnh ký tự phân tách dòng, có thể xuất hiện cả ngoài HTTP (log injection, giao thức text khác). **CRLF injection và header injection không hoàn toàn đồng nghĩa**.

**Không phải cứ thấy chuỗi `\r\n` trong request là server bị header injection.** Phải xác minh dữ liệu đã đi tới **HTTP header serialization/parsing** theo cách cho phép đổi cấu trúc giao thức hay chưa. Nhiều framework/server HTTP hiện đại đã từ chối ký tự CR/LF trong giá trị header, nhưng một ứng dụng vẫn có thể mắc lỗi khi tự xây raw HTTP, sử dụng proxy/gateway sai hoặc bỏ qua validation bằng một lớp thư viện khác.

Trong module *Injection Prevention*, bài học liên hệ trực tiếp với SQL, LDAP, shell, template và XSS: **đúng parser nào thì kiểm soát ranh giới dữ liệu–cú pháp ở parser đó**. HTML escaping, SQL parameter binding hoặc frontend validation không tự bảo vệ cấu trúc HTTP headers.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cấu trúc HTTP/1.1, ý nghĩa CRLF, dòng trống và vùng headers.
2. Phân biệt header injection, response splitting, request smuggling, open redirect và log injection theo **điểm sai ranh giới**.
3. Xác định nguồn input và các điểm sinh header nhạy cảm: `Location`, `Set-Cookie`, `Content-Disposition`, `Access-Control-Allow-Origin`, custom headers và header trong outbound requests.
4. Dùng API HTTP framework đúng cách, chọn header name cố định, giới hạn giá trị và kiểm tra ngữ nghĩa từng loại header.
5. Hiểu các lớp HTTP/1.1, HTTP/2, proxy/gateway và chỗ chuyển đổi giao thức có thể làm thay đổi giả định.
6. Thiết kế negative tests, logging và checklist bảo vệ cả server response lẫn các HTTP clients nội bộ.

## 2. Cấu trúc HTTP/1.1: header value khác với header line

Một response HTTP/1.1 đơn giản có dạng khái niệm:

```http
HTTP/1.1 302 Found
Location: /account/home
Cache-Control: no-store
Content-Length: 0

```

Khi truyền trên wire theo HTTP/1.1, từng dòng thường được phân tách bằng **CRLF**; dấu kết thúc phần header là **CRLF CRLF** (một dòng trống). Trong ví dụ hiển thị ở trên, trình soạn thảo có thể hiển thị xuống dòng như `\n`, vì vậy **đừng lấy hình dạng văn bản Markdown làm bằng chứng về bytes thực trên wire**.

Ví dụ minh họa ở mức bytes:

```text
HTTP/1.1 302 Found\r\n
Location: /account/home\r\n
Cache-Control: no-store\r\n
Content-Length: 0\r\n
\r\n
```

Các đoạn `\r\n` trong code block đại diện cho **ký tự CR và LF**, không phải 4 ký tự gạch chéo-vần r-n khi thực sự serialize HTTP/1.1.

Nếu một lớp ứng dụng viết raw bytes kiểu:

```text
"Location: " + untrusted_destination + "\r\n"
```

và cho `untrusted_destination` chứa ký tự phân tách dòng được parser chấp nhận, một phần input có thể bị xem như **dòng header khác**. Đây là ranh giới dữ liệu–giao thức bị phá.

**Điều kiện tiên quyết quan trọng:** đoạn trên là **mô hình anti-pattern** của việc tự ghép HTTP message. Không có nghĩa `res.setHeader("Location", input)` trong Node.js, Java Servlet hoặc một thư viện HTTP hiện đại sẽ tự cho CRLF đi qua. Những API mức cao có thể ngăn giá trị header không hợp lệ; phải kiểm tra hành vi của đúng runtime, version và proxy chain.

### Header name, header value và framing không cùng loại dữ liệu

| Thành phần | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Header name | `Location`, `Cache-Control` | Do ứng dụng/protocol quy định, tránh nhận tên động từ client |
| Header value | `/account/home` | Kiểm tra CR/LF/control characters và **ngữ nghĩa riêng của header** |
| Header delimiter HTTP/1.1 | CRLF | Không cho dữ liệu người dùng tạo separator |
| Header/body delimiter | CRLF CRLF | Không cho dữ liệu người dùng quyết định ranh giới |
| Framing metadata | `Content-Length`, `Transfer-Encoding` | Để HTTP stack đáng tin quản lý, không tự ghép từ user |
| HTTP/2 pseudo-headers | `:method`, `:path`, `:status` | Do protocol stack quản lý, không phải field tùy ý từ request |

Một thư viện có thể validate **cú pháp field value** mà không kiểm tra **ngữ nghĩa**: ví dụ `Location: https://attacker.example` là một header hợp lệ về cú pháp nhưng có thể vi phạm chính sách redirect của ứng dụng.

## 3. Threat model: nguồn dữ liệu và nơi phát sinh header

Nguồn chưa tin cậy thường không chỉ đến từ query string:

- HTTP query/path/body, headers từ client (ví dụ `X-Forwarded-*` nếu proxy không đáng tin) và cookie.
- Filename, tên báo cáo, display name hoặc metadata của file upload.
- URL do user nhập, link do đối tác/webhook hoặc hệ thống AI sinh.
- Một record trong database vốn được tạo từ HTTP request trước đó.
- Message queue, notification worker, upstream API response hoặc file import.
- Cấu hình CMS được sửa bởi một editor có quyền giới hạn.

Các **sink** cần kiểm tra:

```mermaid
flowchart TD
    U["Input HTTP / DB / queue / upstream / upload"] --> V["Parse, kiểu, canonicalization"]
    V --> P{"Dùng ở đâu?"}
    P -->|"Header response"| R["Location / Set-Cookie / Content-Disposition / custom headers"]
    P -->|"Header request outbound"| Q["Authorization / X-* / Host / HTTP client"]
    P -->|"HTTP message thô"| W["Ghi raw bytes qua socket/proxy"]
    R --> H["HTTP server/gateway serialize"]
    Q --> C["HTTP client/gateway serialize"]
    W --> X["Nguy cơ mất ranh giới nếu có CRLF/parser mismatch"]
    H --> Y["Browser / cache / proxy diễn giải"]
    C --> Z["Upstream service diễn giải"]
```

### Xác định ranh giới tin cậy ở từng tầng

1. **Business input:** người dùng được phép chọn tên file hay thật sự được phép đặt header HTTP?
2. **Application API:** code chuyển input thành header bằng phương thức nào? Có dùng raw string/serialization tùy chỉnh không?
3. **Framework/library:** validate CR/LF, header name và encoding ở version đang chạy ra sao?
4. **HTTP server và reverse proxy:** có chuẩn hóa/ghép/trùng header khác nhau không?
5. **Client và cache:** header cuối cùng được diễn giải thế nào? Có bị cache, redirect hoặc đặt cookie sai chính sách không?

Mỗi tầng có thể làm biến đổi dữ liệu. **Input đã qua validation ở một tầng không tự đúng ngữ nghĩa ở tầng tiếp theo**. Không kết luận “đã có framework nên không cần kiểm soát redirect/filename/CORS”.

## 4. Phân biệt HTTP header injection với các lỗ hổng gần nhau

| Lỗi | Ranh giới bị phá | Có cần CRLF? | Ví dụ tác động |
| --- | --- | --- | --- |
| **Header injection** | Dữ liệu thành header field/line ngoài ý định | Thường gắn CR/LF với HTTP/1.x, nhưng còn các API/header mapping sai | Thay metadata response/request |
| **HTTP response splitting** | Một response bị phân tách sai thành các message/part do parser | Thường dựa vào CRLF ở đường HTTP/1.x | Cache poisoning hoặc content injection tùy điều kiện |
| **Open redirect** | Đích `Location` được user quyết định ngoài policy | **Không** | Điều hướng tới host ngoài hợp đồng |
| **HTTP request smuggling/desync** | Frontend/backend không thống nhất ranh giới request/framing | Không nhất thiết do một header value chứa CRLF; phụ thuộc framing/parser | Request desynchronization |
| **Host header poisoning** | Ứng dụng tin `Host` hoặc forwarded host ngoài thẩm quyền | Không nhất thiết | Tạo absolute URL/reset link sai domain |
| **Log injection** | Dữ liệu trở thành dòng/sự kiện log giả | Có thể dùng CR/LF nhưng không liên quan HTTP wire | Làm sai audit hoặc log parser |
| **XSS** | Dữ liệu thành HTML/JS được browser thực thi | Không | Script chạy trong browser |
| **Cookie fixation/overwriting** | Cookie identity/attributes bị đặt sai chính sách | Không nhất thiết | Phiên/cookie vận hành sai |

Một request có thể có **nhiều lỗi cùng lúc**. Ví dụ endpoint redirect dùng `Location` không kiểm tra URL có thể mắc **open redirect** dù HTTP stack từ chối CRLF; nếu code lại tự viết HTTP response thô, còn có thêm nguy cơ header injection.

**Phân loại chính xác giúp sửa đúng chỗ.** Sửa CRLF không thay thế destination allowlist; sửa URL allowlist không sửa lỗi raw header concatenation.

## 5. Ví dụ khái niệm: giá trị Location trở thành một dòng header khác

Giả sử ứng dụng tự ghép một response HTTP/1.1 bằng chuỗi:

```text
HTTP/1.1 302 Found\r\n
Location: <giá trị từ request>\r\n
Cache-Control: no-store\r\n
\r\n
```

Nếu một giá trị chưa được xử lý chứa một ký tự xuống dòng và phần văn bản giống header khác, trong **một hệ thống tự serialize không an toàn** nó có thể thay đổi bố cục mà HTTP parser nhìn thấy. Đây là một **mô phỏng cấu trúc**, không phải chỉ dẫn khai thác endpoint thực tế.

Ví dụ test-only:

```text
Giá trị dữ liệu có cấu trúc: "/home\r\nX-Demo-Injected: yes"

Kỳ vọng an toàn:
- API từ chối giá trị có CR/LF trước khi đặt Location; hoặc
- HTTP library báo lỗi khi serialize header.

Không được xuất hiện một header riêng:
X-Demo-Injected: yes
```

**Điểm cần lưu ý:** Một framework hiện đại có thể ném exception khi thấy ký tự này. Đây là **kết quả tốt của phòng vệ cú pháp**; application vẫn cần xử lý exception như lỗi input và trả response có kiểm soát, không fallback sang raw socket hoặc tự encode/decode làm mất hiệu quả của library.

### Vì sao encoding dữ liệu không phải bằng chứng đầy đủ?

Một string chứa các ký tự literal `%0d%0a` có thể khác với hai byte CR/LF thực tế. Tùy nơi input được giải mã:

1. HTTP server parse URL/query và có thể percent-decode.
2. Framework/controller có thể tiếp tục normalize/decode.
3. Một helper khác có thể xem raw string như URL rồi encode hoặc decode lần nữa.
4. HTTP serializer xử lý value sau các phép biến đổi.

Đừng “chặn chuỗi `%0d%0a`” rồi coi an toàn nếu một tầng khác còn decode thành CR/LF; nhưng cũng không nên decode nhiều lần cho đến khi hết escape vì có thể **tạo ra dữ liệu mới sau validation**. Hãy quy định rõ **dạng dữ liệu sau parsing/canonicalization**, validate trên **giá trị thực được dùng tại sink**, và để HTTP stack serialize.

## 6. Tác động bảo mật: không phải mọi CRLF đều dẫn tới cùng hậu quả

Tác động phụ thuộc vào việc parser có thực sự tạo header mới, việc response có bị chia sai và quyền hạn của headers:

| Tác động có thể xảy ra | Điều kiện cần xem xét |
| --- | --- |
| Header metadata bị thay đổi | Một hoặc nhiều thành phần chấp nhận dòng header ngoài ý định |
| Redirect ngoài chính sách | Ứng dụng dùng giá trị `Location` không có destination policy, kể cả khi không có CRLF |
| Cookie thay đổi | Header/cookie được thêm hoặc ghi đè theo cách client chấp nhận |
| Cache poisoning | Một shared cache xử lý headers/framing và cache key theo điều kiện cho phép |
| Content-type confusion | `Content-Type`/body bị hiểu khác dự kiến; browser có thêm ảnh hưởng theo cấu hình |
| Response splitting | HTTP/1.x serializer/parser/proxy bị lừa về ranh giới message |
| Security header bypass | Header bảo vệ bị thay/ghép theo semantics cụ thể của các thành phần |
| Log/observability confusion | Header/input raw được ghi với newline vào log hoặc audit event |

**Không tự suy “RCE” hoặc chiếm tài khoản chỉ vì marker header xuất hiện.** Để đánh giá mức độ, phải biết header nào bị chi phối, phía browser/cache/proxy xử lý duplicate headers thế nào, người dùng mục tiêu có cùng origin/cookie không và có side effect nào thực sự xảy ra.

### Response splitting cần những điều kiện bổ sung

Tạo được **một dòng header thứ hai** không tự chứng minh có thể tạo **một response HTTP khác**. Response splitting ở đường wire phụ thuộc HTTP version, message framing, keep-alive, proxy buffering, server serializer, parser ở client và mối quan hệ giữa những request/response. Đánh giá hiện tượng này bằng **test harness được phép**, không kết luận từ chuỗi trong HTML response.

## 7. Location: chống CRLF phải đi cùng chính sách redirect

`Location` xuất hiện thường xuyên trong redirect responses (`301`, `302`, `303`, `307`, `308`) và một số response khác. Một tính năng “quay lại trang trước” có thể nhận `next` từ query string rồi đặt vào header:

```js
// KHÔNG AN TOÀN về chính sách destination:
app.get("/return-unsafe", (req, res) => {
  res.redirect(req.query.next);
});
```

Ví dụ trên minh họa **open redirect** khi dùng URL từ client mà không có policy. Không nên diễn giải rằng Express mặc nhiên cho CRLF vào response header: HTTP stack có thể loại bỏ/từ chối những ký tự header không hợp lệ. Nhưng kể cả khi CRLF bị chặn, server vẫn có thể redirect đến một đích ngoài ý định.

### Phương án ưu tiên: return route do server sở hữu

Một endpoint chỉ cần quay về một trong vài màn hình có thể nhận route key rồi map sang path literal:

```ts
const RETURN_ROUTES = {
  home: "/account/home",
  profile: "/account/profile",
  billing: "/account/billing",
} as const;

type ReturnKey = keyof typeof RETURN_ROUTES;

function returnPathFromKey(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(RETURN_ROUTES, key)) {
    return RETURN_ROUTES.home; // Fallback nội bộ cố định.
  }
  return RETURN_ROUTES[key as ReturnKey];
}

// Ví dụ Express: request phải có session/auth và policy route phù hợp.
app.get("/return", requireAuth, (req, res) => {
  const path = returnPathFromKey(req.query.next);
  return res.redirect(303, path);
});
```

Mapping này giúp user không thể tự chọn raw URL hoặc chuỗi điều khiển header cho `Location`. **Không thay authorization của màn hình đích**: user vẫn cần được kiểm tra quyền xem dữ liệu billing/profile tại route tương ứng. Nếu một luồng cần URL bên ngoài, phải dùng URL parser và allowlist theo policy cụ thể, không chỉ một pattern ký tự.

### Có cần cấm mọi dấu % và dấu cách?

Không. Những ký tự này có thể hợp lệ trong URL sau khi được encode phù hợp. Thay vì blacklist từng chuỗi, xác định **kiểu dữ liệu được chấp nhận**: route key, normalized relative path hoặc absolute HTTPS URL theo allowlist. Đưa dữ liệu vào API redirect của framework, không viết nguyên header `Location: ...\r\n` bằng string concatenation.

## 8. Set-Cookie: tên, giá trị và thuộc tính là cấu trúc bảo mật

`Set-Cookie` có **ngữ pháp riêng** gồm tên/giá trị cookie và các attributes như `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`. Một ví dụ thông thường:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Nếu ứng dụng tự xây header bằng cách nối chuỗi từ request, nó có thể cho dữ liệu chưa tin cậy tác động vào **cấu trúc cookie**, ngay cả khi không tạo được một header mới:

```js
// KHÔNG AN TOÀN: tự ghép name/value/attributes từ client.
const header =
  "session=" + req.query.session +
  "; Path=" + req.query.path;
res.setHeader("Set-Cookie", header);
```

Code trên là anti-pattern về **trust/cookie semantics**: ngay cả nếu HTTP framework chặn CRLF, giá trị `session`/`path` vẫn do client chi phối và có thể tạo cookie ngoài ý định. Không được dùng giá trị do client đề xuất làm session ID có thẩm quyền.

### Thiết kế cookie qua API có cấu trúc

```ts
import { randomBytes } from "node:crypto";

function issueSessionCookie(res: any): void {
  // Chỉ minh họa việc tạo token phía server; sản phẩm thật phải
  // lưu/kiểm tra phiên, rotation, expiration và revoke đúng cách.
  const token = randomBytes(32).toString("base64url");

  res.cookie("session", token, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 15 * 60 * 1000,
  });
}
```

API `res.cookie` của Express chuẩn bị/cấu trúc `Set-Cookie` cho các thuộc tính thường dùng; cách quản lý token/phiên vẫn cần thiết kế riêng và **không dùng hàm minh họa trên như một auth system hoàn chỉnh**. Cookie name và attributes nên do code cấu hình. Những thuộc tính như `Domain` chỉ được bật khi thật sự cần và thuộc miền được quản lý.

**Giới hạn:** `HttpOnly` giúp giảm khả năng JavaScript đọc cookie qua một số API, nhưng không sửa XSS, header injection hay CSRF. `SameSite` hỗ trợ giảm một số trường hợp CSRF, không thay token/Origin policy khi kiến trúc đòi hỏi. `Secure` giúp giới hạn việc gửi cookie theo ngữ cảnh HTTPS; nó không tự xác thực chủ sở hữu cookie.

### Duplicate Set-Cookie và hợp nhất header

`Set-Cookie` có đặc thù: một response có thể có **nhiều dòng Set-Cookie** và chúng không được hợp nhất như một danh sách phân cách dấu phẩy trong mô hình xử lý chung. Một proxy/helper viết lại nhiều header mà không hiểu semantics có thể làm thay đổi kết quả cookie. Hãy để framework/server chuyên dụng quản lý, đồng thời test reverse proxy path nếu hệ thống phụ thuộc việc đặt nhiều cookies.

## 9. Content-Disposition: filename chưa tin cậy có thể ảnh hưởng header tải xuống

Một endpoint xuất hóa đơn thường trả:

```http
Content-Disposition: attachment; filename="invoice.pdf"
Content-Type: application/pdf
```

Tên file hiển thị có thể đến từ tiêu đề report, tên khách hàng hoặc tên file upload. Nếu code nối raw `filename` vào giá trị `Content-Disposition`, ứng dụng có thể tạo **cú pháp tham số không mong đợi**, ví dụ dấu nháy hoặc dấu chấm phẩy phá cấu trúc khi serializer không xử lý đúng; ký tự CR/LF còn tạo rủi ro ở lớp HTTP headers nếu bị cho qua.

**Anti-pattern:**

```js
// KHÔNG AN TOÀN: name từ request đi vào cú pháp header.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + req.query.name + '"'
);
```

**Giải pháp ưu tiên:** tạo tên file download từ **ID hoặc metadata đã được kiểm soát**, dùng header/cookie/download API của framework hoặc thư viện triển khai cú pháp `Content-Disposition` đúng quy chuẩn. Ví dụ khi chỉ cần tên server-generated:

```ts
function downloadInvoice(res: any, invoiceId: string): void {
  if (!/^[0-9a-f]{32}$/.test(invoiceId)) {
    throw new Error("INVALID_INVOICE_ID");
  }

  const filename = "invoice-" + invoiceId + ".pdf";
  // Express response helper tạo Content-Disposition cho filename.
  // Khi dùng helper này, chỉ nên truyền tên đã có policy rõ ràng.
  res.attachment(filename);
  res.type("pdf");
  // Sau đó stream nội dung PDF được authorize qua response.
}
```

Đây là minh họa cách giới hạn **miền filename** và để helper xử lý serialization. Nó không thực hiện authorization trên hóa đơn; service thật phải kiểm tra invoice thuộc principal/tenant, bảo vệ chống directory traversal và đặt các header thích hợp trước khi stream.

### Filename quốc tế hóa

Nếu nghiệp vụ cần tên file Unicode, có thể sử dụng **`filename*` theo encoding RFC 5987** và fallback `filename` phù hợp. **Không tự nối raw Unicode, dấu nháy, CRLF hoặc dấu phân cách vào header**; chọn thư viện hỗ trợ `Content-Disposition` có xử lý encoding/quoting đúng. Header-safe encoding cho filename **không tự kiểm tra path/ownership** của file được tải.

### Đừng chỉ cấm CRLF

Một tên file không chứa CRLF vẫn có thể gây lỗi nếu được dùng như **đường dẫn** hoặc tạo download filename không phù hợp. Server nên tách:

1. **Storage key/file ID** do backend sở hữu.
2. **Tên file hiển thị** theo chính sách và encoding của `Content-Disposition`.
3. **Quyền tải xuống** được xác minh trên đối tượng thực.

Không cho input kiểm soát cả ba chỉ vì nó đã vượt qua một regex phía frontend.

## 10. CORS và custom headers: giá trị hợp lệ chưa chắc đúng chính sách

Một endpoint có thể đọc `Origin` từ request rồi phản chiếu trực tiếp thành `Access-Control-Allow-Origin`:

```js
// KHÔNG AN TOÀN về CORS policy nếu phản chiếu origin tùy ý:
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

Đây không nhất thiết là CRLF injection: HTTP stack có thể đã validate cú pháp header, nhưng **CORS policy bị mở quá rộng** nếu ứng dụng tin Origin bất kỳ cùng credentials. CORS điều khiển khả năng browser đọc cross-origin response theo quy tắc tương ứng; nó không thay thế authentication hoặc object authorization của server.

### Allowlist origin chính xác

```ts
const ALLOWED_ORIGINS = new Set([
  "https://app.example.org",
  "https://admin.example.org",
]);

function applyCorsForApprovedOrigin(req: any, res: any): void {
  const origin = req.headers.origin;
  if (typeof origin !== "string" ||
      !ALLOWED_ORIGINS.has(origin)) {
    return; // Không cấp CORS access cho origin ngoài policy.
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.vary("Origin");
}
```

Mô hình này áp một **exact-origin allowlist** và dùng `Vary: Origin` để cache biết response phụ thuộc header Origin. Production còn phải cấu hình xử lý preflight (`OPTIONS`), methods, allowed headers, `Access-Control-Max-Age` và credential semantics đúng contract. Chỉ phản chiếu origin **sau khi kiểm tra chính xác**; không chấp nhận mọi origin dựa trên suffix sai hoặc chuỗi `includes`.

### Header name là một phần quyền điều khiển

Một API generic kiểu:

```json
{
  "headers": {
    "X-Feature-Mode": "preview",
    "Set-Cookie": "arbitrary-value"
  }
}
```

không nên được chuyển thẳng thành headers của response. **Header name cũng là cấu trúc điều khiển**, không chỉ value. Client thông thường không được phép quyết định `Set-Cookie`, `Location`, `Content-Length`, `Transfer-Encoding`, `Content-Security-Policy` hay `Access-Control-Allow-Origin`. Nếu sản phẩm cung cấp cấu hình custom header, hãy tạo **tập header names được phép**, schema value riêng và chặn những headers có tính security/framing ở từng use case.

### Header bảo vệ nên do ứng dụng/proxy quản lý

Những headers như `Content-Security-Policy`, `X-Content-Type-Options`, `Strict-Transport-Security` và `Referrer-Policy` phải được cấu hình dựa trên chính sách deployment/route. Không để một trường “customHeader” do nội dung user quyết định ghi đè hoặc tắt các headers bảo vệ này.

## 11. Request-side header injection: outbound HTTP cũng là một sink

Không chỉ HTTP **response** mới có header. Backend thường gọi đến identity provider, payment gateway, webhook endpoint, search service hoặc một API đối tác. Một tính năng có thể nhận `tenantKey`, `traceId` hoặc metadata từ request rồi đưa vào **outbound request headers**.

Anti-pattern tạo HTTP request thô:

```text
GET /api/status HTTP/1.1\r\n
Host: services.example.org\r\n
X-Client-Note: <input chưa tin cậy>\r\n
\r\n
```

Nếu ứng dụng tự ghép raw bytes và chấp nhận CR/LF trong `X-Client-Note`, ranh giới của outbound request có thể bị phá, tạo request header ngoài ý định. Nếu dùng HTTP client library chuẩn, nhiều giá trị header chứa CR/LF bị từ chối; tuy nhiên **đừng tin điều đó là đủ cho policy**: input vẫn có thể thay giá trị của một header hợp lệ hoặc trỏ request đến đích trái quyền.

### Dùng API structured headers và fixed names

```js
async function getPartnerStatus(rawJobId, rawTraceId) {
  const jobId = String(rawJobId);
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(jobId)) {
    throw new Error("INVALID_JOB_ID");
  }

  const traceId = String(rawTraceId);
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(traceId)) {
    throw new Error("INVALID_TRACE_ID");
  }

  const headers = new Headers();
  headers.set("Accept", "application/json");
  headers.set("X-Trace-ID", traceId);

  const url = new URL(
    "/api/status/" + encodeURIComponent(jobId),
    "https://services.example.org"
  );

  const response = await fetch(url, {
    method: "GET",
    headers,
    redirect: "error",
  });

  if (!response.ok) throw new Error("PARTNER_REQUEST_FAILED");
  return response.json();
}
```

Đây là ví dụ **HTTP client** có cấu trúc, không phải thiết kế hoàn chỉnh về timeout, data schema hoặc SSRF. Trong runtime có hỗ trợ chuẩn Web `Headers`, `Headers.set` kiểm tra định dạng header name/value; ứng dụng vẫn **chủ động kiểm tra miền giá trị** của `X-Trace-ID` và không cho user tự chọn tên header. Với client công việc thực tế cần deadline, body-size limit, kiểm tra content-type/schema, network policy và auth phù hợp.

**Lưu ý:** Việc gọi `String(rawJobId)` có thể biến object hoặc null thành string; nếu contract bắt buộc string, production nên kiểm tra kiểu trước khi chuẩn hóa, thay vì ngầm coercion. Pattern ngắn ở đây ngăn những kiểu input không hợp lệ trong ID minh họa, không phải một bộ lọc HTTP tổng quát.

### Những headers của outbound requests không được chuyển tiếp tùy ý

| Header | Rủi ro khi forward giá trị client không kiểm soát |
| --- | --- |
| `Authorization` | Gửi hoặc giả mạo credential tới upstream sai |
| `Cookie` | Rò rỉ session hoặc gây nhầm lẫn danh tính |
| `Host` / `:authority` | Đổi authority/routing, ảnh hưởng virtual host và policy |
| `X-Forwarded-Host` / `X-Forwarded-Proto` | Giả mạo thông tin do proxy đáng tin phải xác định |
| `Content-Length` / `Transfer-Encoding` | Mâu thuẫn framing, rủi ro parser mismatch |
| `Connection` và hop-by-hop fields | Không được chuyển tiếp như end-to-end metadata tùy ý |
| `Origin` / `Referer` | Thay thông tin nguồn có thể tác động logic upstream |
| `X-Internal-Role` / `X-Tenant` | Thay danh tính/quyền nếu upstream tin header không xác thực |

Một HTTP proxy hoặc service-to-service gateway cần **header forwarding policy**: chặn hoặc tái tạo các headers nhạy cảm từ nguồn có thẩm quyền, không copy toàn bộ `req.headers` sang request khác. Đặc biệt, thông tin user/tenant chỉ được chấp nhận qua **cơ chế identity được xác thực**, không dựa vào một `X-User-Id` do client bên ngoài tự gửi.

### SSRF khác với request-header injection

Một HTTP client có thể validate header hoàn hảo nhưng vẫn gọi URL ngoài policy do user cung cấp. Đó là bề mặt **Server-Side Request Forgery (SSRF)** hoặc lạm dụng egress. Nếu server fetch URL do client chọn, cần chính sách scheme, host, port, DNS/IP, redirect và network routing phù hợp. Cấm CRLF trong header **không sửa SSRF**.

## 12. HTTP/2 và HTTP/3: không áp mô hình “dòng CRLF” một cách máy móc

HTTP/2 không serialize request/response như những dòng text HTTP/1.1 phân tách bởi CRLF. Nó dùng **binary frames**, header fields được mã hóa trong **header blocks** và các **pseudo-headers** như `:method`, `:path`, `:scheme`, `:authority` hoặc `:status` theo vai trò message. HTTP/3 dùng cơ chế framing trên QUIC và QPACK; cũng không phải wire text với dòng CRLF kiểu HTTP/1.1.

Điều này dẫn đến hai kết luận:

1. Một payload CRLF minh họa **HTTP/1.1 response splitting** không tự phát huy cùng cơ chế trên kết nối HTTP/2/3 trực tiếp.
2. **HTTP header injection chưa biến mất**: hệ thống có thể chuyển đổi H2/H3 ↔ H1 tại proxy/gateway, xử lý invalid header values sai cách, hoặc áp chính sách header name/value không nhất quán.

### Vì sao chuyển đổi giao thức cần được kiểm thử?

```mermaid
flowchart LR
    B["Browser HTTP/2/3"] --> G["CDN / reverse proxy"]
    G -->|"HTTP/1.1"| A["Application server"]
    A -->|"Header API"| G
    G --> B
    G -.-> C["Normalization, duplicates, forwarding"]
```

Proxy có thể xử lý header names, duplicate fields, `Content-Length`, transfer encoding hoặc invalid bytes khác với backend. Trong các trường hợp cấu hình hoặc implementation lỗi, một giá trị được coi là hợp lệ ở tầng này có thể bị hiểu khác khi hạ xuống HTTP/1.1. Vì vậy cần **end-to-end testing qua đúng topology**, không chỉ unit test trực tiếp vào handler.

### Một số quy tắc cần nhớ

- HTTP/2 quy định tính hợp lệ riêng cho header fields và không dùng cơ chế `Transfer-Encoding: chunked` của HTTP/1.1; các headers kết nối/hop-by-hop cũng có ràng buộc khác.
- `:authority` và `Host` cần được HTTP stack/proxy xử lý theo quy tắc phiên bản giao thức; ứng dụng không nên tự dựng pseudo-headers từ input.
- Không tự biến HTTP/2 headers thành text lines bằng string concatenation.
- Không gán mọi lỗi header/frame mismatch thành **HTTP request smuggling**; hiện tượng đó cần chứng cứ rằng các thành phần thực sự không đồng ý về framing và có thể làm sai ranh giới request.
- Khi điều tra, ghi rõ **HTTP version ở client, gateway và backend**, cùng các bước rewrite.

**Ranh giới an toàn vẫn giống nhau:** HTTP framework đáng tin tạo protocol representation; application chỉ cung cấp **header names cố định và values hợp lệ**, không để dữ liệu trở thành cú pháp framing.

## 13. Proxy và trusted forwarding: Host/X-Forwarded-* không tự có thẩm quyền

Nhiều ứng dụng tạo absolute URLs (link đặt lại mật khẩu, canonical links, redirect) dựa trên hostname/protocol của request. Nếu code tin `Host` hoặc `X-Forwarded-Host`/`X-Forwarded-Proto` không đúng, attacker có thể ảnh hưởng những URL được phát sinh dù không có CRLF.

Ví dụ anti-pattern:

```js
// KHÔNG AN TOÀN nếu req.headers.host không được xác minh ở edge:
const passwordResetUrl =
  "https://" + req.headers.host + "/reset?token=" + resetToken;
```

Hậu quả có thể là reset link dùng sai hostname hoặc rò rỉ token qua các luồng phụ thuộc. **Giải pháp ưu tiên là cấu hình public origin từ nguồn tin cậy**, không dựng bằng raw request headers:

```js
const PUBLIC_ORIGIN = "https://app.example.org";

function buildPasswordResetUrl(token) {
  const url = new URL("/reset", PUBLIC_ORIGIN);
  url.searchParams.set("token", token);
  return url.toString();
}
```

Ví dụ chưa triển khai toàn bộ yêu cầu bảo vệ reset token (hạn dùng ngắn, một lần dùng nếu phù hợp, lưu hash, anti-enumeration, bảo vệ logs/referrer). Nó chỉ minh họa **tách URL authority khỏi headers do client có thể điều khiển**.

### Nếu cần đọc thông tin do reverse proxy cung cấp

- Xác định **proxy nào được tin**, địa chỉ/đường kết nối và cấu hình strip/rewrite incoming forwarded headers ở edge.
- Không bật `trust proxy` quá rộng nếu request có thể đi thẳng vào app server mà không qua proxy được kiểm soát.
- Dùng framework API đã được cấu hình trusted proxies thay vì tự parse chuỗi `X-Forwarded-For`/`Forwarded` tùy tiện.
- Xác định host allowlist/public origin và tenant routing theo nguồn cấu hình có thẩm quyền.
- Test cả đường **qua proxy** và đường bypass proxy (nếu mạng cho phép), các duplicate headers và host không thuộc policy.

Một header `X-Internal-User` chỉ là văn bản nếu không có cơ chế xác thực/bảo vệ khỏi spoofing. Khi quyết định quyền, dùng identity được xác minh chứ không suy từ tên header trông “nội bộ”.

## 14. Node.js/Express: API mức cao, errors và chính sách giá trị

Trong Node.js hiện đại, HTTP API có các kiểm tra đối với **header name/value không hợp lệ**. Ví dụ:

```js
import { validateHeaderName, validateHeaderValue } from "node:http";

function setSafeOpaqueRequestId(res, input) {
  if (typeof input !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(input)) {
    throw new Error("INVALID_REQUEST_ID");
  }

  validateHeaderName("X-Request-ID");
  validateHeaderValue("X-Request-ID", input);
  res.setHeader("X-Request-ID", input);
}
```

Hàm `validateHeaderValue` kiểm tra giá trị phù hợp cho việc dùng như HTTP header theo Node API; kiểm tra **regex opaque ID** ở đây bổ sung contract nghiệp vụ. Một header value được Node chấp nhận vẫn có thể sai chính sách nếu đó là `Location`, `Set-Cookie`, CORS origin hoặc tên file.

### Không catch lỗi rồi ghi raw response

Một anti-pattern nguy hiểm là khi `setHeader` từ chối input, developer fallback sang một response tự tạo bằng `socket.write(...)` để “giữ tương thích”. Điều đó có thể **vô hiệu đúng kiểm tra bảo mật** mà framework đang cung cấp. Khi nhận invalid header value, hãy từ chối input hoặc áp quy tắc chuẩn hóa đã được định nghĩa cho **loại dữ liệu cụ thể**, sau đó dùng lại API structured.

### Tránh tự nhận quyền quyết định reserved headers

Không cho request gửi object `headers` rồi lặp qua mọi key để gọi `res.setHeader(key, value)`. Dù Node chặn CRLF và tên không hợp lệ, vẫn có thể cho client thay `Content-Security-Policy`, CORS, cookie, cache hoặc redirect. **Header name allowlist và authorization** vẫn cần.

## 15. Python/Starlette/FastAPI: structured response và redirect policy

Với FastAPI/Starlette, lập trình viên có thể gắn header cho `Response` hoặc dùng `RedirectResponse`. Ví dụ một callback chỉ cho phép quay về một trong hai route:

```python
from fastapi import FastAPI, Query
from fastapi.responses import RedirectResponse

app = FastAPI()

RETURN_PATHS = {
    "home": "/account/home",
    "settings": "/account/settings",
}

@app.get("/return")
def return_page(next_page: str = Query("home", max_length=32)):
    path = RETURN_PATHS.get(next_page, "/account/home")
    # RedirectResponse dùng API có cấu trúc của framework.
    return RedirectResponse(url=path, status_code=303)
```

Những route này vẫn cần authentication và authorization trong app thật. `RedirectResponse` không tự quyết định người gọi được phép xem màn hình nào; nó chỉ hỗ trợ tạo response. Tùy framework/version và HTTP server thực tế, invalid header bytes có thể bị từ chối ở những tầng khác nhau, vì vậy **không lấy việc code chạy không exception làm bằng chứng mọi giá trị header đều hợp lệ**.

### Custom header lấy từ input

```python
import re
from fastapi import HTTPException, Response

REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def attach_request_id(response: Response, value: str) -> None:
    if not REQUEST_ID.fullmatch(value):
        raise HTTPException(status_code=400, detail="INVALID_REQUEST_ID")
    response.headers["X-Request-ID"] = value
```

Regex chặt ở đây thích hợp vì **request ID là một opaque token trong hệ thống minh họa**; không nên biến regex này thành quy tắc chung cho tên file, location, cookie hoặc tiêu đề Unicode. Trong thực tế, request/correlation ID thường nên **do server/gateway tạo**, không tin nguyên giá trị client để làm ID audit.

### Response headers không nên là cơ chế truyền dữ liệu user dài/tùy ý

Nếu cần gửi mô tả, comment hoặc JSON có cấu trúc lớn, đặt nó trong **response body** theo đúng `Content-Type` và schema, thay vì nhét vào custom headers. Header có giới hạn kích thước và định dạng riêng; chuyển mọi nội dung user sang header vừa tăng bề mặt injection vừa dễ gặp lỗi tương thích proxy/browser.

## 16. Java/Spring: typed headers, RedirectView và chuẩn hóa đầu vào

Trong Spring MVC, response headers có thể được xây bằng `HttpHeaders` và `ResponseEntity`. Dùng API structured giúp code không tự viết `Header-Name: value\r\n`, nhưng developer vẫn phải kiểm soát header names, values và business policy.

### Ví dụ an toàn hơn cho một mã tracking

```java
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

final class TrackingHeaders {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    static ResponseEntity<String> statusResponse(String trackingId) {
        if (trackingId == null ||
            !SAFE_ID.matcher(trackingId).matches()) {
            return ResponseEntity.badRequest().body("INVALID_TRACKING_ID");
        }

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Tracking-ID", trackingId);
        headers.setCacheControl("no-store");
        return ResponseEntity.ok().headers(headers).body("OK");
    }
}
```

Ở đây tên header **cố định**, value chỉ là opaque ID và code dùng API framework. Regex minh họa quy tắc của ID, không phải phép làm sạch chung cho mọi header. Một request ID thực tế nên được tạo và xác minh nguồn ở phía server/gateway nếu dùng để liên kết audit.

### Redirect có cấu trúc

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.ResponseEntity;

final class RedirectPolicy {
    private static final Map<String, URI> ROUTES = Map.of(
        "home", URI.create("/account/home"),
        "profile", URI.create("/account/profile")
    );

    static ResponseEntity<Void> redirect(String untrustedKey) {
        URI target = ROUTES.getOrDefault(
            untrustedKey, URI.create("/account/home")
        );
        return ResponseEntity.status(303)
            .location(target)
            .build();
    }
}
```

`URI`/`ResponseEntity.location` giúp thể hiện cấu trúc của response, còn **mapping từ business key sang URI literal** ngăn raw request được dùng làm `Location`. Việc route được phép hiển thị và quyền principal vẫn phải kiểm tra trong controller/service thật.

**Không nên dựa vào việc một framework phiên bản nào đó “tự xử lý chuỗi” để bỏ review.** Kiểm thử nên chạy qua đúng server HTTP và reverse proxy của môi trường triển khai; những tầng này có thể thay đổi thông báo lỗi, normalization và duplicate header handling.

## 17. Go net/http: ResponseWriter và request/header validation

Trong Go, `net/http` cung cấp `http.ResponseWriter` và `http.Header` để tạo response headers. API structured được ưu tiên thay vì viết raw HTTP response ra socket.

```go
package main

import (
    "net/http"
    "regexp"
)

var safeTrackingID = regexp.MustCompile(`^[A-Za-z0-9_-]{1,64}$`)

func handler(w http.ResponseWriter, r *http.Request) {
    id := r.URL.Query().Get("trackingId")
    if !safeTrackingID.MatchString(id) {
        http.Error(w, "INVALID_TRACKING_ID", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Tracking-ID", id)
    w.Header().Set("Cache-Control", "no-store")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("OK"))
}
```

**Lưu ý kỹ thuật:** Đoạn này chỉ là một HTTP handler minh họa cho opaque ID, cần được đặt trong chương trình Go có server/router phù hợp. `net/http` có logic validate/serialize headers và nhiều ràng buộc chuẩn; ứng dụng không nên cố bypass bằng raw connection để chấp nhận ký tự control. Nếu cần truyền title hoặc filename Unicode, chọn cơ chế encoding phù hợp với loại header thay vì nới regex cho opaque ID.

### Redirect bằng path đã được duyệt

```go
var allowedPaths = map[string]string{
    "home": "/account/home",
    "help": "/help",
}

func returnHandler(w http.ResponseWriter, r *http.Request) {
    path, ok := allowedPaths[r.URL.Query().Get("next")]
    if !ok {
        path = "/account/home"
    }
    http.Redirect(w, r, path, http.StatusSeeOther)
}
```

`http.Redirect` không thay business policy; chính mapping cố định làm input không thể tùy ý tạo `Location`. Cần xác minh resource authorization ở route đích. Với framework bất kỳ, nếu server có reverse proxy riêng, hãy test response sau khi đi qua toàn bộ stack.

## 18. Validation, canonicalization và header semantics

**Một biện pháp chung “xóa CR và LF” có thể giảm nguy cơ header line injection nhưng không tự chứng minh dữ liệu hợp lệ cho header cụ thể.** Ví dụ:

- Một URL `Location` không có CRLF vẫn có thể dẫn ra host phishing.
- Một filename không có CRLF vẫn có thể phá cấu trúc `filename="..."` nếu ghép raw dấu nháy.
- Một origin không có CRLF vẫn có thể làm CORS credentials policy quá rộng.
- Một cookie value chỉ có chữ và số vẫn có thể là session ID do attacker chọn.
- Một custom header `X-Role: admin` có thể sai quyền dù hoàn toàn hợp lệ về bytes.

### Quy trình chuẩn hóa cho từng loại dữ liệu

| Dữ liệu | Cách biểu diễn đáng tin tại sink | Kiểm soát thêm |
| --- | --- | --- |
| Request/correlation ID | Opaque token ASCII với schema hẹp hoặc server-generated | Không làm ID audit có thể giả mạo |
| Redirect destination | Route key/map hoặc URL parser + destination allowlist | Kiểm tra quyền, open redirect |
| Download filename | Server-generated identifier hoặc thư viện `Content-Disposition` | Encoding filename, không dùng làm storage path |
| Cookie | Cookie API, name và options từ code, token do server cấp | Session lifecycle, CSRF policy |
| CORS origin | Exact-origin allowlist từ policy | Credentials semantics, `Vary: Origin` |
| User-Agent hoặc header client | Dữ liệu telemetry không có quyền | Giới hạn length, không ghi raw vào logs |
| Forwarded identity | Metadata do proxy/mTLS/token đáng tin tạo | Không tin raw `X-User` từ Internet |
| JSON response body | JSON serializer/content-type phù hợp | HTML/JS output encoding khi render vào DOM |

### Percent-encoding và Unicode không phải header sanitization phổ quát

Header fields chịu các quy tắc ký tự/encoding riêng theo HTTP version và field semantics. Percent-encoding là cơ chế thường dùng **trong các thành phần URL**, không phải cách “escape CRLF trong mọi header” bằng cách đổi nó thành `%0D%0A`. Một downstream decoder hoặc parser khác có thể biến dữ liệu trở lại thành control bytes sau validation.

Tương tự, HTML entities `&#13;` và `&#10;` là biểu diễn trong **HTML**, không phải cơ chế mặc định để bảo vệ HTTP headers. **Không dùng HTML escaping, SQL escaping hoặc URL encoding như một lớp “header escape” chung**. Đặt dữ liệu qua API field-specific và kiểm tra giá trị **sau các bước parse/normalize có thẩm quyền**.

### Nên từ chối hay biến đổi CR/LF?

Với opaque IDs, host, path keys hoặc header values do API thiết kế chặt, **reject** đầu vào chứa CR/LF/control characters thường rõ ràng hơn. Với filename hiển thị, có thể áp naming policy rồi dùng thư viện encoding theo `Content-Disposition`. Với comment dài hoặc text đa dòng, **không đưa vào header**; để trong body/JSON. Tránh âm thầm bỏ newline khỏi một token định danh rồi chấp nhận token đã biến đổi thành giá trị có ý nghĩa khác.

## 19. Cache, duplicate headers và security metadata

Một hệ thống có thể đi qua CDN, shared cache, service mesh hoặc gateway. Những thành phần này có **quy tắc riêng** về cache keys, `Vary`, duplicate header fields, response framing và cache directives. Nếu một input có thể ảnh hưởng tới HTTP headers hoặc parser mismatch, phạm vi tác động có thể lớn hơn một request.

### Cache poisoning cần điều kiện

Một response chỉ bị cache nếu **cache policy và tình trạng request/response** cho phép. Từ việc xuất hiện `X-Demo-Injected` không suy ra tự động có cache poisoning; phải xác minh:

1. Response có được cache không?
2. Cache key là gì, có xét cookies/authorization/`Vary` đúng không?
3. Proxy và backend có đồng ý về headers và message framing không?
4. Response bị thay có được trả cho user khác không?
5. Các header đã được normalize/reject đúng ở lớp nào?

Không thử tạo cache poisoning trên hệ thống shared production ngoài phạm vi được cho phép. Với QA nội bộ, sử dụng **cache instance riêng, synthetic URLs và test accounts** để quan sát hành vi.

### Duplicate headers cần field-specific handling

Không có một quy tắc chung “lấy header cuối cùng” cho mọi field. `Set-Cookie` có thể xuất hiện nhiều lần với semantics riêng; `Content-Length`/`Transfer-Encoding` có quy tắc framing nghiêm ngặt; các field dạng list có thể được gộp theo quy tắc giao thức; một số security headers có thể bị browser/proxy xử lý không giống nhau.

Do đó, **không tự gộp headers bằng string manipulation chung**, không tin rằng hai hệ thống sẽ chọn cùng một bản `Location`, `Content-Security-Policy` hoặc `Access-Control-Allow-Origin` khi có duplicate. Nên chỉ định owner duy nhất cho những security-sensitive headers, ghi đè/loại bỏ theo policy tại gateway và kiểm thử end-to-end.

### Không để client bật/tắt cache directives

`Cache-Control`, `Vary` và `Pragma` là những trường có tác động đến bộ nhớ đệm. Chúng nên được tạo theo resource sensitivity, auth state và privacy policy, không phản chiếu từ một “header override” do user nhập. Các trang chứa thông tin cá nhân nhạy cảm thường cần cache policy khác public assets; phải quyết định rõ theo loại response.

## 20. Error handling và logging: từ chối dữ liệu không hợp lệ mà không gây thêm injection

Khi thư viện HTTP từ chối header value do CR/LF hoặc cú pháp sai, ứng dụng cần phân loại lỗi **đúng tầng**:

| Trường hợp | Phản ứng phù hợp |
| --- | --- |
| Client cung cấp ID/header value ngoài contract | `400`/`422` theo API; không set header |
| Origin CORS không thuộc allowlist | Không cấp CORS permission; trả response theo API |
| Redirect target không thuộc policy | Reject hoặc fallback route nội bộ cố định |
| Header name từ config không hợp lệ | Coi là lỗi deployment/config; không sửa bằng raw write |
| HTTP server/proxy báo invalid framing | Không retry bằng HTTP thủ công; sửa proxy/library/config |
| Cookie helper từ chối value | Không giảm thuộc tính `Secure`/`HttpOnly` để “chạy được” |
| Outbound API không nhận header | Phân loại integration error, không chuyển hết raw incoming headers |
| Cache không xử lý header như mong đợi | Kiểm tra topology; không dựa vào việc cố tạo duplicate headers |

Không trả nguyên response nội bộ gồm stack trace, URL có token, raw headers hoặc proxy trace cho client. **Lỗi kiểm tra header là tín hiệu có ích** nhưng không phải bằng chứng tự động rằng người gọi đang tấn công: upstream data, encoding lỗi hoặc client cũ cũng có thể gây lỗi.

### CRLF còn có thể tạo log injection

Nếu server ghi raw giá trị header hoặc query vào text log, những ký tự xuống dòng có thể làm **một sự kiện trông như nhiều dòng**. Đây là **log injection**, khác với việc header bị phân tích sai trên HTTP wire.

Ví dụ structured logging nên ghi:

```json
{
  "event": "http.header_value.rejected",
  "correlationId": "req-a71e",
  "headerName": "X-Request-ID",
  "reason": "INVALID_CONTROL_CHARACTER",
  "source": "request",
  "policyVersion": "headers-v2"
}
```

Ưu tiên structured logs với trường đã chuẩn hóa, giới hạn kích thước và không đưa raw token, cookie, `Authorization` hoặc full URL có thông tin riêng tư vào telemetry phổ thông. Nếu bắt buộc lưu raw input để điều tra, cần bảo vệ quyền truy cập, retention và encode newline cho định dạng log.

### Giới hạn số lượng và kích thước headers

HTTP servers/proxies thường có giới hạn header count/bytes. Hệ thống nên cấu hình request header size limits, tổng request size, response header budgets và deadline phù hợp để giảm DoS/resource exhaustion. **Một giá trị header hợp lệ về cú pháp nhưng dài hàng megabytes vẫn không thích hợp**; đưa nội dung lớn vào response body qua schema và content-type.

## 21. Ma trận kiểm thử HTTP header injection

Bài test cần chứng minh **input chưa tin cậy không làm thay đổi cấu trúc headers** ngoài contract, đồng thời kiểm tra chính sách cụ thể của `Location`, cookie, filename, CORS và outbound requests. Tránh chỉ đếm HTTP status hoặc quét chuỗi marker mà không xác định vị trí nguồn và sink.

| Nhóm | Test input/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Opaque ID | `requestId = "req_123"` | Header cố định nhận đúng giá trị hợp lệ |
| CRLF dạng byte/ký tự thực | Chuỗi có `\r\n` giữa ID | Reject trước set header hoặc library từ chối |
| CR đơn lẻ | Giá trị chứa `\r` | Reject |
| LF đơn lẻ | Giá trị chứa `\n` | Reject |
| Ký tự điều khiển khác | NUL hoặc control characters không hợp lệ | Reject theo field contract |
| Dạng phần trăm | Literal `%0d%0a` | Không bị decode thành CRLF **sau** validation rồi ghi vào header |
| Double-encoded data | Giá trị qua nhiều decode layers | Không có parser mismatch; validate tại giá trị cuối dùng ở sink |
| Giá trị dài bất thường | Header value vượt quota | Reject, không gây tràn header buffer hoặc DoS |
| Header name từ request | `Set-Cookie`/`Location`/`Content-Length` được đề nghị | Không nhận name ngoài allowlist |
| Location hợp lệ | Route key `home` | Đúng internal redirect đã định |
| Location ngoài chính sách | URL HTTPS trỏ domain khác | Reject/fallback cố định, dù không có CRLF |
| Location có CRLF | Chuỗi route chứa newline và marker header | Không sinh header marker mới |
| Cookie | Client đề xuất `session` hoặc cookie attributes | Không chi phối session token/attributes |
| Duplicate cookie | Response cần nhiều Set-Cookie | Giữ semantics hợp lệ qua proxy/browser |
| Filename có quote | `report"draft.pdf` | Header helper encode/quote đúng hoặc từ chối theo contract |
| Filename Unicode | Tên tệp có dấu tiếng Việt | Encoding `Content-Disposition` theo thư viện và policy |
| Filename chứa CRLF | Metadata upload độc hại | Không tạo header thứ hai |
| CORS ngoài allowlist | Origin không được duyệt | Không cấp ACAO/credentials |
| CORS hợp lệ | Origin khớp allowlist | ACAO chính xác và `Vary: Origin` phù hợp |
| Forwarded host giả | Client gửi `X-Forwarded-Host` tùy ý | Public URLs không đổi sang host ngoài policy |
| Header outbound | Trace ID chứa control character | HTTP client reject trước request |
| Request smuggling boundary | H1/H2 proxy/backend framing differences | Không chấp nhận framing mâu thuẫn; test riêng protocol stack |
| Cache | Shared cache với response nhạy cảm | Cache key/`Vary`/privacy directives đúng policy |
| Log | Header chứa newline | Một sự kiện log có cấu trúc, không bị giả dòng |
| Không có quyền | User không được download tài liệu | Không gửi file dù filename/headers hợp lệ |
| Thay phiên bản framework/proxy | Update Node/Python/Java/Go hoặc gateway | Regression test giữ nguyên contract bảo mật |

### Quan sát đúng điều đang kiểm thử

Một negative test cho HTTP response header injection có thể dùng **marker header vô hại** như `X-Test-Injection` và xác minh:

1. Request có ký tự xuống dòng thực bị từ chối hoặc được xử lý như data theo contract.
2. Response cuối cùng **không chứa** header `X-Test-Injection` ngoài ý định.
3. Không có cookie, redirect, cache directive hay security header bị thay đổi.
4. Proxy/CDN không biến một giá trị thành nhiều header fields.
5. Không có side effect liên quan đến phiên, tài nguyên hoặc downstream job.

Nếu response từ chối với status khác mong đợi nhưng không tạo cấu trúc header mới, đó có thể là **khác biệt về error handling**, chưa chắc là exploit. Phải phân loại tách biệt functional bug và vulnerability.

## 22. Unit test với dữ liệu CRLF không phá hoại

### 22.1. Node.js: test schema của một header value

```js
import assert from "node:assert/strict";
import test from "node:test";
import { validateHeaderValue } from "node:http";

function parseOpaqueRequestId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("INVALID_REQUEST_ID");
  }
  validateHeaderValue("X-Request-ID", value);
  return value;
}

test("chấp nhận request ID thuộc contract", () => {
  assert.equal(parseOpaqueRequestId("req_2026-A"), "req_2026-A");
});

test("từ chối CRLF và line breaks riêng lẻ", () => {
  for (const value of [
    "req\r\nX-Test-Injection: yes",
    "req\r",
    "req\n",
    "req\u0000",
  ]) {
    assert.throws(() => parseOpaqueRequestId(value));
  }
});

test("từ chối chuỗi có ký tự ngoài domain ID", () => {
  assert.throws(() => parseOpaqueRequestId("req with spaces"));
  assert.throws(() => parseOpaqueRequestId("x".repeat(1000)));
  assert.throws(() => parseOpaqueRequestId({ value: "req" }));
});
```

Ở test thứ hai, biểu thức string `"req\r\nX-Test-Injection: yes"` được JavaScript hiểu là **có CR/LF thực trong string tại runtime**, không phải bốn ký tự `\` + `r` + `\` + `n`. Unit test này xác minh **input contract**, chưa chứng minh toàn bộ HTTP server/proxy đã ngăn response splitting; cần test qua HTTP stack thật.

### 22.2. Test HTTP response qua framework

Trong một ứng dụng Express với test client như Supertest, có thể kiểm tra:

```ts
// Pseudocode test: app, auth/test fixtures được cấu hình trong project.
const response = await request(app)
  .get("/track")
  .query({ requestId: "req\r\nX-Test-Injection: yes" });

assert.equal(response.status, 400);
assert.equal(response.headers["x-test-injection"], undefined);
assert.equal(response.headers["x-request-id"], undefined);
```

Thực tế `.query()` sẽ URL-encode query string theo client thư viện, và web server sẽ parse/decode theo cơ chế của nó. Đây là điều **nên kiểm thử**: endpoint nhận giá trị logic chứa CRLF, validation reject, và response không có header giả. Không cần tự gửi HTTP request thô trên mạng production để chứng minh điều đó.

Với error cases, kiểm tra `Content-Type` và body của response không lộ raw stack trace hoặc request headers nhạy cảm. Trong một luồng tạo redirect, test thêm rằng `Location` vẫn là một **route cố định** khi `next` sai.

### 22.3. Test Content-Disposition và filename

```text
Given: tên file upload có dấu nháy và ký tự xuống dòng
When: server tạo response download
Then:
  - Tên file phải qua policy hoặc header serializer phù hợp
  - Response không được xuất hiện bất kỳ header line mới từ tên file
  - Download chỉ sử dụng file ID đã được authorize
  - Nếu tên file bị từ chối, response lỗi được tạo trước khi stream body
```

Với filename Unicode, xác minh **browser nhận tên đúng hoặc fallback chấp nhận được** theo `Content-Disposition`. Không nên chỉ assert bằng so khớp raw string `filename="..."` vì `filename*`/encoding có thể hợp lệ nhưng khác biểu diễn.

## 23. Integration tests: kiểm tra cả CDN, proxy và HTTP versions

Một ứng dụng chạy local với unit test có thể không gặp lỗi khi đi qua **gateway chuyển HTTP/2 sang HTTP/1.1** hoặc proxy tự thêm headers. Vì vậy cần ít nhất một đường kiểm thử **tương ứng với topology production** trong môi trường cô lập:

```mermaid
flowchart TD
    T["Test client và dữ liệu giả"] --> E["Edge/CDN/Gateway thử nghiệm"]
    E --> P["Reverse proxy / protocol conversion"]
    P --> A["Application HTTP stack"]
    A --> P
    P --> E
    E --> O["Kiểm tra status, header list, cache và browser"]
    O --> R["Bằng chứng regression và trace"]
```

### Những kết luận nên có

- Header values chứa CR/LF bị từ chối hoặc không làm thay đổi field structure.
- HTTP/1.1, HTTP/2 và HTTP/3 (nếu thực tế sử dụng) được xử lý nhất quán theo HTTP spec và policy.
- Header forwarding/duplication không khiến client được chọn security-sensitive header names.
- Proxy không phản chiếu `Host`/`X-Forwarded-*` giả vào reset link hoặc redirect.
- CORS response có `Vary` phù hợp khi output phụ thuộc Origin, và credentials không được cấp cho origin không duyệt.
- Cookies, `Content-Disposition`, cache directives và security headers giữ nguyên semantics qua lớp trung gian.
- Logs có thể correlating request nhưng không lưu raw authorization/cookies/tokens hoặc giả dòng audit.

### Ghi rõ môi trường thử nghiệm

Một báo cáo tốt phải có **HTTP version tại từng hop**, runtime/framework version, tên proxy/gateway, lựa chọn route, test input ở mức **logical characters** và kết quả cuối cùng ở mức **header fields**. Không chỉ ghi “đã gửi payload CRLF và thấy status 400” vì điều đó chưa xác định tầng nào từ chối hoặc đường khác có tồn tại hay không.

### Không cần khai thác phá hoại để có bằng chứng

Mục tiêu test đầu tiên là xác nhận các **bất biến**: không tạo header mới, không đổi cookie/Location/CORS/cache, không cho raw input thay protocol structure. Dùng marker vô hại, test server/caches cô lập và synthetic identities; không thử đầu độc cache dùng chung hoặc thay cookie của người dùng thật.

## 24. Các quan niệm sai thường gặp

| Quan niệm | Cách hiểu chính xác |
| --- | --- |
| “HTTP/2 không dùng CRLF nên không thể có header injection.” | H2 không dùng wire-format dòng CRLF, nhưng proxy conversion và policy/header mapping vẫn có thể lỗi |
| “Dùng `res.setHeader` là mọi header value an toàn.” | API có thể chặn invalid bytes, không tự kiểm tra URL/cookie/CORS/business semantics |
| “Chỉ cần xóa `%0d%0a`.” | Cần phân biệt literal percent text, decoded CRLF và nhiều bước parser; chặn tại sink |
| “HTML escape input rồi gắn header sẽ an toàn.” | HTML encoding không phải HTTP field serialization và không thay field policy |
| “URL là HTTPS nên `Location` an toàn.” | Một URL HTTPS vẫn có thể dẫn tới host ngoài allowlist hoặc open redirect |
| “Có marker header mới nghĩa là response splitting/RCE.” | Header line injection không tự chứng minh response splitting hoặc chạy code |
| “Client được phép chọn `X-*` nên không sao.” | Một custom header vẫn có thể dùng làm identity/routing hoặc ảnh hưởng ứng dụng upstream |
| “Cookie có HttpOnly nên không bị lạm dụng.” | HttpOnly không thay session integrity, header policy hoặc authorization |
| “CORS đúng syntax là bảo mật.” | Syntax hợp lệ nhưng phản chiếu mọi Origin cùng credentials có thể sai policy |
| “DB đã lưu từ trước nên filename/header metadata đáng tin.” | Dữ liệu vẫn có thể do user khác tạo; cần kiểm tra tại output sink |
| “Header lỗi thì fallback sang socket.write.” | Bypass HTTP library có thể tạo lại chính lỗ hổng CRLF |
| “Bản vá framework đã đủ cho toàn bộ hệ thống.” | Proxy, headers động, custom serialization và business policies vẫn phải test |
| “Có Content-Length mới gây response splitting.” | Framing có nhiều điều kiện; cần phân tích toàn bộ pipeline, không đoán từ một field |
| “Sanitize CRLF thì không cần authorization.” | CRLF validation không xác minh principal, tenant hoặc resource |

## 25. Tình huống tự đánh giá

### Tình huống A — Redirect tới URL do user cung cấp

Endpoint nhận `next`, gọi `res.redirect(next)`. Framework từ chối input chứa CRLF nhưng chấp nhận URL HTTPS tới một host ngoài.

**Phân tích:** Header serialization có thể đã chống CRLF, nhưng vẫn còn **open redirect**. Cần route mapping hoặc URL allowlist theo contract. Không đánh đồng hai lỗi hoặc bỏ qua kiểm tra URL vì CRLF đã bị ngăn.

### Tình huống B — Filename trong Content-Disposition

Tên file lấy từ một record DB do user tải lên. Backend nối raw tên vào `attachment; filename="..."`.

**Phân tích:** Database không thay đổi độ tin cậy của tên file. Cần file ID/authorization riêng và helper encoder `Content-Disposition`, không nối trực tiếp dấu nháy hoặc control chars vào header. Kiểm thử cả tên Unicode, CRLF và duplicate attributes.

### Tình huống C — Header nội bộ do mobile client gửi

Một ứng dụng mobile gửi `X-Tenant-Role: admin`; gateway forward nguyên header và backend dùng nó để cấp quyền.

**Phân tích:** Lỗ hổng chính là **header-based trust spoofing/authorization failure** dù không có CRLF. Client không có thẩm quyền tự khai báo role; gateway phải strip các headers đặc quyền từ Internet và backend xác minh identity.

### Tình huống D — HTTP/2 ở CDN, HTTP/1.1 tới app

Nhóm QA chỉ kiểm tra một handler HTTP/2 ở local và kết luận không có response header injection vì không có CRLF trên wire.

**Phân tích:** Cần hiểu **đường production**: CDN/gateway có thể chuyển protocol và normalize headers. Không suy diễn H2 nghĩa là không có lỗi ở tầng H1 backend. Kiểm thử có scope và ghi version, header list qua toàn bộ topology.

### Tình huống E — Origin CORS được reflect nhưng không có CRLF

Ứng dụng đặt `Access-Control-Allow-Origin` bằng Origin header của request và bật credentials, đồng thời từ chối CRLF.

**Phân tích:** Không nhất thiết có header injection về cú pháp; nhưng **CORS policy sai** nếu cho mọi origin. Cần exact allowlist, `Vary: Origin` và authentication/authorization độc lập.

### Tình huống F — Một header lỗi làm server tự viết response thô

Developer gặp exception “invalid header value” nên thêm fallback ghi `HTTP/1.1 302...\r\n` trực tiếp ra TCP connection.

**Phân tích:** Fallback có thể vô hiệu validation của HTTP stack và tạo ranh giới parsing không an toàn. Không sửa bằng raw HTTP; hãy reject dữ liệu hoặc chọn giá trị an toàn theo business policy, rồi dùng structured response API.

### Tình huống G — CRLF trong request log

Không có header mới trên response, nhưng log text lại xuất hiện thêm dòng giả khi một field chứa newline.

**Phân tích:** Đây là **log injection** ở log sink, không phải bằng chứng trực tiếp về header injection. Sử dụng structured logs, encode/giới hạn raw fields và không ghi dữ liệu nhạy cảm.

### Tình huống H — Set-Cookie do user tự chọn

Một endpoint cho phép request gửi cookie name/value/attributes, sau đó backend ghép thành `Set-Cookie`, nhưng HTTP stack đã từ chối CRLF.

**Phân tích:** Ngoài bảo vệ cú pháp CRLF, cookie identity/attributes là **quyết định bảo mật của server**. Dùng cookie API, token do server phát và các thuộc tính cố định; không cho người dùng tự cấp session cookie có hiệu lực.

## 26. Checklist code review cho HTTP header injection

1. Có nguồn HTTP query/path/body, upload metadata, DB, queue, upstream API hoặc AI output nào được đưa vào **response/request headers** không?
2. Có code nào dùng **raw socket/string concatenation** để tự tạo HTTP/1.x status line, header lines, dấu CRLF hoặc CRLF CRLF không?
3. Header names có đến từ **tập cố định do ứng dụng sở hữu**, hay client có thể gửi tên header tự do?
4. Đã loại `Content-Length`, `Transfer-Encoding`, `Host`, `Set-Cookie`, `Location`, CORS/security headers và các field có quyền cao khỏi generic override APIs chưa?
5. Với values dạng opaque ID, có schema kiểu/độ dài/ký tự và reject CR, LF, NUL/control characters không phù hợp không?
6. Có tránh **double decoding/canonicalization mismatch** khiến CRLF chỉ xuất hiện sau lúc validate không?
7. Ứng dụng có dùng **HTTP framework/client structured APIs**, tránh bypass validation khi gặp exception không?
8. Với `Location`, có route ID/URL parser + exact destination allowlist và kiểm tra open redirect không?
9. Với `Set-Cookie`, có dùng cookie API, token từ server và các thuộc tính `Secure`/`HttpOnly`/`SameSite` phù hợp không?
10. Với `Content-Disposition`, filename có được validate/encode bằng thư viện đúng chuẩn thay vì nối raw string không?
11. Với `Access-Control-Allow-Origin`, có exact-origin allowlist, credentials policy và `Vary: Origin` đúng khi cần không?
12. Với custom headers, có giới hạn **tên**, **giá trị** và người có quyền đặt chúng không?
13. HTTP clients có ngăn forward `Authorization`, `Cookie`, `Host`, hop-by-hop headers, forwarded identity hoặc internal role từ client không đáng tin không?
14. `Host`/`X-Forwarded-*` có chỉ được tin qua proxy được xác thực/configured, không lấy raw từ Internet để tạo reset URLs không?
15. Đã test đúng **HTTP versions và proxy chain** của production, nhất là H2/H3 ↔ H1 conversion chưa?
16. Duplicate headers và `Set-Cookie` có được xử lý theo field-specific semantics, không tự comma-join chung không?
17. Cache/CDN có chính sách `Cache-Control`, `Vary`, cache key và thông tin nhạy cảm phù hợp không?
18. Header limits (count/bytes), request deadline và response header budgets có được cấu hình không?
19. Khi invalid header bị từ chối, hệ thống có **fail closed**, không tự viết response thô hoặc tăng quyền không?
20. Public errors/logs có tránh raw headers, `Authorization`, cookies, URL có token, stack traces và CRLF log forging không?
21. Test có bao gồm CRLF thực, CR/LF riêng, percent-encoded input, filename quote, origin ngoài policy và raw custom header name không?
22. Unit tests có xác minh business contract, integration tests có xác minh **header list thực tế** không chứa marker hoặc field bất ngờ không?
23. Có kiểm tra authorization trước khi stream file, redirect tài nguyên và truy cập dữ liệu tenant khác không?
24. Khi framework/server/proxy được cập nhật, có regression tests kiểm tra lại cấu trúc headers, redirects, cookies, CORS và caching không?

## 27. Kết luận

**HTTP header injection là lỗi khi dữ liệu không tin cậy vượt ranh giới giữa giá trị header và cấu trúc thông điệp HTTP.** Với HTTP/1.1, CRLF là một phần quan trọng của ranh giới này; với HTTP/2/3, framing khác đi nhưng nguy cơ vẫn có thể tồn tại qua header mapping, giao thức chuyển tiếp và logic ứng dụng.

Phương án phòng vệ vững chắc có các đặc điểm:

- **Không tự ghép response/request thô**; dùng API HTTP framework và client libraries được duy trì.
- **Header names cố định hoặc allowlist**, không nhận quyền viết `Location`, cookie, CORS, framing hoặc security headers từ client.
- **Validate value theo từng header**: route/URL cho `Location`, cookie API cho `Set-Cookie`, formatter đúng cho `Content-Disposition`, allowlist Origin cho CORS, opaque schema cho correlation ID.
- **Reject control characters và kiểm soát normalization**, nhưng không coi “đã xóa CRLF” là lời giải cho open redirect, quyền tài nguyên, cache hoặc SSRF.
- **Kiểm thử toàn tuyến** qua application, reverse proxy, CDN và các HTTP versions đang sử dụng; xác minh headers thực tế, side effects, cache và lỗi.
- **Giảm hậu quả** bằng authorization, least privilege, quotas, structured logging và failure behavior có kiểm soát.

**Ghi nhớ:** *Bảo vệ HTTP headers không phải việc thay một vài ký tự trong chuỗi.* Cần giữ dữ liệu ngoài cú pháp giao thức **và** bảo đảm mỗi header chỉ mang **quyền, đích, metadata** mà nghiệp vụ đã cho phép. Một HTTP stack từ chối CRLF là lớp phòng vệ có giá trị, nhưng không thay thế chính sách bảo mật ở application và các thành phần trung gian.
