# Xác minh đăng nhập: kiểm tra mật khẩu an toàn

## 1. Vai trò trong vòng đời mật khẩu

Khi người dùng đăng nhập, hệ thống cần xác định rằng mật khẩu vừa cung cấp **khớp với thông tin xác minh đã lưu**, đồng thời bảo vệ endpoint khỏi dò đoán mật khẩu, lộ thông tin tài khoản và chiếm phiên. Đây là giai đoạn **xác minh đăng nhập** trong vòng đời mật khẩu, liên kết trực tiếp với giai đoạn tạo hash khi đăng ký/đổi mật khẩu và giai đoạn nâng cấp hash khi thuật toán hoặc tham số trở nên lỗi thời.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; hiểu Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí và bảo vệ luồng đăng nhập. Bài này tập trung vào **cách xác minh một yêu cầu đăng nhập đúng và an toàn** trong môi trường ứng dụng thực tế.

Sau bài học, bạn có thể:

- Mô tả thứ tự tra cứu tài khoản, xác minh password hash, kiểm tra trạng thái tài khoản, MFA và tạo phiên.
- Sử dụng API `verify` của thư viện password hashing thay vì băm thủ công hoặc so sánh chuỗi không an toàn.
- Xử lý tài khoản không tồn tại, mật khẩu sai và bản hash lỗi mà không tiết lộ thông tin nhạy cảm qua thông báo hoặc thời gian phản hồi.
- Tích hợp rate limit, nhật ký bảo mật, bảo vệ phiên và nâng cấp hash khi xác minh thành công.

## 2. Phân biệt kiểm tra mật khẩu với giải mã mật khẩu

Khi đăng ký hoặc đặt lại mật khẩu, ứng dụng nhận mật khẩu do người dùng chọn, dùng hàm dẫn xuất khóa dành cho mật khẩu (*password KDF*) với salt ngẫu nhiên và tham số chi phí, rồi lưu **giá trị hash đã mã hóa định dạng**. Hệ thống không cần và không nên lưu mật khẩu gốc, cũng không cần khóa để “giải mã” mật khẩu.

Ví dụ bản ghi người dùng:

```text
user_id:             42
login_identifier:    user@example.org
password_hash:       $argon2id$v=19$m=65536,t=3,p=1$...$...
password_changed_at: 2026-01-15T10:00:00Z
account_state:       active
```

Chuỗi hash Argon2id dạng PHC thường tự chứa phiên bản, tham số, salt và kết quả dẫn xuất. Các dấu `...` chỉ là chỗ giữ chỗ, không phải dữ liệu hash hợp lệ. Salt **không cần bí mật**, nhưng phải đủ ngẫu nhiên và riêng cho từng lần tạo hash. Thư viện password hashing uy tín thường tạo salt và quản lý định dạng này thay ứng dụng.

Khi xác minh, ta dùng hàm `verify(stored_hash, submitted_password)`. Thư viện đọc thuật toán và tham số trong `stored_hash`, tính lại giá trị dẫn xuất từ mật khẩu vừa nhập với salt đã lưu, rồi kiểm tra kết quả. Không được:

- Lưu mật khẩu dạng rõ hoặc mã hóa có thể giải mã chỉ để đăng nhập.
- So sánh `SHA256(password)` với một SHA-256 nhanh được dùng làm password hash.
- Tự nối salt, tự trích hash rồi so sánh bằng thao tác chuỗi thông thường, hoặc tự viết thuật toán Argon2id/bcrypt.
- Băm mật khẩu lần nữa với **salt mới** rồi so sánh hai chuỗi hash; salt khác nhau sẽ khiến kết quả khác nhau dù mật khẩu giống nhau.

**Password hashing giảm tốc độ dò đoán ngoại tuyến nếu cơ sở dữ liệu bị lộ**. Nó không thay thế kiểm soát trực tuyến: kẻ tấn công vẫn có thể gửi nhiều yêu cầu đăng nhập, tái sử dụng mật khẩu bị lộ hoặc nhắm vào khâu khôi phục tài khoản.

## 3. Luồng xác minh đăng nhập đầu cuối

Luồng tiêu biểu của một dịch vụ có mật khẩu và MFA:

```mermaid
flowchart TD
    A["Nhận định danh và mật khẩu qua TLS"] --> B["Kiểm tra định dạng, giới hạn đầu vào và rate limit"]
    B --> C["Tìm tài khoản theo định danh đã chuẩn hóa"]
    C --> D{"Có tài khoản?"}
    D -- "Không" --> E["Thực hiện phép verify giả lập với hash cố định"]
    E --> F["Ghi nhận thất bại và trả lỗi đăng nhập chung"]
    D -- "Có" --> G["verify mật khẩu với hash đã lưu"]
    G --> H{"Mật khẩu đúng?"}
    H -- "Không hoặc hash lỗi" --> F
    H -- "Đúng" --> I["Kiểm tra chính sách và trạng thái tài khoản"]
    I --> J{"Được phép tiếp tục?"}
    J -- "Không" --> F
    J -- "Có" --> K["Nếu cần, rehash và cập nhật có điều kiện"]
    K --> L{"Yêu cầu MFA / kiểm tra rủi ro?"}
    L -- "Có" --> M["Xác minh yếu tố bổ sung"]
    M --> N{"Đạt?"}
    N -- "Không" --> F
    N -- "Có" --> O["Tạo phiên xác thực và ghi sự kiện"]
    L -- "Không" --> O
```

Đây là mô hình khái quát; dịch vụ có thể có nhiều trạng thái trung gian như thử thách MFA, đăng nhập cần phê duyệt hoặc bước yêu cầu đổi mật khẩu. Điều bất biến là **mật khẩu đúng chưa đủ để cấp phiên nếu chính sách yêu cầu thêm yếu tố xác thực**. Bước làm mới hash có thể diễn ra sau khi mật khẩu được kiểm tra đúng, trước khi hoàn tất MFA, vì ứng dụng còn giữ mật khẩu vừa nhập trong phạm vi xử lý yêu cầu; tuyệt đối không coi việc rehash thành công là đăng nhập hoàn tất.

### 3.1. Tiếp nhận đầu vào

Chỉ nhận thông tin xác thực qua TLS; không đưa mật khẩu vào query string, URL, log truy cập, sự kiện analytics hoặc thông báo lỗi. Giới hạn kích thước request và đặt **ngưỡng độ dài mật khẩu đầu vào đủ rộng** để phòng lạm dụng tài nguyên, không tùy tiện cắt mật khẩu của người dùng. Đặc biệt, `trim`, chuyển chữ thường hoặc chuẩn hóa Unicode của **mật khẩu** chỉ ở bước đăng nhập có thể làm mật khẩu không khớp hoặc tạo trường hợp hai chuỗi khác nhau được coi là một. Cần chọn và giữ nhất quán chính sách xử lý mật khẩu từ lúc tạo hash.

Định danh đăng nhập (ví dụ email) có thể có quy tắc chuẩn hóa riêng, ổn định và được áp dụng giống nhau khi đăng ký lẫn tìm kiếm. Việc chuẩn hóa định danh **không được áp dụng nguyên xi cho mật khẩu**.

### 3.2. Tra cứu tài khoản

Ứng dụng tra cứu bản ghi chứa hash theo định danh. Không nên trả `404 - tài khoản không tồn tại` trong khi mật khẩu sai lại trả `401 - sai mật khẩu`, vì hành vi đó hỗ trợ *user enumeration* (thu thập danh sách tài khoản hợp lệ). Có thể dùng thông điệp chung như **“Thông tin đăng nhập không hợp lệ”** với cả hai trường hợp; không để lộ chi tiết qua mã lỗi công khai, tiêu đề phản hồi hoặc API phụ.

Nếu tài khoản không tồn tại, việc bỏ qua hoàn toàn KDF sẽ có xu hướng nhanh hơn đường xử lý mật khẩu sai của tài khoản thật. Một biện pháp giảm khác biệt thời gian là gọi `verify` với **dummy hash hợp lệ được tạo sẵn** và cùng lớp chi phí hiện hành, rồi luôn trả thất bại. Biện pháp này chỉ làm giảm tín hiệu thời gian, **không bảo đảm thời gian hoàn toàn giống nhau** trong mọi điều kiện. Rate limit phải có để kẻ tấn công không biến bước dummy KDF thành công cụ cạn kiệt CPU/RAM.

### 3.3. Xác minh hash

Hãy truyền nguyên chuỗi hash lưu trữ và mật khẩu người dùng vừa nhập cho API xác minh của thư viện. API sẽ thực hiện KDF đúng tham số và kiểm tra tương ứng. Một hàm so sánh hằng thời gian riêng chỉ cần thiết nếu bạn buộc phải xử lý giá trị xác thực nhị phân cấp thấp; với Argon2id, bcrypt, scrypt hoặc PBKDF2, nên dùng **API verify chuyên dụng** và các phép so sánh an toàn do thư viện cung cấp.

Đường thất bại phải xử lý riêng theo nội bộ giữa: mật khẩu không khớp, hash lưu trữ không hợp lệ, lỗi thư viện hoặc tài nguyên. Tất cả đều **fail closed** (không cấp quyền), nhưng hệ thống quan sát nội bộ cần phân biệt sự cố dữ liệu/hạ tầng với mật khẩu sai để xử lý đúng. Không ghi mật khẩu hoặc hash đầy đủ vào log.

### 3.4. Trạng thái tài khoản, MFA và cấp phiên

Sau khi mật khẩu đúng, vẫn cần kiểm tra trạng thái tài khoản (bị vô hiệu hóa, chưa đáp ứng chính sách, nghi ngờ bị chiếm quyền...), giới hạn thử xác thực và yêu cầu MFA. Nếu phải xác minh TOTP, WebAuthn hoặc yếu tố thứ hai, chỉ tạo **giao dịch xác thực tạm thời có thời hạn và quyền hạn giới hạn**, chưa cấp phiên đăng nhập đầy đủ.

Khi toàn bộ điều kiện đều đạt, ứng dụng tạo định danh phiên khó đoán bằng nguồn ngẫu nhiên mật mã, thiết lập cookie `Secure`, `HttpOnly`, `SameSite` phù hợp và thời hạn phiên hợp lý; thay mới định danh phiên sau xác thực để giảm nguy cơ *session fixation*. Tùy kiến trúc, bổ sung kiểm soát CSRF, thu hồi phiên và xác thực lại cho tác vụ nhạy cảm như đổi mật khẩu hoặc thay thiết bị MFA.

## 4. Ví dụ Python: xác minh Argon2id và nâng cấp hash

Ví dụ sau dùng thư viện `argon2-cffi`, tập trung vào **hàm xác minh của một bản ghi có sẵn**. Cấu hình chi phí chỉ mang tính minh họa, phải được benchmark với hạ tầng và tải đăng nhập thật trước khi triển khai. Các bước tra cứu, rate limit, MFA và quản lý phiên sẽ do tầng ứng dụng gọi hàm này đảm nhiệm.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB (đơn vị KiB)
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def verify_existing_hash(
    submitted_password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    """Trả (password_ok, upgraded_hash_or_none)."""
    try:
        password_hasher.verify(stored_hash, submitted_password)
    except exceptions.VerifyMismatchError:
        return False, None
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Hệ thống thực tế cần ghi metric/lỗi nội bộ không chứa secret.
        # Không tiết lộ nguyên nhân chi tiết ra phản hồi đăng nhập.
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(submitted_password)

    return True, None
```

Hàm `verify` kiểm tra trực tiếp chuỗi hash đã lưu: không cần trích salt và tự băm lại. `check_needs_rehash` đối chiếu thuật toán/tham số cũ với cấu hình hiện tại. Vì hash mới sử dụng salt mới, chuỗi hash mới sẽ khác ngay cả khi mật khẩu không thay đổi; điều đó là mong đợi.

Ở tầng ứng dụng, luồng sử dụng có thể diễn đạt bằng giả mã:

```text
nhan_login(identifier, password):
    ap_dung_rate_limit_va_gioi_han_tai_nguyen(identifier, nguon_yeu_cau)
    user = tim_tai_khoan(identifier)

    if user khong_ton_tai:
        thu_verify_voi_dummy_hash_duoc_tao_san(password)
        ghi_nhan_that_bai_khong_chua_secret()
        tra_ve_loi_dang_nhap_chung()

    password_ok, upgraded_hash = verify_existing_hash(
        password, user.password_hash
    )
    if not password_ok:
        ghi_nhan_that_bai_khong_chua_secret()
        tra_ve_loi_dang_nhap_chung()

    if not duoc_phep_tiep_tuc(user):
        tra_ve_loi_hop_ly_theo_chinh_sach_khong_lo_thong_tin()

    if upgraded_hash is not None:
        cap_nhat_hash_co_dieu_kien(user.id, user.password_hash, upgraded_hash)

    if can_mfa(user):
        bat_dau_xac_thuc_yeu_to_bo_sung_co_thoi_han()
        # Chưa tạo phiên đăng nhập đầy đủ.
    else:
        tao_phien_dang_nhap_moi()
```

Trong triển khai thực tế, `dummy_hash` là hash hợp lệ được **tạo một lần ngoài đường xử lý request**, ví dụ hash của chuỗi ngẫu nhiên không sử dụng làm mật khẩu tài khoản, rồi được nạp từ cấu hình. Không gọi `password_hasher.hash(...)` để tạo dummy mới cho **mỗi** lần đăng nhập thất bại; việc đó làm tăng chi phí server và không cải thiện bảo mật. Nếu có hash nhiều thế hệ với chi phí khác nhau, chiến lược cân bằng thời gian cần xem xét theo môi trường thực tế.

### Cập nhật an toàn khi rehash

Khi người dùng đăng nhập thành công bằng mật khẩu đúng nhưng hash cũ đã lỗi thời, có thể tạo hash mới bằng cấu hình hiện tại mà không cần yêu cầu nhập mật khẩu lần nữa. Tránh cập nhật mù vì cùng lúc người dùng có thể đã đổi mật khẩu ở thiết bị khác:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Đây là cập nhật có điều kiện (*compare-and-swap*): nếu bản hash đã đổi, truy vấn cập nhật 0 dòng và ứng dụng không được ghi đè mật khẩu mới. Tùy chính sách, hệ thống cũng có thể dùng cột phiên bản bản ghi. Bước rehash không nên trở thành điều kiện duy nhất để cấp quyền nếu lỗi cập nhật chỉ là xung đột đồng thời; cần xác định rõ cách xử lý lỗi hạ tầng, kiểm soát giao dịch và quy tắc fail closed.

Ví dụ trên hỗ trợ hash Argon2 ở định dạng mà `argon2-cffi` nhận biết. Khi di chuyển từ bcrypt, scrypt hoặc PBKDF2, ứng dụng cần chọn **verifier tương ứng với định dạng hash cũ**, xác minh thành công, sau đó mới tạo hash Argon2id mới. Không thể đổi trực tiếp một hash cũ thành hash mật khẩu mới khi không có mật khẩu gốc. Nếu không thể xác minh bản ghi cũ an toàn, dùng quy trình đặt lại mật khẩu.

## 5. Những tấn công cần phòng ngay trên đường đăng nhập

| Nguy cơ | Biểu hiện | Biện pháp ở luồng xác minh |
| --- | --- | --- |
| **Online guessing** | Thử lần lượt nhiều mật khẩu cho một tài khoản. | Rate limit theo tài khoản và các tín hiệu bổ sung, tăng kiểm soát theo rủi ro, MFA, cảnh báo. |
| **Credential stuffing** | Thử cặp email–mật khẩu đã lộ ở dịch vụ khác. | Kiểm soát bất thường, MFA, phát hiện mật khẩu bị lộ; không chỉ giới hạn theo IP. |
| **User enumeration** | Dò xem tài khoản tồn tại qua thông báo hoặc thời gian đáp ứng. | Lỗi xác thực chung, đường xử lý tương đương khi tài khoản không tồn tại, kiểm tra cả API khôi phục tài khoản. |
| **Offline guessing** | DB chứa hash bị đánh cắp và đối thủ thử ứng viên cục bộ. | Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng và chi phí phù hợp; password mạnh, hạn chế quyền truy cập DB. Rate limit đăng nhập không chặn phép thử cục bộ. |
| **Denial of service** | Yêu cầu đăng nhập hàng loạt kích hoạt KDF tốn CPU/RAM. | Giới hạn tốc độ và số phép KDF đồng thời, độ dài input hợp lý, giám sát tải, kiểm soát hàng đợi. |
| **Session fixation / đánh cắp phiên** | Giữ phiên từ trước đăng nhập hoặc lợi dụng cookie không an toàn. | Đổi định danh phiên khi xác thực, cookie bảo vệ, TLS, quản lý hạn và thu hồi phiên. |
| **Lộ bí mật qua log** | Body request, mật khẩu hoặc password hash xuất hiện trong nhật ký. | Loại bỏ dữ liệu nhạy cảm khỏi log, trace, analytics và thông báo lỗi; phân quyền truy cập log. |

### Rate limit cần được thiết kế nhiều lớp

Chỉ giới hạn theo địa chỉ IP dễ bị vượt qua nếu đối thủ phân tán lưu lượng; khóa tài khoản vĩnh viễn sau vài lần sai lại tạo cơ hội cho kẻ tấn công chặn người dùng hợp lệ. Có thể phối hợp ngưỡng theo tài khoản, IP/ASN, thiết bị, rủi ro và tốc độ yêu cầu; dùng trì hoãn tăng dần hoặc thử thách phù hợp thay vì áp dụng một luật đơn lẻ. Khi bật biện pháp bảo vệ, vẫn phải giữ thông điệp công khai nhất quán và cung cấp cơ chế khôi phục tài khoản an toàn.

Không gửi token phiên, JWT có quyền truy cập hoặc mật khẩu qua log và URL. Việc phát hành phiên, ghi nhớ thiết bị và khôi phục tài khoản cần có chính sách độc lập với phép kiểm tra hash.

## 6. Tính nhất quán của thuật toán và tham số

Thư viện phải hiểu **đúng phiên bản và tham số đã được dùng khi tạo hash**, vì mỗi người dùng có thể đang ở một thế hệ mật khẩu khác nhau.

| KDF | Thông tin quan trọng khi xác minh | Điểm cần chú ý |
| --- | --- | --- |
| **Argon2id** | Phiên bản, memory cost, time cost, parallelism, salt và hash. | Ưu tiên cho hệ thống mới nếu được hỗ trợ; sử dụng API verify của thư viện và nâng cấp tham số khi cần. |
| **scrypt** | `N`, `r`, `p`, salt, độ dài đầu ra và định dạng bản ghi. | Tốn bộ nhớ; phải giới hạn tài nguyên server để tránh DoS. |
| **bcrypt** | Phiên bản prefix, cost và salt tích hợp. | Nhiều triển khai chỉ xử lý **72 byte đầu** của mật khẩu; Unicode UTF-8 có thể chiếm nhiều byte/ký tự. Không tự động cắt mật khẩu hoặc thay đổi cách tiền xử lý khi di chuyển hệ thống. |
| **PBKDF2-HMAC** | PRF (ví dụ HMAC-SHA-256), số vòng, salt, độ dài đầu ra. | Không được dùng nhầm PRF hoặc số vòng giữa lưu và kiểm tra; lưu đủ metadata cho từng bản hash. |

Chi phí xác minh cao hơn làm việc thử đoán ngoại tuyến chậm hơn, nhưng cũng tiêu tốn tài nguyên hệ thống hợp lệ. Hãy benchmark theo số lần đăng nhập đồng thời và quan sát độ trễ ở tải cao. Không suy ra tham số an toàn chỉ từ thời gian chạy trên laptop cá nhân. Xem lại khuyến nghị hiện hành và nhu cầu triển khai định kỳ thay vì giữ mãi một bộ tham số.

Một số hệ thống dùng **pepper** — bí mật bổ sung lưu tách khỏi cơ sở dữ liệu, thường qua kho quản lý khóa — để tăng sức chống chịu khi chỉ bảng hash bị lộ. Nếu có pepper, mọi đường tạo và xác minh hash phải dùng **cùng một thiết kế mật mã được kiểm chứng**. Việc thiếu pepper hoặc xoay vòng khóa phải có quy trình rõ ràng; không lưu pepper ngay cạnh các bản hash và không tự nối chuỗi tùy ý vào API của KDF.

## 7. Bài tập tình huống và kiểm tra thiết kế

**Tình huống A:** Người dùng `alice@example.org` nhập đúng mật khẩu, nhưng hệ thống lưu hash Argon2id với memory cost thấp hơn cấu hình mới.

- Hàm verify đọc tham số cũ từ hash, xác minh đúng mật khẩu.
- Nếu tài khoản đủ điều kiện tiếp tục, tạo hash mới với salt và tham số hiện hành, cập nhật có điều kiện.
- Nếu có MFA, chỉ cấp phiên sau khi vượt qua MFA; hash mới không làm mất yêu cầu này.

**Tình huống B:** Người dùng đăng nhập với một email chưa từng đăng ký. Endpoint trả trong vài mili giây, trong khi mật khẩu sai của tài khoản thật trả sau hàng trăm mili giây.

- Kẻ tấn công có thể thu thập danh sách tài khoản bằng khác biệt thời gian.
- Dùng thông điệp chung, cân nhắc dummy verify với hash hợp lệ và kiểm tra toàn bộ chuỗi xử lý có thể lộ trạng thái tài khoản.
- Rate limit và giới hạn số phép KDF đồng thời để tránh lợi dụng dummy verify gây DoS.

**Tình huống C:** Ứng dụng xác minh thành công hash bcrypt của một tài khoản cũ nhưng sau đó luôn tạo phiên dù tài khoản yêu cầu MFA.

- Kiểm tra mật khẩu là **một bước** trong xác thực, không phải kết luận rằng yêu cầu đăng nhập hoàn chỉnh.
- Cần thử thách MFA trước khi cấp phiên có quyền truy cập; có thể nâng cấp hash khi còn mật khẩu ngay sau bước verify.

### Checklist kiểm tra trước khi đưa vào production

- [ ] Đường xác minh sử dụng thư viện KDF chuyên dụng với salt và metadata chính xác; không tự so sánh hash thủ công.
- [ ] Password được xử lý nhất quán giữa tạo và xác minh hash; không tự cắt, trim, đổi chữ hoa/thường hoặc log mật khẩu.
- [ ] Lỗi xác thực không tiết lộ tài khoản có tồn tại hay không qua message, response, endpoint phụ hoặc chênh lệch thời gian dễ khai thác.
- [ ] Endpoint có rate limit đa tín hiệu, ngưỡng kích thước đầu vào và giới hạn phép KDF đồng thời.
- [ ] Hash cũ được verify bằng đúng thuật toán cũ và chỉ nâng cấp sau khi mật khẩu đúng; cập nhật hash có điều kiện để tránh xung đột.
- [ ] Tài khoản bị hạn chế và bước MFA được kiểm tra trước khi cấp phiên; phiên mới được bảo vệ và có khả năng thu hồi.
- [ ] Log/metric giúp phân biệt đăng nhập sai, hash lỗi và sự cố hạ tầng mà không lộ secret.
- [ ] Có kế hoạch phản ứng khi nghi ngờ dữ liệu hash bị lộ hoặc phát hiện credential stuffing.

## 8. Ghi nhớ

Xác minh đăng nhập an toàn bắt đầu bằng **KDF verify đúng định dạng hash đã lưu** nhưng chỉ hoàn thành sau khi ứng dụng kiểm tra đủ trạng thái tài khoản, yếu tố xác thực bổ sung và chính sách phiên. Salt và KDF làm giảm tốc độ dò đoán ngoại tuyến; rate limit và giám sát bảo vệ trước dò đoán trực tuyến; MFA và phiên an toàn giảm hậu quả nếu mật khẩu bị lộ. Mỗi lần xác minh mật khẩu thành công cũng là cơ hội nâng cấp hash cũ một cách an toàn, giúp hệ thống cải thiện mức bảo vệ mà không cần biết hoặc lưu mật khẩu gốc.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thông điệp lỗi, bảo vệ luồng đăng nhập và kiểm soát xác thực.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDF, salt, pepper và nâng cấp hash.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ phiên sau đăng nhập.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html): thực hành xác thực và quản lý mật khẩu.
