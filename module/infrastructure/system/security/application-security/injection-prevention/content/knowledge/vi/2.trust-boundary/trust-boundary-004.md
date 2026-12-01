# Input từ API client: nhận diện và bảo vệ trust boundary

## 1. Vì sao API client là phía không đáng tin cậy?

Trong bảo mật ứng dụng, **trust boundary (ranh giới tin cậy)** là nơi dữ liệu đi từ một vùng có mức độ kiểm soát thấp sang vùng có quyền thực hiện thao tác nhạy cảm hơn. Với API, ranh giới xuất hiện ngay khi máy chủ nhận request từ web app, ứng dụng di động, CLI, hệ thống đối tác hoặc bất kỳ HTTP client nào.

Trình duyệt có thể khóa một ô nhập liệu, ứng dụng di động có thể chỉ hiện một số lựa chọn trong menu, nhưng người gọi vẫn có thể tự tạo request bằng công cụ HTTP, chỉnh sửa JavaScript, gửi lại request cũ hoặc giả mạo một phiên bản client. Vì vậy, **backend phải tự kiểm tra mọi giá trị lấy từ request trước khi dùng giá trị đó để xây dựng truy vấn, lệnh, đường dẫn, biểu thức hoặc nội dung đầu ra**.

Đây là một phần của phòng chống *injection*: lỗ hổng xảy ra khi dữ liệu không tin cậy bị diễn giải như cú pháp của SQL/NoSQL, hệ điều hành, LDAP, XPath, template, HTML/JavaScript hoặc chỉ dẫn dành cho mô hình ngôn ngữ.

Sau bài học, người đọc có thể:

- Chỉ ra những vị trí dữ liệu API client vượt qua ranh giới tin cậy.
- Phân biệt xác thực danh tính (authentication), phân quyền (authorization), kiểm tra dữ liệu (validation) và xử lý an toàn tại nơi sử dụng (safe sink).
- Thiết kế đầu vào API có schema rõ ràng và dùng cách chống injection phù hợp với từng ngữ cảnh.
- Viết bộ kiểm thử xác nhận dữ liệu độc hại bị từ chối hoặc được coi là dữ liệu thuần túy.

## 2. Dữ liệu đi qua ranh giới như thế nào?

```mermaid
flowchart LR
    A["API client<br/>web, mobile, script, đối tác"] -->|"HTTP request: mọi trường đều cần xem xét"| B["Gateway / HTTP parser"]
    B --> C["API handler: schema, authn, authz"]
    C --> D["Business service: quy tắc nghiệp vụ"]
    D --> E["SQL / NoSQL / OS / template / LLM"]
    C -.->|"Không truyền nguyên request"| E
```

**Gateway, HTTPS và đăng nhập không tự biến mọi giá trị trong request thành đáng tin cậy.** HTTPS bảo vệ đường truyền; xác thực token giúp xác định danh tính sau khi kiểm tra chữ ký, thời hạn, issuer và audience theo cấu hình; nhưng người dùng đã đăng nhập vẫn có thể gửi dữ liệu sai hoặc cố tình khai thác hệ thống. Phân quyền còn phải xác định người đó được phép thao tác với tài nguyên nào.

Các vị trí nhập liệu cần tính đến:

| Nguồn trong request | Ví dụ | Rủi ro nếu sử dụng trực tiếp |
| --- | --- | --- |
| Path parameter | `GET /orders/:orderId` | Gắn vào SQL, lệnh hoặc đường dẫn file; truy cập đơn hàng không thuộc quyền sở hữu. |
| Query string | `?sort=price&limit=20` | `sort` bị ghép thành cú pháp `ORDER BY`; số lượng bản ghi gây quá tải. |
| JSON/form body | `{"email":"a@example.com"}` | Chuỗi hoặc object chứa toán tử NoSQL, trường quyền hạn bị thêm ngoài dự kiến. |
| Header và cookie | `X-User-Id`, `X-Forwarded-For`, cookie phiên | Giả mạo danh tính hay ngữ cảnh mạng khi tin header từ client trực tiếp. |
| Tên file, metadata, multipart | `report.csv`, `Content-Type` | Path traversal, lệnh xử lý file, lưu nội dung rồi hiển thị gây XSS. |
| WebSocket/GraphQL payload | Biến truy vấn, event message | Đưa input không kiểm tra vào resolver, database hoặc hệ thống thực thi. |

Một giá trị có thể đi qua nhiều lớp, ví dụ `req.body.keyword` → controller → service → SQL. **Điểm nguy hiểm thực sự là nơi dữ liệu có khả năng trở thành cú pháp thực thi**, kể cả khi dữ liệu đã đi qua nhiều phương thức nội bộ. TypeScript type, DTO hoặc kiểu dữ liệu được khai báo ở frontend không đủ chứng minh request nhận ở runtime có đúng kiểu đó.

## 3. Input từ client có thể dẫn đến những loại injection nào?

| Đích sử dụng (*sink*) | Cách lỗi thường phát sinh | Hướng phòng vệ chính |
| --- | --- | --- |
| SQL | Nối chuỗi request thành `WHERE`, `ORDER BY` hoặc tên bảng/cột. | Prepared statement với tham số cho **giá trị**; danh sách cho phép đối với định danh, thứ tự sắp xếp. |
| NoSQL | Chuyển nguyên JSON body thành điều kiện `find`/filter, cho phép object như `{"$ne":null}` thay cho chuỗi. | Kiểm tra kiểu scalar và schema; tự xây filter với các field cố định, không nhận operator tùy ý. |
| OS command | Ghép input vào lệnh shell hoặc đối số cho chương trình. | Tránh shell; dùng API chuyên dụng/`execFile` với mảng đối số; giới hạn thao tác và tham số. |
| LDAP/XPath | Ghép giá trị vào biểu thức tìm kiếm/filter. | Dùng API tham số hóa nếu có, hoặc escape **đúng cú pháp đích** và giới hạn cấu trúc query. |
| HTML/DOM/template | Phản chiếu hoặc lưu input rồi chèn vào HTML, thuộc tính, URL hay template có thực thi. | Output encoding theo ngữ cảnh, auto-escape, `textContent` thay `innerHTML` khi chỉ cần văn bản. |
| LLM/prompt | Đưa văn bản do client kiểm soát vào prompt, rồi coi chỉ dẫn trong đó như lệnh có thẩm quyền. | Tách dữ liệu khỏi chỉ dẫn đáng tin, kiểm soát công cụ/quyền, xác thực mọi hành động và đầu ra nhạy cảm. |

Một số vấn đề khác cũng bắt nguồn từ việc tin client nhưng **không đồng nghĩa với injection**: mass assignment (cho phép client tự đặt `role`, `isAdmin`), IDOR/BOLA (cho phép truy cập ID tài nguyên của người khác), SSRF (để client quyết định URL máy chủ sẽ gọi). Chúng cần biện pháp riêng bên cạnh chống injection.

### Tình huống: client gửi thêm trường mà giao diện không có

Giả sử API tìm kiếm sản phẩm được thiết kế để nhận:

```json
{
  "keyword": "bàn làm việc",
  "sort": "newest",
  "limit": 20
}
```

Một caller tùy biến có thể gửi:

```json
{
  "keyword": "' OR '1'='1",
  "sort": "name DESC; DROP TABLE products; --",
  "limit": "1000000",
  "tenantId": "tenant-khac"
}
```

Các tín hiệu cần phát hiện: `keyword` chứa ký tự mang ý nghĩa đặc biệt với SQL; `sort` có cú pháp SQL thay vì một mã lựa chọn; `limit` là chuỗi ngoài phạm vi; `tenantId` là trường client tự bổ sung nhằm thay đổi phạm vi dữ liệu. Không cần kết luận tất cả những chuỗi đó đều là tấn công thành công. **Hệ thống an toàn phải bảo đảm chúng không thay đổi cấu trúc truy vấn hoặc quyền truy cập**, bất kể người gọi có ý định gì.

## 4. Quy trình xử lý đầu vào tại API boundary

### Bước 1 — Giới hạn và phân tích request

Chỉ chấp nhận content type mà endpoint hỗ trợ; giới hạn kích thước body, số phần multipart, kích thước file, độ sâu JSON và tài nguyên xử lý phù hợp. Phân tích cú pháp bằng parser chuẩn, xử lý lỗi malformed JSON. Đối với query string, quy định rõ cách xử lý tham số lặp (`?role=user&role=admin`) và dạng array/object; không ngầm chọn một giá trị khác nhau ở gateway và ứng dụng.

### Bước 2 — Kiểm tra schema **ở phía server**

Đối với từng endpoint, quy định tên trường cho phép, kiểu dữ liệu thật ở runtime, độ dài, phạm vi, định dạng và giá trị enum. Ví dụ:

- `keyword`: chuỗi sau trim, dài 1–80 ký tự.
- `sort`: chỉ nhận `name` hoặc `newest`.
- `limit`: số nguyên từ 1 đến 50; không tự ép chuỗi `"50"` thành số nếu hợp đồng API không cho phép.
- Mọi trường không khai báo, chẳng hạn `role`, `tenantId`, `filter` hoặc `operator`, đều bị từ chối theo chính sách schema nghiêm ngặt.

Kiểm tra theo **ý nghĩa của từng trường**. Không có một regex hay hàm `sanitize()` chung có thể an toàn cho SQL, shell, HTML và prompt cùng lúc. Nếu cần chuẩn hóa (trim, Unicode normalization, giải mã URL), phải có thứ tự nhất quán và kiểm tra giá trị cuối cùng được sử dụng; tránh giải mã nhiều lần ngoài ý muốn hoặc để nhiều thành phần hiểu khác nhau về một chuỗi.

### Bước 3 — Xác thực và phân quyền từ nguồn có thẩm quyền

Đọc danh tính từ phiên hoặc token **đã được backend xác minh**. Tính `tenantId`, role và tập tài nguyên được phép truy cập từ ngữ cảnh bảo mật phía server; không lấy các quyền đó từ body/header do caller tự đặt. Khi API thao tác với `orderId` hay `documentId`, còn phải kiểm tra người gọi có quyền với **đúng tài nguyên** đó. Schema đúng kiểu không thay thế bước phân quyền.

### Bước 4 — Xử lý an toàn tại sink

- Giá trị trong SQL đi qua tham số ràng buộc, không qua phép nối chuỗi SQL.
- Những phần SQL không thể bind thành tham số (ví dụ tên cột, hướng sắp xếp) phải được chọn từ mapping cố định do server định nghĩa.
- Với NoSQL, tự xây object filter từ field đã xác nhận kiểu; không chuyển thẳng `req.body` vào query.
- Với lệnh hệ điều hành, tránh shell interpolation; giới hạn chương trình, đối số, quyền chạy và đường dẫn.
- Với đầu ra HTML, encode theo ngữ cảnh hiển thị; validate input không thay thế output encoding. Với nội dung gửi cho LLM, phải giữ nguyên nguyên tắc giới hạn quyền hành động của hệ thống.

### Bước 5 — Xử lý lỗi, quan sát và giảm tác động

Trả mã `400` cho input không hợp lệ, `401/403` cho lỗi xác thực/phân quyền, theo hợp đồng API; tránh trả raw SQL, stack trace, chi tiết nội bộ hoặc bí mật. Ghi log có cấu trúc về loại lỗi, endpoint, request ID và tín hiệu bất thường, đồng thời ẩn token, mật khẩu và thông tin nhạy cảm. Dùng quyền tối thiểu cho database/service account, timeout và rate limit để giảm hậu quả nếu một lớp phòng vệ bị bỏ sót.

## 5. Ví dụ TypeScript: từ nối SQL nguy hiểm đến truy vấn an toàn

Xét API tìm sản phẩm theo từ khóa, thứ tự và số lượng kết quả. Cách sau đưa input chưa kiểm tra vào cú pháp SQL:

```ts
// Không an toàn: ví dụ minh họa lỗi, không sử dụng trong production.
async function unsafeSearch(body: any) {
  const sql = `SELECT id, name FROM products
    WHERE name ILIKE '%${body.keyword}%'
    ORDER BY ${body.sort}`;
  return pool.query(sql);
}
```

Ở đây `keyword` có thể thoát khỏi chuỗi SQL; `sort` có thể thay đổi cấu trúc biểu thức `ORDER BY`. Dùng cách ghép chuỗi dù đã kiểm tra độ dài vẫn không xử lý tận gốc nguy cơ.

Một thiết kế an toàn hơn sử dụng **Zod để kiểm tra request ở runtime**, **binding của PostgreSQL cho giá trị** và **mapping cố định cho phần ORDER BY**:

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();

const searchSchema = z.object({
  keyword: z.string().trim().min(1).max(80),
  sort: z.enum(["name", "newest"]).default("newest"),
  limit: z.number().int().min(1).max(50).default(20),
}).strict();

const orderBySql = {
  name: "name ASC",
  newest: "created_at DESC",
} as const;

export async function searchProducts(
  rawBody: unknown,
  tenantIdFromVerifiedSession: string,
) {
  // Từ input bất kỳ sang một object đã được kiểm tra kiểu và giá trị.
  const { keyword, sort, limit } = searchSchema.parse(rawBody);

  const result = await pool.query(
    `SELECT id, name, created_at
     FROM products
     WHERE tenant_id = $1 AND name ILIKE $2
     ORDER BY ${orderBySql[sort]}
     LIMIT $3`,
    [tenantIdFromVerifiedSession, `%${keyword}%`, limit],
  );

  return result.rows;
}
```

Trong HTTP handler, bắt lỗi schema và trả `400` trước khi gọi `searchProducts`; đồng thời middleware xác thực phải thiết lập `tenantIdFromVerifiedSession` từ phiên/token đã xác minh. Mọi truy vấn liên quan tenant dùng điều kiện phân vùng dữ liệu và kiểm tra quyền thích hợp.

Giải thích các điểm then chốt:

1. `rawBody: unknown` nhắc rằng dữ liệu bên ngoài chưa có kiểu đáng tin cậy. `.strict()` loại các field bất ngờ như `tenantId`.
2. `keyword` chỉ được gắn vào tham số `$2`. Chuỗi như `' OR '1'='1` được driver truyền như **giá trị dữ liệu**, không biến thành toán tử SQL.
3. `sort` chỉ có hai giá trị hợp lệ; server lấy một mảnh SQL đã viết sẵn từ `orderBySql`. Không thể dùng `$n` để thay tên cột hoặc từ khóa `ASC/DESC`.
4. `limit` là số nguyên có giới hạn và được bind với `$3`, tránh việc caller thao túng số hàng trả về.
5. `tenantIdFromVerifiedSession` được lấy từ xác thực phía server, không lấy từ `rawBody`.

**Lưu ý:** Với `ILIKE`, các ký tự `%` và `_` trong từ khóa vẫn là wildcard của phép tìm kiếm. Chúng không gây SQL injection khi được bind, nhưng nếu yêu cầu nghiệp vụ là *tìm đúng chuỗi ký tự*, phải escape wildcard theo quy ước `LIKE` của database. An toàn cú pháp và đúng nghĩa nghiệp vụ là hai yêu cầu khác nhau.

Ví dụ NoSQL cũng cần kiểm tra kiểu trước khi tạo filter:

```ts
// Không nhận một filter object tùy ý từ người gọi.
const lookupSchema = z.object({ email: z.string().email() }).strict();
const { email } = lookupSchema.parse(rawBody);
const user = await usersCollection.findOne({ email });
```

Nếu truyền thẳng `{ email: { $ne: null } }` của client vào `findOne`, ý nghĩa truy vấn có thể thay đổi. Schema ở ví dụ trên bảo đảm chỉ một chuỗi email hợp lệ được đưa vào filter.

## 6. Ma trận kiểm thử cho API boundary

Với endpoint tìm sản phẩm ở trên, kiểm tra cả request hợp lệ, request bị cố ý sửa và hành vi ở tầng database:

| Ca kiểm thử | Input mẫu | Kết quả mong đợi |
| --- | --- | --- |
| Hợp lệ | `{"keyword":"bàn","sort":"name","limit":10}` | Được xử lý; truy vấn chỉ trả dữ liệu trong tenant có quyền. |
| Chuỗi giống SQL injection | `keyword` là `' OR '1'='1` | Có thể là từ khóa tìm kiếm hợp lệ nhưng **không** thay đổi cấu trúc SQL, không bỏ điều kiện tenant. |
| Chèn cú pháp SQL vào sort | `"sort":"name DESC; DROP TABLE products"` | Schema từ chối (`400` theo hợp đồng API). |
| Operator object NoSQL | `"keyword":{"$ne":null}` | Từ chối do `keyword` không phải chuỗi. |
| Kiểu số sai | `"limit":"50"` hoặc `"limit":1000000` | Từ chối vì sai kiểu hoặc ngoài phạm vi. |
| Field thừa | Thêm `"tenantId":"tenant-khac"` hoặc `"role":"admin"` | Schema nghiêm ngặt từ chối; không được dùng để quyết định quyền. |
| Truy cập tài nguyên tenant khác | Người A gọi ID hợp lệ thuộc tenant B | Từ chối hoặc không trả dữ liệu dựa trên kiểm tra quyền phía server. |
| Body quá lớn/sai JSON | Payload vượt hạn mức hoặc JSON hỏng | Chặn ở parser/gateway theo chính sách; không thực thi truy vấn. |

Khi kiểm thử tự động, không chỉ kiểm tra HTTP status. Cần khẳng định dữ liệu tenant khác không lộ, query được bind tham số, không có lệnh phụ được thực thi và dữ liệu đặc biệt được lưu/hiển thị đúng ngữ cảnh. Dùng database thử nghiệm và tài khoản quyền thấp; test các biến thể như JSON array thay scalar, object lồng nhau, tham số trùng, giá trị rỗng, Unicode và dữ liệu lấy lại từ storage.

## 7. Những sai lầm dễ gặp

- **Chỉ validate ở frontend:** người gọi có thể bỏ qua UI và gửi request trực tiếp.
- **Tin client đã đăng nhập:** xác thực nói ai đang gọi, không bảo đảm nội dung họ gửi an toàn hay họ có quyền với mọi tài nguyên.
- **Dùng blacklist từ khóa:** lọc `'`, `--`, `SELECT` không bao phủ mọi ngữ cảnh và dễ phá dữ liệu hợp lệ; parameterization và allowlist là biện pháp chính.
- **Cho rằng ORM luôn an toàn:** phần `raw query`, template SQL tự nối và NoSQL filter object lấy trực tiếp từ JSON vẫn có thể nguy hiểm.
- **Dùng một hàm escape cho mọi mục đích:** dữ liệu đưa vào SQL, shell, HTML, LDAP và prompt có quy tắc xử lý khác nhau.
- **Chấp nhận toàn bộ body để cập nhật model:** có thể dẫn đến mass assignment và khiến những field không dự định được đưa vào thao tác nhạy cảm.
- **Chỉ kiểm tra lúc nhận request:** dữ liệu lưu trong database hoặc nhận từ dịch vụ khác có thể tiếp tục gây *stored injection* khi được tái sử dụng trong ngữ cảnh mới.

## 8. Checklist khi thiết kế một API mới

Trước khi triển khai một endpoint nhận dữ liệu từ client, người phát triển cần trả lời được các câu sau:

1. Những trường nào đến từ request, và trường nào phải lấy từ danh tính/quyền đã được backend xác minh?
2. Có schema runtime xác định rõ field, kiểu, độ dài, giới hạn, enum và chính sách field thừa không?
3. Mỗi trường được sử dụng tại sink nào: SQL, NoSQL, OS, file, HTML/template, LDAP/XPath hay LLM?
4. Ở từng sink, cơ chế chống diễn giải dữ liệu thành cú pháp là gì: binding, allowlist, API an toàn hay encoding theo ngữ cảnh?
5. Có kiểm tra phân quyền trên **tài nguyên cụ thể**, giới hạn kích thước/tần suất, và lỗi không làm rò rỉ thông tin nội bộ không?
6. Kiểm thử đã bao gồm dữ liệu sai kiểu, input mang ký tự điều khiển/cú pháp đặc biệt và thao tác vượt tenant/quyền chưa?

Nguyên tắc cần giữ xuyên suốt: **client cung cấp dữ liệu và ý định thực hiện thao tác; backend quyết định dữ liệu có hợp lệ, thao tác có được phép và cách đưa giá trị vào mỗi hệ thống đích một cách an toàn.**
