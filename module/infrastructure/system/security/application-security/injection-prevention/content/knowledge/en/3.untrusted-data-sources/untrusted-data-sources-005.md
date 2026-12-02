# Cookie là nguồn dữ liệu không tin cậy trong phòng chống injection

## 1. Cookie là gì và vì sao phải xem là đầu vào không tin cậy?

**Cookie** là cặp tên–giá trị do trình duyệt lưu và thường gửi kèm các HTTP request phù hợp với phạm vi của cookie. Server thường phát cookie bằng header `Set-Cookie`; ở những request sau, trình duyệt gửi lại tên và giá trị thông qua header `Cookie`.

Ví dụ minh họa:

```http
HTTP/1.1 200 OK
Set-Cookie: productSort=newest; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

```http
GET /api/products HTTP/1.1
Host: shop.example
Cookie: productSort=newest; __Host-session=opaque-session-id
```

Trong header `Cookie` của request **không có** các thuộc tính như `Secure`, `HttpOnly`, `SameSite`, `Path` hoặc `Domain`; chúng nằm ở `Set-Cookie`, nơi trình duyệt dùng để quyết định cách lưu và gửi cookie. Server chỉ nhận các tên và giá trị (cùng ngữ cảnh request), nên không thể dựa vào việc một giá trị xuất hiện trong header `Cookie` để kết luận nó do server tạo ra hoặc chưa bị thay đổi.

Người dùng có thể sửa cookie bằng công cụ lập trình, tiện ích trình duyệt, proxy hoặc bằng cách gửi một HTTP request tùy ý. Cookie không được đặt `HttpOnly` còn có thể bị mã JavaScript có quyền trên trang truy cập qua `document.cookie`. Ngoài ra còn tồn tại tình huống cookie từ miền con cùng cấp, cookie cũ hoặc cookie trùng tên gây ra cách hiểu khác nhau giữa các thành phần.

Vì vậy, trong phạm vi phòng chống injection, **mọi giá trị lấy từ cookie phải được xem là dữ liệu do phía client kiểm soát cho đến khi được kiểm tra và xử lý phù hợp**. Những chuỗi đến từ cookie có thể gây SQL/NoSQL injection, OS command injection, LDAP/XPath injection, template injection, XSS hoặc prompt injection nếu ứng dụng diễn giải chúng như cú pháp ở hệ thống đích.

### Mục tiêu học tập

- Xác định đường đi của một giá trị cookie qua ranh giới tin cậy từ HTTP client đến backend.
- Phân biệt tác dụng của thuộc tính bảo vệ cookie với kiểm tra tính toàn vẹn, xác thực phiên, phân quyền và chống injection.
- Xử lý an toàn các cookie mang tùy chọn giao diện hoặc tham số nghiệp vụ trước khi dùng trong truy vấn, lệnh và đầu ra HTML.
- Thiết kế kiểm thử các tình huống cookie bị sửa, trùng tên, sai kiểu, hết hạn hoặc chứa chuỗi giống payload injection.

## 2. Ranh giới tin cậy: từ `Cookie` header đến điểm thực thi

```mermaid
flowchart LR
    A["Trình duyệt / HTTP client"] -->|"Cookie: name=value"| B["HTTP server / cookie parser"]
    B --> C["Kiểm tra cấu trúc, kiểu, giới hạn"]
    C --> D["Xác thực phiên và phân quyền"]
    D --> E["Logic nghiệp vụ"]
    E --> F["DB / shell / HTML / template / LLM"]
    B -.->|"Tránh đưa dữ liệu thẳng vào cú pháp"| F
```

Điểm cần phân biệt là **cookie chỉ là phương tiện vận chuyển giá trị**. Một cookie `productSort=newest` chưa trở thành lựa chọn sắp xếp được phép cho đến khi server kiểm tra nó có thuộc tập giá trị cho phép. Một cookie `session=...` chưa đại diện cho một người dùng đã xác thực cho đến khi cơ chế phiên kiểm tra token/ID, hiệu lực, tính toàn vẹn và liên kết nó với trạng thái phiên hợp lệ.

Cookie có thể bị tác động theo nhiều cách:

| Nguồn/tình huống | Ví dụ | Rủi ro |
| --- | --- | --- |
| Client tự thay đổi | Đổi `productSort=newest` thành chuỗi SQL | Ghép chuỗi không an toàn vào `ORDER BY`. |
| Giá trị đã qua mã hóa URL | `productSort=price%20DESC` | Parser giải mã; backend dùng giá trị đã giải mã như cú pháp. |
| Cookie chứa JSON | `filters={...}` hoặc chuỗi JSON đã được encode | Giải mã thành object và chuyển trực tiếp vào NoSQL query. |
| Cookie trùng tên | `role=user; role=admin` | Gateway và ứng dụng lấy giá trị khác nhau; kiểm soát quyền sai. |
| Cookie do tên miền con đặt | Cookie có `Domain` cho phép gửi về miền cha | Cookie tossing/shadowing khi trùng tên, đường dẫn hoặc phạm vi. |
| Cookie cũ hoặc bị giả mạo | `session` không còn hiệu lực | Tin danh tính, vai trò hoặc trạng thái phiên không hợp lệ. |
| Cookie được phản chiếu | `displayName=<...>` | Reflected/stored XSS nếu chèn thẳng vào HTML. |

Không phải ví dụ nào trong bảng cũng là injection; chúng cho thấy **nguồn gốc và tính toàn vẹn của dữ liệu** là một vấn đề, còn **cách sử dụng dữ liệu ở sink** là vấn đề tiếp theo. Validation tại ranh giới giúp loại giá trị sai hợp đồng; cơ chế an toàn ở sink ngăn giá trị còn lại biến thành lệnh hay cú pháp thực thi.

## 3. Cookie gây injection trong những ngữ cảnh nào?

| Sink | Anti-pattern thường gặp | Phòng vệ phù hợp |
| --- | --- | --- |
| SQL | Nối `req.cookies.sort` vào `ORDER BY`, nối cookie `tenantId` vào `WHERE`. | Bind giá trị bằng parameterized query; dùng mapping/allowlist cho định danh, cột và chiều sắp xếp. |
| NoSQL | Parse cookie JSON rồi truyền nguyên vào `find()` hoặc `$where`. | Schema nghiêm ngặt, chỉ lấy các field cụ thể, tự dựng filter từ dữ liệu đã kiểm tra. |
| OS command | Dùng cookie `format`/`filename` để ghép shell command. | Tránh shell, sử dụng API chuyên dụng và mảng đối số; allowlist định dạng, tên file. |
| LDAP/XPath | Ghép cookie `group` hoặc `filter` vào biểu thức tìm kiếm. | API an toàn/parameterization nếu hỗ trợ; escape theo cú pháp đích và hạn chế cấu trúc truy vấn. |
| HTML/DOM | Hiển thị cookie `nickname` bằng `innerHTML` hoặc template không escape. | Output encoding đúng ngữ cảnh; `textContent` hoặc template auto-escape khi hiển thị văn bản. |
| Template engine | Dùng nội dung cookie như chính mã nguồn của template. | Chỉ render template do server quản lý, truyền cookie dưới dạng dữ liệu đã kiểm tra. |
| LLM/prompt | Ghép cookie `persona` vào phần chỉ dẫn có quyền hoặc cho phép nó điều khiển công cụ. | Coi là dữ liệu mức tin cậy thấp; tách vai trò/chỉ dẫn, hạn chế quyền công cụ, xác minh hành động. |

### Ví dụ sai: cookie điều khiển SQL

```ts
// KHÔNG AN TOÀN — chỉ để nhận diện lỗ hổng.
const sort = req.cookies.productSort ?? "created_at DESC";
const sql = `SELECT id, name, price FROM products ORDER BY ${sort}`;
const result = await pool.query(sql);
```

Giả sử người gọi gửi `productSort=price%20DESC` và middleware giải mã thành `price DESC`: phần giá trị cookie được đưa thẳng vào cấu trúc `ORDER BY`. Kẻ tấn công có thể thay đổi biểu thức SQL tùy theo khả năng của driver và câu truy vấn. Lỗi nằm ở phép **nội suy cú pháp**; kiểm tra xem chuỗi có chứa dấu nháy hoặc từ khóa `SELECT` không là cách phòng vệ mong manh.

### Ví dụ sai: phản chiếu cookie sang HTML

```ts
// KHÔNG AN TOÀN — giá trị lấy từ client đi vào HTML trực tiếp.
res.type("html").send(`<p>Xin chào ${req.cookies.nickname}</p>`);
```

Một `nickname` chứa thẻ HTML có thể được trình duyệt diễn giải thành markup hoặc mã thực thi. Trường hợp này cần **HTML encoding đúng ngữ cảnh** hoặc sử dụng tính năng escaping của template engine. Nếu chỉ chèn văn bản trong DOM, sử dụng `element.textContent = nickname`, không dùng `innerHTML`.

## 4. Phân biệt thuộc tính cookie với cơ chế chống injection

| Biện pháp | Tác dụng chính | Giới hạn cần hiểu |
| --- | --- | --- |
| `Secure` | Trình duyệt chỉ gửi cookie qua kết nối bảo mật theo quy tắc của trình duyệt. | Không bảo đảm giá trị đúng schema hoặc an toàn khi dùng làm SQL/HTML. |
| `HttpOnly` | Ngăn JavaScript trên trang đọc cookie qua `document.cookie`. | Không ngăn client HTTP tự tạo cookie; XSS vẫn có thể tạo request được xác thực trong nhiều tình huống. |
| `SameSite=Lax/Strict` | Hạn chế việc gửi cookie trong một số request khác site; hỗ trợ giảm CSRF. | Không chống injection hoặc thay thế kiểm soát CSRF khi cần. |
| `Path` và `Domain` | Điều khiển phạm vi browser gửi cookie. | Không phải phân quyền backend; phải xét nguy cơ cookie trùng tên và miền con. |
| `__Secure-`, `__Host-` | Prefix có điều kiện được browser hỗ trợ để ràng buộc cách đặt cookie. | Tăng độ tin cậy nguồn gốc trong browser nhưng không chống giả mạo HTTP client hoặc injection. |
| Cookie ký (MAC/chữ ký) | Phát hiện giá trị thay đổi khi xác minh bằng khóa bí mật an toàn phía server. | Phải xác minh trước khi sử dụng; dữ liệu hợp lệ về chữ ký vẫn có thể chứa giá trị nguy hiểm tại sink. |
| Cookie mã hóa | Giấu nội dung với client khi giải mã và xác minh đúng cách. | Tính bí mật không thay thế kiểm tra dữ liệu, quyền hạn hoặc xử lý ở sink. |
| Server-side session | Lưu quyền và trạng thái phiên ở server, client chỉ giữ ID khó đoán. | Phải xác thực ID, hết hạn/thu hồi phiên và kiểm tra quyền với tài nguyên. |

Với cookie phiên nhạy cảm, cấu hình phổ biến là `Secure; HttpOnly; SameSite=Lax` hoặc `Strict` tùy luồng đăng nhập; cân nhắc cookie có prefix `__Host-` (cần `Secure`, `Path=/`, không khai báo `Domain`). `SameSite=None` dùng trong những luồng khác site phù hợp thường phải kèm `Secure`. Những thiết lập này bảo vệ vòng đời và quá trình truyền cookie, còn khả năng chống injection vẫn phải nằm ở **validation và sử dụng an toàn tại sink**.

Riêng session ID: nên dùng giá trị khó đoán do server sinh, xoay vòng ID khi đăng nhập hoặc tăng quyền, kiểm tra hết hạn và trạng thái phiên ở server. Không suy quyền từ các cookie như `role=admin` hoặc `userId=123` chưa được bảo vệ và kiểm chứng. Ngay cả sau khi xác thực phiên, vẫn phải kiểm tra quyền trên từng tài nguyên cụ thể.

## 5. Quy trình xử lý an toàn khi API nhận cookie

1. **Parse và giới hạn:** Dùng bộ phân tích cookie đã được duy trì, thiết lập giới hạn kích thước header/request; xử lý lỗi giá trị sai định dạng. Xác định quy tắc đối với cookie trùng tên, kể cả khi proxy, gateway và ứng dụng có cách parse khác nhau; với cookie bảo mật, nên từ chối trường hợp nhập nhằng thay vì dựa vào thứ tự.
2. **Giải mã có kiểm soát:** Biết middleware có tự giải mã percent-encoding hoặc JSON cookie không. Kiểm tra trên giá trị cuối cùng sau khi giải mã cần thiết; không giải mã lặp tùy tiện hoặc coi encoding là cách khử độc.
3. **Kiểm tra hợp đồng:** Với cookie tùy chọn, xác minh kiểu chuỗi, giới hạn chiều dài và enum hoặc cấu trúc được phép. Không deserialize một object rồi dùng nguyên object làm điều kiện database.
4. **Xác minh phiên:** Với cookie xác thực, dùng middleware/phương thức kiểm chứng phù hợp, kiểm tra chữ ký hoặc session store, thời hạn và trạng thái thu hồi. Từ kết quả đã xác thực, lấy identity và quyền theo nguồn có thẩm quyền ở server.
5. **Bảo vệ sink:** Bind tham số SQL, mapping cho cấu trúc truy vấn, tránh shell, dùng output encoding cho HTML và áp dụng phòng vệ theo ngữ cảnh với LDAP/XPath/template/LLM.
6. **Giảm thiểu tác động:** Dùng quyền tối thiểu cho DB và tài khoản dịch vụ, kiểm tra phân quyền cấp tài nguyên, timeout, rate limit; log lỗi và chỉ báo bất thường mà không ghi nguyên session token hoặc bí mật.

Đối với cookie chỉ phục vụ giao diện, ứng dụng có thể **bỏ qua cookie sai và quay về mặc định**. Với API có hợp đồng nghiêm ngặt, có thể trả lỗi `400`. Cần định nghĩa một hành vi nhất quán; riêng cookie phiên sai, hết hạn hoặc bị sửa phải được xử lý là phiên không hợp lệ, không được âm thầm nâng quyền.

## 6. Ví dụ TypeScript: dùng cookie sắp xếp mà không gây SQL injection

Đoạn minh họa sau nhận một cookie tùy chọn do HTTP parser cung cấp, kiểm tra bằng Zod và chỉ chọn mảnh `ORDER BY` do server định nghĩa. Ví dụ dùng PostgreSQL thông qua `pg`:

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();
const sortCookieSchema = z.enum(["newest", "price_asc", "price_desc"])
  .default("newest");

const orderBySql = {
  newest: "created_at DESC",
  price_asc: "price ASC",
  price_desc: "price DESC",
} as const;

export async function listProducts(
  rawSortCookie: unknown,
  accountIdFromVerifiedSession: string,
) {
  const parsed = sortCookieSchema.safeParse(rawSortCookie);
  if (!parsed.success) {
    return { status: 400 as const, error: "Invalid productSort cookie" };
  }

  const sql = `SELECT id, name, price, created_at
               FROM products
               WHERE account_id = $1
               ORDER BY ${orderBySql[parsed.data]}
               LIMIT $2`;
  const result = await pool.query(sql, [accountIdFromVerifiedSession, 20]);

  return { status: 200 as const, products: result.rows };
}
```

Trong HTTP handler, `rawSortCookie` có thể được lấy từ `req.cookies?.productSort` sau khi đã chạy cookie parser; **không** lấy `accountIdFromVerifiedSession` từ cookie `accountId` do client cung cấp. Tham số account phải đến từ middleware xác thực phiên và cơ chế kiểm tra quyền đã tin cậy ở phía server.

Tại sao cách này an toàn hơn?

- `unknown` buộc phải kiểm tra runtime. `undefined` nhận giá trị mặc định `newest`; object, số hoặc chuỗi ngoài enum đều bị từ chối.
- Ba đoạn `ORDER BY` là chuỗi cố định do lập trình viên định nghĩa. Không chèn trực tiếp raw cookie vào SQL và không cố bind tên cột như một giá trị SQL.
- `accountIdFromVerifiedSession` được bind bằng `$1`, còn `LIMIT` được bind bằng `$2`.
- Lọc theo tài khoản đã xác thực giảm nguy cơ dữ liệu vượt phạm vi quyền; tùy mô hình dữ liệu, ứng dụng vẫn cần kiểm tra quyền chi tiết hơn.

Nếu API muốn nhận giá trị cookie chứa ký tự đặc biệt như dấu nháy, việc **parameterization** có thể bảo đảm chúng được xem là giá trị dữ liệu thay vì cú pháp SQL. Trái lại, với những trường mang ý nghĩa tên cột hay hướng sắp xếp, **allowlist/mapping** mới là lựa chọn đúng. Validation và parameterization bổ trợ nhau, không thể thay thế hoàn toàn cho nhau.

## 7. Ma trận kiểm thử cookie như một nguồn dữ liệu không tin cậy

| Trường hợp | Input/điều kiện | Hành vi mong đợi |
| --- | --- | --- |
| Cookie sắp xếp hợp lệ | `productSort=price_asc` | Chỉ dùng `ORDER BY price ASC` do server định nghĩa. |
| Không có cookie | Không có `productSort` | Dùng mặc định `newest`. |
| Cú pháp SQL được encode | `productSort=price%20DESC%3B...` | Bị từ chối sau khi parser giải mã; không thay đổi cấu trúc SQL. |
| Cookie sai kiểu khi parser hỗ trợ JSON | Giá trị giải mã thành array hoặc object | Schema từ chối; không chuyển object tùy ý vào SQL/NoSQL filter. |
| Cookie quá dài hoặc malformed | Header vượt giới hạn; percent-encoding lỗi | Xử lý lỗi theo chính sách ở parser/gateway, không gây crash hoặc lộ stack trace. |
| Cookie trùng tên | Hai giá trị `productSort` hoặc `session` trong cùng request | Có chính sách thống nhất; từ chối nhập nhằng ở cookie nhạy cảm. |
| Cookie phiên bị sửa/hết hạn | `session` không được xác minh | Không cấp danh tính/quyền từ cookie đó. |
| Cookie mang HTML | `nickname` chứa markup | Khi phản chiếu ra trang được escape và hiển thị như văn bản. |
| Cookie tự khai quyền | `role=admin` hoặc `accountId=other` | Không thay đổi quyền/tài khoản được xác định bởi phiên đã xác thực. |
| Cookie được tái sử dụng ở sink mới | Lưu `nickname` rồi đưa vào HTML/template | Vẫn encoding hoặc xử lý an toàn theo sink mới; tránh stored XSS/injection. |

Kiểm thử cần xác nhận **hành vi thực sự ở hệ thống đích**: truy vấn vẫn dùng bind parameters, không lộ dữ liệu tài khoản khác, HTML không thực thi markup từ cookie và các lỗi phiên bị từ chối. Kiểm tra cả request tạo từ trình duyệt lẫn HTTP client tùy chỉnh vì client tùy chỉnh có thể gửi những header mà giao diện thông thường không tạo ra.

## 8. Những ngộ nhận dễ gặp

- **“Cookie do server đặt nên luôn đáng tin.”** Client có thể sửa hoặc tự gửi request; kể cả cookie được ký hợp lệ, dữ liệu bên trong vẫn phải phù hợp với ngữ cảnh sử dụng.
- **“Đặt `HttpOnly` là hết nguy cơ injection.”** Thuộc tính này hạn chế truy cập của JavaScript vào cookie trong trình duyệt; nó không mã hóa, xác minh kiểu hay tham số hóa truy vấn.
- **“Đã có `SameSite` thì không cần bảo vệ API.”** `SameSite` chủ yếu liên quan việc gửi cookie trong request khác site và không bảo đảm quyền truy cập hay an toàn của SQL, HTML.
- **“Cookie được URL-encode nên đã sạch.”** Encoding khi truyền dữ liệu không thay cho validation; parser thường giải mã trước khi ứng dụng xử lý.
- **“Chặn dấu nháy là đủ.”** Injection có nhiều sink và cú pháp; blacklist có thể bỏ sót biến thể và làm hỏng dữ liệu hợp lệ.
- **“Đã xác thực phiên thì có thể tin mọi cookie còn lại.”** Chỉ phiên đã được kiểm tra mới chứng minh danh tính theo cơ chế của hệ thống; cookie khác vẫn là input riêng cần được kiểm tra.

## 9. Câu hỏi tự kiểm tra khi thiết kế endpoint dùng cookie

1. Cookie nào là session token, cookie nào chỉ là dữ liệu cấu hình hay tùy chọn do người dùng kiểm soát?
2. Hệ thống xử lý thế nào nếu cookie bị sửa, bị trùng tên, sai kiểu, rỗng, quá dài hoặc đến từ middleware có cách giải mã khác nhau?
3. Giá trị cookie có đi tới SQL, NoSQL, shell, LDAP/XPath, template, HTML hoặc LLM không? Ở từng sink, phương án ngăn diễn giải thành cú pháp là gì?
4. Những trường xác định identity, role, account/tenant và quyền truy cập có được lấy từ trạng thái đã được server xác minh không?
5. Các giá trị cookie hiển thị trên trang có được encode theo đúng ngữ cảnh đầu ra không? Cookie lưu lại rồi hiển thị ở bước sau có được xử lý tương tự không?
6. Kiểm thử đã bao gồm trường hợp người gọi chủ động tạo HTTP header `Cookie` thay vì sử dụng UI chưa?

**Nguyên tắc cốt lõi:** cookie là một kênh đưa dữ liệu từ client vào server. Thuộc tính bảo vệ cookie hỗ trợ an toàn truyền tải và phiên; **schema validation, xác thực/phân quyền và cách xử lý đúng tại từng sink** mới quyết định dữ liệu từ cookie có gây injection hay không.
