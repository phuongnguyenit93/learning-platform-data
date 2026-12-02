# Mục tiêu của password storage

**Password storage** là cách hệ thống lưu dữ liệu cần thiết để **xác minh một mật khẩu được nhập vào**, đồng thời giảm thiệt hại nếu cơ sở dữ liệu tài khoản bị lộ. Mục tiêu thiết kế không phải là lưu mật khẩu để lấy lại sau này: ứng dụng cần kiểm tra người dùng biết mật khẩu, nhưng không cần biết hay khôi phục mật khẩu gốc từ dữ liệu đã lưu.

Đối với hệ thống đăng nhập, mối đe dọa đặc biệt quan trọng là **dò đoán ngoại tuyến** (*offline password guessing*). Khi đánh cắp được bảng tài khoản, kẻ tấn công có thể thử hàng loạt mật khẩu trên máy của họ, không cần gửi yêu cầu đến máy chủ và vì vậy không chịu giới hạn tốc độ của API đăng nhập. Một thiết kế lưu mật khẩu tốt phải khiến từng lần đoán trở nên tốn tài nguyên, cô lập rủi ro giữa các tài khoản và hỗ trợ tăng mức bảo vệ theo thời gian.

## 1. Hệ thống cần lưu và xác minh điều gì?

Khi đăng ký hoặc đổi mật khẩu, máy chủ xử lý mật khẩu bằng một **hàm băm chuyên dụng cho mật khẩu** (*password hashing / password-based key derivation function*), rồi lưu kết quả cùng thông số cần thiết để kiểm tra về sau. Khi đăng nhập, máy chủ dùng mật khẩu người dùng vừa nhập và thông tin đã lưu để xác minh. Mật khẩu gốc không cần tồn tại trong cơ sở dữ liệu.

```text
Đăng ký / đổi mật khẩu
Mật khẩu người dùng nhập
    → hàm password hashing (salt riêng, tham số chi phí)
    → chuỗi hash theo định dạng lưu trữ
    → cơ sở dữ liệu

Đăng nhập
Mật khẩu người dùng nhập + chuỗi hash lấy từ cơ sở dữ liệu
    → hàm verify của thư viện password hashing
    → đúng / sai
    → nếu đúng và hash cũ: tạo hash mới rồi cập nhật an toàn
```

Ví dụ, một chuỗi lưu trữ theo định dạng Argon2id có thể trông như sau (các phần trong dấu ngoặc chỉ là minh họa):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-random>$<derived-hash>
```

Chuỗi này chứa tên thuật toán, phiên bản, tham số, **salt** và đầu ra của hàm băm. Salt không phải bí mật. Từ các thông tin đó, hàm `verify` có thể kiểm tra mật khẩu được nhập; chuỗi không cung cấp một thao tác “giải mã ngược” để lấy mật khẩu ban đầu.

## 2. Các mục tiêu bảo mật cốt lõi

| Mục tiêu | Nguy cơ cần giảm | Hệ quả trong thiết kế |
| --- | --- | --- |
| **Không lưu mật khẩu có thể đọc được** | Lộ bảng tài khoản làm lộ trực tiếp mật khẩu | Không lưu plaintext, log, bản sao tạm hay mật khẩu được mã hóa với khóa có thể lấy cùng dữ liệu; chỉ lưu kết quả password hashing |
| **Chống dò đoán ngoại tuyến** | Kẻ tấn công thử nhiều ứng viên trên thiết bị của họ | Dùng thuật toán cố ý tốn thời gian và, khi phù hợp, tốn bộ nhớ; đo và điều chỉnh chi phí |
| **Tách biệt từng tài khoản** | Cùng mật khẩu tạo cùng hash; bảng tra cứu tính sẵn dùng lại trên nhiều người | Tạo salt ngẫu nhiên, duy nhất cho mỗi lần tạo hash; lưu salt kèm hash |
| **Xác minh an toàn** | Lộ thông tin qua so sánh, thông báo lỗi hoặc lưu lượng đăng nhập | Dùng API `verify` của thư viện được duy trì, hạn chế tiết lộ tài khoản tồn tại và bảo vệ endpoint đăng nhập |
| **Nâng cấp lâu dài** | Tham số trở nên quá rẻ khi phần cứng mạnh hơn; thuật toán cũ yếu | Lưu định dạng có version/tham số, hỗ trợ kiểm tra và rehash khi đăng nhập thành công hoặc qua đặt lại mật khẩu |
| **Vận hành được khi tải cao** | Tác vụ hashing chiếm CPU/RAM, bị lạm dụng để gây nghẽn | Benchmark trên hạ tầng thật, giới hạn tài nguyên và lưu lượng, theo dõi độ trễ, rà soát cấu hình định kỳ |

Các mục tiêu này phải được thực hiện **đồng thời**. Ví dụ, hash cực tốn RAM nhưng không giới hạn yêu cầu đăng nhập có thể khiến dịch vụ bị từ chối phục vụ. Ngược lại, endpoint có rate limit tốt vẫn không ngăn được kẻ tấn công thử mật khẩu ngoại tuyến nếu bảng hash dùng thuật toán quá nhanh.

### Salt: làm cho mỗi hash độc lập

**Salt** là dữ liệu ngẫu nhiên được tạo riêng cho mỗi lần băm mật khẩu. Khi hai người cùng đặt mật khẩu `MauKhau123!`, hai salt khác nhau sẽ tạo hai chuỗi hash khác nhau. Điều này ngăn việc nhìn vào hash để nhận ra ngay những người dùng có cùng mật khẩu, đồng thời làm giảm hiệu quả của bảng hash tính sẵn (*rainbow table*).

- Salt nên được sinh từ bộ tạo số ngẫu nhiên an toàn về mật mã; thông thường thư viện password hashing chuẩn tự sinh salt đủ dài (chẳng hạn 128 bit).
- Salt được lưu cùng chuỗi hash; **không cần giữ bí mật** và không phải thay thế cho chi phí tính toán.
- Không dùng một salt cố định cho toàn hệ thống, ID người dùng hay thời gian hiện tại làm salt theo cách tự chế.
- Salt **không** ngăn kẻ tấn công đoán các mật khẩu phổ biến từng cái một; nó buộc họ tính toán riêng cho từng salt.

### Chi phí tính toán: kéo dài thời gian của mỗi lần đoán

Một phép băm thông thường như SHA-256 được thiết kế để **nhanh** và phù hợp cho nhiều mục đích khác; chính đặc điểm này khiến nó không thích hợp để lưu mật khẩu, kể cả khi nối thêm salt. Hàm password hashing cho phép tăng chi phí xử lý. Với các thuật toán *memory-hard* như Argon2id hoặc scrypt, người tấn công còn phải trả chi phí bộ nhớ khi muốn thử ồ ạt nhiều ứng viên song song.

Ta không thể ngăn tuyệt đối việc đoán mật khẩu yếu từ một bản sao bảng hash. Mục tiêu thực tế là **làm tăng chi phí và giảm tốc độ** dò đoán, để việc tấn công trên quy mô lớn khó và đắt hơn. Vì thế vẫn cần quy tắc mật khẩu hợp lý, khuyến khích mật khẩu dài, hỗ trợ trình quản lý mật khẩu và xác thực đa yếu tố.

## 3. Phân biệt hashing với mã hóa và các cơ chế liên quan

| Cách xử lý | Có khôi phục dữ liệu gốc không? | Dùng để lưu mật khẩu đăng nhập? | Vì sao |
| --- | --- | --- | --- |
| **Mã hóa đối xứng** (ví dụ AES) | Có, nếu có khóa giải mã | **Không phải lựa chọn mặc định** | Khi khóa bị lộ, mật khẩu có thể bị giải mã hàng loạt; đăng nhập không cần lấy lại mật khẩu gốc |
| **Hash thông thường** (MD5, SHA-1, SHA-256 thuần) | Không có hàm giải ngược trực tiếp | **Không** | Quá nhanh, tạo điều kiện thử nhiều mật khẩu ngoại tuyến |
| **Password hashing** (Argon2id, scrypt, bcrypt, PBKDF2) | Không có thao tác giải mã | **Có** | Có salt, tham số chi phí và API xác minh dành cho mật khẩu |
| **Mã hóa truyền tải TLS** | Giúp bảo vệ dữ liệu trên đường truyền | **Cần, nhưng giải quyết việc khác** | TLS bảo vệ khi truyền; password hashing bảo vệ dữ liệu đã lưu |

Đầu ra của hàm băm vẫn có thể bị dò tìm bằng cách thử các mật khẩu ứng viên rồi so sánh kết quả. Vì vậy nói “hash là không thể đảo ngược” **không có nghĩa là mật khẩu yếu sẽ an toàn**.

**Pepper** là một bí mật bổ sung có thể được kết hợp vào quy trình băm/xác minh theo thiết kế được kiểm chứng. Khác với salt, pepper phải được quản lý ở nơi tách biệt với bảng hash (ví dụ hệ thống quản lý bí mật). Pepper có thể giảm rủi ro trong kịch bản chỉ lộ cơ sở dữ liệu, nhưng làm tăng độ phức tạp khi xoay vòng khóa và khôi phục dịch vụ; **không thay thế salt hoặc thuật toán password hashing đủ mạnh**. Không tự nối chuỗi hay kết hợp các primitive mật mã nếu chưa có thiết kế và thư viện đáng tin cậy.

## 4. Chọn thuật toán theo mục tiêu và ràng buộc

| Thuật toán | Cơ chế chi phí chính | Điểm mạnh | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | Thời gian, bộ nhớ, mức song song | Lựa chọn ưu tiên cho nhiều hệ thống mới; kết hợp đặc tính chống dò đoán dựa vào bộ nhớ với kiểu truy cập phù hợp cho password hashing | Cần giới hạn RAM/concurrency và benchmark tham số theo hạ tầng |
| **scrypt** | Bộ nhớ và CPU qua `N`, `r`, `p` | Lựa chọn memory-hard phù hợp khi không dùng được Argon2id | Phải cấu hình và kiểm soát chi phí bộ nhớ/tải đồng thời |
| **bcrypt** | Hệ số công việc (*cost factor*) chủ yếu về CPU | Phổ biến, hệ sinh thái lâu đời | Nhiều triển khai chỉ xử lý tối đa 72 byte đầu vào; cần biết hành vi của thư viện đối với mật khẩu dài và cách nâng cấp |
| **PBKDF2** (ví dụ HMAC-SHA-256) | Số vòng lặp, chủ yếu CPU | Hữu ích khi môi trường hoặc yêu cầu tuân thủ cần primitive được hỗ trợ rộng rãi | Không memory-hard; cần số vòng lặp được hiệu chỉnh và cập nhật theo thời gian |

**Argon2id** là mặc định đáng cân nhắc cho ứng dụng mới khi nền tảng hỗ trợ thư viện uy tín. bcrypt, scrypt hoặc PBKDF2 vẫn có thể phù hợp khi yêu cầu triển khai, khả năng tương thích hay tuân thủ khác nhau. Mỗi thuật toán có cấu hình riêng; không thể lấy cùng một số vòng lặp để so sánh trực tiếp mức an toàn giữa chúng.

Khi chọn tham số, cân bằng ba yếu tố:

1. **Chi phí đối với người tấn công:** mỗi phép thử nên đủ tốn kém để làm chậm việc đoán ngoại tuyến.
2. **Trải nghiệm hợp lệ:** một lần đăng nhập hoặc đổi mật khẩu vẫn đáp ứng được mục tiêu độ trễ của dịch vụ.
3. **Tải đồng thời:** số tác vụ hashing cùng lúc nhân với RAM/CPU mỗi tác vụ không được làm cạn tài nguyên máy chủ, đặc biệt khi có lưu lượng đăng nhập bất thường.

Không tồn tại một cấu hình “mạnh nhất” chung cho mọi hệ thống. Hãy bắt đầu từ hướng dẫn hiện hành của thư viện/tiêu chuẩn được tổ chức áp dụng, đo trên máy thật, thử với mức đồng thời dự kiến và theo dõi khi vận hành. Các giá trị ví dụ trong phần tiếp theo là **cấu hình minh họa**, không phải cam kết an toàn cho mọi hệ thống.

## 5. Ví dụ: lưu, xác minh và nâng cấp Argon2id

Ví dụ Python dưới đây dùng thư viện `argon2-cffi` (cài qua `pip install argon2-cffi`). `PasswordHasher` tự tạo salt ngẫu nhiên và trả về chuỗi có đầy đủ tham số cần thiết; ứng dụng không phải tự phát minh định dạng lưu trữ hay tự so sánh hai chuỗi hash.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Tham số minh họa: cần benchmark và kiểm soát mức đồng thời trong thực tế.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB mỗi phép băm
    parallelism=1,
)


def create_password_hash(password: str) -> str:
    """Gọi khi đăng ký hoặc đổi mật khẩu; chỉ lưu giá trị trả về."""
    return hasher.hash(password)


def verify_and_maybe_rehash(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    """Trả về (hợp lệ, hash mới nếu cần nâng cấp)."""
    try:
        hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

Quy trình tích hợp với cơ sở dữ liệu:

1. **Đăng ký:** kiểm tra chính sách mật khẩu, băm ở phía máy chủ, lưu `password_hash` và tuyệt đối không ghi mật khẩu vào log, telemetry hoặc hàng đợi xử lý.
2. **Đăng nhập:** tra bản ghi người dùng, gọi hàm `verify` của thư viện và trả thông báo lỗi đăng nhập mang tính khái quát khi xác thực thất bại. Chỉ cấp session/token sau khi kiểm tra thành công và áp dụng các biện pháp bảo vệ đăng nhập liên quan.
3. **Nâng cấp:** nếu hàm trả về `new_hash`, cập nhật bản ghi bằng thao tác có điều kiện, ví dụ chỉ thay `password_hash` khi giá trị cũ vẫn bằng `stored_hash`. Cách này tránh ghi đè một lần đổi mật khẩu vừa xảy ra ở luồng khác.
4. **Mật khẩu sai/hash lỗi:** không phát hành phiên và không cập nhật hash. Lỗi dữ liệu hash có thể được ghi nhận bằng mã lỗi nội bộ **không chứa mật khẩu hay chuỗi hash nhạy cảm**, còn phản hồi cho người dùng vẫn là thông báo chung.

Đối với tài khoản không tồn tại, hệ thống cần có chiến lược hạn chế dò tên tài khoản và chênh lệch phản hồi quan sát được; việc tính hash giả cho mọi yêu cầu cũng có chi phí và cần được thiết kế cùng rate limit để tránh tự tạo điểm nghẽn.

### Vì sao cần rehash?

Giả sử tài khoản tạo từ nhiều năm trước vẫn dùng tham số yếu hơn chính sách hiện tại. Chuỗi hash có metadata cho biết thuật toán/tham số cũ. Sau khi người dùng đăng nhập **thành công**, hệ thống đã tạm thời có mật khẩu đúng trong bộ nhớ xử lý nên có thể tạo hash theo chính sách mới và thay thế giá trị cũ, không cần biết mật khẩu trước đó từ cơ sở dữ liệu.

Nếu phải loại bỏ thuật toán cũ khẩn cấp, hoặc người dùng lâu không đăng nhập, có thể yêu cầu **đặt lại mật khẩu** qua cơ chế khôi phục tài khoản an toàn. Không thể chuyển trực tiếp một hash cũ thành hash mới tương đương khi không có mật khẩu gốc. Token đặt lại mật khẩu phải đủ ngẫu nhiên, có thời hạn và dùng một lần; không gửi mật khẩu hiện tại cho người dùng.

## 6. Password storage nằm trong hệ thống xác thực lớn hơn

Bảo vệ dữ liệu đã lưu chỉ là một lớp. Hệ thống có thể băm mật khẩu tốt nhưng vẫn bị chiếm tài khoản do phishing, tái sử dụng mật khẩu bị lộ ở nơi khác, malware, hoặc lỗ hổng quản lý phiên. Cần gắn mục tiêu lưu trữ với các lớp bảo vệ khác:

| Tình huống | Cơ chế liên quan | Phạm vi tác dụng |
| --- | --- | --- |
| Bảng người dùng bị trích xuất | Password hashing có salt, chi phí phù hợp; bảo vệ truy cập DB, sao lưu và bí mật | Giảm nguy cơ thu hồi mật khẩu từ dữ liệu bị lộ |
| Kẻ tấn công gọi API đăng nhập liên tục | Rate limiting theo nhiều tín hiệu, chống lạm dụng, giám sát và điều chỉnh chính sách khóa tài khoản | Giảm dò đoán **trực tuyến**; không làm chậm thử hash trên máy kẻ tấn công |
| Mật khẩu đã lộ hoặc bị tái sử dụng | Kiểm tra mật khẩu đã rò rỉ, MFA/passkey, cảnh báo đăng nhập bất thường | Giảm khả năng chiếm tài khoản dù mật khẩu bị biết |
| Lộ nội dung log, lỗi ứng dụng hoặc bản sao lưu | Không log mật khẩu, hạn chế quyền truy cập, quản lý vòng đời và mã hóa dữ liệu ở trạng thái lưu khi phù hợp | Ngăn tiết lộ dữ liệu ngoài bảng `password_hash` |
| Người dùng quên mật khẩu | Luồng reset có token ngẫu nhiên, một lần, hết hạn, kiểm soát thay đổi và thu hồi phiên phù hợp | Khôi phục quyền truy cập mà không tiết lộ mật khẩu cũ |

**Không nên tự thiết kế thuật toán hash.** Hãy sử dụng thư viện đã được kiểm tra, được cập nhật và có cơ chế kiểm chứng chuẩn. Cũng không nên cắt ngắn mật khẩu trước khi hashing, tự áp dụng SHA-256 rồi xem như đủ an toàn, dùng một salt chung, hoặc coi việc “đã có HTTPS” là giải pháp cho rủi ro rò rỉ cơ sở dữ liệu.

## 7. Tiêu chí đánh giá một giải pháp password storage

Khi review thiết kế hoặc kiểm thử hệ thống, có thể dùng các tiêu chí sau:

- **Tài khoản mới:** cơ sở dữ liệu chỉ chứa chuỗi hash với thuật toán/tham số nhận biết được, không chứa mật khẩu thuần, mật khẩu có thể giải mã hay bản sao trong log.
- **Salt:** hai tài khoản cùng mật khẩu vẫn có các chuỗi hash khác nhau; reset cùng một mật khẩu cũng tạo salt mới.
- **Xác minh:** mật khẩu đúng xác thực thành công; mật khẩu sai, hash hỏng hoặc tài khoản không hợp lệ không được cấp phiên. Lỗi trả về không giúp dễ dàng liệt kê tài khoản.
- **Tham số:** có số đo độ trễ và sử dụng tài nguyên trên hạ tầng thực tế, kể cả khi có nhiều yêu cầu đồng thời; chính sách chi phí được rà soát định kỳ.
- **Di trú:** xác minh được các hash cũ còn được hỗ trợ, nhận diện hash cần nâng cấp, thực hiện rehash an toàn khi có mật khẩu đúng; có phương án reset cho các trường hợp không thể di trú.
- **Vận hành:** endpoint đăng nhập có kiểm soát lạm dụng; dữ liệu hash, khóa/pepper nếu có và bản sao lưu được phân quyền, giám sát; ứng dụng không lưu lại mật khẩu trong log hoặc lỗi.

Một bài kiểm tra tư duy hữu ích: **Nếu ngày mai toàn bộ bảng `users` bị lộ, điều gì ngăn kẻ tấn công lấy ngay mật khẩu của tất cả tài khoản?** Câu trả lời phải kết hợp password hashing chuyên dụng, salt độc lập và chi phí đo được. Sau đó cần hỏi tiếp: **Nếu kẻ tấn công chuyển sang thử đăng nhập bằng mật khẩu đoán được, hệ thống chặn họ bằng cách nào?** Câu hỏi thứ hai liên quan đến bảo vệ luồng xác thực, vượt ra ngoài phạm vi lưu trữ hash.

Password storage được xem là đạt mục tiêu khi **không cần giữ mật khẩu gốc**, **làm tăng chi phí dò đoán sau rò rỉ**, **xác minh đúng và an toàn**, đồng thời **cho phép nâng cấp thuật toán, tham số khi rủi ro và năng lực phần cứng thay đổi**.
