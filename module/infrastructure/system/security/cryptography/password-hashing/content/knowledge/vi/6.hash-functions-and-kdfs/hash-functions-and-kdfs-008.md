# Chọn primitive phù hợp: hash function, KDF và password hashing

Trong mật mã học, **primitive** là thành phần cơ bản giải quyết một nhiệm vụ cụ thể: băm dữ liệu, xác thực thông điệp, dẫn xuất khóa, mã hóa hoặc xác minh mật khẩu. Các primitive có thể sử dụng những phép toán tương tự nhưng **không thay thế cho nhau**. Đặc biệt, một hàm hash mật mã nhanh như SHA-256 không đủ để lưu mật khẩu người dùng, trong khi một thuật toán password hashing chậm như Argon2id lại không phải lựa chọn hợp lý để kiểm tra toàn vẹn hàng triệu khối dữ liệu thông thường.

Mục tiêu của bài học là trả lời câu hỏi **“Tôi cần bảo vệ tài sản gì, trước kiểu tấn công nào, và vì sao primitive này phù hợp?”**. Trọng tâm là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, đồng thời phân biệt với dẫn xuất khóa, kiểm tra toàn vẹn, xác thực thông điệp và mã hóa dữ liệu.

## 1. Chọn theo mục tiêu bảo mật, không theo tên thuật toán

Trước khi chọn primitive, cần xác định chính xác **đầu vào**, **đầu ra**, **bí mật nào phải giữ**, **có cần khôi phục dữ liệu ban đầu không** và **đối thủ kiểm soát được những gì**.

| Bài toán | Cần đạt được | Primitive phù hợp | Lý do |
| --- | --- | --- | --- |
| Lưu mật khẩu để kiểm tra đăng nhập | Xác minh mật khẩu do người dùng nhập mà không lưu bản rõ | **Argon2id**, hoặc scrypt, bcrypt, PBKDF2 khi có ràng buộc thích hợp | Làm tốn tài nguyên trên mỗi mật khẩu ứng viên khi hash bị lộ |
| Dẫn xuất khóa mã hóa từ passphrase con người | Chuyển bí mật entropy thấp thành vật liệu khóa có cấu trúc và chi phí đoán cao | **Argon2id/scrypt** hoặc PBKDF2 với salt và tham số phù hợp | Cần chống dò đoán mật khẩu ngoại tuyến; sau đó mới dùng khóa với thuật toán mã hóa phù hợp |
| Dẫn xuất nhiều khóa từ một bí mật gốc mạnh | Tách các khóa độc lập theo mục đích sử dụng | **HKDF** với hash phù hợp, salt/info có thiết kế | Phân tách ngữ cảnh cho vật liệu khóa vốn có entropy đủ cao |
| Kiểm tra thay đổi dữ liệu không có đối thủ chủ động | So sánh checksum hoặc fingerprint | **SHA-256**, SHA-3 hoặc hash phù hợp | Tính nhanh trên dữ liệu lớn |
| Chứng minh thông điệp đến từ bên biết khóa bí mật | Xác thực thông điệp và chống sửa đổi | **HMAC-SHA-256** hoặc MAC phù hợp | Hash không khóa không chứng minh ai tạo thông điệp |
| Giữ bí mật nội dung cần đọc lại | Mã hóa rồi giải mã khi được phép | **AEAD**, ví dụ AES-GCM hoặc ChaCha20-Poly1305, với quản lý khóa và nonce đúng | Hash là một chiều, không có chức năng giải mã |
| Lưu mã thông báo truy cập được sinh ngẫu nhiên với entropy cao | Xác minh token mà không lưu token gốc | Có thể dùng **SHA-256** trên token ngẫu nhiên đủ mạnh, hoặc HMAC với khóa máy chủ khi cần | Token ngẫu nhiên dài khác căn bản với mật khẩu người dùng chọn |

**Đặt đúng câu hỏi quan trọng hơn chọn thuật toán đang được nhắc đến nhiều nhất.** Ví dụ, với thông điệp cần được xác thực, SHA-256 tính nhanh và chống va chạm tốt vẫn không thay thế HMAC vì không có khóa bí mật. Với mật khẩu, HMAC dùng một khóa máy chủ cũng không mặc nhiên thay thế thuật toán password hashing chuyên dụng.

## 2. Ba nhóm dễ nhầm: hash nhanh, KDF và password hashing

### 2.1. Hàm băm mật mã thông thường (fast cryptographic hash)

SHA-256, SHA-512, SHA-3 và các hàm hash mật mã khác nhận dữ liệu độ dài bất kỳ và tạo ra giá trị hash có độ dài xác định. Các tính chất quan trọng, trong phạm vi giả định chuẩn của từng thuật toán, gồm khó tìm đầu vào từ một đầu ra, khó tìm hai đầu vào có cùng hash và khó tìm va chạm.

Ứng dụng phổ biến là kiểm tra toàn vẹn file, tạo fingerprint, làm thành phần trong chữ ký số hoặc trong các giao thức khác. **Tốc độ cao là ưu điểm** khi phải xử lý nhiều dữ liệu, nhưng lại là bất lợi nếu đối thủ có thể thử hàng triệu mật khẩu ứng viên.

```text
SHA-256(file)                    -> fingerprint để so sánh dữ liệu
SHA-256(password)                -> KHÔNG phù hợp để lưu mật khẩu
SHA-256(salt || password)        -> vẫn KHÔNG đủ: tính toán quá nhanh
```

Một hash tính từ file có thể giúp kiểm tra file đã thay đổi so với **giá trị tham chiếu đáng tin cậy** hay chưa. Nếu kẻ tấn công có thể sửa cả file lẫn hash tham chiếu, chỉ dùng hash không khóa **không đủ để xác thực nguồn dữ liệu**.

### 2.2. KDF: hàm dẫn xuất khóa (key derivation function)

**KDF** lấy một nguồn bí mật và các thông số ngữ cảnh để tạo vật liệu khóa dùng cho mật mã. Tuy nhiên, hai nhóm KDF có mô hình đầu vào khác nhau:

- **HKDF** phù hợp để dẫn xuất các khóa theo ngữ cảnh từ một bí mật gốc có đủ entropy, chẳng hạn bí mật chia sẻ của một giao thức trao đổi khóa. HKDF có các bước *extract* và *expand*; nhãn `info` giúp phân tách khóa dùng cho các mục đích khác nhau. HKDF **không tạo thêm entropy** từ mật khẩu dễ đoán và **không phải cơ chế làm chậm dò đoán mật khẩu**.
- **Password-based KDF** như Argon2id, scrypt và PBKDF2 được dùng khi bí mật đầu vào là mật khẩu hoặc passphrase do con người chọn. Chúng áp đặt chi phí tính toán/bộ nhớ lên mỗi ứng viên. Một khóa dẫn xuất từ mật khẩu yếu vẫn có thể bị thử đoán; KDF chỉ tăng chi phí tấn công chứ không tự biến mật khẩu thành ngẫu nhiên mạnh.

Ví dụ, từ một khóa gốc entropy cao, có thể dùng HKDF với các nhãn ngữ cảnh khác nhau để dẫn xuất `key-for-encryption` và `key-for-authentication`. Nếu nguồn là passphrase người dùng, cần xử lý như **mật khẩu entropy thấp** trước; không thể chỉ thay Argon2id bằng HKDF.

### 2.3. Password hashing: KDF dùng cho xác minh mật khẩu

Khi ứng dụng chỉ cần kiểm tra người dùng có biết đúng mật khẩu hay không, nên dùng **giao diện password hashing** của thư viện, thường có hai thao tác:

```text
hash(password)                    -> chuỗi đã mã hóa gồm thuật toán,
                                     tham số chi phí, salt, kết quả hash
verify(stored_hash, candidate)    -> đúng/sai, không giải mã mật khẩu
```

Kết quả lưu nên có **định dạng tự mô tả** về thuật toán và tham số. Ví dụ, chuỗi Argon2id thường có dạng:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Phần salt và hash phía trên chỉ là chỗ giữ chỗ để minh họa. `m` biểu thị bộ nhớ theo KiB, `t` là số lượt xử lý và `p` là mức song song. **Không được hiểu chuỗi này là một khóa mã hóa**; nó là bản ghi để xác minh mật khẩu.

Nếu muốn tạo **khóa byte thô** để mã hóa bằng passphrase, ứng dụng phải dùng giao diện KDF phù hợp để lấy vật liệu khóa, rồi mã hóa bằng một AEAD có nonce, tag và chính sách lưu trữ rõ ràng. Đây là một thiết kế riêng, không phải việc lấy chuỗi password hash trong CSDL đem làm khóa AES.

## 3. Mô hình đe dọa quyết định primitive

### Trường hợp A: kẻ tấn công chỉ gửi yêu cầu đăng nhập

Đối thủ thử mật khẩu qua API. Ứng dụng còn có thể kiểm soát số lượt thử, yêu cầu MFA, giới hạn tốc độ, giám sát hành vi và quản lý phiên. Tuy nhiên, mỗi lần xác minh vẫn nên dùng password hashing chuyên dụng để phòng tình huống hash bị lộ về sau.

### Trường hợp B: bản dump hoặc backup chứa hash bị đánh cắp

Đối thủ có thể đọc thuật toán, salt, tham số và hash rồi thử đoán trên máy của họ. Rate limiting của API không chặn được tính toán này. Mỗi phép thử phụ thuộc chủ yếu vào **độ khó đoán của mật khẩu**, **thuật toán**, **chi phí cấu hình** và **tài nguyên của đối thủ**.

Salt ngẫu nhiên riêng cho từng bản ghi ngăn việc tái sử dụng một phép tính trên nhiều tài khoản có salt khác nhau. Password hashing tiêu tốn thời gian/bộ nhớ làm giảm số ứng viên thử được trong một ngân sách tấn công. Mật khẩu yếu vẫn có thể bị tìm ra rất nhanh nếu nằm trong các ứng viên đầu tiên.

```mermaid
flowchart TD
    A[Ứng dụng cần bảo vệ gì?] --> B{Có cần khôi phục bản rõ?}
    B -->|Có| C[Chọn AEAD và quản lý khóa]
    B -->|Không| D{Có cần xác minh mật khẩu người dùng?}
    D -->|Có| E[Password hashing: ưu tiên Argon2id khi phù hợp]
    D -->|Không| F{Có bí mật dùng làm khóa?}
    F -->|Có, entropy cao| G[HKDF để dẫn xuất và phân tách khóa]
    F -->|Có, mật khẩu người dùng| H[Password-based KDF rồi dùng khóa theo mục đích]
    F -->|Không| I{Có cần xác thực nguồn dữ liệu?}
    I -->|Có| J[HMAC, chữ ký số hoặc cơ chế xác thực thích hợp]
    I -->|Không, chỉ kiểm tra thay đổi| K[Hash nhanh như SHA-256]
```

Đây là **sơ đồ định hướng**, chưa thay thế việc phân tích giao thức. Một hệ thống thực tế có thể đồng thời cần nhiều primitive: Argon2id để lưu mật khẩu, AES-GCM để mã hóa bản sao lưu, HMAC để xác thực thông điệp và HKDF để dẫn xuất khóa phiên.

## 4. So sánh Argon2id, scrypt, bcrypt và PBKDF2

Cả bốn đều có thể dùng để xử lý mật khẩu nhưng khác nhau về tài nguyên, giới hạn và hệ sinh thái triển khai.

| Primitive | Cơ chế tăng chi phí | Tham số thường gặp | Khi nào cân nhắc |
| --- | --- | --- | --- |
| **Argon2id** | Tốn cả bộ nhớ và thời gian; thiết kế kết hợp ưu điểm của các biến thể Argon2 | Memory cost, time cost, parallelism | Lựa chọn ưu tiên cho nhiều hệ thống mới khi thư viện đáng tin cậy sẵn có |
| **scrypt** | Memory-hard, gây tốn bộ nhớ khi tính nhiều ứng viên | `N`, `r`, `p` (tùy giao diện thư viện) | Khi môi trường hỗ trợ scrypt tốt hoặc không có Argon2id |
| **bcrypt** | Tăng chi phí CPU theo cost, có salt trong định dạng hash | `cost` / log rounds | Duy trì hệ thống cũ hoặc hệ sinh thái tích hợp rộng; chú ý xử lý đầu vào |
| **PBKDF2-HMAC** | Lặp nhiều lần phép tính dựa trên HMAC, chủ yếu tăng chi phí CPU | PRF/HMAC, iteration count, chiều dài đầu ra | Khi có ràng buộc chuẩn, tuân thủ hoặc tích hợp yêu cầu PBKDF2 |

**Argon2id** thường là phương án khởi đầu tốt khi thiết kế lưu mật khẩu cho ứng dụng mới. Tham số bộ nhớ giúp làm tốn thêm tài nguyên đối với kẻ tấn công tính hàng loạt trên GPU/ASIC; điều này cũng yêu cầu phía máy chủ có ngân sách RAM và điều tiết số yêu cầu xác minh đồng thời.

**scrypt** cũng được thiết kế để dùng đáng kể bộ nhớ, nhưng ý nghĩa và tương tác giữa các tham số khác với Argon2id. Không thể so sánh `N` của scrypt với `t` của Argon2id bằng cách nhìn giá trị số.

**bcrypt** có giới hạn đầu vào thường gặp **72 byte**. Đây là byte, không phải 72 ký tự Unicode. Một số phiên bản thư viện cắt phần dư, phiên bản khác có thể từ chối; cần kiểm tra hành vi thực tế và tránh cắt ngầm. Khi cần hỗ trợ passphrase dài, ưu tiên giải pháp không có kiểu giới hạn này hoặc thiết kế chuyển đổi tương thích được đánh giá cẩn thận.

**PBKDF2** có mặt trong nhiều nền tảng, đôi khi cần thiết vì yêu cầu tuân thủ. Tuy nhiên, việc “dùng PBKDF2” không tự chứng minh triển khai đáp ứng FIPS hay các quy chuẩn khác: cần kiểm tra thuật toán, thư viện/đơn vị mật mã được xác thực và chính sách triển khai cụ thể. PBKDF2 ít có lợi thế bộ nhớ trong việc hạn chế phần cứng thử đoán song song so với Argon2id và scrypt.

Không nên đánh giá độ mạnh chỉ theo tên thuật toán. **Argon2id cấu hình chi phí quá thấp** có thể gây rủi ro hơn một lựa chọn khác được triển khai và hiệu chỉnh nghiêm túc. Đồng thời, mọi primitive đều không thể cứu một mật khẩu quá dễ đoán.

## 5. Salt, pepper, khóa bí mật và tham số không phải một thứ

| Thành phần | Có cần giữ bí mật? | Vai trò và cách dùng đúng |
| --- | --- | --- |
| **Salt** | Không | Giá trị ngẫu nhiên **riêng cho từng mật khẩu**; thường lưu cùng hash, giúp các mật khẩu trùng nhau cho ra hash khác nhau |
| **Tham số chi phí** | Không | Cho biết lượng tính toán/bộ nhớ cần thực hiện mỗi lần hash/verify; phải có khả năng tái sử dụng khi xác minh bản ghi cũ |
| **Pepper** | Có, nếu dùng | Bí mật bổ sung nằm **ngoài CSDL hash**, quản lý độc lập; chỉ có ích nếu không bị lấy cắp cùng dữ liệu |
| **Khóa HMAC/AEAD** | Có | Bí mật dùng để xác thực thông điệp hoặc mã hóa dữ liệu; cần quản lý vòng đời, quyền truy cập và thu hồi |
| **HKDF info / nhãn ngữ cảnh** | Thường không | Phân tách khóa theo mục đích; nhãn không phải nguồn entropy bí mật |

Salt nên được tạo bằng bộ sinh ngẫu nhiên an toàn cho mật mã; dùng thư viện password hashing để tạo salt tự động khi có thể. Một salt ngẫu nhiên riêng dài khoảng **16 byte trở lên** là lựa chọn thông dụng. Không tạo salt từ email, timestamp hoặc chuỗi cố định có thể đoán được rồi coi đó là nguồn ngẫu nhiên.

Pepper là lớp bổ sung có thể hữu ích khi chỉ CSDL hash bị rò rỉ nhưng kho bí mật vẫn an toàn. Dù vậy, nó làm khó quy trình xoay vòng vì máy chủ không thể tạo lại hash từ mật khẩu gốc nếu người dùng chưa nhập lại. Không tự ghép pepper bằng phép nối chuỗi tùy tiện hoặc dùng `SHA256(pepper || password)` để thay thế hoàn toàn Argon2id.

**Entropy của mật khẩu và chi phí của primitive là hai yếu tố khác nhau.** Salt làm thay đổi phép tính cho từng bản ghi; KDF làm phép tính tốn tài nguyên; nhưng việc người dùng chọn mật khẩu phổ biến vẫn khiến mật khẩu có thể trúng trong vài lần đoán đầu tiên.

## 6. Chọn chi phí tính toán bằng phép đo, không theo cảm giác

Khi chọn tham số, cần cân bằng chi phí đối với đối thủ và khả năng phục vụ người dùng hợp lệ.

1. **Chọn primitive từ mô hình đe dọa và yêu cầu nền tảng.** Với password hashing, bắt đầu từ Argon2id nếu khả thi; chỉ dùng thuật toán khác khi có lý do về khả năng hỗ trợ, chuẩn hay tương thích.
2. **Xác định ngân sách cho một lần xác minh.** Đo độ trễ, bộ nhớ đỉnh, CPU và ảnh hưởng khi máy chủ chịu tải thực tế. Không lấy một con số cấu hình trên mạng làm bảo đảm an toàn.
3. **Đo đồng thời**, không chỉ một lần hash độc lập. Ví dụ, cấu hình Argon2id dùng khoảng 64 MiB mỗi lượt tính có thể tiêu thụ xấp xỉ 6,25 GiB cho 100 lượt tính chạy đồng thời, chưa tính các chi phí khác; hệ thống cần giới hạn cạnh tranh và dự phòng tài nguyên.
4. **Ước lượng chi phí tăng trưởng.** Thời gian xác minh trên một lõi xử lý không phản ánh trực tiếp tốc độ thử đoán của đối thủ có nhiều thiết bị và GPU.
5. **Ghi phiên bản tham số trong bản ghi hash** rồi theo dõi định kỳ. Khi cần tăng chi phí, rehash từ mật khẩu vừa được xác minh thành công.

Ví dụ minh họa: `memory_cost=65536` (64 MiB), `time_cost=3`, `parallelism=1` là một cấu hình thử nghiệm Argon2id có thể dùng để đo ban đầu, **không phải mức tối ưu hoặc tối thiểu được bảo đảm cho mọi môi trường**.

Ngoài ra, cần giới hạn kích thước mật khẩu đầu vào một cách minh bạch, tránh cạn tài nguyên khi bị gửi chuỗi rất lớn; không cắt âm thầm mật khẩu. Với Unicode, quy tắc chuẩn hóa và mã hóa UTF-8 phải thống nhất ở đăng ký, đăng nhập và đổi mật khẩu.

## 7. Ví dụ Python: giao diện phù hợp để lưu và xác minh mật khẩu

Đoạn mã sử dụng thư viện `argon2-cffi`. Giao diện `PasswordHasher` chủ động tạo salt, lưu thông tin thuật toán và tham số trong hash, và cung cấp thao tác xác minh cũng như phát hiện hash cần nâng cấp.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Cấu hình minh họa; cần hiệu chỉnh theo tải và tài nguyên thực tế.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, tương đương 64 MiB
    parallelism=1,
)


def create_password_verifier(password: str) -> str:
    # Gọi khi đăng ký hoặc đặt lại mật khẩu.
    # Thư viện tự tạo salt riêng cho mỗi lần hash.
    return hasher.hash(password)


def authenticate(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        # Thư viện đọc salt và tham số từ stored_hash.
        hasher.verify(stored_hash, candidate)
    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        # Thông báo lỗi xác thực chung, không log mật khẩu ứng viên.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # Chỉ tạo hash mới SAU KHI xác minh thành công.
        return True, hasher.hash(candidate)
    return True, None


stored = create_password_verifier("passphrase ví dụ riêng biệt")
valid, replacement = authenticate(
    "passphrase ví dụ riêng biệt", stored
)
assert valid
```

Trong dịch vụ thật, lưu `stored` vào cột `password_hash` thay cho mật khẩu gốc. Khi `replacement` khác `None`, cập nhật bản ghi **có điều kiện theo hash cũ** để tránh ghi đè một thao tác đổi mật khẩu đồng thời. Nếu đổi thuật toán hoặc quy tắc tiền xử lý Unicode, cần kiểm tra đúng phiên bản bản ghi trước, rồi mới tạo hash mới từ mật khẩu vừa nhập.

Ví dụ chỉ minh họa chức năng hash/verify. Luồng đăng nhập thực tế cần bảo vệ đường truyền bằng TLS, từ chối xác thực mà không làm lộ tài khoản tồn tại hay không, giới hạn tốc độ, quản lý phiên, MFA khi phù hợp và quy trình đặt lại mật khẩu an toàn. Cũng phải đánh giá giới hạn bộ nhớ đồng thời do mỗi lần gọi Argon2id tiêu tốn tài nguyên.

### Vì sao không tự tính hash và so sánh chuỗi?

Không nên viết `sha256(candidate) == stored_hash` cho mật khẩu người dùng; phép SHA-256 quá nhanh cho kịch bản rò rỉ hash. Ngay cả khi đã chọn Argon2id, ứng dụng vẫn nên dùng hàm `verify` của thư viện để xử lý định dạng và tham số đúng cách. Không tự triển khai định dạng salt, parser hay phép so khớp nếu thư viện đã cung cấp API phù hợp.

## 8. Đối chiếu: vì sao SHA-256 có thể phù hợp với token ngẫu nhiên?

So sánh hai loại bí mật:

| Đặc điểm | Mật khẩu người dùng | Token sinh bằng nguồn ngẫu nhiên an toàn |
| --- | --- | --- |
| Nguồn sinh | Con người chọn, thường có quy luật | CSPRNG tạo byte ngẫu nhiên độc lập |
| Entropy thực tế | Có thể thấp dù chuỗi dài | Có thể rất cao nếu sinh đủ byte ngẫu nhiên |
| Nguy cơ khi digest bị lộ | Đối thủ thử từ điển và mẫu phổ biến | Không khả thi để liệt kê nếu không gian đủ lớn |
| Lựa chọn lưu | Password hashing chuyên dụng với salt và chi phí | Digest SHA-256 hoặc MAC có khóa theo thiết kế, nếu token có entropy cao |

Ví dụ một token được tạo từ **32 byte ngẫu nhiên** có không gian khả năng lên tới \(2^{256}\). Với giả định bộ sinh an toàn và token không bị lộ qua đường khác, một digest SHA-256 của token có thể đủ an toàn cho việc tra cứu xác minh. Điều này **không áp dụng** cho mã OTP 6 chữ số, mã đặt lại ngắn dễ đoán hay token do người dùng tự tạo.

```python
import hashlib
import secrets


def issue_api_token() -> tuple[str, str]:
    # 32 byte ngẫu nhiên trước khi mã hóa URL-safe.
    raw_token = secrets.token_urlsafe(32)

    # Prefix phân biệt mục đích với các loại digest khác.
    token_digest = hashlib.sha256(
        b"api-token:v1:" + raw_token.encode("ascii")
    ).hexdigest()

    # Chỉ trả token thô cho người dùng qua kênh an toàn khi tạo.
    # CSDL chỉ lưu digest để tra cứu và thu hồi.
    return raw_token, token_digest
```

Mẫu này phù hợp khi token **được sinh ngẫu nhiên đủ dài**, chỉ được truyền qua kênh bảo mật và hệ thống bảo vệ token khỏi log, URL, telemetry hay các đường rò rỉ khác. Khi cần xác thực token từ kho dữ liệu nhạy cảm, có thể cân nhắc HMAC với khóa máy chủ giữ tách biệt, tùy yêu cầu vận hành. Không phải hash nhanh tự nhiên “an toàn cho mọi thông tin xác thực”; sự khác nhau nằm ở **entropy nguồn** và **mô hình tấn công**.

## 9. Cách phân biệt HKDF, HMAC và AEAD trong một hệ thống đăng nhập

Giả sử một ứng dụng lưu password hash của người dùng và đồng thời cần mã hóa backup, ký xác thực thông điệp giữa dịch vụ, tạo khóa phiên từ bí mật trao đổi khóa. Các primitive phù hợp có thể là:

- **Argon2id** để lưu password verifier, chống thử đoán ngoại tuyến khi CSDL bị lộ.
- **AEAD** như AES-GCM để mã hóa backup hoặc dữ liệu mà dịch vụ phải giải mã khi được phép. Khóa nên do cơ chế quản lý khóa phù hợp cung cấp; không lấy hash mật khẩu đã lưu làm khóa.
- **HMAC-SHA-256** để xác thực thông điệp giữa những bên chia sẻ khóa bí mật. Với yêu cầu kiểm chứng nguồn mà không chia sẻ khóa cho bên xác minh, cần xem xét chữ ký số và hạ tầng khóa công khai.
- **HKDF** để tạo ra các khóa dùng cho từng mục đích từ một bí mật gốc entropy cao, với nhãn ngữ cảnh khác nhau.

Một lỗi phổ biến là viết `SHA256(secret || message)` như một MAC tùy biến. Cách xây dựng này có thể mắc lỗi mật mã, bao gồm vấn đề liên quan đến length extension với một số họ hash. Khi cần MAC, dùng **HMAC được chuẩn hóa và thư viện hỗ trợ**.

Tương tự, **AEAD cần tuân thủ quy tắc nonce/IV** của thuật toán, quản lý khóa riêng và lưu authentication tag. Việc chọn Argon2id để lưu mật khẩu không giải quyết tự động bài toán mã hóa backup; chúng là các lớp kiểm soát độc lập.

### Khi nào cần KDF dẫn xuất khóa từ passphrase?

Ví dụ người dùng dùng passphrase để mở một file mã hóa cục bộ. Hệ thống cần một khóa mã hóa, nên có thể dùng **Argon2id ở chế độ dẫn xuất byte khóa** hoặc scrypt/PBKDF2 với salt ngẫu nhiên, chi phí phù hợp; sau đó dùng khóa dẫn xuất với AEAD để mã hóa. Khi mở file, người dùng nhập lại passphrase và hệ thống dẫn xuất cùng khóa từ salt/tham số lưu kèm file.

Cần nhận diện sự khác biệt: ở đây đầu ra KDF là **khóa byte thô**; còn ở dịch vụ đăng nhập, đầu ra password hashing là **bản ghi xác minh**. File mã hóa bằng passphrase vẫn có thể bị thử đoán ngoại tuyến khi đối thủ có file mã hóa và tag, nên lựa chọn passphrase khó đoán cùng chi phí KDF rất quan trọng.

## 10. Những lỗi lựa chọn primitive thường gặp

| Lựa chọn sai | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Lưu `SHA256(password)` hoặc `SHA512(password)` | Cho phép thử rất nhanh sau khi lộ CSDL | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng, tham số được đo |
| Chỉ thêm salt vào SHA-256 | Chống bảng hash tính sẵn nhưng không giảm đủ tốc độ thử đoán | Chuyển sang password hashing chuyên dụng |
| Dùng HKDF trực tiếp trên mật khẩu người dùng | Không tăng đáng kể chi phí thử đoán mật khẩu entropy thấp | Dùng password-based KDF trước khi sử dụng khóa dẫn xuất |
| Lưu mật khẩu mã hóa bằng AES chỉ để so khớp đăng nhập | Phải quản lý khóa có thể giải mã hàng loạt mật khẩu | Lưu bản ghi password hash một chiều |
| Dùng SHA-256 để “xác thực” dữ liệu có đối thủ sửa được cả dữ liệu lẫn hash | Đối thủ thay được nội dung và digest hợp lệ | Dùng HMAC, chữ ký số hoặc nguồn hash tham chiếu đáng tin |
| Dùng cùng một khóa thô cho nhiều mục đích | Tăng nguy cơ ảnh hưởng chéo giữa các giao thức | Phân tách khóa bằng HKDF hoặc cơ chế phù hợp với nhãn ngữ cảnh |
| Giấu salt/thuật toán như thể đó là bí mật duy nhất | Đối thủ có bản ghi vẫn có thể đoán mật khẩu | Giả định thuật toán, tham số, salt đã lộ; bảo vệ bằng KDF và mật khẩu khó đoán |
| Đặt tham số Argon2id cực cao mà không đo tải | Xác minh chậm, có thể gây cạn RAM/CPU khi bị spam đăng nhập | Đo tải đồng thời, giới hạn cạnh tranh và hiệu chỉnh ngân sách |
| Đổi cấu hình hash và cho rằng bản ghi cũ tự mạnh lên | Hash cũ và backup cũ vẫn có tham số yếu | Rehash sau xác minh thành công, xử lý bản ghi cũ và kế hoạch restore |
| Dùng SHA-256 cho PIN/OTP entropy thấp chỉ vì dùng được với token ngẫu nhiên | Không gian ứng viên ngắn vẫn có thể bị liệt kê | Kết hợp giới hạn số lần thử, thời hạn, ràng buộc phiên và biện pháp bảo vệ phù hợp |

## 11. Bài tập quyết định primitive

### Tình huống A — Lưu mật khẩu cho website thương mại

Ứng dụng cần lưu mật khẩu để xác minh tại lần đăng nhập kế tiếp và có nguy cơ CSDL bị lộ. Một đề xuất là mã hóa toàn bộ mật khẩu bằng AES-GCM.

**Lựa chọn:** dùng password hashing như **Argon2id** với salt riêng, tham số chi phí được kiểm thử và hàm `verify`. AES-GCM thích hợp cho dữ liệu cần giải mã; website không cần khôi phục mật khẩu bản rõ để đăng nhập.

### Tình huống B — Tạo hai khóa từ một bí mật trao đổi khóa

Giao thức tạo được bí mật chia sẻ có entropy cao và cần khóa riêng để mã hóa cùng khóa riêng cho một mục đích khác.

**Lựa chọn:** dùng **HKDF** với nhãn `info` phân biệt các mục đích và xác định rõ ngữ cảnh. Không dùng Argon2id chỉ vì đó là tên thuật toán password hashing được khuyên dùng.

### Tình huống C — API token do máy sinh

Dịch vụ phát hành token ngẫu nhiên từ 32 byte CSPRNG, chỉ lưu bản đại diện để tra cứu. Có cần chạy Argon2id cho mọi token không?

**Lựa chọn:** không nhất thiết. Với token entropy cao, digest **SHA-256** có thể phù hợp; cân nhắc HMAC tùy mô hình bí mật và yêu cầu vận hành. Phải quản lý kênh phát hành, nơi lưu, log và thu hồi token. Nếu chuyển sang mã ngắn do con người nhập, cần phân tích lại.

### Tình huống D — Ứng dụng legacy chỉ có PBKDF2

Hạ tầng yêu cầu dùng một thư viện được xác thực cho một cấu hình tuân thủ cụ thể và chưa hỗ trợ Argon2id. Có nên tự triển khai Argon2id để “mạnh hơn” không?

**Lựa chọn:** không tự viết thuật toán mật mã. Có thể dùng **PBKDF2-HMAC** từ thư viện được kiểm chứng với salt riêng, số vòng lặp được đo phù hợp và tài liệu tuân thủ thực tế. Đặt kế hoạch nâng cấp khi điều kiện nền tảng thay đổi.

### Tình huống E — Backup bị lấy cắp nhưng hash mạnh

Bản backup chứa hash Argon2id với salt riêng, song có vài người dùng đặt mật khẩu phổ biến. Lớp nào còn thiếu?

**Lựa chọn:** password hashing làm mỗi lần đoán tốn kém nhưng không bảo vệ tuyệt đối mật khẩu yếu. Cần chặn mật khẩu dễ đoán/đã lộ, hỗ trợ password manager, bổ sung MFA, mã hóa và hạn chế quyền truy cập backup, cùng quy trình ứng phó sự cố.

## 12. Checklist trước khi đưa primitive vào sản phẩm

Trước khi triển khai, nhóm phát triển có thể dùng các câu hỏi sau trong review thiết kế:

1. **Tài sản và mục tiêu bảo mật là gì?** Xác minh mật khẩu, dẫn xuất khóa, chứng minh nguồn thông điệp, kiểm tra thay đổi hay mã hóa để khôi phục?
2. **Nguồn bí mật có entropy thế nào?** Mật khẩu con người, PIN ngắn, token ngẫu nhiên hay khóa gốc được sinh an toàn?
3. **Đối thủ có thể kiểm tra ứng viên ngoại tuyến không?** Họ có thể lấy hash, salt, bản backup, file mã hóa hoặc token digest không?
4. **Primitive có đúng giao diện và tham số không?** Password hashing có salt và `verify`, HKDF có `info` tách ngữ cảnh, AEAD có quản lý nonce/tag, HMAC có khóa đúng?
5. **Đã đo chi phí và tải đồng thời chưa?** Bao gồm độ trễ xác minh, bộ nhớ, giới hạn input và khả năng chống spam yêu cầu.
6. **Có kế hoạch nâng cấp và khôi phục không?** Bản ghi lưu thuật toán/chi phí, biết cách xử lý hash cũ, backup cũ và quy trình đặt lại mật khẩu?
7. **Các biện pháp hệ thống đã đầy đủ chưa?** TLS, MFA, rate limiting, bảo vệ log, quản lý khóa, phân quyền và giám sát.

Điểm cốt lõi là **primitive phù hợp với mục tiêu và mô hình tấn công**, không chỉ “có tên thuật toán mạnh”. Với **mật khẩu đăng nhập**, ưu tiên password hashing được duy trì tốt (thường là Argon2id), salt ngẫu nhiên riêng, chi phí được đo và quy trình nâng cấp hash. Với **khóa entropy cao**, dùng KDF như HKDF để tách ngữ cảnh; với **xác thực thông điệp**, dùng HMAC; với **dữ liệu cần giải mã**, dùng AEAD. Mỗi lựa chọn phải đi kèm thiết kế giao thức và kiểm soát vận hành tương ứng.
