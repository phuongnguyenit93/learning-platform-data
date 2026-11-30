# Không thay đổi mật khẩu ngoài ý muốn: Unicode, chuẩn hóa và tính nhất quán của password hash

Một người dùng có thể gõ **cùng một mật khẩu theo cảm nhận của họ** ở màn hình đăng ký và đăng nhập, nhưng hệ thống lại nhận được **những dãy byte khác nhau**. Nguyên nhân có thể là Unicode có nhiều cách biểu diễn một ký tự trông giống nhau, trình duyệt hoặc ứng dụng tự sửa đầu vào, và những quy tắc như `trim`, `toLowerCase`, `normalize` được áp dụng không nhất quán.

Đối với password hashing, vấn đề này có tính bảo mật lẫn khả dụng. Argon2id, bcrypt, scrypt và PBKDF2 đều nhận **byte hoặc một biểu diễn byte xác định**. Nếu byte đầu vào thay đổi, password hash được dẫn xuất có thể thay đổi; người dùng bị khóa khỏi tài khoản, hệ thống có thể tạo ra nhiều biến thể xác minh không chủ ý hoặc kẻ tấn công tận dụng đường tương thích bị triển khai sai.

**“Không thay đổi mật khẩu ngoài ý muốn”** nghĩa là hệ thống phải có chính sách rõ ràng cho việc biến chuỗi người dùng nhập thành byte dùng cho password KDF, **không tự ý cắt khoảng trắng, đổi hoa/thường, thay ký tự hoặc thay cách chuẩn hóa giữa các đường đăng ký, đăng nhập, đổi và reset mật khẩu**. Nếu có chính sách Unicode normalization, chính sách đó phải được xác định, kiểm thử và phiên bản hóa; không được âm thầm thay đổi hành vi của những bản ghi mật khẩu đã tồn tại.

Bài học thuộc chương **Unicode và chuẩn hóa** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu chung của module là lưu/xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hash một chiều với mã hóa thông thường, chọn salt và work factor cho Argon2id, bcrypt, scrypt, PBKDF2, cũng như nâng cấp hash và bảo vệ luồng đăng nhập. Bài tập trung vào **tính toàn vẹn của mật khẩu khi chuyển từ chuỗi Unicode thành byte**, rồi nối vấn đề đó với hash, verify, migration và kiểm thử thực tế.

## 1. Password hashing xử lý byte, không xử lý hình ảnh ký tự

Người dùng nhìn thấy văn bản được render trên màn hình. Máy tính lại xử lý một chuỗi các **mã ký tự Unicode** (*code point*) rồi mã hóa chúng thành byte, thường bằng **UTF-8**.

Một mô hình khái niệm:

~~~text
Người dùng gõ vào ô mật khẩu
          |
          v
Chuỗi Unicode của ứng dụng
          |
          v
Chính sách xử lý mật khẩu được công bố:
  - giữ nguyên chuỗi theo quy tắc đã chọn, hoặc
  - chuẩn hóa Unicode có chủ đích và nhất quán
          |
          v
Mã hóa thành byte theo chính sách phiên bản hóa, ví dụ UTF-8
          |
          v
Argon2id / bcrypt / scrypt / PBKDF2-HMAC
          |
          v
Password hash có salt, cost và metadata được lưu
~~~

Phép dẫn xuất `KDF(passwordBytes, salt, parameters)` được thiết kế có tính xác định: **cùng byte đầu vào, cùng salt, cùng tham số và cách kết hợp bí mật tùy chọn sẽ cho cùng kết quả**. Ngược lại, nếu **passwordBytes khác**, kết quả hầu như luôn khác; không có thao tác “xem hai chuỗi trông giống nhau” bên trong KDF.

Khi đăng nhập, hệ thống phải lặp lại **đúng chính sách byte đã áp dụng lúc tạo hash** trước khi gọi API verify. Một password hash đã lưu không chứa plaintext để ứng dụng “giải mã và thử sửa lại” khi chính sách về sau thay đổi.

## 2. Ký tự nhìn giống nhau có thể có biểu diễn Unicode khác nhau

Một ví dụ kinh điển là ký tự **é**:

| Cách biểu diễn | Dãy code point | UTF-8 theo hex | Kết quả nhìn thấy |
|---|---|---|---|
| Dạng ký tự dựng sẵn | `U+00E9` | `C3 A9` | é |
| Dạng chữ cái + dấu kết hợp | `U+0065 U+0301` | `65 CC 81` | é |

Hai dạng có thể được vẽ **gần như hoặc hoàn toàn giống nhau** trên màn hình, nhưng dãy code point và byte không giống nhau. Trong một mật khẩu:

~~~text
Password A: caf\u00E9
Code points:  U+0063 U+0061 U+0066 U+00E9
UTF-8 bytes:  63 61 66 C3 A9       (5 byte)

Password B: cafe\u0301
Code points:  U+0063 U+0061 U+0066 U+0065 U+0301
UTF-8 bytes:  63 61 66 65 CC 81    (6 byte)
~~~

Trong block trên, `\\u00E9` và `\\u0301` được viết theo ký pháp escape để dễ quan sát ở mức code point. Nếu application lưu hash từ **Password A** mà verify bằng byte của **Password B** mà không có chính sách chuẩn hóa chung, người dùng có thể nhận “sai mật khẩu”.

### Ba đơn vị độ dài không thể đánh đồng

- **Grapheme cluster:** cụm ký tự người dùng thường cảm nhận như một ký tự hiển thị, có thể gồm nhiều code point.
- **Unicode code point:** giá trị `U+...` đại diện cho một đơn vị Unicode; một ký tự nhìn thấy có thể chứa nhiều code point.
- **Byte UTF-8:** đơn vị thực tế mà password KDF hoặc thư viện xử lý sau mã hóa; một code point thường dùng từ một đến bốn byte trong UTF-8.

Trong JavaScript, `string.length` đếm **UTF-16 code unit**, không phải byte UTF-8 và cũng không bảo đảm bằng số grapheme cluster. Ví dụ một emoji phổ biến thường chiếm hai UTF-16 code unit nhưng bốn byte UTF-8. Với mật khẩu, **giới hạn byte quan trọng đặc biệt khi dùng bcrypt**, trong khi trải nghiệm người dùng cần xem xét số cụm ký tự hoặc cách hiển thị.

## 3. NFC, NFD, NFKC và NFKD là gì?

Unicode định nghĩa các dạng chuẩn hóa nhằm đưa những chuỗi tương đương theo các quy tắc Unicode về biểu diễn được chuẩn hóa.

| Dạng | Ý tưởng chính | Tác động thường gặp | Điểm cần thận trọng |
|---|---|---|---|
| **NFC** | Phân tách chuẩn tắc rồi kết hợp lại khi có thể | `e + ◌́` thành `é` khi có dạng dựng sẵn tương ứng | Vẫn thay byte đầu vào so với chuỗi gốc |
| **NFD** | Phân tách chuẩn tắc | `é` thành `e + ◌́` | Có thể tăng số code point/byte, tùy chuỗi |
| **NFKC** | Phân tách tương thích rồi kết hợp | Có thể đưa nhiều ký tự dạng trình bày/tương thích về cùng một dạng | **Có thể gộp những ký tự khác nhau về mặt thị giác hoặc ý nghĩa** |
| **NFKD** | Phân tách tương thích | Mở rộng một số ký tự biểu diễn thành chuỗi thành phần | Cũng có thể thay đổi đáng kể tập giá trị được phân biệt |

Ví dụ về **tương đương chuẩn tắc**:

~~~javascript
const composed = 'caf\u00E9';
const decomposed = 'cafe\u0301';

console.assert(composed !== decomposed);
console.assert(composed.normalize('NFC') === decomposed.normalize('NFC'));
console.assert(composed.normalize('NFD') === decomposed.normalize('NFD'));
~~~

Ví dụ về **tương đương tương thích**:

~~~javascript
console.assert('\u2460'.normalize('NFKC') === '1'); // ① -> 1
console.assert('\uFF21'.normalize('NFKC') === 'A'); // Ａ -> A
~~~

Các ví dụ này cho thấy **NFKC có thể biến hai chuỗi người dùng cố ý phân biệt thành một đầu vào mật mã giống nhau**. Đây không phải *cryptographic hash collision*: phép chuẩn hóa đã ánh xạ hai đầu vào thành cùng chuỗi **trước khi hash**. Sự khác biệt đó quan trọng khi đánh giá chính sách cho mật khẩu, không chỉ khi tối ưu trải nghiệm hiển thị.

**Normalization không đồng nghĩa `trim`, `toLowerCase` hoặc lọc ký tự.** Chọn NFC không tự làm mật khẩu không phân biệt hoa/thường, không bỏ khoảng trắng đầu/cuối và không “sửa” mọi ký tự trông giống nhau từ những bảng chữ cái khác nhau.

## 4. Quyết định chính sách: giữ nguyên Unicode hay chuẩn hóa?

Có nhiều cách thiết kế hợp lệ tùy tiêu chuẩn áp dụng, lịch sử hệ thống và yêu cầu sản phẩm. Không nên tuyên bố một lựa chọn duy nhất là đúng cho mọi triển khai.

### Phương án A — Giữ nguyên chuỗi theo quy tắc byte rõ ràng

~~~text
passwordBytes = UTF8(rawPassword)
~~~

**Ưu điểm:** giữ nguyên sự phân biệt giữa các đầu vào khác nhau; không tự ý gộp ký tự theo compatibility mapping. **Đánh đổi:** người dùng có thể nhìn thấy hai mật khẩu giống nhau nhưng chúng không có cùng byte do cách nhập/Unicode composition khác nhau. Cần hướng dẫn và kiểm thử đa nền tảng.

### Phương án B — Chuẩn hóa chuẩn tắc có chủ đích, ví dụ NFC

~~~text
passwordBytes = UTF8(NFC(rawPassword))
~~~

**Ưu điểm:** những cách biểu diễn *canonically equivalent* có thể tạo cùng byte trước KDF. **Đánh đổi:** khác biệt byte ban đầu được hợp nhất; thay đổi này phải áp dụng nhất quán và có kế hoạch cho hash cũ.

### Phương án C — Chuẩn hóa tương thích, ví dụ NFKC

~~~text
passwordBytes = UTF8(NFKC(rawPassword))
~~~

**Ưu điểm:** có thể cải thiện tương thích giữa một số dạng nhập/ký tự trình bày và phù hợp với những tiêu chuẩn xử lý bí mật cụ thể. **Đánh đổi:** nhiều ký tự khác nhau bị gộp; thay đổi **tập mật khẩu được chấp nhận** rõ hơn NFC. Cần dựa trên yêu cầu tiêu chuẩn/đánh giá sản phẩm, kiểm thử cẩn thận và kế hoạch phiên bản hóa.

Một tổ chức nên tham chiếu **phiên bản tiêu chuẩn xác thực hiện hành áp dụng cho sản phẩm** khi chọn normalization, thay vì lấy một đoạn code blog làm quy định bắt buộc. Điều quan trọng ở bài này là **không làm thay đổi quy tắc đã chọn một cách vô tình**.

### Bảng quyết định

| Câu hỏi | Cần ghi thành chính sách |
|---|---|
| Có chuẩn hóa không? | Raw UTF-8, NFC, NFKC hoặc quy tắc khác đã được đánh giá |
| Chuẩn hóa tại đâu? | Backend có thẩm quyền, áp dụng đồng nhất cho mọi đường tạo/verify credential |
| Mã hóa byte nào? | UTF-8 hoặc mã hóa legacy được phiên bản hóa rõ |
| Giới hạn đầu vào ra sao? | Byte ban đầu/byte sau chuẩn hóa, chiều dài tối đa, xử lý dữ liệu Unicode không hợp lệ |
| Khi nào áp dụng? | Đăng ký, đăng nhập, đổi mật khẩu, reset, rehash, recovery liên quan đến password |
| Xử lý hash cũ thế nào? | Version cụ thể và quy trình migration, không đoán policy theo digest |
| Có bỏ whitespace, lowercase hoặc sửa ký tự không? | **Mặc định không tự động**; bất kỳ quy tắc nào phải được xem là thay đổi có chủ đích và đánh giá riêng |
| Ai kiểm thử? | Security, backend, client/mobile, QA, vận hành và người phụ trách accessibility |

**Quy tắc nền tảng:** đừng để một thư viện giao diện hoặc helper dùng chung ngẫu nhiên quyết định password policy mà backend không biết.

## 5. Những phép biến đổi vô tình thường gây lỗi

| Thao tác | Tình huống thường gặp | Tác động với mật khẩu |
|---|---|---|
| `trim()` hoặc `strip()` | Tái sử dụng helper “làm sạch input” của biểu mẫu | Bỏ khoảng trắng đầu/cuối mà người dùng cố ý nhập |
| `toLowerCase()` | Dùng chung logic chuẩn hóa email/username | Làm mật khẩu thành không phân biệt hoa/thường ngoài ý muốn |
| `toUpperCase()` | Chuẩn hóa mã định danh hoặc nhập liệu | Thay byte mật khẩu và có thể gộp nhiều giá trị |
| `normalize('NFKC')` không có policy | Dùng để “sửa Unicode” toàn cục | Có thể gộp các giá trị trước đây khác nhau |
| Xóa dấu tiếng Việt hoặc dấu kết hợp | Dùng helper tìm kiếm không dấu | Biến mật khẩu thành chuỗi khác, giảm phân biệt |
| Xóa mọi ký tự vô hình | Quy tắc lọc text chung | Có thể phá emoji có joiner hoặc mật khẩu chứa ký tự định dạng hợp lệ |
| Gộp nhiều khoảng trắng thành một | Logic tối ưu tìm kiếm hoặc chỉnh sửa văn bản | Mật khẩu `"a  b"` thành `"a b"` |
| Tự đổi dấu nháy thẳng thành dấu nháy cong | Bàn phím thông minh/text replacement | Thay code point dù nhìn gần giống |
| Tự sửa lỗi chính tả, tự thêm chữ hoa | Bàn phím di động hoặc ô nhập cấu hình sai | Người dùng có thể không biết chuỗi được gửi đã khác |
| Cắt chuỗi theo số **ký tự hiển thị** | UI và backend dùng quy tắc khác | Có thể bị cắt giữa chuỗi Unicode hoặc cắt trước byte cần thiết |
| Chuyển charset mặc định theo môi trường | Server cũ dùng Latin-1, server mới UTF-8 | Hash đăng ký và verify không tương thích |
| Xử lý JSON/URL như plain text | Form encoding không đúng hoặc double-decoding | Ký tự `+`, `%`, dấu cách có thể thay đổi |
| Chèn ký tự xuống dòng khi copy/paste | Sao chép từ tài liệu/trình quản lý mật khẩu | Có thể tạo thêm `CR`/`LF`, rồi một tầng khác tự bỏ |

Hầu hết thao tác này hữu ích cho **định danh, tìm kiếm hoặc nội dung trình bày**, nhưng chúng **không tự phù hợp với bí mật xác thực**. Không chia sẻ một hàm `normalizeUserInput()` duy nhất cho email, username, mã khuyến mại và password.

### Khoảng trắng là một phần của mật khẩu nếu chính sách cho phép

Ví dụ:

~~~text
Password A = "  mot cum mat khau  "
Password B = "mot cum mat khau"
~~~

Hai chuỗi này khác nhau. Nếu đăng ký gọi `trim` nhưng đăng nhập không gọi, người dùng có thể không xác minh được. Nếu cả hai cùng `trim`, ứng dụng vô tình coi nhiều bí mật khác nhau là cùng một mật khẩu. **Không được tự sửa password để “giúp người dùng” nếu điều đó không nằm trong quy tắc được thiết kế và thông báo rõ**.

### Phân biệt chữ hoa và chữ thường

Mật khẩu `Password42` và `password42` thường nên được xem là hai chuỗi khác nhau theo chính sách phân biệt hoa/thường. Đừng lấy lý do “email không phân biệt hoa/thường” để lowercase toàn bộ dữ liệu request. Với Unicode, biến đổi chữ hoa/thường còn phức tạp hơn ASCII và có thể làm thay đổi độ dài chuỗi.

## 6. Grapheme cluster, code point, UTF-16 và UTF-8

Để thiết kế giới hạn độ dài đúng, cần biết đơn vị mà từng thành phần thực sự sử dụng:

| Cách đo | Đo gì? | Dùng để làm gì? |
|---|---|---|
| Grapheme cluster | Cụm ký tự người dùng nhìn như một đơn vị | UX, cách hiển thị và phản hồi người dùng |
| Unicode code point | Số điểm mã trong chuỗi | Một dạng đếm ký tự trong ứng dụng |
| UTF-16 code unit | Đơn vị `length` của chuỗi JavaScript | Giới hạn/kiểm tra của một số API và DOM |
| UTF-8 byte | Dữ liệu thực tế đưa tới KDF sau encoding | Giới hạn thư viện bcrypt/KDF, request size và xử lý an toàn |

Ví dụ JavaScript:

~~~javascript
const text = '🔐';

console.assert(text.length === 2);                 // UTF-16 code units
console.assert([...text].length === 1);            // Code points
console.assert(Buffer.byteLength(text, 'utf8') === 4); // UTF-8 bytes
~~~

Với chuỗi kết hợp nhiều code point thành **một grapheme cluster**, ngay cả `[...text].length` cũng không bằng số ký tự người dùng cảm nhận. Việc dùng `input.maxLength = 72` trong UI không bảo đảm số byte UTF-8 tối đa là 72, và cũng không đủ để bảo vệ bcrypt khỏi trường hợp xử lý dài hơn giới hạn byte.

### Không được âm thầm cắt ký tự

Một hệ thống có giới hạn nội bộ về byte đầu vào có thể **từ chối đầu vào quá giới hạn kèm thông điệp rõ**, nhưng không nên tự cắt mật khẩu và ghi hash từ phần đầu mà người dùng không biết. Việc cắt có thể khiến hai mật khẩu khác nhau ở phần đuôi **được coi là giống nhau**.

Đối với nhiều thư viện bcrypt truyền thống, chỉ **72 byte đầu vào** được xử lý. Với 18 ký tự emoji `🔐`, UTF-8 chiếm \(18 \times 4 = 72\) byte; một ký tự thêm phía sau có thể nằm **hoàn toàn ngoài vùng bcrypt xử lý**, nếu thư viện tự cắt.

~~~javascript
const first72Bytes = '🔐'.repeat(18);
const a = first72Bytes + 'A';
const b = first72Bytes + 'B';

console.assert(Buffer.byteLength(first72Bytes, 'utf8') === 72);
console.assert(Buffer.byteLength(a, 'utf8') === 73);
console.assert(Buffer.byteLength(b, 'utf8') === 73);
~~~

**Trong các triển khai bcrypt có cắt tại 72 byte**, `a` và `b` có thể được xử lý giống nhau, vì khác biệt nằm ngoài phần được xét. Không thể khắc phục bằng cách so hai chuỗi hash sau khi thư viện đã cắt; cần xử lý theo policy và thư viện thực tế. Khi hỗ trợ Unicode dài, ưu tiên KDF phù hợp và giới hạn đầu vào rõ ràng; với legacy bcrypt phải có kế hoạch tương thích an toàn.

## 7. Kiến trúc xử lý mật khẩu từ client tới password KDF

Backend phải là nơi **thực thi chính sách có thẩm quyền**. Frontend có thể hướng dẫn người dùng, nhưng không được là lớp duy nhất áp dụng normalization hoặc giới hạn byte.

~~~mermaid
flowchart TD
    A["Người dùng nhập hoặc paste mật khẩu"] --> B["Client giữ nguyên dữ liệu, không trim/casefold tùy tiện"]
    B --> C["Truyền qua TLS, request có giới hạn kích thước"]
    C --> D["Server xác định mục đích: tạo mới hay verify"]
    D --> E{"Tạo credential mới?"}
    E -->|Có| F["Chính sách byte/normalization hiện hành"]
    E -->|Không| G["Chính sách byte/normalization theo bản ghi đã lưu"]
    F --> H["Kiểm tra byte/Unicode, mã hóa UTF-8 theo policy"]
    G --> H
    H --> I{"Tạo hash hay xác minh?"}
    I -->|Tạo| J["KDF.hash: salt CSPRNG mới + cost hiện hành"]
    I -->|Xác minh| K["KDF.verify: salt/cost đã lưu"]
    J --> L["Lưu hash và encodingPolicyId"]
    K --> M["Kết quả đúng/sai; kiểm tra MFA và phiên"]
~~~

### Tránh xử lý hai lần

Nếu frontend đã gọi `normalize('NFC')` và backend lại gọi `normalize('NFKC')`, không còn một chính sách đơn nhất. Nếu frontend trim còn backend không, hash được tạo từ chuỗi **đã bị cắt trước khi server có cơ hội nhận biết**.

Tốt hơn là:

- Frontend **không tự sửa mật khẩu**, trừ khi một bước thuộc policy có lý do rõ ràng và được hiển thị.
- Backend áp dụng quy tắc chung cho **mọi endpoint** liên quan đến password.
- Dữ liệu credential lưu `passwordEncodingPolicyId` hoặc một metadata tương đương để verify bản ghi cũ đúng cách.
- Không để client gửi `normalization=NFC` rồi tự quyết định thuật toán xác minh. Server xác định từ policy và credential đáng tin cậy.

### Ảnh hưởng từ trình duyệt, IME và bàn phím

Trên thiết bị di động, bộ gõ và tính năng sửa văn bản tự động có thể thay ký tự khi người dùng không nhận ra. Ô nhập mật khẩu nên tránh autocorrect/autocapitalize không phù hợp, hỗ trợ paste/autofill/trình quản lý mật khẩu và không cấm người dùng xem lại mật khẩu khi cần trong điều kiện riêng tư.

Với **IME** (Input Method Editor), cần tránh gửi form hoặc chạy validation làm mất dữ liệu giữa lúc người dùng đang ghép ký tự. Thay đổi mật khẩu khi sự kiện composition chưa hoàn tất có thể tạo hash từ chuỗi chưa đầy đủ.

**UX không tự làm thay chính sách backend.** Một ô `type=password` chỉ che nội dung hiển thị, không bảo đảm chuỗi đến server đã ổn định hay được xử lý giống tất cả endpoint khác.

## 8. Ví dụ JavaScript: kiểm chứng byte và normalization

Đoạn sau là ví dụ có thể chạy bằng Node.js để quan sát hành vi của chuỗi Unicode. Chỉ dùng **chuỗi minh họa**, không log mật khẩu người dùng thực tế.

~~~javascript
import assert from 'node:assert/strict';

const composed = 'caf\u00E9';
const decomposed = 'cafe\u0301';

assert.notEqual(composed, decomposed);
assert.notDeepEqual(
  Buffer.from(composed, 'utf8'),
  Buffer.from(decomposed, 'utf8'),
);

assert.equal(composed.normalize('NFC'), decomposed.normalize('NFC'));
assert.deepEqual(
  Buffer.from(composed.normalize('NFC'), 'utf8'),
  Buffer.from(decomposed.normalize('NFC'), 'utf8'),
);

assert.equal(Buffer.byteLength(composed, 'utf8'), 5);
assert.equal(Buffer.byteLength(decomposed, 'utf8'), 6);

assert.equal('\uFF21'.normalize('NFKC'), 'A');
assert.notEqual('\uFF21', 'A');

const withSpaces = '  long passphrase  ';
assert.notEqual(withSpaces, withSpaces.trim());
~~~

Khi xây các phép thử như thế này, điều cần kiểm chứng là **hợp đồng xử lý dữ liệu**: registration và verification phải cùng ánh xạ đầu vào sang byte theo phiên bản chính sách đã ghi. Không nên chỉ kiểm tra giao diện xuất hiện cùng số dấu chấm.

### Phát hiện chuỗi UTF-16 không hợp lệ

Một chuỗi JavaScript có thể chứa **surrogate không ghép cặp** (unpaired surrogate), không phải một chuỗi Unicode scalar value hợp lệ. Một số API mã hóa UTF-8 có thể thay nó bằng ký tự thay thế `U+FFFD`. Nếu hệ thống âm thầm làm vậy, nhiều chuỗi không hợp lệ có thể bị biến thành cùng byte.

Đối với ứng dụng yêu cầu chính sách byte xác định, nên **từ chối dữ liệu Unicode không hợp lệ** thay vì thay thế im lặng. Ví dụ hàm kiểm tra ở tầng JavaScript:

~~~javascript
function assertWellFormedUtf16(value) {
  for (let i = 0; i < value.length; i++) {
    const current = value.charCodeAt(i);
    if (current >= 0xD800 && current <= 0xDBFF) {
      if (i + 1 >= value.length) {
        throw new Error('Invalid Unicode input');
      }
      const next = value.charCodeAt(++i);
      if (next < 0xDC00 || next > 0xDFFF) {
        throw new Error('Invalid Unicode input');
      }
    } else if (current >= 0xDC00 && current <= 0xDFFF) {
      throw new Error('Invalid Unicode input');
    }
  }
}
~~~

Đây là kiểm tra minh họa cho chuỗi UTF-16 JavaScript. Những framework nhận HTTP byte cần xác định chính sách **giải mã UTF-8 sai** ở tầng transport/parser trước khi nội dung trở thành string; không được giả định mọi runtime tự xử lý cùng một cách.

## 9. Ví dụ chính sách phiên bản hóa và sử dụng Argon2id

Ví dụ Node.js dưới đây minh họa hai thế hệ xử lý password:

- `utf8_raw_v0`: hệ thống cũ mã hóa chuỗi thành UTF-8 **không chuẩn hóa**.
- `utf8_nfc_v1`: hệ thống mới chuẩn hóa NFC rồi mã hóa thành UTF-8.

Tên các phiên bản là ví dụ, không phải một tiêu chuẩn toàn cầu. Bản ghi đã lưu phải gắn với **một chính sách thực sự tồn tại** trong code.

~~~javascript
import argon2 from 'argon2';

const MAX_PASSWORD_BYTES = 4096; // Giới hạn minh họa cho tài nguyên.
const CURRENT_POLICY_ID = 'utf8_nfc_v1';
const ARGON2_POLICY = {
  type: argon2.argon2id,
  memoryCost: 65_536,
  timeCost: 3,
  parallelism: 1,
};

function assertWellFormedUtf16(value) {
  for (let i = 0; i < value.length; i++) {
    const ch = value.charCodeAt(i);
    if (ch >= 0xD800 && ch <= 0xDBFF) {
      if (i + 1 >= value.length) throw new Error('Invalid Unicode input');
      const low = value.charCodeAt(++i);
      if (low < 0xDC00 || low > 0xDFFF) {
        throw new Error('Invalid Unicode input');
      }
    } else if (ch >= 0xDC00 && ch <= 0xDFFF) {
      throw new Error('Invalid Unicode input');
    }
  }
}

function passwordBytes(input, policyId) {
  if (typeof input !== 'string') throw new TypeError('Password must be a string');
  assertWellFormedUtf16(input);

  // Chặn kích thước lớn ngay cả trước normalization.
  if (Buffer.byteLength(input, 'utf8') > MAX_PASSWORD_BYTES) {
    throw new Error('Password input exceeds supported size');
  }

  let prepared;
  switch (policyId) {
    case 'utf8_raw_v0':
      prepared = input;
      break;
    case 'utf8_nfc_v1':
      prepared = input.normalize('NFC');
      break;
    default:
      throw new Error('Unsupported stored password encoding policy');
  }

  const bytes = Buffer.from(prepared, 'utf8');
  if (bytes.length > MAX_PASSWORD_BYTES) {
    throw new Error('Prepared password exceeds supported size');
  }
  return bytes;
}

export async function createPasswordCredential(newPassword) {
  const bytes = passwordBytes(newPassword, CURRENT_POLICY_ID);
  // Thư viện tự sinh salt ngẫu nhiên mới cho Argon2id.
  const hash = await argon2.hash(bytes, ARGON2_POLICY);
  return { passwordHash: hash, encodingPolicyId: CURRENT_POLICY_ID };
}

export async function verifyPasswordCredential(candidate, credential) {
  // encodingPolicyId phải đến từ bản ghi/server policy đáng tin.
  const bytes = passwordBytes(candidate, credential.encodingPolicyId);
  // Thư viện đọc m/t/p và salt từ chuỗi Argon2id đã lưu.
  return argon2.verify(credential.passwordHash, bytes);
}
~~~

Đây là **ví dụ giáo dục**, không phải endpoint production. Nó không thể hiện request size limit ở gateway, chọn KDF cũ theo allowlist, recent authentication, MFA, giới hạn số tác vụ Argon2id đồng thời, xử lý lỗi database hay cập nhật CAS. Giá trị `4096 byte` và tham số Argon2id trong code chỉ là ví dụ, **không phải con số bắt buộc cho mọi hệ thống**. Thư viện phải được kiểm tra khả năng nhận `Buffer` và hành vi encoding trong đúng phiên bản đang dùng.

**Giới hạn phạm vi:** hàm `passwordBytes` **không trim**, **không lowercase**, không xóa ký tự vô hình và không xóa dấu tiếng Việt. Điều duy nhất khác giữa hai phiên bản là chính sách Unicode NFC. Nơi gọi phải luôn xác định đúng phiên bản; không được dùng `CURRENT_POLICY_ID` để verify hash legacy.

### Khi nào gọi hash và khi nào gọi verify?

~~~text
CREATE / CHANGE / RESET PASSWORD:
  bytes = passwordBytes(input, CURRENT_POLICY_ID)
  passwordHash = KDF.hash(bytes)      # Salt CSPRNG mới
  store { passwordHash, encodingPolicyId }

LOGIN / VERIFY CURRENT PASSWORD:
  record = readCredential(accountId)
  bytes = passwordBytes(input, record.encodingPolicyId)
  matched = KDF.verify(record.passwordHash, bytes)
  # Không sinh salt mới và không sửa quy tắc theo cảm nhận.
~~~

Không được chạy `KDF.hash(candidate)` với salt mới rồi so chuỗi với `storedHash`; **hai hash có salt khác nhau thường khác nhau dù mật khẩu đúng**.

## 10. Thiết kế lại chính sách mà không làm mất khả năng đăng nhập

Giả sử một ứng dụng đã lưu hàng triệu hash với **raw UTF-8**, sau đó muốn áp dụng NFC vì nhu cầu nhập liệu đa nền tảng. Nếu thay code verify toàn bộ sang NFC ngay lập tức, những mật khẩu có khác biệt tổ hợp ký tự có thể không còn khớp hash cũ.

### Cách sai: đổi đồng loạt một helper

~~~text
Trước:
  stored = KDF(UTF8(rawPassword), oldSalt, oldCost)

Sau khi deploy:
  verify = KDF(UTF8(NFC(submittedPassword)), oldSalt, oldCost)
~~~

Nếu bản ghi cũ được tạo từ dạng **NFD** nhưng phép verify mới luôn dùng NFC, mật khẩu nhìn giống hoặc được nhập y hệt dạng NFD có thể không khớp nữa.

### Cách đúng: xác minh theo phiên bản bản ghi

1. **Tài liệu hóa chính xác hành vi legacy**, kể cả việc đã từng trim, lowercase, encode hoặc bcrypt truncation ngoài ý muốn.
2. **Gắn version/metadata** cho những bản ghi mà nguồn gốc và quy tắc xử lý được biết chắc chắn; nếu không rõ, phân loại là trường hợp cần xử lý riêng.
3. Khi đăng nhập, **verify theo chính sách đã tạo hash**. Không thử vô hạn các normalization và charset để đoán ra mật khẩu.
4. Sau khi xác minh hợp lệ và hoàn thành yêu cầu MFA/chính sách, **đánh giá việc chuyển sang policy mới**. Nếu chuyển đổi thay đổi tập chuỗi được chấp nhận, có thể cần người dùng xác nhận hoặc đặt mật khẩu mới để tránh thay đổi bí mật ngoài ý muốn.
5. Tạo hash mới bằng **salt mới và work factor hiện hành**, ghi encoding policy mới và cập nhật credential có điều kiện theo version/CAS.
6. Nếu người dùng không còn biết mật khẩu hoặc không thể xác minh legacy an toàn, dùng **đường reset mật khẩu có quyền khôi phục phù hợp**.
7. Giám sát lỗi đăng nhập sau deployment mà **không log mật khẩu**, có rollback/feature flag cho những phần không làm yếu xác thực.

### Chuyển đổi ngầm có thể mở rộng những giá trị được chấp nhận

Sau khi rehash từ `raw_v0` sang `nfc_v1`, hai chuỗi canonically equivalent trước đây khác byte có thể đều được chấp nhận. Đó là một **thay đổi hành vi xác thực**, dù mật khẩu gốc do người dùng gõ lúc chuyển đổi không đổi. Với NFKC, tập các chuỗi được gộp có thể rộng hơn.

Vì vậy, không nên tự động migration bất kỳ policy nào chỉ vì code vẫn trả `verify == true`. Quyết định có cho phép những tương đương mới hay yêu cầu đổi mật khẩu cần được đánh giá theo mức nhạy cảm và giao diện người dùng. Nếu chỉ muốn nâng cost KDF mà giữ nguyên semantics của mật khẩu, **có thể rehash theo cùng encoding policy cũ** trước rồi chuyển policy trong một đợt có kiểm soát.

### Không bao giờ tự “giải mã” hash để sửa Unicode

Password hash một chiều không thể giải mã để lấy plaintext. Khi chỉ có database cũ:

~~~text
storedHash = Argon2id(UTF8(rawPassword), saltOld, paramsOld)
~~~

ứng dụng **không thể biến** nó thành hash mới `Argon2id(UTF8(NFC(rawPassword)), saltNew, paramsNew)` mà không biết password đầu vào hợp lệ. Nếu băm chuỗi `storedHash` lần nữa rồi coi đó là mật khẩu mới, giao thức sẽ sai và không xóa được rủi ro hash cũ từng bị lộ.

## 11. Đừng thử nhiều biến thể mật khẩu một cách tùy tiện

Một cách “chữa lỗi nhanh” thường thấy:

~~~text
try verify(rawPassword)
if false: try verify(trim(rawPassword))
if false: try verify(lowercase(rawPassword))
if false: try verify(NFC(rawPassword))
if false: try verify(NFKC(rawPassword))
...
~~~

Lối xử lý này nguy hiểm vì:

- Có thể **mở rộng tập mật khẩu đúng** ngoài điều người dùng đã đặt.
- Gây thêm các phép KDF đắt đỏ, tăng nguy cơ DoS hoặc timing differences.
- Làm hệ thống không biết chính xác policy nào đã xác minh thành công.
- Có thể vô tình chấp nhận một mật khẩu bị thay đổi theo cách người dùng không mong muốn.
- Làm phức tạp rehash, audit và khắc phục sự cố khi hash bị lộ.

Nếu bắt buộc hỗ trợ một số encoding legacy, hãy dùng **metadata rõ ràng và danh sách biến thể được phê duyệt cho đúng nhóm bản ghi**, ưu tiên chuyển đổi khi người dùng xác thực hợp lệ. Không để request client tự chỉ định chuỗi fallback hoặc chạy mọi phép transform trong thư viện chung.

### Phân biệt policy chuyển đổi và nhập sai mật khẩu

Không nên tự đoán “người dùng chắc muốn bỏ dấu tiếng Việt” khi verify thất bại. Password manager có thể lưu dãy byte chính xác đã tạo. Hãy cung cấp đường khôi phục rõ ràng thay vì biến các mật khẩu khác nhau thành cùng một bí mật mà người dùng không biết.

## 12. Các ký tự khó nhìn và confusables

Unicode có những ký tự không hiển thị rõ, ký tự điều khiển định dạng, ký tự kết hợp và các ký tự từ bảng chữ cái khác nhau trông tương tự. Ví dụ chữ Latin `a` và một ký tự gần giống trong bảng chữ cái khác có thể nhìn tương tự, nhưng là các code point khác.

**Normalization không giải quyết mọi trường hợp nhìn giống nhau** (*confusables*). NFC/NFD chỉ chuẩn hóa theo quy tắc Unicode; NFKC có thể gộp một số ký tự tương thích nhưng **không phải bộ phát hiện mọi ký tự giả dạng**.

Những nguyên tắc thực tế:

- Không tự bỏ toàn bộ ký tự zero-width hoặc ký tự định dạng, vì một số tổ hợp emoji/ngôn ngữ cần chúng để hiển thị đúng.
- Không tự đổi dấu nháy cong/thẳng hoặc các dấu kết hợp; nếu chính sách cấm một nhóm ký tự, phải **từ chối rõ ràng** khi tạo mật khẩu mới thay vì thay lén.
- Cân nhắc thông báo không tiết lộ plaintext để người dùng biết input chứa khoảng trắng đầu/cuối hoặc dấu điều khiển khó nhìn **tại thời điểm tạo**, nếu điều đó giúp tránh khóa tài khoản.
- Không xuất password vào log, analytics hoặc ticket “để debug Unicode”.
- Trong hỗ trợ khách hàng, **không yêu cầu người dùng đọc hoặc gửi mật khẩu**; dùng luồng reset hoặc công cụ kiểm tra với dữ liệu giả lập.

Đối với **username và email**, chính sách so sánh có thể khác, thậm chí phải casefold/normalize theo quy tắc định danh. **Không mang quy tắc đó sang password**. Hai trường cùng nằm trong biểu mẫu login nhưng có semantics và mô hình đe dọa khác nhau.

## 13. Độ dài và ngân sách tài nguyên cho Unicode password

Độ dài Unicode có thể thay đổi khi chuẩn hóa. Một số ký tự được phân tách thành nhiều code point; một số tổ hợp được kết hợp; UTF-8 byte count có thể tăng hoặc giảm. Vì thế cần giới hạn và kiểm thử:

1. **Request size trước khi parse** để chống payload khổng lồ.
2. **Kiểu dữ liệu**: chỉ nhận định dạng password phù hợp, không để mảng/object bị ép sang chuỗi tùy ý.
3. **Tính hợp lệ của encoding/Unicode** theo quy tắc server.
4. **Kích thước byte trước khi chuẩn hóa**, tránh request lớn làm cạn tài nguyên.
5. **Kích thước byte sau khi chuẩn hóa** theo giới hạn của thư viện/password policy.
6. **Giới hạn số phép KDF đồng thời**, vì Argon2id/scrypt có thể tốn RAM đáng kể.
7. **Chính sách lỗi nhất quán** cho đăng ký/đổi/reset; đối với login, không tiết lộ account có tồn tại hay không.

Giới hạn tối đa nên đủ rộng cho passphrase và trình quản lý mật khẩu nhưng hợp với ngân sách dịch vụ. Không dùng giới hạn byte 72 của bcrypt làm quy định chung rằng mọi KDF chỉ cho phép 72 byte. Với Argon2id/scrypt/PBKDF2, tham số và policy riêng phải được benchmark.

### Ví dụ điều phối KDF

~~~text
HTTP request-size limit
      |
      v
Validate input type and Unicode / encoding policy
      |
      v
Bounded byte-size checks and prepare passwordBytes
      |
      v
Acquire KDF permit (CPU/RAM concurrency limit)
      |
      v
KDF.hash or KDF.verify
      |
      v
Release KDF permit, handle result securely
~~~

**Không tự hạ work factor hoặc đổi từ Argon2id sang SHA-256 nhanh khi đầu vào Unicode phức tạp hay tải cao.** Giải pháp là admission control và xử lý input an toàn, không làm password hash yếu đi.

## 14. Đảm bảo nhất quán giữa các thao tác trong vòng đời

Một ứng dụng có ít nhất bốn đường tạo/đối chiếu password:

| Đường | Cách dùng encoding policy | Cách dùng salt và work factor |
|---|---|---|
| **Đăng ký** | Chuẩn hóa/mã hóa theo policy hiện hành, lưu version | Hash mới, **salt CSPRNG mới**, cost hiện hành |
| **Đăng nhập** | Chuẩn hóa/mã hóa theo **policy của bản ghi lưu** | Verify với **salt/cost đã lưu**, không sinh salt mới |
| **Đổi mật khẩu** | Mật khẩu hiện tại dùng policy cũ; mật khẩu mới dùng policy hiện hành | Verify hash cũ trước, hash mật khẩu mới với salt mới và cost hiện hành |
| **Đặt lại mật khẩu** | Mật khẩu mới dùng policy hiện hành sau khi đã xác minh quyền reset | Hash mới với salt mới; token reset có TTL/single-use |
| **Rehash sau login** | Quyết định rõ dùng policy cũ hay chuyển policy sau xác thực thành công | Dùng plaintext vừa được verify đúng để tạo hash thay thế, CAS |
| **Kiểm tra mật khẩu đã lộ** | Phải nhất quán với quy tắc đánh giá được phê duyệt | Không tự làm thay đổi byte dùng cho KDF hoặc gửi plaintext bên thứ ba tùy tiện |

Một lỗi dễ bỏ sót: luồng đăng ký gọi `NFC`, luồng đăng nhập gọi `NFKC`, còn luồng reset gọi `trim`. Bộ kiểm thử chỉ dùng ASCII có thể **không phát hiện** lỗi này. Phải dùng dữ liệu Unicode thực tế và xác minh ở **tất cả endpoint**.

### Khi đổi mật khẩu, “cùng mật khẩu” cần được định nghĩa theo policy

Giả sử hệ thống yêu cầu mật khẩu mới **khác mật khẩu hiện tại**. Nếu salt mới làm hash mới khác hash cũ, điều đó không chứng minh hai bí mật khác nhau. Quy tắc đúng cần kiểm tra **giá trị sau khi áp dụng chính sách so sánh của credential đang dùng**, hoặc xét riêng việc người dùng chuyển sang policy Unicode mới.

Nếu chỉ kiểm tra equality của raw strings trong khi KDF mới dùng NFKC, hai raw strings khác nhau có thể lại **được hash thành cùng một đầu vào**. Đây là một ví dụ phải thiết kế logic “không dùng lại” bằng **ngữ nghĩa mật khẩu được KDF thực sự chấp nhận**, không chỉ bằng sự khác biệt hiển thị.

## 15. Timing và account enumeration không được bị bỏ qua

Nếu ứng dụng thử nhiều biến thể Unicode khi một tài khoản tồn tại, nhưng trả lỗi ngay cho tài khoản không tồn tại, tổng latency có thể khác biệt rõ. Ngay cả với primitive so sánh digest constant-time, những nhánh sau vẫn có thể lộ thông tin:

- Có hay không bản ghi tài khoản.
- Bản ghi dùng normalization policy cũ hay mới.
- KDF legacy có work factor thấp hay Argon2id hiện hành.
- Nhánh Unicode input sai bị xử lý trước/sau truy vấn account.

Thiết kế nên phối hợp phản hồi đăng nhập trung tính, rate limit, kiểm soát KDF và đánh giá timing thực tế. Một **dummy credential** có thể giảm chênh lệch cho tài khoản không tồn tại trong một số mô hình nhưng phải được giới hạn CPU/RAM. **Không thử hàng loạt normalizations chỉ để “tăng khả năng đăng nhập thành công”**.

Khác biệt giữa account không tồn tại và mật khẩu sai có thể được khai thác để **liệt kê tài khoản**. Nhưng không nên giải quyết bằng một chuỗi `sleep` tùy ý rồi tuyên bố toàn bộ endpoint constant-time; cần phân tích các nhánh và bảo vệ ở mức hệ thống.

## 16. Không nhầm lỗi encoding với lỗi mật mã

Khi người dùng báo “mật khẩu đúng nhưng không đăng nhập được”, những nguyên nhân khả dĩ bao gồm:

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán an toàn |
|---|---|---|
| Lỗi chỉ xuất hiện với tiếng Việt có dấu | NFC/NFD khác nhau; client/server xử lý khác | Dùng **mật khẩu giả lập**, test vector có code point rõ |
| Lỗi xuất hiện trên một hệ điều hành | IME, autocorrect, cách encode hoặc framework không nhất quán | Kiểm thử đa nền tảng bằng dữ liệu không nhạy cảm |
| Lỗi khi paste từ password manager | Bị trim, biến đổi dấu nháy, ký tự xuống dòng hoặc sanitizer | Kiểm tra pipeline trên bản dựng/test account, không thu plaintext |
| Lỗi với mật khẩu dài chứa emoji | Byte length vượt giới hạn hoặc bcrypt truncation | So độ dài UTF-8 và policy, test vùng biên |
| Lỗi sau khi nâng cấp runtime | Quy tắc mã hóa/normalization hoặc code đường nhập thay đổi | So sánh behavior của test vectors và encodingPolicyId |
| Chỉ tài khoản cũ gặp lỗi | Thiếu metadata hoặc thay policy verify cho legacy | Xem schema/version, hỗ trợ legacy có kiểm soát |
| Cùng mật khẩu được xác minh ở web nhưng sai trên mobile | Hai client biến đổi đầu vào khác nhau | Backend hóa policy; so sánh trên dữ liệu test |

**Không bật logging plaintext password** khi điều tra. Những log như email + password, password bytes hex, “chuỗi trước/sau normalize” đều là bí mật có thể dẫn đến chiếm quyền. Có thể log **mã lỗi không nhạy cảm**, version policy, độ dài theo bucket an toàn hoặc kết quả thử nghiệm trong môi trường test, nhưng phải đánh giá quyền riêng tư và tránh các metadata dùng để suy ra mật khẩu.

## 17. Những lỗi thiết kế cần tránh

| Sai lầm | Tác hại | Cách sửa |
|---|---|---|
| Gọi `trim()` trước khi hash mật khẩu | Bỏ khoảng trắng không được người dùng đồng ý | Giữ nguyên theo policy, hoặc từ chối rõ nếu bị cấm |
| Lowercase password vì email được lowercase | Giảm khả năng phân biệt bí mật và làm sai verify | Tách xử lý identifier khỏi password |
| Client dùng NFC nhưng backend dùng NFKC | Không có quy tắc byte duy nhất | Backend thực thi một policy được phiên bản hóa |
| Chuyển từ raw UTF-8 sang NFC mà không migration | Một số hash cũ không còn verify được | Giữ encodingPolicyId legacy, rehash có kiểm soát |
| Thử raw/trim/lowercase/NFC/NFKC hàng loạt ở login | Mở rộng tập mật khẩu được chấp nhận, tăng chi phí | Verify theo chính sách lưu và allowlist rõ |
| Chỉ so hash mới và cũ để biết mật khẩu khác nhau | Salt mới làm hash khác dù plaintext giống | Kiểm tra sự tương đương theo chính sách KDF |
| Dùng `string.length` làm giới hạn byte của bcrypt | UTF-16 code units khác UTF-8 bytes | Dùng byte length và xử lý 72-byte đúng |
| Truncate mật khẩu khi vượt giới hạn | Hai chuỗi khác nhau có thể được chấp nhận như nhau | Từ chối có kiểm soát, không cắt ngầm |
| Tự xóa ký tự vô hình/ZWJ | Phá mật khẩu hoặc emoji một cách bất ngờ | Chính sách Unicode rõ, không thay lén |
| Tự sửa dấu tiếng Việt | Thay bí mật đầu vào và gây lỗi | Không dùng sanitizer cho nội dung tìm kiếm |
| Dùng charset mặc định theo hệ điều hành | Khác biệt byte giữa dịch vụ | Chọn UTF-8/encoding cụ thể, version |
| Thay các chuỗi Unicode không hợp lệ bằng `U+FFFD` âm thầm | Nhiều input lỗi có thể thành cùng password bytes | Từ chối đầu vào không hợp lệ theo policy |
| Không giới hạn dữ liệu dài trước normalization/KDF | Tăng tải CPU/RAM, nguy cơ DoS | Giới hạn request, pre/post byte, KDF pool |
| Đổi normalization khi chỉ muốn tăng KDF cost | Vừa nâng cost vừa thay ngữ nghĩa password | Tách migration encoding và migration hash |
| Log password để “debug Unicode” | Lộ bí mật qua log/backup | Dùng test vector tổng hợp, log metadata an toàn |
| Đổi NFKC rồi nói đây chỉ là sửa UI | Có thể gộp nhiều chuỗi trước đây phân biệt | Đánh giá và phiên bản hóa như thay đổi credential policy |
| Hash mật khẩu qua SHA-256 trực tiếp vì UTF-8 phức tạp | Hash quá nhanh, dễ dò offline | KDF chuyên dụng có salt và cost |
| Rehash hash cũ mà không có password hợp lệ | Không tạo được hash chuẩn của plaintext | Xác minh từ input đúng hoặc reset an toàn |

## 18. Tình huống thực hành

### Tình huống A — Cùng chữ “é”, nhưng không đăng nhập được

Một người đăng ký bằng `caf\u00E9` và đăng nhập bằng `cafe\u0301`, hai dạng nhìn gần giống. Hệ thống dùng raw UTF-8 và không chuẩn hóa.

**Phân tích:** Byte khác nhau. Nếu policy là raw UTF-8, verify không thể tự coi hai chuỗi bằng nhau. Nếu sản phẩm muốn chấp nhận tương đương chuẩn tắc, cần chọn NFC nhất quán cho credential mới và có kế hoạch migration cho bản ghi cũ, không chỉ chèn `normalize` vào endpoint login.

### Tình huống B — Đăng ký tự động bỏ dấu cách cuối

Frontend đăng ký gọi `password.trim()` để “làm sạch dữ liệu”, nhưng app mobile đăng nhập gửi nguyên chuỗi. Người dùng dùng một passphrase kết thúc bằng khoảng trắng.

**Phân tích:** Hash đăng ký được tạo từ chuỗi đã bị cắt. Bản mobile gửi input có byte khác nên verify sai. Không dùng `trim()` cho password nếu policy không định nghĩa. Kiểm thử cả leading/trailing spaces và các đường khác nhau.

### Tình huống C — Đổi chính sách sang NFKC mà không thông báo

Một sản phẩm muốn “chuẩn hóa mạnh” và chuyển tất cả password sang NFKC khi login, dù database lưu từ raw UTF-8. Một số người dùng đặt ký tự fullwidth hoặc ký hiệu tương thích.

**Phân tích:** NFKC có thể gộp các giá trị mà trước đây người dùng coi là khác. Tài khoản cũ có thể không verify được; những tài khoản được chuyển đổi có thể chấp nhận nhiều biểu diễn. Cần version, đánh giá bảo mật, chính sách chuyển đổi và có thể yêu cầu người dùng chủ động đặt mật khẩu mới.

### Tình huống D — Bcrypt 72 ký tự hay 72 byte?

Một nhóm đặt `maxLength=72` trong form, sau đó nghĩ mọi password đều nằm trong giới hạn bcrypt. Người dùng nhập nhiều emoji.

**Phân tích:** JavaScript length đếm UTF-16 code unit, không phải UTF-8 byte. Phải đo theo byte và hiểu chính xác thư viện có cắt tại 72 byte hay không. Không cắt ngầm và không chấp nhận những mật khẩu khác nhau sau byte 72 như thể khác bí mật.

### Tình huống E — Password manager và iOS/Android cho kết quả khác

Người dùng copy một mật khẩu có dấu kết hợp từ password manager. Trên web đăng nhập được, trên app điện thoại thì không. Bộ gõ thiết bị có thể thay Unicode hoặc app áp dụng sanitizer riêng.

**Phân tích:** Cần test vector cố định ở client và backend, kiểm tra UTF-8 bytes cùng normalization policy. Không hỏi người dùng gửi plaintext password hoặc chụp màn hình bí mật. Khắc phục ở đường xử lý chứ không thử tự sửa mật khẩu đoán mò.

### Tình huống F — Rehash theo policy mới sau đăng nhập thành công

Tài khoản legacy dùng `utf8_raw_v0`. Người dùng nhập đúng password cũ, backend muốn rehash sang `utf8_nfc_v1` với Argon2id cost hiện hành.

**Phân tích:** Có đủ plaintext trong ngữ cảnh xác minh để **tạo hash mới**, nhưng việc chuyển normalization có thể thay đổi tập biểu diễn được chấp nhận. Cần đánh giá/ủy quyền theo policy, có thể yêu cầu người dùng đặt lại mật khẩu rõ ràng. Nếu chỉ cần nâng KDF cost, có thể giữ encoding legacy và chuyển đổi Unicode trong giai đoạn riêng. Cập nhật credential có CAS để không ghi đè password mới của request khác.

### Tình huống G — “Khác hash” được coi là không dùng lại mật khẩu

Khi người dùng đổi mật khẩu, ứng dụng tạo hash mới với salt mới, thấy hash khác và bỏ qua kiểm tra không dùng lại password đã lộ.

**Phân tích:** Salt mới luôn có thể tạo hash khác. Nếu chính sách yêu cầu bí mật mới, phải đánh giá sự tương đương của candidate với mật khẩu cũ theo policy, hoặc xác minh với hash cũ trong ngữ cảnh được bảo vệ; không so hai encoded hashes khác salt.

### Tình huống H — Một helper chung chuẩn hóa email và password

Backend có hàm `normalizeLoginInput()` gồm `trim().toLowerCase().normalize('NFKC')` và dùng cho cả email lẫn password.

**Phân tích:** Identifier và password có semantics khác nhau. Tách `normalizeIdentifier` và `preparePasswordBytes`, chọn chính sách mật khẩu độc lập, lưu version theo credential và kiểm thử mọi endpoint.

### Tình huống I — Server tự thay ký tự lỗi khi decode

Một client gửi UTF-8 không hợp lệ. Parser tự thay byte lỗi bằng ký tự `U+FFFD`, rồi backend hash chuỗi đã thay mà không báo.

**Phân tích:** Kết quả không còn là bí mật mà client định gửi; nhiều chuỗi lỗi có thể cùng được thay thành một giá trị. Cần quyết định chính sách từ tầng transport và **từ chối đầu vào không hợp lệ** thay vì biến đổi âm thầm khi tạo mật khẩu.

### Tình huống J — Mật khẩu có ký tự tương tự nhau từ các bảng chữ cái

Người dùng tạo password với chữ cái từ hai bảng chữ cái khác nhau trông gần giống. Nhóm phát triển muốn tự “sửa homoglyph” ở login để đỡ người dùng nhập sai.

**Phân tích:** Unicode normalization không phải bộ phát hiện confusable tổng quát. Tự sửa ở login có thể tạo một mạng lưới tương đương không kiểm soát, làm yếu ngữ nghĩa password. Nếu chính sách cần hạn chế ký tự nào, đánh giá ở bước tạo mật khẩu và thông báo rõ; không thay nội dung khi verify.

## 19. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Raw UTF-8 của `caf\u00E9` và `cafe\u0301` | Byte khác nhau; verify theo đúng raw policy đã lưu |
| Hai dạng trên dưới NFC | Có cùng byte chuẩn hóa, nếu policy định nghĩa NFC |
| Hai dạng trên dưới NFD | Có cùng dạng phân tách, nếu policy định nghĩa NFD |
| Ký tự fullwidth `Ａ` dưới NFKC | Có thể ánh xạ thành `A` theo chuẩn tương thích |
| `①` dưới NFKC | Có thể ánh xạ thành `1`; kiểm tra khả năng gộp mật khẩu |
| Mật khẩu có khoảng trắng đầu/cuối | Không bị trim âm thầm |
| Mật khẩu có hai khoảng trắng liên tiếp | Không bị gộp thành một |
| Mật khẩu khác nhau ở hoa/thường | Không bị lowercase theo helper identifier |
| Mật khẩu có dấu tiếng Việt và dấu kết hợp | Không tự xóa dấu; quy tắc Unicode nhất quán |
| Mật khẩu có ZWJ/emoji kết hợp | Không bị xóa ký tự định dạng tùy tiện |
| Mật khẩu có emoji surrogate pair hợp lệ | Mã hóa UTF-8 đúng và tính byte length đúng |
| Chuỗi chứa unpaired surrogate hoặc UTF-8 lỗi | Bị xử lý theo policy rõ ràng, không tự sửa âm thầm |
| Giới hạn UTF-8 trước và sau normalization | Không cho đầu vào vượt giới hạn tài nguyên hoặc cắt ngầm |
| Bcrypt dài trên 72 byte | Không xem hai suffix khác nhau là mật khẩu tách biệt nếu thư viện cắt; có kiểm soát |
| Registration web và mobile cùng test vector | Tạo byte theo cùng policy, hash/verify tương thích |
| Login web/mobile/password manager | Không có biến đổi client khác nhau ngoài policy |
| Reset password dùng Unicode | Hash mới với policy hiện hành, salt mới, verify hợp lệ |
| Change password: old và new khác policy | Verify old bằng version cũ, hash new bằng version hiện hành |
| Rehash chỉ tăng cost | Không tự đổi semantics Unicode ngoài ý muốn |
| Migration từ raw UTF-8 sang NFC | Bản ghi legacy còn verify được, chuyển đổi có kiểm soát |
| Migration sang NFKC | Đánh giá việc gộp những mật khẩu trước đây phân biệt |
| Account không có encodingPolicyId rõ | Không đoán mọi normalization; xử lý legacy/reset có kiểm soát |
| Hai request đổi/rehash đồng thời | CAS ngăn ghi đè credential mới hơn |
| Một request login với nhiều biến thể Unicode | Không chạy vòng fallback KDF tùy tiện |
| Account không tồn tại vs mật khẩu sai | Phản hồi không dễ bị dùng để liệt kê account |
| Thực hiện KDF với request lớn đồng thời | Admission control, queue hữu hạn và CPU/RAM trong ngân sách |
| Password hash mới | Argon2id/bcrypt/scrypt/PBKDF2 có salt riêng, work factor đúng |
| Client tự gửi normalization policy | Server không để client quyết định cách verify bản ghi |
| Log, analytics và ticket hỗ trợ | Không ghi plaintext, normalized bytes, pepper hoặc credential nhạy cảm |
| Tài khoản có MFA | Không bỏ MFA vì password mới hợp lệ hoặc migration thành công |

**Bộ test phải có byte vector rõ ràng**, không chỉ chuỗi hiển thị trong ảnh. Một test “người dùng nhìn thấy chữ é” không nói được app nhận `U+00E9` hay `U+0065 U+0301`. Trong test có thể lưu **mật khẩu tổng hợp**, hex và Unicode escape; không bao giờ đưa mật khẩu người dùng thật vào snapshot.

## 20. Checklist trước khi triển khai

- [ ] Đã chọn chính sách Unicode/encoding cụ thể cho password và ghi rõ version.
- [ ] Backend áp dụng thống nhất chính sách ở đăng ký, đăng nhập, đổi/reset và rehash.
- [ ] Không dùng chung helper normalization email/username cho password.
- [ ] Không `trim`, `lowercase`, bỏ dấu hoặc xóa ký tự vô hình ngoài policy.
- [ ] Có test NFC/NFD và, nếu hỗ trợ, các khác biệt NFKC/NFKD trước khi đưa vào production.
- [ ] Đã xác định xử lý Unicode/UTF-8 không hợp lệ, không thay bằng ký tự `U+FFFD` âm thầm.
- [ ] Có giới hạn request size và byte trước/sau normalization phù hợp với thuật toán và UX.
- [ ] Không dùng JavaScript `string.length` làm giới hạn byte cho bcrypt.
- [ ] Nếu dùng bcrypt, đã kiểm tra hành vi 72 byte, Unicode và thư viện triển khai.
- [ ] Frontend không autocorrect/autocapitalize hoặc tự biến đổi mật khẩu ngoài policy.
- [ ] Hỗ trợ paste/password manager/autofill và xử lý IME composition ổn định.
- [ ] Hash mới dùng KDF chuyên dụng với salt CSPRNG mới, work factor được benchmark.
- [ ] Verify hash cũ theo đúng salt/cost và **encodingPolicyId** đã lưu, không sinh salt mới khi verify.
- [ ] Không thử fallback raw/NFC/NFKC/trim/casefold không kiểm soát để tìm đường đăng nhập thành công.
- [ ] Migration được thiết kế riêng cho thay đổi encoding và thay đổi KDF cost/thuật toán.
- [ ] Rehash chỉ từ plaintext được xác minh đúng hoặc từ mật khẩu mới sau recovery hợp lệ; có CAS/version.
- [ ] Không đổi Unicode policy âm thầm làm tập mật khẩu được chấp nhận mở rộng.
- [ ] Có rate limit, bảo vệ account enumeration và giới hạn số tác vụ KDF đồng thời.
- [ ] Có test vectors Unicode/byte xuyên suốt web, mobile, backend, migration và reset.
- [ ] Không log hoặc yêu cầu người dùng gửi password/normalized bytes để debug.
- [ ] Đã kiểm tra cách policy tác động đến MFA, recovery và phiên đăng nhập khi credential thay đổi.

**Kết luận:** **Không thay đổi mật khẩu ngoài ý muốn** đòi hỏi ứng dụng tôn trọng **bí mật người dùng thực sự cung cấp** và dùng **một quy tắc Unicode → byte có chủ đích, nhất quán và phiên bản hóa**. NFC/NFD có thể hợp nhất các biểu diễn chuẩn tắc; NFKC/NFKD còn có thể gộp ký tự tương thích; `trim`, đổi chữ hoa/thường hay xóa ký tự vô hình không phải những bước “làm sạch vô hại” với password. Khi tạo hash, hệ thống phải dùng Argon2id/bcrypt/scrypt/PBKDF2 với salt CSPRNG mới và chi phí phù hợp; khi verify phải dùng **byte policy, salt và cost của bản ghi đã lưu**. **Chuẩn hóa nhất quán, migration có kiểm soát và kiểm thử ở mức byte** giúp tránh khóa nhầm người dùng mà vẫn giữ ranh giới bảo mật của thông tin xác thực.
