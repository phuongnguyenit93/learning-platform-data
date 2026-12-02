# Khi nào dùng bcrypt?

**Chương:** bcrypt  
**Chủ đề:** Khi nào dùng bcrypt  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, lựa chọn giữa Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, thiết lập work factor, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **bcrypt phù hợp khi nào**, đặc biệt với hệ thống đã vận hành bcrypt, cần tương thích định dạng hash hoặc bị ràng buộc thư viện.
2. Phân biệt tính chất của bcrypt với **Argon2id, scrypt và PBKDF2**, tránh kết luận “bcrypt luôn tốt nhất” hoặc “bcrypt đã lỗi thời nên phải bỏ lập tức”.
3. Hiểu **work factor theo thang lũy thừa**, salt riêng và giới hạn đầu vào **72 byte** ở nhiều triển khai bcrypt.
4. Viết code hash/verify an toàn bằng thư viện bcrypt, đồng thời xác định những gì đoạn code mẫu chưa bao gồm.
5. Thiết kế lộ trình **xác minh hash cũ và nâng cấp dần sang Argon2id** mà không làm gián đoạn đăng nhập hay vô tình thay đổi ý nghĩa mật khẩu.
6. Đánh giá chi phí CPU, thông lượng đăng nhập, chính sách chống brute force và khả năng quá tải dịch vụ.

## 1. Bcrypt đóng vai trò gì trong lưu mật khẩu?

**bcrypt** là thuật toán dẫn xuất/băm mật khẩu có **salt** và tham số chi phí điều chỉnh được. Bcrypt được xây dựng trên quá trình thiết lập khóa của Blowfish, nhằm làm một lần thử mật khẩu đủ tốn tài nguyên để giảm tốc độ dò đoán hàng loạt so với việc dùng hash mật mã tổng quát như SHA-256 trực tiếp.

Khi đăng ký hoặc đổi mật khẩu, ứng dụng đưa mật khẩu vào thư viện bcrypt, thư viện tạo một giá trị xác minh có thể lưu trong DB. Khi đăng nhập, ứng dụng dùng **API verify/checkpw** để kiểm tra ứng viên với chuỗi bcrypt hash đã lưu. Không cần và không thể “giải mã bcrypt hash” để lấy lại mật khẩu gốc.

Vấn đề chính của password hashing là kẻ tấn công có thể **sao chép hash từ cơ sở dữ liệu** rồi thử mật khẩu offline; khi đó rate limit của API không còn tác dụng. Bcrypt tăng chi phí **mỗi phép thử** so với SHA-256 trực tiếp, nhưng không làm mật khẩu yếu thành không thể đoán và không có đặc tính **memory-hard** như Argon2id hoặc scrypt.

**Quy tắc lựa chọn thực tế:** với hệ thống mới có hỗ trợ thuật toán và thư viện tốt, thường **ưu tiên Argon2id**; với hệ thống đang dùng bcrypt đúng cách, bcrypt vẫn có thể là lựa chọn tiếp tục vận hành trong giai đoạn cần tương thích, kiểm soát rủi ro và nâng cấp dần.

## 2. Khi nào nên tiếp tục sử dụng bcrypt?

Không có một câu trả lời duy nhất cho mọi ứng dụng. Cần nhìn vào trạng thái lưu trữ hiện tại, năng lực vận hành, yêu cầu tương thích và mô hình đe dọa.

| Tình huống | bcrypt có phù hợp? | Hành động ưu tiên |
| --- | --- | --- |
| **Dịch vụ hiện tại đã lưu bcrypt hash** với salt riêng, cost được theo dõi, thư viện được duy trì | **Có thể tiếp tục** trong lúc đánh giá nâng cấp | Duy trì verify đúng định dạng, benchmark chi phí và thiết lập kế hoạch rehash |
| **Hệ thống mới** hỗ trợ Argon2id và có ngân sách RAM hợp lý | Thường **không phải lựa chọn mặc định tốt nhất** | Dùng Argon2id, đo `m/t/p` và giới hạn KDF đồng thời |
| Nền tảng chỉ có triển khai bcrypt đáng tin cậy, chưa hỗ trợ Argon2id/scrypt | **Có thể là lựa chọn thực tiễn** | Chọn cost theo benchmark, kiểm thử 72 byte, lên lịch bổ sung KDF phù hợp hơn |
| Ứng dụng cần xác minh bcrypt hash đã tồn tại khi chuyển sang nền tảng mới | **Có, cho đường legacy verify** | Phân loại hash theo định dạng; hash tạo mới ưu tiên thuật toán hiện hành |
| Quy định triển khai yêu cầu cơ chế dẫn xuất được phê duyệt/đánh giá theo tiêu chuẩn cụ thể | Phải **kiểm tra yêu cầu**, không mặc định bcrypt đáp ứng | Xem xét PBKDF2-HMAC hoặc giải pháp khác phù hợp yêu cầu và bản triển khai đã được xác thực |
| Cần hỗ trợ passphrase Unicode dài mà thư viện bcrypt giới hạn 72 byte | **Cần thận trọng** | Ưu tiên Argon2id; không âm thầm cắt mật khẩu |
| Cần tăng chi phí thử đoán bằng bộ nhớ để gây bất lợi cho phần cứng song song | bcrypt **không tối ưu cho mục tiêu này** | Cân nhắc Argon2id hoặc scrypt |
| Có nguy cơ lượng lớn request đăng nhập làm cạn tài nguyên | bcrypt vẫn cần giới hạn tải | Rate limit, hàng đợi KDF hữu hạn, MFA/passkey và giám sát |

### Trường hợp 1 — Hệ thống hiện hữu đã dùng bcrypt

Một ứng dụng có hàng triệu tài khoản dùng bcrypt không nhất thiết phải buộc toàn bộ người dùng đổi mật khẩu chỉ vì muốn chuyển sang Argon2id. Bcrypt có thể tiếp tục **xác minh những hash cũ**; khi người dùng đăng nhập thành công, ứng dụng có cơ hội tạo hash mới bằng Argon2id.

Cách này giảm chi phí chuyển đổi đột ngột, bảo toàn trải nghiệm cho người dùng đang hoạt động và giữ nguyên tắc **không khôi phục mật khẩu gốc từ hash**. Tuy vậy, phải đánh giá version, work factor, đầu vào dài, tiền xử lý mật khẩu và các giới hạn đã tồn tại trong hệ thống cũ.

### Trường hợp 2 — Có ràng buộc nền tảng hoặc thư viện

Nếu runtime hoặc môi trường chỉ cung cấp bcrypt đáng tin cậy, nó có thể là phương án phù hợp hơn việc tự viết Argon2 hoặc tự lặp SHA-256 để tạo “thuật toán riêng”. Điều kiện là thư viện phải được duy trì, cost được lựa chọn đúng, salt được sinh ngẫu nhiên và các vấn đề 72 byte/Unicode được giải quyết minh bạch.

Điều này **không có nghĩa** nên giữ ràng buộc nền tảng vô thời hạn. Đưa khả năng hỗ trợ Argon2id vào kế hoạch kỹ thuật khi có thể.

### Trường hợp 3 — Tương thích với các hệ thống hoặc dịch vụ khác

Bcrypt xuất hiện lâu trong các framework xác thực, nên một hệ thống liên quan có thể còn sử dụng nó. Khi chuyển đổi, hãy xác minh rằng các thư viện xử lý cùng **prefix/version**, độ dài đầu vào, encoding và cost. Đừng giả định hai thư viện cùng mang tên “bcrypt” luôn có hành vi giống hệt với dữ liệu legacy hoặc chuỗi trên 72 byte.

## 3. Khi nào nên chọn Argon2id, scrypt hoặc PBKDF2?

| Thuật toán | Cách tạo chi phí | Điểm cần cân nhắc | Vai trò điển hình |
| --- | --- | --- | --- |
| **Argon2id** | Bộ nhớ, thời gian và song song: `m/t/p` | Dùng RAM đáng kể; phải benchmark và giới hạn đồng thời | Ưu tiên cho nhiều hệ thống lưu mật khẩu mới |
| **scrypt** | Bộ nhớ và CPU: `N/r/p` | Cần điều chỉnh bộ nhớ, tham số, thư viện | Thay thế memory-hard khi Argon2id không khả dụng |
| **bcrypt** | Cost tăng theo lũy thừa 2, chủ yếu CPU | Nhiều triển khai giới hạn 72 byte; thiếu memory-hardness hiện đại | Legacy, tương thích, môi trường bị hạn chế |
| **PBKDF2-HMAC** | Số vòng lặp HMAC | Không memory-hard; tăng vòng lặp có chi phí CPU | Nhu cầu tương thích hoặc tiêu chuẩn đặc thù |
| **SHA-256 trực tiếp** | Rất nhanh, không có password work factor tương ứng | Dò đoán offline rẻ | **Không dùng riêng để lưu mật khẩu** |

Đừng so sánh `bcrypt cost=12`, `Argon2id time_cost=3` và `PBKDF2 iterations=600000` bằng giá trị số. Cơ chế chi phí của chúng khác nhau; cả mức độ chống thử đoán lẫn độ trễ xác minh đều phải được đánh giá theo thuật toán và thiết bị thực tế.

**Salt** giải quyết việc hai tài khoản có cùng mật khẩu tạo bộ xác minh khác nhau và hạn chế dùng lại bảng hash tính trước; **work factor** làm từng lần thử tốn tài nguyên. Cả hai đều cần thiết, bất kể chọn bcrypt, Argon2id, scrypt hay PBKDF2.

## 4. Work factor của bcrypt: vì sao cost tăng nhanh?

Trong bcrypt, tham số thường được gọi là **cost**, **work factor** hoặc `rounds`. Với cách biểu diễn thông dụng, công việc cốt lõi tỷ lệ gần với `2^cost`; tăng cost thêm 1 thường khiến lượng công việc xấp xỉ **gấp đôi**, không phải chỉ thêm một vòng lặp.

Bảng sau là **tỷ lệ lý thuyết của phần công việc cốt lõi**, không phải số đo thời gian trên phần cứng cụ thể:

| bcrypt cost | Giá trị `2^cost` | Tương quan với cost 10 |
| ---: | ---: | ---: |
| 10 | 1.024 | 1× |
| 11 | 2.048 | 2× |
| 12 | 4.096 | 4× |
| 13 | 8.192 | 8× |
| 14 | 16.384 | 16× |

Nếu nâng cost từ 12 lên 14, lượng công việc cốt lõi có thể tăng khoảng bốn lần, nhưng **độ trễ thực đo không nhất thiết tăng đúng bốn lần** vì overhead, CPU, tải máy và cách triển khai.

### Chọn cost sao cho phù hợp

1. Xác định thuật toán/thư viện sẽ chạy tại production, bao gồm phiên bản và kiến trúc CPU.
2. Lấy mức cost khởi điểm từ hướng dẫn chuyên môn hiện hành, **không coi một số cố định** là đúng cho mọi phần cứng.
3. Benchmark hash và verify bằng mật khẩu **giả lập**, đo p50/p95/p99, CPU và throughput khi có nhiều request đồng thời.
4. Kiểm tra tổng tải của đăng ký, đăng nhập, đổi mật khẩu, reset mật khẩu và nâng cấp hash cùng chạy.
5. Đặt **giới hạn KDF đồng thời** và cơ chế backpressure để một lượng request sai không làm nghẽn toàn hệ thống.
6. Ghi nhận cost trong bộ xác minh đã lưu, giữ khả năng verify hash cũ và lên kế hoạch nâng cấp theo thời gian.

Bcrypt thường tiêu tốn CPU đáng kể nhưng **không bắt buộc dùng vùng RAM lớn theo cấu hình** như Argon2id/scrypt. Vì vậy chỉ nhìn vào “verify mất bao nhiêu mili giây trên CPU máy chủ” không chứng minh kẻ tấn công với GPU/ASIC cũng tốn thời gian theo đúng tỷ lệ đó.

## 5. Định dạng hash bcrypt chứa những gì?

Một chuỗi bcrypt hash thường có dạng:

```text
$2b$12$<22 ký tự salt đã mã hóa><31 ký tự digest đã mã hóa>
│   │       │                        │
│   │       └─ salt riêng            └─ kết quả bcrypt
│   └─ cost = 12 (minh họa)
└─ phiên bản/prefix bcrypt
```

Độ dài của encoded hash thông dụng là **60 ký tự ASCII**, dù mật khẩu gốc có thể dài nhiều ký tự. Đây là một định dạng để **lưu và xác minh**, không chứa mật khẩu có thể giải mã.

Các prefix như `$2a$`, `$2b$`, `$2y$` có thể xuất hiện trong dữ liệu cũ hoặc các hệ sinh thái khác nhau; hành vi hỗ trợ và tương thích cần xác nhận theo thư viện cụ thể. Không tự đổi prefix bằng thao tác chuỗi rồi cho rằng kết quả đã được nâng cấp.

**Không tự tách salt rồi gọi SHA-256/Blowfish thủ công**, không so sánh hai chuỗi hash tạo mới bằng `==` để kết luận mật khẩu giống nhau. Do mỗi lần hash thường có salt riêng, ngay cả hai lần hash cùng một mật khẩu cũng có thể khác nhau. Hãy gọi API `checkpw`/verify của thư viện.

## 6. Giới hạn 72 byte: điều kiện quyết định quan trọng nhất

Nhiều triển khai bcrypt chỉ sử dụng **72 byte đầu tiên** của đầu vào, và một số thư viện mới hơn **từ chối** mật khẩu dài hơn 72 byte thay vì âm thầm cắt. Chính sách cần dựa trên **hành vi phiên bản đang chạy**, không dựa trên giả định chung.

Ví dụ với chuỗi ASCII:

```text
P1 = "A" lặp đúng 72 lần + "alpha"
P2 = "A" lặp đúng 72 lần + "beta"
```

Nếu một triển khai cũ âm thầm chỉ xét 72 byte đầu, hai mật khẩu khác nhau ở phần cuối này có thể cho **cùng kết quả verify với một hash bcrypt**. Người dùng nghĩ toàn bộ mật khẩu dài đã được bảo vệ, trong khi phần sau byte 72 không tham gia xác minh.

### 72 byte không đồng nghĩa 72 ký tự

| Đầu vào | Số code point | Byte UTF-8 | Tương quan với ngưỡng 72 byte |
| --- | ---: | ---: | --- |
| 72 chữ `A` | 72 | 72 | Đúng ngưỡng |
| 73 chữ `A` | 73 | 73 | Vượt ngưỡng |
| 36 chữ `á` dạng dựng sẵn | 36 | 72 | Đúng ngưỡng |
| 37 chữ `á` dạng dựng sẵn | 37 | 74 | Vượt ngưỡng |
| 18 emoji `🔒` | 18 | 72 | Đúng ngưỡng |
| 19 emoji `🔒` | 19 | 76 | Vượt ngưỡng |

Dữ liệu Unicode có thể được biểu diễn theo nhiều dạng chuẩn hóa. Ví dụ một chữ có dấu có thể là **một code point dựng sẵn** hoặc **chữ cái cùng dấu kết hợp**; hai chuỗi nhìn giống nhau có thể có số byte khác nhau. Chính sách chuẩn hóa (nếu có) phải giống nhau ở lúc tạo hash và verify, có chiến lược tương thích cho tài khoản cũ.

**Không khắc phục bằng cách tự cắt xuống 72 byte rồi báo thành công.** Điều đó thay đổi bí mật người dùng tin rằng mình đã đặt. Nếu thư viện bcrypt không hỗ trợ mật khẩu/passphrase dài theo chính sách sản phẩm, giải pháp ưu tiên là hỗ trợ password KDF không có hạn chế bcrypt này, chẳng hạn Argon2id.

### Vấn đề với chính sách cho phép passphrase dài

Các hướng dẫn xác thực hiện đại yêu cầu hỗ trợ mật khẩu dài, gồm khả năng chấp nhận **ít nhất 64 ký tự** theo NIST SP 800-63B. Do Unicode code point có thể chiếm nhiều byte, một hệ thống giới hạn cứng 72 byte **không thể mặc nhiên tuyên bố hỗ trợ mọi mật khẩu 64 ký tự Unicode**.

Khi phải dùng bcrypt trong hệ thống hiện có, cần công bố chính xác giới hạn thực tế, kiểm thử các client và có lộ trình giải quyết bất tương thích. Với hệ thống mới hỗ trợ passphrase Unicode dài, Argon2id thường đơn giản và phù hợp hơn.

### Bcrypt và tiền xử lý đầu vào

Một số hệ thống dùng **pre-hashing** trước bcrypt để khắc phục giới hạn byte; tuy nhiên làm sai sẽ tạo lỗi mật mã hoặc tương thích. Ví dụ đưa **raw digest nhị phân** vào triển khai bcrypt có xử lý byte NUL đặc biệt, hoặc thêm pepper bằng phép nối tùy ý, có thể làm mất ý nghĩa mật khẩu.

Không tùy tiện triển khai `bcrypt(SHA256(password))` rồi giả định an toàn. Nếu cần pre-hashing trong một hệ thống buộc phải giữ bcrypt, hãy dùng **thiết kế và cách mã hóa đầu vào đã được đánh giá**, cân nhắc HMAC có pepper được giữ ngoài DB khi phù hợp, versioning rõ ràng, kiểm thử byte/NUL và cơ chế migration. Với dự án mới, tránh thêm lớp biến đổi không cần thiết bằng cách chọn KDF thích hợp ngay từ đầu.

## 7. Ví dụ Python: tạo và xác minh bcrypt hash

Ví dụ minh họa thư viện Python `bcrypt`. `rounds=12` chỉ là **giá trị học tập**, phải benchmark và đối chiếu khuyến nghị hiện hành nếu dùng thật. Ví dụ chọn **từ chối rõ ràng** mật khẩu vượt 72 byte UTF-8 trong đường tạo mới; giới hạn này không phù hợp với mọi chính sách mật khẩu, nên nếu sản phẩm cần mật khẩu dài hơn, hãy ưu tiên Argon2id.

```python
# python -m pip install bcrypt
import bcrypt

EXAMPLE_COST = 12
BCRYPT_MAX_BYTES = 72

def _encode_new_password(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Mật khẩu không hợp lệ")

    # Chính sách chuẩn hóa Unicode, độ dài tối thiểu, mật khẩu bị lộ...
    # cần được xử lý nhất quán ở tầng ứng dụng.
    password_bytes = value.encode("utf-8")

    if len(password_bytes) > BCRYPT_MAX_BYTES:
        raise ValueError("Mật khẩu vượt giới hạn byte của bcrypt")

    return password_bytes

def hash_new_password(password: str) -> str:
    raw = _encode_new_password(password)

    # gensalt tạo salt ngẫu nhiên; hashpw trả encoded hash
    # có prefix, cost và salt. Không lưu plaintext password.
    encoded = bcrypt.hashpw(
        raw,
        bcrypt.gensalt(rounds=EXAMPLE_COST),
    )
    return encoded.decode("ascii")

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        raw = _encode_new_password(password)
        encoded = stored_hash.encode("ascii")
        return bcrypt.checkpw(raw, encoded)
    except (ValueError, TypeError, UnicodeEncodeError):
        return False
```

**Các giới hạn quan trọng của ví dụ:**

- Hàm `verify_password` dùng chính sách **từ chối trên 72 byte**. Nó phù hợp với **bản ghi mới** do `hash_new_password` tạo theo chính sách này, **không đủ làm bộ xác minh cho mọi bản ghi legacy**: một số hệ thống cũ từng cắt âm thầm, có quy tắc tiền xử lý khác hoặc dùng thư viện có hành vi khác.
- Không tự `trim()` khoảng trắng, chuyển chữ hoa/thường hay tự thay đổi Unicode ở một luồng mà không thay đổi các luồng khác. Nếu chọn chuẩn hóa Unicode, gắn chính sách với version để verify dữ liệu cũ chính xác.
- Không chấp nhận mật khẩu dài hơn vì thư viện “tình cờ không báo lỗi”. Cần phân biệt có **xác minh đầy đủ input** hay không.
- Dùng thông báo lỗi đăng nhập chung cho sai mật khẩu; phần vận hành cần phân biệt lỗi dữ liệu hash hỏng hoặc cấu hình sai để cảnh báo, không biến mọi sự cố hệ thống thành “người dùng nhập sai”.
- Đoạn code không bao gồm rate limit, MFA, TLS, xử lý phiên, chống enumeration, reset token, bảo vệ DB hoặc kết nối secret manager.
- Không log password, password bytes, token hoặc hash theo cách làm tăng bề mặt lộ dữ liệu.

### Kiểm chứng salt riêng

```python
pwd = "synthetic-test-password"

first = hash_new_password(pwd)
second = hash_new_password(pwd)

assert first != second        # Salt ngẫu nhiên riêng mỗi lần tạo
assert verify_password(pwd, first)
assert verify_password(pwd, second)
assert not verify_password("wrong-password", first)
```

Đây là kiểm tra nhỏ cho hành vi thư viện; nó không thay thế thử tải và kiểm thử phòng brute force.

## 8. Ước lượng cost bằng benchmark, không bằng suy đoán

Khi chọn bcrypt cost, nên đo thời gian tạo hash và verify ở môi trường gần production. Một ví dụ benchmark tối giản:

```python
import statistics
import time
import bcrypt

test_bytes = b"synthetic-benchmark-password"
samples_ms = []

for _ in range(25):
    encoded = bcrypt.hashpw(test_bytes, bcrypt.gensalt(rounds=12))
    start = time.perf_counter()
    assert bcrypt.checkpw(test_bytes, encoded)
    samples_ms.append((time.perf_counter() - start) * 1000)

print("Median verify (ms):", statistics.median(samples_ms))
print("Max sample (ms):", max(samples_ms))
```

Mẫu trên đo verify tuần tự, không đo tải đồng thời. Cần đo riêng thời gian tạo hash, p95/p99 verify trong ứng dụng thật, CPU và giới hạn số request đồng thời. Các kết quả từ laptop phát triển không đại diện toàn bộ môi trường production.

Một bảng benchmark dành cho quyết định triển khai có thể ghi như sau; **không điền số giả định** vào các cột đo:

| Tham số | p50 verify (ms) | p95 verify (ms) | CPU khi đồng thời | Throughput xác minh | Kết luận |
| --- | --- | --- | --- | --- | --- |
| bcrypt cost = cấu hình A | *Đo thật* | *Đo thật* | *Đo thật* | *Đo thật* | Xem xét |
| bcrypt cost = cấu hình B | *Đo thật* | *Đo thật* | *Đo thật* | *Đo thật* | Xem xét |
| Argon2id m/t/p = cấu hình C | *Đo thật* | *Đo thật* | *Đo thật* | *Đo thật* | Xem xét |

Đừng chỉ tăng cost đến khi một phép verify mất nhiều giây. Nếu mỗi lần xác minh quá nặng, người dùng hợp lệ sẽ bị chậm và kẻ tấn công có thể gây cạn CPU bằng nhiều request sai. Mục tiêu là **chi phí chống đoán offline cao trong ngân sách phục vụ online hợp lý**.

## 9. Quy trình chọn bcrypt trong một hệ thống thực tế

Một nhóm kỹ thuật có thể sử dụng chuỗi quyết định sau:

```mermaid
flowchart TD
    A["Chọn password KDF"] --> B{"Dự án mới hỗ trợ Argon2id?"}
    B -->|Có| C["Ưu tiên Argon2id, benchmark m/t/p"]
    B -->|Không| D{"Có bcrypt được duy trì và kiểm thử?"}
    D -->|Không| E["Đánh giá scrypt/PBKDF2 và ràng buộc nền tảng"]
    D -->|Có| F{"Chính sách mật khẩu có thể vượt 72 byte?"}
    F -->|Có| G["Ưu tiên KDF khác hoặc thiết kế được thẩm định"]
    F -->|Không| H["Kiểm tra cost, salt, tương thích và thử tải"]
    H --> I["Bảo vệ login, chuẩn bị lộ trình nâng cấp"]
    C --> I
    G --> I
    E --> I
```

Đây là sơ đồ hỗ trợ quyết định, **không phải tiêu chuẩn tự động chứng nhận bảo mật**. Dù chọn nhánh nào, cần đối chiếu yêu cầu tuân thủ, rủi ro offline guessing, đặc điểm người dùng và khả năng vận hành thực tế.

### Checklist trước khi phê duyệt tiếp tục bcrypt

1. Thư viện và phiên bản đã được kiểm thử, có kế hoạch cập nhật/bảo trì.
2. Bản ghi chứa **salt ngẫu nhiên riêng** và metadata đủ để verify đúng phiên bản/cost.
3. Chọn cost bằng hướng dẫn chuyên môn và benchmark, không mặc định dựa trên máy phát triển.
4. Kiểm thử ranh giới **72 byte**, Unicode, NUL nếu có dữ liệu legacy và hành vi của mọi client.
5. Hash mới không được **cắt âm thầm** hoặc chuẩn hóa khác với verify.
6. Rate limit, phát hiện tự động hóa, MFA/passkey và bảo vệ reset mật khẩu đã được thiết kế.
7. Có giới hạn CPU/concurrency, hàng đợi hữu hạn, quan sát latency và khả năng xử lý DoS.
8. Có chính sách **nâng cấp hash cũ** và xác minh được dữ liệu legacy trước khi thay thế.
9. Không ghi plaintext password, hash, token hoặc pepper vào log một cách tùy tiện.
10. Nếu dùng pepper, bí mật phải được quản lý **ngoài DB** với quyền truy cập và kế hoạch rotation riêng.

## 10. Nâng cấp bcrypt sang Argon2id khi đăng nhập

Password hash không phải dữ liệu được mã hóa hai chiều; ứng dụng **không thể giải mã bcrypt hash** rồi chuyển thành Argon2id hash của mật khẩu cũ nếu không có mật khẩu gốc. Có thể nâng cấp an toàn khi người dùng vừa cung cấp mật khẩu hợp lệ trong phiên đăng nhập.

Quy trình:

1. Đọc hash đang lưu và nhận diện thuật toán/phiên bản từ định dạng được hỗ trợ.
2. Xác minh mật khẩu theo **đúng quy tắc đã dùng lúc tạo hash cũ**, gồm encoding, tiền xử lý/pepper, giới hạn byte và phiên bản thư viện.
3. Khi đúng, kiểm tra chính sách xác thực bổ sung (MFA hoặc đánh giá rủi ro) trước khi cấp phiên.
4. Nếu hash đang ở bcrypt hoặc chi phí không còn phù hợp, tạo **Argon2id hash mới từ mật khẩu vừa được xác minh** với salt mới và tham số hiện hành.
5. Cập nhật DB **theo điều kiện hash hiện tại vẫn là hash cũ** để tránh ghi đè một thao tác đổi mật khẩu/reset xảy ra song song.
6. Theo dõi số tài khoản đã chuyển đổi và kế hoạch xử lý những tài khoản ít hoạt động.

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Đọc hash và metadata"]
    B --> C{"Định dạng hash?"}
    C -->|bcrypt legacy| D["Verify với chính sách bcrypt cũ"]
    C -->|Argon2id hiện hành| E["Verify Argon2id"]
    D --> F{"Xác minh thành công?"}
    E --> F
    F -->|Không| G["Từ chối chung; ghi nhận thất bại"]
    F -->|Có| H{"Có cần nâng cấp?"}
    H -->|Không| I["Tiếp tục kiểm tra MFA và cấp phiên"]
    H -->|Có| J["Tạo Argon2id hash mới từ mật khẩu đã verify"]
    J --> K["Compare-and-swap DB; xử lý race"]
    K --> I
```

### Một điểm khó: tài khoản bcrypt cũ từng cắt 72 byte

Nếu bản ghi được tạo từ thư viện **âm thầm bỏ phần sau byte 72**, việc verify “thành công” có thể chỉ chứng minh **72 byte đầu đúng**; phần cuối người dùng vừa nhập có thể khác mật khẩu gốc ban đầu. Do đó việc rehash ngay toàn bộ ứng viên thành Argon2id có thể tạo ra mật khẩu mới ngoài ý muốn.

Khi phát hiện hoặc nghi ngờ loại dữ liệu này, cần có **chính sách migration riêng**: đánh giá phạm vi, yêu cầu người dùng đặt lại mật khẩu bằng cơ chế khôi phục đáng tin cậy hoặc step-up đủ mạnh, tránh tự giả định phần sau byte 72 đã được xác minh. Đừng tự sửa bằng cách đưa mật khẩu đã cắt vào Argon2id, vì điều đó tiếp tục giữ lại bí mật yếu hơn.

### Ví dụ pseudocode migration

```text
login(user, password):
    record = get_password_verifier(user)

    if record.scheme == "bcrypt-legacy":
        result = verify_using_exact_legacy_policy(password, record)
        if not result:
            reject_login()

        if record.may_have_silent_truncation:
            require_safe_password_replacement_flow()
            # Không tuyên bố suffix >72 byte đã được xác minh.
        else:
            replacement = argon2id_hash(password, new_random_salt)
            compare_and_swap_hash(record.original_hash, replacement)

    elif record.scheme == "argon2id":
        require(argon2id_verify(record, password))
        if parameters_are_stale(record):
            compare_and_swap_hash(
                record.original_hash,
                argon2id_hash(password, new_random_salt)
            )
    else:
        reject_unsupported_verifier()

    complete_mfa_and_session_controls()
```

Đây là **mô hình logic**, không phải mã chạy được. Việc chuyển đổi và xử lý rủi ro legacy cần thiết kế cụ thể với thư viện và dữ liệu hiện tại; không nên kích hoạt đường “legacy” quá rộng cho các định dạng không xác định.

## 11. Chi phí bcrypt và bảo vệ endpoint đăng nhập

Bcrypt có work factor CPU, nên nếu không điều tiết, hàng nghìn request đăng nhập sai cũng có thể tiêu thụ nhiều CPU của auth service. Password KDF tăng chi phí thử đoán nhưng **không thay thế** cơ chế chống brute force online.

Các lớp bảo vệ cần phối hợp:

- **Rate limit nhiều chiều** theo tài khoản, IP/nguồn, thiết bị/phiên và dấu hiệu tự động hóa; tránh khóa tài khoản vĩnh viễn chỉ vì vài lần sai.
- **Giới hạn số phép bcrypt/Argon2id đồng thời** để một đợt request không làm cạn tài nguyên; hàng đợi nên có giới hạn.
- **MFA hoặc passkey** giúp giảm rủi ro khi mật khẩu đã đúng nhưng bị lộ từ nguồn khác; password hashing không tự chặn credential stuffing.
- **Thông báo lỗi chung**, không tiết lộ tài khoản có tồn tại hay không qua phản hồi; cân nhắc chênh lệch thời gian với ngân sách xác minh để tránh mở đường DoS.
- **Bảo vệ tất cả đường xác thực**, gồm API mobile, đổi mật khẩu, reset mật khẩu, mã khôi phục và phát hành phiên.
- **Giới hạn kích thước body và password input** trước KDF, nhưng hỗ trợ passphrase dài theo chính sách đã công bố.
- **Theo dõi p95/p99 latency, CPU, lỗi timeout, rate limit và hành vi đăng nhập bất thường**; không ghi mật khẩu vào log.

Ở trường hợp database bị sao chép, đối phương thử mật khẩu **offline** trên máy của họ, nên các giới hạn request nói trên không áp dụng. Độ khó đoán của mật khẩu, salt và chi phí bcrypt đang lưu mới quyết định mức chi phí thử ứng viên trong tình huống này.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng SHA-256 trực tiếp vì “bcrypt quá chậm” | Mỗi phép đoán offline rất rẻ | Dùng password KDF, benchmark và điều tiết tải |
| Chọn bcrypt cho mọi hệ thống mới theo thói quen | Bỏ qua KDF memory-hard và vấn đề 72 byte | Đánh giá Argon2id/scrypt trước |
| Lưu salt cố định dùng chung | Tăng khả năng dùng lại kết quả và lộ trùng mật khẩu | Để thư viện tạo salt riêng ngẫu nhiên |
| Cắt input đến 72 byte trước khi hash | Phần còn lại của mật khẩu bị bỏ qua âm thầm | Từ chối minh bạch hoặc chuyển KDF hỗ trợ đầy đủ |
| Đếm 72 “ký tự” thay vì 72 byte | Mật khẩu Unicode có thể bị xử lý sai | Kiểm tra byte UTF-8 theo chính sách |
| Tin mọi phiên bản bcrypt xử lý input dài giống nhau | Có thể lỗi verify hoặc thay đổi ý nghĩa mật khẩu cũ | Kiểm thử từng thư viện/version, lập kế hoạch legacy |
| Lưu mật khẩu hai chiều để có thể “nâng cấp” | Tạo nguy cơ lộ bản rõ khi khóa bị lộ | Dùng hash một chiều, nâng cấp sau verify đúng |
| Tăng cost liên tục mà không thử tải | Nghẽn CPU, chậm login, tăng rủi ro DoS | Benchmark p95/p99 và giới hạn đồng thời |
| Đổi chuỗi prefix hash từ `2a` sang `2b` thủ công | Không bảo đảm tương thích hay đổi thuật toán | Dùng API verify đúng và rehash nếu cần |
| Coi verify legacy bị cắt là xác thực toàn bộ chuỗi >72 byte | Có thể chuyển sang Argon2id một suffix chưa từng được bảo vệ | Áp dụng quy trình reset/step-up có kiểm soát |
| Chỉ bảo vệ form login web | API hoặc luồng reset có thể bị thử không giới hạn | Kiểm soát mọi đường xác thực liên quan |
| Đưa plaintext password/hash vào log debug | Tăng bề mặt lộ thông tin xác thực | Log sự kiện tối thiểu, loại bỏ secret |

## 13. Kiểm thử trước khi dùng bcrypt trong production

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hash cùng một mật khẩu hai lần | Hai chuỗi khác nhau nhờ salt riêng, đều verify thành công |
| Đúng mật khẩu/sai mật khẩu | API checkpw trả kết quả chính xác và không lộ chi tiết nhạy cảm |
| Mật khẩu đúng 72 byte ASCII | Được xử lý đầy đủ theo chính sách ví dụ |
| Mật khẩu 73 byte ASCII | Từ chối rõ ràng trong đường tạo mới; không âm thầm truncate |
| Mật khẩu Unicode với 36 hoặc 37 chữ `á` NFC | Đếm đúng byte UTF-8; kiểm thử khác biệt 72/74 byte |
| Hai chuỗi chỉ khác sau byte thứ 72 | Không để hệ thống tuyên bố đã xác minh toàn bộ input nếu thư viện cắt suffix |
| Hash có prefix/cost legacy | Verify đúng hoặc xử lý trường hợp không được hỗ trợ có kiểm soát |
| Hash hỏng định dạng | Không cấp phiên; có tín hiệu lỗi vận hành phù hợp |
| Đăng ký/đổi mật khẩu/reset | Cùng chính sách xử lý đầu vào và cost hiện hành |
| Khôi phục tài khoản bcrypt legacy dài | Không bị khóa do thư viện mới từ chối >72 byte mà thiếu kế hoạch |
| Rehash bcrypt sang Argon2id | Chỉ sau xác minh hợp lệ; trường hợp cắt legacy được xử lý đặc biệt |
| Hai request cập nhật hash song song | Compare-and-swap ngăn ghi đè một lần đổi mật khẩu vừa hoàn tất |
| Nhiều đăng nhập sai cùng lúc | CPU/concurrency và hàng đợi không vượt ngân sách; có rate limit |
| DB bcrypt hash bị lộ giả định | Nhóm bảo mật đánh giá khả năng dò đoán offline và mức cost, không dựa vào API rate limit |
| Kiểm tra log và trace | Không chứa plaintext password, token, pepper hoặc giá trị trung gian nhạy cảm |

Nên có các **fixture hash legacy** được sinh từ dữ liệu thử nghiệm để kiểm tra tương thích sau khi nâng thư viện. Không dùng mật khẩu thật của người dùng làm dữ liệu kiểm thử.

## 14. Bài tập tình huống

Một ứng dụng thương mại đã lưu bcrypt hash nhiều năm. Dịch vụ xác thực được viết lại, dự định chọn Argon2id cho tài khoản mới. Nhóm kỹ thuật phát hiện thư viện cũ đôi khi cắt mật khẩu dài hơn 72 byte, còn thư viện mới từ chối input đó.

**Câu hỏi 1.** Có nên chuyển hết hash bcrypt cũ sang Argon2id bằng một câu lệnh cập nhật DB không?

**Gợi ý trả lời:** Không. Hash bcrypt không chứa mật khẩu gốc có thể khôi phục. Cần verify mật khẩu theo quy tắc cũ rồi rehash từ đầu vào đúng; trường hợp legacy từng cắt suffix cần quy trình đặt lại mật khẩu an toàn.

**Câu hỏi 2.** Nếu cùng mật khẩu cho hai người nhưng bcrypt hash khác nhau, điều đó có bất thường không?

**Gợi ý trả lời:** Không. Salt ngẫu nhiên riêng từng lần tạo hash khiến bộ xác minh khác nhau.

**Câu hỏi 3.** Nếu dịch vụ còn dùng bcrypt nhưng mỗi lần login bị chậm khi tăng cost, có nên giảm cost về mức thấp nhất để tăng thông lượng?

**Gợi ý trả lời:** Không. Cần benchmark, giới hạn concurrent KDF, tối ưu hạ tầng, rate limit và đưa migration sang KDF phù hợp vào kế hoạch. Hạ chi phí thiếu kiểm soát làm tăng rủi ro offline guessing.

**Câu hỏi 4.** Vì sao một passphrase 50 ký tự Unicode có thể vượt 72 byte bcrypt?

**Gợi ý trả lời:** Mỗi code point Unicode có thể chiếm nhiều byte UTF-8. Giới hạn bcrypt của nhiều triển khai tính theo **byte đầu vào**, không theo số ký tự nhìn thấy.

**Câu hỏi 5.** Sau khi một người dùng đăng nhập thành công bằng bcrypt hash cũ với mật khẩu 90 byte, có thể ngay lập tức kết luận toàn bộ 90 byte đúng rồi hash lại bằng Argon2id không?

**Gợi ý trả lời:** Nếu thư viện legacy có thể đã cắt ở byte 72, verify chỉ chứng minh phần tham gia thuật toán đã khớp. Cần kiểm tra chính sách cũ và có thể yêu cầu đặt lại mật khẩu hoặc xác thực bổ sung trước khi chuyển.

**Câu hỏi 6.** Bcrypt mạnh có thay thế việc bảo vệ reset-password token và phiên đăng nhập không?

**Gợi ý trả lời:** Không. Hash lưu trữ chỉ là một thành phần; reset token phải ngẫu nhiên, một lần sử dụng và hết hạn, session phải được quản lý/thu hồi đúng, còn endpoint cần rate limit/MFA.

## 15. Câu hỏi tự kiểm tra

**1. Bcrypt có còn phù hợp với mọi dự án mới không?**  
Không nên mặc định. Khi có Argon2id đáng tin cậy và tài nguyên phù hợp, Argon2id thường là lựa chọn ưu tiên. Bcrypt vẫn có giá trị cho legacy và một số ràng buộc nền tảng.

**2. Cost bcrypt tăng từ 12 lên 13 có ý nghĩa gì?**  
Lượng công việc cốt lõi thường xấp xỉ gấp đôi; thời gian thực tế vẫn phải đo trên phần cứng triển khai.

**3. Salt bcrypt có phải bí mật và có cần lưu ngoài DB không?**  
Không. Salt riêng ngẫu nhiên thường nằm trong encoded hash. Pepper nếu có mới là bí mật bổ sung cần quản lý ngoài DB.

**4. Vì sao không dùng SHA-256 trực tiếp thay bcrypt để tăng tốc login?**  
Hash nhanh làm thử đoán offline rẻ hơn nhiều khi DB bị lộ. Password KDF được thiết kế để làm mỗi ứng viên tốn chi phí.

**5. 72 byte và 72 ký tự có giống nhau?**  
Không. Với UTF-8, nhiều ký tự Unicode dùng hơn một byte. Phải kiểm tra theo byte và hành vi thư viện.

**6. Có thể so sánh hai bcrypt hash được tạo mới để kiểm tra mật khẩu giống nhau không?**  
Không. Salt ngẫu nhiên làm kết quả khác nhau. Phải gọi API verify với hash đã lưu.

**7. Đổi bcrypt sang Argon2id có cần biết mật khẩu gốc không?**  
Cần có mật khẩu hợp lệ vừa được người dùng nhập và xác minh, hoặc mật khẩu **mới** được tạo trong quy trình reset đáng tin cậy. Không thể giải mã hash cũ để lấy mật khẩu gốc.

**8. Bcrypt cost cao có loại bỏ nhu cầu rate limit không?**  
Không. KDF chỉ làm mỗi lần kiểm tra tốn tài nguyên; online brute force vẫn cần rate limit, giám sát, MFA/passkey và phòng DoS.

## Ghi nhớ cốt lõi

**Bcrypt phù hợp nhất khi cần tiếp tục xác minh và quản lý mật khẩu của hệ thống đã sử dụng bcrypt, hoặc khi nền tảng chưa hỗ trợ một KDF thích hợp hơn.** Với hệ thống mới, **Argon2id** thường là lựa chọn ưu tiên nhờ đặc tính memory-hard. Nếu dùng bcrypt, cần chọn cost theo benchmark, dùng salt ngẫu nhiên riêng, giải quyết minh bạch giới hạn **72 byte**, kiểm tra hành vi Unicode và các thư viện legacy, bảo vệ mọi đường đăng nhập và xây dựng kế hoạch nâng cấp hash. Không có một work factor hay một thuật toán duy nhất thay thế được mật khẩu khó đoán và các lớp phòng vệ xác thực.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — khi dùng bcrypt, giới hạn 72 byte, thuật toán thay thế, salt, pepper và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chính sách xác thực, bảo vệ brute force và các luồng nhạy cảm.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — nguyên tắc quản lý password verifier, độ dài mật khẩu và yêu cầu xác thực.
- [Python bcrypt documentation (PyPI)](https://pypi.org/project/bcrypt/) — API, khả năng hỗ trợ phiên bản và hành vi xử lý mật khẩu đầu vào.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — đặc tính của Argon2id để so sánh và thiết kế nâng cấp.
