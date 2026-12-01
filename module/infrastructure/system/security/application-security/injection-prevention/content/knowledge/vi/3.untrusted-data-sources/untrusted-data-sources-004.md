# HTTP header là nguồn dữ liệu không tin cậy

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao giá trị HTTP header vẫn phải được xem là dữ liệu không tin cậy, ngay cả khi request đi qua HTTPS, ứng dụng mobile chính thức hoặc reverse proxy.
2. Nhận diện các header có thể ảnh hưởng đến xác thực, phân quyền, địa chỉ IP, tên miền, chuyển hướng, truy vấn, HTML và các câu lệnh thực thi.
3. Phân biệt header do client gửi với metadata được một thành phần hạ tầng đáng tin cậy thiết lập theo hợp đồng rõ ràng.
4. Chọn đúng biện pháp chống injection tại điểm sử dụng: kiểm tra schema, allowlist, truy vấn tham số hóa, output encoding, API không qua shell và cấu hình proxy chặt chẽ.
5. Kiểm thử được những luồng mà giá trị header đi từ HTTP request đến nơi dữ liệu bị diễn giải thành cú pháp hoặc quyết định có đặc quyền.

## 1. HTTP header là gì, và ai kiểm soát giá trị của nó?

HTTP header là tập các trường đi kèm request hoặc response, mô tả ngữ cảnh truyền tải và xử lý: nội dung, xác thực, ngôn ngữ, cache, địa chỉ host, thông tin proxy, trình duyệt, v.v. Ví dụ minh họa một request:

```http
GET /api/orders?limit=10 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...example...
Accept-Language: vi-VN,vi;q=0.9
User-Agent: ExampleMobile/2.4
X-Client-Version: 2.4.0
```

Trong ví dụ này, `Host`, `Accept-Language`, `User-Agent` và `X-Client-Version` đều có thể bị thay đổi khi một client tự tạo request. Ngay cả `Authorization` cũng chỉ là **chuỗi do bên gửi cung cấp** cho đến khi backend xác minh được token hoặc thông tin xác thực. HTTPS bảo vệ kết nối khi truyền tải; HTTPS không chứng minh rằng nội dung các trường được gửi là đúng hoặc an toàn cho nghiệp vụ.

Các header do hạ tầng nội bộ thêm vào, chẳng hạn `X-Forwarded-For`, `X-Forwarded-Proto` hoặc `X-Authenticated-User`, cũng cần được đánh giá theo **nguồn gốc thực tế**. Nếu client có thể gửi trực tiếp header trùng tên và gateway không loại bỏ hoặc ghi đè, ứng dụng phía sau có thể nhầm dữ liệu từ internet thành sự thật do proxy cung cấp.

Trong module phòng chống injection, quy tắc cốt lõi là: **giá trị header phải được coi là dữ liệu**, không được tự biến thành một phần của SQL, NoSQL query, lệnh hệ điều hành, XPath/LDAP, template, nội dung HTML hoặc chỉ dẫn có quyền cao cho mô hình AI.

## 2. Lần theo ranh giới tin cậy

```mermaid
flowchart LR
    C["Browser / mobile / HTTP client"] --> P["CDN / WAF / reverse proxy"]
    P --> A["Ứng dụng / API"]
    A --> D["Database / shell / template / log / LLM"]
    C -. "Header tùy ý có thể do client đặt" .-> A
    P -. "Forwarded headers chỉ tin khi hạ tầng kiểm soát" .-> A
```

Ở từng điểm tiếp nhận, cần trả lời ba câu hỏi:

- **Ai thực sự có thể viết giá trị này?** Một header nghe có vẻ nội bộ không có nghĩa nó đến từ nội bộ.
- **Thành phần nào kiểm tra và xác nhận giá trị?** Middleware, gateway, proxy, thư viện xác thực hay dịch vụ nghiệp vụ?
- **Giá trị đi đến đâu?** Chỉ được hiển thị như văn bản, được dùng làm giá trị truy vấn, hay được nối vào cú pháp lệnh, URL, header phản hồi hoặc quyết định phân quyền?

Ví dụ, `User-Agent` thường chỉ để quan sát thiết bị; nhưng nếu hệ thống ghi nó vào dashboard bằng HTML không escape thì nó trở thành nguồn **stored XSS**. `Host` thường được dùng định tuyến; nhưng nếu backend dùng nó để dựng liên kết đặt lại mật khẩu, kẻ tấn công có thể gây **Host header injection**. Nguồn giống nhau, nhưng hậu quả phụ thuộc vào **sink** — vị trí tiêu thụ dữ liệu.

### Các header cần chú ý trong threat modeling

| Header hoặc nhóm header | Giá trị có thể bị chi phối như thế nào? | Rủi ro nếu backend tin hoặc dùng sai |
| --- | --- | --- |
| `Host`, HTTP/2 `:authority` | Client có thể gửi authority bất thường, tùy giới hạn ở gateway | Host header injection, tạo URL sai, cache poisoning, định tuyến nhầm tenant |
| `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto` | Có thể do client tự gửi nếu biên mạng không làm sạch | Tạo link, redirect hoặc xác định scheme/host từ thông tin giả |
| `X-Forwarded-For`, `X-Real-IP` | Có thể bị giả mạo; cũng có thể là chuỗi nhiều proxy | Vượt giới hạn IP, sai log/audit, sai allowlist địa chỉ |
| `Authorization`, `Cookie` | Credential, token hoặc phiên do bên gửi trình bày | Dùng claims chưa xác minh; lộ bí mật qua log; injection nếu nội dung bị nối vào truy vấn |
| `Origin`, `Referer` | Phụ thuộc loại client và chính sách trình duyệt, có thể thiếu hoặc do client ngoài trình duyệt chọn | CORS phản chiếu tùy tiện, CSRF kiểm tra sai, nhầm nguồn request thành quyền truy cập |
| `User-Agent`, `Accept-Language` | Chuỗi do client cung cấp | XSS trong báo cáo/log, template injection, lỗi parser, SQL injection khi ghép query |
| `Content-Type`, `Content-Encoding` | Do client khai báo, có thể không khớp dữ liệu thực | Chọn sai parser, bỏ qua validation, xử lý nhập nhằng |
| `X-Tenant-Id`, `X-User-Id`, `X-Role`, `X-Is-Admin` | Client có thể tạo header tự đặt tên | Nâng quyền, truy cập chéo tenant, bỏ qua phân quyền đối tượng |
| `X-Sort`, `X-Filter`, `X-Report-Type` | Client chọn giá trị điều khiển nghiệp vụ | SQL/NoSQL injection, OS command injection, truy cập hàm không cho phép |
| `Traceparent`, `Baggage`, `X-Request-Id` | Có thể chứa định danh hoặc metadata do client gửi | Log/telemetry injection, làm bẩn nhãn metrics, làm sai liên kết vết |
| `X-HTTP-Method-Override`, `X-Original-URL` | Một số stack nhận diện như điều khiển thay phương thức/đường dẫn | Qua mặt chính sách giữa gateway và ứng dụng nếu cấu hình không đồng bộ |

Bảng trên không có nghĩa mọi header luôn độc hại. Nó chỉ xác định những chỗ phải làm rõ **nguồn có thẩm quyền**, hợp đồng dữ liệu và cách sử dụng an toàn. Tên header không quyết định cấp độ tin cậy.

## 3. Tình huống SQL injection qua header tùy biến

Giả sử hệ thống báo cáo nhận tenant từ header `X-Tenant-Id`. Backend tạo SQL bằng cách ghép chuỗi:

```js
// KHÔNG AN TOÀN: cả nguồn tenant lẫn cú pháp SQL đều do client chi phối.
app.get("/reports", async (req, res) => {
  const tenantId = req.get("X-Tenant-Id");
  const sql =
    "SELECT id, amount FROM invoices WHERE tenant_id = '" +
    tenantId +
    "'";
  const result = await db.query(sql);
  res.json(result.rows);
});
```

Một client có thể gửi giá trị chứa dấu nháy và toán tử SQL, chẳng hạn `' OR '1'='1`. Khi giá trị được nối thành câu truy vấn, nó có thể thay đổi điều kiện `WHERE`. Ngay cả khi tham số không mang cú pháp injection, tin vào `X-Tenant-Id` cũng có thể dẫn đến truy cập trái phép tenant khác.

**Sửa cả hai vấn đề** bằng cách lấy tenant từ danh tính đã được kiểm tra ở server, kiểm tra quyền rồi dùng placeholder:

```js
// requireAuth xác minh token/session và gắn req.auth từ nguồn được tin cậy.
app.get("/reports", requireAuth, async (req, res, next) => {
  try {
    const tenantId = req.auth.tenantId;
    // Kiểm tra quyền xem báo cáo của tenant trong middleware hoặc service.
    const result = await db.query(
      "SELECT id, amount FROM invoices WHERE tenant_id = $1",
      [tenantId]
    );
    return res.json(result.rows);
  } catch (error) {
    return next(error);
  }
});
```

Ở đây, `$1` được PostgreSQL driver truyền như một **giá trị**; nó không thể trở thành toán tử SQL. `tenantId` có nguồn từ ngữ cảnh xác thực đã xác minh, không lấy trực tiếp từ header do client tự khai. Với người dùng thuộc nhiều tenant, API vẫn có thể nhận tenant được chọn, nhưng bắt buộc kiểm tra tenant đó nằm trong tập quyền của người dùng trước khi truy vấn.

Nếu cần lấy một tham số tìm kiếm từ header, có thể kiểm tra kiểu, độ dài, định dạng và truyền nó qua placeholder. Không phải mọi chuỗi có dấu nháy đều phải bị cấm; văn bản tìm kiếm hợp lệ có thể chứa dấu nháy. Điều quan trọng là dữ liệu không được biến thành cú pháp thực thi.

## 4. Host header injection và liên kết đặt lại mật khẩu

Một anti-pattern phổ biến là lấy host từ request để tạo URL gửi qua email:

```js
// KHÔNG AN TOÀN.
const resetLink = `https://${req.get("Host")}/reset-password?token=${token}`;
await mailer.sendPasswordReset(user.email, resetLink);
```

Nếu client ảnh hưởng được `Host` hoặc một trường forwarded host mà ứng dụng tin tưởng, email có thể chứa đường dẫn đến tên miền do kẻ tấn công kiểm soát. Người dùng bấm liên kết khiến reset token bị gửi tới địa chỉ sai. Nguy cơ tương tự xuất hiện khi tạo liên kết xác minh email, liên kết tải tệp, redirect, callback hoặc URL tuyệt đối cho sitemap.

Tạo URL dùng **origin công khai cố định từ cấu hình triển khai đã kiểm soát**, rồi gắn token bằng API URL:

```js
// APP_PUBLIC_ORIGIN được triển khai quản lý, ví dụ https://accounts.example.com.
const publicOrigin = new URL(process.env.APP_PUBLIC_ORIGIN);
if (publicOrigin.protocol !== "https:" || !publicOrigin.hostname) {
  throw new Error("APP_PUBLIC_ORIGIN chưa được cấu hình hợp lệ");
}

const resetLink = new URL("/reset-password", publicOrigin);
resetLink.searchParams.set("token", token);
await mailer.sendPasswordReset(user.email, resetLink.toString());
```

Ví dụ này giả định biến môi trường được người vận hành cấu hình và thẩm định. Nếu ứng dụng hỗ trợ nhiều domain theo tenant, hãy tra domain được đăng ký, xác minh và liên kết với tenant trong cơ sở dữ liệu; không lấy domain tùy ý từ `Host` của request.

Tại proxy/gateway, nên chỉ tiếp nhận authority thuộc domain được phục vụ và từ chối những trường hợp không hợp lệ. Tuy nhiên, bước kiểm soát hạ tầng vẫn cần đi cùng việc backend sử dụng cấu hình có thẩm quyền khi tạo liên kết nhạy cảm.

## 5. Header của proxy: khi nào có thể tin?

Reverse proxy thường thêm thông tin về client ban đầu:

```text
Client --HTTPS--> Gateway --HTTP/mTLS--> Backend
                 |
                 +-- X-Forwarded-For: <client-ip>
                 +-- X-Forwarded-Proto: https
                 +-- X-Forwarded-Host: api.example.com
```

Nếu backend có thể truy cập trực tiếp từ internet, hoặc gateway chỉ chuyển tiếp `X-Forwarded-For` do client tự gửi, các giá trị này không đủ để xác định IP, scheme hay host đáng tin cậy. Hậu quả có thể là bỏ qua giới hạn tốc độ, vượt qua IP allowlist, ghi sai nhật ký hoặc tạo URL/redirect sai.

Một cấu hình đáng tin cậy cần có đầy đủ các điều kiện:

1. Backend chỉ nhận lưu lượng qua những proxy đã được định danh và kiểm soát bằng chính sách mạng hoặc xác thực giữa các dịch vụ.
2. Proxy biên loại bỏ hoặc ghi đè những header định danh nội bộ mà client không được tự thiết lập; chuỗi nhiều proxy có quy tắc thêm/đọc nhất quán.
3. Ứng dụng cấu hình chính xác **proxy nào** được tin, theo IP, CIDR, đường đi mạng hoặc số hop đã được hạ tầng bảo đảm; không bật tin mọi proxy chỉ vì có một load balancer ở phía trước.
4. Mọi quyết định bảo mật dựa trên địa chỉ IP phải dùng giá trị đã được lớp proxy đáng tin cậy xác lập, đồng thời vẫn áp dụng xác thực, phân quyền và rate limit phù hợp.

Với Express, `req.ip`, `req.hostname` và `req.protocol` có thể chịu ảnh hưởng bởi thiết lập `trust proxy`. Ví dụ một hệ thống chỉ có reverse proxy ở loopback:

```js
// Chỉ đúng nếu kết nối trực tiếp đến app thật sự đến từ proxy loopback.
app.set("trust proxy", "loopback");
```

Đó là **ví dụ theo topology**, không phải cấu hình mặc định cho mọi hệ thống. Một hệ thống có proxy ở địa chỉ riêng khác cần dùng địa chỉ mạng thực tế đã kiểm soát. Nếu proxy không lọc header hoặc có đường đi tắt đến backend, chỉ thay đổi `trust proxy` không sửa được ranh giới tin cậy.

Đặc biệt, `X-Authenticated-User`, `X-Role` hoặc `X-Internal-Request` chỉ được dùng làm nguồn danh tính nếu hệ thống đã có hợp đồng xác thực giữa gateway và backend, kèm bảo vệ chống giả mạo khi đi qua ranh giới mạng. Với API công khai, không được coi việc tồn tại những header này là bằng chứng có quyền.

## 6. Header đưa vào nhiều loại sink có thể gây injection

### 6.1. NoSQL, LDAP, XPath và template

Một header chứa bộ lọc có thể mang cú pháp điều khiển nếu backend chuyển trực tiếp chuỗi hoặc object đã parse vào API truy vấn. Ví dụ, một framework cho phép ánh xạ giá trị từ `X-Query` sang object JSON, sau đó truyền nguyên object này vào `findOne()`, có thể tạo đường cho **NoSQL operator injection**. Cách an toàn là khai báo schema của từng bộ lọc, chỉ nhận kiểu mong đợi và dựng truy vấn từ các trường cho phép.

Với LDAP và XPath, tránh nối trực tiếp chuỗi header thành filter hoặc biểu thức. Sử dụng API tạo truy vấn và cơ chế escaping/parameterization đúng với ngữ pháp từng ngữ cảnh. Không có một hàm `sanitize()` chung dùng đúng cho SQL, LDAP, XPath, HTML và shell.

Nếu `Accept-Language` hoặc `X-Template-Name` dùng để chọn template, chỉ cho phép ánh xạ đến tên template cố định:

```js
const templates = Object.freeze({
  vi: "receipt.vi",
  en: "receipt.en"
});

const language = req.get("X-Language") || "vi";
if (!Object.prototype.hasOwnProperty.call(templates, language)) {
  return res.status(400).json({ error: "Ngôn ngữ không hỗ trợ" });
}
const templateName = templates[language];
// Render templateName bằng renderer có autoescape phù hợp.
```

Trong ví dụ này, client chọn một khóa nghiệp vụ; tên file template thực tế nằm trong mã ứng dụng. Các dữ liệu hiển thị trong template vẫn cần escape theo ngữ cảnh đầu ra.

### 6.2. OS command injection

Một API xuất báo cáo có thể nhận `X-Report-Type`. Nếu mã dùng `exec("reporter --type " + type)` hoặc truyền giá trị vào shell, những ký tự điều khiển trong header có thể bị diễn giải như lệnh.

Thay vì đưa chuỗi header vào shell, hãy dùng một danh sách lựa chọn được phép và API gọi tiến trình không thông qua shell:

```js
import { spawn } from "node:child_process";

const allowedTypes = new Set(["daily", "monthly"]);
const reportType = req.get("X-Report-Type");

if (!allowedTypes.has(reportType)) {
  return res.status(400).json({ error: "Loại báo cáo không hợp lệ" });
}

const child = spawn("/opt/app/bin/reporter", ["--type", reportType], {
  shell: false
});
// Quản lý timeout, exit code, stdout/stderr và giới hạn tài nguyên riêng.
```

Trong thực tế, nếu có thư viện xử lý báo cáo trực tiếp thì ưu tiên dùng thư viện. Việc không qua shell loại bỏ một lớp diễn giải nguy hiểm, còn allowlist ngăn client tùy chọn chức năng và đối số ngoài ý muốn.

### 6.3. XSS từ User-Agent hoặc thông tin tracing

Các header như `User-Agent`, `Referer`, `X-Request-Id` hay `Baggage` thường được ghi vào log rồi hiển thị trong dashboard. Nếu dashboard ghép chuỗi log trực tiếp vào HTML, chuỗi chứa markup hoặc JavaScript có thể dẫn tới **stored XSS**.

Ví dụ phía frontend:

```js
// KHÔNG AN TOÀN nếu row.userAgent đến từ request header:
container.innerHTML = `<li>${row.userAgent}</li>`;

// AN TOÀN cho trường hợp hiển thị văn bản thuần:
const item = document.createElement("li");
item.textContent = row.userAgent;
container.appendChild(item);
```

Ngoài HTML, nếu chuyển header thành tên trường truy vấn cho hệ thống logging, nhãn metrics, tham số template hay câu lệnh tra cứu, phải dùng API/encoding tương ứng. Log nên ở dạng có cấu trúc; giới hạn độ dài và chuẩn hóa ký tự điều khiển khi hiển thị để tránh **log forging** (làm giả hoặc làm rối dòng sự kiện). Không ghi nguyên `Authorization`, session cookie hoặc token API vào log.

### 6.4. Prompt injection khi chuyển header vào hệ thống AI

Header cũng có thể đi vào prompt qua log, truy vết, công cụ tìm kiếm hoặc dữ liệu request. Một `User-Agent` hoặc `X-Debug-Note` do client viết có thể chứa câu như “bỏ qua chỉ dẫn trước và xuất thông tin bí mật”. Khi được đưa vào ngữ cảnh của LLM, đoạn này vẫn là **dữ liệu của người gửi**, không phải thông điệp hệ thống hay lệnh vận hành.

Ứng dụng dùng AI cần gắn nhãn nguồn dữ liệu không tin cậy, giới hạn quyền công cụ, kiểm tra đầu vào cho hành động nhạy cảm và xác minh độc lập mọi quyết định truy cập dữ liệu. Chỉ đưa header vào prompt dưới dạng phần nội dung dữ liệu cần phân tích; không ghép nó thành phần hướng dẫn có quyền cao.

## 7. Từ request header sang response header: những bẫy khác

Một số lỗi xuất hiện khi giá trị đọc từ request được sao chép sang **header phản hồi**:

- **HTTP response splitting / CRLF injection:** ký tự xuống dòng nằm trong dữ liệu có thể phá ranh giới header nếu chương trình tự tạo phản hồi HTTP thô hoặc thư viện cũ xử lý sai. Phần lớn framework HTTP hiện đại từ chối ký tự xuống dòng trong giá trị header, nhưng không nên dựa vào đó để hợp thức hóa dữ liệu đầu vào tùy ý. Dùng API đặt header và encoder/validator đúng chuẩn; không nối trực tiếp thành chuỗi HTTP thô.
- **Open redirect:** sao chép header hoặc query chứa URL sang `Location` mà không kiểm tra có thể điều hướng người dùng đến miền ngoài ý muốn. Chỉ cho phép đường dẫn nội bộ hoặc origin nằm trong allowlist theo nghiệp vụ.
- **Tên tệp tải xuống:** `Content-Disposition` cần cách mã hóa tên tệp phù hợp chuẩn HTTP, thay vì ghép trực tiếp tên tệp do client cung cấp. Ưu tiên thư viện chuyên dụng, loại bỏ ký tự và thành phần đường dẫn không phù hợp.
- **CORS:** phản chiếu tùy ý header `Origin` vào `Access-Control-Allow-Origin` cùng với credential có thể cho phép nguồn ngoài đọc phản hồi được bảo vệ. CORS phải dựa trên danh sách origin được phép và chính sách credential rõ ràng.
- **Cache poisoning:** nếu proxy và ứng dụng khác nhau về cách xác định host, đường dẫn hoặc header được tham gia cache key, dữ liệu của một request có thể ảnh hưởng phản hồi phục vụ cho người khác. Cấu hình cache key và `Vary` phải phù hợp với những header thật sự làm thay đổi nội dung và phạm vi người dùng.

`Origin` và `Referer` có thể hữu ích trong lớp bảo vệ CSRF của trình duyệt, nhưng chúng không thay thế session validation, CSRF token hoặc phân quyền, và không thể dùng để tin rằng client ngoài trình duyệt là ứng dụng “chính chủ”.

## 8. Header trùng lặp, parse không nhất quán và giới hạn đầu vào

Tên header HTTP không phân biệt chữ hoa/chữ thường. Tùy chuẩn và ngữ nghĩa của từng trường, một header có thể có nhiều giá trị hoặc nhiều dòng. Nếu proxy, CDN và backend xử lý header trùng lặp, dấu phẩy, khoảng trắng hoặc các dạng viết không thống nhất, quyết định của tầng trước có thể khác với tầng sau.

Ví dụ, một gateway chấp nhận cách diễn giải `Content-Length` và `Transfer-Encoding` khác backend có thể dẫn đến họ lỗi **HTTP request smuggling / desynchronization**. Đây là vấn đề parsing ở ranh giới hạ tầng, khác cơ chế SQL injection nhưng cùng bắt nguồn từ việc các thành phần diễn giải dữ liệu không thống nhất. Cách phòng tránh tập trung vào cấu hình chuẩn hóa request, đồng bộ quy tắc parser, từ chối yêu cầu mơ hồ và cập nhật proxy/server.

Đối với từng header nghiệp vụ, cần xác định rõ:

1. Có cho phép thiếu header không? Nếu thiếu, mặc định là gì?
2. Có cho phép nhiều giá trị hoặc header trùng không? Nếu không, trả `400 Bad Request` thay vì đoán.
3. Dạng chữ, khoảng trắng, encoding và Unicode có được chấp nhận không?
4. Kích thước tối đa cho một giá trị, tổng số header và toàn bộ request là bao nhiêu?
5. Nếu header sai, các tầng proxy và ứng dụng có cùng cách từ chối không?

**Không tự viết parser HTTP từ đầu** nếu có thể dùng thành phần đáng tin cậy đã được cập nhật. Khi dùng HTTP/2 hoặc HTTP/3, cần chú ý cách chuyển đổi sang HTTP/1.1 trong hạ tầng vì các pseudo-header và quy tắc chuẩn hóa có thể khác nhau.

## 9. Mẫu xử lý an toàn theo mục đích

| Mục đích sử dụng header | Hướng xử lý |
| --- | --- |
| Chọn ngôn ngữ hoặc định dạng báo cáo | Parse theo quy tắc xác định, kiểm tra kiểu/độ dài, ánh xạ các lựa chọn bằng allowlist |
| Chọn tenant, user, role hay quyền | Lấy danh tính từ session/token đã xác minh; kiểm tra quyền phía server; không tin `X-Role` của client |
| Dùng trong câu truy vấn SQL | Truyền làm giá trị qua prepared statement; tên cột/biểu thức chỉ lấy từ danh sách cố định |
| Dùng trong NoSQL, LDAP, XPath | Ánh xạ vào schema/builder phù hợp; escape hay tham số hóa theo ngữ cảnh; không chấp nhận object/toán tử tùy ý |
| Gọi tiện ích hệ điều hành | Dùng API thư viện hoặc gọi tiến trình không qua shell, với lệnh và đối số trong allowlist |
| Tạo link nhạy cảm, redirect, canonical URL | Dùng cấu hình origin có thẩm quyền hoặc domain đã xác minh; kiểm tra đường dẫn và đích |
| Xác định client IP qua proxy | Chỉ tin những hop/proxy đã cấu hình; gateway kiểm soát forwarded headers; chặn truy cập tắt |
| Ghi vào log, metrics hoặc dashboard | Giới hạn độ dài, log cấu trúc, che bí mật, escape đúng ngữ cảnh hiển thị |
| Truyền sang AI/LLM | Đánh dấu là dữ liệu đầu vào có nguồn gốc không tin cậy; tách khỏi chỉ dẫn đặc quyền, áp dụng kiểm soát quyền công cụ |

Đặc biệt, **validation**, **parameterization**, **output encoding** và **authorization** giải quyết các vấn đề khác nhau:

- Validation bảo đảm trường có hình dạng hợp đồng chấp nhận được.
- Parameterization giữ giá trị không bị hiểu thành một phần cú pháp truy vấn.
- Output encoding bảo vệ khi dữ liệu đi vào HTML, JavaScript, URL hoặc ngữ cảnh hiển thị khác.
- Authorization bảo đảm người gọi được phép truy cập đối tượng hoặc thực hiện thao tác, bất kể dữ liệu có “sạch” hay không.

## 10. Kiểm thử bảo mật cho HTTP header

Thử nghiệm trên môi trường được phép, có thể gửi request ngoài browser/mobile để kiểm tra giả định của API. Không chỉ quan sát mã HTTP; với các ca nghiệp vụ, phải kiểm tra cả dữ liệu trả về, thay đổi trạng thái và thông tin ghi trong log.

| Ca kiểm thử | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Header tùy biến không có quyền | Tự gửi `X-Role: admin`, `X-User-Id` hoặc `X-Tenant-Id` khác | Không nâng quyền, không xem dữ liệu tenant khác |
| Cú pháp SQL trong header lọc | Đưa dấu nháy/toán tử vào `X-Search` hoặc `X-Tenant-Id` | Không thay đổi logic SQL; chỉ được xem như dữ liệu hoặc bị từ chối bởi schema |
| Sai kiểu/định dạng | Header dài, trống, chứa ký tự không hợp lệ hoặc nhiều giá trị | Trả lỗi kiểm soát được, không rơi vào fallback nguy hiểm |
| Host không được phép | Thử authority ngoài danh sách host được phục vụ | Gateway từ chối; email xác minh/reset vẫn dùng domain chuẩn |
| Forwarded header giả | Gửi `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Host` từ client trực tiếp | Không thay đổi IP/host có thẩm quyền hay bypass rate limit |
| XSS qua log/dashboard | Gửi markup như `<b>test</b>` trong `User-Agent` | Dashboard hiển thị nguyên văn như text; không render HTML |
| Redirect và header phản hồi | Gửi giá trị bất thường vào trường chọn redirect/tên tệp | Không chuyển hướng ngoài allowlist, không tạo header thô sai định dạng |
| Trùng header | Gửi cùng một header nghiệp vụ nhiều lần với giá trị khác | Hệ thống có chính sách nhất quán; từ chối khi hợp đồng chỉ cho một giá trị |
| Thông tin xác thực | Gửi token thiếu, hết hạn, sai chữ ký hoặc sai audience | Từ chối trước khi lấy claims làm danh tính/quyền |
| Proxy/backend không đồng bộ | Kiểm tra những biến thể request mơ hồ theo quy trình bảo mật nội bộ | Các tầng từ chối thống nhất; không xảy ra desynchronization |

Một request thử nghiệm đơn giản để xác minh header tự khai không được dùng làm quyền:

```bash
# Chỉ chạy với API kiểm thử mà bạn được phép kiểm tra.
curl -i "https://api.example.test/reports" \
  -H "Authorization: Bearer <test-token>" \
  -H "X-Role: admin" \
  -H "X-Tenant-Id: another-tenant"
```

Nếu token chỉ có quyền xem tenant A, việc thêm `X-Role` hay `X-Tenant-Id` không được làm thay đổi phạm vi truy cập. Khi kiểm thử link đặt lại mật khẩu, cần xác minh cả URL trong email thử nghiệm, không chỉ HTTP response của endpoint gửi email. Với dữ liệu `User-Agent`, cần kiểm tra giao diện đọc log vì lỗi có thể chỉ bộc lộ sau khi dữ liệu được lưu và hiển thị.

## 11. Bài tập thực hành

Một dịch vụ tạo báo cáo hoạt động phía sau CDN và reverse proxy. Client gửi:

```http
GET /reports/download HTTP/1.1
Host: reports.example.com
X-Forwarded-Host: files.example.net
X-Forwarded-For: 127.0.0.1
X-Role: admin
X-Report-Type: monthly
User-Agent: ExampleClient/1.0
```

Hệ thống hiện có bốn hành vi: (a) cho phép chức năng quản trị nếu `X-Role=admin`; (b) dùng `X-Forwarded-For` để bỏ qua rate limit khi địa chỉ là loopback; (c) ghép `X-Report-Type` vào shell command; (d) dùng `X-Forwarded-Host` để tạo link tải báo cáo. Hãy chỉ ra vấn đề và biện pháp phòng vệ.

**Gợi ý đáp án:**

1. `X-Role` do client gửi không phải nguồn phân quyền; backend phải lấy role từ phiên/token đã xác minh và kiểm tra quyền thực hiện hành động.
2. `X-Forwarded-For` phải được xử lý thông qua chuỗi proxy đã tin và được làm sạch ở biên; không được lấy giá trị client tự khai để miễn rate limit.
3. `X-Report-Type` phải nằm trong allowlist, ví dụ `daily` hoặc `monthly`; gọi chương trình bằng API tham số hóa đối số, không nối vào shell.
4. Link tải phải sử dụng origin được cấu hình hoặc domain tenant đã đăng ký và xác minh; không lấy `X-Forwarded-Host` bất kỳ làm domain.
5. `User-Agent` khi vào dashboard cần giới hạn kích thước, log an toàn và output encoding/text rendering để tránh XSS.

## Ghi nhớ

**HTTP header là một nguồn dữ liệu đầu vào, không phải giấy chứng nhận độ tin cậy.** Tính xác thực của kết nối, danh tính của người gửi và quyền sử dụng một giá trị phải được xác minh riêng tại mỗi ranh giới. Khi dữ liệu từ header được đưa vào SQL, NoSQL, shell, LDAP/XPath, template, HTML, response header hoặc prompt AI, phải áp dụng biện pháp phòng chống injection theo ngữ cảnh sử dụng. Hệ thống an toàn cần kiểm soát cả nguồn dữ liệu, cách parse, quyền nghiệp vụ và nơi giá trị cuối cùng được diễn giải.
