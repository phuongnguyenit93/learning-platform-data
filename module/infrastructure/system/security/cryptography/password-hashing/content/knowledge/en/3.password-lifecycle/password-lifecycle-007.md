# Vô hiệu hóa mật khẩu: bảo vệ tài khoản trong suốt vòng đời

## 1. Vô hiệu hóa mật khẩu nghĩa là gì?

**Vô hiệu hóa mật khẩu** (*password invalidation* hoặc *password revocation*) là việc làm cho **một mật khẩu trước đây được hệ thống chấp nhận không còn dùng được để xác thực**. Đây là thao tác quan trọng trong vòng đời mật khẩu: người dùng đổi mật khẩu, quên mật khẩu, nghi ngờ tài khoản bị xâm nhập, quản trị viên yêu cầu đặt lại, hoặc người dùng chuyển sang cách đăng nhập khác như passkey hay SSO.

Trong một hệ thống lưu mật khẩu đúng cách, máy chủ không biết mật khẩu gốc mà chỉ giữ **password hash** được tạo bằng thuật toán chuyên dụng (Argon2id, bcrypt, scrypt, PBKDF2), salt ngẫu nhiên và tham số chi phí. Khi vô hiệu hóa, hệ thống phải thay đổi **điều kiện chấp nhận mật khẩu** trong cơ chế xác thực. Không có thao tác “giải mã” password hash để sửa trực tiếp mật khẩu cũ.

Ví dụ: An đăng nhập bằng mật khẩu A. Sau khi An đổi sang mật khẩu B, hệ thống phải từ chối mật khẩu A trong mọi lần đăng nhập tiếp theo, kể cả khi yêu cầu đăng nhập bằng A đã bắt đầu ngay trước lúc đổi mật khẩu. Tùy chính sách bảo mật, các phiên đăng nhập tạo từ trước cũng cần bị thu hồi.

> **Phân biệt:** Vô hiệu hóa mật khẩu là thay đổi tính hợp lệ của **thông tin xác thực bằng mật khẩu**. Nó không mặc nhiên đồng nghĩa với xóa tài khoản, khóa tài khoản, hủy tất cả phiên hay tắt mọi cách đăng nhập. Mỗi hành động có phạm vi và mục tiêu riêng.

## 2. Khi nào cần vô hiệu hóa?

| Tình huống | Điều cần đạt được | Biện pháp điển hình |
| --- | --- | --- |
| Người dùng chủ động đổi mật khẩu | Mật khẩu cũ không còn đăng nhập được | Xác minh người yêu cầu, tạo hash cho mật khẩu mới rồi thay thế hash cũ |
| Quên mật khẩu | Người dùng khôi phục truy cập mà không biết mật khẩu cũ | Xác minh qua luồng khôi phục, sử dụng token đặt lại một lần, đặt mật khẩu mới |
| Nghi ngờ mật khẩu bị lộ | Ngăn người biết mật khẩu cũ tiếp tục dùng nó | Chuyển sang trạng thái **bắt buộc đặt lại**; thu hồi phiên và token phù hợp |
| Quản trị viên thu hồi quyền đăng nhập bằng mật khẩu | Tài khoản không thể dùng mật khẩu để đăng nhập | Chặn phương thức password login; chỉ mở lại bằng quy trình được cấp phép |
| Chuyển sang passkey hoặc SSO hoàn toàn | Tắt phương thức mật khẩu nhưng giữ truy cập qua phương thức khác | Xác minh phương thức thay thế hoạt động rồi tắt password login |
| Phát hiện nhiều lần đăng nhập sai | Giảm thử đoán trực tuyến | Giới hạn tốc độ, trì hoãn hoặc tạm khóa có thời hạn; không nhất thiết vô hiệu hóa vĩnh viễn mật khẩu |

**Nguyên tắc quan trọng:** Hệ thống phải định nghĩa rõ **cái gì bị thu hồi**: mật khẩu, quyền dùng phương thức mật khẩu, phiên đăng nhập, refresh token, hay toàn bộ tài khoản. Chỉ đổi hash sẽ không tự động xóa phiên đang hoạt động.

## 3. Các trạng thái của thông tin xác thực bằng mật khẩu

Một thiết kế rõ ràng có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Có cho đăng nhập bằng mật khẩu? |
| --- | --- | --- |
| `ACTIVE` | Tồn tại hash hợp lệ và phương thức mật khẩu đang được bật | Có, sau khi xác minh mật khẩu và các điều kiện bổ sung |
| `RESET_REQUIRED` | Không chấp nhận mật khẩu hiện tại cho đăng nhập; chủ tài khoản phải hoàn tất quy trình khôi phục/đặt lại | **Không** |
| `DISABLED` | Phương thức đăng nhập bằng mật khẩu bị tắt, thường vì tài khoản chuyển sang yếu tố đăng nhập khác | **Không** |

Trạng thái **tài khoản bị khóa** (`ACCOUNT_LOCKED`), tạm hạn chế bởi rate limit, hoặc vô hiệu hóa **tài khoản** nói chung nên được quản lý riêng. Một tài khoản có thể đang dùng passkey và vẫn hoạt động trong khi phương thức mật khẩu ở trạng thái `DISABLED`.

```mermaid
flowchart LR
    A["ACTIVE<br/>Có thể xác minh mật khẩu"] -->|"Đổi mật khẩu thành công"| A
    A -->|"Phát hiện rủi ro / yêu cầu bảo mật"| B["RESET_REQUIRED<br/>Từ chối mật khẩu cũ"]
    B -->|"Đặt lại qua luồng xác minh"| A
    A -->|"Tắt phương thức mật khẩu"| C["DISABLED<br/>Chỉ dùng phương thức khác"]
    B -->|"Tắt phương thức mật khẩu hợp lệ"| C
    C -->|"Thiết lập mật khẩu mới sau xác minh"| A
```

Trong hệ thống thực tế, mọi chuyển trạng thái phải có **điều kiện ủy quyền**, nhật ký kiểm toán và hành động đồng bộ với phiên đăng nhập. Không cho phép API tự đưa `RESET_REQUIRED` hay `DISABLED` về `ACTIVE` chỉ bằng cách gửi một giá trị trạng thái.

## 4. Password hash liên quan thế nào đến việc vô hiệu hóa?

Một bản ghi mật khẩu thường chứa các thông tin như:

```text
user_id
password_state       = ACTIVE | RESET_REQUIRED | DISABLED
password_hash        = $argon2id$...   hoặc NULL
credential_version   = số phiên bản thông tin xác thực
credential_updated_at = thời điểm cập nhật thông tin xác thực
session_version      = phiên bản để kiểm tra tính hợp lệ của phiên
```

Trong bản ghi Argon2id, chuỗi hash thường chứa **thuật toán, salt và tham số chi phí**, giúp thư viện xác minh mật khẩu mà không cần lưu plaintext. `credential_version` và `session_version` là các trường ứng dụng quản lý, **không phải tham số của Argon2id**.

### Khi đổi mật khẩu

1. Kiểm tra yêu cầu xuất phát từ chủ tài khoản đã được xác minh đầy đủ: ví dụ đang có phiên hợp lệ và xác nhận lại mật khẩu hiện tại, passkey hoặc MFA theo chính sách.
2. Kiểm tra mật khẩu mới theo chính sách: đủ dài, không thuộc danh sách mật khẩu phổ biến/bị lộ; tránh bắt thay mật khẩu theo lịch một cách tùy tiện nếu không có lý do bảo mật.
3. Gọi thư viện password hashing để tạo **hash mới với salt ngẫu nhiên mới** và mức chi phí phù hợp.
4. Trong giao dịch cập nhật thông tin xác thực, thay thế `password_hash` cũ, đặt trạng thái `ACTIVE` và tăng phiên bản xác thực.
5. Thu hồi phiên/token theo chính sách, thông báo thay đổi qua kênh đáng tin cậy, không gửi mật khẩu mới trong email.

Khi bản ghi được cập nhật và hệ thống xác thực chỉ đọc trạng thái hiện hành, mật khẩu cũ không còn tạo được phiên mới. Nếu hệ thống có bản sao dữ liệu chậm đồng bộ hoặc cache xác thực, cần thiết kế **đường đọc nhất quán** để hash cũ không tiếp tục được chấp nhận trong khoảng trễ.

### Khi bắt buộc đặt lại

Trong tình huống nguy cơ cao, không nên cho người đang giữ mật khẩu cũ đăng nhập chỉ để đổi nó. Có thể chuyển sang `RESET_REQUIRED`, thu hồi phiên, rồi yêu cầu **xác minh độc lập qua luồng khôi phục**. Hash cũ có thể bị xóa khỏi bản ghi đăng nhập khi không còn cần thiết; việc giữ nó để phục vụ kiểm toán phải có căn cứ, giới hạn truy cập và chính sách lưu giữ rõ ràng.

### Khi tắt phương thức mật khẩu

Nếu tài khoản đã thiết lập và kiểm tra thành công passkey/SSO hoặc phương thức đăng nhập được phê duyệt khác, hệ thống có thể chuyển `password_state` sang `DISABLED`. Khi không còn nhu cầu giữ password hash, nên loại bỏ nó khỏi dữ liệu xác thực đang hoạt động. Đừng tự bật lại phương thức mật khẩu chỉ vì có ai đó nhập đúng mật khẩu từng dùng.

## 5. Không nhầm “rehash” với “thu hồi mật khẩu”

**Rehash** là tạo bản hash mới, thường khi tăng chi phí tính toán hoặc nâng cấp thuật toán. Nếu người dùng tiếp tục sử dụng **cùng mật khẩu**, rehash sẽ cho một giá trị hash khác (nhờ salt/thuật toán/tham số mới), nhưng **mật khẩu vẫn hợp lệ**.

| Thao tác | Thay đổi chuỗi hash? | Mật khẩu cũ còn đăng nhập được? |
| --- | --- | --- |
| Tạo hash mới với salt khác nhưng **giữ nguyên mật khẩu** | Có | **Có** |
| Nâng cấp bcrypt sang Argon2id nhưng **giữ nguyên mật khẩu** | Có | **Có** |
| Đặt mật khẩu mới **khác mật khẩu cũ** | Có | **Không**, nếu đã thay bản ghi và chặn mọi đường xác minh cũ |
| Chuyển trạng thái `RESET_REQUIRED` | Có thể có hoặc không | **Không**, vì cổng xác thực từ chối trạng thái này |
| Chuyển trạng thái `DISABLED` | Có thể xóa hash | **Không**, vì phương thức đăng nhập bị tắt |

Sự khác biệt này rất quan trọng khi xử lý sự cố. Nếu mật khẩu hiện tại bị kẻ tấn công biết, việc tăng tham số Argon2id hoặc đổi salt **không làm bí mật đó trở lại an toàn**. Phải đổi sang mật khẩu mới hoặc tắt phương thức mật khẩu.

## 6. Luồng đổi mật khẩu an toàn

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant H as Thư viện password hashing
    participant D as Cơ sở dữ liệu
    participant S as Quản lý phiên
    U->>A: Yêu cầu đổi mật khẩu (có xác minh lại)
    A->>D: Đọc trạng thái và phiên bản hiện tại
    A->>A: Kiểm tra quyền, chính sách mật khẩu mới
    A->>H: Băm mật khẩu mới với salt ngẫu nhiên
    H-->>A: Hash mới (kèm tham số và salt)
    A->>D: Giao dịch thay hash, tăng phiên bản
    D-->>A: Đã cập nhật
    A->>S: Thu hồi các phiên/token theo chính sách
    A-->>U: Xác nhận đổi mật khẩu và thông báo bảo mật
```

Các yêu cầu thay đổi quan trọng cần được xử lý ở **máy chủ**. Không dựa vào việc giao diện ẩn nút đổi mật khẩu, một cờ ở trình duyệt hay một JWT cũ tự tuyên bố tài khoản còn `ACTIVE`.

Những điểm cần quyết định:

- **Xác minh lại** trước thao tác nhạy cảm, nhất là khi một phiên đã tồn tại lâu. Chỉ kiểm tra mật khẩu cũ có thể không đủ nếu nghi ngờ nó đã lộ; cần kênh xác minh khác phù hợp với mức rủi ro.
- **Chặn tái sử dụng** mật khẩu cũ nếu chính sách yêu cầu; có thể xác minh mật khẩu mới với hash hiện tại để ngăn trùng. Không cần lưu mật khẩu gốc; nếu có lịch sử hash thì phải có mục đích, giới hạn và biện pháp bảo vệ tương xứng.
- **Cập nhật nguyên tử**: kiểm tra phiên bản và chỉ chấp nhận một cập nhật thắng khi hai yêu cầu đổi/đặt lại mật khẩu diễn ra đồng thời.
- **Thu hồi phiên**: có chính sách rõ cho phiên hiện tại, các thiết bị khác, refresh token và các phiên được tạo trong lúc mật khẩu đang thay đổi.
- **Quan sát và thông báo**: ghi sự kiện thành công/thất bại mà không ghi mật khẩu, reset token, cookie hay thông tin nhạy cảm vào log.

## 7. Ví dụ triển khai trạng thái và chặn mật khẩu đã vô hiệu hóa

Ví dụ dưới đây minh họa hai điểm kiểm soát: **kiểm tra trạng thái trước khi xác minh mật khẩu** và **cập nhật thông tin xác thực trong giao dịch**. Mã được giản lược cho mục đích học tập; các hàm `db.*`, `sessions.*` và `authorize_*` là giao diện giả định của ứng dụng.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

hasher = PasswordHasher()


def check_password_credential(user, submitted_password: str) -> bool:
    # Việc tạo phiên cũng phải kiểm tra phiên bản hiện hành tại thời điểm
    # cấp phiên để tránh đăng nhập bằng dữ liệu vừa bị vô hiệu hóa.
    if user.password_state != "ACTIVE" or not user.password_hash:
        return False
    try:
        return hasher.verify(user.password_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False


def require_password_reset(actor, user_id: str) -> None:
    authorize_security_action(actor, user_id)
    with db.transaction() as tx:
        user = tx.get_user_for_update(user_id)
        if user.password_state == "DISABLED":
            return  # Không tự bật lại phương thức đã tắt.
        tx.update_password_credential(
            user_id=user_id,
            password_state="RESET_REQUIRED",
            password_hash=None,
            credential_version=user.credential_version + 1,
            session_version=user.session_version + 1,
        )
        tx.revoke_refresh_tokens(user_id)
    # Nếu cần thu hồi access token ngay, các API phải kiểm tra
    # session_version/denylist hoặc dùng cơ chế phiên phía máy chủ.
    sessions.propagate_revocation(user_id)
```

Đây là **pseudocode**: nếu dùng thư viện hoặc hệ quản trị dữ liệu khác, tên API và xử lý lỗi sẽ khác. Trong ứng dụng thực tế, cần bảo đảm việc tạo phiên không thể xen vào giữa bước kiểm tra và bước vô hiệu hóa theo cách cấp quyền sử dụng hash cũ; một cách là kiểm tra `session_version` khi cấp và dùng phiên, kết hợp cơ chế đồng bộ phù hợp.

Ví dụ thao tác thu hồi ở mức dữ liệu, với ý tưởng dùng khóa bản ghi:

```sql
BEGIN;
SELECT password_state, credential_version, session_version
FROM users WHERE id = :user_id FOR UPDATE;

UPDATE users
SET password_state = 'RESET_REQUIRED',
    password_hash = NULL,
    credential_version = credential_version + 1,
    session_version = session_version + 1,
    credential_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id AND password_state = 'ACTIVE';

-- Thu hồi refresh token và reset token còn hiệu lực trong cùng
-- giao dịch hoặc một cơ chế đồng bộ đáng tin cậy.
UPDATE refresh_tokens SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id AND revoked_at IS NULL;

COMMIT;
```

**Lưu ý:** Đây là SQL minh họa, chưa phải câu lệnh áp dụng nguyên xi. Phải kiểm tra số hàng được cập nhật và trạng thái trước/sau, xử lý retry, sự kiện kiểm toán, khả năng truy cập cache, và tránh ghi nhận thành công nếu giao dịch không đổi được thông tin xác thực. Không nên tuyên bố đã thu hồi access token không kiểm tra phía máy chủ nếu đó là JWT tự chứa chưa hết hạn.

## 8. Đặt lại mật khẩu mà không biết mật khẩu cũ

Một hệ thống phải hỗ trợ khôi phục mà **không tiết lộ mật khẩu gốc**. Với password hashing đúng cách, máy chủ cũng không thể gửi lại mật khẩu đã quên; thay vào đó, người dùng đặt **mật khẩu mới** sau khi chứng minh quyền kiểm soát tài khoản bằng quy trình phù hợp.

Quy trình tham khảo:

1. Người dùng gửi yêu cầu “Quên mật khẩu”. Hệ thống trả về phản hồi chung như “Nếu tài khoản tồn tại, hướng dẫn sẽ được gửi”, nhằm hạn chế việc dò tài khoản.
2. Sau kiểm soát chống lạm dụng, hệ thống tạo token khôi phục bằng nguồn ngẫu nhiên mật mã (ví dụ **32 byte ngẫu nhiên**), dùng một lần, hết hạn sau thời gian ngắn và **ràng buộc với tài khoản cùng mục đích reset**.
3. Chỉ lưu **digest của token** tại máy chủ cùng thời hạn, trạng thái sử dụng và định danh tài khoản; gửi token thô qua kênh khôi phục phù hợp. Không đưa token vào log hoặc công cụ phân tích.
4. Khi người dùng truy cập liên kết khôi phục, máy chủ xác minh token còn hạn/chưa dùng và các bước xác minh bổ sung theo mức rủi ro.
5. Trong **một giao dịch nguyên tử**, đánh dấu token đã sử dụng, thay password hash bằng giá trị mới (salt mới), đặt `password_state = ACTIVE`, tăng phiên bản xác thực và thu hồi các token liên quan.
6. Thông báo sự kiện đặt lại mật khẩu qua kênh đáng tin cậy; cho phép người dùng báo cáo nếu họ không thực hiện.

```mermaid
flowchart TD
    A["Yêu cầu quên mật khẩu"] --> B["Tạo token ngẫu nhiên dùng một lần"]
    B --> C["Lưu digest + thời hạn + tài khoản"]
    C --> D["Gửi liên kết khôi phục"]
    D --> E["Kiểm tra token và điều kiện xác minh"]
    E --> F{"Token hợp lệ và chưa dùng?"}
    F -->|"Không"| G["Từ chối / yêu cầu quy trình khôi phục lại"]
    F -->|"Có"| H["Hash mật khẩu mới với salt mới"]
    H --> I["Giao dịch: tiêu thụ token, cập nhật hash và trạng thái, tăng phiên bản"]
    I --> J["Thu hồi phiên theo chính sách, thông báo"]
```

### Tại sao có thể lưu SHA-256 của reset token nhưng không lưu SHA-256 của mật khẩu?

Reset token được sinh **ngẫu nhiên với entropy rất cao**, chẳng hạn 256 bit, nên không có từ điển nhỏ để kẻ tấn công thử. Việc lưu `SHA256(token)` để so sánh với token nhận được có thể phù hợp; có thể dùng HMAC với khóa máy chủ nếu thiết kế yêu cầu. Ngược lại, mật khẩu do con người chọn thường dễ đoán, nên cần **Argon2id, scrypt, bcrypt hoặc PBKDF2** với chi phí phù hợp.

Nên bảo vệ liên kết khôi phục bằng HTTPS, tránh rò token qua URL analytics, referrer hoặc log, giới hạn yêu cầu tạo token và số lần thử, và dùng các cơ chế xác minh nâng cao khi tài khoản có rủi ro lớn. Email sở hữu không phải bằng chứng tuyệt đối về danh tính: nếu email cũng bị chiếm, quy trình khôi phục cần xem xét thêm MFA, passkey, mã dự phòng hoặc phương án hỗ trợ được kiểm soát.

## 9. Thu hồi mật khẩu chưa đồng nghĩa với thu hồi phiên

Sau khi đăng nhập, máy chủ thường cấp **session cookie**, **access token** hoặc **refresh token**. Những giá trị này chứng minh một phiên đã được xác thực; chúng **không cần mật khẩu cũ cho từng request**. Nếu chỉ thay `password_hash`, người đang giữ phiên bị đánh cắp vẫn có thể tiếp tục truy cập.

| Thành phần | Điều cần làm sau sự kiện bảo mật |
| --- | --- |
| Password hash | Thay bằng hash mật khẩu mới hoặc làm phương thức không còn hợp lệ |
| Session phía máy chủ | Xóa hoặc đánh dấu vô hiệu các phiên cần thu hồi |
| Refresh token | Thu hồi ở kho lưu token, kết hợp chính sách xoay vòng token |
| Access token tự chứa (JWT) | Chỉ bị thu hồi ngay nếu API có kiểm tra phiên bản/denylist/introspection; nếu không, có thể còn hợp lệ đến khi hết hạn |
| Phiên trên thiết bị khác | Hiển thị và thu hồi theo chính sách “đăng xuất khỏi các thiết bị” |
| Token reset mật khẩu cũ | Vô hiệu hóa token đã dùng, đã hết hạn hoặc bị thay thế bằng đợt reset mới |
| API key hoặc quyền truy cập độc lập | Đánh giá riêng; không tự động bị hủy chỉ vì đổi mật khẩu |

Một mẫu thiết kế là lưu `session_version` ở tài khoản và gắn phiên bản đó vào mỗi phiên/token. Khi thay mật khẩu vì sự cố, tăng phiên bản; tại các điểm truy cập cần bảo vệ, hệ thống so sánh phiên bản phiên đang dùng với phiên bản hiện hành. Cách này yêu cầu có **đường kiểm tra phía máy chủ**; chỉ đưa phiên bản vào JWT rồi không kiểm tra sẽ không đạt mục tiêu.

Không phải mọi lần đổi mật khẩu đều buộc hủy phiên hiện tại: một số ứng dụng cho phép giữ phiên hiện tại sau bước xác minh lại. Tuy nhiên, với sự cố nghi bị xâm nhập, cần ưu tiên thu hồi **mọi phiên có nguy cơ**, bao gồm phiên hiện tại, và yêu cầu đăng nhập lại bằng thông tin xác thực mới.

## 10. Xử lý đua trạng thái, bản sao và lỗi giữa chừng

Ví dụ hai yêu cầu đến gần đồng thời:

```text
T0: Phiên X đọc hash cũ và tính đúng mật khẩu cũ.
T1: Chủ tài khoản vô hiệu hóa mật khẩu.
T2: Phiên X cố tạo session bằng kết quả xác minh tại T0.
```

Nếu hệ thống chỉ kiểm tra mật khẩu ở T0 và cấp session ở T2, mật khẩu đã bị thu hồi vẫn có thể tạo một phiên mới. Cần **kiểm tra lại trạng thái/phiên bản khi cấp session** hoặc dùng cơ chế đồng bộ/khóa bảo đảm kết quả xác minh đã cũ không tạo được quyền mới. Tương tự, các API đặt lại/đổi mật khẩu phải xử lý cập nhật đồng thời bằng giao dịch và kiểm tra phiên bản.

Cần đặc biệt chú ý:

- **Cache và replica:** tránh đọc password hash hoặc trạng thái đã lỗi thời từ bản sao chậm; dùng nguồn dữ liệu có tính nhất quán cần thiết cho quyết định xác thực.
- **Thành công một phần:** nếu thay hash nhưng chưa thu hồi được phiên, hệ thống phải có cơ chế đồng bộ bảo đảm như transactional outbox, tác vụ thử lại hoặc kiểm tra phiên bản tại mỗi request quan trọng.
- **Khôi phục/replay:** dữ liệu backup cũ không được khiến hash đã bị vô hiệu hóa trở lại hợp lệ khi khôi phục hệ thống; các phiên bản và trạng thái thu hồi cần được xử lý nhất quán.
- **Idempotency:** yêu cầu thu hồi lặp lại không được vô tình kích hoạt lại trạng thái hoặc hạ phiên bản.
- **Không tạo đường tắt:** API cũ, cổng đăng nhập khác hoặc cơ chế “fallback” không được tiếp tục xác minh bằng hash cũ sau khi chuyển trạng thái.

## 11. Nếu password hash đã bị đánh cắp thì sao?

Vô hiệu hóa một bản ghi trong cơ sở dữ liệu **không xóa được bản sao dữ liệu mà kẻ tấn công đã lấy**. Họ vẫn có thể dò ngoại tuyến trên hash cũ, đặc biệt nếu hash dùng SHA-256/MD5 trực tiếp, không có salt, hoặc dùng thuật toán chuyên dụng với tham số quá thấp.

Nếu sự cố liên quan đến mật khẩu:

1. Xác định phạm vi dữ liệu lộ: thuật toán, salt, chi phí, số tài khoản, thời điểm, khả năng có cả khóa bí mật/pepper hoặc dữ liệu phiên.
2. Chặn mật khẩu bị nghi ngờ bằng chuyển trạng thái `RESET_REQUIRED` hoặc yêu cầu đổi mật khẩu theo quy trình, đồng thời thu hồi phiên/token có nguy cơ.
3. Bắt người dùng đặt **mật khẩu mới**, không chỉ rehash mật khẩu đã lộ; kiểm tra chống dùng lại mật khẩu yếu/bị lộ.
4. Thông báo cho người dùng và hướng dẫn đổi mật khẩu trên các dịch vụ khác nếu họ từng dùng lại mật khẩu đó.
5. Khắc phục nguyên nhân rò rỉ, cải thiện kiểm soát truy cập dữ liệu, giám sát và tham số hashing.

Salt ngẫu nhiên giúp phá lợi thế dùng lại bảng tra cứu/rainbow table; Argon2id hoặc thuật toán chuyên dụng làm thử đoán ngoại tuyến tốn tài nguyên hơn. Tuy nhiên, **không biện pháp nào khiến mật khẩu cũ đã bị kẻ tấn công biết trở nên bí mật trở lại**.

## 12. Sai lầm thường gặp

**“Xóa hash khỏi database là đã đăng xuất mọi thiết bị.”** Sai. Cookie, session, JWT hoặc refresh token đã cấp có thể vẫn hoạt động.

**“Tăng chi phí Argon2id sẽ vô hiệu hóa mật khẩu cũ.”** Sai. Nếu không đổi bí mật đầu vào, người dùng vẫn có thể đăng nhập bằng mật khẩu trước đó.

**“Đã đặt `RESET_REQUIRED` thì vẫn cho đăng nhập bằng mật khẩu cũ để đổi mật khẩu.”** Nguy hiểm trong kịch bản bị lộ mật khẩu. Quy trình khôi phục phải có xác minh phù hợp và không dựa duy nhất vào mật khẩu đã bị thu hồi.

**“Gửi lại mật khẩu hiện tại cho người dùng qua email.”** Không thể thực hiện đúng cách khi chỉ lưu hash, đồng thời làm lộ bí mật. Hệ thống phải cấp luồng **đặt lại**.

**“Một lần đăng nhập sai nhiều lần thì xóa mật khẩu vĩnh viễn.”** Có thể tạo cơ hội từ chối dịch vụ cho người dùng hợp pháp. Thường phù hợp hơn với rate limiting, trì hoãn và xác minh bổ sung.

**“Chỉ cần cập nhật trên database chính, các bản sao tự khắc sẽ đúng ngay.”** Sai nếu hệ thống xác thực vẫn dùng cache hoặc replica cũ; quyết định cấp quyền cần tính nhất quán tương ứng.

## 13. Checklist trước khi đưa vào sản phẩm

- [ ] Phân biệt rõ trạng thái credential (`ACTIVE`, `RESET_REQUIRED`, `DISABLED`), trạng thái tài khoản và trạng thái phiên.
- [ ] Có kiểm tra ủy quyền và xác minh lại thích hợp trước thay đổi nhạy cảm; giữ khả năng khôi phục khi tắt phương thức mật khẩu.
- [ ] Tạo hash mật khẩu mới bằng thư viện chuyên dụng, salt mới và tham số chi phí đã đo đạc; không lưu plaintext.
- [ ] Chỉ cho password login khi trạng thái `ACTIVE`, có hash hợp lệ và quyền đăng nhập hiện hành.
- [ ] Không cho yêu cầu xác minh hash cũ đang xử lý tạo phiên sau khi credential bị vô hiệu hóa.
- [ ] Cập nhật phiên bản xác thực trong giao dịch, xử lý tranh chấp đồng thời và bản sao dữ liệu chậm.
- [ ] Thu hồi phiên, refresh token, JWT và token khôi phục theo chính sách; xác định rõ lúc nào việc thu hồi có hiệu lực.
- [ ] Reset token đủ ngẫu nhiên, dùng một lần, có thời hạn, lưu digest và không đưa vào log.
- [ ] Ghi audit có dấu thời gian, người/thành phần thực hiện và kết quả nhưng không lộ mật khẩu/token.
- [ ] Có quy trình xử lý sự cố nếu hash cũ đã bị đánh cắp, bao gồm thông báo và ngăn sử dụng lại bí mật bị lộ.

## 14. Câu hỏi tự kiểm tra

1. **Sau khi nâng chi phí Argon2id và rehash bằng cùng mật khẩu, mật khẩu cũ đã bị vô hiệu hóa chưa?** Chưa. Rehash thay giá trị lưu trữ, nhưng vẫn xác minh cùng bí mật.
2. **Vì sao đặt lại mật khẩu không nên gửi lại mật khẩu cũ?** Vì hệ thống không giữ plaintext và không có thao tác giải mã hash; quy trình đúng là xác minh quyền truy cập rồi đặt mật khẩu mới.
3. **`RESET_REQUIRED` khác `DISABLED` ở đâu?** Trạng thái đầu yêu cầu khôi phục trước khi dùng lại password login; trạng thái sau tắt hẳn phương thức password login cho đến khi được bật bằng quy trình hợp lệ.
4. **Vì sao đổi mật khẩu xong vẫn có thể bị truy cập trái phép?** Vì phiên hoặc token đã cấp trước đó có thể còn hiệu lực nếu hệ thống không thu hồi/kiểm tra phiên bản.
5. **Dùng SHA-256 cho reset token có luôn sai vì SHA-256 quá nhanh?** Không. Token ngẫu nhiên đủ mạnh khác với mật khẩu do người chọn; lưu digest token có thể hợp lý, còn mật khẩu cần thuật toán password hashing chuyên dụng.
6. **Xóa hash cũ có vô hiệu hóa bản sao hash bị đánh cắp không?** Không. Bản sao đó vẫn có thể bị dò ngoại tuyến; cần đổi mật khẩu, xử lý sự cố và xem xét nguy cơ tái sử dụng.

**Ghi nhớ:** Vô hiệu hóa mật khẩu là quyết định **không còn chấp nhận một bí mật cũ**, phải được thực thi nhất quán tại mọi đường xác thực. Thiết kế tốt kết hợp password hash chuyên dụng, salt và tham số chi phí phù hợp với trạng thái credential, giao dịch cập nhật, khôi phục an toàn, thu hồi phiên và xử lý sự cố.
