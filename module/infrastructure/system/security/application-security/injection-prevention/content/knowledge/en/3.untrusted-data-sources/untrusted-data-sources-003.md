# Request body: nguồn dữ liệu không tin cậy trong ứng dụng web

> **Chương:** Nguồn dữ liệu không tin cậy  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Phạm vi bài học:** Dữ liệu nằm trong HTTP request body, cách server tiếp nhận và kiểm soát dữ liệu này, cùng các ranh giới mà ở đó dữ liệu có thể bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao request body không đáng tin cậy, kể cả khi được gửi từ giao diện chính thức và qua HTTPS.
2. Nhận diện những kiểu body thường gặp: JSON, form-urlencoded, multipart, XML, văn bản và nội dung nhị phân.
3. Xây dựng quy trình xử lý body từ giới hạn tài nguyên, parse, validate đến xác thực, phân quyền và thao tác nghiệp vụ.
4. Phân biệt **kiểm tra schema** với **phòng vệ injection theo ngữ cảnh** tại SQL/NoSQL, shell, template, HTML và prompt AI.
5. Thiết kế test gửi request trực tiếp để phát hiện lỗi do tin dữ liệu phía client.

## 1. Request body là gì và ai kiểm soát nó?

Trong HTTP, request body (phần thân yêu cầu) chứa dữ liệu mà client gửi tới server. Khi đăng ký tài khoản, tạo đơn hàng, bình luận, upload tài liệu hoặc gọi API, browser thường đặt dữ liệu cần gửi vào body của request `POST`, `PUT` hoặc `PATCH`. HTTP cũng có thể mang body ở các phương thức khác, nhưng ứng dụng nên quy định rõ endpoint nào có xử lý body.

Ví dụ body JSON:

```http
POST /api/orders HTTP/1.1
Host: example.test
Content-Type: application/json

{
  "productId": "p-1042",
  "quantity": 2,
  "couponCode": "WELCOME"
}
```

**Toàn bộ nội dung body là dữ liệu do phía gửi có thể kiểm soát.** Người dùng có thể thay đổi body qua DevTools, công cụ kiểm thử API, script tự viết hoặc HTTP client; họ không bắt buộc đi qua form và JavaScript do website cung cấp.

Ba nhầm lẫn thường gặp:

- **“Đã validate ở browser”**: thuộc tính `required`, `min`, `maxlength` hoặc hàm JavaScript chỉ cải thiện trải nghiệm; request có thể bỏ qua chúng.
- **“Đã gửi bằng HTTPS”**: HTTPS bảo vệ dữ liệu khỏi bị đọc/sửa trên đường truyền trong mô hình bảo mật phù hợp, nhưng không chứng minh dữ liệu do người gửi đưa vào là đúng hoặc được phép.
- **“Đã xác thực người dùng”**: biết ai gửi request chưa chứng minh họ có quyền chỉnh mọi field hoặc mọi bản ghi trong body.

Khác với một số giá trị cấu hình được backend kiểm soát, body là điểm nhập dữ liệu bên ngoài đi thẳng vào logic nghiệp vụ. Một chuỗi từ body có thể được ghi vào database rồi nhiều ngày sau mới được đưa vào HTML, shell hoặc lời nhắc của mô hình AI; ranh giới tin cậy vì thế cần được xem xét trên toàn bộ đường đi của dữ liệu.

## 2. Những định dạng body thường gặp

Header `Content-Type` giúp server chọn cách diễn giải body. Header này cũng do client có thể khai báo nên **không đủ để chứng minh nội dung thực tế hợp lệ**.

| Content-Type | Nội dung điển hình | Đặc điểm và rủi ro cần kiểm soát |
|---|---|---|
| `application/json` | Object/array chứa field, string, number, boolean, null | Kiểu dữ liệu sai, object lồng sâu, key trùng, field thừa, NoSQL operator, mass assignment. |
| `application/x-www-form-urlencoded` | `name=Lan&quantity=2` | Giá trị thường bắt đầu dưới dạng chuỗi; key lặp lại và cách parse dấu ngoặc có thể tạo array/object ngoài ý muốn. |
| `multipart/form-data` | Field form kèm file upload | Kích thước file, số lượng part, tên file, MIME tự khai báo, nội dung nhị phân và đường dẫn lưu trữ. |
| `text/plain` | Văn bản tự do, nội dung mẫu, log | Không được mặc định là HTML, lệnh shell, biểu thức truy vấn hay mã template. |
| `application/xml` hoặc `text/xml` | XML cho tích hợp/API cũ | Cấu hình parser, entity ngoài (XXE), mở rộng entity, độ sâu và kích thước tài liệu. |
| `application/graphql` hoặc JSON chứa `query` | GraphQL operation và variables | Giới hạn độ sâu/độ phức tạp, kiểu biến, kiểm tra quyền theo resolver; không nối variables vào raw query downstream. |
| `application/octet-stream` | Byte nhị phân | Giới hạn số byte, xác định định dạng thực tế và cách dùng nội dung. |

Một endpoint chỉ cần JSON nên từ chối `Content-Type` không được hỗ trợ, thay vì thử đoán định dạng. Với mọi loại, server phải xử lý body lỗi hoặc không có body bằng kết quả xác định; không được mặc nhiên coi giá trị đã parse là một object hợp lệ.

### Cùng một ý nghĩa, nhiều hình thức biểu diễn

Người dùng gửi `quantity=2` trong form, nhưng bộ parse thường đưa ra chuỗi `"2"`. Trong JSON, `"quantity": 2` tạo số còn `"quantity": "2"` tạo chuỗi. Nếu ứng dụng tự ép kiểu tùy tiện, `""`, `null`, `true`, chuỗi quá dài hoặc giá trị số vượt giới hạn có thể dẫn đến hành vi ngoài dự tính.

Đồng thời, cách biểu diễn trùng khóa có thể khác nhau giữa các parser hoặc tầng hệ thống:

```http
Content-Type: application/x-www-form-urlencoded

role=user&role=admin
```

Một parser có thể lấy giá trị đầu tiên, parser khác lấy giá trị cuối hoặc tạo mảng. JSON cũng có thể chứa key trùng, với hành vi xử lý phụ thuộc thư viện. Cần quy định **chính sách thống nhất cho khóa trùng và giá trị nhiều phần tử**, lý tưởng là từ chối biểu diễn mơ hồ, để gateway, framework và logic ứng dụng không hiểu khác nhau.

## 3. Đường đi của body qua các ranh giới tin cậy

```mermaid
flowchart TD
    C[Client gửi raw body] --> L[Giới hạn kích thước, thời gian và loại nội dung]
    L --> P[Parse có cấu hình an toàn]
    P --> V[Validate schema và ràng buộc nghiệp vụ]
    V --> I[Xác thực danh tính]
    I --> A[Kiểm tra quyền trên tài nguyên]
    A --> B[Xử lý nghiệp vụ bằng dữ liệu đã chọn lọc]
    B --> S{Dữ liệu đi vào đâu?}
    S -->|SQL/NoSQL| Q[Parameterized query / query cố định]
    S -->|HTML / template| H[Output encoding đúng ngữ cảnh]
    S -->|Tiến trình| O[API không qua shell, đối số kiểm soát]
    S -->|LLM| M[Giới hạn chỉ thị và quyền công cụ]
```

Các bước trên thể hiện những trách nhiệm khác nhau, không nhất thiết là thứ tự thực thi cố định cho mọi endpoint. Chẳng hạn middleware xác thực có thể chạy trước khi parse body ở một API cần bảo vệ sớm. Tuy vậy, **không dùng dữ liệu từ body làm bằng chứng danh tính hoặc quyền hạn chỉ vì body đã parse thành công**.

### 3.1. Giới hạn tài nguyên trước và trong lúc parse

Một attacker không cần tạo injection để gây hại. Body quá lớn, JSON lồng sâu, số lượng phần tử cực nhiều hoặc file upload không giới hạn có thể tiêu tốn CPU, RAM, ổ đĩa và thời gian xử lý.

Cần đặt giới hạn phù hợp với từng endpoint:

- Giới hạn byte ở gateway/web server và ở body parser; khi hỗ trợ nén, chú ý cả kích thước sau giải nén.
- Giới hạn số field, phần tử mảng, độ sâu cấu trúc và số lượng file/part.
- Áp dụng timeout, rate limit/quota phù hợp và tránh giữ toàn bộ file lớn trong bộ nhớ.
- Từ chối payload không đúng định dạng với lỗi rõ ràng; hạn chế lộ chi tiết kỹ thuật nội bộ.

Chẳng hạn, endpoint nhận một thông tin liên hệ thường không cần cho phép body hàng chục megabyte. Ngược lại, upload video cần cơ chế streaming và chính sách giới hạn riêng.

### 3.2. Parse đúng định dạng và diễn giải nhất quán

Parser chỉ chuyển byte sang cấu trúc chương trình; nó **không tạo sự tin cậy**. Một object JSON parse thành công vẫn có thể chứa giá trị có hại với nghiệp vụ hoặc downstream.

- Với JSON: kiểm tra giá trị gốc phải là object nếu endpoint yêu cầu object; đặt chính sách cho field lạ, nested object, key trùng và độ sâu.
- Với form: quy định có hỗ trợ array/nested field hay không; kiểm soát cách xử lý key lặp.
- Với XML: nếu không có yêu cầu cụ thể, vô hiệu hóa external entity/DTD và dùng parser cấu hình an toàn để giảm rủi ro XXE, mở rộng entity.
- Với multipart: xem `filename` và `Content-Type` từng part là thông tin không tin cậy; không ghép tên file trực tiếp thành đường dẫn server.
- Khi nhận webhook được ký số: xác minh chữ ký trên **raw bytes theo giao thức nhà cung cấp** trước khi coi request là từ nguồn đã khai báo; việc serialize lại object sau khi parse có thể tạo byte khác. Chữ ký chỉ chứng minh tính toàn vẹn/xuất xứ theo khóa đã xác minh, không bảo đảm field an toàn khi đưa vào SQL hoặc HTML.

### 3.3. Validate cấu trúc và ngữ nghĩa

Validation nên bao gồm hai lớp:

**Cấu trúc:** object có field gì, kiểu dữ liệu nào, độ dài/định dạng ra sao, bắt buộc hay tùy chọn; có chấp nhận field không khai báo không.

**Nghiệp vụ:** số lượng đặt hàng có trong giới hạn tồn kho không, mã giảm giá còn hiệu lực không, chuyển trạng thái có hợp lệ không, người dùng có được thực hiện hành động này không.

Ví dụ schema cho body tạo ghi chú:

```json
{
  "title": "Việc cần làm",
  "content": "Gửi báo cáo",
  "ownerId": "user-other",
  "isPinnedForEveryone": true
}
```

Nếu API chỉ cho phép người dùng tạo ghi chú với `title` và `content`, các field `ownerId` và `isPinnedForEveryone` phải bị từ chối hoặc xử lý theo chính sách đã định. Backend phải lấy chủ sở hữu từ thông tin đăng nhập **đã xác minh**, không lấy từ field do client tự khai báo.

Điều này giúp ngăn **mass assignment**: vô tình ghi những thuộc tính nội bộ qua cách làm như `Object.assign(record, req.body)` hoặc truyền nguyên body vào ORM.

### 3.4. Authorization là bước độc lập

Body chứa `orderId` đúng UUID chưa có nghĩa người gửi được sửa đơn hàng đó. Endpoint phải kiểm tra tài nguyên thuộc tài khoản hay vai trò có quyền. Việc client giấu nút sửa trên giao diện không chặn được HTTP request gửi trực tiếp.

Đặc biệt cẩn thận với các field như `userId`, `tenantId`, `accountId`, `role`, `price`, `approved`, `status`: một số endpoint có thể cần nhận chúng trong trường hợp được phân quyền rõ ràng, nhưng không được tự động tin chúng chỉ vì chúng có mặt trong schema.

## 4. Khi nào request body biến thành lỗ hổng injection?

Injection xảy ra khi dữ liệu từ body đi vào một ngữ cảnh mà nó có thể bị **diễn giải như cú pháp điều khiển**, thay vì giữ vai trò giá trị.

### 4.1. SQL injection: nối body vào chuỗi truy vấn

```js
// Không an toàn: input từ body có thể thay đổi cú pháp SQL.
const sql = "SELECT id FROM users WHERE email = '" + req.body.email + "'";
const result = await db.query(sql);
```

Ở đây, giả định `email` là chuỗi không đủ bảo vệ: chuỗi vẫn có thể chứa ký tự đặc biệt mang ý nghĩa SQL. Dùng parameterized query:

```js
const sql = "SELECT id FROM users WHERE email = $1";
const result = await db.query(sql, [validatedBody.email]);
```

Placeholder `$1` (theo PostgreSQL) giữ giá trị nằm trong vị trí **dữ liệu**. Với tên cột, tên bảng hay hướng `ORDER BY` do người dùng chọn, nhiều driver không bind được identifier; cần **allowlist** ánh xạ lựa chọn từ body sang định danh hoặc biểu thức SQL cố định do ứng dụng định nghĩa.

### 4.2. NoSQL injection: để body quyết định cấu trúc query

Mẫu nguy hiểm:

```js
// Không an toàn: client quyết định cấu trúc bộ lọc truy vấn.
const user = await users.findOne(req.body);
```

Nếu hệ quản trị và thư viện cho phép toán tử đặc biệt trong object, người gửi có thể chuyển một giá trị đáng lẽ là chuỗi thành object truy vấn. Ví dụ payload minh họa:

```json
{
  "email": { "$ne": null }
}
```

Không cần cố “xóa ký tự `$`” khỏi mọi đầu vào. Hãy xác định schema chặt chẽ, yêu cầu `email` phải là chuỗi và **dựng query phía server từ field đã validate**:

```js
const parsed = emailSchema.parse(req.body);
const user = await users.findOne({ email: parsed.email });
```

Cách phòng vệ cụ thể còn tùy database/driver và API đang dùng. Điểm mấu chốt là không truyền cấu trúc filter hoặc update tùy ý từ body vào cơ sở dữ liệu.

### 4.3. OS command injection: biến body thành shell syntax

```js
// Không an toàn nếu gọi shell với chuỗi ghép từ body.
exec("convert " + req.body.inputFile + " output.png");
```

Tên file có thể chứa ký tự shell hoặc bị hiểu thành đối số tùy chọn của chương trình. Tốt nhất là dùng thư viện xử lý ảnh thay cho lệnh shell. Khi phải gọi chương trình ngoài, dùng API chạy executable với mảng đối số và tắt shell; đồng thời kiểm tra file có thuộc vùng lưu trữ cho phép, tên file do server quản lý và cách chương trình diễn giải đối số.

**Không coi “truyền mảng argument” là biện pháp duy nhất**: một số chương trình có thể coi nội dung argument bắt đầu bằng dấu `-` là cờ điều khiển. Cần kiểm soát ngữ nghĩa đối số theo chương trình đích.

### 4.4. XSS và template injection: body được dùng lại lúc render

Body chứa tên hiển thị hoặc bình luận có thể được ghi vào database một cách an toàn nhờ parameterized SQL, nhưng về sau gây XSS nếu UI đưa nó vào `innerHTML`.

```js
// Nguy hiểm nếu comment.body là dữ liệu chưa được tin cậy.
commentElement.innerHTML = comment.body;

// An toàn khi chỉ cần hiển thị văn bản:
commentElement.textContent = comment.body;
```

Nếu ứng dụng cho phép một tập HTML giới hạn, cần sanitize bằng thư viện phù hợp và kết hợp cơ chế bảo vệ ở đúng output context. Template engine cũng phải dùng template do ứng dụng kiểm soát và truyền dữ liệu người dùng như biến; không biên dịch chuỗi từ body thành mã template.

**Validation lúc nhận body không thay thế cho output encoding lúc hiển thị.** Một mô tả có dấu `<`, `>` có thể là dữ liệu hợp lệ; khi render vào HTML, attribute, URL hoặc JavaScript context thì cần cách xử lý khác nhau.

### 4.5. LDAP, XPath và prompt injection

Với LDAP/XPath, body có thể trở thành nguy hiểm nếu ghép trực tiếp vào biểu thức lọc/truy vấn. Ưu tiên API hỗ trợ parameterization nếu có; nếu không, escape **theo đúng cú pháp đích** và giới hạn trường có thể tìm kiếm.

Với API tích hợp mô hình AI, body chứa tài liệu hoặc thông điệp người dùng là **nội dung có độ tin cậy thấp**. Nếu ứng dụng trao cho nội dung đó quyền sửa system instruction, quyết định tool call hoặc truy cập dữ liệu nhạy cảm, prompt injection có thể xảy ra. Cần phân biệt vai trò chỉ thị với dữ liệu tham chiếu, giới hạn quyền công cụ, kiểm tra hành động nhạy cảm ở backend và không tin nội dung body chỉ vì nó xuất hiện trong một prompt.

## 5. Ví dụ endpoint nhận body JSON an toàn hơn

Giả sử ứng dụng có chức năng tạo ghi chú. Client được phép gửi `title` và `content`; trường `owner_id` bắt buộc do backend xác định từ session hợp lệ. Ví dụ sử dụng Express, Zod và PostgreSQL:

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

// Với API JSON nhỏ, giới hạn kích thước để tránh body quá lớn.
app.use(express.json({ limit: "32kb", strict: true }));

const createNoteBody = z.object({
  title: z.string().trim().min(1).max(120),
  content: z.string().max(5_000),
}).strict(); // Từ chối field ngoài schema.

app.post("/api/notes", async (req, res, next) => {
  // Middleware xác thực thực tế phải xác minh session/token trước
  // và chỉ đặt res.locals.auth khi đã xác thực thành công.
  const auth = res.locals.auth as { userId: string } | undefined;
  if (!auth) return res.status(401).json({ error: "Unauthenticated" });

  if (!req.is("application/json")) {
    return res.status(415).json({ error: "Unsupported content type" });
  }

  const parsed = createNoteBody.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid request body" });
  }

  try {
    const { title, content } = parsed.data;
    const result = await db.query(
      "INSERT INTO notes (owner_id, title, content) " +
        "VALUES ($1, $2, $3) RETURNING id",
      [auth.userId, title, content]
    );
    return res.status(201).json({ id: result.rows[0].id });
  } catch (error) {
    return next(error);
  }
});
```

Trong ví dụ:

- `express.json` parse JSON với giới hạn byte; JSON sai cú pháp sẽ được chuyển qua cơ chế xử lý lỗi của Express. Cần cấu hình error handler chung phù hợp khi triển khai thực tế.
- Kiểm tra `Content-Type` giúp endpoint chỉ chấp nhận định dạng được thiết kế.
- `safeParse` kiểm tra field và kiểu; `.strict()` không cho client thêm `ownerId`, `role` hay `isPublic` ngoài ý muốn.
- `auth.userId` đến từ middleware xác thực đã được backend kiểm tra; không lấy từ body. Các API đọc/sửa/xóa ghi chú cũng cần kiểm tra quyền theo bản ghi.
- SQL sử dụng tham số; nội dung ghi chú được lưu như dữ liệu. Khi hiển thị lại ở UI, vẫn cần escape theo ngữ cảnh.

Ví dụ minh họa luồng kiểm soát body; để chạy thành ứng dụng hoàn chỉnh phải triển khai middleware xác thực, schema database, cấu hình kết nối, xử lý lỗi và quyền truy cập phù hợp. Nếu cần cập nhật tồn kho, số dư hay nghiệp vụ nhiều bước, còn phải bảo vệ tính nhất quán bằng transaction và kiểm soát cạnh tranh theo yêu cầu.

### Ví dụ trái ngược: client tự đặt giá và vai trò

Body dưới đây có thể bị gửi tới API bất kể UI không hiển thị các trường tương ứng:

```json
{
  "productId": "p-1042",
  "quantity": 2,
  "unitPrice": 1,
  "accountId": "other-account",
  "role": "admin"
}
```

Nếu đây là endpoint đặt hàng thông thường, backend nên chỉ nhận những trường thực sự cần: ID sản phẩm, số lượng và mã giảm giá nếu có. Giá phải được tra từ dữ liệu server quản lý; tài khoản từ session hợp lệ; mọi thao tác trên sản phẩm, đơn hàng và mã giảm giá cần kiểm tra quyền và quy tắc nghiệp vụ. Việc body chứa số `1` ở `unitPrice` là **rủi ro thay đổi logic nghiệp vụ**; nó chỉ trở thành injection khi một phần dữ liệu bị đưa vào cú pháp truy vấn/lệnh theo cách không an toàn. Phân biệt hai nhóm lỗi giúp chọn cách xử lý đúng.

## 6. Multipart, file upload và body nhị phân

Upload cũng là request body. Một request `multipart/form-data` có thể chứa nhiều phần, mỗi phần mang tên field, giá trị hoặc nội dung file. Server không được mặc nhiên tin các thuộc tính do client đính kèm:

- `filename` có thể chứa dấu phân cách đường dẫn hoặc tên không phù hợp; hãy tự sinh tên lưu trữ và giữ file trong vùng được cấp quyền.
- `Content-Type: image/png` chỉ là lời khai của client. Nếu ứng dụng yêu cầu ảnh thực, cần kiểm tra định dạng/tính hợp lệ bằng công cụ phù hợp; tùy mức rủi ro có thể tái mã hóa ảnh.
- Giới hạn số file, số part, kích thước mỗi file và tổng request; kiểm tra quota lưu trữ và tránh upload trực tiếp vào thư mục được thực thi.
- Trường text trong cùng một multipart request vẫn phải qua schema và kiểm tra quyền giống JSON/form.
- Khi phục vụ file hoặc metadata trở lại browser, đặt header và chính sách hiển thị phù hợp; tên file hay nội dung chưa tin cậy không được tự động trở thành HTML hoặc JavaScript.

Với tài liệu XML được gửi trong body, ngoài validation schema còn phải cấu hình parser phòng XXE và việc mở rộng entity không kiểm soát. Với nội dung văn bản dùng làm script/template, cần quyết định rõ có cho phép thực thi không; mặc định hãy lưu và xử lý như dữ liệu.

## 7. Kiểm thử request body bằng cách bỏ qua giao diện

Kiểm thử chỉ nhập dữ liệu vào form là chưa đủ. Hãy gửi request trực tiếp vào endpoint thử nghiệm bằng HTTP client được phép và quan sát cả phản hồi lẫn dữ liệu lưu trữ.

| Trường hợp | Ví dụ thử nghiệm | Kỳ vọng |
|---|---|---|
| Thiếu hoặc sai loại body | Không gửi body; gửi array vào endpoint yêu cầu object | Trả lỗi có kiểm soát, không thực thi nghiệp vụ ngoài ý muốn. |
| Sai kiểu | `quantity: "2"`, `quantity: null`, số âm, số cực lớn | Bị từ chối hoặc chuyển đổi theo quy tắc đã định nghĩa; không tự ép kiểu mơ hồ. |
| Field lạ | Thêm `role`, `ownerId`, `approved`, `unitPrice` | Field bị từ chối hoặc xử lý theo schema được thiết kế; không thay đổi thuộc tính bảo vệ. |
| Mâu thuẫn quyền | Gửi `accountId` của tài khoản khác | Server lấy danh tính đã xác thực và kiểm tra quyền trên tài nguyên; không truy cập chéo. |
| Cú pháp truy vấn trong chuỗi | Gửi dấu nháy, dấu ngoặc, từ khóa SQL như dữ liệu văn bản | Không thay đổi cấu trúc query; lưu/tìm kiếm giá trị đúng cách. |
| Object lồng sâu hoặc toán tử NoSQL | `{"email":{"$ne":null}}` ở field yêu cầu string | Validation từ chối, không truyền object tùy ý vào filter. |
| Key trùng | Form có cùng tên field hai lần; JSON có key lặp | Hành vi parser được xác định và thống nhất; từ chối payload mơ hồ nếu chính sách yêu cầu. |
| Kích thước lớn | Body vượt giới hạn, array quá nhiều phần tử, upload nhiều part | Kết thúc request có kiểm soát; không gây cạn tài nguyên. |
| Sai Content-Type | Khai báo JSON nhưng gửi body khác định dạng | Không tự suy diễn hoặc parse lẫn lộn; trả lỗi thích hợp. |
| Dữ liệu dành cho UI | Bình luận có dấu `<`, `>` hoặc mẫu HTML | UI render dạng text/HTML đã kiểm soát; không tạo DOM thực thi ngoài ý muốn. |
| File upload giả dạng | MIME khai báo ảnh nhưng nội dung không phải ảnh | Server từ chối hoặc xử lý theo chính sách định dạng thực, không tin MIME khai báo. |
| Tích hợp webhook | Body đã bị sửa nhưng chữ ký giữ nguyên | Chữ ký không hợp lệ bị từ chối trước khi áp dụng nghiệp vụ. |

Phải kiểm tra cả các hành vi phụ: bản ghi có bị tạo/sửa trước khi trả lỗi không, log có vô tình ghi token hoặc dữ liệu nhạy cảm không, tài nguyên của người dùng khác có bị ảnh hưởng không. Nếu endpoint dùng transaction, xác nhận lỗi giữa chừng không để lại trạng thái không nhất quán.

## 8. Bài tập tình huống

Một API nhận body:

```http
PATCH /api/profile HTTP/1.1
Content-Type: application/json

{
  "displayName": "Mai",
  "bio": "Yêu thích bảo mật",
  "userId": "user-999",
  "isVerified": true
}
```

Theo yêu cầu, người dùng chỉ được sửa tên hiển thị và giới thiệu của **chính mình**.

**Hãy tự trả lời:**

1. Những trường nào được phép có trong schema, và trường nào phải bị từ chối?
2. Backend lấy user ID thực tế từ đâu?
3. Nếu `bio` chứa dấu HTML, có nên từ chối mọi dấu `<` ở bước nhận body không?
4. Nếu hồ sơ lưu vào SQL, phòng vệ nào phải dùng tại câu `UPDATE`?
5. Khi hiển thị `bio` trên trang cá nhân, nên sử dụng cơ chế nào?

**Gợi ý đáp án:** chỉ nhận `displayName` và `bio` với giới hạn hợp lý; lấy user ID từ session/token đã xác minh; cho phép ký tự văn bản hợp lệ nếu sản phẩm cần nhưng xử lý an toàn tại output; dùng parameterized query; render text với cơ chế escape tương ứng hoặc sanitize khi cho phép HTML giới hạn. Các API thay đổi trường được bảo vệ như `isVerified` phải có quy trình và phân quyền riêng.

## 9. Checklist khi review endpoint nhận body

- [ ] Endpoint chỉ chấp nhận những `Content-Type` được hỗ trợ.
- [ ] Có giới hạn kích thước, cấu trúc, số phần tử/part và timeout phù hợp.
- [ ] Parser xử lý nhất quán key trùng, field lạ, array, null và lỗi cú pháp.
- [ ] Schema mô tả rõ những field client được nhập, kiểu và ràng buộc; không đưa nguyên body vào model/query.
- [ ] Identity được xác minh và quyền được kiểm tra cho từng tài nguyên, không theo dữ liệu tự khai trong body.
- [ ] Giá, quyền, trạng thái và bất biến nghiệp vụ do server quyết định khi phù hợp.
- [ ] Mọi sink SQL/NoSQL, shell, template, HTML, XPath/LDAP và prompt AI có biện pháp bảo vệ theo ngữ cảnh.
- [ ] File và XML được parse, lưu trữ và phục vụ bằng cơ chế an toàn theo loại nội dung.
- [ ] Có ca kiểm thử request trực tiếp, sai kiểu, field thừa, body lớn và dữ liệu chứa ký tự cú pháp.
- [ ] Hành vi báo lỗi, side effect và log đã được kiểm tra để không lộ thông tin hoặc thay đổi dữ liệu trái phép.

## Điểm cần nhớ

**Request body là một nguồn dữ liệu không tin cậy, kể cả sau khi parse thành công.** Hãy nhận đúng định dạng, giới hạn tài nguyên, kiểm tra schema, xác thực và phân quyền ở server, rồi bảo vệ từng điểm dữ liệu đi vào SQL/NoSQL, shell, template, HTML hoặc prompt. Sự khác biệt giữa “giá trị hợp lệ về cấu trúc” và “giá trị an toàn khi sử dụng ở một ngữ cảnh cụ thể” là nền tảng để phòng ngừa injection.
