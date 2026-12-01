# Length limit: giới hạn độ dài đầu vào để bảo vệ ứng dụng

## 1. Length limit là gì?

**Length limit** là quy tắc quy định lượng dữ liệu tối đa (và đôi khi tối thiểu) mà một trường hoặc một request được phép chứa. Đây là một lớp của **input validation**: dữ liệu đi từ client, file tải lên, API đối tác, hàng đợi hoặc nguồn ít tin cậy khác phải được kiểm tra trước khi ứng dụng sử dụng.

Trong mô-đun **Injection Prevention**, giới hạn độ dài giúp giảm bề mặt tấn công và kiểm soát tài nguyên khi dữ liệu không tin cậy có thể đi vào SQL/NoSQL, lệnh hệ điều hành, LDAP, XPath, template, HTML/JavaScript hoặc prompt dành cho mô hình ngôn ngữ. Tuy nhiên, **length limit không phải cơ chế chống injection độc lập**. Chuỗi rất ngắn vẫn có thể gây injection nếu bị ghép trực tiếp vào câu lệnh hoặc cú pháp thực thi.

Ví dụ, API tạo ghi chú cho phép:

- `title`: tối đa 80 Unicode code point và tối đa 256 byte UTF-8;
- `description`: tối đa 2.048 byte UTF-8;
- JSON request body: tối đa 32 KiB trên đường tiếp nhận.

Các con số trên chỉ là **hợp đồng minh họa**. Một hệ thống thực tế phải chọn giới hạn dựa trên nghiệp vụ, thiết kế dữ liệu, chi phí xử lý, lưu trữ, mức độ rủi ro và trải nghiệm người dùng.

### Kết quả mong đợi sau bài học

Người học có thể phân biệt các đơn vị đo độ dài; thiết kế giới hạn ở nhiều lớp; xác định lỗi do nhập liệu quá dài; triển khai validation trên backend; kiểm thử những trường hợp biên; và kết hợp length limit với parameterization, allowlist, output encoding cùng kiểm soát quyền.

## 2. Giới hạn độ dài giải quyết những rủi ro nào?

Khi không giới hạn đầu vào, một request có thể tiêu thụ quá nhiều băng thông, bộ nhớ, CPU hoặc dung lượng lưu trữ. Một đoạn JSON có chuỗi rất dài, mảng hàng triệu phần tử hoặc object lồng sâu có thể gây áp lực lên parser và logic nghiệp vụ. Một biểu thức tìm kiếm lớn đưa vào regex kém an toàn có thể khiến CPU tăng đột biến. Đoạn văn dài đưa vào hệ thống LLM có thể làm tăng chi phí token, thời gian phản hồi và lượng ngữ cảnh chứa dữ liệu không tin cậy.

| Tình huống | Tác hại tiềm ẩn | Vai trò của length limit |
| --- | --- | --- |
| Request body quá lớn | Tốn băng thông, bộ nhớ, thời gian parse | Chặn kích thước request ở gateway/server, trước khi xử lý nghiệp vụ. |
| Chuỗi quá dài | Vượt giới hạn cột, tăng chi phí ghi và xử lý | Đặt giới hạn riêng theo kiểu dữ liệu và ý nghĩa của trường. |
| Mảng hoặc object lồng sâu | Tốn CPU/bộ nhớ, có nguy cơ stack overflow | Giới hạn số phần tử, số khóa, độ sâu, kích thước tổng. |
| Regex xử lý input dài | Tăng nguy cơ ReDoS nếu mẫu regex có độ phức tạp xấu | Giảm số ký tự cần xét; đồng thời sửa regex hoặc dùng parser an toàn. |
| Truy vấn tìm kiếm dài | Tốn tài nguyên truy vấn, log và chỉ mục | Giới hạn từ khóa, số bộ lọc và độ phức tạp truy vấn. |
| Template/HTML lớn | Tăng thời gian render và kích thước phản hồi | Giới hạn dữ liệu theo nghiệp vụ; vẫn encode đầu ra theo ngữ cảnh. |
| Prompt hoặc tài liệu rất dài | Tăng token/cost, quá tải ngữ cảnh, làm loãng chỉ dẫn | Đặt ngân sách byte/token, số đoạn và quyền truy cập; vẫn chống prompt injection. |

Hai bài toán cần phân biệt:

1. **Kiểm soát khối lượng dữ liệu:** một dữ liệu lớn có thể gây lỗi hoặc cạn tài nguyên dù không mang cú pháp độc hại.
2. **Kiểm soát cách dữ liệu được diễn giải:** một chuỗi ngắn như `' OR 1=1 --` vẫn nguy hiểm nếu được nối trực tiếp vào SQL. Phải dùng prepared statements cho giá trị, mapping/allowlist cho cấu trúc và kỹ thuật bảo vệ tương ứng với từng sink.

## 3. “Độ dài” có nhiều cách đo khác nhau

Không thể chọn một con số nếu chưa xác định **đơn vị đo**. Với Unicode, độ dài byte, UTF-16 code unit, Unicode code point và ký tự người dùng nhìn thấy không luôn giống nhau.

| Đơn vị | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| Byte | Số byte thực tế khi mã hóa, chẳng hạn UTF-8 | HTTP payload, giới hạn lưu trữ, kích thước bản ghi, truyền dữ liệu. |
| UTF-16 code unit | Đơn vị mà JavaScript dùng cho `string.length` | Giới hạn trong một số API/thư viện JavaScript; không mặc nhiên bằng số ký tự hiển thị. |
| Unicode code point | Đơn vị mã Unicode, ví dụ một emoji đơn có thể là một code point | Hợp đồng trường văn bản khi muốn đo theo code point. |
| Grapheme cluster | Đơn vị ký tự người dùng thường cảm nhận, có thể gồm nhiều code point | Giới hạn UI trên tên người dùng, nội dung hiển thị; cần thuật toán phân đoạn Unicode. |
| Số phần tử/khóa/độ sâu | Kích thước cấu trúc dữ liệu | JSON array/object, bộ lọc, biểu thức truy vấn. |
| Token | Đơn vị do tokenizer của từng mô hình tính toán | Hạn mức ngữ cảnh/chi phí với LLM; không thể suy chính xác chỉ từ số ký tự. |

Ví dụ trong JavaScript:

```ts
const a = "A";
const emoji = "🙂";
const combining = "e\u0301"; // e + combining acute accent

console.log(a.length);                    // 1 UTF-16 code unit
console.log(emoji.length);                // 2 UTF-16 code units
console.log(Array.from(emoji).length);   // 1 Unicode code point
console.log(Buffer.byteLength(emoji, "utf8")); // 4 byte
console.log(combining.length);           // 2 UTF-16 code units
console.log(Array.from(combining).length); // 2 code points
```

Chuỗi `combining` thường hiển thị gần giống `é`, nhưng có thể dùng hai code point; chuỗi `"é"` dạng NFC thường là một code point. Một emoji ghép bằng dấu nối hoặc modifier cũng có thể gồm nhiều code point nhưng chỉ là một grapheme cluster. Vì vậy `string.length <= 80` trong JavaScript **không mặc nhiên có nghĩa** là người dùng được nhập tối đa 80 ký tự hiển thị.

Nếu nghiệp vụ quy định code point, có thể dùng `Array.from(text).length`. Nếu cần byte, dùng `Buffer.byteLength(text, "utf8")` trên server Node.js. Nếu muốn đếm grapheme, cân nhắc `Intl.Segmenter` với cấu hình và môi trường hỗ trợ phù hợp; phải thống nhất quy tắc giữa UI, backend và database.

### Chuẩn hóa Unicode trước khi kiểm tra

Với các trường văn bản thông thường, hệ thống có thể lựa chọn chuẩn hóa Unicode (`normalize("NFC")`), cắt khoảng trắng đầu/cuối hoặc chuẩn hóa định dạng theo quy tắc nghiệp vụ. **Giới hạn phải áp dụng trên giá trị cuối cùng sẽ được lưu hoặc xử lý**, sau một chuỗi biến đổi đã được định nghĩa rõ. Đồng thời cần giới hạn kích thước đầu vào thô trước khi chuẩn hóa để tránh xử lý chuỗi cực lớn.

Không áp dụng chuẩn hóa tùy tiện cho mật khẩu, chữ ký, token, dữ liệu nhị phân hoặc định danh có quy tắc đối chiếu nghiêm ngặt: thay đổi byte có thể làm sai giá trị. Các tầng frontend/backend/database phải đồng thuận đơn vị đo và chính sách canonicalization.

## 4. Length limit phải xuất hiện ở những lớp nào?

```mermaid
flowchart LR
    A["Client không tin cậy"] --> B["Gateway: header/body/upload limit"]
    B --> C["Parser: JSON/multipart, độ sâu, số phần tử"]
    C --> D["API: schema, chiều dài từng field"]
    D --> E["Business: giới hạn phạm vi và tài nguyên"]
    E --> F["Sink: SQL bind, HTML encode, OS API, LLM policy"]
```

**Giới hạn ở từng lớp có mục đích khác nhau**. Giới hạn trường `title` không bảo vệ parser khỏi một JSON body 100 MB; giới hạn body 32 KiB không ngăn một object nhỏ chứa hàng nghìn khóa hoặc cấu trúc quá sâu. Một số parser có giới hạn mặc định nhưng không nên mặc định cho rằng chúng phù hợp với ứng dụng.

### Lớp vận chuyển: request/header/body

- Giới hạn kích thước body cho từng loại endpoint (`application/json`, `application/x-www-form-urlencoded`, `multipart/form-data`). File upload cần chính sách kích thước file, số file, số part và tổng dung lượng riêng.
- Giới hạn URL, query string, header và cookie theo khả năng server/proxy; tránh để các lớp nhận giới hạn khác nhau gây xử lý mơ hồ.
- Không chỉ tin `Content-Length`: request có thể dùng chunked transfer hoặc không khai báo độ dài trước; cần đo dữ liệu thực nhận trong khi streaming.
- Nếu giải nén hoặc giải mã dữ liệu, kiểm soát cả kích thước trước và **sau** giải nén để tránh payload nhỏ được mở rộng thành khối dữ liệu rất lớn.

### Lớp parser: cấu trúc dữ liệu

Một JSON chỉ vài KiB vẫn có thể chứa cấu trúc lồng nhau phức tạp. Quy định số phần tử mảng, số trường cho phép, độ sâu tối đa, số lượng tham số query, kích thước nội dung được deserialize và timeout phù hợp. Dùng parser được duy trì; không tự viết parser bằng regex.

### Lớp hợp đồng API: từng trường

Cho mỗi trường, xác định kiểu dữ liệu, đơn vị đo độ dài, min/max, chính sách rỗng/null, enum và khả năng có ký tự Unicode. Trường không được khai báo nên bị từ chối hoặc được xử lý theo chính sách rõ ràng. **Không lấy giới hạn của cột database làm hợp đồng người dùng**: giới hạn đó thường là lớp cuối, có thể không khớp với số ký tự hiển thị hoặc yêu cầu nghiệp vụ.

### Lớp nghiệp vụ và sink

Số bản ghi trả về, số bộ lọc, số lần gọi dịch vụ, độ phức tạp tìm kiếm hoặc token gửi LLM cũng cần ngân sách riêng. Sau validation, vẫn phải kiểm soát cách dữ liệu đi tới database, OS command, LDAP/XPath, HTML/template và LLM. Giới hạn độ dài giúp giảm quy mô rủi ro, còn cơ chế chống injection tại sink mới kiểm soát việc dữ liệu bị hiểu thành cú pháp.

## 5. Thiết kế một chính sách giới hạn hợp lý

Thay vì gán cùng một `.max(255)` cho mọi chuỗi, hãy thiết kế hợp đồng theo cách người dùng và backend sử dụng dữ liệu:

| Trường minh họa | Quy tắc đề xuất trong ví dụ | Lý do |
| --- | --- | --- |
| `title` | 1–80 Unicode code point sau NFC và trim; tối đa 256 byte UTF-8 | Cân bằng giới hạn nội dung với chi phí lưu trữ. |
| `description` | Tùy chọn; tối đa 2.048 byte UTF-8 | Nội dung dài hơn tiêu đề nhưng vẫn có giới hạn. |
| `sort` | Chỉ `newest`, `name`, `price`; không nhận chuỗi tùy ý | Enum giải quyết việc kiểm soát cú pháp, không chỉ chiều dài. |
| `limit` | Số nguyên từ 1 đến 100 | Với số, kiểm tra **khoảng giá trị** thay vì số chữ số biểu diễn. |
| `tags` | Tối đa 10 phần tử, mỗi tag dài 1–30 code point | Chặn mảng lớn, đồng thời giới hạn từng phần tử. |
| JSON body | Tối đa 32 KiB tại parser/gateway | Ngăn request chiếm tài nguyên trước khi field validation chạy. |

Đây là các giá trị minh họa, không phải tiêu chuẩn áp dụng cho tất cả sản phẩm. Chọn giới hạn dựa trên trường hợp sử dụng thực tế, dữ liệu hiện có, đặc điểm ngôn ngữ và tải hệ thống. Cân nhắc có cần quy định cả số byte và code point không; nếu chỉ giới hạn code point, 80 emoji có thể tiêu thụ nhiều byte hơn 80 chữ ASCII.

Lỗi validation phải dễ hiểu và nhất quán. Thông thường, server có thể trả `413 Payload Too Large` cho body vượt giới hạn, `400 Bad Request` cho trường sai hợp đồng (một số API dùng `422 Unprocessable Content`), `414 URI Too Long` cho URI vượt hạn mức và `431 Request Header Fields Too Large` cho trường header quá lớn. Mã thực tế còn phụ thuộc vào gateway/framework và hợp đồng API. Phía client có thể hiển thị số ký tự còn lại, nhưng validation phía server vẫn là bắt buộc.

**Không âm thầm cắt ngắn dữ liệu** nếu người dùng mong đợi lưu đúng nội dung họ nhập. Việc truncate có thể làm mất nghĩa, cắt sai Unicode, tạo trùng lặp định danh hoặc gây sai lệch chữ ký/hàm băm. Nên thông báo rõ giới hạn và từ chối input không hợp lệ, trừ khi nghiệp vụ chủ động quy định phép rút gọn cụ thể.

## 6. Ví dụ TypeScript: giới hạn byte và code point ở backend

Ví dụ Express + Zod + PostgreSQL dưới đây sử dụng hai lớp: giới hạn JSON body 32 KiB khi tiếp nhận, rồi kiểm tra giá trị sau chuẩn hóa. Các truy vấn dùng tham số ràng buộc để phòng SQL injection. `requireAuthenticatedSession` là middleware giả định đã xác minh phiên và đặt `res.locals.verifiedAccountId` từ thông tin phía server.

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const pool = new Pool();

// Áp dụng cho endpoint này; cần cấu hình riêng cho form và multipart nếu dùng.
app.use("/api/notes", express.json({ limit: "32kb", strict: true }));

const createNoteSchema = z.object({
  title: z.string(),
  description: z.string().optional(),
}).strict();

const countCodePoints = (text: string) => Array.from(text).length;

app.post("/api/notes", requireAuthenticatedSession, async (req, res, next) => {
  const result = createNoteSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ error: "INVALID_BODY" });
  }

  // Chuẩn hóa theo hợp đồng nghiệp vụ trước khi đo giới hạn trường.
  const title = result.data.title.normalize("NFC").trim();
  const description = (result.data.description ?? "").normalize("NFC");

  const invalidTitle =
    title.length === 0 ||
    countCodePoints(title) > 80 ||
    Buffer.byteLength(title, "utf8") > 256;
  const invalidDescription = Buffer.byteLength(description, "utf8") > 2048;

  if (invalidTitle || invalidDescription) {
    return res.status(400).json({ error: "INPUT_LENGTH_OUT_OF_RANGE" });
  }

  // Lấy accountId từ middleware xác thực, không lấy từ request body.
  const accountId = res.locals.verifiedAccountId;
  try {
    await pool.query(
      `INSERT INTO notes (account_id, title, description)
       VALUES ($1, $2, $3)`,
      [accountId, title, description],
    );
    return res.status(201).json({ created: true });
  } catch (error) {
    return next(error);
  }
});
```

Trong ứng dụng thực tế, phải khai báo/triển khai `requireAuthenticatedSession`, xử lý lỗi parser (`entity.too.large`, JSON không hợp lệ...) ở error middleware, và thống nhất giới hạn với gateway. Đoạn code chỉ minh họa riêng vấn đề length limit; schema có thể cần thêm kiểm tra ký tự điều khiển, quy tắc nội dung, phân quyền theo tài nguyên và giới hạn tần suất.

Giải thích các lớp bảo vệ:

1. `express.json({ limit: "32kb" })` giúp parser từ chối JSON body quá lớn **trước khi** handler thao tác với dữ liệu. Đây không phải quy tắc áp dụng cho mọi content type.
2. Zod xác minh đúng kiểu và từ chối field bất ngờ. Một object, array hoặc số không thể thay thế cho `title`.
3. `normalize("NFC")` và `trim()` được áp dụng trước khi đo theo hợp đồng. `Array.from` đếm code point; `Buffer.byteLength` đếm số byte UTF-8.
4. Truy vấn dùng `$1`, `$2`, `$3` cho **giá trị SQL**. Nếu `title` chứa cú pháp giống SQL, driver vẫn xử lý nó như dữ liệu; giới hạn độ dài không thay thế bước này.
5. `verifiedAccountId` phải đến từ phiên xác thực đã được server kiểm tra. Input đúng chiều dài không đồng nghĩa người gọi có quyền tác động tài nguyên bất kỳ.

### Nếu đầu vào dùng để tạo truy vấn động

Một bộ lọc có `sort="price DESC"` chỉ dài 10 ký tự nhưng không được phép đưa trực tiếp vào `ORDER BY ${sort}`. Thay vào đó, chỉ chấp nhận enum như `price_asc`, `price_desc` và ánh xạ sang chuỗi SQL cố định. Với truy vấn NoSQL, không đưa object từ request vào filter tùy ý; kiểm tra kiểu scalar và tự dựng biểu thức được phép. Với shell, dùng API không gọi shell hoặc truyền mảng đối số an toàn. Với HTML/template, encode theo ngữ cảnh hiển thị. Với prompt injection, phân tách dữ liệu khỏi chỉ dẫn có thẩm quyền và kiểm soát quyền công cụ.

## 7. Các trường hợp biên cần kiểm thử

Kiểm thử length limit không nên chỉ gửi một chuỗi dài rồi xem API có trả lỗi hay không. Bộ kiểm thử nên bao phủ cả ranh giới giá trị, đơn vị đo và hành vi sau khi vượt giới hạn.

| Ca kiểm thử | Đầu vào minh họa | Kỳ vọng |
| --- | --- | --- |
| Trường tối thiểu hợp lệ | `title="A"` | Được chấp nhận nếu các điều kiện khác hợp lệ. |
| Rỗng sau trim | `title="   "` | Bị từ chối; không chấp nhận một tiêu đề không có nội dung. |
| Đúng ranh giới code point | `title` gồm đúng 80 ký tự ASCII | Được chấp nhận khi số byte cũng đạt yêu cầu. |
| Vượt ranh giới code point | `title` gồm 81 ký tự ASCII | Bị từ chối với lỗi về độ dài. |
| Unicode chiếm nhiều byte | 80 emoji đơn, mỗi emoji 4 byte UTF-8 | Vượt 256 byte dù code point không quá 80; bị từ chối. |
| Chuỗi kết hợp Unicode | `e\u0301` và `é` | Kết quả sau NFC nhất quán với chính sách; kiểm tra byte và code point sau chuẩn hóa. |
| Description đúng giới hạn | Chuỗi UTF-8 đúng 2.048 byte | Được chấp nhận nếu đủ các ràng buộc khác. |
| Description vượt giới hạn | Chuỗi UTF-8 2.049 byte | Bị từ chối. |
| Body quá lớn | JSON vượt 32 KiB | Parser/gateway từ chối trước handler, thường là 413. |
| Kiểu dữ liệu sai | `title` là array/object/số | Schema từ chối, không ép kiểu ngầm. |
| Trường thừa | Thêm `role` hoặc `accountId` | Schema nghiêm ngặt từ chối. |
| JSON phức tạp | Nested object/mảng rất lớn, nhiều khóa | Giới hạn cấu trúc riêng phải được áp dụng khi endpoint có hỗ trợ cấu trúc đó. |
| Payload injection ngắn | `title="' OR 1=1 --"` | Nếu hợp lệ về nội dung, vẫn chỉ được lưu như dữ liệu nhờ SQL binding. |
| Input điều khiển cấu trúc | `sort="price DESC; ..."` | Bị từ chối bởi enum/allowlist ngay cả khi ngắn hơn max length. |

Tại ranh giới `N`, kiểm tra **N−1, N, N+1** theo đúng đơn vị đã công bố. Với byte UTF-8, nên dùng dữ liệu đa byte; với Unicode, kiểm tra combining marks, emoji, surrogate và các ký tự có thể được chuẩn hóa khác nhau. Khi có frontend, kiểm tra thông báo hiển thị có đồng nhất với backend hay không.

Ngoài HTTP status, cần xác nhận hệ thống không ghi bản ghi vượt giới hạn, không chạy lệnh phụ, không thay đổi cấu trúc SQL, không trả dữ liệu vượt quyền và không rò rỉ stack trace khi parser từ chối request. Chạy thử với HTTP client có thể gửi body/chunked request lớn, không chỉ qua form của trình duyệt.

## 8. Những sai lầm thường gặp

- **Chỉ dùng `maxlength` trong HTML:** người gọi có thể bỏ qua giao diện; phải validate tại server.
- **Nhầm đơn vị đo:** JavaScript `.length`, code point, grapheme và byte UTF-8 không tương đương.
- **Chỉ giới hạn field, bỏ quên body:** request cực lớn vẫn tiêu thụ tài nguyên trước khi validation chạy.
- **Chỉ giới hạn body, bỏ quên cấu trúc:** một payload nhỏ vẫn có thể có quá nhiều nhánh, bộ lọc hoặc độ sâu không hợp lý.
- **Dựa hoàn toàn vào `Content-Length`:** dữ liệu nhận thực tế vẫn cần được giới hạn khi streaming hoặc giải nén.
- **Cho rằng input ngắn thì an toàn:** chuỗi mang cú pháp SQL, OS command, template hay chỉ dẫn prompt có thể rất ngắn.
- **Dùng regex phức tạp rồi nghĩ giới hạn độ dài đã khử ReDoS:** giới hạn giúp giảm quy mô, nhưng phải sửa biểu thức có độ phức tạp tệ.
- **Cắt ngắn dữ liệu âm thầm:** có thể tạo sai khác định danh, gây mất dữ liệu hoặc phá cách hiển thị Unicode.
- **Bỏ qua dữ liệu sau biến đổi:** decode, normalize hoặc deserialize có thể làm thay đổi độ dài/ý nghĩa; cần chính sách kiểm tra nhất quán ở từng giai đoạn.

## 9. Checklist cho endpoint mới

1. Mỗi trường đã có giới hạn min/max, đơn vị đo và quy tắc giá trị rỗng phù hợp nghiệp vụ chưa?
2. Gateway/parser có giới hạn body, header, URL, multipart, JSON depth, số phần tử và kích thước sau giải nén không?
3. Quy tắc chuẩn hóa, percent-decoding, chuyển mã và phép đo độ dài giữa frontend/backend/database có nhất quán không?
4. Có kiểm tra dữ liệu sau khi giải mã/chuẩn hóa và trước khi đưa đến sink không?
5. SQL/NoSQL, shell, LDAP/XPath, HTML/template và LLM đã có biện pháp chống injection phù hợp ngữ cảnh, độc lập với giới hạn độ dài chưa?
6. Thông báo lỗi có dễ hiểu, nhất quán, không lộ chi tiết nội bộ và không âm thầm làm mất nội dung không?
7. Đã có kiểm thử `N−1 / N / N+1`, UTF-8 đa byte, đầu vào sai kiểu, body lớn, cấu trúc sâu và payload injection ngắn chưa?

**Nguyên tắc cốt lõi:** length limit kiểm soát **lượng dữ liệu** mà ứng dụng chấp nhận và xử lý; input validation, xác thực/phân quyền và phòng vệ tại sink kiểm soát **ý nghĩa, quyền sử dụng và cách dữ liệu được diễn giải**. Các lớp này cần được thiết kế cùng nhau để giảm nguy cơ injection và lạm dụng tài nguyên.
