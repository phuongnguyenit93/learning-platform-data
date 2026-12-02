# Salt trong bcrypt: sinh, lưu trữ và xác minh đúng cách

**Salt trong bcrypt** là một chuỗi byte ngẫu nhiên được tạo riêng cho mỗi lần băm mật khẩu. bcrypt kết hợp salt với mật khẩu và **cost factor** để tạo ra một giá trị dẫn xuất có chi phí tính toán đáng kể. Thông thường, thư viện bcrypt đã mã hóa cả phiên bản thuật toán, cost, salt và kết quả băm trong **một chuỗi duy nhất**; ứng dụng chỉ cần lưu nguyên vẹn chuỗi đó.

Salt giải quyết một vấn đề rất cụ thể: hai người dùng có cùng mật khẩu **không nên có cùng password hash** và kẻ tấn công không nên tái sử dụng trực tiếp các giá trị đã tính trước cho mọi tài khoản. Salt **không phải bí mật**, không có tác dụng biến mật khẩu yếu thành mạnh, và không thay thế điều chỉnh cost để làm chậm dò đoán ngoại tuyến.

Bài này thuộc chương **bcrypt** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là hiểu cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, đồng thời biết lúc nào nên dùng bcrypt hoặc cân nhắc Argon2id, scrypt, PBKDF2. Trọng tâm là **salt trong bcrypt**, cách thư viện sinh và mã hóa salt, các lỗi cần tránh và hành vi xác minh/nâng cấp trong vòng đời tài khoản.

## 1. Vì sao password hash cần salt?

Giả sử ứng dụng lưu một hàm hash không dùng salt:

~~~text
user_A: password = "MatKhauViDu!"  -> hash_A = H("MatKhauViDu!")
user_B: password = "MatKhauViDu!"  -> hash_B = H("MatKhauViDu!")

hash_A == hash_B
~~~

Khi nhìn thấy hai digest bằng nhau, đối thủ biết các tài khoản có cùng đầu vào theo cách xử lý của hệ thống, hoặc ít nhất cùng giá trị được đưa vào hàm hash. Họ cũng có thể lập một bảng hash cho các mật khẩu phổ biến và thử tra cứu bảng đó trên nhiều tài khoản.

Khi dùng bcrypt với salt ngẫu nhiên riêng:

~~~text
user_A: salt_A = CSPRNG(16 bytes)
        hash_A = bcrypt(password, salt_A, cost)

user_B: salt_B = CSPRNG(16 bytes)
        hash_B = bcrypt(password, salt_B, cost)

salt_A != salt_B   (với xác suất rất cao)
hash_A != hash_B   (thông thường)
~~~

Kết quả khác nhau dù mật khẩu giống nhau, vì phép tính phụ thuộc vào salt. Kẻ tấn công có bản sao database thường phải kiểm tra các ứng viên **cho từng salt**; kết quả tính trước cho một salt không được sử dụng nguyên xi cho salt khác.

**Điểm giới hạn:** Nếu đối thủ có hash và salt, họ vẫn có thể đoán một mật khẩu ứng viên, tính bcrypt với salt tương ứng rồi kiểm tra kết quả. Salt không giữ bí mật đầu vào. Việc bcrypt cố tình tiêu tốn CPU làm từng phép thử đắt hơn; bản thân mật khẩu cần khó đoán và duy nhất.

### Cùng mật khẩu, salt khác: điều gì thực sự được bảo vệ?

| Câu hỏi | Khi không có salt riêng | Khi có salt ngẫu nhiên riêng |
|---|---|---|
| Hai tài khoản dùng cùng mật khẩu có hash giống nhau? | Thường có | Thường không |
| Có thể tra bảng hash phổ biến đã tính sẵn cho mọi tài khoản? | Dễ tái sử dụng | Không thể tái sử dụng trực tiếp nếu salt khác |
| Biết một salt có giúp đoán được tài khoản khác với salt mới? | Không áp dụng | Không có lợi thế tái sử dụng hash tương ứng một cách trực tiếp |
| Mật khẩu ngắn/yếu có trở nên khó đoán? | Không | **Không** |
| Có ngăn được đối thủ đã lấy cả hash và salt thử từng ứng viên? | Không | **Không** |
| Có chống được dò mật khẩu trực tuyến qua API? | Không | Không trực tiếp; cần rate limit và các kiểm soát đăng nhập |

## 2. Salt của bcrypt có kích thước và cách biểu diễn ra sao?

Ở các định dạng bcrypt phổ biến, salt có kích thước **128 bit, tức 16 byte ngẫu nhiên**. Thư viện biểu diễn salt này thành **22 ký tự** bằng bảng mã Base64 riêng của bcrypt. Đây không phải Base64 chuẩn của RFC 4648: bảng chữ cái và chi tiết mã hóa khác, vì thế không nên dùng thư viện Base64 thông thường để tự xây hoặc phân tích chuỗi bcrypt.

Một bcrypt hash hiện đại thường được biểu diễn như sau:

~~~text
$2b$12$<salt_22_ky_tu><hash_31_ky_tu>
│   │  │               │
│   │  │               └─ kết quả bcrypt đã mã hóa
│   │  └─ salt được mã hóa bằng bảng chữ cái riêng của bcrypt
│   └─ cost factor, trong ví dụ là 12
└─ phiên bản/định danh thuật toán, trong ví dụ là 2b
~~~

Đây là **sơ đồ cấu trúc**, không phải một hash có thể dùng để đăng nhập. Với các biến thể định dạng phổ biến như **\`$2b$\`**, chuỗi đầy đủ thường dài **60 ký tự**:

| Thành phần | Số ký tự | Ý nghĩa |
|---|---:|---|
| \`$2b$\` | 4 | Dấu nhận diện phiên bản bcrypt |
| \`12$\` | 3 | Cost viết dưới dạng hai chữ số rồi đến \`$\` |
| Salt | 22 | 16 byte salt được mã hóa kiểu bcrypt |
| Phần kết quả | 31 | Digest bcrypt được mã hóa kiểu bcrypt |
| **Tổng** | **60** | Chuỗi lưu để xác minh về sau |

Các tiền tố \`$2a$\`, \`$2b$\`, \`$2y$\` có thể gặp trong hệ thống hiện hữu; chúng phản ánh lịch sử các triển khai và cách xử lý tương thích. **Không tự đổi tiền tố** bằng cách sửa chuỗi và không giả định mọi thư viện hỗ trợ mọi biến thể. Các phiên bản cũ hoặc có lỗi lịch sử cần được xác minh bằng thư viện tương thích đã được đánh giá, sau đó nâng cấp theo kế hoạch. \`$2x$\` là một biến thể lịch sử liên quan đến lỗi triển khai và phải được xử lý đặc biệt thận trọng, không dùng làm mặc định cho hash mới.

**Không cần cột salt riêng** nếu lưu nguyên chuỗi bcrypt tự mô tả. Ví dụ một trường \`password_hash TEXT NOT NULL\` thường là đủ để giữ toàn bộ phiên bản, cost, salt và digest. Nếu hệ thống cố tình tách các thành phần để phục vụ một cấu trúc khác, phải đảm bảo lưu không mất byte và có cơ chế tái dựng/xác minh tương thích; cách đơn giản và ít lỗi hơn là dùng định dạng do thư viện xuất ra.

### Tại sao có 22 ký tự khi salt chỉ 16 byte?

Salt dài 16 byte tương đương 128 bit. Mỗi ký tự của một bảng mã có 64 lựa chọn biểu diễn 6 bit; cần \(\lceil128/6\rceil=22\) ký tự để thể hiện 128 bit. Việc mã hóa này **không làm tăng entropy của salt** và không biến salt thành bí mật. Phần bit đệm/cuối của biểu diễn cần tuân theo quy tắc thư viện, nên không tự phát sinh một chuỗi 22 ký tự bằng cách chọn ngẫu nhiên 22 ký tự rồi mặc nhiên coi đó là salt chuẩn.

## 3. Sinh salt đúng cách

Nguyên tắc thiết kế là:

1. **Sinh ngẫu nhiên an toàn:** sử dụng CSPRNG do thư viện bcrypt hoặc hệ điều hành cung cấp, không sử dụng \`Math.random()\`, thời gian hiện tại hoặc hàm pseudo-random phục vụ mô phỏng.
2. **Salt riêng cho mỗi lần hash:** đăng ký mới, đổi mật khẩu, đặt lại mật khẩu và rehash đều phải tạo salt mới. Không dùng một salt cố định theo ứng dụng, theo tài khoản hoặc theo môi trường.
3. **Để thư viện quản lý định dạng:** với API chuẩn, gọi \`bcrypt.hash(password, cost)\` hoặc API tương đương để thư viện tự tạo salt. Nếu tự gọi \`genSalt\`, sử dụng salt trả về mà không sửa nó.
4. **Lưu nguyên chuỗi hash:** có thể công khai salt như một phần của hash; điều quan trọng là không làm rò mật khẩu gốc, pepper (nếu dùng) hoặc token đăng nhập.
5. **Không sinh salt mới khi xác minh:** quá trình verify phải lấy lại salt và cost **đã lưu trong hash**, rồi tính với mật khẩu vừa được nhập. Sinh salt mới khi login làm phép so khớp thông thường thất bại.

Không cần kiểm tra từng salt mới có trùng với toàn bộ salt cũ trong database hay không khi thư viện tạo **16 byte ngẫu nhiên đúng chuẩn**. Khả năng hai salt vô tình trùng nhau là cực nhỏ ở quy mô thực tế; điều cần kiểm tra là CSPRNG và thư viện được sử dụng đúng.

Với \(n\) lần sinh độc lập và đều từ không gian salt 128 bit, xác suất có ít nhất một cặp trùng được xấp xỉ khi xác suất còn rất nhỏ:

\[
P(\text{ít nhất một salt trùng})\approx\frac{n(n-1)}{2^{129}}.
\]

Ví dụ \(n=10^9\) (một tỷ lần sinh) cho xác suất cỡ \(1{,}5\times10^{-21}\). Đây là **ước lượng toán học với nguồn ngẫu nhiên đúng**, không phải bảo đảm cho một triển khai sử dụng PRNG yếu, seed lặp lại hoặc salt cố định.

## 4. Salt khác work factor, pepper và mật khẩu mạnh

Bốn yếu tố dễ bị đánh đồng:

| Thành phần | Trả lời câu hỏi nào? | Ranh giới |
|---|---|---|
| **Salt** | Làm sao mỗi bản ghi có phép hash riêng, giảm lợi ích từ bảng tính sẵn? | Thường công khai; **không** làm một lần thử ứng viên tự động chậm hơn nhiều |
| **Cost factor** | Mỗi phép thử bcrypt cần lượng công việc lớn đến đâu? | Tăng thời gian/CPU, không làm mật khẩu yếu có entropy cao hơn |
| **Pepper** (tùy chọn) | Nếu chỉ database lộ, đối thủ có thiếu một bí mật máy chủ cần thiết để thử không? | Phải quản lý riêng; khi pepper lộ cùng database, lớp bảo vệ suy giảm |
| **Độ khó đoán của mật khẩu** | Đối thủ phải thử bao nhiêu ứng viên có xác suất cao? | Phụ thuộc cách người dùng tạo, độ dài, tính duy nhất và việc mật khẩu từng bị lộ |

Một thiết kế đúng có thể là **bcrypt + salt ngẫu nhiên riêng + cost được benchmark + mật khẩu đủ mạnh**, kèm rate limit/MFA cho đăng nhập. Salt có mặt mặc định trong bcrypt chuẩn, nhưng điều đó **không có nghĩa dùng cost tối thiểu cũng đủ an toàn**.

Cost của bcrypt thường ghi là một số nguyên, chẳng hạn 12. Phần công việc cốt lõi tăng gần theo \(2^{cost}\), nên tăng cost từ 12 lên 13 thường làm phép tính tốn công việc xấp xỉ **gấp đôi** trong cùng môi trường. Không có một giá trị mặc định tối ưu cho mọi hạ tầng: cần benchmark độ trễ và khả năng xử lý đồng thời trên production hoặc môi trường tương đương, cân nhắc yêu cầu hiện hành của tổ chức.

bcrypt chủ yếu tăng **chi phí tính toán** với trạng thái bộ nhớ tương đối nhỏ; Argon2id và scrypt cho phép điều chỉnh **chi phí bộ nhớ** đáng kể hơn. Trong một hệ thống mới, Argon2id thường được ưu tiên nếu thư viện/nền tảng đáp ứng. PBKDF2-HMAC có vai trò trong những môi trường tuân thủ hoặc nền tảng cụ thể. Việc lựa chọn thuật toán không thay đổi nguyên tắc: **salt riêng được sinh an toàn cho mỗi hash**.

## 5. Ví dụ sử dụng thư viện bcrypt

Ví dụ JavaScript dưới đây sử dụng API phổ biến của thư viện \`bcrypt\` trong môi trường Node.js. Cách dùng cụ thể phụ thuộc phiên bản đã được kiểm định; đoạn mã tập trung vào sinh salt và verify, không triển khai đầy đủ API đăng ký/đăng nhập.

~~~javascript
import bcrypt from "bcrypt";

// Giá trị minh họa để benchmark, không phải mặc định cho mọi hệ thống.
const BCRYPT_COST = 12;
const MAX_BCRYPT_PASSWORD_BYTES = 72;

function validateBcryptInput(password) {
  if (typeof password !== "string") {
    throw new TypeError("Mật khẩu phải là chuỗi.");
  }

  // Đây là chính sách tương thích với bcrypt truyền thống,
  // tránh việc thư viện âm thầm chỉ xử lý 72 byte đầu.
  if (Buffer.byteLength(password, "utf8") > MAX_BCRYPT_PASSWORD_BYTES) {
    throw new Error("Mật khẩu vượt giới hạn byte được hỗ trợ.");
  }
}

export async function createPasswordHash(password) {
  validateBcryptInput(password);
  // hash(password, cost) để thư viện sinh salt bằng CSPRNG.
  return bcrypt.hash(password, BCRYPT_COST);
}

export async function verifyPassword(password, storedHash) {
  validateBcryptInput(password);
  // compare() đọc salt và cost từ storedHash.
  return bcrypt.compare(password, storedHash);
}

async function example() {
  const password = "ViDuMatKhau@2026";
  const first = await createPasswordHash(password);
  const second = await createPasswordHash(password);

  console.assert(first !== second); // Khác salt, xác suất rất cao.
  console.assert(await verifyPassword(password, first));
  console.assert(await verifyPassword(password, second));
  console.assert(!(await verifyPassword("sai-mat-khau", first)));
}
~~~

Các chuỗi trong ví dụ chỉ dùng cho minh họa/kiểm thử. Không dùng chúng làm mật khẩu thật. Trong ứng dụng:

- Không \`console.log\` mật khẩu, giá trị hash, salt hoặc pepper; ví dụ chỉ kiểm tra kết quả boolean.
- Việc \`first !== second\` có xác suất thành công cực cao, nhưng không là bằng chứng độc lập của một bộ CSPRNG đúng; cần tin dùng thư viện đã được kiểm chứng.
- Hàm kiểm tra 72 byte là **một lựa chọn chính sách có chủ ý khi dùng bcrypt truyền thống**, không phải khuyến cáo giới hạn chung cho mật khẩu của mọi thuật toán. Nếu sản phẩm cần hỗ trợ mật khẩu rất dài, hãy chọn thuật toán phù hợp như Argon2id hoặc thiết kế tiền xử lý được chuyên gia đánh giá, bảo đảm tương thích.
- Khi lỗi nhập liệu, account không tồn tại hoặc hash hỏng, ứng dụng phải xử lý phản hồi thống nhất và an toàn, đồng thời giới hạn số yêu cầu xác minh.

### Nếu cần nhìn rõ bước tạo salt

Nhiều thư viện cung cấp API tương tự:

~~~javascript
const salt = await bcrypt.genSalt(BCRYPT_COST);
const encodedHash = await bcrypt.hash(password, salt);
const matches = await bcrypt.compare(password, encodedHash);
~~~

\`genSalt\` thường tạo chuỗi chứa prefix, cost và 22 ký tự salt, còn \`hash\` trả chuỗi bcrypt đầy đủ. **Không cần gọi \`genSalt\` riêng** nếu API \`hash(password, cost)\` đã tự làm việc này. Không dùng chuỗi salt từng được sinh một lần rồi tái sử dụng cho mọi mật khẩu.

## 6. Verify: tại sao không sinh salt mới hoặc tự so sánh hai hash?

Khi đăng nhập, ứng dụng có mật khẩu ứng viên và chuỗi bcrypt đã lưu. Nó cần để thư viện:

1. Phân tích định dạng hash, lấy phiên bản bcrypt, cost và salt từ chuỗi đã lưu.
2. Tính lại phép dẫn xuất từ **mật khẩu ứng viên với chính salt và cost đó**.
3. So sánh giá trị cần thiết bằng cơ chế phù hợp, rồi trả kết quả đúng/sai.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API đăng nhập
    participant DB as Kho tài khoản
    participant B as Thư viện bcrypt

    U->>API: Gửi định danh và mật khẩu qua TLS
    API->>API: Kiểm tra rate limit và đầu vào
    API->>DB: Lấy chuỗi bcrypt đã lưu
    DB-->>API: Prefix + cost + salt + kết quả
    API->>B: compare(mật khẩu nhập, chuỗi đã lưu)
    B->>B: Đọc salt, cost; tính và so khớp
    B-->>API: true hoặc false
    alt Kết quả sai
        API-->>U: Lỗi xác thực chung
    else Kết quả đúng
        API->>API: Kiểm tra cần rehash, MFA và trạng thái tài khoản
        API-->>U: Cấp phiên sau khi xác thực đầy đủ
    end
~~~

**Sai lầm phổ biến:**

~~~text
# SAI: mỗi lần gọi hash lại tạo salt mới.
storedHash  = bcrypt.hash(password_at_registration, cost)
newHash     = bcrypt.hash(password_at_login, cost)
isValid     = (storedHash == newHash)    # Thường false dù mật khẩu đúng.

# ĐÚNG:
isValid = bcrypt.verify(password_at_login, storedHash)
~~~

Không cần tự cắt 22 ký tự salt từ hash và gọi lại bcrypt nếu thư viện đã có API \`verify\`/\`compare\`. Việc tự phân tích chuỗi bằng chỉ số, tự so sánh digest hoặc sửa prefix có thể gây lỗi phiên bản, xử lý Unicode và rò rỉ thời gian.

Đối với **tài khoản không tồn tại**, có thể dùng một đường xác minh giả có chi phí phù hợp để giảm chênh lệch thời gian so với tài khoản có mật khẩu sai; vẫn cần kiểm tra nguy cơ liệt kê tài khoản qua mã HTTP, nội dung phản hồi và giới hạn truy cập. Không thể đảm bảo tuyệt đối mọi request mất đúng cùng thời gian.

## 7. Vấn đề 72 byte và ảnh hưởng đến ý nghĩa của salt

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte đầu tiên** của mật khẩu, và một số triển khai cũ còn có khác biệt liên quan byte \`NUL\` hoặc encoding. **Giới hạn này tính theo byte, không theo ký tự Unicode.**

Ví dụ:

~~~text
"a"    -> UTF-8 thường 1 byte
"é"    -> UTF-8 thường 2 byte
"🔐"   -> UTF-8 thường 4 byte
~~~

Nếu hai mật khẩu chỉ khác nhau **sau byte thứ 72**, một số thư viện bcrypt có thể xử lý chúng như cùng một mật khẩu do hành vi cắt đầu vào. Salt mới không sửa được lỗi này: hash với cùng salt và phần đầu được xử lý giống nhau có thể cho cùng kết quả.

Hệ thống cần có chính sách rõ:

- Xác định cách chuyển chuỗi Unicode sang byte trước khi hash; thường dùng UTF-8 nhất quán. Không tùy tiện \`trim\`, đổi chữ hoa/chữ thường hoặc chuẩn hóa Unicode ở một luồng nhưng không ở luồng khác.
- Kiểm tra chính xác hành vi của **phiên bản thư viện** về giới hạn 72 byte, NUL và tiền tố bcrypt.
- Không âm thầm cắt mật khẩu thành 72 byte rồi nói với người dùng rằng toàn bộ mật khẩu được bảo vệ.
- Nếu có bước pre-hash để hỗ trợ đầu vào dài, phải dùng **cấu trúc được đánh giá** có chú ý mã hóa đầu ra, domain separation, tương thích và nguy cơ triển khai cũ xử lý byte NUL. Không tự tạo công thức \`bcrypt(SHA256(password))\` như một bản vá tùy tiện.
- Với hệ thống mới có yêu cầu hỗ trợ mật khẩu dài và Unicode phong phú, cân nhắc **Argon2id** hoặc password KDF phù hợp khác.

Ví dụ trong mục 5 chọn **từ chối đầu vào dài hơn 72 byte** để tránh cắt âm thầm. Đây là giới hạn sản phẩm cần công bố và đánh giá trải nghiệm người dùng, không phải lý do để giới hạn độ dài cho mọi ứng dụng một cách máy móc.

## 8. Salt nằm ở đâu trong dữ liệu lưu trữ?

Ví dụ hợp đồng dữ liệu tối thiểu:

~~~sql
CREATE TABLE account_credential (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    password_changed_at TIMESTAMP NOT NULL
);
~~~

Trường \`password_hash\` lưu **toàn bộ chuỗi bcrypt**, không chỉ phần kết quả 31 ký tự. Vì chuỗi bcrypt đã mang sẵn salt và cost, không cần tạo hai cột \`salt\` và \`hash\` nếu không có yêu cầu tương thích đặc biệt.

Tuy chuỗi bcrypt thông thường dài 60 ký tự, **đừng khóa schema vĩnh viễn vào \`VARCHAR(60)\`**: khi chuyển sang Argon2id, scrypt hoặc một định dạng mới, chuỗi lưu có thể dài hơn. \`TEXT\` hoặc cột đủ rộng giúp nâng cấp dễ hơn.

Không lưu plaintext mật khẩu, mật khẩu “được mã hóa để khôi phục”, bản sao mật khẩu trong session/queue, hoặc full hash trong log. **Salt công khai** không đồng nghĩa **mọi dữ liệu credential nên được công khai**: bảng hash vẫn cần phân quyền, bảo vệ backup và giảm bề mặt lộ dữ liệu.

### Salt có thể bị lộ trong một sự cố không?

Có. Trong nhiều sự cố lộ bảng credential, đối thủ lấy cả chuỗi bcrypt, bao gồm salt và cost. Đó là **mô hình đe dọa mà bcrypt được thiết kế để đối phó**: an toàn không dựa vào việc giấu salt hay thuật toán. Đối thủ vẫn có thể dò ngoại tuyến, vì vậy cost và mật khẩu khó đoán rất quan trọng.

Nếu tổ chức dùng **pepper** như lớp bí mật phía ứng dụng, pepper phải được quản lý độc lập trong kho bí mật/KMS/HSM và có kế hoạch xoay khóa, phục hồi. Pepper **khác salt**; dùng pepper không cho phép bỏ salt riêng hoặc dùng cost không phù hợp.

## 9. Salt khi thay đổi mật khẩu, reset và rehash

Salt không phải một “thuộc tính cố định của tài khoản” để sinh lần đầu rồi dùng mãi. Hãy tạo **salt mới cho mỗi lần tạo password hash**, bao gồm:

| Sự kiện | Hành vi với salt | Hành vi với mật khẩu/hash |
|---|---|---|
| Đăng ký | Sinh salt mới | Hash mật khẩu bằng policy hiện hành rồi lưu chuỗi đầy đủ |
| Đổi mật khẩu | Sinh salt mới | Kiểm tra quyền đổi và chính sách mật khẩu mới; ghi hash mới |
| Đặt lại mật khẩu | Sinh salt mới | Xác thực token khôi phục hợp lệ một lần, tạo hash từ mật khẩu mới |
| Rehash sau đăng nhập hợp lệ | Sinh salt mới | Xác minh hash cũ trước, sau đó dùng mật khẩu vừa nhập để tạo hash theo policy mới |
| Đăng nhập bình thường | **Không** sinh salt cho bước verify | Dùng salt/cost đã lưu để xác minh; không thay hash nếu chưa cần |

### Nâng cost cho bcrypt

Giả sử hệ thống từng dùng bcrypt cost 10, nay chính sách đã benchmark yêu cầu cost 12:

~~~text
Bản ghi cũ:  $2b$10$<salt_cu><hash_cu>
Sau nâng cấp: $2b$12$<salt_moi><hash_moi>
~~~

Khi người dùng đăng nhập thành công với mật khẩu đúng, ứng dụng có thể tạo hash mới bằng cost 12 và **salt mới**, rồi cập nhật có điều kiện. Không thể “sửa \`10\` thành \`12\`” trong chuỗi bcrypt cũ: khi cost đổi, toàn bộ kết quả phải được tính lại từ mật khẩu được cung cấp.

Hệ thống nên giữ khả năng đọc hash cũ trong giai đoạn chuyển tiếp, giới hạn các cost được phép xác minh, xử lý cập nhật đồng thời để tránh ghi đè lần đổi mật khẩu vừa xảy ra và có chính sách với tài khoản không đăng nhập trong thời gian dài.

### Chuyển từ bcrypt sang Argon2id

Một hướng chuyển đổi phổ biến:

~~~mermaid
flowchart TD
    A["Đăng nhập với mật khẩu được nhập"] --> B["Đọc chuỗi hash hiện tại"]
    B --> C{"Thuật toán đã lưu?"}
    C -->|bcrypt cũ| D["Xác minh bằng bcrypt với salt/cost cũ"]
    C -->|Argon2id mới| E["Xác minh bằng Argon2id"]
    D --> F{"Mật khẩu đúng?"}
    E --> F
    F -->|Không| G["Từ chối an toàn"]
    F -->|Có| H{"Cần nâng cấp?"}
    H -->|Không| I["Tiếp tục kiểm tra tài khoản và MFA"]
    H -->|Có| J["Hash mới bằng Argon2id + salt mới"]
    J --> K["Cập nhật có điều kiện"]
    K --> I
~~~

Không thể suy ra mật khẩu gốc từ bcrypt hash để chuyển toàn bộ database chỉ bằng cách chạy một script. Rehash an toàn cần **mật khẩu được người dùng nhập đúng**, hoặc đặt lại mật khẩu qua một quy trình khôi phục an toàn. Không hash lại bản thân chuỗi bcrypt cũ rồi gọi đó là hash Argon2id của mật khẩu gốc.

## 10. Bảo vệ luồng đăng nhập và ngân sách bcrypt

bcrypt không cần vùng RAM lớn như nhiều cấu hình Argon2id/scrypt, nhưng nó vẫn cố ý tốn CPU. Một endpoint đăng nhập hoặc đăng ký bị gửi quá nhiều request có thể cạn CPU/worker.

Các kiểm soát nên có:

- **Giới hạn tần suất và chống lạm dụng** theo tài khoản, nguồn và dấu hiệu rủi ro. Tránh cơ chế khóa tài khoản dễ bị kẻ tấn công lợi dụng để gây từ chối dịch vụ.
- **Giới hạn đồng thời:** bảo đảm không có số phép bcrypt chạy không giới hạn theo request chưa xác thực. Cân nhắc cả đường đăng ký, login và đặt lại mật khẩu.
- **Benchmark:** đo thời gian hash/verify p50, p95, p99 và thông lượng dưới tải thực. Tăng cost một mức có thể tăng công việc gần gấp đôi; không đưa ra con số ms chắc chắn cho mọi CPU.
- **Chặn định dạng hash hỏng hoặc cost bất thường:** nếu dữ liệu lưu bị sửa, tránh để cost cực cao gây nghẽn tài nguyên; xác minh bằng thư viện và allowlist phiên bản/cost phù hợp.
- **Giảm lộ thông tin tài khoản:** dùng phản hồi lỗi chung và đo sự khác biệt thời gian của đường “không tồn tại tài khoản”; việc dùng hash giả cũng cần tính ngân sách CPU.
- **Chỉ cấp phiên sau xác thực hoàn chỉnh:** hash đúng mới hoàn thành bước mật khẩu; MFA, trạng thái tài khoản và các kiểm tra bổ sung vẫn phải thực thi.
- **Không ghi bí mật vào log:** không log mật khẩu gốc, token đăng nhập hoặc pepper; hạn chế lộ toàn bộ chuỗi bcrypt trong telemetry.

Rate limit và MFA chủ yếu giảm nguy cơ thử đoán **trực tuyến**, còn salt và cost của bcrypt giảm hiệu quả khi đối thủ đã có hash và kiểm tra **ngoại tuyến**. Đây là hai lớp bổ sung cho nhau.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một salt cố định cho toàn ứng dụng | Hash của cùng mật khẩu/cost có thể giống nhau, phép tính dễ dùng lại giữa tài khoản | Sinh salt mới bằng CSPRNG cho từng hash |
| Dùng email/username làm salt | Salt có thể trùng/lặp và khó thay đổi; không đáp ứng thiết kế salt ngẫu nhiên riêng | Để thư viện tạo salt ngẫu nhiên, không phụ thuộc định danh |
| Ghi salt vào log vì cho rằng “không bí mật” | Tăng lộ dữ liệu credential không cần thiết | Chỉ log metric và metadata không nhạy cảm |
| Tự ghép salt vào plaintext rồi băm SHA-256 | Hash vẫn quá nhanh, không phải bcrypt password KDF chuẩn | Dùng API bcrypt hash/verify hoặc thuật toán chuyên dụng khác |
| Gọi hash với salt mới rồi so chuỗi khi login | Mật khẩu đúng thường bị từ chối vì salt mới | Dùng \`bcrypt.compare\` với toàn bộ hash đã lưu |
| Chỉ lưu 31 ký tự kết quả, bỏ prefix/salt/cost | Không đủ thông tin để verify hoặc chuyển đổi | Lưu nguyên chuỗi bcrypt |
| Sinh salt bằng \`Math.random()\` hoặc timestamp | Salt có thể thiếu tính ngẫu nhiên hoặc lặp | CSPRNG của thư viện mật mã |
| Nhầm 22 ký tự bcrypt Base64 với Base64 chuẩn | Sai encoding, không tương thích hash/verify | Không tự encode/decode nếu không cần; dùng thư viện |
| Mặc định bcrypt xử lý mọi mật khẩu Unicode tùy độ dài | Có thể cắt ngầm sau 72 byte hoặc khác biệt giữa thư viện | Định nghĩa chính sách byte/Unicode và kiểm thử |
| Tăng cost bằng cách sửa ký tự trong chuỗi hash | Chuỗi không còn tương ứng phép tính thực tế | Rehash từ mật khẩu đúng và sinh salt mới |
| Nghĩ salt bảo vệ nếu hash bị lộ | Đối thủ có thể thử ứng viên với salt công khai | Dùng cost phù hợp, mật khẩu mạnh và chính sách ứng phó |

## 12. Kiểm thử hành vi salt trong bcrypt

Một bộ kiểm thử có ý nghĩa cần xác minh hành vi thực tế trên đúng **phiên bản thư viện được triển khai**:

| Phép thử | Kết quả mong đợi |
|---|---|
| Gọi hash hai lần với cùng mật khẩu và cost | Thường tạo hai chuỗi khác nhau vì salt khác; cả hai \`compare\` đúng |
| Hai tài khoản đăng ký cùng mật khẩu | Salt khác và hash thường khác; không làm lộ việc dùng cùng mật khẩu qua chuỗi lưu |
| Verify đúng mật khẩu với hash đã lưu | Thành công mà không cần sinh salt mới |
| Verify mật khẩu sai | Thất bại; không cấp phiên hợp lệ |
| Dùng salt mới rồi tự so chuỗi hash | Thể hiện đây là cách làm sai, không dùng trong sản phẩm |
| Trích kiểm tra trường prefix, cost, salt của bản ghi thử nghiệm | Phù hợp định dạng bcrypt được thư viện hỗ trợ; không sửa thủ công trước verify |
| Hash và verify với Unicode, ký tự nhiều byte | Nhất quán theo quy tắc mã hóa đã định và giới hạn byte |
| Hai đầu vào chỉ khác nhau sau byte 72 | Không được âm thầm chấp nhận hai mật khẩu khác nhau như một nếu chính sách cấm truncation |
| Bản ghi bcrypt bị cắt ngắn hoặc có cost/phiên bản không hợp lệ | Xử lý thất bại an toàn, tránh crash hoặc chạy KDF quá ngân sách |
| Tăng cost hoặc chuyển thuật toán sau xác minh đúng | Hash mới dùng salt mới; bản ghi cũ vẫn được xử lý theo chính sách tương thích |
| Rehash cạnh tranh với đổi mật khẩu | Không ghi đè thông tin xác thực mới hơn |
| Tải đồng thời cao ở đăng ký và login | CPU, độ trễ và hàng đợi nằm trong ngưỡng; không hạ cost âm thầm |
| Kiểm tra log, backup, metrics | Không có plaintext mật khẩu/pepper; dữ liệu credential được bảo vệ bằng phân quyền |

### Bài tập nhỏ: phân tích ba phát biểu

**Phát biểu A: “Salt là bí mật nên phải lưu ở KMS.”** Sai. Salt trong bcrypt thường nằm công khai trong chuỗi hash và cần được lưu lại để xác minh. KMS có thể hữu ích cho **pepper**, một bí mật khác.

**Phát biểu B: “Hai tài khoản có cùng mật khẩu thì phải có bcrypt hash giống nhau để so sánh nhanh.”** Sai. Salt ngẫu nhiên riêng làm hash thường khác nhau, đó là một lợi ích bảo mật. Xác minh từng tài khoản bằng \`compare\` với hash của chính họ.

**Phát biểu C: “Tăng cost từ 10 lên 12 chỉ cần sửa ba ký tự trong database.”** Sai. Cost là một tham số đầu vào của phép tính; muốn nâng cost cần tạo **hash mới từ mật khẩu được biết tại thời điểm xác minh hợp lệ**, với salt mới.

## 13. Checklist trước khi đưa bcrypt vào production

- [ ] Salt 16 byte được sinh từ CSPRNG bởi thư viện bcrypt được kiểm chứng, riêng cho **mỗi lần hash**.
- [ ] Lưu nguyên chuỗi bcrypt chứa phiên bản, cost, 22 ký tự salt và phần digest; schema đủ rộng cho nâng cấp sau này.
- [ ] Không cố giữ bí mật salt, cũng không ghi lộ cả chuỗi credential không cần thiết vào log và telemetry.
- [ ] Xác minh bằng API \`verify\`/\`compare\` với hash đã lưu, không tự tạo salt mới khi login hoặc so sánh hai chuỗi hash mới.
- [ ] Cost được benchmark và điều chỉnh dựa vào phần cứng, tải, ngân sách latency và mô hình dò đoán ngoại tuyến.
- [ ] Đã xử lý chính sách 72 byte, UTF-8/Unicode và tương thích phiên bản bcrypt, không cắt mật khẩu âm thầm.
- [ ] Có rate limit, giới hạn CPU/đồng thời và kiểm soát MFA/trạng thái tài khoản cho luồng đăng nhập.
- [ ] Đã thử bản ghi hỏng, cost bất thường, tài khoản không tồn tại và rò rỉ thông tin qua thông báo/timing.
- [ ] Đổi mật khẩu, đặt lại mật khẩu và rehash luôn sinh salt mới; có cơ chế cập nhật có điều kiện tránh ghi đè đồng thời.
- [ ] Có chiến lược nâng cost hoặc chuyển sang Argon2id mà vẫn xác minh an toàn các hash cũ.

**Kết luận:** Salt trong bcrypt là **128 bit ngẫu nhiên được dùng riêng cho mỗi lần tạo hash**, thường được mã hóa thành 22 ký tự trong chuỗi bcrypt hoàn chỉnh. Salt có thể lưu cùng hash và không cần bí mật; nó giúp cô lập các bản ghi, giảm khả năng dùng lại phép tính giữa tài khoản. Để bảo vệ mật khẩu trước dò đoán ngoại tuyến, vẫn phải dùng **cost factor phù hợp**, mật khẩu khó đoán và quy trình nâng cấp hash. Trong luồng xác minh, thư viện cần đọc lại **salt và cost đã lưu**, không tạo salt mới hay giải mã mật khẩu gốc.
