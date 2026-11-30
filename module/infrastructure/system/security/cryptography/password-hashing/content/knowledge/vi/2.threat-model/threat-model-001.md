# Database bị lộ: mô hình đe dọa đối với password hashing

## 1. Tình huống cần phòng vệ

Giả sử một dịch vụ bị tấn công SQL injection, tài khoản đọc cơ sở dữ liệu bị chiếm, bản sao lưu bị tải nhầm lên nơi công khai hoặc một nhân sự có quyền truy cập xuất trái phép bảng `users`. Kẻ tấn công lấy được các bản ghi tài khoản, trong đó có cột `password_hash`. Câu hỏi cốt lõi là: **từ bản sao cơ sở dữ liệu, kẻ tấn công có thể tìm lại mật khẩu thật của người dùng đến mức nào?**

Trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu của password hashing là giảm thiệt hại khi dữ liệu xác thực bị lộ và hỗ trợ xác minh mật khẩu mà máy chủ không phải lưu mật khẩu dạng rõ. Bài này tập trung vào ranh giới tin cậy bị phá vỡ khi **database bị lộ**, đặc biệt là nguy cơ **dò đoán mật khẩu ngoại tuyến (offline password cracking)**.

Một bản ghi giả định:

```text
user_id       = 1042
email         = linh@example.test
password_hash = $argon2id$v=19$m=65536,t=3,p=1$[salt_base64]$[hash_base64]
```

Đây là định dạng minh họa, không phải hash hợp lệ để dùng kiểm thử. Với định dạng PHC của Argon2id, thuật toán, phiên bản, tham số, salt và giá trị hash được đóng gói cùng nhau. **Salt và tham số không cần giữ bí mật**; thiết kế vẫn phải an toàn khi kẻ tấn công đọc được chúng.

### Tài sản, quyền của kẻ tấn công và ranh giới

| Thành phần | Giả định trong tình huống chính | Hệ quả |
| --- | --- | --- |
| Database và bản sao lưu | Kẻ tấn công đọc được bảng người dùng, hash, salt, tham số và có thể cả email | Có dữ liệu để kiểm thử các mật khẩu đoán được mà không cần gọi API đăng nhập |
| Ứng dụng đang chạy | Chưa giả định bị chiếm quyền thực thi mã | Chưa có quyền tự động đọc biến môi trường, secret manager hoặc bộ nhớ tiến trình |
| Mật khẩu gốc | Không lưu dạng rõ trong database | Kẻ tấn công phải đoán và xác minh từng ứng viên |
| Pepper, nếu có | Được giữ ở nơi riêng với database, chưa bị lộ | Có thể làm tăng rào cản trước kịch bản chỉ lộ database |
| Phiên đăng nhập, token, khóa API | Không mặc nhiên nằm trong phạm vi dữ liệu đã lộ | Phải đánh giá riêng nếu database cũng chứa token, phiên hoặc dữ liệu nhạy cảm khác |

**Giới hạn quan trọng:** mô hình ở đây chủ yếu là *đọc được database*. Nếu kẻ tấn công đồng thời kiểm soát ứng dụng, có thể sửa bản ghi, đọc pepper hoặc quan sát mật khẩu lúc người dùng đăng nhập, các biện pháp bảo vệ cần được đánh giá lại. Password hashing không xử lý mọi hậu quả của một vụ lộ dữ liệu.

## 2. Vì sao dữ liệu hash bị lộ vẫn nguy hiểm?

Một hàm password hashing nhận mật khẩu, salt và tham số chi phí, sau đó tạo giá trị có thể dùng để kiểm tra mật khẩu về sau. Không có thao tác «giải mã hash» để lấy lại mật khẩu. Tuy nhiên, kẻ tấn công có thể **đoán mật khẩu, chạy lại thuật toán và đối chiếu kết quả**.

```mermaid
flowchart TD
    A["Kẻ tấn công có bản sao database"] --> B["Đọc thuật toán, tham số, salt và hash"]
    B --> C["Lập danh sách mật khẩu ứng viên"]
    C --> D["Tính password hash cho từng ứng viên"]
    D --> E{"Kết quả có khớp?"}
    E -->|Không| C
    E -->|Có| F["Biết một mật khẩu có thể đăng nhập"]
    F --> G["Thử đăng nhập hoặc tái sử dụng trên dịch vụ khác"]
```

Các cách tạo ứng viên thường gặp gồm từ điển mật khẩu phổ biến, dữ liệu mật khẩu từ các vụ rò rỉ trước, biến thể tên/ngày tháng, mẫu bàn phím và tổ hợp có quy tắc. Kẻ tấn công thường ưu tiên **mật khẩu có xác suất xuất hiện cao**, nên tốc độ thử và chất lượng mật khẩu cùng ảnh hưởng đến kết quả.

| Đặc điểm | Dò đoán trực tuyến (online) | Dò đoán ngoại tuyến (offline) sau khi database bị lộ |
| --- | --- | --- |
| Nơi thử mật khẩu | API/form đăng nhập của dịch vụ | Máy tính hoặc hạ tầng do kẻ tấn công kiểm soát |
| Giới hạn tốc độ đăng nhập | Có thể chặn, làm chậm hoặc khóa tạm | **Không áp dụng trực tiếp** cho phép thử trên bản sao hash |
| CAPTCHA, cảnh báo IP lạ | Có thể hỗ trợ | Không quan sát được phép thử ngoại tuyến |
| Yếu tố quyết định chi phí một phép thử | Độ trễ và chính sách của dịch vụ | Thuật toán, tham số, phần cứng và quyền truy cập secret bổ sung |
| MFA | Có thể chặn truy cập tài khoản khi chỉ biết mật khẩu | Không làm cho mật khẩu đã lưu dưới dạng hash khó đoán hơn |

Tốc độ dò đoán phụ thuộc thuật toán, tham số, bộ nhớ, khả năng song song và phần cứng của kẻ tấn công. Công thức trực quan là:

```text
thời gian ước tính ≈ số ứng viên cần thử / số phép thử mỗi giây
```

Đây chỉ là mô hình chi phí đơn giản; thực tế các ứng viên **không được thử ngẫu nhiên với xác suất bằng nhau**. Mật khẩu yếu có thể bị đoán rất sớm dù tổng không gian mật khẩu lớn. Không nên dùng một con số «mất bao nhiêu năm để crack» làm cam kết bảo mật.

### Tác hại tiếp theo khi đoán được mật khẩu

- **Chiếm tài khoản tại dịch vụ bị lộ:** đặc biệt nếu tài khoản không có MFA hoặc có thêm lỗ hổng trong luồng đăng nhập.
- **Credential stuffing ở dịch vụ khác:** người dùng tái sử dụng cùng mật khẩu có thể bị ảnh hưởng dù dịch vụ gốc đã khóa tài khoản.
- **Rủi ro leo thang:** tài khoản quản trị, tài khoản nhân viên hoặc quyền truy cập liên kết có thể tạo hậu quả lớn hơn.
- **Lộ dữ liệu ngoài mật khẩu:** email, thông tin cá nhân và các trường khác trong database đã bị đánh cắp từ trước; password hashing không «che» được phần dữ liệu đó.

## 3. Vì sao phải dùng password hashing chuyên dụng?

Ba cách lưu trữ sau có tính chất khác nhau:

| Cách lưu | Khả năng bảo vệ khi database bị lộ |
| --- | --- |
| Mật khẩu dạng rõ (`plaintext`) | Lộ ngay mật khẩu; không cần dò đoán |
| Mã hóa có thể giải mã, ví dụ AES | Nếu khóa giải mã cũng bị lộ, mật khẩu có thể được khôi phục hàng loạt; phải quản trị khóa và không đáp ứng nhu cầu chỉ xác minh |
| Hàm hash nhanh như SHA-256, SHA-512, MD5, kể cả có salt | Không trực tiếp lộ mật khẩu, nhưng phần cứng có thể thử rất nhiều ứng viên; không phù hợp làm cơ chế lưu mật khẩu độc lập |
| Password hashing thích ứng như Argon2id, scrypt, bcrypt, PBKDF2 | Mỗi lần đoán phải trả một chi phí có chủ đích; mức chống chịu phụ thuộc thuật toán, cấu hình và chất lượng mật khẩu |

Password hashing khác mã hóa thông thường ở **mục đích**: ứng dụng chỉ cần kiểm tra «mật khẩu người dùng vừa nhập có đúng không?», không cần khôi phục mật khẩu cũ. Khi quên mật khẩu, hệ thống nên triển khai **đặt lại mật khẩu** có xác thực, không cung cấp chức năng «xem lại mật khẩu cũ».

### Salt độc lập cho từng mật khẩu

Salt là chuỗi ngẫu nhiên sinh bằng **bộ sinh số ngẫu nhiên mật mã (CSPRNG)**, thông thường ít nhất 16 byte, và khác nhau cho từng lần tạo hash. Thư viện password hashing đáng tin cậy thường tự sinh và lưu salt trong chuỗi hash.

Salt giải quyết hai vấn đề:

1. Hai tài khoản chọn cùng mật khẩu sẽ có hash khác nhau nếu salt khác nhau; kẻ tấn công khó nhận biết điều này chỉ bằng cách so hash.
2. Kẻ tấn công không thể dùng nguyên một bảng hash tính sẵn cho mọi người dùng; phải tính lại cho từng salt.

**Salt không phải mật khẩu thứ hai** và không thay thế một thuật toán có chi phí cao. Salt cố định chung toàn hệ thống, salt đoán được hoặc salt tự tạo bằng timestamp không đáp ứng mục tiêu ngẫu nhiên và độc lập.

### Chi phí tính toán và bộ nhớ

Thuật toán chuyên dụng có tham số điều chỉnh để mỗi phép thử đủ tốn kém. Argon2id và scrypt còn yêu cầu lượng bộ nhớ đáng kể, làm giảm lợi thế của hạ tầng thử song song chuyên dụng. Khi máy chủ mạnh hơn, có thể tăng chi phí cho các hash mới và nâng cấp hash cũ dần.

Chi phí luôn có đánh đổi: người dùng thật cũng phải chờ phép xác minh và máy chủ phải cấp CPU/RAM cho các yêu cầu đăng nhập. Nếu đặt cấu hình vượt sức chịu tải, kẻ tấn công có thể tạo nhiều yêu cầu đăng nhập và gây cạn tài nguyên. Vì vậy phải đo trên **phần cứng triển khai thực**, giới hạn đồng thời và theo dõi độ trễ, bộ nhớ.

### Pepper: lớp bí mật bổ sung ngoài database

Pepper là bí mật dùng chung hoặc theo phiên bản được giữ **ngoài database** (ví dụ secret manager/HSM). Khi triển khai đúng, việc chỉ đánh cắp bản sao database chưa đủ để tự xác minh các mật khẩu đoán được mà không có pepper. Pepper là **lớp tăng cường**, không thay thế salt riêng hay Argon2id/scrypt phù hợp.

Cần thiết kế cách đưa pepper vào phép tính bằng cơ chế mật mã được kiểm chứng, quản lý truy cập tới secret, xoay vòng khóa và phục hồi khi secret lộ. Nếu pepper bị mất mà không còn cách kiểm tra mật khẩu cũ, có thể phải yêu cầu đặt lại mật khẩu; nếu pepper bị đọc cùng ứng dụng, lợi ích trước tình huống mở rộng sẽ giảm nhiều.

## 4. Chọn thuật toán khi giả định database có thể bị đọc trộm

| Thuật toán | Đặc tính đáng chú ý | Khi nào cân nhắc |
| --- | --- | --- |
| **Argon2id** | Có tham số bộ nhớ (`m`), số lượt (`t`), mức song song (`p`); kết hợp các ưu điểm bảo vệ trước nhiều kiểu tấn công | **Lựa chọn ưu tiên** cho hệ thống mới khi thư viện và hạ tầng cho phép |
| **scrypt** | Memory-hard, cấu hình bằng `N`, `r`, `p` | Thay thế tốt khi Argon2id chưa sẵn có |
| **bcrypt** | Được dùng rộng rãi, có tham số `cost`; giới hạn đầu vào thường là **72 byte** và có khác biệt xử lý chuỗi theo thư viện | Hệ thống cũ đang dùng đúng cách; cần kiểm tra giới hạn byte, Unicode và lộ trình nâng cấp |
| **PBKDF2-HMAC** | Tăng chi phí bằng số vòng lặp, không memory-hard tương tự Argon2id/scrypt | Khi cần tương thích môi trường hoặc yêu cầu chuẩn/phê duyệt mật mã cụ thể, ví dụ cấu hình FIPS |

Không có một cấu hình tối ưu cho mọi dịch vụ. Nên tham khảo khuyến nghị bảo mật đang được duy trì, đặt **mức sàn** phù hợp rồi benchmark trên máy chủ thực tế, bao gồm tải cao điểm và khả năng bị gọi nhiều lần. Giới hạn độ dài đầu vào hợp lý cũng cần được kiểm soát để tránh bị lạm dụng tài nguyên, đồng thời không âm thầm cắt mật khẩu người dùng.

Ví dụ cấu hình Argon2id để **minh họa cách khai báo** (không phải tham số mặc định bắt buộc cho mọi hệ thống):

```text
variant = Argon2id
memory  = 65536 KiB (64 MiB)
time    = 3 passes
lanes   = 1
salt    = 16 byte ngẫu nhiên, riêng cho mỗi hash
output  = 32 byte
```

Khi đánh giá, đo ít nhất thời gian xác minh ở phân vị cao, mức RAM khi nhiều yêu cầu chạy đồng thời và số phép xác minh mà hệ thống chấp nhận mỗi giây. Nếu nâng cấu hình, cập nhật hash sau lần đăng nhập thành công thay vì cố «chuyển đổi» chuỗi hash cũ mà không có mật khẩu gốc.

## 5. Ví dụ luồng xác minh và nâng cấp hash an toàn

Ví dụ Python dùng thư viện `argon2-cffi`. Thư viện tự tạo salt ngẫu nhiên và lưu tham số trong chuỗi hash. Các giá trị cấu hình trong ví dụ cần được kiểm chứng bằng benchmark và chính sách bảo mật thực tế.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def create_password_hash(password: str) -> str:
    # Dùng khi đăng ký hoặc đặt lại mật khẩu.
    return ph.hash(password)


def verify_and_maybe_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        ph.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        # Ứng dụng trả về thông báo đăng nhập thất bại chung.
        return False, None

    # Chỉ sau khi mật khẩu đã đúng mới có thể tạo lại hash
    # bằng cấu hình hiện tại, với một salt mới.
    upgraded_hash = (
        ph.hash(candidate_password)
        if ph.check_needs_rehash(stored_hash)
        else None
    )
    return True, upgraded_hash
```

Luồng ứng dụng:

1. Khi **đăng ký/đặt lại mật khẩu**, kiểm tra chính sách đầu vào, gọi `create_password_hash` và chỉ lưu chuỗi hash (không lưu mật khẩu gốc, kể cả trong log).
2. Khi **đăng nhập**, truy vấn hash của tài khoản và gọi `verify_and_maybe_upgrade`; thư viện xác minh dựa trên thuật toán, salt và tham số **đã ghi trong chính hash cũ**.
3. Nếu đúng và có `upgraded_hash`, cập nhật bản ghi một cách an toàn, nên có điều kiện chỉ thay thế nếu hash cũ vẫn là hash vừa kiểm tra để tránh ghi đè cập nhật đồng thời.
4. Nếu sai, trả lỗi đăng nhập chung; áp dụng giới hạn tốc độ, giám sát, MFA và biện pháp chống liệt kê tài khoản ở tầng dịch vụ.

Ví dụ giả định kho dữ liệu chỉ lưu trường `password_hash`. Trong ứng dụng thật còn cần kiểm soát thời điểm cấp session, hạn chế truy cập dữ liệu, xử lý lỗi và không đưa mật khẩu vào telemetry. **Không tự viết thuật toán Argon2id**, không tự mã hóa «thêm một lần nữa» bằng công thức tùy tiện và không so sánh hash bằng logic tự tạo khi thư viện đã có hàm xác minh.

Với tài khoản cũ dùng bcrypt hoặc PBKDF2, hệ thống cần nhận diện rõ thuật toán từ metadata/định dạng hash, xác minh bằng trình xử lý tương thích rồi tạo hash mới bằng Argon2id sau khi người dùng đăng nhập thành công. Không thể nâng cấp một hash SHA-256 hoặc bcrypt thành Argon2id với mật khẩu gốc chưa biết mà vẫn giữ được khả năng xác minh như cũ.

## 6. Phòng vệ theo từng giai đoạn tấn công

| Giai đoạn | Biện pháp | Giới hạn cần hiểu |
| --- | --- | --- |
| Trước khi dữ liệu bị lấy | Giảm quyền đọc database, tách tài khoản dịch vụ, vá lỗi injection, quản lý secret, mã hóa và kiểm soát quyền truy cập backup, giám sát xuất dữ liệu | Cần giảm xác suất lộ dữ liệu ngay từ đầu |
| Kẻ tấn công đã có hash và salt | Argon2id/scrypt cấu hình phù hợp, salt ngẫu nhiên từng hash, mật khẩu khó đoán, pepper tách biệt nếu triển khai được | Làm mỗi phép đoán đắt hơn; không bảo đảm mọi mật khẩu đều không thể bị tìm ra |
| Kẻ tấn công thử dùng mật khẩu đã đoán được | MFA/chống phishing, giới hạn thử đăng nhập, phát hiện đăng nhập bất thường, quản lý phiên, cảnh báo người dùng | Không xóa được mật khẩu gốc khỏi các vụ lộ trước hoặc dịch vụ khác |
| Sau khi xác nhận sự cố | Khoanh vùng, xử lý lỗ hổng, đánh giá dữ liệu bị đọc, vô hiệu hóa token nếu liên quan, thông báo và đặt lại mật khẩu theo mức độ rủi ro | Đổi thuật toán cho hash tương lai không ngay lập tức vô hiệu hóa mật khẩu đã bị đoán |

**Mã hóa dữ liệu lưu trữ (encryption at rest)** hữu ích khi ổ đĩa hoặc file backup bị lấy mà không có khóa. Nhưng nếu kẻ tấn công xuất dữ liệu qua tài khoản database đã được cấp quyền đọc, dữ liệu có thể đã được giải mã lúc truy xuất. Biện pháp này bổ sung cho password hashing, không thay thế nó.

**MFA** bảo vệ bước đăng nhập tiếp theo, trong khi password hashing bảo vệ mức độ khó tìm được mật khẩu từ dữ liệu đánh cắp. Hai biện pháp cần đi cùng nhau, đặc biệt vì người dùng có thể tái sử dụng mật khẩu ở nơi khác.

## 7. Diễn tập ứng phó khi phát hiện database bị lộ

Giả sử đội vận hành xác nhận bản sao bảng người dùng đã bị tải ra ngoài. Quy trình cần giải quyết cả **nguồn rò rỉ** và **nguy cơ mật khẩu bị đoán**:

1. **Chặn và lưu bằng chứng:** khóa/giới hạn đường truy cập đang bị khai thác, cô lập tài khoản bị lạm dụng và giữ log, mốc thời gian, bản sao cấu hình cần cho điều tra.
2. **Xác định phạm vi:** trường nào bị lấy, hash đang dùng thuật toán gì, có salt riêng hay không, chi phí được đặt bao nhiêu, có mật khẩu dạng rõ/token/session/pepper bị lộ không; kiểm tra cả backup và môi trường phụ.
3. **Đánh giá nguy cơ từng nhóm:** ưu tiên hash nhanh/legacy, mật khẩu yếu theo dữ liệu kiểm tra hợp pháp của hệ thống, tài khoản có đặc quyền và người dùng không có MFA. Không cần và không nên tự xuất/kiểm tra mật khẩu thật của người dùng để «đánh giá».
4. **Giảm rủi ro truy cập:** tăng giám sát đăng nhập bất thường, hạn chế đăng nhập đáng ngờ, buộc xác minh bổ sung khi phù hợp và thu hồi phiên/token nếu bằng chứng cho thấy chúng cũng bị lộ.
5. **Thông báo và phục hồi tài khoản:** triển khai đặt lại mật khẩu có kiểm soát khi mức độ rủi ro đòi hỏi, cảnh báo về tái sử dụng mật khẩu và phishing; tuân thủ quy trình thông báo sự cố và yêu cầu pháp lý áp dụng.
6. **Khắc phục dài hạn:** chuyển hash yếu sang thuật toán thích hợp, có cơ chế nâng cấp khi đăng nhập hoặc khi đặt lại mật khẩu; benchmark, điều chỉnh chi phí và rà soát quyền truy cập/backup.

Đừng kết luận «database bị lộ nhưng chỉ có hash nên không sao». Cũng không nên kết luận «mọi mật khẩu đã bị giải ra». Mức độ thiệt hại cần đánh giá từ **thuật toán, tham số, salt, chất lượng mật khẩu, bí mật bổ sung và những dữ liệu khác bị truy cập**.

## 8. Tình huống so sánh để tự đánh giá

Một hệ thống có 50.000 tài khoản phát hiện bảng `users` bị sao chép. Nhóm A lưu `SHA256(password)`; nhóm B lưu `bcrypt` với salt riêng và cấu hình cũ; nhóm C lưu Argon2id với salt riêng và cấu hình đã được benchmark. Trong cả ba nhóm, một số người dùng chọn mật khẩu phổ biến.

| Câu hỏi | Nhóm A | Nhóm B | Nhóm C |
| --- | --- | --- | --- |
| Có thể thử mật khẩu ngoại tuyến khi chỉ biết bản dump? | Có | Có | Có |
| Chi phí mỗi phép thử | Thấp, hash quá nhanh | Cao hơn SHA-256 tùy cost | Có chủ đích về CPU và RAM, tùy tham số |
| Salt riêng hỗ trợ gì? | Nếu không có thì không hỗ trợ; hai hash giống nhau có thể lộ trùng mật khẩu | Hạn chế hash trùng và bảng tính sẵn | Tương tự, bắt buộc đi cùng chi phí phù hợp |
| Hành động kỹ thuật ưu tiên | Ngừng tạo hash SHA-256, lập kế hoạch chuyển đổi và reset phù hợp | Kiểm tra cost, giới hạn 72 byte, cân nhắc nâng cấp | Benchmark và cập nhật tham số, đánh giá tải và chính sách mật khẩu |

Nhận xét: nhóm C có cơ chế phòng vệ tốt hơn **nếu cấu hình đủ mạnh và triển khai đúng**, nhưng tài khoản có mật khẩu như `123456` vẫn dễ trở thành ứng viên đầu tiên bị thử. Thuật toán tốt không sửa được mật khẩu dễ đoán hoặc việc dùng lại mật khẩu ở nhiều nơi.

### Câu hỏi kiểm tra

1. Nếu salt được lưu cùng hash, tại sao salt vẫn hữu ích khi database bị đánh cắp?
2. Vì sao giới hạn 5 lần đăng nhập/phút không làm chậm chương trình đang thử mật khẩu trực tiếp trên bản sao database?
3. Khi đổi cấu hình Argon2id, có thể biến đổi toàn bộ hash cũ sang hash mới mà không cần mật khẩu thật không? Vì sao?
4. Nếu hash được bảo vệ bởi Argon2id nhưng token đăng nhập cũng nằm trong phần dữ liệu bị lấy, nguy cơ bổ sung là gì?
5. Pepper giúp gì trong tình huống chỉ bị lộ database, và khi nào tác dụng đó mất đi?

**Điểm cần ghi nhớ:** thiết kế password hashing phải được đánh giá với giả định kẻ tấn công *có thể đọc toàn bộ hash, salt và tham số*. Salt riêng ngăn dùng lại kết quả tính sẵn; password hashing có chi phí phù hợp làm việc đoán mật khẩu tốn kém; mật khẩu khó đoán, MFA, kiểm soát truy cập và ứng phó sự cố giúp giảm thiệt hại còn lại.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — nguyên tắc chọn thuật toán, salt, pepper và điều chỉnh chi phí.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — mô tả Argon2 và tham số thiết kế.
