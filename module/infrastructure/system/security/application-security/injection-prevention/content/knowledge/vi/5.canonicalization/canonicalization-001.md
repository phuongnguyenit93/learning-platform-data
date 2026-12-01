# Canonicalization là gì? Chuẩn hóa biểu diễn trước khi ra quyết định bảo mật

> **Chương:** Canonicalization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Phạm vi:** Cách đưa những biểu diễn khác nhau của cùng một giá trị về dạng nhất quán, các lỗi bảo mật do giải mã/chuẩn hóa khác nhau giữa các tầng, và vai trò của canonicalization trong phòng ngừa SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS và prompt injection.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **canonicalization (đưa về dạng chuẩn/canonical form)** là gì và tại sao một giá trị có thể có nhiều cách biểu diễn.
2. Phân biệt canonicalization với **decoding**, **normalization**, **input validation**, **sanitization** và **output encoding**.
3. Nhận diện rủi ro khi proxy, WAF, framework, ứng dụng và dịch vụ phía sau giải mã/chuẩn hóa theo các cách khác nhau.
4. Thiết kế quy trình diễn giải dữ liệu có chủ đích: parse theo giao thức, áp dụng phép biến đổi cần thiết, validate trên dạng sẽ được sử dụng và phòng vệ ở từng đích tiêu thụ.
5. Đánh giá các trường hợp percent encoding, Unicode, đường dẫn tệp, URL/hostname, HTML entity và chuỗi được mã hóa nhiều lớp.
6. Viết các ca kiểm thử cho đường đi dữ liệu có nhiều biểu diễn mà không dựa vào việc xóa một danh sách ký tự “nguy hiểm”.

## 1. Canonicalization là gì?

**Canonicalization** là quá trình đưa một đối tượng hoặc giá trị có thể được biểu diễn dưới nhiều dạng về **một dạng quy ước nhất quán** để xử lý, lưu trữ, so sánh hoặc đưa ra quyết định. Phép biến đổi nào được xem là đúng phụ thuộc vào *miền dữ liệu* và *quy tắc của ứng dụng*.

Ví dụ, trong một ứng dụng coi tên đăng nhập không phân biệt chữ hoa/chữ thường, `Alice`, `ALICE` và `alice` có thể được quy về một khóa đăng nhập là `alice`. Nhưng nếu đó là mật khẩu hoặc token phân biệt chữ hoa/chữ thường, tự ý chuyển `Alice` thành `alice` sẽ **đổi giá trị** và có thể phá tính đúng đắn hoặc tính toàn vẹn.

Một ví dụ khác liên quan Unicode: ký tự hiển thị là “é” có thể được biểu diễn bằng code point `U+00E9`, hoặc chữ `e` (`U+0065`) kết hợp dấu sắc (`U+0301`). Với chính sách Unicode NFC, cả hai có thể có cùng dạng chuẩn. Điều này hữu ích khi so sánh một số loại tên hoặc nhãn, nhưng không phải mọi chuỗi đều nên được NFC/NFKC một cách tự động.

### Một giá trị có thể đi qua nhiều biểu diễn

| Giá trị/ý nghĩa dự kiến | Biểu diễn có thể gặp | Điều cần xem xét |
|---|---|---|
| Ký tự `/` trong URL | `/` hoặc `%2F` | URL parser hoặc router sẽ giải mã ở tầng nào? Dấu phân cách đường dẫn có được phép xuất hiện trong một segment không? |
| Đường dẫn cha | `../` hoặc `%2e%2e%2f` | Bộ lọc có xem dữ liệu sau khi giải mã giống với tầng truy cập tệp không? |
| Chuỗi chữ có dấu | `\u00E9` hoặc `e\u0301` | Có áp dụng Unicode normalization cho miền dữ liệu này không? |
| Tên đăng nhập | `Alice` / `ALICE` / `alice` | Có chính sách không phân biệt hoa thường không? |
| HTML text | `<` hoặc `&lt;` trong nguồn HTML | Nội dung đang là văn bản, HTML markup hay giá trị đã giải mã? |
| Hostname | `EXAMPLE.COM` và `example.com` | Khi kiểm tra host có dùng parser/chuẩn so sánh hostname thống nhất không? |

Không phải các chuỗi trên luôn tương đương trong mọi ngữ cảnh. Ví dụ `%2F` chỉ có nghĩa đặc biệt khi được diễn giải là phần của một URL; trong một chuỗi văn bản bình thường, nó chỉ là ba ký tự phần trăm, số 2 và chữ F.

## 2. Canonicalization khác những thao tác nào?

Có nhiều thuật ngữ dễ bị dùng thay nhau, nhưng chúng có mục đích khác nhau:

| Hoạt động | Mục đích | Ví dụ | Giới hạn |
|---|---|---|---|
| **Decoding** (giải mã) | Chuyển biểu diễn theo định dạng/giao thức về dữ liệu được biểu thị | Percent-decode `%2F` thành `/` khi parsing URL; giải mã JSON escape `\u0061` thành `a` | Giải mã sai tầng hoặc nhiều lần có thể tạo ra cú pháp bất ngờ. |
| **Normalization** (chuẩn hóa) | Áp dụng quy tắc chuẩn biểu diễn trong một miền | Unicode NFC; chuẩn hóa phân cách trong đường dẫn tùy hệ điều hành | Có thể làm mất khác biệt có ý nghĩa nếu dùng tùy tiện. |
| **Canonicalization** | Chọn một dạng nhất quán cho việc xử lý/so sánh đối tượng | Lưu khóa username ở dạng lowercase ASCII theo policy | Chỉ có ý nghĩa khi định nghĩa rõ thế nào là “cùng một giá trị”. |
| **Validation** (kiểm tra tính hợp lệ) | Xác định dữ liệu có đáp ứng hợp đồng/miền giá trị hay không | ID hợp lệ; số lượng 1–20; path thuộc thư mục được phép | Không thay thế phòng vệ ở SQL, shell, HTML hoặc template. |
| **Sanitization** (làm sạch theo chính sách) | Loại bỏ/biến đổi thành phần không được cho phép ở một định dạng cụ thể | Sanitize HTML khi cho phép người dùng soạn một tập thẻ giới hạn | Sanitizer phải đúng ngữ cảnh; làm sạch tổng quát không bảo đảm an toàn. |
| **Output encoding** (mã hóa đầu ra) | Biểu diễn dữ liệu sao cho không bị hiểu thành cú pháp tại nơi xuất | HTML-escape dữ liệu khi đưa vào HTML text | Phải làm theo **đích xuất**; HTML escape không thay SQL parameterization. |

Một phép biến đổi như `toLowerCase()` có thể thuộc chính sách canonicalization của *username*, nhưng không phù hợp với mật khẩu, mã xác thực, chữ ký, hash, opaque identifier hoặc nội dung người dùng cần giữ nguyên. Việc **định nghĩa dạng chuẩn** phải dựa trên chức năng của field, không dựa trên mong muốn “biến mọi input thành an toàn”.

## 3. Vì sao canonicalization có liên quan đến injection?

Nhiều ứng dụng có chuỗi xử lý gồm gateway/WAF, reverse proxy, framework, middleware, logic nghiệp vụ và driver hoặc dịch vụ khác. Mỗi tầng có thể đọc và chuyển đổi dữ liệu khác nhau.

```mermaid
flowchart LR
    A["Request gốc<br/>%2e%2e%2f"] --> B["Proxy / WAF<br/>kiểm tra dữ liệu"]
    B --> C["Router / framework<br/>giải mã URL"]
    C --> D["Ứng dụng<br/>validate / xử lý"]
    D --> E["File API hoặc<br/>dịch vụ downstream"]
    E --> F["Tác động lên tài nguyên"]
```

Nếu bộ lọc an ninh kiểm tra chuỗi **trước giải mã**, còn ứng dụng bên dưới sử dụng chuỗi **sau giải mã**, hai tầng có thể quyết định khác nhau về cùng request. Kẻ tấn công có thể lợi dụng khoảng cách đó để vượt qua kiểm tra. Đây là lỗi **canonicalization mismatch** (không thống nhất cách biểu diễn giữa các tầng).

### 3.1. Kiểm tra đường dẫn trước khi percent-decode

Giả sử một endpoint tải tài liệu nhận tên file từ URL. Code giả nguy hiểm:

```ts
const rawPath = req.query.file as string;

if (rawPath.includes("../")) {
  throw new Error("Forbidden");
}

// Một hàm khác lại giải mã sau khi kiểm tra.
const decoded = decodeURIComponent(rawPath);
return readFileFromStorage(decoded);
```

Input minh họa `%2e%2e%2f` có thể biến thành `../` sau percent-decoding. Kiểm tra chuỗi trước khi giải mã có thể bỏ qua một cấu trúc đường dẫn chỉ xuất hiện ở bước sử dụng. Trong framework thực tế, tham số query có thể **đã được percent-decode** trước khi tới code route; ví dụ trên minh họa bất đồng giữa các tầng, không hàm ý mọi framework đều trả chuỗi thô.

Cách xử lý tốt hơn là tránh để người dùng tự chọn đường dẫn hệ thống: client gửi ID tài liệu, server tra bản ghi và xác minh quyền. Nếu buộc phải xử lý tên/path do người dùng gửi, cần parse/giải mã theo **một hợp đồng nhất quán**, kiểm tra dạng path được hệ thống tệp thực sự sử dụng và ràng buộc tài nguyên trong thư mục được phép.

### 3.2. Double decoding: một lần hay hai lần?

Xét một chuỗi URL được mã hóa hai lớp:

```text
%252e%252e%252f  --giải mã một lần-->  %2e%2e%2f
%2e%2e%2f       --giải mã lần nữa-->  ../
```

Nếu tầng bảo mật giải mã một lần còn tầng sử dụng lại giải mã thêm lần nữa, dấu `../` có thể chỉ xuất hiện sau khi vượt qua kiểm tra. Cách phòng vệ **không phải** là giải mã đệ quy tất cả input cho đến khi “không còn thay đổi”: điều đó có thể biến dữ liệu hợp lệ thành một giá trị khác, gây lỗi logic và mở rộng bề mặt tấn công.

Thay vào đó, hãy:

1. Xác định rõ **tầng nào chịu trách nhiệm giải mã** từng dạng dữ liệu.
2. Không tự gọi hàm decode lần nữa lên giá trị mà framework đã giải mã, trừ khi giao thức của field yêu cầu thêm một lớp encoding.
3. Nếu hợp đồng không cho phép dữ liệu encoded lồng nhau, từ chối dạng nhập mơ hồ theo chính sách đã định.
4. Validate trên giá trị cuối **được chính nghiệp vụ sử dụng**, không chỉ trên chuỗi trung gian.
5. Khi truyền sang dịch vụ khác, thống nhất hợp đồng dữ liệu để dịch vụ đó không tự diễn giải thêm một lớp khác ngoài dự kiến.

### 3.3. Chuẩn hóa Unicode và các chuỗi trông giống nhau

Unicode có các chuẩn như **NFC, NFD, NFKC và NFKD**:

- **NFC/NFD** áp dụng tương đương canonical; NFC thường chọn dạng ghép code point khi có thể, còn NFD thường tách các thành phần. Đây là khác biệt biểu diễn, không phải quy tắc kiểm tra ký tự an toàn.
- **NFKC/NFKD** áp dụng thêm tương đương compatibility: một số ký tự có thể được thay bằng dạng khác để thống nhất việc so sánh, nhưng thay đổi có thể ảnh hưởng ý nghĩa hoặc cách trình bày gốc.
- **Case folding** phục vụ so sánh không phân biệt hoa/thường theo một chính sách nhất định; `toLowerCase()` trong từng ngôn ngữ lập trình không tự động tương đương thuật toán Unicode case folding đầy đủ.
- **Confusable characters** là các ký tự trông giống nhau nhưng không nhất thiết có cùng dạng chuẩn Unicode. NFC/NFKC không giải quyết mọi nguy cơ tên giả mạo (homograph).

Ví dụ JavaScript:

```js
const composed = "\u00E9";          // é dưới dạng một code point
const decomposed = "e\u0301";       // e kết hợp dấu sắc

console.log(composed === decomposed);                  // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));              // true
```

Nếu ứng dụng xác định username theo một khóa canonical, hãy áp dụng cùng chính sách ở đăng ký, đăng nhập, tìm kiếm, kiểm tra trùng và ràng buộc uniqueness trong database. Không dùng chuẩn hóa Unicode như một bộ lọc “chặn injection”, và không áp dụng NFKC cho những field cần giữ nguyên ký tự.

## 4. Không có một thuật toán canonicalization dùng được cho mọi field

Cách chuẩn hóa đúng phụ thuộc vào ý nghĩa dữ liệu:

| Miền dữ liệu | Chính sách có thể phù hợp | Điều không nên giả định |
|---|---|---|
| Username/định danh đăng nhập do ứng dụng tạo | Chỉ cho phép bộ ký tự nhất định; NFC/case policy có chủ đích; một khóa duy nhất trong DB | Không dùng chính sách của username để biến đổi password hoặc token. |
| Tên hiển thị/bình luận | Giữ nguyên nội dung cần thiết; NFC nếu sản phẩm có lý do so sánh | Không xóa hàng loạt dấu nháy, dấu ngoặc hoặc ký tự HTML chỉ vì “chống SQL/XSS”. |
| Email | Parse và validate theo hợp đồng; chính sách riêng cho domain và địa chỉ trong sản phẩm | Không mặc định toàn bộ local-part của mọi email đều không phân biệt hoa/thường. |
| URL ngoài | Dùng URL parser chuẩn; kiểm tra protocol, hostname, port, quyền truy cập/redirect | Chuẩn hóa URL không tự bảo vệ khỏi SSRF hoặc redirect độc hại. |
| Path hệ thống | Dùng quy tắc path của OS, xử lý symlink và kiểm tra thư mục gốc thực | Không dựa vào `startsWith(root)` dạng chuỗi đơn thuần. |
| Dữ liệu ký số hoặc opaque token | Giữ nguyên byte/biểu diễn theo giao thức ký số; chỉ canonicalize theo chính đặc tả đó nếu có | Không trim, lowercase, Unicode-normalize hoặc serialize lại tùy ý trước khi verify. |
| Đầu vào số/đơn vị | Parse định dạng chấp nhận; đưa về kiểu số và đơn vị được quy định | Không tự suy đoán dấu thập phân, locale hoặc đơn vị. |
| Nội dung HTML | Quyết định text hay HTML được phép; sanitize/escape theo ngữ cảnh output | Giải mã entity rồi đưa vào HTML không bảo đảm an toàn. |

Canonicalization tốt giúp **nhiều biểu diễn được đối xử nhất quán theo đúng quy tắc**. Canonicalization sai có thể làm mất tính toàn vẹn dữ liệu, gây lỗi xác thực, tạo xung đột khóa, hoặc khiến hệ thống kiểm tra một giá trị nhưng sử dụng giá trị khác.

## 5. Thiết kế pipeline xử lý dữ liệu an toàn

Một quy trình tổng quát với field đầu vào không tin cậy:

```mermaid
flowchart TD
    S[Byte từ client / nguồn ngoài] --> B[Giới hạn kích thước, phương thức, media type]
    B --> P[Parse theo giao thức ở tầng xác định]
    P --> C[Canonicalize field khi hợp đồng yêu cầu]
    C --> V[Validate cấu trúc và ngữ nghĩa trên giá trị sẽ dùng]
    V --> A[Kiểm tra danh tính và quyền trên tài nguyên]
    A --> U[Logic nghiệp vụ]
    U --> D{Đưa dữ liệu vào đâu?}
    D -->|SQL / NoSQL| Q[Tham số hóa / cấu trúc query do server tạo]
    D -->|HTML / template| H[Render text, escape hoặc sanitize theo context]
    D -->|Shell / file / LDAP / XPath| O[API và kiểm soát cấu trúc theo từng sink]
    D -->|LLM / tool| M[Phân tách dữ liệu, giới hạn quyền]
```

Lưu ý: mô hình trên thể hiện trách nhiệm, không bắt buộc mọi endpoint phải chạy middleware theo đúng thứ tự minh họa. Ví dụ, xác thực có thể diễn ra trước parse body để giới hạn tài nguyên đối với client chưa đăng nhập.

Các quyết định quan trọng:

**Một chủ sở hữu cho mỗi bước diễn giải.** Trước khi gọi `decodeURIComponent`, cần biết router đã percent-decode chưa. Trước khi `JSON.parse`, cần biết body parser đã tạo object chưa. Chỉ canonicalize field khi hợp đồng cần.

**Kiểm tra trên dữ liệu được dùng thực sự.** Nếu ứng dụng dùng path đã được resolve, kiểm tra phải xét path sau resolve, không chỉ path raw. Nếu username sẽ được lưu ở dạng lowercase ASCII, uniqueness phải dựa vào khóa đó.

**Không để downstream âm thầm đổi nghĩa giá trị.** Phần mềm khác, DB collation, OS path API hoặc proxy có thể áp dụng chính sách riêng. Phải hiểu các chính sách có thể ảnh hưởng đến so sánh và phân quyền.

**Canonicalization không tự “gỡ độc” cú pháp.** Dữ liệu sau normalize vẫn không đáng tin cậy: SQL cần tham số hóa; HTML cần output encoding; OS command cần API không qua shell; XSS, LDAP, XPath, template và prompt injection cần phòng vệ đúng ngữ cảnh.

## 6. Ví dụ: canonical username trong API

Giả sử sản phẩm quy định **ID đăng nhập chỉ gồm chữ cái ASCII, chữ số và dấu gạch dưới**, độ dài 3–30 ký tự, **không phân biệt hoa/thường**. Đây là chính sách cụ thể, nên ta có thể định nghĩa một khóa canonical nhất quán.

```ts
import { z } from "zod";

const rawBodySchema = z.object({
  username: z.string(),
  displayName: z.string(),
}).strict();

const usernameKeySchema = z.string()
  .min(3)
  .max(30)
  .regex(/^[a-z0-9_]+$/);

const displayNameSchema = z.string()
  .trim()
  .min(1)
  .max(120);

function validateRegisterBody(body: unknown) {
  const raw = rawBodySchema.parse(body);

  // Quy tắc ứng dụng: username phân biệt bằng khóa ASCII lowercase.
  // Không áp dụng quy tắc này cho mật khẩu, token hay displayName.
  const usernameKey = usernameKeySchema.parse(
    raw.username.toLowerCase()
  );

  const displayName = displayNameSchema.parse(raw.displayName);

  return { usernameKey, displayName };
}
```

Kết quả mong đợi:

| username nhận vào | usernameKey | Kết quả |
|---|---|---|
| `Alice_01` | `alice_01` | Hợp lệ |
| `ALICE_01` | `alice_01` | Cùng khóa; không tạo tài khoản thứ hai trùng tên |
| `a` | — | Không hợp lệ: ngắn hơn 3 ký tự |
| `alice admin` | — | Không hợp lệ: có khoảng trắng |
| `a/b` | — | Không hợp lệ theo allowlist |
| `éloise` | — | Không hợp lệ vì chính sách chỉ chấp nhận ASCII |

Ví dụ này không yêu cầu Unicode normalization vì policy **chỉ chấp nhận ASCII** sau biến đổi lowercase. Nếu sản phẩm hỗ trợ username Unicode, cần thiết kế chính sách NFC/case folding, confusables và uniqueness riêng trước khi triển khai. **Giữ một unique constraint trên cột `username_key` trong database** để ngăn hai request đồng thời tạo trùng khóa, ngoài việc kiểm tra ở tầng ứng dụng.

Một điểm dễ sai: `displayName` có thể chứa dấu nháy hoặc ký tự `<`, `>` hoàn toàn hợp lệ theo quy định sản phẩm. Chuỗi này phải được lưu bằng truy vấn tham số hóa, rồi escape/render đúng ngữ cảnh khi hiển thị. Không đưa `displayName` qua quy tắc canonicalization của `usernameKey`.

## 7. Ví dụ: đường dẫn file và kiểm tra thư mục gốc

Đường dẫn là nơi canonicalization có hệ quả bảo mật trực tiếp. `a/../b`, đường dẫn tương đối, đường dẫn tuyệt đối và symlink có thể trỏ tới những vị trí khác với hình thức chuỗi ban đầu.

Một lỗi thường thấy:

```ts
// KHÔNG đủ an toàn: tiền tố chuỗi có thể trùng một cách đánh lừa.
if (candidatePath.startsWith("/srv/files")) {
  // Ví dụ /srv/files-backup cũng bắt đầu bằng /srv/files.
}
```

Với hệ thống cho phép đọc **tệp đã tồn tại** dưới một thư mục cố định, có thể dùng cả đường dẫn thực và quan hệ thư mục. Ví dụ Node.js trên hệ điều hành kiểu Unix:

```ts
import path from "node:path";
import { realpath } from "node:fs/promises";

const STORAGE_ROOT = "/srv/app/attachments";

async function resolveExistingAttachment(userPath: string) {
  if (userPath.includes("\0")) {
    throw new Error("Invalid file path");
  }

  const root = await realpath(STORAGE_ROOT);
  const candidate = path.resolve(root, userPath);

  // Xử lý cả symbolic link của target đang tồn tại.
  const resolved = await realpath(candidate);
  const relative = path.relative(root, resolved);

  const escapesRoot =
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesRoot) {
    throw new Error("File is outside allowed storage");
  }

  return resolved;
}
```

Điều cần hiểu:

- `path.resolve` xử lý `.` và `..` theo cách hệ điều hành hiểu, còn `realpath` giải quyết symlink của đường dẫn tồn tại.
- `path.relative` giúp kiểm tra quan hệ thư mục theo ranh giới của segment; khác với `startsWith(root)` thuần chuỗi.
- Đoạn mã chỉ minh họa kiểm tra **tại thời điểm resolve**. Nếu attacker có thể thay symlink hoặc cấu trúc thư mục giữa kiểm tra và mở file, vẫn có thể xảy ra **TOCTOU race** (time-of-check/time-of-use). Cần quyền hệ thống tệp phù hợp, tránh vùng chứa bị ghi bởi bên không tin cậy hoặc dùng API mở tệp theo directory handle / no-follow tương ứng nền tảng.
- Đoạn mã chưa thực hiện xác thực người dùng hoặc phân quyền trên attachment. Kiểm tra “nằm trong thư mục” không có nghĩa người gọi được đọc file.
- Đường dẫn đến từ URL có thể đã được percent-decode ở router. Tránh decode lần nữa. Trên Windows, các quy tắc separator, drive letter, UNC và tên thiết bị khác với POSIX.

**Thiết kế được ưu tiên cho ứng dụng:** client gửi ID tài liệu; server kiểm tra quyền với bản ghi rồi ánh xạ ID đó tới một đường dẫn do server quản lý. Điều này giảm nhu cầu cho người dùng điều khiển path tùy ý.

## 8. Canonicalization URL và giới hạn truy cập tài nguyên

Khi ứng dụng nhận URL từ client, so sánh hostname bằng cách tìm substring là nguy hiểm:

```ts
// KHÔNG an toàn: host giả hoặc userinfo có thể khiến chuỗi chứa
// tên domain được tin cậy nhưng thực chất trỏ tới nơi khác.
if (inputUrl.includes("trusted.example")) {
  // Cho phép truy xuất!
}
```

Ví dụ `https://trusted.example@other.example/resource` có hostname thực là `other.example`; phần `trusted.example` đứng trước `@` là **userinfo**.

Nên dùng parser chuẩn và kiểm tra các thành phần đã parse:

```ts
function parseAllowedUrl(value: string): URL {
  const url = new URL(value);

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }

  if (url.username || url.password) {
    throw new Error("Userinfo is not allowed");
  }

  const allowedHosts = new Set(["files.trusted.example"]);
  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Host is not allowed");
  }

  if (url.port && url.port !== "443") {
    throw new Error("Port is not allowed");
  }

  return url;
}
```

Parser URL giúp có một cách hiểu nhất quán về protocol, hostname, userinfo, port và path. Nhưng nếu backend **thực sự gửi HTTP request tới URL này**, phòng SSRF còn cần kiểm tra DNS/IP đích, mạng riêng/nội bộ/metadata, chuyển hướng, DNS rebinding và chính sách egress phù hợp. Các check đó độc lập với canonicalization. Bộ parser URL có thể tự chuẩn hóa một số thành phần như hostname và default port; test phải bám hành vi thư viện thực tế thay vì so sánh chuỗi tự viết.

## 9. Các tình huống injection liên quan đến nhiều lớp biểu diễn

### 9.1. HTML entities và XSS

Giả sử văn bản người dùng có ký tự `<` hoặc nguồn HTML chứa `&lt;`. Một công cụ HTML parser có thể giải entity theo ngữ cảnh HTML. Nếu ứng dụng giải entity thủ công rồi đưa kết quả vào `innerHTML`, dữ liệu ban đầu chỉ là text có thể bị diễn giải như markup.

```js
// Không an toàn nếu dữ liệu chưa tin cậy.
element.innerHTML = userContent;

// An toàn khi yêu cầu chỉ hiển thị văn bản.
element.textContent = userContent;
```

Khi sản phẩm cho phép một tập HTML, dùng HTML sanitizer được duy trì phù hợp với **ngữ cảnh đó**, và không thêm các lớp decode sau sanitize làm thay đổi ý nghĩa của kết quả. Content Security Policy có thể hỗ trợ giảm tác động XSS, nhưng không thay cơ chế render an toàn.

### 9.2. SQL và NoSQL

Canonicalization tên hoặc bộ lọc **không phải** cách chống SQL injection. Đầu vào `O'Neil` là tên hợp lệ, dù chứa dấu nháy. SQL an toàn nhờ bind tham số:

```ts
await db.query(
  "SELECT id FROM customers WHERE display_name = $1",
  [validatedName]
);
```

Với NoSQL, không truyền raw body làm object filter/update có quyền quyết định toán tử:

```js
// Có thể nguy hiểm nếu client đưa object chứa toán tử đặc biệt.
await users.findOne(req.body);

// Dựng cấu trúc truy vấn trong code sau khi validate đúng kiểu.
await users.findOne({ email: parsed.email });
```

Dữ liệu đã normalize vẫn phải đáp ứng schema. Đối với tên cột, hướng sort hay identifier SQL không thể bind như giá trị trong nhiều driver, hãy ánh xạ từ các lựa chọn client sang **allowlist cố định**.

### 9.3. OS command, LDAP, XPath và template

Sau canonicalization, chuỗi vẫn có thể chứa ký tự có ý nghĩa trong shell, LDAP, XPath hoặc template. Nếu dùng trực tiếp dữ liệu để tạo một lệnh hoặc biểu thức, lỗi injection vẫn tồn tại.

- **OS command:** ưu tiên thư viện; nếu cần chạy executable, tránh shell và truyền argument tách biệt; chú ý chương trình có thể hiểu một argument như option.
- **LDAP/XPath:** sử dụng API tham số hóa hoặc cơ chế escape đúng loại biểu thức khi không có tham số hóa; không lấy HTML escaping làm biện pháp thay thế.
- **Template injection:** sử dụng template do ứng dụng kiểm soát, truyền nội dung user như dữ liệu; không compile chuỗi do client gửi thành template source.

### 9.4. Prompt injection

Một hệ thống AI có thể nhận dữ liệu từ tài liệu, webpage, email hoặc request body. Biến đổi Unicode, decode hay chuẩn hóa khoảng trắng có thể hỗ trợ **việc xử lý định dạng** theo hợp đồng, nhưng không biến văn bản đó thành chỉ thị đáng tin. Nội dung không tin cậy vẫn có thể chứa yêu cầu trái với chính sách hệ thống.

Cần giữ sự phân biệt nguồn dữ liệu/chỉ thị, giới hạn quyền của tool, kiểm tra tham số trước khi thực hiện hành động, và xác nhận các hành động nhạy cảm phù hợp. Việc canonicalize hay xóa từ khóa riêng lẻ không đủ phòng prompt injection.

## 10. Chỗ dễ mắc lỗi khi triển khai

### 10.1. Canonicalize quá sớm hoặc sai nơi

Áp dụng `trim()` lên token ký số, lowercase mật khẩu hoặc chuyển đổi Unicode không theo giao thức có thể làm mất khả năng xác minh đúng. Với webhook có chữ ký, đôi khi phải kiểm tra chữ ký trên **raw bytes** trước khi parse hoặc serialize lại; tuân theo đặc tả ký số của nhà cung cấp.

### 10.2. So sánh một giá trị rồi dùng giá trị khác

Một lớp lọc kiểm tra `rawInput`, trong khi logic truy cập dùng `decode(rawInput)`. Hoặc kiểm tra quyền với document ID dạng A, nhưng resolver dùng ID dạng B sau normalization. Để tránh, hãy đưa ra quyết định trên **cùng đối tượng đã diễn giải** mà thao tác cuối sử dụng.

### 10.3. Normalization collision

Hai đầu vào khác nhau có thể cùng trở thành một khóa canonical. Điều này có thể là mong muốn với username không phân biệt hoa/thường, nhưng cần kiểm tra trùng và ràng buộc unique ở DB. Không âm thầm ghi đè dữ liệu hiện có hoặc cho phép hai tài khoản sở hữu cùng khóa sau chuẩn hóa.

### 10.4. Dùng `decodeURIComponent` nhiều lần theo phản xạ

Nếu router đã decode query/path parameter thì decode lần nữa là không đúng hợp đồng. Nếu URL có phần trăm không hợp lệ, một số decoder sẽ ném lỗi; cần xử lý như input sai thay vì cho exception lộ stack trace.

### 10.5. Phụ thuộc một bộ lọc ký tự

Cấm `'`, `<`, `/` hoặc từ khóa `SELECT` không xử lý được cấu trúc ngữ cảnh, có thể làm mất dữ liệu hợp lệ và tạo cảm giác an toàn giả. Xác định mục đích field và dùng cơ chế bảo vệ đúng sink.

### 10.6. Khác biệt giữa hệ điều hành và các thư viện

`path` trên Linux/Windows, URL parsers, proxy và DB collation có thể diễn giải dấu phân cách, chữ hoa/thường, Unicode và đường dẫn theo cách khác nhau. Hãy test trên đúng platform triển khai và các đường đi qua nhiều service; không giả định một phép `replace` trong code áp dụng giống nhau ở mọi môi trường.

## 11. Kiểm thử canonicalization

Kiểm thử phải bao gồm **các biểu diễn tương đương, gần giống, không tương đương** và các trường hợp lỗi cú pháp. Quan sát cả phản hồi lẫn tài nguyên thực tế được truy cập.

| Trường hợp kiểm thử | Ví dụ | Kỳ vọng |
|---|---|---|
| Unicode canonical equivalence | `\u00E9` và `e\u0301` | Field có chính sách NFC: cùng dạng chuẩn; field giữ nguyên byte: không tự biến đổi. |
| Chữ hoa/thường username | `Alice` và `ALICE` | Nếu quy định không phân biệt: cùng khóa, unique constraint ngăn đăng ký trùng. |
| Unicode không thuộc allowlist | Username ASCII nhận `é` hoặc ký tự giống ASCII | Từ chối theo chính sách; không nhầm với username hợp lệ. |
| Percent-encoded separator | `%2F`, `%2e%2e%2f` | Router và business logic dùng quy ước decode nhất quán; không truy cập ra ngoài thư mục/quyền. |
| Double encoding | `%252e%252e%252f` | Không bị tự decode nhiều lần ngoài hợp đồng; không vượt validation. |
| URL userinfo | `https://trusted.example@other.example` | Host được xác định bằng URL parser; không cho qua allowlist vì substring. |
| Đường dẫn gần giống prefix | `/srv/files-backup` khi root là `/srv/files` | Kiểm tra quan hệ thư mục, không chỉ tiền tố chuỗi. |
| Symlink trong thư mục | Link trong root trỏ ra ngoài | Resolve đường dẫn thực và từ chối truy cập ngoài phạm vi. |
| HTML entity | Chuỗi chứa `&lt;`, `<` | Render đúng text/HTML policy; không thực thi script ngoài ý muốn. |
| Dấu nháy trong giá trị hợp lệ | `O'Neil` | Không làm thay đổi SQL nhờ bind tham số; dữ liệu không bị cắt bỏ tùy tiện. |
| Token nhạy cảm | Token có ký tự hoa/thường và khoảng trắng có ý nghĩa | Giữ nguyên và xác minh theo đặc tả, không tự trim/lowercase. |
| Đầu vào lỗi encoding | Percent-escape sai, byte UTF-8 lỗi | Trả lỗi có kiểm soát; không có trạng thái xử lý mơ hồ. |
| Khác biệt gateway/app | Một chuỗi qua proxy, router, middleware | Các tầng thống nhất cách parse; kiểm tra thực thi trên giá trị được dùng cuối cùng. |

Một quy trình kiểm thử hữu ích:

1. Ghi rõ **dạng raw**, dạng sau parser, dạng canonical (nếu có) và giá trị cuối đi vào thao tác. Dùng log test có kiểm soát, không lộ token hoặc dữ liệu nhạy cảm.
2. Viết test tại ranh giới HTTP thực thay vì chỉ unit test một hàm normalize; kiểm tra cách framework và proxy xử lý encoding.
3. Với ứng dụng có nhiều service, test dữ liệu qua cả đường đi thực tế và thử những biến thể encoding được hợp đồng hỗ trợ.
4. Kiểm tra side effect: file thực sự được đọc, bản ghi được thay đổi, resource được cấp quyền, hoặc nội dung được render.
5. Với dữ liệu có tính duy nhất, kiểm tra tạo tài khoản/trùng khóa đồng thời và các trường hợp một khóa canonical có nhiều đầu vào.

## 12. Bài tập tình huống

Một dịch vụ lưu trữ tài liệu có endpoint:

```http
GET /download?file=%252e%252e%252fsecrets.txt HTTP/1.1
Host: files.example
```

Pipeline giả định:

- Gateway percent-decode một lần rồi kiểm tra chuỗi xem có `../` không.
- Ứng dụng lấy giá trị gateway chuyển tiếp, gọi `decodeURIComponent` lần nữa.
- Ứng dụng nối kết quả với đường dẫn lưu trữ mà không kiểm tra đường dẫn thực và quyền truy cập.

**Câu hỏi:**

1. Chuỗi `file` có giá trị gì sau bước decode đầu tiên? Sau bước thứ hai?
2. Vì sao gateway có thể bỏ qua chuỗi `../` nhưng ứng dụng vẫn dùng đường dẫn cha?
3. Nếu đổi gateway sang decode lặp đến khi không đổi nữa, điều đó có đủ giải quyết vấn đề?
4. Thiết kế nào giúp hạn chế lỗi tốt hơn nếu client chỉ cần tải tệp được cấp quyền?
5. Sau khi kiểm tra path đã nằm trong thư mục, còn những rủi ro nào?

**Gợi ý đáp án:** sau một lần decode là `%2e%2e%2fsecrets.txt`, sau hai lần là `../secrets.txt`. Sự khác biệt giữa các tầng khiến validation được thực hiện trên một biểu diễn khác với biểu diễn được sử dụng. Đổi sang decode lặp không phải giải pháp tổng quát; hệ thống nên có hợp đồng decode nhất quán, dùng document ID do server ánh xạ tới tài nguyên, kiểm tra quyền theo ID và dùng API đường dẫn an toàn nếu thật sự cần path. Sau kiểm tra path vẫn có rủi ro symlink/TOCTOU, quyền truy cập trái phép và cách lưu trữ cấu hình sai.

## 13. Checklist thiết kế và review

- [ ] Đã xác định **dạng chuẩn theo từng field** và lý do cần canonicalization.
- [ ] Đã phân biệt byte raw, giá trị parser trả về và giá trị được nghiệp vụ thực sự dùng.
- [ ] Mỗi lớp decode/normalization có chủ sở hữu; không decode lặp ngoài hợp đồng.
- [ ] Validation diễn ra trên dạng được sử dụng; các tầng proxy, WAF, framework và service có quy ước nhất quán.
- [ ] Không thay đổi mật khẩu, token, chữ ký hoặc opaque ID bằng normalization tùy tiện.
- [ ] Có chính sách rõ cho Unicode/case folding/uniqueness khi so sánh định danh.
- [ ] Đường dẫn/URL được parse bằng thư viện chuẩn, kiểm tra đúng tài nguyên đích và quyền truy cập.
- [ ] Các trường hợp encoded, double-encoded, Unicode, symlink, URL userinfo và input lỗi được kiểm thử.
- [ ] Không dùng canonicalization như phương pháp duy nhất chống SQL/NoSQL, shell, LDAP/XPath, template, XSS hay prompt injection.
- [ ] Áp dụng parameterization, output encoding và các biện pháp bảo vệ sink tương ứng.

## Ghi nhớ

**Canonicalization giải quyết vấn đề “cùng một giá trị được biểu diễn như thế nào?”** Nó giúp so sánh và kiểm tra nhất quán khi được định nghĩa theo đúng miền dữ liệu. Trong bảo mật ứng dụng, điểm nguy hiểm xuất hiện khi một tầng kiểm tra biểu diễn A nhưng tầng sử dụng lại diễn giải thành B. Phòng chống injection cần kết hợp **diễn giải nhất quán → validation đúng hợp đồng → xác thực/phân quyền → sử dụng dữ liệu bằng API và encoding an toàn theo ngữ cảnh**. Canonicalization làm rõ dữ liệu; nó không tự biến dữ liệu không tin cậy thành lệnh hoặc truy vấn an toàn.
