# Offline guessing: dò đoán mật khẩu ngoại tuyến

## 1. Bối cảnh và mục tiêu học tập

Trong **mô hình đe dọa** của hệ thống đăng nhập, *offline guessing* (dò đoán ngoại tuyến) là tình huống kẻ tấn công lấy được dữ liệu dùng để xác minh mật khẩu, rồi thử các mật khẩu ứng viên trên máy do chúng kiểm soát. Mỗi lần thử không cần gửi yêu cầu đến máy chủ đăng nhập. Vì thế, giới hạn số lần đăng nhập, CAPTCHA hay khóa tài khoản **không giới hạn trực tiếp** tốc độ dò ngoại tuyến.

Bài học này thuộc chủ đề **password hashing**: lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, đồng thời lựa chọn và điều chỉnh Argon2id, scrypt, bcrypt hoặc PBKDF2.

Sau bài này, bạn có thể:

- Mô tả tài sản, ranh giới tin cậy, năng lực đối thủ và chuỗi sự kiện dẫn đến dò mật khẩu ngoại tuyến.
- Giải thích vì sao salt, thuật toán băm chậm và chi phí bộ nhớ làm tăng giá thử đoán, nhưng không thể biến mật khẩu yếu thành mật khẩu mạnh.
- Phân biệt vai trò của password hashing, mã hóa, pepper, MFA và các biện pháp chống dò trực tuyến.
- Thiết kế lưu trữ, xác minh, nâng cấp hash và ứng phó khi cơ sở dữ liệu thông tin xác thực bị lộ.

## 2. Kịch bản: cơ sở dữ liệu xác thực bị lộ

Giả sử một dịch vụ học tập lưu mỗi tài khoản với `user_id`, `email` và `password_hash`. Do sao lưu bị công khai, SQL injection, tài khoản quản trị cơ sở dữ liệu bị chiếm quyền hoặc nhân viên nội bộ lạm dụng quyền, kẻ tấn công tải được bảng người dùng. Dù ứng dụng **không lưu mật khẩu nguyên văn**, đối thủ vẫn có thể đoán mật khẩu bằng cách lặp lại phép tính xác minh trên dữ liệu đã đánh cắp.

**Tài sản cần bảo vệ** là mật khẩu của người dùng, khả năng truy cập tài khoản, và các tài khoản ở dịch vụ khác nếu người dùng tái sử dụng mật khẩu. **Ranh giới tin cậy bị vượt qua** khi bản ghi xác thực chuyển từ kho lưu trữ do dịch vụ kiểm soát sang thiết bị của đối thủ.

| Thành phần | Giả định trong mô hình |
| --- | --- |
| Điểm bắt đầu | Kẻ tấn công có bản sao bảng người dùng hoặc bản sao lưu chứa password hash. |
| Dữ liệu có thể bị lộ | Tên tài khoản, thuật toán, salt, tham số chi phí và giá trị hash. Những thông tin này **không được coi là bí mật**. |
| Năng lực của đối thủ | Tạo danh sách mật khẩu ứng viên, dùng CPU/GPU, phân phối phép thử và chạy không cần kết nối tới máy chủ nạn nhân. |
| Điều kiện ngoài phạm vi | Không giả định đối thủ đã chiếm máy chủ ứng dụng, có khóa pepper được giữ riêng, hoặc vượt qua MFA. Nếu các điều kiện này thay đổi, cần đánh giá lại. |
| Mục tiêu | Tìm một mật khẩu ứng viên cho kết quả xác minh khớp với hash đã lấy được. |
| Hậu quả | Đăng nhập trái phép khi không có lớp bảo vệ đủ mạnh, chiếm tài khoản, và thử mật khẩu bị lộ ở dịch vụ khác. |

**Diễn biến điển hình (khi không có pepper bí mật):**

```mermaid
flowchart TD
    A["Bản sao dữ liệu xác thực bị lộ"] --> B["Đọc hash, salt và tham số KDF"]
    B --> C["Chọn mật khẩu ứng viên"]
    C --> D["Tính KDF ứng viên với salt và tham số"]
    D --> E{"Kết quả khớp?"}
    E -- "Không" --> C
    E -- "Có" --> F["Tìm được mật khẩu ứng viên"]
    F --> G["Có thể thử đăng nhập hoặc tái sử dụng ở nơi khác"]
```

Không cần “giải mã” hash. Kẻ tấn công chỉ cần tính lại cùng hàm với cùng salt và tham số, sau đó so sánh kết quả. Với mật khẩu người dùng thường chọn theo thói quen, việc thử những ứng viên phổ biến trước làm cho mức độ khó phụ thuộc lớn vào **phân bố mật khẩu thực tế**, không chỉ vào độ dài hoặc kích thước chuỗi hash.

### Phân biệt với dò đoán trực tuyến

| Tiêu chí | Online guessing | Offline guessing |
| --- | --- | --- |
| Vị trí kiểm tra | Endpoint đăng nhập của dịch vụ | Máy của kẻ tấn công |
| Điều kiện cần | Có thể gửi yêu cầu xác thực | Có dữ liệu xác minh mật khẩu bị lộ |
| Điểm giới hạn tốc độ | Rate limit, độ trễ mạng, khóa tài khoản, giám sát | Giá tính toán và bộ nhớ của mỗi phép thử, phần cứng và ngân sách của đối thủ |
| Dấu hiệu quan sát | Thường có log đăng nhập thất bại | Thường không có log từ các phép thử cục bộ |
| Kiểm soát chính | Giới hạn tốc độ, chống tự động hóa, MFA, cảnh báo | KDF chuyên dụng có chi phí phù hợp, salt riêng, mật khẩu khó đoán, bảo vệ dữ liệu xác thực |

MFA giúp ngăn chiếm tài khoản sau khi mật khẩu bị đoán đúng, nhưng không ngăn đối thủ tìm ra mật khẩu từ một bản hash bị lộ. Tương tự, rate limit vẫn rất cần thiết cho **luồng đăng nhập**, song không thay thế được password hashing an toàn.

## 3. Vì sao dùng hash thông thường vẫn chưa đủ?

Mã hóa đối xứng lưu một giá trị có thể khôi phục bằng khóa; vì thế lưu mật khẩu người dùng dưới dạng ciphertext tạo thêm nguy cơ lộ khóa giải mã. **Password hashing** dùng một hàm dẫn xuất khóa từ mật khẩu (*password-based key derivation function*, KDF) để tạo giá trị xác minh một chiều. Khi đăng nhập, hệ thống tính lại hoặc gọi hàm kiểm tra với mật khẩu vừa nhập; ứng dụng không cần khôi phục mật khẩu gốc.

Một hàm băm mật mã thông thường như SHA-256 rất nhanh, đúng với mục tiêu của nó khi xử lý tệp và kiểm tra toàn vẹn. Nhưng tốc độ đó cũng giúp đối thủ thử rất nhiều mật khẩu sau khi có bản hash. Chỉ viết `SHA256(password)` hoặc `SHA256(salt || password)` **không phải** phương án lưu mật khẩu đủ an toàn. Sử dụng thư viện password hashing chuyên dụng, thay vì tự chế nhiều vòng băm hoặc tự ghép các phép mã hóa.

### Salt: công khai nhưng phải khác nhau cho từng bản hash

Salt là chuỗi ngẫu nhiên được tạo riêng cho mỗi lần băm mật khẩu, thường dùng ít nhất 16 byte từ nguồn ngẫu nhiên mật mã. Salt được lưu kèm bản hash:

```text
hash_luu = PasswordKDF(mat_khau, salt_ngau_nhien, tham_so_chi_phi)
ban_ghi  = (ten_thuat_toan, tham_so_chi_phi, salt, hash_luu)
```

Salt khiến cùng một mật khẩu của hai tài khoản vẫn cho kết quả lưu trữ khác nhau, ngăn dùng trực tiếp một bảng hash tính sẵn cho mọi salt và làm cho việc tận dụng chung phép tính giữa nhiều tài khoản kém hiệu quả hơn. **Salt không cần giấu**, cũng không ngăn đối thủ thử ứng viên đối với một tài khoản cụ thể. Salt cố định, dùng chung toàn hệ thống hoặc chọn từ dữ liệu dễ dự đoán đều là thiết kế không phù hợp.

**Pepper** là một bí mật bổ sung được giữ *ngoài* cơ sở dữ liệu hash, chẳng hạn trong hệ quản lý khóa hoặc HSM. Nếu thiết kế có pepper và cơ sở dữ liệu bị lộ nhưng pepper chưa bị lộ, đối thủ có thể gặp thêm rào cản khi kiểm tra mật khẩu ngoại tuyến. Pepper không thay thế salt hoặc KDF; việc mất hoặc xoay vòng pepper cần quy trình đã thiết kế trước, đôi khi buộc người dùng đặt lại mật khẩu. Không tự trộn pepper vào thuật toán bằng phép nối chuỗi tùy ý.

### Thời gian và chi phí mỗi phép thử

Gọi `N` là số ứng viên mà đối thủ dự định thử và `R` là số phép thử mỗi giây trên phần cứng thực tế của họ. Thời gian quét hết tập ứng viên xấp xỉ `N / R`; thời gian tìm thấy một mật khẩu cụ thể còn phụ thuộc vị trí mật khẩu ấy trong thứ tự thử.

Ví dụ **chỉ để minh họa**, với một triệu ứng viên:

- Nếu thử được 1.000.000 ứng viên/giây, quét toàn bộ mất khoảng 1 giây.
- Nếu thử được 100 ứng viên/giây, quét toàn bộ mất 10.000 giây (khoảng 2 giờ 47 phút).

Đây không phải phép đo tốc độ của SHA-256, Argon2id hay bất kỳ GPU nào. Tốc độ thật thay đổi theo thuật toán, tham số, bộ nhớ, phần cứng, khả năng song song hóa và cả số tài khoản mục tiêu. **Mật khẩu phổ biến vẫn có thể bị tìm ra rất sớm**, dù phép thử tương đối đắt. Tăng độ khó của mật khẩu và tăng chi phí mỗi phép thử là hai lớp phòng vệ bổ sung cho nhau.

## 4. Lựa chọn hàm dẫn xuất mật khẩu

| Thuật toán | Đặc điểm phòng thủ | Khi nào cân nhắc / điều cần lưu ý |
| --- | --- | --- |
| **Argon2id** | Kết hợp chi phí CPU và bộ nhớ; có tham số `m` (bộ nhớ), `t` (số lượt) và `p` (mức song song). | Lựa chọn ưu tiên cho hệ thống mới khi thư viện và môi trường hỗ trợ. Phải benchmark với tải đăng nhập thực tế. |
| **scrypt** | Dùng bộ nhớ đáng kể và khó tăng tốc ồ ạt chỉ bằng phần cứng tính toán. | Lựa chọn tốt khi Argon2id không có sẵn; điều chỉnh `N`, `r`, `p` bằng thư viện uy tín. |
| **bcrypt** | Có work factor điều khiển chi phí CPU, dùng rộng rãi và phù hợp để duy trì hệ thống cũ. | Ít yêu cầu bộ nhớ hơn Argon2id/scrypt; nhiều triển khai chỉ xử lý 72 byte đầu của mật khẩu đầu vào. Cần hiểu rõ giới hạn byte, mã hóa UTF-8 và phiên bản thư viện. |
| **PBKDF2-HMAC** | Tăng chi phí bằng số vòng lặp, có nhiều triển khai chuẩn hóa. | Hữu ích khi có yêu cầu tương thích hay tuân thủ cụ thể, nhưng ít chống tăng tốc bằng phần cứng chuyên dụng hơn các KDF cần nhiều bộ nhớ. |

KDF chuyên dụng không “bất khả phá”. Mục đích của nó là làm **mỗi phép thử đắt hơn đáng kể**. Với Argon2id và scrypt, bộ nhớ cũng là nguồn lực phải trả tiền khi đối thủ muốn chạy hàng loạt phép thử song song. Với bcrypt hoặc PBKDF2, cần cân nhắc kỹ hệ thống cũ, yêu cầu tương thích và chi phí tính toán.

Ví dụ minh họa cách đóng gói thông tin xác minh vào một chuỗi theo định dạng PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_duoc_ma_hoa>$<hash_duoc_ma_hoa>
```

Trong ví dụ, `m=65536` tương ứng 64 MiB theo đơn vị KiB, `t=3` là số lượt và `p=1` là tham số song song. Các trường salt và hash ở trên **chỉ là chỗ giữ chỗ**, không phải hash dùng được để đăng nhập. Việc lưu đủ tên thuật toán, phiên bản và tham số cho phép xác minh các bản hash cũ, đồng thời nâng cấp dần về sau.

### Điều chỉnh chi phí trên môi trường thật

Đừng sao chép một bộ tham số rồi coi đó là đáp án vĩnh viễn. Hãy chọn từ hướng dẫn bảo mật đang được duy trì (ví dụ OWASP Password Storage Cheat Sheet), benchmark trên hạ tầng thực tế và xem lại khi phần cứng hoặc mô hình đe dọa thay đổi.

1. Đặt mục tiêu độ trễ xác minh mật khẩu phù hợp trải nghiệm đăng nhập, tính cả thiết bị yếu và trường hợp tải cao.
2. Đo thời gian và bộ nhớ của từng lần hash/verify trên các máy chủ dự kiến triển khai; đo cả độ trễ ở phân vị cao khi nhiều người đăng nhập đồng thời.
3. Tính ngân sách bộ nhớ cho tác vụ đang chạy: nếu mỗi phép tính cần 64 MiB thì 100 phép tính đồng thời có thể cần khoảng 6,25 GiB chỉ cho phần bộ nhớ đó.
4. Chọn mức chi phí đủ tốn kém cho kẻ tấn công nhưng vẫn chịu được lưu lượng hợp lệ; giới hạn tài nguyên và số công việc KDF đồng thời để tránh bị lợi dụng gây cạn CPU/RAM.
5. Ghi nhận thuật toán và tham số trong bản hash, theo dõi sức tải, và lên kế hoạch nâng cấp khi giới hạn phần cứng thay đổi.

Đẩy chi phí lên cực cao có thể tự gây từ chối dịch vụ khi kẻ tấn công gửi nhiều lần đăng nhập. Vì vậy cần **cả** KDF được chỉnh hợp lý **và** cơ chế bảo vệ endpoint đăng nhập.

## 5. Thực hành: lưu, xác minh và nâng cấp Argon2id

Ví dụ Python sau dùng thư viện `argon2-cffi` với Argon2id. Tham số chỉ là **cấu hình minh họa**; trước khi dùng trong hệ thống sản xuất phải chọn và đo theo yêu cầu của hệ thống. Thư viện tự tạo salt ngẫu nhiên cho từng lần gọi `hash`.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    return hasher.hash(password)

def verify_and_upgrade(
    password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

Trong luồng đăng nhập, ứng dụng lấy `stored_hash` của tài khoản, kiểm tra bằng `verify_and_upgrade`, rồi chỉ tạo phiên đăng nhập nếu kết quả xác minh thành công và các kiểm soát xác thực khác (nếu có) đều đạt. Nếu nhận được `new_hash`, cập nhật bản ghi bằng thao tác có điều kiện trên hash cũ để tránh ghi đè một thay đổi mật khẩu đồng thời. Không ghi mật khẩu, giá trị trung gian hoặc hash vào log. Đường xử lý lỗi phải trả phản hồi đăng nhập chung, tránh vô tình tiết lộ tài khoản có tồn tại hay không.

Ví dụ này xử lý **nâng cấp tham số Argon2id** của những hash đã hỗ trợ định dạng tương thích. Nếu hệ thống có hash bcrypt/PBKDF2 hoặc hàm tự xây dựng từ trước, cần phân loại thuật toán theo định dạng bản ghi, xác minh theo **đúng cơ chế cũ** rồi tạo lại hash mới bằng Argon2id **sau khi người dùng đăng nhập thành công**. Không thể chuyển trực tiếp hash cũ thành Argon2id hash của mật khẩu ban đầu khi không biết mật khẩu. Với tài khoản lâu không đăng nhập, có thể cần quy trình đặt lại mật khẩu an toàn.

Đối với người dùng, chính sách mật khẩu nên khuyến khích mật khẩu dài, duy nhất hoặc passphrase khó đoán; kiểm tra mật khẩu đã có trong danh sách bị lộ và hỗ trợ trình quản lý mật khẩu. Không dựa duy nhất vào quy tắc thêm ký tự đặc biệt hoặc đổi mật khẩu theo lịch nếu không có dấu hiệu bị lộ.

## 6. Các tình huống kiểm tra thiết kế

| Tình huống | Nhận định | Hành động phù hợp |
| --- | --- | --- |
| Lưu `SHA256(password)` trong DB | Hash quá nhanh, không có salt riêng; dễ thử đoán và nhận ra các mật khẩu giống nhau. | Chuyển sang KDF chuyên dụng kèm salt ngẫu nhiên; yêu cầu đặt lại mật khẩu khi cần. |
| Lưu `SHA256(salt || password)` | Salt xử lý một số vấn đề dùng lại kết quả tính, nhưng SHA-256 vẫn quá nhanh. | Sử dụng Argon2id/scrypt/bcrypt/PBKDF2 với chi phí được đánh giá. |
| Cùng một salt cho mọi người dùng | Không đạt tính riêng biệt theo bản ghi; tạo cơ hội tận dụng chung phép thử. | Tạo salt mới bằng CSPRNG cho từng lần hash; có thể lưu công khai với hash. |
| Hash tốt nhưng người dùng đặt mật khẩu rất phổ biến | Mật khẩu có thể nằm ngay trong nhóm ứng viên thử đầu tiên. | Kiểm tra mật khẩu yếu/đã lộ, hỗ trợ passphrase dài, MFA và quản lý mật khẩu. |
| Có CAPTCHA và giới hạn 5 lần đăng nhập | Có ích chống dò trực tuyến; không chặn việc kiểm tra hash trên máy đối thủ. | Giữ các biện pháp đăng nhập và củng cố password hashing. |
| Tăng Argon2id đến mức hệ thống thiếu RAM dưới tải | Rủi ro suy giảm dịch vụ hoặc DoS. | Benchmark, giới hạn số tác vụ đồng thời và điều chỉnh tham số theo năng lực máy chủ. |
| Pepper nằm cùng bảng hash hoặc trong cùng bản sao lưu bị lộ | Đối thủ có thể có cả hai đầu vào; lợi ích của pepper mất đi. | Quản lý pepper tách biệt, hạn chế truy cập và có phương án xoay vòng. |

### Checklist đánh giá trước khi triển khai

- [ ] Xác định nơi lưu bản hash, bản sao lưu, quyền đọc, đường sao chép dữ liệu và khả năng bị lộ.
- [ ] Dùng KDF dành cho mật khẩu và lưu thuật toán, chi phí cùng salt duy nhất; không lưu mật khẩu rõ.
- [ ] Tham số được đo khi có tải đồng thời và được xem xét nâng cấp định kỳ theo rủi ro/phần cứng.
- [ ] Đường đăng nhập có rate limit, thông báo lỗi chung, cơ chế phát hiện bất thường và hỗ trợ MFA.
- [ ] Có quy trình nâng cấp hash sau đăng nhập thành công, xử lý thuật toán cũ và tài khoản không hoạt động.
- [ ] Có kế hoạch phản ứng sự cố: đánh giá dữ liệu rò rỉ, thông báo theo nghĩa vụ áp dụng, buộc đặt lại mật khẩu khi cần và thu hồi phiên nếu có nguy cơ chiếm quyền.

## 7. Khi phát hiện bản hash đã bị rò rỉ

Không có cách đáng tin cậy để nhận diện trực tiếp mọi lần thử ngoại tuyến: chúng xảy ra ngoài hạ tầng của dịch vụ. Đội vận hành cần xác định phạm vi bản ghi bị lộ, thuật toán/tham số ở thời điểm lộ, loại tài khoản chịu ảnh hưởng và khả năng pepper hay bí mật bổ sung cũng đã bị lộ. Từ đó quyết định ưu tiên đặt lại mật khẩu, thu hồi phiên/token, thông báo cho người dùng và theo dõi các lần đăng nhập bất thường hoặc credential stuffing. Nếu mật khẩu có khả năng đã bị đoán, việc chỉ tăng chi phí hash hiện tại **không làm mất hiệu lực mật khẩu đã bị lộ**.

**Điểm cốt lõi:** offline guessing là cuộc tấn công vào *bản sao dữ liệu xác minh* đã bị đánh cắp. Thiết kế an toàn cần giả định salt và tham số hash có thể lộ, dùng KDF đủ tốn kém để làm chậm từng phép thử, tăng chất lượng mật khẩu, tách biệt các bí mật bổ sung và duy trì lớp bảo vệ đăng nhập để giảm hậu quả khi một mật khẩu cuối cùng vẫn bị đoán ra.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, salt, pepper, chi phí và chuyển đổi hệ thống cũ.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — đặc tính và tham số Argon2.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — thực hành quản lý mật khẩu và xác thực.
