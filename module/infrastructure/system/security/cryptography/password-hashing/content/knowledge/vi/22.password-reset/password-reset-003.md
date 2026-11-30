# Entropy của reset token: tạo bí mật không thể đoán để đặt lại mật khẩu

## 1. Reset token là gì và vì sao entropy quyết định độ an toàn?

Khi người dùng quên mật khẩu, máy chủ **không thể giải mã password hash để lấy lại mật khẩu cũ**. Thay vào đó, dịch vụ cho phép người dùng chứng minh quyền kiểm soát một kênh khôi phục đã đăng ký, chẳng hạn hộp thư điện tử, rồi chọn **mật khẩu mới**. Một cách phổ biến là gửi liên kết chứa **reset token**: một chuỗi bí mật có thời hạn, có thể dùng một lần để mở quy trình đặt lại.

Nếu token quá dễ đoán, kẻ tấn công có thể thử tìm một token hợp lệ và đổi mật khẩu mà không cần biết mật khẩu cũ. Ví dụ, một đường dẫn khôi phục chứa `?token=123456` hoặc `?token=user_1001_2026` không an toàn chỉ vì nó trông giống “mã xác minh”.

**Entropy** mô tả lượng bất định của một giá trị ngẫu nhiên. Với reset token, cần quan tâm đặc biệt đến mức độ **khó dự đoán đối với kẻ tấn công**: token phải được chọn từ không gian đủ lớn bằng nguồn ngẫu nhiên có chất lượng mật mã, không được suy ra từ ID người dùng, thời gian hay quy luật dễ tái hiện.

Bài **“Entropy của reset token”** thuộc chương **Đặt lại mật khẩu** trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Bài liên hệ giữa khôi phục tài khoản và toàn bộ vòng đời lưu/xác minh mật khẩu: Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

Kết thúc bài, người học cần:

1. Phân biệt **độ dài chuỗi**, **entropy tính theo bit** và **tính khó đoán thực tế**.
2. Tạo reset token bằng **CSPRNG** với số byte ngẫu nhiên đủ lớn.
3. Ước lượng xác suất đoán đúng token dưới một số giả định rõ ràng.
4. Lưu **digest của token** phía máy chủ, thay vì lưu token rõ; biết vì sao token ngẫu nhiên khác mật khẩu do con người chọn.
5. Thiết kế token có **mục đích riêng, hạn dùng, dùng một lần, chống lộ qua log/URL** và thu hồi an toàn khi thay mật khẩu.

**Quy tắc khởi đầu:** với reset link dạng *bearer token* do máy chủ sinh, dùng một giá trị ngẫu nhiên mạnh, ví dụ **32 byte từ CSPRNG (256 bit)**; mã hóa URL-safe chỉ để truyền tải. Con số này là một lựa chọn thực hành thận trọng, không phải bằng chứng rằng hệ thống đã an toàn nếu các khâu gửi, lưu và sử dụng token bị lỗi.

## 2. Ba khái niệm không được nhầm lẫn

### 2.1. Độ dài chuỗi không đồng nghĩa entropy

Một token 64 ký tự có thể vẫn rất dễ đoán:

```text
reset-000000000000000000000000000000000000000000000000000000000001
```

Chuỗi dài, nhưng phần biến thiên thực tế chỉ là một số đếm. Kẻ tấn công có thể đoán các giá trị kế tiếp.

Trong khi đó, nếu chọn **32 byte độc lập và đồng đều** từ CSPRNG, không gian giá trị có `2^256` khả năng. Khi biểu diễn 32 byte này bằng Base64URL, chuỗi thường dài **43 ký tự** không có dấu `=` ở cuối, nhưng entropy vẫn đến từ **256 bit ngẫu nhiên ban đầu**, không phải từ việc chuỗi nhìn phức tạp.

### 2.2. Entropy lý tưởng và min-entropy

Nếu một giá trị có `n` bit ngẫu nhiên độc lập, phân bố đồng đều, mỗi giá trị cụ thể có xác suất `1/2^n`. Khi đó có thể nói token có `n` bit entropy.

Trong thực tế, token được tạo bởi bộ sinh lỗi, dùng seed dễ đoán hoặc được cắt còn một phần rất ngắn **không đạt entropy kỳ vọng**, dù hàm xuất ra đúng số ký tự. Một khái niệm hữu ích là **min-entropy**:

```text
H_min(X) = -log2(max_x Pr[X = x])
```

Nó tập trung vào giá trị **dễ đoán nhất** trong phân bố. Nếu một bộ sinh nghiêng mạnh về một vài kết quả, kẻ tấn công có thể ưu tiên các kết quả đó; entropy thực tế thấp hơn số bit trên giấy.

Không cần tự tính min-entropy của hệ điều hành trong mỗi request. Hành động đúng ở tầng ứng dụng là **sử dụng API CSPRNG đáng tin**, tránh seed tự chọn và không làm mất entropy bằng việc cắt/biến đổi đầu ra một cách bất cẩn.

### 2.3. Mã hóa biểu diễn không tạo thêm bí mật

| Biểu diễn | Công dụng | Có làm token khó đoán hơn không? |
| --- | --- | --- |
| **Hex** | Biểu diễn mỗi byte thành hai ký tự hex | Không; 32 byte ngẫu nhiên thành 64 ký tự hex nhưng vẫn 256 bit entropy |
| **Base64URL** | Biểu diễn byte gọn, dùng được trong URL | Không; 32 byte thành khoảng 43 ký tự, entropy không đổi |
| **Base64 thông thường** | Truyền byte dưới dạng text | Không; có thể chứa `+`, `/`, `=` cần xử lý trong URL |
| **SHA-256 của token** | Tạo digest một chiều để lưu phía server | Không tạo entropy từ giá trị dễ đoán; chỉ hữu ích khi đầu vào đã có entropy cao |
| **Mã hóa có khóa** | Bảo vệ một dữ liệu cần khôi phục | Không thay thế sinh token ngẫu nhiên; tăng phức tạp quản lý khóa |

Đừng lấy một giá trị yếu như `user_id + timestamp`, băm SHA-256 rồi kết luận nó có 256 bit entropy. Hàm băm không thể tự tạo thêm bất định mà đầu vào không có.

## 3. Sức mạnh token dưới góc nhìn xác suất

Với một token phân bố đều có `H` bit entropy, nếu kẻ tấn công thử `q` giá trị **khác nhau**, xác suất thành công khi đoán một token cụ thể xấp xỉ:

```text
P(đoán đúng) = min(q, 2^H) / 2^H

Khi q << 2^H:
P(đoán đúng) ≈ q / 2^H
```

Đây là mô hình đơn giản, giả định token thật sự ngẫu nhiên và không bị lộ qua email, log, trình duyệt hay công cụ bên thứ ba. Tấn công vào nguồn token bị rò rỉ **không cần đoán**, nên xác suất cực nhỏ của brute force không bảo vệ được kênh truyền bị chiếm quyền.

### 3.1. Ví dụ minh họa

Giả sử một endpoint cho phép tối đa **1 triệu phép thử độc lập** đối với *một token mục tiêu*. Khi đó:

| Không gian token giả định | Entropy lý tưởng | Xác suất đoán đúng trong 1 triệu lần thử |
| --- | ---: | ---: |
| Mã số 6 chữ số từ 000000 đến 999999 | `log2(10^6) ≈ 19,93` bit | Nếu thử đủ một triệu mã thì có thể bao phủ **100%** không gian |
| Token ngẫu nhiên 64 bit | 64 bit | Khoảng `5,4 × 10^-14` |
| Token ngẫu nhiên 128 bit | 128 bit | Khoảng `2,9 × 10^-33` |
| Token ngẫu nhiên 256 bit | 256 bit | Khoảng `8,6 × 10^-72` |

Các xác suất chỉ minh họa **đoán một token không bị lộ**, không tính số token còn hiệu lực khác, quyền tạo request, giới hạn tốc độ, thời hạn sử dụng hay lỗi của bộ sinh. Nếu có `M` token hợp lệ độc lập và kẻ tấn công chấp nhận đoán trúng *bất kỳ token nào*, một xấp xỉ thô khi xác suất nhỏ là `q × M / 2^H`. Cần định nghĩa rõ mục tiêu tấn công trước khi sử dụng công thức.

### 3.2. Token reset dạng link và mã OTP ngắn là hai thiết kế khác nhau

Một **reset link bí mật dài** có thể chứa 128–256 bit hoặc nhiều hơn, phù hợp cho URL và quản lý bởi trình duyệt/email. Một **mã OTP sáu chữ số** chỉ có khoảng 20 bit entropy lý tưởng; nếu dùng nó cho khôi phục, bắt buộc có các giới hạn thử rất chặt, thời hạn ngắn, ràng buộc theo tài khoản/phiên và thiết kế kiểm soát lạm dụng phù hợp.

Không nên quảng bá mã sáu chữ số là “256 bit” chỉ vì phía server lưu `SHA256(code)`. Băm mã ngắn không tăng entropy nguồn; database leak và việc thử mã có những rủi ro riêng.

### 3.3. UUID và chuỗi có cấu trúc

UUID phiên bản 4 ngẫu nhiên có khoảng **122 bit ngẫu nhiên** do một số bit dành cho phiên bản và biến thể. Trong nhiều bối cảnh điều đó có thể khó đoán, nhưng **không cần dựa vào định dạng UUID để làm reset token** khi API CSPRNG cho phép sinh trực tiếp 32 byte. Các phiên bản UUID dựa trên thời gian/định danh có tính chất khác nhau, không nên coi mọi UUID là secret không dự đoán được.

## 4. Tạo reset token bằng CSPRNG

### 4.1. Nguồn ngẫu nhiên mật mã

**CSPRNG** (*cryptographically secure pseudorandom number generator*) là nguồn ngẫu nhiên được thiết kế cho mục tiêu mật mã. Ngôn ngữ và hệ điều hành thường cung cấp API bảo mật chuyên dụng:

| Môi trường | API thường dùng | Điều cần tránh |
| --- | --- | --- |
| Python | `secrets.token_bytes`, `secrets.token_urlsafe` | `random.random()`, `random.randint()` để sinh bí mật |
| Node.js | `crypto.randomBytes` | `Math.random()` |
| Trình duyệt hiện đại | `crypto.getRandomValues` khi thật sự cần ngẫu nhiên client | `Math.random()` |
| Java | `java.security.SecureRandom` dùng đúng cách | `java.util.Random` cho token bảo mật |

Với **reset token phía server**, ưu tiên sinh token tại **backend tin cậy**. Không dựa vào client để quyết định token và không cho client tự chọn token “ngẫu nhiên” rồi gửi lên tạo bản ghi reset.

### 4.2. Ví dụ Python tạo token 256 bit

```python
import secrets

# 32 BYTE ngẫu nhiên CSPRNG = 256 BIT trước khi mã hóa.
reset_token = secrets.token_urlsafe(32)

print(len(reset_token))  # Thường 43 ký tự Base64URL không padding.
# KHÔNG print/log reset_token trong production.
```

Tuy `token_urlsafe(32)` trả **chuỗi**, tham số `32` là **số byte ngẫu nhiên**, không phải số ký tự. Tránh nhầm `token_urlsafe(32)` với một API tự tạo “32 ký tự ngẫu nhiên” theo bộ ký tự yếu.

Một lựa chọn tương đương về entropy nguồn là:

```python
import base64
import secrets

raw = secrets.token_bytes(32)
reset_token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
```

Chỉ sử dụng một đường sinh/encode đã được kiểm thử; **không** biến token bằng cách lấy vài ký tự cuối, ép thành số ngắn, thay ký tự tùy ý hoặc dùng timestamp làm “bổ sung entropy”.

## 5. Không cần lưu token rõ trong database

Reset token dạng bearer cho phép người đang giữ token thực hiện một hành động nhạy cảm. Nếu database chứa **token rõ**, người chỉ có quyền đọc bảng reset có thể dùng ngay token còn hiệu lực để đổi mật khẩu.

Một cách lưu tốt là chỉ giữ **digest một chiều** của token ngẫu nhiên:

```text
Server phát hành:
  token = CSPRNG(32 byte) -> mã hóa Base64URL
  token_hash = SHA256(ASCII(token))
  Lưu: account_id, purpose, token_hash, expires_at, used_at, metadata
  Gửi: reset link chứa token rõ qua kênh khôi phục đã đăng ký

Server nhận token:
  candidate_hash = SHA256(ASCII(token người dùng trình lên))
  Tra cứu bản ghi reset hợp lệ khớp candidate_hash
  Chỉ dùng một lần, trong hạn và đúng mục đích
```

### 5.1. Vì sao SHA-256 phù hợp ở đây nhưng không phù hợp để lưu mật khẩu?

**Mật khẩu** do con người chọn có entropy không đồng đều, có thể nằm trong danh sách phổ biến. Nếu lưu `SHA256(password)`, kẻ tấn công có database có thể đoán ngoại tuyến rất nhanh. Vì vậy phải dùng **password hashing chuyên dụng** như Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và work factor.

**Reset token** do server sinh bằng CSPRNG, có entropy cao (ví dụ 256 bit), không do con người lựa chọn. Khi chỉ lộ `SHA256(reset_token)`, việc tìm đầu vào ngẫu nhiên 256 bit là bài toán khác hẳn việc đoán mật khẩu phổ biến. **Một digest SHA-256 chuẩn thường đủ để lưu verifier của token mạnh**, không cần cố ý áp Argon2id lên mọi token đặt lại.

Điều này phụ thuộc giả định **token nguồn thực sự có entropy cao**. Nếu là mã sáu chữ số, băm nhanh rồi để lộ database **không** tạo ra bí mật mạnh. Phải xử lý mã entropy thấp bằng cơ chế riêng, có giới hạn thử/thiết kế phù hợp.

### 5.2. Có nên dùng HMAC để lưu token không?

Một số thiết kế dùng `HMAC-SHA256(server_secret, token)` thay vì `SHA256(token)`. HMAC giúp bổ sung phụ thuộc vào **khóa bí mật không nằm cùng database**, có thể hữu ích trong threat model cần tăng bảo vệ khi chỉ dữ liệu lưu trữ bị lộ.

Tuy nhiên, HMAC cần quản lý khóa và phiên bản, kiểm soát quyền gọi KMS/HSM, luân chuyển khóa và xử lý khi khóa không khả dụng. Với token ngẫu nhiên 256 bit, digest SHA-256 đã chống tìm lại đầu vào bằng đoán thử rất mạnh; không nên giới thiệu HMAC như yêu cầu bắt buộc cho mọi hệ thống.

Nếu dùng HMAC, **tách khóa/mục đích** giữa token reset và các chức năng khác; không dùng lại pepper password hashing một cách tùy tiện. Không lưu khóa HMAC trong cùng bảng reset và không cho phép nhánh “bỏ qua secret” khi KMS lỗi.

## 6. Ví dụ Python: phát hành token và lưu digest

Mã minh họa dưới đây chỉ cung cấp **logic mật mã và cấu trúc bản ghi**. Nó không gửi email, không thực hiện transaction và không phải một endpoint hoàn chỉnh.

```python
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

RESET_PURPOSE = "password_reset"
RESET_TTL = timedelta(minutes=15)  # Giá trị ví dụ, cần chính sách thực tế.
MAX_TOKEN_CHARS = 128


def token_digest(token: str) -> str:
    # Token phát hành ở dạng Base64URL ASCII.
    # Nếu format khác, phải đặc tả encoding/validation riêng.
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def create_reset_grant(account_id: str) -> tuple[str, dict[str, object]]:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)

    record: dict[str, object] = {
        "account_id": account_id,
        "purpose": RESET_PURPOSE,
        "token_sha256": token_digest(raw_token),
        "created_at": now,
        "expires_at": now + RESET_TTL,
        "used_at": None,
    }
    # Gửi raw_token qua kênh reset; KHÔNG lưu token rõ.
    return raw_token, record


def digest_presented_token(candidate: str) -> str | None:
    if not isinstance(candidate, str):
        return None
    # Giới hạn input trước hashing và thao tác DB.
    if not (1 <= len(candidate) <= MAX_TOKEN_CHARS):
        return None
    try:
        return token_digest(candidate)
    except UnicodeEncodeError:
        return None
```

Ví dụ:

```python
token, record = create_reset_grant("account-internal-id")
candidate_hash = digest_presented_token(token)

assert candidate_hash == record["token_sha256"]
assert record["purpose"] == "password_reset"
assert record["used_at"] is None

# KHÔNG log token và không lưu cả "token" lẫn "record" vào cùng DB.
```

Để dùng trong hệ thống thật, cần thêm **định dạng token hợp lệ** (ví dụ tập ký tự Base64URL và độ dài dự kiến), chống đầu vào quá lớn, validation dữ liệu lưu, giao dịch database, giới hạn thử, gửi thông báo qua kênh đáng tin và xử lý lỗi an toàn.

**Lưu ý:** ví dụ so sánh digest ở mức ứng dụng nhằm giải thích ý tưởng. Khi tra cứu token bằng digest **được đánh chỉ mục duy nhất** trong database, có thể dùng phép truy vấn theo digest rồi xử lý bản ghi; không cần tải mọi digest lên để so bằng vòng lặp tự viết. Nếu phải so hai giá trị nhạy cảm trong bộ nhớ, dùng API so sánh phù hợp như `hmac.compare_digest`, nhưng constant-time ở bước so không thay thế các kiểm tra token/expiry/usage hay chống liệt kê.

## 7. Quy trình đặt lại mật khẩu hoàn chỉnh

Entropy cao là điều kiện cần, nhưng **mục đích, thời hạn và tính dùng một lần** mới biến một giá trị ngẫu nhiên thành cơ chế reset có thể vận hành an toàn.

```mermaid
flowchart TD
    A["Người dùng yêu cầu đặt lại mật khẩu"] --> B["Phản hồi chung, chống liệt kê tài khoản"]
    B --> C["Nếu có tài khoản đủ điều kiện: sinh token CSPRNG"]
    C --> D["Lưu digest, purpose, expires_at, trạng thái chưa dùng"]
    D --> E["Gửi liên kết qua kênh khôi phục đã xác minh"]
    E --> F["Người nhận mở trang reset bằng GET"]
    F --> G["Hiển thị form, không tiêu thụ token khi GET"]
    G --> H["POST token + mật khẩu mới qua TLS"]
    H --> I["Validate token: digest, purpose, hạn dùng, chưa sử dụng"]
    I --> J{"Còn hiệu lực?"}
    J -->|Không| K["Lỗi chung, không đổi mật khẩu"]
    J -->|Có| L["Validate mật khẩu mới theo chính sách"]
    L --> M["Tạo password hash mới, salt mới, cost hiện tại"]
    M --> N["Transaction: tiêu thụ token một lần và cập nhật hash"]
    N --> O["Thu hồi phiên theo chính sách; thông báo thay đổi"]
```

### 7.1. Yêu cầu token

Endpoint kiểu `POST /password-reset/request` thường nhận một định danh như email. Dù có hay không có tài khoản khớp, phản hồi công khai nên chung kiểu **“Nếu tài khoản đủ điều kiện, hướng dẫn sẽ được gửi”**. Không để mã HTTP, thông báo hay khác biệt thời gian rõ rệt liệt kê tài khoản.

Áp dụng giới hạn phát hành và gửi thư theo nhiều chiều: định danh, IP/nguồn, tổng lưu lượng và hành vi bất thường. Không biến chức năng reset thành công cụ **spam email**, ép người dùng liên tục nhận thông báo hoặc làm cạn CPU/RAM.

Việc một email có trong database **không đồng nghĩa** người vừa gọi endpoint sở hữu email đó. Reset token chỉ được gửi tới **kênh khôi phục đã được xác minh/lựa chọn theo chính sách**, không gửi tới địa chỉ mới do bên yêu cầu tự khai mà chưa xác minh.

### 7.2. Trang nhận liên kết không nên tiêu thụ token chỉ qua GET

Nhiều hệ thống email có trình quét liên kết tự động, ứng dụng xem trước URL hoặc công cụ bảo mật truy cập đường dẫn trước khi người dùng mở. Nếu chỉ một request `GET /reset?token=...` đã tiêu thụ token, người dùng có thể nhận lỗi “liên kết đã được dùng” dù chưa làm gì.

Thiết kế tốt là:

- GET hiển thị trang nhập mật khẩu mới hoặc kiểm tra nhẹ; **không đổi mật khẩu, không đánh dấu token đã dùng**.
- Hành động thực sự diễn ra trên **POST** sau khi người dùng xác nhận, với biện pháp chống CSRF thích hợp cho mô hình cookie/session của trang.
- Không để token bị ghi vào log, lịch sử analytics, đường dẫn phụ, ảnh từ bên thứ ba hoặc header `Referer`. Có thể dùng trang trung gian đưa token vào trạng thái phiên ngắn hạn an toàn rồi xóa khỏi URL; phải xem xét threat model XSS/CSRF.

### 7.3. Hạn dùng, mục đích và một lần sử dụng

Một bản ghi reset tối thiểu thường có:

| Trường | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `account_id` | Tài khoản được phép thay mật khẩu | ID do server xác định từ yêu cầu phát hành |
| `purpose` | `password_reset` | Không dùng token reset để xác minh email hoặc đổi MFA |
| `token_digest` | SHA-256 hoặc HMAC của token ngẫu nhiên | Chỉ lưu verifier, không lưu token rõ |
| `created_at` | Thời điểm phát hành | UTC, dùng đồng hồ hệ thống được quản lý |
| `expires_at` | Hết hạn sử dụng | Ví dụ 15 phút; điều chỉnh theo rủi ro và UX |
| `used_at` | Đã tiêu thụ hay chưa | Dùng để đảm bảo one-time semantics |
| `issued_context` (nếu cần) | Metadata cho audit/đánh giá rủi ro | Thu thập tối thiểu, không chứa token/secret |

Token phải bị ràng buộc với đúng **tài khoản và mục đích**. Không lấy `account_id` tùy ý từ form POST để quyết định đổi tài khoản nào; bản ghi server khớp token mới là nguồn xác định tài khoản.

### 7.4. Tính dùng một lần phải được thực thi nguyên tử

Đây là lỗi dễ bị bỏ qua: hai request cùng mang một token có thể đến gần như đồng thời. Nếu cả hai đều `SELECT used_at=NULL` rồi thực hiện `UPDATE` mà thiếu cơ chế giao dịch, có thể xuất hiện **race condition**.

Ví dụ pseudocode giao dịch:

```sql
-- Minh họa logic; cú pháp cụ thể phụ thuộc hệ quản trị DB.
BEGIN;

-- Atomically claim a valid token; only one request can claim it.
UPDATE password_reset_tokens
SET used_at = :now
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND expires_at > :now
RETURNING account_id;

-- Nếu không có hàng nào trả về: ROLLBACK và từ chối.
-- Nếu có: dùng account_id của hàng vừa claim, không tin account_id từ client.
-- Validate password policy trước khi ghi hash, tạo hash mới/salt mới.
-- Cập nhật account password_hash, mật khẩu đổi lúc nào và phiên liên quan
-- theo chính sách. Commit chỉ khi toàn bộ cập nhật bắt buộc thành công.

COMMIT;
```

Nếu database không hỗ trợ `RETURNING`, có thể dùng primitive transaction/locking tương đương. **Không nhất thiết phải đưa công việc Argon2id nặng CPU/RAM vào trong transaction kéo dài**: có thể validate mật khẩu và tính hash mới trước, sau đó vào transaction claim token + update password, với điều kiện dữ liệu được kiểm tra lại và mọi ràng buộc vẫn được thực thi nguyên tử. Mục tiêu là **không thể dùng một token để đổi mật khẩu hai lần thành công**.

### 7.5. Phát hành token mới có vô hiệu token cũ không?

Có hai chính sách phổ biến: chỉ cho phép **một reset token còn hiệu lực cho mỗi tài khoản**, hoặc cho phép nhiều token cùng tồn tại nhưng từng token chỉ dùng một lần. Chính sách đầu giúp giảm số credential khôi phục còn hoạt động; chính sách sau có thể giảm lỗi UX khi email chậm.

Dù chọn cách nào, cần định nghĩa rõ **khi một lần reset thành công, các reset token còn lại của tài khoản bị vô hiệu hóa** và việc phát hành lặp có bị giới hạn hay không. Việc “gửi lại email” không nên tạo vô hạn token hợp lệ trong thời gian dài.

## 8. Những nơi reset token dễ bị lộ dù entropy rất cao

Token có 256 bit entropy vẫn bị chiếm dụng ngay nếu người khác **đọc được token rõ**. Các điểm lộ thường gặp:

| Bề mặt | Rủi ro | Giảm thiểu |
| --- | --- | --- |
| **Log reverse proxy/server** | Query string `?token=...` bị ghi lại | Loại token khỏi log; không truyền token trong event analytics |
| **Referer tới website thứ ba** | Trình duyệt có thể gửi URL chứa token trong header khi tải tài nguyên/chuyển trang | `Referrer-Policy: no-referrer`, tránh tài nguyên bên thứ ba trên trang reset |
| **JavaScript bên thứ ba/XSS** | Script đọc token trong URL/DOM hoặc phiên reset | CSP phù hợp, chống XSS, giảm script bên thứ ba, không lưu token vào storage rộng |
| **Lộ hộp thư/người chuyển tiếp email** | Ai có email/link có thể dùng reset token | Bảo vệ email, MFA, thời hạn ngắn, cảnh báo đổi mật khẩu |
| **Lịch sử/trình duyệt/clipboard** | Token còn trên máy dùng chung, trong ảnh chụp hoặc bản sao liên kết | Hạn dùng ngắn, dùng một lần, loại token khỏi URL sau bước cần thiết |
| **Support ticket/ảnh chụp màn hình** | Người dùng vô tình chia sẻ liên kết đầy đủ | Hướng dẫn che token, không yêu cầu người dùng gửi link reset đầy đủ |
| **Hệ thống email marketing/analytics** | Link bị rewrite/click tracking và lưu trong hệ khác | Ưu tiên kênh gửi bảo mật, tránh tracking reset link, kiểm soát bên xử lý |

Với reset link, cân nhắc cả **link preview** và trình quét mail: yêu cầu GET không được thay đổi mật khẩu hoặc tiêu thụ token; tránh thiết kế tự động đổi trạng thái chỉ vì link được mở.

Một ví dụ header trang reset:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
```

Đây chỉ là cấu hình minh họa. CSP/điều kiện tải tài nguyên phải được hiệu chỉnh theo frontend thật; không nên sao chép mà không kiểm tra. Ngoài ra phải dùng TLS/HTTPS và bảo vệ cookie/session theo chính sách.

## 9. Mật khẩu mới được lưu thế nào sau khi token hợp lệ?

Reset token và password hash là **hai loại bí mật ở các giai đoạn khác nhau**:

- **Reset token** là giá trị ngẫu nhiên mạnh do máy chủ sinh. Mục đích là cấp một quyền tạm thời, một lần. Có thể lưu **SHA-256 digest** của token nếu token có entropy cao.
- **Mật khẩu mới** là giá trị người dùng chọn, có thể bị đoán. Phải dùng **password hashing chuyên dụng** với salt ngẫu nhiên riêng và work factor thích hợp.

Sau khi token được xác minh hợp lệ:

1. Kiểm tra mật khẩu mới theo chính sách: đủ dài, cho phép passphrase, tránh mật khẩu phổ biến/đã lộ, kiểm soát kích thước đầu vào và xử lý Unicode nhất quán.
2. Tạo **hash mới và salt mới** bằng Argon2id ưu tiên khi khả dụng; hoặc scrypt/bcrypt/PBKDF2 phù hợp yêu cầu hệ thống.
3. Lưu hash có **thuật toán, salt và tham số chi phí**. Không lưu mật khẩu rõ, không “mã hóa để sau này gửi lại”.
4. Cập nhật mật khẩu và tiêu thụ reset token **trong một giao dịch hợp lệ**, đồng thời xử lý những phiên/token còn hoạt động theo chính sách.
5. Thông báo cho chủ tài khoản rằng mật khẩu đã được đổi; thông báo không chứa mật khẩu hay reset token.

Ví dụ dùng `argon2-cffi` cho bước tạo password hash mới:

```python
from argon2 import PasswordHasher

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; ví dụ cần benchmark CPU/RAM
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password_after_reset(new_password: str) -> str:
    # Validate mật khẩu mới theo policy trước khi gọi hàm.
    # Mỗi lần hash() sẽ sinh một salt CSPRNG mới.
    return password_hasher.hash(new_password)
```

Hàm trên **không kiểm tra reset token**; nó chỉ có trách nhiệm tạo hash mật khẩu mới sau khi hệ thống xác thực quyền reset. Không cho phép client gọi riêng thao tác cập nhật password hash mà thiếu bước token/transaction phù hợp.

### Còn MFA và session thì sao?

Một reset token xác nhận khả năng sử dụng **kênh khôi phục cụ thể**, không mặc nhiên chứng minh mọi yếu tố xác thực khác. Nếu tài khoản có MFA, chính sách phục hồi MFA cần được thiết kế riêng, có biện pháp kiểm tra thích hợp; không tự xóa MFA sau một lần reset mật khẩu.

Cân nhắc thu hồi các session hiện có hoặc yêu cầu xác thực lại sau reset theo rủi ro sản phẩm. Nếu có nghi ngờ tài khoản đã bị chiếm, cần xử lý refresh token, phiên trên thiết bị cũ và cảnh báo bảo mật. **Đổi mật khẩu mà vẫn để session bị đánh cắp hoạt động** có thể không giải quyết được sự cố.

## 10. Tấn công và lỗi triển khai thường gặp

| Lỗi | Tại sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Token là ID người dùng cộng timestamp | Dễ suy đoán có cấu trúc | Sinh bằng CSPRNG, đủ bit entropy |
| Dùng `random.randint()` cho token | PRNG thông thường không được thiết kế cho secret | `secrets`/API crypto của runtime |
| Token chỉ 6 chữ số nhưng không có giới hạn thử | Không gian chỉ một triệu khả năng | Dùng token bí mật dài hoặc thiết kế OTP rate limit chặt |
| Băm token yếu rồi coi là 256 bit | Digest không tạo entropy từ đầu vào yếu | Tăng entropy nguồn, không chỉ thay hàm hash |
| Lưu token rõ trong database | Lộ bảng reset cho phép dùng ngay liên kết chưa hết hạn | Chỉ lưu digest/HMAC của token |
| Token không có hạn dùng | Bí mật bị lộ có giá trị rất lâu | `expires_at`, kiểm tra theo thời gian server |
| Token có thể dùng nhiều lần | Một link đã lộ tiếp tục mở quyền reset | One-time claim nguyên tử |
| Dùng token xác minh email để reset password | Vượt ranh giới mục đích và quyền | Ràng buộc `purpose`, audience/tài khoản |
| Chỉ kiểm tra `used_at` rồi cập nhật riêng | Race khi hai request đồng thời | Transaction/conditional update |
| Mở link bằng GET đã tiêu thụ token | Mail scanner hoặc preview làm token vô hiệu | GET không thay trạng thái; POST để xác nhận |
| Đưa reset token vào log hoặc tracker | Người có quyền xem log/analytics có thể sử dụng token | Redaction, không log query secret, hạn chế bên thứ ba |
| Phản hồi “email chưa đăng ký” | Dễ liệt kê tài khoản | Thông báo công khai chung |
| Reset thành công nhưng giữ nguyên session nguy hiểm | Kẻ chiếm phiên vẫn có quyền | Thu hồi/reauthentication theo policy |
| Reset mật khẩu bằng SHA-256 trực tiếp | Dễ dò đoán nếu database bị lộ | Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost |

### 10.1. Có nên gắn token với IP hoặc user-agent?

Ràng buộc cứng reset token với **IP** thường không phù hợp: người dùng mở email bằng điện thoại nhưng hoàn tất trên máy tính, đổi từ Wi-Fi sang mạng di động hoặc đi qua VPN có thể mất quyền khôi phục. User-agent cũng thay đổi và dễ giả mạo.

Các thông tin này có thể dùng làm **tín hiệu rủi ro** hoặc hỗ trợ điều tra nếu được thu thập hợp lý, nhưng không nên xem chúng là bí mật xác thực thay cho token CSPRNG hoặc tự động chặn mọi trường hợp thay đổi IP.

### 10.2. Thời hạn token có bù được entropy thấp không?

Không. Thời hạn ngắn làm giảm **cửa sổ sử dụng**, nhưng nếu không giới hạn tốc độ thử hoặc token dễ suy ra, kẻ tấn công vẫn có thể thử đủ nhiều giá trị trong thời hạn còn hiệu lực. Cần đồng thời:

- Token có **entropy đủ cao**.
- Hạn dùng phù hợp với kênh gửi và UX.
- Giới hạn số lần yêu cầu/phát hành/sử dụng.
- Dùng một lần và kiểm tra mục đích.
- Bảo vệ các đường làm lộ token rõ.

## 11. Kiểm thử bảo mật reset token

Kiểm thử **tính đúng** của hệ thống quan trọng hơn việc chỉ đếm ký tự của token.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| R-01 | Phát hành hai token cho hai lần yêu cầu | Thông thường khác nhau, đều từ CSPRNG |
| R-02 | Cùng tài khoản yêu cầu lại | Tuân thủ chính sách vô hiệu token cũ hoặc quản lý nhiều token rõ ràng |
| R-03 | Token đúng, chưa hết hạn, chưa dùng | Được quyền thực hiện reset theo chính sách |
| R-04 | Token sai một ký tự | Không được reset |
| R-05 | Token hết hạn | Không được reset, không tạo session |
| R-06 | Token đã dùng | Không dùng lại được |
| R-07 | Hai POST đồng thời với cùng token | **Tối đa một** thao tác reset được chấp nhận |
| R-08 | Dùng token reset cho xác minh email/đổi MFA | Bị từ chối do sai mục đích |
| R-09 | Token chứa ký tự lạ hoặc quá dài | Từ chối an toàn trước truy vấn đắt đỏ |
| R-10 | GET link bị email scanner mở trước | Không tiêu thụ token, người dùng còn khả năng reset |
| R-11 | Email không có trong hệ thống | Phản hồi công khai không liệt kê tài khoản |
| R-12 | Token không hợp lệ bị thử hàng loạt | Rate limit, quota và giám sát có hiệu lực |
| R-13 | Đổi mật khẩu mới thành công | Lưu hash mới với salt mới, cost hiện tại |
| R-14 | Reset password với tài khoản có MFA | Không tự xóa MFA; theo đúng chính sách phục hồi |
| R-15 | Lộ quyền đọc database reset | Chỉ nhìn thấy digest, không lấy được token rõ từ bảng |
| R-16 | Trình duyệt tải tài nguyên ngoài trên trang reset | Không phát tán token qua Referer/analytics |
| R-17 | Token hết hạn nhưng đồng hồ DB/app khác nhau | Chính sách thời gian nhất quán, không kéo dài hạn ngoài ý muốn |
| R-18 | Reset thành công trong khi request thứ hai còn xử lý | Không ghi đè mật khẩu lần sau hoặc tái sử dụng quyền reset |

### Ví dụ unit test cho hàm phát hành

```python
def test_reset_token_generation():
    token_a, record_a = create_reset_grant("account-1")
    token_b, record_b = create_reset_grant("account-1")

    assert token_a != token_b
    assert record_a["token_sha256"] != record_b["token_sha256"]
    assert "token" not in record_a  # Không lưu token rõ trong record.
    assert digest_presented_token(token_a) == record_a["token_sha256"]
    assert digest_presented_token("not-a-valid-real-token") != record_a["token_sha256"]
```

Hai token CSPRNG có thể trùng với xác suất lý thuyết rất nhỏ; một test đơn lẻ không chứng minh CSPRNG thật sự chất lượng. Hãy dùng API được duy trì, kiểm tra định dạng/độ dài và dùng unique constraint trên digest nếu thích hợp.

### Các phép đo vận hành

- Số lần yêu cầu reset theo thời gian, theo nguồn và tài khoản.
- Tỷ lệ gửi thư thành công, lỗi/hết hạn và tỷ lệ hoàn tất reset.
- Số token được sử dụng nhiều lần, số trường hợp token bị thử sai lặp lại.
- Độ trễ phát hành, tra cứu digest, giao dịch đổi mật khẩu và lượng công việc Argon2id/scrypt.
- Lỗi dương tính giả trong rate limit, trường hợp hỗ trợ khôi phục và khả năng phục vụ của hệ thống email.

Không ghi token rõ hoặc mật khẩu mới để tiện phân tích các metrics này.

## 12. Case study: một link reset dài vẫn bị chiếm quyền

Một nền tảng học tập dùng:

```python
token = secrets.token_urlsafe(32)
```

Nhóm phát triển kết luận: “Đã có 256 bit entropy, vậy cơ chế reset hoàn toàn an toàn”. Khi kiểm tra, phát hiện:

1. Link reset chứa `?token=...` và **reverse proxy ghi toàn bộ query string**.
2. Trang reset nhúng script phân tích bên thứ ba và không có chính sách Referer phù hợp.
3. Bản ghi token trong database chứa **token rõ** thay vì digest.
4. Token có thời hạn 30 ngày, không có `used_at`; người dùng có thể dùng lại nhiều lần.
5. Sau reset, hệ thống vẫn giữ tất cả refresh token hiện hành và vô hiệu MFA của tài khoản.

**Phân tích:** entropy cao có thể chống đoán mò rất mạnh, nhưng không ngăn người có quyền xem log, email hoặc database lấy **token rõ**. Hạn dùng quá dài và không tiêu thụ một lần làm lộ token nguy hiểm lâu hơn. Việc bỏ MFA hoặc giữ phiên bị đánh cắp có thể cho phép chiếm quyền kể cả khi password hash mới là Argon2id mạnh.

### Đề xuất sửa theo thứ tự

1. **Chặn rò rỉ token rõ** trong log, analytics và Referer; kiểm tra các hệ thống từng nhận link.
2. Lưu digest của token mới, sinh từ CSPRNG; không dùng lại token rõ trong database.
3. Giới hạn thời hạn và one-time consumption bằng transaction; làm rõ chính sách token cũ.
4. Bảo vệ reset bằng rate limit, phản hồi chung, quyền truy cập kênh khôi phục và chống CSRF theo mô hình.
5. Tạo password hash mới với salt/cost hiện hành; không tự gỡ MFA, thu hồi các phiên rủi ro.
6. Đánh giá sự cố liên quan những token đã bị lộ và thông báo/khôi phục cho người dùng khi cần.

### Câu hỏi tự kiểm tra

1. Vì sao chuỗi token 64 ký tự không mặc nhiên có 256 bit entropy?
2. `secrets.token_urlsafe(32)` nhận đối số 32 **byte hay ký tự**?
3. Vì sao Base64URL không bổ sung entropy dù có thể làm chuỗi nhìn dài hơn?
4. Một mã OTP sáu chữ số có bao nhiêu bit entropy lý tưởng, và tại sao SHA-256 không làm nó thành secret mạnh?
5. Nếu kẻ tấn công thử `q` ứng viên độc lập vào token 128 bit ngẫu nhiên, xác suất thành công xấp xỉ thế nào?
6. Vì sao có thể lưu `SHA256(reset_token)` với token CSPRNG 256 bit, nhưng không thể thay Argon2id bằng `SHA256(password)`?
7. Reset token cần những metadata nào ngoài digest?
8. Tại sao GET mở link không nên tự tiêu thụ token?
9. Làm thế nào để hai request đồng thời không cùng dùng thành công một token?
10. Cần bảo vệ những kênh nào ngoài database để token 256 bit không bị lộ?
11. Reset password có được bỏ qua MFA hoặc tự động cấp session đầy đủ không?
12. Vì sao phải tạo salt mới và password hash mới sau khi token reset được chấp nhận?

**Điểm cần nhớ:** reset token là một **bearer secret tạm thời**, cần **entropy cao từ CSPRNG**, được gắn đúng tài khoản/mục đích, hết hạn và dùng một lần. Token 32 byte ngẫu nhiên mã hóa Base64URL có 256 bit entropy nguồn; **độ dài biểu diễn và việc băm lại không tạo thêm entropy**. Lưu digest thay vì token rõ, bảo vệ liên kết khỏi log/Referer/script/email, giới hạn lạm dụng và xử lý giao dịch nguyên tử. Sau reset hợp lệ, mật khẩu mới vẫn phải được lưu bằng **Argon2id/scrypt/bcrypt/PBKDF2 với salt mới và work factor phù hợp**; bảo vệ MFA và phiên theo chính sách.

### Tài liệu tham khảo

- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — token ngẫu nhiên, gửi qua kênh khôi phục, hết hạn, dùng một lần và chống liệt kê tài khoản.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor và thuật toán lưu mật khẩu sau reset.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn xác thực và phục hồi tài khoản theo phạm vi áp dụng.
- Python, [`secrets` module](https://docs.python.org/3/library/secrets.html) — nguồn ngẫu nhiên mật mã, `token_bytes` và `token_urlsafe`.
- Python, [`hashlib` module](https://docs.python.org/3/library/hashlib.html) — SHA-256 cho digest của token có entropy cao và các API dẫn xuất khóa.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — xử lý session khi thay đổi yếu tố xác thực.
