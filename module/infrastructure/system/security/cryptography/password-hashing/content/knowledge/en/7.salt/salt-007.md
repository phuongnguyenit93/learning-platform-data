# Salt không thay thế work factor

## 1. Một hiểu nhầm phổ biến khi lưu mật khẩu

Giả sử một dịch vụ lưu mật khẩu theo công thức:

```text
salt = 16 byte ngẫu nhiên, sinh riêng cho mỗi tài khoản
password_hash = SHA256(salt || password)
```

Người phát triển nhận xét: «Chúng ta đã dùng salt ngẫu nhiên. Dù database bị lộ, kẻ tấn công sẽ không thể đoán mật khẩu nhanh được».

**Nhận xét đó không đúng.** Salt bảo vệ trước việc nhận diện các mật khẩu giống nhau và việc tái sử dụng một số kết quả tính sẵn, nhưng **không làm SHA-256 trở thành thuật toán chậm**. Sau khi lấy được bản sao database, kẻ tấn công thường đọc được cả salt. Họ có thể thử từng mật khẩu ứng viên với salt của tài khoản mục tiêu và đối chiếu hash bằng thiết bị do họ kiểm soát.

Trong chương **Salt** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, bài học này giải thích hai trách nhiệm riêng biệt:

1. **Salt riêng, ngẫu nhiên** làm các bản ghi khác nhau khó chia sẻ công việc dò đoán hoặc để lộ việc dùng chung mật khẩu.
2. **Work factor** (chi phí tính toán) làm mỗi lần kiểm tra một ứng viên trở nên tốn tài nguyên, giúp giảm tốc độ dò đoán ngoại tuyến.

Để bảo vệ mật khẩu thật sự, hệ thống cần **cả hai** cùng với mật khẩu khó đoán, phương thức xác thực mạnh và quy trình đăng nhập an toàn.

## 2. Mô hình đe dọa: kẻ tấn công đã có bản sao database

Xét bảng `users` gồm `user_id`, `salt` và `password_hash`. Kẻ tấn công lấy được toàn bộ dữ liệu qua bản sao lưu công khai, tài khoản database bị chiếm hoặc lỗi đọc dữ liệu. Trong tình huống này, họ có thể thử mật khẩu **ngoại tuyến (offline)** mà không gọi API đăng nhập.

```mermaid
flowchart TD
    A["Database bị lộ: hash, salt, tham số"] --> B["Chọn tài khoản mục tiêu"]
    B --> C["Lấy một mật khẩu ứng viên từ danh sách"]
    C --> D["Tính hash với salt và tham số của tài khoản"]
    D --> E{"Ứng viên khớp hash?"}
    E -->|Không| F["Chọn ứng viên tiếp theo"]
    F --> C
    E -->|Có| G["Tìm được một mật khẩu được chấp nhận"]
```

Điểm cần hiểu:

- **Salt không cần giữ bí mật.** Một định dạng password hash chuẩn thường lưu cả salt, thuật toán và tham số trong cùng chuỗi hash.
- **Rate limit của API không áp dụng trực tiếp** lên chương trình đang kiểm tra hash trong bản sao database. Tốc độ thử phụ thuộc thuật toán, tham số, phần cứng và số tài khoản mục tiêu.
- **MFA vẫn quan trọng** để ngăn truy cập tài khoản khi mật khẩu bị đoán, nhưng MFA không làm cho các phép thử trên hash đã lộ trở nên chậm hơn.
- **Password hashing không phải mã hóa có thể giải mã.** Kẻ tấn công không «giải mã» hash; họ đoán đầu vào rồi kiểm tra kết quả. Dịch vụ cũng không nên lưu mật khẩu có thể khôi phục để phục vụ chức năng quên mật khẩu.

Nếu kẻ tấn công đồng thời chiếm quyền ứng dụng, đọc được pepper hay theo dõi mật khẩu khi người dùng đăng nhập, đây là tình huống rộng hơn. Bài học trước hết phân tích tình huống **chỉ có dữ liệu lưu trữ bị đọc**.

## 3. Salt giải quyết vấn đề gì?

### 3.1. Hai tài khoản dùng cùng mật khẩu không nên có cùng hash

Nếu dùng một hàm hash xác định mà **không có salt**:

```text
H("MatKhauChung")  -> digest_X
H("MatKhauChung")  -> digest_X
```

Kẻ tấn công so các digest là biết hai tài khoản có **cùng đầu vào**; hơn nữa, nếu đã tính `H("MatKhauChung")` một lần, họ có thể đối chiếu kết quả cho rất nhiều bản ghi.

Nếu mỗi bản ghi có salt độc lập:

```text
PasswordHash("MatKhauChung", salt_A, cost) -> digest_A
PasswordHash("MatKhauChung", salt_B, cost) -> digest_B
salt_A != salt_B
digest_A thường != digest_B
```

Từ hai digest khác nhau, kẻ tấn công không thể đơn giản suy ra rằng mật khẩu giống nhau. Để kiểm tra cùng một ứng viên cho từng bản ghi, họ phải dùng **salt tương ứng** và thực hiện phép tính riêng.

Lưu ý: salt ngẫu nhiên không bảo đảm tuyệt đối mỗi lần sinh sẽ khác nhau, nhưng với salt đủ dài, xác suất trùng ngẫu nhiên giữa số lượng bản ghi thông thường là cực nhỏ. Cách làm phổ biến là dùng **ít nhất 16 byte (128 bit) ngẫu nhiên từ CSPRNG**, hoặc để thư viện password hashing đáng tin cậy tự chọn salt theo cấu hình.

### 3.2. Hạn chế bảng hash tính sẵn và khả năng tái sử dụng công việc

Với dữ liệu **không salt**, kẻ tấn công có thể xây một bảng nối mật khẩu phổ biến với hash trước khi nhìn thấy database. Khi có nhiều bản ghi dùng cùng thuật toán, bảng đó có thể được dùng lại nhiều lần.

Salt ngẫu nhiên khiến một bảng tính sẵn cho một salt thường không áp dụng cho salt khác. Kẻ tấn công muốn kiểm tra ứng viên `"123456"` trên nhiều tài khoản có salt khác nhau phải tính lại với từng salt; họ khó dùng một digest duy nhất để so với tất cả tài khoản.

**Giới hạn quan trọng:** salt **không ngăn** kẻ tấn công thử `"123456"` cho từng tài khoản sau khi đã có salt. Salt không phải một bí mật bổ sung và không thay thế cơ chế làm chậm mỗi phép thử.

### 3.3. Salt phải ngẫu nhiên, không phải một quy ước đặt tên

| Cách chọn salt | Đánh giá | Giải thích |
| --- | --- | --- |
| CSPRNG tạo salt mới cho mỗi hash | **Đúng hướng** | Khó dự đoán trước, xác suất trùng thấp |
| Thư viện Argon2id/scrypt/bcrypt tự tạo salt chuẩn | **Nên ưu tiên** | Giảm nguy cơ sai định dạng hoặc quên salt |
| Một salt cố định cho toàn bộ database | **Sai** | Cùng mật khẩu vẫn cho cùng kết quả; có thể tái sử dụng tính toán trên mọi tài khoản |
| `user_id` hoặc email làm salt | **Không phù hợp** | Dễ đoán và có thể lặp lại; không đáp ứng yêu cầu ngẫu nhiên độc lập |
| Timestamp hoặc bộ đếm | **Không phù hợp** | Dự đoán được và không thay thế CSPRNG |
| Salt dài hơn nhưng dùng SHA-256 trực tiếp | **Vẫn thiếu work factor** | SHA-256 vẫn quá nhanh để chống thử mật khẩu ngoại tuyến |

Thông thường **salt có thể lưu cùng hash**. Không nên thiết kế hệ thống dựa trên giả định «giấu salt đi thì hash mới an toàn». Giá trị cần bảo vệ ở nơi khác, nếu được sử dụng, là **pepper**, có tính chất khác với salt.

## 4. Work factor là gì?

**Work factor** là tham số hoặc tập tham số điều khiển lượng tài nguyên cần để tính/xác minh một password hash. Mục tiêu là làm mỗi phép đoán mật khẩu đủ tốn kém đối với kẻ tấn công, trong giới hạn hệ thống vẫn phục vụ người dùng thật.

Ví dụ, có thể hình dung:

```text
stored_hash = PasswordHash(
    password,
    salt,
    algorithm_parameters  # work factor: thời gian, bộ nhớ, song song...
)
```

Một phép xác minh hợp lệ cũng phải trả chi phí ấy. Work factor vì thế là **đánh đổi giữa khả năng chịu tấn công và tài nguyên vận hành**, không phải con số càng lớn càng tốt trong mọi bối cảnh.

### 4.1. Salt và work factor tác động lên hai trục khác nhau

| Câu hỏi | Salt | Work factor |
| --- | --- | --- |
| Làm hai tài khoản có cùng mật khẩu thường tạo hash khác nhau? | Có, nếu salt độc lập | Không phải chức năng chính |
| Làm bảng hash tính sẵn khó tái sử dụng trên các bản ghi? | Có | Có thể làm việc tạo bảng tốn hơn, nhưng cần salt để tách bản ghi |
| Tăng chi phí của **một phép thử** với salt đã biết? | Không đáng kể về mặt thiết kế | **Có**, đây là mục tiêu trực tiếp |
| Có cần giữ bí mật không? | Không | Không; tham số nên lưu cùng hash |
| Có thể thay cho mật khẩu khó đoán? | Không | Không |
| Cần cấu hình dựa trên phần cứng hệ thống? | Thường chỉ cần entropy và độ dài salt phù hợp | **Có**, dựa vào benchmark và tải đồng thời |

Để thấy rõ khác biệt, xét bốn cấu hình:

| Cấu hình | Bảo vệ trước hash trùng/bảng tính sẵn | Chi phí đoán mật khẩu ngoại tuyến |
| --- | --- | --- |
| `SHA256(password)` | Yếu | Rất thấp |
| `SHA256(random_salt || password)` | Có cải thiện nhờ salt | **Vẫn rất thấp** |
| Password hashing chậm nhưng dùng chung một salt cố định | Phải trả chi phí cao hơn cho mỗi phép tính | Tăng chi phí mỗi thử, nhưng lộ trùng mật khẩu và dễ chia sẻ công việc giữa bản ghi |
| **Argon2id với salt riêng và work factor phù hợp** | Bảo vệ tốt hơn trước trùng và tính sẵn | Mỗi phép thử cần tài nguyên có chủ đích |

Không nên kết luận bằng cách nhìn số bit của digest. SHA-256 tạo digest 256 bit nhưng **vẫn là hàm hash nhanh**; độ dài digest không cho biết mỗi phép dò đoán mất bao lâu.

### 4.2. Ví dụ định lượng chỉ để hiểu nguyên lý

Giả sử một kẻ tấn công cần thử 10 triệu ứng viên trên **một** hash mục tiêu. Trong một mô hình giả định đơn giản:

- Với phép hash nhanh cho phép kiểm tra 1 triệu ứng viên/giây: cần khoảng **10 giây**.
- Với thuật toán và tham số khiến hạ tầng đó chỉ kiểm tra được 100 ứng viên/giây: cần khoảng **100.000 giây, tức gần 28 giờ**.

Hai tốc độ trên **hoàn toàn giả định**, không phải benchmark SHA-256, Argon2id hay phần cứng thực. Kẻ tấn công có thể dùng nhiều thiết bị và tối ưu hóa tập ứng viên; mật khẩu phổ biến có thể bị tìm thấy ngay ở những lượt đầu. Ví dụ chỉ minh họa rằng **chi phí mỗi phép thử** mới làm thay đổi thời gian dò đoán đối với hash mục tiêu.

## 5. Các thuật toán và tham số điều chỉnh chi phí

Không phải mọi hàm băm đều cung cấp work factor thích hợp cho mật khẩu do con người chọn.

| Phương pháp | Salt và tham số | Bản chất chi phí | Lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | Salt riêng; `m` (bộ nhớ), `t` (số lượt), `p` (mức song song) | *Memory-hard*, tiêu tốn CPU và RAM | Lựa chọn ưu tiên phổ biến cho hệ thống mới khi thư viện và hạ tầng hỗ trợ |
| **scrypt** | Salt riêng; `N`, `r`, `p` | *Memory-hard*, điều chỉnh CPU/RAM | Phương án thay thế tốt khi Argon2id chưa khả dụng |
| **bcrypt** | Salt riêng; `cost` hay `log_rounds` | Chi phí tính toán tăng theo tham số cost; không có mức memory-hard như Argon2id | Cần lưu ý giới hạn thường gặp **72 byte** đầu vào và khác biệt thư viện |
| **PBKDF2-HMAC** | Salt riêng; `iterations`, PRF/HMAC được chọn | Tính HMAC nhiều lượt để tăng chi phí CPU | Dùng khi môi trường/chuẩn yêu cầu, ví dụ ràng buộc FIPS; không memory-hard |
| **SHA-256 / SHA-512 đơn lẻ** | Có thể tự nối salt, không có work factor được thiết kế cho password hashing | Tính rất nhanh | Không dùng trực tiếp để lưu mật khẩu |

Argon2id và scrypt có thể yêu cầu nhiều bộ nhớ cho mỗi phép thử, làm việc triển khai nhiều phép thử song song trên phần cứng chuyên dụng khó hơn. Tuy vậy, cách cấu hình tốt còn phụ thuộc **băng thông bộ nhớ, số lõi, khả năng song song và tài nguyên của chính máy chủ**.

Một cấu hình Argon2id để *minh họa định dạng tham số*:

```text
algorithm    = Argon2id
memory_cost  = 65536 KiB  # 64 MiB
time_cost    = 3          # số lượt
parallelism  = 1          # số lane
salt_len     = 16 byte    # ngẫu nhiên
hash_len     = 32 byte
```

Đây **không phải giá trị bắt buộc** cho mọi dịch vụ. Khi chọn tham số, hãy dựa vào khuyến nghị bảo mật hiện hành và benchmark trên hạ tầng thật, bao gồm tải cao điểm.

### 5.1. Tại sao không tự tăng vòng lặp SHA-256?

Một số hệ thống tự viết `SHA256(SHA256(...SHA256(salt || password)))` với số vòng lớn rồi coi đó là KDF. Cách này dễ sai trong xử lý định dạng, biểu diễn đầu vào, cập nhật tham số và đánh giá an toàn; bản thân nó cũng không có cơ chế memory-hard như Argon2id/scrypt.

Thay vì tự thiết kế vòng lặp, dùng **PBKDF2-HMAC đã được chuẩn hóa** khi cần password-based KDF dựa trên số vòng lặp, hoặc dùng Argon2id/scrypt khi phù hợp. Không dùng HKDF đơn lẻ để làm chậm việc đoán mật khẩu yếu: HKDF phục vụ mục tiêu dẫn xuất khóa từ vật liệu khóa có tính chất phù hợp, không phải password hashing tốn kém.

### 5.2. Work factor quá cao cũng tạo rủi ro

Mỗi lần đăng nhập đúng hoặc sai thường yêu cầu máy chủ tính hash. Nếu một phép xác minh dùng nhiều RAM hoặc CPU, lượng request đồng thời quá lớn có thể làm tăng độ trễ hoặc gây **từ chối dịch vụ (DoS)**.

Vì vậy cần giới hạn song song, áp dụng rate limit, dùng kiểm soát tài nguyên và theo dõi tải thật. Đừng đặt chi phí tối đa theo phép thử đơn lẻ mà bỏ qua hệ thống khi hàng trăm người dùng đăng nhập cùng lúc.

## 6. Thực hành: để thư viện quản lý salt, cấu hình work factor rõ ràng

Ví dụ Python dùng `argon2-cffi`, một API chuyên dụng để **tạo và xác minh password hash**. Thư viện tự sinh salt bằng nguồn ngẫu nhiên phù hợp; người phát triển không cần tự nối salt vào chuỗi mật khẩu.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; ví dụ 64 MiB, cần benchmark
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def create_password_hash(password: str) -> str:
    # Mỗi lần gọi tạo một salt ngẫu nhiên mới.
    # Chỉ lưu chuỗi được trả về, không lưu/log mật khẩu rõ.
    return password_hasher.hash(password)


def verify_and_maybe_rehash(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        password_hasher.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Sau khi xác minh đúng, tạo hash với cấu hình mới nếu cần.
    # Hash mới cũng có một salt ngẫu nhiên mới.
    updated_hash = (
        password_hasher.hash(candidate_password)
        if password_hasher.check_needs_rehash(stored_hash)
        else None
    )
    return True, updated_hash
```

Để minh họa rằng salt được tạo mới mỗi lần băm:

```python
password = "ViDu!MotMatKhauDuDaiVaRieng"
first = create_password_hash(password)
second = create_password_hash(password)

assert first != second
assert verify_and_maybe_rehash(first, password)[0]
assert verify_and_maybe_rehash(second, password)[0]
assert not verify_and_maybe_rehash(first, "khong-phai-mat-khau")[0]
```

Hai chuỗi hash khác nhau **không có nghĩa** mật khẩu thay đổi; chúng thường khác nhau do salt. Khi xác minh, thư viện đọc salt và tham số từ **chính hash đã lưu** rồi kiểm tra đầu vào. Salt và chi phí đều có thể công khai.

### 6.1. Ví dụ định dạng hash

```text
$argon2id$v=19$m=65536,t=3,p=1$[salt-base64]$[hash-base64]
```

Đây chỉ là mẫu cấu trúc PHC, **không phải hash hợp lệ** để dùng thực tế. Với cấu trúc này:

- `argon2id` xác định thuật toán.
- `v=19` biểu thị phiên bản định dạng/thuật toán tương ứng.
- `m=65536,t=3,p=1` ghi các tham số chi phí.
- Phần salt chứa dữ liệu ngẫu nhiên; phần hash chứa kết quả để xác minh.

Hãy dùng thư viện tạo và parse định dạng thay vì tự cắt chuỗi, tự tính công thức hoặc tự so sánh digest.

### 6.2. Lưu ý khi gắn code vào luồng đăng nhập

Ví dụ trên chỉ minh họa hashing. Một dịch vụ thực tế còn cần:

1. Kiểm tra chính sách mật khẩu ở bước đăng ký/đổi/reset, chặn mật khẩu phổ biến hoặc đã lộ, cho phép passphrase và password manager.
2. Chuẩn hóa/biểu diễn đầu vào nhất quán theo chính sách đã chọn; không cắt chuỗi hoặc `trim()` mật khẩu tùy tiện. Cần xử lý lịch sử encoding của hash cũ.
3. Xác minh theo đúng hash và tham số đã lưu khi đăng nhập; không áp dụng điều kiện tạo mật khẩu mới để từ chối người dùng cũ **trước khi verify**.
4. Nếu tạo hash nâng cấp, cập nhật bản ghi bằng điều kiện hash cũ vẫn là giá trị vừa xác minh, tránh ghi đè một lần đổi mật khẩu đồng thời.
5. Xử lý MFA, rate limit, thông báo đăng nhập thất bại chung, session và logging an toàn; không đưa mật khẩu hoặc token nhạy cảm vào telemetry.

Đặc biệt với **bcrypt**, giới hạn 72 **byte**, không phải 72 ký tự, có thể gây hành vi tương đương không mong muốn nếu thư viện cắt đầu vào. Phải kiểm tra thư viện/phiên bản và thiết kế nâng cấp trước khi chấp nhận mật khẩu dài hoặc Unicode.

## 7. Đo và nâng cấp work factor

Một cấu hình Argon2id phù hợp không chỉ «có salt và ba tham số». Cần đo chi phí trong điều kiện sát với sản xuất.

### 7.1. Các bước benchmark

1. **Chọn thuật toán đã được kiểm chứng** (ưu tiên Argon2id khi khả dụng) và đặt điểm khởi đầu từ khuyến nghị bảo mật đang được duy trì.
2. **Đo thời gian tạo và xác minh hash** trên phần cứng mục tiêu; dùng đủ số lượt đo để xem độ dao động, phân vị độ trễ và trường hợp tải cao.
3. **Đo RAM/CPU khi có nhiều yêu cầu đồng thời**. Với Argon2id, bộ nhớ sử dụng cho nhiều phép verify có thể cộng dồn; cần giới hạn số công việc chạy song song.
4. **Thử tải và tình huống lạm dụng** đăng nhập thất bại, đảm bảo rate limit, timeout và quản lý tài nguyên vận hành đúng.
5. **Lưu thuật toán, tham số và phiên bản cùng hash** để server xác minh được hash cũ, theo dõi tỷ lệ tài khoản đã nâng cấp và thiết lập chính sách chuyển đổi.
6. **Đánh giá lại định kỳ** khi phần cứng, lượng truy cập, mô hình rủi ro hoặc khuyến nghị chuyên môn thay đổi.

Không có một mục tiêu mili-giây duy nhất đúng cho mọi hệ thống. Nếu thời gian xác minh tăng quá cao hoặc bộ nhớ cấp phát đồng thời vượt giới hạn, dịch vụ có thể bị ảnh hưởng trước khi kẻ tấn công ngoại tuyến bị ngăn đáng kể.

### 7.2. Rehash sau đăng nhập thành công

Giả sử hệ thống trước đây lưu:

```text
$argon2id$v=19$m=19456,t=2,p=1$[old-salt]$[old-hash]
```

Và hiện tại yêu cầu cấu hình mạnh hơn, ví dụ `m=65536,t=3,p=1`. Ứng dụng phải:

1. **Xác minh** mật khẩu người dùng vừa nhập bằng tham số và salt **cũ** trong hash đã lưu.
2. Nếu xác minh đúng và hash cần nâng cấp, chạy Argon2id bằng tham số mới và **salt mới**.
3. Lưu hash mới theo cách an toàn, tránh ghi đè một cập nhật mật khẩu đồng thời.

Không thể lấy một hash cũ, «bọc thêm salt» hoặc chạy thêm vài vòng Argon2id rồi biến nó thành hash mới tương đương với việc băm **mật khẩu gốc**. Muốn nâng cấp đúng phải có mật khẩu do người dùng cung cấp và đã được xác minh, hoặc thực hiện quy trình đặt lại mật khẩu.

Với các hệ thống cũ đang dùng SHA-256 có salt riêng, bcrypt hoặc PBKDF2 có cost thấp, áp dụng trình xác minh tương thích với hash lịch sử **chỉ khi cần**, rồi nâng cấp sau đăng nhập hợp lệ. Nếu cấu hình cũ quá yếu và có bằng chứng mật khẩu đã bị lộ, có thể cần đặt lại mật khẩu và các biện pháp ứng phó sự cố; chỉ rehash sau đó không thay đổi việc một mật khẩu đã bị kẻ tấn công biết.

## 8. Salt, pepper và mã hóa: đừng đánh đồng

Ba thuật ngữ dễ bị trộn lẫn khi review bảo mật:

| Thành phần | Có bí mật không? | Đặt ở đâu? | Vai trò |
| --- | --- | --- | --- |
| **Salt** | Không | Cùng bản ghi hash hoặc trong chuỗi hash | Tách các bản ghi, hạn chế đối chiếu hash trùng và tính sẵn |
| **Work factor** | Không | Tham số trong chuỗi hash/cấu hình | Tăng CPU, RAM hoặc số lượt cần cho mỗi phép đoán |
| **Pepper (tùy chọn)** | **Có** | Secret manager/HSM tách khỏi database | Bổ sung rào cản khi kẻ tấn công chỉ đánh cắp database, tùy thiết kế |

Pepper là một secret bổ sung cần cơ chế quản lý khóa, quyền truy cập và xoay vòng thích hợp. Nếu pepper cũng bị lộ khi ứng dụng bị chiếm, lợi ích đối với tình huống đó giảm. Pepper **không thay thế** salt, work factor hoặc việc người dùng chọn mật khẩu khó đoán.

Mã hóa dữ liệu lưu trữ (encryption at rest) có thể bảo vệ file backup/ổ đĩa khi khóa không đi kèm, nhưng không giải quyết hoàn toàn trường hợp dữ liệu được đọc thông qua quyền truy vấn database. Password hashing chuyên dụng vẫn cần thiết.

## 9. Tình huống phân tích và kiểm tra hiểu bài

Một dịch vụ có 40.000 tài khoản, mỗi tài khoản đều có salt ngẫu nhiên 16 byte. Người phát triển chọn:

```text
password_hash = SHA256(salt || password)
```

Sau một sự cố, bản sao database gồm salt và hash bị tải ra ngoài. Đội vận hành nhận định: «Salt đủ dài nên mỗi mật khẩu phải tốn thời gian rất lâu mới dò ra được».

### Phân tích

- Đội vận hành đúng ở điểm **salt ngẫu nhiên riêng** khiến hash của các tài khoản trùng mật khẩu thường khác nhau và làm kém hiệu quả việc dùng bảng tính sẵn chung.
- Nhưng việc **mỗi phép SHA-256 vẫn tính rất nhanh** khiến các mật khẩu phổ biến dễ bị thử. Độ dài salt không làm SHA-256 thành memory-hard KDF.
- Khác biệt giữa salt và work factor rõ nhất khi kẻ tấn công chỉ nhắm **một tài khoản cụ thể**: đã biết salt của tài khoản, họ có thể thử nhiều ứng viên liên tiếp với phép hash nhanh.
- Giải pháp là chuyển sang password hashing chuyên dụng với salt riêng và chi phí được benchmark, đồng thời đánh giá mật khẩu yếu, MFA, luồng đăng nhập và quy trình ứng phó.
- Không thể «chuyển trực tiếp» `SHA256(salt || password)` thành Argon2id hash chuẩn của cùng mật khẩu khi chưa có mật khẩu rõ; phải xác minh ở lần đăng nhập tiếp theo hoặc đặt lại.

### Câu hỏi tự kiểm tra

1. Khi database lộ cả hash và salt, tại sao salt vẫn có ích nhưng không ngăn được việc thử một mật khẩu phổ biến?
2. Cùng một mật khẩu nhưng hai salt độc lập sẽ có kết quả hash như thế nào? Tại sao điều đó hữu ích?
3. Tại sao `SHA256(salt || password)` không phải một thiết kế lưu mật khẩu an toàn, dù SHA-256 là hàm hash mật mã?
4. Các tham số `m`, `t`, `p` của Argon2id điều khiển những loại tài nguyên nào?
5. Một hệ thống tăng work factor gấp nhiều lần mà không kiểm tra tải đồng thời có thể gặp vấn đề vận hành gì?
6. Vì sao một cơ chế pepper lưu ngoài database vẫn không được dùng thay salt và work factor?
7. Khi nào có thể thay hash cũ bằng một hash mới với cost mạnh hơn mà không làm người dùng mất khả năng đăng nhập?
8. Giới hạn tốc độ đăng nhập và MFA hỗ trợ ở đâu, và tại sao chúng không trực tiếp giảm tốc độ thử hash trên máy của kẻ tấn công?

**Ghi nhớ:** salt ngẫu nhiên độc lập cho từng password hash **ngăn chia sẻ trực tiếp kết quả băm giữa các tài khoản và giảm hiệu quả bảng tính sẵn**. Work factor của Argon2id, scrypt, bcrypt hoặc PBKDF2 mới **làm từng phép thử tốn kém**. Một hệ thống cần cả hai, cộng với mật khẩu khó đoán, tham số được benchmark, nâng cấp hash an toàn và bảo vệ luồng đăng nhập.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, pepper, work factor và lựa chọn thuật toán.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — nền tảng Argon2id và điều chỉnh chi phí.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn mật khẩu, xác minh và lưu trữ.
