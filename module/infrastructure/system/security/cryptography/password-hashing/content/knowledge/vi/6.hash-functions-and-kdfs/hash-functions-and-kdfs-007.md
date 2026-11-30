# Password KDF cần tài nguyên

**Chương:** Hash function và KDF  
**Chủ đề:** Password KDF cần tài nguyên  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành salt, tham số chi phí, nâng cấp hash, bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao một **password KDF** được thiết kế để **tốn tài nguyên có kiểm soát**, khác với hash mật mã thông dụng được tối ưu để tính nhanh.
2. Phân tích tác động của **thời gian xử lý, CPU, bộ nhớ và khả năng chạy song song** đến chi phí đoán mật khẩu trong tình huống lộ cơ sở dữ liệu.
3. So sánh đặc tính tài nguyên của **Argon2id, scrypt, bcrypt và PBKDF2** mà không quy đồng các tham số của chúng.
4. Thiết lập quy trình đo, chọn và theo dõi **work factor** trên phần cứng thật, có tính đến số yêu cầu xác minh đồng thời và nguy cơ từ chối dịch vụ.
5. Thực hiện lưu mật khẩu có **salt**, xác minh bằng API của thư viện và **nâng cấp hash** khi tham số cũ không còn phù hợp.

## 1. Vì sao password hashing cần cố ý tiêu tốn tài nguyên?

Phần lớn hàm hash mật mã như SHA-256 được thiết kế để tính nhanh trên nhiều loại dữ liệu. Điều đó hữu ích khi kiểm tra tính toàn vẹn tệp hoặc tạo dấu vân tay dữ liệu. Tuy nhiên, khi lưu mật khẩu, **tính nhanh là bất lợi** nếu cơ sở dữ liệu hash bị sao chép.

Giả sử một bản ghi chứa:

```text
username  = minh
algorithm = <password-KDF>
parameters= <cost-settings>
salt      = <random-per-password-salt>
hash      = <derived-verifier>
```

Kẻ tấn công có bảng này thường không cần gọi API đăng nhập. Họ chọn một mật khẩu ứng viên, chạy đúng thuật toán cùng salt và tham số trong bản ghi, rồi so kết quả. Việc thử này diễn ra **offline** và có thể được chạy trên nhiều CPU/GPU hoặc hệ thống chuyên dụng.

Một password KDF hợp lý buộc cả máy chủ hợp lệ **và** kẻ tấn công phải trả một mức chi phí đáng kể cho **mỗi ứng viên**. Máy chủ thường chỉ cần xác minh vài lần cho mỗi phiên đăng nhập; kẻ tấn công muốn kiểm tra hàng triệu hoặc hàng tỷ ứng viên. Đây là bất đối xứng mà password KDF khai thác.

| Tính chất | Hash mật mã thông dụng (ví dụ SHA-256) | Password KDF (ví dụ Argon2id) |
| --- | --- | --- |
| Mục tiêu thiết kế | Tính hash dữ liệu hiệu quả | Làm đắt việc thử nhiều mật khẩu ứng viên |
| Tham số chi phí | Không có cơ chế work factor tương đương | Có chi phí thời gian, bộ nhớ hoặc số vòng lặp điều chỉnh được |
| Salt riêng mỗi mật khẩu | Không có sẵn trong lời gọi hash tổng quát | Được thư viện/password-hash format hỗ trợ hoặc yêu cầu sử dụng |
| Kháng dò đoán offline | SHA-256 trực tiếp quá nhanh cho mục tiêu này | Tăng chi phí của **mỗi** phép thử, tùy thuật toán và tham số |
| Xác minh | Tự viết so sánh dễ sai | Dùng API verify chuyên dụng của thư viện |

**Password hashing khác mã hóa thông thường:** mã hóa cho phép khôi phục dữ liệu khi có khóa giải mã; password KDF tạo một bộ xác minh một chiều để kiểm tra mật khẩu ứng viên, không có thao tác giải mã lấy lại mật khẩu gốc. Password KDF cũng khác KDF để dẫn xuất khóa từ **bí mật đã có entropy cao**, như HKDF: không nên lấy HKDF hoặc SHA-256 trực tiếp thay cho password hashing.

## 2. Mô hình đe dọa quyết định ý nghĩa của chi phí

Trước khi chọn thuật toán, phải tách hai tình huống:

### Dò đoán trực tuyến (*online guessing*)

Kẻ tấn công gửi yêu cầu tới endpoint đăng nhập, thử các mật khẩu ứng viên và quan sát kết quả. Tốc độ thử bị chi phối bởi độ trễ mạng, chính sách giới hạn yêu cầu, tài nguyên máy chủ, MFA/passkey và phát hiện bất thường.

Một KDF tốn tài nguyên có thể giảm số phép xác minh trong một giây, **nhưng không đủ** để bảo vệ endpoint online. Nếu mọi request giả mạo đều khiến máy chủ lập tức dùng nhiều CPU/RAM, KDF quá nặng còn có thể làm hệ thống bị từ chối dịch vụ.

### Dò đoán ngoại tuyến (*offline guessing*)

Kẻ tấn công đã có bảng hash và salt, tự kiểm tra ứng viên trên hạ tầng của họ. Rate limit, CAPTCHA và thời gian chờ tại endpoint đăng nhập **không giới hạn** phép thử này.

Password KDF, salt ngẫu nhiên riêng từng bản ghi, mật khẩu khó đoán và bảo vệ dữ liệu/bí mật là những thành phần quan trọng khi DB bị lộ.

```mermaid
flowchart TD
    A["Kẻ tấn công muốn đoán mật khẩu"] --> B{"Đã có bản sao hash + salt?"}
    B -->|Chưa| C["Thử trực tuyến qua endpoint đăng nhập"]
    B -->|Có| D["Thử ứng viên ngoại tuyến trên phần cứng riêng"]
    C --> E["Rate limit, phát hiện tự động hóa, MFA/passkey"]
    D --> F["Password KDF có chi phí thích hợp + mật khẩu mạnh"]
    E --> G["Giảm khả năng chiếm tài khoản"]
    F --> G
```

**Không đánh đồng:** tăng thời gian verify trên máy chủ làm mỗi request tốn tài nguyên hơn, nhưng hiệu quả chống offline phụ thuộc cả kiến trúc thuật toán và khả năng tối ưu phần cứng của kẻ tấn công. Không thể từ một phép đo trên CPU máy chủ suy ra chính xác tốc độ GPU của đối phương.

## 3. Các loại chi phí của một password KDF

### 3.1. Chi phí thời gian và CPU

**Work factor** có thể làm tăng số bước tính toán cần thiết cho mỗi lần hash/verify. Ví dụ PBKDF2 tăng số vòng lặp; bcrypt dùng cost theo thang logarit; Argon2id có tham số số lượt đi qua bộ nhớ.

Nói chung, tăng chi phí thường làm tăng độ trễ của lần xác minh trên máy chủ. Tuy nhiên mối quan hệ không phải lúc nào cũng tuyến tính giữa các thiết bị, và không thể so sánh trực tiếp giá trị tham số của các thuật toán khác nhau.

### 3.2. Chi phí bộ nhớ (*memory hardness*)

Một KDF có tính **memory-hard** buộc quá trình tính toán phải truy cập một vùng bộ nhớ đáng kể, làm việc chạy rất nhiều phép thử song song trở nên tốn RAM hoặc băng thông bộ nhớ.

Ví dụ một cấu hình sử dụng khoảng **64 MiB cho mỗi phép xác minh** sẽ cần khoảng **2.560 MiB (2,5 GiB)** bộ nhớ cho **40 phép chạy đồng thời**, trước khi tính overhead và các dịch vụ khác. Đây là phép tính sức chứa phía máy chủ, **không phải** dự đoán lượng RAM/GPU mà một kẻ tấn công nhất định buộc phải sử dụng.

Tính memory-hard làm việc mở rộng song song trở nên đắt hơn, đặc biệt khi bộ nhớ và băng thông trên GPU/ASIC là tài nguyên giới hạn. Nhưng không có thuật toán nào bảo đảm “GPU không thể chạy” hoặc “không thể brute force”.

### 3.3. Song song bên trong một phép KDF và song song giữa các yêu cầu

Cần phân biệt rõ:

- **Song song trong một lần Argon2id:** tham số `parallelism` (thường ký hiệu `p`) điều khiển số lane và mức song song được hỗ trợ; **không** có nghĩa tổng RAM mặc định phải nhân với `p`. Tham số memory cost mô tả tổng vùng bộ nhớ làm việc của một phép tính theo cách biểu diễn của thuật toán.
- **Nhiều lần verify diễn ra đồng thời:** nếu `C` yêu cầu cùng chạy, mức sử dụng RAM xấp xỉ tăng theo `C × m`, cộng overhead. Đây mới là hệ số nhân quan trọng khi xây dựng sức chứa máy chủ.
- **Song song phía kẻ tấn công:** có thể phân phối các ứng viên lên nhiều máy. Tham số KDF làm tăng chi phí mỗi phép thử, nhưng không đặt một rate limit toàn cục cho đối phương.

### 3.4. Chi phí không chỉ nằm trong lời gọi KDF

Endpoint xác thực còn phải nhận request, parse JSON, chuẩn hóa Unicode theo chính sách, tra cứu DB, đọc credential, quản lý phiên và ghi sự kiện. Một password KDF mạnh không cho phép bỏ qua các giới hạn kích thước đầu vào, thời gian chờ và hàng đợi.

## 4. So sánh Argon2id, scrypt, bcrypt và PBKDF2 theo tài nguyên

| Thuật toán | Cơ chế chi phí chính | Tham số thường gặp | Điểm mạnh / giới hạn thực tiễn |
| --- | --- | --- | --- |
| **Argon2id** | Thời gian **và bộ nhớ**; thiết kế memory-hard | `memory_cost` (KiB ở nhiều API), `time_cost`, `parallelism` | Lựa chọn tốt cho hệ thống mới khi có thư viện đáng tin cậy; phải đo bộ nhớ dưới tải |
| **scrypt** | CPU và bộ nhớ; thiết kế memory-hard | `N` hoặc `n`, `r`, `p` | Phương án phù hợp khi Argon2id không khả dụng; cấu hình phải khớp giới hạn thư viện, phần cứng |
| **bcrypt** | Work factor CPU (Blowfish key setup) | `cost` / `rounds` theo logarit cơ số 2 | Có hệ sinh thái lâu đời; không memory-hard theo cùng nghĩa với Argon2id/scrypt, nhiều triển khai giới hạn **72 byte đầu vào** |
| **PBKDF2-HMAC** | Số vòng tính HMAC; thường có khả năng song song trên phần cứng chuyên dụng | `iterations`, PRF/HMAC, salt, độ dài đầu ra | Hữu ích trong môi trường yêu cầu tương thích/chuẩn; không memory-hard, cần chọn số vòng đủ lớn theo hướng dẫn hiện hành |

Các thông số **không chuyển đổi trực tiếp**. `time_cost=3` của Argon2id không tương đương `cost=3` của bcrypt, `p=1` trong Argon2id không có ý nghĩa y hệt `p=1` của scrypt, và 100.000 vòng PBKDF2 không thể so sánh với 100.000 “vòng Argon2id”.

**SHA-256 hoặc SHA-512 trực tiếp, kể cả khi nối thêm salt, không phải sự thay thế phù hợp cho password KDF.** Salt và work factor giải quyết hai vấn đề khác nhau; thiếu một trong hai làm giảm mức phòng thủ.

### Argon2id

Argon2id kết hợp đặc tính của các biến thể Argon2 để phù hợp với password hashing trong nhiều tình huống. Các tham số quan trọng:

- **`memory_cost` / `m`**: tổng bộ nhớ làm việc; ví dụ trong `argon2-cffi`, `65536` KiB tương đương 64 MiB cho một phép tính.
- **`time_cost` / `t`**: số lượt tính/đi qua vùng nhớ, ảnh hưởng thời gian xử lý.
- **`parallelism` / `p`**: số lane và tính song song; ảnh hưởng cách triển khai sử dụng CPU và bộ nhớ, nên benchmark theo nền tảng.
- **Độ dài salt/hash**: điều khiển dữ liệu ngẫu nhiên riêng cho từng mật khẩu và kết quả dẫn xuất, **không thể thay thế** m/t/p.

Không chỉ nhìn vào t. Một cấu hình t lớn nhưng bộ nhớ quá nhỏ có thể không tạo được đặc tính chi phí mong muốn trước phần cứng chạy song song. Ngược lại, m rất lớn có thể gây quá tải máy chủ dưới tải cao.

### scrypt

Các tham số phổ biến là `N` (work factor, thường là lũy thừa 2), `r` (block size) và `p` (parallelization parameter). Một ước lượng thường dùng cho bộ nhớ làm việc cốt lõi là **khoảng `128 × N × r` byte**, chưa tính overhead hoặc chi phí triển khai; mức tiêu thụ và thời gian thực tế còn phụ thuộc thư viện, p và hệ thống.

Không tăng N/r/p theo suy đoán. Một bộ tham số có thể hợp lệ trên máy thử nghiệm nhưng không đáp ứng được bộ nhớ và số request đồng thời ở môi trường triển khai.

### bcrypt

Với bcrypt, tăng `cost` thêm một đơn vị thường xấp xỉ làm tăng gấp đôi lượng công việc cốt lõi. Dù vậy, tốc độ thực tế phụ thuộc triển khai và phần cứng. bcrypt vẫn có vai trò trong hệ thống hiện có, nhưng cần lưu ý **mật khẩu dài hơn 72 byte**: một số phiên bản thư viện từ chối, một số cách triển khai cũ cắt âm thầm. Phải kiểm tra hành vi thư viện đang sử dụng.

Không âm thầm cắt chuỗi mật khẩu để “vừa” giới hạn bcrypt. Nếu chuyển dần sang Argon2id, nên xác minh hash cũ theo đúng thuật toán và chính sách cũ, rồi tạo hash mới từ **mật khẩu gốc đã xác minh thành công**.

### PBKDF2

PBKDF2 dựa trên một hàm giả ngẫu nhiên như HMAC, tăng chi phí bằng số vòng lặp. PBKDF2 không áp đặt vùng bộ nhớ làm việc lớn như Argon2id hoặc scrypt, vì vậy cần đánh giá khác biệt giữa hiệu năng CPU máy chủ và khả năng tối ưu trên GPU/ASIC của đối phương. Trong môi trường có yêu cầu tuân thủ cụ thể, PBKDF2-HMAC được triển khai và cấu hình đúng có thể là lựa chọn thực tiễn; vẫn phải chọn số vòng theo khuyến nghị hiện hành, benchmark và theo dõi định kỳ.

## 5. Salt, pepper và chi phí: ba cơ chế không thể thay thế nhau

**Salt** là dữ liệu ngẫu nhiên được tạo **riêng cho mỗi mật khẩu** và thường được lưu cùng hash. Hai người dùng có cùng mật khẩu nhưng salt khác nhau sẽ có hash khác nhau; kẻ tấn công không thể dùng nguyên xi một bảng kết quả tính trước chung cho mọi bản ghi.

**Work factor** quy định lượng công việc cho **mỗi phép thử**. Nếu chỉ tăng salt mà dùng SHA-256 trực tiếp, kẻ tấn công vẫn tính mỗi ứng viên rất nhanh.

**Pepper** là bí mật bổ sung nằm ngoài DB, chẳng hạn trong secret manager/HSM, và chỉ nên dùng khi tổ chức có năng lực quản lý, phân quyền, khôi phục và xoay vòng phù hợp. Pepper có thể làm tăng sức chống chịu khi **chỉ DB bị lộ**, nhưng không có giá trị như kỳ vọng nếu pepper cũng bị lộ cùng ứng dụng và dữ liệu.

| Cơ chế | Giải quyết chính | Không tự giải quyết |
| --- | --- | --- |
| Salt độc lập | Chống tái sử dụng tính toán trước, hạn chế tiết lộ mật khẩu trùng giữa tài khoản | Một mật khẩu yếu vẫn có thể bị đoán |
| Work factor / memory hardness | Làm mỗi ứng viên đắt hơn | Không bảo vệ khi kẻ tấn công đã có mật khẩu đúng |
| Pepper được giữ riêng | Thêm một bí mật ngoài DB vào mô hình lộ dữ liệu | Quản lý bí mật bị lộ chung, mất pepper hoặc xoay vòng sai |
| Rate limit/MFA | Bảo vệ đường đăng nhập trực tuyến và giảm tác động mật khẩu bị lộ | Không hạn chế thử đoán offline trên bản sao hash |

Nên giao việc tạo salt cho **thư viện password hashing đã được duy trì**, sử dụng nguồn ngẫu nhiên an toàn. Không sinh salt từ thời gian hiện tại, username hoặc một chuỗi cố định. Không tự thay đổi định dạng hash, cách đưa salt/pepper vào thuật toán theo công thức riêng.

## 6. Chọn tham số bằng đo đạc trên hệ thống thật

Không có một bộ tham số KDF duy nhất phù hợp mọi hệ thống. Mục tiêu là đạt chi phí cao hợp lý cho đối phương trong khi máy chủ vẫn có thể xác minh đăng nhập hợp lệ với độ trễ, bộ nhớ và chi phí vận hành cho phép.

### Bước 1 — Chọn thư viện và baseline

Ưu tiên thư viện có hỗ trợ **Argon2id** ổn định, tạo salt an toàn, verify theo hash format và kiểm tra cần rehash. Chọn bộ tham số ban đầu từ tài liệu cập nhật của thư viện hoặc hướng dẫn chuyên môn; ví dụ minh họa trong bài dùng **64 MiB, 3 lượt, 1 lane**, không phải con số bắt buộc.

Với scrypt, bcrypt hoặc PBKDF2, chọn tham số theo tài liệu riêng của thuật toán. Đừng sao chép giá trị m/t/p của Argon2id sang thuật toán khác.

### Bước 2 — Đo cả hash và verify

Đo trên phần cứng và môi trường gần với production:

- Độ trễ của `hash` lúc tạo/đổi mật khẩu và `verify` lúc đăng nhập.
- p50, p95, p99, CPU, RAM làm việc và tốc độ xử lý khi có các mức tải đồng thời.
- Chi phí của việc cấp phát và giải phóng bộ nhớ, hàng đợi, garbage collection hoặc container limits.
- Sai khác giữa loại máy/kiến trúc CPU, số core, NUMA, giới hạn bộ nhớ, phiên bản thư viện.

Mỗi phép đo nên có nhiều mẫu, bước warm-up hợp lý và mật khẩu kiểm thử giả lập. Không ghi mật khẩu thực vào benchmark/log.

### Bước 3 — Ước tính sức chứa bộ nhớ

Giả sử **minh họa** một phép Argon2id sử dụng 64 MiB, hệ thống cho tối đa 40 phép verify đồng thời:

```text
Bộ nhớ KDF gần đúng = số verify đồng thời × memory_cost mỗi verify

40 × 64 MiB = 2.560 MiB ≈ 2,5 GiB

RAM triển khai cần thêm:
  + bộ nhớ runtime và ứng dụng
  + DB/cache client, buffer, queue và overhead
  + dư địa cho biến động và các dịch vụ cùng máy
```

Đây **không phải** dự báo hiệu năng đủ để chọn kích thước máy. Thực tế còn chịu giới hạn CPU, băng thông bộ nhớ và chính sách chạy song song của thư viện. Ví dụ nhiều container cùng đặt giới hạn 40 phép verify có thể làm tổng mức tải trên một node lớn hơn đáng kể nếu không có ngân sách tài nguyên chung.

### Bước 4 — Thử với lưu lượng xấu

Đo cả tình huống:

- Nhiều người dùng đăng nhập đúng cùng lúc sau khi dịch vụ vừa khởi động lại.
- Một nguồn tự động thử mật khẩu sai liên tục vào nhiều tài khoản.
- Nhiều IP phân tán thử cùng một tài khoản (distributed guessing).
- Nhiều request dùng chuỗi dài gần giới hạn input.
- Thời điểm bật thêm MFA, kết nối DB chậm hoặc một worker khác dùng RAM lớn.

Giới hạn request, concurrency và bộ nhớ giúp endpoint tránh bị quá tải khi phải chạy KDF tốn tài nguyên. Không dùng tham số KDF quá nặng như một cách duy nhất để chống brute force online.

### Bước 5 — Ghi lại chính sách và kế hoạch nâng cấp

Lưu rõ thuật toán, phiên bản, tham số, phương pháp xử lý đầu vào và mốc benchmark. Theo dõi qua thời gian và nâng cấu hình khi năng lực máy chủ hoặc bối cảnh đe dọa thay đổi. Bản ghi hash phải có đủ thông tin cho việc **xác minh bản ghi cũ** sau khi ứng dụng thay đổi cấu hình mặc định.

## 7. Ví dụ Python: Argon2id có salt, verify và nâng cấp hash

Ví dụ sử dụng thư viện `argon2-cffi` để trình bày luồng cơ bản. Tham số là **minh họa để học cách cấu hình**, cần benchmark và đối chiếu tài liệu hiện hành trước khi dùng trong môi trường thật.

```python
# Cài đặt trong môi trường dự án: python -m pip install argon2-cffi

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB mỗi phép hash/verify
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_password_hash(password: str) -> str:
    # Thư viện tự sinh salt ngẫu nhiên riêng cho mỗi lần hash.
    # Không lưu mật khẩu gốc vào DB hoặc log.
    return password_hasher.hash(password)

def verify_and_upgrade(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False, None

    # Hash cũ vẫn có thể xác minh dù cấu hình hiện hành đã thay đổi.
    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(candidate)

    return True, None
```

**Cách dùng đúng trong ứng dụng:**

1. Áp dụng chính sách kích thước input và giới hạn lạm dụng trước các phép KDF tốn kém.
2. Tìm bộ xác minh mật khẩu của tài khoản; xử lý tài khoản không tồn tại sao cho không dễ lộ thông tin qua thông báo hoặc khác biệt thời gian.
3. Chạy `verify_and_upgrade`; nếu sai, phản hồi lỗi xác thực chung và ghi sự kiện tối thiểu, không log mật khẩu.
4. Nếu đúng, hoàn tất yêu cầu bổ sung như MFA/risk check theo chính sách trước khi cấp phiên.
5. Nếu có hash mới, cập nhật DB **có điều kiện**: chỉ thay hash nếu giá trị cũ chưa bị thay thế bởi phiên đăng nhập song song hoặc thao tác đổi mật khẩu.
6. Bản ghi mới có salt riêng; không tự tái sử dụng salt cũ cho lần rehash.

Ví dụ tập trung vào password KDF, **chưa bao gồm** rate limit, quản lý phiên, reset-password, cơ chế cập nhật dữ liệu tranh chấp, audit và xử lý sự cố. Những phần này phải được tích hợp ở hệ thống thật.

Chuỗi Argon2id do thư viện tạo có thể có cấu trúc như:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Đây là **mẫu cấu trúc**, không phải giá trị hash thật. Định dạng mang thông tin thuật toán, tham số, salt và kết quả dẫn xuất để việc xác minh và nâng cấp được thực hiện chính xác. Không tách chuỗi thủ công để tự so sánh hash, hãy dùng API `verify` của thư viện.

## 8. Benchmark minh họa và cách đọc kết quả

Đo kiểm nên thực hiện **trong môi trường kiểm thử có kiểm soát**, với tải đại diện. Đo một lần đơn lẻ thường không đủ vì hệ điều hành và phần cứng có nhiều biến động.

Ví dụ mã tham khảo (không phải bộ benchmark production):

```python
import statistics
import time

from argon2 import PasswordHasher, Type

ph = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
)

test_password = "synthetic-test-password-only"
latencies_ms = []

# Minh họa đo tuần tự, KHÔNG thay thế thử tải đồng thời.
for _ in range(30):
    t0 = time.perf_counter()
    encoded_hash = ph.hash(test_password)
    ph.verify(encoded_hash, test_password)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    latencies_ms.append(elapsed_ms)

print("Median (hash + verify):", statistics.median(latencies_ms), "ms")
print("Worst sample:", max(latencies_ms), "ms")
```

Mẫu trên đo **cả hash và verify trong một vòng**, nên không được diễn giải thành độ trễ của **một lần verify**. Khi đánh giá login, hãy đo verify riêng với hash đã tạo sẵn, và đo p95/p99 dưới nhiều mức concurrent requests. Thực hiện benchmark với dữ liệu giả và giới hạn tài nguyên kiểm thử phù hợp.

Một bảng kết quả có ích cho quyết định vận hành có thể ghi:

| Cấu hình | Median verify (ms) | p95 verify (ms) | RAM mỗi phép | Mức đồng thời an toàn | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Argon2id m/t/p — cấu hình A | *Đo trên hệ thống* | *Đo trên hệ thống* | *Đo* | *Đo* | Baseline |
| Argon2id m/t/p — cấu hình B | *Đo trên hệ thống* | *Đo trên hệ thống* | *Đo* | *Đo* | RAM tăng |
| scrypt N/r/p — cấu hình C | *Đo trên hệ thống* | *Đo trên hệ thống* | *Đo* | *Đo* | Dự phòng |
| PBKDF2-HMAC — cấu hình D | *Đo trên hệ thống* | *Đo trên hệ thống* | *Đo* | *Đo* | Tương thích |

Không điền số phỏng đoán vào các cột đo. Một con số latency của máy phát triển không chứng minh dịch vụ chịu được tải của production.

## 9. Chi phí KDF và khả năng bị từ chối dịch vụ

Password KDF cố ý đắt, nên endpoint đăng nhập là nơi có thể bị khai thác để **tiêu thụ tài nguyên máy chủ**. Kẻ tấn công không cần biết mật khẩu đúng để buộc hệ thống thực hiện nhiều phép verify khi xử lý các tài khoản tồn tại.

```mermaid
flowchart TD
    A["Yêu cầu đăng nhập qua TLS"] --> B["Kiểm tra kích thước và giới hạn tốc độ"]
    B --> C{"Có được xử lý tiếp?"}
    C -->|Không| D["Từ chối/giãn nhịp/challenge theo chính sách"]
    C -->|Có| E["Giới hạn số KDF đồng thời và hàng đợi"]
    E --> F["Đọc credential, chạy password KDF verify"]
    F --> G{"Hợp lệ?"}
    G -->|Không| H["Ghi lỗi tối thiểu, phản hồi chung"]
    G -->|Có| I["MFA / kiểm tra rủi ro; cấp phiên nếu đạt"]
```

Các lớp phòng vệ cần phối hợp:

- **Rate limit nhiều chiều:** theo tài khoản, nguồn truy cập và dấu hiệu tự động hóa; tránh chính sách chỉ theo IP hoặc khóa vĩnh viễn tài khoản do vài lần sai.
- **Giới hạn đầu vào trước KDF:** quy định độ dài mật khẩu đủ rộng cho passphrase nhưng hữu hạn; giới hạn request body để ngăn chuỗi khổng lồ.
- **Hàng đợi và giới hạn đồng thời:** đặt số phép KDF đang chạy tối đa theo ngân sách CPU/RAM. Quá tải thì từ chối hoặc xử lý có điều tiết, tránh để hàng đợi tăng vô hạn.
- **Theo dõi tài nguyên:** cảnh báo p95/p99 verify, số yêu cầu bị giới hạn, bộ nhớ đỉnh, OOM, timeout và tỷ lệ xác thực thất bại.
- **MFA/passkey:** giảm tác động mật khẩu bị đoán hoặc tái sử dụng; phòng vệ này không thay thế KDF cho các tài khoản còn lưu mật khẩu.
- **Phản hồi nhất quán:** hạn chế tiết lộ sự tồn tại tài khoản; giải pháp giảm sai khác thời gian phải được thiết kế với ngân sách KDF để không mở đường DoS giá rẻ.
- **Đường phụ:** reset-password, mã OTP, email link hoặc API mobile cũng cần kiểm soát lạm dụng và không được tạo lối vòng qua phòng vệ đăng nhập.

**Một sai lầm phổ biến:** “Argon2id càng tốn RAM càng an toàn, nên tăng lên mức máy chủ vừa hết bộ nhớ.” Cấu hình như vậy có thể khiến vài đăng nhập hợp lệ đồng thời gây lỗi dịch vụ, hoặc tạo điều kiện để kẻ tấn công đánh cạn tài nguyên. Mục tiêu là **chi phí cao có kiểm soát**, gắn với ngân sách vận hành.

## 10. Nâng cấp work factor theo vòng đời mật khẩu

Khi phần cứng mạnh hơn hoặc các khuyến nghị thay đổi, hệ thống có thể cần tăng tham số KDF. Không nên chỉ sửa cấu hình rồi giả định tất cả hash cũ cũng đã mạnh hơn: hash cũ vẫn được tạo với thông số cũ.

### Luồng nâng cấp an toàn

1. Lưu hash theo định dạng có thể nhận biết thuật toán và tham số, như encoded format do thư viện cung cấp.
2. Khi người dùng đăng nhập, xác minh với đúng thuật toán, salt và tham số gắn trong **hash hiện có**.
3. Sau verify thành công, nếu hash sử dụng thuật toán hoặc tham số đã cũ, tạo hash mới từ **mật khẩu gốc vừa xác minh** bằng cấu hình hiện hành, salt mới.
4. Cập nhật có điều kiện để không ghi đè hash mới khi có thay đổi mật khẩu hoặc yêu cầu song song.
5. Với tài khoản lâu không đăng nhập, cân nhắc quy trình đổi mật khẩu hoặc khôi phục an toàn. Không thể lấy mật khẩu gốc từ hash để chuyển đổi offline.
6. Theo dõi tỷ lệ bản ghi còn dùng cấu hình cũ và kế hoạch loại bỏ hỗ trợ legacy khi phù hợp.

Đổi từ bcrypt/PBKDF2 sang Argon2id cũng theo nguyên tắc này nhưng cần **bộ xác minh tương thích** cho từng định dạng hash. Nếu bản ghi cũ bị **cắt ở 72 byte theo thư viện bcrypt**, cần hiểu hành vi thực tế trước khi nâng cấp để tránh biến đổi âm thầm ý nghĩa của mật khẩu.

**Không rehash hash cũ như thể nó là mật khẩu gốc.** Việc bọc thêm một KDF ngoài chuỗi hash cũ không tương đương tạo hash mới từ mật khẩu thật và có thể gây phức tạp bảo mật, tương thích.

## 11. Sai lầm thường gặp khi nói “KDF cần tài nguyên”

| Cách hiểu hoặc triển khai sai | Vì sao sai | Hướng sửa |
| --- | --- | --- |
| “Hash càng nhanh càng tốt” | Tốc độ rất cao giúp kẻ tấn công kiểm tra nhiều mật khẩu offline | Dùng password KDF với work factor |
| “Chỉ cần SHA-256 cộng salt” | Salt không làm mỗi phép thử đắt hơn đáng kể | Chọn Argon2id/scrypt/bcrypt/PBKDF2 phù hợp |
| “Argon2id khiến GPU không dùng được” | Kẻ tấn công vẫn có thể tối ưu hoặc chạy song song | Hiểu memory hardness là tăng **chi phí**, không phải miễn nhiễm |
| “Tăng `p` tức là tăng RAM gấp `p`” | Trong Argon2id, `m` biểu diễn tổng vùng nhớ làm việc của một phép tính theo thuật toán | Đọc tài liệu API, đo thực tế và phân biệt concurrent requests |
| “Chi phí trên máy tôi = chi phí trên máy kẻ tấn công” | Kiến trúc và giá thành phần cứng khác nhau | Dùng threat model và chuẩn khuyến nghị, không suy diễn từ một benchmark |
| “Cứ tăng KDF đến khi login chậm vài giây” | Làm giảm trải nghiệm và tạo rủi ro DoS | Benchmark dưới tải, đo p95/p99, có ngân sách tài nguyên |
| “Salt phải được giữ bí mật” | Salt thường được lưu cùng hash; mục đích chính là làm bản ghi khác nhau | Sinh salt ngẫu nhiên riêng, quản lý pepper nếu cần bí mật riêng |
| “PBKDF2 100.000 vòng mạnh ngang Argon2id t=100.000” | Đơn vị và thiết kế thuật toán khác nhau | Không so sánh các con số tham số trực tiếp |
| “Thay cấu hình là hash cũ tự được nâng cấp” | Hash cũ vẫn mang tham số trước đó | Verify theo định dạng cũ, rehash sau xác minh thành công |
| “Rate limit ngăn phá hash khi DB bị lộ” | Offline guessing không cần gọi API | KDF đủ chi phí, salt riêng, mật khẩu mạnh và bảo vệ DB |
| “Có KDF rồi không cần bảo vệ API đăng nhập” | Chính KDF có thể bị lạm dụng để tiêu thụ tài nguyên | Rate limit, giới hạn đồng thời, MFA và quan sát tải |

## 12. Checklist đánh giá một thiết kế

| Điều cần xác minh | Câu hỏi kiểm tra |
| --- | --- |
| Thuật toán phù hợp | Có dùng password KDF được duy trì, không phải hash tổng quát trực tiếp? |
| Salt riêng | Mỗi mật khẩu có salt đủ ngẫu nhiên, không trùng cố ý giữa tài khoản? |
| Tham số rõ ràng | Hash lưu được phiên bản thuật toán và tham số cần cho verify? |
| Chi phí trên phần cứng thật | Đã đo độ trễ, CPU và RAM trên môi trường gần production? |
| Sức chứa đồng thời | Đã giới hạn số phép verify cùng lúc và bộ nhớ cực đại? |
| Chống offline | Đã tính đến trường hợp DB hash + salt bị lộ mà rate limit không còn tác dụng? |
| Chống online | Có rate limit, phát hiện bất thường, MFA/passkey và chống nghẽn KDF? |
| Unicode/đầu vào dài | Có chính sách xử lý đầu vào nhất quán và không cắt âm thầm, nhất là bcrypt? |
| Nâng cấp | Có verify hash legacy, check rehash và cập nhật an toàn khi đăng nhập? |
| Bí mật và log | Không lưu plaintext password, không ghi token/pepper/hash vào log tùy tiện? |
| Vận hành định kỳ | Có thời điểm xem lại cấu hình, tỷ lệ hash cũ và chỉ số tải? |

## 13. Bài tập tình huống

Một ứng dụng có **4 máy chạy dịch vụ xác thực**, mỗi máy có giới hạn bộ nhớ chặt. Đội phát triển dự định chuyển từ PBKDF2 sang Argon2id, đồng thời dùng cấu hình minh họa **64 MiB trên một lần verify**. Mỗi máy có thể nhận hàng chục request đăng nhập cùng lúc.

**Câu hỏi 1.** Có thể cho mỗi máy chạy 80 phép verify Argon2id đồng thời chỉ vì CPU còn rảnh không?

**Gợi ý trả lời:** Không nên. 80 phép × 64 MiB đã tương đương khoảng 5 GiB bộ nhớ làm việc cốt lõi cho KDF, chưa tính bộ nhớ ứng dụng và overhead. Phải thiết kế concurrency limit theo ngân sách RAM và đo tải.

**Câu hỏi 2.** Tại sao tăng thời gian verify từ mức thấp lên mức cao không chứng minh kẻ tấn công chỉ thử được ít ứng viên hơn đúng bằng tỷ lệ thời gian đo trên một máy chủ?

**Gợi ý trả lời:** Phần cứng GPU/ASIC, băng thông bộ nhớ, kiến trúc song song và cách tối ưu thuật toán có thể khác nhiều. Cần phân biệt benchmark phục vụ tải máy chủ và ước lượng chi phí của đối phương.

**Câu hỏi 3.** Nếu một bản ghi PBKDF2 cũ vẫn còn trong DB, việc ứng dụng chuyển mặc định sang Argon2id có làm bản ghi đó thành Argon2id không?

**Gợi ý trả lời:** Không. Phải xác minh hash cũ với định dạng và tham số cũ, rồi rehash từ mật khẩu gốc sau khi xác minh thành công.

**Câu hỏi 4.** Trong tình huống DB bị lộ, tại sao rate limit 5 lần/phút không bảo vệ dữ liệu hash cũ?

**Gợi ý trả lời:** Kẻ tấn công tự chạy ứng viên offline với bản sao dữ liệu mà không sử dụng endpoint đăng nhập. Rate limit chỉ áp dụng tại dịch vụ online.

**Câu hỏi 5.** Nếu máy chủ chịu được tham số KDF nặng ở 1 người dùng, tại sao vẫn phải benchmark khi có hàng trăm yêu cầu?

**Gợi ý trả lời:** Bộ nhớ và CPU tăng theo số thao tác đồng thời, còn băng thông bộ nhớ/hàng đợi và các dịch vụ cùng máy có thể tạo độ trễ lớn hoặc OOM. Cần kiểm chứng tải đại diện, p95/p99 và phương án điều tiết.

## 14. Tự kiểm tra kiến thức

**1. Password KDF “chậm” có phải là lỗi thiết kế không?**  
Không. Chi phí có thể điều chỉnh là đặc tính cố ý để làm việc thử đoán hàng loạt tốn kém. Vấn đề là chọn **mức chi phí hợp lý** cho cả phòng thủ lẫn vận hành.

**2. Memory-hard có nghĩa mật khẩu yếu trở thành không thể đoán không?**  
Không. Mật khẩu quá phổ biến vẫn có thể nằm trong những ứng viên đầu tiên; KDF chỉ tăng chi phí mỗi phép thử.

**3. Argon2id `memory_cost=65536` trong `argon2-cffi` là bao nhiêu?**  
Đơn vị là KiB nên giá trị này biểu thị 64 MiB cho một lần thực thi theo cấu hình thư viện.

**4. Vì sao dùng salt riêng mà vẫn cần work factor?**  
Salt làm giảm khả năng tái sử dụng kết quả tính trước và che việc trùng mật khẩu giữa các bản ghi; work factor làm từng lần đoán tốn CPU/bộ nhớ/thời gian.

**5. Bcrypt cost=12 có tương đương Argon2id time_cost=12 không?**  
Không. Cơ chế, thang đo và thiết kế tài nguyên khác nhau; phải dùng tài liệu và benchmark của từng thuật toán.

**6. Khi nào được nâng cấp hash trong quy trình đăng nhập?**  
Sau khi **verify mật khẩu gốc thành công**, rồi tạo hash mới bằng cấu hình hiện hành và lưu có điều kiện. Không cần biết hoặc lưu plaintext password lâu dài.

**7. KDF có thay thế MFA, rate limit hoặc bảo vệ phiên không?**  
Không. Các cơ chế đó phục vụ phòng tấn công online và chiếm tài khoản; KDF chủ yếu làm đắt việc đoán từng ứng viên, đặc biệt khi hash bị lộ.

## Tóm tắt

Một password KDF an toàn được thiết kế để **tiêu tốn tài nguyên có kiểm soát**: đủ tốn kém để tăng chi phí dò đoán ngoại tuyến, nhưng vẫn đáp ứng khả năng xác minh mật khẩu của hệ thống thật. Argon2id và scrypt bổ sung yếu tố bộ nhớ; bcrypt dựa nhiều vào work factor CPU; PBKDF2 dựa trên số vòng HMAC. Hãy dùng salt riêng, thư viện verify đáng tin cậy, đo tải trước khi chọn tham số, giới hạn đồng thời để chống DoS và nâng cấp hash sau lần đăng nhập thành công. Độ mạnh của KDF, chất lượng mật khẩu và phòng vệ luồng đăng nhập cần được thiết kế cùng nhau.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và work factor.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cấu trúc Argon2id, tham số bộ nhớ, thời gian và tính song song.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — tham số và đặc tính tài nguyên của scrypt.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn quản lý mật khẩu, bộ xác minh và các biện pháp xác thực.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chống brute force online và bảo vệ luồng đăng nhập.
