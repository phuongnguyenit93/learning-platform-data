# Hành vi khôi phục tài khoản trong vòng đời mật khẩu

## 1. Khôi phục tài khoản là một phần của hệ thống xác thực

Người dùng có thể quên mật khẩu, mất thiết bị xác thực, không còn truy cập email hoặc phát hiện tài khoản bị chiếm. Một dịch vụ cần đường khôi phục hợp lý để người dùng chính đáng lấy lại quyền truy cập. Nhưng chính đường này cũng có thể trở thành **cách vượt qua cơ chế xác thực thông thường** nếu thiết kế quá dễ dãi.

Trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mật khẩu phải được lưu bằng password hashing chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và chi phí thích hợp. Hệ thống **không lưu và không thể gửi lại mật khẩu cũ** cho người dùng. Khi người dùng không còn nhớ mật khẩu, hành vi đúng là **xác minh quyền khôi phục rồi cho đặt mật khẩu mới**, không «giải mã hash».

Khôi phục tài khoản có ba trường hợp cần tách bạch:

| Tình huống | Người dùng còn gì? | Hành động điển hình |
| --- | --- | --- |
| **Đổi mật khẩu** | Đang đăng nhập và có thể xác minh lại danh tính | Kiểm tra mật khẩu hiện tại hoặc cơ chế xác thực mạnh tương đương, rồi đổi sang mật khẩu mới |
| **Quên mật khẩu / đặt lại mật khẩu** | Không nhớ mật khẩu nhưng còn kiểm soát kênh khôi phục đã xác minh, ví dụ hộp thư | Gửi liên kết/mã khôi phục giới hạn thời gian, kiểm tra chứng cứ rồi đặt mật khẩu mới |
| **Mất phương thức xác thực hoặc mất kênh khôi phục** | Có thể mất cả email, passkey, ứng dụng MFA hoặc mã dự phòng | Áp dụng quy trình khôi phục danh tính riêng, cân nhắc thời gian chờ và kiểm tra bổ sung theo rủi ro |

**Nguyên tắc thiết kế:** bằng chứng khôi phục phải đủ mạnh vì bất cứ ai vượt qua bước này đều có thể thay đổi thông tin đăng nhập của tài khoản. Cơ chế khôi phục không được vô hiệu hóa MFA hoặc kiểm tra danh tính chỉ vì người dùng nhấn «Quên mật khẩu».

## 2. Mô hình đe dọa của luồng khôi phục

Giả sử dịch vụ có email đã xác minh, cơ sở dữ liệu tài khoản và giao diện đăng nhập. Kẻ tấn công có thể gọi API công khai, gửi nhiều yêu cầu, kiểm tra phản hồi và tìm cách lấy token gửi đến người dùng.

| Mục tiêu của kẻ tấn công | Cách khai thác thường gặp | Phòng vệ cốt lõi |
| --- | --- | --- |
| Tìm email nào có tài khoản | So sánh thông báo lỗi, mã HTTP, thời gian phản hồi | Phản hồi chung, chính sách thời gian và giới hạn yêu cầu nhất quán |
| Làm phiền hoặc làm cạn tài nguyên | Gửi hàng nghìn email/SMS khôi phục | Rate limit theo IP/tài khoản/thiết bị, quota gửi và giám sát |
| Đoán mã đặt lại | Mã quá ngắn, token tuần tự hoặc sinh bằng random không an toàn | Token ngẫu nhiên đủ entropy, giới hạn thử, thời hạn ngắn |
| Chiếm token | Đọc email, log, URL, Referer, script hoặc trang của bên thứ ba | HTTPS, host cố định, loại bỏ log nhạy cảm, không nhúng tài nguyên bên thứ ba trên trang xử lý token |
| Dùng lại token | Đường dẫn hoạt động nhiều lần, token không bị thu hồi | Token một lần, ràng buộc mục đích, tiêu thụ nguyên tử |
| Thay đổi mật khẩu khi chưa đủ quyền | Lỗ hổng kiểm tra token, IDOR, race condition | Kiểm tra token phía máy chủ và cập nhật trong transaction |
| Lách MFA hoặc chiếm kênh khôi phục | Lấy email, SIM swap, lừa bộ phận hỗ trợ | Quy trình thu hồi/xác minh phương thức MFA riêng, cảnh báo và kiểm tra bổ sung |
| Chiếm phiên cũ sau khi mật khẩu đổi | Session/token hiện hữu không bị thu hồi | Chính sách vô hiệu hóa phiên, thu hồi refresh token, đánh giá rủi ro phiên |

**Ví dụ:** người dùng bật MFA bằng khóa bảo mật, nhưng chức năng quên mật khẩu chỉ cần một email rồi tự đăng nhập và tắt MFA. Khi hộp thư bị chiếm, kẻ tấn công có thể chiếm tài khoản dù chưa bao giờ vượt qua MFA. Vì thế **reset mật khẩu** và **khôi phục hoàn toàn quyền truy cập tài khoản có MFA** là hai quyết định bảo mật khác nhau.

## 3. Luồng quên mật khẩu an toàn ở góc nhìn người dùng

Một quy trình thường có các trạng thái sau:

```mermaid
flowchart TD
    A["Người dùng chọn Quên mật khẩu"] --> B["Nhập email hoặc định danh"]
    B --> C["Hệ thống trả thông báo chung"]
    C --> D{"Có tài khoản phù hợp và được phép gửi?"}
    D -->|Không| X["Kết thúc mà không tiết lộ sự tồn tại tài khoản"]
    D -->|Có| E["Tạo token một lần, gửi đến kênh đã xác minh"]
    E --> F["Người dùng mở liên kết khôi phục"]
    F --> G{"Token còn hạn, đúng mục đích, chưa dùng?"}
    G -->|Không| H["Thông báo liên kết không hợp lệ/hết hạn, mời yêu cầu lại"]
    G -->|Có| I["Nhập mật khẩu mới và xác nhận"]
    I --> J{"Đạt chính sách mật khẩu?"}
    J -->|Không| I
    J -->|Có| K["Hash mật khẩu mới, tiêu thụ token trong transaction"]
    K --> L["Xử lý phiên, gửi thông báo bảo mật"]
    L --> M["Yêu cầu đăng nhập lại theo chính sách"]
```

Điểm quan trọng của giao diện:

1. **Trước khi gửi email:** thông báo trung tính, ví dụ «Nếu thông tin trùng với tài khoản, chúng tôi sẽ gửi hướng dẫn khôi phục». Không hiển thị «Email này chưa đăng ký» trên API công khai.
2. **Trong email:** nêu rõ đây là yêu cầu đặt lại mật khẩu, thời điểm, thời hạn sử dụng, cách bỏ qua nếu không phải người dùng yêu cầu, và kênh hỗ trợ đáng tin cậy. Không bao giờ đưa mật khẩu mới hay mật khẩu cũ vào email.
3. **Trên trang đặt mật khẩu:** hiển thị yêu cầu mật khẩu dễ hiểu, cho phép trình quản lý mật khẩu điền/tạo mật khẩu dài và không buộc quy tắc thành phần phức tạp thiếu cơ sở.
4. **Sau khi thành công:** xác nhận thay đổi, thông báo qua kênh đã xác minh và hướng dẫn đăng nhập lại; không âm thầm biến reset mật khẩu thành quyền đăng nhập đầy đủ.
5. **Khi token sai hoặc hết hạn:** xử lý gọn, cho phép yêu cầu lại nhưng vẫn áp dụng giới hạn. Không hiển thị thông tin về chủ sở hữu tài khoản.

Với hệ thống nhạy cảm, có thể bổ sung xác minh rủi ro hoặc bước xác thực mạnh; không nên buộc người dùng tiếp tục dùng mật khẩu cũ mà họ đã quên.

## 4. Thiết kế reset token

Reset token là một **bearer secret**: người sở hữu token hợp lệ có khả năng thực hiện hành động khôi phục được phép. Vì vậy token phải được coi như một bằng chứng xác thực có thời hạn.

### Yêu cầu tối thiểu

- **Ngẫu nhiên mật mã:** sinh bằng CSPRNG, ví dụ 32 byte ngẫu nhiên (256 bit entropy); không dùng thời gian, email, ID hay `random` thông thường để xây token.
- **Không đoán được:** token không suy ra từ dữ liệu công khai hoặc token trước đó.
- **Một lần và ngắn hạn:** đặt giới hạn phù hợp rủi ro và trải nghiệm, ví dụ 15–30 phút cho liên kết email; đây là khoảng minh họa, phải điều chỉnh theo dịch vụ.
- **Ràng buộc:** server ghi rõ tài khoản, mục đích `password_reset`, thời điểm tạo/hết hạn, trạng thái sử dụng và phiên bản/đợt phát hành nếu cần.
- **Lưu dạng băm:** lưu bản băm token, không lưu token gốc trong database hay log. Khi kiểm tra, hash token người dùng cung cấp và đối chiếu với bản ghi.
- **Thu hồi:** khi phát hành token mới, có thể vô hiệu hóa các token reset cũ của cùng tài khoản; sau khi dùng thành công, không được dùng lại.

Một token ngẫu nhiên đủ dài **không giống mật khẩu do con người chọn**. Có thể dùng SHA-256 để lưu dấu vân tay của reset token có 256 bit entropy, bởi kẻ tấn công không có không gian ứng viên nhỏ, dễ đoán như mật khẩu người dùng. **Mật khẩu vẫn phải dùng Argon2id/scrypt/bcrypt/PBKDF2 với cấu hình đúng**, không dùng SHA-256 đơn thuần.

Ví dụ Python chỉ minh họa cách sinh và băm token:

```python
import hashlib
import secrets


def issue_reset_token() -> tuple[str, str]:
    # 32 byte do CSPRNG sinh; token dùng trong email chỉ được gửi một lần.
    raw_token = secrets.token_urlsafe(32)
    return raw_token, digest_reset_token(raw_token)


def digest_reset_token(raw_token: str) -> str:
    # Tiền tố tách mục đích để tránh dùng chung digest cho các loại token.
    payload = b"password-reset:v1:" + raw_token.encode("ascii")
    return hashlib.sha256(payload).hexdigest()
```

Trong cơ sở dữ liệu chỉ lưu `token_digest` kèm `user_id`, `purpose`, `expires_at` và `consumed_at`. Token gốc chỉ dùng để tạo liên kết gửi đến đúng email đã xác minh. Cấu trúc hoàn chỉnh có thể thêm `created_at`, `requested_ip` đã xử lý theo chính sách bảo vệ dữ liệu, và một khóa duy nhất trên `token_digest`.

### Bảo vệ token trong liên kết

Một liên kết minh họa:

```text
https://accounts.example.test/reset-password?token=<random-token>
```

Để tránh mất token qua hạ tầng web:

- Chỉ tạo liên kết từ **origin đã cấu hình cố định**; không ghép host từ header `Host`/`X-Forwarded-Host` chưa tin cậy, tránh host header poisoning.
- Chỉ phục vụ qua HTTPS; bảo vệ cookie/session liên quan bằng cấu hình thích hợp.
- Không ghi đầy đủ URL chứa token vào access log, analytics, error report, lịch sử sự kiện ứng dụng hoặc hệ thống giám sát.
- Trang nhận token đặt `Referrer-Policy: no-referrer`, không tải script/ảnh/analytics của bên thứ ba và không gửi token tới domain khác. Cân nhắc chuyển token từ URL vào trạng thái xử lý ngắn hạn rồi xóa khỏi thanh địa chỉ.
- Không chấp nhận tham số redirect tự do dẫn sang website do kẻ tấn công kiểm soát; tránh biến luồng khôi phục thành open redirect.
- Nếu hệ thống gửi mã ngắn thay vì liên kết có entropy cao, phải bổ sung giới hạn số lần nhập nghiêm ngặt, chống brute force và chính sách hết hạn; không áp dụng giả định bảo mật của token 256 bit cho mã sáu chữ số.

## 5. Các bước xử lý phía máy chủ

### 5.1. Yêu cầu gửi khôi phục

Endpoint minh họa `POST /auth/password-reset/request`:

1. Nhận định danh và chuẩn hóa theo chính sách tài khoản. Không dựa vào riêng dữ liệu người dùng cung cấp để chọn địa chỉ nhận email; chỉ gửi đến kênh **đã đăng ký và xác minh**.
2. Áp dụng quota theo IP, tài khoản, thiết bị hoặc dấu hiệu bất thường; giới hạn tổng số email gửi để tránh quấy rối và bảo vệ hạ tầng.
3. Nếu đủ điều kiện, tạo token, lưu **digest** của token, mục đích, tài khoản và hạn dùng. Gửi liên kết qua hàng đợi an toàn; xử lý lỗi gửi theo chính sách dịch vụ.
4. Trả về cùng một thông điệp chung đối với tài khoản tồn tại và không tồn tại. Thiết kế để sự khác biệt về mã HTTP, hình dạng payload và thời gian phản hồi không biến thành kênh liệt kê tài khoản.

Một phản hồi thích hợp:

```json
{
  "message": "Nếu tài khoản tồn tại và đủ điều kiện, hướng dẫn khôi phục sẽ được gửi."
}
```

Không để rate limit vô tình tiết lộ tài khoản nào có tồn tại, chẳng hạn chỉ trả lỗi 429 cho email hợp lệ hoặc chỉ tạo độ trễ lớn khi có tài khoản.

### 5.2. Kiểm tra token và đặt mật khẩu mới

Endpoint minh họa `POST /auth/password-reset/complete` nhận `token` và `new_password`. Tất cả kiểm tra phải diễn ra **phía server**, kể cả khi giao diện đã đánh dấu token hợp lệ trước đó.

```text
1. Kiểm tra định dạng token và chính sách mật khẩu mới.
2. Tính digest của token do người dùng gửi.
3. Bắt đầu transaction:
   a. Khóa bản ghi token ứng với digest.
   b. Xác minh purpose = password_reset, chưa tiêu thụ, chưa hết hạn.
   c. Xác định user_id từ bản ghi token, KHÔNG từ user_id phía client.
   d. Tính password_hash mới bằng thuật toán password hashing chuyên dụng.
   e. Cập nhật mật khẩu tài khoản và ghi thời điểm đổi.
   f. Đánh dấu token đã dùng / xóa token; vô hiệu hóa token reset còn lại.
   g. Ghi sự kiện bảo mật cần thiết để thu hồi phiên sau commit.
4. Commit transaction; thất bại ở bất kỳ bước nào phải rollback.
5. Thu hồi các phiên/refresh token theo chính sách và xác nhận trạng thái.
6. Gửi thông báo đổi mật khẩu qua kênh đã xác minh.
```

Việc **khóa và tiêu thụ token nguyên tử** ngăn hai yêu cầu đồng thời dùng cùng một token đặt hai mật khẩu khác nhau. Đối với hệ thống phân tán, cần bảo đảm cơ chế thu hồi phiên và phát sự kiện sau commit không mất sự kiện; có thể dùng transactional outbox hoặc cơ chế tin cậy tương đương.

Một phần mẫu Python cho hashing:

```python
from argon2 import PasswordHasher

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; cần benchmark trên hạ tầng thực tế
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password(new_password: str) -> str:
    # Tạo salt ngẫu nhiên mới và lưu tham số cùng hash.
    return password_hasher.hash(new_password)
```

Các tham số trên **chỉ là ví dụ để diễn giải**. Chọn cấu hình sau khi đo độ trễ, mức tiêu thụ RAM, tải đồng thời, độ dài mật khẩu được hỗ trợ và hướng dẫn bảo mật đang áp dụng. Tuyệt đối không tự tạo thuật toán băm mật khẩu hoặc lưu mật khẩu mới vào log.

### 5.3. Xử lý phiên và yếu tố xác thực khác

Đặt lại mật khẩu thường cần **thu hồi các phiên đang hoạt động**, tối thiểu các phiên đáng ngờ, và thu hồi refresh token để giảm nguy cơ kẻ tấn công còn giữ quyền truy cập. Tùy mô hình rủi ro, hệ thống có thể buộc đăng nhập lại trên mọi thiết bị và yêu cầu MFA.

Password reset **không tự động vô hiệu hóa hoặc thay đổi MFA/passkey**. Nếu người dùng không còn phương thức MFA, họ phải đi qua quy trình khôi phục MFA riêng với mức xác minh phù hợp. Không nên tự đăng nhập người dùng sau reset nếu như vậy làm bỏ qua MFA, ràng buộc thiết bị hoặc quy trình phát hành session thông thường.

## 6. Khôi phục kênh liên hệ và mất MFA

Khi người dùng mất hộp thư hoặc thiết bị MFA, câu hỏi bảo mật trở nên khó hơn: **hệ thống dựa vào chứng cứ nào để tin người đang yêu cầu khôi phục là chủ tài khoản?**

| Phương án | Lợi ích | Nguy cơ và lưu ý |
| --- | --- | --- |
| Email khôi phục đã xác minh trước đó | Quen thuộc, dễ dùng | Phụ thuộc bảo mật hộp thư; kẻ chiếm email có thể nhận liên kết reset |
| Mã khôi phục dùng một lần | Hoạt động ngay cả khi mất điện thoại/MFA | Phải phát sinh bằng CSPRNG, lưu an toàn, vô hiệu hóa sau khi dùng; hướng dẫn người dùng cất giữ ngoại tuyến |
| Phương thức MFA dự phòng đã đăng ký | Giảm khả năng bị khóa tài khoản | Quyền đăng ký hoặc gỡ bỏ MFA phải được bảo vệ; kiểm tra lại khi thêm thiết bị |
| Quy trình hỗ trợ có xác minh danh tính | Cần thiết cho một số trường hợp đặc biệt | Dễ bị social engineering; cần chính sách bằng chứng, giới hạn thẩm quyền, audit và cơ chế rà soát |
| Số điện thoại/SMS | Có thể là kênh dự phòng tại một số dịch vụ | Rủi ro SIM swap, chuyển số và lừa đảo; không phù hợp làm yếu tố duy nhất cho tình huống rủi ro cao |
| Câu hỏi bảo mật kiểu «tên thú cưng đầu tiên» | Dễ triển khai | Thông tin thường đoán hoặc tìm được trên mạng; **không nên dùng làm chứng cứ phục hồi độc lập** |

Các mã khôi phục dài, ngẫu nhiên, dùng một lần cần được bảo quản như secret. Với mã ngắn có không gian nhỏ, chỉ lưu hash nhanh sẽ không đủ ngăn dò đoán khi database bị lộ; cần lựa chọn thiết kế và giới hạn thử tương xứng. Không dùng một mã dự phòng cho vô hạn lần khôi phục.

Trong tài khoản giá trị cao (quản trị, tài chính, dữ liệu nhạy cảm), việc đổi email khôi phục, gỡ MFA hoặc thêm passkey mới có thể cần **xác thực mạnh bổ sung**, thời gian trì hoãn, cảnh báo qua kênh cũ, hoặc xét duyệt nhiều bước. Thời gian chờ một mình không chứng minh quyền sở hữu tài khoản; nó chỉ tạo cơ hội phát hiện và phản ứng.

### Trường hợp người dùng báo «tài khoản đã bị chiếm»

Nếu người dùng tin rằng kẻ tấn công đã chiếm email hoặc phiên đăng nhập, chỉ gửi link về email đó có thể vô tình **trao quyền khôi phục cho kẻ tấn công**. Luồng hỗ trợ nên có hướng dẫn khóa rủi ro, xác minh độc lập, thu hồi phiên liên quan, xem lại thay đổi email/MFA gần đây và cân nhắc các dấu hiệu chiếm quyền trước khi cho đổi phương thức khôi phục.

Khi thay email hoặc phương thức MFA, nên thông báo đến các kênh cũ còn tin cậy, tránh nội dung tiết lộ secret và có quy trình phản hồi khẩn cấp nếu thay đổi không được chủ tài khoản cho phép.

## 7. Phân biệt khôi phục, đổi mật khẩu và nâng cấp hash

Ba thao tác này đều có thể tạo `password_hash` mới, nhưng **điều kiện cấp phép khác nhau**:

| Hành động | Bằng chứng đầu vào | Cách cập nhật hash | Vấn đề cần kiểm tra |
| --- | --- | --- | --- |
| Đổi mật khẩu khi đăng nhập | Session hợp lệ và xác minh lại phù hợp, thường là mật khẩu hiện tại hoặc yếu tố mạnh khác | Hash mật khẩu mới bằng Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách | Chống CSRF, session bị đánh cắp, bước xác thực nhạy cảm |
| Quên mật khẩu | Token khôi phục một lần, còn hạn, phát đến kênh đã xác minh | Hash mật khẩu mới với salt riêng | Token không bị giả mạo, dùng lại, lộ hoặc truy cập chéo tài khoản |
| Nâng cấp hash | Người dùng đã xác minh thành công mật khẩu hiện tại | Rehash *chính mật khẩu vừa xác minh* bằng cấu hình mới | Không thể suy ra mật khẩu từ hash cũ để rehash hàng loạt |

Hash mới thay thế hash cũ; không giữ cả mật khẩu dạng rõ lẫn bản mã có thể giải mã để «phục vụ quên mật khẩu». Không khởi tạo lại mật khẩu về một chuỗi mặc định, không gửi «mật khẩu tạm» dùng chung cho nhiều người, và không cho bộ phận hỗ trợ xem hoặc đặt một mật khẩu cố định mà không có biện pháp ràng buộc an toàn.

Nếu sản phẩm dùng Argon2id, hàm kiểm tra khi đăng nhập sẽ xác minh theo tham số được lưu cùng hash cũ, rồi có thể tạo hash mới nếu cấu hình hiện tại mạnh hơn. Quá trình này độc lập với việc **khôi phục** tài khoản; không được tạo yêu cầu email reset chỉ vì hash cần nâng cấp.

## 8. Tính chất bảo mật cần kiểm tra

Đội phát triển và QA có thể dùng bảng sau khi thiết kế, thử nghiệm và rà soát luồng khôi phục:

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Yêu cầu khôi phục với email có và không có tài khoản | Nội dung và cấu trúc phản hồi trung tính, không tiết lộ sự tồn tại tài khoản |
| Gửi lặp rất nhiều yêu cầu trên một tài khoản/IP | Có giới hạn và giám sát; không thể tạo bão email/SMS |
| Token bị sửa một ký tự hoặc bị thay bằng chuỗi đoán được | Bị từ chối, không thay đổi mật khẩu |
| Token hết hạn, đã dùng hoặc bị thu hồi | Bị từ chối ngay cả khi liên kết còn mở trong trình duyệt |
| Hai yêu cầu đồng thời sử dụng cùng token | Tối đa một yêu cầu thành công, trạng thái mật khẩu nhất quán |
| Thay `user_id` trên request hoàn tất reset | Server lấy tài khoản từ token, không đổi nhầm tài khoản |
| Token xuất hiện trong Referer, log hoặc tài nguyên bên thứ ba | Không rò rỉ secret qua những kênh này |
| Mật khẩu mới không đạt chính sách, hoặc không thể hash | Không tiêu thụ token/không tạo trạng thái mật khẩu nửa chừng |
| Mật khẩu reset thành công khi có phiên cũ | Phiên và refresh token được xử lý theo chính sách đã công bố |
| Reset mật khẩu cho tài khoản bật MFA | Luồng đăng nhập vẫn yêu cầu MFA; không tự gỡ MFA |
| Kẻ tấn công đã có quyền đọc email khôi phục | Đánh giá kênh bị chiếm; đường hỗ trợ rủi ro cao có xác minh độc lập |
| Tài khoản dùng hash legacy | Reset tạo hash mới theo thuật toán/chính sách hiện tại, không lưu lại hash yếu |

### Quan sát vận hành

Các tín hiệu hữu ích: lượng yêu cầu reset theo thời gian/IP/tài khoản, tỷ lệ email gửi thành công, tỷ lệ token sai/hết hạn, số lần reset hoàn tất, đăng nhập bất thường sau reset và số vụ hỗ trợ liên quan mất MFA. Log nên dùng mã sự kiện và định danh giả danh hóa theo chính sách bảo vệ dữ liệu; **không log token thô, mật khẩu hoặc toàn bộ URL reset**. Cần cảnh báo khi số lượng reset tăng bất thường nhưng không công khai những tín hiệu có thể giúp liệt kê tài khoản.

## 9. Ví dụ phân tích thiết kế

Một nền tảng học tập có 30.000 người dùng. Một người báo quên mật khẩu; người này vẫn truy cập email nhưng đã mất điện thoại tạo mã MFA.

Đề xuất sai: gửi đường link email, cho đổi mật khẩu, đăng nhập ngay và tự động tắt MFA. Thiết kế này biến email thành phương thức duy nhất để vượt qua toàn bộ bảo vệ MFA. Nếu email bị chiếm, tài khoản học tập, thông tin cá nhân hoặc quyền quản trị của người dùng có thể bị mất.

Đề xuất phù hợp hơn:

1. Gửi liên kết reset ngẫu nhiên, một lần, ngắn hạn về email đã xác minh; yêu cầu vẫn phải qua rate limit và không lộ trạng thái tài khoản.
2. Cho đặt mật khẩu mới và lưu bằng password hashing phù hợp; tiêu thụ token nguyên tử, thu hồi/đánh giá các phiên theo chính sách và thông báo thay đổi.
3. Khi đăng nhập lại, **vẫn yêu cầu MFA**. Người dùng có thể dùng phương thức MFA dự phòng hoặc mã khôi phục chưa dùng.
4. Nếu mất toàn bộ MFA, chuyển sang luồng phục hồi MFA có xác minh riêng; việc email đã được sử dụng để reset mật khẩu không mặc nhiên cho phép gỡ MFA.
5. Nếu có dấu hiệu email hoặc tài khoản bị xâm nhập, kích hoạt luồng xử lý sự cố với xác minh độc lập và đánh giá thay đổi nhạy cảm gần đây.

### Câu hỏi tự kiểm tra

1. Vì sao backend chỉ được gửi liên kết khôi phục đến địa chỉ đã xác minh, thay vì địa chỉ bất kỳ người gọi API nhập vào?
2. Token reset ngẫu nhiên 256 bit và mật khẩu người dùng khác nhau thế nào về cách lưu hash?
3. Điều gì xảy ra nếu hai request cùng sử dụng một token reset chưa hết hạn mà backend không khóa/tiêu thụ nguyên tử?
4. Đổi mật khẩu thông qua email có đủ bằng chứng để gỡ MFA không? Vì sao?
5. Nếu access log ghi URL chứa token, nguy cơ là gì ngay cả khi database chỉ lưu digest?
6. Khi người dùng chỉ quên mật khẩu, tại sao hệ thống không cần truy xuất mật khẩu gốc từ hash?

**Ghi nhớ:** hành vi khôi phục tài khoản là một đường đi vào hệ thống xác thực, phải được bảo vệ nghiêm túc như đăng nhập. Token khôi phục cần khó đoán, có hạn, dùng một lần và không lộ; mật khẩu mới phải được hash chuyên dụng với salt và chi phí phù hợp; MFA, phiên và kênh hỗ trợ cần có chính sách độc lập, nhất quán theo mức rủi ro của tài khoản.

### Tài liệu tham khảo

- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — nguyên tắc trả lời trung tính, token khôi phục, thay đổi mật khẩu và phiên.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — thuật toán password hashing, salt và chi phí.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác thực lại và bảo vệ hành động nhạy cảm.
