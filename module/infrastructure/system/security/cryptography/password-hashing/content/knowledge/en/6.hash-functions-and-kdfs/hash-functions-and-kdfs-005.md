# Collision không phải mục tiêu chính khi bảo vệ mật khẩu

## 1. Đặt đúng câu hỏi bảo mật

Khi nhắc đến hàm băm (hash function), người học thường nghe yêu cầu **chống collision** (chống tìm hai đầu vào khác nhau cho cùng kết quả). Tính chất này quan trọng trong mật mã học, nhưng khi xây dựng hệ thống **lưu và xác minh mật khẩu**, câu hỏi thực tế hơn là:

> Nếu kẻ tấn công lấy được cơ sở dữ liệu chứa hash mật khẩu, họ có thể đoán ra **một mật khẩu được hệ thống chấp nhận cho tài khoản mục tiêu** nhanh đến đâu?

Đây là vấn đề chủ yếu của **tấn công đoán mật khẩu ngoại tuyến** (offline password guessing), không đơn thuần là bài toán tìm collision bất kỳ.

Bài học thuộc chương **Hash function và KDF** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là phân biệt chính xác collision, preimage và second preimage, rồi liên hệ đến cách chọn Argon2id, scrypt, bcrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí tính toán và nâng cấp hash trong hệ thống đăng nhập.

### Một tình huống cụ thể

Ứng dụng có bảng tài khoản:

```text
account_id: 1057
password_hash: $argon2id$v=19$m=65536,t=3,p=1$[salt]$[digest]
```

Đây chỉ là **chuỗi minh họa định dạng**, không phải hash có thể dùng để xác minh. Kẻ tấn công đã đọc được bảng này; họ biết thuật toán, tham số, salt và digest. Họ **không** biết mật khẩu gốc.

Mục tiêu của kẻ tấn công là tìm **bất kỳ chuỗi đầu vào nào** mà phép xác minh mật khẩu của tài khoản 1057 chấp nhận. Họ sẽ thử các ứng viên như mật khẩu phổ biến, dữ liệu đã lộ, biến thể đoán được và passphrase yếu. Việc tìm được hai chuỗi *không liên quan* có cùng hash ở đâu đó trong không gian đầu vào chưa giúp họ đăng nhập vào tài khoản 1057.

## 2. Ba tính chất thường bị nhầm lẫn

Giả sử `H(x)` là một hàm băm mật mã với đầu ra `n` bit. Các định nghĩa sau mô tả ba bài toán tấn công khác nhau.

| Tính chất | Kẻ tấn công được cho gì? | Họ cần tìm gì? | Liên hệ với xác minh mật khẩu |
| --- | --- | --- | --- |
| **Preimage resistance** (kháng tìm đầu vào) | Một giá trị hash mục tiêu `y` | Một `x` sao cho `H(x) = y` | Gần với việc tìm đầu vào được chấp nhận khi đã biết hash của tài khoản |
| **Second-preimage resistance** (kháng tìm đầu vào thứ hai) | Một đầu vào cụ thể `x` | `x' ≠ x` nhưng `H(x') = H(x)` | Liên quan nếu kẻ tấn công đã biết đầu vào ban đầu; không mô tả đúng tình huống chỉ có hash |
| **Collision resistance** (kháng va chạm) | Không cần đầu vào mục tiêu cố định | Bất kỳ `x ≠ x'` nào sao cho `H(x) = H(x')` | Một cặp va chạm tùy ý không nhất thiết khớp với hash của tài khoản muốn chiếm |

Đối với một hash lý tưởng có đầu ra `n` bit và giả định đầu vào phân bố ngẫu nhiên, công việc tính toán tổng quát thường có quy mô:

- **Preimage của một đầu ra cố định:** xấp xỉ `2^n` phép thử trong mô hình lý tưởng.
- **Second preimage của một đầu vào cố định:** xấp xỉ `2^n` phép thử với giả định đơn giản của mô hình lý tưởng.
- **Collision bất kỳ:** xấp xỉ `2^(n/2)` phép thử nhờ *birthday attack*.

Ví dụ với đầu ra 256 bit, con số lý tưởng cho collision bất kỳ là khoảng `2^128`, nhỏ hơn rất nhiều so với `2^256` cho preimage mục tiêu. Tuy nhiên, **không được lấy các con số này để kết luận mật khẩu của người dùng có độ an toàn 128 hay 256 bit**: mật khẩu được con người chọn có phân bố lệch và entropy thường thấp hơn nhiều.

### Minh họa bằng hàm băm đồ chơi

Giả sử một hàm băm không an toàn chỉ xuất ra số từ 0 đến 255:

```text
H("nang") = 42
H("mua")  = 42    <- collision giữa hai đầu vào tùy ý
H("sao")  = 173   <- hash đang lưu của tài khoản mục tiêu
```

Biết `"nang"` và `"mua"` va chạm tại giá trị 42 **không giúp xác minh** một tài khoản đang lưu hash 173.

Muốn đăng nhập tài khoản này, kẻ tấn công phải tìm `p` sao cho `H(p) = 173`. Nếu `p = "sao"` hoặc một chuỗi khác cũng cho 173, phép kiểm tra có thể chấp nhận. Vì thế, không nhất thiết phải phục hồi *chính xác mật khẩu ban đầu*; cần tìm **một preimage phù hợp với hash mục tiêu**.

Ví dụ 8 bit chỉ phục vụ học tập. Không sử dụng hàm băm ngắn, giả lập hay tự thiết kế để lưu mật khẩu thật.

## 3. Vì sao password guessing khác với phá collision?

Với password hashing có salt và tham số, phép tạo hash có thể hình dung là:

```text
stored_hash = PasswordHash(password, salt, cost_parameters)

verify(candidate, stored_hash):
    đọc algorithm, salt và cost_parameters đã lưu
    tính/kiểm tra PasswordHash(candidate, salt, cost_parameters)
    trả kết quả khớp hoặc không khớp
```

Khi đã có bản sao database, kẻ tấn công có thể lặp lại bước xác minh trên máy của họ:

```mermaid
flowchart TD
    A["Lấy hash của tài khoản mục tiêu"] --> B["Đọc salt, tham số và thuật toán"]
    B --> C["Chọn một mật khẩu ứng viên"]
    C --> D["Chạy đúng password hashing với salt đó"]
    D --> E{"Khớp hash mục tiêu?"}
    E -->|Không| F["Thử ứng viên tiếp theo"]
    F --> C
    E -->|Có| G["Có một mật khẩu được chấp nhận"]
```

**Điểm cần nhớ:** đây là quá trình kiểm tra *từng ứng viên đối với đầu ra mục tiêu*, vì vậy việc thuật toán có chống collision tốt đến đâu chưa nói đủ về khả năng chống đoán mật khẩu.

Kẻ tấn công không cần phát minh thuật toán phá preimage tổng quát. Họ có thể tận dụng tập ứng viên xác suất cao do thói quen đặt mật khẩu:

- Mật khẩu rất phổ biến, mẫu bàn phím, ngày tháng và tên riêng.
- Mật khẩu từng lộ trong các sự cố khác, hoặc biến thể thêm số/ký hiệu.
- Câu, lời bài hát, passphrase tự nghĩ theo cú pháp dự đoán được.
- Mật khẩu tái sử dụng hoặc biến thể dễ suy ra từ tên dịch vụ.

Mật khẩu `Password123!` có chữ hoa, chữ thường, số và ký hiệu nhưng vẫn dễ nằm đầu danh sách thử. Một passphrase dài chỉ mạnh khi cách chọn từ đủ khó đoán; độ dài hoặc số lượng ký tự đặc biệt không tự bảo đảm điều đó.

### Chi phí trên mỗi lần đoán mới là điểm then chốt

Một mô hình đơn giản:

```text
thời gian dò đoán ≈ số ứng viên phải kiểm tra / tốc độ kiểm tra ứng viên
```

Đây không phải công thức dự báo chắc chắn: kẻ tấn công thử các ứng viên theo thứ tự ưu tiên; phần cứng, số lượng hash bị lộ, thuật toán và cấu hình ảnh hưởng đến tốc độ. Trong thực tế, **mật khẩu yếu có thể bị đoán sớm**, dù không gian tất cả chuỗi có thể nhập là rất lớn.

Thuật toán password hashing chuyên dụng làm cho **mỗi phép thử** tốn CPU và, với Argon2id/scrypt, tốn thêm bộ nhớ. Hệ thống nên tăng chi phí khi hạ tầng cho phép mà không gây quá tải khi có nhiều yêu cầu đăng nhập đồng thời.

## 4. Vai trò của salt khi database bị lộ

**Salt** là dữ liệu ngẫu nhiên riêng cho mỗi lần tạo hash, được sinh bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG). Thư viện password hashing đáng tin cậy thường tự tạo salt và lưu nó cùng thuật toán, tham số và digest.

Giả sử hai người dùng cùng đặt mật khẩu `mauXanh123!`:

```text
User A: Argon2id("mauXanh123!", salt_A, params) -> digest_A
User B: Argon2id("mauXanh123!", salt_B, params) -> digest_B

salt_A != salt_B
digest_A thường != digest_B
```

Salt khác nhau khiến hai tài khoản có cùng mật khẩu **thông thường** vẫn có hash khác nhau, và kẻ tấn công không dùng lại trực tiếp bảng hash tính sẵn cho mọi tài khoản. Salt cũng làm giảm hiệu quả của các bảng tra cứu precomputed/rainbow table.

Nhưng:

- **Salt không bí mật.** Kẻ tấn công lấy database thường có cả salt.
- **Salt không tăng độ khó đoán của chính mật khẩu.** Nếu mật khẩu là `123456`, kẻ tấn công vẫn có thể thử `123456` với salt của từng tài khoản.
- **Salt không thay thế chi phí tính toán.** `SHA256(salt || password)` vẫn là phép tính nhanh, không phù hợp để lưu mật khẩu người dùng.
- **Salt phải đủ ngẫu nhiên và riêng biệt.** Salt cố định toàn hệ thống hoặc suy từ username không đáp ứng mục tiêu salt ngẫu nhiên độc lập.

Nói cách khác, salt hạn chế *tái sử dụng công việc dò đoán giữa các bản ghi*; thuật toán có chi phí được cấu hình phù hợp hạn chế *tốc độ kiểm tra từng ứng viên*.

## 5. Hash mật mã thông thường và KDF dành cho mật khẩu

Điểm dễ nhầm tiếp theo: SHA-256 có khả năng chống collision tốt trong ứng dụng thông thường nhưng vẫn **không thích hợp khi dùng đơn lẻ để lưu mật khẩu**.

| Phương pháp | Đặc tính chính | Khả năng bảo vệ khi bị lộ hash mật khẩu |
| --- | --- | --- |
| **SHA-256 / SHA-512** | Hash mật mã nhanh, hữu ích cho tính toàn vẹn và cấu trúc mật mã phù hợp | Quá nhanh để chống dò đoán mật khẩu ngoại tuyến nếu dùng trực tiếp |
| **MD5 / SHA-1** | Thuật toán hash cũ; có điểm yếu va chạm đã biết | Không dùng để lưu mật khẩu; ngoài điểm yếu collision, tốc độ nhanh cũng rất bất lợi |
| **PBKDF2-HMAC** | Password-based KDF tăng chi phí bằng nhiều vòng lặp | Có thể phù hợp trong hệ thống cần tương thích/FIPS khi đặt số vòng lặp theo khuyến nghị hiện hành |
| **bcrypt** | Password hashing có tham số cost | Phù hợp trong nhiều hệ thống hiện có; chú ý giới hạn đầu vào thường là 72 byte ở các triển khai truyền thống |
| **scrypt** | Memory-hard KDF, tham số `N`, `r`, `p` | Tăng yêu cầu CPU/bộ nhớ cho các lần đoán |
| **Argon2id** | Password hashing memory-hard, tham số `m`, `t`, `p` | Thường được ưu tiên cho thiết kế mới nếu hạ tầng và thư viện hỗ trợ |

**KDF (Key Derivation Function)** là tên của một nhóm chức năng dẫn xuất khóa, không đồng nghĩa mọi KDF đều dùng tốt cho mật khẩu. Chẳng hạn HKDF chủ yếu được thiết kế để dẫn xuất khóa từ vật liệu khóa đã có entropy phù hợp; **không** dùng HKDF đơn lẻ thay Argon2id/PBKDF2 để làm chậm dò mật khẩu yếu.

Mặt khác, Argon2id, scrypt và PBKDF2 có thể được dùng trong ngữ cảnh dẫn xuất khóa **từ mật khẩu**. Khi mục tiêu là xác minh đăng nhập, dùng API password hashing của thư viện đáng tin cậy, lưu đúng định dạng chứa thuật toán/salt/tham số rồi gọi API verify; không tự ghép các vòng hash hoặc tự so sánh chuỗi theo logic chưa được kiểm chứng.

### Password hashing khác mã hóa

Mã hóa có khóa cho phép **giải mã** khi có khóa phù hợp. Password hashing cho phép **xác minh** một mật khẩu mới nhập có khớp hash lưu trữ mà không cần khôi phục mật khẩu gốc.

Do đó:

- Không lưu mật khẩu rõ hay mã hóa có thể giải mã chỉ để dùng chức năng «quên mật khẩu».
- Quên mật khẩu phải được giải quyết bằng **đặt lại mật khẩu** với token ngẫu nhiên, giới hạn thời gian, một lần và kênh khôi phục đã xác minh.
- Một mật khẩu mới cần được băm lại với salt mới; không thể chuyển hash cũ thành hash của thuật toán mới nếu chưa có mật khẩu gốc.

## 6. Ví dụ Python: tạo và xác minh password hash đúng cách

Sử dụng thư viện `argon2-cffi` thay vì hash nhanh trực tiếp:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB; chỉ là tham số minh họa
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def register_password(password: str) -> str:
    # Thư viện tự sinh salt ngẫu nhiên và đóng gói salt/cost trong hash.
    # Chỉ lưu chuỗi trả về; tuyệt đối không log mật khẩu.
    return hasher.hash(password)


def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(stored_hash, candidate)
    except (VerificationError, InvalidHashError):
        return False


def maybe_upgrade_hash(stored_hash: str, verified_password: str) -> str | None:
    # Chỉ gọi sau khi verify_password() đã trả True cho cùng
    # tài khoản và mật khẩu; tạo salt mới nếu cấu hình đã thay đổi.
    if hasher.check_needs_rehash(stored_hash):
        return hasher.hash(verified_password)
    return None
```

Ví dụ sử dụng:

```python
saved = register_password("mot passphrase minh hoa")

assert verify_password(saved, "mot passphrase minh hoa")
assert not verify_password(saved, "mot passphrase khac")

upgraded = maybe_upgrade_hash(saved, "mot passphrase minh hoa")
# Nếu upgraded khác None, cập nhật bản ghi bằng transaction hoặc
# điều kiện so sánh hash cũ để tránh ghi đè thay đổi đồng thời.
```

Đây là **minh họa API**, không phải hệ thống xác thực hoàn chỉnh. Tham số chi phí phải được benchmark với CPU/RAM, tải đồng thời và yêu cầu độ trễ của hạ tầng thực. Cần có rate limit, kiểm soát session, MFA, chính sách mật khẩu, xử lý reset, logging an toàn và phòng tránh tấn công từ chối dịch vụ.

**Tại sao code không tự tính `SHA256(candidate)` và so digest?** Vì như vậy tạo cơ chế hash nhanh cho mật khẩu, đồng thời dễ bỏ quên salt, điều chỉnh cost, hỗ trợ nâng cấp định dạng và xử lý ngoại lệ. Chúng ta quan tâm đến chi phí mỗi phép đoán và chính sách lưu trữ phù hợp, hơn là một phép so khớp hash đơn giản.

## 7. Khi nào collision thực sự cần quan tâm?

Nói **«collision không phải mục tiêu chính»** không có nghĩa là collision không quan trọng, cũng không có nghĩa mọi hàm có collision yếu đều an toàn cho mật khẩu.

### 7.1. Trong chữ ký số, tài liệu và giao thức mật mã

Một ứng dụng ký lên hash tài liệu có thể gặp rủi ro nếu kẻ tấn công cố ý tạo hai tài liệu khác nhau có cùng hash, lừa bên ký phê duyệt tài liệu lành tính rồi dùng chữ ký cho tài liệu độc hại. Đây là trường hợp **collision resistance có ý nghĩa trực tiếp**.

Với password hashing, đối tượng đã cố định là **hash tài khoản mục tiêu**. Kẻ tấn công cần một giá trị nhập được hệ thống chấp nhận cho hash đó. Khả năng tạo va chạm giữa *bất kỳ hai đầu vào* chưa giải quyết vấn đề này.

### 7.2. Nếu hàm bị rút ngắn đầu ra hoặc triển khai sai

Nếu ứng dụng cắt digest xuống quá ít bit, khả năng tìm một ứng viên khớp với hash mục tiêu sẽ tăng. Ví dụ giả định chỉ giữ **16 bit** digest, việc đoán trúng một đầu ra ngẫu nhiên có xác suất xấp xỉ `1 / 2^16` trên mỗi thử (theo mô hình hash lý tưởng); mức này không thể dùng cho lưu trữ mật khẩu. Đây là rủi ro **khớp mục tiêu do đầu ra quá ngắn**, không chỉ là chuyện tìm một cặp collision bất kỳ.

Tương tự, nếu ứng dụng tùy tiện xóa khoảng trắng, đổi chữ hoa/thường, cắt chuỗi hay xử lý encoding khác nhau, **nhiều chuỗi nhập có thể trở thành cùng đầu vào thực tế trước khi băm**. Khi đó lỗi nằm ở cách biến đổi mật khẩu và xác minh, không phải nhất thiết ở collision của thuật toán hash.

Đặc biệt với **bcrypt truyền thống**, nhiều triển khai chỉ xử lý tối đa 72 **byte** đầu vào; hai mật khẩu có cùng 72 byte đầu và khác phần sau có thể bị coi là tương đương. Hãy kiểm tra phiên bản thư viện, quy tắc mã hóa Unicode, hỗ trợ độ dài và chiến lược nâng cấp. Không âm thầm cắt mật khẩu người dùng.

### 7.3. Nếu mật khẩu yếu thì collision resistance mạnh vẫn không cứu được

Giả sử sử dụng SHA-256 với digest 256 bit đầy đủ, kháng collision tổng quát tốt. Nếu mật khẩu gốc là `123456`, kẻ tấn công chỉ cần thử vài ứng viên đầu tiên trong một từ điển phổ biến và so hash với mục tiêu. Họ **không phá SHA-256** và không cần tìm collision.

Đây là lý do không dùng `SHA256(password)`, kể cả khi SHA-256 chưa có tấn công collision thực dụng tương đương MD5. Mật khẩu con người có entropy thấp hơn đầu vào ngẫu nhiên 256 bit, trong khi SHA-256 được thiết kế tính rất nhanh.

## 8. Quy trình đánh giá an toàn đúng trọng tâm

Khi review một hệ thống lưu mật khẩu, có thể sử dụng bảng sau:

| Câu hỏi kiểm tra | Điều cần tìm | Nếu không đạt |
| --- | --- | --- |
| Có lưu mật khẩu rõ hoặc có thể giải mã? | Chỉ lưu password hash chuyên dụng | Nguy cơ lộ toàn bộ mật khẩu khi dữ liệu/khóa bị chiếm |
| Thuật toán nào đang dùng? | Argon2id, scrypt, bcrypt hoặc PBKDF2 với cấu hình phù hợp | Hash nhanh khiến tấn công offline tiết kiệm chi phí |
| Salt có ngẫu nhiên và riêng từng bản ghi? | CSPRNG; salt/metadata lưu được cùng hash | Lộ việc trùng mật khẩu, có thể tái sử dụng công việc tính sẵn |
| Cost được chọn thế nào? | Benchmark độ trễ, RAM và tải đồng thời; có mức sàn và lộ trình tăng | Cấu hình thấp dễ đoán; quá cao có thể tạo DoS |
| Chính sách mật khẩu có chặn giá trị yếu? | Độ dài hợp lý, blocklist, hỗ trợ passphrase/password manager | Các ứng viên phổ biến có thể bị đoán rất sớm |
| Có hỗ trợ hash cũ và nâng cấp? | Verify theo metadata cũ, rehash sau khi xác minh hợp lệ | Không thể tăng chi phí của hash cũ một cách an toàn |
| Luồng đăng nhập và reset được bảo vệ? | Rate limit, MFA, thông báo lỗi chung, token reset một lần | Hash mạnh không ngăn credential stuffing/phishing/chiếm phiên |
| Có lỗi cắt/chuẩn hóa đầu vào? | Cách xử lý byte/Unicode nhất quán, không tự truncation | Hai mật khẩu khác nhau có thể bị hệ thống nhận như một |

Khi cải tiến cấu hình, **đừng chỉ tăng độ dài digest** hoặc đổi SHA-256 thành SHA-512 rồi cho rằng đã giải quyết vấn đề. Điều cần đạt là thuật toán có chi phí mỗi phép thử phù hợp, salt riêng và mật khẩu khó đoán.

### Phân biệt phòng vệ online và offline

- **Online:** tấn công qua API đăng nhập; hệ thống kiểm soát được số lần thử bằng rate limit, MFA, đánh giá rủi ro, khóa tạm hoặc các biện pháp phù hợp.
- **Offline:** kẻ tấn công có bản sao database và kiểm tra ứng viên trên máy của họ; chính sách giới hạn thử tại API **không trực tiếp** hạn chế được tốc độ thử hash đã bị lộ.
- **Lớp bổ sung:** pepper giữ ngoài database có thể tăng khả năng chống tình huống chỉ lộ database, nhưng cần quản trị secret cẩn thận và không thay thế thuật toán password hashing hoặc salt.

## 9. Bài tập phân tích

Một hệ thống có 20.000 người dùng lưu `SHA256(salt || password)`, salt ngẫu nhiên 16 byte riêng từng tài khoản. Người quản lý nói: «SHA-256 chống collision tốt, lại có salt, vậy database bị lộ cũng khó đoán mật khẩu».

Hãy trả lời:

1. Phát biểu đó đúng ở phần nào và thiếu ở phần nào?
2. Khi kẻ tấn công biết một `salt` và `digest` mục tiêu, họ cần tìm collision bất kỳ hay một ứng viên khớp digest của mục tiêu?
3. Vì sao salt không khiến mỗi phép SHA-256 trở nên tốn kém?
4. Nếu hai người cùng đặt `123456`, salt riêng giúp gì? Điều gì vẫn không được giải quyết?
5. Tại sao thay toàn bộ SHA-256 bằng Argon2id cần mật khẩu gốc tại thời điểm người dùng xác minh hoặc reset?

**Gợi ý lời giải:** salt giảm tái sử dụng bảng hash tính sẵn và che việc các tài khoản dùng cùng mật khẩu, nhưng **SHA-256 vẫn tính rất nhanh**; kẻ tấn công có thể thử từ điển riêng với salt đã lộ. Họ cần preimage cho một hash mục tiêu, không cần collision tùy ý. Hệ thống nên chuyển sang Argon2id hoặc lựa chọn chuyên dụng phù hợp, benchmark chi phí và nâng cấp hash khi người dùng xác minh mật khẩu hoặc đặt lại.

### Câu hỏi tự kiểm tra nhanh

- Vì sao độ phức tạp birthday attack `2^(n/2)` không phải thước đo trực tiếp để đánh giá mật khẩu được lưu an toàn?
- Nếu tìm được một mật khẩu **khác mật khẩu gốc** nhưng xác minh được với hash mục tiêu, hệ thống sẽ xử lý thế nào?
- Vì sao một hash có salt riêng vẫn có thể bị dò đoán ngoại tuyến?
- Có thể thay Argon2id bằng HKDF đơn lẻ để làm password hashing không? Vì sao?
- Khi nào việc collision trở thành một vấn đề trọng tâm của một giao thức mật mã khác?

**Điểm cần ghi nhớ:** collision resistance là tính chất quan trọng của hash mật mã, nhưng **mục tiêu trực tiếp khi tấn công password hash đã lộ là tìm một ứng viên được chấp nhận cho hash của tài khoản đích**. Chống đoán ngoại tuyến cần mật khẩu khó dự đoán, salt riêng, password hashing có chi phí thích hợp và quy trình nâng cấp hash; đồng thời phải bảo vệ đăng nhập, khôi phục và phiên bằng các lớp an toàn bổ sung.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — nguyên tắc dùng password hashing, salt, pepper và điều chỉnh cost.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — mô tả Argon2 và thiết kế memory-hard.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu về mật khẩu và các biện pháp xác thực.
- NIST, [FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — nền tảng về các hàm hash mật mã SHA-2.
