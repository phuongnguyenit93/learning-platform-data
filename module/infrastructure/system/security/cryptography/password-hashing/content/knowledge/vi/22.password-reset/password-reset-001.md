# Password reset flow: thiết kế luồng đặt lại mật khẩu an toàn

Một hệ thống có thể lưu mật khẩu đúng cách bằng **Argon2id**, scrypt, bcrypt hoặc PBKDF2 với salt riêng và tham số chi phí phù hợp, nhưng vẫn bị chiếm tài khoản nếu **luồng đặt lại mật khẩu** (*password reset flow*) không được bảo vệ. Kẻ tấn công không nhất thiết phải đoán mật khẩu hiện tại khi họ có thể lợi dụng một liên kết đặt lại được dự đoán, sử dụng nhiều lần, tồn tại quá lâu hoặc bị lộ qua log.

Đặt lại mật khẩu là một **đường khôi phục quyền truy cập** cho người không còn biết mật khẩu cũ. Vì thế nó phải được xem như một cơ chế xác thực nhạy cảm, không phải chỉ là “gửi email rồi cập nhật cột `password`”. Luồng này phải kiểm soát ai được đặt lại mật khẩu, token có quyền gì, token tồn tại bao lâu, một lần dùng có nghĩa gì, mật khẩu mới được lưu thế nào và các phiên đăng nhập cũ được xử lý ra sao.

Mục tiêu của bài học là xây dựng một quy trình đầy đủ, từ lúc người dùng chọn **Quên mật khẩu** đến lúc đổi thành công sang password verifier mới, đồng thời giảm nguy cơ **account enumeration**, lộ token, phát lại token (*replay*), chạy đua giữa nhiều yêu cầu, tấn công dò đoán ngoại tuyến và chiếm phiên.

## 1. Phân biệt “đổi mật khẩu” và “đặt lại mật khẩu”

Hai thao tác có thể kết thúc bằng một password hash mới nhưng **cơ chế xác thực ban đầu khác nhau**:

| Tiêu chí | Đổi mật khẩu (*change password*) | Đặt lại mật khẩu (*reset password*) |
| --- | --- | --- |
| Trạng thái người dùng | Thường đang đăng nhập hợp lệ | Có thể chưa đăng nhập, đã quên mật khẩu |
| Bằng chứng cần kiểm tra | Phiên hợp lệ; có thể yêu cầu mật khẩu cũ hoặc xác thực lại theo mức rủi ro | Token khôi phục hoặc một quy trình xác minh danh tính thay thế được bảo vệ |
| Bí mật mới | Mật khẩu người dùng chọn | Mật khẩu người dùng chọn |
| Cách lưu | Hash chuyên dụng với salt mới | **Cùng tiêu chuẩn password hashing** với salt mới |
| Tác động lên phiên | Theo chính sách bảo mật của sản phẩm | Thường cần thu hồi hoặc vô hiệu hóa các phiên cũ |
| Rủi ro chính | Session hijacking, thiếu xác thực lại | Lộ token, takeover email, token replay, enumeration |

**Không yêu cầu mật khẩu cũ trong luồng reset** nếu lý do khôi phục là người dùng không nhớ mật khẩu. Thay vào đó, bằng chứng khôi phục phải đủ mạnh. Ngược lại, nếu một người đang có phiên đăng nhập muốn đổi mật khẩu, không nên tự động chuyển họ sang luồng khôi phục yếu hơn chỉ để bỏ qua xác thực lại.

Đặc biệt, **đặt lại mật khẩu không đương nhiên đặt lại MFA**. Mất thiết bị MFA hoặc email bị chiếm là những trường hợp cần quy trình khôi phục riêng với mức đảm bảo phù hợp; không nên tự vô hiệu hóa MFA chỉ vì ai đó có token đặt lại mật khẩu.

## 2. Mô hình đe dọa cho password reset

Trước khi viết API, cần xác định đối thủ có thể làm gì và lớp bảo vệ nào phải ngăn họ.

| Khả năng của đối thủ | Kịch bản | Biện pháp phòng vệ chính |
| --- | --- | --- |
| Gửi yêu cầu “quên mật khẩu” cho nhiều định danh | Dò xem email nào có tài khoản | Cùng phản hồi công khai, kiểm soát khác biệt timing, rate limiting |
| Gửi yêu cầu reset liên tục cho người khác | Làm đầy hộp thư, gây gián đoạn | Giới hạn số lần gửi, chống abuse, tránh khóa tài khoản vô cớ |
| Thử đoán token | Tạo liên kết ngẫu nhiên để tìm token hợp lệ | Token từ CSPRNG, entropy cao, TTL, số lần thử có giới hạn |
| Đọc log, analytics hoặc lịch sử truy cập | Lấy token từ URL hoặc request body | Loại token khỏi log/referrer/third-party analytics, bảo vệ reset page |
| Đánh cắp CSDL | Đọc token đang tồn tại hoặc password verifier | Chỉ lưu **digest của reset token**, hash mật khẩu bằng KDF chậm |
| Dùng lại liên kết đã hoàn tất | Phát lại token để tiếp tục đổi mật khẩu | Token một lần dùng, tiêu thụ nguyên tử trong giao dịch |
| Đua hai request cùng token | Hai yêu cầu cùng vượt qua kiểm tra trước khi đánh dấu used | Khóa hàng/điều kiện cập nhật nguyên tử, chỉ một giao dịch thành công |
| Chiếm quyền truy cập email | Nhận và dùng liên kết khôi phục | Bảo vệ tài khoản email, MFA và quy trình phục hồi mức đảm bảo cao hơn khi phù hợp |
| Giữ phiên đăng nhập cũ đã bị đánh cắp | Tiếp tục truy cập sau khi nạn nhân reset | Thu hồi refresh token và phiên cũ, cưỡng chế session-version/epoch |

**Reset token là bearer credential**: bên nào có token còn hiệu lực có thể thực hiện hành động mà token cho phép. Vì vậy không lưu hoặc gửi token như dữ liệu chẩn đoán bình thường. Nếu token đã bị lộ, không thể dựa riêng vào “liên kết khó đoán” để bảo vệ tài khoản nữa.

## 3. Luồng chuẩn từ yêu cầu đến hoàn tất

Một luồng phổ biến có hai endpoint hoặc hai giai đoạn logic:

1. **Yêu cầu khôi phục:** người dùng gửi định danh như email đến `POST /password-resets/request`.
2. **Kiểm tra abuse và tìm account:** dịch vụ chuẩn hóa định danh theo quy tắc đăng ký, giới hạn tần suất, tra cứu account nhưng **không xác nhận sự tồn tại ra bên ngoài**.
3. **Phát hành token:** nếu có account được phép dùng quy trình đó, sinh token bằng CSPRNG; lưu **digest token**, liên kết đúng account, mục đích reset, thời hạn hiệu lực và trạng thái.
4. **Gửi liên kết qua kênh khôi phục đã đăng ký:** gửi tới địa chỉ đã được lưu và xác minh theo chính sách, không gửi đến một địa chỉ mới do request chưa xác thực tự cung cấp.
5. **Mở trang reset:** trình duyệt mở liên kết HTTPS. Bước GET chỉ hiển thị giao diện, **không tiêu thụ token** hoặc đổi mật khẩu.
6. **Người dùng gửi mật khẩu mới:** kiểm tra token còn hợp lệ, áp dụng chính sách mật khẩu, sàng lọc mật khẩu bị lộ nếu bắt buộc và tạo **password hash mới** bằng KDF phù hợp với salt mới.
7. **Ghi thay đổi nguyên tử:** trong một giao dịch, xác nhận token chưa hết hạn/chưa dùng/chưa bị thu hồi, cập nhật verifier và **đánh dấu token đã dùng**; vô hiệu hóa các token reset khác nếu có.
8. **Xử lý hậu quả bảo mật:** thu hồi phiên/refresh token cũ theo chính sách, phát thông báo bảo mật cho chủ tài khoản, yêu cầu đăng nhập lại và hoàn tất MFA khi cần.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Web / API
    participant D as CSDL
    participant M as Mail service
    U->>W: POST yêu cầu reset với email
    W->>W: Rate limit và chuẩn hóa định danh
    W->>D: Tra cứu account
    alt Có account phù hợp
        W->>W: CSPRNG sinh reset token
        W->>D: Lưu token digest + TTL + user_id
        W->>M: Gửi link đến email đã đăng ký
    end
    W-->>U: Phản hồi chung, không tiết lộ account
    U->>W: GET trang reset bằng link
    W-->>U: Hiển thị form, không tiêu thụ token
    U->>W: POST token + mật khẩu mới
    W->>W: Kiểm tra chính sách, tạo Argon2id hash
    W->>D: Giao dịch khóa/consume token + cập nhật hash
    D-->>W: Thành công hoặc token không hợp lệ
    W->>W: Thu hồi phiên theo chính sách
    W-->>U: Thông báo kết quả và hướng dẫn đăng nhập
    W->>M: Gửi thông báo bảo mật không chứa token
```

Sơ đồ chỉ mô tả một **luồng logic**. Trong triển khai có hàng đợi gửi email, nhiều replica hoặc kho phiên riêng, việc gửi/thu hồi phải được điều phối với cơ chế giao dịch, outbox, idempotency và giám sát để tránh trạng thái nửa thành công.

## 4. Phản hồi yêu cầu reset mà không tiết lộ tài khoản

Khi một email có tài khoản và email không có tài khoản nhận phản hồi khác nhau, API có thể trở thành công cụ **account enumeration**.

**Mẫu thông báo chung:**

> Nếu thông tin phù hợp với một tài khoản, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu qua kênh đã đăng ký.

Trả cùng loại phản hồi công khai cho cả trường hợp account tồn tại và không tồn tại; không gửi `user_id`, trạng thái khóa, phương thức MFA, loại password hash hoặc địa chỉ khôi phục cụ thể đến người chưa xác thực.

```json
{
  "code": "RESET_REQUEST_RECEIVED",
  "message": "Nếu thông tin phù hợp với một tài khoản, chúng tôi sẽ gửi hướng dẫn khôi phục.",
  "request_id": "req_example_31"
}
```

**Cùng thông báo chưa đủ.** Nếu email có thật mất 300 ms vì ghi CSDL và gửi email, còn email không tồn tại trả ngay trong 3 ms, đối thủ vẫn có thể phát hiện khác biệt bằng thống kê nhiều mẫu. Sử dụng queue, xử lý có cấu trúc tương đồng, giới hạn lưu lượng và kiểm thử timing để **giảm khác biệt có thể khai thác**. Không nên tuyên bố rằng có thể bảo đảm mọi response luôn bằng nhau tuyệt đối trên mạng phân tán.

### Không cho phép yêu cầu reset trở thành công cụ gửi spam

- Giới hạn yêu cầu theo nguồn, định danh chuẩn hóa và tín hiệu rủi ro; xét trường hợp nhiều người dùng hợp lệ chung IP.
- Có thể đặt thời gian chờ giữa các email cho cùng tài khoản, nhưng **không để HTTP response khác biệt có thể nhận ra** giữa account có và không có.
- Không khóa vĩnh viễn tài khoản chỉ vì người khác liên tục gửi yêu cầu reset.
- Không gửi link đến email do người gửi request thay thế cho địa chỉ đã xác minh của account.
- Đặt giới hạn tổng và cơ chế xếp hàng khi mail provider không sẵn sàng.
- Quan sát chi phí và tỷ lệ yêu cầu bất thường mà không đưa địa chỉ email hoặc token vào log công khai.

## 5. Reset token phải ngẫu nhiên, ngắn hạn và dành riêng cho một mục đích

Token đặt lại mật khẩu **không phải mật khẩu người dùng**. Nó do máy chủ tạo ra, có entropy cao và được sử dụng để chứng minh quyền thực hiện **một tác vụ khôi phục cụ thể**.

Các yêu cầu cốt lõi:

| Thuộc tính | Quy tắc | Vì sao quan trọng |
| --- | --- | --- |
| Nguồn ngẫu nhiên | CSPRNG như `secrets.token_bytes()` | Chống đoán và dự đoán token |
| Entropy | Ví dụ **32 byte ngẫu nhiên (256 bit)** | Không thực tế để brute force trong thời hạn ngắn |
| Phạm vi | Chỉ reset password, gắn với một `user_id` | Không được dùng như access token thông thường |
| Hạn dùng | TTL giới hạn, ví dụ **15–30 phút** theo chính sách | Giảm thời gian một token bị lộ còn hữu ích |
| Một lần dùng | Chỉ một giao dịch có thể đánh dấu dùng thành công | Chống replay và race condition |
| Lưu trữ | Lưu **SHA-256 digest của token ngẫu nhiên**, không lưu token bản rõ | Nếu CSDL token bị đọc, không lấy ngay link đang hoạt động |
| Kênh gửi | HTTPS URL được cấu hình cố định, qua kênh khôi phục được xác minh | Hạn chế token bị gửi đến sai nơi hoặc qua đường không an toàn |
| Vòng đời | Xóa/hết hạn/thu hồi sau sử dụng hoặc khi phát hành thay thế theo chính sách | Thu hẹp bề mặt tồn tại của token |

TTL **15–30 phút là ví dụ thiết kế**, không phải quy tắc bắt buộc cho mọi môi trường. Chọn thời hạn theo mức rủi ro, độ tin cậy kênh gửi, khả năng phục hồi người dùng và chính sách tổ chức.

### Tại sao có thể dùng SHA-256 để lưu digest reset token?

Ở đây đối tượng cần lưu là **token ngẫu nhiên 256 bit do CSPRNG sinh**, không phải một mật khẩu do con người chọn. Kẻ tấn công chỉ có digest SHA-256 của token ngẫu nhiên không thể thực tế thử hết không gian tìm kiếm; vì vậy **SHA-256 thích hợp để lập chỉ mục và so khớp token entropy cao**.

Trong khi đó, mật khẩu người dùng có thể là `123456` hoặc một chuỗi dễ đoán; lưu `SHA256(password)` sẽ giúp đối thủ thử đoán rất nhanh nếu CSDL lộ. **Mật khẩu mới phải được lưu bằng Argon2id/scrypt/bcrypt/PBKDF2 có salt và chi phí phù hợp**, hoàn toàn độc lập với digest token reset.

**Không dùng JWT tự chứa làm reset token mà không có trạng thái kiểm soát replay.** Một JWT ký hợp lệ và chưa hết hạn vẫn có thể bị dùng nhiều lần trừ khi có cơ chế lưu trạng thái một lần dùng, thu hồi và kiểm tra đúng mục đích. Token ngẫu nhiên opaque kèm bản ghi server-side thường đơn giản hơn cho bài toán này.

## 6. Python: sinh token và lưu digest, không lưu token bản rõ

Ví dụ sau sử dụng **thư viện chuẩn Python**, không thực hiện gửi email hay ghi CSDL. Nó minh họa cách sinh token, encode Base64url không padding, tạo digest và giải mã có kiểm tra canonical.

```python
import base64
import binascii
import hashlib
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

TOKEN_BYTES = 32
TOKEN_CHARS = 43  # 32 byte -> Base64url không padding 43 ký tự
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
RESET_TTL = timedelta(minutes=20)  # Ví dụ chính sách, không cố định


@dataclass(frozen=True)
class NewResetToken:
    # Chỉ dùng token_text để gửi link, không ghi vào log hoặc CSDL.
    token_text: str = field(repr=False)
    token_digest: bytes = field(repr=False)
    expires_at: datetime


def new_reset_token() -> NewResetToken:
    raw = secrets.token_bytes(TOKEN_BYTES)
    token_text = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    token_digest = hashlib.sha256(raw).digest()
    return NewResetToken(
        token_text=token_text,
        token_digest=token_digest,
        expires_at=datetime.now(timezone.utc) + RESET_TTL,
    )


def digest_presented_token(token_text: str) -> bytes:
    if not isinstance(token_text, str):
        raise ValueError("Reset token must be a string")
    if not TOKEN_PATTERN.fullmatch(token_text):
        raise ValueError("Invalid reset token format")

    # Base64url không padding; không chấp nhận khoảng trắng/dấu =.
    padded = token_text + "=" * ((-len(token_text)) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeError) as exc:
        raise ValueError("Invalid reset token encoding") from exc

    if len(raw) != TOKEN_BYTES:
        raise ValueError("Invalid reset token length")

    # Tránh những chuỗi không canonical cùng giải mã thành một token.
    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    if canonical != token_text:
        raise ValueError("Non-canonical reset token")

    return hashlib.sha256(raw).digest()


issued = new_reset_token()
assert len(issued.token_text) == TOKEN_CHARS
assert digest_presented_token(issued.token_text) == issued.token_digest
assert issued.expires_at > datetime.now(timezone.utc)
```

**Cách tích hợp:** khi có account hợp lệ, lưu `token_digest` dưới dạng byte nhị phân, `user_id`, `expires_at` và trạng thái đã dùng/thu hồi. Chỉ dùng `token_text` để tạo URL gửi qua email; không xuất nó trong response API, log, trace, hệ thống phân tích sản phẩm hoặc database. Dữ liệu `NewResetToken` là giá trị tạm trong bộ nhớ tiến trình; `repr=False` giúp tránh in token vô tình qua `repr`, **không phải ranh giới bảo mật chống đọc RAM**.

Đối với hệ thống thực, cần xử lý rõ thời gian UTC, lỗi tạo token, giao dịch phát hành, gửi email bất đồng bộ và chính sách chỉ có bao nhiêu token còn hiệu lực cho mỗi account. Không chạy script này như một dịch vụ reset hoàn chỉnh; nó chỉ minh họa cách sinh và biểu diễn token.

## 7. Lưu và quản lý trạng thái token trong CSDL

Một schema logic có thể có bảng `password_reset_tokens`:

```sql
CREATE TABLE password_reset_tokens (
    id             BIGINT PRIMARY KEY,
    user_id        BIGINT NOT NULL,
    token_digest   BYTEA NOT NULL UNIQUE,
    created_at     TIMESTAMPTZ NOT NULL,
    expires_at     TIMESTAMPTZ NOT NULL,
    used_at        TIMESTAMPTZ NULL,
    revoked_at     TIMESTAMPTZ NULL
);
```

Đây là **ví dụ cấu trúc theo cú pháp PostgreSQL**, không phải migration chạy trực tiếp trên mọi CSDL. Ứng dụng còn cần khóa ngoại, chiến lược index, cleanup, ID generator và kiểm soát truy cập thích hợp. Không tạo một cột `token_plaintext` “để dễ debug”.

Các thông tin được lưu nhằm trả lời:

- **Token của ai?** `user_id` chỉ account được phép đặt lại.
- **Dùng cho việc gì?** nếu hệ thống dùng nhiều loại token, nên có `purpose` hoặc tách bảng để tránh token email verification bị dùng thay reset token.
- **Còn hạn không?** `expires_at > current_time`, kiểm tra theo đồng hồ máy chủ/CSDL nhất quán.
- **Đã dùng chưa?** `used_at IS NULL`.
- **Đã bị thu hồi chưa?** `revoked_at IS NULL`.

Mỗi digest của token sinh ngẫu nhiên nên gần như không trùng; ràng buộc `UNIQUE` vẫn hữu ích để bảo toàn dữ liệu. Có thể dọn bản ghi đã dùng/hết hạn theo chính sách lưu giữ và audit; đừng để bảng tăng vô hạn.

### Có nên thu hồi token trước khi phát hành token mới?

Một chính sách thông dụng là **chỉ giữ một yêu cầu reset còn hiệu lực cho mỗi account**: khi phát hành link mới, thu hồi các link cũ. Chính sách này giảm số bearer token còn dùng được, nhưng cần xét trải nghiệm khi email đến sai thứ tự hoặc người dùng yêu cầu nhiều lần.

Điều quan trọng là **quy tắc phải rõ ràng và nguyên tử**. Không để việc gửi hai email song song tạo ra trạng thái mà hệ thống nghĩ chỉ có một token nhưng thực tế có nhiều token cùng hợp lệ ngoài dự kiến.

## 8. Gửi liên kết khôi phục mà không làm lộ token

Liên kết thường có dạng:

```text
https://accounts.example.org/reset-password?token=<random-opaque-token>
```

Trong sản phẩm, **domain và route được cấu hình cố định trong hệ thống gửi email**. Không xây URL từ header `Host`, `X-Forwarded-Host` hoặc một giá trị host do request chưa xác thực điều khiển; nếu không, đối thủ có thể lợi dụng *host header injection* để tạo email khôi phục dẫn đến domain của họ.

### Bảo vệ link và trang reset

1. **HTTPS bắt buộc** trên domain chính thức; không gửi token qua HTTP.
2. Không đặt token ở URL của các dịch vụ bên ngoài, redirect tùy ý hoặc tham số tracking marketing.
3. **Không tải script/ảnh/analytics bên thứ ba** trên trang có reset token nếu chưa có cơ chế bảo vệ chặt chẽ; URL có thể bị tiết lộ qua referrer, telemetry hoặc công cụ session replay.
4. Đặt `Referrer-Policy: no-referrer` (hoặc chính sách tương đương phù hợp), CSP chặt chẽ và các header bảo mật liên quan.
5. **Lọc token khỏi access log, CDN log, proxy trace, error tracker và APM**; URL có query string đôi khi bị ghi nguyên trong hệ thống quan sát.
6. Không gửi reset token cho frontend analytics hoặc để token trở thành nội dung của sự kiện `page_view`.
7. Sau khi nhận token để dùng cho POST, cân nhắc **loại token khỏi thanh địa chỉ và lịch sử điều hướng** theo kiến trúc ứng dụng; tránh đưa token vào nơi lưu lâu dài như localStorage.
8. Không thêm các liên kết hay chuyển hướng có thể khiến token đi qua domain khác.

Đây là những biện pháp **giảm rò rỉ**; không có cách nào làm URL chứa bearer token trở thành dữ liệu công khai an toàn. Một mẫu khác là chuyển token qua fragment trong URL tới một ứng dụng phía client kiểm soát chặt chẽ rồi gửi bằng POST; fragment không tự gửi tới máy chủ trong HTTP request ban đầu, nhưng vẫn có rủi ro ở JavaScript, tiện ích trình duyệt và telemetry. Chỉ chọn kiến trúc này khi đã đánh giá rủi ro và kiểm thử.

### GET mở trang không được thay đổi trạng thái

Hệ thống email bảo mật, trình duyệt hoặc phần mềm chống phishing có thể **tự mở và quét liên kết** trước khi người dùng nhấp. Nếu server coi `GET /reset-password?token=...` là “dùng token”, người dùng có thể nhận link đã hết hiệu lực trước khi kịp nhập mật khẩu mới.

**GET chỉ hiển thị form/kiểm tra tối thiểu theo thiết kế; hành động đổi mật khẩu chỉ xảy ra ở POST có mật khẩu mới và kiểm tra token hợp lệ.** Kể cả khi giao diện thông báo “link không hợp lệ”, tránh tạo một side effect khiến link chưa dùng trở thành đã dùng.

## 9. Xác nhận token và thay password hash một cách nguyên tử

Sai lầm phổ biến:

```text
1. SELECT token -> thấy chưa dùng.
2. Request A và request B cùng vượt bước 1.
3. Cả hai cập nhật mật khẩu theo ý mình.
4. Sau đó mới đánh dấu token đã dùng.
```

Đây là **race condition**: việc kiểm tra một token chưa dùng và việc tiêu thụ nó phải nằm trong một đơn vị nguyên tử. Nếu hai request dùng cùng token, **chỉ một request được phép đổi mật khẩu**.

### Thứ tự nghiệp vụ nên dùng

1. Nhận token/mật khẩu mới qua một request HTTPS, kiểm tra kích thước và định dạng chung, không log request body.
2. Decode token và tính digest như `digest_presented_token()`; kiểm tra định dạng trước khi truy cập CSDL.
3. Áp dụng chính sách mật khẩu mới: độ dài/Unicode, blocklist mật khẩu bị lộ, chính sách sử dụng lại nếu hệ thống có biện pháp phù hợp.
4. Tạo **Argon2id hash mới với salt ngẫu nhiên** bên ngoài giao dịch giữ khóa lâu, nếu cần, để tránh giữ khóa CSDL trong khi KDF tốn thời gian. Chỉ sử dụng mật khẩu trong phạm vi xử lý an toàn.
5. Mở transaction; tìm token bằng digest và khóa bản ghi hoặc dùng một câu lệnh cập nhật có điều kiện nguyên tử. Kiểm tra token chưa dùng, chưa thu hồi, chưa hết hạn và gắn đúng account.
6. Trong **cùng transaction**, đánh dấu token đã dùng và cập nhật password verifier. Nếu có bước nào thất bại thì rollback, không để token bị tiêu thụ mà mật khẩu chưa được cập nhật.
7. Thu hồi những token reset khác và cập nhật trạng thái phiên liên quan theo chính sách. Những hiệu ứng nằm ngoài CSDL như xóa phiên Redis hoặc gửi email cần cơ chế hoàn tất nhất quán sau commit.
8. Chỉ sau khi commit thành công mới trả thông báo “Đặt lại mật khẩu thành công”.

**Một hash mới được tính trước transaction không có nghĩa mật khẩu đã được đổi.** Nếu token hết hạn hoặc đã dùng trước lúc transaction bắt đầu, phải bỏ hash đó, từ chối yêu cầu và không cập nhật account.

### Pseudocode SQL với khóa hàng

```sql
BEGIN;

-- Lấy đúng một token bằng digest; khóa hàng để hai request
-- dùng cùng token không cùng đi qua bước kiểm tra.
SELECT id, user_id, expires_at, used_at, revoked_at
FROM password_reset_tokens
WHERE token_digest = :token_digest
FOR UPDATE;

-- Ở tầng ứng dụng, nếu không tìm thấy hoặc:
-- expires_at <= CURRENT_TIMESTAMP
-- OR used_at IS NOT NULL OR revoked_at IS NOT NULL
-- => ROLLBACK, không đổi mật khẩu.

-- Chỉ khi token hợp lệ theo chính sách:
UPDATE users
SET password_hash = :new_argon2id_hash,
    credentials_updated_at = CURRENT_TIMESTAMP,
    session_version = session_version + 1
WHERE id = :user_id;

-- Kiểm tra UPDATE users ảnh hưởng đúng 1 hàng, nếu không ROLLBACK.
UPDATE password_reset_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE id = :token_id AND used_at IS NULL;

-- Thu hồi các token reset khác còn hiệu lực của cùng account.
UPDATE password_reset_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND used_at IS NULL
  AND revoked_at IS NULL;

COMMIT;
```

Đây là **pseudocode SQL để giải thích transaction**, không phải chuỗi lệnh được phép chạy nguyên xi: các nhánh kiểm tra và rollback nằm ở tầng ứng dụng; schema `users.session_version` là trường minh họa phải được thiết kế thực tế. Việc khóa hàng, thời gian đồng nhất, thứ tự cập nhật và số dòng bị ảnh hưởng phải được kiểm thử với CSDL đang dùng. Nếu dùng database khác PostgreSQL, cú pháp và cơ chế khóa có thể khác.

Đặc biệt, **chỉ biết `:token_digest` là đủ để xác định user_id**, không nhận `user_id` do client gửi rồi tùy ý thay mật khẩu của account khác. Liên kết giữa token và account phải do server quản lý. Trong môi trường nhiều dịch vụ hoặc nhiều database, không thể giả định một transaction ở một nơi tự động thu hồi tất cả session ở nơi khác.

## 10. Password hashing sau khi token hợp lệ: đừng tạo lỗ hổng mới

Sau khi xác định yêu cầu có thể tiếp tục, mật khẩu mới cần tuân theo **cùng tiêu chuẩn hoặc tiêu chuẩn mới hơn** so với lúc đăng ký:

- Kiểm tra mật khẩu không thuộc nhóm quá phổ biến/đã bị lộ theo chính sách.
- Dùng quy tắc Unicode/UTF-8 ổn định và giới hạn kích thước đầu vào hợp lý; không tự `trim` hoặc cắt ngầm.
- Để thư viện password hashing tạo **salt mới ngẫu nhiên**, không dùng reset token hoặc email làm salt.
- Dùng **Argon2id** khi phù hợp với hệ thống mới; hoặc scrypt, bcrypt, PBKDF2 theo yêu cầu tương thích, tiêu chuẩn và benchmark.
- Lưu định dạng verifier chứa thuật toán, salt, tham số chi phí, phiên bản chính sách nếu cần.
- Không lưu mật khẩu bản rõ, không gửi mật khẩu mới trong email “đặt lại thành công”, không tạo mật khẩu tạm thời dễ đoán để gửi qua email.

Ví dụ Python dùng `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type

MAX_PASSWORD_BYTES = 1024

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ví dụ để benchmark
    time_cost=3,
    parallelism=1,
)


def hash_new_password(new_password: str) -> str:
    if not isinstance(new_password, str):
        raise ValueError("Password must be a Unicode string")

    # Ví dụ: chính sách UTF-8 nguyên bản; sản phẩm cần kết hợp
    # chính sách chiều dài, kiểm tra mật khẩu phổ biến/bị lộ.
    raw = new_password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds byte limit")

    # PasswordHasher tự sinh salt mỗi lần gọi hash().
    return hasher.hash(new_password)


first_hash = hash_new_password("Passphrase ví dụ được thay mới")
second_hash = hash_new_password("Passphrase ví dụ được thay mới")
assert first_hash != second_hash
```

**Giá trị 64 MiB và ba lượt xử lý chỉ là một cấu hình minh họa**; không phải thông số tối ưu hoặc cam kết tuân thủ cho mọi nền tảng. Khi nhiều người đồng thời reset password, số phép hash mới có thể tăng tải CPU/RAM. Cần benchmark p95/p99 và giới hạn công suất, không giảm cost theo từng request khi bị quá tải.

Nếu bản ghi cũ dùng bcrypt hoặc PBKDF2, luồng reset hợp lệ có thể tạo **hash mới trực tiếp bằng Argon2id từ mật khẩu mới** mà không cần biết mật khẩu cũ. Đây là cơ hội chuyển thuật toán, nhưng việc xác minh **quyền reset** phải thực hiện đầy đủ trước khi commit.

## 11. Sau khi reset: thu hồi phiên và thông báo bảo mật

Một mật khẩu mới không bảo đảm kẻ tấn công đã bị đẩy ra nếu họ vẫn giữ **access token hoặc refresh token cũ**.

Sau khi reset thành công, cần xác định và thực thi:

1. **Vô hiệu hóa các phiên cũ theo chính sách**, đặc biệt phiên trên thiết bị không còn được tin cậy.
2. **Thu hồi refresh token** và các token phục hồi khác liên quan khi cần.
3. **Tăng `session_version` hoặc `credentials_epoch`** nếu kiến trúc sử dụng cơ chế này, và bảo đảm mọi API nhạy cảm thực sự kiểm tra phiên bản khi nhận token.
4. Với access token tự chứa chưa hết hạn, có thể cần cơ chế denylist, phiên bản hóa token, thời hạn ngắn hoặc kiểm tra server-side; **chỉ tăng cột trong CSDL mà không có dịch vụ nào kiểm tra sẽ không thu hồi được token**.
5. Gửi **thông báo bảo mật** qua kênh đã đăng ký, không kèm mật khẩu mới hay reset token.
6. Yêu cầu người dùng đăng nhập lại qua luồng bình thường và hoàn thành MFA khi chính sách yêu cầu, thay vì tự động cấp phiên đầy đủ chỉ vì token reset vừa được dùng.

### Nội dung thông báo sau reset

Ví dụ:

> Mật khẩu cho tài khoản của bạn đã được đặt lại. Nếu bạn không thực hiện thao tác này, hãy liên hệ bộ phận hỗ trợ qua kênh chính thức để bảo vệ tài khoản.

Không đính kèm **reset link vừa dùng**; không ghi mật khẩu mới hoặc thông tin bí mật khác vào email. Thông báo có thể bao gồm thời gian/sự kiện phù hợp, nhưng tránh tiết lộ dữ liệu cá nhân hoặc thông tin thiết bị quá mức.

### Email bị chiếm thì sao?

Nếu đối thủ đã kiểm soát email khôi phục, họ có thể nhận reset link còn hiệu lực. Đối với tài khoản có đặc quyền hoặc rủi ro cao, chỉ email có thể không đạt yêu cầu về mức đảm bảo; cân nhắc các cơ chế phục hồi nhiều yếu tố, thiết bị tin cậy hoặc quy trình xác minh danh tính có kiểm soát.

**Không tự động xóa cấu hình MFA khi password reset thành công.** Khôi phục MFA là một quy trình bảo mật riêng, vì đây có thể là yếu tố cuối cùng ngăn kẻ tấn công đã chiếm email tiếp quản tài khoản.

## 12. Trường hợp token sai, hết hạn hoặc đã dùng

Trải nghiệm người dùng cần rõ ràng mà không tiết lộ thông tin tài khoản:

| Tình huống | Hành động đúng | Thông điệp công khai ví dụ |
| --- | --- | --- |
| Token sai định dạng | Từ chối trước khi truy vấn nặng | “Liên kết đặt lại không hợp lệ hoặc đã hết hạn.” |
| Không tìm thấy digest | Không cho đặt lại | **Cùng thông báo chung** |
| Token đã hết TTL | Không cho đặt lại; hướng dẫn yêu cầu link mới | **Cùng thông báo chung** |
| Token đã dùng hoặc bị thu hồi | Không cho tái sử dụng | **Cùng thông báo chung** |
| Password mới không đạt chính sách | Không dùng token; cho sửa input trong thời gian token hợp lệ | Nêu yêu cầu công khai, ví dụ “Hãy chọn mật khẩu khác chưa bị lộ.” |
| CSDL hoặc hashing service lỗi | Chưa kết luận token hay mật khẩu hợp lệ; không báo thành công | “Tạm thời không thể hoàn tất. Vui lòng thử lại sau.” |
| Ghi mật khẩu và đánh dấu token đã commit | Token hết hiệu lực theo thiết kế | “Đã đặt lại mật khẩu. Vui lòng đăng nhập lại.” |

Tránh phản hồi riêng như “Token hợp lệ nhưng tài khoản bị vô hiệu hóa” cho người chưa xác thực nếu điều đó làm lộ trạng thái. Với lỗi cấu hình hoặc thiếu kết nối CSDL, không nên tự nhận token sai; đội vận hành cần phân biệt được **lỗi xác thực không khớp** và **lỗi dịch vụ không thể xác minh**.

### Token hợp lệ nhưng người dùng nhập password mới sai chính sách

Không nên tiêu thụ token chỉ vì người dùng nhập một mật khẩu mới quá phổ biến hoặc thiếu yêu cầu tối thiểu. Cho người dùng chỉnh sửa trong khi token còn hạn, nhưng vẫn áp dụng **giới hạn số lần thử và tải xử lý**.

**Một exception quan trọng:** nếu chính sách rủi ro coi token đã bị xâm phạm hoặc phát hiện abuse nghiêm trọng, hệ thống có thể chủ động thu hồi token thay vì cho thử lại. Đây là quyết định kiểm soát an ninh, không phải hành vi mặc định sau lỗi validation bình thường.

## 13. Lỗi triển khai và cách tránh

| Sai lầm | Hậu quả | Phòng tránh |
| --- | --- | --- |
| Dùng token dự đoán được như timestamp + user ID | Đối thủ có thể tự tạo hoặc dò link | Sinh bằng CSPRNG đủ entropy |
| Lưu token bản rõ trong CSDL | Lộ CSDL đồng nghĩa lộ các link đang dùng | Lưu SHA-256 digest của token entropy cao |
| Dùng SHA-256 trực tiếp để lưu mật khẩu mới | Dễ thử đoán offline nếu hash bị lộ | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost |
| Token không có thời hạn hoặc sống quá lâu | Lộ link trong lịch sử/email còn hữu dụng dài | TTL giới hạn, phát hành và thu hồi có kiểm soát |
| Đọc token rồi cập nhật password ở hai transaction khác nhau | Hai request có thể cùng dùng token | Tiêu thụ token và cập nhật verifier trong một transaction nguyên tử |
| GET mở link đã đánh dấu token dùng | Email scanner tự mở link khiến user không reset được | GET chỉ hiển thị, POST mới thực hiện thay đổi |
| Trả “Không có tài khoản này” ở form yêu cầu | Account enumeration | Dùng phản hồi chung và đo timing |
| Tạo URL từ `Host` hoặc header client cung cấp | Host header injection, gửi link sang domain độc hại | Base URL tin cậy được cấu hình cố định |
| Ghi URL chứa token vào access log/analytics | Người có quyền xem log có thể lấy bearer token | Redact token, hạn chế bên thứ ba trên reset page |
| Gửi token/mật khẩu mới tới địa chỉ do attacker nhập | Chuyển quyền reset cho người ngoài | Chỉ dùng kênh khôi phục đã được gắn/xác minh theo chính sách |
| Reset xong nhưng không vô hiệu hóa phiên cũ | Kẻ tấn công giữ token cũ tiếp tục truy cập | Thu hồi phiên, refresh token, enforce session version |
| Reset password đồng thời bỏ qua MFA | Chiếm email đủ tiếp quản toàn tài khoản | Giữ MFA hoặc cơ chế recovery bảo đảm tương đương |
| Cho reset khi mail provider lỗi rồi báo đã gửi | Người dùng nhận thông báo sai và không có link | Giám sát hàng đợi gửi và xử lý retry/recovery theo thiết kế |
| Xác minh token rồi xử lý dài ở ngoài transaction không kiểm tra lại | Token có thể hết hạn/đã dùng trước commit | Re-check có khóa hoặc điều kiện atomic tại thời điểm ghi |
| Ghi mật khẩu trong queue để hash bất đồng bộ | Tạo kho mật khẩu bản rõ mới | Hash trong phạm vi xử lý bảo vệ, tránh lưu bền plaintext |

## 14. Kế hoạch kiểm thử end-to-end

### Ma trận kiểm thử chức năng và bảo mật

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Email có account và email không có account yêu cầu reset | Cùng phản hồi công khai, không lộ account qua status/body rõ ràng |
| Gửi nhiều yêu cầu trong thời gian ngắn | Rate limiting và giới hạn email, không khóa account vô cớ |
| Token 32 byte ngẫu nhiên | Encode/decode canonical; lưu digest, không lưu raw |
| Token không tồn tại, sai format, hết hạn hoặc đã dùng | Không cập nhật password; thông báo chung |
| GET link bởi bot quét email | Không tiêu thụ token, không cập nhật mật khẩu |
| POST token hợp lệ + password đáp ứng chính sách | Password verifier mới có salt mới, token bị consume |
| POST token hợp lệ + password bị lộ/không hợp lệ | Không cập nhật verifier; token thường còn hợp lệ cho đến TTL |
| Dùng cùng token hai lần liên tiếp | Chỉ lần đầu hợp lệ; lần sau bị từ chối |
| Hai request đồng thời dùng cùng token | Chỉ **một** transaction commit thành công |
| CSDL lỗi giữa cập nhật mật khẩu và consume token | Rollback; không có trạng thái nửa thành công |
| Token được cấp cho user A nhưng request gửi user B | Không thể đổi user B; server dùng user_id gắn với token |
| Link chứa query token đi qua analytics/CDN | Token không xuất hiện trong log và referrer bên thứ ba |
| Thay `Host` trong request quên mật khẩu | Reset email vẫn dùng domain cố định tin cậy |
| Sau reset, thử access/refresh token cũ | Bị vô hiệu hóa theo chính sách session đang triển khai |
| User có MFA bắt buộc | Reset password không tự tắt MFA |
| Mail provider lỗi hoặc chậm | Không lộ account; có xử lý queue/retry và giám sát |
| Hai replica cùng xử lý reset | Trạng thái token/phiên nhất quán, không dùng lại |
| Unicode và mật khẩu dài | Cùng quy tắc encoding như đăng ký; không cắt ngầm |

### Kiểm thử thời gian và rò rỉ metadata

Đo nhiều mẫu request với định danh **có và không có account** để so sánh HTTP status, body, header, cookie, thời gian phản hồi và dấu hiệu rate limiting. Không chỉ thay câu chữ; cần kiểm tra toàn bộ đường xử lý.

Đối với link reset, kiểm tra access log, reverse proxy, CDN, session replay, APM, referrer, trang lỗi và luồng email để chắc chắn **token không vô tình đi vào hệ thống thu thập dữ liệu**. Chỉ dùng tài khoản/token giả trong test; không lấy link khôi phục thật của người dùng để debug.

### Kiểm thử tính nguyên tử

Đặc biệt quan trọng là kiểm thử cạnh tranh:

1. Phát hành một token hợp lệ cho account thử nghiệm.
2. Gửi **hai yêu cầu POST song song** với cùng token nhưng mật khẩu mới khác nhau.
3. Khẳng định **đúng một** yêu cầu thành công và **đúng một** password verifier được ghi.
4. Khẳng định token không còn dùng được, phiên cũ bị xử lý theo policy và không có trạng thái token-used/password-old do transaction bị chia đôi.

Không thể kết luận an toàn chỉ từ unit test tuần tự. Cần kiểm tra thực tế trên cơ chế transaction và isolation của CSDL đang sử dụng.

## 15. Bài tập tình huống

### Tình huống A — Email không tồn tại bị lộ

API quên mật khẩu trả “Email không tồn tại” với tài khoản lạ, còn với email đã đăng ký trả “Chúng tôi đã gửi hướng dẫn”.

**Câu hỏi:** Rủi ro là gì?

**Gợi ý trả lời:** Đây là **account enumeration**. Cần phản hồi chung, không phân biệt tài khoản và kiểm tra cả HTTP status, thời gian, header và các hiệu ứng có thể quan sát.

### Tình huống B — Token được tạo bằng timestamp

Ứng dụng ghép `user_id` và timestamp rồi mã hóa Base64 làm reset token, vì “chuỗi nhìn rất ngẫu nhiên”.

**Câu hỏi:** Vì sao không an toàn?

**Gợi ý trả lời:** Base64 chỉ là encoding, không tạo entropy. Dữ liệu đoán được có thể bị tạo lại; token phải đến từ CSPRNG, chẳng hạn 32 byte ngẫu nhiên, và có TTL, phạm vi sử dụng cùng trạng thái một lần dùng.

### Tình huống C — Link đã bị email scanner dùng hết

Người dùng nhận email reset nhưng khi nhấp link thì thông báo “Đã sử dụng”. Log cho thấy một hệ thống quét mail đã mở link bằng GET trước đó.

**Câu hỏi:** Lỗi thiết kế nằm ở đâu?

**Gợi ý trả lời:** GET đã gây thay đổi trạng thái. Chỉ POST có token hợp lệ và mật khẩu mới mới được tiêu thụ token. Trang GET không nên tự đặt lại mật khẩu hoặc đánh dấu token đã dùng.

### Tình huống D — Hai yêu cầu cùng token

Hai trình duyệt gửi POST cùng token trong một khoảng thời gian rất ngắn. Cả hai cùng đọc được `used_at = NULL` trước khi một tiến trình cập nhật.

**Câu hỏi:** Làm sao chỉ một request thành công?

**Gợi ý trả lời:** Dùng transaction với row lock hoặc cập nhật có điều kiện nguyên tử. Re-check trạng thái token trong transaction, cập nhật hash và mark token-used cùng nhau, kiểm tra số dòng bị ảnh hưởng.

### Tình huống E — Lộ CSDL token

Đối thủ đọc được bảng password reset, trong đó lưu `SHA256(token_random_32_bytes)`, user ID và expiration, nhưng không có raw token.

**Câu hỏi:** Có thể dùng ngay digest để mở link không?

**Gợi ý trả lời:** Không nếu API yêu cầu token gốc và tự tính digest trước khi tra cứu, đồng thời token ngẫu nhiên đủ entropy. Digest của token không phải mật khẩu reset có thể dùng trực tiếp; đừng thiết kế API nhận raw digest thay token.

### Tình huống F — Reset xong vẫn bị truy cập

Người dùng đổi mật khẩu qua email reset, nhưng kẻ tấn công đang giữ refresh token cũ vẫn tiếp tục tạo access token mới.

**Câu hỏi:** Thiếu lớp bảo vệ nào?

**Gợi ý trả lời:** Chưa thu hồi phiên/refresh token hoặc hệ thống chưa kiểm tra session version/epoch. Reset phải gắn với chính sách vô hiệu hóa phiên, làm mới quyền truy cập và thông báo bảo mật phù hợp.

### Tình huống G — Dùng SHA-256 ở sai nơi

Nhóm phát triển lưu digest SHA-256 của reset token và quyết định dùng chính SHA-256 cho mật khẩu mới “để giảm độ trễ”.

**Câu hỏi:** Điều gì sai?

**Gợi ý trả lời:** Reset token do CSPRNG sinh với entropy cao nên SHA-256 digest phù hợp để lập chỉ mục xác minh. Mật khẩu do con người chọn thường có entropy thấp và cần password hashing như Argon2id với salt riêng, chi phí tính toán được benchmark.

## 16. Checklist trước khi phát hành password reset flow

1. **Phạm vi xác thực:** phân biệt đổi mật khẩu khi đã đăng nhập với reset bằng bằng chứng khôi phục; không tự tắt MFA.
2. **Không lộ account:** phản hồi chung khi gửi yêu cầu reset, kiểm thử cả timing, status và body.
3. **Chống abuse:** rate limiting, hạn chế email gửi lặp, queue và giám sát; không cho request reset trở thành công cụ spam.
4. **Token ngẫu nhiên mạnh:** CSPRNG, entropy đủ cao, opaque, gắn account và mục đích riêng.
5. **Lưu an toàn:** chỉ lưu digest token, metadata TTL/used/revoked; không lưu raw token trong DB/log.
6. **Giới hạn vòng đời:** token hết hạn ngắn, một lần dùng, chính sách vô hiệu hóa token cũ.
7. **Liên kết tin cậy:** URL HTTPS từ cấu hình cố định, không dùng Host header của request làm domain.
8. **Bảo vệ reset page:** không làm lộ token qua referrer, analytics, CDN logs hoặc redirect đến bên thứ ba.
9. **GET không thay đổi trạng thái:** chỉ POST xác nhận với mật khẩu mới mới được phép tiêu thụ token.
10. **Giao dịch nguyên tử:** kiểm tra token còn hạn/chưa dùng, cập nhật verifier và consume trong một transaction; chống race.
11. **Lưu mật khẩu đúng cách:** Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách, salt mới và cost phù hợp; không lưu SHA-256 của mật khẩu.
12. **Kiểm tra mật khẩu mới:** Unicode/UTF-8 nhất quán, byte limit hợp lý, blocklist mật khẩu bị lộ và không cắt ngầm.
13. **Quản lý phiên:** thu hồi các phiên và refresh token cũ theo policy; bảo đảm session version thực sự được enforce.
14. **Thông báo bảo mật:** gửi xác nhận sau reset không chứa token/mật khẩu, cung cấp kênh hỗ trợ chính thức.
15. **Xử lý lỗi an toàn:** phân biệt token không hợp lệ với lỗi CSDL/KDF/mail, không fail-open và không báo thành công sớm.
16. **Kiểm thử toàn diện:** token replay, hai request đồng thời, timeout, GET do email scanner, thay Host, reset với MFA và lộ dữ liệu trong log.

**Một password reset flow an toàn là chuỗi kiểm soát liên tục**, không chỉ là một liên kết email khó đoán. Hệ thống phải giảm rò rỉ danh tính khi gửi yêu cầu, phát token CSPRNG ngắn hạn và dùng một lần, bảo vệ token trên đường gửi, thực hiện đổi mật khẩu bằng transaction nguyên tử, tạo verifier mới bằng password hashing có salt và cost phù hợp, rồi thu hồi phiên cũ. Chính những bước này giúp người dùng khôi phục quyền truy cập mà không tạo ra một đường chiếm tài khoản yếu hơn cơ chế đăng nhập chính.
