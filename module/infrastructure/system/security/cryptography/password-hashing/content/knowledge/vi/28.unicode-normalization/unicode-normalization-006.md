# Khác biệt client và server khi chuẩn hóa Unicode cho mật khẩu

## 1. Vì sao cùng một mật khẩu nhìn giống nhau mà đăng nhập thất bại?

Một người dùng có thể đăng ký trên trình duyệt, sau đó đăng nhập trên ứng dụng di động hoặc qua một phiên bản frontend khác. Họ nhập một mật khẩu **trông giống hệt trên màn hình**, nhưng server báo không khớp. Đôi khi vấn đề không nằm ở Argon2id, bcrypt hay database, mà ở chỗ **client và server đã biến đổi hoặc mã hóa chuỗi Unicode theo những cách khác nhau**.

Ví dụ hai chuỗi hiển thị gần như giống nhau:

~~~text
Chuỗi A: "Café"    = U+0043 U+0061 U+0066 U+00E9
Chuỗi B: "Café"   = U+0043 U+0061 U+0066 U+0065 U+0301
                                     e     dấu sắc kết hợp
~~~

Ở chuỗi A, ký tự cuối là **é dựng sẵn** (U+00E9). Ở chuỗi B, đó là **e** (U+0065) theo sau **dấu sắc kết hợp** (U+0301). Phần lớn phông chữ hiển thị chúng rất giống nhau, nhưng chuỗi mã và byte UTF-8 **khác nhau** nếu không có quy tắc chuẩn hóa chung:

~~~text
UTF-8 của "é" dựng sẵn: C3 A9
UTF-8 của "e" + U+0301: 65 CC 81
~~~

Với **password hashing**, khác một byte đầu vào thường tạo verifier khác. Nếu tài khoản lưu hash của chuỗi A nhưng ứng dụng di động gửi chuỗi B, một phép xác minh *không chuẩn hóa* sẽ không khớp. Nếu chỉ một client tự chuẩn hóa còn những client khác không làm vậy, lỗi có thể xảy ra không nhất quán giữa đăng ký, đăng nhập, đổi và đặt lại mật khẩu.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh cost, nâng cấp hash và bảo vệ đăng nhập. Chủ đề **“Khác biệt client và server”** giải thích vì sao **các thành phần đó chỉ hoạt động tin cậy khi cùng tuân thủ một quy tắc xử lý Unicode được xác định rõ**.

> **Nguyên tắc cốt lõi:** Xử lý Unicode cho mật khẩu là **quyết định về ý nghĩa của bí mật**, không phải thao tác làm đẹp chuỗi. Server phải là nơi thực thi quy tắc có thẩm quyền, dùng **cùng quy tắc khi tạo và xác minh** và giữ tương thích với những verifier đã lưu trước khi thay đổi chính sách.

## 2. Bốn khái niệm độ dài phải phân biệt

Unicode không đơn giản là “mỗi ký tự một byte”. Có ít nhất bốn đơn vị mà các ngôn ngữ lập trình hoặc giao diện có thể dùng:

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Grapheme cluster** | Một cụm ký tự người dùng thường nhận thấy như một ký tự hiển thị | `e` + dấu sắc kết hợp thường hiển thị thành một cụm |
| **Unicode code point** | Một giá trị mã Unicode như U+00E9 hoặc U+1F512 | Python `len()` của chuỗi thông thường đếm code point |
| **UTF-16 code unit** | Đơn vị 16 bit dùng trong biểu diễn chuỗi JavaScript | JavaScript `string.length` đếm code unit; emoji ngoài BMP thường cần hai |
| **UTF-8 byte** | Byte thực tế khi mã hóa thành UTF-8 cho KDF/giao thức | `"é"` dạng NFC cần hai byte, `"e\u0301"` dạng NFD cần ba |

Ví dụ có thể kiểm tra bằng ngôn ngữ lập trình:

| Chuỗi | Code point | UTF-16 code unit | UTF-8 byte | Cụm hiển thị thông thường |
| --- | ---: | ---: | ---: | ---: |
| `"abc"` | 3 | 3 | 3 | 3 |
| `"é"` dựng sẵn | 1 | 1 | 2 | 1 |
| `"e\u0301"` phân rã | 2 | 2 | 3 | 1 |
| `"🔐"` | 1 | 2 | 4 | 1 |
| `"👩‍💻"` | 3 | 5 | 11 | 1 |

Ở dòng emoji cuối, chuỗi là **người phụ nữ** + **zero-width joiner (ZWJ)** + **máy tính**, thường được hiển thị như một emoji kết hợp. Cách hiển thị có thể tùy phông chữ, nền tảng và phiên bản Unicode; số **cụm hiển thị** ở đây là cách diễn giải thông thường, không phải cam kết mọi thiết bị đều vẽ giống nhau.

### Lỗi thường gặp trong quy tắc độ dài

Một frontend JavaScript dùng `password.length` sẽ đo **UTF-16 code unit**. Một backend Python dùng `len(password)` đo **Unicode code point**. Một thư viện KDF hoặc giới hạn đầu vào bcrypt lại thường quan tâm tới **số byte sau UTF-8**.

Nếu ba lớp cùng hiển thị “tối đa 72 ký tự” nhưng thực chất đo ba đơn vị khác nhau, người dùng có thể vượt qua form rồi bị từ chối ở API, hoặc tệ hơn là bị **cắt bí mật** ở một thư viện legacy. Chính sách phải nói rõ đang giới hạn **byte, code point hay grapheme**.

**Không bao giờ dùng độ dài cột lưu password hash làm giới hạn độ dài mật khẩu.** Chuỗi verifier Argon2id dạng PHC hoặc bcrypt đã mã hóa có kích thước khác mật khẩu đầu vào.

## 3. NFC, NFD, NFKC và NFKD khác nhau ra sao?

Unicode định nghĩa các *normalization forms* để chuyển một số cách biểu diễn tương đương thành dạng xác định.

| Dạng | Tên | Điều đáng chú ý cho mật khẩu |
| --- | --- | --- |
| **NFC** | Canonical Composition | Gộp các chuỗi tương đương chuẩn tắc về dạng ghép khi có thể, ví dụ `e + ◌́` thành `é` |
| **NFD** | Canonical Decomposition | Phân rã dạng dựng sẵn thành chuỗi ký tự cơ sở + dấu kết hợp |
| **NFKC** | Compatibility Composition | Còn gom **một số ký tự tương thích** như kiểu fullwidth hoặc biểu diễn đặc biệt; có thể coi nhiều bí mật khác nhau là tương đương |
| **NFKD** | Compatibility Decomposition | Phân rã cả tương đương chuẩn tắc lẫn tương thích |

Ví dụ:

~~~text
NFC("Cafe\u0301")  -> "Café"     # tương đương chuẩn tắc
NFD("Café")       -> "Cafe\u0301" # phân rã chuẩn tắc

NFKC("ＡＢＣ１２３") -> "ABC123" # ký tự fullwidth -> ASCII
NFKC("①")         -> "1"      # ví dụ tương đương tương thích
~~~

Các mũi tên thể hiện phép biến đổi có chủ đích, không phải một thuật toán tăng entropy. **NFKC/NFKD có thể thay đổi sự phân biệt mà người dùng tưởng họ đã tạo ra**: hai chuỗi khác nhau trở thành cùng đầu vào KDF. NFC cũng làm một số biểu diễn byte khác nhau trở nên tương đương, nhưng phạm vi hẹp hơn vì dùng tương đương chuẩn tắc.

### Có bắt buộc mọi hệ thống phải dùng NFC không?

**Không có câu trả lời “thêm `normalize("NFC")` vào mọi nơi là xong”.** Một số hệ thống chọn NFC cho mật khẩu Unicode mới để tránh lỗi nhập liệu tương đương chuẩn tắc; hệ thống khác có thể giữ nguyên đúng chuỗi byte được gửi tới server. Quyết định phải phù hợp tiêu chuẩn đang áp dụng, yêu cầu sản phẩm và dữ liệu hiện có.

Điều quan trọng hơn tên normalization form là:

1. Chọn **một quy tắc rõ ràng** và tài liệu hóa phạm vi.
2. Áp dụng quy tắc ở **server** trước khi tạo verifier và trước khi verify.
3. Lưu **phiên bản quy tắc** đối với các credential có thể đã tạo theo cách khác.
4. Không tự ý thay quy tắc đối với hash cũ khi chưa có kế hoạch di chuyển.

**NFC không giống lowercase, casefold, trim, bỏ dấu hoặc NFKC.** Không ghép thêm các bước đó chỉ vì “muốn tránh người dùng gõ sai”.

## 4. Khác biệt giữa browser, mobile, CLI và backend

Nhiều hệ thống có các điểm nhập mật khẩu và pipeline gửi request khác nhau:

| Thành phần | Hành vi có thể gây khác biệt | Biện pháp |
| --- | --- | --- |
| **Browser / JavaScript** | `.length` đếm UTF-16 code unit; `.normalize()` thay chuỗi nếu được gọi | Không dựa vào validate client; gửi input đúng quy ước và để server quyết định |
| **Mobile iOS/Android** | Bàn phím, IME và cách nhập dấu có thể tạo chuỗi mã khác dù nhìn giống | Test trên thiết bị/bàn phím thực; không âm thầm thay đổi password |
| **Password manager** | Có thể tự điền đúng chuỗi đã lưu, nhưng thao tác copy/paste hoặc ứng dụng có thể biến đổi | Hỗ trợ paste/autofill, giữ nguyên dữ liệu nhập |
| **CLI / SDK** | Ngôn ngữ và thư viện có mặc định khác về encoding/normalization | Định nghĩa hợp đồng API UTF-8, sử dụng client SDK nhất quán |
| **Backend Python** | `len(str)` đếm code point; `unicodedata.normalize()` là thao tác tường minh | Validation và canonicalization ở một hàm tập trung |
| **Backend Java/Node/Go** | Kiểu chuỗi, API normalization và encode khác nhau | Test cross-language bằng cùng bộ vector đầu vào/byte |
| **Database / ORM** | Collation, kiểu cột, serialization hoặc thao tác trim/lower trên một số field | Không format lại verifier; lưu nguyên chuỗi hash và metadata |
| **Reverse proxy / API gateway** | Decode body, content type và giới hạn kích thước có thể khác | Kiểm soát UTF-8 hợp lệ, lỗi nhất quán, không normalize mật khẩu tại gateway |

**Không mặc định** mọi trình duyệt tự chuyển password về NFC, hay mọi bàn phím mobile luôn tạo NFD. Thực tế phụ thuộc input method, ứng dụng và code được viết. Chính vì vậy, cách đúng là **đo và kiểm thử dữ liệu mà server thật sự nhận**, không dựa trên giao diện nhìn thấy.

### Phân biệt chính sách cho email và mật khẩu

Email/username có thể cần **canonicalization để tra cứu danh tính** và ngăn trùng tài khoản. Mật khẩu là **bí mật xác thực**, không phải khóa tìm kiếm. Không được áp một hàm `canonicalizeEmail()` hoặc `stripAccents()` lên mật khẩu.

Một sự nhầm lẫn điển hình là dùng chung helper `normalizeInput()` cho email, tên hiển thị và mật khẩu. Helper có thể lowercase hoặc trim để xử lý email, nhưng với mật khẩu nó sẽ âm thầm đổi bí mật và gây lỗi tương thích.

## 5. Luồng dữ liệu từ bàn phím tới password KDF

Để tìm lỗi client/server, cần nhìn toàn bộ đường đi:

~~~mermaid
flowchart TD
    A["Bàn phím / IME / password manager"] --> B["DOM hoặc native input"]
    B --> C{"Client có sửa chuỗi?"}
    C -->|"trim/lower/normalize"| D["Chuỗi đã biến đổi"]
    C -->|"giữ nguyên"| E["Chuỗi đầu vào"]
    D --> F["JSON / form body qua TLS"]
    E --> F
    F --> G["Server parse UTF-8 và validate loại dữ liệu"]
    G --> H["Áp quy tắc Unicode theo credential policy"]
    H --> I["Encode byte UTF-8 theo thư viện KDF"]
    I --> J["Argon2id / scrypt / bcrypt / PBKDF2"]
    J --> K["Hash/salt/cost lưu trong database"]
~~~

Một hệ thống có thể phát sinh khác biệt ở nhiều điểm:

- **Trước gửi:** client `trim()`, `toLowerCase()` hoặc `normalize("NFC")`.
- **Trong serialize:** client gửi JSON string, form URL-encoded hoặc raw bytes với encoding khác.
- **Khi parse:** backend giải mã bằng một codec khác hoặc thay ký tự không hợp lệ.
- **Trước KDF:** một service normalize còn service khác giữ raw; một service có pepper prehash theo quy tắc khác.
- **Khi verify:** login không dùng cùng code với đăng ký/đặt lại mật khẩu.

**TLS phải được sử dụng** để bảo vệ mật khẩu trong quá trình truyền, nhưng TLS không tự làm hai chuỗi Unicode tương đương byte. TLS không sửa lỗi normalization.

### Một bất biến cần kiểm tra

Nếu policy xác định hàm xử lý bí mật là \(P\), đăng ký và đăng nhập phải dùng cùng:

\[
\text{verifier}=\operatorname{PasswordKDF}(P(x),\text{salt},\text{cost})
\]

\[
\text{verify input} = P(y)
\]

Với chuỗi do người dùng nhập `x` khi đăng ký và `y` khi đăng nhập, hệ thống chỉ có thể xác minh nhất quán nếu **cùng định nghĩa của \(P\)** được dùng và các thư viện xử lý byte đầu vào nhất quán. Salt/cost của verifier phải được lấy đúng từ record đã lưu, không tái tạo salt ngẫu nhiên khi verify.

## 6. Các phép biến đổi client-side thường gây lỗi

| Biến đổi | Ví dụ | Vấn đề |
| --- | --- | --- |
| `password.trim()` | `"  bí-mật "` thành `"bí-mật"` | Làm mất dấu cách là một phần của mật khẩu |
| `password.toLowerCase()` | `"Secret"` thành `"secret"` | Làm các bí mật khác hoa/thường trở nên tương đương |
| `password.normalize("NFKC")` | `"ＡＢＣ"` thành `"ABC"` | Gom ký tự tương thích ngoài phạm vi NFC nếu server dùng quy tắc khác |
| Tự bỏ dấu Unicode | `"Café"` thành `"Cafe"` | Thay nội dung bí mật và giảm tập phân biệt |
| Loại zero-width/format characters | Xóa ZWJ trong emoji kết hợp | Thay chuỗi người dùng đã nhập; không phải mọi ký tự vô hình đều vô nghĩa |
| Cắt theo JS `.slice(0, n)` | Cắt giữa surrogate pair | Tạo chuỗi lỗi hoặc bí mật khác |
| Tự động thêm khoảng trắng khi gõ | Keyboard/autocorrect | Có thể khiến server nhận chuỗi khác với người dùng kỳ vọng |
| Dùng quy tắc khác giữa hai form | Register chuẩn hóa NFC, login gửi raw | Tài khoản có thể chỉ đăng nhập được từ một client |

**Quy tắc thiết kế:** Tránh các phép biến đổi **ngầm** trên mật khẩu. Nếu tổ chức chọn NFC theo standard đã phê duyệt, hãy thực hiện ở backend theo cùng một policy ở mọi endpoint, và có phương án xử lý dữ liệu cũ. Client có thể có **validation UX**, nhưng không phải nguồn sự thật.

### Confirm password cần so sánh thế nào?

Nếu sản phẩm có trường “Nhập lại mật khẩu”, cần quyết định cụ thể:

- So sánh **chuỗi nguyên gốc** sẽ phát hiện người dùng nhập hai biểu diễn Unicode khác nhau.
- So sánh **sau cùng quy tắc NFC được phê duyệt** có thể cho phép hai chuỗi tương đương chuẩn tắc dù raw input khác.

Không chọn ngẫu nhiên một cách cho client còn server chọn cách khác. Quan trọng nhất là **bí mật được lưu đúng theo policy mà server xác nhận**, và người dùng được hướng dẫn rõ trong trường hợp input bị từ chối.

## 7. Chọn policy: giữ raw UTF-8 hay chuẩn hóa NFC?

Hai hướng thường gặp, mỗi hướng có đánh đổi:

| Chính sách | Tạo và verify | Lợi ích | Rủi ro / lưu ý |
| --- | --- | --- | --- |
| **Raw UTF-8** | Không Unicode-normalize; băm đúng byte UTF-8 của chuỗi đã gửi | Bảo toàn sự phân biệt mã Unicode của mật khẩu | Hai chuỗi hiển thị tương đương chuẩn tắc có thể không khớp |
| **NFC theo phiên bản** | Chuẩn hóa NFC trước KDF cho cả tạo và verify | Giảm lỗi giữa dạng dựng sẵn/phân rã chuẩn tắc | Một số đầu vào trước đây khác nhau trở thành tương đương; cần migration |
| **NFKC theo phiên bản** | Chuẩn hóa tương thích trước KDF | Gom thêm một số biến thể kiểu chữ/fullwidth | Có thể làm nhiều bí mật khác biệt trở thành giống nhau; phải đánh giá chặt |
| **Biến đổi tùy ý theo client** | Mỗi ứng dụng tự chọn trim/lower/NFC | Dễ làm nhanh một form | **Không chấp nhận**: thiếu nhất quán và không thể quản trị |

Một lựa chọn có thể phòng thủ tốt là **NFC cho mật khẩu mới** nếu tiêu chuẩn nội bộ quyết định như vậy, dùng policy identifier rõ ràng và kiểm thử byte. Tuy nhiên **không được áp mặc định NFC lên mọi hash lịch sử**: có thể khiến mật khẩu đã lưu bằng raw UTF-8 không xác minh được.

**Không normalize để “tăng bảo mật” theo nghĩa tăng entropy.** Normalization là phép ánh xạ nhiều cách biểu diễn sang dạng chung; nó có thể tăng khả năng tương thích nhưng **không thêm entropy** cho mật khẩu.

### Tại sao không tự mặc định NFKC?

NFKC có thể biến một số ký tự tương thích thành chữ/số khác; điều đó hữu ích trong một số loại định danh, nhưng có thể **làm giảm số bí mật phân biệt được** trong một hệ thống password. Nếu dùng NFKC, phải có mô hình rủi ro, tài liệu về các biến đổi dự kiến và test trên Unicode, không chỉ một dòng code.

**Không coi việc tránh normalization là sai tuyệt đối**. Điều bắt buộc là hệ thống phải có một quy tắc nhất quán, lựa chọn có chủ đích và lộ trình tương thích khi thay đổi.

## 8. Validation phải tính cả trước và sau normalization

Đối với mật khẩu mới, server cần áp dụng giới hạn tài nguyên và chính sách độ dài. Khi normalization được phép, **số code point và byte có thể thay đổi**.

Một pipeline minh họa:

1. Kiểm tra input là **chuỗi**, không phải số/array/đối tượng JSON.
2. Giới hạn kích thước raw request/body **trước khi parse** để chống DoS.
3. Giải mã UTF-8 theo quy tắc **nghiêm ngặt**; không âm thầm thay byte lỗi bằng ký tự thay thế.
4. Giới hạn kích thước mật khẩu raw theo byte để tránh nhập quá lớn.
5. Áp dụng **quy tắc Unicode được chọn** (ví dụ NFC) trên server.
6. Giới hạn lại **độ dài byte UTF-8 sau normalization**; một số phép biến đổi có thể thay đổi độ dài.
7. Với **mật khẩu mới**, kiểm tra chính sách độ dài và denylist/breached-passwords trên giá trị theo policy.
8. Nếu hợp lệ, tạo password hash bằng thư viện được phê duyệt với **salt riêng và cost được benchmark**.
9. Khi **đăng nhập**, áp dụng quy tắc của **bản ghi đã lưu**, sau đó verify bằng chính thư viện password KDF; không tùy tiện áp độ dài tối thiểu mới lên credential legacy.

### Không cắt mật khẩu khi vượt kích thước

**Từ chối rõ ràng** nếu input vượt giới hạn kỹ thuật. Không dùng `slice(0, 72)`, `substring(0, 128)` hoặc `password[:128]` để tự động cắt rồi băm, bởi việc cắt làm nhiều bí mật khác nhau trở thành cùng input hoặc khiến hành vi giữa client/server khó dự đoán.

Giới hạn **password byte input** khác giới hạn **verifier string trong database**. Ví dụ Argon2id PHC có thể dài khoảng trăm ký tự nhưng không nói gì về mật khẩu có bao nhiêu grapheme hay byte.

## 9. Ví dụ JavaScript: quan sát khác biệt mà không sửa password

JavaScript có `String.prototype.normalize()` và `TextEncoder`, giúp frontend **giải thích cho người phát triển** vì sao kiểm tra `.length` không tương đương kích thước UTF-8 server sẽ nhận.

~~~javascript
const composed = "Caf\u00e9";
const decomposed = "Cafe\u0301";
const encoder = new TextEncoder();

console.assert(composed !== decomposed); // raw string khác nhau
console.assert(composed.normalize("NFC") === decomposed.normalize("NFC"));
console.assert(composed.length === 4);
console.assert(decomposed.length === 5);
console.assert(encoder.encode(composed).length === 5);
console.assert(encoder.encode(decomposed).length === 6);

const lockEmoji = "🔐";
console.assert(lockEmoji.length === 2);       // UTF-16 code units
console.assert([...lockEmoji].length === 1);  // Unicode code points
console.assert(encoder.encode(lockEmoji).length === 4);

function previewPasswordPolicy(value) {
  if (typeof value !== "string") {
    return { validType: false };
  }
  const nfc = value.normalize("NFC");
  return {
    validType: true,
    inputUtf16Units: value.length,
    effectiveCodePoints: [...nfc].length,
    effectiveUtf8Bytes: encoder.encode(nfc).length,
    // Giới hạn minh họa, CHƯA thay validate của server.
    withinExampleByteLimit: encoder.encode(nfc).length <= 4096,
  };
}

console.assert(previewPasswordPolicy("🔐").effectiveCodePoints === 1);
~~~

**Lưu ý quan trọng:**

- Hàm `previewPasswordPolicy()` **chỉ dùng để hiểu/hiển thị gợi ý**; kết quả có thể bị bỏ qua bằng request tự tạo. Server vẫn phải kiểm tra.
- Đoạn code **không sửa mật khẩu người dùng** hoặc ghi giá trị password vào log.
- `TextEncoder` mã hóa thành UTF-8. Đối với chuỗi JavaScript chứa **unpaired surrogate** không hợp lệ, hành vi chuyển mã có thể khác trình giải mã nghiêm ngặt của backend. Server phải có chính sách từ chối input Unicode không hợp lệ thay vì cố sửa âm thầm.
- Các con số 4096 byte và những phép assert là **để minh họa API**, không phải ngưỡng bắt buộc chung.
- Với ký tự kết hợp hoặc emoji ZWJ, `[...value].length` **không tương đương** số grapheme người dùng nhìn thấy. Nếu chính sách yêu cầu đếm grapheme, cần thư viện/thuật toán phân đoạn phù hợp và kiểm thử riêng.

### Form web tránh biến đổi bất ngờ

~~~html
<form method="post" action="/account/change-password">
  <label for="new-password">Mật khẩu mới</label>
  <input
    id="new-password"
    name="new_password"
    type="password"
    autocomplete="new-password"
    autocapitalize="off"
    spellcheck="false"
  >
  <button type="submit">Đổi mật khẩu</button>
</form>
~~~

Các thuộc tính trên **hỗ trợ trải nghiệm nhập** nhưng không bảo đảm mọi bàn phím hay trình duyệt xử lý identically. Với endpoint thực, cần HTTPS, chống CSRF cho form dùng cookie, giới hạn tốc độ và kiểm tra lại mật khẩu hiện tại/MFA khi phù hợp. **Không đưa mật khẩu vào URL, analytics hoặc console log.**

## 10. Ví dụ Python: lưu và xác minh bằng cùng quy tắc Unicode

Python có `unicodedata.normalize()`; Argon2id có thể được gọi qua thư viện `argon2-cffi`. Ví dụ sau minh họa **hai policy tường minh**:

- `raw-utf8-v1`: không normalization, dùng cho bản ghi legacy được biết chắc đã lưu raw UTF-8.
- `nfc-utf8-v2`: dùng NFC cho **mật khẩu mới** và khi xác minh bản ghi v2.

**Phải lưu trường `unicode_rule` cùng verifier.** Chuỗi Argon2id PHC chứa thuật toán, salt và cost, nhưng **không tự cho biết** ứng dụng đã normalize mật khẩu trước KDF theo quy tắc nào.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import unicodedata
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

MAX_INPUT_BYTES = 4096      # Minh họa: phải chọn theo chính sách.
MIN_NEW_CODEPOINTS = 12     # Minh họa, không phải chuẩn phổ quát.
NEW_UNICODE_RULE = "nfc-utf8-v2"
LEGACY_UNICODE_RULE = "raw-utf8-v1"

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; benchmark trên hạ tầng thật.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def prepare_password(
    submitted: str, unicode_rule: str, creating: bool = False
) -> str:
    if not isinstance(submitted, str):
        raise ValueError("Invalid password input type")

    # encode() mặc định strict, từ chối surrogate bị lỗi.
    raw = submitted.encode("utf-8")
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Password input too large")

    if unicode_rule == NEW_UNICODE_RULE:
        effective = unicodedata.normalize("NFC", submitted)
    elif unicode_rule == LEGACY_UNICODE_RULE:
        effective = submitted
    else:
        raise ValueError("Unknown Unicode password policy")

    if len(effective.encode("utf-8")) > MAX_INPUT_BYTES:
        raise ValueError("Normalized password too large")

    # Chỉ áp chuẩn mật khẩu MỚI khi tạo; không khóa user legacy
    # chỉ vì mật khẩu cũ không đạt policy mới.
    if creating and len(effective) < MIN_NEW_CODEPOINTS:
        raise ValueError("Password does not meet new policy")
    return effective


def create_password_record(submitted: str) -> dict:
    effective = prepare_password(
        submitted, NEW_UNICODE_RULE, creating=True
    )
    # Trong sản phẩm thật: kiểm tra denylist trước khi tạo hash.
    return {
        "algorithm": "argon2id",
        "unicode_rule": NEW_UNICODE_RULE,
        "password_hash": hasher.hash(effective),
        "credential_version": 1,
    }


def verify_password(submitted: str, record: dict) -> bool:
    if record.get("algorithm") != "argon2id":
        return False
    try:
        effective = prepare_password(
            submitted, record["unicode_rule"], creating=False
        )
        return hasher.verify(record["password_hash"], effective)
    except (ValueError, UnicodeError, InvalidHashError, VerificationError):
        return False


composed = "Caf\u00e9-mot-cau-mat-khau-rieng"
decomposed = "Cafe\u0301-mot-cau-mat-khau-rieng"
assert composed != decomposed
assert unicodedata.normalize("NFC", decomposed) == composed

new_record = create_password_record(composed)
assert verify_password(composed, new_record)
assert verify_password(decomposed, new_record)  # Cùng NFC.

legacy_record = {
    "algorithm": "argon2id",
    "unicode_rule": LEGACY_UNICODE_RULE,
    "password_hash": hasher.hash(composed),
}
assert verify_password(composed, legacy_record)
assert not verify_password(decomposed, legacy_record)
~~~

### Đoạn mã minh họa điều gì?

1. **Tạo và verify dùng cùng policy** do server chọn.
2. Một verifier NFC cố ý xem hai dạng tương đương chuẩn tắc là **cùng mật khẩu hiệu lực**.
3. Một verifier legacy raw phân biệt byte, nên chỉ chấp nhận dạng đã được dùng để tạo record.
4. Giới hạn kích thước được kiểm tra **trước và sau** normalization.
5. Mỗi lần tạo hash Argon2id mới có salt ngẫu nhiên do thư viện sinh; không lưu plaintext.
6. Policy Unicode được lưu **tách khỏi metadata Argon2id PHC**, tránh đoán dựa trên thời gian tạo hoặc chiều dài hash.

**Giới hạn:** Đây là ví dụ giáo dục, chưa có database, rate limit, logic tạo/đổi/reset mật khẩu, kiểm tra breached-passwords, MFA, session revocation, kiểm tra tham số KDF được phép hoặc cơ chế giám sát. Không copy trực tiếp cấu hình cost/độ dài minh họa vào production.

### Không chỉ kiểm tra một thuật toán

Nếu hệ thống dùng **bcrypt**, **scrypt** hoặc **PBKDF2**, nguyên tắc cũng như vậy: phải xác định Unicode policy và byte input **trước** khi gọi password KDF. Không được tự dùng một quy tắc khi tạo bcrypt và quy tắc khác khi verify, hoặc tạo PBKDF2 từ UTF-16 bytes nhưng verify từ UTF-8 bytes.

## 11. Vấn đề riêng của bcrypt: 72 byte không phải 72 ký tự

Nhiều triển khai bcrypt lịch sử có giới hạn đầu vào khoảng **72 byte**, không phải 72 Unicode code point hoặc 72 UTF-16 code unit.

Ví dụ giả định:

~~~text
80 ký tự ASCII "a" -> 80 byte UTF-8
40 ký tự "é" NFC  -> 80 byte UTF-8
40 lần "e" + dấu sắc kết hợp -> 120 byte UTF-8
~~~

Tuy người dùng có thể nhìn hai dòng sau là “40 ký tự có dấu”, byte đầu vào khác nhau. Nếu một phiên bản bcrypt **cắt ở 72 byte** còn phiên bản khác **từ chối input dài**, kết quả sẽ khác. Một hệ thống cũ có thể đã chấp nhận các mật khẩu dài chỉ dựa trên tiền tố 72 byte, dẫn tới nhiều bí mật tưởng khác nhau được xem là tương đương.

**Không tự cắt mật khẩu ở 72 byte** như cách “sửa nhanh” để bcrypt hoạt động. Với hệ thống mới cần passphrase Unicode dài, ưu tiên thuật toán và thư viện được thiết kế cho đầu vào phù hợp như Argon2id. Với bcrypt legacy:

- Xác định **hành vi thật của thư viện/version cũ** và quy tắc encoding.
- Xác minh credential cũ theo đúng cách đã được lưu.
- Thiết kế thay đổi mật khẩu/nâng cấp hash và chính sách độ dài mới có kiểm soát.
- Không áp quy tắc mới một cách làm mọi người dùng có mật khẩu legacy dài bị khóa không cần thiết.

Tránh tự prehash password trước bcrypt theo công thức ngẫu hứng; các phương án prehash phải là thiết kế đã được thẩm định và có metadata rõ ràng, không thể thay đổi mà không có kế hoạch tương thích.

## 12. Denylist và Unicode normalization phải dùng cùng hợp đồng

Trong lúc **tạo mật khẩu mới**, hệ thống thường kiểm tra danh sách mật khẩu **phổ biến hoặc bị lộ** trước khi hash. Một vấn đề dễ bỏ sót: dữ liệu denylist và mật khẩu người dùng có thể dùng **dạng Unicode khác nhau**.

| Tình huống | Rủi ro |
| --- | --- |
| Denylist so raw nhưng hash theo NFC | Một password phân rã có thể **lọt qua** danh sách nhưng sau đó được lưu thành dạng NFC bị chặn |
| Denylist tự lowercase/casefold còn KDF giữ nguyên | Đây có thể là chính sách chặn rộng hơn; phải có tài liệu, không làm thay bí mật trước hash |
| Range lookup từ raw password nhưng KDF dùng NFC | Kết quả tra cứu không phản ánh **bí mật hiệu lực** được hash |
| Denylist dùng NFKC nhưng KDF dùng NFC | Có thể chặn nhiều lựa chọn hơn dự kiến, cần giải thích và đo false positive |
| Đăng ký có denylist, reset bỏ qua | Cùng tài khoản có thể đặt mật khẩu mới bị chặn bằng đường khác |

Nếu policy chọn **NFC làm đầu vào KDF**, quy trình kiểm tra breached-passwords nên đánh giá đúng **giá trị hiệu lực sau NFC**, và có thể bổ sung các quy tắc case-insensitive/context-specific **chỉ để quyết định chấp nhận**, nếu chính sách quy định. Tránh để Unicode input trong một nhánh khiến người dùng đi vòng denylist.

**Lưu ý:** Tra cứu mật khẩu bị lộ bằng SHA-1 prefix hoặc một digest khác **không đồng nghĩa lưu mật khẩu bằng SHA-1/SHA-256 trực tiếp**. Password verifier vẫn cần Argon2id/bcrypt/scrypt/PBKDF2 có salt và work factor. Không gửi plaintext mật khẩu hoặc full digest gắn định danh người dùng tới dịch vụ bên ngoài.

## 13. Đăng ký, login, đổi và reset phải đi qua cùng thư viện xử lý

Một sản phẩm thường có nhiều đường tạo hoặc xác minh bí mật:

| Endpoint | Quy tắc phải đúng | Lỗi thường xảy ra |
| --- | --- | --- |
| **Register** | Validate password mới, áp Unicode policy, denylist, tạo hash | Frontend NFC nhưng server raw; client chỉ kiểm tra codepoint |
| **Login** | Tra credential, lấy policy của record, biến đổi đúng và verify | Dùng quy tắc hiện hành cho hash legacy |
| **Change password** | Re-auth, policy mới cho password mới, update atomically | Form đổi password `trim()` trong khi đăng ký không trim |
| **Forgot/reset password** | Token một lần, policy mới, KDF, revoke session | Trang reset dùng backend khác/quên normalization |
| **API/SDK/mobile** | Cùng giao thức Unicode và policy server | Client tự lowercase/serialize khác |
| **Upgrade/re-hash** | Verify theo policy cũ, chuyển đổi khi được ủy quyền | Rehash sai input hoặc thiếu metadata |

Đặt một thư viện/hàm có thẩm quyền ở **lớp identity backend**, thay vì sao chép normalization code vào từng handler. Client có thể hiển thị gợi ý về policy nhưng **phải để server quyết định**.

### Tại sao không normalize ngay tại proxy?

Một proxy nhận request body thường không hiểu **trường nào là password** và **quy tắc nào áp dụng cho credential đã lưu**. Nếu proxy tự sửa UTF-8, có thể biến đổi cả token, chữ ký payload, username hoặc các dữ liệu khác. Nên giới hạn việc parse/validation/normalization mật khẩu tại một lớp ứng dụng đã biết ngữ cảnh.

## 14. Migration: không đổi quy tắc của hash cũ một cách im lặng

Giả sử hệ thống trước đây băm **raw UTF-8**. Từ phiên bản mới, server muốn chuẩn hóa **NFC**. Nếu chỉ thêm:

~~~python
password = unicodedata.normalize("NFC", submitted_password)
~~~

vào mọi nơi trước khi verify, những người dùng đã đăng ký bằng dạng decomposed có thể **không còn đăng nhập được**: hash cũ là của byte raw cũ, còn login giờ dùng byte NFC.

### Phương án có kiểm soát

1. **Inventory:** xác định phiên bản app/backend nào từng tạo password hash, encoding, normalization, giới hạn byte và thuật toán KDF.
2. **Gắn scheme/policy identifier:** ví dụ `raw-utf8-v1` cho các record được xác định là legacy, `nfc-utf8-v2` cho hash mới.
3. **Đọc tương thích:** khi login, lấy policy **từ bản ghi**, verify đúng theo cách đã dùng khi tạo. Không thử nhiều biến thể một cách tùy tiện.
4. **Nâng cấp khi xác minh thành công:** nếu chính sách cho phép, tạo verifier mới từ **mật khẩu vừa được người dùng cung cấp và xác minh**, theo policy mới, rồi cập nhật có điều kiện (*compare-and-swap*) để không ghi đè một lần reset khác.
5. **Đánh giá thay đổi ý nghĩa:** khi từ raw sang NFC, các biểu diễn trước đây khác nhau có thể trở thành tương đương. Cần tài liệu chính sách, test và trải nghiệm người dùng phù hợp.
6. **Tài khoản không hoạt động hoặc dữ liệu lịch sử không rõ:** có thể dùng quy trình **đặt lại mật khẩu** để thiết lập bí mật mới thay vì đoán Unicode policy cũ.
7. **Loại bỏ legacy theo kế hoạch:** chỉ bỏ đường verify cũ khi không còn bản ghi/phần mềm cần nó và các kênh khôi phục đã sẵn sàng.

### Không thử tất cả biến thể Unicode để “cứu” đăng nhập

Một cách sửa nóng có thể là thử raw, NFC, NFD, NFKC và lowercase cho mọi request. Điều này có các vấn đề:

- Làm rộng tập đầu vào được xem là **cùng mật khẩu**, đôi khi ngoài quyết định ban đầu.
- Tốn nhiều phép KDF, tăng CPU/RAM và bề mặt DoS.
- Gây khó dự đoán khi hash cũ đã bị cắt hoặc có pepper/encoding khác.
- Có thể tạo khác biệt thời gian để suy đoán record/policy, và làm việc kiểm toán khó hơn.

Nếu cần đường tương thích đặc biệt cho dữ liệu không được gắn version trước đây, phải **phân tích cách tạo record thực tế** và thiết kế nhánh có phạm vi/thời hạn rõ, không fallback vô hạn hoặc thử chuẩn hóa ngẫu nhiên.

## 15. Cập nhật hash mới phải tránh race condition

Ngay cả khi verify Unicode đúng, việc nâng cấp vẫn có thể lỗi khi có hai request đồng thời:

~~~text
T0: Login đọc verifier legacy raw-utf8-v1, version 7.
T1: Người dùng reset password, ghi verifier mới và tăng version lên 8.
T2: Login verify xong mật khẩu cũ và định rehash theo nfc-utf8-v2.
T3: Ghi mù sẽ ghi đè mật khẩu vừa reset bằng bí mật cũ.
~~~

Cần **đọc và cập nhật có điều kiện** dựa trên phiên bản credential. Ví dụ PostgreSQL minh họa:

~~~sql
UPDATE password_credentials
SET password_hash = :new_argon2id_hash,
    unicode_rule = 'nfc-utf8-v2',
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND credential_version = :observed_credential_version
  AND unicode_rule = :observed_unicode_rule
  AND password_hash = :observed_password_hash
  AND password_state = 'ACTIVE';
~~~

Ứng dụng phải kiểm tra **số dòng được cập nhật**. Nếu bằng 0, credential có thể đã thay đổi/thu hồi; không cấp phiên dựa trên trạng thái cũ. Trong DB có collation không phân biệt hoa/thường, khi so chuỗi hash ở SQL cần biết ngữ nghĩa chính xác; dùng **version nguyên tử** là phần quan trọng, và nếu dùng hash equality nên bảo đảm nó là exact/binary phù hợp.

**Nâng normalization policy không tự đồng nghĩa đổi mật khẩu hay xử lý mật khẩu đã lộ.** Nếu bí mật thật đã bị attacker biết, việc rehash cùng mật khẩu dù thêm NFC và tăng Argon2id cost không vô hiệu hóa bí mật đó; phải đổi/đặt lại mật khẩu và xem xét session.

## 16. Password manager, copy/paste và bàn phím có dấu

Những khác biệt Unicode không chỉ có ở code:

- **Bàn phím tiếng Việt:** các bộ gõ có thể tạo dạng dựng sẵn hoặc dấu kết hợp; người dùng có thể copy từ văn bản khác.
- **Password manager:** thường lưu chính xác giá trị đã tạo. Nếu app tự thay đổi input sau khi autofill, nó có thể làm mất khả năng đăng nhập.
- **Copy/paste:** có thể mang theo khoảng trắng đầu/cuối, dấu kết hợp hoặc ký tự điều khiển không hiển thị.
- **IME đang composition:** một handler thay đổi giá trị ngay trong lúc người dùng nhập có thể làm hỏng quá trình gõ dấu.
- **Emoji và ZWJ:** cùng ý tưởng hình ảnh có thể được biểu diễn bằng chuỗi code point khác, tùy sequence và variation selector.
- **Browser/native app:** thuộc tính UI chống autocorrect/autocapitalize chỉ hỗ trợ, không thay backend validation.

### Tổ chức trải nghiệm nhập an toàn

1. Cho phép **paste và autofill**; không cấm người dùng dùng password manager.
2. Tránh gắn `onInput` tự động `trim()`, `toLowerCase()`, loại dấu hoặc làm sạch mật khẩu.
3. Nếu mật khẩu bị từ chối, thông báo quy tắc chung, **không đưa plaintext/password digest vào log**.
4. Nếu sản phẩm chọn NFC, nên có tài liệu về cách xử lý Unicode và test từ mobile, browser, CLI và password manager.
5. Cân nhắc nút xem/ẩn mật khẩu một cách an toàn để người dùng phát hiện sai thao tác nhập; không để giá trị bị analytics thu thập.
6. Không dùng khác biệt số ký tự hiển thị làm bằng chứng mật khẩu không khớp; debug bằng **test vector kiểm soát**, không đọc mật khẩu thật của khách hàng.

## 17. KDF, salt và byte input: nguyên tắc không đổi

Unicode policy giải quyết **chuỗi nào được đưa vào KDF**, không thay thế mật mã chuyên dụng:

| Thuật toán | Đầu vào cần chuẩn hóa thống nhất | Ghi chú |
| --- | --- | --- |
| **Argon2id** | Chuỗi/byte sau policy server, mã hóa như thư viện quy định | Có work factor thời gian/bộ nhớ; salt ngẫu nhiên riêng |
| **scrypt** | Byte password nhất quán khi tạo và verify | Cần giữ `N, r, p` và salt của record |
| **bcrypt** | Byte đầu vào nhất quán, chú ý giới hạn khoảng 72 byte của nhiều implementation | Scheme/phiên bản và hành vi legacy phải được quản lý |
| **PBKDF2-HMAC** | Byte password nhất quán, PRF và số vòng lặp của record | Không nhầm với một lần SHA-256 trực tiếp |

Đầu ra KDF có tính avalanche: cùng một mật khẩu hiển thị nhưng khác byte có thể cho kết quả xác minh khác. Việc có **salt khác nhau** giữa các record là đúng và cần thiết; khi verify, thư viện dùng **salt đã lưu**, không tạo salt ngẫu nhiên mới.

**Unicode normalization không mã hóa hay giải mã mật khẩu.** Password verifier không thể “giải mã trở lại” để sửa các bản ghi cũ. Chỉ có thể verify input do người dùng cung cấp theo policy đã biết hoặc yêu cầu đặt lại bí mật.

### Pepper nếu có cũng phải theo cùng pipeline

Khi hệ thống dùng pepper — bí mật của server được quản lý ngoài DB — phải định nghĩa rõ thứ tự:

~~~text
Input Unicode
  -> quy tắc normalize/version đã phê duyệt
  -> UTF-8 encoding
  -> biến đổi pepper/HMAC đã được thẩm định, nếu có
  -> password KDF với salt/work factor phù hợp
  -> verifier và metadata
~~~

Đổi thứ tự normalization hoặc pepper có thể làm verifier cũ không khớp. Không dùng pepper để thay salt hoặc giảm cost, và không đưa pepper vào log/repository.

## 18. Logging và quyền riêng tư khi gỡ lỗi Unicode

Một lỗi login liên quan tới Unicode có thể khiến nhóm phát triển muốn log nguyên password hoặc hex bytes “để so sánh”. **Không làm vậy trong production**: cả plaintext và byte representation của password đều là **bí mật có thể dùng để chiếm tài khoản**.

Những thông tin có thể ghi ở mức tối thiểu theo chính sách:

| Có thể cân nhắc ghi | Không được ghi |
| --- | --- |
| Policy identifier, version, algorithm family/cost group | Plaintext password hoặc normalized password |
| Mã lỗi `invalid_utf8`, `input_too_large`, `verification_failed` | Password bytes dạng hex/base64 |
| Loại client/browser/app version ở mức cần thiết | Password hash, pepper, reset token, access token |
| Thời gian KDF và lỗi thư viện ở dạng tổng hợp | SHA-1/SHA-256 digest của password gắn account |
| Test vector tổng hợp không gắn người dùng | Full request body có trường password |

Nếu cần phân tích lỗi cụ thể, tạo **tài khoản test và mật khẩu giả**, tái hiện trên các client rồi kiểm tra code point và byte của **dữ liệu thử**. Không thu thập bí mật thật hoặc gửi sang công cụ hỗ trợ.

### Chú ý account enumeration

Đừng trả các lỗi khác nhau theo việc account có tồn tại hoặc record đang dùng policy legacy. Một request lỗi Unicode có thể bị từ chối do cú pháp trước lookup; các trường hợp **sai credential** nên dùng response chung. Timing khác nhau giữa verify raw/NFC/cost lịch sử cần được đánh giá, kết hợp rate limit trước KDF và kiểm soát tải.

## 19. Ma trận kiểm thử client/server

Test bằng **mật khẩu giả do đội kiểm thử kiểm soát**, không bằng mật khẩu thật của người dùng. Điều quan trọng là test cả byte và luồng xác thực end-to-end.

| Trường hợp | Kiểm tra cần làm | Kết quả mong đợi |
| --- | --- | --- |
| `é` dựng sẵn và `e + ◌́` | Register trên web, login bằng mobile/CLI | Theo cùng policy: NFC có thể coi tương đương; raw phân biệt |
| Dấu tiếng Việt dạng tổ hợp | So sánh NFC trước và sau serialize | Không mất dấu, không double normalize sai |
| Fullwidth `ＡＢＣ` so với `ABC` | Phân biệt NFC và NFKC | Không tự gom nếu policy chỉ NFC |
| Emoji `🔐` | So JS `.length`, Python `len` và UTF-8 bytes | Không dùng các đơn vị như thể giống nhau |
| Emoji ZWJ `👩‍💻` | Grapheme/codepoint/UTF-16/byte | Giới hạn độ dài hiển thị được định nghĩa rõ |
| Leading/trailing spaces | Submit/copy/paste, form reset | Không trim âm thầm |
| Chữ hoa/thường | Web/mobile/CLI | Không lowercase mật khẩu trừ khi policy có chủ đích đặc biệt |
| NUL/control/zero-width code point | API validation và password manager | Xử lý theo chính sách; không có filter ngầm khác nhau |
| Unpaired surrogate từ JS string | Serialization và decode nghiêm ngặt | Không tạo hai bí mật khác nhau do ký tự thay thế im lặng |
| Input vượt giới hạn raw byte | Trước KDF/DB | Từ chối có kiểm soát, không truncate |
| Input vượt giới hạn sau normalization | Sau normalize | Từ chối có kiểm soát, không bypass |
| bcrypt legacy trên 72 byte | Thư viện/version thật và migration | Biết chính xác hành vi, không tự cắt |
| Register dùng NFC, login raw | Cross-client integration | Test bắt được policy mismatch |
| Bản ghi legacy raw với NFD | Verify theo metadata legacy | Không áp NFC mới làm khóa tài khoản |
| Rehash đồng thời với reset | Credential version/CAS | Không ghi đè mật khẩu mới bằng kết quả cũ |
| Denylist và KDF có cùng policy NFC | Kiểm tra đầu vào canonical | Không bypass denylist bằng biểu diễn NFD |
| Token reset và session bị thu hồi | Đổi/reset từ client khác nhau | Thực thi đúng trạng thái, không lộ account |
| Một backend khác revision | Canary, rollback, multi-node | Phát hiện drift và vẫn verify format đã phát hành |

### Test vector máy chủ–client

Một bộ test có thể định nghĩa:

~~~text
ID: unicode-nfc-01
raw_input_codepoints: U+0043 U+0061 U+0066 U+0065 U+0301
policy: nfc-utf8-v2
expected_effective_codepoints: U+0043 U+0061 U+0066 U+00E9
expected_effective_utf8_hex: 43 61 66 C3 A9

ID: unicode-raw-02
raw_input_codepoints: U+0043 U+0061 U+0066 U+0065 U+0301
policy: raw-utf8-v1
expected_effective_utf8_hex: 43 61 66 65 CC 81
~~~

**Các vector trên là mật khẩu giả cho mục đích thử nghiệm**. Không xây telemetry production bằng cách lưu byte của password thật.

## 20. Kiểm thử cross-language tự động theo hợp đồng

Thay vì tin rằng JavaScript và Python luôn xử lý Unicode giống nhau ở mọi phiên bản, có thể kiểm tra một tập vector đã phê duyệt ở cả hai bên.

Ví dụ Python kiểm tra phần chuẩn hóa và byte:

~~~python
import unicodedata

vectors = [
    ("Caf\u00e9", "43 61 66 C3 A9"),
    ("Cafe\u0301", "43 61 66 C3 A9"),
    ("🔐", "F0 9F 94 90"),
]

for raw, expected_hex in vectors:
    effective = unicodedata.normalize("NFC", raw)
    actual = " ".join(
        f"{b:02X}" for b in effective.encode("utf-8")
    )
    assert actual == expected_hex
~~~

Khi viết test phía JavaScript, dùng `TextEncoder().encode(raw.normalize("NFC"))` rồi so với **cùng expected hex** của vector. Trong thử nghiệm end-to-end, gửi mật khẩu test qua **đúng JSON/form/native protocol thực tế** thay vì chỉ so kết quả các hàm cục bộ.

### Vấn đề phiên bản Unicode

Các runtime/thư viện có thể dựa trên **phiên bản Unicode khác nhau**, khiến một số ký tự mới hoặc trường hợp biên có kết quả không giống nhau theo thời gian. Hệ thống nên:

- Xác định và kiểm thử **các runtime được hỗ trợ**.
- Ghi nhận policy version và triển khai đồng bộ.
- Thử trên tập ký tự thực tế người dùng có thể nhập, gồm dấu tiếng Việt và emoji.
- Đánh giá tương thích khi nâng Python, Node, ICU, Java, thư viện mobile hoặc thay đổi Unicode normalization behavior.

Không tự viết một bộ quy tắc NFC bằng cách thay chuỗi thủ công. Sử dụng thư viện Unicode đáng tin cậy và tập vector test.

## 21. Những sai lầm thường gặp

**“Nhìn giống nhau thì KDF phải cho cùng kết quả.”** Sai. KDF làm việc trên chuỗi/byte đầu vào thực tế, không dựa vào cách font vẽ ký tự.

**“JavaScript `.length` và Python `len()` giống nhau.”** Sai với nhiều ký tự ngoài BMP; JS đếm UTF-16 code unit, Python `len(str)` đếm code point.

**“Một emoji luôn là một code point.”** Sai. Emoji kết hợp có thể gồm nhiều code point và ZWJ.

**“Bật NFC ở client là đã giải quyết toàn bộ.”** Sai. Client không phải nguồn sự thật, có thể bị bỏ qua và không giải quyết hash legacy hoặc các endpoint khác.

**“Phải normalize mọi mật khẩu bằng NFKC để mạnh hơn.”** Không. NFKC có thể gom thêm nhiều bí mật khác biệt; đây là lựa chọn chính sách có đánh đổi, không tự tăng entropy.

**“Lowercase email được thì lowercase password cũng được.”** Sai. Email là định danh cần canonicalization riêng; password là bí mật cần quy tắc tường minh.

**“Trim dấu cách không quan trọng.”** Sai. Dấu cách có thể là phần hợp lệ của passphrase.

**“Độ dài 72 của bcrypt là 72 ký tự Unicode.”** Sai ở nhiều triển khai; đó là giới hạn **byte** lịch sử.

**“Có thể chuyển toàn bộ hash raw sang NFC bằng SQL.”** Sai. Hash không phải plaintext và không thể chuyển sang hash mới đúng nghĩa mà không có mật khẩu hoặc quy trình đặt lại.

**“Khi login legacy cứ thử raw, NFC, NFKC và lowercase cho chắc.”** Nguy hiểm. Nó thay đổi tập mật khẩu được chấp nhận, tăng số phép KDF và làm rối tương thích.

**“Password hash PHC tự ghi Unicode normalization rule.”** Không. PHC chứa metadata KDF, không mặc định chứa policy tiền xử lý Unicode của ứng dụng.

**“Có thể log bytes của password để debug vì chỉ là hex.”** Không. Hex của byte password vẫn là password có thể khôi phục nguyên văn.

**“Normalize được thì không cần salt hoặc work factor.”** Sai. Normalization chỉ xử lý biểu diễn chuỗi; lưu mật khẩu vẫn cần password KDF chuyên dụng với salt và cost phù hợp.

## 22. Checklist triển khai khác biệt client/server

- [ ] Định nghĩa rõ Unicode password policy: raw UTF-8, NFC hoặc dạng khác, có lý do và phiên bản.
- [ ] Áp dụng policy ở **server**, không chỉ JavaScript/mobile UI.
- [ ] Dùng cùng quy tắc cho tạo và xác minh một bản ghi, kể cả đăng ký, login, đổi và reset.
- [ ] Lưu `unicode_rule` hoặc identifier đủ để xác minh hash legacy theo đúng policy lúc tạo.
- [ ] Tách canonicalization email/username khỏi xử lý mật khẩu; không tái dùng hàm trim/lowercase.
- [ ] Không âm thầm sửa, cắt, bỏ dấu, trim hoặc casefold password ngoài policy có chủ đích.
- [ ] Phân biệt grapheme, code point, UTF-16 code unit và UTF-8 byte khi kiểm tra độ dài.
- [ ] Kiểm tra input size trước và sau normalization để tránh DoS.
- [ ] Dùng decode UTF-8 hợp lệ/nhất quán; không âm thầm thay byte lỗi bằng ký tự thay thế.
- [ ] Test dữ liệu tiếng Việt dựng sẵn/phân rã, dấu kết hợp, emoji, ZWJ và ký tự tương thích.
- [ ] Test cùng vector từ browser, mobile, CLI và backend trên runtime được hỗ trợ.
- [ ] Không tự truncate bcrypt ở 72 byte; ghi nhận hành vi legacy trước khi di chuyển.
- [ ] Kiểm tra denylist trên cùng bí mật hiệu lực mà KDF sẽ xử lý, có thể thêm rule chặn rộng hơn được phê duyệt.
- [ ] Tạo hash bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng và work factor benchmark; không lưu SHA-256(password) trực tiếp.
- [ ] Không dùng client-side password validator làm kiểm soát duy nhất; server từ chối request sai rõ ràng.
- [ ] Với migration, verify theo policy cũ trước, rehash/đặt lại có chủ đích và CAS tránh race.
- [ ] Khi đổi/reset password, quản lý session revocation, MFA và token khôi phục đúng chính sách.
- [ ] Không log plaintext, normalized password, password bytes, hash hoặc pepper khi debug.
- [ ] Kiểm thử rollout/rollback qua các node và kiểm tra policy/config drift.

## 23. Câu hỏi tự kiểm tra

1. **Hai chuỗi `é` và `e + U+0301` có luôn cùng byte UTF-8 không?** Không. Chúng có thể hiển thị giống nhau nhưng byte khác nếu không áp cùng normalization.
2. **Vì sao JS `.length` khác Python `len()` với emoji `🔐`?** JavaScript đếm 2 UTF-16 code unit, Python thường đếm 1 code point.
3. **NFC và NFKC khác nhau như thế nào?** NFC xử lý tương đương chuẩn tắc; NFKC còn gom một số tương đương tương thích như fullwidth.
4. **Client có quyền quyết định Unicode policy cuối cùng không?** Không. Server phải có policy có thẩm quyền và áp dụng nhất quán.
5. **Nếu signup dùng NFC nhưng login dùng raw, rủi ro gì?** Chuỗi phân rã/dựng sẵn có thể không khớp tùy client, gây lỗi đăng nhập.
6. **Tại sao không tự `trim()` mật khẩu?** Vì dấu cách có thể là một phần bí mật và việc trim làm thay đổi input.
7. **Có thể dùng 72 ký tự làm ngưỡng bảo đảm cho bcrypt không?** Không. Nhiều triển khai bcrypt bị giới hạn theo 72 **byte**.
8. **PHC string của Argon2id có tự ghi rule NFC/NFD của ứng dụng không?** Không; cần metadata chính sách riêng nếu hệ thống có các cách tiền xử lý khác nhau.
9. **Vì sao không normalize hash cũ trực tiếp trong DB?** Hash không phải mật khẩu plaintext, không thể đảo ngược để chuẩn hóa lại.
10. **Nếu password đã xác minh theo legacy raw, nâng sang NFC cần làm gì?** Có chủ đích chính sách, tạo verifier mới từ mật khẩu người dùng vừa nhập hợp lệ, cập nhật có điều kiện hoặc yêu cầu đặt lại khi cần.
11. **Có nên kiểm tra denylist bằng raw input nếu KDF dùng NFC không?** Không nên chỉ kiểm tra raw; cần xét giá trị hiệu lực theo policy để tránh bypass.
12. **Tại sao không log password bytes dưới dạng hex khi debug?** Vì hex là biểu diễn có thể chuyển ngược thành mật khẩu.
13. **Unicode normalization giúp chống dò hash ngoại tuyến không?** Không thay KDF: vẫn cần salt, cost và thuật toán password hashing chuyên dụng.

**Ghi nhớ:** **Khác biệt client và server trong xử lý Unicode** có thể biến hai mật khẩu trông như nhau thành **hai chuỗi byte khác nhau**, hoặc âm thầm gom nhiều bí mật thành một nếu client tùy tiện normalize/trim/lowercase. Hãy định nghĩa **quy tắc Unicode có phiên bản ở server**, áp dụng nhất quán khi tạo và xác minh, phân biệt byte với ký tự hiển thị, test xuyên browser/mobile/backend và giữ tương thích với hash legacy. Sau bước Unicode, mật khẩu vẫn phải được bảo vệ bằng **Argon2id, scrypt, bcrypt hoặc PBKDF2 có salt và work factor phù hợp**, kèm denylist, rate limit và quản lý phiên an toàn.
