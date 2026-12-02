# PRF trong PBKDF2: vì sao HMAC là lõi của phép dẫn xuất mật khẩu?

**PBKDF2** (*Password-Based Key Derivation Function 2*) biến một mật khẩu và một **salt** thành chuỗi byte dẫn xuất theo số vòng lặp được cấu hình. Thành phần cốt lõi của PBKDF2 là **PRF** (*pseudorandom function*, hàm giả ngẫu nhiên có khóa). Trong triển khai phổ biến, PRF là **HMAC-SHA-256** hoặc một biến thể HMAC khác. PRF liên tục xử lý các kết quả trung gian để làm cho việc kiểm tra từng mật khẩu ứng viên tốn nhiều công việc hơn so với băm SHA-256 trực tiếp.

Trong chương **PBKDF2** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, cần hiểu PRF để có thể chọn cấu hình lưu và xác minh mật khẩu đúng: mật khẩu phải được bảo vệ trước **dò đoán ngoại tuyến**, hash không phải bản mã có thể giải mã, salt riêng tránh tái sử dụng phép tính, số vòng lặp phải được đo và nâng cấp theo thời gian. Bài cũng đặt PBKDF2 trong mối tương quan với Argon2id, bcrypt và scrypt, đặc biệt về chi phí CPU và bộ nhớ.

**Ý chính:** PBKDF2 không “mã hóa” mật khẩu và cũng không chỉ là SHA-256 chạy nhiều lần theo một vòng lặp tùy ý. Nó là một cấu trúc đã được chuẩn hóa, dùng PRF có khóa để tạo và kết hợp các khối kết quả theo thứ tự xác định.

## 1. PRF là gì?

Một **PRF có khóa** nhận khóa bí mật `K` và thông điệp `M`, rồi trả chuỗi byte:

\[
\operatorname{PRF}(K,M)\longrightarrow Y.
\]

Với một khóa cố định, đầu vào giống nhau tạo đầu ra giống nhau: PRF có tính **xác định** (*deterministic*). Trong mô hình mật mã thích hợp, nếu đối thủ không biết khóa ngẫu nhiên đủ mạnh, đầu ra của PRF được kỳ vọng khó phân biệt với đầu ra của một hàm ngẫu nhiên cùng kích thước qua các phép truy vấn được cho phép. Đây là ý nghĩa của từ **giả ngẫu nhiên**: PRF **không phải** bộ sinh số ngẫu nhiên để tự tạo salt.

Hai đặc điểm cần phân biệt:

- **Khóa PRF** tác động trực tiếp tới kết quả; đổi khóa sẽ làm thay đổi đầu ra ngay cả khi thông điệp giống nhau.
- **Thông điệp PRF** có thể công khai; kết quả vẫn phụ thuộc vào khóa.

PRF phổ biến nhất trong PBKDF2 là **HMAC** (*Hash-based Message Authentication Code*). HMAC xây dựng một hàm có khóa trên nền hàm hash như SHA-256 hoặc SHA-512, với cấu trúc xử lý khóa và các giá trị đệm đã được xác định. Không được thay HMAC bằng phép nối chuỗi tùy ý như `SHA256(key || message)` rồi coi chúng tương đương về bảo mật.

| Thành phần | Vai trò trong HMAC/PBKDF2 | Lưu ý |
|---|---|---|
| Mật khẩu `P` | Là khóa đưa vào PRF của PBKDF2 | Thường do con người chọn, có thể có entropy thấp |
| Salt `S` | Thông điệp đầu vào ở lượt PRF đầu của mỗi khối | Ngẫu nhiên, riêng cho mỗi hash, **không cần bí mật** |
| Số vòng lặp `c` | Số lần gọi PRF để tính mỗi khối kết quả | Tăng `c` làm tăng công việc của cả máy chủ lẫn đối thủ |
| PRF/HMAC được chọn | Quy định kiểu hàm có khóa và kích thước đầu ra `hLen` | Phải được nhận diện rõ khi lưu và xác minh |
| Độ dài khóa dẫn xuất `dkLen` | Số byte kết quả PBKDF2 cần xuất | Không đồng nghĩa entropy mật khẩu hoặc mức chống đoán |

Điểm tinh tế: các kết quả bảo mật lý thuyết của PRF thường giả định **khóa đủ mạnh và được chọn đúng mô hình**. Trong PBKDF2, khóa HMAC lại là **mật khẩu do người dùng chọn**, có thể đoán được. Vì vậy, không thể viện dẫn tính “giả ngẫu nhiên” của HMAC để khẳng định một mật khẩu yếu trở nên không thể bị đoán. PBKDF2 cố tình **làm mỗi phép đoán tốn chi phí**, chứ không tạo entropy mới cho mật khẩu.

## 2. PBKDF2 dùng PRF theo công thức nào?

Các tham số cơ bản:

| Ký hiệu | Ý nghĩa |
|---|---|
| `P` | Mật khẩu đã được chuyển thành chuỗi byte theo chính sách encoding nhất quán |
| `S` | Salt dạng byte |
| `c` | Số vòng lặp, số nguyên dương |
| `dkLen` | Số byte dẫn xuất cần lấy |
| `hLen` | Số byte đầu ra của PRF được chọn |
| `i` | Chỉ số khối dẫn xuất, bắt đầu từ 1 |

PBKDF2 tính các khối `T_1`, `T_2`, ... bằng hàm `F(P,S,c,i)`, rồi nối lại và cắt tới đúng `dkLen` byte:

\[
\operatorname{DK}
= \operatorname{T}_1\parallel\operatorname{T}_2\parallel\cdots\parallel\operatorname{T}_l
\quad\text{(lấy đúng }dkLen\text{ byte)},
\]

với \(l=\lceil dkLen/hLen\rceil\). Đối với khối thứ `i`:

\[
U_1=\operatorname{PRF}(P,\;S\parallel\operatorname{INT}_{32,\mathrm{BE}}(i)),
\]

\[
U_j=\operatorname{PRF}(P,\;U_{j-1})\qquad(2\le j\le c),
\]

\[
T_i=U_1\oplus U_2\oplus\cdots\oplus U_c.
\]

Ở đây:

- Ký hiệu \(\parallel\) là **nối byte**, không phải cộng số hoặc ghép văn bản theo encoding tùy ý.
- \(\operatorname{INT}_{32,\mathrm{BE}}(i)\) mã hóa số khối `i` thành **4 byte không dấu theo thứ tự big-endian**. Ví dụ khối đầu tiên có hậu tố byte `00 00 00 01`.
- \(\oplus\) là phép **XOR theo từng byte** giữa các đầu ra PRF cùng độ dài.
- `U_j` của vòng sau phụ thuộc `U_{j-1}`, tạo chuỗi phụ thuộc nối tiếp trong **mỗi khối**.

Không thể bỏ phép XOR hoặc thay nó bằng phép nối các `U_j` mà vẫn gọi kết quả là PBKDF2. Cũng không thể chỉ lặp `SHA256(password)` `c` lần rồi tuyên bố tương thích PBKDF2-HMAC-SHA-256.

### Sơ đồ xử lý một khối

~~~mermaid
flowchart TD
    A["P: mật khẩu dạng byte"] --> H1["PRF khóa P"]
    B["S || INT32_BE(i)"] --> H1
    H1 --> U1["U1"]
    U1 --> H2["PRF khóa P"]
    A --> H2
    H2 --> U2["U2"]
    U2 --> H3["Tiếp tục PRF đến Uc"]
    A --> H3
    H3 --> UN["Uc"]
    U1 --> X["XOR tất cả U1...Uc"]
    U2 --> X
    UN --> X
    X --> T["Ti = F(P,S,c,i)"]
~~~

Sơ đồ minh họa `c` vòng trên **một khối**. Nếu `dkLen > hLen`, PBKDF2 tính thêm các khối với chỉ số `i = 2, 3, ...`. Giới hạn độ dài đầu ra theo cấu trúc chỉ số 32-bit là `dkLen <= (2^32 - 1) * hLen`; thư viện chuẩn nên kiểm tra giới hạn này.

## 3. Ví dụ tính từng vòng để hiểu HMAC

Giả sử dùng PBKDF2-HMAC-SHA-256 với:

~~~text
P      = bytes("example-password", UTF-8)
S      = bytes("example-salt", UTF-8)    # Chỉ để minh họa, không phải salt production
c      = 3                              # Chỉ để nhìn rõ công thức, KHÔNG an toàn cho production
dkLen  = 32 bytes
hLen   = 32 bytes                       # HMAC-SHA-256 trả 32 byte
~~~

Vì `dkLen = hLen`, chỉ cần tính khối `T_1`:

~~~text
U1 = HMAC_SHA256(P, S || 00 00 00 01)
U2 = HMAC_SHA256(P, U1)
U3 = HMAC_SHA256(P, U2)

T1 = U1 XOR U2 XOR U3
DK = T1
~~~

Một số nhận xét:

1. Trong cả ba lần HMAC, **khóa vẫn là P**. Đầu ra của vòng trước là **thông điệp** của vòng sau, không phải khóa mới.
2. Salt chỉ được nối với chỉ số khối ở vòng **đầu** `U_1`; các vòng tiếp theo nhận `U` của vòng trước.
3. Không có thao tác giải mã hay hàm đảo `DK` để lấy lại `P`.
4. `c=3` ở đây chỉ nhằm dạy cấu trúc. Số vòng lặp thực tế cần **cao hơn nhiều**, theo chính sách bảo mật và benchmark hiện hành.

Nếu cần `dkLen = 64` byte với HMAC-SHA-256, PBKDF2 tính **hai khối** `T_1` và `T_2` rồi nối chúng. Với `c` vòng, số lần gọi PRF của phần lõi là:

\[
N_{\mathrm{PRF}}=c\cdot\lceil dkLen/hLen\rceil.
\]

Ví dụ `dkLen=32`, `c=600000`, HMAC-SHA-256 có **600.000 lần gọi HMAC** cho một lần dẫn xuất; nếu `dkLen=64` thì phần lõi cần **1.200.000 lần gọi**. Đây là số phép gọi theo cấu trúc, **không phải** số millisecond được bảo đảm trên mọi phần cứng. Tăng độ dài `DK` không làm mật khẩu có thêm entropy: đầu ra dài hơn vẫn phụ thuộc vào cùng mật khẩu và salt.

## 4. Lựa chọn PRF: HMAC-SHA-256, SHA-512 và các biến thể

PBKDF2 không cố định duy nhất một thuật toán HMAC. Tổ chức cần chỉ rõ PRF đã chọn và sử dụng **đúng cùng PRF** khi xác minh các bản ghi cũ:

| PRF | `hLen` | Nhận xét triển khai |
|---|---:|---|
| **HMAC-SHA-256** | 32 byte | Lựa chọn phổ biến trong ứng dụng hiện đại; cần cấu hình số vòng lặp phù hợp |
| **HMAC-SHA-512** | 64 byte | Hỗ trợ đầu ra mỗi khối dài hơn, hiệu năng khác nhau theo CPU/triển khai |
| **HMAC-SHA-1** | 20 byte | Có thể gặp trong dữ liệu và tài liệu tương thích cũ; không ưu tiên cho hệ thống mới |
| **HMAC khác được chuẩn/nền tảng cho phép** | Phụ thuộc hàm hash | Phải có hỗ trợ thư viện, cách ghi metadata và đánh giá an toàn tương ứng |

SHA-1 có vấn đề nghiêm trọng về **chống va chạm** đối với hash thông thường. Điều đó không đồng nghĩa tồn tại tấn công thực tế phá vỡ HMAC-SHA-1 ở mọi ngữ cảnh chỉ bằng cùng kỹ thuật va chạm. Tuy nhiên, với thiết kế mới, ưu tiên HMAC-SHA-256 hoặc HMAC được chính sách hiện hành chấp nhận; giữ HMAC-SHA-1 chủ yếu trong trường hợp cần tương thích có kiểm soát và có kế hoạch chuyển đổi.

**Không thể chuyển bản ghi** từ PBKDF2-HMAC-SHA-1 sang HMAC-SHA-256 bằng cách chỉ sửa tên PRF trong database. Các kết quả dẫn xuất khác nhau; cần mật khẩu được nhập đúng để tạo lại hash, hoặc quy trình đặt lại mật khẩu.

### PRF khác một hash nhanh trực tiếp thế nào?

HMAC-SHA-256 vẫn có thể được tính nhanh khi gọi đơn lẻ. PBKDF2 tăng chi phí bằng cách gọi PRF **rất nhiều lần**. Đối với một giá trị mật khẩu thử đoán, bên tấn công phải thực hiện các vòng cần thiết để tính ra kết quả tương ứng.

Nhưng PBKDF2 chủ yếu tốn **CPU/chu kỳ tính toán**, với bộ nhớ làm việc tương đối nhỏ. Nó không có đặc tính **memory-hard có thể điều chỉnh mạnh** như Argon2id hoặc scrypt. Do đó không nên coi cùng độ trễ đo trên CPU máy chủ là bằng chứng cho chi phí chống đoán **tương đương** trên GPU hoặc phần cứng tăng tốc.

## 5. PRF, salt và số vòng lặp giải quyết ba vấn đề khác nhau

| Yếu tố | Vai trò | Không làm được điều gì? |
|---|---|---|
| PRF (thường HMAC) | Hàm có khóa dùng bên trong chuỗi tính PBKDF2 | Không tự làm mật khẩu yếu trở thành khó đoán |
| Salt | Dữ liệu ngẫu nhiên riêng cho từng lần tạo hash, đưa vào `U_1` | Không cần bí mật; không ngăn việc thử một hash cụ thể |
| Số vòng lặp `c` | Tăng công việc cho mỗi lần dẫn xuất | Không tăng entropy mật khẩu; không tạo memory hardness lớn |
| `dkLen` | Quy định số byte dẫn xuất | Không phải thước đo số bit “độ mạnh mật khẩu” |
| Pepper, nếu sử dụng | Bí mật riêng phía máy chủ có thể thêm một lớp bảo vệ khi chỉ database bị lộ | Không thay thế salt, PRF/KDF hoặc kế hoạch xoay khóa |

Đối với lưu mật khẩu, tạo **salt mới bằng CSPRNG** cho mỗi hash, thông thường ít nhất **16 byte** trong chính sách hiện đại nếu thư viện/tiêu chuẩn áp dụng cho phép. Salt lưu kèm bản ghi; không cần giấu. Số vòng lặp được giữ **ổn định theo chính sách tại thời điểm tạo hash**, và phải lưu trong bản ghi để về sau xác minh đúng.

Nếu hai tài khoản dùng cùng mật khẩu và cùng số vòng lặp nhưng có salt khác nhau, kết quả PBKDF2 thường sẽ khác nhau. Nếu salt cố định cho mọi tài khoản, kẻ tấn công có thể tận dụng lại nhiều kết quả đoán trên các bản ghi cùng tham số. **Không dùng username, email hoặc timestamp làm nguồn salt thay cho CSPRNG.**

### Vì sao không lưu trực tiếp HMAC(password, salt)?

Chỉ một HMAC có khóa bằng mật khẩu vẫn có thể nhanh khi đối thủ biết salt, vì đối thủ tự đoán khóa mật khẩu rồi tính HMAC. Cấu trúc PBKDF2 lặp PRF nhiều lần giúp tăng chi phí. Nếu tự ghép `HMAC(password, salt)` vào một database và gọi đó là PBKDF2, hệ thống vừa mất tương thích chuẩn vừa bỏ công việc tính cần có.

## 6. Ví dụ dữ liệu lưu và mã giả verify

Một bản ghi password hash PBKDF2 cần đủ metadata để tái tạo phép tính:

~~~text
account_credential
  account_id        = UUID
  password_scheme   = "pbkdf2"
  prf               = "hmac-sha256"
  iterations        = 600000
  salt              = "<16-byte random salt, base64 encoded>"
  derived_key       = "<32-byte result, base64 encoded>"
  key_length        = 32
  schema_version    = 1
~~~

**600.000 vòng lặp là giá trị minh họa**, không phải mặc định bắt buộc hoặc khẳng định đáp ứng mọi chuẩn mới nhất. Khi triển khai thực tế phải cập nhật theo hướng dẫn bảo mật đang áp dụng và đo trên phần cứng, tải, độ trễ, nguy cơ dò đoán ngoại tuyến. Bản ghi không chứa mật khẩu gốc và không có khả năng giải mã kết quả PBKDF2.

Mã giả:

~~~text
function createPasswordHash(rawPassword):
    checkPasswordPolicy(rawPassword)
    bytes = encodeWithDocumentedPasswordPolicy(rawPassword)
    salt = secureRandomBytes(16)
    derived = PBKDF2(
        PRF = HMAC_SHA256,
        password = bytes,
        salt = salt,
        iterations = currentApprovedIterations,
        derivedKeyLength = 32
    )
    return encodeRecord(
        scheme = "pbkdf2",
        prf = "hmac-sha256",
        iterations = currentApprovedIterations,
        salt = salt,
        derivedKey = derived,
        version = 1
    )

function verifyPassword(rawPassword, storedRecord):
    requireAllowedFormatAndBoundedCost(storedRecord)
    bytes = encodeWithDocumentedPasswordPolicy(rawPassword)
    candidate = PBKDF2(
        PRF = storedRecord.prf,
        password = bytes,
        salt = storedRecord.salt,
        iterations = storedRecord.iterations,
        derivedKeyLength = storedRecord.keyLength
    )
    return constantTimeEqual(candidate, storedRecord.derivedKey)
~~~

Khi xác minh, **không sinh salt mới** và cũng không thay số vòng lặp cũ bằng chính sách mới để tính ứng viên rồi so sánh. Phải đọc salt, PRF, `c` và `dkLen` từ bản ghi **đã được kiểm tra tính hợp lệ**. Sau khi xác minh thành công, nếu bản ghi cũ không còn phù hợp, có thể tạo hash mới với salt và chính sách hiện hành rồi cập nhật có điều kiện.

## 7. Ví dụ Node.js với API PBKDF2 chuẩn

Đoạn mã dưới đây minh họa thư viện chuẩn `node:crypto`, không tự hiện thực công thức PBKDF2 bằng vòng lặp JavaScript. API bất đồng bộ `pbkdf2` phù hợp để không chặn event loop, nhưng các tác vụ này vẫn sử dụng worker pool và có thể gây quá tải nếu không giới hạn đồng thời.

~~~javascript
import { pbkdf2, randomBytes, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";

const pbkdf2Async = promisify(pbkdf2);

// Minh họa có benchmark, KHÔNG phải tham số mặc định cho mọi môi trường.
const CURRENT_ITERATIONS = 600_000;
const SALT_BYTES = 16;
const DK_BYTES = 32;
const DIGEST = "sha256";

export async function hashPassword(password) {
  if (typeof password !== "string") throw new TypeError("Invalid password");
  const salt = randomBytes(SALT_BYTES);
  const passwordBytes = Buffer.from(password, "utf8");
  const derived = await pbkdf2Async(
    passwordBytes, salt, CURRENT_ITERATIONS, DK_BYTES, DIGEST
  );

  return {
    scheme: "pbkdf2",
    version: 1,
    prf: "hmac-sha256",
    iterations: CURRENT_ITERATIONS,
    dkLength: DK_BYTES,
    saltBase64: salt.toString("base64"),
    hashBase64: derived.toString("base64")
  };
}

export async function verifyPassword(password, record) {
  if (typeof password !== "string") return false;

  // Ví dụ chỉ chấp nhận một định dạng PBKDF2-HMAC-SHA-256 đã định.
  // Hệ thống nhiều phiên bản cần allowlist và giới hạn chi phí cho từng loại.
  if (record?.scheme !== "pbkdf2" || record.version !== 1 ||
      record.prf !== "hmac-sha256" ||
      !Number.isSafeInteger(record.iterations) ||
      record.iterations < 1 || record.iterations > 2_000_000 ||
      record.dkLength !== DK_BYTES ||
      typeof record.saltBase64 !== "string" ||
      typeof record.hashBase64 !== "string") return false;

  const salt = Buffer.from(record.saltBase64, "base64");
  const expected = Buffer.from(record.hashBase64, "base64");
  if (salt.length !== SALT_BYTES || expected.length !== DK_BYTES) return false;

  const actual = await pbkdf2Async(
    Buffer.from(password, "utf8"),
    salt,
    record.iterations,
    DK_BYTES,
    DIGEST
  );
  return timingSafeEqual(actual, expected); // Hai buffer đã có cùng độ dài.
}
~~~

Ví dụ trên minh họa đường chính của API. Trong sản phẩm thật cần bổ sung:

- Xác thực chặt **dạng Base64 chuẩn**, độ dài byte, giá trị bản ghi và allowlist thuật toán trước khi decode và tiêu tốn CPU; `Buffer.from(..., "base64")` có thể chấp nhận một số biểu diễn không chuẩn, nên không đủ để xác thực định dạng.
- Giới hạn kích thước mật khẩu và request, thống nhất quy tắc Unicode giữa đăng ký, đăng nhập và đặt lại mật khẩu; không âm thầm trim hay chuẩn hóa khác nhau theo luồng.
- Rate limiting, giới hạn tác vụ PBKDF2 đồng thời, hàng đợi hữu hạn và bảo vệ máy chủ trước lạm dụng đăng ký/đăng nhập.
- Xử lý tài khoản không tồn tại với phản hồi chung, giảm chênh lệch thời gian khi phù hợp; không để bản ghi do client điều khiển thay đổi `iterations` hoặc PRF.
- Không log mật khẩu, salt+hash đầy đủ vào telemetry, pepper hay các giá trị byte trung gian. Bản ghi credential phải có phân quyền và bảo vệ backup.
- Khi nâng cấp policy, dùng cập nhật có điều kiện để tránh ghi đè việc đổi mật khẩu xảy ra đồng thời.

Thư viện chuẩn thường cung cấp các bộ test tương thích; mã ví dụ không thay thế kiểm thử tích hợp, kiểm thử tải hoặc đánh giá bảo mật chuyên môn.

## 8. Kiểm tra khả năng tương thích bằng test vector

Test vector có ích để phát hiện lỗi ghép byte, chỉ số block, XOR và encoding. Một bộ test kinh điển dùng PBKDF2-HMAC-SHA-1 với mật khẩu ASCII `password`, salt ASCII `salt`, `dkLen=20`:

~~~text
P          = "password"
S          = "salt"
PRF        = HMAC-SHA-1
dkLen      = 20 bytes

c = 1:
  DK(hex) = 0c60c80f961f0e71f3a9b524af6012062fe037a6

c = 2:
  DK(hex) = ea6c014dc72d6f8ccd1ed92ace1d41f0d8de8957
~~~

Các giá trị trên là vector tương thích từ **RFC 6070**, dùng vòng lặp rất nhỏ và SHA-1 để tiện kiểm thử công thức, **không phải cấu hình bảo mật để lưu mật khẩu trong production**. Khi viết test, dùng thư viện đã được kiểm chứng làm nguồn kết quả và bổ sung vector HMAC-SHA-256 từ nguồn tin cậy hoặc tính đối chiếu độc lập. Không lấy hai vector này làm lý do triển khai PBKDF2-HMAC-SHA-1 với `c=1` hay `c=2`.

### Vì sao kiểm thử từng byte quan trọng?

Nếu nhầm hậu tố chỉ số `i=1` thành chuỗi ký tự UTF-8 `"1"`, ta ghép thêm byte `31` thay vì `00 00 00 01`, kết quả sẽ khác chuẩn. Tương tự, nếu dùng mã hóa mật khẩu khác giữa hai thư viện, hoặc coi salt Base64 là chuỗi văn bản thay vì decode ra byte, hash sẽ không tương thích.

Khi thiết kế hệ thống lưu password hash, nên **tránh tự triển khai PBKDF2 từ công thức**. Công thức hữu ích để kiểm chứng hiểu biết, debug tương thích và đánh giá mô hình chi phí; code production nên dùng API của thư viện được kiểm chứng.

## 9. Chọn vòng lặp và đánh giá chi phí tấn công

Tăng `c` thường làm lượng công việc PRF tăng gần tuyến tính. Nếu mọi điều kiện khác không đổi:

~~~text
c = 300000  -> khoảng 300000 lượt HMAC cho một khối
c = 600000  -> khoảng 600000 lượt HMAC cho một khối
c = 900000  -> khoảng 900000 lượt HMAC cho một khối
~~~

Đây là **số lượt tính lõi**, không phải tốc độ phần cứng hoặc tỷ lệ chính xác của toàn bộ latency API. Độ trễ còn gồm cấu hình runtime, scheduling, I/O, quản lý bộ nhớ và các bước nghiệp vụ.

### Mục tiêu benchmark

1. **Đo trên môi trường tương đương production:** CPU quota, worker pool, số instance và trạng thái tải nền.
2. **Đo hash và verify:** cùng tham số có thể có chi phí tương tự, nhưng bối cảnh API khác nhau; đo p50/p95/p99 và thông lượng KDF/giây.
3. **Đo đường đăng ký và đăng nhập cùng lúc:** request chưa xác thực không được chiếm hết tài nguyên tính PBKDF2 làm chậm đăng nhập hợp lệ.
4. **Giới hạn tải:** rate limit, admission control và số tác vụ tính đồng thời, tránh queue plaintext password không giới hạn.
5. **Xác định rủi ro offline:** đối thủ có thể dùng phần cứng tối ưu hóa HMAC, chạy nhiều phỏng đoán song song; không suy tốc độ đối thủ từ thời gian một hash trên server.
6. **Định lịch xem xét lại:** thay phần cứng, thư viện, chính sách tuân thủ hoặc mức độ đe dọa cần đánh giá lại iteration count.

**Không giảm `c` tự động vì CPU đang cao.** Nếu kẻ tấn công tạo tải lớn ở endpoint đăng ký, hệ thống có thể vô tình phát hành nhiều hash yếu đúng lúc bị tấn công. Thay vào đó, giới hạn tần suất, số phép PBKDF2 đồng thời và độ dài hàng đợi; chỉ thay đổi chính sách qua quy trình phê duyệt.

### PBKDF2 có chống GPU như Argon2id không?

PBKDF2-HMAC buộc đối thủ thực hiện nhiều phép tính, nhưng mỗi phép dẫn xuất cần ít bộ nhớ làm việc. GPU hoặc phần cứng chuyên dụng có thể tận dụng song song hóa để tăng thông lượng khi thử nhiều mật khẩu. **Argon2id và scrypt** bổ sung memory cost đáng kể, tạo một ràng buộc tài nguyên khác. **bcrypt** chủ yếu dùng cost tính toán, có giới hạn đầu vào theo byte trong nhiều triển khai.

Không có phép chuyển đổi đơn giản “600.000 vòng PBKDF2 = m/t/p Argon2id nào đó”. Một cấu hình phù hợp cần được chọn dựa trên thư viện, mục tiêu bảo vệ, nền tảng hỗ trợ và ràng buộc tiêu chuẩn/tuân thủ. PBKDF2 có thể là lựa chọn phù hợp trong hệ thống phải sử dụng các thành phần mật mã được phê duyệt theo quy định, nhưng **việc chọn PBKDF2 không tự động làm cả ứng dụng đạt chứng nhận tuân thủ**.

## 10. Vòng đời hash khi thay PRF hoặc tăng iteration

Một hệ thống có thể bắt đầu bằng PBKDF2-HMAC-SHA-256 với `c=300000`, rồi sau này phê duyệt `c=600000` hoặc chuyển sang Argon2id. Định dạng lưu phải đủ thông tin để biết bản ghi cũ cần xác minh thế nào.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Dịch vụ đăng nhập
    participant DB as Kho credential
    participant KDF as Thư viện password KDF

    U->>API: Gửi mật khẩu qua TLS
    API->>DB: Lấy bản ghi: PRF, salt, iterations, DK
    DB-->>API: Bản ghi đã lưu
    API->>API: Kiểm tra phiên bản và giới hạn tham số
    API->>KDF: Verify theo PRF/salt/c của bản ghi
    KDF-->>API: Kết quả đúng hoặc sai
    alt Đúng và cần nâng cấp
        API->>KDF: Hash lại mật khẩu vừa nhập với policy mới và salt mới
        KDF-->>API: Bản ghi mới
        API->>DB: Cập nhật có điều kiện nếu credential chưa đổi
        API->>API: Kiểm tra MFA và trạng thái tài khoản
        API-->>U: Đăng nhập sau xác thực đầy đủ
    else Sai hoặc chưa đủ điều kiện
        API-->>U: Phản hồi an toàn theo chính sách
    end
~~~

Nguyên tắc:

- **Không sửa số iteration hoặc tên PRF trong bản ghi cũ mà giữ nguyên DK.** PBKDF2 output phụ thuộc vào cả hai.
- Sau khi verify đúng mật khẩu, tạo hash mới với **salt mới**, PRF/iterations theo policy hiện hành và schema mới nếu cần.
- Chỉ cập nhật nếu hash cũ chưa bị đổi bởi thao tác đổi/đặt lại mật khẩu xảy ra đồng thời.
- Với tài khoản không đăng nhập trong thời gian dài, cần chính sách giữ xác minh legacy có giới hạn hoặc yêu cầu đặt lại mật khẩu.
- **Không thể chuyển hàng loạt hash cũ thành hash mới bằng cách “giải mã” DK.** Password hashing là phép một chiều; phải có mật khẩu đúng tại thời điểm nâng cấp hoặc đặt lại mật khẩu.

Pepper, nếu dùng, là khóa bí mật máy chủ quản lý riêng; **không phải salt**. Nếu kết hợp pepper với PBKDF2, phải chọn cách kết hợp được đánh giá, lưu phiên bản khóa và thiết kế xoay khóa/khôi phục. Không tự thay PRF bằng một pepper hardcode rồi bỏ iteration.

## 11. Những hiểu nhầm thường gặp

| Khẳng định | Vấn đề | Cách hiểu đúng |
|---|---|---|
| “PBKDF2 chỉ là SHA-256 lặp lại c lần” | Bỏ HMAC, chỉ số khối và phép XOR chuẩn | PBKDF2 gọi **PRF** c lần **cho mỗi khối** theo công thức U/T |
| “HMAC tạo đầu ra ngẫu nhiên nên mật khẩu yếu tự mạnh lên” | PRF dùng mật khẩu làm khóa; đối thủ có thể thử khóa ứng viên | Mật khẩu vẫn cần khó đoán; số vòng lặp tăng chi phí thử |
| “Salt là bí mật, cần giấu để HMAC an toàn” | Nhầm salt với pepper | Salt công khai, ngẫu nhiên riêng; pepper mới là bí mật bổ sung |
| “dkLen = 64 byte nên mật khẩu có 512 bit entropy” | Độ dài đầu ra không phải độ khó đoán của đầu vào | Entropy phụ thuộc cách chọn mật khẩu |
| “Bật SHA-512 thì mặc nhiên an toàn hơn với c giữ nguyên” | Hiệu năng/chi phí có thể khác, PRF cũng thay đổi | Chọn PRF và c theo tiêu chuẩn áp dụng và benchmark |
| “Tăng iteration là đủ chống mọi GPU” | PBKDF2 không có memory-hard cost lớn | Tính mô hình tấn công ngoại tuyến và cân nhắc Argon2id/scrypt |
| “Đổi PRF bằng cách sửa metadata” | DK đã lưu sẽ không tương ứng phép tính mới | Verify theo bản ghi cũ, rehash bằng mật khẩu đúng |
| “Có CAPTCHA nên không cần vòng lặp cao” | CAPTCHA không hạn chế đối thủ đang sở hữu hash | Bảo vệ cả online lẫn offline bằng các cơ chế riêng |
| “Tự viết PBKDF2 dễ hơn dùng thư viện” | Sai endianness, XOR, block, encoding hoặc kiểm tra tham số | Dùng API PBKDF2 được kiểm chứng và test vector |

## 12. Các bài tập tình huống

### Tình huống A — Nhầm vị trí khóa và thông điệp

Một người viết `U1 = HMAC(key=salt, message=password)`, rồi lặp `HMAC(key=U1, message=password)`.

**Phân tích:** Đây **không phải PBKDF2**. Với công thức PBKDF2, mật khẩu là khóa của PRF ở **mọi lượt**, và thông điệp lượt đầu là salt nối **chỉ số khối big-endian**; các lượt sau dùng `U` trước làm thông điệp. Triển khai tùy ý sẽ không tương thích với thư viện hoặc test vector.

### Tình huống B — Tăng độ dài DK để “tăng bảo mật”

Hệ thống đổi `dkLen` từ 32 byte lên 64 byte nhưng giữ mật khẩu, salt, PRF và vòng lặp.

**Phân tích:** Với HMAC-SHA-256, số khối tăng từ một lên hai nên số phép PRF tăng. Tuy nhiên, mật khẩu gốc vẫn có phân bố và entropy như cũ; **độ dài DK tăng không đồng nghĩa khả năng chống đoán tăng 256 bit**. Đối với chức năng verify, 32 byte đầu ra có thể đã đủ nếu chính sách chấp nhận, và thay độ dài phải kèm định dạng/version tương thích.

### Tình huống C — Rehash nhưng dùng salt cũ

Người dùng đăng nhập đúng với hash PBKDF2 cũ. Hệ thống tăng iterations rồi tính lại bằng chính salt trước đó để tiết kiệm một lần sinh CSPRNG.

**Phân tích:** Xác minh lại có thể hoạt động nếu thuật toán/metadata nhất quán, nhưng cách nên làm khi **tạo hash mới** là sinh **salt ngẫu nhiên mới**. Salt mới giúp giữ nguyên quy tắc mỗi lần hash có một phép dẫn xuất riêng và tránh tái dùng giá trị trung gian không cần thiết. Không có lý do hiệu năng đáng kể để tái sử dụng salt trong thao tác rehash.

### Tình huống D — Đăng ký hàng loạt gây quá tải

Một endpoint chưa đăng nhập cho phép chạy PBKDF2 hàng trăm nghìn vòng với mọi request, không giới hạn tần suất hoặc tác vụ đồng thời.

**Phân tích:** Việc KDF làm chậm dò offline cũng khiến máy chủ tốn CPU khi nhận request lạm dụng. Cần kiểm tra đầu vào, rate limit, giới hạn worker/queue và quản lý trạng thái đăng ký. **Không tự giảm iterations dưới tải** vì sẽ sinh ra các hash yếu hơn đúng lúc bị tấn công.

### Tình huống E — Kiểm thử bằng vòng lặp c = 1

Nhóm phát triển thấy test vector RFC 6070 dùng c = 1 và c = 2, rồi giữ c = 2 trong production vì “đã qua test chuẩn”.

**Phân tích:** Test vector kiểm tra **tính đúng của phép tính**, không phải độ khó đoán của mật khẩu. Phải cấu hình PRF và số vòng lặp phù hợp chính sách hiện hành, dùng salt mới và đo trên môi trường triển khai thật.

## 13. Bộ kiểm thử nghiệm thu

| Phép thử | Kết quả mong đợi |
|---|---|
| Test vector HMAC-SHA-1 c=1, c=2 | Kết quả khớp vector tương thích; không dùng cấu hình này cho production |
| Tính lại cùng P, S, PRF, c, dkLen | Cho đúng cùng DK, vì PBKDF2 là hàm xác định |
| Đổi salt, giữ mật khẩu và cấu hình | Thường cho DK khác; mỗi hash mới sinh salt CSPRNG riêng |
| Đổi iterations hoặc PRF | DK khác; metadata phải ghi đúng để verify |
| dkLen lớn hơn hLen | Đúng số khối, nối và cắt byte theo công thức; không lỗi chỉ số endianness |
| Chỉ số khối 1, 2 | Mã hóa `00 00 00 01`, `00 00 00 02` theo big-endian, không phải chuỗi `"1"` |
| Mật khẩu đúng/sai | Xác minh bằng tham số đã lưu; không cấp phiên cho mật khẩu sai |
| Salt/hash hỏng, c quá lớn, PRF lạ | Bị từ chối an toàn trước khi gây tải CPU không kiểm soát |
| Mật khẩu dài, Unicode, byte NUL | Chính sách encoding nhất quán và không cắt ngầm; giới hạn tài nguyên rõ ràng |
| Tải đồng thời cao | Rate limit, worker pool và queue kiểm soát được độ trễ, CPU, tỷ lệ lỗi |
| Nâng iteration/PRF hoặc chuyển Argon2id | Sau verify đúng tạo hash mới với salt mới và cập nhật có điều kiện |
| Kiểm tra log, backup, telemetry | Không có mật khẩu plaintext, pepper hoặc dữ liệu cho phép khôi phục bí mật |

## 14. Checklist khi sử dụng PRF trong PBKDF2

- [ ] Biết PRF là **hàm có khóa**, thường HMAC-SHA-256, không phải phép nối rồi hash tùy ý.
- [ ] Hiểu đúng `U_1 = PRF(P, S || INT32_BE(i))`, `U_j = PRF(P,U_{j-1})` và XOR các `U` thành `T_i`.
- [ ] Phân biệt vai trò của mật khẩu (khóa PRF), salt (đầu vào không bí mật), iterations (chi phí) và dkLen (độ dài đầu ra).
- [ ] Salt được sinh bằng CSPRNG, mới cho mỗi lần tạo hash, lưu đủ metadata để xác minh.
- [ ] PRF và vòng lặp được lựa chọn theo chính sách hiện hành, benchmark theo hạ tầng/tải và chống đoán offline.
- [ ] Không suy rằng HMAC làm mật khẩu yếu có entropy cao hoặc PBKDF2 có memory hardness như Argon2id/scrypt.
- [ ] Dùng thư viện đã được kiểm chứng và test vector; không tự viết vòng lặp PBKDF2 trong mã production.
- [ ] Kiểm tra bản ghi đầu vào, PRF allowlist, iteration và dkLen hợp lệ trước khi tính KDF; so sánh kết quả đúng cách.
- [ ] Có rate limit, giới hạn đồng thời và xử lý lỗi không lộ dữ liệu cho đăng ký/đăng nhập.
- [ ] Lưu phiên bản để xác minh bản ghi cũ và rehash với salt mới sau khi người dùng cung cấp mật khẩu đúng.

**Kết luận:** PRF là **lõi tính toán** của PBKDF2. HMAC với mật khẩu làm khóa, salt và chỉ số khối ở lượt đầu, sau đó lặp HMAC theo chuỗi phụ thuộc và XOR các kết quả để tạo khóa dẫn xuất. Tăng số vòng lặp làm **mỗi phép đoán mật khẩu tốn thêm công việc CPU**, nhưng không làm mật khẩu yếu trở nên ngẫu nhiên và không mang lại chi phí bộ nhớ lớn như Argon2id hoặc scrypt. Một thiết kế lưu mật khẩu đúng cần PRF được cho phép, salt riêng, work factor được benchmark, xác minh bằng tham số đã lưu, nâng cấp hash an toàn và bảo vệ luồng đăng nhập.
