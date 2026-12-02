# Unicode trong mật khẩu: từ ký tự nhìn thấy đến byte dùng cho password hashing

**Chương:** Unicode và chuẩn hóa  
**Chủ đề:** Unicode trong mật khẩu  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa hai chiều; so sánh Argon2id, bcrypt, scrypt và PBKDF2; sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **glyph, code point, grapheme cluster, Unicode string và UTF-8 bytes** trong quá trình xác minh mật khẩu.
2. Giải thích vì sao hai mật khẩu **trông giống nhau** có thể có các byte khác nhau và khiến Argon2id/bcrypt/scrypt/PBKDF2 trả kết quả không khớp.
3. Phân biệt **NFC/NFD** với **NFKC/NFKD**, cũng như các phép biến đổi không phải normalization như lowercase, casefold, trim và loại dấu.
4. Thiết kế một **password input profile có phiên bản**, áp dụng giống nhau trong đăng ký, đăng nhập, đổi mật khẩu và reset mật khẩu.
5. Nhận biết hệ quả của Unicode đối với **giới hạn byte**, đặc biệt ngưỡng **72 byte của bcrypt**, và tránh cắt mật khẩu âm thầm.
6. Lập kế hoạch nâng cấp từ legacy Unicode policy mà không tự đoán mọi biến thể, không hạ cấp thuật toán và không ghi đè credential mới.
7. Thực hành Python với unicodedata, UTF-8, Argon2id và bộ kiểm thử Unicode có dữ liệu giả.

## 1. Mật khẩu ở giao diện là văn bản; KDF xử lý byte

Người dùng có thể gõ mật khẩu gồm chữ tiếng Việt, emoji, khoảng trắng, dấu thanh hoặc ký tự từ nhiều hệ chữ:

~~~text
Mật-khẩu-của-tôi-2026!
Một passphrase có dấu và 🔐
Café-rất-dài
~~~

Ở giao diện, đó là **chuỗi văn bản**. Ở cấp mật mã, các thuật toán password hashing thực hiện công việc trên **dãy byte** hoặc trên đầu vào đã được thư viện chuyển thành byte.

Có thể mô tả đường đi như sau:

~~~text
Người dùng gõ ký tự
        ↓
Unicode string trong ứng dụng
        ↓
Quy tắc chuẩn hóa (nếu được policy chọn)
        ↓
UTF-8 encoding → dãy byte
        ↓
Argon2id / bcrypt / scrypt / PBKDF2
        ↓
Password verifier + salt + work factor + metadata
~~~

Vì vậy, một điều kiện cần để verify password cũ là phải tạo lại **đúng byte đầu vào đã dùng khi tạo hash**, theo đúng input policy lịch sử của record đó.

Password hashing khác mã hóa thông thường: không thể giải mã password verifier để lấy lại mật khẩu gốc rồi tự sửa Unicode. Nếu một bản ghi cũ không thể được xác minh theo profile đã biết, phải dùng đường khôi phục có xác thực, không tự bịa thêm một phép chuyển đổi.

### Ví dụ: hai cách viết chữ é

~~~text
Cách A: U+00E9             → "é"            → UTF-8: C3 A9
Cách B: U+0065 + U+0301   → "e" + dấu sắc  → UTF-8: 65 CC 81

Người dùng thường nhìn thấy chữ giống nhau.
Nhưng chuỗi code point khác nhau và bytes khác nhau.
~~~

Nếu ứng dụng lấy byte UTF-8 trực tiếp rồi hash, hai biểu diễn sẽ là **hai password input khác nhau**. Nếu hệ thống áp dụng NFC nhất quán trước UTF-8, chúng trở thành cùng một đầu vào KDF.

**KDF không tự hiểu “chữ có dấu”.** Cả Argon2id và PBKDF2 đều không biết người dùng đã nhập tiếng Việt hay tiếng Pháp; chúng chỉ xử lý byte.

## 2. Phân biệt code point, glyph, grapheme, encoding

| Thuật ngữ | Giải thích ngắn | Hệ quả khi xử lý mật khẩu |
| --- | --- | --- |
| **Glyph** | Hình dạng ký tự được vẽ bằng font/rendering | Hai chuỗi khác nhau có thể nhìn rất giống |
| **Unicode code point** | Mã như U+00E9, U+0301 hoặc U+1F510 | Một chữ nhìn thấy có thể dùng nhiều code point |
| **Grapheme cluster** | Đơn vị ký tự mà con người thường cảm nhận là một | Emoji ZWJ và dấu kết hợp có thể gồm nhiều code point |
| **UTF-8 encoding** | Biến code point thành chuỗi byte từ 1 đến 4 byte mỗi code point | Password KDF làm việc với kết quả encoding |
| **UTF-16 code unit** | Đơn vị lưu trữ trong các môi trường như JavaScript | JS string.length không phải số glyph hoặc byte UTF-8 |
| **Normalization** | Biến đổi văn bản theo các dạng chuẩn Unicode | Quy định những biểu diễn nào được xem là tương đương |

Những ví dụ đáng nhớ:

| Ví dụ | Số code point | Byte UTF-8 | Ghi chú |
| --- | ---: | ---: | --- |
| Chữ ASCII A | 1 | 1 | Trường hợp đơn giản |
| Chữ é dựng sẵn | 1 | 2 | U+00E9 |
| e + combining acute accent | 2 | 3 | U+0065 U+0301 |
| Một emoji ổ khóa 🔐 | 1 | 4 | JavaScript thường đếm 2 UTF-16 code units |
| Emoji 👩‍💻 | 3 | 11 | Có ZWJ, thường hiển thị như một biểu tượng |

Một giao diện đếm **8 ký tự** không mặc nhiên tương đương **8 byte**. Với mật khẩu Unicode, số code point, grapheme cluster, UTF-16 code unit và số byte có thể khác nhau.

**Không dùng chiều dài biểu diễn làm thước đo trực tiếp cho độ mạnh.** Một emoji tiêu tốn nhiều byte không tự làm mật khẩu khó đoán. Mật khẩu lặp lại hoặc phổ biến vẫn có thể bị thử theo từ điển.

### Đặc thù JavaScript và Python

Trong Python 3, len(str) thường đếm code point. Trong JavaScript, thuộc tính length đếm UTF-16 code units. Đối với ký tự ngoài Basic Multilingual Plane như 🔐, hai môi trường có thể trả số khác nhau dù người dùng nhìn thấy một ký tự.

Nếu frontend từ chối “mật khẩu dài 64” bằng JS length nhưng backend dùng UTF-8 bytes, người dùng có thể gặp hành vi khác nhau giữa web và mobile. **Backend phải định nghĩa và thực thi policy cuối cùng**, không phụ thuộc cách frontend đếm ký tự.

## 3. Unicode normalization: NFC, NFD, NFKC, NFKD

Unicode hỗ trợ nhiều cách biểu diễn ký tự có dấu. Phần quan trọng nhất là **canonical equivalence** và **compatibility equivalence**.

| Dạng | Tên đầy đủ | Ý nghĩa thực hành |
| --- | --- | --- |
| **NFC** | Normalization Form C | Phân rã canonical rồi gộp thành ký tự dựng sẵn khi có thể |
| **NFD** | Normalization Form D | Phân rã canonical thành các thành phần cơ sở và dấu kết hợp |
| **NFKC** | Normalization Form KC | Xử lý cả compatibility equivalence rồi gộp |
| **NFKD** | Normalization Form KD | Phân rã canonical và compatibility mà không gộp |

Với é:

~~~text
NFC("e" + U+0301) = "é"
NFD("é")          = "e" + U+0301
~~~

NFC và NFD đều giúp hai chuỗi **canonical-equivalent** được biến đổi về một biểu diễn giống nhau nếu áp dụng nhất quán. Để mật khẩu sử dụng UTF-8 ổn định, một ứng dụng thường chọn **một** dạng cho cả create và verify.

### NFKC có thể gộp nhiều chuỗi hơn NFC

~~~text
NFKC("Ａ") = "A"   # Fullwidth Latin A → ASCII A
NFKC("①") = "1"   # Số khoanh tròn → chữ số 1
NFKC("ﬁ") = "fi"  # Ligature → hai chữ Latin
~~~

NFKC hữu ích trong một số loại văn bản nhưng có thể làm **một số mật khẩu mà người dùng coi là khác nhau trở thành cùng bí mật**. Vì thế không nên thay NFC bằng NFKC chỉ vì “NFKC làm sạch nhiều hơn”. Phải đánh giá thay đổi về tập mật khẩu được chấp nhận, UX, quyền riêng tư và khả năng xác minh dữ liệu cũ.

### Chuẩn hóa không phải sửa chính tả

Những thao tác sau **không phải** tương đương NFC:

- Tự chuyển chữ hoa thành chữ thường.
- Gọi casefold để coi nhiều chữ cái khác nhau là một.
- Xóa dấu thanh hoặc bỏ dấu của chữ tiếng Việt.
- Tự bỏ khoảng trắng đầu/cuối hoặc gộp nhiều khoảng trắng.
- Thay các ký tự trông giống nhau từ những hệ chữ khác nhau.
- Bỏ tất cả zero-width characters hoặc variation selectors.

Ví dụ, NFC không biến “Mật khẩu” thành “mat khau”, cũng không tự đổi “PassWord” thành “password”. Đây là các phép thay đổi **nội dung bí mật**, không phải chuẩn hóa canonical.

**Quy tắc cốt lõi:** password phải được giữ nguyên ngoài các phép biến đổi mà input profile đã công bố và áp dụng nhất quán. Không bí mật sửa password để “giúp người dùng”.

## 4. Tại sao Unicode tiếng Việt dễ gây nhầm lẫn?

Tiếng Việt có nguyên âm biến đổi và dấu thanh, ví dụ ă, â, ê, ô, ơ, ư và các dấu sắc, huyền, hỏi, ngã, nặng.

Một chữ như ậ có thể được biểu diễn bởi ký tự dựng sẵn hoặc những code point bao gồm chữ cơ sở và dấu kết hợp. Bộ gõ, IME, văn bản dán từ tài liệu, ứng dụng chat, thiết bị di động và cách xử lý của một số hệ thống có thể tạo ra chuỗi code point khác nhau.

Ví dụ minh họa luồng lỗi:

~~~text
Đăng ký:
  Nhập một chữ có dấu ở dạng decomposed
  → hash raw UTF-8, lưu Argon2id verifier

Đăng nhập:
  Nhập chữ nhìn tương tự
  → client/server chuyển sang NFC
  → UTF-8 bytes khác với dữ liệu cũ
  → xác minh không thành công

Người dùng nhìn password có vẻ đúng nhưng bị báo sai.
~~~

Không cần kết luận bộ gõ nào “sai”. Điều cần sửa là **hợp đồng xử lý đầu vào thiếu nhất quán giữa các luồng**.

Ngược lại, có trường hợp người dùng **cố ý** dùng hai chuỗi Unicode khác nhau làm hai mật khẩu khác nhau. Khi hệ thống chọn NFC/NFKC, một số chuỗi trở thành tương đương theo policy. Đó là quyết định thiết kế, cần thể hiện trong phiên bản input profile.

## 5. Chọn password input profile có phiên bản

Một hệ thống nên mô tả cách chuyển từ password text sang byte bằng một **input profile**:

~~~text
Profile ví dụ:
  id                 = utf8-nfc-v1
  input              = Unicode text từ request UTF-8 hợp lệ
  normalization      = NFC
  case_change        = none
  trim               = none
  accent_removal     = none
  encoding           = UTF-8 strict
  length_policy      = sau chuẩn hóa, theo ứng dụng
  stored_with_hash   = profile ID hoặc hợp đồng được version hóa
~~~

Một profile cũ có thể là:

~~~text
id                 = utf8-raw-v0
normalization      = none
encoding           = UTF-8 strict
~~~

Đây là ví dụ về **thiết kế**; không có yêu cầu mọi dự án phải hỗ trợ cả hai. Nếu hệ thống đã có một profile từ đầu, càng ít biến thể càng dễ bảo vệ.

### Hai version độc lập

Trong record Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Giá trị v=19 chỉ phiên bản thuật toán Argon2; các trường m/t/p mô tả work factor. Nó **không tiết lộ** mật khẩu được encode raw UTF-8 hay qua NFC.

Vì vậy:

- **KDF scheme/version:** Argon2id, bcrypt, scrypt, PBKDF2, tham số chi phí, salt.
- **Input profile/version:** quy tắc từ Unicode string thành byte của mật khẩu.
- **Credential version:** số phiên bản trạng thái dùng để chống ghi đè/đua tranh khi đổi password hoặc rehash.

Không suy normalization profile từ prefix hash, độ dài salt hoặc số vòng lặp. Nếu dữ liệu legacy thiếu profile, phải khảo sát nguồn gốc chính xác.

## 6. Một pipeline đăng ký và xác minh nhất quán

~~~mermaid
flowchart TD
    A["Nhận password text qua API có bảo vệ"] --> B["Decode request UTF-8 nghiêm ngặt"]
    B --> C["Giới hạn raw input và request size"]
    C --> D["Lựa chọn input profile server-side"]
    D --> E["Áp dụng NFC nếu profile quy định"]
    E --> F["UTF-8 encode một cách nhất quán"]
    F --> G["Kiểm tra bytes length và password policy"]
    G --> H{"Tạo hay xác minh?"}
    H -->|Tạo mới| I["Argon2id + salt ngẫu nhiên mới + work factor"]
    H -->|Verify| J["Validate record format/cost; KDF verify"]
    I --> K["Lưu hash và input profile"]
    J --> L{"Khớp password?"}
    L -->|Không| M["Phản hồi chung, rate limit"]
    L -->|Có| N["MFA, risk checks, session; xét rehash"]
~~~

### Các điểm không được đặt sai

1. **Decode phải xác định:** không tự đoán Latin-1 hoặc mã hóa khác khi UTF-8 không hợp lệ.
2. **Giới hạn raw trước normalization:** tránh input cực lớn khiến CPU/RAM bị chiếm trong bước xử lý văn bản.
3. **Input profile do server quyết định:** không nhận profile do client tự chọn để mở thêm cách verify.
4. **Normalize trước KDF:** không normalize encoded hash PHC/bcrypt sau khi đã tạo.
5. **Không trim/lowercase ngầm:** đây là thay đổi bí mật ngoài profile.
6. **Kiểm tra record trước KDF:** metadata cost sai có thể gây DoS dù Unicode hợp lệ.
7. **Xác thực đầy đủ:** verify password đúng chưa đồng nghĩa được cấp phiên nếu còn MFA và risk policy.

### Bốn đường phải dùng cùng policy

- Đăng ký mật khẩu mới.
- Đăng nhập bằng mật khẩu hiện có.
- Đổi mật khẩu khi có phiên đăng nhập.
- Reset password/đặt mật khẩu mới qua recovery flow.

Một lỗi thông dụng là đăng ký qua web có NFC, nhưng reset qua mobile lại dùng raw hoặc NFKC. Sau reset, một client đăng nhập được còn client kia thất bại. Dùng **một adapter password input** ở backend, chia sẻ logic và test fixtures.

## 7. Frontend không phải nguồn chân lý của normalization

Trình duyệt và ứng dụng mobile có thể:

- Dùng bộ gõ tiếng Việt khác nhau, IME, autocorrect hoặc copy/paste.
- Gửi chuỗi qua JSON, HTML form, native SDK hoặc password manager.
- Đếm độ dài theo UTF-16 code units thay vì byte UTF-8.
- Tự gọi normalize khi người dùng nhập hoặc chỉ lúc submit.
- Có Unicode database/runtime khác nhau.

Server không thể giả định mọi client đã normalize. Ngay cả khi frontend dùng NFC, backend vẫn nên áp dụng profile theo logic trung tâm; NFC là một phép chuẩn hóa có tính lặp lại đối với cùng dữ liệu hợp lệ.

**Không áp dụng bí mật một phép NFKC ở client trong khi server dùng raw/NFC.** Nếu client xóa dấu hoặc trim, server không thể khôi phục chuỗi người dùng đã gõ, và password reset/login từ client khác sẽ sai.

### UX thân thiện nhưng không làm thay password

Nên cho phép người dùng:

- Dùng password manager.
- Hiển thị/ẩn password trên thiết bị có kiểm soát.
- Nhập passphrase dài có Unicode nếu chính sách cho phép.
- Nhận thông báo lỗi chung, nhưng có hướng dẫn kiểm tra bố cục bàn phím/bộ gõ khi không đăng nhập được.
- Khôi phục tài khoản qua luồng được xác thực nếu không thể tái hiện mật khẩu.

Không cần hiển thị cho người dùng các byte hash hoặc thông điệp như “bạn đang nhập dạng decomposed”, vì việc tiết lộ đặc điểm một phần của password có thể không phù hợp với chống lộ thông tin và gây khó hiểu.

## 8. Độ dài: code point không phải UTF-8 byte

Một ví dụ nhỏ:

~~~python
text = "é"
decomposed = "e\u0301"

print(len(text))                       # 1 code point
print(len(decomposed))                 # 2 code point
print(len(text.encode("utf-8")))       # 2 bytes
print(len(decomposed.encode("utf-8"))) # 3 bytes
~~~

Nếu profile sử dụng NFC, hai chuỗi trên sẽ cho ra cùng UTF-8 bytes sau khi chuẩn hóa. Nhưng **giới hạn request trước normalize** và **giới hạn byte sau normalize** vẫn là hai phép kiểm tra có vai trò khác nhau.

Một hệ thống có thể định nghĩa:

1. **HTTP body/input raw cap:** ngăn lạm dụng hàng megabyte ký tự.
2. **Text processing budget:** ngăn hàng nghìn dấu kết hợp hoặc input cực dài tiêu tốn tài nguyên.
3. **Password length policy:** thỏa yêu cầu khả dụng và chống mật khẩu quá ngắn, với cách đo được định nghĩa rõ.
4. **Post-normalization byte cap:** phù hợp thư viện KDF mà không cắt âm thầm.
5. **KDF concurrency cap:** giới hạn RAM/CPU trên toàn hệ thống, độc lập độ dài password.

Không đặt tối đa 20 byte chỉ vì muốn “20 ký tự”: chữ có dấu hoặc emoji có thể dùng nhiều byte. Đồng thời không dùng số byte lớn làm dấu hiệu password có entropy cao.

### Tuyệt đối tránh cắt mật khẩu âm thầm

Đoạn sau là **anti-pattern**, không dùng:

~~~python
# SAI: có thể cắt giữa UTF-8 code point và làm mất suffix.
password_bytes = password.encode("utf-8")[:72]
~~~

Nếu input vượt giới hạn thư viện hoặc chính sách, **từ chối rõ và an toàn** thay vì tự cắt bytes, code points hay graphemes. Nếu backend xử lý input bằng normalization và encoding nhất quán, dữ liệu người dùng cung cấp phải được giữ nguyên trong giới hạn profile.

## 9. Bcrypt có giới hạn lịch sử 72 byte

Bcrypt là trường hợp cần đặc biệt thận trọng. Nhiều triển khai lịch sử chỉ sử dụng **72 byte đầu tiên** của input; một số thư viện mới có thể từ chối input dài hơn thay vì cắt.

| Mật khẩu giả | Ước tính UTF-8 | Điều cần nhớ |
| --- | ---: | --- |
| 72 ký tự ASCII a | 72 byte | Vừa ngưỡng |
| 36 chữ é (dạng NFC) | 72 byte | Chỉ 36 code points |
| 24 emoji 🔐 | 96 byte | Vượt 72 byte |
| Nhiều dấu kết hợp | Phụ thuộc biểu diễn | Raw bytes khác NFC bytes |

Nếu một hệ thống cũ lưu bcrypt bằng thư viện **cắt input âm thầm**, hai mật khẩu giống nhau ở 72 byte đầu nhưng khác suffix có thể bị xem là cùng một password.

**Không đổi kiểu password input rồi hy vọng bcrypt tự xử lý Unicode.** Chính sách cũ có thể liên quan đến normalization, UTF-8 và giới hạn byte; tất cả ảnh hưởng đường verify.

### Đường migration nguy hiểm

Giả sử người dùng nhập một passphrase 100 byte để đăng nhập vào bcrypt verifier cũ và thư viện báo đúng sau khi chỉ xét 72 byte đầu. Suffix của ứng viên **chưa được chứng minh là bí mật gốc**.

Nếu tự động hash nguyên 100 byte thành Argon2id và coi như nâng cấp, ứng dụng có thể thay credential dựa trên phần chưa được kiểm tra. Cần đánh giá hành vi thư viện legacy và dùng **step-up/đặt lại mật khẩu an toàn** thay vì tự nâng cấp trường hợp này.

Một số hệ thống sử dụng pre-hash trước bcrypt để xử lý chuỗi dài. **Không tự tạo sơ đồ tiền băm tùy tiện**; cần xác định scheme chính xác, encoding, format, version và khả năng tương thích với hệ thống cũ. Nếu thiết kế mới có quyền lựa chọn, Argon2id/scrypt thường phù hợp hơn cho passphrase Unicode dài.

## 10. Tác động tới Argon2id, scrypt và PBKDF2

Unicode không thay đổi bản chất password KDF. Các thuật toán có nhiệm vụ tính toán khó trên dãy byte cùng salt và tham số.

| KDF | Tham số lưu theo record | Liên quan đến Unicode |
| --- | --- | --- |
| Argon2id | PHC: version, m/t/p, salt, digest | Phải dùng đúng bytes theo input profile |
| bcrypt | Prefix, cost, salt/hash | Lưu ý 72-byte legacy behavior |
| scrypt | N/r/p, salt, dkLen | UTF-8 bytes được chuẩn hóa đúng profile |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen | Không tự đổi encoding/PRF khi verify record cũ |

Nếu một ứng dụng nâng work factor của Argon2id từ m=32768 lên m=65536, đó là **KDF migration**. Nếu chuyển từ raw UTF-8 sang NFC UTF-8, đó là **input profile migration**. Có thể thực hiện cùng lúc trong lần tạo hash mới nhưng phải kiểm soát và ghi lại **cả hai thay đổi**.

**Password hashing vẫn phải một chiều.** Không giải mã password hash để “thay normalization”. Khi chỉ có password verifier mà không có plaintext, không thể tính lại verifier với profile mới. Cần mật khẩu vừa được xác minh hoặc một lần reset hợp lệ.

## 11. Thực hành Python: các biểu diễn Unicode và normalization

Đoạn code sau chỉ xử lý **dữ liệu giả** để minh họa code points và UTF-8 bytes.

~~~python
import unicodedata

composed = "\u00e9"     # é, U+00E9
decomposed = "e\u0301"  # e + COMBINING ACUTE ACCENT

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")

print([f"U+{ord(ch):04X}" for ch in composed])
print([f"U+{ord(ch):04X}" for ch in decomposed])
print(composed.encode("utf-8").hex())    # c3a9
print(decomposed.encode("utf-8").hex())  # 65cc81

# NFC đưa canonical-equivalent strings về một cách biểu diễn.
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)

# NFD cũng đưa chúng về một cách phân rã canonical.
assert unicodedata.normalize("NFD", composed) == (
    unicodedata.normalize("NFD", decomposed)
)

# Compatibility mapping khác canonical normalization.
assert unicodedata.normalize("NFC", "Ａ") == "Ａ"
assert unicodedata.normalize("NFKC", "Ａ") == "A"
assert unicodedata.normalize("NFKC", "①") == "1"

# NFC không phải lowercase, bỏ dấu hay trim.
assert unicodedata.normalize("NFC", "PassWord") == "PassWord"
assert unicodedata.normalize("NFC", " Mật khẩu ") == " Mật khẩu "
~~~

Kết quả mong đợi:

~~~text
"é"          UTF-8 = c3a9
"e\u0301"    UTF-8 = 65cc81

NFC("é") == NFC("e\u0301")
NFKC("Ａ") == "A"
NFC("Ａ") != "A"
~~~

Các ví dụ này không được dùng để đăng các bytes mật khẩu thật vào log. Trong sản phẩm, **không log plaintext hoặc normalized password**, kể cả khi muốn điều tra lỗi Unicode.

## 12. Ví dụ Python: input profile có version kết hợp Argon2id

Đây là ví dụ có chủ ý **giữ profile riêng với PHC hash**. Dùng thư viện argon2-cffi và hai profile minh họa: raw UTF-8 cho legacy, NFC UTF-8 cho hash mới.

~~~python
# Cài argon2-cffi trong môi trường dự án.
import unicodedata
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

CURRENT_PROFILE = "utf8-nfc-v1"
LEGACY_PROFILE = "utf8-raw-v0"

# Các hạn mức dưới đây chỉ là ví dụ cho ứng dụng cụ thể;
# không phải tiêu chuẩn chung về độ dài password.
MAX_RAW_INPUT_BYTES = 4096
MAX_KDF_INPUT_BYTES = 4096

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # 64 MiB, cần benchmark
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

@dataclass(frozen=True)
class Credential:
    phc_hash: str
    input_profile: str

def password_to_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Password must be Unicode text")

    # Không lower/trim/casefold.
    raw = password.encode("utf-8", errors="strict")
    if len(raw) > MAX_RAW_INPUT_BYTES:
        raise ValueError("Raw password input too large")

    if profile == CURRENT_PROFILE:
        processed = unicodedata.normalize("NFC", password)
    elif profile == LEGACY_PROFILE:
        processed = password
    else:
        raise ValueError("Unsupported password input profile")

    encoded = processed.encode("utf-8", errors="strict")
    if len(encoded) > MAX_KDF_INPUT_BYTES:
        raise ValueError("KDF password input too large")

    return encoded

def hash_new_password(password: str) -> Credential:
    encoded = password_to_bytes(password, CURRENT_PROFILE)
    # Thư viện tự sinh salt mới.
    return Credential(
        phc_hash=hasher.hash(encoded),
        input_profile=CURRENT_PROFILE,
    )

def verify_password(record: Credential, password: str) -> bool:
    encoded = password_to_bytes(password, record.input_profile)

    # Mã production còn cần validate PHC format, version
    # và resource bounds trước khi gọi KDF.
    try:
        return hasher.verify(record.phc_hash, encoded)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Lỗi format/metadata khác sai mật khẩu.
        raise RuntimeError("Verifier record invalid") from exc

composed = "\u00e9"
decomposed = "e\u0301"

# Hash mới dùng NFC: hai cách viết canonical-equivalent đều đúng.
current = hash_new_password(composed)
assert verify_password(current, composed)
assert verify_password(current, decomposed)

# Hash legacy raw: phải tái hiện đúng byte lịch sử.
legacy = Credential(
    phc_hash=hasher.hash(
        password_to_bytes(decomposed, LEGACY_PROFILE)
    ),
    input_profile=LEGACY_PROFILE,
)
assert verify_password(legacy, decomposed)
assert not verify_password(legacy, composed)
~~~

### Bài học từ đoạn code

- **Input profile server-side:** record đã lưu quyết định profile dùng để verify; client không được gửi một tên profile tùy ý làm đường bypass.
- **NFC trước encode:** hai biểu diễn canonical-equivalent được đưa về cùng UTF-8 bytes.
- **Legacy raw riêng:** không tùy tiện normalize hash cũ để mong nó verify.
- **Salt độc lập:** thư viện tạo salt mới cho hash mới, không lưu password gốc.
- **Argon2id output:** PHC chứa phiên bản thuật toán và chi phí, không chứa Unicode profile.
- **Không đổi lỗi:** record hỏng cần telemetry riêng, không phải tự thử thêm ba cách normalize.

Ví dụ **chưa phải auth service production**: nó không triển khai parse/validate metadata PHC, KDF concurrency, rate limit, MFA, pepper, CSRF, session management, xử lý lỗi mạng hay race khi ghi DB. Các thành phần đó vẫn bắt buộc ở luồng đăng nhập đầy đủ.

## 13. Cần lưu metadata gì cho một password verifier?

Một schema minh họa:

~~~json
{
  "account_id": "user-example-42",
  "password_input_profile": "utf8-nfc-v1",
  "password_scheme": "argon2id",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>",
  "credential_version": 7
}
~~~

Đây chỉ là record minh họa với chỗ giữ chỗ cho salt/digest.

| Trường | Tác dụng |
| --- | --- |
| password_input_profile | Quy tắc chuyển Unicode string thành bytes |
| password_scheme | Algorithm/verifier dispatch đã được server allowlist |
| password_hash | Bộ xác minh có salt và KDF cost |
| credential_version | Chống race giữa login rehash và đổi/reset password |
| account_id | Liên kết record với đúng tài khoản |

Đối với bcrypt, scrypt và PBKDF2 legacy, record có thể có **format khác**, nhưng vẫn cần biết input profile. Không tự đoán profile từ chiều dài hash hoặc prefix thuật toán.

**Không lưu normalized password như một cột phụ.** Chỉ lưu verifier và metadata cần thiết. Salt thường công khai nhưng password verifier vẫn là dữ liệu nhạy cảm; pepper (nếu có) giữ bí mật ngoài DB.

## 14. Migration từ raw UTF-8 sang NFC: bài toán tương thích

Giả sử hệ thống cũ tạo Argon2id từ raw UTF-8:

~~~text
v0 đăng ký:
  user nhập "e" + U+0301
  raw UTF-8 = 65 CC 81
  verifier = Argon2id(65 CC 81, salt_old)

v1 đăng nhập nếu thay code một cách thiếu kiểm soát:
  user nhập "e" + U+0301
  NFC      = U+00E9
  UTF-8    = C3 A9
  verify với verifier cũ -> không khớp
~~~

Dù người dùng nhập giống trước, hệ thống đã thay **định nghĩa password input**. Vì vậy không thể chỉ sửa một hàm normalize chung rồi triển khai trên toàn bộ database.

### Kế hoạch migration hợp lý

1. **Kiểm kê dữ liệu lịch sử:** thời điểm tạo hash, mã tạo/verify cũ, thư viện/bcrypt behavior, encoding và mọi biến đổi có thể đã diễn ra.
2. **Xác định profile gốc** cho các record đã biết, bằng metadata hoặc mapping được thẩm định.
3. **Chỉ chấp nhận các profile legacy đã phê duyệt**, không mở tập heuristic thử mọi biến thể.
4. Khi người dùng đăng nhập, **verify đúng theo profile gốc của record**.
5. Sau khi verify thành công và hoàn tất các điều kiện policy, có thể **tạo hash mới** từ ứng viên theo NFC profile với salt mới và KDF hiện hành.
6. Cập nhật **hash + input profile + credential version** bằng một giao dịch có điều kiện.
7. Nếu credential đã đổi trong lúc verify/rehash, **không ghi đè**; xử lý xung đột và kiểm tra lại khả năng cấp session theo policy.
8. Nếu không thể chứng minh profile lịch sử, dùng **password reset được bảo vệ**, không tự thử raw/NFC/NFKC/lowercase trong cùng request.

### Vì sao cần compare-and-swap?

Một request A đăng nhập bằng password cũ và đang tính hash NFC mới. Đồng thời request B đổi hoặc reset mật khẩu. Nếu A ghi đè kết quả rehash mà không kiểm tra version, thao tác của B có thể bị đảo ngược.

~~~sql
-- SQL minh họa.
UPDATE account_credentials
SET password_verifier = :new_argon2id_hash,
    password_input_profile = 'utf8-nfc-v1',
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_verifier;
~~~

Nếu câu lệnh cập nhật **0 dòng**, không tiếp tục ghi đè. Việc cấp phiên cũng phải tôn trọng trạng thái credential/session mới nhất khi chính sách yêu cầu.

### Migration có thể thay đổi tập mật khẩu được chấp nhận

Trước migration, raw profile có thể chỉ chấp nhận đúng dãy bytes decomposed. Sau migration, NFC profile có thể chấp nhận cả composed và decomposed canonical-equivalent.

Đây là **thay đổi có chủ đích**, không phải hành vi hoàn toàn tương đương về bảo mật. Nếu chọn NFKC, tập các chuỗi được gom lại còn rộng hơn. Nhóm sản phẩm và bảo mật phải hiểu rõ và kiểm thử.

**Không rehash từ hash cũ như thể nó là mật khẩu.** Password hashing là một chiều; hệ thống cần mật khẩu ứng viên đã xác minh hoặc một lần reset hợp lệ để sinh verifier mới.

## 15. Tại sao không thử raw, NFC, NFKC rồi lowercase cho đến khi đúng?

Một cách vá lỗi đôi khi được đề xuất:

~~~text
Nếu Argon2id verify thất bại:
  thử raw bytes
  thử NFC bytes
  thử NFKC bytes
  thử lowercase bytes
  thử bỏ dấu tiếng Việt
  nếu một cách đúng thì cho đăng nhập
~~~

Đây là **fallback mù có rủi ro**:

- Mở rộng tập chuỗi có thể được chấp nhận như cùng password.
- Tăng chi phí KDF nhiều lần cho một request và dễ bị DoS.
- Tạo khác biệt timing và code path khó kiểm toán.
- Không giải thích được hành vi khác giữa đăng nhập, đổi và reset password.
- Che giấu vấn đề schema/metadata thật sự và kéo dài thời gian tồn tại legacy.
- Mở đường cho nhầm lẫn algorithm/version nếu cùng lúc thử cả hash nhanh yếu.

Chỉ verify theo **profile đã được gắn với record**. Nếu không xác định được, thiết kế quy trình khôi phục an toàn. Không cấp quyền dựa trên một heuristic “chuỗi trông gần đúng”.

## 16. Unicode confusables và những ký tự vô hình

Một số chữ khác hệ thống viết có hình dạng tương tự nhau:

~~~text
Latin a      U+0061
Cyrillic а   U+0430

Nhiều font làm chúng khó phân biệt bằng mắt,
nhưng chúng là hai code point khác nhau.
~~~

NFC **không cố hợp nhất mọi ký tự trông giống nhau**. Các công cụ chống confusables chủ yếu có ý nghĩa với **identifier, hostname hoặc tên hiển thị** trong những mô hình đe dọa nhất định; không nên tự biến chúng thành phép “đoán mật khẩu đúng” cho password.

Các chuỗi còn có thể chứa:

- Zero Width Joiner (ZWJ).
- Variation selectors.
- Combining marks lặp nhiều lần.
- Khoảng trắng Unicode có hình dạng gần giống.
- Emoji sequences với nhiều code points.

Việc một ký tự khó nhìn không tự động có nghĩa nó nguy hiểm; nhiều người dùng cần Unicode cho passphrase. Nếu ứng dụng cấm một tập code point do yêu cầu vận hành, hãy **công khai/định nghĩa trong policy và kiểm thử nhất quán**, không âm thầm loại bỏ trên một client.

### Username và password có policy khác nhau

Identifier có thể cần canonicalization riêng (ví dụ xử lý domain email, alias hoặc username case policy). **Đừng mang trực tiếp quy tắc tìm tài khoản sang mật khẩu.** Password là bí mật cần xác minh toàn vẹn theo profile đã định.

## 17. Unicode và phòng vệ online/offline

Unicode normalization giải quyết **sự nhất quán của byte đầu vào**, không thay thế các lớp bảo vệ mật khẩu.

### Dò đoán ngoại tuyến

Nếu DB password hash bị lộ, đối phương có thể tự chạy KDF trên thiết bị riêng. Rate limit của login API **không** nhìn thấy các lần thử này. Dữ liệu phải được bảo vệ bằng:

- Argon2id với tham số bộ nhớ/thời gian đã benchmark, hoặc scrypt/bcrypt/PBKDF2 khi phù hợp.
- Salt riêng được sinh ngẫu nhiên.
- Password policy hỗ trợ passphrase dài, kiểm tra mật khẩu bị lộ theo phương pháp phù hợp.
- Bảo vệ database, quyền truy cập, backup và secret manager/pepper nếu dùng.

Một password dài 100 byte UTF-8 nhưng phổ biến vẫn có thể dễ đoán; Unicode không tự tăng entropy.

### Dò đoán trực tuyến và tính sẵn sàng

Một input Unicode rất dài có thể chiếm CPU/RAM trong bước decode/normalize ngay cả **trước** khi chạy Argon2id. Bảo vệ gồm:

- Giới hạn request body và raw text size trước normalization.
- Kiểm tra số bytes sau normalization, không cắt âm thầm.
- Rate limit theo account, source và toàn hệ thống.
- Giới hạn số KDF đồng thời và chi phí của verifier record.
- MFA/passkey và kiểm soát phiên.

Đừng dùng hàm password hash quá đắt làm “phương án xử lý Unicode”: đây là hai vấn đề khác nhau. Một request quá lớn nên bị từ chối **trước KDF**.

## 18. Logging, lỗi xác thực và quyền riêng tư

Việc chẩn đoán Unicode không cho phép ghi bí mật vào log.

**Không log:**

- Raw password hoặc phiên bản đã NFC/NFKC.
- UTF-8 bytes, dạng hex hay danh sách code points của **mật khẩu thực**.
- Password verifier đầy đủ nếu không có lý do vận hành và kiểm soát truy cập thích hợp.
- Pepper, MFA OTP, recovery code hoặc reset token.
- Request body của endpoint login/đổi/reset password trong APM/tracing.

**Có thể log an toàn hơn:** mã lỗi nội bộ có giới hạn, scheme/profile ID thuộc allowlist, app version, trạng thái verifier hỏng (không kèm hash), correlation ID và tín hiệu tổng hợp không tiết lộ nội dung password.

Không hiển thị chi tiết “password sai vì dấu” hoặc “tài khoản này có legacy raw profile” trên login response. Thông tin đó có thể giúp kẻ tấn công hiểu record và tạo khác biệt enumeration. Trả thông báo thất bại chung, vẫn cho người dùng truy cập quy trình reset/recovery đã được xác thực.

### So sánh timing-safe

Với derived key PBKDF2/scrypt tự quản lý, dùng `hmac.compare_digest` khi so hai kết quả cùng loại/độ dài. Với Argon2id và bcrypt, dùng API verify của thư viện.

So sánh timing-safe **không** thay thế normalization, và normalization **không** làm toàn bộ endpoint constant-time. Cần kiểm tra cả DB lookup, rate limit, MFA và trạng thái account.

## 19. Ma trận kiểm thử Unicode trong mật khẩu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| é dựng sẵn vs e + U+0301 ở NFC profile | Đưa về cùng bytes |
| Cùng hai chuỗi ở raw profile | Bytes khác nhau |
| Fullwidth Ａ vs ASCII A ở NFC | Không tự gộp chỉ vì hình dạng |
| Fullwidth Ａ vs ASCII A ở NFKC | Có thể thành cùng chuỗi |
| PassWord vs password | Không tự lowercase/casefold |
| Mật khẩu tiếng Việt có dấu | Không tự bỏ dấu |
| Khoảng trắng đầu/cuối | Không tự trim |
| Một emoji ngoài BMP | UTF-8 4 byte, JS length có thể khác |
| Emoji ZWJ | Không cắt chuỗi theo glyph không rõ |
| Latin a vs Cyrillic а | Không tự map confusables |
| Nhiều combining marks | Kiểm soát giới hạn raw và normalized input |
| Input UTF-8 lỗi | Reject theo encoding contract, không đoán Latin-1 |
| Raw input quá lớn | Từ chối trước normalize/KDF |
| Bytes sau NFC quá giới hạn | Từ chối, không cắt |
| Bcrypt legacy vượt 72 byte | Xử lý policy legacy, không silently truncate |
| Argon2id PHC cost rất lớn | Chặn theo resource bounds trước verify |
| PBKDF2 record với iterations cũ | Verify đúng cost/PRF/profile lịch sử |
| Signup web và login mobile | Cùng profile và cùng kết quả với fixture |
| Password reset rồi login | Tạo mới và verify theo profile hiện hành |
| Legacy raw record | Verify đúng theo raw; migration chỉ sau khi xác minh |
| Record không có profile đáng tin | Không đoán hàng loạt; recovery phù hợp |
| Client tự gửi input_profile=nfkc | Không được chọn đường verify server |
| Rehash cùng lúc đổi password | CAS không ghi đè credential mới |
| KDF fail/pepper KMS lỗi | Fail closed, không mở đường hash yếu |
| Password đúng nhưng chưa MFA | Không cấp full session |
| Log/trace/analytics | Không lộ password, raw bytes hoặc normalized bytes |

### Kiểm thử Python bổ sung

~~~python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert len(composed) == 1
assert len(decomposed) == 2
assert composed.encode("utf-8").hex() == "c3a9"
assert decomposed.encode("utf-8").hex() == "65cc81"

assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
assert unicodedata.normalize("NFC", "Ａ") != "A"
assert unicodedata.normalize("NFKC", "Ａ") == "A"
assert unicodedata.normalize("NFC", " Mật khẩu ") == " Mật khẩu "

assert len("🔐".encode("utf-8")) == 4
assert len(("🔐" * 25).encode("utf-8")) == 100
~~~

Đây là fixture độ dài byte của emoji cụ thể, **không** phải một quy tắc suy luận entropy hay yêu cầu đặt mật khẩu. Số byte của emoji ghép, variation selectors hoặc chuỗi có ZWJ có thể khác.

### Kiểm thử tích hợp đa nền tảng

Tạo tài khoản **giả** bằng web, đăng nhập bằng Android/iOS, đổi mật khẩu qua API và reset bằng mobile browser. Dùng chuỗi có code point được xác định trong fixture để kiểm tra, không ghi password vào log. Ghi lại version của runtime/Unicode data và KDF thư viện khi có vấn đề.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Cho rằng một glyph luôn là một code point | Đếm độ dài sai với dấu kết hợp/emoji | Phân biệt grapheme, code points, UTF-8 bytes |
| Dùng JavaScript length làm byte length | Không đúng với Unicode ngoài ASCII | Encode UTF-8 trước khi kiểm tra byte cap |
| Signup raw nhưng login NFC | Tài khoản hợp lệ có thể bị khóa | Profile thống nhất |
| Trim/lowercase/casefold password ngầm | Thay đổi bí mật ngoài ý người dùng | Giữ nguyên ngoài profile đã chọn |
| Chọn NFKC không đánh giá compatibility | Gom các chuỗi khác nhau | Review chính sách và migration |
| Tin client đã normalize | API/mobile có thể bỏ qua hoặc khác | Backend làm nguồn chân lý |
| Normalize PHC string hoặc salt đã lưu | Hỏng format verifier | Chỉ xử lý input text trước KDF |
| Sửa profile cho mọi hash cũ mà không version | Mật khẩu cũ verify sai | Profile per record hoặc recovery |
| Thử raw/NFC/NFKC cho tới khi match | Mở rộng điều kiện khớp, DoS | Dispatch bằng metadata đáng tin |
| Cắt UTF-8 bytes còn 72 cho bcrypt | Có thể cắt giữa ký tự và mất suffix | Không silent truncation |
| Rehash 100-byte bcrypt legacy mà bỏ qua truncation | Ghi bí mật mới có suffix chưa verify | Step-up/đặt mới an toàn |
| Dùng SHA-256 một vòng vì Unicode | Dò đoán offline rẻ | Dùng password KDF chuẩn |
| Lưu normalized password để debug | Lộ bí mật | Chỉ lưu verifier và profile |
| Biến locale UI thành input profile mới | Đăng nhập không nhất quán | Profile độc lập ngôn ngữ giao diện |
| Tin normalization tạo entropy | Có thể password vẫn phổ biến | Password policy và KDF đúng |
| Không giới hạn input Unicode trước KDF | CPU/RAM DoS | Request cap, normalization budget, KDF quotas |

## 21. Bài tập tình huống

Một dịch vụ lâu năm lưu bcrypt hash bằng raw UTF-8. Phiên bản mới muốn chuyển toàn bộ tài khoản sang Argon2id và NFC. Người dùng thường dùng mật khẩu tiếng Việt, emoji và passphrase dài.

**Câu hỏi 1.** Vì sao nâng cấp trực tiếp tất cả đường login sang NFC có thể gây lỗi cho hash bcrypt cũ?

**Gợi ý:** Hash cũ được tạo từ raw bytes. NFC có thể thay những biểu diễn decomposed thành bytes khác. Phải gắn profile legacy hoặc có đường reset thay vì đổi code mù.

**Câu hỏi 2.** Nếu cùng một chữ có dấu được gõ trên hai bàn phím thành các dãy code point canonical-equivalent, NFC giúp gì?

**Gợi ý:** Đưa về cùng Unicode form trước UTF-8 encoding, giúp verify nhất quán khi profile áp dụng ở cả create và login.

**Câu hỏi 3.** Tại sao không chọn NFKC chỉ vì nhiều trường hợp trở nên giống nhau hơn?

**Gợi ý:** NFKC gộp cả compatibility characters như fullwidth/ligature; điều đó thay đổi tập mật khẩu được công nhận và phải đánh giá an ninh/UX.

**Câu hỏi 4.** Mật khẩu có 25 emoji 🔐 có bao nhiêu byte UTF-8 và rủi ro gì với bcrypt legacy?

**Gợi ý:** Mỗi emoji đó dùng 4 byte, tổng 100 byte; bcrypt legacy có thể chỉ sử dụng 72 byte đầu. Không rehash toàn bộ ứng viên dài khi suffix chưa được xác minh.

**Câu hỏi 5.** Nếu record lưu PHC Argon2id v=19, có đủ để kết luận dùng NFC không?

**Gợi ý:** Không. PHC ghi thuật toán và tham số, không ghi Unicode input profile trừ khi ứng dụng có metadata/hợp đồng riêng.

**Câu hỏi 6.** Tại sao không thử raw, NFC, NFKC, lowercase trong cùng một yêu cầu?

**Gợi ý:** Điều đó mở rộng tập bí mật được chấp nhận, làm nhiều phép KDF tốn tài nguyên và khó kiểm toán. Profile phải gắn với record.

**Câu hỏi 7.** Vì sao migration và đổi mật khẩu cần CAS?

**Gợi ý:** Không được để request login cũ ghi đè hash vừa được reset/đổi từ request khác.

**Câu hỏi 8.** Unicode normalization có ngăn được offline guessing không?

**Gợi ý:** Không. Phòng vệ chính vẫn là password KDF với salt và work factor, mật khẩu khó đoán và bảo vệ DB. Normalization giải quyết tính nhất quán đầu vào.

## 22. Câu hỏi tự kiểm tra

**1. Password KDF nhận glyph hay bytes?**  
Nhận bytes (trực tiếp hoặc sau khi thư viện encode), không hiểu hình dạng ký tự.

**2. NFC khác UTF-8 thế nào?**  
NFC chuẩn hóa Unicode text; UTF-8 mã hóa text thành bytes.

**3. NFKC có phải luôn là lựa chọn an toàn hơn NFC?**  
Không. Compatibility mappings có thể gộp chuỗi khác nhau và cần policy rõ.

**4. Có nên tự bỏ khoảng trắng đầu/cuối password?**  
Không. Đây là thay đổi nội dung bí mật ngoài normalization canonical.

**5. Giới hạn bcrypt 72 áp dụng cho gì?**  
Áp dụng cho **byte**, không phải code point hay grapheme.

**6. Vì sao phải version hóa input profile?**  
Để verify hash cũ bằng đúng quy tắc từ Unicode text thành bytes khi tạo hash.

**7. Có thể thay profile của password verifier cũ mà không biết mật khẩu không?**  
Không thể tạo verifier mới tương đương chỉ từ hash một chiều; cần mật khẩu đã xác minh hoặc reset.

**8. NFC có tự lower-case và loại dấu tiếng Việt không?**  
Không. Hai phép đó là biến đổi khác, không phải tác dụng của NFC.

**9. Nên để frontend hay backend quyết định normalization?**  
Backend là nguồn có thẩm quyền; client có thể hỗ trợ UI nhưng không được chọn profile verify.

**10. Unicode giúp phòng online brute force bằng cách nào?**  
Bản thân Unicode không thay thế rate limit/MFA. Nó chủ yếu cần được xử lý nhất quán để KDF verify đúng và tránh các lỗi đầu vào.

## Ghi nhớ cốt lõi

**Unicode trong mật khẩu là bài toán ánh xạ văn bản thành byte một cách nhất quán trước password hashing.** Hai chuỗi trông giống nhau có thể có code points và UTF-8 bytes khác nhau. NFC xử lý canonical equivalence; NFKC còn có compatibility mapping nên không thể đổi tùy ý. Hãy định nghĩa **password input profile có version**, áp dụng chung cho signup/login/change/reset, giữ nguyên chữ hoa/thường và khoảng trắng ngoài biến đổi được công bố, không cắt bytes âm thầm. Khi migration, verify legacy theo profile đã lưu, rehash với salt mới và CAS. Tiếp tục bảo vệ password verifier bằng **Argon2id/scrypt/bcrypt/PBKDF2, work factor phù hợp, MFA, rate limit và quản lý phiên**, bởi normalization không thay thế bất kỳ lớp bảo vệ nào đó.

## Tài liệu tham khảo

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/) — định nghĩa NFC/NFD/NFKC/NFKD và canonical/compatibility equivalence.
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme clusters.
- [Python unicodedata documentation](https://docs.python.org/3/library/unicodedata.html) — API normalization.
- [Python Unicode HOWTO](https://docs.python.org/3/howto/unicode.html) — code points, encoding và UTF-8.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password policy, xác thực và chống enumeration.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets và nguyên tắc xử lý Unicode.
- [RFC 3629 — UTF-8](https://www.rfc-editor.org/rfc/rfc3629) — biểu diễn byte UTF-8.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id và thông số password KDF.
