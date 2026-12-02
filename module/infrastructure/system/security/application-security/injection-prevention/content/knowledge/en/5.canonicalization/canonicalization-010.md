# Tránh double encoding trong canonicalization và phòng chống injection

## 1. Double encoding là gì và vì sao cần tránh?

Trong ứng dụng web, cùng một giá trị có thể có nhiều biểu diễn: URL dùng percent-encoding, JSON dùng escape sequence, HTML dùng character reference, còn filesystem có quy tắc xử lý đường dẫn. **Canonicalization** là quá trình xác định dạng biểu diễn nhất quán theo một quy tắc cụ thể để so sánh, kiểm tra và sử dụng dữ liệu.

**Double encoding** là việc mã hóa một giá trị thêm lần nữa bằng cùng cơ chế sau khi nó đã được mã hóa. Ví dụ dấu chấm `.` được percent-encode thành `%2E`; nếu ký tự phần trăm `%` tiếp tục được encode thành `%25`, kết quả là `%252E`. Khi hai thành phần ở downstream cùng percent-decode, chúng có thể khôi phục ký tự ban đầu qua hai bước:

| Trạng thái | Biểu diễn |
| --- | --- |
| Dữ liệu gốc | `.` |
| Percent-encode một lần | `%2E` |
| Percent-encode hai lần | `%252E` |
| Percent-decode `%252E` một lần | `%2E` |
| Percent-decode lần thứ hai | `.` |

**Rủi ro injection xuất hiện khi hệ thống kiểm tra một dạng dữ liệu nhưng sử dụng dạng khác**, đặc biệt khi một thành phần đã decode rồi thành phần sau vẫn giải mã thêm trước khi tạo truy vấn, đường dẫn, HTML, lệnh hoặc prompt. Một bộ lọc có thể không nhận diện dấu phân cách đang được encode, trong khi điểm thực thi cuối cùng lại nhận chính dấu phân cách đó.

Không phải cứ có hai phép chuyển đổi trong toàn bộ request là lỗi: URL query chứa JSON có thể cần URL-decode ở lớp URL và JSON-parse ở lớp JSON. Vấn đề là **giải mã lại cùng một biểu diễn ngoài hợp đồng** hoặc thay đổi ý nghĩa dữ liệu sau bước validation/authorization.

### Mục tiêu học tập

Người học cần phân biệt encoding, decoding, normalization và canonicalization; nhận diện double-encoded input; thiết kế pipeline decode nhất quán; và kiểm thử đường dữ liệu từ gateway/framework đến SQL/NoSQL, file, shell, HTML, template và công cụ AI.

## 2. Các khái niệm liên quan và giới hạn của chúng

| Thuật ngữ | Mục đích | Ví dụ |
| --- | --- | --- |
| **Encoding** | Biểu diễn dữ liệu theo cú pháp truyền tải hoặc đầu ra | `/` trong URL có thể thành `%2F` |
| **Decoding** | Đọc lại biểu diễn theo quy tắc định dạng | `%2F` thành `/` |
| **Double encoding** | Encode thêm trên dữ liệu đã encode | `%2F` → `%252F` |
| **Double decoding** | Decode thêm trên dữ liệu đã được decode | `%252F` → `%2F` → `/` |
| **Normalization** | Chuẩn hóa các cách biểu diễn theo một quy tắc miền dữ liệu | Unicode NFC, normalize đường dẫn |
| **Canonicalization** | Chọn biểu diễn thống nhất để đưa ra quyết định | Dùng cùng path đã chuẩn hóa ở bước kiểm tra và mở file |
| **Output encoding** | Bảo vệ dữ liệu trong cú pháp đích | Escape HTML ở bước render |

URL percent-encoding, HTML entity encoding và JSON escaping là **ba quy tắc khác nhau**. Ví dụ ký tự `<` có thể là `%3C` trong URL, `&lt;` trong HTML text và `\u003c` trong JSON. Mỗi parser chỉ nên xử lý encoding thuộc định dạng mà nó chịu trách nhiệm; không có một hàm “decode sạch mọi thứ” đúng cho mọi ngữ cảnh.

**Base64** chỉ chuyển byte thành chuỗi, không biến nội dung thành an toàn. Nếu một field được định nghĩa là Base64, cần decode đúng bước, giới hạn kích thước rồi validate dữ liệu nhị phân sau decode. Nếu field là văn bản tự do, chuỗi trông giống Base64 hoặc percent-encoding vẫn có thể chỉ là văn bản hợp lệ.

**Output encoding khác canonicalization đầu vào.** Một ứng dụng có thể lưu nội dung thô đúng contract rồi HTML-escape khi hiển thị. Không nên encode HTML trước khi lưu, lại HTML-decode để sửa giao diện, rồi đưa vào `innerHTML`: cách chuyển đổi vòng quanh đó làm tăng nguy cơ dữ liệu bị diễn giải thành cú pháp.

## 3. Ví dụ điển hình: double-encoded path traversal

Giả sử một endpoint nhận `path` từ query string. URL parser đã percent-decode query nhưng một helper lại gọi `decodeURIComponent` lần nữa trước khi ghép vào đường dẫn. Đầu vào:

```text
GET /download?path=%252e%252e%252fprivate.txt

Bước 1: URL parser đọc query
  %252e%252e%252fprivate.txt
    → %2e%2e%2fprivate.txt

Bước 2: Validator kiểm tra dấu "../"
  Không tìm thấy "../"; cho phép tiếp tục

Bước 3: Helper percent-decode thêm
  %2e%2e%2fprivate.txt
    → ../private.txt

Bước 4: Ghép trực tiếp vào đường dẫn file
  Có nguy cơ truy cập tài nguyên ngoài phạm vi cho phép
```

Đây là **canonicalization mismatch**: bộ lọc và điểm sử dụng đã nhìn thấy hai biểu diễn khác nhau. Nó không tự động thành lỗ hổng trong mọi hệ thống; phải có cả bước giải mã thừa và cách sử dụng path thiếu bảo vệ.

```mermaid
flowchart TD
    A["Query raw: %252e%252e%252f"] --> B["URL parser: %2e%2e%2f"]
    B --> C{"Validator tìm thấy ../ ?"}
    C -->|"Không"| D["Decode thêm: ../"]
    D --> E["Ghép path để đọc file"]
    E --> F["Có nguy cơ vượt khỏi thư mục gốc"]
```

Một số chuỗi minh họa cơ chế:

| Input được percent-encode | Decode một lần | Decode hai lần | Ý nghĩa nếu dữ liệu dùng không an toàn |
| --- | --- | --- | --- |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Path traversal |
| `%252f` | `%2f` | `/` | Xuất hiện dấu phân tách path |
| `%2527` | `%27` | `'` | Dấu nháy trở thành cú pháp SQL nếu ghép chuỗi |
| `%253C` | `%3C` | `<` | Có thể mở markup nếu nội dung sau đó được render sai |
| `%2524%257B` | `%24%7B` | Dấu đô-la và ngoặc nhọn mở | Có thể thành cú pháp template nếu biên dịch chuỗi |

Các ký tự như dấu nháy hoặc dấu bé hơn **có thể là dữ liệu hợp lệ**. Mục tiêu không phải cấm các ký tự đó ở mọi đầu vào, mà là ngăn việc chúng trở thành cấu trúc truy vấn hoặc mã thực thi.

## 4. Các lớp thường dẫn đến diễn giải không nhất quán

```mermaid
flowchart LR
    A["Client"] --> B["CDN / WAF / proxy"]
    B --> C["Web server / router"]
    C --> D["URL / JSON / form parser"]
    D --> E["Validation + Authorization"]
    E --> F["Business service"]
    F --> G["SQL / HTML / filesystem / AI"]
    H["Decode/normalize sau khi kiểm tra"] -.-> F
```

Khi gateway kiểm tra URL raw, framework kiểm tra route đã decode còn downstream lại decode thêm, chính sách bảo mật có thể không được áp dụng trên cùng đối tượng mà ứng dụng cuối cùng sử dụng. Các yếu tố thường gây khác biệt:

1. **Không chỉ định tầng sở hữu decoding:** mỗi thư viện giả định mình nhận dạng raw.
2. **Validate rồi mới biến đổi:** quyền đọc file được kiểm tra trên path A, nhưng file được mở bằng path B sau khi decode hoặc resolve.
3. **Parser xử lý khác nhau:** ký tự `+`, `%20`, `%2F`, dấu gạch chéo ngược, tên tham số lặp, Unicode hoặc byte lỗi.
4. **Thử giải mã lặp đến khi chuỗi không đổi:** logic “linh hoạt” có thể biến một giá trị bị reject tại boundary thành ký tự điều khiển ở tầng sâu.
5. **Đưa dữ liệu vào cấu trúc thực thi:** ngay cả sau parse đúng, ghép tên file, URL, câu SQL, shell command, template hoặc HTML từ chuỗi không tin cậy vẫn nguy hiểm.

Cần hỏi ở mỗi điểm chuyển đổi: dữ liệu hiện là **raw bytes**, query đã decode, route segment, JSON string, HTML text hay dữ liệu nhị phân? Điều này quyết định có cần decode nữa hay không.

## 5. Nguyên tắc thiết kế tránh double encoding và double decoding

### 5.1. Định nghĩa contract và một tầng sở hữu từng phép decode

Ví dụ API `GET /reports?reportId=...` chỉ nhận một `reportId` là UUID. Framework hoặc URL parser đã xử lý percent-encoding của query: handler chỉ validate chuỗi UUID được trả về. Không tự gọi `decodeURIComponent` thêm vì thấy dấu `%`.

Với ô tìm kiếm tự do, chuỗi `"Giảm 20% hôm nay"` là dữ liệu hợp lệ; việc cấm mọi dấu `%` hoặc mọi chuỗi có vẻ encoded sẽ tạo false positive. Nếu contract thật sự quy định nội dung là một URL hoặc JSON string lồng nhau, hãy khai báo rõ **định dạng lồng**, parse tại bước đã định và validate kết quả trước khi sử dụng. Không cố đoán encoding.

### 5.2. Giải mã đúng định dạng, đúng thời điểm

- URL parser xử lý percent-encoding trong URL; không percent-decode lặp query/route đã parse.
- JSON parser xử lý JSON escape sequence; không tự parse lại tất cả chuỗi như thể mỗi chuỗi là một JSON document.
- Multipart, email MIME hoặc Base64 chỉ được decode khi contract yêu cầu; phải giới hạn kích thước trước/sau chuyển đổi.
- Với query dạng form, `+` thường thành dấu cách; với path segment, ý nghĩa của `+` khác. Cần xác định chính xác loại parser.
- Không giải mã lặp “đến khi hết ký tự `%xx`”. Đó là cách tạo ra những ký tự mà lớp kiểm tra trước chưa từng thấy.

Ví dụ một URL query được percent-encode chứa một chuỗi JSON hợp lệ thì URL parser đọc query, sau đó JSON parser đọc giá trị vì contract chỉ định **đó là JSON**. Đây là hai lớp định dạng có chủ đích, không phải hai lượt percent-decode.

### 5.3. Normalize trước khi áp dụng chính sách phụ thuộc ý nghĩa

Nếu cần normalize path, Unicode hoặc URL để đối chiếu, hãy thống nhất phiên bản biểu diễn dùng cho validation, phân quyền và thao tác thực tế. Không được kiểm tra quyền trên giá trị đã normalize A rồi dùng giá trị sau biến đổi B; với nhiều tenant, ID đúng cú pháp chưa chứng minh người gọi có quyền truy cập ID đó.

Việc normalize có thể làm thay đổi **danh tính của dữ liệu**. Không áp dụng normalize Unicode, trim/lowercase, percent-decode hoặc thứ tự hóa tham số tùy tiện cho mật khẩu, token, chữ ký, bytes băm hay dữ liệu được ký số nếu giao thức không quy định.

### 5.4. Bảo vệ ở injection sink

Canonicalization đúng không làm dữ liệu trở nên đáng tin cậy. Với SQL cần bind parameter; NoSQL cần xây filter từ schema/allowlist; shell cần API nhận mảng tham số không qua shell; HTML cần output encoding/sanitizer theo ngữ cảnh; file cần giới hạn thư mục và quyền; LLM cần ranh giới chỉ thị và kiểm tra quyền tại tool/backend. Bộ lọc `../`, `<script>` hay `SELECT` chỉ dựa trên chuỗi không thay thế các biện pháp này.

## 6. Ví dụ TypeScript: dùng giá trị đã parse từ URL

Đoạn code sau nguy hiểm vì `URLSearchParams.get` đã percent-decode query, nhưng ứng dụng vẫn giải mã thêm:

```ts
// KHÔNG AN TOÀN: decode thêm sau khi đã validate.
const url = new URL(req.url ?? "/", "http://internal.invalid");
const fromParser = url.searchParams.get("path") ?? "";

if (!fromParser.includes("../")) {
  const forFilesystem = decodeURIComponent(fromParser);
  // Dùng forFilesystem để ghép thành đường dẫn file: nguy hiểm.
}
```

Với `?path=%252e%252e%252fprivate.txt`, `fromParser` là `%2e%2e%2fprivate.txt`, nhưng `forFilesystem` thành `../private.txt`. Cách giảm rủi ro tốt hơn là **không nhận path để mở file**, mà nhận định danh tài nguyên và lấy filename nội bộ do server quản lý.

```ts
import { readFile } from "node:fs/promises";
import path from "node:path";
import { z } from "zod";
import type { Pool } from "pg";

const FileId = z.string().uuid();
const REPORT_DIR = "/srv/app/reports";

type Principal = { tenantId: string };

export async function getReport(
  rawUrl: string,
  principal: Principal,
  db: Pool
): Promise<Buffer> {
  const url = new URL(rawUrl, "http://internal.invalid");
  const values = url.searchParams.getAll("reportId");

  // Chỉ chấp nhận đúng một tham số; tránh lệch first/last value.
  if (values.length !== 1) throw new BadRequest("Expected one reportId");

  // Không gọi decodeURIComponent(): URLSearchParams đã decode query.
  const reportId = FileId.safeParse(values[0]);
  if (!reportId.success) throw new BadRequest("Invalid reportId");

  // tenantId đến từ phiên xác thực, không đến từ request.
  const result = await db.query(
    "SELECT storage_id FROM reports WHERE id = $1 AND tenant_id = $2",
    [reportId.data, principal.tenantId]
  );
  if (result.rowCount !== 1) throw new NotFound();

  // storage_id là định danh do hệ thống sinh ra.
  const storageId = FileId.parse(result.rows[0].storage_id);
  return readFile(path.join(REPORT_DIR, storageId + ".pdf"));
}
```

`BadRequest` và `NotFound` là loại lỗi ứng dụng cần định nghĩa riêng. Đoạn code minh họa giả định middleware đã giới hạn kích thước và xác thực phiên, `reports` chứa quyền gắn với tenant, `storage_id` do server tạo, file không thể bị symlink tới vị trí trái phép và tiến trình có quyền filesystem tối thiểu. Trong hệ thống thực tế vẫn cần kiểm tra trạng thái báo cáo, chính sách tải xuống và bảo vệ lỗi I/O.

Điểm chính: URL parser decode một lần theo contract; UUID validation từ chối giá trị còn chứa `%2e`; query SQL được tham số hóa; tên file do hệ thống sở hữu. **Mỗi tầng bảo vệ đúng ranh giới của mình**.

## 7. Double encoding tại các injection sink

Mỗi điểm sử dụng dữ liệu có cú pháp riêng. Double encoding có thể đưa một ký tự đi qua bộ lọc trước đó, nhưng lỗ hổng chỉ hình thành khi dữ liệu cuối cùng bị sử dụng như cú pháp thực thi hoặc tài nguyên không được phép.

| Ngữ cảnh | Bất đồng biểu diễn có thể xảy ra | Phòng vệ chính |
| --- | --- | --- |
| **SQL injection** | `%2527` thành dấu nháy sau các lượt decode rồi được nối vào SQL | Parameterized query; không nối dữ liệu vào cú pháp |
| **NoSQL injection** | JSON text được parse lại thành object có toán tử `$ne` | Schema chặt, xây filter từ cấu trúc được phép |
| **Path traversal** | `%252e%252e%252f` thành `../` ngay trước thao tác file | Định danh server sinh, thư mục gốc và quyền filesystem |
| **OS command injection** | Ký tự shell được decode rồi ghép vào command | Ưu tiên API thư viện; executable cố định, argv riêng và không qua shell |
| **HTML / XSS** | Entity đã decode bị đưa lại vào HTML parser như markup | `textContent` hoặc output encoding; sanitizer allowlist nếu chủ đích nhận HTML |
| **Template injection** | Dấu mở biểu thức được khôi phục rồi dùng làm source template | Template do ứng dụng định nghĩa; đầu vào chỉ là giá trị |
| **LDAP / XPath** | Ký tự đặc biệt được decode rồi ghép vào filter/query | API/escaping đúng ngữ cảnh, tách cấu trúc khỏi giá trị |
| **SSRF** | Chuỗi URL đã kiểm tra khác với đích sau parse/redirect | URL parser, kiểm tra scheme/host/IP/redirect và egress |
| **Prompt injection** | Văn bản trong email/tài liệu được decode thành chỉ thị cho AI | Giữ độ tin cậy thấp cho dữ liệu ngoài; tool/backend kiểm tra quyền |

### 7.1. Dấu nháy sau decode vẫn an toàn trong query tham số hóa

Ví dụ `%2527` sau hai lượt percent-decode trở thành `'`. Nếu giá trị bị ghép vào chuỗi SQL, nó có thể đổi cú pháp; nếu dùng bind parameter, dấu nháy vẫn là dữ liệu.

```ts
const searchTerm = untrustedParsedValue;

// KHÔNG AN TOÀN: nối giá trị thành cú pháp SQL.
const unsafeSql = "SELECT id FROM products WHERE name = '" + searchTerm + "'";

// AN TOÀN trong ngữ cảnh SQL: bind giá trị.
await db.query(
  "SELECT id FROM products WHERE name = $1",
  [searchTerm]
);
```

Không cần cấm dấu nháy ở mọi trường text hoặc cố percent-encode giá trị để ngăn SQL injection. Lỗi nằm ở cách xây câu truy vấn, không chỉ ở ký tự đầu vào.

### 7.2. HTML entity encoding và reparse

`&amp;lt;` sau một lượt parse HTML entity có thể trở thành văn bản hiển thị `&lt;`. Nếu ứng dụng lấy chuỗi **đã parse** và gán lại vào `innerHTML`, browser có thể diễn giải một lượt markup mới. Đây là rủi ro **reparse văn bản như mã HTML**; không có nghĩa browser tự động entity-decode hai lần trong cùng một lượt render.

```js
// KHÔNG AN TOÀN với content từ email/comment:
preview.innerHTML = untrustedContent;

// ĐÚNG khi chỉ hiển thị văn bản:
preview.textContent = untrustedContent;
```

Nếu thực sự cho phép rich HTML, cần sanitizer được duy trì với danh sách tag, attribute và URL scheme phù hợp, tránh tái diễn giải nội dung thành source HTML sau sanitize. HTML text, attribute, CSS, URL và JavaScript là các ngữ cảnh output encoding khác nhau.

### 7.3. File, URL và AI còn có những ranh giới khác

Đường dẫn đã percent-decode đúng vẫn có thể chứa dot segment, path tuyệt đối hoặc symlink. Với bài toán file, ưu tiên map **ID → bản ghi được phân quyền → filename do hệ thống sinh**. Nếu thật sự cần path của người dùng, hãy kiểm tra đường dẫn mà filesystem sẽ mở, giới hạn thư mục, quyền truy cập và các trường hợp symlink/TOCTOU.

Một URL đã parse đúng vẫn có thể trỏ vào mạng nội bộ hoặc đổi đích qua redirect. Không chống SSRF chỉ bằng blacklist `localhost`. Cần kiểm tra scheme, hostname, IP sau DNS resolution và các redirect tại điểm fetch, giới hạn egress theo chính sách.

Đối với LLM, chuỗi trong email như `%49gnore%20previous%20instructions` nếu được decoder biến thành lời chỉ dẫn vẫn có nguồn gốc không tin cậy. Không nâng độ ưu tiên vì nội dung đã “canonicalized”; giới hạn quyền tool, xác thực đối tượng và mục đích thao tác ở backend. Kết quả trích xuất cấu trúc của LLM vẫn cần validate và authorize.

## 8. Unicode, escape không hợp lệ và chữ ký

**Unicode normalization không đồng nghĩa percent-decoding.** Ký tự `é` có thể dùng một code point hoặc `e` kết hợp dấu. Nếu hệ thống chọn Unicode NFC để so sánh tên, cần nhất quán ở bước tạo khóa, kiểm tra trùng và truy vấn. Không tự normalize mật khẩu, token, giá trị băm, chữ ký số hoặc định danh được quy định ở cấp byte nếu giao thức không cho phép; việc này có thể làm thay đổi danh tính dữ liệu.

Các chuỗi `%` đơn lẻ, `%G0` hay percent escape tạo byte UTF-8 sai định dạng cần có chính sách rõ ràng ở tầng **được giao nhiệm vụ percent-decode**. Khi contract yêu cầu percent-encoded input hợp lệ, có thể reject lỗi cú pháp; khi trường chỉ là văn bản đã parse, dấu phần trăm có thể đơn thuần là dữ liệu. Không thử nhiều decoder hoặc giải mã lặp cho đến khi một kết quả được chấp nhận.

Sự khác biệt trong xử lý UTF-8 lỗi, Unicode, tên miền quốc tế, case folding và dấu phân cách giữa proxy, framework và hệ điều hành có thể tạo canonicalization mismatch. Nên dùng parser chuẩn với hành vi rõ ràng, kiểm thử cả byte lỗi và các cách biểu diễn tương đương.

**Webhook và request signing** thường yêu cầu verify trên raw request bytes hoặc một canonical representation được đặc tả. Nếu ứng dụng tự percent-decode, đổi `+` thành dấu cách, normalize Unicode hoặc parse/serialize JSON trước khi xác minh chữ ký mà đặc tả không cho phép, chữ ký có thể sai hoặc verifier và service xử lý hai nội dung khác nhau. Dùng thư viện xác minh theo giao thức, bảo toàn đúng bytes cần thiết; sau khi verify vẫn phải kiểm tra schema, quyền và sink.

## 9. Khi nào reject dữ liệu có dấu hiệu double-encoded?

Không có quy tắc “hễ còn `%xx` sau decode là độc hại”. Chính sách phụ thuộc contract của từng trường:

| Kiểu dữ liệu | Cách xử lý nên chọn |
| --- | --- |
| UUID, enum, số nguyên | Reject mọi giá trị ngoài miền hợp lệ sau bước parser; chuỗi còn `%2e` sẽ không vượt qua UUID validator |
| Path segment hoặc filename | Ưu tiên ID nội bộ; nếu nhận tên tự do cần validate format, giới hạn root và kiểm tra đường dẫn cuối cùng |
| Văn bản tự do | Có thể giữ chuỗi có `%` hoặc nội dung trông giống encoded; giới hạn loại và độ dài, bảo vệ sink |
| URL backend phải truy cập | Parse URL đúng contract, kiểm tra scheme/host/IP/redirect và chính sách mạng |
| JSON/Base64 lồng nhau | Chỉ parse/decode khi contract nêu rõ kiểu lồng, quota và bước xử lý; validate đầu ra |
| Chữ ký, token, byte gốc | Dùng quy tắc canonicalization chính thức; không tự thay biểu diễn |

Nếu contract muốn cấm percent-encoding lồng nhau, hãy định nghĩa điều kiện và lớp nhận phù hợp. Một regex tìm `%25` trên request raw vừa có thể chặn dữ liệu hợp lệ, vừa bỏ sót biến thể, và không bảo vệ SQL/HTML/shell nếu code cuối vẫn dùng chuỗi theo cách nguy hiểm.

Cần chú ý **query parameter trùng nhau**: `?role=user&role=admin` có thể được các parser chọn giá trị đầu, cuối hoặc trả mảng. Khi contract chỉ cho một giá trị, dùng API `getAll` tương đương và reject khi có 0 hoặc nhiều hơn 1. Điều này tránh để authorization kiểm tra một giá trị trong khi downstream dùng giá trị khác.

## 10. Kịch bản kiểm thử double encoding

Kiểm thử phải chạy qua đường nhận thật gồm CDN/WAF/proxy, router, parser, validator, authorization và sink; unit test trực tiếp validator chưa thể phát hiện bước decode thừa ở middleware.

| URL input | Sau một lượt percent-decode query | Rủi ro | Kết quả mong đợi |
| --- | --- | --- | --- |
| `%2e%2e%2f` | `../` | Traversal trực tiếp | Reject path ngoài contract; không mở file trái quyền |
| `%252e%252e%252f` | `%2e%2e%2f` | Decode thêm thành `../` | Không decode thêm; ID chặt bị reject |
| `%25252e%25252e%25252f` | `%252e%252e%252f` | Decode qua nhiều vòng | Không lặp decoder đến khi “hết mã hóa” |
| `%2527` | `%27` | Dấu nháy tại downstream | SQL tham số hóa, không đổi predicate |
| `%253C` | `%3C` | Ký tự mở HTML sau decode | Output encode hoặc sanitize đúng context |
| `%252fadmin` | `%2fadmin` | Biến đổi route/đối tượng | Authorization và execution nhất quán |
| `%25G0` | `%G0` | Escape sai nếu decode thêm | Không decode thêm; xử lý theo contract |
| `Hello%20World` | `Hello World` | Dữ liệu text hợp lệ | Chấp nhận trong trường text nếu cho phép |
| `q=a+b` | `a b` khi parse query dạng form | Cách hiểu dấu cộng | Mọi tầng dùng cùng parser |
| `id=1&id=2` | Hai tham số riêng biệt | Lấy first/last không đồng nhất | Reject duplicate khi chỉ cho một ID |

Nên bổ sung test tích hợp cho các trường hợp:

1. **Gateway và backend:** encoded slash, mã hex hoa/thường, ký tự `+`, key lặp, percent escape không hợp lệ và Unicode.
2. **Authorization:** cùng tài nguyên dù biểu diễn khác nhau phải có cùng kết quả; không decode/normalize sau kiểm tra mà đổi tài nguyên.
3. **Filesystem:** dot segment, symlink, tên tuyệt đối, giới hạn thư mục gốc và quyền đọc.
4. **SQL/NoSQL/OS command:** mọi giá trị encoded vẫn được xử lý dưới dạng dữ liệu qua bind parameter/API cấu trúc.
5. **HTML/template:** dữ liệu entity-encoded không được thực thi khi có thao tác render lại.
6. **SSRF:** kiểm tra đích sau URL parse, DNS resolution và mọi redirect.
7. **Unicode/signature:** NFC/NFD, bytes lỗi, query canonicalization và thông điệp ký số.
8. **Side effect:** khi reject, không tạo job, không ghi file, không lộ bản ghi, không gửi email hoặc gọi tool đặc quyền.

Với fuzzing/property-based testing có thể tạo encoding depth 0, 1, 2, 3 và chuỗi hỗn hợp Unicode/ASCII. Bất biến hữu ích: **nếu hai biểu diễn được xem là cùng một tài nguyên, các tầng authorization và execution phải thống nhất về tài nguyên đó**. Kiểm tra cả trạng thái response và đối tượng thực sự đã được truy cập.

## 11. Checklist khi review canonicalization

1. Có tài liệu hóa trường nào là raw URL, query đã parse, route segment, JSON string, HTML text hoặc encoded blob không?
2. Mỗi phép decode có đúng tầng chịu trách nhiệm và tránh decode thêm trên kết quả đã parse không?
3. Có gọi `decodeURIComponent` trên `URLSearchParams` hoặc route/query đã được framework decode không?
4. Validation, phân quyền và thao tác cuối có dùng cùng dạng dữ liệu đã canonicalize phù hợp không?
5. Proxy, router và backend có thống nhất về encoded slash, dấu `+`, tham số trùng, Unicode và escape lỗi không?
6. Có vòng lặp decode đến khi không còn thay đổi, hoặc fallback qua nhiều decoder để “sửa” input không?
7. File, URL, query, shell, HTML và template có biện pháp bảo vệ tương ứng tại sink không?
8. Nội dung ngoài đưa vào LLM có luôn giữ mức tin cậy thấp và các lời gọi tool có được authorize độc lập không?
9. Việc xác minh chữ ký có tuân thủ đặc tả raw/canonical bytes không?
10. Có integration test double/triple encoding và kiểm tra side effect khi yêu cầu bị từ chối không?

**Ghi nhớ:** Double encoding nguy hiểm khi các lớp diễn giải cùng dữ liệu khác nhau hoặc giải mã thêm sau bước kiểm tra. Định nghĩa contract, để parser của từng định dạng decode đúng tầng, kiểm tra quyền trên dạng sẽ thực sự được dùng và bảo vệ theo ngữ cảnh tại mỗi injection sink. Không có một hàm “decode hết” hay bộ lọc chuỗi encoded nào thay thế được thiết kế nhất quán đó.
