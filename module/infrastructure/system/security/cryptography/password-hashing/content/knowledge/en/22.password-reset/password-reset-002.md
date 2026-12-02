# Reset token

**Reset token** là một giá trị bí mật, có thời hạn và phạm vi sử dụng hẹp, được cấp cho quy trình **đặt lại mật khẩu** khi người dùng không thể hoặc không muốn dùng mật khẩu hiện tại. Ai sở hữu một reset token **còn hiệu lực** thường có thể thực hiện một thao tác nhạy cảm: đặt **mật khẩu mới** cho tài khoản mà token đại diện. Vì vậy, reset token phải được bảo vệ như **credential tạm thời**, chứ không phải chỉ là một mã định danh hoặc tham số URL vô hại.

Bài học thuộc chương **Đặt lại mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là sinh, phát hành, lưu, phân phối, xác minh, tiêu thụ và thu hồi reset token một cách an toàn. Khi token được xác minh hợp lệ, mật khẩu mới phải được lưu bằng **password KDF** như Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt riêng và chi phí phù hợp; không lưu plaintext, không dùng mã hóa có thể giải mã thay password hashing. Cả bước cấp token lẫn bước đặt lại mật khẩu phải chống lạm dụng và không trở thành công cụ dò tài khoản.

> **Nguyên tắc cốt lõi:** reset token cần **khó đoán, gắn với một tài khoản và một mục đích, hết hạn, dùng một lần, chỉ được gửi qua kênh tin cậy và không bị lộ qua log/URL bên thứ ba**. Việc đổi mật khẩu và đánh dấu token đã dùng cần được điều phối nguyên tử để ngăn replay và race condition.

## 1. Reset token đại diện cho quyền gì?

Trong đăng nhập thông thường, người dùng chứng minh biết mật khẩu; server xác minh bằng password hash đã lưu. Trong đặt lại mật khẩu, người dùng **chưa cần chứng minh biết mật khẩu cũ**: họ được cấp một phương thức chứng minh khác, thường là khả năng truy cập một kênh khôi phục đã đăng ký và được xác minh trước đó.

```text
Đăng nhập thông thường:
  Mật khẩu ứng viên -> verify password KDF -> kiểm tra MFA/risk -> phiên

Quên mật khẩu:
  Yêu cầu reset -> chứng minh quyền qua kênh khôi phục
                 -> nhận reset token -> gửi token + mật khẩu mới
                 -> xác minh/tiêu thụ token -> lưu hash mật khẩu mới
```

Reset token là một dạng **bearer credential**: trong nhiều thiết kế, **ai trình được token hợp lệ** có thể bắt đầu hoặc hoàn tất thao tác đặt lại mật khẩu, trừ khi quy trình còn yêu cầu những bước xác minh bổ sung. Không nên gọi nó là “liên kết thông báo” không mang quyền; nó có thể trở thành chìa khóa chiếm quyền tài khoản.

### Phân biệt với những mã khác

| Giá trị | Mục đích | Có dùng để đặt lại mật khẩu không? |
| --- | --- | --- |
| **Reset token** | Ủy quyền thao tác đặt mật khẩu mới trong một quy trình khôi phục | **Có**, trong phạm vi quy trình và thời hạn |
| **Password hash** | Xác minh mật khẩu ứng viên mà không khôi phục plaintext | Không; hash không phải reset token |
| **Session cookie/refresh token** | Duy trì trạng thái đăng nhập sau khi xác thực | Không nên tự cho quyền reset nếu chưa có chính sách xác thực phù hợp |
| **Email verification token** | Xác minh quyền kiểm soát email | Không được dùng lẫn với token reset |
| **Mã MFA/OTP** | Chứng minh một yếu tố bổ sung, thường chỉ có thời hạn ngắn | Không mặc định thay thế được quy trình recovery |
| **API key** | Gọi API trong phạm vi quyền đã cấp | Không; một secret phục vụ mục đích khác |

**Tách mục đích** là yêu cầu quan trọng. Một token xác minh email không được chấp nhận bởi endpoint đặt lại mật khẩu chỉ vì cả hai đều là chuỗi ngẫu nhiên hoặc cùng tồn tại trong một bảng.

## 2. Mô hình đe dọa: token có thể bị đánh cắp ở đâu?

Hãy xét những tình huống sau:

1. **Đoán token:** kẻ tấn công thử nhiều giá trị cho một tài khoản, hoặc khai thác bộ sinh có entropy thấp.
2. **Đọc token từ database:** bảng reset lưu plaintext, bản backup hoặc log bị lộ.
3. **Đánh cắp email/SMS:** người ngoài có quyền truy cập hộp thư, thiết bị nhận SMS, đường chuyển tiếp hoặc tài khoản email bị chiếm.
4. **Rò qua trình duyệt và URL:** token xuất hiện trong lịch sử duyệt web, log proxy, analytics, `Referer`, ảnh chụp màn hình hoặc liên kết sang domain bên ngoài.
5. **Lạm dụng liên kết hoặc tạo nhiều yêu cầu:** bot yêu cầu reset liên tục nhằm quấy rối người dùng hoặc kiểm tra email nào có tài khoản.
6. **Replay:** token đã sử dụng hoặc đã hết hạn vẫn được server chấp nhận.
7. **Race condition:** hai request cùng token được xử lý đồng thời và cả hai đều thành công.
8. **Tấn công vào liên kết reset:** thay `Host` hoặc header proxy để email chứa URL dẫn tới domain của đối tượng tấn công (*reset link poisoning*).
9. **Lỗi xác thực mục đích:** token cho tài khoản A hoặc cho chức năng B bị dùng để sửa tài khoản khác.

Không biện pháp đơn lẻ nào xử lý hết các tình huống. **Entropy cao** chống đoán, **lưu digest** hạn chế hậu quả khi bảng token bị lộ, **TTL và one-time use** giới hạn thời gian/quyền, **HTTPS và chính sách không rò URL** giảm rủi ro phân phối, còn **kiểm soát lạm dụng và ghi nguyên tử** bảo vệ toàn bộ quy trình.

## 3. Vòng đời chuẩn của reset token

Một chu trình nên có các giai đoạn minh bạch:

```mermaid
flowchart TD
    A["Người dùng yêu cầu đặt lại mật khẩu"] --> B["Trả thông báo trung tính"]
    A --> C{"Tài khoản đủ điều kiện?"}
    C -->|Không| D["Không gửi token; không lộ sự tồn tại"]
    C -->|Có| E["Sinh token CSPRNG, tạo bản ghi digest, TTL, purpose"]
    E --> F["Gửi đường dẫn qua kênh khôi phục đã xác minh"]
    F --> G["Người dùng mở form reset qua HTTPS"]
    G --> H["POST token + mật khẩu mới"]
    H --> I{"Token hợp lệ, đúng purpose, chưa hết hạn/chưa dùng?"}
    I -->|Không| J["Từ chối an toàn; hướng dẫn yêu cầu token mới"]
    I -->|Có| K["Transaction: tiêu thụ token + thay password hash"]
    K --> L["Vô hiệu token khác / xử lý phiên theo chính sách"]
    L --> M["Gửi thông báo đổi mật khẩu không chứa bí mật"]
```

**Quan trọng:** không đánh dấu token đã dùng **chỉ vì trang reset được mở bằng GET**. Các dịch vụ quét liên kết trong email, hệ thống chống phishing hoặc trình duyệt có thể **prefetch** URL. Hành vi mở trang phải không tự đổi mật khẩu và không tiêu thụ token; bước thay đổi thực sự cần một hành động có chủ đích của người dùng, thường là **POST** sau khi nhập mật khẩu mới.

| Giai đoạn | Dữ liệu cần bảo vệ | Điều kiện thành công |
| --- | --- | --- |
| Yêu cầu reset | Identifier, tín hiệu chống lạm dụng | Không rò tài khoản tồn tại |
| Sinh token | Byte ngẫu nhiên từ CSPRNG | Token có entropy cao, không dự đoán được |
| Lưu token | Digest/token ID, account ID, purpose, thời hạn | Không phải lưu token plaintext trong database |
| Gửi token | Token gốc và URL tin cậy | Chỉ tới kênh khôi phục được phép |
| Đổi mật khẩu | Token gốc, mật khẩu mới | Token đủ điều kiện, thao tác nguyên tử |
| Hoàn tất | Password hash mới, phiên và các token còn lại | Không replay, có xử lý phiên và thông báo |

## 4. Sinh token: entropy và CSPRNG

Token an toàn không nên được tạo từ timestamp, số thứ tự, username, email, hash của email, `random.random()` hoặc một chuỗi UUID/giá trị PRNG mà ứng dụng **không đánh giá được entropy thực tế**. Nên dùng API của bộ sinh số ngẫu nhiên an toàn cho mật mã (**CSPRNG**) để lấy **nhiều byte ngẫu nhiên độc lập**.

Ví dụ Python:

```python
import secrets

raw_token = secrets.token_urlsafe(32)
# secrets lấy 32 byte ngẫu nhiên; kết quả là chuỗi Base64url
# thuận tiện để đưa vào URL (khoảng 43 ký tự).
```

**32 byte ngẫu nhiên** tương ứng **256 bit entropy** nếu nguồn sinh hoạt động đúng và dữ liệu thực sự đồng đều. Base64url chỉ là **cách biểu diễn**, không làm token bí mật hơn hoặc kém hơn so với số byte ngẫu nhiên ban đầu.

Giả sử có `q` lần đoán độc lập một token ngẫu nhiên đều trong không gian `2^b` giá trị, xác suất đoán trúng xấp xỉ:

\[
P(\text{đoán trúng}) \lesssim \frac{q}{2^b}
\]

với `q` nhỏ hơn rất nhiều `2^b`. Đây là ước lượng lý thuyết, không phải lý do bỏ qua rate limiting hoặc bảo vệ kênh nhận. Đối thủ thường tìm cách **đánh cắp token** thay vì thử không gian 256 bit.

### Token đủ ngẫu nhiên khác mật khẩu của người dùng

Mật khẩu do con người chọn thường có entropy thấp và cần KDF tính toán đắt như Argon2id, scrypt, bcrypt hoặc PBKDF2. Reset token **được sinh tự động từ CSPRNG** nên có thể có entropy rất cao. Sự khác biệt này quyết định cách **lưu giá trị kiểm tra token** ở phần tiếp theo.

## 5. Lưu token: vì sao có thể lưu SHA-256 của token ngẫu nhiên?

Không nên lưu token plaintext trong database cùng các bảng xác thực nếu có thể tránh. Một thiết kế phổ biến là lưu **digest một chiều**:

\[
d=\mathrm{SHA256}(\text{raw\_token})
\]

Khi người dùng gửi token, server tính lại digest và tìm bản ghi tương ứng. Kẻ tấn công chỉ đánh cắp bảng digest không được cung cấp trực tiếp **reset token gốc** để gửi tới endpoint.

Điều này **khác hoàn toàn** với việc lưu mật khẩu bằng `SHA256(password)`:

| Đầu vào | Mức độ khó đoán | Cách lưu phù hợp |
| --- | --- | --- |
| Mật khẩu do người dùng chọn | Có thể yếu, phổ biến, tái sử dụng | **Password KDF có salt và cost** (ưu tiên Argon2id khi phù hợp) |
| Reset token ngẫu nhiên từ 32 byte CSPRNG | Không gian khoảng `2^256` nếu sinh đúng | **Digest mã hóa một chiều** như SHA-256 có thể phù hợp |

Với token entropy cao, việc thử hết không gian giá trị không khả thi chỉ vì SHA-256 là hàm băm nhanh. Với mật khẩu yếu, tính nhanh là **vấn đề nghiêm trọng**, vì kẻ tấn công có thể ưu tiên thử các chuỗi phổ biến.

### Trường dữ liệu tối thiểu gợi ý

```text
password_reset_tokens
---------------------
id                 # Định danh nội bộ không phải quyền reset
user_id            # Tài khoản đích do server chọn khi phát hành
token_digest       # SHA-256 hoặc HMAC của token ngẫu nhiên
purpose            # password_reset
created_at_utc
expires_at_utc
consumed_at_utc    # NULL nếu chưa dùng
revoked_at_utc     # NULL nếu chưa thu hồi
credential_version # Tùy thiết kế; ràng buộc trạng thái mật khẩu
```

**Lưu ý:** bảng này chỉ minh họa mô hình dữ liệu. Có thể dùng digest SHA-256 lưu dưới dạng `bytes` 32 byte hoặc chuỗi hex dài 64 ký tự. Không được nhầm **ID bản ghi** hoặc `user_id` với token bí mật. Token cần được lưu theo cách có thể truy vấn hiệu quả và được xử lý an toàn khi có nhiều request đồng thời.

### Có cần salt hoặc pepper cho reset token?

- Một token ngẫu nhiên đủ mạnh **không cần salt riêng để chống từ điển mật khẩu**, vì nó không đến từ không gian lựa chọn dễ đoán của con người. Dùng salt/HMAC tùy thiết kế cũng được, nhưng phải lưu đủ metadata và không làm hỏng khả năng lookup.
- Có thể dùng **HMAC-SHA-256 với một secret phía máy chủ** để tính giá trị lưu, bổ sung yêu cầu biết secret khi đối chiếu; lúc đó cần quản lý khóa, phiên bản khóa và kế hoạch xoay. Không phải mọi hệ thống bắt buộc làm vậy nếu reset token đã đủ ngẫu nhiên.
- Digest không thay thế giới hạn thời hạn, một lần sử dụng hay bảo vệ email/URL. Nếu **token gốc đã lộ**, kẻ tấn công có thể dùng nó dù database chỉ lưu digest.

## 6. Ràng buộc token với tài khoản, mục đích và thời hạn

Một reset token không nên là “quyền chung” cho mọi chức năng. Record cần gắn với:

- **Tài khoản đích** (`user_id`) được xác định ở thời điểm **phát hành**; không tin `user_id` hay email do client gửi trong bước đổi mật khẩu để chọn một tài khoản khác.
- **Mục đích** `password_reset`; token xác minh email, mời người dùng hoặc duy trì phiên không được chấp nhận tại endpoint reset.
- **Thời điểm phát hành và hết hạn**, kiểm tra theo **đồng hồ phía máy chủ**.
- **Trạng thái chưa dùng/chưa thu hồi**; token đã dùng phải bị từ chối kể cả nếu TTL chưa hết.
- **Phiên bản thông tin xác thực** hoặc ngữ cảnh liên quan nếu muốn tự hủy token cũ sau khi đổi mật khẩu, email khôi phục hoặc trạng thái tài khoản.

### TTL là bao nhiêu?

Reset token cần **thời hạn ngắn có thể sử dụng được**, ví dụ một khoảng tính bằng **vài chục phút** đối với nhiều ứng dụng web. Con số cụ thể phải dựa trên rủi ro, độ trễ kênh gửi email/SMS và chính sách hỗ trợ người dùng; không có một TTL đúng cho mọi hệ thống.

**Không chọn TTL vài tháng hoặc không bao giờ hết hạn.** Càng để lâu, người nhặt được email, bản sao URL hay log chứa token càng có nhiều thời gian sử dụng. Đối với hệ thống rủi ro cao, thời hạn và yêu cầu xác thực bổ sung có thể cần chặt hơn.

So sánh `expires_at_utc` với thời điểm hiện tại do server tin cậy cung cấp tại **thời điểm tiêu thụ**. Không chấp nhận thời gian từ client và không dùng múi giờ hiển thị của người dùng làm nguồn quyết định hiệu lực.

### Cấp lại token có hủy token cũ không?

Một chính sách thường dùng là **thu hồi các token reset chưa dùng trước đó** khi phát hành token mới cho cùng tài khoản/mục đích, giảm số liên kết cùng mang quyền reset. Tuy nhiên, cần cân nhắc việc bot spam reset để làm người dùng liên tục nhận liên kết đã mất hiệu lực. Chính sách cấp lại nên kết hợp **cooldown, rate limit, giới hạn số token hoạt động và thông báo chung**.

Sau khi một mật khẩu được đổi thành công, nên **vô hiệu hóa các reset token còn lại** của tài khoản và xem xét ràng buộc `credential_version` để ngăn token cũ tiếp tục thay mật khẩu mới.

## 7. One-time use phải được bảo đảm bằng thao tác nguyên tử

**“Dùng một lần” là yêu cầu ở phía server**, không phải việc xóa token khỏi giao diện sau khi redirect. Nếu hai request dùng cùng token tới gần như đồng thời, code kiểu sau có thể bị race:

```python
# PSEUDOCODE SAI VỀ TÍNH NGUYÊN TỬ
record = db.find_reset_token(digest)
if record is not None and record.consumed_at is None:
    update_password(record.user_id, new_password)
    record.consumed_at = now()
    db.save(record)
```

Hai request có thể cùng đọc `consumed_at = NULL` trước khi request nào lưu thay đổi, rồi cả hai đặt mật khẩu. Thậm chí yêu cầu đến sau có thể **ghi đè mật khẩu mới** của yêu cầu đến trước.

### Thiết kế transaction có điều kiện

Một phương án là sử dụng **transaction và thao tác cập nhật có điều kiện** trên bản ghi token:

```sql
-- MINH HỌA, không phải SQL có thể chạy trên mọi hệ CSDL.
BEGIN;

UPDATE password_reset_tokens
SET consumed_at_utc = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND consumed_at_utc IS NULL
  AND revoked_at_utc IS NULL
  AND expires_at_utc > CURRENT_TIMESTAMP
RETURNING user_id;

-- Chỉ tiếp tục khi đúng MỘT record được cập nhật.
-- Password hash mới phải được tạo từ mật khẩu người dùng vừa đặt,
-- với salt mới và tham số chính sách hiện hành.
UPDATE users
SET password_hash = :new_encoded_password_hash,
    credential_version = credential_version + 1
WHERE id = :returned_user_id;

-- Vô hiệu các reset token chưa dùng còn lại của tài khoản này.
UPDATE password_reset_tokens
SET revoked_at_utc = CURRENT_TIMESTAMP
WHERE user_id = :returned_user_id
  AND purpose = 'password_reset'
  AND consumed_at_utc IS NULL
  AND revoked_at_utc IS NULL;

COMMIT;
```

**Các điều kiện bắt buộc ngoài đoạn SQL minh họa:**

1. Nếu không cập nhật được đúng **một token đủ điều kiện**, **ROLLBACK** và từ chối. Không sửa mật khẩu.
2. Nếu cập nhật user thất bại, **ROLLBACK toàn bộ** để tránh token bị tiêu thụ nhưng mật khẩu chưa đổi, hoặc ngược lại.
3. Cần khóa/điều kiện/thiết kế cô lập transaction phù hợp hệ cơ sở dữ liệu để **hai request không cùng thắng**. Cần kiểm thử request đồng thời thực tế.
4. Mật khẩu mới phải được **kiểm tra chính sách và hash bằng KDF** trước khi ghi; xử lý lỗi tài nguyên sao cho không tạo cập nhật dở dang. Thông thường có thể tính KDF trước transaction để tránh giữ lock dài, rồi dùng transaction ngắn có điều kiện để quyết định ai được ghi.
5. Nếu password state có thể được thay đổi đồng thời bằng **đổi mật khẩu từ phiên hiện tại**, nên kiểm tra `credential_version` hoặc cơ chế khóa thích hợp, tránh một token phát hành trước ghi đè cập nhật mới hơn.
6. Gửi email thông báo và thao tác hậu kỳ nên dùng **outbox/event sau commit** hoặc cơ chế nhất quán; không phụ thuộc sự thành công của SMTP để quyết định commit giao dịch mật khẩu.

**Không dùng GET để tiêu thụ token**. Thao tác đổi mật khẩu nên là một yêu cầu có chủ đích, ví dụ POST chứa token và mật khẩu mới, với chính sách CSRF/Origin phù hợp phương thức quản lý cookie của ứng dụng.

## 8. Gửi token qua kênh khôi phục mà không làm lộ thêm

Email chứa liên kết reset là phương án phổ biến:

```text
https://accounts.example.test/reset-password?token=<opaque-secret>
```

`<opaque-secret>` là placeholder, không phải token thật. **Domain và đường dẫn phải lấy từ cấu hình phía server đã được kiểm soát**, không suy từ một `Host` hoặc `X-Forwarded-Host` tùy ý của request.

### Các biện pháp quan trọng khi gửi liên kết

- **Chỉ gửi tới kênh khôi phục đã đăng ký và được xác minh**, không dùng email mới do người yêu cầu nhập tại bước reset để nhận token cho tài khoản của người khác.
- **HTTPS/TLS** xuyên suốt; dùng domain chuẩn, không tạo liên kết bằng địa chỉ client gửi. Cân nhắc HSTS và cấu hình proxy/reverse proxy đúng.
- **Không cho tham số `next`/`redirect` chuyển token sang domain tùy ý**; các redirect cần allowlist hoặc loại bỏ.
- **Không gửi token trong subject email**, analytics hoặc URL theo dõi bên thứ ba. Nếu bên gửi email hoặc dịch vụ queue phải nhận token để phân phối, quyền truy cập, lưu giữ và log phải được kiểm soát như đang xử lý secret.
- Liên kết nên dẫn tới một trang/reset flow chính thức; giao diện phải làm rõ yêu cầu xuất phát từ người dùng và không gửi lại mật khẩu cũ.
- Khi dùng SMS, phải đánh giá rủi ro **SIM swap, chuyển hướng SMS, thiết bị dùng chung và đánh cắp mã**. SMS không tự mặc định mạnh hơn email.

### Rủi ro “reset link poisoning”

Nếu server tạo URL từ header `Host` của request, một kẻ tấn công có thể cố khiến email của nạn nhân chứa:

```text
https://attacker-controlled.example/reset-password?token=<secret>
```

Khi người dùng bấm liên kết, token bị chuyển tới domain không tin cậy. Do đó, **origin công khai phải cấu hình cứng theo môi trường** hoặc được chọn từ allowlist tin cậy, có kiểm soát đúng các header proxy. Không “sửa lỗi” bằng cách thêm một redirect cuối cùng về domain thật nếu token đã đi qua domain bên ngoài.

## 9. Trình duyệt, URL và các đường rò token

Đặt token trong query string có tính thực dụng nhưng mang theo nhiều rủi ro:

| Nơi có thể thấy URL | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **Access log của web server/reverse proxy** | Ghi đầy đủ `?token=...` | Redact query nhạy cảm, không ghi URL nguyên bản |
| **Referrer khi tải tài nguyên hoặc mở link ngoài** | Token có thể theo header `Referer` | `Referrer-Policy: no-referrer`, không tải bên thứ ba trên trang reset |
| **Analytics/tracking/pixel/chat widget** | URL có token đi vào dịch vụ ngoài | Tắt script/tài nguyên không cần thiết tại trang reset |
| **Lịch sử trình duyệt, clipboard, ảnh chụp màn hình** | Token nằm trong nơi người dùng hoặc phần mềm khác đọc được | TTL ngắn, one-time, hạn chế hiển thị lại, xử lý URL sau khi nhận token |
| **Công cụ báo lỗi và APM** | Request URL, body hoặc token bị log | Lọc secret ở server, proxy, client telemetry và crash report |
| **Email security scanner/prefetch** | Link có thể bị mở tự động | GET không tiêu thụ token, POST sau hành động có chủ đích |
| **Redirect sang domain khác** | Token có thể bị chuyển tới bên thứ ba | Không tạo open redirect, hạn chế đích chuyển trang |

### Chính sách trang reset

Trang đặt lại mật khẩu nên dùng:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; ...
```

Đây là **khung minh họa**, không phải CSP hoàn chỉnh. Chính sách CSP cần được điều chỉnh cho ứng dụng và tránh tải script ngoài không cần thiết tại trang xử lý token. `Cache-Control: no-store` giảm rủi ro lưu nội dung nhạy cảm trong cache được kiểm soát bởi trình duyệt/proxy, nhưng không thay thế việc bảo vệ log hay lịch sử URL.

Một thiết kế có thể **nhận token từ URL rồi chuyển sang trạng thái tạm trong ứng dụng**, xóa token khỏi thanh địa chỉ bằng cơ chế phù hợp và gửi token tới server trong POST chỉ tới origin tin cậy. Việc giữ token trong bộ nhớ trình duyệt hoặc cookie cũng có đánh đổi và cần chống XSS/CSRF; không có cách nào vừa lưu token ở nơi client đọc được lại bảo đảm không thể bị mã độc cùng origin lấy.

**Không có giả định “token trong URL fragment là tuyệt đối an toàn”.** Fragment không được gửi tự động trong HTTP request, nhưng JavaScript trên trang vẫn có thể đọc nó; nếu trang chứa XSS hoặc script bên thứ ba, token vẫn có thể lộ. Chọn cơ chế phù hợp kiến trúc và kiểm thử.

## 10. Yêu cầu reset không được tiết lộ tài khoản tồn tại

Endpoint `POST /forgot-password` là nơi dễ bị **account enumeration**. Không nên trả:

```text
email chưa tồn tại -> "Không tìm thấy tài khoản"
email có tài khoản -> "Đã gửi email đặt lại mật khẩu"
```

Thay vào đó, với yêu cầu định dạng hợp lệ, trả **thông báo trung tính**:

> “Nếu thông tin khớp với một tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu qua kênh đã đăng ký.”

Thông báo và mã phản hồi của các trường hợp **có/không có tài khoản** nên được thiết kế tương đương, không thêm các trường như `user_exists` hoặc `email_sent` vào JSON công khai. Hệ thống chỉ gửi thông báo thật khi có tài khoản đủ điều kiện.

### Kiểm soát các kênh rò khác

- **HTTP status/header/redirect:** không dùng `404` cho email không tồn tại và `200` cho email có thật nếu mục tiêu là giấu sự tồn tại.
- **Timing:** xử lý đồng bộ gửi email cho tài khoản có thật nhưng trả ngay với tài khoản không có có thể tạo chênh lệch. Có thể sử dụng cơ chế queue và đo tải; không tuyên bố mọi request hoàn toàn constant-time.
- **Rate limit:** áp dụng theo nhiều tín hiệu (identifier được chuẩn hóa, địa chỉ mạng, tốc độ yêu cầu, hành vi) mà không tạo oracle dựa riêng vào tài khoản có thật.
- **Quấy rối:** giới hạn số email/SMS reset được gửi, có cooldown và cơ chế báo lạm dụng; không để kẻ khác spam nạn nhân.
- **Đăng ký/SSO/khôi phục khác:** những endpoint khác cũng có thể tiết lộ tồn tại tài khoản. Phải xem xét toàn bộ vòng đời, không chỉ một câu ở trang quên mật khẩu.

Một phản hồi **`429 Too Many Requests`** có thể hợp lý khi bị giới hạn tốc độ, nhưng điều kiện kích hoạt 429 cần không tự tạo dấu hiệu rằng một identifier có tài khoản. Lỗi backend như `503 Service Unavailable` có thể được phân biệt với lỗi xác thực, miễn không tiết lộ dữ liệu nội bộ hoặc trạng thái của một tài khoản cụ thể.

## 11. Xác minh và tiêu thụ token: không dùng dữ liệu client làm nguồn tin cậy

Khi nhận yêu cầu đặt lại mật khẩu, server cần kiểm tra ít nhất:

1. **Phương thức/định dạng:** POST tới endpoint chính thức, token có ký tự/độ dài phù hợp, mật khẩu mới tuân thủ giới hạn đầu vào.
2. **Digest của token:** tính bằng sơ đồ đã chọn, không để client tự gửi digest hoặc thay phiên bản thuật toán.
3. **Tra cứu record:** token tồn tại, đúng mục đích, gắn account ID phía server.
4. **Hạn và trạng thái:** chưa hết hạn theo đồng hồ server, chưa tiêu thụ, chưa thu hồi, credential version còn hợp lệ nếu dùng.
5. **Chính sách tài khoản:** tài khoản vẫn được phép khôi phục bằng quy trình này; có thể yêu cầu đánh giá rủi ro hoặc bằng chứng bổ sung.
6. **Mật khẩu mới:** đạt chính sách về độ dài, kiểm tra mật khẩu phổ biến/bị lộ khi phù hợp, xử lý Unicode/byte nhất quán, không log.
7. **Ghi nguyên tử:** cập nhật password hash bằng KDF/salt mới và tiêu thụ token, vô hiệu các token reset liên quan.
8. **Hậu xử lý:** thu hồi hoặc đánh giá lại phiên, gửi thông báo bảo mật, lưu audit event an toàn.

Không tin email, `user_id`, `account_id` hay `purpose` trong body request như bằng chứng được phép đổi mật khẩu. Nếu client gửi thêm thông tin để hỗ trợ giao diện, server vẫn phải **lấy tài khoản đích từ bản ghi token đã được xác minh**.

### Lỗi token nên phản hồi thế nào?

Đối với token không tồn tại, sai, hết hạn hoặc đã dùng, có thể trả:

> “Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu liên kết mới.”

Thông báo này không phân biệt token **đã từng hợp lệ**, **thuộc tài khoản nào** hay **đã được sử dụng vào thời điểm nào**. Mã lỗi nội bộ có thể phân loại sự cố để giám sát, nhưng không gửi secret hoặc chi tiết trạng thái sang frontend.

## 12. Thực hành Python: sinh token và lưu digest

Ví dụ sau chỉ minh họa **các primitive** của một reset token ngẫu nhiên. Nó không thay thế database, email delivery hay quy trình transaction.

```python
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

TOKEN_RANDOM_BYTES = 32
TOKEN_TTL = timedelta(minutes=20)  # Giá trị minh họa.
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def create_reset_token():
    raw_token = secrets.token_urlsafe(TOKEN_RANDOM_BYTES)
    # 32 byte thành 43 ký tự Base64url không padding.
    assert TOKEN_PATTERN.fullmatch(raw_token) is not None
    digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    now = datetime.now(timezone.utc)

    return {
        "raw_token_for_delivery": raw_token,  # Chỉ dùng để gửi.
        "token_digest_for_database": digest,  # Lưu ở DB.
        "purpose": "password_reset",
        "created_at": now,
        "expires_at": now + TOKEN_TTL,
    }


def digest_presented_token(presented_token: str):
    # Từ chối dữ liệu có định dạng sai trước khi truy vấn DB.
    if not isinstance(presented_token, str):
        return None
    if TOKEN_PATTERN.fullmatch(presented_token) is None:
        return None
    return hashlib.sha256(presented_token.encode("ascii")).digest()


issued = create_reset_token()
assert digest_presented_token(
    issued["raw_token_for_delivery"]
) == issued["token_digest_for_database"]
```

### Giải thích và giới hạn

- `secrets.token_urlsafe(32)` sinh token từ **32 byte CSPRNG**, không phải 32 ký tự ngẫu nhiên yếu.
- `SHA-256` ở đây dùng để lưu **digest của token ngẫu nhiên entropy cao**. **Không dùng `SHA256(password)` để lưu mật khẩu người dùng.**
- `TOKEN_TTL` là thời hạn **minh họa**. Cần chọn theo chính sách, kiểm tra bằng thời gian phía server và bảo vệ trước email đến muộn.
- Chuỗi Base64url 43 ký tự là đặc điểm của cách phát hành này, **không bắt buộc mọi giao thức reset token**. Nếu đổi định dạng, phải cập nhật cả generator lẫn validator.
- Không trả `raw_token_for_delivery` trong API công khai, không ghi ra database, log, telemetry hoặc bản dump để debug. Nó chỉ được truyền trong quy trình phân phối tin cậy.
- Dùng `assert` để minh họa quan hệ trong bài, không coi nó là kiểm soát lỗi production; Python có thể bỏ assert khi chạy chế độ tối ưu.

## 13. Thực hành kiến trúc: đổi mật khẩu an toàn với token một lần

Phần xử lý dưới đây là **pseudocode**, tập trung vào thứ tự kiểm tra và tính nguyên tử:

```python
def reset_password(presented_token, new_password, request):
    # 1. Kiểm tra định dạng và giới hạn request công khai.
    token_digest = digest_presented_token(presented_token)
    if token_digest is None:
        return generic_invalid_or_expired_token()

    if not password_policy.valid(new_password):
        return password_policy.public_validation_error()

    if not abuse_controls.allow_reset_attempt(request):
        return public_retry_later()

    # 2. Tính hash của MẬT KHẨU MỚI bằng Argon2id/salt mới.
    # Việc tính KDF trước transaction giúp tránh giữ lock dài.
    new_encoded_hash = current_password_hasher.hash(new_password)

    # 3. Transaction DB: chỉ một lần dùng token có thể thắng.
    with database.transaction() as tx:
        matched = tx.consume_reset_token_if_eligible(
            digest=token_digest,
            purpose="password_reset",
            not_expired_at=tx.database_now(),
            require_unconsumed=True,
            require_unrevoked=True,
        )
        if matched is None:
            tx.rollback()
            return generic_invalid_or_expired_token()

        # User ID lấy từ record token, KHÔNG từ client.
        updated = tx.replace_password_if_version_matches(
            user_id=matched.user_id,
            expected_version=matched.credential_version,
            new_encoded_hash=new_encoded_hash,
        )
        if not updated:
            # Có thể đã có một lần đổi mật khẩu đồng thời.
            tx.rollback()  # Hoàn tác cả việc đánh dấu token đã dùng.
            return generic_invalid_or_expired_token()

        tx.revoke_other_reset_tokens(user_id=matched.user_id)
        tx.record_password_reset_event(user_id=matched.user_id)
        tx.commit()

    # 4. Sau commit: quản lý phiên và gửi cảnh báo bằng cơ chế đáng tin.
    security_events.handle_password_reset(matched.user_id)
    return public_password_reset_success()
```

Các hàm `consume_reset_token_if_eligible`, `replace_password_if_version_matches` và `security_events` là **giao diện giả định**, không phải API có sẵn từ Python hay một thư viện mật mã. Triển khai thật cần **kiểm tra số row được cập nhật**, rollback khi version mismatch, xử lý deadlock/retry có kiểm soát, transaction isolation và tính nhất quán của thông báo/thu hồi phiên. Nếu database và kho session là **hai hệ thống riêng**, không thể chỉ dùng một transaction SQL để bảo đảm chúng cùng commit; cần outbox, idempotent consumer hoặc cơ chế phối hợp phù hợp.

### Token dùng một lần không nhất thiết phải có trong memory server

Token thường có thể được xác minh theo **digest lưu trong database**; không cần giữ một map toàn bộ raw token trong RAM. Khi tiêu thụ, server dùng trạng thái của bản ghi để quyết định, không tin trạng thái “đã dùng” từ browser. Nếu phát hành token bằng JWT thay vì opaque token, vẫn phải giải quyết **thu hồi và một lần sử dụng** bằng trạng thái server (xem phần sau).

## 14. Đặt mật khẩu mới: password KDF và salt riêng

Sau khi token hợp lệ, **mật khẩu mới** phải được dẫn xuất bằng password KDF được cấu hình phù hợp, không lưu plaintext và không mã hóa theo cách có thể giải mã để so khớp sau này.

| Thuật toán | Vai trò khi lưu mật khẩu mới | Ghi chú |
| --- | --- | --- |
| **Argon2id** | KDF memory-hard, có `memory_cost`, `time_cost`, `parallelism` | Thường ưu tiên cho hệ thống mới khi hạ tầng/thư viện cho phép; benchmark RAM/CPU đồng thời |
| **scrypt** | KDF có chi phí bộ nhớ theo `N, r, p` | Cần chọn tham số phù hợp và hạn chế tài nguyên |
| **bcrypt** | KDF với salt riêng và hệ số `cost` | Nhiều triển khai có giới hạn **72 byte** mật khẩu; thận trọng với legacy truncation |
| **PBKDF2** | Lặp HMAC/PRF theo `iterations` | Phù hợp khi có yêu cầu tương thích/tuân thủ; không memory-hard như Argon2id |

**Salt cho password hash** khác hoàn toàn với **reset token**:

- Salt là một đầu vào ngẫu nhiên, **không bí mật**, riêng cho **mỗi password hash**.
- Reset token là một **bí mật tạm thời**, dùng để ủy quyền một thao tác khôi phục.
- Khi người dùng đặt lại mật khẩu, tạo **salt mới** và **hash mới**. Không dùng reset token làm salt, không lưu reset token cùng password hash và không lấy mật khẩu mới làm token.
- Nếu có **pepper**, quản lý nó như secret phía máy chủ và chỉ sử dụng theo sơ đồ đã được đánh giá. Reset token không phải pepper.

Lỗi thường gặp là “nâng cấp” mật khẩu bằng `SHA256(new_password)` vì token đã xác thực quyền đổi mật khẩu. Token chỉ chứng minh **quyền thay đổi** trong quy trình; password hash vẫn phải bảo vệ mật khẩu **sau khi database bị lộ**. Mật khẩu mới yếu hoặc tái sử dụng vẫn có rủi ro, nên nên hỗ trợ password manager/passphrase dài, kiểm tra mật khẩu phổ biến/bị lộ và cung cấp MFA/passkey phù hợp.

### Nếu đặt lại mật khẩu đồng thời với đăng nhập hoặc đổi mật khẩu?

Ứng dụng nên có **credential version**, cập nhật có điều kiện hoặc khóa phù hợp để xử lý:

- Token cũ cấp **trước** lần đổi mật khẩu gần nhất.
- Hai tab reset cố dùng **cùng token**.
- Người dùng đổi mật khẩu từ một phiên đang đăng nhập, trong lúc một token reset cũ còn tồn tại.
- Yêu cầu rehash vì chính sách Argon2id thay đổi chạy đồng thời với reset.

Không để một thao tác rehash từ phiên cũ ghi đè **password hash vừa được reset**, và không để token cũ dùng lại để sửa mật khẩu sau khi phiên bản credential thay đổi.

## 15. Sau khi reset: phiên, MFA và thông báo bảo mật

Đổi password hash là bước quan trọng nhưng chưa chắc kết thúc xử lý bảo mật. Cần xác định chính sách cho:

1. **Phiên đang hoạt động:** nên cân nhắc **thu hồi các session/refresh token cũ** hoặc bắt buộc xác thực lại, đặc biệt khi reset bắt nguồn từ nghi ngờ tài khoản bị chiếm. Nếu hệ thống có session phân tán, phải đồng bộ trạng thái thu hồi.
2. **Reset token còn lại:** vô hiệu hóa các liên kết reset chưa dùng khác của cùng tài khoản.
3. **MFA/passkey:** reset mật khẩu **không nên tự xóa MFA/passkey**. Quy trình khôi phục mất MFA cần cơ chế riêng có xác minh phù hợp, tránh cho reset token trở thành đường bỏ qua yếu tố thứ hai.
4. **Thông báo sau thay đổi:** gửi email hoặc thông báo an toàn “Mật khẩu đã được đặt lại” đến kênh tin cậy; **không chứa mật khẩu mới, reset token hoặc toàn bộ session token**.
5. **Không tự đăng nhập vô điều kiện:** một số sản phẩm yêu cầu người dùng đăng nhập lại sau reset để đánh giá MFA, vị trí, thiết bị và phiên. Nếu có chính sách tự đăng nhập sau reset, phải xác định rõ đó là một **sự kiện xác thực** và kiểm tra rủi ro tương ứng.
6. **Giám sát và ứng phó:** ghi audit về thành công/thất bại, các token bị từ chối, tốc độ yêu cầu bất thường, nhưng không ghi raw token hoặc password.

Khi email khôi phục đã bị chiếm, token gửi qua email có thể không còn là bằng chứng đáng tin cậy. Trường hợp này có thể cần bước bảo vệ khác, xác minh hỗ trợ hoặc khôi phục tài khoản qua quy trình được thiết kế riêng. Không nên hứa rằng reset token đủ entropy sẽ ngăn được **chiếm hộp thư**.

## 16. Dùng JWT làm reset token: có thực sự “stateless” không?

Một số hệ thống muốn dùng JWT có chữ ký thay cho token ngẫu nhiên opaque. JWT có thể mang các claim như:

```json
{
  "sub": "internal-user-id",
  "purpose": "password_reset",
  "aud": "password-reset",
  "iat": 1700000000,
  "exp": 1700001200,
  "jti": "random-unique-id"
}
```

Đây là **payload minh họa**, không phải token JWT có chữ ký hợp lệ. Cần xác minh **chữ ký, thuật toán được allowlist, issuer/audience, purpose, thời hạn, định dạng, khóa/`kid` và quyền ràng buộc** bằng thư viện đáng tin cậy. Không cho client tự chỉ định `alg=none` hoặc chọn khóa xác minh không tin cậy.

**Điểm cốt lõi:** JWT có chữ ký và `exp` **không tự bảo đảm “dùng một lần”**. Nếu server chỉ kiểm tra chữ ký và hạn, cùng một JWT có thể được sử dụng lại trước khi hết hạn. Muốn one-time use, vô hiệu token khi đổi mật khẩu hoặc thu hồi token khác, hệ thống thường vẫn cần **trạng thái server** như `jti` đã dùng, credential version hoặc danh sách token được cấp/thu hồi.

Do vậy, JWT không mặc định đơn giản hoặc bảo mật hơn reset token opaque với digest lưu trong database. Nếu không có nhu cầu kiến trúc rõ ràng, token CSPRNG opaque, TTL ngắn và lưu digest là một thiết kế **dễ kiểm tra và dễ quản lý one-time use**.

## 17. Những lỗi triển khai reset token thường gặp

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Token sinh từ timestamp, email hoặc PRNG thường | Có thể dự đoán/đoán trúng | Sinh bằng CSPRNG đủ entropy |
| Token quá ngắn | Tăng khả năng đoán trong giới hạn request | Dùng không gian ngẫu nhiên lớn, ví dụ 32 byte |
| Lưu plaintext token trong database và log | Lộ database/log cho quyền reset ngay | Lưu digest, redact raw token |
| Dùng `SHA256(password)` vì token dùng SHA-256 | Mật khẩu yếu dễ bị đoán ngoại tuyến | Dùng password KDF có salt/cost riêng |
| Token không hết hạn hoặc sống quá lâu | Mở rộng cửa sổ khai thác nếu bị lộ | TTL ngắn, kiểm tra thời gian server |
| Token được dùng lại nhiều lần | Replay, tiếp tục chiếm quyền sau lần reset đầu | Trạng thái consumed và update nguyên tử |
| Hai request cùng token đều thành công | Race, ghi đè mật khẩu | Transaction có điều kiện và credential version |
| Tiêu thụ token ngay khi GET mở trang | Email scanner/prefetch làm vô hiệu link | Chỉ tiêu thụ khi POST đặt mật khẩu |
| Dùng `user_id` từ body request làm tài khoản đích | Có thể đổi mật khẩu của tài khoản khác | Lấy user ID từ record token đã xác minh |
| Một token dùng chung reset và email verification | Lỗi phân quyền giữa chức năng | Ràng buộc purpose/audience rõ ràng |
| Tạo URL reset từ `Host` không tin cậy | Reset link poisoning, đánh cắp token | Dùng origin tin cậy từ cấu hình/allowlist |
| Trang reset tải analytics/script bên thứ ba | Token có thể lộ qua Referer/JS | `no-referrer`, hạn chế script, chống XSS |
| Trả “Email này chưa đăng ký” khi xin reset | Account enumeration | Phản hồi trung tính, rate limit |
| Cho yêu cầu reset spam email/SMS | Quấy rối hoặc DoS | Cooldown, giới hạn theo nhiều tín hiệu |
| Reset xóa luôn MFA hoặc tạo full session | Bypass bảo vệ tài khoản | Quy trình MFA/recovery riêng, quản lý phiên |
| Không thu hồi token cũ sau đổi mật khẩu | Liên kết cũ vẫn có thể đặt lại lần nữa | Thu hồi các token còn lại, version hóa credential |
| Cập nhật token và password trong giao dịch tách rời | Trạng thái dở dang sau lỗi | Giao dịch nguyên tử và cơ chế hậu kỳ đáng tin |

## 18. Tình huống thực hành: liên kết cũ và hai yêu cầu cùng lúc

**Bối cảnh:** một ứng dụng có endpoint `POST /reset-password` nhận `token`, `email` và `new_password`. Lúc phát hành, hệ thống tạo token bằng `str(time.time()) + email`, lưu nguyên văn token trong DB, gửi URL qua email. Khi reset, server lấy user bằng email từ body, kiểm tra token trong bảng và đổi mật khẩu. Trường `used` chỉ được cập nhật **sau** khi ghi password hash. Trang reset đồng thời tải analytics có khả năng đọc URL.

### Phân tích sai sót

1. **Entropy thấp:** token dựa trên thời gian và email có thể dự đoán; không phải giá trị ngẫu nhiên đủ mạnh từ CSPRNG.
2. **Lưu plaintext:** nếu bảng reset hoặc log lộ, token có thể bị dùng trực tiếp.
3. **Sai nguồn chọn tài khoản:** email từ client không phải nguồn tin cậy quyết định tài khoản được đổi mật khẩu; user ID phải lấy từ record token.
4. **Race khi tiêu thụ:** hai request có thể đều thấy `used=false` rồi cập nhật password trước khi trạng thái token đổi.
5. **Rò qua analytics:** URL mang token có thể bị script hoặc header `Referer` chuyển tới bên thứ ba.
6. **Thiếu ràng buộc:** nếu không có TTL, purpose và chính sách thu hồi, token còn giá trị quá lâu hoặc sai mục đích.

### Thiết kế sửa

**Bước 1 — Phát hành:** sinh `secrets.token_urlsafe(32)`, lưu digest, `user_id`, `purpose=password_reset`, thời hạn, trạng thái chưa dùng. Tạo URL từ origin chính thức và gửi qua kênh khôi phục đã xác minh. Phản hồi yêu cầu reset trung tính dù tài khoản có tồn tại hay không.

**Bước 2 — Nhận:** trang reset qua HTTPS không tải script bên thứ ba, đặt `Referrer-Policy: no-referrer`, không tiêu thụ token khi GET. Người dùng nhập mật khẩu mới rồi gửi POST.

**Bước 3 — Kiểm tra và ghi:** validate token/policy, tính digest, tra record đúng purpose và hạn. Sinh password hash mới bằng Argon2id/salt mới, dùng transaction có điều kiện **tiêu thụ token + cập nhật đúng user từ record**, hủy token khác. Nếu hai request chạy đồng thời thì chỉ một request được phép commit thành công.

**Bước 4 — Hoàn tất:** xử lý session theo chính sách, giữ nguyên MFA trừ khi có quy trình recovery phù hợp, gửi thông báo bảo mật không kèm secret và ghi sự kiện audit có kiểm soát.

### Những câu hỏi nên đặt cho đội phát triển

- Nếu email đến chậm hơn TTL, người dùng có cách yêu cầu lại token mới mà không bị account enumeration hay spam không?
- Nếu browser hoặc email security scanner mở liên kết trước người dùng, token có còn dùng được không?
- Nếu token bị đánh cắp, có bao nhiêu thời gian và bao nhiêu lần kẻ tấn công có thể thử?
- Nếu một người đổi mật khẩu trong phiên hiện tại, reset token cũ có còn quyền ghi đè không?
- Nếu database commit thành công nhưng gửi email thông báo thất bại, hệ thống có retry idempotent hay cần hoàn tác mật khẩu? (Thường không nên rollback một thay đổi mật khẩu đã commit chỉ vì email chậm.)

## 19. Checklist và câu hỏi tự kiểm tra

### Checklist triển khai

- [ ] Token được sinh bằng **CSPRNG**, có entropy cao và không dựa vào identifier/timestamp?
- [ ] Token gắn với **một user ID phía server**, **mục đích password_reset**, thời hạn và trạng thái chưa dùng?
- [ ] Database chỉ lưu **digest/HMAC của token**, không lưu plaintext; mọi log/analytics/queue chứa secret được bảo vệ và giới hạn?
- [ ] Token **hết hạn** theo đồng hồ server và chỉ được **tiêu thụ một lần** bằng transaction có điều kiện?
- [ ] Hai request cùng token không thể **cùng đổi mật khẩu**; có kiểm thử race và credential version?
- [ ] GET mở trang không tiêu thụ token; hành động đổi mật khẩu dùng POST, có CSRF/Origin bảo vệ phù hợp?
- [ ] Link reset dùng **HTTPS + origin cấu hình tin cậy**, tránh Host header poisoning và open redirect?
- [ ] Có `Referrer-Policy: no-referrer`, hạn chế script/analytics bên thứ ba, chống XSS và lọc token khỏi URL/log?
- [ ] Yêu cầu reset trả **thông báo trung tính**, không lộ account tồn tại qua body/status/header/timing?
- [ ] Có cooldown, rate limiting, chống quấy rối email/SMS và giới hạn tài nguyên KDF?
- [ ] Password hash mới dùng **Argon2id/scrypt/bcrypt/PBKDF2** với **salt mới và tham số được hiệu chỉnh**, không lưu plaintext?
- [ ] Sau khi reset, các token reset khác bị vô hiệu, session/refresh token được xử lý theo rủi ro và MFA không bị âm thầm xóa?
- [ ] Email xác nhận chỉ báo sự kiện, **không chứa password hay reset token**, và audit không ghi bí mật?
- [ ] Token sai, hết hạn, bị thu hồi hoặc đã dùng được từ chối với phản hồi phù hợp, không rò account?
- [ ] Nếu dùng JWT, có cơ chế **one-time/revoke**, không chỉ dựa vào chữ ký và `exp`?

### Câu hỏi tự kiểm tra

1. Vì sao reset token là một **bearer credential** chứ không chỉ là tham số URL?
2. `secrets.token_urlsafe(32)` dựa trên bao nhiêu byte ngẫu nhiên? Vì sao có thể lưu SHA-256 của token này nhưng **không** nên dùng SHA-256 trực tiếp để lưu mật khẩu người dùng?
3. Vì sao token cần `purpose=password_reset` và `user_id` ở bản ghi phía server, thay vì tin email nhận trong body khi đổi mật khẩu?
4. TTL và trường `consumed_at` xử lý hai nguy cơ khác nhau như thế nào?
5. Hai request cùng token có thể cùng thành công nếu code “đọc token còn dùng được -> đổi mật khẩu -> đánh dấu used” không? Cần kỹ thuật gì?
6. Vì sao GET mở trang reset không nên tự tiêu thụ token, đặc biệt khi có email security scanner?
7. Những kênh nào có thể làm lộ token đặt trong query string và cách giảm thiểu?
8. Reset link poisoning xảy ra thế nào nếu ứng dụng dựng URL bằng `Host` của request?
9. Tại sao câu “Email này chưa đăng ký” trên `/forgot-password` có thể giúp kẻ tấn công?
10. Nếu JWT reset có `exp` và chữ ký hợp lệ, nó đã bảo đảm **một lần sử dụng** chưa?
11. Sau reset, tại sao cần xem xét phiên đang hoạt động, các token reset khác và MFA/passkey?
12. Vì sao reset thành công không làm một mật khẩu yếu hoặc bị tái sử dụng trở nên an toàn, dù reset token rất khó đoán?

**Ghi nhớ:** reset token cần được sinh **ngẫu nhiên mạnh**, lưu ở dạng **digest một chiều**, giới hạn **tài khoản/mục đích/thời hạn**, tiêu thụ **một lần bằng thao tác nguyên tử** và bảo vệ suốt quá trình gửi, mở liên kết và gửi POST. Quyền đổi mật khẩu từ token không cho phép bỏ qua việc lưu mật khẩu mới bằng **password KDF có salt riêng và chi phí phù hợp**. Một quy trình reset an toàn còn phải chống account enumeration, spam, rò URL, race condition, chiếm phiên và lỗ hổng khôi phục MFA.
