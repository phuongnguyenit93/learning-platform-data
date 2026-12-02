# Unicode normalization: chuẩn hóa chuỗi trước khi kiểm tra và xử lý dữ liệu

## 1. Vấn đề cần giải quyết

Trong ứng dụng, hai chuỗi **trông giống nhau** không nhất thiết chứa cùng một dãy mã Unicode. Ví dụ, ký tự `é` có thể biểu diễn bằng một code point `U+00E9` hoặc bằng chữ `e` (`U+0065`) theo sau là dấu sắc kết hợp (`U+0301`). Nếu tầng đăng ký, đăng nhập, database, cache và bộ kiểm tra đầu vào so sánh các biểu diễn đó theo những cách khác nhau, ứng dụng có thể gặp lỗi nhận diện tài khoản, trùng lặp định danh, kiểm tra chính sách không nhất quán hoặc bỏ sót dữ liệu nguy hiểm.

**Unicode normalization** là quá trình đưa một chuỗi Unicode về một trong các dạng chuẩn được xác định, nhằm tạo ra biểu diễn ổn định cho các chuỗi tương đương theo loại chuẩn hóa được chọn. Nó thuộc nhóm kỹ thuật **canonicalization**: thống nhất cách biểu diễn dữ liệu trước khi so sánh, kiểm tra hoặc sử dụng theo hợp đồng của ứng dụng.

Trong mô-đun **Injection Prevention**, chuẩn hóa Unicode đặc biệt quan trọng khi dữ liệu không tin cậy được dùng trong SQL/NoSQL, OS command, LDAP, XPath, template, HTML/JavaScript hoặc prompt cho mô hình ngôn ngữ. **Chuẩn hóa không tự loại bỏ injection**. Nó làm rõ giá trị cần kiểm tra; kỹ thuật chống injection thực sự vẫn phải áp dụng ở đúng sink, ví dụ prepared statement, allowlist cấu trúc, output encoding và phân quyền công cụ.

Sau bài này, người học có thể phân biệt NFC/NFD/NFKC/NFKD, thiết kế thứ tự decode–normalize–validate hợp lý, nhận diện nguy cơ biến đổi chuỗi sau kiểm tra, lựa chọn chính sách cho định danh và văn bản hiển thị, và kiểm thử các trường hợp Unicode tương đương hoặc dễ gây nhầm lẫn.

## 2. Bốn dạng chuẩn hóa Unicode

Unicode định nghĩa hai khái niệm tương đương quan trọng:

- **Canonical equivalence (tương đương chuẩn tắc):** hai dãy code point được xem là biểu diễn cùng một nội dung văn bản theo quy tắc Unicode, ví dụ `é` và `e` cộng dấu sắc kết hợp.
- **Compatibility equivalence (tương đương tương thích):** có thể thêm các ký tự mang hình thức hoặc vai trò khác nhau nhưng cùng biểu diễn nền tảng theo quy tắc tương thích, ví dụ chữ Latin dạng fullwidth và chữ Latin thông thường. Đây là quan hệ rộng hơn, và có thể làm mất khác biệt có ý nghĩa trong một số nghiệp vụ.

| Dạng | Tên tiếng Anh | Tác dụng chính | Cân nhắc bảo mật |
| --- | --- | --- | --- |
| **NFC** | Normalization Form C | Canonical decomposition rồi canonical composition; đưa nhiều ký tự có dấu về dạng ghép khi có thể. | Thường phù hợp với văn bản người dùng khi muốn đồng nhất tương đương chuẩn tắc, nhưng không loại bỏ mọi ký tự dễ nhầm lẫn. |
| **NFD** | Normalization Form D | Canonical decomposition; tách ký tự thành các thành phần tương đương chuẩn tắc. | Hữu ích khi quy trình cần thành phần tách rời; độ dài code point có thể tăng. |
| **NFKC** | Normalization Form KC | Compatibility decomposition rồi canonical composition; có thể gộp các biến thể hình thức về ký tự thông thường. | Có thể tạo va chạm giữa những giá trị ban đầu khác nhau; phải là quyết định rõ ràng của hợp đồng dữ liệu. |
| **NFKD** | Normalization Form KD | Compatibility decomposition; giữ các thành phần ở dạng tách. | Có thể thay đổi biểu diễn nhiều hơn NFC/NFD; cần thận trọng với tên, định danh, tìm kiếm và nội dung cần bảo toàn. |

Ví dụ JavaScript/TypeScript (chuỗi Unicode là dữ liệu, không phải byte tùy ý):

```ts
const composed = "\u00E9";           // é: U+00E9
const decomposed = "e\u0301";         // e + combining acute accent

console.log(composed === decomposed);               // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));            // true
console.log(composed.normalize("NFD") ===
            decomposed.normalize("NFD"));            // true

const fullwidthA = "\uFF21";           // Ａ: FULLWIDTH LATIN CAPITAL LETTER A
console.log(fullwidthA.normalize("NFC") === "A");     // false
console.log(fullwidthA.normalize("NFKC") === "A");    // true

console.log("\u2460".normalize("NFKC"));             // "1": ① -> 1
```

Một dạng chuẩn hóa thường **idempotent**: chuẩn hóa một chuỗi đã ở đúng dạng sẽ không tiếp tục làm thay đổi nó khi dùng cùng dạng và cùng cách triển khai. Ví dụ `x.normalize("NFC").normalize("NFC")` có cùng kết quả với `x.normalize("NFC")`. Tuy nhiên, điều đó không cho phép ứng dụng tùy ý thực hiện các kiểu biến đổi **khác nhau** ở nhiều tầng.

### Không nhầm “trông giống” với “tương đương Unicode”

Hai ký tự có hình dáng gần như nhau nhưng thuộc hệ chữ khác nhau có thể **không được** NFC hoặc NFKC đưa về một giá trị. Ví dụ ký tự `a` Latin và ký tự `а` Cyrillic có thể nhìn gần giống nhau, nhưng có code point khác và vẫn khác nhau sau chuẩn hóa Unicode thông thường.

Đây là nhóm vấn đề **visual confusables/homoglyphs**, không được giải quyết chỉ bằng `normalize()`. Với tên miền quốc tế, identifier hoặc nhãn hiển thị có nguy cơ giả mạo, cần chính sách ký tự, phát hiện confusable và tiêu chuẩn chuyên biệt cho từng loại dữ liệu. Không tự áp dụng NFKC như bộ lọc chống giả mạo toàn diện.

## 3. Chuẩn hóa khác gì decoding, encoding và case folding?

Các phép biến đổi dưới đây giải quyết các vấn đề khác nhau:

| Thao tác | Ví dụ | Mục đích |
| --- | --- | --- |
| **Character decoding** | Đọc byte UTF-8 thành chuỗi Unicode | Giải mã byte theo bảng mã; cần xác định encoding và xử lý input malformed. |
| **Percent-decoding** | `%C3%A9` thành `é` theo UTF-8 trong đúng thành phần URL | Giải mã cú pháp truyền tải; không phải Unicode normalization. |
| **Unicode normalization** | `e\u0301` thành `é` với NFC | Đồng nhất biểu diễn Unicode theo dạng được chọn. |
| **Case mapping / case folding** | `A` thành `a` theo chính sách so khớp | Xử lý khác biệt chữ hoa/chữ thường; không phải NFC/NFKC. |
| **Output encoding** | `<` thành `&lt;` trong ngữ cảnh văn bản HTML | Ngăn dữ liệu bị trình duyệt hiểu thành cú pháp HTML. |
| **Escaping/parameterization theo sink** | SQL placeholder `$1` với giá trị truyền riêng | Ngăn dữ liệu trở thành cú pháp truy vấn/lệnh ở hệ thống đích. |

Khi nhập `%65%CC%81` từ thành phần URL được định nghĩa là UTF-8, bộ giải mã sẽ cho chuỗi `e` + dấu sắc kết hợp; tiếp theo NFC có thể đưa chuỗi đó thành `é`. Nếu lớp gateway và backend giải mã phần trăm khác nhau hoặc một lớp giải mã lại giá trị đã giải mã, kết quả kiểm tra và kết quả sử dụng có thể khác nhau.

**Thứ tự xử lý phải có chủ sở hữu rõ ràng.** Thường nên parse và decode đúng một lần theo quy tắc của giao thức, rồi chuẩn hóa theo chính sách của trường, kiểm tra trên giá trị chuẩn cuối cùng, sau đó xử lý an toàn tại sink. Một số giao thức hoặc loại dữ liệu có quy tắc riêng, nên không thể áp dụng một chuỗi biến đổi duy nhất cho mọi request.

Chuyển chữ hoa/thường cũng có các trường hợp phụ thuộc ngôn ngữ (ví dụ chữ `I`/`i` trong tiếng Thổ Nhĩ Kỳ). Nếu ứng dụng cần **Unicode case-insensitive matching** đầy đủ, nên dùng cơ chế case folding/collation phù hợp với phiên bản Unicode và locale đã lựa chọn. `toLowerCase()` trong JavaScript không tương đương mọi thuật toán case folding của Unicode; không tự giả định nó là khóa so khớp quốc tế hoàn chỉnh.

## 4. Ranh giới tin cậy và thứ tự kiểm tra an toàn

```mermaid
flowchart LR
    A["Input không tin cậy<br/>URL / JSON / cookie / file"] --> B["Giới hạn kích thước thô"]
    B --> C["Parse và decode theo giao thức"]
    C --> D["Canonicalize theo chính sách của từng field"]
    D --> E["Validate kiểu / độ dài / allowlist / quyền"]
    E --> F["Dùng dữ liệu tại sink an toàn<br/>SQL bind, HTML encode, OS API, LLM policy"]
```

Một quy trình phòng vệ thường gồm:

1. **Giới hạn đầu vào thô.** Giới hạn byte của request, header, file và độ sâu cấu trúc trước khi thực hiện các phép biến đổi tốn tài nguyên.
2. **Giải mã đúng giao thức.** Dùng parser đã được duy trì cho HTTP/JSON/multipart/URL. Xác định một lớp chịu trách nhiệm percent-decoding, JSON decoding và chuyển byte sang Unicode. Không tự động giải mã nhiều lần.
3. **Lựa chọn chính sách chuẩn hóa theo trường.** Chẳng hạn tên hiển thị dùng NFC; tên tài khoản có thể dùng NFC cộng quy tắc ký tự cụ thể; dữ liệu cần so khớp đặc biệt có thể dùng NFKC theo hợp đồng.
4. **Kiểm tra trên giá trị sẽ sử dụng.** Validate kiểu, ký tự cho phép, min/max byte/code point, cấu trúc, giá trị enum và quy tắc nghiệp vụ **sau** các biến đổi đã được cho phép. Có thể cần kiểm tra thêm kích thước sau chuẩn hóa.
5. **Đảm bảo tính nhất quán khi lưu và truy xuất.** Nếu dùng một khóa tìm kiếm chuẩn hóa, hãy tạo/so sánh/lưu khóa bằng cùng quy tắc; database và bộ nhớ đệm phải thống nhất với tầng ứng dụng.
6. **Bảo vệ tại sink.** Prepared statement cho SQL, không truyền filter NoSQL tùy ý, không nối shell command, không đưa dữ liệu vào template như mã nguồn, encode đầu ra HTML theo ngữ cảnh và giới hạn quyền hành động của LLM.

Quy trình này không có nghĩa là cứ chuẩn hóa mọi chuỗi. **Token, mật khẩu, chữ ký số, khóa nhị phân, dữ liệu đã được MAC, định danh giao thức và payload cần xác minh byte nguyên bản** có thể phải giữ đúng biểu diễn ban đầu. Nếu một chuẩn xác thực định nghĩa canonicalization riêng, chỉ áp dụng đúng quy tắc đó và đúng thời điểm. Thay đổi byte trước khi kiểm tra chữ ký hoặc trước khi xác thực mật khẩu có thể phá hợp đồng bảo mật; những hệ thống mật khẩu có Unicode normalization phải công bố chính sách và áp dụng giống nhau ở cả đăng ký lẫn đăng nhập.

## 5. Các sai lệch chuẩn hóa có thể tạo ra lỗ hổng nào?

### 5.1. Validate trước, biến đổi sau

Giả sử trường `sort` chỉ cho phép `name` và `date`. Nếu tầng kiểm tra nhìn input theo một biểu diễn, nhưng tầng truy vấn dùng một biểu diễn đã được NFKC hay chuyển chữ hoa/thường khác đi, ứng dụng có thể sử dụng một giá trị chưa từng được kiểm tra theo dạng cuối cùng.

Một ví dụ nhỏ chứng minh giá trị thay đổi:

```ts
const raw = "\uFF21dmin"; // Ａdmin: ký tự đầu tiên là fullwidth
console.log(raw === "Admin");                // false
console.log(raw.normalize("NFKC") === "Admin"); // true
```

Nếu logic kiểm tra quyền, lọc từ khóa hoặc ánh xạ lệnh diễn giải `Admin` theo cách đặc biệt sau NFKC, dữ liệu phải được kiểm tra **sau khi chuẩn hóa**; quan trọng hơn, không được suy ra quyền truy cập từ các chuỗi do client tự gửi.

Với trường cần giới hạn cú pháp, ưu tiên **allowlist trên dạng cuối cùng**. Chặn một số từ khóa trước khi NFKC hoặc tự tìm từng ký tự dấu nháy là cách chống injection kém chắc chắn.

### 5.2. Escape hoặc encode đầu ra trước khi biến đổi tiếp

Output encoding phải diễn ra sau các biến đổi nội dung liên quan và **ngay trước ngữ cảnh đầu ra**. Ví dụ, NFKC có thể biến ký tự fullwidth thành ký tự ASCII mang nghĩa cú pháp; nếu chuỗi được biến đổi thêm sau khi kiểm tra hoặc encode HTML, kết quả cuối cùng có thể không còn được bảo vệ như dự kiến.

Không coi `normalize()`, `escapeHtml()` hay `encodeURIComponent()` là một phương pháp “sanitize” dùng chung. Dữ liệu đi vào HTML text, HTML attribute, URL, JavaScript, SQL, LDAP, XPath và shell cần xử lý theo ngữ cảnh riêng. Khi chỉ cần hiển thị văn bản trong DOM, dùng `textContent`; tránh tạo HTML bằng cách nối input.

### 5.3. Khác biệt giữa tầng đăng ký, đăng nhập và database

Nếu đăng ký lưu `e\u0301` mà đăng nhập so sánh với `é` theo raw byte, một người dùng có thể không đăng nhập được dù nhìn thấy cùng tên. Ngược lại, nếu ứng dụng tạo khóa NFKC nhưng cơ sở dữ liệu có unique index trên chuỗi gốc, hai tên khác nhau có thể chuẩn hóa về cùng khóa, gây xung đột danh tính và logic cache.

Cần định nghĩa **canonical key** rõ ràng cho định danh: cùng thuật toán ở đăng ký, đăng nhập, quên mật khẩu, tìm kiếm và phân quyền; có ràng buộc duy nhất **trên khóa thực sự dùng để so khớp**, ưu tiên database unique constraint để tránh race condition.

### 5.4. Unicode confusables, ký tự vô hình và đường dẫn

NFC/NFKC không xóa toàn bộ ký tự điều khiển, zero-width, bidirectional formatting hoặc confusable. Các chuỗi có thể giống nhau về hiển thị nhưng khác ở so sánh, tìm kiếm, log và thông báo. Với handle, email, tên tệp hoặc identifier, cần kiểm tra **tập ký tự được phép**, độ dài và quy tắc cụ thể. Đối với tên miền quốc tế, dùng xử lý IDNA hợp chuẩn thay vì tự `normalize("NFKC")` hoặc chuyển chữ tùy tiện.

Tên đường dẫn và tên tệp phụ thuộc quy tắc chuẩn hóa/case sensitivity của hệ điều hành và filesystem; kiểm soát đường dẫn còn cần đường dẫn gốc cho phép, giải quyết `.`/`..`, symlink và quyền filesystem. Unicode normalization một mình không ngăn path traversal.

### 5.5. Dữ liệu lưu trữ được dùng lại ở sink khác

Một chuỗi được nhận và chuẩn hóa hợp lệ để hiển thị tên người dùng có thể về sau được đưa vào email template, câu lệnh SQL, tập tin báo cáo hoặc prompt. **Tin cậy không tự tăng lên sau khi dữ liệu đã được lưu**. Mỗi lần đưa dữ liệu vào sink mới phải áp dụng cơ chế bảo vệ tương ứng; chuẩn hóa đầu vào không thay thế output encoding, parameterization hay kiểm soát chỉ dẫn với LLM.

## 6. Chọn chính sách cho từng loại dữ liệu

| Loại dữ liệu | Chính sách minh họa | Lý do và giới hạn |
| --- | --- | --- |
| Tên hiển thị, ghi chú | Có thể NFC, giữ Unicode hợp lệ và kiểm tra độ dài | Giảm khác biệt chuẩn tắc nhưng vẫn phải encode khi hiển thị HTML. |
| Username/handle công khai | Có thể NFC và allowlist ký tự; nếu yêu cầu chỉ ASCII, từ chối ký tự khác | Tránh nhiều biến thể khó phân biệt, thuận tiện định danh; phải xác định rõ trường có phân biệt hoa/thường không. |
| Khóa tìm kiếm Unicode | Chọn NFC hoặc NFKC/case folding theo hợp đồng tìm kiếm | Có thể làm nhiều chuỗi khác nhau cùng khóa; phải thử collision và xử lý locale. |
| Email | Dùng parser và quy tắc chuẩn của từng thành phần; IDN qua IDNA phù hợp | Không tự lower-case/normalize toàn bộ local-part vì ý nghĩa và khả năng phân biệt phụ thuộc hệ thống nhận thư. |
| Password | Theo chính sách xác thực được công bố; thường xử lý như đầu vào bí mật cần giữ chính xác | Không âm thầm thay đổi quy tắc giữa đăng ký và đăng nhập, không normalize token hoặc hash. |
| Session ID, API key, chữ ký, MAC | Giữ đúng byte hoặc chuỗi giao thức quy định | Biến đổi có thể làm hỏng xác thực và so khớp bí mật. |
| Tên file, đường dẫn | Theo quy tắc ứng dụng/filesystem; kiểm soát đường dẫn cho phép | Không giả định NFC có thể ngăn traversal, symlink hoặc khác biệt platform. |
| SQL/NoSQL filter, lệnh OS, LDAP, XPath | Parse/validate theo kiểu dữ liệu; ràng buộc cú pháp bằng API an toàn | Không dùng Unicode normalization làm cách thay thế bind/allowlist/escaping. |
| Văn bản đưa vào LLM | Có thể normalize theo chính sách tìm kiếm/tiền xử lý | Giữ nguồn gốc dữ liệu ít tin cậy và kiểm soát công cụ, quyền, hành động. |

Chọn **NFKC/NFKD có chủ đích**, đặc biệt với dữ liệu có yêu cầu bảo toàn hình thức, ký hiệu toán học hoặc mã sản phẩm. Ví dụ `①` và `1` có thể cùng thành `1` sau NFKC; điều đó có thể giúp tìm kiếm nhưng gây mất thông tin nếu hệ thống cần phân biệt hai nhãn này. Cần quản lý các thay đổi chính sách như một **migration** có kiểm tra va chạm đối với dữ liệu đã lưu.

## 7. Ví dụ TypeScript: chuẩn hóa một lần, validate rồi dùng SQL an toàn

Ứng dụng quản lý tài khoản quy định:

- `username` là handle gồm 3–32 ký tự ASCII `A-Z`, `a-z`, chữ số hoặc `_`, không phân biệt chữ hoa và chữ thường; không tự gộp ký tự fullwidth thành ASCII.
- `displayName` là văn bản Unicode; chuẩn hóa NFC, bỏ khoảng trắng hai đầu; cho phép 1–80 code point và tối đa 256 byte UTF-8 sau chuẩn hóa.
- Body có giới hạn thô riêng ở gateway/parser; đoạn minh họa kiểm tra thêm giới hạn byte thô ở mỗi trường.
- `username_key` là khóa chuẩn hóa duy nhất dùng để tra cứu và có unique constraint trong database; dữ liệu được bind thành tham số SQL.

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();
const registerSchema = z.object({
  username: z.string(),
  displayName: z.string(),
}).strict();

type NewProfile = {
  usernameKey: string;
  displayName: string;
};

function parseRegistration(rawBody: unknown): NewProfile {
  const input = registerSchema.parse(rawBody);

  // Giới hạn byte thô trước những phép biến đổi tiếp theo.
  if (Buffer.byteLength(input.username, "utf8") > 128 ||
      Buffer.byteLength(input.displayName, "utf8") > 512) {
    throw new Error("INPUT_TOO_LARGE");
  }

  const username = input.username.normalize("NFC").trim();
  const displayName = input.displayName.normalize("NFC").trim();

  // Allowlist sau canonicalization. Fullwidth và confusables bị loại.
  if (!/^[A-Za-z0-9_]{3,32}$/.test(username)) {
    throw new Error("INVALID_USERNAME");
  }
  const displayCodePoints = Array.from(displayName).length;
  if (displayCodePoints < 1 ||
      displayCodePoints > 80 ||
      Buffer.byteLength(displayName, "utf8") > 256) {
    throw new Error("INVALID_DISPLAY_NAME");
  }

  return {
    usernameKey: username.toLowerCase(), // an toàn cho ASCII-only ở trên
    displayName,
  };
}

export async function registerProfile(rawBody: unknown) {
  const data = parseRegistration(rawBody);

  await pool.query(
    "INSERT INTO profiles (username_key, display_name) VALUES ($1, $2)",
    [data.usernameKey, data.displayName],
  );
}
```

Code minh họa giả định bảng `profiles` có unique constraint trên `username_key` và lỗi trùng khóa được chuyển thành phản hồi hợp đồng API, ví dụ `409 Conflict`. Trong API thực tế, cần có parser body limit, xác thực/phân quyền, xử lý lỗi validation, giao dịch phù hợp và các quy tắc bổ sung dành cho tên hiển thị như ký tự điều khiển/bidirectional nếu sản phẩm yêu cầu.

Lý do thiết kế trên:

1. Cả `username` và `displayName` được kiểm tra **sau khi** chuẩn hóa. Hợp đồng handle chỉ nhận ASCII nên `"Ａlice"` không bị gộp nhầm thành `"Alice"` bằng NFKC.
2. `usernameKey` là một dạng chuẩn dùng thống nhất cho đăng ký và đăng nhập; việc giảm chữ hoa/thường được áp dụng sau khi đã xác minh chuỗi chỉ có ASCII. Một hệ thống cho username Unicode cần thiết kế chính sách so khớp khác.
3. `displayName` bảo toàn khác biệt ngoài tương đương chuẩn tắc ở mức NFC. Khi xuất HTML, vẫn phải encode hoặc dùng thành phần render text an toàn.
4. PostgreSQL nhận hai giá trị qua `$1` và `$2`. Nếu `displayName` chứa dấu nháy, từ khóa SQL hoặc chuỗi giống mã HTML, nó vẫn được lưu như **dữ liệu**. Unicode normalization không có nhiệm vụ thay thế prepared statement.
5. Hạn mức byte thô và độ dài sau chuẩn hóa phục vụ hai mục tiêu: kiểm soát tài nguyên và bảo đảm hợp đồng dữ liệu sau biến đổi.

Nếu muốn dùng NFKC cho chức năng tìm kiếm, nên tạo **search key riêng** thay vì sửa luôn nội dung hiển thị; ghi rõ quy tắc tạo khóa, hậu quả collision và version của hệ thống chuẩn hóa khi cần tái lập chỉ mục.

## 8. Ma trận kiểm thử Unicode normalization

| Trường hợp | Dữ liệu đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Hai dạng chuẩn tắc | `"\u00E9"` và `"e\u0301"` | So sánh bằng nhau sau NFC/NFD theo chính sách. |
| Dạng fullwidth | `"Ａ"` | NFC vẫn phân biệt với `"A"`; NFKC chuyển thành `"A"`. |
| Ký tự tương thích | `"①"` | NFKC chuyển thành `"1"`; xác minh chính sách có cho phép gộp hay không. |
| Chuỗi ASCII hợp lệ | `username="Alice_01"` | Canonical key thành `"alice_01"`; unique constraint áp dụng trên key. |
| Username fullwidth | `username="Ａlice"` | Bị từ chối bởi allowlist ASCII sau NFC. |
| Confusable khác hệ chữ | Latin `a` và Cyrillic `а` | Không mặc nhiên bằng nhau sau NFC/NFKC; chính sách identifier quyết định chặn hay xử lý. |
| Dấu kết hợp | `displayName="e\u0301"` | Lưu bản NFC; độ dài và số byte được đo sau chuẩn hóa. |
| Độ dài thay đổi | Input có nhiều combining marks | Không vượt giới hạn byte thô; giới hạn code point/byte sau chuẩn hóa vẫn được áp dụng. |
| Dữ liệu HTML | `displayName="<b>Hi</b>"` | Có thể được lưu như text nếu hợp đồng cho phép; hiển thị bằng escaping/text rendering. |
| SQL injection dạng ngắn | `displayName="' OR 1=1 --"` | Không thay đổi cấu trúc query vì dùng bind parameter. |
| Bản ghi cùng canonical key | `"Alice"` và `"alice"` | Không tạo hai tài khoản khác nhau nếu chính sách handle không phân biệt chữ hoa/thường. |
| Giá trị vô hình/hai chiều | Chuỗi có zero-width hoặc bidi control | Kiểm tra theo chính sách field; không giả định NFC đã xóa chúng. |
| Dữ liệu signed/token | Chuỗi cần đối chiếu byte nguyên bản | Không normalize ngoài giao thức; xác minh theo quy tắc chữ ký/token. |
| Chuỗi decode nhiều tầng | Giá trị URL chứa percent-encoding | Decode tại đúng lớp, tránh giải mã lặp; validate trên dạng được dùng. |

Tự động hóa các ca kiểm thử ở điểm **tạo dữ liệu, lưu trữ, truy xuất và hiển thị**. Với endpoint nhận HTTP request, xác nhận server không bỏ qua validation khi client tự gửi JSON hoặc query string. Với thay đổi chính sách chuẩn hóa hoặc nâng cấp thư viện/runtime, chạy regression test và kiểm tra collision ở dữ liệu thực trước khi migrate.

## 9. Những lỗi thiết kế dễ mắc

- **“NFC đã loại hết ký tự đáng ngờ.”** NFC chủ yếu xử lý tương đương chuẩn tắc; nó không phải bộ lọc anti-XSS, anti-SQLi hay detector confusables.
- **“NFKC luôn tốt hơn NFC.”** NFKC có thể gộp những chuỗi cần được phân biệt về mặt nghiệp vụ và tạo collision khi dùng làm định danh.
- **“Encode URL là chuẩn hóa Unicode.”** Percent-decoding, character decoding và normalization là các phép biến đổi khác nhau, phải có thứ tự và trách nhiệm rõ ràng.
- **“Chỉ kiểm tra input trước normalize.”** Một phép biến đổi sau kiểm tra có thể tạo ra giá trị chưa được kiểm chứng ở dạng cuối cùng.
- **“Normalize trước khi xác minh mọi chữ ký/mật khẩu.”** Dữ liệu có quy tắc byte hoặc xác thực riêng phải tuân theo đúng hợp đồng, không được tự biến đổi.
- **“Chuỗi giống nhau trên màn hình thì sẽ bằng nhau trong database.”** Cần hiểu Unicode equivalence, collation, phiên bản thư viện và cấu trúc khóa dùng để so sánh.
- **“Lưu vào database rồi thì dữ liệu đã an toàn.”** Dữ liệu vẫn có thể gây stored XSS, template injection, SQLi hoặc prompt injection tại lần sử dụng khác.
- **“Dùng regex blacklist ký tự nguy hiểm là đủ.”** Phòng vệ phải dựa vào schema/allowlist phù hợp và API an toàn tại sink; Unicode normalization không biến blacklist thành chống injection toàn diện.

## 10. Checklist khi xây dựng hệ thống

1. Từng trường có thực sự cần Unicode normalization không? Nếu cần, chọn NFC/NFD/NFKC/NFKD dựa trên mục đích và hậu quả mất phân biệt.
2. Byte/URL/JSON decoding và normalization do tầng nào thực hiện, với thứ tự nào? Có nguy cơ double decoding hoặc biến đổi sau validation không?
3. Giới hạn byte thô, số code point, độ dài hiển thị và tập ký tự có được kiểm tra ở đúng thời điểm không?
4. Đăng ký, đăng nhập, cache, database, tìm kiếm và phân quyền có cùng quy tắc canonical key và unique constraint không?
5. Có kiểm tra collision, confusables và ký tự vô hình đối với định danh nhạy cảm không?
6. Token, chữ ký, mật khẩu, định danh giao thức và dữ liệu nhị phân có được giữ theo đúng hợp đồng xác thực không?
7. Mọi dữ liệu sau chuẩn hóa có còn được **parameterize** trong SQL/NoSQL, encode khi xuất HTML và xử lý an toàn tại shell/template/LDAP/XPath/LLM không?
8. Bộ kiểm thử có bao gồm NFC/NFD, NFKC, UTF-8 nhiều byte, giá trị trùng khóa sau canonicalization, và dữ liệu lưu lại ở một sink mới không?

**Nguyên tắc cốt lõi:** Unicode normalization tạo ra một biểu diễn thống nhất **theo chính sách của từng trường**, để việc kiểm tra và so sánh có thể dự đoán được. Trong phòng chống injection, phải xác minh **giá trị thực sự sẽ được sử dụng**, rồi giữ dữ liệu tách khỏi cú pháp thực thi bằng biện pháp bảo vệ phù hợp tại mỗi sink.
